# Phân biệt trạng thái mong muốn, trạng thái quan sát được và trạng thái hiệu lực

Một lập trình viên mở **Internal Developer Platform (IDP)**, chọn dịch vụ <code>booking-api</code>, yêu cầu PostgreSQL cho staging và nhấn **Tạo**. Portal thông báo đã tiếp nhận; ít phút sau cloud provider đã có database, nhưng ứng dụng chưa thể kết nối vì quyền truy cập chưa cấu hình xong. Ở thời điểm này, database “đã được yêu cầu”, “đã tồn tại” hay “đã sẵn sàng”? Câu trả lời phụ thuộc **đang hỏi về loại trạng thái nào**.

IDP được thiết kế như một sản phẩm nội bộ để developer tự tạo dịch vụ, cấp tài nguyên và triển khai theo **golden path**. Đằng sau một thao tác tự phục vụ có thể là service catalog, policy engine, controller, Kubernetes, công cụ IaC, secret manager và cloud provider. Các hệ thống ấy thay đổi ở thời điểm khác nhau; có bước thành công nhưng bước khác thất bại. Vì vậy, chương **Mô hình tài nguyên** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** cần phân biệt ba lớp:

1. **Trạng thái mong muốn (desired state):** tài nguyên *được yêu cầu phải như thế nào*.
2. **Trạng thái hiệu lực (effective state):** cấu hình mục tiêu *được nền tảng chấp thuận sau khi áp dụng default, policy, class và placement*.
3. **Trạng thái quan sát được (observed state):** bộ điều khiển *thực sự xác nhận điều gì từ hạ tầng hoặc workload*.

Ba lớp này có thể khác nhau trong lúc cấp phát, cập nhật, di chuyển hoặc thu hồi. Sự khác biệt không mặc nhiên là lỗi, nhưng luôn cần được **giải thích và theo dõi**.

Bài học hướng tới thiết kế hợp đồng trạng thái đáng tin để **service catalog**, **template**, **self-service API**, chính sách bảo vệ và vận hành nền tảng nhất quán, đồng thời tạo dữ liệu đo trải nghiệm nhà phát triển. Các schema, tên trường và endpoint đều là **minh họa cho IDP giả định**, không phải API chính thức của một sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa desired, effective và observed bằng ví dụ cấp tài nguyên.
2. Phân biệt thêm **requested input**, **admitted desired**, **implementation plan**, **last-applied**, **runtime health** và **operation result**.
3. Thiết kế schema tách trường developer được khai báo và trường controller có thẩm quyền cập nhật.
4. Theo dõi generation, effective revision, observed generation, nguồn quan sát và timestamp để biết trạng thái có đáng tin không.
5. Viết định nghĩa Ready dựa trên các điều kiện của hợp đồng, không chỉ dựa trên một Boolean từ provider.
6. Thiết kế vòng lặp reconciliation, phân loại drift và lựa chọn hành động sửa an toàn.
7. Phân tích trường hợp policy đổi, provider chậm, mất kết nối, kết quả một phần và sự kiện đến lệch thứ tự.
8. Đề xuất bài kiểm thử, runbook và các chỉ số như time to Ready, reconciliation lag và stale observation rate.

## 2. Ba trạng thái trên cùng một tài nguyên

Nhóm <code>team-rentals</code> quản lý **System** <code>rental-core</code>, **Service** <code>booking</code>, **Component** <code>booking-api</code>. Developer yêu cầu database ở **Environment** <code>staging</code>:

- **Desired:** PostgreSQL 16, class standard, dung lượng **tối thiểu** 20 GiB, consumer <code>booking-api</code>.
- **Effective:** platform chọn 25 GiB do backend cấp theo bậc, backup policy <code>staging-standard</code> và private network profile theo class.
- **Observed:** provider tạo PostgreSQL 16 với 25 GiB; ban đầu chưa có binding, sau đó controller xác nhận quyền và kết nối.

| Thời điểm | Desired | Effective | Observed | Ready? |
| --- | --- | --- | --- | --- |
| T0 — request mới gửi | Người dùng đề xuất thông số | Chưa được resolve | Chưa có instance | Chưa |
| T1 — admission thành công | Đã lưu đặc tả mục tiêu | Đã chọn class, backup, network, sizing | Chưa có instance | Chưa |
| T2 — provider tạo database | Không đổi | Không đổi | Instance có thật, binding chưa có | Chưa |
| T3 — cấu hình xong | Không đổi | Không đổi | Instance và binding đều được kiểm chứng | Có thể Ready |

Ở T3, **20 GiB desired** và **25 GiB effective/observed** không mâu thuẫn nếu hợp đồng định nghĩa <code>minStorageGiB</code> là mức tối thiểu. Nhưng nếu desired yêu cầu PostgreSQL **16** mà observed là **15**, không thể coi tài nguyên đạt yêu cầu.

### 2.1. Ba câu hỏi quan trọng

- **Desired:** Ai yêu cầu giá trị này? Người dùng có quyền và đã khai báo điều gì?
- **Effective:** Policy, class và capability đã chấp nhận những giá trị nào? Vì sao?
- **Observed:** Thành phần có thẩm quyền xác nhận điều gì, lúc nào, đối với version nào?

Ví dụ <code>class=business-critical</code> là lựa chọn mức phục vụ trong desired; <code>backupPolicy=production-recovery</code> có thể là effective; <code>lastSuccessfulBackupAt</code> là observed. Không nên thay thế lẫn nhau chỉ vì cùng liên quan khả năng phục hồi.

### 2.2. “Hiệu lực” không có nghĩa “đã áp dụng thành công”

Trong bài này, **effective state** là **mục tiêu cụ thể đã được chấp thuận sau khi áp dụng các quy tắc nền tảng**, chứ không phải bằng chứng runtime đã đạt mục tiêu.

Từ “effective configuration” ở một số hệ thống có thể chỉ cấu hình đang chạy thực sự. Để tránh nhập nhằng, ta dùng:

- <code>effectiveSpec</code> cho cấu hình mục tiêu đã resolve.
- <code>lastApplied</code> cho cấu hình controller đã gửi lệnh tới provider.
- <code>observedSpec</code> cho cấu hình thực tế đọc được.
- <code>conditions</code> cho kết luận có bằng chứng về các điều kiện hợp đồng.

Controller đã gửi lệnh thành công **chưa đủ** để tuyên bố observed đã đạt.

## 3. Phân biệt các thuật ngữ liên quan

