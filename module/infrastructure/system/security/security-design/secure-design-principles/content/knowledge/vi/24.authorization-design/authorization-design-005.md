# Function-level authorization

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **function-level authorization**: chỉ cho phép chủ thể thực hiện những **chức năng/hành động nghiệp vụ** mà chính sách đã cấp, bất kể họ gọi qua giao diện, URL, HTTP method, GraphQL mutation, message hay job nền.
2. Phân biệt **authentication (AuthN)**, **authorization theo chức năng (BFLA)**, **authorization theo đối tượng (BOLA)** và **authorization theo thuộc tính dữ liệu**, tránh kiểm một lớp rồi bỏ các lớp còn lại.
3. Thiết kế **danh mục quyền, ma trận actor–action–resource**, ràng buộc tenant, trạng thái và ngữ cảnh; áp dụng **deny by default, least privilege, separation of duties và complete mediation**.
4. Tổ chức điểm thực thi quyền trong API/use-case/service, không phụ thuộc duy nhất vào nút ẩn trên UI, tiền tố `/admin`, Gateway, VPN hoặc IP nội bộ.
5. Kiểm soát quyền cho REST, GraphQL, gRPC, WebSocket, message consumer, scheduled task và nội bộ service-to-service, kể cả batch operations và hành động gián tiếp.
6. Xử lý quyền thay đổi, policy outage, cache, ủy nhiệm, break-glass, kiểm toán và race condition mà không vô tình mở đặc quyền.
7. Viết kiểm thử âm tính chứng minh **một user đã đăng nhập nhưng thiếu quyền** không thể gọi chức năng trái phép; ghi nhận quyết định trong ADR và checklist trước triển khai.

## 1. Tình huống: user bình thường gọi được chức năng quản trị

Một hệ thống SaaS quản lý tài liệu có giao diện web. Người dùng thông thường chỉ thấy nút **Xem tài liệu**, còn quản trị viên được thấy nút **Xuất toàn bộ hồ sơ** và **Quản lý vai trò**. Frontend ẩn các nút quản trị khi `user.role !== "admin"`.

Backend triển khai:

```ts
// Phản ví dụ: endpoint chỉ kiểm đăng nhập, KHÔNG kiểm quyền chức năng.
app.post("/api/admin/documents/export-all", requireLogin, async (req, res) => {
  const job = await exportService.exportAllDocuments(req.body.tenantId);
  res.json({ jobId: job.id });
});
```

Một user đã đăng nhập có thể tự gọi endpoint bằng HTTP client, không cần thấy nút trên UI:

```http
POST /api/admin/documents/export-all HTTP/1.1
Host: app.example.invalid
Content-Type: application/json

{"tenantId":"another-tenant"}
```

Ở đây có **hai lỗi độc lập**:

- **Broken Function-Level Authorization (BFLA):** user không có quyền thực hiện chức năng `documents.export-all`, nhưng endpoint vẫn thực thi.
- **Broken Object-Level Authorization (BOLA):** tenant hoặc tài nguyên đích được lấy từ body mà không xác minh user có quyền trên đó.

Ngay cả khi sửa tenant thành tenant đúng, user thông thường vẫn **không được** gọi `export-all` nếu chính sách chỉ cấp cho role xuất dữ liệu. Ngược lại, ngay cả admin có quyền `export-all` cũng không mặc nhiên được xuất dữ liệu **mọi tenant**.

> **Cốt lõi:** Kiểm tra danh tính trả lời “**ai** đang yêu cầu?”. Function-level authorization trả lời “người đó có được thực hiện **hành động này** không?”. Resource-level authorization trả lời “trên **đối tượng/phạm vi cụ thể này** không?”.

## 2. Authorization theo chức năng là gì?

**Function-level authorization** là cơ chế quyết định một principal (user, workload, job hoặc chủ thể được ủy nhiệm) có được **gọi/thực thi một chức năng** hay không. “Chức năng” có thể là operation được thiết kế ở tầng nghiệp vụ, không chỉ là một HTTP route.

Ví dụ:

- `document.read` — xem tài liệu.
- `document.update` — sửa tài liệu.
- `document.export-one` — xuất một tài liệu.
- `document.export-all` — xuất hàng loạt.
- `access.grant` — cấp quyền cho người khác.
- `user.role.assign` — sửa vai trò.
- `billing.refund.approve` — duyệt hoàn tiền.
- `audit.export` — xuất dữ liệu audit.
- `secret.rotate` — xoay credential.
- `policy.change` — sửa policy bảo mật.

Hai hành động cùng tác động tới bảng `documents` có thể cần mức quyền rất khác nhau. Một tên route hoặc HTTP verb không nói đủ mức nhạy cảm.

### 2.1. Vì sao chức năng, thay vì chỉ kiểm “đã login”?

Hầu hết tài khoản hợp lệ **không có quyền làm mọi việc**. Một lỗi BFLA thường xảy ra khi ứng dụng kiểm phiên, rồi tin rằng user đã đăng nhập có thể gọi mọi operation không bị Gateway chặn.

| Operation | User xem | Editor | Tenant admin | Platform security admin |
| --- | --- | --- | --- | --- |
| `document.read` | Có điều kiện | Có điều kiện | Có điều kiện | Chỉ khi được cấp scope |
| `document.update` | Không | Có điều kiện | Có điều kiện | Không mặc định |
| `document.export-one` | Theo grant | Theo grant | Theo chính sách tenant | Không mặc định |
| `document.export-all` | Không | Không | Theo phê duyệt | Không mặc định |
| `user.role.assign` | Không | Không | Chỉ role được phép gán trong tenant | Không mặc định |
| `security.audit.export` | Không | Không | Có thể không | Theo quyền audit đặc biệt |
| `iam.trust-policy.change` | Không | Không | Không | Theo quy trình control plane |

Ma trận trên là **ví dụ chính sách**, không phải một bảng quyền chuẩn cho mọi sản phẩm. “Có điều kiện” nghĩa là vẫn phải kiểm tenant, resource, trạng thái, hạn dùng, ủy nhiệm và những ràng buộc phù hợp.

### 2.2. Tên chức năng phải nói lên ý nghĩa nghiệp vụ

Tên `POST /documents` chưa làm rõ đây là tạo bản nháp, công bố tài liệu, hay import hàng nghìn bản ghi. Nên đặt operation/permission theo tác động:

```text
document.create-draft
document.publish
document.delete
document.export-one
document.export-bulk
document.share
document.manage-retention
```

Quyền có phạm vi càng nhạy cảm càng cần tách. Không nên dùng một permission `documents.write` để bao trùm sửa tiêu đề, xóa vĩnh viễn, chia sẻ công khai và sửa ACL nếu mức rủi ro rất khác nhau.

### 2.3. Chức năng hiện diện ở nhiều bề mặt

Một thao tác duyệt hoàn tiền có thể được gọi qua:

1. Nút trên UI.
2. REST route `POST /refunds/{id}/approve`.
3. GraphQL mutation `approveRefund`.
4. gRPC method `ApproveRefund`.
5. CLI nội bộ.
6. Queue event hoặc scheduled job.
7. Admin tool/batch script.

Nếu chỉ route REST có kiểm quyền mà GraphQL mutation hoặc worker path không kiểm, chính sách **chưa được thực thi đầy đủ**. Cần một điểm kiểm soát phù hợp ở mỗi **đường thực thi được phép**.

## 3. BFLA khác BOLA và authorization theo thuộc tính

Các loại lỗi này thường xuất hiện cùng nhau, nhưng cách sửa không giống hệt nhau.

| Lớp kiểm soát | Câu hỏi | Ví dụ sai | Kiểm soát chính |
| --- | --- | --- | --- |
| **AuthN** | Caller là ai? | Chấp nhận `X-User-Id: admin` từ browser | Xác minh session/token/workload identity |
| **Function-level AuthZ** | Caller được gọi operation này không? | Viewer gọi `POST /admin/users/assign-role` | Policy `user.role.assign` trước khi thực thi |
| **Object-level AuthZ** | Caller được thao tác object/tenant nào? | Editor tenant A sửa `document-B` | Resource scope, ACL, tenant, share grant |
| **Property-level AuthZ** | Caller được đọc/sửa những thuộc tính nào? | User đổi `isSuperAdmin` bằng mass assignment | DTO allowlist, field policy, output filtering |
| **State/Context AuthZ** | Ở trạng thái/thời điểm nào được phép? | Duyệt lại hóa đơn đã đóng hoặc tự duyệt của mình | State machine, SoD, transaction, approval |
| **Data boundary** | Dữ liệu sang consumer nào với mục đích gì? | Gửi toàn bộ entity để một service lấy email | Projection, data owner, egress policy |

API Security Top 10 thường phân loại **Broken Function Level Authorization** và **Broken Object Level Authorization** thành các nhóm rủi ro riêng. Việc sửa BFLA bằng một role check không tự sửa BOLA; việc có `WHERE tenant_id = ...` không tự chứng minh user được gọi chức năng `export-all`.

### 3.1. Một quyết định cần nhiều điều kiện đồng thời

Đối với `document.export-bulk`:

```text
ALLOW =
  AuthN valid
  AND function permission "document.export-bulk"
  AND tenant scope hợp lệ
  AND resource selection được phép
  AND business policy/trạng thái phù hợp
  AND approval/quota nếu yêu cầu
  AND grant còn hiệu lực tại thời điểm cần
```

Mọi điều kiện cần thiết không được suy ra từ nhau. Một người có role `tenant-admin` có thể được phép quản lý user nhưng **không được** xuất toàn bộ hồ sơ nhạy cảm nếu chức năng đó đòi thêm phê duyệt.

### 3.2. “Ẩn nút” là UX, không phải enforcement

Frontend vẫn nên ẩn/disable chức năng user không có quyền để tránh nhầm lẫn. Nhưng người dùng kiểm soát browser, HTTP request và client code. Mọi quyết định có tác động bảo mật phải được thực thi **ở server/điểm nhận tin cậy**, không tin role trong JavaScript/localStorage/cookie tự khai.

### 3.3. “Endpoint là internal” không tạo quyền

Một route `/internal/admin/rebuild-index` có thể bị gọi từ một workload trong private subnet đã bị chiếm. NetworkPolicy và mTLS có thể hạn chế caller, nhưng endpoint vẫn phải ràng buộc **workload identity với function permission**. Một peer certificate hợp lệ không đồng nghĩa caller được phép thực hiện mọi admin operation.

## 4. Xây dựng permission catalog từ chức năng nghiệp vụ

Một danh mục quyền tốt giúp team thiết kế policy, test và audit nhất quán.

### 4.1. Tách operation có mức độ ảnh hưởng khác nhau

| Nhóm | Permissions minh họa | Đánh giá rủi ro |
| --- | --- | --- |
| Documents | `document.read`, `document.edit-draft` | Thường giới hạn object |
| Publication | `document.publish`, `document.unpublish` | Tác động luồng dữ liệu/công bố |
| Export | `document.export-one`, `document.export-bulk` | Có thể rò dữ liệu hàng loạt |
| Sharing | `document.share-user`, `document.share-public` | Mở rộng recipient và access |
| Roles | `tenant.role.assign`, `tenant.role.revoke` | Có thể tạo đường nâng quyền |
| Billing | `invoice.refund.request`, `invoice.refund.approve` | Rủi ro tài chính và SoD |
| Audit | `audit.search`, `audit.export`, `audit.retention.change` | Bảo vệ chứng cứ và điều tra |
| Keys | `key.use-sign`, `key.rotate`, `key.policy.change` | Quyền dùng khóa khác quyền quản trị |
| Infrastructure | `deploy.release`, `iam.policy.edit` | Tách quyền runtime khỏi control plane |

### 4.2. Đừng đồng nhất permission với role

**Permission** mô tả năng lực/hành động được phép; **role** là cách nhóm permissions; **policy** có thể thêm điều kiện actor–resource–environment–state.

```yaml
# Mẫu catalog để review, không phải policy đã được engine thực thi.
permissions:
  - id: document.read
    owner: documents
    resourceType: document
  - id: document.export-bulk
    owner: documents
    resourceType: document-collection
    risk: high
  - id: tenant.role.assign
    owner: identity
    resourceType: tenant-membership
    risk: high

roles:
  viewer:
    - document.read
  editor:
    - document.read
    - document.edit-draft
  export-operator:
    - document.read
    - document.export-one
  tenant-access-admin:
    - tenant.role.assign
```

