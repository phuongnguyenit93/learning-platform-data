# Xác nhận phạm vi ảnh hưởng trước thao tác gây gián đoạn

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như một **sản phẩm nội bộ**: lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai bằng golden paths, quản lý service catalog, dùng template, self-service API và chính sách bảo vệ trong suốt vòng đời vận hành. Khi dịch vụ đã có người dùng, dữ liệu và hệ thống phụ thuộc thực, một thao tác nhỏ trên portal có thể tạo hậu quả lớn hơn nhiều so với tên nút bấm.

Chủ đề **“Xác nhận phạm vi ảnh hưởng trước thao tác gây gián đoạn”** thuộc chương **Vận hành tự phục vụ**. Người dùng cần **biết mình sắp tác động tới ai, cái gì, ở đâu, trong bao lâu, với độ chắc chắn nào**, trước khi xác nhận; nền tảng phải có cơ chế từ chối hoặc giảm quy mô tác động ngoài ngưỡng an toàn.

*Disruptive operation* là một hành động có thể làm giảm availability, đổi đường đi của traffic, tạo độ trễ, ngắt xử lý, mất/đổi dữ liệu, ảnh hưởng quyền, dependency, chi phí hoặc khả năng khôi phục. Nó không nhất thiết phá hủy: restart một replica, scale xuống, thay cấu hình hoặc chuyển traffic đều có thể gây gián đoạn nếu workload chỉ còn một instance khỏe hoặc đang có tác vụ quan trọng.

Sau bài học, bạn có thể:

1. Xây **impact model** biểu diễn service, environment, resource, dependency, người dùng, dữ liệu và thời gian.
2. Dùng service catalog, runtime inventory, dependency graph và telemetry để lập **impact preview có nguồn bằng chứng**.
3. Phân biệt **confirmed facts, estimates và unknowns**; không bịa độ chính xác của blast radius/downtime.
4. Thiết kế **preflight, policy gates, risk-based approvals, xác nhận theo ngữ cảnh và hạn mức**.
5. Chống **time-of-check/time-of-use (TOCTOU)** khi owner, resource revision, replica count hoặc dependency thay đổi.
6. Tổ chức **progressive execution, concurrency control, pause/abort, verification và recovery**.
7. Kiểm thử các trường hợp sai quyền, stale preview, missing telemetry, partial failure và đánh giá bằng kết quả.

**Tình huống xuyên suốt:** Đội **team-inventory** sở hữu **inventory-api** production, có managed database và nhiều consumer upstream. Một on-call muốn rolling restart sau release; một lần khác nhóm muốn scale **notification-worker** xuống để tiết kiệm chi phí. IDP phải hiển thị liệu thao tác ảnh hưởng chỉ một instance, toàn production service, đường checkout, hàng đợi hay resource dùng chung. Nếu thiếu bằng chứng quan trọng, nền tảng không được hứa “không ảnh hưởng”.

Các số, endpoint, action ID, ngưỡng và chính sách trong bài đều là **giả định để học thiết kế**, không phải cấu hình thực tế. Cần thay bằng nguồn, quy định và số liệu đã được kiểm chứng trong tổ chức.

## 1. Một nút “Bạn có chắc không?” không đủ

### 1.1. Ý định, thao tác, hậu quả và bằng chứng là những khái niệm khác nhau

| Thành phần | Ví dụ inventory-api | Câu hỏi cần trả lời |
|---|---|---|
| **Ý định** | Làm mới process để khắc phục lỗi pool | User muốn giải quyết việc gì? |
| **Thao tác** | Rolling restart Deployment production | Controller đổi những instance nào? |
| **Hậu quả** | Instance thay lần lượt; request/DB reconnect có thể tăng | Ai thấy gián đoạn hoặc latency? |
| **Bằng chứng** | Replica readiness, rollout strategy, capacity và traces | Điều gì biết chắc, điều gì ước lượng? |
| **Kiểm chứng** | Runtime hội tụ, healthy capacity, SLI được quan sát | Làm sao biết trạng thái sau action? |

Hộp thoại “Restart inventory-api? [Cancel] [Yes]” giảm bấm nhầm sơ đẳng, nhưng không giải quyết **nhận biết phạm vi tác động**. Thay vì vậy, một preview có thể giải thích:

~~~text
Target: inventory-api / production
Action: rolling restart of one managed deployment
Observed now: 3/3 ready instances
Declared rollout strategy: at most 1 unavailable instance
Direct impact: replacement of application instances
Potential indirect impact: increased latency/retry to upstream callers
Data impact: no planned direct mutation; in-flight operations may be affected
Verification: rollout, readiness, error rate, dependency health
Important unknown: external clients outside service catalog
Evidence captured at: 09:50 UTC
Decision: revalidate before execution; no guarantee of zero downtime
~~~

Con số chỉ minh họa. Tên resource và readiness phải lấy từ runtime đã xác minh, không hardcode hoặc tin input client. **Giới hạn maxUnavailable là cấu hình rollout, không phải lời bảo đảm tuyệt đối về downtime thực tế.**

### 1.2. Những nhóm thao tác có thể gián đoạn

| Loại | Ví dụ | Cơ chế tác động |
|---|---|---|
| **Availability** | Restart, rollout, scale down, traffic switch | Instance không phục vụ, request đang xử lý |
| **Capacity/performance** | Giảm CPU/memory, worker concurrency | Latency, queue backlog, throttling/OOM |
| **Routing/network** | Sửa ingress, network policy, rotate certificate | Mất đường kết nối, lỗi TLS/auth |
| **State/data** | Restore DB, purge queue, delete volume | Mất/đổi dữ liệu, consistency, ordering |
| **Identity/security** | Revoke grant/secret, đổi trust root | Consumer chưa migrate bị từ chối |
| **Scheduling** | Node drain, zone/cluster migration | Workload chuyển nơi chạy, thay capacity |
| **Lifecycle** | Disable/decommission service | Consumer mất dependency, retention effects |

Cùng một tên như “restart” có ảnh hưởng khác nhau với HTTP API stateless, queue consumer có message lease, batch job dài hoặc stateful stream processor. **Phải đánh giá đúng loại workload và môi trường**, không chỉ nhìn action name.

### 1.3. Blast radius là dự báo có giới hạn

*Blast radius* bao gồm thành phần chịu tác động trực tiếp hoặc gián tiếp. Dependency graph có thể thiếu consumer ngoài catalog, traffic sampling không bao quát hết, và shared database có thể được dùng bởi batch jobs không khai báo.

Nên phân biệt:

- **Confirmed:** tài nguyên adapter định sửa, trạng thái hiện tại, actor/owner và revision đã xác minh.
- **Evidence-backed inferred:** upstream/downstream links từ catalog và telemetry, kèm thời điểm.
- **Estimated:** tỉ lệ traffic, downtime, duration, cost hoặc SLO impact.
- **Unknown:** consumer chưa discovery, thiếu metrics, trạng thái dữ liệu hoặc network path chưa rõ.

**Unknown không bằng zero impact.** Nếu hệ quan sát thiếu, UI phải hiển thị khoảng trống evidence và policy phải quyết định khi nào chặn, yêu cầu review hoặc giới hạn phạm vi hơn.

## 2. Mô hình phạm vi ảnh hưởng đa chiều

### 2.1. Sáu chiều tác động

1. **Resource scope:** resource ID, deployment, cluster, namespace, environment, region và các đối tượng thực bị thay.
2. **Service/dependency scope:** upstream callers, downstream capabilities, shared resources và owners.
3. **User/traffic scope:** tenant, user cohort, API route, business journey, traffic split, failure zone.
4. **Data/state scope:** transactions, data writes, backups, in-flight messages, state checkpoints và consistency.
5. **Time/reliability scope:** maintenance windows, duration, current incidents, SLO/error budget và thời điểm tải.
6. **Security/cost/operations scope:** IAM/network/data policies, quota/budget, on-call, khả năng recovery và audit.

Có thể gán điểm risk để sắp ưu tiên, nhưng không nên ẩn tất cả các chiều sau một nhãn “Low/Medium/High” khó giải thích. **Hard constraints và unknowns cần được thể hiện riêng**.

### 2.2. Phạm vi trực tiếp và gián tiếp

~~~mermaid
flowchart LR
    Web["Web checkout"] --> Gateway["API gateway"]
    Mobile["Mobile client"] --> Gateway
    Gateway --> Inventory["inventory-api production"]
    Inventory --> DB["Managed inventory database"]
    Inventory --> Pricing["pricing-api"]
    Inventory --> Queue["stock-events queue"]
    Worker["notification-worker"] --> Queue
    Reports["reporting batch job"] --> DB
~~~

Rolling restart inventory-api trực tiếp thay runtime instances của nó; Web/Mobile có thể chịu tác động **gián tiếp**. Thao tác không trực tiếp sửa pricing-api/DB/queue nhưng có thể thay tải, retry và kết nối. Ngược lại, restore DB có thể ảnh hưởng cả reporting job lẫn inventory-api vì **shared dependency**.

Scale down queue consumer có thể làm backlog tăng rồi biểu hiện thành dữ liệu cập nhật chậm hàng phút sau đó. **Tác động theo thời gian không phải lúc nào cũng thấy ngay trong HTTP error rate.**

### 2.3. Mẫu impact snapshot

~~~yaml
# Model minh họa do IDP định nghĩa, không phải manifest runtime chuẩn.
impactAssessment:
  actionId: service.restart.rolling
  target:
    serviceId: inventory-api
    environment: production
    deploymentId: dep-502
    resourceUid: deployment-uid-example
  directChanges:
    - rolling-replace-pods
  possiblyAffected:
    upstream:
      - web-checkout
      - mobile-client
    downstream:
      - managed-db/inventory-prod
      - pricing-api
  dataState:
    plannedDirectMutation: false
    inFlightRequests: potential-interruption
  time:
    plannedWindow: "2027-02-01T01:00:00Z/2027-02-01T01:30:00Z"
  evidence:
    runtimeRevision: rv-502
    dependencyGraphAsOf: "2027-02-01T00:55:00Z"
    metricsWindow: 15m
  uncertainty:
    - external-consumers-not-fully-discovered
  status: PREVIEW_ONLY
~~~

Trường **plannedDirectMutation: false** chỉ mô tả kế hoạch; không bảo đảm không có side effects. Trong sản phẩm thực, danh sách possiblyAffected phải được tạo từ nguồn có provenance, không tự phỏng đoán. Khôi phục desired state cũ cũng **không tự khôi phục** request lỗi, dữ liệu đã ghi hoặc chi phí đã phát sinh.

### 2.4. Các cấp phạm vi

