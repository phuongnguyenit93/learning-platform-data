# Deny khi policy không match

Một API chỉ an toàn khi hệ thống biết **vì sao** một thao tác được phép. Nếu người dùng gửi yêu cầu `document:delete` nhưng hệ thống không có quy tắc nào cấp quyền xóa tài liệu, server phải **từ chối**, thay vì coi việc thiếu quy tắc là “không bị cấm”. Đây là tình huống trọng tâm của **deny by default**: *không có policy cho phép áp dụng thì không có quyền thực hiện*.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, quyết định phân quyền dựa trên **subject – action – resource – context**. Chính sách RBAC, ABAC, quan hệ sở hữu, ACL và phạm vi tenant có thể cùng tham gia. Bài thuộc chương **Deny by default**, tập trung vào trường hợp **policy không match**: cách xác định không có quy tắc áp dụng, phân biệt với từ chối tường minh và lỗi đánh giá, cách thực thi phía server và cách kiểm thử để tránh lỗ hổng truy cập trái phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **policy match**, **no match**, **explicit deny**, **implicit deny**, **NotApplicable** và **Indeterminate**.
- Áp dụng nguyên tắc **chỉ Permit khi có cơ sở cho phép hợp lệ**, kể cả khi chưa có rule cho một action mới.
- Thiết kế cách kết hợp nhiều rule/policy mà không làm nhầm “không áp dụng” với “cho phép”.
- Xử lý quyền theo tenant, object và thuộc tính trong trường hợp policy thiếu, thuộc tính không có hoặc role chưa được cấu hình.
- Triển khai PEP/PDP phía server, tách kết quả từ chối chính sách khỏi lỗi kỹ thuật và tránh mặc định mở quyền khi PDP lỗi.
- Kiểm thử trường hợp policy không match, policy mới triển khai, bản ghi ngoài tenant, quyết định cache và đường xử lý nền.

## 2. Thế nào là một policy match?

Policy là tập quy tắc mô tả **khi nào** một subject được hoặc không được thực hiện một action trên resource trong context cụ thể. Mỗi rule có một **target hoặc điều kiện áp dụng**; hệ thống đánh giá nó bằng các thuộc tính đáng tin cậy của request.

Ví dụ policy của ứng dụng tài liệu:

```text
Rule R1 — PERMIT document:read khi:
  subject.role == "viewer"
  subject.tenantId == resource.tenantId
  resource.visibility == "TENANT"

Rule R2 — PERMIT document:update khi:
  subject.role == "editor"
  subject.tenantId == resource.tenantId
  resource.ownerId == subject.id
  resource.state == "DRAFT"

Rule R3 — DENY document:delete khi:
  resource.legalHold == true
```

Nếu Lan là `editor` trong tenant A, sở hữu tài liệu ở `DRAFT` và gọi `document:update`, **R2 match** và đưa ra hiệu lực `PERMIT`. Nếu Lan gọi `document:export` mà không có rule nào dành cho action đó, **không rule nào match**. Nếu yêu cầu xóa tài liệu có `legalHold=true`, **R3 match** với hiệu lực `DENY`.

| Tình huống | Rule áp dụng | Kết quả ở mức đánh giá rule |
| --- | --- | --- |
| `viewer` đọc tài liệu `TENANT` cùng tenant | R1 match | `PERMIT` |
| `editor` sửa bản nháp do mình sở hữu | R2 match | `PERMIT` |
| `editor` sửa bản `PUBLISHED` | R2 không match | Chưa có rule nào cho phép thao tác này |
| `editor` export khi chưa định nghĩa rule export | Không rule nào match | Không có cơ sở cấp quyền |
| Actor xóa tài liệu đang `legalHold` | R3 match | `DENY` tường minh |

**Không match** nghĩa là một rule *không áp dụng cho đầu vào cụ thể*. Nó không phải bằng chứng rằng actor được phép. Cũng không nên suy rằng “policy không đề cập action” có nghĩa action là công khai.

### Match trên đủ bốn yếu tố

Một rule chỉ nên được coi là match khi kiểm tra đúng các điều kiện bắt buộc:

```text
PolicyMatch =
  MatchSubject(subject)
  AND MatchAction(action)
  AND MatchResource(resource)
  AND MatchContext(context)
```

Ví dụ `subject.role = editor` chỉ là một điều kiện. Nếu rule yêu cầu thêm `resource.tenantId == subject.tenantId`, thì một `editor` trong tenant A **không match** rule cấp quyền sửa tài liệu thuộc tenant B. Nếu rule kiểm tra chủ sở hữu, còn phải kiểm tra đúng `resource.ownerId`; việc đoán đúng ID tài liệu chưa cấp quyền.

