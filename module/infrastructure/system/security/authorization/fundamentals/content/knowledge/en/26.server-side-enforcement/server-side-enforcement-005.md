# Enforce tại data layer — Thực thi phân quyền ngay tại tầng dữ liệu

> **Chương:** Server-side enforcement  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Không dừng ở việc kiểm quyền tại controller. Phải bảo đảm **mọi thao tác đọc, ghi, cập nhật, xóa, tổng hợp và xuất dữ liệu** được ràng buộc theo **subject – action – resource – context** khi truy vấn hoặc thay đổi dữ liệu thực tế.

Một ứng dụng SaaS có hai tenant: `t1` và `t2`. Người dùng `u17` có quyền đọc các tài liệu được chia sẻ trong `t1`. Controller được viết:

~~~ts
// SAI: controller chỉ kiểm đã đăng nhập.
app.get("/documents/:id", requireLogin, async (req, res) => {
  const doc = await documentRepo.findById(req.params.id);
  res.json(doc);
});
~~~

Nếu biết ID `doc44` của tenant `t2`, `u17` có thể gửi `GET /documents/doc44`. Query `findById` chưa ràng buộc tenant, membership, quyền đọc đối tượng và trạng thái tài liệu, nên database có thể trả chính bản ghi không thuộc phạm vi của `u17`. Đây là dạng điển hình của **Broken Object Level Authorization (BOLA/IDOR)**.

Một sửa lỗi bề mặt như ẩn nút truy cập trong giao diện không giải quyết vấn đề. Thậm chí controller có gọi `canReadDocument()` trước khi query, một đường khác như GraphQL resolver, batch export, queue worker, report job hay raw SQL vẫn có thể bỏ qua.

**Enforce tại data layer** là áp dụng hoặc củng cố ranh giới phân quyền **tại nơi truy xuất và biến đổi dữ liệu**: repository, query builder, ORM, database policies, stored procedures và transaction. Mục tiêu không phải thay thế hoàn toàn PDP/PEP, mà bảo đảm quyết định quyền được **thực thi đúng trên tập hàng, trường dữ liệu và điều kiện ghi thực tế**.

### Sau bài, bạn có thể

- Phân biệt authorization ở API/service với enforcement trong repository và DB.
- Thiết kế query luôn giới hạn **tenant, object, action, owner, role hoặc ACL**.
- Sử dụng PostgreSQL Row-Level Security (RLS) như **defense in depth**, hiểu `USING`, `WITH CHECK`, DB role và giới hạn của RLS.
- Tránh bypass qua ORM `findById`, raw SQL, joins, batch, aggregates, caching và export.
- Bảo vệ writes bằng **guarded UPDATE/DELETE/INSERT**, transaction, version và kiểm TOCTOU.
- Phân tách quyền đọc trường với quyền sửa trường, ngăn mass assignment và lộ thông tin nhạy cảm.
- Kiểm cả đường REST, GraphQL, gRPC, worker, scheduled job và service account.
- Thiết kế audit, kiểm thử âm tính, kiểm tra multi-tenant và review thay đổi schema/policy.

## 1. Data layer là gì trong kiến trúc phân quyền?

**Data layer** là vùng mã và hạ tầng trực tiếp đọc/ghi dữ liệu: ORM repositories, query builder, DAO, database views, stored procedures, raw SQL, search index, object storage adapter hoặc hệ thống phân tán lưu quan hệ quyền.

Một flow thường gặp:

~~~mermaid
flowchart TD
    A[Client hoặc Worker] --> B[Authentication]
    B --> C[API / Service PEP]
    C --> D[PDP đánh giá action/object/context]
    D --> E{PERMIT?}
    E -- Không --> F[DENY không side effect]
    E -- Có --> G[Repository với access scope]
    G --> H[Query có tenant/object/policy filters]
    H --> I[DB constraints / RLS / transaction]
    I --> J[Projection và audit kết quả]
~~~

Các lớp có mục đích khác nhau:

| Lớp | Trách nhiệm | Sai sót nếu thiếu |
|---|---|---|
| **Authentication** | Xác định actor tin cậy | Dùng danh tính giả hoặc chưa xác thực |
| **PDP** | Quyết định actor được làm action nào trên resource nào | Không có policy rõ |
| **PEP ở service** | Chặn thao tác nếu không PERMIT | Có đường side effect trước kiểm quyền |
| **Repository/query** | Truy xuất đúng hàng trong đúng scope | BOLA/IDOR hoặc cross-tenant query |
| **RLS/DB permissions** | Thêm ranh giới bắt buộc ngay trong DB | Raw SQL khác bỏ filter tenant |
| **Transaction/constraints** | Duy trì điều kiện khi dữ liệu đổi đồng thời | TOCTOU, lost update, cross-tenant mutation |
| **Serializer/field projection** | Chỉ trả những field được phép | Lộ secret hoặc metadata nhạy cảm |

**Nguyên tắc:** Hệ thống càng có nhiều entry point thì càng cần một đường **data access có kiểm soát** và càng không được tin rằng frontend hoặc một controller duy nhất đã bảo vệ mọi truy vấn.

## 2. Phân biệt “kiểm quyền” với “thực thi quyền”

Một quyết định PDP:

~~~text
subject  = user:u17
action   = document.read
resource = document:doc42
context  = { tenant:t1, accountActive:true }

effect = PERMIT
~~~

Đây là quyết định cho **một yêu cầu cụ thể**, không phải giấy phép truy vấn toàn bảng `documents`.

Nếu service sau đó chạy:

~~~sql
SELECT * FROM documents;
~~~

thì một PERMIT cho `doc42` không làm truy vấn này an toàn. Phải bảo đảm việc đọc thực sự **ràng buộc doc42, tenant t1, chính sách và fields tương ứng**.

Tương tự, một PERMIT `document.updateTitle` không cho phép:

~~~sql
UPDATE documents SET owner_id = :newOwnerId
WHERE id = :documentId;
~~~

vì đổi owner là **action khác**. Enforcement đúng là biến permission thành phạm vi/hành động cụ thể, chứ không coi mọi PERMIT là quyền “được dùng database”.

### Tư duy dữ liệu

~~~text
Authn:   Ai đã đăng nhập?
Authz:   Họ có được read/update resource cụ thể không?
Query:   Những hàng nào chính xác được phép truy xuất?
Write:   Những field nào được phép thay và khi trạng thái nào?
Commit:  Điều kiện quyền còn đúng khi thay đổi được ghi không?
Result:  Những field nào thực sự được trả hoặc xuất đi?
~~~

## 3. Tình huống xuyên suốt: document SaaS đa tenant

Giả định:

~~~text
Tenant t1:
  u17: member tenant t1, owner doc42
  u18: member t1, direct viewer doc42
  u19: member t1, project manager p1
  u20: member t1, không được chia sẻ doc42

Tenant t2:
  u17: viewer tại t2 nhưng không là manager
  u30: owner doc44