Đây là một **contract mẫu**. Đừng copy YAML vào production rồi giả định policy hoạt động; policy engine/handler phải thực sự xác minh permission và phạm vi tài nguyên. `editor` không tự được `document.export-bulk` trừ khi có chính sách cấp thêm.

### 4.3. Catalog phải có chủ sở hữu và vòng đời

Mỗi permission nên có:

- **Tên ổn định** và mô tả ảnh hưởng thực tế.
- **Data/action owner** chịu trách nhiệm phê duyệt.
- **Resource type/tenant scope** áp dụng.
- **Rủi ro** và yêu cầu bổ sung: MFA/approval/SoD/TTL/transaction nếu cần.
- **Những entry points** thực thi chức năng, gồm route, command, event, worker.
- **Audit event** cần ghi và hành vi lỗi.
- **Owner của thay đổi/loại bỏ** permission, migration role và tests.

Permission không được định nghĩa bằng tên mơ hồ như `canAccessInternal` hoặc `isTrusted`; khó đánh giá phạm vi khi thêm route mới.

## 5. RBAC, ABAC và ReBAC cho chức năng

### 5.1. RBAC — Role-Based Access Control

RBAC gán permissions cho roles rồi gán roles cho principals. Hữu ích khi quyền ổn định và phân chia trách nhiệm rõ.

```text
Principal "u-17"
  └─ Role "editor" trong tenant-A
        ├─ document.read
        └─ document.edit-draft
```

**Rủi ro:** Role có thể “phình” theo thời gian, tạo `admin` bao trùm. Role gắn với tenant A không được coi là role ở tenant B nếu hệ thống có nhiều tenant.

### 5.2. ABAC — Attribute-Based Access Control

ABAC quyết định dựa trên thuộc tính đã xác minh của principal, operation, resource và môi trường:

```text
ALLOW document.export-one khi:
  actor có permission export-one trong tenant;
  document thuộc đúng tenant hoặc có share grant;
  document.status == "published";
  job chưa vượt quota/retention;
  policy yêu cầu thời điểm và risk context được thỏa.
```

Thuộc tính `department`, `clearance`, `riskLevel`, `tenant` phải có **nguồn đáng tin**. Nếu client gửi `clearance: high` trong JSON, ABAC sẽ tạo đường nâng quyền nếu tin nguyên giá trị.

### 5.3. ReBAC — Relationship-Based Access Control

ReBAC xét quan hệ như `user là owner/editor của document` hoặc `nhóm được chia sẻ quyền đọc thư mục`. Phù hợp với tài nguyên nhiều cấp và chia sẻ cộng tác.

Quan hệ phải được kiểm tra với dữ liệu hiện tại/độ trễ được duyệt, xử lý **inheritance, removal và cycles** theo policy. Một user có quyền chỉnh sửa doc A không nhất thiết có quyền quản trị ACL của folder chứa doc A.

### 5.4. Kết hợp có kiểm soát

Trong thực tế, có thể kết hợp:

```text
Function permission: actor có document.export-one
AND Relation: actor được read document-91
AND Attribute: document-91.status = published
AND Tenant: actor/job phù hợp scope
AND Context: action nằm trong giới hạn TTL/quota
```

Không cần chọn một acronym duy nhất. Cần xác định **hợp đồng quyết định** và kiểm chứng các điều kiện ở nơi thực thi.

### 5.5. Role hierarchy không được suy ra mọi quyền

Nếu role `manager` kế thừa `editor`, cần mô hình hóa inheritance rõ. Không mặc định role có tên “cao hơn” hoặc số level lớn hơn được phép mọi chức năng, nhất là break-glass, IAM, audit và thanh toán.

Nhiều hệ thống cần **separation of duties**: người tạo yêu cầu hoàn tiền không được tự duyệt chính yêu cầu đó dù có cả hai permissions tổng quát. Đây là **constraint theo quan hệ và trạng thái**, không chỉ membership trong role.

## 6. Ma trận authorization theo actor, function, context

Một bảng theo route giúp code review; một bảng theo **chức năng nghiệp vụ** giúp tìm đường bypass tốt hơn.

| Chức năng | Viewer | Editor | Tenant admin | Export operator | Điều kiện bổ sung |
| --- | --- | --- | --- | --- | --- |
| `document.read` | Có điều kiện | Có điều kiện | Có điều kiện | Có điều kiện | Resource ACL/tenant |
| `document.edit-draft` | Từ chối | Cho phép theo scope | Có thể | Từ chối | Trạng thái draft, version |
| `document.publish` | Từ chối | Theo approval | Có thể | Từ chối | Không tự duyệt nếu policy cấm |
| `document.export-one` | Theo grant riêng | Theo grant riêng | Theo chính sách | Có điều kiện | Dữ liệu/recipient/TTL |
| `document.export-bulk` | Từ chối | Từ chối | Theo approval bổ sung | Theo approval bổ sung | Quota, phạm vi danh sách |
| `tenant.role.assign` | Từ chối | Từ chối | Có giới hạn | Từ chối | Chỉ gán roles nằm trong phạm vi |
| `audit.export` | Từ chối | Từ chối | Không mặc định | Không mặc định | Quyền audit độc lập |

“Có điều kiện” phải được chuyển thành policy cụ thể: ai cấp grant, bằng chứng gì, resource nào, môi trường/trạng thái nào, khi nào hết hạn và ai được thu hồi.

### 6.1. Một permission, nhiều tài nguyên

Quyền `document.read` không đồng nghĩa `readAllDocumentsInTenant`. Hàm authorization thường cần đủ:

```text
authorize(
  subject,                  // principal đã xác minh
  operation = document.read,
  resource = document-91,   // tài nguyên thật
  context = tenant/job/time // trạng thái/ủy nhiệm có thẩm quyền
)
```

Nếu policy chỉ trả ALLOW theo operation và không có resource scope, một route xem mọi document có thể trở thành BOLA.

### 6.2. Một route, nhiều chức năng

Một route `POST /documents/{id}/actions` có thể nhận `action="publish"`, `action="archive"` hay `action="delete"`. Kiểm quyền `document.update` chung là không đủ nếu các tác động khác nhau.

**Cần map action từ dữ liệu đã validate sang permission cụ thể**; không để client gửi một chuỗi `permissionToCheck` tùy ý rồi tin rằng check đã đúng nghiệp vụ.

### 6.3. Quyền đọc dữ liệu và quyền kích hoạt job riêng nhau

Một user được đọc file không tự được xuất hàng loạt. Một worker được xử lý job xuất file không tự được tạo job xuất dữ liệu khác. Actor, executor và grant phải được phân biệt.

## 7. Điểm quyết định và điểm thực thi quyền (PDP / PEP)

**Policy Decision Point (PDP)** đưa ra quyết định quyền dựa trên dữ liệu và policy. **Policy Enforcement Point (PEP)** thực thi quyết định bằng cách **cho phép hoặc chặn hành động**. Hai vai trò có thể ở cùng process hoặc tách dịch vụ tùy kiến trúc.

```mermaid
flowchart LR
    CLIENT["Client / caller"]
    GATE["Gateway<br/>AuthN + rate limit"]
    ROUTE["Route Adapter<br/>schema validation"]
    USE["Use Case / Command Handler<br/>PEP"]
    PDP["Policy Evaluator<br/>PDP"]
    RES["Resource Context<br/>owner + tenant + state"]
    DB[("Repository / DB<br/>scoped query")]
    AUD[("Audit<br/>decision + outcome")]

    CLIENT -->|"Request"| GATE
    GATE -->|"Verified identity context"| ROUTE
    ROUTE -->|"Canonical command"| USE
    USE -->|"subject, action, resource"| PDP
    PDP -->|"load trustworthy attributes"| RES
    PDP -->|"ALLOW / DENY / error"| USE
    USE -->|"only after authorization"| DB
    USE -. "Log minimal event" .-> AUD
```

**Quan trọng:** PDP trả `ALLOW` không tự bảo vệ gì nếu use-case handler bỏ qua kết quả hoặc một đường DB trực tiếp bypass PEP. Phải đặt enforcement ở nơi **mọi đường thực thi chức năng đều đi qua**, và bảo đảm không có bypass trái quyền.

### 7.1. Kiểm tra tại route hay use case?

**Route middleware** thuận tiện để chặn chức năng sớm, nhất là route đơn giản. Nhưng một use case có thể được gọi từ GraphQL, queue, CLI hoặc admin job. Cách tiếp cận phòng vệ nhiều lớp:

1. **Route/Gateway:** xác thực caller, rate limit, schema, chặn sớm khi rõ không có permission.
2. **Use case/command handler:** kiểm permission **đúng chức năng nghiệp vụ** với resource context; chịu trách nhiệm enforcement.
3. **Data API/repository/DB:** giới hạn tenant, resource và credential theo thực tế để giảm blast radius.
4. **External side effects:** kiểm recipient/action, approval, scope/TTL khi phát link, gửi email hoặc dùng KMS.

Không nhất thiết lặp nguyên một logic ở mọi tầng; cần định nghĩa **authority và enforcement** để các tầng không đưa ra quyết định mâu thuẫn.

### 7.2. Policy có thể nằm ở service riêng

Tách PDP trung tâm giúp thống nhất chính sách nhưng tạo dependency về latency, consistency, availability và quyền sửa policy. Nếu PDP lỗi, một PEP không được coi “không có response = ALLOW”. Cân nhắc policy cache theo TTL/invalidation có kiểm soát, policy snapshot đã duyệt hoặc từ chối tác vụ nhạy cảm.

### 7.3. Deny by default và explicit grants

Một function mới phải **bị từ chối theo mặc định** cho tới khi có owner, permission và policy rõ. Không đặt `@AllowAllInternal` trên route mới vì “chưa kịp làm quyền”.

Mọi ngoại lệ public cần được đánh dấu và review cụ thể, ví dụ health endpoint không chứa dữ liệu nhạy cảm. Tránh một catch-all `if (user) return true` áp dụng cho toàn bộ internal namespace.

## 8. Ví dụ thực thi ở API: kiểm chức năng và tài nguyên

Ví dụ dưới đây mô tả service cho phép editor xuất **một** tài liệu nếu có permission tương ứng và quyền đọc tài nguyên. Nó cố ý không cung cấp endpoint đọc signing key hay xuất toàn bộ tenant.

### 8.1. Định nghĩa contract bảo mật của use case

```ts
type Permission =
  | "document.read"
  | "document.export-one"
  | "document.export-bulk"
  | "document.edit-draft"
  | "tenant.role.assign";

type VerifiedPrincipal = Readonly<{
  actorId: string;
  activeTenantId: string;
  sessionId: string;
}>;

type AuthorizedExportCommand = Readonly<{
  actorId: string;
  tenantId: string;
  documentId: string;
  operation: "document.export-one";
}>;

async function requireFunctionAuthorization(
  principal: VerifiedPrincipal,
  permission: Permission,
  resource: { type: string; id: string; tenantId: string }
): Promise<void> {
  // policyService lấy role/membership/grant từ nguồn đáng tin và
  // kiểm hành động, trạng thái, tenant, resource, thời hạn.
  const decision = await policyService.evaluate({
    subject: principal,
    action: permission,
    resource
  });

  if (decision.effect !== "ALLOW") {
    throw new ForbiddenError();
  }
}

async function exportOneDocument(
  principal: VerifiedPrincipal,
  rawDocumentId: unknown
): Promise<{ jobId: string }> {
  const documentId = documentIdSchema.parse(rawDocumentId);

  // Không tìm mọi tenant theo ID; chỉ tải resource thuộc scope đã verify.
  const document = await documentsRepository.findInTenant(
    principal.activeTenantId,
    documentId
  );
  if (!document) {
    throw new NotFoundError();
  }

  await requireFunctionAuthorization(
    principal,
    "document.export-one",
    {
      type: "document",
      id: document.id,
      tenantId: document.tenantId
    }
  );

  const job = await exportJobService.createAuthorizedJob({
    actorId: principal.actorId,
    tenantId: document.tenantId,
    documentId: document.id,
    operation: "document.export-one"
  } satisfies AuthorizedExportCommand);

  return { jobId: job.id };
}
```

**Đây là pseudocode cấu trúc**, không phải dự án TypeScript độc lập. `VerifiedPrincipal` phải do lớp AuthN thật tạo từ token/session đã xác minh, không từ `req.body` hay header client tự khai; tên type không phải bằng chứng mật mã.

