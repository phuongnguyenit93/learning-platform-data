# Cho phép nhóm ứng dụng điều chỉnh trong phạm vi được hỗ trợ

## 1. Tự phục vụ không có nghĩa được sửa mọi cấu hình hạ tầng

Trong **Internal Developer Platform (IDP)**, đội nền tảng cung cấp các lộ trình chuẩn để lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai mà không phải tự vận hành toàn bộ hệ thống phía dưới. Tuy nhiên, mỗi đội ứng dụng có yêu cầu thực tế khác nhau: một API cần giữ kết nối dài hơn, worker cần tăng số consumer theo backlog, batch job cần nhiều bộ nhớ hoặc một dịch vụ phải gọi thêm một API nội bộ.

Nếu nền tảng **khóa cứng mọi giá trị**, developer buộc phải xin ticket cho từng thay đổi, tạo bản sao template hoặc chỉnh tay tài nguyên ở console. Khi đó golden path bị bỏ qua và trạng thái vận hành dễ lệch khỏi service catalog. Ngược lại, nếu nền tảng cho phép gửi tùy ý Kubernetes YAML, cloud IAM policy, Terraform code hoặc shell script dưới danh nghĩa “customization”, người dùng có thể vô tình phá guardrails về quota, mạng, dữ liệu, bảo mật và khả năng hỗ trợ.

Giải pháp là **cho phép điều chỉnh có hợp đồng** (*supported customization*): developer kiểm soát những tham số liên quan tới nghiệp vụ và hiệu năng ứng dụng, trong giới hạn đã được platform kiểm thử và được policy cho phép. Những tham số phá vỡ ranh giới bảo mật hoặc làm thay đổi trách nhiệm vận hành phải đi theo đường phê duyệt, profile chuyên biệt hoặc một năng lực nền tảng mới.

Ví dụ cùng một IDP có ba workload:

- `orders-api` cần tăng memory limit từ profile nhỏ sang profile lớn hơn và điều chỉnh thời gian dừng để request đang xử lý hoàn tất.
- `payment-events-worker` cần thay concurrency và queue binding, nhưng không được đọc queue của nhóm khác.
- `daily-reconciliation` cần đổi lịch và deadline, nhưng phải chứng minh không chạy trùng kỳ hoặc truy cập dữ liệu ngoài quyền.

Cả ba đều cần **quyền chủ động**, nhưng **không phải quyền quản trị toàn bộ runtime**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định cấu hình thuộc quyền sở hữu ứng dụng, extension point được hỗ trợ, cấu hình do nền tảng giữ và ngoại lệ phải duyệt.
2. Thiết kế schema/version, precedence, validate và policy cho các override có thể giải thích.
3. Giới hạn việc điều chỉnh tài nguyên, autoscaling, mạng, health, shutdown, queue và schedule theo loại workload.
4. Kết nối runtime customization với project template, self-service API, service catalog, GitOps/CI và provider thực thi.
5. Thiết kế preview/diff, audit, rollout, rollback và cơ chế phát hiện drift.
6. Đo trải nghiệm developer và phát hiện các giới hạn đang tạo động lực đi vòng ngoài nền tảng.

## 2. Ranh giới điều chỉnh là một phần của hợp đồng runtime

Một **runtime contract** mô tả ứng dụng khai báo điều gì, nền tảng bảo đảm điều gì và hành vi nào được coi là hợp lệ. Phạm vi điều chỉnh phải được viết trong hợp đồng đó, chứ không dựa vào tri thức truyền miệng như “có thể sửa YAML nếu biết mình đang làm gì”.

| Nhóm cấu hình | Ví dụ | Quyền của nhóm ứng dụng | Cơ chế bảo vệ |
| --- | --- | --- | --- |
| **Application-owned** | Cổng app, route nghiệp vụ, timeout trong code, xử lý retry/idempotency | Tự thay trong repository | App tests, code review, contract tests |
| **Supported overrides** | Resource profile, replica bounds, health path, grace period trong dải | Tự phục vụ sau validation | Typed schema, giới hạn, quota và policy |
| **Platform-managed** | CNI, DNS, admission, node patching, telemetry collector chung | Không chỉnh trực tiếp | Platform owner, reconciler và quyền provider |
| **Approval-required** | Public ingress, egress đặc biệt, GPU lớn, quota cao, production change nhạy cảm | Gửi yêu cầu kèm bằng chứng | Decision/approval theo scope, expiry, audit |
| **Forbidden** | Cluster-admin, privileged host mount, bypass security scan, raw secret trong Git | Không được phép | Deny ở API và provider/admission |

**Điều chỉnh được** không đồng nghĩa với **được hỗ trợ vô hạn**. Ví dụ cho phép `terminationGraceSeconds` trong một khoảng không có nghĩa runtime bảo đảm mọi kết nối được phục vụ tới hết khoảng đó. Ứng dụng vẫn phải thực hiện draining, còn platform phải kiểm tra propagation và giới hạn của provider.

### Phân biệt ba câu hỏi trước khi mở một trường cấu hình

- **Ai cần quyết định?** Đó là lựa chọn thuộc ứng dụng, platform hay tổ chức bảo mật?
- **Hậu quả nếu chọn sai là gì?** Chỉ ảnh hưởng một dịch vụ, hay có thể làm quá tải tài nguyên dùng chung và gây rò rỉ dữ liệu?
- **Nền tảng có kiểm thử và hỗ trợ được mọi giá trị trong dải không?** Nếu chưa, không nên công bố một field chỉ vì provider cho phép.

Một dải được công bố là **cam kết hỗ trợ trong điều kiện đã nêu**, không phải thỏa thuận ngầm để developer tự chấp nhận mọi rủi ro.

## 3. Phân loại mức tự chủ thay vì chỉ nói “được phép/không được phép”

Có thể dùng mô hình nhiều mức để đánh giá mỗi cấu hình:

| Mức | Cơ chế | Ví dụ | Trải nghiệm mong đợi |
| --- | --- | --- | --- |
| **L0 – Mặc định tự động** | Nền tảng tự chọn từ profile | Log collector, DNS, probes chuẩn | Không cần developer nhập |
| **L1 – Chọn preset** | Chọn một trong các lựa chọn đã phê duyệt | `small`/`medium`, `internal` exposure | Chọn nhanh, có mô tả chi phí |
| **L2 – Chỉnh trong dải** | Numeric/enum override có schema | Worker concurrency 1–16 theo profile minh họa | Preview, validate và triển khai tự động |
| **L3 – Ngoại lệ có giới hạn** | Approval gắn resource/environment và thời hạn | Quota đột biến, mở egress tới dịch vụ ngoài | Kế hoạch cụ thể, người duyệt và audit |
| **L4 – Năng lực mới của platform** | Thiết kế/review capability trước khi mở cho dùng | Custom scheduler hoặc protocol mới | Product intake, thử nghiệm, version và runbook |

Các số và tên L0–L4 chỉ là **khung phân loại nội bộ minh họa**, không phải một chuẩn ngành. Một nhu cầu không phù hợp preset chưa chắc sai. Nó có thể báo hiệu rằng platform đang thiếu một golden path đáng được product hóa.

### Cần tránh hai cực đoan

**Quá ít tự chủ:** mọi lần tăng memory từ 512 MiB lên 1 GiB đều phải xin quyền quản trị cluster, dù quota và profile cho phép. Developer sẽ tìm đường khác và đội platform trở thành điểm nghẽn.

**Quá nhiều tự chủ:** mọi service được đưa nguyên một đối tượng PodSpec hoặc Terraform plan tùy ý vào self-service API. Hệ thống không còn khả năng bảo đảm identity, isolation, hỗ trợ và migration khi nâng nền tảng.

**Mục tiêu** là chuyển những yêu cầu lặp lại, rủi ro thấp vào L1/L2; giữ L3 cho trường hợp rủi ro cần duyệt; và chuyển những ngoại lệ phổ biến, có bằng chứng giá trị thành L4 rồi xây thành profile được hỗ trợ.

## 4. Ma trận quyền sở hữu và trách nhiệm hỗ trợ

Chỉ mở một field trên portal là chưa đủ. Cần xác định ai chịu trách nhiệm cho lựa chọn và khi sự cố xảy ra.

