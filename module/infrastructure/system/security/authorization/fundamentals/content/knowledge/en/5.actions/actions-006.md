# Approve action: kiểm soát quyền phê duyệt

Một nhân viên lập đề nghị thanh toán trị giá 80 triệu đồng và gửi để duyệt. Người này có quyền **tạo** và **sửa bản nháp**, nhưng không nên tự **phê duyệt** khoản chi của chính mình. Một quản lý có quyền xem và chỉnh sửa đề nghị cũng chưa chắc được phép phê duyệt số tiền vượt hạn mức. Vì thế, hệ thống cần coi **approve** là một *action nghiệp vụ độc lập* và bảo vệ nó bằng chính sách phân quyền riêng.

Trong authorization (phân quyền), một quyết định luôn gắn với **subject, action, resource, context**. Authentication (xác thực) cho biết người gửi yêu cầu là ai; nó không chứng minh người đó có quyền phê duyệt.

```text
authorize(
  subject = quản lý Mai,
  action  = "invoice.approve",
  resource = hóa đơn INV-107,
  context = { tenant, amount, status, approvalStage, ... }
) -> ALLOW | DENY
```

**Approve action** là hành động xác nhận một đối tượng đáp ứng điều kiện để đi tiếp trong quy trình nghiệp vụ, chẳng hạn phê duyệt hóa đơn, đơn nghỉ phép, yêu cầu cấp quyền, hợp đồng hoặc yêu cầu triển khai. Hành động này thường tạo hậu quả lớn hơn việc cập nhật một trường thông thường, nên phải kiểm tra **ai có quyền duyệt, được duyệt cái gì, ở giai đoạn nào và theo căn cứ nào**.

## 1. Phê duyệt khác cập nhật và khác xác thực

Trong cơ sở dữ liệu, phê duyệt đôi khi chỉ là đổi `status` từ `submitted` sang `approved`. Nếu chỉ xem đó là một `UPDATE`, người có quyền sửa đối tượng có thể lợi dụng API để tự chuyển trạng thái.

| Hành động nghiệp vụ | Action gợi ý | Ý nghĩa và quyền nên tách |
| --- | --- | --- |
| Tạo bản nháp | `invoice.create` | Khởi tạo chứng từ |
| Sửa nội dung bản nháp | `invoice.update` | Thay số tiền, mô tả, chứng từ kèm theo khi còn được phép sửa |
| Gửi yêu cầu duyệt | `invoice.submit` | Đưa chứng từ vào quy trình, chốt phiên bản cần duyệt |
| Xem nội dung để kiểm tra | `invoice.read` | Đọc dữ liệu được phép; không suy ra quyền duyệt |
| **Phê duyệt** | **`invoice.approve`** | Xác nhận theo thẩm quyền, làm thay đổi trạng thái và trách nhiệm |
| Từ chối | `invoice.reject` | Ghi lý do không chấp thuận; có chính sách riêng |
| Rút yêu cầu | `invoice.withdraw` | Cho người gửi rút trước mốc quy định |
| Hủy hiệu lực quyết định | `invoice.revoke_approval` | Thao tác hậu kiểm đặc biệt, không tương đương sửa bản nháp |
| Ghi nhận chi tiền | `payment.execute` | Là hành động tiếp theo, cần quyền tài chính riêng |

**Được duyệt không đồng nghĩa được thanh toán.** Một hệ thống có thể cho bộ phận quản lý duyệt đề nghị, nhưng chỉ bộ phận kế toán hoặc dịch vụ thanh toán có thẩm quyền mới được thực sự chuyển tiền. Việc phân biệt các action tránh tập trung quá nhiều quyền trong một chức năng “manage”.

Tên action nên phản ánh **hậu quả nghiệp vụ**, không phụ thuộc URL hoặc HTTP method. `POST /invoices/INV-107/approve` và GraphQL mutation `approveInvoice` đều cần ánh xạ đến cùng policy cho `invoice.approve`.

Cũng cần phân biệt **phê duyệt một yêu cầu cấp quyền** với **trực tiếp cấp quyền**. Ví dụ `access_request.approve` có thể cho phép người quản lý chấp thuận đề nghị, nhưng `permission.grant` thực hiện cấp quyền phải là một bước riêng được kiểm soát, có kiểm tra phạm vi và ghi nhận kết quả.

