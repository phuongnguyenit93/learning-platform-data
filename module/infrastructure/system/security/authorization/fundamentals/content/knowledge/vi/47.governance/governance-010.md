# Training developer: đào tạo lập trình viên thiết kế, thực thi và kiểm thử phân quyền

## 1. Vì sao đào tạo developer là một phần của authorization governance?

Phân quyền không chỉ là tính năng của hệ thống danh tính. Quyền được quyết định và thực thi tại API, service, repository, job nền, search, export, hệ thống quản trị chính sách và cả đường triển khai cloud. Một lập trình viên có thể tạo ra lỗ hổng dù đã xác thực JWT đúng: ví dụ `GET /documents/{id}` chỉ kiểm tra người dùng đăng nhập, không xác nhận họ được xem **document cụ thể**; hoặc một API phê duyệt hóa đơn chỉ ẩn nút trên giao diện mà không bảo vệ endpoint.

**Training developer** trong governance là hoạt động trang bị năng lực, công cụ và thói quen để đội phát triển **đưa quyết định phân quyền đúng vào từng thay đổi phần mềm**. Đào tạo hiệu quả không dừng ở khóa học hay một bài trắc nghiệm. Kết quả cần nhìn thấy ở cách viết đặc tả quyền, thiết kế trust boundary, thực thi PEP/PDP, viết negative test, review pull request, xử lý thay đổi policy và điều tra sự cố.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, trọng tâm là quyết định cấp quyền dựa trên **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**; phân biệt xác thực với phân quyền; thực hành **RBAC, ABAC, object-level authorization và tenant isolation**, enforcement tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập. Đào tạo developer cần liên kết các kiến thức đó với vòng đời phát triển thực tế thay vì học những khái niệm rời rạc.

Ví dụ về câu hỏi phải trở thành phản xạ khi code review: **“Tài khoản này có thể thực hiện hành động đó trên đúng đối tượng, trong tenant hiện hành và ngữ cảnh hiện tại không — và server đã thực sự chặn các trường hợp không được phép ở đâu?”**

## 2. Kết quả học tập có thể quan sát được

Sau quá trình đào tạo, developer cần chứng minh được các năng lực sau bằng code, thiết kế và test:

| Năng lực | Developer phải làm được | Bằng chứng đánh giá |
|---|---|---|
| Phân biệt authentication/authorization | Giải thích vì sao token hợp lệ chưa đủ cấp quyền | Xác định chỗ thiếu policy ở một handler có `requireLogin`. |
| Mô hình hóa quyết định | Đặt tên subject/action/resource/context và trust boundary | Viết decision matrix, mapping endpoint → action. |
| RBAC theo phạm vi | Gắn permission vào role đúng tenant/organization/project | Test admin tenant A không có quyền ở tenant B. |
| ABAC | Dùng attribute đáng tin cậy, trạng thái tài nguyên, MFA/session và ngữ cảnh | Negative test thiếu attribute, context hết hạn và `RESTRICTED`. |
| Quyền đối tượng | Kiểm tra owner/ACL/relationship trên từng resource | Test BOLA/IDOR giữa hai tài khoản cùng tenant. |
| Enforcement ở server | Đặt PEP ở mọi entrypoint và tầng dữ liệu thích hợp | Chứng minh `DENY`/`ERROR` không có side effect. |
| Chính sách và vòng đời | Review role/permission diff, policy version, rollout/rollback | Bộ test mô tả `ALLOW → DENY` và `DENY → ALLOW`. |
| Audit và vận hành | Ghi reason/version, hiểu cache/stale rights và fail closed | Điều tra một request qua decision log mà không lộ secret. |
| Threat modeling | Phát hiện confused deputy, trust-boundary bypass, BFLA | Viết threat record và thiết kế test chứng minh mitigation. |

**Nguyên tắc đánh giá:** hoàn thành video hoặc điểm danh chỉ cho thấy người học đã tham dự, không chứng minh họ có thể ngăn lỗi vượt quyền. Nên đánh giá trực tiếp trên pull request mẫu, bài lab có lỗi và negative integration test.

## 3. Mô hình tư duy thống nhất cho mọi đội phát triển

Đầu vào của một quyết định phân quyền có thể được mô tả dưới dạng:

```json
{
  "subject": {
    "id": "user-17",
    "type": "user",
    "active_tenant_id": "tenant-A",
    "roles_in_tenant": ["editor"]
  },
  "action": "document:update",
  "resource": {
    "id": "doc-42",
    "tenant_id": "tenant-A",
    "owner_id": "user-17",
    "status": "DRAFT",
    "classification": "INTERNAL"
  },
  "context": {
    "mfa_level": 2,
    "request_channel": "api"
  }
}
```

