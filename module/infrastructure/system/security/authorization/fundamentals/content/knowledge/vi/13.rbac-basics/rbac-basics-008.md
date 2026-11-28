# Role conflict trong RBAC: Khi nhiều vai trò tạo ra xung đột quyền và trách nhiệm

**Role-Based Access Control (RBAC)** cho phép gán quyền thông qua vai trò: người dùng có vai trò `viewer` được đọc tài liệu, người dùng có vai trò `editor` được sửa tài liệu. Nhưng khi một người đồng thời có nhiều vai trò, hoặc một vai trò kế thừa quyền từ các vai trò khác, hệ thống phải biết **khi nào sự kết hợp đó được phép** và **khi nào nó vi phạm quy tắc kiểm soát**.

**Role conflict** (xung đột vai trò) thường chỉ tình huống các vai trò được gán hoặc kích hoạt cùng nhau gây ra vi phạm quy tắc nghiệp vụ, đặc biệt là **separation of duties (SoD)** — phân tách nhiệm vụ. Ví dụ: người tạo yêu cầu thanh toán không được tự phê duyệt yêu cầu đó. Ngoài ra, khi vai trò đóng góp các quyền trái nhau với chính sách ABAC hay ranh giới tenant, hệ thống còn phải giải quyết **xung đột trong quyết định cấp quyền**.

Bài học thuộc chương **RBAC nền tảng**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chúng ta xét vai trò trong mô hình **subject – action – resource – context**, kết hợp quyền cấp đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập. Xác thực một người dùng thành công **không đồng nghĩa** người đó được phép thực hiện mọi hành động mà một vai trò có thể gợi ý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nhiều vai trò hợp lệ** với **xung đột vai trò theo ràng buộc SoD** và **xung đột Allow/Deny giữa các chính sách**.
2. Giải thích quan hệ `user → role → permission`, quyền kế thừa theo role hierarchy và vai trò được kích hoạt trong phiên.
3. Thiết kế **Static Separation of Duties (SSD/SSoD)** và **Dynamic Separation of Duties (DSD/DSoD)**, nêu được giới hạn của từng loại.
4. Kiểm tra ràng buộc vai trò theo **đúng tenant, action và đối tượng nghiệp vụ**, kể cả khi role đến từ nhóm hoặc kế thừa.
5. Viết logic ở server để ngăn người tạo tự phê duyệt, thiếu quyền, vượt tenant và cấu hình role xung đột.
6. Lập ma trận kiểm thử, ghi audit và rà soát các thay đổi role/role hierarchy an toàn.

## 2. RBAC cơ bản: Có nhiều role không nhất thiết là xung đột

Trong RBAC, một **role** là tập quyền nghiệp vụ đã định nghĩa. Người dùng có thể được **gán** nhiều role; một phiên có thể **kích hoạt** một tập con của những role mà người dùng được quyền sử dụng. Các thuật ngữ:

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| Subject | User `u-17` | Danh tính đã được xác thực |
| Role assignment | `u-17` là `editor` và `viewer` trong tenant A | Chỉ ra role được gán cho subject trong một phạm vi |
| Permission | `report:read`, `report:update` | Hành động nghiệp vụ role được phép thực hiện |
| Active roles | Chỉ kích hoạt `viewer` trong một phiên làm việc | Xác định tập role tham gia quyết định trong phiên đó |
| Resource | Báo cáo `R42` thuộc tenant A | Đối tượng thật cần bảo vệ |
| Context | Active tenant, session, MFA, thời điểm | Điều kiện cần xem xét bên cạnh role |

Ví dụ người có cả `viewer` và `editor`, trong đó `editor` cho phép đọc và sửa báo cáo, **không tự tạo xung đột**. Nếu hai role chỉ mang quyền cho phép tương thích nhau, tập permission hiệu lực có thể là hợp của các quyền được cấp, sau khi áp dụng các ràng buộc và chính sách bảo vệ khác.

Ngược lại, giả sử ứng dụng quản lý thanh toán có hai role:

- `requester`: tạo và gửi yêu cầu chi tiền.
- `approver`: duyệt yêu cầu chi tiền.

Nếu một người vừa tạo vừa duyệt chính yêu cầu của mình, bước kiểm soát độc lập mất ý nghĩa. **Xung đột ở đây nằm trong quy trình nghiệp vụ**, ngay cả khi cả hai role đều chỉ cấp các permission hợp lệ và không hề có quy tắc `Deny` tường minh trong RBAC cốt lõi.

### Ba dạng thường bị gọi chung là “role conflict”

