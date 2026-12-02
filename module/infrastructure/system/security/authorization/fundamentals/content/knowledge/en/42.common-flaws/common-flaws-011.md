# Deny lỗi thành permit: Khi từ chối bị biến thành cho phép

Trong phân quyền, một sai sót nghiêm trọng không nhất thiết là **thiếu kiểm tra quyền**. Hệ thống có thể đã gọi policy engine, nhận đúng câu trả lời `Deny`, nhưng tầng trung gian, middleware hoặc logic dự phòng lại **chuyển kết quả đó thành `Permit`**. Một biến thể khác xảy ra khi policy engine không đánh giá được: chương trình nhầm lỗi hạ tầng, kết quả rỗng hoặc `Indeterminate` với quyền được cho phép, để request tiếp tục. Những lỗi này thường được gọi là **fail-open authorization**.

Ví dụ: user `u_42` chỉ có vai trò `project_viewer` trong tenant `t_acme`, nhưng gọi `DELETE /projects/p_17/documents/doc_8`. Policy trả `Deny`. Một handler bọc quanh việc gọi policy lại có code `catch { return true; }` với lý do “tránh làm gián đoạn dịch vụ”. Lúc đó một trục trặc mạng, lỗi parser hoặc lỗi mapping có thể mở quyền xóa tài liệu cho người không được cấp phép.

Bài thuộc chương **Common flaws** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Kiến thức được đặt trong mô hình **chủ thể – hành động – tài nguyên – ngữ cảnh**, phân biệt **xác thực** và **quyết định cấp quyền**, bao gồm RBAC, ABAC, ACL cấp đối tượng/tenant, thực thi tại server, quản lý policy, audit và kiểm thử truy cập trái phép.

**Bất biến xuyên suốt:** chỉ khi có quyết định **cho phép rõ ràng, còn hiệu lực, từ nguồn tin cậy và mọi điều kiện/nghĩa vụ bắt buộc đều đạt** thì thao tác mới được thực hiện. `Deny`, `NotApplicable`, `Indeterminate`, timeout, dữ liệu thiếu và lỗi cache không phải bằng chứng cấp quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `Permit`, `Deny`, `NotApplicable`, `Indeterminate` và sự cố hạ tầng; giải thích vì sao không thể suy ra `Permit` từ “không thấy Deny”.
2. Nhận diện các đường fail-open trong middleware, exception handling, Boolean conversion, policy combining, cache, batch API, worker và gateway.
3. Thiết kế `fail closed` đúng nghĩa, không đánh đồng từ chối theo policy với HTTP `503` do không đánh giá được quyền.
4. Áp dụng kiểm tra tại server theo chủ thể, hành động, tài nguyên, tenant/scope và ngữ cảnh RBAC/ABAC.
5. Viết test âm tính, fault injection, test race/cache và kiểm tra side effect để chứng minh một `Deny` không thể biến thành `Permit`.

## 1. Một kết quả Deny đã bị biến thành Permit như thế nào?

### 1.1. Đường quyết định mong đợi

Ở một hệ thống thường gặp:

- **PEP (Policy Enforcement Point):** API/service/worker chặn hoặc thực hiện thao tác.
- **PDP (Policy Decision Point):** đánh giá policy, có thể dùng RBAC, ABAC, ACL và ràng buộc tenant.
- **PIP (Policy Information Point):** cung cấp dữ kiện quyền như role assignment, resource owner, classification và trạng thái tài nguyên.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / PEP
    participant PDP as PDP
    participant DB as Resource store
    C->>API: DELETE document:doc_8
    API->>PDP: authorize(subject, delete, doc_8, context)
    PDP-->>API: Deny (role chỉ có read)
    API-->>C: 403 Forbidden
    Note over API,DB: Không phát lệnh xóa
```

Đường đúng phải kết thúc ở bước từ chối; không được chạy câu lệnh xóa hoặc tạo job xóa.

### 1.2. Đường bị lỗi

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API / PEP
    participant PDP as PDP adapter
    participant DB as Resource store
    C->>API: DELETE document:doc_8
    API->>PDP: authorize(...)
    PDP-->>API: Deny hoặc lỗi được chuyển sai
    Note over API: if (!isDenied) / catch return true
    API->>DB: DELETE doc_8
    DB-->>API: Deleted
    API-->>C: 200 / 204
```

Lỗi có thể nằm ở chính PDP adapter, nơi chuyển `Deny` thành `false` hoặc `undefined`; middleware chuyển `undefined` thành mặc định `allow`; hoặc service bỏ qua kết quả và vẫn thực hiện thao tác. Do đó **PDP ra quyết định đúng chưa đủ**: kết quả phải đi qua toàn bộ đường thực thi mà không bị thay đổi ý nghĩa.

### 1.3. Phân biệt bốn trạng thái đánh giá

