# Policy quyết định ra sao

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **policy (chính sách phân quyền)** biến thông tin về **chủ thể, hành động, tài nguyên và ngữ cảnh** thành một quyết định có thể thực thi như thế nào.
2. Phân biệt các bước **tìm chính sách áp dụng**, **đánh giá điều kiện**, **xử lý xung đột**, **mặc định từ chối** và **cưỡng chế quyết định**.
3. Hiểu sự phối hợp giữa **PEP, PDP, PIP, PAP**, cũng như vai trò của RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant.
4. Đọc và triển khai ví dụ policy minh bạch, kiểm tra được; nhận diện các điểm dễ gây cấp quyền quá mức.
5. Xây dựng bảng kiểm thử, nhật ký kiểm toán và quy trình cập nhật chính sách an toàn.

## 1. Policy là quy tắc để trả lời một câu hỏi cụ thể

**Authentication (xác thực)** kiểm tra một yêu cầu đang đại diện cho ai. **Authorization (phân quyền)** kiểm tra chủ thể đó **có được phép** thực hiện một hành động trên một tài nguyên trong ngữ cảnh hiện tại hay không. Một phiên đăng nhập hoặc JWT hợp lệ tự nó không bảo đảm quyền đọc, sửa, phê duyệt hay xóa một đối tượng.

**Authorization policy** là tập quy tắc mô tả **khi nào cho phép, khi nào từ chối**. Quy tắc có thể dựa trên:

- **RBAC:** vai trò của người dùng, chẳng hạn `approver` hoặc `viewer`, thường gắn với tenant hoặc phạm vi tổ chức.
- **ABAC:** thuộc tính của chủ thể, tài nguyên, thao tác và ngữ cảnh, chẳng hạn hạn mức phê duyệt, trạng thái phiếu, thời điểm hoặc rủi ro.
- **Quyền cấp đối tượng (ACL/quan hệ):** quyền đối với **một bản ghi** cụ thể, chẳng hạn chủ sở hữu tài liệu hoặc người được chia sẻ đích danh.
- **Ranh giới tenant:** chủ thể có tư cách thành viên phù hợp và tài nguyên thuộc tenant nào.

Ví dụ, trong hệ thống kế toán nhiều công ty: **Lan có được phê duyệt phiếu chi `inv-82` của công ty A không?** Câu trả lời không đến từ tên Lan hay việc Lan đã đăng nhập, mà từ chính sách kết hợp vai trò tại A, trạng thái phiếu, hạn mức, quan hệ người lập/người duyệt và các điều kiện khóa giao dịch.

Có thể xem một yêu cầu quyết định quyền là:

```text
authorize(subject, action, resource, context) -> decision

subject  = Lan, thành viên tenant A, vai trò approver, hạn mức 25 triệu
action   = invoice:approve
resource = inv-82, tenant A, 18 triệu, pending, người lập Minh
context  = tenant A đang được chọn, giao dịch chưa bị đóng băng
decision = PERMIT (nếu mọi điều kiện áp dụng đều thỏa)
```

**Quyết định** và **thực thi** là hai bước khác nhau: policy có thể trả `PERMIT`, nhưng chỉ API/service thực hiện hành động sau khi nhận và kiểm tra kết quả mới thực sự bảo vệ dữ liệu.

## 2. Một quyết định cần đầu vào nào và nguồn nào đáng tin?

| Thành phần | Ví dụ thuộc tính | Nguồn tin cậy điển hình |
| --- | --- | --- |
| **Subject (chủ thể)** | `subject.id`, tài khoản bị khóa hay chưa, thành viên tenant, vai trò, hạn mức | Phiên/token đã được xác thực; cơ sở dữ liệu tài khoản và membership do server đọc |
| **Action (hành động)** | `invoice:read`, `invoice:approve`, `invoice:cancel` | Hành động cố định mà endpoint/service đang xử lý; không dùng `action` tự khai trong body để thay quyền |
| **Resource (tài nguyên)** | `invoice.id`, `tenantId`, `createdBy`, `amount`, `status`, `frozen` | Bản ghi thực được nạp từ DB theo phạm vi tenant đã kiểm tra |
| **Context (ngữ cảnh)** | Tenant hoạt động, thời gian, thiết bị, phiên, cờ tạm khóa, môi trường | Kết hợp thông tin từ request với kiểm chứng phía server và hệ thống policy |

