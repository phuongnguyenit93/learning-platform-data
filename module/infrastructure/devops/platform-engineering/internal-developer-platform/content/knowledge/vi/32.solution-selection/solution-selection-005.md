# Phân biệt chọn portal với hoàn thiện các khả năng của IDP

## 1. Vì sao cần tách quyết định chọn portal khỏi quyết định xây IDP?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Một IDP hoàn chỉnh cần nhiều capability phối hợp: service catalog, templates, self-service APIs, workflow orchestration, identity, policy guardrails, provisioning, CI/CD, runtime integration, observability, lifecycle management và vận hành nền tảng.

Portal thường là bề mặt người dùng nhìn thấy đầu tiên. Nó cung cấp navigation, search, forms, catalog views, links, dashboards và đôi khi cả workflow UI. Vì vậy, tổ chức dễ đồng nhất việc mua hoặc triển khai một developer portal với việc đã có Internal Developer Platform. Nhưng portal chỉ có thể cung cấp giá trị thực khi các capability phía sau thực sự tồn tại, có owner, contract, quyền hạn và khả năng vận hành.

Một portal đẹp có thể hiển thị nút “Create service”, nhưng nút đó không tự tạo repository, cấp workload identity, provision namespace, cấu hình CI/CD, đăng ký service owner, áp policy hoặc cung cấp runbook. Nếu các bước này vẫn phụ thuộc vào ticket, script cá nhân và thao tác thủ công không có trạng thái, portal chỉ tạo một lớp giao diện mới cho quy trình cũ.

Ngược lại, một tổ chức có thể đã có nhiều capability tốt nhưng developer phải tự tìm Git, CI, cloud console, Kubernetes dashboard, secrets manager và observability. Khi đó, portal có thể tạo một entry point thống nhất, liên kết workflow và làm rõ trạng thái mà không cần thay thế các hệ thống chuyên trách.

Ví dụ, công ty đã có GitLab, Jenkins, Terraform, Kubernetes, Vault và Grafana. Mua portal có thể giúp khám phá service, tìm owner, xem dashboard và khởi chạy workflow. Tuy nhiên, để journey tạo service hoạt động thật, platform vẫn cần API xác minh team/identity, template được version, provisioning workflow có idempotency, policy checks, adapter cho CI/runtime, operation status, audit và support. Portal giải quyết discoverability và interaction; capability stack tạo ra outcome.

Bài **“Phân biệt chọn portal với hoàn thiện các khả năng của IDP”** thuộc chương **Lựa chọn giải pháp** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học giúp tổ chức đánh giá đúng phạm vi đầu tư, tránh mua portal rồi kỳ vọng nó tự tạo ra platform, đồng thời tránh xây một portal tùy chỉnh khi nhu cầu thực tế chỉ là tích hợp và cải thiện capability phía sau.

Sau bài học, người đọc có thể:

1. Phân biệt portal, developer platform và IDP capability stack.
2. Mô tả portal tạo giá trị ở discovery, interaction, workflow entry và status visibility.
3. Xác định capability thực thi cần có để hoàn thành golden path end-to-end.
4. Lập capability map và đánh giá maturity/gaps.
5. Đánh giá portal theo khả năng tích hợp, extensibility, security, UX và lifecycle.
6. Quyết định mua, xây, mở rộng hoặc trì hoãn portal dựa trên nhu cầu.
7. Ưu tiên capability theo developer outcome, risk và operational readiness.
8. Thiết kế roadmap từ toolchain hiện tại tới IDP trưởng thành.
9. Đặt metrics để đo outcome của platform thay vì chỉ đo portal usage.

> **Nguyên tắc:** Portal là một sản phẩm giao tiếp và điều phối với developer. IDP là tập hợp các capability có thể thực thi, quản trị và vận hành công việc developer. Chọn portal không đồng nghĩa đã hoàn thiện IDP.

## 2. Định nghĩa portal và IDP capability stack

Cần dùng cùng một vocabulary khi so sánh sản phẩm hoặc thảo luận kiến trúc.

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Developer portal | Entry point và giao diện tương tác | Search, catalog view, forms, dashboards |
| Service catalog | Registry về service, owner, dependencies và lifecycle | Service entity, team ownership |
| Golden path/template | Cách chuẩn được hỗ trợ để tạo hoặc thay đổi service | HTTP service template |
| Self-service API | Contract để yêu cầu capability | Create service, provision database |
| Workflow engine | Điều phối nhiều bước và trạng thái | Repo → policy → namespace → deploy |
| Provisioning capability | Tạo/quản lý resource thực tế | Cloud account, namespace, database |
| Policy engine | Đánh giá/enforce guardrails | Quota, identity, network, compliance |
| Runtime platform | Nơi workload thực thi | Kubernetes, VM, serverless |
| Operations capability | Quan sát, phục hồi và hỗ trợ | SLO, alerts, runbooks, on-call |
| IDP product | Sản phẩm nội bộ kết hợp các capability thành journey | Self-service developer lifecycle |

### 2.1. Portal là một thành phần của sản phẩm IDP

Portal thường quản lý trải nghiệm khám phá và tương tác. Nó có thể tích hợp catalog, docs, templates và workflow forms. Portal không mặc định sở hữu resource state, identity authority, cloud permissions hay runtime lifecycle.

### 2.2. Capability có thể nằm ở nhiều hệ thống

CI/CD có thể do Jenkins hoặc GitHub Actions cung cấp; provisioning có thể dựa trên Terraform/OpenTofu, Crossplane hoặc cloud APIs; policy có thể dùng policy-as-code; observability có thể dựa trên hệ thống hiện tại. IDP cần contract và orchestration để các capability hoạt động cùng nhau.

### 2.3. IDP là product outcome, không phải danh sách component

Một tập hợp portal + catalog + CI + Kubernetes chưa chắc tạo thành IDP nếu developer không thể hoàn thành công việc liền mạch, trạng thái không đáng tin cậy và không ai chịu trách nhiệm end-to-end. Capability phải kết nối thành journey có outcome.

### 2.4. Phân biệt control plane và execution plane

Control plane quản lý intent, identity context, policy, catalog, workflow và operation state. Execution plane thực hiện build, provisioning, deployment và chạy workload. Portal thường nằm ở bề mặt control plane; capability thực thi nằm ở nhiều service và provider khác nhau.

## 3. Portal giải quyết vấn đề gì?

Portal có giá trị rõ ràng khi developer gặp khó khăn trong việc tìm thông tin, hiểu hệ thống và biết nơi bắt đầu.

### 3.1. Discoverability

Developer có thể tìm:
- Service và owner.
- Golden paths và templates.
- APIs và resources được hỗ trợ.
- Documentation và examples.
- Runbooks, dashboards và on-call.
- Platform status và known issues.

