# Deny khi context không tin cậy

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **deny by default** phải được áp dụng khi một **thuộc tính ngữ cảnh bắt buộc** không đủ tin cậy, không xác minh được, đã cũ hoặc có mâu thuẫn.
2. Phân biệt **ngữ cảnh do client tự khai** với thông tin đã được xác minh bởi identity provider, server, cơ sở dữ liệu hoặc một thành phần hạ tầng được ủy quyền.
3. Phân loại kết quả của policy thành **`PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`** và thực thi theo nguyên tắc **chỉ quyết định `PERMIT` cuối cùng mới được đi tiếp**.
4. Thiết kế chính sách kết hợp **RBAC, ABAC, quyền cấp đối tượng và phạm vi tenant**, không để các trường context giả mạo vượt qua kiểm tra.
5. Viết logic kiểm tra phía server, xử lý lỗi an toàn, kiểm toán và kiểm thử các trường hợp thiếu dữ liệu, giả mạo header, thông tin hết hạn, truy cập xuyên tenant và lỗi cập nhật đồng thời.

## 1. “Context không tin cậy” nghĩa là gì?

Một quyết định phân quyền thường được mô tả bằng bộ bốn:

```text
authorize(subject, action, resource, context) -> decision
```

- **Subject:** chủ thể thực hiện thao tác, ví dụ `user:lan` hoặc `service:export-worker`.
- **Action:** hành động nghiệp vụ, ví dụ `invoice:approve`, `document:read` hoặc `report:export`.
- **Resource:** tài nguyên cụ thể cùng owner, tenant, trạng thái, ACL và các thuộc tính liên quan.
- **Context:** các điều kiện bổ sung có thể ảnh hưởng tới quyền, ví dụ thời điểm, độ mới của MFA, môi trường chạy, trạng thái thiết bị, nguồn mạng, phạm vi tenant đang sử dụng hoặc thông tin ủy quyền cho job.

**Context không tin cậy** khi hệ thống chưa có cơ sở hợp lý để dùng nó cho quyết định bảo mật. Nguyên nhân có thể là: dữ liệu do client tự khai; nguồn phát hành không xác thực; thuộc tính quan trọng bị thiếu; dữ liệu đã quá thời hạn; hoặc các nguồn đáng tin mâu thuẫn nhau.

Ví dụ, API cho duyệt hóa đơn chỉ chấp nhận yêu cầu có MFA gần đây. Kẻ tấn công tự thêm trường `mfaVerified=true` vào JSON body. Đó **không phải** bằng chứng đã hoàn thành MFA; nếu server tin trường này rồi cho phép, policy có vẻ đầy đủ nhưng kết quả thực tế vẫn sai.

**Nguyên tắc trọng tâm:** Nếu một hành động yêu cầu một thuộc tính context **bắt buộc để cấp quyền**, mà hệ thống **không thể chứng minh** thuộc tính đó hợp lệ và đủ mới, thì **không được cấp quyền**. Có thể từ chối, yêu cầu xác thực bổ sung hoặc báo lỗi dịch vụ theo trường hợp, nhưng **không thực hiện hành động được bảo vệ**.

## 2. Ngữ cảnh khác với tham số đầu vào và danh tính

Không phải mọi thứ xuất hiện trong HTTP request đều là context đáng tin. Client có thể gửi thông tin để xác định yêu cầu, nhưng thông tin đó cần được kiểm chứng trước khi sử dụng trong policy.

| Dữ liệu | Client có thể khai báo? | Cách sử dụng an toàn |
| --- | --- | --- |
| `tenantId` trong URL | Có thể chọn tenant đích | Đối chiếu membership của actor và `resource.tenantId` từ DB |
| `resourceId` trong URL | Có thể chọn đối tượng | Truy vấn theo tenant, kiểm tra owner/ACL trên **đúng ID** |
| `role=admin` trong body/header | Có thể giả mạo | Bỏ qua làm căn cứ quyền; lấy role binding từ hệ thống quản lý quyền |
| `mfaVerified=true` do client gửi | Có thể giả mạo | Chỉ tin bằng chứng MFA từ phiên/IdP được xác minh và còn hiệu lực |
| `X-Forwarded-For` | Có thể do client tự đặt nếu ingress không khóa | Chỉ dùng thông tin nguồn mạng do trusted ingress xác minh/chuẩn hóa |
| `X-Device-Trusted` hoặc `deviceTrusted` | Có thể tự khai | Chỉ dùng kết quả attestation/quản lý thiết bị được xác minh, nếu policy cần |
| `requestTime` hoặc timestamp client | Có thể chỉnh đồng hồ | Dùng đồng hồ server/nguồn thời gian tin cậy, xem xét sai lệch đồng hồ |
| `actorId` trong message queue | Producer có thể điền | Gắn với job record do server tạo và bằng chứng ủy quyền đã xác minh |
| `resource.status` | Có thể bị giả mạo trong body | Nạp từ DB nguồn sự thật và bảo vệ lại khi commit |
| `session.auth_time` | Có thể được phát hành trong token | Chỉ tin sau kiểm tra issuer, audience, chữ ký, expiry và ngữ nghĩa claim |

