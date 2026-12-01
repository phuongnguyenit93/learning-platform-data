# Cập nhật, thay thế và thu hồi tài nguyên theo vòng đời

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Định hướng:** Thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template và self-service API. Platform team sở hữu chính sách bảo vệ, khả năng vận hành và chất lượng trải nghiệm nhà phát triển.

## 1. Vì sao vòng đời tài nguyên quan trọng hơn thao tác Create?

Một nhóm phát triển sử dụng golden path để tạo dịch vụ **invoice-api** với compute, mạng riêng, object storage và database. Ban đầu việc cấp phát hoàn tất, resource được đăng ký trong catalog. Trong các tháng tiếp theo, họ cần tăng compute profile, đổi storage class, chuyển database sang một instance khác và cuối cùng dừng môi trường thử nghiệm.

Nếu IDP chỉ tự phục vụ **Create**, developer sẽ phải mở ticket hoặc dùng cloud console cho các yêu cầu còn lại. Những hành động ngoài quy trình dễ gây sai lệch giữa IaC, backend và service catalog; đặc biệt nguy hiểm khi đổi quyền truy cập, thay tài nguyên có dữ liệu hoặc xóa nhầm hệ thống dùng chung.

**Quản lý vòng đời** là khả năng của nền tảng để một resource được **tạo, sử dụng, cập nhật, thay thế, di chuyển, ngừng sử dụng, giữ lại hoặc thu hồi** theo hợp đồng đã công bố. Các thao tác sau cấp phát cần những điều kiện kiểm soát, trạng thái, quyền và hướng phục hồi không kém gì tạo mới.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt update in-place, rollout, replace, migrate, scale-down, retire, retain và delete.
2. Công bố lifecycle contract cho capability với các trường có thể sửa, điều kiện thay thế và chính sách dữ liệu.
3. Thiết kế workflow từ preview/approval tới apply/reconcile/verify cho nhiều backend.
4. Bảo vệ quyền truy cập, dữ liệu và các consumer khi resource thay đổi hoặc bị thu hồi.
5. Xử lý bất đồng bộ, state lock, request lặp, plan lỗi thời, partial failure và compensation.
6. Theo dõi vòng đời qua inventory, service catalog, audit và số liệu trải nghiệm developer.

## 2. Bảy hành động vòng đời và mức tác động

Một request của developer có thể dẫn đến nhiều thao tác backend. Tên hành động đơn giản như “Update” không đủ để dự báo tác động tới dịch vụ.

| Hành động | Ý nghĩa | Ví dụ | Vấn đề cần kiểm tra |
|---|---|---|---|
| **Update in-place** | Thay thuộc tính trên cùng một resource theo hỗ trợ của backend | Tăng dung lượng một volume nếu driver hỗ trợ | Gián đoạn, điều kiện áp dụng, capacity |
| **Rolling update** | Thay dần instance/replica trong lúc service đang hoạt động | Đổi image hoặc CPU/RAM của Deployment | Readiness, connection draining, tải |
| **Replace** | Tạo resource mới thay resource cũ, đổi hoặc giữ logical reference | Thay volume type cần resource ID mới | Migration, downtime, data loss |
| **Migrate** | Chuyển dữ liệu, consumer hoặc endpoint có quy trình | Đổi instance/vùng của database | Data consistency, cutover, RPO/RTO |
| **Scale down** | Giảm năng lực nhưng chưa thu hồi toàn bộ | Giảm số worker từ 8 xuống 2 | Backlog, graceful termination, SLO |
| **Retire/retain** | Ngừng phục vụ thường xuyên nhưng giữ resource/dữ liệu có chủ đích | Giữ object storage trong thời gian retention | Access revocation, owner, thời điểm xóa |
| **Delete/destroy** | Yêu cầu xóa tài nguyên vật lý hoặc logic | Xóa endpoint/volume/database | Quyền xóa, retention, backup, dependencies |

**Replace không đồng nghĩa migrate thành công.** Module IaC tạo được một database mới không tự chứng minh dữ liệu, transaction và ứng dụng đã được chuyển sang database đó. Tương tự, một update in-place như mở rộng firewall rule có thể có rủi ro bảo mật lớn hơn việc xóa một pod tạm.

### Resource logic khác physical resource

IDP nên có một **resourceRef** bền vững để đại diện năng lực sản phẩm, ví dụ `storage://billing/invoice-api/staging/invoices`. Resource vật lý của cloud có thể thay đổi trong một migration, nhưng logical reference chỉ được giữ khi khả năng và ngữ nghĩa đã cam kết tiếp tục được đáp ứng. Không được che giấu thay đổi region, residency, backup hay độ trễ bằng cách trả về cùng URI.

## 3. Thiết kế hợp đồng vòng đời cho capability

Service catalog không nên chỉ công bố cách tạo resource. Với mỗi profile, cần mô tả **những thay đổi được hỗ trợ, hành vi tác động dữ liệu và điều kiện xóa**.

| Trường hợp | Developer cần biết | Platform phải thực thi |
|---|---|---|
| Đổi compute profile | Có cần restart/rollout và có thể rollback không? | Kiểm tra quota, capacity, readiness và autoscaling |
| Đổi network exposure | Caller nào bị ảnh hưởng, có mở public không? | Identity, TLS, network policy, approval |
| Đổi storage tier | Có phải chuyển dữ liệu hoặc thay endpoint không? | Mutability theo provider, data migration và cutover |
| Tăng/giảm dung lượng | Có cho phép shrink không, filesystem có cần resize không? | Giới hạn backend, kế hoạch an toàn |
| Đổi region | Có ràng buộc cư trú dữ liệu hay chi phí chuyển không? | Policy, replication, migration và sự đồng ý |
| Retire môi trường | Resource nào xóa, resource nào giữ? | Dependency graph, retention, access revocation |
| Xóa production database | Có thể phục hồi đến thời điểm nào? | Data owner approval, backup/restore evidence, RPO/RTO |

Một số trường có thể sửa khi tạo nhưng không được đổi sau đó. Có trường chỉ sửa theo migration; có trường do platform kiểm soát hoàn toàn. **Mutability** vì vậy nên là một thuộc tính có phiên bản của capability contract.

~~~yaml
# Mô hình lifecycle contract minh họa; không phải schema chuẩn có sẵn
apiVersion: platform.example.org/v1
kind: CapabilityLifecycle
metadata:
  capability: object-storage
  contractVersion: "v1"
spec:
  fields:
    retentionDays:
      owner: developer
      mutability: conditional
      requiredCheck: existing-data-retention
    region:
      owner: platform
      mutability: migration-only
    publicAccess:
      owner: platform
      mutability: policy-controlled
  operations:
    update: supported
    replace: approval-required
    retire: supported
    delete: data-policy-gated
  deletion:
    defaultBehavior: retain-until-eligible
    ownerAuthorizationRequired: true