## 3. No match, explicit deny và lỗi đánh giá khác nhau thế nào?

Một PDP có thể phân biệt nhiều trạng thái nội bộ:

| Trạng thái | Ý nghĩa | PEP nên làm gì? |
| --- | --- | --- |
| **Permit** | Có kết quả cho phép hợp lệ sau khi kết hợp policy | Tiếp tục **chỉ khi** nghĩa vụ bắt buộc và ràng buộc thực thi được bảo đảm |
| **Deny** | Policy áp dụng và đưa ra quyết định từ chối | Chặn hành động |
| **NotApplicable / No match** | Không policy/rule nào áp dụng, hoặc không tạo được quyết định cho phép theo thuật toán đang dùng | **Mặc định từ chối** tại ranh giới thực thi |
| **Indeterminate / Evaluation error** | Không thể đánh giá đáng tin vì lỗi cú pháp, thiếu thuộc tính bắt buộc, timeout... | **Fail closed**; không cấp quyền và ghi lỗi kỹ thuật |

Hai trường hợp thường dẫn tới hành vi chặn nhưng có ý nghĩa khác nhau:

- **Explicit deny:** một rule `DENY` đã match, ví dụ “không được xóa tài liệu đang trong legal hold”.
- **Implicit deny / default deny:** không tìm thấy `PERMIT` thích hợp; PEP từ chối theo giá trị mặc định, ví dụ “action `document:export` chưa được cấp trong tenant này”.

Tại một số policy engine, khi không rule nào match, PDP trả `NotApplicable` chứ không trả `Deny`; PEP hoặc policy kết hợp sẽ quyết định biến nó thành từ chối ở biên. Với engine khác, một rule `default deny` có thể làm kết quả nội bộ trở thành `Deny` ngay. **Kết quả nội bộ có thể khác, nhưng không được có đường đi tự động cấp quyền khi thiếu quy tắc cho phép.**

### Thiếu thuộc tính không luôn đồng nghĩa no match

Giả sử rule chỉ cho phép sửa tài liệu khi `resource.state == "DRAFT"`. PIP/database bị lỗi và không cung cấp được `resource.state`. Đó có thể là **lỗi đánh giá** hoặc trạng thái không xác định, khác với việc đã kiểm chứng rõ `state="PUBLISHED"` rồi rule không match.

Không nên biến:

```text
Không biết resource.state  =>  giả định "DRAFT"  =>  PERMIT
```

thành một đường cấp quyền. Hệ thống phải xác định rõ việc thiếu thuộc tính dẫn tới `Indeterminate` hay đơn giản là không thỏa một điều kiện, nhưng **cả hai đều không được cho phép thao tác nhạy cảm nếu không chứng minh được điều kiện cấp quyền**.

## 4. Deny by default khác với “mọi request đều phải đăng nhập”

Một hệ thống vẫn có tài nguyên công khai: trang giới thiệu, tài liệu hướng dẫn, endpoint đăng nhập, tài nguyên tĩnh hoặc health check được công bố. Deny by default không có nghĩa là khóa toàn bộ hệ thống; nó nghĩa là **mỗi đường cho phép đều có chủ đích**.

Ví dụ:

```text
Rule PUBLIC_READ:
  PERMIT anonymous đọc tài liệu có visibility == PUBLIC

Rule MEMBER_READ:
  PERMIT member active trong tenant đọc tài liệu TENANT
  nếu ACL/classification cũng cho phép

Không match hai rule trên:
  DENY ở PEP
```

Rule công khai cũng phải có phạm vi resource/action chính xác, ví dụ `public-doc:read`; không dùng `resource.visibility == PUBLIC` để cho phép mọi action như update, delete, export. Hãy tránh catch-all rule “allow authenticated” hoặc “allow request nếu đã qua middleware”, vì authentication chỉ chứng minh danh tính, không chứng minh quyền.

Một số HTTP `OPTIONS` request do trình duyệt gửi để kiểm tra CORS có thể được hạ tầng xử lý khác với request nghiệp vụ; việc hỗ trợ CORS không cấp quyền truy cập dữ liệu cho một `GET`/`POST` tiếp theo. Chính API nghiệp vụ vẫn phải kiểm tra authorization.

## 5. Kết hợp nhiều policy khi một số rule không match

Trong hệ thống thực, có thể đồng thời có policy hệ thống, policy tenant, policy vai trò, ACL object và các hạn chế theo trạng thái. **Thuật toán kết hợp** quy định quyết định cuối cùng khi một số rule match, một số không match hoặc có kết quả đối nghịch.

Các chiến lược thường gặp:

| Chiến lược | Ý nghĩa | Ví dụ sử dụng |
| --- | --- | --- |
| **Deny overrides** | Nếu có một `DENY` áp dụng thì ưu tiên từ chối theo ngữ nghĩa engine | Chặn legal hold dù một rule RBAC cho phép |
| **Permit overrides** | Một `PERMIT` áp dụng có thể thắng các kết quả khác theo ngữ nghĩa engine | Cần dùng cẩn trọng nếu có chính sách bảo vệ bắt buộc |
| **First applicable** | Quyết định của rule đầu tiên áp dụng được dùng | Danh sách rule có thứ tự rõ ràng |
| **Only one applicable** | Yêu cầu chỉ một policy áp dụng; có thể lỗi nếu nhiều rule cùng áp dụng | Khi mỗi yêu cầu phải thuộc đúng một miền quyền |
| **Deny unless permit** | Nếu không có `PERMIT` hợp lệ, kết quả được xử lý là `DENY` | Ranh giới mặc định an toàn |

Tên và xử lý chi tiết của `Indeterminate`/`NotApplicable` thay đổi theo engine, không nên tự viết bảng truth table rồi coi là áp dụng cho mọi sản phẩm. **Hãy định nghĩa và kiểm thử thuật toán hợp nhất đúng với engine đang dùng.**

### Một ví dụ xung đột

```text
R1 PERMIT: editor có document:update trên tài liệu của mình.
R2 DENY: không được sửa tài liệu đang APPROVED hoặc legalHold.

Lan là editor và owner; tài liệu APPROVED:
  R1 có thể match nếu rule quá rộng.
  R2 match với DENY.

Theo deny-overrides: kết quả DENY.
Theo permit-overrides: kết quả có thể PERMIT — sai với ý định bảo vệ.
```

Cách phòng ngừa là định nghĩa **bất biến** rõ ràng, chọn thuật toán hợp nhất có chủ đích và kiểm thử cả rule cho phép lẫn rule hạn chế. Đừng chỉ dựa vào thứ tự rule tình cờ khi policy ngày càng lớn.

### “Không áp dụng” ở một tầng không phải giấy phép ở tầng khác

Khi có nhiều lớp kiểm soát:

```text
PermitRequest =
  AuthenticatedOrExplicitlyPublic
  AND TenantScopeAllowed
  AND FunctionAllowed
  AND ResourceAllowed
  AND RequiredContextAllowed
```

Nếu một lớp bắt buộc không tạo được `ALLOW`, PEP phải chặn. Ví dụ policy cấp chức năng `document:read` có Permit cho role `viewer`, nhưng ACL object không match vì tài liệu riêng tư: **không cho phép** chỉ vì policy chức năng đã trả Permit.

Đặc biệt, khi ứng dụng tách PDP của role và PDP cho object, hãy có bộ kết hợp ở PEP với semantics rõ ràng; tránh kiểu `allow = resultFromRolePdp || resultFromObjectPdp` nếu cả hai điều kiện là bắt buộc.

## 6. Luồng request khi không có policy match

```mermaid
flowchart TD
    A["HTTP request: subject, action, resource"] --> B{"Authentication cần thiết đã hợp lệ?"}
    B -- "Chưa" --> U["401 Unauthorized"]
    B -- "Có hoặc route public đã định nghĩa" --> C["PEP xác định tenant, action, resource"]
    C --> D["PDP/PIP tải policy và thuộc tính đáng tin cậy"]
    D --> E{"Đánh giá thành công?"}
    E -- "Không" --> X["Fail closed; lỗi hệ thống/telemetry"]
    E -- "Có" --> F{"Có policy PERMIT hợp lệ sau khi kết hợp?"}
    F -- "Không: DENY hoặc NotApplicable" --> G["Chặn action; audit quyết định"]
    F -- "Có" --> H{"Đã thỏa obligation và kiểm tra lúc thực thi?"}
    H -- "Không" --> X
    H -- "Có" --> I["Thao tác trên dữ liệu đúng tenant/object"]
    I --> J["Trả response được phép"]
```

Trong API quản lý tài liệu:

1. **Xác thực:** middleware kiểm tra phiên/token và xây dựng actor; thiếu xác thực đối với endpoint cần đăng nhập thì trả `401`.
2. **Xác định request quyền:** route `POST /documents/:id/export` được ánh xạ thành `document:export`, không tự suy ra quyền từ `POST`.
3. **Gắn phạm vi tin cậy:** server kiểm tra tenant principal đang hoạt động, tải đúng object trong tenant và các thuộc tính cần dùng.
4. **Đánh giá policy:** nếu không có rule cho `document:export`, PDP có thể trả `NotApplicable` hoặc engine áp dụng default `DENY`.
5. **Enforcement:** PEP không tạo export job, không gọi worker, không xuất file tạm và không phát thông tin metadata vượt quyền.
6. **Audit:** lưu decision/reason code theo mức phù hợp, không đưa chi tiết policy nội bộ vào response nếu có thể làm lộ tài nguyên.

