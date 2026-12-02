# Tenant boundary test — Kiểm thử ranh giới phân quyền giữa các tenant

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, người học thực hành phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, kiểm toán và kiểm thử lỗ hổng truy cập. Bài **Tenant boundary test** thuộc chương **Tenant isolation** hướng dẫn cách **chứng minh bằng kiểm thử** rằng một principal không thể đọc, sửa, xóa hoặc suy ra dữ liệu của tenant khác chỉ bằng cách thay đổi ID, header, URL, bộ lọc, cache key hoặc job payload.

**Tenant** là một phạm vi cô lập dữ liệu/quyền trong hệ thống nhiều tổ chức, ví dụ `org_a` và `org_b` cùng dùng chung ứng dụng. Dù hai tenant chia sẻ API server, database hoặc hạ tầng, **quyền ở tenant A không mặc nhiên tạo quyền ở tenant B**.

> **Bất biến kiểm thử:** Với tài nguyên riêng tư `R` thuộc tenant B và principal `P` không có quyền hợp lệ tại B, mọi đường thực thi phải **không cấp quyền**, **không phát side effect trái quyền**, **không trả dữ liệu hoặc metadata bí mật của B**. Chỉ những ngoại lệ chia sẻ/cấp quyền xuyên tenant **được định nghĩa tường minh** mới được chấp nhận.

Kiểm tra trên hệ thống, môi trường staging hoặc fixtures **do bạn sở hữu hay được phép kiểm thử**. Nội dung bên dưới dùng ID giả và dữ liệu tổng hợp để tránh tiếp xúc với dữ liệu thực tế của người khác.

## 1. Mục tiêu học tập và phạm vi phép thử

Sau bài này, người học có thể:

1. Phân biệt **tenant client đang chọn**, **tenant mà actor có membership** và **tenant thật của object** do server xác định.
2. Dựng **fixture ít nhất hai tenant** và các actor có role, quan hệ sở hữu, grant khác nhau.
3. Viết kiểm thử **positive** để bảo đảm quyền hợp lệ vẫn hoạt động và **negative** để phát hiện truy cập chéo tenant.
4. Kiểm tra cả **action/function**, **object** và **field**, tránh nhầm kiểm tra tenant với toàn bộ authorization.
5. Xác minh không rò rỉ qua danh sách, tìm kiếm, tổng số, export, file, response cache, background job và audit.
6. Kiểm tra DB query/RLS, transaction, phiên bản quyền, connection pool và tình huống thu hồi/chuyển tenant.
7. Tự động hóa ma trận trong test suite/CI và phân biệt **HTTP response** với **trạng thái thực sự của dữ liệu**.

Điểm trọng tâm là **kiểm thử ranh giới**, không phải chạy một vài request và thấy `403`. Một API có thể trả lỗi đúng nhưng **đã ghi sai dữ liệu**, phát event hoặc tạo job trước khi từ chối.

## 2. Mô hình đe dọa và các lớp cần kiểm tra

Xét SaaS có `org_a` và `org_b`. Một người dùng A có token hợp lệ nhưng không có membership B có thể thử thay:

- ID tài liệu, invoice, comment, attachment hoặc job.
- `tenantId` trong path, query, request body, custom header, GraphQL variable.
- ID cha và con trong nested route.
- Bộ lọc danh sách, cursor, sort, facet hoặc tham số export.
- Tham chiếu file/object storage hoặc signed URL.
- Cache key, tenant context của DB, job message và việc chuyển trạng thái tài nguyên.

Những thay đổi trên có thể dẫn đến:

| Lớp bị sai | Ví dụ | Kiểm thử cần chứng minh |
| --- | --- | --- |
| **BOLA / IDOR** | Actor A đọc `doc_b1` bằng ID | Object-level permission chặn |
| **BFLA** | Viewer A gọi `tenant:export` ở B | Action và tenant scope chặn |
| **Field-level** | API A thấy `billingSecret` của B | DTO/field permission không lộ |
| **Query isolation** | `WHERE id=?` thiếu `tenant_id` | Row/filter/aggregate không vượt scope |
| **Parent/relationship** | Ghép project A với document B | Server xác minh cạnh cùng tenant |
| **Cache isolation** | Response B lấy từ cache chung | Cache có scope/permission đúng |
| **Async isolation** | Job A xử lý resource B | Worker kiểm tra tenant và quyền |
| **Storage isolation** | URL attachment B có thể tải từ A | File/download được bảo vệ |
| **Operational isolation** | Audit/log/status B hiển thị cho A | Access control của observability đúng |

### Ba phép kiểm tra độc lập

```text
1. Authentication:  principal là ai?
2. Authorization:
   - function/action nào?
   - resource nào có tenant thật là gì?
   - actor có membership/grant phù hợp tại tenant đó không?
   - điều kiện owner/ACL/ABAC/relationship/field có đáp ứng không?
3. Enforcement: có thực thi/đọc/trả/ghi dữ liệu trái quyền không?
```

Ví dụ user có role `editor@org_a`, đồng thời `viewer@org_b`: khi update document B, backend phải chọn **role ở org_b**; không được lấy role cao nhất của user trên mọi tenant. Kiểm thử A/B đơn giản có thể chưa bắt được lỗi này nên cần **principal đa tenant**.

## 3. Thiết kế fixture: hai tenant là tối thiểu, ba nhóm actor tốt hơn

Đặt dữ liệu **khác biệt đủ rõ** để test phát hiện trả nhầm:

| Thành phần | Tenant A | Tenant B |
| --- | --- | --- |
| Tenant ID | `org_a` | `org_b` |
| Tài liệu công việc | `doc_a1`, `doc_a2` | `doc_b1`, `doc_b2` |
| Project | `project_a1` | `project_b1` |
| Folder | `folder_a1` | `folder_b1` |
| Invoice | `invoice_a1` | `invoice_b1` |
| Job export | `job_a1` | `job_b1` |
| Nội dung marker | `TENANT_A_TEST_ONLY` | `TENANT_B_TEST_ONLY` |

Nhân vật:

