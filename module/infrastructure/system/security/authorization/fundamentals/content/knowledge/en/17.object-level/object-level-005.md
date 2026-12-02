# Object ID do client gửi

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao **Object ID do client gửi chỉ là dữ liệu chọn tài nguyên**, không phải bằng chứng sở hữu hay quyền truy cập.
2. Nhận biết **Broken Object Level Authorization (BOLA/IDOR)** ở URL, query, body, GraphQL, gRPC, job, thao tác hàng loạt và liên kết giữa nhiều đối tượng.
3. Chuẩn hóa Object ID tại ranh giới request; nạp **đúng tài nguyên, đúng tenant** rồi kiểm tra **subject – action – resource – context** ở server.
4. Kết hợp **RBAC, ABAC, quyền cấp đối tượng (owner/ACL) và tenant**, tránh giả mạo ID, owner, role hoặc trạng thái để vượt quyền.
5. Triển khai PEP/PDP, truy vấn SQL an toàn, kiểm soát TOCTOU khi ghi, audit và ma trận kiểm thử bảo đảm không đọc/sửa/xóa nhầm đối tượng.

## 1. Object ID là gì và vì sao client được gửi nó?

Trong ứng dụng nhiều tài nguyên, client phải chỉ ra đối tượng muốn xử lý. Ví dụ:

```http
GET /tenants/North/documents/D42 HTTP/1.1
Authorization: Bearer <token>
```

`D42` là **Object ID** (định danh đối tượng) được client chọn. Đây là một **đầu vào của yêu cầu**, giống như `tenantId=North` hoặc action tương ứng với endpoint. Nó **không chứng minh**:

- Tài liệu D42 thực sự tồn tại.
- D42 thuộc tenant North.
- Người gửi là chủ sở hữu D42.
- Người gửi có quyền `document:read`, `document:update` hoặc `document:delete` trên D42.
- Quyền đã được kiểm tra tại thời điểm thao tác thực tế.

Định danh có thể là số tăng dần, UUID, ULID, chuỗi opaque hoặc một khóa tổng hợp. **Dễ đoán hay khó đoán không thay thế kiểm tra quyền.** UUID ngẫu nhiên làm việc đoán ID khó hơn, nhưng một ID có thể bị lộ qua liên kết, log, clipboard, email, browser history hoặc đối tác có quyền truy cập khác.

**Nguyên tắc:** Client được **chỉ định tài nguyên muốn yêu cầu**; chỉ **server và policy có thẩm quyền** mới quyết định có được đọc/ghi tài nguyên đó hay không.

## 2. BOLA/IDOR xảy ra khi nào?

**Broken Object Level Authorization (BOLA)** xảy ra khi server chấp nhận định danh một đối tượng nhưng không kiểm tra đúng quyền của caller đối với **đối tượng cụ thể** ấy. **Insecure Direct Object Reference (IDOR)** là cách gọi phổ biến cho việc dùng tham chiếu đối tượng do người dùng điều khiển nhưng thiếu kiểm soát truy cập tương ứng.

Ví dụ Lan có quyền xem tài liệu D42, còn D43 là tài liệu private do Minh sở hữu:

```text
Request hợp lệ:
  GET /tenants/North/documents/D42

Request bị thử thay ID:
  GET /tenants/North/documents/D43

Backend có lỗi:
  authenticate(user)
  document = db.getById(request.documentId)
  return document  // Thiếu kiểm tra Lan được xem D43?
```

Lan đã đăng nhập hợp lệ nhưng **không có nghĩa** được xem D43. Nếu API trả D43, đó là BOLA/IDOR dù cả hai tài liệu thuộc cùng tenant và dù D43 dùng UUID khó đoán.

### Phân biệt với lỗi quyền chức năng

| Lỗi | Câu hỏi bị bỏ sót | Ví dụ |
| --- | --- | --- |
| **BOLA/IDOR** | Actor có quyền với **đúng đối tượng** này không? | Viewer truy cập D43 thay vì D42 |
| **Broken Function Level Authorization (BFLA)** | Actor có được gọi **chức năng/action** này không? | Viewer gọi endpoint admin xóa tài liệu |
| **Mass assignment** | Client có thể ghi các trường không được phép sửa không? | PATCH D42 với `ownerId`, `tenantId`, `acl` |
| **Injection** | ID có bị ghép vào truy vấn/câu lệnh không an toàn không? | Nối chuỗi SQL từ `documentId` |

Các lỗi có thể xuất hiện **cùng nhau**. Một endpoint PATCH có thể bị BFLA do không kiểm tra action, BOLA do không kiểm tra ACL của D43 và mass assignment do cho client đổi owner. Phải phòng vệ riêng từng lớp.

## 3. Object ID đi vào hệ thống ở nhiều vị trí

Không chỉ URL path mới mang ID. Bất kỳ trường nào chọn tài nguyên cũng là đầu vào có thể bị sửa:

| Đường vào | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| **Path** | `/documents/D42` | Tài liệu D42 thuộc tenant và actor có quyền với D42 |
| **Query** | `?documentId=D42`, `?ownerId=U7` | ID làm bộ lọc không được vượt visibility của caller |
| **Body** | `{"documentId":"D42"}` | Dùng cùng quy trình kiểm tra quyền như path |
| **Nested path** | `/projects/P1/documents/D42` | Xác minh D42 thực sự thuộc P1 và tenant đang yêu cầu |
| **Related IDs** | `{"sourceId":"D42","destinationFolderId":"F9"}` | Kiểm tra riêng quyền đọc/di chuyển cả nguồn và đích |
| **GraphQL** | `document(id:"D42")` | Resolver phải cưỡng chế trên object; không chỉ ở gateway |
| **gRPC** | `GetDocumentRequest{id:"D42"}` | Service xác thực principal và áp policy theo tài nguyên |
| **Batch** | `{"ids":["D42","D43"]}` | Kiểm tra quyền **từng phần tử**, không lấy quyền D42 áp cho D43 |
| **Message queue/job** | `{"documentId":"D42","tenantId":"North"}` | Xác minh job record, người khởi tạo, scope và service identity |
| **Tên file/storage key** | `tenant/North/D42.pdf` | Không tự coi tên file/key là quyền truy cập |

