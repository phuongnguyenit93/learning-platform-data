# Tích hợp công cụ hiện có trước khi cân nhắc thay thế diện rộng

## 1. Vì sao IDP nên bắt đầu từ hệ sinh thái công cụ đang có?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Nền tảng thường kết nối service catalog, source control, CI/CD, artifact registry, cloud/Kubernetes, secrets, identity, observability, security scanning, incident management và hệ thống quản trị chi phí.

Một tổ chức thường đã có nhiều công cụ phục vụ từng phần của developer workflow trước khi xây IDP. Source control có repository templates; CI system có pipeline library; cloud portal có resource catalog; Kubernetes có operators; observability có dashboards; ticketing có approval workflows. Những công cụ đó có thể đang giải quyết tốt một phần công việc, có API, dữ liệu và nhóm vận hành riêng.

Nếu IDP tạo lại tất cả chức năng mà không hiểu hệ sinh thái hiện tại, tổ chức có thể có thêm portal, thêm database, thêm identity mapping, thêm integration và thêm một nơi developer phải cập nhật trạng thái. Một lớp giao diện mới không tự động tạo ra self-service. Ngược lại, nếu IDP tích hợp đúng các công cụ hiện có, developer có thể đi qua một journey thống nhất trong khi các hệ thống chuyên trách tiếp tục thực hiện phần việc mà chúng làm tốt.

Ví dụ, team đã dùng GitHub Enterprise hoặc GitLab để quản lý repository, Jenkins hoặc GitHub Actions để build, Harbor hoặc cloud registry để lưu image và Argo CD để triển khai. IDP không nhất thiết phải thay source control, CI engine, registry và GitOps controller. Nó có thể cung cấp một service creation journey, gọi API tạo repository, sinh pipeline config, đăng ký catalog, cấp runtime identity và theo dõi deployment status từ các hệ thống hiện hữu.

Bài **“Tích hợp công cụ hiện có trước khi cân nhắc thay thế diện rộng”** thuộc chương **Triển khai áp dụng** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học xây dựng cách tiếp cận integration-first: kiểm kê toolchain, map capability và ownership, chọn integration patterns, bảo vệ source of truth, xử lý identity/data contracts, đánh giá buy/build/replace và triển khai migration theo từng bước.

Sau bài học, người đọc có thể:

1. Kiểm kê công cụ, workflow, owner và dependency hiện có.
2. Phân biệt capability, product, system of record và orchestration layer.
3. Xác định chức năng nào nên giữ, tích hợp, mở rộng hoặc thay thế.
4. Thiết kế integration qua API, events, webhooks, adapters và declarative configuration.
5. Xác định source of truth và tránh dual-write giữa các hệ thống.
6. Thiết kế identity, authorization, data mapping, idempotency và error handling.
7. Đo chi phí tích hợp so với chi phí thay thế.
8. Xây pilot, migration path, rollback và decommission plan.
9. Đánh giá adoption, reliability, operational toil và developer experience sau tích hợp.

> **Nguyên tắc:** IDP nên điều phối trải nghiệm và policy xuyên suốt journey, đồng thời tận dụng capability chuyên trách đã có. Chỉ thay thế khi có khoảng trống, rủi ro hoặc tổng chi phí được chứng minh bằng evidence.

## 2. Phân biệt tool, capability, workflow và source of truth

Một sản phẩm có thể cung cấp nhiều capability; một capability có thể được nhiều công cụ cùng hỗ trợ. Không nên quyết định thay thế chỉ dựa trên tên sản phẩm hoặc giao diện.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tool/system | Sản phẩm hoặc dịch vụ kỹ thuật | GitLab, Jenkins, Vault, Kubernetes |
| Capability | Khả năng mà developer cần | Tạo repository, build image, cấp secret |
| Workflow | Chuỗi bước tạo ra outcome | Tạo service tới staging deployment |
| System of record | Authority lưu trạng thái chuẩn | Identity directory, service catalog |
| Orchestrator | Điều phối nhiều hệ thống | IDP workflow engine |
| Adapter/connector | Chuyển đổi contract giữa IDP và tool | Git provider adapter |
| Control plane | Quản lý intent, policy, lifecycle | IDP API/catalog/policy |
| Execution plane | Thực hiện công việc hoặc chạy workload | CI workers, Kubernetes, cloud |

### 2.1. Bắt đầu từ capability, không bắt đầu từ vendor

Hỏi developer cần hoàn thành công việc gì: tạo service, build artifact, deploy, quản lý secrets hay quan sát runtime. Sau đó xác định capability đang được cung cấp ở đâu và trải nghiệm hiện tại có khoảng trống nào.

### 2.2. Một tool có thể giữ vai trò chuyên trách

CI system có thể là authority cho build execution; artifact registry quản lý image digest; identity provider quản lý principal; IDP chỉ kết nối chúng thành journey. Không cần gom mọi trạng thái vào một database mới.

### 2.3. IDP không phải một monolithic replacement suite

IDP là product experience và orchestration layer. Một IDP tốt có thể cung cấp catalog, policy, workflows và developer portal trong khi dựa vào nhiều hệ thống chuyên trách. Điều quan trọng là developer có một luồng công việc dễ hiểu, còn ownership và authority không bị mơ hồ.

### 2.4. Phân biệt UI với capability

Nếu hai công cụ có giao diện tương tự nhưng API, lifecycle, permission và operational model khác nhau, thay UI chưa chắc thay được capability. Ngược lại, có thể giữ backend tool và cung cấp một interface thống nhất.

## 3. Inventory toolchain trước khi thiết kế integration

Không thể quyết định tích hợp hoặc thay thế nếu chưa biết tool nào đang được dùng, ai sở hữu và workflow thực tế diễn ra thế nào.

### 3.1. Inventory theo developer journey

Kiểm kê theo công việc:
- Plan/design: issue tracker, architecture repository, docs.
- Source: Git hosting, code review, templates.
- Build/test: CI runners, test systems, quality gates.
- Artifact: container/package registries, signing.
- Provision: Terraform/Pulumi, cloud APIs, Kubernetes operators.
- Deploy: GitOps, CD tools, release management.
- Secrets/identity: IdP, Vault, cloud IAM, workload identity.
- Observe: logs, metrics, traces, dashboards, alerting.
- Secure: SAST, SCA, container scan, policy-as-code, SBOM.
- Operate: incident management, on-call, change management.
- Govern: CMDB, service catalog, cost management, audit.

### 3.2. Inventory record

| Field | Nội dung cần ghi |
| --- | --- |
| Tool/capability | Tên hệ thống và việc nó làm |
| Product owner | Người/team chịu trách nhiệm sản phẩm |
| Technical owner | Team vận hành và hỗ trợ |
| User groups | Teams/personas đang dùng |
| Workflow stage | Bước nào trong journey được hỗ trợ |
| Source of truth | Dữ liệu nào hệ thống sở hữu |
| API/events | Interfaces và limits |
| Identity model | Human/workload auth |
| Data classification | Dữ liệu lưu và chia sẻ |
| Availability/SLO | Reliability và support hours |
| Cost/license | Chi phí trực tiếp và vận hành |
| Constraints | Rate limits, regions, quotas, lifecycle |
| Pain points | Delay, duplicate work, manual steps |
| Exit/contract | Export, portability, vendor dependency |

### 3.3. Thu thập evidence