### 3.2. Consistent interaction

Portal có thể cung cấp một trải nghiệm nhất quán cho forms, search, navigation, validation messages và workflow status, dù các capability phía sau thuộc nhiều hệ thống.

### 3.3. Context aggregation

Một trang service có thể tổng hợp repository, deployment, runtime health, cost, dependencies, alerts và documentation. Các dữ liệu này cần provenance, freshness và deep links tới source systems.

### 3.4. Guided workflows

Portal có thể hướng developer qua các bước có sẵn: chọn template, nhập thông tin, xem policy summary, submit request, theo dõi operation và tìm next action. Phần thực thi phải do API/workflow/backend có quyền hạn đảm nhiệm.

### 3.5. Self-service entry point

Portal giúp developer khám phá và gọi self-service actions. Nhưng self-service chỉ đúng nghĩa khi request được xác minh, thực thi theo policy, có trạng thái, có recovery và không phụ thuộc vào một người vận hành phải làm thay.

### 3.6. Portal không tự giải quyết

- Không tự tạo cloud resources nếu không có provisioning integration.
- Không tự enforce authorization nếu backend/provider không kiểm tra.
- Không tự chuẩn hóa pipeline nếu chưa có CI/CD capability.
- Không tự bảo đảm runtime reliability.
- Không tự tạo ownership nếu directory/catalog authority chưa rõ.
- Không tự cung cấp on-call, incident response hoặc SLO.
- Không tự bảo đảm cost attribution và resource cleanup.

## 4. Dấu hiệu tổ chức đang cần portal

Không phải mọi tổ chức đều cần mua hoặc xây portal ngay. Một số pain có thể giải quyết bằng docs, CLI, service catalog hiện tại hoặc workflow integration nhỏ.

### 4.1. Portal có thể tạo value khi

- Developer không biết service/tool/capability nào tồn tại.
- Ownership và dependency information rải rác.
- Nhiều entry points và docs trùng lặp.
- Developer phải nhớ nhiều URL và quy trình khác nhau.
- Status của journey nằm ở nhiều nơi.
- Các team cần một interface thống nhất để khám phá và request capability.
- Có đủ backend APIs/workflows để portal kết nối.

### 4.2. Chưa cần portal lớn khi

- Chỉ có một hoặc hai workflows đơn giản.
- Developer đã làm việc tốt qua CLI/API.
- Service catalog hiện tại đáp ứng discovery.
- Pain chính nằm ở provisioning, identity hoặc reliability.
- Backend capability chưa có contract hoặc owner.
- Chưa có người duy trì portal UX/plugin/integrations.
- Portal mới sẽ tạo thêm nơi phải cập nhật metadata.

### 4.3. Portal không phải mục tiêu độc lập

Không đặt mục tiêu “100% developer đăng nhập portal” nếu không gắn với task outcome. Có thể developer dùng CLI hoặc API trực tiếp và vẫn đạt self-service. Portal nên hỗ trợ các cách tương tác phù hợp với persona.

### 4.4. Discovery trước khi mua

Phỏng vấn developers, quan sát journey, đo handoffs, time-to-first-deployment, support tickets và số lần context switching. Tìm pain có thể được giải quyết bằng một interface chung.

## 5. Dấu hiệu tổ chức cần hoàn thiện capability phía sau

Khi developer bấm một nút nhưng vẫn phải mở ticket hoặc chờ operator, vấn đề có thể nằm ở execution capability.

### 5.1. Capability gaps thường gặp

- Không có API để tạo resource.
- API tồn tại nhưng thiếu authorization model.
- Templates không có version hoặc owner.
- Provisioning không idempotent.
- Workflow không lưu operation state.
- Policy chỉ nằm trong tài liệu.
- CI/CD pipeline không có reusable standards.
- Runtime không có quota/isolation.
- Secrets dùng static credentials.
- Observability không liên kết với service identity.
- Cleanup và decommission chưa tự động.
- Không có on-call/runbook cho capability.

### 5.2. Manual work hidden behind portal

Nếu portal nhận request rồi tạo ticket cho operator làm thủ công, đó có thể là bước chuyển tiếp hữu ích nhưng chưa phải self-service automation. Cần công khai trạng thái, owner, SLA và đo manual intervention.

### 5.3. Integration gap

Tool hiện có có thể đủ capability nhưng chưa được kết nối. Khi đó, xây adapter, API contract hoặc event integration có thể mang lại value trước khi mua thêm platform product.

### 5.4. Operational gap

Capability có thể chạy được trong demo nhưng thiếu monitoring, retry, reconciliation, capacity, incident response và release ownership. Hoàn thiện operations thường quan trọng hơn bổ sung portal widgets.

### 5.5. Product gap

Nếu không có journey owner, feedback loop và roadmap, các thành phần kỹ thuật sẽ phát triển rời rạc. IDP cần product management và service ownership, không chỉ engineering integration.

~~~mermaid
flowchart TD
    Pain["Developer pain observed"] --> Discover{"Hard to find services, docs or owners?"}
    Discover -->|Yes| Portal["Improve portal, search and catalog experience"]
    Discover -->|No| Execute{"Can the journey execute end to end?"}
    Execute -->|No| Capability["Invest in API, workflow, provisioning or policy capability"]
    Execute -->|Yes| Integrate{"Are existing tools connected and status trustworthy?"}
    Integrate -->|No| Adapter["Build adapters, contracts and reconciliation"]
    Integrate -->|Yes| Product["Improve journey design, ownership and feedback"]
    Portal --> Measure["Measure completed developer outcome"]
    Capability --> Measure
    Adapter --> Measure
    Product --> Measure
~~~

## 6. Capability map: từ developer intent tới outcome

Capability map giúp phân biệt bề mặt tương tác với chức năng thực thi.

| Layer | Capability | Portal contribution | Backend/platform responsibility |
| --- | --- | --- | --- |
| Discover | Search, catalog, docs | Navigation, search, views | Catalog authority, indexing, ownership |
| Decide | Template/profile selection | Guided choices, explanation | Eligibility, schema, policy constraints |
| Request | Self-service forms | Collect and validate inputs | AuthN/AuthZ, API contract, idempotency |
| Orchestrate | Workflow visibility | Timeline, status, next action | Durable workflow, retries, compensation |
| Provision | Resource requests | Request UI and result links | Cloud/IaC/Kubernetes provider actions |
| Build | CI initiation/status | Trigger and display | Build workers, tests, artifact provenance |
| Deploy | Release controls/status | Approval view, rollout visibility | CD/GitOps, runtime health, rollback |
| Secure | Policy/evidence | Explain decisions/findings | Policy engine, identity, scanning, audit |
| Operate | Service health | Dashboards and runbook links | Telemetry, SLO, alerting, incident response |
| Govern | Ownership/lifecycle | Forms and catalog views | Source of truth, approvals, retention, cost |

