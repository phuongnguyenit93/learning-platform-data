# Phân định vận hành nền tảng thực thi với trách nhiệm của nhóm phát triển

## 1. Vì sao cần phân định trách nhiệm vận hành?

Một **Internal Developer Platform (IDP)** cung cấp năng lực để developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi workload chạy trên Kubernetes, VM, managed container hoặc serverless runtime, nhiều bên cùng tham gia vào một kết quả: ứng dụng phải phục vụ người dùng, dữ liệu phải an toàn, tài nguyên phải đủ, network phải thông suốt và nền tảng phải được nâng cấp.

Nếu không phân định rõ **ai chịu trách nhiệm cho điều gì**, các sự cố thường bị đẩy qua lại. Developer cho rằng cluster, DNS hoặc gateway là việc của platform; platform cho rằng app có readiness sai, connection leak hoặc không bắt tín hiệu shutdown; Security chỉ được gọi khi sự cố đã xảy ra; còn người trực không biết ai có quyền thực hiện hành động phục hồi.

Hãy xét ba workload:

- `orders-api`: HTTP API xử lý đơn hàng.
- `payment-events-worker`: consumer xử lý sự kiện thanh toán, phụ thuộc broker và database.
- `daily-reconciliation`: scheduled job đối soát dữ liệu theo kỳ nghiệp vụ.

Platform Team vận hành cluster, node pools, CNI, DNS, gateway, admission, identity integration và telemetry pipeline. Nhóm Checkout sở hữu code, image, cấu hình nghiệp vụ, health handlers, dependency behavior và SLO của API/worker. Nhóm Finance sở hữu logic đối soát và tính đúng đắn output của job. Khi gateway ngừng route, Platform cần điều tra và phục hồi shared capability. Khi app deploy mới làm API trả lỗi, Service Owner phải điều tra code/config; Platform hỗ trợ kiểm tra runtime. Khi database đầy kết nối vì worker scale quá mạnh, cần phối hợp cả hai bên và owner database.

**Một ranh giới trách nhiệm tốt không tạo ra hai nhóm làm việc biệt lập. Nó xác định ai sở hữu kết quả, ai vận hành cơ chế, ai quyết định thay đổi và cách phối hợp khi một sự cố đi qua nhiều lớp.**

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của platform team, application/service owner, SRE, security và nhà cung cấp managed runtime.
2. Thiết kế mô hình ownership, RACI, service contract và support boundaries.
3. Xác định ai chịu trách nhiệm cho cluster lifecycle, workload runtime, security, capacity, networking, observability và dữ liệu.
4. Thiết lập SLO, on-call, incident escalation và phối hợp xử lý sự cố xuyên lớp.
5. Quản lý change/release, patching, backup/restore, disaster recovery và exception.
6. Tổ chức shared responsibility khi dùng Kubernetes, VM và managed services.
7. Đo hiệu quả vận hành nền tảng, toil, developer experience và độ rõ ràng của trách nhiệm.

## 2. Platform là sản phẩm nội bộ, không chỉ là đội giữ cluster

IDP nên được vận hành như **một sản phẩm nội bộ có người dùng, hợp đồng và kết quả đo được**. Developer là consumer; platform team là product/engineering owner của các capability; Security và SRE có thể là stakeholder hoặc owner của một số control; tổ chức quyết định risk appetite và ngân sách.

### Platform team cung cấp điều gì?

- **Golden paths:** template, runtime profile, deployment workflow và self-service APIs.
- **Shared runtime capabilities:** cluster/VM pools, scheduler, network, DNS, ingress/gateway, storage, workload identity.
- **Policy enforcement:** admission, RBAC baseline, quota, approved images, secret integration và audit.
- **Developer experience:** service catalog, docs, preview/diff, operation status và support route.
- **Operational foundations:** telemetry, platform SLO, incident response, upgrades, capacity planning và recovery.
- **Compatibility contract:** supported versions, capability matrix, deprecation và migration guidance.

### Platform team không tự động sở hữu mọi hành vi của app

Một platform có thể bảo đảm workload được schedule theo đúng resource request, nhưng không thể bảo đảm query SQL của ứng dụng hiệu quả. Nó có thể cung cấp readiness probe mechanism, nhưng Service Owner phải implement endpoint đúng. Nó có thể cấp queue binding, nhưng owner ứng dụng chịu trách nhiệm idempotency và tính đúng đắn của side effects.

**Platform chịu trách nhiệm về khả năng được cung cấp và vận hành theo contract; Service Owner chịu trách nhiệm về cách ứng dụng sử dụng khả năng đó và kết quả nghiệp vụ.**

## 3. Bản đồ ownership theo lớp vận hành

| Lớp | Ví dụ tài sản/năng lực | Owner chính thường gặp | Consumer |
| --- | --- | --- | --- |
| Application/business | Code, business rules, API/event contracts, feature flags | Service Owner | User, service khác |
| Workload runtime | Image, Deployment/Job intent, resource override, health/shutdown | Service Owner trong profile được hỗ trợ | Runtime platform |
| Tenant/environment | Namespace, quota, team bindings, environment policy | Platform/Tenant Operations | Một team và workloads |
| Shared runtime | Cluster, nodes, scheduler, CNI, DNS, gateway, CSI | Platform Operations | Nhiều tenant |
| Security controls | Org policy, identity trust, admission, audit, vulnerability rules | Security + Platform theo control | Toàn tổ chức |
| Data services | Database, broker, object store, backup, retention | Data/service owner; provider tùy mô hình | Application workloads |
| Observability | App instrumentation, collectors, telemetry backend, alert routing | Shared ownership | Developer, SRE, platform |
| Cloud/provider | Region, account, service quota, managed control plane | Cloud/platform owner và provider | Platform và app teams |

Đây là **mô hình tham khảo**. Một tổ chức có thể có nhóm Database Platform, Network Platform, Developer Productivity, SRE hoặc Security Engineering riêng. Điều quan trọng là mỗi capability có owner được công bố và consumer biết đường hỗ trợ.

### Không dùng tên nhóm thay cho ownership

Một thành phần như gateway có thể do Network Team vận hành, Platform Team quản integration, Security Team định nghĩa policy và Service Owner chịu trách nhiệm auth ở API. Hãy phân biệt **ownership của component, policy và consumer behavior**.

## 4. Ba kiểu trách nhiệm: kết quả, cơ chế và quyền quyết định

Mỗi hoạt động nên trả lời ba câu hỏi:

1. **Outcome owner:** ai chịu trách nhiệm cuối cùng cho kết quả? Ví dụ Service Owner chịu trách nhiệm đơn hàng được tạo đúng.
2. **Capability operator:** ai vận hành cơ chế cần thiết? Ví dụ Platform Team vận hành gateway và cluster.
3. **Decision authority:** ai được phê duyệt thay đổi/rủi ro? Ví dụ Security quyết định ngoại lệ public exposure; Platform quyết định node maintenance; Service Owner quyết định release nghiệp vụ.

