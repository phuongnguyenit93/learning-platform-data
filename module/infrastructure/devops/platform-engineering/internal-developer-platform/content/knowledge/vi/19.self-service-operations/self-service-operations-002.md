# Cung cấp thao tác đổi cấu hình, mở rộng và khởi động lại có giới hạn

## Mục tiêu bài học

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như một **sản phẩm nội bộ**. Developer có thể tự tạo dịch vụ bằng template, đăng ký qua service catalog, yêu cầu tài nguyên qua self-service API, triển khai theo golden path và vận hành với các chính sách bảo vệ. Tuy nhiên, dịch vụ không ngừng thay đổi sau lần triển khai đầu tiên. Ngày hôm sau, người dùng phải điều chỉnh cấu hình, tăng hoặc giảm năng lực và đôi khi khởi động lại workload để khôi phục hoạt động.

Ba việc tưởng như đơn giản này thường là nguồn gốc của sự cố nếu IDP chỉ cung cấp các nút gọi lệnh trực tiếp:

- Đổi nhầm cấu hình production có thể gây gián đoạn hoặc làm thay đổi hành vi nghiệp vụ.
- Tăng replicas không kiểm soát có thể vượt quota, làm quá tải database hoặc xung đột với autoscaler.
- Restart đồng loạt có thể khiến dịch vụ mất toàn bộ instance khỏe, gián đoạn tác vụ hoặc mất state chưa lưu.
- Thao tác tạm qua CLI có thể bị GitOps controller ghi đè, gây nhầm lẫn về trạng thái thật.
- Quyền thực thi quá rộng có thể biến portal thành đường vòng bỏ qua kiểm soát môi trường.

Bài học tập trung vào đề bài **“Cung cấp thao tác đổi cấu hình, mở rộng và khởi động lại có giới hạn”** trong chương **Vận hành tự phục vụ**, không cố biến IDP thành bảng điều khiển quản trị hạ tầng tùy ý.

Sau bài học, bạn có thể:

1. Phân biệt chính xác **configuration update**, **horizontal/vertical scaling**, **autoscaling policy change** và **restart** về tác động và cách kiểm chứng.
2. Định nghĩa **action contract** cho ba loại thao tác với target, tham số, phạm vi hỗ trợ, giới hạn, quyền, điều kiện trước và kết quả cần đạt.
3. Thiết kế **preview/dry-run, version check, idempotency, locking, audit và workflow bất đồng bộ** an toàn.
4. Xác định **chủ sở hữu cấu hình** trong GitOps và cách giữ declared state nhất quán với observed state.
5. Xử lý các đặc thù của API stateless, queue worker, batch job và stateful workload khi scale/restart.
6. Bổ sung guardrails theo môi trường, quota, reliability, bảo mật, chi phí và tần suất thao tác.
7. Kiểm thử tình huống thành công, thất bại và thao tác cạnh tranh; đo **outcome người dùng** thay vì số lượt bấm nút.

**Tình huống xuyên suốt:** Dịch vụ **inventory-api** thuộc **team-inventory**, được tạo từ golden path HTTP API. Đội muốn chỉnh kích thước batch xử lý, tăng giới hạn replicas trước đợt traffic lớn và restart có kiểm soát khi một lỗi cần tái tạo runtime. Bên cạnh đó, một **notification-worker** tiêu thụ hàng đợi cho thấy vì sao các hành động giống tên nhưng có semantics khác với HTTP API.

Các tên API, cấu hình và con số trong ví dụ đều **giả định để học thiết kế**. Hãy thay bằng profile, policy, cách thực thi và giới hạn đã được kiểm chứng trong tổ chức.

## 1. Từ nút thao tác đến kết quả vận hành người dùng cần đạt

### 1.1. Ba user jobs và khác biệt căn bản

| Việc người dùng nói | Điều họ thực sự muốn | Không đủ để xem là thành công |
|---|---|---|
| “Đổi cấu hình” | Áp một giá trị hợp lệ vào đúng dịch vụ/môi trường, hành vi mới hoạt động và còn khả năng quay lại | API lưu giá trị mới nhưng workload vẫn đọc giá trị cũ |
| “Tăng quy mô” | Có đủ capacity để đáp ứng tải trong quota và giới hạn chi phí, không làm service mất ổn định | Manifest ghi replicas=8 trong khi chỉ có 3 instance khỏe |
| “Khởi động lại” | Làm mới runtime hoặc khôi phục một lỗi có nguyên nhân xác định, giảm tác động đến người dùng | Controller đã nhận lệnh restart nhưng mọi instance đều unavailable |

**Thao tác thành công về kỹ thuật** và **vấn đề nghiệp vụ đã được giải quyết** cần được đo riêng. Tăng replica có thể được áp dụng đúng nhưng p95 latency vẫn cao vì bottleneck nằm ở database. Nền tảng có thể xác nhận năng lực được cấp đúng, đồng thời đưa ra tín hiệu ứng dụng chưa cải thiện để người dùng tiếp tục chẩn đoán.

### 1.2. Những việc nằm ngoài ba thao tác này

Không được ngầm biến action đổi config/scale/restart thành đường cho các việc khác có rủi ro cao:

- **Secret rotation:** thay credential theo quy trình phát hành, phân phối, kiểm tra consumer và thu hồi riêng.
- **Database restore:** phục hồi dữ liệu với RPO/RTO, consistency và phê duyệt; không tương đương restart database.
- **Rollback release:** chuyển về artifact/config version cũ và phải xét tương thích schema dữ liệu.
- **Mở rộng quyền IAM/network:** là thay đổi kiểm soát truy cập, không phải cấu hình ứng dụng không nhạy cảm.
- **Nâng version runtime:** có thể cần migration và compatibility test, không chỉ restart.
- **Chạy command tùy ý trong container:** không phải một self-service action mặc định.

IDP có thể cung cấp những việc trên qua **hợp đồng độc lập** nếu được hỗ trợ, nhưng cần ghi rõ đường chuyển sang action thích hợp thay vì bổ sung trường “custom command” không kiểm soát.

### 1.3. Trục phân loại theo rủi ro

| Chiều | Thường ít rủi ro hơn | Cần kiểm soát mạnh hơn |
|---|---|---|
| Môi trường | Sandbox/dev cô lập | Production, hệ thống critical |
| Loại tài nguyên | Stateless API với nhiều instance khỏe | Singleton, stateful worker, database |
| Tác động | Config flag không nhạy cảm trong giới hạn | Network exposure, quyền, hành vi giao dịch |
| Phạm vi | Một service/environment | Nhiều service hoặc dependency dùng chung |
| Khả năng đảo | Khôi phục một giá trị config cũ | Thao tác sinh side effect hoặc thay đổi dữ liệu |
| Mức tín hiệu | Có health/metrics rõ, rollback đã thử | Không có telemetry hoặc recovery chưa kiểm chứng |
| Điều kiện tải | Có capacity dự phòng, traffic bình thường | Cao điểm traffic, incident hoặc quota gần giới hạn |

Phân loại này là **mẫu đánh giá**, không phải quy tắc chấp thuận tự động. Mức rủi ro phải được tính từ actor, action, target, environment, trạng thái thực, dữ liệu và phạm vi thay đổi.

## 2. Các bất biến phải giữ trong mọi thao tác được hỗ trợ

Dù UI gọi là “Quick action”, backend phải duy trì các điều kiện tối thiểu:

1. **Đúng đối tượng:** target được xác minh bằng service ID, environment, resource reference có thẩm quyền; không chọn theo tên hiển thị không duy nhất.
2. **Đúng quyền:** danh tính người yêu cầu, team owner, action, môi trường và resource được kiểm tra; quyền không suy ra chỉ từ việc mở được catalog.
3. **Đúng hợp đồng:** chỉ dùng action/version/parameter nằm trong support matrix của runtime/path và môi trường.
4. **Đúng chính sách:** giới hạn an ninh, quota, phân loại dữ liệu, change control vẫn được thực thi qua API và lớp thực thi.
5. **Không gây thay đổi kép vô ý:** request có idempotency, target revision và cơ chế xử lý các operation xung đột.
6. **Có giải thích tác động:** người dùng nhìn thấy cấu hình trước/sau, ảnh hưởng và đường xử lý nếu không đạt.
7. **Có bằng chứng:** action trả operation ID, audit actor, timestamps, resolved resource, desired/effective state và kết quả.
8. **Có cách chẩn đoán:** lỗi chỉ rõ mã, điều kiện bị chặn, bước thất bại và người hỗ trợ; không lộ secret.
9. **Có trạng thái cuối đáng tin:** chỉ ghi SUCCEEDED khi kiểm chứng theo hợp đồng đạt, không chỉ khi lệnh provider được tiếp nhận.
10. **Không che các side effect:** điều chỉnh capacity hay restart không được quảng bá là hoàn tác được mọi thay đổi dữ liệu, connection hoặc traffic.

**Giới hạn thao tác** không chỉ là giới hạn số replicas. Nó bao gồm quyền, tham số, môi trường, số lần, thời gian, tác động, điều kiện chạy và khả năng hỗ trợ.

## 3. Action catalog và hợp đồng self-service cho ba thao tác

### 3.1. Các action có ngữ nghĩa hẹp

Nên phân biệt các action có tên rõ:

| Action ID minh họa | Intent | Kết quả chính |
|---|---|---|
| **app.config.update** | Đổi một nhóm config key được phép trên một scope xác định | Config version/effective value đúng, ứng dụng đã nhận |
| **app.capacity.adjust** | Đổi resource profile hoặc min/max capacity trong phạm vi | Desired và actual capacity hội tụ, health pass |
| **app.autoscaling.update** | Đổi chính sách tự mở rộng | Autoscaler spec đúng, metrics có thể quan sát |
| **app.restart.rolling** | Tái khởi động từng phần một deployment có hỗ trợ | Tất cả instance được làm mới, availability đạt guardrail |
| **worker.restart.graceful** | Khởi động lại consumer có drain/rebalance | Không mất hoặc xử lý trùng ngoài semantics chấp nhận |
| **job.retry-run** | Thực thi lại một job theo idempotency/dữ liệu cho phép | Job mới hoàn tất đúng contract |

Hai action cuối được nêu để chỉ rõ **không nên tái sử dụng một nút restart cho mọi workload**. Nền tảng có thể hỗ trợ ít loại hơn nếu chưa có đủ kiểm chứng.

