# Tách cấu hình ứng dụng khỏi cấu hình vận hành cụm dùng chung

## 1. Bài toán: một ứng dụng thay đổi, vì sao cả cụm có thể bị ảnh hưởng?

Trong một **Internal Developer Platform (IDP)**, đội nền tảng xây dựng các lộ trình chuẩn để developer tự tạo dịch vụ, cấp tài nguyên và triển khai với những chính sách bảo vệ nhất quán. Khi hệ thống còn ít workload, việc để chart của mỗi ứng dụng chứa cả cấu hình Deployment, DNS, ingress controller, chính sách mạng, logging agent và node pool có thể trông tiện lợi. Nhưng cách này nhanh chóng tạo ra **ranh giới sở hữu mơ hồ**.

Giả sử đội Checkout quản lý `orders-api`, một HTTP API chạy trong cụm Kubernetes dùng chung. Một developer muốn tăng memory limit và sửa `/readyz`. Tuy nhiên, Helm chart của ứng dụng đang chứa cả `ClusterRole` dùng chung, cấu hình gateway, collector logging và các rule mặc định của cluster. Chỉ một lần chạy pipeline triển khai ứng dụng có thể ghi đè các rule mà những đội khác phụ thuộc.

Có ba hậu quả đáng chú ý:

1. **Blast radius lớn hơn nhu cầu:** thay một cấu hình workload có thể tác động cả môi trường.
2. **Quyền thực thi quá rộng:** pipeline ứng dụng phải có cluster-admin hoặc quyền tương đương để cài những tài nguyên dùng chung.
3. **Khó quản trị và phục hồi:** không biết team nào có thẩm quyền chỉnh field, revision nào là nguồn sự thật và rollback nào sẽ ảnh hưởng tới các service khác.

**Nguyên tắc trọng tâm:** tách cấu hình theo **phạm vi tác động, quyền sở hữu và vòng đời thay đổi**, không chỉ theo đuôi file YAML. Ứng dụng được sở hữu các quyết định nghiệp vụ và các thông số runtime nằm trong hợp đồng hỗ trợ; platform sở hữu cơ chế vận hành hạ tầng dùng chung, policy bắt buộc và khả năng thực thi các hợp đồng đó.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt application configuration, workload/runtime configuration, tenant configuration và cluster/platform configuration.
- Xây ma trận owner, quyền cập nhật, nguồn sự thật, kiểm tra và rollback cho từng loại cấu hình.
- Thiết kế project template, self-service API và GitOps repositories để developer tự phục vụ nhưng không cần cluster-admin.
- Hiểu các ranh giới Kubernetes namespace-scoped/cluster-scoped, RBAC, admission, NetworkPolicy, quota, secrets và các tài nguyên dùng chung.
- Tách chu kỳ phát hành ứng dụng khỏi nâng cấp CNI, DNS, gateway, autoscaler và observability stack.
- Phát hiện drift, xử lý thay đổi đồng thời và kiểm chứng observed state mà không xóa customization hợp lệ.
- Đo tác động đến độ tin cậy, an toàn và trải nghiệm developer.

## 2. Bốn lớp cấu hình nên được mô hình hóa riêng

Một IDP trưởng thành thường phải xử lý **bốn lớp** thay vì chỉ “app YAML” và “cluster YAML”:

| Lớp | Ví dụ | Owner quyết định | Phạm vi tác động |
| --- | --- | --- | --- |
| **Ứng dụng/nghiệp vụ** | Feature flags, timeout client, API route, business rules, log level của app | Service Owner | Hành vi service/consumer |
| **Workload runtime** | Image digest, CPU/memory requests, min/max replicas, health, shutdown, secret references | Service Owner trong profile do platform hỗ trợ | Workload và dependency đã khai báo |
| **Tenant/environment** | Namespace/project, ResourceQuota, RBAC mapping, network egress bindings, deployment allowance | Platform + team owner theo hợp đồng | Một team/môi trường hoặc tập workloads |
| **Shared platform/cluster operations** | CNI, CoreDNS, Gateway controller, admission, node pools, certificate issuer chung, telemetry collector | Platform/Security/SRE có thẩm quyền | Nhiều team, nhiều namespaces, có thể cả cluster |

Đây là **phân loại về trách nhiệm**, không phải khẳng định rằng mọi resource namespace-scoped đều thuộc application team. Một `ConfigMap` trong namespace có thể chứa cấu hình platform-managed; ngược lại một yêu cầu tạo endpoint riêng của service có thể được platform reconcile thành một route với controller chung.

### Những đối tượng thường gây nhầm

- `Service`, `Deployment` hay `HTTPRoute` có thể là tài nguyên của **workload**, dù nền tảng tạo theo template.
- `NetworkPolicy` vừa có thể chứa rule isolation chung do platform sở hữu vừa có rule egress cụ thể của ứng dụng được platform phê duyệt.
- `ResourceQuota` thường thuộc **tenant policy**, không nên để pipeline ứng dụng tự sửa chỉ vì object nằm trong namespace của nó.
- `ClusterRole`, `CustomResourceDefinition`, node configuration và cluster-scoped webhook là **khả năng nền tảng**, không nên được một project chart bất kỳ cập nhật.
- Một `ConfigMap` có thể chứa dữ liệu không nhạy cảm nhưng vẫn tác động ứng dụng ngay; tên loại resource không quyết định quyền thay đổi.

**Mục tiêu là một bản đồ ownership chi tiết theo tài nguyên, field hoặc capability**, không áp quy tắc sơ sài “cái gì trong namespace thì developer được sửa hết”.

## 3. Ba ranh giới: quyết định, thực thi và trách nhiệm sự cố

Tách cấu hình thành công phải phân biệt:

1. **Decision ownership:** ai được quyết định giá trị? Ví dụ developer chọn memory trong dải; Security quyết định privileged workload có được chạy không.
2. **Execution ownership:** ai có credential/automation để thực thi? Developer có thể yêu cầu một private route nhưng gateway controller mới là thành phần lập trình dataplane.
3. **Operational ownership:** ai chịu trách nhiệm bảo trì và khắc phục khi lỗi? App team quản logic readiness; platform team quản DNS/gateway/controller chung.

Một người có quyền đưa ra **yêu cầu** không cần và không nên sở hữu token để sửa trực tiếp toàn bộ hạ tầng.

### Ma trận trách nhiệm tham khảo

| Bề mặt | Application Team | Platform Team | Security/Policy | Đường thay đổi |
| --- | --- | --- | --- | --- |
| Application feature flags | Chọn/kiểm thử | Cấp config delivery khi cần | Đặt giới hạn nhạy cảm | App repo/config service |
| Image và rollout intent | Build, chọn revision, phê duyệt deploy | Cung cấp CD/GitOps controller | Image/provenance policy | App pipeline + workload contract |
| CPU/memory, scaling trong dải | Đề xuất/chỉnh | Cấp profile và quota | Constraint về an toàn | Self-service/PR đã validate |
| Namespace/resource quota | Gửi yêu cầu capacity | Quản tenant boundary | Điều kiện môi trường | Platform tenant API/policy |
| DNS/ingress của dịch vụ | Khai báo hostname, path, consumer | Quản gateway/issuer và route reconciliation | Duyệt public exposure | Endpoint intent |
| CNI/CoreDNS/gateway controllers | Tiêu thụ capability | Cài/upgrade/operate | Review rủi ro bảo mật | Platform infrastructure repo |
| Cluster RBAC/admission | Không tự sửa | Cung cấp enforcement | Sở hữu policy yêu cầu | Platform/security change process |
| Logs/traces app | Instrument, quản SLI nghiệp vụ | Collector/backend và default agents | Retention/redaction policy | App + platform contracts |
| Incident | Điều tra code/service behavior | Điều tra shared cluster dependencies | Hỗ trợ sự cố policy | Runbook và escalation |

**Bảng chỉ là gợi ý phân chia; người chịu trách nhiệm thực tế phải được tổ chức công bố.** Nhiều vai trò có thể do cùng nhóm đảm nhận nhưng phải giữ ranh giới quyền trong automation.

## 4. Kiến trúc tổng quan: hai vòng đời độc lập qua một hợp đồng chung

~~~mermaid
flowchart TD
    D[Developer / Application Team] --> A[Application source + WorkloadIntent]
    A --> C[Application CI: test, build, artifact]
    C --> G[App deployment desired state]
    P[Platform Team] --> I[Platform infra/config source]
    I --> O[Platform GitOps / Infrastructure controllers]
    O --> S[Shared runtime: DNS, CNI, gateway, nodes, admission]
    G --> V[Validation + auth + workload policy]
    S --> V
    V --> W[Namespace workload resources]
    W --> R[Observed health / logs / metrics]
    S --> R
    R --> K[Service catalog + status links]
    E[Self-service API / runtime profiles] --> V
    E --> G
