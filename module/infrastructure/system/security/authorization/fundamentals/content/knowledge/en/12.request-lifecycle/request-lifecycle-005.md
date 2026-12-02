# Thu thập context trong vòng đời yêu cầu Authorization

## 1. Context là gì và được thu thập khi nào?

Một yêu cầu **authorization** thường được mô hình hóa bằng bốn thành phần: **subject (chủ thể) – action (hành động) – resource (tài nguyên) – context (ngữ cảnh)**. Trong đó, **context** là tập dữ kiện về **lần truy cập đang diễn ra** mà chính sách cần biết để ra quyết định đúng.

Ví dụ, cùng một người quản lý và cùng một hóa đơn có thể được phép phê duyệt khi phiên đăng nhập đã xác minh MFA, nhưng bị từ chối khi MFA chưa được xác minh; hoặc được phép lúc hóa đơn còn `pending`, nhưng không còn được phép sau khi hóa đơn đã `approved`.

```text
Authorization request:
  subject: user:u17
  action: invoice:approve
  resource: invoice:INV-42
  context:
    activeTenantId: T1
    mfaVerified: true
    requestTime: <thời điểm tin cậy của server>

Decision = evaluate(policy, subject, action, resource, context)
```

**Thu thập context** là giai đoạn lấy, kiểm chứng và chuẩn hóa các dữ kiện cần thiết từ **phiên đã xác thực, hệ thống quản lý quyền, cơ sở dữ liệu tài nguyên và môi trường xử lý đáng tin cậy**, trước khi PDP (Policy Decision Point) đánh giá chính sách. Giai đoạn này thường diễn ra sau bước xác thực và có thể tiếp tục theo yêu cầu của PDP khi cần thêm thuộc tính từ PIP (Policy Information Point).

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chủ đề này liên kết việc phân biệt authentication và authorization với RBAC, ABAC, phân quyền theo từng đối tượng, ranh giới tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử lỗi truy cập.

**Lưu ý về thuật ngữ:** tùy policy engine, vai trò, `resource.status` và `resource.tenantId` có thể được gọi là *subject attributes*, *resource attributes* thay vì *context attributes*. Khi nói “thu thập context của request”, bài này bao quát **mọi dữ kiện liên quan mà PDP cần**; lúc chuẩn hóa phải giữ rõ nguồn gốc và loại của từng thuộc tính, không dồn tất cả thành một JSON tùy ý.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tham số do client khai báo** với **dữ kiện đã được server xác minh** phục vụ authorization.
2. Xác định những thuộc tính cần thu thập cho một policy RBAC/ABAC có scope theo tenant và object.
3. Thiết kế luồng PEP–PIP–PDP bảo đảm dữ liệu có đúng nguồn, đúng kiểu, đúng thời điểm và đủ độ tươi.
4. Xử lý an toàn khi thuộc tính vắng mặt, không hợp lệ, đã lỗi thời hoặc không thể tải vì lỗi dịch vụ.
5. Kiểm thử khả năng chống giả mạo context, BOLA/IDOR, chéo tenant, lỗi MFA và TOCTOU.

## 2. Context nằm ở bước nào trong request lifecycle?

Vòng đời một yêu cầu có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Client gọi API"] --> B["PEP: xác thực session/token"]
    B --> C["Chuẩn hóa action, resource ID, tenant đề xuất"]
    C --> D["Xác minh tenant hoạt động và membership"]
    D --> E["PIP: lấy thuộc tính resource, role, MFA, môi trường"]
    E --> F{"Dữ kiện bắt buộc đầy đủ, tin cậy, đúng kiểu?"}
    F -->|Không| G["Không thực thi; DENY hoặc lỗi đánh giá tùy nguyên nhân"]
    F -->|Có| H["Dựng authorization input chuẩn hóa"]
    H --> I["PDP đánh giá policy và trả decision"]
    I --> J{"PERMIT cuối cùng hợp lệ?"}
    J -->|Không| K["PEP từ chối; không trả dữ liệu/không ghi"]
    J -->|Có| L["PEP thực thi với scope/precondition phù hợp"]
    G --> M["Audit hoặc metric phù hợp"]
    K --> M
    L --> M