### 6.1. Portal contribution và backend responsibility phải tách rõ

Portal có thể hiển thị quota nhưng backend phải enforce quota. Portal có thể hiển thị owner nhưng catalog/directory phải xác định authority. Portal có thể hiển thị “deployment healthy” nhưng status phải lấy từ runtime/CD source và có freshness.

### 6.2. Capability có thể reuse qua nhiều interfaces

Một self-service API có thể được gọi từ portal, CLI, GitOps automation hoặc service integration. Đừng nhúng business logic chỉ trong frontend nếu muốn capability tái sử dụng.

### 6.3. Capability có thể được cung cấp bởi tool hiện tại

Không nhất thiết phải xây từng capability mới. Map hệ thống đang có, kiểm tra API/automation, authority và operational fit rồi quyết định integrate, extend, replace hoặc build.

### 6.4. Ghi capability owner

Mỗi capability cần owner, API/contract, SLO/support expectation, security boundary, release lifecycle và documentation. Nếu không có owner, portal sẽ phơi bày một chức năng không ai bảo đảm.

## 7. Developer journey làm đơn vị đánh giá

Đánh giá portal/capability theo công việc developer cần hoàn thành, không theo số lượng screens hoặc plugins.

### 7.1. Journey tạo service mới

Một journey có thể gồm:
1. Developer khám phá supported profile.
2. Xác minh team identity và eligibility.
3. Chọn template và nhập metadata.
4. Tạo repository và catalog record.
5. Provision staging resource.
6. Cấu hình workload identity/secrets.
7. Tạo CI/CD workflow.
8. Build artifact và deploy.
9. Xác minh runtime health.
10. Tìm endpoint, logs, metrics và runbook.

Portal có thể là entry point và status view. Các bước còn lại cần capability thực thi và integrations có owner.

### 7.2. Journey thay đổi service

Developer cần cập nhật template, resource profile hoặc deployment config; platform cần validate policy, review change, reconcile desired state và cung cấp rollback. Portal có thể hướng dẫn và hiển thị review, nhưng backend phải quản lý lifecycle.

### 7.3. Journey vận hành service

Developer cần xem health, tìm incident, kiểm tra dependencies, rollback hoặc request scale. Portal có thể tổng hợp context; observability, incident management và runtime systems vẫn phải thực hiện công việc chuyên trách.

### 7.4. Journey retire service

Cần xác minh owner, consumers, data retention, dependencies, resource cleanup và audit. Một nút “Delete service” không đủ nếu backend chưa có lifecycle orchestration.

### 7.5. Definition of done

Đánh giá journey hoàn tất khi developer nhận được outcome thực tế, ví dụ service deploy healthy và có owner/telemetry. Portal page load hoặc form submit không phải completion.

## 8. Capability 1: service catalog và ownership

Catalog là nền tảng cho discoverability, routing, policy và lifecycle. Portal thường cung cấp UI, nhưng catalog data model và authority phải được thiết kế riêng.

### 8.1. Catalog cần quản lý

- Stable service identity.
- Display name và description.
- Owning team và service owner.
- Repository và runtime references.
- APIs/components/systems.
- Dependencies và consumers.
- Environment và criticality.
- Lifecycle state.
- Documentation, runbook, dashboard.
- Data classification và cost allocation.

### 8.2. Source of truth

Xác định field nào do team directory, Git provider, runtime inventory, CMDB hoặc service owner quản lý. Portal không nên trở thành một database tùy ý cho mọi field.

### 8.3. Catalog quality

Đo owner verification, stale metadata, orphan services, duplicate records, dependency completeness và link freshness. Một catalog có nhiều entries nhưng sai owner sẽ làm incident routing tệ hơn.

### 8.4. Catalog actions

Có thể cung cấp registration, ownership transfer, dependency update, lifecycle transition và deprecation workflow. Những action thay đổi authority phải có approval, audit và validation.

## 9. Capability 2: templates và golden paths

Portal có thể hiển thị templates và hỏi input. Golden path cần được version, test, vận hành và cải tiến như một sản phẩm.

### 9.1. Template capability

- Supported runtime/base image.
- Repository structure.
- Build/test pipeline.
- Deployment manifests.
- Health checks.
- Resource requests/limits.
- Workload identity.
- Observability defaults.
- Ownership metadata.
- Security controls.
- Upgrade/migration path.

### 9.2. Golden path lifecycle

Một golden path cần owner, version, support matrix, release notes, compatibility policy, deprecation và migration. Template được tạo một lần rồi bỏ mặc sẽ nhanh lỗi thời.

### 9.3. Opinionated defaults

Defaults giảm quyết định và tạo cách làm an toàn. Chúng phải được giải thích, có khả năng kiểm tra và có extension point có kiểm soát.

### 9.4. Portal không phải template engine

Portal có thể tích hợp template engine, nhưng logic generate repository, validate schema, create resources và maintain generated artifacts phải nằm trong capability có thể test độc lập.

## 10. Capability 3: self-service APIs và workflow orchestration

Self-service API là contract thực thi của IDP. Portal chỉ là một client trong số nhiều clients.

### 10.1. API requirements

- Authentication và authorization.
- Tenant/team context được xác minh.
- Input schema và validation.
- Idempotency.
- Async operation model.
- Stable error codes.
- Rate limits và quotas.
- Audit/correlation IDs.
- Versioning và compatibility.
- Cancellation/retry semantics.

### 10.2. Durable workflow

Workflow dài phải có persistent state, retry policy, timeout, compensation và operator recovery. Không dựa vào browser session hoặc một HTTP request sống lâu.

### 10.3. Portal và CLI dùng chung contract

Nếu portal có business logic riêng còn CLI gọi API khác, hai trải nghiệm sẽ drift. Dùng shared backend API và capability services.

### 10.4. Manual approval

Có thể có human approval cho privileged action. Workflow phải hiển thị owner, reason, queue state, expected next action và audit. Approval không nên là ticket mù không có correlation với operation.

## 11. Capability 4: provisioning và resource lifecycle

Provisioning thực sự cần provider integration, desired/observed state, quota, ownership và cleanup.

### 11.1. Provisioning capabilities

- Account/project/subscription setup.
- Network, namespace và compute.
- Database, queue, cache, storage.
- DNS/certificates.
- Secrets references và workload identity.
- Quota, tags, cost allocation.
- Backup/retention/lifecycle.
- Deprovision và orphan cleanup.

### 11.2. IaC và provider adapters