| Đối tượng trực tiếp | Cơ chế giới hạn | Điều cần chứng minh tiếp |
|---|---|---|
| Một instance | UID chính xác, max disruptions, cooldown | Remaining healthy capacity |
| Một Deployment | Rolling/canary strategy và readiness | Capacity, traffic drain, SLI |
| Một môi trường | Environment binding và network scope | Shared dependencies không vượt môi trường |
| Nhiều services | Graph và thứ tự orchestration | Failure propagation, recovery order |
| Database production | Isolated restore, backup, PITR, cutover | Data consistency, RPO/RTO, overwrite risk |
| Traffic tenant/region | Routing split, canary groups | Propagation, sticky sessions, fallbacks |
| Platform shared resource | Ownership và capacity reservation | Khả năng ảnh hưởng nhiều tenant |
| Identity/network policy | Principal và rule scope | Consumer còn dùng credential/path cũ |

Không được gộp toàn bộ tác động thành “một environment” nếu resource dùng chung xuyên environment hoặc cùng một database có nhiều consumers.

## 3. Thu thập bằng chứng từ catalog, inventory và telemetry

### 3.1. Nguồn sự thật khác nhau cho các câu hỏi khác nhau

| Câu hỏi | Nguồn phù hợp | Hạn chế |
|---|---|---|
| Service/owner là ai? | Service catalog/ownership registry | Metadata stale |
| Resource hiện tại là gì? | Cloud/runtime inventory | UID/revision có thể thay |
| Desired state do ai quản lý? | GitOps/config/reconciliation system | Chưa chắc đã reconcile |
| Runtime khỏe và capacity thế nào? | Controller/readiness/metrics | Snapshot và độ trễ |
| Traffic từ ai, đi đâu? | Gateway/mesh/tracing | Sampling, thiếu instrumentation |
| Có shared dependency? | Declared graph + traces + inventory | Consumer ngoài catalog |
| Queue có job in-flight? | Broker/consumer lease/offset metrics | Thay đổi rất nhanh |
| Backup/recovery đã sẵn sàng? | Backup service + test evidence | Có snapshot chưa chứng minh restore |
| SLO/incident hiện tại? | Observability/incident system | Missing/stale metrics |
| Action có hợp lệ? | Policy engine + owner + approval | Policy version có thể đổi |

Không có một backend là nguồn chân lý cho mọi chiều. Impact assessor cần hiển thị **nguồn, timestamp và mức chắc chắn**, không suy runtime healthy chỉ từ graph catalog.

### 3.2. Resolve đúng resource trước khi dự báo

~~~mermaid
flowchart TD
    User["Developer chọn service và action"] --> Catalog["Catalog service/owner/env"]
    Catalog --> Resolver["Resource resolver: UID/revision/cluster"]
    Resolver --> Graph["Dependency and traffic graph"]
    Resolver --> Runtime["Runtime health/capacity snapshot"]
    Graph --> Impact["Impact assessor"]
    Runtime --> Impact
    Impact --> Policy["Policy, SLO, quota, data controls"]
    Policy --> Preview["Preview facts, estimates, unknowns"]
    Preview --> Decision{"Guardrails pass?"}
    Decision -- "Không" --> Block["Block hoặc remediation"]
    Decision -- "Có" --> Confirm["Xác nhận và approval theo risk"]
    Confirm --> Recheck["Revalidate ngay trước execution"]
~~~

Backend phải xác minh **service ID + environment + resource identity + owner + quyền action**. Nếu resource recreate, không theo tên hoặc label cũ mà tự chấp thuận tác động vào UID mới. Resource labels do workload tự đặt có thể bị giả mạo; cần kiểm tra nguồn có thẩm quyền.

### 3.3. Dependency graph có ngữ nghĩa và độ tin cậy

Một cạnh “A gọi B” nên có thêm nếu quan sát được:

- Direction, owner và data classification mỗi đầu.
- HTTP synchronous, queue asynchronous, shared DB read/write, batch/stream.
- Dependency bắt buộc, optional hoặc có fallback; fallback đã thử chưa?
- Tỷ lệ traffic, tenant, route, region, business journey.
- Timeouts, retries, circuit breakers và backpressure.
- Declared bằng metadata hay observed qua traces, có sampling nào?
- Timestamp, support owner, confidence và unknown gaps.

Một graph chỉ có tên service không đủ dự báo **traffic amplification**: nếu API upstream retry nhiều lần, một đợt mất instance có thể khuếch đại tải lên dependency, ngay cả khi restart đang đúng chiến lược.

## 4. Impact preview: nói rõ những gì đã biết và chưa biết

### 4.1. Thành phần của bản xem trước

Một preview hữu ích cho người thực hiện nên có:

1. **Intent và target:** action ID/version, mục đích, service/env, owner, resource UID và revision.
2. **Current state:** desired/effective configuration, health, số instance, release và resource conditions.
3. **Proposed change:** diff có kiểu, những tài nguyên thay trực tiếp, cách thức thực thi.
4. **Likely impact:** upstream users, downstream dependencies, traffic cohort, dữ liệu/state, security và cost nếu có căn cứ.
5. **Guardrails:** policy/permission, quota, maintenance window, SLO/error budget, healthy capacity và điều kiện riêng theo workload.
6. **Confidence và missing evidence:** nguồn/tuổi dữ liệu, ước lượng, những consumer chưa được xác minh.
7. **Execution plan:** thứ tự, batch size, pause/abort, timeout, monitoring và owner chịu trách nhiệm.
8. **Recovery:** bước có thể đảo ngược, điểm không thể quay lại và giới hạn của rollback.
9. **Confirmation:** mức risk, danh tính người xác nhận, các approvals, TTL, điều kiện cần re-preview.

Preview cần **đủ ngắn để đọc được** nhưng có thể mở chi tiết theo tầng. Với production, đừng ẩn một dependency nguy hiểm sau dòng “+5 more” mà người dùng phải cuộn nhiều màn mới thấy.

### 4.2. Mẫu nội dung xác nhận trên portal

~~~text
ACTION IMPACT REVIEW
Service: inventory-api                Environment: PRODUCTION
Owner: team-inventory                  Runtime: HTTP API
Action: Rolling restart               Reason: investigate connection pool
Target: Deployment dep-502             Revision: rv-502
Preflight snapshot: 2027-02-01 00:55:12 UTC

DIRECT CHANGE
  Replace application instances in a controlled rollout.
  Planned concurrency: at most 1 unavailable instance.
  Current ready instances: 3 / desired 3.

POSSIBLE INDIRECT EFFECTS
  Upstream: web-checkout, mobile-client (catalog + traffic evidence)
  Downstream: inventory-db and pricing-api may see reconnect/retries
  Data: no planned data mutation; in-flight requests may fail or retry

RISK AND VERIFICATION
  Authorization: PASS
  Runtime healthy capacity: PASS (time-bound snapshot)
  Error budget check: PASS according to configured policy
  Deployment conflict: NONE at snapshot time
  Unknown: callers outside captured dependency graph
  Zero downtime: NOT GUARANTEED

RECOVERY
  Can pause future rollout batches if controller supports it.
  Cannot undo request failures already experienced.
  Escalation: inventory on-call + platform runtime owner

CONFIRMATION
  Revalidate all hard checks immediately before execution.
  A new preview is required if target revision or scope changes.
~~~

Nội dung là ví dụ. Thực tế, phương thức rolling restart có thể không có khả năng pause từng batch nếu controller không hỗ trợ; hệ thống **không được hiển thị một nút Abort vô dụng** chỉ vì UX muốn có nút đó.

### 4.3. Preview cần phân biệt evidence và lời dự báo

| Nội dung | Cách viết không nên | Cách viết phù hợp |
|---|---|---|
| Availability | “Không downtime” | “Dự kiến thay tối đa 1 instance/lượt; không bảo đảm không mất request” |
| Affected services | “Không ảnh hưởng downstream” | “Không sửa downstream trực tiếp; có thể tăng retry/connection churn” |
| Traffic | “Chỉ 5% user bị ảnh hưởng” khi chưa có dữ liệu | “Canary nhắm 5% traffic; tỷ lệ thực được đo và có thể lệch” |
| Data | “An toàn tuyệt đối” | “Không có planned write; state/in-flight effects vẫn cần kiểm chứng” |
| Cost | “Tăng 12%” khi dựa vào một giả định | “Ước lượng theo pricing/profile; chưa tính load và autoscale” |
| Recovery | “Có thể rollback mọi thứ” | “Chỉ quay lại desired config; side effects không tự hoàn tác” |
| Dependency map | “Đã phát hiện tất cả callers” | “Graph có 4 confirmed callers; một số nguồn ngoài telemetry chưa được xác minh” |

**Hiển thị sự bất định là đặc tính của công cụ an toàn, không phải thiếu chuyên nghiệp.** Nếu một quyết định cao rủi ro phụ thuộc dữ liệu chưa có, hãy chặn hoặc tăng yêu cầu review, thay vì che unknown để user tiếp tục.

### 4.4. Bằng chứng có hạn dùng

Impact preview là snapshot tại một thời điểm. Sau đó deployment có thể đổi, autoscaler tăng replicas, incident được mở, database failover hoặc policy thay. Mỗi preview nên có:

- **previewId** và thời hạn TTL.
- **Request fingerprint** gắn actor, action version, normalized parameters và target.
- **Resource revision / ETag** từ nguồn có thẩm quyền.
- **Dependency graph version/asOf** và dữ liệu telemetry time window.
- **Policy decision/version**, approval requirement và các điều kiện.
- **Warnings/unknowns** và nguồn chứng cứ có thể truy ngược.
- **Invalidation rules:** thay target, risk class, owner, action/input hoặc preconditions thì preview không còn hiệu lực.

TTL chỉ **giới hạn thời gian dùng preview**, không bảo đảm dữ liệu không đổi trong TTL. Vì vậy apply vẫn phải **revalidate**; version check và policy evaluation ở execution là cần thiết.

## 5. Kiểm soát gián đoạn theo từng lớp rủi ro

### 5.1. Hard stops, conditional gates và warnings

**Hard stop:** không được tiếp tục vì vi phạm policy hoặc không thể bảo đảm ranh giới bắt buộc. Ví dụ quyền sai, service ngoài owner, production database thiếu approved restore plan, data retention conflict, không có tối thiểu healthy capacity theo policy.

**Conditional gate:** có thể tiếp tục khi thêm điều kiện như approval, maintenance window, canary trước, incident context hoặc chuẩn bị backup.

**Warning:** cung cấp thông tin cân nhắc nhưng không ngụy tạo thành policy bắt buộc, ví dụ có khả năng tăng latency trong khi mọi hard checks pass.

~~~yaml
# Risk policy minh họa của IDP, không phải chuẩn Kubernetes.
rules:
  - id: deny-out-of-scope
    when:
      ownerAuthorization: false
    decision: DENY
  - id: protect-minimum-availability
    when:
      healthyCapacityBelowThreshold: true
    decision: DENY
  - id: stateful-restore-prod
    when:
      actionCategory: data-restore
      environment: production
    decision: REQUIRE_DATA_OWNER_APPROVAL
    additionalChecks: [recovery-plan, backup-evidence, write-quiescence]
  - id: large-rollout-prod
    when:
      actionCategory: deployment
      environment: production
      targetTrafficPercentageAbove: 20
    decision: REQUIRE_STAGED_ROLLOUT
  - id: missing-critical-metrics
    when:
      verificationSignalsAvailable: false
    decision: BLOCK_OR_EXPLICIT_EMERGENCY_PROCEDURE
