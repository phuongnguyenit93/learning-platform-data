# Pagination authorization — Phân quyền an toàn khi phân trang API

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền được quyết định theo **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)**. Bài **Pagination authorization** thuộc chương **API authorization** giải quyết một lỗi tinh vi của API danh sách: hệ thống có thể kiểm tra quyền đúng khi mở *một* tài liệu nhưng vẫn làm lộ tài liệu, số lượng hoặc sự tồn tại của đối tượng ngoài quyền khi **phân trang**.

Giả sử Alice chỉ được xem tài liệu do mình sở hữu hoặc được chia sẻ trong `org_a`. API `GET /documents?page=2` lấy 20 bản ghi từ database rồi mới loại những bản ghi Alice không được xem. Kết quả có thể ít hơn 20 bản ghi, `totalCount` vẫn đếm cả dữ liệu bí mật, `hasNextPage` phụ thuộc vào các bản ghi bị ẩn, hoặc cursor trỏ vào một tài liệu mà Alice không được biết. **Ẩn bản ghi ở UI không sửa được những vấn đề này.**

> **Nguyên tắc cốt lõi:** Phải xác định **tập tài nguyên mà principal được phép biết/đọc cho action danh sách**, rồi mới tính **thứ tự, phân trang, số lượng và metadata**. Cả `items`, `totalCount`, `hasNextPage`, `nextCursor`, thông tin tìm kiếm và response cache phải phản ánh **cùng phạm vi authorization đã được kiểm chứng**.

Chương trình minh họa một SaaS nhiều tenant với tài liệu riêng tư, áp dụng RBAC cho quyền liệt kê, ACL/owner cho quyền xem metadata từng tài liệu, điều kiện ABAC và PEP ở server. Các ví dụ TypeScript/SQL được giới hạn để dễ học; khi triển khai thực tế phải tích hợp policy và schema của hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **kiểm quyền sau `LIMIT/OFFSET`** dễ tạo sai lệch, rò rỉ và hành vi phân trang không nhất quán.
2. Phân biệt quyền **liệt kê tập hợp** với quyền **xem từng resource và từng field**.
3. Thiết kế API trả `items`, `nextCursor`, `hasNextPage` và `totalCount` dựa trên tập dữ liệu đã được phép.
4. So sánh **offset pagination** với **keyset/cursor pagination** trong bối cảnh phân quyền và thay đổi dữ liệu.
5. Bảo vệ cursor khỏi sửa nội dung, dùng lại sai principal/tenant/filter/action và quyền đã hết hiệu lực.
6. Kết hợp tenant isolation, row-level/object-level policy, ACL/ReBAC, ABAC, database RLS và DTO field-level.
7. Xử lý revoke, đổi membership, race, cache và các yêu cầu tính nhất quán giữa nhiều trang.
8. Viết kiểm thử negative, positive, property-based và concurrency để phát hiện BOLA/IDOR, metadata leak và sai lệch phân trang.

## 2. Mô hình dữ liệu và chính sách minh họa

Ứng dụng quản lý tài liệu của hai tổ chức:

| Tenant | Principal | Tài liệu | Đặc điểm |
| --- | --- | --- | --- |
| `org_a` | Alice | `doc_a1` | Alice sở hữu, active |
| `org_a` | Bob | `doc_a2` | Bob sở hữu, không chia sẻ cho Alice |
| `org_a` | Bob | `doc_a3` | Bob sở hữu nhưng grant Alice được xem metadata |
| `org_a` | Alice | `doc_a4` | Alice sở hữu, đã archived |
| `org_b` | Lan | `doc_b1` | Private, chỉ các principal được cấp tại B |
| `org_b` | Lan | `doc_b2` | Private, chứa marker `TENANT_B_TEST_ONLY` |

Chính sách **giả định**:

- Alice có membership active trong `org_a` và permission `document:list` ở phạm vi tenant A.
- Mỗi item được trả còn phải thỏa `document:read-metadata`: **owner** hoặc một grant allow trực tiếp; một explicit deny cùng action có hiệu lực sẽ thắng allow.
- Chỉ các document `active`, chưa xóa và đúng tenant được tham gia danh sách.
- `document:read-metadata` **không** tự cho phép tải nội dung `document:read-content` hoặc xem ACL.
- Role `admin@org_b`, nếu Alice có, không mở quyền đối với `org_a` theo cách vô điều kiện; mọi role và grant đều xét đúng scope.
- Trong ví dụ SQL, chỉ xét owner và grant trực tiếp cho user; group, project inheritance và cross-tenant sharing cần policy mở rộng riêng.

Theo policy này, danh sách mà Alice thấy trong tenant A có `doc_a1` và `doc_a3`; **không có** `doc_a2`, `doc_a4` hay các tài liệu B. Không chỉ `items`, mà `totalCount` và `hasNextPage` cũng phải được tính từ tập **được phép** đó.

### Hai mức quyền dễ bị nhầm

```text
document:list@org_a
   → có quyền gọi thao tác duyệt collection trong A.

document:read-metadata@doc_a3
   → có quyền nhìn thấy doc_a3 trong collection.

document:read-content@doc_a3
   → là quyền riêng, KHÔNG tự suy từ hai quyền trên.
```

Một sản phẩm có thể không dùng permission `document:list` tách biệt. Khi đó chính sách phải nêu rõ cách truy cập collection được quyết định. **Không để endpoint list mặc định “có token là xem được mọi row”.**

## 3. Các dạng dữ liệu bị lộ khi phân trang

| Bề mặt trả về | Rủi ro nếu chưa kiểm đúng quyền | Cần bảo vệ |
| --- | --- | --- |
| `items[]` hoặc `nodes[]` | Lộ document ngoài ACL/tenant | Object-level filtering |
| `title`, `ownerEmail`, `classification` | Lộ field nhạy cảm ngay trong item | Field-level projection |
| `totalCount` | Lộ số lượng document bí mật | Count trên tập được phép hoặc không trả |
| `hasNextPage` | Suy ra còn bản ghi bị ẩn | Lookahead trên tập được phép |
| `nextCursor` và `endCursor` | Lộ ID, thời điểm hoặc vị trí của bản ghi cấm | Cursor chỉ dựa trên item được phép; bảo vệ token |
| `links.next`, `Link` header | URL chứa ID/filter/tenant không được phép | Metadata theo cùng scope |
| `pageCount`, `lastPage` | Tiết lộ độ lớn danh sách ngoài quyền | Chỉ tính trên tập được phép |
| Facet/histogram | Lộ trạng thái, nhãn, owner của dữ liệu bị ẩn | Aggregate có authorization |
| `ETag`, cache hit, response size | Dò thay đổi dữ liệu ngoài quyền | Scope/consistency và giảm side-channel |
| Search suggestions/rank | Lộ tên tài liệu/từ khóa của tenant khác | Authorization-aware search |

**Rò rỉ metadata vẫn là rò rỉ quyền.** Ví dụ `totalCount=124` khi Alice chỉ có hai tài liệu được phép đã tiết lộ thông tin về collection riêng tư, dù `items` cuối cùng chỉ chứa hai dòng.

## 4. Phản mẫu: lấy một trang rồi mới lọc ACL

```ts
// SAI: SQL đã áp LIMIT/OFFSET trước khi kiểm object permission.
const raw = await db.documents.findMany({
  where: { tenantId: requestedTenantId },
  skip: page * pageSize,
  take: pageSize
});

const visible: Document[] = [];
for (const doc of raw) {
  if (await canReadMetadata(actor, doc)) visible.push(doc);
}

return {
  items: visible,
  totalCount: await db.documents.count({
    where: { tenantId: requestedTenantId }
  }),
  hasNextPage: raw.length === pageSize
};
```

Ví dụ này có **nhiều** lỗi:

1. `requestedTenantId` do client gửi chưa chắc là tenant mà actor được phép truy cập.
2. `totalCount` đếm mọi document của tenant, bao gồm tài liệu private.
3. `hasNextPage` tính từ các row thô, nên cho biết có thể còn tài liệu bị ẩn.
4. Tập `visible` thường ngắn hơn `pageSize`; Alice có thể phải bấm nhiều trang mới gặp hai tài liệu mình được phép.
5. Phân trang bằng `skip` trên tập thô khiến vị trí item phụ thuộc dữ liệu Alice không được xem.
6. Việc lọc ACL sau khi query có thể đọc/chuyển dữ liệu nhạy cảm vào tầng ứng dụng trước khi có kiểm soát cần thiết.
7. Nếu một tài liệu thay thứ tự hoặc ACL đổi giữa hai request, kết quả dễ thiếu, lặp hoặc rò metadata.

**Cách đúng không phải chỉ thay `totalCount`.** Phải bảo đảm `items`, thứ tự, `hasNextPage` và cursor đều dựa trên **cùng tập được phép**.

## 5. Lọc quyền trước phân trang: mô hình chuẩn

Gọi:

- `R` là tập tài liệu ban đầu trong hệ thống.
- `T(actor)` là các tài liệu thuộc tenant mà actor có quyền duyệt trong request này.
- `A(actor, action, context)` là các tài liệu thỏa object-level/relationship/ABAC/deny.
- `F` là bộ lọc nghiệp vụ cho phép.
- `Order` là thứ tự đã định rõ.

Kết quả phân trang khái niệm:

```text
AuthorizedSet = R
  INTERSECT TenantScope(actor)
  INTERSECT ObjectPermission(actor, document:read-metadata)
  INTERSECT EffectiveResourceState
  INTERSECT AllowedBusinessFilters

Page = LimitAndCursor(Order(AuthorizedSet))

totalCount = Count(AuthorizedSet)                 (nếu API hỗ trợ)
hasNextPage = Exists(AuthorizedSet after Page)
nextCursor = Position(last authorized item)      (nếu có trang sau)
```

Thứ tự này là **mô hình logic**. DB có thể dùng planner/index tối ưu theo cách khác, miễn kết quả và kiểm soát bảo mật tương đương. Tránh ghi code thực tế theo kiểu “query `LIMIT` thô rồi mới loại bằng JavaScript”.

### Luồng PEP/PDP/PIP

```mermaid
flowchart TD
    A["GET /tenants/org_a/documents?limit=20&cursor=..."] --> B["PEP xác thực principal"]
    B --> C["Xác minh document:list tại tenant"]
    C -->|"Deny"| Z["403/404 không lộ collection"]
    C -->|"Indeterminate"| X["503 fail closed"]
    C -->|"Permit"| D["Validate filter/sort/pageSize/cursor"]
    D --> E["Repository/PIP dựng tập document có thể đọc metadata"]
    E --> F["Áp tenant + ACL/ReBAC + ABAC + explicit deny"]
    F --> G["ORDER BY ổn định + cursor predicate + LIMIT n+1"]
    G --> H["Chiếu DTO field được phép"]
    H --> I["Trả items, hasNextPage, nextCursor; optional count"]
```

**Collection gate** (`document:list`) và **row-level gate** (`document:read-metadata`) không thay thế nhau. Một middleware chỉ kiểm role được gọi route nhưng không kiểm ACL từng item vẫn là lỗ hổng object-level authorization.

## 6. Ví dụ cụ thể: phân trang sau khi loại tài liệu cấm

Giả sử các document đã được sắp mới → cũ:

| Thứ tự thô | Document | Alice có quyền xem metadata? |
| --- | --- | --- |
| 1 | `doc_a9` | Không |
| 2 | `doc_a8` | Có |
| 3 | `doc_a7` | Không |
| 4 | `doc_a6` | Có |
| 5 | `doc_a5` | Có |
| 6 | `doc_a4` | Không |
| 7 | `doc_a3` | Có |

Với `pageSize=2`, tập được phép là `[doc_a8, doc_a6, doc_a5, doc_a3]`:

| Trang | `items[]` | `hasNextPage` | Cursor tiếp |
| --- | --- | --- | --- |
| 1 | `doc_a8, doc_a6` | `true` | Sau `doc_a6` |
| 2 | `doc_a5, doc_a3` | `false` | `null` |

Nếu áp `LIMIT 2` trước authorization, trang 1 chỉ có `doc_a8`; trang 2 có `doc_a6`; `hasNextPage` dựa trên hai row thô ở trang 1 có thể nói “còn dữ liệu” dù người dùng không biết dữ liệu nào. Đây là **hành vi sai cả về UX lẫn ranh giới quyền**.

**Không lấp trang bằng dữ liệu không được phép.** Nếu chỉ có một tài liệu Alice được đọc trên toàn bộ collection, API phải trả một item và `hasNextPage=false`, không cố tạo đủ `pageSize` bằng dữ liệu cấm.

## 7. Offset pagination: đúng về quyền nhưng có giới hạn

Endpoint quen thuộc:

```http
GET /api/tenants/org_a/documents?page=3&pageSize=20
Authorization: Bearer <session>
```

Offset pagination dùng `ORDER BY ... LIMIT ... OFFSET ...`. Nếu **WHERE authorization** đúng, offset vẫn có thể an toàn về phạm vi:

```sql
-- Minh họa SQL cấu trúc; :verified_tenant_id không lấy thẳng từ client.
SELECT d.id, d.title, d.created_at
FROM documents d
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_grants g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = :verified_principal_id
        AND g.action = 'document:read-metadata'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size OFFSET :authorized_offset;
```

Để đúng policy đầy đủ, phải bổ sung điều kiện document active, expiry của grant, explicit deny, group/ReBAC, classification và các rule liên quan. Ví dụ này chỉ chứng minh **WHERE permission phải có trước phân trang**.

### Hạn chế của offset

- `OFFSET` lớn có thể gây query tốn kém; phải giới hạn `page`/`pageSize` và nguồn lực.
- Khi document được thêm/xóa/đổi quyền giữa hai request, vị trí offset thay đổi nên người dùng có thể thấy lặp hoặc bỏ sót item.
- Nếu sort không ổn định/không có tie-breaker, cùng một dataset cũng có thể tạo thứ tự mơ hồ.
- Không được tính `authorized_offset` trên số lượng document thô rồi mới kiểm ACL.

Offset **không mặc định kém an toàn** hơn cursor; cái quyết định an toàn vẫn là **authorized set** và metadata. Cursor/keyset thường phù hợp khi danh sách lớn, nhưng cũng có các rủi ro riêng.

## 8. Keyset pagination và thứ tự tổng xác định

Với keyset, trang tiếp theo bắt đầu **sau khóa sắp xếp cuối cùng của trang trước**, thay vì dùng offset của mọi row.

Chọn thứ tự:

```sql
ORDER BY d.created_at DESC, d.id DESC
```

`created_at` có thể trùng nhau, nên `id` là **tie-breaker** duy nhất trong phạm vi tenant. Với thứ tự DESC, điều kiện keyset cho trang kế tiếp là:

```sql
AND (
  d.created_at < :last_created_at
  OR (
    d.created_at = :last_created_at
    AND d.id < :last_id
  )
)
```

Nếu kiểu dữ liệu/order dùng các trường `NULL`, collation hoặc sort khác, biểu thức keyset phải được điều chỉnh tương ứng. Cần xác định thứ tự một cách **đơn trị, ổn định, nhất quán với kiểu dữ liệu DB**. Giá trị `lastCreatedAt` trong cursor phải bảo toàn **đúng độ chính xác của timestamp trong DB**: nếu DB lưu microsecond nhưng code chuyển qua JavaScript `Date` rồi làm tròn xuống millisecond, biểu thức so sánh keyset có thể bỏ hoặc lặp document tại ranh giới trang. Hãy dùng biểu diễn chuẩn không mất precision (hoặc cursor position do repository phát hành) và kiểm thử timestamp gần nhau.

### Ví dụ từ danh sách đã được phép

```text
Authorized rows ORDER BY created_at DESC, id DESC:
  doc_a8 (2026-11-28 12:00, a8)
  doc_a6 (2026-11-28 11:00, a6)
  doc_a5 (2026-11-27 08:00, a5)
  doc_a3 (2026-11-26 09:00, a3)

Page size 2:
  Trang 1: doc_a8, doc_a6
  Cursor: (2026-11-28 11:00, a6)
  Trang 2: doc_a5, doc_a3
```

**Không dùng client tự gửi `lastId=doc_a6` như bằng chứng quyền**. Cursor chỉ xác định vị trí; ở mỗi request server vẫn xác minh principal/tenant và lọc tập row hiện hành.

## 9. Lookahead `pageSize + 1` phải dựa trên tập đã cấp quyền

Một pattern phổ biến để tính `hasNextPage`:

```text
requestedPageSize = 20
queryLimit = requestedPageSize + 1 = 21

authorizedRows = query 21 rows TRONG authorized set
items = first 20 authorizedRows
hasNextPage = authorizedRows.length > 20
nextCursor = hasNextPage ? cursor(last(items)) : null
```

**Sai:** truy 21 row không có ACL rồi lọc xuống 5 row, nhưng tính `hasNextPage` từ số row thô. **Đúng:** lookahead chỉ tính các row đã thỏa authorization và filter của request.

Điều này bảo đảm `hasNextPage` không tiết lộ **số lượng row ngoài quyền** theo logic API. Thực tế vẫn cần quan tâm side-channel thời gian truy vấn và các endpoint aggregate liên quan nếu mô hình đe dọa yêu cầu.

## 10. SQL minh họa đầy đủ: lọc ACL, deny, tenant, trạng thái trước `LIMIT`

Giả định các bảng:

```text
documents:
  tenant_id, id, owner_id, title, created_at,
  status, deleted_at, authz_version

document_grants:
  tenant_id, document_id, principal_id, action,
  effect, revoked_at, expires_at

tenant_memberships:
  tenant_id, principal_id, active, role, authz_version
```

Server đã xác minh principal và quyền `document:list` cho tenant, rồi thực thi query danh sách bằng **DB role hạn chế**:

```sql
-- PostgreSQL khái niệm. Không bao gồm group/ReBAC hay ABAC phức tạp.
-- :last_created_at = NULL cho trang đầu; :limit_plus_one = pageSize + 1.
SELECT
  d.id, d.tenant_id, d.title, d.created_at, d.authz_version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.status = 'active'
  AND d.deleted_at IS NULL

  -- Quyền xem metadata: owner hoặc grant allow chưa hết hiệu lực.
  AND (
    d.owner_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = :verified_principal_id
        AND g.action = 'document:read-metadata'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )

  -- Explicit deny áp dụng cả với owner, theo policy deny-overrides ví dụ.
  AND NOT EXISTS (
    SELECT 1
    FROM document_grants AS gd
    WHERE gd.tenant_id = d.tenant_id
      AND gd.document_id = d.id
      AND gd.principal_id = :verified_principal_id
      AND gd.action = 'document:read-metadata'
      AND gd.effect = 'deny'
      AND gd.revoked_at IS NULL
      AND (gd.expires_at IS NULL OR gd.expires_at > CURRENT_TIMESTAMP)
  )

  -- Điều kiện keyset của cùng thứ tự DESC; chỉ áp dụng nếu có cursor.
  AND (
    :last_created_at IS NULL
    OR d.created_at < :last_created_at
    OR (
      d.created_at = :last_created_at
      AND d.id < :last_id
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :limit_plus_one;
```

### Giải thích các ràng buộc

1. `verified_tenant_id` được chọn từ tenant mà actor có quyền `document:list`, **không tin body/header**.
2. `verified_principal_id` lấy từ authentication server.
3. `EXISTS` kiểm grant mà **không nhân bản document row** khi có nhiều grant.
4. `NOT EXISTS` triển khai deny-overrides trực tiếp với user theo policy minh họa.
5. `expires_at` và `revoked_at` phải được xét; grant hết hạn không tạo allow.
6. `status/deleted_at` ngăn document không còn hợp lệ tham gia collection.
7. `ORDER BY` có tie-breaker để keyset hoạt động xác định.
8. `LIMIT` đặt **sau predicate**; chỉ lấy `pageSize+1` trên tập đã được phép.

**Đừng dùng SQL này nguyên xi** nếu policy thật có group, inherited ACL, relationship graph, clearance, classification, legal hold, document-level deny khác scope hoặc chia sẻ qua tenant. Những điều kiện đó phải được tính **trong authorized set hoặc một nguồn quyết định tương đương**, không âm thầm bỏ qua khi list.

### Vì sao dùng `EXISTS` thay vì `JOIN` thuần?

Một document có thể có nhiều grant. Nếu query `JOIN document_grants` rồi `LIMIT` trên các dòng join, một document có thể xuất hiện nhiều lần, làm sai page size, `totalCount` và `hasNextPage`. `EXISTS` kiểm quan hệ mà không tăng số row. Khi buộc phải JOIN, cần kiểm tra `DISTINCT`/grouping và thứ tự để **mỗi resource là đúng một item**.

## 11. `totalCount` và `pageCount`: không phải lúc nào cũng nên có

Một endpoint có thể trả:

```json
{
  "items": [
    {"id":"doc_a8","title":"Tài liệu 8"},
    {"id":"doc_a6","title":"Tài liệu 6"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-server-issued-cursor"
  },
  "totalCount": 4
}
```

`totalCount=4` chỉ hợp lệ nếu đếm **bốn document mà actor được phép biết tại phạm vi/query tương ứng**, không phải số document toàn tenant hay toàn hệ thống.

### Ba lựa chọn API hợp lệ

| Thiết kế | Khi phù hợp | Ràng buộc |
| --- | --- | --- |
| Trả exact `totalCount` | UI cần phân trang theo số trang | Cùng authorization/filter và consistency với items |
| Không trả `totalCount` | Feed/scroll lớn, cần giảm rò metadata và chi phí | Trả `hasNextPage` từ authorized lookahead |
| Trả count xấp xỉ | Dashboard đặc thù | Chỉ nếu policy cho công bố thống kê xấp xỉ đúng scope; nhãn rõ và không vô tình lộ dữ liệu cấm |

**Không có nghĩa xấp xỉ là tự an toàn.** Một thống kê toàn tenant vẫn có thể lộ dữ liệu riêng tư nếu actor không được xem. Trong trường hợp rủi ro cao, tốt hơn là **không công bố count**.

### Khi cần exact count

Count phải dùng **cùng predicate authorization** với item query:

```sql
-- Mẫu khái niệm: thay nội dung authorized_documents
-- bằng đúng predicate tenant/ACL/deny/ABAC của trang.
WITH authorized_documents AS (
  SELECT d.id
  FROM documents d
  WHERE d.tenant_id = :verified_tenant_id
    -- Tại đây PHẢI có cùng object authorization và filter
    -- như query trả items.
)
SELECT COUNT(*)
FROM authorized_documents;
```

Đây là **khung**, không phải query đầy đủ để copy chạy: nếu chỉ có điều kiện `tenant_id`, count vẫn chưa bảo vệ ACL. Có thể xây một reusable authorized-set query/CTE/view để tránh hai endpoint áp chính sách khác nhau. Nếu items và count chạy ở hai snapshot DB khác nhau, chúng có thể lệch do đồng thời cập nhật; cần contract nhất quán hoặc bỏ count.

## 12. `hasNextPage`, `nextCursor` và side-channel

Khi API trả `items=[]` nhưng `hasNextPage=true` vì đếm từ raw rows, người dùng biết sau vị trí hiện tại còn dữ liệu **mà họ không thấy**. Lặp lại với `pageSize=1` và nhiều cursor có thể giúp suy số lượng hoặc cấu trúc dữ liệu bị ẩn.

Tương tự:

- `lastPage=100` dù chỉ có một item được phép.
- Cursor trả thẳng `doc_private_999`.
- `Link: </documents?cursor=private-id>` chứa khóa của row không có quyền.
- `X-Total-Count` sử dụng thống kê thô trong khi JSON items đã lọc.
- Facet `confidential: 12` được tính trước ACL.

**Bất biến:** metadata trả về **không được dựa trên row ngoài authorized set** khi policy không cho phép công bố thông tin đó.

### Không biến endpoint list thành oracle dò ID

Nếu endpoint trả lỗi khác biệt như “cursor trỏ vào doc_b1 của tenant B” hoặc “document private đã bị xóa”, client có thể dùng cursor/đường dẫn để suy ra danh tính object. Phản hồi công khai nên dùng lỗi generic; hệ thống audit nội bộ có thể ghi lý do chi tiết.

Không có cơ chế nào tự động loại bỏ mọi **timing side channel**. Với dữ liệu nhạy cảm cao, cần đánh giá thời gian response, kế hoạch truy vấn, cache, rate limiting và độ khác biệt có thể quan sát; không chỉ xem JSON body.

## 13. Cursor không phải permission hoặc authentication

Một cursor là **dữ liệu trạng thái phân trang**. Nó không phải chứng cứ rằng người giữ cursor được xem các tài liệu ở trang tiếp theo.

```text
Cursor hợp lệ (không bị sửa)
     KHÔNG đồng nghĩa
Session hiện tại có document:list
     KHÔNG đồng nghĩa
Mỗi document của trang tiếp theo được xem metadata.
```

Do đó, **mỗi request trang tiếp theo** phải:

1. Xác thực principal/session hiện tại.
2. Kiểm tra permission collection tại tenant thật.
3. Xác minh cursor do server phát hành và chỉ dùng trong đúng query context.
4. Chạy lại object/row authorization trên tập hiện hành hoặc theo snapshot được bảo vệ hợp lệ.
5. Tính page và pageInfo chỉ từ rows được phép.

Nếu actor bị thu hồi role hoặc grant giữa trang 1 và trang 2, cursor từ trang 1 **không giữ lại quyền cũ**.

## 14. Thiết kế cursor: bind principal, tenant, action, query và thời hạn

Một payload cursor **minh họa**:

```json
{
  "v": 1,
  "principalId": "user_alice",
  "tenantId": "org_a",
  "action": "document:list",
  "sort": "created_desc_id_desc",
  "filterDigest": "sha256-of-canonical-approved-filters",
  "pageSize": 20,
  "lastCreatedAt": "2026-11-27T10:00:00.000Z",
  "lastId": "doc_a6",
  "policyVersion": "docs-list-v5",
  "authzRevision": "acl-org-a-214",
  "expiresAtMs": 1796121600000
}
```

Đây là dữ liệu minh họa cấu trúc, **không phải cursor thực được ký**. Các field phải được tính hoặc chuẩn hóa từ server và gắn vào một token có tính toàn vẹn, ví dụ `HMAC` hoặc chữ ký phù hợp. Khi cursor chứa ID/metadata nhạy cảm mà caller không được thấy trực tiếp, cần **mã hóa xác thực (AEAD)** hoặc cursor ngẫu nhiên ánh xạ tới trạng thái server-side.

### Mỗi trường giúp chặn lỗi gì?

| Trường | Mục đích |
| --- | --- |
| `v` | Phiên bản format, tránh parse mơ hồ |
| `principalId` | Ngăn đem cursor của Bob dùng như cursor của Alice |
| `tenantId` | Ngăn dùng cursor `org_a` trong query `org_b` |
| `action` | Ngăn tái sử dụng cursor list trong export/admin operation |
| `sort` | Vị trí keyset chỉ có nghĩa với đúng thứ tự |
| `filterDigest` | Không dùng cursor cho filter khác làm lệch phạm vi |
| `pageSize` | Giữ contract phân trang nhất quán; tùy API có thể cho đổi size nếu thiết kế rõ |
| `lastCreatedAt/lastId` | Vị trí cuối cùng của item **được phép** |
| `policyVersion/authzRevision` | Cho phép phát hiện cursor cũ khi policy/grant thay đổi, nếu version đáng tin |
| `expiresAtMs` | Giới hạn tuổi thọ cursor; không tự làm role sống lại |