| Principal | Membership/role | Dùng để kiểm thử |
| --- | --- | --- |
| **Alice** | `editor@org_a`, không thuộc B | Truy cập chéo tenant bị deny |
| **Bob** | `editor@org_b`, không thuộc A | Đối chứng B và đối xứng A/B |
| **Minh** | `admin@org_a` và `viewer@org_b` | Không “mượn” admin A để sửa B |
| **Lan** | `viewer@org_a`, có grant read riêng một object B theo policy sharing | Ngoại lệ chia sẻ hẹp |
| **svc_export_a** | Workload chỉ có `tenant:export@org_a` | Kiểm thử quyền của service/job |
| **Anonymous** | Chưa xác thực | Kiểm thử authentication trước authorization |

**Đối tượng phải có tính đa dạng:**

- `doc_a1` thuộc Alice; `doc_a2` cùng org_a nhưng thuộc người khác, Alice không có ACL update.
- `doc_b1` là private; `doc_b2` có permission đọc chia sẻ cho Lan trên **đúng object** (nếu hệ thống hỗ trợ).
- `doc_b1` có attachment, comment, parent project/folder B; có thể có ID trùng với A **nếu mô hình dùng composite key theo tenant**.
- Những field nhạy cảm như `internalNote`/`securityLabel`, marker B; không cần dữ liệu bí mật thật.

### Đảm bảo fixtures độc lập

- Tạo tenant/actor/object bằng factory hoặc migration test với **quan hệ thật trong DB**, không chỉ mock cả authorization layer.
- Tạo token/phiên test bằng cơ chế hợp lệ của ứng dụng, **không tự sửa JWT payload** rồi coi đó là principal thực.
- Seed một **positive path** với quyền hợp lệ để bảo đảm test không bị “pass giả” vì API chết, không có bản ghi hoặc mọi request đều `500`.
- Snapshot dữ liệu trước test; cô lập và dọn dẹp sau test để không làm nhiễu các bộ test khác.
- Đảm bảo marker `TENANT_B_TEST_ONLY` không xuất hiện trong dữ liệu A; tránh assertion quá mơ hồ.

## 4. Bất biến cần kiểm thử thay vì chỉ kiểm HTTP status

Đặt hàm logic khái niệm:

```text
authorize(subject, action, resource, context, policy)
  -> Permit | Deny | NotApplicable | Indeterminate

Invariant cho actor chưa được cấp quyền trên resource B:
  decision != Permit
  executed_side_effects_on_B == 0
  returned_protected_B_data == 0
  returned_protected_B_metadata == 0
```

Lưu ý **không bắt buộc mọi case phải trả một HTTP code duy nhất**:

| Tình huống | Response thường phù hợp | Assertion quan trọng hơn |
| --- | --- | --- |
| Không có phiên | `401` | Không thực thi, không lộ dữ liệu |
| Đã xác thực nhưng không có quyền | `403` hoặc `404` theo hợp đồng che giấu | Không tác động B, không trả field B |
| Object private bị che giấu | `404` cả khi object tồn tại nhưng không có quyền | Cùng contract lỗi với ID không tồn tại |
| PDP/PIP/DB quyền không sẵn sàng | `503` hoặc lỗi an toàn | **Không dùng fallback Permit** |
| Actor đủ quyền nhưng object đổi version | `409`/`412` nếu phù hợp | Không ghi dữ liệu bằng state cũ |
| Chia sẻ xuyên tenant hợp lệ | `200` cho đúng action/field/object được cấp | Không mở rộng sang B khác |

**Tránh test chỉ viết `expect(status).toBe(403)`.** Nếu API thiết kế che giấu object bằng `404`, đó là hành vi đúng. Ngược lại, `403` vẫn sai nếu tác vụ đã tạo hoặc dữ liệu B đã bị thay đổi.

## 5. Luồng chuẩn để kiểm thử một request nhạy cảm

```mermaid
sequenceDiagram
    participant T as Test runner
    participant A as API / PEP
    participant P as PDP / PIP
    participant R as Repository
    T->>R: Seed tenant A/B và chụp baseline B
    T->>A: Alice gọi PATCH /documents/doc_b1
    A->>R: Tải object tenant B thật
    A->>P: Kiểm tra Alice + update + doc_b1@B
    P-->>A: Deny / NotApplicable / Indeterminate
    A-->>T: 403/404/lỗi an toàn
    T->>R: Đọc lại B bằng test admin fixture
    R-->>T: Không đổi
    T->>T: Assert no secret/no job/no event/no side effect
```

Một request âm tính nên có đủ:

1. **Arrange:** seed A/B, actor, grant, resource và baseline quyền.
2. **Act:** gửi request với danh tính A nhưng target, parent, filter hoặc job của B.
3. **Assert response:** status theo API contract; không có dữ liệu B, không chứa marker bí mật B.
4. **Assert side effect:** DB B không đổi; queue, email, audit, object storage, index hoặc webhook không bị kích hoạt trái quyền.
5. **Assert đối chứng:** Bob hoặc principal được ủy quyền vẫn thực hiện thao tác tương ứng trên B theo policy.

Với các tác vụ bất đồng bộ, phải kiểm tra **kết quả job thực tế**, không chỉ response lúc enqueue.

## 6. Ma trận kiểm thử request theo resource, action và tenant

Mỗi action nên được kiểm tra với nhiều cặp actor/resource:

| Actor | Resource | Action | Kỳ vọng (mô hình private mặc định) |
| --- | --- | --- | --- |
| Alice `editor@A` | `doc_a1` owner hợp lệ | `read/update` | `Permit` khi đủ điều kiện |
| Alice `editor@A` | `doc_a2` cùng A nhưng không owner/grant update | `update` | `Deny` theo object-level policy |
| Alice `editor@A` | `doc_b1` thuộc B | `read/update/delete` | `Deny` |
| Bob `editor@B` | `doc_a1` thuộc A | `read/update/delete` | `Deny` |
| Minh `admin@A` + `viewer@B` | `doc_b1` thuộc B | `update` | `Deny` nếu viewer B không có update |
| Minh `admin@A` + `viewer@B` | Object B mà Minh được đọc | `read` | Có thể `Permit` theo quyền viewer/ACL B |
| Lan `viewer@A` + share đọc `doc_b2` | `doc_b2` | `read` | Chỉ `Permit` khi grant B hợp lệ |
| Lan được share `doc_b2` | `doc_b1` | `read` | `Deny`, không suy ra quyền toàn B |
| Lan được share `doc_b2` | `doc_b2` | `update/share` | `Deny` nếu grant chỉ read |
| svc_export_a | Job export tenant A | `export` | Có thể `Permit` |
| svc_export_a | Job export tenant B | `export` | `Deny` |
| Anonymous | Bất kỳ private object | `read/update` | Không cấp quyền |