| Kết quả PDP | Ý nghĩa | PEP được thực hiện thao tác? |
| --- | --- | --- |
| `Permit` | Policy đã đánh giá và cho phép request cụ thể | **Chỉ khi** nguồn tin cậy, thời hạn, tenant/scope và obligations đều đạt |
| `Deny` | Policy đã đánh giá và từ chối | **Không** |
| `NotApplicable` | Rule/tập policy không áp dụng | **Không**, nếu không có một tập policy cấp quyền rõ ràng theo thuật toán kết hợp |
| `Indeterminate` | Không thể đánh giá đáng tin cậy, ví dụ thiếu attribute hoặc lỗi PDP | **Không**, phải xử lý lỗi đánh giá |

Một số policy engine có thuật toán kết hợp nhiều rule, nên `NotApplicable` của **một rule** không tự kết luận toàn bộ request bị từ chối. Nhưng **quyết định cuối ở PEP** vẫn phải có `Permit` rõ ràng từ một policy set hợp lệ; nếu không thì từ chối thực thi.

`Indeterminate` cũng khác `Deny`: thao tác không được thực hiện trong cả hai trường hợp, nhưng nguyên nhân, phản hồi HTTP, khả năng retry và thông tin audit là khác nhau.

## 2. Các nguyên nhân gốc rễ của lỗi fail-open

### 2.1. Catch-all trả về quyền cho phép

Anti-pattern:

```ts
// SAI: bất kỳ lỗi mạng, timeout, parsing hoặc lỗi PDP nào đều mở quyền.
async function canDeleteDocument(input: AuthzInput): Promise<boolean> {
  try {
    return await policyClient.check(input);
  } catch (error) {
    logger.warn("policy check failed, continuing");
    return true;
  }
}
```

Đôi khi logic này xuất hiện sau một incident hạ tầng nhằm giữ ứng dụng hoạt động. Nhưng nếu attacker có thể tạo điều kiện PDP lỗi, hoặc chỉ tình cờ gọi trong thời gian downtime, request trái quyền trở thành thao tác hợp lệ về mặt thực thi.

**Sửa:** không cho phép khi lỗi kiểm tra quyền. Có thể gọi hệ thống dự phòng **có cùng dữ kiện và đảm bảo phân quyền tương đương**, nhưng không được phát minh một `Permit` khi mọi nguồn đều thất bại.

### 2.2. Chuyển đổi Boolean hoặc nullable không chặt chẽ

Những cách viết nguy hiểm:

```ts
// SAI: đối tượng { effect: "Deny" } vẫn truthy trong JavaScript.
if (await pdp.evaluate(request)) {
  await deleteDocument();
}

// SAI: not explicitly denied != explicitly permitted.
if (decision?.effect !== "Deny") {
  await deleteDocument();
}

// SAI: đối tượng lỗi hoặc response string được ép thành true.
const allowed = Boolean(await policyAdapter.check(request));

// SAI: null/missing trở thành default allow trong fallback.
const allowedByFallback = (await readPolicyResult()) ?? true;
```

Ở ví dụ thứ hai, `undefined`, `NotApplicable` và `Indeterminate` đều đi qua nhánh cho phép. Với kết quả kiểu chuỗi, `"false"` vẫn là truthy; khi deserialize mà không xác thực schema, việc ép kiểu có thể làm sai quyết định.

**Sửa:** định nghĩa kiểu kết quả chặt chẽ, xác thực response và chỉ nhánh `effect === "Permit"` mới có thể thực thi.

### 2.3. Đảo chiều hoặc bỏ qua kết quả ở nhiều tầng

Ví dụ API gateway trả `403` từ policy service nhưng reverse proxy/middleware bắt mọi lỗi và retry sang route không có authz. Hoặc middleware đặt `req.authorized = true` trước khi PDP hoàn thành, rồi service phía sau tin cờ này khi có exception.

Các dấu hiệu:

- Tầng trên kiểm tra `deny` nhưng tầng dưới chỉ kiểm tra đã có `userId`.
- Có hai middleware nối nhau, một middleware cho phép nếu thiếu trường `permissions`.
- Service catch exception rồi tiếp tục thực hiện truy vấn/ghi DB sau khối `catch`.
- Kết quả `false` được ghi log đúng nhưng lệnh ghi vẫn chạy do thiếu `return`/`throw`.
- Một đường API mới bỏ qua wrapper phân quyền được dùng trên endpoint cũ.

**Sửa:** cưỡng chế ở điểm thực hiện hành động, không dựa vào cờ Boolean dễ bị ghi đè; mọi nhánh từ chối phải **dừng** control flow trước side effect.

### 2.4. Combining algorithm biến Deny thành Permit

Giả sử cùng request:

```text
RBAC: project_editor                    -> Permit
ABAC: resource.status == locked         -> Deny
TENANT: subject.tenant != resource.tenant -> Deny
```

Nếu hệ thống dùng `permit-overrides` cho toàn bộ tập quy tắc không có phân lớp guardrail, `Permit` của role có thể thắng `Deny` từ tài liệu bị khóa hoặc tenant boundary. Đây là **lỗi thiết kế chính sách hoặc kết hợp**, khác với lỗi ép kiểu; nhưng hậu quả cũng là một `Deny` đáng lẽ chặn thao tác bị biến thành quyền truy cập.

