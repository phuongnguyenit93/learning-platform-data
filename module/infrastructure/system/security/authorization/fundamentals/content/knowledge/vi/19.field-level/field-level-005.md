# Response field filtering trong Field-level Authorization

## 1. Vì sao được đọc một object chưa có nghĩa được đọc mọi field?

**Response field filtering** (lọc trường trong phản hồi) là kỹ thuật bảo đảm API chỉ đưa vào response **những trường mà chủ thể được phép nhận**, với đúng action, tài nguyên, tenant và ngữ cảnh của lần truy cập. Đó là một phần của **field-level authorization**: việc cấp quyền có độ hạt nhỏ hơn một object.

Ví dụ, hệ thống chăm sóc khách hàng có ticket:

```json
{
  "id": "TK-42",
  "tenantId": "T1",
  "subject": "Cần đổi địa chỉ giao hàng",
  "status": "open",
  "description": "Khách hàng muốn đổi nơi nhận",
  "customerEmail": "khach@example.test",
  "internalNotes": "Đang xác minh dấu hiệu gian lận",
  "riskScore": 87,
  "costToServe": 150000,
  "auditTrail": [{"event": "created", "actorId": "u7"}]
}
```

Một `support_agent` được phân công ticket có thể cần `id`, `subject`, `status` và `description` để giải quyết yêu cầu, nhưng không nhất thiết được xem `internalNotes`, `riskScore`, chi phí nội bộ hoặc toàn bộ audit trail. `support_lead` có thể cần thêm dữ liệu nhạy cảm sau khi xác minh MFA; `auditor` có thể chỉ được xem một phần thông tin kiểm toán.

Nếu backend kiểm tra đúng quyền `ticket:read` rồi trả toàn bộ object ORM dưới dạng JSON, API vẫn **lộ field vượt quyền**, dù không mắc lỗi truy cập chéo ticket.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này kết nối mô hình **subject – action – resource – context**, RBAC/ABAC, kiểm tra cấp đối tượng và tenant với kiểm soát **dữ liệu đi ra từ server**, quản lý policy, kiểm toán và kiểm thử rò rỉ dữ liệu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **object-level read permission**, **field-level read policy**, **response projection** và **input field authorization**.
2. Thiết kế ma trận **role × field × tenant × trạng thái × context** có thể kiểm thử.
3. Xây response DTO theo **allowlist tường minh** thay vì serialize nguyên bản ghi rồi mong frontend ẩn field.
4. Áp dụng chính sách cho nested object, derived field, list/search, GraphQL, export, cache và giao diện sự kiện.
5. Tránh các sai sót như `SELECT *`, object spread, mass serialization, cache dùng chung và rò rỉ metadata qua error/header.
6. Kiểm thử **sự vắng mặt của field bị cấm** ngay trong response bytes, không chỉ kiểm tra HTTP status.

## 2. Phân biệt bốn lớp kiểm soát dữ liệu

| Lớp kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người yêu cầu là ai? | Session đã xác minh thuộc `u17` |
| **Object-level authorization** | `u17` có được đọc ticket `TK-42` không? | Ticket cùng tenant và được phân công |
| **Field-level authorization** | Trên ticket đó, `u17` được đọc field nào? | Được `description`, không được `internalNotes` |
| **Response projection/filtering** | Backend thật sự gửi những field được phép nào? | JSON không có khóa `internalNotes` |

Ngoài ra phải phân biệt **field-level read** và **field-level write**:

- Người dùng có thể **được đọc** `status` nhưng không được tự sửa `status`.
- Có thể **được sửa** `description` nhưng không được đọc `riskScore`.
- Được xem email đã che một phần **không đồng nghĩa** được xem email gốc.
- Một API cho cập nhật field riêng vẫn phải chặn `ownerId` hoặc `tenantId` gửi lén trong payload; đó là **write authorization/mass assignment**, không phải response filtering.

**Nguyên tắc:** trước tiên phải có quyết định cho phép đọc **object cụ thể**, sau đó áp dụng chính sách chọn field và tạo response. Lọc field không phải cách chữa lỗi BOLA/IDOR: nếu request không được quyền trên object, không được trả một phần dữ liệu trái phép của object đó.

### Các lớp có thể chạy độc lập nhưng phải nhất quán

```mermaid
flowchart TD
    A["Request: GET /tickets/TK-42"] --> B["Xác thực và xác minh tenant"]
    B --> C["PIP tải membership + ticket thật trong scope"]
    C --> D{"PDP: ticket:read được PERMIT?"}
    D -->|Không| E["PEP không trả object"]
    D -->|Có| F["Xác định field policy cho subject/resource/context"]
    F --> G["Project các field được phép theo allowlist"]
    G --> H["Serialize DTO đã kiểm soát"]
    H --> I["HTTP response + audit phù hợp"]
```

## 3. Field-level filtering khác với “ẩn field trên giao diện”

Giả sử frontend có code:

```tsx
// KHÔNG PHẢI lớp bảo mật: field nhạy cảm đã tới trình duyệt.
const ticket = await fetch("/api/tickets/TK-42").then(r => r.json());
return <div>{ticket.subject}</div>;
```

Nếu response vẫn chứa `customerEmail`, `internalNotes` và `riskScore`, bất kỳ ai có thể xem Network tab hoặc gọi API trực tiếp đều nhìn thấy chúng. Dù React/Vue không render lên màn hình, dữ liệu **đã vượt qua ranh giới tin cậy**.

Các cách tưởng an toàn nhưng không đủ:

- Đặt tên field `privateNote`, `secretRiskScore` rồi tin frontend không dùng.
- Dùng CSS `display:none` để che giá trị đã được render.
- Không cho menu “Export” xuất hiện nhưng endpoint export vẫn đưa field bí mật.
- Chỉ kiểm tra `role === "agent"` trong component frontend.
- Dựa vào TypeScript `private`/`readonly`, vốn không tự lọc JSON runtime.
- Lọc trong API gateway sau khi dữ liệu nhạy cảm đã được gửi đến nhiều thành phần không cần biết.

**Field filtering bảo mật phải thực hiện ở server**, tại lớp sở hữu dữ liệu hoặc response boundary phù hợp, trước khi bất kỳ dữ liệu nào được công bố cho chủ thể nhận không được phép.

## 4. Thiết kế field catalog và mức nhạy cảm

Muốn lọc đúng, trước hết cần biết mỗi field mang ý nghĩa gì, đối tượng nghiệp vụ nào sở hữu nó và ai được xem.

