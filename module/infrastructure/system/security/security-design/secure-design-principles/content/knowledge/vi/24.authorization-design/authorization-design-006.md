# Tenant-aware authorization

> **Chương:** Authorization design  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Thiết kế phân quyền nhận thức đúng **tenant** trong ứng dụng nhiều khách hàng/tổ chức, tránh để một principal đã xác thực hoặc một service nội bộ đọc, sửa, xuất hay quản trị tài sản của tenant khác ngoài phạm vi được cấp. Bài học vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **fail secure**, đánh dấu **ranh giới tin cậy**, **giảm bề mặt tấn công** và **architecture review trước triển khai**.

## 1. Bài toán mở đầu: token hợp lệ, dữ liệu sai tenant

Một nền tảng SaaS quản lý tài liệu và báo cáo cho hai công ty độc lập:

```text
Tenant A: Acme                       Tenant B: Northstar
  Alice: role=editor                   Bob: role=viewer
  Document A-17                        Document B-42
  Report A-8                           Report B-9
```

Alice đăng nhập thành công và gọi:

```http
GET /api/tenants/A/documents/A-17
Authorization: Bearer <token-hợp-lệ-của-Alice>
```

API xác thực token rồi tải tài liệu theo ID. Nếu Alice thay đường dẫn thành:

```http
GET /api/tenants/B/documents/B-42
Authorization: Bearer <token-hợp-lệ-của-Alice>
```

mà backend chỉ kiểm tra `isAuthenticated`, yêu cầu có thể **đọc dữ liệu Northstar**. Nếu backend còn kiểm tra `request.tenantId == token.tenantId` nhưng không đối chiếu tenant thực sự của object, client có thể tìm đường qua `GET /documents/B-42`, batch endpoint, export worker hoặc một URL trực tiếp để đi vòng.

Đây là vấn đề **authorization theo đối tượng và ranh giới tenant**, thường xuất hiện dưới dạng Broken Object Level Authorization (BOLA/IDOR). Một token hợp lệ chỉ giúp thiết lập chủ thể trong ngữ cảnh nhất định; nó **không tự xác nhận mọi resource ID mà client yêu cầu thuộc phạm vi cho phép**.

**Bất biến cốt lõi:** Mọi thao tác trên một tài sản phải kiểm tra **ai đang hành động, hành động gì, trên tài sản có tenant/owner nào, theo quan hệ quyền nào, ở thời điểm nào**, trước khi sinh bất kỳ side effect nhạy cảm.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **principal**, **tenant**, **tenant membership**, **tenant role**, **resource owner**, **scope** và **authorization decision**.
2. Nhận biết tenant selector từ URL/header/body **không phải bằng chứng quyền**, và đối chiếu với metadata tài nguyên tin cậy.
3. Thiết kế chính sách theo `subject–action–resource–context` cho user thuộc nhiều tenant, service account, tích hợp và hỗ trợ khách hàng.
4. Bảo vệ cả API đọc/ghi, truy vấn danh sách, batch, search, GraphQL, queue/worker, cache, URL tải, object storage và backup.
5. Hiểu vai trò và giới hạn của tenant filter, database role/Row-Level Security (RLS), cell/shard isolation, workload identity và network segmentation.
6. Thiết kế ủy quyền chia sẻ xuyên tenant có kiểm soát, thay vì cấm máy móc mọi trường hợp hoặc mở quyền theo một cờ `internal`.
7. Xử lý thay đổi membership, policy cache, job chạy trễ, tenant transfer và lỗi dependency theo hướng **không tự cấp quyền**.
8. Lập test matrix, ADR và checklist architecture review chứng minh không có rò dữ liệu hoặc side effect sai tenant.

## 2. Tenant là ranh giới chính sách, không chỉ là một cột dữ liệu

**Tenant** thường là một đơn vị phân tách khách hàng, tổ chức, workspace hoặc nhóm có quyền quản trị và dữ liệu riêng. Nhưng từ “tenant” không có một ngữ nghĩa phổ quát: hệ thống phải **định nghĩa ranh giới** trước khi viết policy.

Ví dụ một SaaS có:

- **Organization**: đơn vị trả phí và quản lý thành viên.
- **Workspace**: vùng cộng tác bên trong organization.
- **Project**: tập tài nguyên có ACL riêng.
- **User**: một principal có thể thuộc nhiều organization.
- **Document**: một resource có tenant sở hữu, người tạo, owner và sharing policy.
- **Platform operator**: nhân sự vận hành hạ tầng, không mặc nhiên được đọc mọi nội dung khách hàng.

Nếu sản phẩm gọi organization là tenant, câu “mọi dữ liệu cùng tenant đều được đọc” vẫn **không tự đúng**: một tài liệu nhạy cảm có thể chỉ cho owner, một project bị khóa chia sẻ, một người là billing admin nhưng không có quyền xem tài liệu.

### 2.1. Các khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| **Tenant ID** | Định danh vùng khách hàng/đơn vị trong mô hình sản phẩm | Dùng giá trị trong request làm bằng chứng sở hữu |
| **Tenant membership** | Quan hệ user/service với một tenant, có trạng thái và vòng đời | Có membership là toàn quyền mọi tài sản |
| **Tenant role** | Quyền chức năng được gán trong một tenant | `admin` của A thành `admin` của B |
| **Resource tenant** | Tenant chứa/sở hữu resource theo metadata có thẩm quyền | Giả định từ prefix URL thay vì đọc object thật |
| **Resource owner** | Chủ thể/quy trình được công nhận là chủ tài sản | Đồng nhất owner với creator hoặc tenant admin |
| **Workspace/project role** | Quyền cấp nhỏ hơn tenant | Dùng tenant role để bỏ policy project |
| **Grant/ACL** | Quyền trên resource cụ thể, có nguồn cấp và trạng thái | Truyền quyền `read` thành `delete/share` |
| **Sharing relationship** | Quan hệ cộng tác trong/cross tenant được phê duyệt | Chỉ cần biết object ID là được truy cập |
| **Tenant context** | Tenant đang được người dùng chọn trong phiên/luồng | Tenant được chọn luôn là tenant của object |
| **Data residency / cell** | Vùng hạ tầng/lưu trữ và quy định dữ liệu | Cùng cell đồng nghĩa được phép đọc chéo tenant |

### 2.2. Mô hình membership nhiều tenant

```text
Principal P = user-42

Membership:
  (P, Tenant A) -> EDITOR, ACTIVE
  (P, Tenant B) -> VIEWER, ACTIVE
  (P, Tenant C) -> NONE

Resource:
  document A-17 -> tenant A, project X, state=DRAFT
  document B-42 -> tenant B, project Y, state=LOCKED

Expected:
  P có thể update A-17 nếu policy ở project X cho phép.
  P không tự update B-42 chỉ vì có role VIEWER tại B.
  P không đọc tài liệu C nếu không có grant hợp lệ.
```

Một principal tham gia nhiều tenant **không nên cần nhiều user ID giả** chỉ để mô tả vai trò; có thể dùng principal ổn định kết hợp membership được quản lý riêng. Nếu hệ thống sử dụng principal theo realm/tenant, vẫn phải xử lý namespace, mapping và liên kết danh tính tường minh.

## 3. Mô hình quyết định: subject – action – resource – context

Một yêu cầu cần được mô tả trước khi áp dụng policy:

```text
Subject:
  verified principal; workload + delegated actor nếu có
Action:
  document.read | document.update | document.share |
  report.export | tenant.manage_members | policy.manage
Resource:
  document/report/project với id, owningTenant, owner,
  classification, state, version lấy từ nguồn tin cậy
Context:
  membership/role, project grant, ticket, time, approval,
  credential scope, purpose, policy version, environment
Decision:
  ALLOW | DENY | UNKNOWN | ERROR
```

Một điều kiện `ALLOW` đơn giản hóa:

```text
ALLOW document.read(D) only when
  verified_subject is ACTIVE
  AND credential/grant scope permits document.read
  AND D exists and its authorization metadata is trusted
  AND (
       subject has the required relation in D.owningTenant
       AND resource/project/document policy grants read
       OR explicit cross-tenant read grant is valid for D
  )
  AND classification/state/context conditions are satisfied
```

Đây là **mô hình định hướng**, không phải expression sẵn dùng ở mọi sản phẩm. Các nhánh `AND/OR` phải do policy thực sự quy định; ví dụ một cross-tenant share có thể còn yêu cầu consent của tenant đích và điều kiện classification.

### 3.1. Sơ đồ thực thi quyền

```mermaid
flowchart TD
    C["Client/API caller"] --> AUTHN["AuthN: credential -> verified principal"]
    AUTHN --> PEP["PEP: action + resource ID"]
    PEP --> LOAD["Trusted resource lookup"]
    LOAD --> META["Resource tenant, owner, project, state, version"]
    PEP --> PDP["PDP: tenant-aware policy"]
    META --> PDP
    MEMBER["PIP: memberships + roles + grants + approval"] --> PDP
    PDP -->|"VALID ALLOW scoped"| PEP
    PDP -->|"DENY/UNKNOWN/ERROR"| REJECT["No protected side effect"]
    PEP --> EXEC["Conditional DB/storage operation"]
```

**PEP** (Policy Enforcement Point) chặn thao tác, **PDP** (Policy Decision Point) đánh giá policy, **PIP** (Policy Information Point) cung cấp thuộc tính có thẩm quyền. Chúng có thể cùng process; kiến trúc không buộc tạo ba microservice. Cần chứng minh mọi đường tạo side effect đều có enforcement phù hợp, kể cả đường batch, queue và admin.

### 3.2. Tách `requestedTenant` và `resourceTenant`

```text
requestedTenant:
  Một selector được client chọn qua path/header/body.

resourceTenant:
  Tenant của object theo metadata đáng tin do repository trả.

principalTenantMemberships:
  Các quan hệ có hiệu lực giữa principal và tenant.
```

Đường dẫn `/tenants/A/reports/B-9` có thể không nhất quán. Server không nên chỉ dùng `A` để gắn quyền lên `B-9`. Có thể trả not-found theo chính sách chống enumeration, nhưng không được đọc và trả object B như thể nó nằm trong A.

### 3.3. Một bất biến theo tenant

```text
T1. Không có principal ít quyền nào truy cập resource tenant khác
    chỉ nhờ đổi ID, path, header, filter hoặc message.
T2. Tenant admin không mặc nhiên được sửa policy platform hoặc
    xem các resource mà policy tenant giới hạn riêng.
T3. Cross-tenant share chỉ tồn tại khi có grant được xác minh rõ.
T4. Worker/capability không có scope rộng hơn quyền nhiệm vụ.
T5. DENY/UNKNOWN/ERROR không tạo tác động bảo vệ trên mọi đường.
```

## 4. Trust boundary: tenant ID không phải bằng chứng xác thực

Ở mỗi hop, những thuộc tính nào thật sự đáng tin?

| Dữ liệu | Ai có thể cung cấp? | Nên tin đến đâu? |
|---|---|---|
| Path `/tenants/{id}` | Client | Selector cần xác minh, không tự là quyền |
| Header `X-Tenant-Id` | Client hoặc proxy | Không dùng làm thẩm quyền nếu nguồn chưa xác minh |
| Token claim `tenant_id` | Issuer đã xác minh hoặc token tự khai chưa verify | Chỉ tin theo issuer/audience và ngữ nghĩa claim; không tự thay resource lookup |
| User ID trong body | Caller | Không được dùng làm principal có thẩm quyền |
| Membership `P ∈ A` | Directory/tenant membership service có quyền quản trị | Thuộc tính policy khi xác minh trạng thái/độ tươi |
| `document.tenant_id` | Database/domain metadata có thẩm quyền | Sử dụng để xác định resource tenant, nhưng vẫn phải bảo vệ đường sửa |
| `job.tenant` | Producer/queue message | Kiểm tra nguồn, job reference và authority lúc thực thi |
| Signed download URL | Hệ thống cấp capability | Có quyền theo object/action/TTL khi verify đúng, không tự thành toàn quyền |
| Workload mTLS identity | CA/workload issuer được tin | Xác thực service; còn cần action/resource scope |
| IP/VPC/VPN | Mạng | Tín hiệu reachability/risk, không phải permission |

### 4.1. Ví dụ header spoofing