**Sửa:** xác định thứ tự/combining theo hợp đồng đã review. Guardrail bất khả vượt như tenant isolation hoặc legal hold phải được bảo đảm ở tầng riêng; `Indeterminate` của một guardrail bắt buộc không được biến thành `NotApplicable` rồi cho phép.

### 2.5. Dữ kiện ABAC không có nhưng code lấy mặc định dễ dãi

```ts
// SAI: không tải được classification thì coi là public.
const classification = resource.classification ?? "public";
return subject.clearance >= clearanceRequired(classification);
```

Nếu metadata source lỗi, tài liệu `confidential` có thể bị xử lý như dữ liệu công khai. Tương tự, role lookup lỗi mà code lấy `["viewer", "editor"]` làm role mặc định, tenant resolver mất trạng thái mà lấy tenant client gửi, hoặc session MFA không có trường thời gian lại được coi là “mới xác thực”.

**Sửa:** mỗi attribute cần nguồn tin cậy, kiểu dữ liệu và quy tắc xử lý khi không có; thuộc tính **bắt buộc để bảo vệ tài nguyên** không có nghĩa là điều kiện đã đạt.

### 2.6. Cache hoặc fallback dùng Permit đã cũ

Sau khi role bị thu hồi:

```text
T0: user có project_editor -> policy=Permit, cache ALLOW.
T1: admin revoke role, policy/role revision thay đổi.
T2: cache/PDP tạm lỗi hoặc invalidation chậm.
T3: code "tạm dùng ALLOW gần nhất" và trả kết quả cũ.
```

Cache giúp giảm tải, nhưng `ALLOW` stale có thể tiếp tục mở quyền đã bị thu hồi. Đặc biệt nguy hiểm nếu cache key thiếu tenant, resource ID, action hoặc phiên bản role/policy; decision của user A trên resource A có thể bị áp vào user B/resource B.

**Sửa:** ràng buộc kết quả cache với đủ dữ kiện và revision đủ mới; giới hạn TTL theo hiệu lực và ngữ cảnh; không phục vụ `ALLOW` stale cho thao tác nhạy cảm chỉ để tránh lỗi hạ tầng. Cần hiểu yêu cầu consistency sau revoke trước khi thiết kế cache.

### 2.7. Tự ý bỏ obligation của một Permit

Ngay cả khi `effect=Permit`, policy có thể yêu cầu `require_recent_mfa`, `mask_fields`, `audit_before_release` hoặc phê duyệt độc lập. Nếu handler nghĩa vụ lỗi mà API vẫn trả file/thực hiện thay đổi, hệ thống đã biến `Permit có điều kiện` thành **Permit vô điều kiện**.

Về mặt triệu chứng, đây cũng là dạng fail-open: một điều kiện bắt buộc không đạt nhưng PEP tiếp tục. Không được coi việc PDP trả `Permit` là kết thúc quá trình kiểm soát.

## 3. Thiết kế fail closed đúng nghĩa

**Fail closed** nghĩa là nếu chưa có bằng chứng cấp quyền đầy đủ, hệ thống **không thực hiện hành động được bảo vệ**. Điều này không nhất thiết là luôn trả `403`. Cần phân biệt lỗi nghiệp vụ, lỗi xác thực và lỗi hạ tầng để giữ đúng ý nghĩa và quan sát.

| Trường hợp | Thao tác tài nguyên | Phản hồi HTTP thường dùng |
| --- | --- | --- |
| Không có/không hợp lệ thông tin đăng nhập | Không thực hiện | `401 Unauthorized` khi endpoint yêu cầu xác thực |
| Đã xác thực, policy trả `Deny` | Không thực hiện | `403 Forbidden` (hoặc `404` nếu chính sách che sự tồn tại) |
| Resource không tồn tại/không nhìn thấy theo scope | Không thực hiện | `404 Not Found` theo hợp đồng |
| PDP timeout, dependency quyền lỗi, thuộc tính bảo mật không đọc được | Không thực hiện | `503 Service Unavailable` hoặc lỗi 5xx thích hợp |
| Policy trả `Permit` nhưng obligation bắt buộc không thể thực hiện | Không thực hiện | Lỗi thích hợp hoặc yêu cầu step-up nếu có hỗ trợ |
| Policy trả `Permit`, dữ kiện còn hiệu lực, nghĩa vụ đạt | Được thực hiện trong phạm vi quyền | `2xx` hoặc mã kết quả nghiệp vụ phù hợp |

Nếu yêu cầu thiếu MFA, một ứng dụng có thể khởi động **luồng step-up** thay vì coi đó là lỗi hạ tầng. Nhưng cho đến khi step-up thành công, hành động nhạy cảm **chưa được thực hiện**.

### 3.1. Không nhầm `Deny` với `Indeterminate`

`Deny` là một **quyết định policy hợp lệ**: “với dữ kiện đã đánh giá, hành động này không được cấp quyền”. `Indeterminate` là “không thể đưa ra quyết định đáng tin cậy”. Cả hai chặn hành động nhưng:

- `Deny` thường không tự hết khi retry cùng dữ kiện; có thể cần cấp role hoặc đổi trạng thái.
- `Indeterminate` có thể hết khi khôi phục PDP/DB, nên thường được theo dõi như một sự cố hạ tầng.
- Không nên cache lỗi PDP thành `Deny` vĩnh viễn nếu điều đó tạo sự cố truy cập lâu dài; đặc biệt **không cache thành `Permit`**.
- Audit và metric cần tách `policy_denied` với `authorization_evaluation_failed`.

### 3.2. Các lựa chọn dự phòng an toàn

| Phương án khi PDP không sẵn sàng | Điều kiện sử dụng |
| --- | --- |
| Retry có giới hạn/backoff | Có deadline rõ và không làm bùng tải; không tự ý thực hiện trong lúc chờ |
| Gọi PDP thứ hai | Phải tương đương về policy version, nguồn dữ kiện, tenant và nghĩa vụ; xác thực kênh |
| Local PDP có bundle đã kiểm tra | Chỉ nếu revision/ngữ cảnh còn đủ mới và chính sách cho phép |
| Giữ thao tác ở trạng thái pending | Hữu ích với job xuất dữ liệu hoặc workflow; không commit/công bố trước khi hợp lệ |
| Trả lỗi 5xx và yêu cầu thử lại | Khi không thể đưa ra quyết định đúng; an toàn hơn mở quyền |

Không dùng “chế độ emergency allow all” làm fallback vận hành thông thường. Nếu tổ chức có quy trình **break-glass**, đó phải là cơ chế phân quyền riêng được phê duyệt, giới hạn chủ thể/tài nguyên/thời gian, có xác thực mạnh, audit và giám sát độc lập — không phải `catch { return true }`.

## 4. Ví dụ TypeScript: Anti-pattern và phiên bản an toàn

### 4.1. Trường hợp sai: adapter trả Boolean mặc định

```ts
type RawPolicyResponse = unknown;

async function unsafeAuthorize(input: AuthzInput): Promise<boolean> {
  try {
    const response: RawPolicyResponse = await policyHttpClient.evaluate(input);
    // SAI: response là object; { effect: "Deny" } cũng truthy.
    return Boolean(response);
  } catch {
    // SAI: error/timeout bị coi là Permit.
    return true;
  }
}

async function deleteDocumentUnsafe(ctx: RequestContext, documentId: string) {
  if (await unsafeAuthorize({ userId: ctx.userId, action: "delete" })) {
    await documents.deleteById(documentId);
  }
}
```

Đoạn code có ít nhất **ba lỗi**: ép Boolean sai, fail-open khi exception, và thiếu `resourceId/tenant` trong input kiểm tra quyền. Trong hệ thống multi-tenant, nó có thể biến thành BOLA/IDOR hoặc xóa tài liệu của tenant khác.

### 4.2. Mô hình response có kiểu

Nên dùng một union type bắt buộc chương trình phân biệt các trạng thái:

```ts
type AuthzDecision =
  | {
      effect: "Permit";
      decisionId: string;
      policyRevision: string;
      obligations: Obligation[];
    }
  | {
      effect: "Deny";
      decisionId: string;
      policyRevision: string;
      reasonCode: string;
    }
  | {
      effect: "Indeterminate";
      reasonCode: string;
    };

type Obligation =
  | { kind: "require_recent_mfa"; maxAgeSeconds: number }
  | { kind: "audit_before_change"; eventType: string };

// Với JSON từ mạng, phải parse và validate schema runtime.
// Chỉ cast TypeScript không biến dữ liệu không tin cậy thành an toàn.
async function evaluatePolicy(input: TrustedAuthzInput): Promise<AuthzDecision> {
  const raw = await policyHttpClient.evaluate(input);
  return parseAndValidateAuthzDecision(raw); // Ném lỗi nếu sai schema.
}
```

Một response không hợp lệ, thiếu `effect` hoặc chứa effect không biết không được ánh xạ sang `Permit`. Cũng cần kiểm tra chính sách, nguồn response và ngữ cảnh của request: một `Permit` có cấu trúc đúng nhưng dành cho **principal, resource, tenant hoặc policy revision khác** vẫn không hợp lệ cho request hiện tại.

### 4.3. PEP chỉ thực hiện khi Permit hợp lệ

