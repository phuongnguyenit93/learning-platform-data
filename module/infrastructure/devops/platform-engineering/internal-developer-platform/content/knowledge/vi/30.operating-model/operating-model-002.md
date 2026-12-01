# Xác định chủ sở hữu sản phẩm, khả năng và tích hợp

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; tích hợp service catalog, template, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Xác định ownership ở ba cấp liên kết: sản phẩm platform, capability mà sản phẩm cung cấp và integration kết nối capability với hệ thống/consumer khác. Thiết kế product charter, capability map, integration contract, owner registry, decision rights, lifecycle và cơ chế phối hợp.  
> **Quy ước:** Tên team, role, service, API, SLO và ví dụ trong bài là mô hình giả định để học tập. Tổ chức cần điều chỉnh theo quy mô, domain, quyền hạn và hợp đồng vận hành thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **product ownership**, **capability ownership** và **integration ownership**.
2. Giải thích vì sao một sản phẩm có thể chứa nhiều capability và nhiều integration, mỗi loại cần owner và contract riêng.
3. Viết product charter với customer, outcome, scope, non-goals, roadmap và decision rights.
4. Xây capability map từ developer journey và service lifecycle.
5. Chỉ định capability owner chịu trách nhiệm về chất lượng, lifecycle, SLO, documentation và consumer experience.
6. Xác định integration owner cho từng boundary kết nối API, event, identity, network, data, CI/CD và provider.
7. Thiết kế ownership registry/catalog với quan hệ product → capability → integration → consumer.
8. Xác định quyền quyết định khi nhiều team cùng phát triển hoặc vận hành một capability.
9. Viết product, capability và integration contracts có version, support model và compatibility expectations.
10. Thiết lập lifecycle từ discovery, design, build, publish, operate, evolve đến deprecate/retire.
11. Quản lý shared capabilities, platform dependencies, domain ownership và federated contributions.
12. Phân định trách nhiệm về funding, capacity, reliability, security, change, incidents và support.
13. Đo outcome sản phẩm, health của capability và quality của integration.
14. Áp dụng mô hình vào case study về developer portal, provisioning, identity và CI/CD.
15. Xây checklist để đưa ownership model vào vận hành và giữ metadata luôn chính xác.

## 1. Ba cấp ownership cần được phân biệt

Một Internal Developer Platform có thể được xem là một sản phẩm nội bộ. Sản phẩm đó cung cấp các capability như service catalog, template, provisioning, deployment, identity binding và policy checks. Những capability này kết nối với nhiều hệ thống: cloud provider, source control, CI/CD, Kubernetes, secrets, observability và ITSM.

Nếu chỉ ghi một trường owner cho cả IDP, không thể biết ai quyết định roadmap portal, ai duy trì provisioning capability, ai sửa integration với Git provider hoặc ai nhận incident khi event webhook bị mất.

Ba cấp ownership giải quyết ba câu hỏi khác nhau:

| Cấp | Câu hỏi chính | Đối tượng chịu trách nhiệm |
| --- | --- | --- |
| Product ownership | Sản phẩm phục vụ ai và tạo outcome nào? | Product owner/team |
| Capability ownership | Năng lực cụ thể cần làm gì và đạt chất lượng nào? | Capability owner/team |
| Integration ownership | Boundary kết nối hai hệ thống được thiết kế, thay đổi và hỗ trợ ra sao? | Integration owner/team |

### 1.1. Product ownership

Product owner chịu trách nhiệm về giá trị, định hướng và kết quả của sản phẩm. Với IDP, khách hàng chính là developer, application teams và đôi khi cả platform/infrastructure operators.

Product owner quyết định:
- Product vision và mục tiêu.
- Personas và developer journeys ưu tiên.
- Product scope và non-goals.
- Roadmap, investment và ưu tiên.
- Product-level success metrics.
- Chính sách lifecycle và deprecation ở cấp sản phẩm.
- Trade-off giữa usability, standardization, security và cost.

Product owner không cần trực tiếp viết code hoặc vận hành mọi component. Họ chịu trách nhiệm bảo đảm sản phẩm giải quyết đúng vấn đề và có ownership cho từng capability.

### 1.2. Capability ownership

Capability owner chịu trách nhiệm về một năng lực có thể được tiêu thụ qua giao diện rõ ràng. Ví dụ:
- Service catalog.
- Software templates.
- Database provisioning.
- Kubernetes namespace provisioning.
- Secrets binding.
- Deployment orchestration.
- Policy evaluation.
- Developer documentation/search.
- Platform telemetry.

Capability owner quyết định cách capability hoạt động trong contract đã được sản phẩm phê duyệt, duy trì quality, lifecycle, documentation, support và consumer feedback.

### 1.3. Integration ownership

Integration owner chịu trách nhiệm về kết nối giữa capability và hệ thống khác. Ví dụ:
- Service catalog ↔ source control.
- Provisioning API ↔ cloud provider.
- Deployment workflow ↔ Kubernetes API.
- Workload identity ↔ IAM federation.
- Secrets binding ↔ secret manager.
- Pipeline ↔ artifact registry.
- Telemetry ↔ observability backend.
- Policy engine ↔ identity/resource metadata.

Integration owner hiểu cả hai phía của boundary, quản lý protocol/schema/auth/error handling/retries/versioning và phối hợp với owners của hệ thống liên quan.

### 1.4. Ba cấp có quan hệ nhưng không thay thế nhau

Một product owner không thể thay cho mọi capability owner. Capability owner không tự có quyền thay đổi contract của external integration nếu system owner chưa đồng ý. Integration owner có thể chịu trách nhiệm adapter nhưng không mặc nhiên sở hữu upstream provider hoặc downstream application.

~~~mermaid
flowchart TD
    PRODUCT["IDP product owner<br/>Vision, outcomes, roadmap"]
    CAP1["Service catalog capability"]
    CAP2["Provisioning capability"]
    CAP3["Deployment capability"]
    INT1["Source-control integration"]
    INT2["Cloud-provider integration"]
    INT3["Kubernetes integration"]
    INT4["Observability integration"]
    PRODUCT --> CAP1
    PRODUCT --> CAP2
    PRODUCT --> CAP3
    CAP1 --> INT1
    CAP2 --> INT2
    CAP3 --> INT3
    CAP3 --> INT4
~~~

## 2. Product ownership: sở hữu giá trị và định hướng

### 2.1. Product không chỉ là phần mềm

Một product boundary có thể gồm:
- Portal và APIs.
- Capabilities được cung cấp.
- Documentation và onboarding.
- Support và escalation.
- Service contracts.
- Roadmap và lifecycle.
- Consumer community.
- Funding/capacity.
- Metrics và feedback loops.

