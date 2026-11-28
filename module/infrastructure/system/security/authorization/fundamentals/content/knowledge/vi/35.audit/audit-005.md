# Audit admin action: Kiểm toán hành động quản trị có đặc quyền

## 1. Vì sao cần audit hành động quản trị?

Trong chương **Audit** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **audit admin action** là quá trình tạo và bảo vệ bằng chứng có thể truy vết về các hành động quản trị: **ai** yêu cầu hoặc thực hiện, **được phép theo chính sách nào**, **thay đổi tài nguyên gì**, **thời điểm nào**, **với kết quả thực tế ra sao** và **ai phê duyệt nếu cần**.

Hành động quản trị thường tác động trực tiếp tới bảo mật: cấp vai trò Admin, thay đổi chính sách truy cập, tạo khóa API, bật impersonation, tắt bảo vệ, xuất dữ liệu nhạy cảm, xóa tenant hoặc phục hồi tài khoản. Một thay đổi được thực hiện hợp lệ vẫn có thể gây hậu quả lớn, nên chỉ ghi các lần **DENY** là chưa đủ. Cần lưu cả hành động **được cho phép và đã thực hiện** để phục vụ điều tra, kiểm toán tuân thủ và đối soát thay đổi.

**Ví dụ:** Quản trị viên Alice của tenant A cấp vai trò Billing Admin cho Bob. Audit cần chỉ rõ Alice là người thực hiện, Bob là đối tượng được cấp quyền, vai trò được thêm, tenant liên quan, chính sách/điều kiện cấp quyền, người phê duyệt nếu có, và kết quả cập nhật thành công hay thất bại. Log kiểu “Admin updated user” không đủ để xác định đã có thay đổi đặc quyền nào.

Theo mục tiêu của module, mọi quyết định phải được đặt trong mô hình **subject – action – resource – context**: xác thực xác định danh tính, còn phân quyền xác định chủ thể có quyền thực hiện hành động cụ thể hay không. RBAC, ABAC, quyền cấp đối tượng và tenant đều góp phần giới hạn quyền quản trị. Audit ghi lại bằng chứng; **audit không thay thế thực thi quyền tại server**.

Sau bài học, người học có thể:

1. Xác định các hành động quản trị cần audit ở cấp hệ thống, tenant và tài nguyên.
2. Phân biệt **yêu cầu quản trị**, **quyết định authorization**, **phê duyệt** và **thay đổi đã commit**.
3. Thiết kế sự kiện audit có actor, effective subject, tenant, action, resource, policy version và before/after tối thiểu.
4. Kết hợp kiểm tra quyền, step-up, separation of duties và ghi audit bền vững trong luồng thay đổi.
5. Hạn chế sửa/xóa audit, rò rỉ dữ liệu và nhầm lẫn danh tính trong impersonation, delegation và job nền.
6. Kiểm thử độ bao phủ và tính nhất quán của bằng chứng audit khi có lỗi, retry, cạnh tranh và truy cập chéo tenant.

## 2. Hành động nào được xem là admin action?

Không phải mọi request tới trang quản trị đều tạo ra thay đổi đặc quyền. Cần phân loại theo **tác động thực tế**.

| Nhóm hành động | Ví dụ | Rủi ro cần quan sát |
| --- | --- | --- |
| **Identity & account** | Khóa/mở tài khoản, reset MFA, đổi trạng thái người dùng | Chiếm tài khoản, cắt quyền truy cập trái phép |
| **Role & permission** | Cấp/thu hồi Admin, sửa ACL, tạo grant tạm thời | Leo thang đặc quyền hoặc truy cập ngoài phạm vi |
| **Policy configuration** | Sửa RBAC/ABAC, điều kiện tenant, quy tắc phê duyệt | Làm yếu lớp kiểm soát truy cập |
| **Secrets & integrations** | Tạo/thu hồi API key, xoay khóa kết nối, thay webhook | Mở đường truy cập mới hoặc làm lộ bí mật |
| **Security settings** | Tắt MFA bắt buộc, thay cấu hình log/audit, thay trust boundary | Giảm khả năng phòng vệ và điều tra |
| **Data management** | Export hàng loạt, xóa/khôi phục bản ghi, đổi ownership | Thất thoát hoặc thay đổi dữ liệu quan trọng |
| **Tenant & organization** | Thêm quản trị viên tenant, chuyển ownership, xóa tenant | Mất cách ly tenant, tác động diện rộng |
| **Break-glass / JIT** | Kích hoạt quyền khẩn cấp, quyền nâng tạm thời | Lạm dụng quyền đặc biệt khó quan sát |
| **Delegation & impersonation** | Nhân viên hỗ trợ thao tác thay khách hàng | Nhầm lẫn ai đã thao tác, lạm dụng quyền ủy quyền |

Các thao tác đọc như **view security settings** cũng có thể cần audit nếu chúng làm lộ bí mật hoặc dữ liệu nhạy cảm. Tần suất ghi và trường dữ liệu khác nhau theo mức rủi ro, chính sách và yêu cầu pháp lý. Không nên chỉ nhận diện admin action dựa trên role tên “Admin”: bất kỳ ai có quyền thực hiện một **hành động đặc quyền** đều nằm trong phạm vi audit đó.

### Ba lớp tài nguyên thường bị bỏ sót

1. **Tài nguyên cấp tổ chức/tenant:** cấu hình tenant, danh sách thành viên, policy, liên kết SSO.
2. **Tài nguyên cấp đối tượng:** user cụ thể, dự án, hóa đơn, tập dữ liệu, API key hoặc phiên bản ACL.
3. **Tài nguyên của chính hệ thống audit:** chính sách lưu giữ, quyền xem/xuất log, cấu hình chuyển log hoặc khóa ký sự kiện.

Hành động sửa chính sách audit và quyền truy cập audit thường nhạy cảm như thao tác sửa quyền truy cập dữ liệu. Chúng cũng cần để lại dấu vết có thể phát hiện được.

## 3. Phân biệt authorization decision và kết quả thực thi

Một admin action thường đi qua nhiều trạng thái; mỗi trạng thái trả lời một câu hỏi khác nhau.