**Bí quyết:** Hãy hỏi không chỉ “giá trị là gì?” mà còn **“ai đã phát hành, qua đường nào, được xác thực thế nào, có đủ mới không, có đúng phạm vi không?”**

Một IP thuộc dải nội bộ **không phải bằng chứng tự đủ** về người dùng đáng tin hoặc quyền nghiệp vụ. Hơn nữa, proxy có thể tự thêm chuỗi forwarding; nếu ứng dụng chấp nhận giá trị client tự đưa vào header mà không có cơ chế trusted proxy, điều kiện “chỉ mạng nội bộ” có thể bị vượt qua.

## 3. Bốn cách context trở nên không đáng tin

### 3.1. Không xác minh được nguồn (unverified provenance)

```json
{
  "action": "invoice:approve",
  "tenantId": "A",
  "role": "approver",
  "mfaVerified": true,
  "deviceTrusted": true
}
```

Những giá trị trên **chỉ là điều client nói**. API có thể đọc `action` và `tenantId` để xác định thao tác/đích sau khi kiểm chứng, nhưng không thể coi `role`, `mfaVerified` và `deviceTrusted` là sự thật bảo mật. Phải lấy chúng qua danh tính đã xác thực, chính sách server và nguồn attestation được tin cậy.

### 3.2. Context đã cũ (stale)

Một token được ký hợp lệ vẫn có thể chứa claim quyền hoặc thời điểm MFA **không còn phù hợp**. Ví dụ role `approver` đã bị thu hồi sau khi token được phát hành. Tính hợp lệ chữ ký không có nghĩa permission chưa thay đổi. Cần định nghĩa mức độ mới của membership, TTL cache và hợp đồng thu hồi.

Nếu policy yêu cầu MFA trong **5 phút gần nhất**, một claim MFA từ 2 giờ trước là bằng chứng **không đủ mới** dù nó đến từ IdP uy tín.

### 3.3. Dữ liệu thiếu, sai kiểu hoặc mâu thuẫn

Ví dụ PIP không trả về thuộc tính `approvalLimit` vì lỗi DB, `tenantId` trong job không trùng tenant của resource hoặc trường `mfaVerifiedAt` có kiểu string không hợp lệ. Không được quy ước “thiếu dữ liệu = giá trị thuận lợi nhất” hay để exception trở thành đường bypass.

### 3.4. Nguồn đáng tin nhưng sai phạm vi

Một role `admin` do hệ thống phát hành có thể hợp lệ **trong tenant A**, nhưng không cấp quyền trên hóa đơn tenant B. Một chính sách `service:export` có thể đúng trong `staging` nhưng không có hiệu lực ở `production`. **Đúng nguồn không đồng nghĩa đúng phạm vi**.

## 4. Deny by default và fail closed

**Deny by default:** Tài nguyên/hành động được bảo vệ **không được cấp quyền** nếu không tồn tại một quyết định cho phép rõ ràng, hợp lệ theo policy.

**Fail closed:** Khi hệ thống không thể đánh giá quyền một cách đáng tin do lỗi PIP/PDP, context thiếu, timeout hoặc lỗi chuyển đổi dữ liệu, không được tự cho phép thao tác.

Hệ thống policy có thể biểu diễn nội bộ bốn kết quả:

| Kết quả PDP | Ý nghĩa | Cưỡng chế ở PEP |
| --- | --- | --- |
| **`PERMIT`** | Policy cuối cùng xác định cho phép theo dữ kiện hợp lệ | Cho thực hiện **chỉ khi** nghĩa vụ và điều kiện thực thi được đáp ứng |
| **`DENY`** | Policy xác định từ chối | Chặn thao tác |
| **`NOT_APPLICABLE`** | Không có rule/policy đang xét áp dụng cho yêu cầu | Không suy thành quyền; cần quyết định cuối hợp lệ từ policy khác, nếu không thì chặn |
| **`INDETERMINATE`** | Không thể xác định do thiếu thuộc tính hoặc lỗi đánh giá | Chặn thao tác và ghi lỗi, không fail-open |

Đừng nhầm **`NOT_APPLICABLE`** (policy ngoài phạm vi) với **`INDETERMINATE`** (đánh giá không được). Khi rule cho `invoice:approve` nhận request `invoice:read`, rule đó có thể trả `NOT_APPLICABLE`. Nhưng nếu action đúng mà hệ thống **không tải được thông tin MFA bắt buộc**, không nên tự đánh giá là `NOT_APPLICABLE` rồi cho bộ kết hợp bỏ qua ràng buộc.

