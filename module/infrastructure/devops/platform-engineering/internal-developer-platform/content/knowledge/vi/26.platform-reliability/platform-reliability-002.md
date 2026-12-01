# Tách khả năng tạo thay đổi mới khỏi khả năng ứng dụng đang chạy tiếp tục phục vụ

Một đội vận hành IDP đang triển khai đợt nâng cấp portal và workflow engine. Trong lúc nâng cấp, service catalog API gặp lỗi, Git provider bị rate limit và Kubernetes API tạm thời không truy cập được. Developer không thể tạo service mới, cấp database hoặc deploy phiên bản mới. Tuy vậy, các ứng dụng đã chạy vẫn tiếp tục nhận request, xử lý giao dịch và trả kết quả bình thường. Đây là một trạng thái suy giảm có thể chấp nhận trong một khoảng thời gian: **năng lực tạo thay đổi mới bị gián đoạn, nhưng năng lực phục vụ hiện tại vẫn được bảo vệ**.

Một thiết kế khác có thể tạo ra tình huống nguy hiểm hơn. Mỗi request của billing-api đều gọi về IDP để lấy cấu hình, xác minh quyền hoặc tra cứu service metadata. Khi portal/API hoặc policy service gặp outage, các request đang chạy cũng thất bại. Một lỗi ở đường quản trị đã lan sang đường phục vụ người dùng cuối. Điều này làm tăng blast radius và biến nền tảng tự phục vụ thành dependency runtime bắt buộc.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để nền tảng đáng tin cậy, cần phân biệt **khả năng quản lý và thay đổi trạng thái mong muốn** với **khả năng tiếp tục chạy workload đã được triển khai**. Bài học này giải thích control plane và runtime/data plane, cách cô lập failure domains, thiết kế last-known-good configuration, cache/lease/credential lifecycle, graceful degradation, change freeze, rollback, SLI/SLO riêng và kiểm thử khi control plane mất kết nối.

Các sơ đồ, ngưỡng, API và cấu hình dưới đây là ví dụ kiến trúc học tập. Mức độ độc lập thực tế phụ thuộc vào Kubernetes/cloud provider, network, identity, secrets, service mesh, storage và cách workload được triển khai. Tách hai mặt phẳng là mục tiêu kiến trúc cần kiểm chứng, không phải cam kết rằng mọi ứng dụng sẽ tự động sống sót trước mọi outage.

## 1. Hai năng lực khác nhau: thay đổi và phục vụ

Một IDP hỗ trợ ít nhất hai nhóm công việc có mục tiêu khác nhau.

**Change/provisioning capability** cho phép developer:
- Khởi tạo service và repository từ template.
- Đăng ký metadata, owner, policy và dependency trong service catalog.
- Cấp database, queue, storage, namespace, identity và secrets.
- Build, deploy, promote, rollback hoặc cấu hình lại workload.
- Cập nhật routing, certificates, policy và runtime configuration.
- Quan sát trạng thái thay đổi và xử lý workflow thất bại.

**Runtime serving capability** cho phép workload đã được triển khai:
- Tiếp tục nhận và xử lý traffic.
- Kết nối database, cache, queue và dependency cần thiết.
- Xác thực request và thực thi authorization.
- Dùng cấu hình, certificates và credentials còn hiệu lực.
- Duy trì health/readiness và phục hồi theo cơ chế runtime.
- Phát telemetry qua đường vận chuyển có khả năng chịu lỗi phù hợp.

| Khả năng | Câu hỏi | Ví dụ outcome |
|---|---|---|
| **Change availability** | Developer có thể tạo hoặc cập nhật trạng thái hệ thống? | Deploy mới hoàn tất và version được xác minh |
| **Provisioning availability** | Platform có thể cấp resource mới? | Database Ready và có thể kết nối |
| **Serving availability** | Ứng dụng hiện tại có phục vụ caller? | Request hợp lệ hoàn tất đúng SLI |
| **Recovery availability** | Khi có sự cố, có thể rollback/mitigate? | Phiên bản an toàn được phục hồi |
| **Observability availability** | Có đủ dữ liệu để đánh giá và chẩn đoán? | Logs/metrics/traces có thể truy cập và fresh |

Các năng lực có liên hệ nhưng không đồng nhất. Portal có thể down trong khi ứng dụng vẫn healthy. Portal có thể healthy trong khi ứng dụng bị lỗi. Một deployment mới có thể thất bại nhưng version cũ vẫn phục vụ. Ngược lại, change pipeline có thể rất sẵn sàng nhưng một dependency runtime bị outage.

### 1.1. Đừng dùng một chỉ số uptime để đại diện tất cả

Nếu dashboard chỉ hiển thị “IDP availability 99,9%”, người vận hành không biết con số đó nói về:
- Portal có tải được không?
- API có nhận request không?
- Provisioning workflow có hoàn tất không?
- Workload đang chạy có tiếp tục phục vụ không?
- Rollback có sẵn sàng khi cần?
- Secrets/certificates có thể được gia hạn trước khi hết hạn?

Hãy định nghĩa các SLI riêng theo outcome và dependency boundary. Có thể công bố một service-level summary, nhưng cần giữ thành phần bên trong để không che một failure mode nghiêm trọng.

## 2. Control plane và runtime/data plane

Trong nhiều hệ thống, control plane quản lý trạng thái mong muốn và điều phối thay đổi; data plane xử lý traffic hoặc công việc runtime. Tên gọi có thể khác nhau theo công nghệ, nhưng ranh giới chức năng vẫn hữu ích.

**Control plane của IDP** thường gồm:
- Portal, API gateway và workflow orchestrator.
- Identity/policy decision cho thao tác quản trị.
- Service catalog, template registry và configuration registry.
- Git provider integration, CI/CD control và release metadata.
- Cloud/Kubernetes provider APIs dùng để tạo/cập nhật resource.
- Secret/certificate issuance và rotation workflows.
- Admission/policy configuration, deployment controllers và rollout management.
- Dashboard về workflow, approval, ownership và audit.

**Runtime/data plane** thường gồm:
- Application processes, pods, virtual machines và worker processes.
- Load balancers, ingress/gateway proxies, service mesh data plane.
- Runtime DNS/networking, CNI, storage mounts và database connections.
- Local configuration, cached policy hoặc credentials trong giới hạn an toàn.
- Message consumers, scheduled jobs và background processing.
- Runtime health checks, request processing và telemetry emission.

~~~mermaid
flowchart TB
    subgraph CONTROL["Control plane - tạo và quản lý thay đổi"]
      P["IDP Portal / Self-service API"]
      I["Identity / Policy / Approval"]
      C["Service Catalog / Templates"]
      W["Workflow Orchestrator / Queue"]
      G["Git / CI / Release Control"]
      K["Cloud and Kubernetes APIs"]
      S["Secret and Certificate Management"]
      P --> I
      P --> C
      P --> W
      W --> G
      W --> K
      W --> S
    end
    subgraph RUNTIME["Runtime / serving plane"]
      L["Load balancer / Ingress / Mesh proxy"]
      A["Existing application workloads"]
      D["Database / Cache / Queue"]
      R["Runtime config and valid credentials"]
      L --> A
      A --> D
      A --> R
    end
    G -. "deploy/change" .-> A
    K -. "schedule/reconcile" .-> A
    S -. "issue/rotate with safe overlap" .-> R
    A --> T["Telemetry pipeline"]
