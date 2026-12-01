# Áp dụng chính sách tại lúc yêu cầu, lúc thực thi và trong quá trình vận hành

## 1. Bài toán: quyết định đúng hôm nay có còn đúng khi tài nguyên được tạo?

**Internal Developer Platform (IDP)** giúp các nhóm lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua **golden paths** có kiểm soát. Một thao tác tạo database tưởng như đơn giản có thể đi qua nhiều hệ: developer portal/CLI, self-service API, identity directory, service catalog, policy engine, quota ledger, approval, workflow queue, IaC runner, cloud API, GitOps, Kubernetes và monitoring.

Vấn đề nảy sinh khi **thời điểm gửi yêu cầu** không trùng với **thời điểm gây tác động thật**. Giả sử:

- Lúc 09:00, developer thuộc team checkout gửi yêu cầu tạo PostgreSQL staging. Policy cho phép profile nhỏ, quota còn một slot.
- Lúc 09:03, operation đã vào queue nhưng cloud provider chậm; request mới ở trạng thái ACCEPTED, chưa tạo resource.
- Lúc 09:08, chủ sản phẩm tạm khóa tenant checkout vì một sự cố bảo mật.
- Lúc 09:10, worker lấy job ra và chuẩn bị gọi cloud API. Nếu worker tin hoàn toàn kết quả permit lúc 09:00, nó có thể tạo tài nguyên trái quyết định hiện hành.
- Lúc 09:20, giả sử resource cuối cùng được tạo. Một operator ngoài luồng đổi cấu hình để database trở thành public. Chính sách cho phép lúc yêu cầu không giúp phát hiện hay sửa sai lệch vận hành này.

Do đó, bài học **“Áp dụng chính sách tại lúc yêu cầu, lúc thực thi và trong quá trình vận hành”**, thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, tập trung vào **ba thời điểm thực thi chính sách bổ sung cho nhau**:

1. **Request-time/admission policy:** có nên nhận ý định này từ chủ thể này, với tenant/resource/profile đã chọn?
2. **Execution-time policy:** ngay trước side effect, việc thực thi vẫn hợp lệ không, và worker/provider có bị giới hạn bằng quyền kỹ thuật tương ứng không?
3. **Runtime/continuous policy:** tài nguyên sau khi tạo có tiếp tục phù hợp chính sách, nguồn mong muốn và những điều kiện vận hành được yêu cầu không?

Ba pha cần một mô hình **identity, ownership, policy version, resource binding và audit** nhất quán, nhưng mỗi pha xử lý các loại bằng chứng và lỗi khác nhau. Không nên chỉ chạy một rule rồi sao chép kết quả PERMIT mãi mãi.

**Sau bài này**, người học có thể thiết kế điểm thực thi (Policy Enforcement Points), chính sách theo giai đoạn, quy tắc re-evaluation, quota/approval, hành vi khi authority không khả dụng, đối soát drift, quy trình ngoại lệ và bộ kiểm thử cho một IDP đa nhóm.

> **Nguyên tắc xuyên suốt:** Một yêu cầu được chấp nhận không có nghĩa side effect đã xảy ra; một tài nguyên đã được cấp không có nghĩa nó luôn tuân thủ; một điều kiện tuân thủ đã đạt hôm qua không chứng minh nó còn đúng hôm nay.

## 2. “Chính sách” là gì trong một IDP đa nhóm?

Chính sách là **quy tắc có thẩm quyền** xác định hành động nào được phép, bị cấm hoặc cần điều kiện bổ sung trên một chủ thể và tài nguyên cụ thể. Nó không chỉ là một file cấu hình hay một quy tắc hiện nút trên portal.

Một quyết định có thể phụ thuộc vào:

| Nhóm thuộc tính | Ví dụ | Nguồn có thẩm quyền thường dùng |
| --- | --- | --- |
| Subject/actor | Developer, CI bot, platform operator | Identity provider, workload identity |
| Membership và grant | Thuộc team nào, role trong product tenant | Directory + access-grant registry |
| Tenant hierarchy | Organization → product → team | Tenant registry |
| Action | service.create, database.resize, deployment.promote | Capability catalog, API contract |
| Resource ownership | Database thuộc tenant, service, môi trường nào | Resource registry/bindings, catalog write source |
| Environment | dev, staging, production | Validated service/environment mapping |
| Template/profile | http-api v2, postgres-small/ha | Versioned template/capability registry |
| Security obligations | Encryption, private networking, backups | Security/policy registry |
| Capacity/quota | Số DB, storage GiB, concurrent jobs | Transactional quota ledger |
| Cost/budget | Dự báo chi phí và hạn mức được phê duyệt | Budget authority, pricing model |
| Approval | Người duyệt, scope và hiệu lực | Approval system được chỉ định |
| Observed state | Resource tags, encryption status, workload readiness | Provider/Kubernetes/observer |

### 2.1. Phân biệt bốn loại quy tắc

- **Authorization:** ai có quyền làm gì trên tài nguyên nào.
- **Admission/governance:** profile, region, template, quota, approval hoặc chi phí có hợp lệ để nhận một thay đổi hay không.
- **Configuration/compliance:** tài nguyên có được mã hóa, backup, phân đoạn mạng, ghi nhãn và thiết lập đúng tiêu chuẩn không.
- **Operational safety:** một thay đổi có đủ điều kiện tiếp tục không: health gates, change freeze, circuit breaker, sự cố production, retention trước khi xóa?

Các quy tắc thường kết hợp nhưng **không thay thế nhau**. Một người có quyền deploy production vẫn có thể bị chặn vì image không có provenance hợp lệ hoặc deployment đang trong freeze. Một resource mã hóa đúng không chứng minh caller được phép sở hữu nó.

### 2.2. Quyết định không nhất thiết là nhị phân

Một API chính sách hữu ích có thể trả:

- **PERMIT:** chấp nhận trong phạm vi đã được xác minh.
- **DENY:** không đáp ứng điều kiện, kèm reason code.
- **REQUIRES_APPROVAL:** có thể tiếp tục sau một quyết định có thẩm quyền.
- **PERMIT_WITH_OBLIGATIONS:** được phép nếu quota được reserve, labels được gắn, encryption được bật hoặc verification bắt buộc thành công.
- **INDETERMINATE/ERROR:** chưa thể xác minh vì dữ liệu thiếu, stale hoặc service policy lỗi; **không đồng nhất với PERMIT**.

Một bộ phận có thể đặt các trạng thái nội bộ khác, nhưng cần giữ rõ **kết quả ra quyết định**, **điều kiện phải thực thi** và **lỗi khi không đủ bằng chứng**.

## 3. Ba pha thực thi chính sách: bảng so sánh

| Chiều so sánh | Khi yêu cầu (request/admission) | Khi thực thi (execution) | Khi vận hành (runtime/continuous) |
| --- | --- | --- | --- |
| Câu hỏi | Có nên nhận ý định? | Có được gây side effect này ngay bây giờ? | Tài nguyên có tiếp tục phù hợp không? |
| Điểm thực thi | Self-service API, form submission backend, PR/CI gate | Workflow worker, IaC plan/apply gate, GitOps/CD gate, provider IAM | Kubernetes admission/controller, cloud policy scanner, GitOps reconciler, runtime security/monitoring |
| Dữ liệu chính | Verified actor, tenant grants, profile, quota, budget, approval | Operation snapshot, resource binding, grants/policy còn hiệu lực, plan, target scope | Desired + observed state, current policy, ownership, drift evidence |
| Phản hồi chính | Deny, approval, accepted operation | Execute, pause, replan, fail/needs attention | Compliant, violation, unknown, remediation |
| Tính nhất quán | Authority đủ mới, quota atomic | Chống TOCTOU, idempotency và recheck | Eventual consistency có freshness/lastObservedAt |
| Lỗi đặc trưng | Stale membership, quota race, policy outage | Permission revoked, plan drift, timeout sau side effect | Config drift, resource ngoài IDP, observer outage |
| UX | Lý do được/không được tạo | Tiến độ và bước chờ hoặc bị chặn | Sức khỏe và trạng thái tuân thủ hiện tại |
| Audit | Ai đã xin, policy nào đã cho phép | Ai/worker nào đã làm, quyền và plan gì | Ai/sự kiện nào tạo drift, đã xử lý ra sao |

**Điều kiện thiết kế:** backend có thể gom các vai trò vào một service hoặc phân thành nhiều service, nhưng những **trách nhiệm logic** vẫn phải hiện diện. Thêm một policy engine trung tâm không tự tạo an toàn nếu điểm thực thi ở cloud, GitOps hoặc database bỏ qua kết quả của nó.

### 3.1. Phân biệt operation history và compliance hiện tại

- **Operation SUCCEEDED:** một yêu cầu đã đạt completion conditions đã cam kết ở thời điểm kết thúc.
- **Resource COMPLIANT:** resource đang đáp ứng chính sách được đánh giá theo phiên bản/phạm vi và bằng chứng gần nhất.
- **Runtime HEALTHY:** ứng dụng/tài nguyên hoạt động theo những chỉ số readiness/telemetry.

Ba trạng thái này **không đồng nghĩa**. Một database tạo thành công tuần trước có thể bị đổi cấu hình public hôm nay; operation cũ vẫn SUCCEEDED, nhưng compliance hiện tại phải thành VIOLATION.

## 4. Thiết kế PEP, PDP, PIP và nguồn có thẩm quyền

Một mô hình policy architecture thường phân biệt:

- **Policy Enforcement Point (PEP):** nơi chặn, cho phép hoặc áp nghĩa vụ. Ví dụ IDP API, worker trước provider call, IaC plan gate, Kubernetes admission hoặc provider IAM.
- **Policy Decision Point (PDP):** nơi đánh giá quy tắc và đưa quyết định. Có thể là một policy service, thư viện đánh giá có quản lý phiên bản, hoặc cơ chế chính sách của hệ đích.
- **Policy Information Point (PIP):** nơi lấy các thuộc tính cần đánh giá, như directory, catalog write model, tenant registry, resource inventory, quota ledger.
- **Policy Administration/Registry:** nơi policy được định nghĩa, phê duyệt, version, rollout và thu hồi.

Không nhất thiết phải xây mọi thành phần thành một microservice. Quan trọng hơn là **PEP nào tin dữ liệu nào, recheck khi nào, ai được thay đổi policy, và cách audit decision**.

~~~mermaid
flowchart TD
    Dev["Portal / CLI / CI bot / Git PR"] --> Gate["Request PEP: IDP API hoặc PR gate"]
    Gate --> PDP["Versioned policy decision"]
    Dir["Identity, team grants"] --> PDP
    Tenant["Tenant + resource ownership"] --> PDP
    Rules["Policy registry + exceptions"] --> PDP
    Quota["Quota reservation authority"] --> Gate
    PDP --> Gate
    Gate --> Ops["Durable operation + intent + audit"]
    Ops --> WF["Workflow/orchestrator"]
    WF --> ExecGate["Execution PEP: plan/step gate"]
    ExecGate --> PDP
    ExecGate --> Adapter["Scoped provider adapter / IaC / GitOps"]
    IAM["Provider IAM / admission controls"] --> Adapter
    Adapter --> Resource["Cloud / Kubernetes resources"]
    Resource --> Observer["Observer: actual state + revision"]
    Rules --> RuntimeGate["Runtime/compliance policy"]
    Observer --> RuntimeGate
    RuntimeGate --> Findings["Compliance findings / remediation proposal"]
    Findings --> Ops
    Findings --> Query["Authorized catalog + operation status"]