~~~

Các rules là minh họa; thực tế cần cách đánh giá được bảo vệ trước input giả và giải quyết xung đột policy. **Ngưỡng 20% chỉ là giả định**, không phải tỷ lệ canary tốt nhất cho mọi dịch vụ.

### 5.2. Phân loại tác động theo workload và environment

| Tình huống | Risk thường thấp hơn | Trường hợp cần review mạnh |
|---|---|---|
| Config không nhạy cảm trên dev | Schema hợp lệ, cô lập, có revert | Key ảnh hưởng security hoặc dữ liệu chung |
| Restart stateless service | Nhiều healthy replicas, graceful drain | Singleton production, không có capacity |
| Scale down worker | Queue không có lag, handler đã kiểm thử | Message in-flight, partition rebalance, backlog cao |
| Rollback binary | Artifact cũ còn hợp lệ, schema tương thích | Migration không tương thích và dữ liệu đã đổi |
| Rotate credential | Dual credential overlap, verified consumers | Provider chỉ một credential, nhiều clients chưa migrate |
| Restore database | Isolated copy, test restore | Ghi đè production, RPO/RTO và data owner |
| Decommission env | Không còn consumers, retention đủ | Shared resource, legal hold, unknown owner |

Cùng action có thể cần approval khác giữa dev, staging và production. **Đừng dùng nhãn production làm biến duy nhất**: còn criticality, số người dùng, data classification, thay đổi đang diễn ra và khả năng phục hồi.

### 5.3. Reliability constraints và error budget

Một action có thể technically valid nhưng **không nên thực hiện đúng lúc**:

- SLO đang suy giảm hoặc một incident chưa khép.
- Error budget đang thấp theo policy hoặc nguồn metric không đủ đáng tin.
- Ít instance healthy hơn mức dự kiến.
- Một availability zone mất capacity.
- Database đang failover, backup/restore hoặc migration.
- Có rollout hoặc thay config xung đột.
- Traffic cao điểm không nằm trong cửa sổ đã lên kế hoạch.
- On-call/support owner không thể ứng cứu khi có vấn đề.

Không nên đặt một công thức “error budget dưới X thì cấm mọi thay đổi” cho mọi thao tác. Một **recovery action có kiểm soát** trong incident có thể cần được thực hiện ngay, khác một thay đổi tối ưu chi phí không khẩn cấp. Policy phải phân biệt **change intent, incident severity, scope và evidence**.

### 5.4. Availability math và giới hạn dự báo

Với rollout, có thể kiểm tra các điều kiện như:

- Số instance đang ready và số tối thiểu phải duy trì.
- maxUnavailable/maxSurge hoặc cơ chế tương đương.
- Quota/capacity cho instance thay thế.
- Load per instance khi capacity giảm.
- Probe/readiness/graceful termination và thời gian traffic drain.
- HPA/autoscaler ownership và trạng thái hiện tại.

Ví dụ giả định **4 replicas** với **maxUnavailable=1** có kế hoạch cho tối đa một replica không sẵn sàng do rollout ở một thời điểm; nhưng nếu một replica khác bị lỗi bất ngờ, available capacity có thể thấp hơn dự kiến. **Không suy “4 trừ 1 = 3 luôn khỏe” như bảo đảm vận hành.**

Trong Kubernetes, **PodDisruptionBudget** chủ yếu liên quan đến những gián đoạn tự nguyện sử dụng Eviction API, không thể dùng một mình để cam kết Deployment rolling update giữ availability như mong đợi. Cần kiểm tra **rollout strategy và runtime signals**; PDB chỉ là một lớp bổ trợ trong những tình huống thích hợp.

### 5.5. Quota, chi phí và dependency saturation

Một thay đổi scale up có thể nằm trong quota nhưng thiếu node capacity; scale down có thể tiết kiệm chi phí nhưng làm tăng queue lag; tăng replicas API có thể làm quá tải số connection cho phép của database.

Preview nên có **capacity headroom, downstream constraints, resource profile và estimate cost** khi nguồn phù hợp. Nếu không có mô hình dự báo chi phí đáng tin, ghi rõ đây là **ước lượng có giả định**. Không tự biến cost preview thành một bảo đảm ngân sách.

## 6. Xác nhận theo rủi ro: đòi hỏi hiểu rõ, không thao tác rườm rà

### 6.1. Confirmation và approval là hai cơ chế khác nhau

**Confirmation:** người yêu cầu được xem phạm vi tác động và tự xác nhận ý định trước khi action bắt đầu.

**Approval:** người hoặc hệ thống có thẩm quyền độc lập chấp thuận hành động theo policy. Người yêu cầu có thể **không có quyền tự chấp thuận**, ngay cả khi đã nhập tên service và lý do.

**Authorization:** bảo đảm người dùng được phép yêu cầu/áp action trên target. Người dùng có quyền mở trang catalog **không đồng nghĩa** có quyền chạy action.

**Preflight:** kiểm tra điều kiện kỹ thuật/hệ thống. Một approval không thay thế việc runtime đã đủ healthy capacity; ngược lại, preflight PASS không thay approval.

### 6.2. Cấp độ xác nhận phù hợp

| Mức tác động | Cơ chế UI có thể áp dụng | Backend vẫn phải làm |
|---|---|---|
| Thấp, dễ đảo trên dev | Xem diff và nút xác nhận thường | Authz, validation, audit |
| Trung bình trên staging | Tóm tắt impact, warnings, lựa chọn rollback | Revision check, quota, conflict detection |
| Production có thể gây gián đoạn | Review service/env, scope, time, owner, recovery | Risk policy, change window, revalidation |
| Production với nhiều dependent consumers | Impact map, top affected, approval theo risk | Evaluate graph evidence, owner và dependencies |
| Phá hủy dữ liệu | Xác nhận resource và dữ liệu bị mất/ghi đè, risk approval | Backup/retention/hold, separation of duties |
| Khẩn cấp trong incident | Incident ID, fast lane policy có audit | Scoped on-call authorization và hậu kiểm |

Không nhất thiết bắt người dùng nhập nguyên tên resource cho mọi thay đổi nhỏ. Với delete production database, **xác nhận đối tượng cụ thể và hậu quả** có giá trị hơn nút Yes/No chung. Nhưng nhập tên cũng chỉ giảm bấm nhầm, **không bảo vệ khỏi sai scope ở backend**.

### 6.3. Thiết kế confirmation chống nhầm environment

Một màn hình production nên luôn thể hiện rõ:

- **Environment và region/tenant** trong vùng xác nhận, không chỉ ở breadcrumb.
- **Resource identity** và owner thật; phân biệt display name với UID.
- **Operation semantics:** rolling restart hay full stop, scale down đến mức nào.
- **Số lượng/cấp độ tác động:** bao nhiêu instances, service consumers, queue partitions, dữ liệu.
- **Current vs planned state** và thời điểm lấy snapshot.
- **Consequence:** tác động có thể, không thể quay lại, unknowns.
- **Monitoring/rollback/escalation** và yêu cầu người trực khi cần.
- **Approval và schedule:** đã đủ điều kiện hay còn chờ.

Nếu đã chọn dev rồi chuyển production qua một selector, **preview/confirmation cũ phải bị vô hiệu**, không giữ nguyên nút Apply.

### 6.4. Một mẫu confirmation minh họa

~~~text
CONFIRM A HIGH-IMPACT OPERATION

Action: Scale down notification-worker production
From: 8 active consumers
To: 2 active consumers
Queue lag observed: 14,000 messages (snapshot)
Unacked/in-flight work: Present
Shared downstream: notifications-provider
Potential effect: backlog growth, delayed notifications
Unknown: processing time distribution for current in-flight jobs

Result: BLOCKED BY POLICY
Reason: current queue lag and in-flight work exceed safe-downscale gates

Suggested next steps:
  - Inspect consumer health and queue lag trend
  - Use graceful drain policy and choose a smaller staged reduction
  - Retry preview after required conditions are met
  - Request on-call review only through approved exception workflow
~~~

Một confirmation tốt có thể kết luận **không được tiếp tục**. Việc buộc người dùng phải hiểu tác động rồi vẫn cho nhấn “Force” vượt policy chỉ tạo ảo giác kiểm soát.

### 6.5. Tách policy cứng và nội dung giải thích UX

Đội nền tảng có thể làm UI gọn hơn, nhưng **không được cho phép bypass hard constraints bằng API/CLI**. Preflight phải được chạy ở backend và gần thời điểm execution. Preview phải có version để portal, CLI và automation cùng hiểu.

## 7. Quyền, phê duyệt và separation of duties

### 7.1. Policy cần xét đủ ngữ cảnh

~~~text
decision = evaluate(
  verified_actor_identity,
  verified_service_owner,
  requested_action_and_version,
  resolved_resource_uid_and_environment,
  desired_change_and_effective_diff,
  data_classification_and_service_criticality,
  dependency_and_traffic_exposure,
  change_or_incident_context,
  maintenance_and_reliability_conditions,
  approval_status_and_policy_version
)
~~~

Đây là **pseudocode minh họa**. Quyền phải dựa vào identity/ownership/resource từ nguồn có thẩm quyền, không tin teamName hay riskLevel do client tự nhập.

### 7.2. Approval gắn với phạm vi, không phải giấy phép tổng quát

Một approval record nên ràng buộc:

- Actor/requester, role và approval authority.
- Service/environment/target UID/revision.
- Action ID/version và normalized parameters.
- Impact preview ID/hash, risk assessment và các warnings cần acknowledge.
- Change window, incident ID, expiry/TTL và support contact.
- Required approvers và separation of duties nếu policy yêu cầu.
- Những điều kiện làm approval không còn hợp lệ.

Nếu action sửa từ **scale 8→6** thành **scale 8→1**, không được dùng lại approval cũ. Nếu target chuyển owner hoặc environment, phải đánh giá lại.

### 7.3. Hành động khẩn cấp và break-glass

Trong incident, đường approval tiêu chuẩn có thể quá chậm, nhưng bỏ toàn bộ policy có thể tạo sự cố thứ hai. Một đường emergency được thiết kế trước có thể:

- Chỉ cho on-call/incident responders được ủy quyền.
- Gắn incident ID, reason, resource/action scope và TTL.
- Cấp quyền JIT phù hợp và audit đầy đủ.
- Có staged execution/recovery plan khi có thể.
- Báo người chịu trách nhiệm và hậu kiểm các quyết định.
- Không bỏ qua các ranh giới dữ liệu/pháp lý bắt buộc nếu policy không cho ngoại lệ.

**Break-glass không phải một nút “ignore all checks”.** Nó là **con đường có chính sách riêng**, với quy tắc rủi ro và bằng chứng.

### 7.4. Approval có thể hết hiệu lực khi hiện trạng đổi