| Khái niệm | Mục đích | Nguồn có thẩm quyền | Đã chứng minh sử dụng được? |
| --- | --- | --- | --- |
| **Requested input** | Payload người dùng ban đầu gửi | Caller đã xác thực | Không |
| **Admitted desired** | Đặc tả mục tiêu được API chấp nhận và lưu | API/registry | Không |
| **Effective target** | Mục tiêu sau default, policy và capability | Admission/planner | Không |
| **Implementation plan** | Cách thực hiện mục tiêu ở backend | Planner/workflow | Không |
| **Last-applied** | Cấu hình hoặc lệnh controller từng gửi | Controller | Chưa chắc |
| **Observed state** | Thuộc tính đã đọc/kiểm chứng từ backend | Controller/adapter/telemetry | Có bằng chứng một phần |
| **Readiness** | Các điều kiện sử dụng đã đạt theo product contract | Controller/tổng hợp có thẩm quyền | Có, nếu observation đủ mới |
| **Operation result** | Kết quả một lần tạo/sửa/xóa | Workflow/operation store | Là lịch sử, không phải health lâu dài |
| **Runtime health** | Khả năng phục vụ ở thời điểm hiện tại | Runtime/observability | Không đồng nghĩa lifecycle |

Ví dụ một operation <code>ProvisionDatabase</code> đã <code>Succeeded</code> hôm qua, nhưng hôm nay database bị mất kết nối: **operation vẫn Succeeded**, trong khi resource health có thể chuyển <code>Degraded</code>. Một service trong lifecycle <code>active</code> cũng có thể gặp sự cố production mà không cần chuyển lifecycle sang <code>retired</code>.

### 3.1. Request không nhất thiết đã trở thành desired

Một payload sai schema hoặc bị từ chối bởi quyền và policy không phải **desired state đã chấp thuận**. Nền tảng có thể ghi nhận rejected request vào audit, nhưng phải phân biệt nó với đối tượng logic đã được quản lý.

### 3.2. Effective là một cam kết có giới hạn

Khi effective chọn class <code>standard</code>, platform có trách nhiệm giải thích hành vi của class: các engine/version được hỗ trợ, backup, network, quota, điều kiện Ready và vận hành. Nếu provider thực tế không thể đáp ứng, controller cần báo <code>Blocked</code> hoặc lỗi rõ ràng, không âm thầm làm yếu contract.

## 4. Kiến trúc control loop của IDP

~~~mermaid
flowchart TD
    DEV["Developer / Template / CI"] --> API["Self-service API"]
    API --> AUTH["Schema + Authz + Policy admission"]
    AUTH --> DES["Desired: spec + generation"]
    DES --> RES["Default + Capability + Placement"]
    RES --> EFF["Effective target + provenance"]
    EFF --> CTRL["Planner + Reconciler"]
    CTRL --> ADAPTER["Provider Adapter / IaC / Delivery"]
    ADAPTER --> REAL["Cloud / Kubernetes / Database"]
    REAL --> OBS["Observed: actual + conditions"]
    OBS --> CTRL
    DES --> VIEW["Catalog / Portal"]
    EFF --> VIEW
    OBS --> VIEW
~~~

Đây không chỉ là pipeline một chiều mà còn là **vòng lặp đối soát**: controller quan sát thực tế và quyết định có cần tiếp tục hành động để làm cho nó đáp ứng mục tiêu hay không.

### 4.1. Quyền ghi của mỗi lớp

| Lớp | Ai được ghi | Quy tắc |
| --- | --- | --- |
| Desired <code>spec</code> | Người dùng hoặc automation được phân quyền, qua API | Bảo vệ theo tenant, role, environment, policy |
| Effective <code>effectiveSpec</code> | Policy engine/planner | Ghi policy version và nguồn quyết định |
| Operation phase | Workflow engine | Không được nhầm với readiness |
| Observed <code>status</code> | Controller/adapter/telemetry có thẩm quyền | Bằng chứng, thời điểm, generation |
| Audit/provenance | Thành phần nền tảng được quyền | Ai làm gì, thời điểm nào, lý do nào |

Không để caller gửi <code>status.phase=Ready</code> trong create/PATCH request. Việc ẩn field trên portal không thay thế authorization ở server.

## 5. Thiết kế desired state theo ý định người dùng

Ví dụ một yêu cầu tự phục vụ:

~~~yaml
# Schema vi du idp.example/v1, khong phai Kubernetes CRD san co
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumers:
    - component:org-rental/booking-api
~~~

Developer quyết định **năng lực**, **tương thích**, **mức phục vụ**, **dung lượng tối thiểu**, **môi trường** và **consumer**. Platform quyết định cloud account, subnet, provider SKU, identity, cách triển khai backup và controller.

### 5.1. Admission trước khi ghi desired

API cần:

1. Xác thực người gọi và ngữ cảnh tenant.
2. Kiểm tra JSON/YAML schema, kiểu dữ liệu, enum và giá trị bắt buộc.
3. Phân giải service/environment/component refs tới ID logic hợp lệ.
4. Kiểm tra quyền, quota, data classification, residency và lifecycle.
5. Đảm bảo ít nhất một cách thực hiện khả thi hoặc công bố rõ bước planning bất đồng bộ.
6. Lưu desired cùng ID và generation theo transaction thích hợp.
7. Trả operation ID nếu việc cấp phát cần xử lý bất đồng bộ.

**202 Accepted** không nghĩa là database đã Ready. Nó chỉ là tín hiệu yêu cầu được ghi nhận để xử lý.

### 5.2. Giữ nguyên ý định và ghi rõ default

Nếu người dùng không chọn backup policy, class <code>standard</code> có thể đặt mặc định. Nếu muốn audit nguồn gốc giá trị, có thể lưu requested input được lọc và desired canonical spec, hoặc lưu provenance cho các trường quan trọng.

Không gán các giá trị do platform chọn thành “user-specified”. Nếu default thay đổi sau này, cần phân biệt trường do người dùng quyết định với trường được nền tảng bổ sung.

## 6. Effective state: giải quyết mục tiêu bằng chính sách

Sau admission, platform xét class, environment, policy, capability, quota và placement. Kết quả có thể như sau:

~~~yaml
effectiveSpec:
  resolvedDesiredGeneration: 1
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    allocatedGiB: 25
  backup:
    policyRef: backup-policy:staging-standard
  network:
    profileRef: network-profile:private-staging
  placement:
    backendRef: provider-backend:db-standard-a
    region: region-approved-a
  policyVersion: database-policy-v2
  capabilitySnapshot: capability-snapshot-82
  resolvedAt: "2026-12-01T08:00:15Z"
~~~

Giá trị **25 GiB** được chọn để đáp ứng desired minimum 20 GiB theo bậc cấp phát backend. Đây là **quyết định lập kế hoạch**, chưa khẳng định provider đã cấp 25 GiB.

### 6.1. Effective khác desired khi nào là hợp lệ?

| Yêu cầu | Giá trị effective | Hợp lệ? |
| --- | --- | --- |
| Storage tối thiểu 20 GiB | Cấp 25 GiB theo bậc | Có, nếu đúng quota/cost contract |
| PostgreSQL major version 16 | Version 15 | Không, phá tương thích |
| Data residency trong nhóm vùng đã duyệt | Một region thuộc nhóm được phép | Có |
| Data residency trong nhóm vùng đã duyệt | Region ngoài nhóm | Không |
| Class standard | Backup policy chuẩn của class | Có, nếu đã công bố |
| Không muốn public access | Network public | Không, trừ khi có thay đổi ý định được cho phép |

