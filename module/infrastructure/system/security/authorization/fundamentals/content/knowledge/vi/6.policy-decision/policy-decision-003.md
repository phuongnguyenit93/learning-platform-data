# Not applicable

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của kết quả **`NOT_APPLICABLE`** trong đánh giá chính sách phân quyền; phân biệt rõ với **`PERMIT`**, **`DENY`** và **`INDETERMINATE`**.
- Nhận biết khi nào một rule không thuộc phạm vi áp dụng hoặc không có điều kiện nào khớp, và vì sao điều đó **không cấp quyền** cho người gửi yêu cầu.
- Kết hợp kết quả của nhiều rule/policy theo thuật toán minh bạch; xử lý không có rule khớp, thuộc tính thiếu và lỗi đánh giá theo hướng **mặc định từ chối**.
- Gắn quyết định policy với **chủ thể, hành động, tài nguyên và ngữ cảnh**, gồm RBAC, ABAC, quyền cấp đối tượng và tenant.
- Thực thi tại server, ghi nhật ký và kiểm thử những trường hợp có thể dẫn đến vượt quyền hoặc truy cập trái phép.

## 1. `NOT_APPLICABLE` có nghĩa là gì?

Trong hệ thống authorization, **policy** quyết định liệu một chủ thể có được thực hiện một hành động trên một tài nguyên, trong một ngữ cảnh cụ thể hay không. **Authentication (xác thực)** chỉ xác định chủ thể là ai; một người đã đăng nhập thành công vẫn có thể bị từ chối thao tác.

Một rule/policy trả **`NOT_APPLICABLE` (không áp dụng)** khi yêu cầu hiện tại **không nằm trong phạm vi** mà nó xử lý, hoặc **không có nhánh quy tắc nào phù hợp** để đưa ra một quyết định cho phép/từ chối. Đây là **trạng thái đánh giá nội bộ**, không phải câu trả lời “được phép thực hiện”.

Ví dụ hệ thống có rule:

> Cho phép `invoice:approve` nếu người dùng là `approver` của tenant sở hữu hóa đơn, hóa đơn đang `pending` và số tiền nằm trong hạn mức.

Khi người dùng yêu cầu `invoice:read`, rule phê duyệt **không áp dụng** vì sai action. Khi một `viewer` yêu cầu phê duyệt, rule **cho phép** trên không khớp; nếu policy chỉ có rule đó, kết quả của policy có thể là `NOT_APPLICABLE`. Trong cả hai trường hợp, API **không được** xem `NOT_APPLICABLE` như `PERMIT`.

### Bốn kết quả thường gặp

Một số mô hình đánh giá chính sách, như cách biểu diễn thường gặp trong XACML, phân biệt bốn loại kết quả:

| Kết quả | Ý nghĩa trong lúc đánh giá | Server được thực hiện hành động? |
| --- | --- | --- |
| **`PERMIT`** | Quy tắc/chính sách đã xác định cho phép yêu cầu theo điều kiện của nó | Chỉ khi đây là **quyết định cuối cùng** và PEP thực thi đầy đủ điều kiện kèm theo |
| **`DENY`** | Có quy tắc/chính sách xác định từ chối | **Không** |
| **`NOT_APPLICABLE`** | Quy tắc/chính sách không áp dụng, không đưa ra quyền cho yêu cầu này | **Không**, nếu chưa có quyết định cuối `PERMIT` từ chính sách khác |
| **`INDETERMINATE`** | Không xác định được kết quả do lỗi hoặc thiếu dữ liệu cần thiết | **Không** theo nguyên tắc fail closed |

**Phân biệt quan trọng:** `DENY` là một **quyết định từ chối** của chính sách, còn `NOT_APPLICABLE` là **không có quyết định cho phép/từ chối từ chính rule/policy đó**. Ở ranh giới API, khi không thu được `PERMIT` hợp lệ, cả hai đều dẫn tới việc **không thực hiện thao tác**; nhưng chúng có ý nghĩa khác nhau khi kết hợp các policy và khi kiểm toán.

`INDETERMINATE` cũng khác `NOT_APPLICABLE`: không khớp vì hành động nằm ngoài phạm vi là điều bình thường; không khớp vì thiếu thuộc tính bắt buộc hoặc lỗi dịch vụ policy là **vấn đề cần xử lý**. Đừng che một lỗi đánh giá bằng cách tùy tiện đổi nó thành `NOT_APPLICABLE`.