| Hạng mục | Platform Team | Service Owner | Security/Policy | SRE/vận hành nếu có |
| --- | --- | --- | --- | --- |
| Thiết kế schema/profile và dải hỗ trợ | Chịu trách nhiệm chính | Góp nhu cầu, kiểm thử | Review guardrails | Review khả năng vận hành |
| Chọn resource preset | Cung cấp giới hạn và capacity | Quyết định theo tải ứng dụng | Kiểm tra quota/policy | Tham vấn khi rủi ro cao |
| Điều chỉnh health path và shutdown behavior | Định nghĩa contract/runtime semantics | Implement handler và kiểm thử | Kiểm tra exposure | Điều tra rollout incident |
| Yêu cầu ingress/egress | Cung cấp networking capability | Khai báo caller và dependency | Quyết định vùng tin cậy và ngoại lệ | Vận hành gateway/DNS |
| Queue binding/concurrency | Cấp capability/binding có quyền | Đảm bảo idempotency và downstream protection | Review dữ liệu và quyền | Theo dõi lag, failure |
| Job schedule/concurrency | Cung cấp scheduler và quota | Chịu trách nhiệm kết quả nghiệp vụ | Review dữ liệu/retention | Theo dõi deadline |
| Approval override ngoài dải | Cung cấp workflow và evidence | Nêu lý do và tác động | Phê duyệt phần thuộc chính sách | Phê duyệt thay đổi vận hành khi cần |
| Theo dõi drift và nâng profile | Reconcile, publish migration | Review và rollout app | Kiểm tra compliance | Theo dõi canary/rollback |

Tùy tổ chức, một người có thể giữ nhiều vai trò. Tuy nhiên, **ai có quyền phê duyệt** và **ai chịu trách nhiệm khi một override làm ứng dụng lỗi** phải được làm rõ bằng owner/identity thực, không suy từ trường `ownerRef` do client tự nhập.

### Hợp đồng hỗ trợ không phải miễn trách nhiệm ứng dụng

Platform có thể bảo đảm request `memoryLimit=1Gi` hợp lệ được áp vào workload theo đúng provider semantics. Platform **không thể bảo đảm** ứng dụng sẽ không OOM ở 1 GiB nếu app rò rỉ bộ nhớ hoặc dữ liệu thay đổi ngoài phạm vi test. Ngược lại, nếu resolver báo đã dùng 1 GiB nhưng deployment thực vẫn 512 MiB, đó là vấn đề nền tảng cần điều tra.

## 5. Định nghĩa extension point theo *ý định*, không lộ hết API hạ tầng

Một extension point là chỗ cho phép người dùng điều chỉnh hành vi đã được định nghĩa và hỗ trợ. Nên đặt tên theo **nhu cầu** thay vì bắt developer biết tất cả các trường bên dưới.

| Ý định của developer | Extension point tốt | Escape hatch có rủi ro |
| --- | --- | --- |
| Cần nhiều memory | `resources.profile` hoặc `memoryLimit` trong dải | Cho chèn tùy ý `resources` của mọi container |
| API cần thời gian dừng dài hơn | `lifecycle.graceSeconds` và shutdown contract | Cho gắn shell `preStop` bất kỳ |
| Worker cần nhiều throughput | `worker.maxConcurrency` trong quota | Cấp quyền tự scale node hoặc sửa broker admin |
| Gọi API nội bộ mới | `network.egressBindings` với service identity được duyệt | Raw CIDR `0.0.0.0/0` hoặc public wildcard |
| Cho đối tác gọi HTTP | `exposureProfile` có approval và gateway policy | Developer tự tạo internet LoadBalancer |
| Batch chạy lịch khác | `schedule.cron`, `timeZone`, `deadline` | Cho tạo job privileged hoặc scheduler rule tùy ý |
| Đổi phương pháp telemetry | `telemetry.profile`, sampling trong mức cho phép | Tắt audit/security logs hệ thống |

Một extension point tốt có **schema, mô tả tác dụng, giới hạn, default, test, version, quyền và giá trị quan sát được**. Nếu không thể xác định tác động hoặc validate ngữ nghĩa, nên đặt nó ngoài API tự phục vụ thông thường.

## 6. Thiết kế schema typed để tránh cấu hình “tùy ý”

Self-service API nên cung cấp các kiểu dữ liệu rõ ràng: số nguyên có giới hạn, resource quantity có parser chuẩn, enum, reference tới thực thể đã được duyệt, danh sách có kiểm soát và optional field với ý nghĩa cụ thể.

### Những thuộc tính cần khai báo cho mỗi field

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `path` / `type` | `scaling.maxReplicas: integer` | Tên, kiểu và đơn vị |
| `default` | Theo profile version | Giá trị khi caller không khai báo |
| `min/max` | Bounds theo kind/environment | Giới hạn được kiểm thử |
| `allowedValues` | `internal`, `none` | Không chấp nhận enum tùy ý |
| `requires` | Queue binding khi kind là worker | Validation liên trường |
| `conflictsWith` | Public ingress và classification confidential | Bắt tổ hợp nguy hiểm |
| `capabilityRef` | `worker-autoscale@v2` | Provider có hỗ trợ không? |
| `policyRule` | `resource-quota/v4` | Nơi xác định quyền |
| `mutable` / `rolloutEffect` | Restart, recreate, no-restart | Preview tác động thay đổi |
| `deprecatedSince` | Schema phiên bản mới | Tương thích và hướng migration |

Không chỉ validate kiểu. Ví dụ `maxReplicas=20` có thể là số nguyên hợp lệ nhưng vượt quota namespace; `timeZone` hợp lệ về cú pháp nhưng provider được chọn không hỗ trợ; `egressBindingRef` có thể tồn tại nhưng caller không có quyền với dịch vụ đó.

### Chặn field lạ và đường thoát

Nếu request có `spec.rawPodSpec` hoặc `cloudIamRole` mà schema không hỗ trợ, backend nên **từ chối với lý do rõ**. Lặng lẽ bỏ qua field khiến người dùng tưởng quyền đã được áp; chấp nhận pass-through khiến schema và policy trở nên vô nghĩa. Khi cần extension, thêm capability có version và kiểm tra quyền riêng.

## 7. Ví dụ: hợp đồng WorkloadIntent có override được hỗ trợ

Đoạn YAML dưới đây là **mô hình nội bộ minh họa**, không phải CRD Kubernetes hay API Backstage có sẵn.

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: orders-api
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: onlineService
    artifactRef: registry.example.internal/checkout/orders-api@sha256:REPLACE_DIGEST
  environment: dev
  runtime:
    profileRef: http-standard@3.2.0
  application:
    port: 8080
    readinessPath: /readyz
  overrides:
    resources:
      memoryLimit: 1Gi
    scaling:
      minReplicas: 2
      maxReplicas: 6
    lifecycle:
      terminationGraceSeconds: 60
    network:
      exposure: internal
      egressBindings:
        - component:default/orders-db-dev
    observability:
      samplingProfile: standard
~~~

**Điểm cần chú ý:** caller không nhập cloud IAM role, container privileged mode, raw NetworkPolicy hay một command tùy ý. Resolver sẽ tra profile, quyền owner, khả năng provider, artifact provenance và quota trước khi tạo bản cấu hình cuối.

Trường `artifactRef` cần trỏ digest có thật do CI/registry đã phê duyệt. `egressBindings` cần được resolve thành tài nguyên và quyền thực, không cho phép chỉ gõ tên bất kỳ rồi nhận network access.

### Phân biệt input hợp lệ và quyền được cấp

Ngay cả khi YAML qua schema, một developer không thuộc `team-checkout` không được tự khai `ownerRef` để tạo workload thay nhóm đó. Authorization phải dựa trên danh tính thực, membership/ủy quyền và policy theo môi trường.

## 8. RuntimeProfile mô tả *dải hỗ trợ*, không chỉ giá trị mặc định

~~~yaml
# schema minh họa; các con số để luyện thiết kế, không phải mặc định production
apiVersion: idp.example/v1
kind: RuntimeProfile
metadata:
  id: http-standard
  version: 3.2.0
  ownerRef: group:default/platform-team
spec:
  supportedKinds: [onlineService]
  supportedEnvironments: [dev, staging, production]
  defaults:
    resources:
      cpuRequest: 250m
      memoryRequest: 256Mi
      memoryLimit: 768Mi
    scaling:
      minReplicas: 2
      maxReplicas: 4
    lifecycle:
      terminationGraceSeconds: 45
    network:
      exposure: internal
  supportedOverrides:
    resources:
      cpuRequest:
        min: 100m
        max: 2000m
      memoryLimit:
        min: 256Mi
        max: 4Gi
    scaling:
      minReplicas: {min: 1, max: 4}
      maxReplicas: {min: 1, max: 10}
    lifecycle:
      terminationGraceSeconds: {min: 15, max: 180}
    network:
      exposure: [none, internal]
    observability:
      samplingProfile: [low, standard, detailed]
  policyRefs:
    - runtime-security/v5
    - team-quota/v4
~~~

Một profile thực cần giải quyết **ràng buộc liên trường**. Ví dụ `minReplicas <= maxReplicas`, `memoryRequest <= memoryLimit` nếu đặt cả hai, và tổng quota còn đủ. Không thể chỉ kiểm tra độc lập từng min/max. Tên version và các profile ở đây là ví dụ; đội nền tảng phải kiểm chứng bộ giá trị với provider và workload representative.

### Khi một provider không hỗ trợ

Nếu runtime managed không có quyền cấu hình `terminationGraceSeconds=180`, adapter **không được âm thầm bỏ qua** và trả trạng thái thành công. Nó phải từ chối profile/override, đề nghị một giá trị có hỗ trợ hoặc chuyển sang luồng assessment. Contract hướng developer tới nhu cầu, không hứa đồng nhất về tính năng khi khả năng nhà cung cấp khác nhau.