| Sự kiện | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **ADMIN_ACTION_REQUESTED** | Ai yêu cầu thay đổi nào? | Alice yêu cầu cấp Billing Admin cho Bob |
| **AUTHORIZATION_DECISION** | Policy cho phép Alice đề xuất/thực hiện không? | PERMIT với policy v17 |
| **STEP_UP_VERIFIED** | Đã thỏa mức bảo đảm xác thực bắt buộc chưa? | Passkey được xác minh cho yêu cầu này |
| **ADMIN_ACTION_APPROVED** | Ai đã phê duyệt nội dung và phạm vi nào? | Carol phê duyệt yêu cầu R42 |
| **ADMIN_ACTION_COMMITTED** | Thay đổi thực sự đã được lưu bền vững chưa? | Vai trò Billing Admin đã thêm cho Bob |
| **ADMIN_ACTION_FAILED** | Thất bại ở bước nào? | Conflict: quyền đã thay đổi trong lúc chờ |
| **ADMIN_ACTION_REVOKED / ROLLED_BACK** | Thay đổi hoặc quyền tạm thời có được thu hồi không? | Grant JIT hết hạn hoặc bị thu hồi |

**PERMIT khác SUCCEEDED.** Alice có thể có quyền sửa ACL, nhưng database lỗi trước khi commit nên không có ACL nào thay đổi. Nếu chỉ ghi “Alice được PERMIT”, người điều tra không thể kết luận rằng Bob đã nhận quyền. Ngược lại, nếu chỉ ghi trạng thái thành công mà không có quyết định chính sách, sẽ khó chứng minh sự thay đổi đã qua kiểm tra authorization hợp lệ.

~~~mermaid
sequenceDiagram
    participant A as Admin client
    participant API as Admin API / PEP
    participant PDP as Policy engine
    participant DB as Resource DB + Outbox
    participant AUD as Audit store

    A->>API: Request grant role
    API->>API: Authenticate actor and tenant
    API->>PDP: Evaluate subject/action/resource/context
    PDP-->>API: PERMIT or DENY + obligations
    alt DENY
        API->>AUD: Record denied attempt (safe fields)
        API-->>A: Access denied
    else PERMIT
        API->>API: Verify step-up and approvals if required
        API->>DB: Transaction: recheck, mutate role, append audit outbox
        DB-->>API: Commit / conflict / failure
        API-->>A: Result
        DB->>AUD: Deliver durable audit event (retry + dedupe)
    end
~~~

Ở bước thực thi, backend cần tái kiểm tra các điều kiện có thể thay đổi: quyền của Alice, tenant, version của đối tượng, phê duyệt còn hiệu lực và phạm vi grant. Sơ đồ thể hiện trình tự khái niệm; cách lưu sự kiện từ chối bên ngoài transaction và việc xác nhận audit bền vững cần được lựa chọn theo yêu cầu hệ thống.

## 4. Mô hình subject, action, resource, context cho audit

Ví dụ Alice cấp quyền cho Bob:

| Thành phần | Giá trị minh họa | Lưu ý khi ghi audit |
| --- | --- | --- |
| **Actor** | Alice, session S7 | Người thực sự thao tác; lấy từ principal đã xác thực |
| **Action** | user:grant-role | Chuẩn hóa bằng enum do server định nghĩa |
| **Resource** | User Bob trong tenant A | Phân biệt người thao tác và người được thay đổi |
| **Context** | Tenant A, role Billing Admin, policy v17, request R42 | Chỉ lưu thuộc tính cần thiết và đáng tin cậy |
| **Decision** | PERMIT, yêu cầu step-up/approval | Quyết định của PDP và nghĩa vụ cần đáp ứng |
| **Effect** | Thêm role Billing Admin phiên bản 12 → 13 | Phải có bằng chứng từ transaction đã commit |

Khi chính sách dùng **RBAC**, reason có thể thể hiện Alice có quyền **user:grant-role**. Với **ABAC**, cần biết phạm vi tenant, độ nhạy của role, loại tài nguyên và điều kiện ngữ cảnh. Với **object-level authorization**, quyền quản lý user này không đồng nghĩa quyền quản lý tất cả user. Nếu Bob thuộc tenant B và Alice chỉ quản trị tenant A, thao tác phải bị từ chối; audit không được nhầm lẫn việc biết ID của Bob với quyền sửa đối tượng.

### Actor, subject và target không phải lúc nào cũng giống nhau

Đối với thao tác thông thường:

~~~text
actorId            = alice
effectiveSubjectId = alice
targetUserId       = bob
~~~

Khi nhân viên hỗ trợ impersonate người dùng:

~~~text
actorId            = support-agent-3
effectiveSubjectId = customer-user-8
targetUserId       = customer-user-9
delegationId       = delegate-71
~~~

Audit phải phân biệt **người khởi tạo thực tế**, **danh tính/quyền đang được sử dụng**, và **đối tượng chịu tác động**. Nếu chỉ ghi effectiveSubjectId, người điều tra có thể quy nhầm hành động cho người dùng bị impersonate. Việc ghi delegationId không đủ cấp quyền: server còn phải xác minh phạm vi, thời hạn và quyền của quan hệ ủy quyền.

## 5. Thiết kế schema sự kiện admin audit

Các trường nên có kiểu rõ ràng và version hóa; tên dưới đây là ví dụ tham khảo, không phải chuẩn cố định:

| Trường | Vai trò |
| --- | --- |
| **eventType, schemaVersion** | Loại sự kiện và phiên bản cấu trúc |
| **eventId, occurredAt** | Định danh sự kiện và thời điểm phát sinh từ server |
| **requestId, traceId, operationId** | Liên kết yêu cầu, dịch vụ và ý định nghiệp vụ |
| **actorId, effectiveSubjectId, principalType** | Ai thực sự thao tác và quyền của ai đang được xét |
| **tenantId, resourceTenantId** | Tenant đang hành động và tenant sở hữu tài nguyên |
| **action, resourceType, resourceId** | Hành động và đối tượng cụ thể |
| **decision, reasonCode** | PERMIT/DENY/INDETERMINATE và lý do được chuẩn hóa |
| **policyId, policyVersion** | Chính sách thực sự dùng để đánh giá |
| **approvalId, stepUpEvidenceRef** | Tham chiếu bằng chứng bổ sung; không ghi OTP hoặc secret |
| **beforeSummary, afterSummary** | Dữ liệu thay đổi đã được tối giản, không chứa bí mật |
| **resourceVersionBefore/After** | Phiên bản đối tượng để phát hiện cập nhật đồng thời |
| **result, failureStage** | COMMITTED/FAILED/REJECTED và vị trí xảy ra lỗi |
| **sourceService, channel, runAsId** | Nơi phát sinh, API/CLI/job, danh tính workload thực thi |