Terraform/OpenTofu, Crossplane, cloud APIs hoặc Kubernetes operators có thể cung cấp execution. IDP cần xác định source of truth, state ownership, plan review, drift detection và rollback.

### 11.3. Safety boundaries

Portal không được tự tạo privileged resources chỉ vì user nhìn thấy button. Backend phải xác minh tenant, owner, allowed profile, policy, quota và approval trước side effects.

### 11.4. Resource lifecycle

Create, update, scale, rotate, backup, restore, transfer và delete là các operations khác nhau. Mỗi operation cần authorization, audit, state transition và recovery.

### 11.5. Cost control

Hiển thị cost estimate hoặc budget context nếu có dữ liệu đáng tin. Enforce quota và TTL ở backend. Portal view không thay billing authority.

## 12. Capability 5: identity, secrets và policy guardrails

Một portal không thể thay identity provider hoặc policy enforcement chỉ bằng form và role-based navigation.

### 12.1. Identity

Human identity, team membership và workload identity cần được xác minh từ authority. Backend/provider phải kiểm tra quyền trên target resource; không tin tenant ID do frontend gửi.

### 12.2. Secrets

Dùng secrets manager/workload identity, rotation và scoped access. Không để portal lưu token lâu dài hoặc render secret values vào browser/logs.

### 12.3. Policy

Policy có thể kiểm tra naming, ownership, region, data classification, image provenance, network exposure, resource limits và approval. Policy engine phải enforce ở server/provider boundary.

### 12.4. Policy outcomes

Phân biệt PASS, DENY, WARN, EXCEPTION và UNKNOWN. Portal giải thích kết quả và next action; backend giữ policy version, evidence và audit.

### 12.5. Exceptions

Exception cần scope, reason, approver, compensating controls, expiry và remediation owner. Portal có thể cung cấp request UI nhưng governance workflow phải tồn tại phía sau.

## 13. Capability 6: CI/CD và release orchestration

Portal có thể là nơi khởi chạy hoặc theo dõi release, nhưng build và deployment phải dựa trên hệ thống thực thi có reliability.

### 13.1. CI capability

- Build/test.
- Static analysis và dependency scanning.
- Artifact creation.
- SBOM/provenance/signing.
- Cache/runner management.
- Pipeline versioning.
- Failure/retry diagnostics.

### 13.2. CD capability

- Environment promotion.
- Approval gates.
- Progressive delivery/canary.
- Health verification.
- Rollback/roll-forward.
- Deployment history.
- Change/audit record.

### 13.3. Portal integration

Portal có thể hiển thị pipeline timeline, approvals, artifact digest, deployment revision và deep links. Status cần lấy từ CI/CD source, có freshness và correlation.

### 13.4. Không nhầm trigger với release capability

Nút trigger pipeline chỉ gửi request. Một release capability trưởng thành cần artifact provenance, authorization, deployment strategy, runtime verification và recovery.

## 14. Capability 7: runtime, observability và operations

IDP phải giúp service vận hành sau khi tạo, không chỉ dừng ở bước provisioning.

### 14.1. Runtime capability

- Supported runtime profiles.
- Isolation/tenancy.
- Capacity/quota.
- Scheduling/autoscaling.
- Network/service discovery.
- Upgrade/patch lifecycle.
- Backup/restore.
- Runtime security.

### 14.2. Observability capability

- Logs, metrics, traces.
- Service health and SLO.
- Dashboards/alerts.
- Dependency visibility.
- Deployment annotations.
- Incident context.
- Retention and access controls.

### 14.3. Operations capability

- On-call ownership.
- Runbooks.
- Incident response.
- Capacity management.
- Change/release management.
- Disaster recovery.
- Platform SLO and error budgets.

### 14.4. Portal view

Portal có thể tổng hợp health, SLO, cost, incidents và runbook links. Nhưng alert routing, telemetry collection, incident command và recovery phải có hệ thống/owner thực thi.

## 15. Capability 8: lifecycle, cost và governance

Một IDP không chỉ tạo service; nó phải hỗ trợ service trong toàn bộ vòng đời.

### 15.1. Lifecycle

- Create/register.
- Active operation.
- Ownership transfer.
- Upgrade/migration.
- Decommission.
- Archive/retention.
- Audit/history.

### 15.2. Cost governance

- Resource attribution.
- Cost visibility/showback.
- Budgets/quotas.
- Idle/orphan detection.
- Rightsizing guidance.
- Cleanup approval and evidence.

### 15.3. Governance

- Required metadata.
- Ownership review.
- Policy compliance.
- Exception expiry.
- Data classification.
- Audit retention.
- Approved capability catalog.

### 15.4. Portal contribution

Portal giúp developer xem status, nhận reminders, request change và hiểu policy. Governance rules, approvals, enforcement và audit cần backend authority.


## 16. Kiến trúc tham chiếu: portal và capability stack

Kiến trúc cần làm rõ portal là một client của control plane, còn các capability phía sau có thể được triển khai bởi nhiều service và tool chuyên trách.

~~~mermaid
flowchart TD
    Dev["Developer / Team lead / Operator"] --> UX["Developer portal / CLI / API clients"]
    UX --> Gateway["IDP API gateway"]
    Gateway --> Auth["Identity and authorization"]
    Auth --> Catalog["Catalog and ownership"]
    Auth --> Policy["Policy and quota"]
    Gateway --> Workflow["Durable workflow orchestration"]
    Workflow --> Templates["Template and golden-path service"]
    Workflow --> Provision["Provisioning and IaC adapters"]
    Workflow --> CI["CI/CD integration"]
    Workflow --> Secrets["Secrets and workload identity"]
    Provision --> Runtime["Cloud / Kubernetes / runtime"]
    CI --> Artifact["Artifact registry and provenance"]
    CI --> Deploy["GitOps / deployment platform"]
    Deploy --> Runtime
    Runtime --> Observe["Observability and SLO"]
    Catalog --> View["Journey status and service view"]
    Policy --> View
    Workflow --> View
    Observe --> View
    View --> Audit["Audit, cost and lifecycle reporting"]
~~~

### 16.1. Portal không được trở thành security boundary duy nhất

Frontend có thể ẩn action khi user không có quyền, nhưng backend vẫn phải authorize từng request. API gateway, workflow worker và provider adapter phải kiểm tra principal, tenant, target và action.

### 16.2. Capability services có thể độc lập với portal

Một developer có thể dùng CLI hoặc automation gọi self-service API. Một capability không nên yêu cầu browser session để hoạt động. Điều này giúp portal có thể thay đổi mà không viết lại business logic.

### 16.3. Operation store và audit