Dùng:
- System usage và API telemetry.
- Ticket volume và support requests.
- CI/CD duration và failure logs.
- Provisioning lead time.
- User interviews và shadowing.
- Architecture/dependency diagrams.
- Contract/license và support commitments.
- Incident history.
- Owner interviews.

Không kết luận tool “không được dùng” chỉ vì dashboard không có traffic; có thể traffic được truy cập qua service account hoặc integration khác.

### 3.4. Shadow IT và workflow ngoài catalog

Tìm script cá nhân, repository mẫu, cloud resources tạo thủ công, webhook tự viết và spreadsheet quản lý approvals. Chúng có thể cho thấy nhu cầu chưa được tool chính thức đáp ứng, nhưng cũng có thể tạo rủi ro và thiếu ownership.

### 3.5. Phân biệt adoption thấp với tool không phù hợp

Adoption thấp có thể do:
- Không ai biết tool tồn tại.
- Access/onboarding khó.
- UX hoặc docs kém.
- Tool không giải quyết đúng job.
- Reliability thấp.
- Policy/permissions cản trở.
- Tool chỉ phục vụ một cohort nhỏ.

Cần hiểu nguyên nhân trước khi thay thế.

## 4. Map capability với hệ thống hiện có

Capability map cho biết nơi nào đã có chức năng, nơi nào thiếu và nơi nào bị chồng lấn.

### 4.1. Capability matrix mẫu

| IDP capability | Tool hiện có có thể hỗ trợ | IDP cần làm gì |
| --- | --- | --- |
| Repository creation | Git hosting API/templates | Orchestrate và apply standards |
| CI pipeline | CI platform | Generate config, trigger, track status |
| Artifact build/sign | CI + registry/signing service | Bind digest và provenance |
| Service catalog | Catalog/CMDB | Resolve ownership, expose discovery |
| Provisioning | IaC engine/cloud/Kubernetes | Submit operation, track lifecycle |
| Secrets | Vault/cloud secret manager | Bind workload identity và secret references |
| Deployment | GitOps/CD system | Request rollout, read health |
| Observability | Logs/metrics/traces tools | Bootstrap defaults và link resources |
| Security scanning | Scanner/SBOM/policy engine | Enforce gates, consume evidence |
| Incident/on-call | Incident management | Route owner and runbook context |
| Cost governance | Billing/FinOps platform | Bind labels, expose allocation |

### 4.2. Overlap không nhất thiết là duplication

Một portal và IDP có thể cùng hiển thị service catalog, nhưng một bên là inventory tổng thể, bên kia là entry point cho lifecycle. Cần xác định ai sở hữu field và ai chỉ hiển thị projection.

### 4.3. Gap analysis

Với từng capability, ghi:
- Available and fit.
- Available but limited.
- Missing.
- Duplicated.
- Unsupported integration.
- High operational burden.
- Security/compliance gap.

### 4.4. Không đánh đồng feature checklist

Một công cụ có “template support” chưa chắc phù hợp nếu không có versioning, approval, audit hoặc API. Đánh giá semantics và lifecycle, không chỉ đếm feature.

## 5. Phân loại quyết định: keep, integrate, extend, replace hoặc retire

Không phải mọi capability đều cần cùng một chiến lược.

| Decision | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Keep | Tool làm tốt job và không cần thay đổi | Giữ Git hosting |
| Integrate | Tool tốt nhưng workflow rời rạc | IDP gọi API tạo repo |
| Extend | Tool thiếu một capability nhỏ có thể bổ sung | Thêm plugin hoặc pipeline library |
| Wrap | API/UX chưa phù hợp nhưng backend có giá trị | Tạo adapter có contract |
| Consolidate | Nhiều tools trùng capability | Chuẩn hóa một supported CI service |
| Replace | Gap/risk/TCO không thể giải quyết hợp lý | Thay provisioning engine cũ |
| Retire | Tool không còn owner hoặc demand | Ngừng portal trùng lặp sau migration |

### 5.1. Keep là một quyết định chủ động

Giữ tool cần có owner, support, security patching, API lifecycle và roadmap. “Không thay” không có nghĩa bỏ mặc.

### 5.2. Integrate trước khi replace

Nếu tool có API ổn định và đáp ứng requirements, integration thường cho phép kiểm chứng value nhanh hơn. Sau pilot có thể phát hiện chỉ cần bổ sung adapter hoặc UX.

### 5.3. Extend có thể tạo coupling

Plugin hoặc custom script giúp lấp gap nhanh, nhưng cần versioning, compatibility, ownership và support. Đừng tạo extension không có maintainer.

### 5.4. Replace cần exit plan

Phải xác định data migration, resource ownership, contract compatibility, parallel run, rollback và decommission. Không thay tool chỉ bằng cách đổi URL portal.

### 5.5. Retire khi đã chứng minh không còn dependency

Tìm scheduled jobs, API clients, service accounts, webhook subscriptions, reports và historical records trước khi tắt. Một tool ít người dùng vẫn có thể là dependency quan trọng của một workflow.

## 6. Integration-first architecture cho IDP

IDP nên cung cấp một control plane điều phối journey, còn tool hiện hữu thực thi capability theo contract rõ.

~~~mermaid
flowchart TD
    Dev["Developer / Team"] --> Portal["IDP Portal / CLI"]
    Portal --> API["Self-service API"]
    API --> Auth["Identity and policy"]
    Auth --> Catalog["Service catalog / ownership"]
    API --> Workflow["Workflow orchestration"]
    Workflow --> SCM["Git provider"]
    Workflow --> CI["CI platform"]
    Workflow --> Provision["IaC / Cloud / Kubernetes"]
    Workflow --> Secrets["Secrets manager"]
    Workflow --> CD["GitOps / CD"]
    CI --> Registry["Artifact registry / signing"]
    CD --> Runtime["Runtime platform"]
    Runtime --> Observe["Observability platform"]
    SCM --> Status["Journey status and audit"]
    CI --> Status
    Provision --> Status
    CD --> Status
    Observe --> Status
~~~

### 6.1. Portal là entry point

Portal giúp developer khám phá capability, nhập thông tin cần thiết và theo dõi journey. Nó không nên trở thành nơi chứa credentials hoặc thay thế mọi hệ thống chuyên trách.

### 6.2. API là boundary của self-service

Backend xác minh identity, tenant, ownership, quota và policy. UI/CLI chỉ là clients. Không dựa vào hidden fields hoặc frontend validation để enforce security.

### 6.3. Workflow orchestration điều phối, không sở hữu mọi state

Workflow engine lưu operation state và correlation, nhưng source control vẫn sở hữu repository state; CI sở hữu run state; provider sở hữu observed resource state; catalog sở hữu service metadata. IDP tổng hợp status có provenance.

### 6.4. Adapters cô lập vendor-specific behavior

Mỗi adapter ánh xạ IDP capability contract sang API cụ thể. Nó xử lý auth, pagination, rate limits, retries, error mapping và provider-specific fields. Workflow không nên chứa nhiều vendor-specific conditionals.

### 6.5. Async operations là mặc định cho provisioning dài

Tạo resource có thể mất nhiều phút. API nhận request, trả operation ID, sau đó worker thực thi và publish status/events. Client có thể poll hoặc subscribe. Không giữ HTTP request mở cho toàn bộ lifecycle.

## 7. Chọn integration pattern phù hợp

Không có một pattern duy nhất. Chọn theo khả năng của tool, latency, consistency và ownership.

