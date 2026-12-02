# Execute action — Thực thi hành động sau quyết định phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **execute action** trong authorization: từ yêu cầu thực hiện một hành động, đánh giá quyền, đến việc thực thi và ghi nhận kết quả.
2. Phân biệt **quyền được yêu cầu hành động**, **quyết định Permit** và **hành động đã thực hiện thành công**.
3. Thiết kế điểm thực thi quyền tại server cho từng **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant.
4. Ngăn vượt quyền qua tham số lệnh, thay đổi trạng thái đồng thời, thực thi hàng loạt, tác vụ nền và hành động có tác dụng phụ.
5. Xây dựng audit và kiểm thử xác nhận **không có tác dụng phụ trái phép** khi quyết định cuối cùng không phải Permit.

## 1. “Execute action” trong phân quyền nghĩa là gì?

Trong một hệ thống thông tin, **action** là thao tác mà chủ thể muốn thực hiện trên tài nguyên: đọc, sửa, xóa, duyệt, chuyển quyền sở hữu, hoàn tiền, tải tệp hoặc bắt đầu một tác vụ nền. **Execute action** là giai đoạn hệ thống **thực hiện thao tác được yêu cầu** sau khi đáp ứng những điều kiện cho phép và điều kiện nghiệp vụ liên quan.

Ví dụ trong hệ thống hóa đơn nhiều doanh nghiệp:

- **Subject:** An, thành viên có vai trò `finance_approver` của tenant `T-A`.
- **Action:** `invoice.approve`.
- **Resource:** hóa đơn `INV-104`, thuộc tenant `T-A`, số tiền 8.000.000 VND.
- **Context:** hóa đơn đang `pending`, An không phải người tạo, hạn mức phê duyệt của An đủ lớn, phiên đã đáp ứng yêu cầu xác thực bổ sung.

Nếu chính sách được thỏa mãn, hệ thống có thể trả **Permit** cho yêu cầu phê duyệt. Sau đó, server mới thực hiện lệnh chuyển hóa đơn sang trạng thái `approved`, ghi nhận người duyệt và phát sinh sự kiện nghiệp vụ tương ứng.

**Một Permit không đồng nghĩa với việc action đã thực thi thành công.** Lệnh còn có thể thất bại do xung đột phiên bản, dữ liệu thay đổi, quy tắc nghiệp vụ bổ sung hoặc lỗi hạ tầng. Ngược lại, việc API trả mã HTTP 200 không đủ chứng minh quyền đã được kiểm tra chính xác.

### Ba giai đoạn cần phân biệt

| Giai đoạn | Câu hỏi | Kết quả minh họa |
| --- | --- | --- |
| **Nhận yêu cầu** | Ai đang yêu cầu thực hiện thao tác nào trên resource nào? | An gửi `POST /invoices/INV-104/approve` |
| **Đánh giá quyền** | Chính sách có cho phép An phê duyệt hóa đơn này, lúc này, với ngữ cảnh này không? | `Permit` hoặc `Deny` |
| **Thực thi action** | Có thể thay đổi dữ liệu và hoàn tất tác dụng phụ theo đúng phạm vi được phép không? | Hóa đơn được duyệt, audit và outbox được ghi; hoặc từ chối/xung đột |

**Authentication** chứng minh người gọi là An; **authorization** xác định An có được làm việc này không; **execution** thực hiện nghiệp vụ đã được cho phép. Cả ba phải thống nhất trên cùng danh tính và tài nguyên đáng tin cậy.

## 2. Xác định action đúng với nghiệp vụ

Action là một **ý định nghiệp vụ** cần được phân quyền, không nhất thiết trùng với tên HTTP method hoặc một câu SQL. Ví dụ, cả `invoice.approve` và `invoice.reject` có thể dùng HTTP `POST` nhưng mang ý nghĩa và điều kiện khác nhau; `PATCH /invoices/:id` có thể được phép sửa mô tả nhưng không được phép đổi trạng thái phê duyệt.

| Action | Điều kiện cấp quyền có thể có | Tác dụng sau khi thực thi |
| --- | --- | --- |
| `document.read` | Được đọc tài liệu cụ thể trong tenant | Trả các trường dữ liệu được phép |
| `document.update` | Editor active, owner, tài liệu `draft` | Thay đổi nội dung được phép |
| `invoice.approve` | Người duyệt phù hợp, đủ hạn mức, không tự duyệt | Chuyển `pending → approved` |
| `invoice.reject` | Người có quyền từ chối trong quy trình | Chuyển `pending → rejected`, lưu lý do |
| `membership.grant` | Có quyền quản trị thành viên đúng tenant | Tạo quan hệ cấp quyền cho chủ thể khác |
| `report.export` | Được truy cập tập dữ liệu đích và quyền xuất | Tạo job/xuất tệp trong phạm vi cho phép |
| `attachment.download` | Có quyền tải tệp cụ thể | Gửi tệp hoặc phát hành URL tải có giới hạn |

