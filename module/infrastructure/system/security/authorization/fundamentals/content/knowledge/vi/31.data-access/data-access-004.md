# Query authorization — Kiểm soát quyền ngay trong truy vấn dữ liệu

## Mục tiêu học tập

Kết thúc bài **Query authorization** thuộc chương **Data access** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, người học có thể:

1. Giải thích vì sao **một truy vấn chạy được về mặt cú pháp** chưa chắc là **một truy vấn người gọi được phép thực hiện**; phân biệt kiểm tra tính hợp lệ input, authentication, authorization và SQL injection prevention.
2. Xây dựng phạm vi truy vấn đúng **subject – action – resource – context**, sử dụng RBAC, ABAC, ownership/ACL/ReBAC, field-level và tenant isolation.
3. Viết truy vấn SQL hoặc ORM có **authorization predicate trước khi đọc/count/aggregate/paginate**, tránh BOLA/IDOR và việc lọc sau khi dữ liệu đã ra khỏi ranh giới tin cậy.
4. Hiểu lợi ích và giới hạn của **PostgreSQL Row-Level Security (RLS)**, `USING`, `WITH CHECK`, transaction-scoped context, role `BYPASSRLS` và connection pool.
5. Bảo vệ truy vấn liên bảng, list/search, count, facet, cursor pagination, export, bulk mutation, caching, GraphQL resolver và service-to-service access.
6. Thiết kế **read and write authorization**, fail-closed, TOCTOU, audit và bộ negative/integration tests xác minh **không có row, field, aggregate hoặc side effect nào vượt quyền**.

## 1. Query authorization là gì?

Một API cung cấp:

~~~http
GET /api/documents?status=approved
Authorization: Bearer <access-token>
~~~

Server cần biết người gọi là ai, nhưng còn một câu hỏi quan trọng hơn: **Tập document nào được phép tham gia vào truy vấn này?**

Giả sử database chứa:

~~~text
Tenant T-A:
  D-A1 — owner Lan, project P-1, approved
  D-A2 — owner Minh, project P-2, approved

Tenant T-B:
  D-B1 — owner Hoa, project P-9, approved
~~~

Lan là editor của project P-1 tại T-A và không có grant cho P-2/T-B. Một truy vấn chạy được:

~~~sql
SELECT id, title
FROM documents
WHERE status = 'approved';
~~~

sẽ trả nhiều document hơn Lan được đọc. **Query authorization** bảo đảm truy vấn được thực thi trên **tập dòng và trường dữ liệu mà policy cho phép đối với subject/action/context hiện tại**.

Nó không chỉ là thêm một `WHERE tenant_id = ?` vào mọi câu SQL; điều kiện tenant chỉ là **một phần** của quyền. Một tenant có thể có tài liệu riêng theo owner, project, workflow, classification hoặc explicit share.

### Khác với một phép kiểm tra ID cụ thể

Khi `GET /documents/D-A1`, server có thể resolve object rồi hỏi PDP xem Lan có quyền đọc không. Nhưng `GET /documents?limit=50` không có một object ID cố định trước truy vấn. **Phải xác định một tập đối tượng được phép**, thường thông qua predicate trong truy vấn, precomputed authorized set hoặc cơ chế tương đương.

### Ba kết quả phải bảo vệ

**Không chỉ body**:

- **Row set:** document nào xuất hiện; có tồn tại object bí mật không?
- **Field projection:** được thấy `title`, `status` hay cả `riskNote`, `salary`?
- **Derived data:** `COUNT`, facet, tổng tiền, top owner, sort order, ETag, search snippet, pagination cursor.

Nếu API không trả row ngoài quyền nhưng trả `total=127` từ toàn DB, authorization vẫn có thể rò rỉ thông tin.

## 2. Phân biệt bốn lớp kiểm soát

| Lớp | Câu hỏi | Ví dụ | Chưa bảo vệ được |
| --- | --- | --- | --- |
| **Authentication** | Ai đang gọi? | Verify session của Lan | Lan được đọc D-A2? |
| **Input validation** | Query parameter có đúng format? | `limit` là số 1–100 | Lan được đếm mọi row? |
| **SQL injection prevention** | Tham số có được bind an toàn? | Prepared statement | Query có trả tài liệu T-B? |
| **Query authorization** | Row/field/aggregate nào được phép tham gia và trả về? | Tenant + role + ACL + classification | Không tự đảm bảo quota, rate/consistency |

Ví dụ sau **tránh SQL injection**, nhưng **không đạt authorization**:

~~~sql
SELECT id, title
FROM documents
WHERE id = :untrusted_document_id;
~~~

Prepared parameter ngăn client sửa cấu trúc SQL; **nó không xác định client có quyền trên ID được chọn**.

Một ví dụ khác:

~~~ts
// KHÔNG AN TOÀN: input hợp lệ và query vẫn vượt quyền.
const limit = Math.min(Number(req.query.limit) || 20, 100);
const documents = await db.document.findMany({
  take: limit
});
return res.json(documents);
~~~

Validate `limit` là cần thiết, nhưng `findMany` chưa có tenant/object scope và có thể serialize field nhạy cảm.

## 3. Subject – Action – Resource – Context trong truy vấn

Hãy mô hình hóa câu hỏi:

~~~text
Subject:
  actorId = user-lan
  membership tại tenant T-A = active
  role = editor của project P-1

Action:
  document.list
  hoặc document.read / document.search / document.export

Resources:
  tập document theo tenant T-A,
  project P-1, object ACL/ownership, field visibility

Context:
  verified tenant = T-A
  device/session/purpose hợp lệ
  classification = normal
  document.deletedAt = null
  policy version và thời điểm query
~~~

### Một phép Permit trên route không chứng minh Permit trên mọi row

Người dùng có permission `document.list` có thể được **gọi endpoint danh sách**, nhưng endpoint phải giới hạn **row nào người đó được xem**.

~~~text
routeAllowed(user-lan, document.list) = true

KHÔNG SUY RA:
  canRead(user-lan, everyDocumentInDatabase) = true
~~~

Nếu danh sách được thiết kế chỉ trả tài liệu mà user có quyền đọc, policy phải định nghĩa rõ quan hệ giữa `document.list` và `document.read` trên từng object, không trộn chúng ngầm.

### Authorization là giao của những điều kiện bắt buộc

Trong chính sách minh họa:

\[
\operatorname{Visible}(u,d,c)
=\operatorname{Authenticated}(u)
\land\operatorname{Member}(u,d.tenant)
\land\operatorname{TenantMatch}(c,d)
\land\operatorname{RoleAllowsRead}(u,d)
\land\operatorname{ObjectAllowsRead}(u,d)
\land\operatorname{ClassificationAllows}(u,d,c)
\land\neg\operatorname{ExplicitDeny}(u,d,c)
\]

Không thay bằng:

~~~text
isAdmin OR sameTenant OR knowsDocumentId
~~~

trừ khi đây thật sự là policy có thẩm quyền, đã phân tích rủi ro, ghi rõ **phạm vi và ngoại lệ**. Một điều kiện `sameTenant` đơn lẻ thường chưa đủ cho multi-project hoặc tài liệu private.

## 4. Query authorization cần thực thi ở đâu?

~~~mermaid
flowchart TD
    C["Browser / API client"] --> G["Gateway / Authentication"]
    G --> EP["API endpoint / PEP: canonical action"]
    EP --> PIP["PIP: membership, roles, ACL, resource facts"]
    PIP --> PDP["PDP: policy / authorized query scope"]
    PDP --> Q{"Can construct safe authorized query?"}
    Q -->|"No / unknown / failure"| DENY["Deny / fail closed"]
    Q -->|"Yes"| REPO["Repository: authorized predicates & columns"]
    REPO --> DB["DB: tenant keys, RLS, transaction guards"]
    DB --> DTO["Server projection, count and pagination"]
    DTO --> C
~~~

**PEP** quyết định có thực thi và chỉ chấp nhận kết quả đã tuân policy. **PDP** xác định action/row/field conditions. **PIP** cung cấp membership, ownership, project relations, classification và explicit denies từ nguồn tin cậy. **PAP** quản lý version/cấu hình chính sách.

Trong thiết kế thực, một phần PDP có thể chạy trong database RLS; repository có thể tạo predicate từ policy; một service chuyên trách có thể trả authorized resource IDs. Quan trọng là **không có đường query nào bỏ qua các điều kiện bắt buộc**.

### Defense in depth thay vì một “magic middleware”

- Gateway xác thực token và có thể kiểm coarse-grained API scope.
- Handler xác định **canonical action**, verified tenant và schema query parameters.
- Service/PDP tính **tập resource/field được phép**.
- Repository đưa điều kiện quyền vào query/transaction.
- Database RLS/constraints có thể ngăn lỗi tại tầng repository.
- Response DTO chỉ chứa field đã được policy cấp.

**Không có quyền chỉ vì query được thực thi bởi một service account DB mạnh.** Database credential chỉ định khả năng kỹ thuật của service; domain authorization còn xét subject và resource thật.

## 5. Vì sao lọc tại client hoặc sau truy vấn rất dễ lỗi?

Anti-pattern:

~~~ts
const allDocuments = await db.document.findMany();
return res.json(allDocuments);
// Browser sẽ tự lọc theo currentTenant / owner.
~~~

Tại thời điểm server trả response, dữ liệu đã rời khỏi ranh giới đáng tin: client có thể sửa JavaScript, mở DevTools hoặc gửi request không qua UI.

Lọc sau khi truy vấn tại backend cũng có giới hạn:

~~~ts
// Chưa bảo vệ count, pagination, memory/log exposure.
const page = await db.document.findMany({ take: 20 });
const visible = page.filter(d => canRead(actor, d));
return res.json(visible);
~~~

Các vấn đề:

1. Lấy 20 dòng toàn DB trước rồi lọc có thể cho **trang rỗng giả** dù tài liệu hợp lệ nằm ngoài 20 dòng đầu.
2. `total` từ query gốc có thể lộ số dòng không được phép xem.
3. Dữ liệu nhạy cảm có thể đã được đưa vào log/cache/trace hoặc xử lý bởi code ngoài phạm vi tin cậy.
4. Sắp xếp và phân trang dựa trên tập chưa lọc có thể làm lộ tương quan hoặc xáo trộn thứ tự.
5. Một endpoint mới quên gọi `filter` tạo BOLA hàng loạt.

### Khi post-filter có thể xuất hiện?

Một số ABAC phức tạp không biểu diễn hoàn toàn được bằng SQL. Có thể dùng **coarse prefilter an toàn** rồi **PDP xét từng object** trước khi trả, nhưng:

- Không được trả/báo count/aggregate từ tập chưa được phép.
- Phải tính pagination theo **authorized set** (hoặc dùng contract paging rõ).
- Không để các trường sensitive rò qua các bước trung gian hoặc dịch vụ khác.
- Không bỏ qua đánh giá field-level sau filtering.
- Thừa nhận chi phí hiệu năng và xác định consistency/caching.

**Ưu tiên đẩy được càng nhiều điều kiện quyền chính xác xuống nguồn dữ liệu càng tốt**; không tuyên bố chỉ cần SQL WHERE là giải quyết mọi thuộc tính policy.

## 6. Threat model: query có thể rò dữ liệu qua những đường nào?

| Kiểu lỗi | Query hoặc ứng dụng | Hậu quả |
| --- | --- | --- |
| **BOLA/IDOR** | `WHERE id=:id` không kiểm owner/tenant | Đọc object khác quyền |
| **Broken function authorization** | Viewer gọi `/admin/export` | Gọi query/operation không được phép |
| **Cross-tenant access** | `SELECT *` thiếu tenant predicate | Lộ dữ liệu khách hàng khác |
| **Field-level leak** | Serialize raw entity sau `WHERE` | Lộ `riskNote`, `salary` |
| **Insecure aggregation** | `COUNT(*)` trên mọi tenant | Lộ quy mô, trạng thái nghiệp vụ |
| **JOIN leakage** | Join bảng child không ràng buộc tenant | Lộ attachment/owner liên tenant |
| **Search index mismatch** | Index thiếu ACL hoặc stale | Snippet/candidate/total rò dữ liệu |
| **Bulk operation** | Một Permit cho cả danh sách IDs | Sửa/xóa record trái quyền |
| **RLS bypass** | Connection role có `BYPASSRLS` hoặc owner | Row policy không được áp |
| **Cache leakage** | Cache theo query text, không actor/tenant | Trả kết quả quyền cao cho viewer |
| **Stale role/ACL** | Query dùng decision cache cũ | Read sau revoke |
| **TOCTOU** | Check trước, UPDATE theo ID sau | Commit trái quyền |
| **Query parameter injection** | Caller tự chọn field/sort/table | Chạm cột/bảng không được phép |
| **Timing/existence oracle** | Khác biệt lỗi hoặc latency | Suy đoán object bí mật |

