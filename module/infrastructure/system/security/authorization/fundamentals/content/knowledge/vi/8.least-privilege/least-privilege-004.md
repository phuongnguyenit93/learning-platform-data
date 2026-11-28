# Least privilege cho user: cấp đúng quyền cần thiết, đúng phạm vi và đúng thời điểm

**Least privilege** (nguyên tắc đặc quyền tối thiểu) đối với người dùng là nguyên tắc mỗi tài khoản chỉ được cấp **những quyền thật sự cần để hoàn thành nhiệm vụ được giao**, trong **phạm vi tài nguyên phù hợp** và **khoảng thời gian cần thiết**. Quyền thừa làm tăng thiệt hại khi tài khoản bị chiếm đoạt, nhân viên thao tác nhầm hoặc một API có lỗ hổng kiểm soát truy cập.

Ví dụ: Lan phụ trách biên tập tài liệu của dự án A tại tenant `T1`. Lan cần đọc và sửa bản nháp thuộc dự án, nhưng không cần đọc hợp đồng riêng tư của bộ phận pháp chế, xuất toàn bộ dữ liệu khách hàng, quản lý thành viên tenant hoặc sửa tài liệu của `T2`. Cấp role `super_admin` cho Lan chỉ vì “cho tiện làm việc” sẽ tạo ra nhiều quyền không cần thiết.

Bài học **Least privilege cho user** nằm trong chương **Least privilege** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta áp dụng mô hình **subject – action – resource – context** để thiết kế RBAC, ABAC, quyền theo đối tượng và tenant; đồng thời thực thi kiểm tra quyền ở server, quản trị thay đổi quyền, ghi audit và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích least privilege ở cấp **người dùng**, phân biệt **xác thực danh tính**, **permission được cấp** và **quyết định authorization**.
2. Xác định quyền tối thiểu theo **hành động, tài nguyên, tenant, thời gian và điều kiện ngữ cảnh**.
3. Thiết kế vai trò RBAC nhỏ, kết hợp ABAC, quyền đối tượng và quyền tạm thời khi cần.
4. Mô tả vòng đời cấp quyền, phê duyệt, rà soát, chuyển vai trò, thu hồi và xử lý trường hợp khẩn cấp.
5. Triển khai và kiểm thử quyết định phân quyền tại server để tránh vượt quyền, IDOR/BOLA và truy cập xuyên tenant.

## 2. Least privilege thực sự giới hạn những gì?

Trong một yêu cầu truy cập, có thể biểu diễn:

```text
authorize(subject, action, resource, context, policy) -> ALLOW | DENY
```

Least privilege tác động đến **cách định nghĩa và cấp quyền** cho chủ thể, cũng như **cách policy giới hạn quyền khi sử dụng**:

| Chiều giới hạn | Câu hỏi thiết kế | Ví dụ cho Lan |
| --- | --- | --- |
| **Subject** | Tài khoản nào cần quyền? Tài khoản còn hoạt động không? | Chỉ tài khoản nhân viên Lan đã được xác thực |
| **Action** | Lan thật sự cần làm thao tác nào? | `document:read`, `document:update`; chưa cần `document:export` |
| **Resource** | Được thao tác với đối tượng nào? | Bản nháp dự án A do Lan phụ trách |
| **Tenant/phạm vi tổ chức** | Quyền có hiệu lực ở đâu? | Tenant `T1`, không áp dụng sang `T2` |
| **Thời gian** | Khi nào quyền bắt đầu và kết thúc? | Quyền xuất dữ liệu bổ sung chỉ hiệu lực trong một ca làm việc đã được duyệt |
| **Context/environment** | Điều kiện nào phải đúng khi sử dụng? | Tài khoản hoạt động, tài liệu chưa khóa, MFA mới được xác nhận cho thao tác nhạy cảm |

Vì vậy, **“ít quyền” không đơn giản là có ít role**. Một role duy nhất như `employee` nhưng cho đọc tất cả khách hàng là quá rộng. Một hệ thống có nhiều role nhưng kiểm soát đúng hành động và tài nguyên có thể an toàn hơn một role quản trị bao trùm.

### 2.1. Xác thực không đồng nghĩa với được cấp quyền