Một **effective target không thể đáp ứng** phải được báo rõ thay vì tự động nới ràng buộc quan trọng.

### 6.2. Provenance của giá trị hiệu lực

Một trường có thể được giải thích bằng:

~~~json
{
  "field": "effectiveSpec.backup.policyRef",
  "value": "backup-policy:staging-standard",
  "source": "platform-policy",
  "policyVersion": "database-policy-v2",
  "resolvedAt": "2026-12-01T08:00:15Z"
}
~~~

Provenance quan trọng cho bảo mật, chi phí, compatibility và việc điều tra “vì sao portal cấp khác yêu cầu ban đầu”. Không nhất thiết ghi lịch sử cho mọi thuộc tính nhỏ, nhưng phải giữ đủ bằng chứng cho các quyết định có tác động.

### 6.3. Effective có thể đổi mà desired không đổi

Platform chuyển từ backend A sang B khi vẫn cung cấp cùng hợp đồng PostgreSQL 16, class standard và vị trí dữ liệu hợp lệ. Desired logic vẫn giữ; effective placement, instance và binding thay đổi qua workflow migration.

Tương tự, default backup policy thay đổi từ v2 sang v3. Platform phải định nghĩa **resource cũ giữ policy đã chốt khi tạo**, **được tự động cập nhật**, hay **cần phê duyệt**. Không thay đổi effective của database production một cách bất ngờ nếu ảnh hưởng downtime, retention, dữ liệu hoặc chi phí.

### 6.4. Đừng nhầm effective với last-applied

Controller có thể đã gọi API tạo resource, nhưng provider xử lý lâu hơn. <code>lastApplied=effectiveSpec</code> chỉ cho biết lệnh được phát đi, chưa chứng minh provider hoàn tất. Quan sát lại vẫn bắt buộc.

## 7. Observed state: điều thực sự đã được kiểm chứng

Observed là bằng chứng về trạng thái thực tế, từ cloud provider API, Kubernetes runtime, delivery controller, secret/workload identity integration hoặc một phép kiểm tra kết nối có thẩm quyền.

Một observation có chất lượng cần:

- Định danh instance/deployment/binding được quan sát.
- Phạm vi tenant, service và environment.
- Thuộc tính thực tế có ý nghĩa với contract.
- Nguồn quan sát và thời điểm thực hiện.
- Desired generation/effective revision mà observation liên quan.
- Điều kiện <code>True</code>, <code>False</code> hoặc <code>Unknown</code>.
- Reason code và thông tin chẩn đoán phù hợp quyền truy cập.

### 7.1. Instance có nhưng chưa kết nối được

~~~yaml
status:
  phase: Configuring
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:04:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    engineMajorVersion: "16"
    storageGiB: 25
    backendPhase: available
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: BackupPolicySatisfied
      status: "True"
      reason: BackupConfigurationVerified
    - type: ConsumerAccessReady
      status: "False"
      reason: BindingPending
~~~

Provider đã báo <code>available</code>, nhưng claim chưa Ready vì consumer binding chưa được xác minh. Nếu platform công bố Ready gồm quyền kết nối, không thể bỏ qua điều kiện đó.

### 7.2. Khi các điều kiện đều đạt

~~~yaml
status:
  phase: Ready
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:06:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    engineMajorVersion: "16"
    storageGiB: 25
    activeBindingCount: 1
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: BackupPolicySatisfied
      status: "True"
      reason: BackupConfigurationVerified
    - type: ConsumerAccessReady
      status: "True"
      reason: ConnectionCheckPassed
~~~

**Ready không phải vĩnh viễn**. Nếu sau đó backup bị tắt hoặc binding bị mất, status hiện tại có thể chuyển <code>Degraded</code>; operation cấp phát trước đây vẫn có kết quả lịch sử <code>Succeeded</code>.

### 7.3. Mức độ tin cậy của quan sát

Provider báo “backup configured” không tự động chứng minh có thể phục hồi dữ liệu tới RPO cam kết. Secret object tồn tại chưa chứng minh workload có thể đọc; pod Running chưa chắc endpoint đáp ứng giao dịch nghiệp vụ. Định nghĩa Ready nên nói rõ **loại kiểm tra đã thực hiện**, **nguồn bằng chứng** và **giới hạn của kiểm tra**.

## 8. Ví dụ tích hợp ba lớp trong một resource

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  tenant: org-rental
  name: booking-data
  generation: 2
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 40
effective:
  resolvedDesiredGeneration: 2
  policyVersion: database-policy-v2
  capacity:
    allocatedGiB: 50
  backupPolicyRef: backup-policy:staging-standard
  networkProfileRef: network-profile:private-staging
status:
  phase: Provisioning
  observedGeneration: 1
  lastObservedAt: "2026-12-01T08:15:00Z"
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  observed:
    storageGiB: 25
  conditions:
    - type: SpecReconciled
      status: "False"
      reason: CapacityIncreasePending
    - type: ResourceAvailable
      status: "True"
      reason: ProviderAvailable
~~~

Desired **generation 2** yêu cầu tối thiểu 40 GiB; effective generation 2 đã chọn 50 GiB; observed mới phản ánh 25 GiB của **generation 1**. Tài nguyên có thể vẫn phục vụ ở cấu hình cũ, nhưng **không được nói yêu cầu mới đã hội tụ**.

Một portal tốt có thể hiển thị **“Đang nâng dung lượng; vẫn phục vụ bằng cấu hình cũ”**, thay vì chỉ “OK” hoặc “Lỗi”.

### 8.1. Generation không phải ETag

- **Generation:** thường tăng khi desired spec thay đổi.
- **Resource version/ETag:** có thể thay đổi khi bất kỳ phần nào của bản ghi được cập nhật; dùng cho optimistic concurrency.

Không mặc định hai giá trị tương đương. Khi caller PATCH spec, có thể dùng <code>If-Match</code> để tránh ghi đè cập nhật của người khác.

### 8.2. Generation cũng không thay effective revision

Nếu desired không thay đổi nhưng policy version mới làm effective backup policy đổi, <code>observedGeneration</code> có thể đã bằng desired generation mà **backend vẫn chưa đáp ứng effective target mới**. Do đó cần <code>effectiveRevision</code>, <code>policyRevision</code> hoặc cách liên kết tương đương.

~~~text
desiredGeneration        = 2
effectiveRevision        = 5
observedGeneration       = 2
observedEffectiveRevision = 4

Kết luận: desired của ứng dụng đã được xử lý,
nhưng effective policy revision 5 chưa được xác nhận.
~~~

## 9. Vòng lặp reconciliation: đưa thực tế về gần mục tiêu