Chú ý thuật toán kết hợp: `deny-overrides`, `permit-overrides` hoặc rule priority có ngữ nghĩa khác nhau. Dù chọn thuật toán nào, **quyết định cuối hợp lệ** phải được tính trên các chính sách có thẩm quyền. Không được lấy một `PERMIT` từ rule thuận lợi và bỏ qua rule từ chối bắt buộc.

### Luồng quyết định an toàn

```mermaid
flowchart TD
    A[Client yêu cầu thao tác nhạy cảm] --> B[PEP xác thực subject]
    B --> C{Subject hợp lệ?}
    C -->|Không| X[401 / chặn]
    C -->|Có| D[Nạp resource và thuộc tính từ PIP đáng tin]
    D --> E{Context bắt buộc xác minh được, đúng phạm vi và còn mới?}
    E -->|Không| Y[Từ chối hoặc lỗi an toàn, audit]
    E -->|Có| F[PDP đánh giá subject-action-resource-context]
    F --> G{Quyết định cuối PERMIT?}
    G -->|Không| Z[403 / 404 / lỗi phù hợp; không thực thi]
    G -->|Có| H[PEP kiểm tra nghĩa vụ và tiền điều kiện còn hiệu lực]
    H --> I{Đủ điều kiện lúc thực thi?}
    I -->|Không| Y
    I -->|Có| J[Thực hiện hành động; audit outcome]
```

Trong sơ đồ, `401` phù hợp khi thiếu xác thực hợp lệ; `403` khi thiếu quyền; `404` có thể được dùng để không tiết lộ sự tồn tại của một đối tượng bị cấm. Nếu thành phần đánh giá quyền bị lỗi, API có thể trả lỗi dịch vụ như `503`. **Mã HTTP không quyết định quyền; PEP phải chặn thao tác trước.**

## 5. Trường hợp minh họa: duyệt hóa đơn với context bắt buộc

Giả sử API `POST /tenants/A/invoices/I17/approve` yêu cầu tất cả điều kiện:

1. Actor đã xác thực, tài khoản hoạt động và có membership `approver` ở **tenant A**.
2. Hóa đơn I17 tồn tại trong A, đang `pending`, không bị khóa và không do chính actor tạo.
3. Số tiền nằm trong hạn mức phê duyệt của actor.
4. Yêu cầu có bằng chứng **MFA được xác minh trong 5 phút gần đây**.
5. Yêu cầu xuất phát từ **vùng mạng doanh nghiệp** theo tín hiệu đã xác minh bởi ingress của tổ chức (đây là lựa chọn policy ví dụ, không phải mặc định bắt buộc cho mọi hệ thống).

Điều kiện 1 là **RBAC + tenant scope**; điều kiện 2 và 3 dùng **thuộc tính resource/subject**, quyền cấp đối tượng và tách biệt nhiệm vụ; điều kiện 4–5 là **ABAC theo context**. Tất cả đều cần dữ liệu đủ tin cậy.

| Tình huống | Điều kiện không đạt | Quyết định |
| --- | --- | --- |
| Lan có role `approver` ở A, MFA mới, network hợp lệ, hóa đơn hợp lệ | Không | `PERMIT` |
| Lan là `admin` của B nhưng không có membership phê duyệt ở A | Role/tenant không phù hợp | `DENY` |
| Request body có `mfaVerified=true`, phiên không chứa bằng chứng MFA hợp lệ | MFA không xác minh được | `DENY` |
| Claim MFA hợp lệ nhưng cách đây 20 phút | Quá thời hạn policy | `DENY`/yêu cầu xác thực tăng cường |
| Không xác minh được mạng nguồn do ingress mất kết nối | Context bắt buộc không đáng tin | Không cấp quyền; xử lý lỗi an toàn |
| Hóa đơn do chính Lan tạo | Vi phạm tách biệt nhiệm vụ | `DENY` |
| Client đổi URL sang `/tenants/B/invoices/I17` khi I17 thực ra ở A | Resource và tenant không trùng | `DENY`/có thể `404` |

**Điểm khác biệt cần nhớ:** Yêu cầu MFA tăng cường (`step-up authentication`) là **một kết quả trải nghiệm** khi thiếu bằng chứng mới. Nó **không** được cấp quyền phê duyệt trước khi người dùng hoàn thành bước xác thực đó.

## 6. Dữ liệu context cần có provenance, scope và freshness

Trong thực tế, không nên chỉ truyền:

```text
{ mfa: true, corpNetwork: true }
```

Nên có một **hợp đồng tin cậy** xác định **bên cung cấp**, **cách kiểm chứng**, **phạm vi** và **độ mới**. Ví dụ:

| Tín hiệu | Nguồn nên dùng | Kiểm tra trước khi cấp quyền |
| --- | --- | --- |
| Actor/session | Session server hoặc token từ IdP đã xác minh | Issuer, audience, chữ ký, exp, principal đang hoạt động, revoke khi cần |
| MFA gần đây | Thông tin xác thực từ session/IdP | Claim đúng ngữ nghĩa, timestamp có giới hạn và không ở tương lai |
| Vai trò trong tenant | Membership/role binding từ kho quyền | Gắn actor và tenant mục tiêu, active, còn hiệu lực |
| Owner/tenant/trạng thái resource | DB nghiệp vụ nguồn sự thật | Đúng resource ID và tenant; khóa/trạng thái đủ mới |
| Network zone | Trusted ingress/proxy được cấu hình rõ | Đường kết nối đến từ proxy được phép; header client bị loại bỏ/chuẩn hóa |
| Device posture | Attestation/MDM được xác minh | Thiết bị khớp session, độ mới và issuer được tin |
| Thời điểm | Đồng hồ server được vận hành đáng tin | Kiểm tra hợp lệ, sai lệch đồng hồ cho phép, expiry |
| Job ủy quyền | Job record do service có thẩm quyền tạo | Actor, action, tenant, resource, deadline, trạng thái và quyền thực thi |

**Provenance không chỉ là một chuỗi `source="trusted"`**. Nếu client có thể tự gửi chuỗi đó, nó không chứng minh điều gì. Bằng chứng thực phải đến từ **ranh giới đã xác thực**: session được kiểm chứng, DB được truy vấn ở server, dữ liệu kèm chữ ký/attestation hợp lệ hoặc kết nối nội bộ có xác thực.

Với `X-Forwarded-For` hoặc `Forwarded`, ứng dụng chỉ được tin chuỗi proxy khi có cấu hình trusted proxy và chỉ nhận request từ các hop được kiểm soát. Thực tế cần cấu hình ingress loại bỏ hoặc ghi đè header do client tự cung cấp, bảo vệ kết nối từ ingress tới app và xác định thuật toán chọn IP đúng chuỗi proxy. Nếu các điều kiện đó không đảm bảo, **không dùng header để cấp quyền**.

## 7. TypeScript: PDP từ chối context thiếu hoặc không đáng tin

Ví dụ sau triển khai một policy **`invoice:approve`** cho tenant và resource cụ thể. Đây là một **hàm PDP minh họa** dùng dữ kiện do server thu thập và kiểm chứng. Yêu cầu MFA trong vòng 5 phút và network zone `corporate` là lựa chọn chính sách riêng của bài.

Hợp đồng dữ liệu:

```ts
type Role = "viewer" | "approver";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  active: boolean;
  memberships: Record<string, {
    tenantId: string;
    active: boolean;
    role: Role;
    approvalLimitMinor: number;
  } | undefined>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  frozen: boolean;
  amountMinor: number;
};

// Chỉ PEP hoặc tầng hạ tầng tin cậy được phép lắp ghép dữ liệu này.
type VerifiedApprovalContext = {
  activeTenantId: string;
  nowMs: number; // Đồng hồ server, không phải timestamp do client gửi.
  session: {
    principalId: string;
    issuerVerified: boolean;
    mfaVerifiedAtMs: number | null;
  };
  network: {
    zone: "corporate" | "external";
    ingressVerified: boolean;
    observedAtMs: number;
  } | null;
};

type AuthzFacts = {
  subject: Subject | null;
  action: string;
  invoice: Invoice | null;
  context: VerifiedApprovalContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-approve-context-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const NETWORK_MAX_AGE_MS = 30_000;

const deny = (reason: string): Decision => ({
  effect: "DENY", reason, policyVersion: POLICY_VERSION,
});
const permit = (): Decision => ({
  effect: "PERMIT", reason: "APPROVAL_CONDITIONS_MET",
  policyVersion: POLICY_VERSION,
});

function authorizeInvoiceApproval(facts: AuthzFacts): Decision {
  const { subject, invoice, context } = facts;
  if (facts.action !== "invoice:approve") {
    return deny("UNSUPPORTED_ACTION");
  }
  if (!subject || !subject.active ||
      typeof subject.id !== "string" || !subject.id) {
    return deny("NO_VERIFIED_ACTIVE_SUBJECT");
  }
  if (!invoice || !context ||
      typeof invoice.id !== "string" || !invoice.id ||
      typeof invoice.tenantId !== "string" ||
      typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor < 0) {
    return deny("MISSING_OR_INVALID_POLICY_FACTS");
  }
  const tenantId = context.activeTenantId;
  if (typeof tenantId !== "string" || !tenantId ||
      invoice.tenantId !== tenantId) {
    return deny("TENANT_MISMATCH");
  }
  const membership = subject.memberships?.[tenantId];
  if (!membership || !membership.active ||
      membership.tenantId !== tenantId ||
      membership.role !== "approver" ||
      !Number.isSafeInteger(membership.approvalLimitMinor) ||
      membership.approvalLimitMinor < 0) {
    return deny("NO_VALID_APPROVER_MEMBERSHIP");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return deny("INVOICE_NOT_APPROVABLE");
  }
  if (invoice.createdBy === subject.id) {
    return deny("SEPARATION_OF_DUTIES");
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return deny("OVER_APPROVAL_LIMIT");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs < 0 ||
      !context.session || context.session.issuerVerified !== true ||
      context.session.principalId !== subject.id) {
    return deny("UNTRUSTED_SESSION_CONTEXT");
  }

  const mfaAt = context.session.mfaVerifiedAtMs;
  if (!Number.isSafeInteger(mfaAt) ||
      mfaAt > context.nowMs ||
      context.nowMs - mfaAt > MFA_MAX_AGE_MS) {
    return deny("RECENT_MFA_REQUIRED");
  }

  const network = context.network;
  if (!network || network.ingressVerified !== true ||
      network.zone !== "corporate" ||
      !Number.isSafeInteger(network.observedAtMs) ||
      network.observedAtMs > context.nowMs ||
      context.nowMs - network.observedAtMs > NETWORK_MAX_AGE_MS) {
    return deny("NETWORK_CONTEXT_NOT_TRUSTED");
  }

  return permit();
}

function evaluateSafely(facts: AuthzFacts): Decision {
  try {
    return authorizeInvoiceApproval(facts);
  } catch {
    // Lỗi runtime hay PIP không trở thành cấp quyền.
    return deny("POLICY_EVALUATION_ERROR");
  }
}
```