### 3.2. Hợp đồng hành động tối thiểu

Một action definition cần có:

- **actionId + contractVersion**: API và hành vi có phiên bản.
- **Target kinds + path/runtime versions**: service/worker/managed resource được hỗ trợ; môi trường và điều kiện.
- **Parameters**: schema kiểu dữ liệu, danh sách, giới hạn, ràng buộc giữa trường.
- **Eligibility & preconditions**: health/revision/quota/metrics, quy tắc khi incident.
- **Authorization & approval**: role/owner, phân quyền theo scope, duyệt theo risk.
- **Preview**: current/effective diff, cảnh báo rủi ro, hướng khôi phục và TTL.
- **Execution**: idempotency, consistency lock, timeout, retry và cancellation semantics.
- **Verification**: điều kiện SUCCEEDED, cửa sổ quan sát, error codes.
- **Recovery**: rollback config khi có thể, trách nhiệm nếu partial failure.
- **Support**: owner, runbook, tracing/audit và trạng thái vòng đời action.

Ví dụ bản khai báo mang tính minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: ActionDefinition
metadata:
  id: app.capacity.adjust
  version: "1.0"
spec:
  purpose: "Adjust capacity within approved limits"
  targets:
    kinds: [http-service]
    environments: [dev, staging, production]
  parameters:
    profile: [small, medium, large]
    minReplicas:
      type: integer
      minimum: 1
      maximum: 10
    maxReplicas:
      type: integer
      minimum: 1
      maximum: 20
  validation:
    requireMinLessOrEqualMax: true
    requireQuotaHeadroom: true
    requireCompatibleAutoscaler: true
    requireNoConflictingOperation: true
  safety:
    previewRequired: true
    targetRevisionRequired: true
    approvalByRiskPolicy: true
  execution:
    mode: async
    idempotency: required
    verification: runtime-and-health
  support:
    owner: team-platform-runtime
    runbookRef: /docs/day2/adjust-capacity
~~~

**Đây không phải schema tiêu chuẩn của một IDP hay Kubernetes.** Validation phụ thuộc loại workload và giá trị thực ở từng môi trường. Cho phép maxReplicas=20 trong schema **không có nghĩa** mọi team đều đủ quota; quota phải được kiểm tra theo target và thời điểm thực hiện.

### 3.3. Shared envelope, action-specific payload

Một self-service API có thể dùng envelope thống nhất:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "staging",
  "actionId": "app.config.update",
  "actionVersion": "1.0",
  "targetRevision": "cfg-rv-48",
  "parameters": {
    "changes": [
      {"key": "INVENTORY_SYNC_BATCH_SIZE", "value": 200}
    ]
  },
  "reason": "Improve staging batch throughput"
}
~~~

Nhưng mỗi action cần **schema và DoD riêng**, không nên nhận một object bất kỳ rồi chuyển nguyên xuống hạ tầng. Cùng envelope có thể dùng cho CLI, portal và automation để tránh hành vi khác nhau giữa các bề mặt.

## 4. Đổi cấu hình với phạm vi được quản lý

### 4.1. Phân loại cấu hình trước khi cho self-service

| Nhóm | Ví dụ | Hình thức đề xuất |
|---|---|---|
| **Config nghiệp vụ không nhạy cảm** | Batch size, timeout trong giới hạn, verbosity an toàn | Typed parameter, preview và validation |
| **Feature flag** | Bật một luồng thử nghiệm, tỷ lệ traffic tính năng | Flag management với targeting/version và audit |
| **Runtime resource config** | CPU/memory, pool size có phụ thuộc tài nguyên | Capacity action/profile; kiểm tra cross-constraints |
| **Environment integration** | Endpoint dependency, routing profile | Capability reference; policy/network/dependency review |
| **Secret/credential** | API token, password, certificate | Secret reference và rotation workflow riêng |
| **Security/platform-owned config** | IAM, network policy, scan gate, audit | Không cho sửa bằng config app; action chuyên biệt hoặc bị cấm |
| **Code/binary behavior** | Framework version, module được build | Release/migration, không coi như sửa một biến |

Một ô **key/value tự do** cho mọi biến có thể trở thành đường né policy hoặc gây drift. Nên dùng **registry cấu hình** với schema, owner, giá trị hợp lệ, default và semantics khi áp.

### 4.2. Schema per key: type, range và relationship

Ví dụ một cấu hình mang ý nghĩa ứng dụng:

~~~yaml
# Bảng schema do IDP định nghĩa; không phải manifest triển khai.
service: inventory-api
configContractVersion: "2"
allowedKeys:
  INVENTORY_SYNC_BATCH_SIZE:
    type: integer
    minimum: 10
    maximum: 500
    default: 100
    allowedEnvironments: [dev, staging, production]
    propagation: rolling-redeploy
    ownedBy: team-inventory
  REQUEST_TIMEOUT_MS:
    type: integer
    minimum: 100
    maximum: 30000
    default: 3000
    propagation: rolling-redeploy
    crossConstraints:
      - "must not exceed upstream deadline policy"
  INVENTORY_DEBUG_LOGGING:
    type: boolean
    default: false
    propagation: dynamic-if-supported
    maxEnableDurationMinutes: 60
    restrictedInProduction: true
denyUnknownKeys: true
~~~

Các con số chỉ minh họa; cần dựa vào hiểu biết về downstream, bộ nhớ, throughput và chính sách. Một timeout 30 giây có thể không phù hợp với API upstream chỉ chờ 5 giây. **Schema đơn trường không thay kiểm tra quan hệ chéo và hiệu năng thực tế**.

**Không nên dùng allowlist của portal làm bảo vệ duy nhất:** CLI và API trực tiếp cũng phải bị từ chối khi key ngoài contract, không đủ quyền hoặc vượt policy.

### 4.3. Cấu hình có hiệu lực khác cấu hình được yêu cầu

IDP cần tách:

- **Requested**: người dùng gửi giá trị gì.
- **Defaulted**: hệ thống áp giá trị mặc định theo profile nào.
- **Desired**: cấu hình đã được ghi nhận làm mục tiêu điều khiển.
- **Observed/effective**: cấu hình runtime đang dùng thật.
- **Verified**: ứng dụng đã nhận giá trị mới và các bài kiểm tra bắt buộc đạt.

Ví dụ portal không nên báo “config applied” chỉ khi config repository đã merge. Nếu ứng dụng chỉ đọc biến môi trường lúc startup, nó có thể vẫn chạy giá trị cũ. Ngược lại, feature flag có thể cập nhật động nhưng cần xác minh propagation theo capability tương ứng.

### 4.4. Hot reload hay rolling redeploy?

| Cơ chế | Khi nào nên dùng | Điều kiện xác minh |
|---|---|---|
| **Dynamic update** | App/SDK hỗ trợ cập nhật runtime, có contract | Effective version/flag đã đổi trên các consumer mong muốn |
| **Rolling redeploy** | App đọc env/config khi khởi động | Release/config revision mới, các instance healthy |
| **Canary config rollout** | Config có tác động đáng kể và workload hỗ trợ | Nhóm canary qua health/SLI rồi mới mở rộng |
| **Scheduled change** | Cần cửa sổ thay đổi/phê duyệt | Scope, thời điểm, timezone và quyền khi thực thi |
| **Reconcile GitOps** | Repo là source of truth | Commit/version được áp và drift được xử lý |

**Đừng ghi propagation=dynamic nếu ứng dụng chưa hỗ trợ.** Sửa ConfigMap hoặc secret reference không tự bảo đảm process nhận cấu hình mới; phải có loader/watch hoặc restart/redeploy phù hợp và được kiểm tra.

### 4.5. GitOps: một nguồn ghi có thẩm quyền

Nếu Git repository được chọn làm **desired state**, portal không nên sửa trực tiếp workload rồi để GitOps controller ghi đè ngay sau đó. Có hai mô hình cần phân biệt:

1. **PR-based change:** action tạo pull request cập nhật config đã khai báo; policy/test/review theo yêu cầu rồi reconciler áp. Trạng thái action nên tách **PR_CREATED → APPROVED/MERGED → RECONCILING → VERIFIED**.
2. **Managed configuration API:** nền tảng sở hữu một config store/API được controller tham chiếu; thay đổi qua API có audit và reconciliation rõ. Git không đồng thời quản lý chính các trường đó theo cách xung đột.

Thao tác khẩn cấp tạm thời bên ngoài source of truth chỉ hợp lệ nếu tổ chức có **quy trình override với TTL, audit, người phê duyệt và reconciliation về trạng thái chuẩn**. Không thể dùng “force update runtime” làm con đường self-service thường lệ.

### 4.6. Config rollback không đồng nghĩa đảo ngược side effect

Quay batch size từ 200 về 100 không hoàn tác những message đã xử lý. Bật một flag thay đổi cách ghi database có thể tạo dữ liệu mà version cũ không đọc được. Hợp đồng cần ghi:

- Có thể khôi phục **giá trị cấu hình** trước đó không?
- Ứng dụng/version nào tương thích với giá trị cũ?
- Có tác động dữ liệu, cache, queue hoặc traffic nào không thể undo?
- Cần chờ hết request/job đang xử lý hay có thể apply tức thì?
- Làm sao kiểm tra hành vi sau khôi phục?

## 5. Mở rộng năng lực có giới hạn: horizontal, vertical và autoscaling

### 5.1. Chọn đúng loại tăng năng lực

**Horizontal scaling:** đổi số replica/worker hoặc khoảng min/max. Thường giúp song song hóa nếu workload stateless hoặc partitionable.

**Vertical scaling:** đổi CPU/memory/profile. Có thể buộc recreate pod/process; phải kiểm tra quota, capacity và startup/shutdown.

**Autoscaling policy:** đổi target metric, min/max, giới hạn tốc độ tăng/giảm. Thao tác này khác yêu cầu “thêm 2 replica tức thì”.

**Managed capability scaling:** database/storage/queue có cơ chế riêng; capacity action của API không tự áp cho database hoặc broker.