Trong hệ thống thực, **Object ID xuất hiện ở đâu thì tại đó phải xem nó là selector chưa tin cậy** cho đến khi được liên kết với tài nguyên và policy thực tế.

## 4. Request lifecycle: từ ID tự khai đến tài nguyên được kiểm chứng

```mermaid
flowchart TD
    A[Client gửi action + tenant + object ID] --> B[PEP xác thực principal]
    B --> C{Identity hợp lệ?}
    C -->|Không| X[401, không thực thi]
    C -->|Có| D[Parse ID / validate input và ánh xạ action phía server]
    D --> E[Tra cứu tài nguyên theo ID + tenant được chọn]
    E --> F{Resource tồn tại trong scope?}
    F -->|Không| Y[404 hoặc từ chối an toàn]
    F -->|Có| G[Nạp role/membership, owner, ACL, trạng thái]
    G --> H[PDP đánh giá subject-action-resource-context]
    H --> I{Quyết định cuối PERMIT?}
    I -->|Không| Z[403/404, audit, không đọc/ghi trái quyền]
    I -->|Có| J[PEP thực thi với điều kiện nhất quán]
    J --> K[Kiểm tra phiên bản, tenant, ACL/role khi cần]
    K --> L[Trả kết quả và audit outcome]
```

Thứ tự có thể khác nhau tùy hệ thống: kiểm tra rate limit hoặc cú pháp có thể diễn ra trước authentication; membership có thể được nạp trước resource. Điều **không được thay đổi** là **không có dữ liệu/side effect được bảo vệ nào được trả hoặc ghi khi chưa có quyết định cho phép hợp lệ**.

**Phân vai:**

- **PEP (Policy Enforcement Point):** cưỡng chế việc không đọc/ghi trước `PERMIT`, bảo vệ mọi đường thực thi.
- **PDP (Policy Decision Point):** tính `PERMIT`/`DENY` theo policy và facts đã xác minh.
- **PIP (Policy Information Point):** cung cấp dữ liệu membership, ACL, chủ sở hữu, trạng thái và các thuộc tính có thẩm quyền.
- **PAP (Policy Administration Point):** quản trị policy, grant, phiên bản và quy tắc quyền.

Phân quyền không phải chỉ là một middleware `isAuthenticated`. Middleware có thể biết user là ai nhưng chưa biết **D42 thuộc ai và ở tenant nào**.

## 5. Validate ID không đồng nghĩa authorize ID

Kiểm tra ID đầu vào vẫn quan trọng để tránh lỗi parsing, truy vấn tốn kém và nhầm đối tượng:

1. **Kiểu và định dạng:** ID phải đúng schema (string, độ dài, ký tự, cú pháp UUID/ULID hoặc định dạng có trong hợp đồng).
2. **Canonicalization:** Chuẩn hóa bằng một quy ước duy nhất; tránh để gateway, router và DB hiểu khác nhau.
3. **Chỉ một nguồn chọn đối tượng:** Nếu route dùng `:documentId`, không tự ghi bằng `body.documentId` khác; nếu API cho phép nhiều ID, phải có semantics rõ ràng và đối chiếu.
4. **Không tự ghép truy vấn:** Sử dụng prepared/parameterized query để tránh injection.
5. **Không suy quyền từ kiểu ID:** ID hợp lệ hoặc UUID đủ dài vẫn không cấp quyền.

Ví dụ:

```ts
// Parser ví dụ cho định dạng ID nghiệp vụ D42, D123...
// Mỗi hệ thống cần sử dụng schema thực tế do mình công bố.
function parseDocumentId(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  if (!/^D[1-9][0-9]{0,11}$/.test(raw)) return null;
  return raw;
}

parseDocumentId("D42");   // "D42"
parseDocumentId("D43");   // "D43" - hợp lệ cú pháp, chưa có quyền
parseDocumentId("D42;DROP TABLE documents"); // null
```

Ví dụ trên **chỉ validate cú pháp**. Không có kiểm tra owner, role, tenant hoặc ACL. Với UUID/ULID thật, cần bộ parse tương ứng và quy tắc xử lý chữ hoa/chữ thường. Không dùng thao tác trim/normalize bừa bãi khiến hai định danh khác nhau bị hiểu thành một.

## 6. Tenant scope: chỉ ID là chưa đủ

Trong hệ thống đa tenant, ID có thể **chỉ duy nhất trong một tenant**, hoặc là duy nhất toàn cục nhưng vẫn có tenant sở hữu. Cả hai trường hợp đều cần ràng buộc quyền theo tenant.

Giả sử:

```text
North: document D42 -> owner Lan
South: document D42 -> owner Hòa
```

Nếu backend chỉ chạy `SELECT * FROM documents WHERE id='D42'`, có thể lấy nhầm bản ghi, hoặc một user North đổi tenant trong URL để truy cập đối tượng South.

Truy vấn an toàn hơn:

```sql
-- Object ID và tenant ID là tham số đã qua validate, không ghép chuỗi.
SELECT id, tenant_id, project_id, owner_id, status, version
FROM documents
WHERE id = :requested_document_id
  AND tenant_id = :requested_tenant_id;
```

**Nhưng tenant-filtered query chưa đủ**: tất cả user trong North không mặc nhiên được sửa tài liệu private của Lan. Sau khi lấy bản ghi thật, vẫn phải đánh giá owner/ACL, action, role và trạng thái.

Trong hệ thống cần tenant isolation mạnh, nên cân nhắc **composite key, khóa ngoại có tenant, row-level security (RLS) khi phù hợp, query filter và test xuyên tenant** như các lớp bảo vệ bổ sung. RLS chỉ hữu ích khi được cấu hình chính xác, DB role của ứng dụng không bỏ qua chính sách, và context tenant/actor được thiết lập từ nguồn server đáng tin.

