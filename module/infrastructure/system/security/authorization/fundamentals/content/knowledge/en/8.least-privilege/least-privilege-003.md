# Vertical least privilege — Giới hạn đặc quyền theo cấp quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mô hình quyết định phân quyền gồm **subject (chủ thể), action (hành động), resource (tài nguyên) và context (ngữ cảnh)**. Nguyên tắc **least privilege** yêu cầu mỗi chủ thể chỉ được cấp những quyền cần thiết để hoàn thành công việc, trong phạm vi và khoảng thời gian cần thiết. **Vertical least privilege** tập trung vào việc giới hạn **mức đặc quyền** giữa các cấp vai trò và thao tác, đặc biệt là những quyền quản trị có khả năng ảnh hưởng tới người dùng hoặc tài nguyên khác.

Ví dụ, nhân viên có quyền xem báo cáo không vì thế được phép sửa báo cáo; người được sửa nội dung không mặc nhiên được chia sẻ, cấp quyền cho đồng nghiệp hay quản lý tenant; quản trị viên tenant A không đương nhiên có quyền quản trị tenant B hoặc toàn bộ nền tảng.

Một hệ thống tuân thủ vertical least privilege không chỉ “ẩn nút quản trị” mà phải **từ chối yêu cầu vượt cấp ở server**, bất kể người gọi truy cập qua giao diện, API trực tiếp hay một dịch vụ trung gian.

## 1. Vertical least privilege là gì?

**Vertical least privilege** có thể hiểu là **nguyên tắc quyền tối thiểu theo chiều cấp độ đặc quyền**: mỗi loại principal chỉ có đúng những action cần thiết ở mức quyền được phê duyệt, không tự động kế thừa các khả năng nhạy cảm hơn chỉ vì đã được xác thực hoặc sở hữu một quyền thông thường.

Ví dụ các nhóm hành động có mức tác động tăng dần:

```text
document:read
    └─ document:update
         └─ document:share
              └─ member:grant-role
                   └─ tenant:configure-security
```

Sơ đồ trên chỉ biểu diễn **mức tác động giả định**; đây **không phải** quan hệ kế thừa quyền mặc định. Một người có quyền `document:share` vẫn có thể **không** được `document:update` nếu chính sách doanh nghiệp tách hai nhiệm vụ. Vai trò cũng không phải lúc nào tạo thành một thứ tự tuyến tính “role cao hơn có mọi quyền của role thấp hơn”.

Nguyên tắc thiết kế là:

> **Không có quyền vì “đã đăng nhập”, “có role nào đó”, “đã truy cập được trang” hay “đã được phép làm một hành động gần giống”. Chỉ cho phép khi subject có quyền chính xác với action và resource đang yêu cầu, theo chính sách và context hợp lệ.**

### Phân biệt theo chiều dọc, chiều ngang và phạm vi tenant

| Khía cạnh | Câu hỏi kiểm tra | Ví dụ vi phạm |
| --- | --- | --- |
| **Vertical authorization / privilege** | Chủ thể có được làm **loại hành động có đặc quyền cao hơn** không? | `viewer` gửi API `member:grant-role` để tự nâng thành admin |
| **Horizontal authorization** | Chủ thể có được thao tác **đối tượng ngang cấp của người khác** không? | Editor của tài liệu A sửa tài liệu riêng của editor B |
| **Tenant/scoped authorization** | Quyền đang xét có đúng **tenant, tổ chức, dự án** không? | Admin của tenant A quản lý thành viên tenant B |

Ba chiều có thể giao nhau. Một admin được phép cấp role **tại tenant A** nhưng dùng API đó để nâng role ở tenant B là lỗi **phạm vi** và có thể gây **leo thang đặc quyền**. Một `viewer` sửa tài liệu trong chính tenant mình là lỗi **theo chiều dọc** dù không truy cập chéo tenant.

## 2. Vì sao giới hạn đặc quyền dọc đặc biệt quan trọng?

Các action được cấp đặc quyền cao thường có tác động lan rộng:

- **Thay đổi nội dung hoặc cấu hình:** `document:update`, `tenant:configure`.
- **Thay đổi quyền của người khác:** `share:create`, `member:grant-role`, `group:add-member`.
- **Truy xuất dữ liệu diện rộng:** `report:export-all` hoặc truy vấn không giới hạn, dù user chỉ cần một báo cáo.
- **Quản trị an ninh:** reset MFA, quản lý key/credential, sửa policy hoặc bật/tắt kiểm toán.
- **Thao tác có hệ quả khó hoàn tác:** xóa hàng loạt, chuyển owner, duyệt khoản chi, đổi tenant sở hữu resource.