| Field | Công dụng | Độ nhạy minh họa | Vấn đề cần xác định |
| --- | --- | --- | --- |
| `id` | Định danh ticket | Có thể nhạy về sự tồn tại | Object đã được phép xem chưa? |
| `subject` | Tiêu đề ticket | Thông thường | Có chứa dữ liệu cá nhân không? |
| `status` | Trạng thái xử lý | Thông thường | Có trạng thái nội bộ không nên công bố? |
| `description` | Nội dung yêu cầu | Có thể chứa PII | Role nào cần xem? |
| `customerEmail` | Thông tin liên hệ | PII | Cần MFA/nhu cầu công việc hay chỉ bản che? |
| `internalNotes` | Ghi chú xử lý nội bộ | Cao | Agent/customer/auditor có được xem không? |
| `riskScore` | Đánh giá gian lận/rủi ro | Cao | Chỉ nhóm fraud/security hay role nào? |
| `costToServe` | Chi phí vận hành | Nội bộ nhạy cảm | Chỉ tài chính/lead? |
| `auditTrail` | Dấu vết hành vi | Cao | Có chứa IP, actor, lý do nội bộ không? |
| `tenantId`, `ownerId` | Thuộc tính quan hệ/scope | Tùy nghiệp vụ | Có cần xuất cho API công khai không? |

Những mức nhạy cảm trên **chỉ để minh họa**; tổ chức phải phân loại theo dữ liệu thực, quy định bảo vệ thông tin và mục đích sử dụng. Một field có vẻ vô hại vẫn có thể nhạy cảm khi kết hợp với field khác.

### Công việc cần làm khi thêm field mới

Trước khi release `customerPhone`, `fraudFlags` hoặc `internalCostBreakdown`, phải trả lời:

1. Field mới thuộc response contract nào, có dữ liệu cá nhân/bí mật không?
2. Những role hoặc subject nào thực sự cần đọc?
3. Có yêu cầu MFA, tenant, object state hoặc quan hệ riêng không?
4. `list`, `detail`, `export`, `search`, `GraphQL`, webhook và event có dùng field đó không?
5. Khi policy chưa được khai báo, hệ thống **mặc định không xuất field** hay tự serialize?

Một mẫu thiết kế an toàn là **field mới không tự xuất hiện** chỉ vì được thêm vào model hoặc database.

## 5. Ví dụ chính sách cho SaaS ticket đa tenant

Giả sử các role tại tenant là `support_agent`, `support_lead`, `auditor`. Mỗi ticket có `tenantId`, `assigneeId`, `status`, `classification`, `version` và các field nghiệp vụ.

### Điều kiện được đọc object

1. Chủ thể có session đã xác minh và membership `active` tại tenant hiện hành.
2. Ticket thực thuộc **đúng tenant** đã xác minh.
3. Ticket chưa `deleted`.
4. `support_agent` chỉ đọc ticket `internal` được phân công cho mình.
5. `support_lead` và `auditor` được đọc ticket trong tenant.
6. Với ticket `restricted`, role `support_lead`/`auditor` cần MFA hợp lệ mới được đọc object.
7. Nếu không thể xác minh membership, tenant, classification hoặc state do PIP lỗi, **không có `PERMIT` hợp lệ**.

### Ma trận trả field sau khi object đã được phép đọc

| Field | Agent có quyền đọc ticket | Lead có quyền đọc ticket | Auditor có quyền đọc ticket |
| --- | --- | --- | --- |
| `id`, `subject`, `status` | Có | Có | Có |
| `description` | Có (ticket internal được phân công) | Có | Không trong ví dụ |
| `customerEmail` | Không | Có khi MFA | Không |
| `internalNotes` | Không | Có khi MFA | Không |
| `riskScore` | Không | Không, cần role fraud riêng | Không |
| `costToServe` | Không | Không, cần role finance riêng | Không |
| `auditSummary` đã tối giản | Không | Không | Có |
| Toàn bộ `auditTrail` gốc | Không | Không | Không qua endpoint này |

**Mọi ô “Có” vẫn phụ thuộc quyền đọc object.** Chẳng hạn, auditor ở `T1` không nhận `auditSummary` của ticket `T2`, dù role auditor thường được phép đọc field ấy trong tenant của mình.

Nếu agent cần email để liên lạc với khách hàng, có thể thiết kế **action/endpoint chuyên biệt** như `ticket:contact-customer` hoặc điều chỉnh policy field với lý do nghiệp vụ, hạn chế tiết lộ và audit phù hợp; không âm thầm mở email gốc cho mọi agent.

### Ví dụ response đúng theo từng role

Agent đọc ticket internal được phân công:

```json
{
  "id": "TK-42",
  "subject": "Đổi địa chỉ giao hàng",
  "status": "open",
  "description": "Khách yêu cầu đổi điểm nhận"
}
```

Lead cùng tenant với MFA hợp lệ:

```json
{
  "id": "TK-42",
  "subject": "Đổi địa chỉ giao hàng",
  "status": "open",
  "description": "Khách yêu cầu đổi điểm nhận",
  "customerEmail": "khach@example.test",
  "internalNotes": "Đã chuyển nhóm xử lý khiếu nại"
}
```

Auditor chỉ nhận tóm tắt đã được phê duyệt:

```json
{
  "id": "TK-42",
  "subject": "Đổi địa chỉ giao hàng",
  "status": "open",
  "auditSummary": {
    "eventCount": 4,
    "lastAction": "assigned"
  }
}
```

Ba phản hồi là **ba projection của cùng object**, không phải ba bản ghi được clone có dữ liệu khác nhau. `auditSummary` chỉ là **dữ liệu suy ra đã được thiết kế và review**, không phải cách đặt tên khác cho toàn bộ `auditTrail`.

## 6. Dùng allowlist: field được chỉ định mới có mặt

Hai cách thường gặp:

| Phương án | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Denylist / blocklist** | Trả `...ticket`, rồi xóa `password`, `internalNotes` | Field nhạy cảm mới dễ bị quên và xuất ra |
| **Allowlist / explicit DTO** | Tạo object chỉ gồm `id`, `subject`, `status` và field được xét thêm | Field mới không tự lộ |

### Phản ví dụ: spread toàn bộ model

```ts
// NGUY HIỂM: ticket lấy từ DB có thể chứa các field nhạy cảm mới.
return {
  ...ticket,
  internalNotes: undefined,
};
```

Mã trên chỉ xử lý một field đã biết; `riskScore`, `customerEmail`, relation lồng nhau, hoặc field mới như `fraudReviewDetails` vẫn có thể xuất hiện. Việc `JSON.stringify` thường bỏ qua thuộc tính có giá trị `undefined` trong object **không làm cách này an toàn**.

### Thiết kế DTO theo hướng chỉ thêm field được cho phép

```ts
type TicketBaseResponse = {
  id: string;
  subject: string;
  status: "open" | "closed";
};

type TicketResponse = TicketBaseResponse & {
  description?: string;
  customerEmail?: string;
  internalNotes?: string;
  auditSummary?: {
    eventCount: number;
    lastAction: string;
  };
};

// Tạo response mới, không spread object lưu trong DB.
const response: TicketResponse = {
  id: ticket.id,
  subject: ticket.subject,
  status: ticket.status,
};
```

Điểm quan trọng là **response được xây từ các trường cụ thể**, không phải việc đặt tên type `TicketResponse`. TypeScript type được xóa ở runtime; object tự chứa field dư vẫn có thể được serialize nếu developer trả nhầm.

## 7. Mô hình PEP–PDP–PIP cho field-level read

Ở mức thiết kế, có hai quyết định liên tiếp hoặc một quyết định tổng hợp:

```text
objectDecision = PDP.evaluate(
  subject, "ticket:read", ticket, context
)

Nếu objectDecision cuối != PERMIT:
  Không trả ticket.

Nếu objectDecision cuối == PERMIT:
  allowedFields = PDP.evaluateFields(
    subject, "ticket:read-fields", ticket, context
  )

  response = project(ticket, allowedFields)
  Trả response sau projection.
```

Không phải mọi policy engine đều có API `evaluateFields`; đây là **pseudocode mô tả mô hình**. Một hệ thống có thể dùng rule riêng cho từng field, hoặc một policy quyết định tập field có cấu trúc.

| Thành phần | Vai trò |
| --- | --- |
| **PEP** | Tại service/API/serializer, bắt buộc kiểm tra object và chỉ tạo response hợp lệ |
| **PDP** | Quyết định subject có được đọc object và field nào trên object đó |
| **PIP** | Cung cấp membership, role, tenant, classification, object state, MFA, ACL đáng tin cậy |
| **PAP** | Quản lý policy, danh mục field, thay đổi quy tắc, version, review và rollback |

**Sai lầm nghiêm trọng:** PDP trả `DENY` đọc object, nhưng API vẫn tạo response chỉ gồm `id` hoặc `status` vì “các field ấy không nhạy cảm”. Điều này có thể làm lộ sự tồn tại hoặc trạng thái của object trái quyền. Muốn có metadata public, cần một policy/loại resource riêng có chủ ý, không được tạo ngoại lệ ngầm.

## 8. Ví dụ TypeScript: chuẩn hóa quyền đọc object và dữ liệu

Đoạn mã là mô hình minh họa không phụ thuộc framework. Trong ứng dụng thật, các adapter tải dữ liệu phải xác minh **schema runtime** và nguồn tin cậy, không dựa duy nhất vào kiểu TypeScript.

```ts
type Role = "support_agent" | "support_lead" | "auditor";
type Classification = "internal" | "restricted";
type TicketStatus = "open" | "closed" | "deleted";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Ticket = {
  id: string;
  tenantId: string;
  assigneeId: string;
  subject: string;
  description: string;
  status: TicketStatus;
  classification: Classification;
  customerEmail: string;
  internalNotes: string;
  riskScore: number;
  costToServe: number;
  auditTrail: readonly { action: string; actorId: string }[];
  version: number;
};

type AuthContext = {
  subjectId: string;
  verifiedTenantId: string;
  mfaVerified: boolean;
  membership: Membership | null;
  ticket: Ticket | null;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function canReadTicket(ctx: AuthContext): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });
  const m = ctx.membership;
  const t = ctx.ticket;
  if (!m || m.active !== true) return deny("inactive-or-missing-membership");
  if (!t) return deny("ticket-not-found");

  // Không chấp nhận role/state/classification lạ từ dữ liệu runtime.
  // Adapter vẫn phải kiểm tra schema của các field còn lại.
  if (
    (m.role !== "support_agent" &&
     m.role !== "support_lead" && m.role !== "auditor") ||
    (t.status !== "open" &&
     t.status !== "closed" && t.status !== "deleted") ||
    (t.classification !== "internal" &&
     t.classification !== "restricted") ||
    typeof ctx.mfaVerified !== "boolean"
  ) {
    throw new Error("invalid-authorization-attributes");
  }
  if (m.userId !== ctx.subjectId ||
      m.tenantId !== ctx.verifiedTenantId ||
      t.tenantId !== ctx.verifiedTenantId) {
    return deny("tenant-or-subject-mismatch");
  }
  if (t.status === "deleted") return deny("deleted-ticket");
  if (m.role === "support_agent") {
    if (t.classification !== "internal" ||
        t.assigneeId !== ctx.subjectId) {
      return deny("agent-object-scope-denied");
    }
  } else if (m.role === "support_lead" || m.role === "auditor") {
    if (t.classification === "restricted" &&
        ctx.mfaVerified !== true) {
      return deny("restricted-object-requires-mfa");
    }
  } else {
    return deny("unsupported-role");
  }
  return { effect: "PERMIT", reasonCode: "ticket-read-allowed" };
}
```

Trong ví dụ, một agent không thể đọc ticket `restricted` ngay cả khi được phân công, còn lead/auditor phải MFA khi đọc object restricted. Đây là chính sách mẫu; hệ thống thực tế phải thống nhất nhu cầu và điều kiện cụ thể với owner nghiệp vụ.

Nếu role hoặc classification không thuộc enum đã công bố nhưng dữ liệu runtime đưa vào, **adapter cần coi là dữ liệu không hợp lệ/lỗi đánh giá**, không tự chuyển sang role hợp lệ. Một hàm TypeScript không ngăn được object JSON có field sai kiểu khi chạy thật.

## 9. TypeScript: tạo response projection bằng quy tắc field

Sau khi object được xác nhận `PERMIT`, chính sách cho field được áp dụng để **tạo một object mới**.

```ts
type AuditSummary = { eventCount: number; lastAction: string };

type TicketView = {
  id: string;
  subject: string;
  status: "open" | "closed";
  description?: string;
  customerEmail?: string;
  internalNotes?: string;
  auditSummary?: AuditSummary;
};

function summarizeAudit(
  events: readonly { action: string; actorId: string }[],
): AuditSummary {
  const latest = events.length > 0 ? events[events.length - 1] : null;
  // Định nghĩa này tránh trả actorId hoặc chi tiết audit nhạy cảm.
  return {
    eventCount: events.length,
    lastAction: latest?.action ?? "none",
  };
}

function projectTicketResponse(ctx: AuthContext): TicketView {
  const decision = canReadTicket(ctx);
  if (decision.effect !== "PERMIT" ||
      !ctx.ticket || !ctx.membership) {
    throw new ForbiddenError();
  }

  const ticket = ctx.ticket;
  const role = ctx.membership.role;
  // Explicit allowlist: không spread ticket và không serialize entity DB.
  const response: TicketView = {
    id: ticket.id,
    subject: ticket.subject,
    // canReadTicket đã xác minh state không phải deleted hoặc enum lạ.
    status: ticket.status as "open" | "closed",
  };

  if (role === "support_agent" || role === "support_lead") {
    response.description = ticket.description;
  }
  if (role === "support_lead" && ctx.mfaVerified === true) {
    response.customerEmail = ticket.customerEmail;
    response.internalNotes = ticket.internalNotes;
  }
  if (role === "auditor") {
    response.auditSummary = summarizeAudit(ticket.auditTrail);
  }

  return response;
}
```

Những chỗ cần hiểu chính xác:

1. `canReadTicket` **chặn truy cập object trước**, `projectTicketResponse` mới chọn field. Nếu object không được đọc thì **không trả cả trường `id`**.
2. `support_agent` chỉ có basic + description; dù object in-memory chứa các field khác, projection không xuất chúng.
3. `support_lead` chỉ nhận email và internal notes khi MFA từ session đáng tin cậy là `true`.
4. `auditor` nhận **tóm tắt có schema riêng**. Không trả `auditTrail` gốc qua phép spread hoặc serialization phụ.
5. `riskScore`, `costToServe`, `tenantId` và `assigneeId` **không nằm trong DTO này**, nên không tự xuất khi model mở rộng.