## 9. Quy tắc precedence và nguồn gốc từng giá trị

Một API self-service có thể nhận dữ liệu từ nhiều nơi: project template, runtime profile, yêu cầu ứng dụng, environment overlay, policy và provider capability. Nếu không quy định thứ tự, cùng manifest sẽ có kết quả khác nhau ở những pipeline khác nhau.

### Một mô hình resolve có thể giải thích

1. **Đọc profile bất biến theo version** và workload kind.
2. **Lấy default** cho resource, network, lifecycle và telemetry.
3. **Áp override có khai báo** nếu field nằm trong tập được hỗ trợ và đúng schema.
4. **Kiểm tra environment policy và quota**; nếu vi phạm thì deny hoặc yêu cầu approval, không lặng lẽ đổi ý định của developer.
5. **Kiểm tra provider capability**; loại bỏ lựa chọn runtime không thực thi đúng semantics.
6. **Sinh resolved plan** với giá trị cuối, nguồn gốc, policy decision và dự báo tác động rollout.
7. **Áp provider-specific mapping**, rồi đọc lại desired/observed state.

~~~mermaid
flowchart LR
    A[Workload intent] --> R[Typed resolver]
    P[RuntimeProfile@version] --> R
    I[Identity + owner] --> R
    E[Environment + quota policy] --> R
    C[Provider capability] --> R
    R --> V{Supported và authorized?}
    V -->|Không| D[DENY / approval / profile khác]
    V -->|Có| X[Resolved plan + origins + diff]
    X --> G[Apply qua GitOps/API]
    G --> O[Observed runtime + audit]
~~~

**Policy không phải một “giá trị cấu hình ưu tiên cuối”.** Ví dụ nếu request muốn public ingress trái quy định, giải pháp đúng là trả lỗi hoặc phê duyệt, không âm thầm đổi thành internal rồi nói request được triển khai đúng ý.

### Audit nguồn gốc giá trị

Một preview hữu ích có thể chỉ rõ `memoryLimit=1Gi` đến từ `validated-override`, còn `network.exposure=internal` là `profile-default` và được policy xác nhận. Điều này giúp chẩn đoán và tránh tình trạng support phải đoán tại sao manifest có một giá trị.

## 10. Điều chỉnh tài nguyên: quyền tự chủ với quota và chi phí hiển thị

Resource tuning là nhu cầu phổ biến nhất. Platform có thể cho chọn preset hoặc chỉnh CPU/memory trong khoảng, nhưng cần xét scheduler, autoscaling, cost và khả năng ảnh hưởng môi trường dùng chung.

### Những ràng buộc cần kiểm tra đồng thời

| Tham số | Kiểm tra tối thiểu | Nguy cơ nếu cho phép tùy ý |
| --- | --- | --- |
| CPU request | Đơn vị hợp lệ, profile bounds, team quota | Pending pods hoặc overcommit |
| CPU limit (nếu policy dùng) | Dải hợp lệ, điều kiện throttling | Latency cao hoặc chiếm CPU |
| Memory request | Không vượt limit, quota/capacity | Khó schedule, eviction |
| Memory limit | Bounds, peak measurement, OOM risk | OOM kill, tốn capacity |
| Replicas | Min/max, availability, singleton behavior | Lãng phí hoặc không đáp ứng SLO |
| Autoscale target | Metric hợp lệ, có dữ liệu, policy bounds | Scale sai, overload downstream |
| Ephemeral storage | Quota, cleanup lifecycle | Disk pressure hoặc mất dữ liệu |
| GPU/accelerator | Node pool/profile, reservation/approval | Chiếm phần cứng hiếm/chi phí cao |

Ví dụ request `maxReplicas=20` với `cpuRequest=500m` có thể chiếm tối đa 10 CPU theo requests, chưa kể sidecar. Backend phải tính các ràng buộc **theo team/environment** và khả năng cấp phát của runtime, không chỉ mỗi field đều nhỏ hơn giới hạn riêng.

### Không dùng “chi phí dự báo” làm đảm bảo giá thực

Preview có thể hiển thị **ước lượng** dựa trên profile, quota, số replica, dung lượng, network và đơn giá đã được phê duyệt. Nó cần ghi giả định idle/typical/peak, phiên bản dữ liệu giá và các chi phí ngoài compute. Không suy ra exact cloud bill chỉ từ CPU request.

### Kinh nghiệm đổi profile

- Nếu app liên tục OOM, xác minh memory usage/heap/sidecar trước khi chỉ tăng limit.
- Nếu CPU throttling tăng và p99 latency xấu, kiểm tra CPU limit, request, traffic và dependency bottleneck.
- Nếu autoscale worker làm database quá tải, cần giới hạn concurrency/connection pool ngoài max replicas.
- Với workload chạy rất ít, có thể dùng profile phù hợp burst/scale-to-zero **chỉ khi** latency và startup contract cho phép.

## 11. Scaling: cho chỉnh trong giới hạn và bảo vệ downstream

Autoscaling là một ví dụ dễ thấy về ranh giới giữa tự chủ và trách nhiệm chung. Developer biết traffic và business peak, còn platform biết quota, capacity và giới hạn cluster/provider.

### Với HTTP service

Cho phép chọn `scalingProfile` như `cpu-balanced` hoặc `traffic-driven` khi platform có cơ chế đo/scale; có thể chỉnh min/max replicas, target metric trong khoảng. Nếu HPA dùng CPU utilization, CPU request ảnh hưởng kết quả; profile resolver phải kiểm tra tổ hợp thay vì cho developer chỉnh hai field độc lập.

### Với background worker

Worker tăng replicas hoặc concurrency theo backlog nhưng phải có **max in-flight tasks** và giới hạn downstream. Một queue lag lớn có thể do độc quyền truy cập, poison message, database contention hoặc broker outage; scale thêm vô hạn không sửa được các nguyên nhân này.

### Với scheduled job

Các tham số thường quan trọng hơn replica count là `parallelism`, `activeDeadlineSeconds`, retry limit và concurrency policy. Tăng số job chạy song song có thể nhân đôi side effect hoặc tăng tải database; cần giới hạn theo business period và data store.

### Định nghĩa giới hạn

| Boundary | Chủ sở hữu | Ví dụ |
| --- | --- | --- |
| Workload max | Runtime profile | API tối đa số replicas đã được kiểm thử |
| Team quota | Platform capacity policy | CPU/memory tổng theo namespace/account |
| Downstream capacity | Owner dependency và service owner | Database connection cap, API rate limit |
| Environment | Security/operations | Production yêu cầu approval khi mở rộng vượt ngưỡng |
| Provider | Cloud/cluster capabilities | Service quotas, vùng hỗ trợ, max concurrency |

Khi thay đổi vượt giới hạn, đừng hiển thị lỗi chung “403”. Nên trả **rule ID, giá trị tối đa áp dụng, quota còn lại, lựa chọn profile và cách xin ngoại lệ** mà không tiết lộ dữ liệu nhạy cảm của đội khác.

## 12. Network customization: chọn *binding* đáng tin thay vì quyền mạng thô

Nhu cầu thường gặp: “`orders-api` phải gọi thêm `inventory-api`”. Giải pháp không nên là cho developer tự dán NetworkPolicy cho phép mọi địa chỉ. Nên có **network binding** tới service/resource có identity và classification được catalog xác thực.

### Quy trình yêu cầu một egress binding

1. Developer chọn dependency từ service catalog hoặc registry đã phê duyệt.
2. API xác thực người gọi và owner của workload.
3. Policy kiểm tra kết nối có được cho phép theo environment, data classification và quyền của dependency.
4. Platform resolve endpoint, network route, TLS trust và identity theo provider.
5. Preview hiển thị vùng truy cập, cổng/protocol, chủ thể cấp quyền và tác động.
6. Network policy/gateway được cấu hình tại điểm có thẩm quyền.
7. Sandbox test và telemetry xác nhận được phép gọi đúng dependency, nguồn khác vẫn bị chặn.

### Các mức exposure

| Exposure | Trường hợp | Điều kiện |
| --- | --- | --- |
| `none` | Worker, batch job không cần inbound | Không tạo public endpoint |
| `internal` | API cho nhóm nội bộ | Route private, auth và policy theo caller |
| `partner-approved` | API đối tác qua cổng bảo vệ | Thẩm định identity, TLS, rate limit và audit |
| `public-approved` | API công khai có mục đích rõ | Security approval, gateway controls, abuse protection |

Một môi trường production có dữ liệu nhạy cảm có thể không cho phép các lựa chọn trên như dev. Tập exposure được hỗ trợ là **đầu ra của policy theo context**, không chỉ một enum toàn tổ chức.

### Vì sao raw CIDR/FQDN cũng cần xem xét?