Documents:
  doc42: tenant=t1, project=p1, owner=u17,
         status=draft, locked=false
  doc43: tenant=t1, project=p1, owner=u20,
         status=restricted, locked=false
  doc44: tenant=t2, project=p1, owner=u30,
         status=draft, locked=false

Direct share:
  doc42#viewer@u18
~~~

Policy minh họa:

- Người dùng phải có membership active ở tenant của document.
- `document.read` được phép nếu actor là owner, direct viewer hoặc được cấp quyền qua project theo policy.
- `document.updateTitle` được phép nếu là owner hoặc project editor phù hợp, tài liệu ở trạng thái draft và chưa khóa.
- `document.transferOwnership` phải dùng workflow riêng, không dùng UPDATE title.
- `document.readRestrictedFields` là permission riêng.
- `doc43` không tự lộ chỉ vì cùng tenant `t1`.
- Tenant thật của document không được lấy từ body/URL do client tự khai.

### Các request

| Request | Mong đợi | Vì sao |
|---|---|---|
| u17 đọc doc42 | PERMIT | Owner cùng tenant |
| u18 đọc doc42 | PERMIT | Direct viewer cùng tenant |
| u20 đọc doc42 | DENY | Chưa có đường grant |
| u17 đọc doc44 khi chỉ là viewer t2 | Tùy policy đọc của t2 | Không lấy quyền owner ở t1 sang t2 |
| u18 đọc doc44 bằng route t1 | DENY | Sai tenant/object scope |
| u20 cập nhật title doc42 | DENY | Không là owner/editor |
| u17 cập nhật title doc42 khi draft/unlocked | Có thể PERMIT | Policy updateTitle |
| u17 sửa ownerId của doc42 qua updateTitle | DENY | Không đúng business action |
| u19 export tất cả documents ở t1 | Không tự PERMIT | Export/bulk có action và scope riêng |

**Lưu ý:** Membership tenant mới là điều kiện nền; nó **không tự cấp quyền đọc mọi document** trong tenant.

## 4. Query chỉ theo ID là anti-pattern

Lỗi thường gặp:

~~~ts
const document = await db.documents.findUnique({
  where: { id: documentId }
});

if (!document) return notFound();
return document;
~~~

Nếu `documentId` được biết hoặc đoán được, query có thể trả resource ngoài tenant hoặc ngoài ACL. UUID khó đoán **không phải authorization**.

Mẫu tốt hơn:

~~~ts
const document = await db.documents.findFirst({
  where: {
    id: documentId,
    tenantId: trustedTenantId,
    deletedAt: null,
    OR: [
      { ownerId: authenticatedActorId },
      {
        directShares: {
          some: {
            subjectUserId: authenticatedActorId,
            relation: "viewer"
          }
        }
      }
    ]
  },
  select: {
    id: true,
    tenantId: true,
    title: true,
    status: true
  }
});
~~~

Đây là **ORM pseudocode** theo mô hình owner/direct viewer, chưa bao gồm project inheritance, classification hoặc policy context. Nó minh họa việc **đẩy điều kiện truy cập vào cùng query** và **chọn field trả về tường minh**.

**Không nên:** query rộng ra mọi tài liệu, load hết vào bộ nhớ rồi filter `documents.filter(canRead)`. Cách này làm lộ dữ liệu trong logs/caches/memory, gây hiệu năng kém, sai phân trang và có thể quên filter ở một nhánh.

## 5. Tenant scope: một điều kiện luôn xuất hiện

Trong hệ thống đa tenant, query cần ràng buộc tenant thật:

~~~sql
-- $1 tenantId từ context server tin cậy
-- $2 documentId từ route sau parse
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = $2
  AND d.deleted_at IS NULL;
~~~

**Nhưng điều kiện tenant chưa đủ để đọc document**. Sau đó phải có policy cấp object, ví dụ owner/ACL/project grant, hoặc một RLS policy tương ứng.

Sử dụng composite identity hợp lý:

~~~text
document key = (tenantId, documentId)
project key  = (tenantId, projectId)
membership   = (tenantId, userId)
~~~

Nếu `projectId=p1` tồn tại ở cả t1 và t2, join chỉ theo `projectId` có thể dẫn đến gán nhầm quan hệ.

### Tránh trusting input

~~~text
URL: /tenants/t1/documents/doc42
Body: {"tenantId":"t2"}
Auth session: actor u18, selected tenant t1
DB: doc42 thật thuộc t1
~~~

Phải resolve actor/session membership, target tenant và resource tenant ở server. Client có thể yêu cầu scope nhưng **không chứng minh mình có quyền trên scope đó**.

## 6. Guarded SELECT: lọc object theo ACL

Ví dụ direct owner hoặc direct viewer:

~~~sql
-- $1 tenantId tin cậy
-- $2 actorId từ authentication
-- $3 documentId từ route
SELECT d.id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1
      FROM document_shares AS s
      WHERE s.tenant_id = d.tenant_id
        AND s.document_id = d.id
        AND s.subject_user_id = $2
        AND s.relation = 'viewer'
        AND (s.expires_at IS NULL
             OR s.expires_at > CURRENT_TIMESTAMP)
    )
  );
~~~

Nếu query trả 0 hàng, service **không có cơ sở để trả document cho actor**. Ở API public, thường có thể trả 404 để hạn chế existence disclosure; nếu dùng 403 cần đánh giá mục tiêu tiết lộ và UX theo policy.

**Quan trọng:** SQL này chỉ biểu diễn một phần của policy minh họa. Nếu quyền có thể kế thừa qua project/group, cần thiết kế thêm đường cấp quyền đúng và kiểm thử; không được âm thầm bỏ qua các grants hợp lệ hoặc chấp nhận relation không phù hợp.

## 7. Joins cần ràng buộc tenant ở mỗi cạnh

Một join sai:

~~~sql
-- SAI: project_id có thể trùng giữa nhiều tenant.
SELECT d.id, p.name
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
WHERE d.tenant_id = $1;
~~~

Nếu project ID chỉ duy nhất **trong tenant**, query có thể ghép metadata của project t2 vào document t1.

Mẫu tốt hơn:

~~~sql
SELECT d.id, p.name
FROM documents AS d
JOIN projects AS p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE d.tenant_id = $1
  AND d.id = $2;
~~~

Ngoài query, nên dùng **composite foreign keys** bảo vệ tính toàn vẹn:

~~~sql
-- Ví dụ khi schema hỗ trợ (tenant_id,id) là unique key:
ALTER TABLE documents
ADD CONSTRAINT fk_document_project_same_tenant
FOREIGN KEY (tenant_id, project_id)
REFERENCES projects(tenant_id, id);
~~~

Với ACL/group/ownership tables cũng phải xem xét composite keys, tránh quan hệ trỏ sang resource của tenant khác.

### ORM nested include cũng có thể leak