Đây là **snapshot minh họa đã được chuẩn hóa ở server**, không phải JSON body để client tự khai danh tính, role hoặc tenant. Subject phải đến từ authentication và entitlement resolver đáng tin cậy; resource metadata phải đến từ repository/authorization data store; context nhạy cảm cần được xác minh theo cơ chế tương ứng. Action nên được server gán theo **nghiệp vụ** của endpoint, không lấy từ trường `action` client tùy ý gửi.

```mermaid
flowchart TD
  A[Client request: dữ liệu chưa tin cậy] --> B[Authentication: verify token/session]
  B --> C[Trusted principal + tenant membership]
  C --> D[Business service / PEP]
  E[Resource metadata + ACL từ nguồn tin cậy] --> D
  D --> F[PDP: subject/action/resource/context]
  F -->|ALLOW| G[Thực thi qua repository có guard]
  F -->|DENY| H[Chặn; không có side effect]
  F -->|ERROR / INDETERMINATE| I[Fail closed + quan sát lỗi]
  G --> J[Audit kết quả + policy version]
  H --> J
  I --> J
```

Một `ALLOW` không tự động có nghĩa cả request an toàn: nếu quyền thay đổi giữa lúc kiểm tra và lúc dùng dữ liệu (TOCTOU), repository vẫn phải có predicate/transaction hoặc cơ chế consistency phù hợp. Ngược lại, một `DENY` từ policy sẽ không có ý nghĩa nếu một đường vào khác gọi thẳng hàm update mà bỏ qua PEP.

### Quy tắc tối thiểu cần ghi nhớ

1. **Deny by default:** không có rule cho phép hợp lệ thì từ chối.
2. **Least privilege:** chỉ cấp action/resource/scope cần thiết.
3. **Every request, every relevant object:** kiểm tra quyền cho hành động và đối tượng thực sự được truy xuất.
4. **Server-side enforcement:** frontend chỉ hỗ trợ trải nghiệm; server quyết định và chặn.
5. **Tenant và trust boundary rõ ràng:** không tái sử dụng role hoặc identity ngoài phạm vi đã xác minh.
6. **Fail closed khi không biết quyền:** lỗi policy/metadata không được tự chuyển thành `ALLOW`.

## 4. Thiết kế chương trình theo vai trò, không phải một lớp cho tất cả

| Nhóm học viên | Nội dung cốt lõi | Bài thực hành đặc trưng |
|---|---|---|
| Backend/API developer | PEP/PDP, action mapping, object/tenant, fail closed, repository | Sửa endpoint có BOLA và BFLA; viết integration test. |
| Frontend/mobile developer | Hiển thị theo quyền, không tin state client, xử lý 401/403/404 | Thử gọi API bị ẩn trên UI, xác nhận backend từ chối. |
| Platform/DevOps | IAM, workload identity, secret access, policy distribution, rollback | Review role cloud quá rộng, OIDC audience/scope và CI deployment. |
| Data/search/export developer | Row-level filtering, tenant/ACL, bulk access, cache, query cost | Chặn search/export trả dữ liệu chéo tenant; thử count/facets. |
| Tech lead/architect | Threat modeling, domain permissions, policy governance, trade-off availability | Vẽ DFD, định nghĩa trust boundary, quyết định freshness contract. |
| Reviewer/security champion | Review policy diff, negative tests, exception, audit và risk acceptance | Review PR chứa bypass khó nhận biết, đề xuất blocking test. |

Các đội dùng chung **ngôn ngữ subject/action/resource/context**, nhưng mỗi vai trò có tình huống kiểm thử khác nhau. Người viết frontend cần hiểu vì sao ẩn nút không cấp/chặn quyền; người viết worker cần hiểu vì sao service account có credential mạnh không được thay user thực hiện mọi action; reviewer cần đọc policy diff để xác định quyền bị mở rộng ở tenant hoặc object nào.

## 5. Lộ trình đào tạo gợi ý theo bốn chặng

Lộ trình sau là **ví dụ tổ chức**, có thể thu hẹp/mở rộng theo mức độ phức tạp và rủi ro của sản phẩm. Không nên coi số tuần hoặc số giờ như chuẩn bắt buộc chung.

| Chặng | Chủ đề | Đầu ra phải có |
|---|---|---|
| **1. Nền tảng** | Authentication vs authorization, RBAC/ABAC, tenant/object, action mapping | Decision matrix cho một use case thực tế; phân biệt BFLA/BOLA. |
| **2. Secure implementation** | Trusted principal, PEP/PDP, repository guard, fail closed | Pull request sửa một handler sai quyền và test tự động. |
| **3. Threat modeling & operations** | Trust boundary, confused deputy, queue/cache, policy versions, audit | DFD + threat record + kế hoạch rollout/rollback policy. |
| **4. Review & assessment** | Security code review, integration tests, bài kiểm tra đối kháng | Bài lab vượt quyền bị phát hiện, fix và được reviewer xác minh. |

