# PEP và PDP separation

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **PEP (Policy Enforcement Point)** và **PDP (Policy Decision Point)** theo nhiệm vụ, đầu vào, đầu ra và quyền hạn.
2. Giải thích vì sao cần **tách việc ra quyết định** khỏi **việc cưỡng chế quyết định**, đồng thời hiểu đây là tách biệt **về trách nhiệm**, không nhất thiết phải triển khai thành hai microservice.
3. Thiết kế luồng yêu cầu qua PEP, PDP, **PIP** và **PAP**, với dữ liệu tin cậy về chủ thể, hành động, tài nguyên và ngữ cảnh.
4. Viết ví dụ phân quyền ở server cho RBAC/ABAC, quyền đối tượng và tenant; bảo đảm các nhánh từ chối, lỗi và thay đổi đồng thời không dẫn đến truy cập trái phép.
5. Kiểm thử riêng logic PDP và khả năng thực thi của PEP; ghi nhật ký kiểm toán đủ để giải thích quyết định và kết quả thao tác.

## 1. Hai câu hỏi khác nhau trong một yêu cầu

**Authentication (xác thực)** trả lời “ai đang yêu cầu?”. **Authorization (phân quyền)** trả lời “chủ thể đó có được làm hành động này với tài nguyên này, trong ngữ cảnh này hay không?”. Một phiên đăng nhập hợp lệ không mặc nhiên có quyền đọc, sửa, xóa hoặc xuất dữ liệu.

Trong kiến trúc phân quyền, việc trả lời câu hỏi cấp quyền được chia thành hai trách nhiệm:

- **PDP** phân tích thông tin yêu cầu và **chính sách** để đưa ra quyết định, ví dụ `PERMIT` hoặc `DENY`.
- **PEP** là điểm nằm trên đường thực thi nghiệp vụ, **chặn thao tác**, yêu cầu quyết định quyền và **cưỡng chế** kết quả trước khi dữ liệu được đọc hoặc thay đổi.

Ví dụ: Lan gọi `PATCH /tenants/A/documents/D1` để sửa một tài liệu. PEP của API xác thực Lan, nạp tài liệu D1 cùng quyền theo tenant và yêu cầu PDP đánh giá `document:update`. PDP trả `PERMIT` nếu chính sách cho phép. **Chính PEP** phải ngăn thao tác sửa nếu PDP trả `DENY`, lỗi hoặc chưa có quyết định cho phép hợp lệ.

| Khía cạnh | PEP | PDP |
| --- | --- | --- |
| Câu hỏi | **Có được cho yêu cầu đi tiếp và thực hiện các điều kiện đi kèm không?** | **Theo policy, yêu cầu này được phép hay bị từ chối?** |
| Vị trí logic | Trên đường đọc/ghi thực tế: API, service, resolver, data access | Trong hàm/thư viện policy hoặc dịch vụ đánh giá chính sách |
| Đầu vào | Request thật, actor đã xác thực, kết quả PDP và trạng thái xử lý | `subject`, `action`, `resource`, `context` và thuộc tính cần thiết |
| Đầu ra | Trả dữ liệu, thực hiện ghi hoặc từ chối (`401/403/404`...), áp dụng nghĩa vụ | Quyết định `PERMIT/DENY`, đôi khi có `NOT_APPLICABLE/INDETERMINATE`, mã lý do và nghĩa vụ |
| Quyền hạn | **Cưỡng chế** kết quả, áp dụng kiểm soát ở điểm truy cập | **Đưa ra** quyết định, không tự động làm thay nghiệp vụ |
| Kiểm thử quan trọng | Đường đi trái quyền có bị chặn thật không? | Policy có đánh giá đúng từng tổ hợp dữ kiện không? |

Nếu PDP quyết định đúng nhưng controller không gọi nó trước khi ghi DB, hệ thống vẫn có lỗ hổng. Nếu PEP luôn gọi PDP nhưng truyền `ownerId` hoặc `role` do client tự khai, quyết định có thể sai. Cần **cả hai phần đúng và kết nối đúng**.

## 2. “Separation” có ý nghĩa gì trong thiết kế?

**PEP–PDP separation** là nguyên tắc tách **đánh giá chính sách** khỏi **thực thi thao tác**. Có thể giữ chúng trong cùng tiến trình, dùng một thư viện policy, hoặc tách PDP thành dịch vụ chuyên trách. Sự tách biệt quan trọng nhất là ranh giới nhiệm vụ và hợp đồng gọi:

```text
PEP:
  xác thực và kiểm tra đầu vào
  lấy dữ liệu đáng tin về đối tượng
  gọi PDP với subject, action, resource, context
  chỉ thực hiện khi quyết định cuối cho phép
  áp dụng nghĩa vụ, ghi nhận kết quả thật

PDP:
  chọn chính sách phù hợp với action/resource
  xét role, thuộc tính, ACL/quan hệ, tenant, ngữ cảnh
  kết hợp các rule và xử lý xung đột
  trả kết quả có thể giải thích/kiểm thử
```

### Lợi ích của việc tách trách nhiệm

1. **Một chính sách, nhiều điểm gọi:** API REST, GraphQL, job nền hay batch export có thể dùng chung ngữ nghĩa quyền, giảm nguy cơ các endpoint tự viết điều kiện khác nhau.
2. **Kiểm thử độc lập:** PDP có thể kiểm thử bằng ma trận đầu vào/đầu ra; PEP có thể kiểm thử rằng mọi kết quả khác `PERMIT` đều bị chặn.
3. **Quản lý và kiểm toán dễ hơn:** Policy có tên, phiên bản và mã lý do; biết vì sao một yêu cầu bị chặn.
4. **Thay đổi nghiệp vụ có kiểm soát:** Chuyển từ RBAC đơn giản sang ABAC hoặc quyền đối tượng mà không phải sao chép logic phức tạp ở mọi controller.
5. **Đặc quyền tối thiểu:** PEP có quyền thao tác tài nguyên nhưng chỉ được thực hiện theo quyết định; PDP không cần có quyền cập nhật tài nguyên.

**Không đồng nghĩa với “chỉ cần một service policy tập trung”.** Một PDP dùng chung không giải quyết vấn đề nếu có endpoint bỏ qua PEP. Ngược lại, có thể dùng các PDP cục bộ (cùng thư viện và phiên bản policy) để giảm độ trễ nhưng vẫn đảm bảo logic nhất quán. Chọn mô hình triển khai dựa trên dữ liệu tin cậy, độ trễ, tính sẵn sàng và yêu cầu đồng bộ chính sách.

### Phân biệt PAP và PIP

PEP và PDP không hoạt động trong chân không:

| Thành phần | Tên đầy đủ | Trách nhiệm |
| --- | --- | --- |
| **PEP** | Policy Enforcement Point | Chặn request và áp dụng quyết định |
| **PDP** | Policy Decision Point | Đánh giá chính sách và kết hợp các rule |
| **PIP** | Policy Information Point | Cung cấp các thuộc tính đáng tin: tenant membership, role, ACL, owner, trạng thái tài nguyên |
| **PAP** | Policy Administration Point | Tạo, rà soát, phát hành và quản lý phiên bản policy |

Một hệ thống có thể để **PEP nạp thuộc tính từ PIP rồi gửi sang PDP**, hoặc PDP tự truy vấn PIP qua giao diện tin cậy. Cách nào cũng cần định nghĩa rõ nguồn dữ liệu, trách nhiệm cache và xử lý thuộc tính thiếu. PAP quản trị chính sách, không tự xác thực hoặc cho phép yêu cầu của người dùng.

## 3. Luồng một request khi PEP và PDP được phân tách

```mermaid
sequenceDiagram
    actor U as Client / Lan
    participant PEP as API / PEP
    participant PIP as Identity + DB / PIP
    participant PDP as Policy / PDP
    participant DB as Database
    U->>PEP: PATCH /tenants/A/documents/D1
    PEP->>PEP: Xác thực actor, chuẩn hóa action
    PEP->>PIP: Đọc membership và tài liệu đúng tenant
    PIP-->>PEP: Role, owner, status, ACL đã xác minh
    PEP->>PDP: subject, document:update, D1, context
    PDP-->>PEP: PERMIT hoặc DENY + reason, policyVersion
    alt Quyết định cuối PERMIT
        PEP->>DB: Cập nhật có ràng buộc quyền/trạng thái
        DB-->>PEP: Committed hoặc conflict
        PEP-->>U: Kết quả hợp lệ
    else DENY / lỗi / thiếu quyết định cho phép
        PEP-->>U: Từ chối theo chính sách
    end
```

Để triển khai luồng này an toàn, cần những điểm kiểm soát cụ thể:

**Bước 1 – Xác thực actor.** Chỉ dữ liệu sau kiểm chứng phiên/token mới dùng làm danh tính chủ thể. Nếu phiên không hợp lệ, PEP thường trả `401` trước khi hỏi PDP.