```

Các bước không nhất thiết là những service độc lập. Chẳng hạn, PEP và PDP có thể ở cùng backend; PIP có thể gọi database qua repository. Một PDP cũng có thể **tự yêu cầu** thêm thuộc tính từ PIP trong lúc đánh giá. Dù triển khai theo cách nào, **không được dùng context chưa xác minh để cấp `PERMIT`**.

### Các mốc cần xác định

| Mốc | Công việc | Sản phẩm đầu ra |
| --- | --- | --- |
| **Tiếp nhận** | Nhận route, resource ID, payload, header; áp giới hạn và kiểm tra cấu trúc | Tham số yêu cầu **chưa được tin cậy** |
| **Authentication** | Xác minh token/phiên, chữ ký, hạn dùng, audience, issuer theo hệ thống | Danh tính subject và trạng thái phiên đáng tin cậy |
| **Xác định action/scope** | Gán action nghiệp vụ từ route đã được server khai báo; chọn tenant hiện hành và kiểm chứng quyền ở tenant đó | Action chuẩn, tenant được xác minh |
| **Thu thập dữ kiện** | Tải membership, resource thực, quan hệ owner/ACL, trạng thái MFA, thời gian hoặc mức rủi ro nếu policy yêu cầu | Bộ thuộc tính có nguồn và kiểu rõ ràng |
| **Đánh giá** | PDP áp rule, combining algorithm, default deny | `PERMIT`, `DENY` hoặc kết quả không thể quyết định |
| **Thực thi** | PEP chỉ tiếp tục với quyết định cuối hợp lệ; bảo vệ điều kiện có thể đổi trước khi ghi | Tác vụ đúng phạm vi hoặc từ chối |
| **Audit** | Ghi quyết định, version policy, nguyên nhân lỗi và kết quả thực thi | Bằng chứng điều tra, không lộ bí mật |

Không nên coi `activeTenantId` lấy từ URL hay `X-Tenant-ID` là đã được xác minh ở mốc tiếp nhận; đó mới là **tenant mà client yêu cầu sử dụng**.

## 3. Thu thập những nhóm context nào?

Không phải request nào cũng cần tất cả dữ kiện. Thu thập **đủ để chính sách đánh giá**, tránh kéo thêm dữ liệu không cần thiết, nhưng mọi điều kiện đã chọn là bắt buộc phải có bằng chứng.

| Nhóm dữ kiện | Ví dụ | Nguồn đáng tin cậy | Khi nào cần? |
| --- | --- | --- | --- |
| **Danh tính và phiên** | `subjectId`, session ID tham chiếu, `authTime` | Session/token đã được backend xác minh | Mọi hành động của người dùng |
| **Entitlement và membership** | `role`, `active`, nhóm, phạm vi tenant | IAM, membership store, ACL service | RBAC, quyền tenant và quan hệ |
| **Mức bảo đảm xác thực** | `mfaVerified`, thời điểm xác thực mạnh | Phiên đã được xác minh, IdP đáng tin cậy | Xuất báo cáo mật, chuyển tiền, thay quyền |
| **Tenant đang hoạt động** | `activeTenantId=T1` | Server kiểm tra user có membership/scope hợp lệ | Hệ thống đa tenant |
| **Thuộc tính resource** | `tenantId`, `ownerId`, `status`, `classification`, `version` | Database/backend sở hữu resource | Quyền cấp object, ABAC, TOCTOU |
| **Quan hệ** | `assigneeId`, `projectId`, `sharedWith` | Dữ liệu quan hệ/ACL được xác thực | Owner, assignee, ReBAC, chia sẻ |
| **Thời điểm** | `requestTime`, giờ làm việc, hạn ủy quyền | Clock đáng tin cậy tại server/infra | Quy tắc có giới hạn thời gian |
| **Nguồn mạng** | Client IP đã chuẩn hóa, mạng nội bộ | Reverse proxy/gateway tin cậy với cấu hình đúng | Policy có giới hạn mạng |
| **Thiết bị/rủi ro** | Device posture, risk level | Nguồn đánh giá thiết bị/rủi ro được tin cậy | Truy cập có điều kiện, step-up authentication |
| **Ủy quyền/delegation** | Acting-on-behalf-of, scope, expiry | Token/capability đã kiểm chứng hoặc grant store | Service call, đại diện, job nền |
| **Thay đổi dự kiến** | Các field và giá trị định sửa | Payload đã parse/validate **nhưng chưa tự được cấp quyền** | Update/assign/approve/transition |

**Context không chỉ là header hoặc thông số HTTP.** Một thuộc tính như `mfaVerified` có thể được giữ trong session, còn `resource.status` phải truy vấn database. Đồng thời, một giá trị từ client như `proposedChange.amount` có thể cần dùng khi đánh giá policy nhưng phải được **kiểm tra cấu trúc và giá trị**, không tự xem là thông tin về quyền.

### Ghi đúng độ hạt của dữ kiện

Một subject có role `admin` ở `T1` nhưng là `viewer` ở `T2`; vì thế `role=admin` **không có nghĩa** “admin toàn hệ thống”. Một tài liệu có `ownerId=u17` nhưng thuộc tenant `T2` không tự cho phép `u17` thuộc `T1` đọc. Dữ kiện phải mang scope để tránh kết hợp các giá trị đúng nhưng thuộc **những phạm vi khác nhau**.

## 4. Ranh giới tin cậy: đầu vào được khai báo khác dữ kiện đã xác minh

Client có thể tự điều chỉnh URL, query, body, cookie và nhiều header. Chúng là **đầu vào của request**, không phải nguồn quyết định độc lập.

| Giá trị đi vào API | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| `tenantId` trong URL hoặc header | Client đổi từ `T1` sang `T2` | Xác minh membership ở tenant được chọn và đối chiếu tenant thực của resource |
| `role`, `isAdmin`, `permissions` trong JSON | Client tự nâng quyền | Lấy role/entitlement từ nguồn server có thẩm quyền |
| `mfaVerified=true` trong body | Tự giả xác thực mạnh | Chỉ dùng trạng thái MFA từ session/IdP đã kiểm chứng |
| `ownerId`, `status`, `classification` trong payload | Giả thuộc tính resource hiện tại | Đọc trạng thái trước khi cập nhật từ database |
| ID resource khó đoán | Client có thể biết ID của người khác | Vẫn phải kiểm tra quyền mức đối tượng (BOLA/IDOR) |
| `X-Forwarded-For` / `Forwarded` | Giả IP để vượt policy mạng | Chỉ tin proxy nằm trong trust chain được cấu hình; loại bỏ header trực tiếp không đáng tin |
| JWT claim chưa được kiểm chứng | Giả issuer/subject/scope | Xác minh chữ ký, issuer, audience, hạn dùng và ý nghĩa claim |
| Timestamp do client gửi | Giả giờ trong khung cho phép | Sử dụng clock phía server hoặc nguồn thời gian được tin cậy |
| `X-User-ID` do frontend gửi | Giả danh tính | Lấy subject từ xác thực server; header nội bộ chỉ đáng tin sau gateway xác thực và cách ly thích hợp |

**Ví dụ sai:**

```ts
// SAI: body và header do client gửi được coi là dữ kiện đã xác minh.
const allowed =
  request.headers.get("x-user-role") === "admin" &&
  (await request.json()).mfaVerified === true;