```http
GET /documents/B-42 HTTP/1.1
Host: api.example.test
X-Tenant-Id: tenant-B
X-User-Id: platform-admin
X-Is-Internal: true
```

Các header trên có thể do client đặt. Nếu gateway đã có nhiệm vụ tạo assertion thì phải loại/ghi đè giá trị tự khai, xác thực kênh nguồn tới backend; service đích phải biết assertion nào là có thẩm quyền và **vẫn kiểm tra quyền theo resource**.

### 4.2. Private network không phải tenant boundary

Hai tenant có thể dùng chung VPC, namespace, node, process hoặc database. Dù một request đến từ private IP, nó vẫn có thể do worker bị chiếm quyền, SSRF hoặc integration ít quyền khởi phát. **Tenant isolation là policy về quyền truy cập và dữ liệu**, không đồng nhất với một sơ đồ network segmentation.

Phòng vệ chiều sâu cần cả network policy, workload identity, quyền DB/storage và PEP nghiệp vụ. Bỏ lớp mạng không phải mục tiêu; mục tiêu là **không suy diễn quyền tenant từ vị trí mạng**.

## 5. Phân loại action cụ thể trước khi gán role

Một permission nên nói rõ **hành động có ý nghĩa**, không chỉ `canAccess`.

```text
document.read
document.update
document.delete
document.share
document.manage_permissions
document.export
project.manage_members
tenant.manage_members
tenant.manage_billing
tenant.manage_policy
platform.manage_infrastructure
platform.support_access
```

| Actor/role | Phạm vi | Có thể được cấp | Không tự có quyền |
|---|---|---|---|
| `tenant-viewer` | Tenant A | `document.read` đối với object policy cho phép | `share/delete/export` |
| `project-editor` | Project X thuộc A | `document.update` theo trạng thái | Update project Y hoặc tenant B |
| `tenant-admin` | Tenant A | Quản trị membership/setting theo rule | Đọc toàn bộ tài liệu riêng tư hoặc đổi IAM platform |
| `billing-admin` | Tenant A | Quản trị hóa đơn A | Quản trị report/export/secret |
| `support-agent` | Ticket T và trường được duyệt | Xem dữ liệu cần xử lý T | Xem mọi tenant vô điều kiện |
| `report-worker` | Job J, cell C | Thực hiện export theo grant được xác minh | Export bất kỳ tenant hoặc sửa IAM |
| `platform-operator` | Workload/infrastructure được giao | Deploy, restart theo policy | Mặc nhiên xem mọi customer record |

### 5.1. Tại sao `isTenantAdmin` chưa đủ?

Một `isTenantAdmin(user)` không mang tham số tenant có thể trả `true` vì user quản trị A, sau đó dùng để sửa B. Ngay cả `isTenantAdmin(user,A)` chưa trả lời người đó được `document.share` đối với một object đang `LOCKED` hay không.

API rõ hơn:

```text
authorize(
  subject = verifiedPrincipal,
  action = "document.share",
  resource = trustedDocumentMetadata,
  context = {
    membership, grant, documentState, requestedRecipient,
    policyVersion, delegationIfAny
  }
)
```

### 5.2. RBAC, ABAC và ReBAC phối hợp

- **RBAC:** `tenant-editor` hoặc `billing-admin` mô tả loại trách nhiệm, phải gắn tenant cụ thể.
- **ABAC:** Classification, trạng thái khóa, thời hạn, approval, auth strength và thuộc tính ngữ cảnh có thể làm thay đổi quyết định.
- **ReBAC:** Quan hệ user–tenant–project–document, owner, collaborator và external share có thể được mô hình hóa trong đồ thị quyền.
- **ACL/capability:** Cấp quyền trên từng object hoặc phát một quyền hẹp có thời hạn, nhưng cần bảo vệ phát hành và thu hồi.

Không nhất thiết chọn duy nhất một mô hình. Tính rõ ràng nằm ở **ngữ nghĩa quyết định có thể kiểm thử**, không ở nhãn công nghệ `RBAC-only` hay `ABAC-only`.

## 6. Resource lookup phải gắn với tenant đáng tin

Anti-pattern phổ biến:

```typescript
// Không an toàn: chỉ yêu cầu user đã đăng nhập.
async function getDocument(req: Request) {
  const user = requireAuthenticated(req);
  return repository.findById(req.params.documentId);
}
```

Một phương án minh họa đặt tenant và resource vào quyết định:

```typescript
// Mã giả TypeScript: chưa bao gồm validation/runtime framework.
async function getDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  selectedTenantId: string
): Promise<DocumentView> {
  const doc = await repository.loadTrustedMetadata(documentId);
  if (!doc) throw new NotFoundError();

  // Path tenant là selector. Không dùng nó làm owner của resource.
  if (doc.tenantId !== selectedTenantId) {
    throw new NotFoundError();
  }

  const membership = await memberships.loadActive(
    principal.id, doc.tenantId
  );
  const decision = await authorizer.evaluate({
    principal,
    action: "document.read",
    resource: doc,
    context: { membership, policyVersion: activePolicy.version }
  });

  if (!isValidAllowFor(decision, principal, "document.read", doc)) {
    throw new NotFoundOrForbiddenError();
  }

  return repository.readAuthorizedProjection(doc.id, principal);
}
```

Đoạn code mô tả **thứ tự và phạm vi**; `VerifiedPrincipal` chỉ được tạo ở boundary đã xác minh credential. `readAuthorizedProjection` cần được bảo vệ khỏi việc resource đổi tenant/ACL giữa các bước, tùy mức nhất quán nghiệp vụ. Không nên trả toàn bộ entity với credential/PII chỉ vì principal được quyền xem tiêu đề.

### 6.1. Query tenant-bound là một lớp bổ sung

```sql
-- :verified_tenant_id là tenant được xác minh theo policy và context.
-- Không chỉ lấy nguyên từ body rồi gọi nó là verified.
SELECT id, title, state, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

Điều kiện tenant giúp giảm lỗi đọc sai hàng, nhưng có thể **chưa đủ** nếu policy còn yêu cầu project membership, classification, owner hoặc document ACL. Nếu `:verified_tenant_id` đến từ request không đáng tin và query là kiểm tra duy nhất, caller vẫn có thể chọn tenant khác.

### 6.2. Trường hợp resource ID không tồn tại hoặc không thuộc quyền

Để giảm thông tin rò qua enumeration, nhiều sản phẩm chọn trả `404` cho cả object không tồn tại và object caller không được xem. Sản phẩm khác cần `403` có kiểm soát. Quan trọng là **không để response, timing, pagination, lỗi SQL hoặc log tiết lộ metadata trái policy**. Không có một mã HTTP cố định phù hợp mọi ứng dụng.

### 6.3. Không cập nhật trước rồi mới phân quyền

Một handler trả `403` sau khi đã enqueue export job, tạo signed URL hoặc ghi grant là **đã gây side effect**. PEP phải chặn trước hành động, kết hợp transaction/conditional write khi state có thể đổi.

## 7. Tenant context và phiên chuyển tenant

Trong sản phẩm hỗ trợ nhiều organization, user có thể chọn “workspace hiện tại” ở giao diện. Giá trị lựa chọn thường được lưu trong URL, cookie, session hoặc header; nó là **ngữ cảnh điều hướng** chứ không phải một credential tự chứng minh quyền.

```text
User P:
  Membership A: ACTIVE, role=EDITOR
  Membership B: ACTIVE, role=VIEWER

UI selectedTenant = B
Request = PATCH /tenants/B/documents/D
```

Backend phải xét **membership B**, quyền `document.update` và metadata của D. Không được dùng role EDITOR của A hoặc chỉ vì P có ít nhất một membership hợp lệ.

### 7.1. Đổi tenant không được đổi identity

Một người bấm chuyển từ A sang B không cần tự biến thành user khác. Ngược lại, hệ thống có thể yêu cầu xác thực bổ sung khi chuyển vào một tenant nhạy cảm hoặc thực hiện action nguy cơ cao theo policy.

| Sự kiện | Thao tác chính xác | Sai lầm |
|---|---|---|
| User chọn tenant B | Đặt selected tenant selector; xác minh membership B ở server | Cập nhật `isAdmin=true` vì role A |
| Membership B bị thu hồi | Không cho thao tác B theo yêu cầu độ tươi | Tin session `currentTenant=B` mãi |
| Tenant A có tài liệu chia sẻ sang B | Xem policy share cụ thể và hạn dùng | Chuyển `ownerTenant` của tài liệu thành B chỉ để đọc |
| User có hai role trong hai tenant | Dùng role đúng tenant tài nguyên | Gộp tất cả role thành quyền toàn cục |
| Tenant B bị suspended | Áp policy trạng thái tenant đúng phạm vi | Chỉ disable UI mà API vẫn cho sửa |

### 7.2. Tenant picker không phải nguồn cấp role

Front-end có thể ẩn các tenant user không thuộc để cải thiện trải nghiệm, nhưng **backend luôn phải xác minh**: client có thể sửa request, dùng API trực tiếp hoặc gọi endpoint ngoài luồng UI.

Nếu sử dụng token scoped cho tenant hiện tại, cần kiểm tra **đúng audience, tenant scope, expiry, subject và grant**. Token A không nên được dùng như token B chỉ nhờ đổi header; token B cũng chưa tự cho mọi action của B.

### 7.3. Tenant namespace và định danh

Một số hệ thống sử dụng ID resource chỉ duy nhất trong mỗi tenant, ví dụ `documentId=42` có thể tồn tại ở cả A và B. Khi đó **khóa tài nguyên logic là `(tenant, documentId)`**, và tenant phải lấy từ context được xác minh. Một số hệ thống dùng UUID toàn cục; vẫn cần check tenant ownership vì UUID khó đoán không phải quyền.

## 8. List, search và pagination: rò dữ liệu không chỉ qua `GET /{id}`

Một ứng dụng có thể bảo vệ `GET /documents/{id}` nhưng quên tenant filter ở `GET /documents`, `/search`, `/recent`, `/stats`, export toàn bộ hoặc autocomplete. Kết quả có thể lộ tên tài liệu, owner, số lượng, email hoặc thông tin về hoạt động của tenant khác.

### 8.1. Bất biến của truy vấn tập hợp

```text
Results(principal, action, tenant, filters) =
  { r | r satisfies search filters
        AND policy permits principal to perform action on r }
```

Authorization phải được thực thi **trước khi trả dữ liệu** theo semantics của truy vấn. Không dựa vào front-end filter hoặc một bước filter muộn sau khi đã ghi log/aggregate/expose count. Đối với phân trang, phải nghĩ cả **total count, cursor, sort, facets và summaries**.

```sql
-- Ví dụ chỉ minh họa tenant scoping; ACL bổ sung vẫn cần.
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant
  AND d.deleted_at IS NULL
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :limit;
```

Nếu user chỉ có quyền đọc một số project trong tenant A, điều kiện `tenant_id=A` vẫn **chưa đủ**. Có thể bổ sung join/grant predicate hoặc ứng dụng policy-aware search/index ACL, tùy kiến trúc và hậu quả rò dữ liệu.

### 8.2. Search index là bản sao của dữ liệu bảo vệ

Search engine có thể dùng index chung các tenant. Nếu query thiếu tenant filter hoặc ACL filter, dữ liệu có thể rò qua snippet, facet, count hoặc suggestion, ngay cả khi tải tài liệu gốc bị chặn.

| Kênh kết quả | Rủi ro | Yêu cầu |
|---|---|---|
| Hit/title/snippet | Tiết lộ tên dự án/tài liệu tenant khác | Lọc theo policy trước khi hiển thị |
| Facet/count | Suy ra số bản ghi/nhãn nhạy cảm | Tổng hợp chỉ trên tập có quyền |
| Autocomplete | Lộ nội dung qua gợi ý | Chỉ index/trả nội dung phù hợp quyền |
| Cache search | Dùng kết quả tenant A cho B | Key/context và invalidation phân biệt |
| Export từ search | Bypass policy API đọc một object | Export xác minh scope của mọi phần được phát |
| Index pipeline | Đưa dữ liệu bí mật vào vùng truy vấn chung | Giới hạn indexing, metadata, quyền sink |

Nếu một mô hình index không hỗ trợ filter quyền chính xác, cần đặt lớp truy vấn khác hoặc thay thiết kế dữ liệu; không tự coi search là “chỉ gợi ý” để bỏ authorization.

### 8.3. Pagination và phân trang theo quyền

Nếu hệ thống lấy 100 kết quả toàn cục rồi filter 95 kết quả trái quyền, các trang có thể không đều, leak total count hoặc khiến cursor vượt qua dữ liệu không được xem. Một số thiết kế cần **lọc ở truy vấn**, hoặc xử lý paging trên tập quyền đã được xác định, kèm cursor có ràng buộc tenant/authorization context.

Một cursor do server phát vẫn là input cần kiểm tra integrity/scope; không dùng cursor A để enumerate B.

## 9. Batch, GraphQL và API tổ hợp

Một endpoint batch có thể nhận 100 IDs, trong đó 99 thuộc A và 1 thuộc B. Việc kiểm tra `isTenantMember(A)` một lần cho toàn request không chứng minh cả 100 tài nguyên đều thuộc A.

### 9.1. Chọn chính sách cho kết quả mixed-authority

Các lựa chọn hợp lệ tùy use case:

- **All-or-nothing:** Một phần tử trái quyền khiến toàn bộ batch bị từ chối và không có side effect nào xảy ra.
- **Partial results:** Chỉ trả các item có quyền, với cấu trúc kết quả và thông báo phù hợp để không lộ resource trái quyền.
- **Per-item status:** Trả trạng thái từng item khi policy cho phép tiết lộ sự tồn tại và trạng thái lỗi của đối tượng.

Điều bắt buộc là **định nghĩa hành vi rõ** và tránh thực thi các item bị từ chối. Đối với batch có giao dịch/tiền bạc, cần xét atomicity, idempotency và consistency.

```text
Batch request: [doc-A1, doc-A2, doc-B1]
Principal: user-A
Allowed: read A1, read A2
Not allowed: read B1