Allowlist theo IP có thể thay đổi khi backend scaling; tên miền có thể không map trực tiếp tới cơ chế NetworkPolicy của CNI. Nếu tổ chức cần kết nối bên thứ ba bằng FQDN, nên cung cấp **egress gateway/connector đã hỗ trợ**, có xác thực, giám sát và ngoại lệ scoped. Không mặc định cho phép `0.0.0.0/0` để “sửa nhanh lỗi mạng”.

## 13. Health và graceful shutdown: điều chỉnh khi app đáp ứng hành vi

Service Owner có thể cần đổi `readinessPath`, startup budget hoặc termination grace. Tuy nhiên, chấp nhận giá trị ở schema chưa chứng minh ứng dụng thực hiện đúng hợp đồng.

### Health path là một lời hứa về hành vi

Nếu developer chọn `readinessPath=/readyz`, ứng dụng phải triển khai endpoint trả kết quả đúng semantics. Readiness nên ngừng nhận request mới khi không sẵn sàng; liveness thường không phụ thuộc thẳng vào một database chập chờn vì có thể tạo restart storm. Một override chuyển liveness sang endpoint business sâu phải được kiểm thử và có thể bị profile chặn.

### Grace period phải đi cùng deadline

Ví dụ API có request tối đa 40 giây có thể cần termination grace đủ để drain trong điều kiện rollout. Nhưng grace 120 giây không có nghĩa ứng dụng sẽ tự flush trong 120 giây: nó phải xử lý tín hiệu, ngừng accept, hoàn tất request hoặc hủy an toàn và đóng kết nối.

### Ma trận điều chỉnh

| Field | Điều kiện mở tự phục vụ | Khi nào yêu cầu review |
| --- | --- | --- |
| `readinessPath` | Endpoint HTTP hợp lệ, contract test pass | Readiness phụ thuộc phức tạp vào nhiều upstream |
| `startupBudgetSeconds` | Trong dải profile, có startup metric | Startup quá dài ảnh hưởng rollout/SLO |
| `terminationGraceSeconds` | Trong dải, có signal/drain behavior | Long-lived streams hoặc grace rất dài |
| `livenessPath` | Endpoint phản ánh process liveness phù hợp | Endpoint can thiệp vào state/dependency |
| `httpMaxRequestSeconds` | Được gateway/ingress hỗ trợ | Yêu cầu vượt provider/consumer contract |

**Không dùng việc cho chỉnh health làm đường tắt “tắt probe để deploy xanh”.** Nếu probe báo lỗi, cần xác định lỗi startup/config/app thật, không xóa guardrail để bỏ tín hiệu.

## 14. Worker: điều chỉnh concurrency, binding và retry theo hợp đồng message

Một worker là workload nền có **tác dụng phụ bất đồng bộ**. Vì vậy các thông số như concurrency, visibility timeout và retry ảnh hưởng trực tiếp tới tính đúng đắn, không chỉ hiệu năng.

### Các extension point thường hữu ích

| Extension point | Cho phép khi | Guardrail |
| --- | --- | --- |
| `queue.bindingRef` | Queue thuộc tập được cấp quyền, environment tương ứng | IAM, data classification, ownership |
| `maxConcurrency` | App idempotent và downstream chịu được | Per-team quota, in-flight limits |
| `processingTimeoutSeconds` | Broker/worker có cơ chế lease/timeout tương ứng | Không vượt capability, retry hữu hạn |
| `retryPolicy` | Backoff và max attempts được hỗ trợ | Không retry vô hạn, phân biệt permanent errors |
| `deadLetterBindingRef` | DLQ có owner, retention, policy replay | Không rò dữ liệu nhạy cảm |
| `scalingProfile` | Metric lag/backlog chính xác và đủ quota | Max replicas, downstream cap |

Đừng cho worker tự đổi **delivery semantics** bằng một flag mà backend không thể thực thi. Message có thể redeliver khi worker crash sau commit nhưng trước ack; ứng dụng cần **idempotency key** hoặc transactional outbox/reconciliation theo side effects thực. Nâng concurrency không được làm mất bảo đảm thứ tự nếu nghiệp vụ cần xử lý tuần tự theo key.

### Mẫu intent cho worker

~~~yaml
apiVersion: idp.example/v1
kind: WorkloadIntent
metadata:
  name: payment-events-worker
  ownerRef: group:default/team-checkout
spec:
  workload:
    kind: backgroundWorker
    artifactRef: registry.example.internal/checkout/payment-worker@sha256:REPLACE_DIGEST
  environment: dev
  runtime:
    profileRef: queue-worker@2.1.0
  bindings:
    inputQueueRef: queue:default/checkout-payment-events-dev
    deadLetterRef: queue:default/checkout-payment-events-dlq-dev
  overrides:
    worker:
      maxConcurrency: 8
      processingTimeoutSeconds: 120
      retryProfile: bounded-exponential
    scaling:
      maxReplicas: 6
~~~

Mọi field là cấu trúc **minh họa**. IDP thật phải kiểm tra quyền broker, provider semantics, idempotency và giới hạn downstream trước khi cấp workload.

## 15. Scheduled job: cho đổi lịch nhưng buộc diễn đạt kỳ nghiệp vụ

Đổi lịch từ 02:00 sang 03:00 là một chỉnh sửa nhìn có vẻ nhỏ; thực chất nó có thể làm thay đổi **business period**, trùng một kỳ hoặc bỏ lỡ deadline. Vì vậy schedule customization cần quy định rõ:

- Biểu thức cron và timezone được scheduler hỗ trợ.
- Quy tắc DST nếu dùng múi giờ có đổi giờ mùa hè.
- Concurrency policy: `Allow`, `Forbid` hoặc `Replace` nếu provider hỗ trợ.
- Deadline bắt đầu nếu lịch bị bỏ lỡ, và deadline kết thúc job.
- Retry/backfill policy cùng logical run key tránh side effects trùng.
- Quyền manual trigger; ai có thể chạy lại kỳ đã hoàn tất.
- Quota số job chạy song song và dữ liệu đầu ra/retention.

### Ví dụ schedule override

~~~yaml
runtime:
  profileRef: scheduled-batch@1.4.0
overrides:
  schedule:
    cron: "0 3 * * *"
    timeZone: "Etc/UTC"
    concurrencyPolicy: Forbid
    startingDeadlineSeconds: 600
  execution:
    activeDeadlineSeconds: 1800
    retryLimit: 2
~~~

Đây là **intent schema minh họa**, không phải đoạn YAML có thể dán trực tiếp vào CronJob. Adapter của từng provider phải map các semantics thực, báo lỗi khi không hỗ trợ. Đội ứng dụng phải gắn kết quả với logical period; platform không thể bảo đảm exactly-once business processing chỉ bằng cấu hình scheduler.

## 16. Config, feature flags và secrets: loại nào developer được sửa?

Không phải mọi “cấu hình” đều cần đưa vào runtime API. Có thể chia:

| Loại | Ví dụ | Hướng quản lý |
| --- | --- | --- |
| **Application config** | Mức log cho ứng dụng, feature flags nghiệp vụ | Repo/config service do Service Owner quản lý, có schema |
| **Runtime tunables** | Memory limit, replicas, probe path | Profile override có validation và policy |
| **Secret reference** | `paymentsApiCredentialRef` | Chỉ tham chiếu, không đưa giá trị bí mật vào Git/API response |
| **Workload identity** | Permission gọi queue/bucket | Provisioning/authorization quyết định theo owner/scope |
| **Platform config** | CNI, DNS, cluster audit, admission | Platform owner quản lý, không mở tùy ý |
| **Security policy** | Encryption, retention, allowed images | Enforce theo cấp có thẩm quyền |

Một secret value không nên là “optional override” trong manifest. Developer có thể **chọn reference tới secret đã được cấp quyền**, còn secret manager và workload identity quyết định việc truy cập. Nếu app muốn dùng một secret của đội khác, phải kiểm tra quyền của cả requester, workload và owner bên cung cấp dữ liệu.

### Feature flags không phải cách vượt policy

Một feature flag nghiệp vụ có thể cho bật dần một chức năng, nhưng không được dùng để tắt audit, bỏ scan, cho public exposure hoặc nâng role tùy ý. Những thay đổi đó phải được quản lý như **security/policy changes**, không như config runtime có thể tự phục vụ.

## 17. Stateful resources và storage: mở tùy chỉnh nhưng giữ dữ liệu

Một trong những thay đổi rủi ro nhất là sửa storage. Mở rộng volume có thể được một provider hỗ trợ; giảm dung lượng, thay storage class hoặc chuyển encryption key lại có tác động rất khác.

### Nguyên tắc đối với dữ liệu

1. Phân biệt **ephemeral scratch** và **persistent data**.
2. Xác định owner, data classification, retention và backup/restore contract.
3. Kiểm tra thao tác có thể cập nhật in-place hay sẽ tạo resource mới, downtime hoặc migration.
4. Với thay đổi destructive, yêu cầu approval và kế hoạch dữ liệu riêng, không gọi “tuning” đơn giản.
5. Không xóa PVC/database vì một override đổi profile hoặc operation cập nhật thất bại.
6. Đọc lại observed resource ID, kích thước, trạng thái và backup khi báo hoàn tất.

