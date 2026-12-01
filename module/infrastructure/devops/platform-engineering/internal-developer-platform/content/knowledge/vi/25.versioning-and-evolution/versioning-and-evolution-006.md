# Cập nhật hàng loạt cấu hình dùng chung mà vẫn giới hạn phạm vi ảnh hưởng

## 1. Vì sao cập nhật cấu hình dùng chung có thể gây sự cố diện rộng?

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để các workload hoạt động nhất quán, platform thường cung cấp cấu hình dùng chung như runtime profile, resource defaults, network policy, trust bundle, telemetry settings, deployment strategy, retry policy, autoscaling rules và policy bundle. Một thay đổi nhỏ trong các cấu hình này có thể ảnh hưởng hàng trăm service, nhiều cluster hoặc nhiều tenant cùng lúc.

Ví dụ, Platform Team thay default connection timeout từ 2 giây lên 10 giây cho tất cả HTTP workloads. Một số service có connection pool nhỏ sẽ giữ connection lâu hơn; retry và concurrency có thể tăng; database connection saturation xuất hiện. Hoặc một network policy mới chặn egress tới endpoint mà một nhóm service vẫn dùng. Cấu hình mới có thể hợp lệ về cú pháp và rollout thành công, nhưng behavior ở production bị thay đổi theo cách không mong muốn.

**Cập nhật hàng loạt config là một thay đổi có blast radius, cần được quản lý như một release.** Phải biết cấu hình nào thay đổi, áp dụng cho ai, ai sở hữu, phiên bản nào đang chạy, cách rollout theo cohort, tín hiệu nào cho phép đi tiếp và điều kiện nào buộc dừng hoặc phục hồi.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân loại cấu hình dùng chung và xác định source of truth.
2. Xây inventory workload, dependency và owner để ước lượng blast radius.
3. Thiết kế selector/cohort chính xác, có snapshot membership và exclusion.
4. Version hóa config bundle, schema, defaults và references.
5. Validate, preview và đánh giá tác động trước khi apply.
6. Rollout theo wave/canary với rate limit, health gates và stop conditions.
7. Kiểm soát propagation, reload/restart, drift và reconciliation.
8. Thiết kế rollback/roll-forward, audit và emergency controls.

## 2. Cấu hình dùng chung trong IDP gồm những loại nào?

Không phải mọi config đều có cùng semantics hoặc cách triển khai. Phân loại trước giúp chọn validation và rollout strategy đúng.

| Nhóm cấu hình | Ví dụ | Phạm vi ảnh hưởng thường gặp |
| --- | --- | --- |
| Runtime profile | CPU/memory defaults, probes, termination grace period | Workload sử dụng profile |
| Deployment defaults | Surge, max unavailable, rollout timeout | Deployment/controller |
| Network | Egress allowlist, DNS, gateway route, mesh policy | Namespace, cluster, service |
| Identity/trust | CA bundle, issuer, audience, workload identity | Client/server và workload bindings |
| Security policy | Admission rules, image verification, pod security | Create/update/runtime admission |
| Observability | Collector endpoint, sampling, log format, metric labels | Instrumentation và telemetry pipeline |
| Resilience | Timeout, retry, circuit breaker, concurrency | Request paths và dependencies |
| Scaling/capacity | HPA defaults, queue concurrency, node pool class | Scheduler, provider và downstream systems |
| Storage | Storage class, mount options, backup policy | Stateful workloads và dữ liệu |
| Feature flags | Rollout cohort, feature behavior, kill switch | Application behavior |
| Build/template | Base image reference, CI defaults, generated manifests | Project mới và repository migration |
| Provider integration | Region mapping, quota class, adapter options | Provisioning operations |

Cùng một field có thể được sở hữu ở nhiều tầng. Ví dụ app team khai báo retry policy cho một dependency; platform đặt giới hạn retry tối đa để bảo vệ hệ thống dùng chung. Effective config phải thể hiện cả giá trị app yêu cầu lẫn guardrail platform áp dụng.

### Phân biệt cấu hình và secret

Secret value cần được quản lý qua secret manager hoặc identity provider. Config chỉ nên chứa reference, version hoặc binding cần thiết. Không đưa credential vào config bundle, diff, audit log hay preview output.

## 3. Phân biệt global default, profile, tenant override và workload config

Một mô hình nhiều tầng giúp platform giữ chuẩn chung mà vẫn cho phép khác biệt hợp lệ.

| Tầng | Ví dụ | Owner | Quy tắc |
| --- | --- | --- | --- |
| Global platform default | Default termination grace | Runtime Platform | Áp dụng khi không có override hợp lệ |
| Capability/profile | http-standard@4 | Runtime Platform | Versioned, tested, supported |
| Tenant/team policy | Quota, approved region | Platform/Tenant Ops | Scope theo tenant và governance |
| Service/workload config | Replica target, timeout | Service Owner | Trong giới hạn profile/policy |
| Environment overlay | Production resource floor | Service + Platform | Khác biệt có kiểm soát theo environment |
| Emergency override | Temporary deny/allow rule | Incident/Security authority | Có owner, expiry và audit |

Không nên để nhiều tầng cùng ghi cùng một field mà không có precedence rule. Nếu global default đặt timeout 5 giây, profile đặt 3 giây, app đặt 8 giây và policy giới hạn 6 giây, hệ thống phải xác định effective value là bao nhiêu và giải thích vì sao.

### Effective configuration

Một config resolver có thể tính effective config từ:
1. Platform defaults.
2. Profile version đã pin.
3. Tenant/environment overlay.
4. Workload intent.
5. Mandatory policy constraints.