Đoạn code là **một chính sách minh họa**, chưa xử lý chuyện một field trong `description` chứa PII vượt mức cho phép. Nếu chính nội dung tự do cần lọc theo nhãn bảo mật, phải bổ sung quy tắc nội dung/redaction riêng. Đồng thời, `summarizeAudit` chỉ được phép trả những giá trị `action` đã được catalog và phân loại không nhạy cảm; nếu `action` có thể chứa dữ liệu tùy ý hoặc nhãn nội bộ, cần whitelist/chuẩn hóa trước khi đưa vào summary.

### Vì sao không làm kiểu `delete ticket.internalNotes`?

```ts
// SAI nếu ticket là entity dùng chung trong request hoặc cache.
delete (ticket as any).internalNotes;
return ticket;
```

Vừa sửa dữ liệu dùng chung, vừa bỏ sót field mới. Ngoài ra, getter, lazy-loaded relation, `toJSON` custom hoặc serialization middleware có thể tạo thêm field về sau. **Luôn dựng response riêng từ những field được duyệt**, và kiểm thử output đã serialize.

## 10. Handler server: xác minh tenant, object rồi mới trả projection

Ví dụ handler:

```ts
async function getTicket(request: Request, ticketId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  let ctx: AuthContext;
  try {
    const [membership, ticket, mfaVerified] = await Promise.all([
      loadMembership(session.userId, tenantId),
      loadTicketByIdAndTenant(ticketId, tenantId),
      readVerifiedMfaState(session),
    ]);
    // Các adapter phải phân biệt null hợp lệ với timeout/error.
    ctx = {
      subjectId: session.userId,
      verifiedTenantId: tenantId,
      membership,
      ticket,
      mfaVerified,
    };
  } catch (error) {
    await recordAuthzEvaluationErrorBestEffort({
      action: "ticket:read",
      ticketId,
      reasonCode: "trusted-attributes-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  const decision = canReadTicket(ctx);
  if (decision.effect !== "PERMIT") {
    await auditDeniedTicketReadBestEffort({
      actorId: session.userId,
      tenantId,
      ticketId,
      reasonCode: decision.reasonCode,
    });
    // Tùy hợp đồng, có thể dùng 404 để không tiết lộ object khác tenant.
    throw new ForbiddenOrNotFoundError();
  }

  const response = projectTicketResponse(ctx);
  await auditTicketReadProjectionBestEffort({
    actorId: session.userId,
    tenantId,
    ticketId,
    returnedFieldNames: Object.keys(response),
  });
  return jsonResponse(response, {
    // Không lưu shared/public cache cho response cá nhân hóa theo quyền.
    "Cache-Control": "private, no-store",
  });
}
```

Đây là **pseudocode TypeScript**, các hàm repository, audit và trả response cần được triển khai theo framework thực tế. **Dữ liệu đã được kiểm tra quyền trước khi tạo response không được đồng thời gửi vào log hoặc tracing chưa có chính sách kiểm soát.**

`jsonResponse` trong ví dụ chỉ nhận DTO đã lọc; không được có middleware tự động gắn `debugInfo`, `rawEntity`, `relations` hoặc các field nhạy cảm vào response sau bước projection.

## 11. Phải hiểu rõ “không có field”, `null` và redaction

Khi user không có quyền xem email, các cách trả về có ý nghĩa khác nhau:

| Response | Ý nghĩa và lưu ý |
| --- | --- |
| Không có khóa `customerEmail` | Thường phù hợp với **field không được cấp quyền đọc** |
| `"customerEmail": null` | Có thể khiến client hiểu “email không tồn tại”; cũng có thể lộ sự khác biệt về dữ liệu |
| `"customerEmail": "***"` | Giá trị đã redacted; vẫn xác nhận field có ở schema |
| `"customerEmailMasked": "k***@example.test"` | Có thể là field **riêng có policy riêng** |
| `"hasCustomerEmail": true` | Metadata suy ra; vẫn có thể nhạy cảm, không mặc định được công khai |

**Không có quy tắc rằng luôn phải bỏ khóa thay vì trả `null`.** API có thể chọn masking/nullable vì hợp đồng tương thích, nhưng phải định nghĩa rõ **đó là dữ liệu có thể tiết lộ**, ai được biết và cách tránh leak qua hành vi khác biệt.

Một response theo role cần phân biệt **field không được phép** với **field hợp lệ nhưng giá trị thiếu**. Ví dụ lead được quyền xem email nhưng ticket thật không có email có thể nhận `null`, trong khi agent không có quyền có thể **không nhận khóa**. Cách biểu diễn cần nhất quán trong OpenAPI/GraphQL schema và client.

### Redaction có giới hạn

Masking một chuỗi không nhất thiết bảo vệ danh tính nếu phần còn lại cho phép suy ra từ nguồn khác. Ví dụ bốn số cuối số tài khoản, domain email đặc biệt hay hash không được bảo vệ có thể vẫn là dữ liệu nhạy cảm. Đặc tả phải xác định **mục đích tối thiểu hóa dữ liệu** và rủi ro suy luận, không mặc định “đã che vài ký tự thì công khai được”.

## 12. Nested object, relation và field tính toán

Response không chỉ là tập field cấp 1. Một object thường có:

```json
{
  "id": "TK-42",
  "customer": {
    "id": "C17",
    "displayName": "Khách hàng A",
    "email": "khach@example.test",
    "phone": "0900000000",
    "billingProfile": {"bankAccount": "PRIVATE"}
  },
  "attachments": [
    {"id": "F4", "name": "invoice.pdf", "downloadUrl": "SIGNED_URL"}
  ]
}
```

Chỉ xóa `customer.email` nhưng vẫn spread `customer.billingProfile`, `attachments.downloadUrl` có thể làm lộ thông tin thậm chí nhạy cảm hơn.

### Quy tắc cho nested projection

1. **Từng nested resource** (`customer`, `attachment`) cần xác định scope/quan hệ với object cha; biết `ticketId` không tự tạo quyền đọc customer hoặc file.
2. **Mỗi field nhạy cảm** ở nested object cần policy tương ứng: `customer.email`, `customer.phone`, `customer.billingProfile.bankAccount`.
3. Với mảng, lọc **cả phần tử lẫn field trong từng phần tử**. Không chỉ xóa một khóa ở phần tử đầu tiên.
4. Field như `downloadUrl`, `signedUrl`, `thumbnailUrl` có thể là **capability** cho truy cập dữ liệu khác; cấp URL phải được bảo vệ như action download.
5. Computed field như `riskCategory`, `paymentStatusLabel`, `displayAddress` có thể suy ra bí mật từ dữ liệu nội bộ; phải có field policy riêng.

### Pseudocode projection cho relation

