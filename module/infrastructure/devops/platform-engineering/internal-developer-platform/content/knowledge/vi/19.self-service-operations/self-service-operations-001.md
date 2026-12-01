# Thiết kế hành động vận hành sau triển khai (day-2) theo nhu cầu người dùng

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, chúng ta thiết kế **Internal Developer Platform (IDP)** như **một sản phẩm nội bộ**: developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua lộ trình chuẩn, được hỗ trợ bởi service catalog, template, self-service API, chính sách bảo vệ và công cụ vận hành. Một nền tảng chỉ giúp tạo repository và deploy lần đầu mới giải quyết phần **day-0/day-1**. Khi dịch vụ đã có traffic, dữ liệu, dependency và người trực, nhu cầu vận hành sau triển khai mới chứng minh IDP có thật sự giảm phụ thuộc thủ công hay không.

**Day-2 operations** là các hoạt động duy trì, điều chỉnh, kiểm chứng, khôi phục và kết thúc vòng đời một dịch vụ đang hoạt động: quan sát trạng thái, thay tài nguyên, điều chỉnh cấu hình, rollback release, xoay vòng bí mật, sao lưu/khôi phục, kiểm soát chi phí và ngừng sử dụng. Những việc này cần được thiết kế thành **hành động tự phục vụ có hợp đồng** thay vì tập nút chạy lệnh quản trị tùy ý.

Sau bài học, bạn có thể:

1. Khảo sát **job-to-be-done** day-2 của developer, service owner, on-call và các bên liên quan.
2. Thiết kế **action catalog** phân loại thao tác chỉ đọc, thay đổi trong phạm vi, tác động cao và thao tác phá hủy.
3. Xây **self-service operation contract** với điều kiện trước, input, quyền, impact, execution, kiểm chứng và recovery.
4. Thiết kế API bất đồng bộ, idempotency, kiểm soát cạnh tranh, preview/dry-run, audit, approvals và policy enforcement.
5. Phân biệt **scale, restart, rollout, rollback, config change, secret rotation, backup/restore và decommission**.
6. Giữ **catalog và telemetry** liên kết ý định của developer, tài nguyên, deployment và operation thực tế.
7. Đánh giá bằng **kết quả người dùng đạt được**, không chỉ số lần bấm nút hoặc số API request thành công.

**Tình huống xuyên suốt:** Đội **team-inventory** đã tạo **inventory-api** bằng HTTP API golden path trên dev, staging và production. Khi traffic tăng, một release gây lỗi, hoặc credentials cần xoay vòng, IDP phải giúp họ chọn đúng hành động, hiểu tác động, thực hiện trong quyền hạn, theo dõi tiến độ và xác minh dịch vụ khỏe mà không cần xin quyền admin hạ tầng.

## 1. Day-2 tự phục vụ là năng lực sản phẩm, không chỉ là giao diện chạy lệnh

### 1.1. Từ thao tác kỹ thuật tới kết quả người dùng

Câu hỏi chưa tốt: “Có nên thêm nút Restart pod không?”

Câu hỏi hữu ích: “Khi ứng dụng không còn phục vụ traffic tốt, on-call cần **xác định nguyên nhân và khôi phục an toàn** bằng cách nào; restart có thực sự cần thiết không?”

Trong câu thứ hai, restart chỉ là một phương tiện; **outcome** là phục hồi availability và kiểm chứng tình trạng. Một giao diện tốt có thể đưa người dùng tới deployment timeline, logs và trạng thái dependency trước khi chọn một hành động gây gián đoạn.

Ví dụ job day-2 thực tế:

- “Tăng năng lực khi CPU bão hòa nhưng vẫn trong quota.”
- “Thay một feature flag ở staging trước khi đưa lên production.”
- “Quay lại release trước khi lỗi tăng, nhưng không làm hỏng dữ liệu.”
- “Xác định release nào gây suy giảm SLO.”
- “Xoay vòng secret/certificate mà không phá kết nối.”
- “Khôi phục tập dữ liệu thử sau thao tác nhầm, có phạm vi rõ.”
- “Dừng môi trường dev không dùng mà không xóa tài nguyên của team khác.”

Các nhu cầu trên gắn **bối cảnh, hành động, rủi ro và kết quả cần kiểm chứng**. Nền tảng nên đặt tên theo việc người dùng muốn làm, không theo kubectl command hoặc cloud API ở phía sau.

### 1.2. Day-1 và day-2 khác nhau

| Khía cạnh | Day-0/day-1 | Day-2 |
|---|---|---|
| Công việc | Tạo và triển khai đầu tiên | Điều chỉnh, khôi phục, tối ưu và ngừng sử dụng |
| Dữ liệu | Thường chưa có state nghiệp vụ lớn | Có thể có dữ liệu thật và phụ thuộc quan trọng |
| Rủi ro | Template lỗi, provisioning fail | Mất traffic/dữ liệu, tăng chi phí, mở quyền |
| Thời điểm | Theo kế hoạch | Có thể khẩn cấp trong sự cố |
| Kiểm soát | Schema, default, policy | Thêm impact analysis, concurrency, approval, recovery |
| Thành công | First healthy deployment | Outcome riêng: scale có hiệu quả, rollback khỏe, restore đúng |
| Vai trò | Người tạo dịch vụ | Developer, owner, on-call, approver, data owner |

**Tự phục vụ không có nghĩa ai cũng được làm mọi việc.** Developer có thể được xem metrics production nhưng không tự restore database. On-call có thể rollback theo chính sách và audit; thao tác phá hủy cần thêm bước xác nhận/ủy quyền phù hợp.

### 1.3. Phạm vi action theo lớp

- **Application operations:** đổi config, promote/redeploy, rollback, restart, điều chỉnh concurrency và xem logs.
- **Managed capability operations:** resize database, tạo backup, đổi quota, rotate credential, điều chỉnh queue hoặc cache.
- **Platform operations:** bảo trì cluster/control plane, nâng controller, cập nhật hạ tầng dùng chung.

IDP nên cung cấp self-service với **những việc đã có hợp đồng, quyền, guardrail và khả năng xác minh**. Quản trị hạ tầng toàn cục có thể cần quy trình riêng và được hiển thị trong portal như thông tin hoặc yêu cầu hỗ trợ, không phải cấp mọi quyền cho developer.

## 2. Khảo sát nhu cầu và xây action catalog

Trước khi xây hàng loạt nút, đội nền tảng cần tìm những thao tác lặp lại, rủi ro thao tác sai và các ticket mà người dùng phải mở.

### 2.1. Job-to-be-done theo đối tượng

| Người dùng | Tình huống | Job day-2 | Kết quả quan sát được |
|---|---|---|---|
| Developer | API chậm sau release | Tìm nguyên nhân và khôi phục hoặc điều chỉnh | Error rate/latency trở lại mục tiêu |
| Service owner | Traffic dự kiến tăng | Tăng resource/replica có kiểm soát | Capacity hiệu lực, quota và chi phí rõ |
| On-call | Deployment lỗi ban đêm | Dừng rollout, rollback, hoặc chạy runbook | Dịch vụ phục hồi, audit và báo cáo |
| Data owner | Cần khôi phục dữ liệu | Chọn backup/PITR và phạm vi restore | Dữ liệu nhất quán, đúng quyền, có kiểm tra |
| Security owner | Credential sắp hết hạn | Rotate secret/certificate | App dùng bản mới; bản cũ được thu hồi an toàn |
| FinOps | Môi trường dev bỏ quên | Xem usage và dừng/hủy đúng tài nguyên | Giảm chi phí mà không mất dependency |
| Platform team | Nhiều ticket đổi setting | Cung cấp action API chuẩn có guardrails | Giảm công việc lặp và sự cố cấu hình |

Cần hỏi người dùng đã cố làm gì, cần ai cấp quyền, dựa vào tín hiệu nào để tin thao tác thành công và sợ điều gì. **Đừng chỉ lấy danh sách command của SRE rồi bọc portal form**.

### 2.2. Phân loại mức rủi ro

| Loại action | Ví dụ | Rủi ro | Mẫu bảo vệ |
|---|---|---|---|
| **Observe** | Xem logs, metrics, diff, quota, health | Có thể lộ thông tin nhạy cảm | Phân quyền đọc, lọc dữ liệu và audit phù hợp |
| **Low-risk change** | Đổi replicas dev trong quota, feature flag thử | Ảnh hưởng hiệu năng, chi phí | Preview, validation, scoped permission |
| **Medium/high-impact change** | Rollback production, restart, đổi resource | Gián đoạn hoặc side effects | Kiểm tra health, concurrency, rollback, approval tùy risk |
| **Sensitive capability** | Rotate secrets, thay network, resize database | Ảnh hưởng quyền, dữ liệu và kết nối | Phân vai, policy, runbook, test |
| **Destructive/stateful** | Restore/xóa môi trường, drop tài nguyên | Có thể mất dữ liệu hoặc dependency | Backup, confirm scope, approval, recovery, audit |