Nếu một endpoint chỉ kiểm tra “đã đăng nhập” rồi cho phép hành động thuộc nhóm trên, mọi tài khoản hợp lệ đều có thể trở thành điểm xuất phát cho **vertical privilege escalation**. Khi tài khoản hoặc token bị lộ, quyền quá rộng cũng làm tăng đáng kể phạm vi thiệt hại.

Vertical least privilege vì thế không phải quy tắc giao diện; nó là yêu cầu **mô hình quyền, cách cấp role, chính sách runtime, vòng đời ủy quyền và kiểm toán**.

## 3. Thiết kế ma trận quyền theo action, không theo cảm tính về tên role

Giả sử một ứng dụng SaaS quản lý tài liệu sử dụng các role trong **mỗi tenant**:

| Action / role | `viewer` | `editor` | `tenant_admin` |
| --- | :---: | :---: | :---: |
| `document:read` đối tượng được phép | Có | Có | Có, theo quy tắc resource |
| `document:update` đối tượng được phép | Không | Có | Có, theo quy tắc resource |
| `document:share` | Không | Chỉ khi được ủy quyền riêng | Theo chính sách chia sẻ |
| `member:invite` | Không | Không | Có |
| `member:grant-basic-role` | Không | Không | Có |
| `member:grant-tenant-admin` | Không | Không | Không qua API thông thường |
| `tenant:configure-security` | Không | Không | Theo chính sách bổ sung |
| `platform:admin` | Không | Không | Không |

Đây là **ma trận nghiệp vụ minh họa**. Một sản phẩm khác có thể thiết kế `editor` không được share hoặc `tenant_admin` không được đọc tài liệu riêng của thành viên. Không dùng bảng này làm quyền mặc định nếu chưa được chủ sở hữu chính sách phê duyệt.

Điểm quan trọng:

1. **Mỗi action được định danh rõ**; quyền `update` không tự kéo theo `share`, `delete` hoặc `grant-role`.
2. **Role phải gắn với phạm vi**; `tenant_admin` ở A không đồng nghĩa `tenant_admin` ở B.
3. **Role chỉ là một đầu vào**; còn cần kiểm tra resource, ownership, quan hệ, phân loại và context.
4. **Quyền nhạy cảm cần quy trình riêng**; ví dụ cấp `tenant_admin` phải có phê duyệt độc lập, không tái sử dụng API cấp role cơ bản.

### Không nên dùng thứ bậc số cho mọi quyết định

Thiết kế dưới đây có thể gây hiểu nhầm:

```ts
// Không nên giả định: mọi action đều phụ thuộc rank tuyến tính.
const rank = { viewer: 1, editor: 2, tenant_admin: 3 };
if (rank[actor.role] >= rank[requiredRole]) {
  allowEverything();
}
```

Xếp hạng số có thể hữu ích cho một quy tắc phân cấp **được xác định tường minh**, nhưng dễ cấp thêm quyền nếu áp vào mọi action. Ví dụ quyền đọc tài liệu mật có thể phụ thuộc `classification` và quan hệ owner, không phụ thuộc duy nhất role tenant. Hãy ưu tiên **permission/action cụ thể** và ràng buộc policy.

## 4. Áp dụng mô hình subject–action–resource–context

Một yêu cầu nâng quyền như `PUT /tenants/org_a/members/usr_51/role` phải được diễn giải thành quyết định:

```json
{
  "subject": {
    "id": "usr_42",
    "authenticated": true,
    "tenantRole": "tenant_admin"
  },
  "action": "member:grant-role",
  "resource": {
    "memberId": "usr_51",
    "tenantId": "org_a"
  },
  "context": {
    "requestedRole": "editor",
    "stepUpAuthentication": "verified",
    "requestSource": "tenant-management-api"
  }
}
```

Các trường này là **mô hình kết quả đã được server dựng và kiểm tra**, không phải cấu trúc JSON mà client được quyền khai là sự thật. Client chỉ có thể yêu cầu đổi role; server phải truy xuất actor, tenant, target membership, chính sách và thông tin xác thực nâng mức từ các nguồn đáng tin.

Để cho phép cấp role, cần đánh giá đồng thời:

- Actor là ai? Tài khoản có còn hoạt động và phiên có hợp lệ không?
- Actor có quyền `member:grant-role` **trong tenant của target** không?
- Role yêu cầu có nằm trong **tập role actor được phép cấp** không?
- Có đang tự cấp quyền cho mình hoặc người không thuộc tenant không?
- Chính sách có yêu cầu MFA/step-up mới, phê duyệt hoặc tách nhiệm vụ không?
- Target và role assignment có còn ở trạng thái cho phép cập nhật ngay trước lúc ghi không?

Một token có chữ ký hợp lệ chỉ giúp xác thực chủ thể theo giao thức; nó **không chứng minh** các điều kiện phân quyền trên đã đáp ứng.

## 5. Cấu trúc thực thi: PEP không được tin giao diện

```mermaid
flowchart TD
    A[Client gọi action có đặc quyền] --> B[PEP tại server xác thực]
    B -->|Không hợp lệ| U[401: chưa xác thực]
    B --> C[Đọc actor và role assignment hiệu lực]
    C --> D[Tải resource hoặc target từ server]
    D --> E[Đọc policy, tenant và context đáng tin]
    E --> F{PDP có cho action này?}
    F -->|Deny / lỗi / thiếu dữ liệu| G[Từ chối an toàn]
    F -->|Permit| H[Kiểm tra điều kiện bắt buộc]
    H -->|Không đáp ứng| G
    H -->|Đáp ứng| I[Thực thi có kiểm tra nhất quán]
    I --> J[Ghi audit]
    G --> K[Ghi sự kiện từ chối phù hợp]
```

Trong kiến trúc này:

| Thành phần | Trách nhiệm đối với vertical least privilege |
| --- | --- |
| **PEP — Policy Enforcement Point** | Chặn các API quản trị nếu không có quyết định `Permit` hợp lệ |
| **PDP — Policy Decision Point** | Kiểm tra action, role, scope, resource, context và chính sách |
| **PIP — Policy Information Point** | Cung cấp membership, role assignment, quan hệ owner, phân loại tài nguyên từ nguồn tin cậy |
| **PAP — Policy Administration Point** | Quản lý permission matrix, quy trình sửa policy và kiểm soát ai được thay quyền |

Đặt kiểm tra ở **server**, không chỉ trong client. Các lớp như middleware có thể chặn nhóm endpoint theo permission, nhưng kiểm tra ở tầng nghiệp vụ vẫn cần thiết khi action phụ thuộc vào **ID đối tượng, tenant và trạng thái hiện tại**. Nếu endpoint có thể gọi trực tiếp qua HTTP, nó phải bảo vệ ngay cả khi giao diện không hiển thị nút đó.

## 6. Ví dụ TypeScript: ngăn cấp role vượt thẩm quyền

Xét API đổi role của **thành viên đã tồn tại trong tenant**. Chính sách ví dụ:

1. Chỉ user `active` có role `tenant_admin` đang hiệu lực trong **chính tenant cần thay** mới được dùng API này.
2. Không cấp role cho tài khoản `disabled` hoặc cho user không phải thành viên hiệu lực của tenant.
3. Không dùng API này để **tự thay role**.
4. API thông thường chỉ được chọn role `viewer` hoặc `editor`. Role `tenant_admin` cần quy trình cấp quyền riêng với điều kiện kiểm soát bổ sung.
5. Mọi thay đổi đều yêu cầu bằng chứng MFA nâng mức do server xác minh, còn hiệu lực trong **5 phút** tính theo đồng hồ server.
6. Nếu thiếu điều kiện bắt buộc thì từ chối theo mặc định.

Đây là **chính sách giả định để học**, không phải quy định chung cho tất cả ứng dụng. Đặc biệt, việc ngăn tự đổi role chỉ là **một** kiểm soát; nếu actor có thể tạo tài khoản phụ và tự cấp quyền cho nó, hệ thống vẫn cần quy trình phê duyệt, kiểm toán và các giới hạn khác.

### Mô hình dữ liệu và hàm policy

