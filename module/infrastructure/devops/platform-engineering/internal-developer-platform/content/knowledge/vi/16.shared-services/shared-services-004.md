# Quản lý vòng đời từ tạo mới đến thay đổi dung lượng và ngừng sử dụng

> **Chương:** Dịch vụ phụ trợ  
> **Bối cảnh:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — Internal Developer Platform (IDP) được thiết kế như sản phẩm nội bộ giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua golden path; tích hợp service catalog, software template, self-service API, guardrail, vận hành và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Quản lý toàn bộ vòng đời database, cache, queue/event stream và object storage: tạo mới, kết nối, sử dụng, điều chỉnh dung lượng, vận hành, khôi phục, nâng cấp, thay đổi quyền, thu hồi và ngừng sử dụng.  
> **Phạm vi áp dụng:** Các offering có chủ sở hữu, mức hỗ trợ và giới hạn được công bố. Ví dụ YAML, API, số liệu và sơ đồ trong bài mang tính minh họa, không phải một chuẩn IDP hay cam kết dịch vụ có sẵn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **vòng đời dịch vụ phụ trợ** phải được xem như hợp đồng sản phẩm lâu dài, không chỉ một workflow provisioning thành công.
2. Phân biệt service offering, service instance, service binding, application consumer, desired state và actual state.
3. Thiết kế state machine cho tạo mới, cập nhật, suy giảm, khôi phục, xóa và xử lý lỗi một phần.
4. Xây dựng self-service API có idempotency, resource version, kiểm tra điều kiện, trạng thái bất đồng bộ và reconciliation.
5. Chọn cách thay đổi dung lượng hoặc thông lượng theo đặc điểm database, cache, queue/stream và object storage; dự đoán giới hạn, chi phí, downtime và rủi ro dữ liệu.
6. Tổ chức backup, restore, credential rotation, nâng phiên bản và migration như các hành trình thay đổi có quyền, điều kiện nghiệm thu và rollback.
7. Phân loại tài nguyên không sử dụng, áp expiration/TTL, thông báo owner và thu hồi an toàn theo data classification, retention và legal hold.
8. Tránh lỗi xóa nhầm dữ liệu, orphan resource, rò secret, policy bypass, resource drift và chi phí vận hành tăng khi mở rộng self-service.
9. Phân chia trách nhiệm giữa application team, platform team, SRE/DBA/nhóm dữ liệu và provider.
10. Đo coverage, self-service completion, thời gian thay đổi, tỷ lệ thất bại, sự cố, chi phí và hiệu quả thu hồi để ra quyết định cải tiến IDP.

## 1. Tại sao vòng đời quan trọng hơn một nút Create?

Một nhóm phát triển tạo database dev trong năm phút qua portal là một trải nghiệm tốt — **nhưng chỉ là điểm bắt đầu**.

Sau vài tháng, tình huống có thể thay đổi:

- Dữ liệu tăng làm storage gần đầy và cần tăng dung lượng.
- Số connection tăng, query chậm hoặc tài nguyên compute không đủ.
- Một phiên bản engine sắp hết hỗ trợ và cần nâng cấp.
- Credential của workload phải được rotate sau thay đổi nhân sự hoặc cảnh báo bảo mật.
- Một service khác cần được bind với quyền đọc giới hạn.
- Đội ứng dụng muốn chuyển từ dev sang production với backup, restore và on-call khác nhau.
- Tài nguyên dev không còn dùng, nhưng backup, bucket objects và IAM roles vẫn phát sinh chi phí.
- App bị xóa nhưng service catalog vẫn ghi dependency, khiến không biết resource có thể xóa không.
- Workflow delete timeout khi provider đã bắt đầu thực hiện, dẫn đến trạng thái mập mờ.
- Một database production bị xóa nhầm dù còn dữ liệu cần lưu theo quy định.

Nếu IDP chỉ tự động hóa Create, những thay đổi này quay lại ticket thủ công, script tùy biến hoặc thao tác trực tiếp trên console. Golden path không còn là lộ trình chuẩn sau khi tài nguyên được cấp.

**Luận điểm:** Một offering dịch vụ phụ trợ chỉ thực sự trưởng thành khi đội ứng dụng có đường được hỗ trợ cho cả **Create → Use → Change → Recover → Retire**, với chính sách và người chịu trách nhiệm rõ ràng.

### 1.1. Hai đối tượng có vòng đời khác nhau

| Đối tượng | Ví dụ | Vòng đời |
| --- | --- | --- |
| **Service instance** | PostgreSQL orders-dev, Redis cache-dev, queue email-jobs, bucket invoices-dev | Provision, ready, scale/update, degrade, restore, decommission |
| **Service binding** | order-api được connect DB, email-worker được consume queue | Request, grant, ready, rotate/modify, revoke |

Xóa binding không nhất thiết là xóa resource. Xóa resource phải xem xét **mọi binding và consumer còn phụ thuộc**, retention và dữ liệu thực tế. Tách hai đối tượng giúp một database phục vụ nhiều application với quyền khác nhau và có thể thu hồi từng consumer an toàn.

### 1.2. Vòng đời theo góc nhìn sản phẩm

| Giai đoạn | Người dùng muốn làm | Cam kết IDP cần diễn đạt |
| --- | --- | --- |
| Khám phá | Chọn dịch vụ phù hợp | Offering, scope, tier, giới hạn, chi phí |
| Tạo mới | Nhận tài nguyên dùng được | Quyền, quota, workflow, READY verification |
| Gắn vào ứng dụng | Kết nối an toàn | Identity, secret ref, network, ACL/binding |
| Sử dụng | Chạy workload ổn định | Observability, SLO, support route |
| Thay đổi | Tăng/giảm size, throughput, retention | Eligibility, kế hoạch, downtime, cost, rollback |
| Bảo trì | Rotate, patch, upgrade, migrate | Version, thông báo, kiểm thử, cửa sổ bảo trì |
| Phục hồi | Xử lý sự cố, restore dữ liệu | Backup policy, RPO/RTO theo tier, drills |
| Thu hồi | Ngừng dùng và không còn bị tính phí | Dependency check, retention, revoke, audit |
| Kết thúc | Bảo toàn hoặc xóa dữ liệu theo chính sách | Deletion proof và record retention phù hợp |

Không phải mọi gói đều hỗ trợ mọi hành động bằng self-service. Ví dụ database production có thể cho phép xem trạng thái và mở yêu cầu restore, nhưng thao tác restore cần phê duyệt và DBA/SRE hỗ trợ.

## 2. Những khái niệm cần phân biệt

### 2.1. Offering, instance, consumer và owner

- **Capability:** loại khả năng, chẳng hạn lưu dữ liệu quan hệ hoặc xử lý tác vụ nền.
- **Offering/package:** hợp đồng có scope và mức hỗ trợ, ví dụ PostgreSQL Dev Standard.
- **Instance:** tài nguyên cụ thể được cấp từ offering, có ID, owner, region, size, state.
- **Consumer:** workload hoặc ứng dụng sử dụng instance.
- **Binding:** quyền, identity và kết nối giữa consumer với instance.
- **Owner:** bên chịu trách nhiệm vòng đời, chi phí và quyết định về dữ liệu.
- **Provider:** hệ thống thực thi database, cache, queue hoặc object storage.
- **Operator/controller:** thành phần thực hiện hoặc đối chiếu desired state khi có.

Một instance có thể tồn tại lâu hơn application tạo ra nó. Ngược lại, một ứng dụng có thể chuyển kết nối từ database cũ sang database mới mà giữ hai instance cùng tồn tại trong giai đoạn migration.

### 2.2. Desired state và actual state

**Desired state:** trạng thái mong muốn và đã được phê duyệt, ví dụ database size medium, vùng dev A, encrypted, TTL 14 ngày.

**Actual state:** tình trạng thực do provider báo, ví dụ size small, storage 80%, backup đang chạy hoặc resource đã bị xóa.

**Observed state:** điều IDP có thể xác minh từ provider, IAM, network, backup và monitoring. Observed state có thể bị trễ hoặc thiếu dữ liệu.

Khi ba lớp khác nhau, IDP cần cơ chế reconciliation và cách thông báo thay vì coi mọi thay đổi là đồng bộ tức thời.

### 2.3. Trạng thái workflow khác sức khỏe dữ liệu

Một request tăng storage có thể ở trạng thái **UPDATING**, trong khi database vẫn **SERVING** kết nối ứng dụng. Một request restore đã hoàn tất kỹ thuật nhưng dữ liệu chưa được application owner xác minh có thể **NOT VERIFIED** về mặt nghiệp vụ.

Cần tách:

1. **Operation status:** request nào đang chạy và kết quả gì.
2. **Resource lifecycle:** resource đang provision, ready, updating, deleting hay deleted.
3. **Health status:** healthy, degraded, unavailable, unknown.
4. **Data safety status:** backup/retention/restore verification và ràng buộc bảo toàn dữ liệu.

Không gộp mọi thứ vào một cột boolean active/false.

## 3. Kiến trúc tham chiếu cho vòng đời dịch vụ phụ trợ

IDP nên điều phối các công cụ đáng tin đã có như IaC, cloud provider, Kubernetes operators, IAM, secret manager, service catalog, backup và observability. Không cần tự tạo database engine hoặc thay thế controller chuyên trách.

~~~mermaid
flowchart TB
    Dev["Developer / Application owner"] --> UI["Portal / Template / CLI"]
    UI --> API["IDP API: authn, authz, policy, offering"]
    API --> Workflow["Lifecycle workflow + durable state"]
    Workflow --> IaC["IaC / Operators / Provider API"]
    IaC --> Resources["DB / Cache / Queue / Object Storage"]
    Workflow --> Binding["Identity + Network + Service Binding"]
    Workflow --> Catalog["Catalog / Ownership / Dependencies"]
    Workflow --> Backup["Backup / Restore / Data Policy"]
    Workflow --> Observe["Observability / Audit / Cost"]
    IaC --> Reconcile["Actual state observation"]
    Resources --> Reconcile
    Reconcile --> Workflow
    API --> Status["Operation status + actionable errors"]
    Status --> Dev
~~~

### 3.1. Ranh giới trách nhiệm

| Lớp | Trách nhiệm | Không tự động đảm bảo |
| --- | --- | --- |
| Portal/CLI | Hướng dẫn chọn gói và hành động | Bảo mật nếu server không kiểm tra |
| IDP API | Quyền, input, quota, policy, idempotency, audit | Provider đã hoàn tất ngay khi trả HTTP 202 |
| Workflow/controller | Điều phối, retry, durable state, reconcile | Database query nghiệp vụ chính xác |
| Provider/operator | Resource state và thao tác chuyên trách | Application binding đúng |
| Identity/binding | Workload truy cập với quyền được phép | App xử lý transaction/duplicate chính xác |
| Backup/restore | Bản sao và thao tác khôi phục theo tier | Đã đạt RPO/RTO nếu chưa diễn tập |
| Catalog | Owner, offering, resource/dependency refs | Mọi metadata luôn cập nhật nếu thiếu reconcile |
| Monitoring/FinOps | Metrics, audit, usage/cost | Tự tối ưu hóa mọi workload |