| Workload | Đòn bẩy thường gặp | Điều kiện kỹ thuật phải chứng minh |
|---|---|---|
| Stateless HTTP API | Replicas, CPU/memory, autoscaling target | Load balancer, readiness, downstream saturation |
| Queue worker | Consumers/concurrency, partition awareness | Handler idempotency, queue lease/ack, retry/DLQ |
| Scheduled batch | Memory/CPU, job parallelism, concurrency policy | Output integrity, quota, scheduler capacity |
| Stateful stream | Operators/parallelism và state rebalance | Checkpoint/recovery/ordering semantics |
| Managed DB | Provider instance/storage class | Backup, I/O, maintenance window, availability |

### 5.2. Min/max constraints và kiểm tra quota

Ở thời điểm preview và execution, nền tảng cần kiểm tra:

- minReplicas phải không lớn hơn maxReplicas.
- Mọi giá trị nằm trong giới hạn profile/path và quyền team.
- Quota CPU/memory và giới hạn ngân sách được quản lý nếu có.
- Node/region capacity và các constraint scheduling khi có khả năng quan sát.
- HPA/autoscaler đang sở hữu trường nào; có conflict với manual scaling không.
- Availability: có đủ instance khỏe trong rollout/resource update không.
- Dependency constraints: database connections, queue partitions, API rate limits, license.
- Điều kiện production: change windows, phê duyệt theo rủi ro và tín hiệu health.

**Quota pass không chứng minh có capacity vật lý để schedule ngay.** Vì vậy kết quả phải được xác minh sau khi controller reconcile, và timeout cần trả tình trạng cụ thể.

### 5.3. Autoscaler và thao tác scale thủ công

Trong Kubernetes, khi Horizontal Pod Autoscaler (HPA) đang điều khiển quy mô của một Deployment, sửa thủ công giá trị replicas có thể nhanh chóng bị HPA điều chỉnh lại. IDP không nên tạo ảo giác một nút “Scale to 8” là thay đổi bền vững nếu HPA đang hoạt động.

Những lựa chọn hợp lý hơn:

- **Adjust autoscaling bounds:** đổi min/max trong giới hạn có hiệu lực, qua source of truth.
- **Temporary capacity floor:** nâng mức sàn với TTL nếu capability hỗ trợ và có cách hoàn nguyên.
- **Adjust scaling signals:** thay target metric chỉ khi có owner, kiểm chứng và guardrail.
- **Manual fixed replicas:** chỉ với workload không được autoscaler quản lý hoặc contract cho phép một chế độ riêng rõ ràng.

Không cho đồng thời hai bộ điều khiển ghi một trường mà không có ownership rõ. Khi dùng event-driven autoscaler, có thể thêm ràng buộc queue lag, activation threshold, scale-to-zero hoặc grace period theo capability; các tham số đó **không giống nhau giữa mọi loại workload**.

### 5.4. Ví dụ Kubernetes để hiểu ranh giới

~~~yaml
# Ví dụ kỹ thuật để minh họa; phải thử trên cụm và phiên bản thực tế.
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inventory-api
  namespace: inventory-staging
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inventory-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

HPA sử dụng metrics và resource requests thích hợp. **Đừng giả định chỉ tạo HPA là đã có CPU metrics hoạt động**: phải kiểm tra metrics pipeline, CPU requests, quyền controller, điều kiện scale và behavior khi metrics không có.

Để yêu cầu nâng min/max, IDP nên sửa **giá trị HPA mong muốn qua cơ chế quản lý đã công bố**, không đơn thuần gửi một lệnh scale Deployment trong khi HPA vẫn sở hữu replicas. Các trường resource profile có thể cần cập nhật Deployment và gây rollout; hai hành động cần được phản ánh riêng trong preview.

### 5.5. Tăng quy mô không tự giải quyết bottleneck

Giả sử inventory-api có 4 replicas, CPU 90%, nhưng database cũng đạt giới hạn connection pool. Tăng lên 10 replicas có thể:

- Tăng tổng kết nối tới database và làm quá tải nhanh hơn.
- Tăng chi phí và cạnh tranh CPU/memory trong cluster.
- Giúp throughput nếu bottleneck thật nằm ở CPU ứng dụng.
- Không cải thiện latency nếu downstream/lock là nút thắt.

Một UX tốt hiển thị signal liên quan và cảnh báo **“Giới hạn này cần được đánh giá cùng dependency”**, không tự động khẳng định scale sẽ giảm latency.

### 5.6. Chứng minh scale thành công ở nhiều tầng

1. **Accepted:** request hợp lệ, có quyền, trong quota.
2. **Desired updated:** config/autoscaler/profile mới được ghi đúng.
3. **Observed reconciled:** controller/runtime quan sát giá trị có hiệu lực.
4. **Healthy:** các instance mới ready, availability không vi phạm điều kiện.
5. **Workload outcome:** service tiếp tục đáp ứng các metric chính; kết quả kinh doanh có thể cần quan sát lâu hơn.

Tùy action contract, SUCCEEDED có thể yêu cầu ba hoặc bốn điều kiện đầu; phải công bố mức xác minh, tránh ngầm hứa giải quyết mọi vấn đề hiệu năng. Có thể hiển thị thêm trạng thái **POST_CHANGE_OBSERVING** để theo dõi SLI sau thay đổi.

## 6. Khởi động lại có giới hạn: lựa chọn cuối sau chẩn đoán

### 6.1. Restart dùng để làm gì và không dùng để làm gì?

Restart có thể hữu ích khi process cần nạp lại cấu hình chỉ đọc tại startup, runtime cần làm mới kết nối hoặc cần khởi động lại instance sau một tình trạng đã được chẩn đoán. Tuy nhiên, **restart không sửa tận gốc lỗi code, secret sai, thiếu capacity hoặc dependency đang lỗi**.

Trước khi đưa nút restart ra portal, nên hỏi:

1. User đang cố phục hồi triệu chứng nào; có evidence nào cho thấy restart là bước phù hợp?
2. Workload thuộc loại stateless API, consumer, singleton hay stateful processor?
3. Hành động cần restart **một instance, toàn bộ deployment hay một nhóm task**?
4. Có thể giữ bao nhiêu instance phục vụ traffic trong lúc thay thế?
5. Có request, job, message hay state đang xử lý cần drain/checkpoint không?
6. Có lịch sử restart quá gần đây cho thấy thao tác đang bị lặp lại không?
7. Nếu restart không giúp, người dùng có đường quay lại release hoặc runbook điều tra không?

**Outcome** của restart không phải “process có PID mới” mà là workload được làm mới đúng phạm vi, qua health verification và không vượt giới hạn gián đoạn được công bố.

### 6.2. Rolling restart với HTTP API stateless

Với workload có nhiều replicas và controller hỗ trợ rolling update, có thể kích hoạt thay thế instance theo chiến lược triển khai hiện có. Trong Kubernetes, cơ chế như **rollout restart** của Deployment có thể tạo một lần rollout bằng thay đổi trong pod template. Đây là mô hình kỹ thuật cần hiểu, không có nghĩa nên cho developer chạy lệnh trực tiếp lên production.

Những yếu tố cần được kiểm chứng:

| Điều kiện | Vì sao quan trọng |
|---|---|
| Readiness/liveness/startup probes phù hợp | Instance mới chỉ nhận traffic khi thật sự sẵn sàng |
| RollingUpdate maxUnavailable/maxSurge | Giới hạn số pod có thể không sẵn sàng và số pod được tạo thêm |
| Capacity/quota headroom | Có thể schedule instance thay thế nếu cần surge |
| Graceful termination và drain | Hạn chế gián đoạn request đang xử lý |
| Health của dependency | Restart không sửa lỗi database hoặc queue |
| Replica count và vùng lỗi | Singleton/ít replicas không có cùng bảo đảm availability |
| Current rollout state | Không restart đè một rollout đang thực hiện |
| Error budget và incident policy | Có thể phải hoãn hoặc yêu cầu approval |
| Audit + cooldown | Tránh nhiều người lặp restart khi không có cải thiện |

**Lưu ý kỹ thuật:** PodDisruptionBudget (PDB) áp dụng cho những loại gián đoạn tự nguyện sử dụng Eviction API, nhưng không nên xem PDB là cơ chế đảm bảo các rolling update của workload controller không vượt ngưỡng mong muốn. Với Deployment rollout/restart, phải kiểm soát chính chiến lược rollout, probes, capacity và tình trạng thực; PDB có thể bổ trợ cho những trường hợp eviction thích hợp.

### 6.3. Ví dụ manifest liên quan tới restart

~~~yaml
# Rút gọn để giải thích; không phải manifest production hoàn chỉnh.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: inventory-staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example/inventory-api@sha256:EXAMPLE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            failureThreshold: 24
            periodSeconds: 5
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
~~~

Image digest và resource values là placeholder, không thể triển khai nguyên văn. **maxUnavailable: 0 không bảo đảm zero downtime** nếu chưa có capacity, readiness đúng, load balancer propagation và cơ chế graceful handling. Một Deployment có 1 replica và không có đủ quota cho pod mới vẫn có thể không thực hiện được thay thế như dự kiến.

Nếu GitOps sở hữu Deployment, action restart phải có đường thực thi **không gây drift kéo dài**, chẳng hạn controller tích hợp action được chấp thuận với cơ chế reconciliation, hoặc một thay đổi revision trong cấu hình mà GitOps quản lý.

### 6.4. Khởi động lại queue worker khác HTTP API

Một consumer có thể đang giữ message lease, xử lý một tác vụ kéo dài hoặc ghi kết quả sang downstream. Restart không có cơ chế drain có thể khiến:

- Message chưa ack được giao lại, dẫn đến xử lý trùng.
- Kết quả downstream đã ghi nhưng offset chưa commit, cần idempotency.
- Số consumer thay đổi làm rebalance partition, gây ngắt quãng.
- Job dở dang mất tiến độ nếu checkpoint không đủ bền.
- DLQ/retry tăng do lỗi tạm thời và kích hoạt thêm tải.

Do đó, action restart worker nên có điều kiện:

1. Runtime hỗ trợ **graceful stop** và không nhận message mới khi đang drain.
2. Handler có hợp đồng về idempotency, retry và ack/commit.
3. Có giới hạn **max concurrent disruptions** hoặc cơ chế tuần tự theo partition/instance.
4. Có health signal cho queue lag, processing error, message throughput và restart completion.
5. Có timeout nếu task không drain được, kèm hướng bù trừ hoặc xử lý thủ công.
6. Không dùng restart hàng loạt để che một poison message hoặc dependency bị lỗi.

