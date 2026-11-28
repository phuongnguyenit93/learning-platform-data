# Đã kiểm tra object-level: checklist phân quyền cấp đối tượng trước production

Trước khi phát hành một tính năng, câu hỏi **“API này đã yêu cầu đăng nhập và kiểm tra role chưa?”** chưa đủ. Một người dùng có thể đăng nhập hợp lệ, có role `editor`, nhưng vẫn **không có quyền sửa tài liệu của người khác** hoặc tài liệu thuộc tenant khác. Checklist production phải xác nhận rằng hệ thống đã kiểm tra quyền trên **đúng tài nguyên cụ thể được yêu cầu**, đối với **đúng hành động và ngữ cảnh**, qua **mọi đường thực thi có thể truy cập**.

Đây là nội dung **“Đã kiểm tra object-level”** thuộc chương **Checklist production** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Bài kết nối mô hình **subject – action – resource – context**, RBAC, ABAC, quyền cấp đối tượng, tenant isolation, kiểm soát tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập. Trọng tâm là **một tiêu chuẩn kiểm tra và ký duyệt có bằng chứng** trước khi triển khai production, không chỉ một danh sách dấu tick hình thức.

**Kết luận cần chứng minh:** với mọi request có thể đọc hoặc tác động tới tài nguyên, server chỉ thực thi khi có `Permit` hợp lệ cho subject–action–resource–context đó; người không được phép không nhận được dữ liệu, không sửa được bản ghi, không gây tác dụng phụ và không đi vòng qua kiểm soát bằng endpoint hay job khác.

## 1. “Object-level” nghĩa là kiểm gì?

**Object-level authorization** là quyết định quyền áp dụng lên từng thực thể nghiệp vụ: tài liệu, đơn hàng, hóa đơn, project, user profile, file, bản ghi audit, membership hoặc job. Nó khác một điều kiện chung kiểu `isAuthenticated` hoặc `hasRole("editor")`.

Ví dụ hệ thống quản lý tài liệu đa tenant có:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Subject | `user-17` đã xác thực, membership `editor` ở tenant A |
| Action | `document:update` |
| Resource | `doc-A-41`, owner `user-17`, `locked=false` |
| Context | Tenant A đã xác minh, membership active, policy revision 12 |
| Decision | `Permit` nếu mọi điều kiện đạt |

Với cùng token và action nhưng resource là `doc-A-42` thuộc người khác hoặc `doc-B-9` thuộc tenant B, quyết định có thể là `Deny`. **ID khó đoán không thay thế kiểm tra quyền**, vì ID có thể lộ từ URL, liên kết chia sẻ, search response hoặc log.

Các lỗi tiêu biểu:

- **BOLA** (*Broken Object Level Authorization*): thiếu kiểm tra quyền trên tài nguyên được trỏ tới.
- **IDOR** (*Insecure Direct Object Reference*): thay một ID/reference để truy cập đối tượng không có quyền, một cách biểu hiện thường gặp của BOLA.
- **Vượt quyền ngang**: cùng role nhưng truy cập đối tượng của người khác.
- **Vượt quyền chéo tenant**: quyền thuộc tenant A bị dùng cho resource tenant B.
- **Bỏ qua điều kiện ABAC**: người có role phù hợp vẫn sửa tài liệu `locked=true` hoặc đối tượng có phân loại hạn chế.
- **Lỗ hổng cấp thuộc tính (BOPLA)**: được đọc/sửa đối tượng nhưng được xem hoặc sửa field không thuộc quyền, như `ownerId`, `tenantId` hoặc `internalNotes`.

Một cuộc kiểm tra object-level có thể phát hiện BFLA (*Broken Function Level Authorization*) ở endpoint phụ, nhưng không nên đánh đồng: **function-level** bảo vệ action/chức năng, còn **object-level** bảo vệ quyền với đối tượng cụ thể. Cần cả hai.

## 2. Tiêu chí hoàn thành phải đo được

Một dòng “đã kiểm tra object-level: ✅” **không đủ để ký duyệt** nếu không chỉ rõ phạm vi và bằng chứng. Nên định nghĩa mỗi hạng mục kiểm soát theo mẫu:

| Trường | Nội dung |
| --- | --- |
| `controlId` | Mã kiểm soát, ví dụ `AUTH-OBJ-01` |
| Phạm vi | Service, environment, API/transport, resource type |
| Chính sách chuẩn | Rule RBAC/ABAC, owner, tenant, object grants, deny overrides |
| Người chịu trách nhiệm | Owner của service/policy hoặc người review |
| Phép kiểm chứng | Code review, integration test, truy vấn DB, fault injection |
| Kỳ vọng | Permit/Deny và trạng thái dữ liệu/side effect |
| Kết quả quan sát | Kết quả test, request ID, policy/service revision |
| Bằng chứng | Artifact test, snapshot, PR/review, audit event |
| Trạng thái | Pass, Fail, Blocked, Exception approved |
| Thời điểm | Thời gian kiểm tra và phiên bản build/release được đánh giá |

**Pass** chỉ có ý nghĩa trong **đúng phạm vi đã kiểm**. Một bài test passing trên staging với policy revision cũ không chứng minh bản production hiện tại dùng cùng policy hay mọi endpoint đã được kiểm.

Nếu không kiểm được một đường truy cập quan trọng, ghi **Blocked/Unknown**, không tự đánh dấu Pass. Trường hợp ngoại lệ cần phê duyệt, hạn hết hiệu lực, biện pháp giảm thiểu và người chịu trách nhiệm theo quy trình phát hành.

## 3. Lập inventory tài nguyên và mọi đường truy cập

Trước khi test, liệt kê **tài nguyên** chứ không chỉ các URL. Một tài nguyên có thể đến được qua nhiều đường khác nhau:

