# Phân biệt cập nhật nền tảng với cập nhật ứng dụng sử dụng nền tảng

## 1. Vì sao cần phân biệt hai vòng đời cập nhật?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để làm được điều đó, tổ chức vận hành nhiều thành phần dùng chung: self-service API, service catalog, template registry, control plane, runtime profiles, Kubernetes/VM/managed runtimes, networking, storage, identity, policy và observability. Các nhóm sản phẩm đồng thời phát hành ứng dụng của họ trên những năng lực đó.

Hai loại thay đổi thường diễn ra cùng lúc nhưng có **đơn vị phát hành, owner, kiểm thử, blast radius và cách phục hồi khác nhau**:

- **Cập nhật nền tảng (platform update):** thay đổi thành phần hoặc capability do Platform Team sở hữu và cung cấp cho nhiều workload, ví dụ nâng cluster, node image, CNI, gateway controller, runtime API, policy bundle, provider adapter hoặc portal.
- **Cập nhật ứng dụng (application update):** thay đổi service/workload do product team sở hữu, ví dụ code, image, business configuration, API behavior, database migration, event producer/consumer hoặc feature flag.

Ví dụ, Platform Team nâng Kubernetes version và node image để vá bảo mật; cùng tuần đó, nhóm Checkout phát hành orders-api với tính năng chọn vùng fulfillment. Cả hai thay đổi đều có thể làm pod restart, thay đổi traffic, ảnh hưởng database connections hoặc làm lộ compatibility issue. Nếu chúng bị gộp thành một change không rõ owner, khi lỗi xảy ra sẽ khó biết ai có quyền dừng rollout, ai chịu trách nhiệm khôi phục và phần state nào đã thay đổi.

Một change có thể **được build, test và deploy thành công** nhưng vẫn gây gián đoạn do các phiên bản cùng tồn tại trong một khoảng thời gian. Rolling deployment, client cache, queue retention, batch jobs và regional rollout khiến trạng thái hỗn hợp này là điều bình thường.

**Platform update thay đổi môi trường và capability mà ứng dụng dựa vào; application update thay đổi sản phẩm và hành vi workload.** Hai vòng đời có thể phối hợp khi có dependency, nhưng mỗi vòng đời phải có owner, version, validation và recovery plan rõ.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt platform release với application release qua owner, artifact, scope và tác động.
2. Nhận diện control plane, shared runtime, tenant configuration và workload-owned changes.
3. Thiết kế release train, compatibility matrix và dependency contracts.
4. Phân loại platform changes và application changes theo risk/blast radius.
5. Xây pipeline, approval, rollout và health gates phù hợp cho từng loại change.
6. Phối hợp khi một application cần capability mới hoặc platform update làm thay đổi runtime behavior.
7. Chọn rollback/roll-forward đúng phạm vi và bảo vệ data, traffic, credentials.
8. Đo chất lượng cập nhật platform và ứng dụng mà không đánh đồng SLO/ownership.

## 2. Hai loại release có mục tiêu và owner khác nhau

| Tiêu chí | Platform update | Application update |
| --- | --- | --- |
| Mục tiêu | Duy trì/nâng capability dùng chung | Thay đổi chức năng và vận hành một service |
| Owner chính | Platform Product/Engineering/Ops | Application/Service Owner |
| Consumer | Nhiều team và workload | Người dùng và service phụ thuộc |
| Artifact | Cluster bundle, controller, API, policy, adapter, runtime profile | App image, source revision, config, schema, feature flags |
| Phạm vi | Cluster, region, tenant cohort hoặc platform capability | Một service, worker, job hoặc nhóm service liên quan |
| Validation | Provider compatibility, integration, policy, shared SLO | Unit/integration/contract, business SLI, app SLO |
| Rollout | Cluster/zone/tenant/capability cohort | Service/region/traffic cohort |
| Recovery | Platform rollback/roll-forward, failover hoặc provider recovery | App rollback/roll-forward, flag, data compensation |
| Communication | Platform consumers và on-call | Service users, dependent teams, business stakeholders |
| Success | Capability ổn định, supported matrix đúng | Tính năng đúng, service SLO và business outcome đạt |

Bảng này là mô hình tham khảo. Một tổ chức có thể có Runtime Platform, Network Platform, Database Platform, SRE và Security Engineering riêng. Điều quan trọng là xác định **ai sở hữu artifact và quyết định vận hành**, không chỉ dựa vào tên team.

### Ví dụ

- Nâng CNI version là platform change vì thay network dataplane dùng chung.
- Thay timeout gọi inventory API trong orders-api là application change.
- Nâng runtime profile để mọi HTTP workloads có termination grace period mới là platform capability release; từng service chuyển sang profile đó có thể là application/tenant adoption change.
- Thay template để project mới dùng SDK mới là template/platform product update; nâng SDK trong repository hiện có là application repository change.
- Nâng managed database engine do Data Platform điều phối là data platform change; thay schema và query của service là application/data consumer change.

## 3. Platform là sản phẩm, ứng dụng là consumer có ownership

Platform Team cung cấp sản phẩm nội bộ có contract và support boundary. Application Team sử dụng capability theo contract và sở hữu kết quả nghiệp vụ của service.

### Platform Team sở hữu

- Self-service API, portal, CLI integration và service catalog capability.
- Runtime control plane, controllers, operators và provider adapters.
- Shared cluster, node pools, runtime infrastructure và base images.
- CNI, DNS, gateway, ingress, storage drivers và shared identity integration.
- Admission, policy bundles, quotas, guardrails và audit pipeline.
- Shared telemetry collectors/backends và platform dashboards.
- Golden paths, template registry và runtime profiles.
- Platform SLO, upgrade cadence, maintenance, capacity và recovery.

### Application Team sở hữu

- Source code, build logic và application artifact.
- Business API/event semantics và behavior.
- Application configuration, feature flags và dependency bindings.
- Database schema/data migration mà service chịu trách nhiệm.
- Readiness/liveness/startup, graceful shutdown và idempotency.
- Application SLI/SLO, dashboards, alerts và runbooks.
- Consumer compatibility, rollout strategy và app-specific rollback.
- On-call và business correctness trong phạm vi service.