Resolver cần trả về value cuối cùng, nguồn của từng field, rule đã áp dụng và lý do override bị từ chối. Không dùng thứ tự merge ngầm khiến developer không thể giải thích behavior.

## 4. Source of truth và ownership cho mỗi cấu hình

Trước khi thay đổi hàng loạt, cần biết nơi nào có quyền quyết định.

| Cấu hình | Source of truth đề xuất | Owner |
| --- | --- | --- |
| Runtime profile definition | Platform config registry/Git | Runtime Platform |
| Workload intent | Git hoặc self-service API theo team policy | Service Owner |
| Tenant quota | Tenant registry/policy service | Platform/Tenant Ops |
| Admission policy | Policy-as-code repository | Security/Platform |
| Secret value | Secret manager | Secret owner |
| Secret reference/version | Workload spec | Service Owner |
| Network baseline | Network policy repository/controller | Network Platform |
| Feature flag state | Flag service | Application/Product Owner |
| Observed config revision | Controller/runtime inventory | Platform controller |

Một cấu hình có thể được render ở nhiều nơi, nhưng chỉ một authority được phép sửa canonical value. Generated manifests, cached portal views và runtime projections là bản sao cần có source revision.

### Không dùng “last write wins” làm ownership model

Nếu hai hệ thống cùng ghi một config, timestamp mới nhất không chứng minh thay đổi có thẩm quyền. Dùng owner, expected revision, approval và conflict detection. Khi có conflict, đưa operation vào `CONFLICT` hoặc `REVIEW_REQUIRED`, không âm thầm ghi đè.

## 5. Inventory trước khi cập nhật

Không thể giới hạn blast radius nếu không biết config đang được dùng ở đâu.

### Nguồn inventory

- Service catalog: service, owner, criticality, environment và dependency graph.
- Runtime inventory: observed profile/config revision, cluster, namespace và provider.
- GitOps/deployment state: declared config và source revision.
- Config registry: profile consumers và version pins.
- Policy engine: bindings, exemptions và evaluation results.
- Telemetry: request paths, network destinations, feature usage.
- Job/queue inventory: worker concurrency, schedules và retry behavior.
- Provider inventory: region, quota, resource class và capabilities.

### Consumer inventory record

~~~yaml
apiVersion: idp.example/v1
kind: ConfigConsumer
metadata:
  consumerRef: component:default/orders-api
spec:
  ownerRef: group:default/team-checkout
  environment: production
  clusterRef: cluster:prod-a
  configRef: http-standard
  currentVersion: "3.2.0"
  criticality: high
  dependencies:
    - resource: database/orders-primary
    - component: inventory-api
  observedAt: "2026-12-01T10:00:00Z"
~~~

Schema minh họa. Inventory cần giữ declared version và observed version riêng. Workload khai profile 3.2 nhưng controller đang áp 3.1 có thể là drift cần xử lý trước change.

### Xác định orphan consumers

Một workload không có owner rõ ràng không nên tự động nằm trong cohort đại trà. Đưa vào orphan review, xác định owner hoặc decommission trước khi áp config có rủi ro.

## 6. Ước lượng blast radius

Blast radius không chỉ là số workload. Cần xem criticality, dependency fan-out, topology, data path và khả năng phục hồi.

### Các chiều đánh giá

- **Count:** số service, pod, tenant, cluster và region.
- **Criticality:** payment, identity, customer-facing, internal batch.
- **Dependency fan-out:** số service downstream hoặc shared dependencies.
- **Topology:** zone, cluster, provider, network segment.
- **Behavior:** reload, restart, reconnect, reschedule hay data migration.
- **Reversibility:** config có thể revert tức thời hay có side effects?
- **Observability:** có metric/trace theo config revision không?
- **Recovery:** rollback time, capacity và operator availability.

### Blast radius matrix

| Mức | Phạm vi | Cách rollout gợi ý |
| --- | --- | --- |
| Low | Dev/test, một service, không stateful | Direct apply sau validation |
| Medium | Một team hoặc một nhóm service ít criticality | Canary theo service, sau đó team wave |
| High | Nhiều team, production, shared dependency | Canary nhỏ, wave theo cluster/tenant, approval |
| Critical | Identity, network baseline, security enforcement, storage | Dedicated change, staged cohort, incident-ready rollback |

Đừng chỉ dùng tỷ lệ phần trăm. Một canary 1% có thể chứa toàn bộ payment service nếu selector sai. Cohort phải được đánh giá theo cả count và criticality.

## 7. Selector và cohort phải chính xác, ổn định

Selector xác định workload nào nhận config. Một selector quá rộng là nguyên nhân phổ biến gây rollout ngoài dự kiến.

### Thuộc tính của selector tốt

- Dựa trên stable identity hoặc governed labels.
- Có namespace/tenant/environment rõ.
- Có owner và criticality.
- Có explicit include/exclude.
- Có thể preview ra danh sách cụ thể.
- Có snapshot/revision để membership không đổi bất ngờ giữa các wave.
- Có giới hạn số lượng và vùng.
- Có policy ngăn chọn workload ngoài quyền.

### Ví dụ selector

~~~yaml
target:
  environments:
    - staging
  clusters:
    - cluster:staging-a
  labels:
    runtimeFamily: http
    profileChannel: standard
  include:
    - component:default/catalog-api
    - component:default/search-api
  exclude:
    - component:default/payment-api
  maxConsumers: 25
~~~

Selector này chỉ là minh họa. Trong production, cần xác thực label do hệ thống có thẩm quyền quản lý, không cho người dùng tự gắn label để lách scope.

### Snapshot membership

Khi change được approve, lưu danh sách consumer refs và inventory revision. Nếu một service mới được tạo sau đó, nó không tự động bị thêm vào wave đang chạy trừ khi policy yêu cầu rõ. Điều này giúp biết chính xác change đã tác động lên ai.

