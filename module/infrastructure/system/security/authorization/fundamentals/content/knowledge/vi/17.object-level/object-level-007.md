# Object collection filtering: lọc tập tài nguyên theo quyền truy cập

Giả sử Lan có quyền đọc 7 tài liệu trong một workspace chứa 10.000 tài liệu. API `GET /documents` không chỉ cần quyết định Lan có được **mở màn hình danh sách** hay không; nó còn phải bảo đảm từng dòng, tổng số kết quả, thứ tự, gợi ý tìm kiếm và file xuất ra **không tiết lộ những tài liệu Lan không được biết**. Nếu server lấy 10.000 tài liệu, phân trang 20 dòng rồi mới loại các tài liệu không có quyền, người dùng có thể nhận trang rỗng bất thường, tổng số không đúng hoặc metadata bị rò rỉ.

**Object collection filtering** là kỹ thuật xác định và trả về **tập con các object mà principal được phép khám phá/đọc trong ngữ cảnh hiện hành**, đồng thời áp dụng các điều kiện phân quyền *trước* các thao tác hiển thị như phân trang, sắp xếp, tính tổng hoặc export. Đây là một phần quan trọng của **object-level authorization** và bảo vệ chống **Broken Object Level Authorization (BOLA)**, đặc biệt trong hệ thống nhiều tenant.

Bài thuộc chương **Object-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung vận dụng mô hình **subject – action – resource – context**, RBAC/ABAC, quyền trên từng object và tenant, thực thi ở server, quản lý policy, audit cùng kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **collection authorization**, **item-level authorization**, **field-level authorization** và quyền riêng cho `list`, `read`, `search`, `export`.
- Diễn tả tập kết quả được phép bằng phép **giao giữa điều kiện nghiệp vụ và điều kiện quyền**.
- Thiết kế truy vấn SQL lọc đúng tenant, owner, ACL, role và các thuộc tính ABAC trước khi `LIMIT/OFFSET` hoặc keyset pagination.
- Tránh lỗi **post-filtering sau phân trang**, lộ số lượng qua `COUNT`, facet, search autocomplete, sort và aggregate.
- Hiểu cách dùng **PostgreSQL Row-Level Security (RLS)** như defense in depth và những giới hạn của nó.
- Giữ nhất quán giữa policy của endpoint danh sách và endpoint đọc một object, không coi một permission `document:list` là quyền đọc mọi object.
- Bảo vệ cache, API batch, GraphQL resolver, export worker và các truy vấn gián tiếp.
- Kiểm thử BOLA/IDOR, cross-tenant, stale ACL, explicit deny, list/search side channel và TOCTOU ở mức dữ liệu thực tế.

## 2. Bài toán: cấp quyền cho một object khác với cả collection

Một endpoint đọc một tài liệu có thể làm:

```text
1. Xác thực actor.
2. Resolve tenant principal.
3. Tải document theo tenant và ID.
4. Kiểm document:read trên đúng object.
5. Chỉ khi PERMIT thì trả dữ liệu được phép.
```

Với collection, tập object có thể rất lớn. Không thể giả định user có quyền đọc tất cả vì được phép gọi route:

```http
GET /api/tenants/tenant-A/documents?pageSize=20
Authorization: Bearer <valid-access-token>
```

Trong tenant A có thể tồn tại:

| Object | Thuộc tính | Lan được phép thấy? |
| --- | --- | --- |
| `doc-1` | Owner Lan, `INTERNAL` | Có, nếu các điều kiện khác thỏa |
| `doc-2` | Owner Minh, `PRIVATE`, không có ACL cho Lan | Không |
| `doc-3` | Owner Minh, có ACL `document:read` cho Lan | Có |
| `doc-4` | Tenant B | Không, dù ID có bị đoán ra |
| `doc-5` | Tenant A, `RESTRICTED`, clearance của Lan thấp | Không |
| `doc-6` | Tenant A, `TENANT` visibility, Lan có quyền đọc tenant-wide | Có nếu policy cho phép |
| `doc-7` | Tenant A, đã bị xóa hoặc legal restriction | Theo policy; thường không hiển thị |

Vì thế, **“Lan có `document:list`”** có thể chỉ cho phép truy cập chức năng liệt kê, nhưng tập dòng nào được trả về vẫn phụ thuộc vào **quyền đối với từng object** và các điều kiện hiển thị.

### Thuật ngữ cần phân biệt

| Khái niệm | Nội dung |
| --- | --- |
| **List authorization** | Chủ thể có được sử dụng thao tác liệt kê trong scope này không? |
| **Collection filtering** | Những object cụ thể nào được phép xuất hiện trong kết quả? |
| **Object read authorization** | Chủ thể có được mở một object cụ thể và xem nội dung của nó không? |
| **Field-level authorization** | Trường nào của một object được phép trả về? |
| **Query/business filtering** | Những object phù hợp với tiêu chí tìm kiếm nghiệp vụ, trạng thái, ngày tháng? |
| **Aggregation authorization** | Số lượng, thống kê, facet và báo cáo nào có thể tính từ tập được phép? |

Một hệ thống có thể định nghĩa `list` chỉ cho phép xem một số metadata, còn `read` mới cho phép nội dung chi tiết. Khi đó tập object được phép **khám phá** có thể khác tập object được phép **đọc nội dung**. Hợp đồng API phải làm rõ hai khái niệm, không mặc định chúng giống nhau.

## 3. Bất biến bảo mật của collection filtering

Gọi:

```text
AllTenantObjects(T) = tập object thuộc tenant T
BusinessMatch(q, r) = object r khớp bộ lọc nghiệp vụ q
Discoverable(p, r, c) = policy cho principal p khám phá r trong context c
Readable(p, r, c) = policy cho p đọc nội dung r trong c
```

Tập kết quả list có thể được định nghĩa:

```text
VisibleResults(p, T, q, c) =
  { r ∈ AllTenantObjects(T)
    | BusinessMatch(q, r)
      AND Discoverable(p, r, c) }
```

Trong ứng dụng dùng cùng policy để list và read, `Discoverable` có thể chính là `Readable`; ở ứng dụng khác, chúng là hai phép kiểm độc lập. Dù chọn cách nào, **không trả một object nếu nó không thuộc tập được phép theo contract**.

Quy trình đúng:

```text
tenant scope
  ∩ business predicate
  ∩ policy predicate (subject/action/object/context)
  → authorized set
  → ORDER BY
  → LIMIT / cursor
  → field projection và response
```

Lưu ý thực tế: `WHERE`, `JOIN` và `ORDER BY` được optimizer sắp kế hoạch thực thi lại; mô tả trên là **ngữ nghĩa tập kết quả**: điều kiện bảo mật phải tham gia vào tập được phân trang, không phải chạy một phép lọc ứng dụng tùy tiện sau `LIMIT`.

### Bốn bất biến cần kiểm tra

1. **Không rò object trái quyền:** mọi object trả về phải thuộc đúng tenant và được phép hiển thị.
2. **Không rò metadata gián tiếp:** `totalCount`, facet, search suggestion, cursor và aggregate không tiết lộ object bị cấm ngoài chính sách.
3. **Không nâng quyền từ list sang read/export:** item xuất hiện trong list không tự làm mọi trường, attachment hoặc export được phép.
4. **Không dùng quyết định lỗi làm Permit:** PDP/PIP timeout, policy không match hoặc dữ liệu quyền thiếu đều không được mở tập kết quả.

## 4. Vì sao lọc sau khi phân trang là sai?

Một cách triển khai hay gặp:

```ts
// SAI: giới hạn tập ban đầu rồi mới lọc theo quyền từng object.
const page = await documents.findMany({
  where: { tenantId },
  take: 20,
  skip: 40
});
const result = [];
for (const document of page) {
  if (await policy.canRead(principal, document)) {
    result.push(document);
  }
}
return { items: result, totalCount: await documents.count({ tenantId }) };
```

Giả sử 20 dòng trong `page` chỉ có 2 dòng được phép; có thể có hàng trăm dòng hợp lệ ở phía sau nhưng người dùng nhận một trang 2 item. `totalCount` còn công bố toàn bộ tài liệu tenant chứ không phải số item được phép. Các hậu quả gồm:

- Trang có 0 item dù tài nguyên được phép vẫn tồn tại ở các trang khác.
- `hasNextPage` và `totalCount` sai hoặc lộ cấu trúc dữ liệu không có quyền.
- Không thể bảo đảm `pageSize` theo tập được phép.
- Độ trễ lớn vì hàng nghìn lượt hỏi PDP theo từng object (**N+1 authorization**).
- Sort/search được thực hiện trên tập chưa lọc, tạo side channel qua thứ tự và số lượng.

**Mục tiêu đúng** là đẩy điều kiện quyền vào **truy vấn nguồn dữ liệu**, hoặc dùng một cơ chế Resource Search / predicate đáng tin để thu được tập object được phép trước phân trang.

### Có bao giờ lọc ở ứng dụng được không?

Trong một số kiến trúc, policy quá phức tạp để biểu diễn hoàn toàn bằng SQL. Có thể cần batch evaluation hoặc kiểm tra sau truy vấn, nhưng phải:

- Bảo đảm **không phát object/metadata trước khi kiểm tra**.
- Không tính count, cursor, facet hoặc page size trên tập chưa lọc rồi đưa ra ngoài.
- Có chiến lược **scan theo cursor nội bộ** cho tới khi đủ item được phép hoặc hết tập, kèm giới hạn tài nguyên và xử lý partial/timeout đúng.
- Không gọi đây là pagination toàn tập chính xác nếu không thể bảo đảm.
- Ưu tiên query predicate/authorized IDs từ policy engine được hỗ trợ khi khả thi.

Post-filtering chỉ có thể an toàn khi được thiết kế lại toàn bộ ngữ nghĩa collection, không phải thêm `filter()` sau `LIMIT`.

## 5. Các nguồn quyền để tạo authorized set

Collection filtering không nhất thiết chỉ dựa vào một trường `owner_id`. Tùy hệ thống, một object có thể được đọc nhờ nhiều nguồn:

| Nguồn | Ví dụ | Yêu cầu khi lọc |
| --- | --- | --- |
| **Tenant membership** | Actor active ở tenant A | Không xem object tenant B |
| **Ownership** | `document.owner_principal_id = actor` | Owner hiện hành, không dùng owner do client khai |
| **Object ACL** | `document_acl` cấp `document:read` | Active, chưa hết hạn, đúng object và tenant |
| **Project membership** | Member project A1 được xem tài liệu project | Kiểm quan hệ project còn hiệu lực |
| **RBAC permission** | Role `reader` cho `document:read` trong tenant | Role/assignment active, scope đúng |
| **ABAC** | `classification <= clearance`; state và retention | Thuộc tính từ nguồn tin cậy, đủ mới |
| **Visibility/sharing** | `visibility=TENANT` | Chỉ trong tenant; không hiểu là public Internet |
| **Delegation** | User được ủy quyền đọc trong thời hạn | Validate grant, actor, scope, expiry |
| **Explicit deny / restriction** | Object bị khóa hoặc subject bị chặn | Phối hợp đúng precedence policy |

Một quyết định có thể dựa trên **hợp các đường cấp quyền** nhưng vẫn giao với **những điều kiện hạn chế bắt buộc**:

```text
AllowedObject =
  TenantOK
  AND PrincipalActive
  AND HasListOrDiscoverActionPermission
  AND DataClassificationOK
  AND ResourceStateOK
  AND (
      IsOwner
      OR HasActiveObjectGrant
      OR HasAuthorizedProjectAccess
      OR HasTenantWideReaderGrant AND VisibilityAllows
  )
  AND NOT ExplicitDeny
```

Đây là **policy minh họa** theo hướng permit khi đủ điều kiện và deny có ưu tiên. Một engine thực tế có thể có semantics kết hợp khác; khi chuyển thành SQL phải **giữ chính xác ngữ nghĩa** rule chính thức. Không tự lấy union của mọi allow rồi bỏ qua deny rule.

## 6. Ví dụ dữ liệu nhiều tenant và ACL

Giả sử các bảng:

```text
tenant_principals(tenant_id, id, account_id, status, clearance_rank)
documents(tenant_id, id, project_id, owner_principal_id,
          classification_rank, visibility, state, deleted_at, created_at)
document_acl(tenant_id, document_id, principal_id,
             permission_code, status, valid_until)
document_denials(tenant_id, document_id, principal_id, action, status)
role_assignments(tenant_id, principal_id, role_id, status)
role_permissions(tenant_id, role_id, permission_code)
```

Lan có `tenantPrincipal=tp-A-17`, `clearance_rank=2` (ví dụ mức `CONFIDENTIAL`), được gắn quyền đọc và có một số ACL. Minh có tài liệu private trong cùng tenant. Một truy vấn đúng không thể chỉ có:

```sql
SELECT id, title FROM documents WHERE tenant_id = :tenant_id;
```

Nó cần biểu diễn **đúng điều kiện object-level**; không phải mọi member đều có quyền xem mọi object trong cùng tenant.

### Schema với composite foreign key

Ví dụ PostgreSQL rút gọn:

```sql
CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    title TEXT NOT NULL,
    classification_rank SMALLINT NOT NULL CHECK (classification_rank BETWEEN 0 AND 3),
    visibility TEXT NOT NULL CHECK (visibility IN ('PRIVATE', 'TENANT')),
    state TEXT NOT NULL CHECK (state IN ('DRAFT', 'IN_REVIEW', 'PUBLISHED', 'ARCHIVED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_acl (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    permission_code TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    valid_until TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, document_id, principal_id, permission_code),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id)
);

CREATE TABLE document_denials (
    tenant_id UUID NOT NULL,
    document_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'REVOKED')),
    PRIMARY KEY (tenant_id, document_id, principal_id, action),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents (tenant_id, id)
);
```

Các bảng trên chỉ là **một phần** của mô hình. Production cần foreign key ràng buộc principal/project cùng tenant, index, quy tắc membership, audit, role definition, thời hạn assignment và policy về deny. Composite `(tenant_id, document_id)` giúp ACL không trỏ sang document khác tenant nhưng **không thay kiểm authorization** của người đọc.

## 7. SQL lọc trước phân trang với owner, ACL và visibility

Đầu vào `:tenant_id`, `:principal_id` và `:clearance_rank` phải đến từ **principal đã xác thực** và nguồn server đáng tin, không lấy trực tiếp từ request body. Giả sử một bước kiểm `document:list` đã thành công, membership/role còn hiệu lực và policy cho phép đọc object nếu owner, có ACL đọc hoặc visibility `TENANT` với grant tenant-wide phù hợp.