| Pattern | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- |
| Synchronous API | Lookup/validation nhanh | Timeout và dependency availability |
| Asynchronous command | Provisioning/deployment dài | Operation lifecycle và duplicate |
| Webhook | Nhận trạng thái thay đổi | Signature, replay, delivery order |
| Event stream | Nhiều consumers và audit events | Schema evolution, ordering |
| Polling | Tool không có webhook | Rate limits và stale status |
| GitOps/declarative | Desired state quản lý qua Git | Reconciliation và drift |
| Adapter/plugin | Chuẩn hóa vendor-specific API | Plugin lifecycle và compatibility |
| File import/export | Tool thiếu API | Data freshness và manual sync |
| Human approval | Decision cần authority | Queue/SLA và audit |

### 7.1. Synchronous request

Dùng cho operations nhanh, có bounded timeout. Ví dụ validate repository name hoặc đọc quota. Không đồng bộ provisioning kéo dài trong một request.

### 7.2. Asynchronous command

Mỗi command có operation ID, idempotency key, requester, tenant, desired target, deadline và state. Worker có retry policy và compensation cho partial failure.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API
    participant Queue as Workflow queue
    participant Adapter as Tool adapter
    participant Tool as Existing tool
    Dev->>IDP: Submit command + idempotency key
    IDP->>IDP: Authenticate, authorize, persist operation
    IDP-->>Dev: 202 Accepted + operation ID
    IDP->>Queue: Enqueue command
    Queue->>Adapter: Execute scoped action
    Adapter->>Tool: Call provider API
    Tool-->>Adapter: Result / external ID
    Adapter-->>IDP: Operation event
    IDP-->>Dev: Updated status and deep link
~~~

### 7.3. Webhook

Xác minh signature, timestamp, replay protection và source identity. Xử lý duplicate/out-of-order events. Webhook chỉ là tín hiệu; với critical state có thể cần read-after-event từ source.

### 7.4. Event-driven integration

Dùng event khi nhiều consumers cần biết repository created, build completed, deployment healthy hoặc resource retired. Event cần schema version, event ID, source, subject, occurredAt và correlation ID.

### 7.5. Polling

Nếu tool không có event support, dùng polling có cursor, backoff, jitter và per-tenant rate limits. Không để polling làm cạn API quota của tool đang phục vụ developer trực tiếp.

### 7.6. GitOps

Với configuration declarative, IDP có thể tạo commit/PR hoặc cập nhật desired state repository. GitOps controller vẫn reconcile. Cần phân biệt PR merged, sync requested, sync complete và runtime healthy.

## 8. API contract và adapter design

Một adapter tốt che giấu chi tiết vendor nhưng không che mất semantics quan trọng.

### 8.1. Capability contract

Ví dụ contract cho repository:
- createRepository
- getRepository
- configureBranchProtection
- createWebhook
- archiveRepository
- transferRepositoryOwnership

Contract phải định nghĩa request/response, error codes, idempotency, pagination, rate limits và permission scopes.

### 8.2. Canonical model

IDP có thể chuẩn hóa các field:
- logicalResourceId
- providerExternalId
- tenantId
- serviceId
- ownerTeamId
- environment
- lifecycleState
- sourceSystem
- sourceVersion
- observedAt

Giữ provider-specific attributes trong extension namespace hoặc reference. Không loại bỏ semantics cần cho security/compliance.

### 8.3. Error mapping

Map vendor errors sang stable platform errors:
- INVALID_INPUT.
- NOT_AUTHORIZED.
- NOT_FOUND.
- CONFLICT.
- RATE_LIMITED.
- DEPENDENCY_UNAVAILABLE.
- TIMEOUT.
- PARTIAL_SUCCESS.
- UNSUPPORTED_CAPABILITY.

Giữ original provider code trong diagnostic context được bảo vệ; không expose raw stack trace cho developer.

### 8.4. Idempotency

Idempotency key phải scope theo tenant, principal, action và target. Cùng key với payload khác phải conflict. Adapter cần xử lý trường hợp provider tạo resource thành công nhưng response bị timeout.

### 8.5. Pagination và rate limits

Adapter phải:
- Respect provider pagination.
- Có retry-after/backoff.
- Giới hạn concurrency.
- Tách quota theo tenant hoặc account.
- Có circuit breaker.
- Cache lookup có TTL phù hợp.
- Theo dõi rate-limit headroom.

### 8.6. Adapter conformance tests

Mọi implementation phải chạy cùng contract suite để bảo đảm behavior tương thích dù backend vendor khác nhau.

## 9. Source of truth và tránh dual-write

Tích hợp nhiều công cụ dễ tạo ra nhiều nơi cùng chỉnh một field. Khi owner, branch protection hoặc deployment state khác nhau giữa portal và tool, hệ thống sẽ drift.

### 9.1. Phân công authority

| Dữ liệu | Source of truth gợi ý | IDP làm gì |
| --- | --- | --- |
| Human identity/group membership | Identity provider/directory | Resolve claims và authorize |
| Service owner/lifecycle | Service catalog/registry | Hiển thị và orchestrate update workflow |
| Repository/branch state | Git provider | Link, create, observe |
| Build/test status | CI platform | Trigger, track, summarize |
| Artifact digest/signature | Registry/signing system | Bind vào deployment |
| Desired deployment | GitOps/config repository | Request change và observe sync |
| Runtime observed state | Kubernetes/cloud provider | Read/reconcile |
| Secret values/versions | Secrets manager | Issue references/access grants |
| Vulnerability findings | Scanner/Security platform | Aggregate findings and gate |
| Incident/on-call | Incident management system | Route and link context |
| Cost actuals | Billing/FinOps source | Attribute/show back |

### 9.2. IDP giữ projection, không copy toàn bộ authority

Có thể lưu projection để search/dashboard nhanh, nhưng phải có source reference, observedAt và sync status. Projection stale không được dùng thay authority cho permission decisions.

### 9.3. Single writer per field

Một field authoritative nên có một writer chính. Ví dụ branch protection do Git provider policy automation sở hữu; IDP chỉ request thay đổi qua workflow. Không để portal và CI cùng ghi mà không có precedence.

### 9.4. Desired và observed state

Lưu desired state, provider-applied state và observed state riêng khi semantics khác nhau. Reconciliation phát hiện drift, nhưng không tự ghi đè field từ nguồn không có authority.

### 9.5. Conflict resolution

Khi hai nguồn mâu thuẫn:
1. Xác định field authority.
2. Kiểm tra source version và timestamps.
3. Kiểm tra operation/audit liên quan.
4. Đánh dấu conflict.
5. Hạn chế action có risk nếu ownership/policy chưa rõ.
6. Sửa source có thẩm quyền.
7. Reconcile projections và provider.
8. Ghi audit.

Không dùng last-write-wins làm quy tắc chung cho owner, cost center, classification hoặc permissions.

## 10. Identity, authorization và trust giữa các tools

Integration thường dùng service accounts hoặc OAuth clients. Nếu scope quá rộng, IDP có thể trở thành đường truy cập xuyên suốt tới toàn bộ toolchain.

### 10.1. Human identity và delegated access

Có thể dùng OAuth/OIDC delegation để thao tác theo user hoặc workload identity của platform. Chọn mô hình theo audit và capability:
- User-delegated action khi tool cần ghi nhận người thực hiện.
- Platform service identity cho automation có scope hẹp.
- Approval identity riêng cho privileged actions.

Không dùng một global token chia sẻ giữa mọi workflow.

### 10.2. Workload identities