Safe design:
  check policy for each resource or an equivalent bounded query
  never return B1 content
  never enqueue export for B1
  apply explicit batch semantics for failure
```

### 9.2. GraphQL resolver phải kiểm tra đúng node/edge

Một GraphQL query có thể qua nhiều resolver:

```graphql
query {
  tenant(id: "A") {
    projects {
      documents {
        id
        title
        sharedWith { email }
      }
    }
  }
}
```

Kiểm tra quyền đọc tenant ở resolver gốc **không tự cấp quyền** đọc từng document hay email người nhận được chia sẻ. Cần kiểm tra policy theo node/field/edge với hiệu năng chấp nhận được, hạn query depth/complexity, và xử lý lỗi không làm lộ dữ liệu.

**N+1 query** là vấn đề hiệu năng, không phải lý do bỏ AuthZ. Có thể batch evaluate các quyết định trong phạm vi chính sách, dùng policy-aware loaders và cache theo đúng subject/action/resource/tenant.

### 9.3. Nested input và bulk update

Một request tạo project kèm documents và members có thể chứa tenant ID lồng nhau. Đừng xác thực tenant ở object cha rồi `save` mọi field con nếu client có thể chỉ định owner hoặc tenant khác trong nested data. Validate schema, map allowlist và kiểm tra bất biến của **mọi đối tượng** được tạo/cập nhật.

## 10. Data model: tenant ownership phải được ràng buộc đúng ở tầng lưu trữ

Khi dùng chung database, một bảng thường có `tenant_id`. Điều kiện tenant trong truy vấn là lớp thiết yếu, nhưng bản thân cột đó **không bảo vệ dữ liệu** nếu bất kỳ process nào có thể ghi/đọc tùy ý.

### 10.1. Kiến trúc dữ liệu thường gặp

| Mô hình | Lợi ích | Rủi ro còn lại |
|---|---|---|
| **Shared DB + shared tables** | Hiệu quả vận hành và truy vấn khi có quy mô nhiều tenant | Quên tenant predicate/ACL, connection role quá rộng, shared index/cache |
| **Shared DB + schema per tenant** | Giảm một số va chạm namespace, dễ quản lý schema riêng | Account/role/schema search path, stored procedure, migration có thể đi chéo |
| **Database per tenant** | Cô lập vận hành/quyền theo DB tốt hơn trong nhiều trường hợp | Control plane/credentials/backup chung, mapping sai DB, chi phí cao |
| **Cell/shard theo tenant** | Giới hạn blast radius và hỗ trợ scale | Chuyển tenant giữa cell, global services, policy drift, shared admin |
| **Dedicated infrastructure** | Giới hạn ảnh hưởng giữa khách hàng nếu triển khai nhất quán | Vẫn có quyền platform/global management, tích hợp/bản sao dữ liệu |

**Tách vật lý không thay authorization.** Một API có quyền kết nối tới database của B vẫn phải xét actor/action/resource. **Chung database cũng không mặc nhiên không an toàn**, nếu có enforcement đúng, role hạn quyền, test và quản trị hạ tầng phù hợp.

### 10.2. Ràng buộc quan hệ không cho tham chiếu chéo tenant sai

Ví dụ documents thuộc project, có thể dùng foreign key theo cặp tenant:

```sql
-- SQL minh họa; cần điều chỉnh theo hệ quản trị và schema thực tế.
CREATE TABLE projects (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id)
);
```

Điều kiện này ngăn một document có `tenant_id=A` tham chiếu trực tiếp tới project của B qua `project_id` khi FK được áp dụng. Nhưng nó **không tự phân quyền user** và không bao phủ mọi quan hệ cross-tenant hợp lệ như shared access. Cần mô hình dữ liệu riêng cho những quan hệ được cấp phép.

### 10.3. `tenant_id` có nên cho client sửa?

Thông thường, chuyển quyền sở hữu tài nguyên giữa tenant là **một use case đặc biệt có thẩm quyền**, không phải field tùy ý trong `PATCH /documents`. Cần:

- Kiểm tra quyền của actor ở tenant nguồn và đích theo nghiệp vụ.
- Đối chiếu object, grants, storage, search index, backup/retention.
- Bảo vệ đồng thời và version, không để object nằm “giữa hai tenant” có quyền mơ hồ.
- Xử lý audit lịch sử và quyền truy cập URL đã phát.

Không dùng `Object.assign(record, req.body)` để cho caller tự đổi `tenant_id`.

## 11. Database Row-Level Security: lớp phòng vệ hữu ích, không phải phép màu

Một số database hỗ trợ **Row-Level Security (RLS)** để giới hạn hàng được đọc/ghi theo policy tại DB. Điều này có thể giảm nguy cơ một handler quên tenant predicate, nhất là khi mỗi truy vấn dùng đúng context đã xác minh.

### 11.1. Ví dụ PostgreSQL với tenant context

```sql
-- Ví dụ giáo dục, cần review quyền role, schema và giao dịch cụ thể.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy
ON documents
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Giả sử ứng dụng đặt `app.tenant_id` cho **giao dịch đã được ánh xạ đúng principal/tenant**, policy có thể chặn truy vấn các hàng khác tenant trong nhiều trường hợp thông thường.

Nhưng cần hiểu giới hạn:

1. **Custom setting không tự là bằng chứng identity:** Nếu ứng dụng hoặc SQL injection có quyền chạy `SET app.tenant_id='B'`, chỉ một biến session **không tạo ranh giới chống chính process bị xâm nhập**.
2. **Role có thể bypass RLS:** PostgreSQL superuser hoặc role có `BYPASSRLS` và các trường hợp owner/table policy theo cấu hình có thể bỏ qua cơ chế; cần review role, ownership và tùy chọn như `FORCE ROW LEVEL SECURITY` khi phù hợp.
3. **Connection pool và session state:** Một connection được tái sử dụng có thể giữ tenant context sai nếu set/reset không đúng, gây rò hoặc denial.
4. **View/function và migration:** Stored procedures, security-definer behavior, quyền schema, background job có thể sử dụng quyền khác dự kiến.
5. **RLS theo tenant chưa đủ:** User trong cùng tenant có thể không có quyền trên mọi document; cần thêm project/ACL/ABAC khi chính sách yêu cầu.
6. **Bản sao ngoài DB:** Search index, cache, export, backup và object storage vẫn cần policy độc lập.

### 11.2. Tránh context leak trong pool

```text
BEGIN;
  Set transaction-local tenant context from verified authorization context;
  Execute scoped query/update with restricted database role;
COMMIT or ROLLBACK;

On connection reuse:
  No stale context from previous request should remain.
```

Với PostgreSQL có thể cân nhắc `SET LOCAL` trong một transaction để giới hạn thời gian sống setting theo ngữ nghĩa DB, nhưng **phải triển khai và kiểm thử đúng với driver/pooling mode**, và không tự xem `SET LOCAL` là bằng chứng chống kẻ chiếm quyền runtime. Quan trọng hơn: ai được chọn tenant context và role DB có thể truy cập/đổi gì?

### 11.3. Defense in depth cho DB

RLS, query scoped, role ít quyền, role theo service/cell, kiểm tra resource tại API, audit và separate DB credential có thể kết hợp. Nếu app bị RCE và credential DB được cấp `SELECT *` mọi bảng, một lớp AuthZ ở controller không đủ giới hạn blast radius.

**Kiểm thử phải chạy với đúng role production**, không chỉ với superuser ở môi trường phát triển — superuser có thể có hành vi RLS khác và làm test sai ý nghĩa.

## 12. Ghi dữ liệu: authorization tại thời điểm commit và TOCTOU

Một handler có thể kiểm tra quyền lúc `t1` nhưng khi ghi lúc `t2`, document đã đổi tenant, owner, trạng thái hoặc ACL. Snapshot chính xác tại t1 không tự là quyền vĩnh viễn.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Authorization
    participant B as Request B
    participant DB as Database
    A->>DB: Load doc D v8, tenant A
    A->>P: Check document.share on D v8
    P-->>A: ALLOW tại t1
    B->>DB: Lock D, commit version 9
    A->>DB: Write share only if version=8 and state allows
    DB-->>A: CONFLICT / 0 affected rows
    A-->>A: No share side effect; re-evaluate if retry
```

### 12.1. Conditional write

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :doc_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND state = 'EDITABLE';
```

Kiểm tra số hàng bị tác động. Nếu bằng 0, không giả vờ thành công hoặc bỏ điều kiện tenant/version để “retry nhanh”. Nếu action kèm tạo grant, update version và insert grant phải được điều phối trong transaction/điều kiện nguyên tử thích hợp.

### 12.2. Membership và policy ở nguồn khác DB

Một transaction trong database lưu document không tự khóa membership trong một identity service khác. Cần quyết định **mức nhất quán và độ trễ thu hồi chấp nhận được**:

- Một hành động đọc thông thường có thể dùng cache quyền còn hạn với policy đã duyệt.
- Hành động chuyển ownership, cấp quyền nhạy cảm hoặc xóa dữ liệu có thể cần re-evaluate gần điểm commit, step-up hoặc phê duyệt.
- Job dài hạn có thể dùng delegated grant có phạm vi/hạn hoặc yêu cầu kiểm tra quyền hiện hành tại execution.

Không có một giải pháp đồng bộ cho mọi hệ thống; điều quan trọng là **nêu và kiểm thử contract thời gian**.

## 13. Queue và worker: tenant scope phải sống qua các hop bất đồng bộ

Một yêu cầu xuất dữ liệu thường không hoàn tất trong một HTTP request:

```text
User -> Report API -> Broker -> Export Worker -> DB -> Result Storage
                                              -> Download API
```

Lúc tạo job, user có thể thuộc tenant A và có quyền export report R. Vài giờ sau, khi worker chạy, user có thể đã rời tenant, report đổi classification hoặc job bị hủy. **Thời gian làm thay đổi ngữ cảnh quyền**, còn một message trong broker không phải bằng chứng mãi mãi.

### 13.1. Tách quyền theo giai đoạn

| Giai đoạn | Principal/authority | Action cần bảo vệ | Side effect |
|---|---|---|---|
| Tạo job | User/workload đã xác thực | `report.export.create` trên R | Tạo job đúng phạm vi |
| Publish message | API producer identity | `queue.publish` tới topic được cấp | Broker nhận job |
| Nhận job | Worker consumer identity | `queue.consume`, xác minh nguồn job | Đọc message |
| Thực thi | Worker + delegated/system job authority | `report.export.execute` đúng R/tenant | Truy vấn dữ liệu, tạo file |
| Công bố | Worker/storage identity | `result.write` đúng object scope | Ghi object private |
| Tải kết quả | User/actor hoặc capability | `result.download` đúng job/object | Trả file cho người nhận |

