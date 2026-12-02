# Giữ trạng thái nhất quán

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích ý nghĩa của **giữ trạng thái nhất quán** trong thiết kế **fail-safe authorization**: thao tác bị từ chối, lỗi hoặc chạy lại không được để dữ liệu ở trạng thái trái chính sách.
2. Xác định các **bất biến (invariants)** về tenant, chủ thể, hành động, tài nguyên và quy trình nghiệp vụ; phân biệt **quyết định PERMIT** với **giao dịch thực sự thành công**.
3. Nhận ra lỗi **TOCTOU (time-of-check to time-of-use)** khi quyền, chủ sở hữu, trạng thái hoặc phiên bản đối tượng thay đổi giữa lúc kiểm tra và lúc ghi.
4. Thiết kế cơ chế **transaction, conditional update, optimistic locking, idempotency và transactional outbox**, hiểu giới hạn của từng cơ chế khi nhiều dịch vụ tham gia.
5. Tổ chức **PEP/PDP, RBAC/ABAC, quyền cấp đối tượng và tenant** để không ghi dữ liệu vượt quyền; kiểm toán và kiểm thử cả lỗi đồng thời, retry, crash và tác vụ nền.

## 1. “Giữ trạng thái nhất quán” nghĩa là gì?

**Fail-safe** trong phân quyền không chỉ có nghĩa “khi PDP lỗi thì từ chối yêu cầu”. Nó còn yêu cầu hệ thống **không để lại thay đổi nguy hiểm hoặc mâu thuẫn** nếu một bước thực thi thất bại, quyền đã bị thu hồi hoặc một request bị chạy trùng.

Một thao tác được bảo vệ có hai giai đoạn phân biệt:

- **Đánh giá quyền (authorization decision):** Với subject, action, resource và context hiện tại, policy cho phép hay từ chối?
- **Thực thi (state transition):** Sau khi được phép, thao tác có thể chuyển dữ liệu từ trạng thái trước sang trạng thái sau một cách hợp lệ và bền vững không?

Ví dụ, Lan có quyền `invoice:approve` với hóa đơn `I17` tại tenant A. Nếu PDP trả `PERMIT` ở thời điểm T1 nhưng trước khi database ghi, hóa đơn đã bị khóa hoặc quyền của Lan đã bị thu hồi, kết quả `PERMIT` cũ **không tự động đủ** để thực hiện ở T2.

Một cách diễn đạt mục tiêu:

```text
Không có quyết định PERMIT hợp lệ -> Không thực hiện thao tác được bảo vệ.

Có PERMIT, nhưng tiền điều kiện đã đổi -> Không commit trạng thái trái chính sách.

Commit thành công -> Tài nguyên và các bản ghi phụ thuộc
                     phải phản ánh một kết quả nghiệp vụ hợp lệ.

Retry hoặc crash -> Không tạo hiệu ứng trái phép hoặc lặp không chủ đích.
```

**Nhất quán không có nghĩa mọi hệ thống phân tán luôn đồng bộ tức thì.** Bên trong một database, ta có thể yêu cầu tính nguyên tử mạnh cho những bản ghi liên quan. Giữa database, message broker, email và dịch vụ ngoài, cần giao thức xử lý bất đồng bộ, idempotency, hòa giải và trạng thái trung gian được định nghĩa rõ.

## 2. Xác định bất biến trước khi viết code

**Bất biến** là điều phải đúng ở mọi trạng thái đã được chấp nhận của hệ thống, kể cả sau lỗi, retry hoặc hai request cạnh tranh.

Ví dụ ứng dụng hóa đơn nhiều tenant:

| Bất biến | Ý nghĩa |
| --- | --- |
| **Ranh giới tenant** | Không phê duyệt hóa đơn của tenant B bằng quyền chỉ có ở tenant A |
| **Danh tính thực** | `approvedBy` phải lấy từ actor đã xác thực, không từ body do client gửi |
| **Trạng thái hợp lệ** | Chỉ hóa đơn `pending`, chưa `frozen` mới có thể sang `approved` |
| **Tách biệt nhiệm vụ** | Người tạo hóa đơn không được tự phê duyệt nếu policy cấm |
| **Hạn mức và role** | Actor phải có membership `approver` còn hiệu lực tại đúng tenant và hạn mức phù hợp |
| **Phiên bản tài nguyên** | Không âm thầm ghi đè một trạng thái mới đã được request khác thay đổi |
| **Hiệu ứng một lần** | Cùng một yêu cầu phê duyệt không tạo hai lần thông báo hoặc lệnh thanh toán |
| **Dấu vết có thể đối chiếu** | Quyết định cho phép, giao dịch commit và sự kiện phát hành có thể được truy vết |

Nên viết điều kiện chuyển trạng thái như sau:

```text
approve(actor, invoice, tenant, context) chỉ thành công khi:
    actor đã xác thực và hoạt động
AND actor có quyền invoice:approve hợp lệ trong tenant
AND invoice.tenantId == tenant
AND invoice.status == pending
AND invoice.frozen == false
AND invoice.createdBy != actor.id
AND invoice.amount <= actor.approvalLimit
AND các điều kiện context bắt buộc còn hiệu lực
AND không có xung đột phiên bản tại thời điểm commit
```

Nếu một điều kiện thất bại, **không chuyển sang `approved`**. Một thông báo lỗi tốt không làm thay đổi tính đúng đắn của database; tính đúng đắn phải được bảo vệ ngay tại đường ghi.

## 3. Không được nhầm PERMIT với COMMITTED