~~~

Sơ đồ chỉ ra các đường thay đổi và đường phục vụ. Một workload có thể cần control plane để nhận bản cập nhật, nhưng không nên cần portal hoặc catalog API cho từng request bình thường.

### 2.1. Phân biệt IDP control plane với Kubernetes control plane

Đây là hai ranh giới thường bị gọi chung:

- **IDP control plane:** portal, self-service API, catalog, templates, workflows và integration services.
- **Kubernetes control plane:** API server, scheduler, controller manager, etcd và các control components của cluster.
- **Kubernetes node/runtime:** kubelet, container runtime, CNI, pods đang chạy và các dependency mạng/lưu trữ.

Nếu IDP portal outage, Kubernetes workloads có thể không bị ảnh hưởng trực tiếp. Nếu Kubernetes API server outage, pods hiện tại thường vẫn chạy trên node trong giới hạn runtime đang hoạt động, nhưng scheduling, controller reconciliation, scale-out, rollout, secret/config updates và tạo pod mới có thể bị ảnh hưởng. Hành vi cụ thể phụ thuộc cluster distribution, node health, kubelet, admission, storage và network.

**Không suy luận rằng “control plane down thì mọi workload vẫn chạy” như một bảo đảm tuyệt đối.** Phải xác định chính xác control plane nào, dependency nào mất, workload đang cần thao tác gì và thời gian chịu đựng của các credentials/config hiện có.

## 3. Ranh giới phụ thuộc: runtime cần gì để tiếp tục phục vụ?

Một workload chỉ có thể tiếp tục hoạt động khi những dependency thực sự cần cho request path vẫn khả dụng hoặc có phương án local/degraded phù hợp.

| Dependency | Thường cần trên request path? | Rủi ro khi outage | Cách giảm coupling |
|---|---|---|---|
| IDP portal | Không | Developer không thể thao tác | Tách portal khỏi runtime |
| Service catalog API | Không cho mỗi request | Lookup metadata quản trị thất bại | Embed stable identity/config cần thiết |
| Template registry | Không sau khi deploy | Không tạo service mới | Pin template/version ở build time |
| Git provider | Không cho serving | Không tạo commit/build mới | Runtime không fetch source từ Git |
| CI/CD control | Không cho serving thông thường | Không build/deploy | Chạy artifact đã deploy độc lập |
| Kubernetes API | Không cho xử lý request trong pod đang chạy | Không schedule/reconcile pod mới | Runtime/node continuation; capacity reserve |
| Identity provider | Tùy kiến trúc | Login/token refresh có thể lỗi | Validate token locally theo policy/expiry |
| Policy engine | Tùy kiến trúc | Authorization request có thể bị chặn | Cache policy decision có TTL/epoch và fail-safe |
| Secret manager | Không nên gọi mỗi request nếu không cần | Secret refresh/rotation thất bại | Runtime delivery, cache và overlap có kiểm soát |
| DNS | Có thể có trên connection mới | Resolve dependency thất bại | Cache DNS hợp lý, giữ connection pool |
| Database/queue | Thường có | Business operation thất bại | HA, retry, circuit breaker, degraded function |
| Certificate authority | Không cho mọi request | Cert renewal/issuance thất bại | Renew trước hạn, overlap, alert và fallback |
| Observability backend | Không nên nằm trên request critical path | Telemetry bị mất/chậm | Async buffering, bounded queues, drop policy rõ |

### 3.1. Vẽ dependency graph theo request path

Hãy lần theo một request thực tế:
1. Load balancer nhận traffic.
2. Ingress/service mesh route tới application.
3. Application xác minh token hoặc session.
4. Application đọc cache/database hoặc gọi dependency.
5. Response được trả về.
6. Telemetry được gửi bất đồng bộ.

Nếu bước 3 gọi đồng bộ tới IDP portal hoặc service catalog chỉ để đọc team owner, đây có thể là coupling không cần thiết. Nếu authorization cần policy mới ngay lập tức vì rủi ro bảo mật, cache phải có TTL/revocation semantics rõ thay vì mặc định dùng dữ liệu cũ vô hạn.

### 3.2. Phân biệt control-plane lookup và runtime decision

Một số dữ liệu có thể được materialize trước vào runtime:
- Service identity và environment.
- Config version đã được phê duyệt.
- Policy bundle có chữ ký và thời hạn.
- Secret/certificate được cấp cho workload.
- Route/service discovery state trong phạm vi cho phép.

Runtime có thể đọc bản local đã xác minh để phục vụ request, còn control plane chịu trách nhiệm phát hành, versioning, revoke và cập nhật. Điều này giảm phụ thuộc đồng bộ nhưng yêu cầu kiểm soát freshness và thu hồi.

## 4. Mục tiêu kiến trúc: mất khả năng thay đổi không làm mất khả năng phục vụ

Một nguyên tắc thiết kế hữu ích:

> Khi control plane tạm thời không khả dụng, workload hiện hữu tiếp tục xử lý request trong giới hạn cấu hình, credential, certificate, capacity và dependency runtime còn hiệu lực. Những thay đổi mới có thể bị tạm dừng, xếp hàng hoặc chuyển sang chế độ hạn chế có kiểm soát.

Nguyên tắc này cần được cụ thể hóa thành các invariant:

1. Request bình thường không gọi IDP portal/workflow API.
2. Runtime không cần Git/CI/template registry để xử lý traffic hiện tại.
3. Config đang chạy có bản last-known-good đã validate và version hóa.
4. Secret/certificate có TTL và rotation window đủ cho outage dự kiến.
5. Policy cache có giới hạn freshness, revocation và fail-safe rõ.
6. Telemetry export không block request path.
7. Mất control plane không tự động xóa hoặc restart workload đang healthy.
8. Change workflow có idempotency, durable state và reconciliation.
9. Recovery/rollback có đường được kiểm thử và không phụ thuộc một thao tác portal duy nhất.
10. Những chức năng cần control plane phải báo degraded/blocked thay vì giả vờ thành công.

### 4.1. “Continue serving” có giới hạn

Không thể tiếp tục phục vụ vô thời hạn nếu:
- Credential hoặc certificate hết hạn.
- Policy cần revoke khẩn cấp nhưng runtime không nhận được cập nhật.
- Node/zone mất và không có capacity để reschedule.
- Database hoặc queue runtime bị outage.
- DNS/cache/connection state hết hiệu lực.
- Workload cần scale out nhưng cluster control plane không hoạt động.
- Một lỗ hổng yêu cầu chặn ngay traffic hoặc rotate key.

Thiết kế phải chọn **graceful degradation** theo từng chức năng, không biến “availability” thành lý do bỏ qua security hoặc correctness.

## 5. Thiết kế config: last-known-good và cập nhật nguyên tử

Runtime thường cần cấu hình để xử lý request. Nếu config service nằm trên request path và outage làm mọi request thất bại, hệ thống đã tạo coupling mạnh.

### 5.1. Quy trình phát hành config