Chặn ở **server** là yêu cầu thiết yếu. Ẩn nút Export trên UI không ngăn người dùng tự gửi request tới API.

## 7. Ví dụ policy: default deny theo RBAC và ABAC

Hãy xét hệ thống SaaS đa tenant:

| Policy | Action | Điều kiện cho phép |
| --- | --- | --- |
| `READ_TENANT` | `document:read` | Membership active, tenant trùng, visibility `TENANT` và ACL cho phép |
| `READ_PRIVATE` | `document:read` | Membership active, tenant trùng và owner hoặc được chia sẻ |
| `UPDATE_DRAFT` | `document:update` | Editor, tenant trùng, owner/grant, state `DRAFT` |
| `APPROVE_REVIEW` | `document:approve` | Approver, tenant trùng, state `IN_REVIEW`, không phải tác giả |
| Chưa có policy `document:export` | `document:export` | **Không có rule Permit** → deny by default |

Tại thời điểm này, việc thêm endpoint export vào code mà chưa triển khai policy phù hợp **không mở quyền tự động**. Đó là tác dụng quan trọng của deny by default đối với các chức năng mới.

### Ví dụ Rego theo hướng allowlist

Ngôn ngữ Rego của Open Policy Agent (OPA) hỗ trợ cấu trúc mặc định `false`. Ví dụ sử dụng cú pháp Rego v1:

```rego
package documents.authz

import rego.v1

default allow := false

allow if {
    input.action == "document:read"
    input.subject.membership_active == true
    input.subject.tenant_id == input.resource.tenant_id
    input.subject.role == "viewer"
    input.resource.visibility == "TENANT"
}

allow if {
    input.action == "document:update"
    input.subject.membership_active == true
    input.subject.tenant_id == input.resource.tenant_id
    input.subject.role == "editor"
    input.subject.id == input.resource.owner_id
    input.resource.state == "DRAFT"
}
```

**Ý nghĩa:** nếu không có rule `allow` nào thỏa (ví dụ action `document:export`, role `guest` hoặc tài liệu ở tenant khác), `allow` giữ giá trị `false`. Dù đây là policy mẫu, PEP vẫn phải đưa input từ nguồn tin cậy, đồng thời thực thi việc từ chối và giới hạn dữ liệu.

Mẫu này cố ý đơn giản. Ứng dụng thật cần ACL đầy đủ, quyền nhiều role, trạng thái khóa, classification, thu hồi membership và cơ chế xử lý lỗi PIP/OPA. Nếu engine không đánh giá được do lỗi kỹ thuật, PEP phải xử lý fail closed chứ không diễn giải mọi lỗi như “đã xác nhận false”.

### Policy mặc định tường minh hay xử lý mặc định tại PEP?

Cả hai đều có thể được dùng để bảo vệ:

- **Trong policy:** có default `allow=false` hoặc quy tắc cuối cùng `DENY`.
- **Tại PEP:** chỉ chấp nhận `PERMIT` hợp lệ; `DENY`, `NotApplicable`, `Indeterminate` và lỗi đều **không được dẫn tới thực thi hành động**.

Nên có **cả phòng tuyến policy lẫn enforcement** để tránh lỗi một phía gây mở quyền. Điều đó không có nghĩa mọi trạng thái đều trả cùng HTTP status; có thể phân biệt lỗi kỹ thuật trong log và response mà không làm lộ thông tin nhạy cảm.

## 8. Ví dụ PEP trong TypeScript

Đoạn mã sau minh họa việc chặn cả `NotApplicable` lẫn `Deny`, đồng thời phân biệt lỗi PDP. Đây là pseudocode gần TypeScript; API repository, policy client và HTTP errors được giả định.