Một event có thể không có mọi trường. Chẳng hạn, **DENY** trước khi tải được resource trong tenant có thể chỉ có resource ID do caller yêu cầu, chưa được xác minh và cần ghi dưới dạng tham chiếu hạn chế. Không truy vấn dữ liệu của tenant khác chỉ để hoàn thiện bản ghi audit.

### Ví dụ JSON: cấp role thành công

~~~json
{
  "eventType": "ADMIN_ACTION_COMMITTED",
  "schemaVersion": 1,
  "eventId": "evt-5028",
  "operationId": "op-1041",
  "requestId": "req-9321",
  "occurredAt": "2026-11-28T10:10:00Z",
  "sourceService": "admin-api",
  "channel": "api",
  "actorId": "user-alice",
  "effectiveSubjectId": "user-alice",
  "principalType": "user",
  "tenantId": "tenant-a",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceId": "user-bob",
  "decision": "PERMIT",
  "reasonCode": "AUTHORIZED_ROLE_ADMIN",
  "policyId": "role-management",
  "policyVersion": "v17",
  "stepUpEvidenceRef": "step-up-check-41",
  "approvalId": "approval-72",
  "beforeSummary": {
    "roles": ["Viewer"]
  },
  "afterSummary": {
    "roles": ["Viewer", "BillingAdmin"]
  },
  "resourceVersionBefore": 12,
  "resourceVersionAfter": 13,
  "result": "COMMITTED"
}
~~~

Các ID là ví dụ minh họa. Trong sản phẩm, danh sách role có thể nhạy cảm và cần giới hạn ai được đọc event. Khi ghi thay đổi API key, password reset, secret rotation hoặc thông tin thanh toán, không ghi **giá trị bí mật trước/sau**. Thay vào đó lưu các thuộc tính không bí mật như trạng thái, version hoặc loại thay đổi; khi cần bằng chứng mạnh hơn, dùng tham chiếu tới dữ liệu được bảo vệ riêng.

### Ví dụ sự kiện từ chối

~~~json
{
  "eventType": "ADMIN_ACTION_REJECTED",
  "schemaVersion": 1,
  "eventId": "evt-5029",
  "requestId": "req-9322",
  "occurredAt": "2026-11-28T10:12:00Z",
  "actorId": "user-dave",
  "tenantId": "tenant-b",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceRef": "requested-id-masked",
  "decision": "DENY",
  "reasonCode": "RESOURCE_NOT_VISIBLE",
  "result": "REJECTED"
}
~~~

Sự kiện này không xác nhận người dùng mục tiêu thực sự tồn tại trong tenant A. Nếu API cố tình che giấu sự tồn tại, phản hồi công khai có thể là 404 chung; mã lý do nội bộ và quyền truy cập tới audit vẫn được kiểm soát.

## 6. Ghi nhận trước/sau: đủ kiểm toán và tối thiểu dữ liệu

Đối với thao tác quản trị, auditor thường cần biết **đã thay đổi cái gì**, không chỉ tên action. Nhưng ghi toàn bộ đối tượng before/after có thể gây lộ dữ liệu cá nhân hoặc secret.

| Hành động | Ghi nên có | Tránh ghi |
| --- | --- | --- |
| Cấp role | User ID, role được thêm, tenant, version trước/sau | Mật khẩu, toàn bộ hồ sơ nhân sự |
| Thu hồi role | Role bị gỡ, grant ID, người thu hồi, lý do nghiệp vụ | Toàn bộ danh sách token/session |
| Đổi chính sách | Policy ID, version trước/sau, diff đã lọc, approval | Secret hoặc biểu thức chứa thông tin nhạy cảm không cần thiết |
| Reset MFA | User ID, loại phương thức bị reset, trạng thái, người phê duyệt | Recovery code, seed TOTP, OTP |
| Tạo API key | Key ID, scopes, TTL, owner, thời gian tạo | Giá trị API key, hash có thể bị lạm dụng |
| Đổi cấu hình SSO | Provider ID, thuộc tính cấu hình được đổi, version | Client secret, khóa riêng, token |
| Export dữ liệu | Dataset, phạm vi, số lượng/định dạng nếu hợp lệ, export ID | Dữ liệu thực tế của tệp xuất |
| Xóa tài nguyên | Resource ID, loại, version, yêu cầu/approval và kết quả | Snapshot chứa bí mật nếu không có chính sách bảo vệ riêng |

Nên sử dụng **allowlist những trường được audit**, thay vì tự động serialize toàn bộ request body hoặc đối tượng database. Nếu một trường chưa có phân loại rõ, không mặc định ghi nó. Với dữ liệu định danh cá nhân, dùng mã tham chiếu, tokenization hoặc kiểm soát truy cập cụ thể theo yêu cầu.

### Dữ liệu do caller kiểm soát

Admin có thể nhập description, lý do thay đổi hoặc tên đối tượng chứa xuống dòng, nội dung giả log hoặc dữ liệu bí mật. Hệ thống cần **structured logging**, giới hạn kích thước, chuẩn hóa ký tự và lọc dữ liệu. Không sử dụng nguyên văn reason người dùng nhập làm reasonCode của policy; có thể lưu businessJustificationRef riêng và giới hạn quyền đọc.

## 7. Authorization và nghĩa vụ bảo vệ hành động quản trị

Quyền admin không phải quyền “toàn năng” trong mọi tenant. Trước khi đổi role, khóa tài khoản hoặc sửa policy, server cần:

1. Xác thực principal và tenant đang hoạt động từ nguồn tin cậy.
2. Tải đối tượng theo đúng tenant; không chấp nhận tenant/role từ body như bằng chứng quyền.
3. Kiểm tra **action permission**, ACL/ownership, phạm vi role mà admin có quyền cấp và các thuộc tính ABAC.
4. Xác định có cần **step-up authentication**, phê duyệt hai người hoặc quyền nâng tạm thời không.
5. Ràng buộc bằng chứng step-up/approval vào **giao dịch cụ thể**, gồm role đích, target user, tenant và phiên bản tài nguyên.
6. Kiểm tra lại điều kiện ngay trước commit để xử lý việc thu hồi quyền hoặc thay đổi dữ liệu.
7. Commit thay đổi và bằng chứng audit theo chính sách độ bền của hệ thống.

Ví dụ: Alice có quyền sửa vai trò Viewer và Analyst nhưng không được cấp Tenant Owner. Server phải đánh giá **role được cấp** như thuộc tính của action/resource, không chỉ kiểm tra Alice có quyền **user:edit** chung. Nếu thiếu quyền, dù Alice hoàn thành MFA vẫn phải DENY.

### Step-up và separation of duties

Hành động nhạy cảm có thể cần xác thực mạnh hoặc phê duyệt độc lập. Audit phải lưu tham chiếu **ai xác minh, ai phê duyệt, phê duyệt nội dung nào**, thời điểm và trạng thái; không ghi proof bí mật. Người lập và người duyệt không được trùng nhau nếu chính sách yêu cầu phân tách nhiệm vụ.

Phê duyệt cần ràng buộc với thay đổi cụ thể. Nếu trong lúc chờ duyệt, role đích chuyển từ Viewer sang Tenant Owner, approval cũ không còn đủ căn cứ để thực thi. Thay đổi nội dung sau phê duyệt cần đánh giá lại và có thể yêu cầu phê duyệt mới.

## 8. Ghi audit nhất quán với transaction nghiệp vụ

Một lỗi thường gặp là thay đổi role thành công rồi mới gọi logger bên ngoài:

~~~typescript
await users.grantRole(targetUserId, "BillingAdmin");
await auditService.sendEvent(event); // Có thể thất bại sau khi role đã đổi.
~~~

Nếu auditService timeout, role đã được cấp nhưng không có bằng chứng bền vững. Với admin action yêu cầu audit bắt buộc, cần kiến trúc gắn việc **thay đổi dữ liệu và ghi bằng chứng** vào cùng ranh giới nhất quán.

### Transactional outbox

Khi dữ liệu nghiệp vụ và outbox cùng một database, có thể ghi thay đổi và một sự kiện audit cần phát trong **cùng transaction**:

~~~mermaid
flowchart TD
    A[Nhận lệnh quản trị] --> B[Xác thực, kiểm tra tenant và policy]
    B --> C{Đã đủ quyền/nghĩa vụ?}
    C -- Không --> D[Từ chối và ghi attempt event an toàn]
    C -- Có --> E[Database transaction]
    E --> F[Khóa/version check + tái kiểm tra]
    F --> G{Điều kiện vẫn hợp lệ?}
    G -- Không --> H[Rollback]
    G -- Có --> I[Cập nhật tài nguyên]
    I --> J[Insert immutable audit outbox event]
    J --> K{Commit thành công?}
    K -- Không --> H
    K -- Có --> L[Thao tác đã commit, event chờ chuyển]
    L --> M[Outbox publisher gửi audit]
    M --> N[Audit store lưu + dedupe]
~~~

Outbox bảo đảm **bản ghi ý định audit bền vững cùng transaction**, không có nghĩa audit store đã nhận ngay. Cần retry, dedupe theo eventId, giám sát backlog và cảnh báo nếu publisher bị lỗi. Nếu quy định yêu cầu **audit store xác nhận trước khi tác động có hiệu lực**, hệ thống phải xây dựng cơ chế riêng đáp ứng yêu cầu mạnh hơn này.

### Mẫu TypeScript (pseudocode theo tầng service)

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type GrantRoleCommand = {
  targetUserId: string;
  role: "Viewer" | "Analyst" | "BillingAdmin";
  expectedVersion: number;
  operationId: string;
};

async function grantRoleWithAudit(
  actor: Principal,
  command: GrantRoleCommand,
  requestId: string
) {
  // Định dạng lệnh và operationId được xác minh; operationId có
  // ràng buộc duy nhất để retry không cấp quyền trùng.
  validateGrantRoleCommand(command);

  return database.transaction(async (tx) => {
    const target = await tx.users.findForUpdate(
      command.targetUserId,
      actor.tenantId
    );
    if (!target) throw new Error("NOT_FOUND");
    if (target.version !== command.expectedVersion) {
      throw new Error("RESOURCE_CONFLICT");
    }

    // Phải kiểm tra policy và nghĩa vụ step-up/phê duyệt
    // từ thông tin đáng tin cậy gần thời điểm ghi.
    const grant = await authorization.assertCanGrantRole({
      actor,
      tenantId: actor.tenantId,
      target,
      role: command.role,
      transaction: tx
    });
    await stepUpAndApproval.assertBoundAndSatisfied({
      actor,
      target,
      role: command.role,
      operationId: command.operationId,
      policyVersion: grant.policyVersion,
      transaction: tx
    });

    // updateRoleVersionChecked phải cập nhật đúng một đối tượng,
    // hoặc ném conflict để toàn bộ transaction rollback.
    const before = auditSafeRoleSummary(target);
    const updated = await tx.users.updateRoleVersionChecked({
      targetUserId: target.id,
      tenantId: actor.tenantId,
      expectedVersion: target.version,
      grantRole: command.role
    });
    const after = auditSafeRoleSummary(updated);

    // Unique operationId + eventId giúp dedupe retry.
    await tx.auditOutbox.insertUnique({
      eventType: "ADMIN_ACTION_COMMITTED",
      schemaVersion: 1,
      eventId: secureRandomId(),
      operationId: command.operationId,
      requestId,
      actorId: actor.userId,
      tenantId: actor.tenantId,
      action: "user:grant-role",
      resourceType: "user",
      resourceId: target.id,
      decision: "PERMIT",
      policyVersion: grant.policyVersion,
      approvalId: grant.approvalId,
      beforeSummary: before,
      afterSummary: after,
      resourceVersionBefore: target.version,
      resourceVersionAfter: updated.version,
      result: "COMMITTED"
    });

    return { operationId: command.operationId, version: updated.version };
  });
}
~~~