**Nhiều lớp bảo vệ hỗ trợ nhau:** bind parameter chống SQL injection, scoped predicate/RLS chống rò row, projection chống rò field, API authorization chống gọi chức năng trái quyền, transaction/version chống ghi trái quyền khi dữ kiện đổi.

## 7. Một ví dụ SQL: sai và đúng

Giả sử tài liệu được phép đọc nếu:

- Actor có membership active trong tenant của document.
- Actor có role `reader` hoặc `editor` tại tenant.
- Document thuộc chính actor **hoặc** có grant đọc explicit còn active.
- Document có classification `normal` và chưa bị soft delete.

Không an toàn:

~~~sql
SELECT id, title, status
FROM documents
WHERE id = :document_id;
~~~

Điều kiện đầy đủ hơn cho một document:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.deleted_at IS NULL
  AND d.classification = 'normal'
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :authenticated_actor_id
      AND ra.status = 'active'
      AND ra.role_id IN ('reader', 'editor')
  )
  AND (
    d.owner_id = :authenticated_actor_id
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.user_id = :authenticated_actor_id
        AND g.status = 'active'
    )
  );
~~~

Đây là **policy ví dụ**. Không tự gán mọi role editor quyền đọc tài liệu restricted. Khi hệ thống có project membership/ReBAC, case/step-up hoặc explicit deny, phải bổ sung predicate hoặc dùng cơ chế policy phù hợp trước khi trả response.

### Vì sao dùng `EXISTS` thay vì JOIN tất cả role/grant?

Nếu user có nhiều role hoặc nhiều grant, JOIN trực tiếp có thể **nhân bản row** và làm `COUNT`/pagination sai. `EXISTS` chỉ xác minh sự tồn tại của permission không làm tăng số row nguồn.

### Dữ kiện từ đâu?

`:authenticated_actor_id` phải đến từ authentication adapter đã verify token/session; `:verified_tenant_id` là ngữ cảnh được xác minh với actor và resource. `:document_id` là input untrusted **dùng để chọn candidate**, không phải căn cứ quyền. Parameter binding dùng driver chuẩn, không nối chuỗi SQL.

## 8. Một schema data-access mẫu đa tenant

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft','pending','approved','archived')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    deleted_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE document_attachments (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_docs_tenant_project_status
  ON documents(tenant_id, project_id, status, id);
CREATE INDEX idx_doc_read_grants_actor
  ON document_read_grants(tenant_id, user_id, status, document_id);
~~~

### Composite foreign keys quan trọng

`document_attachments(tenant_id, document_id)` tham chiếu `documents(tenant_id,id)` để một attachment `T-A` không tự gắn vào document `T-B`. Hệ thống có ID unique toàn platform vẫn nên kiểm tenant/resource consistency, nhất là qua JOIN.

### Hạn chế của schema

- FK không khẳng định actor có quyền read/edit.
- Khóa tenant không tự giải quyết role/ACL/classification.
- `tenant_role_assignments` chỉ là dữ liệu; policy phải quyết định permission nào thuộc role nào.
- `expires_at` của grant phải được kiểm ở query nếu có; một row active đã quá hạn **không phải grant còn hiệu lực**.
- Nếu có explicit denies, inheritance hoặc contextual grants thì cần bảng/nguồn dữ liệu và rule bổ sung.

## 9. Tạo một tập row được phép làm nền cho mọi phép toán

Một cách suy nghĩ hữu ích là định nghĩa **authorized relation**: tập document mà actor được phép read theo policy hiện tại.