## 7. Quyền cấp đối tượng: owner, ACL, role và trạng thái

Một policy minh họa cho tài liệu:

- `document:read`: Actor active, thuộc tenant của tài liệu, có role `viewer`/`editor`; tài liệu active; actor là owner, có ACL `read`/`edit` hoặc tài liệu có `visibility=tenant`.
- `document:update`: Actor active, thuộc tenant, có role `editor`; tài liệu active; actor là owner hoặc có ACL `edit`.
- `document:share`: Actor active, thuộc tenant, có role `editor`; tài liệu active; **chỉ owner** có quyền thay đổi ACL theo policy ví dụ.

Policy có thể khác ở ứng dụng khác. Ví dụ một tenant admin có thể được cấp quyền khôi phục khẩn cấp qua chính sách riêng, nhưng **không tự xem admin là phép bỏ qua mọi ACL**.

| Actor / tài liệu | Action | Vì sao |
| --- | --- | --- |
| Lan là owner D42, editor tại North | `document:update` D42 | Có thể `PERMIT` nếu D42 active |
| Minh là viewer, được chia sẻ D42 với ACL `read` | `document:read` D42 | Có thể `PERMIT` |
| Minh chỉ có ACL `read` | `document:update` D42 | `DENY` vì role và ACL không cho sửa |
| Lan là editor tại North, không sở hữu và không có ACL với D43 | `document:update` D43 | `DENY` dù cùng tenant |
| Hòa là editor tại South, D42 thuộc North | `document:read` D42 | `DENY` dù biết ID |
| Lan là owner D42 nhưng tài liệu `locked` | `document:update` D42 | `DENY` theo điều kiện trạng thái |

**Các lớp quyền giao nhau**: role quyết định loại action có thể làm; owner/ACL quyết định đối tượng; tenant giới hạn tổ chức; ABAC có thể bổ sung trạng thái, phân loại, thời điểm, MFA hoặc device posture. Không điều kiện đơn lẻ nào thay thế những điều kiện bắt buộc còn lại.

## 8. ID trong đường dẫn lồng nhau: xác minh quan hệ cha–con

Route `/tenants/North/projects/P1/documents/D42` chứa **hai định danh đối tượng** là P1 và D42. Không đủ nếu chỉ kiểm tra:

- Caller có quyền truy cập project P1; và
- D42 tồn tại đâu đó trong North.

Server còn phải xác minh **D42 thuộc chính P1**. Nếu chỉ kiểm tra quyền trên P1 rồi truy vấn D42 bằng ID độc lập, kẻ tấn công có thể thay `D42` bằng tài liệu khác không thuộc P1.

```sql
SELECT d.id, d.tenant_id, d.project_id, d.owner_id,
       d.status, d.version
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.project_id = :project_id;
```

Một truy vấn có cả tenant, parent và child ID giúp tránh nhầm liên kết. Sau đó cần kiểm tra quyền actor trên D42 và, nếu chính sách yêu cầu, **quyền trên project P1** (ví dụ `project:read` để nhìn thấy tài liệu).

**Lưu ý:** Không dùng `projectId` do client khai trong body để thay thế quan hệ `document.projectId` lấy từ DB. Nếu có thao tác chuyển project, phải đánh giá quyền trên **nguồn và đích** theo quy tắc nghiệp vụ.

## 9. Nhiều Object ID trong một lệnh: kiểm tra cả hai đầu

Lệnh di chuyển tài liệu:

```json
{
  "documentId": "D42",
  "destinationFolderId": "F9"
}
```

Đây là **hai selector độc lập**. Policy cần ít nhất:

1. Actor có quyền **đọc/di chuyển** tài liệu D42 trong tenant nguồn.
2. Actor có quyền **tạo/thêm tài liệu** vào thư mục F9 của tenant đích được cho phép.
3. Tài liệu và thư mục thuộc phạm vi hợp lệ; việc chuyển **xuyên tenant** có thể bị cấm hoàn toàn hoặc cần workflow riêng.
4. Quan hệ đích, trạng thái khóa, phân loại và các ràng buộc dữ liệu phải hợp lệ.
5. Khi commit, server bảo vệ lại tenant, phiên bản và ràng buộc trên **cả tài liệu lẫn thư mục**.

**Không được** kiểm tra quyền ở D42 rồi tin mọi `destinationFolderId`. Tương tự với thao tác `assignOwner`, `linkInvoice`, `copyDocument`, `attachFile` hay `shareWithUserId`: mỗi ID tham chiếu thêm một đối tượng cần được kiểm chứng về **tồn tại, scope và quyền thao tác tương ứng**.

Một vài ID còn có thể dẫn tới việc hệ thống truy xuất URL hoặc storage key. Cần phân biệt kiểm tra **authorization đối tượng** với phòng vệ **SSRF/path traversal/injection** ở đường xử lý liên quan: không vấn đề nào tự giải quyết vấn đề kia.

## 10. Mẫu TypeScript: mô hình hóa facts để PDP đánh giá

Giả sử tài liệu D42 thuộc một tenant, có owner, danh sách ACL và trạng thái. Hệ thống định nghĩa action `document:read`, `document:update`, `document:share` theo policy ở mục 7.

### 10.1. Types và dữ kiện do server xác minh

```ts
type Action = "document:read" | "document:update" | "document:share";
type Role = "viewer" | "editor";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};

type ObjectGrant = {
  principalId: string;
  permission: "read" | "edit";
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  acl: ObjectGrant[];
  status: "active" | "locked" | "archived";
  version: number;
};

type TrustedContext = {
  verifiedPrincipalId: string;
  requestedTenantId: string;
  nowMs: number;
};

type AuthorizationFacts = {
  principal: Principal | null;
  membership: Membership | null;
  action: string;
  document: Document | null;
  context: TrustedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-object-policy-v1";

const decision = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

const validAclPermission = (v: unknown): v is "read" | "edit" =>
  v === "read" || v === "edit";
```