```ts
type TenantRole = "viewer" | "editor" | "tenant_admin";
type BasicGrantRole = "viewer" | "editor";

type Membership = {
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type UserPrincipal = {
  id: string;
  accountStatus: "active" | "disabled";
  memberships: readonly Membership[]; // từ kho quyền phía server
  mfaVerifiedAtMs: number | null; // server xác minh nguồn bằng chứng
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
};

type Decision =
  | { allow: true; reason: "TENANT_ADMIN_CAN_GRANT_BASIC_ROLE" }
  | {
      allow: false;
      reason:
        | "ACCOUNT_INACTIVE"
        | "TENANT_INACTIVE"
        | "NOT_TENANT_ADMIN"
        | "TARGET_OUTSIDE_TENANT"
        | "SELF_ROLE_CHANGE"
        | "ROLE_REQUIRES_SEPARATE_APPROVAL"
        | "MFA_STEP_UP_REQUIRED";
    };

const STEP_UP_MAX_AGE_MS = 5 * 60 * 1000;

function canGrantTenantRole(
  actor: UserPrincipal,
  target: UserPrincipal,
  tenant: Tenant,
  requestedRole: TenantRole,
  nowMs: number
): Decision {
  if (
    actor.accountStatus !== "active" ||
    target.accountStatus !== "active"
  ) {
    return { allow: false, reason: "ACCOUNT_INACTIVE" };
  }
  if (tenant.status !== "active") {
    return { allow: false, reason: "TENANT_INACTIVE" };
  }

  const actorIsAdmin = actor.memberships.some(
    (m) =>
      m.tenantId === tenant.id &&
      m.active &&
      m.role === "tenant_admin"
  );
  if (!actorIsAdmin) {
    return { allow: false, reason: "NOT_TENANT_ADMIN" };
  }

  const targetIsMember = target.memberships.some(
    (m) => m.tenantId === tenant.id && m.active
  );
  if (!targetIsMember) {
    return { allow: false, reason: "TARGET_OUTSIDE_TENANT" };
  }
  if (actor.id === target.id) {
    return { allow: false, reason: "SELF_ROLE_CHANGE" };
  }

  // Role nhạy cảm không thuộc API cấp role cơ bản này.
  if (requestedRole === "tenant_admin") {
    return {
      allow: false,
      reason: "ROLE_REQUIRES_SEPARATE_APPROVAL",
    };
  }

  const mfaAt = actor.mfaVerifiedAtMs;
  if (
    mfaAt === null ||
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt >= STEP_UP_MAX_AGE_MS
  ) {
    return { allow: false, reason: "MFA_STEP_UP_REQUIRED" };
  }

  return {
    allow: true,
    reason: "TENANT_ADMIN_CAN_GRANT_BASIC_ROLE",
  };
}
```

Kiểu `BasicGrantRole` mô tả tập role mà API có thể ghi khi đã được phê duyệt. API cần **kiểm tra schema đầu vào** và giới hạn role được yêu cầu trước khi gọi policy; kiểu của TypeScript không bảo vệ dữ liệu JSON nhận lúc runtime. Nhánh `tenant_admin` được từ chối tường minh để minh họa **trần đặc quyền**. Hệ thống nên có một policy và workflow khác cho việc cấp admin, thay vì thêm `tenant_admin` vào danh sách role hợp lệ của endpoint này.

### Gắn policy vào server endpoint

```ts
// Giả mã tích hợp; các hàm nạp dữ liệu/transaction do ứng dụng triển khai.
const sessionPrincipal = await authenticateRequest(request);
if (!sessionPrincipal) {
  return reply.status(401).send({ error: "UNAUTHENTICATED" });
}

const input = parseRequestedRole(request.body); // chỉ nhận role đã định nghĩa
if (!input.ok) {
  return reply.status(400).send({ error: "INVALID_INPUT" });
}

return db.transaction(async (tx) => {
  const actor = await tx.loadCurrentPrincipal(sessionPrincipal.id);
  const tenant = await tx.loadTenant(request.params.tenantId);
  const target = await tx.loadCurrentPrincipal(request.params.memberId);
  if (!actor || !target || !tenant) {
    return reply.status(404).send({ error: "NOT_FOUND" });
  }

  const decision = canGrantTenantRole(
    actor,
    target,
    tenant,
    input.role,
    Date.now()
  );

  if (!decision.allow) {
    await tx.auditRoleGrantDenied({
      actorId: actor.id,
      targetId: target.id,
      tenantId: tenant.id,
      reason: decision.reason,
    });
    return reply.status(403).send({ error: "ACCESS_DENIED" });
  }

  // Bước ghi phải dựa trên assignment/version còn hiệu lực,
  // không tự tin vào snapshot có thể đã thay đổi.
  await tx.changeBasicMemberRoleWithGuards({
    actorId: actor.id,
    targetId: target.id,
    tenantId: tenant.id,
    role: input.role,
  });
  await tx.auditRoleGranted({
    actorId: actor.id,
    targetId: target.id,
    tenantId: tenant.id,
    role: input.role,
  });
  return reply.status(200).send({ status: "UPDATED" });
});
```