Một `policyService.evaluate()` trả chuỗi `ALLOW` cũng chưa đủ nếu caller có thể tự sửa policy, impersonate principal hoặc bỏ bước kiểm. Trong triển khai cần xác định **nguồn attributes, policy version, failure handling, audit và thời điểm quyết định**.

### 8.2. Không tin `req.body.permission` hoặc `req.body.role`

Một API sai có thể làm:

```ts
// Phản ví dụ: caller chọn chính quyền mà server sẽ kiểm.
const permission = req.body.permission ?? "document.read";
await policyService.requirePermission(user, permission);
await runOperation(req.body.operation);
```

Caller có thể đề nghị chạy `delete` nhưng yêu cầu kiểm `read`. **Permission cần suy ra từ operation đã được code backend xác định**; user chỉ cung cấp những dữ liệu nghiệp vụ được phép.

Nếu endpoint hỗ trợ nhiều action, dùng enum/dispatcher rõ:

```ts
const operationPermissions = {
  publish: "document.publish",
  archive: "document.archive",
  delete: "document.delete"
} as const;

type DocumentOperation = keyof typeof operationPermissions;

async function handleDocumentAction(
  principal: VerifiedPrincipal,
  rawAction: unknown,
  document: ScopedDocument
) {
  const operation: DocumentOperation =
    actionSchema.parse(rawAction); // Chỉ enum publish/archive/delete.

  const permission = operationPermissions[operation];
  await policyService.require({
    principal,
    permission,
    resource: document
  });

  return documentCommandBus.executeAuthorized({
    principal,
    operation,
    document
  });
}
```

`executeAuthorized` ở đây là tên interface minh họa, **không được chấp nhận một cờ `authorized: true` do caller tự tạo** để bỏ kiểm. Một command handler có thể nhận một context có bằng chứng bảo mật do code tin cậy cấp hoặc tự kiểm policy tại service boundary, tùy kiến trúc.

### 8.3. Áp dụng trong controller

```ts
// HTTP adapter chỉ làm AuthN, parse và chuyển vào use case.
app.post(
  "/api/documents/:documentId/export",
  requireVerifiedSession,
  async (req, res) => {
    const principal = req.verifiedPrincipal;
    const result = await exportOneDocument(
      principal,
      req.params.documentId
    );
    res.status(202).json(result);
  }
);
```

Nếu route còn thiếu `requireVerifiedSession`, use case không được “cấp admin theo mặc định” khi principal rỗng. Hợp đồng phải yêu cầu principal đã verify; defense in depth có thể kiểm lại điều kiện bắt buộc trong PEP.

### 8.4. Kiểm quyền vào thời điểm side effect

Nếu hệ thống kiểm export khi enqueue, worker xử lý vài giờ sau khi role bị thu hồi. Cần chính sách rõ:

- **Re-evaluate at execution:** worker xin grant/kiểm quyền trước khi đọc dữ liệu.
- **Approved immutable job:** job có approval snapshot độc lập và grant thời gian ngắn; không dùng session token user sống vô hạn.
- **Revocation semantics:** nếu job bị hủy hoặc permission bị thu hồi, có ngừng job đang chạy không? Nếu không thể ngừng tức thì, độ trễ chấp nhận được là bao nhiêu?

Không để một row trong queue tự trở thành quyền `document.export-bulk` vĩnh viễn.

## 9. Kiểm soát chức năng nhạy cảm: admin, bulk export và đổi role

Một số chức năng cần nhiều hơn một quyền `admin` chung:

- Đổi quyền của user khác.
- Bật chức năng chia sẻ công khai.
- Xuất báo cáo trên hàng chục nghìn tài liệu.
- Sửa retention hoặc xóa vĩnh viễn.
- Đổi cấu hình IAM/SSO.
- Xuất audit trail.
- Duyệt thanh toán, hoàn tiền, khóa tài khoản.

### 9.1. Không cho tự nâng quyền qua role assignment

```text
Caller có tenant.role.assign
    ≠
Caller được gán bất kỳ role nào cho bất kỳ chủ thể nào
```

Ví dụ một tenant admin có thể gán `viewer` hoặc `editor` cho thành viên cùng tenant, nhưng **không được** tự cấp `platform-admin`, `security-audit-admin` hoặc sửa membership ở tenant khác. Nếu role assignment API chỉ kiểm `tenant.role.assign` rồi ghi `roleId` từ body, đó là **vượt quyền ở tham số của chức năng**.

Một chính sách tối thiểu cần kiểm:

1. Caller có permission `tenant.role.assign` trong tenant đang xét.
2. Target membership thuộc đúng tenant.
3. Target role nằm trong **allowlist gán được** theo role/capability của caller.
4. Không tự gán quyền bị chính sách cấm, kể cả qua nhóm/role hierarchy.
5. Các role nhạy cảm cần approval/MFA/step-up theo threat model.
6. Việc ghi quyền có transaction/optimistic locking để chống race và ghi audit.
7. Sau thay đổi, session/token/cache quyền của đối tượng được xử lý theo quy tắc thu hồi.

### 9.2. Pseudocode: kiểm chức năng và quyền gán role

```ts
async function assignTenantRole(
  principal: VerifiedPrincipal,
  targetUserId: string,
  targetRoleId: string
): Promise<void> {
  const membership = await tenantMemberships.findInTenant(
    principal.activeTenantId,
    targetUserId
  );
  if (!membership) throw new NotFoundError();

  await policyService.require({
    principal,
    permission: "tenant.role.assign",
    resource: {
      type: "tenant-membership",
      id: membership.id,
      tenantId: principal.activeTenantId
    },
    context: { targetRoleId }
  });

  // Thực thi bằng transaction/stored policy có điều kiện,
  // không chỉ lấy kết quả check rồi UPDATE role không điều kiện.
  const updated = await tenantMemberships.assignRoleIfStillAllowed({
    tenantId: principal.activeTenantId,
    actorId: principal.actorId,
    membershipId: membership.id,
    roleId: targetRoleId,
    expectedVersion: membership.version
  });
  if (!updated) throw new ConflictOrForbiddenError();
}
```

Phương thức `assignRoleIfStillAllowed` **phải thật sự kiểm lại các invariant liên quan trong transaction hoặc cơ chế nhất quán được thiết kế**. Nếu chỉ đổi `role_id` theo version mà không xét thay đổi quyền gán role của actor, vẫn có TOCTOU.

### 9.3. Separation of Duties (SoD)

Một người có quyền tạo yêu cầu hoàn tiền có thể không được duyệt cùng yêu cầu:

```text
ALLOW refund.approve khi:
  có function permission refund.approve;
  AND request.creatorId != approver.actorId;
  AND request.status == "pending";
  AND amount thuộc limit của approver;
  AND approval policy/cấp xác thực hiện hành thỏa;
  AND transition được ghi nguyên tử.
```

**Có permission không tự vượt constraint SoD**. Role `finance-manager` có thể chứa cả `refund.request` và `refund.approve` để quản lý hai nghiệp vụ khác nhau, nhưng không được tự duyệt khoản mình vừa tạo nếu policy cấm.

### 9.4. Break-glass và Just-In-Time (JIT) privilege

Đối với tác vụ khẩn cấp, có thể thiết kế quyền tạm:

- Cấp cho **principal riêng**, scope/hành động/rủi ro rõ.
- Yêu cầu phê duyệt hoặc step-up auth theo mức độ khẩn cấp.
- Có TTL, lý do sử dụng, ticket/case, audit và cảnh báo.
- Không cho người dùng tự sửa policy để kéo dài quyền hoặc xóa audit.
- Có quy trình review sau sự kiện và thu hồi.

Không dùng `superadmin=true` vô hạn như đường fallback khi hệ thống AuthZ lỗi. Break-glass phải là **quy trình kiểm soát được**, không phải lỗ hổng có chủ đích.

## 10. HTTP route, method và chức năng ẩn

Từng route cần có **chức năng được bảo vệ**, nhưng không nên ánh xạ máy móc:

| HTTP request | Business operation | Điều kiện cần |
| --- | --- | --- |
| `GET /documents/{id}` | `document.read` | AuthN + document ACL |
| `PATCH /documents/{id}` | `document.edit-draft` | Role + field allowlist + draft state |
| `POST /documents/{id}/publish` | `document.publish` | Approval/SoD + state |
| `POST /documents/export` | `document.export-bulk` | Permission riêng + scope + quota |
| `DELETE /documents/{id}` | `document.delete` | Permission riêng + retention policy |
| `POST /users/{id}/roles` | `tenant.role.assign` | Target role/tenant constraint |
| `POST /audit/export` | `audit.export` | Audit role riêng, recipient/data scope |
| `POST /keys/{id}/rotate` | `key.rotate` | Key scope và control-plane approval |

`GET` không đồng nghĩa an toàn để public; route GET có thể tải dữ liệu bí mật hoặc kích hoạt side effect sai thiết kế. `POST` cũng không tự là admin-only. **Quyền theo ý nghĩa nghiệp vụ**, không chỉ HTTP method.

### 10.1. Các đường phát hiện BFLA

- Endpoint `/admin` thiếu middleware hoặc rule bị đặt sau handler.
- Alias route (`/v1`, `/internal`, `/legacy`, `/mobile`) dùng lại function nhưng không có AuthZ.
- Chức năng tạo từ RPC/GraphQL nên không xuất hiện trong bảng route REST.
- Một URL redirect/forward cho phép gọi handler khác với quyền đã kiểm.
- Cấu hình allowlist route dùng prefix quá rộng, ví dụ cho `/api/publication/admin` lọt rule `/api/public*`.
- Middleware chỉ bảo vệ `POST` mà route tương đương còn nhận `PUT` hoặc `PATCH`.
- Admin import/export chạy qua task queue không có quyền tại consumer.
- Framework thêm debug/actuator/admin endpoint vào production.

Một cách phòng vệ là **tạo route/function inventory** và yêu cầu mỗi entry point gắn policy hoặc explicit-public exception có lý do/owner.

### 10.2. Đừng dựa vào URL khó đoán

Đổi `/admin/export-all` thành `/internal/x9d2/export` không tạo quyền. Endpoint không được liệt kê trong UI, tài liệu API hoặc search engine vẫn có thể bị gọi. **Security through obscurity** chỉ là lớp hỗ trợ nhỏ, không thay AuthZ.

### 10.3. Request body có thể điều khiển chức năng

Một endpoint `POST /actions` dùng `{"operation":"deleteAll"}` phải kiểm permission **sau khi parse operation**, trước khi thực thi. Không dùng một permission `generic.action` cho những operation có mức rủi ro khác nhau.

### 10.4. Mass assignment và chức năng gián tiếp

Một API update profile cho phép set `isAdmin` có thể tạo **khả năng thực thi chức năng quản trị ở request sau**, dù route hiện tại chỉ mang tên “update profile”.

Tránh:

```ts
// Phản ví dụ: ghi cả field mà client gửi.
await usersRepository.update(userId, req.body);
```

Dùng DTO allowlist và chính sách riêng cho thao tác cấp quyền; không cho người dùng thay `roles`, `permissions`, `tenantId`, `ownerId` hoặc `isSuperAdmin` qua API thường.

## 11. GraphQL: một endpoint có nhiều operation và field

GraphQL thường có một HTTP endpoint `/graphql` nhưng rất nhiều queries/mutations. Kiểm quyền “đã login để gọi /graphql” **không bảo vệ từng mutation**.

### 11.1. Ví dụ schema

```graphql
type Mutation {
  updateDocumentTitle(id: ID!, title: String!): Document!
  publishDocument(id: ID!): Document!
  exportTenantDocuments(tenantId: ID!): ExportJob!
  assignTenantRole(userId: ID!, roleId: ID!): Membership!
}

type Query {
  document(id: ID!): Document
  auditEvents(tenantId: ID!): [AuditEvent!]!
}
```

Các mutation cần permission khác nhau. Data loader/resolver cũng cần scope để không lấy/ghi dữ liệu của tenant khác.

### 11.2. Kiểm tại resolver và use case

```ts
const resolvers = {
  Mutation: {
    publishDocument: async (
      _: unknown,
      args: { id: string },
      context: VerifiedGraphQLContext
    ) => documentCommands.publish({
      principal: context.principal,
      documentId: args.id
    }),

    exportTenantDocuments: async (
      _: unknown,
      args: { tenantId: string },
      context: VerifiedGraphQLContext
    ) => exportCommands.exportBulk({
      principal: context.principal,
      requestedTenantId: args.tenantId
    })
  }
};
```