1. Control plane tạo config candidate với version/owner.
2. Schema và policy validation chạy trước khi phát hành.
3. Config được ký hoặc xác minh nguồn theo trust model.
4. Runtime agent nhận bản mới qua push/pull.
5. Agent kiểm tra signature, schema, version và compatibility.
6. Candidate được load/prepare riêng.
7. Runtime chuyển sang version mới bằng thao tác atomic/safe swap.
8. Health check xác minh behavior.
9. Nếu lỗi, giữ hoặc quay về last-known-good theo policy.
10. Control plane ghi nhận rollout status và tỷ lệ cập nhật.

Không ghi đè file config đang hoạt động từng phần nếu process có thể đọc trạng thái nửa cũ nửa mới. Dùng immutable versioned artifacts, atomic rename/swap hoặc cơ chế reload có tính nguyên tử.

### 5.2. Last-known-good không phải “dùng config cũ mãi”

Một config cũ có thể:
- Chứa endpoint đã ngừng hoạt động.
- Dùng policy đã bị thu hồi.
- Giữ feature flag không còn an toàn.
- Có certificate/secret reference sắp hết hạn.
- Không tương thích schema với phiên bản mới.

Vì vậy cần:
- TTL/valid-until cho các cấu hình nhạy cảm.
- Policy phân biệt config an toàn để tiếp tục dùng và config phải fail closed.
- Alert khi runtime config age vượt threshold.
- Reconciliation khi control plane phục hồi.
- Cơ chế revoke/deny khẩn cấp cho các trường hợp bảo mật.

### 5.3. Config snapshot minh họa

~~~yaml
runtimeConfig:
  serviceId: svc_billing_01
  environment: production
  version: 42
  issuedAt: "2026-12-01T09:00:00Z"
  validUntil: "2026-12-01T13:00:00Z"
  schemaVersion: 3
  policyEpoch: 17
  endpoints:
    paymentGateway: https://payments.internal
  featureFlags:
    newSettlementFlow: false
  integrity:
    signatureRef: kms://runtime-config/signature/42
    digest: sha256:example-digest
~~~

Đây là pseudoconfiguration. Thực tế không nên lưu secret trực tiếp trong config artifact nếu có secret manager; signature, digest và key reference phải được quản lý bằng cơ chế tin cậy.

## 6. Secrets, credentials và certificates trong thời gian control plane outage

Một trong những coupling ẩn nguy hiểm nhất là workload phải gọi secret manager hoặc identity provider cho mỗi request. Điều đó làm outage của hệ thống cấp phát lan sang serving.

### 6.1. Phân biệt issuance, delivery, use và rotation

- **Issuance:** tạo credential/certificate.
- **Delivery:** đưa credential tới workload qua kênh bảo vệ.
- **Use:** workload dùng credential trong request path.
- **Rotation:** thay credential trước khi hết hạn.
- **Revocation:** vô hiệu hóa credential khi bị lộ hoặc không còn hợp lệ.

Có thể tách các giai đoạn để workload sử dụng credential hiện hành mà không gọi secret manager cho từng request. Tuy nhiên, credential phải có TTL, quyền hẹp và rotation schedule.

### 6.2. Rotation với overlap có kiểm soát

Một quy trình thường dùng:
1. Cấp credential mới.
2. Phân phối tới workload.
3. Workload xác minh và chuyển sang dùng credential mới.
4. Xác nhận traffic/connection mới hoạt động.
5. Thu hồi credential cũ sau overlap window.
6. Audit kết quả và cleanup.

Nếu control plane outage xảy ra giữa bước 1 và 5, hệ thống cần biết credential nào đang active và đến khi nào. Không revoke credential cũ trước khi workload nhận bản mới nếu điều đó làm gián đoạn serving; nhưng không kéo dài overlap vô hạn.

### 6.3. Runtime identity và token refresh

Nếu workload dùng token có TTL ngắn, cần tính:
- Token còn sống bao lâu khi identity provider outage?
- Có refresh token hoặc workload identity endpoint local không?
- Runtime có thể xác minh token đã phát hành bằng public keys/JWKS cache không?
- Revocation có cần hiệu lực tức thời hay có bounded propagation delay?
- Khi cache hết hạn, fail closed hay cho một operation giới hạn?

Đây là quyết định security-specific. Không thể khuyên “cache token lâu hơn” chung chung; cần cân bằng outage tolerance với khả năng thu hồi quyền.

### 6.4. Certificates

Certificate cần được gia hạn trước expiration với đủ buffer cho outage, retry và rollout. Theo dõi:
- Not-before/not-after.
- Thời điểm renew attempt cuối.
- Thời gian còn lại.
- Rotation propagation tới replicas.
- Trust bundle compatibility.
- Revocation status theo yêu cầu bảo mật.

Nếu control plane mất khi certificate gần hết hạn, workload có thể tiếp tục một thời gian nhưng cuối cùng TLS handshake mới sẽ thất bại. Đó là một failure mode có thời hạn, cần alert trước khi trở thành outage.

## 7. Policy và authorization: cache có giới hạn, không bỏ qua quyết định

Runtime có thể cần kiểm tra quyền cho từng request. Nếu mọi authorization đều gọi một policy service tập trung, outage của policy plane có thể làm workload không phục vụ.

Có các lựa chọn:
- Embed policy engine/bundle trong workload hoặc sidecar.
- Phân phối policy snapshot có version và chữ ký.
- Cache decision theo principal/resource/action với TTL.
- Dùng local PDP cho các quyết định cần độ trễ thấp.
- Gọi remote PDP cho thao tác nhạy cảm hoặc policy cần trạng thái tức thời.

### 7.1. Chọn fail behavior theo action

| Action | Hành vi khi PDP unavailable (ví dụ) | Lý do |
|---|---|---|
| Đọc public product metadata | Có thể cho phép theo policy cache | Tác động thấp, dữ liệu không nhạy cảm |
| Đọc dữ liệu tenant | Dùng decision cache có TTL/tenant binding hoặc fail closed | Cần giữ isolation |
| Chuyển tiền/ghi ledger | Fail closed hoặc dùng authorization path đã được phê duyệt | Correctness và fraud risk |
| Revoke credential | Cần đường ưu tiên và audit | Security emergency |
| Tạo resource mới | Có thể chặn/queue change | Không cần ảnh hưởng serving |
| Đọc service catalog nội bộ | Có thể dùng snapshot read-only | Catalog metadata ít thay đổi hơn |
| Break-glass operation | Quy trình độc lập có kiểm soát | Không mở quyền mặc định |

Không có một default allow/deny cho mọi action. Policy cần phân loại dữ liệu và operation, giới hạn TTL của cache, version/epoch, revocation semantics và audit.

### 7.2. Cache key phải gắn scope

Một authorization decision cache key cần bao gồm những thuộc tính ảnh hưởng quyết định, ví dụ:
- Principal/workload identity.
- Tenant.
- Resource identity.
- Action.
- Policy version/epoch.
- Context cần thiết như environment hoặc assurance level.

Cache thiếu tenant/resource binding có thể biến quyết định của một workload thành quyền truy cập của workload khác.