Authentication chứng minh danh tính người dùng; permission biểu diễn những khả năng đã cấp; authorization đánh giá **yêu cầu hiện tại**. Lan có phiên đăng nhập hợp lệ và permission `document:update` vẫn có thể bị từ chối khi sửa tài liệu của người khác hoặc tài liệu thuộc tenant khác.

```text
Lan đăng nhập thành công    → Authentication: PASS
Lan có document:update T1  → Permission theo role: CÓ
Lan sửa DOC-42 của Bình     → Authorization: DENY (không thuộc phạm vi)
```

**Nguyên tắc deny by default:** nếu người dùng chưa được cấp một quyền cụ thể, quyền hết hiệu lực, thiếu dữ liệu bắt buộc hoặc không có chính sách cho phép hợp lệ, server không thực hiện hành động được bảo vệ.

### 2.2. Least privilege và nhu cầu công việc

Điểm khởi đầu là **công việc cần hoàn thành**, không phải danh sách tất cả thao tác hệ thống hỗ trợ. Với một nhiệm vụ “biên tập bản nháp”, hãy tách: cần đọc gì, cần sửa gì, có cần chia sẻ công khai/xóa vĩnh viễn/xuất dữ liệu không, kết quả tác động tới người hoặc tenant nào, và cần quyền bao lâu. Một quyền chỉ được bổ sung khi có nhu cầu và chủ thể được phép thực hiện nhiệm vụ đó.

## 3. Ví dụ: xây dựng quyền tối thiểu cho user trong ứng dụng tài liệu

Giả sử ứng dụng lưu tài liệu của nhiều tenant, mỗi tài liệu có `tenantId`, `ownerId`, `visibility`, `status` và `classification`. Ta chọn những role **theo tenant**, có quyền nền nhỏ:

| Role trong tenant | Permission nền | Quyền không mặc nhiên có |
| --- | --- | --- |
| `viewer` | `document:read` | Sửa, xuất, chia sẻ, quản lý thành viên |
| `contributor` | `document:read`, `document:update` | Xuất dữ liệu hàng loạt, xóa vĩnh viễn, cấp role cho người khác |
| `tenant_admin` | `member:manage` theo tenant | Đọc mọi tài liệu riêng tư, xuất dữ liệu của khách hàng |

Ở ví dụ này, `tenant_admin` quản lý thành viên nhưng **không tự động được đọc nội dung dữ liệu**. Đây là lựa chọn chính sách minh họa: ứng dụng khác có thể cần một số khả năng hỗ trợ riêng cho admin, nhưng phải cấp chúng rõ ràng và có kiểm soát.

### 3.1. Phân quyền theo từng đối tượng

Role chỉ xác định **loại hành động có thể cân nhắc**. Quy tắc đối tượng tiếp tục giới hạn:

- Người có `document:read` chỉ đọc tài liệu được chia sẻ trong tenant hoặc tài liệu họ có quyền riêng.
- Người có `document:update` chỉ sửa **bản nháp mà họ là chủ sở hữu**, chưa bị khóa.
- `document:export` là quyền nhạy cảm riêng, không tự đi theo `document:read` hoặc `document:update`.
- User không được tự đặt `ownerId` hay `tenantId` trong request rồi lấy đó làm căn cứ cho phép.

| Yêu cầu | Quyền nền | Điều kiện đối tượng/tenant | Kết quả |
| --- | --- | --- | --- |
| Lan là contributor `T1`, sửa bản nháp của mình trong `T1` | Có `document:update` | Đạt | **ALLOW** |
| Lan sửa bản nháp riêng tư của Bình trong `T1` | Có `document:update` | Không phải chủ sở hữu | **DENY** |
| Lan sửa bản nháp của mình trong `T2`, nơi Lan chỉ là viewer | Không có quyền sửa `T2` | Sai phạm vi cấp quyền | **DENY** |
| Lan xuất tập tài liệu của `T1` để gửi bên ngoài | Không có `document:export` | Không cần xét tiếp các điều kiện nhạy cảm | **DENY** |
| Bình là tenant admin của `T1`, đọc hợp đồng private của Lan | Không có quyền đọc dữ liệu theo role ví dụ | Admin không có quyền nội dung mặc định | **DENY** |