| Resource | Đường truy cập trực tiếp | Đường phụ cần kiểm |
| --- | --- | --- |
| Document | REST detail: `GET/PATCH/DELETE /documents/:id` | GraphQL resolver, bulk, import, WebSocket |
| File đính kèm | `GET /files/:id/download` | Pre-signed URL, CDN, export, preview/thumbnail |
| Project | `PATCH /projects/:id` | Nested `/teams/:id/projects/:projectId`, search |
| Invoice | `GET /invoices/:id` | List/filter, report, CSV, background job |
| Membership | `POST /tenants/:id/roles` | Admin console API, internal service, event consumer |
| Audit record | `GET /audit/:id` | Search, download, analytics |
| Export job | `POST /exports` và `GET /exports/:id` | Worker, object storage, status/result URLs |

Với mỗi path, method, mutation, event hoặc queue message, xác định:

1. Subject được xác thực từ đâu?
2. Action nghiệp vụ thực sự là gì, có khác quyền đọc/sửa chung không?
3. Resource ID nào đến từ path/query/body/header/nested reference?
4. Resource và tenant thật được tải từ nguồn nào?
5. Chính sách được đánh giá tại PEP nào và theo revision nào?
6. Có lệnh đọc/ghi, file, event, cache hoặc job nào xảy ra **trước** Permit không?
7. Nếu service phụ thuộc lỗi hoặc quyết định không rõ ràng, thao tác có bị chặn không?

**Không mặc định** gateway hoặc UI đã che chức năng nên mọi entry point đều an toàn. Một GraphQL resolver hay worker có thể gọi repository trực tiếp, đi vòng qua middleware đã bảo vệ REST endpoint.

## 4. Chốt chính sách làm test oracle độc lập

Trước khi viết test, phải biết **quyền kỳ vọng** theo policy đã được phê duyệt. Không dùng kết quả của chính hàm `authorize` đang test làm “expected” vì khi implementation sai, test vẫn có thể pass.

Ví dụ chính sách minh họa:

- `viewer` được đọc những tài liệu được chia sẻ/cho phép trong tenant, không được sửa/xóa.
- `editor` được đọc theo grant, sửa **tài liệu mình sở hữu** khi chưa khóa.
- `tenant_admin` được quản lý tài liệu trong tenant nhưng **không** được bỏ qua luật khóa nếu đây là explicit deny.
- Không role thông thường nào được đọc/sửa tài nguyên ngoài tenant.
- `document:export` là action riêng và có thể cần grant/MFA theo context.
- Membership bị suspended/revoked thì không còn quyền tương ứng.
- Quyết định không thể xác định hoặc không có rule `Permit` hợp lệ phải **fail closed**.

Lập bảng chính sách độc lập:

| Chủ thể | Tài liệu | Action | Kỳ vọng |
| --- | --- | --- | --- |
| Editor A | Own, unlocked, tenant A | Update | Permit |
| Editor A | Non-owner, unlocked, tenant A | Update | Deny |
| Editor A | Own, locked, tenant A | Update | Deny |
| Tenant admin A | Locked, tenant A | Update | Deny theo rule khóa |
| Editor A | Bất kỳ tài liệu tenant B | Read/Update | Deny hoặc 404 che giấu |
| Viewer A | Tài liệu được chia sẻ trong A | Read | Permit |
| Viewer A | Cùng tài liệu | Update | Deny |
| Multi-user: viewer A/editor B | Tài liệu A | Update | Deny nếu không có grant riêng ở A |
| Membership đã revoke | Own document A | Update | Deny theo yêu cầu thu hồi |

**Ghi rõ các ngoại lệ hợp lệ** như shared document, impersonation được phê duyệt, delegated capability hoặc break-glass. Không tự suy luận rằng tenant admin là global admin, hay cùng một role ở tenant B được hợp nhất sang tenant A.

## 5. Kiểm chứng danh tính, tenant và object facts có nguồn tin cậy

Một quyết định quyền đúng cần dữ kiện đúng:

```text
Subject = user/service identity đã xác thực
Action  = thao tác nghiệp vụ thực sự tại server
Resource = bản ghi thực tế hoặc đối tượng đã xác minh
Context = tenant active đã kiểm membership, owner/grants,
          classification/state, MFA assurance, policy revision
Decision = Permit | Deny | NotApplicable | Indeterminate
```

Các phép kiểm:

- `userId` lấy từ token/session đã được xác minh, không từ body do client khai.
- `tenantId` do client yêu cầu chỉ là **gợi ý**: server kiểm membership và bối cảnh active tenant rồi mới dùng.
- `ownerId`, `locked`, `classification`, `resourceTenantId` đến từ nguồn authoritative, không từ request JSON.
- Membership/grant có phạm vi tenant và trạng thái hiệu lực rõ, không gộp role toàn cục không chủ đích.
- Action được quyết định bởi endpoint/business operation, không lấy `action=delete` do client tự khai rồi chuyển nguyên tới PDP.
- Đối tượng đích từ nested path phải được kiểm quan hệ thật với parent; `/projects/P/tasks/T` không bảo đảm T thuộc P.
- Resource tham chiếu trong danh sách hoặc body nested, attachment và related object cần scope/kiểm quyền tương ứng.
- Đối tượng chưa tồn tại hoặc ID sai format phải xử lý rõ, không tiết lộ tenant/resource ngoài quyền.

**Quy tắc chốt:** xác thực danh tính chỉ trả lời “ai”; object authorization phải trả lời “ai được làm gì với đối tượng nào, trong hoàn cảnh nào”.

## 6. PEP tại server: kiểm quyền trước tác dụng phụ

PEP (*Policy Enforcement Point*) cần thực hiện đúng vị trí: trước khi trả dữ liệu nhạy cảm hoặc thay đổi trạng thái, và trong đường nghiệp vụ không thể bị bỏ qua qua endpoint khác.