## 8. Kubernetes và cluster API outage: điều gì tiếp tục, điều gì dừng?

Trong Kubernetes, API server/control plane quản lý object và reconciliation; node agent/container runtime duy trì workload trên node. Khi API server không khả dụng, hành vi thường thấy là:
- Container hiện có vẫn tiếp tục chạy nếu node và runtime khỏe.
- Traffic hiện tại có thể tiếp tục qua network/ingress đang hoạt động.
- Pod mới khó được schedule hoặc tạo.
- Deployment/ReplicaSet/Operator không reconcile desired state.
- HPA/autoscaling cần API/metrics/control components có thể ngừng cập nhật.
- Secret/config updates không được phân phối như bình thường.
- Node replacement, rollout, eviction và recovery bị hạn chế.
- Một số service discovery, admission hoặc network operations có thể bị ảnh hưởng tùy implementation.

Đừng suy luận rằng mọi cluster có cùng behavior. Managed Kubernetes, distribution và CNI/CSI implementation có thể khác nhau. Cần kiểm thử bằng cách gây lỗi có kiểm soát trên staging hoặc môi trường fault-injection.

### 8.1. Reserve capacity và disruption planning

Nếu cluster control plane down, workload hiện tại có thể sống nhưng node failure sẽ làm mất replica mà không schedule lại được. Vì vậy:
- Có capacity headroom cho workload critical.
- Tránh phân bố tất cả replicas trên cùng node/zone.
- Đặt PodDisruptionBudget phù hợp với maintenance, nhưng hiểu giới hạn của nó.
- Giảm thao tác voluntary disruption khi control plane degraded.
- Có alert riêng cho node loss và unschedulable pods.
- Định nghĩa mức traffic/capacity có thể chịu trong outage window.

PDB không bảo đảm chống node failure hoặc outage control plane; nó chủ yếu điều khiển voluntary disruptions theo cơ chế Kubernetes.

### 8.2. Runtime config và secret delivery

Nếu config/secret được mount hoặc đồng bộ qua Kubernetes API, việc cập nhật mới có thể bị gián đoạn khi API server không sẵn sàng. Pod đang chạy có thể vẫn đọc dữ liệu đã mount; tuy nhiên, cần kiểm chứng behavior của volume, kubelet cache, projected tokens và secret provider CSI driver trong cluster cụ thể.

## 9. Tách deployment control khỏi request serving

CI/CD và deployment controller là đường thay đổi. Workload hiện tại nên chạy từ artifact đã build và được triển khai; không cần gọi Git provider hoặc CI runner để xử lý request.

### 9.1. Artifact immutability

Một release artifact nên:
- Được build một lần và có digest/version rõ.
- Được scan/verify trước khi promotion.
- Được lưu trong registry có availability và replication phù hợp.
- Không bị ghi đè bằng tag mutable mà không kiểm soát.
- Có provenance/signature nếu policy yêu cầu.
- Được runtime kéo trong quá trình rollout, sau đó process chạy độc lập.

Nếu registry outage sau khi pod đã có image trên node, container hiện tại có thể tiếp tục chạy; nhưng reschedule pod trên node khác có thể cần pull image. Do đó image cache không thay thế registry availability lâu dài.

### 9.2. Deployment failure không đồng nghĩa serving failure

Một rollout có thể:
- Không bắt đầu vì CI/cluster API unavailable.
- Bị chặn ở approval.
- Pull image thất bại.
- Pod mới không Ready.
- Health check fail và rollout pause.
- Deployment controller không reconcile.

Nếu rollout dùng strategy an toàn, version cũ vẫn phục vụ. Hãy giữ traffic ổn định cho đến khi version mới được xác minh.

### 9.3. Rollout và rollback guardrails

- Rolling update với readiness gates phù hợp.
- Max unavailable/max surge được tính theo capacity.
- Canary/blue-green cho thay đổi rủi ro cao.
- Automated rollback khi SLI hoặc health guardrail vi phạm.
- Giữ artifact và config version trước đó.
- Không xóa database schema/secret cũ trước khi rollback window kết thúc.
- Xác minh user-facing SLI sau khi rollback.

Rollback cũng là một change journey, có thể phụ thuộc control plane. Hệ thống cần có recovery path được kiểm thử, nhưng không nên cung cấp một đường bypass không xác thực chỉ để thao tác được khi portal down.

## 10. Thay đổi cấu hình và provisioning cần durable workflow

Khi control plane không hoạt động, requests mới có thể bị reject, queue hoặc tạm dừng. Điều nguy hiểm là nhận request rồi mất dấu hoặc tạo resource một phần.

### 10.1. Workflow state machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Policy/validation denied
    VALIDATING --> QUEUED: Valid request, execution unavailable
    VALIDATING --> RUNNING: Executor available
    QUEUED --> RUNNING: Dependency recovered
    RUNNING --> VERIFYING
    VERIFYING --> SUCCEEDED: Outcome and catalog reconciled
    RUNNING --> RETRY_WAIT: Retryable failure
    RETRY_WAIT --> RUNNING: Retry budget remains
    RUNNING --> FAILED: Terminal failure
    VERIFYING --> NEEDS_ATTENTION: Partial result
    QUEUED --> EXPIRED: Request deadline passed
~~~

State names là ví dụ. Mỗi transition cần persisted state, actor, timestamps, idempotency key, retry budget và reason code.

### 10.2. Durable queue và backpressure

Khi Git/provider API bị lỗi:
- Giữ request trong queue bền vững nếu contract cho phép.
- Trả trạng thái QUEUED và thời gian dự kiến hoặc thông báo degraded.
- Giới hạn queue size và tuổi request.
- Không retry vô hạn hoặc đồng loạt sau khi phục hồi.
- Dùng exponential backoff với jitter.
- Ưu tiên workflow theo tier/urgency nếu policy cho phép.
- Hết deadline thì terminal state rõ và có hướng dẫn.
- Reconcile resource đã tạo một phần trước khi retry.

Queue không tự tạo ra availability nếu dependency không thể phục hồi. Phải công bố khi request đang chờ, khi nào hết hạn và liệu người dùng có thể hủy an toàn.

### 10.3. Idempotency và partial success

Một workflow có thể tạo repository thành công nhưng database provisioning thất bại. Retry phải tiếp tục từ state đã xác minh hoặc thực hiện compensation phù hợp; không tạo repository/database trùng.

Dùng:
- Stable request/journey ID.
- Idempotency key theo logical operation.
- Step attempt ID.
- Persisted provider resource IDs.
- Reconciliation với provider state.
- Compensation/cleanup với audit.
- Terminal state NEEDS_ATTENTION khi không thể tự khôi phục an toàn.

## 11. Graceful degradation: giảm chức năng nhưng giữ outcome cốt lõi

Không phải mọi IDP capability cần hoạt động đầy đủ trong outage. Hãy phân loại chức năng theo mức cần thiết.