```sql
SELECT
    d.id, d.title, d.state, d.created_at
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance_rank
  AND d.state <> 'ARCHIVED'
  AND (
    d.owner_principal_id = :principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
        AND (a.valid_until IS NULL OR a.valid_until > CURRENT_TIMESTAMP)
    )
    OR (
      d.visibility = 'TENANT'
      AND :has_tenant_wide_read = TRUE
    )
  )
  AND NOT EXISTS (
    SELECT 1
    FROM document_denials AS deny
    WHERE deny.tenant_id = d.tenant_id
      AND deny.document_id = d.id
      AND deny.principal_id = :principal_id
      AND deny.action = 'document:read'
      AND deny.status = 'ACTIVE'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**Giải thích quan trọng:**

- `d.tenant_id = :tenant_id` chặn tài nguyên tenant khác.
- `classification_rank` lấy từ nguồn bảo mật đáng tin, không do client khai.
- Các nhánh owner/ACL/visibility mô tả **những con đường được cấp quyền** theo policy minh họa.
- `NOT EXISTS` thể hiện explicit deny có ưu tiên **nếu policy chính thức định nghĩa như vậy**.
- `ORDER BY ... LIMIT` chạy trên tập đã có predicate quyền.
- Chỉ chọn những cột có quyền đưa vào metadata list; `SELECT *` dễ vô tình lộ nội dung nhạy cảm.
- `:has_tenant_wide_read` phải được tính tại server từ grant/role hợp lệ, không nhận giá trị `true` từ query.

**Giới hạn của truy vấn:** nó không bao phủ mọi hệ thống có group nesting, quyền kế thừa project, delegated access, deny theo role, legal hold hoặc row-level ABAC phức tạp. Không được xem SQL này là bản sao của một policy engine khác nếu chưa chứng minh semantics tương đương.

### Tránh tạo duplicate dòng

`EXISTS` thường hữu ích cho quyền nhiều nguồn vì mỗi document chỉ xuất hiện một lần, bất kể có nhiều ACL phù hợp. Nếu dùng `JOIN` trực tiếp với bảng ACL và một document có nhiều grant, có thể tạo **bản ghi trùng**, sai phân trang và count. Khi phải dùng JOIN, cần bảo đảm uniqueness hoặc `DISTINCT`/grouping với hiểu biết về hiệu năng và sort.

## 8. Quyền list và quyền read có thể khác nhau

Một sản phẩm có thể định nghĩa:

- `document:list`: được khám phá danh sách metadata trong tenant/project.
- `document:read`: được đọc nội dung tài liệu cụ thể.
- `document:download`: được tải tệp đính kèm hoặc bản gốc.
- `document:export`: được xuất một tập dữ liệu hoặc kết quả tìm kiếm.

Ví dụ reviewer có thể biết **một tài liệu đang chờ duyệt** nhưng chưa được đọc dữ liệu nhạy cảm cho tới khi được phân công. Trong trường hợp đó:

| Quyền | Metadata có thể thấy | Nội dung có thể thấy |
| --- | --- | --- |
| `document:list` có scope | ID tham chiếu và trạng thái được policy cho phép | Không nhất thiết |
| `document:read` trên object | Metadata và các field được phép | Có thể có, theo field policy |
| `document:download` | Metadata cần tạo link | Tệp được phép tải, nếu resource/ACL thỏa |
| `document:export` | Tập và field đã được cấp | File/export job theo policy riêng |

**Không được dùng một lần `canList=true` để suy `canRead=true` cho mọi item**, cũng không được tự coi việc được đọc một object là quyền export hàng loạt.

### Hai lớp kiểm tra

```text
Request có được gọi endpoint list không?
    -> PEP kiểm document:list trong tenant/project.

Object X có được xuất hiện trong collection không?
    -> Policy kiểm discover/read scope của đúng X.

Field Y của X có được trả về không?
    -> Projection/redaction theo policy field-level.