### Ma trận hỗ trợ tham khảo

| Thay đổi | Self-service có điều kiện | Vì sao |
| --- | --- | --- |
| Tăng ephemeral scratch trong quota | Có thể | Ảnh hưởng chi phí/scheduling, không phải dữ liệu bền |
| Tăng volume persistent | Phụ thuộc storage provider, quota và chính sách | Có thể cần expansion/restart |
| Giảm volume persistent | Thường cần migration/manual plan | Nguy cơ mất dữ liệu, nhiều provider không hỗ trợ |
| Đổi storage class | Cần đánh giá kỹ | Có thể yêu cầu volume replacement/data copy |
| Xóa database sau deployment | Không phải override runtime | Là decommission/data lifecycle |
| Đổi encryption/region | Quy trình riêng có phê duyệt | Data residency, migration, key management |

**Resource có trạng thái không được suy “có thể rollback bằng cách revert YAML”.** Hạ tầng và dữ liệu đã thay đổi có thể không tự quay lại.

## 18. Quy tắc tùy chỉnh theo môi trường và hạ tầng hỗ trợ

Cùng một field có thể được phép ở dev nhưng không được phép ở production, hoặc được triển khai trên Kubernetes nhưng không có tương đương trong một managed runtime.

| Nhu cầu | Development | Production | Cần kiểm tra |
| --- | --- | --- | --- |
| Tăng memory trong quota | Thường self-service | Self-service nếu dải và capacity phù hợp | Cost, rollout, performance |
| Public ingress | Có thể môi trường test riêng | Approval và gateway controls | Data classification, auth, TLS |
| Egress đối tác | Sandbox qua connector chuẩn | Policy scoped, observability và review | Residency, outbound identity |
| Thay liveness behavior | Sandbox test | Canary trước khi rollout | Restart storm và health contract |
| Tăng concurrency worker | Test với broker giả/real sandbox | Kiểm soát downstream và idempotency | Load, DLQ, transaction |
| Backfill scheduled job | Thử với dữ liệu sạch | Approval theo dữ liệu/kỳ nghiệp vụ | Double processing |
| Chọn node/VM chuyên dụng | Capability đã duyệt | Capacity/chi phí và security review | License, hardware/region |
| Bỏ hạn chế security | Không mặc định chấp nhận | Không mặc định chấp nhận | Nguyên tắc deny-by-default |

Nếu provider không hỗ trợ một tính năng ở region/môi trường, cần trả `UNSUPPORTED_CAPABILITY` kèm lựa chọn thay thế. Không nên hiển thị “đã nhận override” rồi bỏ qua cấu hình khi deploy.

### Đừng sao chép quyền production sang sandbox

Mặc dù sandbox phục vụ thử nghiệm, nó vẫn cần isolation và kiểm soát chi phí; không nên dùng production credentials để chạy workload thử nghiệm. Ngược lại, staging có thể cần mô phỏng một số giới hạn production để kiểm thử rollout thực tế, nhưng giữ dữ liệu/identity riêng.

## 19. Policy-as-code và quyền thực thi: nơi đặt hàng rào thực sự

Khi mở customization, mỗi field cần được kiểm soát tại nhiều bước:

- **Portal:** chỉ hiển thị lựa chọn phù hợp, nhưng không được xem UI là security boundary.
- **Self-service API:** xác thực caller, owner, team, môi trường, schema, quota và quyền yêu cầu.
- **CI/preview:** validate cú pháp, generated plan và policy sớm để phản hồi nhanh.
- **Provisioner/GitOps:** kiểm tra desired resource và quyền thay đổi, tránh chạy arbitrary action với token cao.
- **Provider/admission/IAM:** chặn cấu hình bị cấm tại nơi thực sự tạo resource.
- **Observer/reconciler:** phát hiện drift và xác minh policy đã có hiệu lực.

Một policy như “container phải không privileged” cần được áp dụng ở provider/admission nếu architecture hỗ trợ; chỉ render một YAML hợp lệ từ template ban đầu sẽ không ngăn chỉnh tay sau đó.

### Ví dụ rule logic (pseudocode)

~~~text
function authorizeOverride(caller, workload, requested, profile, context):
  require authenticated(caller)
  require callerCanManage(caller, workload.owner, context.environment)
  require profile.isApprovedAndSupported(workload.kind, context.provider)
  require schemaValid(requested)
  require allFieldsInSupportedOverrideSet(requested, profile)
  require crossFieldConstraintsPass(requested, profile)
  require quotaAndCapacitySufficient(requested, workload.owner)
  require environmentPolicyAllows(requested, context)
  require dependencyBindingsAuthorized(requested, workload.identity)
  return ALLOW with policyVersion and resolvedValues

on any failure:
  return DENY or ASSESSMENT_REQUIRED with ruleId and remediation
~~~

Đoạn này **không phải code chạy được**. Hệ thống thật cần transaction/race handling, bất biến ownership, permission scope và provider enforcement. Đặc biệt, policy decision khi preview có thể hết hiệu lực khi apply: cần kiểm tra lại ở điểm thao tác.

### “Override được phép” phải là giao của nhiều điều kiện

Tập giá trị có thể dùng là **giao** giữa schema, profile, quyền caller/owner, environment policy, quota và provider capability. Một profile cho `maxReplicas=10` không đồng nghĩa team còn quota để chạy 10 replicas.

## 20. Approval không thay cho validation và không phải token vĩnh viễn

Một số override cần phê duyệt: thêm public ingress, quota lớn, egress tới đối tác, GPU pool hiếm hoặc thay đổi có thể làm gián đoạn production. Approval nên gắn với **đề xuất cụ thể và bằng chứng**, không phải “user này được bỏ qua policy mãi mãi”.

### Một approval record nên chứa

| Trường | Ý nghĩa |
| --- | --- |
| `requestId` / `workloadId` | Đối tượng duy nhất |
| `requestedDiff` | Chính xác field/value nào muốn đổi |
| `environment` và `resourceScope` | Giới hạn quyền áp dụng |
| `reason` và `riskAssessment` | Nhu cầu, tác động, dữ liệu liên quan |
| `requester` / `approver` | Danh tính thật của các bên |
| `policyVersion` / `profileVersion` | Điều kiện tại lúc quyết định |
| `expiresAt` / `reviewAt` | Thời hạn và lần rà soát |
| `evidenceRefs` | Test, capacity, security approval hoặc runbook |
| `revocationCondition` | Khi nào phải thu hồi |
| `deploymentResult` | Có được áp và xác minh đúng không? |

Approval cấp cho **một version/diff/scope** không được dùng lại khi request đổi thành public ingress cho service khác. Nếu policy hoặc workload owner thay đổi trước apply, provisioning phải re-evaluate.

### Luồng khi giá trị vượt dải

1. Portal giải thích giới hạn mặc định và profile khác có thể dùng.
2. Nếu có cơ sở hợp lệ, developer tạo exception request với diff và tác động.
3. Đội đúng thẩm quyền duyệt: capacity, security, data hoặc operations tùy thay đổi.
4. Apply chỉ trong phạm vi phê duyệt và thời gian hợp lệ, giữ guardrails không thể bỏ qua.
5. Theo dõi adoption, incident, thời hạn và điều kiện thu hồi.

Mục đích của approval không phải biến mọi tác vụ dev thành ticket. Các điều chỉnh được lặp lại thường xuyên và an toàn nên được **product hóa thành extension point tự phục vụ**.

## 21. Preview/diff: developer cần biết chính xác điều gì sẽ thay

Trước khi áp một override, API nên có **dry-run hoặc plan** trả kết quả đủ để review:

| Trường preview | Ví dụ | Tại sao quan trọng? |
| --- | --- | --- |
| Identity/owner | `team-checkout`, `orders-api` | Không áp nhầm service |
| Profile | `http-standard@3.2.0` | Reproducibility và support |
| Requested vs resolved | Memory 1Gi, grace 60s | Thấy default/override/policy |
| Changed resources | Deployment, HPA, NetworkPolicy | Biết blast radius |
| Change type | In-place, rolling restart, recreate | Dự báo downtime |
| Quota/cost delta | CPU/memory requests, ước lượng | Quyết định capacity |
| Security effect | Exposure/binding/permission thay đổi | Kiểm tra attack surface |
| Validation | PASS/DENY/approval required | Giải thích kết luận |
| Policy/capability revision | Mã và version | Kiểm chứng sau này |
| Artifact/revision | Desired image digest, config revision | Không deploy sai bản |

### Response minh họa

~~~json
{
  "planId": "plan-942",
  "workloadRef": "component:default/orders-api",
  "environment": "dev",
  "profile": "http-standard@3.2.0",
  "changes": [
    {
      "field": "resources.memoryLimit",
      "before": "768Mi",
      "requested": "1Gi",
      "resolved": "1Gi",
      "origin": "validated-override",
      "effect": "rolling-restart"
    },
    {
      "field": "lifecycle.terminationGraceSeconds",
      "before": 45,
      "requested": 60,
      "resolved": 60,
      "origin": "validated-override",
      "effect": "pod-template-update"
    }
  ],
  "decision": "ALLOW",
  "policyVersion": "runtime-policy-v5",
  "profileVersion": "3.2.0",
  "status": "PREVIEW_ONLY"
}
~~~