PEP (Policy Enforcement Point) chặn request và buộc kết quả policy có hiệu lực. PDP (Policy Decision Point) tính quyết định từ chính sách và dữ liệu đáng tin. PIP cung cấp membership, role, ACL, trạng thái tài nguyên; PAP quản trị policy và phiên bản.

| Kết quả | Có nghĩa là | Không có nghĩa là |
| --- | --- | --- |
| `PERMIT` từ PDP | Policy đã cho phép dựa trên facts được cung cấp ở thời điểm đánh giá | Database đã thay đổi thành công hoặc permission còn đúng mãi mãi |
| `DENY` | Policy xác định không được thực hiện | Phải xóa dữ liệu đã tồn tại hoặc tự tạo một trạng thái mới |
| `NOT_APPLICABLE` | Rule/policy không cấp quyết định cho request này | Mặc định được phép nếu không có rule khác |
| `INDETERMINATE` | Không đánh giá đáng tin vì thiếu thuộc tính/lỗi | Có thể thử ghi để “khôi phục dịch vụ” |
| Commit thành công | Database đã xác nhận thay đổi theo ràng buộc giao dịch | Email đã gửi, sự kiện đã được xử lý hoặc mọi replica đã cập nhật |

**Quy tắc tại PEP:** Chỉ **quyết định cuối `PERMIT`** mới được bắt đầu nhánh thực thi được bảo vệ, và nhánh đó phải tiếp tục bảo vệ các bất biến cần thiết. Với `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` hoặc timeout, PEP phải **fail closed**. Nếu đã có bước ghi trước khi xin quyền, trả `403` cuối cùng cũng không sửa được hậu quả.

Luồng tham khảo:

```mermaid
flowchart TD
    A[Client yêu cầu approve] --> B[PEP xác thực actor và nạp facts]
    B --> C[PDP đánh giá policy]
    C --> D{Quyết định cuối PERMIT?}
    D -->|Không| E[Không thực hiện hành động; audit từ chối]
    D -->|Có| F[Bắt đầu transaction và bảo vệ facts]
    F --> G{Role, tenant, trạng thái, version còn hợp lệ?}
    G -->|Không| H[Rollback hoặc không ghi; báo conflict/deny]
    G -->|Có| I[Update có điều kiện + ghi audit/outbox trong transaction]
    I --> J{Commit thành công?}
    J -->|Không| H
    J -->|Có| K[Phản hồi thành công; phát sự kiện qua outbox]
```

PEP/PDP có thể cùng tiến trình hoặc tách service. Nguyên tắc không thay đổi: **phải có điểm cưỡng chế ở mọi đường vào nghiệp vụ** (HTTP, GraphQL, gRPC, worker, import/export), và không được tin `role`, `ownerId` hay `tenantId` do client tự khai.

## 4. Định nghĩa chuyển trạng thái rõ ràng

Một phép cập nhật an toàn thường được mô tả như **state machine**. Ví dụ hóa đơn:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> pending: submit (đúng quyền)
    pending --> approved: approve (đúng quyền và điều kiện)
    pending --> rejected: reject (đúng quyền)
    approved --> [*]
    rejected --> [*]
```

Với workflow minh họa này, không tồn tại chuyển trạng thái trực tiếp `draft → approved` hoặc `approved → pending`. Có quyền `invoice:approve` cũng không có nghĩa được tạo một chuyển trạng thái bị cấm.

| Trạng thái hiện tại | Action | Trạng thái đích | Điều kiện tối thiểu |
| --- | --- | --- | --- |
| `draft` | `invoice:submit` | `pending` | Người được phép submit, nội dung hợp lệ |
| `pending` | `invoice:approve` | `approved` | Đúng approver, tenant, hạn mức, không khóa, không tự duyệt |
| `pending` | `invoice:reject` | `rejected` | Có quyền reject, đúng tenant |
| `approved` | `invoice:approve` | Không chuyển | Không phê duyệt lần hai |
| `draft` | `invoice:approve` | Không chuyển | Phải submit trước |
| `pending` đang khóa | `invoice:approve` | Không chuyển | Trạng thái bảo vệ cấm duyệt |

**Bất biến giữa bảng:** `approvedBy`, `approvedAt` và `status=approved` phải cùng phản ánh **một lần commit**. Không được cập nhật `approvedBy` trước, sau đó lỗi ở bước thay `status` khiến hóa đơn vẫn pending nhưng đã có người phê duyệt.

## 5. TOCTOU: quyền đúng lúc kiểm tra có thể sai lúc ghi

Giả sử hai luồng hoạt động đồng thời:

```mermaid
sequenceDiagram
    actor A as Lan / approve
    participant S as API + PDP
    participant DB as Database
    actor B as Admin / revoke
    A->>S: Approve I17
    S->>DB: Read role + invoice pending
    DB-->>S: Lan là approver, I17 pending
    S-->>A: Nội bộ: PERMIT tại T1
    B->>DB: Thu hồi vai trò approver của Lan
    DB-->>B: Revoke committed tại T2
    S->>DB: UPDATE I17 approved tại T3
    Note over S,DB: Nguy hiểm nếu ghi không tái kiểm tra quyền
