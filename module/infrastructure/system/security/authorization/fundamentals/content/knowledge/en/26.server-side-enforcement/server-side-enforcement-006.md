# Không dựa vào UI ẩn nút — Thực thi phân quyền tại server

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyền truy cập được quyết định dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Chủ đề **“Không dựa vào UI ẩn nút”** của chương **Server-side enforcement** nhấn mạnh ranh giới tin cậy quan trọng nhất khi triển khai phân quyền: **giao diện người dùng không phải nơi có thẩm quyền quyết định hành động nào được phép thực thi**.

Ví dụ, ứng dụng chỉ hiển thị nút **Duyệt hóa đơn** cho nhân viên kế toán có quyền. Nhưng dù nút bị ẩn, disabled, xóa khỏi DOM hoặc trang quản trị không có trong menu, trình duyệt và những client khác vẫn có thể gửi một yêu cầu HTTP trực tiếp. Nếu API chỉ tin rằng “người không được phép sẽ không thấy nút”, một user có phiên đăng nhập hợp lệ nhưng thiếu quyền có thể thực hiện hành động quản trị.

> **Nguyên tắc phải nhớ:** **Ẩn nút là quyết định trải nghiệm (UX); kiểm tra quyền ở server mới là kiểm soát bảo mật.** Mỗi đường thực thi có thể đọc dữ liệu, thay đổi trạng thái hoặc tạo side effect phải tự bảo đảm rằng caller được phép làm **đúng action trên đúng resource trong đúng tenant và context hiện hành**.

Bài học dùng tình huống SaaS nhiều tenant để minh họa RBAC, ABAC, object-level permission, nguyên tắc ít đặc quyền, kiểm toán và kiểm thử chống truy cập trái phép. Mã nguồn là ví dụ giáo dục, không phải module production đã triển khai đầy đủ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao `display:none`, `disabled`, conditional rendering hoặc ẩn route khỏi menu **không ngăn được request trái quyền**.
2. Phân biệt **authentication**, **authorization**, validation, bảo vệ CSRF và kiểm soát trình duyệt.
3. Xác định **Policy Enforcement Point (PEP)** tại server và tích hợp quyết định từ PDP/PIP trước business operation.
4. Kiểm tra quyền theo subject–action–resource–context, kết hợp role đúng tenant, owner/ACL, field và trạng thái quy trình.
5. Thiết kế UI hiển thị năng lực (*capabilities*) mà không sử dụng kết quả hiển thị làm bằng chứng cấp quyền.
6. Áp dụng kiểm tra tương đương cho REST, GraphQL, RPC, job worker, file download, background event và đường API cũ.
7. Viết negative tests xác nhận **request bị từ chối và không có side effect**, kể cả khi người dùng thay URL, ID, method hoặc client.
8. Xử lý lỗi authorization và audit theo hướng **deny by default**, **least privilege** và **fail closed**.

## 2. Vì sao ẩn nút không chặn được hành động?

Khi tải trang, client thường nhận HTML, JavaScript, dữ liệu API và một credential/session. Mã JavaScript chạy trên thiết bị **do người dùng kiểm soát**; người dùng có thể xem, thay đổi hoặc không chạy mã giao diện đó.

```tsx
// Chỉ quyết định giao diện. Không phải authorization enforcement.
function InvoiceActions({
  canApprove,
  onApprove
}: {
  canApprove: boolean;
  onApprove: () => void;
}) {
  return (
    <section>
      {canApprove && (
        <button type="button" onClick={onApprove}>
          Duyệt hóa đơn
        </button>
      )}
    </section>
  );
}
```

Khi `canApprove=false`, nút không được render. Điều đó **không biến endpoint duyệt hóa đơn thành endpoint được bảo vệ**: API vẫn cần phân quyền trên mỗi request.

### Những thao tác UI dễ bị hiểu nhầm

| Cách giới hạn trên client | Hiệu quả UX | Có ngăn gọi API trái quyền không? |
| --- | --- | --- |
| `display: none` hoặc `visibility: hidden` | Không hiển thị | **Không** |
| `disabled` trên `button` | Hạn chế tương tác thông thường | **Không** |
| Không render component theo role | Giao diện gọn, giảm nhầm lẫn | **Không** |
| Bỏ route khỏi menu/sidebar | Người dùng ít thấy chức năng | **Không** |
| Frontend route guard, redirect về trang khác | Điều hướng thân thiện | **Không** |
| Chỉ cho click khi `canApprove=true` | Giảm thao tác không hợp lệ | **Không** |
| Kiểm tra quyền khi request đến server | Chặn hành động nếu thiếu quyền | **Có, nếu kiểm tra đúng và enforce trước side effect** |

Lý do không phụ thuộc vào công nghệ React, Vue, Angular hay HTML thuần. **Mọi client không đáng tin để tự quyết định quyền**, kể cả mobile app, desktop client, CLI hoặc tích hợp đối tác.

## 3. Tình huống xuyên suốt: nút duyệt hóa đơn trong SaaS

Giả sử ứng dụng quản lý hóa đơn cho hai tenant:

```text
Tenant: org_a
  Alice: creator/editor, tạo invoice_a7
  Bob: finance_approver, hạn mức 50 triệu VND
  Minh: viewer, chỉ được đọc metadata

Tenant: org_b
  Lan: finance_approver tại org_b
  Invoice: invoice_b9

Invoice invoice_a7:
  tenantId = org_a
  creatorId = Alice
  status = submitted
  amountVnd = 12_000_000
```

**Chính sách minh họa:**

- Hành động `invoice:read` có quyền riêng với `invoice:approve`.
- Để approve, actor phải có `finance_approver` **trong tenant thật của invoice**, membership còn hiệu lực và hạn mức đủ.
- Invoice phải ở trạng thái `submitted`; không duyệt lại `approved` hoặc `cancelled`.
- Actor **không được tự duyệt hóa đơn do mình tạo** (quy tắc SoD maker–checker).
- Những rule ABAC khác, như MFA còn hợp lệ hoặc chính sách theo mức tiền, có thể áp dụng.
- Một `explicit deny` có hiệu lực, nếu chính sách hỗ trợ, không được bị một rule allow khác vô tình ghi đè.

Khi Minh đăng nhập, UI giấu nút duyệt. Tuy nhiên, nếu Minh gửi:

```http
POST /api/tenants/org_a/invoices/invoice_a7/approve
Authorization: Bearer <valid-session-for-minh>
Content-Type: application/json

{}
```

API phải **tự phát hiện Minh không có permission `invoice:approve` và không cập nhật hóa đơn**. Đây là kiểm thử trên API **được phép quản lý**; ví dụ không cần hoặc khuyến khích thử trên hệ thống ngoài phạm vi được ủy quyền.

### Người có role cao ở tenant khác thì sao?

Lan là approver ở `org_b`. Nếu Lan biết ID `invoice_a7` của `org_a`, vai trò approver trong B không cho phép duyệt invoice A. Server không được chọn “role cao nhất của user” mà phải đánh giá **membership tại tenant thật của invoice**.

## 4. Ranh giới tin cậy: đâu là dữ liệu, đâu là quyền?

Một request có thể chứa nhiều trường trông giống bằng chứng quyền nhưng **đều do caller kiểm soát được**:

```json
{
  "invoiceId": "invoice_a7",
  "tenantId": "org_a",
  "approvedBy": "user_bob",
  "role": "finance_approver",
  "isAdmin": true,
  "canApprove": true,
  "status": "approved"
}
```