## 2. Tại sao một rule trả `NOT_APPLICABLE`?

Có hai nhóm nguyên nhân hợp lệ:

**A. Target của rule/policy không khớp.** Target có thể là loại tài nguyên, action, tenant/phạm vi chính sách, hoặc nhóm chủ thể mà policy dự định xử lý.

```text
Rule R1:
  target.action = invoice:approve
  target.resourceType = invoice

Request:
  action = document:read
  resourceType = document

R1 -> NOT_APPLICABLE (ngoài phạm vi target)
```

**B. Target khớp nhưng điều kiện cho phép/từ chối không khớp.** Ví dụ rule `PERMIT` chỉ khớp role `approver` trong tenant đang hoạt động. Yêu cầu do `viewer` gửi có thể làm rule đó trả `NOT_APPLICABLE`; policy bao ngoài sẽ quyết định tiếp.

Tuy nhiên, cần hiểu ranh giới giữa **điều kiện sai** và **không có dữ liệu để đánh giá**:

| Tình huống | Kết quả hợp lý ở cấp rule/policy minh họa | Lý do |
| --- | --- | --- |
| Rule cho `invoice:approve` nhận request `invoice:read` | `NOT_APPLICABLE` | Action khác phạm vi |
| Rule dành cho `invoice` nhận tài nguyên loại `document` | `NOT_APPLICABLE` | Loại resource không khớp |
| Rule cho `approver`, role đã xác minh là `viewer` | `NOT_APPLICABLE` | Điều kiện cho phép không đạt |
| Rule cho hóa đơn `pending`, trạng thái đã xác minh là `approved` | `NOT_APPLICABLE` nếu không có rule từ chối riêng | Điều kiện cho phép không đạt |
| Role chưa thể lấy do lỗi PIP | `INDETERMINATE` | Thiếu dữ liệu bắt buộc; không thể kết luận điều kiện đúng hay sai |
| Engine policy timeout hoặc lỗi xử lý | `INDETERMINATE` | Không có đánh giá đáng tin cậy |
| User cố truy cập tài nguyên tenant khác | `DENY` tại ranh giới tenant của ví dụ | Vi phạm điều kiện bảo mật bắt buộc |

Kết quả cụ thể phụ thuộc **cách viết policy và thuật toán đánh giá**. Một hệ thống có thể viết rule `DENY` tường minh cho trường hợp role không đủ hoặc resource không ở `pending`; khi đó kết quả sẽ là `DENY` thay vì `NOT_APPLICABLE`. Nhưng **không có quy tắc cấp quyền thì không được phép truy cập**, bất kể dùng cách biểu diễn nội bộ nào.

## 3. Rule, policy và quyết định cuối cùng là ba cấp khác nhau

Một authorization request có thể được đánh giá qua nhiều rule và nhiều policy:

```mermaid
flowchart TD
    A[Request: subject, action, resource, context] --> B[PEP xác thực và nạp thuộc tính tin cậy]
    B --> C[PDP tìm policy có target phù hợp]
    C --> D1[Rule đọc]
    C --> D2[Rule phê duyệt]
    C --> D3[Rule chặn thao tác nhạy cảm]
    D1 --> E[Kết hợp các kết quả]
    D2 --> E
    D3 --> E
    E --> F{Quyết định cuối}
    F -->|PERMIT| G[PEP tiếp tục nếu đáp ứng nghĩa vụ]
    F -->|DENY / NOT_APPLICABLE / INDETERMINATE| H[PEP không thực thi hành động]
```

### Cấp rule

Rule phê duyệt có thể trả `NOT_APPLICABLE` với yêu cầu đọc. Điều này **không ngăn** một rule đọc riêng trả `PERMIT` khi actor có quyền xem.

### Cấp policy

Policy chứa các rule. Nó cần một **combining algorithm** để quyết định kết quả dựa trên những rule phù hợp. Nếu **tất cả** các rule đều `NOT_APPLICABLE`, policy có thể trả `NOT_APPLICABLE`.

### Cấp PEP (Policy Enforcement Point)

API, service hoặc lớp truy cập dữ liệu phải chuyển kết quả PDP thành hành vi thực thi. Nếu không có **quyết định cuối `PERMIT` hợp lệ**, PEP phải chặn thao tác. `NOT_APPLICABLE` **không bao giờ** là lý do để “bỏ qua kiểm tra quyền” và tiếp tục.

Các trách nhiệm bổ sung:

- **PIP (Policy Information Point):** cung cấp danh tính, role, membership, trạng thái resource, owner/ACL và các thuộc tính ngữ cảnh từ nguồn đáng tin.
- **PAP (Policy Administration Point):** quản trị các rule/policy và phiên bản, xét duyệt thay đổi, tránh lỗ hổng khi thêm action hoặc endpoint mới.
- **PDP (Policy Decision Point):** đánh giá rule và kết hợp kết quả; trả lại hiệu lực cùng thông tin giải thích nội bộ.

## 4. Quyết định khi không có rule nào khớp

Giả sử dịch vụ hóa đơn có ba rule:

| Rule | Điều kiện khớp | Hiệu lực nếu khớp |
| --- | --- | --- |
| `D1` | Hóa đơn đang `frozen=true` và yêu cầu phê duyệt | `DENY` |
| `D2` | Người phê duyệt chính là người tạo hóa đơn | `DENY` |
| `P1` | Role `approver` tại đúng tenant, hóa đơn `pending`, số tiền trong hạn mức | `PERMIT` |

Đối với yêu cầu `invoice:approve`, nếu người dùng có role `viewer`, hóa đơn không bị khóa và không phải do người đó lập:

- D1: `NOT_APPLICABLE` vì hóa đơn không bị khóa.
- D2: `NOT_APPLICABLE` vì không tự phê duyệt.
- P1: `NOT_APPLICABLE` vì role không đủ.
- Kết hợp: `NOT_APPLICABLE` nếu không rule nào khác áp dụng.
- **Thực thi:** từ chối phê duyệt do **không có `PERMIT`**.

Nếu hóa đơn bị khóa nhưng role là `approver` và các điều kiện P1 đều đúng, D1 trả `DENY` trong khi P1 trả `PERMIT`. Khi chọn thuật toán **deny-overrides** thì kết quả cuối là `DENY`.

| Kết quả rule | Kết hợp theo **deny-overrides an toàn** minh họa | Hành động |
| --- | --- | --- |
| `NOT_APPLICABLE`, `NOT_APPLICABLE` | `NOT_APPLICABLE` | Chặn tại PEP |
| `NOT_APPLICABLE`, `PERMIT` | `PERMIT` | Có thể thực thi nếu không có ràng buộc khác |
| `NOT_APPLICABLE`, `DENY` | `DENY` | Chặn |
| `PERMIT`, `DENY` | `DENY` | Chặn |
| `NOT_APPLICABLE`, `INDETERMINATE` | `INDETERMINATE` | Chặn và ghi lỗi |
| `PERMIT`, `INDETERMINATE` | `INDETERMINATE` theo thiết kế minh họa | Chặn để tránh bỏ qua lỗi |
| `DENY`, `INDETERMINATE` | `DENY` theo thiết kế minh họa | Chặn |

**Lưu ý thuật toán:** Bảng trên định nghĩa **một bộ kết hợp đơn giản để minh họa**, không phải mọi chi tiết của thuật toán chuẩn XACML. Một số engine còn phân biệt loại `INDETERMINATE` theo hiệu lực tiềm năng của rule. `permit-overrides`, `first-applicable` hoặc các cách xử lý lỗi khác cho kết quả khác nhau; phải chọn thuật toán rõ ràng và thử xung đột, không suy ra từ thứ tự file policy.

### Vì sao “không áp dụng = cho phép” là lỗi nguy hiểm?

Giả sử middleware triển khai sai:

```ts
// SAI: Không có rule áp dụng vẫn cho request đi tiếp.
const evaluation = policyEngine.evaluate(request);
if (evaluation.effect === "DENY") return http(403);
return performSensitiveAction(); // NOT_APPLICABLE và INDETERMINATE bị lọt!
```

Khi xuất hiện một endpoint mới chưa được đưa vào policy, mọi rule cũ đều `NOT_APPLICABLE`. Đoạn mã trên sẽ cho phép endpoint chạy. Đây là một dạng **fail-open**.

Điều kiện thực thi đúng là **chỉ tiếp tục với `PERMIT` cuối cùng**:

```ts
const evaluation = policyEngine.evaluate(request);
if (evaluation.effect !== "PERMIT") {
  auditDecision(evaluation);
  return http(403);
}
return performSensitiveAction();
```

Đây là pseudocode; khi tích hợp, cần xác thực, xử lý lỗi đánh giá, bảo vệ giao dịch và kiểm tra quyền ở mọi đường gọi phù hợp. Trường hợp thiếu xác thực nên được xử lý riêng, thường là HTTP `401`.