Không nên suy diễn rằng “nếu là owner thì được làm mọi thứ”. Chủ sở hữu vẫn có thể thiếu permission `export`, `share`, `delete` hoặc không đáp ứng điều kiện nghiệp vụ.

### 3.2. RBAC và ABAC bổ sung cho nhau

**RBAC** thuận tiện để cấp quyền theo chức năng; **ABAC** giúp giới hạn theo tài nguyên và ngữ cảnh:

```text
ALLOW document:update WHEN
    subject.authenticated = true
    AND subject.active = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.hasPermission(document:update, resource.tenantId)
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false

OTHERWISE DENY
```

Trong policy này, permission `document:update` là điều kiện cần nhưng **không đủ**. Việc owner, tenant và trạng thái đều phải đúng làm cho quyền được sử dụng **đúng phạm vi nhiệm vụ**.

## 4. Quyền tạm thời: chỉ cấp khi cần và tự hết hạn

Một số tác vụ hiếm khi xảy ra, như xuất báo cáo chứa thông tin nhạy cảm, không nên yêu cầu user giữ quyền thường trực quanh năm. Có thể dùng **quyền tạm thời có giới hạn** (*time-bound grant*, thường là một hình thức just-in-time access):

1. User gửi yêu cầu nêu **mục đích**, tài nguyên và khoảng thời gian cần quyền.
2. Người có thẩm quyền phê duyệt theo chính sách, có thể yêu cầu MFA hoặc xác thực lại.
3. Hệ thống tạo grant cho **một action hoặc tập tài nguyên cụ thể**, gắn tenant và thời điểm hết hạn.
4. Server vẫn kiểm tra membership, quyền đối tượng và điều kiện ngữ cảnh cho **từng lần sử dụng**.
5. Khi hết hạn hoặc bị thu hồi, grant không còn hiệu lực và hệ thống ghi lại việc sử dụng phù hợp.