## 2. Subject, action, resource và context trong một quyết định duyệt

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Subject** (chủ thể) | Người đang yêu cầu phê duyệt là ai? | Mai, thành viên còn hiệu lực của tenant A |
| **Action** | Muốn thực hiện hành động gì? | `invoice.approve`, không phải `invoice.update` |
| **Resource** | Đang phê duyệt đối tượng cụ thể nào? | INV-107 thuộc tenant A, do Lan gửi |
| **Context** | Điều kiện hiện tại nào bắt buộc phải đúng? | Số tiền 80 triệu VND, trạng thái submitted, thời điểm, hạn mức, phiên bản chứng từ |

Ngoài vai trò, đối tượng thường có những thuộc tính rất quan trọng:

- **Tenant/organization:** INV-107 thuộc tổ chức nào? Người duyệt có membership hợp lệ **trong chính tenant đó** không?
- **Creator/requester:** ai lập và gửi yêu cầu? Có quy tắc cấm tự duyệt không?
- **Approval stage:** đang chờ quản lý, chờ tài chính hay đã hoàn tất?
- **Amount, currency, classification:** quy định hạn mức hoặc loại tài liệu nhạy cảm có khác nhau không? Không so sánh các số tiền khác đơn vị tiền tệ một cách tùy ý.
- **Content revision:** người duyệt đã xem phiên bản nào? Nội dung có thay đổi sau lần gửi hoặc lần duyệt trước không?
- **Policy version:** áp dụng chính sách nào và có thay đổi trong lúc xử lý không?
- **Delegation:** nếu người duyệt hành động thay người khác, ủy quyền có hợp lệ, còn hạn và đúng phạm vi không?

Với cùng một người quản lý Mai, INV-107 trị giá 5 triệu có thể được **ALLOW** ở giai đoạn đầu; INV-108 trị giá 80 triệu cần thêm người duyệt tài chính; INV-109 thuộc tenant B phải bị **DENY**. Vai trò là một điều kiện cần, không phải quyết định toàn bộ.

## 3. Approve action gắn với vòng đời và chuyển trạng thái

Phê duyệt thường là một **state transition** có điều kiện. Ví dụ quy trình đề nghị thanh toán:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: submit
    submitted --> rejected: reject
    submitted --> approved: approve (trong hạn mức)
    submitted --> pending_finance: manager approve (vượt hạn mức)
    pending_finance --> approved: finance approve
    pending_finance --> rejected: finance reject
    rejected --> draft: revise theo quy trình
    approved --> [*]