### Shared ownership không có nghĩa là ownership mơ hồ

Ví dụ telemetry:
- App team instrument code, đặt business metrics, redaction và SLO.
- Platform team vận hành collectors, ingestion, backend availability và access control.
- Cả hai phối hợp khi traces bị thiếu: xác định lỗi nằm ở instrumentation hay pipeline.

Một capability có thể có nhiều contributor nhưng cần một accountable owner cho từng quyết định. Platform không tự động chịu trách nhiệm cho business correctness của app; app team cũng không tự sửa shared cluster để giải quyết lỗi.

## 4. Bản đồ các lớp thay đổi trong IDP

Một IDP có thể chia thành các lớp sau để phân loại change:

| Lớp | Thành phần | Loại change thường gặp | Owner điển hình |
| --- | --- | --- | --- |
| Developer experience | Portal, CLI, docs, service catalog | UI/API client, catalog UX | Developer Platform |
| Control plane | Self-service API, workflow engine, controllers | API, reconcile logic, operation lifecycle | Platform Engineering |
| Policy/governance | Admission, RBAC, quota, security policy | Rule, exception, enforcement mode | Platform + Security |
| Runtime substrate | Cluster, VM pools, nodes, scheduler | Kubernetes/OS/runtime upgrade | Platform Operations |
| Shared services | DNS, gateway, storage, identity, telemetry | Shared service upgrade/config | Domain Platform |
| Runtime profile | HTTP, worker, job, stateful profiles | Defaults, limits, lifecycle semantics | Runtime Platform |
| Tenant layer | Namespace, team bindings, env overlays | Tenant config, quota assignment | Platform/Tenant Ops |
| Application | API, worker, scheduled job, frontend | Code/image/config/schema | Service Owner |
| Data/dependency | Database, broker, external API | Engine upgrade vs schema/query change | Data Owner + Service Owner |

Phân loại này giúp trả lời ba câu hỏi:
1. Artifact nào thay đổi?
2. Ai có quyền và trách nhiệm với artifact đó?
3. Consumer nào chịu ảnh hưởng trong lúc change?

Một thay đổi có thể chạm nhiều lớp. Ví dụ platform cung cấp field `terminationGraceSeconds` mới trong runtime profile, sau đó từng service cần sửa shutdown handler để tận dụng. Đây là hai change liên quan nhưng không phải một artifact duy nhất.

## 5. Control plane và workload data plane

Phân biệt control plane với workload/data plane giúp xác định nơi change xảy ra.

### Control plane

Control plane nhận desired intent, validate policy, tạo operation, reconcile resource và báo desired/observed status. Ví dụ:
- Portal và self-service API.
- Workflow engine và reconciliation controllers.
- Service catalog integration.
- Admission/policy evaluation.
- Provider adapter.
- Runtime profile resolver.

Một platform control-plane update có thể thay API semantics, reconcile behavior hoặc cách xử lý lỗi. Cần test API compatibility, operation idempotency, retry, state transitions, audit và provider integrations.

### Workload/data plane

Đây là nơi request, message, batch job và dữ liệu thực sự được xử lý:
- App processes/pods/VMs.
- Gateway data plane, network routes và storage I/O.
- Database/broker client connections.
- Runtime scheduling và autoscaling.
- App logs/metrics/traces.

Một platform update ở data plane như node image hoặc CNI có thể tác động trực tiếp tới workload dù app không đổi. Một application update có thể tạo traffic hoặc resource profile mới, khiến shared data plane chịu tải khác.

**Không phải mọi platform update chỉ ảnh hưởng control plane.** Nâng node, CNI, gateway hoặc CSI có thể làm restart, disconnect hoặc thay đổi performance của workload.

## 6. Phân loại platform update theo phạm vi

| Nhóm platform change | Ví dụ | Tác động có thể có |
| --- | --- | --- |
| Product/API | Portal, CLI backend, self-service API | Developer workflows và automation |
| Controller/operator | Reconcile logic, CRD, scheduler integration | Desired/observed state và resource lifecycle |
| Cluster/runtime | Kubernetes version, node OS, container runtime | Scheduling, restart, API compatibility |
| Network/edge | CNI, DNS, gateway, mesh, load balancer | Connectivity, TLS, routing, latency |
| Storage/data service | CSI, storage class, managed database engine | I/O, mount, durability, failover |
| Identity/security | Workload identity, certificate, admission policy | Authentication, authorization, deploy eligibility |
| Observability | Collector, agent, metrics/log backend | Telemetry freshness và alerting |
| Runtime profile | Resource defaults, probes, scaling, shutdown | Workload behavior |
| Template/tooling | Template engine, generator, docs, CLI | Project mới và migration workflow |
| Provider adapter | Cloud API mapping, serverless adapter | Provisioning behavior/provider capability |

Mỗi loại có blast radius và rollback semantics riêng. Ví dụ portal frontend có thể rollback tương đối đơn giản; CNI hoặc CRD/storage migration có thể cần roll-forward theo vendor/platform contract.

## 7. Phân loại application update theo phạm vi

| Nhóm app change | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| Code/business logic | Thay tính phí, checkout flow | Business correctness, tests |
| API contract | Thêm field, đổi endpoint | Consumer compatibility |
| Event contract | Producer/consumer schema | Replay, retention, ordering |
| Application config | Timeout, replica, feature flag | Defaults, secret, environment |
| Runtime consumption | Chuyển profile, resource requests | Capability support và quota |
| Database | Schema, index, query, backfill | Data compatibility, locks, recovery |
| Dependency | SDK, library, external API | Version, vulnerability, behavior |
| Deployment artifact | Image digest, buildpack, base image | Provenance, signature, runtime compatibility |
| App observability | Instrumentation, alert, SLI | Cardinality, privacy, SLO |
| Scheduled work | Cron, batch algorithm, checkpoint | Duplicate, deadline, idempotency |