~~~ts
// Rủi ro nếu quan hệ trên model không enforce tenant:
include: { project: true, shares: true, comments: true }
~~~

Không mặc định nested loader sẽ giữ filter tenant của parent. Kiểm relation mapping, join keys và field projection, đặc biệt khi có GraphQL DataLoader hoặc raw SQL.

## 8. Read, list và search phải dùng cùng scope

Một lỗi phổ biến:

~~~text
GET /documents/:id   -> có canReadDocument()
GET /documents       -> chỉ filter tenant
GET /search?q=...     -> không filter ACL
GET /export           -> không filter gì
~~~

Mỗi action cần scope đúng. Một nguyên tắc:

~~~text
ListVisibleDocuments(actor, tenant, filters, pagination)
  -> trả đúng tập document được phép đọc
GetDocument(actor, tenant, id)
  -> trả một phần tử của tập đó nếu có
SearchDocuments(actor, tenant, query)
  -> tìm trong tập được phép thấy
ExportDocuments(actor, tenant, filter)
  -> kiểm cả export permission và tập dữ liệu
~~~

Tập dữ liệu **được thấy** có thể khác tập **được export**. Search result snippet, count, autocomplete và metadata cũng có thể lộ tên tài liệu hoặc thông tin về tồn tại.

Một phương án tốt là dùng **policy-aware query builder** hoặc database view được kiểm soát. Tuy nhiên, phải review khi policy thay đổi và tránh class “repository chung” cho phép các query tùy ý bỏ qua scope.

## 9. Pagination, count và aggregate cũng cần phân quyền

Một list trả page đã filter nhưng count tính toàn bảng:

~~~sql
-- SAI nếu người gọi chỉ được thấy một phần.
SELECT count(*) FROM documents WHERE tenant_id = $1;
~~~

Có thể làm lộ số lượng tài liệu của user khác. Tương tự, tổng số tiền, histogram, group-by, sort key, min/max và dữ liệu gợi ý đều cần xét quyền.

### Mẫu đúng về mặt nguyên tắc

~~~text
visible_docs = tập được phép theo tenant + ACL + context
items = paginate(sort(filter(visible_docs)))
count = count(visible_docs)
aggregates = aggregate(visible_docs)
~~~

Thực tế có thể cần đẩy predicate vào SQL/CTE/view có kiểm soát. Đừng chỉ filter sau `LIMIT/OFFSET`; nếu filter trong bộ nhớ sau pagination, tổng số và số item trên trang sẽ sai, có thể lộ metadata qua gaps.

### Side channels

Ngay cả khi không trả dữ liệu, khác biệt giữa 403/404, response time và count có thể gợi ý sự tồn tại tài liệu. Không thể loại bỏ mọi side channel chỉ bằng một WHERE; cần thiết kế API/error response nhất quán ở phạm vi phù hợp.

## 10. Data layer enforcement không chỉ là WHERE tenant_id

Các điều kiện thường gặp:

| Loại | Dữ kiện cần kiểm | Ví dụ |
|---|---|---|
| Tenant | Tenant thực của actor/resource | `document.tenantId=t1` |
| Object owner | Owner hiện hành | `ownerId=actorId` |
| ACL/ReBAC | Direct share, group, project parent | `viewer@user:u18` |
| RBAC | Role theo tenant/project | `project_manager@t1/p1` |
| ABAC | Resource state, classification, time | `draft AND unlocked` |
| Field-level | Những trường được đọc/ghi | `title` khác `ownerId` |
| Workflow | Action chỉ tại state hợp lệ | `draft -> submitted` |
| Time-bound grant | Grant chưa hết hạn | `expiresAt > now` |
| Actor state | Membership/account active | `suspended=false` |
| Context | MFA, device, purpose, consent | Tùy action và risk |
| Explicit deny | Quy tắc cấm có ưu tiên cao | Classification restricted |

**Một query chỉ có `tenant_id=$1` không bảo đảm object-level authorization.** Data layer có thể enforce hàng/tenant/field, nhưng một số điều kiện như MFA freshness, phê duyệt nghiệp vụ hay risk score cần PDP/PIP bên ngoài DB.

## 11. Query filters vs PDP: không để hai nguồn chính sách tự mâu thuẫn

Có hai cách phối hợp:

**A. PDP quyết định trước, repository enforce scope.**

~~~text
PDP: actor có thể document.read trên doc42?
Nếu PERMIT:
  repository.findAuthorizedById(actor, tenant, doc42)
  -> query có tenant + ACL guard
~~~

**B. Query trả tập resource có quyền, PDP điều chỉnh theo context.**

~~~text
Repository: tìm candidate resources với tenant + ACL
PDP: lọc tiếp theo classification/status/device/MFA
Chỉ serializer mới trả response được phép.
~~~

Cả hai đều cần tránh một tình huống: PDP dùng policy version v4, repository lại hard-code ý nghĩa viewer từ v2. Có thể:

- Cùng dùng policy engine hoặc predicate library versioned.
- Định nghĩa điều kiện bảo vệ tối thiểu, rồi PDP thêm deny rules.
- Dùng authorization query API có thể tạo scope hợp lệ cho list/search.
- Có contract tests chứng minh “query trả hàng” không rộng hơn quyết định PDP cuối cùng.
- Review migration policy trước khi cập nhật ACL schema hoặc semantics.

**Data layer là enforcement boundary, không phải nơi tự phát minh một bộ policy thứ hai không kiểm soát.**

## 12. RLS là gì và khi nào hữu ích?

**Row-Level Security (RLS)** là tính năng của một số database, như PostgreSQL, cho phép DB **lọc hoặc chặn hàng** theo policy khi một database role truy vấn.

Ví dụ mục đích:

~~~text
Application: SELECT * FROM documents
Database RLS: chỉ thấy rows thuộc tenant trong context đã được xác thực.
~~~

RLS đặc biệt hữu ích khi:

- Có nhiều developers viết query raw/ORM.
- Cần lớp phòng thủ chống quên filter tenant.
- Có nhiều API/worker cùng dùng một database.
- Muốn DB áp ràng buộc hàng cho SELECT/UPDATE/DELETE/INSERT theo role.

Nhưng RLS **không tự biết actor đã hoàn tất MFA hay có consent** nếu ứng dụng không đưa context vào một cách an toàn. RLS cũng không tự thay field-level redaction, aggregate policy ngoài DB, object store access hoặc business workflow.

### Ranh giới tin cậy của RLS

Một DB policy dựa vào `current_setting('app.tenant_id')` chỉ có ý nghĩa khi:

1. Giá trị tenant được server xác minh từ authentication/membership.
2. App đặt context **cùng connection/transaction** đang query.
3. User/client không thể tự gửi SQL hoặc injection để thay context.
4. DB runtime role không là superuser, không có `BYPASSRLS` và không được truy cập bảng ngoài policy.
5. Connection pool không làm rò context qua request khác.
6. RLS áp trên mọi bảng cần bảo vệ và chính sách đúng với object/field permissions.