**Lưu ý quan trọng về mẫu code:** Các cờ `issuerVerified` và `ingressVerified` chỉ có ý nghĩa nếu chúng được **server thiết lập sau khi thực sự kiểm chứng nguồn**; code không thể biến một boolean client gửi thành chứng cứ tin cậy. Dù có kiểm tra giá trị ở PDP, việc **không cho client điều khiển cấu trúc `VerifiedApprovalContext`** phải được bảo đảm bởi kiến trúc PEP/PIP.

`AuthzFacts` phải đi qua **schema validation** tại ranh giới tin cậy; kiểu TypeScript không bảo vệ dữ liệu JSON ở runtime. Để đơn giản, hàm trả `DENY` cho cả dữ liệu context không hợp lệ và lỗi evaluation; một hệ thống đầy đủ có thể trả `INDETERMINATE` riêng cho lỗi PIP/PDP, nhưng **PEP vẫn không thực thi**. Chỉ coi `PERMIT` là kết quả cho phép **sau khi đã đánh giá toàn bộ policy bắt buộc**, kể cả explicit deny nếu được cấu hình.

## 8. PEP: xây dựng context tin cậy, không chép body/header vào PDP

Ví dụ luồng endpoint **minh họa**:

```ts
async function approveInvoiceHandler(request) {
  // Identity provider hoặc session middleware xác minh token/phiên.
  const verifiedSession = await requireVerifiedSession(request);
  if (!verifiedSession) return http(401);

  // URL chỉ chọn đích. Server tra cứu membership, hóa đơn đúng tenant.
  const tenantId = request.params.tenantId;
  const invoice = await db.invoices.findFirst({
    where: { id: request.params.invoiceId, tenantId },
  });
  if (!invoice) return http(404);

  const subject = await loadVerifiedSubjectWithMembership(
    verifiedSession.principalId, tenantId
  );

  // Chỉ lấy mạng nguồn từ ingress đã xác thực và chuẩn hóa.
  // Không dùng trực tiếp request.headers["x-forwarded-for"].
  const network = await getVerifiedIngressNetworkSignal(request);

  const facts = {
    subject,
    action: "invoice:approve", // Action cố định của nghiệp vụ.
    invoice,
    context: {
      activeTenantId: tenantId,
      nowMs: Date.now(),
      session: {
        principalId: verifiedSession.principalId,
        issuerVerified: true, // Chỉ sau bước xác thực thực tế ở trên.
        mfaVerifiedAtMs: verifiedSession.mfaVerifiedAtMs,
      },
      network,
    },
  };

  const decision = evaluateSafely(facts);
  auditPolicyDecision({
    actorId: verifiedSession.principalId,
    tenantId,
    invoiceId: invoice.id,
    action: facts.action,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Bảo vệ ràng buộc tenant, role, MFA, người lập, số tiền, status
  // tại thời điểm commit theo yêu cầu nghiệp vụ/thu hồi quyền.
  return approveWithTransactionalAuthorizationGuards(facts);
}
```

Đây là **pseudocode**: `requireVerifiedSession`, `getVerifiedIngressNetworkSignal` và các hàm DB/audit/transaction cần được cài đặt phù hợp hạ tầng. Nếu service không có trusted ingress, `network` phải là `null` hoặc lỗi, không tự đoán “corporate”. Bước cuối cần **tái kiểm tra hoặc ràng buộc giao dịch** thích hợp để ngăn TOCTOU khi membership, trạng thái hóa đơn hoặc policy thay đổi giữa lúc check và commit.