Một đội có thể vận hành một thành phần mà không sở hữu mọi quyết định về cách consumer sử dụng nó. Ngược lại, application team chịu trách nhiệm SLO của API nhưng không có quyền sửa CNI toàn cluster.

### Ví dụ

Khi `orders-api` không thể gọi `inventory-api`:

- Service Owner xác minh URL/binding, timeout, credentials, retry behavior và app logs.
- Platform Network kiểm tra DNS, route, egress policy, gateway hoặc mesh.
- Inventory Owner xác minh service health và quyền consumer.
- Security/Identity kiểm tra workload identity, audience và policy khi có dấu hiệu authorization failure.

**Không chuyển ticket chỉ dựa trên giả thuyết.** Dùng request ID, timestamps, DNS/network tests, traces và provider status để xác định lớp gây lỗi; trong lúc đó incident lead điều phối việc phục hồi.

## 5. RACI: biến trách nhiệm thành quyết định cụ thể

RACI ghi rõ ai **Responsible** (thực hiện), **Accountable** (chịu trách nhiệm cuối), **Consulted** (được tham vấn) và **Informed** (được thông báo). Mỗi hoạt động nên có một accountable owner rõ ràng; nếu mọi nhóm cùng accountable, quyết định thường bị trì hoãn.

### RACI tham khảo

| Hoạt động | Service Owner | Platform Ops | Security | SRE/Incident | Cloud Provider |
| --- | --- | --- | --- | --- | --- |
| Code và business logic | A/R | I | C | C | I |
| App image/build pipeline | A/R | C | C | I | I |
| Runtime profile/golden path | C | A/R | C | C | I |
| Cluster/node lifecycle | I | A/R | C | C | R/C theo dịch vụ |
| CNI/DNS/gateway integration | C | A/R | C | C | C/R theo dịch vụ |
| Workload identity policy | R/C | R | A | I | C |
| App authorization | A/R | C | C | I | I |
| Namespace/team quota | C | A/R | C | C | C |
| App SLO | A/R | C | I | C | I |
| Platform SLO | I | A/R | C | C | C |
| App incident | A/R | C/R hỗ trợ | C | R điều phối nếu cần | C |
| Shared platform incident | C | A/R | C | R điều phối nếu cần | R/C |
| Backup dữ liệu nghiệp vụ | A/R hoặc Data Owner | C | C | C | C/R theo hợp đồng |
| Cluster backup/restore | I | A/R | C | C | C/R theo dịch vụ |
| Public exposure exception | R yêu cầu | R triển khai | A | C | I/C |

Ký hiệu RACI trong bảng là ví dụ; **một hoạt động có thể có nhiều Responsible nhưng chỉ nên có một Accountable**. Vai trò Cloud Provider phụ thuộc shared responsibility model và hợp đồng dịch vụ thực tế.

### RACI không thay service contract

RACI cho biết ai tham gia quyết định; contract định nghĩa capability, input/output, SLO, support hours, escalation và giới hạn. Cả hai cần được duy trì cùng catalog/runbook để không chỉ tồn tại trong một tài liệu tĩnh.

## 6. Service contract giữa Platform Team và Application Team

Một **runtime service contract** là cam kết hai chiều.

### Platform cam kết

- Các runtime profiles/capabilities nào được hỗ trợ, ở environment/provider nào.
- API/template nào có thể sử dụng và versioning ra sao.
- Cách cấp workload identity, network binding, DNS, storage và observability.
- Resource bounds, quota, supported scaling, startup/shutdown semantics.
- Platform SLO, maintenance windows, incident communication và support route.
- Các phiên bản được hỗ trợ, deprecation window và migration path.
- Cách xem desired/observed status, logs, metrics, audit và operation history.

### Application Team cam kết

- Cung cấp artifact có provenance và tuân thủ security policy.
- Khai báo owner, dependencies, data classification và workload intent chính xác.
- Implement health, graceful shutdown, timeout, retry và idempotency phù hợp.
- Chọn resource/scaling profile trong giới hạn và theo dõi usage/cost.
- Định nghĩa service SLI/SLO, business health và runbooks.
- Quản code/config/data migrations và consumer compatibility.
- Trực on-call hoặc support theo criticality và thỏa thuận của tổ chức.

### Ví dụ contract summary

~~~yaml
# Schema hợp đồng nội bộ minh họa, không phải Kubernetes API
apiVersion: idp.example/v1
kind: RuntimeServiceContract
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  platform:
    runtimeProfile: http-standard@3.2.0
    supportRoute: platform-runtime
    platformSloRef: runtime-control-plane-slo
    supportedEnvironments: [dev, staging, production]
  application:
    serviceSloRef: orders-api-prod-slo
    healthContract:
      readinessPath: /readyz
      livenessPath: /healthz
      gracefulTermination: required
    dependencies:
      - component:default/inventory-api
      - database:checkout-prod/orders
  operations:
    serviceRunbookRef: runbook:checkout/orders-api
    escalationPolicyRef: oncall:team-checkout
~~~

Các refs phải resolve tới tài liệu/hệ thống có thẩm quyền. Không để developer tự khai `supportRoute` hoặc `ownerRef` nhằm thay đổi quyền thực tế; catalog/identity service cần xác minh.

## 7. Platform capability catalog và support boundaries

Developer cần biết capability nào được hỗ trợ **trước khi** chọn runtime. Một catalog capability tốt nên ghi:

- Capability ID và version.
- Owner team và support contact.
- Supported workload kinds và environments.
- Provider/region/cluster compatibility.
- Inputs, defaults, overrides và hard guardrails.
- SLO/availability target và maintenance window.
- Security classification và data constraints.
- Dependencies và known limitations.
- Deprecation date/support window.
- Runbooks, dashboards, migration guidance.

### Ví dụ capability status

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `SUPPORTED` | Có owner, contract, tests và support | Dùng qua golden path |
| `LIMITED` | Chỉ hỗ trợ một số workload/environment | Kiểm tra capability matrix |
| `PREVIEW` | Đang thử nghiệm, có giới hạn | Không mặc định cho production |
| `DEPRECATED` | Có thay thế và lịch ngừng | Lập migration |
| `UNSUPPORTED` | Không có cam kết vận hành | Không tự suy ra support |
| `UNKNOWN` | Chưa xác minh trạng thái | Không dùng như capability đã sẵn sàng |

**Có thể tạo được resource không đồng nghĩa capability được hỗ trợ.** Một developer có thể chạy được custom DaemonSet nhưng nếu platform không có ownership, security review, upgrade compatibility và runbook, nó không tự động trở thành một đường chạy được hỗ trợ.