**Không hứa exactly-once processing chỉ vì restart được kiểm soát.** Semantics thật phụ thuộc broker, transaction boundary, handler và downstream.

### 6.5. Với batch job và stateful workload

Một **scheduled job** không giống deployment chạy liên tục. “Restart” có thể là **retry-run**, tạo lượt chạy mới hoặc resume từ checkpoint. Nếu job ghi dữ liệu, phải biết liệu chạy lại có gây double-write hay không và dữ liệu nào đã được commit.

Một **stateful stream processor** có thể cần checkpoint/savepoint, rebalance state, compatibility của state schema và đúng thứ tự dừng/bắt đầu. Nếu nền tảng chưa có adapter và runbook được kiểm chứng, nút restart production cho loại workload này nên **không có trong danh mục supported actions**, thay vì đưa ra một cảnh báo nhỏ rồi cho chạy.

### 6.6. Cooldown và rate limits

Restart lặp liên tục có thể làm incident xấu đi và che bằng chứng. Có thể dùng:

- **Cooldown theo service/environment** sau một restart.
- **Số lần restart tối đa** trong một khoảng thời gian.
- **Khóa thao tác** khi rollout/restore/migration đang chạy.
- **Health precheck** để không restart khi không có đủ instance phục vụ.
- **Incident context và escalation** nếu người dùng yêu cầu vượt giới hạn thường lệ.

Ví dụ quy tắc minh họa: trên production, mỗi dịch vụ không được tự restart rolling quá **một lần trong 30 phút**, trừ workflow sự cố có phê duyệt theo chính sách. Đây chỉ là ví dụ về cơ chế hạn chế tần suất, không phải ngưỡng đúng với mọi hệ thống.

## 7. Thiết kế guardrails theo actor, môi trường, thời điểm và độ rủi ro

### 7.1. Ma trận quyền theo hành động

| Hành động | Dev | Staging | Production |
|---|---|---|---|
| Xem config đã được che secret | Team owner hoặc role đọc phù hợp | Theo policy | Theo policy dữ liệu |
| Sửa config allowlisted | Team owner trong phạm vi | Owner + validation | Change policy và approval theo risk |
| Đổi capacity profile | Owner trong quota | Owner trong quota | Owner/on-call trong giới hạn và điều kiện |
| Đổi HPA min/max | Owner nếu capability hỗ trợ | Owner và metric health | Approval tùy rủi ro, quota và SLO |
| Restart HTTP API rolling | Có thể self-service với guardrail | Phải pass preflight | On-call hoặc role được ủy quyền, giới hạn tần suất |
| Restart singleton/stateful | Không mặc nhiên có nút chung | Qua runbook/capability | Không mở nếu chưa có recovery contract |
| Sửa secret/IAM/network | Workflow chuyên biệt | Policy riêng | Chính sách bắt buộc và phê duyệt theo scope |

Bảng chỉ là **mẫu tư duy**, không phải RBAC của một tổ chức cụ thể. Policy thực tế có thể nghiêm hơn. Cấp quyền phải dựa trên identity đã xác minh và resource owner hiện tại, không dựa vào trường owner client gửi.

### 7.2. Policy decision cần xét những gì?

Một phép đánh giá có thể mô hình hóa như sau:

~~~text
authorize_operation(
  actor_identity,
  verified_team_membership,
  action_id_and_version,
  service_id,
  resolved_resource_id,
  environment,
  current_resource_revision,
  requested_change,
  data_classification,
  service_criticality,
  active_incident_or_change_context
)
~~~

Đây là **pseudocode**, không phải một hàm bảo mật chuẩn. RBAC/ABAC và policy-as-code có thể phối hợp, nhưng **quyết định cuối phải được thực thi tại nơi có quyền thay đổi tài nguyên**. Portal chặn nút không đủ để bảo vệ API/CLI trực tiếp.

### 7.3. Hard constraints và soft guidance

**Hard constraints** phải được chặn: truy cập ngoài quyền, giá trị sai schema, vượt hạn mức bắt buộc, policy bảo mật, target không thuộc service, thiếu approval hoặc xung đột revision.

**Soft guidance** có thể cảnh báo người dùng: CPU app không là bottleneck chính, thay đổi có thể tăng chi phí, dữ liệu quan sát chưa đủ, thời điểm cao điểm tải, cần thử staging trước.

Không cho người dùng chọn “Ignore warning” để vượt **hard constraints**. Ngoại lệ hợp lệ cần đi qua cơ chế quản trị riêng có phạm vi, owner, thời hạn và audit, chứ không phải tham số skipValidation.

### 7.4. Maintenance window, incident và thao tác khẩn cấp

Đối với production, một số thay đổi có thể:

- Chỉ được thực hiện trong cửa sổ thay đổi đã công bố.
- Được cho phép tức thì nếu là recovery action của incident có ID và role phù hợp.
- Bị chặn khi có rollout hoặc database migration đang hoạt động.
- Cần xác nhận thêm nếu SLO đang suy giảm hoặc error budget gần hết.
- Không được tự thực thi khi telemetry cần thiết bị mất, trừ workflow phục hồi đã được phê duyệt.

**Break-glass** nếu tổ chức cho phép phải có scope hẹp, TTL, audit, cảnh báo và hậu kiểm; không tự biến yêu cầu bị cấm thành hợp lệ hoặc cấp admin toàn hệ thống.

### 7.5. Quota và ngân sách là hai ranh giới khác nhau

Một request có thể nằm trong quota kỹ thuật nhưng vẫn làm tăng chi phí vượt ngân sách được phân bổ. Nếu IDP có dữ liệu cost allocation, preview nên hiển thị estimate với độ không chắc chắn và policy tương ứng. Nếu không có khả năng tính chi phí đáng tin, cần ghi rõ **không có ước lượng chính xác**, không tạo cảm giác chắc chắn giả.

Quota cũng không bảo đảm tài nguyên sẵn có để cấp. **Accepted**, **reconciled** và **healthy** vẫn là các trạng thái khác nhau.

## 8. Luồng preview → xác nhận → thực thi → kiểm chứng

### 8.1. Một luồng có thể sử dụng từ portal, CLI và API

~~~mermaid
flowchart TD
  User["Developer chọn service, môi trường và action"] --> Resolve["Resolve target từ service catalog + inventory"]
  Resolve --> Validate["Schema, quyền, support matrix, quota, concurrency"]
  Validate --> Preview["Preview diff, health, tác động, rollback"]
  Preview --> Decision{"Được phép thực hiện?"}
  Decision -- "Không" --> Reject["Thông báo lỗi cụ thể và cách xử lý"]
  Decision -- "Cần duyệt" --> Approval["Approval theo policy"]
  Decision -- "Đủ điều kiện" --> Accept["Submit với idempotency và revision"]
  Approval --> Accept
  Accept --> Revalidate["Kiểm tra lại ngay trước execution"]
  Revalidate --> Engine["Durable workflow / adapter"]
  Engine --> Observe["Reconciliation + health verification"]
  Observe --> Result{"Đạt DoD?"}
  Result -- "Có" --> Success["SUCCEEDED + evidence + audit"]
  Result -- "Không" --> Recover["REMEDIATION / rollback khả thi / escalation"]
~~~

Người dùng phải có thể biết mình đang ở **bước nào**; một spinner kéo dài vài phút mà không có operation ID không đủ cho tác vụ vận hành.

### 8.2. Preview phải gắn với target revision

Một preview an toàn trả:

- Service/environment đã resolve, target resource và quyền.
- Action ID/version, parameters sau khi chuẩn hóa, default/effective values.
- Current configuration revision và desired diff.
- Policy, quota, dependency and health checks.
- Mức ảnh hưởng, dự đoán thời gian nếu có căn cứ, rollback limitations.
- Preview ID, TTL và required approvals.

Khi preview hết hạn hoặc target revision đổi, hệ thống phải báo **STALE_PREVIEW** và yêu cầu xem lại, không áp stale plan. Không dùng preview token đoán được hoặc có thể tái sử dụng trên một target khác.

### 8.3. Idempotency khác optimistic concurrency

**Idempotency** bảo vệ khi client timeout và gửi lại **cùng một ý định**: các lần gọi lặp nên nhận cùng operation/result (theo scope và thời hạn công bố), không tạo nhiều thay đổi.

**Optimistic concurrency** bảo vệ khi một người khác đã thay target sau thời điểm xem trước: request với revision cũ bị từ chối hoặc phải rebase/re-preview.

Ví dụ:

- Developer A preview minReplicas=3 → 4 với revision 52.
- Developer B cập nhật minReplicas=3 → 5, revision thành 53.
- A gửi apply với revision 52. API phải báo conflict chứ không ghi đè thành 4.
- Nếu A gửi lại chính request đã được nhận bằng cùng idempotency key do mất mạng, API không thực hiện hành động lần hai.

Cùng key mà payload khác phải trả **IDEMPOTENCY_CONFLICT**, tránh biến khóa idempotency thành lối thay đổi ngầm.

### 8.4. Durable workflow và thao tác cạnh tranh

Một workflow cần chịu được process restart, retry provider và network timeout. Với action có side effects, retry **chỉ an toàn khi bước thao tác có cơ chế dedupe hoặc reconciliation**.

Có thể định nghĩa conflict groups:

| Action đang thực hiện | Action mới | Cách xử lý gợi ý |
|---|---|---|
| Config rolling redeploy | Restart rolling | Chặn/queue tới khi rollout kết thúc |
| HPA bounds update | Capacity update cùng trường | Optimistic concurrency hoặc serialize |
| Restart rolling | Rollback release | Ưu tiên incident/recovery theo policy; tránh chạy song song |
| Config dynamic không ảnh hưởng runtime rollout | Chỉnh config key khác | Có thể song song nếu contract chứng minh không xung đột |
| Stateful restore | Restart/scale resource | Chặn do risk và dependency, trừ workflow recovery chuyên biệt |
| Two read-only actions | Xem metrics và deployment history | Thường có thể chạy song song theo quyền |

**Không thể suy từ tên action rằng chúng tương thích.** Phải xét chúng có ghi cùng desired state, sửa cùng runtime hoặc phụ thuộc thứ tự hay không.