### Base64 không bảo vệ cursor

`Buffer.from(JSON.stringify(payload)).toString("base64url")` chỉ là **mã hóa biểu diễn**, không ngăn client sửa `tenantId`, `lastId`, `filterDigest` hay `expiresAtMs` rồi encode lại. Muốn chống sửa cần HMAC/chữ ký được server **xác minh đầy đủ**, sử dụng thuật toán/khóa quản lý an toàn.

**Chữ ký cũng không che nội dung.** Đừng cho rằng một `base64url(payload).signature` sẽ giấu `lastId` hoặc thông tin cá nhân; nếu payload cần bí mật, dùng token được mã hóa hoặc stateful cursor.

## 15. Quy trình xác minh cursor theo thứ tự an toàn

Một PEP có thể:

```mermaid
flowchart TD
  A["Request page với cursor"] --> B["Authenticate principal"]
  B --> C{"List permission tenant hiện hành?"}
  C -->|Không| D["Không trả dữ liệu"]
  C -->|Có| E["Verify chữ ký/AEAD, schema, giới hạn kích thước"]
  E -->|"Sai/expired"| F["400 INVALID_CURSOR chung"]
  E -->|Hợp lệ| G{"Bind principal/tenant/action/filter/sort/pageSize?"}
  G -->|Không| F
  G -->|Có| H{"Policy/grant revision tương thích?"}
  H -->|Không| I["409 RESTART_PAGINATION hoặc hành vi policy định nghĩa"]
  H -->|Có| J["Query authorized set theo quyền HIỆN HÀNH"]
  J --> K["LIMIT n+1; DTO; hasNextPage; nextCursor"]
```

Lỗi `INVALID_CURSOR` nên tránh tiết lộ cursor thuộc principal/tenant nào. Việc từ chối cursor khác context **không thay thế** check role và ACL; vì ngay cả cursor đúng context vẫn có thể hết quyền.

**Không tự suy quyền từ `authzRevision`.** Một revision khớp chỉ là dấu hiệu consistency theo thiết kế; PDP/PEP vẫn phải thực thi rule, đặc biệt nếu có nguồn quyền chưa nằm trong revision đó.

### Cần xử lý trường hợp `cursor` cũ thế nào?

Hai chính sách phổ biến:

- **Restart on change:** reject cursor với mã lỗi ứng dụng như `409 RESTART_PAGINATION` khi authz/sort snapshot thay đổi. Client bắt đầu từ trang 1.
- **Live re-evaluation:** chấp nhận vị trí cursor nếu không gây lộ thông tin, nhưng tính lại tập authorized hiện tại; có thể bỏ sót hoặc lặp item nếu quyền/order thay đổi. Cần mô tả hợp đồng rõ.

Không nên trả dữ liệu từ snapshot cũ nếu actor đã mất quyền, trừ khi hệ thống có một **capability** được phê duyệt riêng với semantics phù hợp. Với tài liệu riêng tư, lựa chọn thận trọng là **tái xác minh quyền tại mỗi trang**.

## 16. TypeScript: contract và helper cho API phân trang

Ví dụ minh họa một endpoint với sort cố định `created_at DESC, id DESC` và filter `status=active`. Các phần liên quan đến token ký, repository và PIP được thể hiện như **interface giả**; nhiệm vụ của bài là authorization, không phải tự xây thư viện mật mã.

```ts
type Principal = {
  id: string;
  authenticated: boolean;
  sessionActive: boolean;
};

type TenantListDecision =
  | { effect: "Permit"; authzRevision: string; policyVersion: string }
  | { effect: "Deny" }
  | { effect: "Indeterminate" };

type ListDocumentDto = {
  id: string;
  title: string;
  createdAt: string;
};

type AuthorizedDocumentRow = {
  id: string;
  tenantId: string;
  title: string;
  createdAt: string;
};

type CursorPayload = {
  v: 1;
  principalId: string;
  tenantId: string;
  action: "document:list";
  sort: "created_desc_id_desc";
  filterDigest: string;
  pageSize: number;
  lastCreatedAt: string;
  lastId: string;
  policyVersion: string;
  authzRevision: string;
  expiresAtMs: number;
};

type PageResult = {
  items: ListDocumentDto[];
  pageInfo: {
    hasNextPage: boolean;
    nextCursor: string | null;
  };
};

const MAX_PAGE_SIZE = 50;
const CURSOR_LIFETIME_MS = 10 * 60 * 1000;
```

Giả định `ListDocumentDto.title` là metadata mà actor được phép đọc khi `document:read-metadata` Permit; nếu title bị giới hạn theo classification, DTO phải chiếu hoặc redaction theo field policy, không trả raw DB row.

### Parse input trước khi query

```ts
function parsePageSize(raw: unknown): number | null {
  if (raw === undefined) return 20;
  if (typeof raw !== "string" || !/^[1-9][0-9]*$/.test(raw)) {
    return null;
  }
  const n = Number(raw);
  return Number.isSafeInteger(n) && n <= MAX_PAGE_SIZE ? n : null;
}

function parseTenantId(raw: unknown): string | null {
  if (typeof raw !== "string" ||
      !/^org_[a-z0-9_-]{1,48}$/.test(raw)) {
    return null;
  }
  return raw;
}

function toListDto(row: AuthorizedDocumentRow): ListDocumentDto {
  return {
    id: row.id,
    title: row.title,
    createdAt: row.createdAt
  };
}
```

`parsePageSize` từ chối số âm, zero, giá trị rất lớn và chuỗi không phải số nguyên; API khác có thể chủ động clamp nhưng phải có quy tắc rõ. Nên giới hạn độ dài cursor, số lượng filter và thời gian truy vấn để tránh lạm dụng tài nguyên.

## 17. TypeScript: PEP xử lý trang và kiểm context cursor

```ts
// Pseudocode TypeScript: Request/Reply và các dependency là interface ứng dụng.
async function listDocuments(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal: Principal | null = await authenticateRequest(req);
  if (!principal?.authenticated || !principal.sessionActive) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const tenantId = parseTenantId(req.params.tenantId);
  const pageSize = parsePageSize(req.query.limit);
  if (!tenantId || pageSize === null) {
    return reply.status(400).send({
      error: "INVALID_QUERY", requestId
    });
  }

  // Bộ lọc và thứ tự được định nghĩa/normalize trên server.
  // Không cho client sort/filter theo field mà họ không được biết.
  const sort = "created_desc_id_desc" as const;
  const approvedFilter = { status: "active" as const };
  const filterDigest = fingerprintCanonicalFilter(approvedFilter);
  const nowMs = trustedClock.nowMs();

  let listDecision: TenantListDecision;
  try {
    listDecision = await authorization.authorizeTenantList({
      principalId: principal.id,
      tenantId,
      action: "document:list"
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (listDecision.effect !== "Permit") {
    return reply.status(listDecision.effect === "Deny" ? 403 : 503)
      .send({
        error: listDecision.effect === "Deny"
          ? "FORBIDDEN" : "AUTHORIZATION_UNAVAILABLE",
        requestId
      });
  }

  let after: { createdAt: string; id: string } | null = null;
  if (req.query.cursor !== undefined) {
    if (typeof req.query.cursor !== "string" ||
        req.query.cursor.length > 4096) {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }

    // verifyAndDecode phải xác thực token + schema + giới hạn.
    // Không chỉ Buffer.from(base64url, ...).toString().
    let c: CursorPayload;
    try {
      c = await cursorCodec.verifyAndDecode(req.query.cursor);
    } catch {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }
    if (c.v !== 1 || c.expiresAtMs <= nowMs ||
        c.principalId !== principal.id || c.tenantId !== tenantId ||
        c.action !== "document:list" || c.sort !== sort ||
        c.filterDigest !== filterDigest || c.pageSize !== pageSize ||
        !isValidCursorPosition(c.lastCreatedAt, c.lastId)) {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }

    if (c.policyVersion !== listDecision.policyVersion ||
        c.authzRevision !== listDecision.authzRevision) {
      // Không tự cấp quyền từ cursor cũ; UI phải tải lại từ trang 1.
      return reply.status(409).send({
        error: "RESTART_PAGINATION", requestId
      });
    }
    after = { createdAt: c.lastCreatedAt, id: c.lastId };
  }

  let authorizedRows: AuthorizedDocumentRow[];
  try {
    // Đây phải là query AUTHORIZATION-AWARE (tenant + object ACL/
    // explicit deny + status/ABAC) với lookahead LIMIT pageSize+1.
    authorizedRows = await documents.listAuthorizedMetadataPage({
      verifiedPrincipalId: principal.id,
      verifiedTenantId: tenantId,
      action: "document:read-metadata",
      approvedFilter,
      sort,
      after,
      limit: pageSize + 1,
      expectedAuthzRevision: listDecision.authzRevision
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const hasNextPage = authorizedRows.length > pageSize;
  const pageRows = authorizedRows.slice(0, pageSize);
  const last = pageRows[pageRows.length - 1];
  const nextCursor = hasNextPage && last
    ? await cursorCodec.signAndEncode({
        v: 1,
        principalId: principal.id,
        tenantId,
        action: "document:list",
        sort,
        filterDigest,
        pageSize,
        lastCreatedAt: last.createdAt,
        lastId: last.id,
        policyVersion: listDecision.policyVersion,
        authzRevision: listDecision.authzRevision,
        expiresAtMs: nowMs + CURSOR_LIFETIME_MS
      } satisfies CursorPayload)
    : null;

  const result: PageResult = {
    items: pageRows.map(toListDto),
    pageInfo: { hasNextPage, nextCursor }
  };
  reply.header("Cache-Control", "private, no-store");
  return reply.status(200).send({ ...result, requestId });
}
```