Nếu portal là một UI nhưng provisioning API, docs và support nằm ở nhiều nhóm không có contract chung, developer vẫn trải nghiệm nhiều sản phẩm rời rạc. Product ownership cần nhìn theo journey end-to-end.

### 2.2. Product charter

Một product charter tối thiểu cần ghi:

| Thành phần | Câu hỏi |
| --- | --- |
| Product mission | Sản phẩm tồn tại để giải quyết vấn đề gì? |
| Customers/personas | Ai sử dụng và ai ra quyết định? |
| Jobs to be done | Người dùng cần hoàn thành công việc nào? |
| Outcomes | Giá trị nào cần cải thiện? |
| Scope | Capabilities nào thuộc sản phẩm? |
| Non-goals | Những gì nằm ngoài sản phẩm? |
| Interfaces | Product kết nối với team/system nào? |
| Decision rights | Product owner được quyết định điều gì? |
| Funding/capacity | Ai cấp nguồn lực và theo cơ chế nào? |
| Success metrics | Làm sao biết sản phẩm có ích? |
| Lifecycle | Review, evolve, deprecate ra sao? |

### 2.3. Ví dụ charter cho IDP

**Mission:** Giúp developer tạo, cấu hình, triển khai và vận hành service theo paved roads có guardrails.

**Customers:** Application teams, engineering teams, internal service owners.

**Outcomes:**
- Giảm thời gian từ ý tưởng đến service chạy được.
- Giảm thao tác cấp phát thủ công.
- Tăng tỷ lệ deployment theo chuẩn.
- Giảm policy violations và configuration drift.
- Cải thiện khả năng tìm owner, dependency và support.

**Scope:** Catalog, templates, self-service APIs, provisioning workflows, deployment integrations, policy feedback và developer documentation.

**Non-goals:** Sở hữu business logic của từng application; thay thế mọi chuyên môn database/network/security; trở thành nơi lưu mọi dữ liệu nghiệp vụ.

**Decision rights:** Product owner quyết định roadmap, UX và capability priorities trong budget/guardrails đã phê duyệt.

### 2.4. Product owner và product manager

Ở tổ chức nhỏ, một người có thể đảm nhận cả hai vai trò. Ở tổ chức lớn:
- Product manager nghiên cứu nhu cầu, chiến lược, outcome và roadmap.
- Product owner quản lý backlog và decision flow gần delivery team.
- Engineering lead chịu trách nhiệm technical design và engineering quality.
- Service owner chịu trách nhiệm vận hành sản phẩm/capability sau release.

Tên gọi có thể khác nhau. Điều quan trọng là authority và accountability phải được công bố.

### 2.5. Product boundaries và non-goals

Không có non-goals, platform team dễ nhận mọi request tùy biến:
- Viết business-specific workflow cho một team.
- Sửa code application.
- Quản lý mọi database schema.
- Trực on-call thay application team.
- Tự quyết định retention của mọi dữ liệu.

Product owner cần định nghĩa tiêu chí một nhu cầu có thể trở thành shared capability: tần suất lặp lại, số consumer, giá trị chung, khả năng chuẩn hóa, chi phí duy trì và mức độ phù hợp với product mission.

## 3. Capability ownership: sở hữu năng lực có thể tiêu thụ

### 3.1. Capability là gì?

Capability là khả năng tổ chức cung cấp một kết quả ổn định qua process, people, technology và contract. Trong IDP, capability không nhất thiết tương ứng một microservice hay repository.

Ví dụ capability **Database self-service** có thể gồm:
- Portal form và catalog entry.
- Policy validation.
- Provisioning workflow.
- Cloud/provider adapter.
- Secret/binding creation.
- Monitoring/backup integration.
- Documentation/runbook.
- Support route.

Nhiều component có thể góp phần tạo nên một capability; một component cũng có thể hỗ trợ nhiều capability.

### 3.2. Capability owner chịu trách nhiệm gì?

- Capability purpose và supported use cases.
- Consumer journey và usability.
- Functional/technical contract.
- Reliability, latency và success metrics.
- Security controls trong capability boundary.
- Documentation, examples và runbooks.
- Versioning, compatibility và deprecation.
- Capacity, cost và operational toil.
- Consumer feedback và roadmap input.
- Incident triage và corrective actions.

Capability owner không nhất thiết tự vận hành mọi backend dependency. Họ phải xác định dependency owners và bảo đảm service contract hoạt động end-to-end.

### 3.3. Capability map

Capability map phân nhóm năng lực theo developer journey, không theo cấu trúc repository hoặc sơ đồ team hiện tại.

| Capability domain | Ví dụ capability | Outcome cho developer |
| --- | --- | --- |
| Discover | Service catalog, search, ownership lookup | Tìm service, owner và dependency |
| Bootstrap | Templates, repository creation | Bắt đầu service theo chuẩn |
| Provision | Database, queue, cache, storage | Tự cấp tài nguyên |
| Configure | Secrets, identity, network binding | Kết nối workload an toàn |
| Build | CI pipeline, artifact creation | Build và kiểm tra nhất quán |
| Deploy | Environment promotion, rollout | Phát hành theo paved road |
| Operate | Logs, metrics, traces, alerts | Quan sát và xử lý service |
| Govern | Policy, audit, approval | Biết guardrails và evidence |
| Evolve | Upgrade, migration, deprecation | Duy trì lifecycle |
| Retire | Dependency check, decommission | Thu hồi an toàn |

### 3.4. Capability owner khác component owner

Ví dụ deployment capability:
- Portal component owner quản lý UI.
- Workflow engine owner quản lý orchestration.
- Kubernetes adapter owner quản lý API integration.
- Runtime infrastructure owner quản lý cluster.
- Deployment capability owner chịu trách nhiệm trải nghiệm deploy hoàn chỉnh và phối hợp các component owners.

Không nên giả định component owner là người accountable cho outcome capability.

### 3.5. Capability boundary phải đủ nhỏ và đủ ổn định

Nếu capability quá lớn, owner khó kiểm soát scope và metrics. Nếu quá nhỏ, catalog có hàng trăm capability kỹ thuật mà developer không hiểu.

Một capability hợp lý:
- Có consumer/use case nhận diện được.
- Có contract và outcome rõ.
- Có owner và support route.
- Có lifecycle riêng hoặc phụ thuộc lifecycle được xác định.
- Có thể đo health và adoption.
- Có thể thay implementation mà không làm consumer thay đổi không cần thiết.

## 4. Integration ownership: sở hữu ranh giới giữa các hệ thống

### 4.1. Integration là một sản phẩm kỹ thuật nhỏ có contract

Integration có thể là:
- API client/adapter.
- Webhook receiver.
- Event producer/consumer.
- Data synchronization pipeline.
- Identity federation.
- Network route/private connectivity.
- Provider plugin.
- CI/CD action.
- Observability exporter.