| Dạng | Ví dụ | Cách xử lý chính |
|---|---|---|
| **Conflict khi gán role** | Tổ chức cấm cùng một tài khoản có cả `requester` và `approver` | SSD: từ chối role assignment gây xung đột |
| **Conflict khi kích hoạt role** | Được gán hai role nhưng không được dùng chúng đồng thời trong một phiên | DSD: kiểm tra tập active roles |
| **Conflict theo hành động/đối tượng** | Người từng tạo hóa đơn chuyển sang role approver và muốn duyệt hóa đơn đó | Quy tắc nghiệp vụ dựa trên `createdBy`, đối tượng và lịch sử, độc lập với thời điểm kích hoạt role |

Ngoài ba dạng trên còn có **policy conflict**: RBAC cho phép `report:update` nhưng ABAC từ chối vì báo cáo đã khóa. Trường hợp này cần thuật toán kết hợp chính sách (ví dụ deny-overrides), không thể giải quyết chỉ bằng cách loại bớt một role.

## 3. Static Separation of Duties: Chặn xung đột ngay khi gán

**Static Separation of Duties (SSD)** là ràng buộc trên **các role được gán cho một subject**, thường theo cùng một miền quản trị như tenant hoặc tổ chức. Nếu policy quy định `requester` và `approver` xung đột tĩnh, hệ thống phải từ chối lệnh gán role thứ hai khi người dùng đang có role thứ nhất.

Ví dụ:

| Subject | Tenant | Role hiện có | Role muốn gán | Theo SSD |
|---|---|---|---|---|
| An | A | `requester` | `approver` | **Từ chối** |
| Bình | A | `auditor` | `approver` | Có thể chấp nhận nếu không có ràng buộc khác |
| An | B | `requester` | `approver` | **Từ chối** trong tenant B |
| An | A | `requester` | `requester` | Không phát sinh xung đột mới |

Trong ví dụ mỗi tenant áp dụng SSD riêng. Hệ thống có thể cần SoD **toàn tổ chức** với những loại nhiệm vụ nhất định; khi đó không được chỉ kiểm tra trong từng tenant. **Phạm vi của ràng buộc là quyết định thiết kế bắt buộc phải được ghi rõ**.

### Kiểm tra cả role kế thừa

Giả sử `finance_manager` kế thừa cả `requester` và `approver`:

```mermaid
flowchart TD
    M[finance_manager] --> R[requester]
    M --> A[approver]
    R --> C[request:create]
    A --> P[request:approve]
```

Mặc dù bảng gán vai trò chỉ có `finance_manager`, **effective roles** đã chứa cả hai vai trò xung đột. Một phép kiểm chỉ nhìn vào role được gán trực tiếp sẽ bỏ sót vi phạm. Trước khi cấp role, cần tính **đóng bắc cầu (transitive closure)** của quan hệ kế thừa và kiểm tra toàn bộ role có hiệu lực.

Nếu chính sách SSD cấm sở hữu đồng thời `requester` và `approver`, thiết kế `finance_manager` như trên thực chất không thể cấp cho người dùng trong phạm vi ấy. Cách sửa là đổi role hierarchy, phân chia vai trò, hoặc dùng ràng buộc DSD và kiểm soát trên từng giao dịch nếu phù hợp nghiệp vụ; không âm thầm miễn SSD cho tên role có chữ “manager”.

### Kiểm tra ngay trong thao tác quản trị role

Một API như `POST /tenants/A/users/u17/roles` phải kiểm tra **người quản trị có quyền gán role**, **người nhận role có membership đúng tenant**, và **tập role sau khi gán không vi phạm SSD**. Việc kiểm tra và ghi cần nhất quán; nếu hai request cùng lúc gán `requester` và `approver`, cả hai không được vượt qua bằng cách cùng đọc trạng thái ban đầu.

Cơ chế khả thi gồm transaction có khóa phù hợp, cập nhật theo phiên bản (optimistic concurrency) hoặc bộ kiểm soát ràng buộc tại nguồn dữ liệu, tùy cách lưu role. Kiểm tra SSD ở frontend chỉ hỗ trợ trải nghiệm, không phải điểm thực thi.

## 4. Dynamic Separation of Duties: Chặn tổ hợp role khi sử dụng

**Dynamic Separation of Duties (DSD)** cho phép subject được gán các role có thể xung đột nhưng **hạn chế tập role kích hoạt trong một phiên hoặc ngữ cảnh làm việc**. Ví dụ chuyên viên được phép làm requester vào buổi sáng và approver cho công việc độc lập vào buổi chiều, nhưng không được sử dụng hai role cùng lúc trong một session nếu policy cấm.