```

Sơ đồ là ví dụ, không phải quy trình bắt buộc của mọi doanh nghiệp. Một sản phẩm khác có thể yêu cầu hai người đồng duyệt, ba cấp duyệt, duyệt theo nhóm hoặc chữ ký điện tử.

Điều quan trọng là **chỉ một số chuyển trạng thái được cho phép**. Người có `invoice.approve` không vì vậy được duyệt lại hóa đơn đã `approved`, phê duyệt hóa đơn đã `cancelled` hay bỏ qua giai đoạn tài chính.

| Trạng thái hiện tại | Ai có thể duyệt? | Điều kiện | Trạng thái sau |
| --- | --- | --- | --- |
| `draft` | Không ai | Phải submit trước | Không cho approve |
| `submitted`, số tiền ≤ 10 triệu VND | Manager hợp lệ | Đúng tenant, không tự duyệt, nội dung không đổi | `approved` |
| `submitted`, số tiền > 10 triệu VND | Manager hợp lệ | Đúng tenant, không tự duyệt, nội dung không đổi | `pending_finance` |
| `pending_finance` | Finance approver hợp lệ | Khác người đã duyệt cấp trước, đúng phiên bản | `approved` |
| `approved` hoặc `rejected` | Không ai trong luồng thông thường | Cần action/quy trình khác nếu muốn xử lý lại | Không cho approve |

Mốc **10 triệu VND chỉ là quy tắc giả định để học**, không phải quy định pháp luật hay quy trình tài chính mặc định. Hạn mức thực tế phải lấy từ chính sách có thẩm quyền của tenant hoặc tổ chức, có phiên bản và thời điểm hiệu lực rõ ràng.

### Tính bất biến của nội dung đã trình duyệt

Một dạng tấn công nghiệp vụ:

1. Lan gửi đề nghị INV-107 trị giá 8 triệu VND.
2. Mai xem và duyệt bản 8 triệu.
3. Lan hoặc một request khác sửa giá trị lên 80 triệu.
4. Hệ thống coi quyết định cũ là phê duyệt hợp lệ cho bản mới.

Để tránh điều này, cần gắn quyết định duyệt với **phiên bản nội dung** (ví dụ `contentRevision` hoặc digest được tính đáng tin cậy) và vô hiệu hóa kết quả duyệt cũ khi những trường trọng yếu thay đổi. Kiểm tra “đã approved” mà không biết **approved nội dung nào** là không đủ.

## 4. Phân quyền phê duyệt với RBAC, ABAC và quyền đối tượng

**RBAC** xác định nhóm role nào *có thể* thực hiện action. **ABAC** bổ sung điều kiện dựa trên thuộc tính của chủ thể, tài nguyên và ngữ cảnh; quyền cấp đối tượng (object-level) kiểm tra phạm vi của chứng từ cụ thể.

Ví dụ ma trận RBAC:

| Role | `invoice.read` | `invoice.submit` | `invoice.approve` | `payment.execute` |
| --- | :---: | :---: | :---: | :---: |
| Requester | ✓ | ✓ | — | — |
| Manager | ✓ | — | ✓ (cấp quản lý) | — |
| Finance approver | ✓ | — | ✓ (cấp tài chính) | — |
| Payment operator | ✓ (theo phạm vi) | — | — | ✓ |

Một manager có quyền `invoice.approve` vẫn **phải** đáp ứng các điều kiện khác, chẳng hạn:

- Membership còn hiệu lực và role lấy từ nguồn tin cậy tại **tenant chứa hóa đơn**.
- Được phân công duyệt chứng từ đó hoặc thuộc đơn vị có thẩm quyền; không chỉ biết ID.
- Không là người lập/gửi chứng từ nếu áp dụng **separation of duties** (SoD, phân tách trách nhiệm).
- Trạng thái hiện tại phải phù hợp, ví dụ `submitted`.
- Khoản tiền không vượt hạn mức của giai đoạn mà người đó có quyền xử lý.
- Nội dung hiện tại khớp nội dung đã được gửi để duyệt.
- Không có chính sách cấm theo mức độ nhạy cảm, xung đột lợi ích, trạng thái tài khoản hoặc khoảng thời gian.

Mô tả chính sách:

```text
ALLOW invoice.approve khi:
  membership đúng tenant và còn active
  AND role được phép duyệt giai đoạn hiện tại
  AND resource nằm trong phạm vi được phân công
  AND subject không phải requester (nếu áp dụng quy tắc maker-checker)
  AND amount/currency thỏa ngưỡng và chính sách
  AND trạng thái, phiên bản và các phê duyệt trước hợp lệ
  AND không có quy tắc DENY bắt buộc
Mọi trường hợp khác => DENY / không thực thi nếu không đánh giá được.
```

### Maker-checker và separation of duties

**Maker-checker** yêu cầu người tạo một giao dịch và người kiểm tra/phê duyệt giao dịch phải khác nhau. Điều này chống tự duyệt, gian lận và lỗi vô ý.

Hãy phân biệt:

- **Static SoD:** một người không đồng thời nắm hai vai trò xung đột theo chính sách.
- **Dynamic SoD:** một người có thể có nhiều vai trò nhưng **không được thực hiện hai bước xung đột trên cùng đối tượng**.

Ví dụ Mai có cả role manager và finance. Nếu doanh nghiệp yêu cầu *hai con người khác nhau* duyệt khoản chi vượt hạn mức, Mai không được duyệt cả cấp quản lý lẫn cấp tài chính trên **cùng hóa đơn**, dù sở hữu đủ hai role. Muốn kiểm tra, hệ thống phải lưu **định danh người thực hiện từng bước** và đối chiếu, không chỉ đếm số quyết định approve.

Quy tắc “hai người” cũng phải xác định cách xử lý khi có tài khoản dịch vụ, ủy quyền hành động thay mặt hoặc thay đổi nhân sự. Ghi hai dòng audit không chứng minh có hai người độc lập.

## 5. Ví dụ policy bằng TypeScript

Xét quy trình gồm hai giai đoạn:

- Mọi hóa đơn bắt đầu ở `submitted` và phải được manager phê duyệt.
- Nếu tổng tiền **không quá 10 triệu VND**, manager được hoàn tất; nếu vượt thì chuyển tiếp cho finance.
- Finance phải là **người khác** với manager trước đó.
- Người gửi không được tự duyệt.
- Phiên bản nội dung không được thay đổi so với khi submit hoặc khi manager duyệt.

Hàm bên dưới là **policy decision**, không thực hiện ghi database. Giả định dữ liệu invoice và membership đã được backend tải từ nguồn đáng tin cậy.

```ts
type Role = "requester" | "manager" | "finance";
type State =
  | "draft"
  | "submitted"
  | "pending_finance"
  | "approved"
  | "rejected";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  submittedByUserId: string;
  amountVnd: number; // Số nguyên VND; validation thực hiện khi nhận dữ liệu
  state: State;
  version: number; // Phiên bản bản ghi cho cập nhật cạnh tranh
  contentRevision: number;
  submittedRevision: number;
  managerApprovedRevision: number | null;
  managerApprovedBy: string | null;
};