Hai nguyên tắc quan trọng:

**Thứ nhất, thuộc tính dùng để cấp quyền phải được kiểm chứng.** Client có thể gửi `tenantId=A`, `role=admin` hoặc `ownerId=Lan`, nhưng đó chỉ là dữ liệu đầu vào. Server phải xác minh người dùng thực sự thuộc tenant A, có đúng vai trò và tài nguyên thực sự thuộc tenant được chọn. Một header `X-Tenant-Id` không tự chứng minh tư cách thành viên.

**Thứ hai, kiểm tra phải gắn với đối tượng thực.** Quyền `invoice:approve` không có nghĩa là được phê duyệt mọi hóa đơn. Khi xử lý ID trong URL, server phải nạp đúng đối tượng, kiểm tra tenant, trạng thái và các thuộc tính của đối tượng đó. Nếu chỉ kiểm tra vai trò rồi truy xuất theo ID do client đưa, hệ thống dễ gặp **BOLA/IDOR (Broken Object Level Authorization/Insecure Direct Object Reference)**.

Một đối tượng có thể được chia sẻ hợp lệ xuyên tenant, nhưng khi đó hệ thống cần **quy tắc chia sẻ riêng, tường minh** và dữ liệu quan hệ đã được kiểm chứng. Không nên tạo ngoại lệ ngầm bằng cách bỏ qua kiểm tra tenant.

## 3. Luồng ra quyết định từ request đến hành động

Một luồng thực thi có thể mô tả như sau:

```mermaid
flowchart TD
    A[Client yêu cầu thao tác] --> B[PEP: xác thực và xác định action]
    B --> C{Danh tính hợp lệ?}
    C -->|Không| U[401 / từ chối]
    C -->|Có| D[PIP: nạp membership, tài nguyên, thuộc tính]
    D --> E{Tài nguyên và tenant hợp lệ?}
    E -->|Không| N[403 hoặc 404 theo chính sách]
    E -->|Có| F[PDP: tìm và đánh giá các quy tắc]
    F --> G[Giải quyết xung đột và mặc định từ chối]
    G --> H{Quyết định cuối cùng}
    H -->|DENY| I[PEP từ chối và ghi nhận]
    H -->|PERMIT| J[PEP cưỡng chế điều kiện kèm theo]
    J --> K[Thực thi thao tác có bảo vệ tại DB]
    K --> L[Trả kết quả và kiểm toán]
```

Các thành phần thường gặp:

| Ký hiệu | Tên | Trách nhiệm |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Điểm chặn, yêu cầu quyết định quyền và **bắt buộc thực thi** `PERMIT`/`DENY`; thường nằm ở controller, service hay lớp dữ liệu |
| **PDP** | Policy Decision Point | Đánh giá policy từ dữ liệu đã kiểm chứng; trả kết quả và mã lý do |
| **PIP** | Policy Information Point | Cung cấp các thuộc tính cần cho quyết định như role trong tenant, ACL, trạng thái giao dịch |
| **PAP** | Policy Administration Point | Nơi quản trị, rà soát, phiên bản hóa và phát hành policy |

Quy trình thường có tám bước:

1. **Nhận diện chủ thể:** xác minh phiên/token, thời hạn, ràng buộc danh tính. Nếu chưa xác thực hợp lệ, API thường trả `401`.
2. **Xác định hành động nghiệp vụ:** chọn đúng quyền mà endpoint cần, ví dụ `invoice:approve`, chứ không chỉ dựa vào phương thức HTTP.
3. **Nạp tài nguyên và phạm vi:** lấy đối tượng theo ID và tenant được chọn; xác minh membership. Đối tượng ngoài phạm vi có thể được biểu diễn như `404` để tránh tiết lộ tồn tại.
4. **Thu thập thuộc tính:** lấy vai trò tenant, hạn mức, chủ sở hữu/người lập, trạng thái, ACL và ngữ cảnh từ nguồn đáng tin.
5. **Đánh giá quy tắc:** xét những rule có điều kiện khớp với yêu cầu.
6. **Kết hợp kết quả:** xử lý nhiều rule cùng áp dụng, các xung đột cho phép/từ chối, hoặc trường hợp không rule nào khớp.
7. **Cưỡng chế:** chỉ thực hiện thao tác nếu kết quả cuối là `PERMIT`; áp dụng các nghĩa vụ bổ sung nếu policy yêu cầu.
8. **Ghi nhận:** lưu quyết định, phiên bản chính sách và kết quả thao tác thực tế để có thể kiểm toán, gỡ lỗi.