Một runtime role có thể tự đặt custom PostgreSQL settings nếu có quyền gửi SQL tùy ý; vì vậy **RLS dựa trên custom GUC không là lớp bảo vệ độc lập trước SQL injection hay một app server bị chiếm toàn quyền**. Query parameterization, least-privilege DB roles và application authorization vẫn bắt buộc.

## 13. PostgreSQL Row-Level Security: USING và WITH CHECK

Giả sử bảng `documents` có `tenant_id` kiểu UUID, ứng dụng dùng database role `app_runtime` **không** là superuser và **không** có `BYPASSRLS`. Lớp tenant guard cơ bản:

~~~sql
-- Do migration/database owner có thẩm quyền thực hiện.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

-- Một policy minh họa cho tenant boundary.
CREATE POLICY documents_tenant_guard
ON documents FOR ALL TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**`USING`** giới hạn hàng hiện hành mà role có thể thấy/thao tác đối với các command phù hợp. **`WITH CHECK`** kiểm hàng sau INSERT/UPDATE, ngăn user đổi tài liệu từ tenant t1 thành t2 theo cách trái scope.

- Không có setting: `current_setting(..., true)` trả NULL; so sánh với NULL không cho phép hàng.
- Setting rỗng được `NULLIF` đưa về NULL; giá trị UUID không hợp lệ gây lỗi, không tự tạo PERMIT.
- `FORCE ROW LEVEL SECURITY` giúp tránh table owner bỏ qua RLS mặc định; superuser hoặc role có `BYPASSRLS` vẫn có cơ chế bypass theo PostgreSQL.
- DB role chỉ nên được cấp quyền cần thiết, không chạy request bằng migration owner.
- Bảng liên quan như `document_shares`, `project_memberships` và `tenant_memberships` vẫn cần kiểm policy/privileges riêng.

**Cảnh báo: Đây mới là tenant guard, KHÔNG phải document ACL.** Actor và target khác nhau trong t1 có thể đều nhìn thấy document t1 nếu query bỏ owner/share policy. Phải có authorization object/action ở repository hoặc RLS thêm quy tắc chính xác.

### Bẫy kết hợp policy

PostgreSQL **permissive policies** áp cùng command/role thường kết hợp bằng OR; **restrictive policies** dùng AND trên các policies phù hợp khi đã có permissive policy cho phép.

~~~text
tenant policy (permissive): tenant = t1
owner policy (permissive):  owner = actor
Nếu kết hợp bằng OR:
  tenant = t1 OR owner = actor
  không phải tenant = t1 AND owner = actor.
~~~

Không thêm ngây thơ một policy permissive owner vào ví dụ tenant guard rồi mặc định cả hai phải đạt. Hãy thiết kế **policy composition** nhất quán và kiểm thử bằng đúng runtime role. Có thể dùng chỉ một policy kết hợp predicates, hoặc restrictive tenant guard đi cùng một permissive policy cấp quyền phù hợp theo thiết kế được kiểm tra.

## 14. Tenant context trong transaction và connection pool

RLS dựa trên application context chỉ an toàn tương đối khi tenant được **server xác minh** từ authentication/membership và chuyển vào **đúng database connection**:

~~~ts
// Pseudocode: mọi query trong callback dùng cùng transaction.
async function withTenantContext<T>(
  db: Database,
  trustedTenantId: string,
  fn: (tx: Transaction) => Promise<T>
): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [trustedTenantId]
    );
    return fn(tx);
  });
}
~~~

`set_config(..., true)` đặt giá trị local cho transaction. Điều này giúp không giữ tenant context từ request trước khi connection pool tái sử dụng connection.

Các điều kiện phải kiểm:

1. `trustedTenantId` được resolve sau authentication và kiểm membership/assignment thật.
2. `set_config` và query chạy trên **cùng connection/transaction**, không nhảy sang connection khác.
3. Context transaction không bị rò sau commit/rollback.
4. Thiếu tenant context thì DB không trả row (fail closed).
5. Worker và batch job đặt context riêng cho từng tenant; không để cả batch dùng context đầu tiên.
6. Cẩn thận connection pool/proxy transaction pooling, test cả rollback và reuse.
7. Không sử dụng SQL string interpolation từ client để set context.
8. Runtime role không được phép tùy ý đổi schema/policy hoặc dùng `BYPASSRLS`.

**Giới hạn bảo mật:** Custom GUC trong PostgreSQL không phải chứng cứ actor đã xác thực. Nếu một kẻ tấn công thực thi SQL tùy ý dưới app role, họ có thể thử thay GUC. Do đó RLS kiểu này là **defense in depth**, không thay chống SQL injection, least-privilege runtime role và kiểm quyền tại service.

## 15. UPDATE: kiểm cả hàng cũ và hàng mới

Một lệnh có thể sửa đúng row nhưng **chuyển row sang tenant khác**:

~~~sql
-- SAI nếu tenant mới do client đưa vào và không kiểm policy.
UPDATE documents
SET tenant_id = $newTenant
WHERE id = $documentId;
~~~

Với UPDATE, cần:

- **Hàng cũ** nằm trong tenant/object scope và actor có quyền sửa.
- **Hàng mới** vẫn hợp tenant/owner/field policies.
- Các trường nhạy cảm như `tenant_id`, `owner_id`, `classification` không nằm trong DTO updateTitle.
- Các thay đổi ownership/project move có action và transaction riêng.
- RLS `USING`/`WITH CHECK` cùng DB constraints giúp chặn các thay đổi chéo scope.

Một policy update có cả tenant và owner trong **một biểu thức** có thể minh họa:

~~~sql
-- Ví dụ policy thay thế trong chiến lược thiết kế rõ,
-- KHÔNG nên thêm tùy ý bên cạnh tenant policy permissive ở trên.
CREATE POLICY documents_owner_update
ON documents FOR UPDATE TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id =
    NULLIF(current_setting('app.actor_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
  AND owner_id =
    NULLIF(current_setting('app.actor_id', true), '')::uuid
);
~~~

Điều kiện `owner_id = actor` phù hợp một số updates, nhưng sẽ chặn transfer ownership theo workflow khác. **Policy DB cần phù hợp permission/action và tránh OR vô ý**; không nên ép mọi business action dùng cùng một update policy rồi bật superuser để “sửa”.

## 16. Guarded UPDATE: chống BOLA, mass assignment và TOCTOU

Thay vì load resource rồi update chỉ bằng ID, hãy đưa điều kiện **owner, tenant, state và version** vào mutation:

~~~sql
-- $1 tenantId, $2 actorId, $3 documentId,
-- $4 newTitle, $5 expectedVersion.
UPDATE documents AS d
SET title = $4,
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.owner_id = $2
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
RETURNING d.id, d.version;
~~~

Lợi ích:

- Không update document ngoài tenant.
- Không update object không sở hữu trong chính sách ví dụ.
- Không ghi nếu resource locked/non-draft hoặc version đã đổi.
- Không cho sửa trường ngoài `title`.
- `RETURNING` cho biết có **thực sự ghi** hay không.

Nếu trả 0 row, HTTP mapping cần xét policy và hợp đồng (404/403/409). Không báo success dựa chỉ trên PDP PERMIT.

**Lưu ý:** Nếu membership ở bảng khác bị thay đồng thời, một statement điều kiện dưới isolation không phù hợp chưa đủ cho mọi bảo đảm consistency. Với thao tác nhạy cảm, cần transaction locking/recheck hoặc thiết kế versioning theo nguồn thẩm quyền.

## 17. INSERT phải đặt tenant và owner từ nguồn tin cậy

Một lỗi phổ biến:

~~~ts
// SAI: body có thể ghi tenantId/ownerId/status do client tự chọn.
await documents.insert(request.body);
~~~

Một command `document.create` chỉ nhận fields cho phép như `title`, còn server xác định tenant/owner/project:

~~~sql
-- $1 tenantId từ authenticated context
-- $2 actorId, $3 projectId, $4 generated documentId
-- $5 validatedTitle
INSERT INTO documents (
  tenant_id, id, project_id, owner_id, title,
  status, locked, version
)
SELECT p.tenant_id, $4, p.id, $2, $5,
       'draft', FALSE, 1
FROM projects AS p
WHERE p.tenant_id = $1
  AND p.id = $3
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS m
    WHERE m.tenant_id = p.tenant_id
      AND m.project_id = p.id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_create_documents = TRUE
  )
RETURNING id, tenant_id, owner_id;
~~~

Khi kết quả rỗng, không được tạo resource. Composite foreign keys giữa document và project giúp chặn data integrity bị lệch tenant.

Với `INSERT ... ON CONFLICT DO UPDATE`, phải kiểm **cả nhánh update trong upsert**: unique conflict không được trở thành đường sửa object khác vượt quyền.

## 18. DELETE và soft delete: action khác với read

`document.read` không cấp `document.softDelete`, và `softDelete` khác `purge` hoặc `restore`.

~~~sql
-- $1 tenantId, $2 actorId, $3 docId, $4 expectedVersion
UPDATE documents AS d
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = $2,
    version = d.version + 1
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.owner_id = $2
  AND d.locked = FALSE
  AND d.status <> 'retained'
  AND d.deleted_at IS NULL
  AND d.version = $4
RETURNING d.id, d.version;
~~~

Một document thuộc retention/legal hold có thể không được xóa dù actor là owner. Các hành động:

~~~text
document.softDelete
document.restore
document.purge
document.changeRetention
document.exportBeforeDelete
~~~

nên có action policy và transaction phù hợp.

Cẩn thận với RLS: `TRUNCATE` không bị giới hạn hàng như `DELETE`; không cấp quyền TRUNCATE cho runtime app chỉ vì có DELETE policy.

## 19. Field-level read/write và DTO mapping

Một profile có:

~~~text
id
displayName
email
salary
mfaRecoveryCodes
internalFraudNotes
~~~

Quyền khác nhau theo từng field:

| Field | User bình thường | HR | Security |
|---|---|---|---|
| `displayName` | Đọc/sửa theo policy | Đọc | Đọc |
| `email` | Đọc, đổi qua workflow | Đọc | Theo chính sách |
| `salary` | Tùy quyền HR/owner được xác định | Đọc/sửa | Không tự được đọc |
| `mfaRecoveryCodes` | Không trả raw sau lưu | Không | Không đọc raw |
| `internalFraudNotes` | Không | Không mặc nhiên | Permission riêng |

Cần dùng:

- Projection `SELECT id, display_name` hoặc ORM `select` allowlist.
- Views/column privileges cho các lớp truy vấn thích hợp.
- Secrets ở bảng/service riêng, tránh `SELECT *` vào response.
- Permission riêng `profile.readSalary` và `profile.updateSalary`.
- DTO strict và **explicit mapping** cho write fields.
- Test serializer, GraphQL field resolver, export, CSV và error messages.

~~~ts
const parsed = parseUpdateProfileDto(req.body);
if (!parsed.ok) return http(400);

await profileRepo.updateDisplayNameIfAuthorized({
  actorId: authenticatedActor.id,
  tenantId: trustedTenantId,
  profileId: req.params.id,
  displayName: parsed.value.displayName
});
~~~

Validation kiểu dữ liệu không thay authorization theo field. Không dùng `Object.assign(profile, req.body)` rồi tin client chỉ gửi field hợp lệ.

## 20. Repository API làm khó việc quên scope

Repository nguy hiểm:

~~~ts
getById(id: string)
update(id: string, patch: Record<string, unknown>)
listAll()
~~~

Thay bằng API có ý nghĩa quyền:

~~~ts
type AccessContext = {
  actorId: string;
  tenantId: string;
  action: "document.read" | "document.updateTitle";
  policyVersion: string;
};

type ReadDocumentRequest = {
  documentId: string;
  access: AccessContext;
};

type UpdateTitleRequest = {
  documentId: string;
  newTitle: string;
  expectedVersion: number;
  access: AccessContext;
};

// Những method mang intent rõ:
findReadableDocument(req: ReadDocumentRequest)
listReadableDocuments(access: AccessContext, filters: Filters)
updateTitleIfAuthorized(req: UpdateTitleRequest)
softDeleteIfAuthorized(req: DeleteRequest)
~~~

`AccessContext` phải do adapter server tạo từ authentication/PIP, không do client gửi một JSON `{"actorId":"admin"}` tự khai. TypeScript type **không phải bằng chứng mật mã** và một object cùng shape có thể được forge trong code; với trust boundary qua services, cần token/claims được xác thực hoặc tái đánh giá quyền.

## 21. Transaction và TOCTOU trên quyền thay đổi

Một race:

~~~text
T0: Controller đọc doc42: owner=u17, draft.
T1: PDP PERMIT u17 updateTitle.
T2: Admin chuyển owner sang u20 và khóa document.
T3: u17 UPDATE documents SET title=... WHERE id=doc42.
T4: Dữ liệu bị thay dù thẩm quyền cũ không còn.
~~~

Phòng vệ:

1. Guarded UPDATE bao gồm tenant/owner/state/version.
2. Optimistic concurrency `expectedVersion`, không ghi khi stale.
3. Với nhiều row liên quan, transaction và `SELECT ... FOR UPDATE` phù hợp.
4. Kiểm isolation: tránh nghĩ READ COMMITTED tự bảo đảm mọi bất biến cross-table.
5. Recheck role/membership khi quyền có thể bị thay đồng thời.
6. Ghi audit/outbox trong cùng transaction nếu cần đồng bộ.
7. Với PDP ngoài DB, định nghĩa chính sách xử lý snapshot/revision và độ trễ.
8. Không dùng PERMIT đã cache quá lâu để quyết định một write mới.