Hãy luôn nghĩ tới các đường **API REST, GraphQL, gRPC, job nền, export/import**. Nếu chỉ một controller có PEP mà một worker khác gọi thẳng thao tác phê duyệt, chính sách có thể bị vượt qua.

## 9. Deny an toàn không đồng nghĩa “biến mọi dữ liệu thiếu thành lỗi giống nhau”

**Quyền không được cấp** là bất biến bảo mật; còn **nguyên nhân** cần được phân loại để vận hành và hỗ trợ người dùng hiệu quả:

| Nguyên nhân | Hành vi bảo mật | Phản hồi/khắc phục khả dĩ |
| --- | --- | --- |
| Session/token không hợp lệ | Không cho chạy | `401`, đăng nhập lại |
| Role không đủ hoặc resource khác tenant | Không cho chạy | `403` hoặc `404` nếu cần tránh tiết lộ đối tượng |
| MFA quá cũ | Không cho chạy | Yêu cầu **step-up MFA**, sau đó đánh giá lại |
| Nguồn mạng không đạt yêu cầu nhưng được xác minh | Không cho chạy | Thông báo dùng đường truy cập hợp lệ |
| Không xác minh được nguồn mạng bắt buộc | Không cho chạy | Lỗi context/ingress; giám sát và khôi phục nguồn tin cậy |
| PIP/PDP timeout | Không cho chạy | Mã lỗi dịch vụ như `503`, retry có kiểm soát |
| Rule không áp dụng cho action hiện tại | Chưa có grant từ rule đó | Tìm policy đúng action; thiếu `PERMIT` cuối thì chặn |
| Client gửi dữ liệu context giả | Không tin để cấp quyền | Bỏ qua hoặc từ chối trường không cho phép, log sự kiện phù hợp |

Một thuộc tính **không bắt buộc cho policy đang xét** có thể vắng mặt bình thường. Chỉ yêu cầu “đủ context” tương ứng với **những điều kiện thật sự cần để cấp quyền**; tránh biến các tín hiệu phụ không liên quan thành nguyên nhân từ chối tùy tiện. Tuy nhiên, không được âm thầm bỏ qua **một điều kiện deny hoặc nghĩa vụ bắt buộc** chỉ vì dữ liệu của nó không lấy được.

## 10. Các trường hợp tấn công và sai sót thường gặp

### Header giả mạo qua proxy

Client thêm `X-Forwarded-For: 10.0.0.5` để giả một IP nội bộ. Nếu PEP tin header mà không xác thực hop, rule “corporate only” có thể cho phép sai. Khắc phục: cấu hình ingress loại bỏ/ghi đè header, bảo vệ kết nối nội bộ và chỉ dùng tín hiệu do thành phần trusted ingress cung cấp.

### Giả mạo độ mới MFA

Client gửi `mfaVerifiedAt` bằng thời điểm hiện tại hoặc service sửa claim `auth_time` tự phát. Khắc phục: chỉ dùng claim/bằng chứng đã ký hoặc dữ liệu phiên từ IdP có thẩm quyền; kiểm tra tuổi, issuer, audience và liên kết tới actor.

### Mượn role của tenant khác

`admin` tại tenant B yêu cầu duyệt hóa đơn tenant A. Nếu code chỉ kiểm tra `roles.includes("admin")` mà không gắn tenant, đối tượng và action, quyền có thể lọt. Khắc phục: luôn xét `(principalId, tenantId, role, action, resourceId)` và quan hệ owner/ACL nếu policy yêu cầu.

### Thiếu thuộc tính quan trọng nhưng dùng giá trị mặc định rộng

PIP trả lỗi khi tra cứu `approvalLimit` và ứng dụng dùng `Infinity`. Điều này có thể tự cấp quyền vượt hạn mức. Khắc phục: không có giới hạn đáng tin thì không phê duyệt; đánh dấu lỗi, chặn và cảnh báo.

### Dữ liệu được đánh giá đúng lúc check nhưng thay đổi trước lúc dùng

Kết quả `PERMIT` hợp lệ nhưng membership vừa bị thu hồi hoặc hóa đơn đã `frozen` trước khi commit. Khắc phục: xác định hợp đồng thu hồi, dùng transaction/conditional update, bảo vệ phiên bản hoặc tái xác minh trong vùng giao dịch khi cần.

### Bỏ qua rule deny khi context bị lỗi

Rule `DENY` “không cho export tài liệu restricted” cần classification của document, nhưng PIP trả lỗi và engine coi rule là `NOT_APPLICABLE`; rule `PERMIT` khác còn khớp nên dữ liệu bị xuất. Khắc phục: phân biệt **lỗi không đánh giá được (`INDETERMINATE`)** với target không khớp; dùng combining algorithm an toàn, không cho phép qua lỗi của rule bảo vệ bắt buộc.