### 3.2. Đừng nhân đôi nguồn sự thật

- Thực trạng resource nên được xác minh từ provider.
- Desired config nên có một nguồn được xác định rõ; có thể là IaC/GitOps hoặc state store của controller, tùy kiến trúc.
- Ownership nên từ registry/catalog đáng tin.
- Secret value nằm trong secret manager, IDP chỉ lưu reference.
- Request audit nằm trong hệ thống logging/audit phù hợp.
- Billing/usage lấy từ nguồn cloud/FinOps.

Nếu người dùng thay đổi resource qua cloud console mà IDP không biết, có thể xảy ra **drift**. Cần chính sách: cấm thay đổi ngoài luồng, import có kiểm soát hoặc phát hiện và yêu cầu review; không âm thầm ghi đè khi có rủi ro mất dữ liệu.

## 4. State machine có khả năng xử lý sự cố

Quản lý vòng đời tốt cần state machine rõ và **transition có điều kiện**. Đây là một ví dụ ở cấp resource, không phải quy định cho mọi provider.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED: Scope / policy denied
    VALIDATING --> PROVISIONING: Authorized
    PROVISIONING --> BINDING: Provider created
    PROVISIONING --> FAILED: Provision error
    BINDING --> READY: Access and checks pass
    BINDING --> FAILED: Binding error
    FAILED --> RECONCILING: Safe retry / investigation
    RECONCILING --> PROVISIONING: Resource not yet created
    RECONCILING --> BINDING: Resource exists, binding pending
    READY --> UPDATING: Resize / rotate / upgrade
    UPDATING --> READY: Verified change
    UPDATING --> DEGRADED: Partial failure
    READY --> DEGRADED: Incident
    DEGRADED --> RECOVERING: Repair / restore
    RECOVERING --> READY: Health and data verified
    RECOVERING --> DEGRADED: Recovery not complete
    READY --> DECOMMISSION_PENDING: Authorized retirement
    DEGRADED --> DECOMMISSION_PENDING: Authorized retirement
    DECOMMISSION_PENDING --> DELETING: Retention / dependency checks pass
    DELETING --> DELETED: Provider and access cleanup verified
    DELETING --> DELETE_BLOCKED: Policy / partial failure
    DELETE_BLOCKED --> DELETING: Reconcile / approval
    DELETED --> [*]
~~~

### 4.1. Nguyên tắc chuyển trạng thái

1. **Mỗi thao tác có operation ID riêng**, không ghi đè lịch sử thao tác trước.
2. **Chuyển trạng thái phải có precondition**, ví dụ không resize khi restore đang chạy nếu provider không hỗ trợ.
3. **Tài nguyên có dữ liệu phải được bảo vệ**, không xóa khi workflow tạo mới lỗi ở bước khác.
4. **Timeout không đồng nghĩa thao tác thất bại hoàn toàn**; cần đọc lại actual state.
5. **READY phải có tiêu chí xác minh**, không chỉ provider ghi available.
6. **Policy có thể thay đổi giữa request và thực thi**; cần quy tắc revalidation.
7. **Không có retry vô hạn**; giới hạn số lần thử, backoff và escalation.
8. **Audit từng transition** gồm actor, quyền, phiên bản policy và kết quả.

### 4.2. Trạng thái của instance và operation nên được xem riêng

| Operation | Instance state | Ý nghĩa |
| --- | --- | --- |
| Scale request PENDING | READY | App vẫn hoạt động, yêu cầu chưa thực hiện |
| Scale RUNNING | UPDATING hoặc READY | Thay đổi có thể online tùy provider |
| Scale FAILED | READY / DEGRADED | Resource có thể vẫn phục vụ size cũ |
| Restore RUNNING | RECOVERING | Phục hồi không đồng nghĩa đang phục vụ |
| Delete PENDING_APPROVAL | READY | Resource chưa được phép xóa |
| Delete FAILED | DELETE_BLOCKED | Cần inventory và xử lý an toàn |
| Backup FAILED | READY / DEGRADED | App có thể đang chạy nhưng data-protection posture xấu đi |

Nếu báo “resource FAILED” cho mọi lỗi update, người dùng có thể hiểu ứng dụng đã ngừng chạy trong khi thực tế phiên bản cũ vẫn phục vụ.

## 5. Contract của một hành trình self-service

Một offering cần công bố **hành động được hỗ trợ**, không chỉ đầu vào cho Create.

| Action | Đối tượng | Cần cung cấp | Điều kiện hoàn tất | Có thể cần approval |
| --- | --- | --- | --- | --- |
| Create | Instance mới | Offering, team, môi trường, preset, dữ liệu | Resource READY, binding/metadata theo contract | Production hoặc vượt quota |
| Get status | Instance/operation | ID thuộc quyền | Trạng thái và nguồn xác minh rõ | Không, nhưng cần quyền xem |
| Bind | Consumer + instance | Identity, permission profile | Consumer được phép kết nối | Cross-team/data access |
| Resize | Instance | Target size/throughput | Provider đúng size, app health được kiểm tra | Vượt quota hoặc rủi ro gián đoạn |
| Rotate | Binding/credential | Scope/version | App dùng credential mới, credential cũ được xử lý | Quyền nhạy cảm |
| Upgrade | Engine/instance | Target version, plan | Version mới, kiểm thử tương thích, rollback/runbook | Production hoặc breaking change |
| Backup/restore | Data instance | Recovery point, destination | Restore/validation theo tier | Có dữ liệu production/nhạy cảm |
| Unbind | Binding | Consumer, resource | Quyền đã thu hồi trong semantics thực tế | Khi nhiều consumer cùng phụ thuộc |
| Delete | Instance | Lý do, xác nhận owner/data | Resource/permission/billing cleanup kiểm chứng | Production, retention, legal hold |
| Extend TTL | Instance | New expiry, reason | Expiration policy cập nhật | Vượt hạn mức |

Không phải mọi action đều tự động ngay. Ví dụ restore database production có thể **assisted**, nhưng user vẫn cần một đường chuẩn để yêu cầu, theo dõi và nhận kết quả.

### 5.1. Điều kiện READY sau Create

Với PostgreSQL Dev Standard, READY có thể yêu cầu:

- Instance đã tạo đúng engine/version và size.
- Network private và TLS theo policy.
- App identity/grants và secret reference được gắn.
- Kết nối thử với quyền app (không dùng admin).
- Resource có owner, cost allocation, monitoring và backup policy theo tier.
- Người dùng nhận instance ID, status URL, binding refs, docs và support route.

Với queue, READY cần queue tồn tại và quyền publish/consume đúng profile; không cam kết handler nghiệp vụ thực thi exactly-once. Với cache, READY không cam kết dữ liệu luôn được giữ qua eviction. Với bucket, READY cần policy private và scoped access, không cam kết file upload là an toàn nếu app không kiểm tra nội dung.

## 6. Thiết kế API bất đồng bộ và idempotency

Create, scale, restore hoặc delete có thể mất nhiều phút. Không nên giữ một HTTP connection dài rồi dùng timeout của client để suy luận thành công/thất bại.

### 6.1. Yêu cầu tạo instance

~~~http
POST /v1/service-instances
Idempotency-Key: team-orders-db-dev-2026-001
Content-Type: application/json
Authorization: Bearer <trusted-user-token>

{
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "dataClassification": "synthetic",
  "sizePreset": "small",
  "expirationDays": 14
}
~~~

Đây là API minh họa. IDP phải kiểm tra ownerTeam/entitlement từ nguồn đáng tin, không chỉ dựa vào client.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-601
Content-Type: application/json

{
  "operationId": "op-601",
  "state": "PENDING",
  "targetResourceId": "db-orders-dev-01",
  "statusUrl": "/v1/operations/op-601"
}
~~~

**202 Accepted không phải resource READY.** Điều quan trọng là người dùng có thể theo dõi, nhận remediation và lấy kết quả cuối.

### 6.2. Idempotency key và resource version

Một request retry cùng idempotency key và cùng nội dung hợp lệ **không được tạo thêm database**. IDP cần:

- Gắn key với actor/owner/operation/scope trong thời hạn hợp đồng.
- Phát hiện dùng lại key cho payload khác.
- Lưu mapping request ↔ operation ↔ resource.
- Kiểm tra actual state trước khi retry provider.
- Không tái sử dụng idempotency key Create cho một Scale hoặc Delete không liên quan.
- Có concurrency control: một số thao tác không được chạy cùng lúc trên cùng resource.

Khi người dùng đổi size, còn cần một dạng **optimistic concurrency control** hoặc resource version để tránh hai request độc lập ghi đè nhau.

Ví dụ: team A yêu cầu small → medium; cùng lúc automation khác yêu cầu small → large. Nếu không có precondition, kết quả cuối và hóa đơn có thể trái ý định.

### 6.3. Yêu cầu resize với điều kiện phiên bản

~~~http
POST /v1/service-instances/db-orders-dev-01/resize
Idempotency-Key: resize-orders-db-medium-003
If-Match: "resource-version-17"
Content-Type: application/json

{
  "targetSizePreset": "medium",
  "reason": "Tăng lưu lượng kiểm thử",
  "changeWindow": "approved-dev-window"
}
~~~

Header If-Match chỉ là **một cách thiết kế** để tránh thay đổi trên version cũ. Hệ thống có thể dùng expectedVersion trong body hoặc cơ chế lock khác; cần định nghĩa rõ xử lý conflict và cách đọc lại state mới.

### 6.4. Trạng thái operation có điều kiện

~~~json
{
  "operationId": "op-621",
  "resourceId": "db-orders-dev-01",
  "type": "RESIZE",
  "state": "RUNNING",
  "requestedBy": "team-orders",
  "requestedTarget": { "sizePreset": "medium" },
  "currentObserved": { "sizePreset": "small" },
  "progress": {
    "step": "provider-resize",
    "providerAccepted": true,
    "verified": false
  },
  "documentationUrl": "https://docs.example.org/ops/database-resize",
  "supportRoute": "platform-data-help"
}
~~~

Không tuyên bố đã resize thành công chỉ vì API provider nhận request. Cần quan sát resource đã đạt size/health mong đợi và ghi điều kiện hoàn tất.

### 6.5. Lỗi có hướng xử lý, không có secret

~~~json
{
  "operationId": "op-621",
  "resourceId": "db-orders-dev-01",
  "type": "RESIZE",
  "state": "FAILED",
  "failure": {
    "code": "RESIZE_LIMIT_EXCEEDED",
    "category": "POLICY_OR_QUOTA",
    "retryable": false,
    "message": "Target vuot quota da duoc phe duyet",
    "remediation": "Chon preset nho hon hoac gui yeu cau nang quota"
  },
  "observedResourceState": "READY",
  "cleanupRequired": false
}
~~~