## 8. Shared responsibility khi dùng Kubernetes

Kubernetes cung cấp API và các controller primitives; tổ chức vẫn phải quyết định ai quản control plane, nodes, networking, storage, policies và workloads. Với managed Kubernetes, provider quản một phần control plane theo hợp đồng; customer vẫn chịu trách nhiệm cho nhiều phần data plane và cấu hình.

| Thành phần | Platform/Cluster Operator | Application Team |
| --- | --- | --- |
| Control plane version/availability | Lên lịch nâng, theo dõi provider/control plane | Theo dõi API compatibility của manifests/operators mình dùng |
| Node OS/image/runtime | Patch, drain, replace, capacity | App chịu được restart/reschedule |
| Scheduler/resource policy | Cấu hình cluster, quotas, priorities | Khai resource requests/limits hợp lý |
| CNI/network dataplane | Cài, upgrade, policy enforcement | Khai dependency/exposure qua contract |
| CoreDNS/private DNS | Vận hành resolver/forwarding | Dùng service names/bindings đúng |
| Gateway/Ingress controller | Vận hành listeners/dataplane/cert integration | Khai route, host, auth requirements |
| Storage/CSI | Cung cấp classes, driver, lifecycle controls | Chọn durability/backup requirements và quản dữ liệu |
| Admission/RBAC baseline | Enforce guardrails và identity | Tuân policy, không tìm cách bypass |
| Deployment | Cung cấp GitOps/control plane | Quản artifact/config/release |
| App health | Cung cấp probe mechanism/telemetry | Implement endpoints và business SLI |

### Namespace không phải cluster ownership

Một team có thể có quyền tạo Deployment trong namespace nhưng không được sửa CoreDNS, CNI, CRDs, admission webhooks, node pools hoặc ClusterRoleBindings. RBAC, admission và scoped identities cần enforce ranh giới; docs/template chỉ giúp developer hiểu nó.

### Platform phải cung cấp evidence

Khi cluster được tuyên bố `READY`, cần có bằng chứng control plane/node health, CNI/DNS, storage, admission, telemetry và representative workload tests. Không chỉ dựa vào việc API server trả lời.

## 9. Shared responsibility khi dùng VM và managed runtimes

Không phải mọi workload đều chạy trên Kubernetes. Ranh giới vận hành phải được viết lại theo runtime thực tế.

| Bề mặt | VM/self-managed | Managed app/container/function |
| --- | --- | --- |
| OS/kernel patch | Platform/infra team | Thường provider quản phần host; customer quản runtime/app dependencies theo dịch vụ |
| Guest image/agent | Platform hoặc image owner | Có thể không truy cập được |
| Process supervisor | Platform cung cấp chuẩn, app implement lifecycle | Provider quản process lifecycle, app phải tuân signal/contract hỗ trợ |
| Network/firewall | Network/infra team | Provider networking + customer VPC/identity settings |
| Scaling | VM scale group/automation | Provider scaling controls theo capability |
| Scale-to-zero | Thường cần tự động hóa start/stop riêng | Tùy dịch vụ và dạng workload |
| TLS/endpoint | LB/certificate service owner | Provider endpoint/certificate features và customer domain/policy |
| Observability | Agent + app instrumentation | Native provider telemetry + app instrumentation |
| Backup | VM/data owner theo loại dữ liệu | Provider backup feature và customer retention/restore configuration |
| Availability | Hạ tầng và app phối hợp | Provider SLA không bao phủ toàn bộ application SLO |

**Đọc hợp đồng provider cụ thể.** Managed service có thể quản control plane nhưng không tự bảo đảm code, data correctness, access policy, region configuration hoặc restore test. “Serverless” không có nghĩa không ai chịu trách nhiệm vận hành.

## 10. Vòng đời shared platform: thiết kế, phát hành, vận hành và nghỉ hưu

Platform component cũng có vòng đời giống sản phẩm:

1. **Intake:** xác định consumer, problem, requirement và blast radius.
2. **Design:** capability contract, security model, ownership, SLO và provider dependencies.
3. **Build/integrate:** IaC/controller/operator, API, docs và observability.
4. **Validate:** functional, compatibility, performance, failure và policy tests.
5. **Canary:** thử trong sandbox/cluster/cohort giới hạn.
6. **Release:** công bố version, support matrix, migration và rollback/roll-forward.
7. **Operate:** capacity, incidents, patching, upgrades và service reviews.
8. **Deprecate:** inventory consumers, thông báo, migration window và exception.
9. **Retire:** xác minh không còn consumer, dữ liệu/resource được xử lý đúng, thu hồi credentials và cập nhật catalog.

### Không nâng platform bằng cách thay file rồi hy vọng mọi thứ ổn

Một CNI, gateway controller hoặc CoreDNS change có thể ảnh hưởng hàng trăm workloads. Cần compatibility tests với representative applications, maintenance/communication plan, canary, rollback/roll-forward và owner trực. Thay đổi nhỏ về cấu hình có thể có blast radius lớn hơn một app release.

## 11. Quản lý cluster lifecycle và maintenance windows

Platform Operations chịu trách nhiệm duy trì cluster hoặc runtime fleet theo contract:

- Control plane và Kubernetes version support window.
- Node OS/image/kernel/container runtime patching.
- Node replacement, drain và disruption budgets.
- Cluster autoscaler/node pool capacity.
- CNI, DNS, CSI, gateway, admission và observability upgrades.
- Certificate rotation, identity integration và secret delivery infrastructure.
- Capacity/region/provider quota và resource exhaustion.
- Backup/restore của platform configuration/state theo thiết kế.
- Inventory, vulnerability response và configuration drift.

### Maintenance plan cần có

| Trường | Nội dung |
| --- | --- |
| Scope | Cluster, node pool, region, shared component |
| Reason | Security patch, EOL, bug fix, capacity, feature |
| Affected consumers | Workloads/teams/capabilities |
| Compatibility | Version constraints, deprecated APIs, CRDs |
| Window | Thời gian, timezone, freeze constraints |
| Execution | Canary, batch size, drain strategy |
| Health gates | Control plane, node readiness, DNS, network, app SLI |
| Rollback/roll-forward | Điều kiện và người quyết định |
| Communication | Thông báo trước, status updates, completion |
| Evidence | Change record, logs, observed versions |

Maintenance window không phải lý do để application team bỏ qua readiness, graceful termination hoặc redundancy. Platform phải cung cấp lịch và semantics; app team phải làm ứng dụng chịu được disruption trong contract.

## 12. Application lifecycle và trách nhiệm service owner

Service Owner chịu trách nhiệm xuyên suốt vòng đời service, không chỉ code merge:

- Xác định business owner, consumers, data classification và criticality.
- Chọn template/runtime profile được hỗ trợ.
- Xây code, tests, artifact provenance và dependency contracts.
- Khai workload intent, resource, scaling, endpoints và identity bindings.
- Implement readiness/liveness/startup và graceful shutdown.
- Định nghĩa SLI/SLO, alerts, dashboards và runbooks.
- Quản config/feature flags, schema/event compatibility và data migrations.
- Theo dõi runtime, cost, vulnerability và deprecated capabilities.
- On-call/escalation và post-incident corrective actions.
- Decommission service, endpoint, secrets, data và resources đúng lifecycle.

### Không chuyển trách nhiệm chỉ vì app chạy trên platform

Nếu app dùng quá nhiều memory, app owner phải điều tra heap/cache/leak và chọn profile phù hợp. Platform hỗ trợ metrics/capacity và policy; không tự ý tăng limit vô hạn. Nếu app không xử lý SIGTERM, Platform có thể cung cấp lifecycle contract và examples, nhưng app team phải implement và test.

## 13. On-call: ai trực cho điều gì?

Một hệ thống nhiều tầng cần support routing dựa trên **service ownership và fault domain**, không phải một mailbox chung.

| Alert | Primary responder | Escalation |
| --- | --- | --- |
| Orders API error rate cao sau release | Checkout on-call | Platform nếu có runtime/gateway evidence |
| CoreDNS resolution lỗi nhiều namespace | Platform DNS/network on-call | Cloud/provider hoặc network team |
| Pod Pending do team quota | Tenant/platform support + service owner | Capacity approver |
| Node pool không scale dù pods Pending | Platform infrastructure | Cloud provider |
| Worker DLQ tăng sau code release | Checkout worker owner | Broker/platform khi dependency có lỗi |
| Gateway certificate expiry diện rộng | Platform edge/certificate owner | Security/CA/provider |
| Workload identity token bị deny | Service owner kiểm tra request; identity platform/security | Resource owner/policy |
| Telemetry collector ingestion giảm diện rộng | Observability platform | Provider/backend |
| Database saturation do consumer burst | Data service owner + application owner | Platform capacity nếu có runtime constraint |

### On-call contract

Cần công bố:
- Hours of coverage và mức criticality.
- Response/acknowledgement target theo severity.
- Escalation order và backup contact.
- Alert routing, paging criteria và deduplication.
- Runbooks và quyền truy cập cần thiết.
- Maintenance/hand-off và incident communication.
- Những việc không thuộc support scope và cách chuyển đúng owner.

Không tạo alert page cho mọi warning. Alert phải gắn với user impact, SLO, risk hoặc hành động cần thiết.

## 14. Incident management: một incident có thể có nhiều owner

Khi có sự cố, ưu tiên **khôi phục dịch vụ và giảm tác động**; phân định ownership không được trở thành lý do chờ đợi.

### Vai trò incident

- **Incident Commander (IC):** điều phối, xác định ưu tiên, quyết định hành động và communication.
- **Technical Lead:** dẫn điều tra kỹ thuật, giữ giả thuyết/bằng chứng và hướng phục hồi.
- **Service Owner:** cung cấp app/domain knowledge, kiểm tra business correctness và quyết định app-specific rollback.
- **Platform Operator:** xử lý shared runtime, networking, capacity, identity hoặc controller.
- **Communications Lead:** cập nhật stakeholder nếu incident cần.
- **Scribe:** ghi timeline, actions, decisions và evidence.

Với sự cố nhỏ, một người có thể giữ nhiều vai trò. Với incident lớn, tách vai trò để không một người vừa điều phối vừa phải thực hiện mọi thao tác.

### Incident workflow

~~~mermaid
flowchart TD
    A[Alert / user report] --> B[Declare severity and impact]
    B --> C[Assign IC and technical lead]
    C --> D[Establish timeline and affected services]
    D --> E[Separate app, platform, dependency, security fault domains]
    E --> F[Choose mitigation with owner and rollback condition]
    F --> G[Restore service and verify business outcome]
    G --> H[Monitor recovery and communicate]
    H --> I[Post-incident review and corrective actions]
~~~

### Không đợi biết root cause mới hành động

Có thể rollback release hoặc chuyển traffic để giảm impact trong khi điều tra tiếp, nếu action an toàn và có owner. Với dữ liệu có trạng thái, rollback cần kiểm tra schema/side effects. Incident Commander giữ quyền điều phối; quyền thực thi production vẫn theo break-glass/approval model của tổ chức.

## 15. Phân loại fault domain theo bằng chứng

| Fault domain | Dấu hiệu | Bên điều tra chính |
| --- | --- | --- |
| Application | Lỗi chỉ một service/revision, exception hoặc config mới | Service Owner |
| Workload runtime | Pod OOM, probe fail, resource requests/limits, rollout stuck | App + Platform runtime |
| Tenant policy | Quota, RBAC, namespace binding | Platform tenant operations |
| Shared cluster | DNS/CNI/scheduler/node/CSI lỗi nhiều workload | Platform Operations |
| Edge/network | Gateway, load balancer, TLS, route | Platform edge/network |
| Identity/security | Token, workload identity, certificate, admission deny | Security/Identity + Platform |
| Dependency/data | DB, broker, storage, third-party service | Dependency owner + consumer |
| Observability | Collector, metrics backend, log/trace pipeline | Observability platform |
| Provider/region | Regional outage, service quota, managed control plane | Cloud/provider liaison + Platform |

Một sự cố có thể có nhiều fault domains. Ví dụ CNI upgrade làm kết nối database chập chờn, worker retry tăng và database bị quá tải. Root cause có thể là network rollout; secondary impact là retry storm trong app; recovery cần cả hai owner.

### Bằng chứng tối thiểu

- Timestamp, environment, region/cluster và affected service refs.
- Release/deployment revision và platform capability versions.
- Request/trace correlation IDs đã được redacted phù hợp.
- Pod/node/controller/provider events.
- DNS/network/TLS/auth checks từ đúng vantage point.
- Application SLI và dependency metrics.
- Thay đổi gần nhất và operation IDs.

Không quy kết fault domain chỉ vì một team “sở hữu” thành phần; phải có evidence.

## 16. Security ownership: control design và secure usage

Security là trách nhiệm chung nhưng **không phải mọi người đều có cùng quyền**.

| Control | Security/Platform | Application Team |
| --- | --- | --- |
| Org security baseline | Định nghĩa và enforce | Tuân thủ |
| Image provenance/signature | Trust policy, registry controls | Build artifact đúng pipeline |
| Runtime security context | Admission/profile defaults | Image/app tương thích |
| Workload identity | Federation, role boundaries, audit | Khai nhu cầu, không tự cấp quyền |
| Secrets | Secret manager, encryption, rotation | Dùng reference, không log value |
| Network segmentation | CNI/gateway/egress policy | Khai dependency/consumer |
| Application authz | Tư vấn standards/identity integration | Implement authorization nghiệp vụ |
| Vulnerability remediation | Scanner/policy, exception governance | Nâng dependency/code theo SLA |
| Audit | Central audit pipeline/retention | Ghi application actions có ý nghĩa |