Đây là **schema minh họa**; các kiểu `effect` mang tính mô tả, không phải một chuẩn chung. `PREVIEW_ONLY` không chứng minh tài nguyên đã đổi. Khi apply, backend phải kiểm tra plan còn khớp resource revision và policy hiện hành, không cho dùng plan cũ để lách quyền.

### Cảnh báo drift và tác động

Nếu desired state Git đã khác tài nguyên provider hoặc một HPA đang quản field replicas, preview phải nói rõ xung đột. Không thực hiện một patch trực tiếp khiến GitOps lập tức ghi đè lại thay đổi mà developer vừa yêu cầu.

## 22. API tự phục vụ: validate, plan, apply và audit tách biệt

Một thiết kế API có thể cung cấp các thao tác:

~~~text
POST /v1/workload-configurations/validate
POST /v1/workload-configurations/plan
POST /v1/workload-configurations/apply
GET  /v1/workload-operations/{operationId}
GET  /v1/workloads/{workloadId}/effective-configuration
~~~

Đường dẫn và tên API trên đều là **ví dụ tự định nghĩa**. Không có yêu cầu mọi IDP phải xây đúng endpoint này. Điểm quan trọng là **separation of concerns**:

- `validate` kiểm tra yêu cầu và trả lỗi cấu trúc/semantics.
- `plan` tính cấu hình được resolve, diff và ảnh hưởng mà chưa áp resource.
- `apply` xác thực lại, khóa/concurrency, ghi operation và thực hiện thay đổi.
- `operation status` cho biết đã accepted, đang thay, đã observed hay bị lỗi.
- `effective configuration` giúp đối chiếu intent, desired state và observed state.

### Kiểm soát concurrency và idempotency

Nếu hai developer cùng tăng memory và thay network binding, API cần optimistic concurrency theo `resourceVersion` hoặc cơ chế tương đương. Khi một plan dựa trên version cũ, nên trả conflict và yêu cầu re-plan, không ghi đè thay đổi mới.

Retry cùng **idempotency key + payload** phải trả lại operation cũ hoặc kết quả tương ứng; dùng cùng key với payload khác phải bị từ chối. Nếu apply timeout sau khi provider đã ghi desired state, backend phải **reconcile** thay vì gửi một lệnh cấp resource mới vô điều kiện.

### Không hứa trạng thái hoàn tất khi mới nhận yêu cầu

`202 Accepted` có nghĩa request được nhận để xử lý, không nghĩa hiệu lực runtime đã được kiểm chứng. Một operation có thể qua `VALIDATED`, `APPROVED`, `APPLYING`, `CONFIGURED`, `RUNTIME_VERIFIED` rồi `READY`, hoặc `PARTIAL_FAILURE`/`BLOCKED` kèm lý do.

## 23. Triển khai qua GitOps hay API trực tiếp: giữ nguồn sự thật rõ

Hai mô hình cập nhật thường gặp:

**GitOps/repository-owned:** nhóm ứng dụng tạo PR thay `WorkloadIntent` hoặc Helm values thuộc những extension points đã duyệt. CI validate; sau merge control plane reconcile resource. Ưu điểm là review/audit theo Git và khả năng rollback source, nhưng cần xử lý drift và ownership field.

**API-first/control-plane-owned:** developer gửi override qua portal, API lưu desired state có version và provisioner áp trực tiếp. Ưu điểm là UX nhanh và tự động, nhưng phải có audit, revision, khả năng khôi phục và không được để GitOps nguồn khác ghi đè.

**Hybrid:** portal tạo PR theo template, kèm diff/approval link; GitOps là đường apply cuối. Đây có thể là lựa chọn tốt khi source of truth ở Git và quyền production yêu cầu review.

### Tránh hai nguồn ghi cùng một field

Nếu Git quản `spec.replicas` nhưng autoscaler cũng quản replicas, controller có thể xung đột. Tương tự, nếu portal trực tiếp chỉnh memory limit nhưng Helm chart trong Git được redeploy sau đó, override có thể biến mất. Cần định nghĩa **field ownership** và **reconciliation precedence**, để người dùng không thấy “đã lưu” rồi runtime âm thầm quay lại.

### Phân loại drift

| Loại drift | Ví dụ | Xử lý |
| --- | --- | --- |
| **Desired vs observed** | Git memory 1Gi, runtime vẫn 768Mi | Xem reconciliation, rollout, permissions |
| **Supported override vs profile** | Team tự chọn grace 60s trong dải | Hợp lệ; không “sửa” về default 45s |
| **Unauthorized mutation** | Người có quyền console sửa public ingress trái policy | Alert, deny/reconcile theo quy trình |
| **Approved exception** | Quota vượt default có approval còn hiệu lực | Không báo vi phạm nếu scope đúng |
| **Provider constraint** | Requested field được accept nhưng backend bỏ qua | Không báo READY, cần sửa adapter hoặc chuyển assessment |

Đừng dùng một công cụ “converge mọi file theo template mới” để xóa customization hợp lệ. Runtime configuration phải giữ được dấu vết nguồn và hợp đồng hỗ trợ của từng override.

## 24. Customization ở nhiều môi trường cần kế hoạch rollout

Một override được chấp nhận ở dev không có nghĩa tự áp production. Platform nên hỗ trợ cấu hình theo môi trường, profile revision và kiểm tra an toàn khi promote.

### Quy trình thay đổi đề xuất

1. **Thử ở dev/sandbox:** ứng dụng chạy với cấu hình mới, kiểm tra behavior, resource và policy.
2. **Plan ở staging:** dùng artifact và runtime semantics gần production; ghi rõ khác biệt quota/traffic/dữ liệu.
3. **Review ảnh hưởng:** xác minh patch có gây rolling restart, route change, worker rebalance hay lịch job đổi không.
4. **Phê duyệt khi cần:** đặc biệt với public ingress, persistent storage, quyền, concurrency lớn hoặc production SLO.
5. **Canary/rolling update:** theo kind của workload, có tiêu chí dừng dựa SLI.
6. **Quan sát:** đọc lại provider revision, readiness, error/latency, queue lag, job outcomes.
7. **Hoàn tất/rollback:** ghi kết quả, quyết định revert hoặc roll-forward theo trạng thái runtime/dữ liệu.

### Rollback không chỉ là sửa lại YAML

- Resource limit có thể đổi bằng rolling update/recreate; rollback cần kiểm tra workload đang chạy digest/config nào.
- Queue worker đổi concurrency có thể đang giữ message in-flight; điều chỉnh lại không xóa các side effect trước đó.
- Scheduled job đổi lịch có thể đã chạy một logical period; revert cron không đảo ngược dữ liệu đã xuất.
- Network access bị thu hồi có thể làm app mất kết nối; khôi phục cần security review nếu kết nối trước đây gây rủi ro.
- Persistent volume hoặc database thay đổi có thể không phục hồi bằng Git revert.

Đối với dữ liệu có trạng thái, cần **migration, backup và rollback/roll-forward plan** riêng.

## 25. Quản lý phiên bản schema/profile và tính tương thích của override

Nền tảng có thể nâng `http-standard@3.2.0` lên `3.3.0` với mặc định khác. Không nên giả định các workload đang chạy lập tức nhận thay đổi đó.

### Những phiên bản cần tách riêng

| Phiên bản | Nó mô tả |
| --- | --- |
| Project template version | Bộ khung tạo repository ban đầu |
| Runtime intent schema version | Cách biểu đạt yêu cầu và override |
| Runtime profile version | Default, range, policy refs và contract hỗ trợ |
| Provider adapter version | Cách map intent sang Kubernetes/VM/managed runtime |
| Workload desired revision | Cấu hình ứng dụng đã được chấp nhận |
| Observed deployment revision | Cấu hình/artifact thực đang chạy |

Một project tạo từ template cũ vẫn có thể nâng runtime profile qua PR; một template mới không tự sửa workload cũ nếu không có migration/cơ chế cập nhật được định nghĩa.

### Khi thay đổi là breaking

- Một field L2 trước đây cho phép tới 10 replicas nay giảm còn 6.
- `livenessPath` trở thành platform-managed vì phát hiện misuse.
- Một loại public ingress không còn được hỗ trợ ở environment cụ thể.
- Adapter ngừng hỗ trợ timezone/schedule semantics cũ.
- Resource profile đổi đơn vị/default theo cách ảnh hưởng rollout hoặc chi phí.

Cần công bố compatibility matrix, inventory consumers, support window, deprecation notice, kiểm thử và migration path. **Không âm thầm cập nhật dải ở cùng một version** khiến audit không tái lập được vì sao một request từng hợp lệ.