**Lưu ý về HTTP:** `401` thường biểu thị thiếu xác thực hợp lệ; `403` thường biểu thị yêu cầu không đủ quyền. `404` có thể được chọn để che giấu sự tồn tại của tài nguyên bị cấm xem. Chính sách tiết lộ thông tin phải nhất quán; mã HTTP không thể thay thế kiểm tra quyền.

## 4. Rule khớp thế nào? Quy tắc nào thắng?

Một **rule** thường gồm: tên/ID, phạm vi áp dụng, điều kiện `when` và hiệu lực `effect`. Trong ví dụ đơn giản này, rule trả `PERMIT` hoặc `DENY` nếu điều kiện khớp; nếu không khớp thì là `NOT_APPLICABLE` (không áp dụng).

Giả sử yêu cầu là phê duyệt phiếu chi, với các quy tắc:

| ID | Điều kiện | Hiệu lực nếu khớp | Ý nghĩa |
| --- | --- | --- | --- |
| `G1` | Chủ thể không xác thực, bị đình chỉ, không có membership hoạt động tại tenant, hoặc phiếu thuộc tenant khác | `DENY` | Hàng rào bắt buộc, không được bỏ qua |
| `D1` | Phiếu đang bị đóng băng (`frozen=true`) | `DENY` | Chặn thao tác dù người dùng có quyền |
| `D2` | Người phê duyệt cũng là người lập phiếu | `DENY` | Tách biệt nhiệm vụ |
| `P1` | `action=invoice:approve`; role tại tenant là `approver`; phiếu `pending`; số tiền nằm trong hạn mức | `PERMIT` | Cho phép trong điều kiện nghiệp vụ |
| Mặc định | Không rule cho phép nào khớp | `DENY` | Không tự mở quyền cho yêu cầu chưa định nghĩa |

**Quy tắc kết hợp (combining algorithm)** cần được mô tả rõ. Ví dụ chọn **deny-overrides**: nếu có ít nhất một rule từ chối áp dụng thì quyết định cuối là `DENY`, kể cả khi rule cho phép cũng khớp. Nếu không có rule từ chối và có ít nhất một rule cho phép thì `PERMIT`. Nếu không rule nào áp dụng thì `DENY`.

```text
Các kết quả rule        Quyết định theo deny-overrides
-----------------------------------------------------
PERMIT, NOT_APPLICABLE  PERMIT
PERMIT, DENY            DENY
DENY                    DENY
NOT_APPLICABLE          DENY (mặc định)
Lỗi/thiếu dữ liệu cần thiết DENY (fail closed)
```

Thứ tự viết rule không nên vô tình trở thành thứ tự cấp quyền. Nếu dùng cơ chế “rule đầu tiên khớp thắng”, hãy ghi rõ và kiểm thử thứ tự ưu tiên. Các cơ chế khác như permit-overrides hoặc first-applicable có thể hữu ích trong những bài toán khác nhưng **không tương đương** deny-overrides: chọn sai thuật toán sẽ thay đổi quyền thực tế.

Trong một số policy engine, kết quả **nội bộ** có thể bao gồm `NOT_APPLICABLE` và `INDETERMINATE` (không đánh giá được vì lỗi hoặc thiếu dữ liệu). Đây không phải là lý do để server cho phép truy cập. Ở ranh giới thực thi, cơ chế mặc định an toàn thường ánh xạ các trường hợp không thể xác nhận quyền sang **từ chối**; đồng thời ghi lý do và cảnh báo phù hợp.