Hãy dùng **mã action ổn định và có ngữ nghĩa rõ ràng** trong policy, handler, audit và test. Tên nút “Duyệt” trên giao diện, URL hay HTTP method chỉ là phương tiện thể hiện; **server phải tự ánh xạ route hoặc command tới action chuẩn**, thay vì để client tự gán một tên quyền dễ dãi.

Ví dụ:

~~~text
POST /api/invoices/INV-104/approve
    -> action = invoice.approve

PATCH /api/invoices/INV-104
    -> action = invoice.updateDraft
    -> chỉ cho sửa các trường đã được phép
~~~

Không nên dùng quyền chung `invoice.manage` cho mọi trường hợp nếu duyệt, sửa, xóa và hoàn tiền có rủi ro khác nhau. Các action nhạy cảm như cấp quyền hoặc chuyển owner phải có policy và điểm thực thi riêng.

## 3. Đường đi từ request tới action được thực thi

Các khái niệm thường dùng:

- **PEP (Policy Enforcement Point):** điểm trong server nhận và **thực thi quyết định** (ngăn hoặc cho thao tác đi tiếp).
- **PDP (Policy Decision Point):** thành phần đánh giá policy để đưa ra kết quả.
- **PIP (Policy Information Point):** cung cấp thuộc tính cần thiết như tenant, role, owner, trạng thái và hạn mức.
- **PAP (Policy Administration Point):** nơi quản lý và phiên bản hóa chính sách.

~~~mermaid
flowchart TD
    A["Client yêu cầu execute action"] --> B["Xác thực actor"]
    B --> C["Ánh xạ route/command thành action chuẩn"]
    C --> D["Resolve resource từ server, nạp context tin cậy"]
    D --> E["PDP: đánh giá quyền của subject/action/resource/context"]
    E --> F{"Quyết định cuối = Permit?"}
    F -->|Không hoặc lỗi| G["Không thực thi; ghi nhận từ chối"]
    F -->|Có| H["Validate dữ liệu thao tác và điều kiện nghiệp vụ"]
    H --> I{"Resource còn đúng trạng thái/phiên bản?"}
    I -->|Không| J["Từ chối hoặc conflict; không tạo tác dụng phụ"]
    I -->|Có| K["Thực thi có ràng buộc, transaction nếu cần"]
    K --> L["Ghi audit, outbox, phản hồi kết quả"]
~~~

**Chỉ thực thi khi có Permit cuối cùng rõ ràng**. Các kết quả như `Deny`, `NotApplicable`, `Indeterminate`, timeout hoặc lỗi tải policy không được biến thành cho phép. Một policy engine có thể có quy tắc kết hợp nhiều policy; PEP phải nhận **quyết định đã kết hợp**, không lấy một Permit đơn lẻ rồi bỏ qua rule cấm khác.

Nếu Permit đi kèm **nghĩa vụ bắt buộc** (*obligations*) như giới hạn trường trả về, xác thực bổ sung hay yêu cầu ghi audit, PEP phải xử lý đúng trước khi trả dữ liệu hoặc tạo tác dụng phụ tương ứng. Không đáp ứng được nghĩa vụ bắt buộc thì không coi action đã đủ điều kiện thực thi.

## 4. Bốn chiều của quyền khi execute action

### 4.1. Subject: ai thực sự yêu cầu?

Danh tính phải đến từ phiên/token đã được server xác thực. Kiểm tra các thuộc tính có liên quan tại thời điểm quyết định: role, membership active, nhóm, quyền đã được giao và điều kiện xác thực bổ sung.

Ví dụ, role `finance_approver` của An tại tenant `T-A` không cho phép An duyệt hóa đơn tại `T-B`. Nếu An đang sử dụng phiên **impersonation** hoặc **delegation**, cần giữ cả **actor thực** lẫn **effective subject** cùng giới hạn của phiên; không dùng một trường `userId` do client gửi để giả mạo danh tính.

### 4.2. Action: yêu cầu thay đổi gì?

Đổi mô tả hóa đơn và duyệt hóa đơn là hai thao tác khác nhau. API cập nhật thông thường không được tự ý nhận trường `status: "approved"` để đi vòng qua `invoice.approve`.

Với một action có nhiều tham số, có thể cần kiểm tra **từng tham số ảnh hưởng đến quyền**. Ví dụ:

- `payment.refund`: số tiền hoàn phải thuộc hạn mức và đúng giao dịch.
- `membership.grant`: role được cấp không được cao hơn phạm vi ủy quyền của người cấp.
- `document.share`: người nhận và mức quyền chia sẻ phải phù hợp tenant và chính sách.
- `invoice.approve`: hạn mức và quy tắc người tạo không được tự duyệt phải dựa trên dữ liệu tin cậy.