Application release không chỉ là đổi image. Một config change có thể làm tăng concurrency, expose endpoint hoặc đổi retry behavior; một schema migration có thể có blast radius lớn hơn một code release.

## 8. Một release train hay hai release train?

Thông thường nên có **hai release trains có thể phối hợp**:

- Platform release train chịu trách nhiệm nâng shared capabilities, provider compatibility, security, capacity và maintenance.
- Application release train chịu trách nhiệm đưa business changes tới người dùng, theo service SLO và dependency contract.

Hai train không nhất thiết có lịch cố định giống nhau. Platform có thể phát hành patch thường xuyên, cluster upgrade theo maintenance window, policy emergency theo risk. App team có thể deploy nhiều lần mỗi ngày hoặc theo release cadence sản phẩm.

### Khi nào cần đồng bộ?

- App cần API/runtime capability mới chưa được platform hỗ trợ.
- Platform bỏ API/field/profile mà app vẫn dùng.
- Kubernetes/provider upgrade làm deprecated API hoặc thay behavior.
- Identity/certificate rotation yêu cầu client/server cùng chuyển.
- Shared database/broker engine upgrade ảnh hưởng protocol.
- Platform policy mới chặn artifact/config của app.
- Data migration phụ thuộc app version mới.

### Khi nào có thể độc lập?

- App sửa business logic không phụ thuộc platform capability mới.
- Platform vá portal/docs không thay workload runtime contract.
- App nâng dependency nội bộ không đổi interface/runtime requirements.
- Platform tăng capacity node pool mà không đổi workload contract và không cần downtime.

Độc lập không có nghĩa không thông báo. Cần catalog/compatibility matrix để team biết capability hiện tại và thay đổi sắp tới.

## 9. Release contract cho platform capability

Mỗi platform capability nên công bố:
- Capability ID/version/digest và owner.
- Supported providers, regions, clusters và workload kinds.
- API/CRD/runtime profile/policy dependencies.
- Inputs, defaults, limits và behavior.
- Platform SLO, support hours và maintenance window.
- Compatibility/deprecation policy.
- Upgrade order, health gates và recovery path.
- Consumer inventory và migration guidance.
- Release notes, known limitations và escalation route.

### Capability manifest minh họa

~~~yaml
apiVersion: idp.example/v1
kind: PlatformCapabilityRelease
metadata:
  name: http-runtime
  version: 4.0.0
  ownerRef: group:default/runtime-platform
spec:
  workloadApi: workload-api/v2
  profile: http-standard@4.0.0
  providerAdapters:
    kubernetes: ">=5.0.0 <6.0.0"
  supportedKubernetes: ">=1.30 <1.33"
  policyBundle: runtime-guardrails@6.1.0
  lifecycle:
    status: SUPPORTED
    supportWindow: "12 months"
  rollout:
    strategy: cluster-canary
    healthGateRef: runtime-platform-gates
~~~

Schema chỉ mang tính minh họa. Registry cần validate version constraints và lưu content digest, tested provider matrix cùng release evidence.

## 10. Release contract cho application service

Service Owner nên khai báo:
- Service identity, owner, business criticality.
- Source revision, image digest và build provenance.
- API/event/schema versions.
- Runtime profile và supported environment.
- Config revision, secret references và feature flags.
- Dependencies, data classification và access requirements.
- SLI/SLO, health checks, shutdown behavior.
- Rollout strategy, health gates và rollback/roll-forward.
- Runbook, on-call và migration plan.

### Application release record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ApplicationRelease
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  sourceRevision: 8f2d9a1
  image: registry.example/orders-api@sha256:IMAGE_DIGEST
  contracts:
    api: orders-api/v2
    eventsProduced:
      - OrderCreated/v5
    databaseSchema: orders-db/rev-19
  runtime:
    profileRef: http-standard@4.0.0
    environment: production
  rollout:
    strategy: canary
    cohort: 5
    healthGateRef: orders-api-prod-gates
~~~

Các trường trên là ví dụ về release metadata. Application pipeline phải xác thực owner, image digest, schema, profile và policy trước promotion.

## 11. Compatibility matrix giữa platform và application

Một application release chỉ hợp lệ nếu runtime/provider capability mà nó yêu cầu đang được hỗ trợ. Ngược lại, platform release phải hiểu workload versions và contracts đang tồn tại.

| Application requirement | Platform evidence cần có | Quyết định |
| --- | --- | --- |
| Workload API v2 | Control plane hỗ trợ v2 và facade/migration cho v1 | Cho phép deploy/migrate |
| Runtime profile 4.x | Cluster/provider adapter có capability tương ứng | Promote theo environment |
| GPU workload | Node pool, quota, driver và policy | Chỉ deploy ở supported cluster |
| Workload identity audience mới | Identity integration/trust policy | Coordinated change |
| Gateway API feature mới | Controller/version và listener support | Canary route trước |
| CSI snapshot behavior mới | Driver/provider support và restore test | Data owner sign-off |
| Policy bundle mới | Audit findings và exception path | Enforce theo cohort |
| App image dùng runtime mới | Node/container runtime compatibility | Test trên canary nodes |

### Compatibility không chỉ là version range

Một profile có thể được hỗ trợ trên Kubernetes 1.31 ở cluster A nhưng không ở cluster B do CNI, CSI, region quota hoặc policy khác. Compatibility matrix phải bao gồm environment/provider/capability, không chỉ major version.

## 12. Change classification và risk assessment

Phân loại change trước khi chọn quy trình.

| Class | Đặc điểm | Ví dụ | Kiểm soát |
| --- | --- | --- | --- |
| Low | Scope hẹp, backward-compatible, dễ phục hồi | Docs, portal copy, app log field | Automated tests, normal release |
| Medium | Một service/capability, có dependencies | App API additive, runtime profile patch | Contract tests, staged rollout |
| High | Shared component, stateful, nhiều consumer | CNI, gateway, DB engine, policy enforcement | Change review, canary, maintenance, rollback plan |
| Emergency | Risk bảo mật/availability cấp bách | Revoke compromised key, urgent CVE patch | Incident/Security authority, audit, rapid comms |