Mỗi chặng nên dùng **một tình huống ứng dụng thống nhất** (ví dụ hệ thống tài liệu đa tenant) để người học thấy quan hệ từ API, DB, worker đến audit. Nên có checkpoint ngắn sau mỗi chặng và bài cuối chứng minh năng lực trên luồng end-to-end.

### Trách nhiệm trong governance đào tạo

- **Engineering manager/tech lead:** dành thời gian cho thực hành, đảm bảo người viết chức năng nhạy cảm đã đạt năng lực phù hợp.
- **Security team hoặc security champion:** duy trì mẫu policy, bài lab, tiêu chí đánh giá và trợ giúp review thay đổi có rủi ro cao.
- **Platform team:** cung cấp thư viện authz, template test, tooling audit/CI và môi trường sandbox an toàn để thực hành.
- **Developer:** nêu rõ giả định quyền trong PR, viết negative tests và cập nhật mô hình quyền khi đổi nghiệp vụ.
- **Policy owner/business owner:** xác nhận ai *nên* có quyền, nhất là các ngoại lệ và thay đổi `DENY → ALLOW`; không để lập trình viên tự suy đoán ý định nghiệp vụ.

## 6. Thực hành số 1: phát hiện BFLA ngay trong code

Ví dụ Express sau **cố ý không an toàn**:

```ts
// KHÔNG AN TOÀN: đăng nhập hợp lệ không đồng nghĩa được duyệt hóa đơn.
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  const invoice = await invoiceRepository.findById(req.params.id);
  if (!invoice) return res.sendStatus(404);

  await invoiceRepository.updateStatus(invoice.id, "APPROVED");
  return res.sendStatus(204);
});
```

Những câu hỏi học viên phải trả lời được:

- Chức năng đang thực hiện action gì? `invoice:approve` khác `invoice:read` thế nào?
- Role `approver` có gắn tenant của hóa đơn không? User `viewer` có thể gọi URL trực tiếp không?
- Nếu policy cấm người tạo tự duyệt, điều kiện đó được kiểm tra ở đâu?
- Hóa đơn thuộc tenant khác, đã được duyệt hoặc đang bị khóa thì sao?
- Nếu status đổi giữa lúc load và update, có nguy cơ TOCTOU hoặc double approval không?

**Đáp án kỹ thuật:** cần PEP tại server, đánh giá đúng permission và object/tenant/context, đồng thời repository bảo vệ trạng thái tại thời điểm update. Không “sửa lỗi” bằng cách thêm `if (req.body.role === 'admin')`; body do client điều khiển. Role của user phải được resolve từ nguồn đáng tin cậy và xét trong phạm vi tenant/resource.

## 7. Mẫu triển khai an toàn hơn: policy và enforcement tách rõ

Đoạn TypeScript dưới đây minh họa **hợp đồng** giữa authentication, business service, PDP, data access và audit. Các adapter `policyEngine`, `invoiceRepository`, `authorizationAudit`, exception chưa được triển khai; chúng phải có xử lý lỗi/transaction phù hợp trong production.

```ts
type Principal = {
  subjectId: string;
  activeTenantId: string; // từ server, membership đã xác minh
};

type InvoiceSnapshot = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "PENDING" | "APPROVED" | "CANCELLED";
  authzVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function approveInvoice(
  principal: Principal,
  invoiceIdFromRoute: string,
  requestId: string
) {
  // Resource ID đến từ client; metadata cần lấy từ nguồn tin cậy.
  const invoice: InvoiceSnapshot | null =
    await invoiceRepository.readAuthorizationSnapshot(invoiceIdFromRoute);
  if (!invoice) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: principal,
      action: "invoice:approve", // không lấy từ request body
      resource: invoice,
      context: { operation: "approval" }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.recordDecision({
    requestId,
    actorId: principal.subjectId,
    action: "invoice:approve",
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP thực sự chặn cả DENY và ERROR, trước mọi side effect.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Snapshot có thể hết hiệu lực; update có điều kiện ở DB để chống race.
  const updated = await invoiceRepository.approveIfCurrent({
    id: invoice.id,
    tenantId: principal.activeTenantId,
    status: "PENDING",
    authzVersion: invoice.authzVersion,
    creatorNotEqualTo: principal.subjectId
  });
  if (!updated) throw new ConflictOrForbiddenError();
  return updated;
}
```