Không trả nội dung stack trace nhạy cảm hoặc credential trong error payload. **Policy denial**, **provider capacity unavailable**, **concurrency conflict** và **workflow bug** là các nhóm lỗi khác nhau, cần cách xử lý khác nhau.

## 7. Quản lý đồng thời nhiều thay đổi trên một tài nguyên

Khi một resource được nhiều automation hoặc team quản lý, cần tránh thao tác xung đột.

### 7.1. Những thao tác có thể xung đột

| Thao tác A | Thao tác B | Rủi ro |
| --- | --- | --- |
| Resize | Delete | Resize tiếp một resource đang được xóa |
| Restore | Schema migration | Dữ liệu mới bị ghi lên hoặc schema lệch |
| Credential rotate | App deployment | App lấy secret version không còn hợp lệ |
| Engine upgrade | Backup configuration change | Cửa sổ phục hồi không tương thích |
| Bucket lifecycle change | Data retention hold | Xóa sớm dữ liệu phải giữ |
| Queue retention change | Consumer replay | Không còn đủ sự kiện để replay |
| Resource owner transfer | Revoke old IAM | Gián đoạn consumer hoặc giữ quyền dư |

Một phương pháp là **serialize những thao tác không thể chạy đồng thời** theo resource, dùng expected version và operation lock có TTL/recovery. Nhưng không nên khóa vô thời hạn khi worker crash. Durable workflow phải có đường recover lock theo chính sách.

### 7.2. Intent khác reconciliation

Khi người dùng chọn medium, IDP lưu **desired size=medium** sau khi qua policy. Provider có thể mất một lúc mới báo medium. Reconciler kiểm tra và tiếp tục, thay vì user phải gửi nhiều yêu cầu.

Nếu provider đã lên medium nhưng telemetry IDP vẫn báo small, cần xử lý **stale observation** và cập nhật trạng thái trước khi retry. Retry không phải giải pháp luôn đúng.

### 7.3. Manual changes và drift

Nếu một engineer đổi instance size trên cloud console mà không cập nhật desired state, IDP có các lựa chọn chính sách:

- **Prevent:** dùng IAM ngăn thay đổi ngoài đường chuẩn khi có thể.
- **Detect and alert:** so desired và actual, yêu cầu review.
- **Reconcile back:** đưa về desired nếu an toàn và được phép.
- **Import/adopt:** cập nhật desired sau khi có phê duyệt và chứng cứ.

Đối với dữ liệu production, **tự động reconcile bằng cách xóa/recreate** có thể cực kỳ nguy hiểm. Không xem mọi loại drift đều có thể được sửa như thay label.

## 8. Mô hình scale và resize theo nhu cầu

Thay đổi dung lượng có thể là:

- **Vertical scaling:** tăng/giảm CPU, RAM, size của instance/node.
- **Horizontal scaling:** thêm replica, shard, partition hoặc worker để phân bố tải.
- **Storage scaling:** tăng dung lượng, thay tier hoặc throughput/IOPS.
- **Elastic/autoscaling:** tự điều chỉnh dựa trên signal trong phạm vi policy.
- **Application-level scaling:** điều chỉnh connection pools, consumer concurrency, batching hoặc caching trước khi tăng resource.

Không phải mọi dịch vụ hỗ trợ scale down, scale up hoặc thay đổi online giống nhau. Một số provider chỉ cho tăng storage; giảm storage có thể yêu cầu tạo instance mới và migrate dữ liệu.

### 8.1. Câu hỏi trước khi scale

1. Bottleneck thực sự ở compute, memory, IOPS, storage, network hay ứng dụng?
2. Có baseline và metrics nào chứng minh nhu cầu?
3. Target size có trong quota/budget và offering không?
4. Thay đổi có gây downtime, failover, eviction, lag hay mất session không?
5. Provider hỗ trợ online resize hay yêu cầu maintenance?
6. Có backup/restore point và khả năng rollback phù hợp không?
7. Việc giảm size có gây cạn capacity khi workload tăng trở lại không?
8. Có khả năng thay đổi khác rẻ/ít rủi ro hơn như index, query tuning, backpressure hoặc TTL không?
9. Sau thay đổi, ai xác minh app thực sự tốt hơn?
10. Chi phí chạy lâu dài thay đổi ra sao và ai chịu trách nhiệm?

### 8.2. Phân biệt kỹ thuật và outcome

| Câu hỏi kỹ thuật | Câu hỏi sản phẩm |
| --- | --- |
| Provider báo instance lên 4 vCPU? | p75 truy vấn/response của ứng dụng đã cải thiện? |
| Queue có thêm partition? | Consumer lag và thời gian xử lý job có giảm? |
| Cache tăng bộ nhớ? | Hit rate có tốt hơn mà không tăng chi phí vô ích? |
| Bucket chuyển storage class? | Dữ liệu vẫn truy cập đúng khi cần, retrieval cost có phù hợp? |

Resize success nên có **hai lớp nghiệm thu**: trạng thái provider/guardrail đạt và tác động ứng dụng trong phạm vi dự kiến. IDP không nhất thiết cam kết mọi truy vấn sẽ nhanh hơn, nhưng phải hỗ trợ quan sát để người dùng đánh giá.

## 9. Database: thay đổi compute, storage và topology

Database là loại resource stateful có rủi ro thay đổi cao. Tăng dung lượng phải xem **dữ liệu và khả năng phục hồi**, không chỉ chọn size mới.

### 9.1. Các biến có thể điều chỉnh

| Thay đổi | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Tăng CPU/RAM | Năng lực xử lý query, cache memory | Restart/failover/cost tùy provider |
| Tăng storage | Thêm không gian dữ liệu | Có thể không giảm lại được; IOPS/billing thay đổi |
| Thay storage tier/IOPS | Hiệu năng lưu trữ | Mức chi phí, maintenance, giới hạn provider |
| Tăng read replicas | Chia tải đọc | Replica lag, read-after-write consistency |
| Đổi connection pool | Giảm quá tải connection | Sai cấu hình có thể tăng timeout |
| Partition/shard | Phân bố data/throughput | Complexity, key/transaction, migration |
| Engine upgrade | Bảo mật/tính năng và EOL | Schema/driver/extension compatibility |
| HA topology | Giảm một số dạng gián đoạn | Chi phí, failover và replication semantics |

### 9.2. Storage gần đầy không phải lúc nào chỉ cần tăng GB

Cần xem:

- Transaction log, temp files, indexes và dữ liệu thật tăng như thế nào.
- Tốc độ tăng dự kiến đến mốc storage limit.
- Dữ liệu có TTL/archival hoặc partition retention không.
- Storage/IOPS provider có coupling làm thay đổi performance hay không.
- Backup retention và snapshot storage có tăng không.
- Đã có quy trình khôi phục trước thao tác có rủi ro chưa.

Một dashboard tốt có **capacity forecast**, mức dùng, tốc độ tăng và hướng hành động, không chỉ một nút “Increase size” thiếu dữ liệu.

### 9.3. Scale down và migration

Giả sử database có volume 500 GiB nhưng dữ liệu thực chỉ 80 GiB. Provider có thể không hỗ trợ giảm volume trực tiếp. Một giải pháp có thể là:

1. Tạo instance mới có dung lượng phù hợp.
2. Xác nhận backup/restore hoặc logical migration path.
3. Đồng bộ dữ liệu, kiểm tra schema và consistency.
4. Chuyển connection/binding có kiểm soát.
5. Đo performance và xử lý rollback.
6. Giữ instance cũ theo retention/cutover plan rồi mới xóa.

Không hiển thị **Scale down** như một thao tác in-place nếu provider thực chất yêu cầu migration phức tạp.

### 9.4. Quyết định resize database theo dữ liệu

Một kế hoạch thay đổi production nên có:

- Owner của dữ liệu và người có quyền phê duyệt.
- Baseline storage, CPU, connection, latency và error.
- Trạng thái backup và điểm có thể phục hồi.
- Cửa sổ bảo trì, kỳ vọng gián đoạn/connection reset.
- Plan A, trigger rollback hoặc failover, khả năng rollback thực tế.
- Smoke test qua application identity và workflow nghiệp vụ liên quan.
- Quan sát sau thay đổi, người trực sự cố và communications.

**Không hứa zero-downtime** nếu provider, engine, schema migration và ứng dụng chưa được kiểm chứng trên workload tương ứng.

## 10. Cache: scale với eviction và tính đúng đắn dữ liệu

Cache thường có thể mở rộng bằng node, memory hoặc shard, nhưng thay đổi topology có thể dẫn đến eviction, rehashing, cache misses và đột biến tải vào database nguồn.

### 10.1. Những tín hiệu nên đo

- Memory used/free, eviction rate và key count.
- Hit/miss rate theo workload.
- Read/write latency và error rate.
- CPU/network/connection saturation.
- Hot keys hoặc key distribution skew.
- Thời gian phục hồi warm-up sau restart/scale.
- Load lên database nguồn khi cache miss tăng.

### 10.2. Thay đổi dung lượng có thể làm nguồn dữ liệu chịu tải

Ví dụ cache node bị thay hoặc reshard. Một phần key bị evict khiến mọi consumer cùng đọc lại database:

- Latency app tăng dù cache backend vẫn “healthy”.
- Database connection pool tăng đột ngột.
- Retry không giới hạn có thể tạo stampede.
- Những giá trị stale hoặc invalidation race trở nên rõ hơn.

Nên kết hợp sizing với fallback, TTL jitter, backpressure, request coalescing và giới hạn concurrency khi phù hợp. Những điều này thường là **trách nhiệm ứng dụng**; nền tảng nên cung cấp hướng dẫn và metrics chứ không hứa tự sửa logic cache.

### 10.3. Quy tắc cho scale down cache

Nếu bộ nhớ giảm, phải chấp nhận hoặc kiểm soát eviction và ảnh hưởng tới source system. Nếu cache được dùng như nơi giữ state quan trọng, hãy đánh giá lại **sự phù hợp của offering** thay vì coi đây là một cache thông thường.

## 11. Queue và event stream: dung lượng gồm cả xử lý và retention

Queue có thể đầy không vì broker thiếu CPU mà vì consumer xử lý chậm hoặc downstream lỗi.

### 11.1. Những chiều capacity

| Chiều | Work Queue | Event Stream |
| --- | --- | --- |
| Producers | Send/publish rate | Ingest rate |
| Consumers | Worker concurrency và ack rate | Consumer groups, partition assignments |
| Backlog | Depth, oldest message age | Consumer lag, retention window |
| Storage | Message retention và DLQ | Partition log, compaction/retention |
| Ordering | Message group/queue semantics | Partition ordering |
| Scaling | Workers, queue quota hoặc broker tier | Partitions, brokers, throughput |
| Risk | Retry storm, poison message, duplicate | Rebalance, hot partition, replay load |

### 11.2. Thêm worker chưa chắc tăng throughput

Nếu mỗi worker gọi một downstream API có rate limit, thêm 10 worker có thể chỉ tăng lỗi 429 và retry. IDP nên hiển thị capacity/lag và giới hạn hữu ích, nhưng application team cần kiểm tra idempotency, batching và backpressure.