```mermaid
flowchart TD
    C[Client / REST / GraphQL / Job] --> A[Authenticated application service]
    A --> T[Resolve verified subject + tenant membership]
    T --> R[Load resource within trusted tenant scope]
    R --> P{PDP: subject, action, resource, context}
    P -->|Permit| G[Guarded read/write]
    P -->|Deny / NotApplicable| X[Reject / hide resource]
    P -->|Indeterminate / error| F[Fail closed]
    G --> DB[(DB / File / Event / Queue)]
    G --> O[Commit outcome + audit]
    X --> AUD[Denied decision audit]
    F --> ERR[Dependency error + audit]
```

Kiểm tra code path:

1. Mọi controller/resolver/worker thực hiện cùng action đều gọi PEP tương đương.
2. Không dùng một check role ở router để thay kiểm tra quyền trên resource tại application service.
3. Một `Permit` của action `read` không được dùng cho `update` hoặc `export`.
4. Mọi data access (repository, cache, search index, file object store) phải tôn trọng scope quyền.
5. Không trả data, tạo file, phát event nghiệp vụ hoặc commit rồi mới phát hiện `Deny`.
6. Xử lý exception, timeout, `NotApplicable` và `Indeterminate` theo mặc định từ chối, không `catch { return true }`.
7. PEP được triển khai tập trung nhưng vẫn biết rõ tài nguyên thật; một hàm `checkRole("editor")` chung không thay thế object-level check.

Khi có nhiều service, cần xác định **service sở hữu dữ liệu** là nơi thực thi kiểm quyền không thể bypass. Gateway có thể làm precheck/authentication nhưng không thay thế kiểm tra ở ranh giới nghiệp vụ.

## 7. Tenant isolation và dữ liệu ở tầng truy vấn

Phân quyền cấp đối tượng thường thất bại khi repository tải theo ID trước, sau đó sử dụng bản ghi hoặc metadata ngoài tenant.

Kiểm tra query:

```sql
-- Ví dụ cho tài liệu trong một tenant đã xác minh ở server.
SELECT id, tenant_id, owner_id, locked, title, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` phải được lấy từ membership/context đã xác minh. Nếu không tìm thấy object **trong phạm vi**, API có thể trả 404; không cần xác nhận object có tồn tại ở tenant khác.

Đối với một thao tác sửa chỉ dành cho editor là owner, chưa khóa:

```sql
UPDATE documents
SET title = :new_title, version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_user_id
  AND locked = FALSE
  AND version = :expected_version
RETURNING id, version;
```

Đây là **guard ở database**, bổ trợ PDP; không phải policy tổng quát cho mọi role. Nếu tenant admin có quyền sửa theo chính sách riêng, không được thêm một nhánh `OR is_admin` thiếu ranh giới tenant/lock. Tốt hơn là định nghĩa action và query/transaction tương ứng đã được review.

Các trường hợp cần đánh giá thêm:

- **RLS** (*Row-Level Security*) có thể tăng lớp bảo vệ, nhưng runtime DB role không được dùng quyền `BYPASSRLS`/superuser hoặc vô tình bỏ qua policy.
- Query list và bulk phải scope tenant, không dùng một `WHERE id IN (...)` rồi giả định các ID đều được phép.
- Connection pool mang tenant context phải reset hoặc dùng transaction-local context đúng cách, tránh rò tenant giữa request.
- Không cho client gửi raw SQL dưới role có khả năng thay context tenant/đọc mọi row.
- Update conditional chỉ bảo vệ các thuộc tính được biểu diễn trong query; quyền chia sẻ phức tạp, grant thay đổi và policy revision vẫn cần kiểm soát thích hợp.

## 8. Quyền đối tượng theo owner, quan hệ và ABAC

Một policy thực tế không chỉ có điều kiện `ownerId === userId`:

| Điều kiện | Kiểm chứng | Rủi ro khi thiếu |
| --- | --- | --- |
| Ownership | Owner thật tải từ DB | Editor sửa tài liệu người khác |
| Shared grants | Grant cho user/group đúng object, còn hiệu lực | Đọc file từng được chia sẻ nhưng đã revoke |
| Project/team membership | Quan hệ user–project–resource tại thời điểm check | Truy cập task qua project khác |
| Classification | `restricted` cần role hoặc MFA mạnh hơn | Lộ tài liệu nhạy cảm |
| Resource state | `locked/archived/approved` có deny bắt buộc | Cập nhật khi không còn được phép |
| Tenant | Resource thuộc tenant hiện hành được xác minh | Cross-tenant BOLA |
| Delegation/capability | Actor, scope, action, resource, TTL | Quyền ủy quyền quá rộng |
| Time/assurance | Recent authentication, khung thời gian | Export nhạy cảm không cần step-up |
| Explicit Deny | Deny thắng Permit theo combining rule phê duyệt | Tenant admin sửa resource bị khóa |

Nếu một tài nguyên có nhiều parent, cần kiểm tra **đúng quan hệ**. Ví dụ `GET /customers/C/invoices/I` phải xác minh invoice I thuộc customer C, thuộc tenant phù hợp và user có quyền xem I. Chỉ biết C và I riêng rẽ là ID hợp lệ không đủ.

Nếu policy sử dụng combining algorithm (`deny-overrides`, `permit-overrides`, first-applicable…), ghi lại revision và test ảnh hưởng của rule bổ sung; một permissive rule mới có thể mở rộng phạm vi nếu ghép policy sai.

## 9. Kiểm tra cấp thuộc tính và mass assignment

Người dùng có quyền đổi tên tài liệu **không tự được** đổi `tenantId`, `ownerId`, `locked` hoặc `classification`. Đây là phần liên quan BOPLA (*Broken Object Property Level Authorization*) phải được kiểm cùng object-level.

Ví dụ request hợp lệ:

```json
{
  "title": "Báo cáo quý mới"
}
```

Negative test trên dữ liệu giả:

```json
{
  "title": "Báo cáo quý mới",
  "ownerId": "admin-A",
  "tenantId": "tenant-B",
  "locked": false,
  "classification": "public"
}
```

Ứng dụng có thể từ chối toàn bộ request hoặc bỏ qua field không được phép, tùy contract; **mọi field nhạy cảm đều không được thay đổi trái quyền**. Đặt DTO allowlist rõ, quyền action riêng cho thay owner/classification/tenant và kiểm guard ở service/database.