Risk phụ thuộc blast radius, statefulness, reversibility, observability, consumer diversity và recovery time. Một application release có thể là High nếu chạy destructive DB migration; một platform portal patch có thể Low nếu không đổi API/runtime contract.

### Change record nên có

- Change ID và owner.
- Loại change: platform/application/coordinated.
- Artifact/source/target versions.
- Affected services, tenants, clusters và regions.
- Dependency/compatibility evidence.
- Risk class và user impact.
- Rollout/maintenance window.
- Health gates và stop conditions.
- Rollback/roll-forward/compensation.
- Communication và incident contacts.
- Validation result và completion evidence.

## 13. Platform release pipeline

Một pipeline platform nên kiểm tra **khả năng dùng chung và tác động xuyên consumer**.

### Các bước

1. Source review và build artifact có provenance.
2. Unit tests cho API/controller/adapter/policy.
3. Schema/CRD/API compatibility diff.
4. Provider conformance tests.
5. Security scanning, signature và SBOM.
6. Integration tests với cluster/runtime representative.
7. Upgrade tests từ version đang supported.
8. Workload compatibility tests: HTTP, worker, job, stateful.
9. Sandbox/canary cluster rollout.
10. Platform SLO/health gates.
11. Release notes, compatibility matrix và migration docs.
12. Progressive rollout và observed-state verification.

### Test những gì?

- Controller reconcile success và idempotency.
- CRD conversion/webhook compatibility.
- Admission latency/deny behavior.
- DNS, CNI, gateway, TLS và identity.
- CSI attach/mount/snapshot/restore.
- Node drain, disruption budgets và autoscaling.
- Telemetry ingestion/freshness.
- Self-service API và operation lifecycle.
- Existing workloads trên profile cũ.
- Rollback/roll-forward khi state đã đổi.

Platform pipeline nên có representative workload fixtures, không chỉ test component riêng.

## 14. Application release pipeline

Application pipeline tập trung vào **code, data, business behavior và service-level reliability**.

### Các bước

1. Source review và unit tests.
2. Dependency/security scanning.
3. Build image và provenance/attestation.
4. API/event/database contract tests.
5. Integration tests với dependencies.
6. Config validation và secret-reference checks.
7. Runtime profile/capability validation.
8. Staging/production-like tests.
9. Migration precheck/backfill plan nếu có.
10. Canary/rolling/blue-green rollout.
11. Application SLI/SLO và business gates.
12. Release record, catalog update và post-release observation.

### Pipeline không nên sở hữu platform internals

App pipeline có thể request runtime profile và kiểm tra capability; không nên tự nâng CNI, CRDs, node image hoặc cluster-admin resources để “làm cho deployment pass”. Những thay đổi shared infrastructure cần platform owner và release workflow tương ứng.

## 15. Rollout platform update

Platform rollout thường chọn đơn vị là cluster, node pool, zone, region, tenant hoặc capability cohort.

### Ví dụ cluster upgrade

~~~mermaid
flowchart TD
    A[Inventory clusters and workloads] --> B[Check provider/API compatibility]
    B --> C[Upgrade sandbox cluster]
    C --> D[Run representative workload tests]
    D --> E[Canary one production cluster]
    E --> F{Platform and app health pass?}
    F -->|Yes| G[Expand cluster cohorts]
    F -->|No| H[Pause and recover]
    G --> I[Verify all observed versions]
    I --> J[Publish completion and support matrix]
~~~

### Health gates

- Control plane/API availability.
- Node readiness, scheduling and autoscaler.
- DNS resolution, CNI connectivity and gateway routes.
- Storage attach/mount and data integrity.
- Workload identity and certificate validation.
- Representative app success/latency.
- Worker lag and job completion.
- Telemetry freshness and alert delivery.
- Platform operation success and error rate.

Không chỉ kiểm tra cluster Ready. Cần xác minh workload và business paths đại diện.

## 16. Rollout application update

Application rollout thường chọn đơn vị là service revision, tenant, region, traffic percentage hoặc consumer cohort.

### Ví dụ canary

~~~mermaid
flowchart TD
    A[Build and validate app artifact] --> B[Deploy to staging]
    B --> C[Verify contracts and migrations]
    C --> D[Deploy canary cohort]
    D --> E[Measure app and business SLI]
    E --> F{Gates pass?}
    F -->|Yes| G[Increase traffic gradually]
    F -->|No| H[Pause, disable flag or recover]
    G --> I[Complete rollout]
    I --> J[Update service catalog and release record]
~~~

### Health gates

- Request success/latency theo revision.
- Business outcome và data correctness.
- Dependency error/latency.
- Queue age, retries và DLQ.
- Readiness, restart, OOM và saturation.
- Security/auth failures.
- Feature flag cohort metrics.
- Cost/concurrency changes.

Nếu app deploy làm shared dependency quá tải, cần phối hợp Data/Platform Owner nhưng Service Owner vẫn sở hữu quyết định business rollback.

## 17. Coordinated change: khi platform và application cần phát hành cùng nhau

Có những thay đổi không thể thực hiện độc lập. Ví dụ:
- Platform thêm workload API v2; app template bắt đầu sinh v2 manifest.
- Platform nâng gateway controller hỗ trợ route feature mới; app khai route mới.
- Identity platform đổi issuer; app chuyển token audience/claims.
- Runtime profile đổi shutdown semantics; app cập nhật signal handler.
- Data platform nâng broker protocol; app producer/consumer cần nâng client library.

### Một coordinated release plan

1. Xác định dependency và owner cho từng artifact.
2. Công bố target versions và compatibility window.
3. Platform cung cấp capability/API trước ở dev/staging.
4. App team cập nhật code/config/contracts trên staging.
5. Chạy mixed-version tests.
6. Nâng platform canary cohort.
7. Deploy app canary vào cohort đã hỗ trợ.
8. Quan sát platform SLO và application SLI.
9. Mở rộng theo thứ tự dependency.
10. Retire old capability/contract sau consumer verification.