| Capability | Khi control plane degraded | Hành vi gợi ý |
|---|---|---|
| Xem thông tin service đã cache | Có thể tiếp tục read-only | Hiển thị thời điểm snapshot và độ mới |
| Tạo service mới | Tạm dừng hoặc queue | Không tạo trạng thái nửa vời |
| Provision resource mới | Queue/reject rõ | Giữ idempotency và deadline |
| Deploy phiên bản mới | Tạm dừng nếu policy/control path không an toàn | Giữ workload hiện tại |
| Serving traffic hiện tại | Tiếp tục nếu runtime dependencies khỏe | Không phụ thuộc portal |
| Đọc dashboard | Dùng backend/cache còn khả dụng | Gắn freshness và giới hạn dữ liệu |
| Logs/traces export | Buffer/drop theo policy | Không block request path |
| Scale out | Phụ thuộc cluster control plane | Dùng headroom và alert capacity |
| Rotate secret/certificate | Dùng scheduled/overlap mechanism | Không để hết hạn âm thầm |
| Rollback khẩn cấp | Dùng recovery path được xác thực | Audit, scope và guardrails |
| Retire/cleanup | Có thể queue | Không xóa nhầm resource đang phục vụ |

### 11.1. Read-only mode

Một portal có thể chuyển sang read-only khi API write/control dependencies lỗi. Người dùng vẫn xem:
- Service catalog snapshot.
- Deployment version và last known status.
- Workflow đang chờ.
- Incident/maintenance notice.
- Runbook và recovery instructions.
- Timestamp và freshness của từng dữ liệu.

Không hiển thị trạng thái hiện tại nếu chỉ là snapshot cũ; cần label “last synchronized at” và UNKNOWN/STALE khi vượt TTL.

### 11.2. Degraded mode không được phá isolation

Khi policy/catalog không khả dụng, read-only snapshot phải được scope theo quyền đã xác minh. Không bật chế độ “mọi người xem mọi thứ” để giữ portal hữu ích. Nếu không thể xác minh quyền hiện tại, ẩn/giới hạn phần dữ liệu nhạy cảm.

## 12. Change freeze và bảo vệ trạng thái đang phục vụ

Khi control plane có dấu hiệu lỗi, một số thay đổi có thể làm tăng blast radius. Có thể kích hoạt change freeze theo policy:
- Dừng rollout tự động hoặc promotion mới.
- Tạm dừng schema migration có rủi ro.
- Không scale down hoặc restart hàng loạt.
- Giữ nguyên config last-known-good.
- Giới hạn các thay đổi cần policy/secret provider đang unavailable.
- Cho phép thao tác recovery có ủy quyền và audit.

Change freeze không phải “đóng băng mọi hành động”. Nếu release lỗi đang gây user impact, rollback an toàn có thể quan trọng hơn việc giữ nguyên trạng thái. Cần phân biệt **routine change**, **emergency mitigation** và **break-glass**.

### 12.1. Điều kiện kích hoạt freeze

- Control plane SLO burn vượt ngưỡng.
- Provider API lỗi/rate limit diện rộng.
- Catalog/policy state không nhất quán.
- Deployment controller không reconcile.
- Telemetry không đủ tin cậy để xác minh rollout.
- Có nguy cơ config/secret rotation làm nhiều workload đồng thời lỗi.

### 12.2. Điều kiện gỡ freeze

- Dependency phục hồi và ổn định qua verification window.
- Queue backlog được drain có kiểm soát.
- Workflow trạng thái partial được reconcile.
- Deployment/runtime SLI ổn định.
- Secrets/certificates còn trong hạn.
- Owner và incident commander xác nhận có thể tiếp tục change.

## 13. Emergency change và break-glass

Một outage control plane có thể xảy ra đúng lúc cần rollback hoặc revoke credential. Đường emergency phải được chuẩn bị trước, không phát minh trong incident.

Một emergency path cần:
- Strong authentication và actor identity.
- Scope rõ theo service/environment/resource.
- Allowlist operation, không cấp admin rộng mặc định.
- Approval hoặc dual control theo mức rủi ro.
- Short-lived authorization và expiry.
- Immutable audit trail.
- Idempotency và precondition checks.
- Post-action verification và review.

Ví dụ action:
- Rollback deployment về digest đã biết.
- Disable một feature flag an toàn đã được pre-authorize.
- Revoke credential bị compromise.
- Scale một workload trong phạm vi capacity reserve.
- Tạm chuyển traffic khỏi region lỗi.

Không cho phép sửa tùy ý production config hoặc chạy shell admin trên mọi cluster chỉ vì portal unavailable. Emergency access cần được diễn tập và có owner chịu trách nhiệm.

## 14. SLI/SLO riêng cho change plane và serving plane

Tách SLI giúp tổ chức biết năng lực nào suy giảm và ai phải hành động.

| SLI/SLO | Đối tượng đo | Ví dụ |
|---|---|---|
| IDP portal availability | Portal/API đọc và thao tác cơ bản | Request hợp lệ nhận response |
| Provisioning completion | Resource requests đạt READY trong deadline | 99% trong 15 phút |
| Deployment completion | Rollout đạt desired version trong deadline | 99,5% trong 10 phút |
| Change API latency | Request acceptance latency | p95 dưới 500 ms |
| Workflow queue age | Thời gian chờ trước execution | p95 dưới 2 phút |
| Runtime serving availability | Request user-facing thành công | 99,95% theo service SLO |
| Runtime latency | Request duration | p95/p99 theo endpoint |
| Control-plane isolation | Serving SLI trong các bài test control-plane outage | Không vi phạm runtime objective trong test window |
| Credential continuity | Workload credential/certificate còn hiệu lực | Tỷ lệ workload có credential trước expiry |
| Recovery readiness | Rollback/emergency action hoàn tất | Outcome được xác minh trong deadline |

Các con số chỉ minh họa. SLO của change plane không được gộp với SLO serving. Một outage khiến developer không deploy được cần được ghi nhận dù ứng dụng hiện tại vẫn phục vụ tốt; một serving outage vẫn cần được ghi nhận dù portal và deployment API healthy.

### 14.1. SLI về serving trong control-plane outage

Có thể định nghĩa một resilience objective riêng:
- Trong một fault-injection window có control-plane dependency bị ngắt.
- Workload test đang healthy trước khi thử nghiệm.
- Runtime dependencies được giữ trong điều kiện đã công bố.
- Đo request success, latency, auth behavior và error rate.
- Ghi nhận các thao tác runtime bị ảnh hưởng như restart, scale-out hoặc cert rotation.

Đây là kiểm thử resilience, không nên suy rộng thành bảo đảm mọi outage production.

### 14.2. Availability của change workflow

Với async workflow, đo request hợp lệ được hoàn tất trong deadline, bao gồm queue/provider/reconciliation. Nếu workflow được nhận nhưng bị treo vô hạn, API acceptance SLI vẫn đẹp nhưng developer journey thất bại. Cần theo dõi terminal outcomes và oldest pending age.

## 15. Failure scenarios: control plane down nhưng workload còn chạy