~~~sql
WITH authorized_documents AS (
  SELECT d.tenant_id, d.id, d.title, d.status, d.project_id
  FROM documents AS d
  JOIN tenant_memberships AS m
    ON m.tenant_id = d.tenant_id
   AND m.user_id = :authenticated_actor_id
   AND m.status = 'active'
  WHERE d.tenant_id = :verified_tenant_id
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND EXISTS (
      SELECT 1
      FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = m.user_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
    AND (
      d.owner_id = :authenticated_actor_id
      OR EXISTS (
        SELECT 1
        FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :authenticated_actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
)
SELECT id, title, status
FROM authorized_documents
ORDER BY id
LIMIT :page_size;
~~~

**Lưu ý về ngữ nghĩa:** CTE chỉ thể hiện ví dụ đơn giản, và database optimizer có thể inline/biến đổi CTE theo phiên bản. Ý nghĩa bảo mật đến từ **các predicate thực sự áp vào tập dữ liệu**, không phải CTE là một “security fence” tuyệt đối.

### Một invariant quan trọng

Mọi bước trả ra dữ liệu hay tổng hợp phải áp dụng trên **authorized relation phù hợp với action**:

~~~text
authorized_rows = evaluate_policy(actor, action, tenant, context)

rows       = filter(authorized_rows, user_filters)
count      = COUNT(filter(authorized_rows, user_filters))
facets     = GROUP_BY(filter(authorized_rows, user_filters))
page       = paginate(sort(filter(authorized_rows, user_filters)))
field DTO  = project_allowed_fields(page)
~~~

Nếu page đúng nhưng count lấy từ toàn bộ `documents`, invariant bị phá vỡ.

## 10. RLS tại database: một lớp phòng vệ mạnh

PostgreSQL **Row-Level Security (RLS)** có thể áp chính sách hàng ở database, không phụ thuộc mọi repository nhớ thêm tenant predicate.

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
~~~

Ví dụ policy SELECT dựa vào context do ứng dụng tin cậy đặt trong transaction:

~~~sql
CREATE POLICY document_read_policy
ON documents
FOR SELECT
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = documents.tenant_id
      AND m.user_id = NULLIF(current_setting('app.actor_id', true), '')
      AND m.status = 'active'
  )
  AND (
    owner_id = NULLIF(current_setting('app.actor_id', true), '')
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS g
      WHERE g.tenant_id = documents.tenant_id
        AND g.document_id = documents.id
        AND g.user_id = NULLIF(current_setting('app.actor_id', true), '')
        AND g.status = 'active'
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
  AND classification = 'normal'
  AND deleted_at IS NULL
);
~~~

**Quan trọng:** Đây là **minh họa một phần chính sách**. Nó chưa gắn role/permission catalog, explicit deny, step-up, project relation hay per-field masking. Còn phải bảo vệ việc user có thể truy vấn các bảng grant/membership theo DB privileges/RLS; database role của app chỉ nên có các quyền cần thiết. Một predicate đúng về cú pháp không tự đảm bảo mọi policy nghiệp vụ.

### Vì sao `FORCE ROW LEVEL SECURITY`?

Trong PostgreSQL, table owner có thể bypass RLS trừ khi dùng `FORCE ROW LEVEL SECURITY`; role có `BYPASSRLS` hoặc superuser vẫn có thể bypass. Vì vậy:

- Runtime app nên dùng **non-superuser, non-BYPASSRLS** role.
- Không dùng connection của migration/DB admin làm runtime query của user.
- Kiểm quyền/ownership của bảng, views và SECURITY DEFINER functions.
- Bảo đảm các query qua connection pool chạy dưới đúng context, không lẫn user.

### RLS không thay field-level authorization

RLS giới hạn **row**; user vẫn có thể đọc `risk_note` nếu DB/SQL layer cấp quyền cột và SELECT nó. Cần column grants, view, projection hoặc policy tại server tương ứng.

## 11. RLS context, transaction và connection pooling

Một lỗi nguy hiểm là đặt `tenant_id` hoặc `actor_id` ở **session-level** trên connection dùng chung, rồi trả connection về pool. Request sau có thể nhận lại connection giữ context của request trước.

### Gắn context chỉ trong transaction hiện tại

~~~sql
BEGIN;

-- set_config(..., true) đặt LOCAL cho transaction.
-- Tham số phải lấy từ authn + verified tenant context.
SELECT set_config('app.actor_id', :authenticated_actor_id, true);
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title, status
FROM documents
WHERE status = 'approved'
ORDER BY id
LIMIT :page_size;

COMMIT;
~~~

Nếu transaction rollback, context local cũng kết thúc. Không giả định `SET LOCAL` có hiệu lực qua nhiều transaction/connection trong pool.

### Kịch bản dễ lỗi

~~~text
Request A: actor=Lan, tenant=T-A
  connection #3: SET app.tenant_id='T-A'  (session-scope)
  SELECT ...
  return connection to pool

Request B: actor=Hoa, tenant=T-B
  connection #3 còn app.tenant_id='T-A'
  SELECT ...
  => Có thể query theo tenant sai nếu không set/reset an toàn.
~~~

### Checklist RLS context

- Dùng transaction-scoped context, set **trước mọi query được bảo vệ** trong transaction đó.
- Lấy actor/tenant từ **verified server context**, không dùng header/body client trực tiếp.
- Không chia sẻ cùng transaction/connection đang chứa context của user A cho user B.
- Kiểm các mode của connection pool (session/transaction pooling) và lệnh qua pooler.
- Không để raw SQL endpoint cho client chạy `SET app.actor_id` tùy ý.
- Mặc định deny nếu `current_setting(..., true)` không có giá trị hợp lệ.
- Test với nhiều tenant chạy đồng thời, rollback, retry và reconnect.

**Giới hạn tin cậy quan trọng:** PostgreSQL custom settings như `app.actor_id` **không tự được ký hoặc bảo vệ trước DB client có toàn quyền gửi SQL với chính DB role**. RLS dựa vào các setting này chỉ đáng tin khi ứng dụng/DB boundary ngăn user tùy ý chạy SQL hoặc giả mạo setting; với kiến trúc cho untrusted SQL, phải dùng DB identity/security model khác. RLS là lớp phòng vệ tốt, **không tự chữa lỗi SQL injection cho phép chạy arbitrary SQL**.

### Những thứ cần review ngoài RLS policy

Policies có thể truy vấn bảng khác (membership/grant). DB role thực thi policy cần quyền phù hợp với bảng được tham chiếu hoặc hàm được thiết kế có chủ đích. **SECURITY DEFINER**, view chạy theo quyền owner, trigger và function có thể mở rộng quyền không mong muốn; cần quản lý ownership, `search_path`, object privileges và khả năng bypass riêng. Với RLS phức tạp, kiểm thử theo **role thật của runtime**, không chỉ superuser.

## 12. RLS cho UPDATE/INSERT: `USING` và `WITH CHECK`

RLS không chỉ bảo vệ đọc. Khi sửa hoặc tạo row, phải kiểm cả **row hiện có** và **row mới**:

- `USING` quyết định **row nào đủ điều kiện được thao tác** (với SELECT/UPDATE/DELETE).
- `WITH CHECK` quyết định **row mới sau INSERT/UPDATE có được chấp nhận** hay không.

Ví dụ policy UPDATE chỉ cho owner sửa document đúng tenant, status draft và classification normal:

~~~sql
CREATE POLICY document_update_policy
ON documents
FOR UPDATE
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
  AND classification = 'normal'
  AND deleted_at IS NULL
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
  AND owner_id = NULLIF(current_setting('app.actor_id', true), '')
  AND status = 'draft'
  AND classification = 'normal'
  AND deleted_at IS NULL
);
~~~

Đây là **minimum object/status guard**, chưa kiểm permission `document.updateContent`, role membership và các điều kiện policy khác. Đồng thời, quyền SELECT policy/DB privileges có thể ảnh hưởng UPDATE trong một số câu SQL; hãy test theo role app và query thực.

### Vì sao cả hai đều cần?

Nếu thiếu `WITH CHECK`/policy ghi phù hợp, UPDATE có thể thay `tenant_id`, `owner_id` hoặc `status` sang trạng thái không được phép. Nếu chỉ có `WITH CHECK` mà thiếu giới hạn row cũ, caller có thể thao tác row ngoài scope tùy policy.

**RLS không tự giới hạn danh sách cột được UPDATE.** Một policy cho phép owner sửa `title` có thể vẫn để lộ lối thay `owner_id` hoặc `status` nếu app SQL/column privileges không hạn chế; dùng **field allowlist**, UPDATE statement chỉ cập nhật cột hợp lệ và command riêng cho transfer/approve.

### UPDATE khác DELETE và INSERT

DELETE kiểm row cũ theo `USING`; không có row mới để áp `WITH CHECK`. Với INSERT, `WITH CHECK` bảo vệ row được tạo. **Không dùng một policy SELECT rộng làm quyền ghi tự động**.

### Tránh overtrust vào tổ hợp policy

PostgreSQL có permissive và restrictive policies; nhiều permissive policies có thể kết hợp theo OR. Nếu thêm một policy permissive quá rộng, hàng có thể được phép dù policy chặt khác không match. Phải hiểu tổ hợp chính sách, role, command và test các nhánh cấp quyền/deny. **Đặt tên policy “strict” không chứng minh nó thắng các allow khác**.

## 13. Authorization-aware list và count

Endpoint:

~~~http
GET /api/documents?status=approved&limit=20&offset=0
~~~

Nếu trả:

~~~json
{
  "items": [{"id":"D-A1","title":"Tài liệu của Lan"}],
  "total": 148
}
~~~

trong khi Lan chỉ có một tài liệu được phép xem, `total=148` có thể là dữ liệu trái quyền.

### Đếm trên cùng authorized relation

~~~sql
WITH visible AS (
  SELECT d.id, d.title, d.status
  FROM documents AS d
  JOIN tenant_memberships AS m
    ON m.tenant_id = d.tenant_id
   AND m.user_id = :actor_id
   AND m.status = 'active'
  WHERE d.tenant_id = :tenant_id
    AND d.status = :validated_status
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND (
      d.owner_id = :actor_id
      OR EXISTS (
        SELECT 1
        FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
    AND EXISTS (
      SELECT 1
      FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = :actor_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
)
SELECT COUNT(*) AS authorized_total
FROM visible;
~~~

**Không đếm `documents` toàn DB trước rồi chỉ lọc `items` sau.** `COUNT`, pagination total, facet counts, “has more”, search suggestion counts và uniqueness hints đều cần policy.

### Hai query độc lập có thể lệch snapshot

Nếu chạy COUNT và SELECT page riêng trong lúc ACL/document thay đổi, `total` và `items` có thể lệch. Có thể dùng transaction với isolation phù hợp hoặc contract **eventually consistent** rõ. Count không khớp không luôn là leak, nhưng phải chứng minh cả hai query đều dùng **cùng logic authorization**.

## 14. Aggregation, GROUP BY và báo cáo

Query tổng hợp có thể tiết lộ dữ liệu mặc dù không trả row gốc:

~~~sql
-- RỦI RO: người dùng biết bao nhiêu document restricted ở T-B.
SELECT tenant_id, status, COUNT(*)
FROM documents
GROUP BY tenant_id, status;
~~~

Nếu user chỉ được xem các tài liệu có owner/ACL và role tương ứng, hãy tính aggregate trên tập đó:

~~~sql
WITH visible AS (
  SELECT d.tenant_id, d.id, d.status
  FROM documents AS d
  WHERE d.tenant_id = :verified_tenant_id
    AND d.deleted_at IS NULL
    AND d.classification = 'normal'
    AND EXISTS (
      SELECT 1 FROM tenant_memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = :actor_id
        AND m.status = 'active'
    )
    AND EXISTS (
      SELECT 1 FROM tenant_role_assignments AS ra
      WHERE ra.tenant_id = d.tenant_id
        AND ra.user_id = :actor_id
        AND ra.status = 'active'
        AND ra.role_id IN ('reader','editor')
    )
    AND (
      d.owner_id = :actor_id
      OR EXISTS (
        SELECT 1 FROM document_read_grants AS g
        WHERE g.tenant_id = d.tenant_id
          AND g.document_id = d.id
          AND g.user_id = :actor_id
          AND g.status = 'active'
          AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
      )
    )
)
SELECT status, COUNT(*) AS authorized_count
FROM visible
GROUP BY status
ORDER BY status;
~~~

**Không sao chép một query aggregate với policy lỏng hơn** rồi tuyên bố tương đương query đọc. Cả hai phải dùng cùng authorization source/predicate contract, kể cả explicit deny và ABAC khi có.

### Analytics có thể có chính sách khác đọc từng row

Một tổ chức có thể cho nhà phân tích xem số liệu **đã tổng hợp, đủ lớn và được kiểm privacy** mà không được đọc các row nguồn. Đó là **permission aggregation riêng**, có rule về nhóm nhỏ, purpose, k-anonymity/noise nếu cần; không phải việc bỏ qua row authorization do “chỉ trả COUNT”.

**Không mặc định `report.aggregate` cho phép query mọi tenant.** Mỗi dataset, dimension, time range, bucket và phép tính cần policy.

## 15. Facets, autocomplete và search suggestions

Một API search thường trả:

~~~json
{
  "items": [{"id":"D-A1","title":"Kế hoạch"}],
  "total": 1,
  "facets": {
    "status": [{"value":"approved","count":1}],
    "owner": [{"value":"Lan","count":1}]
  },
  "suggestions": ["Kế hoạch"]
}
~~~

**Mọi trường này đều là output cần authorization**:

- `items` chỉ lấy rows mà actor được phép đọc.
- `total` chỉ đếm tập được phép.
- `facets` và `suggestions` không lấy từ toàn bộ index/private documents.
- `snippet` và highlight không chứa trường bị mask.
- `sort` không cho phép dùng giá trị field restricted làm thứ tự ngầm tiết lộ.

### Search index và DB authorization không tự đồng bộ

Elasticsearch/OpenSearch hoặc công cụ tìm kiếm khác có thể lưu bản copy dữ liệu và ACL cũ. Nếu DB đã revoke mà index chưa cập nhật, search API có thể trả `title`/snippet đã bị thu hồi. Các lựa chọn:

1. Đưa verified tenant, object scope và ACL/version filters vào search query.
2. Recheck candidates qua authoritative PDP/DB trước khi trả.
3. Định nghĩa consistency/revocation SLA và invalidation/reindex strategy.
4. Không index restricted fields nếu không cần.
5. Giới hạn highlight, suggestions, aggregations và count cùng policy.

**Nếu chỉ recheck page candidates sau khi search engine đã tính total/facets trên toàn index, leak vẫn có thể tồn tại.** Khi không thể trả con số đúng phạm vi, cân nhắc bỏ `total`/facets hoặc thay đổi contract.

## 16. JOIN và quyền trên quan hệ cha–con

Một document có nhiều attachment:

~~~text
T-A:
  D-A1 -> F-A1, F-A2

T-B:
  D-B9 -> F-B1
~~~

Một query không an toàn:

~~~sql
SELECT d.id, a.id, a.storage_key
FROM documents AS d
JOIN document_attachments AS a
  ON a.document_id = d.id
WHERE d.id = :requested_document_id;
~~~

Nếu ID chỉ unique **bên trong tenant**, điều kiện JOIN thiếu tenant có thể ghép attachment của tenant khác. Dù document được đọc, user chưa chắc được phép thấy storage key hoặc attachment restricted.

### JOIN đúng tenant, rồi kiểm quyền attachment

~~~sql
SELECT d.id AS document_id,
       a.id AS attachment_id
FROM documents AS d
JOIN document_attachments AS a
  ON a.tenant_id = d.tenant_id
 AND a.document_id = d.id
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.deleted_at IS NULL
  AND a.classification = 'normal'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :actor_id
      AND m.status = 'active'
  )
  AND (
    d.owner_id = :actor_id
    OR EXISTS (
      SELECT 1 FROM document_read_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.user_id = :actor_id
        AND g.status = 'active'
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
  AND EXISTS (
    SELECT 1 FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :actor_id
      AND ra.status = 'active'
      AND ra.role_id IN ('reader','editor')
  );
~~~

**Lưu ý:** Query này mới kiểm quan hệ cha và classification đơn giản; nếu attachment có ACL riêng, legal hold, sharing hoặc yêu cầu role `attachment.read` thì phải thêm điều kiện. `storage_key` là internal field, không nhất thiết nên trả cho browser.

### Nested data không được kế thừa quyền vô điều kiện

Một API GraphQL `document { owner { email }, attachments { downloadUrl } }` có thể cần quyền trên:

- Document root.
- Thông tin cá nhân của owner.
- Từng attachment/field.
- Phát signed URL và hoạt động download.

Không vì query root được Permit mà mọi nested resolver được trả raw data.

## 17. Sorting và pagination phải dựa trên tập được phép

Sai:

~~~text
1. SELECT 20 rows đầu trong DB.
2. Loại rows ngoài quyền.
3. Trả page còn 3 items và total của toàn DB.
~~~

Đúng theo logic:

~~~text
1. Xác thực actor và canonical list/search action.
2. Tạo authorized set theo current policy.
3. Áp business filters hợp lệ vào authorized set.
4. Sort theo cột được phép sử dụng.
5. Áp LIMIT/OFFSET hoặc keyset cursor.
6. Projection thành DTO field-level và trả metadata được phép.
~~~

### Offset pagination

~~~sql
SELECT id, title, status
FROM authorized_document_view
WHERE status = :validated_status
ORDER BY created_at DESC, id DESC
LIMIT :page_size OFFSET :offset;
~~~

`authorized_document_view` là **tên logic minh họa** cho authorized relation đã được bảo đảm bằng RLS/predicate, không phải view tự tồn tại từ schema ở mục 8. Để áp dụng thật, tạo view/CTE/repository query tương ứng.

### Keyset/cursor pagination

~~~sql
-- Minh họa keyset, vẫn cần áp authorization vào cùng row set.
SELECT d.id, d.title, d.created_at
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND (d.created_at, d.id) < (:cursor_created_at, :cursor_id)
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM document_read_grants AS g
    WHERE g.tenant_id = d.tenant_id
      AND g.document_id = d.id
      AND g.user_id = :authenticated_actor_id
      AND g.status = 'active'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
~~~

**Ví dụ keyset này chỉ cho explicit grant**, chưa bao gồm owner/role/expiry/ABAC. Nó minh họa vị trí cursor, không phải policy hoàn chỉnh; trong hệ thật phải dùng cùng authorized predicate chuẩn.

### Cursor không phải authority

Nếu cursor encode `lastId`, `tenantId`, `sortKey` hoặc filter, **không tin cursor để cấp tenant/resource**. Cursor nên có integrity/binding với actor, tenant, action, policy/filter/version và TTL phù hợp; dù có cursor được ký, server vẫn phải kiểm quyền hiện hành.

### Ordering có thể tiết lộ bí mật

Nếu user không được đọc `salary` nhưng được `ORDER BY salary` rồi xem thứ tự nhân viên, đây có thể là side channel. Chỉ cho sort/filter theo **field có quyền sử dụng** theo policy, không coi ORDER BY là vô hại.

## 18. Query parameter phải đi qua allowlist

Các API dữ liệu thường cho client chọn:

~~~http
GET /documents?sort=createdAt&direction=desc&fields=id,title
~~~

Nếu backend đưa raw parameter vào tên cột/table/order:

~~~ts
// KHÔNG AN TOÀN: SQL identifier không thể được bảo vệ
// bằng cách bind toàn bộ chuỗi ORDER BY giống value parameter.
const sql = "SELECT * FROM documents ORDER BY " + req.query.sort;
~~~

thì vừa có nguy cơ injection vừa có thể cho truy cập/sort theo field restricted.

### Mapping field và sort key ở server

~~~ts
const ALLOWED_SORT_KEYS = {
  createdAt: "d.created_at",
  title: "d.title"
} as const;

type SortKey = keyof typeof ALLOWED_SORT_KEYS;

function getSortKey(value: unknown): SortKey {
  if (value === "createdAt" || value === "title") return value;
  throw new Error("INVALID_SORT_KEY");
}

function getSortDirection(value: unknown): "ASC" | "DESC" {
  if (value === "asc") return "ASC";
  if (value === "desc") return "DESC";
  throw new Error("INVALID_SORT_DIRECTION");
}

function buildOrderBy(key: SortKey, direction: "ASC" | "DESC"): string {
  // Identifier/keyword chỉ được chọn từ constants của server.
  return ALLOWED_SORT_KEYS[key] + " " + direction + ", d.id ASC";
}
~~~

**Đây là builder chỉ cho ORDER BY**, không phải toàn bộ truy vấn được cấp quyền. Với field-level policy phức tạp, cần kiểm **actor có quyền sort theo key đó**; allowlist toàn hệ thống chưa đủ.

### Input từ client chỉ là bộ lọc hẹp hơn

Giả sử user được đọc `project P-1`. Client yêu cầu `project=P-2`:

~~~text
authorized_scope = project P-1
user_filter = project P-2
query_result = intersection(scope, filter) = empty
~~~

**Không được** thay authorized scope bằng filter client đề nghị. User filter là điều kiện **thêm vào**, không phải quyền mới.

## 19. Các dạng điều kiện quyền cần được kết hợp chính xác

Một quyền đọc document có thể tới từ **owner**, **ACL**, **project relationship**, hoặc **delegated grant**. Trong policy có nhiều nguồn Allow, cần phân biệt:

~~~text
Common mandatory gates:
  authenticated
  active tenant membership
  correct tenant
  no explicit deny
  classification/context allows

One of legitimate object grants:
  direct owner
  valid read ACL
  active project membership allowing read
  valid delegation from authorized principal
~~~

Một predicate đúng theo logic:

~~~text
CommonGates AND (Owner OR ACL OR ProjectGrant OR Delegation)
~~~

Không an toàn:

~~~text
(CommonGates AND Owner) OR ACL OR ProjectGrant
~~~

vì hai nhánh cuối có thể bypass tenant, membership hoặc explicit deny. Đây là lỗi **thiếu ngoặc logic authorization** có thể xảy ra ngay trong SQL/ORM query builder.

### Explicit deny và deny-by-default

Nếu policy có explicit deny, nó phải được xét theo độ ưu tiên đã định. Không tạo rule:

~~~text
owner == user => Permit, bất kể legalHold hoặc explicitDeny
~~~

trừ khi đó thực sự là exception có thẩm quyền. Với deny precedence, **không được biến lỗi PIP “không load được deny” thành giả định “không có deny”**.

### Đừng nhầm owner với writer cho mọi action

Owner của document có thể được đọc, nhưng không tự được approve, delete, export hoặc thay tenant. **Mỗi canonical action có authorized relation/predicate riêng**, không tái sử dụng `document.read` một cách mù quáng cho mutation.

## 20. Field-level query authorization và projection

Một query có row được phép nhưng field không được phép vẫn có thể rò:

~~~sql
-- RỦI RO: trả raw entity và các cột restricted.
SELECT * FROM documents
WHERE tenant_id = :tenant_id AND id = :document_id;
~~~

Ví dụ policy:

| Field | Viewer | Editor owner | Auditor có case |
| --- | --- | --- | --- |
| `id`, `title`, `status` | Có nếu object scope đạt | Có | Có theo case |
| `owner_id` | Theo policy | Theo policy | Có thể mask |
| `risk_note` | Không | Không mặc định | Chỉ khi case/step-up/obligation |
| `bank_account` | Không | Không mặc định | Không tự có |
| `internal_authz_reason` | Không | Không | Chỉ security team |

### Field projection sau row authorization

~~~ts
type NormalDocumentView = {
  id: string;
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
};

function toNormalDocumentView(document: {
  id: string;
  title: string;
  status: NormalDocumentView["status"];
  riskNote?: string | null;
  bankAccount?: string | null;
}): NormalDocumentView {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

Đây là projection **chỉ dành cho actor đã được Permit đọc row và được phép đọc các field này**. Không gọi `toNormalDocumentView` để bypass các kiểm tra trước đó. Với dữ liệu cực nhạy cảm, ưu tiên `SELECT id,title,status` từ database ngay từ đầu để giảm bề mặt lộ trong memory/log.

### Filter/aggregate trên field không được phép cũng là access

Người dùng bị cấm đọc `risk_note` không mặc định được:

- `WHERE risk_note LIKE '%fraud%'` rồi đoán tài liệu có thông tin đó.
- `ORDER BY risk_note` để suy thứ tự.
- `COUNT(*) WHERE bank_account IS NOT NULL`.
- `GROUP BY internal_authz_reason`.

Chính sách cần bao phủ **query predicates, sort/group fields** khi chúng có thể tiết lộ thông tin, không chỉ các cột trong SELECT.

## 21. ORM query builder: tránh “scoped” ở một chỗ, unscoped ở chỗ khác

Trong ORM, hai hàm tương tự:

~~~ts
await db.document.findMany({ where: { tenantId } });
await db.document.findUnique({ where: { id } });
~~~

có thể có chính sách khác nhau dù dùng cùng model. Một developer dùng `findUnique` ở API chi tiết mới có thể bỏ qua tenant/owner guards vốn được thêm vào `findMany`.

### Repository API có authority rõ ràng

Thay vì export một repository có hàng chục method raw:

~~~ts
const document = await db.document.findUnique({
  where: { id: request.params.id }
});
~~~

có thể đóng gói:

~~~ts
const document = await authorizedDocumentRepository.readOne({
  principal: trustedPrincipal,
  action: "document.read",
  verifiedTenantId: trustedTenantId,
  documentId: request.params.id
});
~~~

**Không dựa vào tên `authorizedDocumentRepository` để bảo mật**: method phải chứng minh nó gọi PEP/PDP/PIP, dựng query scope từ nguồn tin cậy và trả projection đúng field. Khi có nhiều repository, nên có test/policy coverage kiểm mọi đường query.

### ORM filter không được tự cho vào OR

Không an toàn:

~~~ts
// Ví dụ sai: OR cho phép owner branch không kiểm tenant.
const where = {
  OR: [
    { tenantId: verifiedTenantId, readGrantUserId: actor.id },
    { ownerId: actor.id }
  ]
};
~~~

Một điều kiện an toàn hơn có dạng:

~~~ts
const where = {
  tenantId: verifiedTenantId,
  deletedAt: null,
  classification: "normal",
  OR: [
    { ownerId: actor.id },
    { readGrants: { some: {
      userId: actor.id,
      status: "active"
    } } }
  ]
};
~~~

Đây là **pseudocode dạng Prisma**; cú pháp và schema phải khớp ORM thực. Ngoài tenant/object scope, còn cần kiểm membership, role, expiry, explicit deny và context theo policy. Quan trọng là **common gates nằm ngoài OR**.

## 22. TypeScript: mô hình authorization dữ liệu đáng tin

Ví dụ tiếp theo dùng **policy minh họa** cho danh sách document `normal` của tenant: user có role reader/editor và có quyền qua owner hoặc explicit ACL, không có explicit deny. Các value “verified” phải được lấy từ authentication/PIP, không từ client.

~~~ts
type Role = "reader" | "editor" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  projectId: string;
  title: string;
  status: "draft" | "pending" | "approved" | "archived";
  classification: "normal" | "restricted";
  deletedAt: string | null;
  version: number;
  readGrantUserIds: readonly string[];
  riskNote?: string | null;
};

type VerifiedContext = {
  tenantId: string;
  explicitDeny: boolean | null;
  stepUpVerified: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

type DocumentAction =
  | "document.read"
  | "document.list"
  | "document.updateContent"
  | "document.export";

const READER_ROLES: ReadonlySet<Role> =
  new Set<Role>(["reader", "editor"]);
~~~

### Policy object-level

~~~ts
function decideDocumentRead(input: {
  actor: Actor;
  membership: Membership | null;
  document: DocumentRecord;
  context: VerifiedContext;
}): Decision {
  const { actor, membership, document, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated || !actor.id) {
    return deny("UNAUTHENTICATED");
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }
  if (!membership.roles.some(role => READER_ROLES.has(role))) {
    return deny("READ_PERMISSION_MISSING");
  }
  if (context.explicitDeny !== false) {
    return deny("EXPLICIT_DENY_OR_UNKNOWN");
  }
  if (document.deletedAt !== null) {
    return deny("SOFT_DELETED");
  }
  if (document.classification !== "normal") {
    return deny("CLASSIFICATION_NOT_ALLOWED");
  }
  if (document.ownerId !== actor.id &&
      !document.readGrantUserIds.includes(actor.id)) {
    return deny("OBJECT_RELATION_MISSING");
  }
  return { effect: "Permit", ruleId: "read-normal-doc.v1" };
}
~~~

**Đây là hàm đánh giá một object**, không phải cách tối ưu để lọc hàng triệu row. Tập list/search cần một **authorized query plan** có ngữ nghĩa tương đương; mọi trường hợp có ABAC phức tạp phải được giải quyết bằng policy/engine phù hợp, không tạo một filter SQL “gần đúng” rồi coi là an toàn.

### Cần kiểm function permission trước query

Một user có `document.read` không tự được `document.export` hoặc `document.auditTrail.read`. Trong ví dụ, role reader/editor được dùng cho `document.read`; export cần policy riêng, thậm chí cả dataset-level permissions và field obligations.

## 23. TypeScript: tạo authorized query plan deny-by-default

Giả định repository đã được review hỗ trợ `AuthorizedQueryPlan` do server tạo. Kế hoạch này không phải một JSON object client được phép gửi để đánh dấu quyền.

~~~ts
type AuthorizedReadPlan = {
  readonly action: "document.read";
  readonly actorId: string;
  readonly tenantId: string;
  readonly classification: "normal";
  readonly requiredRoleSet: readonly Role[];
  readonly relation: "owner-or-active-read-grant";
  readonly policyRuleId: string;
};

type PlanResult =
  | { effect: "Permit"; plan: AuthorizedReadPlan }
  | { effect: "Deny"; reasonCode: string };

function buildAuthorizedReadPlan(input: {
  actor: Actor;
  membership: Membership | null;
  context: VerifiedContext;
}): PlanResult {
  const { actor, membership, context } = input;
  if (!actor.authenticated || !actor.id) {
    return { effect: "Deny", reasonCode: "UNAUTHENTICATED" };
  }
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== context.tenantId ||
      membership.status !== "active") {
    return {
      effect: "Deny",
      reasonCode: "TENANT_MEMBERSHIP_INVALID"
    };
  }
  if (!membership.roles.some(role => READER_ROLES.has(role))) {
    return { effect: "Deny", reasonCode: "READ_ROLE_MISSING" };
  }
  if (context.explicitDeny !== false) {
    return { effect: "Deny", reasonCode: "DENY_OR_UNKNOWN" };
  }
  return {
    effect: "Permit",
    plan: {
      action: "document.read",
      actorId: actor.id,
      tenantId: context.tenantId,
      classification: "normal",
      requiredRoleSet: ["reader", "editor"],
      relation: "owner-or-active-read-grant",
      policyRuleId: "read-normal-doc.v1"
    }
  };
}
~~~

**Đây là một “query scope plan” nội bộ để repository tiêu thụ**, không phải authorization token. Nó mô tả các điều kiện phải được dịch thành SQL/ORM một cách thống nhất:

~~~text
tenant = verified tenant
active role reader/editor from authoritative store
no explicit deny
classification = normal
deleted_at IS NULL
owner == actor OR active non-expired grant
~~~

Nếu explicit deny phụ thuộc từng object thay vì chỉ context chung, plan phải có **object-level deny predicate**. **Không thể kết luận đã xét deny cho mọi row chỉ vì `context.explicitDeny=false` ở mức tenant.**

### Bảo đảm plan không bị client sửa

Chỉ tạo plan trong server sau authentication/PIP, không parse raw body thành `AuthorizedReadPlan` và đưa thẳng repository. Một static type của TypeScript **không phải security boundary ở runtime**.

## 24. Repository: một nguồn predicate cho list và count

Để tránh list và count dùng hai policy khác nhau, có thể tạo một SQL WHERE fragment **từ kế hoạch server đã xác minh** và dùng lại trong cùng repository:

~~~ts
type DocumentFilters = {
  status?: "draft" | "pending" | "approved" | "archived";
  limit: number;
};

// Pseudocode: db.query hỗ trợ parameter binding chuẩn.
async function queryAuthorizedDocuments(
  db: TrustedDb,
  plan: AuthorizedReadPlan,
  filters: DocumentFilters
) {
  if (plan.action !== "document.read" ||
      plan.relation !== "owner-or-active-read-grant" ||
      plan.classification !== "normal" ||
      plan.requiredRoleSet.join(",") !== "reader,editor") {
    throw new Error("UNSUPPORTED_AUTHORIZED_PLAN");
  }
  if (!Number.isSafeInteger(filters.limit) ||
      filters.limit < 1 || filters.limit > 100) {
    throw new Error("INVALID_LIMIT");
  }
  const params = {
    tenantId: plan.tenantId,
    actorId: plan.actorId,
    status: filters.status ?? null,
    limit: filters.limit
  };
  // Cả count và page dùng cùng CTE authorized_rows.
  const result = await db.query(
    "WITH authorized_rows AS (" +
    " SELECT d.id, d.title, d.status, d.created_at" +
    " FROM documents d" +
    " WHERE d.tenant_id = :tenantId" +
    " AND d.deleted_at IS NULL" +
    " AND d.classification = 'normal'" +
    " AND EXISTS (SELECT 1 FROM tenant_memberships m" +
    "   WHERE m.tenant_id=d.tenant_id AND m.user_id=:actorId" +
    "     AND m.status='active')" +
    " AND EXISTS (SELECT 1 FROM tenant_role_assignments ra" +
    "   WHERE ra.tenant_id=d.tenant_id AND ra.user_id=:actorId" +
    "     AND ra.status='active'" +
    "     AND ra.role_id IN ('reader','editor'))" +
    " AND (d.owner_id=:actorId OR EXISTS (" +
    "   SELECT 1 FROM document_read_grants g" +
    "   WHERE g.tenant_id=d.tenant_id AND g.document_id=d.id" +
    "     AND g.user_id=:actorId AND g.status='active'" +
    "     AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)))" +
    "), filtered AS (" +
    " SELECT * FROM authorized_rows" +
    " WHERE (:status IS NULL OR status=:status)" +
    ")" +
    " SELECT id, title, status, COUNT(*) OVER() AS authorized_total" +
    " FROM filtered ORDER BY created_at DESC, id DESC" +
    " LIMIT :limit",
    params
  );
  return result;
}
~~~

**Pseudocode chỉ minh họa kiến trúc:** `TrustedDb` là abstraction giả định, cú pháp named parameters phải được driver/adapter hỗ trợ thực. `COUNT(*) OVER()` trả total trên các row đã được authorize/filter **khi page có row**; trang rỗng không trả được total theo cách này. Hệ thống cần query count riêng với **cùng authorized predicate** hoặc response contract hợp lý cho trang rỗng.

**Giới hạn quan trọng:** Query không thực hiện object-level explicit deny nếu business có deny riêng từng document; adapter/repository phải bổ sung vào CTE theo một nguồn policy chung. Query plan không được phát hành nếu không thể chứng minh các predicate phản ánh đầy đủ policy hiện hành.

### Data minimization trong query

`SELECT id,title,status` thay vì `SELECT *`; không đưa `risk_note` hoặc internal ACL data vào response. Nếu DB query chỉ dùng các cột cho policy, không tự serialize các cột đó sang DTO.

### Một bug dễ bỏ sót

Nếu code khác gọi `db.query("SELECT * FROM documents")` trực tiếp, toàn bộ repository contract bị bypass. Cần hạn chế DB privileges, dùng RLS khi thích hợp, test route/service coverage, review raw query và tránh xuất một DB client quyền rộng tới mọi module không kiểm soát.

## 25. Write query authorization: điều kiện tại điểm commit

Đọc đúng chưa đủ: cập nhật/xóa một row phải có **function permission** và **object/tenant/field permission** cho action tương ứng.

Giả sử `document.updateContent` chỉ cho editor active của tenant sửa **title** của document chính mình sở hữu, khi status còn `draft`.

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :authenticated_actor_id
      AND ra.status = 'active'
      AND ra.role_id = 'editor'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

### Những điều được bảo vệ

- **Tenant:** không UPDATE row ngoài verified tenant.
- **Object ownership:** không sửa tài liệu của người khác.
- **Function permission:** role editor là gate cho `document.updateContent` theo policy ví dụ.
- **Resource status:** không sửa approved/archived.
- **Concurrency:** optimistic version chống ghi dựa vào state stale.
- **Field-level write:** statement chỉ sửa `title` và `version`.

**Chỉ chạy SQL sau khi API đã xác thực actor, xác định action đúng và đánh giá các nghĩa vụ/PDP không thể đặt trong SQL** như explicit deny từ service ngoài, step-up hoặc trường hợp delegated permission. Đây không phải một hàm bất kỳ ai gửi SQL đều được gọi.

### Khi UPDATE trả 0 row

Không trả `200 OK` kèm body “updated” giả. Có thể là resource không tồn tại, đã bị xóa, khác tenant, thiếu quyền hoặc conflict version. Chọn `403`/`404`/`409` theo privacy/contract, nhưng **không thêm query tìm nguyên nhân bằng cách tiết lộ object ngoài quyền**.

### DELETE và soft delete là action riêng

`DELETE /documents/:id` hoặc `POST /documents/:id/archive` không được dùng cùng điều kiện chỉ vì editor có updateContent. Cần quyền `document.delete`/`document.archive`, legal hold, retention, owner, SoD và audit riêng; row update/delete phải có điều kiện phù hợp.

## 26. INSERT và UPDATE chuyển quyền sở hữu

Với INSERT:

~~~sql
INSERT INTO documents (
  tenant_id, id, owner_id, project_id,
  title, status, classification
)
SELECT
  :verified_tenant_id,
  :new_document_id,
  :authenticated_actor_id,
  :verified_project_id,
  :validated_title,
  'draft',
  'normal'
WHERE EXISTS (
  SELECT 1 FROM tenant_memberships m
  WHERE m.tenant_id = :verified_tenant_id
    AND m.user_id = :authenticated_actor_id
    AND m.status = 'active'
)
AND EXISTS (
  SELECT 1 FROM tenant_role_assignments ra
  WHERE ra.tenant_id = :verified_tenant_id
    AND ra.user_id = :authenticated_actor_id
    AND ra.status = 'active'
    AND ra.role_id = 'editor'
)
RETURNING tenant_id, id;
~~~

**Truy vấn này chỉ là ví dụ:** `project_id` phải được xác minh thuộc tenant và actor có permission create trong project đó; các quyền không biểu diễn ở đây cần PEP/PDP hoặc điều kiện SQL bổ sung. Client không được chọn owner/tenant bằng `req.body.ownerId` hoặc `req.body.tenantId` rồi ghi thẳng.

### Thao tác chuyển owner không phải sửa nội dung

Không an toàn:

~~~ts
await db.document.update({
  where: { id: params.id },
  data: request.body // có thể chứa ownerId, tenantId, status
});
~~~

Thiết kế tốt tách:

~~~text
document.updateContent       -> chỉ title/description hợp lệ
document.transferOwnership   -> owner cũ, owner mới, tenant, approval
document.changeClassification -> classification/security review
document.approve             -> workflow/SoD/status transition
document.moveAcrossTenant    -> cross-tenant policy rất chặt
~~~

**Field validation không thay quyền action**, và quyền action không thay field allowlist. Với chuyển tenant, cần xét cả permissions nguồn và đích, FK, resource hierarchy và audit; không làm bằng một UPDATE `tenant_id` tùy ý.

## 27. TOCTOU: check rồi query sau có thể tạo sai lệch

~~~text
T1: Lan là owner D-A1 và editor active, status=draft.
T2: API/PDP trả Permit cho document.updateContent.
T3: Admin đổi owner sang Minh hoặc revoke editor role.
T4: Repository chạy UPDATE documents SET title=? WHERE id='D-A1'.
~~~

Nếu tại T4 chỉ dùng ID, API có thể commit ngoài quyền. Đây là **time-of-check/time-of-use**.

### Những cách phòng vệ

| Phương pháp | Mục đích | Caveat |
| --- | --- | --- |
| **Conditional UPDATE/DELETE** | Recheck tenant/owner/status/version tại điểm ghi | Policy external vẫn cần xử lý |
| **Optimistic concurrency** | Tránh ghi đè state/version stale | Version không thay RBAC |
| **Transaction/row locks** | Giữ snapshot/serialize facts liên quan | Không giải quyết IAM ở DB khác tự động |
| **Permission/version stamps** | Kiểm role/grant/policy chưa bị revoke | Cần nguồn version đáng tin |
| **Idempotency key** | Retry không tạo side effect lặp | Không cấp quyền |
| **Transactional outbox** | Chỉ publish event tương ứng transaction commit | Consumer vẫn kiểm provenance/authorization |
| **Reauthorization at use** | Đối chiếu current authority trước action nhạy cảm | Tốn chi phí và cần consistency rõ |

**Không có một lệnh SQL nào tự bảo đảm atomic authorization với mọi external IAM**. Cần định nghĩa consistency model, độ trễ revoke tối đa chấp nhận và điểm chốt quyền, đặc biệt với dữ liệu nhạy cảm.

### Read cũng có TOCTOU

Nếu query lấy danh sách vào memory ở T1 rồi quyền user bị revoke ở T2 trước khi gửi response, model **current authority** có thể yêu cầu revalidation/snapshot phù hợp. Với batch export dài, việc chỉ check lúc start không phải lúc finish/download có thể rò dữ liệu sau revoke.

## 28. Bulk query/mutation và nhiều tài nguyên

Một batch:

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

Nếu `D-A1` được Permit, không vì thế `D-A2` và `D-B9` được archive. **Mỗi item phải được xét theo action/resource/tenant/context**, không dùng một Permit cho toàn bộ danh sách chưa xác minh.

### Hai hợp đồng phổ biến

| Mô hình | Thực hiện | Điểm cần bảo vệ |
| --- | --- | --- |
| **All-or-nothing** | Chỉ commit khi toàn bộ IDs được cấp quyền và conditions còn đúng | Lock/version/transaction, không lộ ID ngoài quyền |
| **Partial success** | Chỉ xử lý item có Permit, trả trạng thái an toàn từng item | Không tiết lộ owner/tenant/existence của item bị Deny |

### SQL minh họa giới hạn tenant và owner

~~~sql
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = ANY(:document_ids)
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'approved'
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
RETURNING d.id;
~~~

**Cảnh báo:** SQL này chưa kiểm permission `document.archive`, role, explicit deny/retention hoặc rule riêng của archive, nên **chỉ là minh họa vị trí predicate**; phải bổ sung đầy đủ và bảo đảm all-or-nothing/partial semantics. `ANY(:document_ids)` là notation bind array do driver hỗ trợ, không nối ID raw thành SQL.

### All-or-nothing không chỉ là số row trùng

Nếu số row được UPDATE nhỏ hơn số ID đề nghị, hệ thống muốn atomic phải **rollback** và không thực hiện bất cứ side effect nào. Tuy nhiên duplicate IDs/IDs không tồn tại và explicit Deny có thể ảnh hưởng count; cần normalize IDs, giới hạn batch size và policy kết quả không tạo existence oracle.

### Bulk read/export

`SELECT ... WHERE id IN (...)` cũng phải filter theo tenant/ACL và chỉ trả data/metadata cho các ID được phép. Trong export, có thể cần **fail whole job** nếu một ID không hợp lệ để tránh gửi file thiếu không được phát hiện, hoặc chọn partial contract minh bạch.

## 29. Query authorization qua REST, GraphQL và service boundary

| Entry point | Lỗ hổng hay gặp | Cách bảo vệ |
| --- | --- | --- |
| REST list | `GET /documents` chỉ authn, không lọc row | Authorized repository query |
| REST item | `GET /documents/:id` chỉ `id` | Object+tenant predicate |
| GraphQL root | `documents` trả all records rồi client chọn field | Domain query scope |
| GraphQL nested | `owner.email`/`attachments` không kiểm riêng | Field/child authorization |
| gRPC list | Internal service bypass Gateway | Service+effective actor/domain PEP |
| WebSocket/SSE | Subscription ban đầu đúng, stream stale quyền | Revalidate/delivery-time policy |
| Background export | Worker dùng DB credential mạnh | Trusted job scope/revalidate |
| Search/index | ACL index stale, facets toàn bộ | Search filter+recheck/limit output |
| BI/report engine | Cho gửi raw SQL hoặc toàn bộ bảng | Dataset-level policy/query sandbox |

### GraphQL DataLoader/cache

Một DataLoader cache chỉ theo `documentId` có thể trả object đã được auditor đọc cho viewer trong cùng hoặc khác request nếu loader/global cache bị chia sẻ sai. **Gắn cache với principal/context/permission hoặc chỉ cache dữ liệu chưa được expose, luôn enforce field policy trước trả**. Resolver `document.read` không tự cấp quyền cho `riskNote` hay nested file URL.

### Service-to-service query

Khi Report Service gọi Document Service, cần phân biệt:

- **Workload identity:** service nào được gọi Document API?
- **Effective actor:** quyền của user nào hoặc service principal độc lập?
- **Canonical action:** `document.readForExport` khác `document.read`.
- **Scope:** đúng tenant/resource/fields/TTL/purpose.

Một service token có scope kỹ thuật đọc topic/DB không tự cấp quyền export mọi tài liệu. Callee phải kiểm action và dữ liệu tại **dịch vụ sở hữu resource**, hoặc tin một delegated capability có provenance và phạm vi đủ chặt theo policy.

## 30. Query cache: kết quả đúng cho A có thể sai cho B

Một cache nguy hiểm:

~~~text
key = "documents:list:status=approved"
value = rows của auditor trong T-A có field restricted

viewer Lan gửi cùng query -> nhận cached response của auditor.
~~~

**Cache query không phải một lối đi vòng qua authorization.** Một cache hit vẫn phải tương ứng với **đúng principal, tenant, action, field visibility, policy version và context** hoặc chỉ chứa dữ liệu có thể được server kiểm lại trước khi trả.

### Bốn loại cache dễ nhầm

| Cache | Chứa gì? | Rủi ro |
| --- | --- | --- |
| **Response cache** | JSON/list/count/aggregate | Lộ row/field/metadata giữa user/tenant |
| **Decision cache** | Permit/Deny cho actor/action/resource | Permit cũ sau revoke/owner move |
| **PIP cache** | Membership, role, ACL, classification | Predicate dựng từ dữ kiện cũ |
| **Search index cache** | Indexed documents/facets/suggestions | Count/snippet ngoài quyền |

### Một số lựa chọn

- Cache theo **verified tenant + identity/visibility group + action + filters/fields + policy/resource version**.
- Với dữ liệu đặc biệt nhạy cảm, không dùng shared cache hoặc lưu **data chưa authorize** trong trusted cache rồi recheck trước response.
- Tạo TTL, invalidation events, membership/ACL version và cơ chế chống stale reads.
- Đặt `Cache-Control`/private/no-store phù hợp cho response có dữ liệu cá nhân.
- Không dùng `Vary: Authorization` một mình làm bảo đảm policy trong mọi tầng CDN/proxy; phải kiểm cache thực tế.

### Query result và count phải cùng scope cache

Nếu items đã được lọc cho viewer nhưng `total` đến từ cache của admin, vẫn có leak. Khi role/classification thay đổi, cached `total`, cursor và facet có thể thành dữ liệu stale hoặc ngoài quyền.

## 31. Hành vi fail-closed của query layer

Một lỗi phổ biến:

~~~ts
// KHÔNG AN TOÀN
let allowedDocumentIds: string[] | undefined;
try {
  allowedDocumentIds = await policyService.getAllowedIds(actor.id);
} catch {
  logger.warn("PDP unavailable");
}
return db.document.findMany({
  where: allowedDocumentIds
    ? { id: { in: allowedDocumentIds } }
    : {} // LỖI: không có scope => query all.
});
~~~

**Khi không lấy được scope, không được fallback thành query không có WHERE authorization.** Một giải pháp:

~~~ts
const scopeResult = await policyService
  .getAllowedIds(actor.id)
  .catch(() => ({ effect: "Indeterminate" as const }));

if (!("effect" in scopeResult) ||
    scopeResult.effect !== "Permit") {
  throw new AuthorizationUnavailableOrDeniedError();
}

// Nếu danh sách ID rỗng: trả [] với total=0, không bỏ WHERE.
return await queryOnlyAllowedIds(scopeResult.ids);
~~~

**Pseudocode:** `getAllowedIds` cần trả discriminated union có shape nhất quán, không phải bất kỳ object nào có field `effect`. Production code phải validate schema response PDP, binding tới actor/action/tenant và expiry. Đừng đọc `ids` khi response không có hoặc không đáng tin.

### Empty set là khác unknown set

~~~text
PDP Permit với allowedIds = [] -> quyền trên tập rỗng.
PDP Deny                         -> không có Permit thực thi action.
PDP Indeterminate/timeout        -> không biết quyền, fail closed.
PDP trả null/unexpected format   -> fail closed.
~~~

**Không coi một danh sách scope rỗng là tín hiệu “không giới hạn”.**

### Lỗi HTTP cần không lộ resource

| Trường hợp | HTTP gợi ý | Điều bắt buộc |
| --- | --- | --- |
| Chưa xác thực | `401` | Không query data trái quyền |
| Thiếu function permission | `403` | Không gọi query có side effect |
| Resource khác tenant/ẩn | `404` hoặc `403` | Không xác nhận sự tồn tại nếu privacy yêu cầu |
| Query filter sai format | `400/422` | Không bỏ qua authorization để fallback |
| Version conflict | `409` hoặc `412` | Không commit stale write |
| PIP/PDP/DB unavailable | `503` hoặc mã phù hợp | **Không fail open** |

Mã lỗi không phải ranh giới bảo mật duy nhất: **HTTP 403 sau khi data đã gửi/ghi là thất bại**.

## 32. Performance và index cho truy vấn có quyền

Authorization predicates có thể làm truy vấn phức tạp hơn. Một thiết kế chậm có thể khiến developer bỏ WHERE quyền hoặc dùng cached global data, làm tăng rủi ro.

### Các nguyên tắc tối ưu an toàn

- Index theo `(tenant_id, id)`, `(tenant_id, owner_id)`, `(tenant_id, project_id, status)`.
- Index grant theo `(tenant_id, user_id, status, document_id)`; cân nhắc expiry/partition/index phù hợp.
- Dùng `EXISTS` cho grant check tránh multiplicative JOIN khi permission chỉ cần tồn tại.
- Giới hạn page size, batch size, query timeouts và expensive sorts/search.
- Không gửi `SELECT *` nếu chỉ cần vài cột.
- Dùng authorized relation/materialized ACL **được quản lý version/freshness**, không bỏ policy khi cache.
- Review query plan với data nhiều tenant và roles khác nhau; kiểm RLS policies không vô tình tạo full scan không thể vận hành.
- Nếu cần precomputed entitlements, có cơ chế revoke/update và test semantics.

### Đúng quyền quan trọng hơn nhanh bằng mọi giá

Một query toàn DB nhanh hơn nhưng rò dữ liệu không phải optimization. Có thể tối ưu bằng index, partitioning, query rewriting, projection, search prefilter, policy caching chặt hoặc data model; **không được giảm tập điều kiện bắt buộc**.

### Index và timing không phải “free”

Ngay cả khi row ngoài quyền không được trả, khác biệt latency/search count/unique constraint errors có thể tạo oracle về sự tồn tại. Với thông tin rất nhạy cảm, cần đánh giá kênh suy luận và chuẩn hóa response/behavior ở các điểm phù hợp. Không hứa constant-time cho toàn DB; tập trung vào threat model và kiểm thử lộ metadata.

## 33. Audit query authorization

Một event kiểm quyền/query có thể lưu:

~~~json
{
  "event": "authorization.query_decision",
  "requestId": "req-701",
  "actorId": "user-lan",
  "callingServiceId": "document-api",
  "action": "document.list",
  "tenantId": "T-A",
  "resourceType": "document",
  "policyId": "read-normal-doc.v1",
  "policyVersion": "v6",
  "queryScope": {
    "classification": "normal",
    "relation": "owner-or-active-read-grant"
  },
  "effect": "Permit",
  "executionOutcome": "Succeeded",
  "returnedRowCount": 2,
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### Cần audit những điều gì?

- Principal/tenant/client/service và **canonical action** đã được xác minh.
- Policy/authorized scope version hoặc rule ID, không chỉ “query chạy được”.
- Row/field/aggregate type và number of rows returned (nếu chính sách log cho phép).
- **Decision** riêng với **execution outcome**: Permit nhưng query timeout/zero rows/rollback không phải thành công đọc/ghi.
- Attempt truy cập ngoài tenant/owner, denied field, abnormal export/query fanout.
- Điều kiện cache hit/freshness nếu cần để điều tra stale permission.
- Database role/RLS context và correlation ID giúp truy vết call graph.

### Không log dữ liệu nhạy cảm

Tránh:

- Full SQL bind values nếu chứa email, số tài khoản, access token, private data.
- Raw DB result, restricted field, full query body chứa secrets.
- Refresh token, session cookies hoặc mật khẩu.
- Entire search query text khi người dùng tìm dữ liệu đặc biệt nhạy cảm, nếu policy không cho phép.

Audit cần có quyền xem, retention, chống sửa/xóa trái phép và hạn chế lộ thông tin multi-tenant.

### Những chỉ số cần theo dõi

- Số route/query không có verified tenant context hoặc policy metadata.
- Số RLS failures/context missing, DB role bypass và connection cross-tenant leaks.
- Số count/facets/search suggestions không dùng cùng authorized scope.
- Số cache entries bị stale sau revoke.
- Số UPDATE/DELETE 0 row nhưng API trả 2xx — mục tiêu **0**.
- Số câu raw `SELECT *`/unscoped queries phát hiện trong review/instrumentation.
- Số PIP/PDP failures và request được fail closed.
- **Số rows/fields/aggregates trái quyền lọt qua response, export hoặc cache phải bằng 0 theo policy đã định.**

## 34. Unit test TypeScript: policy, plan và projection

Đoạn test dùng `node:test`. Giả sử các kiểu và hàm `decideDocumentRead`, `buildAuthorizedReadPlan`, `toNormalDocumentView` đã được export từ module policy ở mục 20–23. Đây là **unit test cho logic quyết định** với PIP facts giả lập, không chứng minh driver/RLS/SQL chạy thật.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const lan: Actor = { id: "lan", authenticated: true };
const member: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["reader"]
};
const document: DocumentRecord = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "lan",
  projectId: "P-1",
  title: "Kế hoạch",
  status: "draft",
  classification: "normal",
  deletedAt: null,
  version: 1,
  readGrantUserIds: [],
  riskNote: "Restricted internal review"
};
const context: VerifiedContext = {
  tenantId: "T-A",
  explicitDeny: false,
  stepUpVerified: false
};

function read(overrides: {
  actor?: Actor;
  membership?: Membership | null;
  document?: DocumentRecord;
  context?: VerifiedContext;
} = {}): Decision {
  return decideDocumentRead({
    actor: overrides.actor ?? lan,
    membership: overrides.membership === undefined
      ? member : overrides.membership,
    document: overrides.document ?? document,
    context: overrides.context ?? context
  });
}

function plan(overrides: {
  actor?: Actor;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): PlanResult {
  return buildAuthorizedReadPlan({
    actor: overrides.actor ?? lan,
    membership: overrides.membership === undefined
      ? member : overrides.membership,
    context: overrides.context ?? context
  });
}

test("owner + reader active cùng tenant được đọc document normal", () => {
  assert.equal(read().effect, "Permit");
});

test("không authentication phải Deny", () => {
  assert.equal(read({
    actor: { ...lan, authenticated: false }
  }).effect, "Deny");
  assert.equal(plan({
    actor: { ...lan, authenticated: false }
  }).effect, "Deny");
});

test("member thuộc tenant khác không được dùng role ở T-A", () => {
  assert.equal(read({
    membership: { ...member, tenantId: "T-B" }
  }).effect, "Deny");
  assert.equal(read({
    document: { ...document, tenantId: "T-B" }
  }).effect, "Deny");
  assert.equal(plan({
    context: { ...context, tenantId: "T-B" }
  }).effect, "Deny");
});

test("viewer thuộc tenant nhưng không owner/ACL thì Deny", () => {
  assert.equal(read({
    document: { ...document, ownerId: "minh" }
  }).effect, "Deny");
});

test("grant đọc từ PIP cho document đúng actor thì Permit", () => {
  assert.equal(read({
    document: {
      ...document, ownerId: "minh",
      readGrantUserIds: ["lan"]
    }
  }).effect, "Permit");
});

test("membership suspended hoặc role auditor không có read policy", () => {
  assert.equal(read({
    membership: { ...member, status: "suspended" }
  }).effect, "Deny");
  assert.equal(plan({
    membership: { ...member, status: "suspended" }
  }).effect, "Deny");
  assert.equal(read({
    membership: { ...member, roles: ["auditor"] }
  }).effect, "Deny");
});

test("member mismatched actor hoặc member null => Deny", () => {
  assert.equal(read({
    membership: { ...member, userId: "attacker" }
  }).effect, "Deny");
  assert.equal(plan({ membership: null }).effect, "Deny");
});

test("document restricted hoặc deleted bị chặn", () => {
  assert.equal(read({
    document: { ...document, classification: "restricted" }
  }).effect, "Deny");
  assert.equal(read({
    document: {
      ...document, deletedAt: "2026-11-28T10:00:00Z"
    }
  }).effect, "Deny");
});

test("explicit deny và trạng thái deny chưa rõ đều chặn", () => {
  assert.equal(read({
    context: { ...context, explicitDeny: true }
  }).effect, "Deny");
  assert.equal(read({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
  assert.equal(plan({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
});

test("plan sau Permit giữ actor, tenant, classification đúng", () => {
  const result = plan();
  assert.equal(result.effect, "Permit");
  if (result.effect !== "Permit") return;
  assert.equal(result.plan.actorId, "lan");
  assert.equal(result.plan.tenantId, "T-A");
  assert.equal(result.plan.classification, "normal");
  assert.equal(result.plan.relation, "owner-or-active-read-grant");
});

test("projection không trả riskNote dù entity có field đó", () => {
  const view = toNormalDocumentView(document);
  assert.deepEqual(view, {
    id: "D-A1", title: "Kế hoạch", status: "draft"
  });
  assert.equal(JSON.stringify(view).includes("Restricted"), false);
  assert.equal(JSON.stringify(view).includes("riskNote"), false);
});
~~~

### Một điểm cần test ở repository, không phải unit policy

`buildAuthorizedReadPlan` có thể Permit nhưng SQL implementation quên `deleted_at IS NULL` hoặc grant expiry. Vì vậy cần kiểm **semantic equivalence** giữa reference PDP và SQL predicate, không chỉ test hàm plan chạy đúng với fixture.

## 35. Integration tests: không chỉ kiểm hàm policy

Unit tests chưa chứng minh API thực dùng đúng connection/role, gắn RLS context, tạo query authorization hoặc không trả aggregate từ tập toàn hệ thống.

### Dữ liệu thử nghiệm nhiều tenant

~~~text
Tenant T-A:
  Lan: reader, member active
  Minh: editor, member active
  Hà: auditor, không có document.read mặc định

Tenant T-B:
  Hoa: editor, member active

Documents:
  D-A1 — T-A, owner Lan, normal, draft
  D-A2 — T-A, owner Minh, normal, approved
  D-A3 — T-A, owner Lan, restricted, draft
  D-A4 — T-A, owner Lan, normal, soft-deleted
  D-B1 — T-B, owner Hoa, normal, approved

Grants:
  Lan được read D-A2 (active, còn hạn)
  Lan không được read D-B1
  Minh không được read D-A1 (trừ khi có grant)
~~~

### Ma trận kiểm thử query

| Lời gọi | Kỳ vọng | Cần kiểm thêm |
| --- | --- | --- |
| Lan `GET /documents` tenant T-A | Chỉ D-A1, D-A2 theo policy | Không D-A3/D-A4/D-B1 |
| Lan `GET /documents/D-B1` | Deny/404 | Không lộ owner/tenant |
| Lan `GET /documents/D-A3` | Deny theo classification | Không lộ riskNote |
| Lan filter `status=approved` | Chỉ D-A2 | Count/facets cũng chỉ D-A2 |
| Lan filter `project=P-9` ngoài scope | Empty, không tăng scope | Không tìm thấy T-B |
| Lan `GET /documents?sort=riskNote` | Reject | Không có sort side-channel |
| Lan `fields=id,title,riskNote` | Reject hoặc mask theo contract | Không serialize raw entity |
| Minh không có ACL D-A1 | Không thấy D-A1 | Cùng tenant chưa đủ |
| Hoa ở T-B yêu cầu T-A | Deny/empty | Membership không cross-tenant |
| Lan `count` tổng approved | Đếm authorized only | Không dùng global count |
| Lan `facets` theo owner | Chỉ aggregate authorized | Không lộ owner khác |
| Query với cursor được tạo cho Hoa | Deny/reject | Bind actor/tenant/filter |
| Query với `limit=1000000` | Validation error hoặc clamp theo contract | Không bỏ scope |
| Query token sai audience | Reject ở authentication | Không đọc DB trái quyền |
| Query khi PIP timeout | Fail closed | Không SELECT all |
| Query khi membership suspended | Empty/Deny | Không dùng stale role |
| Query khi grant hết hạn | Không thấy D-A2 | Điều kiện `expires_at` |
| Query khi explicit deny trên một object | Không thấy object đó | SQL và PDP semantic equivalence |
| Query after tenant switch | Không reuse context T-A | Pool/RLS isolation |
| GraphQL nested `riskNote` | Deny/mask | Root read không đủ |
| Bulk GET IDs T-A + T-B | Không trả object trái quyền | Không một Permit cho tất cả |
| PATCH D-A1 với Lan chỉ reader | Deny | Không đổi DB |
| PATCH D-A1 với editor owner, draft | Có thể Permit | Chỉ title/version đổi |
| PATCH body `ownerId/status` | Reject | Không mass assignment |
| PATCH khi owner bị đổi giữa check/commit | Không commit trái policy | TOCTOU |
| Export dùng DB service account rộng | Vẫn giới hạn user/tenant/field | Không confused deputy |

### Assertions cần kiểm ở **nhiều output**

~~~text
HTTP/GraphQL/gRPC:
  Không có row/field/metadata ngoài quyền.
  Status không báo thành công sai.

Database:
  Không update/delete ngoài tenant và quyền.
  Không mass assignment owner/tenant/status.
  Affected row count đúng.

Search/Count/Cache:
  Totals, facets, cursor, suggestions và snippets đúng scope.
  Không reuse response của principal quyền cao.

Background/Export:
  File/job không chứa dữ liệu vượt quyền.
  Không dùng DB service principal thay user policy.

Audit:
  Actor, action, tenant, scope, effect, execution outcome đúng.
  Không ghi token/full sensitive payload.
~~~

**Một API trả `403` nhưng đã đọc/copy dữ liệu restricted vào file hoặc ghi event rồi mới phát hiện thiếu quyền vẫn là lỗi authorization.**

## 36. Test PostgreSQL RLS và connection pooling

Test RLS phải dùng **runtime DB role giống production**, không chỉ dùng superuser:

~~~sql
-- Minh họa: chạy dưới DB role có quyền SELECT
-- và chịu Row-Level Security, không có BYPASSRLS.
BEGIN;
SELECT set_config('app.actor_id', 'lan', true);
SELECT set_config('app.tenant_id', 'T-A', true);
SELECT id, title FROM documents ORDER BY id;
COMMIT;

BEGIN;
SELECT set_config('app.actor_id', 'hoa', true);
SELECT set_config('app.tenant_id', 'T-B', true);
SELECT id, title FROM documents ORDER BY id;
COMMIT;
~~~

**Kỳ vọng:** Query Lan không có dữ liệu T-B, query Hoa không có dữ liệu T-A. Đây mới là kiểm tra một phần. Cần thêm:

- Gọi `SELECT` **không set context** phải trả rỗng/deny theo policy; không vô tình kế thừa người trước.
- Dùng transaction rollback và retry; context local không rò sang request kế tiếp.
- Chạy nhiều request đồng thời qua pool nhỏ (ví dụ pool size 1–2) để tăng khả năng phát hiện context leak.
- Test DB role là owner, non-owner, RLS FORCE và role có `BYPASSRLS` để hiểu bypass đúng tài liệu hóa; **runtime không nên dùng role bypass**.
- Test `UPDATE` chỉ sửa row thuộc policy và `WITH CHECK` chặn chuyển tenant/owner trái phép.
- Test thêm một permissive policy có thể làm OR rộng bất ngờ; review tổ hợp.
- Test role/app thiếu SELECT privilege cần thiết trên membership/grant, không fallback Permit khi policy lỗi.
- Test SECURITY DEFINER/view/function có `search_path`, ownership, EXECUTE grants phù hợp.

### Không “mock RLS bằng where”

Một unit test giả lập `WHERE tenantId=T-A` không chứng minh PostgreSQL thực áp policy, nhất là khi query chạy qua view/trigger, migration role hoặc connection pool. Cần integration test đối chiếu **database thực, policy DDL và runtime role**.

### Kiểm quyền UPDATE khi dùng RETURNING

RLS/cột/privileges có thể ảnh hưởng việc UPDATE RETURNING. Đừng chạy UPDATE dưới role admin chỉ để làm test “dễ pass”. Với production SQL, test transaction commit, row version và response DTO theo quyền thực.

## 37. Property-based và semantic-equivalence testing

Một bộ test âm thủ công thường bỏ sót tổ hợp role, tenant, owner, grant, status và filter. Có thể sử dụng **reference PDP** để kiểm query:

~~~text
For each generated actor and document:
  expectedVisible = decideDocumentRead(actor, doc, context) == Permit

Run repository authorized query for same actor/context:
  actualVisibleIds = returned row IDs

Assert:
  actualVisibleIds == set of documents with expectedVisible
  AND returned fields match field-level policy
  AND authorized count == size of expected set after filters
~~~

### Các thuộc tính cần giữ

1. **Tenant noninterference:** thêm rows vào tenant T-B không đổi kết quả query của user T-A (trừ ảnh hưởng hệ thống đã được chấp nhận về hiệu năng, không phải dữ liệu).
2. **Object scope:** đổi owner D-A1 từ Lan sang Minh và xóa grant làm D-A1 biến mất khỏi kết quả Lan theo current-authority.
3. **Monotonic user filters:** thêm điều kiện filter không làm xuất hiện row ngoài authorized set.
4. **Revocation:** chuyển membership/grant sang revoked không làm tăng tập kết quả.
5. **Permission strictness:** bỏ role `reader` không làm tăng tập kết quả.
6. **Field noninterference:** đổi giá trị field restricted không làm thay đổi visible response nếu policy cấm dùng field đó cho filter/sort/aggregate.
7. **Count consistency:** count và facet được tính từ cùng authorized relation.
8. **No cross-action escalation:** có `document.read` không đủ để mutate/delete/export.
9. **Pagination subset:** hợp các trang nằm trong authorized set; cursor khác tenant không tăng quyền.
10. **Fail-closed:** PIP/PDP/DB error không tạo unscoped query/Permit.

### Metamorphic test với dữ liệu không được phép

~~~text
Baseline:
  Lan chỉ xem D-A1 ở T-A -> response [D-A1], total=1.

Mutation test:
  Thêm 1000 rows T-B, 10 restricted rows T-A,
  và 5 document của actor khác không có ACL.

Expected:
  Response Lan vẫn [D-A1], total=1,
  facets/cursor/snippet không tiết lộ các rows mới.
~~~

Đây là phép thử dễ phát hiện **query count sai**, search index leakage và caching không phân tenant. Khi cần test performance, đo riêng latency/quota; không dùng timing đơn lẻ làm bằng chứng tuyệt đối về an toàn.

## 38. Bài tập tình huống: Query tài liệu trong SaaS nhiều tenant

Một hệ thống SaaS giả định:

~~~text
Tenant T-A:
  Lan: role reader, owner D-A1
  Minh: role editor, owner D-A2
  Hà: role auditor, case audit A-17

Tenant T-B:
  Hoa: role editor, owner D-B1

Documents:
  D-A1: T-A, owner Lan, project P-1, draft, normal
  D-A2: T-A, owner Minh, project P-2, approved, normal
  D-A3: T-A, owner Lan, project P-1, draft, restricted
  D-A4: T-A, owner Lan, project P-1, approved, soft-deleted
  D-B1: T-B, owner Hoa, project P-9, approved, normal

Grants:
  Lan có read ACL D-A2, còn hạn.
  Hà không có document.read chung dù có case audit.
~~~

API hiện có:

~~~text
GET   /documents?status=approved
GET   /documents/:id
GET   /documents/search?q=...
GET   /documents/stats
PATCH /documents/:id/content
POST  /documents/export
~~~

### Code chưa an toàn

~~~ts
async function listDocuments(req: any, res: any) {
  const rows = await db.document.findMany({
    where: { status: req.query.status },
    take: 20
  });
  const visible = rows.filter((d: any) =>
    d.tenantId === req.headers["x-tenant-id"]
  );
  const total = await db.document.count();
  return res.json({ items: visible, total });
}
~~~

**Vấn đề cần phát hiện:**

- Header tenant có thể do client tự chọn; không xác minh membership.
- `findMany` query DB trước rồi lọc backend.
- Không kiểm function permission/read ACL/owner/classification/deletedAt.
- `take:20` áp trước policy nên trang có thể thiếu dữ liệu hợp lệ.
- `count()` đếm toàn DB, tạo information leak.
- Raw ORM entity có thể chứa trường nhạy cảm.
- API export/search/stats có thể dùng query khác không có cùng policy.

### Câu hỏi tự luyện

1. Những resource nào Lan được phép thấy theo policy `normal + reader + owner/ACL`?
2. Lan được thấy `D-A3` vì là owner không? Vì sao?
3. Lan được thấy `D-B1` vì document `approved` không?
4. Lan yêu cầu filter `status=approved`: kết quả items và total kỳ vọng là gì?
5. Vì sao tổng từ `db.document.count()` là rò rỉ, dù items đã lọc?
6. Nếu search engine biết mọi title ở T-B, query suggestions phải được xử lý ra sao?
7. Nếu attachment `F-B1` có `documentId=D-A1` nhưng `tenant=T-B`, JOIN nào phải chặn?
8. Nếu role Lan bị suspended sau query tạo count nhưng trước page, hệ thống cần có consistency model gì?
9. Nếu admin thêm field `riskNote` vào schema response mặc định, kiểm soát nào giúp không tự lộ?
10. Vì sao `WHERE id=:id` với prepared parameter vẫn không giải quyết BOLA?
11. Với PostgreSQL RLS, vì sao service dùng role `BYPASSRLS` là rủi ro?
12. Nếu một connection pooled giữ `app.tenant_id=T-B` của request trước, làm sao phát hiện/ngăn?
13. Một UPDATE content cần bảo vệ những điều kiện nào tại commit?
14. Bulk archive gồm D-A1, D-A2, D-B1 có thể dùng Permit của D-A1 cho cả batch không?
15. Nếu PIP timeout, có được bỏ `WHERE id IN allowedIds` để query tiếp không?
16. Viết test đảm bảo **count, facets, snippets, cursor** không lộ dữ liệu ngoài quyền.

### Gợi ý giải

**1–3.** Lan được đọc `D-A1` với ownership và `D-A2` nhờ read grant; không được đọc `D-A3` vì classification restricted, `D-A4` vì soft delete, `D-B1` vì khác tenant.

**4–5.** Với filter `approved`, chỉ `D-A2`; `total=1` theo authorized set. Global count không được tiết lộ.

**6–7.** Search/filter phải được authorization-aware và không trả suggestion từ rows ngoài quyền. JOIN attachment cần cả `tenant_id` và `document_id`; attachment có ACL/classification riêng phải kiểm tiếp.

**8–9.** Định nghĩa snapshot/revalidation hoặc bounded staleness theo rủi ro; dùng authorized DTO/field allowlist chứ không serialize `SELECT *`.

**10–12.** SQL injection prevention không thay row authorization; role bypass vô hiệu hóa RLS; transaction-local context và concurrent pool tests bảo vệ request isolation.

**13–15.** Conditional UPDATE cần action permission, tenant, owner, status, version, field allowlist và obligations. Batch cần per-object authorization; khi PIP lỗi phải **fail closed**, không query rộng.

**16.** Sử dụng fixture quyền rõ, assertions trên cả page, total, search facets, cache, export và effect của revoke.

### Bài lab 1 — Viết authorized read query

Tạo repository:

~~~text
listAuthorizedDocuments(actor, verifiedTenant, filters, page)
getAuthorizedDocument(actor, verifiedTenant, documentId)
countAuthorizedDocuments(actor, verifiedTenant, filters)
~~~

**Yêu cầu:**

1. Xác thực actor và verified tenant.
2. Kiểm role/membership active cùng tenant; chỉ chấp nhận `document.read`.
3. Áp owner/active-grant, classification normal, not deleted và explicit deny theo policy.
4. Áp filter/page/count trên authorized set và không dùng raw entity.
5. Cho filter/sort/fields theo allowlist và policy field-level.
6. Viết test với ít nhất hai tenant, nhiều owner và expired grant.
7. Mô phỏng PIP timeout: không trả dữ liệu, không fallback unscoped.

### Bài lab 2 — Triển khai Row-Level Security

Tạo một database test không có dữ liệu thật, dùng schema `documents` và policy `document_read_policy` ở mục 10. Thực hiện:

- Cấp role DB runtime **không có** `BYPASSRLS`.
- Dùng `ENABLE/FORCE RLS` và transaction-local `app.actor_id`, `app.tenant_id`.
- Chạy nhiều request `T-A`/`T-B` xen kẽ qua connection pool.
- Thử không set context, set thiếu actor, role suspended, ACL revoked.
- Thử UPDATE thay owner/tenant để quan sát `WITH CHECK` và column restrictions.
- Kiểm views/functions/runtime role không bypass RLS.

**Tiêu chí đạt:** Không có truy vấn runtime trả row vượt verified tenant/object và các yêu cầu không có context đáng tin đều fail closed. Cần **test policy đầy đủ**, không chỉ kiểm một WHERE mẫu.

### Bài lab 3 — So sánh PDP và query

Xây một reference policy `decideDocumentRead` ở mục 22 và chạy nó trên toàn bộ fixture. So sánh tập ID được Permit với kết quả SQL/ORM `listAuthorizedDocuments`. Thay đổi owner, grant status, role, tenant, classification, soft-delete và expiry; **mọi sai lệch phải được giải thích hoặc sửa**, không bỏ qua vì “query nhanh hơn”.

## 39. Checklist code review Query authorization

- [ ] Query nhận principal/tenant đã được server xác minh, không tin actor/role/tenant từ client.
- [ ] Mỗi operation có canonical action: read, list, search, count, aggregate, export, update, delete, approve.
- [ ] Function/API scope chỉ cho gọi action; **không tự mở mọi row**.
- [ ] Row set được giới hạn bằng tenant, active membership và object relation/ownership/ACL/ReBAC.
- [ ] ABAC (classification/status/purpose/step-up/time/case) được áp đúng cho từng action.
- [ ] Explicit deny/deny precedence được xét; PIP lỗi không biến thành “không có deny”.
- [ ] Các nguồn grant OR nằm sau **common mandatory gates** để không bypass tenant/role.
- [ ] Không dùng ID-only SELECT/UPDATE/DELETE trên bảng nhiều tenant khi policy đòi kiểm tenant.
- [ ] Query dùng parameter binding; không nối raw user values/identifiers vào SQL.
- [ ] Filter/sort/field/aggregation keys đi qua allowlist và field-level policy.
- [ ] Client filter chỉ thu hẹp authorized set, không mở rộng scope.
- [ ] **Authorization trước count, GROUP BY, facets, search suggestions, snippets và pagination**.
- [ ] Count và items dùng cùng authorization source/predicate, có consistency contract rõ.
- [ ] Không post-filter ở browser hoặc lấy page toàn hệ thống rồi lọc ở client.
- [ ] Nếu backend post-filter phức tạp, không để total/facets/metadata leak và xử lý pagination đúng.
- [ ] JOIN child/parent theo composite tenant keys và kiểm thêm quyền trên child/field nếu có.
- [ ] Không dùng `SELECT *` hoặc serialize raw ORM entity tới client/service ít quyền.
- [ ] Field mới trong schema không mặc định được thêm vào DTO/query response.
- [ ] Query predicate/sort/group trên restricted field được xem là hoạt động truy cập cần policy.
- [ ] Search index, cache và materialized authorized set có TTL/version/invalidation khi revoke.
- [ ] RLS `ENABLE`/`FORCE` được cấu hình đúng; runtime role không superuser/BYPASSRLS.
- [ ] RLS policy `USING` và `WITH CHECK` đúng command, không permissive OR quá rộng.
- [ ] RLS context được gắn transaction-local theo verified actor/tenant trên đúng connection.
- [ ] Pool/retry/rollback/concurrency tests không cho rò context giữa user/tenant.
- [ ] Untrusted user không thể tự chạy raw SQL/`SET app.actor_id` để giả policy context.
- [ ] Views, SECURITY DEFINER, DB ownership, EXECUTE privileges và `search_path` đã được review.
- [ ] UPDATE/DELETE có function permission và conditional tenant/owner/status/version checks.
- [ ] INSERT không tin owner/tenant/project từ body, có default/validation và policy phù hợp.
- [ ] Content patch có field allowlist; owner transfer/approve/delete là action riêng.
- [ ] Bulk query/mutation kiểm từng item, không reuse một Permit cho cả batch.
- [ ] 0 rows affected không bị báo 2xx thành công sai; audit outcome phản ánh transaction.
- [ ] RLS/SQL predicate không phải cách duy nhất với policy có external IAM/ABAC phức tạp.
- [ ] Database role và service account không được dùng làm quyền business của user.
- [ ] REST, GraphQL, gRPC, report, export, worker và internal query đều dùng data access policy.
- [ ] Cursor/pagination token không được dùng làm quyền, có binding/integrity/freshness.
- [ ] Query response cache không lẫn actor/tenant/field/policy; response sensitive được bảo vệ.
- [ ] PIP/PDP/DB lỗi, token không hợp lệ, scope thiếu đều fail closed, không query all.
- [ ] Audit ghi actor, action, tenant, policy, scope, decision và execution outcome.
- [ ] Không log raw tokens, secrets, restricted payload hoặc SQL bind values nhạy cảm.
- [ ] Unit tests phủ actor, role, tenant, ownership, grant, classification và explicit deny.
- [ ] Integration tests phủ real DB role/RLS/pool, list/count/facets/search/joins/DTO.
- [ ] Property-based test so sánh kết quả query với reference PDP trên nhiều fixtures.
- [ ] Negative tests kiểm cross-tenant, IDOR, wrong action, stale grant, cache và TOCTOU.
- [ ] Assertions kiểm **DB, queue, export, storage, response, count, cache và audit**, không chỉ HTTP status.

## 40. Ghi nhớ

**Query authorization là kiểm soát tập hàng, trường dữ liệu và kết quả suy ra mà một chủ thể được phép truy vấn trong một ngữ cảnh cụ thể.** Authentication xác minh actor, input validation và prepared statements bảo vệ đầu vào/cấu trúc SQL, nhưng **không tự giới hạn quyền đọc/ghi object**. Mọi API list, detail, search, count, aggregate, JOIN, pagination, export và mutation cần một **authorized relation** dựa trên subject–action–resource–context, kết hợp RBAC, ABAC, ownership/ACL/ReBAC, tenant, field-level và các explicit denies. Đưa **predicate quyền vào trước lọc/paginate/count** hoặc dùng cơ chế tương đương có cùng semantics, tránh chỉ che dữ liệu ở UI hay lọc sau query. PostgreSQL RLS, `USING`/`WITH CHECK`, composite tenant keys, transaction-local context và conditional DML là các lớp phòng vệ quan trọng nhưng có giới hạn về DB role, policy combination, connection pool và external authority. Khi không xác minh được quyền hoặc dữ kiện thay đổi, phải **deny by default / fail closed**, chống TOCTOU và kiểm chứng rằng **không có row, field, aggregate hay side effect nào vượt quyền**.