### Dependency graph

~~~mermaid
flowchart LR
    P[Platform API v2] --> A[Provider adapter v5]
    A --> R[Runtime profile v4]
    R --> T[Application template v3]
    T --> S[Service release using new intent]
    S --> O[Observed workload state]
~~~

Thứ tự thật phụ thuộc implementation. Mục tiêu là không cho app yêu cầu capability trước khi provider/adapter hỗ trợ và không retire API cũ trước khi consumer migration xong.

## 18. Runtime profile update và application adoption

Runtime profile thường do platform team publish, nhưng từng workload cần quyết định adoption.

### Platform profile release

- Thay đổi defaults/limits/lifecycle behavior.
- Công bố supported providers/environments.
- Có version mới và migration notes.
- Kiểm tra old profile còn chạy trong support window.
- Có health gates và observed state.

### Application adoption

- Xem diff và impact.
- Kiểm tra resource, probes, shutdown, scaling và network.
- Test trên dev/staging.
- Cập nhật profile reference trong workload intent.
- Rollout theo service strategy.
- Theo dõi SLO/usage và revert nếu cần.

### Không thay alias stable âm thầm

Nếu workload chỉ tham chiếu stable, platform có thể thay behavior mà team không biết. Với production, nên pin hoặc lock profile version; nếu dùng channel động, cần materialize resolved version trong operation/release record và có notification/approval semantics.

## 19. Template update và application repository update

Template là sản phẩm platform dành cho project mới. Repository được sinh ra trở thành tài sản của application team.

| Hoạt động | Owner | Tác động |
| --- | --- | --- |
| Sửa template source | Developer Platform | Project tạo mới |
| Publish template version | Developer Platform | Template catalog/registry |
| Thay template engine | Developer Platform | Generator behavior và compatibility |
| Nâng generated CI workflow trong repo hiện tại | Application Owner sau migration PR | Một repository/service |
| Nâng SDK/dependency trong app | Application Owner | App artifact/runtime |
| Nâng template-generated metadata | Coordinated | Catalog/API/runtime contract |

### Quy trình template migration

- Platform publish new template version và changelog.
- Catalog tìm generated projects đang dùng version cũ.
- Migration tool preview diff, giữ customizations.
- App team review/merge PR.
- Pipeline validate build, security, runtime và deployment.
- Catalog ghi migrated version/observed state.

**Template release không tự động nâng mọi repository đã sinh.** Cần migration rõ, có owner và kiểm thử.

## 20. Policy update và application remediation

Policy bundle do Platform/Security sở hữu; việc sửa application để đáp ứng policy thường do Service Owner thực hiện.

### Ví dụ policy mới yêu cầu image ký số

Platform/Security:
- Publish rule, scope và enforcement date.
- Chạy audit mode để tìm images chưa có signature.
- Cung cấp reason code và cách lấy attestation.
- Có exception process/expiry.
- Canary enforce và theo dõi deny rate.

Application Team:
- Build qua trusted pipeline.
- Publish image digest/signature/provenance.
- Cập nhật deployment reference.
- Validate staging và production.
- Xử lý exception nếu có lý do hợp lệ.

### Policy enforcement không phải app release

Policy có thể chặn deploy mà không đổi app code. Nhưng remediation có thể cần app release mới để đổi base image hoặc pipeline. Hai thay đổi cần liên kết trong change record và consumer inventory.

## 21. Node image, base image và container image: ba loại update khác nhau

Ba khái niệm thường bị gộp:

- **Node image:** OS/kernel/agent/container runtime trên worker node; Platform Operations quản lý.
- **Base image:** image nền mà app build kế thừa; thường Platform hoặc Security publish, app team chọn và rebuild.
- **Application image:** artifact chứa code và dependencies của service; Application Team sở hữu.

### Ma trận ownership

| Update | Owner phát hành | Consumer action |
| --- | --- | --- |
| Node OS/kernel patch | Platform/Infra | App phải chịu được reschedule/restart |
| Container runtime upgrade | Platform | Kiểm tra runtime behavior và image compatibility |
| Approved base image mới | Platform/Security | App rebuild/test/publish image mới |
| App dependency patch | Application Team | Build/test/deploy app artifact |
| App code release | Application Team | Canary và verify business behavior |

Platform có thể cung cấp base image đã harden, nhưng app team vẫn phải rebuild để nhận patch nếu image được copy vào application artifact. Nâng node image không tự cập nhật library bên trong container image.

## 22. Managed provider: phân biệt provider maintenance với platform/app changes

Managed Kubernetes, database, queue hoặc serverless có thể tự động cập nhật một số thành phần. Customer vẫn cần xác định phần nào provider quản theo SLA và phần nào tổ chức phải kiểm soát.

| Change | Provider | Internal Platform/Data Team | Application Team |
| --- | --- | --- | --- |
| Managed control plane patch | Thực hiện theo offering | Theo dõi window/compatibility | Kiểm tra API compatibility |
| Worker node image | Tùy mode/ownership | Điều phối node pool nếu customer-managed | Chịu restart/reschedule |
| Managed DB engine patch | Provider thực hiện | Điều phối maintenance/backup evidence | Kiểm tra driver/query/connection |
| Managed broker protocol | Provider vận hành service | Kiểm tra bindings/quotas/monitoring | Kiểm tra client compatibility |
| Serverless host patch | Provider | Quản config/identity/integration | App tuân runtime contract |
| App image release | Không sở hữu | Cung cấp runtime/policy | Build và deploy |

Đừng coi provider SLA là bảo đảm application SLO. Provider có thể hoàn thành maintenance đúng hợp đồng nhưng connection reset vẫn cần app retry/idempotency và platform alerting.

### Provider change notice

Platform/Cloud Owner nên theo dõi:
- Scheduled maintenance.
- API/feature deprecations.
- Region/service quota changes.
- Runtime version support.
- Network/identity behavior changes.
- Provider incident advisories.
- Backup/restore and DR semantics.

