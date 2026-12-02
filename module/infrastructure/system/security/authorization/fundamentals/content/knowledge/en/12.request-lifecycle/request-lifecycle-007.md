# Enforce decision — Thực thi quyết định phân quyền trong vòng đời request

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **đánh giá quyết định phân quyền** (evaluate/decide) với **thực thi quyết định** (enforce), nhận ra trách nhiệm của PEP trong vòng đời một request.
2. Thiết kế nguyên tắc **chỉ Permit cuối cùng đáng tin cậy mới được đi tiếp**, với đúng subject, action, resource, tenant và context; xử lý Deny, NotApplicable, Indeterminate, timeout và lỗi response theo hướng fail closed.
3. Thực hiện đúng **obligations**, lọc dữ liệu được trả về và bảo vệ các thao tác có tác dụng phụ tại server thay vì chỉ dựa vào UI.
4. Hạn chế **time-of-check/time-of-use (TOCTOU)** bằng điều kiện truy vấn, version, transaction và quy tắc thu hồi quyền phù hợp.
5. Kiểm thử enforcement trên các đường REST, GraphQL, export, attachment và job nền; ghi audit phân biệt quyết định với kết quả thực thi.

## 1. Enforce decision là gì?

Trong authorization, **Policy Decision Point (PDP)** đánh giá một yêu cầu và cho biết nên **Permit** hay không; **Policy Enforcement Point (PEP)** là thành phần **áp dụng quyết định đó vào hành vi thực tế của hệ thống**. Nói cách khác, PDP trả lời *“Yêu cầu này có được phép không?”*, còn PEP bảo đảm *“Hệ thống chỉ thực hiện đúng điều đã được cho phép.”*

Xét ứng dụng quản lý tài liệu nhiều doanh nghiệp (*multi-tenant*):

- **Subject:** Minh đã xác thực, là `editor` active trong tenant `T-A`.
- **Action:** `document.update`.
- **Resource:** tài liệu `D-101`, tenant `T-A`, owner Minh, trạng thái `draft`.
- **Context:** phiên còn hiệu lực; chính sách chỉ cho sửa tài liệu draft do chính editor sở hữu.

PDP có thể trả `Permit`. Nhưng nếu sau đó handler nhận toàn bộ body rồi sửa cả `ownerId`, `tenantId` và `status`, thì **enforcement vẫn sai**: quyết định cho sửa nội dung đã bị mở rộng thành chuyển owner, chuyển tenant hoặc duyệt tài liệu.

**Enforce decision không phải chỉ viết `if (allow)`.** PEP phải kiểm soát đúng **action, resource, phạm vi thuộc tính, tập dữ liệu, thời điểm và tác dụng phụ** mà quyết định cho phép.

### Khác biệt giữa các bước trong request lifecycle

| Bước | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Authenticate** | Xác định người gọi thực và trạng thái phiên | Xác thực Minh qua session/token |
| **Resolve request** | Ánh xạ route thành action và lấy resource thật | `PATCH /documents/D-101` → `document.update` |
| **Collect attributes** | Nạp role, membership, owner, tenant, status | Lấy `D-101.tenantId` từ database |
| **Decide** | PDP đánh giá rule RBAC/ABAC/quan hệ | `Permit` cho Minh sửa `D-101` |
| **Enforce** | PEP chặn hoặc giới hạn thao tác đúng quyền | Chỉ update các trường cho phép, trên đúng tài liệu |
| **Execute and audit** | Thực hiện nghiệp vụ, lưu kết quả và truy vết | Update có điều kiện, audit, outbox |

**Authentication không thay thế authorization.** Người dùng đã đăng nhập có thể không được sửa tài liệu của đồng nghiệp, dù cùng tenant và cùng vai trò.

## 2. PEP phải bảo vệ những đường đi nào?

Một hệ thống thực có thể có nhiều điểm vào:

- REST endpoint như `GET /documents/:id`, `PATCH /documents/:id`, `POST /documents/:id/share`.
- GraphQL query/mutation, gRPC, WebSocket message hoặc CLI nội bộ.
- Tệp đính kèm, signed URL, API search/count/export và công cụ tạo báo cáo.
- Background worker, scheduler, message consumer hoặc thao tác thông qua service account.

Ẩn một nút trên UI là cách cải thiện trải nghiệm, **không phải enforcement an ninh**. Client có thể tự gửi HTTP request, sửa ID hoặc tự gọi endpoint không có nút tương ứng.

Điểm thực thi có thể nằm ở middleware, controller, command handler, service layer, query filter hoặc tầng database. Trách nhiệm cần được phân chia rõ:

| Tầng | Kiểm soát phù hợp | Giới hạn nếu dùng đơn lẻ |
| --- | --- | --- |
| **Gateway / API middleware** | Xác thực, chặn action/route sơ bộ, rate limit | Có thể chưa biết owner và trạng thái của resource |
| **Service / command handler** | Enforce policy theo action và resource thực, kiểm soát nghiệp vụ | Bị bỏ qua nếu đường job/gRPC gọi thẳng repository |
| **Repository / database** | Giới hạn tenant, owner, status, version và tập hàng | Không tự hiểu toàn bộ quy trình phê duyệt hay obligations |
| **Worker / file service** | Kiểm tra scope job, quyền tải, xuất dữ liệu | Dễ coi service account là toàn quyền nếu thiếu bối cảnh người yêu cầu |

**Defense in depth** là kết hợp các lớp trên, không phải đặt ra một cổng kiểm tra rồi coi mọi code phía sau đều an toàn.

## 3. Hợp đồng giữa PDP và PEP: kết quả nào có thể thực thi?

Một số policy engine có các kết quả:

| Kết quả cuối cùng | Ý nghĩa | Hành vi của PEP |
| --- | --- | --- |
| **Permit** | Có căn cứ cho phép theo policy đang áp dụng | Có thể tiếp tục **nếu** kết quả tin cậy, còn hạn, đúng request và obligations đã được đáp ứng |
| **Deny** | Chính sách chủ động từ chối | Không thực thi |
| **NotApplicable** | Không có policy phù hợp trong phạm vi đánh giá | Không thực thi nếu không có Permit cuối cùng |
| **Indeterminate** | Đánh giá lỗi hoặc thiếu dữ liệu cần thiết | Không thực thi, ghi lỗi đánh giá |
| **Không nhận được kết quả** | PDP timeout, mất kết nối hoặc lỗi giao thức | Không thực thi, trả lỗi phù hợp |

Không phải engine nào cũng dùng đúng bốn tên effect. Bất kể cách biểu diễn, **thiếu một Permit cuối cùng hợp lệ thì không được làm hành động được bảo vệ**. Đây là **deny by default / fail closed**.

### Một Permit cần khớp đúng yêu cầu

Một kết quả quyết định minh họa:

~~~json
{
  "requestId": "req-71a",
  "subjectId": "user-minh",
  "action": "document.update",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "expiresAtMs": 1795860000000,
  "obligations": ["audit"]
}
~~~

PEP không được chỉ đọc `effect` rồi bỏ qua các trường còn lại. Cần bảo đảm:

1. **Nguồn đáng tin:** quyết định đến từ PDP được cấu hình, có kênh xác thực giữa các service (như mTLS) hoặc xác minh tính toàn vẹn phù hợp, không phải JSON do browser tự gửi.
2. **Khớp subject:** quyết định dùng cho người gọi/effective subject thực sự của request.
3. **Khớp action:** `document.read` không được tái sử dụng thành `document.update`.
4. **Khớp resource và tenant:** kết quả của `D-101`/`T-A` không được dùng cho `D-202`/`T-B`.
5. **Độ mới:** quyết định chưa quá hạn, thỏa yêu cầu về policy version, membership và thuộc tính đã được đánh giá.
6. **Nghĩa vụ bắt buộc:** PEP hiểu và thực thi mọi obligation cần thiết; không phớt lờ điều kiện chưa hỗ trợ.

`requestId` giúp ngăn kết quả bất đồng bộ bị ghép nhầm; **một request ID đơn lẻ không thay thế việc kiểm tra subject/action/resource/tenant**.

### Deny và lỗi hạ tầng không giống nhau

Nếu PDP trả `Deny` vì Minh không phải owner, đây là **quyết định chính sách có cơ sở**. Nếu PDP mất kết nối, PEP chưa có quyết định hợp lệ: nó **vẫn chặn action**, nhưng log là lỗi đánh giá/vận chuyển và API có thể trả `503` thay vì `403`. Điều này giúp chẩn đoán sự cố mà không mở quyền.

Một Permit cũng **không bảo đảm action đã thành công**: record có thể đổi trạng thái hoặc version trước khi cập nhật; cần ghi riêng `authorizationDecision = Permit` và `executionOutcome = Conflict`.

## 4. Quy trình enforce decision theo từng bước

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant DB as Database / PIP
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Authenticate + xác định action chuẩn
    E->>DB: Resolve resource và tenant thật
    DB-->>E: Owner, status, tenant, version
    E->>DB: Nạp role và membership đúng tenant
    DB-->>E: Thuộc tính đáng tin
    E->>D: Evaluate subject/action/resource/context
    D-->>E: Decision + scope + obligations
    E->>E: Xác minh nguồn, binding, hiệu lực
    alt Không có Permit đáng tin
        E-->>C: 403/404/503; không side effect
    else Permit, obligations đã đáp ứng
        E->>DB: Conditional update trong transaction
        alt Ghi thành công
            DB-->>E: Record đã đổi + audit/outbox
            E-->>C: 200/204
        else Điều kiện không còn đúng
            DB-->>E: Không cập nhật
            E-->>C: 409 hoặc kết quả an toàn khác
        end
    end