### Ví dụ theo vết quyết định

Giả sử Lan có membership `approver` tại tenant A, hạn mức **25 triệu đồng**. Phiếu `inv-82` thuộc tenant A, đang `pending`, giá trị **18 triệu đồng**, do Minh lập và `frozen=false`.

1. G1 không chặn: Lan được xác thực, membership còn hiệu lực và phiếu thuộc A.
2. D1 không khớp: phiếu không bị đóng băng.
3. D2 không khớp: Lan khác người lập phiếu.
4. P1 khớp: đúng action, đúng vai trò, đúng trạng thái và nằm trong hạn mức.
5. PDP trả `PERMIT`; PEP chỉ tiến hành phê duyệt sau khi giữ an toàn điều kiện ghi.

Nếu phiếu bị đổi thành `frozen=true` thì cả **D1 và P1** đều có thể khớp, nhưng kết quả cuối là **`DENY`**. Nếu số tiền tăng lên 35 triệu thì P1 không khớp và kết quả cũng **`DENY`**. Nếu Lan chuyển sang tenant B nhưng vẫn gọi phê duyệt `inv-82` của A thì hàng rào G1 từ chối trước khi xét hạn mức.

## 5. Ví dụ TypeScript: Policy Decision Point có mặc định từ chối

Ví dụ sau mô phỏng quy tắc phê duyệt vừa trình bày. Dữ liệu `Subject`, `Membership` và `Invoice` **phải được server lấy từ nguồn tin cậy**, không được tạo trực tiếp từ các trường `role`, `approvalLimit` hoặc `frozen` do client gửi. Hạn mức/số tiền được biểu diễn bằng **số nguyên đồng hoặc đơn vị tiền nhỏ nhất**, tránh sai số số thực.

```ts
type Role = "viewer" | "approver";
type Effect = "PERMIT" | "DENY";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimit: number; // Số nguyên theo đơn vị tiền đã thống nhất.
};

type Subject = {
  id: string;
  suspended: boolean;
  memberships: Record<string, Membership | undefined>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  amount: number;
  status: "draft" | "pending" | "approved";
  frozen: boolean;
};

type AuthorizationRequest = {
  subject: Subject | null;
  action: string;
  invoice: Invoice;
  activeTenantId: string;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
  matchedRule?: string;
};

type Facts = {
  subject: Subject;
  membership: Membership;
  invoice: Invoice;
};

type Rule = {
  id: string;
  effect: Effect;
  matches: (facts: Facts) => boolean;
};

const POLICY_VERSION = "invoice-approval-v1";

const rules: Rule[] = [
  {
    id: "D1_FROZEN",
    effect: "DENY",
    matches: ({ invoice }) => invoice.frozen,
  },
  {
    id: "D2_SELF_APPROVAL",
    effect: "DENY",
    matches: ({ subject, invoice }) => invoice.createdBy === subject.id,
  },
  {
    id: "P1_APPROVER_WITHIN_LIMIT",
    effect: "PERMIT",
    matches: ({ membership, invoice }) =>
      membership.role === "approver" &&
      invoice.status === "pending" &&
      invoice.amount <= membership.approvalLimit,
  },
];

function decide(
  effect: Effect,
  reason: string,
  matchedRule?: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION, matchedRule };
}

function authorizeInvoice(request: AuthorizationRequest): Decision {
  const { subject, action, invoice, activeTenantId } = request;

  // Hàng rào G1: xác thực, tenant và membership là tiền điều kiện.
  if (!subject) return decide("DENY", "UNAUTHENTICATED");
  if (typeof subject.id !== "string" || subject.id.length === 0 ||
      typeof subject.suspended !== "boolean") {
    return decide("DENY", "INVALID_POLICY_ATTRIBUTES");
  }
  if (subject.suspended) return decide("DENY", "ACCOUNT_SUSPENDED");
  if (invoice.tenantId !== activeTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }

  const membership = subject.memberships[activeTenantId];
  if (!membership || !membership.active ||
      membership.tenantId !== activeTenantId) {
    return decide("DENY", "NO_ACTIVE_MEMBERSHIP");
  }

  // Từ chối action chưa được policy này khai báo.
  if (action !== "invoice:approve") {
    return decide("DENY", "ACTION_NOT_SUPPORTED");
  }

  // Đảm bảo các giá trị từ PIP hợp lệ trước khi xét policy.
  if (typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amount) || invoice.amount < 0 ||
      !Number.isSafeInteger(membership.approvalLimit) ||
      membership.approvalLimit < 0) {
    return decide("DENY", "INVALID_POLICY_ATTRIBUTES");
  }

  const facts: Facts = { subject, membership, invoice };
  try {
    const applicable = rules.filter(rule => rule.matches(facts));

    // deny-overrides: rule từ chối luôn được ưu tiên.
    const blocked = applicable.find(rule => rule.effect === "DENY");
    if (blocked) return decide("DENY", "EXPLICIT_DENY", blocked.id);

    const permitted = applicable.find(rule => rule.effect === "PERMIT");
    if (permitted) return decide("PERMIT", "RULE_MATCHED", permitted.id);

    return decide("DENY", "NO_PERMIT_RULE");
  } catch {
    // Không biến lỗi tính toán policy thành quyền truy cập.
    return decide("DENY", "POLICY_EVALUATION_ERROR");
  }
}
```