| Sự cố | Change capability | Existing serving | Rủi ro tiếp theo |
|---|---|---|---|
| IDP portal outage | Không tạo/update qua UI | Thường không ảnh hưởng | Developer không thể quản trị |
| Service catalog outage | Không đăng ký/lookup metadata mới | Có thể tiếp tục | Alert routing/config changes bị chậm |
| Git provider outage | Không tạo repo/commit/build mới | Artifact đã deploy vẫn chạy | Không thể phát release mới |
| CI runner outage | Build/deploy bị chặn | Version hiện tại tiếp tục | Fix/rollback qua pipeline bị chậm |
| Kubernetes API outage | Không schedule/reconcile bình thường | Pods hiện tại có thể tiếp tục | Node loss/scale-out không phục hồi |
| Cloud provider API outage | Provisioning/resource changes lỗi | Resource hiện có thường tiếp tục | Failover/scale/resource replacement |
| Secret manager outage | Cấp/rotate secret bị chặn | Credential đã phân phối còn hạn | Expiry/revocation window |
| Identity provider outage | Login/admin actions lỗi | Token hiện hành có thể được verify local | Token refresh và new session |
| Policy engine outage | Change authorization có thể bị chặn | Runtime phụ thuộc cache/local PDP | Revocation freshness |
| Observability backend outage | Dashboard/query degraded | Serving không nên bị block | Blind spot, alert confidence |
| DNS control/update outage | Thay record khó thực hiện | Cached/active connections có thể còn | TTL hết, connection mới fail |
| Certificate authority outage | Issue/renew không được | Cert hiện tại còn hiệu lực | TLS fail khi cert hết hạn |

Từ bảng có thể thấy outage không phải lúc nào cũng làm serving hỏng ngay. Nó có thể tạo **deferred failure**: hệ thống vẫn chạy nhưng khả năng thay thế pod, scale, rotate credential hoặc cập nhật route đã mất. Reliability review phải đánh giá cả thời điểm outage bắt đầu và thời gian chịu đựng còn lại.

## 16. Runtime continuity và deferred failure

Một workload có thể tiếp tục phục vụ trong một thời gian nhờ cache và state hiện có. Nhưng cần biết những giới hạn đó.

### 16.1. Deferred failure timeline

Ví dụ control plane outage lúc 10:00:
- 10:00: IDP/API không truy cập được; workload đang chạy vẫn phục vụ.
- 10:10: rollout mới và scale-out bị chặn.
- 11:00: token workload bắt đầu cần refresh.
- 12:00: certificate một nhóm workload gần hết hạn.
- 13:00: một node lỗi; pods không thể schedule sang node khác.
- 14:00: capacity giảm, latency tăng và serving SLO bị ảnh hưởng.

Đây là timeline giả định. Nó minh họa rằng **continuity có ngân sách thời gian**, không phải trạng thái vô hạn.

### 16.2. Runtime dependency budget

Mỗi dependency có thể có:
- Cache TTL.
- Credential expiry.
- Certificate expiry.
- Retry/backoff budget.
- Local queue capacity.
- Connection pool lifetime.
- DNS cache TTL.
- Maximum tolerated control-plane unavailability.

Hãy ghi các giá trị này trong service reliability profile và cảnh báo trước khi một dependency tiến gần giới hạn.

### 16.3. Không cache mọi thứ vô hạn

Cache lâu hơn có thể giúp availability nhưng cũng giữ policy cũ, secret đã revoke hoặc route không còn an toàn. Chọn behavior theo dữ liệu:
- Config ít nhạy cảm: có thể dùng last-known-good có TTL.
- Feature flag có thể gây mất an toàn: có fallback cụ thể.
- Authorization: cache theo policy và revocation contract.
- Secret: TTL ngắn phù hợp, rotation/overlap.
- Certificates: renewal trước hạn và monitor expiry.
- Tenant isolation: fail closed khi không thể xác minh scope theo policy.

## 17. Queue, retry và circuit breaker giữa control plane với runtime

Một control plane có thể gửi config/deployment commands tới nhiều workloads. Khi runtime hoặc provider chậm, retry không giới hạn có thể làm outage lan rộng.

### 17.1. Queueing và backpressure

- Durable queue cho workflow thay đổi.
- Per-tenant/service concurrency limits.
- Bounded retry và exponential backoff với jitter.
- Dead-letter queue cho lỗi terminal.
- Expiry/deadline cho request cũ.
- Idempotency cho mọi action có side effect.
- Ưu tiên emergency recovery theo policy.
- Admission control khi dependency đang degraded.

### 17.2. Circuit breaker

Circuit breaker ngăn liên tục gọi dependency đang lỗi:
- Closed: request được phép đi qua.
- Open: tạm chặn call để tránh làm nặng outage.
- Half-open: thử một số request để xác minh recovery.

Không áp dụng breaker một cách mù quáng cho mọi request. Với provisioning, có thể trả QUEUED; với runtime payment database, có thể trả lỗi tạm thời hoặc fallback business-safe; với revocation, cần đường ưu tiên phù hợp.

### 17.3. Timeout theo từng boundary

Đặt timeout cho:
- Portal → API.
- API → policy/catalog.
- Workflow → provider.
- Runtime → database/queue.
- Runtime → identity/secret dependency nếu có.

Timeout phải nhỏ hơn deadline của journey và phù hợp với retry budget. Không retry một request side-effect nếu không có idempotency hoặc không biết provider đã thực hiện hay chưa.

## 18. Readiness, liveness và startup behavior

Health probes có thể vô tình tạo coupling giữa runtime và control plane.

- **Liveness:** process còn sống và có thể tự tiến triển; không nên fail chỉ vì IDP portal không phản hồi.
- **Readiness:** instance có thể nhận traffic an toàn; có thể xét dependency runtime thực sự cần thiết.
- **Startup:** ứng dụng đã hoàn thành khởi tạo cần thiết; không chờ các control-plane optional không cần cho serving.
- **Dependency health:** theo dõi riêng database, queue, identity, secrets và policy.
- **Degraded readiness:** nếu một feature optional lỗi, có thể giữ readiness cho phần traffic còn an toàn hoặc route theo capability.

Nếu readiness probe gọi catalog API mỗi vài giây, catalog outage có thể làm mọi pod bị remove khỏi service. Probe cần phản ánh khả năng phục vụ thực tế, không phản ánh khả năng quản trị.

### 18.1. Startup trong control-plane outage

Một pod mới có thể cần config/secret ban đầu. Nếu không có bản config hợp lệ hoặc credential hợp lệ, không nên cho pod nhận traffic. Điều này khác với pod đã chạy và có state hợp lệ. Kiến trúc cần phân biệt:
- Existing instance continues.
- New instance starts with valid cached/leased bootstrap material.
- New instance cannot safely initialize.
- Old instance approaches expiry and needs refresh.

## 19. Observability khi control plane gặp outage

Nếu mọi logs/metrics/traces chỉ được gửi tới backend đang lỗi, người vận hành có thể mất bằng chứng đúng lúc cần nhất.

### 19.1. Telemetry không block request path

- Export bất đồng bộ.
- Queue có giới hạn.
- Retry bounded và backoff.
- Drop/sampling policy được công bố.
- Local buffering có dung lượng và TTL.
- Không để disk buffer đầy làm cạn node.
- Metric về exporter failures/queue age được gửi qua đường độc lập nếu có.
- Ghi rõ telemetry loss window và data freshness.

Không thể giữ telemetry vô hạn khi backend unavailable; phải có trade-off giữa memory/disk, data loss và runtime health.