```

Một biến thể khác: tại T1 hóa đơn `pending`, request thứ hai đã chuyển nó sang `rejected` tại T2, request đầu vẫn ghi `approved` ở T3. Đây là **lost update/stale decision**.

Có nhiều cách bảo vệ, tùy mô hình dữ liệu và yêu cầu:

1. **Transaction + khóa các hàng liên quan:** Giữ trạng thái hóa đơn và những dữ liệu quyền **nằm trong cùng cơ sở dữ liệu/giao dịch** không đổi trái phép trong lúc chuyển trạng thái. Các thao tác quản trị thu hồi phải tuân cùng giao thức khóa.
2. **Optimistic concurrency control:** Kiểm tra `version`/`updatedAt` trong `UPDATE WHERE` và chỉ chấp nhận khi đúng phiên bản đã đánh giá; kiểm tra `affectedRows === 1`.
3. **Conditional update:** Đưa `tenantId`, `status=pending`, `frozen=false` vào điều kiện ghi. Dù request còn giữ bản sao `pending` cũ, database sẽ không ghi nếu điều kiện hiện tại đã thay đổi.
4. **Authorization epoch/version:** Nếu quyền được quản lý ngoài database tài nguyên, có thể dùng phiên bản cấp quyền và giao thức revalidation có thể kiểm chứng khi commit. Chỉ đọc cache hoặc kiểm tra sơ bộ trước transaction **không bảo đảm** thu hồi tức thời.
5. **Thiết kế thời điểm hiệu lực:** Xác định liệu quyết định có hiệu lực tại thời điểm tiếp nhận request, lúc bắt đầu job hay **lúc commit**. Nghiệp vụ rủi ro cao thường cần kiểm tra đủ mới tại lúc thực thi.

**Không nói chung rằng “có transaction là hết TOCTOU”.** Transaction chỉ bảo vệ những dữ liệu và ràng buộc nó thực sự khóa/kiểm tra ở hệ thống tham gia. Nếu role nằm ở IdP khác, token cũ hoặc cache ngoài transaction có thể vẫn tạo khoảng trống.

## 6. Mẫu code TypeScript: PDP và giao dịch có guard

Ví dụ sau dùng một chính sách đơn giản cho `invoice:approve`. Đây là **mã minh họa định nghĩa hợp đồng**, không phụ thuộc framework hay ORM cụ thể. Dữ kiện về actor và membership chỉ được nạp từ nguồn server có thẩm quyền.

### 6.1. Quyết định thuần từ facts

```ts
type InvoiceStatus = "draft" | "pending" | "approved" | "rejected";
type Effect = "PERMIT" | "DENY";

type Actor = {
  id: string;
  active: boolean;
};

type Membership = {
  actorId: string;
  tenantId: string;
  active: boolean;
  role: "viewer" | "approver" | "admin";
  approvalLimitMinor: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: InvoiceStatus;
  frozen: boolean;
  amountMinor: number;
  version: number;
};