**Bước 2 – Xác định action nghiệp vụ.** `PATCH` là HTTP verb; policy nên xét action cụ thể như `document:update`, `document:share` hoặc `invoice:approve`. Không để client gửi `action=read` để đi vào endpoint thực sự thực hiện `update`.

**Bước 3 – Nạp tài nguyên, membership và ngữ cảnh.** `tenantId`, `resourceId` từ URL chỉ xác định tài nguyên được yêu cầu. Server phải kiểm tra chúng với DB và quyền thực của actor; các trường `role`, `isAdmin`, `ownerId` trong body không có giá trị xác nhận quyền.

**Bước 4 – PDP đánh giá.** Chính sách kết hợp vai trò theo tenant, quyền theo bản ghi, trạng thái, hành động và ràng buộc ngữ cảnh. PDP không cần biết HTTP response sẽ là gì.

**Bước 5 – PEP cưỡng chế.** Chỉ quyết định cuối `PERMIT` hợp lệ mới được đi tiếp. Nếu chính sách trả yêu cầu lọc trường hoặc audit bắt buộc, PEP phải thi hành; không hiểu nghĩa vụ bắt buộc thì chặn.

**Bước 6 – Giữ điều kiện đến thời điểm đọc/ghi.** Với cập nhật nhạy cảm, phải tính tới chuyện quyền hoặc trạng thái tài nguyên thay đổi giữa lúc đánh giá và commit. Dùng giao dịch, điều kiện cập nhật, khóa hoặc cơ chế tái kiểm tra phù hợp. Quyết định `PERMIT` trước đó **không chứng minh rằng thao tác đã commit**.

**Bước 7 – Kiểm toán.** Ghi riêng quyết định và kết quả thực thi, gồm policy version, actor, tenant, action, resource và lý do nội bộ.

## 4. Hợp đồng PEP ↔ PDP cần rõ ràng

Một hợp đồng tối thiểu cho việc kiểm tra quyền thường có cấu trúc:

```json
{
  "request": {
    "subject": { "id": "user:lan", "tenantRole": "editor" },
    "action": "document:update",
    "resource": {
      "type": "document",
      "id": "D1",
      "tenantId": "A",
      "ownerId": "user:lan",
      "status": "active"
    },
    "context": { "activeTenantId": "A" }
  }
}
```

Đây là **hình thức minh họa**. Trong API nội bộ thực tế, ID, role, owner, trạng thái và tenant cần được **server lấy và xác minh**, không lấy nguyên JSON do client gửi. Nếu PDP nhận dữ liệu từ một dịch vụ khác, cần cơ chế xác thực service-to-service và xác định bên nào chịu trách nhiệm chứng thực thuộc tính.

Phản hồi có thể là:

```json
{
  "effect": "PERMIT",
  "reason": "EDITOR_OWNS_ACTIVE_DOCUMENT",
  "policyVersion": "documents-v3",
  "obligations": ["audit_document_change"]
}
```

Một số engine trả thêm `NOT_APPLICABLE` (không rule áp dụng) và `INDETERMINATE` (không đánh giá được). PEP phải coi mọi kết quả **khác quyết định cuối `PERMIT` hợp lệ** là chưa được cấp quyền. `obligations` là khả năng mở rộng tùy giao thức; nếu một nghĩa vụ bắt buộc chưa thể thi hành thì không được cho request chạy tiếp.

### Những bất biến của hợp đồng

| Bất biến | Hậu quả nếu bỏ qua |
| --- | --- |
| PEP xác định action thực tế và resource thực tế | Client có thể đánh tráo action/ID để có quyền rộng hơn |
| PDP dùng đúng thuộc tính đã được xác minh | Role/owner/tenant giả mạo có thể dẫn đến `PERMIT` sai |
| Quyết định gắn với resource ID và tenant đang xử lý | Dùng `PERMIT` cho tài liệu A để truy cập tài liệu B |
| Không có quyết định cuối `PERMIT` thì từ chối | `NOT_APPLICABLE` hoặc lỗi hệ thống bị biến thành fail-open |
| Nghĩa vụ đi kèm được PEP áp dụng | Quyền được cấp nhưng dữ liệu trả về/ghi log không đúng chính sách |
| Có policy version và thông tin tương quan request | Khó tái dựng quyết định và phân tích thay đổi quyền |

## 5. Thí dụ chính sách RBAC + ABAC + quyền đối tượng + tenant

Một dịch vụ tài liệu nhiều tenant có các quy tắc nghiệp vụ sau:

1. Actor phải **được xác thực**, đang hoạt động và có membership hợp lệ tại tenant đang chọn.
2. Tài liệu cần truy cập thực sự thuộc tenant này; các grant liên tenant cần **policy chia sẻ riêng**, không được ngầm bỏ điều kiện.
3. `document:read` được phép nếu tài liệu mở cho tenant, actor là chủ sở hữu, được chia sẻ đích danh hoặc là `admin` của đúng tenant.
4. `document:update` chỉ được phép khi tài liệu chưa khóa, và actor là `admin` của tenant hoặc là `editor` **đồng thời là chủ sở hữu** tài liệu.
5. Action chưa khai báo, role không đủ, thiếu membership hoặc thiếu dữ liệu tin cậy đều không tạo `PERMIT`.

| Actor / vai trò tại tenant | Tài liệu | Action | Kỳ vọng |
| --- | --- | --- | --- |
| Lan, `editor` tại A, owner D1 | D1 thuộc A, `active` | `document:update` | `PERMIT` |
| Minh, `editor` tại A, không là owner D1 | D1 thuộc A, `active` | `document:update` | `DENY` |
| Hương, `viewer` tại A | D1 thuộc A, `visibility=tenant` | `document:read` | `PERMIT` |
| Hương, `viewer` tại A | D1 `private`, chưa được chia sẻ | `document:read` | `DENY` |
| Lan, `admin` tại A | D2 thuộc B | `document:read/update` | `DENY` |
| Lan, `admin` tại A | D1 thuộc A, `locked` | `document:update` | `DENY` |

Trong ví dụ này, “admin” không mặc nhiên vượt qua tất cả điều kiện: vẫn phải đúng tenant và không được sửa tài liệu đã khóa. Đây là **lựa chọn chính sách nghiệp vụ của ví dụ**, không phải tiêu chuẩn bắt buộc cho mọi sản phẩm.

## 6. Ví dụ TypeScript: PDP chỉ ra quyết định

Phần này triển khai **PDP như một hàm xác định kết quả từ facts đã xác minh**. Nó không biết về HTTP, không trả dữ liệu tài liệu và không thực hiện thao tác với DB. Vì vậy có thể kiểm thử bằng cách đưa các bộ facts vào hàm và so sánh kết quả.

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
  rolesByTenant: Record<string, Role | undefined>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "locked";
  visibility: "private" | "tenant";
  sharedWith: string[];
};