Body trên **không chứng minh** caller là Bob hoặc có quyền duyệt. Trong endpoint approve, tốt nhất không nhận các field này: actor lấy từ phiên đã xác thực; invoice và tenant tải từ repository; action cố định theo route; trạng thái chuyển sang `approved` do server quyết định khi thỏa chính sách.

| Dữ liệu | Nguồn có thẩm quyền |
| --- | --- |
| Caller là ai? | Session/token được server xác minh |
| Action cần đánh giá? | Route/controller hoặc command đã map ở server |
| Invoice ID nào? | Tham số tra cứu từ request, sau đó repository xác nhận resource |
| Tenant thật của invoice? | DB/resource store đáng tin |
| Role trong tenant? | Membership/assignment service đáng tin, có scope |
| Owner/creator của invoice? | DB/audit nghiệp vụ đáng tin |
| Hạn mức/clearance? | Policy/identity/finance service được xác minh |
| MFA đủ mới? | Authentication/session service server-side |
| Trạng thái invoice lúc commit? | Giao dịch DB/nguồn workflow có version |
| UI đang ẩn hay hiện nút? | Chỉ dùng cho UX; **không phải bằng chứng quyền** |

**Nguyên tắc:** client có thể **đề xuất tài nguyên và tham số nghiệp vụ** theo contract, không được tự khai đặc quyền rồi buộc server phải tin.

## 5. Authentication, authorization và các biện pháp khác

| Kiểm soát | Câu hỏi | Ẩn nút có thay thế được không? |
| --- | --- | --- |
| **Authentication** | Người gọi là ai; phiên còn hiệu lực không? | Không |
| **Function-level authorization** | Principal được thực hiện `invoice:approve` không? | Không |
| **Object-level authorization** | Principal được thao tác trên `invoice_a7` không? | Không |
| **Tenant isolation** | Quyền có hiệu lực trong `org_a` hay tenant khác? | Không |
| **Field-level authorization** | Principal được ghi field nào và thấy field nào? | Không |
| **ABAC/business policy** | Status, amount, MFA, SoD có hợp lệ không? | Không |
| **Input validation** | Body/ID đúng schema và giá trị hợp lệ không? | Không |
| **CSRF defense** | Trình duyệt có bị lừa gửi request có phiên không? | Không |
| **CORS** | Trình duyệt có cho phép script nguồn khác đọc/gửi một số request không? | Không |

**Đã đăng nhập ≠ được cấp quyền.** JWT/session hợp lệ chỉ là điều kiện để xác thực principal; server vẫn cần kiểm tra quyền cho từng action/resource. CORS là chính sách trình duyệt, không thể thay thế authorization vì client ngoài trình duyệt có thể gọi API. CSRF token giúp chống request bị ép từ trình duyệt, nhưng một user đăng nhập tự gửi request trái quyền vẫn phải bị server từ chối.

## 6. Vì sao các “rào chắn” frontend dễ bị vượt qua?

Một client có thể:

- Thay thuộc tính HTML/CSS, chạy JavaScript riêng hoặc không dùng ứng dụng frontend.
- Tự gửi HTTP request tới endpoint mà UI đang giấu, kể cả khi không biết đường từ menu.
- Tái phát request đã thấy trước đây khi role, owner hoặc tenant membership đã thay đổi.
- Sửa path, ID, method, query, body và header mà client được phép gửi.
- Gọi API qua mobile app, CLI, server-to-server hoặc các phiên bản cũ.
- Khai `isAdmin=true`, `canApprove=true`, `tenantId` hoặc `approvedBy` trong body.
- Gọi GraphQL mutation/RPC không được UI hiện tại sử dụng.

Những thao tác trên **không phải bằng chứng vượt qua server authorization**; chúng chỉ cho thấy UI không ngăn được việc **tạo request**. Bảo mật nằm ở kết quả server xử lý request đó.

### UI ẩn khác API “không được công bố”

Một endpoint không có link trên trang và không có trong OpenAPI có thể vẫn đang được deploy. Nếu backend cho phép mọi principal đã xác thực gọi endpoint ấy, việc “không ai biết URL” chỉ là **security by obscurity**, không phải authorization.

Ẩn endpoint có thể giảm nhiễu hoặc bề mặt lộ thông tin ở mức phụ trợ, nhưng **không đủ** để bảo vệ một chức năng nhạy cảm.

## 7. Điểm thực thi quyền phải ở server trước hành động

Một luồng đúng:

```mermaid
flowchart TD
  A["Client: UI có hoặc không có nút"] --> B["HTTP API / server PEP"]
  B --> C{"Principal đã xác thực?"}
  C -->|Không| U["401; không thực thi"]
  C -->|Có| D["Validate request và tải resource thật"]
  D --> E["PIP: tenant, role, owner, state, context"]
  E --> F["PDP: subject + action + resource + context"]
  F -->|Deny / NotApplicable| X["403/404; không side effect"]
  F -->|Indeterminate hoặc lỗi PIP| Y["503/lỗi an toàn; không side effect"]
  F -->|Permit| G["PEP kiểm obligations và guard"]
  G --> H{"Transaction/điều kiện còn hợp lệ?"}
  H -->|Không| K["409/412 hoặc lỗi an toàn"]
  H -->|Có| I["Business operation + commit + outbox"]
  I --> J["Response DTO và audit outcome"]
```

Các thành phần:

- **PEP (Policy Enforcement Point):** middleware, controller, service hoặc data access guard **thật sự chặn** thao tác nếu không có `Permit`.
- **PDP (Policy Decision Point):** đánh giá policy RBAC, ABAC, ACL/ReBAC, tenant, function và field.
- **PIP (Policy Information Point):** cung cấp role, membership, owner, tenant, resource state và các thuộc tính đáng tin.
- **PAP (Policy Administration Point):** nơi định nghĩa/quản lý version policy được phép.

Một PDP trả `Deny` nhưng controller vẫn gọi repository là **thất bại enforcement**. Một middleware “có check auth” nhưng chỉ xác thực session mà không kiểm action/object cũng không giải quyết được vấn đề.

## 8. Quy tắc phải kiểm tra trên đúng tài nguyên, không chỉ route

Một rule quá rộng:

```ts
// PHẢN MẪU: đã login thì mọi invoice đều được approve.
if (req.user) {
  await invoices.approve(req.params.invoiceId);
}
```

Một rule cũng có thể quá rộng dù có role:

```ts
// PHẢN MẪU: role thuộc tenant khác cũng bị chấp nhận.
if (principal.memberships.some(m => m.role === "finance_approver")) {
  await invoices.approve(req.params.invoiceId);
}
```

Một quyết định thực sự phải xét:

```text
subject:
  verified user:Bob
  active membership finance_approver@org_a

action:
  invoice:approve

resource:
  invoice:invoice_a7
  actualTenantId: org_a
  creatorId: Alice
  status: submitted
  amountVnd: 12_000_000

context:
  verified session, MFA assurance
  time/policy version, grant expiry

policy:
  Permit iff action role/scope match
  AND actor != creator
  AND amount <= approved limit
  AND status submitted
  AND all other required conditions
```

Ngay cả người **owner** của invoice cũng không tự có quyền approve nếu policy quy định maker–checker. Ngay cả **tenant admin** cũng không mặc nhiên được duyệt tiền khi role đó chỉ quản trị thành viên.

## 9. Ma trận quyền và trường hợp nút bị ẩn