Workflow cần durable operation state, correlation ID, actor, target resource, timestamps, policy decisions và provider references. Portal hiển thị timeline từ nguồn này nhưng không phải authority duy nhất.

### 16.4. Integration boundaries

Mỗi adapter cần API contract, auth scope, error mapping, retry/rate limits, observability và owner. Khi đổi vendor, capability contract có thể giữ ổn định nếu semantics tương thích.

### 16.5. Data ownership

Catalog projection có thể tổng hợp dữ liệu, nhưng source of truth vẫn thuộc directory, Git provider, CI, runtime, billing hoặc security system tương ứng. Ghi source và freshness cho mỗi projection.

## 17. Đánh giá portal: tiêu chí ngoài giao diện

Chọn portal không nên dựa chủ yếu vào screenshot, theme hoặc số plugin. Đánh giá theo developer journey và khả năng tích hợp với capability hiện tại.

### 17.1. Developer experience

- Search và discovery theo task.
- Catalog usability và ownership navigation.
- Accessible, responsive UI.
- Forms và validation.
- Contextual documentation.
- Service views và deep links.
- Status/timeline rõ ràng.
- Customization theo persona mà không tạo UX phân mảnh.

### 17.2. Extensibility

- Plugin/extension model.
- API và event integration.
- Custom pages/components.
- Workflow form integration.
- Versioning và compatibility.
- Developer-friendly SDK/tooling.
- Test environment và preview.

### 17.3. Identity và security

- SSO/OIDC integration.
- Role/team mapping.
- Server-side authorization.
- Secret handling.
- Audit events.
- Tenant isolation.
- Permission delegation.
- Secure plugin execution model.

### 17.4. Data và catalog

- Schema extensibility.
- Stable entity identity.
- Ownership and dependency model.
- Source-of-truth integrations.
- Import/export.
- Search/indexing.
- Reconciliation and stale data handling.
- Lifecycle support.

### 17.5. Operations

- Availability/SLO.
- Upgrade and rollback.
- Backup/restore.
- Scaling.
- Observability.
- Plugin failure isolation.
- Support model.
- Release cadence.
- Disaster recovery.

### 17.6. Ecosystem and portability

- Existing tool integrations.
- Supported API versions.
- Vendor lock-in.
- Exportability of metadata/configuration.
- Self-hosted/managed deployment options.
- Community/vendor support.
- Roadmap transparency.

### 17.7. Total cost

Tính license/subscription, hosting, customization, integration engineering, plugin maintenance, upgrades, support, training và migration. Portal rẻ nhưng cần nhiều custom plugins có thể có TCO cao hơn.

## 18. Portal evaluation: kiểm tra bằng scenario, không chỉ demo

Vendor demo thường dùng happy path được chuẩn bị sẵn. Hãy đưa một số task thật và yêu cầu chạy qua environment có integrations gần thực tế.

### 18.1. Scenario-based evaluation

- Developer tìm service owner và runbook.
- Developer tạo service từ supported template.
- Request bị từ chối bởi policy.
- Provisioning kéo dài và portal phải hiển thị operation status.
- Provider trả timeout sau khi đã tạo một phần resource.
- Owner transfer yêu cầu approval.
- Một plugin/API dependency bị unavailable.
- Service bị deprecate và cần migration guidance.
- Operator tra correlation ID và audit.
- Developer dùng CLI thay portal nhưng nhận cùng behavior.

### 18.2. Evaluation scorecard

| Dimension | Weight example | Evidence |
| --- | ---: | --- |
| Journey usability | 15% | Task completion và usability test |
| Catalog/data model | 10% | Entity, ownership, dependency mapping |
| Extensibility/API | 15% | Build/test một integration thực |
| Identity/security | 15% | AuthZ, isolation, audit test |
| Workflow integration | 15% | Async operation, retry, partial failure |
| Operations | 10% | SLO, upgrade, backup, recovery |
| Portability | 5% | Export/import và contract ownership |
| TCO/support | 10% | 3-year cost và support evidence |
| **Total** | **100%** | Định nghĩa weights theo tổ chức |

Trọng số chỉ là ví dụ. Security, compliance và operational gates bắt buộc không được bù bằng điểm UX cao.

### 18.3. Proof of concept có giới hạn

Chọn một journey và một toolchain profile. Đặt thời gian, success criteria, data boundary và deliverables rõ. PoC phải kiểm tra integration thật, không chỉ theme và navigation.

### 18.4. Test failure paths

Yêu cầu demo:
- Permission denied.
- Invalid input.
- Rate limit.
- Timeout.
- Partial provisioning.
- Retry/cancel.
- Stale catalog data.
- Plugin/API outage.

### 18.5. Kiểm tra exit strategy

Yêu cầu chứng minh có thể export catalog metadata, workflow definitions, templates, configuration và audit cần thiết. Không giả định mọi state có thể chuyển sang hệ thống khác.

## 19. Capability gap assessment

Sau khi map capability hiện tại, xác định gap ảnh hưởng trực tiếp tới journey và phân biệt gap về UX với gap về execution.

### 19.1. Capability status

Có thể dùng:
- **Available and reliable:** có owner, contract và SLO.
- **Available but manual:** capability tồn tại nhưng cần operator.
- **Available but fragmented:** có tool nhưng không được orchestration.
- **Partial:** chỉ hỗ trợ một số profiles/environments.
- **Missing:** chưa có capability.
- **Unowned/unknown:** không có owner hoặc evidence.

### 19.2. Gap record

Mỗi gap cần:
- Journey bị ảnh hưởng.
- Persona.
- Current behavior.
- Desired outcome.
- Evidence và frequency.
- Risk/impact.
- Candidate solution.
- Dependencies.
- Owner.
- Effort/TCO.
- Success criteria.

### 19.3. Ưu tiên gap

Ưu tiên theo:
- Severity của developer pain.
- Reach/frequency.
- Business value.
- Security/reliability risk.
- Reuse across journeys.
- Feasibility.
- Operational readiness.
- Measurement confidence.

### 19.4. Phân biệt symptom và root cause

Developer không tìm thấy resource có thể do portal search kém, catalog thiếu metadata hoặc ownership data stale. Chọn portal plugin chỉ giải quyết symptom nếu source data vẫn sai.

### 19.5. Không xây capability vì checklist

Capability chỉ nên được đầu tư khi có use case, owner và outcome. Không cần có mọi tính năng của một vendor IDP để tuyên bố platform có giá trị.

## 20. Build, buy, extend hay defer?

Mỗi layer có thể có quyết định khác nhau. Không cần chọn “mua toàn bộ” hoặc “tự xây toàn bộ”.