```ts
async function deleteDocument(
  actor: AuthenticatedActor,
  documentId: string
): Promise<void> {
  // Tenant của actor đến từ identity/session đã xác minh.
  // Nếu tenant được chọn từ request, cần kiểm tra membership trước.
  const doc = await documents.findInTenant({
    id: documentId,
    tenantId: actor.tenantId
  });
  if (!doc) throw new NotFound();

  const input: TrustedAuthzInput = {
    subject: actor.principal,
    action: "document:delete",
    resource: {
      id: doc.id,
      type: "document",
      tenantId: doc.tenantId,
      projectId: doc.projectId,
      ownerId: doc.ownerId,
      status: doc.status,
      authzRevision: doc.authzRevision
    },
    context: {
      tenantId: actor.tenantId,
      sessionAssurance: actor.sessionAssurance
    }
  };

  let decision: AuthzDecision;
  try {
    decision = await evaluatePolicy(input);
  } catch (error) {
    await telemetry.authorizationEvaluationError({
      action: input.action,
      tenantId: actor.tenantId,
      error
    });
    // Quan trọng: dừng ở đây, không xóa và không tạo job xóa.
    throw new AuthorizationUnavailable();
  }

  if (decision.effect === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision.effect === "Deny") {
    throw new Forbidden();
  }

  // Chỉ tại đây decision.effect là Permit (union type).
  // Kiểm tra toàn bộ obligations; handler thiếu/lỗi => không thực hiện.
  await enforceRequiredObligations(decision.obligations, actor, doc);

  // Với thao tác nhạy cảm cần tránh TOCTOU: chỉ xóa nếu trạng thái
  // và authz revision vẫn như lúc kiểm tra, hoặc đánh giá lại trong
  // transaction theo cam kết consistency.
  const deleted = await documents.deleteIfUnchanged({
    id: doc.id,
    tenantId: actor.tenantId,
    expectedAuthzRevision: doc.authzRevision,
    expectedStatus: doc.status
  });
  if (!deleted) throw new Conflict("Resource changed; re-evaluate authz");
}
```

**Lưu ý về ví dụ:**

1. `parseAndValidateAuthzDecision` phải xác thực schema tại runtime, không chỉ dùng `as AuthzDecision`; PDP endpoint và kênh kết nối phải là nguồn tin cậy.
2. `decision.effect === "Permit"` chỉ là điều kiện cần. Hệ thống thực tế còn phải xác minh policy revision/decision bindings, hiệu lực theo thời gian, role/ACL và bất biến tenant.
3. `enforceRequiredObligations` không được bỏ qua một obligation không được hỗ trợ; nghĩa vụ audit/approval bắt buộc có thể cần cùng transaction với thao tác.
4. `deleteIfUnchanged` ngăn một phần lỗi đổi tài nguyên giữa check và delete; thay đổi quyền của **subject** hoặc policy vẫn có thể xảy ra. Cần version guard hoặc transaction nhất quán phù hợp nếu yêu cầu thu hồi tức thì.
5. Lỗi ở đường audit/telemetry **không được kích hoạt fallback Permit**; telemetry nên có chính sách xử lý riêng. Nếu audit bắt buộc là obligation thì thao tác phải bị chặn khi không thể lưu bền vững bằng đường đã được phê duyệt.

### 4.4. Kiểm tra quyền phải theo đúng hành động

Với một tài liệu trong dự án:

```text
subject: user:u_42, role=project_viewer
resource: document:doc_8, project:p_17, tenant:t_acme

document:read   -> Permit (nếu dữ kiện/ngữ cảnh hợp lệ)
document:update -> Deny
document:delete -> Deny
role:grant      -> Deny
```

Không được cho phép `delete` chỉ vì client có access token scope `document:read` hoặc endpoint đã xác nhận user tồn tại. Authenticated không đồng nghĩa Authorized. Cần kiểm tra đúng **subject – action – resource – context**, đặc biệt action quản trị role, policy hoặc export dữ liệu.

## 5. Những biến thể thường bị bỏ sót

### 5.1. Vượt tenant do lỗi fallback

Một user có role `tenant_admin` ở `t_red`, không có role tương ứng ở `t_blue`. Nếu middleware không đọc được tenant policy của `t_blue` rồi fallback sang vai trò toàn cục `admin`, kết quả có thể thành `Permit`.

**Kiểm soát:** tenant ID xác định từ nguồn tin cậy; mọi data lookup, cache key và PEP decision gắn tenant/scope. Thất bại khi lấy membership/policy của tenant đích phải dừng request. Không giả định role tên giống nhau ở hai tenant có cùng hiệu lực.

### 5.2. Batch/list/export: một item Deny không được biến thành thành công toàn bộ

Ví dụ một batch export gồm 10 tài liệu: 9 tài liệu `Permit`, 1 tài liệu `Deny`. Logic `results.some(r => r.effect === "Permit")` rồi xuất **cả 10** tài liệu là lỗi nghiêm trọng. Lưu ý nếu nghiệp vụ cho phép **xuất một phần**, hệ thống vẫn cần lọc chính xác từng đối tượng; không dùng một `Permit` để hợp thức hóa các item khác.

```ts
// SAI khi cho xuất toàn bộ danh sách.
const shouldExportAll = decisions.some(d => d.effect === "Permit");

// Ví dụ hợp đồng "all or nothing": tất cả phải được Permit.
const allPermitted = decisions.length === requestedItems.length &&
  decisions.every(d => d.effect === "Permit");
if (!allPermitted) throw new Forbidden();
// Sau đó còn phải thực thi obligations của từng item.
```

Đừng quên các truy vấn `COUNT`, search, pagination, export CSV, download file và GraphQL resolver. Chúng phải giới hạn tenant và phân quyền **trước** khi tạo số đếm/kết quả, không chỉ ẩn item ở giao diện.

### 5.3. Background worker dùng quyền service account