## 11. Kiểm toán context và các tín hiệu không đáng tin

Khi context thất bại, log cần đủ thông tin để phân biệt **lỗi cấu hình hạ tầng** với **nỗ lực vượt quyền**, nhưng không làm lộ thông tin nhạy cảm:

| Trường audit | Ví dụ | Mục đích |
| --- | --- | --- |
| `requestId`, `timestamp` | Mã tương quan, giờ server | Ghép request qua API, PIP và PDP |
| `actorId`, `actorType` | `user:lan`, `user` | Actor đã xác thực |
| `tenantId`, `resourceId`, `action` | `A`, `I17`, `invoice:approve` | Xác định phạm vi chính sách |
| `decision`, `reason` | `DENY`, `RECENT_MFA_REQUIRED` | Vì sao yêu cầu không được thực thi |
| `contextSignal`, `trustFailureKind` | `network`, `UNVERIFIED_SOURCE` | Context nào thất bại và loại thất bại |
| `policyVersion`, `decisionId` | `invoice-approve-context-v1`, ID quyết định | Tái dựng policy đã áp dụng |
| `executionOutcome` | `blocked`, `committed`, `failed` | Phân biệt quyết định với thao tác thực |

Không ghi raw access token, secret, nội dung hóa đơn, session cookie hoặc toàn bộ header chứa thông tin nhạy cảm. Tránh ghi địa chỉ IP/định danh thiết bị chi tiết nếu không cần thiết; áp chính sách lưu giữ và quyền truy cập log.

Hãy theo dõi tỷ lệ context invalid hoặc stale, số lần step-up MFA, timeout của PIP/PDP, lệch đồng hồ và các `DENY` xuyên tenant. Đột biến từ một service hoặc endpoint có thể báo hiệu cấu hình sai hoặc hành vi tấn công. **Giám sát không thay thế quyền kiểm tra bắt buộc tại PEP.**

## 12. Ma trận kiểm thử deny khi context không tin cậy

Thiết lập dữ liệu mẫu: Lan đang hoạt động, có role `approver` tại tenant A với hạn mức **25 triệu đồng**; hóa đơn I17 thuộc A, do Minh lập, số tiền **18 triệu đồng**, `pending` và không bị khóa (trong ví dụ này, trường `amountMinor` sử dụng đơn vị đồng nhất quán). MFA của Lan vừa xác minh 1 phút trước; tín hiệu `corporate` đến từ trusted ingress 2 giây trước; policy yêu cầu MFA tối đa 5 phút và tín hiệu network tối đa 30 giây.

| Ca | Tình huống | Kỳ vọng PDP | Kỳ vọng PEP / dữ liệu |
| --- | --- | --- | --- |
| 1 | Tất cả dữ liệu hợp lệ và còn mới | `PERMIT` | Có thể phê duyệt nếu guard lúc commit còn đúng |
| 2 | Body gửi `mfaVerified=true` nhưng session không có MFA | `DENY` | Không phê duyệt, có thể yêu cầu MFA |
| 3 | MFA hợp lệ nhưng đã cách 20 phút | `DENY` | Không phê duyệt |
| 4 | Timestamp MFA nằm trong tương lai | `DENY` | Không phê duyệt; kiểm tra clock skew theo policy |
| 5 | `X-Forwarded-For` do client gửi là IP nội bộ nhưng trusted ingress xác định `external` | `DENY` | Không phê duyệt |
| 6 | Không có tín hiệu network từ ingress | `DENY` / lỗi đánh giá | Không phê duyệt (fail closed) |
| 7 | Tín hiệu network được xác minh nhưng đã quá 30 giây | `DENY` | Không phê duyệt |
| 8 | Session principal khác subject đang được đánh giá | `DENY` | Không cho tráo actor |
| 9 | Lan có role ở A, request chọn tenant B cho I17 thuộc A | `DENY` | Không phê duyệt, có thể `404` ở tầng API |
| 10 | Tài khoản bị khóa hoặc tenant membership đã bị thu hồi | `DENY` | Không phê duyệt sau thời điểm thu hồi có hiệu lực |
| 11 | Hóa đơn I17 do chính Lan tạo | `DENY` | Chặn tự phê duyệt |
| 12 | PIP không tải được approval limit | `DENY`/`INDETERMINATE` | Không phê duyệt, không dùng hạn mức vô hạn |
| 13 | Số tiền vượt hạn mức hoặc amount sai kiểu | `DENY` | Không phê duyệt |
| 14 | Policy engine timeout hoặc ném exception | Không có `PERMIT` hợp lệ | PEP chặn; ghi lỗi/`503` phù hợp |
| 15 | Network hợp lệ, nhưng role không đủ | `DENY` | Context tốt không thay thế RBAC |
| 16 | Role hợp lệ, nhưng document/resource ID bị đổi | `DENY` hoặc không tìm thấy object hợp lệ | Ngăn BOLA/IDOR |
| 17 | Permission bị thu hồi giữa PDP và DB commit | Quyết định cũ có thể `PERMIT` | Bảo vệ theo hợp đồng thu hồi; không commit trái quyền |
| 18 | API mới `invoice:bulk-approve` không có policy | `DENY`/`NOT_APPLICABLE` cuối | Không áp quyền từ `invoice:approve` một cách mặc định |