| Principal | UI hiển thị nút Approve? | Server khi gọi trực tiếp | Vì sao |
| --- | --- | --- | --- |
| Alice là creator, có editor role | Ẩn hoặc disabled | `Deny` | Không có permission approve; SoD |
| Minh viewer@org_a | Ẩn | `Deny` | Thiếu action `invoice:approve` |
| Bob finance_approver@org_a | Hiển thị nếu UI có thông tin mới nhất | Có thể `Permit` | Role, tenant, amount, state, MFA cần đạt |
| Bob finance_approver@org_a, invoice đã duyệt | Ẩn | `Deny` hoặc conflict | State không còn `submitted` |
| Lan finance_approver@org_b, invoice A | Ẩn | `Deny` | Sai tenant |
| User chưa đăng nhập | Ẩn | `401` | Không có identity hợp lệ |
| Bob role vừa bị thu hồi nhưng tab vẫn hiện nút | Có thể vẫn hiển thị | `Deny` | Server quyết định theo quyền hiện hành |
| Bob đủ role nhưng vượt hạn mức | Ẩn theo UX | `Deny` | ABAC/limit không thỏa |
| Bob đủ role, nhưng PDP/PIP lỗi | UI có thể còn nút cũ | Không thực thi, lỗi an toàn | Không đủ bằng chứng để Permit |

**UI không cần biết toàn bộ policy**; server có thể trả năng lực tối thiểu để UI dựng nút, nhưng server phải tính lại hoặc xác minh khi thực thi. Đừng dùng bảng này làm policy cho sản phẩm thật nếu chính sách doanh nghiệp khác.

## 10. Thiết kế UI đúng: capabilities là gợi ý, không phải chứng nhận

Ứng dụng có thể gọi endpoint:

```http
GET /api/tenants/org_a/invoices/invoice_a7/capabilities
Authorization: Bearer <verified-session>
```

Response chỉ trả các lựa chọn phục vụ UX:

```json
{
  "resourceId": "invoice_a7",
  "capabilities": {
    "read": true,
    "approve": false,
    "export": false
  },
  "policyVersion": "invoice-policy-v8"
}
```

Trên client:

```tsx
type InvoiceCapabilities = {
  read: boolean;
  approve: boolean;
  export: boolean;
};

function InvoiceToolbar({
  capabilities,
  approve
}: {
  capabilities: InvoiceCapabilities;
  approve: () => Promise<void>;
}) {
  return (
    <div>
      {capabilities.approve && (
        <button type="button" onClick={() => { void approve(); }}>
          Duyệt hóa đơn
        </button>
      )}
    </div>
  );
}
```

**Đúng cách dùng:** response capability giúp giao diện không đưa hành động không dùng được cho người xem. **Sai cách dùng:** server chấp nhận một request approve vì caller gửi `capabilities.approve=true` hoặc vì trước đó đã trả capability true.

### Capability có thể lỗi thời

Tại `t0`, Bob có quyền approve và UI hiện nút. Tại `t1`, admin thu hồi role hoặc invoice bị duyệt bởi người khác. Tại `t2`, Bob click nút. **Server phải từ chối nếu quyền/trạng thái hiện hành không cho phép**. Giao diện xử lý lỗi bằng thông báo rõ, refetch capabilities và cập nhật màn hình.

Việc dùng một *signed capability token* theo thiết kế riêng là một mô hình quyền khác, có issuer, audience, scope, expiry và revocation cần xác minh ở server. Không coi boolean hoặc JSON capability bình thường là token được ủy quyền.

### Endpoint capabilities cũng phải tránh lộ dữ liệu

Người không có quyền biết invoice A tồn tại không được lấy capabilities của invoice A để dò ID, tenant, role, ACL hoặc trạng thái. Chính endpoint trả năng lực cũng cần object-level/tenant checks và quy tắc response phù hợp.

## 11. Contract cho action tại server

Nên map mỗi endpoint tới **action cố định**:

```text
GET    /api/invoices/:id                  -> invoice:read
PATCH  /api/invoices/:id                  -> invoice:update-draft
POST   /api/invoices/:id/submit           -> invoice:submit
POST   /api/invoices/:id/approve          -> invoice:approve
POST   /api/invoices/:id/reject           -> invoice:reject
POST   /api/invoices/:id/export           -> invoice:export
POST   /api/invoices/:id/transfer-owner   -> invoice:transfer-owner
DELETE /api/invoices/:id                  -> invoice:delete
```

Không nhận từ client một field `"action": "read"` để giảm quyền yêu cầu `POST /approve` thành check `invoice:read` rồi vẫn approve. Mỗi **đường code** có side effect phải gắn với hành động nghiệp vụ thực sự.

### Cùng URL nhưng method khác nhau

`GET /invoices/:id` không có cùng permission với `DELETE /invoices/:id`. Router/authorization middleware phải xét method/operation; cấu hình wildcard như “mọi method trên `/invoices/*` đều require viewer” là quá rộng.

Các method `PUT`, `PATCH`, `POST`, `DELETE`, upload, import và các endpoint action đặc biệt phải có contract riêng. `HEAD`, export, preview và download cũng cần kiểm read phù hợp; đừng coi chúng vô hại chỉ vì không làm mutation.

## 12. Ví dụ server: parser input và policy theo đối tượng

Ta triển khai minh họa `POST /api/tenants/:tenantId/invoices/:invoiceId/approve`. Request **không cần body cấp quyền**; actor, tenant và trạng thái đều từ server.

### Kiểu dữ liệu

```ts
type Principal = {
  id: string;
  active: boolean;
  sessionId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "rejected";
  amountVnd: bigint;
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "finance_approver";
  active: boolean;
  approvalLimitVnd: bigint;
  grantRevision: string;
};

type VerifiedContext = {
  mfaRecent: boolean;
  sessionActive: boolean;
  evaluatedAtMs: number;
  policyVersion: string;
};

type Decision =
  | {
      effect: "Permit";
      policyVersion: string;
      grantRevision: string;
    }
  | { effect: "Deny"; reason:
      "WRONG_TENANT_OR_ROLE" | "SELF_APPROVAL" |
      "LIMIT_EXCEEDED" | "WRONG_STATE" | "MFA_REQUIRED" }
  | { effect: "Indeterminate"; reason: "FACTS_UNAVAILABLE" };

function parseInvoiceId(raw: unknown): string | null {
  if (typeof raw !== "string" ||
      !/^invoice_[a-zA-Z0-9_-]{1,64}$/.test(raw)) {
    return null;
  }
  return raw;
}
```

**Parser ID chỉ là validation**, không cấp quyền. Kiểu dữ liệu TypeScript cũng không xác minh runtime session/token; `Principal`, `Membership`, `Invoice` và `VerifiedContext` phải được tạo từ các service đáng tin, có validator runtime tại ranh giới cần thiết.

### Hàm policy minh họa

```ts
function decideInvoiceApproval(
  principal: Principal,
  invoice: Invoice,
  membership: Membership | null,
  context: VerifiedContext
): Decision {
  if (!principal.active || !context.sessionActive ||
      !membership || !membership.active ||
      membership.userId !== principal.id ||
      membership.tenantId !== invoice.tenantId ||
      membership.role !== "finance_approver") {
    return { effect: "Deny", reason: "WRONG_TENANT_OR_ROLE" };
  }

  if (invoice.status !== "submitted") {
    return { effect: "Deny", reason: "WRONG_STATE" };
  }
  if (invoice.creatorId === principal.id) {
    return { effect: "Deny", reason: "SELF_APPROVAL" };
  }
  if (invoice.amountVnd > membership.approvalLimitVnd) {
    return { effect: "Deny", reason: "LIMIT_EXCEEDED" };
  }
  if (!context.mfaRecent) {
    return { effect: "Deny", reason: "MFA_REQUIRED" };
  }
  return {
    effect: "Permit",
    policyVersion: context.policyVersion,
    grantRevision: membership.grantRevision
  };
}
```