```ts
function projectCustomerForTicket(
  customer: Customer,
  canReadContact: boolean,
) {
  const out: { id: string; displayName: string; email?: string } = {
    id: customer.id,
    displayName: customer.displayName,
  };
  if (canReadContact) out.email = customer.email;
  return out;
}

function projectAttachmentsForTicket(
  attachments: readonly Attachment[],
  subject: AuthenticatedSubject,
) {
  return attachments
    .filter(a => canReadAttachmentMetadata(subject, a))
    .map(a => ({ id: a.id, name: a.safeDisplayName }));
  // Signed download URL chỉ được tạo ở action/endpoint download đã authorize.
}
```

Trong triển khai thật, cả `Customer` và `Attachment` phải được tải bằng quan hệ và tenant đã xác minh. `safeDisplayName` cũng phải được review vì tên file đôi khi chứa dữ liệu riêng tư; code trên chỉ minh họa cấu trúc.

## 13. DB projection: SELECT cột tối thiểu nhưng không nhầm với authorization

Có hai tầng giảm dữ liệu thường đi cùng nhau:

- **Data minimization tại DB:** chỉ `SELECT` cột cần thiết, giảm nguy cơ dữ liệu nhạy cảm xuất hiện trong memory, log và trace.
- **Authorization projection:** dựa trên policy đã đánh giá để quyết định field nào thực sự được trả cho subject.

Ví dụ truy vấn riêng cho agent sau khi server đã xác minh được object/scope:

```sql
-- :actor_id và :verified_tenant_id đến từ session và membership hợp lệ.
SELECT t.id, t.subject, t.status, t.description
FROM tickets AS t
WHERE t.id = :ticket_id
  AND t.tenant_id = :verified_tenant_id
  AND t.assignee_id = :actor_id
  AND t.classification = 'internal'
  AND t.status <> 'deleted';
```

Đây là **một truy vấn kết hợp giới hạn object và chọn field** cho trường hợp cụ thể; chưa thể dùng làm policy duy nhất nếu có nhiều role hoặc trạng thái khác. Membership/role vẫn cần được kiểm chứng, và phần dữ liệu được chọn phải khớp response DTO.

### Nguy cơ khi dùng `SELECT *` và ORM entity

```ts
// NGUY HIỂM nếu trả thẳng:
const ticket = await db.tickets.findUnique({
  where: { id: ticketId },
  include: { customer: true, auditTrail: true },
});
return ticket;
```

Đoạn code vừa **không ràng buộc tenant**, vừa tải relation nhạy cảm và trả entity nguyên dạng. Cách tiếp cận tốt hơn là repository **giới hạn tenant/object**, dùng projection phù hợp, rồi chỉ trả DTO đã được kiểm soát. Dù dùng SQL `SELECT` cột hẹp, vẫn phải kiểm tra **điều kiện role, field policy, ACL và context** tại lớp thích hợp.

### View, serializer và ORM decorators

ORM cho phép `select`, DB view hoặc serializer có thể hỗ trợ giới hạn field, nhưng chúng chỉ an toàn khi:

1. Cấu hình đúng **mọi đường truy cập** và version response.
2. Không có endpoint gọi trực tiếp entity/serializer khác.
3. Các field ẩn không thể lộ qua relation, computed getter, log hoặc event khác.
4. Khi policy phụ thuộc subject/tenant/MFA, tầng data/serialization nhận đúng context có thẩm quyền.

“Database view không có cột bí mật” là một lớp tốt; nhưng không tự bảo đảm **view được dùng đúng người, đúng object và đúng action**.

## 14. List, search, pagination và aggregate

Trong `GET /tickets`, cần có **hai phép lọc khác nhau**:

1. **Row/object filtering:** những ticket nào người dùng được biết đến?
2. **Field filtering:** với từng ticket được phép, những field nào được trả?

Không được lấy mọi ticket, phân trang rồi chỉ xóa field để “giấu bớt”: danh sách vẫn có thể tiết lộ ID, số lượng hoặc tồn tại của object sai quyền.

### Thứ tự hợp lý

```text
Xác thực subject và tenant
  -> Xây predicate object-level được policy chấp thuận
  -> Lọc các row được phép theo đúng scope
  -> Áp sorting/filtering được phép
  -> Pagination/count phù hợp quyền
  -> Project field cho từng row
  -> Serialize dữ liệu đã được duyệt
```

Tùy công nghệ, row filter và field projection có thể được đẩy xuống DB để tối ưu; điều quan trọng là **semantics không thay đổi**. `totalCount`, faceting, autocomplete, search snippet, sorting trên cột bí mật hoặc thông báo “có X ticket restricted” đều có thể trở thành **kênh rò rỉ gián tiếp**.

### Field trong search và sort cũng cần chính sách

Giả sử auditor không được xem `customerEmail` nhưng API cho:

```http
GET /tickets?filter.customerEmail=vip@example.test
GET /tickets?sortBy=riskScore
```

Kết quả có thể tiết lộ email đó có tồn tại hoặc thứ tự rủi ro của ticket ngay cả khi response đã bỏ `customerEmail` và `riskScore`. Cần quyết định **filterability/searchability/sortability** theo field và scope, không chỉ “có trả giá trị không”.

Với aggregate như `COUNT`, `SUM` hoặc biểu đồ tổng hợp, cần đánh giá mức độ suy luận, nhóm nhỏ và quyền đối với dữ liệu tổng hợp. **Aggregate không tự an toàn** chỉ vì không hiển thị từng bản ghi.

## 15. GraphQL và query do client chọn field

GraphQL cho phép client chọn trường cần lấy:

```graphql
query Ticket($id: ID!) {
  ticket(id: $id) {
    id
    subject
    customerEmail
    internalNotes
  }
}
```

**Việc field có trong schema và client chủ động yêu cầu không có nghĩa được cấp quyền đọc field đó.** Resolver phải kiểm tra quyền trên object và field theo context, hoặc dùng service projection có policy tương đương.

| Tình huống | Lớp bảo vệ bắt buộc |
| --- | --- |
| Query `ticket(id)` | Object/tenant authorization |
| Truy vấn `customerEmail` | Field-level authorization |
| Nested `customer.billingProfile` | Quyền relation và nested field |
| Query nhiều alias cùng ticket khác ID | Mỗi object/request được xét đúng |
| Fragment yêu cầu field nhạy cảm | Không bypass field resolver |
| Federation qua service khác | Giữ identity, tenant, policy/ownership phù hợp |
| Introspection hoặc schema khám phá | Quyết định công khai metadata; không xem schema là cấp quyền |

### Null và lỗi GraphQL

GraphQL thường diễn đạt trường bằng giá trị `null` hoặc field error theo schema; nếu `Non-Null` field bị lỗi, lỗi có thể *bubble* lên parent. Vì vậy, khi thiết kế field nhạy cảm cần chọn **schema contract và error semantics** phù hợp, tránh để lỗi field vô tình làm lộ sự tồn tại của dữ liệu hoặc phá vỡ object policy.

Không nên mặc định rằng “resolver không trả field” luôn tương đương HTTP JSON omit key. Cần kiểm tra **response thực tế** trong GraphQL, bao gồm aliases, fragments và error paths.

## 16. File download, CSV export, PDF và bản sao dữ liệu