## 5. Phân biệt `NOT_APPLICABLE` với kiểm tra tenant và quyền đối tượng

Không nên dùng `NOT_APPLICABLE` để che đậy một vi phạm bảo mật đã biết. Trong hệ thống nhiều tenant:

- Actor có thể là `admin` của tenant A nhưng chỉ là `viewer` tại tenant B.
- Hóa đơn `inv-B42` thuộc B; actor đang yêu cầu với tenant A.
- Server phải xác minh **tư cách thành viên tại tenant mục tiêu** và **tenant thực của hóa đơn** trước khi cho phép.

Trong chính sách minh họa, **tenant mismatch** hoặc membership không hợp lệ là `DENY` ở bước bảo vệ đầu vào. Nếu một policy nghiệp vụ dành riêng cho tenant A trả `NOT_APPLICABLE` khi xét tài nguyên của B, PEP **vẫn phải chặn** khi không có `PERMIT` hợp lệ từ một chính sách đã được thiết kế rõ cho B.

Quyền đối tượng cũng tương tự: một rule `document:read` của tài liệu D1 có thể không áp dụng với tài liệu D2. Điều đó không cho phép đọc D2. Phải kiểm tra **ID thực**, owner, ACL, group membership và quan hệ với đối tượng cụ thể; nếu không, API có nguy cơ **BOLA/IDOR** (đổi ID để xem dữ liệu người khác).

Lưu ý về dữ liệu tin cậy:

| Đầu vào | Dùng để quyết định thế nào? |
| --- | --- |
| JWT/phiên đã xác minh | Xác định actor; các claim quyền phải có nguồn và độ mới phù hợp |
| `role` hoặc `groups` trong request body | Không tin là quyền; truy vấn membership/role binding từ nguồn được server quản lý |
| `tenantId` từ URL/header | Là ngữ cảnh đích được chọn, phải kiểm tra membership và resource tenant |
| `resource.ownerId`, `resource.tenantId` | Nạp từ DB theo phạm vi và xác minh trước khi dùng |
| Trạng thái tài liệu, hạn mức hoặc ACL | Lấy dữ liệu đủ mới; lỗi không nạp được thì không tự cho phép |

Một rule `NOT_APPLICABLE` do **action khác phạm vi** là chuyện bình thường. Nhưng **thuộc tính bắt buộc không đọc được, sai kiểu hoặc không đáng tin** không được diễn giải như “điều kiện false” để vô tình bỏ qua một rule `DENY`.

## 6. Ví dụ TypeScript: trả `NOT_APPLICABLE` và kết hợp an toàn

Ví dụ sau tạo một PDP cho `invoice:approve`. Nó phân biệt **không thuộc phạm vi policy** với **không đủ quyền** và **không thể đánh giá do thiếu dữ liệu**. Code chỉ nhằm minh họa đánh giá policy: actor và hóa đơn phải được server xác thực/nạp từ nguồn đáng tin trước khi truyền vào.