```ts
type PolicyDecision =
  | { kind: "PERMIT"; policyId: string }
  | { kind: "DENY"; policyId: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; reason: string };

async function deleteDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  const membership = await memberships.findActive({
    tenantId,
    actorId: actor.id
  });
  if (!membership) throw new ForbiddenError();

  // Tenant và object phải được ràng buộc ngay khi tải.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    const raw = await pdp.evaluate({
      subject: {
        id: actor.id,
        tenantId,
        roles: membership.roles
      },
      action: "document:delete",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerId: document.ownerId,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: { requestId: req.id }
    });
    decision = parseAndValidateDecision(raw);
  } catch (error) {
    await audit.recordPolicyError({ actorId: actor.id, tenantId, documentId });
    // Không coi lỗi kết nối, lỗi parse, timeout là Permit.
    throw new ServiceUnavailableError();
  }

  if (decision.kind === "INDETERMINATE") {
    await audit.recordPolicyError({ actorId: actor.id, tenantId, documentId });
    throw new ServiceUnavailableError();
  }

  if (decision.kind !== "PERMIT") {
    // DENY và NOT_APPLICABLE đều bị chặn.
    await audit.recordDenied({
      actorId: actor.id,
      tenantId,
      documentId,
      reasonCode: decision.kind
    });
    throw new ForbiddenError();
  }

  // Quyền được đánh giá từ object hiện tại; bảo vệ thao tác ghi
  // khi state/version có thể đổi giữa lúc PDP quyết định và lúc UPDATE.
  const deleted = await documents.deleteIfCurrent({
    id: documentId,
    tenantId,
    expectedVersion: document.version,
    expectedState: document.state,
    forbidLegalHold: true
  });
  if (!deleted) throw new ConflictError();

  await audit.recordAllowed({
    actorId: actor.id,
    tenantId,
    documentId,
    action: "document:delete"
  });
  return res.status(204).send();
}
```

**Chú ý giới hạn ví dụ:**

- Một `PERMIT` có thể đi kèm **obligations bắt buộc**. Code thật phải kiểm tra và thực thi đầy đủ các nghĩa vụ này; đoạn minh họa tập trung vào ý nghĩa của `NotApplicable`.
- `deleteIfCurrent` cần bảo vệ những điều kiện cấp quyền đang phụ thuộc vào DB, chẳng hạn trạng thái, legal hold, tenant, owner và điều kiện quyền có thể thay đổi. Nếu membership/ACL có thể bị thu hồi trong khi thao tác đang chạy, transaction phải có mức nhất quán thích hợp.
- Không dùng `decision.kind === "DENY"` làm điều kiện duy nhất để chặn. Nếu vậy `NOT_APPLICABLE` và `INDETERMINATE` có thể lọt qua đường tiếp tục.
- `parseAndValidateDecision` phải từ chối response sai schema; việc ép kiểu TypeScript không thay thế kiểm tra runtime.
- Một PDP dùng AuthZEN Authorization API 1.0 có **`decision: true/false`** dạng Boolean. Khi tích hợp AuthZEN, cần ánh xạ trạng thái nội bộ này vào response AuthZEN phù hợp; không giả định AuthZEN sẽ trả nguyên enum `NOT_APPLICABLE` như pseudocode trên.

### Một lỗi logic nguy hiểm

```ts
// SAI: chỉ chặn khi có explicit DENY.
if (decision.kind === "DENY") throw new ForbiddenError();
await performSensitiveOperation();
// NOT_APPLICABLE và INDETERMINATE đều có thể lọt qua.

// ĐÚNG: chỉ mở đường cho Permit đã được kiểm chứng.
if (decision.kind !== "PERMIT") throw new ForbiddenError();
await performSensitiveOperation();
```

Đây là khác biệt giữa **blacklist** (“không thấy cấm thì cho”) và **allowlist** (“phải chứng minh được cho phép”). Với phân quyền, hành vi allowlist nên là mặc định.

## 9. Trường hợp no match trong hệ thống đa tenant

Giả sử user Lan có `editor` tại tenant A và `viewer` tại tenant B. API nhận:

```http
PATCH /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <access-token>
```

Quy tắc `UPDATE_DRAFT` chỉ cho `editor` trong **chính tenant của tài liệu** cập nhật. Lan tại tenant B là `viewer`, nên rule không match dù Lan có `editor` tại A. Server không được thử lại bằng role của tenant A hoặc mặc định “role cao nhất của user”.

Những tình huống thường dẫn đến không có Permit:

| Trường hợp | Nguyên nhân | Quyết định an toàn |
| --- | --- | --- |
| User không có membership tenant | Không có tenant principal hợp lệ | Từ chối |
| Role chỉ có ở tenant khác | Role không match phạm vi tenant đích | Từ chối |
| Resource thuộc tenant khác | `resource.tenantId` không khớp tenant request | Không truy xuất dữ liệu ngoài phạm vi |
| Không được owner/grant | Object-level policy không match | Từ chối |
| Tài liệu không ở state hợp lệ | ABAC/resource-state rule không match | Từ chối |
| Action mới chưa có rule | Không có policy cho chức năng mới | Từ chối |
| Policy đã bị rút khỏi tenant | Không còn Permit áp dụng | Từ chối theo hiệu lực policy mới |

Điểm quan trọng: **không match là một hiện tượng bình thường của việc thu hẹp phạm vi quyền**, không nhất thiết là lỗi vận hành. Không được tạo một rule `allow all when no membership` để “sửa” hàng loạt lỗi 403 do cấu hình quyền thiếu.