### 8.5. State machine của operation

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Denied/invalid/conflict
    VALIDATING --> WAITING_APPROVAL: Approval required
    VALIDATING --> QUEUED: Eligible
    WAITING_APPROVAL --> QUEUED: Approved and rechecked
    WAITING_APPROVAL --> REJECTED: Denied/expired
    QUEUED --> RUNNING: Acquired lock/lease
    RUNNING --> VERIFYING: Adapter applied desired state
    RUNNING --> NEEDS_ATTENTION: Partial failure
    VERIFYING --> SUCCEEDED: Evidence passes
    VERIFYING --> NEEDS_ATTENTION: Timeout/failed health
    NEEDS_ATTENTION --> COMPENSATING: Safe rollback available
    NEEDS_ATTENTION --> MANUAL_INTERVENTION: Escalate
    COMPENSATING --> ROLLED_BACK: Recovery verified
    COMPENSATING --> MANUAL_INTERVENTION: Recovery uncertain
    REJECTED --> [*]
    SUCCEEDED --> [*]
    ROLLED_BACK --> [*]
    MANUAL_INTERVENTION --> [*]
~~~

Tên trạng thái là ví dụ, không có chuẩn thống nhất giữa mọi platform. Điều quan trọng là **mỗi trạng thái thể hiện sự thật**: “đã áp desired state” khác “đã verified healthy”; “đã rollback config” khác “ứng dụng đã phục hồi hoàn toàn”.

Cancellation chỉ nên được mở tại **những điểm có thể dừng an toàn**. Hủy một operation đang chạy không tự đảo ngược side effects đã tạo ra.

## 9. API mẫu cho hành động giới hạn

### 9.1. Preview điều chỉnh capacity

~~~http
POST /platform/v1/services/inventory-api/actions/preview
Content-Type: application/json

{
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "profile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8
  }
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "preview-619",
  "target": {
    "serviceId": "inventory-api",
    "environment": "staging",
    "resourceId": "managed-deployment-76",
    "revision": "rv-57"
  },
  "expiresAt": "2027-01-15T10:15:00Z",
  "actionId": "app.capacity.adjust",
  "validation": "PASS",
  "requiredApproval": false,
  "effectiveDiff": {
    "profile": {"from": "small", "to": "medium"},
    "minReplicas": {"from": 2, "to": 3},
    "maxReplicas": {"from": 6, "to": 8}
  },
  "warnings": ["Observe database connections during rollout"]
}
~~~

Schema và endpoint đều **minh họa cho một IDP tự thiết kế**. Production API cần authentication, quota validation, policy, rate limiting và kiểm soát quyền xem resource trước khi trả chi tiết.

### 9.2. Submit và truy vấn

~~~http
POST /platform/v1/services/inventory-api/actions
Idempotency-Key: inventory-staging-scale-req-619
If-Match: "rv-57"
Content-Type: application/json

{
  "previewId": "preview-619",
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "profile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8
  },
  "reason": "Prepare for planned load test"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-619
Content-Type: application/json

{
  "operationId": "op-619",
  "state": "QUEUED",
  "statusUrl": "/platform/v1/operations/op-619"
}
~~~

Nếu server nhận request và client mất kết nối, client nên gọi lại **cùng idempotency key và payload**, hoặc truy vấn operation ID đã biết. Không tạo key mới tự động sau mỗi lần timeout.

~~~http
GET /platform/v1/operations/op-619

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-619",
  "state": "SUCCEEDED",
  "actionId": "app.capacity.adjust",
  "serviceId": "inventory-api",
  "environment": "staging",
  "desiredRevision": "rv-58",
  "verification": {
    "effectiveProfile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8,
    "runtimeReconciled": true,
    "healthPassed": true
  },
  "evidence": {
    "deploymentRef": "dep-619",
    "policyEvaluationRef": "policy-eval-619"
  }
}
~~~

Trạng thái trên **không chứng minh throughput nghiệp vụ tăng**; nó xác nhận scope theo action contract: config có hiệu lực và runtime/health kiểm chứng đạt. Nếu cần đạt SLI sau một khoảng tải thực, hành động phải có tiêu chí quan sát bổ sung hoặc lưu kết quả riêng.

### 9.3. Đổi config và restart cũng phải có version/target

Ví dụ request config update:

~~~json
{
  "actionId": "app.config.update",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "configContractVersion": "2",
    "changes": [
      {"key": "INVENTORY_SYNC_BATCH_SIZE", "value": 200}
    ],
    "rollout": "controlled"
  }
}
~~~

Ví dụ request restart:

~~~json
{
  "actionId": "app.restart.rolling",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "targetScope": "deployment",
    "reasonCategory": "reload-static-config",
    "maxConcurrentDisruptions": 1
  }
}
~~~

Không cho phép client tự chọn arbitrary command, pod name hay maxConcurrentDisruptions vượt giá trị hợp lệ. **Backend phải kiểm tra** workflow được hỗ trợ, nguồn cấu hình và actual revision theo cách độc lập.

## 10. Telemetry và audit: chứng minh tác động thật

### 10.1. Operation history như nhật ký có cấu trúc

Mỗi operation nên tạo một bản ghi bất biến hoặc event history có đủ:

- Operation ID, action ID/version, service ID, environment, resource ref/revision.
- Actor identity/role, team owner, approval/change/incident context khi cần.
- Requested parameters (ẩn thông tin nhạy cảm), preview ID/version, idempotency scope.
- Policy decisions và runtime adapter/version.
- Desired/effective state trước/sau, timestamp của từng bước.
- Verification evidence, error code và recovery/escalation owner.
- Correlation với deployment, config revision, metrics, logs và incident.

**Không ghi plaintext secrets, credentials, token hoặc request body nhạy cảm vào audit.** Lưu reference và metadata tối thiểu; phân quyền truy cập lịch sử theo service/environment và quy định bảo mật.

### 10.2. Mẫu sự kiện kết quả

~~~json
{
  "eventType": "platform.operation.verified",
  "schemaVersion": "1",
  "operationId": "op-619",
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "serviceId": "inventory-api",
  "environment": "staging",
  "actorTeamId": "team-inventory",
  "desiredRevision": "rv-58",
  "outcome": "SUCCEEDED",
  "checks": {
    "effectiveConfigMatches": true,
    "runtimeReconciled": true,
    "healthVerified": true
  },
  "verificationCompletedAt": "2027-01-15T10:17:05Z"
}
~~~

Event schema nội bộ phải có version và xác thực nguồn phát; một event client tự gửi không đủ làm bằng chứng action đã đạt. Khi hệ observability bị mất dữ liệu, cần biểu diễn **UNKNOWN/VERIFICATION_UNAVAILABLE** thay vì báo success giả hoặc tự suy đã fail.

### 10.3. Tín hiệu theo từng thao tác

| Hành động | Tín hiệu hệ thống | Tín hiệu nghiệp vụ nên theo dõi |
|---|---|---|
| Đổi config | Config revision, rollout/reload status, instances nhận giá trị mới | Error rate, data correctness, user-facing behavior |
| Đổi resource profile | CPU/memory requests/limits, scheduling, readiness | Latency, saturation, cost/throughput |
| Đổi HPA min/max | Desired bounds, current replicas, autoscaler decisions, metric freshness | Latency, backlog, downstream capacity |
| Restart rolling API | Số instance thay mới, ready/unavailable, rollout status | 5xx, p95 latency, active connections |
| Restart worker graceful | Drain progress, partition assignment, retries, consumer health | Queue lag, duplicates/idempotency, DLQ |
| Retry batch | Job start/finish, attempt ID, output location | Output validity, deduplication, freshness |

“Không thấy lỗi” có thể vì hệ quan sát không hoạt động. DoD nên yêu cầu **signal đủ để tin tưởng** hoặc đánh dấu xác minh không đầy đủ; không đồng nhất thiếu telemetry với hệ thống khỏe.

### 10.4. Cách trình bày kết quả cho developer

Một trang operation cuối nên cho thấy:

~~~text
Service: inventory-api
Environment: staging
Action: adjust-capacity / v1
Operation: op-619
State: SUCCEEDED

Requested:
  profile=medium, min=3, max=8

Verified:
  effective config matches request
  desired resource revision=rv-58
  runtime reconciled
  workload health PASS

Still worth checking:
  database connection saturation during load test
  application p95 latency and error rate

Links:
  operation log, deployment event, metrics, support runbook
~~~

Nội dung cần **trung thực về phạm vi kết quả**, không dùng huy hiệu thành công để hứa latency hay chi phí đã tối ưu nếu chưa đo.

## 11. Ví dụ thực hành xuyên suốt: ba yêu cầu của team-inventory

### 11.1. Yêu cầu A — Đổi batch size ở staging

**Bối cảnh:** inventory-api xử lý một tác vụ đồng bộ dữ liệu theo batch; team muốn tăng giá trị từ 100 lên 200 để thử giảm backlog.

**Con đường được hỗ trợ:**

1. Mở service catalog, chọn inventory-api/staging; portal resolve đúng resource và config contract.
2. Chọn action **app.config.update**, tìm key được allowlist và giá trị hiện tại.
3. Preview kiểm tra type/range, quyền, giới hạn memory/timeouts và việc cập nhật cần rolling redeploy.
4. Nếu GitOps là source of truth, workflow tạo PR/versioned config change để review hoặc merge theo policy, thay vì chỉnh runtime trực tiếp.
5. Sau khi desired config đổi, controller reconciles và tiến hành rollout có giới hạn.
6. Verification xác minh instance mới đã nhận config version, health/smoke pass, không mất telemetry.
7. Team chạy load test so throughput và dependency saturation, có thể revert config nếu cần.

**Không nên làm:** thay batch size và đồng thời restart mọi replica chỉ để “chắc chắn áp”, không theo dõi traffic; ghi value vào file bí mật ở runtime làm GitOps controller trả về giá trị cũ.

### 11.2. Yêu cầu B — Điều chỉnh giới hạn autoscaling

**Bối cảnh:** team dự báo traffic tăng; HPA hiện có min=2, max=6, dự kiến nâng lên min=3, max=8.

**Con đường được hỗ trợ:**