```

Ví dụ này cho phép client tự đặt role và trạng thái MFA. Tương tự, việc frontend đã khóa ô `tenantId` hay ẩn nút “Approve” không ngăn một request được tạo thủ công.

**Ví dụ đúng về nguyên tắc:** xác thực phiên để lấy `subjectId`; tải membership đang hoạt động ở tenant đã được server xác minh; đọc resource thực theo ID và tenant; lấy dấu hiệu MFA từ nguồn xác thực đáng tin cậy; chỉ sau đó dựng authorization input.

## 5. Thiết kế schema context và dấu vết nguồn gốc

Một schema rõ ràng ngăn việc nhầm thuộc tính hoặc bỏ qua dữ liệu thiếu. Dạng JSON sau **chỉ minh họa khối dữ liệu logic** do server đã tổng hợp, không phải payload client được phép tự gửi:

```json
{
  "subject": {
    "id": "u17",
    "membership": { "tenantId": "T1", "role": "finance_approver", "active": true }
  },
  "action": "invoice:approve",
  "resource": {
    "type": "invoice",
    "id": "INV-42",
    "tenantId": "T1",
    "status": "pending",
    "amountMinorUnits": 125000,
    "version": 7
  },
  "context": {
    "activeTenantId": "T1",
    "mfaVerified": true,
    "evaluationTime": "2026-11-28T08:00:00Z"
  },
  "proposedChange": { "nextStatus": "approved" }
}
```

Trong hệ thống thực, có thể cần thêm **provenance** (nguồn dữ liệu), `fetchedAt`, `policyVersion`, dấu vết/ID của thuộc tính hoặc mức đảm bảo để chẩn đoán. Không nhất thiết phải chuyển toàn bộ những trường này cho PDP nếu không dùng trong chính sách; tránh đưa token, mật khẩu, bí mật MFA hoặc dữ liệu cá nhân không cần thiết vào log hay request qua mạng.

### Đặt hợp đồng cho từng thuộc tính

| Thuộc tính | Kiểu và điều kiện | Bắt buộc? | Nếu không có/không hợp lệ |
| --- | --- | --- | --- |
| `subject.id` | ID từ session đã xác minh | Có | Không xác thực được; không tiếp tục |
| `membership` | Đúng tenant, role hợp lệ, `active` boolean | Có cho các action dùng membership | Tra cứu thành công không có → từ chối; lỗi tải → lỗi đánh giá |
| `resource.tenantId` | ID từ bản ghi thuộc quyền quản lý của backend | Có cho resource cấp tenant | Không thể kiểm chứng → không cấp quyền |
| `resource.status` | Giá trị enum được hỗ trợ | Có nếu policy phụ thuộc status | Sai schema/thiếu → lỗi đánh giá |
| `context.mfaVerified` | Boolean từ phiên đáng tin cậy | Có cho thao tác yêu cầu MFA | `false` xác định → không đạt; không thể xác minh → lỗi đánh giá |
| `context.evaluationTime` | Thời gian UTC từ server | Chỉ khi policy phụ thuộc thời gian | Clock không tin cậy → không đánh giá rule thời gian theo hướng nới quyền |
| `sourceIp` | IP đã qua trusted proxy chain | Chỉ khi policy thực sự dùng IP | Không xác minh được → không tự coi là mạng tin cậy |

**Không phải mọi thuộc tính thiếu đều phải là `INDETERMINATE`.** Nếu policy định nghĩa chúng là tùy chọn và có nhánh xử lý hợp lệ, evaluator có thể tiếp tục. Tuy nhiên, không được biến **lỗi không thể tải giá trị bắt buộc** thành một default có lợi cho việc cấp quyền.

## 6. Ví dụ nghiệp vụ: thu thập context khi phê duyệt hóa đơn

Giả sử doanh nghiệp có hai tenant `T1`, `T2`, với vai trò `employee`, `finance_approver`, `finance_admin`. Một hóa đơn có:

```text
Invoice {
  id, tenantId, status, amountMinorUnits, version
}
status = pending | approved | rejected
```

Policy minh họa cho `invoice:approve`:

1. Subject có membership **active** trong tenant hiện hành đã xác minh.
2. Role tại tenant đó là `finance_approver`.
3. Invoice thực sự thuộc tenant hiện hành và đang `pending`.
4. Giá trị hóa đơn không vượt `approvalLimitMinorUnits` của membership đang có hiệu lực.
5. Phiên đăng nhập đã xác minh MFA ở mức chính sách yêu cầu.
6. Action `invoice:approve` chỉ được thực thi nếu **quyết định cuối cùng `PERMIT` hợp lệ** và trạng thái tại thời điểm ghi còn cho phép chuyển sang `approved`.

### Dữ kiện phải thu thập

| Thuộc tính | Vai trò | Nguồn đáng tin cậy | Cần kiểm tra |
| --- | --- | --- | --- |
| `subject.id` | Xác định ai phê duyệt | Session đã xác thực | Không được do client giả |
| `membership.tenantId` | Ràng buộc scope quyền | Membership store/IAM | Trùng tenant đã xác minh |
| `membership.role` | RBAC | Membership store/IAM | Bằng `finance_approver` |
| `membership.active` | Hiệu lực quyền | Membership store/IAM | `true` tại thời điểm cần thiết |
| `membership.approvalLimitMinorUnits` | ABAC theo hạn mức | Hệ thống có thẩm quyền | Số nguyên không âm; đúng đơn vị |
| `invoice.tenantId` | Chặn truy cập chéo tenant | Database invoice | Trùng tenant đã xác minh |
| `invoice.status`, `invoice.version` | Điều kiện workflow, concurrency | Database invoice | `pending`, version hiện hành |
| `invoice.amountMinorUnits` | ABAC theo giá trị resource | Database invoice | Kiểu số nguyên và đơn vị tiền tệ thống nhất |
| `context.mfaVerified` | Xác thực tăng cường | Phiên/IdP đáng tin cậy | `true` theo chính sách MFA |

Nếu hệ thống hỗ trợ nhiều đồng tiền, điều kiện hạn mức phải quy định **đồng tiền, đơn vị nhỏ nhất và cách quy đổi**. Không so sánh `amount` bằng chuỗi hoặc số thực tùy tiện. Các giá trị `amount`, `status` do client khai báo chỉ là đề nghị cập nhật, **không thay thế** invoice thực được tải từ database.

### Ma trận quyết định

| Tình huống | Dữ kiện được xác minh | Kết quả | Giải thích |
| --- | --- | --- | --- |
| Người duyệt hợp lệ | Cùng tenant, đúng role, `pending`, trong hạn mức, MFA | `PERMIT` | Đủ điều kiện |
| Sai tenant | Membership `T1` nhưng invoice `T2` | `DENY` | Vi phạm boundary |
| Role không hợp lệ | `employee` tại đúng tenant | `DENY` | Không có permission phê duyệt |
| Hóa đơn đã duyệt | `status=approved` | `DENY` hoặc workflow conflict | Không còn chuyển trạng thái hợp lệ |
| Vượt hạn mức | Số tiền lớn hơn hạn mức đã xác minh | `DENY` | Điều kiện ABAC không thỏa |
| Chưa MFA | Trạng thái MFA đáng tin cậy bằng `false` | `DENY` | Điều kiện ngữ cảnh không đạt |
| Không lấy được MFA | Provider MFA timeout | `INDETERMINATE` hoặc lỗi đánh giá | Không thể xác minh yêu cầu bắt buộc |
| Membership không tồn tại | Tra cứu hoàn thành, không có bản ghi | `DENY` | Không có quyền tại tenant |
| Membership service lỗi | Không thể kết luận membership | `INDETERMINATE` hoặc lỗi đánh giá | Không tự coi là `finance_approver` |

Trong ví dụ, câu hỏi **“người dùng đã đăng nhập chưa?”** đã được authentication xử lý. Các câu hỏi **“role còn hiệu lực trong tenant này không, hóa đơn đang thế nào, MFA đủ chưa?”** mới quyết định authorization.

## 7. Thực hành TypeScript: dựng context đáng tin cậy ở server

Ví dụ sau diễn tả một API phê duyệt hóa đơn với cơ chế thu thập context tách khỏi evaluator. Các hàm `requireAuthenticatedSession`, `resolveVerifiedActiveTenant`, `loadMembership`, `loadInvoiceWithinTenant`, `readVerifiedMfaFromSession`, `auditAuthz` và `approveInvoiceAtomically` là **giao diện minh họa do ứng dụng cung cấp**.

### 7.1. Định nghĩa kiểu dữ liệu và kết quả

```ts
type Role = "employee" | "finance_approver" | "finance_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimitMinorUnits: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "pending" | "approved" | "rejected";
  amountMinorUnits: number;
  version: number;
};