Ví dụ grant minh họa:

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "notBefore": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-28T03:30:00Z",
  "approvedBy": "usr_manager",
  "ticketId": "REQ-1702"
}
```

Đây là **bản ghi từ hệ thống cấp quyền đáng tin cậy**, không phải JSON do client tự gửi để tự cấp quyền. Đã có grant `document:export` cũng không cho phép xuất tài liệu `restricted` nếu policy bảo vệ dữ liệu đang cấm, và không được dùng grant của tenant `T1` với tài liệu `T2`.

**Khác biệt quan trọng:** MFA mới chỉ tăng độ tin cậy rằng đúng người đang thao tác; MFA **không tự tạo ra quyền** `document:export`. Grant và điều kiện MFA phải được đánh giá riêng.

### 4.1. Quyền khẩn cấp (*break-glass*)

Trong một số sự cố sản xuất có thể cần quyền khẩn cấp ngoài role thông thường. Nếu nghiệp vụ có yêu cầu, cần cơ chế **riêng**: xác thực mạnh, lý do/số phiếu, phạm vi nhỏ nhất có thể, thời hạn ngắn, giám sát và hậu kiểm bắt buộc. Không biến tài khoản user hằng ngày thành super admin vĩnh viễn hoặc cho phép bỏ qua chính sách bằng một header như `emergency=true` do client tự khai.

## 5. Vòng đời quản lý quyền người dùng

Least privilege không chỉ là bài toán thiết kế role ban đầu. Người dùng đổi dự án, thăng chức, nghỉ việc hoặc rời tenant; nếu quyền cũ không được thu hồi thì đặc quyền có thể **tích lũy theo thời gian** (*privilege creep*).

| Giai đoạn | Việc cần làm | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Joiner** – gia nhập | Tạo tài khoản; cấp bộ quyền cơ bản theo chức năng và tenant đã xác minh | Vừa vào đã có quyền rộng không cần thiết |
| **Access request** – yêu cầu thêm | Ghi rõ action, scope, lý do, thời hạn; người có thẩm quyền duyệt | Cấp quyền theo thói quen hoặc không có chủ sở hữu |
| **Mover** – chuyển công việc | Cấp quyền cho nhiệm vụ mới, **thu hồi quyền của nhiệm vụ cũ** | Quyền cũ tồn tại sau khi đổi bộ phận |
| **Periodic review** – rà soát | Owner nghiệp vụ xác nhận danh sách người, quyền, tenant và tài nguyên | Không ai phát hiện role/quyền đã dư thừa |
| **Leaver** – rời tổ chức/tenant | Vô hiệu hóa tài khoản, membership, phiên và quyền tạm theo chính sách | Người đã rời vẫn truy cập được dữ liệu |

Ví dụ: Hôm qua Lan phụ trách dự án A; hôm nay chuyển sang dự án B. Nếu chỉ **thêm** quyền cho B mà không thu hồi quyền A, sau vài lần chuyển dự án Lan có thể giữ quyền truy cập rất rộng. Thiết kế tốt coi **thu hồi** là một phần bắt buộc của thay đổi công việc.

### 5.1. Tách người đề nghị, người duyệt và người thực thi

Với quyền nhạy cảm, nên áp dụng **separation of duties (SoD)**: user không được tự phê duyệt việc cấp quyền đặc biệt cho chính mình. Người được quản lý thành viên không nhất thiết được tự cấp `tenant_admin` hoặc `billing:approve` cho chính mình; thay đổi quyền cần dựa trên quy tắc ủy quyền và phê duyệt đáng tin cậy.

Ví dụ trong hệ thống tài chính, người tạo hóa đơn có thể không được là người duyệt chính hóa đơn đó, dù họ có role `approver` trên tenant. SoD là **quy tắc ở cấp hành động và quan hệ đối tượng**, bổ sung cho việc cấp bộ permission tối thiểu.

### 5.2. Thu hồi quyền phải có hiệu lực với phiên đang tồn tại

Một người dùng có thể có **token hợp lệ** nhưng role hoặc membership đã bị thu hồi. Vì thế, không nên coi mọi claim quyền trong token sống lâu là nguồn sự thật vĩnh viễn. Tùy kiến trúc, hệ thống cần kết hợp:

- Kiểm tra membership/grant hiện hành tại server, có TTL/cache và khả năng invalidation rõ ràng.
- Access token thời hạn phù hợp; cơ chế vô hiệu hóa phiên hoặc thu hồi token khi cần.
- Tái đánh giá quyền với thao tác nhạy cảm và khi tải lại tài nguyên dẫn xuất đã tạo trước đó.
- Kiểm soát sự kiện đồng thời: quyền bị thu hồi hoặc đối tượng đổi trạng thái giữa bước kiểm tra và cập nhật.

Không có một TTL chung phù hợp cho mọi hệ thống; độ trễ thu hồi chấp nhận được phải được xác định theo mức nhạy cảm của dữ liệu và thao tác.

## 6. Kiến trúc thực thi ở server

Quyền hiển thị trên giao diện có thể giúp trải nghiệm người dùng, nhưng **UI ẩn nút không phải kiểm soát bảo mật**. Mọi API đọc, sửa, export, chia sẻ và thao tác hàng loạt đều phải có điểm kiểm tra quyền ở server.

```mermaid
flowchart TD
    A[User gửi request] --> B[Authentication middleware]
    B --> C{Principal hợp lệ?}
    C -->|Không| D[401 / từ chối]
    C -->|Có| E[PEP: xác định action và tenant yêu cầu]
    E --> F[PIP: lấy membership, grant và resource tin cậy]
    F --> G[PDP: đánh giá policy ít quyền nhất]
    G --> H{ALLOW?}
    H -->|Không / lỗi| I[Không thực thi và ghi audit]
    H -->|Có| J[Server thực thi với phạm vi đã cho phép]
    J --> K[Audit / kiểm soát thay đổi đồng thời]