~~~mermaid
flowchart TD
    EVENT["Spec đổi / policy đổi / periodic scan"] --> LOAD["Đọc desired + revision"]
    LOAD --> RES["Resolve effective + policy"]
    RES --> READ["Quan sát provider và binding"]
    READ --> DIFF{"Đáp ứng effective contract?"}
    DIFF -->|"Có"| READY["Cập nhật Ready/conditions theo revision"]
    DIFF -->|"Không"| CLASS["Phân loại chênh lệch & mức rủi ro"]
    CLASS -->|"Tự sửa an toàn"| PLAN["Lập kế hoạch idempotent"]
    PLAN --> APPLY["Thực thi + quan sát lại"]
    APPLY --> READ
    CLASS -->|"Cần approval"| WAIT["Blocked / WaitingForApproval"]
    CLASS -->|"Không khả thi"| FAIL["Unsatisfiable + reason"]
    READY --> NEXT["Đợi sự kiện hoặc chu kỳ sau"]
    WAIT --> NEXT
    FAIL --> NEXT
    NEXT --> EVENT
~~~

Mục tiêu của reconciliation là **hội tụ theo ngữ nghĩa contract**, không phải làm hai JSON giống nhau từng byte.

### 9.1. Pseudocode khái niệm

~~~typescript
// Pseudocode minh hoa, khong phai SDK hay controller production
async function reconcile(claimId: string): Promise<void> {
  const claim = await registry.getClaim(claimId);
  const desiredGeneration = claim.metadata.generation;
  const effective = await policy.resolve(claim.spec, claim.context);

  if (!effective.satisfiable) {
    await registry.setCondition(claimId, desiredGeneration, {
      type: "Ready",
      status: "False",
      reason: "UnsatisfiablePolicyOrCapability"
    });
    return;
  }

  const observed = await adapter.observe(claim.resourceInstanceRef);
  const comparison = compareContract(effective.target, observed);

  if (comparison.satisfied) {
    await registry.storeObservation(claimId, {
      desiredGeneration,
      effectiveRevision: effective.revision,
      observed,
      ready: true
    });
  } else if (comparison.requiresApproval) {
    await registry.setCondition(claimId, desiredGeneration, {
      type: "Ready",
      status: "False",
      reason: "ApprovalRequired"
    });
  } else {
    await adapter.applyIdempotently(effective.plan, claim.operationKey);
    await queue.reconcileLater(claimId);
  }
}
~~~

Đây là cấu trúc logic, chưa xử lý đầy đủ race, cancellation, retry, timeout, concurrent controller và audit. Một triển khai thật phải bảo vệ các thao tác đó và không đánh dấu observation của generation cũ thành bằng chứng cho generation mới.

### 9.2. So sánh theo ngữ nghĩa

~~~text
Desired:   minStorageGiB = 20
Effective: allocatedGiB  = 25
Observed:  storageGiB    = 25
=> Hợp lệ nếu class, quota và contract cho phép.

Desired:   engineMajorVersion = 16
Effective: engineMajorVersion = 16
Observed:  engineMajorVersion = 15
=> Không đạt compatibility, không Ready.
~~~

Cần bỏ qua khác biệt metadata vô hại; đồng thời kiểm tra chặt những constraint liên quan dữ liệu, quyền và khả năng tương thích.

### 9.3. Controller phải quan sát lại sau apply

Một API provider trả thành công có thể chỉ nghĩa là **đã nhận yêu cầu thay đổi**. Sau <code>apply</code>, controller phải đọc lại trạng thái, xác nhận config thực và chỉ cập nhật Ready khi hợp đồng đủ điều kiện.

## 10. Readiness, phase, condition và health

| Phase của claim | Ý nghĩa | Điều cần thể hiện |
| --- | --- | --- |
| **Pending** | Chưa đủ kết quả để tiến hành | Yêu cầu đã được nhận |
| **Planning** | Đang kiểm tra policy/placement | Chưa cấp phát |
| **Provisioning** | Backend đang tạo/sửa resource | Tiến độ và operation |
| **Configuring** | Đang thiết lập backup/network/binding | Provider có thể đã có instance |
| **Ready** | Các điều kiện sản phẩm đã được chứng minh | Có thể sử dụng theo contract |
| **Degraded** | Một phần cam kết hiện không đạt | Reason và tác động |
| **Blocked** | Cần thay đổi yêu cầu, approval hoặc xử lý capacity | Hành động khắc phục |
| **Deleting** | Đang thu hồi | Không cấp kết nối mới |
| **Deleted** | Đã thu hồi theo chính sách | Audit/tombstone và retention |

Một **phase** không đủ diễn đạt hết chi tiết. Nên có **conditions**:

- <code>True</code>: có bằng chứng điều kiện đạt.
- <code>False</code>: có bằng chứng điều kiện không đạt.
- <code>Unknown</code>: thiếu bằng chứng tin cậy ở thời điểm hiện tại.

Không đổi <code>Unknown</code> thành <code>True</code> chỉ vì quan sát lần trước tốt, cũng không coi <code>Unknown</code> là bằng chứng resource chắc chắn đã hỏng.

### 10.1. Định nghĩa Ready là hợp đồng sản phẩm

Với DatabaseClaim standard, Ready có thể yêu cầu:

1. Provider xác nhận instance đã tồn tại và hoạt động ở mức cần thiết.
2. Engine/version tương thích.
3. Storage đạt mức tối thiểu và effective class.
4. Backup, encryption và network policy đạt.
5. Consumer binding được thiết lập với danh tính phù hợp.
6. Connection check theo phạm vi đã công bố thành công.
7. Observation áp dụng cho desired/effective revision hiện tại và đủ mới.

Nếu chỉ kiểm tra “provider resource available” thì không nên hứa toàn bộ các điều kiện này đã được xác nhận.

### 10.2. Triển khai workload cần điều kiện riêng

Đối với Deployment, Ready có thể xét artifact digest, số replica available, probes, traffic routing, rollout và dependency bindings. Service lifecycle <code>active</code> không đồng nghĩa mọi deployment đang khỏe. Mỗi product class cần **định nghĩa Readiness và nguồn quan sát** phù hợp.

## 11. Eventual consistency và độ trễ quan sát

Trong hệ phân tán, sau khi desired được ghi, controller và provider có thể chưa kịp cập nhật. Một khoảng lệch là bình thường nếu API biểu diễn rõ.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Desired Registry
    participant Ctrl as Controller
    participant Prov as Provider
    Dev->>API: PATCH storage min 20 → 40
    API->>Store: Lưu generation 2
    API-->>Dev: Accepted + operationId
    Ctrl->>Store: Đọc generation 2
    Ctrl->>Prov: Yêu cầu cấp 50 GiB
    Prov-->>Ctrl: Đã nhận, đang xử lý
    Dev->>API: GET DatabaseClaim
    API-->>Dev: desired g2, effective 50, observed g1=25
    Prov-->>Ctrl: Đã cấp 50 GiB
    Ctrl->>Store: observedGeneration=2, Ready
    Dev->>API: GET DatabaseClaim
    API-->>Dev: Đã hội tụ theo generation 2
~~~

Ngay cả khi resource cũ còn phục vụ, cần cho biết **phiên bản mục tiêu mới chưa hoàn tất**.

### 11.1. Freshness là đặc tính của từng trường