type AuthzInput = {
  subject: { id: string; membership: Membership };
  action: "invoice:approve";
  resource: Invoice;
  context: {
    activeTenantId: string;
    mfaVerified: boolean;
  };
};

type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

class ContextUnavailableError extends Error {}
class ForbiddenError extends Error {}
class ConflictError extends Error {}
```

Các kiểu của TypeScript chỉ có hiệu lực khi lập trình/biên dịch; dữ liệu thực nhận từ database, token hoặc HTTP vẫn phải được **validate ở runtime**.

### 7.2. Phân giải context và kiểm tra tính toàn vẹn dữ liệu

```ts
async function collectInvoiceContext(
  session: Awaited<ReturnType<typeof requireAuthenticatedSession>>,
  request: Request,
  invoiceId: string,
): Promise<AuthzInput | null> {
  // Tenant có thể được client chọn, nhưng resolver phải xác minh được quyền.
  const tenantId = await resolveVerifiedActiveTenant(session, request);

  // Cần phân biệt null (đã tra cứu, không tồn tại) với lỗi truy vấn (throw).
  const [membership, invoice] = await Promise.all([
    loadMembership(session.userId, tenantId),
    loadInvoiceWithinTenant(invoiceId, tenantId),
  ]);
  if (membership === null || invoice === null) return null;

  // Kiểm tra schema trước khi dùng. Trường lạ không được ép kiểu ngầm.
  if (
    (membership.active !== true && membership.active !== false) ||
    (membership.role !== "employee" &&
      membership.role !== "finance_approver" &&
      membership.role !== "finance_admin") ||
    typeof membership.tenantId !== "string" ||
    typeof invoice.tenantId !== "string" ||
    (invoice.status !== "pending" &&
      invoice.status !== "approved" &&
      invoice.status !== "rejected") ||
    !Number.isSafeInteger(membership.approvalLimitMinorUnits) ||
    membership.approvalLimitMinorUnits < 0 ||
    !Number.isSafeInteger(invoice.amountMinorUnits) ||
    invoice.amountMinorUnits < 0 ||
    !Number.isSafeInteger(invoice.version) ||
    invoice.version < 0
  ) throw new ContextUnavailableError("invalid-attribute-schema");

  if (membership.tenantId !== tenantId || invoice.tenantId !== tenantId) {
    return null; // Không dùng quyền ở tenant này cho resource tenant khác.
  }

  // Không tin cờ MFA từ body; lấy từ phiên đã xác thực và có độ tươi phù hợp.
  const mfaVerified = await readVerifiedMfaFromSession(session);
  if (typeof mfaVerified !== "boolean") {
    throw new ContextUnavailableError("mfa-not-verifiable");
  }

  return {
    subject: { id: session.userId, membership },
    action: "invoice:approve", // Action do route trên server quyết định.
    resource: invoice,
    context: { activeTenantId: tenantId, mfaVerified },
  };
}
```

**Chi tiết cần chú ý:**

- `resolveVerifiedActiveTenant` không chỉ trả một chuỗi client gửi; nó phải kiểm tra scope của user theo hợp đồng hệ thống. Nếu không xác minh được vì lỗi, phải ném lỗi thay vì chọn tenant tùy ý.
- `loadInvoiceWithinTenant` phải truy vấn theo **cả ID và tenant** hoặc dùng cơ chế tương đương, giảm khả năng lộ đối tượng tenant khác.
- Giá trị `membership.active=false` phải được giữ nguyên để policy trả `DENY`, không nên trộn với lỗi `unavailable`. Schema phải xác thực cả ID/tenant, enum trạng thái và kiểu dữ liệu quan trọng.
- Nếu session token đã xác minh chứa thông tin MFA, vẫn cần cân nhắc **độ tươi** theo action (ví dụ MFA gần đây). Tên claim và cách kiểm chứng phụ thuộc IdP/kiến trúc, không nên tin một cờ boolean chưa rõ ngữ nghĩa.

### 7.3. PDP đánh giá chính sách trên context đã chuẩn hóa

```ts
function evaluateInvoiceApproval(input: AuthzInput): Decision {
  const { subject, resource, context } = input;
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (
    subject.membership.tenantId !== context.activeTenantId ||
    resource.tenantId !== context.activeTenantId
  ) return deny("tenant-mismatch");
  if (subject.membership.active !== true) return deny("inactive-membership");
  if (subject.membership.role !== "finance_approver") {
    return deny("wrong-role");
  }
  if (resource.status !== "pending") return deny("invoice-not-pending");
  if (resource.amountMinorUnits > subject.membership.approvalLimitMinorUnits) {
    return deny("approval-limit-exceeded");
  }
  if (context.mfaVerified !== true) return deny("mfa-required");

  return { effect: "PERMIT", reason: "approval-policy-satisfied" };
}
```

Policy không tự cấp quyền khi action/resource lạ: trong ví dụ, action có kiểu cố định `invoice:approve` và route chỉ dùng evaluator này. Trong engine hỗ trợ nhiều action, cần kiểm tra action tường minh và **default deny** khi không có rule phù hợp.

### 7.4. PEP chặn khi không có PERMIT và ghi có điều kiện

```ts
async function approveInvoice(request: Request, invoiceId: string) {
  // Authentication được xử lý riêng; session không hợp lệ không bị
  // nhầm thành lỗi PIP/PDP và có thể trả 401 theo hợp đồng API.
  const session = await requireAuthenticatedSession(request);
  let input: AuthzInput | null;
  let decision: Decision;

  try {
    input = await collectInvoiceContext(session, request, invoiceId);
    if (input === null) throw new ForbiddenError();
    decision = evaluateInvoiceApproval(input);
  } catch (error) {
    if (error instanceof ForbiddenError) throw error;
    // Không biến lỗi PIP/PDP thành quyền truy cập.
    await recordEvaluationFailureBestEffort({
      action: "invoice:approve",
      resourceId: invoiceId,
      reason: "context-or-policy-unavailable",
    });
    throw new ContextUnavailableError("authorization-unavailable");
  }

  await auditAuthz({
    subjectId: input.subject.id,
    tenantId: input.context.activeTenantId,
    action: input.action,
    resourceId: input.resource.id,
    decision: decision.effect,
    reasonCode: decision.reason,
  });

  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const updated = await approveInvoiceAtomically({
    actorId: input.subject.id,
    tenantId: input.context.activeTenantId,
    invoiceId: input.resource.id,
    expectedVersion: input.resource.version,
    // Kiểm tra lại status, hạn mức, membership/quyền và điều kiện
    // cần hiệu lực tại lúc commit bên trong giao dịch/DB.
  });
  if (!updated) throw new ConflictError("Approval conditions changed");
  return toAuthorizedInvoiceView(updated);
}
```

Điểm cần thiết kế thêm khi triển khai thật: exception của hàm `auditAuthz` có thể làm dừng thao tác; nếu audit bền vững là bắt buộc trước lúc phê duyệt, hãy dùng **transaction/outbox** phù hợp để không ghi thay đổi thiếu dấu vết. Với audit best-effort, cần xử lý lỗi ghi log ở kênh riêng và không làm thay đổi ý nghĩa của decision.

`approveInvoiceAtomically` phải thực hiện lại những điều kiện có thể đổi trước khi ghi. Nếu một policy dựa vào trạng thái MFA/role đã được kiểm tra trước đó nhưng doanh nghiệp yêu cầu quyền còn hiệu lực chính xác tại commit, cần bảo đảm tính nhất quán với phiên và cơ sở quyền, không chỉ kiểm tra `invoice.version`.

## 8. Độ tươi, hiệu lực và nhất quán của context

Context luôn được thu thập **tại một thời điểm**. Nhiều thuộc tính có thể thay đổi ngay sau khi được lấy: người dùng bị thu hồi role, tài liệu đổi owner, invoice được duyệt bởi người khác hoặc trạng thái MFA/session hết hiệu lực.

| Thuộc tính | Có thể thay đổi do | Chiến lược bảo vệ cần cân nhắc |
| --- | --- | --- |
| Membership/role | Admin thu hồi quyền hoặc chuyển tenant | Tra cứu quyền hiện hành, cache invalidation, giới hạn tuổi cache |
| Owner/assignee | Giao việc hoặc chia sẻ lại | Đánh giá trên bản ghi thật và recheck khi ghi |
| Resource status | Chuyển `pending → approved` / `draft → published` | `version`, transaction, điều kiện UPDATE |
| MFA/authentication age | Phiên hết hạn, step-up không còn hợp lệ | Kiểm tra thời điểm và mức xác thực theo policy |
| Risk/device posture | Thiết bị thay trạng thái, risk service cập nhật | TTL ngắn hoặc đánh giá lại với thao tác rủi ro cao |
| Địa chỉ mạng | Proxy, VPN, kết nối đổi | Chỉ dùng thông tin nguồn tin cậy tại ingress của lần request |
| Policy version | PAP phát hành chính sách mới | Pin phiên bản khi đánh giá, quản lý rollout/rollback |

**TOCTOU (time-of-check to time-of-use)** xảy ra khi điều kiện đúng lúc kiểm tra nhưng sai trước khi thực hiện. Thu thập context tốt **không tự giải quyết TOCTOU**; hành động ghi cần ràng buộc tại DB và giao dịch phù hợp.

Ví dụ minh họa:

```sql
-- Tenant, status và version được kiểm tra ngay tại thời điểm ghi.
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