Mỗi adapter/worker có identity riêng theo capability và environment. Credential cần audience, scopes, expiry, rotation và revocation. CI build identity không mặc định có quyền deploy production.

### 10.3. Authorization ở destination

Portal đã kiểm tra quyền vẫn chưa đủ. Tool đích hoặc adapter phải xác minh target scope và operation. Không tin tenant ID hoặc repository path do client tự gửi.

### 10.4. Secret storage

Lưu credential integration trong secrets manager, không trong workflow YAML, repository hoặc logs. Có inventory owner, expiry, rotation, break-glass và access audit.

### 10.5. Least privilege và blast radius

Một Git integration có thể chỉ cần tạo repository trong một organization/project. Kubernetes adapter chỉ cần namespace-scoped actions nếu có thể. Cloud provisioning identity phải bị giới hạn account/region/resource types.

### 10.6. Credential lifecycle

- Provision qua approved process.
- Rotate theo policy.
- Detect expiry/revocation.
- Disable integration khi owner/tool account bị deactivated.
- Reconcile permissions sau ownership transfer.
- Remove webhook/app grants khi decommission.

## 11. Data mapping, metadata và schema evolution

Các tools có taxonomy khác nhau: project/group, repository/team, namespace/cluster, environment/stage. IDP cần mapping rõ và có version.

### 11.1. Mapping contract

Ví dụ:
- IDP tenant → Git organization/project namespace.
- IDP service ID → catalog entity/repository metadata.
- Owner team ID → provider team/group.
- Environment → deployment target/cluster.
- Resource class → IaC module/profile.
- Data classification → storage/network policy profile.

Không suy ra owner từ repository name hoặc environment từ branch name nếu không có contract được quản trị.

### 11.2. Canonical IDs và external IDs

Giữ logical IDs ổn định, lưu external IDs từ từng tool. Rename repository không được làm mất service identity. Nếu provider resource được recreate, external ID đổi nhưng logical binding và history phải được cập nhật.

### 11.3. Schema versioning

- Version canonical model và adapter contracts.
- Thêm field optional trước khi bắt buộc.
- Dùng dual-read/dual-write có thời hạn khi migrate.
- Backfill và validate.
- Deprecate field cũ sau khi consumers migrate.
- Không đổi semantics field mà không tăng version.

### 11.4. Unknown fields

Không pass-through mọi metadata vào provider. Reserved fields cần authority; custom labels cần namespace, schema, size và privacy limits. Unknown fields có thể reject hoặc quarantine.

### 11.5. Data minimization

Chỉ lưu metadata cần cho journey, audit và operations. Không copy secrets, raw source code, customer payload hoặc security findings nhạy cảm vào portal summary nếu không cần.

## 12. Reliability và failure handling cho integration

Một IDP phụ thuộc nhiều hệ thống nên failure của một tool không được biến thành trạng thái thành công giả hoặc làm nghẽn toàn bộ platform.

### 12.1. Dependency classification

| Dependency | Hành vi khi unavailable |
| --- | --- |
| Identity provider | Chặn action cần xác minh identity; giữ degraded read-only nếu an toàn |
| Service catalog | Không tạo/update ownership nếu không xác minh authority |
| Git provider | Queue operation hoặc báo unavailable; không tạo duplicate |
| CI platform | Theo dõi operation pending; không báo deployment success |
| Registry | Không deploy artifact chưa được xác minh |
| Secrets manager | Không fallback sang plaintext hoặc static secret |
| Cloud/Kubernetes | Async retry có budget, idempotency và cleanup |
| Observability | Resource có thể provision nhưng không đánh dấu fully ready nếu telemetry là required |
| Ticket/approval system | Pause privileged workflow; hiển thị approver/queue |
| Billing source | Hiển thị cost stale/unknown, không tự gán |

### 12.2. Timeouts và retries

Mỗi adapter cần connect/read timeout, bounded retry, exponential backoff, jitter và retryable error classification. Không retry non-idempotent create nếu chưa reconcile outcome trước.

### 12.3. Circuit breaker và bulkhead

Nếu CI platform đang outage, chỉ queue các journeys phụ thuộc CI; không để worker pool đó chiếm hết capacity của provisioning hoặc catalog. Tách queues/concurrency theo dependency và tenant.

### 12.4. Partial success và compensation

Nếu repo tạo xong nhưng catalog registration thất bại, operation phải ghi partial state. Có thể retry catalog step hoặc cleanup repo nếu policy yêu cầu. Compensation không phải lúc nào cũng là delete; cần lifecycle-specific decision.

### 12.5. Reconciliation

Periodic reconciliation so desired, provider state và IDP projection. Phát hiện webhook bị mất, stale status, orphan resources và ownership mismatch. Không tự sửa conflict critical bằng last-write-wins.

### 12.6. Degraded mode

Nêu rõ action nào được tiếp tục khi tool unavailable. Read-only discovery có thể vẫn dùng cache; create resource hoặc production deploy cần authority hiện hành. Hiển thị freshness và next action.

## 13. Security và supply-chain integration

IDP nên tận dụng các công cụ security hiện có, đồng thời đưa kết quả vào policy gates có semantics rõ.

### 13.1. Source scanning

Kết nối SAST, secret scanning, dependency scanning và license checks với repository/CI. Bind kết quả vào commit SHA, branch và pipeline run. Scan cũ không chứng minh revision mới an toàn.

### 13.2. Artifact provenance

Bind image/package digest với build identity, source revision, pipeline run và signing attestation. Deployment chỉ nên tham chiếu artifact đã qua required checks.

### 13.3. Policy evaluation

IDP có thể aggregate policy outcomes, nhưng cần biết source và policy version. Phân biệt:
- Scanner finding.
- Policy decision.
- Approved exception.
- Runtime observation.
- Remediation status.

### 13.4. Không nhân bản scanner

Nếu scanner hiện có đáp ứng coverage, evidence và API needs, tích hợp nó. Chỉ thay scanner khi có gap rõ như thiếu support, accuracy, coverage hoặc unacceptable cost/risk.

### 13.5. Security event routing

Finding cần map tới service owner và incident process. Không gửi mọi finding vào một queue chung mà không có severity, owner và SLA.

## 14. Observability và trạng thái journey xuyên toolchain

Developer cần thấy một trạng thái thống nhất dù các bước chạy ở nhiều hệ thống.

### 14.1. Correlation model

Dùng:
- journeyId: toàn bộ developer journey.
- operationId: một yêu cầu provisioning/orchestration.
- resourceLogicalId: resource trong IDP.
- providerExternalId: ID trong tool đích.
- traceId: distributed trace.
- sourceEventId: event từ hệ thống chuyên trách.

Truyền correlation context qua API, queue, webhook và logs.

### 14.2. Status aggregation

Một journey có thể có các state:
- Repository created.
- CI configured.
- Resource provisioning pending.
- Deployment syncing.
- Runtime healthy.
- Observability bootstrap pending.

Aggregate state cần semantics rõ. “Succeeded” chỉ được dùng khi definition of done đạt, không phải khi bước đầu tiên hoàn tất.

### 14.3. Dashboard và deep links

Portal có thể hiển thị summary, timeline và next action; deep link tới Git, CI, CD, registry, logs và incidents. Không cần replicate toàn bộ chức năng chuyên biệt của mỗi tool.

### 14.4. Data freshness

Mỗi projection cần lastSyncedAt/observedAt và source. Nếu webhook mất hoặc polling chậm, hiển thị stale. Không để status cũ tạo cảm giác mọi thứ đang healthy.