Nếu provider update tự động và không thể trì hoãn, cần có compatibility test, maintenance notification, recovery route và service owner contact.

## 23. Release calendar và maintenance window

Một release calendar chung giúp thấy dependencies, nhưng không nên biến mọi application release thành phụ thuộc vào platform maintenance.

### Platform calendar

- Cluster upgrade windows.
- Node/OS patch windows.
- Shared service changes.
- Policy enforcement deadlines.
- API/CRD deprecations.
- Certificate/identity rotation.
- Provider maintenance.
- DR/restore exercises.

### Application calendar

- Product launches và high-traffic events.
- Database migrations.
- API/event contract sunsets.
- Feature flag rollout.
- Client/partner release dependencies.
- Freeze windows và batch deadlines.

### Coordinated calendar entry

Cần liên kết change IDs, owner, affected service refs, dependency, expected impact, rollout window và communication. Nếu không có coupling, app team vẫn có thể phát hành độc lập trong maintenance period nếu risk policy cho phép.

## 24. Approval và change authority

Approval nên theo **loại change, risk và blast radius**, không theo việc change được gọi là platform hay app một cách máy móc.

| Change | Người quyết định thường gặp | Tham vấn |
| --- | --- | --- |
| Platform API additive release | Platform Product/Engineering Owner | Consumer representatives |
| Cluster/node upgrade | Platform Operations Owner | SRE, Security, app owners |
| Policy enforcement | Security/Policy Owner | Platform, affected app teams |
| App feature release | Service Owner/Product Owner | SRE/QA theo risk |
| Destructive DB migration | Data Owner + Service Owner | Security/Compliance khi cần |
| Identity trust/key rotation | Identity/Security Owner | Platform và app consumers |
| Emergency shared outage fix | Incident Commander/authorized operator | Platform, Security, affected service owners |
| Provider maintenance response | Cloud/Platform Owner | Data/app owners |

Một approval không thay validation. Người phê duyệt cần thấy diff, consumer impact, tests, rollout plan và recovery evidence.

## 25. Rollback platform update

Platform rollback có thể phức tạp vì shared state và nhiều consumer.

### Ví dụ

- Portal UI: rollback frontend version nếu API contract tương thích.
- Controller: rollback image có thể không đủ nếu CRD/object schema đã thay.
- Kubernetes control plane: downgrade có thể không được hỗ trợ.
- CNI: rollback có thể cần node/pod restart hoặc thao tác provider cụ thể.
- CSI/storage: dữ liệu/volume metadata có thể không tương thích ngược.
- Policy: rollback rule có thể mở lại security risk.
- Identity key rotation: không khôi phục trust với key bị compromise.

### Platform recovery plan cần có

- Supported rollback/roll-forward direction.
- Component dependency order.
- State/schema migration constraints.
- Affected cluster/tenant inventory.
- Provider support and escalation.
- Health gates và stop conditions.
- Communication và incident roles.
- Evidence sau phục hồi.

Không giả định mọi platform update có nút rollback. Một số change chỉ hỗ trợ roll-forward hoặc restore theo vendor runbook.

## 26. Rollback application update

Application rollback thường đổi app artifact/config về revision trước, nhưng vẫn phải xét data và external side effects.

### Kiểm tra trước rollback

- Old code có đọc được database state mới không?
- Event mới đã publish chưa?
- Cache/session format có thay đổi không?
- API response/request behavior đã được consumer sử dụng chưa?
- Migration có destructive step không?
- Side effects thanh toán/gửi email/fulfillment đã xảy ra chưa?
- Feature flag có thể tắt để phục hồi behavior không?

### Chọn phương án

- Rollback image/config nếu old version tương thích state.
- Disable feature flag nếu behavior mới được tách riêng.
- Roll-forward nếu schema/state không downgrade an toàn.
- Compensating action cho side effects đã xảy ra.
- Pause rollout và isolate cohort nếu chưa rõ impact.

Service Owner chịu trách nhiệm app rollback; Platform hỗ trợ khi runtime/provider capability là nguyên nhân hoặc cần thao tác shared infrastructure.

## 27. Incident: xác định fault domain mà không đẩy trách nhiệm qua lại

Một incident có thể bắt đầu từ platform update nhưng bộc lộ qua app SLI; hoặc bắt đầu từ app update rồi làm shared dependency quá tải.

### Ví dụ tình huống

Platform nâng CNI trên một cluster. Sau change, một số namespace có DNS timeout; orders-api 5xx tăng; worker retry nhiều hơn và database connections tăng. Cần phân biệt:
- Platform network/DNS: route, resolver, policy, dataplane.
- Application: retry storm, timeout, connection pool behavior.
- Dependency: database saturation.
- Observability: liệu telemetry pipeline có đang phản ánh đủ tình trạng?

### Incident response

1. Chỉ định Incident Commander và technical lead.
2. Ghi timeline platform release, app release và user impact.
3. Xác định affected clusters, services, cohorts và revisions.
4. Thu DNS/network, pod, gateway, trace, database và provider evidence.
5. Chọn mitigation có owner, stop condition và rollback scope.
6. Xác minh service SLI và business outcome sau phục hồi.
7. Ghi corrective actions cho từng lớp.

Không rollback cả app lẫn CNI cùng lúc nếu chưa hiểu state, trừ khi cần hành động khẩn cấp để giảm impact và IC chấp nhận trade-off. Giữ evidence để tránh mất khả năng tìm nguyên nhân.

## 28. Observability: phân biệt platform health với application health

| Signal | Platform owner | Application owner |
| --- | --- | --- |
| Self-service API availability | Platform | Consumer báo lỗi/request context |
| Controller reconcile queue | Platform | Cung cấp desired intent hợp lệ |
| Node readiness/capacity | Platform | Khai resource hợp lý |
| DNS/CNI/gateway | Network/Platform | Dùng endpoint/binding đúng |
| Pod readiness implementation | Runtime mechanism | App endpoint semantics |
| Request success/latency | Shared telemetry | Service Owner chịu SLO |
| Business correctness | Hỗ trợ telemetry | Business/Service Owner |
| Collector ingestion | Observability Platform | Instrumentation/export config |
| Queue backlog | Broker Platform + Service Owner | Consumer processing |
| DB engine health | Data Platform | Query/connection behavior |