type ApprovalDecision =
  | { effect: "ALLOW"; nextState: "approved" | "pending_finance" }
  | { effect: "DENY"; reason: string };

const DIRECT_APPROVAL_LIMIT_VND = 10_000_000;

function deny(reason: string): ApprovalDecision {
  return { effect: "DENY", reason };
}

function authorizeInvoiceApproval(
  member: Membership | null,
  invoice: Invoice | null,
  isAssignedApprover: boolean,
): ApprovalDecision {
  if (!member || !member.active) return deny("INACTIVE_MEMBERSHIP");
  if (!invoice) return deny("RESOURCE_NOT_FOUND");

  // Ranh giới tenant và quyền đối tượng phải đúng trước khi xét role.
  if (member.tenantId !== invoice.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!isAssignedApprover) return deny("NOT_ASSIGNED_APPROVER");

  // Không cho người gửi tự phê duyệt.
  if (member.userId === invoice.submittedByUserId) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }

  if (!Number.isSafeInteger(invoice.amountVnd) || invoice.amountVnd < 0) {
    return deny("INVALID_INVOICE_AMOUNT");
  }

  if (invoice.state === "submitted") {
    if (member.role !== "manager") return deny("MANAGER_REQUIRED");
    if (invoice.contentRevision !== invoice.submittedRevision) {
      return deny("CONTENT_CHANGED_AFTER_SUBMISSION");
    }
    return {
      effect: "ALLOW",
      nextState:
        invoice.amountVnd <= DIRECT_APPROVAL_LIMIT_VND
          ? "approved"
          : "pending_finance",
    };
  }

  if (invoice.state === "pending_finance") {
    if (member.role !== "finance") return deny("FINANCE_REQUIRED");
    if (!invoice.managerApprovedBy ||
        invoice.managerApprovedRevision === null) {
      return deny("MANAGER_APPROVAL_MISSING");
    }
    if (invoice.managerApprovedBy === member.userId) {
      return deny("TWO_PERSON_RULE_REQUIRED");
    }
    if (invoice.managerApprovedRevision !== invoice.contentRevision) {
      return deny("CONTENT_CHANGED_AFTER_MANAGER_APPROVAL");
    }
    return { effect: "ALLOW", nextState: "approved" };
  }

  return deny("INVALID_APPROVAL_STATE");
}
```

Trong ví dụ, `isAssignedApprover` phải được **server tính toán** từ nhiệm vụ hoặc quan hệ tổ chức. Nếu nhận trực tiếp từ client dưới dạng `true` thì toàn bộ kiểm soát phạm vi đối tượng bị vô hiệu hóa. Tương tự, giá trị `role`, `tenantId`, `amountVnd`, `state` và revision không được coi là bằng chứng cấp quyền khi do người gọi tự khai.

Ngoài ra, role `requester` và trạng thái `draft` chỉ mô tả một mô hình đơn giản. Hệ thống thực tế thường có nhiều membership, nhiều hạn mức theo tiền tệ, cấu hình chính sách theo tenant, người được ủy quyền duyệt và quy trình xử lý ngoại lệ. Các quy tắc ấy phải được bổ sung rõ ràng, không suy ra rằng đoạn mã minh họa đã bao phủ mọi trường hợp.

### Kết quả minh họa

| Subject và resource | Action | Kết quả |
| --- | --- | --- |
| Mai, manager A, được phân công, INV-11 của A trị giá 6 triệu và `submitted` | `invoice.approve` | ALLOW → `approved` |
| Mai, manager A, được phân công, INV-12 của A trị giá 80 triệu và `submitted` | `invoice.approve` | ALLOW → `pending_finance` |
| Bình, finance A, được phân công, INV-12 đã qua manager Mai | `invoice.approve` | ALLOW → `approved` nếu revision khớp |
| Mai dùng thêm role finance để duyệt tiếp INV-12 do chính Mai duyệt bước trước | `invoice.approve` | DENY nếu policy yêu cầu hai người |
| Lan, người gửi INV-11, cũng có role manager | `invoice.approve` | DENY do không được tự duyệt |
| Manager tenant B duyệt hóa đơn của tenant A | `invoice.approve` | DENY do sai tenant |
| Mai duyệt INV-13 đã `approved` | `invoice.approve` | DENY do trạng thái không hợp lệ |
| Mai duyệt INV-11 đã bị sửa sau submit | `invoice.approve` | DENY do phiên bản nội dung không còn khớp |

## 6. Thực thi approve tại server và phòng lỗi cạnh tranh

Chỉ ẩn nút “Phê duyệt” trên giao diện không bảo vệ API. Người dùng có thể gọi trực tiếp endpoint hoặc gửi payload giả:

```http
POST /tenants/A/invoices/INV-107/approve
Authorization: Bearer <token>
Content-Type: application/json