### 14.5. Operational telemetry

Theo dõi adapter latency/error, provider rate limits, queue age, webhook delivery, reconciliation drift, credential expiry và integration health theo tenant/dependency.

## 15. Developer experience: một journey liền mạch qua nhiều tools

Integration thành công khi developer không phải học cấu trúc nội bộ của mọi hệ thống để hoàn thành công việc.

### 15.1. Một entry point, nhiều specialist systems

Portal/CLI có thể:
- Khám phá supported capabilities.
- Thu thập input tối thiểu.
- Resolve ownership/defaults.
- Gọi workflow.
- Hiển thị progress và outcome.
- Link tới specialist tool khi cần thao tác chuyên sâu.

### 15.2. Không che mất control

Developer vẫn cần hiểu:
- Repository nằm ở đâu.
- Pipeline nào đang chạy.
- Resource nào được tạo.
- Environment/region nào.
- Ai là owner.
- Cost/lifecycle ra sao.
- Approval nào còn pending.

Abstraction tốt làm workflow dễ hơn mà không làm resource trở nên vô hình.

### 15.3. Error message thống nhất

Chuẩn hóa error codes và actionable guidance, nhưng giữ diagnostic link tới tool gốc. Ví dụ: “CI permission denied” nên nêu pipeline identity và bước xử lý, không chỉ trả “Internal error”.

### 15.4. Tránh portal hopping

Nếu developer phải rời portal để mở năm tool và nhập lại cùng thông tin, integration chưa giảm friction đủ. Deep links hữu ích, nhưng các bước thường xuyên nên được orchestrate hoặc preconfigure.

### 15.5. Progressive disclosure

Người mới chỉ thấy input cần thiết; expert có thể xem advanced configuration và specialist tool. Không expose toàn bộ provider settings trong default journey.

## 16. Governance và ownership của integration

Mỗi integration là một sản phẩm kỹ thuật cần owner, lifecycle, support và contract.

### 16.1. Integration owner

Chịu trách nhiệm:
- Adapter implementation.
- Credential lifecycle.
- API compatibility.
- Error mapping.
- Rate limits/retries.
- Security review.
- Observability.
- Documentation.
- Deprecation/migration.

### 16.2. Tool owner

Tool owner chịu trách nhiệm availability, permissions, API lifecycle, support và change notifications. Integration owner cần có contact/escalation path.

### 16.3. RACI minh họa

| Hoạt động | Platform integration owner | Tool owner | Security | Product/journey owner |
| --- | --- | --- | --- | --- |
| Contract design | Responsible | Consulted | Consulted | Accountable |
| Credential approval | Responsible | Consulted | Accountable | Informed |
| Adapter release | Accountable | Consulted | Consulted | Informed |
| Tool outage | Consulted | Accountable | Informed | Informed |
| Journey outcome | Responsible | Consulted | Consulted | Accountable |
| Deprecation | Responsible | Responsible | Consulted | Accountable |

Điều chỉnh RACI theo tổ chức; tránh để một integration service account tự approve quyền của chính nó.

### 16.4. Contract/change management

Theo dõi API versions, breaking changes, rate limit changes, webhook schemas, maintenance windows và deprecation dates. Tool owner cần thông báo thay đổi đủ sớm để adapter owner kiểm thử.

### 16.5. Integration catalog

Catalog nên lưu tool, capability, owner, endpoint, auth model, data classification, scopes, version, SLO, support và lifecycle state. Không lưu secret values trong catalog.
## 17. Quyết định build, buy, integrate hay replace

Đánh giá nên so sánh các options có thể tạo cùng outcome, không chỉ so sánh danh sách feature.

### 17.1. Các lựa chọn

- **Integrate:** dùng API/event hiện có và đưa vào journey.
- **Build adapter:** chuẩn hóa contract, auth, errors và lifecycle.
- **Extend:** thêm plugin, module hoặc workflow vào tool hiện tại.
- **Buy:** chọn sản phẩm thương mại/managed service đáp ứng capability.
- **Build:** phát triển capability riêng khi có differentiator hoặc requirement đặc thù.
- **Replace:** chuyển khỏi tool hiện tại sang option khác.
- **Retire:** ngừng capability/tool không còn nhu cầu hoặc đã được thay thế.

### 17.2. Evaluation dimensions

| Dimension | Câu hỏi |
| --- | --- |
| Functional fit | Có đáp ứng job và workflow không? |
| API/automation | Có interface ổn định, event và lifecycle không? |
| Security | Identity, audit, secrets và isolation có đạt? |
| Reliability | SLO, DR, support và failure modes ra sao? |
| Developer experience | Có giảm friction và handoffs không? |
| Interoperability | Có tích hợp với hệ sinh thái hiện tại? |
| Portability | Data/config có export được? |
| Vendor risk | Lock-in, roadmap, licensing và support? |
| TCO | License, infra, engineering, operations và failure cost? |
| Migration risk | Data, identity, resources và workflow chuyển thế nào? |
| Strategic fit | Capability có phải differentiator của tổ chức? |

### 17.3. Khi nào integrate là lựa chọn hợp lý?

- Tool có API được hỗ trợ.
- Capability đáp ứng requirements.
- Tool owner có support và roadmap.
- Integration có thể enforce security và data boundaries.
- Developer journey có thể được thống nhất qua orchestration.
- Chi phí adapter thấp hơn chi phí vận hành một replacement.

### 17.4. Khi nào build?

- Capability tạo khác biệt cho developer workflow.
- Không có sản phẩm phù hợp với requirement cốt lõi.
- Tổ chức có ownership và năng lực vận hành lâu dài.
- Có thể xây contract ổn định và giới hạn scope.
- TCO và risk được chứng minh tốt hơn.

Không build chỉ vì API của tool hiện tại chưa được hiểu hoặc chưa có integration owner.

### 17.5. Khi nào replace?

- Tool không còn được support hoặc có security risk không thể xử lý.
- API/automation không đáp ứng journey quan trọng.
- Reliability/support không đạt yêu cầu và không có remediation khả thi.
- Data portability hoặc governance không thể đáp ứng.
- Cost/license/operational burden vượt value.
- Một capability mới có migration path và outcome rõ ràng.

### 17.6. Khi nào chưa nên replace?

- Chỉ vì UI cũ.
- Chỉ vì một team thích vendor khác.
- Chỉ vì muốn chuẩn hóa công nghệ.
- Chưa đo current tool performance.
- Chưa biết integrations và downstream consumers.
- Replacement chưa có owner hoặc support model.
- Chưa có data export/rollback plan.

## 18. Tính tổng chi phí của integration và replacement

Chi phí không chỉ là license hoặc engineering effort ban đầu. Integration có chi phí duy trì; replacement có chi phí chuyển đổi và rủi ro gián đoạn.

### 18.1. TCO model

\[
TCO = License + Infrastructure + Integration + Operations + Security + Support + Migration + ExpectedFailureCost
\]

### 18.2. Chi phí integration

- Adapter development và maintenance.
- Credential provisioning/rotation.
- API version upgrades.
- Rate-limit handling.
- Monitoring và on-call.
- Data mapping/reconciliation.
- Contract testing.
- Vendor support dependencies.
- Tool-specific exception handling.

### 18.3. Chi phí replacement

- New product/license/infrastructure.
- Rebuild workflows and integrations.
- Data migration and validation.
- User training/change management.
- Parallel run.
- Downtime or delivery disruption.
- Resource/identity transfer.
- Decommission and retention.
- Exit risk if replacement also fails.