| Decision | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Buy portal | Cần UI/search/catalog nhanh, extensibility đủ | Mua portal product |
| Build portal | UX/workflow là differentiator và có đội duy trì | Custom portal |
| Extend existing portal | Portal hiện tại đủ tốt nhưng thiếu integration/view | Plugin/custom page |
| Buy capability | Capability chuyên sâu, có managed product phù hợp | Managed secrets/observability |
| Integrate existing tool | Tool hiện tại có API/automation phù hợp | CI/CD adapter |
| Build capability | Không có option đáp ứng requirement cốt lõi | Custom workflow/provisioning |
| Defer | Chưa có demand hoặc dependencies chưa sẵn sàng | Advanced cost optimization |
| Retire duplicate | Capability trùng, ít sử dụng, không còn owner | Legacy developer UI |

### 20.1. Mua portal, xây capability

Đây là một lựa chọn phổ biến: mua UI/search/catalog shell để giảm thời gian phát triển giao diện, trong khi đầu tư vào API, workflows, policy và integrations phù hợp với môi trường nội bộ.

### 20.2. Dùng portal hiện có

Nếu tổ chức đã có internal portal, service catalog hoặc engineering homepage được dùng tốt, có thể mở rộng nó. Thay portal chỉ vì IDP roadmap mới có thể làm mất adoption và tăng migration work.

### 20.3. Build capability, không build UI trước

Nếu pain lớn nhất là provisioning chậm, identity không nhất quán hoặc pipeline thiếu rollback, ưu tiên backend capability. Một CLI/API có thể chứng minh outcome trước khi đầu tư portal.

### 20.4. Defer khi chưa có demand

Không cần mua module cost optimization hoặc multi-region orchestration chỉ vì vendor cung cấp. Ghi gap, trigger và điều kiện xem xét lại.

### 20.5. Quyết định có thể hỗn hợp

Có thể mua portal, giữ catalog hiện tại, xây workflow orchestration, dùng cloud provider cho provisioning, tích hợp CI/CD hiện hữu và mua observability managed service. Điều quan trọng là contracts và ownership.

## 21. Operating model: ai sở hữu portal và capability?

IDP cần operating model để portal và backend capability phát triển nhất quán.

### 21.1. Product/journey owner

Chịu trách nhiệm:
- Developer outcomes.
- Journey definition.
- Roadmap/priorities.
- Adoption metrics.
- Feedback loop.
- Cross-capability coordination.

### 21.2. Portal owner

Chịu trách nhiệm:
- UX/navigation/search.
- UI release and accessibility.
- Plugin framework.
- Portal availability.
- Frontend telemetry.
- Compatibility và support.

### 21.3. Capability owners

Mỗi capability có owner riêng:
- Catalog/metadata.
- Templates/golden paths.
- Identity/policy.
- Workflow/API.
- Provisioning/runtime.
- CI/CD.
- Secrets.
- Observability.
- Cost/lifecycle.

### 21.4. Platform operations

Chịu trách nhiệm platform SLO, on-call, incident response, capacity, backup/restore, release rings, security patching và dependency management.

### 21.5. Security/governance

Định nghĩa mandatory controls, exception process, audit requirements, data classification và policy ownership. Portal UI không được tự trở thành authority để cấp quyền.

### 21.6. RACI tham khảo

| Activity | Product/journey | Portal team | Capability owner | Security/platform ops |
| --- | --- | --- | --- | --- |
| Journey outcome | Accountable | Consulted | Responsible | Consulted |
| Portal UX | Consulted | Accountable/Responsible | Consulted | Consulted |
| API/workflow behavior | Accountable | Consulted | Responsible | Consulted |
| Authorization/policy | Consulted | Informed | Responsible | Accountable |
| Runtime reliability | Informed | Informed | Responsible | Accountable |
| Adoption measurement | Accountable | Responsible for UI events | Responsible for capability events | Consulted |
| Incident response | Informed | Responsible for portal issue | Responsible for capability issue | Accountable by incident role |

RACI cần được điều chỉnh theo tổ chức; quan trọng là không để capability có nhiều owner cùng giả định người khác vận hành.

## 22. Roadmap trưởng thành từ portal tới IDP

Một roadmap thực tế đi theo outcome và capability readiness, không theo số trang hoặc plugin được triển khai.

~~~mermaid
flowchart TD
    P0["Stage 0: Discover current tools and developer pain"] --> P1["Stage 1: Portal entry point and service catalog"]
    P1 --> P2["Stage 2: Verified ownership and service visibility"]
    P2 --> P3["Stage 3: Self-service APIs and durable workflows"]
    P3 --> P4["Stage 4: Provisioning, identity and policy guardrails"]
    P4 --> P5["Stage 5: CI/CD, runtime and operations integration"]
    P5 --> P6["Stage 6: Lifecycle, cost and continuous optimization"]
    P2 -.->|Capability gap| Back["Invest in backend capability"]
    Back --> P3
~~~

### 22.1. Stage 0: discovery

- Map journeys và pain.
- Inventory tools/capabilities.
- Xác định source of truth và owners.
- Đo baseline.
- Chọn first use case.

### 22.2. Stage 1: entry point

- Portal/search/navigation.
- Catalog discovery.
- Documentation links.
- Basic service views.
- SSO và authorization cơ bản.

### 22.3. Stage 2: trusted visibility

- Owner verification.
- Repository/runtime links.
- Dependency graph.
- Deployment and observability status.
- Freshness/provenance.

### 22.4. Stage 3: self-service

- API contracts.
- Durable workflow.
- Idempotency/retry.
- Operation status.
- Support and audit.
- One complete golden path.

### 22.5. Stage 4: guardrails

- Identity/workload credentials.
- Policy-as-code.
- Quotas and approvals.
- Provisioning automation.
- Secret integration.
- Resource lifecycle.

### 22.6. Stage 5: delivery and operations

- CI/CD integration.
- Artifact provenance.
- Progressive delivery.
- Runtime health.
- SLO/alerts/runbooks.
- Recovery and incident response.

### 22.7. Stage 6: optimization

- Lifecycle automation.
- Cost attribution/showback.
- Drift/reconciliation.
- Fleet metrics.
- Golden path upgrades.
- Continuous developer feedback.

### 22.8. Không coi stage là maturity badge cứng

Một tổ chức có thể có observability rất tốt nhưng provisioning còn manual. Báo cáo maturity theo capability/journey, không gắn một nhãn duy nhất cho toàn IDP.

## 23. Metrics: portal success và IDP success

Đo hai nhóm metrics riêng, sau đó nối chúng với outcome end-to-end.

### 23.1. Portal metrics

- Search success/zero-result rate.
- Time to find service owner/docs.
- Navigation/task completion.
- Portal availability and latency.
- Page/form error rate.
- Accessibility defects.
- Active users theo eligible cohort.
- Deep-link success.