### 11.3. Tăng partition có thể thay đổi ordering assumptions

Trong một số event streaming platform, tăng số partition làm thay đổi mapping của key, consumer assignment hoặc thứ tự tương đối giữa một số sự kiện khi producer partitioning đổi. Cần đánh giá theo công nghệ thực tế và hợp đồng ordering đã công bố. Không quảng cáo “tăng partitions không ảnh hưởng ứng dụng” nếu chưa kiểm chứng.

### 11.4. Giảm retention là thay đổi dữ liệu

Rút message retention từ bảy ngày xuống một ngày có thể:

- Làm mất cơ hội replay khi consumer ngừng trong nhiều ngày.
- Thay đổi đường khôi phục sau incident.
- Giảm chi phí lưu trữ.
- Tác động nghĩa vụ kiểm toán hoặc dữ liệu.

Vì vậy **thay đổi retention** cần policy/data owner review tương tự các hành động quản lý dữ liệu, không chỉ là cost optimization.

## 12. Object storage: scale chủ yếu qua usage, policy và lifecycle

Object storage thường không đòi “resize bucket” theo cách tăng vCPU của database. Những quyết định về vòng đời thường liên quan tới:

- Storage class, replication, region và access patterns.
- Request rate, throughput, multipart uploads và egress.
- Retention, versioning, lifecycle tiering và xóa dữ liệu.
- Bucket policy/IAM, presigned URL và ownership.
- Object size, namespace/key distribution, chi phí retrieval.
- Data classification, encryption và key management.

### 12.1. Chuyển storage class cần xem tổng chi phí

Một storage class có đơn giá lưu GB thấp hơn có thể có chi phí retrieval cao, thời gian truy xuất lâu hoặc yêu cầu giữ tối thiểu. Không chuyển dữ liệu truy cập thường xuyên sang archive tier chỉ vì storage price thấp.

Một offering nên nêu điều kiện:

| Workload | Lựa chọn có thể phù hợp | Cần kiểm tra |
| --- | --- | --- |
| Ảnh sản phẩm truy cập thường xuyên | Class tối ưu truy cập thường xuyên | Latency, request, egress |
| Báo cáo tải theo tháng | Tier ít truy cập hơn khi phù hợp | Retrieval và restore wait |
| Artefact CI tạm | TTL/lifecycle cleanup | Không còn consumer và data retention |
| Tài liệu lưu theo quy định | Retention/hold phù hợp | Legal hold, quyền xóa, encryption |

Không biến việc thay storage class thành thao tác thay đổi dữ liệu âm thầm khi có tác động retrieval semantics.

### 12.2. Versioning và xóa cần hiểu đúng

Khi versioning bật, xóa một object có thể tạo delete marker nhưng các version cũ vẫn tồn tại và phát sinh chi phí. Retention/legal hold có thể ngăn xóa version. Lifecycle rule cũng cần bảo đảm không trái nghĩa vụ dữ liệu.

Một nút **Empty bucket** phải có mô tả chính xác, quyền bảo vệ cao và cơ chế xác minh. Không dùng nó làm cleanup mặc định cho production.

## 13. Backup và restore là các hành trình vòng đời độc lập

Backup là **cơ chế bảo vệ**; restore là **quá trình chứng minh có thể quay về trạng thái sử dụng được**. Một instance có backup bật nhưng chưa diễn tập restore chưa chứng minh RTO hoặc RPO.

### 13.1. Khái niệm

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa được chấp nhận tính bằng thời gian so với thời điểm sự cố.
- **RTO (Recovery Time Objective):** mục tiêu thời gian phục hồi dịch vụ sau gián đoạn.
- **Snapshot:** bản chụp trạng thái vào một thời điểm, với nhất quán tùy phương pháp.
- **PITR:** khả năng khôi phục tới một thời điểm trong khoảng được hỗ trợ.
- **Replica:** bản sao dùng cho availability/read scale; **không tự thay thế backup**.
- **Restore validation:** kiểm chứng dữ liệu, quyền, kết nối và ứng dụng sau phục hồi.

Mọi giá trị RPO/RTO phải gắn với offering/tier, phạm vi và bằng chứng kiểm thử; không suy ra từ marketing của provider.

### 13.2. Quy trình restore có kiểm soát

~~~mermaid
flowchart TD
    A["Yêu cầu restore + incident/change ID"] --> B["Xác thực quyền và data policy"]
    B --> C["Chọn recovery point / target"]
    C --> D["Xác minh backup khả dụng + rủi ro overwrite"]
    D --> E["Chấp thuận / maintenance window khi cần"]
    E --> F["Restore vào target phù hợp"]
    F --> G["Kiểm tra dữ liệu + schema + quyền + network"]
    G --> H{"Application owner xác nhận?"}
    H -->|Có| I["Cập nhật binding/cutover + audit"]
    H -->|Không| J["Giữ cách ly, điều tra và xử lý"]
~~~

Ưu tiên restore sang **instance mới để xác minh** khi phù hợp, thay vì ghi đè resource đang phục vụ mà chưa đánh giá khả năng rollback.

### 13.3. Không tự động hóa xóa sau restore

Một database cũ có thể vẫn cần để đối chiếu hoặc rollback sau cutover. Quy trình phải:

1. Xác định dữ liệu và consumer còn phụ thuộc.
2. Bảo vệ resource cũ trong cửa sổ được duyệt.
3. Xác minh consistency/schema/application behavior ở resource mới.
4. Có quyết định rõ từ data owner.
5. Chỉ deprovision theo retention, nghĩa vụ và thủ tục phù hợp.

### 13.4. Đặc điểm backup theo loại dịch vụ

| Dịch vụ | Khả năng bảo vệ cần làm rõ |
| --- | --- |
| Database | Snapshot, transaction logs, PITR khi hỗ trợ, restore drill |
| Cache | Có thể là dữ liệu tái tạo; persistence và recovery tùy tier |
| Queue/stream | Retention/replay, DLQ và consumer offsets; không tự là backup nghiệp vụ |
| Object storage | Versioning, replication, lifecycle và backup/hold theo data policy |

Không định nghĩa một checklist backup chung rồi khẳng định nó đủ cho mọi loại state.

## 14. Upgrade engine và migration: vòng đời không chỉ có resize

Một dịch vụ phụ trợ có thể hết hỗ trợ engine version hoặc provider thay đổi API/protocol. Việc nâng cấp có thể làm ứng dụng lỗi dù resource vẫn ở trạng thái healthy.

### 14.1. Những lớp version cần quản lý

| Version | Ví dụ | Phạm vi tác động |
| --- | --- | --- |
| Offering contract | PostgreSQL Dev v1 → v2 | Scope, API, defaults, support |
| Provider adapter / IaC module | Terraform module hoặc operator mới | Provisioning, reconciliation |
| Resource engine | PostgreSQL/Redis/broker version | Protocol, schema, driver, extension |
| Client/SDK | Driver hoặc app integration | TLS, retry, auth, serialization |
| Data/schema | DB schema, message schema, object format | Compatibility và migration |
| Policy bundle | IAM, encryption, quota, retention | Quyền, công suất và compliance |

### 14.2. Checklist thay đổi version

- Lý do: bảo mật, EOL, performance hay tính năng?
- Version nguồn/đích có được hỗ trợ và kiểm thử?
- Có thay đổi phá tương thích về schema, API, protocol hoặc SQL?
- Workload/consumer nào đang phụ thuộc và owner ở đâu?
- Có backup/restore hoặc data export path trước nâng cấp?
- Upgrade online hay đòi maintenance?
- Có thể rollback thực sự hay phải restore sang phiên bản cũ?
- Credential, certificate, IAM và endpoint có thay đổi?
- Đã có integration tests theo runtime thực và kế hoạch canary/phased rollout?
- Support route, release note và deadline migration được công bố chưa?

### 14.3. Golden path cho migration

~~~mermaid
sequenceDiagram
    participant Owner as Application owner
    participant API as IDP lifecycle API
    participant P as Provider / IaC
    participant Test as Test + Monitor
    Owner->>API: Request upgrade target version
    API->>API: Scope, policy, dependency, preflight
    API-->>Owner: Plan + risk/downtime + approval
    Owner->>API: Approve / schedule
    API->>P: Backup / prepare / upgrade
    P-->>API: Provider state + version
    API->>Test: App binding and smoke checks
    alt Verified
      Test-->>API: PASS
      API-->>Owner: READY + version + changelog
    else Failed
      Test-->>API: FAIL + evidence
      API-->>Owner: DEGRADED / RECOVERY PLAN
    end
~~~

Không gọi rollback là an toàn nếu engine đã áp data format hoặc schema không thể hạ cấp. Cần mô tả **mức có thể hoàn nguyên** riêng cho mỗi loại thay đổi.

## 15. Rotation và thay đổi quyền trong vòng đời instance

Một database hoặc bucket có thể tồn tại nhiều năm; credentials, service bindings và team ownership thay đổi nhiều lần.

### 15.1. Vòng đời quyền

- Cấp identity riêng cho từng workload/environment.
- Gắn access profile đúng action/resource.
- Rotate secret/token/certificate theo chính sách.
- Xử lý token refresh và credential overlap khi cần.
- Revoke từng consumer khi retire hoặc chuyển owner.
- Đánh giá lại quyền khi data classification thay đổi.
- Kiểm tra drift giữa desired grants và actual provider ACL.
- Giữ audit của các thay đổi quyền.

### 15.2. Thay đổi quyền không đòi recreate resource

Ví dụ team-analytics không còn cần đọc reporting database:

1. Xác minh consumer và binding ID.
2. Thu hồi DB grants/IAM, credential entitlement và network access riêng nếu không ảnh hưởng consumer khác.
3. Kiểm tra token/session còn sống theo engine.
4. Chứng minh consumer không thể cấp kết nối mới theo quyền cũ sau khi revoke có hiệu lực.
5. Cập nhật catalog dependency graph và audit.
6. **Không xóa reporting database**, vì resource vẫn thuộc owner khác.

### 15.3. Rotation có thể gây gián đoạn nếu thiếu plan

Một DB client có connection pool lâu sống hoặc một queue consumer chưa hỗ trợ refresh có thể mất quyền sau khi đổi credential.

Thực hiện:

- Chuẩn bị credential mới và secret reference/version.
- Cập nhật app/runtime retrieval và kết nối thử.
- Cho khoảng overlap khi provider và security policy cho phép.
- Xử lý active sessions và failover/restart có kiểm soát.
- Thu hồi credential cũ, audit và giám sát auth failures.

Không hứa rotation zero-downtime chung cho mọi provider; cần kiểm thử với driver và workload thực.

## 16. Phát hiện tài nguyên không còn dùng trước khi thu hồi

Một resource ít hoạt động chưa chắc đã không cần thiết. Database phục vụ báo cáo tháng, hàng đợi dùng cho disaster recovery, bucket lưu hồ sơ theo quy định hoặc cache chỉ được gọi khi traffic tăng đột biến đều có thể ít request trong một khoảng thời gian.