### 4.3. Resource: thao tác trên đối tượng nào?

Server phải resolve resource theo ID thật, xác minh **owner/tenant/quan hệ cha–con** và các thuộc tính nhạy cảm. Biết ID hoặc sở hữu role đúng chức năng không đủ để thao tác lên đối tượng thuộc người hay tenant khác.

Khi action tác động lên **tập hợp tài nguyên** (bulk update, export, phê duyệt nhiều hóa đơn), policy phải xác định tính hợp lệ **trên toàn bộ tập** hoặc có quy tắc rõ về việc cho phép một phần. Không được chỉ kiểm tra phần tử đầu tiên rồi thực thi lên tất cả.

### 4.4. Context: điều kiện tại thời điểm thực thi là gì?

Context có thể gồm trạng thái resource, phiên bản dữ liệu, thời điểm, hạn mức, kênh yêu cầu, step-up authentication, tình trạng tenant và phê duyệt nhiều cấp. Những thuộc tính này có thể thay đổi trong vài mili giây giữa lúc xét quyền và lúc ghi dữ liệu, nên cần cơ chế thực thi phù hợp.

Ví dụ bảng quyết định cho `invoice.approve`:

| Điều kiện | Giá trị hợp lệ | Nếu không thỏa |
| --- | --- | --- |
| Actor đã xác thực | Có | Không được thực thi |
| Membership | `active` tại tenant chứa invoice | Deny |
| Role | Có `finance_approver` trong tenant | Deny |
| Tách nhiệm vụ (*separation of duties*) | Actor không phải người tạo | Deny |
| Hạn mức | Hạn mức actor đủ cho số tiền invoice | Deny |
| Trạng thái | `pending` | Không được duyệt lại |
| Step-up | Đạt yêu cầu policy cho action | Deny |
| Phiên bản resource | Không bị thay đổi bất ngờ | Conflict hoặc đánh giá lại |

Đây là ví dụ chính sách nghiệp vụ; ứng dụng thực có thể đòi quy trình ký duyệt nhiều cấp, người ký thay, hạn mức theo đơn vị tiền và quy tắc quản trị khác.

## 5. Kiểm soát tại server: Permit rồi mới thực thi

Ví dụ TypeScript sau mô tả một policy phê duyệt hóa đơn. Các thuộc tính của actor, membership, invoice và context phải được **server xác minh hoặc tải từ kho dữ liệu tin cậy**.

~~~ts
type Subject = { id: string; authenticated: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  approvalLimitMinorUnits: number;
};
type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  amountMinorUnits: number;
  status: "draft" | "pending" | "approved" | "rejected";
  version: number;
};
type Context = { stepUpVerified: boolean };
type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

function authorizeInvoiceApprove(
  subject: Subject,
  membership: Membership | null,
  invoice: Invoice,
  context: Context
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });

  if (!subject.authenticated) return deny("NOT_AUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== invoice.tenantId) {
    return deny("INVALID_MEMBERSHIP");
  }
  if (!membership.roles.includes("finance_approver")) {
    return deny("MISSING_APPROVER_ROLE");
  }
  if (invoice.createdBy === subject.id) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (invoice.status !== "pending") {
    return deny("INVALID_INVOICE_STATUS");
  }
  if (invoice.amountMinorUnits > membership.approvalLimitMinorUnits) {
    return deny("AMOUNT_EXCEEDS_LIMIT");
  }
  if (!context.stepUpVerified) {
    return deny("STEP_UP_REQUIRED");
  }
  return { effect: "Permit", policyId: "invoice.approve.v1" };
}
~~~

`amountMinorUnits` biểu diễn tiền theo **đơn vị nhỏ nhất của hệ tiền tệ theo quy ước ứng dụng**, để tránh dùng số thực tùy tiện cho phép so sánh tiền. Trong hệ thống có nhiều tiền tệ, phải áp dụng hạn mức theo đúng tiền tệ hoặc quy tắc quy đổi đã được kiểm soát; so sánh hai số khác tiền tệ trực tiếp sẽ sai.

Hàm này **đánh giá quyền**, chưa cập nhật dữ liệu. Kết quả `Permit` chưa đủ để đảm bảo invoice vẫn là `pending` khi lệnh SQL thực sự chạy.

### Handler và transaction

Ví dụ handler dưới đây minh họa cách khóa bản ghi trong transaction, đánh giá policy và gắn audit/outbox với thay đổi trạng thái. Các hàm `requireAuthenticatedSubject`, `parseApproveCommand`, `trustedStepUpContext`, `db.transaction` và response helper là thành phần minh họa, cần hiện thực theo hệ thống thực.