Để mẫu này **thực sự** bảo vệ nghiệp vụ, `policyEngine.evaluate` phải xác minh role/permission `invoice:approve` **đúng tenant**, resource status, quy tắc không tự duyệt, các thuộc tính ABAC nếu có và explicit deny. `approveIfCurrent` phải thực thi các predicate được truyền **trong cùng thao tác/transaction**, kiểm tra số hàng thay đổi và không có side effect trước khi quyền hợp lệ. Nếu policy phụ thuộc vào owner/ACL hoặc membership có thể đổi đồng thời, repository/transaction cũng phải bảo đảm các điều kiện quyền liên quan vẫn đúng tại lúc cập nhật.

Ví dụ SQL cho phần trạng thái và tenant:

```sql
UPDATE invoices
SET status = 'APPROVED', authz_version = authz_version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND authz_version = :checked_authz_version
  AND created_by <> :verified_subject_id;
```

Câu SQL này **không tự kiểm tra permission `invoice:approve`**; đó là trách nhiệm PDP/PEP trước bước update. Nhấn mạnh điều này trong code review để tránh suy diễn “có `tenant_id` trong WHERE thì đã đủ phân quyền”. Các exception và error mapping (`403`, `404`, `409`, `503`) phải theo API contract, đồng thời không tiết lộ sự tồn tại của resource khi sản phẩm yêu cầu bảo vệ thông tin đó.

## 8. Thực hành số 2: decision matrix và negative tests

Một developer được giao chức năng `document:update`. Trước khi code, họ phải ghi rõ policy nghiệp vụ, ví dụ:

```text
Được update khi:
  subject.active == true
  AND subject.tenant == resource.tenant
  AND (subject.id == resource.owner OR role_in_tenant == editor)
  AND action == "document:update"
  AND resource.status == DRAFT
  AND (resource.classification != RESTRICTED OR mfa_level >= 2)
```

Policy trên chỉ là **ví dụ học tập**, không phải quy tắc chung cho mọi sản phẩm. Sau đó xây dựng các ca đối chứng:

| Ca | Thay đổi so với request hợp lệ | Kỳ vọng |
|---|---|---|
| Owner đúng tenant, document `DRAFT`, không có role | Nhánh owner cho phép | `ALLOW` |
| Editor đúng tenant, không phải owner | Nhánh role cho phép | `ALLOW` |
| Viewer không phải owner | Không có quyền update | `DENY` |
| Owner nhưng khác tenant | Tenant condition sai | `DENY` |
| Editor đúng tenant nhưng action `document:delete` | Action không khớp | `DENY` |
| Owner nhưng resource `ARCHIVED` | Status không hợp lệ | `DENY` |
| Owner với document `RESTRICTED`, MFA cấp 1 | ABAC context không đạt | `DENY` |
| Owner với document `RESTRICTED`, MFA cấp 2 | Đạt ngưỡng MFA | `ALLOW` |
| Entitlement resolver timeout | Quyền không xác minh được | `ERROR`/fail closed |
| Role vừa bị thu hồi hoặc owner vừa đổi | Snapshot cũ không còn đủ hiệu lực | Không tiếp tục update trái quyền |

**Thực hành tốt:** mỗi ca `DENY` chỉ thay **một điều kiện** so với trường hợp hợp lệ. Nếu một ca cùng lúc sai tenant, thiếu role và sai status, test vẫn pass khi một trong ba guard bị xóa. Cách này làm bộ test yếu trước hồi quy bảo mật.

### Vitest: kiểm thử logic policy không phụ thuộc HTTP

```ts
import { describe, it, expect } from "vitest";
import { evaluateDocumentUpdate } from "./document-update-policy";

const validInput = () => ({
  subject: {
    id: "user-1", tenantId: "tenant-A", active: true,
    rolesInTenant: ["editor"], mfaLevel: 2
  },
  action: "document:update",
  resource: {
    id: "doc-42", tenantId: "tenant-A", ownerId: "user-2",
    status: "DRAFT", classification: "INTERNAL"
  }
});

describe("document:update authorization", () => {
  it("cho editor hợp lệ update document", () => {
    expect(evaluateDocumentUpdate(validInput()).effect).toBe("ALLOW");
  });

  it("chặn editor tenant A trên resource tenant B", () => {
    const input = validInput();
    input.resource.tenantId = "tenant-B";
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });

  it("chặn viewer khi không phải owner", () => {
    const input = validInput();
    input.subject.rolesInTenant = ["viewer"];
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });

  it("chặn update document RESTRICTED thiếu MFA", () => {
    const input = validInput();
    input.resource.classification = "RESTRICTED";
    input.subject.mfaLevel = 1;
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });
});
```