~~~

Sơ đồ nhấn mạnh: **platform thiết lập khả năng**, còn **ứng dụng khai báo nhu cầu** sử dụng những khả năng đó. Hai bên gặp nhau ở contract/schema/policy và thông tin observed state; không cần dùng một quyền triển khai hoặc cùng một đường sync cho mọi thứ.

### Hai lời hứa khác nhau

- **Application delivery contract:** với image/config hợp lệ, hệ thống triển khai đúng workload, identity, route và health trong phạm vi được hỗ trợ.
- **Platform capability contract:** với các shared services như DNS, CNI, ingress và telemetry, platform vận hành phiên bản, capacity, policy, compatibility và incident response đã công bố.

Application Team có thể rollback image của `orders-api` mà không rollback CoreDNS; Platform Team có thể nâng collector có canary riêng mà không đẩy commit mới tới từng repository ứng dụng.

## 5. Tách theo blast radius, không chỉ theo thư mục hoặc namespace

Một namespace là phạm vi quản trị hữu ích nhưng **không tự trở thành security boundary tuyệt đối**. Một Pod có host-level privilege, một RoleBinding rộng hoặc một NetworkPolicy sai vẫn có thể tác động ra ngoài phạm vi mong muốn. Kubernetes còn có nhiều cluster-scoped resource và cơ chế mạng/node dùng chung.

### Phân loại theo mức ảnh hưởng

| Phạm vi | Ví dụ thay đổi | Cần ai kiểm tra? |
| --- | --- | --- |
| Một process | Log level hoặc feature flag chỉ một instance | App owner và app tests |
| Một workload | CPU limit, health path, Deployment image | App owner + platform validation |
| Một namespace/team | Shared quota, default network policy | Platform tenant operator + team owner |
| Một cluster | Admission webhook, CoreDNS, CNI, node plugin | Platform change process với test rộng |
| Nhiều cluster/organization | Root certificate trust, global DNS zone, org policy | Platform/Security với rollout và incident plan |

**Quy tắc quản trị:** càng lớn blast radius, càng cần độc lập về repository/change review, quyền và tiến trình rollout. Một thay đổi CNI không nên bị kích hoạt ngẫu nhiên chỉ vì developer cập nhật chart của một HTTP service.

## 6. Định nghĩa nguồn sự thật cho từng loại cấu hình

“Cấu hình trong Git” là một khởi đầu tốt nhưng chưa đủ. Cần biết **Git nào**, **đường dẫn nào**, **controller nào** và **field nào** được quyền reconcile.

### Một cấu trúc nguồn tham khảo

~~~text
# Sơ đồ logic; không phải yêu cầu tổ chức phải có đúng các repository này.
application repository (team-checkout)
  source/
  tests/
  app-config/
  workload-intent/
  docs/

application delivery repository hoặc nhánh triển khai do platform quản
  workloads/
    dev/
    staging/
    production/

platform configuration repository
  clusters/
    cluster-a/
      networking/
      dns/
      gateway-controller/
      node-pools/
      observability/
      admission-policies/
  tenants/
    team-checkout/
      quotas/
      identity-bindings/
      namespace-baselines/
  profiles/
    runtime/
    endpoint/
    scaling/
~~~

Những thư mục trên biểu diễn **phạm vi trách nhiệm**; triển khai thực có thể chia thành nhiều repository hoặc tổ chức khác. Điểm quan trọng là ứng dụng **không có quyền sửa tùy ý** phần `clusters/...` qua pipeline deploy app. Một số nhu cầu của team như tăng quota được gửi qua **self-service API** hoặc PR có owner approval đến đúng nguồn platform, không phải vì team được cấp quyền cluster-admin.

### Không dựa hoàn toàn vào quyền Git

Git branch protection giúp review source nhưng không bảo đảm runtime an toàn nếu CD service account có quá nhiều quyền. Phải kết hợp **scope của credential**, admission/policy, secret management và reconciliation ở môi trường đích.

## 7. Tách loại file khỏi loại trách nhiệm

Một số phản mẫu rất phổ biến:

- `values.yaml` của ứng dụng chứa `clusterRole.create=true` và `installCni=true`; mọi deploy ứng dụng có quyền điều chỉnh quyền cluster.
- Một monolithic GitOps Application vừa quản Deployment `orders-api` vừa quản CoreDNS và node autoscaler; sync app có thể xóa shared resources.
- Tất cả các team ghi chung một `ConfigMap` dùng cho gateway toàn cụm vì “cấu hình nằm trong YAML”.
- Developer chỉ định `serviceAccountName: cluster-admin` từ một form tự phục vụ.
- Platform thay shared logging agent bằng cách tự commit vào từng app repo, làm các đội phải chờ PR và khó xác định version đang chạy.

**Tên file không tạo ranh giới bảo mật.** Một Helm chart có thể tạo cluster-scoped resources; một resource namespace-scoped có thể chứa policy quan trọng. Ranh giới phải được kiểm tra bằng **rendered manifests, permissions và field ownership**.

### Bản câu hỏi khi gặp một tài nguyên mới

1. Có bao nhiêu workload/team phụ thuộc vào resource này?
2. Ai có quyền định nghĩa lifecycle của nó?
3. Nếu delete/rollback resource, service nào bị ảnh hưởng?
4. Resource có thể được tái tạo từ source nào?
5. Ai có quyền áp thay đổi và có controller khác cùng ghi không?
6. Điều gì sẽ xuất hiện trong audit và service catalog khi nó drift?

## 8. Hợp đồng cấu hình ứng dụng: ý nghĩa nghiệp vụ do đội sở hữu

Ứng dụng nên quản các giá trị gắn với logic của nó: feature toggles, timeout khi gọi dependency, log level, business retry rules, API settings và các tham số đầu vào.

### Ví dụ ứng dụng khai báo

~~~yaml
# app-config.yaml - schema ứng dụng tự định nghĩa
apiVersion: app.example/v1
kind: ApplicationConfig
service: orders-api
settings:
  paymentClientTimeoutMs: 1500
  featureFlags:
    useNewValidation: false
  logLevel: info
dependencies:
  inventoryServiceRef: component:default/inventory-api
  ordersDatabaseRef: database:checkout-prod/orders
~~~

Các field có nghĩa **chỉ trong contract của ứng dụng**. `paymentClientTimeoutMs` là quyết định của team Checkout dựa trên SLO và retry budget. `inventoryServiceRef` hay `ordersDatabaseRef` là **tham chiếu**; nó không tự cấp quyền mạng hoặc database. Backend/secret manager/network control plane phải xác thực các bindings tương ứng.

### Nên xử lý thế nào với cấu hình thay đổi động?

- Một số giá trị được nạp lúc process start và cần rollout/restart.
- Một số feature flags có thể được cập nhật động qua config service.
- Các giá trị ảnh hưởng tính đúng đắn nghiệp vụ cần validation, audit và rollback semantics.
- Config delivery có thể dùng file, environment variables hoặc remote config, nhưng phải công bố độ trễ, cache, failure behavior và cách rollback.
- Không đưa secrets hoặc các policy bảo mật bắt buộc vào một feature flag mà developer có thể tự tắt.

**Application Team sở hữu ý nghĩa của giá trị, platform sở hữu cơ chế vận chuyển phù hợp và reliability của cơ chế đó.**

## 9. Workload intent: developer yêu cầu khả năng runtime, không quản cụm

Bên cạnh application config, developer cần cấu hình **cách chương trình chạy**: image, port, health contract, resource profile, replicas, secret references, endpoint exposure và observability.

### Ví dụ WorkloadIntent trung lập provider

~~~yaml
# Đây là schema IDP minh họa, KHÔNG phải CRD Kubernetes có sẵn.
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  environment: production
  workloadType: onlineService
  artifact:
    imageRef: registry.example.internal/checkout/orders-api
    digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  runtime:
    profileRef: http-standard@3.2.0
    port: 8080
    resources:
      memoryLimit: 1Gi
    scaling:
      minReplicas: 2
      maxReplicas: 8
    health:
      readinessPath: /readyz
      livenessPath: /healthz
    lifecycle:
      terminationGraceSeconds: 60
  access:
    exposureProfileRef: org-private-http@2.1.0
    dependencyBindings:
      - component:default/inventory-api
  observability:
    profileRef: standard-http
~~~

**Phần quan trọng là trường nào KHÔNG có**: không có `clusterAdminRole`, `cniConfig`, `nodePoolCredentials`, `rawAdmissionWebhook` hay `helmExtraClusterResources`. Người dùng khai báo yêu cầu; runtime control plane lựa chọn provider và áp guardrails.