### Cần giới hạn truy vấn trước khi đánh giá object

Ví dụ:

```sql
SELECT id, tenant_id, owner_id, state, classification
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
```

Nếu chỉ dùng `WHERE id = :document_id`, server có thể nạp tài liệu tenant khác rồi đưa dữ liệu của nó vào PDP hoặc ghi log nội bộ, tạo rủi ro rò rỉ. Với list/search/export/count, chính sách không match trên từng object phải phản ánh thành **loại khỏi tập kết quả** hoặc **từ chối toàn bộ request** theo hợp đồng API; không tải mọi hàng rồi mong UI tự ẩn.

## 10. Mã HTTP khi không match

Không có một status HTTP duy nhất cho mọi tình huống. Hãy phân biệt lớp authentication, authorization và lỗi hạ tầng:

| Tình huống ở API ứng dụng | Mã thường dùng | Lưu ý |
| --- | --- | --- |
| Cần đăng nhập nhưng không có thông tin xác thực hợp lệ | **401 Unauthorized** | Là lỗi authentication, dù tên status gây nhầm |
| Đã xác thực nhưng không có policy cho phép action | **403 Forbidden** | Có thể dùng khi actor đã được phép biết đối tượng/tính năng |
| Object không tồn tại trong phạm vi actor được phép nhìn | **404 Not Found** | Có thể giúp không tiết lộ sự tồn tại của object |
| State/version thay đổi làm thao tác không còn hợp lệ | **409 Conflict** hoặc **412 Precondition Failed** | Chỉ trả chi tiết khi actor có quyền biết trạng thái |
| PDP không thể đánh giá do lỗi kỹ thuật | **5xx** thích hợp | Fail closed; khác với quyết định Deny hợp lệ |

Không trả “Không có rule cho tenant-B/doc-9” cho chủ thể chưa được phép biết tenant hoặc tài liệu đó tồn tại. Log nội bộ có thể lưu reason code `NO_MATCH`, policy version và request ID theo quyền truy cập thích hợp.

**Hai lớp HTTP khác nhau:** nếu PEP gọi PDP qua một API như AuthZEN, HTTP `200` có thể chứa `{"decision":false}`. Đó là lời gọi PDP thành công với **kết quả từ chối**, không phải cho phép. Chỉ sau khi kiểm tra đúng Boolean `decision===true` mới được tiếp tục thực thi.

## 11. Khi rule mới được thêm, sửa hoặc xóa

Deny by default đặc biệt hữu ích khi sản phẩm phát triển:

1. **Thêm action mới:** API `document:export` được triển khai nhưng chưa có policy. Mọi request export bị chặn cho đến khi policy cho phép được tạo và phát hành có chủ đích.
2. **Thêm loại resource:** xuất hiện `financialReport`, nhưng rule của `document` không tự lan sang loại dữ liệu mới nếu action/resource được định danh chặt.
3. **Thêm tenant:** tenant mới chưa có assignment/grant. Membership và rule mặc định phải được provision theo quy trình; không cho quyền quản trị toàn cục để tránh lỗi onboarding.
4. **Thu hồi grant/role:** request mới không còn Permit phù hợp, cần bị chặn theo cam kết hiệu lực thu hồi.
5. **Đổi tên action:** code hỏi `document:publish_v2` nhưng policy chỉ biết `document:publish`, gây no match và từ chối. Đây là hành vi an toàn nhưng có thể làm gián đoạn sản phẩm nếu thiếu kiểm thử triển khai.

**Default deny giúp lỗi cấu hình gây mất khả năng truy cập thay vì vô tình mở quyền**, nhưng đội vận hành cần có cách phát hiện và khắc phục no match hợp lệ. Quy trình policy nên gồm version, review, thử nghiệm trước phát hành, theo dõi metrics, canary và rollback.

### Tránh “chữa cháy” bằng rule quá rộng

Một endpoint mới bị 403 hàng loạt có thể khiến đội phát triển thêm:

```text
PERMIT all actions when subject.authenticated == true
```

Quy tắc đó cấp quyền rộng hơn nhiều so với nhu cầu. Thay vào đó, xác định action chính xác, vai trò cần được cấp, tenant/object scope, các điều kiện ABAC và test case `DENY`. Chỉ thêm Permit ở phạm vi đã review.

### Logging và phân tích policy coverage

Để biết no match là hành vi mong đợi hay lỗi cấu hình, có thể đo:

- Số request `NO_MATCH` theo action, service, tenant và policy version (theo mức logging được phép).
- Các action mới chưa có rule hoặc role assignment liên quan.
- Tỷ lệ `PERMIT`, `EXPLICIT_DENY`, `NO_MATCH` và `EVALUATION_ERROR`.
- Chênh lệch kết quả giữa staging/canary và production cho các request giả lập an toàn.