Hàm `evaluateDocumentUpdate` là interface của bài lab, chưa phải thư viện có sẵn. Unit test chứng minh **PDP trả đúng quyết định**; integration test còn phải chứng minh endpoint **có gọi PEP** và `DENY` không tạo bản ghi/sự kiện/file. Không chỉ assert HTTP `403`: kiểm tra cả trạng thái DB, audit và outbox.

## 9. Thực hành số 3: nhận diện lỗ hổng tại trust boundary

Một bài lab thực tế nên dùng môi trường sandbox và dữ liệu giả, gồm ít nhất **hai user cùng tenant, hai tenant, một service account và một worker**. Học viên được giao tìm và sửa các lỗi sau:

| Lỗi cài sẵn | Đường tấn công minh họa | Biện pháp mong muốn |
|---|---|---|
| **BOLA/IDOR** | User A đổi `documentId` để đọc object của user B | Owner/ACL/tenant check tại server; negative integration test. |
| **BFLA** | Viewer gọi thẳng endpoint `invoice:approve` đã ẩn trên UI | Action-specific permission và PEP ở service. |
| **Cross-tenant RBAC** | Admin tenant A truy cập resource tenant B | Role gắn đúng tenant; kiểm tra resource tenant đáng tin. |
| **Client-controlled role** | JSON body khai `role=admin` hoặc `isAdmin=true` | Không lấy quyền từ input chưa xác thực. |
| **Confused deputy** | Export worker dùng credential mạnh xuất dữ liệu theo tenant ID do user gửi | Authorize requester, bind job/action/resource/tenant, kiểm tra lại ở worker. |
| **Stale authorization cache** | Role bị thu hồi nhưng cache `ALLOW` chưa được invalidation | Phiên bản quyền/cơ chế thu hồi phù hợp, test sau revoke. |
| **Fail-open** | PDP timeout và code trả `true` để tránh lỗi dịch vụ | Fail closed, quan sát `ERROR` riêng với `DENY`. |
| **Policy drift** | Một service dùng policy cũ cho phép action đã bị cấm | Version/distribution contract, detect mismatch và chặn đường nhạy cảm. |

### Ghi threat record ngắn cho mỗi lỗi

```yaml
threat_id: AUTHZ-TRAIN-01
asset: customer document data
entry_point: GET /documents/{id}
attacker: authenticated user of tenant-A
trust_boundary: client-supplied document ID -> server repository
failure: endpoint checks login but not object/tenant permission
impact: unauthorized disclosure via BOLA/IDOR
mitigation:
  - resolve trusted principal and resource metadata
  - authorize document:read for exact resource and tenant
  - enforce repository guard and default deny
verification:
  - same-tenant other-owner negative test
  - cross-tenant negative test
  - no body/data leakage and audit evidence
```

Đây là **fixture học tập**, không phải báo cáo về hệ thống thật. Bài lab nên kết thúc bằng việc học viên **chứng minh fix** qua test thay vì chỉ đưa ra một đoạn code mới.

## 10. Code review checklist và hợp đồng đầu vào pull request

Để đào tạo không biến mất sau buổi học, đưa câu hỏi phân quyền vào PR template cho những thay đổi có tác động tới identity, route, dữ liệu, tenant, role/permission, policy hoặc job:

```markdown
### Authorization impact
- [ ] Action nghiệp vụ và resource type đã được xác định.
- [ ] Subject/tenant/context lấy từ nguồn đáng tin cậy.
- [ ] PEP nằm tại server ở mọi entrypoint (API, worker, batch, export).
- [ ] Policy RBAC/ABAC và object/tenant checks đã được áp dụng.
- [ ] DENY/ERROR không gây side effect; default deny được giữ.
- [ ] Repository bảo vệ quyền tại lúc dùng dữ liệu (TOCTOU nếu cần).
- [ ] Có positive/negative tests, gồm cross-tenant và BOLA/BFLA.
- [ ] Thay đổi role/policy có diff hành vi và approval phù hợp.
- [ ] Cache/audit/secret không tạo đường rò rỉ hoặc stale ALLOW.
```

Checklist là công cụ **nhắc kiểm tra**, không phải chứng cứ tự động rằng bảo mật đã đúng. Reviewer cần truy theo luồng thực tế: request → identity → policy → service → DB → event/response. Đặc biệt với chức năng đặc quyền, phải đọc điều kiện `ALLOW`, explicit `DENY`, phạm vi tenant và quyền đối tượng, không chỉ đọc tên middleware `authorize()`.

### Phân biệt “đúng code” và “đúng policy nghiệp vụ”

Một evaluator trả `ALLOW` đúng theo code vẫn có thể sai nghiệp vụ nếu business owner muốn `viewer` không được export hoặc approver không được tự duyệt. Developer cần đưa **decision matrix được product/security xác nhận** vào PR; tránh lấy implementation làm nguồn duy nhất để sinh expected result của test.