type AuthzFacts = {
  subject: Principal | null;
  action: Action;
  resource: Document;
  context: { activeTenantId: string };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents-v3";
const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function evaluateDocumentPolicy(facts: AuthzFacts): Decision {
  const { subject, action, resource, context } = facts;

  if (!subject || !subject.active) {
    return decide("DENY", "NO_ACTIVE_SUBJECT");
  }
  if (!context.activeTenantId ||
      resource.tenantId !== context.activeTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }

  const role = subject.rolesByTenant[context.activeTenantId];
  if (role !== "viewer" && role !== "editor" && role !== "admin") {
    return decide("DENY", "NO_TENANT_ROLE");
  }

  if (action === "document:read") {
    const canRead =
      role === "admin" ||
      resource.ownerId === subject.id ||
      resource.visibility === "tenant" ||
      resource.sharedWith.includes(subject.id);
    return canRead
      ? decide("PERMIT", "READ_POLICY_MATCHED")
      : decide("DENY", "READ_POLICY_NOT_MATCHED");
  }

  if (action === "document:update") {
    if (resource.status !== "active") {
      return decide("DENY", "DOCUMENT_NOT_EDITABLE");
    }
    const canEdit =
      role === "admin" ||
      (role === "editor" && resource.ownerId === subject.id);
    return canEdit
      ? decide("PERMIT", "UPDATE_POLICY_MATCHED")
      : decide("DENY", "UPDATE_POLICY_NOT_MATCHED");
  }

  // Mặc định từ chối cả khi runtime gửi action ngoài union TypeScript.
  return decide("DENY", "UNKNOWN_ACTION");
}
```

Đoạn mã giả định `AuthzFacts` đã được kiểm tra schema tại biên tin cậy: `subject.id`, role, `sharedWith`, trạng thái, visibility và tenant phải có kiểu/giá trị hợp lệ. Trong sản phẩm thật, không được chỉ dựa vào kiểm tra kiểu TypeScript để tin dữ liệu JSON. Nếu PIP không cung cấp được thuộc tính bắt buộc, PEP/PDP phải trả lỗi hoặc từ chối an toàn (**fail closed**); không được tự gán mặc định `admin`, owner hay quyền đọc.

Lưu ý khi tích hợp **RBAC/ABAC/ACL**: ví dụ dùng role (RBAC), thuộc tính trạng thái/visibility (ABAC), quan hệ owner và `sharedWith` (quyền đối tượng). Một PDP phức tạp hơn có thể đọc role bindings, group membership hoặc chính sách có phiên bản từ PAP. Việc đó không thay đổi vai trò của PEP: chỉ thực thi khi kết quả đã được cho phép.

## 7. Ví dụ TypeScript: PEP cưỡng chế ở API

Sau đây là **pseudocode endpoint** thể hiện nơi cưỡng chế quyền; các hàm xác thực, đọc dữ liệu, cập nhật có điều kiện và ghi log phụ thuộc vào dự án cụ thể.

```ts
async function updateDocumentHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  // Không tin subjectId hay action do client tự đưa trong body.
  const action: Action = "document:update";
  const tenantId = request.params.tenantId;
  const documentId = request.params.documentId;
  const patch = parseAllowedEditableFields(request.body);
  if (!patch.ok) return http(422);

  // PIP: dữ liệu từ server, bao gồm vai trò ở đúng tenant.
  const subject = await loadVerifiedPrincipal(identity.id);
  const doc = await db.documents.findFirst({
    where: { id: documentId, tenantId },
  });
  if (!doc) return http(404);

  // PDP: một lời hỏi tương ứng đúng action và đúng resource.
  let decision: Decision;
  try {
    decision = evaluateDocumentPolicy({
      subject,
      action,
      resource: doc,
      context: { activeTenantId: tenantId },
    });
  } catch (error) {
    recordPolicyFailure(error);
    return http(503); // Không thực thi thao tác khi policy lỗi.
  }

  auditAuthorizationDecision({
    requestId: request.id,
    subjectId: identity.id,
    action,
    tenantId,
    resourceId: documentId,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Khi ghi: bảo vệ lại các tiền điều kiện, quyền và trạng thái
  // bằng giao dịch / điều kiện cập nhật tùy DB và hợp đồng thu hồi.
  return updateDocumentWithRevalidatedGuards({
    subjectId: identity.id, tenantId, documentId, patch: patch.value,
  });
}
```

**Đây là pseudocode định hướng thiết kế**, không phải endpoint chạy độc lập. Hàm `updateDocumentWithRevalidatedGuards` phải bảo vệ các điều kiện còn hiệu lực tại thời điểm commit; ví dụ dùng transaction nạp lại vai trò/owner/trạng thái cùng conditional update hoặc version check. Nếu chỉ đọc dữ kiện rồi cập nhật ở thời điểm sau mà không bảo vệ điều kiện, có nguy cơ **TOCTOU** (time of check to time of use).

Không đưa các trường bảo mật như `tenantId`, `ownerId`, `createdBy`, `role` hoặc `acl` vào danh sách trường có thể sửa chỉ vì chúng xuất hiện trong body (**mass assignment**). Cần một action/quy trình có kiểm tra quyền riêng khi thay đổi chủ sở hữu hoặc chia sẻ.

### Cách PEP xử lý các kết quả

| Kết quả đánh giá | Hành vi của PEP |
| --- | --- |
| Quyết định cuối `PERMIT` | Thực thi khi các nghĩa vụ và tiền điều kiện còn hợp lệ |
| `DENY` | Chặn; trả `403` hoặc `404` theo chính sách tiết lộ thông tin |
| `NOT_APPLICABLE` (không rule khớp) | Chặn: không có quyền được cấp |
| `INDETERMINATE` (không đánh giá được) | Không thực thi; ghi lỗi và trả mã phù hợp, không fail-open |
| PDP không phản hồi/timeout | Không thực thi; xử lý timeout, log/cảnh báo và mã lỗi dịch vụ thích hợp |
| Chưa xác thực hợp lệ | Trả `401` từ bước xác thực, không xem là `PERMIT` |

PEP không được viết theo cách “chỉ từ chối khi `effect === DENY`”; logic đó sẽ vô tình cho qua `NOT_APPLICABLE` và lỗi. Hợp đồng an toàn ở biên thực thi là **chỉ cho phép khi nhận được quyết định cuối `PERMIT`** đã được xác thực và kiểm tra.

## 8. Quyết định đặt PEP/PDP ở đâu?

Sự phân tách không buộc tất cả chức năng chạy trên các máy khác nhau. Có thể chọn các mô hình sau:

| Mô hình | Ví dụ triển khai | Phù hợp khi | Cần chú ý |
| --- | --- | --- | --- |
| **Trong cùng ứng dụng** | PEP gọi hàm/thư viện PDP ở service layer | Hệ thống gọn, cần độ trễ thấp | Tránh copy policy vào nhiều controller; đảm bảo mọi đường truy cập đều gọi |
| **PDP là dịch vụ dùng chung** | API PEP gọi Policy Service qua RPC | Nhiều dịch vụ cần dùng chung chính sách | Xác thực service, timeout, tính sẵn sàng, version policy, bảo vệ dữ liệu thuộc tính |
| **PDP nhúng ở mỗi service (sidecar/SDK)** | Mỗi PEP gọi engine gần nó, policy được phân phối tập trung | Nhiều điểm thực thi, cần giảm vòng gọi mạng | Đồng bộ phiên bản policy, cache/invalidation và cách thu hồi quyền |
| **PEP ở nhiều lớp** | Gateway kiểm tra quyền thô, service kiểm tra quyền đối tượng, DB dùng RLS bổ sung | Hệ thống đa tenant, nhiều đường vào dữ liệu | Định nghĩa trách nhiệm không chồng chéo mơ hồ; service vẫn kiểm tra quyền nghiệp vụ |

**Gateway thường thiếu thông tin về đối tượng.** Nó có thể xác thực token và kiểm tra phạm vi thô, nhưng khó biết tài liệu D1 thuộc tenant nào, ai là owner, có khóa hay không. Vì vậy **PEP trong service hoặc lớp dữ liệu** phải kiểm tra quyền cấp đối tượng trước khi đọc/ghi.

**PDP dùng chung không nhất thiết là nguồn sự thật cho tất cả thuộc tính.** Role/membership có thể nằm trong kho danh tính, resource status ở DB nghiệp vụ, ACL ở dịch vụ quyền. Hệ thống cần nguồn dữ liệu rõ và cơ chế đảm bảo độ mới. Việc **lấy role từ JWT đã hết hiệu lực về mặt nghiệp vụ** có thể tạo `PERMIT` sai dù chữ ký JWT còn hợp lệ.

## 9. Lỗi khi tách PEP/PDP và cách phòng ngừa

### 9.1. Bỏ sót PEP trên một đường truy cập

API thường kiểm tra quyền ở controller HTTP, nhưng một job export, GraphQL resolver hoặc API nội bộ lại gọi thẳng repository. Hệ thống sẽ có một đường đi vòng qua chính sách. Cần đặt điểm cưỡng chế ở nơi **mọi đường gọi tới hành động nhạy cảm đều phải đi qua**, ví dụ service method dùng chung, đồng thời kiểm soát truy vấn và tác vụ nền.

### 9.2. PDP nhận dữ liệu client không đáng tin

Ví dụ body chứa `role:"admin"` và `tenantId:"A"`. Nếu PEP đưa nguyên body vào PDP, rule dựa trên role có thể ra quyết định sai. Phải xác thực actor và tra cứu role, membership, owner/ACL từ nguồn được server quản lý.

### 9.3. Một quyết định được tái sử dụng sai phạm vi

Cache `PERMIT` cho `user:lan, document:read, D1` không được áp dụng cho `document:update` hoặc D2. Cache key cần phản ánh các yếu tố quyết định: subject, tenant, action, resource, phiên bản policy và các thuộc tính thay đổi có ảnh hưởng. Với quyền nhạy cảm, có thể cần không cache hoặc tái xác nhận khi thu hồi quyền.

### 9.4. Dữ liệu thay đổi giữa lúc hỏi PDP và lúc thực thi

Sau khi PDP cho phép, tài liệu có thể bị khóa hoặc quyền của Lan bị thu hồi. Giao dịch/điều kiện cập nhật phải duy trì hoặc tái xác nhận các tiền đề quan trọng. Với tác vụ bất đồng bộ, cần xác định rõ quyền áp dụng tại lúc đặt job hay lúc thực thi, tránh sử dụng đặc quyền rộng của service account để vượt quyền của actor (**confused deputy**).

### 9.5. PDP không sẵn sàng hoặc lỗi kết hợp policy

Nếu PDP timeout, PIP lỗi hoặc policy mới không hợp lệ, PEP không được “tạm cho qua”. Thiết kế timeout, mã lỗi dịch vụ, giám sát và fallback an toàn. Nếu dùng phiên bản policy dự phòng đã được xác thực, phải bảo đảm tính hợp lệ và yêu cầu thu hồi quyền trước khi dùng.

### 9.6. Chính sách cho phép nhưng nghĩa vụ không được thực thi

Một hệ thống có thể trả `PERMIT` kèm nghĩa vụ “audit”, “che trường dữ liệu”, “yêu cầu phê duyệt thứ hai”. PEP phải hiểu hợp đồng nghĩa vụ và chặn nếu không thể thực thi nghĩa vụ bắt buộc. Không nên coi trường `obligations` chỉ là metadata trang trí.

## 10. Kiểm toán quyết định và kết quả thực thi

Sự phân tách khiến việc **liên kết log PDP với log PEP** đặc biệt quan trọng. PDP biết rule nào khớp; PEP biết thao tác thực sự có hoàn tất hay không. Hai điều đó không tương đương.

| Trường log | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `timestamp`, `requestId` / `decisionId` | ID tương quan | Ghép một quyết định với request và thao tác |
| `actorId`, `tenantId` | `user:lan`, `A` | Biết ai yêu cầu, trong phạm vi nào |
| `action`, `resourceType`, `resourceId` | `document:update`, `document`, `D1` | Biết đối tượng và hành động |
| `effect`, `reason`, `policyVersion` | `DENY`, `DOCUMENT_NOT_EDITABLE`, `documents-v3` | Giải thích vì sao chính sách ra kết quả |
| `obligationsApplied` | `audit_document_change` | Chứng minh yêu cầu kèm theo đã thực thi |
| `executionOutcome` | `blocked`, `committed`, `conflict`, `failed` | Phân biệt quyền được cấp và kết quả giao dịch |

Tránh ghi raw access token, mật khẩu, nội dung tài liệu và dữ liệu nhạy cảm không cần thiết. Mã lý do nội bộ có thể chứa thông tin về nhóm, owner hoặc tenant khác; PEP nên trả thông báo ra client theo chính sách tiết lộ thông tin, đồng thời giới hạn quyền đọc log và thời hạn lưu.

Giám sát các dấu hiệu như tỷ lệ `DENY` tăng đột biến, PDP không phản hồi, sự khác biệt phiên bản policy giữa các service, hoặc một endpoint mới phát sinh nhiều `NOT_APPLICABLE`. Các dấu hiệu này giúp phát hiện lỗi triển khai hoặc khoảng trống policy trước khi gây sự cố rộng hơn.

## 11. Kiểm thử PEP/PDP separation có hệ thống

Hãy kiểm thử cả **quyết định đúng** lẫn **việc cưỡng chế có hiệu lực**. Với policy ở mục 5, có thể bắt đầu bằng ma trận:

| Ca | Subject / tài nguyên / hành động | Kết quả PDP mong đợi | Hành vi PEP mong đợi |
| --- | --- | --- | --- |
| 1 | Lan `editor` A, owner D1 active, `update` | `PERMIT` | Cập nhật hợp lệ nếu điều kiện giữ tới commit |
| 2 | Minh `editor` A, không owner D1, `update` | `DENY` | `403`, DB không thay đổi |
| 3 | `viewer` A, D1 private, không share, `read` | `DENY` | Không trả dữ liệu D1 |
| 4 | `viewer` A, D1 tenant-visible, `read` | `PERMIT` | Chỉ trả các trường được phép |
| 5 | `admin` A truy cập D2 thuộc B | `DENY` | Không truy cập chéo tenant; có thể `404` |
| 6 | `admin` A sửa D1 locked | `DENY` | Không ghi |
| 7 | Đổi ID D1 sang tài liệu khác cùng tenant, không có quyền | `DENY` | Không đọc/ghi đối tượng khác (**BOLA/IDOR**) |
| 8 | `document:delete` chưa có policy | `DENY` / `NOT_APPLICABLE` cuối cùng | Không xóa |
| 9 | PDP trả `INDETERMINATE` hoặc timeout | Không có `PERMIT` hợp lệ | PEP fail closed, không ghi |
| 10 | PEP nhận `PERMIT` có obligation bắt buộc không hỗ trợ | `PERMIT` kèm obligation | Chặn hoặc không hoàn tất cho tới khi thi hành được |
| 11 | Role bị thu hồi giữa đánh giá và commit | Quyết định cũ có thể đã `PERMIT` | Giao dịch đáp ứng hợp đồng thu hồi quyền |
| 12 | Client gửi `role=admin` hoặc `ownerId=Lan` trong body | Dữ kiện client không được dùng để cấp quyền | Không nâng quyền; từ chối trường không hợp lệ |
| 13 | Job nền gọi thẳng thao tác cập nhật không đi qua HTTP controller | PDP phải được hỏi qua PEP phù hợp | Không có đường bỏ qua chính sách |

**Ba lớp kiểm thử cần phân biệt:**

1. **Unit test PDP:** Truyền facts đáng tin, kiểm tra kết quả theo role, tenant, owner, trạng thái, action và những tổ hợp `PERMIT/DENY`. Không phụ thuộc HTTP, DB hoặc UI.
2. **Contract test PEP–PDP:** Giả lập PDP trả `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, timeout và obligations; kiểm tra PEP gọi đúng action/resource, chỉ cho phép khi đủ điều kiện và ghi đúng kết quả.
3. **Integration/end-to-end test:** Gọi API và kiểm tra DB/trường dữ liệu; đổi ID, tenant, body, đường export/import hoặc worker; chứng minh không thể đi vòng qua PEP. Thêm thử nghiệm thu hồi quyền và race condition.

Kiểm thử chỉ ở giao diện (ví dụ ẩn nút “Sửa”) là chưa đủ: client vẫn có thể gửi request HTTP trực tiếp. Đồng thời, unit test của PDP trả đúng `DENY` **không chứng minh** API thực sự chặn nếu PEP không được gọi. Test phải xác minh cả hai.

## 12. Bài tập vận dụng

Một dịch vụ lưu tài liệu trong hai tenant `North` và `South`, có PDP đánh giá quyền `document:update`. An là `editor` của `North` và sở hữu tài liệu `N-1` đang `active`. Bình là `admin` của `South`. Dịch vụ còn có endpoint GraphQL và job nền cập nhật tài liệu.

Hãy trả lời các tình huống sau:

1. PEP của REST API gọi PDP với đúng subject, action `document:update` và `N-1`; PDP trả `PERMIT`. PEP cần làm gì tiếp?
2. Bình gọi sửa `N-1` bằng vai trò admin của `South`. PDP trả `DENY`; PEP nên xử lý ra sao?
3. REST API có PEP, nhưng GraphQL resolver cập nhật trực tiếp DB. Chỗ nào cần sửa?
4. PDP không phản hồi trong thời gian chờ; API đang xử lý một yêu cầu update.
5. PDP cho `PERMIT`, nhưng trước khi ghi `N-1` bị chuyển sang `locked`.
6. Một policy mới trả `PERMIT` kèm nghĩa vụ ghi audit bắt buộc; PEP không hỗ trợ nghĩa vụ đó.

**Đáp án tham khảo:**

| Câu | Hành vi đúng | Giải thích |
| --- | --- | --- |
| 1 | Thực hiện kiểm tra/ghi có bảo vệ ở server và ghi audit | `PERMIT` mới là quyết định, cần PEP cưỡng chế và DB kiểm tra tiền đề |
| 2 | Chặn (`403/404` theo chính sách), không ghi | Role ở tenant South không mở quyền tại North |
| 3 | Đặt enforcement tại service/command dùng chung hoặc PEP thích hợp cho mọi đường gọi | Không cho GraphQL/worker đi vòng qua policy |
| 4 | Không thực hiện update; trả lỗi an toàn và ghi cảnh báo | Fail closed khi không có quyết định cuối `PERMIT` |
| 5 | Ngăn update khi trạng thái khóa có hiệu lực tại commit | Chống TOCTOU bằng transaction/điều kiện ghi phù hợp |
| 6 | Không cho thao tác hoàn tất khi chưa đáp ứng nghĩa vụ bắt buộc | `PERMIT` không miễn yêu cầu PEP thực hiện obligations |

## 13. Ghi nhớ

**PDP quyết định, PEP cưỡng chế.** Đây là sự phân tách **trách nhiệm** giữa việc đánh giá chính sách và việc cho request đi qua điểm bảo vệ thực tế. PDP cần dữ liệu đáng tin về **subject – action – resource – context** do PIP cung cấp; PAP quản lý policy có phiên bản. PEP phải hiện diện trên **mọi đường truy cập nhạy cảm**, chỉ thực thi khi nhận được **quyết định cuối `PERMIT`**, áp dụng đầy đủ nghĩa vụ, bảo vệ điều kiện đọc/ghi tới thời điểm thực thi và ghi nhật ký. Khi cả logic PDP và enforcement của PEP đều được kiểm thử với RBAC, ABAC, quyền cấp đối tượng và tenant, các lỗi cấp quyền ngang hàng, vượt quyền hoặc xuyên tenant mới được ngăn chặn một cách có hệ thống.