~~~ts
async function approveInvoice(request: Request, invoiceId: string) {
  const actor = await requireAuthenticatedSubject(request);
  const command = await parseApproveCommand(request);
  const context = await trustedStepUpContext(request, actor);

  const outcome = await db.transaction(async (tx) => {
    // Lock bản ghi invoice đến khi kết thúc transaction.
    const invoice = await tx.findInvoiceForUpdate(invoiceId);
    if (!invoice) return { kind: "notFound" } as const;

    // Nạp membership tin cậy trong cùng transaction.
    // Nếu cần bảo đảm thu hồi quyền đồng thời, sử dụng lock/cơ chế
    // nhất quán phù hợp với việc sửa membership của hệ thống.
    const membership = await tx.findMembershipForUpdate(
      actor.id, invoice.tenantId
    );

    const decision = authorizeInvoiceApprove(
      { id: actor.id, authenticated: true },
      membership,
      invoice,
      context
    );
    if (decision.effect !== "Permit") {
      await tx.recordAuthzDecision(actor.id, invoice.id, decision);
      return { kind: "denied" } as const;
    }

    // Mã client gửi chỉ dùng để phát hiện xung đột phiên bản,
    // không thể thay thế điều kiện authorize trên resource thật.
    if (invoice.version !== command.expectedVersion) {
      return { kind: "conflict" } as const;
    }

    const changed = await tx.approveInvoiceIfPending({
      invoiceId: invoice.id,
      tenantId: invoice.tenantId,
      expectedVersion: invoice.version,
      approvedBy: actor.id
    });
    if (!changed) return { kind: "conflict" } as const;

    await tx.recordAuthzDecision(actor.id, invoice.id, decision);
    await tx.recordApprovalAudit(actor.id, invoice.id);
    await tx.insertOutboxEvent({
      type: "invoice.approved",
      invoiceId: invoice.id,
      tenantId: invoice.tenantId
    });
    return { kind: "approved", invoiceId: invoice.id } as const;
  });

  if (outcome.kind === "notFound") return notFound();
  if (outcome.kind === "denied") return forbidden();
  if (outcome.kind === "conflict") return conflict();
  return ok({ id: outcome.invoiceId, status: "approved" });
}
~~~

Điểm đáng chú ý:

1. **Action chuẩn cố định:** handler chỉ gọi policy `invoice.approve`, không lấy action từ body do client gửi.
2. **Tài nguyên chuẩn:** invoice và tenant được resolve tại server; role và hạn mức nạp qua membership tương ứng.
3. **Quyền áp dụng lúc ghi:** transaction giữ bản ghi invoice và membership theo mô hình khóa thích hợp khi đánh giá và thực thi.
4. **Cập nhật có điều kiện:** thao tác ghi vẫn kiểm tra tenant, version và `pending`, tránh cập nhật vô điều kiện.
5. **Tác dụng phụ bền vững:** audit nghiệp vụ và outbox được ghi cùng transaction, để consumer bên ngoài thực hiện bước hậu xử lý sau khi commit.

Nếu một thuộc tính policy nằm ở dịch vụ ngoài database, transaction local không thể khóa thuộc tính đó. Cần quy định rõ thời điểm hiệu lực, phiên bản quyền, mức nhất quán và cách xử lý khi quyền bị thu hồi; không tuyên bố transaction DB đơn lẻ giải quyết mọi thay đổi đồng thời.

### SQL cập nhật có ràng buộc

~~~sql
UPDATE invoices
SET status = 'approved',
    approved_by = :authenticated_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND version = :expected_version
  AND created_by <> :authenticated_actor_id
RETURNING id, tenant_id, status, version;
~~~

Ví dụ truy vấn này bổ sung điều kiện bất biến quan trọng, nhưng vẫn **cần kiểm tra role/membership/hạn mức và step-up** trước đó trong cùng quy trình nhất quán. Không thể coi câu SQL riêng lẻ là toàn bộ authorization. Nếu `RETURNING` không có hàng, server phải trả kết quả không thành công và không phát sự kiện “approved”.

## 6. Giữ đúng ranh giới action và tham số

### 6.1. Chống mass assignment và đổi action qua body

Giả sử role `editor` được cập nhật `invoice.note`, nhưng API sau cho phép cập nhật mọi trường:

~~~ts
// Sai: kiểm tra quyền sửa ghi chú nhưng gán toàn bộ thuộc tính client.
if (canEditInvoiceNote(actor, invoice)) {
  await repository.updateInvoice(invoice.id, requestBody);
}
~~~

Client có thể thêm `status: "approved"`, `approvedBy`, `tenantId` hoặc `ownerId` để biến quyền sửa ghi chú thành quyền duyệt/chuyển sở hữu. **Đây là lỗi phân quyền ở cấp thuộc tính** (*Broken Object Property Level Authorization*, thường đi cùng mass assignment).