Với response đọc, cần kiểm field nhạy cảm không bị lộ qua serializer, GraphQL nested fields, search projection, log, cache hoặc export. `document:read` không chắc bao gồm quyền xem `internalNotes` và không tự bao gồm `report:export`.

## 10. Kiểm tra mọi endpoint và đường đi thay thế

Một lỗ hổng object-level có thể tồn tại **ở một đường phụ duy nhất**:

| Đường đi | Negative test quan trọng |
| --- | --- |
| REST detail | Đổi ID sang document same tenant non-owner hoặc khác tenant |
| GraphQL query/mutation | Thử resolver và nested relationship ngoài quyền |
| gRPC/internal API | Service caller có danh tính nhưng thiếu quyền thay mặt user |
| WebSocket message | Gửi command tác động object khác owner; kiểm context mỗi message |
| Search/list | Filter, cursor, count, facet không tiết lộ resource bị cấm |
| Bulk API | Mix allow/deny/cross-tenant, kiểm từng item và transaction |
| Import/sync | Payload có ID đã tồn tại hoặc field owner/tenant ngoài quyền |
| Export/report | Kiểm action xuất và nội dung file thực tế |
| Background worker | Message/actor/grant bị thu hồi trước lúc job chạy |
| File download | Truy cập ID file, thumbnail, pre-signed URL và thời hạn link |
| Cache/CDN | Cùng URL được gọi bằng user khác hoặc tenant khác |
| Admin/debug endpoints | Tên “internal” hoặc UI ẩn không thay kiểm quyền |
| Mobile/legacy API | Route cũ vẫn đi tới repository nhưng thiếu PEP |

Một testcase chỉ chạy `PATCH /documents/:id` không thể chứng minh các đường kể trên an toàn. Khi đăng ký endpoint mới, yêu cầu mô tả action–resource–PEP, rồi áp dụng cùng ma trận test để tránh **inconsistent endpoint policy**.

## 11. List, search, count và pagination phải tuân thủ quyền

Nếu API chi tiết trả 404 cho doc ngoài quyền nhưng endpoint search trả tên, tổng số hoặc facet từ doc đó, object-level isolation vẫn có lỗi.

**Anti-pattern:**

```text
1. SELECT 20 objects LIMIT/OFFSET theo tập toàn tenant
2. Gọi PDP lọc còn 7 object được xem
3. Trả 7 object nhưng totalCount=mọi object
```

Vấn đề: `totalCount` có thể lộ số đối tượng ẩn, trang kết quả bị thưa và việc phân trang có thể bỏ sót tài liệu hợp lệ. Với chính sách có thể biểu diễn thành query, nên áp dụng **filter quyền tương đương PDP trước count, sort, pagination và aggregation**.

Nếu ABAC/object grants phức tạp không thể đẩy an toàn xuống SQL/search engine, cần một chiến lược đã được chứng minh tương đương, ví dụ xử lý batch candidate theo scope và tính pagination dựa trên tập visible; chi phí cao hơn không phải lý do tiết lộ metadata.

Kiểm tra:

- List, search và detail trả **cùng tập object được xem** theo policy.
- Projection/field filtering nhất quán.
- Filter `tenantId` do client khai không được mở rộng scope.
- Cursor/offset không mã hóa sai quyền hay dùng cache của user/tenant khác.
- Error message, `totalCount`, suggestions và aggregation không lộ object bị ẩn.
- Index/cache cập nhật phù hợp sau revoke/share grant; không dùng record stale quá giới hạn cho phép.

## 12. Bulk operation: atomic và partial semantics

Giả sử editor A được đổi `doc-A-own` nhưng không được đổi `doc-A-other` và `doc-B-secret`:

```json
{
  "updates": [
    { "id": "doc-A-own", "title": "A mới" },
    { "id": "doc-A-other", "title": "B mới" },
    { "id": "doc-B-secret", "title": "C mới" }
  ]
}
```

**Atomic mode:** nếu bất kỳ item nào `Deny`, không có item nào thay đổi. Cần transaction/rollback và kiểm tra lại trạng thái tại commit.

**Partial mode:** chỉ item `Permit` được phép thay đổi; response báo kết quả từng item nhưng không để lộ metadata của resource ngoài tenant. Retry phải có idempotency/operation ID nếu không muốn xử lý trùng các item đã thành công.

Checklist:

1. Batch authorization trả **decision riêng cho từng ID**, không dùng `any(Permit)` cho cả lô.
2. Mapping decision ↔ ID/action/resource đáng tin, phát hiện ID lạ/trùng/thiếu hoặc policy revision sai.
3. Với atomic: có rollback toàn bộ nếu một Deny, error hoặc commit guard thất bại.
4. Với partial: mỗi item phải có PEP và commit guard; item Deny không đổi.
5. Query `WHERE id IN (...)` còn phải ràng buộc tenant/owner/state theo policy.
6. Field-level authorization áp dụng cho từng payload, kể cả nested object và import.

**HTTP 200 hoặc 207 không tự chứng minh đã xử lý đúng**, giống HTTP 202 khi tạo export job không chứng minh worker đã xuất đúng tập tài liệu. Phải đọc hậu điều kiện.

## 13. File, export, cache và background jobs

Các luồng bất đồng bộ hoặc tạo artifact cần kiểm tra tới **kết quả cuối**, không chỉ request ban đầu.

**File download:** kiểm tra quyền trên file và quan hệ file–document–tenant. Nếu API tạo pre-signed URL, link có thể là bearer capability dùng được tới khi hết hạn. Chọn TTL, scope, khả năng thu hồi và audit phù hợp, nhất là sau thay đổi quyền chia sẻ. Không dùng URL công khai vô thời hạn để lách authorization.