### Shared responsibility không có nghĩa “Security chịu mọi bảo mật”

Platform có thể cung cấp non-root defaults và admission policy, nhưng app vẫn có SQL injection, broken access control hoặc log lộ dữ liệu. Application team phải threat model theo chức năng và sửa lỗ hổng trong code. Security team thiết kế policy và hỗ trợ risk assessment; không thể review từng dòng code thay owner.

### Exception phải có thời hạn

Một service cần quyền đặc biệt phải có scope, reason, approver, compensating controls, expiry và review. Không để một annotation hoặc label trong app repo trở thành cách tắt security policy vĩnh viễn.

## 17. Capacity và cost ownership

Platform Team thường chịu trách nhiệm **capacity của shared infrastructure** và cơ chế quota; Application Team chịu trách nhiệm **sử dụng tài nguyên hợp lý và cost của workload/dependencies** trong phạm vi tổ chức quy định.

### Phân chia trách nhiệm

- Platform: cluster/node pools, provider quotas, capacity forecast, reservations, fair sharing và cluster overhead.
- Service Owner: resource requests/limits, replicas, concurrency, retention, query/connection behavior và workload optimization.
- FinOps/Finance: cost allocation, budgets, chargeback/showback và unit economics.
- Data/Dependency Owner: database/broker/storage tier, connection/rate limits và cost của shared dependency.

### Đừng đồng nhất quota với budget

Kubernetes ResourceQuota giới hạn resource requests/counts theo API semantics; nó không phải hóa đơn cloud và không tự reserve node capacity. Budget alert cũng không nhất thiết chặn runtime scale. Một IDP có thể kết hợp quotas, policy, budget notifications và approval nhưng cần mô tả từng cơ chế riêng.

### Một số đơn vị đo hữu ích

- Cost per successful API request hoặc per business transaction.
- Cost per processed message.
- Cost per completed scheduled period.
- Idle capacity/underutilized request ratio.
- Shared platform overhead per tenant.
- Egress/storage/observability cost theo service/team.

Không gán toàn bộ shared cluster cost cho một team chỉ vì pod của họ tạo nhiều log. Cần allocation model minh bạch và có khả năng giải thích.

## 18. Observability ownership: app phát tín hiệu, platform vận hành đường thu thập

Application Team chịu trách nhiệm **instrumentation và ý nghĩa tín hiệu**; Platform Team chịu trách nhiệm **telemetry pipeline và shared backends** theo contract.

### App team cần làm

- Emit structured logs, metrics và traces với service identity.
- Propagate trace context qua HTTP/message boundaries.
- Xây SLI/SLO và business metrics.
- Redact secrets/PII/customer payload theo policy.
- Đặt alert có action/runbook và owner.
- Giữ cardinality/retention phù hợp.

### Platform team cần làm

- Cung cấp SDK guidance, collector/agent và export paths.
- Quản lý ingestion capacity, availability, retention và access control.
- Theo dõi dropped telemetry, queue backlog, exporter errors.
- Quản lý schema/semantic conventions được tổ chức áp dụng.
- Cung cấp dashboard nền tảng và service onboarding guidance.
- Thông báo breaking changes và compatibility của collector.

### Nếu telemetry biến mất?

Nếu một app không emit trace vì instrumentation bị xóa, Service Owner điều tra. Nếu nhiều namespace cùng mất metrics sau collector upgrade, Platform Observability điều tra. Nếu backend provider outage, Platform/provider liaison xử lý; app vẫn cần fallback logging/alert phù hợp.

**Không có telemetry không đồng nghĩa workload khỏe.** Health aggregator cần freshness/unknown state, còn platform phải monitor chính pipeline quan sát của mình.

## 19. Data ownership, backup và restore

Một điểm dễ bỏ sót là phân định trách nhiệm dữ liệu. Platform có thể cung cấp CSI/storage classes, encryption integration, backup controller hoặc managed database bindings; nhưng **business owner quyết định dữ liệu nào phải bảo vệ và tính đúng đắn sau restore**.

| Nhiệm vụ | Data/Application Owner | Platform/Provider |
| --- | --- | --- |
| Data classification | A/R | C |
| RPO/RTO nghiệp vụ | A/R | C |
| Chọn retention/backup tier | A/C | R cung cấp capability |
| Cấu hình backup policy | R/C | A/R theo service |
| Storage encryption/driver | C | A/R |
| Restore orchestration | R kiểm chứng dữ liệu | R thực hiện hạ tầng/provider operation |
| Business reconciliation sau restore | A/R | C |
| Legal retention/deletion | A/R theo policy | R cung cấp enforcement/evidence |

Một database backup thành công không chứng minh ứng dụng khôi phục được. Cần **restore tests**, kiểm tra consistency, replay/reconciliation và business sign-off. Với managed database, provider có thể đảm bảo snapshot/replication theo SLA, nhưng customer vẫn phải cấu hình retention, quyền, region và kiểm tra khả năng restore phù hợp.

## 20. Disaster recovery: platform và ứng dụng cùng chịu trách nhiệm

DR không chỉ là “cluster có backup”. Cần phân biệt:

- **Platform recovery:** dựng lại cluster/control plane integrations, identity, DNS, network, secrets, observability và runtime profiles.
- **Application recovery:** deploy artifact/config, khôi phục data, replay events, kiểm tra dependencies và business state.
- **Regional/provider recovery:** điều phối quota, routing, certificates, data residency và failover.
- **Organizational recovery:** quyết định ưu tiên service, communication, access và business acceptance.

### RPO/RTO cần được thống nhất

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận theo thời gian/định nghĩa nghiệp vụ.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ/khả năng nghiệp vụ.
- **Service recovery:** API có thể nhận request lại.
- **Business recovery:** giao dịch, event backlog và dữ liệu đã nhất quán trở lại.

Một API có thể trả 200 sau khi chuyển region nhưng event backlog chưa được xử lý, nên business recovery chưa hoàn tất.

### DR test phải có owner

| Test | Platform | Service/Data Owner |
| --- | --- | --- |
| Recreate cluster/runtime | Lead | Validate workload compatibility |
| Restore DNS/gateway/identity | Lead | Verify endpoint/auth |
| Restore DB/object store | Support/provider orchestration | Validate data/business state |
| Replay queue/events | Broker capability | Validate idempotency/order |
| Rebuild observability | Lead | Verify SLI dashboards/alerts |
| End-to-end business test | Support | Accountable sign-off |