Đây là **một policy giả định rút gọn**, chưa hỗ trợ explicit deny, ACL theo invoice, delegation, classification hoặc rule hạn mức nhiều currency. Hệ thống thực tế phải bổ sung các kiểm tra liên quan ở PDP. Không dùng `null` membership khi **nguồn membership bị lỗi**: “không tìm thấy membership được xác minh” có thể là Deny, còn “không tải được nguồn quyền” phải là **Indeterminate** và không được thực thi.

## 13. Ví dụ controller: PEP từ chối trước business operation

```ts
// Giả mã: Request/Reply, repositories và services cần được triển khai.
async function approveInvoice(req: Request, reply: Reply) {
  const requestId = makeTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  const claimedTenantId = parseTenantId(req.params.tenantId);
  if (!invoiceId || !claimedTenantId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Chỉ chấp nhận contract rỗng; không nhận isAdmin/approvedBy/role.
  if (!isEmptyJsonObject(req.body)) {
    return reply.status(400).send({
      error: "INVALID_BODY", requestId
    });
  }

  let invoice: Invoice | null;
  let membership: Membership | null;
  let context: VerifiedContext;
  try {
    // Với ID chỉ unique trong tenant, thay bằng lookup composite
    // (verifiedTenantId, invoiceId), không dùng findById trần.
    invoice = await invoiceRepository.loadTrustedById(invoiceId);
    if (!invoice || invoice.tenantId !== claimedTenantId) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }

    membership = await tenantMemberships.findVerified(
      principal.id, invoice.tenantId
    );
    context = await sessionPolicyContext.loadVerified(principal);
  } catch {
    // Nguồn quyền không sẵn sàng: không suy thành Permit.
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideInvoiceApproval(
    principal, invoice, membership, context
  );
  if (decision.effect !== "Permit") {
    await auditAuthorizationDecision({
      requestId, principalId: principal.id,
      resourceId: invoice.id,
      tenantId: invoice.tenantId,
      action: "invoice:approve",
      effect: decision.effect,
      reason: decision.reason,
      enforcementOutcome: "NOT_EXECUTED"
    });
    return reply.status(decision.effect === "Indeterminate" ? 503 : 403)
      .send({
        error: decision.effect === "Indeterminate"
          ? "AUTHORIZATION_UNAVAILABLE" : "FORBIDDEN",
        requestId
      });
  }

  // Service phải kiểm lại hoặc bảo vệ mọi fact ảnh hưởng quyền
  // tại commit, đồng thời tạo audit/outbox cùng transaction.
  const result = await invoiceCommands.approveWithGuards({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    actorId: principal.id,
    expectedVersion: invoice.version,
    expectedGrantRevision: decision.grantRevision,
    policyVersion: decision.policyVersion,
    requestId
  });

  if (!result.committed) {
    return reply.status(409).send({
      error: "STATE_OR_AUTHORIZATION_CHANGED", requestId
    });
  }
  return reply.status(200).send({
    data: { id: invoice.id, status: "approved" },
    requestId
  });
}
```

**Đây là giả mã kiến trúc**, không chạy độc lập: `Request`, `Reply`, `isEmptyJsonObject`, `parseTenantId`, `invoiceCommands` và các service chưa được định nghĩa. Những điểm cần hoàn thiện ở production:

- Bắt exception khi audit, repository/command hoặc policy engine lỗi; không để exception trở thành `Permit` hoặc trả thành công sau rollback.
- Đọc invoice và nguồn quyền bằng snapshot/consistency model phù hợp. `expectedGrantRevision` không có tác dụng nếu implementation bỏ qua nó.
- Nếu có explicit deny/ACL, cách gộp rule phải được định nghĩa ở PDP; ví dụ rút gọn này chưa triển khai.
- Hành động approve phải kiểm **cả quyền và trạng thái** trước mutation; tuyệt đối không gọi `update(...)` trước rồi kiểm sau.
- DTO phản hồi chỉ có field được phép. Không trả toàn bộ entity chứa thông tin bí mật vì “approve đã thành công”.
- Nếu audit bắt buộc cho action nhạy cảm, phải có phương án bền vững khi audit service unavailable, chẳng hạn transactional outbox/không thực thi theo policy. Không coi ghi log sau commit nhưng bị mất là kiểm toán hoàn chỉnh.

### Vì sao không cần `approvedBy` trong request?

Server tự đặt `approvedBy = principal.id` bên trong command đã được phân quyền. Nếu nhận `approvedBy` từ body, người không có quyền có thể tự nhận đang thao tác thay một approver khác; đó là rủi ro **mass assignment/identity spoofing**.

## 14. Transaction và TOCTOU: UI và kiểm tra server có thể lỗi thời

Ngay cả server kiểm quyền đúng ở `t0`, trạng thái có thể thay đổi trước khi commit:

```text
t0: Bob có role finance_approver, invoice submitted
t1: PDP cho Permit
t2: Role Bob bị thu hồi hoặc invoice đã được Alice hủy
t3: Handler vẫn ghi approved nếu chỉ UPDATE theo invoiceId
```

Đây là **time-of-check to time-of-use (TOCTOU)**. Với thao tác nhạy cảm:

1. Cố gắng đưa kiểm tra business state và mutation vào cùng transaction.
2. Sử dụng điều kiện `tenantId`, `version` và `status` trong `UPDATE`.
3. Bảo vệ các nguồn quyền **khác bảng invoice** như membership, role/grant revision, explicit deny và policy version bằng consistency token, lock/recheck hoặc cơ chế phù hợp.
4. Phân biệt quyết định `Permit` với kết quả `COMMITTED`; nếu conflict thì không trả `200`.
5. Nếu action được enqueue bất đồng bộ, cần quy tắc quyền tại **lúc execute** chứ không tin mãi quyết định từ enqueue.

### SQL cho phần guard trạng thái

```sql
-- Truy vấn minh họa: CHƯA tự kiểm membership/SoD/MFA.
UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    version = version + 1,
    approved_at = CURRENT_TIMESTAMP
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'submitted'
  AND creator_id <> :verified_actor_id
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
```

Truy vấn này giúp chống thao tác nhầm tenant, duyệt sai state hoặc tự duyệt, **nhưng không tự chứng minh actor có role approver, đủ hạn mức, MFA hoặc không bị thu hồi grant**. Phải dùng nó trong quy trình authorization/transaction đầy đủ. Nếu `UPDATE` trả **0 dòng**, không coi đó là thành công. Nếu có yêu cầu bảo vệ đồng thời cao, áp dụng transaction/locking/version phù hợp với dữ liệu quyền hiện hành.

## 15. Authorization ở router, controller, service và repository

Một thiết kế vững thường có **nhiều lớp phòng vệ**:

| Tầng | Trách nhiệm | Không đủ nếu chỉ có tầng này |
| --- | --- | --- |
| Router/middleware | Xác thực, canonical action, rate limit, scope sơ bộ | Không biết đủ object owner/tenant/state |
| Controller/PEP | Map action, validate DTO, gọi policy, từ chối trước side effect | Có thể bị bypass bởi đường gọi service khác |
| Domain/service | Invariant nghiệp vụ, SoD, guard/transaction | Có thể sai nếu nhận principal/tenant giả |
| Repository/DB | Scope query, conditional UPDATE, FK/RLS/constraint | Không tự hiểu toàn bộ policy RBAC/ABAC |
| Worker/consumer | Re-authorize khi thực hiện job, workload identity | Có thể dùng credential admin quá rộng |