Một câu UPDATE nguyên tử chỉ bảo vệ đúng những predicates trong query. Nó không tự chứng minh MFA/approval của service ngoài còn hiệu lực nếu không được xác minh phù hợp.

## 22. Audit decision khác enforcement outcome

Một PDP trả `PERMIT` nhưng repository có thể không thay row vì version conflict hoặc RLS:

~~~text
PDP = PERMIT
DB affectedRows = 0
Repository = CONFLICT/NOT_APPLIED
Audit outcome = NOT_APPLIED
~~~

Ví dụ audit:

~~~json
{
  "eventType": "authorization.data_layer_write",
  "requestId": "req-title-42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.updateTitle",
  "resourceId": "doc42",
  "decision": "PERMIT",
  "policyVersion": "documents-v4",
  "expectedVersion": 8,
  "enforcementResult": "CONFLICT",
  "affectedRows": 0
}
~~~

Nếu commit thành công, audit phản ánh `APPLIED`, version mới, correlation ID và action. Event/outbox quan trọng nên được ghi trong transaction phù hợp, consumer idempotent, và không log secrets/token/nội dung nhạy cảm.

**PERMIT là quyết định; APPLIED là kết quả thực thi.** Không báo cập nhật thành công khi `RETURNING` rỗng.

## 23. Database roles và bypass không ngờ tới

RLS cần được triển khai cùng least-privilege database roles:

- Runtime role không là superuser, không có `BYPASSRLS`.
- Migration role tách biệt khỏi request handlers.
- Không cho runtime tùy ý `ALTER`/`DROP` policy hoặc schema.
- Giới hạn `SELECT/INSERT/UPDATE/DELETE` theo service/permission thật.
- Không cho runtime `TRUNCATE` nếu không cần.
- Hạn chế access đến bảng secrets/credential và bảng audit.
- Review views, functions, triggers, foreign tables và materialized views.
- Phân biệt quyền của DB owner và caller trong `SECURITY DEFINER` functions.

### SECURITY DEFINER

Một function chạy dưới quyền definer có thể mở quyền rộng hơn caller theo cấu hình. Khi dùng:

1. Chỉ định rõ owner và scope được phép.
2. Kiểm actor/tenant từ nguồn tin cậy.
3. Dùng `search_path` an toàn và schema-qualified names khi cần.
4. Tránh dynamic SQL injection.
5. Hạn chế quyền `EXECUTE`.
6. Kiểm tương tác với RLS và table ownership.
7. Test bằng đúng **runtime DB role**, không chỉ superuser.

Không được coi stored procedure có đặc quyền rộng là tự an toàn chỉ vì truy vấn được giấu sau một function.

## 24. Batch, bulk update và export: không dùng một PERMIT cho cả danh sách

Một API nhận danh sách:

~~~json
{
  "documentIds": ["doc42", "doc43", "doc44"],
  "operation": "archive"
}
~~~

Ba tài liệu có thể khác tenant, owner, project, classification và state. Không kiểm `doc42` rồi dùng quyền đó để cập nhật cả danh sách.

Một guarded bulk query có thể là:

~~~sql
-- $1 tenantId, $2 actorId, $3 documentIds::uuid[]
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1
WHERE d.tenant_id = $1
  AND d.id = ANY($3::uuid[])
  AND d.owner_id = $2
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
  )
RETURNING d.id;
~~~

Đây là policy owner-only minh họa. Hệ thống cần chọn contract:

- **All-or-nothing:** nếu tập `RETURNING` khác tập ID yêu cầu hợp lệ, rollback toàn bộ. Phải xử lý ID trùng và ID không tồn tại theo contract.
- **Per-item:** chỉ xử lý item được phép; phản hồi không làm lộ ID ngoài phạm vi.
- **Batch query authorized scope:** mọi row phải tuân cùng điều kiện, không chỉ row đầu tiên.

Một `UPDATE ... WHERE tenant_id=$1` chưa đủ khi mỗi object có owner/ACL riêng.

**Export dữ liệu** là action nhạy cảm hơn read thông thường. Một user được xem một document không tự được tải toàn bộ tài liệu cùng tenant thành CSV. Export cần permission riêng, row/field policy, quota, audit, file storage có bảo vệ và TTL của download link.

## 25. Data layer còn bao gồm search, cache, file storage và warehouse

Ứng dụng thực tế lưu cùng dữ liệu tại nhiều nơi:

~~~text
PostgreSQL: document và permission metadata
Redis: cached rows, lists, permission decisions
Search index: title, snippet và autocomplete
Object storage: file bytes, attachments
CDN: cached downloads
Data warehouse: reporting/aggregates
~~~

**Ranh giới authorization phải theo dữ liệu sang các hệ thống dẫn xuất.**

### Search index

Nếu một search index chứa title của doc43 restricted, việc trả snippet `doc43` cho u18 vẫn có thể làm lộ dữ liệu, dù API download file bị chặn. Search phải giới hạn tenant/object permissions hoặc recheck từng hit ở backend trước khi trả thông tin nhạy cảm.

Search metadata như total hits, autocomplete và facets cũng có thể tiết lộ resource tồn tại.

### Cache

Cache key sai:

~~~text
documents[docId] = entireDocument
isAllowed[userId] = true
~~~

Một key hợp lý cần xét tenant, resource, actor/scope, action, fields, policy/ACL revision và context liên quan. Nhưng **key đúng không tự đảm bảo invalidation** khi owner, group membership, ACL hoặc policy thay đổi.

Nếu yêu cầu thu hồi quyền ngay, không được dùng cached final PERMIT quá hạn. Cần revision-aware check hoặc cơ chế consistency phù hợp.

### File storage và signed URLs

Một flow:

~~~text
request download doc42
 -> PEP/PDP check file.read, tenant, object và classification
 -> backend resolve storage key từ nguồn tin cậy
 -> tạo signed URL TTL ngắn cho đúng object
 -> audit URL issuance/downloading khi khả thi
~~~

Signed URL là một **bearer capability**. Nếu người dùng đã nhận URL trước khi permission bị revoke, URL có thể vẫn hoạt động tới khi hết hạn nếu storage không có cơ chế vô hiệu hóa. SLA thu hồi quyền phải tính đến điều này.

Không để object key public hoặc URL cố định trở thành đường bypass query permission. Không giả rằng RLS PostgreSQL tự bảo vệ Redis, search index, warehouse hay object storage.

### Analytics/warehouse

Một warehouse dùng service identity có thể chứa dữ liệu của mọi tenant. User cuối chỉ được truy vấn dataset đã áp row/column policies hoặc kết quả đã phân quyền; không để tài khoản BI chung làm ranh giới an toàn duy nhất.

## 26. Worker, cron và service accounts

Một luồng dễ sai:

~~~text
HTTP controller check quyền -> enqueue job
Worker chạy sau 10 phút bằng DB role mạnh
Owner/membership đã đổi nhưng job vẫn update row
~~~

**Internal queue không tự chứng minh authorization**. Đây có thể là *confused deputy*: service có đặc quyền bị actor ít quyền điều khiển.

Worker nên nhận:

~~~text
authenticated original actor hoặc authorized service identity
tenant scope có provenance
requested business action
resource IDs và field change đã validate
policyVersion/authorization context
job/request correlation ID
idempotency metadata
~~~

Và cần:

1. Tái kiểm permission/tenant/object/state khi execute theo policy.
2. Định nghĩa trường hợp dùng ủy quyền đã commit và khả năng thu hồi.
3. Dùng DB runtime role có quyền tối thiểu.
4. Đặt tenant context theo transaction riêng.
5. Không dùng client-supplied `actorId` hoặc `tenantId` làm authority.
6. Guard query/optimistic version tại thời điểm ghi.
7. Audit decision và enforcement outcome.
8. Bảo vệ retries, DLQ và duplicate jobs.
9. Không dùng wildcard tenant trong job thường.

### System actions

Cron dọn dữ liệu theo retention không nhất thiết có end-user actor; phải có **service principal** và action riêng:

~~~text
subject = service:retention-worker
action = document.expireByRetentionPolicy
resource = matching documents thuộc approved tenant scope
context = approvedJobId, policyVersion, scheduledTime
~~~

Không dùng lý do “cron là nội bộ” để bỏ qua toàn bộ data-layer controls.

## 27. Fail closed và các đường bypass cần review

| Tình huống | Yêu cầu |
|---|---|
| PDP timeout/ERROR | Không biến lỗi thành PERMIT |
| PIP không tải được role/tenant | Không query rộng để fallback |
| Thiếu RLS context | Không cấp quyền mặc định |
| Runtime DB role có BYPASSRLS | Sửa cấu hình quyền |
| RLS policy permissive kết hợp OR sai | Sửa composition và regression test |
| GraphQL resolver dùng `findById` trần | Áp scope/service PEP |
| Worker thiếu actor/tenant provenance | Không execute |
| Search index quyền bị stale | Recheck trước dữ liệu nhạy cảm |
| Cached PERMIT sau revoke | Không vượt consistency target |
| DB affectedRows=0 | Không báo mutation thành công |
| Signed URL tiếp tục sống sau revoke | Có TTL/revoke design rõ |
| Stored procedure đặc quyền | Kiểm `SECURITY DEFINER` và quyền EXECUTE |
| Data repair script dùng DB owner | Có approval/audit/migration policy |
| SQL injection | Parameterization và không tin custom GUC làm lớp duy nhất |

Một query không an toàn:

~~~ts
// SAI: nối input trực tiếp vào SQL.
const sql = "SELECT * FROM documents WHERE id = '" +
  request.params.id + "'";
~~~

Hãy parameterize dữ liệu, allowlist tên cột/sort keys và không nhận raw SQL từ request.

**Deny by default** áp dụng cho cả lỗi hệ thống. Một hệ thống có thể trả 403 hoặc 503 theo nguyên nhân, nhưng không được phát dữ liệu trái quyền.

## 28. Ma trận kiểm thử data-layer enforcement

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Owner u17 đọc doc42 t1 | Chỉ rows/fields được phép |
| Viewer u18 đọc doc42 t1 | Chỉ quyền viewer |
| Member u20 đọc doc42 không có ACL | Không trả document |
| u18 đoán doc44 t2 | Không trả dữ liệu |
| Client sửa tenantId trong URL/body | Không nâng quyền |
| ProjectId trùng tại t1/t2 | JOIN không trộn metadata |
| Nested ORM include comments/shares | Không leak tenant/fields |
| List documents trong t1 | Chỉ tập visible |
| Count và aggregate | Tính trên tập authorized |
| Search title của restricted doc43 | Không leak snippet/count |
| Pagination áp filter sau LIMIT | Test phát hiện sai |
| Read permission nhưng không update | Guarded UPDATE 0 rows |
| updateTitle có ownerId trong body | Reject, owner không đổi |
| Resource draft chuyển locked | Không ghi stale |
| Version thay trước update | CONFLICT/0 rows |
| Delete tài liệu retained | DENY |
| Insert vào project không có create permission | Không tạo |
| Insert body tự khai owner khác | Owner từ server policy |
| Upsert đụng row khác owner | Không update trái quyền |
| Bulk 3 ID, một trái scope | All-or-nothing rollback hoặc per-item đúng |
| Export dù có read nhưng không có export permission | DENY |
| RLS không có tenant setting | 0 rows hoặc lỗi fail closed |
| RLS tenant=t1 tìm row t2 | 0 rows |
| UPDATE tenant_id sang t2 | WITH CHECK chặn |
| RLS permissive policy OR ngoài ý muốn | Regression test phát hiện |
| Runtime DB role có BYPASSRLS | Configuration test fail |
| Runtime thử TRUNCATE | Không có quyền |
| Connection pool t1 rồi t2 | Không rò context |
| Transaction rollback rồi dùng lại connection | Không giữ context cũ |
| SECURITY DEFINER function bỏ tenant guard | Test phát hiện |
| GraphQL gọi raw findUnique | Không bypass PEP |
| Worker chạy sau khi actor mất quyền | Không ghi trái policy |
| Cache stale PERMIT sau revoke | Đáp ứng SLA consistency |
| Object storage URL sau ACL revoke | Hành vi phù hợp revoke/TTL contract |
| PDP/PIP lỗi | Không fail open |
| Audit PERMIT nhưng DB 0 rows | NOT_APPLIED/CONFLICT |
| SQL input chứa ký tự đặc biệt | Không đổi predicate |

### Ví dụ integration tests

~~~ts
describe("server-side data-layer guard", () => {
  it("không đọc document ngoài tenant", async () => {
    const response = await requestAs("u18", "t1")
      .get("/tenants/t1/documents/doc44");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body))
      .not.toContain("doc44-private-title");
  });

  it("không thể sửa owner qua updateTitle", async () => {
    const before = await loadTrustedDocument("doc42");
    const response = await requestAs("u17", "t1")
      .patch("/tenants/t1/documents/doc42/title")
      .send({
        title: "New title",
        ownerId: "attacker-chosen"
      });

    expect([400, 403]).toContain(response.status);
    const after = await loadTrustedDocument("doc42");
    expect(after.ownerId).toBe(before.ownerId);
  });

  it("không ghi khi optimistic version bị stale", async () => {
    const response = await requestAs("u17", "t1")
      .patch("/tenants/t1/documents/doc42/title")
      .send({ title: "Stale", expectedVersion: 1 });

    expect([403, 409]).toContain(response.status);
  });
});
~~~