Các command handlers phải kiểm đúng `document.publish` và `document.export-bulk` cùng tenant/resource constraints. Nếu resolver chỉ gọi function không bảo vệ, có thể tạo BFLA dù HTTP middleware vẫn có AuthN.

### 11.3. Query fields và nested relations

Một user có thể được truy vấn document summary nhưng **không được đọc field `privateBody`, `auditTrail` hoặc `accessPolicy`**. GraphQL cần kiểm field-level/output authorization phù hợp và giới hạn traversal qua nested relations.

GraphQL alias, fragments và batching có thể làm nhiều operation chạy trong một request; kiểm quyền theo operation/resolver, không dựa vào tên query do client tự đặt.

### 11.4. Tại sao kiểm permission ở GraphQL schema chưa đủ?

Một decorator/annotation trên mutation có thể chặn đường GraphQL, nhưng REST route hoặc queue consumer gọi thẳng use case vẫn có thể bypass. **Hợp đồng quyền ở tầng nghiệp vụ** giúp mọi entry point phải được kiểm hoặc phải cung cấp bằng chứng thực thi quyền tương ứng.

## 12. gRPC, WebSocket và event-driven entry points

### 12.1. gRPC service methods

```proto
service DocumentAdmin {
  rpc PublishDocument(PublishDocumentRequest)
      returns (PublishDocumentResponse);
  rpc ExportAllDocuments(ExportAllDocumentsRequest)
      returns (ExportJobResponse);
  rpc AssignTenantRole(AssignTenantRoleRequest)
      returns (AssignTenantRoleResponse);
}
```

Một gRPC interceptor có thể xác thực peer/token và chặn sớm theo **full method name**, nhưng resource/context policy vẫn cần được thực thi trong handler/use case. Không coi mTLS chứng minh caller workload như quyền gọi mọi method.

### 12.2. WebSocket: kết nối hợp lệ không cấp mọi message

Sau khi handshake, client có thể gửi nhiều message:

```json
{
  "type": "document.publish",
  "documentId": "doc-901"
}
```

Kiểm authentication ở handshake không đủ nếu server nhận mọi `type` và dispatch không kiểm permission. Hành vi bảo vệ:

1. Kiểm session/token khi bắt đầu connection theo protocol.
2. Parse/validate từng loại message và map sang permission do server kiểm soát.
3. Kiểm scope resource/tenant cho từng hành động nhạy cảm.
4. Xử lý session expiry/revocation/reconnect theo chính sách.
5. Giới hạn subscribe/publish channel và dữ liệu có thể nhận.
6. Rate limit, max payload, audit và close connection khi vi phạm phù hợp.

Đối với WebSocket subscription, quyền **nhận dữ liệu** cũng cần kiểm, không chỉ quyền gửi message. Một topic nội bộ chứa toàn bộ tenant có thể làm lộ dữ liệu qua subscribe.

### 12.3. Queue consumer là một entry point khác

Một job từ queue có thể chứa `{"action":"exportAll","tenantId":"tenant-A"}`. Broker ACL chứng minh producer được phép publish, **không chứng minh producer hoặc end user có `document.export-bulk`**.

Consumer nên:

- Xác thực producer/workload theo mô hình broker.
- Validate event type/schema và chỉ chấp nhận action đã khai báo.
- Tra job record/grant do issuer có thẩm quyền cấp với **operation, actor, tenant, resource, TTL, trạng thái**.
- Xác minh worker identity có quyền thực thi loại job đó.
- Không dùng permission từ message như một claim tự khai.
- Kiểm quyền/approval ở thời điểm cần trước side effect.
- Xử lý idempotency/replay/lease; không tạo nhiều export trái policy.

### 12.4. Scheduled task và maintenance CLI

Một scheduled job chạy bằng service account production không nên được coi **có mọi business permission**. Xác định job identity, purpose, phạm vi dữ liệu, policy riêng và audit. Với admin CLI/batch repair, cấp quyền theo công việc và thời gian, không dùng shared root account không truy vết.

### 12.5. Không phải job nào cũng cần user sống mãi

Một hệ thống có thể phát job grant sau khi user phê duyệt một tác vụ dài hạn. Khi user logout, job có tiếp tục hay không là **quyết định nghiệp vụ**, cần được ghi trong grant và lifecycle. Không tự dùng token session hết hạn như cách cấp quyền cho worker; cũng không tin message vô hạn sau khi job bị hủy.

## 13. Policy-as-code và enforcement có thể kiểm chứng

Khi số lượng operations/roles tăng, việc kiểm quyền rải rác bằng `if (role === "admin")` dễ gây sai lệch. Một **policy-as-code** được version hóa có thể giúp kiểm soát quyền có hệ thống, nếu mọi đường thực thi đều gọi policy và danh tính/thuộc tính được lấy từ nguồn đáng tin.

### 13.1. Chính sách khái niệm theo operation

```text
FUNCTION: document.publish
SUBJECT: authenticated actor with permission document.publish
RESOURCE: document in actor's authorized tenant
STATE: reviewed and ready to publish
CONSTRAINT: creator cannot self-approve if SoD requires
CONTEXT: policy/approval still valid
DECISION: ALLOW only when all required predicates hold
DEFAULT: DENY
```

**Permission là một điều kiện**; tenant/resource/state/SoD cũng là điều kiện. Đừng tách role checking thành chức năng riêng và tin rằng role `tenant-admin` đã bao quát tất cả.

### 13.2. Ví dụ Rego (OPA) để thảo luận

Đoạn sau minh họa ngôn ngữ policy. Nó không tự thực thi trên endpoint và chưa bao gồm đầy đủ nghiệp vụ, authorization cache, attribute provenance hoặc transaction.

```rego
package documents.function_authz

default allow := false

allow if {
  input.action == "document.publish"
  input.subject.authenticated == true
  input.subject.permissions[_] == "document.publish"
  input.subject.active_tenant_id == input.resource.tenant_id
  input.resource.status == "reviewed"
  input.resource.creator_id != input.subject.actor_id
}

allow if {
  input.action == "document.read"
  input.subject.authenticated == true
  input.subject.permissions[_] == "document.read"
  input.subject.active_tenant_id == input.resource.tenant_id
  input.resource.readable_by[_] == input.subject.actor_id
}
```

Ở đây:

- `default allow := false` thể hiện **deny by default**.
- Mỗi rule xác định **đúng một operation** và những điều kiện tương ứng.
- `permissions` và các thuộc tính actor/resource **phải được phía server xác minh**; không cho client tự gửi chúng vào input policy.
- Các trường như `readable_by` chỉ là mô hình minh họa; với số lượng ACL lớn cần dịch vụ quan hệ/quyền hoặc DB query theo kiến trúc.
- Nếu chính sách SoD không áp dụng cho mọi publication, hãy diễn đạt khác phù hợp hợp đồng nghiệp vụ; không sao chép máy móc.
- PEP phải **bắt buộc sử dụng kết quả** trước side effect; một Rego rule đúng nhưng không được gọi thì không bảo vệ gì.

### 13.3. Chính sách cần version và review

Ví dụ một policy thay đổi để role `editor` có `document.export-bulk`. Đây là thay đổi **mở rộng đặc quyền**, cần:

1. Owner nghiệp vụ và security review theo mức rủi ro.
2. Tác động lên tenants, active sessions, job grants và API clients.
3. Test dương tính cho trường hợp được cấp mới.
4. Test âm tính cho những actor vẫn phải bị từ chối.
5. Release/rollback plan không tạo đường quyền cũ bị quên.
6. Audit policy version và quyền sửa policy ở control plane độc lập.

Không để một runtime service có quyền `policy.evaluate` đồng thời tự sửa toàn bộ policy cấp quyền cho chính nó.

## 14. Authorization tại dữ liệu và vấn đề TOCTOU

Một request có thể đi qua:

```text
Load resource → Check function/ACL → Wait on dependency → Write DB
```

Nếu quyền hoặc trạng thái tài nguyên đổi giữa check và use, quyết định trước đó có thể không còn hợp lệ. Đây là **time-of-check to time-of-use (TOCTOU)**.

### 14.1. Không chỉ check rồi UPDATE toàn bộ

Phản ví dụ:

```ts
// Phản ví dụ: trạng thái có thể đổi sau check.
const doc = await documentsRepository.findAny(documentId);
await policy.require(principal, "document.publish", doc);
await documentsRepository.updateStatus(documentId, "published");
```

Giữa check và write, document có thể bị khóa, chuyển tenant theo một workflow đặc biệt, hoặc approval bị thu hồi. Method `updateStatus` không áp dụng lại invariant nào.

### 14.2. Dùng điều kiện tại lúc ghi

```sql
UPDATE documents
SET status = 'published',
    version = version + 1
WHERE document_id = :authorized_document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'reviewed'
  AND version = :expected_version
RETURNING document_id, version;
```

Truy vấn giữ **tenant, state và version invariant** ngay tại thời điểm DB ghi. Nhưng nó **không kiểm actor có permission document.publish**, vì phần đó được xử lý ở policy/use-case layer.

Nếu quyền actor hoặc approval cũng có thể đổi ngay trước write và yêu cầu tính nhất quán mạnh, cần thiết kế transaction, locking hoặc kiểm policy tương ứng trong cùng ranh giới giao dịch/nguồn có thẩm quyền. Một conditional update chỉ bảo vệ **các điều kiện được biểu diễn trong câu lệnh**.

### 14.3. Chức năng trải qua nhiều hệ thống

Xuất dữ liệu có thể cần đọc DB, render PDF, ghi object store và cấp signed URL. Khó áp dụng một transaction duy nhất. Thiết kế cần:

- Job record có trạng thái, lease và idempotency.
- Grant hẹp cho Data API và object storage.
- Kiểm lại quyền/approval trước những side effects nhạy cảm theo policy.
- Cleanup output khi job lỗi/hủy hoặc quyền bị thu hồi.
- Audit tách `ALLOW` và `EXECUTED`.

Không coi quyết định `ALLOW` ở API lúc tạo job là “tấm vé” cho worker làm mọi hành động tương lai.

## 15. Batch và bulk authorization: quyền theo từng thao tác và từng phần tử

Một lỗi phổ biến là user có quyền `document.read` cho từng tài liệu rồi API cho họ gọi `export-all` vì “nó chỉ lặp nhiều lần read”. **Bulk export là chức năng riêng**, có rủi ro định lượng dữ liệu, quota, recipient và giám sát khác.

### 15.1. Chức năng bulk phải có policy riêng

```text
ALLOW export-bulk khi:
  actor có permission document.export-bulk;
  AND tenant nằm trong phạm vi actor/job;
  AND tập resource được xác minh theo policy;
  AND dữ liệu thuộc loại được phép xuất;
  AND approval/quota/batch size được đáp ứng;
  AND output/recipient/retention được phê duyệt.
```

Nếu user chỉ có `document.export-one`, họ không được phép thay bằng `document.export-bulk`. Việc gọi nhiều lần export-one để thu thập dữ liệu hàng loạt cũng cần quota/abuse policy tương xứng, nhưng không phải bằng chứng có permission bulk.

### 15.2. Danh sách ID không đồng nghĩa tất cả ID đều được cấp quyền

```json
{
  "documentIds": ["doc-91", "doc-92", "doc-93"],
  "format": "pdf"
}
```

Server phải xác minh từng ID theo tenant, ACL, trạng thái và grant. Chính sách batch nên định nghĩa rõ:

- **All-or-nothing:** nếu một item không được phép, từ chối toàn bộ yêu cầu; phù hợp với nhiều thao tác nhạy cảm.
- **Partial result:** xử lý chỉ item được phép; cần đặc biệt cẩn thận không tiết lộ ID có tồn tại, lý do từ chối hoặc metadata ngoài quyền.

Không tự giả định partial success an toàn; quyết định theo nghiệp vụ và chính sách không tiết lộ thông tin.

### 15.3. Quota và rate limiting khác permission

Quota giới hạn số lần/tổng dữ liệu, **không cấp quyền**. Một user thiếu `export-bulk` nhưng chưa dùng quota vẫn phải bị từ chối. Một user có `export-bulk` nhưng đã vượt quota cũng có thể bị hạn chế.

### 15.4. Export output cũng có authorization

Ngay cả khi user được phép **khởi tạo export**, đường tải kết quả cần:

- Đúng recipient hoặc bearer grant được cấp theo chính sách.
- Scope đúng object/job và TTL.
- Không cấp link tải cho user khác chỉ vì họ biết job ID.
- Quy định khi actor mất quyền hoặc job bị hủy.
- Không log signed URL hoặc gửi sang consumer không cần.