```ts
type Effect =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Role = "viewer" | "approver";
type Membership = {
  tenantId: string;
  active: boolean;
  role: Role;
  approvalLimitCents: number;
};
type Subject = {
  id: string;
  active: boolean;
  membershipByTenant: Record<string, Membership | undefined>;
};
type Invoice = {
  type: "invoice";
  id: string;
  tenantId: string;
  status: "draft" | "pending" | "approved";
  createdBy: string;
  amountCents: number;
  frozen: boolean;
};
type PolicyRequest = {
  subject: Subject | null;
  action: string;
  activeTenantId: string;
  resource: Invoice | { type: string } | null;
};
type RuleResult = { effect: Effect; reason: string; rule?: string };
const result = (
  effect: Effect, reason: string, rule?: string
): RuleResult => ({ effect, reason, rule });

function combineDenyOverrides(evaluations: RuleResult[]): RuleResult {
  const explicitDeny = evaluations.find(x => x.effect === "DENY");
  if (explicitDeny) return explicitDeny;

  const unknown = evaluations.find(x => x.effect === "INDETERMINATE");
  if (unknown) return unknown; // Không cho PERMIT lấn át lỗi.

  const permit = evaluations.find(x => x.effect === "PERMIT");
  if (permit) return permit;

  return result("NOT_APPLICABLE", "NO_MATCHING_RULE");
}

function evaluateInvoiceApprove(req: PolicyRequest): RuleResult {
  // Policy này KHÔNG định nghĩa các action hoặc resource type khác.
  if (req.action !== "invoice:approve" ||
      (req.resource !== null && req.resource.type !== "invoice")) {
    return result("NOT_APPLICABLE", "POLICY_TARGET_MISMATCH");
  }

  if (!req.subject) return result("DENY", "NO_AUTHENTICATED_SUBJECT");
  if (typeof req.subject.id !== "string" ||
      req.subject.id.length === 0 ||
      typeof req.subject.active !== "boolean") {
    return result("INDETERMINATE", "INVALID_SUBJECT_ATTRIBUTES");
  }
  if (!req.subject.active) return result("DENY", "INACTIVE_SUBJECT");
  if (!req.resource || req.resource.type !== "invoice") {
    return result("INDETERMINATE", "RESOURCE_MISSING");
  }

  // Kiểm tra dữ liệu runtime; kiểu TypeScript không bảo vệ JSON đầu vào.
  const invoice = req.resource as Invoice;
  const tenantId = req.activeTenantId;
  if (typeof tenantId !== "string" || tenantId.length === 0 ||
      typeof invoice.id !== "string" || invoice.id.length === 0 ||
      typeof invoice.tenantId !== "string" ||
      typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountCents) ||
      invoice.amountCents < 0) {
    return result("INDETERMINATE", "INVALID_RESOURCE_ATTRIBUTES");
  }

  // Ranh giới tenant là kiểm tra bắt buộc, không bỏ qua vì N/A.
  if (invoice.tenantId !== tenantId) {
    return result("DENY", "TENANT_MISMATCH");
  }
  if (!req.subject.membershipByTenant ||
      typeof req.subject.membershipByTenant !== "object") {
    return result("INDETERMINATE", "MEMBERSHIP_DATA_UNAVAILABLE");
  }
  const member = req.subject.membershipByTenant[tenantId];
  if (!member) {
    return result("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (typeof member.active !== "boolean" ||
      typeof member.tenantId !== "string") {
    return result("INDETERMINATE", "INVALID_MEMBERSHIP_ATTRIBUTES");
  }
  if (!member.active || member.tenantId !== tenantId) {
    return result("DENY", "NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!Number.isSafeInteger(member.approvalLimitCents) ||
      member.approvalLimitCents < 0 ||
      (member.role !== "viewer" && member.role !== "approver") ||
      !["draft", "pending", "approved"].includes(invoice.status)) {
    return result("INDETERMINATE", "INVALID_POLICY_ATTRIBUTES");
  }

  // Chỉ các rule thực sự khớp mới có effect PERMIT/DENY.
  const evaluations: RuleResult[] = [
    invoice.frozen
      ? result("DENY", "FROZEN", "D1")
      : result("NOT_APPLICABLE", "NOT_FROZEN", "D1"),
    invoice.createdBy === req.subject.id
      ? result("DENY", "SELF_APPROVAL", "D2")
      : result("NOT_APPLICABLE", "NOT_CREATOR", "D2"),
    member.role === "approver" &&
    invoice.status === "pending" &&
    invoice.amountCents <= member.approvalLimitCents
      ? result("PERMIT", "APPROVER_WITHIN_LIMIT", "P1")
      : result("NOT_APPLICABLE", "ALLOW_CONDITION_NOT_MET", "P1"),
  ];

  return combineDenyOverrides(evaluations);
}

function evaluateSafely(req: PolicyRequest): RuleResult {
  try {
    return evaluateInvoiceApprove(req);
  } catch {
    // Lỗi engine/thuộc tính ở runtime không bao giờ tạo ra PERMIT.
    return result("INDETERMINATE", "POLICY_EVALUATION_ERROR");
  }
}

function mayExecute(decision: RuleResult): boolean {
  // Đây là quy tắc của PEP: CHỈ chấp nhận PERMIT cuối cùng.
  return decision.effect === "PERMIT";
}
```

**Giới hạn của ví dụ:** Kết quả `NOT_APPLICABLE` khi action/resource type khác target cho phép **bộ chọn policy** tiếp tục xét policy khác. Bản thân `mayExecute` phải nhận **quyết định cuối đã kết hợp tất cả policy có thẩm quyền**, không được nhận một `PERMIT` đơn lẻ rồi bỏ qua các rule `DENY` còn lại. Hạn mức và số tiền dùng đơn vị nhỏ nhất (cent trong tên biến minh họa) và số nguyên an toàn; với tiền đồng có thể dùng đơn vị đồng nhất quán để tránh lỗi số thực.