Vì vậy cần phân biệt:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **Active** | Có consumer, trách nhiệm và hoạt động rõ | Giám sát và hỗ trợ theo tier |
| **Idle** | Ít/không có hoạt động trong cửa sổ đo | Liên hệ owner, xem usage và lịch nghiệp vụ |
| **Unused candidate** | Không có consumer/usage có thể xác nhận; cần review | Đánh giá retention, cost và dependency |
| **Expired** | Đến ngày TTL/expiration được công bố | Thông báo, gia hạn hoặc bắt đầu quy trình decommission |
| **Orphaned** | Không xác định được owner, source hoặc lifecycle | Khôi phục ownership, cô lập rủi ro, không xóa mù |
| **Decommission approved** | Đủ xác nhận owner/policy để thu hồi | Chuyển sang DECOMMISSION_PENDING |
| **Deleted** | Provider đã xác nhận tài nguyên và access liên quan được xử lý | Lưu audit và kiểm tra billing tồn dư |

### 16.1. Nguồn bằng chứng về sử dụng

- Service catalog: owner, application và dependency refs.
- Resource provider: state, số kết nối, request/traffic hoặc thông lượng.
- Access logs: binding/identity được sử dụng trong phạm vi đo.
- CI/CD và runtime: deployment nào đang tham chiếu endpoint/secret.
- Billing: resource vẫn phát sinh cost hay không.
- Backup/restore policy: có nghĩa vụ giữ hoặc mục đích DR không.
- Owner confirmation: lịch batch, thí nghiệm, mùa vụ hoặc thời điểm sử dụng tiếp.
- Governance: retention, legal hold và audit requirements.

**Không có traffic trong bảy ngày không phải bằng chứng đủ để xóa**. Cần xem đặc tính workload, khoảng quan sát, độ đầy đủ telemetry và nghĩa vụ dữ liệu.

### 16.2. Một bản ghi đề xuất thu hồi

~~~yaml
apiVersion: platform.example.org/v1
kind: DecommissionCandidate
metadata:
  id: retire-candidate-042
spec:
  resourceId: db-orders-dev-01
  resourceType: postgresql
  ownerTeam: team-orders
  environment: dev
  evidence:
    lastObservedConnection: "2026-11-10"
    runningApplicationConsumers: 0
    bindingsRecorded: 0
    costStillAccruing: true
  policy:
    expirationDate: "2026-12-10"
    dataClassification: synthetic
    retentionHold: false
  review:
    requiredOwnerConfirmation: true
    status: awaiting-owner
  proposal:
    action: decommission
    preserveBackupAccordingToTier: true
~~~

Đây là schema dạy học. Nếu metadata và inventory không đáng tin, trường bindingsRecorded bằng 0 **không chứng minh** resource không có consumers.

## 17. TTL và expiration: tự động hóa có điều kiện

TTL giúp tránh môi trường thử nghiệm, queue tạm hoặc resource preview tồn tại vô hạn. Nhưng TTL không phải chính sách xóa dữ liệu phổ quát.

### 17.1. TTL phù hợp khi nào?

- Resource dev/test có dữ liệu giả và phục hồi/tạo lại dễ.
- Preview environment theo nhánh hoặc pull request.
- Cache/queue phục vụ một chiến dịch thử ngắn hạn.
- Sandbox database có owner và thời hạn rõ.
- Môi trường đào tạo có quota/giới hạn chi phí.

### 17.2. TTL cần được công bố trong contract

| Trường | Ý nghĩa |
| --- | --- |
| CreatedAt | Mốc tạo resource |
| ExpiresAt | Thời điểm gói hết hạn theo chính sách |
| LastOwnerReview | Lần owner xác minh còn cần dùng |
| ExtensionPolicy | Ai được gia hạn, giới hạn thời lượng |
| NotificationSchedule | Những mốc gửi nhắc trước khi hết hạn |
| GracePeriod | Khoảng chờ có điều kiện trước khi xóa nếu có |
| DataRetention | Dữ liệu/backup phải giữ riêng bao lâu |
| DeleteProtection | Trường hợp không cho xóa tự động |
| CleanupOwner | Ai xử lý khi controller không xóa được |

Một gói dev có thể định nghĩa TTL mặc định 14 ngày; đây là **ví dụ**, không phải chuẩn chung. Mức chính xác cần được phê duyệt dựa trên nhu cầu, chi phí và policy dữ liệu.

### 17.3. Gia hạn không được biến thành đường vượt quota

Nếu team tự gia hạn liên tục hàng trăm database test, TTL mất ý nghĩa. Có thể giới hạn tổng tuổi thọ, yêu cầu lý do, budget và review khi vượt ngưỡng. Nhưng cũng không nên xóa tài nguyên phục vụ kiểm thử đang chạy mà không có warning/support phù hợp.

### 17.4. Retention khác TTL

- **TTL instance:** thời điểm một instance dự kiến không còn được cấp để sử dụng.
- **Data retention:** nghĩa vụ giữ dữ liệu hoặc hồ sơ theo loại dữ liệu.
- **Backup retention:** thời gian bản backup tồn tại.
- **Legal hold:** yêu cầu bảo toàn dữ liệu bất chấp lịch xóa thông thường.
- **Log/audit retention:** thời gian giữ bằng chứng vận hành.

Xóa instance có thể để lại snapshot, backup, object version hoặc log theo retention. Vì vậy không được báo “mọi dữ liệu đã bị xóa” khi chỉ xác minh instance không còn tồn tại.

## 18. Delete và decommission là một quy trình bảo vệ dữ liệu

**Delete request** không phải giấy phép xóa ngay mọi thành phần. Với resource stateful, cần kiểm tra chủ sở hữu, consumer, dữ liệu, retention và ảnh hưởng hoạt động.

### 18.1. Preflight bắt buộc trước decommission

1. **Quyền:** actor có quyền xóa instance thuộc đúng owner/environment không?
2. **Purpose:** resource là dev/test tạm hay production/critical?
3. **Consumers:** có application, worker, batch job, external client hoặc DR dependency còn dùng?
4. **Data:** phân loại, retention, backup, legal hold và khả năng xuất dữ liệu?
5. **Operations:** có restore, migration, backup hoặc change khác đang chạy?
6. **Security:** IAM roles, secrets, keys, network rules cần thu hồi?
7. **Cost:** những khoản nào tiếp tục tính sau khi instance xóa?
8. **Approval:** mức rủi ro có cần xác nhận hai bên, change window hoặc on-call?
9. **Rollback:** nếu xóa nhầm, liệu còn bản khôi phục nào và thời gian phục hồi dự kiến?
10. **Evidence:** sau xóa, ai xác minh và lưu audit ở đâu?

### 18.2. Decommission pipeline

~~~mermaid
flowchart TD
    A["Request decommission"] --> B["Authz + ownership + scope"]
    B --> C["Inventory bindings, consumers, data and backups"]
    C --> D{"Retention / hold / active dependency?"}
    D -->|Có| E["BLOCKED + explanation + owner action"]
    D -->|Không| F["Approval + notice + grace window if required"]
    F --> G["Quiesce consumers / drain workloads"]
    G --> H["Backup/export preservation per tier"]
    H --> I["Revoke bindings + secret entitlement"]
    I --> J["Delete provider resource idempotently"]
    J --> K["Verify absence or expected terminal state"]
    K --> L["Cleanup catalog/network/alerts"]
    L --> M["Audit + residual billing review"]
    M --> N["DELETED confirmed"]
~~~

Với một số workload, thứ tự revoke/bảo toàn và xóa sẽ khác để giữ data consistency hoặc giảm outage. Đây là kiến trúc tham khảo, không thay thế runbook theo loại tài nguyên.

### 18.3. Phân biệt ba trạng thái xóa

- **Delete requested:** người dùng đã xin xóa, resource có thể vẫn đang chạy.
- **Provider deleted:** backend xác minh tài nguyên đã bị xóa theo semantics của provider.
- **Decommission completed:** bindings, owner metadata, network access, secret entitlements, backup/retention và billing aftermath đã được xử lý hoặc ghi nhận rõ phần còn tồn.

Đừng trả trạng thái cuối DELETED cho một resource vẫn đang bị provider giữ do retention hoặc có snapshot chưa được quản lý.

## 19. Thu hồi theo loại tài nguyên: không áp một lệnh chung

### 19.1. Database

Trước khi xóa:

- Xác định data owner, consumers và connection đang hoạt động.
- Kiểm tra backup, PITR/retention, replication, replica, export.
- Đảm bảo không có migration hoặc restore đang chạy.
- Thông báo maintenance/cutover nếu production.
- Thu hồi credentials, DB roles và application bindings phù hợp.
- Xác minh deletion, backup retention và các khoản phí còn lại.

Không tự xóa production DB chỉ vì application deployment bị xóa khỏi Kubernetes; có thể còn batch job, analytics consumer hoặc nghĩa vụ giữ dữ liệu.

### 19.2. Cache

Có thể dễ tái tạo dữ liệu hơn nhưng vẫn cần kiểm tra:

- Cache có được dùng để giữ session, lock, cursor hoặc state không?
- Khi cache bị xóa, database nguồn có chịu nổi cache misses?
- Consumer có fallback/reconnect tốt không?
- Có cần drain/warm-up một cache thay thế?
- Có shared tenants khác dùng cùng instance không?

Tuyên bố “cache không quan trọng nên xóa ngay” có thể dẫn đến outage hoặc stampede nghiêm trọng.

### 19.3. Queue và event stream

Trước khi xóa queue/topic:

- Xem producer và consumer còn đang publish/consume.
- Đếm depth/lag, message tồn, DLQ, retention và replay requirements.
- Quyết định drain, chuyển hướng hoặc bảo toàn thông điệp.
- Cập nhật bindings và routing của producer/consumer.
- Lưu bằng chứng đã xử lý data theo hợp đồng.
- Xóa resource theo quyền và policy khi hoàn tất.

Xóa queue khi vẫn còn message chưa được xử lý có thể làm mất nhiệm vụ, dù broker có trả success.

### 19.4. Object storage

Trước khi xóa bucket:

- Xác định object/old versions, delete markers, retention/legal hold.
- Kiểm tra replication, lifecycle, access logs và encryption/key dependencies.
- Xác minh consumer và presigned URLs còn hiệu lực.
- Thu hồi IAM/policy theo phạm vi, tránh ảnh hưởng bucket khác.
- Thực thi xóa phiên bản/object theo policy, không chỉ xóa container rỗng.
- Đối chiếu storage/request/replication cost còn sót.

Một bucket có thể không thể bị xóa khi còn object hoặc version bị retention giữ. Khi đó trạng thái đúng có thể là **DELETE_BLOCKED**, không phải “đã xóa thành công”.

## 20. Lỗi một phần và reconciliation sau khi xóa

Không phải thao tác xóa nào cũng atomic. Một vài ví dụ:

- IAM role đã bị thu hồi nhưng database vẫn tồn tại.
- Provider xóa instance thành công nhưng workflow không nhận response.
- Queue đã xóa nhưng catalog vẫn ghi READY.
- Bucket bị retention hold nên không thể xóa.
- Backup còn tồn tại và tiếp tục tính phí.
- Alert gửi tới owner cũ vì metadata chưa cập nhật.

### 20.1. Thiết kế retry xóa an toàn

Nếu provider không trả lời:

1. Tra operation status và desired deletion state.
2. Kiểm tra instance có còn tồn tại qua provider API.
3. Nếu đã biến mất, tiếp tục cleanup metadata và audit.
4. Nếu vẫn tồn tại, xác định trạng thái/hold và quyền.
5. Retry bằng operation/idempotency key phù hợp nếu an toàn.
6. Nếu không thể giải quyết tự động, escalate với resource inventory và steps đã hoàn thành.
7. Không tạo lại resource vì nhận response không xác định từ delete.

### 20.2. Không xóa metadata quá sớm

Nếu IDP xóa bản ghi resource ngay sau khi nhận DELETE, có thể mất:

- Idempotency mapping và lịch sử operation.
- Owner/cost center để đối chiếu hóa đơn.
- Resource IDs cần dọn secrets, network và backups.
- Audit trail để chứng minh quyết định xóa.
- Dependency graph để xác định tác động.
- Cách phát hiện orphan resource còn sót.

Thay vì xóa sạch record ngay, nên chuyển sang **tombstone/retired metadata** có retention và quyền truy cập phù hợp. Không lưu credential value trong tombstone.

### 20.3. Phân biệt orphan và drift

- **Orphan resource:** còn resource thực nhưng không có owner/desired state được quản lý.
- **Stale catalog record:** catalog ghi resource tồn tại nhưng backend đã xóa.
- **Drift:** actual config khác desired config.
- **Dangling binding:** binding tham chiếu resource/consumer đã mất.
- **Residual backup:** backup còn sau khi instance bị xóa theo policy.
- **Residual cost:** hóa đơn hoặc phí retention còn tồn.

Mỗi tình trạng cần một remediation khác nhau. “Chạy cleanup toàn bộ” không phải câu trả lời an toàn.

## 21. Observability và SLO cho các thao tác vòng đời

Các thao tác lifecycle thường ít xảy ra hơn API read/write thường ngày nhưng có mức tác động lớn. Cần đo cả chất lượng **change**, **data safety** và **experience**.

### 21.1. SLI theo loại thao tác

| Operation | SLI gợi ý | Điểm cần tránh |
| --- | --- | --- |
| Create | Tỷ lệ yêu cầu đủ điều kiện đạt READY | Coi HTTP 202 thành công |
| Bind | Tỷ lệ consumer kết nối đúng quyền | Chỉ kiểm tra provider available |
| Resize | Tỷ lệ target state được xác minh trong cửa sổ | Chỉ dựa trên API accepted |
| Upgrade | Tỷ lệ version change có health/compatibility check đạt | Coi đổi engine version là thành công toàn hệ thống |
| Backup | Backup success, age và policy coverage | Giả định backup đồng nghĩa restore |
| Restore | Restore validation success, elapsed recovery | Chỉ tính provider restore done |
| Rotate | Tỷ lệ consumer dùng credential mới, revoke phần cũ | Không đo token/session còn sống |
| Delete | Tỷ lệ decommission hoàn tất, không còn resource ngoài policy | Chỉ đếm ticket đóng |
| TTL cleanup | Resource quá hạn tồn tại, chi phí và tuổi quá hạn | Không xem data retention/hold |
| Reconcile | Drift detection và time-to-reconcile | Tự sửa drift rủi ro dữ liệu |

### 21.2. SLO theo phạm vi

Ví dụ giả định:

> “Trong kỳ 28 ngày, ít nhất 95% yêu cầu Resize của database dev/test tiêu chuẩn đã đủ quyền và nằm trong quota đạt target size được xác minh trong 45 phút, với loại trừ và handling phù hợp cho provider maintenance đã được định nghĩa trước.”

Mục tiêu trên **chỉ minh họa cách viết**, không phải SLO áp dụng cho mọi IDP. Cần phân biệt:

- Thời gian hỗ trợ phản hồi ban đầu.
- Thời gian hoàn tất operation.
- Thời gian resource unavailable hoặc degraded.
- Thời gian khôi phục dữ liệu khi incident.
- RPO/RTO của data service nếu có.

Một database có thể resize xong trong 20 phút nhưng mất kết nối 10 phút. Cần báo cả operation completion và tác động ứng dụng.

### 21.3. Cần phân khúc

- Resource kind: database/cache/queue/object storage.
- Environment: dev/test/staging/production.
- Tier và data class.
- Kích thước và vùng.
- Offering/engine/provider version.
- Nhóm mới sử dụng so với nhóm giàu kinh nghiệm.
- Tác vụ online so với cần maintenance/approval.
- Có manual support hay hoàn tất self-service.

Không dùng một trung bình “toàn bộ lifecycle operations” để che đậy delete production chậm hoặc cache resize thường lỗi.

## 22. Chi phí và TCO theo vòng đời

Một resource được tạo dễ có thể tồn tại lâu hơn mức cần thiết hoặc tạo nhiều bản sao khi retry. Chi phí không dừng khi provider báo Create thành công.

### 22.1. Các nhóm chi phí

| Thành phần | Tình huống |
| --- | --- |
| Resource compute | DB/cache/broker instances, replicas, workers |
| Storage/data | Primary storage, snapshots, retained backups, bucket old versions |
| Network/egress | Cross-zone/region replication, client downloads |
| Operations | On-call, incident, restore drill, maintenance |
| Support | Ticket resize/quota, troubleshooting permissions |
| Automation | Workflow engine, IaC runners, audit log, telemetry |
| Migration | Parallel instances, data transfer, compatibility tests |
| Decommission | Cleanup, export, retention handling, verification |
| Unused resources | Idle dev DB, queues không có consumer, stale cache |
| Cost allocation | Thiếu owner/tag gây khó chargeback và tối ưu |

### 22.2. Phép tính TTL minh họa

Giả định 20 database test có chi phí trung bình **18 đơn vị tiền/30 ngày** khi chạy đủ kỳ, tính theo thời gian tuyến tính; mỗi instance thực tế chỉ cần 12 ngày.

Không cleanup:

\[
20 \times 18 = 360\ \text{đơn vị tiền}
\]

Cleanup sau ngày thứ 12:

\[
20 \times 18 \times \frac{12}{30} = 144\ \text{đơn vị tiền}
\]

Chênh lệch lý thuyết là **216 đơn vị tiền** trong mô hình đơn giản.

Trong thực tế phải xét storage còn lại, retained backup, network, minimum billing, license, spot/reservation, rate changes và việc các instance có thực sự được xóa đúng hạn. Đừng công bố đây là **tiền đã tiết kiệm** nếu chưa đối chiếu billing và các khoản phát sinh còn lại.

### 22.3. Quy đổi công sức thủ công đúng cách

Giả sử một workflow resize thủ công trước đây cần 30 phút platform engineer và 10 phút developer thao tác; khi tự phục vụ thành công còn 5 phút developer, nền tảng có công sức vận hành phân bổ 8 phút:

- Trước: 40 phút công sức trên một hành trình.
- Sau: 13 phút công sức tương đương khi tính phân bổ.
- Chênh lệch giả định: 27 phút/hành trình.

Với 100 hành trình có tính chất tương đương, đây là 45 giờ công suất được giải phóng. **Không cộng thêm toàn bộ thời gian chờ** giữa các ticket như giờ lao động; lead time và hands-on effort là hai chỉ số khác nhau.

### 22.4. Không tối ưu chi phí bằng cách phá dữ liệu

Một đề xuất tự xóa mọi bucket không được đọc trong 60 ngày có thể giảm chi phí nhưng phá retention hoặc DR. Chi phí nên là một chiều của quyết định, song song với data safety, reliability và nhu cầu người dùng.

## 23. Vai trò và phê duyệt theo mức rủi ro

Một developer có quyền tăng cache dev từ small sang medium có thể không có quyền thay retention backup production hoặc xóa database chứa dữ liệu khách hàng.

### 23.1. Ma trận trách nhiệm

| Hành động | Application owner | Platform team | DBA/SRE/Data owner | Provider |
| --- | --- | --- | --- | --- |
| Create dev resource | Chọn gói và owner, xác nhận mục đích | Eligibility, workflow, policy, binding | Review khi cần | Provision |
| Resize trong quota | Nêu nhu cầu và nghiệm thu app | Kiểm tra policy, API, reconcile | Hỗ trợ rủi ro/performance | Resize backend |
| Engine upgrade | Kiểm thử app, schema, driver | Contract, workflow, status | Change plan/DB expertise | Engine operations |
| Credential rotation | Client refresh/reconnect | Binding, secrets/policy | Hỗ trợ incident/DB ACL | Credential backend |
| Restore | Quyết định recovery point, xác minh nghiệp vụ | Request, audit, workflow | Chịu trách nhiệm restore theo tier | Backup/restore operations |
| Delete production | Xác nhận dữ liệu/dependencies | Guardrail, approval, revoke, reconcile | Data retention/hold, recovery signoff | Resource deletion |
| TTL cleanup dev | Xác nhận còn dùng/gia hạn | Notify, check, workflow | Review khi data class yêu cầu | Cleanup |
| Cost review | Sizing, giải thích nhu cầu | Usage/chargeback, quota | Capacity/reliability review | Billing facts |

Tùy cấu trúc công ty, một DBA hoặc managed provider có thể sở hữu nhiều phần hơn. Người dùng cần **đầu mối hỗ trợ rõ**, dù nội bộ phải chuyển việc giữa các nhóm.

### 23.2. Phân loại thay đổi theo rủi ro

| Mức | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Thấp** | Tăng cache dev một preset trong quota | Self-service + audit, health checks |
| **Trung bình** | Resize database dev có restart | Impact notice, approval theo scope, backup check |
| **Cao** | Production engine major upgrade | Change plan, owner/DBA/SRE review, recovery path |
| **Rất cao** | Xóa database production hoặc rút retention dữ liệu | Quyền, xác nhận độc lập, policy/retention và audit |

Mức rủi ro thực sự phụ thuộc data class, workload, tier và khả năng khôi phục; đây chỉ là ví dụ phân loại.

## 24. Chính sách và guardrails áp cho mọi chuyển trạng thái

Những kiểm soát quan trọng phải được áp ở API/workflow và provider, không dựa trên việc ẩn nút ở portal.