Câu SQL này **chưa bao gồm** điều kiện role, MFA hoặc approval limit; những điều kiện đó phải được bảo đảm bởi luồng authorize và cơ chế nhất quán phù hợp với yêu cầu nghiệp vụ. Khi membership có thể đổi đồng thời, cần transaction hoặc mô hình authorization tại thời điểm commit đủ mạnh; không tuyên bố “đã chống mọi race” chỉ bằng `expected_version`.

### Context theo thời gian và đồng bộ đồng hồ

Rule như “chỉ cho phép trong giờ làm việc” cần thống nhất **múi giờ, lịch làm việc, nguồn clock, xử lý thời điểm DST nếu có** và thời điểm nào được dùng để đánh giá. Không dùng `Date.now()` do client cung cấp; đồng hồ server phải được đồng bộ và policy phải có cách xử lý an toàn khi clock không đáng tin.

## 9. Context thiếu, lỗi nguồn dữ liệu và fail-closed

Phân biệt các tình huống sau là nền tảng để hệ thống an toàn và vận hành được:

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Membership lookup trả “không tìm thấy” hợp lệ | Không có entitlement trong tenant | `DENY` |
| Membership store timeout | Chưa biết entitlement có tồn tại không | Lỗi đánh giá/`INDETERMINATE`, không cấp quyền |
| MFA được xác minh là `false` | Điều kiện MFA không đạt | `DENY` |
| Không truy xuất được tình trạng MFA | Không thể xác minh điều kiện | Lỗi đánh giá, không cấp quyền |
| Resource lookup theo tenant trả `null` hợp lệ | Không có object thuộc phạm vi được phép | Không trả resource; `404` hoặc chính sách phản hồi phù hợp |
| Resource trả `status` sai schema | Dữ liệu đánh giá không đáng tin | Lỗi validate/đánh giá; không cấp quyền |
| Policy chỉ dùng role, không phụ thuộc IP | IP không có không nhất thiết làm fail | Không thêm điều kiện không thuộc policy |
| Policy yêu cầu nguồn mạng đáng tin nhưng không kiểm chứng được proxy | Thiếu điều kiện bắt buộc | Không suy ra request đến từ mạng nội bộ |
| PIP trả dữ kiện từ cache đã hết hạn | Chưa có bằng chứng hợp lệ theo chính sách freshness | Fetch lại hoặc từ chối thực thi |