Ví dụ owner duyệt rollback lúc có 5 replicas khỏe; 10 phút sau chỉ còn 2/5. Khi bắt đầu, nền tảng phải **revalidate**. Approval có thể vẫn còn hiệu lực về quyền, nhưng thao tác phải bị chặn về kỹ thuật hoặc điều chỉnh kế hoạch nếu health/capacity không đạt.

Nói cách khác, approval cho phép một **ý định trong phạm vi**, không bảo đảm action luôn được áp dù mọi điều kiện vật lý đã khác.

## 8. Kiến trúc impact preview và workflow an toàn

### 8.1. Những thành phần chịu trách nhiệm

~~~mermaid
flowchart TD
    UI["Developer portal / CLI"] --> API["Operations API"]
    API --> Catalog["Catalog + ownership"]
    API --> Resolver["Runtime resource resolver"]
    Resolver --> Graph["Dependency and traffic graph"]
    Resolver --> Signal["Health / capacity / SLO / data evidence"]
    Graph --> Impact["Impact assessor"]
    Signal --> Impact
    Impact --> Policy["Policy + approval engine"]
    Policy --> Preview["Bound preview ID + revision + TTL"]
    Preview --> Workflow["Durable operation workflow"]
    Workflow --> Recheck["Fresh policy / resource preflight"]
    Recheck --> Adapter["Typed action adapter"]
    Adapter --> Verify["Observed outcomes / health gates"]
    Verify --> Audit["Impact history and audit"]
    Audit --> API
~~~

Operations API chuẩn hóa action và input; resource resolver xác định đúng target; impact assessor tổng hợp facts/estimates/unknowns với nguồn; policy kiểm quyền/rủi ro; orchestrator bảo đảm thứ tự và recovery; adapter áp thay đổi theo runtime; verification kiểm tra hệ thống thực. Các khối có thể thuộc cùng một ứng dụng, nhưng **ranh giới trách nhiệm phải rõ**.

### 8.2. Chỉ hỗ trợ hành động có schema/impact contract

| Action | Tham số chính | Impact biết được |
|---|---|---|
| service.restart.rolling | Service/env, rollout profile | Instance thay thế, readiness, upstream traffic |
| service.capacity.scale-down | Target, capacity, drain policy | Replicas/concurrency và backlog có thể tăng |
| deployment.rollback | Artifact/config revision | Các phiên bản và tương thích với dữ liệu |
| traffic.shift | Route, cohort, tỷ lệ traffic, bước rollout | Consumer exposure và health gates |
| database.restore-isolated | Backup/PITR và target cô lập | Phạm vi dữ liệu mới tạo, quyền và chi phí |
| database.restore-in-place | Managed DB + restore point | Ghi đè dữ liệu và downtime tiềm năng |
| environment.decommission | Environment/resource inventory | Dependency, retention và irreversible delete |
| identity.credential.rotate | Credential ref + cutover strategy | Consumers còn sử dụng bản cũ |

Một endpoint nhận arbitrary shell command hoặc SQL rồi trả một risk score chung **không có hợp đồng blast radius đáng tin cậy**. Hành động chưa được kiểm chứng nên giữ trạng thái Unsupported/Preview, không quảng bá self-service production.

### 8.3. Chuỗi revalidation trước execution

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as Operations API
    participant I as Impact and policy
    participant W as Workflow
    participant R as Runtime
    U->>A: Preview action,target,parameters
    A->>I: Resolve target and evaluate evidence
    I-->>A: Impact, warnings, unknowns, revision, TTL
    A-->>U: Preview and required gates
    U->>A: Confirm preview + request fingerprint
    A->>W: Accept bounded operation
    W->>I: Revalidate scope, ownership, health, policy
    alt State changed or gate failed
        I-->>W: STALE_PREVIEW or DENIED
        W-->>U: New preview / remediation
    else Eligible
        W->>R: Apply one bounded step
        R-->>W: Observed state
        W->>I: Verify health / data / impact
        W-->>U: Verified outcome or remediation
    end
~~~

Điểm cốt lõi là **TOCTOU**: một review đúng lúc 09:00 không bảo đảm resource, owner, data hoặc error budget vẫn tương tự lúc 09:12. Version/ETag và preflight cần áp ngay trước thực thi; khi scope thay đổi đáng kể phải yêu cầu review mới.

### 8.4. Durable operation state và không báo thành công quá sớm

Một mô hình trạng thái phù hợp:

- **ACCEPTED:** yêu cầu được ghi, chưa chạy.
- **AWAITING_APPROVAL:** chờ duyệt trong phạm vi/TTL.
- **PREPARING:** revalidate, lock, quota/capacity, execution plan.
- **RUNNING:** adapter thực thi từng bước.
- **OBSERVING:** runtime và SLI/data metrics được theo dõi.
- **SUCCEEDED:** DoD theo action contract đạt.
- **PAUSED/REMEDIATION_REQUIRED:** hard gate fail hoặc partial apply.
- **ROLLED_BACK/MANUAL_INTERVENTION:** recovery được xác minh hoặc có owner xử lý.

Một HTTP 202, một controller response 200 hoặc một bản config đã merge **không chứng minh** outcome thành công. Workflow phải ghi bằng chứng actual state và những điểm còn unknown.

### 8.5. Idempotency, concurrency và compatibility

**Idempotency** ngăn client retry tạo nhiều restart/restore khi mất mạng. Key cần gắn actor, target, action/version, normalized payload trong phạm vi hợp đồng. Cùng key và payload khác phải báo conflict.

**Optimistic concurrency** phát hiện resource revision mới, không ghi đè stale preview.

**Lock/lease** theo resource/service/env chặn các operation xung đột; lease phải có cách recovery sau crash. Ví dụ restart cùng lúc rollback release phải được serialize hoặc reject, trong khi hai query metrics chỉ đọc có thể song song.

**Action compatibility matrix** phải xét cùng desired-state fields, shared dependency và data state, không suy hai action độc lập chỉ vì tên khác nhau.

## 9. API minh họa: preview, xác nhận, operation status

### 9.1. Yêu cầu preview

~~~http
POST /platform/v1/services/inventory-api/impact-previews
Content-Type: application/json

{
  "actionId": "service.restart.rolling",
  "actionVersion": "1.0",
  "environment": "production",
  "parameters": {
    "targetScope": "deployment",
    "rolloutProfile": "controlled",
    "maxConcurrentDisruptions": 1
  },
  "reason": "INC-321: investigate recurrent connection-pool failures"
}
~~~

Đây là API **giả định của IDP**, không phải API chuẩn của Kubernetes hay Backstage. Input phải được validate, target/owner/role được xác minh từ nguồn đáng tin và mọi giới hạn effective do backend quyết định.

### 9.2. Response preview thể hiện độ chắc chắn

~~~json
{
  "previewId": "impact-prev-580",
  "status": "ELIGIBLE_WITH_WARNINGS",
  "expiresAt": "2027-02-01T01:05:00Z",
  "actionId": "service.restart.rolling",
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "deployment-uid-example",
    "revision": "rv-502"
  },
  "impact": {
    "direct": [{"id": "dep-502", "change": "rolling-restart"}],
    "possiblyAffected": [
      {"serviceId": "web-checkout", "relation": "upstream", "evidence": "observed"},
      {"serviceId": "mobile-client", "relation": "upstream", "evidence": "declared"}
    ],
    "dataState": {"plannedDirectWrite": false, "inFlightRequestsAtRisk": true},
    "downtimeEstimate": {
      "value": null,
      "reason": "insufficient-reliable-traffic-model"
    },
    "unknowns": ["unregistered-external-callers"]
  },
  "checks": [
    {"id": "authorization", "status": "PASS"},
    {"id": "runtime-ready", "status": "PASS", "observed": "3/3"},
    {"id": "operation-conflict", "status": "PASS"},
    {"id": "dependency-coverage", "status": "WARN"}
  ],
  "evidence": {
    "resourceRevision": "rv-502",
    "graphAsOf": "2027-02-01T00:55:00Z",
    "healthAsOf": "2027-02-01T00:56:00Z"
  },
  "approval": {"required": true, "policy": "production-risk-review"}
}
~~~

**Downtime không có bằng chứng thì trả unknown/null, không phải 0.** Phải phân biệt dữ liệu do runtime chứng minh với quan hệ chỉ được khai báo. Backend nên ký/ràng buộc preview record với actor, target, parameters, policy, TTL và revision để không bị dùng lại trên request khác.

### 9.3. Submit với idempotency và expected revision

~~~http
POST /platform/v1/services/inventory-api/operations
Idempotency-Key: inventory-prod-restart-req-580
If-Match: "rv-502"
Content-Type: application/json