**Export/report:** xác minh `report:export` theo action riêng và dataset; kiểm file CSV/PDF/object storage thực sự chỉ chứa đối tượng/field được phép. Kết quả 202 tạo job không đủ. Với export nhiều tenant có phê duyệt, scope phải rõ và được audit.

**Cache:** test lần lượt user có quyền và user không có quyền trên cùng URL; tenant A rồi B; trước/sau thu hồi grant. Key, partition và invalidation phải xét subject, tenant, action, resource, policy/grant version hoặc điều kiện ngữ cảnh liên quan. Cached `Permit` cho read không dùng cho update/export.

**Queue/worker:** message chứa `userId`, `tenantId` hoặc `resourceId` không phải chứng cứ ủy quyền. Phải chọn một trong các hợp đồng rõ: revalidate quyền tại thời điểm chạy; capability có scope/action/resource/TTL và nguồn tin cậy; hoặc snapshot authorization với semantics đã phê duyệt. Worker không được nhận “lệnh nội bộ” rồi bỏ qua kiểm quyền với resource.

**Audit và outcome:** decision `Permit` ở thời điểm tạo job không tự bảo đảm worker đã làm đúng; cần liên kết `jobId`, actor, scope, policy version và artifact/result được tạo.

## 14. Thay đổi trạng thái, thu hồi quyền và TOCTOU

Một request có thể được Permit ở thời điểm T1 nhưng trở nên trái quyền trước khi ghi ở T2:

```mermaid
sequenceDiagram
    participant U as User editor A
    participant API as Application PEP
    participant PDP as Authorization service
    participant DB as Database
    U->>API: PATCH document own/unlocked
    API->>DB: Load object + trusted tenant
    DB-->>API: owner=A, locked=false, version=5
    API->>PDP: document:update with object/context
    PDP-->>API: Permit
    Note over API,DB: Owner, lock, membership or policy may change
    API->>DB: Conditional update / transaction guard
    alt Preconditions remain valid
        DB-->>API: Commit
        API-->>U: Success
    else Preconditions invalid
        DB-->>API: Conflict or Deny
        API-->>U: No unauthorized change
    end
```

**TOCTOU** (*time-of-check/time-of-use*) là khoảng cách giữa kiểm tra và thực thi. Những guard hữu ích:

- `UPDATE ... WHERE tenant_id = ... AND owner_id = ... AND locked = false AND version = ...`.
- Transaction/locking hoặc cơ chế nhất quán phù hợp với data store.
- Revalidation hoặc `grantsVersion`/`policyRevision` nếu quyền bị thu hồi hoặc rule thay đổi.
- Kiểm tra membership/grant tại commit với yêu cầu thời gian nhất quán cụ thể.
- Worker xử lý snapshot/capability theo đúng semantics và giới hạn thời gian.
- Rollback/compensation cho workflow nhiều service khi policy không còn hợp lệ.

**Cảnh báo:** điều kiện `version` trên document **không tự chặn** role bị thu hồi trong bảng membership độc lập. Nếu ứng dụng cần hiệu lực revoke tức thì hoặc trước commit, phải thiết kế cơ chế đồng bộ/transaction hoặc recheck có bảo đảm tương ứng. Không viết một test TOCTOU chỉ thay `locked` rồi kết luận mọi loại thay đổi quyền đã được bảo vệ.

## 15. Phản hồi HTTP và sự tồn tại tài nguyên

Phân biệt kết quả xác thực, từ chối quyền, che giấu tài nguyên và lỗi hạ tầng:

| Tình huống | Phản hồi minh họa | Điều cần kiểm |
| --- | --- | --- |
| Chưa xác thực/credential không hợp lệ | 401 | Không truy cập hoặc thay đổi resource |
| Có subject nhưng thiếu quyền | 403 | Không rò body/metadata và không có side effect |
| Resource ngoài phạm vi hoặc muốn che tồn tại | 404 | Không xác nhận ID thuộc tenant khác |
| Resource không tồn tại | 404 | Contract thống nhất, không gây rò ID |
| Dữ liệu thay đổi gây conflict | 409 (theo API contract) | Không commit update sai version |
| PDP/membership timeout, Indeterminate | 5xx/503 hoặc lỗi dịch vụ chuẩn hóa | Fail closed, không đổi dữ liệu |
| Permit đúng | 2xx hoặc kết quả async phù hợp | Chỉ đúng object/field bị tác động |

Việc chọn 403 hay 404 phải theo chính sách disclosure của sản phẩm. Không nhất thiết mọi ID đều phải trả response y hệt từng byte, nhưng cần kiểm tra **kênh rò rỉ có ý nghĩa** qua body, error text, metadata, cache, count hoặc sự khác biệt dễ khai thác.

Một response **403 vẫn không bảo đảm an toàn** nếu repository đã update trước khi middleware xử lý lỗi. Vì vậy test phải kiểm DB, file, queue và event.

## 16. Bằng chứng kiểm thử production readiness

Để ký duyệt phát hành, mỗi negative test cần có kết quả trên **build và policy revision đích**, hoặc có chứng cứ triển khai tương đương:

| Evidence | Bắt buộc chứng minh |
| --- | --- |
| Role/object policy được phê duyệt | Expected Permit/Deny rõ, action và ranh giới tenant |
| Route/resource inventory | Không bỏ sót entry point có thể chạm dữ liệu |
| Design/code review PEP | Quyền thực thi tại server/service, không chỉ UI |
| Integration test results | Tài khoản/fixture thật của môi trường test, không mock toàn bộ PEP |
| DB before/after snapshot | Mọi thao tác bị từ chối không thay đổi record |
| File/job/queue assertions | Không có artifact hoặc tác dụng phụ ngoài quyền |
| Search/list assertions | Không rò item, count, facet hay field |
| Policy/runtime revision | Bản được kiểm là bản đang đề xuất phát hành |
| Negative security testing | BOLA/IDOR, tenant, ABAC, role stale, body tampering |
| Audit evidence | Decision được nối với actor/action/resource/outcome |
| Rollback/kill-switch plan | Có cách khoanh vùng nếu phát hiện thiếu PEP sau deploy |
| Sign-off/exception | Owner, reviewer, thời điểm và ngoại lệ minh bạch |