## 16. API gateway, network và IAM không tự thay function authorization

Một Gateway có thể chặn route theo role, nhưng business service vẫn phải tự hiểu quyền khi một use case được gọi trực tiếp từ worker, GraphQL hoặc admin CLI. Một **private network** giúp giảm reachability chứ không tự trao quyền.

### 16.1. Ba tầng bảo vệ khác nhau

| Tầng | Vai trò | Lỗi khi quá tin |
| --- | --- | --- |
| **Network/Gateway** | Giảm entry points, xác thực, rate limit, chặn sớm | Một caller internal/bypass route được admin quyền |
| **Application function PEP** | Kiểm actor/workload có được gọi use case không | Nếu bỏ check, route công khai thực thi chức năng nhạy cảm |
| **Data service/DB/IAM** | Giới hạn tài nguyên/dữ liệu và đặc quyền runtime | Nếu dùng credential admin chung, RCE bypass mọi service check |

Chỉ cần một service bị RCE có DB admin credential, nó có thể gọi SQL trực tiếp dù endpoint REST có BFLA policy đúng. **Least privilege ở runtime** giúp giảm blast radius nhưng không thay policy nghiệp vụ.

### 16.2. mTLS/identity vẫn cần chức năng cụ thể

`mTLS peer=analytics-prod` có thể chứng minh workload identity, không tự cấp quyền `tenant.role.assign` hay `audit.export`. Service nhận cần map identity vào **action/grant**.

### 16.3. Token scope và OAuth audience

Access token có scope `documents:read` không nên được dùng để gọi `documents:delete`. Một token có chữ ký đúng nhưng `aud` dành cho Document API không tự hợp lệ với Admin API. Verifier phải kiểm đúng issuer, audience, token profile/time và các thuộc tính liên quan.

**Scope** không nhất thiết chỉ tới đúng một object; nếu token có scope chung, resource ACL/tenant check vẫn cần. Không nhầm ID token của OIDC với một access token cho mọi API.

### 16.4. Service account và delegated execution

Worker có quyền `job:execute-approved-export` không tự có quyền `job:create-export-all`. Một user ở Gateway có thể tạo job chỉ nếu có `document.export-one`; Job Service phải ràng buộc operation/tenant/resource vào grant. Worker không được tự sửa `operation=export-bulk` trong message.

## 17. Thu hồi quyền, cache quyết định và thay đổi vai trò

Authorization là trạng thái có thể thay đổi: role bị thu hồi, user chuyển tenant, file đổi owner, grant hết hạn, business state chuyển sang `locked`.

### 17.1. Vì sao cache `ALLOW` nguy hiểm?

Một policy cache giữ `allow(user-17, export-bulk)=true` trong 24 giờ có thể tiếp tục chấp nhận user sau khi admin thu hồi quyền lúc 10:00. Độ trễ thu hồi phải được thiết kế theo mức rủi ro.

Cache key cần cân nhắc:

- Principal/tenant/resource/action và những attributes thay đổi quyết định.
- Policy version và grant/session version nếu có.
- TTL không vượt thời gian hiệu lực của bằng chứng và cam kết thu hồi.
- Invalidation khi role/ACL/grant thay đổi.
- Failure mode khi PDP/cache không sẵn sàng.

Một cache key chỉ gồm `userId` sẽ làm một quyết định cho `document.read` bị dùng nhầm cho `document.export-bulk` nếu không gắn action.

### 17.2. JWT chứa role có thể stale

Nếu token tự chứa role cũ và còn hạn, service chỉ kiểm chữ ký/`exp` có thể chấp nhận role chưa được thu hồi. Với chức năng nhạy cảm, cân nhắc:

- Access token TTL phù hợp.
- Tra quyền hiện tại hoặc policy/grant state ở server.
- Session revocation và policy version.
- Token exchange/JIT grant ngắn hạn cho tác vụ đặc biệt.

Không có một cơ chế thu hồi thống nhất cho mọi hệ thống; cần mô tả **giới hạn thời gian quyền còn hiệu lực** và kiểm chứng.

### 17.3. Grant được ủy nhiệm có thời hạn riêng

Một job được phê duyệt hôm qua có thể được thực thi hôm nay theo business contract. Điều đó không có nghĩa user session phải còn sống hoặc admin role có thể được thừa kế vô hạn. Grant cho worker cần issuer/subject/audience/action/resource/expiry/state và có quy tắc hủy.

### 17.4. Version policy và sự tương thích

Khi thêm operation mới, những roles cũ không nên tự được cấp quyền chỉ do permission mapping wildcard như `document.*`. Kiểm tra **role expansion**, wildcard scope và sự thay đổi theo version để tránh nới quyền ngầm.

## 18. Fail securely, trạng thái lỗi và chống side channel

### 18.1. Bảng hành vi lỗi

| Trường hợp | Hành vi gợi ý | Sai lầm |
| --- | --- | --- |
| Không có AuthN hợp lệ | Không thực hiện chức năng riêng tư; phản hồi theo giao thức | Tạo principal `admin` mặc định |
| User có session nhưng thiếu function permission | Từ chối; không thực hiện side effect | Chỉ ẩn nút trên UI |
| Có function permission, sai tenant/resource | Từ chối hoặc không tiết lộ sự tồn tại theo policy | Bỏ tenant filter |
| Policy Service timeout | Không cấp quyền mới thiếu chứng cứ | `catch { return ALLOW; }` |
| JWT sai issuer/audience | Từ chối dù cùng mạng/CA | Chấp nhận mọi token nội bộ |
| ACL thay đổi giữa check và use | Transaction/conditional action xử lý conflict | Ghi dữ liệu không điều kiện |
| Batch chứa item ngoài scope | Từ chối hoặc partial theo policy đã duyệt | Xuất toàn bộ trước rồi lọc file |
| Job bị hủy/revoke | Không cấp Data API access mới | Tin message từ queue vĩnh viễn |
| Audit policy bắt buộc unavailable | Hành vi đã được định nghĩa: từ chối tác vụ đặc biệt hoặc kênh bền vững dự phòng | Ghi “success/audited” khi chưa có evidence |
| Policy thay đổi gây lỗi | Rollback có kiểm soát, không mở wildcard | Tắt middleware trên `/admin/*` |

### 18.2. HTTP status khác enforcement

Thông thường:

- **401 Unauthorized:** thiếu/không có thông tin xác thực hợp lệ; tên mã không có nghĩa “đã xác thực nhưng thiếu quyền”.
- **403 Forbidden:** principal được xác thực nhưng không được thực hiện hành động.
- **404 Not Found:** có thể được dùng để tránh tiết lộ tài nguyên không thuộc quyền; cần nhất quán với API contract.
- **409 Conflict:** trạng thái/version thay đổi, thao tác không còn phù hợp.
- **429 Too Many Requests:** quota/rate limit, không phải chứng minh có quyền.
- **503 Service Unavailable:** dependency/policy unavailable; **không có side effect** nếu quyền bắt buộc chưa xác minh.

Mã phản hồi là quyết định API, **điều kiện bắt buộc là không thực thi trái phép**. Không trả role/ACL chi tiết, tên resource hoặc dữ liệu riêng tư trong error message để caller đoán sự tồn tại tài nguyên.

### 18.3. Chặn enumeration

Nếu chức năng `GET /admin/users/{id}` trả `403` cho ID tồn tại và `404` cho ID không tồn tại, caller có thể suy ra sự tồn tại user. Cần xem có thể dùng phản hồi đồng nhất cho tài nguyên ngoài quyền và quản lý latency/error detail phù hợp.

Không áp dụng “trả 404 cho mọi lỗi” như lời giải chung: client hợp lệ vẫn cần phân biệt lỗi xác thực/quota/conflict theo contract. Lựa chọn phải được threat model và product requirements chấp nhận.

### 18.4. Log deny với metadata tối thiểu

```json
{
  "event": "function_authorization.decision",
  "actorId": "verified-user-17",
  "executorId": "document-api-prod",
  "tenantId": "tenant-A",
  "operation": "document.export-bulk",
  "resourceType": "document-collection",
  "policyVersion": "authz-2026-12",
  "decision": "DENY",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "requestId": "req-218"
}
```

Không log raw access token, cookie, body, signed URL hoặc danh sách hàng nghìn resource IDs vào audit. Metadata actor/resource vẫn có thể nhạy cảm, cần quyền đọc và retention phù hợp. Audit decision và **outcome thực tế** có thể là hai sự kiện khác nhau.

## 19. Threat model cho function-level authorization

### 19.1. Tài sản và tác động

Một chức năng bị gọi trái quyền có thể gây:

- **Confidentiality:** xuất toàn bộ tài liệu, danh sách khách hàng hoặc audit records.
- **Integrity:** sửa ACL, công bố tài liệu chưa duyệt, xóa hồ sơ hoặc chỉnh policy.
- **Availability:** chạy maintenance/rebuild/truncate, tạo hàng triệu job, xóa backup.
- **Financial/business impact:** hoàn tiền trái phép, thay người nhận thanh toán, khóa tài khoản.
- **Control-plane compromise:** sửa IAM, signing configuration, service accounts hoặc phá audit.

Không đánh giá mức rủi ro chỉ theo route `GET/POST` hay tên `internal`. Một function `runReport` có thể gián tiếp đọc nhiều dữ liệu hơn `getDocument`.

### 19.2. Các khả năng của đối thủ

Giả định attacker có thể:

1. Có tài khoản viewer/editor hợp lệ trong tenant A.
2. Thay URL, HTTP method, body, GraphQL operation hoặc WebSocket message.
3. Đoán/biết ID tài nguyên của tenant khác.
4. Dùng app cũ hoặc mobile client gửi request không qua UI mới.
5. Gọi direct internal endpoint sau khi chiếm một workload.
6. Replay queue event/job ID đã có.
7. Tận dụng role/permission cũ chưa bị thu hồi trong cache.
8. Lợi dụng service account có quyền DB/IAM rộng sau RCE.

BFLA đặc biệt nguy hiểm ở trường hợp **attacker là user đã đăng nhập và có quyền hợp lệ thấp hơn**. Họ không cần đánh cắp session admin nếu một function bị lộ.

### 19.3. Attack tree: thực hiện chức năng không được cấp

```mermaid
flowchart TD
    ROOT["Mục tiêu: chạy function ngoài quyền"]
    UI["UI che nút, backend không kiểm"]
    ALIAS["Route alias / legacy / khác HTTP method"]
    RPC["GraphQL / gRPC / WebSocket"]
    JOB["Queue / scheduled task / job replay"]
    ROLE["Role assignment / mass assignment"]
    BYPASS["DB / IAM / private service bypass"]
    STALE["Cached ALLOW / stale token / long-lived grant"]

    UI --> ROOT
    ALIAS --> ROOT
    RPC --> ROOT
    JOB --> ROOT
    ROLE --> ROOT
    BYPASS --> ROOT
    STALE --> ROOT
```

Đây là cây **các đường tấn công cần đánh giá**, không có nghĩa mọi ứng dụng đều có toàn bộ lỗi. Mỗi nhánh phải có ít nhất một enforcement/control và bài test/quan sát tương ứng.

### 19.4. Blast radius khi một route hoặc workload bị chiếm

| Vị trí bị chiếm/lỗi | Đường lạm dụng | Boundary hạn chế |
| --- | --- | --- |
| Viewer session | Gọi `document.export-bulk` trực tiếp | Function PEP + tenant/data policy |
| Editor có quyền sửa | Đổi field role/owner qua body | DTO allowlist + permission riêng |
| GraphQL resolver | Gọi use-case admin không kiểm | Use-case PEP |
| Queue producer | Gửi job `exportAll` giả | Job Service cấp grant, consumer recheck |
| Internal worker | Gọi Admin API bằng private IP/mTLS | Workload-to-function AuthZ |
| Document API RCE | Gọi DB trực tiếp ngoài policy helper | DB role/RLS/Data API/IAM tách biệt |
| Tenant admin | Gán platform-admin hoặc tự duyệt | Role assignment constraint/SoD |
| Policy administrator | Nới wildcard quyền | Review, SoD, audit độc lập, drift detection |

**Defense in depth** cần những lớp có năng lực độc lập. Nhiều hàm helper trong cùng process nhưng chạy dưới một DB superuser không tạo nhiều ranh giới chắc chắn trước RCE.

## 20. Thiết kế bộ kiểm thử BFLA theo ma trận