~~~

Đường policy decision trong sơ đồ là **logic chung**. Có thể có PDP gần API, controller riêng và cloud-native guardrails cùng thực thi. Nếu policy engine tập trung bị lỗi, các PEP phải có **hợp đồng fail-safe rõ ràng**, không tự cho phép mọi thao tác.

### 4.1. Phân quyền dữ liệu ở PIP

PDP không nên lấy **ownerTeam** và **userRole** trực tiếp từ payload frontend rồi tin là thật. Người dùng có thể chọn target tenant qua URL, nhưng quyết định dựa trên **định danh chủ thể và quan hệ grant đã được xác minh**. Một catalog search index là bản chiếu tiện cho UI, không thay directory/entitlement/quota authority.

### 4.2. Quyền enforcement tại hệ đích

Nếu workflow API cho phép tạo DB staging nhưng worker có global cloud-admin role, một lỗi lập trình có thể tạo DB production. Cần **defense in depth** bằng provider account, IAM role, region, workspace, namespace, network và admission controls. PEP trên API và quyền cloud phải bổ sung nhau.

## 5. Context của một yêu cầu và chuỗi bằng chứng

Mỗi action có side effect cần một **validated tenant context** kèm nguồn gốc dữ liệu. Ví dụ developer ở team checkout-backend muốn tạo PostgreSQL staging cho service checkout-api:

~~~json
{
  "subject": {
    "principalId": "user-741",
    "principalType": "human",
    "authenticatedBy": "organization-oidc"
  },
  "target": {
    "tenantId": "tnt-checkout",
    "serviceId": "checkout/checkout-api",
    "ownerTeamId": "team-checkout-backend",
    "environment": "staging",
    "logicalResourceId": "tnt-checkout/checkout-api/staging/postgres"
  },
  "requestedAction": "managed_postgres.create",
  "requestedProfile": "postgres-small",
  "requestedTemplateVersion": "managed-postgres@4.1.0",
  "expectedDesiredRevision": "db-spec-v7"
}
~~~

Những trường như tenantId/ownerTeamId trong request là **đề nghị về target**, phải được xác minh bằng tenant registry, service metadata authority và grants. Backend không có quyền suy ra user được phép chỉ vì user đã chọn đúng ID.

### 5.1. Bằng chứng nên được đóng gói thế nào?

Một operation bền vững có thể lưu:

- **Actor context:** principal ID, user/bot, team membership reference ở lúc request, on-behalf-of subject nếu có.
- **Tenant/resource scope:** immutable tenant ID, parent lineage hoặc reference, logical resource ID, environment, provider/account mapping.
- **Intent:** action, profile, input digest, template/module version, desired revision.
- **Policy evidence:** decision ID, policy bundle version/hash, reason, obligations, evaluatedAt, expiry nếu có.
- **Quota/budget:** reservation ID, cost estimate reference, pricing version, approval ID/scope.
- **Execution:** checkpoint, step ID, run ID, service identity, external resource ID, observed state.
- **Audit:** correlation ID, timestamps, changes of decision, người duyệt/can thiệp.

**Không lưu tokens, passwords hoặc full secret values** vào operation database, event payload, logs hoặc developer portal. Worker lấy credential riêng theo service identity, tốt nhất có scope và tuổi thọ ngắn.

### 5.2. Dùng bằng chứng thế nào?

Policy evidence là **lịch sử quyết định** và giúp replay/audit. Nó **không tự động là chứng chỉ cấp quyền vĩnh viễn**. Worker phải xem rules về expiry và re-evaluation trước bước có side effect; provider cũng kiểm soát scope qua IAM.

## 6. Pha 1 — xác thực và admission tại lúc gửi yêu cầu

Pha request-time cung cấp phản hồi nhanh: request hợp lệ, được phép, cần phê duyệt hay bị từ chối?

### 6.1. Một pipeline admission đề xuất

1. **Authenticate** người dùng/workload bằng nguồn tin cậy; kiểm tra issuer, audience, expiry và scope.
2. **Resolve tenant** từ target và grants; phân biệt user là thành viên team, owner service hay SRE có delegation.
3. **Validate request schema:** input types, profile, environment, template version, logical IDs.
4. **Check entitlement:** tenant được phép dùng capability/profile/region/provider nào?
5. **Apply organization/product/team guardrails:** encryption, backups, network, retention, data residency và approval.
6. **Check quota and budget policy:** quota tại các scope, hard/soft limits, estimated cost và requirements.
7. **Reserve quota atomically** hoặc áp cơ chế admission bảo đảm concurrency.
8. **Persist intent và policy evidence** vào operation store bền vững, cùng outbox nếu workflow bất đồng bộ.
9. **Return operation ID hoặc deny có lý do**, không thực hiện side effect dài trong HTTP handler.

### 6.2. Hợp đồng API và các loại kết quả

~~~http
POST /v1/tenants/tnt-checkout/databases HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-db-staging-v7
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "profile": "postgres-small",
  "region": "approved-region-1",
  "templateVersion": "managed-postgres@4.1.0"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-710
Content-Type: application/json

{
  "operationId": "op-710",
  "status": "PENDING",
  "target": "tnt-checkout/checkout-api/staging/postgres",
  "policyDecisionRef": "decision-220",
  "quotaReservationRef": "reserve-305"
}
~~~

Đây là endpoint giả định. **202 Accepted** chỉ chứng minh operation đã được nhận theo hợp đồng durability; không chứng minh provider đã tạo resource. Với request cần approval, có thể trả 202 kèm operation WAITING_APPROVAL hoặc một approval-request resource riêng, miễn semantics rõ.

### 6.3. Phân loại lỗi admission

| Tình huống | Ví dụ error code | Kết quả hợp lý |
| --- | --- | --- |
| Không xác thực | UNAUTHENTICATED | Yêu cầu login/token hợp lệ |
| Không có grant trên tenant | TENANT_ACCESS_DENIED | Deny, không gọi provider |
| Profile không được phép | CAPABILITY_NOT_ENTITLED | Deny với danh sách lựa chọn hợp lệ theo quyền |
| Quota hết | TENANT_QUOTA_EXCEEDED | Không reserve; đề xuất cleanup/increase |
| Request cần approval | APPROVAL_REQUIRED | Tạo yêu cầu hoặc chờ người phê duyệt |
| Budget không đủ theo chính sách | BUDGET_ADMISSION_DENIED | Deny request tăng chi phí, giữ đường cleanup |
| Policy authority unavailable | POLICY_INDETERMINATE | Dừng an toàn cho hành động nhạy cảm |
| Target resource đang được tạo | RESOURCE_CONFLICT / IN_PROGRESS | Trả operation liên quan hoặc conflict có hướng dẫn |
| Payload sai | VALIDATION_FAILED | Trả field errors, không giữ quota |

Các mã là ví dụ; HTTP status cần được xác định trong API contract, không phải mọi error đều bắt buộc map về một mã duy nhất.

### 6.4. Portal không phải PEP đáng tin duy nhất

Portal có thể ẩn các profile bị cấm hoặc giải thích approval, nhưng **CLI, CI bot, ChatOps và API client** đều phải đi qua backend checks. Cùng action phải được áp guardrails, quota và error semantics nhất quán, dù cách hiển thị khác nhau.

## 7. Pha 1 cần đúng cả khi nhiều request cạnh tranh quota

Một rule như “nếu số database hiện tại nhỏ hơn 10 thì cho tạo” không an toàn nếu hai request chạy đồng thời.

### 7.1. TOCTOU ở quota

**Time-of-check-to-time-of-use (TOCTOU)** xảy ra khi điều kiện được xác minh tại thời điểm A, nhưng trước khi dùng kết quả tại B, dữ liệu đã đổi. Hai request cùng nhìn thấy “còn một slot” và cùng create sẽ vượt giới hạn.

**Quota ledger** cần một thao tác **reserve-if-capacity nguyên tử**, trên các scope có liên quan:

- Organization total.
- Product tenant.
- Team hoặc service scope.
- Environment/resource class.
- Provider account capacity nếu được quản trị như một pool chung.

Nếu một scope hết quota, transaction không giữ một phần reservation ở scope khác.

### 7.2. Reservation state

Một mô hình đủ rõ gồm:

- **RESERVED:** capacity giữ cho request chưa thực thi xong.
- **ACTIVE:** resource được xác nhận tồn tại và đang chiếm usage.
- **RELEASING:** đã yêu cầu xóa; chưa xác nhận vắng mặt.
- **RELEASED:** đã giải phóng hợp lệ.
- **UNCERTAIN:** provider có thể đã tạo/xóa nhưng chưa xác minh.

Nếu operation thất bại sau khi DB đã được tạo, quota **không tự giải phóng** vì trạng thái operation FAILED. Cần cleanup hoặc ownership transfer có bằng chứng.

### 7.3. Quota ledger và operation store là hai nguồn dữ liệu khác nhau?

Nếu cùng database/transaction có thể ghi reservation và operation/outbox nhất quán. Nếu là hai hệ riêng, cần protocol cụ thể:

1. Reserve với semantic idempotency key, TTL và operation link.
2. Persist operation.
3. Nếu persist thất bại, compensate/release khi có bằng chứng chưa có side effect.
4. Nếu API crash giữa các bước, reconciler tìm reservation không có operation và giải quyết sau khi đối chiếu.
5. Nếu operation accepted, worker không được chạy khi reservation không hợp lệ theo rule đã chọn.

Một HTTP call Reserve rồi một HTTP call Create không biến hai hệ thành một transaction ACID. Không tuyên bố **exactly once** nếu chỉ có message queue và retry.

## 8. Pha 1 cần quản lý policy version và approval scope

Với một golden path chạy lâu, kết quả permission tại request time cần audit được theo policy version.

~~~json
{
  "decisionId": "decision-220",
  "operationId": "op-710",
  "phase": "REQUEST_ADMISSION",
  "evaluatedAt": "2026-12-01T09:00:00Z",
  "policyBundleRef": "org-guardrails@v12",
  "tenantPolicyRef": "checkout-tenant@v7",
  "principalGrantRef": "grant-checkout-dev@rev31",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "reason": "STAGING_PROFILE_ALLOWED",
  "obligations": [
    "HOLD_ATOMIC_QUOTA_RESERVATION",
    "ENCRYPT_DATABASE",
    "PRIVATE_NETWORK_ONLY",
    "VERIFY_DATABASE_READY"
  ]
}
~~~

Ví dụ trên chỉ là schema học thuật. **Policy version** giúp truy vết vì sao request được nhận nhưng không mặc nhiên quyết định policy nào phải áp ở mọi bước tiếp theo.

### 8.1. Approval là một tài nguyên có scope

Approval nên có:

- Operation/target và action được duyệt.
- Tenant, environment, resource profile và maximum capacity.
- Expected revision/input digest.
- Người phê duyệt, lý do và thời điểm.
- Expiry, khả năng dùng một lần hoặc giới hạn số lần.
- Policy version/exception nào được phép.
- Recheck bắt buộc khi target hoặc policy thay đổi quan trọng.

Một approval cho postgres-small staging **không thể tự dùng** để create postgres-ha production bằng cách sửa profile trong message queue.

### 8.2. Phân biệt pin version và freeze policy