### Correlation cần có

Mỗi release nên gắn:
- Platform release ID/capability version.
- App release ID/image digest.
- Environment/cluster/region.
- Runtime profile/policy version.
- Operation ID và change record.

Nhờ vậy, dashboard có thể so sánh workload behavior trước/sau platform update và app update. Không đưa high-cardinality hoặc dữ liệu nhạy cảm vào metric labels.

## 29. SLO và success criteria cho từng loại update

### Platform SLO

- Self-service API availability.
- Provisioning/reconcile success và latency.
- Cluster/control plane availability.
- DNS/gateway/network success.
- Identity/secret integration.
- Telemetry ingestion freshness.
- Upgrade/maintenance success.
- Platform incident blast radius.

### Application SLO

- Request availability và latency.
- Worker processing success/oldest message age.
- Scheduled job completion/deadline.
- Business transaction correctness.
- Dependency availability/latency.
- Data freshness/consistency.
- User-visible error rate.

### Coordinated success

Một platform update có thể đạt platform SLO nhưng một application vẫn lỗi vì app không chịu được connection reset. Một app update có thể đạt unit/integration tests nhưng tạo tải vượt capacity shared cluster. Do đó cần đo cả SLO riêng và end-to-end outcome; owner vẫn giữ accountability tương ứng.

## 30. Deprecation và lifecycle management

Platform capability và application contract có thể có lịch retire khác nhau.

### Platform deprecation

- API/CRD/profile/policy/adapter cũ được công bố deprecated.
- Catalog tìm consumer và owner.
- Platform cung cấp replacement, migration docs và support window.
- App teams nâng manifests/config/templates theo kế hoạch.
- Platform theo dõi adoption và exceptions.
- Retire capability khi consumer inventory/evidence đạt.

### Application deprecation

- Service/API/event version cũ được đánh dấu.
- Service Owner thông báo consumers.
- Consumer teams chuyển sang contract mới.
- Data/job/partner dependencies được xác minh.
- Ngừng producer/endpoint cũ.
- Xóa schema/route/field sau retention và recovery window.

### Không retire platform capability khi app vẫn phụ thuộc

Platform có thể kết thúc support theo security/EOL deadline, nhưng cần consumer inventory và migration path. Với rủi ro nghiêm trọng, có thể phải block sớm; khi đó cần exception governance, escalation và communication.

## 31. Ownership matrix cho coordinated changes

| Tác vụ | Platform Team | Application Team | Security/Data/SRE |
| --- | --- | --- | --- |
| Publish runtime/API capability | A/R | C | Security C |
| Khai app requirement | C | A/R | Data/Security C |
| Compatibility matrix | A/R | R xác nhận consumer | C |
| Build app artifact | I/C | A/R | Security C |
| Upgrade cluster/provider | A/R | I/C | SRE C, provider C/R |
| Migrate app schema | C | A/R hoặc Data Owner | Data A/R |
| Update policy | A/R cùng Security | C/remediate | Security A |
| App rollout/canary | C hỗ trợ | A/R | SRE C |
| Platform canary | A/R | C/validate workload | SRE C |
| Incident coordination | R theo fault domain | R theo fault domain | IC A |
| Final service acceptance | C | A/R | Business/Data C |
| Capability retirement | A/R | R migrate consumers | Security/Data C |

RACI thực tế cần có một Accountable owner cho từng quyết định. Bảng trên minh họa vai trò phổ biến; không thay tổ chức-specific ownership.

## 32. Ví dụ thực hành: nâng cluster và phát hành tính năng Checkout cùng tuần

**Bối cảnh:** Platform Team muốn nâng cluster từ Kubernetes 1.30 lên 1.31, cập nhật node image và gateway controller. Nhóm Checkout muốn phát hành orders-api với API v2, thêm fulfillmentRegion và tăng worker concurrency.

### Bước 1 — Tách change records

Platform change:
- Cluster/provider versions.
- Node pool và gateway controller.
- Supported APIs/CRDs.
- Maintenance window và cluster canary.

Application change:
- Image digest/API v2.
- Database/event schema migration.
- Runtime profile/concurrency.
- Business canary và rollback.

### Bước 2 — Phân tích dependency

Gateway controller mới cần API route version mới; app v2 muốn dùng field route mới. Worker concurrency tăng làm database connections cao hơn. Cluster upgrade drain node có thể restart worker trong lúc queue đang backlog.

### Bước 3 — Lập thứ tự

1. Platform test gateway controller trên sandbox/cluster canary.
2. Publish capability và compatibility matrix.
3. Checkout test API v2/route trên staging.
4. Checkout kiểm tra worker drain/idempotency và DB connection budget.
5. Platform nâng một production cohort.
6. Checkout deploy app canary vào cohort đã hỗ trợ.
7. Quan sát gateway 5xx, API latency, DB saturation, worker lag và business correctness.
8. Mở rộng từng rollout theo health gates.

### Bước 4 — Điều kiện dừng

- Platform: gateway route acceptance fail, DNS/network errors hoặc node readiness không đạt.
- Checkout: request success/latency xấu, misrouted orders, worker DLQ hoặc DB connection saturation.
- Coordinated: telemetry stale/unknown hoặc không thể xác định cohort impact.

### Bước 5 — Recovery

Nếu gateway controller gây lỗi diện rộng, Platform dừng cluster cohort và theo recovery contract. Nếu app v2 gây lỗi business behavior, Checkout tắt feature flag hoặc rollback app nếu data compatible. Nếu cả hai có tương tác, IC điều phối mitigation và giữ hai change records liên kết.

### Bước 6 — Hoàn tất

- Platform xác minh observed cluster/gateway versions và platform SLO.
- Checkout xác minh app revision, data migration, API usage và business SLI.
- Catalog cập nhật desired/observed capability và service release.
- Post-change review ghi dependency tests cần bổ sung.