1. Kiểm tra CPU/memory, database connections, HPA metrics, quota và quyền của team.
2. Preview diff HPA bounds và resource profile; chỉ rõ việc này khác “ép đúng 8 replicas”.
3. Kiểm tra operation xung đột: có rollout, config change hoặc thay HPA khác không.
4. Lưu desired change qua contract/GitOps được hỗ trợ.
5. Kiểm tra HPA spec mới và runtime reconciliation; theo dõi số replicas khỏe.
6. Thực hiện load test hoặc theo dõi production trong cửa sổ thích hợp.
7. Nếu database bị bão hòa, không tiếp tục tăng max vô hạn mà xử lý bottleneck và bảo vệ downstream.

**DoD của action:** min/max mới có hiệu lực đúng, policy/quota pass, workload healthy. **Outcome kinh doanh:** độ trễ/throughput cải thiện trong điều kiện tải — có thể cần phép đo tách biệt và không luôn đạt.

### 11.3. Yêu cầu C — Restart rolling sau khi điều tra

**Bối cảnh:** một số process có tình trạng connection pool kẹt sau lỗi transient đã được khắc phục ở downstream. On-call đã kiểm tra logs, release và dependency trước khi đề xuất restart.

**Con đường được hỗ trợ:**

1. Catalog cho biết version/replica/health, lỗi gần đây và thao tác đang chạy.
2. Preview yêu cầu lý do; kiểm tra role, incident context nếu production, cooldown và current rollout.
3. Runtime có nhiều replicas khỏe, readiness đúng, chiến lược rolling và khả năng drain có bằng chứng.
4. Thực thi một rolling restart qua action controller được phép; không gửi command không giới hạn.
5. Theo dõi replacement tiến dần, số instance healthy, 5xx, connections và tổng traffic.
6. Khi hoàn tất, verify workload khỏe và nguyên nhân ban đầu không còn; ghi event/audit.
7. Nếu lỗi tái phát, ngừng lặp restart và mở hướng điều tra root cause.

**Không nên làm:** restart mọi instance đồng thời, dùng quyền cluster admin chung, hoặc bấm liên tục vì chưa thấy traffic cải thiện.

### 11.4. Đối chiếu với notification-worker

Nếu notification-worker đang xử lý message chưa ack, **restart** không được áp theo điều kiện của inventory-api. Worker cần drain, ack/lease/partition control và idempotency; đội cần đo queue lag, retry, duplicate handling và DLQ. Nếu IDP chưa có adapter được hỗ trợ, portal nên ẩn hoặc disable action đó và dẫn tới runbook/quy trình vận hành được phép, thay vì cho chạy lệnh rồi để user tự chịu rủi ro.

### 11.5. Bảng kết quả mong đợi

| Action | Trạng thái API ban đầu | Bằng chứng SUCCEEDED | Khi nào không được coi thành công |
|---|---|---|---|
| Đổi batch size | ACCEPTED/QUEUED | Config revision mới, rollout/reload và health đạt | Repo đổi nhưng process vẫn đọc giá trị cũ |
| Đổi HPA bounds | ACCEPTED/QUEUED | HPA spec có hiệu lực, runtime healthy | HPA bị controller khác ghi đè hoặc thiếu metrics |
| Restart rolling | ACCEPTED/QUEUED | Các instance được thay lần lượt, health và SLI phù hợp | Controller nhận lệnh nhưng thiếu capacity, nhiều instance unavailable |
| Worker graceful restart | ACCEPTED nếu supported | Consumer drain/return, processing và lag hợp lệ | Message side effects không được kiểm soát, DLQ tăng |

Các kết quả phải được ghi kèm **source, thời điểm và phạm vi quan sát**, không chỉ một status string thiếu bằng chứng.

## 12. Kiểm thử các ranh giới, không chỉ đường thành công

Một action có thể chạy đúng với dữ liệu demo nhưng nguy hiểm khi gặp client retry, runtime mất metrics, GitOps drift hoặc một người khác thay cấu hình cùng lúc. Trước khi mở self-service production, đội nền tảng cần bộ **contract/integration/negative/failure tests** theo mức độ rủi ro.

### 12.1. Ma trận kiểm thử cho ba hành động

| Trường hợp | Config update | Scale | Restart |
|---|---|---|---|
| Input hợp lệ | Áp đúng giá trị/propagation | Profile/bounds hợp lệ | Scope/strategy được hỗ trợ |
| Input sai schema | Chặn unknown key, sai kiểu hoặc range | Chặn min lớn hơn max, vượt giới hạn | Chặn target scope tùy ý |
| Không đủ quyền | Team khác không đổi config production | Không scale service ngoài owner | Không restart production ngoài quyền |
| Policy/approval | Chặn key bảo mật, thiếu phê duyệt | Chặn vượt quota, data/region rule | Chặn trong maintenance/incident conflict |
| Stale revision | Không ghi đè config mới của người khác | Không ghi đè HPA bounds mới | Không restart sau thay release chưa review |
| Idempotent retry | Không tạo hai PR/commit ngoài ý định | Không tạo nhiều capacity operation | Không restart lặp vì client timeout |
| Conflicting action | Chờ/khóa khi có rollout chung | Tránh nhiều nguồn ghi HPA/replicas | Không restart khi rollback đang chạy |
| Runtime failure | Desired config chưa tới workload | HPA không reconcile, thiếu capacity | Pod không ready, drain timeout |
| GitOps drift | Controller không âm thầm ghi đè | Bounds nằm trong source of truth | Action restart tương thích controller |
| Telemetry missing | Báo verification unknown | Không báo success nếu health không xác minh | Không kết luận restart khỏe khi mất signal |
| Recovery | Có revert config hợp lệ | Có điều kiện áp lại profile trước | Có runbook nếu không phục hồi |
| Audit | Actor, revision, key không bí mật | Quota/desired/effective, reason | Target scope, timestamp, health, incident |

### 12.2. Các negative test bắt buộc

1. **Sai quyền:** actor team-A yêu cầu đổi config inventory-api của team-inventory → bị chặn **trước khi adapter nhận lệnh**.
2. **Sai key:** gửi key quản trị network qua app.config.update → trả lỗi key không được phép, không ghi cấu hình.
3. **Sai giới hạn:** yêu cầu min=12 và max=8 → validation fail, không tạo operation.
4. **Vượt quota:** profile được schema cho phép nhưng team hết quota → bị từ chối rõ lý do.
5. **Autoscaler conflict:** yêu cầu fixed replicas khi HPA sở hữu trường đó → báo action không tương thích hoặc chuyển sang supported HPA action.
6. **Stale preview:** target revision đổi trước submit → conflict, cần preview mới.
7. **Idempotency:** gửi hai lần cùng key/payload → một logical operation; key đó với payload khác → conflict.
8. **Concurrent operations:** config rolling rollout và restart cùng service → bị queue/deny theo conflict matrix.
9. **Provider timeout:** lệnh đã áp nhưng response mất → workflow tra cứu trạng thái thực trước khi retry side effect.
10. **Runtime unhealthy:** config applied nhưng readiness fail → action không SUCCEEDED; có thông tin recovery.
11. **Worker not drained:** yêu cầu restart consumer khi còn state không thể drain → chặn hoặc chuyển sang recovery workflow được hỗ trợ.
12. **Cooldown:** người dùng restart cùng target nhiều lần trong giới hạn thời gian → áp policy, không tạo thêm disruption.
13. **Telemetry unavailable:** thiếu metric health cần thiết → không đánh giá workload khỏe bằng suy đoán.
14. **GitOps overwrite:** mô phỏng reconciler ghi đè thay đổi trực tiếp → test phải phát hiện drift hoặc ngăn đường thao tác không hợp lệ từ đầu.
15. **Partial rollout:** một replica không lên được vì thiếu tài nguyên → operation báo đúng tình trạng, không ghi “hoàn tất”.

Các test destructive/failure injection nên chạy trên **sandbox hoặc môi trường kiểm thử đại diện**, không tự gây sự cố production.

### 12.3. Bài thử end-to-end cho service tham chiếu

Một reference service được scaffold từ golden path có thể chạy chuỗi:

~~~text
1. Tạo service + staging environment + owner đã được phân quyền.
2. Đọc effective config version và deployment revision.
3. Preview/apply config update với giá trị allowlisted.
4. Xác minh process thật dùng giá trị mới.
5. Preview/apply HPA min/max change trong quota.
6. Xác minh autoscaler spec và workload health.
7. Đảm bảo không có conflicting rollout rồi preview rolling restart.
8. Thực hiện restart; theo dõi rollout, health và audit.
9. Gửi request duplicate, stale revision và unauthorized role.
10. Xác minh trạng thái cuối, event history và recovery path.
11. Khôi phục giá trị cấu hình/capacity ban đầu có kiểm chứng.
12. Dọn môi trường thử qua lifecycle workflow phù hợp.
~~~

Không coi test đơn giản “HTTP 202, operation ID có tồn tại” là đủ. DoD cần **state sau thay đổi**, telemetry và kiểm tra policy đã thực sự được thực thi.

### 12.4. Kiểm tra chịu lỗi của workflow

Các sự cố hạ tầng cần mô phỏng có kiểm soát:

- Workflow worker crash sau khi provider nhận lệnh nhưng trước khi ghi kết quả.
- API crash sau khi ghi operation nhưng trước khi trả HTTP response.
- Resource resolver trả reference cũ; target bị recreate.
- Approval hết hạn khi operation đang chờ.
- GitOps controller không reconcile hoặc thiếu quyền.
- Metrics pipeline gián đoạn làm verification không chắc chắn.
- Hai người cùng áp thay đổi trái ngược trong khoảng thời gian ngắn.

**Kết quả mong đợi:** workflow có thể tiếp tục/reconcile, không gửi side effect trùng tùy tiện, thông báo trạng thái trung thực và có escalation owner khi không thể kết luận an toàn.

## 13. Tài liệu và UX: hành động phải dễ hiểu và đáng tin

Self-service thất bại khi backend chạy tốt nhưng người dùng không biết nó đã làm gì hoặc sợ gây sự cố. Giao diện cho config/scale/restart nên ưu tiên **sự rõ ràng của phạm vi và tác động**, không chỉ số lượng tính năng.

### 13.1. Thông tin bắt buộc trước khi xác nhận