### 23.2. Capability metrics

- Self-service API success/error.
- Provisioning lead time.
- Workflow completion.
- Manual intervention rate.
- Retry/partial failure.
- Policy evaluation/enforcement.
- Deployment health.
- Resource drift/cleanup.
- SLO and incident metrics.

### 23.3. Journey outcome metrics

- Time-to-first-usable-service.
- Time-to-first-deployment.
- Number of handoffs.
- First-time success.
- Repeat usage.
- Golden-path share.
- Developer satisfaction.
- Support tickets per successful journey.

### 23.4. Guardrails

- Cross-tenant access.
- Secret exposure.
- Unowned resources.
- Policy bypass.
- Change failure rate.
- Platform SLO impact.
- Cost per successful journey.
- On-call/support load.

### 23.5. Không dùng portal MAU làm proxy cho IDP adoption

Một user có thể mở portal nhưng không hoàn thành công việc. Một developer có thể dùng CLI/API trực tiếp mà vẫn nhận được value. Đo eligible users, completed journeys, repeat usage và outcome.

### 23.6. Metrics phải có denominator

Ví dụ completion rate cần xác định eligible cohort, journey started và time window. Không đưa users không có nhu cầu vào denominator, cũng không loại bỏ failed journeys khỏi báo cáo.

## 24. Tình huống: mua portal nhưng capability IDP chưa hoàn chỉnh

### 24.1. Bối cảnh

Northstar Retail mua một developer portal để cải thiện trải nghiệm developer. Portal có:
- Search và service catalog UI.
- Template browsing.
- Plugin framework.
- Dashboard widgets.
- SSO integration.

Sau ba tháng, portal có 70% developer đăng nhập hằng tuần nhưng phần lớn vẫn mở ticket để tạo namespace, cấu hình CI và xin workload identity. Team leadership hỏi vì sao đã mua portal mà lead time tạo service không giảm.

### 24.2. Discovery

Phân tích journey cho thấy:
- Catalog có nhiều service records nhưng owner stale.
- Template chỉ tạo repository, không provision runtime.
- CI pipelines khác nhau theo team.
- Namespace provisioning vẫn qua ticket.
- Workload identity được cấp thủ công.
- Policy chỉ nằm trong docs.
- Portal hiển thị “request submitted” nhưng không có durable operation status.
- Không có journey owner end-to-end.

### 24.3. Capability gap map

| Capability | Hiện trạng | Ưu tiên |
| --- | --- | --- |
| Portal/search | Đã có | Improve task navigation |
| Catalog ownership | Partial/stale | Verify source and owner |
| Templates | Repo-only | Extend golden path |
| Self-service API | Partial | Stable contract/idempotency |
| Workflow orchestration | Missing | Build durable workflow |
| Provisioning | Manual ticket | Integrate IaC/provider |
| Identity | Manual | Workload identity workflow |
| Policy | Documentation only | Enforce server-side |
| CI/CD | Fragmented | Shared pipeline integration |
| Operations | Partial | Status, SLO, runbook, support |

### 24.4. Quyết định

Giữ portal hiện tại và đầu tư capability phía sau:
1. Xác minh catalog ownership.
2. Xây self-service API cho một service profile.
3. Tạo durable workflow và operation status.
4. Tích hợp namespace provisioning qua IaC.
5. Tự động cấp workload identity theo policy.
6. Tích hợp CI pipeline và deployment health.
7. Thêm audit, runbook và support owner.

### 24.5. Pilot

Chọn ba backend teams và staging environment. Definition of done là service có repo, owner, namespace, workload identity, CI/CD và healthy deployment; developer tìm được endpoint/logs/runbook.

### 24.6. Kết quả giả định

Sau pilot:
- Median time-to-first-staging-deployment giảm từ hai ngày xuống bốn giờ.
- Manual tickets giảm rõ rệt.
- Portal usage không tăng nhiều nhưng journey completion tăng.
- Hai lỗi chính là team mapping và quota handling.
- Không có cross-tenant incident.
- Operator có thể tra operation state và audit.

Đây là số liệu giả định để minh họa cách ra quyết định; kết quả thực tế phải dùng baseline và cohort telemetry.

### 24.7. Bài học

- Portal đã giải quyết discoverability nhưng chưa giải quyết provisioning.
- Capability gap phải được xác định theo journey.
- Giữ portal đã có nếu UX và extensibility đáp ứng.
- Đầu tư vào API, workflow, identity và policy mới tạo ra self-service outcome.
- Portal usage cao không chứng minh IDP đã trưởng thành.

## 25. Bài tập: chọn portal hay đầu tư capability?

**Bối cảnh:** Tổ chức có 80 development teams. Hiện đã có Git hosting, CI, Kubernetes, cloud IaC, secrets manager và observability. Developer phản ánh:
- Khó tìm service owner.
- Tạo service mới mất nhiều ngày.
- Pipeline khác nhau giữa teams.
- Access approvals không rõ trạng thái.
- Không biết service có đủ logs/metrics/runbook hay không.

Một vendor đề xuất portal với catalog, templates, plugin marketplace và dashboards. Platform team có ngân sách cho một initiative lớn trong quý tới.

### 25.1. Nhiệm vụ

1. Map developer journeys và pain evidence.
2. Inventory các capability/tool hiện tại.
3. Phân biệt portal gaps và backend capability gaps.
4. Xây capability matrix và maturity assessment.
5. Chọn một journey đầu tiên có outcome rõ.
6. Đánh giá portal vendor theo scenario.
7. Đánh giá integration/API/extensibility/security/operations.
8. So sánh buy/build/extend/defer.
9. Xác định capability owners và product owner.
10. Lập roadmap theo stages.
11. Đặt portal, capability, journey và guardrail metrics.
12. Thiết kế pilot và success criteria.
13. Trình bày TCO, risks và exit strategy.

### 25.2. Gợi ý hướng giải

- Khó tìm owner có thể là catalog/data quality gap, không chỉ portal search gap.
- Tạo service lâu có thể là provisioning/workflow gap.
- Pipeline khác nhau là golden-path/CI integration gap.
- Approval status không rõ là workflow orchestration gap.
- Thiếu telemetry/runbook là operations/observability capability gap.
- Có thể mua portal nếu giúp tăng tốc UI, nhưng phải có kế hoạch đầu tư backend capability.
- Một CLI/API journey có thể kiểm chứng value trước khi mở rộng portal.

## 26. Game day: portal hiển thị thành công nhưng capability thất bại

### 26.1. Giả thuyết

“Portal chỉ hiển thị journey hoàn tất khi backend capability và runtime evidence đạt definition of done; UI không tạo success giả khi một dependency phía sau lỗi.”