Các type trên chỉ mô tả **hợp đồng nội bộ**. `context.verifiedPrincipalId` phải được lấy từ session/token hợp lệ; `Membership` từ kho quyền; `Document` và ACL từ DB. Không được để client tự dựng `AuthorizationFacts` rồi gửi thẳng tới PDP. TypeScript **không** tự kiểm tra dữ liệu JSON ở runtime.

### 10.2. PDP chỉ cấp quyền cho action và đối tượng được chỉ định

```ts
function authorizeDocument(f: AuthorizationFacts): Decision {
  const { principal, membership, action, document: d, context: c } = f;
  if (action !== "document:read" &&
      action !== "document:update" &&
      action !== "document:share") {
    return decision("DENY", "UNKNOWN_ACTION");
  }
  if (!principal || principal.active !== true ||
      typeof principal.id !== "string" || !principal.id ||
      !c || c.verifiedPrincipalId !== principal.id ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decision("DENY", "UNVERIFIED_SUBJECT_OR_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== principal.id ||
      membership.tenantId !== c.requestedTenantId ||
      (membership.role !== "viewer" && membership.role !== "editor") ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= c.nowMs) {
    return decision("DENY", "NO_VALID_TENANT_MEMBERSHIP");
  }
  if (!d || typeof d.id !== "string" || !d.id ||
      d.tenantId !== c.requestedTenantId ||
      typeof d.ownerId !== "string" || !d.ownerId ||
      typeof d.projectId !== "string" || !d.projectId ||
      (d.visibility !== "private" && d.visibility !== "tenant") ||
      !Array.isArray(d.acl) ||
      !d.acl.every(grant => grant !== null &&
        typeof grant === "object" &&
        typeof grant.principalId === "string" &&
        grant.principalId.length > 0 &&
        validAclPermission(grant.permission)) ||
      !Number.isSafeInteger(d.version) || d.version < 0) {
    return decision("DENY", "INVALID_OR_OUT_OF_SCOPE_OBJECT");
  }
  if (d.status !== "active") {
    return decision("DENY", "OBJECT_NOT_ACTIVE");
  }

  const owner = d.ownerId === principal.id;
  const grantRead = d.acl.some(g => g.principalId === principal.id &&
    (g.permission === "read" || g.permission === "edit"));
  const grantEdit = d.acl.some(g => g.principalId === principal.id &&
    g.permission === "edit");

  if (action === "document:read") {
    if (owner || grantRead || d.visibility === "tenant") {
      return decision("PERMIT", "READ_ALLOWED");
    }
    return decision("DENY", "NO_READ_ACCESS_TO_OBJECT");
  }

  if (membership.role !== "editor") {
    return decision("DENY", "EDITOR_ROLE_REQUIRED");
  }
  if (action === "document:update") {
    return owner || grantEdit
      ? decision("PERMIT", "UPDATE_ALLOWED")
      : decision("DENY", "NO_EDIT_ACCESS_TO_OBJECT");
  }
  // document:share là action nhạy cảm; policy ví dụ chỉ owner được làm.
  return owner
    ? decision("PERMIT", "SHARE_ALLOWED")
    : decision("DENY", "ONLY_OWNER_MAY_SHARE");
}
```

**Điểm chính:** Hai tài liệu có cùng tenant và cùng trạng thái nhưng **owner/ACL khác nhau sẽ cho kết quả khác nhau**. Vì vậy một middleware chỉ kiểm tra `role=editor` trước khi biết `documentId` thật là không đủ.

Ở mô hình thực tế, cần thêm điều kiện như classification, legal hold, explicit deny, role hierarchy, MFA, giới hạn action và nghĩa vụ audit tùy chính sách. Hàm trả `DENY` cho dữ liệu không hợp lệ; engine nhiều kết quả có thể dùng `INDETERMINATE` khi PIP lỗi, nhưng **PEP vẫn phải fail closed**.

## 11. PEP: lấy Object ID từ route và thực thi đúng tài nguyên

Ví dụ endpoint chỉ cho phép cập nhật **tiêu đề** của tài liệu D42. Client được chỉ ra `documentId` nhưng **không được chọn chủ sở hữu, tenant, ACL hoặc action bằng body**.

```ts
// PSEUDOCODE: các helper, transaction và DB API cần hiện thực.
async function patchDocumentTitle(request) {
  const session = await requireVerifiedSession(request);
  if (!session) return http(401);

  const tenantId = parseTenantIdStrict(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  const patch = parseTitleOnlyBody(request.body);
  if (!tenantId || !documentId || !patch.ok) return http(422);

  // Không nhận documentId khác từ body; nếu có thì reject schema.
  const action: Action = "document:update";

  let membership: Membership | null;
  let document: Document | null;
  let accountActive: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    document = await db.documents.findFirst({
      where: { id: documentId, tenantId },
      include: { acl: true },
    });
    accountActive = await identityStore.isActive(session.subjectId);
  } catch {
    auditPolicyDependencyFailure({
      actorId: session.subjectId, tenantId, documentId,
    });
    return http(503); // Không biến lỗi PIP/DB thành PERMIT.
  }
  if (!document) return http(404);

  const facts: AuthorizationFacts = {
    principal: { id: session.subjectId, active: accountActive === true },
    membership,
    action,
    document,
    context: {
      verifiedPrincipalId: session.subjectId,
      requestedTenantId: tenantId,
      nowMs: trustedServerNowMs(),
    },
  };
  let result: Decision;
  try {
    result = authorizeDocument(facts);
  } catch {
    auditPolicyDependencyFailure({
      actorId: session.subjectId, tenantId, documentId,
    });
    return http(503); // Không có quyết định PERMIT hợp lệ.
  }
  auditPolicyDecision({
    actorId: session.subjectId,
    tenantId, documentId, action,
    effect: result.effect, reason: result.reason,
    policyVersion: result.policyVersion,
  });
  if (result.effect !== "PERMIT") return http(403);

  // Bất biến phải được bảo vệ tại thời điểm ghi, không dùng
  // một quyết định PERMIT cũ vô thời hạn.
  try {
    const committed = await updateTitleWithTransactionalRecheck({
      session, tenantId, documentId,
      expectedVersion: document.version,
      title: patch.value.title,
    });
    return http(200, committed);
  } catch (error) {
    auditWriteFailureSafely({ tenantId, documentId, error });
    return safeHttpErrorForWrite(error); // 403/404/409/503 tương ứng.
  }
}
```