| Assigned roles | Active roles trong phiên | Theo DSD cấm requester + approver đồng thời |
|---|---|---|
| `requester`, `approver` | Chỉ `requester` | Hợp lệ |
| `requester`, `approver` | Chỉ `approver` | Hợp lệ |
| `requester`, `approver` | Cả hai | **Từ chối kích hoạt** |
| Chỉ `requester` | `approver` | Từ chối vì role chưa được gán/ủy quyền |

**DSD đơn thuần không bảo đảm một người không tự duyệt phiếu đã tạo.** Người dùng có thể tạo yêu cầu trong phiên thứ nhất rồi kích hoạt `approver` ở phiên thứ hai. Quy tắc **maker-checker** theo từng giao dịch còn phải kiểm tra `request.createdById !== currentSubject.id`, và có thể phải xét lịch sử sửa hoặc người liên quan tùy quy trình.

Vì vậy có ba thời điểm cần bảo vệ:

1. **Gán role:** SSD kiểm tra tập role được cấp.
2. **Kích hoạt role:** DSD kiểm tra tập role đang hoạt động.
3. **Thực hiện hành động:** PDP kiểm tra role, đối tượng và dữ kiện nghiệp vụ ngay thời điểm request.

Một hệ thống có thể chọn SSD hoặc DSD tùy nghiệp vụ; hai mô hình không mặc định phải bật cùng lúc. Nếu bật cả hai, **mọi ràng buộc áp dụng đều phải được thỏa**.

## 5. Role hierarchy, quyền kế thừa và giới hạn tenant

Role hierarchy giúp tái sử dụng quyền: `editor` có thể kế thừa `viewer`, `team_lead` có thể kế thừa `editor`. Nhưng quyền kế thừa cũng làm **xung đột gián tiếp** và lỗi cấu hình khó phát hiện hơn.

Các nguyên tắc quan trọng:

- **Xác định chiều kế thừa:** `editor → viewer` có nghĩa editor có permission của viewer. Đừng nhầm thành viewer có mọi quyền của editor.
- **Tính cả quan hệ gián tiếp:** `manager → editor → viewer` làm manager có permission đọc, ngay cả khi không gán viewer trực tiếp.
- **Ngăn chu trình sai cấu hình:** `A → B → A` làm thuật toán duyệt role dễ lặp nếu không dùng visited set; cấu hình thường nên được kiểm tra trước khi phát hành.
- **Tôn trọng phạm vi:** role `editor` trong tenant A không trở thành `editor` tenant B vì trùng tên role.
- **Kiểm tra SoD trên role có hiệu lực:** role cấp cao kế thừa role xung đột phải được phát hiện trước khi cấp hoặc kích hoạt.
- **Rà soát khi thay đổi hierarchy:** thêm một cạnh kế thừa mới có thể làm nhiều tài khoản đang hoạt động đột nhiên có tập role xung đột.

### Tenant-scoped role: Role không tồn tại độc lập với ngữ cảnh

Thay vì lưu “Alice là editor” chung chung, nên mô tả có phạm vi:

```text
subject = alice
role = editor
tenant = alpha

subject = alice
role = viewer
tenant = beta
```

Khi Alice truy cập `PATCH /tenants/beta/reports/R42`, PDP phải xác minh tenant hiện hoạt, membership và tenant của `R42`, rồi chỉ lấy role hợp lệ trong **beta**. Quyền editor ở **alpha** không được sử dụng. Nếu hệ thống có role cấp nền tảng áp dụng đa tenant, role đó cần một policy riêng định nghĩa rõ tài nguyên và hành động được phép, không suy quyền từ tên `admin`.

## 6. Quy trình giải quyết role conflict trong API

Giả sử Lan có role `requester` và `approver` ở tenant A theo chính sách DSD. Lan gọi:

```http
POST /api/requests/REQ-72/approve
Authorization: Bearer <verified-token>
```

Server nên thực hiện:

1. **Xác thực session:** lấy subject ID và tenant hiện hoạt từ phiên/token đã được xác minh; không tin `X-Role` hoặc `tenantId` tùy ý do client gửi.
2. **Ánh xạ action:** route tạo hành động `request:approve`, không cho client đổi thành `request:read`.
3. **Resolve resource:** tải yêu cầu `REQ-72`, `tenantId`, `createdById`, trạng thái và version từ database/PIP.
4. **Tải role được gán:** tra membership và assignment hiện hành, có phạm vi tenant, từ nguồn có thẩm quyền.
5. **Kiểm tra active roles:** chỉ cho phép kích hoạt role mà người dùng được hưởng (tính cả kế thừa nếu policy cho phép); chặn tổ hợp vi phạm DSD.
6. **Áp dụng SoD cấp đối tượng:** nếu `REQ-72.createdById === currentSubject.id` thì từ chối, kể cả khi role approver đang được kích hoạt hợp lệ.
7. **Đánh giá permission và điều kiện còn lại:** role phải có `request:approve`, yêu cầu phải ở trạng thái `submitted`, subject còn hiệu lực và không có quy tắc Deny khác.
8. **Thực thi ở server:** PEP chỉ cho phép sau khi PDP quyết định hợp lệ; ghi có điều kiện theo tenant, status và version, đồng thời lưu audit.