Đây là **một policy minh họa có phạm vi hẹp**: chỉ xét `invoice:approve`. Nó không tự cấp quyền đọc, cập nhật hay quản trị phiếu chi. Nếu cần thêm action, phải định nghĩa rule mới với kiểm thử riêng. `DENY` với `UNAUTHENTICATED` trong hàm là quyết định nội bộ; PEP có thể ánh xạ sang HTTP `401`. Các mã lý do chi tiết chỉ dành cho log nội bộ khi chúng có thể tiết lộ thông tin nhạy cảm.

Trong ứng dụng thực, mã kiểm tra phải đi cùng luồng thực thi ở server:

```ts
// Pseudocode: các hàm phụ thuộc kiến trúc dự án.
async function approveInvoiceHandler(request) {
  const identity = await verifySession(request);  // Không tin userId trong body.
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const subject = await loadTrustedSubjectAndMemberships(identity.id);
  const invoice = await db.invoices.findFirst({
    where: { id: request.params.invoiceId, tenantId },
  });
  if (!invoice) return http(404);

  const decision = authorizeInvoice({
    subject,
    action: "invoice:approve",
    invoice,
    activeTenantId: tenantId,
  });
  auditAuthorizationDecision(identity.id, invoice.id, decision);
  if (decision.effect !== "PERMIT") return http(403);

  // Trong transaction: kiểm tra lại trạng thái và các tiền điều kiện
  // có thể thay đổi giữa lúc đánh giá quyền và lúc ghi vào DB.
  return approveWithRevalidatedGuards(subject, invoice, tenantId);
}
```

Hàm handler chỉ là **pseudocode định hướng**, vì các hàm xác thực, DB, audit và giao dịch cần triển khai trong ứng dụng cụ thể. Với thao tác ghi nhạy cảm, cần bảo vệ cả thời điểm thực hiện: tài khoản có thể bị thu hồi quyền hoặc phiếu bị đóng băng sau khi PDP quyết định nhưng trước khi cập nhật (**TOCTOU – time of check to time of use**). Có thể dùng giao dịch, điều kiện cập nhật theo trạng thái/phiên bản và cơ chế tái kiểm tra quyền phù hợp. **`PERMIT` không đồng nghĩa giao dịch đã commit thành công.**

## 6. Policy kết hợp RBAC, ABAC, quyền đối tượng và tenant như thế nào?

Việc gọi `role === "admin"` ở một vị trí riêng lẻ hiếm khi đủ để ra quyết định an toàn. Để đánh giá một tài nguyên cụ thể, policy có thể cần đồng thời:

| Lớp kiểm tra | Câu hỏi ví dụ | Lỗi khi bỏ qua |
| --- | --- | --- |
| **Tenant** | Người dùng đang có membership hợp lệ tại tenant sở hữu phiếu không? | Quản trị viên A truy cập dữ liệu tenant B |
| **RBAC** | Người dùng có `approver` trong **đúng tenant** không? | `viewer` gọi trực tiếp API phê duyệt |
| **ABAC** | Phiếu đang `pending`? Số tiền trong hạn mức? Tài khoản bị đình chỉ? | Phê duyệt phiếu đã hoàn tất hoặc vượt hạn mức |
| **Quan hệ/đối tượng** | Người phê duyệt có khác người lập? Đối tượng được chia sẻ cho ai? | Tự phê duyệt hoặc đọc tài liệu riêng của người khác |
| **Điều kiện hệ thống** | Phiếu có bị khóa? Chính sách còn hiệu lực? | Thao tác trong lúc đóng băng quy trình |

Các lớp này được kết hợp thành **một câu trả lời cuối**. Một vai trò có quyền rộng chỉ có thể vượt qua điều kiện khác khi policy nghiệp vụ **quy định rõ và kiểm thử** ngoại lệ đó. Đừng để đặc quyền `admin` của một tenant ngầm bỏ qua tenant scoping hoặc quy tắc tách biệt người lập/người duyệt.

Policy cũng cần áp dụng cho **danh sách, tìm kiếm và export**. Ví dụ, endpoint `GET /invoices` không được trả toàn bộ hóa đơn rồi chỉ phân quyền khi người dùng mở một hóa đơn cụ thể. Phạm vi query, pagination và export phải bảo đảm chỉ bao gồm những bản ghi được phép; nếu cần, lọc các trường dữ liệu nhạy cảm ở cấp thuộc tính trước khi trả về.

## 7. Thực thi quyết định: nghĩa vụ, lỗi và thay đổi đồng thời

Một PDP có thể trả một quyết định kèm yêu cầu xử lý, chẳng hạn:

```json
{
  "effect": "PERMIT",
  "policyVersion": "invoice-approval-v1",
  "matchedRule": "P1_APPROVER_WITHIN_LIMIT",
  "obligations": ["record_audit_event"]
}
```

`obligations` ở đây chỉ là **ví dụ của một giao thức policy hỗ trợ nghĩa vụ**; hàm TypeScript phía trên trả quyết định đơn giản và chưa phát sinh trường này. Nếu hệ thống sử dụng obligations thì **PEP phải hiểu và thực thi đầy đủ** trước/đúng khi hoàn tất thao tác. Không nên cho phép hành động nếu một nghĩa vụ bắt buộc bị bỏ qua. Một số trường hợp cần “che trường số tài khoản” hoặc “yêu cầu phê duyệt cấp hai”; hệ thống phải thiết kế rõ đó là điều kiện của quyền, nghĩa vụ thực thi hay một bước nghiệp vụ riêng.

Các trường hợp lỗi cần quy ước thống nhất:

- **PIP không trả thuộc tính cần thiết:** không đoán role, hạn mức, owner hoặc tenant; từ chối và ghi nhận sự cố.
- **PDP lỗi hoặc timeout:** quyết định cuối phải an toàn theo chính sách ứng dụng, thông thường là không thực hiện hành động.
- **Không có rule khớp:** mặc định `DENY`. Endpoint mới không được trở nên công khai chỉ vì chưa có rule.
- **Policy/cấu hình không hợp lệ:** không nạp phiên bản lỗi như chính sách cho phép; có cơ chế từ chối hoặc rollback phiên bản đã biết hợp lệ theo quy trình phát hành.
- **Dữ liệu thay đổi giữa kiểm tra và commit:** bảo vệ các tiền điều kiện quan trọng ở tầng giao dịch hoặc kiểm tra lại tại thời điểm ghi.

Đối với hệ thống dùng **cache** hoặc đưa role vào JWT, cần xác định thời điểm thu hồi quyền có hiệu lực. Người dùng rời tenant, bị đình chỉ hoặc mất quyền đối tượng có thể vẫn sở hữu một token chưa hết hạn. Vì vậy quyết định phải dựa vào dữ liệu đủ mới; thiết kế TTL, invalidation hay truy vấn trực tiếp theo mức độ rủi ro. Không coi token có chữ ký hợp lệ là bằng chứng rằng role chứa trong nó luôn còn hiệu lực.