Một bài test `viewer bị 403 ở /admin` là cần thiết, nhưng chưa đủ. Phải kiểm **operation thực tế**, mọi entry points và bối cảnh actor–tenant–resource.

### 20.1. Ma trận quyền tối thiểu

| Test actor | Operation | Tài nguyên/trạng thái | Kỳ vọng |
| --- | --- | --- | --- |
| Unauthenticated | `document.read` | Private document A | DENY |
| Viewer tenant A | `document.read` | Document A có ACL | ALLOW |
| Viewer tenant A | `document.edit-draft` | Draft A | DENY |
| Viewer tenant A | `document.export-bulk` | Tenant A | DENY |
| Editor tenant A | `document.edit-draft` | Draft A đã được cấp | ALLOW |
| Editor tenant A | `document.publish` | Draft A chưa review | DENY |
| Editor tenant A | `document.edit-draft` | Document B tenant B | DENY |
| Export operator tenant A | `document.export-one` | Doc A có grant | ALLOW |
| Export operator tenant A | `document.export-bulk` | Tenant A | DENY nếu không có grant bổ sung |
| Tenant access admin A | `tenant.role.assign` | Gán viewer trong tenant A | ALLOW theo policy |
| Tenant access admin A | `tenant.role.assign` | Gán platform-admin | DENY |
| Tenant access admin A | `tenant.role.assign` | User tenant B | DENY |
| Role-less workload | `audit.export` | Tenant A | DENY |
| Platform ops workload | `iam.policy.edit` | Production | Chỉ khi grant/phê duyệt riêng hợp lệ |

Đây là **chính sách minh họa**; khi triển khai dùng permissions và use cases thực tế của sản phẩm. Test nên khởi tạo actor với quyền không thừa để tránh “pass vì fixture là admin”.

### 20.2. Negative tests theo bề mặt

| Bề mặt | Cách kiểm thử | Bất biến cần chứng minh |
| --- | --- | --- |
| UI | User ẩn nút rồi gửi HTTP thủ công | UI visibility không cấp quyền |
| REST | Viewer gọi trực tiếp `POST /admin/export-all` | BFLA denied trước khi enqueue |
| Method alias | Dùng `PUT/PATCH` hoặc legacy route tương đương | Không có đường quyền yếu hơn |
| Internal route | Workload cùng VPC nhưng sai identity/permission | Không tự tin IP nội bộ |
| GraphQL | Mutation quản trị qua `/graphql` | Resolver/use case kiểm function |
| GraphQL batch/alias | Một request chứa nhiều mutation | Mỗi operation được kiểm |
| gRPC | Method admin qua peer mTLS không có grant | Không coi mTLS là role admin |
| WebSocket | Sau handshake gửi `document.publish` | Authorization trên từng action |
| Queue | Producer publish job `exportAll` không được phép | Consumer/Job Service DENY |
| Scheduled task | Job khác purpose gọi shared handler | Không dùng service admin privilege chung |
| Mass assignment | Client gửi `roles:["platform-admin"]` khi sửa profile | Không có thay đổi quyền |
| Role assignment | Tenant admin gán role cao hơn quyền mình | Bị từ chối |
| SoD | Người tạo hoàn tiền tự duyệt | Bị từ chối dù có permission tổng quát |
| BOLA + BFLA | Actor có function permission nhưng sai tenant | Bị từ chối |
| Stale authorization | Revoke role rồi dùng session/cache cũ | Theo cam kết revocation, không ALLOW quá hạn |
| Job replay | Gửi lại event sau khi job hủy | Không tạo side effect trái policy |
| PDP outage | Policy service timeout | Không fail-open |
| DB bypass | Workload caller thử UPDATE raw table | DB/IAM giới hạn theo kiến trúc |
| Audit | Actor gây deny | Có audit tối thiểu, không lộ raw token |

### 20.3. Unit test policy

```ts
describe("function authorization", () => {
  it("denies export-bulk to a viewer", async () => {
    const decision = await testPolicy.evaluate({
      subject: fixtureViewer("tenant-A"),
      action: "document.export-bulk",
      resource: fixtureTenant("tenant-A")
    });
    expect(decision.effect).toBe("DENY");
  });

  it("denies role escalation by tenant admin", async () => {
    const decision = await testPolicy.evaluate({
      subject: fixtureTenantAccessAdmin("tenant-A"),
      action: "tenant.role.assign",
      resource: fixtureMembership("tenant-A", "user-77"),
      context: { targetRoleId: "platform-admin" }
    });
    expect(decision.effect).toBe("DENY");
  });
});
```

Unit test policy cho phép kiểm sâu các tổ hợp điều kiện, nhưng **không chứng minh route thật đã gọi policy**. Cần integration và end-to-end tests.

### 20.4. Integration test qua HTTP

```ts
describe("POST /api/admin/documents/export-all", () => {
  it("does not create a job for logged-in viewer", async () => {
    const viewer = await fixtureIdentityWithRole("viewer", "tenant-A");
    const before = await exportJobs.countForTenant("tenant-A");

    const response = await apiTestClient
      .asAuthenticated(viewer)
      .post("/api/admin/documents/export-all")
      .send({ tenantId: "tenant-A" });

    expect(response.status).toBe(403);
    expect(await exportJobs.countForTenant("tenant-A")).toBe(before);
  });
});
```

Đây là ví dụ cú pháp test **phụ thuộc test runner/fixture**, không chạy độc lập. Điểm quan trọng là kiểm **không có side effect** chứ không chỉ mã phản hồi: một handler có thể enqueue job rồi mới trả 403.

### 20.5. Test với phiên bản policy thực và identity thật

Trong môi trường test được ủy quyền:

- Gọi API với **session/access token hợp lệ của viewer**, không chỉ giả object `role=viewer`.
- Dùng client certificate/service identity thực để thử internal routes.
- Test DB role, broker ACL và worker grant qua enforcement thật.
- Kiểm policy cache, session revocation và condition của resource.
- Test trước/sau migration hoặc thay role hierarchy.
- Không thử khai thác trên hệ thống bên ngoài phạm vi được phép.

### 20.6. Mutation tests: buộc test bắt được thiếu AuthZ

Trong môi trường kiểm thử, tạm:

1. Loại `requirePermission("document.export-bulk")` trên route export.
2. Cho `editor` được wildcard `document.*`.
3. Bỏ kiểm `targetRoleId` trong role assignment.
4. Bỏ `tenant_id` trong repository.
5. Tắt AuthZ ở GraphQL mutation nhưng giữ REST check.
6. Cho queue consumer tin `actorRole` trong message.
7. Sửa PDP timeout handler thành `ALLOW`.

Bộ test hoặc policy gate **phải phát hiện** các thay đổi đó. Nếu không, bộ kiểm thử chưa chứng minh bất biến function-level authorization.

## 21. Route/operation inventory và CI gate

Hệ thống phát triển liên tục dễ thêm một endpoint mới mà quên gắn policy. Một cách phòng ngừa là **yêu cầu mỗi operation có security metadata**.

### 21.1. Danh mục entry point

```yaml
# Contract inventory minh họa, chưa phải cấu hình thực thi.
operations:
  - entryPoint: "POST /api/documents/{id}/export"
    operation: document.export-one
    owner: documents-team
    access: authenticated
    permission: document.export-one
    resourceType: document

  - entryPoint: "POST /api/admin/documents/export-all"
    operation: document.export-bulk
    owner: documents-team
    access: authenticated
    permission: document.export-bulk
    resourceType: document-collection

  - entryPoint: "GraphQL Mutation.assignTenantRole"
    operation: tenant.role.assign
    owner: identity-team
    access: authenticated
    permission: tenant.role.assign
    resourceType: tenant-membership

  - entryPoint: "Queue document.export.requested.v1"
    operation: job.execute-document-export
    owner: export-team
    access: workload-and-job-grant
    permission: job.execute-document-export
    resourceType: export-job

  - entryPoint: "GET /health/live"
    operation: health.liveness
    owner: platform-team
    access: explicit-public
    permission: null
    resourceType: none
```

Không đặt `explicit-public` cho một endpoint nhạy cảm chỉ để vượt CI. Mỗi exception public cần owner, dữ liệu trả về, giới hạn abuse và lý do rõ ràng.

### 21.2. CI kiểm “mọi operation có policy”

Một test route inventory nên:

1. Lấy tập routes/resolvers/RPC methods/consumer handlers **đã đăng ký thực tế** từ framework/build artifacts.
2. Đối chiếu với danh mục operations và permission.
3. Fail nếu có entry point mới thiếu policy hoặc explicit-public exception.
4. Kiểm role/permission catalog không cho grants wildcard trái policy.
5. Có negative tests sinh từ ma trận những role không được phép.
6. Kiểm sự thay đổi role/permission mapping cần owner/security review tương xứng.

Không chỉ grep chuỗi `authorize` trong source: một hàm có thể tồn tại nhưng không chạy, hoặc chạy sau side effect.

### 21.3. OpenAPI và GraphQL schema giúp nhưng không đủ

OpenAPI security scheme mô tả loại xác thực và scope giao thức; chưa chắc biểu diễn đủ BFLA theo resource/tenant và workflow approval. GraphQL schema có mutation names nhưng không tự chứng minh policy được cưỡng chế.

Hãy coi schema/inventory là **nguồn tạo test và review**, còn quyền phải được xác minh ở runtime.

## 22. Quan sát, audit và phản ứng khi có dấu hiệu BFLA

Một hệ thống tốt không chỉ DENY mà còn có khả năng phát hiện một principal đang thử nhiều chức năng ngoài quyền.

### 22.1. Tín hiệu phù hợp

| Tín hiệu | Điều có thể chỉ ra |
| --- | --- |
| Tăng `MISSING_FUNCTION_PERMISSION` ở `export-bulk` | User thử gọi route admin hoặc UI/client bug |
| Viewer gọi `tenant.role.assign` | Dò BFLA hoặc lỗi client |
| Một workload mới gọi Admin API | Lateral movement hoặc thay đổi tích hợp |
| Role assignment cho role cao bất thường | Nâng quyền trái phép hoặc policy sai |
| Export job khởi tạo dù policy trả DENY | PEP bị bypass/thứ tự thao tác sai |
| GraphQL mutation mới không có permission | Schema drift dẫn tới BFLA |
| Quyền `document.*` được cấp mới | Role expansion hoặc thay policy thiếu review |
| Đột biến số bulk jobs/bytes exported | Misuse ngay cả khi actor có permission |
| PDP outage tăng, ALLOW vẫn tăng bất thường | Có thể có fail-open |
| Deny trong audit nhưng side effect thành công | Enforcement không gắn với thực thi |

### 22.2. Truy vết quyết định và kết quả

Security audit nên ghi **principal đã xác minh**, workload executor, action, resource/tenant phù hợp, policy version, decision, reason code và outcome. Không cần log raw token, dữ liệu hợp đồng, toàn bộ payload batch hoặc signed URL.

Nếu một action tạo job bất đồng bộ, audit tại API có thể ghi `REQUEST_ACCEPTED`, còn consumer/worker ghi `EXECUTED` hoặc `DENIED_AT_EXECUTION`. Không đồng nhất quyết định tạo job với việc job đã được phép thực thi mọi side effect.

### 22.3. Khi phát hiện BFLA đang bị khai thác

1. **Khoanh vùng:** chức năng nào có thể bị gọi sai, principal nào, tenant/resource/role nào bị ảnh hưởng?
2. **Chặn đường thực thi:** sửa/tắt operation theo quy trình, cập nhật PEP và giới hạn quyền runtime/broker.
3. **Thu hồi:** session/grant/role hoặc credential bị lạm dụng; xử lý job đã enqueue và token chưa hết hạn.
4. **Đối chiếu side effects:** export files, role changes, audit logs, object storage, notification và bên thứ ba.
5. **Phục hồi:** hoàn tác thay đổi trái phép khi khả thi, khôi phục quyền và thông báo theo quy trình sự cố.
6. **Bổ sung kiểm thử:** route alias, từng bề mặt RPC, token scope, resource policy và fail-secure paths.
7. **Kiểm tra lại blast radius:** liệu có DB/IAM bypass giúp tác động còn tiếp diễn sau khi đã sửa route không?

Nếu dữ liệu đã được user/attacker tải về, việc revoke link hoặc sửa role **không thu hồi được bản sao đã phát**. Vì vậy đặc quyền tối thiểu và kiểm chức năng trước khi xuất dữ liệu là trọng yếu.

## 23. Migration: từ kiểm `isAdmin` rải rác sang policy theo chức năng