Các hàm `authenticateRequest`, `parseRequestedRole`, `loadCurrentPrincipal`, `changeBasicMemberRoleWithGuards` và ghi audit là **điểm tích hợp minh họa**, không phải API có sẵn. Khi triển khai thật, cần bảo đảm kết quả transaction và HTTP response tuân theo framework, kiểm soát race condition, rollback và audit theo yêu cầu. Một thao tác thay quyền thường cần cập nhật **authz version/invalidation** để decision cache khác không tiếp tục dùng quyền cũ.

### Trần đặc quyền khác giới hạn phạm vi

- **Trần đặc quyền:** API này chỉ có thể cấp `viewer` hoặc `editor`, không có nhánh cấp `tenant_admin`.
- **Giới hạn phạm vi:** ngay cả với `editor`, actor chỉ được đổi role của thành viên **đúng tenant** mà actor có quyền quản trị.
- **Giới hạn đối tượng:** target phải là thành viên hiệu lực, không phải chính actor theo chính sách ví dụ.
- **Giới hạn ngữ cảnh:** cần step-up MFA mới và các quy tắc đồng thời tại bước ghi.

Một quyết định `Permit` cần đáp ứng **tất cả** các giới hạn trên, không phải bất kỳ giới hạn nào riêng lẻ.

## 7. Những kỹ thuật chống leo thang đặc quyền dọc

### 7.1. Phân quyền theo chức năng và tách riêng action nhạy cảm

Thay một kiểm tra chung `isAdmin` bằng permission cụ thể: `member:invite`, `member:change-role`, `member:grant-admin`, `tenant:delete`, `policy:edit`. Mỗi action có thể có điều kiện phê duyệt, phạm vi và người thực hiện khác nhau. Tránh thiết kế API `POST /admin/action` nhận một tên thao tác tùy ý rồi cho chạy với quyền rộng.

### 7.2. Không dựa vào UI hay route name

Ẩn nút “Cấp quyền quản trị” trên UI không bảo vệ endpoint `/api/admin/grant-role`. Một request HTTP thủ công có thể bỏ qua giao diện. Cần thực thi quyền trên **tất cả** đường gọi: HTTP API, GraphQL mutation, RPC, job, CLI quản trị và luồng nội bộ.

### 7.3. Xác định chính xác quyền được cấp và được ủy quyền

Một `editor` được chia sẻ tài liệu có thể sửa nội dung, nhưng không được cấp role editor cho người khác trừ khi policy có quyền `share` riêng. Với ủy quyền thay người dùng, quyền hiệu lực nên bị ràng buộc bởi **quyền của actor/service**, **phạm vi được ủy quyền** và **quyền của subject được đại diện** theo mô hình chính sách đã xác định.

### 7.4. Separation of duties — tách nhiệm vụ

Không nên để một người vừa tạo đề nghị chi vừa duyệt chính đề nghị đó nếu nghiệp vụ yêu cầu kiểm soát độc lập. Tương tự, người yêu cầu cấp quyền admin có thể cần người khác phê duyệt. Tách nhiệm vụ áp dụng ở **từng đối tượng và từng giao dịch**, chứ không chỉ ở tên role.

### 7.5. Step-up, JIT và thời hạn quyền

- **Step-up authentication:** yêu cầu xác thực tăng cường hoặc MFA mới trước hành động nhạy cảm.
- **Just-in-time (JIT) privilege:** cấp quyền quản trị khi thực sự cần, có thời hạn và thu hồi tự động theo thiết kế.
- **Time-bound permission:** bản ghi role/grant có `validUntil`, được kiểm tra bằng thời điểm server và không dùng lại khi đã hết hiệu lực.
- **Break-glass:** tài khoản/quyền khẩn cấp có phạm vi, lý do, thời hạn, ghi audit và hậu kiểm chặt chẽ; không phải cách bỏ qua mọi chính sách thường xuyên.

Các biện pháp này **bổ sung** kiểm tra action/resource. MFA không biến `viewer` thành admin; một ticket đã phê duyệt không tự cấp quyền nếu principal hoặc tenant không còn hợp lệ.

## 8. Đặc quyền của service account và hạ tầng