### 18.4. Expected failure cost

Ước lượng xác suất và impact của outage, security incident, data loss, lock-in hoặc operational toil. Ghi assumptions và confidence. Không dùng một con số expected loss có vẻ chính xác nếu dữ liệu không đủ.

### 18.5. Chi phí cơ hội

Nếu platform team dành hai quý để thay CI engine, họ không thể dành capacity cho self-service provisioning hoặc reliability. So sánh cả những outcome khác bị trì hoãn.

### 18.6. Decision record

Ghi option được chọn, rejected alternatives, assumptions, owner, budget, risk acceptance, review date và trigger để xem xét lại. Một quyết định tốt có thể được cập nhật khi evidence mới xuất hiện.

## 19. Thiết kế migration từ tool cũ sang integration hoặc replacement

Migration phải bao gồm workflows, data, identity, integrations và ownership. Đổi endpoint trong portal chỉ là một bước.

### 19.1. Inventory dependency

Tìm:
- API clients và service accounts.
- Webhooks và event subscriptions.
- Scheduled jobs.
- CI scripts và repository templates.
- Dashboards/reports.
- Secrets và certificates.
- Resource IDs và data references.
- Downstream consumers.
- Manual runbooks và support processes.

### 19.2. Migration unit

Có thể chuyển theo:
- Team/cohort.
- Repository/project.
- Environment.
- Resource class.
- Workflow type.
- Region/cell.
- Capability.

Chọn unit đủ nhỏ để rollback và đủ lớn để kiểm tra end-to-end behavior.

### 19.3. Target readiness

Trước khi chuyển:
- API/contract đã ổn định.
- Identity/scopes đã provision.
- Data mapping và source of truth rõ.
- Monitoring/alerts/runbooks sẵn sàng.
- Backup/restore hoặc export/import đã thử.
- Compatibility tests đạt.
- Support owner có mặt.
- Rollback criteria rõ.

### 19.4. Shadow mode

Chạy adapter mới ở read-only hoặc compare mode:
- Đọc resource từ cả source và target.
- So sánh metadata và status.
- So sánh policy/evaluation results.
- Kiểm tra latency/error rates.
- Không thực hiện duplicate writes.
- Ghi mismatch và owner xử lý.

Shadow mode không được dùng hai hệ thống để cùng mutate một resource.

### 19.5. Dual-run có kiểm soát

Nếu cần chạy hai hệ thống song song:
- Chỉ một system là writer cho mỗi field/resource.
- Chọn system of record theo từng phase.
- Có event replication/checkpoint.
- Có conflict detection.
- Xác định cutover timestamp và ownership epoch.
- Không dual-write không idempotent.

### 19.6. Cutover

1. Freeze hoặc coordinate writes cho migration unit.
2. Drain/pause in-flight operations.
3. Export/snapshot state cần chuyển.
4. Import và validate counts/checksums/references.
5. Switch routing/credential authority.
6. Reconcile target với source/provider.
7. Chạy smoke và end-to-end tests.
8. Theo dõi SLO, error, queue và support.
9. Revoke old write credentials sau khi target ổn định.
10. Ghi audit và thông báo cohort.

~~~mermaid
flowchart TD
    Inventory["Inventory consumers and state"] --> Ready["Validate target, identity and contracts"]
    Ready --> Shadow["Shadow read and compare"]
    Shadow --> Match{"Parity and gates pass?"}
    Match -->|No| Fix["Fix mapping or stop migration"]
    Fix --> Shadow
    Match -->|Yes| Freeze["Freeze/drain source writes"]
    Freeze --> Transfer["Transfer state and ownership epoch"]
    Transfer --> Switch["Switch routing and writer authority"]
    Switch --> Verify["Verify outcomes, SLO and audit"]
    Verify --> Stable{"Stable within window?"}
    Stable -->|Yes| Revoke["Revoke old credentials and retire source"]
    Stable -->|No| Recover["Rollback or forward-fix by data boundary"]
~~~

### 19.7. Rollback và forward-fix

Rollback cần biết data divergence, operations đã chạy và resource nào đã thay đổi. Nếu target đã nhận writes mới, quay lại source có thể làm mất dữ liệu. Định nghĩa point-of-no-return; sau đó có thể phải forward-fix và reconcile thay vì rollback đơn giản.

## 20. Decommission tool cũ an toàn

Tool cũ không nên bị tắt ngay sau khi một cohort chuyển thành công.

### 20.1. Decommission gates

- Không còn active users/workflows trong scope.
- Không còn API clients hoặc service accounts cần thiết.
- Webhooks/subscriptions đã chuyển.
- Data và audit retention được đáp ứng.
- Exports/backups có thể truy cập.
- Resource ownership và support đã chuyển.
- License/contract termination date rõ.
- Downstream consumers xác nhận không còn dependency.
- Security review xác nhận credential/revocation.
- Rollback window đã kết thúc.

### 20.2. Archive và delete

Archive repository, configuration, logs hoặc audit theo retention. Không xóa dữ liệu chỉ để giảm chi phí nếu còn legal hold hoặc operational need.

### 20.3. Revoke credentials

Sau cutover và validation:
- Revoke tokens, OAuth apps và service accounts cũ.
- Xóa webhook secrets.
- Rotate credentials có thể bị chia sẻ.
- Xác minh không có scheduled jobs dùng identity cũ.
- Theo dõi authentication failures để phát hiện dependency còn sót.

### 20.4. Communicate retirement

Thông báo:
- Ngày ngừng nhận request mới.
- Ngày read-only.
- Ngày decommission.
- Migration guide.
- Support contact.
- Exception process.
- Nơi tìm historical records.

## 21. Rollout integration theo waves

Không tích hợp toàn bộ toolchain cùng lúc. Mỗi wave nên tạo một outcome hoàn chỉnh cho một journey hoặc cohort.

### 21.1. Waves gợi ý

1. Inventory và contract discovery.
2. Read-only catalog/status integration.
3. Một self-service workflow với một toolchain profile.
4. Pilot với design partners.
5. Mở rộng cohort và thêm capability.
6. Chuẩn hóa integration catalog và operations.
7. Replace/retire tool chỉ khi có evidence và migration readiness.

### 21.2. Readiness gates

Trước mỗi wave:
- Tool owner và integration owner xác nhận.
- Auth scopes và secrets được review.
- Contract tests đạt.
- Rate limits/capacity được kiểm tra.
- Failure modes và degraded behavior được thử.
- Observability và support có.
- Developer docs và fallback sẵn sàng.

### 21.3. Release rings

Có thể triển khai adapter theo sandbox, internal, pilot, general availability. API breaking changes cần canary, version pinning và rollback.

### 21.4. Không nhân rộng integration chưa ổn định

Nếu một adapter tạo duplicate resources hoặc status sai ở pilot, xử lý root cause trước khi thêm nhiều tenants. Tăng cohort chỉ làm blast radius lớn hơn.

## 22. Metrics đánh giá hiệu quả integration-first

Cần đo developer outcome, integration quality và chi phí vận hành.

### 22.1. Developer outcome

- Time-to-first-usable-service.
- Number of handoffs.
- Manual steps/interventions.
- Journey completion and repeat usage.
- Portal hopping/copy-paste.
- Developer satisfaction.
- Time spent waiting for approvals/provisioning.

### 22.2. Integration quality