{
  "previewId": "impact-prev-580",
  "actionId": "service.restart.rolling",
  "actionVersion": "1.0",
  "environment": "production",
  "parameters": {
    "targetScope": "deployment",
    "rolloutProfile": "controlled",
    "maxConcurrentDisruptions": 1
  },
  "acknowledgedImpact": true,
  "reason": "INC-321: controlled restart after diagnostics"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-580
Content-Type: application/json

{
  "operationId": "op-580",
  "state": "AWAITING_APPROVAL",
  "statusUrl": "/platform/v1/operations/op-580"
}
~~~

**acknowledgedImpact: true chỉ ghi ý định UX**, không thay authorization, approval, health gates hay quyền được thực thi. Backend phải kiểm tra request fingerprint, preview còn hạn, các hard checks và quyền ở execution.

### 9.4. Operation result minh bạch

~~~json
{
  "operationId": "op-580",
  "state": "VERIFYING",
  "target": "inventory-api/production",
  "steps": [
    {"name": "revalidate", "state": "SUCCEEDED"},
    {"name": "rolling-replace", "state": "SUCCEEDED"},
    {"name": "runtime-health", "state": "RUNNING"},
    {"name": "sli-observation", "state": "PENDING"}
  ],
  "observedImpact": {
    "maxUnavailableInstances": 1,
    "requestErrorsAttributableToChange": "UNKNOWN"
  },
  "evidenceRefs": ["deployment/dep-503", "metrics/window-580"],
  "recoveryRef": "/docs/day2/restart-recovery"
}
~~~

**VERIFYING không được hiển thị là SUCCEEDED.** Tổng HTTP 5xx tăng chưa chắc toàn bộ do operation; cần mô hình nhân quả/bằng chứng thích hợp. Một số hậu quả nghiệp vụ có thể cần quan sát lâu hơn thời gian rollout.

### 9.5. Error taxonomy có thể hành động

| Error | Ý nghĩa | Next step |
|---|---|---|
| TARGET_CHANGED | UID/revision đổi | Preview lại trên target mới |
| PREVIEW_EXPIRED | Snapshot quá TTL | Tạo preview mới |
| POLICY_DENIED | Quyền/risk bị chặn | Chọn action hợp lệ hoặc xin approval |
| DEPENDENCY_GRAPH_INCOMPLETE | Thiếu evidence quan trọng | Thu evidence, review thủ công |
| HEALTH_GATE_FAILED | Quá ít healthy capacity | Khôi phục health trước |
| CONFLICTING_OPERATION | Có rollout/restore khác | Chờ hoặc phối hợp owner |
| QUOTA_OR_CAPACITY_INSUFFICIENT | Không đủ tài nguyên an toàn | Chỉnh profile/window |
| APPROVAL_EXPIRED | Quyết định duyệt quá hạn | Xin review lại |
| IMPACT_VERIFICATION_UNAVAILABLE | Không đo được tín hiệu cần | Pause/escalate, không giả PASS |
| RECOVERY_REQUIRED | Partial apply chưa giải quyết | Runbook, support owner và incident |

Không để error response tiết lộ tên resource, customer hoặc chính sách nội bộ nhạy cảm của team khác cho actor không có quyền.

## 10. Progressive execution hạn chế blast radius thực

### 10.1. Preview đúng chưa đủ nếu executor không được giới hạn

Cần có:

- **Canary/limited batches:** thay instance hoặc traffic theo phần nhỏ.
- **Concurrency ceiling:** tối đa số target bị ảnh hưởng cùng lúc.
- **Readiness/SLI gates:** chỉ tăng scope sau khi kiểm chứng.
- **Graceful drain:** hoàn thành/cắt request/message theo workload semantics.
- **Timeout/retry budgets:** tránh thao tác treo hoặc retry storm.
- **Pause/abort khi runtime hỗ trợ:** ngừng bước tiếp, không giả định undo bước đã áp.
- **Rollback/compensation có điều kiện:** khôi phục desired state, kiểm chứng runtime và nghiệp vụ.
- **Owner/on-call escalation:** khi partial failure không thể tự phục hồi.

~~~mermaid
flowchart TD
    A["Fresh preflight / policy"] --> B{"Canary eligible?"}
    B -- "No" --> X["Block or approved alternative"]
    B -- "Yes" --> C["Apply small bounded step"]
    C --> D["Observe readiness, SLI, dependencies"]
    D --> E{"All critical gates pass?"}
    E -- "Yes" --> F{"More steps?"}
    F -- "Yes" --> G["Next bounded batch"]
    G --> D
    F -- "No" --> H["Final verification and audit"]
    E -- "No / Unknown" --> I["Pause future steps"]
    I --> J["Recovery / compensation if safe"]
    J --> K["Escalation, residual impact report"]
~~~

Không hứa 5% canary = chính xác 5% end users nếu traffic skew, sticky sessions hoặc routing propagation làm tỷ lệ thực khác. Gate phải có observation window hợp lý và kiểm tra telemetry đủ tin cậy.

### 10.2. Quan sát cả tín hiệu nghiệp vụ

Tùy workload, nên theo dõi:

- Availability, error rate, p95/p99 latency và saturation.
- Business transaction success, conversion, thanh toán hoặc freshness.
- Queue backlog/lag, retry, DLQ và in-flight work.
- Database connections, locks, replication lag, storage/capacity.
- Container readiness, OOM/restart loops, scheduling.
- Data reconciliation/checksums cho thao tác stateful.
- Metrics freshness/sampling/coverage để biết mức đầy đủ evidence.

**Missing telemetry không phải PASS.** Với traffic quá thấp, measurement có thể chưa có độ tin cậy; risk policy quyết định PAUSE, kéo dài observation hoặc review khác.

### 10.3. Không chạy xung đột song song

Ví dụ matrix:

| Action đang chạy | Action mới | Quyết định |
|---|---|---|
| Rolling restart | Rollback release cùng Deployment | Serialize/reject; ưu tiên incident theo policy |
| Worker scale-down | Queue repartitioning | Chặn nếu state/assignment có thể tương tác |
| Database restore | Application writes/cutover | Workflow phối hợp, không chạy độc lập |
| Credential rotation | Network rule change cùng identity | Review thứ tự và compatibility |
| Traffic canary | Emergency abort | Một orchestrator điều phối, audit |
| Log query read-only | Metric query read-only | Thường có thể song song trong quota |

Lock cần lease/failure recovery, không để deployment bị khóa vĩnh viễn khi workflow worker crash.

## 11. Recovery và điểm không thể đảo

### 11.1. Ba loại khôi phục

1. **Desired state rollback:** quay manifest/config/release về version trước.
2. **Runtime recovery:** các controller/process về trạng thái thực sự khỏe.
3. **Business/data recovery:** dữ liệu, request và message outcomes được kiểm chứng.

Một rollback image có thể thành công ở lớp 1 nhưng không làm cũ schema database; một lần scale down được đảo ngược không hoàn tác thời gian queue lag tăng. Preview phải nói rõ **lớp nào được hỗ trợ và bằng chứng nào còn thiếu**.

### 11.2. Point of no return

Những bước như ghi đè database, purge queue, xóa volume sau retention grace, revoke credential cũ, áp migration không tương thích hoặc cắt traffic sang schema mới có thể **không đảo ngược dễ dàng**. Nên có confirmation/approval tại **ranh giới không thể quay lại**, không chỉ ở đầu một workflow kéo dài.

Một recovery plan nên nêu trigger, scope, approver/owner, cửa sổ hành động, artifact/backup availability, steps, verification, residual impacts, communication và audit. Câu “có lỗi thì rollback” không có giá trị nếu backup không khôi phục được hoặc artifact cũ không tương thích.

### 11.3. Khi không thể xác minh rollback

Nếu controller báo revert thành công nhưng application error rate vẫn cao hoặc dữ liệu chưa nhất quán, operation không được đánh dấu **ROLLED_BACK_VERIFIED**. Cần trạng thái **REMEDIATION_REQUIRED**, chỉ rõ người xử lý và link runbook. Một timeout cũng không chứng minh rollback thất bại hoàn toàn; workflow phải đối chiếu actual state trước khi retry.

## 12. State, data và tác động chậm theo thời gian

### 12.1. Scale down queue worker

Giảm consumers từ 8 xuống 2 có thể làm backlog tăng và message lease/retry thay đổi. Trước confirmation:

- Kiểm tra arrival/processing rate, queue lag trend và in-flight tasks.
- Xác định partition assignments, ack/commit, graceful drain và idempotency.
- Kiểm tra retry/DLQ, priority tasks và SLO message freshness.
- Mô hình hóa khả năng catch up dựa vào evidence, ghi rõ giới hạn.
- Xác định từng bước giảm, thresholds dừng và rollback capacity.
- Kiểm tra shared queue consumers và downstream owner.

Nếu không có bằng chứng về in-flight work và state semantics, **không nên cấp nút scale-down production như thao tác low-risk mặc định**.

### 12.2. Database restore: bản sao khác ghi đè

Restore vào **môi trường phục hồi cô lập** thường có blast radius khác hoàn toàn restore đè production. Preview cần:

- Database ID, owner, classification, region và consumer graph.
- Backup/PITR point, integrity evidence, encryption và retention.
- **RPO:** dữ liệu sau điểm khôi phục có thể không tồn tại trong bản restored.
- **RTO:** ước lượng thời gian gồm cả verification; không bảo đảm nếu chưa thử.
- Writes in progress, quiesce/cutover và replication dependencies.
- Dữ liệu nào bị ghi đè và approval của data owner.
- Plan kiểm tra consistency, query/transaction và backup trước thao tác.
- Cleanup của recovery environment theo policy.

“Snapshot tồn tại” chưa chứng minh có thể phục hồi an toàn. Với overwrite production, không được dùng một checkbox tương đương restart staging.

### 12.3. Decommission service hoặc environment

Một env bị coi là “unused” vẫn có thể có nightly batch job, callback, data retention/legal hold, shared bucket, backup hoặc consumers ngoài catalog. Impact analysis cần resource inventory, usage evidence, dependency/ownership review, retention, grace/soft-delete khi được hỗ trợ và irreversible cleanup step. Có thể triển khai **disable → observe → delete** để giảm unknown impact; không xóa thẳng khi policy/consumer coverage chưa đạt.

### 12.4. Credential và network changes

Rotate secret, trust root, certificate hoặc network policy ảnh hưởng các consumer **không cùng lúc**. Preview cần xác định ai dùng bản cũ, trạng thái chuyển đổi, có overlap/dual credentials không, nguồn xác minh TLS/auth, thời điểm cutover và revoke. Nếu provider chỉ hỗ trợ một credential, cần maintenance/recovery plan. Khi emergency revocation là cần thiết vì rò secret, ghi rõ đánh đổi security/availability theo luồng incident thay vì tự tuyên bố không tác động.

## 13. Case study A — Rolling restart inventory-api production

### 13.1. Bối cảnh

**Inventory-api** thuộc team-inventory, chạy HTTP API production trên ba instances đang ready, dùng managed database và có các clients của web checkout. Sau một release, team nhận thấy connection pool có thời điểm suy giảm. On-call muốn rolling restart từng instance.

Trước khi mở action, hệ thống cần biết:

- Service owner, incident/change reference và quyền on-call.
- Deployment ID, revision, artifact digest và runtime UID.
- Rolling strategy, max unavailable/surge, probes và khả năng graceful drain.
- CPU/memory/quota headroom, khả năng schedule thay thế.
- Error/latency/availability metrics, error budget và tình trạng incident.
- Upstream traffic, database connections, retry policies và shared dependencies.
- Hợp đồng hỗ trợ restart, recovery path và người chịu trách nhiệm.

Một golden path có default tốt **không thay thế kiểm chứng runtime thực tại thời điểm preview**.

### 13.2. Ma trận direct và indirect effects

| Đối tượng | Tác động | Bằng chứng | Bất định |
|---|---|---|---|
| Deployment inventory-api | Thay instances theo rollout | Runtime UID, replica/strategy | Instance mới có thể fail readiness |
| Web checkout | Một số requests có thể retry/error | Gateway/tracing | Không chắc attribution của mọi lỗi |
| Database | Reconnect và tăng churn trong pool | Connection metrics | Có thể sát giới hạn connection |
| Pricing API | Pattern outbound traffic có thể đổi | Dependency graph | Traces có sampling |
| Dữ liệu nghiệp vụ | Không planned overwrite | Application contract | In-flight transaction có thể commit trước timeout |
| On-call/owner | Theo dõi và phục hồi nếu fail | Runbook/incident | Telemetry có thể gián đoạn |

Không được viết “Database không ảnh hưởng” chỉ vì operation không gọi DB admin API. Thay một client runtime có thể thay đổi connection patterns và tải của downstream.

### 13.3. Preview và decision mẫu

~~~text
Target: inventory-api / PRODUCTION
Action: service.restart.rolling
Revision: rv-502
Current healthy instances: 3 of 3
Proposed batch: at most 1 disruption per step

PASS: actor/owner permission
PASS: resource revision and rollout capability
PASS: sufficient runtime capacity at snapshot time
PASS: no conflicting deployment
WARN: database connection headroom near threshold
WARN: unknown external consumers outside observed graph
REQUIRES: on-call approval + staged monitoring
NO CLAIM: zero downtime or no in-flight request failures

Decision: REVIEW_REQUIRED
Revalidate health, permissions and resource state at apply.
~~~

Đây là tình huống giả định. Nếu số healthy instances giảm khi chờ approval, executor phải từ chối hoặc yêu cầu re-preview, không chấp nhận plan cũ.

### 13.4. Execution có kiểm soát

1. Lưu preview, evidence và approval gắn request fingerprint.
2. Revalidate target/resource UID, policy, health và quota/capacity.
3. Áp một bước restart theo strategy đã được hỗ trợ.
4. Quan sát readiness, error rate, database connection saturation.
5. Nếu gates đạt, tiếp tục những instances còn lại.
6. Nếu FAIL/UNKNOWN vượt policy, **dừng thay thêm**, cập nhật state và owner.
7. Chạy recovery khi khả thi; kiểm tra thực trạng, không chỉ gọi command rollback.
8. Lưu impact history: dự đoán vs quan sát, incident, residual risks.

**Dừng bước tương lai không hoàn tác request đã thất bại.** DoD có thể bao gồm rollout/reconciliation và cửa sổ SLI; incident “đã khôi phục” là một kết luận nghiệp vụ riêng.

## 14. Case study B — Giảm consumer capacity và tác động trễ

### 14.1. Tình huống

Team notification muốn giảm **notification-worker** từ 8 xuống 2 consumers để tiết kiệm tài nguyên. Queue có backlog lớn, message leases còn hiệu lực và downstream provider có rate limit. Nút “Replicas=2” nếu chỉ kiểm tra schema/quota có thể đánh giá sai rủi ro.

### 14.2. Evidence tối thiểu

| Câu hỏi | Nguồn evidence | Nếu thiếu |
|---|---|---|
| Backlog và trend? | Broker queue depth/lag | Không dự báo được delay |
| Incoming rate? | Producer/broker metrics | Không biết backlog sẽ tăng hay giảm |
| Processing rate per consumer? | Worker runtime metrics | Không đánh giá được capacity sau scale |
| In-flight/leased messages? | Broker/consumer metadata | Không biết safe drain |
| Handler idempotency? | Golden path/workload contract | Rủi ro duplicate processing |
| Partition assignment? | Consumer group state | Rebalance/singleton effects |
| DLQ/retries? | Broker metrics | Có thể che poison message |
| Message freshness SLO? | Service/business contract | Không biết mức delay chấp nhận |
| Shared queue consumers? | Dependency ownership graph | Có thể ảnh hưởng nhiều team |
| Recovery? | Profile/adapter/runbook | Không chắc có thể tăng capacity lại đủ nhanh |

### 14.3. Ước tính đơn giản có giới hạn

Giả sử queue đến **160 messages/phút**, mỗi consumer hoàn thành trung bình **40 messages/phút**, và throughput tuyến tính (giả định mạnh). Với 8 consumers, capacity danh nghĩa 320 messages/phút; với 2 consumers chỉ 80 messages/phút. Nếu tốc độ đến không đổi, backlog **có thể tăng khoảng 80 messages/phút** sau scale-down, chưa tính retries hoặc skew.

**Đây không phải forecast đã kiểm chứng.** Throughput có thể bị giới hạn bởi partition, I/O, downstream, thời gian xử lý phân phối không đều và retries. Platform phải hiển thị assumptions, observation window và confidence.

~~~text
Action: scale-down notification-worker / production
Current consumers: 8
Requested consumers: 2
Observed backlog: 14,000 messages
Incoming rate: 160 msg/min over 15 minutes
Estimated new processing rate: 80 msg/min (assumption)
In-flight messages: present
Message freshness SLO: at risk
Graceful drain contract: not verified

Decision: BLOCKED_BY_POLICY
Reason: backlog and in-flight constraints fail safety gates
Next: inspect lag, verify drain, stage smaller reduction if eligible
~~~

Một acknowledgement checkbox không được biến hard DENY thành permission.

### 14.4. Đánh giá hậu quả trễ

Khi giảm consumer count, HTTP health vẫn có thể xanh trong khi messages mất nhiều phút mới được xử lý. Vì vậy cần kiểm tra **queue freshness, lag trend, DLQ và processing errors** trong observation window đủ dài; không chỉ xác nhận replicas=2. Phải đo cost saving cùng các ảnh hưởng SLO thật.

## 15. Kiểm thử preflight và impact confirmation

### 15.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Schema | Typed action/params hợp lệ | Arbitrary command, sai profile |
| Identity | Đúng owner/action/env | Cross-team hoặc fake role |
| Target resolution | UID/revision đúng | Namespace trùng, resource recreate |
| Dependency graph | Links có provenance | Shared dependency bị bỏ sót |
| Impact semantics | Direct/indirect/data scope rõ | “Không sửa” bị gán “không ảnh hưởng” |
| Evidence freshness | Telemetry có timestamp | Missing/stale/sampled data |
| Hard constraints | Quota, health, data policy pass | Fail được cảnh báo nhưng vẫn Apply |
| Preview binding | Actor/params/target khớp | Dùng preview khác action/environment |
| TOCTOU | Current revision | Ownership/health/revision đổi |
| Approval | Scope và approver đúng | Approval replay, expired, self-approval |
| Concurrency | Operation độc lập hợp lệ | Restart và rollback chạy trùng |
| Progressive gate | Canary pass rồi mới tăng scope | Error tăng/missing metrics |
| Recovery | Safe rollback khi khả thi | Point of no return, partial failure |
| Audit | Actor, scope, evidence, outcome đầy đủ | History thiếu hoặc lộ secret |
| UX | User phân biệt production/dev | Confirmation chung dễ bấm nhầm |
| Aftercare | Impact quan sát được ghi lại | Runtime thành công nhưng business còn lỗi |

### 15.2. Negative tests quan trọng

1. Người thuộc team khác cố tác động inventory-api production → **ACCESS_DENIED**, không gọi provider.
2. Preview staging đổi environment sang production lúc submit → **TARGET_MISMATCH**.
3. Preview scale-down 8→6 nhưng submit 8→1 → **REQUEST_FINGERPRINT_MISMATCH**.
4. Deployment UID/revision đổi sau preview → **STALE_PREVIEW**.
5. Preview 3/3 ready nhưng lúc apply 1/3 ready → health gate fail.
6. Policy version đổi thành cấm action → revalidation chặn.
7. Dependency graph stale hoặc mất telemetry critical → không hiện zero-impact.
8. Client mất mạng retry với cùng key/payload → không tạo hai destructive actions.
9. Dùng cùng idempotency key với payload khác → conflict.
10. Có DB restore đang chạy, client muốn restart app phụ thuộc → conflict policy.
11. Approval dùng cho user A bị user B tái sử dụng → deny.
12. Approval/maintenance window hết hạn khi operation bắt đầu → re-evaluate.
13. Queue còn message in-flight vượt limit nhưng yêu cầu scale-down → block.
14. Restore đè production khi chưa có data owner và backup evidence → block.
15. Canary bị lỗi sau bước đầu → không tăng blast radius, báo partial outcome.
16. Artifact cũ không tương thích migration mới → không quảng cáo auto rollback.
17. Metrics source không có sample cho canary → **INCONCLUSIVE**, không PASS giả.
18. Một hành động báo success từ adapter nhưng runtime không ready → workflow chưa SUCCEEDED.
19. Mandatory audit thất bại → fail closed hoặc đi emergency policy riêng.
20. Một consumer không đăng ký bị phát hiện sau action → ghi unexpected impact để cải tiến graph.

Chạy fault injection và destructive tests **trong sandbox có ủy quyền và dữ liệu giả**, không gây lỗi prod để minh họa.

### 15.3. Test kiến trúc, không chỉ schema API

Một test reference service phải gồm:

~~~text
1. Scaffold service với catalog owner/env/dependency/telemetry.
2. Preview một disruptive action, inspect impact sources and unknowns.
3. Thay UID/revision rồi bảo đảm apply cũ bị từ chối.
4. Gửi request duplicate và conflict khi thay payload.
5. Submit hợp lệ với approval đã ràng buộc.
6. Thực thi bước canary trong runtime kiểm thử.
7. Inject health failure, xác minh stop future steps.
8. Reconcile actual state trước khi retry timeout.
9. Verify recovery và lưu residual effects.
10. So predicted vs actual affected resources/metrics.
11. Đảm bảo audit không chứa secret và owner đúng.
12. Restore test environment theo lifecycle contract.
~~~

Một bài test chỉ trả HTTP 202 rồi cho nút màu xanh không chứng minh hành động đã được kiểm soát.

### 15.4. Fault injection lên control plane

Nên mô phỏng orchestrator crash sau provider apply, runtime timeout nhưng side effect đã xảy ra, approval delayed, resource resolver trả UID cũ, graph mất một nguồn, metrics pipeline chậm và compensation fail. Kết quả mong đợi: **durable state, không retry side effect mù, không đánh dấu impact verified khi chưa có bằng chứng và có escalation rõ**.

## 16. Đo chất lượng xác nhận bằng outcome và tác động thực

### 16.1. Đếm Confirm không phải KPI thành công

Một giao diện có 99% người dùng nhấn Confirm có thể chỉ chứng minh mọi người bỏ qua cảnh báo. Ngược lại, nhiều thao tác bị từ chối đúng policy là kết quả an toàn tốt. Cần đo **comprehension, forecast accuracy, safe completion và unexpected harms**.

| Metric | Ý nghĩa |
|---|---|
| Preview coverage | Tỷ lệ high-impact action có valid bound preview |
| User impact comprehension | User hiểu đúng target, dependency, data risk và recovery trong task study |
| Re-preview rate | Request phải refresh vì scope/health/revision đổi |
| Unexpected affected components | Consumers/tài nguyên chịu tác động ngoài dự báo |
| Post-change SLO incidents | Sự cố có evidence liên quan thay đổi |
| Progressive abort effectiveness | Có dừng trước khi mở rộng tác động không |
| Correct hard blocks | Unsafe request được chặn đúng chính sách |
| Recovery verification | Desired/runtime/data đã phục hồi theo DoD |
| Time to safe outcome | Từ intent tới verified completion, gồm approval wait |
| Manual intervention | Job cần operator làm thay |
| Data/policy incidents | Rủi ro không được đánh đổi lấy tốc độ |
| Developer confidence | Preview có giúp quyết định đúng? |

**Không tối ưu cho “ít warnings”**: hệ có thể che unknowns để đẹp hơn, khiến người dùng tự tin sai.

### 16.2. Mẫu số và cách phân loại

~~~text
preview_coverage_rate =
  eligible_high_impact_operations_with_valid_previews
  / eligible_high_impact_operations

verified_safe_completion_rate =
  eligible_operations_that_reach_outcome_without_policy_breach
  / eligible_operations_with_full_observation_window

unexpected_impact_rate =
  completed_operations_with_significant_unpredicted_impact
  / completed_operations_with_sufficient_observation

repreview_rate =
  requests_requiring_new_preview_due_to_state_or_scope_change
  / requests_submitted_with_previews
~~~

Không đếm nhiều lần preview hoặc retry thành nhiều user jobs. Phân loại theo action, risk, workload, production/staging, incident vs routine và criticality. Các case pending chưa đủ observation window cần được hiển thị riêng.

### 16.3. Ví dụ scorecard giả định

Trong 100 yêu cầu high-impact hợp lệ và đủ thời gian quan sát:

| Kết quả | Số trường hợp |
|---|---:|
| Hoàn thành an toàn, đạt DoD | 66 |
| Bị policy chặn đúng trước khi có tác động | 18 |
| Cần re-preview/approval do trạng thái đổi, chưa chạy | 8 |
| Đã chạy nhưng cần recovery vì chưa đạt outcome | 6 |
| Có tác động ngoài dự báo đáng kể | 2 |
| **Tổng** | **100** |

Không gọi 66% là tỷ lệ an toàn chung; 18 denial đúng và 8 re-preview có thể là **hành vi kiểm soát thành công**. Dashboard nên tách **safe completion**, **correctly blocked**, **deferred**, **partial/recovery** và **unexpected harm**, có định nghĩa cohort rõ.

### 16.4. Kiểm tra sự hiểu biết của người dùng

Trong task study, hỏi developer trước khi xác nhận:

- Service, environment và resource nào đang bị tác động?
- Tác động trực tiếp và gián tiếp khác nhau thế nào?
- Có dependency/user flow nào có khả năng bị ảnh hưởng?
- Điều gì là confirmed, estimated, unknown?
- Nếu gate fail, hệ thống sẽ dừng ở đâu và ai xử lý?
- Điều gì không hoàn tác được, kể cả sau rollback?
- Làm sao biết outcome đã đạt?

UX nên ưu tiên **câu trả lời có thể kiểm chứng**, không chỉ làm popup dài với nhiều cảnh báo chung.

## 17. Các anti-pattern khiến impact confirmation mất tác dụng

| Anti-pattern | Hậu quả | Biện pháp tốt hơn |
|---|---|---|
| Chỉ hiện popup “Bạn có chắc?” | Không biết thực sự ảnh hưởng ai/cái gì | Impact summary có facts, scope, recovery |
| Tin target/environment từ client | Có thể thao tác nhầm team/production | Catalog + authoritative resource resolver |
| Đếm một resource là toàn bộ phạm vi | Bỏ sót upstream/downstream và shared DB | Dependency graph có provenance, unknowns |
| Hiển thị “0 users affected” khi thiếu telemetry | Tạo độ tin tưởng giả | UNKNOWN, coverage và source timestamps |
| Coi mọi action có cùng mức risk | Quá nhiều approval nhỏ hoặc quá ít kiểm soát lớn | Risk theo action/resource/environment/data |
| Cho requester tự duyệt thao tác bị hạn chế | Separation of duties bị vô hiệu | Approval theo role và policy có thẩm quyền |
| Approval có thể dùng lại cho request khác | Đổi phạm vi sau khi được duyệt | Bind approval với actor, target, params, revision, TTL |
| Preview chỉ chạy lúc mở UI | Trạng thái đổi trước apply | Revalidate ngay trước execution |
| Không có optimistic concurrency | Ghi đè thay đổi của người khác | ETag/revision và STALE_PREVIEW |
| Không idempotency | Client retry gây restart/delete lặp | Scoped idempotency và payload fingerprint |
| Không có operation locking | Hai thay đổi xung đột cùng chạy | Compatibility matrix và lease/lock |
| Coi canary luôn đúng tỷ lệ cấu hình | Traffic skew, routing/sticky issues | Đo exposure thật và giới hạn giả định |
| Coi maxUnavailable là bảo đảm zero downtime | Instance khác có thể lỗi, thiếu capacity | Kiểm tra availability/rollout strategy/health |
| Coi PDB là kiểm soát mọi rollout | Không đúng với mọi loại disruption | Áp controls theo runtime và type of disruption |
| Mọi failure đều retry tự động | Có thể lặp side effects | Reconcile actual state rồi mới retry |
| Bỏ qua các tín hiệu downstream | Local rollout xanh nhưng DB bị quá tải | Dependency SLI/lag/connection gates |
| Thiếu telemetry được tính là PASS | Mở rộng tác động khi không có evidence | INCONCLUSIVE/PAUSE và review |
| Rollback được quảng bá đảo mọi việc | Data/message/request side effects còn | Tách desired/runtime/business recovery |
| Không đánh dấu point of no return | Xóa/ghi đè dữ liệu không thể khôi phục | Explicit irreversible-step review |
| Chặn tất cả thay đổi trong incident | Recovery action bị chậm bất hợp lý | Incident-specific risk policy có audit |
| Break-glass là nút ignore mọi check | Vô hiệu hóa security/data controls | Scoped emergency policy + TTL + hậu kiểm |
| Chỉ đo số thao tác được confirm | Không chứng minh hiểu impact | Usability study + observed impact metrics |
| Không ghi expected vs actual impact | Không cải thiện mô hình dự báo | Audit evidence + post-operation review |
| Không có owner khi partial failure | Người dùng mắc kẹt trong workflow | Escalation và support boundary rõ |
| Có một lệnh admin tùy ý thay typed actions | Khó dự báo giới hạn và side effects | Typed adapters/support matrix |

### 17.1. Guardrail không phải lời hứa tuyệt đối

Có ba nhầm lẫn phổ biến:

- **“Có backup”** không bảo đảm có thể restore đúng thời điểm và tính nhất quán.
- **“Có autoscaler”** không bảo đảm đủ capacity hoặc không ảnh hưởng downstream.
- **“Có rollback”** không bảo đảm request/data side effects trước đó được đảo.

Bản preview cần ghi rõ **điều được kiểm chứng, điều được ước lượng và điều nằm ngoài bảo đảm**. Một lời hứa chắc chắn nhưng sai gây rủi ro hơn một unknown được giải thích rõ.

### 17.2. Chỉ có xác nhận của user không chuyển trách nhiệm cho user

Người dùng có thể xác nhận một rủi ro được trình bày minh bạch, nhưng platform **vẫn chịu trách nhiệm thiết kế và thực thi policy/guardrails** trong phạm vi đã công bố. Không được dùng checkbox “Tôi chịu mọi trách nhiệm” để cho phép thao tác ngoài quyền, vượt data retention hoặc bỏ qua hard safety constraints.

## 18. Lộ trình triển khai impact confirmation vào IDP

### Giai đoạn 1 — Tìm các thao tác có blast radius lớn

1. Phân tích incident/postmortem, support tickets và hoạt động day-2 có tần suất cao.
2. Xác định danh sách action gây availability, capacity, routing, data, security hoặc lifecycle impact.
3. Phân loại theo golden path/runtime, môi trường, mức criticality, data sensitivity và số consumers.
4. Chọn một action có phạm vi hỗ trợ rõ, ví dụ rolling restart HTTP API staging.
5. Định nghĩa **Definition of Done** cho impact preview và execution outcome.
6. Ghi non-goals: chưa hỗ trợ restore-in-place hoặc destructive queue actions nếu không đủ kiểm soát.

**Đầu ra:** disruptive-action backlog, risk taxonomy, support scope và owner.

### Giai đoạn 2 — Chuẩn hóa dữ liệu và hợp đồng

1. Rà service catalog: owner, environment, resource references, data classifications.
2. Kết nối runtime/cloud inventory có UID/revision và trạng thái thực.
3. Chuẩn hóa dependency graph với provenance, timestamp, confidence và shared resources.
4. Kết nối telemetry về health, SLO, queue lag, database connections và capacity.
5. Thiết kế impact schema: facts/estimates/unknowns, evidenceRefs, rollback limitations.
6. Thiết kế action ID/version và support matrix theo workload.
7. Định nghĩa error taxonomy, TTL, preview binding, idempotency và ETag/revision.

**Đầu ra:** một impact preview được sinh bằng nguồn dữ liệu kiểm chứng được.

### Giai đoạn 3 — Policy và confirmation UX

1. Thực thi authorization trên target đã resolve; role/team từ identity có thẩm quyền.
2. Phân loại hard DENY, conditional gates, approval và warnings.
3. Thiết kế confirmation hiển thị target/env/resource cùng direct/indirect effects.
4. Hiển thị source, freshness, assumptions và missing evidence.
5. Áp duyệt theo scope, actor, risk, parameters, TTL và separation of duties.
6. Kiểm tra các chuyển đổi dev→production và thay parameters sau preview.
7. Nghiên cứu usability: user có giải thích đúng rủi ro không?

**Đầu ra:** preview/confirmation cho một action có cả UX và backend enforcement.

### Giai đoạn 4 — Durable workflow và execution guardrails

1. Dùng orchestrator lưu state, idempotency và operation locks.
2. Revalidate UID/revision/health/policy ngay trước apply.
3. Kết nối typed runtime adapter, staged changes và graceful drain theo capability.
4. Xây SLI/data/dependency gates cho mỗi bước.
5. Thử pause/abort/rollback đúng semantics, không hứa undo toàn bộ.
6. Lưu actual impact, verify outcome và escalation khi partial failure.
7. Thử crash/timeout, stale preview, missing telemetry và overlapping operations.

**Đầu ra:** một action được kiểm soát end-to-end trên môi trường thử.

### Giai đoạn 5 — Pilot production và cải tiến

1. Mở cho cohort nhỏ với service owner/on-call có runbook và đường recovery.
2. Theo dõi preview completeness, re-preview, denial, impact incidents và outcome.
3. So expected vs actual affected components/metrics; sửa graph hoặc model.
4. Mở thêm actions theo risk, từ restart/config tới routing/stateful.
5. Duy trì versioned API/support window và change logs của chính impact engine.
6. Phân định owner của dependency graph, telemetry gaps và policy updates.
7. Review định kỳ những lần override/break-glass và residual risks.

**Đầu ra:** impact confirmation trở thành một **năng lực sản phẩm nền tảng**, không phải một popup đặt trước command.

### 18.1. RACI trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| Platform product owner | User journey, mức minh bạch và ưu tiên hành động |
| Platform runtime team | Resolver, typed adapters, execution/rollback, control-plane |
| Service owner | App semantics, SLO, in-flight work, health verification |
| Dependency/capability owner | Shared DB/queue/network, impact và support |
| Security/IAM owner | Authz, policy, approval, data classification |
| SRE/on-call | Incident context, reliability gates, escalation, runbook |
| Data owner | Restore/delete/retention, data impact và consistency |
| Developer/actor | Mục đích, target, xác nhận impact đã trình bày và hậu kiểm theo trách nhiệm |

Một người có thể mang nhiều vai, nhưng **quyền và trách nhiệm** phải minh bạch, nhất là ai được duyệt bước không thể đảo và ai xử lý khi có tác động ngoài dự báo.

## 19. Checklist kiểm tra trước khi đánh dấu action là Supported

### 19.1. User goal và target

- [ ] Action có ID/version, ý định và tham số có kiểu.
- [ ] Service/environment/region/tenant được hiển thị rõ ở UI.
- [ ] Resource resolver xác minh UID/revision/owner từ nguồn có thẩm quyền.
- [ ] Support matrix chỉ rõ workload/runtime/environment được phép.
- [ ] Những action chưa biết cách giới hạn hoặc verify được đánh dấu Unsupported.
- [ ] Developer được chỉ đến action phục hồi/diagnostic phù hợp thay arbitrary command.

### 19.2. Impact model và bằng chứng

- [ ] Có liệt kê direct targets và planned state changes.
- [ ] Dependency graph gồm upstream/downstream/shared resources nếu có bằng chứng.
- [ ] Phân loại ảnh hưởng availability, capacity, data, traffic, security, cost, time.
- [ ] Facts/estimates/unknowns được tách rõ, không thay unknown bằng 0.
- [ ] Sources, timestamps, metrics windows và confidence được ghi lại.
- [ ] Catalog và runtime inventory được đối chiếu, không tin metadata stale.
- [ ] Có cảnh báo in-flight requests/messages và rủi ro side effects.
- [ ] Đã đánh giá những consumer không quan sát đủ hoặc không đăng ký.
- [ ] Có plan monitoring và recovery theo đặc thù workload.

### 19.3. Safety, policy và UX

- [ ] Actor/owner/action/resource authorization được kiểm tra ở backend.
- [ ] Hard stops không thể bị bypass qua UI, CLI hoặc API.
- [ ] Confirmation hiển thị resource, env, changed values, blast radius, recovery.
- [ ] Có preview ID/TTL và request fingerprint ràng buộc actor, target, params.
- [ ] Thay môi trường hoặc tham số làm preview/approval cũ không còn hiệu lực.
- [ ] Có optimistic concurrency và revalidation trước execution.
- [ ] Approval theo risk, scope, TTL, approver role; separation of duties khi cần.
- [ ] Maintenance/error budget/incident conditions được đánh giá theo chính sách.
- [ ] Có quota/capacity/health gate theo workload.
- [ ] Không hứa zero downtime hoặc fully reversible nếu chưa được bảo đảm.

### 19.4. Execution, verification và aftercare

- [ ] Có durable operation ID, idempotency, timeout, retry và conflict locks.
- [ ] Có staged execution/canary khi controller hỗ trợ.
- [ ] Có readiness/SLI/dependency/data gates với observation window.
- [ ] Missing telemetry được coi là unknown, không tự PASS.
- [ ] Hỗ trợ pause/abort đúng semantics; hiểu residual effects.
- [ ] Point of no return có approval/confirmation theo risk.
- [ ] Recovery plan có artifact/backup evidence và owner.
- [ ] Operation chỉ SUCCEEDED khi DoD có bằng chứng.
- [ ] Partial failure có state rõ, support runbook và escalation.
- [ ] Expected vs actual impact, incident linkage và audit được lưu.
- [ ] Có negative/fault tests cho TOCTOU, graph gaps, retries và data impact.
- [ ] KPI đo outcome, forecast accuracy, policy conformance và developer confidence.

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — Preview rolling restart an toàn

Inventory-api production có 4 replicas, 3 ready và một replica đang crash loop. Team muốn rolling restart ngay vì logs cho biết connection reset tăng.

Hãy:

1. Viết impact model gồm direct/indirect effects, upstream, downstream và data state.
2. Nêu những bằng chứng cần lấy từ runtime, catalog và telemetry.
3. Phân biệt confirmed facts, estimates và unknowns.
4. Thiết kế policy quyết định tiếp tục/chặn khi chỉ có 3/4 replicas ready.
5. Mô tả preview hiển thị rollout strategy, healthy capacity và limitation.
6. Giải thích vì sao maxUnavailable và PDB không bảo đảm zero downtime.
7. Thiết kế một staged execution, health gate và recovery plan.
8. Viết hai negative tests về state đổi trước apply và actor không đủ quyền.

**Tiêu chí đạt:** không hứa restart an toàn nếu không có evidence đủ; luôn revalidate ở execution.

### Bài tập B — Scale down worker có backlog

Notification-worker có 8 consumers, queue nhận trung bình 160 messages/phút, một consumer xử lý trung bình 40 messages/phút trong điều kiện giả định; backlog đang 14.000 messages. Team muốn giảm về 2 consumers.

Hãy:

- Tính throughput danh nghĩa trước/sau và backlog growth dưới giả định tuyến tính.
- Nêu vì sao con số ấy không phải forecast production chắc chắn.
- Đề xuất evidence về lease, ack, idempotency, partition, DLQ, freshness SLO.
- Tạo một preview có risk decision và các lựa chọn an toàn.
- Xác định từng bước scale và lag/error thresholds khi controller cho phép.
- Phân biệt DoD technical replicas với user-facing notification freshness.
- Đề xuất ba negative tests và một fault injection test.

*Gợi ý giả định:* capacity 8 consumers có thể là 320 messages/phút; 2 consumers là 80; nếu arrivals 160, backlog có thể tăng khoảng 80 messages/phút trước khi xét biến động và retries.

### Bài tập C — Xác nhận restore database

Một managed database được dùng bởi inventory-api và một nightly reporting job. Người vận hành muốn restore in-place về bản sao lúc 02:00; hệ đang có ghi dữ liệu từ 02:00 tới 02:30.

Hãy lập bảng cho:

1. Resource/owner/consumer impact và các shared dependencies.
2. RPO/RTO, backup integrity và data consistency.
3. Các giao dịch mới có nguy cơ mất và quy trình quiesce writes.
4. Approval/data owner, separation of duties và maintenance window.
5. Vì sao “có snapshot” không chứng minh có recovery plan hoàn chỉnh.
6. Phương án restore isolated trước thay vì ghi đè.
7. Point of no return và confirmation riêng.
8. Bằng chứng cần có sau restore/cutover để kết luận thành công.
9. Trạng thái phải trả nếu restore chạy một phần hoặc verification fail.

**Tiêu chí đạt:** không dùng checkbox tổng quát để hợp thức hóa ghi đè dữ liệu không thể đảo.

### Bài tập D — Thiết kế API và chống TOCTOU

Xây hợp đồng một API preview/submit cho action traffic.shift với tỷ lệ canary đã định:

- Preview ID, expiration, resource revision và request fingerprint.
- Impact evidence theo route/tenant/region và traffic confidence.
- Trường phân biệt expected và unknown affected services.
- Approval scope và condition khi actor, target hoặc parameters đổi.
- Submit với idempotency key và If-Match/expected revision.
- Revalidate trước mỗi batch traffic shift.
- State machine khi metric health fail hoặc telemetry biến mất.
- Output và audit cho observed exposure so với target percentage.
- Negative tests khi preview bị dùng để áp sang service khác.

Có thể minh họa bằng JSON/YAML, nhưng phải chú thích API là thiết kế của IDP, không phải API chuẩn vendor.

### Bài tập E — Phân tích outcome và các lần chặn đúng

Một kỳ có 100 yêu cầu high-impact hợp lệ: 66 hoàn thành an toàn, 18 được chặn đúng policy, 8 cần re-preview vì trạng thái đổi, 6 đã chạy nhưng cần recovery, 2 có tác động ngoài dự báo đáng kể.

Hãy:

1. Phân biệt completion, correctly blocked, deferred, recovery và unexpected impact.
2. Tính tỷ lệ từng nhóm trên 100 và giải thích vì sao 66% không phải tỷ lệ an toàn tổng quát.
3. Xác định hai nguồn dữ liệu có thể cải thiện blast-radius accuracy.
4. Chọn chỉ số đo “người dùng hiểu tác động” thay vì chỉ đếm Confirm.
5. Nêu cách xử lý 2 trường hợp ảnh hưởng ngoài dự báo trong review.
6. Đề xuất một thay đổi UX và một thay đổi execution guardrail có thể kiểm chứng.

### Câu hỏi tự kiểm tra

1. Blast radius gồm tác động trực tiếp và gián tiếp khác nhau như thế nào?
2. Một resource không bị sửa có thể vẫn chịu tác động gì?
3. Vì sao dependency graph có thể không đầy đủ?
4. Tại sao phải tách confirmed facts, estimates và unknowns?
5. Một preview muốn đáng tin cần nguồn và timestamp nào?
6. Vì sao TTL không thay revalidation ngay trước apply?
7. Xác nhận của user khác approval và authorization ra sao?
8. Khi nào cần separation of duties hoặc data owner approval?
9. Tại sao stage/canary không mặc định bảo đảm đúng tỷ lệ user?
10. HPA, quota và headroom ảnh hưởng gì tới dự báo tác động?
11. Khi nào health gate nên PAUSE thay vì PASS?
12. Rollback desired state khác data recovery như thế nào?
13. Point of no return là gì và vì sao cần gate riêng?
14. Khi queue worker scale down, vì sao HTTP health không đủ?
15. Làm sao ngăn retry tạo nhiều destructive operations?
16. Vì sao preview resource revision phải gắn action params?
17. Nếu service owner đổi sau preview, cần xử lý thế nào?
18. Vì sao deny đúng policy cũng có thể là outcome tốt?
19. KPI nào giúp phát hiện unexpected affected services?
20. Tại sao tăng số lượng popup xác nhận không chứng minh trải nghiệm an toàn hơn?

**Tiêu chí hoàn thành:** câu trả lời phải nối được **ý định → target được xác minh → impact facts/estimates/unknowns → policy và approval → revalidation → staged execution → observed outcome → recovery và audit**.

## Kết luận

**Xác nhận phạm vi ảnh hưởng trước thao tác gây gián đoạn** không chỉ là thêm một hộp thoại trước nút Apply. Đó là năng lực kết hợp **service catalog, resource inventory, dependency graph, telemetry, policy, self-service API và orchestration** để giúp developer hiểu quyết định và bảo vệ người dùng production.

Một hệ thống tốt luôn phân biệt tài nguyên bị sửa trực tiếp với các consumers, dữ liệu và luồng nghiệp vụ có thể chịu ảnh hưởng gián tiếp. Nó thể hiện rõ **facts, estimates và unknowns**; gắn preview với actor/target/revision/TTL; áp authorization và approval theo rủi ro; kiểm tra lại trước thực thi; giới hạn tác động theo từng bước; và chỉ kết luận thành công khi có bằng chứng ở runtime và kết quả liên quan. Những bước không thể đảo cần được nhận diện và xử lý riêng.

Khi IDP đo **độ chính xác của dự báo, các thao tác bị chặn đúng, sự cố ngoài dự kiến, thời gian tới kết quả an toàn và khả năng phục hồi**, thay vì đếm lượt xác nhận, nền tảng thực sự trở thành một sản phẩm hỗ trợ developer vận hành **tự phục vụ nhưng có trách nhiệm**.