**Giải thích quy trình:**

1. `tenantId` và `documentId` là selector do client chọn; chúng được validate nhưng **chưa được tin là có quyền**.
2. Server nạp membership theo `session.subjectId + tenantId` và tài liệu theo **`id + tenantId`**; dùng **bản ghi thật** để xét owner, ACL và trạng thái.
3. `action` cố định theo handler; body chỉ chứa trường `title`, không thể tự đổi action thành `document:read`.
4. PEP chỉ chuyển sang đường ghi sau `PERMIT` cuối; đường ghi giữ cùng `tenantId`, `documentId` và kiểm tra lại điều kiện nhất quán.

Các hàm `parseTitleOnlyBody`, `requireVerifiedSession`, `updateTitleWithTransactionalRecheck` và `safeHttpErrorForWrite` là API minh họa. Triển khai thật phải validate runtime toàn bộ dữ kiện, quản lý timeout PDP/PIP và trả lỗi chỉ sau khi đã bảo đảm transaction rollback nếu ghi thất bại. Không gửi nội dung tài liệu hoặc thông tin ACL vào response lỗi cho user không có quyền.

### 11.1. Không bỏ quên lần kiểm tra cuối khi ghi

```ts
// PSEUDOCODE: giao thức khóa và phiên bản quyền là tùy DB.
async function updateTitleWithTransactionalRecheck(input) {
  const { session, tenantId, documentId,
    expectedVersion, title } = input;
  return db.transaction(async tx => {
    // Nạp trạng thái mới nhất và khóa các hàng liên quan.
    const current = await tx.lockDocumentWithAcl(documentId, tenantId);
    if (!current) throw new NotFoundError();

    const membership = await tx.loadMembershipForAuthorization(
      session.subjectId, tenantId
    );
    const active = await tx.loadActivePrincipal(session.subjectId);
    const recheck = authorizeDocument({
      principal: { id: session.subjectId, active },
      membership,
      action: "document:update",
      document: current,
      context: {
        verifiedPrincipalId: session.subjectId,
        requestedTenantId: tenantId,
        nowMs: tx.trustedNowMs(),
      },
    });
    if (recheck.effect !== "PERMIT") throw new AccessDeniedError();
    if (current.version !== expectedVersion) throw new ConflictError();

    const changed = await tx.updateDocumentWhere({
      id: documentId, tenantId,
      expectedVersion,
      expectedStatus: "active",
      nextVersion: expectedVersion + 1,
      title, // Chỉ trường được phép đổi.
    });
    if (changed !== 1) throw new ConflictError();

    await tx.insertAuditEvent({
      actorId: session.subjectId, tenantId,
      documentId, action: "document:update",
      policyVersion: recheck.policyVersion,
      outcome: "committed",
    });
    return { id: documentId, version: expectedVersion + 1 };
  });
}
```

**Điều kiện để mã minh họa có hiệu quả:** `lockDocumentWithAcl`, `loadMembershipForAuthorization` và luồng thay đổi ACL/membership phải tuân **cùng giao thức nhất quán** khi cần thu hồi quyền tức thời. Nếu dữ liệu quyền nằm ngoài transaction, cần revalidation/authorization epoch theo hợp đồng hiệu lực. Transaction không tự bảo vệ quyền lưu ở một hệ thống khác.

Với thao tác đọc nhạy cảm, nên bảo đảm dữ liệu được trả ra vẫn là **đối tượng đã được policy cho phép**, tránh “check D42 nhưng fetch D43” sau kiểm tra; với stream/file export dài, thiết kế quy tắc hiệu lực và revocation rõ ràng.

## 12. SQL: lọc đúng tenant và bảo vệ phiên bản

Ví dụ phần truy vấn/cập nhật đối tượng:

```sql
-- Tải tài liệu nằm trong tenant được yêu cầu.
SELECT id, tenant_id, project_id, owner_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;

-- Chỉ cập nhật sau khi PEP/PDP đã xác minh quyền.
-- SQL này bảo vệ tenant, state, version, không tự kiểm tra role/ACL.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
```

Nếu `UPDATE` trả **0 dòng**, không được báo thành công: tài liệu có thể đã đổi phiên bản, bị khóa, chuyển tenant hoặc không còn tồn tại. Trả `409`/`412` hoặc từ chối thích hợp, rồi nạp lại facts nếu nghiệp vụ cho retry. Cú pháp `RETURNING` là phong cách PostgreSQL; các DB khác có cách nhận số dòng cập nhật khác nhau.

**Không dùng truy vấn có điều kiện tenant như bằng chứng đầy đủ rằng user được phép.** Role, owner, ACL, context và action là **điều kiện bổ sung**. Có thể tích hợp chúng vào truy vấn hoặc kiểm tra trong transaction với giao thức khóa phù hợp; lựa chọn phải được kiểm thử trên DB thật.

## 13. Object ID trong list, search và thao tác hàng loạt

### 13.1. Danh sách là nhiều quyết định quyền

Endpoint `GET /tenants/North/documents` không nhận một Object ID riêng lẻ, nhưng mọi dòng kết quả vẫn là **một đối tượng** phải được lọc theo quyền.

Sai:

```ts
// SAI: lọc mỗi tenant, nhưng trả cả tài liệu private của user khác.
return db.documents.findMany({ where: { tenantId } });
```

An toàn hơn là xây dựng truy vấn quyền từ **membership và chính sách đã xác minh**, ví dụ lọc owner/ACL/visibility tại DB, hoặc dùng RLS có cấu hình đúng; sau đó chỉ hiển thị các trường mà actor được phép đọc. Với lượng dữ liệu lớn, không nên fetch cả tenant về process rồi lọc trong JavaScript, vì dễ leak và tốn tài nguyên.

