# Nhận request

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **giai đoạn nhận request** trong vòng đời xử lý phân quyền: từ biên mạng tới khi server có yêu cầu chuẩn hóa đủ điều kiện để đánh giá authorization.
2. Phân biệt **xác thực (authentication)**, **kiểm tra đầu vào**, **xác định action/resource/tenant** và **quyết định cấp quyền (authorization)**; không coi request đã được tiếp nhận là đã được phép thực hiện.
3. Xác định **ranh giới tin cậy** của URL, header, cookie, body, JWT, proxy, queue và service-to-service call.
4. Chuẩn bị tập dữ liệu `subject – action – resource – context` đáng tin cho PEP/PDP, kể cả RBAC, ABAC, quyền cấp đối tượng và tenant.
5. Triển khai ví dụ nhận HTTP request phía server, xử lý lỗi an toàn, logging/correlation, kiểm thử những cách bỏ qua phân quyền như BOLA/IDOR, đổi tenant hoặc giả mạo quyền.

## 1. “Nhận request” là bước nào trong request lifecycle?

Một client gửi yêu cầu đến server để thực hiện hành động nghiệp vụ, ví dụ:

```http
PATCH /tenants/A/documents/D42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
X-Request-ID: client-provided-trace

{"title":"Tài liệu mới","role":"admin","tenantId":"B"}
```

Đây chỉ là **thông tin bên ngoài hệ thống đưa vào**. Ngay cả khi request có access token, URL trông hợp lệ và body đủ trường, server **chưa thể kết luận** client có quyền sửa tài liệu D42.

Giai đoạn **nhận request** gồm những công việc ban đầu như tiếp nhận qua ingress, xác định route/action nghiệp vụ, giới hạn và phân tích đầu vào, xác thực chủ thể khi endpoint yêu cầu, tạo mã tương quan và xác định các dữ kiện cần truy vấn ở server. Sau đó hệ thống mới có thể đánh giá và cưỡng chế quyền cho **tài nguyên thật**. Thứ tự chi tiết tùy framework: một số giới hạn kích thước hoặc kiểm tra HTTP được thực hiện trước xác thực, còn một số validation body chỉ cần thiết sau đó.

```mermaid
flowchart TD
    A[Client / service gửi request] --> B[Ingress / gateway tiếp nhận kết nối]
    B --> C[Giới hạn request, route, request ID]
    C --> D[Authentication ở server]
    D --> E{Danh tính hợp lệ?}
    E -->|Không| X[401 / từ chối]
    E -->|Có| F[Parse và validate tham số nghiệp vụ]
    F --> G[Chuẩn hóa action, tenant và resource ID]
    G --> H[Nạp membership, resource, ACL và context đáng tin]
    H --> I[PEP yêu cầu PDP đánh giá]
    I --> J{Quyết định cuối PERMIT?}
    J -->|Không| Y[Không thực thi, audit]
    J -->|Có| K[Thực thi với guard tại thời điểm đọc/ghi]
    K --> L[Response và audit outcome]
```

**Ranh giới học tập của bài:** Trọng tâm là làm sao chuyển một request bên ngoài thành **dữ kiện an toàn** trước khi cho phép xử lý. Các bước đánh giá policy, ghi database và trả response được giới thiệu để thấy mối liên hệ, không phải để giả định bước nhận request tự quyết định mọi quyền.

## 2. Authentication khác authorization ngay từ đầu

Trong một request, cần trả lời hai nhóm câu hỏi độc lập:

| Câu hỏi | Ví dụ | Vai trò |
| --- | --- | --- |
| **Ai đang gửi?** | Token hợp lệ thuộc `user:lan`? | Authentication |
| **Yêu cầu muốn làm gì?** | `document:update` hay `document:share`? | Route và ánh xạ action |
| **Muốn tác động đến đâu?** | D42 thực sự ở tenant A hay B? | Truy vấn và kiểm chứng tài nguyên |
| **Được phép làm không?** | Lan có role, ACL, context phù hợp không? | Authorization |
| **Có thực hiện an toàn được không?** | D42 chưa khóa và quyền còn hiệu lực lúc ghi? | Enforcement/transaction |

Authentication thành công **không** ngụ ý authorization thành công. Một token hợp lệ của Lan có thể dùng để đọc D42, nhưng không để xóa D42; token của admin tenant A không tự cấp quyền trên tài liệu tenant B.

Trong một hệ thống nhiều tenant, cùng một user có thể là `editor` tại A và `viewer` tại B. Do đó, sau xác thực server cần lấy **role/membership tại tenant của tài nguyên**, thay vì hỏi “user có role editor ở đâu đó không?”.

**Điểm dễ nhầm:** Xác thực service với mTLS hoặc workload token chỉ nhận diện service gọi API. Service vẫn cần policy riêng theo action và resource; “đến từ mạng nội bộ” không có nghĩa được phép sửa mọi dữ liệu.

