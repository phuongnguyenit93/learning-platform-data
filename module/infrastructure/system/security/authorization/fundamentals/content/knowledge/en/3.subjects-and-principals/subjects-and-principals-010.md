# Principal attributes — Thuộc tính của principal trong phân quyền

Trong chương **Subject và principal** của học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một câu hỏi thường gặp là: sau khi hệ thống biết *ai đang gọi API*, hệ thống cần biết thêm **điều gì về danh tính đó** để quyết định cấp quyền? Câu trả lời nằm ở **principal attributes** — những thuộc tính mô tả danh tính, trạng thái, quan hệ và điều kiện xác thực của principal.

Thuộc tính principal là đầu vào quan trọng cho RBAC, ABAC, quyền theo từng đối tượng và ranh giới tenant. Tuy nhiên, **có một thuộc tính không đồng nghĩa với có quyền**: server vẫn phải kết hợp thuộc tính của principal với hành động, tài nguyên, ngữ cảnh và chính sách đang có hiệu lực.

## 1. Principal và principal attributes là gì?

**Principal** thường là danh tính hoặc thực thể đã được một cơ chế bảo mật xác nhận, chẳng hạn người dùng đăng nhập, service account được xác thực bằng chứng thư, hoặc workload có danh tính máy. Trong nhiều framework, `principal` là đối tượng cung cấp danh tính và các claim đã xác minh để code phía server sử dụng.

**Principal attributes** là các thuộc tính gắn với principal hoặc được hệ thống bổ sung từ nguồn dữ liệu đáng tin cậy, phục vụ việc nhận diện và đánh giá quyền. Ví dụ:

```json
{
  "principalId": "usr_42",
  "kind": "user",
  "accountStatus": "active",
  "memberships": [
    { "tenantId": "org_a", "role": "invoice_approver", "active": true },
    { "tenantId": "org_b", "role": "viewer", "active": true }
  ],
  "authentication": {
    "method": "oidc",
    "mfaVerifiedAt": "2026-11-28T09:00:00Z"
  }
}
```

Đây là **mô hình minh họa sau khi server dựng principal**, không phải nội dung người gọi được tự gửi hay một cấu trúc JWT tiêu chuẩn. Các trường `accountStatus`, `memberships`, `role` và thông tin MFA phải có nguồn đáng tin; thời điểm MFA chỉ có ý nghĩa khi gắn với bằng chứng xác thực được hệ thống chấp nhận.

### Phân biệt principal, subject và resource

| Thuật ngữ | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Principal** | Hệ thống nhận diện và xác thực thực thể nào? | `usr_42`, service `svc_report` |
| **Principal attribute** | Hệ thống biết gì về thực thể đó, từ nguồn nào và trong phạm vi nào? | Trạng thái hoạt động, role tại tenant A, mức bảo đảm xác thực |
| **Subject** | Ai hoặc thực thể nào đang được xét quyền trong yêu cầu này? | `usr_42` yêu cầu duyệt hóa đơn; có thể khác actor trong luồng ủy quyền |
| **Action** | Muốn thực hiện thao tác gì? | `invoice:approve` |
| **Resource** | Truy cập đối tượng cụ thể nào? | Hóa đơn `inv_17` thuộc tenant `org_a` |
| **Context** | Các điều kiện của yêu cầu là gì? | Thời điểm, IP đã được xác định, loại thiết bị, trạng thái yêu cầu |

Trong hệ thống đơn giản, principal được xác thực và subject được kiểm tra có thể là cùng một thực thể. Khi một dịch vụ hành động thay người dùng, **actor thực hiện**, **danh tính được đại diện** và **subject mà policy đánh giá** có thể khác nhau. Việc ghi nhận riêng chúng tránh nhầm lẫn và giúp truy vết quyết định.

> **Phân biệt xác thực và phân quyền:** Xác thực kiểm tra bằng chứng danh tính rồi tạo principal đáng tin. Phân quyền dùng thông tin principal cùng action, resource và context để ra quyết định **Permit/Deny**. Người đã đăng nhập vẫn có thể bị từ chối trên một tài nguyên cụ thể.