```mermaid
flowchart TD
    A[API approve request] --> B[Xác thực subject và tenant hiện hoạt]
    B --> C[Resolve request và tải role đáng tin]
    C --> D{Đúng tenant và session hợp lệ?}
    D -- Không --> X[Deny, không ghi]
    D -- Có --> E{Active roles hợp lệ theo DSD?}
    E -- Không --> X
    E -- Có --> F{Có quyền approve?}
    F -- Không --> X
    F -- Có --> G{createdBy khác subject và status submitted?}
    G -- Không --> X
    G -- Có --> H[Permit, ghi có điều kiện và audit]
```

**PEP** là điểm chặn request, **PDP** tính quyết định quyền; **PIP** cung cấp role/membership, thông tin subject và thuộc tính tài nguyên; **PAP** quản lý policy SoD, hierarchy và điều kiện nghiệp vụ. Một số triển khai gom chức năng thành một service, nhưng trách nhiệm kiểm tra vẫn cần rõ ràng.

## 7. Ví dụ TypeScript: kiểm tra SSD, DSD và maker-checker

Ví dụ sau là mô hình học tập, trong đó policy cấm kích hoạt đồng thời `requester` và `approver`. Các role assignment và phiên phải được lấy từ nguồn tin cậy ở server. Một số tổ chức còn bật SSD để cấm **gán** cả hai role; hàm kiểm tra SSD được thể hiện riêng để không nhầm với quy tắc DSD.

```ts
type Role = "requester" | "approver" | "auditor" | "finance_manager";

// Vai trò cấp cao kế thừa permission của các vai trò thấp hơn.
const inherited: Record<Role, readonly Role[]> = {
  requester: [],
  approver: [],
  auditor: [],
  finance_manager: ["requester", "approver"],
};

function effectiveRoles(input: readonly Role[]): Set<Role> {
  const result = new Set<Role>();
  function visit(role: Role): void {
    if (result.has(role)) return; // ngăn lặp nếu đồ thị có chu trình
    result.add(role);
    for (const parent of inherited[role]) visit(parent);
  }
  for (const role of input) visit(role);
  return result;
}

function violatesSoD(roles: ReadonlySet<Role>): boolean {
  return roles.has("requester") && roles.has("approver");
}

// Dùng ở API quản trị role nếu tenant đang áp dụng SSD.
function canAssignRole(
  currentAssignments: readonly Role[],
  requestedRole: Role
): boolean {
  return !violatesSoD(effectiveRoles([...currentAssignments, requestedRole]));
}

// Dùng ở bước kích hoạt role nếu tenant áp dụng DSD.
function canActivateRoles(
  assigned: readonly Role[],
  requestedActive: readonly Role[]
): boolean {
  const entitled = effectiveRoles(assigned);
  // Không thể kích hoạt role không được hưởng từ assignment/hierarchy.
  if (!requestedActive.every(role => entitled.has(role))) return false;
  return !violatesSoD(effectiveRoles(requestedActive));
}

type UserContext = {
  subjectId: string;         // danh tính đã xác thực
  activeTenantId: string;    // session đã xác minh
  accountActive: boolean;
  sessionValid: boolean;
  tenantMemberships: string[];
  assignedRolesByTenant: Record<string, Role[]>;
  activeRoles: Role[];       // lựa chọn đã được server xác minh ở phiên
};

type PaymentRequest = {
  id: string;
  tenantId: string;
  createdById: string;
  status: "draft" | "submitted" | "approved";
  version: number;
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

function authorizeApproval(
  user: UserContext,
  resource: PaymentRequest
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!user.accountActive || !user.sessionValid)
    return deny("invalid_identity_or_session");

  const tenant = user.activeTenantId;
  if (!user.tenantMemberships.includes(tenant) || resource.tenantId !== tenant)
    return deny("tenant_boundary");

  const assigned = user.assignedRolesByTenant[tenant];
  if (!Array.isArray(assigned))
    return deny("role_attributes_unavailable"); // fail closed

  if (!canActivateRoles(assigned, user.activeRoles))
    return deny("invalid_active_role_combination");

  if (!effectiveRoles(user.activeRoles).has("approver"))
    return deny("missing_approver_permission");

  // Maker-checker: người tạo không được tự duyệt, kể cả đã đổi session.
  if (resource.createdById === user.subjectId)
    return deny("self_approval_prohibited");

  if (resource.status !== "submitted")
    return deny("invalid_resource_state");

  return { effect: "Permit", reason: "approval_allowed" };
}
```