### 26.2. Chuẩn bị

- Staging portal và test tenant.
- Service creation workflow.
- Operation store và provider integration.
- Runtime health check.
- Audit/correlation IDs.
- Một dependency có thể inject timeout hoặc partial failure.
- Stop condition nếu có production side effect.

### 26.3. Các bước

1. Developer bắt đầu journey tạo service qua portal.
2. Cho repository creation thành công.
3. Inject lỗi khi provisioning namespace.
4. Kiểm tra API trả operation state phù hợp.
5. Kiểm tra portal hiển thị partial/pending/failed thay vì success.
6. Thử retry với cùng idempotency key.
7. Xác minh không tạo duplicate repository hoặc catalog record.
8. Khôi phục provider và tiếp tục workflow.
9. Chờ deployment healthy và telemetry sẵn sàng.
10. Xác minh portal chỉ đánh dấu complete sau definition of done.
11. Mở deep links tới source systems.
12. Tra audit/correlation và support owner.
13. Đối chiếu portal status với provider/runtime state.
14. Thu feedback và cập nhật runbook.

### 26.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| UI/backend separation | Portal không tự quyết định authorization |
| State accuracy | Status khớp operation/provider/runtime |
| Idempotency | Retry không tạo duplicate |
| Policy | Request được authorize/enforce ở backend |
| Observability | Có correlation xuyên journey |
| Recovery | Partial failure có next action |
| Ownership | Capability và support owner rõ |
| Developer experience | Error dễ hiểu, có deep links |
| Audit | Actor, action và outcome được lưu |
| Outcome | Completion chỉ khi service usable |

## 27. Anti-pattern khi lựa chọn portal và capability

### 27.1. Mua portal rồi tuyên bố đã có IDP

Giao diện không tự provision hay operate service. **Map capability và outcome trước khi tuyên bố maturity**.

### 27.2. Đánh giá portal bằng screenshots

Demo đẹp không chứng minh integration/recovery. **Chạy scenario thật và failure paths**.

### 27.3. Xây portal trước khi biết developer pain

Dễ tạo navigation cho quy trình không cần thiết. **Discovery journey trước**.

### 27.4. Nhúng business logic vào frontend

CLI/API và portal có behavior khác nhau. **Đặt capability trong backend contract**.

### 27.5. Để portal trở thành source of truth cho mọi dữ liệu

Tạo dual-write và stale state. **Xác định field authority theo hệ thống**.

### 27.6. Plugin nhiều nhưng không có owner

Tăng maintenance và security risk. **Mỗi integration có owner, version và SLO**.

### 27.7. Đo portal login thay cho task completion

Activity bị nhầm với value. **Đo completed/repeated journeys và outcome**.

### 27.8. Xây tất cả capability cùng lúc

Scope quá lớn và không chứng minh được value sớm. **Chọn thin vertical slice**.

### 27.9. Bỏ qua operations

Demo hoạt động nhưng không ai xử lý outage. **Có runbook, on-call và recovery trước rollout**.

### 27.10. Mua suite vì feature checklist

Có thể mua capability trùng với toolchain hiện tại. **Đánh giá fit, integration và TCO**.

### 27.11. Không có exit strategy

Custom portal/plugin tạo lock-in mới. **Yêu cầu export, contracts và decommission plan**.

### 27.12. Coi maturity là một con số

Một layer trưởng thành không có nghĩa journey hoàn chỉnh. **Đo theo capability và outcome**.

## 28. Checklist trước khi quyết định đầu tư portal

1. Developer pain và target journeys đã được xác định?
2. Portal có giải quyết discoverability/navigation/context?
3. Existing portal/catalog có thể mở rộng?
4. Developer có cần UI hay CLI/API đã đủ?
5. Backend capabilities cần cho journey đã có chưa?
6. Source of truth và ownership rõ?
7. Portal có API/plugin extensibility?
8. Server-side authorization và tenant isolation có?
9. Catalog schema và data provenance phù hợp?
10. Workflow có durable operation state?
11. Portal hiển thị async status và partial failure?
12. Integrations có owner và contract?
13. Accessibility/search/navigation được test?
14. Upgrade/backup/restore/DR có?
15. Plugin failure isolation có?
16. Support/SLO/vendor roadmap rõ?
17. TCO gồm customization và maintenance?
18. Data/config export và exit strategy có?
19. PoC có task thật và failure scenarios?
20. Success criteria gắn với journey outcome?

## 29. Checklist trước khi tuyên bố IDP capability đã hoàn thiện

1. Capability có user/job và outcome rõ?
2. Có API/contract độc lập với portal?
3. Authentication/authorization được enforce ở backend?
4. Tenant/owner context được xác minh?
5. Policy và quota được enforce?
6. Operation có idempotency và durable state?
7. Retry/timeout/cancel/compensation có?
8. Provider state và desired state được phân biệt?
9. Audit/correlation IDs có?
10. Secrets/workload identity an toàn?
11. CI/CD/artifact provenance được xác minh?
12. Runtime health và observability có?
13. SLO, alerts và runbook có?
14. Capability owner/on-call có?
15. Documentation/examples có?
16. Support/escalation có?
17. Lifecycle/cleanup/decommission có?
18. Metrics và feedback loop có?
19. Failure paths đã test?
20. Developer hoàn thành journey end-to-end?

## 30. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chọn portal và hoàn thiện IDP là hai quyết định liên quan nhưng khác nhau. Portal tạo entry point, discovery, navigation, contextual views và guided interactions. IDP cần capability thực thi phía sau: catalog có authority, templates/golden paths được duy trì, self-service APIs, durable workflows, provisioning, identity, policy guardrails, CI/CD, runtime, observability, lifecycle và operations.

Hãy bắt đầu từ developer journey và capability map. Xác định pain nào thuộc portal UX, pain nào thuộc data/ownership, API/workflow, provisioning, security hoặc operations. Đánh giá portal bằng task thật, integrations, failure paths, extensibility, security, SLO, TCO và exit strategy. Có thể mua portal và xây capability, mở rộng portal hiện tại, dùng CLI/API trước hoặc trì hoãn portal khi backend là bottleneck. Không có lựa chọn đúng cho mọi tổ chức; lựa chọn phải dựa trên evidence và ownership.

Một IDP trưởng thành không được đo bằng số plugin, screens hay lượt đăng nhập. Nó được đo bằng việc developer hoàn thành công việc an toàn, nhanh và có thể lặp lại; resource có owner; policy được enforce; service có telemetry/runbook; workflow có recovery; platform có người vận hành và có thể cải tiến. Portal có thể làm trải nghiệm liền mạch hơn, còn capability stack mới bảo đảm lời hứa self-service được thực hiện.