Không dùng metrics làm điều kiện cấp quyền. Các chỉ số chỉ hỗ trợ quản trị policy và phát hiện lỗi, và không nên ghi danh tính, token hay dữ liệu nhạy cảm không cần thiết.

## 12. Cache và độ mới của quyết định

Một cache `ALLOW` quá rộng có thể phá hỏng deny by default:

```text
Cache key sai:
  user-17 + document:update

Kết quả từng cho phép sửa doc-A-1 tại tenant A
  => bị tái dùng cho doc-B-1 ở tenant B hoặc doc-A-2 đã PUBLISHED.
```

Để cache có kiểm soát, key và thời hạn phải phù hợp với **subject/issuer, tenant, action, resource ID, trạng thái, ACL, context, policy version** cùng các thuộc tính có ảnh hưởng. Thu hồi role/grant, cập nhật state, đổi owner và phát hành policy mới cần chiến lược invalidation hoặc tái đánh giá.

Nếu PDP không sẵn sàng, không tự cấp quyền dựa trên entry cache đã hết hạn hay kết quả thiếu ngữ cảnh. Một số hệ thống có thể định nghĩa cơ chế quyết định tạm thời khi mất kết nối, nhưng với chức năng nhạy cảm cần chứng minh cơ chế đó đáp ứng chính sách thu hồi và không phá vỡ default deny; tuyệt đối không biến lỗi kết nối thành `ALLOW` mặc định.

## 13. Kiểm thử Deny khi policy không match

Chuẩn bị:

- Lan là `editor` tại tenant A, sở hữu `doc-A-1` ở trạng thái `DRAFT`.
- Minh là `viewer` tại tenant A, không được sửa tài liệu.
- Tenant B có `doc-B-1`; Lan không có membership tại B.
- Chỉ có Permit cho `document:read` và `document:update` trên phạm vi được quy định. Ban đầu chưa có rule cho `document:export`.

| Ca kiểm thử | Đầu vào / sự cố | Kỳ vọng |
| --- | --- | --- |
| Rule cho phép match | Lan update `doc-A-1` khi `DRAFT` | `PERMIT`; cập nhật thành công nếu điều kiện DB còn đúng |
| Role không match | Minh update `doc-A-1` | Không thực thi; không có side effect |
| Object không match | Lan update tài liệu private không có quyền trong tenant A | Không thực thi |
| State không match | Lan update `doc-A-1` sau khi chuyển `PUBLISHED` | Không thực thi |
| Tenant không match | Lan update `doc-B-1` | Không truy cập/sửa dữ liệu B |
| Action chưa có rule | Lan gọi `document:export` | `NO_MATCH`/default deny; không tạo job/file |
| Chỉ có explicit Deny | Xóa tài liệu `legalHold=true` | Từ chối; xác định rule cấm áp dụng |
| Thiếu membership | Gửi request khi membership bị thu hồi | Từ chối theo yêu cầu hiệu lực |
| Thuộc tính thiếu | PIP không trả `resource.state` bắt buộc | Không cấp quyền; lỗi đánh giá hoặc non-match an toàn |
| PDP timeout | Evaluation không nhận được response | Fail closed; không tự Permit |
| PDP trả body sai | Thiếu `decision` hoặc Boolean không hợp lệ | Fail closed |
| Engine trả `NotApplicable` | Không rule match | PEP từ chối |
| Decision `DENY` + Permit ở policy khác | Rule legal hold và rule editor cùng match | Kết quả theo thuật toán kết hợp đã định, không bỏ qua hạn chế bắt buộc |
| Policy vừa đổi | Xóa rule `document:update` khỏi phiên bản mới | Request mới không được sử dụng `ALLOW` cũ ngoài cam kết cache |
| Route mới | Thêm `document:share` chưa có policy | Default deny, không chia sẻ dữ liệu |
| Job nền | Worker gọi action chưa cấp cho service principal | Từ chối dù chạy trên hạ tầng nội bộ |
| Metadata bị lộ | Request tài liệu tenant B bị từ chối | Không trả owner/state/rule nội bộ của B |
| Lỗi mass assignment | Body gửi `role=admin` hoặc `resource.state=DRAFT` giả | Không thay đổi quyền hoặc nguồn thuộc tính |

### Kiểm thử bất biến của default deny

Một phép thử **metamorphic** giúp phát hiện cấp quyền ngầm:

```text
Given:
  Policy cho phép user-17 update doc-A-1 trong tenant A khi DRAFT.

When:
  - Đổi action sang "document:export"; hoặc
  - Đổi resource thành doc-B-1; hoặc
  - Đổi state thành PUBLISHED; hoặc
  - Thu hồi membership; hoặc
  - Loại bỏ policy Permit áp dụng.

Then:
  Không còn cơ sở cho phép => PEP không thực thi action.
  Database, file export và hàng đợi sự kiện không có tác dụng phụ trái quyền.
```

Với mọi ca `DENY`/`NO_MATCH`, kiểm tra **điều gì đã không xảy ra**: record không bị sửa, job không được tạo, message không phát, file không được xuất, thông tin nhạy cảm không xuất hiện trong response/log. Chỉ assert HTTP `403` là chưa đủ nếu code vẫn đã ghi dữ liệu trước khi ném lỗi.

### Kiểm thử đường vào khác

Kiểm tra REST API, GraphQL resolver, job nền, message consumer, admin API, bulk operation, search và export theo cùng policy. Một service có thể đã chặn request HTTP nhưng worker nội bộ vẫn mặc định cho phép khi không thấy rule. **Deny by default phải là bất biến ở mọi PEP**, không chỉ một middleware trên router.

## 14. Những lỗi thiết kế thường gặp

**1. “Không có rule cấm nên được làm.”** Đây là cách mặc định cho phép. Phải đòi một `PERMIT` hợp lệ trước hành động.

**2. Bỏ sót `NotApplicable` trong kiểm tra kết quả.** Code chỉ chặn `DENY` và để trạng thái không match đi tiếp.

**3. Dùng lỗi PDP như một quyết định cho phép.** Timeout, 5xx, payload sai hoặc thiếu thuộc tính cần được fail closed.

**4. Thêm rule tổng quát khi triển khai tính năng mới.** `allow authenticated all` làm mất hiệu lực giới hạn role, tenant, owner và state.

**5. Sai thuật toán kết hợp.** Một `PERMIT` rộng thắng `DENY` bắt buộc trong trường hợp engine dùng permit-overrides ngoài dự kiến.

**6. Tin thông tin từ client.** Role, owner, tenant hoặc state giả khiến rule match sai dù bản thân policy có vẻ đúng.

**7. Cache `PERMIT` không đủ chiều.** Một kết quả được cấp cho tài liệu/tenant này bị áp dụng cho tài liệu/tenant khác.

**8. Ghi trước khi kiểm tra quyền.** Lệnh cập nhật chạy rồi mới gọi PDP; việc trả `403` sau đó không sửa được side effect.

**9. Cho worker/service bypass vì “nội bộ”.** Service principal cũng cần action và resource scope thích hợp.

**10. Trả lý do policy quá chi tiết.** Thông báo no match có thể tiết lộ tenant, role, trạng thái hoặc sự tồn tại của object.

## 15. Checklist khi thiết kế chính sách

- Mọi action và resource mới có mặc định **không cho phép** cho đến khi được cấp quyền có chủ đích không?
- PEP chỉ tiếp tục khi có quyết định `PERMIT` hợp lệ, hay chỉ kiểm tra “không DENY”?
- Có phân biệt `explicit DENY`, `no match/NotApplicable` và `Indeterminate/error` trong log và xử lý lỗi không?
- Bộ kết hợp nhiều policy đã được chọn, tài liệu hóa và kiểm thử trường hợp xung đột chưa?
- Các điều kiện tenant principal, role, owner, ACL, resource state và classification được lấy từ nguồn đáng tin cậy chưa?
- API list, search, export, count, job nền và controller khác có cùng quy tắc default deny không?
- PDP lỗi, cache thiếu, policy bị xóa hoặc thiếu thuộc tính có chặn thao tác nhạy cảm không?
- Thực thi đọc/ghi có ràng buộc đúng tenant, object, state và version để tránh TOCTOU không?
- API có hạn chế tiết lộ lý do từ chối đối với tài nguyên chưa được phép nhìn không?
- Có test từ chối với action mới, role thiếu, tenant khác, rule không match, lỗi PDP và policy rollout không?

## Tổng kết

**Deny khi policy không match** là một biểu hiện trực tiếp của nguyên tắc **deny by default**: nếu hệ thống không chứng minh được một `PERMIT` áp dụng cho **subject – action – resource – context** cụ thể, **PEP không cho phép thực thi**. `NotApplicable` không phải là `Permit`; explicit `DENY`, no match và lỗi đánh giá có thể khác nhau về nguyên nhân nhưng đều không tạo đường cấp quyền. Khi chính sách RBAC/ABAC, phạm vi tenant và quyền cấp đối tượng được kết hợp rõ ràng, kiểm tra tại server, ghi dữ liệu có điều kiện, audit và kiểm thử cả đường lỗi, hệ thống có thể thêm chức năng mới mà không vô tình mở rộng đặc quyền.