### Phân tích kết quả của mã

| Input | Kết quả | Lý do |
|---|---|---|
| Có `requester`, muốn thêm `approver` trong tenant bật SSD | `canAssignRole = false` | Cặp role bị cấm khi gán |
| Có `finance_manager`, bật SSD | `canAssignRole(..., finance_manager) = false` | Role cấp cao kế thừa cả hai role xung đột |
| Được gán cả hai trong hệ thống dùng DSD; chỉ kích hoạt `approver` | `canActivateRoles = true` | Không kích hoạt đồng thời role xung đột |
| Được gán cả hai; kích hoạt cả `requester` và `approver` | `canActivateRoles = false` | Vi phạm DSD |
| Kích hoạt `approver` hợp lệ nhưng tự duyệt phiếu mình tạo | `Deny` | SoD theo đối tượng, DSD không thay thế được |
| Approver tenant A duyệt phiếu tenant B | `Deny` | Ranh giới tenant |
| Approver khác người tạo, phiếu `submitted`, đúng tenant | `Permit` | Thỏa điều kiện minh họa |

Trong đoạn mã, `finance_manager` cố ý là **ví dụ cấu hình hierarchy mâu thuẫn**. Nếu muốn role quản lý có thể làm cả hai loại công việc ở các thời điểm khác nhau, cần xem lại ràng buộc SSD/DSD và quy trình phê duyệt; không dùng tên role như ngoại lệ tự động.

Lưu ý triển khai: TypeScript chỉ kiểm tra kiểu khi biên dịch. Dữ liệu role từ token, database hoặc API nội bộ cần **validate runtime** để tránh một chuỗi role bất kỳ làm lỗi `inherited[role]` hoặc chính sách; lỗi đánh giá phải dẫn đến chặn. Logic trên giả định `UserContext` là dữ liệu được tạo ở server từ nguồn tin cậy; không nhận `activeRoles` hoặc `assignedRolesByTenant` từ JSON body của client mà không xác minh.

## 8. Tích hợp với API và cập nhật nhất quán

Kiểm tra SoD cần diễn ra ở **hai điểm khác nhau**: khi thay đổi role và khi thực thi hành động nghiệp vụ.

### 8.1. API gán role

```ts
// Pseudocode; helper phụ thuộc cơ sở dữ liệu và cơ chế identity cụ thể.
async function assignRole(req: HttpRequest) {
  const admin = await requireVerifiedAdministrator(req);
  const tenant = await requireManagedTenant(admin, req.params.tenantId);
  const targetUser = await loadVerifiedTenantMember(req.params.userId, tenant.id);
  const requestedRole = parseKnownRole(req.body.role); // validate allowlist

  // Transaction/conditional update để tránh hai request đồng thời qua SSD.
  return withRoleAssignmentTransaction(async tx => {
    const assigned = await tx.lockAndReadAssignedRoles(targetUser.id, tenant.id);
    if (!canAssignRole(assigned, requestedRole))
      return conflictResponse("role_conflict");
    await tx.addRole(targetUser.id, tenant.id, requestedRole);
    await tx.auditRoleAssignment(admin.id, targetUser.id, tenant.id, requestedRole);
    return okResponse();
  });
}
```

Thao tác này chỉ minh họa trường hợp tenant bật **SSD**. Nếu tenant chủ đích dùng **DSD thay cho SSD**, việc gán cả hai có thể hợp lệ, nhưng kích hoạt role vẫn phải bị kiểm soát tại thời điểm làm việc. Khi role được gán qua nhóm hoặc role hierarchy thay đổi, cần áp dụng lại ràng buộc tương ứng; kiểm tra duy nhất một lệnh gán thủ công là chưa đủ.

### 8.2. API duyệt yêu cầu

```ts
// Pseudocode; không phải toàn bộ ứng dụng có thể chạy độc lập.
async function approvePayment(req: HttpRequest) {
  const user = await loadTrustedUserContext(req);
  const payment = await loadPaymentRequest(req.params.requestId);
  if (!payment) return notFoundResponse();

  const decision = authorizeApproval(user, payment);
  await auditAuthorization({
    subjectId: user.subjectId, resourceId: payment.id,
    tenantId: payment.tenantId, action: "request:approve", decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Giữ tenant, trạng thái và phiên bản tại thời điểm ghi.
  const updated = await approveIfStillSubmitted({
    requestId: payment.id, tenantId: user.activeTenantId,
    expectedVersion: payment.version, approverId: user.subjectId,
  });
  return updated ? okResponse() : conflictResponse("request_changed");
}
```