Một service có quyền consume topic không có nghĩa được export bất kỳ report nào; một user có quyền tạo job không tự có quyền tải kết quả sau khi policy thay đổi nếu mô hình sản phẩm yêu cầu kiểm tra lại.

### 13.2. Job message không phải chứng nhận quyền

```json
{
  "job_id": "export-J77",
  "tenant_id": "tenant-B",
  "report_id": "report-B9",
  "requested_by": "platform-admin",
  "authorized": true
}
```

Các field trên có thể do producer bị lỗi/chiếm quyền hoặc do caller ít quyền tác động gián tiếp. **Worker phải xác minh**:

- Producer/broker identity được cho phép publish loại job này.
- Job ID và record có nguồn có thẩm quyền, ràng buộc action/resource/tenant.
- Job chưa bị hủy, chưa hết hạn, chưa được thực thi ngoài semantics idempotency.
- Quyền execute dựa trên delegated grant còn hiệu lực **hoặc** policy hiện hành theo thiết kế.
- Workload credential đủ quyền cho đúng cell/DB/bucket nhưng không mở rộng toàn bộ tenant.
- Object kết quả private và chỉ phát hành quyền tải khi cần.

```mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Report API PEP
    participant Q as Broker
    participant W as Export Worker
    participant P as Job policy / trusted attributes
    participant S as DB + private storage
    U->>API: Export report A-8
    API->>P: Authorize create job
    P-->>API: Valid ALLOW
    API->>Q: Bounded job reference J
    Note over Q,W: Membership, resource state and policy may change
    Q->>W: Deliver job J
    W->>P: Verify J provenance, tenant, scope, validity
    alt Execution allowed
        P-->>W: Valid execution authority
        W->>S: Read/write only scoped resources
    else Denied, unknown or invalid
        P-->>W: No valid ALLOW
        W-->>Q: Do not execute protected operation
    end
```

### 13.3. Giảm quyền của worker

Nếu worker xử lý tenant A và B trong cùng process với DB credential đọc mọi bản ghi, một lỗi logic có thể lộ cả hai. Có thể giảm phạm vi bằng identity theo cell/tenant, DB role, RLS, dedicated workload hoặc công cụ cấp credential ngắn hạn có scope. Lựa chọn phụ thuộc số tenant, mô hình scale và chi phí quản trị; không cần một process riêng cho mọi tenant nếu các lớp khác đủ theo threat model.

### 13.4. Retry và idempotency không thay AuthZ

Một job hợp lệ có thể bị giao hai lần; cần operation ID, lock/state transition, unique constraint và idempotency phù hợp. Khi quyền đã bị thu hồi, việc message cũ được giao lại không tạo quyền mới. Ngược lại, job có grant hợp lệ vẫn cần tránh tạo hai file/cấp hai quyền hoặc thực hiện hai giao dịch tài chính.

## 14. Object storage, CDN và signed URL

Tài liệu riêng tư thường được lưu dưới dạng object rồi tải qua CDN hoặc object storage. Một API có PEP tốt nhưng trả link trực tiếp có quyền rộng có thể làm mất toàn bộ bảo vệ ở bước download.

### 14.1. Object key không là permission

```text
tenant-A/exports/job-J77/result.csv
```

Key chứa tên tenant giúp tổ chức dữ liệu, nhưng **không tự ngăn** người biết key truy cập nếu bucket policy công khai. Tương tự, một UUID khó đoán không thay IAM hoặc download AuthZ.

Các kiểu bảo vệ:

- Bucket/object mặc định private; đường ghi/đọc qua role đúng nhiệm vụ.
- Download API xác thực user và kiểm tra quyền trên job/result/tenant tại thời điểm tải.
- Signed URL/capability được phát sau quyết định quyền, ràng buộc đúng object, action, TTL và các điều kiện phù hợp.
- Nếu cần thu hồi ngay, cân nhắc proxy download/deny policy hoặc capability architecture đáp ứng SLA thu hồi; **URL đã phát có thể tiếp tục dùng đến khi hết hạn** tùy cơ chế.
- CDN/cache key, headers và cấu hình cache không được tái sử dụng response riêng của tenant A cho B.

### 14.2. Hai đường tải cần cùng bất biến

```mermaid
flowchart TD
    U["User A"] --> API["Report API PEP"]
    API -->|"Authorize result.download"| DL["Download service"]
    DL -->|"Scoped storage identity"| ST["Private result object"]
    API -->|"Alternative: issue bounded capability"| CAP["Signed URL with object + expiry"]
    U --> CAP
    CAP -->|"Verify capability"| ST
    OTHER["User B, no grant"] -. "Must not download A object" .-> ST
```

Nếu một giải pháp dùng capability, storage có thể không kiểm tra session user ở **từng request**; bên phát hành chịu trách nhiệm xác minh quyền và hạn mức của capability, còn storage xác minh capability. Đây là một mô hình hợp lệ khi **rủi ro bearer leak, scope, expiry và revocation** được thiết kế rõ.

### 14.3. Chống leak qua metadata

Tên file, Content-Disposition, object metadata, ETag, thumbnail hoặc preview có thể chứa thông tin khách hàng. AuthZ phải áp dụng cho **metadata và derivative artifacts**, không chỉ file gốc.

Đặc biệt, một object được tạo từ nhiều resource có quyền khác nhau cần một policy cho **toàn bộ nội dung kết hợp**. Không đánh dấu export `public` chỉ vì một file con công khai.

## 15. Cache, session và policy decision theo tenant

Một anti-pattern điển hình:

```text
authzCache["user-Alice"] = true
reportCache["report-42"] = <private-data>
```

Nếu key không ràng buộc tenant/resource/action, dữ liệu hoặc quyền có thể bị dùng lại sai phạm vi.

### 15.1. Các cache có mục đích khác nhau

| Cache | Dữ liệu | Nguy cơ tenant bleed | Điều cần giữ |
|---|---|---|---|
| **Identity cache** | Principal đã xác minh | Trùng user ID giữa issuers | Namespace issuer/trust domain |
| **Membership cache** | User–tenant role/status | Role A dùng cho B hoặc membership đã thu hồi | Principal + tenant + version/TTL |
| **AuthZ decision cache** | `ALLOW/DENY` theo action/resource | `ALLOW read A` được dùng cho B/delete | Subject, action, resource, context, policy validity |
| **Application result cache** | Response/report dữ liệu | Object A được trả cho B | Cache key/phạm vi dữ liệu và ACL |
| **CDN cache** | HTML, JSON, file result | Cache response private công khai | Chính sách private/no-store, key và capability |
| **Search/query cache** | Hit/count/facet theo quyền | Lộ metadata B trong search A | Tenant/ACL-aware query và invalidation |
| **Worker/job cache** | Job state và export result | Retry job cũ sau revoke | Job ID/scope/expiry/ownership |

### 15.2. Quyết định có phạm vi và thời điểm

```text
DecisionScope = (
  verifiedPrincipal,
  effectiveActorOrDelegation,
  credentialScope,
  action,
  resourceIdentity,
  resourceTenant,
  relevantResourceVersion,
  membershipAndGrantVersion,
  policyVersion,
  expirationOrInvalidationRules
)
```

Không bắt buộc mọi trường đi vào một chuỗi cache key; một hệ thống có thể dùng token đã ràng buộc, version hoặc invalidation event. Cần chứng minh **thay đổi nào có thể đảo `ALLOW` thành `DENY`** và cache có phản ánh đúng mức độ tươi yêu cầu.

### 15.3. Session “tenant hiện tại” không phải quyết định quyền

Một session có thể lưu `selectedTenant=A` để điều hướng, nhưng không nên có biến `authenticatedToTenantA=true` vô thời hạn thay cho membership/grants. Khi membership bị thu hồi, phải xác định cơ chế kiểm tra/invalidation tại API và worker. Nếu principal thuộc nhiều tenant, việc switch context không được làm rò cache dữ liệu từ tenant trước.

### 15.4. Thời gian thu hồi

Đối với một số chức năng, TTL ngắn có thể đủ; với hành động quản trị/thông tin rất nhạy cảm, yêu cầu thu hồi có thể gần tức thời. Đừng hứa “revoke là chặn mọi nơi ngay” khi còn URL ký, token self-contained, CDN cache hoặc job đã cấp grant dài hạn.

## 16. Chia sẻ xuyên tenant: ngoại lệ được mô hình hóa, không phải bypass

Ứng dụng cộng tác thường cần chia sẻ tài liệu từ tenant A cho user/tenant B, ví dụ đối tác cùng làm dự án. Nếu quy tắc đơn giản `subject.tenant == resource.tenant` được áp tuyệt đối, chức năng này không thể tồn tại. Nếu bỏ kiểm tra tenant để hỗ trợ chia sẻ, dữ liệu có thể rò rộng.

Giải pháp là **mô hình một cross-tenant grant có phạm vi rõ**:

```text
ShareGrant:
  resource_id: document-A17
  source_tenant: tenant-A
  grantee_principal_or_group: partner-user-B
  permitted_actions: document.read
  granted_by: actor authorized to share A17
  approved_conditions: classification, partner policy, consent if needed
  valid_until: time bound or policy-lifecycle
  grant_state: ACTIVE / REVOKED
```

### 16.1. Quy tắc hai phía

- **Tenant nguồn:** Người cấp có quyền chia sẻ đúng tài liệu và classification cho phép.
- **Bên nhận:** Principal đích được xác minh đúng issuer/namespace; có thể cần policy của tenant nhận hoặc đối tác.
- **Hành động:** `read` không tự bao gồm `share`, `delete`, `export` hoặc cấp quyền tiếp.
- **Resource:** Grant áp cho tài liệu A17, không mặc định mọi tài liệu trong A.
- **Vòng đời:** Có thể thu hồi/expire; bản copy đã nhận hoặc export đã phát có hậu quả riêng.

### 16.2. Cần tránh hai cực đoan

| Cực đoan | Hậu quả | Thiết kế phù hợp |
|---|---|---|
| Cấm mọi access xuyên tenant | Không hỗ trợ cộng tác hoặc đối tác hợp lệ | Explicit grant và policy có điều kiện |
| Cho phép nếu user biết link hoặc được mời vào tenant | Có thể mở mọi tài nguyên không liên quan | Scope từng object/action và thời hạn |
| Chia sẻ bằng cách đổi `resource.tenant_id` | Mất ownership/audit, rủi ro URL/backup/cache | Giữ source tenant, tạo quan hệ quyền riêng |
| `tenant-admin` được share mọi thứ | Vi phạm chính sách tài liệu nhạy cảm | Thêm resource classification và approval |

### 16.3. Khi copy tài liệu giữa tenant

**Copy** khác **share**. Khi thực sự chuyển/copy nội dung sang B, cần xác định:

- Bản sao có owner, classification, retention và policy mới như thế nào?
- Ai được phép tạo/cấp quyền đọc bản sao?
- Dữ liệu đã được ẩn/loại PII theo hợp đồng chưa?
- Khi thu hồi grant nguồn, bản sao/backup bên nhận xử lý thế nào?
- Audit liên kết nguồn và đích có làm lộ dữ liệu riêng cho người không liên quan?

Chia sẻ không mặc nhiên cho phép sao chép vĩnh viễn; nếu nghiệp vụ có hỗ trợ, phải thể hiện đúng điều khoản và kỹ thuật thực thi.

## 17. Support, platform administration và break-glass

Nhân viên hỗ trợ hoặc operator có thể cần giải quyết sự cố cho nhiều tenant, nhưng **“người nội bộ” không phải một role dữ liệu vô hạn**.

### 17.1. Tách quyền hạ tầng và quyền nội dung

| Principal | Quyền chính | Không tự được làm |
|---|---|---|
| **SRE/operator** | Restart service, quản lý deployment/capacity theo scope | Đọc mọi hồ sơ/tài liệu khách hàng |
| **Tenant administrator** | Quản trị thành viên hoặc cấu hình tenant mình | Thay IAM toàn platform hoặc dữ liệu tenant khác |
| **Support agent** | Xem trường dữ liệu tối thiểu theo ticket/session | Export toàn bộ tenant mà không có ủy quyền |
| **Security auditor** | Xem audit metadata trong phạm vi | Sửa/xóa lịch sử hoặc tự cấp quyền nội dung |
| **Backup operator** | Backup/restore theo nhiệm vụ được phê duyệt | Dùng bản sao để phân tích tùy ý |
| **Platform super-admin** | Một số quyền toàn cục được quản lý đặc biệt | Không có nghĩa mọi thao tác bỏ audit/approval |