**Các lớp kiểm thử bổ sung:**

- **Unit test PDP:** thử thuộc tính thiếu, `null`, sai kiểu, giá trị ở tương lai, vừa hết TTL và mâu thuẫn giữa tenant/session/resource; xác nhận chỉ bộ facts hợp lệ đầy đủ mới `PERMIT`.
- **Contract test PEP/PIP:** giả lập IdP/ingress trả tín hiệu hợp lệ, thiếu, đã cũ, sai chữ ký hoặc timeout; kiểm tra đúng nguồn dữ liệu được sử dụng và không lấy `X-Forwarded-For` thô để quyết định.
- **Integration test API/DB:** thay `tenantId`, `resourceId`, role/owner trong body; xác nhận **không có thay đổi DB** khi context không đủ tin cậy.
- **Concurrency/revocation test:** khóa tài liệu/hóa đơn, thu hồi membership, thay phiên bản policy, hủy job giữa check và commit; xác minh điều kiện vẫn được cưỡng chế.
- **Property-based test:** không có membership đúng tenant hoặc không có MFA còn hiệu lực thì không bao giờ được `PERMIT` cho action nhạy cảm, dù các thuộc tính còn lại thuận lợi.
- **Kiểm thử đường đi khác:** GraphQL, worker, export, nội bộ RPC và batch phải có PEP tương đương, không chỉ kiểm tra nút UI.

## 13. Bài tập vận dụng

Một API `report:export` trong tenant `North` yêu cầu actor có role `report-exporter`, quyền đọc các báo cáo đích, MFA trong 10 phút và job record do server lập. Quản trị viên đặt `deny by default` với context bắt buộc.

Hãy xác định có thể thực hiện export không:

1. An có role và quyền đọc đúng đối tượng, MFA mới, job hợp lệ.
2. Bình có role nhưng không có ACL đọc một báo cáo trong danh sách export.
3. An gửi JSON `mfaVerified=true` nhưng session do IdP xác minh không thể cung cấp `auth_time`/`mfaVerifiedAt`.
4. Job hợp lệ chỉ cho phép tenant North, nhưng payload queue tự sửa thành tenant South.
5. Kênh IdP bị lỗi khi kiểm tra độ mới MFA, còn tất cả điều kiện khác đều đạt.
6. An hợp lệ lúc nhận job; đến thời điểm worker chạy, role đã bị thu hồi và chính sách yêu cầu thu hồi tức thời.

**Đáp án tham khảo:**

| Câu | Kết quả | Giải thích |
| --- | --- | --- |
| 1 | `PERMIT` nếu tất cả điều kiện còn hiệu lực | Policy có bằng chứng từ nguồn đáng tin |
| 2 | `DENY` hoặc chỉ xuất tập dữ liệu được phép nếu nghiệp vụ quy định rõ | Role không thay thế quyền đọc từng tài nguyên |
| 3 | Không cấp quyền, yêu cầu MFA lại hoặc lỗi an toàn | Body client không phải bằng chứng MFA |
| 4 | `DENY` | Job record server định nghĩa tenant/scope thật, không tin payload |
| 5 | Không thực hiện; có thể trả lỗi dịch vụ | Fail closed khi context bắt buộc không xác minh được |
| 6 | Không thực hiện export theo hợp đồng thu hồi | Worker phải tái kiểm tra quyền trước khi đọc/xuất khi yêu cầu hiệu lực ngay |

## 14. Ghi nhớ

**Deny khi context không tin cậy** là một ứng dụng thiết yếu của **deny by default**: **không có bằng chứng hợp lệ và đủ mới cho điều kiện cấp quyền bắt buộc thì không cấp `PERMIT`**. Một context tốt phải có **nguồn xác thực được, phạm vi đúng, độ mới phù hợp và tính nhất quán**. Server phải kiểm chứng actor, tenant, action, đối tượng, RBAC/ABAC và context tại **PEP/PDP**, không tin role, MFA, IP hay quyền do client tự khai. Với sai nguồn, dữ liệu thiếu, lỗi PIP/PDP hoặc thay đổi trước commit, hệ thống phải **fail closed**, ghi kiểm toán và kiểm thử cả các đường API lẫn job nền. Hãy phân biệt từ chối do **không có quyền** với lỗi **không đánh giá được** để vận hành đúng, nhưng tuyệt đối không cho thao tác nhạy cảm đi qua khi chưa có **quyết định cuối `PERMIT` đáng tin cậy**.