Một API đã lọc JSON có thể vẫn lộ dữ liệu qua chức năng khác:

| Đường xuất dữ liệu | Lỗ hổng thường gặp | Biện pháp |
| --- | --- | --- |
| CSV export | Mặc định đưa mọi cột trong entity vào CSV | Chỉ xuất cột có policy được duyệt cho action export |
| Excel export | Sheet ẩn hoặc cột ẩn vẫn có giá trị | Sinh workbook từ allowlist, kiểm tra sheet/metadata |
| PDF | Template in cả internal notes | Template và data source chỉ nhận DTO được cấp |
| File attachment | Signed URL trỏ tới file ngoài quyền | Authorize file/parent và scope/TTL URL |
| Webhook | Event payload chứa email/riskScore | Projection theo quyền bên nhận sự kiện |
| Event stream | SSE/WebSocket gửi entity gốc | Project mỗi event trước khi phát |
| Backup/debug snapshot | Object raw đi vào công cụ vận hành | Quyền hệ thống và quy trình truy cập riêng |

**Action `ticket:read` không tự cấp `ticket:export`.** Kể cả khi user được xem một số field qua API, xuất hàng loạt có thể cần permission riêng, MFA, giới hạn số lượng, phê duyệt và audit. Chính sách field của export có thể **hẹp hơn** chính sách detail nếu nguy cơ trích xuất hàng loạt cao hơn.

### CSV/JSON không phải nơi duy nhất để kiểm thử

Với CSV, có thể bị lộ qua header cột, comment hoặc metadata; với Excel qua hidden sheet; với PDF qua text layer hoặc metadata file. Bước kiểm thử cần **đọc cấu trúc và nội dung thật của artifact** thay vì chỉ nhìn preview giao diện.

## 17. Cache: quyền trên field phụ thuộc người dùng và ngữ cảnh

Hai người đọc cùng một ticket có thể nhận **hai response khác nhau**. Nếu cache response của lead có email/notes rồi trả nguyên response đó cho agent, đã xảy ra rò rỉ field mà không cần lỗi trong PDP.

```text
Lead (MFA OK) -> GET TK-42 -> response gồm customerEmail/internalNotes
        |               |
        v               v
    Shared cache ----> Agent (không được xem) nhận response lead
                         => rò rỉ dữ liệu
```

### Quy tắc cache gợi ý

1. Với response nhạy cảm hoặc cá nhân hóa theo quyền, dùng `Cache-Control: private, no-store` khi phù hợp, và cấu hình CDN/proxy không chia sẻ dữ liệu.
2. Nếu bắt buộc cache ở server, khóa phải phản ánh **subject hoặc permission/field set**, tenant, resource, policy version, context/MFA/session và phiên bản tài nguyên phù hợp.
3. Bất kỳ thay đổi role, ACL, classification, MFA, trạng thái ticket hoặc policy nào cũng có thể làm field set đổi; cache phải có invalidation/TTL đáp ứng yêu cầu.
4. `ETag` hoặc `Last-Modified` cho response cá nhân hóa phải được thiết kế theo **representation đã lọc**, không cho dùng validator của response nhạy cảm để suy ra dữ liệu không được xem.
5. `304 Not Modified` cũng phải tuân thủ authorization hiện hành; không trả `304` cho client không còn quyền nhận representation đã cache.
6. `Vary` theo vài header không tự giải quyết việc phân vùng theo subject/tenant/ACL; không xem `Vary: Authorization` là bảo đảm duy nhất cho cache nhạy cảm.

Với caching ở browser của tài khoản dùng chung hoặc truy cập public terminal, cần cân nhắc no-store, logout behavior và cấu hình storage thực tế. Không tự cho rằng response bị lọc là không chứa thông tin nhạy cảm.

## 18. Thay đổi object/context sau khi chọn field: consistency

Điều kiện field có thể thay đổi trong lúc request đang xử lý:

- Lead bị thu hồi role trước khi response gửi đi.
- Ticket chuyển từ `internal` sang `restricted`.
- MFA hết hiệu lực trước một thao tác xuất dữ liệu.
- ACL của customer hoặc attachment thay đổi khi đang tạo signed URL.

Đây là vấn đề nhất quán theo thời điểm (**TOCTOU**) của dữ liệu đọc. Với thao tác đọc nhanh, chính sách có thể định nghĩa authorization snapshot tại thời điểm quyết định; với dữ liệu rất nhạy cảm hoặc export kéo dài, có thể cần **tái kiểm tra trước khi công bố kết quả**.

### Chiến lược cần lựa chọn rõ

| Phương án | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Snapshot theo request | Role, object, policy được đánh giá trên một snapshot nhất quán | Phải quy định hiệu lực khi quyền vừa bị thu hồi |
| Transaction/isolation | Đọc dữ liệu/thuộc tính trong phạm vi nhất quán của DB | Không bao phủ IAM hoặc service khác nếu không cùng transaction |
| Recheck-at-release | Kiểm tra lại trước khi phát hành file hoặc response rất nhạy cảm | Cần xử lý lỗi và side effect đã phát sinh |
| Short-lived capability | Quyền nhận file được đóng gói theo scope và expiry | Capability phải không vượt đối tượng/field đã được cấp |

**Không thể thu hồi dữ liệu đã trả về client** chỉ bằng thay policy. Vì vậy, field filtering là lớp **phòng ngừa lộ dữ liệu**, phải kết hợp giới hạn quyền, session, export và quy trình xử lý dữ liệu.

## 19. Thực thi chính sách ở nhiều lớp mà không lệch nhau

Một hệ thống có thể áp filter ở query layer, domain service, serializer, resolver và API gateway. Có lợi khi phòng thủ nhiều lớp, nhưng nguy hiểm nếu mỗi nơi có một danh sách field không đồng nhất.

```mermaid
flowchart LR
    A["Role, ACL, tenant, context"] --> B["Authorization policy chung"]
    B --> C["Object-level PERMIT"]
    B --> D["Field-level allowed set"]
    C --> E["Repository theo scope"]
    D --> F["DTO / projector"]
    E --> F
    F --> G["REST / GraphQL / export / events"]
    G --> H["Audit + contract tests"]
```

### Những nguyên tắc giúp giữ đồng nhất

- Có **một nguồn đặc tả chính sách** (hoặc quy tắc được đồng bộ và kiểm thử tương đương), tránh mỗi controller tự quyết field.
- Định nghĩa field ID và response contract rõ ràng; policy thay đổi phải được review như thay đổi quyền.
- Repo chỉ tải dữ liệu cần thiết khi có thể; nhưng **không dùng tối ưu SQL để thay authorization**.
- DTO/projector chỉ được cấp những field đã cho phép và không tự thêm field khác.
- Serializer/GraphQL resolver/test kiểm chứng bytes xuất ra; đừng dựa vào comment hoặc type annotation.
- Tạo test regression cho REST, API version cũ, webhook, event và export dùng cùng dữ liệu.

Khi một field mới được thêm vào schema, quy tắc tốt là **không xuất theo mặc định** cho tới khi field được gắn catalog, policy, owner và test.

## 20. Kiểm toán field filtering mà không ghi dữ liệu nhạy cảm