### Một manifest hợp lệ chưa phải một yêu cầu được cấp quyền

`ownerRef` có thể đúng syntax nhưng caller không thuộc đội đó. `dependencyBindings` có thể trỏ resource có thật nhưng owner chưa cấp quyền. `maxReplicas=8` có thể nằm trong profile nhưng team quota không đủ. Self-service API cần validate identity, scope, policy và provider capabilities **trước khi** tạo side effects và **kiểm tra lại** khi apply.

## 10. Platform cluster configuration: phiên bản và owner riêng

Cấu hình platform thường gồm những thành phần do nhiều workload cùng sử dụng.

| Nhóm | Năng lực được cung cấp | Owner và cách nâng |
| --- | --- | --- |
| Network dataplane | CNI, policy enforcement, pod/service routing | Platform networking |
| DNS | Cluster DNS, private zones, forwarding | Platform/network |
| Gateway/ingress | Listener, routing controller, certificates/issuers | Platform edge/network |
| Node & capacity | Node images, pools, autoscaler, taints, upgrade | Platform infrastructure |
| Admission & RBAC | Namespace guardrails, authorization, constraints | Platform/security |
| Observability | Metrics/logs/traces pipeline, collectors, alert substrate | Platform/SRE |
| Storage primitives | CSI/storage classes/volume policy | Platform storage |
| Workload identity | OIDC federation, service account integration, secrets | Platform/security |
| Cluster lifecycle | Control plane/version upgrades, backup/DR of control services | Platform infrastructure |

**Một shared component có thể được quản lý ở ngoài Kubernetes**, ví dụ cloud DNS, IAM, private gateway hoặc managed database. Tách ownership vẫn cần thiết dù không có YAML trong cluster.

### Ví dụ platform-owned config, chỉ mang tính minh họa

~~~yaml
# platform-cluster-policy.yaml: DSL nội bộ, không phải policy engine chuẩn
apiVersion: platform.example/v1
kind: ClusterCapabilityBundle
metadata:
  name: cluster-a-shared-runtime
  ownerRef: group:default/platform-team
spec:
  clusterRef: cluster-a
  capabilities:
    dnsProfileRef: cluster-dns@5
    networkProfileRef: restricted-cni@4
    gatewayControllerRef: internal-gateway@3
    telemetryCollectorRef: otel-platform@6
    workloadIdentityRef: workload-oidc@2
  guards:
    allowPrivilegedWorkloads: false
    requireApprovedImage: true
    enforceOwnerQuota: true
~~~

Không áp trực tiếp ví dụ trên bằng `kubectl apply`; đây là cách mô tả **hợp đồng version** mà platform duy trì. Triển khai thật cần các API/IaC/controller riêng và validation để xác minh capability hiện có trên cluster.

## 11. Tenant configuration: lớp trung gian không được bỏ qua

Có những cấu hình không thuộc riêng ứng dụng nhưng cũng không cần áp cho mọi namespace. Chúng thuộc **tenant/team/environment**: tạo namespace, giới hạn resource, RoleBindings, default egress, workload identity trust và budget.

### Vì sao cần lớp tenant?

Một team có thể chạy năm service trên cùng môi trường. Nếu mỗi service chart tự tạo `ResourceQuota` và namespace RBAC, các lần deploy sẽ ghi đè lẫn nhau. Nếu tất cả quota nằm hoàn toàn trong global cluster config, self-service tăng quota cho một team lại đòi thay cấu hình chung. Tách **tenant configuration** cho phép platform cấp quyền và giới hạn theo đúng scope.

| Quyết định | Người yêu cầu | Người áp dụng | Scope |
| --- | --- | --- | --- |
| Tạo namespace/team project | Team owner | Tenant provisioner | Team + environment |
| Tăng CPU request quota | Team owner, kèm nhu cầu | Capacity/tenant controller có quyền | Namespace/team |
| Đăng ký workload identity binding | Service/team owner | Identity provisioner | Workload và resource bindings |
| Mở egress tới approved dependency | Service Owner | Network policy controller | App/namespace theo profile |
| Đổi default-deny cho namespace | Không là lựa chọn tùy ý của app | Platform/security | Namespace baseline |
| Cập nhật CNI toàn cluster | Không thuộc self-service app | Platform ops | Cluster |

### Namespace là phạm vi, không phải bằng chứng sở hữu

Kubernetes RBAC có thể cho một service account quyền tạo Deployment trong namespace nhưng không nhất thiết cho quyền sửa RoleBinding, Secret của team khác hay NetworkPolicy baseline. Hãy định nghĩa quyền chính xác. **Đừng cấp quyền `*` trên mọi resource trong namespace** chỉ vì team “sở hữu namespace”; có thể dẫn đến escalation và phá guardrails.

## 12. RBAC, service accounts và least privilege tại điểm áp dụng

Bảo vệ cấu hình không thể chỉ dựa vào cảnh báo trong portal. Quyền của pipeline ứng dụng phải đủ cho **workload deployment đã được duyệt**, không đủ để thay đổi shared cluster control plane.

### Tách danh tính

- **Requester identity:** người dùng SSO đã yêu cầu deploy; dùng để authorization.
- **Workload identity:** ứng dụng lúc chạy; chỉ dùng để gọi dependency được cấp.
- **Application deploy identity:** controller/CI triển khai workload với quyền giới hạn tài nguyên và namespace.
- **Tenant provisioner identity:** tạo namespace/quota/binding trong scope.
- **Platform operator identity:** áp thay đổi CNI, DNS, node pool, admission hoặc shared controllers.
- **Break-glass identity:** quyền khẩn cấp có kiểm soát chặt, audit và thời hạn; không phải token deployment mặc định.

### Role ví dụ cho deployer với phạm vi hẹp