Vertical least privilege cũng áp dụng cho **workload identity, service account, API key và token máy–máy**. Một service chỉ thực hiện báo cáo không nên có quyền quản lý người dùng hoặc sửa mọi tài nguyên.

Ví dụ:

| Thành phần | Nhu cầu hợp lệ | Quyền không nên cấp chỉ để tiện triển khai |
| --- | --- | --- |
| `svc_report_reader` | `report:read` trên dataset được phê duyệt | `report:delete`, `tenant:grant-role` |
| `svc_notification` | Gửi thông báo theo sự kiện đã cho phép | Đọc toàn bộ tài liệu, đổi role user |
| `svc_membership_admin` | Thực thi thay đổi membership đã được kiểm tra | Tự phát sinh cấp `platform_admin` |
| Build/deploy worker | Triển khai ở môi trường/tài nguyên đã định | Secret hoặc quyền production ngoài nhiệm vụ |

Token nên có **audience và scope** đúng service/resource, hạn sử dụng phù hợp, khả năng thu hồi và kiểm soát cách cấp phát. Không dùng một token có đặc quyền tổ chức toàn cục cho mọi service vì “dễ cấu hình”.

### Nguy cơ confused deputy

Giả sử `svc_membership_admin` có credential đủ mạnh để sửa bảng role. Nếu service nhận `targetUserId` và `newRole` từ client rồi thực thi ngay mà không kiểm tra **caller có quyền ra lệnh cấp role đó không**, service trở thành *confused deputy* (bên có đặc quyền bị lợi dụng). Cần xác thực actor, đánh giá ủy quyền đúng action/target, rồi chỉ dùng credential của service để **thực thi quyết định đã hợp lệ**, không thay thế quyết định.

## 9. Ranh giới tenant, đối tượng và các điều kiện ABAC

Quyền “admin” không nên tồn tại độc lập với câu hỏi **admin ở đâu?**:

```text
principal usr_42:
    tenant A → tenant_admin
    tenant B → viewer

request:
    action   = member:grant-role
    resource = membership của usr_51 tại tenant B

decision = Deny
```

Chủ thể có role quản trị ở A nhưng request hướng vào tài nguyên B thì không có quyền theo A. ID tenant gửi từ client phải được so với **tenant thật của đối tượng**. Đặc biệt, role `platform_operator` dành cho vận hành hạ tầng cũng **không nhất thiết** có quyền đọc dữ liệu khách hàng; những quyền truy cập dữ liệu nên được giới hạn bởi policy riêng, sự chấp thuận và audit nếu có.

Với **ABAC**, một user cùng role có thể chỉ được thao tác khi:

- Tài nguyên có phân loại phù hợp (`classification` và `clearance`).
- Quy trình chưa đóng (`invoice.status === "submitted"`).
- Số tiền nằm trong hạn mức đã được server xác minh.
- MFA hoặc một điều kiện ngữ cảnh đủ mới.
- Quan hệ owner, project hoặc tenant đáp ứng đúng policy.

Với **quyền theo từng đối tượng** và **ReBAC**, quyền trên document A không tự lan sang document B dù cả hai cùng tenant; ngược lại, quyền thông qua folder/group chỉ có hiệu lực nếu chính sách cho phép kế thừa. Thiết kế thiếu những điều kiện này có thể tạo lỗ hổng truy cập ngang hoặc vượt tenant ngay cả khi ma trận role trông hợp lý.

## 10. Những lỗ hổng phổ biến cần phòng ngừa

| Lỗi | Kịch bản | Cách phòng ngừa |
| --- | --- | --- |
| **Broken Function Level Authorization (BFLA)** | `viewer` gọi API `/admin/export-all` không được bảo vệ | Kiểm tra permission/action trên từng endpoint server |
| **Vertical privilege escalation** | User tự gọi `role:grant` để thành `tenant_admin` | Trần role được cấp, kiểm tra actor và quy trình phê duyệt |
| **Mass assignment** | Client gửi `isAdmin=true`, `role="owner"` trong payload cập nhật profile | DTO/schema allowlist; field đặc quyền do server quản lý |
| **Role confusion** | API coi `editor` đồng nghĩa `admin` | Ma trận quyền tường minh theo từng action |
| **Cross-tenant escalation** | Dùng role `tenant_admin` ở A cho tài nguyên B | Scope role theo tenant resource thực tế |
| **IDOR/BOLA** | User có quyền `update` nhưng sửa ID tài liệu người khác | Kiểm tra quyền trên đúng resource, owner và quan hệ |
| **Confused deputy** | Service có quyền rộng chạy lệnh từ caller không được phép | Kiểm tra caller, actor, scope ủy quyền và target trước khi thực thi |
| **Stale privilege** | Role đã bị thu hồi nhưng `Permit` trong cache vẫn còn | Version/invalidation và kiểm tra độ tươi phù hợp |
| **TOCTOU** | Membership/role đổi giữa kiểm tra và ghi | Transaction/locking hoặc cập nhật có điều kiện và kiểm tra lại |
| **Audit bypass** | Action đặc quyền chạy qua job không ghi nhận | Enforce và audit ở mọi lối thực thi, kể cả đường nội bộ |