## 2. Các nhóm principal attributes thường gặp

| Nhóm | Thuộc tính ví dụ | Ý nghĩa trong quyết định quyền |
| --- | --- | --- |
| **Định danh** | `id`, `kind`, `issuer`, `externalSubject` | Phân biệt người dùng, service, nhà phát hành và danh tính bên ngoài |
| **Trạng thái tài khoản** | `active`, `disabled`, `suspended` | Từ chối nếu tài khoản bị khóa hoặc không còn hiệu lực |
| **Vai trò và nhóm** | `role`, `groupIds` | Cơ sở cho RBAC, cần xét phạm vi gán và hiệu lực |
| **Quan hệ phạm vi** | `tenantMemberships`, `projectMemberships` | Xác định principal được tham gia tenant/dự án nào |
| **Thuộc tính nghiệp vụ** | `department`, `clearance`, `employmentType` | Đầu vào cho ABAC khi chính sách thực sự cần |
| **Thuộc tính xác thực** | `authMethod`, `authTime`, `mfaVerifiedAt`, `assuranceLevel` | Chứng minh yêu cầu xác thực mạnh hoặc xác thực lại đối với thao tác nhạy cảm |
| **Quyền được giao/ủy quyền** | `scopes`, `delegationId`, `actorId`, `expiresAt` | Giới hạn quyền của ứng dụng, service hoặc phiên hành động thay |
| **Thông tin vận hành** | `policyVersion`, `membershipVersion` (nếu dùng) | Hỗ trợ phát hiện quyền lỗi thời, kiểm toán và quản lý chính sách |

Không phải hệ thống nào cũng cần toàn bộ thuộc tính trên. Thiết kế tốt chỉ thu thập và truyền những dữ liệu **thực sự cần thiết**, đồng thời xác định rõ nguồn, phạm vi, thời gian hiệu lực và cách thu hồi cho mỗi thuộc tính.

### Định danh không phải quyền

`principal.id = "usr_42"` chỉ xác định người gọi, **không nói người đó có thể làm gì**. Tương tự, địa chỉ email thuộc miền công ty không tự chứng minh người dùng đang là nhân viên có quyền quản trị. Quyền phải xuất phát từ chính sách và dữ liệu phân quyền do hệ thống quản lý.

### Role và group không phải luôn là thuộc tính toàn cục

Principal có thể có role `admin` ở một tenant và `viewer` ở tenant khác. Group cũng có thể bị giới hạn theo dự án. Vì vậy, một giá trị đơn giản như `principal.role = "admin"` thường không đủ trong ứng dụng nhiều tenant; cần mô hình quan hệ **ai có vai trò gì, ở đâu, từ bao giờ và còn hiệu lực không**.

### Thuộc tính xác thực không thay thế kiểm tra quyền

MFA có thể là điều kiện cần để phê duyệt khoản thanh toán lớn. Nhưng “đã hoàn thành MFA” không cho phép principal duyệt mọi khoản thanh toán: họ vẫn cần đúng role, tenant, giới hạn phê duyệt và tài nguyên phù hợp. Một số cơ chế xác thực có mức bảo đảm khác nhau; hãy đánh giá tín hiệu thực tế được IdP/ứng dụng hỗ trợ, tránh suy diễn từ tên claim.

## 3. Nguồn gốc và mức độ đáng tin của attributes

Một thuộc tính chỉ hữu ích cho quyết định bảo mật khi hệ thống biết **ai đã khẳng định giá trị đó và đã kiểm chứng thế nào**. Có thể chia dữ liệu thành các nguồn:

| Nguồn | Ví dụ | Cách sử dụng an toàn |
| --- | --- | --- |
| **Bằng chứng xác thực đã kiểm tra** | JWT/OIDC token được xác minh, phiên server, chứng thư mTLS | Dùng danh tính sau khi kiểm tra chữ ký, issuer, audience, thời hạn và ràng buộc áp dụng |
| **Nguồn phân quyền do server quản lý** | Bảng membership, gán role, quan hệ owner, policy store | Lấy thuộc tính hiệu lực theo tenant/resource; xác định quy tắc thu hồi và cập nhật |
| **IdP hoặc hệ thống quản trị được tin cậy** | Nhóm người dùng, phòng ban, trạng thái nhân viên | Ánh xạ claim đúng issuer và ngữ nghĩa; xử lý độ trễ đồng bộ |
| **Ngữ cảnh server xác định** | Thời điểm trên server, trạng thái resource từ DB, thông tin kết nối đã kiểm chứng | Đánh giá trong context; không lẫn với đặc điểm bất biến của principal |
| **Giá trị do client tự khai** | `req.body.userId`, `role`, `isAdmin`, `tenantId` | Chỉ coi là tham số/yêu cầu lựa chọn; **không** tự động coi là quyền hoặc danh tính đã xác minh |

Ví dụ API sau là **không an toàn**:

```ts
// Sai: client có thể tự sửa userId và role trong JSON.
if (req.body.role === "admin") {
  await deleteDocument(req.body.documentId);
}
```

Cách tiếp cận đúng là để middleware xác thực tạo principal phía server, tải quan hệ/role hiệu lực từ nguồn có thẩm quyền rồi đánh giá quyền **trên tài liệu thật sự được truy xuất**. Trường `tenantId` client chọn chỉ là tenant mà người gọi **muốn** thao tác; server cần xác minh principal có quyền trong tenant của resource.

### Claim trong token: đáng tin ở mức nào?

Một JWT ký hợp lệ vẫn có thể không phù hợp cho API hiện tại. Server cần kiểm tra ít nhất các ràng buộc liên quan đến token: thuật toán/chữ ký hợp lệ theo cấu hình được phép, `iss` (bên phát hành), `aud` (đối tượng nhận), `exp` (hết hạn), `nbf` (chưa có hiệu lực) khi có, và loại token/cơ chế cấp phát theo giao thức đang dùng. Không tự cho rằng access token dành cho API khác có quyền tại API này.

- `sub` thường là định danh subject **trong phạm vi issuer**. Với nhiều IdP, khóa ánh xạ phù hợp thường dựa trên `(issuer, sub)`, không dùng `sub` đơn lẻ như ID toàn cầu.
- `email`, `name` hoặc `preferred_username` phục vụ hiển thị/liên hệ; các trường đó có thể đổi và không phải khóa quyền ổn định. `email_verified`, nếu có và phù hợp giao thức, chỉ xác nhận ngữ nghĩa kiểm chứng email mà IdP công bố, không biến email thành vai trò.
- `roles`, `groups`, `permissions` thường là **custom claim** hoặc claim có ngữ nghĩa phụ thuộc nhà cung cấp. Phải biết chúng được ai cấp, cho ứng dụng/tenant nào và độ tươi dữ liệu.
- `auth_time`, `amr`, `acr` có thể giúp xác định thời điểm hoặc phương thức/mức bảo đảm xác thực nếu IdP thực sự cung cấp và mô tả ngữ nghĩa; **không** suy ra “MFA mạnh” chỉ từ một chuỗi bất kỳ.

Trong thiết kế có quyền nhạy cảm hoặc thu hồi tức thời, chỉ dựa vào role nhúng trong access token dài hạn có thể khiến quyền cũ tiếp tục hiệu lực tới khi token hết hạn. Cân nhắc truy vấn membership hiện tại, cache ngắn hạn, phiên ngắn, hoặc cơ chế sự kiện/phiên bản thu hồi tùy yêu cầu bảo mật và quy mô vận hành.

## 4. Mô hình hóa thuộc tính có phạm vi và thời gian hiệu lực

Giả sử nhân viên `usr_42` làm việc trên hai tenant:

```json
{
  "id": "usr_42",
  "memberships": [
    {
      "tenantId": "org_a",
      "role": "invoice_approver",
      "status": "active",
      "approvalLimitMinor": 5000000
    },
    {
      "tenantId": "org_b",
      "role": "viewer",
      "status": "active",
      "approvalLimitMinor": 0
    }
  ]
}
```

`approvalLimitMinor` thể hiện hạn mức dưới dạng **đơn vị tiền tệ nhỏ nhất** (chẳng hạn xu nếu loại tiền hỗ trợ), tránh dùng số thực cho tiền. Giá trị trong ví dụ do **server quản lý**. Phải xác định cùng đơn vị tiền tệ và quy tắc xử lý ngoại tệ trước khi áp dụng hạn mức vào hệ thống thật.

Nhận xét:

1. Principal được phép duyệt hóa đơn ở `org_a` **chỉ khi** các điều kiện khác của policy đều thỏa mãn.
2. Principal không được dùng role `invoice_approver` của `org_a` để duyệt tài nguyên `org_b`.
3. Nếu membership bị vô hiệu hóa, quyền phải được thu hồi theo chính sách hiệu lực và chiến lược cập nhật đã chọn.
4. Một principal có thể có nhiều role trong cùng tenant; lúc đó hệ thống cần quy tắc gộp quyền/deny rõ ràng, không tùy tiện lấy phần tử đầu tiên.

Một hệ thống lớn có thể lưu assignment dưới dạng quan hệ `(principalId, tenantId, roleId, validFrom, validUntil)` thay vì nhúng mảng membership trong principal. **Hình thức lưu trữ không thay đổi yêu cầu bảo mật:** mọi quyết định phải kiểm tra đúng phạm vi và hiệu lực hiện tại.

### Phân biệt thuộc tính bền vững và ngữ cảnh thay đổi

`principal.id` và `principal.kind` thường tương đối ổn định; `role`, `group`, `tenantMembership` có thể thay đổi giữa hai request. Thời điểm hiện tại, IP kết nối và trạng thái hóa đơn lại là **context/resource attributes**. Tách bạch các loại dữ liệu giúp tránh cache quyết định quyền quá lâu hoặc suy diễn rằng principal luôn có đặc điểm của một request cũ.

## 5. Principal attributes trong RBAC, ABAC và quyền theo đối tượng

**RBAC** dùng principal attributes như role và role assignment để chọn quyền. Tuy nhiên phải kiểm tra role **trong phạm vi** được cấp, sau đó đối chiếu với action của request.

**ABAC** dùng nhiều thuộc tính cùng lúc. Ví dụ một chính sách chỉ cho phép đọc báo cáo nếu principal có membership ở tenant của báo cáo, phòng ban của họ khớp phòng ban tài liệu và mức phân loại phù hợp:

```text
allow if
    principal.accountStatus == "active"
    AND principal.membership(resource.tenantId).active
    AND principal.department == resource.department
    AND principal.clearance >= resource.requiredClearance
    AND action == "report:read"
```

Đây là **giả mã chính sách**, không phải cú pháp thực thi của một engine cụ thể. Thuộc tính `department` và `clearance` phải có nguồn cấp đáng tin; nếu thiếu dữ liệu quyết định, cơ chế phải xử lý an toàn thay vì đoán giá trị thuận lợi cho việc cho phép.

**Quyền theo từng đối tượng** còn kiểm tra quan hệ giữa principal và resource, ví dụ `resource.ownerId === principal.id` hoặc quan hệ chia sẻ được lưu ở server. Hai principal có cùng role có thể nhận kết quả khác nhau trên hai tài liệu khác nhau.