{
  "role": "finance",
  "tenantId": "A",
  "amountVnd": 1000,
  "state": "submitted",
  "approved": true
}
```

Đây là **dữ liệu minh họa một yêu cầu không đáng tin**: server phải dùng danh tính đã xác thực, membership từ database và hóa đơn hiện tại. Không lấy giá trị `role`, `approved` hay số tiền do client gửi làm căn cứ cấp quyền.

Luồng server điển hình:

```mermaid
flowchart TD
    A["POST /invoices/:id/approve"] --> B["Xác thực người gọi"]
    B --> C["Tải membership và resource theo tenant"]
    C --> D{"Dữ liệu policy đầy đủ?"}
    D -- "Không" --> Z["Không thực thi / lỗi phù hợp"]
    D -- "Có" --> E["Kiểm tra role + assignment + SoD + amount + state + revision"]
    E --> F{"ALLOW?"}
    F -- "Không" --> X["Từ chối"]
    F -- "Có" --> G["Ghi chuyển trạng thái có điều kiện trong transaction"]
    G --> H{"Ghi thành công đúng phiên bản?"}
    H -- "Không" --> Y["Conflict / đánh giá lại"]
    H -- "Có" --> I["Ghi audit / outbox cùng transaction"]
    I --> J["Commit và trả kết quả"]