Một integration cần owner vì failure thường nằm ở boundary: auth, timeout, schema drift, retries, quotas, ordering, certificate hoặc version mismatch.

### 4.2. Integration owner chịu trách nhiệm

- Hai endpoint/system owners được xác định.
- Use case và data flow.
- Protocol/API/event/schema contract.
- Authentication, authorization và secret lifecycle.
- Network route và trust boundary.
- Retry, timeout, idempotency và rate limits.
- Error mapping, dead-letter/reconciliation.
- Observability và alerting.
- Compatibility và version upgrade.
- Incident routing và support.
- Deprecation/retirement.
- Evidence/audit của data exchange.

Integration owner không tự quyết định policy của system bên kia. Họ phối hợp với upstream/downstream owners và chịu trách nhiệm adapter/contract thuộc phạm vi mình.

### 4.3. Upstream, downstream và end-to-end owner

Một integration thường có:
- **Producer/source owner:** sở hữu dữ liệu hoặc hành động gửi đi.
- **Consumer/target owner:** sở hữu nơi nhận và behavior sau nhận.
- **Integration owner:** sở hữu kết nối/adapter/pipeline.
- **Data owner:** quyết định purpose, classification, retention và permitted use.
- **Platform/capability owner:** chịu trách nhiệm trải nghiệm consumer của capability tích hợp.

Nếu event được gửi thành công nhưng downstream không xử lý, cần trace theo contract và operation ID để xác định boundary nào lỗi.

### 4.4. Integration map

~~~mermaid
flowchart LR
    DEV["Developer"]
    PORTAL["IDP portal"]
    GIT["Source control"]
    CI["CI/CD"]
    CLOUD["Cloud provider"]
    K8S["Kubernetes"]
    IAM["Identity / IAM"]
    OBS["Observability"]
    DEV --> PORTAL
    PORTAL --> GIT
    PORTAL --> CLOUD
    PORTAL --> IAM
    GIT --> CI
    CI --> K8S
    K8S --> IAM
    K8S --> OBS
~~~

Mỗi mũi tên là một integration boundary cần contract, owner, telemetry và lifecycle. Một sơ đồ chỉ có component mà không có owner hoặc direction chưa đủ để vận hành.

## 5. Product, capability và integration: mối quan hệ ownership

| Cấp | Owns | Does not automatically own |
| --- | --- | --- |
| Product | Mission, customer outcomes, scope, roadmap, funding priorities | Mọi implementation và backend resource |
| Capability | Use case, capability contract, quality, support, lifecycle | Mọi consumer application hoặc external provider |
| Integration | Adapter/connection contract, data flow, reliability, compatibility | Upstream/downstream product policy và business data purpose |
| Consumer | Cách sử dụng, configuration và outcome của workload | Shared platform backend |
| Provider/system owner | System/backend operation trong boundary | Consumer's business correctness |

### 5.1. Ownership chain

Một chuỗi ownership tốt:

1. Product owner xác định outcome và ưu tiên capability.
2. Capability owner định nghĩa use case, contract và quality.
3. Integration owner thiết kế và vận hành boundary cần thiết.
4. Provider/system owner cung cấp backend theo contract.
5. Consumer/application owner sử dụng và xác minh business behavior.
6. Product owner đo outcome và điều chỉnh roadmap.

### 5.2. Một team có thể sở hữu nhiều cấp

Team nhỏ có thể vừa là product owner, capability owner và integration owner. Điều này không sai nếu:
- Role được ghi riêng.
- Authority không mâu thuẫn.
- Operational capacity đủ.
- Conflict of interest có control.
- Consumer biết escalation route.

### 5.3. Nhiều team có thể cùng xây một capability

Ví dụ database provisioning:
- Platform team sở hữu request workflow và developer-facing contract.
- Infrastructure data team sở hữu database provider integration.
- Security team sở hữu policy decision.
- Network team sở hữu private connectivity.
- Application team cung cấp metadata và kiểm thử kết nối.

Capability owner vẫn cần một accountable owner để điều phối outcome.

## 6. Chọn product boundaries và capability boundaries

### 6.1. Bắt đầu từ customer journey

Hỏi developer muốn hoàn thành việc gì:
- Tìm service tương tự và owner.
- Tạo repository và skeleton.
- Provision database.
- Bind secret/identity.
- Build artifact.
- Deploy vào environment.
- Xem logs/metrics.
- Xin exception.
- Upgrade dependency.
- Retire resource.

Nhóm những bước có outcome liên quan thành capability. Nhóm capabilities có cùng customer, mission và roadmap thành product.

### 6.2. Tránh phân chia chỉ theo technology

Ví dụ "Terraform team", "Kubernetes team", "Portal team" là cấu trúc theo công nghệ. Một capability như **Create a production-ready service** có thể xuyên qua cả ba nhóm.

Technology ownership vẫn quan trọng, nhưng product/capability boundaries phải phản ánh cách consumer sử dụng.

### 6.3. Capability boundary canvas

| Trường | Nội dung cần ghi |
| --- | --- |
| Capability name | Tên dễ hiểu với consumer |
| Consumer/persona | Ai sử dụng? |
| Job/outcome | Họ cần hoàn thành việc gì? |
| Inputs | Metadata/configuration cần thiết |
| Outputs | Resource, operation, evidence hoặc outcome |
| Dependencies | Products, capabilities, integrations |
| Owner | Accountable capability owner |
| SLO/SLI | Health/quality metrics |
| Support | On-call, ticket, escalation |
| Lifecycle | Version, deprecation, retirement |
| Security | Data, identity, policy boundaries |
| Cost | Funding và usage attribution |

### 6.4. Khi nào tách capability?

Tách khi:
- Consumer khác nhau rõ rệt.
- Contract/lifecycle khác nhau.
- Owner hoặc decision rights khác nhau.
- Failure isolation cần độc lập.
- SLO/support tier khác nhau.
- Có thể tiêu thụ độc lập.

Không tách chỉ vì code nằm ở repository khác.

## 7. Capability portfolio và capability maturity

### 7.1. Capability portfolio

Product owner cần nhìn toàn bộ danh mục:
- Capabilities mới cần discovery.
- Capabilities đang build.
- Capabilities đã publish và supported.
- Capabilities cần cải tiến.
- Capabilities deprecated.
- Capabilities cần retire.

### 7.2. Maturity stages