~~~

### Bước 1 — Xác thực actor và ánh xạ action chuẩn

Actor phải đến từ session/token đã được server kiểm tra. PEP ánh xạ route/command thành mã `document.update` được định nghĩa trong policy. Không cho client tự khai `action = document.read` để vượt rule sửa, cũng không suy quyền chỉ từ HTTP method `PATCH`.

Với **impersonation/delegation**, cần phân biệt actor thực, effective subject và giới hạn của phiên ủy quyền. Permit của effective subject không đương nhiên hợp thức hóa việc actor được phép đại diện cho người đó.

### Bước 2 — Resolve resource và thuộc tính đáng tin

Client gửi `documentId` là một định danh cần tra cứu, **không phải bằng chứng sở hữu**. PEP nạp owner, tenant, classification, trạng thái và các quan hệ cần thiết từ nguồn có thẩm quyền. Tra membership của actor **tại tenant thực của tài liệu**, không chỉ dựa vào tenant hiển thị trên UI.

### Bước 3 — Nhận quyết định cuối cùng

PDP đánh giá RBAC, ABAC, ownership/relationship, tenant và context, rồi áp dụng thuật toán kết hợp policy nếu có nhiều rule. PEP chỉ dùng **kết quả sau kết hợp**. Một Permit của rule role không được vượt qua Deny từ rule cách ly tenant hoặc trạng thái tài liệu.

### Bước 4 — Enforce obligations và scope

Kết quả Permit có thể yêu cầu:

- Ghi audit có độ tin cậy phù hợp.
- Thực hiện step-up authentication trước action nhạy cảm.
- Che các trường `salary`, `secret` hoặc dữ liệu cần mask.
- Giới hạn tập bản ghi trả về theo subject/tenant.
- Giới hạn hành động theo phiên bản, thời hạn hoặc số lần sử dụng.

PEP phải có mã thực hiện nghĩa vụ **đúng thời điểm**. Nếu chưa hỗ trợ một nghĩa vụ bắt buộc, không trả dữ liệu chưa che hay thực thi action trái yêu cầu. *Advice* không bắt buộc phải được phân biệt rõ với *obligation* trong hợp đồng policy.

### Bước 5 — Thực thi với ràng buộc tại điểm ghi

Sau Permit, hành động vẫn phải giữ giới hạn về action, trường dữ liệu và trạng thái resource. Với thao tác ghi, cần cân nhắc transaction, khóa, version hoặc `UPDATE ... WHERE` để tránh **TOCTOU**. Với đọc dữ liệu, lọc row/field trước khi trả response, không gửi cả dữ liệu rồi trông chờ client ẩn phần nhạy cảm.

### Bước 6 — Audit quyết định và kết quả

Ghi đủ actor, action, resource, tenant, policy, effect, reason an toàn và kết quả thực thi. Không ghi sai `Succeeded` nếu chỉ vừa nhận `Permit`. Nếu có tác dụng phụ bên ngoài (email/webhook), hãy dùng cơ chế như transactional outbox và consumer idempotent tùy yêu cầu nhất quán.

## 5. Ví dụ TypeScript: kiểm tra decision ở PEP

Ví dụ sau minh họa **hợp đồng nội bộ giữa server và PDP**. Nó không phải một authorization SDK sẵn có; các phần xác thực dịch vụ, vận chuyển PDP và repository phải được cấu hình cho hệ thống thật.

~~~ts
type Action = "document.read" | "document.update";
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type AuthzInput = {
  requestId: string;
  subjectId: string;
  action: Action;
  resourceId: string;
  tenantId: string;
};

type PdpDecision = AuthzInput & {
  effect: Effect;
  policyId: string;
  expiresAtMs: number;
  obligations: string[];
};

type EnforcementResult =
  | { kind: "allowed"; obligations: string[]; policyId: string }
  | { kind: "denied"; reason: string }
  | { kind: "unavailable"; reason: string };

const MAX_DECISION_TTL_MS = 5000; // Ví dụ; giá trị thật theo policy.
const SUPPORTED_OBLIGATIONS = new Set(["audit", "require-step-up"]);