### Giải quyết override đã trở nên không hợp lệ

Một workload đang dùng override hợp lệ theo v2 nhưng không đáp ứng policy mới có thể cần **grandfathering có thời hạn**, migration theo cohort hoặc action bắt buộc tùy mức rủi ro. Không nên xóa tài nguyên sản xuất lập tức chỉ vì resolver của profile mới không còn chấp nhận request cũ. Ngược lại, lỗ hổng nghiêm trọng có thể đòi enforcement ngay; cần quyết định có thẩm quyền và kế hoạch incident.

## 26. Kiểm thử extension point: đúng trường hợp cho phép và đúng trường hợp từ chối

Bộ kiểm thử customization phải bao gồm **positive, negative, boundary, concurrency và provider semantics**.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Override memory trong range, quota đủ | Pass schema/policy, plan rõ |
| Memory dưới min hoặc trên max | Deny với rule/giới hạn |
| `minReplicas > maxReplicas` | Deny validation liên trường |
| Memory request vượt limit | Deny hoặc yêu cầu chỉnh manifest |
| App dùng profile sai workload kind | Deny, gợi ý profile phù hợp |
| Profile được hỗ trợ nhưng provider thiếu capability | `UNSUPPORTED_CAPABILITY`, không bỏ qua |
| Team không sở hữu service | Deny authorization ở backend |
| Egress binding tới service của team khác không được cấp quyền | Deny, không tạo network rule |
| Public exposure cho dữ liệu confidential | Deny hoặc approval path đúng policy |
| Input chứa raw PodSpec/unknown field | Deny schema, không pass-through |
| Health path không có handler khi test | Build/integration fail hoặc rollout không READY |
| Worker concurrency quá lớn | Deny quota/downstream policy hoặc yêu cầu review |
| Batch schedule gây overlap ngoài policy | Deny hoặc điều chỉnh qua contract có kiểm chứng |
| Plan dựa trên revision cũ | Conflict và re-plan |
| Idempotency key trùng với payload khác | Conflict, không mutate |
| Approval hết hạn hoặc khác scope | Deny apply |
| GitOps/controller ghi đè field có owner khác | Drift alert và reconciliation theo ownership |
| Provider apply timeout nhưng resource đã thay | Reconcile/readback, không nhân đôi side effects |
| Rollback sau job đã ghi dữ liệu | Không tự xóa dữ liệu; workflow riêng |

### BDD: tùy chỉnh memory hợp lệ

~~~text
Given: orders-api thuộc team-checkout và dùng http-standard@3.2.0
And:   memory limit 1Gi nằm trong dải và quota còn đủ
When:  Service Owner gửi override memoryLimit=1Gi
Then:  API tạo plan hiển thị before/after và origin của giá trị
And:   policy ALLOW theo đúng owner/environment
And:   rollout được thực hiện với revision mới
And:   observed runtime cho thấy memory limit đã cập nhật
And:   operation chỉ thành READY sau khi kiểm chứng
~~~

### BDD: chống vượt quyền mạng

~~~text
Given: service orders-api chỉ có quyền internal exposure
And:   developer không có approval public ingress
When:  request yêu cầu exposure=public-approved
Then:  backend trả DENY hoặc ASSESSMENT_REQUIRED theo policy
And:   provider không tạo public gateway hay LoadBalancer
And:   audit ghi policy rule, requester và resource scope
And:   UI nêu đường xin phê duyệt chính thức
~~~

### BDD: revision race

~~~text
Given: plan P1 được tính từ workload revision R10
And:   một developer khác đã áp R11 trước đó
When:  client cố apply P1 với expectedRevision=R10
Then:  server trả conflict và không ghi đè R11
And:   developer nhận diff mới để review rồi gửi yêu cầu lại
~~~

Kiểm tra thật phải xác minh **side effects không xảy ra** khi policy từ chối, chứ không chỉ kiểm tra HTTP status. Các bài fault injection và kiểm thử policy nên chạy ở tenant/sandbox có giới hạn, không phá môi trường production.

## 27. Bảo mật: những escape hatch đặc biệt nguy hiểm

Một số khả năng kỹ thuật có thể biến extension point thành đường vượt kiểm soát:

| Escape hatch | Rủi ro | Thay thế |
| --- | --- | --- |
| Raw shell command trong runtime manifest | Command injection, exfiltration, quyền cao | Action semantics hẹp, reviewed image/entrypoint |
| HostPath/Docker socket mount | Truy cập host và nâng quyền | Runtime/service đã hỗ trợ với sandbox |
| Privileged container/root host access | Phá isolation giữa tenant | Profile chuyên biệt có security review |
| Raw IAM role/policy | Cho phép vượt quyền dữ liệu | Binding tới capability/role đã duyệt |
| Raw NetworkPolicy wildcard | Mở mạng ngoài ý muốn | Named egress/exposure profiles |
| Secrets dạng plaintext | Lộ trong repo/plan/log | Secret reference + workload identity |
| Tắt security scans/log/audit | Mất evidence và hàng rào bảo vệ | Không cho override; quy trình chính sách riêng |
| Inject arbitrary sidecar | Sidecar có network/secret/CPU mới | Sidecar catalog được review/version hóa |
| Custom scheduler event không rõ | Run trùng, deadline và retention sai | Schedule contract typed và provider adapter |

Nếu thật sự có nhu cầu dùng image, driver, proxy hoặc sidecar đặc biệt, đó có thể là **một platform capability mới** chứ không phải một trường `extraYaml`. Khi có quá nhiều tình huống cần “đường thoát”, đội platform nên đánh giá lại sản phẩm thay vì nới quyền vô hạn.

### Hợp đồng plugin/extension

Một extension có code thực thi nên có owner, version, source/provenance, input/output schema, declared capabilities, sandbox, quota, logs và khả năng revoke. Việc một plugin được cài đặt trong platform không có nghĩa mọi developer đều được gọi plugin đó với credential quản trị.

## 28. Catalog và telemetry cần phân biệt customization hợp lệ với vi phạm

Service catalog nên hiển thị cho mỗi workload: **profile/version**, các override đang có, environment, owner, desired revision, observed revision, support level, phê duyệt/ngoại lệ còn hiệu lực và đường tới runbooks/metrics.

### Một bảng trạng thái hữu ích

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `DEFAULT_PROFILE` | Không có override, dùng giá trị chuẩn | Không cần hành động |
| `SUPPORTED_OVERRIDE` | Override trong dải và đã áp | Tiếp tục theo dõi metrics |
| `APPROVAL_PENDING` | Thay đổi vượt dải cần review | Xem plan/evidence |
| `APPROVED_EXCEPTION` | Ngoại lệ scoped, còn hiệu lực | Theo dõi expiry/review |
| `POLICY_DENIED` | Request không được phép | Đọc rule, chọn profile/path đúng |
| `RUNTIME_DRIFT` | Desired và observed khác nhau | Kiểm tra provider/reconciler |
| `UNSUPPORTED_LEGACY` | Override cũ không còn được hỗ trợ | Migrate hoặc xin thời gian chuyển đổi |
| `UNKNOWN` | Inventory thiếu hoặc quá cũ | Reconcile, không tự tuyên bố compliant |

**Không đánh dấu mọi customization là drift.** Một `memoryLimit=1Gi` được platform hỗ trợ là cấu hình hợp lệ, dù khác default 768Mi. Ngược lại, thay đổi trực tiếp qua console mà bỏ qua policy có thể là drift nguy hiểm.

### Dữ liệu nào không nên đưa lên catalog?

Không hiển thị secret value, token, private endpoint nhạy cảm ngoài quyền, raw logs có thông tin cá nhân hoặc toàn bộ audit payload không được phân quyền. Catalog nên link tới nguồn dữ liệu có quyền truy cập thích hợp và ghi `observedAt` để biết độ mới của thông tin.

## 29. Metrics: ranh giới hỗ trợ có đang giúp developer hay không?

Đội nền tảng có thể quản lý extension points như một sản phẩm bằng các chỉ số sau:

| Metric | Ý nghĩa | Tín hiệu hành động |
| --- | --- | --- |
| Profile adoption | Bao nhiêu workload dùng profile nào | Cần duy trì profile nào? |
| Supported override rate | % workload dùng L1/L2 hợp lệ | Mặc định có phù hợp thực tế? |
| Override field frequency | Memory, concurrency, health, network thường đổi bao nhiêu | Có nên cải tiến default? |
| Policy denial rate theo rule | Lỗi cấu hình hay giới hạn rủi ro | Form/help text/guardrails cần sửa? |
| Approval lead time | Bao lâu một ngoại lệ hợp lệ được giải quyết | Có đang tạo ticket bottleneck? |
| Exception age/renewal | Ngoại lệ tồn đọng lâu | Cần product hóa capability hoặc thu hồi |
| Time from plan to verified runtime | Tốc độ triển khai self-service | Workflow có mắc ở approval/apply? |
| Drift rate | Số desired/observed mismatch | Field ownership/reconciliation có vấn đề? |
| Incidents after override | Lỗi/rollback sau thay đổi | Dải hỗ trợ có quá rộng hoặc test thiếu? |
| Provider capability rejection | Request hợp lệ về schema nhưng provider không hỗ trợ | Capability registry cần cập nhật |
| Developer satisfaction | Mức rõ ràng của preview, errors, hỗ trợ | DX có tốt hơn ticket/manual console? |