```

**Kiểm tra rồi mới cập nhật bằng câu lệnh ghi không ràng buộc là chưa đủ.** Hai người có thể duyệt cùng lúc, hoặc người dùng có thể thay đổi giá trị giữa lúc kiểm tra và ghi (*time-of-check/time-of-use*, TOCTOU). Cần bảo đảm đọc dữ liệu cấp quyền và ghi quyết định dựa trên trạng thái nhất quán.

Pseudocode minh họa giao dịch và khóa dữ liệu:

```ts
async function approveInvoice(request: Request) {
  const actor = await authenticate(request); // Không hợp lệ => 401
  const tenantId = request.params.tenantId;
  const invoiceId = request.params.invoiceId;

  return db.transaction(async (tx) => {
    // Pseudocode: getForUpdate khóa bản ghi cho đến khi transaction kết thúc.
    const invoice = await tx.invoices.getForUpdate(tenantId, invoiceId);
    if (!invoice) return notFound();

    // Không sử dụng role hay tenant tự khai trong request body.
    const membership = await tx.memberships.findActive(
      actor.id,
      invoice.tenantId,
    );
    const assigned = await tx.approvals.isAssigned(
      actor.id,
      invoice.id,
      invoice.state,
    );

    const decision = authorizeInvoiceApproval(
      membership,
      invoice,
      assigned,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Chỉ áp dụng thay đổi trạng thái do policy quyết định.
    const updated = await tx.invoices.setApprovalState({
      id: invoice.id,
      tenantId: invoice.tenantId,
      expectedState: invoice.state,
      expectedContentRevision: invoice.contentRevision,
      expectedVersion: invoice.version,
      nextState: decision.nextState,
      approverId: actor.id,
    });
    if (!updated) return conflict();

    // Outbox được commit cùng dữ liệu; worker gửi sự kiện sau commit.
    await tx.outbox.insert({
      kind: "invoice.approval_recorded",
      invoiceId: invoice.id,
      actorId: actor.id,
      nextState: decision.nextState,
    });
    return ok({ state: decision.nextState });
  });
}
```

Đoạn pseudocode cố ý rút gọn: `getForUpdate` và `setApprovalState` đại diện cho thao tác tương đương trong database, không phải API chuẩn của một ORM cụ thể. Trước khi áp dụng cần thiết kế nhất quán **khóa/giao dịch**, chống trùng request, lưu người duyệt từng giai đoạn, cách cập nhật revision và xử lý lỗi commit. Với cơ sở dữ liệu không hỗ trợ khóa hàng, có thể dùng **optimistic concurrency** bằng `version` cùng điều kiện cập nhật nguyên tử.

Một điểm tinh tế: quyền của người duyệt hoặc chính sách hạn mức có thể **thay đổi trong khi transaction đang chạy**. Nếu hệ thống yêu cầu thu hồi quyền tức thời, cần chiến lược nhất quán (chẳng hạn khóa bản ghi membership phù hợp, phiên bản policy hoặc đánh giá lại trước khi commit), thay vì giả định membership đọc một lần luôn còn hiệu lực.

### Tránh phê duyệt hai lần và phát sự kiện hai lần

Một client có thể retry khi mất mạng ngay sau khi server commit. Nếu mỗi lần gọi đều phát thêm email hoặc tạo lệnh thanh toán, hậu quả có thể rất lớn.

Thiết kế nên cân nhắc **idempotency key** với phạm vi tenant, action, resource và actor; cùng một yêu cầu đã xử lý thành công sẽ trả lại kết quả tương ứng khi retry hợp lệ. Cần ràng buộc khóa idempotency và kết quả trong kho dữ liệu nhất quán. Sau phê duyệt, tác vụ thanh toán vẫn phải có cơ chế chống thực hiện trùng riêng.

Không phát sự kiện `invoice.approved` hay gọi dịch vụ thanh toán **trước khi commit** cập nhật trạng thái. Mô hình **transactional outbox** hoặc cơ chế tương đương giúp giữ quyết định duyệt và sự kiện đi kèm nhất quán.

## 7. Quy trình duyệt nhiều cấp, ủy quyền và trường hợp nhạy cảm

### Duyệt nhiều cấp và quorum

Một số quy trình yêu cầu:
- một manager cho số tiền nhỏ;
- manager **và** finance cho số tiền lớn;
- ít nhất hai người trong hội đồng gồm năm thành viên;
- hai bước tuần tự, hoặc hai ý kiến đồng thời có thời hạn.

Nếu cần **quorum**, policy phải đếm **những quyết định hợp lệ của các danh tính độc lập** trên **cùng phiên bản nội dung**, không đếm số lần gọi API. Cần định nghĩa cách xử lý từ chối, rút phiếu, phê duyệt hết hạn, thay đổi người được phân công và kết quả hòa.

### Delegated approval

Mai có thể đi công tác và ủy quyền cho Bình duyệt thay. Việc Bình được xác thực thành công hoặc gửi header `onBehalfOf=Mai` **không đủ** để hợp thức hóa phê duyệt.

Nếu nghiệp vụ cho phép delegated approval, cần xác minh **actor thực** (Bình), **người được đại diện** (Mai), bằng chứng ủy quyền còn hiệu lực, đúng action `invoice.approve`, đúng tenant, hạn mức và tài nguyên, đồng thời tuân thủ SoD. Một ủy quyền không được tự mở rộng thẩm quyền của Mai; cũng không được cho người gửi tự duyệt thông qua tài khoản được ủy quyền.

Audit phải lưu cả **actor thực hiện** và **chủ thể được đại diện** khi có delegation. Với quy tắc “hai người độc lập”, cần xác định rõ một phiếu được ký thay có được tính là người duyệt khác hay không dựa trên **danh tính người thực và quy định nghiệp vụ**, tránh lách maker-checker.

### Ranh giới giữa approve, publish và execute

Đối với hợp đồng, phê duyệt nội bộ (`contract.approve`) không nhất thiết đồng nghĩa ký kết (`contract.sign`) hay công bố (`contract.publish`). Đối với thanh toán, `invoice.approve` không tự tạo quyền `payment.execute`. Đối với yêu cầu cấp quyền, `access_request.approve` không đồng nghĩa `permission.grant`.

Tách action giúp áp dụng **least privilege** và kiểm toán rõ ai đã tạo, ai đã duyệt, ai đã thực thi hậu quả cuối cùng.

## 8. Các lỗi phân quyền phổ biến đối với approve action

| Sai sót | Rủi ro | Cách phòng ngừa |
| --- | --- | --- |
| Chỉ kiểm tra đã đăng nhập | Bất kỳ tài khoản hợp lệ nào cũng duyệt được | Kiểm tra `invoice.approve` trên resource cụ thể |
| Dùng quyền `invoice.update` cho approve | Người sửa bản nháp tự chuyển `status=approved` | Action riêng và allowlist các trường cập nhật |
| Chỉ kiểm tra role | Manager A duyệt hóa đơn tenant B (IDOR/BOLA) | Membership theo tenant và quyền từng đối tượng |
| Tự duyệt | Người tạo/chỉnh sửa chấp thuận giao dịch của chính mình | Maker-checker, SoD động theo ID người thực |
| Một người duyệt cả hai cấp | Lách chính sách hai người độc lập | Lưu approverId và kiểm tra khác người |
| Thiếu điều kiện số tiền/tiền tệ | Duyệt khoản vượt hạn mức hoặc sai đơn vị | Policy theo amount/currency chuẩn hóa |
| Không kiểm tra trạng thái | Duyệt lại bản đã hủy, đã duyệt hoặc chưa submit | Máy trạng thái và transition hợp lệ |
| Không gắn bản duyệt với revision | Nội dung bị sửa sau khi phê duyệt | Snapshot/version/digest và vô hiệu hóa duyệt cũ |
| Check trước, ghi sau không nguyên tử | Race giữa sửa và duyệt hoặc hai lời gọi approve | Transaction, khóa hoặc cập nhật có điều kiện |
| Tin header/client về actor | Giả mạo role, assignment hay delegated approver | Nạp danh tính và policy từ nguồn đáng tin |
| Approve trong worker bỏ qua quyền | Tác vụ nền dùng service account toàn quyền | Quy định và thực thi ủy quyền của job |
| Log chỉ ghi trạng thái mới | Không chứng minh ai duyệt, duyệt cái gì | Audit actor, tenant, resource, revision, policy |
| Tái thử gây tác dụng phụ kép | Gửi email, phát lệnh hoặc thanh toán hai lần | Idempotency và transactional outbox |

**Deny by default:** nếu không khớp chính sách cấp phép thì Deny. Khi dịch vụ membership hoặc policy gặp lỗi và không đánh giá được điều kiện bắt buộc, cần **không thực thi** hành động (*fail closed*) và phản hồi lỗi vận hành phù hợp. Không tùy tiện coi lỗi hệ thống là bằng chứng rằng người dùng cố tình vi phạm.

### Phản hồi API

- `401 Unauthorized`: chưa xác thực hợp lệ.
- `403 Forbidden`: đã xác thực nhưng thiếu quyền approve hoặc vi phạm điều kiện phân quyền.
- `404 Not Found`: có thể dùng khi tài nguyên không tồn tại hoặc chính sách không muốn tiết lộ sự tồn tại của đối tượng ngoài quyền.
- `409 Conflict`: trạng thái hoặc revision đã thay đổi, làm yêu cầu không còn phù hợp.
- `503 Service Unavailable` hoặc mã lỗi dịch vụ tương đương: không thể đánh giá chính sách vì hạ tầng không sẵn sàng.

Mã HTTP chỉ diễn tả kết quả phản hồi; **quyết định approve có được phép hay không** phải được thực thi ở server. Không tiết lộ chi tiết dữ liệu nhạy cảm trong thông báo lỗi.

## 9. Kiểm toán và kiểm thử approve action

Phê duyệt thường liên quan trách nhiệm tài chính, pháp lý hoặc an toàn vận hành. Nhật ký kiểm toán nên giúp trả lời **ai**, **khi nào**, **đã xem phiên bản nào**, **đã quyết định gì**, **theo chính sách nào** và **hậu quả trạng thái nào**.

Ví dụ audit metadata:

```json
{
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-107",
  "contentRevision": 9,
  "approvalStage": "manager",
  "previousState": "submitted",
  "nextState": "pending_finance",
  "decision": "ALLOW",
  "policyVersion": "approval-policy-v3",
  "reasonCode": "MANAGER_APPROVAL_ACCEPTED",
  "correlationId": "req-621"
}
```

Ghi thêm `delegatedSubjectId` và bằng chứng ủy quyền tham chiếu nếu phê duyệt thay mặt. Không ghi access token, mật khẩu, số tài khoản đầy đủ hoặc nội dung chứng từ nhạy cảm vào log. Audit log cần cơ chế bảo vệ, kiểm soát truy cập và chính sách lưu giữ riêng.

Các ca kiểm thử tối thiểu:

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| 1 | Manager đúng tenant, được phân công, hóa đơn submitted 6 triệu, revision khớp | ALLOW → approved |
| 2 | Manager đúng tenant, hóa đơn submitted 80 triệu | ALLOW → pending_finance |
| 3 | Finance khác manager duyệt đúng bước và revision | ALLOW → approved |
| 4 | Requester cũng có role manager duyệt chính hóa đơn của mình | DENY |
| 5 | User có role manager tenant B duyệt hóa đơn tenant A | DENY |
| 6 | Manager không được phân công duyệt resource | DENY |
| 7 | Người duyệt cấp manager muốn duyệt tiếp bước finance | DENY |
| 8 | Finance là chính người đã duyệt bước manager | DENY theo SoD hai người |
| 9 | Invoice đã approved/rejected/draft bị gọi approve | DENY/chuyển trạng thái không hợp lệ |
| 10 | Nội dung bị sửa sau submit/duyệt bước trước | DENY, yêu cầu xét lại |
| 11 | Hai request approve đồng thời cùng revision | Chỉ một chuyển trạng thái hợp lệ |
| 12 | Retry cùng idempotency key sau commit thành công | Không tạo thêm tác dụng phụ |
| 13 | Hạ tầng policy không sẵn sàng | Không thực thi action |
| 14 | Client tự gửi role, tenantId, state, amount hoặc approverId giả | Không đổi quyền hoặc trạng thái |
| 15 | Phê duyệt qua GraphQL, bulk API, worker hoặc mobile API | Tuân thủ cùng chính sách |
| 16 | Cấp quyền duyệt bị thu hồi trước lúc commit | Không được thực thi trái với chính sách nhất quán đã chọn |

Cần chạy cả **unit test cho policy** và **integration test qua endpoint thực**, vì một endpoint có thể quên gọi `authorize` dù hàm policy đúng. Với test DENY, hãy xác minh database không đổi trạng thái, không lưu phiếu duyệt hợp lệ, không phát event và không tạo tác vụ thanh toán.

## 10. Bài tập tình huống

Một hệ thống duyệt yêu cầu mua sắm nhiều tenant có chính sách:

1. Nhân viên được tạo và gửi yêu cầu mua sắm của mình.
2. Quản lý được phê duyệt yêu cầu thuộc phòng ban được phân công, **trừ yêu cầu chính mình gửi**.
3. Yêu cầu ≤ 20 triệu VND chỉ cần quản lý. Yêu cầu > 20 triệu cần quản lý rồi **một** người tài chính khác.
4. Chỉ duyệt bản `submitted` hoặc `pending_finance` phù hợp; mọi chỉnh sửa giá trị mua sắm sau khi submit làm mất hiệu lực các phiếu duyệt trước.
5. Người duyệt chỉ được thao tác trong tenant có membership hợp lệ.

Giả sử Phương là manager của phòng Kinh doanh thuộc tenant A, được phân công duyệt yêu cầu PR-21 (12 triệu) và PR-22 (45 triệu). Hai yêu cầu do nhân viên khác gửi, đều là bản mới chưa bị sửa. An là finance tại tenant A và khác Phương.

**Câu hỏi 1:** Điều gì xảy ra khi Phương duyệt PR-21 và PR-22?

**Câu hỏi 2:** Sau khi Phương duyệt PR-22, An có thể duyệt tiếp không? Nếu PR-22 đã tăng từ 45 lên 60 triệu trước bước An thì sao?

**Câu hỏi 3:** Nếu Phương có thêm role finance hoặc tự gửi PR-23, có được hoàn tất các bước duyệt không?

**Câu hỏi 4:** Nếu quản lý tenant B đoán được ID PR-21 và gọi `POST /purchase-requests/PR-21/approve`, kết quả phải là gì?

### Gợi ý đáp án

- PR-21: Phương được ALLOW nếu mọi điều kiện hợp lệ; yêu cầu đạt trạng thái `approved`.
- PR-22: Phương được duyệt cấp manager, chuyển `pending_finance`. An có thể ALLOW ở cấp finance nếu khác người duyệt trước, đúng quyền đối tượng, đúng tenant và cùng phiên bản nội dung.
- Nếu giá trị PR-22 đổi trước khi An duyệt, quyết định trước phải được đánh giá lại; không được cho An duyệt trên dữ liệu đã thay đổi mà không qua quy trình lại.
- Phương không được tự duyệt PR-23; có role finance cũng không được trở thành hai người khác nhau trên PR-22.
- Quản lý tenant B bị DENY cho PR-21 do ranh giới tenant, dù có role manager.

## Ghi nhớ

**Approve action là quyền nghiệp vụ riêng**, có khả năng thay đổi trạng thái, tạo trách nhiệm và kích hoạt hậu quả tiếp theo. Thiết kế an toàn phải xét **subject, action, resource, context**, tách approve khỏi update và execute, xác minh role cùng điều kiện **RBAC/ABAC, tenant, quyền đối tượng, trạng thái, hạn mức, phân tách trách nhiệm và phiên bản dữ liệu**. Server phải kiểm soát mọi đường gọi, thực hiện chuyển trạng thái nhất quán khi có cạnh tranh và giữ dấu vết kiểm toán. Khi thiếu căn cứ ALLOW hoặc không đánh giá được chính sách, không thực thi phê duyệt.