Một repository owner có thể ít thay đổi, nhưng replica/health có thể thay mỗi giây. Backup restore test có lịch kiểm chứng riêng. Vì vậy <code>observedAt</code> và ngưỡng <code>stale</code> phải phù hợp từng loại bằng chứng; không có một TTL chung cho mọi condition.

### 11.2. Không lấy event làm nguồn chân lý duy nhất

Nếu event mất, desired vẫn phải được controller phát hiện qua scan hoặc cơ chế chuyển giao tin cậy (ví dụ outbox). Event nên là tín hiệu **cần reconcile lại**; source of truth của desired và observed phải được định nghĩa rõ.

### 11.3. Ngăn cập nhật lỗi thời

Nếu controller đang xử lý generation 2 thì developer đã gửi generation 3, kết quả từ generation 2 quay lại **không được** tự biến thành <code>Ready=True</code> cho generation 3. Có thể lưu observation thực tế của backend, nhưng readiness phải gắn đúng version.

## 12. Drift: phân biệt sai khác vô hại và sai khác cần xử lý

**Drift** là chênh lệch thực tế so với effective contract cần quan tâm. Không phải mọi sai khác đều là drift.

| Loại khác biệt | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Normal convergence lag** | Vừa tăng storage, provider đang xử lý | Theo dõi operation, timeout phù hợp |
| **Allowed normalization** | Min 20 GiB, provider cấp 25 GiB | Không báo lỗi nếu contract cho phép |
| **Configuration drift** | Backup bị tắt ngoài luồng | Tự sửa an toàn hoặc cảnh báo |
| **Policy drift** | Region không còn phù hợp quy tắc mới | Đánh giá impact, kế hoạch migration |
| **Capability drift** | Provider ngừng hỗ trợ một phiên bản | Xem roadmap hỗ trợ, chuyển đổi |
| **Runtime degradation** | Instance đúng cấu hình nhưng kết nối lỗi | Incident/health, không luôn phải đổi desired |
| **Stale observation** | Provider API không trả dữ liệu mới | Condition Unknown, khôi phục khả năng quan sát |
| **Unsatisfiable intent** | Các constraint không thể đồng thời đáp ứng | Blocked, lý do và đề xuất hợp lệ |

### 12.1. Có nên tự sửa mọi drift?

Không. Một thay đổi có thể ảnh hưởng dữ liệu, availability, security hoặc chi phí. Trước khi reconcile, cần xác định:

1. Sai khác thực sự vi phạm contract hay chỉ là allowed range?
2. Observation có đủ mới và đáng tin không?
3. Thao tác sửa có idempotent và an toàn không?
4. Có cần backup, approval, change window hoặc migration không?
5. Có manual override hợp lệ đang áp dụng không?
6. Nếu không thể sửa, controller có báo reason và next action không?

Trong sự cố, operator đôi khi phải thay cấu hình trực tiếp. Nếu controller lập tức hoàn tác thay đổi khẩn cấp, có thể làm sự cố nặng hơn. Nên có **emergency override** với owner, scope, lý do, thời hạn và audit.

### 12.2. Quản lý lỗi tạm thời

Provider có thể rate limit, timeout hoặc thiếu quota. Controller nên dùng backoff, giới hạn retry, quan sát lại và không tạo vô hạn tài nguyên khi kết quả tạo trước đó chưa rõ. Khi không thể tiến triển, trả condition <code>Blocked</code> hoặc operation error kèm reason, thay vì để người dùng chờ không có thông tin.

## 13. Policy đổi nhưng desired không đổi

Đây là trường hợp quan trọng dễ bỏ sót. Giả sử developer vẫn yêu cầu <code>class=standard</code>; đội platform nâng backup policy của class từ phiên bản 2 lên 3. Desired spec không đổi, nhưng effective target đã thay.

Có hai chiến lược cần công bố:

- **Pinned:** resource cũ giữ version đã chốt cho đến khi chủ động chuyển.
- **Continuously managed:** resource được cập nhật theo policy mới thông qua quy trình và guardrail đã định nghĩa.

Với thay đổi ảnh hưởng dữ liệu, downtime hoặc chi phí, policy có thể yêu cầu owner phê duyệt. Hệ thống cần biết **effectiveRevision** nào đang có hiệu lực và backend đã xác nhận revision nào.

~~~text
desiredGeneration         = 2
effectiveRevision         = 5
observedGeneration        = 2
observedEffectiveRevision = 4

=> Desired generation đã được xử lý,
   nhưng policy revision mới chưa được xác nhận.
~~~

**Chỉ so desiredGeneration và observedGeneration là chưa đủ** để chứng minh hội tụ khi nền tảng có thể thay đổi cấu hình hiệu lực độc lập với spec người dùng.

### 13.1. Các trường nên truy vết

| Trường | Ý nghĩa |
| --- | --- |
| <code>desiredGeneration</code> | Phiên bản yêu cầu người dùng hiện hành |
| <code>effectiveRevision</code> | Phiên bản mục tiêu sau policy/planner |
| <code>policyVersion</code> | Bộ policy được dùng để resolve |
| <code>observedGeneration</code> | Version desired mà controller đã quan sát/xử lý |
| <code>observedEffectiveRevision</code> | Effective revision đã có bằng chứng áp dụng |
| <code>lastObservedAt</code> | Thời điểm có bằng chứng |
| <code>conditions</code> | Các điều kiện đạt/chưa đạt/chưa xác định |

Tên field có thể khác trong triển khai thực tế; điều bắt buộc là semantics được ghi rõ và kiểm tra được.

## 14. Lỗi một phần, kết quả chưa rõ và trạng thái operation

Các trường hợp thường gặp:

- Provider từ chối do quota trước khi tạo instance.
- Instance tạo thành công nhưng IAM/binding thất bại.
- Adapter gửi lệnh nhưng timeout: không biết provider đã hoàn thành hay chưa.
- Resource đã Ready, sau đó backup hoặc network drift.
- Thao tác xóa bắt đầu, nhưng retention giữ dữ liệu thêm thời gian.

### 14.1. Phản hồi khi thay đổi bị chặn

~~~json
{
  "resourceId": "claim-7f2a",
  "desiredGeneration": 3,
  "effectiveRevision": 6,
  "observedGeneration": 2,
  "phase": "Blocked",
  "conditions": [
    {
      "type": "SpecReconciled",
      "status": "False",
      "reason": "QuotaExceeded",
      "message": "Backend chưa đủ quota để áp dụng dung lượng mới."
    }
  ],
  "nextActions": [
    { "action": "REQUEST_QUOTA", "label": "Yêu cầu tăng quota" },
    { "action": "REVISE_CAPACITY", "label": "Điều chỉnh nhu cầu dung lượng" }
  ],
  "operationId": "op-capacity-03"
}
~~~

Một lỗi xảy ra **sau khi Accepted** thuộc operation/resource status. Không nên biến lịch sử API đã tiếp nhận thành một response “schema invalid” giả.

### 14.2. Timeout không chứng minh thao tác thất bại