Mức rủi ro phụ thuộc **action + resource + environment + criticality + data classification**. Restart một process stateless ở dev khác restart một nhóm consumer có state trong production.

### 2.3. Bản ghi action chuẩn

Một action trong catalog nên có:

- **actionId/version:** định danh ổn định và hợp đồng phiên bản.
- **User goal:** giải quyết việc gì; trường hợp không nên dùng.
- **Target:** service, environment, deployment, database, queue hoặc capability.
- **Eligibility:** loại workload/runtime/path nào hỗ trợ; điều kiện cần.
- **Parameters/defaults:** schema, giá trị hợp lệ, preview effective values.
- **Authorization:** quyền/owner, môi trường, risk, approvals.
- **Safety:** phân tích tác động, concurrency, dry-run, recovery.
- **Execution:** adapter/orchestrator, timeout/retry/cancel semantics.
- **Verification:** dấu hiệu outcome đạt và failure paths.
- **Documentation:** hướng dẫn, troubleshooting, runbook và support owner.

Ví dụ portal hiển thị **“Điều chỉnh năng lực dịch vụ”**, không phải **“kubectl scale”**. Backend có thể thay runtime mà hợp đồng người dùng vẫn giữ ổn định.

~~~yaml
# Hợp đồng minh họa của IDP, không phải schema Kubernetes chuẩn.
apiVersion: platform.example/v1
kind: OperationDefinition
metadata:
  id: service.adjust-capacity
  version: "1.0"
spec:
  displayName: "Điều chỉnh năng lực dịch vụ"
  targetKinds: ["http-service", "queue-worker"]
  supportedEnvironments: ["dev", "staging", "production"]
  inputSchemaRef: "/schemas/operations/adjust-capacity-v1"
  eligibility:
    requiresOwner: true
    requiresHealthyControlPlane: true
  safety:
    previewRequired: true
    optimisticConcurrency: true
    noBypassMandatoryPolicy: true
    rollbackMode: "reapply-previous-capacity"
  execution:
    asynchronous: true
    idempotencyRequired: true
    auditRequired: true
  successEvidence:
    - "effective-configuration-matches-request"
    - "runtime-reconciled"
    - "health-verified"
~~~

Hợp đồng phải giải thích rõ semantics; ví dụ quay lại capacity cũ chỉ trả lại **giá trị cấu hình**, không hoàn tác được mọi tác động trong thời gian thay đổi.

## 3. Service catalog là điểm bắt đầu đúng cho thao tác

Developer thường biết **tên dịch vụ và môi trường**, không biết namespace, cloud resource ID hay dependency cụ thể. Catalog có thể ánh xạ ý định thành tài nguyên qua các reference được quản lý.

| Metadata | Tác dụng cho day-2 |
|---|---|
| Service ID / owner | Xác định quyền, người trực, contact |
| Golden path/workload type | Chọn action đúng cho API, worker, job, database |
| Environments/lifecycle | Tránh nhầm dev và production |
| Resource references | Resolve đúng deployment, secret, queue, database |
| Declared/effective config | Hiển thị trước/sau và phát hiện drift |
| Release/deployment history | Truy nguồn artifact và lựa chọn rollback |
| Dependencies/data classification | Đánh giá blast radius và risk |
| Dashboard, alerts, logs, runbook | Điều tra và xác minh hiệu quả |
| Support boundary | Ai xử lý phần ứng dụng và capability |
| Path/API versions | Action có còn được hỗ trợ không |

**Catalog có thể stale.** Trước khi thực thi, phải xác minh resource thực từ adapter có thẩm quyền và kiểm tra binding tới service, owner, environment. Không cho phép một input tên hiển thị tự chọn thao tác nhầm resource production trong cluster đa tenant.

~~~mermaid
flowchart TD
    Dev["Developer chọn service + intent"] --> Catalog["Catalog owner/env/resource refs"]
    Catalog --> Resolve["Resolve target từ nguồn có thẩm quyền"]
    Resolve --> Policy["Kiểm tra quyền, policy, version và trạng thái"]
    Policy --> Preview["Preview diff, tác động, điều kiện"]
    Preview --> Approval["Xác nhận / phê duyệt theo mức risk"]
    Approval --> Exec["Durable execution workflow"]
    Exec --> Verify["Kiểm tra outcome trong runtime"]
    Verify --> Audit["History, audit, telemetry, support"]
~~~

Ví dụ team-inventory được xem logs production nhưng chỉ có quyền đổi resource ở dev; on-call có quyền rollback production qua workflow ghi audit. **Có quyền đọc catalog không có nghĩa có quyền thao tác mọi resource được liệt kê**.

## 4. Hợp đồng vận hành: từ intent tới outcome có bằng chứng

Một thao tác tự phục vụ cần ít nhất bảy phần:

1. **Intent/target:** thay đổi gì trên service, môi trường và tài nguyên nào.
2. **Eligibility:** path/runtime có hỗ trợ, resource tồn tại, owner/quota/policy hợp lệ.
3. **Preview:** desired/effective diff, tác động, chi phí ước lượng nếu có, rollback/recovery.
4. **Authorization/approval:** quyền, người xác nhận, phê duyệt theo rủi ro.
5. **Execution:** operation ID, trạng thái, idempotency, timeout, retry, cancel.
6. **Verification:** desired state reconciled, health/smoke/SLI và điều kiện riêng theo loại action.
7. **Aftercare:** history, logs, sự kiện deploy, cách quay lại và owner hỗ trợ nếu fail.

**Phản hồi HTTP 200/202 sau khi gửi lệnh không chứng minh outcome thành công.** Hệ thống phải kiểm chứng trạng thái thực tế ở provider/runtime theo hợp đồng.

### 4.1. Preview cho production

~~~text
Service: inventory-api / production
Action: adjust-capacity
Before: minReplicas=3, maxReplicas=6
Requested: minReplicas=4, maxReplicas=8

Checks:
  owner/permission: PASS
  quota: PASS
  supported profile: PASS
  conflicting operation: NONE
  target resource revision: rv-981

Potential effects:
  - More replicas may increase cost.
  - Cluster capacity may prevent immediate reconciliation.
  - Database bottleneck would not be solved by scaling pods.

Recovery:
  - Previous min/max may be reapplied if still permitted.
  - External side effects are not automatically reversible.
~~~

Số liệu chỉ minh họa. **Preview không phải bảo đảm chi phí/tính sẵn sàng**. Giữa preview và submit, trạng thái quota hay target có thể đổi; nền tảng phải đánh giá lại chính sách và trạng thái trước execution.

### 4.2. API preview và apply

~~~http
POST /platform/v1/services/inventory-api/operations/preview
Content-Type: application/json

{
  "actionId": "service.adjust-capacity",
  "environment": "production",
  "parameters": {"minReplicas": 4, "maxReplicas": 8}
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "prev-604",
  "targetResourceVersion": "rv-981",
  "expiresAt": "2027-01-15T10:15:00Z",
  "validation": "PASS",
  "requiredApproval": false,
  "effectiveDiff": {
    "minReplicas": {"from": 3, "to": 4},
    "maxReplicas": {"from": 6, "to": 8}
  }
}
~~~

API này **do IDP giả định**, không phải endpoint chuẩn của Kubernetes hoặc Backstage. Preview cần gắn với actor, target, action/version, input và thời hạn; không được dùng một ID đoán được như quyền thay đổi resource bất kỳ.

~~~http
POST /platform/v1/services/inventory-api/operations
Idempotency-Key: inventory-prod-capacity-req-846
If-Match: "rv-981"
Content-Type: application/json