## 8. Không nhắm mục tiêu bằng wildcard thiếu kiểm soát

Các pattern như `all`, `*`, “mọi namespace” rất dễ gây blast radius quá lớn.

### Guardrails

- Yêu cầu explicit confirmation cho selector rộng.
- Đặt `maxConsumers`, `maxClusters` và `maxRegions`.
- Chặn target production critical nếu không có approval bổ sung.
- Bắt buộc preview trước apply.
- Yêu cầu ít nhất một exclusion review cho nhóm critical.
- Từ chối selector có label không được quản lý.
- Revalidate membership ngay trước mỗi wave.
- Ghi lý do khi selector mở rộng so với snapshot.

Nếu mục tiêu thật sự là toàn bộ fleet, vẫn cần chia thành waves. “All at once” chỉ nên dùng cho thay đổi đã được chứng minh là safe, có propagation semantics rõ và có recovery capacity tương ứng.

## 9. Version hóa config bundle bất biến

Không sửa nội dung của một version đã phát hành. Mỗi config bundle nên có version và digest để mọi consumer biết chính xác điều gì được áp dụng.

### Bundle metadata

- Config ID và semantic version.
- Immutable content digest.
- Schema version.
- Owner.
- Supported runtime/provider matrix.
- Defaults và constraints.
- Dependency references.
- Release notes.
- Validation evidence.
- Lifecycle/support status.

### Manifest minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ConfigBundle
metadata:
  name: http-standard
  version: 4.0.0
  ownerRef: group:default/runtime-platform
spec:
  schemaVersion: http-runtime/v3
  defaults:
    terminationGraceSeconds: 60
    requestTimeoutSeconds: 5
    maxUnavailable: 1
  constraints:
    maxRequestTimeoutSeconds: 30
    supportedWorkloads:
      - http
  compatibility:
    kubernetes: ">=1.30 <1.33"
  digest: sha256:CONFIG_BUNDLE_DIGEST
~~~

Đây là schema minh họa. Registry phải tính digest trên canonical content và từ chối thay đổi payload nếu version/digest đã được publish.

### Tránh alias động cho production

Tham chiếu `latest` hoặc `stable` có thể làm workload đổi behavior khi resolver cập nhật alias. Production nên pin version hoặc ghi resolved digest trong operation/release record. Nếu dùng channel động, cần thông báo, approval và semantics promotion rõ.

## 10. Schema evolution và validation cấu hình

Một config bundle có schema. Thay schema cần xem compatibility của consumer và controller.

### Validation layers

1. Syntax: YAML/JSON parse.
2. Schema: type, required fields, enum, format.
3. Semantic: range, unit, mutually exclusive fields.
4. Policy: security, tenancy, region, quota.
5. Capability: provider/runtime có hỗ trợ field không.
6. Dependency: config refs và version constraints tồn tại.
7. Behavior: representative workload test.

### Ví dụ validation

~~~yaml
requestTimeoutSeconds: 5
retry:
  maxAttempts: 2
  backoffSeconds: 1
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
~~~

Validation cần kiểm tra timeout/retry tổng hợp không vượt deadline downstream, resource nằm trong quota, và đơn vị đo hợp lệ. Một config đúng schema vẫn có thể tạo retry storm hoặc cost tăng mạnh.

### Unknown fields

Controller strict có thể reject field mới từ producer; controller permissive có thể âm thầm bỏ qua field. Contract phải chọn rõ. Với field có ảnh hưởng security hoặc behavior, fail closed và trả reason code tốt hơn silent ignore.

## 11. Defaults là một phần của contract

Đổi default có thể thay behavior mà không có diff trong repository của consumer.

Ví dụ:
- Default replicas từ 2 lên 3 làm tăng capacity/cost.
- Default retry từ 1 lên 5 làm tăng load downstream.
- Default ingress exposure đổi từ internal sang public tạo security impact.
- Default termination grace giảm có thể làm mất request/job đang xử lý.

### Quản lý default

- Version hóa default cùng profile.
- Hiển thị old/new values trong diff.
- Ghi effective value và source.
- Không thay default production đã pin âm thầm.
- Có migration plan cho default có breaking behavior.
- Test workloads dùng implicit value.
- Cung cấp explicit opt-in hoặc version bump khi cần.

## 12. Secret và certificate reference trong config rollout

Secret rotation có semantics khác config thuần vì version mới có thể làm client/server mất khả năng xác thực.

### Nguyên tắc

- Config bundle chỉ chứa secret reference/version, không chứa secret value.
- Cấp secret/certificate mới trước khi chuyển consumer.
- Hỗ trợ overlap old/new trust khi an toàn.
- Chuyển theo cohort và theo dõi auth failure.
- Đảm bảo process có thể reload/reconnect.
- Revoke secret cũ sau khi xác nhận consumer đã chuyển.
- Với compromise, Security có thể yêu cầu revoke khẩn cấp và chấp nhận disruption có kiểm soát.

### Không ghi secret vào diff/audit

Preview chỉ nên cho biết reference đổi từ version A sang B, không hiển thị credential. Audit lưu actor, secret reference, operation ID và thời điểm; không lưu secret payload.

## 13. Dry-run và impact preview trước khi apply

Một thay đổi hàng loạt cần tạo plan có thể review trước khi thực thi.

### Preview nên hiển thị

- Config version/digest hiện tại và target.
- Selector và snapshot membership.
- Số workload theo owner, environment, cluster, criticality.
- Include/exclude và consumer không resolve được.
- Field-level diff và effective values.
- Policy/capability validation.
- Restart/reload requirement.
- Expected resource/cost impact.
- Dependency và downstream risk.
- Wave plan, rate limit và duration estimate.
- Rollback support và known limitations.