~~~

Quy tắc `conditional` yêu cầu đánh giá tình trạng dữ liệu và quyền ở thời điểm update. Nó **không** có nghĩa mọi giá trị trong schema đều có thể áp dụng ngay. Những trường như `requiredCheck`, `data-policy-gated` ở đây cần được định nghĩa bởi nền tảng thật; client không được tự gửi hợp đồng khác để vô hiệu hóa bảo vệ.

## 4. Phân biệt trạng thái của tài nguyên và trạng thái operation

Một lần cập nhật có thể thất bại trong khi tài nguyên phiên bản cũ vẫn Ready. Một lần retire có thể hoàn tất đối với compute, nhưng storage vẫn cần giữ dữ liệu. Vì vậy cần **hai state machine tách biệt**.

### Resource lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Ready: Conditions đạt
    Provisioning --> Failed: Không thể tạo
    Ready --> Updating: Có update
    Updating --> Ready: Verify thành công
    Updating --> Degraded: Lỗi một phần
    Degraded --> Updating: Retry/reconcile
    Ready --> Replacing: Phải migrate
    Replacing --> Ready: Cutover thành công
    Replacing --> Degraded: Chưa đạt điều kiện
    Ready --> Retiring: Có yêu cầu ngừng dùng
    Retiring --> Retained: Cần giữ dữ liệu
    Retiring --> Deleting: Đủ điều kiện xóa
    Retained --> Deleting: Đủ điều kiện sau retention
    Deleting --> Deleted: Backend xác nhận
    Deleted --> [*]
~~~

### Operation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Validating
    Validating --> Rejected: Không đủ quyền/chính sách
    Validating --> Planning
    Planning --> AwaitingApproval: Rủi ro cần duyệt
    Planning --> Applying: Được phép
    AwaitingApproval --> Applying: Phê duyệt plan
    AwaitingApproval --> Cancelled: Từ chối/hủy
    Applying --> Verifying: Backend đã chạy
    Applying --> RecoveryRequired: Không rõ kết quả
    Verifying --> Succeeded: Conditions đạt
    Verifying --> Failed: Không đạt
    RecoveryRequired --> Planning: Đối soát và retry
    RecoveryRequired --> Failed: Cần can thiệp
    Succeeded --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Failed --> [*]
~~~

Ví dụ, một operation `DeleteComputeSucceeded` có thể kết thúc trong khi resource storage vẫn ở `Retained`. Không nên hiển thị toàn bộ environment là `Deleted` nếu vẫn có tài nguyên vật lý được giữ hoặc quyền chưa thu hồi.

### Conditions và bằng chứng

Status nên có `observedGeneration`, `lastObservedAt` và các condition như `DataReplicated`, `TrafficCutover`, `AccessRevoked`, `DeletionEligible`, `ProviderDeletionConfirmed`. Các trường này phải gắn với **quan sát thực tế** và `reason` hữu ích; không đánh dấu Ready chỉ vì lệnh apply hoặc HTTP request được chấp nhận.

## 5. Request self-service và những điều phải validate

Developer nên gửi **ý định sản phẩm**, không gửi lệnh cloud CLI hoặc quyền admin vào IaC runner.

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceEnvironment
metadata:
  name: invoice-api-staging
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  compute:
    profile: medium
    minReplicas: 2
    maxReplicas: 5
  storage:
    logicalName: invoices
    capability: object-storage
    profile: standard-private
    retentionDays: 90
~~~

Một yêu cầu retire có thể là đối tượng khác:

~~~yaml
apiVersion: platform.example.org/v1
kind: LifecycleRequest
metadata:
  requestId: req-retire-412
spec:
  targetRef: environment://billing/invoice-api/preview-42
  action: retire
  reason: Ket thuc thu nghiem pull request
~~~

Cả hai đều là **schema ví dụ**, không phải API chính thức. API phải kiểm tra identity của người yêu cầu, owner service, quyền với môi trường, chính sách và trạng thái thực. Những trường do client nhập như `ownerTeam` hay `approvedBy` không phải bằng chứng authorization.

Cần validate:

1. Contract có cho phép thay đổi field này sau khi tạo?
2. Profile/region/size mới có thỏa quota, policy dữ liệu và khả năng backend?
3. Resource có đang trong operation update, migration hoặc incident không?
4. Có consumer bên ngoài, dữ liệu đang được ghi hoặc legal hold?
5. Update có tạo một plan replace/delete gián tiếp hay không?
6. Ai có quyền phê duyệt rủi ro và hành động còn thiếu điều kiện nào?

**Không dùng `force: true` hoặc `skipValidation: true` trong request thông thường để bỏ qua guardrail.** Emergency change phải có kênh riêng, quyền đặc biệt, thời hạn và audit.

## 6. Luồng xử lý chuẩn cho lifecycle operation

~~~mermaid
flowchart TD
    A["Portal / CLI / GitOps"] --> B["AuthN/AuthZ + owner verified"]
    B --> C["Read desired, state, actual, inventory"]
    C --> D["Resolve lifecycle contract + adapter"]
    D --> E["Preview diff, dependencies, cost, risk"]
    E --> F{"Policy gate"}
    F -->|Deny| X["Rejected + remediation"]
    F -->|Approval| G["Review + approve đúng plan"]
    F -->|Allow| H["Acquire operation lock"]
    G --> H
    H --> I["Revalidate request/state/policy"]
    I --> J{"Hành động"}
    J -->|Update| K["Update / rolling rollout"]
    J -->|Replace| L["Provision + sync + cutover"]
    J -->|Retire| M["Drain + revoke + retain/delete"]
    K --> N["Observe + verify"]
    L --> N
    M --> N
    N --> O["Update inventory/catalog/audit"]
    O --> P["Release lock + publish result"]
~~~

Không phải mọi backend có giao dịch nguyên tử. Một workflow có thể thành công một phần ở cloud rồi mất kết nối trước khi cập nhật catalog. **Operation store** cần ghi checkpoint, resource IDs, step status, idempotency key và đường phục hồi.

### Các bất biến xuyên suốt

- Một field/resource có nguồn desired state được xác định; không để hai công cụ đồng thời tranh ownership.
- Apply một **plan đã được kiểm tra và phê duyệt đúng phiên bản**, không thay bằng một plan mới khác nội dung.
- Không xóa dữ liệu chỉ để “dọn sạch” sau lỗi.
- Không tuyên bố thành công trước khi các condition của capability được xác minh.
- Thao tác theo resourceRef có owner được chứng thực và quyền tối thiểu.
- Resource dùng chung có consumer graph; yêu cầu của một service không tự xóa dữ liệu chung.
- Retention, chi phí, audit và liên kết catalog tiếp tục tồn tại khi cần thiết kể cả sau khi compute ngừng.