Trong hệ thống thực, cần bổ sung kiểm tra schema đầy đủ, phát hiện lỗi PIP/PDP, thời gian hiệu lực của membership, nguồn thuộc tính và giao dịch khi cập nhật. Một service có thể quản lý nhiều action, nhưng mỗi action vẫn phải có ràng buộc quyền rõ ràng, kể cả các nhánh export, import, job nền và API nội bộ.

### PEP xử lý kết quả thế nào?

```ts
// Pseudocode của endpoint sau bước xác thực và nạp resource tin cậy.
const d = evaluateSafely(facts);
auditAuthorizationDecision({
  subjectId: facts.subject?.id,
  action: facts.action,
  resourceId: facts.resource && "id" in facts.resource
    ? facts.resource.id
    : undefined,
  effect: d.effect,
  reason: d.reason,
  rule: d.rule,
});

if (!mayExecute(d)) {
  return http(403);
}

// Nếu phải ghi, bảo vệ lại quyền và trạng thái tại thời điểm commit.
return approveInvoiceWithTransactionGuards(facts);
```

Với người chưa xác thực, API nên xử lý `401` trước khi đánh giá PDP. Nếu resource không tồn tại hoặc không thuộc phạm vi tenant, API có thể trả `404` theo chính sách tiết lộ thông tin. `NOT_APPLICABLE` là **khái niệm đánh giá policy**, không phải mã trạng thái HTTP.

## 7. Những trường hợp dễ biến `NOT_APPLICABLE` thành lỗ hổng

| Tình huống | Nguyên nhân kỹ thuật | Cách phòng ngừa |
| --- | --- | --- |
| API chỉ chặn `DENY`, cho qua mọi kết quả khác | `NOT_APPLICABLE` bị hiểu ngầm là cho phép | PEP chỉ thực thi nếu quyết định cuối `PERMIT` |
| Endpoint mới chưa có policy | Tất cả rule cũ không áp dụng | Deny by default; yêu cầu đăng ký action mới, kiểm thử và review |
| Role người dùng không khớp nhưng không có rule từ chối | Rule cấp quyền trả `NOT_APPLICABLE` | Không có `PERMIT` thì chặn, kể cả khi chưa có explicit deny |
| Policy giới hạn tenant A; yêu cầu nhắm tenant B | Dựa vào target mismatch của một policy để bỏ qua kiểm tra tenant | Cưỡng chế tenant membership và resource scope tại PEP/service |
| Thiếu thuộc tính nhóm/quyền nhưng engine giả định “false” | Lỗi dữ liệu bị biến thành không áp dụng | Phân biệt `INDETERMINATE`, fail closed và cảnh báo |
| Policy cho `read` được tái sử dụng để xét `update` | Sai phạm vi action | Mỗi action được ánh xạ tới policy/permission tương ứng |
| Nhiều policy độc lập trả kết quả khác nhau | Bộ kết hợp tùy tiện, một `PERMIT` che `DENY` | Định nghĩa thuật toán xử lý xung đột, có test cho mọi cặp kết quả |
| Kiểm tra chỉ ở UI hoặc API gateway | Đường gọi trực tiếp qua service/worker không có PEP | Tập trung cưỡng chế tại điểm kiểm soát không thể bỏ qua |

Ví dụ lỗ hổng truy cập cấp đối tượng (**BOLA/IDOR**): User có quyền đọc `document-10`, đổi ID request sang `document-11` của người khác. Rule chỉ gán quyền trên `document-10` có thể trả `NOT_APPLICABLE` đối với `document-11`. Nếu API xem kết quả này là “không cần kiểm tra”, user sẽ đọc được tài liệu của người khác.

## 8. Quản lý policy và xử lý thay đổi

Để hạn chế khoảng trống chính sách, mỗi quyền cần có danh mục action, loại tài nguyên và phạm vi rõ ràng. Ví dụ:

| Action | Resource type | Phạm vi cần kiểm tra | Chính sách áp dụng |
| --- | --- | --- | --- |
| `invoice:read` | `invoice` | Tenant, quyền đối tượng và khả năng xem trường dữ liệu | Policy đọc |
| `invoice:approve` | `invoice` | Tenant, vai trò duyệt, trạng thái, hạn mức, người lập | Policy phê duyệt |
| `invoice:export` | `invoice` / danh sách | Tenant, phạm vi bản ghi, quyền export | Policy export |
| `invoice:cancel` | `invoice` | Tenant, trạng thái và quyền hủy | Policy hủy |