Nếu provider timeout sau lệnh tạo, controller phải đối chiếu operation token/external ID/labels hoặc đọc inventory trước khi tạo lại. Nếu chưa xác định được kết quả, <code>Unknown</code> là chính xác hơn <code>Ready=True</code> hoặc giả định instance không tồn tại.

### 14.3. Operation terminal và resource health

Operation <code>Succeeded</code>, <code>Failed</code> hoặc <code>Cancelled</code> là kết quả của một lần thực hiện. Resource có thể tiếp tục thay đổi sau khi operation terminal. Không chỉnh operation Succeeded hôm qua thành Failed chỉ vì hôm nay backend bị sự cố; hãy cập nhật observed health và incident.

## 15. Hợp đồng API: thể hiện rõ requested, effective và observed

Một response có thể trông như sau:

~~~http
GET /api/v1/database-claims/claim-7f2a HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "id": "claim-7f2a",
  "metadata": { "name": "booking-data", "generation": 2 },
  "spec": {
    "engine": { "family": "postgresql", "majorVersion": "16" },
    "class": "standard",
    "capacity": { "minStorageGiB": 40 }
  },
  "effective": {
    "resolvedDesiredGeneration": 2,
    "capacity": { "allocatedGiB": 50 },
    "backupPolicyRef": "backup-policy:staging-standard",
    "policyVersion": "database-policy-v2"
  },
  "status": {
    "phase": "Provisioning",
    "observedGeneration": 1,
    "observed": { "storageGiB": 25 },
    "conditions": [
      { "type": "SpecReconciled",
        "status": "False",
        "reason": "CapacityIncreasePending" }
    ],
    "lastObservedAt": "2026-12-01T08:15:00Z"
  },
  "links": {
    "operation": "/api/v1/operations/op-capacity-02"
  }
}
~~~

Một portal có thể giải thích: “Bạn yêu cầu tối thiểu 40 GiB; nền tảng chọn mức 50 GiB; hiện backend vẫn xác nhận 25 GiB. Cấu hình cũ đang phục vụ trong khi cập nhật tiếp tục.”

### 15.1. Tách quyền ghi và quyền đọc

Developer được sửa một số trường <code>spec</code> trong quyền cho phép. Policy/planner ghi effective; controller ghi observed. Các trường như provider ID, subnet và error diagnostics phải được lọc theo tenant/role. Không trả plaintext secret trong status; dùng secret references và workload identity được bảo vệ.

### 15.2. Trả thông tin trạng thái chưa biết một cách trung thực

Nếu provider đang unavailable, đừng trả observed cũ dưới nhãn “real-time”. Nên nêu <code>lastObservedAt</code>, condition <code>Unknown</code> hoặc cờ stale. Trạng thái hiện tại có thể chưa xác định dù lần kiểm tra trước tốt.

### 15.3. Lỗi và next action

Một contract tự phục vụ hữu ích có mã lỗi máy đọc được (ví dụ <code>CAPABILITY_UNAVAILABLE</code>, <code>POLICY_CONSTRAINT_VIOLATION</code>, <code>PROVIDER_OBSERVATION_UNAVAILABLE</code>) và gợi ý hành động. Đừng chỉ trả raw error từ provider vì có thể làm lộ thông tin nội bộ hoặc khiến developer phải hiểu kiến trúc backend.

## 16. Những thay đổi cần workflow riêng

Một thay đổi nhỏ về metadata có thể áp dụng đồng bộ; một thay đổi lớn có thể cần nhiều phase.

| Thao tác | Desired | Effective | Observed |
| --- | --- | --- | --- |
| Đổi tên hiển thị service | Tên mới | Quy tắc naming/alias được áp dụng | Catalog đã phản ánh; runtime không nhất thiết đổi |
| Tăng replica | Bounds hoặc replica intent mới | Policy min/max, workload class | Available replicas và rollout thực |
| Tăng database storage | Minimum mới | Mức cấp phát theo bậc/quota | Storage thực, thời điểm hoàn tất |
| Đổi database version | Version mục tiêu mới | Plan upgrade và điều kiện tương thích | Provider engine version, data validation |
| Chuyển backend | Nhu cầu logic có thể không đổi | Placement mới, migration plan | Instance/binding mới được xác nhận |
| Retire resource | Yêu cầu kết thúc sử dụng | Retention và kế hoạch deprovision | Consumer đã tháo, resource đã thu hồi |

### 16.1. Di chuyển backend không có nghĩa thay ID logic

Nếu PostgreSQL được chuyển từ provider A sang B, **Resource logic ID** của <code>booking-data</code> có thể giữ nguyên. Nhưng **ResourceInstance ID** mới cần tách biệt. Trong giai đoạn migration, cả instance cũ và mới có thể cùng tồn tại. Cần mô hình runtime bindings, nguồn dữ liệu, tiến độ chuyển và điều kiện bỏ instance cũ.

~~~mermaid
flowchart LR
    WANT["Desired: booking-data PostgreSQL 16"] --> EFF["Effective: backend B"]
    OLD["Instance A: đang phục vụ"] --> MOVE["Copy/replicate & validate"]
    EFF --> NEW["Instance B: đang tạo"]
    NEW --> MOVE
    MOVE --> CUT["Chuyển binding và traffic"]
    CUT --> VERIFY["Quan sát và xác nhận"]
    VERIFY --> DELETE["Thu hồi A theo retention"]
~~~

Không ghi đè provider ID cũ ngay khi B được tạo nếu A vẫn phục vụ traffic hoặc chứa dữ liệu cần giữ.

### 16.2. Xóa cũng phải qua desired/effective/observed

Developer có thể yêu cầu hủy claim, nhưng platform phải kiểm tra binding còn hoạt động, retention, backup và quyền. Effective xác định kế hoạch thu hồi hợp lệ; observed xác nhận provider đã xóa và dữ liệu được xử lý theo chính sách. Một response <code>202 Accepted</code> cho xóa không chứng minh resource biến mất ngay.

## 17. Nguồn chân lý trong kiến trúc có nhiều hệ thống

| Dữ liệu | Nguồn tham khảo | Cạm bẫy |
| --- | --- | --- |
| Desired spec | Git hoặc registry API theo mô hình đã chọn | Hai nguồn cùng ghi một field mà không có quy tắc |
| Effective target | Policy/planner có version | Provider console tự ghi đè policy |
| External ID & mapping | Controller inventory được đối soát | Dùng tên resource thay cho ID instance |
| Runtime observation | Provider/runtime API và telemetry | Dữ liệu status nhập tay trong catalog |
| Operation progress | Workflow/operation store | Dựa vào HTTP 202 để đo hoàn tất |
| Owner/organization | Team directory và workflow chuyển ownership | Email cá nhân làm source of truth |
| Policy | Policy repository/service | Không lưu version dùng để ra quyết định |

Nếu chọn GitOps, Git có thể là nguồn desired sau khi thay đổi được phê duyệt, còn registry là projection. Nếu API/registry là nguồn chính, Git có thể là kênh gửi ý định hoặc bản xuất. Phải có một **quy tắc ownership cho từng loại field** để tránh controller và người dùng sửa qua lại không ngừng.