## 7. Cập nhật compute: rollout an toàn khác cấp phát mới

Một developer đổi profile container từ small sang medium. Kubernetes có thể thay pod template và thực hiện rolling update, nhưng không phải lúc nào cũng không gián đoạn.

**Preflight compute** nên xét quota, CPU/RAM requests, capacity của node, chiến lược rollout, readiness/liveness/startup probes, minimum available replicas, graceful termination và tác động autoscaler.

**Không suy từ `kubectl apply` thành công rằng ứng dụng có thể phục vụ traffic.** Cần quan sát rollout, kiểm tra readiness và có thể sử dụng smoke test/traffic metrics theo hợp đồng.

### Scale-down cũng có rủi ro

Giảm worker từ tám xuống hai replica có thể giúp giảm chi phí nhưng tạo queue backlog; ngừng replica giữa một job chưa xử lý xong có thể gây mất hoặc lặp tác vụ nếu consumer thiếu idempotency. Một lộ trình chuẩn cần hỗ trợ drain, giới hạn thời gian chờ và kiểm tra sức khỏe thích hợp.

### Pseudocode update compute

~~~text
updateCompute(request):
    actor = authenticate(request)
    authorize(actor, request.serviceRef, "update")
    contract = resolveRuntimeContract(request)
    validateMutabilityAndQuota(contract, request)
    plan = generateReviewedChangePlan(request)

    if plan.requiresApproval:
        awaitApprovalBoundTo(plan.digest)

    revalidateStateAndPolicy(plan)
    applyIdempotently(plan)
    observeTargetGenerationAndReadiness()
    recordOperationResultAndCatalogLinks()
~~~

Đây là pseudocode minh họa. Chiến lược rollback compute phải xét version ứng dụng và trạng thái dữ liệu; không phải cứ quay image cũ là có thể đảo migration schema.

## 8. Cập nhật mạng, DNS và danh tính truy cập

Vòng đời network có thể ảnh hưởng caller khác ngoài service sở hữu resource.

Một lần chuyển gateway có thể gồm:

1. Tạo gateway/route mới, áp policy TLS, authorization và network.
2. Cấp quyền cho **đúng workload identity**, không qua thông tin tự khai.
3. Xác minh caller hợp lệ kết nối được và caller ngoài policy bị từ chối.
4. Chuyển traffic theo chiến lược được hỗ trợ.
5. Theo dõi lỗi và latency trong giai đoạn cutover.
6. Thu hồi gateway/route/policy cũ khi consumer đã chuyển.
7. Cập nhật resource references và quan hệ trong catalog.

**Đổi network exposure từ internal sang public là thay đổi nhạy cảm kể cả nếu backend chỉ ghi Update.** Trường quyền truy cập không nhất thiết là một resource cần replace, nhưng có thể mở ra bề mặt tấn công lớn hơn.

DNS có cache và client connection pools; không bảo đảm mọi consumer đổi endpoint ngay khi record được cập nhật. Tương tự, thu hồi IAM quá sớm làm workload cũ mất kết nối, nhưng giữ quyền cũ quá lâu tăng rủi ro. Thời điểm thu hồi quyền phải là một phần của lifecycle plan.

## 9. Cập nhật storage: trạng thái dữ liệu thay đổi quyết định

Đối với storage, một field hợp lệ không chứng minh thao tác cập nhật an toàn.

| Yêu cầu | Khả năng thực thi | Vấn đề cần kiểm tra |
|---|---|---|
| Tăng volume size | Có backend cho resize tại chỗ | Filesystem, quota, điều kiện restart |
| Giảm volume size | Thường có giới hạn lớn hoặc cần copy dữ liệu | Nguy cơ mất dữ liệu và chi phí migration |
| Đổi storage tier | Có thể update hoặc replace tùy provider | Hiệu năng, retrieval, phí chuyển |
| Đổi region | Thường là migration | Data residency, endpoint, replication, egress |
| Thay encryption key | Tùy cơ chế, có thể cần re-encrypt | Quyền, key rotation và dữ liệu cũ |
| Rút ngắn retention | Có thể gây xóa dữ liệu trước thời hạn | Nghĩa vụ giữ, legal hold, data policy |
| Xóa bucket chứa object | Backend có thể từ chối hoặc phá dữ liệu | Object versions, lock, snapshot, consumer |

### Bốn ngữ nghĩa của retention

- **Lifecycle expiration:** đối tượng bị xóa sau một mốc tuổi theo quy tắc.
- **Immutable/minimum retention:** đối tượng không được xóa hoặc sửa trước thời hạn.
- **Backup retention:** bản sao lưu được giữ theo chính sách riêng.
- **Business record retention:** nghĩa vụ giữ hồ sơ phục vụ nghiệp vụ/tuân thủ.

Chúng **không tương đương**. Một cấu hình tự hết hạn sau 90 ngày không tự chứng minh dữ liệu không thể bị xóa trong 90 ngày. Contract phải đặt tên rõ nghĩa và mapping sang backend đúng chức năng.

### Update storage class có thể là replace

Ngay cả khi IaC chỉ hiển thị một field thay đổi, backend có thể yêu cầu tạo volume mới rồi chuyển dữ liệu. Preview phải giải thích đây là **replace/migrate** và đưa ra điều kiện để giữ nguyên dữ liệu, không âm thầm xóa source.

## 10. Migration database hoặc volume: quy trình dữ liệu độc lập với Replace

Giả sử `invoice-db` cần chuyển sang instance khác vì thay đổi architecture hoặc vùng. Một thao tác create mới không tự chuyển transaction, sequence, schema, permissions, DNS hay kết nối ứng dụng.

~~~mermaid
flowchart TD
    A["Preflight: data class, owner, RPO/RTO"] --> B["Backup + kiểm chứng restore"]
    B --> C["Provision destination + network/identity"]
    C --> D["Seed / replicate dữ liệu"]
    D --> E["Verify consistency, lag, performance"]
    E --> F["Approve cutover + change window"]
    F --> G["Quiesce writes / đồng bộ cuối"]
    G --> H["Cutover traffic/endpoint"]
    H --> I["Observe dữ liệu, SLO, quyền"]
    I --> J{"Điều kiện đạt?"}
    J -->|Có| K["Destination primary, source retained"]
    J -->|Không| R["Recovery theo runbook"]
    K --> L["Hết retention + kiểm tra lại -> delete source"]
~~~

**RPO (Recovery Point Objective)** là lượng mất dữ liệu tối đa cho phép nếu phải phục hồi, thường biểu diễn theo độ cũ của dữ liệu. **RTO (Recovery Time Objective)** là thời gian mục tiêu khôi phục chức năng. Hai mục tiêu này phải được đối chiếu với cơ chế replication, backup và cutover, không tự suy ra từ việc snapshot tồn tại.