Tránh metric labels có cardinality cao như request ID, user email, repo URL hoặc resource ID ngẫu nhiên. Chi tiết theo operation nằm trong audit logs có phân quyền. Đừng dùng chỉ số override nhiều làm bằng chứng chắc chắn profile sai: một workload đặc thù có thể điều chỉnh hợp lý; cần kết hợp phỏng vấn và dữ liệu SLI.

### Khi có nhiều yêu cầu ngoài dải

Ví dụ một nửa các đội xin grace 240 giây vì các API cung cấp streaming. Đừng chỉ tăng max cho tất cả. Hãy xem nguyên nhân: có thể cần một **`http-streaming` profile** với drain, gateway timeouts và test riêng. Đây là một năng lực mới được hỗ trợ, thay vì thay đổi dải của mọi HTTP workload.

## 30. Tình huống tổng hợp: Checkout tự điều chỉnh nhưng không vượt guardrails

**Bối cảnh:** đội Checkout tạo `orders-api` từ golden path của IDP; ứng dụng đã chạy production. Team phát hiện p99 latency tăng khi CPU throttling và một số request bị cắt lúc deploy. Song song, worker xử lý thanh toán cần tăng throughput và job đối soát cần đổi lịch.

### A. Điều chỉnh `orders-api` trong dải

**Yêu cầu:** tăng CPU request hoặc đổi profile, tăng memory limit và termination grace phù hợp thời gian xử lý hợp lệ. Developer truy cập portal, xem profile `http-standard@3.2.0` và preview. API đối chiếu quota, provider capability, rollout semantics và thông báo resource/cost delta.

**Kiểm thử:** app có handler `SIGTERM`, readiness đổi sang not-ready, drain giữ request đang xử lý trong deadline. Load test kiểm tra throttling và latency. Sau khi merge/áp, deployment observed revision có giá trị mới; SLI được quan sát trong canary.

**Trách nhiệm:** Platform Team đảm bảo override được áp đúng và runtime có cơ chế drain; Checkout đảm bảo ứng dụng xử lý signal, request deadline và behavior nghiệp vụ.

### B. Worker tăng concurrency có giới hạn

**Yêu cầu:** `payment-events-worker` muốn `maxConcurrency=16` và `maxReplicas=8`. Backend có thể chấp nhận về schema, nhưng còn phải kiểm tra downstream database connection pool, broker bindings và profile/quota.

**Kiểm thử:** dùng message có business key và lỗi giả lập sau commit trước ack để chứng minh redelivery idempotent. Theo dõi lag, retry, DLQ và database saturation. Nếu DB quá tải trong canary, rollback cấu hình và điều chỉnh concurrency; không tự tăng vô hạn.

### C. Scheduled job đổi giờ chạy

**Yêu cầu:** `daily-reconciliation` chuyển từ 02:00 sang 03:00 UTC để tránh một window bảo trì. IDP preview lịch, timezone, concurrency, deadline và tác động lên kỳ nghiệp vụ.

**Kiểm thử:** run kỳ hiện tại không bị chạy hai lần; scheduler không tạo overlap ngoài policy; job có logical period key và run outcome. Việc revert cron không xóa business data đã xuất.

### D. Public ingress bị từ chối

**Yêu cầu:** developer muốn bật `public` cho `orders-api` bằng cách sửa YAML. Profile hiện hành chỉ hỗ trợ `none` hoặc `internal` và dữ liệu hiện có chưa được phê duyệt công khai.

**Xử lý:** portal/API trả `POLICY_DENIED` hoặc quy trình `partner/public exposure assessment`, không tạo LoadBalancer public. Nếu thực sự cần public API, team cung cấp bản đánh giá rủi ro, auth/TLS/rate limit và approval; platform có thể phát hành profile mới phù hợp.

### E. Nâng profile sau khi xuất hiện nhu cầu lặp lại

Nhiều team liên tục xin memory lớn hơn nhưng đều có kết quả test tốt. Platform xem metrics/feedback, bổ sung preset `http-medium` hoặc phiên bản profile mới với dải được kiểm chứng. Các workload cũ **không tự bị sửa ngầm**; inventory và migration PR/rollout được quản lý riêng.

### Bảng tổng kết quyết định

| Yêu cầu | Self-service | Phải kiểm tra thêm | Nếu không đạt |
| --- | --- | --- | --- |
| Memory 1Gi trong dải | Có | Quota, performance, rollout | Chọn profile khác hoặc giảm phạm vi |
| Grace 60s trong dải | Có | Signal/drain và runtime cap | Hướng dẫn sửa app/kiểm thử |
| Worker concurrency 16 | Có điều kiện | Broker semantics, downstream quota | Đề xuất mức thấp hơn hoặc assessment |
| Job 03:00 UTC | Có điều kiện | Missed/overlap và business period | Review migration lịch |
| Public ingress | Không tự mở | Security/data approval và gateway | Deny, giữ network private |
| Raw privileged PodSpec | Không | Rủi ro isolation/tenant | Thiết kế capability khác nếu có nhu cầu hợp lệ |

## 31. Checklist thiết kế khả năng điều chỉnh an toàn

### Hợp đồng và schema

- [ ] Mỗi field có chủ sở hữu, type, default, range, version và hành vi khi không hỗ trợ.
- [ ] Phân biệt application-owned, supported override, platform-managed, approval-required và forbidden.
- [ ] Có validation liên trường và theo workload kind, environment, identity/provider.
- [ ] Field không nhận unknown input, raw command hoặc provider escape hatch thiếu kiểm soát.
- [ ] Profile/adapter có compatibility matrix và support/deprecation policy.

### Bảo vệ khi áp dụng

- [ ] API xác thực caller và owner thật, không tin `ownerRef` trong payload.
- [ ] Quota, placement, policy và provider capability được kiểm tra lại khi apply.
- [ ] Network bindings tham chiếu đối tượng được duyệt và có quyền, không mở wildcard tùy ý.
- [ ] Image, workload identity, secret reference và audit controls không thể bị tắt bằng override.
- [ ] Phê duyệt gắn chính xác diff, resource, environment, thời hạn và policy version.
- [ ] Có optimistic concurrency/idempotency và cơ chế reconcile timeout/partial failure.

### Trải nghiệm và vận hành

- [ ] Developer thấy preview trước/sau, nguồn giá trị, cost impact và loại rollout.
- [ ] GitOps/API/control plane có source of truth và field ownership rõ.
- [ ] Catalog hiển thị supported overrides, observed revision, drift và support route.
- [ ] Có canary/fault tests cho health/drain, worker concurrency, schedule và networking.
- [ ] Có rollback/roll-forward plan đúng loại thay đổi; dữ liệu được bảo vệ khi có trạng thái.
- [ ] Theo dõi denial, exception lead time, drift, incident rate và phản hồi DX.
- [ ] Những ngoại lệ lặp lại được xem xét để xây thành capability được hỗ trợ.

### Câu hỏi tự luyện

1. Một developer muốn đổi termination grace từ 45 lên 90 giây. Chỉ cần kiểm tra `min/max` đã đủ chưa? Tại sao?
2. Vì sao `maxReplicas=8` có thể hợp lệ về schema nhưng vẫn bị từ chối bởi quota hoặc downstream capacity?
3. Khi team muốn gọi API nội bộ khác, vì sao network binding từ catalog an toàn hơn raw CIDR?
4. Nếu provider bỏ qua một field override nhưng API trả thành công, hợp đồng nào đã bị vi phạm?
5. Khi profile mới hạ giới hạn max replicas, những workload cũ đang dùng giá trị hợp lệ trước đây cần xử lý ra sao?
6. Tại sao một approval public ingress không được dùng lại cho một workload/environment khác?
7. Làm cách nào phân biệt override hợp lệ với runtime drift khi GitOps và HPA cùng quản lý một field?
8. Khi 70% dịch vụ cần streaming grace dài, nên mở max cho mọi API hay xây profile chuyên biệt? Cần bằng chứng gì?

**Kết luận:** cho phép nhóm ứng dụng điều chỉnh trong phạm vi được hỗ trợ không phải chuyện thêm thật nhiều field vào YAML. Đó là **thiết kế ranh giới tự chủ**: developer được chọn những tham số ảnh hưởng trực tiếp tới ứng dụng trong dải đã kiểm chứng; platform giữ các control chung và cung cấp extension points có schema, policy, version, preview, audit cùng cơ chế rollback. Khi kết nối hợp đồng này với project templates, self-service API, service catalog và runtime observability, IDP có thể vừa trao quyền cho developer, vừa bảo vệ sự ổn định và tính nhất quán của nền tảng thực thi.