- Adapter success/error rate.
- p50/p95 API latency.
- Webhook delivery lag.
- Event processing lag.
- Polling/API quota consumption.
- Reconciliation mismatch rate.
- Credential expiry incidents.
- Contract compatibility failures.
- Partial operation and duplicate resource rate.

### 22.3. Operational metrics

- On-call pages attributable to integration.
- Mean time to detect/recover dependency outage.
- Queue age and retry volume.
- Manual reconciliation effort.
- Tool availability/SLO.
- Upgrade/deprecation lead time.
- Support tickets per journey.

### 22.4. Economics and portfolio health

- Cost per successful journey.
- Adapter maintenance hours.
- License utilization.
- Duplicate capability count.
- Integration coverage.
- Number of unsupported/manual workflows.
- Migration progress and rollback rate.
- Retired credentials/dependencies.

### 22.5. SLO minh họa

- 99% integration operations có correlation ID và audit.
- 99% provisioning commands không tạo duplicate resources khi retry.
- Webhook lag p95 nằm trong target đã thỏa thuận với tool owner.
- 100% integration credentials có owner, scope và rotation path.
- 100% production adapters có contract tests và runbook.
- Reconciliation critical drift được phát hiện trong freshness window.
- Journey completion cải thiện mà không làm security/operational guardrails xấu đi.

Các con số cụ thể cần dựa trên provider/tool SLO và pilot baseline. Không đặt target thấp hơn khả năng API hoặc event delivery của dependency.

## 23. Tình huống: tích hợp toolchain hiện có để tạo service mới

### 23.1. Bối cảnh

Northstar Retail có:
- GitLab Enterprise quản lý source repositories.
- Jenkins chạy CI pipelines.
- Harbor lưu container images.
- Argo CD triển khai Kubernetes workloads.
- Vault quản lý secrets.
- Prometheus/Grafana cung cấp metrics và dashboards.
- Một service catalog nội bộ quản lý ownership.

Developer phải mở nhiều ticket và copy cấu hình từ service cũ để tạo HTTP service mới. Platform team đề xuất xây IDP.

### 23.2. Discovery và capability mapping

Team phát hiện:
- GitLab API tạo repo và configure branch protection được hỗ trợ.
- Jenkins có shared pipeline libraries nhưng trigger/status APIs chưa thống nhất.
- Harbor có API và image digest metadata.
- Argo CD có application sync/health status.
- Vault hỗ trợ Kubernetes auth và scoped policies.
- Service catalog có API nhưng thiếu một số lifecycle events.
- Prometheus/Grafana có provisioning APIs cho dashboards.

### 23.3. Integration strategy

- Portal/API là entry point và resolve tenant/owner.
- GitLab adapter tạo repository từ approved template.
- Jenkins adapter trigger pipeline và track run.
- Harbor adapter bind image digest.
- Argo CD adapter request sync và read health.
- Vault integration tạo workload policy/secret references.
- Catalog adapter đăng ký service và metadata.
- Observability integration bootstrap dashboards/alerts.

Không thay Jenkins, Harbor, Argo CD hoặc Vault trong MVP.

### 23.4. Rủi ro cần xử lý

- Jenkins API status không có event đủ tin cậy: dùng polling bounded.
- GitLab repo creation timeout: reconcile theo idempotency key/name binding.
- Argo CD sync success chưa chắc runtime healthy: đọc health state.
- Vault policy sai scope: security test với workload identity.
- Catalog webhook bị mất: periodic reconciliation.
- Shared CI queue bị preview workload chiếm: per-team concurrency.

### 23.5. Pilot scope

Một HTTP service profile, ba backend teams, staging environment, một GitLab group, một Jenkins folder và một Argo CD project. Định nghĩa completion là service healthy, owner đúng, image digest có provenance, endpoint/logs/metrics tìm được.

### 23.6. Kết quả giả định

Sau pilot:
- Repository và catalog registration tự động.
- Manual ticket giảm.
- Developer theo dõi được journey trong portal.
- Pipeline và deployment status được nối bằng operation/correlation IDs.
- Hai lỗi chính được phát hiện: Jenkins rate limit và Vault policy mapping.
- Không có nhu cầu thay CI/CD tools trong scope pilot.

Số liệu trên là ví dụ minh họa. Kết luận thực tế phải dùng telemetry, ticket data và feedback của cohort.

### 23.7. Quyết định

Tiếp tục tích hợp Jenkins bằng bounded polling và cải thiện adapter rate-limit handling; chuẩn hóa Vault policy mapping; mở thêm cohort sau khi contract/security tests đạt. Đánh giá lại CI platform ở một decision record riêng nếu requirements hoặc TCO thay đổi.

### 23.8. Bài học

- Tận dụng capability chuyên trách hiện có giúp giảm migration risk.
- IDP tạo giá trị ở orchestration, policy và developer journey.
- Status phải phản ánh state thật từ từng tool.
- Adapter cần owner, contract tests và rate limits.
- Không thay thế diện rộng khi integration đã đáp ứng outcome.

## 24. Bài tập: lập chiến lược integration-first cho IDP

**Bối cảnh:** Một tổ chức đang dùng GitHub Enterprise, GitHub Actions, Terraform Cloud, Kubernetes, Vault, Datadog, Jira Service Management và một CMDB nội bộ. Developer phải thao tác qua nhiều portal và ticket. IDP mới chỉ có service catalog beta và một self-service API.

### 24.1. Nhiệm vụ

1. Inventory tools, capabilities, owners và workflows.
2. Xác định source of truth cho identity, service, repo, build, artifact, deployment, secrets và runtime.
3. Map current journey và pain points.
4. Tạo capability matrix và gap analysis.
5. Chọn keep/integrate/extend/wrap/replace/retire cho từng capability.
6. Thiết kế integration architecture và adapters.
7. Xác định API/event/webhook/polling pattern.
8. Thiết kế identity, authorization và secret lifecycle.
9. Xây canonical metadata model và external ID mappings.
10. Định nghĩa idempotency, retry, partial failure và reconciliation.
11. Thiết kế pilot journey từ service creation tới healthy staging deployment.
12. Đặt SLO/metrics và support model.
13. So sánh TCO integration với replacement.
14. Lập migration/decommission plan cho một tool nếu cần.
15. Viết contract, security và resilience tests.

### 24.2. Gợi ý hướng giải

- Không mặc định thay mọi tool vì muốn một portal.
- Dùng system of record hiện tại nếu authority và API đáp ứng.
- Xây adapters theo capability contracts và giữ vendor-specific logic ở boundary.
- Dùng async operations cho provisioning/deploy.
- Bảo vệ source of truth và tránh dual-write.
- Chỉ replace khi có gap/risk/TCO được chứng minh.
- Pilot một journey hoàn chỉnh trước khi mở rộng toolchain coverage.
- Đo developer outcomes cùng integration/operational costs.

## 25. Game day: một tool tích hợp bị outage giữa journey

### 25.1. Giả thuyết

“Khi một dependency như CI hoặc source control tạm thời unavailable, IDP hiển thị trạng thái đúng, không tạo duplicate resources, bảo toàn operation state và có thể tiếp tục journey sau khi dependency phục hồi.”

### 25.2. Chuẩn bị

- Staging tenant và service test.
- Một journey đã tích hợp Git provider, CI, registry và deployment tool.
- Adapter metrics, operation store, event logs và correlation IDs.
- Rate-limit/error simulation hoặc test endpoint.
- Runbook retry/reconcile/compensation.
- Stop condition nếu có cross-tenant hoặc production impact.