type ApprovalFacts = {
  actor: Actor | null;
  membership: Membership | null;
  tenantId: string;
  invoice: Invoice;
  action: "invoice:approve";
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-approve-v1";

function decide(
  effect: Effect, reason: string
): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function authorizeApproval(facts: ApprovalFacts): Decision {
  const { actor, membership, invoice, tenantId, action } = facts;
  if (action !== "invoice:approve") {
    return decide("DENY", "UNKNOWN_ACTION");
  }
  if (!actor || actor.active !== true ||
      typeof actor.id !== "string" ||
      actor.id.length === 0) {
    return decide("DENY", "NO_ACTIVE_ACTOR");
  }
  if (!invoice || typeof tenantId !== "string" || !tenantId ||
      typeof invoice.id !== "string" || !invoice.id ||
      typeof invoice.tenantId !== "string" ||
      invoice.tenantId !== tenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }
  if (!membership || membership.active !== true ||
      membership.actorId !== actor.id ||
      membership.tenantId !== tenantId ||
      membership.role !== "approver") {
    return decide("DENY", "NO_APPROVER_MEMBERSHIP");
  }
  if (typeof invoice.createdBy !== "string" ||
      invoice.createdBy.length === 0 ||
      typeof invoice.frozen !== "boolean" ||
      !Number.isSafeInteger(invoice.amountMinor) ||
      invoice.amountMinor < 0 ||
      !Number.isSafeInteger(membership.approvalLimitMinor) ||
      membership.approvalLimitMinor < 0 ||
      !Number.isSafeInteger(invoice.version) ||
      invoice.version < 0) {
    return decide("DENY", "INVALID_POLICY_FACTS");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return decide("DENY", "INVOICE_NOT_APPROVABLE");
  }
  if (invoice.createdBy === actor.id) {
    return decide("DENY", "SELF_APPROVAL_FORBIDDEN");
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return decide("DENY", "OVER_LIMIT");
  }
  return decide("PERMIT", "APPROVAL_ALLOWED");
}
```

Hàm chỉ quyết định quyền. Nó **không ghi database**, không trả HTTP response và không xem `PERMIT` là bằng chứng trạng thái đã chuyển. Trong hệ thống thực, input phải được kiểm tra schema runtime, facts phải được gắn đúng principal và tenant từ nguồn tin cậy. Nếu một thuộc tính bắt buộc không lấy được hoặc PDP/PIP lỗi, **không được** cho phép dựa trên dữ kiện suy đoán.

### 6.2. PEP cưỡng chế và chuyển trạng thái

```ts
// PSEUDOCODE: tx, db, session, audit và HTTP là API minh họa.
async function approveInvoiceHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const tenantId = request.params.tenantId;
  const invoiceId = request.params.invoiceId;
  // Không nhận actorId, role, approvedBy hoặc status từ body.

  try {
    return await db.transaction(async tx => {
      // Khóa bản ghi hóa đơn và membership theo giao thức nhất quán.
      // Các giao dịch revoke phải dùng cùng quy ước nếu cần
      // hiệu lực thu hồi tức thời.
      const actor = await tx.loadActiveActor(identity.id);
      const membership = await tx.lockMembership(identity.id, tenantId);
      const invoice = await tx.lockInvoice(invoiceId, tenantId);
      if (!invoice) throw new NotFoundError();

      const facts = {
        actor, membership, tenantId, invoice,
        action: "invoice:approve",
      } as const;

      const decision = authorizeApproval(facts);
      if (decision.effect !== "PERMIT") {
        throw new AccessDeniedError(decision.reason);
      }

      // Conditional UPDATE: bảo vệ cả tenant, version và state.
      const changed = await tx.updateInvoiceWhere({
        id: invoice.id,
        tenantId,
        expectedVersion: invoice.version,
        expectedStatus: "pending",
        expectedFrozen: false,
        nextStatus: "approved",
        approvedBy: identity.id,
        approvedAt: tx.databaseNow(),
        nextVersion: invoice.version + 1,
      });
      if (changed !== 1) throw new ConflictError();

      // Cùng transaction với thay đổi nghiệp vụ.
      await tx.insertAuditEvent({
        actorId: identity.id,
        tenantId,
        invoiceId,
        action: "invoice:approve",
        effect: decision.effect,
        policyVersion: decision.policyVersion,
        outcome: "committed",
      });
      await tx.insertOutboxEvent({
        eventType: "invoice.approved",
        tenantId,
        invoiceId,
        version: invoice.version + 1,
        dedupeKey: "invoice-approved:" + invoice.id +
          ":" + (invoice.version + 1),
      });

      return { invoiceId, status: "approved" };
    });
  } catch (error) {
    // Không trả thành công hoặc phát event khi transaction rollback.
    // Ghi audit lỗi/từ chối qua kênh bảo mật bên ngoài transaction
    // đã rollback; không ghi dữ liệu nhạy cảm vào response.
    await recordDeniedOrFailedAttemptSafely(identity.id, invoiceId, error);
    return safeHttpErrorFor(error);
  }
}
```

**Điểm bắt buộc để ví dụ đúng trong thực tế:**

- `lockMembership` và `lockInvoice` chỉ có ý nghĩa khi DB/isolation và các luồng **thu hồi quyền/cập nhật trạng thái** thật sự tôn trọng cùng giao thức. Nếu role nằm ngoài DB, cần một phương án revalidation/phiên bản quyền khác.
- `updateInvoiceWhere` phải thực sự tạo câu ghi có điều kiện và trả số bản ghi thay đổi; `changed !== 1` là **không được công bố thành công**. Transaction rollback toàn bộ các bước trước đó khi ném lỗi.
- `insertAuditEvent` và `insertOutboxEvent` ở cùng transaction với cập nhật hóa đơn sẽ không tồn tại như một bản ghi “thành công” nếu giao dịch thất bại. Nhật ký cho request bị từ chối có thể cần kênh riêng; không nên gọi nó là bản ghi đã commit.
- `databaseNow()`, `safeHttpErrorFor` và các hàm khác là API minh họa. Một ORM cụ thể có thể không hỗ trợ khóa/điều kiện như ví dụ; phải kiểm thử semantics của DB thật.
- Nếu action đòi hỏi context như MFA gần đây hoặc phê duyệt hai người, các điều kiện đó cũng phải được đưa vào `authorizeApproval` và được kiểm tra lại theo hợp đồng hiệu lực khi commit.

## 7. Conditional update và optimistic locking trong SQL

Khi tài nguyên có cột phiên bản `version`, một mẫu cập nhật có điều kiện là:

```sql
-- Pseudocode PostgreSQL minh họa phần kiểm tra state/version.
-- Điều kiện quyền actor/tenant phải được bảo vệ riêng trong
-- transaction hoặc thể hiện bằng ràng buộc SQL có thẩm quyền.
UPDATE invoices
SET status = 'approved',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'pending'
  AND frozen = FALSE
  AND version = :expected_version