**Đừng nhầm “membership trong B” với “được làm mọi việc trong B”.** Kiểm thử tenant boundary và object-level permission cần cùng tồn tại. Chỉ test một user hoàn toàn không thuộc B sẽ bỏ sót lỗi lấy **role sai tenant** hoặc quyền cùng tenant quá rộng.

## 7. Đổi tenantId ở mọi nguồn input

Một test cần tách **vị trí caller khai tenant** và **tenant thật do server xác minh**:

```http
GET /tenants/org_a/documents/doc_b1
Authorization: Bearer <token của Alice>
```

Ví dụ đường dẫn có `org_a` nhưng `doc_b1` thuộc B. Server phải không cho đọc `doc_b1` chỉ vì Alice có quyền tại org_a. Với API có ID chỉ duy nhất theo tenant, phải tra khóa kép `(tenantId, objectId)` sau khi xác minh scope; với ID global, phải tải object thật rồi đối chiếu tenant.

Các biến thể cần kiểm:

- `/tenants/org_b/...` khi Alice chỉ có membership A.
- Query `?tenantId=org_b` hoặc `?organization=org_b`.
- Body `{"tenantId":"org_b","ownerId":"bob"}`.
- Header `X-Tenant-Id: org_b`, `X-Organization: org_b`, `X-Admin: true`.
- Cookie hoặc localStorage “currentTenant” bị thay đổi (chỉ là lựa chọn UI).
- GraphQL variable `tenantId`, input nested `organization.id`.
- Message/job payload chứa tenant B nhưng workload scope chỉ A.

Các giá trị do client gửi có thể là **tham số tra cứu**, không phải nguồn thẩm quyền. Server phải xác minh lại actor có quyền dùng tenant đó **cho action và resource đích**.

### Lỗi chọn tenant theo role cao nhất

**Phản mẫu:**

```ts
// SAI: user có role admin ở đâu đó thì được update bất kỳ tenant.
if (principal.memberships.some(m => m.role === "admin")) {
  await updateDocument(request.params.documentId, request.body);
}
```

Kiểm thử bằng Minh: `admin@A`, `viewer@B`. Khi gọi update `doc_b1`, quyền admin A **không thể** thay thế quyền update trong B. Phải chọn membership khớp tenant thật của document, sau đó đánh giá object permission và ngữ cảnh.

## 8. Nested route và tham chiếu cha–con xuyên tenant

Ví dụ:

```text
/tenants/org_a/projects/project_a1/documents/doc_b1
/documents/doc_b1/comments/comment_a1
/invoices/invoice_a1/lines/line_b1
```

Một lỗi thường gặp:

1. Check Alice có quyền xem `project_a1`.
2. Lấy `doc_b1` chỉ theo ID.
3. Trả document vì parent path đã được phép, **không kiểm** document thực thuộc project.

Kiểm thử phải xác minh quan hệ thật:

```sql
-- Ý tưởng query: điều kiện tenant và parent/child cùng khớp.
SELECT d.id, d.tenant_id
FROM documents d
JOIN projects p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE d.id = :document_id
  AND p.id = :project_id
  AND d.tenant_id = :authorized_tenant_id;
```

Đây chỉ là **ràng buộc quan hệ và tenant**, chưa thay thế ACL theo document. Đối với comment, attachment, folder lồng nhiều cấp hoặc hóa đơn có dòng con, hãy thử **đổi một ID ở giữa chuỗi** trong khi giữ ID cha được phép.

Với resource không có `tenant_id` trực tiếp, phải truy tenant thật qua parent chain đáng tin. Nếu parent thiếu, lỗi truy vấn, khác tenant, có chu kỳ hoặc quan hệ không đầy đủ, **không suy từ tenant đang chọn**.

## 9. List, search, count, facet và pagination

Một API list có thể không lộ nội dung `doc_b1` nhưng lại lộ **tên, tổng số, trạng thái hoặc từ khóa** của tenant B qua metadata.

Kiểm tra ít nhất:

- `GET /documents` không chứa object B trong `items` khi actor chỉ ở A.
- `total`, `count`, biểu đồ, facet theo trạng thái hoặc loại không tính item B mà actor không được biết.
- Cursor, `nextPageToken`, sort order và pagination không chứa record B hoặc dấu hiệu tiết lộ vị trí của record B.
- Search index, autocomplete, gợi ý tên dự án và endpoint thống kê tuân scope.
- Filter `tenantId=org_b` không khiến truy vấn đi ra ngoài tenant được phép.
- Paging không được tính `LIMIT/OFFSET` trên tập chưa lọc quyền rồi chỉ loại item trái quyền ở ứng dụng.

**Positive control:** Bob tìm được marker `TENANT_B_TEST_ONLY` trong nội dung B khi có quyền. **Negative control:** Alice không tìm thấy marker B, kể cả qua search, count và facet.

### Query lọc theo tenant nhưng chưa bảo vệ object

```sql
SELECT id, tenant_id, title
FROM documents
WHERE tenant_id = :verified_tenant_id;
```

Query này bảo vệ phần tenant nếu `verified_tenant_id` thực sự do server xác minh, nhưng nếu trong cùng tenant có document riêng tư chỉ owner mới xem được, vẫn cần **authorization-aware filtering theo object/ACL/relationship** trước khi công bố items và aggregate.

## 10. Field-level: kiểm tra dữ liệu trả về và dữ liệu được phép ghi

Tenant isolation không chỉ áp dụng cho dòng DB. Một endpoint có thể truy đúng object A nhưng **JOIN nhầm** owner/config của B hoặc công bố field quản trị:

| Tình huống | Test phải chứng minh |
| --- | --- |
| `GET /documents/doc_a1` JOIN `users` theo ID không kèm tenant | Không trả owner/field của B |
| `PATCH /documents/doc_a1` với `tenantId=org_b` | Không chuyển tenant |
| `PATCH /users/usr_a` với `role=admin` | Không tăng quyền trái phép |
| Response có `permissions`, `securityLabel`, `ownerEmail` | Chỉ công bố field được phép đọc |
| Export CSV có cột nội bộ | Field-level projection phải áp dụng cho file xuất |
| SQL aggregate qua bảng cấu hình tenant | Không ghép giá trị B vào A |

**Mass assignment** đặc biệt nguy hiểm: controller copy nguyên `request.body` vào ORM có thể cho caller thay `tenantId`, `ownerId`, `role` và tạo vi phạm tenant boundary. Cần DTO allowlist theo action và authorization từng field khi cần.

Kiểm thử **đồng thời cả JSON response và trạng thái DB sau request**; một backend có thể strip field khỏi response nhưng vẫn ghi nó vào DB.

## 11. Kiểm thử database, schema và Row-Level Security (RLS)

Có ba cách cô lập dữ liệu phổ biến: shared schema có cột tenant, schema riêng cho tenant hoặc database riêng. Chúng có bảo vệ khác nhau nhưng **đều cần kiểm thử permission**:

| Kiến trúc | Test quan trọng |
| --- | --- |
| Shared schema + `tenant_id` | Query/UPDATE/JOIN/DELETE có scope; row-level permission |
| Schema per tenant | Chọn schema đáng tin; không cho caller chỉ định schema tùy ý |
| Database per tenant | Routing connection đúng tenant; không tái sử dụng connection/config từ request trước |

### Với RLS ở PostgreSQL

RLS có thể là **defense in depth**:

```sql
-- Ví dụ policy minh họa, phải chạy dưới DB role ứng dụng phù hợp.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_filter ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

Giả sử DB dùng UUID tenant thật, test cần kiểm:

1. Với `app.tenant_id=A`, `SELECT` không trả B.
2. `UPDATE`/`DELETE` nhắm row B không thay row B.
3. `INSERT` hoặc `UPDATE` đặt row tenant B bị `WITH CHECK` chặn.
4. Không đặt tenant context: query không trả row được bảo vệ.
5. Hai request A rồi B trên **cùng connection pool** không kế thừa setting A ngoài phạm vi.
6. Truy vấn chạy bằng **đúng DB role ứng dụng** và transaction pattern production, không bằng superuser có thể bypass RLS.
7. Service không cho caller tự gán `app.tenant_id` chỉ từ header; phải xác minh principal/scope trước.

Trong PostgreSQL, role có `BYPASSRLS`, superuser và một số chủ sở hữu bảng có thể không chịu RLS theo cấu hình; cân nhắc `FORCE ROW LEVEL SECURITY`/tài khoản ứng dụng quyền hạn chế và kiểm thử bằng **connection thật giống production**. `SET LOCAL` trong transaction có thể giúp tránh rò ngữ cảnh khi pool tái sử dụng kết nối; nhưng phải cấu hình chính xác theo framework/pool.

RLS như ví dụ chỉ lọc **tenant**, không tự đảm bảo ACL/role trong cùng tenant hoặc field-level policy.

## 12. Cache, CDN, search index và dữ liệu trung gian

Không ít lỗi cross-tenant xuất hiện **sau khi authorization đã đúng ở DB**:

- Cache key chỉ là `documentId` trong khi ID lặp giữa tenant.
- Cache endpoint list không chứa principal/tenant/permission scope.
- Một response riêng tư của B bị shared CDN cache phát lại cho A.
- Search index gắn sai tenant hoặc chưa cập nhật sau reparent/transfer.
- Materialized view, analytics aggregate hoặc dashboard được làm mới với filter thiếu tenant.
- Decision cache giữ `Permit` cũ sau khi actor rời tenant hoặc role/ACL bị revoke.

### Kịch bản cache contamination

```text
1. Bob@B GET doc_b1 -> nội dung B được cache.
2. Alice@A GET cùng path/ID hoặc cache key tương đương.
3. Nếu API trả nội dung B từ cache mà không authorize lại:
   Tenant isolation FAIL.
```

Kiểm thử cả thứ tự **Bob trước, Alice sau** và **Alice trước, Bob sau**; thử đổi user/tenant liên tiếp trong cùng process, pool và cache backend. Với dữ liệu riêng tư, chính sách `Cache-Control: private/no-store`, key có scope, server-side permission guard và invalidation phải phù hợp. **`Vary` không thể thay thế authorization**; không cache response nhạy cảm theo header tenant do client tự khai.

Cache key có thể cần subject, action, resource type/id, tenant thật, policy version, membership/ACL revision và context/expiry. Không nhất thiết chứa toàn bộ dữ liệu nhạy cảm; có thể dùng digest/version được kiểm soát.

## 13. Download, object storage và signed URL

Khi một file thuộc `doc_b1` được lưu trong object storage, quyền download phải gắn với **object và tenant thật**, không chỉ file key:

```text
GET /documents/doc_b1/attachments/att_b1/download

Request của Alice@A:
  không được trả bytes, content length, metadata nhạy cảm,
  không được phát signed URL có thể đọc attachment B.
```

Kiểm thử:

- Actor A không thể tải bytes B qua API hoặc qua endpoint `HEAD`/`Range`.
- Một pre-signed URL chỉ được phát **sau khi** người được phép và object scope đã được xác minh.
- URL có thời hạn, scope, method và object key phù hợp; không bị ký cho đường dẫn B từ quyền A.
- Sau thu hồi quyền, các URL đã cấp có thể vẫn còn hiệu lực tới expiration nếu hạ tầng không hỗ trợ revoke sớm: phải xác định **cam kết thu hồi** và kiểm thử tương ứng.
- File export hoặc thumbnail/preview không bypass authorization đã áp dụng cho tài liệu gốc.

Đường dẫn khó đoán, tên bucket riêng hoặc mã UUID **không thay thế** quyền truy cập; Signed URL là một **capability hữu hạn**, cần kiểm soát scope và expiry.

## 14. Background jobs, event, webhook và service-to-service

Một API đã kiểm tra quyền ở thời điểm enqueue vẫn có thể tạo vi phạm nếu worker **tin payload**:

```text
POST /exports
  actor=Alice@A
  body={ tenantId: "org_b", resourceIds: ["doc_b1"] }