| Stage | Đặc điểm | Evidence |
| --- | --- | --- |
| Idea | Nhu cầu được nhận diện | Problem statement |
| Discovery | Consumer và use case được xác thực | Interviews, journey evidence |
| Prototype | Thử nghiệm khả thi | Pilot feedback |
| Preview | Có contract sơ bộ, giới hạn rõ | Preview docs, known issues |
| Supported | Có owner, SLO, docs, support | Operational readiness |
| Mature | Adoption và reliability ổn định | Metrics, runbooks, capacity |
| Deprecated | Ngừng khuyến nghị, có migration path | Notice, deadline |
| Retired | Không còn cung cấp | Consumer migration and audit |

### 7.3. Không công bố capability trước khi có owner

Một API hoạt động trên môi trường thử nghiệm chưa phải capability production-ready. Trước khi publish cần có:
- Accountable owner.
- Contract.
- Security review.
- Reliability/support model.
- Documentation.
- Known limitations.
- Version/lifecycle.
- Consumer feedback path.

## 8. Product charter và capability contract

### 8.1. Product charter mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: ProductCharter
metadata:
  productId: internal-developer-platform
spec:
  mission: "Enable teams to build and operate services through paved roads"
  customers:
    - application-teams
    - service-owners
  outcomes:
    - reduce-time-to-first-service
    - improve-safe-self-service
  scope:
    - service-catalog
    - provisioning
    - deployment-workflows
    - developer-observability
  nonGoals:
    - own-application-business-logic
    - replace-all-domain-platforms
  productOwner:
    team: platform-product
  reviewCadence: quarterly
~~~

### 8.2. Capability contract mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: Capability
metadata:
  capabilityId: postgres-self-service
spec:
  productId: internal-developer-platform
  owner:
    team: data-platform-capability
  consumer: application-teams
  inputs:
    - service-owner
    - environment
    - data-classification
    - capacity-tier
  outputs:
    - database-resource
    - workload-binding
    - backup-policy-reference
  dependencies:
    - cloud-database-provider
    - workload-identity
    - private-network
  support:
    tier: production
    route: data-platform-oncall
  lifecycle:
    state: supported
    reviewDate: "2027-03-01"
~~~

### 8.3. Contract cần có cả non-functional behavior

Không chỉ mô tả input/output. Cần nêu:
- Latency/availability expectations.
- Quota và limits.
- Idempotency semantics.
- Retry/timeout behavior.
- Security and audit.
- Data retention.
- Failure states.
- Support hours.
- Version compatibility.
- Consumer obligations.

## 9. Integration contract và boundary ownership

### 9.1. Integration contract fields

| Trường | Nội dung |
| --- | --- |
| Integration ID | Unique identifier |
| Source/producer | Hệ thống gửi |
| Target/consumer | Hệ thống nhận |
| Purpose | Lý do trao đổi |
| Owner | Integration owner |
| System owners | Upstream/downstream owners |
| Protocol | HTTP, gRPC, event, file, identity federation |
| Schema/version | Payload/API contract |
| AuthN/AuthZ | Identity và permission model |
| Network | Route, endpoint, trust boundary |
| Reliability | Timeout, retry, idempotency, ordering |
| Observability | Logs, metrics, traces, correlation ID |
| Data governance | Classification, retention, residency |
| Lifecycle | Version, deprecation, expiry |
| Support | On-call/escalation |

### 9.2. API integration

API integration cần:
- OpenAPI/contract definition.
- Authentication scopes/roles.
- Timeout và retry policy.
- Rate limits/quotas.
- Idempotency keys cho mutation.
- Error codes và error mapping.
- Pagination/filter semantics.
- Versioning/backward compatibility.
- Deprecation notice.
- Correlation ID và audit.

Integration owner chịu trách nhiệm client/adapter và boundary tests; API provider owner chịu trách nhiệm server contract. Consumer owner chịu trách nhiệm sử dụng đúng và xử lý business errors.

### 9.3. Event integration

Event integration cần:
- Producer/consumer ownership.
- Event schema and version.
- Delivery semantics.
- Ordering key/partition.
- Retry/DLQ/replay policy.
- Idempotency/deduplication.
- Retention.
- Schema compatibility.
- Consumer lag and failure alerts.

Không giả định event publish success nghĩa downstream business transaction đã hoàn tất.

### 9.4. Data integration

Data integration cần:
- Source of truth.
- Purpose và permitted use.
- Data classification.
- Mapping/transformation owner.
- Freshness/latency.
- Completeness and reconciliation.
- Retention/deletion.
- Access model.
- Incident and correction process.

### 9.5. Identity/network integration

Identity/network boundary cần:
- Trust relationship.
- Principal/service account.
- Token/certificate lifecycle.
- Scope and least privilege.
- DNS/private endpoint.
- Firewall/route owner.
- Rotation and revocation.
- Audit and failure monitoring.

## 10. Ownership registry và service catalog

### 10.1. Vì sao cần registry?

Ownership trong tài liệu rời rạc nhanh chóng stale. Registry/catalog giúp:
- Tra product/capability/integration owners.
- Tìm support route.
- Xem dependencies và consumers.
- Hiển thị lifecycle/version.
- Gắn SLO và dashboards.
- Điều phối approvals và change notifications.
- Phát hiện orphaned ownership.

### 10.2. Quan hệ registry

~~~mermaid
erDiagram
    PRODUCT ||--o{ CAPABILITY : contains
    CAPABILITY ||--o{ INTEGRATION : uses
    INTEGRATION }o--|| EXTERNAL_SYSTEM : connects_to
    CAPABILITY }o--o{ CONSUMER : consumed_by
    PRODUCT }o--|| PRODUCT_OWNER : owned_by
    CAPABILITY }o--|| CAPABILITY_OWNER : owned_by
    INTEGRATION }o--|| INTEGRATION_OWNER : owned_by
~~~

### 10.3. Metadata registry mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: OwnershipRecord
metadata:
  id: integration-cloud-postgres
spec:
  product:
    id: internal-developer-platform
    ownerTeam: platform-product
  capability:
    id: postgres-self-service
    ownerTeam: data-platform-capability
  integration:
    id: cloud-postgres-provider
    ownerTeam: cloud-integrations
  systems:
    source: idp-provisioning
    target: cloud-database-api
  consumers:
    - postgres-self-service
  support:
    primary: cloud-integrations-oncall
    escalation: platform-oncall
  lifecycle:
    state: supported
    reviewDate: "2027-03-01"
~~~

Đây là cấu trúc minh họa. Một registry thật cần validate team IDs, owner existence, lifecycle values và references. Không cho client tự ghi owner bất kỳ mà không có authorization.

### 10.4. Registry phải là nguồn có thể hành động

Không chỉ lưu tên team. Nên có:
- Team/group reference.
- On-call/support route.
- Decision authority.
- SLO/dashboard link.
- Contract/documentation reference.
- Dependency links.
- Lifecycle/review date.
- Escalation owner.
- Cost/funding reference.

### 10.5. Ownership freshness