Một ứng dụng lâu năm có thể có hàng trăm handlers với điều kiện:

```ts
// Legacy: quá rộng và dễ thiếu điều kiện nghiệp vụ.
if (!user.isAdmin) throw new ForbiddenError();
```

Không nên chỉ thay tất cả `isAdmin` bằng `hasPermission("admin")`. Cần phân loại **các hành động thực tế**, chọn scope và ràng buộc theo use case.

### 23.1. Kế hoạch từng bước

**Bước 1 — Inventory:** Liệt kê REST routes, GraphQL mutations, RPC methods, WebSocket actions, queue consumers, CLI và scheduled tasks; không chỉ nhìn UI.

**Bước 2 — Map sang business operations:** Định nghĩa `document.export-bulk`, `document.publish`, `tenant.role.assign`, `audit.export`... kèm owner và mức rủi ro.

**Bước 3 — Kiểm tra grants hiện tại:** Vai trò nào đang được làm gì; đặc biệt quyền wildcard, shared service accounts, DB superuser và internal endpoints.

**Bước 4 — Thiết kế policy:** Permission, role, resource, tenant, state, SoD, MFA/approval, TTL và audit. Có deny-by-default cho operation mới.

**Bước 5 — Đặt PEP có enforcement thật:** Bảo vệ use cases/command handlers, đồng thời chặn sớm tại routes/mesh/gateway khi phù hợp. Tránh double policy mâu thuẫn.

**Bước 6 — Giảm quyền runtime:** Tách DB/IAM/broker/storage roles để một đường bypass không có quyền admin toàn hệ thống.

**Bước 7 — Viết test trước rollout:** Ma trận permissions, negative/positive tests, route inventory gate, end-to-end side-effect assertions.

**Bước 8 — Chuyển từng nhóm chức năng:** Có feature flag/rollout theo policy owner, theo dõi deny rates và business metrics. Không để flag mở quyền cho mọi caller.

**Bước 9 — Xử lý token/cache/grants:** Chuyển role mapping, policy versions, TTL, session revocation và job permission theo quy tắc thống nhất.

**Bước 10 — Loại bỏ legacy path:** Bỏ route không kiểm, account shared admin, debug endpoint và exception “internal-only”.

**Bước 11 — Đối chiếu production:** Test actual permissions, policy behavior, audit và drift sau deploy; xác định owner cho các ngoại lệ còn lại.

### 23.2. Không để hai phiên bản policy tạo đường dễ hơn

Khi `/v1/export-all` dùng `isAdmin` còn `/v2/export-all` dùng permission mới, attacker sẽ chọn route ít hạn chế hơn. Migration cần có **test tương đương bảo mật giữa alias/versions** và deadline loại bỏ endpoint cũ.

### 23.3. Ảnh hưởng lên quyền hiện hữu

Tách role `admin` thành nhiều permissions có thể khiến một số workflow hợp lệ bị từ chối. Hãy lập mapping thực tế theo nhiệm vụ, thử chức năng quan trọng bằng actor đại diện, có cách xin cấp quyền mới qua phê duyệt và cơ chế khôi phục an toàn.

Không khôi phục availability bằng cách đặt `default allow for authenticated users` hoặc cấp `*:*` cho mọi role trong thời gian chuyển đổi.

### 23.4. Một bảng đánh giá mở quyền

| Thay đổi | Tác động cần review | Kiểm thử tối thiểu |
| --- | --- | --- |
| Thêm route admin | Entry point mới có bypass không? | Unprivileged actor DENY |
| Thêm GraphQL mutation | Có gọi cùng use-case policy không? | Mutation DENY/ALLOW phù hợp |
| Thêm role mới | Có kế thừa chức năng quá rộng? | Ma trận permission theo tenant |
| Thêm wildcard | Nới quyền những function nào trong tương lai? | Deny cho function mới không được phê duyệt |
| Đổi token issuer/audience | Có mở đường cross-service? | Wrong audience/type DENY |
| Thêm worker | Nó có cần admin DB/queue/KMS không? | Actual workload deny tests |
| Đổi status workflow | SoD/approval có còn phù hợp? | State transition tests |
| Đổi cache TTL | Độ trễ revoke chấp nhận được? | Revocation test |

## 24. Bài thực hành tình huống: role admin không phải toàn quyền

### 24.1. Bối cảnh

Hệ thống quản lý hóa đơn và tài liệu vận hành theo mô hình nhiều tenant. Một số chức năng:

```text
Client UI:
  - Xem/chỉnh sửa tài liệu
  - Công bố tài liệu
  - Yêu cầu xuất toàn bộ dữ liệu
  - Tạo yêu cầu hoàn tiền

Tenant Admin UI:
  - Quản lý thành viên và phân quyền
  - Duyệt chia sẻ công khai trong tenant

Security Operations UI:
  - Xuất security audit
  - Xoay khóa tích hợp
  - Phê duyệt break-glass

Backend hiện tại:
  1. Mọi user đã login đều có thể POST /admin/export-all.
  2. /api/v2/export-all đã kiểm role; /api/v1/export-all thì chưa.
  3. GraphQL Mutation.assignRole chỉ check isAuthenticated.
  4. REST route assignRole kiểm tenant-admin nhưng không giới hạn
     targetRoleId; actor có thể chọn platform-admin.
  5. WebSocket message "document.publish" không có permission check.
  6. Queue consumer xử lý { action, actorRole, tenantId, jobId } do
     producer cung cấp; mặc nhiên tin actorRole.
  7. Export Worker dùng chung DB admin credential với Document API.
  8. Một finance manager có thể tạo rồi tự duyệt refund cùng yêu cầu.
  9. Policy cache ALLOW 24 giờ, không invalidation sau khi revoke.
 10. Khi Policy Service timeout, middleware trả ALLOW để tránh outage.
 11. Audit chỉ ghi HTTP status, không đối chiếu side effect đã chạy.
 12. CI không kiểm operation mới có permission hay không.
```

### 24.2. Nhiệm vụ thực hành

1. **Xác định BFLA/BOLA/property/SoD:** Phân loại từng lỗi trong 12 mục; giải thích vì sao một số lỗi thuộc nhiều nhóm.
2. **Viết permission catalog:** Tối thiểu `document.read`, `document.publish`, `document.export-one`, `document.export-bulk`, `tenant.role.assign`, `refund.request`, `refund.approve`, `audit.export`, `key.rotate` và `iam.policy.edit`.
3. **Thiết kế roles:** Viewer, Editor, Tenant Admin, Export Operator, Finance Requester, Finance Approver, Security Auditor và Platform Operator; không tự tạo global `super-admin` cho mọi role.
4. **Lập ma trận:** Ai được gọi operation nào trên tài nguyên/tenant/trạng thái nào? Có ràng buộc self-approval, quota và approval nào?
5. **Chỉ ra mọi entry point:** REST v1/v2, GraphQL, WebSocket, queue consumer, CLI/scheduled tasks và direct service calls.
6. **Chọn PEP/PDP:** Đặt kiểm function ở đâu để REST/GraphQL/worker không bypass? AuthN và object scope nằm ở đâu?
7. **Sửa role assignment:** Chặn tự gán `platform-admin` hoặc gán ngoài tenant, áp dụng version/SoD.
8. **Bảo vệ export-bulk:** Tách chức năng khỏi export-one, xác minh tenant/danh sách tài liệu, phê duyệt và output access.
9. **Đổi quyền workload:** Bỏ shared DB admin; giới hạn worker, broker ACL, storage prefix và KMS.
10. **Định nghĩa revocation/failure:** Xử lý cache, long-running job, token, policy timeout và audit outage.
11. **Viết kiểm thử:** Ít nhất mười negative tests, năm positive tests, một mutation test và một test không sinh side effect khi DENY.
12. **Soạn ADR:** So sánh route-only middleware, central PDP và use-case PEP; nêu đánh đổi, kế hoạch migration và rủi ro còn lại.

### 24.3. Hướng giải tham khảo

**Ma trận mẫu:**

| Role | Được làm | Chưa được tự động làm |
| --- | --- | --- |
| Viewer | Đọc tài liệu có ACL | Publish, export-bulk, quản lý role |
| Editor | Sửa draft trong phạm vi | Công bố chưa review, tự gán role |
| Tenant Admin | Quản lý membership/role thấp hơn theo policy | Gán platform-admin, export audit toàn nền tảng |
| Export Operator | Export-one có grant | Export-bulk nếu không có approval riêng |
| Finance Requester | Tạo refund request | Duyệt chính refund đã tạo |
| Finance Approver | Duyệt refund hợp lệ trong limit | Duyệt yêu cầu tự tạo, sửa policy tùy ý |
| Security Auditor | Đọc/xuất audit theo scope | Sửa/xóa audit, chỉnh DB dữ liệu nghiệp vụ |
| Platform Operator | Deploy/sửa hạ tầng theo grant | Tự cấp business role, xóa audit |

**Kiến trúc đích:** Gateway xác thực user, use-case command handler cưỡng chế function permission, PDP/owner policy kiểm tenant/resource/state/SoD, repository/DB giới hạn quyền độc lập. GraphQL/gRPC/WebSocket/queue chỉ gọi handler bảo vệ; mỗi entry point vẫn có AuthN và validation riêng. Export Worker xin job grant ngắn hạn, không dùng DB admin. Admin/Platform API có policy độc lập, không tin subnet.

**Role assignment:** Chọn `targetRoleId` không cấp quyền; server phải kiểm danh sách roles caller được phép gán, scope tenant và ràng buộc self-privilege. Role change được ghi bền vững với transaction/version, audit và invalidation.

**Bulk export:** Có permission riêng, selection scope/ACL và approval; không cho một request chứa document ID tenant khác. Signed URL chỉ cho recipient/job đúng quyền, có TTL và quy tắc thu hồi.

**SoD:** User tạo refund không tự duyệt cùng refund. Cần ràng buộc creator/approver và trạng thái trong transaction, không chỉ dùng role `manager`.

**Error handling:** PDP timeout không biến thành ALLOW; có cache hợp lệ nếu đáp ứng chính sách, còn lại từ chối chức năng nhạy cảm. Revocation xử lý các phiên, job, grants và cache theo cam kết thời gian.

**Negative tests:** Viewer gọi REST export-all; legacy v1 alias; GraphQL assignRole; WebSocket publish; queue giả actorRole; tenant admin gán platform-admin; finance tự duyệt; stale role sau revoke; policy timeout; worker đọc DB trực tiếp — đều phải bị từ chối ở điểm tương ứng.

**Positive tests:** Viewer đọc tài liệu có ACL; Editor sửa draft; Tenant Admin gán viewer trong tenant; Finance Approver khác creator duyệt khoản hợp lệ; Export Operator xuất một document theo grant.

**Rủi ro còn lại:** Caller có permission hợp lệ vẫn có thể lạm dụng trong scope cấp; cần quota, anomaly detection, review grants và bảo vệ dữ liệu xuất. Nếu policy engine hoặc identity/control plane bị chiếm, cần giảm blast radius bằng SoD, data boundary độc lập, audit không sửa được và ứng cứu credential.

## 25. Architecture Decision Record (ADR) mẫu