### 17.1. Hai cấp đối soát

- **Catalog reconciliation:** service, component, owner, resource refs và metadata logic.
- **Infrastructure reconciliation:** instance, placement, quyền, binding, deployment và health thực tế.

Hai cấp có thể có độ trễ và điều kiện khác nhau. Khi lỗi, API nên cho biết ở cấp nào cần hỗ trợ.

## 18. Quy trình debug khi ba trạng thái không khớp

Khi developer báo “portal đã nhận nhưng tôi chưa dùng được database”, hãy kiểm tra theo thứ tự:

1. **Định danh:** đúng service, environment, claim, operation và instance chưa?
2. **Desired:** người dùng đã yêu cầu gì? Generation hiện tại bao nhiêu?
3. **Effective:** platform đã chấp thuận/chuẩn hóa gì? Policy version và placement nào?
4. **Observed:** controller xác nhận điều gì? Nguồn, timestamp, generation/revision?
5. **Conditions:** Provisioned, Backup, Network, ConsumerBinding đang True/False/Unknown?
6. **Operation:** còn chạy, đang retry, chờ approval hay terminal?
7. **Dependencies:** service/component binding đã được thiết lập đúng chưa?
8. **Provider:** external ID, quota, IAM, network, backup có khớp contract không?
9. **Hành động:** chờ, retry, replan, sửa spec, xin quota, mở approval hoặc incident?
10. **Ghi nhận:** cập nhật runbook, reason code và metrics để các lần sau tự xử lý.

### 18.1. Bảng chẩn đoán nhanh

| Dấu hiệu | Diễn giải | Hướng xử lý |
| --- | --- | --- |
| Desired mới, effective chưa có | Admission/planner chưa resolve | Xem schema, policy, capability |
| Effective đã có, observedGeneration cũ | Chưa hội tụ hoặc observation chậm | Theo operation/controller |
| 20 GiB desired, 25 GiB observed | Có thể là normalization hợp lệ | Xem contract và provenance |
| Engine version observed sai | Compatibility violation | Không Ready, điều tra backend |
| Instance tồn tại, BindingReady=False | Chưa sử dụng được | Kiểm tra IAM/network/identity |
| Observed quá cũ | Thiếu bằng chứng trạng thái hiện tại | Đánh dấu stale, khôi phục observer |
| Ready được ghi theo generation cũ | Không chứng minh spec mới | Hiển thị đang cập nhật |
| Policy version mới, observed revision cũ | Effective target chưa hội tụ | Reconcile theo policy version |
| Operation Succeeded nhưng runtime lỗi sau đó | Sự cố mới | Xử lý health/incident |
| Có manual override đang hiệu lực | Không tự hoàn tác mù quáng | Xem scope, expiry và rủi ro |

## 19. Bộ kiểm thử hợp đồng cho IDP

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tạo claim hợp lệ | API lưu desired, cấp generation/operation ID |
| Cloud chưa có instance | Observed Pending/Unknown, không Ready |
| Instance có nhưng binding thiếu | Provisioned=True, BindingReady=False |
| Min 20 GiB, actual 25 GiB theo class | Không báo drift nếu hợp đồng cho phép |
| Engine 16 mong muốn, actual 15 | Không Ready; reason compatibility |
| Desired gen 2, observed gen 1 | Không khẳng định gen 2 Ready |
| Policy mới đổi, desired không đổi | Theo effective revision độc lập |
| Provider timeout sau create | Tra inventory, không tạo duplicate |
| Provider unavailable khi observe | Condition Unknown/stale, có timestamp |
| Observation gen cũ đến trễ | Không ghi đè kết luận của gen mới |
| Manual override trong sự cố | Có audit/timebox, reconcile có kiểm soát |
| Xóa claim đang có consumer | Chặn hoặc chờ migration |
| Chuyển backend | Giữ ID logic, tạo instance ID mới |
| Client gửi status Ready | API từ chối observed-only field |
| Tenant khác truy vấn provider mapping | Từ chối theo authorization |
| Drift trên backup/network | Cảnh báo, tự sửa hoặc approval theo rủi ro |

Ngoài kiểm thử schema, nên chạy **contract tests**, kiểm thử controller/adapter và một hành trình golden path thực từ template tới workload dùng được resource. Một vài tình huống lỗi có thể được mô phỏng trong môi trường thử nghiệm để kiểm chứng status phản ánh đúng kết quả một phần.

## 20. Đo hiệu quả hội tụ và trải nghiệm developer

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
| --- | --- | --- |
| **Time to Ready** | Từ Accepted đến khi các điều kiện Ready được xác nhận | Tốc độ tự phục vụ thực tế |
| **Reconciliation latency** | Từ desired/effective revision mới đến khi observed hội tụ | Hiệu quả control loop |
| **Generation lag** | Chênh generation mới nhất và observedGeneration | Khả năng bắt kịp spec |
| **Effective revision lag** | Tỷ lệ resource chưa xác nhận policy revision mới | Tiến độ rollout policy |
| **Stale observation rate** | % observation quá ngưỡng tin cậy theo loại | Chất lượng khả năng nhìn thấy backend |
| **Drift rate** | % resource đang vi phạm effective contract | Tuân thủ và ổn định |
| **Auto-remediation success** | % drift được xử lý an toàn không cần ticket | Khả năng tự động hóa |
| **Blocked operation rate** | % request dừng vì quota, capability, approval | Ma sát self-service |
| **False Ready incidents** | Số lần Ready được công bố nhưng consumer không dùng được | Chất lượng hợp đồng Ready |
| **Time to diagnosis** | Từ phát hiện lỗi đến xác định reason | Chất lượng support |
| **Developer satisfaction** | Phản hồi sau khi cấp/sửa/xóa tài nguyên | Giá trị trải nghiệm thực |

Nên phân nhóm metric theo **resource class, environment, provider và loại thao tác**, tránh so trực tiếp database production có yêu cầu phê duyệt với preview sandbox. Kết hợp tỷ lệ và thời gian với reason code để biết độ trễ do policy đúng hay controller đang lỗi.

## 21. Thực hành: theo dõi DatabaseClaim qua nhiều thế hệ

**Bối cảnh:** service booking có component booking-api ở staging. Developer tạo PostgreSQL class standard; platform cấp storage theo bậc và quản lý backup/network.

| Sự kiện | Desired | Effective | Observed |
| --- | --- | --- | --- |
| T0: tạo claim | PostgreSQL 16, min 20 GiB, gen 1 | Chưa resolve | Chưa có instance |
| T1: admission | Gen 1 | 25 GiB, backup/network standard | Chưa có instance |
| T2: provider tạo | Gen 1 | Như T1 | PostgreSQL 16, 25 GiB, binding False |
| T3: binding xong | Gen 1 | Như T1 | 25 GiB, binding True, observed gen 1 |
| T4: yêu cầu tăng storage | Min 40 GiB, gen 2 | 50 GiB | Vẫn 25 GiB, observed gen 1 |
| T5: provider hoàn tất | Gen 2 | 50 GiB | 50 GiB, observed gen 2 |
| T6: policy backup đổi | Vẫn gen 2 | Policy revision mới | Backup còn theo revision cũ |
| T7: provider timeout | Vẫn gen 2 | Policy mới | Không đọc được trạng thái backup mới |