| Guardrail | Khi tạo | Khi resize/update | Khi delete |
| --- | --- | --- | --- |
| Authentication/authorization | Ai tạo, cho team nào | Ai có quyền sửa resource | Ai có quyền xóa dữ liệu |
| Ownership | Bắt buộc có owner | Owner còn hợp lệ, chuyển team | Owner/data steward xác nhận |
| Environment/data class | Offering đúng scope | Không nới rủi ro trái policy | Retention/hold bảo vệ |
| IAM/network | Quyền tối thiểu, private | Không mở đường rộng khi thay cấu hình | Revoke bindings/secrets |
| Quota/budget | Trong hạn mức | Delta cost và target quota | Xem retained cost |
| Backup/restore | Tier đúng, policy áp | Pre-change recovery point khi cần | Preservation theo chính sách |
| Audit | Actor, request, policy decision | Before/after diff, approval | Ai xóa, resource nào, bằng chứng |
| Reliability | READY verification | Health/rollback/maintenance | Drain/dependency safety |
| Version | Offering/module/engine | Target và compatibility | Retired version và cleanup refs |

### 24.1. Phân biệt ba loại từ chối

- **Policy denial:** yêu cầu vi phạm điều kiện bắt buộc; ví dụ xóa dữ liệu đang có legal hold.
- **Quota/resource limit:** thiếu ngân sách hoặc vượt hạn mức; có thể có đường xin nâng quota.
- **Out-of-scope:** IDP chưa hỗ trợ hành động hoặc loại resource, nhưng không nhất thiết vi phạm policy toàn tổ chức.

Người dùng cần remediation khác nhau cho mỗi loại. Không trả một lỗi 403 chung cho mọi trường hợp.

### 24.2. Quyền runtime khác quyền lifecycle

Ứng dụng được quyền SELECT/INSERT vào DB không đồng nghĩa được phép resize/delete database. IDP provisioner cũng không nên dùng chung credential của ứng dụng. Change workflow cần quyền riêng và audit, nhất là production.

## 25. Tài liệu, thông báo và trải nghiệm người dùng

Một lifecycle API tốt nhưng không thông báo tác động vẫn có thể gây sự cố do developer không biết resource sẽ restart, quyền sẽ đổi hay dữ liệu sắp bị xóa.

### 25.1. Mỗi action cần mô tả điều gì?

- **Trước khi chạy:** precondition, target, chi phí, quyền, ảnh hưởng tới dữ liệu, downtime, approval.
- **Khi đang chạy:** operation ID, bước hiện tại, trạng thái resource, ETA chỉ khi có căn cứ.
- **Khi thành công:** actual result, điều kiện kiểm tra, version/size, dashboard và runbook.
- **Khi thất bại:** failed step, resource còn phục vụ hay không, retry được không, support route.
- **Khi rollback:** trạng thái nào được khôi phục, những thay đổi không thể hoàn nguyên.
- **Khi xóa:** loại dữ liệu đã xóa, backup còn giữ, phần billing/metadata chưa cleanup.

### 25.2. Ví dụ thông báo tăng dung lượng

> “Yêu cầu tăng PostgreSQL orders-dev từ small lên medium đã được chấp nhận. Tài nguyên đang được cập nhật; ứng dụng có thể gặp reconnect theo giới hạn offering. Chỉ khi trạng thái provider và kiểm tra kết nối đạt, yêu cầu mới chuyển sang COMPLETED. Theo dõi qua operation ID và dashboard liên kết.”

Không viết “không có downtime” nếu không có cam kết và bằng chứng.

### 25.3. Ví dụ thông báo trước khi xóa

> “Database orders-test-02 đã đạt hạn sử dụng của môi trường dev. Chúng tôi ghi nhận không có consumer hoạt động trong cửa sổ đo, nhưng thông tin này không thay thế xác nhận owner. Vui lòng gia hạn nếu cần hoặc xác nhận decommission. Dữ liệu và backup sẽ được xử lý theo chính sách đã công bố; yêu cầu bị chặn nếu có retention/hold hoặc dependency chưa giải quyết.”

Cách diễn đạt này cho người dùng hành động rõ ràng mà không giả định telemetry luôn hoàn hảo.

## 26. Case study: vòng đời database của một dịch vụ đặt hàng

**Bối cảnh giả định:** Công ty Sao Mai có 16 nhóm ứng dụng. IDP cung cấp PostgreSQL Dev Standard, Cache Dev, Work Queue Dev và Private Bucket. Nhóm **team-orders** tạo dịch vụ order-api qua template, có IAM và service binding.

### 26.1. Tạo mới

- Developer đăng nhập SSO, chọn offering PostgreSQL dev/test.
- Form chọn size small, data class synthetic, TTL 14 ngày.
- IDP kiểm tra team ownership, quota, môi trường và policy.
- API trả operation ID sau khi nhận yêu cầu.
- IaC/provider tạo instance; binding identity, network và TLS được kiểm tra.
- Catalog lưu resource ID, owner, expiry, dashboard, policy/version.
- READY được công bố sau khi app identity có thể kết nối.

**Chỉ số:** request-to-READY và tỷ lệ hoàn tất không cần platform engineer thao tác thay.

### 26.2. Tăng dung lượng

Sau một tuần, database storage gần đầy vì dữ liệu test được nạp lớn. Developer chọn medium.

IDP phải kiểm tra:

1. Có đúng nguyên nhân là storage hay do dữ liệu test không có TTL?
2. Provider có thể tăng size online hoặc cần restart?
3. Thay đổi còn trong quota/budget?
4. Có backup/restore point cần thiết?
5. App cần kiểm thử reconnect/connection pool?
6. Sau resize, storage và latency/health được kiểm tra chưa?

Nếu chỉ cần xóa dữ liệu test quá hạn, giải pháp có thể không phải tăng resource. Nếu resize được chọn, cần lưu before/after và owner decision.

### 26.3. Sự cố phiên bản

Engine version sắp hết hỗ trợ. Đội platform thông báo yêu cầu nâng version, cung cấp migration checklist, link backup và môi trường thử. Application owner kiểm tra driver và schema migration.

IDP quản lý operation upgrade riêng, phân biệt version engine và version offering. Nếu engine nâng thành công nhưng app test không đạt, phải báo **DEGRADED/RECOVERY REQUIRED**, không gọi READY vì provider trả success.

### 26.4. Ngừng sử dụng

Ứng dụng được thay bằng service khác, nhưng còn một reporting job chạy cuối tháng. Inventory chỉ thấy không có HTTP traffic trong hai tuần.

Nếu xóa ngay, reporting job có thể lỗi và dữ liệu có thể mất. Nhóm cần:

- Kiểm tra dependency từ reporting job và owner.
- Hỏi data owner về retention/backup/export.
- Chuyển hoặc ngừng reporting job theo kế hoạch.
- Xác nhận không còn consumer.
- Thu hồi bindings và credentials có kiểm soát.
- Decommission database sau approval, kiểm tra residual backup/cost.
- Giữ audit tombstone phù hợp.

**Bài học:** Thiếu traffic thời gian ngắn không đủ chứng minh resource có thể xóa.

### 26.5. Một quyết định sau pilot

Giả sử trong một quý IDP xử lý 50 yêu cầu vòng đời dev/test (Create/Resize/Rotate/Delete):

- 40 hoàn tất end-to-end không cần thao tác thủ công.
- 5 lỗi policy/permission có remediation chưa rõ.
- 3 lỗi retry khi provider timeout.
- 2 yêu cầu Delete bị chặn hợp lệ vì còn dependency.
- Có 6 instance expired nhưng cleanup chưa hoàn tất.

Tỷ lệ self-service completion trong mẫu yêu cầu đủ điều kiện là:

\[
40/50 = 80\%
\]

Nhưng **hai Delete bị chặn đúng vì data safety không nhất thiết là lỗi của hệ thống**. Nên phân tích riêng request không thể tự phục vụ và các decision outcome hợp lệ; không tăng tỷ lệ Delete success bằng cách bỏ kiểm tra dependency.

Quyết định hợp lý: cải thiện lỗi permission, idempotency, notification và xử lý instance expired trước khi mở rộng production deletion.

## 27. Đánh giá giá trị theo hành trình thay vì chỉ đếm operations

Số thao tác Create hoặc Resize tăng không tự chứng minh IDP có giá trị. Một sản phẩm tự phục vụ tốt đo công việc người dùng hoàn tất và chất lượng vận hành của resource.

### 27.1. Các đại lượng cần phân biệt

| Khái niệm | Định nghĩa |
| --- | --- |
| Demand | Nhu cầu độc lập sau khi loại trùng retry |
| Eligible | Thuộc scope offering/action và có điều kiện hợp lệ |
| Adopted | Người dùng chọn workflow IDP thay vì ticket/cách khác |
| Accepted | API nhận operation, chưa phải hoàn tất |
| Completed | Transition đạt điều kiện nghiệm thu theo action |
| Self-served | Hoàn tất mà không cần platform thao tác thay |
| Protected block | Request bị chặn đúng do policy/retention/dependency |
| Abandoned/Failed | Không hoàn tất trong cửa sổ hoặc kết thúc lỗi |
| Residual | Resource/backup/access/cost còn sau khi một tác vụ đóng |

### 27.2. Phép tính ví dụ

Một kỳ có 180 nhu cầu lifecycle trên các dịch vụ phụ trợ, đã loại retry:

- 135 nằm trong scope IDP.
- 108 trong 135 chọn self-service.
- 90 trong 108 đạt kết quả cuối theo action, không cần thao tác thay.

Khi đó:

\[
Coverage = 135/180 = 75\%
\]

\[
Adoption = 108/135 = 80\%
\]

\[
Completion_{\text{started}} = 90/108 \approx 83{,}3\%
\]

\[
SelfService_{\text{scope}} = 90/135 \approx 66{,}7\%
\]

\[
SelfService_{\text{overall}} = 90/180 = 50\%
\]

Báo cáo cần tách theo operation, resource type và tier. Đừng so sánh trực tiếp Create dev dễ với Delete production có nhiều bước phê duyệt bắt buộc mà không giải thích.

### 27.3. Guardrail không phải chỉ số phụ

| Outcome | Guardrail cần đo cùng |
| --- | --- |
| Tăng Create completion | Không cấp quyền thừa, resource có owner |
| Giảm Resize time | Không tăng downtime/incident ngoài ngưỡng |
| Tăng Restore speed | Dữ liệu sau restore hợp lệ, RPO/RTO nếu cam kết |
| Nhanh Delete | Không xóa dữ liệu trái retention/hold |
| Giảm unused cost | Không xóa resource DR hoặc workload theo kỳ |
| Tăng Upgrade throughput | Không tăng lỗi client/schema và rollback failures |
| Giảm support tickets | Không chuyển gánh nặng thủ công sang app team |