DR exercise phải được lên lịch, có scope và dữ liệu phù hợp. Không dùng production destructive restore mà không có plan, approval và recovery path.

## 21. Change management và release coordination

Application release và platform release cần có **cadence và gate riêng**, nhưng chia sẻ compatibility information.

### Application change

- Source review, build, artifact evidence.
- Unit/integration/contract tests.
- Config/schema/data migration.
- Staging/production promotion.
- Canary/health gates.
- App rollback/roll-forward.

### Platform change

- Capability/consumer inventory.
- Provider/Kubernetes/CNI/DNS/gateway compatibility.
- Security/capacity/operational risk review.
- Lab/sandbox and representative workload tests.
- Canary by cluster/zone/tenant.
- Maintenance/communication window.
- Platform rollback/roll-forward and post-change verification.

### Thay đổi có thể phối hợp

Một Kubernetes version upgrade có thể deprecate API mà chart của ứng dụng đang dùng. Platform cần publish compatibility matrix và thời gian chuyển; app owners phải cập nhật manifest trong window. Một app release có thể cần Gateway API feature mới; platform cần xác nhận controller hỗ trợ trước khi app promote.

**Không dùng một change calendar chung để buộc mọi app release phải chờ platform maintenance nếu không có dependency.** Nhưng các thay đổi có coupling cần được liên kết trong change record.

## 22. Versioning và deprecation của platform capabilities

Platform capability phải có version, owner và support window. Service Owner cần biết:

- Capability hiện tại và phiên bản đang sử dụng.
- Phiên bản mới, thay đổi behavior và breaking fields.
- Supported runtime/provider/environment matrix.
- Ngày deprecation/end-of-support.
- Migration guide và test fixtures.
- Exception process nếu service chưa thể nâng.
- Ai hỗ trợ khi upgrade thất bại.

### Ví dụ deprecation plan

| Mốc | Platform action | Application Team action |
| --- | --- | --- |
| Announcement | Publish replacement/version, impact inventory | Đọc và phân loại workloads |
| Early support | Duy trì version cũ và mới song song | Thử migration trên dev |
| Migration window | Cung cấp tool/tests/docs | Nâng staging và production theo cohort |
| Deadline | Cảnh báo consumers còn lại | Xin exception có thời hạn nếu cần |
| End of support | Ngừng nhận deployment mới/retire theo plan | Hoàn tất migration |
| Retirement | Thu hồi resource/credentials có kiểm chứng | Xác nhận không còn consumer |

Không thay behavior âm thầm dưới cùng version. Nếu có lỗ hổng nghiêm trọng, có thể cần emergency change; khi đó phải có incident/security authority, audit và thông báo phù hợp.

## 23. Exception và escalation: khi nhu cầu vượt golden path

Một ứng dụng có thể cần GPU, host integration, egress đặc biệt, kernel feature hoặc storage class chưa có trong catalog. Platform không nên mặc định từ chối mọi nhu cầu đặc thù; cần **quy trình đánh giá có trách nhiệm**.

### Exception request nên có

- Service ref, owner và environment.
- Nhu cầu kỹ thuật/business, workload profile và dependency.
- Requested capability/permission/resource và phạm vi.
- Data classification, threat/risk assessment.
- Capacity/cost impact.
- Test evidence, runbook và support owner.
- Compensating controls.
- Approver, policy version, expiry và review date.
- Kế hoạch quay lại golden path hoặc product hóa capability.

### Quyết định có thể là

1. Chấp nhận ngoại lệ có giới hạn/thời hạn.
2. Chọn profile khác đã hỗ trợ.
3. Xây capability mới sau prototype và product review.
4. Yêu cầu thay đổi kiến trúc ứng dụng.
5. Từ chối với lý do policy/risk rõ ràng.

**Ngoại lệ lặp lại nhiều lần có thể là dấu hiệu golden path thiếu capability.** Platform Product Owner nên theo dõi demand và quyết định có nên product hóa thay vì duy trì hàng loạt thủ tục thủ công.

## 24. Support model: L0 đến L3 theo khả năng giải quyết

Một mô hình support nhiều tầng có thể giảm việc platform team nhận mọi câu hỏi.

| Tầng | Ai/đối tượng | Ví dụ | Kết quả |
| --- | --- | --- | --- |
| L0 | Docs, portal, automated diagnostics | How-to, error reason codes, capability catalog | Developer tự giải quyết |
| L1 | Team support/service owner hoặc developer enablement | Template usage, app config, basic deployment | Sửa trong phạm vi app |
| L2 | Platform domain team | Runtime profile, quota, DNS, gateway, telemetry | Khắc phục capability |
| L3 | Specialist/provider/security | CNI bug, cloud regional issue, identity trust, managed service | Fix chuyên sâu/escalation |

Một số tổ chức có SRE trực tiếp tham gia L1/L2 hoặc không phân tầng như vậy. Mô hình chỉ hữu ích khi **ticket có routing, response target, escalation và knowledge base thật**, không phải chỉ đặt tên cấp.

### Error message là một phần của support model

Thay vì `Deployment failed`, hãy trả:
- `TEAM_QUOTA_INSUFFICIENT`: quota còn lại và cách xin thêm.
- `IMAGE_SIGNATURE_REJECTED`: policy nào không đạt, link evidence.
- `GATEWAY_ROUTE_NOT_ACCEPTED`: route condition và owner của listener.
- `WORKLOAD_IDENTITY_DENIED`: binding/audience cần kiểm tra.
- `PLATFORM_CAPABILITY_UNAVAILABLE`: provider/region không hỗ trợ.
- `APPLICATION_READINESS_FAILED`: app endpoint/logs và remediation gợi ý.

Không tiết lộ secrets, internal admin details hoặc policy information vượt quyền của requester.

## 25. Platform SLO và application SLO

Platform và application có thể có SLO khác nhau nhưng phụ thuộc nhau.

| SLO | Owner | Ví dụ SLI |
| --- | --- | --- |
| Self-service API availability | Platform product | Tỷ lệ validate/plan/apply API thành công |
| Provisioning latency | Platform operations | Thời gian tới resource verified/ready |
| Runtime control plane health | Platform | Controller reconcile success, queue age |
| DNS resolution | Platform network | Success/latency từ resolver vantage |
| Gateway availability | Platform edge | Listener/route availability, 5xx |
| Application availability | Service Owner | Request success/latency |
| Worker completion | Service Owner | Oldest age, processing success, DLQ |
| Business correctness | Business/Service Owner | Transaction correctness, reconciliation outcomes |
| Telemetry ingestion | Observability platform | Dropped data, ingestion delay |
| Restore capability | Platform + Data Owner | Restore test success, RPO/RTO evidence |

### Không cộng SLO một cách máy móc