```

**PEP** (Policy Enforcement Point) chặn và thực thi quyết định. **PDP** (Policy Decision Point) đánh giá policy. **PIP** (Policy Information Point) cung cấp thuộc tính tin cậy; **PAP** (Policy Administration Point) quản lý và phát hành policy. Những thành phần này có thể nằm trong cùng API hoặc tách thành dịch vụ, nhưng trách nhiệm phải rõ ràng.

Với ứng dụng đa tenant, chỉ truy vấn theo `documentId` rồi kiểm tra `role=editor` là không đủ. Nên giới hạn dữ liệu theo tenant từ membership đáng tin cậy và vẫn đánh giá object-level authorization trước khi trả nội dung. `tenantId` trong URL chỉ cho biết **tenant người dùng muốn truy cập**, không chứng minh user thuộc tenant đó.

## 7. Ví dụ TypeScript: quyết định quyền tối thiểu cho user

Ví dụ dưới đây xây dựng policy cho tài liệu, cho thấy một role nền nhỏ có thể kết hợp với grant xuất dữ liệu **đúng tài liệu, đúng tenant và chưa hết hạn**. Các dữ liệu `subject`, membership, grant và `resource` được giả định đã lấy từ nguồn server tin cậy. Mã tập trung vào **logic quyết định**, không triển khai bước xác minh token hoặc lưu trữ quyền.

```ts
type Role = "viewer" | "contributor" | "tenant_admin";
type Action = "document:read" | "document:update" | "document:export";

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type TemporaryGrant = Readonly<{
  action: "document:export";
  tenantId: string;
  resourceId: string;
  notBeforeMs: number;
  expiresAtMs: number;
  approvedBy: string;
}>;