Các hàm trên minh họa **hợp đồng cần triển khai**, không phải mã có thể chạy độc lập. Để an toàn với thay đổi quyền đồng thời, chính sách đánh giá trong transaction phải đọc dữ liệu phân quyền theo mức nhất quán phù hợp, khóa hoặc kiểm tra version của grant/policy phụ thuộc; khóa riêng hàng user đích chưa bảo đảm quyền actor không bị thu hồi giữa lúc đánh giá và commit.

**Không được dùng audit event thay thế quyền thật.** Việc ghi **decision: PERMIT** chỉ hợp lệ khi service thực sự có quyết định cho phép và đã kiểm tra đủ nghĩa vụ. Mã ví dụ giả định **auditSafeRoleSummary** chỉ lấy các trường đã được cho phép ghi, **insertUnique** dùng ràng buộc database và không phát thêm sự kiện với cùng operation khi retry.

## 9. Ghi nhận trường hợp thất bại, bị từ chối và chưa xác định

Hành động quản trị có thể dừng trước hoặc sau khi mở transaction. Cần có mô hình sự kiện thống nhất:

| Tình huống | Decision / result | Dấu vết nên có |
| --- | --- | --- |
| Không có phiên hợp lệ | Authentication failure / REJECTED | Kênh, thời gian, requestId, reason đã lọc |
| Thiếu quyền quản trị | DENY / REJECTED | Actor, tenant, action, resource ref hợp lệ, policy và reason |
| Resource ngoài tenant | DENY hoặc not visible / REJECTED | Không tiết lộ resource ngoài quyền |
| Policy engine lỗi hoặc thiếu context | INDETERMINATE / NOT_EXECUTED | Lỗi hạ tầng, correlation, không commit |
| Chưa hoàn thành step-up | REQUIRE_STEP_UP / PENDING | Challenge/request ref, không ghi “COMMITTED” |
| Phê duyệt bị từ chối | DENY hoặc CANCELLED theo state machine | Người duyệt, yêu cầu, reason, thời điểm |
| Conflict khi thực thi | PERMIT trước đó / FAILED | Lý do conflict, không có afterSummary giả |
| Commit thành công | PERMIT / COMMITTED | Before/after tối thiểu, version, actor, approval |
| Tác động ngoài hệ thống chưa rõ | PERMIT / UNKNOWN_OUTCOME | Operation ID, trạng thái đối soát, không khẳng định thành công |

Các lần **DENY** và **INDETERMINATE** thường không nằm trong transaction cập nhật thành công vì transaction đó không được commit. Vì vậy, cần đường audit attempt riêng, có thể là audit service hoặc kho bền vững độc lập. Đường này cũng phải có ràng buộc quyền truy cập, lọc dữ liệu và giám sát mất event.

Nếu pipeline ghi sự kiện từ chối thất bại, không được biến DENY thành PERMIT. Chính sách có thể yêu cầu dừng thao tác nhạy cảm khi không bảo đảm được audit. Những lỗi hạ tầng này cần được phát hiện qua telemetry riêng.

## 10. Audit trong hệ thống nhiều tenant

Chỉ role “Tenant Admin” không đủ để sửa user thuộc tenant khác. Mỗi admin action phải được giới hạn bằng tenant của principal và tenant sở hữu resource.

Ví dụ:

~~~text
Actor:     alice, TenantAdmin của tenant-a
Action:    user:disable
Resource:  user-bob, thuộc tenant-b
Decision:  DENY
Result:    REJECTED
~~~

Audit chỉ nên ghi những thuộc tính mà server biết hợp lệ. Khi API chỉ tìm tài nguyên trong tenant-a và không tìm được, không được tự kết luận user-bob thuộc tenant-b nếu chưa có dữ liệu được phép truy vấn. Mã reason **RESOURCE_NOT_VISIBLE** có thể chính xác và ít rò rỉ hơn **CROSS_TENANT_RESOURCE_FOUND**.

Các quy tắc bảo vệ:

- API thay đổi role/ACL, bulk admin actions, import và job nền đều thực thi tenant isolation ở server.
- Hệ thống ghi log không vô tình chuyển toàn bộ hoạt động của tenant B vào activity page của tenant A.
- API **xem, tìm kiếm, export hoặc xóa audit** cũng phải kiểm tra RBAC/ABAC, quyền theo đối tượng và tenant.
- Quản trị viên ứng dụng thường không được tự xóa/sửa lịch sử audit của hành động mình vừa thực hiện.
- Nếu có **global administrator** được phép đi xuyên tenant, cần policy rõ ràng, phạm vi công việc, ghi actor/tenant đích và giám sát đặc biệt.

## 11. Impersonation, delegation, break-glass và service account

### Impersonation và delegation

Đối với thao tác do nhân viên hỗ trợ thực hiện thay khách hàng, ghi **initiating actor**, **effective subject**, tenant, delegation/grant ID và giới hạn của ủy quyền. Tránh gán mọi thay đổi vào tài khoản khách hàng bị impersonate hoặc tài khoản service chung. Mỗi lần bắt đầu/kết thúc impersonation cũng là một sự kiện cần audit.

### Break-glass và quyền nâng tạm thời

Quyền khẩn cấp nên có request/grant ID, người cấp, lý do công việc, phạm vi, TTL, thời điểm bắt đầu/kết thúc và người chịu trách nhiệm. Audit cần ghi cả **việc kích hoạt quyền** và **mọi hành động thực hiện trong thời gian quyền có hiệu lực**. Hết hạn hoặc thu hồi quyền cần sự kiện riêng, có liên kết tới grant gốc.

### Service account và automation

Job nền thường dùng service identity có quyền database rộng, nhưng audit vẫn cần biết **ai đã khởi tạo**, tenant, action, phạm vi được ủy quyền và **run-as identity**. Một lệnh được lập lịch từ tháng trước không tự động hợp lệ tại thời điểm thực thi; chính sách có thể yêu cầu kiểm tra lại quyền khi job chạy.