~~~yaml
# Ví dụ tham khảo: cần review trước khi áp dụng.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-deployer
  namespace: checkout-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["services"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
~~~

Đây là **một phần của thiết kế RBAC**, không phải pipeline triển khai hoàn chỉnh: quyền `create` với `resourceNames` có giới hạn riêng trong API authorization và có thể cần provisioner tạo resource ban đầu; controller có thể cần đọc namespace/ReplicaSets/Events để quan sát; quyền update/patch vẫn đủ làm hỏng deployment nếu không có admission policy. Cần tách action tạo mới, cập nhật, đọc trạng thái và rollback theo model thực tế.

**Không cấp `ClusterRoleBinding cluster-admin` cho pipeline ứng dụng** để giải quyết mọi lỗi triển khai. Nếu một action cần quyền cấp namespace hoặc route, hãy cung cấp một API/automation có scope và kiểm tra phù hợp.

## 13. Admission, policy-as-code và validation ở nhiều lớp

Một golden path có thể sinh manifest an toàn ban đầu, nhưng developer hoặc automation khác có thể sửa YAML sau đó. Các kiểm soát bắt buộc phải tồn tại **ở nơi thực thi**.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as Self-service API
    participant P as Identity / Policy
    participant G as Workload GitOps Controller
    participant K as Kubernetes / Runtime Provider
    participant O as Observability
    D->>A: Submit WorkloadIntent + override
    A->>P: Validate owner, profile, quota, bindings
    P-->>A: Decision + policy version
    A->>G: Approved desired workload revision
    G->>K: Apply with scoped identity
    K->>K: Admission, quota, RBAC, provider checks
    K-->>G: Resource IDs + admission/result
    G->>O: Observe rollout, health and config revision
    O-->>A: Ready, partial failure or denied
    A-->>D: Actual status + remediation
~~~

### Các lớp kiểm tra nên phối hợp

| Lớp | Thế mạnh | Giới hạn |
| --- | --- | --- |
| Portal/form | Giúp user chọn đúng path, giải thích | Dễ bypass; không phải security boundary |
| Schema/lint trong repo | Phản hồi sớm cho type, enum, range | Chưa biết quota và provider state hiện tại |
| CI policy | Kiểm tra artifact, manifest, provenance | Có thể stale tới lúc apply |
| Self-service API | Quyền requester/owner, quota, intent validation | Không thay provider RBAC/admission |
| Admission/provider | Chặn object thực sự được tạo/sửa | Không biết tất cả logic nghiệp vụ |
| Reconciler/observer | Phát hiện drift và kiểm chứng observed state | Có độ trễ, cần quyền và logs rõ |

Một người gửi `ownerRef=team-platform` không được phép vượt quota chỉ vì field hợp lệ. Một GitOps controller có quyền cluster-admin cũng không thể dựa vào “CI đã qua” nếu có khả năng bị lạm dụng để áp resource chưa kiểm chứng.

## 14. ConfigMap, Secret và cơ chế chuyển cấu hình vào tiến trình

Cấu hình không nhạy cảm có thể được chuyển qua environment variables, file được mount hoặc remote config service. Nhưng cần xác định **ai sửa**, **thay đổi có hiệu lực lúc nào** và **app có cần restart**.

### Ví dụ ConfigMap application-owned

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-app-settings
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
data:
  LOG_LEVEL: "info"
  PAYMENT_TIMEOUT_MS: "1500"
  INVENTORY_SERVICE_REF: "component:default/inventory-api"
~~~

Một application team có thể quản giá trị qua source repo được bảo vệ. Nhưng **ConfigMap không dành cho secret**, và nếu ConfigMap mount theo `subPath` hoặc nạp vào environment variables, cách cập nhật hiệu lực khác nhau. Với biến môi trường, pod thường phải restart/rollout để nhận giá trị mới; với volume mount có thể có cập nhật chậm và ứng dụng phải reload; không được giả định mọi thay đổi ConfigMap làm app tự nạp lại ngay.

### Reference, không chép secret value

~~~yaml
env:
  - name: PAYMENT_TIMEOUT_MS
    valueFrom:
      configMapKeyRef:
        name: orders-api-app-settings
        key: PAYMENT_TIMEOUT_MS
  - name: PAYMENT_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: orders-api-payment-credentials
        key: token
~~~

Ví dụ này trình bày **cơ chế tham chiếu** Kubernetes; để an toàn còn cần encryption at rest, RBAC, rotation, secret manager/controller và audit. Một bí mật không nên xuất hiện trong Git, log/plan hoặc catalog. Với workload identity federation phù hợp, ưu tiên tránh long-lived static token khi có thể.

### Không để app sở hữu secret store và IAM policy dùng chung

Application Team có thể đề xuất “workload A cần đọc secret B”, nhưng quyền phải được quyết định bởi cả **owner của workload**, **owner nguồn dữ liệu/secret** và **policy**. Đội ứng dụng không được tự cấp cho mình quyền đọc toàn secret namespace bằng cách sửa RoleBinding.

## 15. Deployment mẫu: app sở hữu workload, platform giữ control plane

Dưới đây là một phần manifest ứng dụng có phạm vi namespace. **Đây là ví dụ phục vụ bài học**, chưa đủ để deploy production một mình.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      serviceAccountName: orders-api-runtime
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.internal/checkout/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-api-app-settings
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            failureThreshold: 24
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
~~~

Ở đây `serviceAccountName` **chỉ tham chiếu** một identity do cơ chế đáng tin đã cấp. Application chart không cần quyền tạo cluster-level OIDC federation hoặc IAM role. `runAsNonRoot` cần image tương thích; các probe cần endpoint thật; digest phải là giá trị hợp lệ. `replicas` nếu có HPA cần có **field ownership** rõ để GitOps không liên tục ghi đè autoscaler.

### Platform tạo những gì trước?

- Namespace `checkout-prod` với owner, quota, RBAC boundary.
- Service account và identity binding được duyệt.
- Default network isolation cùng dependency bindings.
- Runtime controllers, DNS, gateway, admission, observability và node capacity.
- Profile/schema/limits mà deployer dùng để validate workload.

Không cần để Deployment YAML của `orders-api` tạo lại tất cả shared services đó.

## 16. Mạng: phân biệt yêu cầu kết nối với cấu hình CNI/DNS chung

Một app có thể cần private ingress và kết nối tới `inventory-api`. Đó là **workload intent**. Cài CNI, sửa cluster DNS forwarding hoặc đổi gateway controller không phải thay đổi của ứng dụng.

### Hai loại quyết định

| Workload intent | Platform-managed mechanism |
| --- | --- |
| “Cho `orders-api` gọi `inventory-api` qua HTTPS” | Policy/gateway/DNS xử lý identity, route và egress |
| “Cho một đối tác gọi `/v1/orders`” | External exposure approval, ingress gateway, TLS issuer, rate limits |
| “Worker đọc queue `payment-events`” | Binding, identity, broker network connectivity |
| “API chạy port 8080” | Service routing, LB/controller và namespace isolation |
| “Service cần metrics endpoint nội bộ” | Scrape/collector policy, RBAC, backend telemetry |

Không cho client tùy ý nhập raw `NetworkPolicy` cho toàn namespace hoặc sửa CoreDNS ConfigMap để gọi được một domain. Nếu tổ chức hỗ trợ egress theo FQDN, dùng một **egress binding/connector** đã được review; bản thân Kubernetes NetworkPolicy tiêu chuẩn không có field FQDN.

### Một thay đổi dễ gây sự cố

Nếu developer không gọi được `inventory-api` vì DNS resolver cấu hình sai, không nên thêm `hostAliases` hoặc `/etc/hosts` vào từng pod làm “giải pháp chuẩn”. Điều này che lỗi platform, tạo drift và có thể sai khi endpoint thay đổi. Đội nền tảng phải sửa root cause ở đường DNS/discovery được quản lý.

## 17. Identity và TLS: application yêu cầu, platform cấp và vận hành

Một dịch vụ có thể yêu cầu mTLS, secret hoặc token để gọi dependency. Nhưng **cơ chế phát hành, rotation và trust roots** là shared capability.

### Nguyên tắc

- Application Team sở hữu nhu cầu và quy tắc authorization nghiệp vụ.
- Platform/Security sở hữu issuer, workload identity trust, chính sách rotation và quyền cấp.
- Kết nối dependency dựa trên **approved binding**, không phải arbitrary IAM role.
- Secret manager và token broker ghi audit, không đưa plaintext credential vào manifest.
- Certificate rotation cần thử với app/client trust stores trước khi thay shared root.
- Một CA/root trust change có thể ảnh hưởng hàng trăm service, vì vậy có release riêng và compatibility window.

### Ví dụ phân tầng

~~~text
Application intent:
  needs: call inventory-api with service identity
  scope: production, group team-checkout

Platform resolve:
  caller authorization + dependency owner approval
  -> workload identity orders-api-prod
  -> scoped audience/permission
  -> TLS trust profile + network path
  -> audited binding and provider resources

Runtime:
  application receives short-lived credential/identity
  application calls inventory-api with authorization
~~~

Đừng xem certificate “hợp lệ” là đã đủ quyền nghiệp vụ. mTLS chứng minh một identity theo trust model; app/API policy vẫn phải quyết định identity đó được phép làm gì.

## 18. Observability: app phát tín hiệu, platform vận hành đường thu thập

Đội ứng dụng cần log, metrics và tracing để đo request latency, worker lag hoặc job deadline. Nhưng không nên để mỗi app tự cài cluster-wide collector với `DaemonSet` quyền node và cấu hình export tùy ý.

### Trách nhiệm hai phía

| App Team | Platform Team |
| --- | --- |
| Instrument span/metric có ý nghĩa nghiệp vụ | Cung cấp SDK guidance, collector/backend availability |
| Đặt service name, trace context và attribute được duyệt | Chuẩn hóa telemetry metadata, routing và retention |
| Xây SLI/SLO, alert nghiệp vụ và runbook | Cấp default dashboards, platform SLI, alert substrate |
| Redact payload nhạy cảm trước khi log | Áp retention, RBAC, pipeline filtering và storage policy |
| Điều tra lỗi app, downstream và code | Điều tra collector, ingestion và shared telemetry outage |

Nếu app muốn thêm một metric, không cần sửa collector DaemonSet. Nếu platform thay endpoint exporter hoặc nâng collector, thay đổi nên được thử nghiệm độc lập với các app deployments. Quan sát có độ trễ; catalog phải cho biết `observedAt` và không suy “không có metric” tức ứng dụng đã chết.

### Không tạo metric labels vô hạn

Không đưa user email, order ID, request ID, raw URL path hoặc secret vào metric labels vì cardinality và dữ liệu nhạy cảm. App owner nên chọn thuộc tính có số lượng giá trị hữu hạn, còn platform áp policy/observability defaults theo phạm vi hỗ trợ.

## 19. Capacity, quota và autoscaling: trách nhiệm chồng nhau có giới hạn

Application Team có thể chọn resource profile, min/max replicas và scaling trigger đã được duyệt. Platform Team chịu trách nhiệm pool, quota, scheduler/autoscaler configuration và tính công bằng giữa các tenant.

### Các trường cần tách

| Điều chỉnh ứng dụng | Ràng buộc/cơ chế nền tảng | Rủi ro nếu nhập nhằng |
| --- | --- | --- |
| `cpuRequest=500m` | Quota và node allocatable | Pod pending, overcommit |
| `memoryLimit=1Gi` | LimitRange, policy, node pressure | OOM hoặc thiếu capacity |
| `maxReplicas=8` | Team quota, node capacity, service SLO | Trần scale vượt điều kiện thật |
| Worker backlog scaling | Broker metric adapter, permissions | Scale sai hoặc rò quyền broker |
| Batch parallelism | Namespace/job quota, priority | Starvation và load downstream |
| Production capacity reservation | Cluster capacity allocator, approval | Nhầm quota với capacity guaranteed |

**Quota không phải capacity reservation tự động**. Kubernetes ResourceQuota có thể chặn resource tạo mới khi vượt hạn nhưng không bảo đảm node đủ để chạy toàn bộ pods tối đa mà HPA có thể yêu cầu. Nền tảng nên thông báo requested/allowed/available/observed tách biệt.

### Không để ứng dụng sửa node autoscaler

Một team cần tăng `maxReplicas` không nên thay node autoscaler flags hay cloud instance group size trực tiếp. Nó có thể yêu cầu thêm capacity, nhưng platform quyết định cách cấp theo cluster SLO, budget, topology và các team khác.

## 20. GitOps: hai luồng đồng bộ và quyền riêng

Một mô hình phổ biến là tách **platform GitOps** khỏi **application GitOps**.

~~~mermaid
flowchart TD
    PR1[Platform change PR] --> REV1[Platform/Security review]
    REV1 --> SYNC1[Platform GitOps Controller]
    SYNC1 --> SHARED[CNI, DNS, Gateway, admission, telemetry, nodes]
    PR2[App change PR] --> REV2[Team review + contract/policy checks]
    REV2 --> SYNC2[Application GitOps Controller]
    SYNC2 --> APP[Deployment, Service, ConfigMap trong scope]
    SHARED --> APP
    APP --> OBS[Observed status + catalog]
    SHARED --> OBS
~~~

Hai controller có thể cùng sản phẩm GitOps nhưng dùng **AppProjects, service accounts, destinations, repository allowlists và policy** khác nhau. Điều quan trọng là không để app deployment trở thành một con đường thực thi tùy ý cluster-scoped resource.

### Trách nhiệm của controller

- **Platform sync:** thay các capabilities dùng chung, có kiểm thử tương thích, canary/maintenance và rollback rõ.
- **Application sync:** thay artifacts/config/workload theo schema, giới hạn namespace và có policy/runtime readback.
- **Tenant sync:** có thể là luồng thứ ba cho namespaces, quotas, RBAC/identity mappings để không làm app pipeline quá quyền.

### Anti-pattern: một sync quản cả cụm

Nếu một GitOps Application do app team quản lý chứa path `clusters/cluster-a/**` hoặc có khả năng dùng chart hook tạo arbitrary ClusterRole, quyền GitOps quá rộng có thể bypass review. Cần chặn bằng destination/resource allowlists, permissions và admission; chỉ phân repo nhưng dùng một admin token chung chưa đủ.

## 21. Field ownership: một field không nên có hai controller tranh quyền

Khi app manifests, HPA, rollout controller và platform mutation webhook cùng thay một field, trạng thái có thể dao động.

### Ma trận field owner

| Field/resource | Owner nguồn sự thật | Ngoại lệ / ghi chú |
| --- | --- | --- |
| App image digest | Application delivery revision | Chỉ artifact đã được duyệt |
| App runtime env/config refs | App workload intent | Secrets value nằm ngoài app repo |
| Deployment resources | Workload profile + app override hợp lệ | Admission có thể deny |
| Deployment replicas khi HPA chạy | HPA qua scale subresource | GitOps tránh liên tục ghi đè |
| HPA bounds và signal | Approved scaling intent | Provider/controller support |
| Namespace quota | Tenant/capacity controller | App chỉ yêu cầu qua API |
| Default-deny network baseline | Platform/security | App không được xóa |
| Per-app egress binding | Network capability controller | App khai báo dependency |
| CoreDNS/CNI config | Platform controller | Không có app override trực tiếp |
| Telemetry collector | Platform controller | App chỉ cấu hình instrumentation được hỗ trợ |

Kubernetes **Server-Side Apply** có managed fields giúp theo dõi một số quyền sở hữu field giữa field managers nhưng **không phải thay thế cho authorization/policy**. Không nên cố “force conflict” chỉ để thắng controller khác mà không hiểu ranh giới. Thiết kế source of truth phải rõ trước khi chọn công cụ đồng bộ.

### Một drift hợp lệ không nên bị “sửa”

HPA tăng `currentReplicas` từ 2 lên 6 là hành vi bình thường, không phải ứng dụng bị cấu hình sai. Nếu app repo giữ `minReplicas=2` và `maxReplicas=8`, GitOps nên quản HPA spec chứ không reset Deployment replica mỗi vòng.

## 22. Validation và preview: cùng một request phải có kế hoạch có thể giải thích

Developer có thể thay memory, health hoặc endpoint profile; trước apply, portal nên tạo một **resolved plan**:

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| Requester/owner | User được ủy quyền, `team-checkout` | Tránh giả mạo owner |
| App config revision | `app-rev-24` | Tái lập hành vi |
| Workload profile | `http-standard@3.2.0` | Mặc định/dải hỗ trợ |
| Cluster capability | `cluster-a-capabilities@6` | Có provider feature cần thiết |
| Source of truth | App GitOps revision | Biết nơi ghi cuối |
| Override diff | Memory 768Mi → 1Gi | Xác định phạm vi |
| Policy decision | ALLOW/DENY/APPROVAL_REQUIRED | Quyền và rule cụ thể |
| Expected side effects | Rolling restart Deployment, không đổi CNI | Giảm bất ngờ |
| Quota/cost preview | Dải sử dụng dự kiến | Tránh vượt ngân sách |
| Validation | Schema + quota + env + provider | Không chỉ parse YAML |

### JSON plan minh họa

~~~json
{
  "planId": "plan-orders-612",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "source": {
    "appRevision": "app-rev-24",
    "runtimeProfile": "http-standard@3.2.0",
    "clusterCapabilityRevision": "cluster-a-cap-6"
  },
  "changes": [
    {
      "field": "runtime.resources.memoryLimit",
      "from": "768Mi",
      "to": "1Gi",
      "owner": "application-runtime",
      "effect": "rolling-update"
    }
  ],
  "outOfScope": [
    "cluster.network.cni",
    "cluster.dns.coreDns",
    "cluster.admission"
  ],
  "policyDecision": "ALLOW",
  "status": "PREVIEW_ONLY"
}
~~~

Đây là **schema nội bộ minh họa**. `PREVIEW_ONLY` không có nghĩa cluster đã đổi; `ALLOW` dựa trên dữ liệu có thể hết hạn, vì vậy backend phải re-evaluate ở Apply. Không được bỏ qua lỗi provider chỉ vì plan đã thành công.

## 23. Self-service API: chuyển yêu cầu app thành operation có kiểm soát

API có thể hỗ trợ các thao tác như:

~~~text
POST /v1/workloads/validate
POST /v1/workloads/plan
POST /v1/workloads/apply
GET  /v1/workload-operations/{operationId}

POST /v1/tenants/quota-requests
GET  /v1/platform-capabilities/{clusterRef}
~~~

Các endpoint trên là **ví dụ**, không phải API bắt buộc hoặc có sẵn. Hai nhóm thao tác có quyền khác nhau:

- **Workload operation** áp image/config/scaling của một workload do team quản lý.
- **Tenant/capacity request** xin điều chỉnh giới hạn chung theo chính sách với capacity approver.
- **Platform capability query** trả danh sách profile/version và giới hạn, **không cho quyền sửa CoreDNS/CNI** chỉ vì có quyền xem.

### Quy trình Apply an toàn

1. Xác thực caller và quyền sửa workload/tenant thực tế.
2. Resolve immutable workload/owner identity và profile versions.
3. Validate toàn bộ trường, deny unknown passthrough và kiểm tra cross-field constraints.
4. Kiểm tra quota, downstream bindings, provider capability và policy.
5. Dùng expected revision/idempotency key để tránh race và replay.
6. Ghi operation + plan trước side effects; tách identities theo action.
7. Apply bằng GitOps/API có quyền hẹp; provider/admission tiếp tục kiểm tra.
8. Readback actual resources, readiness, health, config revision và audit.
9. Trả READY hoặc PARTIAL_FAILURE/BLOCKED kèm resource IDs và remediation.

Nếu provider đã tạo Deployment nhưng catalog registration timeout, **không tạo deployment thứ hai** khi retry. Reconcile theo provider ID và operation ledger; không xóa dữ liệu/resource được tiếp quản chỉ vì lỗi đăng ký catalog.

## 24. Config precedence và môi trường: giới hạn override theo đúng scope

Một hệ thống có thể nhận cấu hình từ template default, app repo, runtime profile, environment overlay, policy và provider. Nếu không quy định precedence và owner, staging/production có thể nhận giá trị ngoài ý muốn.

### Một precedence minh họa

1. **Application schema/default:** ý nghĩa nghiệp vụ.
2. **Runtime profile default:** cách chạy tiêu chuẩn theo workload kind.
3. **Application override hợp lệ:** giá trị explicit trong dải hỗ trợ.
4. **Environment constraint:** quota, exposure, residency và runtime availability.
5. **Security/policy:** có thể **deny** thay đổi; không lặng lẽ biến ý định thành giá trị khác.
6. **Provider capability:** không được giả định field có hiệu lực nếu adapter không hỗ trợ.
7. **Observed state:** đọc lại để biết điều gì thực sự chạy.

**Policy là hàng rào, không phải “đè một giá trị lên cuối cùng rồi báo thành công”**. Nếu app xin public ingress trái policy, nên trả lỗi hoặc approval path, không lặng lẽ chuyển internal mà giữ trạng thái request là thành công.

### Môi trường phải có ranh giới thật

- Dev/staging/production nên tách namespace/accounts/credentials/quota phù hợp risk.
- Chỉ đổi hậu tố tên môi trường không tạo isolation.
- Production có thể dùng cùng runtime profile semantic nhưng khác bounds và approvals.
- Staging cần đủ tương đồng production để kiểm thử rollout, health và policy behavior, song không dùng secret production tùy tiện.
- Dữ liệu nhạy cảm cần môi trường/region được phê duyệt; không cho một app override để thay data residency.

## 25. Nâng cấp platform capability không tự nâng phiên bản ứng dụng

Platform có thể nâng CoreDNS, gateway controller, CNI, CSI, autoscaler, admission hoặc collector. Các thay đổi này có **vòng đời khác** với application release.

| Thay đổi | Owner | Phạm vi test | Ảnh hưởng có thể xảy ra |
| --- | --- | --- | --- |
| App image mới | Service Owner | App/contract/rollout tests | Request errors, behavior, message compatibility |
| App health config | Service Owner | Probe/drain/smoke | Availability của một workload |
| Namespace quota | Platform tenant/capacity | Capacity/fairness | Pod Pending của một team |
| CoreDNS upgrade | Platform DNS | DNS/latency/cross-namespace | Resolution của nhiều workloads |
| CNI upgrade | Platform network | NetworkPolicy/routing/MTU | Pod connectivity toàn cụm |
| Gateway controller upgrade | Platform edge | Host/path/TLS/routing | Nhiều public/private APIs |
| Collector upgrade | Platform SRE | Telemetry compatibility/retention | Mất log/trace/metric diện rộng |
| Admission policy change | Platform/Security | Allow/deny regression | Workload deployment bị chặn |
| Node image upgrade | Platform infra | App compatibility, drain, capacity | Reschedule/pod disruption |

**Một PR nâng CNI không nên buộc tất cả team sửa application manifests theo cùng ngày** nếu compatibility contract đã được platform công bố. Ngược lại, nếu app phụ thuộc hành vi không được hỗ trợ, phải có quá trình thông báo, migration và test trước khi breaking change.

### Versioning có thể tách

- Project template version: mã/manifest sinh ở lần khởi tạo.
- Application config schema version: cú pháp/semantics của tham số app.
- Runtime profile version: defaults và extension points.
- Cluster capability bundle version: shared controllers và policy.
- Provider adapter version: mapping intent sang runtime.
- Workload desired revision và observed revision: đang khai báo gì và chạy gì.

Không nên nói “đã nâng template nên mọi dự án cũ đã được nâng CNI/health/identity”. Những đối tượng này có owner và vòng đời độc lập.

## 26. Rollout và rollback cho shared config: không áp như một app release

Một thay đổi shared cluster như CoreDNS hoặc gateway controller có thể làm gián đoạn nhiều service. Cần mức kiểm thử và khả năng khôi phục tương xứng với blast radius.

### Quy trình rollout đề xuất

1. **Inventory consumers:** ai phụ thuộc DNS/gateway/admission/collector và profile versions nào?
2. **Tính compatibility:** API schemas, CRDs, RBAC, config deprecations, behavior và required node/runtime versions.
3. **Chạy tests:** lab/sandbox, smoke của workload mẫu online/worker/batch, negative policy tests.
4. **Canary theo cluster/zone/node pool:** giới hạn phạm vi lỗi, giám sát error budget và telemetry.
5. **Phê duyệt:** owner và người trực vận hành có phương án rollback/roll-forward.
6. **Triển khai theo đợt:** health checks cho shared controller và representative consumers.
7. **Theo dõi sau rollout:** DNS failures, ingress errors, pod readiness, events, telemetry ingestion.
8. **Cập nhật catalog/capability registry:** version mới và trạng thái thực.
9. **Xử lý consumers cũ:** migration có thời gian, tránh bỏ qua breaking changes.

### Rollback không luôn là revert YAML

Một CRD/schema migration, storage controller upgrade, certificate trust root rotation hoặc thay network dataplane có thể làm trạng thái cũ không còn tương thích. Phải có backup/restore hoặc roll-forward plan tùy hệ thống; không hứa `git revert` tự khôi phục mọi trạng thái.

### App rollback riêng

Khi `orders-api` deploy revision lỗi, app team có thể rollback digest/flags/config trong **phạm vi workload**, giữ nguyên platform controller hiện hành. Đây chính là một lợi ích thiết thực của việc tách vòng đời.

## 27. Drift: cấu hình nào lệch và ai có trách nhiệm sửa?

**Configuration drift** không chỉ là hai file YAML khác nhau. Nó là sự không nhất quán giữa intent, nguồn sự thật, desired resource và observed runtime; hoặc một thay đổi ngoài đường được hỗ trợ.

### Phân loại drift

| Trường hợp | Có phải drift cần xử lý? | Owner |
| --- | --- | --- |
| HPA tăng replica từ 2 lên 6 theo tải | Không, nếu nằm trong policy | Scaler/Workload Owner theo contract |
| App chọn memory 1Gi hợp lệ, khác default 768Mi | Không | Service Owner |
| Git desired là 1Gi, provider observed vẫn 768Mi | Có thể là reconciliation/rollout delay hoặc lỗi | App delivery + platform |
| Developer sửa CoreDNS bằng cluster-admin ngoài pipeline | Có, vi phạm boundary | Platform/Security incident |
| Shared gateway được platform nâng đúng revision | Không | Platform |
| Namespace quota bị chart app ghi đè | Có, ownership conflict | Tenant/platform controller |
| Collector configuration hiện hành khác version đã phê duyệt | Có | Platform/SRE |
| Provider thêm default field đã được document | Có thể bình thường, cần xét semantics | Platform adapter |

### Hướng giải quyết

1. Xác định **source of truth và field owner** trước khi sửa.
2. Đọc revision/timestamp của desired và observed state.
3. Xác minh controller đang healthy và quyền reconcile còn hợp lệ.
4. Phân biệt thay đổi có phê duyệt với console/manual mutation.
5. Không dùng force-reconcile xóa resource có dữ liệu hoặc sửa cấu hình app hợp lệ.
6. Báo owner, reason code, blast radius và cơ chế khôi phục.
7. Ghi audit và cập nhật catalog theo kết quả kiểm chứng.

## 28. Incident: tách root cause app khỏi shared platform

Một lỗi từ shared component có thể xuất hiện như lỗi ứng dụng: API 503, timeout database, pod không ready hoặc worker lag tăng. Tách ownership giúp **điều tra đúng tầng**.

### Bảng điều tra nhanh

| Triệu chứng | Dấu hiệu app-local | Dấu hiệu shared-platform |
| --- | --- | --- |
| Chỉ `orders-api` lỗi sau deploy | Image/config revision mới, logs app | Cần kiểm tra thêm nhưng có thể là app |
| Nhiều namespace cùng `NXDOMAIN` | Một service name không hợp lệ | CoreDNS/forwarding/zone/network |
| Nhiều service 502/503 cùng lúc | Một backend readiness fail | Gateway/controller/TLS/route |
| Chỉ pod mới bị deny | Resource/profile hoặc image policy | Admission policy/cluster release mới |
| Không có metrics từ nhiều service | Instrumentation của từng app | Collector/ingestion/backend shared |
| Worker tăng lag sau deploy | Code xử lý message, broker binding | Shared broker network/identity/metrics |
| Pod Pending diện rộng | Quota của một team | Node capacity, cloud quota, scheduler plugin |

**Một dấu hiệu không thay thế bằng chứng.** Root cause cần logs/traces, events, provider state, thời điểm rollout app/platform và các phép kiểm tra phủ định.

### Phân chia first response

- Service Owner: xác minh app revision, config, readiness, dependency calls, business SLI.
- Platform On-call: xác minh CNI/DNS, gateway, nodes, quota/admission, shared telemetry.
- Security/Identity: quyền, certificate, authn/authz, policy deny hoặc compromised credential.
- Incident Commander/SRE nếu có: điều phối, quyết định blast radius, recovery và truyền thông.

Nếu shared cluster đang lỗi, không khuyến khích mọi team tự “fix” bằng cách sửa CoreDNS, mở egress hoặc tắt mTLS trong repository.

## 29. Self-service yêu cầu shared capability mới thế nào?

Tách ownership không có nghĩa developer **không được yêu cầu** tính năng mới. Nó có nghĩa thay đổi được đưa qua **API và quy trình đúng owner**.

### Ví dụ nhu cầu

Developer nói: “`orders-api` cần gọi một đối tác qua private egress, endpoint dùng DNS động”. Nếu profile hiện tại không có connector phù hợp, nên có:

1. Tập thông tin nhu cầu: destination, protocol, data classification, latency, quota, owner và expected traffic.
2. Kiểm tra capabilities hiện hành và lý do chưa đáp ứng.
3. Product intake cho platform/network/Security đánh giá một **egress capability**.
4. Prototype sandbox, policy/cost review và failure tests.
5. Publish capability version và binding API có schema.
6. Developer chọn binding mới trong WorkloadIntent, **không chỉnh CNI/CoreDNS trực tiếp**.
7. Đo adoption, support incidents và xem có nên mở rộng golden path.

### Lộ trình tự phục vụ nên có ba mức

| Mức | Ví dụ | Cách dùng |
| --- | --- | --- |
| Preset | Internal HTTP endpoint/standard logging | Chọn profile, triển khai tự động |
| Supported override | Memory trong dải, thêm dependency binding đã duyệt | Validate và apply |
| Exception/new capability | Custom network driver, GPU pool, egress đặc thù | Review, thử nghiệm, version, có thời hạn khi cần |

**Mục tiêu không phải biến mọi thay đổi thành ticket**, mà là giữ shared changes có owner và tạo thêm extension points khi một nhu cầu lặp lại có bằng chứng.

## 30. Tích hợp service catalog: mô tả cả service lẫn capability

Service catalog không chỉ liệt kê repository. Trong IDP, nó nên giúp trả lời: dịch vụ nào dùng runtime profile nào, đang ở environment nào, và những shared platform capabilities nào có thể ảnh hưởng nó.

### Gợi ý metadata

~~~yaml
# Ví dụ khái niệm; không phải schema Backstage bắt buộc.
serviceRef: component:default/orders-api
ownerRef: group:default/team-checkout
environment: production
application:
  sourceRevision: app-rev-24
  imageDigest: "sha256:EXAMPLE_DIGEST"
runtime:
  workloadProfile: http-standard@3.2.0
  clusterRef: cluster-a
  desiredRevision: workload-rev-52
  observedRevision: workload-rev-52
  lastObservedAt: "2026-12-01T09:00:00Z"
platformCapabilities:
  network: restricted-cni@4
  dns: cluster-dns@5
  gateway: internal-gateway@3
  telemetry: otel-platform@6
links:
  runbookRef: runbook:checkout/orders-api
  dashboardRef: dashboard:orders-api-prod
~~~

**Không sao chép bí mật/endpoint nhạy cảm hoặc metadata ngoài quyền** lên catalog. Các refs là minh họa; hệ thống thật cần schema phù hợp, liên kết đến nguồn có thẩm quyền và thông tin thời điểm quan sát để tránh trạng thái stale.

### Lợi ích vận hành

Khi platform lên kế hoạch nâng `cluster-dns@5`, có thể truy inventory các workloads/regions bị ảnh hưởng và chọn representative consumers để canary. Khi ứng dụng muốn nâng `http-standard`, thấy rõ phiên bản đang dùng và có migration path; không cần đọc toàn bộ cluster manifest bằng tay.

## 31. Kiểm thử tách quyền và ngăn app sửa shared resources

Kiểm thử cần chứng minh **một app delivery có thể làm đủ việc hợp lệ và không thể làm việc vượt thẩm quyền**.

### Ma trận test

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đổi app feature flag được duyệt | App config cập nhật theo contract, không đổi CNI |
| Đổi image digest hợp lệ | Deploy đúng revision, admission pass |
| Tăng memory trong dải, quota đủ | Plan/rollout success và observed đúng |
| Vượt quota team | Deny với lý do, không sửa quota |
| App chart cố tạo ClusterRoleBinding | CI/policy/admission/provider deny |
| App chart cố sửa CoreDNS ConfigMap | Deployer RBAC deny và platform audit phát hiện |
| App chart yêu cầu privileged host mount | Admission/policy chặn |
| App thử đọc secret team khác | Workload identity/RBAC deny |
| App tự thay NetworkPolicy baseline | RBAC/field ownership hoặc policy deny |
| Platform nâng gateway controller | Representative app HTTP traffic test pass |
| Platform thay DNS forwarding | DNS tests từ nhiều namespaces/network views pass |
| Collector upgrade lỗi | Có rollback/roll-forward và telemetry gap alert |
| HPA tăng replicas | GitOps không reset về số cố định |
| Hai PR cùng sửa một field | Conflict/re-plan, không ghi đè lặng lẽ |
| Preview pass nhưng provider policy đổi trước apply | Re-evaluate và deny nếu cần |
| CD apply timeout sau khi resource đã tạo | Reconcile theo provider ID, không tạo duplicate |
| App rollout lỗi khi platform ổn | Rollback app riêng, không rollback shared capabilities |
| Cluster upgrade phá compatibility | Platform rollout dừng/canary fail, có thông báo consumers |

### BDD: application không thể cập nhật cluster-wide DNS

~~~text
Given: app deploy identity được giới hạn vào orders-api trong checkout-prod
And:   CoreDNS được quản lý bởi platform GitOps/controller riêng
When:  pipeline ứng dụng cố apply thay đổi lên CoreDNS ConfigMap
Then:  provider authorization hoặc policy từ chối
And:   current CoreDNS configuration không thay đổi
And:   operation/audit ghi actor, target và denial reason
And:   pipeline ứng dụng báo lỗi có remediation chính thức
~~~

### BDD: app config thay nhưng shared platform giữ nguyên

~~~text
Given: orders-api sử dụng profile http-standard@3.2.0
And:   cluster network/dns/gateway capabilities đã được phê duyệt
When:  Service Owner thay memoryLimit từ 768Mi thành 1Gi trong dải
Then:  self-service API xác thực owner, quota và profile
And:   resolved plan chỉ thay workload-scoped resources
And:   platform-owned CNI, CoreDNS, gateway controller không bị sửa
And:   observed Deployment revision và memory limit đúng sau rollout
~~~

### BDD: platform nâng gateway không cần sửa app source

~~~text
Given: nhiều online services dùng internal-gateway@3
And:   platform có compatibility contract và canary environment
When:  platform rollout internal-gateway@4
Then:  route/TLS/authorization/smoke tests đạt trên representative workloads
And:   app image revisions không bị thay vô cớ
And:   nếu có regression, platform dừng rollout và thực hiện recovery plan
And:   catalog capability version cập nhật theo observed state
~~~

Test phải chạy trong sandbox/quyền giới hạn hoặc môi trường thử nghiệm phù hợp. Không thử leo quyền hoặc sửa shared controller production để “chứng minh” guardrail.

## 32. Case study: `orders-api` điều chỉnh ứng dụng mà không làm ảnh hưởng cụm

**Bối cảnh:** Platform Team vận hành cluster `cluster-a` với network CNI, CoreDNS, gateway, node autoscaler và OpenTelemetry collector do platform GitOps quản. Team Checkout sở hữu `orders-api`, `payment-events-worker`; Finance sở hữu `daily-reconciliation`. Mỗi team dùng project templates và self-service runtime API.

### Bước 1 — Developer muốn tăng memory và sửa timeout nghiệp vụ

Checkout sửa `PAYMENT_TIMEOUT_MS` trong app config và đề xuất `memoryLimit=1Gi` qua WorkloadIntent. Đây là hai lớp khác nhau: business timeout do app định nghĩa; memory runtime bị giới hạn bởi profile và quota.

**Kết quả mong đợi:** ứng dụng chạy revision/config mới sau rollout; Platform Team không phải sửa CoreDNS hay node pool.

### Bước 2 — API tạo plan có nguồn giá trị rõ

Resolver lấy app config, `http-standard@3.2.0`, tenant quota, identity và capability bundle `cluster-a`. Plan hiển thị changed fields, source revision, rollout effect và SLO test. Nếu quota thiếu, API trả lý do và đường xin thêm quota, không tăng namespace budget bằng token app.

### Bước 3 — GitOps triển khai workload có quyền giới hạn

Application GitOps chỉ áp `Deployment`/`ConfigMap` và các resources trong scope đã được duyệt. Admission kiểm tra image, security context, resource policy; workload identity và network bindings vẫn được platform quản.

**Điểm học:** tự phục vụ có thể thực hiện đầy đủ mà không cấp cluster-admin cho team Checkout.

### Bước 4 — Quan sát và rollback

Dashboard thấy memory limit và observed revision mới, request error/latency sau rollout. Nếu app xử lý timeout sai, rollback app revision; không thay gateway/controller. Nếu Deployment không nhận giá trị mới do GitOps reconcile lỗi, Platform Team điều tra delivery layer dựa operation ID.

### Bước 5 — Nhu cầu DNS khác thường

Checkout yêu cầu private DNS forwarding tới một domain đối tác. Yêu cầu này **không còn là app config thuần túy** nếu cần thay DNS hạ tầng chung. Platform đánh giá egress/DNS capability, security, ownership, caching, failover; xây connector hoặc profile mới rồi cho Checkout khai dependency binding. Không cho team sửa CoreDNS ConfigMap trực tiếp.

### Bước 6 — Platform nâng CoreDNS

Platform thực hiện upgrade với representative DNS tests cho API, worker và job, theo dõi resolution failure và error budget. Checkout không cần rebuild image chỉ vì CoreDNS patch, nhưng có thể được thông báo nếu một dependency đang dùng DNS behavior không nằm trong contract.

### Ma trận quyết định trong tình huống

| Yêu cầu | Đường xử lý | Người quyết định cuối |
| --- | --- | --- |
| Đổi `PAYMENT_TIMEOUT_MS` | Application config PR | Checkout |
| Tăng memory trong dải | Runtime override API/PR | Checkout, policy kiểm tra |
| Tăng team quota | Tenant capacity request | Platform/capacity approver |
| Chuyển private hostname được duyệt | Endpoint intent | App yêu cầu, platform controller áp |
| Sửa CoreDNS forwarding chung | Platform change/capability intake | Platform networking |
| Nâng gateway controller | Platform release | Platform/SRE |
| Tắt admission security policy | Không qua app override | Security/policy process |

## 33. Đo trải nghiệm developer và hiệu quả của sự tách biệt

Một thiết kế tốt phải đem lại **giảm toil mà không mất kiểm soát**.

| Chỉ số | Ý nghĩa |
| --- | --- |
| Time from app config PR to verified deployment | Vòng phản hồi developer có nhanh không? |
| % app deploys không cần platform admin intervention | Tính tự phục vụ thực tế |
| Unauthorized shared-resource mutation attempts | Có app pipeline đang tìm đường vượt quyền không? |
| Shared-platform incident blast radius | Cluster changes ảnh hưởng bao nhiêu workloads? |
| Quota request/approval lead time | Tenant capability có tạo bottleneck không? |
| Configuration drift age | Desired/observed mismatch được xử lý nhanh không? |
| Profile adoption vs unsupported overrides | Golden path có đáp ứng yêu cầu không? |
| App rollback independence | Một app có thể khôi phục mà không đổi shared components không? |
| Platform upgrade compatibility failures | Chất lượng compatibility contract và canary |
| Mean time to identify fault domain | Có phân biệt app lỗi với DNS/CNI/gateway lỗi nhanh hơn không? |
| Developer satisfaction/support tickets | Ownership và thông báo lỗi có dễ hiểu không? |
| Audit completeness | Ai đổi cấu hình nào, ở scope nào, đã apply ra sao? |

Các metric labels nên dùng profile version, workload kind, environment, provider, reason code; tránh user email, request ID, resource ID ngẫu nhiên, raw token hoặc dữ liệu nhạy cảm làm labels high-cardinality. Chi tiết có thể nằm trong audit logs được phân quyền và có retention.

### Diễn giải tín hiệu

Nếu developer thường xin sửa cluster DNS để kết nối dịch vụ, có thể platform thiếu **supported dependency binding**. Nếu một App CI vẫn cần cluster-admin để deploy, điều đó chỉ ra ranh giới automation chưa đúng. Nếu mỗi lần nâng collector phải sửa hàng trăm app repositories, có thể shared capability và application instrumentation đang bị coupling quá chặt.

## 34. Checklist thiết kế ranh giới cấu hình cho IDP

### Phân loại và trách nhiệm

- [ ] Đã phân loại rõ app config, workload runtime config, tenant config và shared platform config.
- [ ] Mỗi loại có owner quyết định, owner thực thi, support route và blast radius.
- [ ] Project templates chỉ sinh những trường app/workload cần dùng hoặc reference đến capabilities.
- [ ] Có runtime profiles, approved bindings và extension points thay vì raw cluster-admin pass-through.
- [ ] Có versioning độc lập cho app schema, runtime profile, platform capability và observed revision.

### Quyền và bảo mật

- [ ] App deploy identity không thể sửa CNI/CoreDNS/admission/nodes/cluster roles dùng chung.
- [ ] Tenant quota/RoleBinding và workload identity được cấp bởi cơ chế có thẩm quyền.
- [ ] Backend kiểm tra caller/owner thực, quota, schema, policy và provider capability.
- [ ] Admission/RBAC/provider chặn các manifest độc hại hoặc vượt scope, kể cả bypass portal.
- [ ] Secret value không nằm trong repo/log/catalog; có rotation và reference có quyền.
- [ ] Network egress/ingress được yêu cầu qua bindings/profiles; platform giữ shared controllers.

### GitOps và vận hành

- [ ] Application và platform changes có source of truth, quyền sync và review tách biệt.
- [ ] HPA/GitOps và các controllers không tranh nhau ownership cùng field.
- [ ] Preview chỉ rõ changes/out-of-scope, chi phí, policy và rollout effect.
- [ ] Apply có expected revision, idempotency, audit và provider readback.
- [ ] Catalog hiện app/cluster capability versions, desired/observed, owner và links.
- [ ] Có thử nghiệm app deploy riêng, platform upgrade canary và negative policy tests.
- [ ] Shared changes có compatibility, blast radius, rollback/roll-forward plan.
- [ ] Có runbooks phân biệt app incident với shared cluster incident.

### Câu hỏi tự luyện

1. Vì sao một `ConfigMap` nằm trong namespace ứng dụng chưa chắc là resource do app team sở hữu?
2. Vì sao pipeline cập nhật Deployment không nên có quyền sửa `ClusterRoleBinding`?
3. Khi cần kết nối tới API mới, điều gì nên được biểu diễn bằng dependency binding thay vì sửa CNI/CoreDNS?
4. HPA tăng replica từ 2 lên 6 có phải drift không? Cần xác định field owner nào?
5. Nếu platform nâng gateway và API bị 503, trách nhiệm điều tra của app và platform khác nhau thế nào?
6. Khi app config cập nhật trong ConfigMap, những trường hợp nào yêu cầu restart/reload để có hiệu lực?
7. Vì sao thay quota của team không nên được thực hiện bằng chính chart của một service?
8. GitOps app và platform nằm ở hai repo khác nhau đã đủ bảo mật chưa nếu cùng dùng cluster-admin token?
9. Khi cần thay root CA, tại sao đó là platform release có compatibility plan chứ không phải app feature flag?
10. Điều gì chứng minh developer đã thực sự nhận cấu hình mới: PR merged, desired state hay observed state?

**Kết luận:** tách cấu hình ứng dụng khỏi cấu hình vận hành cụm dùng chung là một **ranh giới sản phẩm và quyền hạn** của Internal Developer Platform. Developer tự quản nghiệp vụ, artifact và runtime overrides trong phạm vi được hỗ trợ; đội nền tảng quản cụm, bảo mật, hạ tầng chia sẻ và cấp các capability có hợp đồng. GitOps, self-service API, service catalog, policy, identity và observability phải cùng phản ánh sự phân tách này. Khi đó một bản phát hành ứng dụng không còn đồng nghĩa với một thay đổi cluster, còn platform có thể nâng cấp hạ tầng theo quy trình độc lập mà không đánh mất quyền tự chủ và độ tin cậy của các đội phát triển.