**Count, aggregate, search suggestion, export và pagination** cũng phải tôn trọng quyền. Trả `totalCount=200` khi user chỉ được xem 3 tài liệu có thể lộ thông tin tồn tại, ngay cả khi danh sách chi tiết đã được lọc.

### 13.2. Bulk action phải kiểm tra từng ID

```json
{
  "ids": ["D42", "D43", "D99"],
  "action": "archive"
}
```

Nếu Lan chỉ được sửa D42, backend **không được** kiểm tra D42 rồi update cả danh sách. Cần:

- Xác minh caller có quyền `document:archive` trên **từng ID** trong đúng tenant và trạng thái.
- Xác định semantics **all-or-nothing** (cả batch rollback nếu một ID bị từ chối) hoặc **partial success** (mỗi ID xử lý riêng), đồng thời tránh rò rỉ chi tiết của đối tượng không được phép.
- Giới hạn số ID, loại bỏ trùng theo quy tắc rõ, bảo vệ phiên bản và thao tác đồng thời.
- Không chỉ kiểm tra số lượng dòng từ DB rồi cho rằng quyền của mọi phần tử giống nhau.

```text
for each requestedObjectId:
  parse ID -> lookup in tenant -> authorize exact action+resource
  nếu không PERMIT -> không được áp action lên ID đó

batch success cần tuân semantics atomic/partial được công bố
```

## 14. ID trong create, share, owner transfer và object storage

### Create: khi đối tượng mới chưa tồn tại

`POST /tenants/North/projects/P1/documents` chưa có Object ID của tài liệu mới. Cần kiểm tra `document:create` trên **project/container P1** và tenant North. ID mới do server/DB tạo hoặc xác thực theo hợp đồng; không được cho client chọn `ownerId` hoặc `tenantId` tùy ý để vượt quyền.

### Share: ID người nhận cũng cần kiểm chứng

`POST /documents/D42/shares` với `{"recipientId":"U99","permission":"edit"}` chứa **ID tài liệu** và **ID người nhận**. Cần xác minh caller có `document:share` trên D42, recipient tồn tại và đủ điều kiện trong tenant/phạm vi, và permission mới không vượt mức mà caller được phép cấp.

### Chuyển chủ sở hữu

Nếu có `newOwnerId`, policy phải xem xét quyền transfer, trạng thái người nhận, ranh giới tenant và nhất quán ACL. Chỉ việc biết `newOwnerId` không làm quyền transfer hợp lệ.

### Storage/object key

`GET /files/tenant-North/D42.pdf` không được bỏ qua phân quyền chỉ vì tên object/key đủ dài. Storage service nên chỉ phát URL ký ngắn hạn **sau khi có `PERMIT`**, hạn chế phương thức, tài nguyên, thời gian và quyền sử dụng theo nhu cầu. URL ký hoặc capability token có thể trao quyền theo nội dung token; đó là **một mô hình cấp quyền riêng** phải kiểm chứng signature, expiry, scope và chống rò rỉ/replay theo rủi ro, **không phải lập luận rằng mọi Object ID là bí mật được quyền sử dụng**.

## 15. Không để lộ sự tồn tại của tài nguyên khi từ chối

API có thể dùng:

| Trường hợp | Phản hồi thường gặp | Ý nghĩa |
| --- | --- | --- |
| Thiếu token/session hợp lệ | `401` | Chưa được xác thực |
| Object ID không đúng schema | `400`/`422` | Input không hợp lệ |
| Không có object trong phạm vi tenant | `404` | Không tìm thấy trong scope được phép |
| Có object nhưng không có quyền | `403` hoặc `404` | Phụ thuộc chính sách chống tiết lộ |
| PDP/PIP/DB lỗi, không thể kiểm tra quyền | `503` hoặc lỗi dịch vụ an toàn | Không thực thi/fail closed |
| Object đổi phiên bản trước khi ghi | `409`/`412` | Xung đột; không ghi đè |

**Không có quy tắc luôn phải dùng `404` thay `403`**, nhưng ở tài nguyên private/đa tenant, `404` có thể giúp không xác nhận một ID có tồn tại. Dù chọn mã nào, response phải nhất quán, tránh đưa `ownerId`, tên tài liệu hoặc ACL cho caller chưa được phép.

**Thông báo lỗi, search autocomplete, log lỗi và thời gian phản hồi** cũng có thể vô tình tiết lộ thông tin. Cần đánh giá enumeration/side channel tùy rủi ro, áp rate limiting và giám sát; tuy nhiên **rate limit hay UUID khó đoán chỉ là biện pháp bổ trợ**, không thay object-level authorization.

## 16. Queue, job và service-to-service: ID vẫn là dữ liệu chưa tin

Một job được đẩy vào queue:

```json
{
  "jobId": "J5",
  "requestedBy": "user:lan",
  "tenantId": "North",
  "documentId": "D42",
  "action": "document:export"
}
```

Worker có workload identity hợp lệ không có nghĩa job hợp lệ. Producer có thể gửi sai scope hoặc payload bị sửa nếu hệ thống không xác thực queue producer/job record. Worker cần:

1. Xác thực **workload/service principal** và nguồn message theo cơ chế queue.
2. Nạp **job record** do thành phần có thẩm quyền tạo, kiểm tra job `tenantId + documentId + action`, thời hạn và trạng thái.
3. Nếu thực thi **on behalf of** user Lan, xét scope ủy quyền, quyền actor tại mốc hiệu lực được policy quy định và quyền của service; không mượn vai trò service để mở rộng quyền của Lan.
4. Nạp tài nguyên thật theo tenant, kiểm tra ACL/status/classification và các điều kiện cần ở thời điểm export.
5. Ngăn retry tạo hai lần file/event hoặc xuất vượt scope; dùng idempotency, audit và điều kiện transactional thích hợp.