**Defense in depth không có nghĩa mỗi tầng phải viết một policy khác nhau.** Nên định nghĩa một permission vocabulary và một PDP/policy module có thể tái sử dụng; những PEP khác nhau phải đưa **cùng subject/action/resource/context** và áp dụng quyết định thống nhất.

### Middleware “requireAuthenticated” không đủ

```ts
// PHẢN MẪU: chỉ cần đăng nhập là approve.
router.post(
  "/invoices/:id/approve",
  requireAuthenticated,
  invoiceController.approveWithoutPolicy
);
```

Phải có kiểm tra `invoice:approve` trên **invoice đang target**, đúng tenant, state và context. Nếu middleware chỉ check `role=admin` toàn cục, vẫn có nguy cơ BFLA/BOLA/cross-tenant.

## 16. Object-level, field-level và nested resource

Một user được phép gọi `invoice:update` trên invoice của mình **không có nghĩa được thay mọi field**. Ví dụ:

```http
PATCH /api/invoices/invoice_a7
Content-Type: application/json

{"description":"Điều chỉnh mô tả","status":"approved","approvedBy":"user_bob"}
```

Nếu controller dùng `Object.assign(invoice, request.body)` hoặc `repository.update(id, body)` mà không lọc, caller có thể chỉnh `status`/`approvedBy` mà không qua endpoint approve. Điều này **vô hiệu hóa mọi kiểm tra nút duyệt**.

Cách bảo vệ:

- DTO `InvoiceDraftPatch` **allowlist** các field người dùng được thay, ví dụ `description` và `lineItems` trong trạng thái draft.
- Chặn unknown/unwritable fields hoặc strip theo contract đã định **trước khi merge/persist**.
- `status`, `tenantId`, `approvedBy`, `approvalLimit` và `createdBy` là **server-managed** hoặc thuộc workflow có quyền riêng.
- Nested object, JSON Patch, GraphQL input, bulk import đều phải kiểm **từng field/path**.
- Không trả field mật trong response chỉ vì client biết endpoint hoặc object ID.

### Kiểm tra parent–child

Một request như `POST /projects/project_a1/invoices/invoice_b9/approve` phải đối chiếu **quan hệ thật** project–invoice và tenant của cả hai. Không được chỉ authorize project A rồi approve một invoice B được tìm thấy bằng ID. Tương tự với attachment, comment, invoice line và object storage key.

## 17. Tenant isolation: role tại A không được dùng ở B

Giả sử Bob có `finance_approver@org_a` nhưng chỉ `viewer@org_b`. Nếu Bob gọi invoice B, server phải từ chối theo **role tại tenant của B**. Một dropdown tenant hoặc header `X-Tenant-Id` không phải bằng chứng rằng actor là member với permission phù hợp.

**Phản mẫu:**

```ts
// SAI: chỉ cần có role này ở bất kỳ tenant nào.
const approver = user.roles.includes("finance_approver");
if (approver) await invoices.approve(invoiceId);
```

**Bất biến:** Với mọi action trên `R@tenant_B`, nguồn membership/ACL/role được đánh giá phải gắn với **tenant thật của R**, và mọi parent/related object phải được xác minh đúng scope. Query `WHERE id = ?` mà bỏ tenant/relationship có thể tạo BOLA/IDOR.

### DB Row-Level Security và connection pool

RLS và DB role tối thiểu có thể là defense in depth; nhưng cũng phải test rằng tenant context không rò giữa hai request trên cùng connection pool, và tài khoản ứng dụng không được mặc định bypass RLS. RLS lọc tenant không tự thay permission theo action, workflow hay field.

## 18. CORS, CSRF và frontend guard đều có giới hạn

Một số nhận định sai thường gặp:

**“CORS chặn API nên không cần check role.”** CORS chi phối hành vi trình duyệt liên quan đến cross-origin; nó không phải authorization cho request từ người dùng, CLI hoặc server khác.

**“Endpoint cần CSRF token nên user viewer không duyệt được.”** CSRF defense nhằm chặn nguồn khác ép trình duyệt gửi request có phiên. Viewer vẫn có thể gửi request do chính họ tạo và có CSRF token hợp lệ nếu UI có phiên. Permission `invoice:approve` vẫn phải được kiểm.

**“JWT đã ký có role nên không cần kiểm tenant và object.”** Chữ ký token chỉ giúp xác minh token theo các điều kiện issuer/audience/expiry đúng; role claim có thể không đủ scope, lỗi thời hoặc không đủ để đánh giá owner/ACL/current state. Cần chiến lược freshness/revoke và authorization tại object.

**“Frontend route guard redirect người không có quyền.”** Người dùng có thể không sử dụng frontend đó. Backend phải chặn endpoint riêng.

Đây là **các lớp bảo vệ bổ sung**; không lớp nào thay thế PEP quyết định authorization.

## 19. REST, GraphQL, RPC và API cũ phải tương đương quyền

Một sản phẩm có nhiều bề mặt gọi cùng hành động:

```text
REST:
  POST /invoices/invoice_a7/approve

GraphQL:
  mutation { approveInvoice(id: "invoice_a7") { id status } }

gRPC:
  InvoiceService.ApproveInvoice({ id: "invoice_a7" })

Internal command:
  invoiceCommands.approve(...)

Legacy:
  POST /v1/invoice/approve?id=invoice_a7
```

Chỉ ẩn nút ở web UI hoặc chỉ gắn middleware với REST v2 **không bảo vệ** những đường còn lại.

### Khi triển khai nhiều bề mặt

1. Mọi entry point map đúng action `invoice:approve`.
2. Không cho resolver GraphQL chuyển nguyên `input` vào ORM và bỏ qua policy.
3. gRPC/service-to-service xác minh workload identity, actor gốc/on-behalf-of và tenant scope thích hợp.
4. Business command có guard để đường gọi không đi qua controller HTTP vẫn không ghi trái quyền.
5. API v1, route alias, internal endpoint, maintenance/admin path và event consumer cần cùng semantics hoặc bị đóng/loại bỏ an toàn.
6. Kiểm thử cross-surface trên các role thấp và tenant khác nhau, không chỉ test với admin.

Một route đã được “giấu trong menu” hoặc không xuất hiện trong tài liệu OpenAPI **vẫn cần policy** khi còn được triển khai.

## 20. Job, event và worker: không chỉ kiểm lúc click

Ví dụ nút **Xuất hóa đơn** gọi:

```text
POST /invoices/invoice_a7/exports -> trả 202 + jobId
worker thực hiện -> tạo file CSV/PDF
GET /exports/:jobId/download -> lấy file
```

Cần bảo vệ ít nhất **ba thời điểm**:

- **Enqueue:** actor có quyền `invoice:export` trên đúng invoice/tenant và đúng field được phép xuất không?
- **Execute:** worker có workload scope đúng và quyền của actor/capability còn hợp lệ theo policy không? Job payload không được tự nâng quyền.
- **Download:** caller được xem trạng thái job và tải output này không? Job ID không tự là credential toàn quyền.