## 8. Quản lý policy có phiên bản và kiểm toán được

Policy là mã nghiệp vụ bảo mật: mỗi thay đổi có thể cấp thêm hoặc thu hồi quyền. Quy trình quản lý nên có người sở hữu, xem xét thay đổi và bằng chứng kiểm thử.

**Ví dụ luồng thay đổi:** Nhóm kế toán muốn tăng hạn mức phê duyệt từ 25 lên 40 triệu cho một vai trò. Trước khi áp dụng, cần xác định tenant/phòng ban nào bị ảnh hưởng, trường nào là nguồn hạn mức, có yêu cầu phê duyệt hai người hay không, và cách thu hồi khi phân quyền sai. Đưa thay đổi qua môi trường kiểm thử và rollout có theo dõi sẽ giúp phát hiện điều kiện `PERMIT` mở rộng ngoài dự kiến.

Một bản ghi kiểm toán quyết định tối thiểu có thể gồm:

| Trường | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| `timestamp`, `requestId` | Thời điểm, mã tương quan request | Theo dõi toàn bộ luồng |
| `subjectId`, `tenantId` | `lan`, `tenant-A` | Xác định chủ thể và phạm vi |
| `action`, `resourceType`, `resourceId` | `invoice:approve`, `invoice`, `inv-82` | Biết chính xác thao tác được yêu cầu |
| `effect`, `reason`, `matchedRule` | `DENY`, `EXPLICIT_DENY`, `D1_FROZEN` | Giải thích quyết định nội bộ |
| `policyVersion` | `invoice-approval-v1` | Truy vết chính sách đã đánh giá |
| `executionOutcome` | `blocked` / `committed` / `failed` | Phân biệt quyết định quyền với kết quả ghi thật |

Tránh log mật khẩu, access token nguyên bản, dữ liệu cá nhân không cần thiết hoặc toàn bộ body. Hạn chế người đọc log, kiểm soát thời gian lưu và khả năng sửa đổi; chọn mã lý do trả về client sao cho không làm lộ tài nguyên của tenant khác. Với quyền nhạy cảm, có thể theo dõi các dấu hiệu như số lượng `DENY` đột biến, thao tác bị từ chối xuyên tenant hoặc chính sách mới tạo lượng `PERMIT` tăng khác thường.

## 9. Kiểm thử một policy bằng bảng quyết định

Giả sử policy ở mục 5, tạo dữ liệu kiểm thử độc lập cho tenant A và B; Lan có role `approver` tại A, hạn mức 25 triệu, được xác thực và không bị đình chỉ trừ khi ghi khác. Mỗi ca phải kiểm tra **kết quả PDP** và **hành vi thực tế của API**.

| Ca | Điều kiện thay đổi từ trường hợp chuẩn | Kết quả | Lý do kỳ vọng |
| --- | --- | --- | --- |
| 1 | Phiếu A, 18 triệu, `pending`, do Minh lập, không đóng băng | `PERMIT` | P1 khớp, không có rule từ chối |
| 2 | Phiếu A, 18 triệu, `pending`, do **Lan** lập | `DENY` | D2 thắng P1, cấm tự duyệt |
| 3 | Phiếu A, 18 triệu, `pending`, `frozen=true` | `DENY` | D1 thắng P1 |
| 4 | Phiếu A, **35 triệu**, `pending` | `DENY` | Vượt hạn mức, không rule cho phép |
| 5 | Phiếu A, 18 triệu, `approved` | `DENY` | Trạng thái không thỏa P1 |
| 6 | Lan chỉ còn vai trò `viewer` tại A | `DENY` | Không có role cho phép |
| 7 | Membership A của Lan không còn hoạt động | `DENY` | G1: thiếu membership hợp lệ |
| 8 | Lan bị đình chỉ tài khoản | `DENY` | G1: `ACCOUNT_SUSPENDED` |
| 9 | Phiếu thật thuộc B, URL chọn A | `DENY` | G1: tenant mismatch; API có thể trả `404` |
| 10 | Action `invoice:cancel` hoặc action chưa định nghĩa | `DENY` | `ACTION_NOT_SUPPORTED` |
| 11 | Thiếu chủ thể đã xác thực | `DENY` | `UNAUTHENTICATED`, API thường `401` |
| 12 | PIP trả `amount`, hạn mức hoặc thuộc tính bắt buộc không hợp lệ | `DENY` | `INVALID_POLICY_ATTRIBUTES` |
| 13 | Rule engine không đánh giá được hoặc bị lỗi | `DENY` | Không biến lỗi thành cho phép |