### Kiểm chứng trước cutover

- Replication lag trong giới hạn phù hợp.
- Số lượng record/object, checksum hoặc kiểm tra transaction consistency thích hợp.
- Quyền runtime trên destination đúng, không cần credential đặc quyền tạm thời.
- Endpoint, firewall, TLS, backup, monitoring và cảnh báo hoạt động.
- Kế hoạch chuyển hướng traffic có điều kiện rollback và người chịu trách nhiệm.

**Dual-write** có thể dùng trong một số migration nhưng cũng tạo rủi ro ghi một phía thành công, một phía thất bại. Cần thiết kế idempotency, reconciliation và thứ tự dữ liệu; không mặc định dual-write là giải pháp an toàn.

### Điểm không thể đảo ngược

Trước cutover, hủy destination có thể tương đối dễ nếu source chưa đổi. Sau cutover, dữ liệu mới có thể chỉ được ghi vào destination. Quay về source cũ lúc này có thể mất dữ liệu nếu không có cơ chế đồng bộ ngược. Vì vậy, **rollback phải là kế hoạch có điều kiện**, không phải đơn giản chạy lệnh tạo/xóa theo thứ tự đảo.

## 11. Dependency graph và tài nguyên dùng chung

Một environment có thể có nhiều tài nguyên phụ thuộc nhau: workload, DNS, gateway, identity, database và object storage. Một số resource còn được service khác sử dụng.

~~~mermaid
flowchart TB
    OWNER["Team: commerce"] --> SVC["checkout-api"]
    SVC --> ENV["prod environment"]
    ENV --> WORK["Compute workload"]
    ENV --> NET["Internal endpoint"]
    ENV --> DB["Managed database"]
    ENV --> STORAGE["Object storage"]
    ENV --> ID["Workload identity"]
    WORK -->|runs-as| ID
    ID -->|uses| DB
    ID -->|uses| STORAGE
    ANALYTICS["Analytics consumer"] -->|reads| STORAGE
    NET -->|routes-to| WORK
~~~

Nếu team xóa `checkout-api`, không thể tự xóa object storage chỉ vì nó nằm trong environment: analytics còn là consumer. Cần phân biệt **owner**, **consumer**, **access grant** và **provisioning dependency**.

### Các quan hệ nên được kiểm tra

| Loại phụ thuộc | Ví dụ | Tác động tới delete/replace |
|---|---|---|
| Runtime | API cần database để phục vụ request | Chuyển app trước khi xóa DB |
| Data | Object phải giữ cho báo cáo/kiểm toán | Chuyển owner hoặc retain |
| Identity | Workload có quyền với storage | Thu hồi binding sau khi ngừng sử dụng |
| Network | DNS, load balancer, route | Cutover và drain trước khi thu hồi |
| Shared ownership | Gateway/VPC phục vụ nhiều service | Chặn delete từ một service đơn lẻ |
| Provisioner | Binding cần resource ID và principal | Thứ tự tạo/xóa có ràng buộc |
| Billing | Cost center, subscription, reserved capacity | Theo dõi phí sau retire |

Dependency graph có thể lấy từ catalog, inventory, access bindings và runtime telemetry; **không bao giờ hoàn hảo tuyệt đối**. Nếu thiếu coverage, preview phải chỉ ra vùng chưa biết. Không kết luận “không có consumer” chỉ vì catalog chưa có cạnh quan hệ.

## 12. Preview, tác động chi phí và phê duyệt trước apply

Trước update/replace/retire, IDP cần tạo một bản preview có thể đọc được và đủ ngữ cảnh để quyết định.

| Nhóm thông tin | Điều cần công bố |
|---|---|
| Resource identity | ResourceRef, service/environment, owner, consumer đã biết |
| Change classification | Update, rollout, replace, migrate, delete, retain |
| Data impact | Dữ liệu hiện tại, backup, retention, khả năng restore, legal hold |
| Service impact | Downtime/rollout, traffic, network, SLO, capacity |
| Cost | Chi phí định kỳ sau thay đổi, one-time migration, chạy song song, retained storage |
| Risk | Security, shared dependency, irreversibility, unknowns |
| Policy | Quyền requester, guardrails, approver, change window |
| Integrity | Request revision, plan digest, state context, TTL |
| Recovery | Checkpoints, retry, compensation, rollback condition |

**Mức rủi ro không được xác định chỉ bằng action name.** Một update mở public access có thể rủi ro cao; một replace resource stateless ở dev có thể tương đối thấp nếu đã chứng minh khả năng tái tạo.

### Phê duyệt gắn với plan cụ thể

Người duyệt cần biết **đúng thay đổi** được áp dụng. Nếu một commit mới đổi vùng dữ liệu sau khi preview được duyệt, không được tạo plan mới rồi giữ approval cũ. Cần xem lại diff, policy và quyền theo request/state hiện tại.

### Chi phí

Preview nên tách:

- **Current recurring:** chi phí nếu giữ cấu hình cũ.
- **Projected recurring:** chi phí sau update.
- **One-time migration:** sao chép, egress, snapshot, chạy song song.
- **Retained costs:** dữ liệu, backup, IP/endpoint và resource chưa đủ điều kiện xóa.
- **Unknown:** hạng mục thiếu giá hoặc usage dự báo.

Không gán unknown cost bằng 0. **Xóa compute không có nghĩa hóa đơn environment lập tức bằng 0** khi storage và backup vẫn tồn tại.

## 13. Triển khai qua Terraform/OpenTofu: plan, state và destroy protection

Trong backend IaC, thay đổi cấu hình có thể khiến công cụ thực hiện `create`, `update`, `delete` hoặc `replace`. IDP cần chuẩn hóa kết quả plan sang contract sản phẩm, nhưng không làm mất thông tin về một thao tác có nguy cơ phá hủy.

### Luồng minh họa trong runner

~~~bash
# Runner thuộc platform đã cấu hình provider, backend state và danh tính phù hợp.
terraform init -input=false

# Lưu saved plan trong kho artifact được bảo vệ.
terraform plan -input=false -lock-timeout=5m -out=reviewed.tfplan

# Kết quả JSON có thể chứa dữ liệu nhạy cảm.
terraform show -json reviewed.tfplan > restricted-plan.json

# Chỉ thực hiện sau khi plan, policy, authorization và approval còn hợp lệ:
terraform apply -input=false -lock-timeout=5m reviewed.tfplan
~~~

Đây là trình tự **minh họa**, không phải script production độc lập. Phải có version pinning, state backend an toàn, quyền provider đúng phạm vi, policy checking, kiểm tra plan stale và việc xác minh sau apply. Saved plan, state và JSON output **có thể chứa secrets hoặc thuộc tính nhạy cảm** ngay cả khi một số output được đánh dấu sensitive.

### Replace có thể biểu diễn bằng hai hành động