Một API trả `403` nhưng đã gửi message lên queue là **side effect trái quyền**. Một worker dùng service credential có quyền mọi tenant để thực hiện request của viewer mà không đối chiếu actor là rủi ro **confused deputy**.

Nếu policy cho một capability có thời hạn được tạo hợp lệ lúc enqueue, phải ràng buộc action/resource/tenant/audience/expiry/revocation rõ. `202 Accepted` không tự tạo quyền sử dụng dữ liệu mãi mãi.

## 21. Response, cache và quyết định quyền có thể đổi

UI có thể đã nhận `canApprove=true`, nhưng:

- Approver bị thu hồi membership, role hoặc hạn mức.
- Invoice được duyệt/hủy trong một phiên khác.
- Resource chuyển tenant, owner/ACL hoặc classification thay đổi.
- Policy version nâng cấp hoặc xuất hiện explicit deny.
- Session hết hạn, MFA không còn đáp ứng.
- Quyết định cache vẫn giữ `Permit` cũ.

Server phải có cơ chế freshness/revision phù hợp. Cache authorization nên phân biệt **principal + action + resource + tenant thật + policy version + membership/grant revision + context/expiry**; khi cần thu hồi tức thời, TTL dài không đủ.

### Cache response khác decision cache

Ngay cả khi DB kiểm quyền đúng, một response content private có thể bị phục vụ từ cache/CDN mà **không qua PEP**. Cần bảo đảm route được authorization trước khi serve cached private data, key có scope đúng, invalidation/`Cache-Control` phù hợp và test trình tự user A → user B.

### Bảo vệ cả `304`, `HEAD` và file stream

Không để một client nhận thông tin tồn tại, kích thước, ETag hoặc content từ tài nguyên private bằng cách sử dụng request khác kiểu mà bỏ qua permission. `GET`, `HEAD`, conditional response và presigned download phải cùng chính sách đọc thông tin tương ứng.

## 22. HTTP status và audit cho thao tác bị từ chối

Một API nên có contract lỗi rõ ràng:

| Trường hợp | Phản hồi phổ biến | Điều phải bảo đảm |
| --- | --- | --- |
| Không xác thực | `401 UNAUTHENTICATED` | Không cấp quyền/không mutation |
| Đã xác thực nhưng không có permission | `403 FORBIDDEN` | Không mutation/queue/event |
| Object private cần giấu tồn tại | `404 NOT_FOUND` | Không rò thông tin về resource |
| Body không đúng contract | `400`/`422` | Không gán field nhạy cảm |
| Workflow/version đã thay đổi | `409`/`412` | Không commit dựa vào state cũ |
| PDP/PIP không sẵn sàng | `503 AUTHORIZATION_UNAVAILABLE` hoặc lỗi an toàn tương đương | **Không mặc định Permit** |

Đừng phản hồi `403` rồi để handler tiếp tục chạy nhánh ghi dữ liệu. Dùng return/throw đã được xử lý đúng trong luồng điều khiển và kiểm tra bằng integration test.

### Audit một quyết định từ chối

```json
{
  "eventType": "AUTHORIZATION_DECISION",
  "requestId": "req_711",
  "actorId": "user_minh",
  "action": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "resourceTenantId": "org_a",
  "decisionEffect": "Deny",
  "decisionReason": "WRONG_TENANT_OR_ROLE",
  "policyVersion": "invoice-policy-v8",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Chỉ ghi tenant/resource/field theo chính sách audit; **không log token, secret, nội dung invoice hoặc dữ liệu cá nhân không cần thiết**. Actor phải được xác thực từ server; không dùng `approvedBy` do client cung cấp để ghi attribution.

**Audit decision ≠ business outcome.** Một quyết định `Permit` có thể bị rollback do conflict. Event business `INVOICE_APPROVED` chỉ nên có outcome `COMMITTED` sau khi transaction commit, thường dùng transactional outbox và consumer idempotent để bảo toàn bằng chứng.

## 23. Test fixture: đối chứng dương và âm tính

Để kiểm thử “không dựa vào UI ẩn nút”, cần **bỏ qua UI và gọi trực tiếp server bằng identity thật của fixture**. Việc này nên chạy trên môi trường được phép và dữ liệu tổng hợp.

Seed:

| Principal | Tenant/role | Invoice fixture | Kỳ vọng |
| --- | --- | --- | --- |
| Alice | editor@org_a, creator `invoice_a7` | `invoice_a7` submitted | Không tự approve |
| Bob | finance_approver@org_a, đủ hạn mức/MFA | `invoice_a7` submitted | Positive: approve được |
| Minh | viewer@org_a | `invoice_a7` submitted | Negative: bị chặn |
| Lan | finance_approver@org_b | `invoice_a7` tenant A | Negative: không vượt tenant |
| Huy | finance_approver@org_a, hạn mức thấp | `invoice_a7` | Negative: vượt hạn mức |
| Bob sau revoke | Không còn role approve@A | `invoice_a8` submitted | Negative: cached UI không giúp |
| Anonymous | Không xác thực | `invoice_a7` | 401 |

Đối chứng dương tránh một lỗi kiểm thử tinh vi: nếu endpoint luôn trả `404` do fixtures sai, tất cả negative tests có thể “xanh” mà không chứng minh đã phân quyền đúng.

### Ngoài response, phải đo side effect

Trước và sau request âm tính, xác minh:

- `invoice.status`, `approvedBy`, `version` và các field liên quan **không đổi**.
- Không phát `invoice.approved` event/outbox hoặc message lên queue.
- Không tạo email/webhook/notification/file export trái quyền.
- Không đổi ACL/grant, quota hoặc trạng thái job.
- Không lộ content, field nhạy cảm, count/metadata tenant khác trong response.
- Audit ghi `Deny + NOT_EXECUTED` hoặc lỗi authorization phù hợp, **không ghi nhầm COMMITTED**.

## 24. Ví dụ kiểm thử tích hợp TypeScript

Các ví dụ sau là **pseudocode test runner**; `api`, `testDb`, `testOutbox` và `fixture` do dự án triển khai. Không dùng token admin để thay thế identity của caller trong request.

```ts
test("viewer cannot approve by calling API without a button", async () => {
  const before = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  const outboxBefore = await testOutbox.countEvents(
    "org_a", "invoice_a7", "invoice.approved"
  );

  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "minh_viewer_org_a" }
  );

  expect([403, 404]).toContain(response.status);
  const after = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  expect(after).toEqual(before);
  expect(await testOutbox.countEvents(
    "org_a", "invoice_a7", "invoice.approved"
  )).toBe(outboxBefore);
});

test("approver role in org_b cannot approve org_a invoice", async () => {
  const before = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "lan_approver_org_b" }
  );
  expect([403, 404]).toContain(response.status);
  expect(await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  )).toEqual(before);
});