### 19.2. Kênh giám sát độc lập

Có thể dùng:
- Synthetic probe bên ngoài.
- Platform control-plane health channel riêng.
- Node/cluster metrics qua hệ thống độc lập.
- Audit/log buffer riêng cho emergency actions.
- Provider status feed có xác minh.
- Runtime SLI từ client edge hoặc business reconciliation.

Các kênh này cần failure domain phù hợp. Nếu mọi check đều phụ thuộc cùng DNS, network hoặc cloud account, outage đó vẫn có thể làm mất mọi bằng chứng.

## 20. Change-plane observability và serving-plane observability

Dashboard nên tách hai vùng và có liên kết theo service, release và incident.

| Change plane | Serving plane |
|---|---|
| Portal/API availability | User-facing request availability |
| Request acceptance latency | Request latency p50/p95/p99 |
| Provision/deploy completion | Business operation success |
| Workflow queue age | Runtime queue/consumer health |
| Provider API errors | Runtime dependency errors |
| Rollout progress and failure | Current version serving and readiness |
| Policy/approval latency | Runtime authorization outcomes |
| Config rollout and drift | Active config version and freshness |
| Secret/cert issuance and rotation | Runtime credential/cert validity |
| Catalog reconciliation | Service discovery and runtime routing |

Một dashboard có thể cho thấy:
- Control plane: DEGRADED.
- Existing serving: HEALTHY.
- New deployments: PAUSED.
- Runtime credential expiry: 18 giờ còn lại.
- Scale-out capability: AT RISK.
- Rollback path: AVAILABLE/DEGRADED.

Đây là thông tin hành động được hơn một badge tổng thể “IDP red”.

## 21. Alerting và incident routing

Alert nên route theo capability đang hỏng:
- IDP portal/API → Developer Platform on-call.
- Workflow queue/orchestrator → workflow owner.
- Git/CI integration → integration owner.
- Kubernetes/cloud provider integration → provider/platform operations.
- Runtime serving SLI → service owner.
- Credential/certificate expiry → identity/security/runtime owner.
- Control-plane outage sắp vượt cache/lease budget → platform + affected service owners.

### 21.1. Cảnh báo trước deferred failure

Khi control plane down, alert không chỉ nói “API unavailable”. Cần cho biết:
- Bao nhiêu workload đang chạy với last-known-good config.
- Credentials/certificates nào sắp hết hạn.
- Node capacity và headroom còn bao nhiêu.
- Có bao nhiêu workflow đang queue và deadline gần nhất.
- Rollback/emergency capability nào còn hoạt động.
- Region/tenant/service nào chịu ảnh hưởng.

### 21.2. Runbook cho control-plane outage

1. Xác định control plane nào lỗi và failure domain.
2. Tạm dừng routine changes có nguy cơ tăng blast radius.
3. Xác nhận serving SLI độc lập và workload critical còn hoạt động.
4. Kiểm tra credential/cert/config expiry budget.
5. Kiểm tra node/cluster capacity và khả năng phục hồi.
6. Kiểm tra workflow queue, idempotency và partial resources.
7. Kích hoạt emergency path nếu cần, theo scope và audit.
8. Khôi phục dependency, drain queue có kiểm soát.
9. Reconcile desired state với actual state.
10. Xác minh serving và change SLO trước khi gỡ degraded mode.

## 22. Disaster recovery và recovery ordering

Không phải mọi control-plane component cần khôi phục cùng lúc. Hãy xác định thứ tự theo khả năng phục hồi workload và an toàn của thay đổi.

Một thứ tự minh họa:
1. Identity/security primitives và quyền emergency.
2. Network/DNS và storage cần thiết.
3. Kubernetes/cloud control plane hoặc provider connectivity.
4. Secret/certificate service và key management.
5. Runtime configuration distribution.
6. Catalog/policy/workflow services.
7. Git/CI/deployment integrations.
8. Portal, dashboard và developer-facing conveniences.
9. Queue reconciliation và routine changes.

Thứ tự thực tế phụ thuộc kiến trúc. Ví dụ, một platform có external secrets operator cần secret service trước khi schedule pod mới; một platform khác có thể khởi động workload từ local sealed secrets. Cần có dependency map và recovery runbook đã diễn tập.

### 22.1. Reconcile sau outage

Khi control plane phục hồi:
- Không phát lại mọi queued change cùng lúc.
- Kiểm tra request deadline và cancellation.
- Reconcile provider state trước khi retry.
- Kiểm tra resource tạo một phần.
- Phát hiện config drift và version skew.
- Ưu tiên workflow recovery/correctness.
- Giới hạn concurrency và provider rate.
- Xác minh serving SLI trong lúc drain backlog.

Một queue backlog lớn có thể tạo **recovery storm**: hàng nghìn workflow đồng thời gọi cloud/Git/Kubernetes APIs, khiến dependency vừa phục hồi lại outage lần nữa.

## 23. Kiểm thử khả năng tách biệt hai mặt phẳng

Đừng chỉ tắt portal rồi nhìn trang lỗi. Phải xác minh workload thực sự tiếp tục phục vụ và các giới hạn deferred failure.

### 23.1. Failure-injection matrix

| Fault injection | Kỳ vọng change plane | Kỳ vọng serving plane |
|---|---|---|
| IDP portal/API unavailable | Không tạo/update qua portal | Workload hiện tại tiếp tục |
| Catalog API unavailable | Read/write metadata degraded | Request path không gọi catalog trực tiếp |
| Git provider unavailable | Create repo/build bị chặn hoặc queue | Artifact đã deploy vẫn chạy |
| CI runner unavailable | Build/deploy không hoàn tất | Existing version vẫn serve |
| Kubernetes API unavailable | Rollout/scale/schedule bị ảnh hưởng | Pods hiện tại tiếp tục trong giới hạn node/runtime |
| Cloud provisioning API unavailable | Resource mới pending/failed rõ | Resource hiện tại tiếp tục |
| Secret manager unavailable | Rotation/issuance degraded | Credential hiện tại dùng đến giới hạn policy |
| Identity provider unavailable | Login/admin action degraded | Token validation local theo policy |
| Policy service unavailable | Change authorization fail safe | Runtime dùng local bundle/cache có TTL hoặc fail closed |
| Observability backend unavailable | Dashboard/log search degraded | Request path không bị block bởi exporter |
| DNS update/control unavailable | Change DNS bị chặn | Existing cached/active connections có thể tiếp tục |
| Certificate authority unavailable | Renew/issue bị ảnh hưởng | Existing cert còn hiệu lực đến expiry |
| Workflow worker stopped | Queue age tăng | Serving không phụ thuộc worker |
| Status projection/cache stale | Portal status cũ hoặc UNKNOWN | Workload không bị restart vì status UI |
| Node failure khi cluster API down | Không schedule replacement | Remaining replicas serve; capacity degrades |

### 23.2. Những phép đo bắt buộc

Trong mỗi test:
- Request success/error/latency từ client hoặc synthetic.
- Business outcome/reconciliation.
- Replica count và readiness.
- Node/zone distribution và capacity headroom.
- Runtime config version/freshness.
- Credential/certificate remaining lifetime.
- Queue age và partial workflow count.
- Change-plane API/workflow SLI.
- Alert routing và operator action.
- Recovery time và post-recovery consistency.