Nếu gateway có 99.9% availability và app có 99.9%, end-to-end availability không tự động là 99.9%; phụ thuộc topology, redundancy, failure correlation và semantics. Một service phụ thuộc nhiều thành phần có thể có reliability thấp hơn từng component. Cần đo end-to-end từ consumer và dùng dependency SLO để điều tra.

### Error budget và hành động

Service Owner có thể giảm release risk khi error budget cạn; Platform có thể điều chỉnh maintenance/canary khi platform error budget thấp. Các chính sách này cần được tổ chức thống nhất để tránh platform maintenance phá SLO app hoặc app deploy gây rủi ro toàn cluster.

## 26. Handover: từ tạo workload tới vận hành production

Một project template không nên chỉ tạo repo và dừng. Khi workload bước vào production, cần handover có đủ thông tin.

### Handover checklist

- Service identity, owner và escalation route.
- Artifact provenance và deployment pipeline.
- Runtime profile, resource/scaling limits và environment.
- Dependency bindings, data classification và access.
- Health/readiness/shutdown contract.
- SLI/SLO, alert thresholds và dashboard.
- Runbook, rollback và data recovery plan.
- Security review, vulnerability status và exception expiry.
- Backup/restore ownership và evidence.
- Maintenance/deprecation notifications.
- Cost allocation và usage review.

### Handover không phải một lần ký rồi bỏ

Ownership phải cập nhật khi team đổi, service chuyển repository, dependency đổi owner hoặc criticality thay đổi. Catalog cần xác minh owner refs và cảnh báo orphan service. Một service không có owner/on-call là rủi ro vận hành dù pod đang healthy.

## 27. Developer self-service không loại bỏ support, nó thay đổi loại support

Khi IDP tốt, số ticket kiểu “tạo namespace”, “cấp hostname”, “xin deploy quyền” giảm. Nhưng support chuyển sang những câu hỏi có giá trị hơn: chọn profile nào, vì sao policy deny, tại sao rollout chưa ready, làm sao tối ưu cost và xử lý dependency failure.

### UX cần cung cấp

- Preview/diff và giải thích giá trị default/override.
- Operation status và resource IDs.
- Logs/events/metrics liên kết với service identity.
- Error reason code và remediation.
- Owner, support route và escalation.
- Capability/version matrix.
- Cost/quota visibility.
- Runbook và known limitations.

**Tự phục vụ không phải “developer tự chịu mọi lỗi”.** Platform vẫn phải vận hành API, controller, docs, policy và support capability được công bố. Developer vẫn phải chịu trách nhiệm code, business behavior và cách sử dụng capability.

## 28. Managed provider: xác định ranh giới theo hợp đồng thực

Khi sử dụng managed Kubernetes, database, queue hoặc serverless runtime, trách nhiệm chia sẻ tùy dịch vụ và cấu hình.

### Ví dụ managed Kubernetes

Provider có thể quản control plane availability/patching theo SLA, trong khi customer vẫn quản:
- Node pools/worker images tùy offering.
- CNI, policies và network integration theo mode.
- Workload RBAC, namespaces, admission và runtime security.
- Cluster add-ons và compatibility.
- Application artifacts, secrets, data và SLO.
- Quotas, region, identity, backups và restore configuration.

### Ví dụ managed database

Provider có thể vận hành host/replication engine; customer vẫn phải:
- Chọn tier, region, network exposure và authentication.
- Cấu hình backup/retention/point-in-time recovery.
- Quản schema, query, index, connection pooling và data lifecycle.
- Test restore và xác minh business consistency.
- Theo dõi quota, latency và cost.

### Ví dụ serverless/function

Provider quản host scaling infrastructure, nhưng application team vẫn quản code, event semantics, retry/idempotency, concurrency limits, secrets, data access và business SLO. Platform có thể cung cấp template, policy, identity và telemetry integration.

**Không dùng một mô hình shared responsibility chung cho mọi dịch vụ.** Ghi rõ control nào provider quản, control nào customer quản và evidence/SLA nằm ở tài liệu/hợp đồng nào.

## 29. Đo hiệu quả operating model

Một mô hình ownership hiệu quả cần đo cả reliability lẫn developer experience.

| Chỉ số | Ý nghĩa | Tín hiệu cải thiện |
| --- | --- | --- |
| Time to first production-ready service | Thời gian từ template tới handover | Golden path giảm toil |
| Self-service completion rate | Tỷ lệ operation hoàn tất không cần admin thủ công | API/profile đủ năng lực |
| Misrouted support tickets | Ticket chuyển sai team | Ownership/docs rõ hơn |
| Mean time to identify fault domain | Thời gian xác định app/platform/dependency | Observability và incident model tốt |
| Mean time to restore | Thời gian phục hồi theo severity | Runbooks/escalation hiệu quả |
| Platform incident blast radius | Số tenant/workload bị ảnh hưởng | Isolation/canary tốt hơn |
| App incidents caused by unsupported config | Lỗi do vượt contract | Validation/capability UX cải thiện |
| Change failure rate | Thay đổi gây rollback/incident | Test/rollout/compatibility tốt hơn |
| Platform upgrade lead time | Từ phát hành capability tới migration | Deprecation process hiệu quả |
| Exception age | Thời gian ngoại lệ còn tồn tại | Golden paths đáp ứng nhu cầu |
| Toil hours per team | Công việc lặp lại không tạo giá trị | Automation tốt hơn |
| Ownership coverage | Workload có owner/on-call/runbook | Giảm orphan service |
| SLO attainment | Platform và service đạt mục tiêu | Reliability có trách nhiệm |
| Developer satisfaction | Mức dễ hiểu/tự phục vụ/support | DX tốt hơn |

Không tối ưu một metric đơn lẻ. Ví dụ giảm ticket bằng cách đóng support channel có thể làm developer experience tệ hơn; giảm provisioning time bằng cách bỏ policy checks có thể tăng incident. Kết hợp số liệu với feedback và post-incident reviews.

## 30. Anti-pattern trong phân định trách nhiệm

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Platform “sở hữu tất cả” | Team platform thành bottleneck và chịu lỗi app | App ownership/SLO rõ |
| Developer “tự chịu tất cả” | Shared capability không có operator/support | Platform service contract |
| Một token cluster-admin cho mọi pipeline | Blast radius và privilege escalation | Scoped identities/controller |
| Ticket chuyển qua lại | MTTR tăng, thiếu incident lead | Fault-domain evidence + IC |
| Không có owner cho dependency | Incident không có người quyết định | Catalog ownership/contract |
| Mọi cảnh báo đều page platform | Alert fatigue | SLO-based routing |
| Mọi ngoại lệ đều vĩnh viễn | Policy drift | Expiry/review/compensating control |
| Shared component nâng không inventory consumers | Regression diện rộng | Dependency graph/canary |
| Dùng “managed” để bỏ qua backup test | Không phục hồi được business data | Shared responsibility/restore drills |
| Catalog owner stale | Alert không đến đúng người | Owner validation/orphan detection |
| Runbook chỉ có link chung | Người trực không biết action | Service-specific runbook |
| Không tách platform/app release | Rollback sai phạm vi | Independent lifecycle |
| Đổ lỗi trước khi có evidence | Phục hồi chậm, văn hóa kém | Timeline, signals, blameless review |