### 25.3. Các bước

1. Bắt đầu journey tạo service.
2. Cho repository creation thành công.
3. Làm CI API timeout hoặc trả rate limit.
4. Xác minh operation pending/retryable, không báo journey completed.
5. Gửi lại request cùng idempotency key.
6. Kiểm tra không có duplicate repository hoặc pipeline.
7. Khôi phục CI và xử lý retry theo budget.
8. Theo dõi artifact digest và deployment state.
9. Làm mất một webhook status event.
10. Chạy polling/reconciliation và khôi phục projection.
11. Xác minh runtime health trước khi đánh dấu complete.
12. Đối chiếu audit, identity scopes và provider state.
13. Thu thập adapter latency/error/queue metrics.
14. Ghi action items và retest.

### 25.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Dependency isolation | CI outage không làm catalog/provisioning workers nghẽn |
| State accuracy | Journey không báo success giả |
| Idempotency | Retry không tạo duplicate |
| Recovery | Dependency phục hồi và workflow tiếp tục |
| Reconciliation | Webhook mất được bù bằng polling/scan |
| Identity | Adapter chỉ dùng scope đã cấp |
| Audit | Operation và source events nối được |
| Developer experience | Error có next action rõ |
| Runtime verification | Completion dựa trên healthy observed state |
| Operations | Runbook, alert và owner xử lý được |

## 26. Anti-pattern khi tích hợp toolchain

### 26.1. Xây lại mọi chức năng trong portal

Tạo thêm một bộ công cụ trùng lặp và tăng maintenance. **Tập trung orchestration và developer journey**.

### 26.2. Tích hợp bằng cách gọi API trực tiếp từ frontend

Credential và authorization dễ bị lộ hoặc bypass. **Đi qua backend adapters có scope**.

### 26.3. Một service account admin cho mọi tool

Blast radius lớn và audit kém. **Identity riêng theo adapter/capability/environment**.

### 26.4. Dual-write không có source of truth

Metadata drift và race conditions. **Single writer per field, explicit authority**.

### 26.5. Đồng bộ mọi thứ vào một database

Tạo stale copies và data governance burden. **Lưu projection tối thiểu có provenance**.

### 26.6. Webhook được coi là tuyệt đối

Event có thể duplicate, trễ hoặc mất. **Verify signature và periodic reconciliation**.

### 26.7. Polling không có rate budget

Có thể làm cạn provider quota. **Backoff, jitter, pagination và per-tenant limits**.

### 26.8. Retry create mà không idempotency

Sinh repository/resource trùng. **Idempotency key và reconcile ambiguous outcomes**.

### 26.9. Status tổng hợp che trạng thái từng tool

Developer không biết bước nào lỗi. **Timeline và source-aware status**.

### 26.10. Replace vì UI cũ

Chi phí migration có thể lớn hơn value. **Đánh giá capability, API, risk và TCO**.

### 26.11. Không có integration owner

Credential hết hạn, API đổi nhưng không ai xử lý. **Gán owner, on-call và lifecycle**.

### 26.12. Decommission ngay sau pilot

Consumer ẩn có thể bị hỏng. **Inventory, parallel run và decommission gates**.

### 26.13. Plugin không có contract/version

Compatibility trở nên khó đoán. **Contract tests và release policy**.

### 26.14. Tích hợp scanner nhưng không bind artifact

Evidence scan có thể không thuộc image đang deploy. **Bind commit, digest, signer và deployment revision**.

### 26.15. Portal che specialist tool hoàn toàn

Developer mất visibility và control khi cần debug. **Summary thống nhất kèm deep links và provenance**.

## 27. Checklist trước khi đưa integration vào production

1. Capability và user outcome có rõ?
2. Tool hiện có và owner đã inventory?
3. Source of truth từng field đã xác định?
4. API/event contract có support và version?
5. Adapter có owner và lifecycle?
6. Human/workload identity có scope hẹp?
7. Credential được lưu/rotate/revoke an toàn?
8. Tenant binding được xác minh ở backend/destination?
9. Canonical model và external IDs có mapping?
10. Schema evolution/unknown fields có rules?
11. Idempotency và duplicate handling có?
12. Timeout/retry/backoff/rate limits có?
13. Webhook signature/replay/order có?
14. Polling có budget và jitter?
15. Partial success/compensation có?
16. Desired/observed/projection có tách?
17. Reconciliation và drift detection có?
18. Logs/metrics/traces có correlation IDs?
19. Error mapping và developer guidance có?
20. Secrets và sensitive data không xuất hiện trong logs?
21. Security/supply-chain evidence có bind đúng artifact?
22. Contract/integration/resilience tests đạt?
23. Degraded mode và fallback có?
24. Support/on-call/runbook có?
25. SLO và capacity dependency có?
26. Developer journey được usability test?
27. Manual interventions có được đo?
28. Cost/license/operations có được tính?
29. Migration/rollback/decommission có kế hoạch?
30. Tool owner và platform owner đã chấp thuận?

## 28. Checklist trước khi thay thế hoặc retire một tool

1. Gap hoặc risk của tool hiện tại có evidence?
2. Integration/extension có được đánh giá?
3. Alternatives có đáp ứng functional/security/SLO?
4. TCO có tính engineering, operations và failure cost?
5. Vendor/license/support constraints đã xem?
6. Data export và history retention có?
7. API clients, service accounts, webhooks và jobs đã inventory?
8. Resource ownership và external IDs đã map?
9. Migration cohort/unit rõ?
10. Source/destination writer authority rõ?
11. Shadow/parallel validation có?
12. Cutover và rollback/forward-fix có?
13. In-flight operations được xử lý?
14. User training và support có?
15. Downstream consumers xác nhận?
16. Credentials cũ được revoke?
17. Data/archive/retention có?
18. Decommission date và communication có?
19. Post-migration SLO và adoption có?
20. Exit/contingency plan cho replacement có?

## 29. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tích hợp công cụ hiện có là cách tiếp cận thực tế để xây dựng một developer journey thống nhất mà không tạo thêm các hệ thống trùng lặp. Hãy bắt đầu bằng inventory toolchain và capability map, xác định source of truth và owner, rồi chọn keep, integrate, extend, wrap, consolidate, replace hoặc retire theo evidence. IDP thường tạo giá trị ở orchestration, policy, metadata, lifecycle và developer experience; các hệ thống chuyên trách tiếp tục thực thi capability mà chúng sở hữu tốt.

Một integration đáng tin cậy cần **contract rõ → adapter có owner → identity least privilege → source of truth đơn nhất → idempotency/retry/reconciliation → observability và audit → support/degraded mode → migration/decommission có kiểm soát**. Portal có thể là một entry point chung, nhưng không nên che mất state, authority hoặc chuyên môn của tool đích. Khi tool hiện tại có API và operational fit tốt, hãy tích hợp trước; khi có gap không thể xử lý hợp lý hoặc risk/TCO vượt ngưỡng, mới xây hoặc thay thế theo từng cohort với rollback và exit plan.

Mục tiêu là để developer hoàn thành công việc qua một golden path nhất quán, trong khi tổ chức giữ được investment, ownership và reliability của hệ sinh thái hiện tại. Tích hợp tốt làm giảm handoffs và context switching; nó cũng làm rõ dữ liệu nào thuộc hệ thống nào, ai chịu trách nhiệm khi dependency lỗi và cách chuyển đổi khi một công cụ cần được thay thế.