```mermaid
flowchart TD
    A[Client gọi API] --> B[Server xác thực token hoặc phiên]
    B -->|Không hợp lệ| U[401: Chưa xác thực hợp lệ]
    B --> C[Principal với identity đã xác minh]
    C --> D[Bổ sung membership, role, trạng thái từ nguồn đáng tin]
    D --> E[Tải resource và thuộc tính thực tế]
    E --> F[PDP đánh giá principal + action + resource + context]
    F -->|Permit| G[PEP cho thực hiện thao tác]
    F -->|Deny / lỗi / không áp dụng| H[PEP từ chối theo chính sách mặc định an toàn]
    G --> I[Kiểm toán quyết định]
    H --> I
```

Sơ đồ nhấn mạnh sự khác biệt giữa **dựng principal sau xác thực** và **đánh giá quyền với tài nguyên tại server**. Ẩn nút trong giao diện không thay thế kiểm tra tại API hoặc service. Khi cần che giấu sự tồn tại của resource, API có thể trả `404` thay vì `403` theo chiến lược nhất quán và được đánh giá trước về khả năng rò rỉ thông tin.

## 6. Ví dụ TypeScript: dùng principal attributes để duyệt hóa đơn

Xét một chức năng `invoice:approve` với chính sách nghiệp vụ minh họa:

- Principal phải là user có tài khoản đang hoạt động và membership hiệu lực tại tenant **của hóa đơn**.
- Vai trò ở tenant đó phải là `invoice_approver`.
- Hóa đơn phải đang ở trạng thái `submitted` và chưa được chính người gửi duyệt (tách nhiệm vụ).
- Số tiền không vượt quá hạn mức duyệt do server quản lý cho membership đó.
- Principal phải có bằng chứng **MFA gần đây** do cơ chế xác thực đáng tin cung cấp, trong vòng 10 phút theo đồng hồ server; quy định này là lựa chọn của ví dụ, không phải chuẩn mặc định cho mọi API.

```ts
type Role = "viewer" | "invoice_approver";

type TenantMembership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimitMinor: number;
};

type UserPrincipal = {
  kind: "user";
  id: string; // định danh nội bộ, đã ánh xạ từ identity được xác thực
  accountStatus: "active" | "disabled";
  memberships: readonly TenantMembership[]; // lấy từ nguồn server quản lý
  authentication: {
    // Chỉ được cấp từ bằng chứng MFA đã xác minh; null nghĩa là chưa đáp ứng.
    mfaVerifiedAtMs: number | null;
  };
};

type Invoice = {
  id: string;
  tenantId: string;
  submittedBy: string;
  state: "submitted" | "approved" | "cancelled";
  amountMinor: number;
};

type Decision =
  | { allow: true; reason: "APPROVER_POLICY" }
  | {
      allow: false;
      reason:
        | "ACCOUNT_DISABLED"
        | "NO_MEMBERSHIP"
        | "WRONG_ROLE"
        | "NOT_SUBMITTED"
        | "SELF_APPROVAL"
        | "LIMIT_EXCEEDED"
        | "STEP_UP_REQUIRED";
    };

const MFA_MAX_AGE_MS = 10 * 60 * 1000;

function canApproveInvoice(
  principal: UserPrincipal,
  invoice: Invoice,
  nowMs: number
): Decision {
  if (principal.accountStatus !== "active") {
    return { allow: false, reason: "ACCOUNT_DISABLED" };
  }

  const membership = principal.memberships.find(
    (m) => m.tenantId === invoice.tenantId && m.active
  );
  if (!membership) return { allow: false, reason: "NO_MEMBERSHIP" };
  if (membership.role !== "invoice_approver") {
    return { allow: false, reason: "WRONG_ROLE" };
  }
  if (invoice.state !== "submitted") {
    return { allow: false, reason: "NOT_SUBMITTED" };
  }
  if (invoice.submittedBy === principal.id) {
    return { allow: false, reason: "SELF_APPROVAL" };
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return { allow: false, reason: "LIMIT_EXCEEDED" };
  }

  const mfaAt = principal.authentication.mfaVerifiedAtMs;
  if (
    mfaAt === null ||
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt > MFA_MAX_AGE_MS
  ) {
    return { allow: false, reason: "STEP_UP_REQUIRED" };
  }

  return { allow: true, reason: "APPROVER_POLICY" };
}
```