Trong JSON plan của Terraform, replacement có thể được thể hiện là `["delete","create"]` hoặc `["create","delete"]`. Adapter không nên rút gọn thành “một thay đổi cấu hình” rồi bỏ qua việc resource cũ bị xóa. Cần kiểm tra dữ liệu, dependencies, tên duy nhất, capacity và chính sách giữ.

### Một số guardrails tại IaC layer

~~~hcl
# Chỉ là ví dụ cấu trúc, không phải resource provider thực.
resource "example_resource" "protected_storage" {
  name = var.resource_name

  lifecycle {
    prevent_destroy = true
  }
}
~~~

Trong Terraform, `prevent_destroy` có thể chặn những plan phá hủy khi resource declaration với rule này vẫn nằm trong cấu hình. **Nó không phải bảo vệ toàn diện cho mọi trường hợp**, ví dụ khi toàn bộ block bị bỏ khỏi cấu hình hoặc resource bị xóa bằng công cụ khác. Phải kết hợp policy gate, cloud deletion protection nếu có, RBAC, backup và retention.

`create_before_destroy` có thể giúp một số replacement giảm gián đoạn, nhưng tên duy nhất, quota, capacity hoặc dependency có thể làm thao tác không thực hiện được; nó **không tự chuyển dữ liệu**. `ignore_changes` cần giới hạn theo field ownership, vì dùng rộng có thể che drift và thay đổi không được duyệt.

**Xóa resource khỏi Terraform state không đồng nghĩa xóa resource vật lý.** Ngược lại, `terraform destroy` tác động vào những resource thuộc phạm vi quản lý của cấu hình/state phù hợp và phải đi qua policy; không dùng nó như nút cleanup tổng quát cho environment nhiều owner.

## 14. Managed service APIs và controller: trạng thái bất đồng bộ

Các backend không nhất thiết có saved plan như Terraform. Managed service có thể có API cấp phát hoặc xóa bất đồng bộ; Kubernetes và operator có reconciliation loop, finalizers và status conditions.

### Managed API trả 202 Accepted

~~~http
DELETE /internal/v2/database-tenants/db-staging-42
Idempotency-Key: retire-db-staging-42-v1

HTTP/1.1 202 Accepted
Location: /internal/v2/operations/db-delete-091

{
  "operationId": "db-delete-091",
  "state": "Deleting"
}
~~~

Đây là **endpoint giả định**. HTTP 202 chỉ xác nhận yêu cầu được nhận, **không chứng minh database đã bị xóa hoặc dữ liệu đã hết retention**. IDP phải theo dõi operation ID, quan sát resource thật, xử lý eventual consistency và cập nhật catalog khi điều kiện hoàn thành được đáp ứng.

Với các dịch vụ có soft delete, snapshots hoặc retention riêng, phải phân biệt `DeletionRequested`, `LogicallyDeleted`, `RetainedBackups` và `ProviderDeletionConfirmed` theo contract. Không hứa billing dừng ngay nếu provider vẫn tính phí cho backup/snapshot.

### Kubernetes và finalizers

Một yêu cầu xóa object có thể bị finalizer trì hoãn cho đến khi controller thực hiện cleanup. Với PVC/PV, reclaim policy và driver ảnh hưởng việc volume thật được xóa hay giữ. Một CRD có thể điều khiển cả tài nguyên ngoài cluster.

**Finalizer kẹt không phải lý do để xóa finalizer mù quáng.** Việc gỡ bỏ cơ chế cleanup có thể bỏ lại database, gateway, quyền cloud hoặc DNS mà platform không quản lý được. Cần runbook xác minh controller, resource bên ngoài, quyền, operation và điều kiện dữ liệu.

### Chuẩn hóa nhưng không che giới hạn backend

| Backend | Cách preview/áp dụng | Cách xác minh |
|---|---|---|
| Terraform/OpenTofu | Plan + state + apply | Provider resource, state version, outputs và policy |
| Kubernetes | Desired manifest, admission/diff, controller | Observed generation, readiness, finalizers, resource ngoài cluster nếu có |
| Managed service API | Validation/plan API nếu hỗ trợ; workflow bất đồng bộ | Operation state, resource tồn tại, data/backup và access bindings |
| Composite platform workflow | Dependency graph qua nhiều adapter | Từng bước migration, consumer cutover và trạng thái cuối |

Nếu backend không thể dự đoán tác động quan trọng, preview phải ghi **Unknown / ReviewRequired** chứ không mặc định mức rủi ro thấp.

## 15. Deletion policy: Delete, Retain, Snapshot và Transfer

Xóa một application environment không nhất thiết cho phép xóa tất cả tài nguyên gắn với nó. Chính sách cần xét **environment, loại dữ liệu, resource owner, consumer, thời gian lưu giữ và các nghĩa vụ khác**.

| Kết quả | Khi phù hợp | Bằng chứng cần có |
|---|---|---|
| **Delete** | Resource không còn dùng và đủ điều kiện thu hồi | Owner, consumer graph, approvals, actual deletion |
| **Retain** | Dữ liệu còn thời gian giữ hoặc legal hold | Data policy, owner, retention window, access restrictions |
| **Snapshot then delete** | Có thể khôi phục từ bản sao đáp ứng policy | Backup/restore verification, metadata, expiry |
| **Archive / cold storage** | Ngừng sử dụng thường xuyên nhưng vẫn cần tra cứu | Retrieval rules, encryption, cost, retention |
| **Transfer ownership** | Resource còn cần thiết cho team/service khác | Owner mới chấp thuận, quyền, chargeback, audit |
| **Block deletion** | Thiếu quyền, có consumer, retention/hold chưa đáp ứng | Mã lỗi, điều kiện cần hoàn thành |

**Snapshot không tự động tương đương backup ứng dụng có thể phục hồi.** Ví dụ, snapshot volume tại thời điểm ứng dụng đang ghi có thể không bảo đảm transaction consistency. Cần kiểm chứng cơ chế chụp và restore theo RPO/RTO đã cam kết.

### Policy minh họa

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceDeletionPolicy
metadata:
  name: production-financial-data
spec:
  matches:
    environment: production
    dataClass: financial
  defaultAction: retain
  requiredEvidence:
    - verified-owner
    - checked-consumers
    - legal-hold-check
    - tested-recovery
    - data-owner-approval
  eligibleAction: snapshot-then-delete
  auditRequired: true
~~~

Đây là **schema ví dụ**, không phải policy engine chuẩn. Developer không được tự gửi một policy đã bỏ trống `requiredEvidence` rồi được miễn điều kiện xóa. Quyền định nghĩa và sửa policy thuộc nguồn cấu hình được platform/security ủy quyền.

### Xóa compute, giữ storage

Một kết quả có thể được mô tả:

~~~yaml
environmentRef: environment://billing/invoice-api/preview-42
status:
  lifecyclePhase: RetiredWithRetainedResources
  resources:
    compute: Deleted
    network: Deleted
    workloadIdentity: Revoked
    storage: Retained
  retained:
    - resourceRef: storage://billing/invoice-api/preview-42/invoices
      ownerTeamRef: team://billing
      deletionEligibility: pending-retention-and-review
~~~

Đây là trạng thái **hợp lệ khi contract cho phép**. Service catalog không được biến mất hoàn toàn nếu còn tài nguyên dữ liệu cần owner, trách nhiệm bảo mật và chi phí. Nếu retention mới chỉ là thời hạn tối thiểu, hết hạn đó **chưa tự động chứng minh được phép xóa**: có thể còn legal hold, consumer hoặc policy mới.

## 16. Preflight thu hồi: không bỏ sót dữ liệu, quyền và chi phí

Một operation retire/delete tốt cần trả lời tối thiểu mười câu hỏi:

1. **Resource nào?** Stable resourceRef, physical locator và source-of-truth đã xác minh?
2. **Ai yêu cầu?** Principal có quyền quản lý/xóa tài nguyên đó?
3. **Ai sở hữu?** Service owner, data owner, platform owner có được xác thực?
4. **Ai còn sử dụng?** Runtime consumers, shared bindings, network dependencies?
5. **Có dữ liệu cần giữ?** Retention, legal hold, backup và khả năng restore?
6. **Tác động vận hành?** Traffic, in-flight work, queue backlog, SLO, downtime?
7. **Kế hoạch thực thi?** Delete trực tiếp hay remove binding, migrate rồi thu hồi?
8. **Điều kiện phê duyệt?** Ai duyệt và plan nào được duyệt?
9. **Chi phí còn lại?** Snapshot, archive, địa chỉ IP, backup và data egress?
10. **Khi nào xem là hoàn tất?** Điều kiện provider, catalog, quyền và billing nào được đối soát?

### Thu hồi workload identity

Sau khi workload không còn sử dụng resource, cần thu hồi **access bindings**, credential leases, runtime permissions và các route không còn cần thiết. Không nên coi “đã xóa pod” là “đã thu hồi IAM role và quyền truy cập dữ liệu”.

Khi một resource được giữ theo retention, chỉ những principal còn hợp lệ mới được phép truy cập dữ liệu. Không mặc định identity của application đã xóa tiếp tục có quyền chỉ vì storage vẫn tồn tại.

### Chi phí sau thu hồi

Xóa compute thường giảm chi phí chạy liên tục nhưng có thể còn volume, object versions, snapshots, backup, địa chỉ IP, network egress và phí migration. Portal nên tách **chi phí ước tính tiết kiệm**, **chi phí còn giữ** và **actual charges** quan sát được. Không ghi “0 USD” khi một cấu phần chưa có price data.

## 17. Idempotency, concurrency và stale plan

Cần bảo vệ trước trường hợp hai yêu cầu sửa cùng environment: một người đang tăng compute, người khác lại xin retire.

### Ba ranh giới đồng thời

- **Operation queue/lock:** điều phối theo resourceRef/environment.
- **IaC state lock:** bảo vệ thao tác state theo khả năng backend.
- **Resource ownership guard:** ngăn hai state/controller cùng sửa một shared resource ngoài phạm vi lock thứ nhất.

State lock không ngăn hành động trực tiếp trong cloud console, và không tự chứng minh người gọi có quyền apply. Cần authorization và kiểm tra plan ngay trước thao tác.

### Timeline minh họa

~~~text
09:00  Operation A yêu cầu tăng compute, plan đã duyệt.
09:01  Operation B yêu cầu retire cùng environment.
09:02  A bắt đầu apply, B vào trạng thái WaitingForLock.
09:05  A hoàn thành; observed generation lên 12.
09:06  B đối soát resource/dependency graph theo thế hệ mới.
09:07  B lập preview retire mới, gắn với generation 12.
09:08  Nếu plan khác bản đã duyệt, B xin approval lại.
09:10  B chỉ apply khi policy, state và quyền vẫn hợp lệ.
~~~

Không giữ backend state lock hàng giờ trong khi chờ một người duyệt. Hệ thống có thể dùng hàng đợi operation và kiểm tra lại version trước apply; chiến lược chính xác phụ thuộc công cụ backend.

### Retry request

Nếu HTTP call delete timeout, việc không nhận phản hồi không đồng nghĩa lệnh chưa chạy. API nên nhận idempotency key, lưu operationId và xác minh kết quả đang xử lý; **không tạo operation delete/replace mới độc lập vì client bấm lại**.

### Plan lỗi thời

Approval phải ràng buộc **resourceRef, request revision, state context, implementation version, policy version, plan digest, approver và thời hạn**. Nếu source, owner, consumer hoặc trạng thái thực đã thay đổi đáng kể, phải tạo lại preview và phê duyệt theo quy tắc. Không âm thầm apply một plan khác với bản đã được xem xét.

## 18. Partial failure, compensation và rollback có điều kiện

Một workflow migration có thể cấp destination thành công, sao chép dữ liệu thành công một phần, gắn quyền xong nhưng chuyển endpoint thất bại. Không có một giao dịch ACID xuyên cloud API, DNS, IaC và database để đơn giản đảo tất cả thao tác.

| Điểm lỗi | Hành động khắc phục có thể cân nhắc | Điều kiện bảo vệ |
|---|---|---|
| Không tạo được destination | Giữ source hoạt động; dọn resource tạm đã xác minh | Không có dữ liệu/consumer cần giữ tại destination |
| Sync dữ liệu lỗi | Retry từ checkpoint hoặc tạo snapshot khác | Bảo đảm integrity và kiểm soát replication lag |
| Cutover traffic lỗi | Trả endpoint về source nếu an toàn | Source vẫn có dữ liệu cần thiết hoặc đã đồng bộ ngược |
| Runtime access binding lỗi | Retry policy theo scope, chưa Ready | Không cấp temporary admin credential |
| Xóa source lỗi | Giữ trạng thái DeletionPending/Retained | Không báo Deleted, theo dõi quyền/chi phí |
| Catalog sync lỗi | Replay event/resync từ inventory | Không tạo resource thứ hai để “sửa” thiếu catalog entry |

**Compensation không phải nghịch đảo máy móc của mọi API call.** Đặc biệt sau cutover có ghi dữ liệu mới, rollback có thể gây mất dữ liệu. Cần công bố điểm không thể đảo ngược, quyền quyết định và cách phục hồi an toàn.

### RecoveryRequired khi backend trả kết quả không rõ

Một runner có thể mất kết nối sau khi provider đã tạo resource nhưng trước khi lưu output/state. Nếu retry “Create” vô điều kiện, có thể tạo trùng bucket/database. Recovery cần stable IDs, idempotency key, provider lookup, state snapshot, inventory và điều kiện ownership. Không được xóa resource đã có dữ liệu chỉ để làm cho state sạch.