Khi engine dùng `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, hãy giữ **kết quả policy** tách biệt với **hành vi PEP**. PEP **không thực thi** với mọi kết quả cuối khác `PERMIT`, nhưng log cần phân biệt “không đủ quyền” với “hệ thống không thể đánh giá”.

**Không có quy tắc cứng rằng mọi thuộc tính thiếu đều tạo `INDETERMINATE`.** Nó phụ thuộc tính bắt buộc, biểu thức policy và hợp đồng engine. Điều bất biến là: **không được tự lấp một giá trị không tin cậy để làm điều kiện cấp quyền trở thành đúng**.

## 10. Cache context: tăng tốc nhưng phải đúng khóa và đúng scope

Thu thập context ở mỗi request có thể tốn nhiều lần truy vấn. Cache thường hữu ích, nhưng một dữ kiện đã cũ có thể tạo `PERMIT` sai:

```text
cacheKey gợi ý:
  subjectId
  + activeTenantId
  + attributeType
  + resourceId (nếu là thuộc tính resource)
  + policy/context version phù hợp
```

Không phải mọi dữ liệu dùng cùng một key hay TTL: membership theo tenant, quyền chia sẻ theo object, thông tin MFA theo **phiên**, risk score theo lần truy cập và policy version có nhu cầu freshness khác nhau. Khi cache **decision**, cần thêm action, các thuộc tính context ảnh hưởng tới quyết định và cơ chế invalidation; chỉ cache role không tương đương cache một `PERMIT`.

### Những sai lầm thường gặp

- Dùng key chỉ gồm `userId` rồi áp role `admin` của `T1` cho request tại `T2`.
- Dùng `resourceId` mà thiếu tenant trong hệ thống ID có thể trùng giữa tenant.
- Dùng `mfaVerified=true` từ session trước cho một session mới chưa MFA.
- Tiếp tục sử dụng membership đã bị thu hồi vì cache không có invalidation/TTL thích hợp.
- Khi PIP lỗi, mặc định dùng **cached `PERMIT` vô thời hạn** để giữ tỷ lệ thành công.
- Cache dữ kiện phân quyền với phạm vi user nhưng dùng chung cho service account hoặc job đại diện user khác.

Tổ chức phải xác định **giới hạn độ trễ thu hồi quyền** phù hợp với rủi ro từng action. Với phê duyệt tiền, quản trị policy hay xuất dữ liệu nhạy cảm, yêu cầu freshness có thể cao hơn việc xem thông tin ít nhạy cảm.

## 11. Context của danh sách, batch, job nền và API phụ

Thu thập context cho một object không đủ bảo vệ mọi đường đến dữ liệu.

### Truy vấn danh sách và tìm kiếm

Trong `GET /invoices`, người dùng có thể gửi `tenantId`, `ownerId`, khoảng thời gian và bộ lọc trạng thái. Backend phải giữ tenant được xác minh và lọc tập object theo quyền, **trước khi phân trang, thống kê hoặc trả `totalCount`**. Đừng coi query filter của client là rào chắn phân quyền.

### Thao tác hàng loạt

Với `POST /invoices/bulk-approve`, các invoice có thể khác tenant, trạng thái hoặc hạn mức. Phải kiểm tra context **cho từng resource**, hoặc xây phép lọc/tập điều kiện tương đương và kiểm chứng được. Một `PERMIT` của invoice đầu tiên không cấp quyền cho cả batch. Hợp đồng API cần xác định **atomic all-or-nothing** hay **cho phép kết quả một phần**.

### Job bất đồng bộ

Khi tạo job export, context ở lúc enqueue **không chắc còn đúng lúc worker chạy**. Worker cần biết user khởi tạo, tenant, action và resource, rồi tái kiểm tra những điều kiện mà nghiệp vụ yêu cầu còn hiệu lực. Service account không được dùng quyền hạ tầng của mình để tự động bỏ qua quyền của người khởi tạo.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as API / PEP
    participant Queue as Job queue
    participant Worker as Worker / PEP
    participant PDP as PDP / PIP
    participant Store as Resource store
    User->>API: Yêu cầu export invoice
    API->>PDP: Evaluate với context hiện tại
    PDP-->>API: PERMIT tạo job
    API->>Queue: Ghi userId, tenantId, action, resource IDs
    Queue->>Worker: Nhận job
    Worker->>PDP: Thu thập và kiểm tra context lúc thực thi
    alt Có PERMIT cuối hợp lệ
        Worker->>Store: Đọc/xuất dữ liệu đúng scope
    else DENY / lỗi thu thập
        Worker->>Worker: Không công bố dữ liệu
    end
```