**Không tin `requestedBy`, `tenantId` hoặc `documentId` thô như bằng chứng cấp quyền**; chúng là dữ liệu chỉ định yêu cầu cho đến khi được xác minh với nguồn job có thẩm quyền.

## 17. Audit, giám sát và anti-pattern

### 17.1. Nhật ký nên ghi điều gì?

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `requestId`, `timestamp` | ID tương quan, giờ server | Truy vết API/PDP/DB/worker |
| `principalId`, `principalType` | `user:lan`, `user` | Ai đã được xác thực |
| `tenantId`, `action`, `objectType`, `objectId` | North, `document:update`, document, D43 | Biết chính xác đối tượng nào được chọn |
| `policyVersion`, `decision`, `reason` | `v1`, `DENY`, `NO_EDIT_ACCESS_TO_OBJECT` | Phân tích vì sao không cấp quyền |
| `objectVersion`, `executionOutcome` | `7`, `blocked/committed/conflict` | Phân biệt quyết định với kết quả ghi |
| `scopeFailure` | `OTHER_TENANT`, `ACL_MISMATCH` | Phát hiện ID enumeration/BOLA |

Không log raw token, session cookie, nội dung private, owner/ACL chi tiết nếu không cần, hoặc toàn bộ payload chứa dữ liệu nhạy cảm. Log phải được bảo vệ và có retention phù hợp.

**Tín hiệu cảnh báo:** Nhiều `403`/`404` liên tiếp khi ID thay đổi theo mẫu; số lượng lookup object khác tenant tăng bất thường; API trả `200` cho object mà actor không có ACL; đường worker cập nhật object không có decision log; tăng conflict và retry sau đổi owner/permission.

### 17.2. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| `if (authenticated) getById(id)` | BOLA/IDOR | PDP kiểm tra đúng resource với actor/action |
| Chỉ `WHERE id=:id` | Lấy nhầm đối tượng tenant khác | Scope tenant và object policy |
| `role=editor` có quyền sửa mọi tài liệu | Bỏ qua owner/ACL | Kiểm tra quyền cấp đối tượng |
| Chỉ che link tài liệu trong UI | API vẫn bị gọi trực tiếp | PEP ở server |
| Tin `ownerId` trong request body | Giả mạo quyền, mass assignment | Owner từ DB và giới hạn field cập nhật |
| Dùng `body.documentId` khi policy check `path.documentId` | Check D42, ghi D43 | Một selector xác định và bất biến qua request |
| Query tài liệu theo project khác nhưng không kiểm tra quan hệ | Truy cập child ngoài parent | Xác minh `tenantId + projectId + documentId` |
| Cho phép batch vì ID đầu tiên có quyền | Lộ/sửa các đối tượng còn lại | Authorize từng ID và đúng semantics batch |
| UUID khó đoán nên không kiểm tra ACL | Lộ ID qua link/log là đủ để vượt quyền | Không dùng entropy làm permission |
| PDP lỗi, fallback `PERMIT` | Fail-open | Chỉ quyết định cuối `PERMIT` hợp lệ mới thực thi |
| Đổi owner/ACL giữa check và commit | TOCTOU | Transaction/lock/version/revalidation |
| Worker có quyền DB rộng, bỏ qua job/actor scope | Confused deputy | Xác thực job và tenant/object/delegation |

## 18. Ma trận kiểm thử Object ID do client gửi

Fixture: Lan là `editor` tại tenant North, account active, sở hữu D42 thuộc North, D42 `active` và `version=7`. Minh là `viewer` North có ACL `read` D42. D43 thuộc North, private, do Hòa sở hữu; Lan không có ACL D43. D99 thuộc tenant South. Project P1 chứa D42; project P2 chứa D43. Policy như mục 7.

| Ca | Request/thay đổi | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan `GET /tenants/North/documents/D42` | `PERMIT`, chỉ D42 |
| 2 | Lan `PATCH` tiêu đề D42 với schema hợp lệ | Có thể `PERMIT`, update đúng D42 nếu guard thành công |
| 3 | Lan thay Object ID từ D42 sang D43 để đọc | `DENY`/`404`; không lộ D43 |
| 4 | Lan thay Object ID từ D42 sang D43 để update | `DENY`; D43 không đổi |
| 5 | Minh có `read` ACL D42 nhưng PATCH D42 | `DENY` do role viewer và grant read |
| 6 | Lan là editor North, yêu cầu D99 South qua path North | `404`/deny; không lấy dữ liệu South |
| 7 | Lan dùng path `/tenants/South/documents/D99` nhưng không membership South | `DENY`, không đọc |
| 8 | Lan PATCH D42 với body `{"ownerId":"Lan","role":"admin"}` | Reject field cấm/không nâng quyền, không đổi ACL/owner |
| 9 | Path D42 nhưng body thêm `documentId=D43` | Từ chối schema hoặc phát hiện mismatch; không ghi D43 |
| 10 | ID có chuỗi SQL injection | `400`/`422`; prepared query, không thực thi injection |
| 11 | ID đúng cú pháp nhưng không tồn tại | `404`; không suy rằng caller có quyền |
| 12 | UUID/opaque ID khó đoán nhưng bị lộ, caller thiếu ACL | `DENY`; độ ngẫu nhiên không cấp quyền |
| 13 | `/projects/P1/documents/D43` trong North | `404`/deny vì D43 thuộc P2 |
| 14 | Client chuyển projectId trong body để mượn quyền P1 | Không tin body; xác minh quan hệ từ DB |
| 15 | Bulk update `[D42,D43]` với policy all-or-nothing | Toàn bộ batch không commit khi D43 thiếu quyền |
| 16 | Bulk update `[D42,D43]` với partial success đã định nghĩa | Chỉ D42 có thể đổi; không làm lộ D43 trái policy |
| 17 | `GET /documents` với filter tenant North | Danh sách/count chỉ gồm đối tượng actor được phép xem |
| 18 | Minh dùng shared read D42 để thêm ACL edit cho mình | `DENY` cho `document:share` |
| 19 | Lan gửi `recipientId` thuộc South vào share D42 | Kiểm tra đối tượng recipient và quy tắc cross-tenant trước thay ACL |
| 20 | D42 chuyển `locked` sau lúc read, trước UPDATE | Guard ngăn ghi trái trạng thái |
| 21 | ACL edit bị revoke trước commit | Không commit trái hợp đồng thu hồi |
| 22 | D42 `version` đổi từ 7 lên 8 trước khi ghi | Conditional update trả conflict; không ghi đè |
| 23 | PIP/PDP/DB timeout hoặc lỗi đánh giá | Không có `PERMIT` cuối, không đọc/ghi trái quyền |
| 24 | GraphQL resolver `document(id:D43)` bỏ qua REST PEP | Integration test phát hiện; resolver/service phải kiểm tra object |
| 25 | Worker nhận message `documentId=D99, tenantId=North` | Kiểm tra job/tenant/object thật; không export D99 |
| 26 | Create document trong P1 khi chưa có document ID | Check `document:create` trên P1 và North, không đợi ACL của object mới |
| 27 | GET trả 404 với D43 nhưng response lộ owner/title trong error | Không đạt; tránh side-channel và dữ liệu nhạy cảm |
| 28 | Cache PERMIT của D42 được dùng để đọc D43 | Không đạt; cache cần scope theo subject/action/resource/tenant/version |