Ở tầng dữ liệu, câu lệnh ghi có điều kiện giúp hạn chế **TOCTOU**: request đổi trạng thái hoặc người tạo trước khi ghi. Ví dụ:

```sql
UPDATE payment_requests
SET status = 'approved', approved_by = :verifiedApproverId,
    version = version + 1
WHERE id = :requestId
  AND tenant_id = :verifiedTenantId
  AND created_by_id <> :verifiedApproverId
  AND status = 'submitted'
  AND version = :expectedVersion;
```

Chỉ coi thành công nếu đúng một dòng được cập nhật. Với quyền role/membership do service khác quản lý, transaction ở bảng `payment_requests` không tự đảm bảo dữ liệu role còn mới; hệ thống cần cơ chế đồng bộ/kiểm tra lại phù hợp yêu cầu thu hồi quyền. Quy tắc maker-checker nên được áp dụng cả ở nơi ghi dữ liệu, không chỉ tại giao diện.

## 9. Role conflict và xung đột quyết định Allow/Deny

**RBAC cốt lõi** mô hình hóa quyền bằng role và permission, không nhất thiết có khái niệm “role từ chối” hay thuật toán ưu tiên `Deny`. Khi ứng dụng thêm ABAC, ACL, tenant boundary hoặc policy hiệu lực theo ngữ cảnh, một yêu cầu có thể thỏa role nhưng vẫn bị chặn bởi quy tắc khác.

Ví dụ:

| Kết quả RBAC | Điều kiện bổ sung | Kết quả thực thi |
|---|---|---|
| Role `editor` cho `report:update` | Report `locked` | **Deny** |
| Role `approver` cho `request:approve` | `createdById === subjectId` | **Deny** |
| Role `tenant_admin` trong A | Resource thuộc tenant B | **Deny** |
| Role `viewer` cho `report:read` | Classification `restricted`, clearance không đủ | **Deny** |
| Không role nào cấp permission | Không có quy tắc cho phép khác | **Default deny** |
| Có quyền RBAC nhưng PIP không xác minh được tenant/resource | `Indeterminate`, không đủ dữ kiện | **Fail closed** |

Với mô hình **deny-overrides**, một `Deny` tường minh có thể thắng `Allow` từ RBAC; tuy nhiên tên thuật toán và cách xử lý `Indeterminate` phải phù hợp engine đang dùng. Nếu nghiệp vụ có ngoại lệ khẩn cấp (break-glass), cần policy ngoại lệ riêng với phạm vi và audit rõ ràng. Không coi role `superadmin` là cách tự động bỏ qua mọi ranh giới tenant hoặc mọi quy tắc SoD.

Đừng cố giải quyết mọi xung đột bằng “role nào mạnh hơn thì thắng”. **Role hierarchy** giải quyết quan hệ kế thừa quyền; **SSD/DSD** giới hạn sự kết hợp role; **policy combining** giải quyết các quyết định từ nhiều policy. Chúng là những cơ chế khác nhau.

## 10. Sai lầm thường gặp trong triển khai

### 10.1. Chỉ kiểm tra một role “đại diện”

```ts
// Sai nếu hệ thống có nhiều role:
const currentRole = user.roles[0];
if (currentRole === "approver") return allow();
```

Thứ tự trong mảng role không phải độ ưu tiên. Cần đánh giá đúng tập role hợp lệ, hierarchy, ràng buộc SoD và thuộc tính đối tượng. Dừng ở một `Allow` có thể bỏ qua `Deny` theo ABAC hoặc chính sách maker-checker.

### 10.2. Kiểm tra SSD chỉ trên role trực tiếp

`finance_manager` được gán mà không chứa chuỗi `requester` trong bảng assignment, nhưng lại **kế thừa** `requester` và `approver`. Nếu chỉ kiểm tra tên role được lưu, xung đột không được phát hiện. Cần tính effective roles và kiểm tra sau mọi thay đổi hierarchy.

### 10.3. Tin role do client tự khai

Header `X-Role: approver` hoặc body `{"activeRoles":["approver"]}` không phải bằng chứng được quyền. Phiên/token phải được xác minh, thông tin cấp role phải có nguồn tin cậy và role đã chọn phải thuộc tập có thể kích hoạt. JWT đã ký vẫn có thể chứa role cũ sau khi bị thu hồi; thời gian hiệu lực quyền phải được thiết kế và kiểm thử.

### 10.4. Chỉ dùng DSD, bỏ qua lịch sử giao dịch