Nếu một action mới chưa có policy tương ứng, **không có rule nào khớp** là tín hiệu cần thiết kế quyền, không phải lý do bật tính năng cho mọi người dùng đã đăng nhập.

Khi thay đổi rule:

1. Ghi rõ **target** mới: action, loại resource, tenant hoặc trạng thái nào được bao phủ.
2. Xem lại **độ bao phủ**: trường hợp từng `NOT_APPLICABLE` có chuyển thành `PERMIT` hay `DENY` không?
3. Kiểm thử lại quy tắc **kết hợp** khi có nhiều policy, nhất là explicit deny.
4. Phát hành với **policyVersion**, người phê duyệt, khả năng rollback và số liệu về tỷ lệ `PERMIT`/`DENY`/`NOT_APPLICABLE`/`INDETERMINATE`.
5. Làm mới cache quyền hoặc cấu hình khi policy thay đổi, theo yêu cầu thu hồi quyền.

Nhật ký đánh giá có thể bao gồm `timestamp`, `requestId`, `subjectId`, `tenantId`, `action`, `resourceType/resourceId`, `policyVersion`, `effect`, `reason`, `matchedRule` và **kết quả thực thi**. Ghi cả `NOT_APPLICABLE` giúp phát hiện endpoint mới hoặc rule sai target; ghi riêng `INDETERMINATE` giúp nhận diện PIP/PDP hỏng. Không lưu access token, mật khẩu, toàn bộ payload hay chi tiết nhạy cảm không cần thiết. Mã lý do quá cụ thể về dữ liệu tenant khác chỉ nên nằm trong log nội bộ được bảo vệ.

## 9. Kiểm thử `NOT_APPLICABLE` có hệ thống

Giả sử policy phê duyệt ở mục 6. Lan là thành viên hoạt động của tenant A với role `approver`, hạn mức **25 triệu**, tài khoản hoạt động. Hóa đơn `inv-A1` thuộc tenant A, do Minh lập, giá trị 18 triệu, `pending`, `frozen=false`. Hãy kiểm thử từng trường hợp sau:

| Ca | Điều kiện thay đổi | Kết quả PDP của policy minh họa | PEP có được thực hiện? |
| --- | --- | --- | --- |
| 1 | Request `invoice:approve` cho `inv-A1` | `PERMIT` | Có, nếu điều kiện còn đúng khi ghi |
| 2 | Request `invoice:read` (ngoài target) | `NOT_APPLICABLE` | Không dựa trên policy này; cần quyết định cuối từ policy đọc |
| 3 | Tài nguyên loại `document`, action `invoice:approve` | `NOT_APPLICABLE` | Không khi không có policy cho phép hợp lệ |
| 4 | Role Lan đổi thành `viewer`; không có deny rule nào khác khớp | `NOT_APPLICABLE` | Không |
| 5 | Hóa đơn ở trạng thái `approved` | `NOT_APPLICABLE` nếu không có rule từ chối khác | Không |
| 6 | Hóa đơn `frozen=true`, các điều kiện P1 còn đúng | `DENY` | Không |
| 7 | Người lập đổi thành Lan, P1 còn đúng | `DENY` | Không |
| 8 | Hóa đơn 35 triệu, hạn mức chỉ 25 triệu | `NOT_APPLICABLE` | Không |
| 9 | Hóa đơn thuộc B nhưng request đặt tenant A | `DENY` | Không |
| 10 | Membership tenant A bị thu hồi | `DENY` | Không |
| 11 | Không nạp được tài nguyên cần đánh giá | `INDETERMINATE` | Không |
| 12 | `amountCents` không có hoặc không là số nguyên hợp lệ | `INDETERMINATE` | Không |
| 13 | PIP lỗi, không xác định được role/limits | `INDETERMINATE` theo xử lý lỗi phù hợp | Không |
| 14 | Action mới `invoice:force-approve` chưa được định nghĩa | `NOT_APPLICABLE` | Không |

**Điểm cần thử kỹ:** với ca 2, policy `invoice:approve` trả `NOT_APPLICABLE` **không có nghĩa** user bị cấm đọc theo toàn bộ hệ thống; một policy `invoice:read` độc lập có thể cho phép. Cũng không có nghĩa được phép đọc nếu không tìm thấy policy đọc. Chỉ **quyết định cuối cùng** sau khi kết hợp đúng policy mới quyết định hành vi PEP.