**Pin version** của template, module và intent để workflow chạy đúng cấu hình đã duyệt; **không nên freeze tất cả security guardrails vô thời hạn**. Ví dụ một policy cấm public database được ban hành do lỗ hổng nghiêm trọng có thể phải áp cho cả operation đang chờ.

## 9. Pha 2 — thực thi chính sách trước side effect

Worker nhận một operation PENDING sau vài phút hoặc vài giờ. Ở thời điểm này, môi trường đã có thể thay đổi:

- User rời team hoặc token bị thu hồi.
- Tenant bị suspend hoặc đổi owner.
- Quota reservation hết hạn.
- Ngân sách/approval không còn đủ hiệu lực.
- Profile/region bị ngừng hỗ trợ.
- Provider account mapping được cập nhật.
- IaC plan khác với intent.
- Security policy mới cấm một cấu hình.

**Một lỗi thiết kế phổ biến** là worker chỉ đọc boolean Permit đã lưu trong operation rồi chạy cloud API bằng credential quyền rộng.

### 9.1. Execution gate

Trước bước có tác động thật, worker nên:

1. Load operation đã commit và validated context từ source bền vững.
2. Claim bằng lease/checkpoint/optimistic concurrency để ngăn worker khác thực thi trái phép.
3. Kiểm tra trạng thái operation, cancel/freeze và idempotency.
4. Xác minh resource binding, tenant ownership, environment và account mapping.
5. Kiểm tra quota reservation/approval còn hiệu lực theo policy.
6. Re-evaluate **những quy tắc cần dữ liệu hiện hành**; kiểm tra security prohibitions mới.
7. Xác minh input digest, template/module version và expected desired revision không đổi.
8. Áp provider IAM và target constraints.
9. Chạy action idempotent hoặc observe-before-retry nếu side effect trước chưa rõ.
10. Checkpoint kết quả với external ID, effective policy/approval và timestamps.

Không phải mỗi bước đọc log nhỏ đều cần gọi policy service. Nên phân loại **risk của side effect** để quyết định gate: tạo DB, thay IAM, mở public endpoint hoặc xóa production đòi hỏi kiểm tra mạnh hơn một bước gửi thông báo.

### 9.2. Phân biệt đã được phép tạo operation và được phép chạy bước

Operation có thể còn hợp lệ như **lịch sử yêu cầu**, nhưng step sắp làm bị chặn vì tenant đã suspend. Không xóa operation; chuyển trạng thái như WAITING_POLICY, BLOCKED_POLICY_CHANGED, NEEDS_APPROVAL hoặc NEEDS_ATTENTION theo state machine đã công bố, kèm reason. Developer cần biết không phải “API nhận sai”, mà điều kiện thực thi **đã thay đổi**.

## 10. Quy tắc re-evaluation: giữ ý định, cập nhật quyền

Không thể áp một đáp án “luôn dùng policy mới nhất” hoặc “luôn dùng policy lúc request” cho mọi rule. Cần chia thành nhóm.

| Loại điều kiện | Chiến lược thường hợp lý | Lý do |
| --- | --- | --- |
| Template/module version đã chọn | Pin vào operation, thay qua new revision/approval | Tránh đổi mã thực thi giữa workflow |
| Input/resource logical ID | Bất biến hoặc thay đổi có optimistic version | Chống lệnh đổi target sau khi permit |
| Security cấm public DB mới ban hành | Re-evaluate trước side effect, có thể stop | Guardrail khẩn cấp phải có hiệu lực |
| Tenant suspension | Re-evaluate trước write quan trọng | Tenant hiện không được phép tăng tài nguyên |
| User membership thu hồi | Quy tắc rõ theo loại action: recheck quyền hiện hành hoặc mandate delegated approval | Không để permit quá hạn thành quyền vĩnh viễn |
| Quota reservation | Kiểm tra reservation ID/expiry/concurrency và thực trạng usage | Capacity có thể đã thay đổi |
| Approval | Check scope, TTL, approval revocation và expected input | Tránh dùng approval cho thay đổi mới |
| Budget forecast | Có thể re-evaluate theo risk/tolerance và kỳ dữ liệu | Chi phí thay đổi; tránh giữ chỗ vô hạn |
| Resource encryption/region | Recheck ở plan và provider/admission | Bắt buộc khớp cấu hình thực |
| Service health gate | Dùng observed state đủ mới ngay trước rollout | Trạng thái khi request có thể đã cũ |
| Cleanup retention | Kiểm tra hiện hành ngay trước delete | Dữ liệu mới có thể xuất hiện sau request |

### 10.1. Giới hạn của re-evaluation đối với operation kéo dài

Một workflow provisioning có thể có nhiều bước: tạo repo, cấp DB, cập nhật Git, triển khai và test. Nếu policy thay đổi sau khi DB đã tạo, không thể “hủy quá khứ”. Cần **phân biệt bước đã hoàn tất, bước chưa thực thi và tài nguyên còn tồn tại**, rồi chọn pause, remediation, compensation hoặc manual review. Không tự xóa DB có dữ liệu chỉ vì rule mới không cho phép tạo DB loại đó nữa.

### 10.2. Quy tắc thực thi nhất quán giữa worker replicas

Worker A và B có thể dùng policy bundle khác nhau khi rollout. Cần lưu **policy bundle hash/version**, dùng canary, consistency strategy và checks tránh hai worker đưa quyết định trái nhau trên cùng operation. Nếu cần exact snapshot, policy registry phải giữ bản versioned đủ lâu; nếu cần current security rule, các worker phải đồng bộ critical revocations đủ nhanh và có cơ chế fail-safe.

### 10.3. Cửa sổ TOCTOU không thể bằng không chỉ nhờ recheck

Sau khi worker kiểm tra “tenant còn quyền”, trước khi cloud API xử lý, quyền có thể tiếp tục thay đổi. Giảm rủi ro bằng:

- Credential ngắn hạn và scope nhỏ.
- Provider IAM/organization policies cưỡng chế tại điểm ghi.
- Định danh/phiên bản target được kiểm tra khi dùng.
- Operation concurrency/lease, quota reservations.
- Audit và runtime reconciliation phát hiện sai lệch.

Không hứa **kiểm tra một lần ngay trước call sẽ bảo đảm hoàn toàn đúng dưới mọi race**.

## 11. Workflow và policy gates với checkpoint

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Request PEP / IDP API
    participant PDP as Policy authority
    participant Store as Operation + quota state
    participant Queue as Durable queue
    participant WF as Worker / execution PEP
    participant IaC as IaC plan / provider adapter
    participant Cloud as Cloud API / IAM
    participant Observer as Runtime observer

    Dev->>API: Create checkout staging DB
    API->>PDP: Evaluate AuthZ + entitlement + guardrails
    PDP-->>API: Permit with obligations
    API->>Store: Reserve quota + persist intent/outbox
    API-->>Dev: 202 + operation ID
    Store-->>Queue: Durable work event
    Queue->>WF: Deliver operation reference
    WF->>Store: Claim + load policy evidence + resource scope
    WF->>PDP: Re-evaluate critical rules / current grants
    PDP-->>WF: Permit or block
    alt Allowed to execute
        WF->>IaC: Plan pinned module + expected target
        IaC-->>WF: Plan diff, resource/profile/account scope
        WF->>PDP: Evaluate actual plan and approval scope
        PDP-->>WF: Plan permitted
        WF->>Cloud: Scoped apply / ensure with idempotency
        Cloud-->>WF: External resource ID / remote job
        WF->>Store: Checkpoint + ownership binding
        WF->>Observer: Verify resource + desired/observed conditions
        Observer-->>WF: Ready + compliant / pending / violation
        WF->>Store: Completion status + evidence
    else Revoked or changed
        WF->>Store: BLOCKED_POLICY_CHANGED + audit
    end
    Dev->>API: Read authorized operation status
    API->>Store: Query operation
    Store-->>API: Phase + reasons
    API-->>Dev: Actionable result
~~~

### 11.1. Worker phải phân biệt denial và lỗi hạ tầng

- **Policy DENY:** dừng hoặc chuyển approval theo quy tắc, không retry tự động không giới hạn.
- **Policy service ERROR/timeout:** xử lý INDETERMINATE theo risk tier, thường không làm side effect nhạy cảm.
- **Provider 429/5xx:** lỗi hạ tầng có thể retry với budget/backoff, không đổi thành policy DENY.
- **Approval expired:** cần reapproval hoặc new request, không tiếp tục bằng quyền cũ.
- **Provider create timeout sau side effect:** chuyển UNKNOWN_OUTCOME, tra resource trước khi create lại.
- **Operation canceled:** kiểm tra lifecycle side effects, không tự giải phóng quota nếu resource tồn tại.

### 11.2. Pseudocode cho execution gate

~~~ts
// Pseudocode minh họa; không phải SDK hoặc implementation production.
async function executeProvisioning(operationId: string) {
  const operation = await operations.claimWithLease(operationId);
  const target = await resources.verifyBoundTarget(operation.target);

  if (!operation.isExecutable()) {
    return operations.recordNoop(operationId);
  }

  const decision = await policy.evaluate({
    phase: "EXECUTION",
    actorRef: operation.actorRef,
    tenantId: operation.tenantId,
    action: operation.action,
    target,
    intentDigest: operation.intentDigest,
    policyEvidence: operation.requestDecisionRef
  });

  if (decision.kind !== "PERMIT") {
    return operations.blockWithReason(operationId, decision);
  }

  await quota.requireValidReservation(operation.quotaReservationRef);
  const plan = await provider.plan(operation.pinnedSpec, target);

  await policy.requireApprovedPlan({
    tenantId: operation.tenantId,
    plan,
    approvalRef: operation.approvalRef
  });

  // createOrObserve phải idempotent hoặc observe-before-create.
  const handle = await provider.createOrObserve(
    operation.logicalResourceId,
    operation.idempotencyToken,
    plan
  );

  await resources.storeExternalHandle(operationId, handle);
  return operations.checkpoint(operationId, "PROVISIONING");
}
~~~

**Cảnh báo:** pseudocode lược bỏ rollback, transaction/outbox, optimistic revision, fencing token, retries và timeout budgets. Lease phải được kiểm tra chống worker cũ tiếp tục làm việc sau khi mất lease; khi provider hỗ trợ, nên dùng fencing/idempotency token. Không có transaction chung với cloud API.

## 12. Pha 2 tích hợp IaC, CI/CD và GitOps đúng ranh giới

IDP không nên thay thế mọi tool thực thi. Nó nên đặt **policy gates** tại những nơi có đủ thông tin quyết định và đảm bảo owner của desired state.

### 12.1. CI/build gate

Trước build/release có thể kiểm tra:

- Repository/commit được phép, nguồn trigger đáng tin.
- Bot workload identity gắn với repo/branch/environment.
- Artifact signature/provenance hoặc vulnerability policy phù hợp.
- Production approval và change window.
- Resource quota hoặc concurrent builds nếu cần.
- Template/build pipeline version đã phê duyệt.

Nếu một PR từ fork không đáng tin kích hoạt build, không cho job đó truy cập production deploy token chỉ vì pipeline config được dùng chung.

### 12.2. IaC plan gate và apply gate

Một plan chứa **các resource changes cụ thể** nên được kiểm tra trước apply:

| Kết quả plan | Rule thường cần |
| --- | --- |
| Tạo DB postgres-small staging | Đúng entitlement, region, tenant/account, encryption |
| Tạo public ingress | Có domain/approval/network requirements |
| Đổi DB private thành public | DENY nếu parent guardrail cấm |
| Tăng storage hoặc compute | Recheck quota/budget; có reservation bổ sung |
| Destroy database | Kiểm tra ownership, retention, backup, approval |
| Sửa IAM roles | Kiểm tra privilege escalation, segregation of duties |
| Thay shared network | Chỉ owner/operator được grant, đánh giá blast radius |

Một **plan được duyệt** phải được gắn với digest/revision/input snapshot. Nếu state hoặc spec thay đổi trước apply, phải **tạo lại plan và đánh giá lại**, không dùng một permit của plan cũ cho một kế hoạch mới.

### 12.3. GitOps giữ quyền sở hữu desired state

Nếu Git là nguồn có thẩm quyền cho Deployment, portal/CLI nên tạo PR hoặc thay đổi qua API có quyền sở hữu hợp lệ, rồi GitOps controller đối soát. Không để workflow trực tiếp scale một Deployment còn Git lưu replicas cũ, vì controller có thể ghi đè.

Các gates có thể xuất hiện tại:

1. **Pre-merge:** policy-as-code/approval trên pull request.
2. **Post-merge/pre-sync:** controller xác minh source/path/namespace/cluster và effective policy.
3. **Admission:** Kubernetes chặn manifest không hợp lệ tại API server.
4. **Continuous:** observer phát hiện drift/config vi phạm sau khi apply.

**PR merged** không đồng nghĩa workload đã Ready và compliant. Một controller có thể chưa sync, hoặc admission đã từ chối resource.

## 13. Pha 2 sử dụng provider IAM và admission để chống bypass

Nếu IDP API chặn profile lớn nhưng worker vẫn có cloud role tạo mọi loại database trong mọi account, một script, cấu hình lỗi hoặc queue message bị giả mạo có thể vòng qua PEP cấp API.

### 13.1. Provider-level constraints

- Cloud role/session theo account, region, resource kind và action.
- Permission boundary/organization guardrails khi provider hỗ trợ.
- IaC workspace/state/backend access theo tenant và environment.
- Service account Kubernetes giới hạn namespace/kinds.
- Kubernetes admission cho schema, security context, labels, image policy.
- Network egress và endpoint allowlist cho adapters.
- Short-lived workload credentials, rotation và audit.

Ví dụ worker dành cho staging không nên có role xóa DB production. Quyền technical được cấp theo **trách nhiệm công việc và phạm vi resource**, không theo việc portal “đã có nút staging”.

### 13.2. Khi provider từ chối sau khi IDP đã Permit

Việc provider trả 403/IAM denied là **điểm bảo vệ cuối**, không phải bằng chứng rằng IDP request policy đã đúng. Cần phân loại:

- Provider policy chặt hơn do security update → operation BLOCKED/NEEDS_ATTENTION, sync policy context.
- Worker sai account/region → lỗi integration, cần sửa adapter.
- Token hết hạn → auth infrastructure failure.
- Resource bị đổi owner → conflict, dừng destructive write.
- Provider limit hoặc quota hết → capacity failure, không phải authorization.

Không tự “nâng role cho worker” để khắc phục lỗi trước khi xác minh nguyên nhân. Đó có thể là hành vi vô tình xóa mất ranh giới an toàn.

## 14. Pha 3 — áp chính sách trong quá trình vận hành

Sau khi workflow tạo resource và operation báo SUCCEEDED, rủi ro chưa kết thúc. Tài nguyên có thể bị thay đổi bởi:

- Operator dùng cloud console hoặc Kubernetes API.
- Một pipeline khác không đi qua IDP.
- GitOps reconciliation sau một merge mới.
- Provider cập nhật default hoặc thay semantics.
- Resource owner chuyển team, tenant bị suspend.
- Security policy được nâng cấp.
- Resource bị nhân bản, thay vùng, mở public endpoint hoặc mất backup.
- Service account hết hạn hoặc bị cấp quyền rộng ngoài dự kiến.

Pha **runtime/continuous policy** cần biết tài nguyên **đang ở trạng thái nào**, có **đáp ứng chính sách hiện hành và các nghĩa vụ đã cam kết** không, và nếu vi phạm thì **nên báo cáo, chặn thay đổi tiếp theo hay tự khắc phục**.

### 14.1. Những nơi enforcement có thể diễn ra

| Điểm | Loại kiểm soát | Lưu ý |
| --- | --- | --- |
| Kubernetes admission webhook hoặc chính sách admission | Chặn resource config không hợp lệ khi create/update | Không tự phát hiện mọi thay đổi ngoài API hoặc trạng thái runtime |
| GitOps reconciler | Duy trì desired config đã duyệt | Không tự chứng minh desired config phù hợp policy mới |
| Cloud organization policy / IAM / config control | Giới hạn quyền/cấu hình trong tài khoản provider | Phụ thuộc khả năng provider và scope thực tế |
| Cloud/Kubernetes configuration scanner | Kiểm tra drift/vi phạm theo lịch/event | Có độ trễ; cần freshness và owner |
| Runtime security/observability | Phát hiện hành vi hoặc health bất thường | Không thay thế admission/authorization |
| Secret/certificate rotation controller | Duy trì expiry/rotation obligations | Cần bảo đảm runtime không bị ngắt nếu có thể |
| Cost/quota reconciler | Đối soát usage thực với ledger | Có thể cần can thiệp khi resource unknown |
| IDP compliance reconciler | Liên kết findings tới tenant/service và policy | Không tự ý sửa mọi resource nếu thiếu thẩm quyền |

### 14.2. Không dùng một cờ compliant duy nhất

Một resource có thể:

- **Compliant với encryption:** True.
- **Compliant với approved region:** True.
- **Compliant với backup policy:** False.
- **Quota usage:** Over-limit do migration.
- **Runtime health:** Degraded.
- **Policy evaluation:** Unknown vì observer quá hạn.

Trạng thái nên có **conditions theo rule và nguồn bằng chứng**, không gộp vào một success boolean làm mất nguyên nhân và thời điểm.

### 14.3. Kiểm soát runtime không nhất thiết được IDP trực tiếp thực hiện

Một cloud-native controller có thể là nơi enforce network policy; GitOps controller giữ desired state; monitoring system phát cảnh báo; IDP tổng hợp **ownership, workflow remediation và trải nghiệm developer**. Nền tảng không cần tạo một controller mới cho mọi chính sách nếu đã có một hệ đáng tin sở hữu chức năng ấy.

## 15. Phân biệt admission, audit và remediation ở runtime

Có ba chiến lược runtime phổ biến, với mức rủi ro khác nhau.

| Mode | Hành vi | Khi phù hợp | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Prevent/Enforce** | Chặn thay đổi vi phạm trước khi apply | Guardrail an toàn: public DB, privileged pods, vùng cấm | Policy sai gây outage/deployment block |
| **Detect/Audit** | Phát hiện, ghi finding, không tự sửa | Quy tắc mới thử nghiệm, chi phí, inventory, legacy migration | Vi phạm tồn tại nếu không có owner xử lý |
| **Remediate** | Tạo thay đổi để đưa về trạng thái hợp lệ | Cấu hình có thể sửa an toàn, có ownership rõ | Tự sửa sai tạo downtime, ghi đè GitOps/IaC |

### 15.1. Remediation tự động phải xét tác động

Ví dụ phát hiện bucket bị public. Nếu đó là vi phạm an toàn rõ ràng, policy có thể khóa public access tự động theo quyền được duyệt. Nhưng nếu phát hiện một DB không có backup, hành động “xóa DB và tạo lại” rõ ràng không thể là remediation an toàn.

Một remediation plan cần:

1. Ghi finding, resource, tenant, source, policy version và severity.
2. Xác minh resource binding/owner và observed state đủ mới.
3. Đánh giá hành động sửa có đảo ngược được không, có làm mất dữ liệu/downtime không.
4. Chọn **notify**, **require approval**, **quarantine** hoặc **auto-remediate**.
5. Tạo operation có idempotency, audit, concurrency control và checkpoints.
6. Thực thi qua owner của desired state (ví dụ PR GitOps) khi phù hợp.
7. Verify condition sau thay đổi, không coi “đã gửi lệnh” là đã compliant.
8. Escalate nếu không hội tụ hoặc policy controller xung đột.

### 15.2. Tránh controller đấu nhau

Nếu GitOps giữ replicas=3 nhưng một runtime remediation controller trực tiếp scale xuống 1 theo budget rule, hai controller có thể liên tục ghi đè. Cần **field/resource ownership**: ai sở hữu replicas, encryption flags, secret refs, policy labels, quotas?

Một pattern tốt là remediation mở pull request cập nhật **authoritative desired state**, qua plan/approval và để GitOps reconcile. Chỉ dùng emergency override trực tiếp khi có quy trình khẩn cấp và kế hoạch đưa về source of truth.

## 16. Desired state, observed state và compliance evidence

Một continuous policy engine cần phân biệt:

- **Desired state:** cấu hình mong muốn có thẩm quyền, thường là Git, tenant resource spec hoặc IaC source.
- **Observed state:** provider/Kubernetes cho biết resource thực tế; có thể trễ.
- **Policy state:** những quy tắc đang áp dụng cho tenant/resource.
- **Operation state:** lịch sử một request đã chạy tới đâu.
- **Compliance finding:** kết quả đánh giá một rule tại thời điểm quan sát và policy version cụ thể.

~~~mermaid
flowchart TB
    Desired["Git / desired resource spec"] --> Reconciler["IaC / GitOps reconcile"]
    Reconciler --> Provider["Kubernetes / Cloud actual resource"]
    Provider --> Observe["Observer + resource binding"]
    Policy["Current effective policy bundle"] --> Evaluate["Compliance evaluator"]
    Desired --> Evaluate
    Observe --> Evaluate
    Evaluate --> Conditions["Rule conditions + evidence + observedAt"]
    Conditions --> Decision{"Compliant / Violation / Unknown"}
    Decision -->|"Compliant"| Catalog["IDP read model + dashboard"]
    Decision -->|"Violation"| Remediate["Ticket / approval / remediation workflow"]
    Decision -->|"Unknown"| Retry["Retry bounded + stale alert"]
    Remediate --> Reconciler
    Retry --> Observe
    Conditions --> Audit["Audit + policy metrics"]
~~~

### 16.1. Một compliance finding có thể truy vết

~~~json
{
  "findingId": "finding-917",
  "tenantId": "tnt-checkout",
  "logicalResourceId": "tnt-checkout/checkout-api/production/postgres",
  "ruleId": "db.encryption.required",
  "policyBundle": "org-security@v13",
  "status": "VIOLATION",
  "severity": "HIGH",
  "source": "cloud-config-observer",
  "observedAt": "2026-12-01T10:45:00Z",
  "desiredRevision": "db-prod-v18",
  "observedResourceVersion": "cloud-rev-338",
  "evidenceRef": "protected-evidence-217",
  "remediation": "REQUIRES_APPROVAL",
  "ownerTeamId": "team-checkout-backend"
}
~~~

Schema minh họa. **EvidenceRef** phải được bảo vệ quyền, không chứa credential hoặc dữ liệu nhạy cảm trong link công khai.

### 16.2. Stale không phải Compliant