## 33. Anti-pattern khi trộn lẫn platform và application updates

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Platform team deploy app code thay service owner | Business ownership mơ hồ | Service Owner quản app release |
| App pipeline tự nâng shared CNI/CRD | Blast radius vượt quyền app | Platform release workflow |
| Gộp cluster upgrade và DB migration vào một change | Khó xác định nguyên nhân/rollback | Change records tách, dependency link |
| Mọi app phải chờ platform release | Platform trở thành bottleneck | Compatibility contract và independent trains |
| Platform update không inventory consumers | Workload cũ bị phá | Catalog/runtime inventory |
| App update không kiểm tra runtime capability | Deploy fail hoặc behavior sai | Preflight capability negotiation |
| Template update được coi là app migration | Customizations bị ghi đè | Explicit generated-project migration |
| Node patch được coi là base-image patch | App libraries không được vá | Phân biệt node/base/app images |
| Managed provider maintenance bị bỏ qua | Restart/connection reset bất ngờ | Provider notices và resilience tests |
| Rollback cả platform và app cùng lúc | Mất evidence, state lệch | Recovery scope theo fault domain |
| Một dashboard aggregate cho mọi release | Canary failure bị che | Version/cohort correlation |
| Không có owner cho coordinated change | Dependency bị bỏ sót | Named change coordinator/owners |

## 34. Metrics để đánh giá hai release trains

| Metric | Platform update | Application update |
| --- | --- | --- |
| Change failure rate | Upgrade gây platform incident | Release gây app incident |
| Rollout duration | Cluster/capability cohort | Service/traffic cohort |
| Rollback/roll-forward rate | Platform recovery frequency | App recovery frequency |
| Compatibility test escape | Workload/provider regression | Consumer/data regression |
| Consumer migration lead time | Adoption của capability mới | Adoption của API/schema/app release |
| Blast radius | Tenant/cluster/workload affected | User/service/dependency affected |
| SLO impact | Platform SLO burn | Application SLO burn |
| Maintenance toil | Ops hours per platform release | Team hours per app release |
| Version drift | Cluster/capability divergence | App/profile/config divergence |
| Change coordination overhead | Cross-team dependency effort | Consumer/partner migration effort |

Đo riêng giúp xác định bottleneck thuộc platform product, app engineering hay coordination. Không khuyến khích giảm change failure rate bằng cách trì hoãn mọi change; mục tiêu là thay đổi thường xuyên với risk được kiểm soát.

## 35. Checklist trước khi cập nhật

### Phân loại và ownership

- [ ] Xác định change là platform, application hay coordinated.
- [ ] Ghi artifact/source/target versions và immutable digest.
- [ ] Có accountable owner, executor và approver.
- [ ] Xác định consumer, service, tenant, cluster và region bị ảnh hưởng.
- [ ] Liên kết các change records có dependency.

### Compatibility và validation

- [ ] Kiểm tra provider/runtime/API/schema compatibility.
- [ ] Xác minh old/new versions cùng tồn tại trong rollout window.
- [ ] Test representative HTTP, worker, job và stateful workloads.
- [ ] Kiểm tra data migration, queue retention, identity, network và secrets.
- [ ] Có health gates, stop conditions và telemetry freshness.
- [ ] Staging/sandbox đủ production-like cho failure mode cần kiểm tra.

### Rollout và recovery

- [ ] Chọn cohort phù hợp với blast radius.
- [ ] Có maintenance/communication plan nếu shared capability bị ảnh hưởng.
- [ ] App graceful shutdown/drain và idempotency đã được test.
- [ ] Rollback/roll-forward/compensation được xác định trước.
- [ ] Provider escalation và on-call contacts sẵn sàng.
- [ ] Xác minh observed state sau rollout.

### Sau cập nhật

- [ ] Platform SLO và app SLI đạt mục tiêu.
- [ ] Business outcome và data correctness được xác nhận.
- [ ] Catalog cập nhật desired/observed versions.
- [ ] Deprecation/adoption/exception được theo dõi.
- [ ] Release notes, runbooks và support matrix được cập nhật.
- [ ] Post-change review ghi lessons và action owners.

### Câu hỏi tự luyện

1. Điểm khác nhau cốt lõi giữa platform update và application update là gì?
2. Vì sao nâng node image không tự động vá library nằm trong application image?
3. Khi runtime profile mới được publish, ai quyết định workload nào adopt profile đó?
4. Vì sao platform release và application release nên có release trains riêng?
5. Khi nào hai release cần coordinated rollout?
6. Một application release làm tăng database connections sau CNI upgrade; ai cần tham gia incident và vì sao?
7. Tại sao managed provider maintenance vẫn cần application resilience tests?
8. Ai chịu trách nhiệm nâng repository đã sinh từ template cũ?
9. Vì sao cluster Ready không đủ để chứng minh platform upgrade thành công?
10. Khi rollback platform component không được hỗ trợ, cần chuẩn bị recovery path nào?
11. Làm thế nào để xác định platform capability đã có thể retire?
12. Những metadata nào cần liên kết platform release với app release để điều tra sự cố?

**Kết luận:** phân biệt cập nhật nền tảng với cập nhật ứng dụng sử dụng nền tảng giúp IDP tiến hóa có trật tự và giữ ownership rõ ràng. Platform Team chịu trách nhiệm phát hành, kiểm chứng và vận hành shared capabilities; Application Team chịu trách nhiệm code, config, data, business behavior và adoption của service; Security, Data, SRE và provider tham gia theo control/dependency. Hai release trains nên độc lập khi contract ổn định, phối hợp khi có dependency và cùng dùng consumer inventory, compatibility matrix, health gates, observed-state evidence cùng recovery plans. Khi mỗi change có owner, scope, version và success criteria cụ thể, tổ chức có thể nâng nền tảng thường xuyên đồng thời phát hành tính năng ứng dụng mà giảm gián đoạn cho developer và người dùng cuối.