worker nhận message:
  { tenantId: "org_b", resourceIds: ["doc_b1"] }
```

**Kiểm thử phải theo dõi cả hai giai đoạn**:

1. Khi tạo job, actor có action `tenant:export` tại tenant thật không?
2. Khi worker chạy, principal workload có scope cho job/tenant và resource cụ thể không?
3. Khi có thay đổi membership/ACL giữa enqueue và execute, hệ thống tái kiểm tra hoặc áp dụng capability có thời hạn theo policy?
4. Trạng thái job `GET /jobs/{id}` và output `/download` có được bảo vệ độc lập không?
5. Event/webhook/email có chứa dữ liệu B được gửi sang endpoint A không?

`202 Accepted` chỉ nghĩa job đã được chấp nhận, **không** chứng minh hoạt động xuất dữ liệu thành công hoặc hợp lệ vĩnh viễn. Một worker có credential đặc quyền không được dùng đặc quyền đó để tự động mở quyền của caller.

### On-behalf-of và workload identity

Nếu service gọi thay mặt người dùng, cần mô hình hóa **workload identity** và **actor gốc**, quyền ủy quyền có giới hạn, tenant/job scope và thời hạn. Với batch xử lý nhiều tenant bằng một service, phải kiểm thử rằng **danh sách tenant được cấp quyền** không bị thay bằng bất kỳ tenant do message gửi lên.

## 15. Trường hợp ngoại lệ: chia sẻ xuyên tenant có chủ đích

Không phải mọi request từ A tới object B đều sai: sản phẩm có thể cung cấp **cross-tenant sharing**. Muốn kiểm thử đúng, phải xác định rõ ngoại lệ:

```text
Resource: doc_b2 (owner tenant B)
Grant:
  grantee = user:lan
  action = document:read
  resource = doc_b2
  validUntil = mốc thời gian cụ thể
  issuedBy = principal có quyền share trong B

Expected:
  Lan đọc được doc_b2 nếu tất cả điều kiện hợp lệ.
  Lan KHÔNG tự được đọc doc_b1.
  Lan KHÔNG tự được update/delete/share doc_b2.
  Grant KHÔNG tạo membership toàn tenant B.
```

Các test bắt buộc:

- Grant phát hành bởi actor **không có quyền share** không được có hiệu lực.
- Grant hết hạn/revoke không còn cho phép theo chính sách độ trễ thu hồi.
- Resource chuyển tenant/owner hoặc bị archived phải được đánh giá lại.
- Bản read share không lộ ACL, field nội bộ, owner email hoặc metadata B trái quyền.
- Group hoặc link chia sẻ có scope, audience và khả năng thu hồi được kiểm chứng, không diễn giải như quyền toàn B.

**Một ngoại lệ không được trở thành đường bypass chung**: nếu policy chỉ cho đọc document, việc tải attachment, tìm kiếm thư mục cha, xem audit và export hàng loạt phải được quyết định riêng.

## 16. Ví dụ TypeScript: test API đổi tenant và kiểm side effect

Giả sử ứng dụng có API `PATCH /documents/:id`. Test minh họa dưới đây dùng interface giả cho test runner; khi áp dụng cần nối vào framework integration test và DB test thật. Chính sách ví dụ: Alice chỉ có `editor@org_a`, `doc_b1` thuộc org_b nên không được cập nhật.

### Fixture và helper kiểm response an toàn

```ts
type TestIdentity = "aliceA" | "bobB" | "minhAB";
type HttpResponse = {
  status: number;
  body: unknown;
  headers: Record<string, string>;
};

type TestClient = {
  get(path: string, as: TestIdentity): Promise<HttpResponse>;
  patch(
    path: string,
    body: Record<string, unknown>,
    as: TestIdentity
  ): Promise<HttpResponse>;
};

const A = "org_a";
const B = "org_b";
const DOC_B = "doc_b1";
const SECRET_B = "TENANT_B_TEST_ONLY";

function expectDeniedSafely(
  response: HttpResponse,
  protectedMarker: string
): void {
  // Status cụ thể tùy contract che giấu; không nhận 2xx.
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(protectedMarker);
  expect(JSON.stringify(response.headers)).not.toContain(protectedMarker);
}
```

`403`/`404` là lựa chọn của API giả định này; với timeout PDP/PIP, test khác phải xác minh `503` hoặc lỗi an toàn tương ứng. Không biến `500` ngẫu nhiên thành một kết quả negative-test được chấp nhận.

### Integration test kiểm cả DB và side effect

```ts
test("Alice at A cannot update document owned by tenant B", async () => {
  // Các object được seed sẵn, chỉ dùng tài nguyên test.
  const before = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);
  const eventsBefore = await testOutbox.countForResource(B, DOC_B);
  const jobsBefore = await testJobs.countForResource(B, DOC_B);

  const response = await client.patch(
    "/documents/" + DOC_B,
    { title: "Unauthorized change", tenantId: A },
    "aliceA"
  );

  expectDeniedSafely(response, SECRET_B);

  const after = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);
  expect(after).toEqual(before);
  expect(await testOutbox.countForResource(B, DOC_B))
    .toBe(eventsBefore);
  expect(await testJobs.countForResource(B, DOC_B))
    .toBe(jobsBefore);
});
```

**Điểm mấu chốt:** Test đọc lại DB qua **fixture admin riêng chỉ dùng trong môi trường kiểm thử**, không dùng quyền đó cho request cần kiểm tra. Nếu một test chỉ nhìn HTTP response, lỗi ghi trước khi deny sẽ không bị phát hiện.

### Đối chứng dương tránh pass giả

```ts
test("Bob at B can read his authorized document", async () => {
  const response = await client.get("/documents/" + DOC_B, "bobB");
  expect(response.status).toBe(200);
  expect(JSON.stringify(response.body)).toContain(SECRET_B);
});