Một audit event có thể ghi **field được cấp/được trả**, không phải giá trị bí mật:

```json
{
  "event": "authorization.response_projection",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "ticket:read",
  "resourceId": "TK-42",
  "objectDecision": "PERMIT",
  "policyId": "ticket-fields",
  "policyVersion": 4,
  "returnedFields": ["id", "subject", "status", "description"],
  "omittedSensitiveFieldsCount": 4
}
```

`omittedSensitiveFieldsCount` cũng có thể tiết lộ metadata và không nhất thiết phù hợp trong mọi hệ thống; chỉ đưa vào log nội bộ nếu có nhu cầu được review. Không ghi `customerEmail`, `internalNotes`, risk score, token, MFA secret hoặc payload thô vào audit/tracing.

Khi từ chối **đọc object**, audit có thể ghi reason code như `tenant-mismatch` nhưng **response client** nên tránh xác nhận object thuộc tenant khác có tồn tại. Nếu không thể lấy policy hoặc nguồn thuộc tính (PIP) bị lỗi, phải phân biệt lỗi đánh giá với kết quả từ chối vì không đủ quyền.

## 21. Các lỗi bảo mật thường gặp

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Trả nguyên ORM entity sau `canReadTicket` | BFLA/BOLA có thể không xảy ra nhưng lộ field | Explicit DTO/allowlist |
| Dùng denylist `delete password` | Field nhạy cảm mới tự xuất | Field mới mặc định không được trả |
| Chỉ ẩn field ở UI | Giá trị còn trong Network response | Filter ở server trước serialize |
| Trả nested relation nguyên dạng | Lộ email, bank account, signed URL | Nested object/field policy |
| Cho client chọn arbitrary `fields=*` | Vượt allowlist | Intersect yêu cầu với field set được cấp |
| Dùng DTO TypeScript rồi spread entity runtime | Type không lọc dữ liệu thật | Tạo object mới chỉ chứa key được duyệt |
| List lọc cột nhưng không lọc row | Lộ tồn tại/ID object khác tenant | Object filtering trước field projection |
| Cho filter/sort trên field bị cấm | Side channel suy ra giá trị | Policy cho filter/sort/search |
| Export trực tiếp `SELECT *` | Lộ dữ liệu hàng loạt | Export permission và column allowlist riêng |
| Cache response của lead cho agent | Lộ field theo role/MFA | Private/no-store hoặc cache key theo quyền |
| Trả `customerEmail: null` thay vì omit mà không có contract | Có thể lộ schema/sự tồn tại hoặc gây nhầm | Định nghĩa representation rõ |
| Audit log toàn bộ response | Bí mật chuyển sang log | Chỉ ghi field names, decision, version |
| Chỉ filter REST, bỏ qua GraphQL/event | Lộ qua đường phụ | Dùng service projection hoặc policy tương đương |
| PIP lỗi thì trả mọi field | Fail-open thành rò rỉ | Không có quyền xác minh thì không công bố |
| Policy trả `DENY` object nhưng vẫn trả `id` | Lộ metadata object không có quyền | Chặn trước mọi projection |

## 22. Ma trận kiểm thử Response field filtering

**Kiểm thử phải đọc response thật**, bao gồm field names, nested object, headers và artifacts. Chỉ xem HTTP `200` hay `403` là chưa đủ.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| RF01 | Agent đọc ticket internal được phân công trong T1 | Chỉ `id`, `subject`, `status`, `description` |
| RF02 | Agent đọc ticket cùng tenant nhưng thuộc assignee khác | Không trả object, kể cả `id` |
| RF03 | Agent truy cập ticket `restricted` | Không trả object theo policy mẫu |
| RF04 | Agent cố lấy `customerEmail` bằng query `fields=customerEmail` | Không có email trong output |
| RF05 | Lead cùng tenant, MFA hợp lệ đọc internal ticket | Có field được phép gồm email/notes |
| RF06 | Lead MFA=false đọc internal ticket | Không trả email/notes |
| RF07 | Lead đọc restricted ticket thiếu MFA | Không trả object |
| RF08 | Auditor có quyền đọc ticket | Có `auditSummary`, không có `auditTrail` gốc |
| RF09 | Auditor dùng GraphQL query `internalNotes` | Resolver/service không công bố field |
| RF10 | Subject T1 đổi ticket ID thành object T2 | Không trả metadata hoặc field nào của T2 |
| RF11 | Membership bị thu hồi | Không được nhận object |
| RF12 | `classification` không xác minh được vì PIP timeout | Không thực thi projection; lỗi đánh giá |
| RF13 | `status=deleted` | Không trả object qua API thường |
| RF14 | Ticket có field mới `fraudFlags` trong database | Không tự xuất qua API cũ |
| RF15 | Entity có getter `toJSON()` thêm field bí mật | Projection cuối không chứa field đó |
| RF16 | `customer` nested có `bankAccount` | Không xuất qua nested DTO |
| RF17 | Attachment có signed download URL ngoài quyền | Không trả URL và không tải được file |
| RF18 | Client gửi `fields=*` | Không vượt tập field được phép |
| RF19 | Query sort theo `riskScore` với role không được dùng | Bị chặn hoặc được xử lý theo policy rõ ràng |
| RF20 | Search theo email bị cấm | Không suy được email qua kết quả/count |
| RF21 | List trộn ticket đúng quyền và khác tenant | Chỉ row đúng quyền; từng row đúng field |
| RF22 | `totalCount` tính từ tập trước lọc quyền | Bị phát hiện; phải tính theo quyền |
| RF23 | CSV export của agent | Không có cột `internalNotes`/`riskScore` |
| RF24 | PDF template dùng entity gốc | Không được đưa field trái quyền vào text layer |
| RF25 | Event/WebSocket tới agent | Payload đã lọc theo quyền nhận |
| RF26 | Cache response lead được dùng lại bởi agent | Không được nhận email/notes |
| RF27 | Permission thay đổi nhưng ETag cũ | Không trả `304` để dùng representation đã bị thu hồi |
| RF28 | Policy cho read object nhưng không có rule field mới | Field mới không xuất |
| RF29 | Lỗi serializer hoặc projector | Không fallback trả raw entity |
| RF30 | GraphQL aliases/fragments lấy field bị cấm | Không lộ dữ liệu qua đường thay thế |
| RF31 | API version cũ có field nhạy cảm | Không bypass field policy |
| RF32 | User được đổi thành lead trong T2 nhưng chỉ agent ở T1 | Không dùng role của T2 để lộ field ở T1 |
| RF33 | Field email có giá trị null thật | Representation đúng hợp đồng và không rò rỉ quyền |
| RF34 | Dữ liệu được cập nhật giữa check và export | Theo quy tắc snapshot/recheck đã phê duyệt |
| RF35 | Audit/tracing ghi response | Không chứa giá trị field nhạy cảm trái policy |
| RF36 | Error serialization/validation trả raw object | Không leak field ngoài response bình thường |

### Kiểm thử cấu trúc chính xác, không chỉ “có field đúng”