## 28. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách xử lý |
| --- | --- | --- |
| IDP chỉ hỗ trợ Create | Mọi thay đổi sau đó quay về ticket | Productize resize/rotate/restore/delete theo scope |
| HTTP 202 được tính là READY | Resource/binding có thể còn lỗi | Verified terminal conditions |
| Không lưu operation ID/idempotency | Retry tạo trùng hoặc khó kiểm toán | Durable state, request mapping |
| Coi timeout là provider chắc chắn chưa làm gì | Tạo trùng/scale trùng | Query actual state và reconcile |
| Nhiều Resize chạy đồng thời không kiểm soát | Ghi đè target size, billing bất ngờ | Resource version/locking có recovery |
| Resize chỉ dựa trên CPU | Sai bottleneck và lãng phí | Phân tích workload, IOPS/connection/lag |
| Hứa online scaling cho mọi DB engine | Gián đoạn production | Preflight downtime/failover và test |
| Giảm storage DB trực tiếp khi provider không hỗ trợ | Lỗi hoặc mất dữ liệu | Migration plan có data validation |
| Thêm queue worker vô hạn khi lag tăng | Retry storm và downstream overload | Backpressure, idempotency, rate limits |
| Xem cache là nơi giữ dữ liệu bền | Mất dữ liệu khi eviction | Nêu semantics và fallback |
| Dùng versioning object nhưng không dọn old versions | TCO tăng ngầm | Lifecycle/retention và billing |
| Bật backup mà không diễn tập restore | Không biết phục hồi được không | Restore drill, RPO/RTO evidence |
| Upgrade engine không kiểm tra driver/schema | App lỗi sau khi provider healthy | Compatibility/canary/smoke test |
| Xóa resource khi deployment không có traffic vài ngày | Mất dữ liệu/job định kỳ | Owner, dependencies, retention review |
| TTL tự xóa production | Vi phạm data policy | Tier-specific deletion protection |
| Xóa metadata ngay khi gửi DELETE | Mất audit và orphan cleanup | Tombstone có retention |
| Coi provider deleted đồng nghĩa hết mọi phí | Backup/log/version/egress còn | Residual inventory + FinOps review |
| Revoke binding bằng cách xóa database | Phá consumer khác | Tách binding và instance |
| Không phát hiện drift ngoài IaC | Trạng thái sai, reconciliation nguy hiểm | Actual-vs-desired, audit |
| Chỉ xem trung bình lifecycle success | Che lỗi dữ liệu rủi ro cao | Segment theo action/tier/data class |
| Bỏ policy để tăng completion | Data loss/risk | Guardrail độc lập outcome |

## 29. Bài tập: thiết kế vòng đời cho bốn resource

**Bối cảnh giả định:** Một IDP đã có managed PostgreSQL, cache, queue và object storage. Có service catalog, IAM, IaC, secret manager, monitoring và self-service API. Đội platform chuẩn bị bổ sung **Resize**, **Rotate**, **Restore** và **Delete**.

Một tháng có 200 nhu cầu lifecycle độc lập (sau khi loại duplicate retry):

- 150 nằm trong scope offering và action được hỗ trợ.
- 120 trong 150 được gửi qua IDP.
- 96 trong 120 hoàn tất theo điều kiện terminal thực sự mà không cần platform thao tác thay.
- 24 không hoàn tất: 8 quyền/quota, 7 provider timeout, 5 binding/credential, 4 delete preflight bị chặn đúng do dependency hoặc retention.
- Có 10 database dev quá TTL, 6 queue không có consumer gần đây và 3 bucket còn old versions phát sinh phí.
- Một PostgreSQL production cần tăng storage nhưng hiện chỉ có khả năng tăng, không thể giảm trực tiếp; một queue có consumer lag cao do downstream API throttling.

### 29.1. Yêu cầu

1. Vẽ state machine cho Create, Update, Recover và Delete; phân biệt operation status với resource health.
2. Mô tả precondition và verified completion cho một lần Resize database.
3. Giải thích tại sao tăng worker queue không chắc sửa consumer lag trong đề bài.
4. Soạn API request/response cho Resize với idempotency key và resource version.
5. Viết cách xử lý khi provider timeout sau khi resize đã thành công nhưng IDP chưa nhận được kết quả.
6. Phân biệt việc thu hồi **binding** của một app với việc xóa **database** có nhiều consumer.
7. Định nghĩa TTL, retention, backup retention và legal hold cho database dev và bucket production.
8. Lập decommission checklist cho queue còn message trong DLQ và bucket có versioning.
9. Đề xuất cách tính idle/unused resource mà không xóa nhầm batch job chạy cuối tháng.
10. Tính coverage, adoption trong scope, self-service completion trong các IDP starts, completion trong scope và overall self-service.
11. Phân tích bốn Delete preflight bị chặn đúng: có nên tính là lỗi kỹ thuật không?
12. Đặt năm outcome metrics và năm guardrails cho vòng đời.
13. Thiết kế alert, support route và decision log cho trường hợp DELETE_BLOCKED.
14. Nêu các điều kiện bổ sung trước khi cho phép xóa resource production qua self-service.

### 29.2. Gợi ý phép tính

\[
Coverage=150/200=75\%
\]

\[
Adoption_{\text{scope}}=120/150=80\%
\]

\[
Completion_{\text{IDP starts}}=96/120=80\%
\]

\[
SelfService_{\text{scope}}=96/150=64\%
\]

\[
SelfService_{\text{overall}}=96/200=48\%
\]

Lưu ý: **bốn Delete preflight bị chặn đúng** là quyết định an toàn hợp lệ. Khi đánh giá khả năng xử lý đúng, nên có metric riêng về **policy decision correctness**, không gộp mọi rejection vào cùng một loại technical failure. Bài toán trên dùng số 96 để đo *thao tác hoàn tất* cho các request; cần bổ sung báo cáo denied/blocked như một lớp kết quả riêng.

### 29.3. Gợi ý hướng giải

- Database resize: preflight capacity/quota, downtime, backup, target size, runtime health và test kết nối; provider accepted chưa phải READY.
- Queue lag: kiểm tra consumer processing và downstream throttling trước khi tăng partition/worker.
- Delete database: kiểm tra bindings, owner, active jobs và data retention; một binding retired không đòi xóa instance.
- TTL: áp chủ yếu cho resource tạm, có owner notification, extension và data safeguards.
- Bucket versioning: phải kiểm tra noncurrent versions, delete markers, retention, legal hold và phí còn sót.
- Provider timeout: reconciliation dựa resource ID/operation ID, không gửi lại mù quáng hoặc tạo duplicate.
- Production delete: quyền/approval phù hợp, dependency graph, data classification, backup/restore path, change window và audit.

## 30. Checklist vận hành vòng đời shared services

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| Offering có nêu các lifecycle actions hỗ trợ? | Create, scale, rotate, restore, delete với scope |
| Có owner và trách nhiệm dữ liệu? | Team/app/catalog và data steward khi cần |
| Có resource ID, operation ID, desired/actual state? | Durable state, provider references |
| API có idempotency và concurrency control? | Retry không tạo trùng; version conflict rõ |
| READY có nghĩa sử dụng được? | Provider + app binding verified |
| State machine có partial failure? | FAILED/DEGRADED/RECONCILING/DELETE_BLOCKED |
| Có giới hạn resize và chi phí? | Target size, quota, budget và capacity |
| Đã đánh giá downtime/consistency? | Preflight và change window khi cần |
| Có hỗ trợ recovery khi upgrade lỗi? | Backup/restore/migration plan |
| Có thể rotate credentials? | Secret lifecycle, app reconnect, revoke |
| Có kiểm tra access sau owner change? | Reauthorization và drift review |
| Có TTL và extension policy? | ExpiresAt, owner notification, grace logic |
| TTL khác data retention? | Policy backup/hold không bị ghi đè |
| Có kiểm tra consumer trước Delete? | Catalog bindings + runtime/inventory |
| Có drain hoặc xử lý queue/DLQ? | Message policy và owner sign-off |
| Có xử lý bucket old versions? | Lifecycle, retention, actual deletion |
| Có kiểm tra restore trước xóa dữ liệu quan trọng? | Restore evidence, RPO/RTO theo tier |
| Có ngăn xóa nhầm production? | Approval, data class và protection controls |
| Có reconcile với provider? | Actual state xác minh và drift detection |
| Có bảo vệ secret, network và IAM? | Scoped identity, audit, cleanup |
| Có xử lý billing còn sót? | Backup/storage/egress và residual-cost review |
| Có runbook cho stuck operations? | Timeout, retries, escalation |
| Có SLI/SLO theo operation/tier? | Mẫu số, cửa sổ và owner rõ |
| Có phân tích các thao tác bị chặn đúng? | Policy correctness riêng technical failure |
| Có thông báo trước và sau thay đổi? | Target, risks, status, docs và support |
| Có versioning/deprecation plan? | Offering/module/engine và consumer migration |
| Có kết quả pilot end-to-end? | Developer thật hoàn tất công việc, không chỉ provider |
| Có decision log? | Quyết định scale/iterate/stop, guardrails |
| Có phục hồi sau thất bại xóa? | Tombstone, provider inventory, retry an toàn |
| Có kiểm chứng tài nguyên hết dùng thật sự? | Owner, dependency, data retention và usage |

## 31. Ghi nhớ

- **Vòng đời dịch vụ phụ trợ bắt đầu từ nhu cầu, không kết thúc ở Create.** Một IDP có giá trị khi người dùng được hỗ trợ từ cấp phát, kết nối, thay đổi, phục hồi đến thu hồi.
- Phân biệt **instance lifecycle**, **binding lifecycle**, **operation status**, **resource health** và **data safety**; mỗi lớp có trạng thái và trách nhiệm khác nhau.
- API trả **202 Accepted không có nghĩa operation đã hoàn tất**. Dùng operation ID, durable state, idempotency, resource version và verified completion.
- **Resize là thay đổi có rủi ro dữ liệu/vận hành:** không phải provider nào cũng scale down/online được; database, cache, queue và object storage có cơ chế capacity khác nhau.
- Backup phải đi cùng **restore validation**, RPO/RTO được định nghĩa theo tier và bằng chứng kiểm thử; replica không tự thay thế backup.
- Upgrade, migration, secret rotation và chuyển owner cần compatibility, quyền, thông báo, cách xử lý partial failure và reconciliation.
- **TTL khác data retention và legal hold.** Không xóa production hoặc resource stateful dựa duy nhất vào việc ít traffic.
- **Decommission** phải kiểm tra consumer, owner, dữ liệu, backup, IAM/network, provider deletion, catalog và chi phí còn sót; xóa instance không có nghĩa mọi backup/object/log cũng mất.
- Provider timeout hoặc drift đòi hỏi đọc actual state trước khi retry; không tự recreate resource hoặc xóa để “làm sạch” lỗi.
- Đo **coverage, adoption, completion, thời gian thay đổi, reliability, cost và guardrail**; một request bị chặn đúng vì retention là kết quả bảo vệ hợp lệ, không phải lúc nào cũng là lỗi.
- Một golden path trưởng thành có trách nhiệm **day-2**: giám sát, nâng version, thay đổi công suất, khôi phục, hỗ trợ và ngừng sử dụng an toàn trong phạm vi công bố.

**Câu hỏi tự kiểm tra:** Một database dev không có kết nối trong 21 ngày, đã đến hạn TTL, nhưng còn backup đang retention và một batch job chạy cuối tháng. Bạn sẽ đánh giá điều kiện thu hồi, thiết kế trạng thái operation và giao tiếp với owner ra sao để vừa giảm chi phí vừa không làm mất dữ liệu hoặc phá ứng dụng?