RETURNING id, version;
```

Nếu `RETURNING` rỗng, không được giả định “đã duyệt”. Đó có thể là xung đột phiên bản, hóa đơn đã chuyển trạng thái, sai tenant hoặc tài nguyên không tồn tại; xử lý như **xung đột/từ chối an toàn** và tùy policy có thể nạp lại dữ kiện để giải thích.

**Giới hạn của `WHERE`:** Nó bảo vệ các điều kiện nằm trong chính câu UPDATE, ví dụ tenant, state và version, **không tự kiểm tra role/ACL**. Nếu membership bị thu hồi đồng thời ở bảng khác hoặc nguồn IdP, phải thiết kế thêm khóa, điều kiện có thẩm quyền hoặc giao thức đồng bộ. Với DB snapshot isolation, hai transaction không mặc nhiên bảo vệ một **bất biến liên bảng** nếu không có khóa/ràng buộc phù hợp.

### Chọn mức độ nhất quán theo yêu cầu

| Công cụ | Có thể bảo vệ | Cần lưu ý |
| --- | --- | --- |
| **DB transaction** | Các ghi thuộc cùng transaction commit/rollback cùng nhau | Không tự bao gồm network/email/IdP ngoài DB |
| **Row lock** | Ngăn cập nhật xung đột trên hàng đã khóa khi giao thức dùng đúng | Không bảo vệ bảng/nguồn khác nếu không khóa chúng |
| **Optimistic version/CAS** | Chặn ghi đè dữ liệu đổi từ khi đọc | Phải kiểm tra số bản ghi cập nhật và xử lý retry |
| **Unique constraint** | Chặn bản ghi/khóa idempotency trùng | Cần quy định xử lý lỗi trùng, không chỉ bắt exception |
| **Serializable isolation** | Có thể ngăn nhiều anomaly trong DB theo semantics DB | Có thể phải retry serialization failure; không thay thế authorization |
| **Policy epoch/revalidation** | Phát hiện quyền/policy đã thay đổi | Phải bảo đảm độ mới và điểm thực thi phù hợp |
| **Transactional outbox** | Ghi state và ý định phát event một cách nguyên tử trong DB | Consumer vẫn phải xử lý event lặp và mất kết nối |

## 8. Idempotency: retry không được tạo hành động mới ngoài ý muốn

Request có thể bị gửi hai lần do client timeout, proxy retry hoặc queue giao message trùng. Nếu `invoice:approve` đã commit nhưng client không nhận response, retry có thể gây lỗi hoặc kích hoạt thông báo/side effect lần hai.

**Idempotency** giúp một thao tác logic có hiệu ứng mong muốn chỉ một lần, nhưng **không phải cơ chế thay thế authorization**.

Một thiết kế thường dùng:

1. Client hoặc server gắn `idempotencyKey` cho một ý định nghiệp vụ.
2. Server áp ràng buộc duy nhất lên **namespace của thao tác và idempotency key**; ghi kèm **tenant, actor, action và fingerprint của request** để ràng buộc key với một ý định cụ thể.
3. Trong transaction, chỉ một luồng được claim khóa; các luồng còn lại nhận kết quả trước đó hoặc đợi kết quả hợp lệ.
4. Kết quả thành công gắn với đúng bản ghi/trạng thái đã commit.
5. Retry với **cùng key nhưng payload, actor, tenant hoặc action khác** bị từ chối như xung đột, không được coi là cùng một lệnh.

```text
UNIQUE key:
  (operationNamespace, idempotencyKey)

Stored request binding:
  (tenantId, actorId, action, requestFingerprint)

Khi thấy key đã dùng:
  nếu binding không trùng -> CONFLICT, không thực thi
  nếu binding trùng và đã COMMITTED -> trả kết quả đã ghi phù hợp
  nếu đang PROCESSING -> đợi hoặc trả trạng thái retry có kiểm soát
```

Đối với một kết quả cũ, API cũng cần cân nhắc **kiểm tra quyền hiện tại và chính sách tiết lộ dữ liệu** trước khi trả lại nội dung nhạy cảm. Trả “đã xử lý” có thể khác với cho phép người đã bị thu hồi quyền xem toàn bộ hóa đơn.

Không được lưu idempotency key vào bộ nhớ cục bộ nếu hệ thống có nhiều instance mà yêu cầu cần bảo đảm xuyên instance; cần kho dữ liệu và ràng buộc có khả năng phối hợp đồng thời.

## 9. Không có transaction xuyên email, queue và DB: dùng outbox

Đây là lỗi phổ biến:

```ts
// SAI: gửi event trước khi DB chắc chắn commit.
await messageBroker.publish({ type: "invoice.approved", invoiceId });
await db.invoices.update({ id: invoiceId, status: "approved" });
```

Nếu bước DB lỗi, consumer đã nhận event “đã duyệt” trong khi hóa đơn vẫn pending. Đổi thứ tự cũng không giải quyết hoàn toàn: DB commit xong, process crash trước publish thì event bị mất.

**Transactional outbox**:

```mermaid
sequenceDiagram
    participant API as PEP / Business service
    participant DB as Transactional DB
    participant Relay as Outbox relay
    participant Bus as Message broker
    participant W as Consumer
    API->>DB: BEGIN + authz guards
    API->>DB: UPDATE invoice + INSERT outbox
    DB-->>API: COMMIT
    API-->>API: Trả trạng thái đã commit
    Relay->>DB: Đọc outbox chưa phát
    Relay->>Bus: Publish invoice.approved
    Bus->>W: Event (có thể giao lặp)
    W->>W: Idempotent processing / dedupe
    Relay->>DB: Đánh dấu đã phát
```

Việc cập nhật nghiệp vụ và ghi **ý định phát sự kiện** là nguyên tử trong **cùng DB transaction**. Relay có thể phát lại nếu crash sau publish nhưng trước lúc đánh dấu; consumer phải **idempotent**. Outbox giúp tránh “DB đã commit nhưng mất vĩnh viễn sự kiện” nếu relay được vận hành đúng, nhưng **không đảm bảo exactly-once delivery trên toàn hệ thống**.

Với thao tác ra ngoài như email, thanh toán hoặc gọi hệ thống đối tác, cần khóa deduplication, request ID và trạng thái xử lý rõ; nhiều nhà cung cấp hỗ trợ idempotency key nhưng phải xem hợp đồng cụ thể. Không thể rollback một email đã gửi bằng transaction DB.

## 10. Nhiều dịch vụ: saga, compensation và trạng thái trung gian

Một lệnh “duyệt và thanh toán hóa đơn” có thể bao gồm:

1. Đánh giá quyền duyệt ở service hóa đơn.
2. Chuyển hóa đơn sang trạng thái `approved` và ghi outbox.
3. Dịch vụ thanh toán khởi tạo lệnh chuyển tiền.
4. Dịch vụ thông báo gửi email.

Nếu bước 3 thất bại, **không thể tự rollback** transaction của bước 2 bằng transaction địa phương ở service thanh toán. Một thiết kế thích hợp có thể dùng **saga** và mô hình trạng thái:

```text
pending -> approved -> payment_pending -> paid
                          |
                          v
                     payment_failed
                          |
                          v
                   retry / manual_review