### 23.3. Fault injection an toàn

- Bắt đầu ở staging với workload sample.
- Giới hạn namespace/tenant/region.
- Có abort/rollback condition rõ.
- Không làm mất quyền emergency hoặc audit.
- Chọn duration dưới credential/cert expiry budget.
- Có người phụ trách và thông báo cho các nhóm liên quan.
- Không giả lập outage production nếu chưa có authorization và blast-radius plan.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi request gọi IDP/catalog | Control plane outage làm serving outage | Materialize runtime state cần thiết |
| Portal uptime đại diện platform reliability | Workflow và serving bị che | SLI riêng cho từng plane |
| Kubernetes API down được hiểu là pods lập tức chết | Chẩn đoán sai | Phân biệt API/scheduler/controller với node runtime |
| Pods đang chạy được hiểu là scale vẫn hoạt động | Deferred capacity failure | Reserve headroom, alert unschedulable |
| Cache config vô thời hạn | Policy/route cũ tiếp tục hiệu lực | TTL, version, revoke và last-known-good rules |
| Secret manager được gọi mỗi request | Runtime phụ thuộc secret control plane | Secure delivery và credential lifecycle |
| Cache authorization không có revocation semantics | Quyền đã thu hồi vẫn được dùng | TTL/epoch, bounded propagation, fail-safe |
| Certificate renewal chỉ thử khi gần hết hạn | Outage CA gây TLS failure | Renew sớm, overlap và expiry alerts |
| API trả 202 được coi workflow thành công | Resource chưa usable | Terminal outcome và reconciliation |
| Retry vô hạn khi provider down | Recovery storm | Backoff, jitter, budget, queue limit |
| Change freeze chặn cả emergency rollback | Tăng user impact | Routine freeze và controlled recovery path |
| Rollback chỉ có trên portal | Portal outage chặn recovery | Pre-tested authenticated emergency route |
| Telemetry export đồng bộ request | Backend outage làm latency/error tăng | Async bounded exporter |
| Queue backlog drain không giới hạn | Provider vừa phục hồi lại quá tải | Controlled replay/concurrency |
| Status cache cũ hiển thị healthy | Operator tin sai trạng thái | State age và UNKNOWN/STALE |
| Fail-open mọi policy khi PDP down | Security boundary bị phá | Per-action fallback semantics |
| Một SLO cho change và serving | Không thấy khả năng nào hỏng | Separate SLI/SLO and dashboards |
| Chỉ test portal outage | Không phát hiện token/cert/scale dependency | Test deferred failure timeline |

## 25. Checklist thiết kế change-plane isolation

Trước khi đưa một golden path hoặc service lên production, hãy xác nhận:

1. **Boundary:** control plane, cluster control plane và runtime/data plane được phân biệt?
2. **Request path:** request bình thường có gọi portal, catalog, Git hoặc workflow API không?
3. **Dependencies:** runtime dependency bắt buộc và optional được lập danh mục?
4. **Config:** có versioned last-known-good, validation, atomic update và TTL?
5. **Secrets:** issuance/delivery/use/rotation/revocation có lifecycle và outage budget?
6. **Certificates:** renew trước hạn, overlap và alert expiry?
7. **Authorization:** local decision/cache có tenant scope, policy epoch và fail behavior?
8. **Kubernetes:** hiểu hành vi pods, kubelet, scheduler, API, scaling và node failure?
9. **Artifacts:** image/config immutable và registry/cache availability phù hợp?
10. **Workflow:** durable state, idempotency, retry budget, deadline và reconciliation?
11. **Degradation:** read-only, queue, pause, serving continuity và user messaging?
12. **Change freeze:** routine change, emergency mitigation và break-glass được phân biệt?
13. **Observability:** serving SLI độc lập với control-plane SLI; exporter không block request?
14. **Capacity:** headroom đủ cho outage window và node/zone failure?
15. **Recovery:** dependency restore order, queue drain và drift reconciliation có runbook?
16. **Tests:** fault injection có kiểm tra cả serving, deferred failure và recovery?
17. **Ownership:** control-plane owner, runtime owner, dependency owner và incident commander rõ?
18. **Evidence:** có dashboard thể hiện change state, serving state, expiry budget và confidence?

### Bài tập thực hành: IDP control plane outage trong lúc production vẫn chạy

Một IDP cung cấp service catalog, provisioning API, Git/CI integration, Kubernetes deployment và secret manager. Lúc 10:00, IDP API, catalog và workflow orchestrator cùng mất kết nối trong 90 phút. Kubernetes API server cũng không truy cập được trong 20 phút đầu. Các pods billing-api hiện tại đang chạy và có traffic; certificate còn hạn 6 giờ, workload token còn hạn 45 phút, node headroom còn 20%. Một release khẩn cấp cần rollback trong thời gian outage.

Hãy thiết kế:

**A — Dependency map:** phân loại IDP control plane, Kubernetes control plane, node/runtime, identity, policy, secret, certificate, Git/CI và database theo request path hay change path.

**B — Continuity contract:** xác định workload hiện tại cần những gì để tiếp tục phục vụ; config/token/cert/cache có TTL bao lâu; hành vi khi hết hạn.

**C — Degraded mode:** quyết định portal read-only, provisioning queue, deployment pause, scale-out warning và các hành động vẫn được phép.

**D — Emergency rollback:** thiết kế authenticated recovery path có scope, approval, idempotency, audit, artifact digest và post-action verification.

**E — SLI/SLO:** định nghĩa change API/provision/deploy SLI riêng với runtime serving availability/latency; thêm resilience objective trong control-plane outage.

**F — Deferred failure:** lập timeline 0–90 phút cho token expiry, certificate renewal, node loss, scale-out và dependency outage; xác định cảnh báo sớm.

**G — Recovery:** thiết kế thứ tự khôi phục, queue drain, provider reconciliation, partial resource handling và change-freeze release.

**H — Testing:** lập ít nhất mười hai fault-injection/E2E tests cho portal, catalog, Git, CI, Kubernetes API, secrets, identity, policy, telemetry, certificate expiry, node loss và rollback.

Đầu ra cần có sơ đồ control/runtime plane, dependency matrix, runtime continuity contract, workflow state machine, change/serving SLI-SLO, degraded-mode policy, emergency runbook và test matrix. Đánh giá thành công khi **mất khả năng tạo thay đổi mới không tự động làm mất khả năng phục vụ hiện tại**, đồng thời các giới hạn về credential, policy, capacity và recovery vẫn được kiểm soát.

**Độ tin cậy nền tảng không chỉ là khả năng tạo và triển khai service; nó còn là khả năng giữ cho workload đang phục vụ tiếp tục hoạt động khi đường quản trị gặp sự cố.** Khi IDP tách control plane khỏi runtime path, phân phối config/credential có thời hạn, bảo vệ last-known-good state, giới hạn retry, có degraded mode và emergency recovery được kiểm thử, tổ chức có thể chấp nhận một số thao tác thay đổi tạm dừng mà không biến outage quản trị thành outage ứng dụng.