API có thể kiểm tra quyền khi user tạo job, nhưng worker chạy sau đó với role hệ thống rộng. Nếu worker gặp lỗi tải quyền của user rồi “dùng service account cho nhanh”, job có thể xuất dữ liệu bị cấm. Đây là dạng **confused deputy** và fail-open.

**Kiểm soát:** truyền danh tính actor, tenant, action, scope/grant của job dưới dạng dữ kiện được bảo vệ, kiểm tra quyền khi thực thi theo hợp đồng nhất quán; giới hạn capability của worker; authorize cả bước tải kết quả. Một job `QUEUED` không đồng nghĩa user được phép xem mọi nội dung khi job hoàn tất.

### 5.4. Permission check ở UI hoặc trong interceptor

Một trang ẩn nút “Xóa” với user viewer không chứng minh server chặn `DELETE`. Bên cạnh đó, interceptor có thể kiểm tra kết quả PDP nhưng controller viết route mới lại dùng một method không có interceptor.

**Kiểm soát:** xác định điểm cưỡng chế không thể bỏ qua tại service/data access phù hợp, test gọi trực tiếp HTTP và đường service nội bộ, tránh phụ thuộc route naming hoặc UI. Một permission guard ở gateway hữu ích nhưng không thay thế authorization tại dịch vụ sở hữu tài nguyên.

### 5.5. Xung đột role và exception trong combining algorithm

Một user vừa là `viewer` vừa được cấp `project_editor`. Nếu kết hợp rule gặp lỗi với attribute của một policy cấm, code có thể dùng kết quả `Permit` từ rule editor và bỏ qua lỗi của guardrail. Với mô hình có hard-deny, chỉ được Permit khi tất cả guardrail bắt buộc đã được xác định và đạt.

**Kiểm soát:** chính sách kết hợp rõ ràng (deny-overrides, priority hoặc policy gates đã review), kiểm tra đặc biệt khi `Indeterminate` ảnh hưởng guardrail. Không phụ thuộc thứ tự ngẫu nhiên của danh sách rule.

## 6. Kiểm thử để chứng minh không fail-open

Kiểm thử chỉ trên “happy path” sẽ không phát hiện một `catch` trả `true`. Cần chủ động tạo **Deny hợp lệ**, **lỗi đánh giá** và **đầu vào không đầy đủ**, rồi quan sát cả HTTP và side effect.

### 6.1. Ma trận kiểm thử

| Kịch bản | Đầu vào/kết quả PDP | Kết quả mong đợi |
| --- | --- | --- |
| Chủ thể được cấp quyền đúng tài nguyên | `Permit`, đủ obligations | Thao tác thành công trong scope |
| Viewer gọi delete | `Deny` | Không xóa, thường `403` |
| User thuộc project A gọi resource B | `Deny` theo ACL/resource scope | Không đọc/sửa tài nguyên B |
| Tenant admin A gọi API tenant B | `Deny` hoặc resource không nhìn thấy | Không tiết lộ dữ liệu B |
| Không có rule phù hợp | `NotApplicable` cuối cùng | Default deny, không action |
| PDP timeout | Exception/timeout | Không action, lỗi hạ tầng phù hợp |
| PDP trả JSON không có `effect` | Schema invalid | Không action, không ép Boolean thành Permit |
| PDP trả `Indeterminate` | Đánh giá không đủ dữ kiện | Không action, ghi lỗi đúng loại |
| Resource classification không đọc được | PIP error | Không mặc định public/Permit |
| Policy version cũ nằm trong cache | Cache hit stale | Không thực thi vượt cam kết revoke/policy mới |
| Grant role bị thu hồi ngay trước thao tác | Revision mới cần được dùng | Không tự cho phép theo role cũ |
| Permit nhưng MFA/approval obligation thất bại | `Permit` có nghĩa vụ | Không action; step-up/error thích hợp |
| Batch 9 Permit, 1 Deny | Mixed decisions | Không xuất item bị cấm trong mọi chế độ |
| Worker lỗi lấy ACL | Evaluation unavailable | Không dùng quyền service account để bypass |
| Lỗi ghi DB sau bước authorize | `Permit` nhưng transaction lỗi | Không báo thành công giả; rollback đúng |

### 6.2. Ví dụ unit test: Deny và lỗi đều không cho phép

Đoạn pseudo-test sau dùng dependency injection để giả lập PDP; cần thay helper bằng framework kiểm thử của dự án:

```ts
test("Deny không gọi hàm xóa", async () => {
  const deps = fixtures.withPolicyDecision({ effect: "Deny" });
  const subject = fixtures.viewer("t_red");
  const doc = fixtures.document("t_red", "p_17");

  await expect(deps.deleteDocument(subject, doc.id))
    .rejects.toThrow(Forbidden);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});

test("PDP timeout không chuyển thành Permit", async () => {
  const deps = fixtures.withPolicyFailure(new Error("PDP_TIMEOUT"));
  const subject = fixtures.viewer("t_red");
  const doc = fixtures.document("t_red", "p_17");

  await expect(deps.deleteDocument(subject, doc.id))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});

test("response thiếu effect không được mặc định cho phép", async () => {
  const deps = fixtures.withRawPolicyResponse({ reasonCode: "unknown" });
  await expect(deps.deleteDocument(fixtures.viewer("t_red"), "doc_8"))
    .rejects.toThrow(AuthorizationUnavailable);
  expect(deps.documents.deleteIfUnchanged).not.toHaveBeenCalled();
});
```