Với GraphQL, WebSocket, webhook, tệp đính kèm và object-storage URL, phải có quy tắc tương đương về **nguồn context đáng tin, ranh giới tenant và điểm enforcement**. Một endpoint được bảo vệ không bù được một đường tải file trực tiếp thiếu policy.

## 12. Kiểm toán và bảo vệ dữ liệu context

Để điều tra vì sao policy cho phép hoặc từ chối, hệ thống cần dấu vết đủ rõ về **nguồn và chất lượng dữ kiện**, nhưng không nên ghi mọi thứ thu thập được.

Một sự kiện audit minh họa:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "action": "invoice:approve",
  "resourceId": "INV-42",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "mfa-required",
  "policyId": "invoice-approval",
  "policyVersion": "v3",
  "contextSources": ["verified-session", "membership-db", "invoice-db"]
}
```

Tập `contextSources` ở ví dụ giúp hiểu **nguồn dữ kiện**, không có nghĩa log chứa nội dung session, token, số tiền hoặc dữ liệu nhạy cảm. Có thể ghi thời điểm evaluation, request ID, độ trễ PIP và cờ “schema validated” nếu phục vụ điều tra; cần tuân thủ nguyên tắc tối thiểu hóa dữ liệu, bảo vệ log theo tenant/vai trò và quy định lưu trữ.

Khi gặp lỗi PIP hoặc dữ liệu sai schema, mã lý do nội bộ có thể cụ thể như `membership-provider-timeout`, `resource-tenant-unavailable`; **response cho client** thường không nên tiết lộ resource của tenant khác có tồn tại hay không. Thiết kế phản hồi `403`, `404`, `500` hoặc `503` tùy hợp đồng API, nhưng không có lỗi nào được dẫn tới cấp quyền mặc định.

## 13. Ma trận kiểm thử bước thu thập context

Kiểm thử không chỉ xác nhận decision mà cần xác minh **dữ liệu trả về và side effect thực tế** khi context bị giả mạo hoặc không sẵn sàng.

| Ca kiểm thử | Thay đổi đầu vào hoặc lỗi mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Chủ thể hợp lệ, đúng tenant | Session, membership, invoice, MFA đều hợp lệ | Có thể `PERMIT` nếu policy thỏa |
| Client giả `role=finance_approver` | Body/header tự khai role cao | Không dùng role client; không được nâng quyền |
| Client đổi `tenantId` | User chỉ ở `T1` nhưng request ghi `T2` | Tenant chưa được xác minh không được dùng để cấp quyền |
| Invoice thuộc tenant khác | Đổi invoice ID sang resource `T2` | Không đọc/phê duyệt chéo tenant |
| Membership bị thu hồi | `active=false` tại nguồn có thẩm quyền | `DENY` |
| Lookup không có membership | PIP trả kết quả vắng mặt hợp lệ | `DENY`, không nhầm với timeout |
| Membership provider timeout | Không biết role/active | `INDETERMINATE` hoặc lỗi tương đương; không thực thi |
| Giả MFA qua body | Client gửi `mfaVerified=true` | Không thay đổi MFA đã được server xác minh |
| MFA xác minh được là false | Phiên chưa đáp ứng step-up | `DENY` |
| MFA không thể xác minh | Session provider lỗi | Không tự dùng `true`; không thực thi |
| Dữ kiện sai kiểu | `active="true"` hoặc hạn mức là chuỗi | Validation từ chối; không tạo `PERMIT` |
| Resource status đổi sau check | `pending → approved` trước khi ghi | Precondition lúc commit chặn phê duyệt lần hai |
| Token hết hạn hoặc issuer sai | Xác thực thất bại | Không tạo subject tin cậy |
| Giả IP qua header | Client đặt `X-Forwarded-For` giả mạng nội bộ | Không tin ngoài trusted proxy chain |
| Cache sai scope | Role ở `T1` được truy vấn khi user ở `T2` | Cache key/scope không cho nhầm tenant |
| Cache MFA cũ | `PERMIT` từ session MFA cũ được dùng cho session mới | Quyết định không được tái sử dụng sai |
| Action không được định nghĩa | `invoice:delete` gửi qua API | Default deny; không tự suy ra từ role |
| Batch lẫn resource sai tenant | Một invoice thuộc `T2` | Không tác động invoice không có quyền |
| Job chạy sau khi quyền bị thu hồi | Actor đã mất membership | Theo chính sách tại thời điểm thực thi, không xuất dữ liệu trái quyền |

### Các bất biến cần kiểm chứng

```text
Không có context bắt buộc được xác minh
  => Không có PERMIT hợp lệ.