Giải pháp: schema đầu vào và **allowlist trường** riêng cho mỗi action; các trường nhạy cảm chỉ được thay đổi qua nghiệp vụ chuyên dụng, sau khi đánh giá policy tương ứng.

~~~ts
const allowedChanges = validateInvoiceNoteUpdate(requestBody);
// Hàm chỉ trả { note } với kiểu và giới hạn đã được kiểm tra.
await repository.updateInvoiceNote(invoice.id, allowedChanges.note);
~~~

### 6.2. Hành động trên tài nguyên con

`document.read` không nhất thiết cho phép `attachment.download`; `project.update` không nhất thiết cho phép thay quyền thành viên trong project. Khi execute một action trên tài nguyên con, server phải xác minh **quan hệ thực giữa resource con và cha**, owner/tenant ở từng cấp cần thiết, và policy đúng action. Đổi `attachmentId` trong URL không được tạo truy cập vượt quyền chỉ vì tài liệu cha có thể đọc.

### 6.3. Execute nhiều tài nguyên cùng lúc

Ví dụ `POST /invoices/bulk-approve` nhận 100 invoice ID. Có hai mô hình hợp lệ nếu được thiết kế rõ:

- **All-or-nothing:** chỉ thực thi khi người gọi được phê duyệt **toàn bộ** tài nguyên và chúng đều ở trạng thái hợp lệ; bất kỳ phần tử không hợp lệ khiến giao dịch/nhóm công việc bị từ chối.
- **Partial success:** đánh giá riêng từng invoice, chỉ xử lý invoice đủ điều kiện; kết quả trả rõ phần thành công, phần từ chối và phần xung đột; không rò dữ liệu đối tượng không được xem.

Không được suy quyền từ ID đầu tiên hoặc chỉ kiểm tra tenant của request rồi cập nhật các invoice thuộc tenant khác. Khi phải thực thi trên nhiều đối tượng, cần xử lý nhất quán thứ tự khóa, transaction, giới hạn batch và ghi audit riêng cho từng kết quả quan trọng.

## 7. TOCTOU, trạng thái và tính đúng đắn nghiệp vụ

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi điều kiện đúng tại thời điểm kiểm tra nhưng đổi trước khi hành động thực sự chạy.

Ví dụ:

~~~text
10:00:00.010 - Invoice INV-104 đang pending, An có role approver.
10:00:00.020 - Server A đánh giá Permit.
10:00:00.030 - Server B từ chối invoice hoặc thu hồi quyền của An.
10:00:00.040 - Server A ghi status = approved mà không kiểm tra lại.
~~~

Đây có thể dẫn đến chuyển trạng thái sai hoặc thực thi sau thu hồi. Cách giảm rủi ro tùy kiến trúc:

| Rủi ro | Cơ chế phù hợp |
| --- | --- |
| Trạng thái invoice đổi trong lúc duyệt | Khóa row hoặc `UPDATE ... WHERE status='pending'` |
| Hai lệnh duyệt đồng thời | Version check/compare-and-swap, transaction và giới hạn một lần chuyển trạng thái |
| Owner hoặc tenant thay đổi | Resolve đúng dữ liệu, gắn điều kiện owner/tenant vào thao tác ghi |
| Role/membership bị thu hồi | Đọc từ nguồn tin cậy, cơ chế khóa/version/đánh giá lại phù hợp |
| Một action cập nhật nhiều bảng | Transaction đảm bảo thay đổi nguyên tử trong cùng database |
| Gọi cổng thanh toán hoặc dịch vụ ngoài | Thiết kế trạng thái trung gian, idempotency, outbox/saga và xử lý lỗi rõ ràng |

**Authorization và business invariants liên quan nhưng không đồng nhất.** Một người được phép duyệt hóa đơn có thể vẫn không duyệt được hóa đơn đã hủy. Không nên biểu diễn mọi lỗi nghiệp vụ thành “không có quyền”; phản hồi và audit có thể phân biệt `Deny`, `Conflict` hoặc `Validation error` để vận hành chính xác, trong giới hạn không tiết lộ thông tin nhạy cảm.

## 8. Action có tác dụng phụ bên ngoài

Một action có thể tạo email, giao dịch tiền, webhook, export job hoặc cập nhật hệ thống khác. Những tác dụng phụ này cần được thiết kế cùng ranh giới authorization.

### 8.1. Không thực hiện tác dụng phụ trước khi Permit

~~~text
Sai:
  Gửi email/hoàn tiền/thay trạng thái
  -> Kiểm tra quyền
  -> Phát hiện Deny nhưng tác dụng phụ đã xảy ra

Đúng:
  Xác thực -> Resolve resource -> Quyết định quyền
  -> Kiểm tra bất biến -> Ghi trạng thái và outbox
  -> Commit -> Consumer thực hiện tác dụng phụ có kiểm soát
~~~