```

Nếu ứng dụng thiết kế `list` bao gồm quyền đọc một số metadata, hãy mô tả chính xác **các field ấy** để cả truy vấn lẫn serializer tuân thủ.

## 9. Phân trang đúng trên tập được phép

### OFFSET pagination

Với quyền lọc ngay trong SQL:

```sql
SELECT d.id, d.title
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* policy predicate đáng tin ở đây */
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size OFFSET :offset;
```

Đoạn `/* policy predicate ... */` chỉ là **placeholder**: không được triển khai query thật khi chưa thay bằng điều kiện quyền. `OFFSET` giúp minh họa tính đúng đắn của việc lọc trước limit, nhưng khi dữ liệu lớn, OFFSET cao có thể tốn kém và dễ gặp thay đổi thứ tự do insert/delete.

### Keyset pagination

Keyset thường thích hợp hơn khi collection lớn. Với sort (`created_at DESC, id DESC`):

```sql
SELECT d.id, d.title, d.created_at
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :clearance_rank
  AND /* toàn bộ predicate object-level */
  AND (
    :cursor_created_at IS NULL
    OR (d.created_at, d.id) < (:cursor_created_at, :cursor_id)
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :limit_plus_one;
```

Ở đây policy predicate vẫn phải được thay bằng phép lọc thật. Dấu `<` áp dụng cho sort **giảm dần** trong mẫu. Cursor nên chứa thứ tự sort và giá trị khóa ổn định; server cần validate tenant, principal, filter và giới hạn/sort được phép.

### Không tin cursor do client chế tạo

Cursor có thể được ký hoặc mã hóa/ánh xạ server-side để giảm khả năng sửa. Tuy vậy, cursor **không phải vé cấp quyền**; mọi trang mới vẫn phải được đánh giá theo tenant/principal và chính sách hiện hành.

Một cursor có thể bao gồm:

```json
{
  "tenantId": "tenant-A",
  "principalId": "tp-A-17",
  "sort": "created_at_desc_id_desc",
  "lastCreatedAt": "2026-11-20T09:00:00Z",
  "lastId": "doc-A-19",
  "filterHash": "sha256-of-canonical-filter",
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

Đây là **payload minh họa**. Không nên chỉ Base64 JSON mà coi là chống sửa; có thể dùng chữ ký MAC hoặc token opaque phía server, và không đưa dữ liệu nhạy cảm vào cursor nếu client đọc được. Giá trị hết hạn và hash filter cần được kiểm đúng khi xử lý.

## 10. COUNT, hasNextPage, facets và aggregation

Collection metadata cũng có thể tiết lộ thông tin.

### COUNT phải dùng cùng security predicate

```sql
SELECT COUNT(*)
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* cùng authorized-object predicate với list */
  AND /* cùng business filter của request */;
```

Nếu list chỉ trả 7 tài liệu mà `COUNT(*)` trả 10.000, hệ thống tiết lộ lượng tài liệu nằm ngoài quyền. Nếu không thể tính count chính xác với policy động, có thể **không trả exact count** hoặc cung cấp metadata có quy tắc rõ và không làm lộ ngoài phạm vi.

### `hasNextPage` cũng phải được tính trên tập được phép

Một kỹ thuật là truy vấn `page_size + 1` **trên tập đã lọc**, giữ `page_size` item và dùng item dư để quyết định `hasNextPage`. Không dùng “còn bản ghi sau offset trong toàn tenant” làm bằng chứng có trang tiếp theo cho user.

### Facet, search suggestion và aggregation

Ví dụ UI hiển thị:

```text
Tag "M&A": 26 tài liệu
Owner "CEO": 4 tài liệu
Classification "RESTRICTED": 13 tài liệu
```

Ngay cả khi user không nhìn thấy nội dung, những con số này có thể tiết lộ tài liệu nhạy cảm. Facet chỉ nên tính từ **authorized set** theo đúng contract. Điều tương tự áp dụng cho:

- Autocomplete tên tài liệu, tên khách hàng, owner.
- Search ranking và snippet.
- Dashboard thống kê, histogram, top category.
- Tổng dung lượng, thời điểm cập nhật mới nhất.
- GraphQL `totalCount` và `pageInfo`.
- API trả danh sách ID nhưng không trả nội dung.

**Không chỉ bảo vệ các dòng trả về; cần bảo vệ mọi tín hiệu suy ra từ những dòng bị cấm.**

## 11. Kết hợp ABAC với collection filtering

ABAC dùng thuộc tính của subject/resource/context:

```text
subject:
  tenant_id = tenant-A
  clearance_rank = 2
  project_memberships = [A1]

resource:
  tenant_id = tenant-A
  classification_rank = 3
  project_id = A1
  visibility = PRIVATE

action = document:list
context = authenticated session, policy version, request scope
```

Dù subject thuộc project A1, tài nguyên có classification rank 3 vượt clearance 2 nên không được đưa vào tập list nếu policy yêu cầu kiểm clearance.

Các predicate ABAC thường xuất phát từ:

| Điều kiện | Cách thể hiện trong query |
| --- | --- |
| Tenant equality | `d.tenant_id = :tenant_id` |
| Clearance | `d.classification_rank <= :verified_clearance` |
| Resource state | `d.state IN ('DRAFT', 'PUBLISHED')` theo policy |
| Owner | `d.owner_principal_id = :principal_id` |
| Project member | `EXISTS` từ bảng membership theo tenant/project |
| ACL active | `EXISTS` grant còn hiệu lực đúng action |
| Deny | `NOT EXISTS` active deny phù hợp, nếu policy định nghĩa deny override |
| Retention restriction | Điều kiện `legal_hold` hoặc trạng thái compliance phù hợp |

Không phải rule ABAC nào cũng chuyển thành SQL đơn giản. Ví dụ **time windows**, policy phụ thuộc external attribute hoặc relations nhiều tầng có thể cần bộ dựng predicate đáng tin hoặc một dịch vụ Resource Search.

### Sai lệch semantics giữa list và read

Một lỗi khó phát hiện là:

- API đọc object hỏi PDP và đúng policy.
- API list có SQL viết tay, **quên deny rule mới** hoặc không xét ACL expiry.

Kết quả: list lộ metadata của object mà read đã Deny. Để tránh:

1. Có **định nghĩa policy chung** hoặc một cách biên dịch/predicate chính thức.
2. Viết **contract tests**: mọi item được list phải thỏa policy discover/read tương ứng.
3. Khi thay đổi rule, kiểm cả endpoint list/search/count/export.
4. Ghi version policy/predicate và theo dõi rollout.
5. Không dùng bảng quyền “rút gọn” không có chiến lược đồng bộ/invalidation.

## 12. Dùng PDP hoặc policy engine để lọc tập kết quả

Về mặt kiến trúc, có ba cách:

| Cách làm | Ưu điểm | Hạn chế cần xử lý |
| --- | --- | --- |
| **SQL predicate thống nhất với policy** | Lọc sớm trong database; hiệu năng và phân trang tốt | Dễ drift nếu viết tay và policy thay đổi |
| **Resource Search / predicate từ policy engine** | Có thể giữ semantics giữa PDP và query | Chỉ dùng nếu engine/adapter thực sự hỗ trợ; bảo vệ compilation, scoping và query |
| **Batch evaluation theo object** | Dùng được với policy không chuyển thành SQL | Tốn chi phí, khó count/pagination; cần scan an toàn và giới hạn |

Một số hệ thống authorization hỗ trợ **resource search**, xác định object có thể truy cập hoặc tạo điều kiện query. Không được giả định mọi PDP, mọi giao thức AuthZEN hoặc mọi phiên bản thư viện đều hỗ trợ cùng kiểu query filtering; hãy dựa vào contract thực của stack.

### Kiểm tính tương đương policy

Nếu PDP quyết định:

```text
PERMIT document:read khi:
  same_tenant
  AND (owner OR active_acl OR eligible_project_role)
  AND clearance_ok
  AND not_explicitly_denied
```

thì bộ lọc collection phải phản ánh **cùng logic** với chính sách cho quyền khám phá. Một SQL chỉ xét `owner OR active_acl` nhưng bỏ `not_explicitly_denied` là chưa đủ. Khi policy có điều kiện ở mức request (MFA, risk score), query cũng cần xét **context đã được xác minh** hoặc chặn list nếu không thể đánh giá.

## 13. PostgreSQL Row-Level Security (RLS)

**RLS** là cơ chế PostgreSQL giới hạn những dòng một database role được phép đọc/ghi dựa trên policy ở database. Nó hữu ích như **defense in depth** để giảm nguy cơ quên tenant filter, nhưng **không thay thế toàn bộ PEP/PDP hoặc policy object-level của ứng dụng**.

### Ví dụ chỉ bảo vệ tenant

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

**Chỉ là tenant isolation.** Nếu app role đã vào tenant A, policy này **chưa kiểm owner, ACL, classification, role, action hoặc field-level permissions**. Không thể cho rằng bật RLS như trên đồng nghĩa đã giải quyết BOLA trong cùng tenant.

Để dùng session context an toàn với connection pool:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
-- SELECT/UPDATE chạy bằng cùng transaction và DB role app_runtime.
COMMIT;
```

`true` trong `set_config` đặt giá trị trong phạm vi transaction; thiết kế cần bảo đảm **mọi query bảo vệ đi qua transaction/context đúng** và không dùng session state còn sót từ request trước. Một tenant ID **do client tự gửi** không được đặt vào RLS mà chưa xác thực principal và membership.

### Cảnh báo khi dùng RLS

- Database **owner**, superuser và role có `BYPASSRLS` có thể không chịu policy giống app runtime; `FORCE ROW LEVEL SECURITY` xử lý một số trường hợp liên quan owner nhưng không vô hiệu hóa superuser/BYPASSRLS.
- App runtime phải dùng database role phù hợp, **không có quyền bypass**.
- Một RLS tenant policy chỉ là tầng phòng vệ; object authorization vẫn phải được kiểm theo cùng quyền và điều kiện.
- Policy tham chiếu bảng ACL có thể có vấn đề privilege, recursion hoặc hiệu năng; cần thiết kế kỹ thay vì nhét mọi logic vào một biểu thức RLS chưa thử nghiệm.
- Các bảng liên quan, view, function `SECURITY DEFINER` và đường đọc replica/analytics phải được review riêng.
- Context do ứng dụng gắn vào session DB phải đến từ authentication và tenant membership đáng tin.

Không dùng RLS làm lý do bỏ kiểm quyền trên `document:export`, thay ACL, share link, field-level redaction hay gọi service bên ngoài.

## 14. TypeScript: xử lý list với predicate ở repository

Một API dễ kiểm toán nên đặt ranh giới:

1. Xác thực actor.
2. Resolve tenant principal đang hoạt động.
3. Kiểm `document:list` trên scope được yêu cầu.
4. Xây truy vấn có **authorized-object predicate** từ dữ liệu server.
5. Áp dụng filter/sort/cursor đã validate.
6. Chỉ đọc và serialize field thuộc contract list.

Ví dụ TypeScript theo mô hình repository:

```ts
type DocumentListQuery = {
  search?: string;
  projectId?: string;
  pageSize: number;
  cursor?: string;
  sort: "newest" | "oldest";
};

async function listDocuments(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const input: DocumentListQuery = validateListQuery(req.query);

  const principal = await tenantPrincipals.resolveActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const allowedToList = await authorization.canListDocuments({
    principal, tenantId, projectId: input.projectId
  });
  // Hàm trên phải fail closed khi PDP lỗi/không trả PERMIT.
  if (!allowedToList) throw new ForbiddenError();

  const cursor = input.cursor
    ? await cursors.verifyAndDecode({
        token: input.cursor,
        tenantId,
        principalId: principal.id,
        query: input
      })
    : null;

  const result = await documents.findVisiblePage({
    tenantId,
    principalId: principal.id,
    verifiedClearance: principal.clearanceRank,
    tenantWideRead: principal.canReadTenantVisibleDocuments,
    projectId: input.projectId,
    search: input.search,
    sort: input.sort,
    pageSize: Math.min(input.pageSize, 100),
    cursor,
    policyVersion: authorization.currentPolicyVersion
  });

  // findVisiblePage phải lọc quyền trong query TRƯỚC LIMIT/cursor,
  // và chỉ trả các field được phép có mặt trong list response.
  return res.json({
    items: result.items.map(toAllowedListProjection),
    nextCursor: result.nextCursor
  });
}
```

**Đây là code minh họa, không phải API thực có sẵn.** Những thuộc tính như `principal.canReadTenantVisibleDocuments` và `clearanceRank` phải được tính bởi backend từ nguồn đã xác thực, có kiểm tra tình trạng membership và phiên bản quyền. `findVisiblePage` **không được** triển khai dưới dạng `findAll → paginate → filter`.

### Không tự nối SQL từ query string

Sort/filter được client chọn phải dùng **allowlist**; giá trị query được bind parameter. Ví dụ không an toàn:

```ts
// SAI: client điều khiển SQL identifier và predicate.
const sql = "SELECT * FROM documents ORDER BY " + req.query.sort;
```

Hướng đúng:

```ts
const SORT_SQL: Record<"newest" | "oldest", string> = {
  newest: "d.created_at DESC, d.id DESC",
  oldest: "d.created_at ASC, d.id ASC"
};

// sort đã qua validate enum; data values luôn dùng bind parameters.
const orderBy = SORT_SQL[input.sort];
```

Không được nhận SQL predicate quyền trực tiếp từ client. Nếu cần dynamic query builder, dùng API tham số hóa và AST/predicate được hệ thống quản trị chính sách tin cậy tạo.

## 15. GraphQL, DataLoader và nested collections

GraphQL đặc biệt dễ bỏ sót vì một response có nhiều cấp quan hệ:

```graphql
query {
  projects {
    id
    documents {
      edges {
        node {
          id
          title
          owner { email }
        }
      }
      totalCount
    }
  }
}
```

**Không chỉ bảo vệ root resolver.** Mỗi tập lồng nhau cần:

- Quyền liệt kê project tương ứng.
- Tenant/project scope cho collection `documents`.
- Quyền xuất hiện của từng document.
- Field-level policy với `owner.email` hoặc thông tin nhạy cảm.
- `totalCount` trên tập document được phép.
- Cursor/pagination không vượt parent scope.

### DataLoader không làm biến mất authorization

DataLoader giúp gom nhiều truy vấn giảm N+1, nhưng cache key phải tránh rò giữa user hoặc tenant. Không dùng một loader global có key `documentId` mà không xét tenant/authorization context. Nếu DataLoader trả object chưa kiểm quyền cho resolver khác, mọi resolver vẫn phải thực hiện enforcement đúng.

Một cách thiết kế là **loader scoped theo request** kết hợp tenant/principal, với repository có điều kiện quyền. Ngoài ra, nếu field sensitivity khác nhau giữa resolver, cần projection/redaction sau khi xác minh quyền field-level.

## 16. Search, index và hệ thống phân tích

Ứng dụng có thể tìm kiếm qua Elasticsearch/OpenSearch, vector search hoặc một search service riêng. Index thường chứa metadata hoặc snippet:

```text
searchIndex:
  docId, tenantId, title, owner, tags, classification, bodySnippet
```

Nếu chỉ áp quyền **sau khi nhận top 10** từ index:

- Top 10 có thể toàn tài liệu ngoài quyền, còn tài liệu hợp lệ không bao giờ tới UI.
- Total hits/facet có thể tiết lộ tập index ngoài quyền.
- Snippet đã lọt ra network/log trước khi được cắt khỏi response.

Giải pháp phải xét độ bảo đảm của search engine:

1. Tích hợp security predicate/tenant filter trong truy vấn index nếu có thể, và đồng bộ ACL/attribute có kiểm soát.
2. Với policy phức tạp, dùng authorized-ID filter hoặc một lớp truy vấn đáng tin; nếu kết quả có thể stale, xác minh lại item nhạy cảm trước khi phát.
3. Không trả raw total hits/facet từ tập chưa được lọc quyền.
4. Có chiến lược khi ACL hoặc classification thay đổi nhưng index chưa đồng bộ.
5. Không xem index là nguồn có thẩm quyền cho một quyền vừa bị thu hồi nếu SLA yêu cầu hiệu lực ngay.

### Vector search và RAG

RAG có thể lấy các chunk từ tài liệu rồi đưa vào ngữ cảnh mô hình ngôn ngữ. **Collection filtering phải xảy ra trước khi chunk bị đưa vào prompt, log hoặc response**. Lọc kết quả hiển thị sau khi mô hình đã nhận chunk bí mật là quá muộn. Tenant, ACL, classification và chính sách chia sẻ phải được thực thi trên toàn bộ đường retrieval.

## 17. Export, batch job và báo cáo nền

`document:list` hoặc `document:read` không tự cấp quyền `document:export`. Export còn có rủi ro số lượng lớn và lưu file ngoài đường request:

```mermaid
flowchart TD
    A["User yêu cầu export"] --> B["PEP: authentication + tenant principal"]
    B --> C{"Có document:export trên scope?"}
    C -- "Không" --> X["DENY; không tạo job"]
    C -- "Có" --> D["Tạo job có scope + initiator + policy/version"]
    D --> E["Worker xác thực service identity và nạp job tin cậy"]
    E --> F["Kiểm lại quyền hiện hành của initiator/scope"]
    F --> G{"PERMIT?"}
    G -- "Không" --> X2["Không phát artifact; audit"]
    G -- "Có" --> H["Truy vấn collection đã lọc theo quyền"]
    H --> I["Lọc field, tạo file ở private storage"]
    I --> J["Kiểm soát quyền tải artifact và link hết hạn"]
```

Điểm cần nhớ:

- **Job creation** phải được phân quyền riêng cho action export.
- **Worker** có service principal; không được dùng đặc quyền hệ thống để vượt quyền người khởi tạo.
- Query xuất dữ liệu phải dùng cùng **scope object và field-level policy** thích hợp, không dùng `SELECT * WHERE tenant_id=?`.
- Nếu quyền bị thu hồi trong lúc chờ job, có thể cần hủy hoặc đánh giá lại theo SLA revocation.
- Đường **download artifact** cần authentication/authorization, TTL và phạm vi người nhận.
- Khi worker đã tạo file tạm nhưng xác minh cuối thất bại, không công khai file; xử lý xóa/cách ly và audit.

Batch API cập nhật nhiều object cũng cần lọc/kiểm **từng object** hoặc đánh giá tập rõ ràng. `UPDATE documents SET ... WHERE id IN (...)` chỉ theo ID client gửi là một lỗi BOLA nếu thiếu tenant và predicate quyền.

## 18. Field-level filtering và projection

Lọc object đúng **chưa chắc** trả mọi cột an toàn. Một item có thể được phép xuất hiện trong list nhưng không được hiển thị:

- `owner.email` hoặc thông tin nhân sự.
- `classification`/`confidentiality_notes`.
- Nội dung tài liệu, attachment URL.
- Trường `salary` hoặc `personal_id`.
- ACL và danh sách collaborator.

### Chọn cột có chủ đích

```sql
SELECT d.id, d.title, d.state, d.created_at
FROM documents d
WHERE d.tenant_id = :tenant_id
  AND /* authorized-object predicate */
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

Các ví dụ SQL dùng placeholder policy predicate **không phải lệnh được phép chạy nguyên trạng**. Dù truy vấn đã lọc đúng object, phải chọn field theo **list contract** và policy hiện hành. Với field-level ABAC, có thể cần serializer hoặc view riêng áp dụng redaction sau khi xác minh quyền.

### Tránh gửi dữ liệu bí mật rồi để frontend ẩn

`res.json(documents.map(d => d))` có thể vô tình phát cả trường internal mà UI không hiển thị. Frontend masking không bảo vệ network response, devtools, cache trung gian hoặc log. Dùng **allowlist projection** và test assertion rằng forbidden fields không có trong JSON.

## 19. Consistency, TOCTOU và quyền thay đổi trong lúc phân trang

Giả sử:

```text
t1: Lan có ACL read của doc-42.
t2: Request list bắt đầu; predicate xác định doc-42 được phép.
t3: Admin thu hồi ACL doc-42.
t4: Server phân trang và trả doc-42 dựa trên snapshot cũ.
```

Đây là vấn đề **time-of-check to time-of-use (TOCTOU)** và nhất quán. Tùy hợp đồng revocation:

- Với request ngắn chạy trong một snapshot DB nhất quán, có thể chấp nhận trạng thái quyền tại snapshot theo chính sách hệ thống.
- Nếu yêu cầu thu hồi **có hiệu lực tức thời trước khi phát dữ liệu**, phải có cơ chế kiểm lại/locking/version fencing hoặc enforcement phù hợp với policy.
- Pagination nhiều request không bảo đảm một snapshot cố định: quyền thay đổi giữa các trang; cursor không phải phép cấp quyền lâu dài.
- Không dùng cached `PERMIT` của trang trước cho mọi trang sau mà không xét expiry, action, tenant, resource và policy version.

### Transaction snapshot không thay thế quyền

Isolation `REPEATABLE READ` có thể cung cấp snapshot ổn định cho **một transaction**, nhưng không bảo đảm tất cả dữ liệu phân quyền ở dịch vụ ngoài đồng bộ, cũng không tự đáp ứng yêu cầu thu hồi tức thời. Không giữ transaction mở xuyên suốt user cuộn nhiều trang; đó là rủi ro hiệu năng và tài nguyên.

### Đặc thù của quyền theo relationship

Object có thể chuyển owner, chuyển project hoặc được share/revoke liên tục. Khi một thao tác ghi/batch phụ thuộc trạng thái này, hãy dùng **conditional update**:

```sql
UPDATE documents AS d
SET state = 'ARCHIVED'
WHERE d.tenant_id = :tenant_id
  AND d.id = :document_id
  AND d.state = 'PUBLISHED'
  AND d.version = :expected_version
  AND /* quyền thực thi archive hợp lệ tại điểm commit */
RETURNING d.id;
```

`/* quyền ... */` là placeholder yêu cầu triển khai thật; câu lệnh này nhấn mạnh không được chỉ dựa vào một danh sách ID đã lấy từ request trước. Nếu quyền ở bảng khác, cần transaction, lock hoặc re-evaluation theo thiết kế nhất quán.

## 20. Cache kết quả collection và dữ liệu phân quyền

Cache giúp hiệu năng nhưng có thể làm lộ object khi key quá rộng:

```text
Sai:
  cacheKey = "documents:tenant-A:page1"

An toàn hơn về hướng thiết kế:
  cacheKey = principal + tenant + action + filter + sort
             + pagination + policyVersion + attributeVersions
```

Ví dụ sai: Minh tạo cache danh sách 50 tài liệu; Lan gọi cùng tenant và được dùng response của Minh dù không có ACL tương ứng. Một response đã lọc theo user **không được cache như public tenant response**.

Để thiết kế:

1. **Khóa cache đầy đủ** gồm actor/principal, tenant, scope, action, filter, sort, cursor, policy/ACL version khi phù hợp.
2. Cache **field projection** cũng gắn quyền field-level; không chỉ cached object IDs.
3. Có **invalidation** cho membership, ACL, owner, classification, visibility hoặc policy thay đổi.
4. TTL ngắn và SLA thu hồi tương ứng; không dùng stale Allow sau hết hiệu lực.
5. Kiểm `Cache-Control` hoặc cấu hình CDN: tránh public/shared caching của response theo user chứa dữ liệu nhạy cảm.
6. Nếu cache bị mất hoặc không hợp lệ, đánh giá lại theo nguồn quyền đáng tin; không fallback thành “toàn bộ collection”.

Trong hệ thống phân quyền phức tạp, cache **dữ liệu không nhạy cảm và query plan** thường an toàn hơn cache lâu dài một tập ID đã Permit mà không có cơ chế invalidation rõ.

## 21. Response, lỗi và chống lộ thông tin

Một API danh sách có thể trả:

```json
{
  "items": [
    {"id": "doc-1", "title": "Bản nháp A", "state": "DRAFT"},
    {"id": "doc-3", "title": "Tài liệu chia sẻ", "state": "PUBLISHED"}
  ],
  "nextCursor": null
}
```

Response không cần tiết lộ `deniedCount` hoặc “đã ẩn 9.998 tài liệu”. Nếu có quyền list nhưng không có object nào hợp lệ, kết quả rỗng **có thể là đúng**, miễn không phải do lọc sai sau pagination.

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Chưa xác thực để dùng private list | `401` theo hợp đồng authentication |
| Có identity nhưng thiếu quyền gọi list trong tenant | `403` hoặc `404` phù hợp |
| Có quyền list, không có object đủ điều kiện | `200` với `items=[]`, metadata không tiết lộ |
| Filter trên một project ngoài quyền | Không trả project metadata; `403/404` theo policy |
| PDP/PIP không thể xác minh điều kiện bắt buộc | Fail closed; `5xx` phù hợp, không trả danh sách chưa lọc |
| Cursor sai chữ ký hoặc không khớp scope | Từ chối cursor, không dùng để vượt quyền |
| Query quá rộng | Validate giới hạn/filter/rate; không bỏ predicate bảo mật |

Không trả chi tiết role, ACL hoặc lý do deny liên quan object bí mật trong lỗi bên ngoài. Audit nội bộ có thể chứa reason code thích hợp với quyền truy cập hạn chế.

## 22. Hiệu năng và khả năng mở rộng

Một bộ lọc đúng nhưng quá chậm có thể gây timeout và làm ứng dụng không khả dụng. **Tối ưu hiệu năng không được đổi lấy việc nới quyền**.

### Kỹ thuật thường dùng

| Kỹ thuật | Lợi ích | Điều kiện |
| --- | --- | --- |
| Index `(tenant_id, created_at DESC, id DESC)` | Hỗ trợ phạm vi tenant và keyset sort | Phù hợp workload truy vấn thực |
| Index ACL theo `tenant_id, document_id, principal_id, permission_code` | Tăng tốc `EXISTS` object grant | Cân nhắc active/expiry và số lượng grant |
| Query `EXISTS` | Tránh duplicate row khi có nhiều grant | Đúng ngữ nghĩa policy |
| Batch/compiled predicate | Giảm N+1 PDP evaluation | Bộ lọc giữ semantics của policy chính thức |
| Keyset pagination | Hiệu quả với tập lớn | Thứ tự ổn định và cursor bảo vệ |
| Denormalized search index | Search nhanh | Đồng bộ ACL/classification, xử lý stale quyền |
| Materialized authorized set | Có thể hỗ trợ workload đặc thù | Cần version/invalidation/revocation đáng tin |
| Circuit breaker của PDP/PIP | Giảm bão request khi dependency lỗi | **Fail closed**, không trả toàn bộ collection |

Các chỉ số:

- P95/P99 list latency và query scan size theo tenant.
- Số dòng nguồn phải quét so với số item hợp lệ trả về.
- Tỷ lệ timeout PDP/PIP hoặc lỗi biên dịch predicate.
- Số request bị từ chối do scope/tenant mismatch.
- Sự sai khác giữa kết quả `canRead` một object và kết quả discover/list của cùng object.
- Chỉ số cache hit/miss và invalidation lag.
- Tỷ lệ partial/empty page bất thường, nếu query có bước scan nhiều vòng.

Không dùng `principalId` hoặc `resourceId` làm metric label cardinality cao; dùng trace/log có kiểm soát để điều tra.

## 23. Kiểm toán collection filtering

Thực thi collection cần audit ở mức **action và scope**, đặc biệt với export và truy vấn lớn.

```json
{
  "eventType": "authorized_collection_queried",
  "requestId": "req-87a",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:list",
  "resourceType": "document",
  "scope": "project-A1",
  "policyVersion": "documents-policy-v9",
  "filterVersion": "filter-v4",
  "resultCount": 12,
  "enforcementOutcome": "SUCCEEDED"
}
```

Đây là **event nội bộ minh họa**. Cần cân nhắc log `resultCount`, filter, query text hoặc title vì chúng có thể là dữ liệu nhạy cảm. Không log raw access token, toàn bộ danh sách object, nội dung document hoặc metadata ngoài quyền.

Phân biệt:

- **Authorization decision:** được phép gọi action list/export không?
- **Collection enforcement:** truy vấn đã lọc bằng predicate và scope nào?
- **Result disclosure:** thực tế đã trả/phát bao nhiêu object/field?
- **Policy change:** thay đổi role, ACL, owner/classification hoặc policy nào tác động tới filter?

Audit “PERMIT” ở bước list **không chứng minh** mỗi object đã được lọc đúng; phải có kiểm thử và observability tập kết quả.

## 24. Lỗi triển khai thường gặp

**1. Chỉ kiểm role trước khi list.** `editor` ở tenant A được đọc cả object private không có ACL.

**2. Lọc sau `LIMIT/OFFSET`.** Trang ít item, count và nextCursor sai, còn rò metadata.

**3. `COUNT(*)` trên toàn tenant.** Trả số object bí mật dù item đã được lọc đúng.

**4. Chỉ lọc tenant, bỏ object ACL.** Member tenant xem dữ liệu riêng của người khác.

**5. Bỏ explicit deny/ABAC.** SQL tự viết lệch policy PDP dùng ở endpoint item.

**6. Ghép permission vào query từ body.** Client gửi `hasTenantRead=true` để xem mọi tài liệu.

**7. JOIN ACL gây duplicate.** Một object xuất hiện nhiều lần, làm sai phân trang.

**8. Lấy search top-N rồi mới kiểm quyền.** Có kết quả hợp lệ bị bỏ sót, raw facet/snippet có thể lộ.

**9. RLS bị bypass bởi DB owner/superuser.** Ứng dụng tưởng có policy nhưng dùng role không chịu enforcement.

**10. RLS context lẫn giữa connection pool.** Tenant A được đặt trong session và bị tái dùng cho request B.

**11. GraphQL nested resolver không kiểm object.** Root query được bảo vệ nhưng nested collection hoặc owner field lộ dữ liệu.

**12. Cache response của user dưới key tenant chung.** User khác nhận danh sách ngoài quyền.

**13. Export worker dùng quyền service toàn cục.** API đã lọc nhưng file export lấy toàn bộ tenant.

**14. Không recheck khi ACL bị thu hồi.** Cursor/job/Permit cũ vẫn phát dữ liệu.

**15. Projection quá rộng.** Object đúng quyền nhưng `SELECT *` phát field nhạy cảm.

**16. Trả thông tin “có 50 mục bị ẩn”.** Chính số mục bị ẩn tiết lộ metadata ngoài phạm vi.

**17. Unknown policy/missing PIP thành mặc định allow.** Lỗi hạ tầng mở collection.

**18. Batch update chỉ kiểm một object.** Được sửa ID đầu, sau đó cập nhật cả danh sách client gửi.

## 25. Ma trận kiểm thử object collection filtering

Dữ liệu mẫu:

- Tenant A có Lan (`editor`, clearance `CONFIDENTIAL`), Minh (`viewer`, clearance `INTERNAL`), Hoa (`auditor`).
- Tenant B có các document khác và một document dùng ID trùng nếu ID chỉ unique trong tenant.
- `doc-A-1`: owner Lan, `DRAFT`, `INTERNAL`.
- `doc-A-2`: owner Minh, `PRIVATE`, không share cho Lan.
- `doc-A-3`: owner Minh, ACL read cho Lan còn hiệu lực.
- `doc-A-4`: classification `RESTRICTED`, cao hơn clearance Lan.
- `doc-A-5`: `TENANT` visibility nhưng Lan không có tenant-wide permission trong một ca test.
- `doc-A-6`: explicit deny cho Lan dù một grant allow khác còn tồn tại.
- Có 100 object ngoài quyền được tạo trước các object hợp lệ theo sort.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Chủ sở hữu | Lan list tài liệu mình có quyền khám phá | `doc-A-1` xuất hiện |
| Private object người khác | Lan list `doc-A-2` không có ACL | Không xuất hiện, không lộ metadata |
| ACL active | Lan list `doc-A-3` có grant read | Xuất hiện nếu các điều kiện khác thỏa |
| ACL expired | Grant `doc-A-3` đã hết hạn | Không xuất hiện |
| ACL revoked | Grant bị thu hồi trước request mới | Không xuất hiện theo SLA thu hồi |
| Explicit deny | `doc-A-6` có allow và deny | Không xuất hiện nếu deny-override là policy |
| Classification cao | Lan clearance 2, `doc-A-4` rank 3 | Không xuất hiện |
| Tenant-wide visibility | Object `TENANT` nhưng user không có quyền đọc tenant-wide | Không xuất hiện |
| Cross-tenant ID | Lan request tenant A với ID object B | Không trả object B |
| Trùng document ID | A và B có cùng ID | Trả đúng object tenant A |
| Membership inactive | Lan bị suspend tại A | Không trả collection private |
| Role thiếu action list | Principal có read một object nhưng không có quyền list theo contract | Route list từ chối, object read có thể vẫn được phép |
| Role list nhưng không read | Principal chỉ được xem metadata | Chỉ trả projection discover hợp lệ |
| Read detail ngoài scope | User đoán ID từ URL | Bị chặn bởi object-level policy |
| Post-filter pagination | 100 object không có quyền đứng trước 7 object hợp lệ | Trang được tính theo authorized set, không rỗng giả |
| OFFSET pagination | Có đủ object được phép nhiều trang | Page size/offset đúng trên tập được phép |
| Keyset pagination | Cursor của trang trước | Không trùng, không bỏ sót do lỗi cursor trong snapshot ổn định |
| Cursor giả | Client sửa tenant/lastId/pageSize trong cursor | Reject hoặc validate đúng, không nới quyền |
| Cursor khác principal | Minh dùng cursor của Lan | Không lấy dữ liệu theo quyền Lan |
| COUNT | 7 visible, 10.000 tenant records | Count theo visible set hoặc không trả count |
| hasNextPage | Còn object ngoài quyền nhưng không còn object hợp lệ | `hasNextPage=false` |
| Facets | Các tag chỉ tồn tại trên hidden object | Không có thống kê tag ngoài quyền |
| Search autocomplete | Nhập tên object bí mật | Không trả tên/snippet trái quyền |
| Search index stale ACL | Index còn grant cũ sau revoke | Không phát dữ liệu trái SLA |
| Aggregation | Dashboard thống kê theo owner/classification | Chỉ tính từ tập được phép |
| JOIN nhiều grants | Một doc có 3 ACL active | Không nhân bản item, count đúng |
| Invalid sort field | Client gửi SQL fragment vào sort | Reject, không SQL injection |
| Filter phá scope | Client tìm `tenantId=B` trên endpoint A | Không vượt tenant A |
| GraphQL nested | Query projects → documents → owner.email | Mỗi cấp/field được phân quyền |
| DataLoader cache | Hai request khác user/tenant chung server | Không rò object qua cache |
| RLS tenant scope | Query cố tình quên `WHERE tenant_id` | DB role runtime bị RLS chặn ngoài tenant |
| RLS bypass | Đường query dùng superuser/BYPASSRLS | Test phát hiện, không triển khai sai role |
| Connection pool | Request A rồi B dùng lại connection | Tenant context không rò giữa requests |
| Field-level | List object có trường confidential | Chỉ projection được phép |
| Export | Worker xuất project A1 nhưng user chỉ có 7 object | File không chứa object/field ngoài quyền |
| Export role thiếu | User có list nhưng không có export | Không tạo job/file |
| Batch update | Batch có item được phép và item không được phép | Không ghi item trái quyền |
| Cache stale | Owner/ACL/classification đổi sau cache | Không dùng danh sách quyền cũ ngoài cam kết |
| PDP timeout | Thiếu quyết định action/scope hợp lệ | Fail closed, không trả collection chưa lọc |
| PIP timeout | Không thể lấy ACL/classification bắt buộc | Không giả default public/allow |
| No-match policy | Action list chưa có rule | Deny by default |
| Audit | List, deny, export, timeout | Actor/tenant/action/scope/outcome đúng, không lộ secret |

### Property-based invariants

```text
Invariant 1:
  For each returned item r:
    r.tenant == authorizedTenant
    AND Discoverable(principal, r, context) == true.

Invariant 2:
  Pagination, COUNT, facets, nextCursor và aggregates
  không dùng object ngoài authorized set.

Invariant 3:
  Authorization thiếu hoặc lỗi
  => không phát object/metadata nhạy cảm.

Invariant 4:
  Quyền đọc một object cụ thể
  không tự cấp quyền export/list toàn tenant.

Invariant 5:
  ACL/role/policy thay đổi
  => kết quả mới tuân thủ SLA revocation và consistency.

Invariant 6:
  REST, GraphQL, search, worker và batch
  đều thực thi scope quyền tương đương cho cùng hành động.
```

Kiểm thử nên assert **response body, count, cursor, facet, thứ tự trang, database, artifact export, queue, cache và audit**. Không chỉ nhìn mã HTTP: một response `200` với 7 item hợp lệ nhưng `totalCount=10.000` vẫn có thể vi phạm chính sách bảo mật.

## 26. Bài tập tình huống

Đội phát triển xây endpoint:

```ts
async function listReports(req, res) {
  const tenantId = req.params.tenantId;
  if (!req.user.roles.includes("analyst")) throw new ForbiddenError();
  const page = await reports.findMany({
    where: { tenantId }, take: 50, skip: Number(req.query.offset)
  });
  return res.json({
    items: page.filter(report => report.ownerId === req.user.id),
    totalCount: await reports.count({ tenantId })
  });
}
```

Hãy nhận diện tối thiểu sáu vấn đề:

1. **Role có thể là role tenant khác**: phải resolve principal/assignment ở tenant được yêu cầu.
2. **Chỉ role chưa đủ**: cần kiểm action `report:list` và policy khám phá từng report.
3. **Owner check sau pagination**: có thể tạo trang rỗng giả và kết quả thiếu.
4. **Count toàn tenant**: lộ số report ngoài quyền.
5. **Bỏ ACL/project grants**: báo cáo được chia sẻ hợp lệ có thể bị loại sai.
6. **Tin user/tenant context chưa được mô tả bảo vệ**: `req.user.id` và tenant cần đến từ authentication/membership đáng tin.
7. **Không xét classification và trạng thái**: có thể lộ tài liệu nhạy cảm dù owner khớp.
8. **Không validate offset/page size**: nguy cơ lạm dụng tài nguyên hoặc lỗi kiểu dữ liệu.
9. **Không kiểm field projection**: nếu `page` chứa nội dung nhạy cảm, serializer có thể lộ.
10. **Không xử lý policy/store failure**: phải fail closed, không fallback thành toàn bộ reports.

Hướng sửa: xác định **effective principal trong tenant**, kiểm quyền sử dụng chức năng list, dùng một **authorized-object predicate** thống nhất với policy, lọc tại nguồn trước phân trang/count, allowlist field và sort, kiểm response/cursor, audit và kiểm thử nhiều tenant.

## 27. Checklist triển khai

- API đã phân biệt quyền **list**, **read**, **search**, **download**, **export** và field-level projection theo contract chưa?
- Subject/tenant principal có đến từ authentication và membership đang hoạt động không?
- Query có ràng buộc tenant, owner/ACL/role/ABAC/deny **trước** pagination và count không?
- Predicate collection có cùng semantics với chính sách object-level tương ứng không?
- Có kiểm định kỳ list item so với single-object policy để phát hiện drift không?
- `COUNT`, facet, search autocomplete, histogram và `hasNextPage` có tính trên tập được phép không?
- Có dùng keyset/offset pagination đúng và bảo vệ cursor khỏi sửa hoặc tái sử dụng sai scope không?
- Sort/filter từ client có validate và dùng bind parameters không?
- Có tránh duplicate row khi JOIN ACL và cân nhắc hiệu năng index không?
- RLS (nếu dùng) có cấu hình app role, tenant context, connection pool và giới hạn BYPASSRLS đúng không?
- GraphQL nested resolver, DataLoader, search index và RAG retrieval có giữ object/tenant/field policy không?
- Export/batch/worker có kiểm quyền tại đúng checkpoint và không dùng service principal quá rộng không?
- Cache response/predicate có gắn principal/tenant/action/resource scope và cơ chế invalidation không?
- Khi ACL, owner, classification hoặc membership thay đổi, consistency/revocation có được xử lý theo cam kết không?
- PDP/PIP lỗi, policy no-match hoặc thiếu attribute bắt buộc có **fail closed** không?
- Audit có ghi action, scope, policy version, kết quả enforcement mà không lộ credential/object nhạy cảm không?
- Bộ test có bao phủ BOLA/IDOR, cross-tenant, post-filter pagination, count/facet leak, cursor abuse, stale ACL, RLS bypass và export chưa?

## Tổng kết

**Object collection filtering** là bảo đảm rằng một API trả về **chỉ những object thuộc phạm vi principal được phép khám phá hoặc đọc**, chứ không đơn giản là kiểm tra user có quyền gọi route `list`. Điều kiện **tenant, owner, ACL, RBAC, ABAC, state và deny rule** phải tham gia vào truy vấn hình thành tập kết quả **trước** phân trang, đếm số lượng, tìm kiếm, tổng hợp và xuất dữ liệu. Đồng thời, cần tách quyền **object-level** khỏi quyền **field-level** và các action `download`/`export` nhạy cảm; giữ tính nhất quán giữa PDP và query predicate; bảo vệ cache, GraphQL, RLS, worker và index; xử lý thuộc tính thay đổi theo thời gian. Khi kiểm thử cả những kênh rò rỉ gián tiếp như `COUNT`, facet, cursor và artifact, hệ thống mới thực sự đáp ứng **least privilege, deny by default và tenant isolation** ở quy mô collection.