```

Việc “bù trừ” (compensation) phải là **hành động nghiệp vụ hợp lệ**, chẳng hạn hủy một reservation chưa chốt hoặc tạo giao dịch hoàn tiền theo quy trình, **không phải xóa dấu vết**. Có những thao tác không thể hoàn tác, nên cần thiết kế trạng thái `manual_review`, retry an toàn hoặc khôi phục.

**Không đưa quá nhiều bước khác hệ thống vào vùng transaction DB.** Transaction giữ lâu có thể gây khóa, timeout và deadlock; cân bằng giữa atomicity tại service và orchestration bất đồng bộ.

## 11. Tính nhất quán của role, tenant, ACL và cache

Trong authorization, trạng thái quan trọng không chỉ nằm ở bản ghi hóa đơn. Quyền có thể thay đổi ở những nguồn riêng:

| Dữ liệu | Ví dụ thay đổi đồng thời | Biện pháp phù hợp |
| --- | --- | --- |
| **Role/membership** | Admin thu hồi role approver | Định nghĩa hiệu lực thu hồi, khóa/revalidate theo nguồn có thẩm quyền |
| **ACL/owner** | Tài liệu chuyển chủ sở hữu | Bảo vệ owner/ACL version trước khi ghi |
| **Tenant membership** | User bị xóa khỏi tenant A | Không dùng role tenant B thay thế; tránh cache xuyên tenant |
| **Resource state** | Hóa đơn bị khóa hoặc đã duyệt | Conditional update với tenant/status/version |
| **Policy version** | Chính sách giảm hạn mức vừa được phát hành | Định nghĩa điểm policy mới có hiệu lực, cập nhật cache và test |
| **Token/session** | Token còn sống dù role đã bị thu hồi | TTL, introspection/revocation hoặc nguồn membership đủ mới |
| **Delegated job** | Người yêu cầu mất quyền export khi job còn trong queue | Xác định yêu cầu revalidation lúc thực thi, không dựa vào quyền rộng của worker |

Nếu hệ thống chỉ hứa **thu hồi có hiệu lực trong tối đa 5 phút**, cần minh bạch về rủi ro và kiểm thử độ trễ đó. Với quyền rủi ro cao yêu cầu **ngay lập tức**, phải thiết kế giao thức đồng bộ hơn; việc đọc token cũ hoặc cache TTL dài không đáp ứng.

Một token tự xác thực chữ ký là bằng chứng **danh tính/token hợp lệ** theo điều kiện phát hành, không mặc nhiên là bằng chứng mọi permission chưa thay đổi. Quyền **RBAC, ABAC, quyền đối tượng và tenant** phải được áp dụng theo policy hiện hành và thời điểm hiệu lực được quy định.

## 12. Xử lý lỗi và phản hồi không để lộ trạng thái nguy hiểm

| Tình huống | Hành vi an toàn | Phản hồi khả dĩ |
| --- | --- | --- |
| Không có session hợp lệ | Không đánh giá như người đã xác thực | `401` |
| PDP trả `DENY` hoặc không có `PERMIT` cuối | Không ghi dữ liệu | `403` hoặc `404` tùy chính sách tiết lộ |
| Membership/ACL/PIP không thể tải | Không tự suy quyền; fail closed | Lỗi dịch vụ hoặc từ chối an toàn |
| `expectedVersion` không khớp | Không ghi đè; client có thể nạp lại | `409`/`412` tùy giao thức |
| Trạng thái đã là `approved` | Không duyệt lại ngoài quy tắc idempotency | Conflict hoặc kết quả đã xử lý được kiểm chứng |
| Transaction timeout/deadlock/rollback | Không trả thành công khi chưa xác nhận commit | Lỗi/retry có kiểm soát và dùng idempotency |
| DB đã commit nhưng response mất | Retry xác minh idempotency trước khi tạo side effect mới | Trả lại kết quả có thể xác nhận |
| Outbox relay/consumer lỗi | Không thay đổi bất biến commit; retry hoặc đưa vào dead-letter | Giám sát và hòa giải |

Một số lỗi hệ thống có thể khiến client **không biết giao dịch đã commit hay chưa** (ví dụ mất kết nối đúng lúc COMMIT). Không được luôn giả định thất bại; khi retry phải truy vấn trạng thái/idempotency record một cách an toàn trước khi thực hiện lại.

**Đặc biệt:** Đừng ghi sự kiện “`approved`” hoặc `executionOutcome=committed` trong log nghiệp vụ trước khi DB xác nhận commit. Audit về một **ý định bị từ chối** có thể ghi riêng, nhưng **không được lẫn** với audit về một thao tác đã thực hiện.

## 13. Kiểm toán và quan sát tính nhất quán

Một bản ghi audit hữu ích nên cho phép phân biệt **quyết định**, **thao tác ghi** và **side effect bất đồng bộ**.

| Thuộc tính | Ví dụ | Giúp kiểm tra |
| --- | --- | --- |
| `requestId`, `idempotencyKey` | ID tương quan | Request lặp thuộc cùng ý định hay không |
| `actorId`, `tenantId`, `action` | `user:lan`, `A`, `invoice:approve` | Ai thực hiện trong phạm vi nào |
| `resourceId`, `versionBefore/After` | `I17`, `4/5` | Tài nguyên nào chuyển phiên bản |
| `decision`, `reason`, `policyVersion` | `PERMIT`, `APPROVAL_ALLOWED`, `v1` | Vì sao policy cho phép |
| `transactionOutcome` | `committed`, `rolled_back`, `conflict` | Kết quả ghi tại nguồn sự thật |
| `outboxEventId`, `consumerStatus` | ID sự kiện, `processed` | Bước phân tán nào đã hoàn tất |
| `recheckOutcome` | `permission_still_valid` | Các bất biến nào được xác nhận lúc commit |

Nhật ký thất bại và số liệu vận hành cần giám sát: số `DENY`, `version conflict`, deadlock/serialization retry, số outbox event tồn đọng, job xử lý trùng, lệnh `approved` không có event phụ thuộc hoặc event không có bản ghi gốc. Một quy trình **reconciliation** theo lịch có thể phát hiện và sửa những trạng thái lệch theo quy tắc nghiệp vụ có kiểm soát.

Tránh log access token, mật khẩu, toàn bộ nội dung hóa đơn hoặc dữ liệu nhạy cảm không cần thiết. Hạn chế ai được xem/sửa log và lưu dấu vết các thao tác khôi phục bằng actor và lý do rõ ràng.

## 14. Những anti-pattern thường gây mất nhất quán

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Kiểm tra quyền một lần ở UI rồi để server tự ghi | API có thể bị gọi trực tiếp hoặc permission đã đổi | Cưỡng chế ở server tại PEP và lúc ghi |
| `if (authorized) updateById(id)` không có tenant/version | TOCTOU, IDOR/BOLA, lost update | Query theo tenant, revalidate và conditional update |
| Ghi `approvedBy` trước, sau đó mới kiểm tra trạng thái | Trạng thái nửa vời khi bị từ chối | Kiểm tra trước, cập nhật nguyên tử trong transaction |
| Gửi event/email trước khi DB commit | Consumer nhận sự kiện sai so với nguồn sự thật | Transactional outbox và consumer idempotent |
| DB commit xong mới publish mà không có outbox | Crash gây mất event | Ghi outbox cùng transaction |
| Nhận retry như một request hoàn toàn mới | Trùng hiệu ứng, thanh toán/thông báo nhiều lần | Idempotency key + constraint + dedupe |
| Dùng cache role/ACL cũ không có hợp đồng thu hồi | Cấp quyền sau khi đã bị revoke | TTL/invalidation/revalidation phù hợp rủi ro |
| Dùng `admin` tenant A để xử lý tenant B | Phân quyền xuyên tenant | Kiểm tra tenant ở facts lẫn điều kiện DB |
| Dùng transaction nhưng không khóa/kiểm tra membership | Quyền thay đổi ở nguồn khác không được bảo vệ | Giao thức đồng bộ hoặc authz epoch khi cần |
| Tự retry mọi lỗi mà không đọc trạng thái hiện tại | Retry có thể ghi đè state/vi phạm quy trình | Phân biệt transient error, conflict, deny; re-evaluate |

Một lời giải “catch exception rồi trả 403” **không đủ** nếu đã ghi dữ liệu hay phát event trước khi exception. Fail-safe phải được thiết kế từ **thứ tự thao tác và ràng buộc commit**.

## 15. Ma trận kiểm thử trạng thái nhất quán

Fixture: Lan là `approver` tại tenant A, tài khoản hoạt động, hạn mức **25 triệu đồng**. Hóa đơn I17 thuộc A, do Minh lập, số tiền **18 triệu đồng**, đang `pending`, `frozen=false`, `version=4`. Hệ thống yêu cầu audit/outbox đi cùng transaction khi phê duyệt.

| Ca | Kịch bản | Kỳ vọng về quyền/trạng thái |
| --- | --- | --- |
| 1 | Lan duyệt I17, không có cạnh tranh | Một commit: `status=approved`, `version=5`, `approvedBy=Lan`; có audit/outbox tương ứng |
| 2 | Minh, người tạo, tự duyệt I17 | `DENY`; I17 giữ `pending`, không có outbox `approved` |
| 3 | User viewer yêu cầu duyệt | `DENY`; không ghi |
| 4 | Lan tại A gửi ID hóa đơn thuộc B | `DENY`/`404`; không thay đổi tenant B |
| 5 | I17 bị `frozen` sau khi Lan đọc | Conditional update/guard không cho commit trái trạng thái |
| 6 | Request thứ hai chuyển I17 sang `rejected` | Request duyệt với version cũ thất bại; không ghi đè |
| 7 | Lan mất quyền approver trước commit | Theo hợp đồng thu hồi, guard ngăn commit nếu quyền phải có hiệu lực ngay |
| 8 | Policy giảm hạn mức xuống 10 triệu trước commit | Không commit nếu yêu cầu quyền/policy mới phải có hiệu lực tại commit |
| 9 | PDP/PIP timeout | Không có `PERMIT` hợp lệ; không ghi |
| 10 | DB ném exception sau UPDATE trước khi insert outbox | Rollback UPDATE; không có bản ghi `approved` |
| 11 | Insert outbox/audit thất bại trong transaction | Rollback cả chuyển trạng thái nếu đó là thành phần bắt buộc |
| 12 | DB commit thành công nhưng API mất response | Retry cùng key không tạo lần phê duyệt/event mới |
| 13 | Hai request dùng cùng idempotency key nhưng khác payload | Trả conflict, không thực hiện cả hai lệnh |
| 14 | Outbox relay crash sau publish, trước khi đánh dấu đã gửi | Event có thể giao lại; consumer không tạo side effect trùng |
| 15 | Consumer nhận event không đúng tenant/resource | Từ chối hoặc cách ly sự kiện; không dùng quyền worker để vượt tenant |
| 16 | Retry request `approve` khi invoice đã `approved` | Không phê duyệt mới; chỉ trả kết quả idempotent nếu đúng ý định đã xác minh |
| 17 | Đổi `approvedBy` trong request body | Server bỏ qua hoặc từ chối trường cấm; chỉ dùng actor xác thực |
| 18 | Role còn trong JWT cũ nhưng đã revoke ở kho quyền | Quyết định dùng nguồn/độ mới phù hợp hợp đồng thu hồi, không tự tin claim cũ |
| 19 | Email gửi lỗi sau khi hóa đơn đã approved | Trạng thái DB vẫn nhất quán; outbox retry/đánh dấu lỗi, không rollback commit đã xảy ra |
| 20 | Một job nền gọi thẳng thao tác update bỏ qua HTTP controller | Service/worker PEP vẫn cưỡng chế quyền; không có đường bypass |

Các lớp kiểm thử nên triển khai:

1. **Unit test PDP:** phủ role, tenant, owner, self-approval, amount, status, frozen và policy version; trường hợp thiếu facts phải không cho `PERMIT`.
2. **Integration test DB:** kiểm tra số hàng cập nhật, rollback, khóa hàng, isolation, optimistic version và các ràng buộc duy nhất **trên DB thật**; không chỉ mock một transaction.
3. **Concurrency test:** chạy hai lệnh duyệt/từ chối đồng thời; thu hồi membership hoặc khóa tài nguyên trong lúc request đang chờ. Khẳng định mọi kết quả đã commit thỏa bất biến.
4. **Contract test PEP/PDP:** giả lập `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, timeout; PEP chỉ cho thực thi sau `PERMIT` cuối cùng và không lộ dữ liệu qua response lỗi.
5. **Failure injection:** cho process crash trước COMMIT, sau COMMIT, trước/sau publish, trong consumer; kiểm thử retry, outbox và idempotency.
6. **Kiểm thử đường gọi khác:** REST, GraphQL, import/export, cron, job queue và API nội bộ phải cùng áp dụng các bất biến.