- **Service/environment/resource:** luôn hiển thị đầy đủ, đánh dấu production rõ ràng.
- **Current revision/health:** người dùng thấy bản đang chạy và trạng thái trước thao tác.
- **Diff có hiệu lực:** bao gồm default/profile và các trường bị ảnh hưởng.
- **Reason & intent:** tại sao người dùng cần action; dùng để audit và hỗ trợ.
- **Policy/quota/permissions:** pass/fail với mã nguyên nhân và hướng giải quyết.
- **Blast radius:** số instance, dependency, traffic hoặc dữ liệu có thể bị ảnh hưởng.
- **Health/rollback limitations:** điều gì được verify, điều gì không thể undo.
- **Approval/time window:** bước tiếp theo, ai duyệt và thời hạn khi có quy định.

### 13.2. Thiết kế lỗi có thể hành động

Ví dụ một lỗi từ chối capacity:

~~~json
{
  "error": {
    "code": "RESOURCE_QUOTA_EXCEEDED",
    "actionId": "app.capacity.adjust",
    "serviceId": "inventory-api",
    "environment": "staging",
    "requested": {"maxReplicas": 12},
    "allowed": {"maxReplicas": 8},
    "message": "Requested capacity exceeds the team's remaining quota.",
    "resolution": "Choose a lower bound or request quota review.",
    "documentationRef": "/docs/day2/capacity"
  }
}
~~~

Error contract nên thống nhất giữa portal, CLI và API. Tránh expose stack trace, secret và tên tài nguyên nội bộ mà người dùng không được phép xem. Nếu lỗi do policy bắt buộc, **không cung cấp một nút Force để lách**.

### 13.3. Tài liệu thực hành ngắn cho action

Một hướng dẫn **Adjust autoscaling bounds** nên mô tả:

1. Khi nào nên dùng, khi nào không nên dùng vì bottleneck downstream.
2. Quyền và profile/môi trường được hỗ trợ.
3. Cách mở service, chọn đúng environment, đọc HPA/current capacity.
4. Cách preview, xác nhận và theo dõi operation ID.
5. Cách kiểm tra desired bounds, actual replicas, health và tải thật.
6. Cách quay lại cấu hình cũ khi hợp lệ.
7. Mã lỗi thường gặp: insufficient quota, unsupported profile, missing metrics, stale preview, conflicting operation.
8. Link dashboard, runbook và support owner.

**Docs-as-code** có thể giúp gắn tài liệu với action version và kiểm thử quickstart. Một hướng dẫn chỉ còn đúng với version trước nhưng vẫn được portal trỏ tới là lỗi sản phẩm nền tảng.

## 14. Đo mức hiệu quả của ba thao tác bằng outcome

**Đừng chỉ đo số lần đổi config/scale/restart.** Một sản phẩm tự phục vụ tốt có thể làm *giảm* số lần restart nhờ diagnostics tốt, chứ không tăng.

### 14.1. Bộ chỉ số theo action

| Chỉ số | Định nghĩa gợi ý | Điều cần diễn giải |
|---|---|---|
| **Verified completion rate** | Hành động hợp lệ đạt DoD / hành động đủ cửa sổ quan sát | Có hoàn tất việc thật không? |
| **Self-service resolution** | Job đạt kết quả không cần platform operator làm thay / job hợp lệ | Có giảm phụ thuộc thủ công? |
| **Time to verified outcome** | Từ accepted đến verification success; median/p90 | Ma sát kỹ thuật và chờ approval |
| **Preview rejection reasons** | Lỗi config schema, quota, auth, conflict theo nhóm | UX/policy có khó hiểu? |
| **Reconciliation delay** | Desired update đến observed effective/healthy | Controller/capacity có bottleneck? |
| **Restart effectiveness** | Restart đạt mục tiêu health/incident theo cửa sổ quan sát | Restart có thật sự giúp hay bị dùng như phản xạ? |
| **Repeat action rate** | Lặp config/scale/restart trong thời gian ngắn | Có lỗi dai dẳng hoặc UX nhầm không? |
| **Manual intervention** | Tỷ lệ action cần người vận hành xử lý thay | Hợp đồng automation thiếu ở đâu? |
| **Post-change incidents** | Sự cố/rollback sau action phân theo workload | Guardrails có đủ tốt? |
| **Quota/cost impact** | Tài nguyên/chi phí trước sau khi điều chỉnh | Có sử dụng capacity có mục đích? |
| **Policy conformance** | Action được kiểm tra đúng quyền và baseline | Có đang tối ưu tốc độ bằng cách giảm an toàn? |
| **Developer confidence** | Phản hồi sau task về preview, trạng thái, recovery | Người dùng có dám sử dụng? |

**Không so trực tiếp median restart với thời gian rollout có thay resource** vì mỗi thao tác có duration và health contract khác. Phân nhóm theo action ID/version, môi trường, workload, risk, trạng thái trước đó và nguyên nhân.

### 14.2. Công thức và mẫu số

~~~text
verified_completion_rate =
  số action hợp lệ đạt verified outcome
  / số action hợp lệ đã đủ thời gian quan sát

self_service_resolution_rate =
  số user jobs đạt outcome không cần platform operator làm thay
  / tổng user jobs hợp lệ đủ cửa sổ quan sát

repeat_restart_rate =
  số service-environment có restart lặp trong cửa sổ đã định
  / số service-environment có restart trong cùng kỳ
~~~

Một **user job** có thể tạo nhiều HTTP requests và retries. Không được đếm mỗi retry thành một tác vụ hoàn tất. Những operation pending chưa đủ thời gian cần hiển thị riêng; những operation bị từ chối vì policy nên theo dõi như tín hiệu guardrail/UX, không tự đánh đồng với lỗi của runtime.

### 14.3. Ví dụ scorecard giả định

Trong một kỳ có 100 job hợp lệ, đủ thời gian theo dõi cho các action được hỗ trợ:

| Kết quả | Số job |
|---|---:|
| Đạt outcome tự phục vụ, không cần operator | 72 |
| Đạt outcome nhưng phải có operator thao tác thay | 12 |
| Không đạt outcome | 16 |
| **Tổng** | **100** |

Tỷ lệ hoàn tất là **84%**; hoàn tất tự phục vụ là **72%**, còn hỗ trợ thủ công thành công là **12%**. Nếu dashboard chỉ hiển thị 96 request được nhận bởi Operations API, con số đó không trả lời người dùng đã giải quyết vấn đề chưa.

Cần điều tra sâu theo action: 16 job không hoàn tất do thiếu quota, rollout unhealthy, stale preview, permission, telemetry mất hay thao tác sai mục tiêu? Số liệu phải dẫn đến **cải tiến cụ thể**, không chỉ thưởng cho số API call lớn.

### 14.4. Gắn signal với hành vi, không suy diễn nhân quả

Nếu sau khi tăng maxReplicas, latency giảm, có thể đó là do scale; cũng có thể traffic giảm hoặc dependency đã hồi phục. Nên quan sát:

- Deployment/config timeline, thời điểm scale và traffic.
- CPU/memory saturation, database connections, queue lag.
- SLI trước/sau và môi trường/cohort tương đồng nếu có.
- Incident hoặc thay đổi cùng thời điểm.

Không khẳng định “nút Scale giúp giảm latency 30%” chỉ từ một tương quan. Đôi khi **hành động đúng nhất là không scale**, và UI giúp user xác định nút thắt.

## 15. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Thay thế có trách nhiệm |
|---|---|---|
| Nút “Edit any environment variable” | Bypass config schema, secret leak và policy drift | Allowlist theo key/type/version, secret action riêng |
| Chỉnh runtime trực tiếp khi GitOps quản lý | Bị ghi đè, nguồn sự thật không rõ | PR-based hoặc managed config contract |
| Một nút Scale cho mọi workload | Bỏ qua autoscaler, state, downstream | Typed capacity actions theo path/capability |
| Đổi Deployment replicas khi HPA điều khiển | Giá trị bị autoscaler ghi đè | Đổi HPA bounds hoặc temporary floor được hỗ trợ |
| Dùng maxReplicas=20 như quota tự động | Không đủ tài nguyên hoặc chi phí bất ngờ | Quota và budget checks theo scope |
| Restart mọi instance cùng lúc | Gián đoạn, mất message hoặc state | Rolling/graceful action với preflight và health gate |
| Dựa vào PDB để hứa rollout không gián đoạn | Hiểu sai điều kiện disruption | Kiểm tra rollout strategy, probes, drain và capacity |
| Ẩn nút Restart chỉ bằng frontend RBAC | API trực tiếp vẫn có thể thực thi | Kiểm tra quyền ở API và adapter thực thi |
| Preview xong không revalidate | Thao tác lên state đã đổi | Revision/TTL và kiểm tra lại trước apply |
| Không idempotency | Retry tạo nhiều changes/restarts | Scoped idempotency + payload binding |
| Retry mọi provider command vô điều kiện | Lặp side effects, trạng thái khó biết | Reconcile actual state trước khi retry |
| Trả SUCCEEDED ngay khi gửi lệnh | Người dùng tin nhầm hệ thống đã khỏe | Verify observed state + health |
| Bỏ qua unknown/missing telemetry | Dashboard xanh giả | Unknown state và hướng chẩn đoán |
| “Force” vượt chính sách khi lỗi | Mở đường bypass IAM/quota | Quy trình ngoại lệ có owner/expiry/audit |
| Không có cooldown hoặc conflict lock | Nhiều restart/scale chồng chéo | Rate limit và operation serialization |
| Tính mọi thay đổi là hoàn tác được | Data/queue side effects không được khôi phục | Ghi rollback limitations và recovery runbook |
| Dùng số click làm KPI duy nhất | Action nhiều nhưng người dùng không giải quyết vấn đề | Verified outcome + self-service + quality guardrails |

## 16. Lộ trình triển khai ba action vào IDP

### Giai đoạn 1 — Chọn use case thực và định nghĩa hợp đồng

1. Phân tích ticket/runbook về đổi config, scale, restart của từng golden path.
2. Chọn workload có thể kiểm chứng, ví dụ HTTP API stateless ở dev/staging.
3. Ghi rõ supported scope, non-goals, quyền và giới hạn cấu hình.
4. Thống nhất config ownership: GitOps repository hay managed config API.
5. Định nghĩa DoD, rollback limitations và error taxonomy.
6. Chốt action IDs/versions và người chịu trách nhiệm support.

**Kết quả:** ba action definitions có phạm vi nhỏ nhưng rõ, chưa vội bật production.

### Giai đoạn 2 — Xây workflow và preflight