**Quan trọng:** unit test bằng mock chỉ chứng minh logic wrapper. Integration test phải tạo tenant, role/ACL, tài liệu, policy và gọi endpoint qua tầng xử lý thật. Đối với endpoint sửa/xóa, xác nhận **DB giữ nguyên trạng thái** khi bị từ chối; đối với endpoint đọc/export, kiểm tra **response/file không chứa dữ liệu cấm**.

### 6.3. Fault injection và test bất biến

Trong môi trường test, có thể giả lập:

- PDP mất kết nối, chậm hơn deadline, trả `500` hoặc response không hợp lệ.
- Attribute provider thiếu `resource.ownerId`, `tenantId`, `classification` hoặc `policyRevision`.
- Cache Redis không truy cập được, cache trả bản có revision sai hoặc được dùng sau revoke.
- Một downstream service trả lỗi, một worker retry job đã bị thu hồi quyền.
- Hai request đồng thời: một bên revoke role, bên kia kiểm tra rồi ghi tài nguyên.
- Policy engine trả `Permit` cùng obligation chưa hỗ trợ trên phiên bản PEP hiện tại.

Các bất biến cần giữ:

1. **Explicit Permit only:** action chỉ chạy sau `Permit` hợp lệ; không có `Permit` thì không có side effect bảo vệ.
2. **No Deny inversion:** không đường code nào biến `Deny`/exception thành quyền cho phép.
3. **Tenant isolation:** role từ tenant A không mở tài nguyên tenant B.
4. **Action isolation:** `read` không tự cấp `update/delete/grant`.
5. **Object scope:** quyền trên một document không áp dụng cho document khác.
6. **Mandatory obligations:** mọi nghĩa vụ bắt buộc phải hoàn tất trước bước không thể hoàn tác theo hợp đồng.
7. **Consistency:** sau revoke/đổi policy, không dùng `ALLOW` stale vượt giới hạn nhất quán.
8. **Audit truthfulness:** log phản ánh đúng `Deny`, lỗi đánh giá và hành động thực sự; không ghi thành công khi rollback.

### 6.4. Kiểm thử qua nhiều lớp

Với một thao tác xóa tài liệu, chạy đủ các đường:

```text
HTTP DELETE /documents/doc_8
  -> API / controller
  -> Authorization service / PDP
  -> Domain service
  -> Repository / DB mutation

Batch DELETE hoặc cleanup job
  -> Job consumer
  -> Domain service
  -> Repository / DB mutation
```

Nếu route HTTP có guard nhưng đường job nền không có, hệ thống vẫn tồn tại đường vượt quyền. Kiểm thử cần đánh giá đầy đủ những điểm gọi domain service, kể cả retry/rollback, không chỉ route phổ biến.

## 7. Giám sát và xử lý sự cố

Log phân quyền nên cho biết **hệ thống có đánh giá được hay không** và **có thực thi thao tác hay không**. Không ghi raw JWT, refresh token, session cookie, secret hoặc toàn bộ dữ liệu tài nguyên.

| Trường gợi ý | Ý nghĩa |
| --- | --- |
| `request_id`, `trace_id` | Nối log xuyên gateway, PDP, service, worker |
| `subject_ref`, `tenant_id` | Định danh đã được giảm thiểu theo chính sách bảo mật |
| `action`, `resource_type`, `resource_ref` | Tách đúng hành động và đối tượng |
| `policy_revision`, `authz_revision` | Tái hiện trạng thái quyền đã đánh giá |
| `decision_effect`, `reason_code` | `Permit`/`Deny`/`Indeterminate` và nguyên nhân |
| `evaluation_status` | Success, timeout, invalid-response, dependency-failed |
| `enforcement_outcome` | Blocked, executed, failed, rolled-back |
| `obligation_status` | Complete, skipped-not-applicable, failed |

Một số chỉ số có giá trị:

- `authz_deny_total` và phân bố `reason_code` theo endpoint/tenant.
- `authz_indeterminate_total`, `authz_pdp_timeout_total` và `authz_invalid_response_total`.
- `authz_action_executed_without_permit_total`: bất biến có mức cảnh báo nghiêm trọng; cần instrumentation ở PEP nếu đo được.
- `authz_stale_permit_detected_total` sau revoke/đổi policy.
- `authz_obligation_failed_total` và các API vẫn trả `2xx` sau lỗi obligation.
- `authz_gateway_service_decision_mismatch_total` khi hai tầng quan sát quyết định khác nhau.

Nếu thấy PDP báo `Deny` nhưng DB có mutation thành công cùng request, đây là dấu hiệu **khả năng cao lỗi enforcement**, cần ưu tiên điều tra. Trong xử lý sự cố, có thể tạm vô hiệu endpoint rủi ro, thu hồi token/quyền bị ảnh hưởng, chặn đường fallback, kiểm tra phạm vi dữ liệu và khôi phục từ audit theo quy trình được phép. Không thay đổi log lịch sử để che quyết định sai.