Một người có thể chuyển session để lần lượt dùng `requester` và `approver`. Nếu không kiểm tra `createdById` của từng phiếu, người đó vẫn có thể tự duyệt. Với quy trình phức tạp, có thể cần kiểm tra thêm người sửa gần nhất, người thụ hưởng hoặc nhóm quan hệ.

### 10.5. Lẫn role giữa các tenant

Người dùng có `approver` ở tenant A và `requester` ở tenant B có thể là cấu hình hợp lệ theo ràng buộc *theo tenant*. Việc gộp role của hai tenant vào một mảng toàn cục vừa tạo **xung đột giả**, vừa có nguy cơ cho phép nhầm quyền tenant A trên tài nguyên tenant B.

### 10.6. Thiếu kiểm soát đồng thời và cache

Hai lệnh gán role cùng lúc có thể vượt SSD nếu chỉ đọc rồi ghi mà không khóa/version. Khi role bị thu hồi, cache `Permit` cũ cũng có thể kéo dài quyền ngoài thời gian cam kết. Cần thiết kế transaction/khóa, khóa cache theo subject–tenant–action–resource và cơ chế invalidation thích hợp.

## 11. Ma trận kiểm thử role conflict

Giả sử tổ chức A dùng SSD để cấm gán đồng thời `requester` với `approver`; tổ chức B dùng DSD và maker-checker để cho phép phân công linh hoạt. Một bộ test nên bao phủ:

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| C01 | Tenant A: user có `requester`, admin gán thêm `approver` | Từ chối role assignment |
| C02 | Tenant A: user nhận `finance_manager` kế thừa cả hai role | Từ chối do SSD trên effective roles |
| C03 | Tenant B: user được gán cả hai, chỉ kích hoạt `requester` | Hợp lệ nếu role được ủy quyền |
| C04 | Tenant B: user kích hoạt đồng thời `requester` và `approver` | Từ chối activation theo DSD |
| C05 | Tenant B: user chỉ kích hoạt `approver` nhưng duyệt phiếu chính mình tạo | **Deny** theo maker-checker |
| C06 | Tenant B: approver khác creator, đúng tenant, phiếu submitted | `Permit` nếu các điều kiện khác hợp lệ |
| C07 | User là approver ở A nhưng muốn duyệt phiếu tenant B | `Deny` vì sai tenant |
| C08 | Role không được gán nhưng client tự gửi `activeRoles=approver` | Từ chối |
| C09 | PIP role/membership lỗi, thiếu thuộc tính bắt buộc | Không có `Permit`; fail closed |
| C10 | RBAC cho approve, phiếu `draft` hoặc `approved` | Từ chối vì trạng thái |
| C11 | Hai admin gán đồng thời hai role xung đột trong A | Sau commit không tồn tại tổ hợp role vi phạm SSD |
| C12 | Đổi hierarchy để role hiện có kế thừa role bị cấm | Policy/config validation phát hiện, không triển khai quyền vi phạm |
| C13 | Gỡ role rồi dùng token/cache cũ | Quyền thu hồi có hiệu lực theo cam kết |
| C14 | Phiếu đổi trạng thái/creator giữa check và update | Conditional write không tạo phê duyệt trái quyền |

Ví dụ unit test với dữ liệu minh họa ở mục 7:

```ts
const user: UserContext = {
  subjectId: "alice", activeTenantId: "B",
  accountActive: true, sessionValid: true,
  tenantMemberships: ["B"],
  assignedRolesByTenant: { B: ["requester", "approver"] },
  activeRoles: ["approver"],
};
const payment: PaymentRequest = {
  id: "REQ-72", tenantId: "B",
  createdById: "bob", status: "submitted", version: 5,
};

expect(canAssignRole(["requester"], "approver")).toBe(false);
expect(canAssignRole([], "finance_manager")).toBe(false);
expect(canActivateRoles(["requester", "approver"], ["approver"])).toBe(true);
expect(canActivateRoles(["requester", "approver"],
  ["requester", "approver"])).toBe(false);
expect(authorizeApproval(user, payment).effect).toBe("Permit");
expect(authorizeApproval(user, { ...payment, createdById: "alice" }).effect)
  .toBe("Deny");
expect(authorizeApproval(user, { ...payment, tenantId: "A" }).effect)
  .toBe("Deny");
expect(authorizeApproval({ ...user, activeRoles: ["requester", "approver"] },
  payment).effect).toBe("Deny");
```

Các hàm `expect` giả định framework như Jest/Vitest. Đây là **test minh họa**; integration test phải chứng minh API tải role và resource từ nguồn tin cậy, gán role atomically, kiểm tra được hierarchy thật và ghi database với điều kiện phù hợp. Kiểm thử chỉ trên hàm `authorizeApproval` không thể chứng minh endpoint thực không có đường vòng.