## 31. Tình huống tổng hợp: incident của Checkout qua nhiều lớp

**Bối cảnh:** `orders-api` vừa rollout release mới. Sau đó tỷ lệ request 5xx tăng, worker lag tăng và một số consumer không phân giải được `inventory-api`. Cluster đang dùng một shared DNS/gateway stack.

### Bước 1 — Khai báo incident và điều phối

Checkout on-call xác nhận user impact; Incident Commander được chỉ định. Team không vội rollback tất cả platform components. Timeline ghi release ID, deployment revision, affected routes và thời điểm bắt đầu lỗi.

### Bước 2 — Chia giả thuyết theo fault domain

- App: thay đổi timeout, DNS client, retry hoặc connection pooling?
- Runtime: pod readiness, resource pressure, rollout?
- Platform network/DNS: resolver, policy, gateway?
- Dependency: inventory API hoặc database có lỗi?
- Identity: token/audience/authorization thay đổi?

### Bước 3 — Thu evidence

Trace cho thấy một phần request timeout khi gọi inventory; pod events cho thấy không có OOM; DNS query từ một namespace thất bại nhưng từ namespace khác thành công. Điều này gợi ý vấn đề resolver/zone scope hoặc egress, chưa đủ kết luận app hay platform.

### Bước 4 — Phối hợp phục hồi

Platform DNS/network kiểm tra recent shared change và route. Checkout xác minh app config/resolver settings, timeout và retry storm. Inventory Owner xác nhận service health. IC điều phối mitigation, tránh tăng worker concurrency khi database đã saturation.

### Bước 5 — Khôi phục và xác minh

Sau khi sửa DNS policy/forwarding trong scope phù hợp, synthetic tests từ consumer namespaces pass; API error rate giảm; worker oldest message age trở lại mục tiêu; business checks xác nhận orders được ghi đúng. Catalog cập nhật observed capability version và release state.

### Bước 6 — Post-incident review

Corrective actions:
- Platform thêm cross-namespace DNS tests và canary trước khi rollout.
- Checkout bổ sung bounded retries, dependency timeout và health diagnostics.
- Inventory owner cập nhật dependency contract/consumer tests.
- Catalog thêm ownership và dependency links chính xác.
- On-call routing được cập nhật để DNS/network alert đến đúng nhóm.

**Kết quả không phải tìm một team để đổ lỗi.** Mục tiêu là giảm khả năng tái diễn bằng cách sửa contract, test và vận hành ở đúng lớp.

## 32. Checklist nghiệm thu operating model

### Ownership và contract

- [ ] Mỗi application/service có owner, business criticality, SLO, on-call và runbook.
- [ ] Mỗi platform capability có owner, version, support route, SLO và compatibility matrix.
- [ ] Phân biệt decision, execution và operational ownership.
- [ ] RACI cho các hoạt động chính có accountable owner rõ.
- [ ] Runtime service contract quy định input/output, limits, support và deprecation.
- [ ] Tenant, shared platform, application và data ownership được phân biệt.

### Runtime và security

- [ ] App deploy identities có scope hẹp; không dùng cluster-admin mặc định.
- [ ] Platform quản CNI/DNS/gateway/admission/node/telemetry shared components.
- [ ] App team quản code, artifact, business config, health và dependency behavior.
- [ ] Security controls có enforcement và exception expiry.
- [ ] Managed provider responsibilities được ghi theo service contract thật.
- [ ] Backup/restore, RPO/RTO và business validation có owner.

### Incident và change

- [ ] Có on-call routing, severity, IC/technical lead và escalation path.
- [ ] Incident diagnostics phân biệt app/runtime/platform/dependency/security.
- [ ] Shared platform changes có consumer inventory, canary và recovery plan.
- [ ] App releases có health gates, rollback/roll-forward và data compatibility.
- [ ] Platform capability deprecation có notice, support window và migration.
- [ ] Có DR/restore exercises và post-incident corrective actions.

### Developer experience và metrics

- [ ] Portal/catalog hiện owner, capability, status, runbook và observed version.
- [ ] Self-service errors có reason code/remediation và support route.
- [ ] Theo dõi ticket misrouting, MTTR, toil, exceptions và DX feedback.
- [ ] Platform/app SLO được đo riêng và end-to-end khi cần.
- [ ] Orphan services/expired exceptions được phát hiện.
- [ ] Có product feedback loop để biến nhu cầu lặp lại thành golden path.

### Câu hỏi tự luyện

1. Platform team có chịu trách nhiệm cho business correctness của `orders-api` chỉ vì ứng dụng chạy trên cluster của họ không?
2. Ai chịu trách nhiệm khi readiness endpoint của app sai nhưng gateway và cluster vẫn healthy?
3. Managed Kubernetes provider quản control plane; những trách nhiệm nào customer vẫn phải thực hiện?
4. Khi nhiều service cùng mất DNS sau một platform change, ai nên điều phối incident và bằng chứng nào cần thu thập?
5. Vì sao RACI cần phân biệt người thực hiện với người accountable?
6. Một exception production có thể được coi là hợp lệ vô thời hạn không? Cần metadata nào?
7. Ai chịu trách nhiệm kiểm tra business data sau khi database restore thành công?
8. Vì sao một platform capability cần support window và migration path?
9. Khi telemetry collector lỗi, application team và platform team cần kiểm tra phần nào?
10. Làm thế nào để phân biệt quota exhaustion với provider capacity shortage?

**Kết luận:** phân định vận hành nền tảng thực thi với trách nhiệm của nhóm phát triển là điều kiện để IDP mở rộng mà không biến platform team thành điểm nghẽn hoặc để developer tự xoay xở với shared infrastructure. Platform chịu trách nhiệm về capability, policy, capacity và vận hành các thành phần dùng chung; Service Owner chịu trách nhiệm về code, cấu hình ứng dụng, dữ liệu, health và kết quả nghiệp vụ; Security, SRE, data owners và provider tham gia theo control và hợp đồng cụ thể. Khi ownership, service contract, on-call, incident response, versioning và observability được gắn vào service catalog cùng self-service workflows, mọi đội biết mình cần quyết định gì, thực thi ở đâu và phối hợp ra sao để giữ dịch vụ an toàn, đáng tin cậy.