## 3. Ranh giới tin cậy ở đầu request

Một request có nhiều nguồn thông tin; không phải nguồn nào cũng đủ tin cậy để cấp quyền:

| Nguồn | Client có thể kiểm soát? | Cách dùng an toàn |
| --- | --- | --- |
| Path `/tenants/A/.../D42` | Có | Chỉ là **lựa chọn đích**; đối chiếu với membership và resource từ DB |
| Query string, body JSON | Có | Parse/validate như input; không tin `isAdmin`, `ownerId`, `permissions` từ body |
| HTTP method | Có thể chọn request method | Server ánh xạ tới **action nghiệp vụ cố định** của route/handler |
| Access token | Client có thể gửi, sao chép hoặc thay token | Chỉ tin claim sau xác minh chữ ký/issuer/audience/thời hạn và yêu cầu phiên |
| Cookie phiên | Browser tự đính kèm, có thể bị tấn công ở tầng web | Session lookup/verification và kiểm soát CSRF khi cần |
| `X-Forwarded-For`, `Forwarded` | Có thể bị tự khai nếu ingress không chặn | Chỉ dùng khi proxy được tin, header đã được chuẩn hóa an toàn |
| `X-User-ID`, `X-Role` | Có thể tự giả nếu client đi thẳng tới backend | Chỉ tin khi một gateway đã xác thực, tách đường kết nối và chống giả mạo header |
| Role, group, ACL | Không nên lấy từ client | Nạp từ nguồn quản lý quyền có thẩm quyền, xét độ mới và tenant |
| Resource owner/status/tenant | Client có thể đoán nhưng không xác nhận được | Nạp tài nguyên thật ở server và áp giới hạn tenant |
| Dấu thời gian request | Client có thể sửa | Dùng đồng hồ server cho ngữ cảnh bảo mật |
| Message queue payload | Producer có thể điền/giả mạo nếu pipeline yếu | Kiểm tra service principal, bản ghi job và scope phía server |

Khi dùng API gateway, **ranh giới tin cậy phải được triển khai**, không chỉ được ghi trong sơ đồ. Ví dụ, ứng dụng chỉ được tin header danh tính do gateway phát hành khi client bên ngoài không thể tự chèn header tương tự, đường từ gateway đến app có xác thực/phân đoạn phù hợp và app không có đường truy cập công khai bỏ qua gateway.

Một nguyên tắc hữu ích: **“Dữ liệu đầu vào dùng để mô tả yêu cầu; bằng chứng từ nguồn đáng tin mới được dùng để cấp quyền.”**

## 4. Các bước tiếp nhận: từ đường truyền đến route

### 4.1. Kiểm soát yêu cầu tại ingress

Lớp gateway/ingress thường xử lý TLS, giới hạn kích thước, timeout, giới hạn tốc độ, chuẩn HTTP và định tuyến. Những lớp này giúp giảm tấn công tài nguyên và lỗi parsing, nhưng **không thay thế authorization cấp đối tượng**.

Với endpoint sửa tài liệu, cần giới hạn body tối đa, từ chối `Content-Type` không hỗ trợ, kiểm soát số lượng tham số và chuẩn hóa đường dẫn theo cách framework thống nhất. Nếu gateway và backend hiểu khác nhau về URL, method, header hoặc HTTP body, request có thể bị đánh giá theo một route nhưng thực thi theo route khác.

**Giữ thống nhất cách parse giữa các lớp.** Không được có tình huống proxy coi hai đường dẫn là một, backend coi là hai; lớp đầu kiểm tra `GET` nhưng backend lại thực hiện action cập nhật; hoặc có hai header `Authorization` mâu thuẫn được các lớp xử lý khác nhau.

### 4.2. Chọn route và định danh action nghiệp vụ

Nên ánh xạ action ở **server**, ví dụ:

| Route | Action thật | Resource đích |
| --- | --- | --- |
| `GET /tenants/:t/documents/:id` | `document:read` | Tài liệu thật |
| `PATCH /tenants/:t/documents/:id` | `document:update` | Tài liệu thật |
| `POST /tenants/:t/documents/:id/share` | `document:share` | Tài liệu và tập quyền chia sẻ |
| `POST /tenants/:t/projects/:p/documents` | `document:create` | Project chứa tài liệu mới |
| `POST /tenants/:t/invoices/:id/approve` | `invoice:approve` | Hóa đơn và trạng thái nghiệp vụ |

**Không** lấy `action` do client gửi trong JSON để quyết định policy. Client có thể cố gửi `action=document:read` vào một endpoint thực sự gọi `update`. HTTP verb cũng không đủ để suy action: `POST` có thể là export, approve, tạo hoặc tìm kiếm; `PUT` đôi khi có nhánh tạo mới (upsert).