**Đừng chỉ assert HTTP status.** Cần xác minh trạng thái DB, event/outbox, nhật ký audit, tính duy nhất của side effect và ranh giới tenant sau mọi ca bị từ chối hoặc lỗi.

## 16. Bài tập vận dụng

Một ứng dụng phê duyệt đơn hàng dùng ba service: `order-api`, `approval-service` và `notification-worker`. Actor An tại tenant North được duyệt đơn O1 đang pending, nhưng request có thể được gửi lại khi mạng lỗi. Quy trình hiện tại:

```text
1. API hỏi PDP -> PERMIT
2. API gửi email "O1 đã duyệt"
3. API cập nhật order.status = approved
4. API trả 200
```

Hãy phân tích:

1. Nếu bước 3 lỗi, trạng thái nhất quán bị phá vỡ như thế nào?
2. Nếu bước 3 commit nhưng bước 4 mất kết nối, retry có thể gây hệ quả gì?
3. Nếu một quản trị viên thu hồi quyền của An ở giữa bước 1 và 3, cần thêm cơ chế nào?
4. Nếu O1 thuộc tenant South, chỉ sửa `orderId` trong request có làm An được duyệt không?
5. Thiết kế lại quy trình để ghi trạng thái, audit, event và thông báo có thể phục hồi sau crash.
6. Nếu email đã gửi thì transaction database có rollback email được không?