type User = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[];
  temporaryGrants: readonly TemporaryGrant[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Context = Readonly<{
  nowMs: number; // Từ đồng hồ server
  lastMfaAtMs: number | null; // Từ phiên/IdP đã xác minh
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const roleActions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  contributor: ["document:read", "document:update"],
  tenant_admin: [], // Quản trị membership dùng policy riêng.
};

function authorizeDocumentForUser(
  subject: User | null,
  action: Action,
  resource: Document,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_USER");

  const membership = subject.memberships.find(
    m => m.active && m.tenantId === resource.tenantId,
  );
  if (!membership) return deny("NO_TENANT_MEMBERSHIP");
  if (resource.status === "archived") return deny("ARCHIVED_RESOURCE");

  const canReadByRole = roleActions[membership.role]?.includes("document:read") ?? false;
  const readableObject = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canReadByRole || !readableObject) return deny("NO_OBJECT_READ_ACCESS");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (!roleActions[membership.role]?.includes("document:update")) {
      return deny("UPDATE_NOT_GRANTED");
    }
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft" || resource.locked) {
      return deny("NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    // Export không thuộc quyền nền của viewer/contributor.
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_EXPORT");
    }

    const now = context.nowMs;
    if (!Number.isFinite(now)) return deny("INVALID_CLOCK");

    const hasScopedGrant = subject.temporaryGrants.some(grant =>
      grant.action === "document:export" &&
      grant.tenantId === resource.tenantId &&
      grant.resourceId === resource.id &&
      grant.approvedBy.length > 0 &&
      Number.isFinite(grant.notBeforeMs) &&
      Number.isFinite(grant.expiresAtMs) &&
      now >= grant.notBeforeMs && now < grant.expiresAtMs
    );
    if (!hasScopedGrant) return deny("NO_ACTIVE_EXPORT_GRANT");

    // Ví dụ yêu cầu MFA hoàn tất trong 10 phút gần nhất.
    const mfaAge = context.lastMfaAtMs === null
      ? NaN
      : now - context.lastMfaAtMs;
    if (!Number.isFinite(mfaAge) || mfaAge < 0 || mfaAge > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION"); // Kiểm tra cả tại ranh giới runtime.
}
```

Ở đây, `tenant_admin` có thể quản lý membership qua một **policy riêng** nhưng không có quyền đọc/export tài liệu từ bảng role này. Người dùng có grant export tạm thời vẫn phải có **quyền đọc tài liệu hiện hành**, đúng tenant, tài liệu không restricted và MFA còn mới. Đây là cách kết hợp quyền nền tối thiểu với quyền nâng cao có thời hạn.

Ví dụ:

```ts
const now = Date.parse("2026-11-28T03:15:00Z");
const lan: User = {
  id: "lan",
  active: true,
  memberships: [{ tenantId: "T1", role: "contributor", active: true }],
  temporaryGrants: [{
    action: "document:export",
    tenantId: "T1", resourceId: "DOC-42",
    notBeforeMs: Date.parse("2026-11-28T03:00:00Z"),
    expiresAtMs: Date.parse("2026-11-28T03:30:00Z"),
    approvedBy: "manager_1",
  }],
};

const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

authorizeDocumentForUser(lan, "document:update", doc, {
  nowMs: now, lastMfaAtMs: null,
});
// ALLOW: quyền sửa nền, owner, đúng tenant, bản nháp chưa khóa.

authorizeDocumentForUser(lan, "document:export", doc, {
  nowMs: now, lastMfaAtMs: now - 3 * 60_000,
});
// ALLOW: có grant chính xác, chưa hết hạn và MFA cách 3 phút.

authorizeDocumentForUser(lan, "document:export", { ...doc, id: "DOC-99" }, {
  nowMs: now, lastMfaAtMs: now - 3 * 60_000,
});
// DENY: grant chỉ dành cho DOC-42.
```

**Giới hạn của ví dụ:** Việc có `approvedBy` không tự chứng minh người duyệt hợp lệ; phần cấp grant phải xác minh người duyệt, chống tự duyệt và ghi sự kiện. Server phải validate dữ liệu runtime vì TypeScript type không kiểm chứng JSON từ DB, cache hoặc mạng. Đồng thời, ở hệ thống cho một user nhiều membership trong một tenant, chính sách phải định nghĩa rõ cách kết hợp role; không tùy tiện lấy role đầu tiên rồi suy diễn quyền.

### 7.1. Gắn quyết định vào endpoint

Một endpoint đọc tài liệu có thể vận hành theo cách sau (mã giả dùng giao diện repository/middleware của ứng dụng):

```ts
app.get("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const subject = await membershipService.loadVerifiedUser(req.auth.userId);
    const tenantId = req.params.tenantId; // Đích yêu cầu, chưa phải bằng chứng quyền.
    const resource = await documents.findWithinTenant(tenantId, req.params.id);
    if (!resource) return res.sendStatus(404);

    const decision = authorizeDocumentForUser(
      subject,
      "document:read", // Action được endpoint xác định, không từ body.
      resource,
      { nowMs: Date.now(), lastMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    await auditDecision(req.auth.userId, resource.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    return res.json(toAuthorizedDocumentView(resource));
  });
```

Trong production, truy vấn nên được giới hạn sau khi kiểm tra membership hợp lệ của tenant, nếu phù hợp kiến trúc; với tài nguyên nhạy cảm, API cũng có thể trả `404` khi không được phép để giảm lộ sự tồn tại của tài liệu. `toAuthorizedDocumentView` chỉ trả các trường mà người dùng được phép xem. Không chỉ kiểm tra ở endpoint đơn lẻ: danh sách, tìm kiếm, export, URL tải xuống và background job cũng phải giữ đúng phạm vi.

Khi cập nhật dữ liệu, việc kiểm tra quyền và ghi DB cần xử lý **time-of-check to time-of-use (TOCTOU)**: nếu tài liệu bị khóa hoặc quyền bị thu hồi giữa hai bước, phải có transaction, cập nhật có điều kiện hoặc kiểm soát phiên bản thích hợp.

## 8. Những lỗi khiến user có nhiều quyền hơn cần thiết

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Mặc định mọi người là `admin` để dễ hỗ trợ | Quyền rộng từ ngày đầu | Role cơ bản ít quyền; phê duyệt từng quyền nâng cao |
| Dùng `*:*` hoặc wildcard mở rộng theo mọi action mới | Action mới vô tình được cấp | Allowlist action tường minh, review khi thêm tính năng |
| Role không gắn tenant | User của `T1` truy cập `T2` | Membership và grant bắt buộc có phạm vi tenant |
| Có permission `read` là xem được mọi ID | IDOR/BOLA | Kiểm tra owner, quan hệ chia sẻ và object-level authorization |
| Gộp `view`, `export`, `share`, `delete` thành một nhóm | Người chỉ cần xem có thể phát tán/xóa dữ liệu | Tách action theo nhiệm vụ và mức độ rủi ro |
| Giữ quyền sau khi chuyển nhóm công việc | Privilege creep | Revoke quyền cũ khi thay đổi nhiệm vụ, rà soát định kỳ |
| Tin role trong JWT đến hết hạn dài dù đã bị thu hồi | Quyền cũ tiếp tục hoạt động | Token/session lifecycle, lookup hiện hành, cache invalidation |
| Cho user tự duyệt/cấp quyền nhạy cảm | Tự nâng đặc quyền | SoD, phê duyệt độc lập và kiểm tra actor của thao tác grant |
| Ẩn nút trên UI rồi không kiểm tra API | Gọi trực tiếp vẫn sửa được | Authorization tại PEP server cho mọi đường nhạy cảm |
| Khẩn cấp thì bỏ qua policy hoàn toàn | Không kiểm soát, khó truy vết | Break-glass có giới hạn, thời hạn và audit |

Một chính sách cấp quyền tốt cần xét cả **quyền đã cấp ở thời điểm tạo tài khoản** và **đường có thể tích lũy hoặc tự nâng quyền sau đó**. Ví dụ user có `member:manage` không được phép sửa `role=tenant_admin` của chính mình nếu chính sách không cho phép.

## 9. Audit, rà soát và đo hiệu quả least privilege

Để vận hành least privilege, nhóm quản trị cần biết **ai có quyền gì, ở đâu, do ai phê duyệt và còn cần thiết hay không**. Một event audit về quyết định truy cập có thể chứa:

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:export",
  "resourceId": "DOC-42",
  "decision": "DENY",
  "reason": "NO_ACTIVE_EXPORT_GRANT",
  "policyVersion": "documents-least-privilege-v2",
  "requestId": "req_721"
}
```

Ngoài audit truy cập, việc **cấp, sửa, gia hạn, phê duyệt và thu hồi** quyền cũng cần dấu vết: ai yêu cầu, ai phê duyệt, mục đích, đối tượng/tenant, hiệu lực và thời điểm. Không ghi token, mật khẩu, cookie phiên, nội dung bí mật hoặc dữ liệu cá nhân không cần thiết vào log.

Chỉ số vận hành có thể theo dõi gồm:

- Số lượng tài khoản có role đặc quyền cao và tỷ lệ có lý do nghiệp vụ rõ ràng.
- Số grant tạm thời đã hết hạn nhưng còn được hệ thống chấp nhận (mục tiêu là **0**).
- Thời gian từ lúc rời tenant hoặc chuyển vai trò đến khi quyền cũ không còn hiệu lực.
- Tỷ lệ quyền lâu không sử dụng được rà soát và thu hồi **sau khi xác minh không còn cần thiết**.
- Số lần policy từ chối truy cập chéo tenant, đọc/sửa đối tượng trái quyền, hoặc yêu cầu tự nâng cấp quyền.

Chỉ số là tín hiệu để kiểm tra và cải tiến, **không chứng minh tuyệt đối** rằng mọi quyền đều đúng. Một permission ít được dùng có thể vẫn cần thiết cho nhiệm vụ khẩn cấp; quyết định thu hồi phải có chủ sở hữu nghiệp vụ và phương án cấp lại phù hợp.

## 10. Kiểm thử least privilege cho user

Kiểm thử cả hàm policy lẫn endpoint thật. Cố định user và tài nguyên rồi thay đổi từng yếu tố **action, resource, tenant, thời gian, session và grant**:

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Quyền tối thiểu đúng | Contributor sửa bản nháp do mình sở hữu trong tenant hiện hành | **ALLOW** |
| Viewer cố sửa | Viewer sửa bản nháp của mình | **DENY** |
| Sửa tài liệu người khác | Contributor có `update` nhưng owner khác | **DENY** |
| Tài liệu đã khóa/xuất bản | Contributor là owner nhưng không còn bản nháp có thể sửa | **DENY** |
| Chuyển tenant | Contributor ở `T1`, viewer ở `T2`, muốn sửa tài liệu `T2` | **DENY** |
| Không thuộc tenant | User truy cập bản ghi của `T3` | **DENY**, không lộ dữ liệu |
| Xuất khi thiếu grant | Có quyền đọc nhưng không có grant export | **DENY** |
| Grant đúng tài nguyên | Có grant export hợp lệ cho `DOC-42` và MFA mới | **ALLOW** nếu các điều kiện nguồn đạt |
| Grant sai tài nguyên | Dùng grant `DOC-42` để xuất `DOC-99` | **DENY** |
| Grant sai tenant | Dùng grant của `T1` cho tài nguyên `T2` | **DENY** |
| Grant chưa bắt đầu | Thời điểm trước `notBefore` | **DENY** |
| Grant đúng lúc hết hạn | `nowMs === expiresAtMs` | **DENY** |
| MFA không đủ mới | Grant đúng nhưng MFA quá 10 phút hoặc thiếu bằng chứng | **DENY** |
| Tài liệu restricted | Grant đúng nhưng classification `restricted` | **DENY** |
| Thu hồi membership | Session còn hợp lệ nhưng membership bị vô hiệu | **DENY** |
| Tự cấp quyền | User gửi yêu cầu nâng role hoặc phê duyệt grant của mình trái policy | **DENY** |
| Giả mạo dữ liệu client | Body chứa `role=tenant_admin`, `ownerId=lan`, `mfaFresh=true` | Không thay đổi dữ liệu quyền được xác minh |
| API list và bulk | Một danh sách chứa tài nguyên ngoài quyền | Không trả dữ liệu trái phép; không sửa bản ghi bị cấm |
| Token/quyền cache cũ | Quyền đã thu hồi nhưng request còn token cũ | Quyền cũ không vượt thời hạn thu hồi đã cam kết |

**Unit test** kiểm tra logic của hàm authorization với các dữ liệu đầu vào cố định. **Integration test** phải chạy qua authentication middleware, nguồn membership, repository, API, export và cache, vì một hàm policy đúng vẫn có thể bị bỏ qua ở endpoint khác. Khi thêm action, role hoặc resource mới, cần kiểm tra rằng **không có quyền mặc định ngoài dự kiến**.

### Bài tập tình huống

Lan làm tại tenant `T1`, role `contributor`. Lúc 10:00 Lan có quyền sửa bản nháp `A` do mình sở hữu. Lúc 10:10 Lan được duyệt grant `document:export` cho `A` có hiệu lực đến 10:30, với điều kiện MFA mới và tài liệu không restricted. Lúc 10:20, Lan thử dùng grant đó xuất tài liệu `B` của đồng nghiệp. Lúc 10:31, Lan thử xuất lại `A` dù vừa thực hiện MFA. Đến ngày hôm sau, Lan rời dự án và membership `T1` bị thu hồi.

**Câu hỏi:** Điều gì được phép, điều gì phải từ chối?

**Đáp án:** Sửa `A` lúc 10:00 được phép nếu bản nháp chưa khóa và các điều kiện khác đạt. Xuất `A` trong 10:10–trước 10:30 được phép **chỉ khi** có quyền đọc nguồn, grant đúng phạm vi và MFA hợp lệ. Xuất `B` lúc 10:20 bị từ chối vì grant chỉ dành cho `A`, đồng thời có thể thiếu quyền đọc đối tượng. Xuất `A` lúc 10:31 bị từ chối vì grant hết hạn, dù MFA còn mới. Sau khi membership `T1` bị thu hồi, các yêu cầu cần quyền trong tenant này phải bị từ chối dù phiên đăng nhập chưa hết hạn.

## 11. Ghi nhớ

- **Least privilege cho user** là cấp quyền tối thiểu **theo nhiệm vụ, action, resource, tenant và thời hạn**, đồng thời kiểm tra điều kiện ngữ cảnh tại lúc sử dụng.
- **Đăng nhập thành công không đồng nghĩa được phép**: quyền nền từ RBAC phải được giới hạn bằng ABAC, quyền đối tượng và tenant.
- **Tách thao tác nhạy cảm** như export, share, delete, quản trị quyền khỏi quyền đọc/sửa thông thường; quyền đặc biệt nên có phạm vi nhỏ, phê duyệt và thời hạn phù hợp.
- **Quản lý vòng đời quyền** gồm cấp mới, phê duyệt, chuyển vai trò, rà soát, thu hồi và xử lý khẩn cấp; tránh quyền tích lũy sau khi đổi công việc.
- **Server phải thực thi authorization ở mọi đường truy cập** theo deny by default; không tin role, owner, tenant, grant hoặc trạng thái MFA do client tự khai.
- **Kiểm thử các ca bị từ chối** cũng quan trọng như ca được phép: sai ID, sai tenant, grant hết hạn, quyền bị thu hồi, thao tác hàng loạt và tự nâng quyền.