| Tình huống | Actor nên ghi | Thông tin bổ sung |
| --- | --- | --- |
| Admin gọi API trực tiếp | Người dùng admin | Session, requestId, action/resource |
| Support impersonate user | Support agent | Effective subject và delegation ID |
| Job theo lịch của admin | Admin khởi tạo | JobId, runAs service, policy at execution |
| Cơ chế tự động của hệ thống | Service/workload identity | Mục tiêu, hệ thống phê duyệt, policy, operationId |
| Break-glass | Người kích hoạt grant | Grant/approval, TTL, lý do, phạm vi, giám sát |

Một service account có quyền hạ tầng không được dùng làm lý do bỏ qua authorization nghiệp vụ của actor hoặc tenant đã khởi tạo lệnh.

## 12. Bảo vệ tính toàn vẹn và chống sửa/xóa audit

Audit có giá trị khi có thể tin rằng sự kiện **đầy đủ trong phạm vi cam kết**, khó bị thay đổi trái phép và có thể truy xuất khi điều tra.

Các biện pháp phù hợp tùy rủi ro:

1. **Append-only hoặc immutable storage:** hạn chế sửa/xóa tùy ý, đặt quyền riêng cho nhà quản trị audit.
2. **Separation of duties:** người cấp role không đồng thời có quyền chỉnh sửa hoặc vô hiệu hóa bằng chứng audit của chính mình.
3. **Access control cho audit:** RBAC/ABAC, phân tách tenant, nguyên tắc quyền tối thiểu và kiểm soát export.
4. **Integrity verification:** có thể dùng hash chain, chữ ký số, versioning hoặc lưu trữ WORM để phát hiện sửa đổi theo threat model.
5. **Reliable delivery:** transactional outbox/inbox, deduplication, retry, cảnh báo backlog và dead-letter queue.
6. **Time synchronization:** thời gian từ server đáng tin cậy, nhận diện event đến muộn, lưu cả occurredAt và ingestedAt khi cần.
7. **Retention & legal hold:** quy định thời hạn lưu, xóa theo chính sách và yêu cầu điều tra; không tự hứa giữ vĩnh viễn.

**Hash chain không tự bảo đảm sự kiện đầy đủ.** Nếu một hành động chưa từng tạo event, hash của các event còn lại vẫn có thể hợp lệ. Cần giám sát độ bao phủ các entry point và đối soát với thay đổi dữ liệu thực tế.

### Đối soát dữ liệu với audit

Định kỳ hoặc khi điều tra có thể so sánh role grant hiện tại với sự kiện **GRANTED/REVOKED** theo operation ID và version, kiểm tra những thay đổi không có dấu vết hợp lệ. Đối soát phải tính tới migration, backfill, recovery hoặc job có thẩm quyền; các đường này cũng cần event riêng.

## 13. Retention, quyền riêng tư và dữ liệu nhạy cảm

Audit chứa lịch sử hành động của con người và metadata tài nguyên; đôi khi chính bản ghi audit có thể bộc lộ hoạt động bí mật của tổ chức. Cần phân loại dữ liệu trước khi quyết định trường nào được lưu.

**Nên giữ:** định danh đã chuẩn hóa, mã hành động, phiên bản policy, quyết định, reasonCode, reference của approval, trạng thái thực thi, before/after an toàn và correlation ID.

**Tránh giữ:** mật khẩu, OTP, recovery code, bearer token, cookie, private key, giá trị API key, raw payload chứa dữ liệu cá nhân không cần thiết, số tài khoản đầy đủ và SQL parameter nhạy cảm.

Đối với dữ liệu cần truy xuất được để điều tra, có thể dùng **tham chiếu tới kho bảo vệ riêng** với quyền truy cập chặt, encryption và thời hạn lưu phù hợp. Hash không khóa của dữ liệu dễ đoán không nên mặc định coi là đã ẩn danh. Việc xóa/sửa theo yêu cầu riêng tư và nghĩa vụ giữ bằng chứng cần được cân bằng theo chính sách và quy định áp dụng; không có một thời hạn chung cho mọi doanh nghiệp.

## 14. Correlation, replay, retry và thực thi qua nhiều service

Một admin action có thể tạo nhiều sự kiện, nhưng chúng cần liên kết với **cùng một ý định nghiệp vụ**:

~~~text
operationId = op-1041
  requestId=req-9321  ADMIN_ACTION_REQUESTED
  decisionId=dec-77   AUTHORIZATION_DECISION PERMIT
  stepUpId=s-41       STEP_UP_VERIFIED
  approvalId=a-72     ADMIN_ACTION_APPROVED
  eventId=evt-5028    ADMIN_ACTION_COMMITTED
  auditStoreId=aud-88 EVENT_INGESTED
~~~

**eventId** định danh một bản ghi audit. **decisionId** định danh một lần đánh giá chính sách. **requestId** liên kết một request HTTP. **operationId** liên kết một ý định nghiệp vụ qua retry hoặc worker. Không nên đếm mỗi event PERMIT là một lần cấp role thành công.

Idempotency và retry cần bảo đảm:

- Client gửi lại cùng operationId/idempotency key thì không thực thi role change hai lần.
- Nếu cùng key nhưng payload khác (chuyển từ Billing Admin sang Tenant Owner) thì từ chối xung đột.
- Hai request song song không thể dùng cùng challenge hoặc phê duyệt một lần để tạo hai thay đổi.
- Worker phân biệt **PENDING, PROCESSING, COMMITTED, FAILED, UNKNOWN_OUTCOME** và đối soát trước khi gửi lại lệnh bên ngoài.
- Nếu sự kiện outbox được gửi lại, audit sink dedupe bằng eventId trong phạm vi nguồn đáng tin cậy, đồng thời không bỏ sót những event khác có cùng operationId.

Khi một admin command gọi hệ thống bên ngoài, database transaction nội bộ không thể hoàn tác tác động đã được gửi qua mạng. Cần **provider idempotency, state reconciliation** và audit trạng thái trung gian, thay vì ghi COMMITTED ngay khi gửi HTTP request.