### Ví dụ diff

~~~text
http-standard@3.2.0 -> http-standard@4.0.0

terminationGraceSeconds: 30 -> 60
requestTimeoutSeconds: 10 -> 5
maxUnavailable: 2 -> 1
retry.maxAttempts: 3 -> 2

Affected consumers: 42
Production: 18
Staging: 12
Development: 12
Requires restart: 18
Dynamic reload: 24
Blocked by policy: 0
Unknown owner: 0
~~~

Số liệu minh họa. Preview cần ghi inventory revision và thời điểm lấy dữ liệu. Nếu membership thay đổi trước apply, plan phải được revalidated.

## 14. Risk review và approval theo blast radius

Approval nên tương ứng với risk và quyền sở hữu.

| Change | Approval gợi ý |
| --- | --- |
| Dev-only config, scope một service | Service Owner |
| Team-wide profile update | Team Owner + Platform Owner |
| Production config cho nhiều team | Platform Change Owner + affected service representatives |
| Network/identity/security baseline | Domain Platform + Security |
| Secret/certificate rotation | Identity/Security Owner |
| Global default change | Platform Product Owner + risk approver |
| Emergency enforcement | Incident/Security authority |

Reviewer cần thấy diff, target list, exclusions, test evidence, rollout plan, stop conditions và recovery. Một nút approve không thay việc kiểm tra tác động.

### Separation of duties

Người tạo config không nhất thiết là người duyệt rollout production. Với change critical, tách author, approver và executor hoặc ghi rõ emergency authority.

## 15. Rollout theo wave thay vì cập nhật toàn bộ cùng lúc

Wave chia fleet thành các nhóm có thể kiểm soát. Mỗi wave chỉ bắt đầu khi wave trước đạt health gates.

~~~mermaid
flowchart TD
    A[Build immutable config bundle] --> B[Validate and preview]
    B --> C[Approve target snapshot]
    C --> D[Wave 0: sandbox]
    D --> E[Wave 1: internal canary]
    E --> F{Health gates pass?}
    F -->|Yes| G[Wave 2: low-risk production]
    F -->|No| H[Pause and investigate]
    G --> I{Health gates pass?}
    I -->|Yes| J[Wave 3: critical cohorts]
    I -->|No| H
    J --> K[Verify fleet convergence]
    K --> L[Close change]
~~~

### Ví dụ wave plan

| Wave | Cohort | Mục tiêu |
| --- | --- | --- |
| 0 | Sandbox/synthetic workloads | Kiểm tra schema, controller và basic behavior |
| 1 | Internal services, low traffic | Quan sát propagation và reload |
| 2 | Một team/cluster hoặc 5% workload | Xác nhận tác động production có giới hạn |
| 3 | Các team/region tiếp theo | Mở rộng theo dependency và capacity |
| 4 | Critical services | Chỉ sau khi evidence và owner sign-off đạt |

Không có tỷ lệ wave cố định. Với một cluster có ít workload, có thể chọn 1-2 service cụ thể. Với fleet lớn, có thể chọn theo zone, tenant hoặc provider. Cohort phải đủ nhỏ để recovery trong error budget.

## 16. Canary phải đại diện cho failure mode

Canary không chỉ là một workload bất kỳ. Chọn service đại diện cho các cách config được sử dụng.

### Canary selection

- Một stateless HTTP service.
- Một worker tiêu thụ queue.
- Một service có long-lived connection.
- Một workload có dependency/database quan trọng.
- Một service dùng custom override.
- Một workload ở provider/region khác nếu semantics khác.

Không đưa toàn bộ canary vào cùng một team hoặc cùng một node pool nếu mục tiêu là kiểm tra khác biệt topology. Nhưng tránh chọn service quá quan trọng nếu chưa có recovery plan.

### Canary success criteria

- Config observed revision khớp target.
- Readiness và restart behavior đúng.
- Error/latency không vượt threshold.
- Dependency saturation không tăng bất thường.
- Queue lag/job completion bình thường.
- Policy/auth/network không bị deny ngoài dự kiến.
- Cost/resource consumption trong giới hạn.
- Owner xác nhận behavior nghiệp vụ.

## 17. Rate limit và concurrency để tránh thundering herd

Một config update có thể khiến hàng trăm controller reconcile, pod restart, client reconnect hoặc cache refresh cùng lúc.

### Giới hạn propagation

- Max operations per minute.
- Max concurrent workloads.
- Max restarts per cluster/zone.
- Delay/jitter giữa consumer.
- Per-provider API rate limits.
- Queue backpressure.
- Retry with exponential backoff and jitter.
- Circuit breaker khi error rate tăng.
- Capacity headroom cho surge.

### Ví dụ rollout budget

~~~yaml
rollout:
  maxConcurrentConsumers: 5
  maxRestartsPerCluster: 2
  minDelayBetweenWavesSeconds: 300
  maxOperationsPerMinute: 20
  pauseOnErrorRatePercent: 2
  pauseOnUnknownStatus: true
~~~

Thông số chỉ minh họa. Phải tính theo capacity và SLO thực tế. Không để retry tự động bỏ qua pause state do operator đặt.

## 18. Propagation và consistency model

Sau khi config được publish, không phải mọi workload nhận cùng lúc. Cần định nghĩa propagation semantics.

### Các trạng thái

- `PUBLISHED`: bundle đã được registry chấp nhận.
- `RESOLVED`: target config đã được chọn cho consumer.
- `APPLYING`: controller đang áp dụng.
- `OBSERVED`: runtime/provider đã phản ánh target revision.
- `VERIFIED`: health gates và postconditions đạt.
- `BLOCKED`: policy/capability/dependency không cho apply.
- `DRIFTED`: observed state khác desired state ngoài khoảng convergence cho phép.
- `FAILED`: apply thất bại và cần recovery.