## 11. Đào tạo quản lý thay đổi policy và entitlement

Thay đổi policy không chỉ là sửa một biểu thức. Chuyển `documents.read@v4` sang `v5` có thể mở hoặc thu hẹp tập subject được phép. Developer cần biết ít nhất các bước:

1. **Viết lý do nghiệp vụ:** action/resource/tenant nào đổi quyền, ai yêu cầu và ai phê duyệt.
2. **So sánh hành vi:** phát hiện các ca `DENY → ALLOW` (mở quyền) và `ALLOW → DENY` (thu hồi/chặn).
3. **Giữ artifact bất biến:** policy ID/version, hash và activation revision giúp truy lại quyết định.
4. **Validate và kiểm thử:** unit test, integration test, policy-specific deny invariants, tenant isolation.
5. **Rollout có kiểm soát:** stage/shadow/canary khi phù hợp, theo dõi decision diff và error rate.
6. **Audit và rollback an toàn:** rollback bản cũ có thể tái mở lỗ hổng; phải đánh giá rủi ro, có revision/approval mới.
7. **Cập nhật cache/entitlement:** role/ACL/owner/tenant thay đổi mà policy version giữ nguyên vẫn có thể làm `ALLOW` cũ sai.

Developer cũng phải phân biệt **policy logic version** với **entitlement/resource authorization version**. Ví dụ user `user-17` bị thu hồi `editor` trong tenant A nhưng policy version không đổi. Cache key chỉ có `policy_version` không đảm bảo quyền đã cập nhật. Những thao tác nhạy cảm có thể cần lookup đủ mới hoặc cơ chế invalidation có xác nhận.

## 12. Performance và availability vẫn phải tôn trọng quyền

Một developer chịu áp lực latency có thể muốn bỏ PDP ở đường list hoặc “cho phép tạm nếu authorization service timeout”. Đây là những tối ưu sai về an toàn.

| Tình huống | Lựa chọn rủi ro | Hướng dẫn trong đào tạo |
|---|---|---|
| List 10.000 object | Tải tất cả rồi lọc frontend, hoặc `LIMIT` trước authz | Exact query pushdown khi bảo đảm ngữ nghĩa, hoặc hybrid candidate + batch PDP; không rò rỉ count/facet. |
| PDP từ xa chậm | Mặc định `ALLOW` để không gián đoạn | Fail closed, timeout/retry phù hợp; đo latency và tối ưu dữ liệu/caching đúng quyền. |
| Role vừa bị thu hồi | Vẫn dùng cached `ALLOW` cho đến TTL dài | Invalidation/versioning/freshness contract đáp ứng yêu cầu revoke. |
| Policy mới phân phối chậm | Node dùng policy cũ vô hạn | Có policy distribution/activation revision, strict hoặc bounded freshness theo rủi ro. |
| Nhiều service chung quyền | Chỉ kiểm tra ở API gateway, worker bỏ qua | Trust boundary rõ và PEP ở từng đường thực thi cần bảo vệ. |

Đào tạo nên cho học viên đo **cả độ trễ và tính đúng**; một API nhanh nhưng trả dữ liệu tenant khác là lỗi bảo mật, không phải cải tiến hiệu năng. Với `ERROR`, hệ thống có thể trả lỗi dịch vụ (`503`) thay vì giả định user không có quyền (`403`) để phục vụ vận hành, nhưng trong mọi trường hợp phải **không thực thi hành động chưa được cho phép**.

## 13. Audit, quan sát và phản hồi sự cố dành cho developer