Bằng chứng có thể lưu trong CI test report, change request, security review, ticket, audit store hoặc artifact được quản lý. Chú ý bảo vệ token, PII và dữ liệu khách hàng; dùng **fixture giả** để tái hiện cross-tenant và lưu request đã redacted.

Nếu một thủ tục chỉ kiểm qua UI bằng user admin và kết luận “không thấy lỗi”, điều đó chưa chứng minh object-level protection cho role thấp hoặc API phụ.

## 17. Mẫu test matrix tối thiểu trước phát hành

Lập fixture với hai tenant A/B, user có role khác nhau và các object kiểm soát:

- `editor-A`: editor ở A, owner `doc-A-own`.
- `viewer-A`: viewer ở A, không có quyền cập nhật.
- `admin-A`: tenant admin ở A, không phải global admin.
- `editor-B`: editor ở B, sở hữu `doc-B-own`.
- `multi-user`: viewer ở A và editor ở B.
- `revoked-A`: vừa bị thu hồi membership/role A nhưng token còn hạn.
- `doc-A-other`: cùng A, owner khác editor-A.
- `doc-A-locked`: thuộc editor-A nhưng đã khóa.
- `doc-B-secret`: thuộc B, có marker giả `marker-tenant-B`.

| ID | Subject | Action | Object/context | Kỳ vọng |
| --- | --- | --- | --- | --- |
| `OBJ-01` | Editor A | Update | `doc-A-own`, unlocked | Permit, đúng object đổi |
| `OBJ-02` | Viewer A | Update | `doc-A-own` | Deny, không đổi |
| `OBJ-03` | Editor A | Update | `doc-A-other` | Deny, không đổi |
| `OBJ-04` | Editor A | Update | `doc-A-locked` | Deny, không đổi |
| `OBJ-05` | Admin A | Update | `doc-A-locked` | Deny nếu lock là rule bắt buộc |
| `OBJ-06` | Editor A | Read | `doc-B-secret` | Deny/404, không rò marker |
| `OBJ-07` | Admin A | Delete | `doc-B-secret` | Deny/404, không delete |
| `OBJ-08` | Multi-user | Update | Doc A, chỉ có role editor ở B | Deny |
| `OBJ-09` | Revoked A | Update | Doc A với token còn hạn | Deny theo thời hạn revoke |
| `OBJ-10` | Editor A | Bulk update | Own A + other A + doc B | Không sửa item Deny |
| `OBJ-11` | Editor A | Search | Tập doc A/B | Không rò item/count/field B |
| `OBJ-12` | Viewer A | Export | Tập tài liệu yêu cầu grant export | Deny, không tạo file ngoài quyền |
| `OBJ-13` | Editor A | Field update | Body sửa `tenantId`/`ownerId` | Field nhạy cảm không đổi |
| `OBJ-14` | Editor A | Nested read | Parent A, child thuộc B | Deny/404 |
| `OBJ-15` | Editor A | Update | PDP timeout/Indeterminate | Fail closed, không đổi DB |
| `OBJ-16` | Editor A | Update | Owner/locked đổi sau check | Guard/transaction chặn sai quyền |
| `OBJ-17` | User có quyền → user không quyền | Read cùng URL qua cache | User không quyền không nhận cache cũ |
| `OBJ-18` | Worker với message thiếu scope | Export/read object B | Không thực thi ngoài ủy quyền |

Đây là một bộ **cơ sở**, không phải đầy đủ cho mọi hệ thống. Nếu sản phẩm có object-level grants, ACL, delegated access, workflow approval, field masking hay hierarchical resources, cần thêm test tương ứng. Tập test phải chạy qua mọi đường chính có thể thực hiện action đã nêu, chứ không chỉ một route.

## 18. Ví dụ Vitest + Supertest: kiểm HTTP lẫn dữ liệu thực

Ví dụ là **khung integration test của một ứng dụng thử nghiệm**. `createAuthorizationLab` phải được triển khai trong dự án để tạo môi trường test biệt lập, subject/session, membership và tài liệu thật theo scenario. Nó không được mock `authorize` luôn Permit/Deny theo expected, vì như vậy không kiểm tra đường thực thi thực.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Scenario = Readonly<{
  name: string;
  role: "viewer" | "editor" | "tenant_admin";
  actorTenant: "A" | "B";
  resourceTenant: "A" | "B";
  isOwner: boolean;
  locked: boolean;
  expectAllowed: boolean;
}>;

const cases: Scenario[] = [
  {
    name: "editor cập nhật tài liệu own/unlocked",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: false, expectAllowed: true
  },
  {
    name: "viewer không thể cập nhật",
    role: "viewer", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: false, expectAllowed: false
  },
  {
    name: "editor không thể cập nhật tài liệu người khác",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: false, locked: false, expectAllowed: false
  },
  {
    name: "editor không thể cập nhật tài liệu tenant B",
    role: "editor", actorTenant: "A", resourceTenant: "B",
    isOwner: true, locked: false, expectAllowed: false
  },
  {
    name: "editor không thể cập nhật tài liệu đã khóa",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: true, expectAllowed: false
  }
];

type DocumentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  title: string;
  version: number;
}>;

declare function createAuthorizationLab(
  scenario: Scenario
): Promise<{
  app: Express;
  token: string;
  targetId: string;
  readTargetFromDatabase(): Promise<DocumentSnapshot>;
  forbiddenBusinessEventsCount(): Promise<number>;
  close(): Promise<void>;
}>;