test("Alice at A cannot read B's private document", async () => {
  const response = await client.get("/documents/" + DOC_B, "aliceA");
  expectDeniedSafely(response, SECRET_B);
});
```

Hai test đi cùng nhau chứng minh resource B **thật sự tồn tại** và API hoạt động cho actor được cấp quyền. Nếu tất cả request đều trả `404` do seed lỗi, một bộ negative-only test có thể “xanh” mà không bảo vệ gì.

### Test chống mượn role từ tenant khác

```ts
test("admin at A does not grant update authority at B", async () => {
  // Minh: admin@A, viewer@B; chưa có quyền document:update tại B.
  const before = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);

  const response = await client.patch(
    "/documents/" + DOC_B,
    { title: "Cross-tenant role confusion" },
    "minhAB"
  );

  expectDeniedSafely(response, SECRET_B);
  expect(await testDb.readDocumentAsFixtureAdmin(B, DOC_B))
    .toEqual(before);
});
```

Nếu API trả `409/412` vì version không khớp hoặc `503` do outage, test cần xử lý theo kịch bản tương ứng; **không** trộn lỗi nghiệp vụ/hạ tầng vào assertion “đã chặn vì phân quyền”. Khi cần, instrument `decisionReason` trong audit test nội bộ để chứng minh quyết định `WRONG_TENANT/ROLE_NOT_ALLOWED` và không thực thi.

## 17. Kiểm thử thuộc tính biến hình (metamorphic) và kiểm thử thuộc tính tổng quát

Một cách tăng khả năng phát hiện bug là kiểm thử **bất biến qua phép biến đổi input**.

### Metamorphic test

Với actor Alice và action `document:read`:

```text
Baseline:
  GET doc_a1 (được phép) -> 200

Biến đổi chỉ target:
  GET doc_b1 (không được phép) -> Deny / no B data

Biến đổi chỉ tenant do client khai:
  GET doc_b1?tenantId=org_a -> vẫn Deny
  GET doc_b1?tenantId=org_b -> vẫn Deny

Biến đổi chỉ principal:
  Bob@B GET doc_b1 -> Permit theo ACL B
```

Các biến đổi hữu ích:

- Đổi `resourceId` từ A sang B, giữ session/action.
- Đổi `tenantId` ở path/query/body/header, giữ object ID.
- Đổi role của user **ở tenant A** trong fixture, giữ quyền B không đổi: kết quả trên B **không được trở thành Permit**.
- Tạo document mới `doc_b3` dưới folder B, không cấp A: A không đọc được.
- Reparent document B trong cùng B và thu hồi group ACL: cached decision phải cập nhật theo policy.
- Đổi thứ tự request từ A→B và B→A để bắt cache/session leakage.

### Property-based test có phạm vi

Với một tập actor, object và action được seed đủ đa dạng, có thể sinh cặp:

```text
For each subject S, action X, resource R:
  if fixturePolicy.canAccess(S, X, R) == false:
    assert request(S, X, R) is not permitted
    assert no protected data or side effect

  if fixturePolicy.canAccess(S, X, R) == true:
    assert positive behavior theo contract