## 15. Xử lý khi audit subsystem không khả dụng

Hệ thống phải xác định rõ **hành động nào cần audit bắt buộc** và mức xác nhận cần thiết.

| Sự cố | Cách xử lý gợi ý |
| --- | --- |
| Không ghi được audit outbox cùng role change | Rollback thay đổi đặc quyền |
| Audit sink chậm nhưng event đã được commit trong outbox | Theo chính sách có thể tiếp tục, giám sát backlog và retry |
| Policy yêu cầu audit sink xác nhận trước khi commit | Không công bố thành công cho tới khi đáp ứng điều kiện hoặc áp dụng giao thức đã thiết kế |
| Kênh audit các attempt bị lỗi | Vẫn DENY khi thiếu quyền; cảnh báo sự cố ghi log |
| Nguồn thời gian không đồng bộ | Ghi nhận sai lệch và khôi phục; không tin timestamp từ client |
| Không đọc được policy hoặc approval | Fail closed, không cấp role hoặc sửa ACL |
| Khôi phục database từ backup | Phát sự kiện recovery/migration riêng và đối soát log thay đổi |

Không dùng **logger.info()** bất đồng bộ làm bằng chứng chắc chắn rằng sự kiện đã lưu bền vững. Nếu hành động thực sự phải để lại audit, cơ chế lưu cần đáp ứng cam kết ở mức transaction/acknowledgement phù hợp. Cũng không cho phép thay đổi role thành công chỉ vì audit subsystem đang lỗi.

## 16. Điều tra và phát hiện bất thường

Từ admin audit, đội bảo mật có thể đặt những câu hỏi:

- Ai đã cấp Tenant Owner trong 24 giờ qua? Có approval và step-up tương ứng không?
- Có lần cấp quyền nào mà actor không có role/quyền hợp lệ tại thời điểm commit?
- Có người dùng nào tự phê duyệt thao tác của chính mình khi chính sách cấm không?
- Có lần tắt audit logging hoặc đổi policy mà không có dấu vết thay đổi theo phiên bản không?
- Quyền break-glass có hết hạn đúng thời điểm và được thu hồi hoàn toàn không?
- Có thao tác quản trị từ service account ngoài lịch chạy thông thường không?
- Có sự kiện ADMIN_ACTION_COMMITTED nào thiếu event authorization hợp lệ hoặc bản ghi outbox tương ứng không?
- Sau đợt deploy policy mới, số lượng role grants hoặc DENY do thiếu quyền có tăng bất thường không?

Các chỉ số có thể gồm: số role grant/revoke theo tenant và loại role, số hành động nhạy cảm thiếu approval, tỷ lệ ADMIN_ACTION_FAILED, số lần dùng break-glass, độ trễ outbox → audit store, event trùng/thiếu, và các thay đổi không có correlation ID. Những tín hiệu này hỗ trợ **điều tra**, chưa tự chứng minh lạm dụng; cần ngữ cảnh nghiệp vụ và đối soát.

## 17. Bài tập tình huống: quản lý role trong SaaS nhiều tenant

Hệ thống có hai tenant **T-A** và **T-B**:

| Thành phần | Thông tin |
| --- | --- |
| Alice | Tenant Admin của T-A, được cấp Billing Admin nhưng không được cấp Tenant Owner |
| Bob | User thuộc T-A, đang có Viewer |
| Carol | Security Approver của T-A, được duyệt thay đổi role nhạy cảm |
| Dave | Tenant Admin của T-B, không có quyền trên T-A |
| Policy | Cấp Billing Admin cần step-up và approval độc lập; cấp Tenant Owner chỉ do Global Security Admin thực hiện |
| Audit | Mọi thay đổi role thành công phải có outbox event trong cùng transaction |

Alice khởi tạo lệnh cấp Billing Admin cho Bob trong yêu cầu R100. Server tạo challenge C100, Alice hoàn thành passkey, Carol duyệt đúng lệnh; transaction cập nhật vai trò của Bob và ghi event E100 vào outbox.

### Câu hỏi

1. Alice hoàn thành passkey nhưng Carol chưa duyệt: được ghi ADMIN_ACTION_COMMITTED không?
2. Carol phê duyệt R100, sau đó Alice đổi role đích thành Tenant Owner rồi vẫn dùng phê duyệt cũ: điều gì xảy ra?
3. Dave biết ID Bob và gửi lệnh thu hồi role của Bob qua API T-A: phải xử lý và audit ra sao?
4. Database đã cập nhật role nhưng outbox insert lỗi trước COMMIT: trạng thái cuối đúng là gì?
5. Outbox phát E100 hai lần do publisher retry: audit store nên xử lý thế nào?
6. Người vận hành support impersonate Alice để thay đổi quyền: audit cần ghi ai?
7. Alice bị thu hồi quyền quản trị sau khi nhận approval nhưng trước khi commit: có được cấp role không?
8. Một script migration thay đổi vai trò của nhiều user: có cần audit không?

### Đáp án giải thích

1. **Không.** Chưa đáp ứng nghĩa vụ approval; ghi trạng thái yêu cầu đang chờ, không tuyên bố thay đổi đã commit.
2. **Từ chối.** Approval và step-up gắn với nội dung cũ; đồng thời Alice không có quyền cấp Tenant Owner.
3. **DENY** vì khác tenant/không có quyền trên target. Ghi attempt với dữ liệu đã lọc; không lộ nội dung user của T-A cho Dave.
4. **Rollback toàn bộ transaction.** Role không được thay đổi nếu ghi outbox bắt buộc thất bại.
5. **Deduplication bằng eventId** trong phạm vi nguồn tin cậy, ghi một bản audit tương ứng với E100 và vẫn theo dõi việc publisher retry.
6. Ghi **support actor thực tế**, effective subject là Alice, delegation/impersonation ID, phạm vi ủy quyền và resource đích.
7. **Không.** Cần tái kiểm tra quyền ngay trước thay đổi; approval không phục hồi quyền bị thu hồi.
8. **Có.** Migration là một đường quản trị đặc quyền; ghi service identity, change ticket/run ID, tenant/scope, danh sách tài nguyên hoặc bản tổng hợp có khả năng đối soát theo yêu cầu bảo mật.