## 19. Đồng bộ lifecycle vào inventory, catalog và API

Một IDP tốt công bố cho developer ba góc nhìn riêng:

- **Requested/desired state:** người dùng muốn tài nguyên ở cấu hình và trạng thái nào.
- **Observed resource state:** backend hiện ghi nhận những gì, với bằng chứng và thời điểm nào.
- **Lifecycle operation state:** workflow đã đến bước nào, điều kiện nào đang chờ và ai cần hành động.

### Status mẫu khi migration

~~~yaml
# Status minh họa, các resourceRef/URI không phải endpoint thật
apiVersion: platform.example.org/v1
kind: ProvisionedResource
metadata:
  resourceRef: database://commerce/checkout-api/prod/orders
  serviceRef: service://commerce/checkout-api
spec:
  capability: managed-database
  ownerTeamRef: team://commerce
status:
  lifecyclePhase: Migrating
  desiredGeneration: 18
  observedGeneration: 17
  operationRef: operation://db-migration-301
  conditions:
    - type: DestinationProvisioned
      status: "True"
    - type: DataReplicated
      status: "True"
    - type: TrafficCutover
      status: "False"
      reason: WaitingForApproval
    - type: SourceDeletionEligible
      status: "False"
      reason: RetentionWindow
  lastObservedAt: "2026-12-01T09:00:00Z"
~~~

Một resource logic có thể vẫn được tìm trong catalog khi physical resource cũ đang Retained và physical resource mới đã nhận traffic. Cần ghi lịch sử mapping/cutover và **không công bố Done khi conditions quan trọng chưa đạt**.

### Các sự kiện cần audit

- Người yêu cầu, team/service owner, môi trường, resourceRef.
- Đầu vào contract và các revision, implementation và policy version.
- Preview, mức tác động, cost estimate, phê duyệt và bằng chứng backup.
- State lock/operation ID, từng bước apply, retry, compensation và actual outcome.
- Kết quả kiểm chứng: Ready/Retained/Deleted, retention end, quyền đã thu hồi.
- Tình trạng inventory/catalog synchronization và các link hỗ trợ.

Raw Terraform state, secret và credential không nên được đưa vào catalog hoặc log chung. Chỉ những resource references và trường có phân quyền mới nên hiển thị cho người sử dụng.

## 20. UX self-service: thông báo điều gì còn tồn tại sau retire?

Developer thường chỉ cần biết **được phép thay/xóa hay không, rủi ro là gì và bước tiếp theo là gì**. Một form ngắn nhưng không nói gì về dữ liệu còn giữ có thể gây hiểu nhầm nghiêm trọng.

Ví dụ thông báo trên trang môi trường:

> **Retire preview-42 — cần xác nhận**  
> Dự kiến thu hồi: 1 workload, 1 internal endpoint, 1 access binding.  
> Dự kiến giữ lại: 1 object storage do retention.  
> Consumer ngoài môi trường: chưa phát hiện trong phạm vi inventory được xác minh.  
> Chi phí còn lại: storage/backup retained, xem ước tính riêng.  
> Điều kiện: owner chấp thuận và không có legal hold mới.  
> Trạng thái: AwaitingApproval. Chưa thực hiện thao tác phá hủy.

Nếu dependency graph chưa đầy đủ, UI phải nói rõ **mức độ bao phủ** thay vì khẳng định “không có consumer”.

Giao diện/API nên hỗ trợ xem preview, yêu cầu approval, hủy operation chưa thực thi, xem logs đã lọc, kiểm tra trạng thái migration, retry theo quyền, xem retained resources và mở runbook. Không nên cung cấp nút “Force Delete” cho mọi developer.

## 21. Kiểm thử lifecycle: chứng minh không làm điều nguy hiểm

Test không nên chỉ xác nhận provider trả thành công. Phải kiểm tra cả khi thiếu quyền, dữ liệu đang được giữ, provider chậm và operation bị gián đoạn.

| Kịch bản | Kết quả cần chứng minh |
|---|---|
| Tăng compute trong quota | Update đúng plan, verify rollout và health |
| Scale-down worker còn jobs | Có graceful drain/queue semantics theo contract |
| Đổi immutable field | Nhận diện replace/migration, không tự update in-place |
| Đổi region database | Policy residency, replication/cutover và approval |
| Thay volume có dữ liệu | Source không bị xóa trước verify/retention |
| Rút retention trái policy | Reject hoặc chuyển quy trình có quyền phù hợp |
| Xóa preview env, storage còn retention | Compute/network Deleted; storage Retained có owner |
| Xóa shared resource đang có consumer | Chặn hoặc yêu cầu chuyển giao/phê duyệt |
| Developer không có quyền service gửi delete | API chặn trước khi runner dùng đặc quyền |
| Client gửi skipPolicy/force | Không bypass guardrails |
| Plan approved nhưng state đã đổi | Apply chặn stale plan, yêu cầu refresh |
| Hai update và delete đồng thời | Queue/lock ngăn race trên cùng resource |
| Timeout khi gọi API delete | Retry idempotent, không tạo operation trùng |
| Provider trả 202 | Không đánh dấu Deleted sớm |
| Kubernetes finalizer kẹt | Có runbook và điều tra, không xóa mù quáng |
| Cutover thất bại sau khi ghi dữ liệu mới | Không rollback gây mất dữ liệu |
| Catalog sync thất bại | Inventory còn đúng, replay/resync được |
| Backup job thành công nhưng thử restore lỗi | Không cho destroy source theo policy |
| Retained snapshots phát sinh phí | Billing và owner vẫn theo dõi được |
| Delete xong nhưng IAM binding còn hiệu lực | Chưa xác nhận lifecycle hoàn tất theo contract |

Phân tầng kiểm thử bao gồm **unit tests** cho state machine/mutability, **policy tests** cho quyền và retention, **contract tests** cho từng adapter, **integration tests** ở sandbox, **migration tests** với dữ liệu thử nghiệm, **failure-injection tests** cho timeout và lỗi một phần, và **security tests** cho cross-team deletion hoặc secret leakage.

Không thực hiện bài test phá hủy trên production chỉ để kiểm tra hệ thống có rollback được hay không.

## 22. Đo chất lượng vòng đời và trải nghiệm developer