{
  "previewId": "prev-604",
  "actionId": "service.adjust-capacity",
  "environment": "production",
  "parameters": {"minReplicas": 4, "maxReplicas": 8},
  "reason": "Prepare for seasonal traffic"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-846
Content-Type: application/json

{
  "operationId": "op-846",
  "state": "ACCEPTED",
  "statusUrl": "/platform/v1/operations/op-846"
}
~~~

**202 Accepted nghĩa là yêu cầu đã được nhận, chưa phải hoàn tất.** Nếu client timeout, dùng cùng idempotency key để truy vấn/gửi lại theo contract, tránh tạo nhiều operation ngoài ý định.

### 4.3. Trạng thái bất đồng bộ

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Input/policy không hợp lệ
    VALIDATING --> AWAITING_APPROVAL: Cần approval
    VALIDATING --> QUEUED: Đủ điều kiện
    AWAITING_APPROVAL --> QUEUED: Approved
    AWAITING_APPROVAL --> REJECTED: Rejected/expired
    QUEUED --> RUNNING: Worker nhận lease
    RUNNING --> VERIFYING: Adapter đã áp
    RUNNING --> REMEDIATION_REQUIRED: Partial failure
    VERIFYING --> SUCCEEDED: Outcome đã kiểm chứng
    VERIFYING --> REMEDIATION_REQUIRED: Không đạt DoD
    REMEDIATION_REQUIRED --> ROLLING_BACK: Có rollback an toàn
    REMEDIATION_REQUIRED --> MANUAL_INTERVENTION: Cần xử lý có trách nhiệm
    ROLLING_BACK --> ROLLED_BACK: Đã xác minh
    ROLLING_BACK --> MANUAL_INTERVENTION: Không thể phục hồi đủ
    SUCCEEDED --> [*]
    REJECTED --> [*]
    ROLLED_BACK --> [*]
    MANUAL_INTERVENTION --> [*]
~~~

Hủy thao tác chỉ nên được hỗ trợ tại các điểm **có thể dừng an toàn**. Một operation đã khôi phục nửa dữ liệu hoặc thu hồi credential cũ không thể được “cancel” bằng cách đổi trạng thái UI.

### 4.4. Bằng chứng bền vững sau thao tác

Cần ghi snapshot operation gồm:

- Action ID/version và input đã chuẩn hóa (không chứa plaintext secret).
- Actor/owner, environment, resource ID, target revision.
- Preview và approval/policy decisions.
- Idempotency key trong scope phù hợp, correlation ID.
- Desired state trước/sau, kết quả từng bước, telemetry, lỗi và owner.
- Timestamps/transition, retry count và recovery status.

Có thể truy vấn lịch sử từ portal/API/CLI để hỗ trợ incident review, audit và xác định một operation có thật sự đạt outcome.

## 5. Kiến trúc điều phối và độ tin cậy thực thi

~~~mermaid
flowchart TD
    Portal["Portal / CLI / Automation"] --> API["Day-2 Operations API"]
    API --> Catalog["Catalog + Resource Resolver"]
    API --> Auth["Identity + Policy + Quota"]
    API --> Preview["Impact, preview, concurrency checks"]
    Preview --> Approval["Approval + Change Policy"]
    Approval --> Engine["Durable Workflow Engine"]
    Engine --> Adapter["Typed Action Adapters"]
    Adapter --> Runtime["Container/serverless runtime"]
    Adapter --> Managed["Managed DB / Queue / Storage"]
    Adapter --> Delivery["Delivery / Feature flags"]
    Engine --> Verify["Runtime/data verification"]
    Verify --> History["Operation history + audit"]
    Verify --> Obs["Telemetry + deployment events"]
    History --> API
    Obs --> Catalog
~~~

**Operations API** xử lý schema, quyền, request scope, idempotency và phản hồi nhất quán. **Resource resolver** ánh xạ service/environment thành tài nguyên có thẩm quyền. **Workflow engine** giữ tiến trình bền vững qua restart, retry/cancel và recovery. **Adapter** tương tác provider với input có kiểu và quyền giới hạn. **Verification** xác nhận outcome cuối, không chỉ việc gửi lệnh.

### 5.1. Ngăn “confused deputy” và quyền quá rộng

Backend điều phối có thể có credential mạnh để gọi provider. Nếu API nhận resource ID và command tùy ý rồi dùng credential admin chung, người dùng có thể khiến backend làm việc ngoài quyền.

Để bảo vệ:

- Xác thực actor và kiểm tra quyền trên **target đã resolve**, không chỉ trên tên service.
- Cho phép action/parameter cụ thể qua schema allowlist; không mở remote shell hoặc script tùy ý qua API phổ thông.
- Hạn chế quyền adapter theo capability/environment/resource scope khi khả thi.
- Liên kết approval với intent và target cụ thể; đánh giá lại trước khi thực thi.
- Ghi audit gắn actor gốc và owner; không giấu sau danh tính robot.
- Dùng credential có scope/thời hạn nhỏ cho workflow nhạy cảm.

### 5.2. Partial failure và workflow bù trừ

Rotate credential là ví dụ có nhiều hệ thống:

~~~text
rotate_credential:
  1. Create new credential with limited scope.
  2. Publish new version to approved secret store.
  3. Roll workloads to consume new reference.
  4. Verify application connectivity and authorization.
  5. Revoke old credential after approved overlap.
  6. Audit completion and notify owner.

on_failure:
  - Do not revoke old credential prematurely.
  - Keep operation as REMEDIATION_REQUIRED if partially applied.
  - Show safe next action, evidence and responsible owner.
  - Never print credentials in logs or history.
~~~

Không được giả định có giao dịch nguyên tử xuyên secret store, runtime và downstream provider. **Compensation** không đồng nghĩa rollback mọi side effect; cần xác định hành động nào có thể phục hồi và khi nào phải can thiệp có trách nhiệm.

### 5.3. Kiểm soát cạnh tranh và trạng thái thực tế

Hai người có thể đồng thời yêu cầu tăng replicas và rollback. Cần chính sách **tương thích hành động**:

- Optimistic concurrency qua resource revision/ETag và kiểm tra ngay trước apply.
- Lease/lock theo service-environment hoặc resource cho những thao tác không tương thích.
- Idempotency key có scope và payload consistency; cùng key với payload khác phải báo conflict.
- Thời hạn operation, điều kiện retry/backoff; không retry mù tác vụ không idempotent.
- Phát hiện drift giữa desired state và actual state sau execution.
- Lịch sử action được lưu bền vững để recovery khi worker crash.

Nếu phiên bản resource đã đổi giữa preview và apply, trả lỗi **STALE_PREVIEW/CONFLICT** và yêu cầu xem lại tác động, không âm thầm áp kế hoạch cũ lên phiên bản mới.

## 6. Scale, restart, rollout và rollback: những kết quả khác nhau

### 6.1. Scale có nhiều ngữ nghĩa

**Horizontal scaling** thay số replica hoặc consumer concurrency; **vertical scaling** thay CPU/memory/profile và có thể cần recreate runtime. **Autoscaling policy change** thay min/max hoặc target, không đồng nghĩa scale tức thời. Trên workload stateful, scale còn có thể ảnh hưởng partition và quá trình di chuyển state.

| Hành động | Điều kiện trước | DoD sau thực hiện | Hệ quả cần cảnh báo |
|---|---|---|---|
| Tăng min/max replicas API | Quota, cluster capacity, policy và HPA contract | Effective config đúng, workload healthy | Chi phí tăng, bottleneck DB có thể không đổi |
| Tăng worker concurrency | Handler idempotent, queue capacity, downstream limit | Queue lag/throughput tốt hơn mà không tăng lỗi | Duplicate/retry storm, downstream overload |
| Tăng resource batch | Quota và scheduler hỗ trợ | Job tiếp theo dùng profile mới, output đúng | Scheduling và chi phí |
| Scale stateful stream | Checkpoint/rebalance strategy đã kiểm thử | Lag, state/recovery và health đạt | Resharding, thời gian khôi phục, data semantics |

**Không dùng một script scale chung cho mọi workload.** User goal giống “tăng throughput” nhưng contract HTTP API, worker, batch và stream khác nhau.

### 6.2. Restart chỉ là một công cụ, không phải phương pháp sửa lỗi tổng quát

Trước restart, giao diện nên hiển thị:

- Tình trạng release/deployment, logs, events và lỗi mới xảy ra.
- Phạm vi: instance, deployment hay cả nhóm worker.
- Số replica lành mạnh còn lại và chiến lược giảm gián đoạn.
- Khả năng drain/graceful shutdown, tác vụ đang chạy và state còn lưu.
- Điều kiện policy về quyền, tần suất và mức ảnh hưởng.
- Health criteria sau restart, thời gian chờ và runbook nếu không hồi phục.

Restart không tự sửa được lỗi code, secret sai hoặc dependency không hoạt động. Nếu tất cả pod rơi vào liveness restart loop, tiếp tục restart hàng loạt có thể làm vấn đề nặng hơn.

### 6.3. Rollout, rollback, restore, restart và abort

| Hành động | Ý nghĩa | Kiểm tra bắt buộc |
|---|---|---|
| **Rollout** | Đưa artifact/config đã xác định tới môi trường | Gates, quyền, compatibility, readiness/SLI |
| **Rollback release** | Quay lại artifact/config trước đó | Artifact có sẵn; data/schema tương thích |
| **Restore data** | Khôi phục state/dữ liệu theo backup/PITR | RPO/RTO, nhất quán, quyền và impact |
| **Restart** | Khởi động lại cùng phiên bản theo runtime semantics | Availability, drain, readiness |
| **Abort rollout** | Dừng tăng tỷ lệ release đang phát hành | Controller hỗ trợ, traffic/state và rollback plan |

**Rollback binary không tự rollback migration database.** Version ứng dụng cũ có thể không đọc được schema mới. Nếu phát hiện migration không tương thích, cần runbook xử lý dữ liệu theo quyền và kế hoạch recovery chứ không quảng cáo rollback “một nút”.

### 6.4. Hành trình rollback production có kiểm chứng

Giả sử inventory-api production tăng lỗi sau release mới.

1. Developer/on-call mở trang dịch vụ, xem deployment timeline, dashboard và diff release.
2. Chọn **Khôi phục release trước**. Portal hiển thị artifact/digest cũ, môi trường, điều kiện tương thích và impact.
3. Preflight kiểm tra quyền on-call, policy, artifact availability, rollout controller và rủi ro database compatibility.
4. Yêu cầu được xác nhận/duyệt theo chính sách, operation ID được sinh.
5. Controller chuyển lại artifact hợp lệ theo chiến lược đã công bố; lịch sử ghi actor và lý do.
6. Bộ verify kiểm tra rollout complete, readiness, smoke test, error rate và tín hiệu dependency trong cửa sổ đánh giá.
7. Catalog và telemetry ghi rõ release hiện tại, liên kết sự cố và owner.
8. Nếu không đạt, operation là **REMEDIATION_REQUIRED/MANUAL_INTERVENTION** với bằng chứng và đường xử lý; không gắn nhãn xanh vì image đã đổi.

**Outcome:** ứng dụng phục hồi tới trạng thái chấp nhận được, người trực biết bản nào đang chạy và có dấu vết điều tra. Nếu nguyên nhân nằm ở database hoặc dependency, rollback có thể không giúp; cần chuyển quy trình incident thay vì rollback lặp.

## 7. Thay đổi cấu hình, feature flag và bí mật

### 7.1. Config change là thay đổi có phiên bản

Một thao tác đổi cấu hình day-2 nên trả lời:

- Trường thay đổi là **non-secret** hay **secret reference**?
- Giá trị cho phép, kiểu dữ liệu và environment scope?
- Có cần restart/rollout không, hay ứng dụng hỗ trợ hot reload?
- Cấu hình có thể ảnh hưởng tính tương thích hoặc dữ liệu không?
- Ai được quyền thay đổi production?
- Có thể xem diff, audit và rollback không?
- Có test/smoke cần thực hiện sau đổi giá trị không?

Ví dụ một yêu cầu minh họa:

~~~yaml
# Intent API của IDP, không phải resource native.
action: application.update-configuration
target:
  service: inventory-api
  environment: staging
parameters:
  changes:
    - key: INVENTORY_SYNC_BATCH_SIZE
      value: 200
  rolloutPolicy: controlled
  requireSmokeTest: true
reason: "Reduce backlog during partner integration test"
~~~

Một biến môi trường đổi từ 100 lên 200 có thể tăng memory/transaction time. Preview phải cho biết giá trị có hiệu lực hiện tại, giới hạn schema và phạm vi rollout; developer không nên gửi key tùy ý để thay security configuration do platform quản lý.

### 7.2. Feature flag có semantics riêng

Bật flag không nhất thiết tương đương deploy. Một số flag cho phép thay hành vi tức thì, có targeting, kill switch và audit; một số yêu cầu refresh/cache propagation. Nên có action riêng với:

- Flag owner, môi trường, đối tượng được áp dụng và thời hạn.
- Version/expected current state để tránh cập nhật đè.
- Tỷ lệ/nhóm người dùng chịu ảnh hưởng khi có tính năng targeting.
- Các guardrails quan trọng và cách tắt khẩn cấp.
- Trạng thái hiệu lực, không chỉ sự kiện “đã lưu config”.

Không dùng feature flag làm đường vòng để bật một tính năng trái policy hoặc bỏ qua approval cho thay đổi dữ liệu nhạy cảm.

### 7.3. Secret rotation cần workflow nhiều bước

Đội bảo mật có thể yêu cầu xoay vòng secret/certificate theo thời gian, sự cố hoặc thay đổi phân quyền. Hành động **Rotate credential** cần xác định:

1. Secret đang được quản lý bởi capability nào; ai sở hữu consumer/downstream.
2. Credential mới có thể tồn tại đồng thời với bản cũ hay không.
3. Workload sẽ nhận secret mới bằng reload, rollout hay thay connection pool.
4. Cách chứng minh ứng dụng dùng credential mới thành công.
5. Thời điểm và điều kiện thu hồi credential cũ; cách cảnh báo nếu consumer còn dùng bản cũ.
6. Quy trình xử lý khi provider không cho song song hoặc rollback không an toàn.

Không đưa plaintext secret vào lịch sử thao tác, logs hoặc trang xem trước. Chỉ trình bày **reference, version metadata, status và kết quả kiểm tra**, với quyền xem phù hợp.

### 7.4. Thay đổi quyền không chỉ là một ô checkbox

Yêu cầu cấp thêm quyền cho workload hoặc developer là hành động rủi ro cao. Cần:

- Mục đích và nguồn tài nguyên cần truy cập.
- Principal, action/permission, scope, environment và thời hạn.
- Kiểm tra separation of duties, least privilege và policy.
- Owner hoặc người phê duyệt theo quy tắc tổ chức.
- Audit gắn lý do, người duyệt, ngày thu hồi và kết quả xác minh.
- Kiểm tra lại quyền sau khi hết nhu cầu.

Ví dụ cấp quyền đọc một queue riêng khác với gán toàn quyền quản trị cloud account. API phải cho phép **yêu cầu một capability cụ thể**, không chỉ nhận một chuỗi policy JSON tùy ý rồi dùng robot admin để áp.

## 8. Database và tài nguyên có trạng thái: phải có hợp đồng recovery riêng

### 8.1. Khác biệt giữa backup và restore

**Backup success** chỉ chứng minh một snapshot hoặc bản sao được tạo và lưu theo hợp đồng. **Restore success** cần xác minh dữ liệu có thể được khôi phục, nhất quán, truy cập được bằng quyền thích hợp và đáp ứng kỳ vọng nghiệp vụ.

| Hành động | Thông tin người dùng cần chọn | Kiểm chứng |
|---|---|---|
| Tạo backup theo yêu cầu | Resource ID, phạm vi, retention/profile, mục đích | Backup hoàn tất, có ID và trạng thái lưu |
| Kiểm tra backup | Backup ID, chính sách kiểm tra | Artifact tồn tại, metadata và khả năng phục hồi nếu có test |
| Restore vào môi trường mới | Backup/PITR, target được phép, dữ liệu nhạy cảm | Resource mới ready, dữ liệu và quyền được xác minh |
| Restore đè môi trường cũ | Dữ liệu nào bị ghi đè, downtime, phê duyệt | Plan khôi phục, dữ liệu nhất quán, impact rõ |
| Resize/upgrade database | Storage, compute, engine version, cửa sổ bảo trì | Availability, query/connection/backup theo DoD |
| Decommission database | Ownership, dependency, retention, legal hold | Không còn client cần dữ liệu; quyền và tài nguyên được thu hồi đúng |

Restore production là thao tác **nguy hiểm**; nhiều trường hợp nên ưu tiên restore vào môi trường cô lập để kiểm tra, rồi chọn kế hoạch cutover có kiểm soát thay vì ghi đè trực tiếp.

### 8.2. Những câu hỏi bắt buộc trước restore

- Mục tiêu là khôi phục **toàn database**, một schema hay một tập dữ liệu?
- Recovery Point Objective (RPO), Recovery Time Objective (RTO) dự kiến là gì?
- Backup/PITR có phù hợp timezone, thời điểm, encryption và retention không?
- Có transaction đang chạy hoặc consumer tiếp tục ghi không?
- Client nào bị ảnh hưởng; phải đóng traffic hoặc đưa hệ thống vào chế độ bảo trì không?
- Dữ liệu restored có thể làm mất những thay đổi hợp lệ xảy ra sau điểm khôi phục không?
- Có thể validate bằng sample queries, checksums, reconciliation hoặc nghiệp vụ?
- Cần ai phê duyệt và ai chịu trách nhiệm dữ liệu?

**Không có thao tác “Undo Restore” mặc định.** Recovery plan phải xác định restore target, trạng thái ghi, snapshot trước thao tác và ai được phép quyết định.

### 8.3. Mẫu preview restore

~~~text
Action: database.restore-point-in-time
Target: inventory-db (production)
Restore point: 2027-01-15T08:30:00Z
Destination: new isolated recovery instance
Data classification: internal
Identity/access: restricted recovery team

Warnings:
  - Changes after selected restore point are not present in restored copy.
  - Recovery copy must not be publicly exposed.
  - Data verification and explicit cutover are separate operations.

Required:
  approval from data owner
  capacity/quota check
  backup availability and integrity evidence
  runbook + verification plan
  retention/deletion policy for recovery environment
~~~

Các tên và mốc chỉ minh họa. Preview không được tự xác nhận restore khả thi nếu backup chưa được kiểm tra; nên nêu **mức tin cậy của bằng chứng và bước cần xác minh**.

## 9. Quan sát, chẩn đoán và ứng cứu cũng phải tự phục vụ

Một developer không cần thay đổi tài nguyên để hoàn thành job day-2. Nhiều khi tự phục vụ giá trị nhất là **tìm được nguyên nhân lỗi**.

### 9.1. Điều hướng từ triệu chứng tới bằng chứng

Trang service nên trả lời:

- **Đang chạy bản nào?** Artifact digest, commit, deployment ID và thời điểm.
- **Dịch vụ khỏe không?** Health, SLI/SLO, alert đang mở, dependency.
- **Có gì mới thay đổi?** Deployment, config, flag, secret/certificate, quota.
- **Lỗi ở đâu?** Logs, traces, metrics, events có service/env/version nhất quán.
- **Ai chịu trách nhiệm?** Owner, on-call, escalation, support boundary.
- **Tôi được làm gì tiếp?** Link các action hợp lệ theo quyền và trạng thái.

~~~mermaid
flowchart TD
    Alert["Alert: inventory-api error rate tăng"] --> Service["Mở service trong catalog"]
    Service --> Timeline["Xem release/config change timeline"]
    Timeline --> Evidence["Logs, traces, metrics, dependency status"]
    Evidence --> Decide{"Nguyên nhân có liên hệ thay đổi gần nhất?"}
    Decide -- "Có bằng chứng" --> Recovery["Preview rollback/mitigation phù hợp"]
    Decide -- "Chưa rõ" --> Investigate["Runbook + điều tra dependency/code"]
    Recovery --> Execute["Thực thi và theo dõi operation"]
    Execute --> Verify["SLI, health, smoke, business signal"]
    Investigate --> Verify
    Verify --> Post["Ghi incident notes và cải tiến path"]
~~~

### 9.2. Tránh tương tác mù với hệ thống quan sát

Một link tới dashboard không chứng minh người dùng có thể điều tra. Khi tạo day-2 action, cần làm rõ:

- Logs/traces có metadata đúng service/env/version.
- Người dùng có quyền xem tín hiệu cần thiết mà không có quyền xem dữ liệu nhạy cảm vượt phạm vi.
- Có cách lọc theo operation ID, deployment ID và thời điểm thay đổi.
- Telemetry có độ trễ/sampling/retention được công bố.
- Alert có owner và runbook, không gửi vào kênh không ai chịu trách nhiệm.

Ví dụ nếu tracing dùng sampling, không thấy trace của một request không tự chứng minh lỗi instrumentation; nên đối chiếu metrics/logs và cách thử có kiểm soát.

### 9.3. Incident mode khác routine mode

Trong sự cố, thời gian phản hồi quan trọng nhưng **không có nghĩa bỏ policy**. Có thể thiết kế incident mode:

- Hiển thị runbook, history và các action recovery phù hợp theo sự cố.
- Ưu tiên thao tác đã được phê duyệt trước trong phạm vi on-call.
- Yêu cầu lý do/incident ID và audit có độ chính xác cao.
- Có cơ chế break-glass **chỉ theo chính sách**, scope hẹp, thời hạn ngắn và hậu kiểm.
- Không ép người đang khôi phục production phải tìm lệnh admin rải rác.
- Sau sự cố, link operation và quyết định vào postmortem theo quy định.

Đội nền tảng cần phân biệt **hạ tầng bị lỗi** với **ứng dụng nghiệp vụ lỗi** để không đẩy trách nhiệm sai khi một action không giúp khôi phục.

## 10. Quyền hạn, phê duyệt, break-glass và kiểm soát tác động

### 10.1. Authorization là thuộc tính của hành động cụ thể

Một policy day-2 nên xét:

~~~text
permit_operation = evaluate(
  actor_identity,
  team_membership,
  service_owner,
  action_id_and_version,
  resource_id_and_environment,
  resource_state,
  data_classification,
  request_parameters,
  approved_change_or_incident_context
)
~~~

Đây là pseudocode, không phải công thức quyền của vendor. Những đầu vào phải được xác minh ở hệ có thẩm quyền, không tin owner hay role do client tự khai báo.

**RBAC** giúp gán loại quyền theo vai trò; **ABAC** giúp xét thuộc tính như team, môi trường, phân loại dữ liệu và trạng thái. Có thể kết hợp tùy kiến trúc. Kiểm tra quyền phải xảy ra trước khi cấp action token/operation và được xác nhận ở những bước quan trọng để tránh hành động bị áp sau khi quyền đã thay đổi.

### 10.2. Approval theo risk, không phải mọi click

| Tình huống | Mẫu quyết định gợi ý |
|---|---|
| Xem logs dev theo quyền | Không cần approval riêng |
| Tăng replicas staging trong quota | Preview + tự xác nhận, nếu policy cho phép |
| Rollback production trong sự cố | On-call role, incident/audit; approval theo mức rủi ro |
| Mở public exposure cho dữ liệu nhạy cảm | Review theo security/data policy; có thể bị cấm |
| Rotate production credential | Phạm vi và phương pháp được chuẩn hóa, người có trách nhiệm xác nhận |
| Restore đè production database | Đánh giá tác động, data owner, separation of duties |
| Xóa tài nguyên chứa dữ liệu | Dependency/retention check và phê duyệt theo quy định |

Lập approval queue cho mọi thao tác nhỏ có thể biến self-service thành ticket trá hình. Ngược lại, bỏ hết approval với thao tác nguy hiểm là rủi ro lớn. Cần **risk-based, policy-backed approval** và giải thích lý do rõ.

### 10.3. Break-glass phải có giới hạn

Trong trường hợp khẩn cấp, quyền tạm có thể được cấp theo policy tổ chức, nhưng không nên tạo “super-admin mode” vô thời hạn.

Cơ chế phù hợp thường gồm: xác thực mạnh, điều kiện incident, phạm vi action/resource, TTL ngắn, logging/audit, cảnh báo cho owner có thẩm quyền và review sau dùng. Nếu điều kiện bắt buộc không cho phép bypass, break-glass **không tự hợp thức hóa vi phạm**.

### 10.4. Confirm destructive action đúng cách

Với delete/decommission, UI cần hiển thị **resource name + environment + data impact**, không chỉ popup “Bạn chắc chắn?”. Có thể yêu cầu xác nhận đối tượng cụ thể, cho xem dependency và backup/retention. Xác nhận mạnh **không thay authorization, policy hoặc retention control** ở backend.

## 11. Trải nghiệm người dùng và tài liệu vận hành có thể kiểm chứng

Một UX tốt không bắt developer hiểu cấu trúc provider nhưng phải minh bạch về hiệu quả và rủi ro. Tối thiểu action page cần:

- Tên và mục đích của hành động; khi nào dùng, khi nào không dùng.
- Target đã resolve rõ service, environment, resource và owner.
- Effective configuration hiện tại; giá trị mới và diff.
- Quyền, policy, approval và lý do nếu bị chặn.
- Ước lượng tác động với nhãn mức chắc chắn phù hợp.
- Operation status có từng bước và link logs/telemetry.
- Điều kiện DoD và khả năng rollback/recovery.
- Lịch sử, thông báo cho owner và kênh hỗ trợ.

### 11.1. Mẫu How-to cho một action

~~~text
Tình huống:
  Tôi muốn điều chỉnh concurrency của notification-worker ở staging.

Điều kiện:
  Tôi thuộc team owner và có quyền thao tác staging.
  Worker hỗ trợ concurrency profile được công bố.
  Có quyền xem queue lag và downstream error metrics.

Thao tác:
  1. Mở service trong catalog, chọn environment staging.
  2. Vào Operations -> Adjust worker concurrency.
  3. Xem hiện trạng, chọn profile mới, xem impact và quota.
  4. Xác nhận yêu cầu, lưu operation ID.
  5. Theo dõi trạng thái tới khi runtime reconciled.

Pass:
  Effective concurrency khớp yêu cầu, worker healthy,
  queue processing tiếp tục, retry/DLQ không vượt ngưỡng.

Nếu fail:
  Xem error code và operation steps;
  theo runbook khôi phục hoặc mở support với operation ID.
~~~

Tài liệu thật phải có **link portal và cách gọi CLI/API phù hợp với môi trường thực**, version, quyền và kết quả ví dụ. Không hứa một lệnh luôn chạy được nếu runtime khác nhau.

### 11.2. Thông báo lỗi có thể hành động

“Operation failed” là không đủ. Ví dụ:

~~~json
{
  "operationId": "op-846",
  "state": "REJECTED",
  "error": {
    "code": "RESOURCE_QUOTA_EXCEEDED",
    "resource": "inventory-api/production",
    "requested": {"maxReplicas": 8},
    "allowed": {"maxReplicas": 6},
    "resolution": "Choose a lower limit or request quota review",
    "documentationRef": "/docs/day2/capacity-and-quota"
  }
}
~~~

Thông báo nên có mã nhất quán giữa portal/CLI/API, không lộ stacktrace/secret nội bộ, chỉ đường sửa và kênh hỗ trợ khi cần. **Không cho nút “Force” để bỏ qua quota/policy mà không có cơ chế phê duyệt hợp lệ.**

## 12. Vòng đời action catalog, phiên bản và tương thích

Một action sử dụng những năng lực thay đổi liên tục: runtime adapter, API schema, rollout controller, secret store, database provider và policy. **Action phải có support lifecycle**, giống một golden path.

### 12.1. Version các hợp đồng liên quan

- **Action API contract:** input/output, error codes, status và cancellation semantics.
- **Target capability/runtime:** resource types và thuộc tính nào được thay đổi.
- **Policy baseline:** yêu cầu quyền, quota, dữ liệu và môi trường.
- **Workflow implementation:** từng bước, retry/compensation và verification.
- **Documentation/runbook:** lệnh, UI, điều kiện và kết quả đã thử.
- **Golden path version:** workload nào có thể dùng action và với profile nào.

Khi thay đổi từ action v1 sang v2, cần trả lời các client cũ có tương thích không. Ví dụ đổi ý nghĩa timeout hoặc rollback không chỉ là sửa nhãn UI; có thể là breaking change cần version contract, changelog và migration.

### 12.2. Đừng coi mọi action phổ biến là supported

Một hành động được gọi **Supported** khi có:

1. Phạm vi target/runtime/environment rõ.
2. Input schema, chính sách quyền và guardrails đủ.
3. Kiểm thử dương tính/âm tính, partial failure và rollback/verification.
4. Người sở hữu code/adapter, on-call, tài liệu và support boundary.
5. Khả năng audit, version/deprecation và cách theo dõi outcome.

Một nút prototype mới chạy được trên staging có thể là **Preview**, không nên giới thiệu là thao tác production mặc định.

## 13. Case study: vận hành inventory-api từ triệu chứng tới kết quả

### 13.1. Tình huống

Inventory-api là HTTP API nội bộ đã được tạo từ golden path, có database managed, artifact registry, CI/CD, service catalog và dashboard. Một tuần có ba yêu cầu:

- Thứ Hai: traffic dự kiến tăng, cần điều chỉnh capacity.
- Thứ Tư: release mới khiến tỷ lệ HTTP 5xx tăng.
- Thứ Sáu: credential của downstream sắp hết hạn.

Những yêu cầu này cùng xuất hiện trong trang service nhưng **không được sử dụng cùng workflow**.

### 13.2. Ngày 1 — Điều chỉnh capacity

**Input:** team-inventory đề nghị nâng min replicas staging từ 2 lên 3 trong quota. API trả preview có current/effective config và cảnh báo chi phí.

**Flow:** kiểm quyền → quota → revision check → apply autoscaling policy → wait for reconciliation → verify ready replicas và tín hiệu CPU/latency.

**DoD:** effective min=3, workload healthy, error rate không tăng vượt ngưỡng theo runbook. Nếu runtime thiếu capacity, operation trả partial/failed với nguyên nhân và hướng giải quyết; không báo thành công vì spec đã thay.

### 13.3. Ngày 2 — Khôi phục release

**Input:** on-call gắn incident ID và đề nghị rollback về artifact đã chạy khỏe trước đó.

**Flow:** chọn release → kiểm compatibility và quyền → impact preview → execute controlled rollout → verify smoke/SLI → ghi deployment timeline và audit.

**DoD:** trạng thái ứng dụng thực đạt mục tiêu được định nghĩa và release hiện tại được truy vết. Nếu lỗi 5xx vẫn cao do database dependency, không đánh dấu “incident resolved” tự động.

### 13.4. Ngày 3 — Xoay vòng credential

**Input:** credential reference hiện tại, downstream target, yêu cầu rotation trong khoảng thời gian được phép.

**Flow:** policy/owner → tạo credential mới → cập nhật secret reference → rollout/reload → kiểm tra kết nối → thu hồi bản cũ theo safe overlap → verify và audit.

**DoD:** ứng dụng kết nối bằng credential mới; credential cũ được thu hồi theo policy; không có bí mật lộ trong log/history. Nếu cơ chế không hỗ trợ dual credentials, quy trình phải có maintenance/recovery plan được duyệt.

### 13.5. Một trang history chung

~~~text
inventory-api / production / Operations

op-846  adjust-capacity   SUCCEEDED   owner=team-inventory
op-907  rollback-release  SUCCEEDED   incident=INC-321
op-935  rotate-credential REMEDIATION_REQUIRED

For each operation:
  intent, actor, approval, target revision, timestamps,
  effective state, verification result, audit and runbook links
~~~

**Giá trị:** người dùng nhìn thấy lịch sử thay đổi như một chuỗi có lý do và kết quả, không chỉ các command không liên quan. Đây cũng là dữ liệu để điều tra tương quan giữa thay đổi cấu hình, release và sự cố.

## 14. Kiểm thử day-2 actions: không dừng ở API response

Một action cần được kiểm chứng **từ yêu cầu đến trạng thái thực** trên môi trường đại diện và có trách nhiệm, theo cấp rủi ro.

### 14.1. Bộ kiểm thử nhiều lớp

| Lớp | Ví dụ test | Mục đích |
|---|---|---|
| **Schema/contract** | Thiếu target, sai input type, version lỗi | Báo lỗi sớm và nhất quán |
| **Authorization** | User khác team, sai environment, role hết hạn | Không tác động ngoài quyền |
| **Policy/approval** | Vượt quota, thiếu approval, expired approval | Chặn đúng nơi thực thi |
| **Preview/concurrency** | Target revision thay đổi giữa preview/apply | Không áp stale plan |
| **Idempotency** | Gửi lại cùng key/payload, key khác payload | Không tạo action trùng |
| **Adapter integration** | Apply/reconcile đúng resource | Không thao tác nhầm provider/target |
| **Runtime verification** | Readiness/metrics/restore validation | Kết quả người dùng có thật |
| **Partial failure** | Provider timeout, worker crash, side-effect giữa chừng | Recovery/compensation an toàn |
| **Cancellation** | Cancel trước/sau điểm không thể dừng | Trạng thái và semantics chính xác |
| **Audit/privacy** | Secret bị che, actor/resource log đúng | Truy vết mà không rò dữ liệu |
| **Support/UX** | Error message và runbook mở được | Người dùng biết hành động tiếp |

### 14.2. Bài thử âm tính quan trọng

Ví dụ các tình huống phải không gây tác động ngoài phạm vi:

- Developer thuộc team khác yêu cầu restart inventory-api production → **FORBIDDEN**, không gửi lệnh tới runtime.
- Target đã bị recreate, preview chứa revision cũ → **CONFLICT** và cần preview mới.
- User tăng replicas vượt quota → **REJECTED** với giá trị giới hạn và hướng xử lý.
- Client gửi cùng idempotency key với payload khác → **IDEMPOTENCY_CONFLICT**.
- Operation rotate secret lỗi sau khi secret mới tạo nhưng trước khi workload reload → không tự thu hồi bản cũ nếu chưa an toàn.
- Restore backup vào môi trường dữ liệu nhạy cảm nhưng thiếu quyền → bị chặn trước khi cấp hoặc ghi đè.
- Hai operation cùng thay một cấu hình production → được tuần tự hóa hoặc báo xung đột theo policy.
- Adapter trả “accepted” nhưng runtime không ready → operation không chuyển SUCCEEDED.

Thử nghiệm phá hủy phải chạy **sandbox/cô lập**, với dữ liệu giả hoặc bản sao được cho phép; không tự gây lỗi production để chứng minh guardrail.

### 14.3. Định nghĩa chứng nhận một action trước GA

Action chỉ nên được mở cho production khi **end-to-end reference test** chứng minh được:

1. Portal/CLI/API đưa cùng intent đến workflow.
2. Resource resolver chọn đúng target và permission evaluation đúng.
3. Preview, approval, policy và idempotency hoạt động theo hợp đồng.
4. Adapter áp đúng phạm vi, có timeout/error/cancellation semantics rõ.
5. Verification xác nhận outcome, không chỉ accepted command.
6. Partial failure có trạng thái phục hồi hoặc escalation có owner.
7. Logs/audit/history không lộ secret và có link support.
8. Tài liệu thực hành còn khớp action version/runtime được hỗ trợ.

**STEP kiểm chứng nội dung tài liệu này chỉ là thiết kế học thuật**, không đồng nghĩa những API giả định đã được triển khai và kiểm thử trên hạ tầng thực.

## 15. Đo chất lượng day-2 self-service bằng kết quả

“Có 20 nút operations” hoặc “10.000 API calls” không phải bằng chứng developer tự vận hành được. Chọn **outcome theo job**.

### 15.1. Chỉ số đề xuất

| Metric | Cách định nghĩa | Ý nghĩa |
|---|---|---|
| **Task completion rate** | Số operation hợp lệ đạt DoD / số đủ thời gian quan sát | Người dùng hoàn thành việc |
| **Self-service resolution rate** | Số job đạt DoD không cần operator làm thay / tổng job hợp lệ đủ điều kiện | Giảm phụ thuộc thủ công |
| **Time to outcome** | Từ accepted request đến verification success, báo median/p90 | Đo ma sát thực tế |
| **Time waiting for approval** | Khoảng chờ approval hợp lệ theo cohort | Tìm bottleneck quy trình |
| **Rollback/recovery success** | Tỷ lệ khôi phục đạt health/data validation | Kiểm chứng tin cậy khi sự cố |
| **Retry/partial failure rate** | Tỷ lệ operation phải retry hoặc xử lý thủ công | Chất lượng orchestration/adapter |
| **Unauthorized/unsafe requests blocked** | Policy denial theo nguyên nhân | Theo dõi guardrails và vấn đề UX |
| **Duplicate action incidents** | Sự cố từ retry/concurrency không kiểm soát | Đánh giá idempotency |
| **Operational usability** | Tỷ lệ tìm được logs/runbook/release và sửa lỗi trong task study | Người dùng có thể tự chẩn đoán |
| **Cost and resource outcomes** | Capacity/usage trước sau, tài nguyên bỏ quên được thu hồi | Tác động kinh tế có kiểm soát |
| **Developer confidence** | Khảo sát theo nhiệm vụ đã làm | Có tin tưởng vào action và trạng thái không |

Đừng gộp trực tiếp một operation view-logs với một database restore vào cùng trung bình thời gian; **rủi ro, DoD và expected duration khác nhau**. Phân nhóm theo action, workload, environment, version và criticality.

### 15.2. Công thức và mẫu số

~~~text
day2_completion_rate =
  verified_successful_operations
  / eligible_operations_with_full_observation_window

self_service_resolution_rate =
  eligible_jobs_completed_without_manual_platform_operator_action
  / eligible_jobs_with_full_observation_window

manual_intervention_rate =
  eligible_jobs_requiring_operator_perform_action_on_behalf
  / eligible_jobs_with_full_observation_window
~~~

**Đừng loại các operation fail khó ra khỏi mẫu số để KPI đẹp hơn.** Có thể trình bày phân nhóm lỗi do input, policy, app, provider và unknown. Operation pending chưa đủ cửa sổ quan sát cần hiển thị riêng; nhiều lần retry cùng một intent không nên được đếm thành nhiều công việc thành công.

### 15.3. Ví dụ diễn giải số liệu giả định

Trong 100 yêu cầu day-2 hợp lệ, đủ thời gian quan sát:

| Kết quả | Số lượng |
|---|---:|
| Hoàn tất DoD bằng self-service | 70 |
| Hoàn tất nhưng cần operator thao tác thay | 12 |
| Không đạt DoD | 18 |
| **Tổng** | **100** |

**Task completion = 82%**; **self-service resolution = 70%**; **manual-assisted success = 12%**. Nếu chỉ báo “92% API được nhận” hoặc “96% workflow chạy xong script”, có thể che khuất 18 job chưa đạt. Với 18 trường hợp chưa đạt, phải tìm giai đoạn, lỗi và trách nhiệm trước khi ưu tiên sửa.

### 15.4. Kết hợp nghiên cứu định tính

Một số developer có thể hoàn thành rollback nhưng không hiểu bản nào đang chạy, không tin tín hiệu health hoặc sợ nút hoạt động không kiểm soát. Nên thực hiện task-based usability và phỏng vấn:

- Khi service lỗi, bạn bắt đầu từ đâu?
- Điều gì khiến bạn tin preview và kết quả operation?
- Trường nào trên màn hình thiếu hoặc gây hiểu nhầm?
- Bạn có cần liên hệ ai dù action được quảng cáo là self-service?
- Hành động nào bạn sẽ không dám thực hiện trong production, và vì sao?
- Nếu cần rollback sau một tuần, bạn có tìm lại được lịch sử và runbook không?

Dữ liệu về tương tác không nên dùng để xếp hạng năng lực cá nhân; ưu tiên phân tích theo hành trình/cohort và bảo vệ quyền riêng tư.

## 16. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Portal chỉ bọc một lệnh admin | Khó audit, rủi ro thao tác nhầm | Dùng action intent, schema, resolver và policy |
| Đánh dấu SUCCEEDED khi API provider trả 200 | Resource có thể chưa reconcile | Verification dựa trạng thái thật |
| Cho restart mọi runtime như nhau | Có thể mất message/state hoặc gây downtime | Actions theo workload contract và graceful handling |
| Coi rollback release là restore dữ liệu | Migration không thể đảo tự động | Tách code/config rollback và data recovery |
| Không có impact preview | Người dùng không biết hệ quả production | Hiển thị diff, blast radius, quota và giới hạn |
| Không revalidate trước apply | Stale preview tác động sai resource | ETag/revision và policy ở execution |
| Không idempotency | Retry gây nhiều tác động giống nhau | Idempotency scoped và request fingerprint |
| Mở thao tác nhạy cảm không phân quyền | User thao tác ngoài owner/môi trường | RBAC/ABAC, approval, audit |
| Một robot admin thao tác mọi thứ | Blast radius lớn, confused deputy | Quyền backend nhỏ theo capability/scope |
| Automation giả định mọi bước nguyên tử | Partial failure để lại hệ thống lệch | Workflow bền vững, compensation, recovery |
| Không có operation history | Không truy được ai đổi gì, khi nào | Durable event/audit/correlation |
| Không liên kết catalog và telemetry | Người dùng không biết trạng thái và nơi debug | Resource ID, deployment ID và links nhất quán |
| Mọi tác vụ đều cần ticket | Self-service chỉ là form gửi yêu cầu | Dùng risk-based approval, tự phục vụ low risk |
| Có “Force” để vượt policy | Hủy ý nghĩa guardrails | Đường ngoại lệ chính thức, không bypass |
| Dùng cùng DoD cho API, worker và database | Đo sai kết quả và recovery | DoD theo action/workload |
| Chỉ đếm số nút và request | Không biết người dùng hoàn thành gì | Đo task outcome, time, safety, manual intervention |

## 17. Lộ trình triển khai day-2 self-service

Không cần tự động hóa mọi thao tác ngay. Có thể đi từ vài job lặp lại tới action catalog ổn định.

### Giai đoạn 1 — Nghiên cứu và ưu tiên

1. Phân tích support tickets, runbook và incident timeline để tìm hành động lặp lại.
2. Phỏng vấn developer, owner, SRE, security, data owner về kết quả họ cần.
3. Phân loại theo tần suất, rủi ro, khả năng tự động hóa và giá trị người dùng.
4. Chọn một hoặc hai hành động có rủi ro kiểm soát được, ví dụ xem trạng thái deployment và chỉnh replicas dev.
5. Định nghĩa DoD, owner, scope hỗ trợ và nguồn bằng chứng.

**Deliverable:** action backlog theo user jobs và các guardrail bắt buộc.

### Giai đoạn 2 — Xây hợp đồng và adapter

1. Định nghĩa action ID/version, target types, schema và error codes.
2. Kết nối service catalog với resource resolver có thẩm quyền.
3. Bổ sung authorization và policy check ở API/lớp thực thi.
4. Xây preview/diff, idempotency, concurrency và durable history.
5. Tích hợp adapter có quyền tối thiểu, kết quả có thể verify.
6. Viết hướng dẫn và runbook dựa trên hành trình thực tế.

**Deliverable:** một action có thể thực thi và audit trên môi trường thử.

### Giai đoạn 3 — Pilot và kiểm thử thất bại

1. Thử trên sandbox/dev với dữ liệu và quyền hạn phù hợp.
2. Chạy positive/negative, timeout, worker crash, stale preview, duplicate retry.
3. Kiểm tra outcome và sự dễ hiểu của lỗi với developer thật.
4. Bổ sung owner/support và giới hạn trước khi mở production.
5. Đánh giá rủi ro từng environment thay vì bật một cờ toàn tổ chức.

**Deliverable:** báo cáo readiness và quyết định Supported/Preview.

### Giai đoạn 4 — Mở rộng có chủ đích

1. Thêm action cho rollout/rollback, feature flag, rotation và managed capabilities theo nhu cầu.
2. Chuẩn hóa operation history, policy và telemetry chung.
3. Đo completion/self-service và giảm hỗ trợ thủ công thực tế.
4. Quản lý action version, deprecation, support window và migration.
5. Thu phản hồi và sửa các điểm nghẽn có bằng chứng.

**Deliverable:** day-2 action catalog có thể dùng lâu dài, không phải bộ script tự phát.

## 18. Checklist đánh giá một hành động day-2

### Giá trị và trải nghiệm

- [ ] Hành động được đặt tên theo user goal và có DoD quan sát được.
- [ ] Tài liệu chỉ rõ khi nào dùng và khi nào không dùng.
- [ ] Target có service ID, environment và resource được resolve đúng.
- [ ] Người dùng thấy current config, effective diff và phạm vi tác động.
- [ ] API/portal/CLI có trạng thái và mã lỗi nhất quán.
- [ ] Có operation ID, link tới history, logs/telemetry và runbook.
- [ ] Tác vụ hoàn tất dựa trên outcome, không chỉ provider accepted.

### An toàn và vận hành

- [ ] Có quyền theo actor, owner, environment, resource và action.
- [ ] Policy/approval được kiểm tra ở lớp có thẩm quyền.
- [ ] Có idempotency, optimistic concurrency và giới hạn thao tác trùng.
- [ ] Có timeout, retry an toàn, partial-failure recovery và cancellation semantics.
- [ ] Các hành động không đảo được có warning và quy trình recovery cụ thể.
- [ ] Không ghi plaintext secret hoặc dữ liệu nhạy cảm vào audit/history.
- [ ] Có test cả đường thành công và các lỗi quyền/quota/stale state.
- [ ] Adapter có quyền giới hạn, support owner, version và runbook.
- [ ] Có cơ chế rollback hoặc phương án xử lý nếu không thể rollback.
- [ ] Với stateful resource, có kiểm chứng backup/restore và dữ liệu.
- [ ] Các environment production có kiểm soát blast radius và phê duyệt theo risk.

### Duy trì sản phẩm

- [ ] Action contract được version và công bố support scope.
- [ ] Có chỉ số completion, self-service, độ trễ, sự cố và phản hồi.
- [ ] Có owner phân tích operation fail và hành động cải tiến.
- [ ] Các thay đổi compatibility được test và ghi changelog.
- [ ] Quy trình xử lý preview, deprecation và ngoại lệ rõ ràng.

## 19. Bài tập thực hành

### Bài tập A — Thiết kế action scale an toàn

Một API production chạy với min replicas=3, max=6. Đội muốn đổi max lên 12 để chuẩn bị traffic. Hãy:

1. Viết intent/target, input schema, preconditions, policy/quota và lý do cần action.
2. Thiết kế preview hiển thị diff, rủi ro chi phí/capacity và khả năng giảm tác dụng khi DB là bottleneck.
3. Định nghĩa idempotency key và cách xử lý target revision đã thay đổi.
4. Mô tả async state, cách verify DoD và cách khôi phục nếu runtime không đạt replicas.
5. Nêu các event/metadata cần ghi vào catalog, audit và telemetry.

**Tiêu chí đạt:** một developer có thể chọn đúng đối tượng, dự đoán impact, kiểm chứng kết quả và biết hành động tiếp khi fail.

### Bài tập B — Phân biệt ba thao tác khôi phục

Trong một sự cố inventory-api, một bản release có bug đã chạy vài phút và đồng thời áp database migration. Ba người đề nghị: **restart toàn deployment**, **rollback code**, **restore database**.

Hãy lập bảng cho ba lựa chọn: điều kiện sử dụng, rủi ro, quyền, dữ liệu cần xác minh, điểm không thể đảo, DoD, và người chịu trách nhiệm. Đề xuất trình tự chẩn đoán trước khi chọn một thao tác.

**Tiêu chí đạt:** không coi restart là giải pháp phổ quát, không giả định rollback code tự sửa dữ liệu và không restore production khi thiếu kế hoạch recovery.

### Bài tập C — Rotate credential đa bước

Một credential được dùng bởi API và worker, provider chỉ cho hai khóa cùng lúc. Hãy:

- Mô tả dependency và người sở hữu.
- Thiết kế workflow tạo khóa mới, triển khai cho cả API/worker và xác minh.
- Nêu cách tránh mất kết nối khi một service chưa reload kịp.
- Định nghĩa các trạng thái PARTIALLY_APPLIED và MANUAL_INTERVENTION.
- Thiết kế logic rollback/compensation nếu một bước thất bại.
- Xác định audit fields được giữ, những thông tin tuyệt đối không được ghi.
- Chọn test dương tính/âm tính với dữ liệu giả.

### Bài tập D — Đánh giá outcome thay vì số request

Trong 200 job day-2 hợp lệ và đủ thời gian quan sát:

- 142 hoàn tất DoD không cần operator.
- 26 hoàn tất nhưng cần operator thao tác thay.
- 32 không hoàn tất DoD.

Hãy tính task completion rate, self-service resolution rate và manual-assisted rate. Sau đó nêu lý do vì sao 195 response HTTP 2xx **không đủ để kết luận** có 195 job thành công. Phân đoạn theo action/risk và đề xuất hai thay đổi sản phẩm có cách kiểm chứng.

*Gợi ý:* completion là 168/200 = 84%; self-service là 142/200 = 71%; assisted completion là 26/200 = 13%.

### Câu hỏi tự kiểm tra

1. Tại sao day-2 action phải bắt đầu từ user job thay vì từ câu lệnh admin?
2. Khác nhau giữa accepted request và verified outcome?
3. Một preview an toàn cần gắn với actor/target/revision như thế nào?
4. Vì sao phải có idempotency khi client retry sau timeout?
5. Khi nào cần serial hóa hai operation trên cùng resource?
6. Rollback release khác restore dữ liệu ở điểm nào?
7. Vì sao rotate secret cần kiểm tra từng consumer trước khi revoke credential cũ?
8. Quyền trong catalog có thay thế authorization ở Operations API không?
9. Làm sao kiểm chứng worker concurrency change khác HTTP API scaling?
10. Khi nào một action cần approval và khi nào approval khiến self-service thành ticket trá hình?
11. Nếu workflow lỗi giữa chừng, cách biểu diễn nào tốt hơn trả SUCCEEDED hoặc FAILED chung chung?
12. Tại sao số API call và số nút operations không chứng minh giá trị người dùng?

**Tiêu chí hoàn thành:** câu trả lời phải kết nối **người dùng và nhu cầu → action contract → quyền/guardrail → execution → verification → recovery → đo kết quả**.

## Kết luận

Thiết kế **hành động vận hành day-2** là tiếp tục lời hứa của **Internal Developer Platform như một sản phẩm nội bộ**, sau khi dịch vụ được tạo và deploy. Self-service có giá trị khi developer có thể **nhìn thấy trạng thái, chọn thao tác đúng, hiểu rủi ro, thực hiện trong quyền hạn, theo dõi tiến độ và xác minh kết quả**, đồng thời biết ai chịu trách nhiệm nếu cần khôi phục.

Service catalog liên kết đúng chủ sở hữu và tài nguyên; self-service API cung cấp action contract có version; policy/approval bảo vệ phạm vi; workflow bền vững xử lý retry, concurrency và partial failure; adapters thực hiện trên runtime/capability; telemetry và audit cung cấp bằng chứng. Scale, rollback, rotation, restore và decommission cần **DoD và recovery semantics riêng**. Đo bằng việc người dùng thực sự giải quyết được công việc, chứ không chỉ đếm các lệnh được chạy, sẽ giúp IDP phục vụ ngày càng tốt vòng đời ứng dụng sau triển khai.