Kiểm thử nên bao gồm:

1. **Unit test PDP:** truyền những tổ hợp thuộc tính tiêu biểu, kiểm tra `effect`, `reason` và `matchedRule`; bổ sung kiểm tra xung đột `PERMIT`/`DENY`.
2. **Integration test API/DB:** gọi endpoint với người dùng thật trong test fixture, đổi ID tài nguyên, tenant trong route, request body và method. Xác minh không có đọc/ghi trái quyền.
3. **Boundary test:** số tiền đúng bằng hạn mức, vừa vượt hạn mức, số tiền âm hoặc không nguyên, trạng thái lạ, membership hết hạn.
4. **Concurrency/revocation test:** đóng băng phiếu, thu hồi membership hoặc đổi hạn mức trong lúc xử lý; xác nhận hợp đồng hiệu lực khi commit.
5. **Property-based test:** với mọi phiếu thuộc tenant B, người dùng **chỉ** có quyền tại tenant A không thể phê duyệt khi gọi theo tenant A; với mọi phiếu bị đóng băng, không được trả `PERMIT`.

Để tránh test chỉ lặp lại logic của hàm, hãy viết **bảng quyết định dựa trên yêu cầu nghiệp vụ** trước; kiểm thử API và trạng thái DB sau yêu cầu cũng quan trọng như kiểm thử kết quả của hàm. Nếu sửa policy, cập nhật review nghiệp vụ và kỳ vọng test một cách có chủ đích.

## 10. Bài tập vận dụng: tìm quyết định và giải thích nguyên nhân

Hệ thống có policy `invoice-approval-v1` theo quy tắc G1, D1, D2 và P1 đã mô tả. Huy là `approver` tại tenant `East`, hạn mức 50 triệu và đang hoạt động. Hãy xác định `PERMIT` hay `DENY`:

1. Huy phê duyệt phiếu 40 triệu thuộc `East`, trạng thái `pending`, do Mai lập, `frozen=false`.
2. Phiếu câu 1 bị đóng băng trước khi Huy gọi API.
3. Huy phê duyệt phiếu 40 triệu, `pending`, do chính Huy lập.
4. Huy muốn phê duyệt phiếu `inv-West` thuộc tenant `West` trong URL có `activeTenantId=East`.
5. Quản trị viên thêm một action mới `invoice:force-approve` nhưng chưa phát hành policy cho action đó.

**Đáp án tham khảo:**

| Câu | Quyết định | Giải thích |
| --- | --- | --- |
| 1 | `PERMIT` | Tenant/membership hợp lệ, P1 khớp, không rule từ chối |
| 2 | `DENY` | D1 khớp và ưu tiên hơn P1 |
| 3 | `DENY` | D2 chặn tự duyệt kể cả số tiền trong hạn mức |
| 4 | `DENY` | Sai tenant; việc biết ID không cấp quyền |
| 5 | `DENY` | Action không được khai báo; áp dụng mặc định từ chối |

## 11. Ghi nhớ

Một policy ra quyết định theo chuỗi: **thu thập thuộc tính đáng tin → xác định phạm vi tenant/tài nguyên → đánh giá rule → kết hợp kết quả → mặc định từ chối nếu chưa đủ điều kiện → PEP cưỡng chế → ghi nhận để kiểm toán**. Vai trò, thuộc tính và quan hệ đối tượng là đầu vào của quyết định, không phải các dấu hiệu có thể tin từ client. Khi xem một API, luôn hỏi: **quy tắc nào cho phép, quy tắc nào có thể từ chối, khi xung đột thì rule nào thắng, dữ liệu có đủ mới không và điều gì ngăn một quyết định `PERMIT` cũ trở thành thao tác trái quyền tại thời điểm ghi?**