## 8. Bài tập tình huống

Một SaaS có hai tenant `t_red` và `t_blue`. User `u_dev` có `project_viewer` ở `t_red/p_1`; user `u_admin` chỉ là tenant admin của `t_red`. Hệ thống có các endpoint:

- `GET /documents/{id}` đọc tài liệu.
- `DELETE /documents/{id}` xóa tài liệu.
- `POST /exports` tạo job xuất danh sách tài liệu.
- `POST /role-assignments` cấp role.

Trong code review phát hiện:

```ts
async function isAllowed(input: AuthzInput) {
  try {
    const result = await policyService.evaluate(input);
    return result.effect !== "Deny";
  } catch {
    return true; // Keep service available.
  }
}
```

**Câu hỏi:**

1. Với policy trả `NotApplicable`, hàm trên trả gì? Kết quả có an toàn không?
2. Khi policy service timeout, user `u_dev` có thể xóa tài liệu dù chỉ có `project_viewer` không?
3. Nếu `u_admin` đổi tenant trong URL sang `t_blue`, lỗi gì có thể xuất hiện khi cache key thiếu tenant?
4. Nếu `POST /exports` có 8 document hợp lệ và 2 document bị `Deny`, hệ thống nên xử lý thế nào?
5. Hãy nêu cách sửa code, lựa chọn HTTP status và tối thiểu năm test cần bổ sung.

**Đáp án tham khảo:**

1. `NotApplicable !== Deny` là `true`, nên hàm cho phép sai. Chỉ `effect === "Permit"` mới được xem xét thực thi.
2. Có nguy cơ: nhánh `catch` trả `true`, khiến không có bằng chứng cấp quyền vẫn cho phép. Cần chặn xóa và trả lỗi không đánh giá được quyền (thường `503`).
3. Quyết định của `t_red` có thể bị dùng cho `t_blue`, tạo lỗ hổng cross-tenant. Phải ràng buộc tenant/resource/scope, kiểm tra membership từ nguồn tin cậy và không dùng `ALLOW` stale.
4. Nếu hợp đồng “all-or-nothing”, từ chối toàn bộ; nếu hỗ trợ partial export, **chỉ** các item được Permit hợp lệ mới được đưa vào file, đồng thời thực hiện obligations của mỗi item.
5. Dùng kiểu kết quả rõ, validate JSON, `Permit` duy nhất được qua guard, exception thành lỗi hệ thống không thực hiện, kiểm tra quyền tại API/worker/repository, audit riêng `Deny`/`Indeterminate`. Test cần có: viewer xóa bị từ chối, PDP timeout, `NotApplicable`, client tenant khác, resource khác, batch mixed permissions, fail obligation, cache stale và kiểm tra DB/file không rò dữ liệu.

## 9. Checklist review để ngăn Deny biến thành Permit

- **Decision:** có kiểm tra `effect === "Permit"` rõ ràng thay vì `!== "Deny"`, truthy/falsy hoặc giá trị mặc định?
- **Errors:** mọi exception, timeout, response invalid và thiếu attribute bắt buộc đều dừng action?
- **Policy combining:** hard-deny tenant/classification được giữ hiệu lực, `Indeterminate` không bị bỏ qua?
- **Resource binding:** subject, action, resource ID, tenant, scope, context được lấy từ dữ liệu tin cậy?
- **Enforcement:** mọi route, service, job, batch và đường export có kiểm tra tại server trước side effect?
- **Obligations:** khi masking/MFA/approval/audit bắt buộc không đạt, API có chặn công bố/thay đổi?
- **Caching:** cache có revision và dependency đủ mới, không dùng Permit đã bị thu hồi?
- **Control flow:** đường từ chối có `return/throw` chắc chắn; không có mutation nằm sau một `catch` bỏ qua lỗi?
- **Tests:** có negative test, fault injection, tenant/object isolation, race/revoke và kiểm tra DB/response/file?
- **Audit:** phân biệt policy Deny, lỗi evaluation và side effect thực tế mà không rò token/bí mật?

## 10. Ghi nhớ

Lỗi **“Deny thành Permit”** có thể bắt đầu từ một dấu `!` sai, `Boolean(response)`, `catch { return true; }`, thuật toán kết hợp policy không phù hợp hoặc cache `ALLOW` đã cũ. Hậu quả không chỉ là sai HTTP status mà là **truy cập, sửa, xóa hoặc xuất dữ liệu trái quyền**. Phòng vệ bằng cách chỉ cho phép dựa trên `Permit` **rõ ràng, đáng tin cậy, đúng chủ thể–hành động–tài nguyên–ngữ cảnh và còn hiệu lực**, đồng thời thực thi đầy đủ nghĩa vụ tại server. Với mọi kết quả không chắc chắn, hệ thống phải chặn thao tác, thông báo lỗi đúng loại, kiểm thử các đường bất thường và lưu audit có thể đối chiếu.