| Chỉ số | Ý nghĩa | Câu hỏi cải thiện |
|---|---|---|
| **Update success rate** | Tỷ lệ update hợp lệ đạt điều kiện Ready | Preflight và adapter có ổn định không? |
| **Migration success rate** | Tỷ lệ cutover đạt dữ liệu, quyền, SLO | Runbook, replication và verify cần cải thiện gì? |
| **Time to Ready p50/p95** | Từ request update đến resource usable | Backend, approval hay capacity đang chậm? |
| **Time to retire** | Từ retire request đến hoàn thành theo contract | Dependency và cleanup đang gây chậm? |
| **Deletion verification rate** | Xóa được xác nhận cả backend và inventory | Có resource còn sót hoặc trạng thái giả không? |
| **Retained resource count/age** | Số lượng và tuổi dữ liệu/resource cần giữ | Có owner, expiry và review không? |
| **Orphan resource cost** | Chi phí resource không có owner rõ | Có thiếu inventory/cleanup không? |
| **Partial failure/recovery rate** | Operation phải phục hồi và tỷ lệ khôi phục | Idempotency và checkpoint có đủ tốt? |
| **Unexpected downtime/data incident** | Sự cố ngoài preview và vi phạm dữ liệu | Guardrails/rollout có thiếu không? |
| **Approval cycle time** | Thời gian chờ quyết định cho plan | Có thể tự động hóa thay đổi low-risk nào? |
| **Developer satisfaction** | Mức dễ hiểu tác động, trạng thái và hỗ trợ | UX/capability contract cần cải thiện gì? |

Không tối ưu `time to retire` bằng cách chỉ chuyển trạng thái catalog thành Deleted mà chưa xác minh quyền, provider và retention. Các KPI phải đo cả **độ đúng, tính an toàn và chi phí còn lại**, không chỉ tốc độ.

## 23. Bài tập: xóa môi trường nhưng giữ báo cáo

Giả sử service `payments-report` có một môi trường staging gồm:

- Hai worker replica xử lý queue.
- Một internal endpoint và workload identity.
- Object storage chứa báo cáo tài chính của 180 ngày gần đây.
- Một service analytics ở team khác đang đọc một số báo cáo theo binding đã duyệt.
- Chính sách phải giữ báo cáo ít nhất 365 ngày.
- Owner muốn xóa môi trường trong tuần này để giảm chi phí.

### Yêu cầu phân tích

1. Tài nguyên nào có thể ngừng hoạt động và tài nguyên nào phải Retain?
2. Những gì cần kiểm tra trước khi dừng worker có in-flight jobs?
3. Binding nào cần thu hồi; quyền của analytics có được giữ không?
4. Vì sao object storage chưa đủ điều kiện Delete?
5. Chi phí nào tiếp tục tồn tại sau khi compute bị xóa?
6. Catalog nên dùng lifecycle status nào cho môi trường đã ngừng nhưng còn storage?
7. Nếu private endpoint cleanup thất bại, operation báo trạng thái gì?
8. Khi hết 365 ngày, có thể xóa storage ngay mà không kiểm tra lại consumer/hold không?

### Gợi ý giải

Có thể **drain/stop worker** theo contract để hoàn thành hoặc xử lý lại in-flight jobs, sau đó thu hồi endpoint và quyền runtime của worker. **Storage phải được Retain** vì chưa đạt nghĩa vụ giữ 365 ngày; ngay cả khi đạt thời hạn, vẫn phải kiểm tra legal hold, consumer và owner.

Binding của analytics là một quan hệ khác với quyền của worker đã ngừng; chỉ giữ nó nếu còn hợp lệ theo chính sách dữ liệu và nguồn owner được xác minh. Không tự thu hồi tất cả rồi khiến consumer khác gián đoạn, cũng không giữ quyền quá rộng khi không còn cần.

Portal phải thể hiện `RetiredWithRetainedResources` hoặc trạng thái tương đương, có retained resourceRef, owner, thời điểm đủ điều kiện đánh giá lại và chi phí storage/backup. Nếu endpoint delete lỗi, operation báo `PartiallySucceeded` hoặc `RecoveryRequired` theo contract, ghi rõ những gì còn tồn tại. Không gọi môi trường “đã xóa hoàn toàn” chỉ vì compute biến mất.

## 24. Checklist nghiệm thu

- [ ] Service catalog công bố update, replace, migrate, retire, delete và retain cho từng capability/environment.
- [ ] Mutability của mỗi field có version, quyền sở hữu và điều kiện áp dụng.
- [ ] Developer thao tác qua product contract, không qua raw provider admin API.
- [ ] Resource và operation có state machine/conditions riêng và status theo bằng chứng thực.
- [ ] Preview phân biệt update in-place, rolling update, replace, migrate, delete và retain.
- [ ] Tác động dữ liệu, quyền, traffic, SLO, consumer, chi phí và rollback được nêu rõ.
- [ ] Approval gắn đúng resource, revision, plan digest, state và quyền của approver.
- [ ] Apply xác minh plan, policy, quota và concurrency ngay trước thao tác.
- [ ] Update compute có capacity, rollout, readiness và graceful shutdown.
- [ ] Cập nhật network kiểm tra caller identity, endpoint và revocation sau cutover.
- [ ] Storage/database migration có backup/restore, consistency, RPO/RTO, cutover và retention source.
- [ ] Dependency graph xác định owner, consumer và tài nguyên dùng chung.
- [ ] Deletion preflight kiểm tra retention, legal hold, backup và approval.
- [ ] Retained resources tiếp tục có owner, status, quyền và chi phí trong catalog.
- [ ] Access bindings, IAM, credential leases và network paths được thu hồi đúng lúc.
- [ ] IaC plan/state, operation queue và backend lock được sử dụng an toàn.
- [ ] Managed API 202 và Kubernetes finalizer có cơ chế observe/verify.
- [ ] Retry dùng idempotency key và stable IDs; recovery không tự xóa dữ liệu.
- [ ] Partial failure có checkpoint, compensation và runbook có điều kiện.
- [ ] Catalog/inventory ghi nhận resource mới/cũ, migration và trạng thái deletion.
- [ ] Audit có request, owner, plan, approvals, resource, version và actual outcome.
- [ ] Có policy, integration, migration, security và failure-injection tests.
- [ ] Có metric về time-to-ready, time-to-retire, retained cost, safety incident và developer satisfaction.

### Kết luận

**Cập nhật, thay thế và thu hồi tài nguyên theo vòng đời** là năng lực cốt lõi để Internal Developer Platform vận hành như một sản phẩm thực thụ. Developer không chỉ cần nút tạo resource mà cần cách thay đổi năng lực, chuyển dữ liệu, ngừng sử dụng và thu hồi tài nguyên mà không phải tự nắm đặc quyền cloud hoặc điều khiển IaC state.

Một lifecycle contract có phiên bản, đi kèm **preview và approval, dependency graph, bảo vệ dữ liệu, idempotency, state machine, quan sát backend và đồng bộ catalog**, cho phép nền tảng vừa tự động hóa thao tác an toàn vừa giữ được khả năng kiểm soát khi có migration, tài nguyên dùng chung hoặc nghĩa vụ retention.