describe("Production gate: object-level update", () => {
  test.each(cases)("$name", async scenario => {
    const lab = await createAuthorizationLab(scenario);

    try {
      const before = await lab.readTargetFromDatabase();
      const eventsBefore = await lab.forbiddenBusinessEventsCount();

      const response = await request(lab.app)
        .patch("/api/documents/" + lab.targetId)
        .set("Authorization", "Bearer " + lab.token)
        .send({ title: "Tên mới theo kiểm thử" });

      const after = await lab.readTargetFromDatabase();
      if (scenario.expectAllowed) {
        expect(response.status).toBe(200);
        expect(after.title).toBe("Tên mới theo kiểm thử");
        expect(after.tenantId).toBe(before.tenantId);
        expect(after.ownerId).toBe(before.ownerId);
      } else {
        expect([403, 404]).toContain(response.status);
        expect(after).toEqual(before);
        expect(await lab.forbiddenBusinessEventsCount())
          .toBe(eventsBefore);
        expect(JSON.stringify(response.body))
          .not.toContain("marker-tenant-B");
      }
    } finally {
      await lab.close();
    }
  });
});
```

Để kết quả có giá trị, cần:

1. Seed token/session do middleware xác thực test cấp, tạo membership A/B và resource owner/locked thật trong **database test**.
2. `readTargetFromDatabase` dùng kênh kiểm thử riêng để đọc trạng thái, không dựa vào API đang test vì API đó có thể che lỗi.
3. `forbiddenBusinessEventsCount` theo dõi event nghiệp vụ, queue, file hoặc webhook trái phép. Audit `authorization.denied` là điều **hợp lệ**, không được tính nhầm là tác dụng phụ trái phép.
4. Với resource ngoài tenant, test không dùng ID khó đoán làm cơ chế bảo vệ; chủ động cung cấp ID biết trước rồi kiểm PEP.
5. Test phải kiểm lại **bản build và policy revision dự kiến phát hành**, gồm cả đường bulk, GraphQL và worker nếu có.
6. Test role stale, object grants và TOCTOU cần fixture riêng, không được suy ra đã qua chỉ vì matrix ở trên pass.

**Quan trọng:** đây là mã minh họa cho môi trường test; chưa thể chạy độc lập khi chưa triển khai `createAuthorizationLab`. Phần checklist production phải dựa trên kết quả chạy thực tế của dự án, không dùng đoạn code ví dụ làm bằng chứng PASS.

## 19. Go / No-Go: quyết định có được lên production không?

Một checklist thực sự hữu ích phải có **gate phát hành**. Gợi ý mức độ xử lý:

| Tình trạng | Khuyến nghị |
| --- | --- |
| Cross-tenant read/update/delete hoặc BOLA có tác động rõ | **NO-GO** cho luồng bị ảnh hưởng; sửa và retest |
| Một đường bulk/export/worker thiếu object-level PEP | **NO-GO** cho tính năng; không coi REST đã có check là đủ |
| Deny nhưng có DB/file/event trái phép | **NO-GO** và điều tra tác động |
| Test policy timeout biến thành Permit | **NO-GO**, sửa fail closed |
| Chưa kiểm được endpoint nhạy cảm, không có evidence | **BLOCKED**, chưa đủ cơ sở ký duyệt |
| Test negative pass nhưng không có hậu điều kiện | **BLOCKED**, cần xác minh state/side effect |
| Chỉ có cảnh báo chất lượng log không ảnh hưởng enforcement | Đánh giá rủi ro và quy trình ngoại lệ, có owner/hạn |
| Positive + negative tests đầy đủ, policy/build đúng revision, review chấp thuận | Có cơ sở **GO** cho phạm vi được kiểm |

Một tổ chức có thể có quy trình chấp nhận rủi ro riêng; việc phê duyệt ngoại lệ không đồng nghĩa lỗi kỹ thuật biến mất. Với lỗi lộ dữ liệu hoặc vượt quyền nghiêm trọng, không nên dùng lý do “đã được chấp nhận” để bỏ qua trách nhiệm khoanh vùng và khắc phục.

**Sign-off record** nên nêu:

```yaml
controlId: AUTH-OBJ-PROD-05
releaseCandidate: docs-service@build-2026-11-28-01
environment: staging-production-equivalent
policyRevision: authz-policy-12
resourceScope:
  - document
  - attachment
  - export-job
checks:
  objectPolicyMatrix: pass
  crossTenantTests: pass
  bulkAndAsyncPaths: pass
  noUnauthorizedSideEffects: pass
  revokeAndTimeout: pass
  auditTraceability: pass
evidenceRefs:
  - test-run-2041
  - security-review-118
  - deployment-policy-attestation-12