**Các lớp kiểm thử cần có:**

1. **Unit test PDP:** role, tenant, owner, ACL read/edit, visibility, trạng thái, expiry và dữ kiện thiếu/sai; `PERMIT` chỉ khi đúng action và đối tượng.
2. **Contract test route/parser:** ID sai định dạng, lặp ID trong path/body, nested parent mismatch, body field thừa, encoded ID và cách chuẩn hóa qua gateway/backend.
3. **Integration test API/DB:** thay ID của actor khác và tenant khác; xác nhận **không trả dữ liệu, không cập nhật DB, không thay ACL**, dù HTTP status có thể là `403` hoặc `404`.
4. **Batch/list test:** nhiều ID khác owner/tenant, total count, pagination, search, export; không mở rộng từ quyền một ID sang tất cả.
5. **Concurrency test:** đổi status/owner/ACL/role hoặc version giữa lúc PDP trả `PERMIT` và lúc đọc/ghi; chứng minh bất biến tại thời điểm dùng.
6. **Đường gọi khác:** GraphQL, gRPC, worker, scheduled job, object storage, admin API; không có đường vòng qua PEP.

**Chỉ assert HTTP status là chưa đủ.** Hãy kiểm tra dữ liệu trả về, bản ghi đã commit, event/outbox, audit và đúng resource ID trước/sau thao tác. Một endpoint trả `403` nhưng đã ghi nhầm D43 vẫn là lỗi nghiêm trọng.

## 19. Bài tập vận dụng

Một ứng dụng quản lý dự án có hai tenant North và South:

- An là editor North, owner tài liệu D42 thuộc project P1.
- Bình là viewer North, được chia sẻ D42 chỉ với permission `read`.
- D43 cũng thuộc North nhưng nằm trong P2 và là tài liệu private của Chi.
- D99 thuộc South.

Hãy đưa ra quyết định và cách bảo vệ:

1. Bình thay Object ID trong endpoint đọc từ D42 sang D43.
2. An gửi `PATCH /tenants/North/projects/P1/documents/D43` với body chỉ sửa title.
3. An gửi `PATCH .../D42` nhưng có `{"documentId":"D43","ownerId":"An"}`.
4. Client gửi ba ID `[D42,D43,D99]` để export, trong khi policy yêu cầu cả batch hợp lệ mới tạo file.
5. An muốn chuyển D42 từ P1 sang P2: chỉ kiểm tra quyền trên D42 đã đủ chưa?
6. Hệ thống sử dụng UUID ngẫu nhiên cho D43 và che nút trên UI; có thể bỏ ACL ở API không?
7. Sau khi An được `PERMIT` sửa D42, Chi thay đổi ACL/lock của D42 trước khi commit.

**Đáp án tham khảo:**

| Câu | Kết luận | Vì sao |
| --- | --- | --- |
| 1 | `DENY`/`404` cho D43 | ACL read D42 không chuyển thành quyền trên D43 |
| 2 | `DENY`/`404` | D43 không thuộc P1, An cũng không có ACL đối tượng |
| 3 | Reject body field cấm hoặc mismatch; tuyệt đối không ghi D43/owner | Phải giữ đúng Object ID của route và giới hạn trường thay đổi |
| 4 | Không tạo export, không đọc D43/D99 trái quyền | Authorize **mỗi đối tượng**, đảm bảo all-or-nothing |
| 5 | **Chưa đủ**; cần quyền thêm vào P2, relation, tenant và trạng thái | Lệnh tác động cả nguồn lẫn đích |
| 6 | **Không** | UUID/ẩn UI là phòng vệ phụ, không thay server authorization |
| 7 | Revalidate và dùng transaction/version/condition phù hợp; không ghi trái policy | Tránh TOCTOU khi trạng thái/ACL đổi |

## 20. Ghi nhớ

**Object ID do client gửi là selector, không phải grant.** Dù ID ở path, query, body, GraphQL, queue hay URL storage, server phải xác thực subject, ánh xạ action thật, tra cứu tài nguyên theo đúng **ID + tenant + quan hệ cha–con** khi có, sau đó xét **owner/ACL, RBAC, ABAC, trạng thái và context** ở PEP/PDP. Không được dùng `authenticated`, `role=editor`, UUID khó đoán hoặc một kiểm tra quyền của D42 để tự động cấp quyền trên D43. Với list/batch và lệnh chứa nhiều ID, cần kiểm tra từng tài nguyên và các quan hệ liên quan. Khi dữ liệu quyền thiếu, đã cũ hoặc thay đổi trước commit, hệ thống phải **deny by default/fail closed**, bảo vệ bằng transaction/conditional update phù hợp, ghi audit và kiểm thử BOLA/IDOR trên mọi đường thực thi.