### 4.3. Phân tích và validate đầu vào

Định nghĩa schema cho path, query và body; kiểm tra loại, độ dài, định dạng, giá trị enum và field không cho phép. Ví dụ endpoint đổi tiêu đề chỉ nên nhận `title`, không cho client cập nhật `tenantId`, `createdBy`, `ownerId`, `acl` hoặc `role` bằng cách gửi thêm JSON.

Input không hợp lệ thường dẫn đến `400`/`422` tùy giao thức. **Input hợp lệ chưa phải input được cấp quyền**: `documentId` đúng cú pháp không có nghĩa user được truy cập tài liệu đó.

## 5. Xác thực chủ thể ở server

Sau khi xác định route yêu cầu bảo vệ, server cần có một **identity đáng tin**. Một trong hai mô hình thường gặp:

- **Session cookie:** Server xác nhận phiên còn hoạt động, liên kết với user và các điều kiện phiên; áp CSRF protection cho request có rủi ro khi cookie được browser tự gửi.
- **Bearer token/JWT:** Middleware xác minh chữ ký và thuật toán dự kiến, issuer, audience, `exp`/`nbf`, ràng buộc token và cách thu hồi phù hợp; chỉ sau đó mới lấy `subjectId`. Token bị sai `audience` không thể dùng trên API khác chỉ vì được ký hợp lệ.

Nếu endpoint được bảo vệ mà không có credentials hợp lệ, thường trả `401`. Nếu credentials hợp lệ nhưng thiếu quyền với tài nguyên, thường trả `403` hoặc `404` theo chính sách không tiết lộ sự tồn tại của tài nguyên.

**Phân biệt rõ ba thứ:**

1. **Verified identity:** `subjectId` xác định từ session/token hợp lệ.
2. **Requested tenant:** tenant client đang nhắm tới, cần kiểm chứng.
3. **Effective permissions:** các quyền hiệu lực ở **đúng tenant và tài nguyên**, lấy từ grant/role/ACL đáng tin và có độ mới phù hợp.

Không đưa danh sách role từ body, query hoặc header tự khai vào `verified identity`. Claim role có trong token đã ký cũng cần xét **tenant scope và độ mới sau thu hồi quyền**.

## 6. Chuyển URL thành tài nguyên thật

Ví dụ Lan gửi:

```text
GET /tenants/A/documents/D42
```

Các giá trị `A` và `D42` **chưa chứng minh** tài liệu D42 thuộc A, chưa chứng minh Lan có membership A, và chưa cho biết ACL. Server cần thực hiện truy vấn có ràng buộc:

```sql
-- Ví dụ nạp tài liệu trong phạm vi tenant đích.
SELECT id, tenant_id, owner_id, status, visibility, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :requested_tenant_id;
```

Nếu truy vấn không có kết quả, endpoint có thể trả `404` mà không tiết lộ tài liệu có tồn tại ở tenant khác hay không. Nếu có tài liệu thuộc A, server vẫn phải xác minh actor thuộc tenant A và được phép thực hiện `document:read` trên **D42 cụ thể**.

**BOLA/IDOR:** User đổi `D42` thành `D43`. Nếu server chỉ xác thực rồi truy vấn `WHERE id = :id`, nó có thể trả tài liệu của người khác. Kiểm tra quyền cấp đối tượng phải dùng ID và thuộc tính của **bản ghi thật được trả về**, không chỉ role tổng quát hoặc một cờ “đã đăng nhập”.

Với **create action**, đối tượng mới chưa có ID nên cần nạp **project/container cha** và kiểm tra `document:create` tại đó; không thể “kiểm tra owner của tài liệu chưa tồn tại” một cách máy móc.

## 7. Xây dựng tập facts cho authorization

PEP (Policy Enforcement Point) là nơi cưỡng chế quyền, thường ở API/controller/service. PDP (Policy Decision Point) đánh giá chính sách. PIP (Policy Information Point) cung cấp thông tin role, membership, ACL và thuộc tính resource; PAP (Policy Administration Point) quản trị policy.

Một yêu cầu chuẩn hóa để đưa sang PDP có thể có:

```json
{
  "subject": {
    "id": "user:lan",
    "active": true,
    "roleAtTenant": "editor"
  },
  "action": "document:update",
  "resource": {
    "id": "D42",
    "type": "document",
    "tenantId": "A",
    "ownerId": "user:lan",
    "status": "active",
    "version": 7
  },
  "context": {
    "activeTenantId": "A",
    "requestId": "server-generated-id"
  }
}
```

**Đây là mô tả dữ kiện bên trong server**, không phải mẫu body cho client tự gửi. Từng trường phải có nguồn đáng tin:

| Trường | Ai thiết lập? | Mục đích |
| --- | --- | --- |
| `subject.id` | Authentication middleware | Principal thực |
| `roleAtTenant`, group membership | PIP/DB quyền, theo đúng tenant | RBAC và grant hiệu lực |
| `action` | Router/command handler | Tránh client đánh tráo hành động |
| `resource.id/tenantId/ownerId/status` | DB nghiệp vụ | Quyền cấp đối tượng và ABAC |
| `activeTenantId` | Client chọn đích, server đã đối chiếu | Giữ ranh giới tenant |
| `requestId` | Server tạo hoặc chuẩn hóa dưới giới hạn | Log tương quan, không cấp quyền |
| `authTime`/`mfaAt` nếu policy cần | Session/IdP được xác minh | Context đủ mới cho thao tác nhạy cảm |

**Context thiếu hoặc không tin cậy:** Nếu MFA gần đây là bắt buộc mà không xác minh được `mfaAt`, PDP phải không cấp quyền. Nếu thiếu ACL do lỗi PIP, không tự đổi thành “public”. Những trạng thái như `INDETERMINATE` hay `NOT_APPLICABLE` **không phải `PERMIT`** ở biên PEP.

## 8. Luồng tổng thể với một request cụ thể

Giả sử Lan là `editor` trong tenant A, sở hữu D42 và D42 đang `active`. Lan muốn đổi tiêu đề.

```mermaid
sequenceDiagram
    actor C as Client (Lan)
    participant GW as Gateway / Ingress
    participant PEP as API / PEP
    participant IdP as Identity / Session
    participant PIP as DB + Membership / PIP
    participant PDP as Policy / PDP
    participant DB as Database
    C->>GW: PATCH /tenants/A/documents/D42
    GW->>PEP: Forward request đã giới hạn kích thước
    PEP->>PEP: Route = document:update, validate path/body
    PEP->>IdP: Verify credentials
    IdP-->>PEP: user:lan
    PEP->>PIP: Load tenant A membership + D42
    PIP-->>PEP: role editor, owner Lan, status active
    PEP->>PDP: subject, document:update, D42, context
    PDP-->>PEP: PERMIT / DENY + reason, policy version
    alt PERMIT cuối cùng
        PEP->>DB: Update với tenant/version/status guards
        DB-->>PEP: Commit hoặc conflict
        PEP-->>C: 200 hoặc mã kết quả phù hợp
    else Không có PERMIT
        PEP-->>C: 403/404, không ghi
    end
```

Nếu Lan đổi D42 thành một tài liệu tenant B, **ngay cả khi JWT vẫn hợp lệ**, truy vấn theo tenant A không được trả tài liệu đó. Nếu role của Lan bị thu hồi trước khi ghi, service phải đáp ứng **hợp đồng thu hồi quyền** bằng điều kiện transaction hoặc tái kiểm tra phù hợp.

## 9. TypeScript: nhận request và tạo trusted request context

Ví dụ dưới đây dùng kiểu TypeScript và **pseudocode cho API** để minh họa ranh giới trách nhiệm. Các hàm `verifyAccessToken`, `parse...`, `load...`, `authorizeDocument` và `updateWithAuthorizationGuards` phải được hiện thực; code không phải chương trình độc lập có thể copy chạy ngay.

Trước tiên, định nghĩa đối tượng nội bộ sau bước nhận request:

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update";

type VerifiedIdentity = {
  subjectId: string;
  tokenId?: string;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "locked";
  visibility: "private" | "tenant";
  version: number;
};

type TrustedRequestContext = {
  requestId: string;
  identity: VerifiedIdentity;  // Chỉ từ authentication middleware.
  action: Action;             // Chỉ từ router/handler.
  targetTenantId: string;     // Đã đối chiếu membership + resource.
  resource: Document;         // Từ DB, không từ body.
  roleAtTenant: Role;         // Từ kho role/membership.
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
  policyVersion: string;
};