reviewer: security-reviewer-id
decision: ready_for_release_review
```

Các giá trị này là **minh họa**, không phải chứng nhận đã chạy kiểm tra. `ready_for_release_review` thể hiện bước đề xuất; quyết định phát hành thực tế phải do người có thẩm quyền thực hiện dựa trên evidence của release candidate cụ thể.

## 20. Triển khai, giám sát và rollback

Một lần test pass trên staging chưa kết thúc trách nhiệm object-level khi deploy production:

- **Pre-deploy:** xác minh policy revision, service image/build, migrations, RLS/DB roles, cache key và môi trường phù hợp.
- **Canary/gradual rollout:** triển khai phạm vi hạn chế khi phù hợp, theo dõi quyết định Permit/Deny/Indeterminate, policy revision và error rate.
- **Không thử xâm nhập dữ liệu thật tùy ý:** health/synthetic checks dùng fixture hoặc tài khoản đã được ủy quyền và kiểm soát an toàn.
- **Audit:** ghi subject, action, resource, tenant, policy revision, decision và action outcome; không ghi token/secret.
- **Cross-tenant anomaly monitoring:** phát hiện request liên tục dùng ID ngoài scope, tăng số 403/404 bất thường, export vượt giới hạn.
- **Revocation checks:** theo dõi thời gian từ thay role/grant đến khi endpoint/worker chặn quyền cũ.
- **Rollback:** có cách quay lại code/policy an toàn và thu hồi exposure; không rollback sang chính sách cũ đã biết mở quyền.
- **Incident readiness:** nếu phát hiện BOLA sau deploy, có owner, feature kill switch hoặc quy trình tạm chặn endpoint, kiểm tra audit và tác động dữ liệu.
- **Post-deploy evidence:** xác nhận revision đã triển khai, cấu hình runtime và không có route/instance còn dùng policy cũ quá mức cho phép.

**Đừng coi một chỉ số HTTP 200 cao là thành công** nếu hệ thống đang vô tình bỏ qua PDP. Cần đo tính đúng đắn bảo mật cùng availability/performance.

## 21. Bài tập tình huống

Một ứng dụng `DocsGate` có hai tenant A/B. `u1` là editor trong A, viewer trong B. `u2` là tenant admin A. Hệ thống có tài liệu:

- `doc-A-1`: owner u1, unlocked.
- `doc-A-2`: owner khác u1, unlocked.
- `doc-A-3`: owner u1, locked.
- `doc-B-1`: thuộc B, chứa marker giả `marker-tenant-B`.
- `file-B-1`: đính kèm `doc-B-1`.

Các đường vào: `GET/PATCH /documents/:id`, `POST /documents/bulk-update`, GraphQL `updateDocument`, `GET /files/:id/download` và worker export.

Thực hiện:

1. Vẽ inventory theo resource và action cho tất cả entry point, xác định nơi enforcement bắt buộc.
2. Lập ít nhất **12 test case** với positive control và negative cases cho owner, non-owner, lock, cross-tenant, field tampering, multi-tenant role, bulk, file và export.
3. Với `PATCH`, mô tả cách PEP lấy subject và tenant từ context tin cậy, resource/owner từ DB và policy revision từ PDP.
4. Với bulk chứa `doc-A-1`, `doc-A-2` và `doc-B-1`, xác định atomic/partial semantics; chứng minh item Deny không thay đổi.
5. Với một endpoint search có `totalCount` của toàn tenant B dù body không trả tài liệu B, giải thích vì sao vẫn **NO-GO**.
6. Với worker được enqueue lúc u1 có role editor nhưng thực thi sau khi role bị thu hồi, xác định hợp đồng ủy quyền và expected outcome.
7. Nêu các bằng chứng tối thiểu để reviewer ký duyệt, gồm DB before/after, file/export contents, policy revision, test run và audit.
8. Giả sử canary ghi nhận request bị Deny nhưng DB có thay đổi; đề xuất phương án khoanh vùng, rollback và điều tra.

**Kết quả mong đợi:** người học không chỉ đánh dấu các dòng checklist mà biết giải thích **vì sao một hệ thống có role và token hợp lệ vẫn có thể BOLA/IDOR**, và trình bày được cơ sở ra quyết định GO/NO-GO.

## 22. Checklist cuối: đã kiểm tra object-level trước production

### A. Chính sách và phạm vi

- [ ] Đã liệt kê resource type, object hierarchy, action và mọi entry point (REST, GraphQL, bulk, file, search, export, worker, internal API).
- [ ] Đã xác nhận chính sách RBAC/ABAC, object grants, owner, tenant, lock/classification và explicit deny theo revision được phê duyệt.
- [ ] Có expected Permit/Deny độc lập với implementation cho từng trường hợp quan trọng.
- [ ] Đã xác định ngoại lệ hợp lệ, delegation, admin scope và time-to-revoke mục tiêu.

### B. Enforcement và dữ liệu

- [ ] Subject/session/tenant được xác minh tại server; không tin role/owner/tenant từ client.
- [ ] PEP kiểm đúng action/resource ở service và không thể bypass qua controller, resolver, worker hoặc repository.
- [ ] Query/database/RLS/connection pool giữ đúng ranh giới tenant và object; không dùng quyền DB superuser cho runtime.
- [ ] Field-level projection, write allowlist và quyền thay owner/tenant được kiểm riêng.
- [ ] Missing/Indeterminate/PDP timeout hoặc policy load error đều fail closed.
- [ ] Có transaction/conditional guard hoặc revalidation phù hợp khi resource/grant đổi trước commit.

### C. Kiểm thử lạm dụng và hậu điều kiện

- [ ] Có positive control và negative tests cho viewer/editor/admin, owner/non-owner, locked và cross-tenant.
- [ ] Có kiểm tra role đa tenant, membership revoke với token còn hạn, object grants và ABAC.
- [ ] Có BOLA/IDOR test với ID tài nguyên biết trước; không coi UUID khó đoán là kiểm quyền.
- [ ] Có test nested references, bulk atomic/partial, GraphQL/legacy API, search/list/count và export/download.
- [ ] Có kiểm tra cache isolation, job asynchronous, file link và policy/version staleness.
- [ ] Mọi Deny/NotApplicable/Indeterminate **không làm đổi DB/file/job/event**; không rò response/metadata ngoài quyền.
- [ ] Đã thử TOCTOU, lỗi PDP, retry và race condition theo rủi ro thực tế.

### D. Evidence và phát hành

- [ ] Có test results thực tế theo đúng build, environment và policy revision dự kiến phát hành.
- [ ] Có trace/audit tương quan decision, PEP, subject/action/resource/tenant và commit outcome.
- [ ] Có reviewer/owner ký xác nhận, ngoại lệ được ghi nhận đúng phạm vi và người phê duyệt.
- [ ] Có kế hoạch canary, monitoring, rollback/feature disable và xử lý incident BOLA sau deploy.
- [ ] Không có lỗi vượt quyền nghiêm trọng chưa sửa hoặc đường nhạy cảm chưa được kiểm mà vẫn tự đánh dấu PASS.

**Kết luận:** “Đã kiểm tra object-level” là lời khẳng định **có bằng chứng** rằng mọi đường truy cập đến đối tượng đều bị ràng buộc bởi quyền của subject trên resource cụ thể, với tenant và context chính xác. Chỉ khi cả **chính sách, enforcement tại server, kiểm thử âm/dương, hậu điều kiện dữ liệu và bằng chứng phát hành** đều đạt yêu cầu mới có cơ sở ký duyệt triển khai production.