**Giả định và giới hạn:** mỗi user có tối đa một membership hiệu lực trên một tenant. Số tiền và hạn mức đã được chuẩn hóa cùng đơn vị tiền tệ, dữ liệu đã được kiểm tra hợp lệ khi nhập/lưu, và thời gian hiện tại do server cung cấp. Code trình bày **hàm policy thuần**; phần xác thực phiên, nạp thuộc tính, kiểm tra tính nhất quán và cập nhật DB thuộc trách nhiệm lớp thực thi.

Ví dụ gọi tại server (giả mã điểm tích hợp):

```ts
const principal = await authenticatedUserPrincipal(request);
if (!principal) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const invoice = await loadInvoiceFromDatabase(request.params.invoiceId);
if (!invoice) return reply.status(404).send({ error: "NOT_FOUND" });

const decision = canApproveInvoice(principal, invoice, Date.now());
if (!decision.allow) {
  await auditAuthorizationDecision(principal.id, invoice.id, decision);
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

// Cần kiểm tra điều kiện và cập nhật nhất quán trong giao dịch/DB để tránh
// trạng thái hóa đơn hoặc membership thay đổi giữa kiểm tra và ghi.
await approveInvoiceWithGuards(invoice.id, principal.id);
```

Các hàm `authenticatedUserPrincipal`, `loadInvoiceFromDatabase`, `auditAuthorizationDecision` và `approveInvoiceWithGuards` là **các điểm tích hợp minh họa**, không phải các hàm sẵn có trong ngôn ngữ. Việc xác thực token và nạp membership phải diễn ra ở phía server, đồng thời kiểm tra thay đổi đồng thời cần được triển khai theo tính nhất quán nghiệp vụ. Audit nên ghi `reason` nội bộ, tránh trả chi tiết nhạy cảm về role hoặc resource cho client.

### Vì sao cùng một principal vẫn có thể bị từ chối?

| Tình huống | Kết quả | Thuộc tính/quy tắc quyết định |
| --- | --- | --- |
| `invoice_approver` tại `org_a`, duyệt hóa đơn `org_a`, MFA còn hiệu lực, trong hạn mức | **Permit** | Role đúng scope và đầy đủ điều kiện |
| Cùng user duyệt hóa đơn `org_b` nơi chỉ là `viewer` | **Deny** | Role được gán theo tenant |
| Admin từ `org_a` thao tác hóa đơn `org_b` khi không có membership tại B | **Deny** | Không được dùng role bên tenant khác |
| User đủ role nhưng duyệt hóa đơn do chính mình gửi | **Deny** | Quy tắc tách nhiệm vụ theo resource |
| User đủ role, MFA hết hạn so với policy | **Deny** | Thuộc tính xác thực/ngữ cảnh không còn đáp ứng |
| User đủ role nhưng membership vừa bị vô hiệu hóa | **Deny** | Quan hệ quyền đã hết hiệu lực |

## 7. Service principal và trường hợp ủy quyền

Không phải principal nào cũng là người dùng có phiên đăng nhập giao diện. Với **service principal/workload identity**, thuộc tính đáng quan tâm có thể gồm:

- Định danh service ổn định, issuer của workload identity hoặc danh tính chứng thư đã xác minh.
- `audience`, quyền/scope được cấp và danh sách tenant/project được phép thao tác.
- Trạng thái khóa, thời hạn chứng thực và cách thu hồi quyền.
- Mục đích chạy tác vụ và các giới hạn vận hành đã xác thực.

Ví dụ một dịch vụ `svc_export` có scope `report:export` ở tenant A không được xuất báo cáo của tenant B; cũng không được tự suy ra quyền xóa báo cáo. Scope cần được hiểu đúng **audience, resource và tenant**; một chuỗi scope do client tự gửi không thể cấp thêm quyền cho workload.