### Desired vs observed config

Portal không nên hiển thị “updated” ngay sau khi API nhận request. Cần phân biệt desired revision với observed revision và last successful verification. Một controller có thể đã ghi desired state nhưng provider chưa áp dụng.

### Eventual consistency

Nếu config controller reconcile theo chu kỳ, tài liệu phải nêu convergence SLO. Với security revocation, eventual consistency chậm có thể không chấp nhận được; cần enforcement path phù hợp. Với description/tag metadata, vài phút propagation có thể chấp nhận.

## 19. Dynamic reload hay restart?

Một số config có thể reload mà không restart; một số thay đổi cần restart hoặc rollout lại.

| Loại thay đổi | Cách áp dụng thường gặp | Rủi ro |
| --- | --- | --- |
| Log level | Dynamic reload | Telemetry volume tăng đột ngột |
| Feature flag | Poll/stream update | Cohort behavior khác nhau |
| CA trust bundle | Reload trust store/reconnect | Connection cũ còn dùng trust cũ |
| Connection pool | Recreate pool | Connection spike |
| Environment variable | Process restart | Downtime và surge |
| Runtime resource request | Pod replacement/reschedule | Capacity shortage |
| Network policy | Dataplane reconcile | Connection reset/blocked traffic |
| Storage mount option | Có thể cần remount/recreate | I/O disruption |
| Admission policy | Enforcement ngay với create/update | Deploy bị deny |

### Quyết định phải có trong config schema

Mỗi field nên mô tả:
- Dynamic/restart-required.
- Atomicity semantics.
- Propagation target.
- Maximum convergence time.
- Whether old/new values can coexist.
- Health check after apply.
- Rollback behavior.

Không giả định file config được cập nhật đồng nghĩa process đã đọc giá trị mới.

## 20. Atomic config update và safe reload

Ứng dụng đọc file config trong lúc file đang được ghi có thể thấy nội dung một phần.

### Pattern an toàn

1. Render config mới vào file tạm.
2. Validate syntax/semantics.
3. Set permissions/ownership đúng.
4. Flush/fsync nếu yêu cầu durability.
5. Atomic rename/symlink switch.
6. Notify process reload.
7. Process parse toàn bộ config vào memory.
8. Chỉ swap active config nếu parse và validation thành công.
9. Emit observed revision.
10. Nếu fail, giữ config cũ và báo reason.

### Process reload

App nên hỗ trợ:
- Validate-before-activate.
- Atomic in-memory swap.
- Request draining nếu pool/client phải đổi.
- Metric/log cho active config digest.
- Fallback config khi reload fail.
- Không expose secret trong error.

Controller cần biết ứng dụng thực sự active revision nào, không chỉ file trên disk có revision mới.

## 21. Restart strategy và disruption budget

Khi config yêu cầu restart, rollout phải tính capacity và availability.

### Kiểm tra

- Replicas và topology spread.
- PodDisruptionBudget/availability budget.
- Startup/readiness/liveness behavior.
- Surge capacity và node headroom.
- Long-running request/worker drain.
- Stateful leader/quorum.
- Connection pool warm-up.
- Autoscaler response.
- Zone/region failure domain.

### Stateful workloads

Không restart nhiều replica cùng lúc nếu cần quorum. Dùng ordered rollout và verify replication/leader state giữa từng bước. Với worker, stop intake, drain in-flight work và ack/nack theo contract. Với scheduled job, không khởi chạy duplicate run trong lúc rollout.

## 22. Health gates và stop conditions

Rollout controller cần biết khi nào dừng. Threshold phải được định nghĩa trước, không điều chỉnh sau khi đã thấy lỗi để cố tiếp tục.

### Health signals

- Error rate theo service/revision/config digest.
- p95/p99 latency.
- Saturation CPU/memory/thread/connection.
- Restart/OOM/CrashLoop.
- Readiness failure và time-to-ready.
- Queue lag, retry, DLQ và job deadline.
- DNS/network/TLS/auth failure.
- Database/provider saturation.
- Policy deny và admission errors.
- Business transaction success.
- Config convergence and drift.
- Telemetry freshness.

### Stop conditions

- Error budget burn vượt ngưỡng.
- Canary health unknown/stale.
- Restart count tăng bất thường.
- Dependency saturation vượt limit.
- Observed config revision không converge trong deadline.
- Policy denies vượt baseline.
- Data/business invariant fail.
- Provider rate limit hoặc API errors kéo dài.
- Owner/on-call không xác nhận critical cohort.

Khi health signal mất, state nên là `UNKNOWN`/`PAUSED`, không coi như pass.

## 23. Rollback và roll-forward cho config

Rollback config chỉ an toàn khi old config còn hợp lệ với code/runtime/data hiện tại.

### Recovery matrix

| Tình huống | Recovery |
| --- | --- |
| Config mới chưa apply | Hủy operation, giữ current revision |
| Một phần cohort đã apply | Pause, rollback cohort thành công nếu tương thích |
| Dynamic reload gây lỗi | Restore previous bundle, verify active digest |
| Restart rollout gây outage | Stop wave, recover capacity, roll back theo cohort |
| Schema đã đổi không tương thích | Roll-forward hoặc migrate code/config; không chỉ revert file |
| Secret cũ đã revoke | Không restore secret compromised; issue credential mới |
| Policy mới tạo security exposure | Apply emergency policy correction, giữ audit |
| Network rule làm mất kết nối | Recovery path qua management plane/break-glass đã kiểm soát |

### Rollback plan