Không đặt một thao tác không thể đảo ngược trước khâu authorization. Đối với hệ thống phân tán, gửi email/webhook trực tiếp *bên trong* DB transaction có thể tạo lệch trạng thái nếu transaction rollback nhưng email đã gửi. **Transactional outbox** là một cách ghi sự kiện cùng transaction rồi phân phối sau, nhưng consumer phải được thiết kế để xử lý khả năng gửi lặp.

### 8.2. Idempotency và retry

Client có thể gửi lại `POST /payments/:id/refund` do timeout. Nếu không có bảo vệ, một action có thể bị thực thi hai lần. Với action nhạy cảm cần thiết kế **idempotency key** có phạm vi đúng actor/action/resource/tenant, khóa duy nhất hoặc bản ghi trạng thái để phát hiện yêu cầu trùng. Không được dùng idempotency key do người dùng khác tạo để đọc trái phép kết quả của họ.

Khi retry, phải có quy tắc rõ về **quyền hiện tại**: việc từng được Permit không cấp một giấy phép vô thời hạn để thực thi lại hành động, đặc biệt khi quyền đã bị thu hồi. Phân biệt *trả lại kết quả của thao tác đã hoàn tất* và *thực hiện một thao tác mới*.

### 8.3. Tác vụ bất đồng bộ, job nền và service account

Khi user yêu cầu `report.export`:

1. API xác thực người yêu cầu và đánh giá quyền tạo export.
2. Tập resource được phép, tenant và scope được xác định bằng dữ liệu tin cậy; tham chiếu đến chủ thể và policy/version cần thiết được gắn với job.
3. Worker chạy bằng service account **không được tự coi quyền truy cập database của mình là quyền nghiệp vụ của user**.
4. Khi job thực sự truy vấn và xuất dữ liệu, worker phải tuân thủ chính sách đã thiết kế về hiệu lực của quyền, bao gồm khả năng tái đánh giá nếu quyền bị thu hồi.
5. Khi user tải kết quả, API kiểm tra `export.download`, quyền sở hữu job, tenant và phạm vi được phép; signed URL nếu có phải được phát hành sau quyết định hợp lệ.

Hành động **tạo job thành công** và **job xử lý thành công** là hai kết quả khác nhau. API nên báo trạng thái như `queued`, `running`, `completed`, `failed`; audit ghi cả người yêu cầu và tác nhân kỹ thuật thực thi. Với thao tác thay người dùng, cần lưu cả actor gốc và effective subject.

## 9. Execute action trên nhiều điểm truy cập

Một quyền nghiệp vụ có thể được kích hoạt từ REST, GraphQL mutation, gRPC, CLI nội bộ, job chạy lịch hoặc message consumer. Bảo vệ chỉ một route HTTP để các đường khác gọi thẳng vào repository là chưa đủ.

Có thể đặt policy ngay tại **service/command handler** dùng chung, với PEP ở các ingress để xác thực và giới hạn yêu cầu. Khi một internal service gọi vào một service khác, cần làm rõ service có **quyền riêng** hay đang **hành động thay subject**, scope và tenant nào được truyền, và cách tin cậy danh tính xuyên dịch vụ.

**Không tin “đã ở mạng nội bộ” là có toàn quyền.** Service account hoặc worker có quyền kỹ thuật rộng cần được giới hạn hành động và phạm vi dữ liệu theo nghiệp vụ.

### Kết quả HTTP và an toàn thông tin

| Trường hợp | Cách xử lý thường gặp |
| --- | --- |
| Chưa có bằng chứng xác thực hợp lệ | `401 Unauthorized` theo cơ chế API thích hợp |
| Đã xác thực nhưng thiếu quyền | `403 Forbidden` hoặc `404` nếu cần giấu sự tồn tại |
| Resource không tồn tại hoặc không được phép biết | `404 Not Found` theo chiến lược chống lộ thông tin |
| Được phép nhưng trạng thái/version không phù hợp | `409 Conflict` hoặc lỗi nghiệp vụ tương ứng |
| Hành động hợp lệ, hoàn tất đồng bộ | `200 OK`, `204 No Content` hoặc `201 Created` tùy tác dụng |
| Tác vụ được chấp nhận xử lý bất đồng bộ | `202 Accepted` kèm cách theo dõi trạng thái có kiểm soát quyền |

Mã HTTP chỉ thể hiện **phản hồi API**, không thay thế audit quyết định policy. Nếu chọn `404` để che tài nguyên, tránh để message lỗi hoặc timing/metadata tiết lộ tenant, owner hoặc nội dung đối tượng trái quyền.

## 10. Quản lý policy và audit việc thực thi

Policy cần được quản lý có phiên bản, người phê duyệt và quy trình review. Khi thay đổi action mới, phải cập nhật song song **danh mục action, PDP, PEP, quyền role, kiểm thử và audit**. Nếu thêm `invoice.bulkApprove` nhưng quên điểm kiểm tra trên job mới, có thể tạo đường vượt quyền.