- Owner xác nhận theo cadence.
- Team changes cập nhật từ authoritative directory.
- Stale records tạo review task.
- Integration deployment metadata được đồng bộ tự động khi có thể.
- Orphaned records được escalate.
- Critical capability không được để trạng thái owner unknown.

## 11. Decision rights và governance ở ba cấp

### 11.1. Product-level decisions

Product owner quyết định:
- Product mission và outcomes.
- Customer priorities.
- Roadmap/backlog.
- Product scope và non-goals.
- Product-level release strategy.
- Funding priorities trong budget được giao.
- Capability portfolio và lifecycle priorities.

### 11.2. Capability-level decisions

Capability owner quyết định trong contract:
- Internal design/implementation.
- Operational runbooks.
- Quality gates và tests.
- Capability SLO/SLI.
- Consumer onboarding.
- Supported configurations.
- Capacity/limits đề xuất.
- Capability version và deprecation proposal.

Thay đổi làm ảnh hưởng product scope, security policy hoặc shared integration cần consult/approval theo governance.

### 11.3. Integration-level decisions

Integration owner quyết định:
- Adapter implementation.
- Retry/timeout defaults trong contract.
- Mapping/error handling.
- Integration tests and telemetry.
- Release sequencing.
- Technical remediation trong boundary.

Các quyết định sau cần phối hợp với system owners:
- API/schema breaking change.
- IAM trust/permission.
- Network exposure.
- Data purpose/retention.
- Provider quota/contract.
- Incident/change ảnh hưởng nhiều consumer.

### 11.4. Decision matrix

| Quyết định | Accountable owner | Consulted |
| --- | --- | --- |
| Product vision/roadmap | Product owner | Capability owners, consumers |
| Add/retire capability | Product owner | Capability owner, architecture/security |
| Capability SLO | Capability owner | Product owner, dependencies |
| Capability implementation | Capability owner | Integration/system owners |
| Integration API/schema contract | System owners theo boundary; integration owner điều phối | Consumers, security |
| Integration adapter release | Integration owner | Capability owner |
| Data purpose/retention | Data owner | Integration/capability/security |
| Identity trust policy | Identity/security authority | Integration and system owners |
| Shared network change | Network owner | Impacted capability/integration owners |
| Consumer application behavior | Application owner | Capability/integration owners |
| Exception/risk acceptance | Designated risk authority | Relevant owners |

## 12. Funding, capacity và prioritization

### 12.1. Funding theo product/capability

Product funding nên gắn với outcome và capability portfolio. Một capability có thể có chi phí:
- Engineering build/maintenance.
- Infrastructure capacity.
- Provider usage.
- Support/on-call.
- Security/compliance.
- Documentation/onboarding.
- Migration/deprecation.

Không nên chỉ cấp ngân sách cho portal UI mà bỏ quên backend operations hoặc integration maintenance.

### 12.2. Cost attribution

Có thể phân chia:
- Product-level fixed cost.
- Capability-level shared cost.
- Integration-specific cost.
- Consumer usage cost.
- One-off migration/deprecation cost.

Cost model phải tránh tính trùng một backend charge vào nhiều capability. Chọn phương pháp showback/chargeback rõ ràng.

### 12.3. Prioritization framework

Đánh giá:
- Customer impact.
- Number of consumers.
- Strategic fit.
- Risk/security reduction.
- Reliability improvement.
- Reuse potential.
- Implementation effort.
- Ongoing operational cost.
- Dependency readiness.
- Opportunity cost.

Một integration ít consumer nhưng là critical security boundary có thể ưu tiên cao hơn một feature portal có nhiều request.

### 12.4. Capacity planning

- Product owner quản lý portfolio demand.
- Capability owner forecast engineering/operations work.
- Integration owner forecast provider/API changes và maintenance.
- Infrastructure owner forecast backend capacity.
- Consumer teams forecast workload demand.
- Engineering leadership giải quyết trade-offs về staffing.

## 13. Lifecycle: product, capability và integration

~~~mermaid
flowchart LR
    DISC["Discovery"] --> CHARTER["Charter / ownership"]
    CHARTER --> DESIGN["Contract and design"]
    DESIGN --> BUILD["Build and test"]
    BUILD --> PUBLISH["Publish / onboard"]
    PUBLISH --> OPERATE["Operate and measure"]
    OPERATE --> EVOLVE["Evolve / version"]
    EVOLVE --> DEPRECATE["Deprecate"]
    DEPRECATE --> RETIRE["Retire / transfer"]
~~~

### 13.1. Discovery

- Product owner xác thực problem/customer.
- Capability owner xác định outcome và boundaries.
- Integration owner kiểm tra feasibility và external contracts.
- Security/data/network owners tham gia khi boundary cần review.
- Consumer pilot xác nhận usability.

### 13.2. Design

- Product charter và scope.
- Capability contract.
- Integration contract.
- Ownership registry entries.
- SLO/support model.
- Security/data flow review.
- Failure modes và recovery.
- Funding/capacity.

### 13.3. Build và publish

Trước khi publish:
- Tests và contract validation đạt.
- Owners/on-call được đăng ký.
- Documentation và examples hoàn chỉnh.
- Observability/alerts sẵn sàng.
- Support/escalation rõ.
- Version/lifecycle được công bố.
- Consumer acceptance/pilot evidence có.
- Known limitations hiển thị.

### 13.4. Operate và evolve

- Theo dõi product outcomes.
- Theo dõi capability SLO.
- Theo dõi integration errors/latency/lag.
- Review consumer feedback.
- Quản lý incidents và corrective actions.
- Cập nhật contract và compatibility.
- Forecast capacity/cost.
- Review ownership registry.

### 13.5. Deprecate và retire

- Xác định consumers bị ảnh hưởng.
- Thông báo và cung cấp migration guide.
- Chuyển consumers sang replacement.
- Thu hồi credentials/network/routes theo plan.
- Xác minh không còn dependency.
- Chuyển data/ownership nếu cần.
- Lưu audit và đóng funding/cost.
- Cập nhật registry/catalog.

## 14. Handoff giữa product, capability và integration owners

### 14.1. Khi tạo capability mới

1. Product owner xác nhận nhu cầu và scope.
2. Capability owner được chỉ định.
3. Integration dependencies được liệt kê.
4. Integration owners được chỉ định hoặc contract được chấp thuận.
5. Infrastructure/system owners xác nhận backend readiness.
6. Security/data owners review boundary.
7. Consumer pilot test journey.
8. Product owner phê duyệt publish.
9. Capability owner nhận operational ownership.
10. Registry và support routes được cập nhật.

### 14.2. Khi thay đổi integration