Các hàm trong test là pseudocode. Contract API có thể chọn reject extra fields hoặc ignore, nhưng bất biến **owner không đổi** vẫn bắt buộc. Chạy integration tests bằng **app_runtime DB role thực**, không chỉ mock repository hay dùng superuser.

## 29. Bài tập thực hành

Giả sử:

~~~text
Tenant t1:
  u17 owner doc42, member t1
  u18 viewer doc42, member t1
  u20 member t1 không có share doc42

Tenant t2:
  u30 owner doc44, member t2

Documents:
  doc42: t1, owner=u17, draft, unlocked, version=8
  doc43: t1, owner=u20, restricted, version=3
  doc44: t2, owner=u30, draft, version=5

DB:
  runtime role app_runtime, RLS tenant guard enabled
  tenant context đặt bằng set_config trong transaction
~~~

**Câu hỏi:**

1. Vì sao query `WHERE tenant_id=t1` chưa đủ để u18 đọc mọi document?
2. Viewer u18 có quyền update title doc42 không?
3. u17 được update title có được sửa ownerId bằng endpoint đó không?
4. u20 đoán được doc42 ID, repository nên trả gì?
5. JOIN project khi `p1` có ở cả t1/t2 cần điều kiện gì?
6. Count, search snippet và aggregate có cần authorization không?
7. Có nên filter kết quả trong memory sau `LIMIT 20`?
8. `USING` và `WITH CHECK` trong RLS khác nhau thế nào?
9. Tại sao `FORCE RLS` không bảo vệ khi runtime là superuser?
10. Hai permissive policies tenant và owner kết hợp sai sẽ có hệ quả gì?
11. `set_config(..., true)` giúp giải quyết gì khi pooling?
12. Tại sao set context và query cần cùng transaction?
13. Client có thể tự khai `app.tenant_id=t2` như chứng cứ không?
14. RLS dựa custom GUC có chống mọi SQL injection không?
15. Role của actor bị thu hồi sau PDP PERMIT, xử lý thế nào?
16. Guarded UPDATE trả 0 rows, có báo success không?
17. Batch update gồm một row khác tenant cần xử lý thế nào?
18. Runtime có nên được quyền TRUNCATE không?
19. Vì sao export cần permission khác read?
20. Signed URL đã phát có bị thu hồi ngay khi ACL đổi không?
21. Worker chỉ tin queue message với tenantId do client đưa có lỗi gì?
22. Khi PDP lỗi có được fallback SELECT * không?
23. Chỉ test RLS bằng superuser đã đủ chưa?
24. Audit PERMIT khác APPLIED ra sao?

### Đáp án gợi ý

1. Membership tenant không tự là ACL cho mọi object.
2. **Không** theo viewer-only policy.
3. **Không**, owner transfer là action riêng.
4. Không trả document; 404/403 theo existence policy.
5. Join theo cả tenant_id và project_id hoặc composite keys.
6. Có, chúng đều có thể lộ dữ liệu hoặc metadata.
7. Không nên, vì phân trang sai và data cấm đã bị load.
8. USING lọc hàng hiện tại; WITH CHECK giới hạn hàng mới sau write.
9. Superuser có thể bypass RLS; cần least-privilege runtime.
10. OR có thể mở quyền tenant OR owner thay vì AND.
11. Context local-to-transaction không rò giữa requests.
12. Để policy áp cho đúng connection và được dọn khi commit/rollback.
13. Không, tenant phải được xác minh từ server.
14. Không, attacker có SQL arbitrary execution có thể thử đổi GUC.
15. Recheck/guard/isolation theo yêu cầu consistency và rủi ro.
16. Không, đó là NOT_APPLIED/CONFLICT/NOT_FOUND theo contract.
17. Kiểm từng item, rollback hoặc per-item outcomes đúng.
18. Không, RLS không lọc TRUNCATE như DELETE.
19. Export tăng khả năng rò hàng loạt; cần scope/field/audit riêng.
20. Không mặc nhiên; phụ thuộc TTL/cơ chế revoke storage.
21. Confused deputy và cross-tenant mutation.
22. Không, phải fail closed.
23. Không, test bằng runtime role/app pool thật.
24. PERMIT là policy decision; APPLIED là side effect đã commit.

## 30. Checklist Enforce tại data layer

- [ ] Mọi data access có subject, action, resource, tenant và context rõ.
- [ ] PEP/PDP được gọi ở server trước khi truy cập hoặc ghi dữ liệu.
- [ ] Repository dùng hàm `findReadable`/`updateIfAuthorized` thay vì `findById` rộng.
- [ ] Query SELECT ràng buộc tenant, object và ACL/owner/role theo action.
- [ ] Không đồng nhất tenant membership với quyền đọc mọi object.
- [ ] JOIN và foreign keys có composite tenant scope khi cần.
- [ ] List/search/count/aggregate/pagination dùng tập dữ liệu được phép.
- [ ] Bulk/export có permission riêng và kiểm mọi resource.
- [ ] INSERT lấy owner/tenant từ server, không tin body.
- [ ] UPDATE/DELETE có guard, state, version, allowlisted fields và RETURNING.
- [ ] Soft delete, restore, purge, retention là actions riêng.
- [ ] Field-level read/write được áp tại query/projection/DTO/serializer.
- [ ] RLS nếu dùng có USING/WITH CHECK đúng và runtime role phù hợp.
- [ ] Permissive/restrictive policy composition được review, không mở quyền vì OR.
- [ ] Runtime không là superuser, không có BYPASSRLS/quyền schema nguy hiểm.
- [ ] Table owner, FORCE RLS và SECURITY DEFINER được review.
- [ ] DB context tenant lấy từ server, gắn transaction/connection và không rò qua pool.
- [ ] SQL được parameterize; dynamic identifiers có allowlist.
- [ ] Transaction/locking/revision bảo vệ TOCTOU và đồng thời.
- [ ] Search index, cache, object storage, signed URLs và warehouse giữ data scope.
- [ ] Worker/cron có identity, tenant/action scope và audit, không tin payload tùy ý.
- [ ] PDP/PIP lỗi hoặc thiếu context phải fail closed.
- [ ] Audit phân biệt decision, affectedRows, enforcement outcome và event outbox.
- [ ] Test hai tenant, ID collisions, raw SQL, RLS runtime role, GraphQL và worker.
- [ ] Review schema/policy migrations để không xuất hiện đường truy cập mới.
- [ ] Không dùng quyền DB rộng như đường workaround khi enforcement gây lỗi.

**Điểm ghi nhớ:** **Enforce tại data layer là ràng buộc quyền ngay ở đường đọc và ghi dữ liệu**, không chỉ kiểm đăng nhập hoặc ẩn nút ở controller. Một PERMIT chỉ áp cho **đúng actor, action, resource và context**; repository, guarded SQL, RLS, DB privileges, transaction và output filtering phải bảo vệ cả query, list, export, cache và worker. **RLS là defense in depth, không thay thế object-level policy hay least-privilege design.**