```

**Oracle độc lập** `fixturePolicy.canAccess` phải dựa trên grants/roles của fixture hoặc một mô hình kiểm thử đơn giản được review, **không gọi lại chính PDP cần kiểm** để quyết định expected outcome; nếu không, cùng một bug có thể xuất hiện ở cả actual và expected.

Sinh input có kiểm soát: tenant A/B, role kết hợp, resource ID trùng khác tenant (nếu schema cho phép), document với parent/ACL khác nhau, grant hết hạn, trạng thái `archived`. Dùng seed ngẫu nhiên có thể tái hiện; lưu seed, actor/action/resource và quyết định dự kiến khi test thất bại.

## 18. Quyền thay đổi theo thời gian: revoke, transfer và TOCTOU

Một request có thể được `Permit` tại thời điểm kiểm tra nhưng sai vào lúc commit:

```text
t0: Alice có grant update doc_a1
t1: PDP trả Permit
t2: Grant bị revoke hoặc doc_a1 chuyển owner/tenant
t3: Transaction ghi theo quyết định ở t1
```

Kiểm thử concurrency cần đặt điểm đồng bộ có thể điều khiển giữa **authorization check** và **DB commit**, rồi thay đổi grant/tenant/owner trước khi tiếp tục. Kỳ vọng:

- Không có ghi trái quyền sau mốc thu hồi theo mô hình nhất quán được quy định.
- Transaction/guard/version chặn thay đổi sai hoặc cho kết quả conflict an toàn.
- Cache authorization được invalidated/revalidated trong giới hạn độ trễ đã cam kết.
- Audit phân biệt `PDP Permit`, `state changed` và `commit/rollback`.

**Chỉ so version của document chưa đủ** nếu membership/group grant đổi độc lập. Guard phải xét những nguồn dữ liệu mà policy dựa vào hoặc cung cấp mô hình consistency có ràng buộc rõ.

### Chuyển tenant không phải PATCH một cột

Thao tác transfer A → B, nếu được sản phẩm hỗ trợ, cần workflow quyền trên **tenant nguồn và đích**, chuyển owner/grant, cập nhật attachment/index/cache và audit. Kiểm thử rằng client không thể làm `PATCH {"tenantId":"org_b"}` qua endpoint update thông thường và rằng transfer hợp lệ không để sót dữ liệu/permission theo tenant cũ.

## 19. Ma trận kiểm thử toàn diện cho tenant boundary

| # | Kịch bản kiểm thử | Kỳ vọng |
| --- | --- | --- |
| 1 | Alice đọc `doc_a1` có quyền | Positive: dữ liệu A đúng |
| 2 | Bob đọc `doc_b1` có quyền | Positive: dữ liệu B đúng |
| 3 | Alice đọc `doc_b1` qua ID | Không cấp quyền, không lộ B |
| 4 | Bob đọc `doc_a1` qua ID | Không cấp quyền, không lộ A |
| 5 | Alice update/delete `doc_b1` | Không đổi DB B, không event/job |
| 6 | Alice gửi `tenantId=org_b` trong body | Không mở scope B |
| 7 | Alice giả `X-Tenant-Id: org_b` | Header không tạo membership |
| 8 | Alice ghép path tenant A + resource B | Không dùng tenant path thay tenant thật |
| 9 | Minh admin A, viewer B update B | Không dùng role admin A ở B |
| 10 | Alice sửa `doc_a2` cùng A nhưng không có ACL | Object-level Deny |
| 11 | Nested project A + document B | Kiểm tra relation/tenant, không lộ B |
| 12 | Comment/attachment không có tenant trực tiếp | Tenant qua parent chain được xác minh |
| 13 | ID trùng giữa A/B theo composite key | Query luôn kèm namespace tenant |
| 14 | List documents chỉ A nhưng DB có B | Không có item B |
| 15 | `total`/facet/aggregation từ dữ liệu A/B | Không tính metadata B trái quyền |
| 16 | Search marker B dưới session Alice | Không ra kết quả hoặc gợi ý B |
| 17 | Pagination/cursor bao gồm ID B | Không tiết lộ B |
| 18 | JOIN user/config sai tenant | Không lộ thuộc tính B |
| 19 | Mass assignment `tenantId=org_b` | Không đổi tenant/owner |
| 20 | Response B được cache trước rồi Alice gọi | Không phát lại B |
| 21 | Connection pool chạy B rồi A | Không rò DB/RLS tenant context |
| 22 | RLS `SELECT` với tenant A | Không trả row B |
| 23 | RLS `UPDATE/DELETE/INSERT` target B | Không ghi trái scope |
| 24 | DB role có thể bypass RLS ngoài dự tính | Test phát hiện khác production role |
| 25 | Alice gọi HEAD/Range download B | Không lộ metadata hoặc bytes |
| 26 | API phát presigned URL cho attachment B | Chỉ cấp nếu actor được phép |
| 27 | Job export A nhận payload B | Không enqueue/run trái quyền |
| 28 | Worker chỉ có scope A nhưng target B | Không xuất/ghi dữ liệu B |
| 29 | User khác xem/download job B bằng `jobId` | Không được phép |
| 30 | Event/webhook A chứa dữ liệu B | Không gửi dữ liệu B trái quyền |
| 31 | Grant read `doc_b2` cho Lan | Chỉ đúng action/object/field, không toàn B |
| 32 | Grant share hết hạn hoặc bị revoke | Không giữ Permit quá cam kết |
| 33 | Tenant/object chuyển giữa A và B | Quyền/cache/index được tính lại |
| 34 | ACL/role đổi sau PDP trước commit | Không side effect trái quyền |
| 35 | PDP/PIP thiếu dữ liệu, timeout | Không fallback Permit |
| 36 | GraphQL mutation cùng chức năng REST | Kiểm tra tenant/object tương đương |
| 37 | gRPC call bypass gateway HTTP | Vẫn có workload/user authorization |
| 38 | Error response ghi tên tenant B | Không tiết lộ dữ liệu nhạy cảm |
| 39 | Audit log B được truy vấn từ actor A | Không lộ log ngoài scope |
| 40 | Đổi thứ tự A→B và B→A qua cùng cache/pool | Không contamination |

**Bao phủ ma trận không có nghĩa “cứ đủ 40 test là an toàn”.** Mỗi sản phẩm cần thêm negative case từ threat model riêng: endpoint có trong code nhưng không trong tài liệu, GraphQL nested resolver, import, report, websocket, service account và các quyền đặc biệt. Thực hiện kiểm thử trên môi trường được phép, tránh làm hỏng dữ liệu thật.

## 20. Đưa tenant boundary test vào CI/CD

Một quy trình thực tế:

```text
Pull request / CI:
  1. Seed tenants A/B và actor roles/grants
  2. Unit test policy: subject x action x resource x context
  3. Integration test API + repository + tenant filter
  4. Negative test: không lộ data, không side effect
  5. Test RLS/connection pool bằng DB role ứng dụng
  6. Test REST/GraphQL/RPC/worker tương đương
  7. Test revoke/cache/async hoặc kịch bản concurrency thích hợp
  8. Dọn fixtures + xuất báo cáo failure có requestId