Các cấp kiểm thử nên gồm:

- **Unit test PDP:** tạo tập dữ liệu tối thiểu cho target mismatch, điều kiện không khớp, explicit deny, input thiếu, lỗi và các tổ hợp `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE`.
- **Integration test API/DB:** gọi API với principal có cùng role nhưng khác tenant hoặc quyền đối tượng; thử thay ID trong URL, body, GraphQL và export; đảm bảo kết quả không `PERMIT` thì không có thao tác trái quyền.
- **Contract test PEP:** kiểm chứng rằng chỉ `PERMIT` cuối cùng mới đi qua; giả lập `NOT_APPLICABLE`, `INDETERMINATE` và lỗi policy để xác nhận fail closed.
- **Regression test khi thêm action/policy:** action mới mặc định bị chặn trước khi có rule, thuật toán kết hợp không bị đổi ngầm khi thêm policy.
- **Kiểm tra cache/đồng thời:** đổi role, thu hồi ACL, khóa hóa đơn giữa bước PDP và commit; đáp ứng hợp đồng hiệu lực thu hồi của ứng dụng.

Đừng viết test chỉ khẳng định “hàm trả như đang được code”. Bảng kỳ vọng phải xuất phát từ quy tắc quyền nghiệp vụ, kèm xác minh tài nguyên thực không bị đọc/sửa trái phép.

## 10. Bài tập vận dụng

Giả sử hệ thống có ba policy:

- **`P-READ`:** chỉ xét `document:read`; trả `PERMIT` khi user có ACL đọc tài liệu, ngược lại `NOT_APPLICABLE`.
- **`P-UPDATE`:** chỉ xét `document:update`; trả `PERMIT` khi user là editor của đúng tenant và có quyền sửa tài liệu chưa khóa, ngược lại `NOT_APPLICABLE`.
- **`P-BLOCK`:** trả `DENY` khi tài liệu bị khóa và action là `document:update`; trong các trường hợp khác trả `NOT_APPLICABLE`.

Sử dụng thuật toán kết hợp deny-overrides như mục 4 và mặc định từ chối tại PEP. Hãy xác định kết quả cuối cùng:

1. User có ACL đọc gọi `document:read` lên tài liệu đang hoạt động.
2. User có ACL đọc nhưng không có quyền sửa gọi `document:update`.
3. Editor có quyền sửa gọi `document:update` lên tài liệu bị khóa.
4. Một request gọi `document:archive` nhưng chưa có policy nào cho action này.
5. Một policy cho `PERMIT` nhưng PIP khác báo `INDETERMINATE` vì lỗi thuộc tính bắt buộc.
6. User tại tenant A cố đọc tài liệu tenant B mà không có quyền chia sẻ liên tenant.

**Đáp án tham khảo:**

| Câu | Kết quả | Diễn giải |
| --- | --- | --- |
| 1 | `PERMIT` | `P-READ` khớp; các policy còn lại không áp dụng |
| 2 | `NOT_APPLICABLE` → chặn | Không policy cho phép `update`; quyền `read` không thay thế |
| 3 | `DENY` | `P-BLOCK` từ chối và thắng `PERMIT` từ `P-UPDATE` |
| 4 | `NOT_APPLICABLE` → chặn | Action mới chưa có policy, áp dụng deny by default tại PEP |
| 5 | `INDETERMINATE` → chặn theo combiner minh họa | Không dùng `PERMIT` để che lỗi thuộc tính bắt buộc |
| 6 | `DENY` tại ranh giới tenant; chặn | Không được dùng `NOT_APPLICABLE` để bỏ kiểm tra tenant/đối tượng |

## 11. Ghi nhớ

**`NOT_APPLICABLE` là “chính sách này không đưa ra quyết định cho yêu cầu”, không phải “được phép”.** Phân biệt nó với `DENY` và `INDETERMINATE` giúp hệ thống kết hợp rule đúng, giải thích nguyên nhân và phát hiện khoảng trống policy. Authorization hiệu quả cần dữ liệu **subject/action/resource/context** đáng tin, quyền RBAC/ABAC/ACL gắn đúng tenant và đối tượng, thuật toán kết hợp được công bố rõ và PEP luôn **chỉ thực thi khi có quyết định cuối `PERMIT`**. Khi không có rule phù hợp, khi dữ liệu thiếu hoặc khi policy lỗi, hành động nhạy cảm phải được chặn và ghi nhận để kiểm toán.