## 18. Ma trận kiểm thử admin audit

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Cấp role được phép và đã commit | Có authorization evidence + ADMIN_ACTION_COMMITTED, đúng actor/target/tenant |
| Request thiếu quyền action | Bị từ chối, không có event COMMITTED giả |
| Admin T-B sửa user T-A | Không thay đổi, audit attempt không tiết lộ dữ liệu ngoài tenant |
| Cấp role vượt phạm vi admin được cấp | DENY dù actor có role Admin |
| Step-up chưa đạt hoặc proof hết hạn | Không thực thi; audit ghi đúng trạng thái |
| Người lập tự phê duyệt khi bị cấm | DENY approval, không commit |
| Thay đổi payload sau khi được duyệt | Approval không khớp, từ chối |
| Quyền actor bị thu hồi trước commit | Không commit khi tái đánh giá policy |
| Hai commit đồng thời cùng operation | Chỉ một thay đổi có hiệu lực, audit không nhân đôi hiệu ứng |
| Outbox insert thất bại | Transaction rollback thay đổi |
| Publisher gửi lại cùng eventId | Sink dedupe, không mất event khác |
| Audit sink chậm sau commit | Backlog/alert và retry theo chính sách |
| Thay đổi dữ liệu thất bại sau PERMIT | Không có event COMMITTED; có outcome FAILED phù hợp |
| Admin tạo/xoay API key | Audit chỉ lưu keyId/scopes/version, không lưu secret |
| Impersonation/delegation | Có actor thật, effective subject và delegation scope |
| Job nền chạy bằng service account | Có initiating actor, runAs, tenant, policy và outcome |
| User T-A xem audit T-B | Bị từ chối ở API audit |
| Payload chứa newline hoặc chuỗi giả log | Structured event không bị log injection |
| Thay đổi role bằng script/bulk endpoint | Vẫn có bằng chứng quản trị và khả năng đối soát |
| Phục hồi/migration database | Có dấu vết quy trình và đối soát trạng thái sau phục hồi |

### Ví dụ kiểm thử integration

~~~typescript
it("commits role change and durable audit together", async () => {
  const grant = await fixture.approvedRoleGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob",
    role: "BillingAdmin"
  });

  const result = await api.commitGrantAs("alice", grant.id);
  expect(result.status).toBe(200);

  const target = await fixture.loadUser("bob");
  expect(target.roles).toContain("BillingAdmin");

  // Kiểm tra outbox đã commit cùng thay đổi, không chỉ
  // kiểm tra logger mock có được gọi hay chưa.
  const events = await fixture.auditOutboxByOperation(grant.operationId);
  const committed = events.filter(
    (e: any) => e.eventType === "ADMIN_ACTION_COMMITTED"
  );
  expect(committed).toHaveLength(1);
  expect(committed[0]).toMatchObject({
    actorId: "alice",
    tenantId: "tenant-a",
    resourceId: "bob",
    action: "user:grant-role",
    result: "COMMITTED"
  });
});

it("rolls back a role grant if mandatory audit cannot be written", async () => {
  const grant = await fixture.approvedRoleGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob",
    role: "BillingAdmin"
  });
  await fixture.failNextAuditOutboxInsert();

  await expect(api.commitGrantAs("alice", grant.id)).rejects.toBeDefined();
  const target = await fixture.loadUser("bob");
  expect(target.roles).not.toContain("BillingAdmin");
});
~~~

Các test là mẫu minh họa, giả định helper và API kiểm thử được triển khai. Cần kiểm tra thêm việc trả mã HTTP phù hợp, chống truy cập trái tenant và khả năng đối soát audit event khi worker gửi lại. Với lệnh idempotent, lần retry có thể trả kết quả đã có mà không phát sinh thêm thay đổi; test phải kiểm chứng **hiệu ứng thực tế**, không chỉ số lượng response thành công.

## 19. Checklist triển khai

- [ ] Phân loại rõ hành động quản trị cần audit, bao gồm role/ACL, policy, secret, tenant, break-glass và cấu hình audit.
- [ ] Xác thực actor; kiểm tra action, resource, tenant, RBAC/ABAC và object-level authorization ở server.
- [ ] Phân biệt actor thật, effective subject, target resource và service run-as identity.
- [ ] Trước commit, xác minh nghĩa vụ step-up, approval độc lập và chính sách/phiên bản hiện hành.
- [ ] Ghi rõ trạng thái REQUESTED, DECISION, APPROVED, COMMITTED, FAILED hoặc REVOKED, không coi PERMIT là thành công nghiệp vụ.
- [ ] Audit event có schema version, eventId, operationId, policy version, actor, tenant, action, resource và outcome.
- [ ] Before/after chỉ chứa trường được phép ghi; không chứa mật khẩu, token, API key hoặc dữ liệu nhạy cảm thừa.
- [ ] Với thay đổi bắt buộc có audit, việc mutate và ghi sự kiện bền vững nằm trong cùng transaction hoặc giao thức bảo đảm tương đương.
- [ ] Outbox/inbox có retry, dedupe, cảnh báo backlog và đối soát sự kiện thiếu/trùng.
- [ ] Audit log được bảo vệ chống sửa/xóa, giới hạn quyền đọc/export và cách ly tenant.
- [ ] Retention, thời gian, dữ liệu định danh, khôi phục và điều tra có quy định cụ thể.
- [ ] Mọi đường admin gồm API, CLI, bulk, migration, job, support tool và microservice được audit nhất quán.
- [ ] Kiểm thử DENY, chéo tenant, step-up, approval, thu hồi quyền, transaction rollback, race condition và audit sink failure.

**Ghi nhớ:** Audit hành động quản trị phải ghi lại **đúng người, đúng quyền, đúng đối tượng, đúng thay đổi và đúng kết quả thực thi**. Một lịch sử đáng tin cậy cần phối hợp authorization ở server, bằng chứng phê duyệt, transaction hoặc outbox bền vững, bảo vệ thông tin nhạy cảm và khả năng đối soát; chỉ ghi một dòng “admin changed something” là chưa đủ để kiểm toán quyền truy cập.