- Integration owner tạo change proposal.
- Capability owner đánh giá impact lên capability contract.
- Product owner đánh giá customer/roadmap impact nếu đáng kể.
- Upstream/downstream owners xác nhận compatibility.
- Security/data/network review theo change.
- Chạy contract/integration tests.
- Công bố release/notice.
- Theo dõi canary và rollback/forward plan.

### 14.3. Khi ownership chuyển team

Handoff package:
- Mission/scope và consumers.
- Contracts và versions.
- Dependencies/architecture.
- SLO/SLI và dashboards.
- Runbooks và open incidents.
- Known limitations/technical debt.
- Security/data responsibilities.
- Capacity/cost/funding.
- Roadmap/commitments.
- Lifecycle/deprecation dates.
- On-call/support routes.
- Access and approval authorities.

Receiving owner cần chấp nhận rõ ràng. Đổi trường owner trong catalog chưa phải handoff hoàn tất.

~~~mermaid
sequenceDiagram
    participant P as Product owner
    participant C as Capability owner
    participant I as Integration owner
    participant S as System owner
    participant R as Receiving owner
    P->>C: Confirm product scope and capability outcome
    C->>I: Assign integration boundary and contract
    I->>S: Agree protocol, access and support interface
    S-->>I: Confirm system contract and operational limits
    I-->>C: Publish integration readiness and evidence
    C-->>P: Confirm capability readiness and support
    P->>R: Accept product/capability ownership handoff
    R-->>P: Confirm authority, capacity and support route
~~~

## 15. Reliability và support theo ownership layer

### 15.1. Ba loại health signal

| Layer | Ví dụ SLI | Owner |
| --- | --- | --- |
| Product | Developer journey completion, time to first service | Product owner |
| Capability | Provisioning success, workflow latency, catalog freshness | Capability owner |
| Integration | API error rate, webhook delivery, CDC lag, auth failure | Integration owner |

### 15.2. Failure ownership

Nếu database provisioning thất bại:
- Product owner quan tâm journey và impact tới customers.
- Capability owner điều phối capability incident.
- Integration owner kiểm tra provider adapter.
- Infrastructure/provider owner kiểm tra backend.
- Consumer owner xác nhận workload requirements.

Cần có một incident commander hoặc primary service owner cho incident end-to-end. Các owner layer vẫn giữ trách nhiệm điều tra và remediation trong boundary.

### 15.3. Support contract

Mỗi capability/integration cần:
- Primary support route.
- Escalation route.
- Support hours.
- Severity/priority definitions.
- SLO/OLA.
- Known failure modes.
- Consumer obligations.
- Provider dependencies.
- Maintenance window.
- Status communication.

Không công bố một capability production nếu không có người nhận incident và quyền thực hiện mitigation.

## 16. Security và data governance theo boundary

### 16.1. Product owner

- Đưa security/privacy requirements vào product roadmap.
- Ưu tiên remediation rủi ro product-level.
- Bảo đảm developer UX hiển thị policy outcomes.
- Quản lý exception governance ở cấp sản phẩm.

### 16.2. Capability owner

- Enforce controls trong workflow.
- Xác thực metadata và authorization.
- Bảo vệ logs/output.
- Quản lý lifecycle của capability credentials.
- Ghi audit và evidence.
- Định nghĩa consumer responsibilities.

### 16.3. Integration owner

- Xác thực peer identity.
- Quản lý scopes/roles.
- TLS/certificate lifecycle.
- Network allowlists/private connectivity.
- Data minimization/mapping.
- Retry/DLQ không làm lộ data.
- Secret rotation và revocation.
- Audit data flow.

### 16.4. Data/system owners

- Data owner quyết định purpose/classification/retention.
- System owner chịu trách nhiệm security và availability của endpoint.
- Consumer owner bảo vệ cách workload dùng data.
- Security authority định nghĩa standards và risk acceptance.

## 17. Versioning và compatibility của contracts

### 17.1. Product version

Product version có thể bao gồm portal release, public API version, template catalog version và platform release train. Không nhất thiết tất cả components dùng chung một số version.

### 17.2. Capability version

Capability version thay đổi khi:
- Input/output contract đổi.
- Supported configuration thay đổi.
- SLO/support tier đổi.
- Policy behavior thay đổi.
- Lifecycle hoặc limits đổi.

Implementation refactor không nhất thiết phải đổi public capability version nếu contract không thay.

### 17.3. Integration version

Integration version cần theo dõi:
- Upstream API/schema.
- Adapter/client version.
- Auth protocol/scope.
- Event schema.
- Provider API/SDK.
- Network/TLS requirements.

Một integration có thể bị break dù capability contract không đổi, vì provider thay behavior.

### 17.4. Compatibility matrix

| Consumer | Capability version | Integration version | Provider/API version | Status |
| --- | --- | --- | --- | --- |
| App team A | v2 | adapter v3 | provider API v1 | Supported |
| App team B | v1 | adapter v2 | provider API v1 | Deprecated |
| Internal pilot | v3-preview | adapter v4-beta | provider API v2-preview | Preview |

Đây là ví dụ. Registry phải lấy status từ evidence và policy thực tế, không tự đánh dấu Supported chỉ vì một test compile pass.

### 17.5. Deprecation

- Product owner công bố lý do và timeline.
- Capability owner cung cấp migration guide.
- Integration owner xử lý endpoint/schema transition.
- Consumer owners migrate và xác nhận.
- Security/data owners review retention/access.
- Platform catalog hiển thị affected consumers.
- Retirement chỉ sau dependency verification.

## 18. Change governance và architecture decisions

### 18.1. Khi nào cần review?

- Thêm capability dùng shared infrastructure.
- Thay API/event/data contract.
- Mở network boundary.
- Thay identity trust/permission.
- Thay data purpose/retention.
- Đổi provider hoặc region.
- Thay SLO/support commitments.
- Thay ownership/funding.
- Deprecate capability/integration.

### 18.2. Decision record

Một decision record nên có:
- ID/date/status.
- Context/problem.
- Product/capability/integration affected.
- Decision owner.
- Options and trade-offs.
- Security/data/reliability impact.
- Consulted teams.
- Chosen decision.
- Effective version/date.
- Review/expiry.
- Follow-up owner.

### 18.3. Governance không nên tạo approval cho mọi thay đổi nhỏ

Dùng guardrails:
- Low-risk implementation change trong capability boundary: capability owner quyết định.
- Adapter bug fix không đổi contract: integration owner quyết định.
- Breaking public contract: system owners và capability/product governance review.
- Shared security/network/data boundary: authority liên quan phê duyệt.
- Product scope/funding change: product governance.

Quy trình nên dựa vào blast radius và risk, không dựa vào số lượng team tham gia.

## 19. Shared và federated ownership

### 19.1. Shared capability