1. Catalog/resource resolver gắn service ID với resource thực và môi trường.
2. API validation, actor/owner authorization, policy/approval.
3. Preview effective diff với target revision, TTL và warnings.
4. Idempotency, concurrency lock/lease, durable operation history.
5. Typed adapters cho config/HPA/restart; không nhận arbitrary command.
6. Verification theo action và runtime health, có fallback nếu không thể kiểm chứng.

**Kết quả:** developer có thể dùng cùng hợp đồng qua portal/CLI/API trong sandbox.

### Giai đoạn 3 — Thử lỗi và rà soát an toàn

1. Test schema và permission âm tính, quota, stale preview, duplicate retry.
2. Test HPA conflict, GitOps drift và restart lúc đang rollout.
3. Test worker crash/provider timeout và khả năng reconcile.
4. Test health fail và cách vận hành partial state.
5. Mời developer thực hiện task study, ghi lại chỗ dễ hiểu nhầm.
6. Đánh giá support/runbook, release readiness và data privacy.

**Kết quả:** evidence rõ trước khi cấp trạng thái **Supported** cho environment phù hợp.

### Giai đoạn 4 — Mở production theo rủi ro và đo kết quả

1. Chọn cohort nhỏ và dịch vụ đại diện, có monitoring và rollback plan.
2. Bật action theo môi trường, role, quota và mức rủi ro cụ thể.
3. Theo dõi completion, assisted actions, errors, repeat restarts và incidents.
4. Cải thiện message lỗi, tài liệu, guardrail và các adapter.
5. Version action contracts và công bố deprecation khi hành vi thay đổi.
6. Chỉ mở thêm workload stateful khi đã có drain/recovery semantics được kiểm chứng.

**Kết quả:** một sản phẩm day-2 self-service có vòng đời hỗ trợ, không phải các script tồn tại ngoài tầm quản lý.

## 17. Checklist đưa config/scale/restart vào trạng thái Supported

### Hợp đồng và quyền

- [ ] Có user goal, target kind, action ID/version và phạm vi môi trường.
- [ ] Input schema phân biệt config, capacity, autoscaling và restart.
- [ ] Key/value được allowlist, có type/range/relationship validation.
- [ ] Secret/IAM/network và data restore không bị biến thành config action chung.
- [ ] Catalog/resource resolver xác minh đúng service, owner và resource ID.
- [ ] API và lớp thực thi đều kiểm tra quyền theo actor/environment/target.
- [ ] Có chính sách quota, mức rủi ro, approvals và scope theo production.
- [ ] Có cooldown/rate limit cho restart và giới hạn khi trùng operation.

### An toàn khi thực thi

- [ ] Preview có effective diff, TTL và revision, không phải lời hứa kết quả tuyệt đối.
- [ ] Submit có idempotency và kiểm tra stale preview/conflicting operation.
- [ ] Desired state được ghi qua đúng owner GitOps hoặc managed API.
- [ ] Có retry/timeout/recovery semantics và durable operation history.
- [ ] Scale không xung đột HPA/KEDA hoặc bộ điều khiển khác.
- [ ] Restart có readiness/graceful drain/availability checks phù hợp workload.
- [ ] API không cho chạy command hoặc resource ID tùy ý ngoài contract.
- [ ] Có error codes rõ và không lộ plaintext secret trong logs/audit.
- [ ] Có phương án xử lý khi không thể rollback hoặc verification fail.

### Kiểm chứng và sản phẩm

- [ ] DoD đo trạng thái thật và health, không chỉ provider accepted.
- [ ] Có positive, negative, concurrency, failure và integration tests.
- [ ] Reference service chạy end-to-end trên runtime/version được hỗ trợ.
- [ ] Tài liệu how-to, troubleshooting và runbook được kiểm tra với action version.
- [ ] Có support owner và kênh phối hợp khi partial failure.
- [ ] Có metric completion/self-service/time to outcome, không chỉ số click.
- [ ] Có lịch kiểm tra version, support window, feedback và deprecation.

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Đổi cấu hình có kiểu và GitOps

Dịch vụ **order-api** dùng config có version trong Git và đọc biến môi trường lúc khởi động. Team muốn đổi **ORDER_RETRY_LIMIT** từ 3 lên 8 ở production.

Hãy thiết kế:

1. Config schema với default, type/range, các ràng buộc theo downstream.
2. Preview current/effective value và cảnh báo side effects.
3. Workflow ghi qua GitOps mà không tạo drift và điều kiện review.
4. Rolling application strategy, health/smoke và kiểm tra process đã đọc giá trị mới.
5. Cách revert config nếu tác động xấu, nêu điều gì không thể undo.
6. Ba negative tests về quyền, stale revision và field không được phép.

**Tiêu chí đạt:** không sửa runtime ngoài source of truth; kết quả được verify qua ứng dụng, không chỉ merge PR.

### Bài tập B — Mở rộng API có HPA

Inventory-api staging có HPA min=2, max=6, CPU target 70%. Developer muốn **chạy 10 replicas ngay** trước một load test.

Hãy phân tích:

- Vì sao thay trực tiếp Deployment replicas có thể không bền khi HPA hoạt động?
- Nên cho phép đổi HPA bounds, temporary capacity floor hay action khác?
- Cần kiểm tra quota, metrics freshness, scheduling, readiness và downstream như thế nào?
- Idempotency và expected revision có tác dụng gì nếu hai người submit cùng lúc?
- Cách xác minh config mới được áp mà không hứa throughput luôn tăng?
- Nếu không đủ node capacity, operation và thông báo lỗi nên thể hiện trạng thái nào?

### Bài tập C — Restart một worker có state

Một **payment-worker** tiêu thụ message có cơ chế retry và có thể ghi giao dịch xuống database. Nhiều consumer chưa ack đang xử lý message. Người trực đề nghị restart toàn consumer group khi queue lag tăng.

Hãy lập bảng:

1. Những bằng chứng cần đọc trước khi quyết định restart.
2. Điều kiện drain, ack, idempotency, checkpoint/partition cần kiểm tra.
3. Giới hạn số instance được restart đồng thời và timeout.
4. Cách tránh làm tăng duplicate side effects và DLQ.
5. Những trường hợp phải từ chối restart, cần escalations.
6. DoD và telemetry cho thao tác, khác gì HTTP API rolling restart?

**Tiêu chí đạt:** không nhầm “process chạy lại” với “giao dịch được xử lý an toàn”.

### Bài tập D — Xây bảng kiểm thử API action

Cho ba hành động **app.config.update**, **app.capacity.adjust** và **app.restart.rolling**, hãy đề xuất ít nhất:

- Bốn positive tests theo path/environment phù hợp.
- Sáu negative tests về schema/owner/quota/policy/stale revision/duplicate request.
- Hai fault-injection tests về workflow crash và mất telemetry.
- Cách đối chiếu catalog, operation history và runtime actual state.
- Kết quả mong đợi nếu một thao tác không thể verify do thiếu signal.
- Ba chỉ số outcome và hai chỉ số safety để theo dõi sau GA.

### Bài tập E — Diễn giải dữ liệu vận hành

Một kỳ có **100 user jobs hợp lệ**: 72 hoàn tất tự phục vụ, 12 hoàn tất sau hỗ trợ thủ công, 16 không hoàn tất. Portal lại báo 96 HTTP requests có mã 2xx.

Hãy tính completion rate và self-service resolution rate. Giải thích vì sao 96 responses 2xx không phải 96 người dùng đạt outcome. Đề xuất những thông tin còn thiếu để quyết định nên sửa config validation, HPA adapter hay restart policy.

### Câu hỏi tự kiểm tra

1. Vì sao ba action config/scale/restart không nên dùng cùng một DoD?
2. Requested, desired, effective và verified config khác nhau ra sao?
3. Vì sao chỉ sửa ConfigMap chưa đủ chứng minh process đã nhận giá trị mới?
4. Nguồn sự thật GitOps ảnh hưởng thế nào tới action cập nhật cấu hình?
5. Tại sao HPA có thể ghi đè một lệnh scale replicas thủ công?
6. Quota pass có đồng nghĩa cluster chắc chắn schedule đủ pods không?
7. Khi nào tăng replicas làm vấn đề database tệ hơn?
8. Restart rolling API cần những điều kiện nào để giảm gián đoạn?
9. Vì sao PDB không thể được dùng một mình để hứa rolling restart không downtime?
10. Queue worker cần điều kiện drain và idempotency gì trước khi restart?
11. Idempotency key khác resource revision ở điểm nào?
12. Vì sao preview phải có TTL và được kiểm tra lại trước apply?
13. Một provider trả 202 có đủ để đánh dấu SUCCEEDED không?
14. Một operation vừa được chấp thuận nhưng thiếu telemetry nên báo trạng thái gì?
15. Làm sao cân bằng self-service với permission, rate limit và approval theo risk?
16. Khi config revert, những side effects nào có thể vẫn tồn tại?

**Tiêu chí hoàn thành bài tập:** liên kết rõ **nhu cầu người dùng → hành động có kiểu → quyền và giới hạn → preview/version → execution → outcome có bằng chứng → recovery và trách nhiệm**, không chỉ mô tả câu lệnh kỹ thuật.

## Kết luận

**Cung cấp thao tác đổi cấu hình, mở rộng và khởi động lại có giới hạn** là một phần quan trọng của chương **Vận hành tự phục vụ** trong Internal Developer Platform. Giá trị không nằm ở việc có ba nút bấm trên portal, mà ở khả năng giúp developer **thay đúng trạng thái, trên đúng dịch vụ, trong đúng quyền hạn, với giới hạn rủi ro rõ và kết quả có thể kiểm chứng**.

Đổi config cần schema/ownership/version và quy tắc áp vào runtime; scale cần hiểu profile, autoscaler, quota, dependency và health; restart cần được giới hạn theo workload, availability, graceful drain và tần suất. **Service catalog, self-service API, policy engine, workflow bền vững, GitOps/reconciler và telemetry** phải phối hợp để mỗi action được truy vết và phục hồi phù hợp.

Một IDP hoạt động như sản phẩm nội bộ khi nó không chỉ nhận lệnh, mà còn giúp người dùng hiểu tác động, nhận phản hồi lỗi có ích và **hoàn thành mục tiêu vận hành an toàn mà không cần thao tác admin thủ công ngoài hợp đồng**.