Trong trường hợp **ủy quyền/hành động thay**, cần phân biệt:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `actor` | Dịch vụ `svc_assistant` | Ai thực sự thực thi request |
| `onBehalfOf` hoặc delegated subject | `usr_42` | Dịch vụ đang được phép hành động thay ai |
| `delegationScope` | `document:read` tại `org_a` | Giới hạn các hành động được ủy quyền |
| `delegationExpiresAt` | Thời điểm hiệu lực kết thúc | Chặn sử dụng ủy quyền đã hết hạn |

Khi đánh giá quyền, server cần kiểm tra **cả quyền của actor lẫn tính hợp lệ của ủy quyền**, theo mô hình chính sách cụ thể. Không thay ID của actor bằng ID người dùng rồi bỏ qua nguồn gốc thao tác. Kiểm toán cần có đủ actor, principal/subject liên quan, scope, tenant, action và quyết định, nhưng tránh ghi nguyên token hoặc dữ liệu nhạy cảm không cần thiết.

## 8. Lỗi thiết kế thường gặp và cách phòng tránh

| Lỗi | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Tin `role`, `userId`, `isAdmin` do client gửi | Giả mạo principal, leo thang quyền | Dựng principal từ phiên/token đã xác minh và kho quyền server |
| Xem role là toàn cục | Quyền ở tenant A bị dùng trên tenant B | Mô hình role assignment có scope và kiểm tra tenant của resource |
| Dùng email làm định danh quyền bất biến | Quyền bị gán nhầm khi email thay đổi/tái sử dụng | Dùng ID nội bộ ổn định, ánh xạ theo issuer/subject |
| Đồng nhất mọi JWT có chữ ký hợp lệ với quyền truy cập | Token sai audience hoặc hết hạn vẫn bị dùng | Kiểm tra đầy đủ ràng buộc token và chính sách API |
| Tin role cũ trong token dài hạn | Quyền đã thu hồi nhưng vẫn dùng được | Cơ chế quyền hiệu lực, làm mới phiên hoặc thu hồi phù hợp |
| Chỉ kiểm tra role, bỏ owner/resource/tenant | IDOR/BOLA hoặc sửa tài nguyên người khác | Đánh giá action trên đối tượng cụ thể và context liên quan |
| Tin claim MFA mà không kiểm tra ngữ nghĩa hoặc độ mới | Vượt qua yêu cầu xác thực lại | Dùng tín hiệu đã xác minh, chính sách step-up rõ ràng |
| Cho service kế thừa toàn quyền của người dùng | Service có đặc quyền ngoài mục đích | Quyền tối thiểu, giới hạn scope và đánh giá delegation |
| Ghi tất cả principal attributes vào log | Rò rỉ danh tính, token, dữ liệu cá nhân | Log định danh tối thiểu, mã lý do, phiên bản chính sách nếu cần |

Đối với các chính sách phức tạp, nên tập trung kiểm tra tại **Policy Decision Point (PDP)** hoặc một lớp policy nhất quán và thực thi ở **Policy Enforcement Point (PEP)** tại server. **Policy Administration Point (PAP)** quản lý thay đổi chính sách; **Policy Information Point (PIP)** có thể cung cấp các thuộc tính đáng tin. Cần kiểm soát ai được chỉnh role/policy, có audit cho việc cấp và thu hồi quyền, và không biến thay đổi thuộc tính thành đường vòng để mở rộng đặc quyền.

## 9. Kiểm thử principal attributes trong phân quyền