Đặc biệt, API như `PATCH /users/me` không được tự cập nhật các trường `role`, `permissions`, `tenantId` hoặc `ownerId` chỉ vì chúng có trong JSON. Các trường đặc quyền phải có **đường quản trị riêng** với policy riêng; dùng whitelist trường được sửa và không để ORM tự động ghi mọi thuộc tính từ client.

## 11. Quản lý vòng đời đặc quyền và kiểm toán

Quyền tối thiểu chỉ tồn tại bền vững khi có quy trình vận hành:

1. **Cấp quyền:** chủ sở hữu quyền định nghĩa nhu cầu, phạm vi, người phê duyệt và thời hạn; không cấp role rộng chỉ vì tiện.
2. **Sử dụng:** PEP kiểm tra policy ở server; các thao tác nhạy cảm có thể yêu cầu step-up hoặc hai người phê duyệt.
3. **Giám sát:** audit ai đã thực hiện action gì, tại tenant/resource nào, theo policy version và vì sao `Permit`/`Deny`.
4. **Rà soát định kỳ:** tìm tài khoản không hoạt động, quyền quản trị không dùng đến, nhóm có quyền chồng chéo và service token quá rộng.
5. **Thu hồi:** khi đổi nhiệm vụ, rời tổ chức, hết thời hạn hoặc xảy ra sự cố, thu hồi role, phiên/credential liên quan và làm mất hiệu lực quyết định đã cache.

Bản ghi kiểm toán nên bao gồm `actorId`, `subjectId` (nếu ủy quyền), `action`, `resourceId`, `tenantId`, role trước/sau, kết quả quyết định, dấu thời gian và policy version khi có ích. Không ghi nguyên access token, secret hay dữ liệu nhạy cảm không phục vụ mục tiêu kiểm toán.

Để ngăn việc thay policy trở thành đường leo thang quyền, **PAP** cần có quyền sửa chính sách riêng, phê duyệt thay đổi và khả năng truy vết. Người có quyền cấp role thông thường không nên mặc định được phép sửa toàn bộ permission matrix.

## 12. Ma trận kiểm thử vertical least privilege

Kiểm thử phải thử **cố tình vượt quyền**, không chỉ xác nhận role cao được thao tác:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Chưa xác thực gọi API quản trị | Không dựng principal hợp lệ; trả `401` hoặc tương đương |
| `viewer` truy cập `document:read` hợp lệ | Có thể `Permit` nếu resource/context phù hợp |
| `viewer` gọi `document:update` | `Deny` |
| `editor` gọi `member:grant-role` | `Deny` |
| `tenant_admin` ở A cấp `editor` cho thành viên A, MFA hợp lệ | `Permit` theo chính sách ví dụ |
| Cùng admin A cấp role cho thành viên B | `Deny` |
| Admin A yêu cầu cấp `tenant_admin` qua API cấp role cơ bản | `Deny`, chuyển quy trình riêng |
| Admin tự sửa role của mình qua API không cho tự thay | `Deny` |
| Admin có MFA hết hạn | `Deny` và thực hiện step-up thông qua cơ chế xác thực |
| Actor hoặc target disabled / tenant suspended | `Deny` |
| Client sửa `isAdmin` hoặc `role` trong payload profile | Không thay được quyền server; không cập nhật field nhạy cảm |
| Bỏ qua UI, gọi trực tiếp URL quản trị | Server vẫn từ chối nếu không đủ quyền |
| Service thay user nhưng thiếu quyền ủy quyền | `Deny`, không dùng quyền service để nâng caller |
| Thu hồi role ngay trước khi ghi | Không ghi dựa trên membership đã lỗi thời |
| Actor có nhiều role tại cùng tenant | Áp dụng quy tắc gộp role rõ ràng, không phụ thuộc thứ tự bản ghi |
| Policy đổi hoặc role bị thu hồi sau khi cache có `Permit` | Cache không tiếp tục cho quyền quá giới hạn thu hồi đã cam kết |
| Endpoint được gọi qua REST, RPC và background job | Các đường gọi đều enforce cùng chính sách hoặc tương đương |