### Điều kiện để giả mã trên thực sự an toàn

- `authorizeTenantList` phải dùng membership thật, role phù hợp, deny và trạng thái policy hiện hành; nếu PIP lỗi, trả `Indeterminate` chứ không dựng membership giả.
- `listAuthorizedMetadataPage` phải kiểm **từng row trong query** (hoặc tương đương với nguồn authorization nhất quán) **trước `LIMIT`**; cái tên hàm không tự bảo đảm đúng.
- `expectedAuthzRevision` chỉ hữu ích nếu repository/PIP **thực sự kiểm tra** snapshot/version; không được bỏ qua tham số rồi tuyên bố không có race.
- `cursorCodec` phải dùng chuẩn token có tính toàn vẹn và kiểm parser runtime; `verifyAndDecode` không được trả JSON chưa xác minh. Nếu cần bí mật metadata, dùng AEAD/stateful token.
- `approvedFilter` phải được chuẩn hóa và giới hạn; client không được gửi filter tùy ý trên owner email, classification hay field bị cấm.
- `toListDto` phải áp dụng **field-level authorization** khi policy yêu cầu; ví dụ giả định `title`/`createdAt` được phép cho mọi row đã được cấp `read-metadata`.
- Các lỗi của `cursorCodec.signAndEncode`/response/audit và trạng thái DB/PIP giữa các bước phải được xử lý an toàn trong implementation thực, không trả dữ liệu bị thiếu guard.
- Với role/ACL có thay đổi ngay giữa `authorizeTenantList` và query, cần snapshot/consistency guard hoặc revalidation thích hợp; **không dựa vào hai lần đọc không liên kết và tự cho rằng chúng luôn nhất quán**.

**Điểm nổi bật:** API không trả `totalCount` để tránh truy vấn tổng và không mở thêm bề mặt metadata. Nếu sản phẩm cần tổng số, phải tạo phép đếm dùng đúng cùng predicate và mức nhất quán.

## 18. Lọc sau khi truy vấn là không tối ưu; lọc trước bằng policy vẫn có điều kiện

Một số kiến trúc dùng PDP độc lập trả danh sách ID resource có thể đọc thay vì nhúng predicate vào SQL. Khi đó cần thiết kế **authorized candidate set**:

```text
PIP/PDP: subject + action + tenant + context
       → authorized resources / policy filter / relation-aware query

Repository: authorized predicate + business filter
            + stable ordering + cursor + LIMIT n+1

PEP: response DTO + authorization outcome
```

Không chỉ gọi `canRead` N lần sau khi `LIMIT` rồi tính `hasNextPage` từ raw rows. Nếu engine không thể đẩy policy vào DB:

- Có thể duyệt theo batch nội bộ, kiểm từng candidate và **chỉ count/emit các item Permit**.
- Chỉ dừng khi đủ `n+1` item được phép, đã chứng minh hết nguồn, hoặc đạt ngưỡng bảo vệ tài nguyên.
- Phải kiểm rằng cursor, `hasNextPage` và metadata **không dựa vào candidate chưa được cấp quyền**.
- Nếu không thể chứng minh có trang sau, không trả `hasNextPage=true` từ raw batch như một khẳng định sai; cần API contract xử lý incomplete query/unavailable và không leak.
- Cần kiểm timeout, chi phí và side-channel từ số row bị loại; với quy mô lớn nên cải thiện mô hình query/permission index.

**Đừng tự chọn “false” khi PIP timeout nhưng vẫn trả `200` với trang trống như thể không có tài liệu.** Thiếu dữ liệu quyền là trạng thái lỗi an toàn (`Indeterminate`), khác với một danh sách được xác minh là rỗng.

## 19. Row-Level Security (RLS) và tenant boundary

Trong PostgreSQL, RLS có thể hỗ trợ đảm bảo tenant scope:

```sql
-- Minh họa, áp dụng với role DB của ứng dụng có RLS thực sự.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

Ví dụ giả định `tenant_id` là UUID trong database thực, **không dùng literal `org_a` từ fixture của các ví dụ trước**. Đây mới là điều kiện tenant; nó không tự kiểm `document:read-metadata` cho từng object.

### Những điều bắt buộc khi dùng RLS

1. Xác minh tenant context từ principal và request được cấp quyền, không tin nguyên `X-Tenant-Id`.
2. Dùng DB role ứng dụng **không bypass RLS**; kiểm tra superuser, `BYPASSRLS`, owner và cấu hình `FORCE ROW LEVEL SECURITY` nếu phù hợp.
3. Tránh rò `app.tenant_id` khi connection được tái sử dụng: transaction-scoped setting/cleanup đúng cách.
4. Test `COUNT`, joins, CTE, search và query aggregate cũng tuân tenant scope.
5. Bổ sung object/ACL/group/ABAC/field policy; RLS chỉ theo tenant chưa đủ bảo vệ tài liệu private.
6. Khi permission được tính từ bảng khác, cần kiểm các bảng liên quan và query semantics, không chỉ một predicate trên documents.

**RLS là defense in depth, không phải lý do bỏ PEP/PDP.** Hệ thống còn phải kiểm quyền gọi `document:list` và tránh trả metadata nhạy cảm qua API.

## 20. List khác detail: kiểm `read-metadata` không mở `read-content`

Một danh sách có thể trả:

```json
{
  "items": [
    {
      "id": "doc_a3",
      "title": "Tài liệu dự án",
      "createdAt": "2026-11-27T09:00:00Z"
    }
  ]
}
```

Nhưng endpoint `GET /documents/doc_a3/content` vẫn cần `document:read-content`. Một grant `read-metadata` không tự cấp quyền tải bản đầy đủ, download attachment, đọc ACL/ownerEmail hoặc export.

### Field dùng để sort/filter cũng có thể nhạy cảm

Ví dụ endpoint cho phép:

```http
GET /documents?sort=ownerEmail&filter[securityLabel]=restricted
```

Nếu Alice không được xem `ownerEmail`/`securityLabel`, việc sort/filter theo các field này có thể tiết lộ quan hệ hoặc tạo side-channel qua thứ tự, count và latency. API cần **allowlist filter/sort theo quyền**; không chỉ redaction field khỏi `items` ở cuối.

**Không để client tự truyền SQL column, expression hoặc raw sort**. Parser phải ánh xạ các lựa chọn đã cho phép tới cột/query đã định và parameterize giá trị.

## 21. GraphQL Relay connections và nested pagination

GraphQL thường trả:

```graphql
query Documents($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    edges {
      cursor
      node {
        id
        title
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
    totalCount
  }
}
```

**`edges`, `node`, `pageInfo` và `totalCount` đều là một phần của bề mặt authorization.** Resolver phải:

- Kiểm `document:list` ở collection scope.
- Chỉ đưa document có quyền `read-metadata` vào connection.
- Không tính `totalCount` từ toàn bộ bảng khi `edges` đã lọc.
- Tính `hasNextPage` bằng lookahead trên authorized connection.
- Ký/bind cursor theo principal/tenant/filter/sort nếu cursor được dùng để truy tiếp.
- Kiểm field-level trong node và nested resolvers, không chỉ check một lần ở root.

### Nested connection dễ sai

```graphql
query {
  project(id: "project_a1") {
    documents(first: 20) {
      edges { node { id title } }
      totalCount
    }
  }
}
```

Quyền xem `project_a1` **không mặc nhiên** cấp quyền metadata cho mọi document bên dưới. Query/resolver phải kiểm relation parent–child thực, tenant từng cạnh, inheritance scope và object policy. Tránh áp `LIMIT` trên tất cả children rồi filter ở GraphQL resolver, hoặc để `totalCount` chạy query khác thiếu ACL.

Với DataLoader/cache, key phải bao gồm principal/tenant/action hoặc một authority context phù hợp, tránh dùng chung kết quả giữa request của các principal khác nhau.

## 22. Search, autocomplete, facet và analytics pagination

Search index có thể lưu dữ liệu từ nhiều tenant và document private:

```text
Query:
  GET /search/documents?q=payroll&cursor=...

Risk:
  Search backend trả kết quả theo từ khóa ở B,
  API lọc items nhưng giữ totalHits=1234 toàn hệ thống.
```

Một pipeline an toàn:

1. Xác thực actor và collection scope.
2. Search bằng index/query filter gắn tenant và authorization đúng.
3. Với quyền phức tạp hoặc eventual-consistency index, **revalidate kết quả** trước khi trả.
4. `totalHits`, facet, autocomplete, highlight, rank và cursor chỉ phản ánh phạm vi mà policy cho phép công bố.
5. Kiểm index update/invalidation khi membership, grant, parent hierarchy, owner hoặc tenant thay đổi.

**Tính đúng quyền và tính đúng số lượng khó hơn nếu search engine không hỗ trợ filter permission đầy đủ.** Không trả exact `totalHits` dựa trên index thô rồi coi như đã an toàn vì chỉ lọc `hits[]`. Có thể bỏ count hoặc đổi contract, nhưng không nói chắc có trang sau khi chỉ biết còn raw hit.

### Analytics/dashboard

Thống kê “số tài liệu restricted theo team”, tổng invoice hoặc báo cáo export cũng là thao tác đọc dữ liệu ở phạm vi rộng. Cần policy **aggregate/read-report** riêng nếu cần; `document:list` không mặc nhiên cấp quyền analytics toàn tenant.

## 23. Caching trang và quyền thu hồi

Response trang có thể chứa kết quả phụ thuộc:

- Principal và membership tenant.
- Role, group membership, owner/ACL/relationship của từng document.
- Action `document:list` và `document:read-metadata`.
- Filter, sort, pageSize, cursor, policy version.
- Classification, resource state, expiry của grant.
- Context như MFA/risk nếu policy có.

**Phản mẫu:**

```text
cache key = "/documents?page=1"

Bob@org_a nhận trang chứa doc_a2.
Alice@org_a dùng cùng key -> nhận doc_a2 dù không có grant.
```

Cache cần có scope phù hợp, không tái sử dụng page giữa principal/tenant/policy khi không chứng minh hai kết quả được chia sẻ hợp lệ. Với dữ liệu private, `Cache-Control: private, no-store` là lựa chọn thận trọng nhưng vẫn phải bảo vệ server-side caches và CDN.

### Khi có revoke

Giả sử Alice đọc trang 1 khi có quyền `doc_a3`; sau đó Bob thu hồi grant trước trang 2:

- Trang 2 phải tính lại quyền theo chính sách freshness.
- Cursor từ trang 1 **không bảo lưu** `doc_a3` trong tập được phép.
- Count/cached result phải invalidate hoặc kiểm version đúng cam kết.
- Nếu backend yêu cầu consistency mạnh, có thể trả `RESTART_PAGINATION` thay vì dùng snapshot cũ.

TTL ngắn giảm thời gian stale nhưng **không thay thế** chính sách thu hồi tức thời nếu sản phẩm đã cam kết điều đó.

## 24. Concurrency: thay đổi dữ liệu giữa các trang

Một sequence:

```text
t0: Alice tải trang 1 với cursor C1.
t1: Một document mới được thêm.
t2: doc_a3 đổi created_at hoặc bị move/archived.
t3: Alice tải trang 2 bằng C1.
```

Keyset có thể tránh một số lỗi do offset thay đổi, nhưng **không bảo đảm snapshot cố định** khi trường sort, membership, ACL hoặc resource state thay đổi.

### Hai contract thường dùng

| Contract | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Live pagination**: mỗi trang kiểm quyền/dữ liệu hiện hành | Thu hồi quyền được phản ánh theo chính sách | Có thể lặp/thiếu item khi sort hoặc scope đổi |
| **Consistent snapshot**: các trang dựa vào snapshot xác định | Thứ tự/count ổn định trong một thời gian | Tốn tài nguyên; phải giải quyết quyền bị thu hồi và tuổi thọ snapshot |

**Snapshot data không phải giấy phép bỏ qua revocation.** Nếu quyền actor bị thu hồi giữa các trang, một snapshot danh sách cũ không được phát content mới trái chính sách. Có thể thiết kế snapshot ID kết hợp kiểm quyền hiện hành hoặc hủy snapshot khi role/ACL thay đổi.

### High-water mark chưa đủ trong mọi tình huống

Lưu mốc lớn nhất `created_at` ở trang đầu giúp giảm ảnh hưởng của bản ghi mới, nhưng nếu sort key có thể sửa hoặc ACL đổi, vẫn có khả năng lặp/bỏ sót. Cần versioned snapshot, immutable sort key hoặc contract live rõ ràng khi yêu cầu tính nhất quán cao.

## 25. API response lỗi: không coi lỗi quyền là trang rỗng

| Tình huống | Response gợi ý | Yêu cầu |
| --- | --- | --- |
| Không có session hợp lệ | `401` | Không trả collection |
| Actor thiếu `document:list` trong tenant | `403` hoặc `404` theo contract | Không trả metadata tồn tại |
| Query sai schema, pageSize không hợp lệ | `400` | Không chạy query tốn kém hoặc bỏ policy |
| Cursor bị sửa/hết hạn/sai context | `400 INVALID_CURSOR` generic | Không giải mã/nhận payload như authority |
| Permission revision đổi | `409 RESTART_PAGINATION` nếu contract chọn | Không dùng quyết định cache cũ |
| PIP/DB authorization không sẵn sàng | `503` hoặc lỗi an toàn tương đương | **Không fallback sang list toàn tenant** |
| Có quyền list nhưng không có document được xem | `200` và `items=[]` | `hasNextPage=false` khi đã chứng minh hết authorized set |

**Đừng biến timeout của PDP thành `items=[]` rồi trả `200`** như thể user không có document. Điều đó có thể che lỗi giám sát, làm sai UI hoặc khiến logic retry đi vào một nhánh fail-open khác.

Không trả lỗi “cursor này là của Bob tại org_b” cho caller chưa có quyền biết Bob/tenant B. Audit nội bộ có thể lưu `CURSOR_WRONG_PRINCIPAL` hoặc `CURSOR_WRONG_SCOPE` khi cần điều tra.

## 26. Test fixture nhiều tenant, ACL, thời gian và sort

Một bộ kiểm thử tốt nên tạo:

- **Tenant A/B**, cùng hoặc khác ID document theo schema; actor có role một tenant và actor có role ở cả hai tenant.
- Document owner, shared, private, archived, revoked grant, expired grant, explicit deny.
- Document có `created_at` trùng nhau để kiểm tie-breaker `id`.
- Một số document private **xen kẽ** item được phép theo sort order.
- Trang có ít item được phép hơn `pageSize` và trang đủ `pageSize+1` item được phép.
- Cursor bị sửa byte, quá hạn, của principal khác, tenant khác, filter/sort/pageSize khác.
- Membership/ACL bị revoke giữa page 1 và page 2.
- Concurrent insert/delete/move/rename/sort-key update, PIP timeout, search index trễ.
- API list REST, GraphQL, search, export và khả năng cache cross-user.

### Đối chứng dương/âm tính

```text
Positive:
  Alice xem doc_a1, doc_a3 theo policy.
  Bob xem doc_a2 nếu có quyền.

Negative:
  Alice không thấy doc_a2 hoặc tài liệu B.
  totalCount và pageInfo không dựa trên doc_a2/B.
  Alice không thể dùng cursor của Bob hoặc tenant B.
```

Nếu chỉ test “Alice không thấy doc_b1” nhưng endpoint đang luôn trả `500` hoặc danh sách rỗng do seed lỗi, negative tests có thể xanh giả. Cần positive controls với dữ liệu thật trong fixture.

## 27. TypeScript test: chứng minh phân trang theo tập được phép

```ts
// Giả mã integration test; api, fixture, testDb là dependency của test suite.
test("pages are built from authorized documents only", async () => {
  await fixture.seedDocumentsWithInterleavedPermissions({
    tenantId: "org_a",
    actor: "alice",
    pageSize: 2
  });

  const p1 = await api.get(
    "/tenants/org_a/documents?limit=2",
    { as: "alice" }
  );
  expect(p1.status).toBe(200);
  expect(p1.body.items.map((x: { id: string }) => x.id))
    .toEqual(["doc_a8", "doc_a6"]);
  expect(p1.body.pageInfo.hasNextPage).toBe(true);

  const p2 = await api.get(
    "/tenants/org_a/documents?limit=2&cursor=" +
      encodeURIComponent(p1.body.pageInfo.nextCursor),
    { as: "alice" }
  );
  expect(p2.status).toBe(200);
  expect(p2.body.items.map((x: { id: string }) => x.id))
    .toEqual(["doc_a5", "doc_a3"]);
  expect(p2.body.pageInfo.hasNextPage).toBe(false);
  expect(p2.body.pageInfo.nextCursor).toBeNull();

  const serialized = JSON.stringify([p1.body, p2.body]);
  expect(serialized).not.toContain("doc_private");
  expect(serialized).not.toContain("TENANT_B_TEST_ONLY");
});
```

**Fixture phải bảo đảm đúng thứ tự `created_at/id` và quyền theo policy** trước khi test. Test dùng cursor do server phát hành, không tự ghép cursor giả từ ID trong SQL.

### Test cross-user cursor

```ts
test("Bob's cursor is not a transferable authorization", async () => {
  const bob = await api.get(
    "/tenants/org_a/documents?limit=1", { as: "bob" }
  );
  expect(bob.status).toBe(200);
  expect(bob.body.pageInfo.hasNextPage).toBe(true);

  const cursor = bob.body.pageInfo.nextCursor;
  const stolen = await api.get(
    "/tenants/org_a/documents?limit=1&cursor=" +
      encodeURIComponent(cursor),
    { as: "alice" }
  );
  expect([400, 403, 404]).toContain(stolen.status);
  expect(JSON.stringify(stolen.body)).not.toContain("doc_private");
});
```

Trạng thái cụ thể phụ thuộc API contract, nhưng **không** được trả trang của Bob cho Alice. Những test này nên chạy bằng principal/credential thật của fixture; không dùng token admin giả làm Alice/Bob.

### Test thu hồi quyền giữa các trang

```ts
test("revocation prevents stale page authorization", async () => {
  const first = await api.get(
    "/tenants/org_a/documents?limit=1", { as: "alice" }
  );
  expect(first.status).toBe(200);
  expect(first.body.pageInfo.nextCursor).not.toBeNull();

  await fixture.revokeListPermission("alice", "org_a");

  const second = await api.get(
    "/tenants/org_a/documents?limit=1&cursor=" +
      encodeURIComponent(first.body.pageInfo.nextCursor),
    { as: "alice" }
  );
  expect([403, 404]).toContain(second.status);
  expect(JSON.stringify(second.body)).not.toContain("doc_a2");
});
```

Nếu hệ thống cam kết thu hồi theo một độ trễ đã định, test phải đồng bộ với cơ chế/consistency đó thay vì ngủ một khoảng tùy ý rồi đoán. Với revoke tức thời, cần invalidation/version/consistent read hoặc guard tương đương.

## 28. Kiểm thử thuộc tính và kịch bản biến hình

Ngoài fixture cố định, có thể kiểm tra một bất biến tổng quát:

```text
Với actor S, tenant T, action document:read-metadata:

Allowed(S,T) = tập document được oracle độc lập xác minh có quyền.
Observed(S,T) = hợp các items đi qua mọi trang trả về.

Yêu cầu:
  Observed(S,T) ⊆ Allowed(S,T)
  Mọi item không trùng nhau khi dataset/policy snapshot ổn định.
  Nếu query kết thúc bình thường và snapshot ổn định:
    Observed(S,T) = Allowed(S,T) sau business filter.
  totalCount == |Allowed(S,T) sau filter| (nếu hỗ trợ exact count).
  hasNextPage / cursor dựa vào authorized set.
```

**Oracle độc lập** nên được tạo từ quyền fixture dự kiến, không chỉ gọi lại chính PDP đang cần test để xác định expected result; nếu dùng cùng implementation, cùng một lỗi có thể khiến test pass giả.

### Metamorphic tests

Thử thay đổi đúng một yếu tố trong input/fixture:

1. Thêm document private mới vào tenant A, **không** cấp Alice: trang, count và pageInfo của Alice không được tiết lộ sự tồn tại mới đó (trong điều kiện sort/snapshot khác không đổi).
2. Thêm document có grant cho Alice: kết quả/`hasNextPage` có thể thay đổi theo authorized set.
3. Đổi role ở tenant B, giữ scope A không đổi: không mở quyền mới trên A.
4. Revoke `read-metadata` trên một document: item biến mất khỏi các trang tương lai.
5. Đổi sort/filter nhưng tái sử dụng cursor cũ: bị từ chối hoặc reset theo contract, không tự áp dụng sai vị trí.
6. Tạo hai document cùng `created_at`: thứ tự vẫn xác định nhờ `id`.
7. Thêm grant trùng hoặc nhiều ACL rows: item không bị nhân bản, count không tăng giả.
8. Thay request từ REST sang GraphQL/search: không có đường nào bỏ qua authorization.

Lưu seed property-based test để tái hiện các trường hợp hiếm: nhiều row riêng tư xen kẽ, ACL hết hạn, sort key trùng, revoke đúng lúc đổi trang.

## 29. Ma trận kiểm thử Pagination authorization

| # | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | Alice list tài liệu A theo quyền | Chỉ các item metadata được phép |
| 2 | Bob list tài liệu A theo quyền của Bob | Tập khác Alice nếu ACL khác |
| 3 | Alice đổi path thành tenant B không có membership | Không cấp quyền/không lộ B |
| 4 | Alice là admin ở B, viewer ở A | Dùng role đúng tenant A |
| 5 | Document private xen kẽ các document được phép | Trang được lấp từ authorized set |
| 6 | Một trang thô đầy nhưng không có row được phép | Không dùng raw count làm `hasNextPage` |
| 7 | Không có document được phép | `items=[]`, `hasNextPage=false` nếu đã xác minh |
| 8 | Có đúng `pageSize` item được phép | `hasNextPage=false` |
| 9 | Có đúng `pageSize+1` item được phép | `hasNextPage=true` trang đầu |
| 10 | Exact `totalCount` được yêu cầu | Count không bao gồm private/out-of-tenant |
| 11 | Facet theo status/classification | Không tính dữ liệu ngoài quyền |
| 12 | `Link` header/`nextCursor` chứa private row ID | Không phát private metadata |
| 13 | `lastPage` tính từ tổng raw DB | Test phát hiện metadata leak |
| 14 | `pageSize=0`, âm, chữ hoặc quá max | Query bị từ chối theo contract |
| 15 | `OFFSET` rất lớn | Bảo vệ tài nguyên, không scan vô hạn |
| 16 | Các document cùng timestamp | Không lặp/mất do tie-breaker `id` |
| 17 | Document có nhiều grant allow | Không nhân bản item/count |
| 18 | Grant expired/revoked | Document không hiện nếu không còn quyền khác |
| 19 | Explicit deny có hiệu lực, kể cả owner | Không hiện nếu policy deny-overrides |
| 20 | Parent/project cho quyền nhưng child restricted | Chỉ thừa kế theo rule hợp lệ |
| 21 | Filter hoặc sort dùng field không được phép | Reject/giới hạn theo policy |
| 22 | Body/header gửi `isAdmin`, `tenantId` giả | Không mở quyền |
| 23 | Cursor bị sửa một byte hoặc HMAC sai | `INVALID_CURSOR` |
| 24 | Cursor base64 tự tạo, chưa ký | Không được tin |
| 25 | Cursor quá hạn | Từ chối/reset theo contract |
| 26 | Cursor của Bob gửi bằng session Alice | Không chuyển quyền sang Alice |
| 27 | Cursor của tenant A dùng trong tenant B | Không chấp nhận context sai |
| 28 | Cursor đổi filter nhưng giữ sort | Không chấp nhận context sai |
| 29 | Cursor đổi sort nhưng giữ filter | Không chấp nhận |
| 30 | Cursor đổi pageSize ngoài contract | Không chấp nhận |
| 31 | Cursor dùng cho export/delete thay vì list | Không mở action khác |
| 32 | Role `document:list` bị thu hồi giữa hai trang | Trang kế tiếp bị từ chối |
| 33 | ACL read-metadata của một item bị revoke | Không trả item trái quyền từ cache |
| 34 | Policy version đổi, cursor cũ | Restart/recheck theo contract |
| 35 | PIP/DB authorization timeout | Không trả `200` và dữ liệu thô |
| 36 | Member không tồn tại vs PIP unavailable | Deny khác Indeterminate, cả hai không Permit |
| 37 | Concurrent insert trước/trong pagination | Contract live/snapshot được tôn trọng |
| 38 | Concurrent delete/archival | Không trả resource không còn hợp lệ |
| 39 | Concurrent update sort key | Không mất/lặp ngoài contract đã công bố |
| 40 | RLS context bị rò giữa pooled connections | Không trộn tenant A/B |
| 41 | GraphQL `edges` được lọc nhưng `totalCount` thô | Test FAIL |
| 42 | GraphQL nested project/documents | Check child object và parent relation |
| 43 | Search `totalHits` của dữ liệu B | Không lộ cho actor A |
| 44 | Autocomplete/highlight/facet từ index private | Không lộ |
| 45 | Page cache dùng chung key giữa Alice/Bob | Không trả page của Bob cho Alice |
| 46 | CDN/shared cache trả response B cho A | Không phát private content trái quyền |
| 47 | API list metadata rồi detail content | Content vẫn cần quyền riêng |
| 48 | Download/thumbnail/HEAD/Range dựa vào cursor | Không dùng cursor thay permission |
| 49 | Page 1 `hasNextPage=true` nhưng trang 2 từ cursor sai scope | Không cấp quyền |
| 50 | Item `createdAt`/`title` bị field policy giới hạn | DTO không lộ field |
| 51 | API query dùng `JOIN` tạo bản ghi trùng | Đếm/phân trang theo resource unique |
| 52 | Cursor có ID nhạy cảm không mã hóa | Test threat model/confidentiality, dùng AEAD nếu cần |
| 53 | Trang đầu không có `document:list` nhưng có object grant | Collection policy vẫn enforce |
| 54 | Request list được phép, item không có ACL | Item bị loại khỏi authorized set |
| 55 | Test chỉ nhìn HTTP 200, không kiểm pageInfo/count | Bổ sung assertion metadata |
| 56 | API trả `200 items=[]` khi authz service lỗi | Test FAIL: thiếu bằng chứng |

## 30. Những lỗi triển khai thường gặp

| Phản mẫu | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Lọc ACL sau `LIMIT/OFFSET` | Trang thưa, metadata leak, thiếu item | Áp authorization trước page |
| `COUNT(*)` toàn tenant rồi lọc items | Lộ số document private | Count authorized set hoặc bỏ count |
| `hasNextPage = rawRows.length === n` | Lộ row ngoài quyền | `n+1` authorized lookahead |
| Cursor chứa raw private ID | Lộ resource metadata | Cursor từ item được phép + bảo vệ token |
| Base64 cursor không ký | User sửa tenant/filter/sort/position | HMAC/chữ ký/AEAD/stateful |
| Cursor đã ký là quyền | Bypass revoke hoặc role change | Re-authorize mỗi page |
| Cursor không bind principal/tenant | Dùng page context của user khác | Bind context và validate |
| Không bind filter/sort | Reuse cursor sai collection | Canonical query fingerprint |
| Chỉ kiểm collection role | Lộ private object cùng tenant | Row-level ACL/ReBAC/ABAC |
| Chỉ kiểm ACL, bỏ tenant | BOLA cross-tenant | Verified tenant + membership scope |
| JOIN grants tạo duplicate rows | Sai count, pagination, UI | `EXISTS` hoặc distinct đúng |
| Sort theo field bị cấm | Side-channel | Sort/filter allowlist theo permission |
| GraphQL resolver count query khác | Leak qua `totalCount` | Chia sẻ authorized-set predicate |
| RLS test bằng superuser | Bypass chính sách DB trong test | Test đúng DB role production |
| Cache page theo URL | Cross-principal response leak | Scope key, invalidation, no-store |
| PDP lỗi biến thành list rỗng | Che lỗi, fail-open downstream | `Indeterminate` và lỗi an toàn |
| Snapshot cũ dùng sau revoke | Tiếp tục lộ tài liệu | Recheck/invalidate/restart |
| Mọi route có `page` mặc định public | Không kiểm policy collection | PEP ở server cho từng action |

## 31. Bài tập tình huống có lời giải

### Tình huống A — Lọc sau khi `LIMIT`

Alice chỉ có quyền xem document đứng thứ 2, 4, 5 trong thứ tự toàn tenant. API lấy `LIMIT 3` trước rồi filter, trả một item và `hasNextPage=true` vì raw rows đủ ba dòng. Vấn đề là gì?

**Đáp án:** API phân trang theo **tập thô**, không theo tập được phép; `hasNextPage` cũng chịu ảnh hưởng của các row Alice không được xem. Phải áp ACL/tenant trước sort/page hoặc tạo quy trình cursor duyệt authorized set tương đương.

### Tình huống B — `totalCount` làm lộ dữ liệu

API trả hai item Alice được phép, nhưng `totalCount=140` là số document của toàn tenant. Vì không có nội dung bí mật trong `items` nên đội phát triển cho rằng an toàn. Đúng không?

**Đáp án:** Không. Count có thể là thông tin nhạy cảm. Nó phải đếm tập được phép theo cùng filter/policy hoặc không được trả nếu không có quyền xem aggregate.

### Tình huống C — Cursor “đã ký” sau khi bị thu hồi role

Bob có cursor được ký hợp lệ từ trang 1. Tenant admin thu hồi `document:list` của Bob, nhưng backend cho phép Bob tải trang 2 vì cursor vẫn có chữ ký đúng. Lỗ hổng nào xuất hiện?

**Đáp án:** Cursor bị dùng làm **bằng chứng authorization**. Chữ ký chỉ xác minh token không bị sửa; server vẫn phải xác thực principal, tenant/action và quyền hiện hành. Quyết định cũ không tồn tại mãi mãi.

### Tình huống D — Dùng cursor khác người

Bob gửi cursor cho Alice. Alice đăng nhập hợp lệ nhưng không có quyền trên tài liệu của Bob. Backend chỉ đọc vị trí `lastId` từ cursor và trả trang tiếp. Cần sửa gì?

**Đáp án:** Bind/verify cursor tới principal, tenant, action, filter/sort/pageSize và TTL; quan trọng hơn, query phải lọc **authorized set của Alice**, không trả rows theo quyền của Bob. Không dùng base64 không ký làm token có thẩm quyền.

### Tình huống E — Search đúng items, sai `totalHits`

Search service lọc `hits[]` theo ACL trước khi trả, nhưng trả `totalHits` từ search index toàn hệ thống. Kết quả có thể bị khai thác như thế nào?

**Đáp án:** Caller có thể dò sự tồn tại hoặc số lượng tài liệu private bằng từ khóa và metadata. `totalHits`, facet, highlight và `hasNextPage` phải dựa trên phạm vi có thể công bố hoặc bị loại khỏi response.

### Tình huống F — Hai tài liệu cùng timestamp

Document A và B có cùng `created_at`. Pagination chỉ dùng `ORDER BY created_at DESC` và cursor chứa timestamp. Có thể xảy ra gì?

**Đáp án:** Thứ tự không duy nhất, có nguy cơ bỏ/lặp item ở ranh giới page. Cần tie-breaker (ví dụ ID duy nhất), điều kiện keyset tương ứng và test timestamp trùng.

### Tình huống G — Quyền bị thu hồi giữa trang

Alice tải trang 1 khi có quyền trên `doc_a3`. Sau đó grant bị revoke, nhưng cache của trang 2 còn chứa `doc_a3`. Có thể vẫn trả vì đó là “cùng phiên phân trang” không?

**Đáp án:** Không mặc định. Phải tuân chính sách revoke/consistency. Có thể re-authorize mỗi trang, invalidation hoặc yêu cầu restart pagination; cursor/snapshot không tự giữ quyền.

### Tình huống H — GraphQL nested documents

User được xem metadata của project A, resolver `project.documents(first:20)` lấy mọi document con rồi trả `totalCount` thô; `edges` được lọc theo ACL. Có an toàn không?

**Đáp án:** Không. Cần kiểm object-level trên từng document, quan hệ project–document, tenant và các field; `totalCount`/`hasNextPage` phải tương ứng authorized connection. Quyền xem project không tự mở quyền xem mọi child.

### Tình huống I — Query ACL lỗi

PIP/graph service timeout khi lọc tài liệu. Developer trả `200 {items:[], hasNextPage:false}` để không lộ dữ liệu. Đây có phải fail closed đầy đủ không?

**Đáp án:** Tuy không trả nội dung private, phản hồi **giả vờ xác nhận tập rỗng** che lỗi và có thể tạo quyết định sai ở phía client. Cần trả trạng thái `Indeterminate`/lỗi an toàn phù hợp như `503`, tránh tiếp tục xử lý dữ liệu không đủ bằng chứng.

## 32. Checklist triển khai Pagination authorization

- [ ] Có permission collection `document:list` (hoặc chính sách tương đương) và object `read-metadata` riêng?
- [ ] Principal đã xác thực; tenant thật/membership được server xác minh?
- [ ] Mọi item được lọc theo owner/ACL/ReBAC/ABAC/explicit deny trước `LIMIT/OFFSET` hoặc cách tương đương?
- [ ] Business filter chỉ được áp dụng trên field/thuộc tính caller được phép sử dụng?
- [ ] Sort order ổn định, có tie-breaker duy nhất và keyset predicate đúng thứ tự?
- [ ] `pageSize`/offset/cursor độ dài được giới hạn và validate runtime?
- [ ] `hasNextPage` tính từ `pageSize+1` **item được phép**, không phải raw rows?
- [ ] `nextCursor`/`endCursor` trỏ sau item được phép, không chứa private ID không nên lộ?
- [ ] Cursor có tính toàn vẹn (HMAC/chữ ký/AEAD hoặc stateful), không chỉ base64?
- [ ] Cursor bind principal, tenant, action, filter, sort, pageSize, TTL và revision cần thiết?
- [ ] Mỗi request dùng cursor vẫn kiểm quyền hiện hành và xử lý revoke/restart đúng contract?
- [ ] `totalCount`/`pageCount`/facets/search totalHits chỉ công bố dữ liệu đã được phép?
- [ ] Nếu exact count, items/count dùng cùng predicate và consistency contract?
- [ ] Group/multi-parent ACL, classification và field-level policy có được áp dụng trong query thật?
- [ ] REST/GraphQL/nested resolver/search/export có semantics permission thống nhất?
- [ ] RLS/DB role/connection pool không làm lộ tài liệu giữa tenant?
- [ ] Response/decision cache không dùng chung sai principal/tenant/action/snapshot?
- [ ] PIP timeout, missing ACL, cursor lỗi và `Indeterminate` không thành `Permit` hoặc danh sách giả?
- [ ] Positive/negative tests gồm item xen kẽ, private count, cursor cross-user, revoke giữa page và timestamp trùng?
- [ ] Kiểm thử không chỉ `items`, mà cả `pageInfo`, headers, cache, facets và metadata?

## 33. Kết luận

**Pagination authorization** đòi hỏi nhiều hơn việc lọc dữ liệu ở cuối response. Một API an toàn phải xây dựng **tập đối tượng được phép theo subject–action–resource–context**, áp tenant/owner/ACL/ReBAC/ABAC và deny phù hợp, rồi mới tính thứ tự, `LIMIT/OFFSET` hoặc cursor, `hasNextPage`, `totalCount` và các aggregate. **Cursor chỉ là trạng thái truy vấn, không phải quyền truy cập**: mỗi trang vẫn phải kiểm principal, tenant, action và quyền hiện hành.

Khi kết hợp **PEP tại server, PDP/PIP đáng tin, SQL/RLS có scope, DTO field-level, keyset có thứ tự xác định, cursor được bảo vệ, cache/revocation và kiểm thử nhiều tenant**, đội phát triển có thể ngăn rò rỉ dữ liệu qua danh sách, search và GraphQL dù endpoint detail đã phân quyền đúng. Đó là ứng dụng trực tiếp của **least privilege**, **deny by default** và **fail closed** trong toàn bộ vòng đời API.