function parseDecision(
  raw: unknown,
  input: AuthzInput,
  nowMs: number
): EnforcementResult {
  if (typeof raw !== "object" || raw === null) {
    return { kind: "unavailable", reason: "MALFORMED_DECISION" };
  }

  const v = raw as Record<string, unknown>;
  const knownEffect = v.effect === "Permit" ||
    v.effect === "Deny" ||
    v.effect === "NotApplicable" ||
    v.effect === "Indeterminate";

  if (!knownEffect ||
      v.requestId !== input.requestId ||
      v.subjectId !== input.subjectId ||
      v.action !== input.action ||
      v.resourceId !== input.resourceId ||
      v.tenantId !== input.tenantId) {
    return { kind: "unavailable", reason: "DECISION_SCOPE_MISMATCH" };
  }

  if (v.effect === "Deny") {
    return { kind: "denied", reason: "POLICY_DENIED" };
  }
  if (v.effect === "NotApplicable") {
    return { kind: "denied", reason: "NO_EXPLICIT_ALLOW" };
  }
  if (v.effect === "Indeterminate") {
    return { kind: "unavailable", reason: "POLICY_INDETERMINATE" };
  }

  // Với Permit phải có đủ metadata để PEP tin vào kết quả.
  if (typeof v.policyId !== "string" || !v.policyId ||
      typeof v.expiresAtMs !== "number" ||
      !Number.isSafeInteger(v.expiresAtMs) ||
      v.expiresAtMs <= nowMs ||
      v.expiresAtMs > nowMs + MAX_DECISION_TTL_MS ||
      !Array.isArray(v.obligations) ||
      !v.obligations.every((o: unknown) =>
        typeof o === "string" && SUPPORTED_OBLIGATIONS.has(o))) {
    return { kind: "unavailable", reason: "INVALID_PERMIT" };
  }

  return {
    kind: "allowed",
    policyId: v.policyId,
    obligations: v.obligations as string[]
  };
}
~~~

Hàm `parseDecision` thể hiện ba lớp kiểm tra: **effect cuối**, **ràng buộc với request**, **tính hợp lệ/độ mới của Permit và obligations**. Thực tế còn phải xác minh **nguồn PDP** bằng kênh/tín nhiệm phù hợp, policy version, định dạng chữ ký nếu dùng token quyết định và những điều kiện freshness cần thiết theo nghiệp vụ.

Nếu policy yêu cầu so khớp context version (chẳng hạn phiên bản membership hoặc owner), cần thêm thuộc tính đó vào hợp đồng và đối chiếu; ví dụ tối giản trên mới ràng buộc các ID và thời hạn.

### Enforce trong một command handler

Giả sử dữ liệu được định nghĩa:

~~~ts
type Actor = {
  id: string;
  stepUpVerified: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  active: boolean;
};
~~~

Handler minh họa:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // requireActor, db, pdp, audit và response là API minh họa.
  const actor: Actor = await requireActor(request);
  const requestId = trustedRequestId(request);

  // Resolve resource từ server; không dùng owner/tenant từ body.
  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocument(documentId);
    if (!doc) return notFound();
    membership = await db.findMembership(actor.id, doc.tenantId);
  } catch {
    return serviceUnavailable();
  }

  // Kiểm tra cục bộ mang tính defense in depth.
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== doc.tenantId ||
      !membership.active ||
      membership.role !== "editor" ||
      doc.ownerId !== actor.id ||
      doc.status !== "draft") {
    return forbidden();
  }

  const input: AuthzInput = {
    requestId,
    subjectId: actor.id,
    action: "document.update",
    resourceId: doc.id,
    tenantId: doc.tenantId
  };

  let raw: unknown;
  try {
    raw = await pdp.evaluate(input);
  } catch {
    await auditBestEffortFailure(input, "PDP_UNAVAILABLE");
    return serviceUnavailable();
  }

  const outcome = parseDecision(raw, input, Date.now());
  if (outcome.kind === "denied") {
    await auditBestEffortDecision(input, "Deny");
    return forbidden();
  }
  if (outcome.kind !== "allowed") {
    await auditBestEffortFailure(input, outcome.reason);
    return serviceUnavailable();
  }

  // Xử lý obligation tường minh trước khi thực thi.
  if (outcome.obligations.includes("require-step-up") &&
      !actor.stepUpVerified) {
    return forbidden();
  }

  // PATCH chỉ cho cập nhật các trường nội dung đã qua kiểm tra.
  const changes = validateEditableDocumentFields(request);

  try {
    return await db.transaction(async (tx) => {
      const updated = await tx.updateOwnedDraftIfCurrent({
        id: doc.id,
        tenantId: doc.tenantId,
        ownerId: actor.id,
        version: doc.version,
        changes
      });
      if (!updated) return conflict();

      // Audit bắt buộc luôn ở cùng transaction với ghi nghiệp vụ.
      // Thực thi được nghĩa vụ "audit" từ PDP; policy nội bộ này
      // cũng yêu cầu audit cho mọi update dù PDP không liệt kê.
      await tx.insertAudit({
        actorId: actor.id,
        action: input.action,
        resourceId: doc.id,
        tenantId: doc.tenantId,
        policyId: outcome.policyId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        type: "document.updated",
        documentId: doc.id,
        tenantId: doc.tenantId
      });
      return ok({ id: doc.id, version: updated.version });
    });
  } catch {
    // Không được trả thành công khi transaction không hoàn tất.
    return serviceUnavailable();
  }
}
~~~