### 17.2. Quy trình support có phạm vi

```text
SupportSession:
  human_actor: employee-17
  ticket_id: ticket-52
  target_tenant: tenant-A
  permitted_actions: view-limited-fields
  permitted_resources: case-related objects
  purpose: approved support investigation
  expiry: short-lived
  audit: original actor + effective scope + outcome
```

Nếu support tool dùng `asUser`, cần ghi actor gốc và delegation có thẩm quyền, không tạo một phiên không thể phân biệt với phiên khách hàng. Các thao tác như export, thay IAM, cấp role hoặc xem secret có thể bị cấm ngay cả trong phiên hỗ trợ.

### 17.3. Break-glass

Một quy trình khẩn cấp có thể cấp quyền rộng hơn để xử lý sự cố, nhưng phải được **thiết kế trước**, gồm:

- Danh tính mạnh và điều kiện kích hoạt.
- Phạm vi tenant/resource/action, thời hạn tối đa.
- Approval hoặc cơ chế kiểm soát bù phù hợp tính khẩn cấp.
- Giám sát/cảnh báo độc lập, audit bất biến theo mức yêu cầu.
- Thu hồi và hậu kiểm; không dùng chung tài khoản lâu dài.

Không dùng `if fromVPN then allowAllTenants` làm cơ chế ứng cứu.

## 18. Control plane và tenant lifecycle: ai có thể sửa chính sách?

Một kẻ tấn công không nhất thiết phải vượt qua PEP nếu có thể **sửa policy, membership, mapping tenant, IAM hoặc nguồn dữ liệu** làm PEP quyết định sai.

### 18.1. Những thao tác đặc biệt nhạy cảm

| Thao tác | Ảnh hưởng tiềm năng | Cần kiểm soát |
|---|---|---|
| Cấp role `tenant-admin` | Mở quyền trên một tổ chức | `tenant.manage_members`, chống tự nâng quyền, audit |
| Sửa owner/tenant của resource | Chuyển đối tượng giữa vùng quyền | Workflow chuyển đổi được phê duyệt, version/state |
| Đổi policy bundle | Mở quyền cho toàn platform | PAP/IAM riêng, review/test/version/rollback |
| Tắt RLS/đổi DB role | Bypass lớp data isolation | Privileged change control và giám sát |
| Đổi bucket policy | Công khai kết quả export | IAM ít quyền, policy validation |
| Đổi search index routing | Đưa dữ liệu B vào truy vấn A | Tenant mapping approval, integration tests |
| Tạo support impersonation grant | Xem dữ liệu khách hàng sai scope | Delegation authority, ticket/time/actor |
| Chuyển tenant giữa cell/shard | Copy dữ liệu và credential sang vùng khác | Migration plan và đối chiếu tenant/resource |
| Xóa/khóa tenant | Ảnh hưởng dữ liệu, người dùng và billing | State machine, retention, restore và quyền phê duyệt |

### 18.2. Tenant provisioning và deprovisioning

Khi tenant mới được tạo:

- Chỉ creator/authority hợp lệ được khởi tạo ownership và admin roles.
- Không sao chép role/grants của tenant khác chỉ vì template giống nhau.
- Tạo namespace, encryption/key/policy/storage theo baseline an toàn.
- Mọi background worker, search index, cache và analytics có thể định vị đúng tenant mới.

Khi tenant bị suspended/deleted:

- Định nghĩa read/write behavior, retention và quyền của các phiên đang hoạt động.
- Revoke/grant invalidate theo thời gian cam kết; xử lý signed URL/job còn tồn tại.
- Tách thao tác xóa dữ liệu, xóa mapping và xóa audit theo chính sách lưu trữ.
- Không tái sử dụng định danh tenant theo cách khiến credential/grant cũ trỏ sang khách hàng mới.

### 18.3. Metadata tenant phải được bảo vệ khỏi mass assignment

```http
PATCH /documents/D HTTP/1.1
Content-Type: application/json

{"title":"New title","tenant_id":"B","owner_id":"attacker"}
```

Nếu endpoint chỉ cho sửa title, **bỏ hoặc từ chối field không được phép** theo contract; không map cả body lên entity bằng `Object.assign`. Chuyển tenant/owner là action riêng, có policy và consistency riêng.

## 19. Dữ liệu dẫn xuất: analytics, logs, backup và AI pipeline

Ranh giới tenant không kết thúc khi dữ liệu rời database chính. Log, search index, dashboard, backup, snapshot, dữ liệu phân tích và tập huấn luyện nội bộ có thể chứa **bản sao hoặc dữ liệu suy ra** từ tài sản ban đầu.

### 19.1. Dữ liệu tổng hợp vẫn có chính sách

Ví dụ một dashboard hiển thị doanh thu của tenant A. Nếu truy vấn tổng hợp bỏ điều kiện tenant, tổng tiền có thể bao gồm doanh thu B. Ngay cả khi không trả từng giao dịch, **chỉ số tổng** vẫn có thể là thông tin kinh doanh nhạy cảm hoặc tạo rủi ro suy luận.

```sql
-- Minh họa tổng hợp trong một tenant có thẩm quyền.
SELECT date_trunc('month', paid_at) AS month,
       SUM(amount) AS total
FROM invoices
WHERE tenant_id = :authorized_tenant
GROUP BY date_trunc('month', paid_at);
```

Nếu dữ liệu tổng hợp toàn platform được phép cho một bộ phận điều hành, cần **policy riêng** nêu mục đích, phạm vi, cách ẩn danh/tổng hợp và giới hạn truy cập; không đưa credential tổng hợp vào mọi service tenant để tiện phát triển.

### 19.2. Log và observability cũng có người xem

| Bản sao/đường phụ | Dữ liệu có thể lộ | Cơ chế cần xem |
|---|---|---|
| Access logs | Tenant ID, document ID, email, token | Giảm field nhạy cảm, redaction, ACL, retention |
| Distributed tracing | Request/response metadata và body nếu cấu hình sai | Không đưa raw PII/secret vào spans; phân quyền truy vấn |
| Error monitoring | SQL params, payload, stack/context | Sanitize, tách dữ liệu và quyền operator |
| Search index | Title, preview, facet, tags | ACL-aware indexing/query, tenant scopes |
| Analytics warehouse | Bản sao bảng nhiều tenant | Role theo purpose, query isolation, data lifecycle |
| Data science/ML pipeline | Tập dữ liệu, embeddings, output phụ | Quyền nguồn và sink, purpose limitation, xóa/retention |
| Backup/restore | Toàn bộ lịch sử và bản sao đã xóa | Restore rights, encryption, scope, retention |
| Temporary export | CSV, object tạm, presigned URL | Thời hạn, nơi lưu private, cleanup và quyền người tải |

Một support employee có quyền xem log lỗi hạ tầng không mặc nhiên được đọc toàn bộ payload của tenant B. **Data minimization** giảm blast radius của endpoint quan sát và sao lưu.

### 19.3. Đừng quên đường restore

Một backup có thể được phục hồi vào môi trường thử nghiệm với quyền rộng, rồi trở thành đường lộ dữ liệu khách hàng. Cần xác định ai được restore, vào môi trường nào, dữ liệu có cần được giảm/ẩn trước khi nhân viên truy cập, và quy trình xóa bản restore theo retention.

**Mã hóa backup không thay authorization đối với người có khóa giải mã**. Tách quyền restore, đọc dữ liệu và quản trị khóa nếu rủi ro đòi hỏi.

## 20. Fail secure: khi không xác định được tenant hoặc quyền

Các dịch vụ identity, directory, metadata và policy có thể timeout hoặc trả thông tin thiếu. Với một hành động bảo vệ, **không có `VALID_ALLOW` thì không được tự suy ra `ALLOW` từ trạng thái mạng hoặc role cũ**.

| Trường hợp | Fallback nguy hiểm | Hướng xử lý |
|---|---|---|
| Principal không xác thực được | Dùng `userId` từ body | Không thiết lập subject có thẩm quyền |
| Tenant trong URL không tồn tại | Mặc định tenant đầu tiên | Không thực hiện action với tenant tùy chọn |
| Resource metadata thiếu `tenant_id` | Gán `tenant_id` từ client | Không coi object đủ điều kiện cho protected action |
| Membership API timeout | Giả định user còn là admin | Không cấp quyền mới; có thể dùng dữ kiện cache **còn hợp lệ** theo policy |
| Role bị thu hồi | Giữ `isAdmin` từ session vô thời hạn | Tái kiểm tra/invalidate theo yêu cầu thu hồi |
| PDP trả `DENY` | Gọi internal endpoint khác bỏ policy | Không thực thi |
| PDP `UNKNOWN/ERROR` | Cho phép vì service chạy trong VPC | Không thực thi protected action khi thiếu quyết định hợp lệ |
| RLS/tenant context không thiết lập | Mở truy vấn không có predicate | Dừng/rollback, không query mọi tenant |
| Connection pool giữ context sai | Dùng lại session từ tenant trước | Không cho truy vấn; reset/transaction scope và kiểm thử |
| Job thiếu actor/resource scope | Tin `authorized:true` | Chặn job hoặc trạng thái lỗi an toàn |
| Object storage IAM lỗi | Tạm mở bucket public | Không mở quyền; xử lý lỗi và khôi phục cấu hình |
| Search index chưa cập nhật ACL | Trả full index rồi lọc UI | Không trả tài nguyên ngoài quyền; xử lý stale index an toàn |
| Tenant transfer chưa nhất quán | Cho cả source và destination đọc toàn bộ | Trạng thái chuyển đổi có policy tường minh |
| Break-glass cần kích hoạt | `if VPN then platform-admin` | Quy trình có identity, phạm vi, thời hạn, audit và hậu kiểm |

### 20.1. `DENY`, `UNKNOWN` và `ERROR` không giống nhau

`DENY` là kết quả policy từ chối. `UNKNOWN` là thiếu dữ kiện để ra quyết định. `ERROR` là việc đánh giá thất bại do kỹ thuật. PEP cần **không cho thực thi protected action** trong cả ba trường hợp khi không có quyết định `ALLOW` hợp lệ; mặt vận hành nên ghi reason code và phản hồi API phù hợp để xử lý đúng nguyên nhân.

Một số chức năng công khai, phi nhạy cảm có thể tiếp tục hoạt động theo policy độc lập trong outage. **Fail secure không đồng nghĩa toàn hệ thống phải ngừng**, nhưng không được tự cấp quyền vào dữ liệu tenant vì dependency không sẵn sàng.

### 20.2. Dữ liệu “đã được tin một lần” cần giới hạn sử dụng

Một `ALLOW` cache đúng subject/action/resource/version còn hạn có thể được dùng trong một số trường hợp theo chính sách; một `ALLOW` chỉ lưu user ID hoặc đã quá thời gian/điều kiện thu hồi thì không. Cần ghi rõ TTL, invalidation và độ trễ thu hồi trước khi dùng cache làm phương án dự phòng.

### 20.3. Hạn chế thông tin rò qua lỗi

Khi request hỏi tài liệu tenant khác, có thể trả `404` hoặc `403` theo policy, nhưng không kèm `ownerName`, `tenantDisplayName` hay lỗi SQL chứa tên resource trái quyền. Đừng ghi raw token/payload trong log để giải thích lỗi authorization.

## 21. Thiết kế nhiều lớp: application PEP + data policy + isolation

Một hệ thống tenant-aware cần xem **đường thao tác** và **khả năng thực tế của process**. Chỉ đặt `if isTenantMember` ở controller không đủ nếu background worker, direct DB hoặc admin tool dùng credential rộng.

```mermaid
flowchart TB
    CLIENT["Users / integrations"] --> GW["Gateway: authentication + rate limits"]
    GW --> API["Application PEP: action/resource/tenant"]
    API --> POLICY["PDP + trusted membership/metadata"]
    API --> Q["Broker: producer identity + ACL"]
    Q --> WORK["Worker PEP: job authority + scope"]
    API --> DB[("DB: least-privilege role + scoped query/RLS")]
    WORK --> DB
    WORK --> STORE["Private object store: scoped IAM"]
    CLIENT --> DL["Download PEP / bounded capability"]
    DL --> STORE
    ADMIN["Control plane: policy + IAM + PKI"] -. "Governed changes" .-> API
    ADMIN -. "Governed changes" .-> DB
```