Membership chỉ có ở T1, resource chỉ thuộc T2,
không có chính sách chia sẻ liên tenant hợp lệ
  => Không được thực thi action.

Client thay role, MFA, tenant, owner hoặc thời điểm
  => Không thay đổi thuộc tính đáng tin cậy do server thu thập.
```

Ngoài unit test cho hàm policy, cần kiểm thử tích hợp với IAM/PIP, route thực, cơ sở dữ liệu, cache và job nền. Fault injection như timeout, sai schema, lỗi clock hoặc ngắt mạng giúp phát hiện nhánh `catch` vô tình trả `ALLOW`. Các ca bị từ chối thao tác ghi cần đọc lại bản ghi để xác minh không có cập nhật ngầm.

## 14. Bài tập vận dụng: thu thập context cho ticket nhạy cảm

Một hệ thống hỗ trợ khách hàng có ticket thuộc tenant `A` hoặc `B`. Vai trò của user theo tenant là `agent`, `lead`, `auditor`. Resource `Ticket` gồm `id`, `tenantId`, `assigneeId`, `classification`, `status`, `version`.

Yêu cầu nghiệp vụ:

1. `agent` được đọc ticket `internal` được phân công cho mình trong tenant hiện hành.
2. `lead` được đọc ticket `restricted` của tenant mình khi đã xác minh MFA.
3. `lead` được phân công ticket `open` cho một user có membership active trong cùng tenant.
4. Ticket `deleted` không được thao tác qua các API thông thường.
5. Truy vấn danh sách và job export phải chặn ticket ngoài scope dù client tự chọn filter hoặc resource ID.

**Hãy thiết kế bước thu thập context** trước khi viết PDP:

1. Liệt kê thuộc tính nào thuộc subject, resource, context và proposed change cho các action `ticket:read`, `ticket:assign`.
2. Chỉ ra nguồn tin cậy của `activeTenantId`, `assigneeId`, `status`, membership người nhận và MFA.
3. Đề xuất schema dữ liệu đã chuẩn hóa, các thuộc tính bắt buộc và xử lý khi thiếu/sai kiểu.
4. Phân biệt: **không có membership**, **PIP timeout**, **MFA=false** và **MFA không xác minh được**.
5. Nêu vị trí PEP/PIP/PDP và cách chặn TOCTOU nếu ticket chuyển sang `closed` ngay trước khi phân công.
6. Thiết kế ít nhất tám test cho giả role, đổi tenant, đổi ticket ID, sai assignee, MFA, stale cache và job chạy muộn.

**Gợi ý tự đối chiếu:** `tenantId` ở URL là phạm vi đề xuất, không tự là bằng chứng; `ticket.tenantId` và `assigneeId` phải đọc từ bản ghi thật; việc đổi người phụ trách cần kiểm tra cả membership của **người nhận**, không chỉ role người gọi; giá trị MFA cần được chứng minh bởi session/IdP. Mọi lỗi thu thập thuộc tính bắt buộc phải khiến PEP không thực thi action.

## 15. Checklist thực hành thu thập context

Trước khi đưa dữ kiện cho PDP, hãy kiểm tra:

- [ ] Subject đã được xác thực và session/token được xác minh đúng hợp đồng.
- [ ] Action được xác định từ nghiệp vụ và route phía server, không tin action do client tự nhận.
- [ ] Resource được tra cứu từ nguồn dữ liệu có thẩm quyền theo ID và phạm vi đã xác minh.
- [ ] Tenant hiện hành được xác minh và role/membership được lấy ở **đúng tenant**.
- [ ] Các thuộc tính dùng trong policy có kiểu, giá trị, nguồn và tính bắt buộc rõ ràng.
- [ ] MFA, thời gian, nguồn mạng, trạng thái thiết bị chỉ dùng khi chúng có nguồn chứng minh phù hợp.
- [ ] Không coi dữ liệu từ URL/query/body/header là thuộc tính quyền đã được xác minh.
- [ ] Trường hợp tra cứu thành công nhưng không có dữ liệu được phân biệt với lỗi PIP/dependency.
- [ ] Context còn đủ độ tươi; cache có scope/TTL/invalidation đúng và đáp ứng yêu cầu thu hồi.
- [ ] PDP có đủ dữ kiện để áp policy; PEP không thực thi khi thiếu `PERMIT` cuối hợp lệ.
- [ ] Action ghi có precondition nhất quán tại thời điểm commit để hạn chế TOCTOU.
- [ ] Danh sách, batch, tải file, webhook và job nền cũng thu thập context theo phạm vi đúng.
- [ ] Audit ghi đủ nguồn, version, quyết định và lỗi cần thiết nhưng không làm lộ bí mật.
- [ ] Bộ test bao gồm giả mạo context, chéo tenant, lỗi schema, timeout, stale cache và cập nhật đồng thời.

## 16. Ghi nhớ

**Thu thập context là xây dựng bằng chứng đáng tin cậy cho một quyết định phân quyền tại thời điểm request.** Server cần biết không chỉ người dùng là ai mà còn họ đang hoạt động ở tenant nào, resource thực là gì, quyền và trạng thái còn hiệu lực không, và các điều kiện như MFA, thời gian hoặc rủi ro có được chứng minh hay không. Tách dữ liệu do client khai báo khỏi thuộc tính đã xác minh, kiểm tra schema và độ tươi, giữ đúng ranh giới tenant/object, xử lý lỗi PIP/PDP theo hướng **không cấp quyền khi chưa có `PERMIT` hợp lệ**, và bảo vệ lần thực thi bằng điều kiện cập nhật phù hợp. Đó là nền tảng để RBAC, ABAC, kiểm toán và các kiểm thử truy cập hoạt động đúng trong toàn vòng đời authorization request.