- Previous immutable config digest.
- Target consumer snapshot.
- Which cohorts already changed.
- Whether old config works with current app version.
- Provider/runtime compatibility.
- Revert rate and concurrency limits.
- Stop conditions and decision owner.
- Verification and post-recovery observation.

Không dùng alias `previous` nếu alias có thể bị thay đổi. Lưu digest chính xác.

## 24. Rollback có thể tạo side effects

Một số config update không thể chỉ đổi file về bản cũ:
- Retry tăng có thể đã tạo duplicate requests.
- Network policy có thể làm connection mất và client retry.
- Secret rotation có thể đã revoke credential cũ.
- Storage policy có thể đã chuyển dữ liệu.
- Autoscaling thay đổi có thể đã tạo/terminate nodes.
- Feature flag đã bật có thể đã tạo business side effects.

Vì vậy cần compensation hoặc reconciliation cho side effects. Rollback là phục hồi behavior/config; nó không tự đảo ngược giao dịch, email, payment hay resource đã tạo.

## 25. Drift detection và reconciliation

Sau khi rollout, workload có thể lệch desired config vì manual change, controller lỗi, provider mutation hoặc stale cache.

### Drift types

- **Declared drift:** Git khác registry.
- **Desired drift:** workload spec khác target config.
- **Observed drift:** runtime/provider không phản ánh desired revision.
- **Policy drift:** effective config không còn tuân policy.
- **Version drift:** consumer dùng config version ngoài support matrix.

### Reconciliation

- Phát hiện drift và phân loại severity.
- Xác định source of truth.
- Không tự overwrite khi có manual emergency change chưa được ghi nhận.
- Tạo remediation operation có owner.
- Reapply hoặc quarantine tùy policy.
- Ghi reason, revision và observed evidence.
- Cập nhật catalog sau khi converge.

### Không auto-heal mù quáng

Nếu một operator cố tình chỉnh config để giảm impact trong incident, auto-reconcile có thể lập tức ghi đè mitigation. Hỗ trợ freeze/hold hoặc temporary override có expiry, owner và audit.

## 26. Config update trong GitOps và controller reconciliation

GitOps thường dùng desired state trong Git, controller reconcile về cluster. Config rollout cần liên kết commit, bundle digest và observed state.

### Quy trình

1. PR thay config bundle hoặc workload reference.
2. CI validate schema, policy và compatibility.
3. Review diff và impact preview.
4. Merge tạo immutable revision.
5. Controller nhận desired revision.
6. Rollout engine áp theo cohort.
7. Controller ghi observed revision/conditions.
8. Health gates xác nhận.
9. Catalog hiển thị convergence và drift.

### Tránh reconcile loop

Nếu controller ghi generated defaults ngược lại Git hoặc một controller khác liên tục sửa cùng field, hệ thống có thể oscillate. Phân định field ownership và dùng managed fields/field manager hoặc explicit merge policy. Đừng để hai controller cùng là writer authority.

## 27. Thay đổi policy và network config có phạm vi lớn

Policy/network config có thể tác động admission hoặc traffic ngay khi reconcile.

### Policy bundle

- Audit/report trước enforcement.
- Đo affected workloads.
- Cung cấp reason codes/remediation.
- Canary enforcement.
- Theo dõi deny rate và exceptions.
- Enforce theo tenant/cluster cohort.
- Có emergency rollback/roll-forward.

### Network policy

- Inventory egress/ingress flows.
- Kiểm tra DNS, service discovery và external endpoints.
- Chạy connectivity tests.
- Apply ở sandbox và canary namespace.
- Theo dõi dropped packets, DNS errors và connection failures.
- Giữ management/break-glass access theo policy.
- Không xóa allow rule cũ trước khi traffic mới được xác nhận.

### Không dùng allow-all làm rollback mặc định

Một policy quá rộng có thể giảm outage nhưng mở security exposure. Recovery cần rule hẹp đã được review hoặc temporary exception có scope/expiry.

## 28. Feature flags và shared behavior rollout

Feature flag có thể là cách rollout behavior mới mà không thay toàn bộ config/runtime cùng lúc.

### Dùng flag khi

- Behavior có thể bật/tắt độc lập.
- Có thể chọn tenant/cohort.
- Cần canary business behavior.
- Kill switch có thể giảm impact nhanh.
- Old/new behavior cùng tồn tại an toàn.

### Flag governance

- Owner, purpose và change ID.
- Default state.
- Allowed environment/cohort.
- Expiry/removal date.
- Metrics and alert.
- Authorization boundary.
- Dependency/data migration.
- Kill-switch semantics.

Flag không thay thế authorization, network policy hay security enforcement. Nếu flag điều khiển behavior có side effect, cần idempotency và compensation.

## 29. API và operation model cho bulk config rollout

IDP nên biểu diễn bulk update như operation có plan, target snapshot và state riêng.

### API minh họa

~~~text
POST /v1/config-changes
GET  /v1/config-changes/{changeId}
POST /v1/config-changes/{changeId}/preview
POST /v1/config-changes/{changeId}/validate
POST /v1/config-changes/{changeId}/approve
POST /v1/config-changes/{changeId}/apply
POST /v1/config-changes/{changeId}/pause
POST /v1/config-changes/{changeId}/resume
POST /v1/config-changes/{changeId}/rollback
GET  /v1/config-changes/{changeId}/consumers
~~~

### Operation contract

- Idempotency key.
- Expected config digest/revision.
- Immutable consumer snapshot.
- Authorization and approver.
- Dry-run report.
- Wave schedule and rate limits.
- State transitions and progress.
- Pause/resume/cancel semantics.
- Health gate definitions.
- Rollback target digest.
- Audit/evidence references.