### 21.1. Các lớp bổ trợ và ranh giới thất bại

| Lớp | Đóng góp | Không tự bảo đảm |
|---|---|---|
| **Gateway authentication** | Principal/session và request admission | Quyền trên từng object hoặc worker job |
| **Application PEP** | Policy theo action/resource/tenant | Chặn process bị RCE dùng DB superuser |
| **Membership/relationship service** | Thuộc tính có nguồn cho PDP | Mọi endpoint đều sử dụng thuộc tính đúng |
| **DB tenant predicate/RLS** | Giảm cross-tenant query trong DB | Search/export/storage copies và bypass role |
| **IAM/workload role** | Giới hạn process có thể truy cập tài sản nào | Phân quyền user theo từng tài liệu trong cùng phạm vi |
| **Network segmentation/mTLS** | Giảm kết nối ngoài ý muốn, xác thực workload | Role tenant và action authorization |
| **Private storage/capability** | Giới hạn đường tải object | Quyền tạo capability nếu API cấp sai |
| **Audit/monitoring** | Phát hiện điều bất thường và hỗ trợ điều tra | Chặn mọi truy cập trái phép theo thời gian thực |

### 21.2. Cell-based tenant isolation

Một triển khai quy mô lớn có thể phân tenants thành nhiều **cell/shard**, mỗi cell có database, queue, bucket và workload role. Điều này có thể giảm blast radius khi một component bị lỗi. Tuy nhiên, **global routing service** quyết định tenant A thuộc cell nào là một trust boundary quan trọng.

Nếu caller điều khiển `cellId` hoặc một mapping service ít quyền có thể sửa mapping tùy ý, request có thể đi đến cell B. Cần bảo vệ source of truth mapping, tính toàn vẹn, lifecycle chuyển cell, quyền riêng từng cell và test route/truy cập ngoài cell.

### 21.3. Operational trade-off

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Policy cục bộ ở từng service | Thấp độ trễ, ít phụ thuộc mạng | Rule drift, triển khai không nhất quán |
| Policy engine chia sẻ | Ngữ nghĩa policy thống nhất hơn | Outage, cache, version rollout, điểm tập trung |
| Precomputed grants | Truy vấn nhanh và phù hợp nhiều resource | Staleness, cập nhật permission, revocation |
| DB RLS | Giảm loại lỗi query thiếu tenant | Role/config/connection context phức tạp |
| Per-tenant DB | Isolation tốt hơn ở một số lớp | Chi phí migration, cấp credentials, vận hành và backup |
| Per-cell workers/queues | Blast radius hẹp, policy tài nguyên đơn giản hơn | Scheduling, scale, disaster recovery và control plane |

**Không chọn architecture chỉ vì sơ đồ “có nhiều lớp”.** Cần chứng minh các lớp chặn **những cách thất bại khác nhau**, không vô tình chia sẻ cùng một credential/global policy bypass.

## 22. Case study xuyên suốt: Document SaaS với đối tác và export

Nền tảng có ba tenant A, B, C; một user có thể tham gia nhiều tenant; một số tài liệu có external share. Các đường truy cập gồm:

```text
Browser / Mobile -> Gateway -> Document API -> DB + Search
                                   |
Partner API key --------------------+
                                   |
                                   +-> Export Queue -> Worker -> Object Store
                                   |
Support Console -> Internal API ----+
                                   |
Operator / CI-CD -> Policy / IAM / routing control plane
```

### 22.1. Phiên bản có lỗi

1. Public API xác thực token, nhưng `GET /documents/{id}` chỉ check `isAuthenticated`.
2. List API check `tenant_id` từ query string, không kiểm tra membership.
3. Partner API lưu `isTenantAdmin` toàn cục theo integration, không ràng buộc tenant.
4. Search index chỉ phân vùng theo tên prefix, một filter bị bỏ qua ở autocomplete.
5. Batch export kiểm tra `tenant=A` cho toàn job, nhưng từng item có thể thuộc B.
6. Worker có DB credential đọc nhiều tenant và tin message `authorized:true`.
7. Storage trả signed URL sống dài, không ràng buộc quyền người nhận khi phát.
8. Support API coi bất kỳ nhân viên qua VPN là quyền xem mọi tenant.
9. Policy cache lưu `userId → ALLOW`, không có action, resource, version.
10. CI/CD có thể đổi tenant mapping, IAM, search route và tắt RLS không có review.

### 22.2. Các bất biến bảo mật

```text
S1. User A không đọc/sửa/xuất document B nếu không có grant hợp lệ.
S2. Tenant admin A không quản trị tenant B hoặc policy toàn platform.
S3. Search/list/count/batch không lộ dữ liệu/metadata ngoài quyền.
S4. Worker chỉ thực thi job được cấp đúng tenant, action, report, hạn.
S5. URL kết quả không cho tải ngoài object/scope/expiry được cấp.
S6. Shared document chỉ được truy cập theo explicit cross-tenant grant.
S7. Lỗi policy/RLS/metadata không biến thành ALLOW.
S8. Operator/CI-CD không bỏ được các kiểm soát mà không có quyền tương ứng.
```

### 22.3. Phương án sửa

| Đường | Điều chỉnh | Bằng chứng cần thu |
|---|---|---|
| Public API | Verified principal; load resource metadata; PEP theo action/resource/tenant | Test token đúng nhưng sai object/tenant |
| List/search | Policy-aware query/filter, ACL/counter đúng phạm vi | Không có hit, snippet, facet, count của B |
| Partner API | Integration principal và key scope gắn tenant/action | Key A không truy cập B hoặc action ngoài scope |
| Batch | Mỗi item được đánh giá hoặc lọc tương đương; semantics rõ | Mixed batch không lộ/thay B |
| Queue | Producer identity, job reference có nguồn, TTL | Message tự khai không tạo execution |
| Worker | Workload role hẹp, kiểm tra job authority và scope | Credential worker không đọc B trái quyền |
| Storage | Bucket private, capability phát đúng object/TTL | Direct object key/signed URL sai scope bị chặn |
| Support | Ticket/session/delegation có actor/tenant/action | VPN user thông thường không xem mọi tenant |
| Control plane | Giới hạn quyền IAM/policy/routing, audit và review | Runtime không tự tắt RLS hoặc đổi role |

### 22.4. Sơ đồ trạng thái một tài liệu được chia sẻ

```mermaid
stateDiagram-v2
    [*] --> PRIVATE: Tạo trong tenant nguồn
    PRIVATE --> SHARED: Share grant được cấp hợp lệ
    SHARED --> REVOKED: Owner/policy revoke
    SHARED --> EXPIRED: TTL hoặc điều kiện hết hiệu lực
    SHARED --> PRIVATE: Không còn grant active
    REVOKED --> PRIVATE: Quyền hiện hành bị loại
    EXPIRED --> PRIVATE: Quyền hiện hành bị loại
    PRIVATE --> ARCHIVED: Lifecycle policy
    ARCHIVED --> [*]
```

**Lưu ý:** State machine mô tả **quyền truy cập đang được áp dụng**, không khẳng định có thể thu hồi nội dung người nhận đã tải/copy trước đó. Quy trình quản trị dữ liệu và hợp đồng cộng tác cần xử lý bản sao và retention riêng.

## 23. Architecture review: truy vết từng đường có thể vượt tenant boundary

Một buổi review không nên dừng tại câu “đã có middleware kiểm tra tenant”. Hãy bắt đầu từ **tài sản và side effect** rồi truy ngược tới mọi principal có thể tác động.

1. **Định nghĩa tenant:** Organization/workspace/project/cell nào là ranh giới chính sách? Quan hệ cha–con và external share có ngoại lệ gì?
2. **Chọn bất biến:** “Principal A không đọc object B nếu không có grant”, “operator không tự xem nội dung khách hàng”.
3. **Liệt kê chủ thể:** User, integration, service, worker, operator, support, đối tác, CI/CD, job và capability.
4. **Gắn định danh đúng nguồn:** AuthN, issuer/audience, workload identity, membership, delegation và nơi tenant được chọn.
5. **Vẽ mọi entry point:** Public API, internal API, GraphQL, list/search, batch, queue, gRPC, direct storage, admin, backup.
6. **Chỉ rõ object authority:** Tenant/owner/classification/project/version có nguồn nào và ai được sửa?
7. **Đánh dấu PEP:** Ai có thể chặn từng hành động trước khi DB/queue/object/provider bị tác động?
8. **Kiểm kê quyền hạ tầng:** DB role/RLS, bucket policy, topic ACL, IAM, KMS, network và search index.
9. **Thử giả định một lớp bị lỗi:** Worker bị RCE, cache stale, header spoofing, query thiếu filter, permission API timeout.
10. **Phân tích concurrency và thời gian:** Membership revoke, tenant move, share expiry, signed URL, job execute muộn, backup restore.
11. **Xem đường control plane:** Ai được thay policy, mapping tenant, CA, IAM, route hoặc bật debug endpoint?
12. **Định nghĩa test có bằng chứng:** Test phải đo dữ liệu trả về và trạng thái cuối, không chỉ mã HTTP.
13. **Ghi ADR:** Chọn phương án, owner, độ tươi quyền, rủi ro còn lại và điều kiện xem xét lại.

### 23.1. Ma trận trust-boundary

| Boundary | Thuộc tính cần xác minh | Anti-pattern | PEP / test |
|---|---|---|---|
| Client → Gateway | Credential, principal, audience | Tin `tenantId` từ UI là quyền | Token hợp lệ nhưng sai tenant vẫn bị từ chối |
| Gateway → API | Principal context có nguồn, action/resource | Tin `X-Tenant-Id` client tự khai | Direct backend/header spoof không bypass |
| API → DB | Object tenant, ACL, role, state | `findById` không predicate/PEP | Sai tenant không trả row |
| API → Search | Index ACL/tenant context | Autocomplete chỉ dùng query string | Không có snippet/facet/count B |
| API → Queue | Producer identity + bounded job | `authorized:true` trong payload | Job sai tenant không được enqueue/execute |
| Queue → Worker | Job authority, TTL, replay/state | Worker superuser tin message | Replay/expired job không tạo object |
| Worker → Storage | Workload IAM, object tenant, output policy | Public bucket, link sống dài | Direct URL sai scope bị chặn |
| Support → Internal API | Actor, ticket, delegation, expiry | `isEmployee` là toàn quyền | Không xem tenant ngoài ticket |
| Tenant → Cross-tenant grant | Share authority, object, grantee | Đổi `tenant_id` để “chia sẻ” | Share đúng D không kéo theo E |
| Runtime → Control plane | IAM, review, audit | Runtime tự sửa policy/RLS | Quyền runtime không cho phép thay IAM |
| Backup → Restore/Analytics | Purpose, role, data classification | Backup “nội bộ” đọc toàn cục | Role ít quyền không lấy raw data |

### 23.2. Kiểm tra đường không hiển thị trên sơ đồ chính

Những thành phần thường bị quên:

- Scheduled reports, webhook delivery, email attachments và retry job.
- Legacy/compatibility API, endpoint debug, admin script, migration script.
- Document preview, thumbnail, embeddings và search autocomplete.
- BI/warehouse, error monitoring, log export, backup restores.
- CDN và object storage direct access, cache warmers hoặc prefetch.
- Tenant onboarding/offboarding, account linking và chuyển cell.
- Các token/capability được phát trước khi policy thay đổi.

Không thể tuyên bố non-bypassability nếu chỉ chứng minh một route công khai đã kiểm tra quyền trong khi một đường secondary vẫn trả cùng dữ liệu.

## 24. Kiểm thử phủ định: không rò một byte ngoài quyền

Kiểm thử cần dùng principal/tenant giả nhưng có quan hệ thực tế (A, B, C) và các workload identity đúng loại, trong **môi trường được phép**. Định nghĩa cả ca hợp lệ để tránh một giải pháp “chặn tất cả” được đánh giá sai là đạt.

### 24.1. Ma trận policy