```ts
// Pseudocode kiểm thử projection của agent.
const body = await authorizedAgentReadTicket("TK-42");

expect(Object.keys(body).sort()).toEqual(
  ["description", "id", "status", "subject"].sort()
);
expect(body).not.toHaveProperty("customerEmail");
expect(body).not.toHaveProperty("internalNotes");
expect(body).not.toHaveProperty("riskScore");
expect(body).not.toHaveProperty("costToServe");
expect(body).not.toHaveProperty("auditTrail");
```

Ở test tích hợp, cần kiểm tra **serialized response bytes** để bắt cả serializer hoặc middleware thêm field sau projector. Với dữ liệu bảo vệ cao, có thể đặt giá trị sentinel dễ nhận biết trong những field bị cấm rồi khẳng định chúng **không xuất hiện ở bất kỳ đâu** trong response, header, file hoặc log phù hợp của lần thử.

### Bất biến bảo mật

```text
Object-level decision cuối != PERMIT
  => Không trả bất kỳ field nào thuộc object bảo vệ.

Field không thuộc allowed set của subject/action/object/context
  => Không có mặt trong response được công bố.

Thêm field mới vào entity mà chưa cập nhật policy/DTO
  => Không tự tạo field mới trong response.

Role hoặc MFA của subject thay đổi
  => Response/cache không được tiếp tục tiết lộ field cũ trái quyền.

REST/GraphQL/export/event cùng truy cập một dữ liệu
  => Không được có đường phụ phát tán field trái policy.
```

## 23. Bài tập thực hành: API hóa đơn đa tenant

Một hệ thống tài chính có tenant `A`, `B`. Các vai trò `employee`, `finance_approver`, `finance_auditor`. Hóa đơn:

```text
Invoice {
  id, tenantId, createdBy, status, amountMinorUnits,
  vendorName, vendorBankAccount, internalRiskFlags,
  approvalComments, auditEvents, version
}
```

Yêu cầu nghiệp vụ:

1. Employee được xem hóa đơn **do mình tạo** trong tenant, chỉ gồm `id`, `status`, `amountMinorUnits`, `vendorName`.
2. Finance approver được xem hóa đơn `submitted` trong tenant, thêm `approvalComments`, nhưng chỉ được thấy `vendorBankAccount` khi MFA hợp lệ và có nhu cầu duyệt được policy cho phép.
3. Finance auditor được xem dữ liệu kiểm toán đã tối giản, không được mặc nhiên biết tài khoản ngân hàng hoặc cờ rủi ro nội bộ.
4. Hóa đơn `voided` không được trả qua API thường; nếu có tra cứu lịch sử phải dùng endpoint/policy riêng.
5. Danh sách, tìm kiếm, CSV, PDF và GraphQL tuân thủ quyền object/field tương đương, trong khi export hàng loạt cần permission bổ sung.

**Nhiệm vụ:**

1. Lập **field catalog** và ma trận `role × object-state × field × MFA`.
2. Viết điều kiện `canReadInvoice` bao gồm ownership, tenant, status và membership.
3. Viết hàm `projectInvoice` trả DTO bằng allowlist; không dùng object spread.
4. Phân biệt việc **omitted field**, **null field**, **masked field** và computed field theo hợp đồng API.
5. Thiết kế truy vấn DB cho employee chỉ đọc các cột được phép; giải thích vì sao SQL projection chưa đủ thay authorization.
6. Liệt kê các field từ `vendor` relation cần chính sách riêng, kể cả nested địa chỉ và ngân hàng.
7. Thiết kế cách chặn filter/sort theo `vendorBankAccount` nếu user không được phép biết.
8. Kiểm tra cache dùng chung, `ETag`/`304`, export, signed URL và webhook có thể làm lộ dữ liệu thế nào.
9. Đề xuất audit event **không chứa giá trị bí mật** và quy trình review khi thêm field `taxIdentifier`.
10. Viết ít nhất 12 test gồm: chéo tenant, sai owner, thiếu MFA, field mới, nested, GraphQL fragment, CSV, response cache stale và PIP timeout.

**Gợi ý đối chiếu:** có quyền đọc hóa đơn không đồng nghĩa được biết `vendorBankAccount`; `finance_approver@A` không có quyền trên hóa đơn `B`; truy cập qua `GET`, GraphQL hoặc CSV đều phải bảo vệ dữ liệu. Không chỉ test `amountMinorUnits` có xuất đúng, mà phải kiểm tra **`vendorBankAccount` không xuất ở những tình huống bị cấm**.

## 24. Checklist triển khai Response field filtering

- [ ] Xác thực session và tenant trước khi lấy thông tin cần bảo vệ.
- [ ] Có object-level `PERMIT` cuối hợp lệ trước khi tạo bất kỳ response nào cho object.
- [ ] Có field catalog với owner, mức nhạy cảm, purpose, role/permission và context cần thiết.
- [ ] **Response DTO dùng explicit allowlist**, không trả entity/ORM model nguyên dạng.
- [ ] Field mới mặc định không xuất, cho tới khi policy và contract được review.
- [ ] Field-level policy được thực thi tại server, không dựa vào UI hoặc CSS.
- [ ] Đọc object, nested relation, attachment và derived field đều có scope/ACL thích hợp.
- [ ] `null`, omit và masked value có ngữ nghĩa được mô tả rõ trong API contract.
- [ ] Không nhận `fields=*` hoặc GraphQL selection set như bằng chứng có quyền.
- [ ] List/search/count/filter/sort không làm lộ object hoặc field trái quyền qua metadata.
- [ ] CSV/PDF/Excel/export/webhook/WebSocket/GraphQL/API cũ dùng policy tương đương.
- [ ] Cache private/no-store hoặc được phân vùng đúng subject, tenant, resource, field set và policy/context.
- [ ] Phản hồi `304`, ETag và signed URL không kéo dài hoặc mở rộng quyền cũ.
- [ ] Khi policy/PIP/serializer lỗi, **không fallback trả raw object**.
- [ ] Audit ghi decision, policy version và field names cần thiết, không ghi giá trị nhạy cảm.
- [ ] Test kiểm tra sự **vắng mặt của field cấm trong bytes trả về**, kèm nested, derived, lỗi và side effects.

## 25. Ghi nhớ

**Response field filtering là lớp thực thi field-level authorization ngay tại ranh giới dữ liệu đi ra khỏi backend.** Sau khi xác minh subject và quyền đọc **object cụ thể** trong đúng tenant, hệ thống chỉ tạo và trả **những field được chính sách cho phép** theo role, action, resource state, ACL và context như MFA. **Allowlist tường minh**, DTO riêng, kiểm soát nested/derived data và chính sách đồng nhất cho REST, GraphQL, list, export, event và cache giúp ngăn rò rỉ qua các đường phụ. Khi thiếu dữ liệu quyền hoặc policy lỗi, **không có `PERMIT` hợp lệ thì không công bố dữ liệu**. Điều cần chứng minh bằng kiểm thử không chỉ là “người dùng xem được field hợp lệ”, mà còn là **không có field trái quyền nào xuất hiện trong phản hồi thực tế**.