### Audit nên ghi những gì?

~~~json
{
  "event": "action.execution",
  "requestId": "req-b42",
  "actorId": "user-an",
  "action": "invoice.approve",
  "resourceType": "invoice",
  "resourceId": "INV-104",
  "tenantId": "T-A",
  "policyId": "invoice.approve.v1",
  "authorizationDecision": "Permit",
  "executionOutcome": "Succeeded",
  "previousStatus": "pending",
  "newStatus": "approved",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID và thời gian chỉ minh họa. Nên **tách decision khỏi execution outcome**:

- `Deny + NotExecuted`: bị chặn trước tác dụng phụ.
- `Permit + Succeeded`: hành động hoàn tất.
- `Permit + Conflict`: được phép, nhưng trạng thái hoặc version không còn phù hợp.
- `Permit + Failed`: có lỗi trong khi xử lý, phải xác định trạng thái dữ liệu/tác dụng phụ thực tế.

Ghi actor, effective subject khi có impersonation, loại action, ID resource, tenant, policy/version và mã lý do ở mức phù hợp. Không ghi access token, mật khẩu, nội dung nhạy cảm hay dữ liệu thẻ thanh toán đầy đủ vào audit. Với hành động có hậu quả lớn, cần kế hoạch đối chiếu outbox và nhật ký thực thi để biết tác dụng phụ đã xảy ra hay chưa.

## 11. Các lỗ hổng thường xảy ra ở bước execute

| Sai sót | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra authentication | Người đăng nhập làm action bất kỳ | PDP/PEP kiểm tra đúng subject, action, resource, context |
| Chỉ kiểm tra role, bỏ resource | **BOLA/IDOR**: thao tác lên đối tượng người khác | Resolve owner/tenant, kiểm tra ở cấp đối tượng |
| Tin `tenantId`, `ownerId`, `role` do client gửi | Truy cập chéo tenant, chiếm quyền | Nạp dữ liệu tin cậy tại server |
| Dùng quyền sửa chung cho approve/delete | Leo thang theo action | Phân quyền riêng từng hành động nghiệp vụ |
| Dùng `requestBody` làm update tùy ý | Mass assignment thay trạng thái, role, owner | Allowlist thuộc tính và lệnh chuyên biệt |
| Gọi dịch vụ ngoài trước khi xét quyền | Action đã có tác dụng dù bị Deny | Kiểm tra trước; transaction/outbox cho side effects |
| Bỏ qua kiểm tra trạng thái tại lúc ghi | TOCTOU và thực thi khi resource không còn hợp lệ | Lock/version/conditional write, transaction |
| Một lần Permit được dùng lại mãi | Tiếp tục thực thi sau khi quyền đổi | TTL, invalidation hoặc tái đánh giá theo policy |
| Bulk action kiểm tra mỗi phần tử đầu | Tác động lên tập resource vượt quyền | Xét từng resource hoặc kiểm tra toàn bộ tập trước |
| Job chạy bằng service account bỏ qua user scope | Export/ghi dữ liệu sai tenant | Giữ actor/scope, kiểm tra quyền ở worker và lúc tải |
| Retry không idempotent | Gửi tiền/hoàn tiền/xử lý trùng | Idempotency theo phạm vi và unique constraint |
| Chỉ bảo vệ nút giao diện | API trực tiếp vẫn thực thi trái quyền | Server-side enforcement dùng chung |

## 12. Tình huống thực hành

Giả sử một hệ thống có chính sách:

- Người có role `finance_approver` **active** trong tenant được duyệt invoice `pending` của tenant đó nếu không phải người tạo, đủ hạn mức và đáp ứng step-up.
- Người có role `finance_viewer` chỉ được xem invoice trong phạm vi tenant, không được duyệt.
- Action `invoice.updateNote` chỉ sửa trường `note` và không có quyền chuyển trạng thái.
- Nếu invoice đã `approved` hoặc `rejected`, không được duyệt lại.
- Mọi request không đáp ứng chính sách hoặc thiếu dữ liệu đánh giá đều bị từ chối.

**Dữ liệu ví dụ:**

| Invoice | Tenant | Người tạo | Số tiền | Trạng thái |
| --- | --- | --- | ---: | --- |
| `I-1` | `T-A` | Lan | 4.000.000 VND | pending |
| `I-2` | `T-A` | An | 1.000.000 VND | pending |
| `I-3` | `T-A` | Lan | 4.000.000 VND | approved |
| `I-4` | `T-B` | Hoa | 2.000.000 VND | pending |
| `I-5` | `T-A` | Lan | 20.000.000 VND | pending |

An có role `finance_approver` active ở `T-A`, hạn mức 10.000.000 VND, đã đạt step-up; Bình chỉ có role `finance_viewer` active ở `T-A`; Hoa là approver ở `T-B`.

| Yêu cầu | Quyết định/kết quả mong đợi | Lý do |
| --- | --- | --- |
| An duyệt `I-1` | **Permit; được thực thi nếu version còn đúng** | Đúng tenant, role, hạn mức, không tự duyệt |
| An duyệt `I-2` | **Deny; không thực thi** | Tách nhiệm vụ: An là người tạo |
| An duyệt `I-3` | **Deny; không thực thi** | Invoice không còn pending |
| An duyệt `I-4` | **Deny; không thực thi** | Chéo tenant |
| An duyệt `I-5` | **Deny; không thực thi** | Vượt hạn mức |
| Bình duyệt `I-1` | **Deny; không thực thi** | Không có role duyệt |
| An duyệt `I-1` khi step-up hết hiệu lực | **Deny; không thực thi** | Context không đạt |
| An sửa `note` của `I-1` với quyền phù hợp | Thực thi **chỉ** trường note | Không được thay status/owner |
| An gửi updateNote kèm `status=approved` | Trường status **không được cập nhật** | Không nâng quyền từ updateNote thành approve |
| Hai approver cùng duyệt `I-1` | Tối đa một lần chuyển `pending → approved` | Version/lock/conditional update |

### Câu hỏi suy luận

1. Vì sao không thể lấy kết quả Permit của `invoice.updateNote` làm quyền thực thi `invoice.approve`?
2. Nếu An có Permit duyệt `I-1` nhưng trước khi ghi, một request khác đã từ chối `I-1`, server nên xử lý như thế nào?
3. Nếu API tạo job export kiểm tra tenant nhưng worker dùng tài khoản quản trị xuất toàn bộ hóa đơn, sai ở bước nào?
4. Nếu trả `403` nhưng email thông báo “Invoice đã duyệt” vẫn được gửi, điểm thực thi nào đã thất bại?
5. Nếu một request hoàn tiền được gửi lại ba lần do mất kết nối, cần cơ chế gì để tránh hoàn tiền lặp?

**Gợi ý đối chiếu:**

1. Hai action có ý nghĩa và policy riêng, phải dùng đúng mã action và allowlist tham số.
2. Không duyệt lại; thao tác ghi có điều kiện theo status/version trả 0 hàng hoặc conflict, không tạo sự kiện duyệt.
3. Worker đã bỏ phạm vi resource/subject và dùng quyền kỹ thuật thay quyền nghiệp vụ; cần giới hạn tập dữ liệu và kiểm tra lúc xử lý/lúc tải.
4. Tác dụng phụ đã xảy ra trước khi có Permit cuối cùng hoặc quy trình không ràng buộc với kết quả thực thi.
5. Idempotency key có phạm vi, trạng thái giao dịch bền vững và ràng buộc duy nhất; đồng thời kiểm soát quyền cho từng lần thực thi mới.

### Checklist kiểm thử

Kiểm thử không chỉ xem response mà phải xác nhận **trạng thái resource, số lần side effect và audit**:

1. **Permit hợp lệ:** action tạo đúng thay đổi và chỉ thay các trường được phép.
2. **Deny:** không ghi dữ liệu, không phát outbox, không gửi email/hoàn tiền và không tạo job trái quyền.
3. **Cross-tenant/object-level:** đổi ID sang tài nguyên của tenant/user khác vẫn không thực thi.
4. **Role và context:** membership suspended, step-up hết hiệu lực, hạn mức thấp hoặc trạng thái sai đều bị chặn.
5. **Mass assignment:** trường `status`, `ownerId`, `tenantId` và `roles` không bị sửa qua action không có quyền.
6. **Concurrency:** hai request cùng update; quyền bị thu hồi, trạng thái và version thay đổi gần lúc ghi.
7. **Bulk và async:** không xử lý phần tử ngoài scope; job/export/file download được bảo vệ riêng.
8. **Retry và idempotency:** không nhân đôi tác dụng phụ; không trả dữ liệu job cho actor khác.
9. **Audit:** có bản ghi decision và execution outcome chính xác; actor, action, resource, tenant và policy đầy đủ.

## 13. Ghi nhớ

**Execute action** là khâu biến một yêu cầu hợp lệ thành thao tác thực sự trên hệ thống. Một action chỉ nên được thực thi khi **subject, action, resource và context** đã được kiểm tra tại server và **quyết định cuối cùng là Permit**. Điều kiện nghiệp vụ, tham số và trạng thái tài nguyên vẫn phải được ràng buộc khi ghi; còn tác dụng phụ, job nền và retry phải tuân theo cùng phạm vi cấp quyền. Hãy tách **quyết định quyền** khỏi **kết quả thực thi**, ghi audit cho cả hai và kiểm thử rằng mọi yêu cầu bị từ chối **không gây thay đổi trái phép**.