Một capability được nhiều products dùng có thể có:
- Một accountable owner.
- Consumer representatives.
- Published contract.
- Capacity/funding model.
- Change/deprecation policy.
- Support model.

Shared không có nghĩa “mọi người cùng sở hữu”. Phải chỉ định owner có quyền quyết định.

### 19.2. Federated capability

Domain teams có thể sở hữu capability riêng nhưng tuân thủ platform-wide contracts:
- Core platform quy định identity/catalog/audit interfaces.
- Data platform cung cấp database/stream capabilities.
- Runtime platform cung cấp deployment/runtime.
- Network team cung cấp connectivity.
- Product teams cung cấp application-specific extensions.

### 19.3. Contribution model

Consumer teams có thể đóng góp:
- Template/plugin.
- Provider adapter.
- Documentation.
- Integration tests.
- Capability extension.

Cần quy định:
- Maintainer/approver.
- Security review.
- Test/compatibility requirements.
- Support responsibility sau merge.
- Versioning.
- License/ownership nếu có.
- Deprecation/maintenance commitment.

Không merge contribution vào platform core rồi để không ai chịu trách nhiệm bảo trì.

## 20. Metrics: đo product, capability và integration riêng

### 20.1. Product metrics

- Time to first service.
- Developer journey completion.
- Platform adoption.
- Developer satisfaction.
- Time saved/manual steps removed.
- Roadmap outcome attainment.
- Product support demand.
- Cost per active developer/service.

### 20.2. Capability metrics

- Provisioning success rate.
- Capability availability/latency.
- Consumer adoption and retention.
- Documentation success.
- Policy rejection/actionable feedback.
- Workflow retry/manual intervention rate.
- Capability cost per operation.
- SLO attainment.

### 20.3. Integration metrics

- API success/error rate.
- p95/p99 latency.
- Webhook delivery success.
- Event lag/DLQ/replay count.
- Auth/TLS failure rate.
- Schema compatibility failures.
- Provider throttling.
- Reconciliation/manual recovery.
- Integration change failure rate.

### 20.4. Ownership health metrics

- Products/capabilities/integrations có owner hợp lệ.
- Owner review freshness.
- Support route coverage.
- Dependencies có system owner.
- Contracts có version/status.
- Exceptions quá hạn.
- Orphaned integrations.
- Incidents không có accountable owner.

### 20.5. Không gộp mọi thứ thành một platform score

Product journey có thể tốt trong khi một integration critical không ổn định. Một capability có adoption thấp có thể là do discovery kém hoặc use case không phù hợp, không nhất thiết do technical failure. Phân tích theo layer rồi nối lại bằng end-to-end outcome.

## 21. Anti-patterns trong product/capability/integration ownership

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Một owner cho toàn bộ IDP | Không rõ người xử lý capability/integration | Phân cấp ownership |
| Product owner tự quyết mọi implementation | Tắc nghẽn và thiếu technical accountability | Capability owners có decision rights |
| Mỗi component có owner nhưng không ai sở hữu outcome | Consumer journey bị đứt | Chỉ định capability owner |
| Integration không có owner | Auth/schema/retry lỗi bị đẩy qua lại | Integration registry và support route |
| Adapter owner được coi là owner của provider | Tranh chấp authority | Phân biệt integration/system owner |
| Capability map theo repository | Không phản ánh consumer outcomes | Map theo developer journey |
| Product roadmap chỉ là feature list | Không đo giá trị | Outcome-based roadmap |
| Capability không có contract | Consumer phụ thuộc implementation detail | Published contract |
| API không có version/deprecation | Breaking changes bất ngờ | Version policy và migration guide |
| Integration chỉ test happy path | Timeout/retry/auth failures không phát hiện | Contract/failure tests |
| Shared capability “mọi người cùng sở hữu” | Không ai accountable | Một A, consumer council |
| Owner metadata chỉ là text | Không có support/authority thật | Group/on-call/decision links |
| Contribution không có maintainer | Plugin/template stale | Maintainer commitment |
| Không có funding cho maintenance | Capability suy giảm | Lifecycle and cost model |
| SLO chỉ ở product level | Không biết layer lỗi | Product/capability/integration SLIs |
| Deprecation không inventory consumers | Consumer bị break | Dependency registry |
| Incident không có incident commander | Multi-team triage kéo dài | Primary owner và command model |
| Registry stale | Escalation sai người | Automated sync và periodic attestation |
| Approval cho mọi thay đổi | Delivery chậm | Risk-based governance |
| Không có non-goals | Platform team nhận custom work vô hạn | Product charter |

## 22. Case study: ownership cho database self-service capability

**Bối cảnh giả định:** Một tổ chức có IDP với product owner thuộc platform product group. Developer cần tự tạo PostgreSQL production database, cấp identity, network, backup policy và observability.

Các thành phần:
- Portal và catalog.
- Provisioning workflow.
- Cloud database provider API.
- Private network integration.
- Workload identity.
- Secrets manager.
- Backup service.
- Monitoring/alerting.
- Application consumer.

### 22.1. Phân định owners

| Cấp | Owner | Trách nhiệm |
| --- | --- | --- |
| Product | Platform product owner | Outcome, roadmap, UX, funding priority |
| Capability | Database self-service owner | Contract, workflow quality, SLO, docs, support |
| Integration | Cloud DB adapter owner | Provider API, retries, errors, versioning |
| Integration | Network binding owner | Private route, DNS, firewall |
| Integration | Identity/secrets owner | Workload identity, grants, secret references |
| Integration | Backup integration owner | Policy binding and restore workflow |
| System | Infrastructure data owner | DB backend, capacity, engine operations |
| System | Network owner | Network service and availability |
| System | Security/IAM owner | Trust and security policy |
| Consumer | Application owner | Schema, data, connection usage, business validation |

### 22.2. Một provisioning request

1. Developer chọn PostgreSQL offering.
2. Product experience hiển thị tier, limits và support.
3. Capability workflow xác thực owner, environment, data class và quota.
4. Cloud DB integration gọi provider API.
5. Network integration tạo private connectivity.
6. Identity integration cấp workload identity/grant.
7. Backup integration bind policy.
8. Observability integration đăng ký metrics/alerts.
9. Capability xác minh database và binding usable.
10. Catalog ghi resource, owners, dependencies và operation evidence.
11. Application team kiểm tra schema/client/business behavior.

### 22.3. Incident: provider API thành công nhưng app không kết nối

- Capability owner điều phối vì provisioning journey chưa đạt outcome.
- Cloud DB adapter owner xác minh resource và provider state.
- Network integration owner kiểm tra route/DNS.
- Identity integration owner kiểm tra principal/grant.
- Infrastructure data owner xác minh backend.
- Application owner xác nhận client/config.
- Product owner đánh giá developer impact và roadmap remediation.