## 12. Kiểm toán, rà soát và thay đổi policy

Vì SoD là biện pháp kiểm soát rủi ro nghiệp vụ, audit cần thể hiện cả **thay đổi role** lẫn **hành động sử dụng role**:

- Ai đề nghị và ai phê duyệt việc gán/thu hồi role, thời điểm, tenant, role trước/sau.
- Nguồn role: cấp trực tiếp, nhóm, ủy quyền tạm thời hay kế thừa theo hierarchy.
- Phiên/tập active roles khi thực hiện hành động nhạy cảm.
- Subject, action, canonical resource ID, tenant, kết quả Permit/Deny và reason code (`ssd_violation`, `dsd_violation`, `self_approval_prohibited`...).
- Phiên bản cấu hình role hierarchy, chính sách SoD và kết quả thao tác thật.

Không ghi access token, nội dung giao dịch nhạy cảm hoặc toàn bộ hồ sơ người dùng vào log. Dùng correlation ID và dữ kiện tối thiểu để tái hiện quyết định khi điều tra.

Khi thêm role hoặc thay đổi hierarchy, người quản trị nên đánh giá **cặp role xung đột**, mối quan hệ kế thừa, phạm vi tenant, các tài khoản bị ảnh hưởng và quyền hiện hành. Các kiểm tra tự động có thể phát hiện xung đột trước triển khai; cần kế hoạch xử lý những tài khoản đang có role không còn hợp lệ. Với ngoại lệ tạm thời, xác định người phê duyệt, thời hạn, hành động/đối tượng được miễn và audit rõ ràng, không cấp wildcard không giới hạn.

## 13. Bài tập tình huống

Một hệ thống thanh toán có tenant `north` và `south`. Tại `north`, tổ chức áp dụng DSD: user được gán `requester` và `approver`, nhưng không được kích hoạt đồng thời. User Minh là người tạo phiếu `REQ-103` thuộc `north`; sau đó Minh chuyển sang phiên chỉ kích hoạt `approver` và muốn duyệt phiếu. Cùng lúc, vai trò `finance_manager` của tổ chức được sửa để kế thừa cả `requester` lẫn `approver`. Ở `south`, Minh chỉ có role `auditor`.

**Câu hỏi:**

1. Theo DSD, phiên chỉ kích hoạt `approver` của Minh có hợp lệ không? Điều đó có đủ cho phép duyệt `REQ-103` không?
2. Nếu `north` thay bằng SSD cấm gán đồng thời hai role, hệ thống phải xử lý thế nào khi gán `finance_manager`?
3. Minh có thể dùng role approver ở `north` để duyệt yêu cầu của `south` không? Cần lấy attribute nào từ PIP?
4. Khi hai admin gán hai role xung đột gần như cùng lúc, cơ chế nào bảo đảm SSD sau khi commit?
5. Nếu role bị thu hồi sau khi PDP quyết định nhưng trước khi ghi, cần kiểm soát gì và kiểm thử ra sao?

**Gợi ý:** Phiên của Minh có thể hợp lệ theo DSD nhưng yêu cầu tự duyệt vẫn bị từ chối vì `createdById`. Với SSD, `finance_manager` có effective roles xung đột nên không được cấp theo policy ấy. Tenant và membership phải được xác minh từ nguồn tin cậy, role của `north` không được áp dụng sang `south`. Việc gán role cần transaction/kiểm soát đồng thời; việc phê duyệt cần kiểm tra trạng thái/phiên bản và độ mới của quyền theo cam kết hệ thống.

## 14. Ghi nhớ

**Role conflict trong RBAC** xuất hiện khi việc **gán**, **kích hoạt** hoặc **sử dụng kết hợp các vai trò** vi phạm quy tắc kiểm soát, đặc biệt là separation of duties. **SSD** chặn cặp role khi gán, **DSD** chặn tổ hợp role đang kích hoạt, còn **maker-checker** kiểm tra riêng người thực hiện và nguồn gốc từng đối tượng. Role hierarchy, nhiều tenant và cache quyền có thể tạo xung đột gián tiếp nếu không được đánh giá đúng. Server phải lấy role và resource từ nguồn tin cậy, thực thi chính sách trên đúng subject, action, resource, context và mặc định từ chối khi không có quyết định cho phép an toàn. Kiểm thử các trường hợp kết hợp role, chuyển phiên, đổi tenant, cập nhật đồng thời và thu hồi quyền là cách chứng minh quy tắc SoD hoạt động trong thực tế.