Nếu observer ngừng lấy dữ liệu từ cloud, hệ thống không nên giữ COMPLIANT vô hạn. Gắn **lastObservedAt**, policy version, freshness threshold và có thể chuyển trạng thái sang UNKNOWN/STALE nếu không còn bằng chứng mới. “Không phát hiện lỗi” khác “đã xác minh không có lỗi”.

### 16.3. Drift có nhiều loại

| Drift | Ví dụ | Hướng giải quyết |
| --- | --- | --- |
| Configuration drift | Git muốn private endpoint, cloud đang public | Xác định owner, khôi phục qua desired state hoặc emergency |
| Policy drift | Policy hiện hành đòi backup khác policy khi tạo | Đánh giá grandfather/transition/remediation |
| Ownership drift | Catalog đã chuyển tenant nhưng cloud IAM còn cũ | Migration state machine + grant review |
| Quota drift | Resource tồn tại nhưng ledger chưa tính | Inventory reconciliation; không tạo trùng |
| Runtime drift | Deployment desired ready, actual degraded | Điều tra application health/controller |
| Evidence drift | Snapshot/index quá cũ | Refresh/mark UNKNOWN, không tạo side effect mù quáng |

Một resource không Ready có thể do application bug chứ không phải policy violation. **Policy compliance và health cần được trình bày riêng**.

## 17. Thay đổi chính sách khi operation đang chờ hoặc đã chạy

Đây là điểm cần quy tắc rõ giữa policy owner, platform team và các product tenants.

### 17.1. Ba lựa chọn thời gian hiệu lực

- **Immediate enforcement:** rule có hiệu lực ngay với những thay đổi chưa thực thi và/hoặc resource đang chạy. Phù hợp guardrail an toàn khẩn cấp, nhưng có thể phát sinh remediation.
- **Prospective enforcement:** rule áp cho operation mới, còn resource/operation cũ tiếp tục theo cam kết đã định. Phù hợp deprecation hoặc policy không khẩn cấp.
- **Transition/grace period:** rule mới áp theo deadline, có kế hoạch migration và cơ chế exception có hạn. Phù hợp thay backup profile hoặc chuẩn tag/labels diện rộng.

Chính sách phải nêu **effectiveFrom**, **scope**, **transition behavior** và **owner** thay vì chỉ bump version.

### 17.2. Ma trận chính sách đổi giữa các pha

| Sự kiện | Operation chưa có side effect | Resource đã tạo | Runtime hiện hữu |
| --- | --- | --- | --- |
| Tenant bị suspend vì security | Block/pause theo policy | Giữ inventory, tránh tạo thêm; đánh giá containment | Không tự xóa production không có quy trình |
| User rời team | Recheck authorization/delegation | Ownership vẫn theo tenant/service | Thu hồi grants/secrets khi cần |
| Profile staging bị deprecate | Có thể block hoặc grandfather có hạn | Có kế hoạch resize/migrate | Báo end-of-support/deadline |
| Phát hiện DB public trái guardrail | Không cho create mới | Chặn expose, remediate theo rủi ro | Continuous alert/lockdown |
| Product hết quota | Không nhận thêm reservation | Resource hiện hữu vẫn tính usage | Cleanup/scale-down được phép |
| Billing vượt budget | Chặn request tăng spend theo policy | Không tự hủy DB có dữ liệu | Cost reduction/approval flow |
| Encryption policy nâng mức | Chặn plan không hợp lệ | Remediation/migration có kiểm soát | Audit và verification liên tục |
| Approval bị thu hồi | Block step chưa thực thi | Đối soát side effects đã xảy ra | Đánh giá corrective action |

### 17.3. Quy tắc quyết định được ghi trong policy

Ví dụ metadata:

~~~yaml
# Chính sách minh họa về thời gian hiệu lực.
policy:
  id: managed-db-private-endpoint
  version: 13
  appliesTo:
    environments: [staging, production]
    resourceKinds: [ManagedPostgres]
  requirement:
    publicEndpoint: false
  effectiveness:
    newOperations: immediate
    inFlightOperations: recheck-before-provider-write
    existingResources: remediate-by-deadline
    deadline: "2027-01-15T00:00:00Z"
  exception:
    allowed: true
    requiresApproval: security-owner
    maxDurationHours: 48
  enforcement:
    request: deny-invalid
    execution: deny-invalid-plan
    runtime: detect-and-remediate
~~~

Ví dụ này là model chính sách logic, không phải manifest trực tiếp chạy được với một sản phẩm. Với các quy định tuyệt đối như không đặt dữ liệu ở vùng cấm, tổ chức có thể không cho phép exception.

### 17.4. Thông báo cho developer

Khi policy mới chặn operation, cần hiển thị:

- Operation nào và bước nào bị chặn.
- Rule/policy version thay đổi.
- Có side effect nào đã xảy ra và resource ID nào còn tồn tại.
- Người duyệt/owner của policy và đường remediation.
- Có thể sửa input/resume hay phải gửi operation mới.
- Trạng thái quota/chi phí và liệu request có bị tính phí không.

Đừng trả chung một lỗi “Provisioning failed” cho mọi trường hợp; developer cần biết có nên retry hay không.

## 18. Thứ bậc chính sách đa nhóm: organization, product, team và resource

Một IDP nhiều nhóm có thể dùng **organization → product tenant → team** cho governance, trong khi service/resource có ownership riêng. Chính sách phải kết hợp có thứ tự rõ ràng.

### 18.1. Ví dụ quyền và hạn mức

| Cấp | Rule minh họa |
| --- | --- |
| Organization retail | Production chỉ ở region được duyệt, encryption bắt buộc |
| Product checkout | Tối đa 20 PostgreSQL, production cần approval |
| Team checkout-backend | Chỉ staging profile small/medium, tối đa 5 preview |
| Service checkout-api | Maintainer được rollout staging; production qua CD gate |
| Provider account | IAM chặn tạo public DB, quota physical capacity |
| Runtime observer | Cảnh báo nếu backup/encryption khác yêu cầu |

**Organization policy và provider IAM không nhất thiết dùng cùng cú pháp**, nhưng phải có mapping semantics. Một permit ở team không thể nới một deny bất khả miễn trừ cấp trên.

### 18.2. Effective policy

Có thể định nghĩa một hàm khái niệm:

**EffectiveConstraints = ParentGuardrails ∩ TenantEntitlements ∩ ActorGrants ∩ ResourceRestrictions ∩ EnvironmentRules**

Ký hiệu giao biểu thị **chỉ được phép trong phần điều kiện chung**; không nhất thiết là phép toán thực hiện trên mọi rule type. Approval, quota reservation và cost obligations cần cơ chế riêng. Cần định nghĩa cách kết hợp **deny, allow, unknown và exception** trong policy engine.

### 18.3. Shared resource và cross-team permission

Một Kafka cluster thuộc data-platform có thể phục vụ checkout và fulfillment. Quyền **topic.create** được cấp cho consumer tenant theo prefix, không tạo quyền **cluster.delete**. Một developer team checkout có quyền dùng cluster không đồng nghĩa được thay policy global hoặc số partitions của tenant khác.

Ở cả ba pha:

- **Request:** kiểm tra sharing grant, namespace/prefix, quota.
- **Execution:** adapter chạy với identity chỉ được tạo topic trong scope, kiểm tra owner của cluster.
- **Runtime:** observer phát hiện topic đổi ACL hoặc vượt quota, báo owner và consumer theo scope.

### 18.4. Thu hồi quyền xuyên tenant

Khi một grant hết hạn, các access paths phải được cập nhật: IDP API, CI bot/workload identity, provider IAM, Kubernetes RoleBindings, secret references và resource-specific ACLs. Chỉ xóa role từ catalog projection không đủ.

## 19. Ngoại lệ, approval và break-glass

**Exception** là thay đổi có kiểm soát của một rule; **approval** là quyết định có thẩm quyền cho một action; **break-glass** là tuyến khẩn cấp để thực hiện thao tác thiết yếu khi cơ chế thường gặp sự cố. Chúng không nên bị xem là ba tên cho “bỏ hết guardrails”.

### 19.1. Exception contract

Một ngoại lệ nên có:

- Rule ID và lý do cần ngoại lệ.
- Principal/tenant/service/resource scope.
- Action/environment/region cụ thể.
- Giới hạn capacity hoặc cost khi áp dụng.
- EffectiveFrom, expiresAt và số lần sử dụng.
- Người duyệt theo separation-of-duties.
- Required compensating controls và review date.
- Audit, khả năng thu hồi và thông báo trước expiry.

~~~json
{
  "exceptionId": "exc-511",
  "ruleId": "staging.db.max_storage",
  "tenantId": "tnt-checkout",
  "resourceId": "tnt-checkout/checkout-api/staging/postgres",
  "allowedOverride": {"storageGiBMax": 400},
  "approvedBy": "authorized-platform-approver",
  "expiresAt": "2026-12-15T00:00:00Z",
  "reason": "Temporary load test",
  "status": "ACTIVE"
}
~~~

Không có exception nào tự cấp quyền nếu actor không có grant trên target. Ví dụ ngoại lệ quota cho checkout không giúp fulfillment tạo resource vào checkout.

### 19.2. Chính sách kiểm tra tại từng pha khi có ngoại lệ

- Admission phải xác minh exception scope và expiry.
- Execution kiểm tra vẫn còn hiệu lực, input không đổi và approval chưa bị thu hồi.
- Runtime monitor deadline; trước khi exception hết hạn phải có owner và kế hoạch thu hẹp/migrate, không xóa dữ liệu bất ngờ.

### 19.3. Break-glass có ranh giới

Khi policy service chính lỗi trong một sự cố production, có thể cần rollback khẩn cấp. Tuyến break-glass phải có identity/credential riêng, scope nhỏ, audit, escalation, expiry và hậu kiểm; không phải một admin token nằm sẵn trong portal để ai cũng gọi.

Nếu emergency change tác động trực tiếp Kubernetes/cloud ngoài GitOps/IaC, phải xử lý **desired state drift** và document corrective action sau sự cố.

## 20. Khi policy authority lỗi: fail-safe nhưng không làm IDP vô dụng

Một policy service, directory hoặc quota ledger có thể không truy cập được. Câu hỏi không chỉ là **fail open hay fail closed**; còn là **capability nào bị ảnh hưởng và có thể phục vụ chế độ suy giảm nào**.

| Action/tình huống | Hướng xử lý khi authority không đủ bằng chứng | Tránh |
| --- | --- | --- |
| Xem service metadata công khai nội bộ | Cache có ACL/freshness phù hợp hoặc giảm chất lượng | Lộ dữ liệu nhạy của tenant khác |
| Tạo database staging | Thường block/queue chờ khi không xác thực quyền/quota | Trả 202 và gọi provider dù không có reservation |
| Cấp IAM production | Dừng an toàn; break-glass có kiểm soát nếu cần | Fail-open quyền mạnh |
| Deployment production | Dừng hoặc dùng tuyến recovery được ủy quyền | Bypass approval không audit |
| Xem operation đã được tạo | Đọc nguồn status theo quyền còn hợp lệ | Tin operation ID là quyền đọc |
| Cleanup sandbox đã hết hạn | Theo retention/ownership và quyền operator phù hợp | Xóa resource không xác minh owner |
| Giảm profile để tiết kiệm chi phí | Có thể cho phép với safety gates | Chặn mọi cost-reduction vì budget đang vượt |
| Compliance scan bị gián đoạn | Đánh dấu UNKNOWN/STALE và retry có budget | Tiếp tục hiển thị COMPLIANT vô thời hạn |
| Provider API outage | Giữ operation và checkpoint, không side effect trùng | Retry create mù quáng |
| Catalog/search projector outage | Truy vấn authoritative state khi action nhạy cảm | Dùng search index stale làm authority |