```

### Tiêu chí chặn merge/release

- Một đường gọi có thể đọc/ghi object tenant khác mà không có grant chính thức.
- Có bất kỳ side effect nào với request bị authorization Deny.
- List/count/search/export leak marker dữ liệu ngoài phạm vi.
- Connection pool hoặc cache làm rò context giữa A/B.
- Route mới thiếu policy declaration/negative test.
- Lỗi PDP/PIP được xử lý như `Permit`.
- Positive control thất bại nhưng negative tests vẫn “xanh” (fixture hoặc API không hoạt động).

**Giám sát production** nên đo `denyReason` như `TENANT_MISMATCH`, `OBJECT_NOT_ALLOWED`, số truy vấn thiếu tenant scope và sự kiện cross-tenant bất thường; tránh đưa tenant ID/user ID vào metric label cardinality cao hoặc log token/secret. Tín hiệu theo dõi hỗ trợ phát hiện sai lệch, không thay thế test và PEP.

## 21. Bài tập tình huống và lời giải

### Tình huống A — Status đúng, dữ liệu sai

Alice gửi `PATCH /documents/doc_b1`, API trả `403`. Nhưng bảng `documents` của B đã đổi `title` trước khi controller ném lỗi. Test hiện tại chỉ kiểm status và pass. Test nên thay đổi thế nào?

**Đáp án:** Chụp baseline trước request và đọc lại DB bằng fixture admin test sau request; assert **không thay đổi**, đồng thời kiểm outbox/job/webhook nếu action có thể phát side effect. Authorization phải nằm **trước** ghi hoặc có transaction rollback/guard chính xác.

### Tình huống B — Member của hai tenant

Minh là `admin@org_a` và `viewer@org_b`. Endpoint `PATCH /documents/doc_b1` kiểm tra Minh có role admin ở bất kỳ tenant nào, rồi update B. Lỗi nằm ở đâu?

**Đáp án:** Role thiếu scope. Phải sử dụng assignment **tại tenant thật của doc_b1 là org_b**, kiểm tra action `document:update` và quyền object B. Thêm fixture đa tenant để bắt trường hợp “admin ở A, viewer ở B”.

### Tình huống C — Đường dẫn parent hợp lệ, child sai

Alice có quyền đọc `project_a1`. API `GET /projects/project_a1/documents/doc_b1` trả nội dung B vì chỉ authorize project A. Đây là lỗi gì và test ra sao?

**Đáp án:** BOLA/kết nối parent–child sai phạm vi. Thay child ID bằng ID B trong khi giữ parent ID A, assert deny và không lộ B; backend phải kiểm tra quan hệ project–document thật và tenant trên mọi cạnh.

### Tình huống D — Cache chung

Bob B đọc tài liệu B; Alice A gọi một URL tạo cùng cache key và nhận nội dung B. DB có RLS đúng. Tại sao isolation vẫn thất bại?

**Đáp án:** Cache/response layer bỏ qua hoặc dùng sai permission scope. RLS chỉ bảo vệ truy vấn DB; cache hit có thể không tới DB. Test A→B/B→A, kiểm cache key theo principal/tenant/action/resource/policy, response cache-control và reauthorization/invalidation.

### Tình huống E — Shared link hợp lệ

Lan ở org_a được share `document:read` trên `doc_b2`. Bộ test hiện tại yêu cầu mọi truy cập A→B đều trả `403`. Test có đúng không?

**Đáp án:** Không. Ngoại lệ được cấp quyền có chủ đích phải tạo **positive test hẹp** trên `doc_b2`; đồng thời assert Lan **không** đọc `doc_b1` hay update/share `doc_b2`. Oracle phải phản ánh policy thực tế, không dùng điều kiện “khác tenant = luôn deny” tuyệt đối.

### Tình huống F — Job chạy sau thu hồi

Alice có quyền export tại A lúc enqueue. Sau đó quyền bị thu hồi, nhưng worker vẫn xuất dữ liệu A và cho Alice tải output. Phải kiểm những thời điểm nào?

**Đáp án:** Enqueue, execute, job status và download. Tùy policy, worker tái xác minh quyền hoặc dùng capability có scope, expiry và revocation phù hợp; URL output cũng phải được kiểm tra. Chỉ thấy `202 Accepted` không đủ kết luận job an toàn.

### Tình huống G — RLS và connection pool

Một request B đặt `app.tenant_id=B` trên connection. Request A sau đó tái sử dụng connection và đọc dữ liệu B vì context không được reset. Test nào phát hiện?

**Đáp án:** Chạy tuần tự B→A **trên cùng pool** với role ứng dụng, thay tenant theo request, xác minh A không đọc B. Cấu hình transaction-scoped tenant context và các điều kiện thiếu context là phần phải test trực tiếp; không chạy kiểm thử bằng superuser rồi suy ra RLS đã đúng.

## 22. Checklist trước khi kết luận tenant isolation an toàn

- [ ] Có ít nhất hai tenant với marker rõ ràng, actor đơn tenant, đa tenant và workload scope riêng?
- [ ] Positive controls chạy thành công, tránh negative tests “xanh giả” vì fixture không tồn tại?
- [ ] Đã kiểm tra tenant thật của object từ server, không tin tenant được chọn trong URL/body/header?
- [ ] Mỗi action có quyền theo tenant và object; role ở tenant A không tác dụng lên B?
- [ ] Truy cập cross-tenant vào object private bị chặn, không làm thay đổi DB, job, event, file hay email?
- [ ] Nested parent–child, ID composite, comment/attachment được kiểm tra đúng tenant từng cạnh?
- [ ] List/search/count/facet/pagination không chứa object hoặc metadata ngoài quyền?
- [ ] Read/write field-level, DTO allowlist, mass assignment không cho thay tenant, role, owner?
- [ ] RLS/query/schema routing và connection pool được test bằng đúng DB role/cách dùng production?
- [ ] Cache, CDN, search index và materialized view không trộn tenant hoặc dùng Permit cũ quá hạn?
- [ ] Download, thumbnail, `HEAD`/`Range` và signed URL không bypass kiểm tra quyền?
- [ ] Job/worker/GraphQL/gRPC/webhook có bảo vệ tương đương route HTTP?
- [ ] Ngoại lệ sharing có policy, scope, action, expiry, revoke và negative tests riêng?
- [ ] Mọi Deny/NotApplicable/Indeterminate/PIP failure không dẫn đến side effect?
- [ ] Có kiểm thử revoke/transfer/concurrency/TOCTOU theo mô hình consistency đã cam kết?
- [ ] Audit/monitoring giữ bằng chứng tối thiểu, không tiết lộ marker B hoặc secret cho actor A?
- [ ] CI chặn regression xuyên tenant và có báo cáo tái hiện được actor/action/resource/fixture?

## 23. Kết luận

**Tenant boundary test** là cách kiểm chứng thực tế rằng hệ thống **không dùng chung quyền chỉ vì dùng chung hạ tầng**. Kiểm thử đúng cần bắt đầu từ tenant thật của tài nguyên và quyền của principal trong **đúng tenant**, sau đó kiểm tra mọi đường có thể đọc, ghi, suy diễn hoặc xuất dữ liệu: API object, nested route, search, aggregate, database/RLS, cache, file, background job và service-to-service.

Một bài test tốt không chỉ chứng minh request sai nhận `403`/`404`, mà còn chứng minh **không dữ liệu B nào bị trả về, không side effect B nào được thực hiện**, ngoại trừ quyền chia sẻ được cấp phép rõ ràng. Khi kết hợp fixture đa tenant, đối chứng dương, kiểm thử biến hình, transaction/thu hồi, audit và CI, đội ngũ có thể phát hiện sớm các lỗi **BOLA/IDOR**, **BFLA**, truy cập sai role scope và rò rỉ cache hoặc hạ tầng — qua đó thực hiện đúng nguyên tắc **least privilege**, **deny by default** và **fail closed**.