// Ví dụ PDP thuần, chỉ dùng facts đã được xác minh.
function authorizeDocument(
  facts: TrustedRequestContext
): Decision {
  const { identity, action, targetTenantId, resource, roleAtTenant } = facts;
  const deny = (reason: string): Decision => ({
    effect: "DENY", reason, policyVersion: "documents-v1",
  });
  if (resource.tenantId !== targetTenantId) {
    return deny("TENANT_MISMATCH");
  }
  const owner = resource.ownerId === identity.subjectId;

  if (action === "document:read") {
    if (roleAtTenant === "admin" || owner ||
        resource.visibility === "tenant") {
      return {
        effect: "PERMIT",
        reason: "READ_ALLOWED",
        policyVersion: "documents-v1",
      };
    }
    return deny("READ_NOT_ALLOWED");
  }
  if (action === "document:update") {
    if (resource.status !== "active") {
      return deny("DOCUMENT_LOCKED");
    }
    if (roleAtTenant === "admin" ||
        (roleAtTenant === "editor" && owner)) {
      return {
        effect: "PERMIT",
        reason: "UPDATE_ALLOWED",
        policyVersion: "documents-v1",
      };
    }
    return deny("UPDATE_NOT_ALLOWED");
  }
  return deny("UNKNOWN_ACTION");
}
```

Hàm PDP này minh họa **RBAC** (`roleAtTenant`), **quyền cấp đối tượng** (`ownerId`), **ABAC** (`status/visibility`) và **tenant isolation**. Nó **không** thực hiện truy vấn DB, không nhận HTTP request thô và không được gọi với role/owner do client tự khai. Đầu vào phải đi qua **schema validation runtime** và các kiểm tra nguồn tin cậy; union type của TypeScript không tự bảo vệ JSON.

### 9.1. PEP ở endpoint

```ts
// PSEUDOCODE: các helper/DB/query bên dưới là hợp đồng minh họa.
async function patchDocumentHandler(request) {
  const requestId = createServerRequestId();
  const identity = await verifyAccessToken(request);
  if (!identity) {
    auditRequestStart({ requestId, result: "UNAUTHENTICATED" });
    return http(401);
  }

  const path = parseDocumentPathStrict(request.params);
  const body = parseTitlePatchStrict(request.body);
  if (!path.ok || !body.ok) return http(422);
  const { tenantId, documentId } = path.value;

  // Action được buộc cố định ở handler, không phải từ body/header.
  const action: Action = "document:update";
  const membership = await loadActiveMembership(
    identity.subjectId, tenantId
  );
  if (!membership) {
    auditAuthorizationDenied({ requestId, reason: "NO_MEMBERSHIP" });
    return http(403);
  }

  // Đọc resource thật, có tenant scope ngay tại query.
  const document = await db.documents.findFirst({
    where: { id: documentId, tenantId },
  });
  if (!document) return http(404);

  const facts: TrustedRequestContext = {
    requestId,
    identity,
    action,
    targetTenantId: tenantId,
    resource: document,
    roleAtTenant: membership.role,
  };

  let decision: Decision;
  try {
    decision = authorizeDocument(facts);
  } catch {
    auditPolicyFailure({ requestId, action, tenantId, documentId });
    return http(503); // Fail closed: không thực hiện ghi.
  }

  auditAuthorizationDecision({
    requestId, actorId: identity.subjectId,
    action, tenantId, documentId, decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Phần thực thi phải bảo vệ lại quyền và tiền điều kiện
  // khi commit để tránh TOCTOU, mass assignment và ghi sai tenant.
  return updateWithAuthorizationGuards({
    actorId: identity.subjectId,
    tenantId,
    documentId,
    title: body.value.title,
    expectedVersion: document.version,
  });
}
```

**Chú ý về ví dụ:** `parseTitlePatchStrict` chỉ chấp nhận trường tiêu đề hợp lệ và từ chối trường thừa như `role`, `acl`, `tenantId`, `ownerId`. `loadActiveMembership` phải xác minh trạng thái account/membership và role **đúng tenant**. `updateWithAuthorizationGuards` cần thực sự kiểm tra lại các bất biến tại điểm commit, không chỉ là một câu `UPDATE documents SET title=... WHERE id=...`.

Một lỗ hổng nguy hiểm là kiểm tra quyền cho D42 nhưng sau đó dùng ID khác từ body khi ghi. Hợp đồng nội bộ cần giữ **một tài nguyên mục tiêu đã được xác minh** cho cùng action từ lúc chuẩn hóa đến lúc thực thi.

## 10. Request context nên được tạo một lần và bảo vệ khỏi sửa đổi

Khi ứng dụng có nhiều middleware, có thể tạo một đối tượng `TrustedRequestContext` hoặc cấu trúc tương đương sau xác thực/tra cứu, rồi truyền nó vào service qua **một giao diện nội bộ có kiểm soát**. Các lớp downstream không nên tự ghép context mới từ JSON bên ngoài để “tiện triển khai”.

Một context tốt đáp ứng:

- **Nguồn rõ ràng:** identity từ auth middleware; action từ router; tenant/resource từ DB/PIP; thời gian từ server.
- **Scope chính xác:** role gắn tenant, grant gắn resource và action, không dùng “user là admin ở đâu đó”.
- **Độ mới được xác định:** token, membership, MFA, ACL có quy tắc TTL/thu hồi; không mặc định cache cũ luôn đúng.
- **Tính toàn vẹn trong luồng:** không cho client hoặc middleware không đáng tin sửa `subjectId`/`role` sau khi xác minh.
- **Truy vết được:** request ID, policy version và các mã lý do nội bộ liên kết với hành động thật.

Không nhất thiết “đóng băng” mọi facts đến cuối request: trạng thái tài nguyên và quyền có thể thay đổi. Với thao tác đọc nhạy cảm hoặc ghi, phải chọn cơ chế kiểm tra lại dữ liệu phù hợp để không dùng quyết định cũ trái hợp đồng thu hồi.

## 11. Request từ job nền, gRPC hoặc service khác

Không phải request nào cũng là HTTP từ browser. Worker tiêu thụ message broker cũng là **một điểm tiếp nhận lệnh** và cần nguyên tắc tương tự.

| Đường vào | Danh tính nên xác thực | Dữ liệu không tự tin |
| --- | --- | --- |
| Browser → REST | Session/token của user, CSRF khi phù hợp | Body và header tự khai, path ID |
| Mobile → REST | Token người dùng hợp lệ | Role/tenant/owner tự khai |
| API → gRPC service | Service principal qua token/mTLS và (nếu có) delegation | `X-User-ID`/metadata không chứng thực |
| Queue → background worker | Workload identity của worker + job record server | `actorId`, `tenantId`, `scope` trong message thô |
| Cron / scheduled task | Service identity và policy vận hành | “Job nội bộ” không đồng nghĩa quyền global admin |
| Webhook đối tác | Bằng chứng nguồn webhook phù hợp (signature/secret/mTLS...) | Chỉ IP, event body hoặc ID bên ngoài |

Với tác vụ **thay mặt người dùng** (on-behalf-of), service phải phân biệt **người khởi tạo** với **service đang thực thi**, kiểm tra scope/delegation, tenant và thời hạn của job. Không lấy đặc quyền của worker để tự động vượt phạm vi người dùng. Nếu quyền người dùng bị thu hồi trong khi job đang chờ, cần quy định và áp dụng thời điểm quyền còn hiệu lực.

## 12. Những lỗi phổ biến ngay khi tiếp nhận request

| Sai lầm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Cho phép request vì JWT có chữ ký hợp lệ | Authentication bị nhầm với authorization | Cần policy theo action, tenant và resource |
| Dùng `role` từ JSON body | Giả mạo admin | Nạp role từ membership đã xác minh |
| Tin `tenantId` trong URL là đúng | Truy cập xuyên tenant | So membership và resource tenant từ DB |
| Chỉ kiểm tra `document:read` ở endpoint update | Vượt quyền sửa | Action phải ánh xạ từ handler thực |
| Trả resource trước khi kiểm tra quyền | Lộ dữ liệu, BOLA/IDOR | PEP bảo vệ mọi đường đọc/ghi |
| Truyền `X-Forwarded-For` tự khai vào policy mạng | Vượt điều kiện mạng nội bộ | Chỉ tin ingress/proxy được cấu hình và xác thực |
| Body cho phép field ngoài schema | Mass assignment, đổi ACL/owner | Schema strict và danh sách trường có thể sửa |
| Không giới hạn body/timeout | Tốn tài nguyên, tấn công từ chối dịch vụ | Giới hạn kích thước và ngân sách xử lý |
| Cache `PERMIT` chỉ theo userId | Dùng quyền tài liệu A cho B hoặc action khác | Key theo subject, tenant, action, resource và phiên bản; xét TTL |
| Không phân biệt role tenant A/B | Quyền chảy xuyên tổ chức | Membership có scope tenant, mặc định deny |
| PIP lỗi nhưng code dùng giá trị mặc định admin | Fail-open | Chặn và ghi lỗi khi facts bắt buộc không tải được |
| Gateway có PEP nhưng job nền gọi thẳng DB | Đường bypass chính sách | Enforcement ở service/command dùng chung |
| Ghi trước rồi mới kiểm tra quyền | Side effect trái phép dù response `403` | Authorization trước hiệu ứng, guard khi commit |

Đặc biệt cần thận trọng với **request normalization**. Nếu gateway và backend hiểu URL, tên header, method override hoặc encoding theo hai cách khác nhau, chính sách có thể kiểm tra một action nhưng controller chạy action khác. Cấu hình parsing/routing nhất quán là một phần của bảo vệ ở biên.

## 13. Xử lý lỗi và HTTP status ngay từ đầu

Không nên dùng một mã trả lời duy nhất cho mọi lỗi. Các mã sau là cách phân loại **thường gặp**, cần điều chỉnh theo hợp đồng API:

| Điều kiện | Trạng thái phù hợp | Ghi chú |
| --- | --- | --- |
| Body/path không hợp lệ | `400` hoặc `422` | Không xử lý dữ liệu sai schema |
| Token/session thiếu hoặc không hợp lệ | `401` | Authentication chưa thành công |
| Credentials hợp lệ nhưng thiếu quyền | `403` | Không có `PERMIT` |
| Resource không tồn tại hoặc không lộ sự tồn tại ngoài scope | `404` | Giảm khả năng liệt kê tài nguyên khác tenant |
| Payload vượt kích thước cho phép | `413` | Kiểm soát ngay tại ingress |
| Rate limit vượt ngưỡng | `429` | Không thay thế authz |
| Version/resource thay đổi khi ghi | `409` hoặc `412` | Conflict, cần tải lại và đánh giá phù hợp |
| PIP/PDP/authn dependency không khả dụng | `503` hay lỗi dịch vụ thích hợp | Fail closed, không thực hiện hành động |

**Không tiết lộ thông tin nhạy cảm qua lỗi.** Client không cần biết tài liệu D42 có tồn tại ở tenant B hay tên role nội bộ nào bị thiếu. Reason chi tiết nên đưa vào audit được bảo vệ; response công khai chỉ cung cấp mức giải thích phù hợp.

**Không tự biến exception thành `PERMIT`.** Với engine trả `PERMIT`, `DENY`, `NOT_APPLICABLE` hoặc `INDETERMINATE`, PEP chỉ đi tiếp khi có **quyết định cuối `PERMIT` hợp lệ** và nghĩa vụ bắt buộc có thể thực hiện.

## 14. Request ID, audit và độ tin cậy của log

Khi tiếp nhận request, server nên tạo hoặc chuẩn hóa **request ID**, gắn vào trace để liên kết gateway, PEP, PDP, DB và worker. Header request ID client cung cấp có thể hữu ích cho tương quan nhưng **không dùng làm bằng chứng danh tính hoặc quyền**; phải giới hạn độ dài, ký tự và tránh injection vào log.

| Trường audit | Ví dụ | Dùng để làm gì |
| --- | --- | --- |
| `timestamp`, `requestId` | Thời điểm và ID tương quan | Điều tra một request qua các thành phần |
| `subjectId`, `principalType` | `user:lan`, `user` | Ai đã xác thực |
| `action` | `document:update` | Hành động nghiệp vụ được ánh xạ |
| `tenantId`, `resourceId` | `A`, `D42` | Đích được yêu cầu và đã được kiểm chứng |
| `decision`, `reason`, `policyVersion` | `DENY`, `NO_TENANT_MEMBERSHIP`, `v1` | Giải thích quyết định |
| `executionOutcome` | `blocked`, `committed`, `conflict` | Phân biệt quyết định với kết quả thực thi |
| `duration`, `sourceCategory` | Độ trễ, nguồn ingress | Quan sát sự cố hiệu năng và trust boundary |

Không lưu nguyên bearer token, session cookie, password, nội dung tài liệu/hóa đơn hoặc body đầy đủ vào log mặc định. Tránh đưa IP cá nhân và thông tin nhạy cảm vào log khi không cần; kiểm soát quyền truy cập và thời hạn lưu.

Request có thể bị từ chối trước khi xác thực: trong trường hợp đó **không suy ra actor** từ header tự khai để ghi `subjectId`; ghi trạng thái “unauthenticated” hoặc mã nguồn chưa xác thực.

## 15. Ma trận kiểm thử bước nhận request

Fixture: Lan đã xác thực, đang hoạt động, là `editor` tại tenant A, là owner D42; D42 thuộc A, `active`, `version=7`. Minh chỉ có role `viewer` tại A. D43 thuộc tenant B; mọi API sửa tài liệu yêu cầu `document:update`. Kỳ vọng bao gồm cả **quyết định** lẫn **không có side effect trái phép**.

| Ca | Request hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan `PATCH /tenants/A/documents/D42` với body `{"title":"Mới"}` | Được xét `document:update`; có thể commit nếu guard còn đúng |
| 2 | Không gửi token tới route cần xác thực | `401`; không đọc/ghi tài liệu |
| 3 | Token có chữ ký hợp lệ nhưng sai `audience` | `401`; không coi là phiên API hợp lệ |
| 4 | Token hết hạn hoặc issuer không được tin | `401`; không tạo trusted identity |
| 5 | Minh gửi PATCH D42 | `DENY`/`403`; không ghi |
| 6 | Lan chỉ có role editor ở A nhưng PATCH D43 thuộc B | Không đọc/ghi D43; `404` hoặc từ chối an toàn |
| 7 | Request chọn tenant B nhưng tài liệu D42 thuộc A | Không coi D42 thuộc B; `404`/chặn |
| 8 | Body có `role:"admin"` | Từ chối field cấm hoặc bỏ qua theo schema đã định; không nâng quyền |
| 9 | Body có `tenantId:"B", ownerId:"minh"` | Không cho sửa trường quyền/tenant; không ghi dữ liệu giả |
| 10 | Client gửi `action:"document:read"` vào PATCH | Handler vẫn đánh giá `document:update`; không bị đánh tráo |
| 11 | Body title không phải string hoặc vượt giới hạn | `400`/`422`; không thực thi |
| 12 | Body quá lớn | `413` ở ingress/backend; không đi tiếp |
| 13 | Header `X-Forwarded-For` giả IP doanh nghiệp | Không thay đổi context mạng nếu ingress không chứng thực |
| 14 | Header `X-Role: admin` trực tiếp tới backend | Không tạo principal có role admin |
| 15 | DB/PIP không nạp được membership | Không `PERMIT`; fail closed và log lỗi |
| 16 | D42 chuyển `locked` trước commit | Guard ngăn ghi trái trạng thái |
| 17 | Truy cập GraphQL/gRPC cùng action nhưng không qua REST controller | PEP của service vẫn bảo vệ |
| 18 | Cache quyền từ D42 bị dùng cho D43 | Không dùng lại `PERMIT` không đúng resource/action |
| 19 | Request ID do client gửi chứa xuống dòng/ký tự điều khiển | Từ chối/chuẩn hóa an toàn; không log injection |
| 20 | Endpoint mới chưa có policy | `DENY`/`NOT_APPLICABLE` cuối; không cho qua mặc định |

**Cách kiểm thử:**

- **Unit test parser/route:** phân tích path/body/HTTP method, header trùng, kiểu sai, kích thước, ký tự không hợp lệ; kiểm chứng server luôn ánh xạ action đúng.
- **Authentication test:** token sai chữ ký, issuer, audience, expiry, session revoke, service token sai mục đích; không sinh verified identity.
- **Authorization test:** role theo tenant, resource ID thực, ACL/owner, trạng thái, context; chính sách phải mặc định từ chối khi không có `PERMIT`.
- **Integration test API/DB:** gọi trực tiếp API với URL và body giả; kiểm tra không chỉ status code mà **DB không đổi, dữ liệu không lộ và audit đúng**.
- **Concurrency test:** đổi ACL, membership, owner, trạng thái tài liệu trong lúc request chờ; hợp đồng thu hồi và transaction guard phải được đáp ứng.
- **Các đường vào khác:** REST, GraphQL, worker, queue và API nội bộ không được có đường bỏ qua PEP.

## 16. Bài tập vận dụng

Hệ thống có hai tenant `North` và `South`. An là `editor` của North, sở hữu tài liệu N1; Bình là `admin` của South nhưng không thuộc North. N1 đang `active` và không cho public sharing.

Hãy xác định dữ kiện đáng tin cần lấy và kết quả phù hợp:

1. An gửi `PATCH /tenants/North/documents/N1`, body có `{"title":"Báo cáo"}`.
2. Bình gửi PATCH N1, body có `{"role":"admin","tenantId":"North"}`.
3. An gửi PATCH N1 nhưng đính kèm `X-User-ID: binh` và `X-Role: admin`.
4. An đổi URL thành tài liệu S5 của South, nhưng vẫn gửi token North.
5. API nhận yêu cầu tạo tài liệu trong project P1 chưa có document ID. Cần xác minh đích nào?
6. Gateway đã kiểm tra token, nhưng một worker nhận job cập nhật tài liệu gọi thẳng database mà không đánh giá quyền. Điều gì cần thay đổi?

**Đáp án tham khảo:**

| Câu | Kết quả / dữ liệu cần dùng | Lý do |
| --- | --- | --- |
| 1 | Xác thực An; nạp membership North và N1 thật; đánh giá `document:update`; có thể `PERMIT` | Đúng actor, tenant, owner, trạng thái và action |
| 2 | `DENY`; body bị từ chối hoặc loại trường cấm | Admin South không tạo quyền tại North |
| 3 | Không dùng header tự khai để thay subject/role | Identity phải được xác minh ở biên tin cậy |
| 4 | Không truy cập S5; `404`/`403` phù hợp | Token North không cấp quyền tài nguyên South |
| 5 | Nạp **project P1 và tenant**, đánh giá `document:create` trên container | Tài liệu mới chưa tồn tại để có ACL riêng |
| 6 | Thêm PEP ở service/worker và authorization cho đúng job, tenant, resource; guard khi ghi | Gateway không bảo vệ mọi đường thực thi |

## 17. Ghi nhớ

**Nhận request là lúc thiết lập ranh giới tin cậy, không phải lúc mặc định cấp quyền.** Server phải xác thực đúng actor, xác định action nghiệp vụ từ route thực, validate đầu vào, kiểm tra tenant và nạp resource/role/ACL từ nguồn đáng tin trước khi xây dựng `subject – action – resource – context` cho PDP. PEP chỉ được thực thi sau **quyết định cuối `PERMIT`**, không cho dữ liệu client tự khai như `role`, `ownerId`, `tenantId`, IP hoặc MFA vượt qua chính sách. Giới hạn request, logging, deny-by-default, kiểm thử BOLA/IDOR và bảo vệ các điều kiện khi commit là những lớp cần thiết để toàn bộ request lifecycle an toàn.