### 20.1. Cache policy có giới hạn

Một PEP có thể cache quyết định hoặc policy bundle để tăng availability, nhưng phải quy định **TTL, invalidation, revoked grants và risk tier**. Caching permit cho một hành động production có thể nguy hiểm nếu quyền vừa bị thu hồi. Có thể cache những điều kiện ít rủi ro, nhưng không nên coi cached permit vô hạn là high availability.

### 20.2. Fail closed có thể tạo outage hệ thống

Một policy mới bị lỗi cú pháp hoặc service PDP hỏng có thể chặn mọi CI/CD pipeline. Vì vậy cần:

- Policy validation/contract tests trước rollout.
- Replica/distribution phù hợp failure domain.
- Policy bundle last-known-good theo rule có thể cache an toàn.
- Canary, rollback và cảnh báo denial spike.
- Runbook phân biệt policy DENY thật với policy evaluation ERROR.
- Break-glass cho một số chức năng khôi phục, không mở rộng quyền chung.

Không đánh đổi an toàn lấy availability bằng việc trả PERMIT cho mọi request khi PDP mất kết nối.

## 21. Tính nhất quán xuyên hệ và xử lý unknown outcome

Request admission, workflow, provider và runtime controller không nằm trong một transaction ACID. Cần thiết kế hệ thống chịu được **eventual consistency, duplicates, retries và partial failure**.

### 21.1. Ba lớp idempotency

1. **Client API:** idempotency key theo scope tenant/actor/action/target, cùng payload hash.
2. **Workflow steps:** step ID, checkpoints, lease/fencing và conditional state transitions.
3. **Provider/resource:** logical resource ID, stable external binding, request token và observe-before-create.

Nếu portal và CI gửi hai idempotency keys khác nhau cho cùng resource, một **logical target uniqueness guard** vẫn phải ngăn tạo trùng.

### 21.2. Phân biệt authority của các trạng thái

| Trạng thái | Nơi có thẩm quyền |
| --- | --- |
| Request được chấp nhận | IDP operation store |
| Policy permit lúc request | Policy decision log/versioned registry |
| Approval còn hiệu lực | Approval authority |
| Quota reservation/usage | Quota ledger |
| IaC plan được duyệt | Plan artifact + policy gate/approval |
| Cloud resource thật có tồn tại | Provider observed inventory |
| Kubernetes workload Ready | Kubernetes/controller observed conditions |
| Runtime policy compliance | Compliance evaluator + source evidence |
| Search/catalog hiển thị | Projection có nguồn và freshness |

Một catalog không thấy DB chưa chứng minh DB không tồn tại. Ngược lại, operation SUCCEEDED không chứng minh cloud resource chưa bị đổi cấu hình sau đó.

### 21.3. Unknown outcome đòi hỏi dừng hoặc đối soát

Giả sử provider create timeout sau khi có side effect. Worker không thể biết chắc provider chưa tạo DB. Nếu policy bị đổi trong lúc chờ:

1. Ghi UNKNOWN_OUTCOME và remote request/external references đã có.
2. Truy vấn provider bằng idempotency token/logical ID/account scope.
3. Xác minh resource owner và trạng thái thực.
4. Đánh giá current policy trước bước tiếp theo.
5. Nếu resource đã tồn tại nhưng vi phạm rule mới, tạo finding/remediation workflow.
6. Chỉ retry create khi biết semantics cho phép, không tạo DB thứ hai.
7. Cập nhật quota usage theo resource tồn tại và audit đầy đủ.

Không tự trả về một trạng thái SUCCESS/FAILED giả chỉ vì webhook chưa đến hoặc callback bị trùng.

## 22. Tạo status model để developer hiểu ba pha

Portal và CLI cần trả lời **“yêu cầu của tôi được cho phép, đang làm gì và tài nguyên sau đó có đúng tiêu chuẩn không?”**

Một mô hình API có thể tách các nhánh:

~~~json
{
  "operationId": "op-710",
  "tenantId": "tnt-checkout",
  "requestPolicy": {
    "status": "PERMITTED",
    "decisionRef": "decision-220",
    "policyVersion": "org-guardrails@v12"
  },
  "execution": {
    "phase": "BLOCKED_POLICY_CHANGED",
    "step": "apply-managed-db",
    "reason": "TENANT_SUSPENDED",
    "lastCheckedAt": "2026-12-01T10:10:00Z"
  },
  "resource": {
    "logicalId": "tnt-checkout/checkout-api/staging/postgres",
    "observedPhase": "NOT_CREATED",
    "lastObservedAt": "2026-12-01T10:10:30Z"
  },
  "compliance": {
    "status": "NOT_APPLICABLE",
    "currentPolicyVersion": "org-guardrails@v13"
  },
  "nextAction": "CONTACT_TENANT_ADMIN"
}
~~~

Các trường chỉ minh họa. **Không tạo mâu thuẫn giả:** requestPolicy PERMITTED và execution BLOCKED_POLICY_CHANGED có thể cùng đúng vì chúng phản ánh hai thời điểm khác nhau.

### 22.1. Tách UX theo loại lỗi

- **Request DENIED:** giải thích quyền/quota/profile, không có side effect.
- **Execution BLOCKED:** có operation, có thể cần approval/resume, hiển thị resource nào đã tồn tại.
- **Runtime VIOLATION:** action cũ đã hoàn tất, giờ resource cần khắc phục.
- **Runtime UNKNOWN:** nguồn quan sát mất hoặc dữ liệu stale; không kết luận compliant.
- **Provider ERROR:** cần phân biệt lỗi kỹ thuật, rate limit và unknown outcome.
- **Approval WAITING:** chỉ rõ người duyệt, scope, expiry và deadline.

Không khuyến khích người dùng gửi lại request create khi operation trước chưa rõ outcome. Cung cấp **operation ID, retry semantics và runbook**.

## 23. Audit, metrics và SLO cho việc thực thi chính sách

Một IDP quản lý policy tốt phải vừa **bảo vệ đúng** vừa **giúp developer làm việc được**. Đếm số 403 không đủ; cần đo outcomes theo tenant, phase và policy version.

### 23.1. Audit event contract

Một event có thể chứa:

~~~json
{
  "eventType": "POLICY_DECISION",
  "phase": "EXECUTION",
  "operationId": "op-710",
  "stepId": "apply-db",
  "tenantId": "tnt-checkout",
  "subjectRef": "user-741",
  "executorIdentityRef": "worker-staging-account",
  "action": "managed_postgres.create",
  "targetLogicalId": "tnt-checkout/checkout-api/staging/postgres",
  "policyVersion": "org-guardrails@v13",
  "decision": "DENY",
  "reasonCode": "TENANT_SUSPENDED",
  "evaluatedAt": "2026-12-01T10:10:00Z",
  "correlationId": "corr-880"
}
~~~

Audit cần giữ chain: **request decision → approval → quota reservation → step recheck → provider call → observed verification → runtime findings/remediation**. Không log secrets, token hoặc raw customer data.

### 23.2. Chỉ số theo pha

| Pha | Metrics/SLIs | Ý nghĩa |
| --- | --- | --- |
| Request | Policy evaluation latency/error rate, valid denial reason, quota races | Có xử lý request hợp lệ nhanh và đúng không? |
| Request | Entitlement denial, approval-required rate | Golden paths có phù hợp nhu cầu không? |
| Execution | Policy recheck denial/change rate | Có nhiều operation bị thay policy giữa chừng không? |
| Execution | Stuck operation age, waiting approval, retry/unknown count | Workflow có khả năng hồi phục không? |
| Execution | Provider/IaC plan rejection, unauthorized side effects | Gates có hiệu lực end-to-end không? |
| Runtime | Compliance coverage, violation age/severity, lastObservedAt | Có biết resource hiện tuân thủ hay không? |
| Runtime | Reconciliation lag, remediation success, exceptions expired | Có sửa đúng/đúng hạn không? |
| Multi-team | Cross-tenant violations, noisy-neighbor impact | Ranh giới tenant có thực sự được giữ? |
| DevEx | Time-to-first-deploy, submit-to-ready, policy support tickets | Chính sách có gây ma sát không cần thiết? |
| Governance | Policy rollout rollback count, canary failures | Change-induced blast radius được kiểm soát? |

### 23.3. Ví dụ SLO minh họa

- Trong điều kiện dependency phù hợp, 99% policy admission evaluations hoàn thành trong ngưỡng latency đã thỏa thuận.
- Không có action create nào vượt quota hard do race trong quota ledger.
- 95% high-severity runtime compliance findings được phát hiện trong cửa sổ quan sát theo loại resource.
- 95% remediation workflow được giải quyết theo SLA đã định, hoặc được gán owner/approval khi cần.
- Một policy rollout lỗi được phát hiện và dừng trước khi ảnh hưởng toàn bộ tenant fleet theo blast-radius threshold.

Các ngưỡng chỉ là **gợi ý cách đặt mục tiêu**, không phải benchmark chung. Khi đo runtime coverage, cần tách **resource đã quan sát và evaluated** khỏi **resource chưa thể quan sát**; nếu tính unknown là compliant sẽ tạo chỉ số đẹp giả.

### 23.4. Chú ý metric cardinality và quyền truy cập

Có thể gắn tenantId/resource class vào metrics khi tập nhãn được kiểm soát; **không gắn operationId, externalResourceId hoặc raw user ID làm label cardinality vô hạn**. Dùng logs/traces có correlation IDs để điều tra. Dashboard cost, policy violations và provider IDs cần read authorization theo tenant, không chỉ filter ở frontend.

## 24. Quản lý chính sách như mã và rollout có kiểm soát

Một lỗi policy chung có thể chặn mọi golden path hoặc cho phép hành động nguy hiểm diện rộng. Chính sách nên có vòng đời quản trị như code có rủi ro cao.

### 24.1. Vòng đời policy change

1. Viết rule và xác định owner, mục tiêu, environments, resource kinds.
2. Định nghĩa **policy semantics**: deny precedence, obligations, exemptions, unknown và effective date.
3. Viết unit tests/contract tests cho principal/tenant/action/resource combinations.
4. Dùng **historical decision replay/simulation** để ước lượng số operation bị tác động; bảo vệ dữ liệu test.
5. Review bởi platform/security/owner phù hợp, đặc biệt với production và data protection.
6. Phát hành immutable version/bundle hash.
7. Canary theo một số tenants/environments/action classes.
8. Chạy audit-only hoặc shadow evaluation khi hữu ích, không tự ý để shadow result cấp quyền.
9. So sánh policy denial, user friction, provisioning completion và runtime findings.
10. Mở rộng rollout dần nếu đạt thresholds; dừng hoặc rollback khi lỗi.
11. Ghi migration/exception deadlines và thông báo developer.
12. Theo dõi hậu triển khai và dọn policy versions cũ có kiểm soát.

### 24.2. Versioning và tính tương thích

Policy input schema, resource metadata và decision output đều có thể thay đổi. Nếu engine mới thêm một attribute bắt buộc, những workers cũ không được tự hiểu missing attribute là PERMIT. Cần **contract testing**, compatibility rules và rollback path.