HTTP 202 chỉ xác nhận request đã được nhận. Client phải theo dõi từng wave tới khi `VERIFIED` hoặc terminal failure. Partial success cần được biểu diễn rõ, không trả một boolean success chung.

## 30. Audit và change record

Mỗi bulk config change cần truy vết được ai thay gì, ở đâu, khi nào và với bằng chứng nào.

### Change record minh họa

~~~yaml
apiVersion: idp.example/v1
kind: ConfigChange
metadata:
  changeId: http-profile-rollout-2026-12
  ownerRef: group:default/runtime-platform
spec:
  sourceDigest: sha256:OLD_CONFIG_DIGEST
  targetDigest: sha256:NEW_CONFIG_DIGEST
  selectorSnapshot: inventory-revision-882
  strategy: progressive-waves
  waves:
    - name: sandbox
      maxConsumers: 5
    - name: production-canary
      maxConsumers: 3
    - name: production-general
      maxConsumers: 20
  healthGateRef: runtime-config-gates
  rollbackDigest: sha256:OLD_CONFIG_DIGEST
status:
  phase: VERIFIED
  observedConsumers: 28
  failedConsumers: 0
~~~

Schema minh họa. Status phải do orchestrator/controller cập nhật với evidence; không nhận `VERIFIED` từ caller như một field tự khai.

### Audit fields

- Actor/requester/approver/executor.
- Change ID và reason.
- Config old/new digest.
- Target selector và membership snapshot.
- Validation/approval evidence.
- Per-consumer operation IDs.
- Wave timestamps.
- Observed revision và health results.
- Rollback/override/exception.
- Final outcome và post-change review.

## 31. Observability theo config revision và cohort

Dashboard chỉ có service-level aggregate có thể che lỗi ở một cohort hoặc config version.

### Dimensions hữu ích

- Service/environment/tenant/cluster/region.
- Config ID/version/digest.
- Desired/observed revision.
- Wave/cohort.
- Apply method: reload/restart/reconcile.
- Operation state/reason code.
- Application release ID.
- Dependency class.

Không đưa raw secret, customer ID hoặc high-cardinality arbitrary labels vào metrics. Dùng logs/traces có kiểm soát cho chi tiết operation.

### Metrics

- Consumers targeted/applied/verified/blocked/failed.
- Config convergence latency.
- Per-wave success/error rate.
- Restart and forced termination count.
- Readiness and time-to-ready.
- Error rate/latency by config digest.
- Dependency saturation and queue lag.
- Policy/network deny rate.
- Drift count/age.
- Rollback duration and success.
- Manual override/exception count.
- Developer support tickets and toil.

### Alerting

Alert khi:
- Canary gate fail.
- Config không converge trong SLO.
- Drift kéo dài.
- Consumer chưa rõ owner nằm trong production scope.
- Rollout vượt rate/capacity budget.
- Telemetry stale hoặc thiếu cohort dimension.
- Rollback không thể hoàn tất.

## 32. Emergency update và freeze control

Có trường hợp cần đổi cấu hình khẩn cấp: chặn endpoint độc hại, revoke trust, giảm concurrency khi downstream sắp sập hoặc tắt feature gây mất dữ liệu.

### Emergency workflow

1. Incident/Security authority xác định mục tiêu và scope tối thiểu.
2. Ghi emergency change ID và owner.
3. Preview target và affected consumers nếu thời gian cho phép.
4. Chọn enforcement path đủ nhanh nhưng có audit.
5. Áp dụng cohort ưu tiên theo risk.
6. Theo dõi health/security signals.
7. Pause/freeze các rollout liên quan để tránh config conflict.
8. Xác minh observed state và business impact.
9. Thay emergency override bằng config chuẩn đã review.
10. Post-incident review và retire override.

### Freeze controls

- Freeze config changes theo service/cluster/tenant.
- Giữ emergency path có quyền hẹp.
- Không chặn security revocation cần thiết.
- Ghi override owner, reason và expiry.
- Tự động cảnh báo khi override gần hết hạn.
- Reconcile sau khi freeze được gỡ.

Freeze không được trở thành cách né remediation vô thời hạn.

## 33. Case study: cập nhật runtime profile cho 500 workloads

**Bối cảnh:** Runtime Platform muốn thay `http-standard@3.2` bằng `http-standard@4.0`. Version mới giảm request timeout, đổi retry defaults và tăng termination grace period. Có 500 workloads trên 4 cluster, 12 team; 40 workload production critical.

### Bước 1 — Inventory

Catalog và runtime inventory tìm 500 consumers, owner, criticality, cluster, dependencies và observed digest. Có 8 workload thiếu owner và 3 workload drift khỏi declared profile. Các trường hợp này được đưa vào review trước rollout.

### Bước 2 — Version và diff

Platform publish bundle 4.0 immutable. Diff cho thấy:
- request timeout giảm từ 10 xuống 5 giây.
- retry max attempts giảm từ 3 xuống 2.
- termination grace tăng từ 30 lên 60 giây.

Team đánh giá tác động downstream và kiểm tra capacity khi pod restart.

### Bước 3 — Preview và approval

Selector snapshot bao gồm 492 workload có owner và observed state hợp lệ. 8 orphan workloads bị loại khỏi cohort. Production critical có explicit approval. Preview ước lượng 160 workload cần restart; phần còn lại hỗ trợ reload.

### Bước 4 — Canary

Wave 0 chạy sandbox. Wave 1 chọn 5 internal services đại diện HTTP, worker, long-lived connection và database dependency. Theo dõi latency, retry, database connections, restart, readiness và business success.

### Bước 5 — Progressive waves