### 21.1. Nhiệm vụ

1. Với T0–T7, xác định khi nào claim có thể hiển thị Ready **cho mục tiêu mới nhất**.
2. Tại T2, giải thích vì sao instance tồn tại không có nghĩa consumer có thể dùng.
3. Tại T4, viết câu trạng thái cho portal thể hiện resource vẫn phục vụ bằng cấu hình cũ nhưng update chưa hoàn tất.
4. Tại T6, giải thích vì sao <code>observedGeneration=2</code> chưa đủ chứng minh đã đạt policy mới.
5. Tại T7, nên trả condition <code>Unknown</code> hay <code>False</code>? Khi nào từng giá trị hợp lý?
6. Viết quy tắc so sánh minimum storage, engine version và backup effective policy.
7. Đề xuất cơ chế khi operator tạm tắt backup trong emergency.
8. Chọn ba metric giúp phát hiện độ trễ hội tụ và trạng thái lỗi thời.

### 21.2. Hướng giải tham khảo

- T0–T2 chưa Ready vì thiếu observation/binding. T3 có thể Ready khi mọi điều kiện gen 1 đạt.
- T4 chưa Ready cho gen 2; có thể hiển thị **Serving previous generation** nếu cấu hình cũ còn phục vụ an toàn. T5 Ready cho gen 2.
- T6 cần theo dõi effectiveRevision/policyVersion vì desired generation không đổi.
- T7 thường là <code>Unknown</code> nếu không thể đọc dữ liệu; là <code>False</code> nếu đã có bằng chứng backup thực sự vi phạm.
- Storage hội tụ khi observed đáp ứng desired minimum **và** effective contract; engine major phải khớp đúng; backup phải được xác nhận theo policy revision hiện hành.
- Emergency override cần owner, phạm vi, audit, expiry và quyết định khi nào reconcile tiếp.
- Metrics có thể gồm time to Ready, reconciliation latency và stale observation rate.

### 21.3. Mini-exercise: đọc một response

~~~json
{
  "resourceId": "claim-7f2a",
  "desiredGeneration": 2,
  "effectiveRevision": 5,
  "observedGeneration": 2,
  "observedEffectiveRevision": 4,
  "phase": "Updating",
  "conditions": [
    {
      "type": "BackupPolicySatisfied",
      "status": "Unknown",
      "reason": "ProviderObservationUnavailable"
    }
  ],
  "nextActions": [
    {
      "action": "VIEW_OPERATION",
      "label": "Xem tiến độ áp dụng backup policy"
    }
  ]
}
~~~

Kết luận: desired gen 2 đã được xử lý nhưng policy revision 5 **chưa được quan sát xác nhận**; không tự tuyên bố toàn bộ tài nguyên Ready chỉ vì observedGeneration đã bằng desiredGeneration.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** API trả 202 Accepted có nghĩa cloud provider đã cấp tài nguyên chưa?  
**Đáp án:** Chưa chắc. API đã nhận xử lý, cần theo dõi operation và observed.

**Câu 2.** Desired tối thiểu 20 GiB, effective và observed 25 GiB. Đây có luôn là drift?  
**Đáp án:** Không, nếu contract minimum cho phép mức cấp theo bậc.

**Câu 3.** Controller lưu last-applied bằng effective target. Resource chắc chắn đã Ready chưa?  
**Đáp án:** Chưa. Phải quan sát lại backend và điều kiện sử dụng.

**Câu 4.** ObservedGeneration nhỏ hơn desired generation nhưng Ready=True. Có tin kết quả đó cho yêu cầu mới?  
**Đáp án:** Không. Bằng chứng có thể chỉ liên quan đến generation cũ.

**Câu 5.** Policy backup đổi trong khi desired không đổi. Nên theo dõi gì?  
**Đáp án:** Effective/policy revision và observation tương ứng.

**Câu 6.** Provider timeout lúc đọc status có nghĩa instance hỏng?  
**Đáp án:** Không. Có thể chỉ thiếu khả năng quan sát, cần ghi Unknown/stale và thử lại.

**Câu 7.** Database instance có thật nhưng binding chưa cấu hình. Claim có Ready?  
**Đáp án:** Không nếu contract Ready yêu cầu kết nối consumer.

**Câu 8.** Developer có quyền tự gửi status Ready trong manifest?  
**Đáp án:** Không. Status thuộc nguồn quan sát có thẩm quyền.

**Câu 9.** Drift nào cũng phải được controller tự sửa ngay?  
**Đáp án:** Không. Có thay đổi rủi ro cao cần approval, change window hoặc emergency override.

**Câu 10.** Service lifecycle active nhưng deployment production Degraded. Có cần chuyển service sang retired?  
**Đáp án:** Không. Lifecycle và runtime health là hai lớp khác nhau.

**Câu 11.** So nguyên JSON effective và observed đã đủ xác định drift?  
**Đáp án:** Không. Cần so theo ngữ nghĩa contract, allowed ranges và generation/revision.

**Câu 12.** Vì sao cần lastObservedAt và source?  
**Đáp án:** Để biết bằng chứng đến từ đâu, có còn mới và phù hợp mục tiêu hiện tại không.

## 23. Tổng kết

**Desired state** ghi điều mà developer hoặc một chủ thể được phân quyền muốn đạt. **Effective state** ghi mục tiêu cụ thể đã được nền tảng chấp thuận sau default, policy và capability. **Observed state** ghi điều thực tế được xác nhận từ provider, runtime và binding. Ba lớp cần được diễn giải riêng, gắn với ID logic/instance, generation và effective revision, provenance, conditions và thời gian quan sát.

Sự khác biệt giữa chúng có thể là **độ trễ hội tụ hợp lệ**, một **default đã công bố**, một **thay đổi chờ phê duyệt**, **configuration drift**, **policy update** hoặc **mất khả năng quan sát**. Controller tốt phân loại đúng, tự sửa chỉ khi an toàn và trả reason/next action hữu ích. Portal và API không được đồng nhất **Accepted** với **Ready**, cũng không đưa quan sát của generation cũ thành bằng chứng cho mục tiêu mới.

Nhờ mô hình này, **service catalog** phản ánh đúng ý định và thực tế, **template** tạo khai báo chuẩn, **self-service API** có trạng thái đáng tin, guardrail được thực thi và kiểm chứng, còn đội platform có dữ liệu đo thời gian hội tụ, drift, lỗi và ma sát trong hành trình từ yêu cầu tới năng lực sử dụng được. Đó là một nền tảng thiết yếu để vận hành Internal Developer Platform như một sản phẩm nội bộ.