### 24.3. Shadow mode không tương đương bảo vệ

Shadow evaluation giúp đánh giá tác động, nhưng chỉ ghi logs. Với guardrail bắt buộc, cần PEP thực sự cưỡng chế tại API/plan/admission/provider. Không báo “đã triển khai chính sách mới” nếu nó mới ở trạng thái audit-only.

### 24.4. Canaries cũng có ranh giới

Canary một policy cấm resource profile lỗi có thể ảnh hưởng các operation trong canary tenants. Tránh canary trên resource production nhạy cảm khi chưa có giới hạn, rollback và owner trực. Đối với rule ngăn quyền nguy hiểm, có thể cần áp khẩn cấp đồng thời với kiểm soát change tốt hơn là trì hoãn dài vì canary.

## 25. Bộ kiểm thử: quyền, TOCTOU, drift và recovery

Đánh giá policy ở ba pha đòi hỏi **negative tests** và kiểm chứng rằng side effect trái phép thực sự không xảy ra.

### 25.1. Request admission tests

| Tình huống | Kỳ vọng |
| --- | --- |
| User checkout gửi tenantId fulfillment | DENY, không tạo operation có side effect |
| User không thuộc owner team | DENY hoặc approval theo grant model |
| CI bot staging xin production resource | DENY ở IDP và provider IAM |
| Profile không trong entitlement | DENY với lựa chọn hợp lệ |
| Quota còn một slot, hai requests đồng thời | Chỉ một atomic reservation thành công |
| Budget unknown cho high-cost action | Không tự động PERMIT |
| Policy authority timeout | INDETERMINATE, không gọi provider |
| Cùng idempotency key/payload | Một semantic operation |
| Cùng key, payload khác | Conflict; không dùng lại approval cũ |
| Search index stale nhưng membership bị thu hồi | Backend đọc/kiểm tra authority phù hợp |
| Approval chỉ có scope staging | Không thể dùng cho production |
| Tenant bị SUSPENDED trước request | Không nhận side-effect mới trái policy |

### 25.2. Execution-time tests

| Tình huống | Kỳ vọng |
| --- | --- |
| User rời team sau 202 trước bước create | Recheck theo rule, không dùng permit quá hạn |
| Policy cấm public DB sau request | Plan gate/provider admission chặn |
| Quota reservation expiry khi job đang chờ | Renew/reauthorize hoặc BLOCKED; không tạo vượt quota |
| Approval bị thu hồi trước apply | BLOCKED_APPROVAL_REVOKED |
| IaC plan đổi giữa approval và apply | Reject/re-plan và policy re-evaluate |
| Worker nhận event trùng | Không create duplicate |
| Worker lease hết hạn, worker cũ vẫn chạy | Fencing/conditional checks ngăn side effects sai |
| Cloud API timeout sau tạo DB | Observe-before-create; giữ unknown outcome |
| Worker cố gọi account khác | Provider IAM từ chối; có audit |
| Provider 403 do token hết hạn | Phân loại lỗi xác thực, không đổi thành policy DENY user |
| Operation canceled sau khi DB tồn tại | Lifecycle/compensation có kiểm soát, quota vẫn đúng |
| Tenant đổi owner trong lúc workflow | Binding/version check và migration gate |

### 25.3. Runtime/continuous tests

| Tình huống | Kỳ vọng |
| --- | --- |
| DB bị đổi thành public qua console | Finding VIOLATION với owner, rule và bằng chứng |
| GitOps desired policy mới nhưng resource chưa sync | Hiển thị reconciling/drift, không báo compliant |
| Observer không truy cập cloud | UNKNOWN/STALE, không giữ COMPLIANT giả |
| Remediator và GitOps cùng sửa một field | Single owner/PR flow, không loop |
| Rule backup mới áp cho resource cũ | Transition/grandfather/approval theo chính sách |
| Runtime remediation có thể làm mất dữ liệu | Không auto-delete; yêu cầu review |
| Shared resource có nhiều consumers | Owner và consumer scopes chính xác |
| Tenant suspend nhưng DB production đang chạy | Không xóa tự động trái retention |
| Resource không còn trong catalog nhưng còn trên cloud | Inventory reconciliation, không create trùng |
| Exception hết hạn | Alert/reevaluate/remediate theo deadline |
| Search dashboard lọc thiếu tenant | Backend authorization chặn rò rỉ |
| Policy bundle upgrade bị lỗi | Canary phát hiện, rollback và audit |

### 25.4. Kiểm thử xuyên tầng

Một unit test trả DENY từ policy engine **không đủ**. Cần xác minh:

- Operation store có/không có request đúng hợp đồng.
- Quota reservation/usage đúng.
- Provider resource state không thay đổi trái quyền.
- Git/IaC plan không apply khi bị từ chối.
- Kubernetes admission thực sự ngăn manifest bị cấm.
- Runtime observer phát finding và remediation không gây tác động ngoài scope.
- Audit nối được actor, policy versions và target.

## 26. Tình huống đầy đủ: đổi policy khi database đang provisioning

### 26.1. Bối cảnh

Công ty **Northstar Retail** có tenant checkout và fulfillment. IDP cung cấp golden path **“Tạo HTTP API kèm PostgreSQL staging”**. Product checkout có quota 10 DB, chỉ cho postgres-small/medium trong approved region, và production cần approval riêng.

Một developer checkout yêu cầu tạo database vào 09:00:

- API AuthN/AuthZ: PERMIT, lưu policy version v12.
- Quota reservation: RESERVED một DB slot.
- Operation: PENDING, trả 202 và operation ID.
- Worker chuẩn bị tạo DB nhưng provider đang bị rate limit.
- 09:05 security team áp policy v13: database mới không được có public endpoint; đồng thời tenant checkout bị SUSPENDED do credentials nghi lộ.
- 09:10 worker retry và thấy operation được permit theo v12.
- 09:15 provider callback báo một DB đã tồn tại sau lần gọi timeout trước đó.
- 09:30 cloud observer thấy DB public; GitOps manifest vẫn chưa apply.

### 26.2. Những bước cần làm

| Thời điểm | Quyết định đúng | Bằng chứng cần lưu |
| --- | --- | --- |
| 09:00 Admission | Permit theo v12, giữ quota, persist operation | Decision ID, tenant context, reservation, operation ID |
| 09:05 Policy v13 + suspend | Đánh dấu policy effective và notify in-flight workers | Policy version/effectiveAt, tenant status |
| 09:10 Execution recheck | Block mọi **new side effect** trái policy; không dùng v12 như permit vô hạn | Worker recheck decision, step state |
| 09:15 Provider event | Verify event/resource/owner; không create DB lần nữa | External ID, observed state, callback ID |
| 09:30 Runtime observation | Finding public endpoint VIOLATION, owner/security response | Rule v13, observedAt, resource binding |
| Sau đó | Cô lập hoặc khắc phục theo policy/approval, không xóa DB mù quáng | Remediation operation, review, audit |
| Sau cleanup nếu cần | Release quota khi xác nhận resource vắng mặt | Provider proof, ledger transition |

### 26.3. Những câu hỏi khó phải giải quyết

- Lệnh create đầu tiên đã được provider nhận **trước** khi tenant bị suspend. Không thể giả định chưa có side effect; cần xác minh remote state.
- Nếu DB public đang tồn tại, security policy có thể yêu cầu **quarantine/disable public access ngay** theo emergency controls, trong khi deletion vẫn phải theo retention/ownership.
- Operation cần lưu **request permit theo v12** và **execution block theo v13**, không ghi đè lịch sử để trông như chưa từng permit.
- Quota phải phản ánh DB tồn tại, dù operation cuối cùng BLOCKED hoặc FAILED.
- Developer được thông báo **không nhấn Tạo lại**, kèm operation ID và hướng hỗ trợ.
- Fulfillment không nên bị chặn theo tenant-specific suspension của checkout nếu không có common safety reason.

### 26.4. Sơ đồ trạng thái của operation và compliance

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING: Request policy permit + quota reserved
    REQUESTED --> DENIED: Policy deny
    PENDING --> EXECUTING: Execution recheck permit
    PENDING --> BLOCKED_POLICY: Recheck deny or suspend
    EXECUTING --> WAITING_EXTERNAL: Provider accepted
    WAITING_EXTERNAL --> READY: Resource + completion verified
    WAITING_EXTERNAL --> UNKNOWN_OUTCOME: Provider timeout / ambiguous
    UNKNOWN_OUTCOME --> WAITING_EXTERNAL: Remote job found, still pending
    UNKNOWN_OUTCOME --> BLOCKED_POLICY: Current policy denies further writes
    READY --> [*]
    BLOCKED_POLICY --> NEEDS_ATTENTION: Partial resource / review needed
    BLOCKED_POLICY --> [*]: No side effect and terminal handling
    NEEDS_ATTENTION --> [*]: Approved resolution
~~~

**Runtime compliance là một state machine riêng.** Một resource có thể nhận finding VIOLATION sau READY và sau khi operation đã terminal; không tự sửa lịch sử operation thành FAILED hồi tố.

## 27. Bài tập kiến trúc: chính sách cho ba nhóm và nhiều thời điểm

**Bối cảnh:** IDP phục vụ ba product tenants: **checkout**, **fulfillment** và **analytics**. Developer có thể tự tạo service, preview environment, managed PostgreSQL và object storage. Mỗi tenant có quota, giới hạn ngân sách, entitlement profiles và nguồn IAM riêng. Các resource staging dùng shared cloud account; production tách account. GitOps quản lý workload config, IaC quản lý database và networking.

Các yêu cầu:

1. Chỉ team có grant trên tenant được tạo staging resource.
2. Preview TTL tối đa 72 giờ, quota ba preview mỗi team.
3. Production PostgreSQL phải mã hóa, có backup và private endpoint.
4. Production database delete cần approval, retention và inventory check.
5. Khi một developer rời team hoặc tenant bị suspend, operation chờ phải xử lý an toàn.
6. Các resource được tạo trước policy security mới phải được đánh giá theo transition plan.
7. Các thay đổi manual ở cloud console phải được phát hiện; auto-remediation chỉ khi không có nguy cơ mất dữ liệu.
8. CI bot chỉ có workload credentials theo repo/environment.
9. Portal, CLI và Git PR đều phải dùng guardrails phù hợp.
10. Dữ liệu catalog, runtime compliance và policy decisions có source/freshness rõ.

### 27.1. Nhiệm vụ thực hành

1. Vẽ sơ đồ **Request PEP → PDP/PIP → operation → Execution PEP → provider/admission → Runtime observer/remediator**.
2. Lập **policy matrix** theo tenant, action, environment, profile và phiên bản.
3. Thiết kế operation schema lưu policy snapshots, approval, quota reservation, external ID và desired revision.
4. Viết thuật toán atomic reserve quota để hai request tranh slot cuối không cùng permit.
5. Phân loại rule **pin** hay **recheck**: template version, membership, encryption, budget, approval, cleanup retention.
6. Đặt execution gate tại **CI, IaC plan/apply và GitOps sync**; xác định input/bằng chứng cần.
7. Thiết kế provider IAM để worker checkout không thể thay tài nguyên fulfillment.
8. Mô tả runtime compliance scanner, sources, freshness, và các condition COMPLIANT/VIOLATION/UNKNOWN.
9. Chọn chính sách **detect-only, approval remediation hoặc automatic remediation** cho ít nhất ba rule.
10. Thiết kế một ngoại lệ time-bound cho profile PostgreSQL lớn và cách expiry.
11. Mô phỏng policy v13 thay v12 khi operation đang WAITING_EXTERNAL.
12. Xử lý cloud create timeout sau side effect mà không tạo duplicate DB.
13. Thiết kế read API cho portal/CLI phân biệt admission, execution và runtime compliance.
14. Lập acceptance tests cross-tenant, provider IAM, TOCTOU, stale observer và conflicting controllers.
15. Chọn metrics về policy quality, DevEx, time-to-ready và remediation lag.