- Wave 2: 20 workload staging.
- Wave 3: 30 workload production ít criticality trên cluster A.
- Wave 4: các team/cluster tiếp theo.
- Wave 5: 40 critical workloads với owner sign-off và rollout window riêng.

Giới hạn concurrency và delay để tránh restart storm. Mỗi wave phải đạt health gates trước khi mở wave sau.

### Bước 6 — Xử lý lỗi

Một service tăng timeout error vì downstream cần hơn 5 giây; rollout dừng ở cohort đó. Service Owner điều chỉnh app-specific timeout trong giới hạn policy và chạy lại validation. Các workload khác tiếp tục theo wave đã được duyệt.

### Bước 7 — Verification

Controller xác nhận observed digest 4.0 cho 492 consumers. 8 orphan workloads có owner resolution plan. Dashboard không chỉ báo bundle published mà phân biệt verified, blocked và pending. Sau recovery window, profile 3.2 bị chặn cho deployment mới và retire theo lifecycle policy.

## 34. Anti-pattern khi cập nhật cấu hình hàng loạt

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Apply global wildcard ngay lập tức | Blast radius không kiểm soát | Selector snapshot và progressive waves |
| Chỉ đếm số workload | Bỏ qua criticality/dependency | Blast radius matrix |
| Dùng alias latest cho production | Config đổi không có release record | Pin version/digest |
| Sửa bundle đã publish | Không tái lập được state | Immutable versions |
| Chỉ validate YAML | Behavior vẫn có thể sai | Semantic/policy/capability tests |
| Không preview target list | Chọn nhầm tenant/service | Dry-run và explicit exclusions |
| Restart tất cả cùng lúc | Capacity/reconnect storm | Rate limit, jitter và disruption budget |
| Coi file đã cập nhật là process đã reload | Dashboard báo sai | Active digest/observed status |
| Auto-reconcile ghi đè incident mitigation | Khôi phục sai config | Freeze/temporary override có expiry |
| Rollback alias thay vì digest | Không biết config nào được khôi phục | Immutable rollback target |
| Gộp nhiều thay đổi không liên quan | Khó xác định nguyên nhân | Tách change và dependency links |
| Không theo dõi drift | Workload lệch lâu dài | Reconciliation và owner |
| Bỏ qua secret rotation semantics | Mất authentication | Overlap, staged switch, revoke |
| Không có stop condition | Rollout tiếp tục khi telemetry xấu | Predefined health gates |
| Chỉ báo một trạng thái success | Che partial failure | Per-wave/per-consumer status |

## 35. Checklist cập nhật cấu hình dùng chung

### Trước change

- [ ] Xác định config type, source of truth và owner.
- [ ] Publish immutable target version/digest.
- [ ] Inventory consumers, dependencies, criticality và observed state.
- [ ] Xây selector có include/exclude và snapshot membership.
- [ ] Đánh giá blast radius theo count, topology, behavior và recovery.
- [ ] Validate schema, semantics, policy và provider capability.
- [ ] Tạo dry-run diff, impact preview và cost estimate.
- [ ] Chọn approver, wave plan, rate limit và health gates.
- [ ] Xác định rollback digest và side-effect compensation.

### Trong rollout

- [ ] Revalidate cohort trước mỗi wave.
- [ ] Apply sandbox/internal canary trước production.
- [ ] Giới hạn concurrent operations/restarts.
- [ ] Theo dõi desired và observed revision.
- [ ] Đo error/latency/dependency/business metrics theo cohort.
- [ ] Pause khi gate fail hoặc telemetry unknown.
- [ ] Ghi per-consumer state, reason và operation ID.
- [ ] Không để retry vượt qua pause/freeze.

### Sau rollout

- [ ] Verify convergence và active config digest.
- [ ] Xử lý blocked/failed/orphan consumers.
- [ ] Kiểm tra drift và manual overrides.
- [ ] Cập nhật service catalog và release record.
- [ ] Theo dõi SLO trong recovery window.
- [ ] Retire old config theo deprecation policy.
- [ ] Thu hồi temporary permissions/overrides.
- [ ] Ghi post-change review và lessons.

### Câu hỏi tự luyện

1. Vì sao bulk config update cần được quản lý như một release?
2. Global default, runtime profile và workload override khác nhau thế nào?
3. Những yếu tố nào làm blast radius lớn hơn số lượng consumer?
4. Vì sao selector cần snapshot membership và explicit exclusions?
5. Tại sao production nên pin config digest thay vì dùng alias `latest`?
6. Một config đúng schema vẫn có thể gây lỗi behavior theo những cách nào?
7. Làm thế nào để tránh restart storm khi nhiều workload cùng nhận config mới?
8. Phân biệt PUBLISHED, APPLYING, OBSERVED và VERIFIED.
9. Khi nào nên dynamic reload và khi nào cần restart?
10. Vì sao rollback config không tự đảo ngược side effects?
11. Auto-reconcile có thể gây hại thế nào trong incident?
12. Những bằng chứng nào cho phép mở wave tiếp theo?

**Kết luận:** cập nhật hàng loạt cấu hình dùng chung an toàn đòi hỏi kiểm soát cả nội dung lẫn phạm vi tác động. IDP cần source-of-truth và ownership rõ, config bundle bất biến, consumer inventory, selector có snapshot, dry-run, approval theo risk, rollout theo wave, rate limit, health gates, observed-state verification và recovery plan. Sau khi rollout, tiếp tục phát hiện drift, quản override có expiry và chỉ retire config cũ khi consumers đã hội tụ. Khi mỗi change có target cụ thể, owner, digest, cohort và stop condition, platform có thể chuẩn hóa cấu hình trên fleet lớn mà vẫn giữ blast radius trong giới hạn có thể quan sát và phục hồi.