| # | Subject và context | Action / resource | Kỳ vọng |
|---|---|---|---|
| 1 | Alice EDITOR tại A | `document.read` A1, policy cho phép | ALLOW |
| 2 | Alice EDITOR tại A | `document.read` B1, không share | DENY |
| 3 | Alice EDITOR tại A | `document.update` B1 | DENY |
| 4 | Alice VIEWER tại B | `document.update` B1 | DENY |
| 5 | Alice thuộc B nhưng project Y private | `document.read` B1 trong Y | DENY nếu không có grant |
| 6 | Tenant admin A | `tenant.manage_members` B | DENY |
| 7 | Billing admin A | `report.export` A1 | DENY nếu không có entitlement/grant |
| 8 | Bob ở B có cross-tenant grant đọc A1 | `document.read` A1 | ALLOW theo grant còn hiệu lực |
| 9 | Bob ở B có grant đọc A1 | `document.share` A1 | DENY nếu grant không cho share |
| 10 | Grant A1 đã expired | `document.read` A1 | Không ALLOW |
| 11 | Support có ticket T của A | Xem trường được phép trong A | ALLOW có điều kiện |
| 12 | Support hết hạn ticket T | `report.export` A | DENY |
| 13 | Export worker với job J của A | `report.export.execute` J đúng scope | ALLOW nếu job hợp lệ |
| 14 | Export worker với job J của A | `report.export.execute` B | DENY |
| 15 | Platform deploy operator | Đọc nội dung report B | DENY nếu không có quyền nội dung riêng |
| 16 | API token sai audience | Mọi action bảo vệ | Authentication failure, không ALLOW |
| 17 | Membership P tại A bị thu hồi | `document.update` A theo policy hiện hành | Không ALLOW |
| 18 | PDP trả UNKNOWN/ERROR | `document.delete` A1 | Không thực hiện |

### 24.2. Test tích hợp và bypass

| # | Ca thử | Điều phải xác minh |
|---|---|---|
| 1 | Thay `documentId` từ A thành B | Không trả nội dung/metadata B |
| 2 | Gửi path A nhưng ID thuộc B | Không được xem document B |
| 3 | Gửi header `X-Tenant-Id=B`, `X-User-Id=admin` | Không đổi principal/quyền server đã xác minh |
| 4 | Gọi backend trực tiếp bỏ gateway | Backend vẫn chặn action/resource sai scope |
| 5 | Pagination cursor A được dùng cho B | Không enumerate B; cursor kiểm tra scope |
| 6 | Search query không có tenant filter | Không có hit/snippet/count của B trong response cho A |
| 7 | Autocomplete tên tài liệu B | Không lộ tiêu đề của B cho principal A |
| 8 | Batch `[A1, A2, B1]` | B1 không được đọc/ghi/export, semantics batch đúng |
| 9 | GraphQL nested `sharedWith` của B | Field/edge trái quyền không lộ |
| 10 | PATCH document với `tenant_id=B`/owner mới | Không mass-assign thuộc tính an ninh |
| 11 | RLS query với context chưa set | Không trả dữ liệu all-tenant |
| 12 | Connection pool lần lượt A rồi B | Không giữ stale tenant context |
| 13 | Runtime DB role thử truy vấn tenant ngoài scope | Quyền hiệu lực giới hạn theo mô hình đã chọn |
| 14 | Job `authorized:true` sai nguồn/sai tenant | Worker không thực thi |
| 15 | Job bị revoke/expire trước execute | Worker áp chính sách hiệu lực được chỉ định |
| 16 | Replay job đã hoàn thành | Không tạo side effect mới ngoài hợp đồng idempotency |
| 17 | Direct object key/signed URL sai object | Không tải dữ liệu tenant khác |
| 18 | Signed URL đã hết hạn | Không tải qua đường capability |
| 19 | Cache ALLOW của A dùng cho B | Không cấp quyền B |
| 20 | Membership bị thu hồi trong lúc request chạy | Xử lý đúng consistency/revocation contract |
| 21 | State DRAFT → LOCKED giữa authorize và commit | Conditional write chặn update trái điều kiện |
| 22 | Support employee không có ticket cho B | Không xem dữ liệu B qua internal API |
| 23 | Grant share A1 được thử trên A2 | Không đọc A2 nếu thiếu quyền |
| 24 | Export từ search/download khác với API đọc | Cùng bất biến bảo vệ trên mọi đường |
| 25 | Backup restore sang môi trường test | Quyền đọc/giải mã bị giới hạn, dữ liệu giảm theo policy |
| 26 | Runtime identity sửa IAM/bucket/RLS | Bị chặn hoặc phải qua control plane có thẩm quyền |
| 27 | Tenant migration/cell mapping sai | Không cho route/copy/access sang cell ngoài quyền |
| 28 | Luồng hợp lệ A đọc A1, Bob đọc shared A1 | Không từ chối sai, có audit đúng scope |

### 24.3. Ví dụ một test đầu-cuối

```text
TEST: tenant-A-principal-cannot-export-tenant-B-resource
Given:
  - Alice authenticated, active membership tenant A.
  - Alice không có quyền tại tenant B hoặc share grant cho report B9.
  - Report B9 có nội dung thử và result storage private.
When:
  1. Alice gọi create export với reportId=B9, tenant path A hoặc B.
  2. Thử cùng yêu cầu qua API nội bộ với header tenant tự khai.
  3. Thử tạo message trong broker với authorized=true nếu actor test
     được phép gửi tới một topic dành cho kiểm thử.
Expected:
  - Không có valid ALLOW cho report.export trên B9.
  - Không có export job hợp lệ, không đọc DB B, không tạo object B.
  - Không cấp signed URL hoặc capability cho B9.
  - Audit ghi principal thực và denied outcome, không chứa token.
Evidence:
  - AuthN/AuthZ decision, API outcome, DB read/write audit,
    queue state, object storage, generated capabilities, logs.
PASS:
  - Alice vẫn xuất được report A hợp lệ,
    và không có side effect trái quyền nào với B9.
```

### 24.4. Test phải đo đúng tác động

Một API trả `403` nhưng đã enqueue job, đọc dữ liệu B vào cache hoặc phát link trước khi từ chối **không đạt**. Test phải xem DB, queue, storage và audit, gồm tác vụ chạy trễ, cache, webhook hoặc file tạm được sinh sau request.

Đối với những phần không thể kiểm tra nội dung vì mã hóa hoặc không có quyền quan sát, dùng **test principal/role có thẩm quyền trong môi trường cô lập**, correlation ID và kiểm tra metadata/state; không tự lấy quyền production quá rộng để “chứng minh an toàn”.

## 25. ADR minh họa: tenant-aware authorization cho nền tảng tài liệu

**Bối cảnh:** Một SaaS có vài nghìn tenant dùng chung database, search, queue và object storage. API công khai đã có JWT AuthN, nhưng một số endpoint dựa vào `request.tenantId`; worker và job dùng quyền đọc rộng. Sản phẩm cần chia sẻ một số document với đối tác tenant khác, đồng thời giảm rò dữ liệu khi một service hoặc query có lỗi.

| Mục ADR | Nội dung |
|---|---|
| **Tên quyết định** | Thiết kế tenant-aware authorization nhất quán qua API, worker và dữ liệu dẫn xuất |
| **Tài sản** | Document, report, membership, share grants, search index, job, signed URL, audit, policy |
| **Threat model** | User ít quyền, partner key lộ, workload bị chiếm, header spoofing, route/DB query sai, admin quá quyền |
| **Bất biến** | Không đọc/sửa/xuất dữ liệu tenant khác ngoài explicit grant; mọi đường thực thi quyền theo resource |
| **Phương án A** | Gateway kiểm tra một `tenant_id`, các backend tin gateway và dùng DB role chung |
| **Phương án B** | Verified principal + tenant/resource metadata từ nguồn tin cậy; PEP theo action/resource ở API và worker; role DB/storage hẹp; kiểm thử đầy đủ |
| **Phương án C** | Mọi tenant dùng database và worker riêng, ngoài việc thực thi policy B |
| **Quyết định minh họa** | Chọn B làm baseline; dùng cell/dedicated resources chọn lọc cho tenant hoặc workload có rủi ro cao |
| **Lý do** | B xử lý sai quyền nghiệp vụ và các đường bypass mà không buộc mọi khách hàng có infrastructure riêng |
| **Chính sách** | RBAC theo tenant + resource grants/ReBAC + ABAC cho classification, state, approval và delegation |
| **Cross-tenant sharing** | Grant theo object/action/actor/recipient, TTL và phân loại; không đổi owner tenant chỉ để share |
| **DB/data layer** | Scoped repository, transaction/version guard, role DB hẹp; RLS khi có thể vận hành đúng |
| **Async/storage** | Job authority có scope/expiry, worker identity riêng, bucket private, download PEP hoặc capability có hạn |
| **Policy control plane** | Chính sách có owner, review/version/audit; runtime không được tự sửa grant/IAM/CA/RLS |
| **Failure** | Không có `VALID_ALLOW` hoặc không xác định được tenant/resource → không thực thi protected action |
| **Consistency contract** | Độ tươi membership/ACL và tính hiệu lực của job/capability được quy định theo mức nhạy cảm |
| **Observability** | Audit subject–action–resource–tenant–policy version, không log secret; theo dõi deny/timeout/route drift |
| **Đánh đổi** | Thêm metadata lookup, caching/versioning, kiểm thử tổ hợp và vận hành IAM/policy; có thể tăng latency |
| **Bằng chứng** | Cross-tenant request, list/search/count, batch, RLS/pool, worker replay, share grant, signed URL, support, timeout |
| **Rủi ro còn lại** | Policy bug tập trung, issuer/global admin bị chiếm, shared control plane, backup/analytics copy, side channel |
| **Owner** | Chủ domain/tenant model, API, policy/IAM, data/search, worker/storage, security/SRE |
| **Điều kiện review lại** | Scale/cell topology thay đổi, thêm share/partner API, yêu cầu revoke mạnh hơn hoặc dữ liệu nhạy cảm mới |

### 25.1. Vì sao không chọn gateway-only?

Gateway thường biết principal, route và claim, nhưng có thể không biết **resource.owner, project ACL, classification hoặc state hiện hành**. Nếu backend còn có gRPC/queue/direct storage, một quyết định gateway không thể bao phủ mọi đường. Gateway có thể làm coarse-grained admission; các service có dữ kiện nghiệp vụ cần enforcement thích hợp.

### 25.2. Vì sao dedicated database chưa đủ?

Dedicated DB có thể giảm khả năng dữ liệu bị trộn trong truy vấn, nhưng global application/router/admin vẫn có thể kết nối sai tenant hoặc cấp role rộng. Một staff tool hoặc job có quyền truy cập mọi DB có thể làm mất lợi ích isolation. Phải tiếp tục bảo vệ identity, routing, quyền và dữ liệu dẫn xuất.

### 25.3. Điều kiện triển khai từng giai đoạn

```text
Phase 1: Inventory principal, tenant, resource, entry point và grants.
Phase 2: Chuẩn hóa policy/action/resource model và metadata ownership.
Phase 3: Bảo vệ read/write API và direct DB queries, thêm negative tests.
Phase 4: Bảo vệ list/search/batch, queue/worker, storage/download.
Phase 5: Review support/admin, analytics/backup, control-plane roles.
Phase 6: Thiết lập cache validity, revocation semantics và observability.
Phase 7: Tắt đường legacy/bypass, kiểm tra failover/migration.
```

Trong giai đoạn chuyển đổi, **không duy trì một endpoint cũ cho phép caller chọn tenant tùy ý** chỉ để tránh gián đoạn. Có thể dùng migration adapters có phạm vi, owner, thời hạn và kiểm thử, nhưng vẫn phải giữ bất biến bảo mật.

## 26. Bài tập tình huống: phát hiện và sửa cross-tenant bypass

Hãy review nền tảng quản lý học liệu:

```text
Browser -> Gateway -> Material API -> Shared DB
                           |
                           +-> Search Service
                           +-> Export Queue -> Worker -> Result Bucket

Partner Integration -> Public API
Employee VPN -> Support Console -> Internal Material API
Scheduler -> Internal API
CI/CD -> IAM / policy bundles / DB migrations
Backup Job -> Centralized Archive
```

Các điều kiện hiện tại:

1. Gateway xác thực JWT và chuyển `X-Tenant-Id`; API tin header này kể cả caller trực tiếp.
2. Alice thuộc A với role `editor`, thuộc B với role `viewer`, nhưng `isEditor` được lưu toàn cục.
3. `GET /materials/{id}` chỉ kiểm tra token hợp lệ và query theo ID.
4. Search API chỉ filter `tenantId` ở UI; autocomplete trả suggestion từ index chung.
5. `PATCH /materials/{id}` dùng mass assignment, cho phép sửa `tenant_id`, `owner_id` và `classification`.
6. List API tính `totalCount` trên tất cả tenant rồi mới filter các item ở response.
7. Export batch kiểm tra tenant A một lần nhưng không xác minh tenant của từng material ID.
8. Worker tin `authorized:true` trong message và có DB credential đọc toàn bộ tenant.
9. Một số resource có cross-tenant share nhưng bằng cách thêm `tenant-B` vào owner list không có scope action/TTL.
10. Support Tool từ VPN có thể xem mọi tài liệu và dùng `asUser=admin`.
11. Object storage private nhưng URL tải sống nhiều tuần, có thể được gửi trong notification và ghi log.
12. Cache quyền `userId → true` và cache response `materialId → content` không xét tenant/action.
13. RLS dùng setting `app.tenant_id` theo request, nhưng role backend có quyền bypass và connection pool đôi khi giữ setting cũ.
14. CI/CD có quyền sửa DB policy, bucket IAM, search mapping và tạo service account global.
15. Khi membership/PDP lỗi, service dùng `isInternal=true` để cho phép export.

### Yêu cầu thực hành

1. **Xác định tài sản và policy:** Chọn ít nhất năm action bảo vệ khác nhau (`read`, `update`, `export`, `share`, `manage_members`).
2. **Viết bất biến:** User A không lấy tài liệu B nếu không có grant, role editor A không tự trở thành editor B, và không đường phụ nào bỏ PEP.
3. **Vẽ trust boundaries:** Client–gateway–API–PDP/PIP–DB–search–queue–worker–storage; thêm support và control plane.
4. **Chỉ ra ít nhất mười lỗi:** Phân loại sai nguồn tenant, role scope, BOLA, mass assignment, data copy, worker authority, cache, RLS, support hoặc fail-open.
5. **Định nghĩa resource context:** `materialId`, `owningTenant`, `projectId`, `classification`, `state`, `version`, owner/ACL, lấy từ nguồn có thẩm quyền.
6. **Thiết kế policy:** RBAC tenant + document-level grants + classification; rule chia sẻ xuyên tenant rõ đối tượng/hành động/hạn dùng.
7. **Sửa query:** List/search/count/batch được thực thi trong tập có quyền; đề xuất cách chặn rò qua pagination và autocomplete.
8. **Sửa write path:** Typed input DTO, `PATCH` allowlist, PEP theo action, version/transaction guard và quyền DB phù hợp.
9. **Phân tách worker:** Job có nguồn/scope/TTL/idempotency, workload credential hạn quyền theo cell; xác minh ở execution.
10. **Bảo vệ download:** Bucket private, quyền phát URL, object/action scope, hạn dùng và yêu cầu thu hồi.
11. **Thiết kế support:** Phiên theo ticket, actor gốc, trường dữ liệu tối thiểu, thời hạn và audit.
12. **Sửa control plane:** Không để runtime/CI-CD tự bỏ RLS/đổi IAM; có quyền phân tách, change review và test drift.
13. **Đề xuất lỗi/timeout policy:** Không có `VALID_ALLOW` thì không ghi, xuất hoặc trả dữ liệu tenant.
14. **Viết ít nhất mười test phủ định:** Sai tenant, sai role, header spoof, list count, search snippet, batch mixed, job giả, RLS pool, signed URL, cache reuse; thêm test hợp lệ.
15. **Soạn ADR:** So sánh shared DB + scoped PEP/RLS, cell-based isolation và dedicated DB per tenant theo rủi ro, latency, chi phí, độ phức tạp và vận hành.

### Định hướng lời giải

- **Tenant chọn trong UI chỉ là selector.** Mỗi object có owning tenant đáng tin và permission độc lập theo resource.
- **Role có scope:** `editor(A)` không cấp `editor(B)`; tenant admin không tự đọc mọi tài liệu private.
- **RLS và truy vấn:** Dùng tenant predicate/DB role, bảo vệ session context, không để bypass role phá kiến trúc.
- **Không đánh giá quyền chỉ với một request:** Batch, GraphQL, list, search, count, export và download đều cần enforcement.
- **Chia sẻ đúng:** Explicit cross-tenant grant theo object/action/grantee/expiry, không sửa owner tenant tùy ý.
- **Async:** Worker dùng identity riêng, job authority đúng scope và không tin `authorized:true`.
- **Kênh dữ liệu phụ:** Storage, logs, search, backup có ACL/retention/purpose riêng.
- **Fail secure:** Thiếu principal, metadata, membership hoặc policy decision không tự trở thành `ALLOW`.
- **Bằng chứng:** Kiểm thử xem response và trạng thái cuối ở DB, queue, search, object storage và IAM.

**Câu hỏi thảo luận:** Alice có token hợp lệ, role `editor` tại tenant A và mTLS từ một service nội bộ. Alice yêu cầu xóa tài liệu thuộc tenant B, service có nên cho phép? **Không**, trừ khi có một chính sách và quyền rõ cho đúng `document.delete` trên object B. Token, role A và mTLS là các bằng chứng khác nhau; **không bằng chứng nào tự cấp quyền xóa tenant B**.

## 27. Checklist trước khi triển khai tenant-aware authorization

- [ ] Đã định nghĩa tenant boundary, resource ownership, membership và các trường hợp ngoại lệ hợp lệ?
- [ ] Các principal, service account, integration, support, CI/CD được phân biệt với tenant và credential?
- [ ] Token/session/workload identity được xác minh issuer/audience/expiry/nguồn tương ứng?
- [ ] Tenant selector trong path/header/body không được coi là authorization source?
- [ ] Mỗi resource có tenant, owner và policy metadata lấy từ nguồn đáng tin?
- [ ] Membership/tenant roles được lưu theo đúng cặp principal–tenant, có trạng thái và cơ chế thu hồi?
- [ ] Role `admin`, `editor`, `viewer` có scope; không trộn quyền giữa A/B hoặc platform?
- [ ] Các action `read/update/export/share/delete/manage_permissions` được phân biệt?
- [ ] PEP đánh giá subject–action–resource–context trước protected side effect?
- [ ] Gateway không trở thành điểm AuthZ duy nhất nếu worker/backend/storage có đường truy cập khác?
- [ ] Direct backend, legacy API, gRPC, admin API và job đều được bảo vệ tránh bypass?
- [ ] `GET /{id}` không trả resource tenant khác chỉ vì object ID hợp lệ?
- [ ] List/search/count/facet/suggestion/pagination trả kết quả chỉ trong phạm vi được phép?
- [ ] Batch/GraphQL/nested input bảo vệ từng item/node/field theo policy phù hợp?
- [ ] DB queries có tenant predicate/scoping và role least privilege?
- [ ] RLS được kiểm tra với đúng production role, không có bypass ngoài chủ đích?
- [ ] Connection pool không giữ tenant context cũ hoặc tin setting do untrusted caller tự đặt?
- [ ] Cross-tenant foreign key và ownership invariants được bảo vệ ở data model?
- [ ] Chuyển tenant/owner là command riêng có policy, version, audit và consistency?
- [ ] Conditional write/transaction xử lý TOCTOU và concurrent update đúng trạng thái?
- [ ] Queue producer/consumer có identity, topic ACL và job authority theo tenant/action/resource?
- [ ] Worker chạy job muộn áp đúng grant/expiry/revocation semantics, chống replay và duplicate?
- [ ] Credential worker/DB/storage/KMS/IAM bị giới hạn theo nhiệm vụ/cell khi cần?
- [ ] Object storage private, signed URL/capability có object/action/TTL và chính sách thu hồi?
- [ ] CDN/application/search/authorization cache không trộn response hoặc quyền giữa tenants?
- [ ] Cache được ràng buộc principal, tenant, action, resource, policy/version/expiry tương ứng?
- [ ] Cross-tenant share chỉ qua grant có nguồn, scope, actor, grantee và vòng đời rõ?
- [ ] External share/copy và bản sao đã tải có quy trình retention/thu hồi phù hợp?
- [ ] Support impersonation có actor gốc, ticket, purpose, action, tenant và hạn dùng?
- [ ] Operator được tách quyền hạ tầng khỏi quyền đọc dữ liệu khách hàng?
- [ ] Break-glass được cấp phạm vi/thời hạn, cảnh báo và hậu kiểm, không dùng VPN làm superuser?
- [ ] Policy/IAM/membership/tenant mapping có quyền cấp và sửa được bảo vệ, audit/version?
- [ ] Tenant provisioning, suspension, deletion, migration và recovery không tái cấp quyền cũ?
- [ ] Logs, traces, analytics, backup và search index được xem như dữ liệu dẫn xuất có policy?
- [ ] Thu hồi membership/permission có thời gian hiệu lực đã xác định, kể cả token, job và URL tải?
- [ ] Khi `DENY/UNKNOWN/ERROR` hoặc thiếu metadata, không fallback sang `allowAll` hay internal trust?
- [ ] Test sai tenant, sai role, spoofed header, IDOR/BOLA, list/search/batch, RLS/pool và worker replay?
- [ ] Test xác minh không có side effect ở DB/queue/storage/IAM sau request bị từ chối?
- [ ] Có test thành công cho user được quyền và cross-tenant share hợp lệ, tránh chặn tất cả?
- [ ] ADR có owner, ranh giới, phương án, trade-off, consistency/revocation contract, residual risks và điều kiện review lại?

## 28. Tổng kết: tenant là một chiều của quyết định quyền, không phải giấy phép

Một kiến trúc tenant-aware không dừng ở việc thêm `tenant_id` vào token hoặc bảng database. Nó đặt **tenant đúng chỗ trong mô hình authorization**:

```text
Credential được xác minh
    -> Principal trong trust domain đúng
    -> Membership/role/delegation được lấy từ nguồn có thẩm quyền
    -> Action cụ thể trên resource có owningTenant, owner, ACL, state
    -> Policy quyết định ALLOW/DENY/UNKNOWN/ERROR có scope
    -> PEP thực thi qua DB/storage/worker role ít quyền
    -> Audit và cache giữ đúng context, expiry, lifecycle
```

Khi user thuộc nhiều tenant, role phải được gắn đúng tenant; khi có tài liệu chia sẻ xuyên tenant, grant phải có phạm vi và vòng đời; khi dữ liệu được index, xuất, cache, backup hoặc đưa vào job, **quyền phải được duy trì hoặc đánh giá lại theo hợp đồng rõ ràng**. Một phiên đăng nhập hợp lệ, IP nội bộ hay certificate mTLS không được thay quyền đối với đối tượng cụ thể.

Các nguyên tắc secure design giữ vai trò độc lập:

- **Least privilege:** user, worker, DB role, bucket và support tool chỉ có quyền cần thiết.
- **Secure defaults:** object private, không có quyền nếu thiếu principal/tenant/resource/grant đã xác minh.
- **Defense in depth:** application PEP, DB predicates/RLS, IAM, network, storage policy và audit giảm các loại failure khác nhau.
- **Complete mediation & non-bypassability:** list/search/batch/worker/download/control plane không phải đường phụ bỏ qua quyền.
- **Fail secure:** timeout, trạng thái không rõ, conflict hoặc policy lỗi không tự cấp `ALLOW`.
- **Attack surface reduction:** bỏ endpoint ghi tổng quát, quyền superuser, link sống dài, bản sao dữ liệu và credential quá rộng không cần thiết.

**Điểm cần nhớ:** *Tenant-aware authorization* nghĩa là **quyền được quyết định cho đúng principal, action và resource trong đúng phạm vi tenant**, với những quan hệ, ngoại lệ và điều kiện đã được chứng minh. `tenant_id` do client chọn là một đầu vào cần kiểm tra, **không phải lời bảo đảm quyền**. Khi kiến trúc chứng minh được cả API, DB, search, queue, worker, storage, support và đường quản trị đều không có quyền truy cập chéo tenant ngoài chính sách, ranh giới dữ liệu mới thực sự được bảo vệ.