Kiểm thử phải bao gồm cả trường hợp **được cấp quyền** và nhiều trường hợp **bị từ chối**. Với ví dụ duyệt hóa đơn, bảng kiểm thử tối thiểu là:

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Không có bằng chứng xác thực hợp lệ | `401` hoặc phản hồi chưa xác thực tương đương trước khi kiểm tra policy |
| Token có `aud` sai hoặc hết hạn | Không dựng principal hợp lệ, không cấp quyền |
| Client sửa `userId`, `role`, `tenantId` trong payload | Quyết định không thay đổi theo giá trị giả mạo |
| Principal `disabled` dù token chưa hết hạn | Từ chối theo trạng thái tài khoản hiệu lực |
| Role `invoice_approver` đúng tenant, hóa đơn hợp lệ, MFA mới | Cho phép nếu mọi điều kiện đáp ứng |
| Role giống nhau nhưng khác tenant của hóa đơn | Từ chối, không lộ metadata của tenant khác |
| Membership hết hạn/đã thu hồi | Từ chối theo nguồn quyền hiệu lực |
| User không có role phê duyệt | Từ chối |
| User tự duyệt hóa đơn do mình gửi | Từ chối |
| Số tiền vượt hạn mức hoặc hóa đơn không ở trạng thái `submitted` | Từ chối |
| MFA không có, cũ hoặc thời điểm không hợp lệ | Từ chối và yêu cầu step-up qua cơ chế xác thực an toàn |
| Một user có nhiều role trong một tenant | Áp dụng đúng quy tắc gộp role đã định nghĩa; không phụ thuộc thứ tự phần tử |
| Actor/service tự khai `onBehalfOf` không có ủy quyền | Từ chối, ghi dấu vết cố gắng sử dụng sai delegation |

Thử nghiệm quan trọng để phát hiện **Broken Object Level Authorization (BOLA/IDOR)** là giữ nguyên principal nhưng thay ID tài nguyên sang một đối tượng khác, kể cả từ tenant khác. Nếu API chỉ kiểm tra “đã đăng nhập” hoặc “có role phù hợp ở đâu đó”, kiểm thử này thường phát hiện lỗ hổng.

### Câu hỏi tự đánh giá

**Tình huống 1.** Access token chứa `role: "admin"` do một IdP hợp lệ phát hành, nhưng role này được cấp cho ứng dụng khác. Có được cho phép thao tác quản trị ở API hiện tại không?

**Trả lời:** Không. Phải kiểm tra audience, phạm vi và ngữ nghĩa quyền của API/tenant hiện tại; nhãn role đơn lẻ không đủ.

**Tình huống 2.** `usr_42` có role `editor` trong tenant A. Người này thay `tenantId` trong request thành tenant B và gọi API xóa tài liệu ở B. Việc thay trường có cấp thêm quyền không?

**Trả lời:** Không. `tenantId` từ client chỉ là đầu vào chọn phạm vi; server phải đối chiếu tenant của resource và assignment thực tế.

**Tình huống 3.** Nhân viên vừa bị thu hồi quyền phê duyệt nhưng token chứa role cũ vẫn còn hiệu lực. Phải giải quyết ở đâu?

**Trả lời:** Trong thiết kế nguồn quyền và chiến lược làm mới/thu hồi thuộc tính. Với thao tác nhạy cảm, PDP cần thông tin quyền đủ mới để tránh dùng role đã thu hồi.

## 10. Các nguyên tắc cần nhớ

**Principal attributes mô tả danh tính đã được xác minh và các thuộc tính liên quan, nhưng không phải giấy phép truy cập độc lập.** Một quyết định phân quyền đúng phải kiểm tra nguồn gốc và độ tươi của thuộc tính, scope tenant/dự án, quyền trên từng tài nguyên, hành động cần thực hiện và ngữ cảnh hiện tại.

Hãy dựng principal bằng dữ liệu đáng tin tại server, phân biệt identity với role và membership, quản lý quyền theo phạm vi, kiểm tra tài nguyên thực tế và mặc định từ chối khi thiếu thông tin quyết định. Với service hoặc hành động thay, phải giữ ranh giới actor–subject rõ ràng. Audit và kiểm thử nhiều kịch bản từ chối là phần thiết yếu để phát hiện sai sót về gán quyền, lỗ hổng truy cập chéo tenant và quyền cấp đối tượng.