Sau incident, contract được cập nhật để operation chỉ COMPLETE khi database, network và identity binding đã đạt readiness checks.

### 22.4. Bài học

Product owner chịu trách nhiệm outcome; capability owner chịu trách nhiệm provisioning experience; integration owners chịu trách nhiệm từng boundary; infrastructure/system owners chịu trách nhiệm backend; application owner chịu trách nhiệm business usage. Không một role nào thay thế toàn bộ các role còn lại.

## 23. Bài tập thực hành: lập ownership registry cho IDP

**Bối cảnh giả định:** Một IDP có ba products:
- Developer Platform Core.
- Data Platform.
- Runtime Platform.

Capabilities:
- Service catalog.
- Templates.
- PostgreSQL provisioning.
- Event streaming.
- Kubernetes deployment.
- Secrets binding.
- Observability onboarding.

Integrations:
- Git provider API.
- Cloud database API.
- Broker/schema registry.
- Kubernetes API.
- IAM federation.
- Secret manager.
- Metrics/logging backend.

Tình trạng hiện tại:
- Product Core có product owner nhưng thiếu capability owners.
- PostgreSQL capability có owner nhưng cloud adapter chưa có support route.
- Kubernetes integration được hai team cùng sửa, không có accountable owner.
- Một event schema breaking change chưa thông báo tới 7 consumers.
- Registry có 20% owner records quá 6 tháng chưa review.
- Developer feedback cho biết không biết liên hệ ai khi secret binding lỗi.

### 23.1. Nhiệm vụ

1. Viết product charter cho ba products.
2. Xây capability map theo developer journey.
3. Chỉ định product owner, capability owner và integration owner.
4. Phân biệt system owner/provider owner và integration owner.
5. Xác định decision rights cho API/schema, identity, network và capability SLO.
6. Thiết kế ownership registry schema.
7. Định nghĩa service contract cho PostgreSQL provisioning và Kubernetes deployment.
8. Xây integration contract cho Git provider, IAM và secret manager.
9. Lập handoff checklist khi capability chuyển team.
10. Xác định support route cho lỗi secret binding.
11. Lập migration/deprecation plan cho event schema breaking change và 7 consumers.
12. Thiết kế cadence xác nhận owner metadata.
13. Phân bổ funding cho product, capability và integration maintenance.
14. Đề xuất 10 metrics phân tách product/capability/integration.
15. Xây 90-day rollout plan cho ownership registry.

### 23.2. Gợi ý hướng giải

- Mỗi product có một accountable product owner.
- Mỗi capability có một accountable capability owner; nhiều component owners có thể tham gia.
- Mỗi integration có một integration owner và liên kết với source/target system owners.
- Kubernetes integration cần một A duy nhất; team còn lại có thể là R/C.
- Event schema owner phải inventory 7 consumers, publish compatibility window và migration guide.
- Secret binding support cần một capability primary route và integration escalation.
- Registry owner review có thể tự động nhắc và đánh dấu stale; không tự xóa record.
- Funding phải tính maintenance, on-call, provider changes và deprecation.
- Metrics cần phân biệt journey outcome, workflow health và boundary reliability.

## 24. Checklist xác lập product, capability và integration ownership

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Product mission/customer rõ? | Product charter/personas |
| Product scope/non-goals rõ? | Product boundary |
| Product owner có authority? | Named accountable role |
| Product outcome có metrics? | Outcome scorecard |
| Capability map theo journey? | Capability catalog |
| Mỗi capability có owner? | Registry và support route |
| Capability contract có inputs/outputs? | Contract/docs |
| Capability SLO và lifecycle rõ? | SLI/SLO/version policy |
| Integration inventory đầy đủ? | Source-target map |
| Mỗi integration có owner? | Integration registry |
| Upstream/downstream system owners rõ? | System owner references |
| API/event/data contracts có version? | Schema/OpenAPI/contract docs |
| Auth/network/data boundary được review? | Security/data-flow evidence |
| Timeout/retry/idempotency rõ? | Failure semantics |
| Integration observability sẵn sàng? | Logs/metrics/traces/alerts |
| Support/escalation route hoạt động? | On-call/ticket route |
| Shared capability có accountable owner? | Decision record |
| Contribution có maintainer? | Review/maintenance commitment |
| Product/capability/integration lifecycle liên kết? | Deprecation/retirement plan |
| Funding bao gồm maintenance? | Budget/capacity plan |
| Ownership handoff có acceptance? | Handover record |
| Registry metadata fresh? | Review timestamp/automation |
| Decision rights được công bố? | Decision matrix |
| Governance theo risk? | Approval rules |
| Consumers được thông báo? | Changelog/migration notice |
| Metrics phân biệt ba layer? | Product/capability/integration scorecards |
| Incident có primary owner? | Incident runbook |
| Có post-incident review? | Corrective action owners |

## 25. Ghi nhớ

- **Product ownership** chịu trách nhiệm mission, customers, outcomes, scope, roadmap và funding priorities.
- **Capability ownership** chịu trách nhiệm một năng lực có consumer, contract, quality, SLO, support và lifecycle rõ.
- **Integration ownership** chịu trách nhiệm boundary giữa các hệ thống: protocol, schema, identity, network, retries, observability, compatibility và support.
- Product chứa nhiều capability; capability sử dụng nhiều integration; integration kết nối tới system owners và consumers. Ba cấp liên kết nhưng không thay thế nhau.
- Capability không nhất thiết là một microservice/repository; hãy map theo developer journey và outcome.
- Integration owner không tự sở hữu upstream/downstream system hoặc business data purpose. Phải có source/target owners và data authority.
- Mỗi cấp cần một accountable owner, decision rights, contract và escalation route.
- Ownership registry nên liên kết product, capability, integration, consumer, system, support, SLO, lifecycle và review date.
- Product/capability/integration cần version và deprecation policy tương thích; thay đổi boundary có thể ảnh hưởng nhiều consumer.
- Funding phải bao gồm build, maintenance, operations, provider changes, support và deprecation.
- Đo product outcomes, capability health và integration reliability riêng rồi liên kết thành end-to-end developer journey.
- Một IDP trưởng thành làm rõ **ai sở hữu giá trị sản phẩm, ai bảo đảm năng lực hoạt động và ai chịu trách nhiệm cho từng kết nối**.

**Câu hỏi tự kiểm tra:** Một database self-service capability được developer đánh giá tốt, nhưng cloud adapter thường xuyên lỗi sau provider API upgrade, secret binding không có support owner và product owner vẫn là người duy nhất được biết tới. Bạn sẽ phân chia product/capability/integration ownership, quyết định quyền thay đổi contract và xây registry/support model như thế nào?