Khi kiểm tra một request bị từ chối, developer cần truy ra **quyết định quyền** mà không cần (và không được) ghi token hay dữ liệu nhạy cảm. Một event minh họa:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-82",
  "subject_id": "user-17",
  "action": "document:update",
  "resource": { "type": "document", "id": "doc-42" },
  "tenant_id": "tenant-A",
  "policy_id": "documents.update",
  "policy_version": "v5",
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "enforcement_point": "DocumentService.update",
  "result": "BLOCKED"
}
```

Trong một bài thực hành incident review, học viên phải trả lời: actor/subject có đúng không? Action có được đặt bởi server không? Resource/tenant lấy từ đâu? Policy version nào active? `DENY` có chặn DB/event không? Có đường search/export/job nào thực thi cùng action nhưng bỏ PEP không? Một sự kiện `DENY` đơn lẻ **không** chứng minh đây là tấn công; cần đối chiếu bối cảnh và quyền vừa thay đổi.

Tương tự, khi thấy `ALLOW` bất thường, cần đối chiếu snapshot entitlement/resource/policy và thời điểm sử dụng dữ liệu. Log không được chứa raw JWT, cookie, secret, nội dung document hoặc thuộc tính cá nhân không cần cho điều tra. Quyền đọc audit log cũng phải được quản lý bằng RBAC/tenant policy thích hợp.

## 14. Đánh giá năng lực: không đo chỉ bằng số giờ học

Đánh giá nên có **rubric** công khai trước khi học và phản ánh rủi ro mà developer thực sự quản lý. Một ví dụ:

| Mức | Biểu hiện có thể quan sát | Ví dụ đánh giá |
|---|---|---|
| **Nhận biết** | Nêu đúng authentication vs authorization, BOLA vs BFLA, default deny | Phát hiện lỗi trong code review mẫu. |
| **Thực hành có hướng dẫn** | Viết decision matrix, thêm PEP và negative tests đơn giản | Sửa `GET /documents/{id}` thiếu owner/tenant check. |
| **Tự triển khai** | Bảo vệ nhiều entrypoint, xử lý entitlement/ACL, TOCTOU, error và audit | Hoàn thành PR an toàn cho update/export trong sandbox. |
| **Review/thiết kế** | Tìm policy ambiguity, race/stale rights, confused deputy, rollout rủi ro | Review threat model và phản biện diff `DENY → ALLOW`. |

Một bài thực hành cuối nên có các tiêu chí **bắt buộc**: không vượt quyền giữa tenant, không BOLA/BFLA ở đường chính, PEP chặn `DENY` và `ERROR`, negative tests chạy được, và không có side effect sau khi từ chối. Các tiêu chí phụ có thể đánh giá chất lượng audit, performance, khả năng bảo trì và tài liệu.

Điểm số tổng hợp **không được bù trừ** một lỗ hổng nghiêm trọng: người học có thể đạt điểm tốt về code style nhưng vẫn phải sửa bài nếu endpoint cho user thường duyệt hóa đơn. Mức chuẩn cụ thể do tổ chức chọn theo hệ thống và vai trò; không mặc định một ngưỡng điểm phù hợp cho mọi dự án.

### Bằng chứng nên lưu lại

- Pull request/lab submission và phiên bản policy được dùng.
- Test matrix, kết quả unit/integration test, negative cases.
- Review comments thể hiện nguyên nhân và cách fix, không chỉ “approved”.
- Kết quả remediation và kiểm tra lại sau khi phát hiện lỗi.
- Danh sách năng lực chưa đạt để hướng dẫn bổ sung có mục tiêu.

Chỉ lưu bằng chứng cần thiết, kiểm soát quyền truy cập và thời hạn giữ phù hợp; không tạo một kho lưu token hoặc dữ liệu production để làm tài liệu đào tạo.

## 15. Đo hiệu quả chương trình và tổ chức học lại

Một chương trình governance có thể đo bằng một tập chỉ số **không khuyến khích làm đẹp số**:

| Chỉ số | Điều chỉ số phản ánh | Hạn chế khi diễn giải |
|---|---|---|
| Tỷ lệ hoàn thành bài lab bắt buộc | Người học đã thực hành | Không nói rõ ứng dụng production đã an toàn. |
| Tỷ lệ PR nhạy cảm có decision matrix/negative tests | Kiểm soát đang được đưa vào SDLC | Có checklist/test nhưng vẫn có thể sai policy nghiệp vụ. |
| Số lỗi BOLA/BFLA tìm thấy trước release | Khả năng phát hiện sớm | Số lỗi tăng ban đầu có thể do review tốt hơn, không hẳn chất lượng giảm. |
| Thời gian sửa lỗi authorization đã xác nhận | Khả năng khắc phục | Phụ thuộc mức độ rủi ro và nguồn lực, không dùng để che lỗi chưa báo cáo. |
| Tỷ lệ hành động nhạy cảm được bao phủ PEP/audit | Mức độ coverage thực thi | Cần kiểm tra cả đường worker, export, search và legacy. |
| Kết quả diễn tập revoke/fail-closed | Hành vi khi quyền/hệ thống đổi | Một lần test pass không chứng minh mọi vùng/tenant đã được bao phủ. |

Nên có **learning loop**: issue thực tế hoặc kết quả pentest → phân tích nguyên nhân → cập nhật rule/code template/bài lab → hướng dẫn nhóm liên quan → kiểm tra lại bằng test hồi quy. Cần có đợt học bổ sung khi xuất hiện policy engine mới, mô hình multi-tenant mới, quy trình ủy quyền mới, incident liên quan quyền hoặc thay đổi lớn về kiến trúc.

Khi một lỗi được phát hiện, ưu tiên **sửa hệ thống và công cụ** (shared authorization library, linter, CI test, review template) cùng với đào tạo, thay vì chỉ nhắc nhở cá nhân “cẩn thận hơn”. Governance có hiệu quả khi quy trình làm việc an toàn cũng là quy trình dễ làm đúng.

## 16. Bài thực hành tổng hợp: một chức năng export có ba lỗ hổng

Hệ thống SaaS có `POST /reports/{id}/export`. User `user-A` có role `viewer` trong `tenant-A`, không có quyền export. API kiểm tra session hợp lệ, đặt `{ tenantId: req.body.tenantId, reportId: req.params.id, requestedBy: req.body.userId }` vào queue. Worker chạy dưới service account có quyền đọc mọi tenant, tải dữ liệu, tạo CSV và lưu URL tải trong record job. Endpoint tải file chỉ kiểm tra người dùng đã đăng nhập.

**Yêu cầu học viên:**

1. Chỉ ra ít nhất **ba lỗ hổng phân quyền khác nhau** và trust boundary liên quan.
2. Định nghĩa action và policy theo subject/action/resource/context cho **tạo job**, **thực thi job** và **tải file**.
3. Đề xuất biện pháp bảo đảm quyền không bị mở rộng khi worker dùng service credential.
4. Viết ít nhất sáu negative tests; xác minh không có CSV chứa dữ liệu trái quyền và không có URL tải hợp lệ trong trường hợp từ chối.
5. Thiết kế audit cho requester, worker actor, resource/tenant, policy version, decision và kết quả thực thi.

### Gợi ý đáp án và tiêu chí review

- **BFLA:** API tạo export chỉ kiểm tra đăng nhập, không kiểm tra permission `report:export` của user.
- **BOLA/cross-tenant:** `reportId` và `tenantId` do client cung cấp có thể trỏ đến report của user hoặc tenant khác.
- **Identity spoofing:** `requestedBy` trong body không chứng minh ai thực sự khởi tạo job.
- **Confused deputy:** worker dùng quyền kỹ thuật rộng để thực hiện thao tác mà requester không được phép; queue payload không tự là bằng chứng ủy quyền.
- **Broken download authorization:** một user bất kỳ đã đăng nhập có thể tải file export của người khác nếu đoán/được chia sẻ URL/ID.
- **Stale rights/TOCTOU:** quyền có thể bị thu hồi sau khi job được tạo nhưng trước khi worker truy cập dữ liệu.

Thiết kế phù hợp: API lấy principal/tenant đã xác minh, kiểm tra `report:export` trên report thật; tạo job server-side gắn requester/action/tenant/report và policy/authorization context phù hợp. Worker xác thực nguồn job, kiểm tra thời điểm hiệu lực quyền theo hợp đồng nghiệp vụ và ràng buộc truy vấn DB; file lưu private, đường tải có PEP riêng và URL bị giới hạn phù hợp. Test các ca viewer gọi export, user sửa `tenantId`, đổi report ID cùng tenant/khác tenant, giả `requestedBy`, replay job, role bị thu hồi trước lúc chạy, PDP lỗi và user khác tải file. **Trong mọi ca bị từ chối phải xác minh không có side effect trái quyền**, không chỉ status HTTP.

## 17. Checklist triển khai Training developer bền vững

1. **Có baseline bắt buộc:** authn vs authz; subject/action/resource/context; RBAC/ABAC/object/tenant; default deny và server-side enforcement.
2. **Học qua code thật nhưng dữ liệu giả:** lab BOLA/BFLA, worker/queue, cache, policy change, audit và sự cố PDP.
3. **Đào tạo theo vai trò:** backend, frontend, platform, data, architect và reviewer có mục tiêu/bài lab riêng.
4. **Biến thành quy trình:** PR template, route-to-action map, decision matrix và negative integration tests trong CI.
5. **Có ownership rõ:** business/policy owner xác nhận quyền; tech lead và security champion duy trì hướng dẫn và review.
6. **Đánh giá năng lực bằng bằng chứng:** code fix, test, threat record, giải thích tác động; không dùng điểm danh thay kỹ năng.
7. **Không bỏ yếu tố vận hành:** policy version/distribution, entitlement freshness, fail closed, cache, audit và incident response.
8. **Cập nhật liên tục:** đưa bài học từ bug/incident/pentest vào shared library, pipeline và đợt refresher theo rủi ro.

**Training developer** là một biện pháp quản trị giúp kiến thức phân quyền trở thành **khả năng thiết kế, viết code, review và kiểm chứng hành vi** của cả đội. Mục tiêu cuối không phải thuộc tên RBAC hay ABAC, mà là bảo đảm mọi chức năng và đối tượng nhạy cảm được kiểm tra bằng chính sách rõ ràng trên dữ liệu đáng tin, ở đúng trust boundary, với PEP tại server và bằng chứng kiểm thử rằng truy cập trái quyền bị chặn thật sự.