**Đáp án tham khảo:**

| Câu | Cách xử lý đúng | Giải thích |
| --- | --- | --- |
| 1 | Email đã gửi nhưng order chưa duyệt: trạng thái phân tán sai | Không phát side effect trước commit |
| 2 | Có thể tạo email/event hai lần hoặc phê duyệt lại nếu không có guard | Dùng idempotency, status/version và dedupe |
| 3 | Giao thức tái xác nhận quyền/khóa/phiên bản authz phù hợp yêu cầu thu hồi | `PERMIT` cũ không luôn hợp lệ lúc commit |
| 4 | **Không**. Kiểm tra actor, tenant, tài nguyên tại PDP/DB | Biết ID không cấp quyền cấp đối tượng |
| 5 | Transaction ghi order + audit + outbox; relay publish, consumer idempotent | Giữ atomicity nội bộ và eventual delivery an toàn |
| 6 | **Không**. Email là side effect ngoài DB, cần trạng thái/luồng bù trừ hoặc xử lý nghiệp vụ | Không hứa rollback xuyên hệ thống không có giao thức thích hợp |

## 17. Ghi nhớ

**Giữ trạng thái nhất quán** là phần không thể thiếu của **fail-safe authorization**. Không chỉ hỏi “ai được làm gì?” mà còn phải hỏi **“khi nào quyền có hiệu lực, trạng thái nào được chuyển, điều kiện nào phải đúng lúc commit, lỗi/retry để lại gì?”**. PEP chỉ cho thực thi sau quyết định `PERMIT` cuối cùng; transaction, khóa/conditional update và version bảo vệ các bất biến của DB; idempotency và outbox xử lý request lặp cùng side effect bất đồng bộ; saga và hòa giải xử lý những bước không thể rollback xuyên dịch vụ. Mọi thao tác phải giữ đúng **RBAC/ABAC, quyền theo đối tượng và ranh giới tenant**, từ đánh giá đến commit, đồng thời có **audit và kiểm thử đồng thời/lỗi** để chứng minh không tạo trạng thái trái quyền.