Các hàm repository ở ví dụ mang tính **minh họa**, không thể chạy độc lập nếu chưa có implementation. `tx.updateOwnedDraftIfCurrent` phải bảo vệ tenant, owner, trạng thái draft, version và tư cách thành viên hợp lệ theo yêu cầu nhất quán; nếu không, còn rủi ro cập nhật sau khi quyền bị thu hồi.

Nếu kết nối bị mất **sau khi database đã commit**, HTTP 503 không chứng minh action chưa xảy ra. Với các action cần chống lặp, hãy dùng idempotency key, transaction ID và cơ chế đối soát. Ví dụ audit trong cùng transaction giả định database hỗ trợ thay đổi nghiệp vụ và audit nguyên tử; nếu audit nằm ở dịch vụ khác, cần outbox hoặc thiết kế tin cậy tương đương.

## 6. Bảo vệ điều kiện ngay lúc ghi: chống TOCTOU

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi điều kiện cấp quyền đúng lúc PDP đánh giá nhưng đổi trước khi resource được sửa.

~~~text
T1: PEP/PDP cho Minh sửa D-101 khi còn draft.
T2: Request khác chuyển D-101 sang approved.
T3: Code cũ vẫn cập nhật D-101 vì tin Permit tại T1.
~~~

Giải pháp tùy hệ thống là kết hợp **kiểm tra quyền ban đầu** với **cập nhật có điều kiện**, version và transaction:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

Nếu không có hàng nào trả về, không được coi thao tác thành công; có thể trả `409 Conflict` hoặc phản hồi phù hợp với chiến lược chống lộ resource. Tùy isolation level và cách hệ thống thay đổi membership, câu SQL này **không tự bảo đảm** chống mọi race thu hồi quyền ở transaction khác. Phải xác định khi nào một thay đổi quyền có hiệu lực, và dùng lock, version hoặc cơ chế đồng bộ theo yêu cầu.

### Điều kiện đã đổi sau Permit không nhất thiết có nghĩa PDP sai

PDP có thể đã đánh giá đúng ở T1. Thao tác ghi thất bại ở T3 là **execution conflict**, không nên chỉnh lại lịch sử thành `Deny`. Audit và metrics phải phản ánh đúng hai sự kiện: Permit từng được cấp và lệnh không được thực hiện vì điều kiện ghi đã đổi.

## 7. Enforce khi đọc: lọc hàng và trường dữ liệu

Không chỉ lệnh ghi mới cần enforcement. Một `GET /documents` có thể trả cả danh sách, tên file, số lượng và metadata của tài liệu thuộc tenant khác nếu chỉ kiểm tra “user đã đăng nhập”.

Giả sử policy đọc cho phép thành viên active của tenant xem tài liệu `normal`; tài liệu `restricted` chỉ owner active được xem. Một cách bảo vệ ở tầng truy vấn:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (
    d.classification = 'normal'
    OR d.owner_id = :authenticated_actor_id
  )
ORDER BY d.created_at DESC
LIMIT :limit OFFSET :offset;
~~~

**Điều kiện SQL là biểu diễn của policy cụ thể trong ví dụ**, không phải quy tắc chung cho mọi tài liệu. Khi có sharing, project membership, classification khác hoặc obligation che trường, truy vấn và serializer phải phản ánh đầy đủ quy tắc.

Những điểm cần kiểm tra:

- **Row-level:** chỉ lấy resource nằm trong tập quyền; không lấy toàn bộ rồi lọc ở browser.
- **Field-level:** không serialize `salary`, `secret`, private metadata nếu không có quyền; obligations mask phải được thực hiện trước response.
- **Count/search:** đếm, autocomplete, aggregate và phân trang trên tập đã lọc, tránh lộ số lượng hay tên resource trái quyền.
- **Nested resolver:** GraphQL hay object cha được xem không tự trao quyền đọc mọi object con.
- **File download:** trước khi phát signed URL, kiểm tra `attachment.download` trên file thật và quan hệ với resource cha.

Enforcement ở query layer có thể dùng database row-level security (RLS) để tăng bảo vệ, nhưng phải cấu hình user/tenant context bằng dữ liệu tin cậy và hiểu quyền bypass của service account; **RLS không thay thế policy nghiệp vụ tại service**.

## 8. Bulk action, job nền và tác dụng phụ bên ngoài

### Bulk: kiểm tra tập đối tượng thay vì một ID

Với `POST /documents/bulk-update`, PEP không được chỉ kiểm tra ID đầu tiên rồi cập nhật cả danh sách. Hai mô hình xử lý hợp lệ nếu được thiết kế rõ:

| Mô hình | Quy tắc enforcement | Kết quả |
| --- | --- | --- |
| **All-or-nothing** | Toàn bộ tài nguyên cần có Permit và đạt điều kiện ghi | Một phần tử không hợp lệ → không commit cả batch |
| **Partial success** | Đánh giá quyền từng resource, chỉ ghi phần được phép | Trả kết quả có kiểm soát, không lộ chi tiết của resource ngoài quyền |

Ngay cả khi toàn bộ ID đến từ cùng một tenant do client khai, server vẫn phải xác minh tenant thật của từng resource và giới hạn row-level trong transaction/truy vấn.

### Async job và service account

Đối với `report.export`:

1. API xác thực actor, quyết định `report.export` và ràng buộc tập dữ liệu được phép.
2. Job lưu actor/effective subject nếu cần, tenant, action, scope, policy/version và thời hạn phù hợp.
3. Worker chạy bằng service account **không dùng đặc quyền database rộng để tự mở rộng scope** của người yêu cầu.
4. Khi quyền hoặc ownership bị thu hồi, áp quy tắc hiệu lực đã định: tái đánh giá khi chạy, chặn phần dữ liệu không còn thuộc quyền hoặc hủy job theo nghiệp vụ.
5. Tải kết quả là một action riêng `export.download`, phải kiểm tra quyền của người tải và tenant trước khi cấp URL.

Kết quả `202 Accepted` cho biết **job đã được nhận xử lý**, không có nghĩa job hoặc mọi bước bên trong đã hoàn tất hay được phép dùng quyền rộng hơn.

### Side effects và retry

Không gửi email, hoàn tiền, webhook hoặc tạo tệp trước khi có quyết định quyền và điều kiện nghiệp vụ hợp lệ. Với giao dịch dữ liệu và hệ thống ngoài, **transactional outbox** giúp ghi sự kiện cùng transaction rồi phát sau commit. Consumer vẫn phải xử lý bản tin lặp và idempotency.

Khi client retry do timeout, phân biệt **lặp lại yêu cầu đọc kết quả đã hoàn tất** với **thực hiện hành động mới**. Idempotency key phải gắn đúng actor/action/resource/tenant; không dùng key của người khác để lấy dữ liệu hoặc tái sử dụng một Permit đã hết hiệu lực.

## 9. Ma trận response: chặn đúng nhưng không rò thông tin

| Tình huống | HTTP thường dùng | Giải thích |
| --- | --- | --- |
| Thiếu xác thực hợp lệ | `401 Unauthorized` | Không thể xác định actor đáng tin |
| Đã xác thực nhưng không được Permit | `403 Forbidden` | Không có quyền theo policy |
| Không được phép biết resource có tồn tại | `404 Not Found` | Có thể che sự tồn tại của đối tượng |
| PDP/PIP timeout hoặc lỗi response | `503 Service Unavailable` | Không có quyết định đáng tin, không thực thi |
| Permit nhưng status/version thay đổi | `409 Conflict` | Điều kiện thực thi đã đổi |
| Permit và update thành công | `200 OK` hoặc `204 No Content` | Kết quả của action đồng bộ |
| Job được chấp nhận | `202 Accepted` | Cần kiểm tra quyền ở các bước xử lý/tải kết quả sau |

Đây là **gợi ý thiết kế**, không phải ánh xạ bắt buộc duy nhất. Điều quan trọng là không tiết lộ owner, tenant, reason nội bộ hoặc dữ liệu ngoài quyền qua body, header, log công khai hay sự khác biệt metadata không cần thiết.

Khi response là `404` để che resource, audit nội bộ vẫn có thể lưu reason như `CROSS_TENANT` hoặc `NOT_OWNER` nếu đã biết từ dữ liệu đáng tin; API không nên trả những reason này cho người gọi không có quyền biết.

## 10. Audit và monitoring tại điểm enforcement

Để điều tra được quyết định và kết quả thực thi, sự kiện audit nên thể hiện:

~~~json
{
  "event": "authorization.enforcement",
  "requestId": "req-71a",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "decision": "Permit",
  "policyId": "document.update-owned-draft.v3",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID và thời điểm chỉ minh họa. Với impersonation/delegation, lưu riêng actor thực và effective subject; không gán nhầm audit cho người được đại diện.

Các trường hợp cần phân biệt:

- `Deny + NotExecuted`: policy chặn request.
- `Indeterminate/Unavailable + NotExecuted`: không có quyết định đủ tin cậy; ghi nguyên nhân hạ tầng/đánh giá.
- `Permit + Conflict`: được cấp quyền nhưng điều kiện ghi đã thay đổi.
- `Permit + Succeeded`: có bằng chứng thao tác đã hoàn tất.
- `Permit + Failed/Unknown`: có lỗi thực thi; phải đối soát nếu commit hoặc side effect không chắc chắn.

Đừng ghi token, cookie, secret, nguyên văn tài liệu hoặc thông tin nhạy cảm dư thừa. Audit nội bộ phải có kiểm soát quyền xem, thời hạn lưu và khả năng đối chiếu.

Metric quan trọng: số request không có Permit nhưng vẫn tạo thay đổi dữ liệu, URL tải, job hoặc side effect **phải bằng 0**. Theo dõi thêm PDP latency/error, Deny/Indeterminate, policy version, conflict, invalid decision và tỷ lệ bỏ qua obligations.

## 11. Những lỗi phổ biến khi enforce decision

| Lỗi | Hậu quả | Khắc phục |
| --- | --- | --- |
| Chỉ chặn ở UI | API gọi trực tiếp vẫn truy cập được | PEP ở server/service |
| Chỉ kiểm tra authentication | User đăng nhập sửa tài liệu bất kỳ | Enforce đúng action và resource |
| Chỉ kiểm tra RBAC, bỏ owner/tenant | **BOLA/IDOR** và truy cập chéo tenant | Xác minh ownership, membership theo tenant resource |
| Tin role, owner hoặc tenant từ request | Client giả mạo thuộc tính quyền | Lấy từ nguồn server tin cậy |
| Dùng Permit cho resource/action khác | Leo thang quyền vì nhầm scope hoặc cache key | Kiểm tra subject/action/resource/tenant/requestId |
| Cho qua khi PDP/PIP lỗi | Fail-open | Không thực thi nếu không có Permit cuối cùng |
| Bỏ qua obligations | Rò dữ liệu nhạy cảm hoặc thiếu audit bắt buộc | Enforce đủ obligations, chặn nếu không xử lý được |
| PATCH toàn bộ request body | **Mass assignment** đổi owner/status | Allowlist field, action riêng cho share/transfer |
| Chỉ kiểm tra trước khi ghi | TOCTOU khi status/role/owner đổi | Conditional update, version, transaction |
| Cho phép một ID đại diện cả batch | Cập nhật tài nguyên ngoài quyền | Đánh giá theo từng phần tử/tập |
| Worker dùng quyền kỹ thuật thay quyền user | Confused deputy, export quá phạm vi | Truyền và kiểm tra actor/scope/tenant |
| Audit Permit là “đã thành công” | Không phân biệt conflict/failure | Tách decision và executionOutcome |
| Cache Permit quá lâu | Quyền cũ còn hiệu lực sau thu hồi | TTL, policy version, invalidation và kiểm tra độ mới |

## 12. Bài tập thực hành: từ quyết định đến hành động

Chính sách giả định:

1. Thành viên active trong tenant đọc được tài liệu `normal` của tenant đó.
2. Tài liệu `restricted` chỉ owner active trong tenant được đọc.
3. Editor active là owner chỉ được sửa tài liệu ở trạng thái `draft`.
4. Chia sẻ, chuyển owner, xóa hoặc export là action riêng; Permit đọc/sửa không suy ra quyền tương ứng.
5. Thiếu dữ liệu, không có policy hoặc PDP lỗi đều **không mở quyền**.

**Dữ liệu:**

| Resource | Tenant | Owner | Classification | Status |
| --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | normal | draft |
| `D-2` | `T-A` | Lan | restricted | draft |
| `D-3` | `T-A` | Minh | normal | approved |
| `D-4` | `T-B` | Hoa | normal | draft |

Minh là editor active của `T-A`; Lan là viewer active của `T-A`; Hoa là editor active của `T-B`. Không ai có membership ngoài tenant được nêu.

| Request | Quyết định/Enforcement mong đợi | Điều cần quan sát |
| --- | --- | --- |
| Minh đọc `D-1` | Permit | Trả đúng các trường được đọc |
| Lan đọc `D-1` | Permit | Viewer có quyền đọc normal cùng tenant |
| Minh đọc `D-2` | Deny | Không trả nội dung restricted |
| Lan đọc `D-2` | Permit | Lan là owner active cùng tenant |
| Minh sửa `D-1` | Permit rồi conditional update | Chỉ trường hợp lệ đổi; audit đúng |
| Lan sửa `D-2` | Deny | Không có update hoặc event |
| Minh sửa `D-3` | Deny | Trạng thái approved giữ nguyên |
| Hoa sửa `D-1` | Deny | Không truy cập chéo tenant |
| Minh gửi PATCH `ownerId` của `D-1` | Không thay owner | Update field bị allowlist chặn |
| PDP trả Permit của `D-4` khi Minh sửa `D-1` | Không thực thi | Scope mismatch |
| PDP timeout | Không thực thi | 503 hoặc lỗi phù hợp, không side effect |
| PDP Permit nhưng có obligation chưa hỗ trợ | Không thực thi | Không bỏ qua obligation |
| Permit, sau đó resource chuyển sang approved | Conflict, không cập nhật | Conditional update trả 0 hàng |
| Minh gọi `document.transferOwnership` nhưng chưa có rule | Deny | Không có quan hệ owner mới |
| Worker export chạy bằng service account | Chỉ theo scope user được cấp | Không xuất ngoài tenant/quyền |

### Câu hỏi suy luận

1. Tại sao `decision.effect === "Permit"` chưa đủ nếu response PDP dùng sai `resourceId`?
2. Nếu handler kiểm tra quyền rồi gửi toàn bộ bản ghi JSON, điều gì có thể sai dù thao tác đọc được Permit?
3. Một request sửa tài liệu đã Permit, nhưng `UPDATE ... WHERE status = 'draft'` trả 0 hàng. Audit nên ghi gì?
4. Tại sao `document.update` không thể được dùng để đổi `ownerId`?
5. Nếu PEP chỉ nằm trong middleware REST, worker queue và GraphQL mutation cần bảo vệ như thế nào?
6. Nếu PDP không phản hồi, có thể dùng Permit cache từ tuần trước để giữ uptime không?
7. Vì sao một service account có quyền đọc toàn bộ database không được xuất mọi dữ liệu theo yêu cầu của một user?

**Gợi ý đối chiếu:**

1. Kết quả phải gắn đúng subject, action, resource, tenant, thời hạn và nguồn tin cậy; response sai scope không chứng minh quyền cho yêu cầu hiện tại.
2. PEP còn phải enforce phạm vi field và nghĩa vụ mask; Permit trên resource không tự cho phép đọc mọi thuộc tính.
3. `Authorization = Permit`, `Execution = Conflict/NotExecuted`; không ghi “đã cập nhật thành công”.
4. Đổi owner là `document.transferOwnership`, có ảnh hưởng đến quyền, cần policy và handler riêng; PATCH chỉ cho trường nội dung hợp lệ.
5. Đặt enforcement tại command/service chung và ở mọi ranh giới phù hợp, không chỉ middleware REST.
6. Không nếu không có hợp đồng freshness/revocation bảo đảm và phân tích rủi ro; mặc định fail closed.
7. Quyền kỹ thuật của worker không thay thế quyền nghiệp vụ của actor; phải giữ tenant/resource scope, kiểm tra job và download.

## 13. Checklist kiểm thử PEP

- [ ] Actor đến từ authentication đáng tin; action được server ánh xạ đúng route/command.
- [ ] Resource và tenant/owner/status được resolve từ database, không tin body/query parameter.
- [ ] PDP trả quyết định cuối cùng; PEP không dùng Permit trung gian từ một rule riêng.
- [ ] Deny, NotApplicable, Indeterminate, timeout, malformed response và sai scope đều **không thực thi**.
- [ ] Permit còn hiệu lực, đúng subject/action/resource/tenant, đáp ứng policy version/freshness yêu cầu.
- [ ] Tất cả obligation bắt buộc được thực thi; obligation không hỗ trợ gây từ chối, không lộ dữ liệu.
- [ ] API ghi dùng allowlist trường, kiểm tra trạng thái/version/tenant/owner trong thao tác ghi.
- [ ] Test race: status, owner, membership thay đổi giữa quyết định và commit.
- [ ] API đọc/list/search/count/export chỉ trả tập row/field hợp lệ trước phân trang và tổng hợp.
- [ ] Attachment/signed URL và GraphQL resolver không đi vòng qua enforcement.
- [ ] Bulk action xét từng resource hoặc cả tập đúng theo chiến lược đã khai báo.
- [ ] Job nền, service account, retry, outbox và download kết quả giữ đúng actor, tenant và scope.
- [ ] Audit phân biệt decision, reason và execution outcome; không lộ thông tin nhạy cảm.
- [ ] Test không chỉ so status code mà còn đo database, queue, object storage và tác dụng phụ thực.

## 14. Ghi nhớ

**Enforce decision** là trách nhiệm giữ cho **hành vi thực tế của hệ thống không vượt quá quyết định phân quyền**. PEP phải nhận **Permit cuối cùng đáng tin**, gắn đúng **subject – action – resource – context**, kiểm tra nghĩa vụ và chỉ cho phép hành động trong đúng phạm vi trường, hàng dữ liệu, tenant, thời gian và trạng thái. Khi không có Permit hợp lệ, phải **deny by default / fail closed**; khi trạng thái thay đổi, cần transaction và kiểm tra tại điểm ghi để chống TOCTOU. Enforcement phải áp dụng ở mọi điểm vào, từ API, list/search tới worker/export, và được kiểm chứng bằng audit cùng các test chứng minh **không có dữ liệu hoặc tác dụng phụ trái quyền**.