### 27.2. Hướng giải tham khảo

- Request API xác minh actor, tenant grants, entitlement, guardrails và quota trước khi lưu durable operation.
- Operation lưu **immutable intent + policy evidence**, không lưu cloud admin secret.
- Worker recheck current security restrictions/tenant suspension/approval validity trước side effect.
- IaC plan được đánh giá theo digest, account, resource diff và approved template; apply không dùng plan khác.
- Cloud IAM và Kubernetes admission đảm bảo một bug ở IDP không cho phép thay tài nguyên ngoài scope.
- GitOps là owner của desired workload config; remediation thường đi qua PR thay vì sửa trực tiếp.
- Runtime observer so sánh actual với desired và current policy, có observedAt/policy version, đánh dấu UNKNOWN khi stale.
- Rule mới áp cho existing resources theo immediate/prospective/grace-period strategy rõ, không tự xóa dữ liệu.
- Quota giữ resource count đến khi cleanup được xác minh, dù operation bị block giữa đường.
- Exception và break-glass được scoped/time-bound/audited, không làm mất parent guardrails bất khả miễn trừ.

## 28. Game day: thay chính sách và ngắt policy service khi workflow đang chạy

### 28.1. Giả thuyết

“Nếu tenant policy thay đổi hoặc policy service không khả dụng trong lúc provisioning staging, IDP không tạo tài nguyên trái rule mới, không làm mất operation, không tạo trùng resource sau retry và không ảnh hưởng tenant khác ngoài ngưỡng cho phép.”

### 28.2. Phạm vi và chuẩn bị

- Dùng staging/test accounts, profiles nhỏ và ngân sách thí nghiệm.
- Có test tenants A/B, identity/role grants riêng, không dùng production data.
- Bật operation/event audit, provider resource inventory, quota metrics và runtime compliance dashboard.
- Chuẩn bị feature flag/policy bundle rollback, kill switch và team on-call.
- Đặt điểm dừng khi có cross-tenant side effect, duplicate resource, chi phí vượt hạn mức thử nghiệm hoặc runtime production bị ảnh hưởng.

### 28.3. Các bước

1. Tenant A gửi create DB và nhận 202, ghi policy v12/quota reservation.
2. Tạm dừng worker ở điểm trước provider call.
3. Cập nhật policy v13 chặn profile hoặc suspend tenant A trong môi trường thử nghiệm.
4. Resume worker, kiểm tra execution gate chuyển operation BLOCKED_POLICY_CHANGED.
5. Xác minh không có provider create mới sau điểm block.
6. Tạo trường hợp thứ hai provider đã nhận create nhưng callback trễ: worker phải observe-before-retry.
7. Ngắt PDP trong thời gian ngắn, kiểm tra INDETERMINATE/fail-safe cho write nhạy cảm.
8. Thử read-only catalog/status với degrade UX hợp lệ.
9. Tạo drift runtime không nguy hiểm trong sandbox, quan sát finding kèm revision/observedAt.
10. Khôi phục PDP, chạy reconcile và giải quyết resource/quotas, không tạo duplicate.
11. Đối chiếu kết quả tenant B để chứng minh isolation.
12. Ghi lessons learned, policy rollout fixes, runbook và owner actions.

### 28.4. Bằng chứng đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Admission có audit | Decision ID, actor, tenant, version, reservation |
| Execution recheck | Worker decision v13, step không chạy trái policy |
| Không duplicate | Logical ID ↔ external ID, provider inventory |
| Runtime detection | Finding với policy v13, observedAt và resource owner |
| Không fail-open | PDP outage không cấp phép resource nhạy cảm |
| Fairness/isolation | Tenant B SLO/queue wait không bị ảnh hưởng đáng kể |
| Quota correctness | Reservation/active/releasing/cleanup khớp resource thực |
| Developer guidance | Status có phase, reason và nextAction |

## 29. Những sai lầm thường gặp khi chính sách trải qua ba pha

### 29.1. Permit tại API được coi là giấy phép vĩnh viễn

**Hậu quả:** user rời team hoặc tenant suspend mà worker vẫn cấp resource. **Sửa:** policy version + re-evaluation trước side effect nhạy cảm, provider IAM scope.

### 29.2. Chỉ đưa policy vào portal form

**Hậu quả:** CLI/CI bot bypass bằng API trực tiếp. **Sửa:** backend PEP, source of truth và guards ở provider.

### 29.3. Policy ở worker nhưng không có resource binding

**Hậu quả:** worker dùng external ID do caller gửi để xóa resource khác. **Sửa:** verified tenant context, authoritative resource binding, account/owner checks.

### 29.4. Recheck mọi thứ ở mọi bước nhưng không phân loại rủi ro

**Hậu quả:** workflow chậm và dễ outage vì PDP, trong khi những bước chỉ đọc/log không cần reauth mức cao. **Sửa:** gate theo action risk, TTL, critical revocations và obligations.

### 29.5. Chỉ dùng policy version mới mà không pin intent

**Hậu quả:** module/template đổi khi job đang chạy, approval không còn đúng plan. **Sửa:** immutable intent, template/module digest và expected revision.

### 29.6. Runtime observer mất kết nối mà portal vẫn báo Compliant

**Hậu quả:** trạng thái an toàn giả. **Sửa:** provenance, observedAt, freshness SLA và UNKNOWN/STALE.

### 29.7. Auto-remediation mọi vi phạm

**Hậu quả:** có thể xóa DB hoặc tạo controller conflict. **Sửa:** severity/risk classification, field ownership, approval và verify.

### 29.8. Hết quota/budget là xóa resource

**Hậu quả:** mất dữ liệu và phá ứng dụng. **Sửa:** policy phân biệt new admission, existing usage, cleanup và retention.

### 29.9. Policy error được xử lý như DENY của user

**Hậu quả:** support nhầm, developer bị đổ lỗi. **Sửa:** phân biệt INDETERMINATE/ERROR và DENY, với status/runbook.

### 29.10. Một global service account có quyền mọi tenant

**Hậu quả:** bug hoặc credential compromise lan rộng. **Sửa:** identity theo provider/account/environment và defense in depth.

### 29.11. Chỉ lưu trạng thái cuối mà bỏ lịch sử quyết định

**Hậu quả:** không giải thích vì sao request đã được nhận nhưng job bị chặn. **Sửa:** immutable policy decision events theo từng phase.

### 29.12. Policy thay đổi được rollout đồng thời toàn hệ

**Hậu quả:** một rule sai làm dừng mọi golden path. **Sửa:** versioning, test, canary, rollback, metrics.

## 30. Checklist đưa chính sách đa pha vào production

1. **Capability/action:** đã xác định action nào có side effect, độ nhạy và completion conditions?
2. **Tenant scope:** immutable tenant ID, service owner và environment được xác minh?
3. **Authority:** nguồn danh tính, grants, entitlements, quota, approval, resource bindings rõ?
4. **Request PEP:** backend áp AuthN/AuthZ, profile, guardrails và admission chứ không chỉ UI?
5. **Policy model:** decision, reason, obligations, unknown/error và policy version có schema?
6. **Quota:** atomic reservation đa cấp, idempotency và cleanup trạng thái chưa rõ?
7. **Budget:** actuals, forecast, freshness và exception/approval được diễn giải?
8. **Operation:** intent, policy evidence, target logical ID, template/plan version được lưu bền vững?
9. **202 semantics:** chỉ accepted sau commit; workflow async không phụ thuộc browser?
10. **Execution gate:** recheck đúng critical attributes trước side effect?
11. **TOCTOU:** lease/fencing, resource version, provider IAM và idempotency được thiết kế?
12. **Plan validation:** IaC diff đúng account/tenant/region/resource, approval gắn digest?
13. **CI/CD:** untrusted repo jobs, bot scope và environment protection được thực thi?
14. **GitOps:** desired state owner rõ; không có controller conflict?
15. **Kubernetes/provider:** admission/IAM bảo vệ ngay điểm ghi và ngăn cross-tenant?
16. **Runtime compliance:** observer, policy bundle, conditions và freshness có nguồn bằng chứng?
17. **Drift:** phân biệt configuration, ownership, quota, policy và application health?
18. **Remediation:** rule nào audit-only, auto-correct hoặc cần approval? Có runbook?
19. **Policy changes:** immediate/prospective/grace-period được định nghĩa cho in-flight và existing resource?
20. **Exceptions:** scope, expiry, reason, approval, compensating controls và audit?
21. **Break-glass:** đường khẩn cấp hạn chế, có escalation và reconciliation sau đó?
22. **Fail-safe:** PDP/identity/quota outage không biến thành permit trái quyền?
23. **Availability:** có last-known-good/cache rules theo risk tier và canary rollback?
24. **State integrity:** request, execution, runtime compliance không bị trộn thành một cờ?
25. **Observability:** policy latency, denial reasons, stuck jobs, compliance lag và DevEx metrics?
26. **Cross-tenant:** read/write tests chứng minh không lộ hoặc thay tài nguyên team khác?
27. **Recovery:** provider unknown outcome, webhook trùng, restore checkpoint và cleanup đã thử?
28. **Governance:** policy changes có owner, version, review, tests và gradual rollout?
29. **Incident response:** trạng thái cho developer có reason và nextAction, không khuyên retry mù quáng?
30. **Readback:** tài liệu/runbooks và mẫu tests được cập nhật khi thêm golden path mới?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, một chính sách bảo vệ đáng tin không kết thúc khi developer bấm “Tạo”. **Chính sách lúc yêu cầu** quyết định ý định nào được nhận và ghi bền vững; **chính sách lúc thực thi** kiểm tra lại quyền/guardrails trước side effect và áp chốt kiểm soát qua IaC, CI/CD, GitOps, Kubernetes và cloud IAM; **chính sách trong quá trình vận hành** liên tục đối chiếu trạng thái thực, phát hiện drift và chọn remediation an toàn.

Khung thiết kế thực dụng là: **verified principal/tenant/target → policy admission + quota reservation → immutable intent và policy evidence → execution recheck + scoped provider IAM → readiness verification → continuous compliance observation → remediation có ownership/audit**. Những policy thay đổi trong khi operation đang chờ phải có hiệu lực và transition semantics rõ; những resource đã tạo phải được xử lý theo retention, data safety và resource ownership, không bị xóa mù quáng.

Một IDP tốt giúp developer **biết vì sao yêu cầu được chấp nhận, vì sao bước thực thi có thể bị chặn sau đó và tài nguyên hiện có tuân thủ chính sách hay không**. Đồng thời, đội platform có thể **giới hạn quyền giữa các nhóm, kiểm soát quota/chi phí, xử lý lỗi nhất quán và đo trải nghiệm developer** mà không biến guardrails thành những bước phê duyệt thủ công không cần thiết.