```text
ADR-101: Bảo vệ chức năng nghiệp vụ tại use-case boundary

Bối cảnh:
- SaaS nhiều tenant có REST, GraphQL, WebSocket, queue và worker.
- Một số endpoint chỉ kiểm isAuthenticated hoặc isAdmin tại UI/route.
- Các chức năng publish, export-bulk, assign-role, refund-approve và
  audit-export có tác động/rủi ro khác nhau.
- Một route legacy hoặc internal call có thể bỏ qua middleware REST;
  worker/DB account dùng quyền quá rộng.

Quyết định:
- Mọi function nhạy cảm được khai báo bằng permission/action ổn định,
  owner, resource type, scope và điều kiện nghiệp vụ tương ứng.
- Function mới mặc định DENY; exception public phải explicit và review.
- Entry-point adapters xác thực caller, validate input và map operation
  sang permission do backend định nghĩa, không tin permission tự khai.
- Use-case/command handlers là PEP bắt buộc cho mọi đường thực thi.
- PDP/policy evaluator dựa trên principal, tenant, resource, state,
  grant, approval, time/expiry và SoD với nguồn attributes đáng tin.
- Không suy quyền admin từ source IP, VPN, mTLS chung hoặc đã login.
- Role management có quyền cấp vai trò theo phạm vi, không cho actor
  tự gán role vượt quyền hoặc sửa IAM/policy của chính mình.
- Bulk export là permission riêng; item/resource scope và output
  recipient/TTL tiếp tục được kiểm tại nơi sử dụng.
- Worker dùng workload identity và job grant hẹp; không lấy role admin
  từ event hoặc dùng DB superuser chung.
- Repository/DB/IAM/storage thực thi giới hạn quyền độc lập ở nơi phù
  hợp để giảm blast radius khi service bị chiếm.
- Quyết định side effect nhạy cảm được kiểm tại thời điểm cần; dùng
  transaction, conditional update, job lease, revoke và idempotency.
- Session/role/grant cache có TTL/invalidation theo yêu cầu thu hồi.
- PDP lỗi không tự ALLOW; hành vi cache/fallback theo policy được duyệt.
- Security audit ghi actor, executor, operation, resource, policy version,
  decision/outcome; không ghi token hoặc dữ liệu nhạy cảm dư.
- CI kiểm operation inventory, schema, permissions và negative tests;
  thay đổi quyền mở rộng phải qua security/owner review.

Phương án không chọn:
- Chỉ ẩn nút quản trị trong frontend.
- Chỉ kiểm role ở API Gateway/REST route.
- Coi mọi user đã login hoặc mọi workload trong VPC có quyền nội bộ.
- Một role admin hay permission wildcard cho mọi business function.
- Gửi full user session token hoặc shared admin credential qua queue.

Đánh đổi:
- Thêm policy definitions, AuthZ calls và gánh nặng migration role.
- Tăng độ phức tạp khi role/resource thay đổi và khi Policy Service lỗi.
- Cần cân bằng độ trễ, cache TTL và yêu cầu revoke thời gian gần thực.
- Phải duy trì permission catalog, operation inventory, test matrix
  và quy trình role request/approval.

Tiêu chí chấp nhận:
- Viewer không chạy được export-bulk/role assignment qua bất kỳ entry
  point nào (REST legacy, GraphQL, WebSocket, queue, internal).
- Admin tenant A không gán platform-admin hoặc sửa user tenant B.
- Refund requester không duyệt chính yêu cầu do họ tạo.
- Function permission đúng nhưng sai resource/tenant/state vẫn DENY.
- Job grant hết hạn, wrong audience hoặc job bị revoke bị từ chối.
- DENY xảy ra trước enqueue, DB mutation, provider call và output issue.
- PDP outage không cấp quyền rộng hoặc dùng credential admin fallback.
- Workload identity thực không truy vấn DB/KMS/storage ngoài scope.
- Policy rollout/role change có positive paths hoạt động theo nhiệm vụ.
- Audit nối decision với outcome và phát hiện route chưa có policy.

Rủi ro còn lại:
- Principal có grant hợp lệ có thể lạm dụng quyền trong phạm vi được cấp;
  cần quota, giám sát và kiểm soát dữ liệu/recipient.
- Token tự chứa và async jobs có cửa sổ revoke theo thiết kế.
- Policy/Identity Service, data owner và control plane là những điểm
  thẩm quyền chung, cần hardening, SoD, audit và phản ứng sự cố.
```

## 26. Checklist review function-level authorization

### 26.1. Xác định chức năng và chính sách

- [ ] Đã liệt kê tất cả chức năng nhạy cảm, gồm CRUD, publish, export, role assignment, audit, key operation, maintenance và billing.
- [ ] Mỗi chức năng có permission ID và owner cụ thể, không dùng tên `isTrusted` hoặc `admin` mơ hồ làm policy duy nhất.
- [ ] Đã phân loại tác động **đọc, ghi, quản trị, xuất dữ liệu, thay đổi quyền và control plane**.
- [ ] Quyền mặc định cho function mới là **DENY**, trừ ngoại lệ public được review.
- [ ] Có ma trận role/permission theo actor, tenant/resource, trạng thái và môi trường.
- [ ] Đã xem xét RBAC, ABAC, ReBAC hoặc kết hợp theo rủi ro; thuộc tính lấy từ nguồn tin cậy.
- [ ] Role hierarchy và wildcard không tự cấp quyền mới ngoài phạm vi phê duyệt.
- [ ] Không coi user login, tenant membership, private IP hoặc mTLS như quyền mọi chức năng.
- [ ] Có policy rõ cho các hoạt động nguy cơ cao: MFA/step-up, JIT, approval hoặc SoD khi cần.

### 26.2. Entry points và nơi thực thi

- [ ] Đã kiểm kê REST v1/v2, route alias, admin endpoints, GraphQL mutations/queries, gRPC, WebSocket actions, CLI và job handlers.
- [ ] Mỗi entry point map tới **operation do server định nghĩa**, không tin `req.body.permission`.
- [ ] Backend thực thi quyền ngay ở use case/PEP trước side effect, không chỉ ẩn nút UI hoặc kiểm Gateway.
- [ ] Middleware/route guards không bị bỏ qua qua path alias, HTTP method, proxy hoặc direct service call.
- [ ] GraphQL và RPC kiểm permission theo method/mutation/resolver thay vì chỉ `/graphql` hoặc handshake.
- [ ] WebSocket subscription và message action được phân quyền riêng.
- [ ] Queue consumers và scheduled jobs có identity/grant theo operation, không tin `role` trong event.
- [ ] Một command được gọi từ nhiều entry points vẫn phải có cùng yêu cầu bảo mật hoặc policy tương đương được chứng minh.
- [ ] Resource/data owner tiếp tục kiểm tenant, object ACL, field/attribute và state, không chỉ function permission.

### 26.3. Quyền admin và chuyển trạng thái

- [ ] `tenant.role.assign` kiểm role đích có được phép gán, target membership và scope tenant.
- [ ] Không có mass assignment cho `roles`, `permissions`, `ownerId`, `isAdmin` hoặc `tenantId` trong API thường.
- [ ] Người tạo hành động nhạy cảm không tự phê duyệt nếu SoD cấm.
- [ ] Hành động export-bulk, delete-all, key-rotate và policy-change không dùng permission update/read chung quá rộng.
- [ ] Batch operations có chính sách xử lý item trái quyền rõ, không làm lộ resource metadata.
- [ ] Transaction/conditional write bảo vệ invariant tại thời điểm thực thi; TOCTOU đã được đánh giá.
- [ ] Access to output files, signed URLs và provider side effects có authorization riêng.
- [ ] Break-glass có scope, TTL, phê duyệt, audit và cơ chế revoke; không có master admin fallback vô hạn.

### 26.4. Ranh giới hạ tầng và vận hành

- [ ] Caller/workload identity được xác minh; token có issuer, audience, token type, expiry và scope phù hợp.
- [ ] Không truyền raw user token/shared admin credentials qua message hoặc các service ngoài nhiệm vụ.
- [ ] DB account, IAM role, broker ACL, KMS và object storage không cho runtime thường quyền toàn hệ thống.
- [ ] Quyền **dùng service** tách khỏi quyền **sửa authorization policy/role catalog** của chính service.
- [ ] Policy caches có key theo action/resource/principal/tenant, TTL và invalidation theo revocation policy.
- [ ] Job grants và delegated rights có subject/audience/action/resource/expiry/state, không sống vô hạn.
- [ ] Khi PDP/token verifier/Job Service lỗi, không fail-open và không chạy admin operation bằng fallback credentials.
- [ ] Error responses không tiết lộ tài nguyên, policy hoặc dữ liệu ngoài quyền.
- [ ] Audit phân biệt principal, executor, operation, resource, decision và outcome, không chứa raw token/PII không cần.
- [ ] Có giám sát drift về role grants, wildcard, route inventory, policy version, IAM và quyền runtime thực tế.

### 26.5. Kiểm thử và triển khai

- [ ] Có negative tests cho authenticated viewer gọi chức năng admin qua **mọi giao thức/route version**.
- [ ] Có positive tests cho từng nhiệm vụ hợp lệ; chính sách không chỉ “chặn hết”.
- [ ] Có test chức năng được phép nhưng resource/tenant/state sai.
- [ ] Có test role escalation, target-role constraint, self-approval và mass assignment.
- [ ] Có test DENY **trước mọi side effect**, không chỉ kiểm HTTP 403.
- [ ] Có test worker message replay, stale roles, job cancellation và authorization expiry.
- [ ] Có test policy outage và cache stale theo mức rủi ro.
- [ ] Có test với identity/DB role/broker policy thực trong sandbox được phép, không chỉ mock policy.
- [ ] Operation catalog kiểm được entry point mới không có permission.
- [ ] Policy changes được code review, chạy CI, audit và kiểm tra actual state sau deploy.
- [ ] ADR ghi lý do, phương án không chọn, đánh đổi, rollback và residual risks.

## 27. Câu hỏi tự đánh giá

1. Một user đã đăng nhập gọi được `/admin/export-all` là lỗi AuthN hay function-level authorization?
2. Vì sao ẩn nút admin trên frontend không đủ chặn BFLA?
3. BFLA khác BOLA như thế nào khi user có permission export nhưng chọn tài liệu tenant khác?
4. Property-level authorization có thể bị bỏ qua qua mass assignment như thế nào?
5. Vì sao permission `document.edit-draft` không nên tự cấp quyền `document.publish`?
6. Một permission khác role ở điểm nào? Role có được dùng như bằng chứng quyền tài nguyên không?
7. RBAC, ABAC và ReBAC phù hợp tình huống nào? Có thể kết hợp không?
8. Vì sao role hierarchy và wildcard permissions có thể làm quyền mở rộng ngoài ý muốn?
9. PEP và PDP đóng vai trò gì? Một PDP đúng nhưng không được handler gọi có bảo vệ được endpoint không?
10. Tại sao nên kiểm function ở use case khi cùng business action có REST, GraphQL và queue paths?
11. Nếu client gửi `{"permission":"document.read","operation":"delete"}`, backend phải xử lý thế nào?
12. Gateway xác thực session có tự chứng minh resource-level AuthZ ở Documents API không?
13. Một gRPC client dùng mTLS có được gọi mọi method của service không? Vì sao?
14. Với WebSocket, tại sao kiểm quyền ở handshake chưa đủ cho từng message/subscription?
15. Broker ACL có thể thay quyền `job.execute-document-export` ở consumer không?
16. Một tenant admin được phép gán role viewer có thể tự gán platform-admin không? Cần những kiểm tra gì?
17. Separation of Duties cần điều kiện nào khi người tạo refund có role approver?
18. Vì sao export-bulk cần permission/approval riêng dù user có thể export từng document?
19. Với batch request có ID thuộc nhiều tenant, partial success có rủi ro tiết lộ gì?
20. Một UPDATE SQL theo tenant và version bảo vệ được các invariant nào? Nó có tự kiểm function permission không?
21. Làm sao xử lý khi policy bị thu hồi giữa lúc API enqueue và worker thực thi?
22. Caching `ALLOW` lâu có thể vi phạm cam kết thu hồi quyền thế nào?
23. JWT đúng chữ ký nhưng sai audience/token type có nên được resource server chấp nhận không?
24. Khi Policy Service timeout, vì sao mặc định ALLOW là fail-open?
25. Vì sao phản hồi HTTP 403 không chứng minh an toàn nếu job đã được enqueue trước đó?
26. Route inventory/CI gate giúp phát hiện BFLA nào mà unit tests từng permission có thể bỏ sót?
27. Nếu một endpoint được bảo vệ đúng nhưng worker có DB admin credential, blast radius khi RCE còn gì?
28. Muốn chứng minh kiểm quyền đúng ở GraphQL, bạn sẽ test mutation nào và side effect nào?
29. Để kiểm tra migration, vì sao phải thử cả REST v1, REST v2, internal route và CLI?
30. Audit cần gắn những thuộc tính nào để truy quyết định và kết quả mà không phát raw credential?

**Ghi nhớ:** **Function-level authorization** bảo đảm một principal chỉ được **thực hiện những hành động nghiệp vụ đã được cấp quyền**, không phải “đã đăng nhập thì làm được”, “nằm trong VPC thì đáng tin” hay “không thấy nút thì không gọi được”. Hãy gắn mỗi operation với permission rõ ràng và resource/tenant/state constraints; thực thi policy tại use-case/điểm nhận trước side effect, bao phủ cả REST, GraphQL, RPC, WebSocket và queue. Kết hợp **deny by default, least privilege, complete mediation, separation of duties, xử lý lỗi an toàn và kiểm thử âm tính có side-effect assertions** để giảm nguy cơ một route, role hoặc worker bị lợi dụng biến quyền thấp thành quyền quản trị toàn hệ thống.