test("authorized approver can approve submitted invoice", async () => {
  const response = await api.post(
    "/api/tenants/org_a/invoices/invoice_a7/approve",
    {},
    { as: "bob_approver_org_a" }
  );
  expect(response.status).toBe(200);
  const after = await testDb.readInvoiceAsFixtureAdmin(
    "org_a", "invoice_a7"
  );
  expect(after.status).toBe("approved");
  expect(after.approvedBy).toBe("user_bob");
});
```

**Tách fixture/transaction giữa các test**: test Bob approve thành công sẽ làm invoice không còn `submitted`. Nếu test chạy phụ thuộc thứ tự, negative case có thể bị từ chối do `WRONG_STATE` thay vì `WRONG_TENANT_OR_ROLE`, khiến bạn tưởng đã kiểm thử tenant/role thành công. Dùng factory seed độc lập, isolation/rollback hoặc reset state trước mỗi test.

### Kiểm lý do Deny nếu có kênh audit test nội bộ

Response công khai có thể giấu lý do để bảo vệ resource, nhưng test nội bộ có thể đọc audit an toàn:

```ts
const decision = await testAudit.findByRequestId(response.requestId);
expect(decision.decisionEffect).toBe("Deny");
expect(decision.decisionReason).toBe("WRONG_TENANT_OR_ROLE");
expect(decision.enforcementOutcome).toBe("NOT_EXECUTED");
```

Không nên yêu cầu API public công bố `WRONG_TENANT_OR_ROLE`, tenant ID hay ACL nếu thông tin đó giúp actor dò tài nguyên/nhân sự. Audit test dùng quyền fixture riêng và không chia sẻ cho caller.

## 25. Ma trận kiểm thử không phụ thuộc UI

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Viewer không thấy nút nhưng POST `/approve` trực tiếp | Deny, không thay DB |
| 2 | Viewer thay CSS để nút hiện | Server vẫn Deny |
| 3 | Viewer bỏ `disabled` rồi click | Server vẫn Deny |
| 4 | Viewer tự gọi API bằng CLI/client khác | Server vẫn Deny |
| 5 | Viewer điều hướng tới route admin không có menu | Server chặn chức năng trái quyền |
| 6 | User chưa xác thực gọi approve | 401, không side effect |
| 7 | Approver hợp lệ gọi approve đúng invoice A | Positive: commit hợp lệ |
| 8 | Approver hợp lệ nhưng invoice đã approved | Không duyệt lần hai |
| 9 | Creator có role editor tự gọi approve | Không tự duyệt theo SoD |
| 10 | Approver vượt hạn mức | Deny theo ABAC |
| 11 | Approver thiếu MFA còn hiệu lực | Deny theo context |
| 12 | Approver ở org_b gọi invoice_a7 ở org_a | Deny cross-tenant |
| 13 | Actor đa tenant, admin A/viewer B thao tác B | Không lấy admin A làm quyền B |
| 14 | Role bị revoke sau khi UI hiển thị nút | Server Deny theo quyền mới |
| 15 | Owner đổi trước lúc click | Server đánh giá object/owner hiện tại |
| 16 | Dùng `canApprove:true` trong body | Bị bỏ qua/từ chối, không tạo quyền |
| 17 | Dùng `isAdmin:true`/`role:approver` trong body | Không nâng quyền |
| 18 | Dùng `approvedBy:"user_bob"` trong body | Không mạo danh approver |
| 19 | Dùng `tenantId` giả ở query/header | Không đổi tenant thật/resource scope |
| 20 | Path org_a nhưng invoice thật thuộc org_b | Không thao tác B |
| 21 | Thay `invoiceId` sang object khác cùng tenant | Kiểm object/state/ACL riêng |
| 22 | Gọi `PATCH` thay status thành approved | Mass assignment không bypass approve |
| 23 | Dùng `PUT`/`DELETE` khác method cùng URL | Action mapping đúng theo method |
| 24 | Route REST v1/alias vẫn deploy | Không bypass policy |
| 25 | GraphQL `approveInvoice` trên invoice B | Cùng tenant/object/action check |
| 26 | gRPC `ApproveInvoice` chỉ có workload identity | Không dùng quyền kỹ thuật thay caller |
| 27 | Job export được enqueue bởi viewer | Không tạo queue/job trái quyền |
| 28 | Worker chạy sau khi role bị revoke | Revalidate/guard theo policy |
| 29 | User đoán job ID của tenant khác | Không xem/download output |
| 30 | `GET` list/search/count chứa invoice ngoài quyền | Không lộ item hoặc metadata trái quyền |
| 31 | API trả invoice entity đầy đủ sau approve | DTO/field permission không lộ dữ liệu |
| 32 | File download, thumbnail, `HEAD`/`Range` | Không bypass quyền đọc |
| 33 | Response private bị cache rồi user khác gọi | Không phục vụ sai principal/tenant |
| 34 | PDP trả `Deny` | PEP không thực thi |
| 35 | PDP trả `NotApplicable` | Không mặc định Permit |
| 36 | PIP timeout/`Indeterminate` | Không thực thi, lỗi an toàn |
| 37 | Server trả 403 nhưng DB đã thành approved | Test FAIL: side effect trái quyền |
| 38 | Server trả 403 nhưng outbox/event đã tạo | Test FAIL |
| 39 | Quyền bị revoke giữa check và commit | Transaction/guard ngăn ghi trái quyền |
| 40 | Invoice được approve bởi request song song | Không double commit/không vượt workflow |
| 41 | GraphQL nested object cập nhật field restricted | Field-level checks còn hiệu lực |
| 42 | RLS connection pool chuyển từ tenant B sang A | Không rò tenant context |
| 43 | Route có CORS/CSRF nhưng không có PEP | Test phát hiện thiếu authorization |
| 44 | Capability API tiết lộ invoice B | Không lộ metadata của object trái quyền |
| 45 | Audit ghi `Permit` nhưng DB rollback | Không ghi business outcome COMMITTED sai |
| 46 | Actor cố xem audit/grant của tenant khác | Access control audit theo tenant |
| 47 | Thêm endpoint admin mới không có UI | CI phát hiện thiếu policy/test |
| 48 | Body chứa unknown field `ownerId`/`status` | Reject/strip theo contract; không ghi trái quyền |

### Bộ kiểm thử cần được chạy ở mức nào?

- **Unit test policy:** kiểm từng nhánh subject–action–resource–context.
- **Integration test API + DB:** gọi trực tiếp endpoint bằng principal role thấp; so DB/outbox trước–sau.
- **Cross-surface test:** REST, GraphQL, gRPC, worker, file download và các alias.
- **Regression/CI:** khi thêm route, đổi DTO/role hoặc policy, có cả positive và negative cases.
- **Concurrency test:** quyền/role hoặc invoice state thay đổi giữa evaluation và commit.

Không cần đợi penetration test mới phát hiện lỗi nút ẩn: nhiều trường hợp có thể chặn sớm bằng API integration test trong CI.

## 26. Những phản mẫu thường gặp và cách sửa

| Phản mẫu | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `if (!isAdmin) hideButton()` là biện pháp duy nhất | Client không chặn request | Server PEP theo action |
| API chỉ chạy `requireAuthenticated` | Đã login không đồng nghĩa được approve | Kiểm function + object |
| Role toàn cục `includes("admin")` | Bỏ qua tenant/scope | Membership tại tenant thật |
| UI gửi `canApprove` để server tin | Dữ liệu client giả được | Server quyết định |
| Controller dùng `req.body` làm entity | Mass assignment | DTO allowlist |
| Kiểm quyền sau `repository.save` | Side effect xảy ra trước Deny | PEP trước commit, transaction |
| Một check `canRead` dùng cho approve/delete | Nhầm action | Action mapping tường minh |
| Middleware chỉ bọc route v2 | Route v1/worker bypass | Chia sẻ enforcement trong service |
| GraphQL resolver tin schema là đủ | Schema không kiểm actor/tenant | Resolver/domain PEP |
| Cache `Permit` không có grant revision | Revoke không hiệu lực | Invalidation/consistency |
| Đọc invoice sau khi authorize một ID khác | TOCTOU/swap resource | Bind exact resource/tenant/version |
| Service account admin xử lý mọi job | Confused deputy | Workload + actor scope/capability |
| Chỉ test status 403 | Có thể đã ghi/queue sai | Assert DB + outbox + side effects |
| Hidden endpoint không có trong docs | Không phải bảo mật | Inventory và route policy |
| Mọi lỗi PDP biến thành false/`403` nhưng retry tự cho chạy | Fail-open ngầm | Fail closed toàn luồng, error semantics |
| Log body đầy đủ của request bị Deny | Rò token/PII/secret | Audit tối thiểu, phân quyền log |

## 27. Bài tập tình huống có lời giải

### Tình huống A — Nút bị ẩn

Minh là viewer, UI không render nút Approve. Minh gửi trực tiếp `POST /invoices/invoice_a7/approve` với session hợp lệ; backend chỉ kiểm `req.user != null` rồi duyệt. Lỗi gì?

**Đáp án:** Broken Function Level Authorization và có thể là Object-Level Authorization. UI không thể ngăn direct API request. Server phải enforce `invoice:approve`, tenant, object, state và policy liên quan trước side effect.

### Tình huống B — Nút hiện nhưng quyền đã thu hồi

Bob mở trang lúc 09:00, nút Approve xuất hiện. 09:01 admin thu hồi role. 09:02 Bob bấm Approve. Phản hồi đúng?

**Đáp án:** Không dựa vào trạng thái nút cũ. Server kiểm quyền hiện hành và từ chối nếu role không còn hợp lệ; UI cập nhật capabilities sau lỗi. Nếu policy cam kết thu hồi ngay, cache/guard cần bảo đảm độ tươi tương ứng.

### Tình huống C — Role đúng nhưng tenant sai

Lan có role `finance_approver@org_b` và gửi `POST` duyệt hóa đơn thuộc org_a, body tự nhận `tenantId=org_b`. Server có được duyệt không?

**Đáp án:** Không. Tenant của invoice phải được tải từ nguồn đáng tin. Role tại B không có tác dụng trên invoice A. Header/body chỉ là tham số không có thẩm quyền.

### Tình huống D — Có quyền sửa nhưng không được duyệt

Alice là owner/creator của invoice, có quyền sửa mô tả. Alice dùng `PATCH {"status":"approved"}` vì nút Approve bị giấu. Vì sao cần chặn dù Alice có quyền update invoice?

**Đáp án:** Quyền ghi từng field và action khác nhau. `status`/`approvedBy` là field workflow do server điều khiển; DTO update không được nhận chúng. Hành động approve cần policy/SoD riêng.

### Tình huống E — API trả Deny nhưng đã gửi event

Controller gửi `invoice.approved` vào queue, sau đó PDP trả Deny và API trả `403`. Hệ thống có an toàn không?

**Đáp án:** Không. Có side effect trái quyền trước enforcement. Phải quyết định quyền trước publish, kết hợp transaction/outbox/guard khi cần và test cả event/DB sau Deny.

### Tình huống F — GraphQL không dùng nút

Web UI đã sửa để chỉ hiển thị Approve đúng role. GraphQL mutation `approveInvoice` vẫn gọi ORM trực tiếp và không kiểm policy. Có thể coi hệ thống đã sửa xong lỗ hổng không?

**Đáp án:** Không. Mọi đường thực thi hành động phải enforce tương đương, tốt nhất qua command/domain service có kiểm tra quyền nhất quán. UI chỉ là một client.

### Tình huống G — CORS và CSRF

Developer bảo endpoint chỉ cho phép origin hợp lệ và có CSRF token nên người viewer không thể gửi approve. Lập luận có đúng không?

**Đáp án:** Không. CORS/CSRF bảo vệ những kiểu tấn công khác, không thay permission. Viewer đăng nhập có thể tạo request hợp lệ từ cùng origin hoặc client khác; server vẫn cần kiểm action/object/tenant.

### Tình huống H — Kiểm tra sau khi load và race

PDP trả Permit cho Bob khi invoice đang `submitted`. Trước lúc commit, một request khác chuyển invoice sang `rejected`. Handler vẫn approve bằng `UPDATE WHERE id=?`. Cần sửa gì?

**Đáp án:** Dùng transaction hoặc optimistic concurrency với `WHERE tenant_id=? AND status='submitted' AND version=?`, cộng guard các dữ liệu quyền liên quan. Không coi `Permit` từ snapshot cũ là bằng chứng bất biến.

## 28. Checklist triển khai

- [ ] UI chỉ ẩn/disabled hành động vì UX, **không** phải nơi quyết định cuối?
- [ ] Mỗi API operation map tới action cố định, server không tin `action`/`role`/`isAdmin` do client gửi?
- [ ] PEP kiểm quyền **trước** truy xuất dữ liệu nhạy cảm hoặc gây side effect?
- [ ] Subject được xác thực; quyền xét theo **role/grant tại tenant thật của resource**?
- [ ] Object ID, owner, tenant, parent relationship và state được tải từ server đáng tin?
- [ ] Chính sách xét RBAC/ABAC, owner/ACL, field-level, hạn mức, MFA và SoD khi cần?
- [ ] Quyền `read`, `update`, `approve`, `delete`, `export`, `share` không bị đánh đồng?
- [ ] DTO allowlist ngăn client viết `status`, `approvedBy`, `tenantId` hoặc role qua endpoint chung?
- [ ] Không chỉ bảo vệ nút web: REST, GraphQL, RPC, worker, legacy và internal commands đều enforce?
- [ ] Không cho service account quyền rộng tự trở thành quyền nghiệp vụ của caller?
- [ ] Không biến `Deny`, `NotApplicable` hoặc `Indeterminate`/PIP failure thành `Permit`?
- [ ] Dùng transaction/version/guard chống TOCTOU giữa check và commit?
- [ ] Cache capability/decision/response có scope, expiry và invalidation phù hợp?
- [ ] `401`/`403`/`404`/`503` phản ánh semantics mà không tiết lộ object ngoài quyền?
- [ ] Audit ghi actor/action/resource/tenant/decision và **kết quả thực thi thật**, không log secret?
- [ ] Negative tests gọi API trực tiếp bằng viewer, role sai tenant, ID khác, body giả và UI không liên quan?
- [ ] Khi Deny, test xác minh **DB không đổi, không event/job/file/webhook/notification trái quyền**?
- [ ] Positive controls, concurrent revoke và cross-surface regressions được chạy trong CI?

## 29. Kết luận

**Không dựa vào UI ẩn nút** là nguyên tắc nền tảng của **server-side authorization enforcement**: client có thể làm cho chức năng khó thấy hoặc dễ sử dụng hơn, nhưng **không thể quyết định ai có quyền làm gì**. Một thao tác nghiệp vụ chỉ an toàn khi server xác thực principal, xác định **action thật**, tải **resource/tenant thật**, đánh giá role/ACL/ABAC/field/context hiện hành, xử lý `Deny`/lỗi theo hướng **fail closed**, rồi mới thực hiện một business operation có guard và audit.

Ẩn nút Approve giúp người dùng không nhầm lẫn; **kiểm quyền `invoice:approve` ở server** mới ngăn viewer, role sai tenant, request tự tạo, GraphQL mutation hoặc job worker thực hiện trái quyền. Kết hợp policy dùng lại trên mọi entry point, DTO allowlist, transaction chống TOCTOU, kiểm thử direct API và kiểm tra no-side-effect sẽ hiện thực hóa **least privilege**, **deny by default** và bảo vệ **object-level/tenant-level authorization** trong toàn bộ hệ thống.