Một kỹ thuật kiểm thử quan trọng: **giữ nguyên request body nhưng thay subject từ tenant_admin thành editor/viewer**, rồi **giữ subject nhưng thay target tenant**. Nếu một biến thể bị cho phép trái chính sách, hệ thống đang thiếu kiểm tra chiều đặc quyền hoặc phạm vi.

### Bài tập tình huống

**Tình huống A.** Minh là `editor` của tenant A, được sửa tài liệu nhưng không có `member:grant-role`. Minh dùng trình duyệt gọi trực tiếp `PUT /tenants/A/members/B/role`. Có thể cấp role không?

**Đáp án:** Không. Quyền sửa tài liệu không tự bao gồm quyền quản lý thành viên; PEP phải kiểm tra action quản trị tại server.

**Tình huống B.** Lan là `tenant_admin` tại tenant A, `viewer` tại B. Lan muốn cấp role editor cho một người ở B qua API quản trị chung. Quyền admin ở A có đủ không?

**Đáp án:** Không. Role có phạm vi; phải có quyền quản trị thích hợp tại **tenant B**, không được dùng role A.

**Tình huống C.** Hệ thống cho phép admin A tự cấp role `platform_admin` vì dùng điều kiện `rank(actor.role) >= rank(requestedRole)` bị viết sai. Đây là lỗi gì?

**Đáp án:** Leo thang đặc quyền dọc do policy không giới hạn role được cấp và phạm vi. Cần kiểm tra tường minh `requestedRole`, hành động quản trị, chính sách phê duyệt và các quyền phân tách.

**Tình huống D.** Một service chạy bằng token `super_admin` để gửi email thông báo và nhận trực tiếp `newRole` từ client. Nếu endpoint không kiểm tra quyền caller, chuyện gì xảy ra?

**Đáp án:** Dịch vụ có thể bị lợi dụng làm *confused deputy* để thay role. Chỉ cấp scope cần thiết cho service và xác thực/ủy quyền caller trên mỗi yêu cầu quản trị.

## 13. Checklist thực hành

- [ ] Có danh sách action nhạy cảm: cấp role, sửa policy, xuất dữ liệu diện rộng, đổi owner, xóa hàng loạt?
- [ ] Mỗi action có permission độc lập và được **enforce ở server**?
- [ ] Role/assignment được gắn scope tenant/project/resource, không suy quyền toàn cục từ tên role?
- [ ] API cấp role có giới hạn **role nào được cấp**, ai có quyền cấp và quy trình nâng admin riêng?
- [ ] Không cho client tự cập nhật field đặc quyền qua mass assignment?
- [ ] Với action nhạy cảm có kiểm soát MFA/step-up, tách nhiệm vụ, thời hạn và audit khi cần?
- [ ] Các quyết định dựa trên membership, owner, resource và context **đủ mới**?
- [ ] Quyền của service, delegation và credential hạ tầng tuân thủ least privilege?
- [ ] Kiểm thử vượt cấp, cross-tenant, đổi đối tượng, cache cũ và race condition?
- [ ] Quyền được rà soát, thu hồi và cập nhật policy theo quy trình có kiểm toán?

## 14. Kết luận

**Vertical least privilege bảo đảm một principal không được thực hiện action có đặc quyền cao hơn mức cần thiết và được phê duyệt.** Giới hạn này áp dụng cho user, role, service account, API và cả thao tác quản lý quyền. Nó không đồng nghĩa với việc tạo một “thang role” tuyến tính rồi cho role cao làm tất cả; cần **quy tắc tường minh theo action, resource, scope và context**.

Để ngăn leo thang đặc quyền dọc, hãy tách quyền thông thường khỏi quyền quản trị, bảo vệ API tại PEP phía server, kiểm tra nguồn dữ liệu quyền đáng tin, giới hạn việc cấp role và ủy quyền, bổ sung kiểm soát cho hành động nhạy cảm, kiểm toán thay đổi đặc quyền và kiểm thử cả trường hợp `Deny`. Khi kết hợp với phân quyền ngang và ranh giới tenant, những nguyên tắc này giúp duy trì **đặc quyền tối thiểu** xuyên suốt hệ thống.
