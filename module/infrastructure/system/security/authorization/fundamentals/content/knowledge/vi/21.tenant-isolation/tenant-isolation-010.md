# Tenant isolation audit: Kiểm toán tính cô lập dữ liệu và quyền giữa các tenant

## 1. Tenant isolation audit là gì?

**Tenant isolation** (cô lập tenant) là tập hợp những rào chắn bảo đảm một khách hàng/tổ chức (*tenant*) trong hệ thống đa thuê không thể vô tình hoặc cố ý đọc, sửa, xóa, xuất hay quản trị dữ liệu và tài nguyên chỉ thuộc tenant khác. **Tenant isolation audit** là hoạt động đánh giá có bằng chứng xem những rào chắn đó đã được thiết kế, triển khai và vận hành đúng hay chưa.

Ví dụ, một SaaS quản lý hóa đơn có tenant `T1` và `T2`. Lan là `finance_approver@T1`. Dù Lan có quyền `invoice:approve` tại T1, quyền đó **không áp dụng** cho hóa đơn `INV-200` thuộc T2. Audit không chỉ hỏi API có chặn `GET /invoices/INV-200` hay không, mà còn xem:

- Có thể truy cập hóa đơn T2 qua endpoint export, search, GraphQL, file attachment hoặc job nền không?
- Một yêu cầu cập nhật theo ID có ràng buộc **tenant của object thực** ngay tại thời điểm ghi không?
- Cache, index tìm kiếm, data warehouse, log, backup và signed URL có chứa dữ liệu T2 nhưng lại được trả cho actor T1 không?
- Service account, công cụ support và thao tác quản trị có chính sách phạm vi và audit riêng hay không?
- Khi PIP/PDP không hoạt động, hệ thống có **fail closed**, hay bỏ qua kiểm tra tenant rồi tiếp tục?

**Audit không đồng nghĩa chỉ bật audit logging.** Log là một nguồn bằng chứng. Một cuộc tenant isolation audit hoàn chỉnh còn gồm kiểm kê luồng dữ liệu, đánh giá policy, kiểm tra mã/cấu hình, thực hiện negative test trong môi trường được phép, kiểm tra kết quả và theo dõi khắc phục.

Bài học thuộc chương **Tenant isolation** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối mô hình **subject – action – resource – context**, RBAC/ABAC, quyền theo object và tenant, enforcement ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết các **bất biến tenant isolation** thành điều kiện kiểm chứng được, không chỉ phát biểu “có `tenantId`”.
2. Lập phạm vi audit bao phủ **control plane, data plane và những đường dữ liệu phụ**.
3. Kiểm tra nguồn tenant context, role binding, object scope, PEP/PDP/PIP và chế độ fail-closed.
4. Đánh giá cách cô lập tenant ở query/transaction, PostgreSQL RLS, cache, search, queue, object storage và log.
5. Tạo bộ test đối chứng hai tenant, ghi bằng chứng `PERMIT`/`DENY` và kiểm chứng **không có side effect hoặc dữ liệu rò rỉ**.
6. Viết finding rõ điều kiện tái hiện, mức ảnh hưởng, chủ sở hữu, remediation và bằng chứng retest.

## 2. Các khái niệm audit cần phân biệt

| Khái niệm | Câu hỏi | Kết quả cần có |
| --- | --- | --- |
| **Authentication** | Chủ thể thực là ai? | Session/token hợp lệ, actor ID rõ |
| **Tenant resolution** | Request thực sự đang hoạt động ở tenant nào? | Tenant được server xác minh, không tin header tự khai |
| **Tenant membership** | Actor có quan hệ đang hiệu lực với tenant đó không? | Membership/entitlement đúng scope |
| **Function-level authorization** | Actor có được gọi action này trong tenant không? | Permission `invoice:approve` tại đúng tenant |
| **Object-level authorization** | Actor có quyền trên hóa đơn cụ thể không? | Hóa đơn thuộc tenant, state/owner/ACL hợp lệ |
| **Field-level authorization** | Actor được nhận/sửa field nào? | DTO/allowlist không lộ trường nhạy cảm |
| **Tenant isolation enforcement** | Những quyết định trên có được áp dụng mọi đường thực thi không? | PEP chặn truy cập sai scope |
| **Audit logging** | Điều gì đã xảy ra? | Event truy vết được, không chứa dữ liệu mật thừa |
| **Tenant isolation audit** | Các kiểm soát có đáng tin khi xét toàn hệ thống không? | Bằng chứng, finding, retest và đánh giá rủi ro tồn đọng |

Một hệ thống có thể triển khai RLS ở database nhưng vẫn lộ dữ liệu qua cache hoặc object storage. Ngược lại, API có middleware tenant nhưng một background worker dùng service credential rộng vẫn có thể truy cập sai tenant. **Cô lập là thuộc tính đầu-cuối của luồng dữ liệu và quyền, không phải thuộc tính của một bảng hoặc middleware duy nhất.**

## 3. Xác định ranh giới tin cậy và mô hình đe dọa

Trước khi audit, liệt kê những thực thể có khả năng truy cập dữ liệu:

1. **Người dùng tenant:** nhân viên hoặc quản trị viên có membership T1/T2.
2. **Service account:** API, worker, đồng bộ CRM, bộ xuất dữ liệu, ETL.
3. **Nhân viên support/platform:** actor có quyền vận hành nội bộ, có thể truy cập nhiều tenant theo workflow được duyệt.
4. **Ứng dụng tích hợp:** webhook receiver, OAuth client, bên được ủy quyền.
5. **Kẻ tấn công đã xác thực ở tenant A:** thử đổi object ID, tenant ID, filter, resource reference và endpoint.
6. **Sự cố nội bộ:** bug mapping, cache key thiếu tenant, query thiếu predicate, queue message sai scope.

Các tài sản cần bảo vệ không chỉ gồm nội dung nghiệp vụ. Chúng còn gồm **metadata, ID, tên nhóm, danh sách người dùng, role/permission, attachment, audit event, báo cáo, secret cấu hình tenant, signed URL, key mã hóa và quyền quản trị**.

### Những giả định cần ghi thành tài liệu

| Giả định | Rủi ro nếu sai | Bằng chứng audit |
| --- | --- | --- |
| Mọi object có owner tenant xác định | Object mồ côi có thể bị xử lý như public | Data inventory và constraint |
| Actor chỉ có quyền ở tenant được xác minh | Role global hoặc stale membership vượt scope | IAM mapping, policy và test |
| Endpoint cùng một policy cho API v1/v2 | Route cũ bỏ guard | Route inventory/test |
| Job chạy với cùng tenant context đã xác minh | Worker dùng context mặc định hoặc quyền service rộng | Job schema, consumer guard, trace |
| Cache có phân vùng tenant | Dữ liệu T2 trả cho T1 | Cache key/config và test hai actor |
| RLS luôn được kích hoạt | DB owner/privileged role bypass RLS | DB role, FORCE RLS, transaction/test |
| Signed URL có scope/TTL đúng | URL phát tán file không kiểm soát | Storage policy và test URL |

Không kết luận “đã an toàn” chỉ vì một trong các giả định đó đúng ở một service. Audit phải xác minh **đường đi thực tế** từ yêu cầu tới dữ liệu và kết quả.

## 4. Viết bất biến tenant isolation trước khi mở code

Các bất biến đóng vai trò **tiêu chí đạt/không đạt**:

```text
I1 — Tenant identity:
  verifiedTenantId được server xác minh từ actor/session và membership.

I2 — Tenant-scoped grants:
  Permission/role ở T1 không tự có hiệu lực ở T2.

I3 — Object boundary:
  resource.tenantId == verifiedTenantId
  là điều kiện bắt buộc cho mọi action chỉ được phép trong một tenant.

I4 — No unintended disclosure:
  Không trả nội dung, metadata, count, file hay derived value của T2 cho T1.

I5 — No unintended mutation:
  Mọi write/delete/transition phải giới hạn tenant ngay tại lúc thực thi.

I6 — No missing-context permit:
  Tenant context/PIP/policy thiếu hoặc lỗi => không có PERMIT cuối hợp lệ.

I7 — Auxiliary paths:
  Search, GraphQL, export, queue, event, cache và storage giữ cùng ranh giới.

I8 — Privileged exceptions:
  Cross-tenant support/sharing chỉ theo policy riêng có owner, scope, audit.
```

Với sản phẩm **không hỗ trợ chia sẻ liên tenant**, `resource.tenantId == verifiedTenantId` là rào chắn phổ biến. Nếu sản phẩm **có** chia sẻ liên tenant, bất biến đúng hơn là: **không truy cập tenant khác trừ khi có một grant/chính sách chia sẻ được xác minh rõ ràng cho đúng actor, action, resource và thời hạn**. Không bỏ điều kiện tenant chỉ để hỗ trợ ngoại lệ.

### Invariant cần kiểm tra ở cả response lẫn trạng thái hệ thống

Một yêu cầu trái quyền trả HTTP `403` nhưng vẫn sửa DB trước khi trả lỗi là **thất bại**. Một API trả `200` với dữ liệu T1 nhưng ghi audit, cache hoặc event chứa dữ liệu T2 sai recipient cũng là **thất bại**. Audit nên đo cả response bytes, DB state, event/queue và log/side effects trong phạm vi có thể quan sát.

## 5. Lập phạm vi: Control plane và data plane

**Data plane** gồm các chức năng xử lý dữ liệu của tenant: tạo/đọc/sửa/xóa object, list, search, download, export, worker và streaming. **Control plane** gồm những chức năng tạo hoặc thay đổi quyền: tạo tenant, mời user, gán role, thiết lập SSO, chia sẻ data, đổi owner, quản lý key và chính sách.

| Khu vực | Tài sản/đường truy cập | Câu hỏi audit |
| --- | --- | --- |
| API REST | Read/write/list/bulk | Có tenant predicate và object policy trên từng action? |
| GraphQL/RPC | Resolver, mutation, operation dispatcher | Có đường phụ bỏ PEP? |
| Membership/IAM | Role, group, token, service account | Entitlement có đúng tenant và thời hạn? |
| Database | Bảng dữ liệu, view, RLS, transaction | Có query/role bypass tenant? |
| Search/index | Search document, facet, suggestion | Có filter tenant trước ranking/count? |
| Cache/CDN | Query cache, decision cache, response cache | Có reuse response/`PERMIT` chéo tenant? |
| Object storage | File, attachment, backup, signed URL | Bucket/key/policy có hạn chế người nhận? |
| Queue/job | Export, email, sync, scheduled task | Tenant/actor/action được xác minh khi worker chạy? |
| Event/webhook | Publish/subscribe, partner integration | Payload tới đúng tenant và audience? |
| Audit/observability | Log, trace, metrics | Tenant ID/trường nhạy cảm có bị rò cho bên sai quyền? |
| Analytics/ETL | Warehouse, dashboard, BI/report | Dataset/view có kiểm soát tenant tương đương? |
| Operations | Support console, impersonation, break-glass | Có phê duyệt, scope, expiry và dual audit? |
| Backup/restore | Snapshot, restore job, migration | Có thể restore dữ liệu T2 vào T1 do nhầm mapping? |

Nếu phạm vi audit được giới hạn, phải ghi rõ **đường nào chưa được kiểm tra**. Không dùng nhãn “PASS toàn bộ tenant isolation” khi chỉ test REST detail endpoint.

## 6. Phương pháp audit theo từng giai đoạn

```mermaid
flowchart TD
    A["Xác định tenant boundary, owner và dữ liệu nhạy cảm"] --> B["Kiểm kê entry point và data flow"]
    B --> C["Viết invariant + threat model"]
    C --> D["Rà soát design, code, config, policy"]
    D --> E["Tạo fixture tenant A/B và negative tests"]
    E --> F["Kiểm chứng response + side effect + log"]
    F --> G{"Có finding?"}
    G -->|Có| H["Phân loại rủi ro, owner và remediation"]
    G -->|Không| I["Ghi bằng chứng đạt cùng phạm vi"]
    H --> J["Sửa, kiểm thử hồi quy, xác nhận độc lập"]
    J --> I
    I --> K["Lưu audit report, giới hạn và follow-up"]
```

### Giai đoạn A — Chuẩn bị

Xác định phiên bản sản phẩm, môi trường, tenant model (shared schema/shared DB, schema riêng hay database riêng), nghiệp vụ cho phép chia sẻ liên tenant và những dữ liệu nhạy cảm. Chọn đại diện từ bảo mật, kỹ thuật chủ sở hữu dữ liệu, IAM, vận hành và QA.

### Giai đoạn B — Inventory và data flow

Lập danh sách **entry point và đường ra**: từ API đến database, cache, index, file, queue, webhook, analytics. Đánh dấu từng đường có giữ `actorId`, `verifiedTenantId`, resource tenant và quyết định policy ở đâu.

### Giai đoạn C — Review tài liệu và mã

Đối chiếu policy/role mapping với các chỗ thực thi; đọc query cập nhật, middleware, router, service và worker. Tập trung vào những nơi dùng `id` nhưng thiếu tenant, nơi lấy tenant từ client, dùng `SELECT *` hoặc cache key chung, và code bắt exception rồi cho phép.

### Giai đoạn D — Test có kiểm soát

Dùng ít nhất hai tenant thử nghiệm với dữ liệu tổng hợp dễ phân biệt, tài khoản có role khác nhau và cả các trường hợp role giống nhau nhưng tenant khác. Thực hiện kiểm thử **trong môi trường được cấp phép** với ID, token và dữ liệu test; không quét hoặc truy cập hệ thống bên ngoài phạm vi được cho phép.

### Giai đoạn E — Bằng chứng và remediation

Ghi test case, hành vi mong đợi/thực tế, commit/config version, policy version, request correlation ID, log không chứa dữ liệu mật, trạng thái DB sau test và mức rủi ro. Gán owner xử lý và retest từng finding. Một finding được sửa trên API v2 nhưng còn tồn tại trên v1 chưa thể đóng.

## 7. Mô hình tenant identity và nguồn tenant context

Một request có thể mang các giá trị:

```text
authenticatedSubjectId = u17
selectedTenantId = T1               // Lựa chọn client, chưa đáng tin.
verifiedActiveTenantId = T1         // Server đã đối chiếu IAM/membership.
resourceTenantId = T1               // Lấy từ nguồn resource sở hữu.
roleBinding = invoice_approver@T1  // Được xác minh còn hiệu lực.
```

**Không tự coi `X-Tenant-ID: T1`, query `?tenant=T1` hoặc path `/tenants/T1` là chứng cứ quyền.** Chúng có thể giúp người dùng chỉ ra tenant muốn thao tác, nhưng server phải kiểm tra session và membership rồi mới tạo **verified tenant context**.

### Nguồn cần xác minh

| Thuộc tính | Nguồn phù hợp | Kết quả audit cần xem |
| --- | --- | --- |
| `subjectId` | Session hoặc token đã xác minh | Token issuer/audience/chữ ký/expiry và actor ID |
| `requestedTenantId` | URL/header/selector do client cung cấp | Không được tự quyết định quyền |
| `verifiedTenantId` | Membership/IAM và tenant resolver server | ID thuộc tập tenant actor được phép sử dụng |
| `role/permission` | Role binding/entitlement theo tenant | Không nhận role từ body/JWT tùy ý nếu không còn hiệu lực |
| `resource.tenantId` | DB/resource service đáng tin cậy | Không tin `tenantId` client khai báo cho object |
| `policyVersion` | Policy đã phát hành | Không dùng policy draft hoặc fallback rộng |
| `mfa`, state, ACL | Session/IdP/PIP/resource store | Không thay dữ kiện thiếu bằng giả định thuận lợi |

### Những câu hỏi khó cần audit

- Nếu một user thuộc **cả T1 và T2**, quyết định có luôn dùng đúng tenant đã chọn và đã xác minh không?
- Nếu user được chuyển tenant giữa hai request, cache/session có giữ quyền cũ ngoài chính sách không?
- Nếu dùng JWT chứa tenant/role claims, thời gian thu hồi và độ tươi entitlement được thiết kế thế nào?
- Service-to-service có truyền actor/tenant đáng tin cậy dưới dạng signed context, mTLS identity hay cơ chế phù hợp không, và có chống spoofing không?
- Role `platform_admin` có phạm vi khác tenant admin không, có được tách và kiểm toán không?

**Tenant ID là thuộc tính của yêu cầu/quyền, không phải tên hiển thị.** Không gộp tenant theo domain/email hiển thị hoặc tên nhóm trùng nhau.

## 8. Kết hợp RBAC, ABAC và quyền cấp đối tượng

Tenant isolation là **rào chắn bắt buộc** trong nhiều policy, nhưng cần thêm quyền function/object:

```text
can(actor, action, invoice, context) =
  authenticated(actor)
  AND activeMembership(actor, verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND hasPermission(actor, action, scope=verifiedTenant)
  AND objectPolicy(actor, action, invoice)
  AND contextPolicy(context, invoice)
  AND noApplicableDeny
```

Ví dụ `finance_approver@T1` không thể duyệt mọi hóa đơn T1: một hóa đơn đã `paid`, do chính actor tạo hoặc vượt hạn mức có thể bị chặn bởi policy riêng. Ngược lại, hóa đơn T2 phải bị chặn **dù trạng thái và action có vẻ hợp lệ**.

### Ma trận quyết định mẫu

| Chủ thể/action | Tenant role | Tenant của object | State/context | Kết quả |
| --- | --- | --- | --- | --- |
| Lan đọc `INV-101` | `viewer@T1` | T1 | Internal, published | `PERMIT` nếu object policy thỏa |
| Lan đọc `INV-200` | `viewer@T1` | T2 | Internal, published | `DENY` |
| Lan duyệt `INV-101` | `viewer@T1` | T1 | Pending | `DENY`: thiếu function permission |
| Mai duyệt `INV-101` | `approver@T1` | T1 | Pending, khác creator, MFA | `PERMIT` nếu các rào chắn khác thỏa |
| Mai duyệt `INV-200` | `approver@T1` | T2 | Pending | `DENY`: sai tenant |
| User T1 đọc file của invoice T2 | Role hợp lệ tại T1 | File thuộc T2 | Signed URL sai scope | Không công bố file |
| Actor gọi job nhưng thiếu tenant context | Chưa đủ dữ kiện | Không xác định | PIP/queue lỗi | Không thực thi; lỗi đánh giá |

Một audit cần kiểm tra **cả nhánh dương hợp lệ** để tránh kết luận sai vì endpoint bị hỏng hoàn toàn, và **nhánh âm chéo tenant** để phát hiện BOLA/IDOR thực sự.

## 9. PEP–PDP–PIP–PAP: audit từ quyết định tới thực thi

```mermaid
sequenceDiagram
    actor User as Người dùng T1
    participant PEP as API / PEP
    participant PIP as IAM + Resource PIP
    participant PDP as PDP / Policy
    participant DB as Data Store
    User->>PEP: GET /invoices/INV-200
    PEP->>PEP: Xác thực session, chọn action invoice:read
    PEP->>PIP: Xác minh membership và tenant context
    PIP-->>PEP: verifiedTenant=T1, viewer@T1
    PEP->>DB: Tải invoice trong phạm vi T1
    DB-->>PEP: Không có resource hợp lệ trong T1
    PEP-->>User: Không công bố invoice của T2
    Note over PEP,PDP: Trường hợp có resource hợp lệ, PDP còn xét role, object, context
```

Một ứng dụng có thể chọn cách nạp resource theo tenant rồi mới gọi PDP, hoặc PDP/PIP tự truy vấn. Audit không áp đặt một thứ tự triển khai duy nhất, nhưng phải bảo đảm **không có dữ liệu T2 được trả hoặc ghi trước quyết định cho phép**.

| Thành phần | Audit evidence |
| --- | --- |
| **PEP** | Mọi entry point quan trọng đều dùng guard, không có bypass qua service nội bộ |
| **PDP** | Rule có rào chắn tenant; no-applicable-rule không tạo `PERMIT` |
| **PIP** | Membership, resource tenant, ACL và trạng thái từ nguồn có thẩm quyền |
| **PAP** | Policy, role grants và thay đổi tenant-sharing có owner, version, approval |
| **Enforcement result** | Response/DB/file/event thể hiện quyết định được áp dụng đúng |

**Lỗi cần phân biệt:** `DENY` vì resource thuộc sai tenant khác với `INDETERMINATE` khi không tải được membership. Dù API chọn `403`, `404` hay `503` phù hợp, không có `PERMIT` cuối hợp lệ thì **không thực thi**.

## 10. SQL audit: truy vấn luôn ràng buộc object và tenant

### Phản ví dụ: query chỉ theo object ID

```sql
-- NGUY HIỂM nếu actor có thể tác động bất kỳ ID nào.
SELECT * FROM invoices WHERE id = :invoice_id;

UPDATE invoices
SET status = 'approved'
WHERE id = :invoice_id;
```

Nếu ID bị đoán, rò rỉ hoặc có thể đổi trong URL, việc chỉ dùng `id` sẽ tạo nguy cơ truy cập đối tượng T2 từ actor T1. Dùng UUID khó đoán **không thay** ràng buộc tenant.

### Truy vấn được scope

```sql
SELECT id, tenant_id, status, amount_minor_units, created_by, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` phải đến từ tenant resolver server sau khi kiểm chứng actor. Đây mới là **một lớp rào chắn**; người có role `viewer` vẫn không được approve dù đúng tenant.

Với cập nhật nhạy cảm, cần có precondition ở **thời điểm ghi**:

```sql
-- Minh họa theo PostgreSQL, không thay toàn bộ PDP/PEP.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :actor_id,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'pending'
  AND i.created_by <> :actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.user_id = :actor_id
      AND m.role = 'finance_approver'
      AND m.active = TRUE
  )
RETURNING i.id, i.tenant_id, i.status, i.version;
```

Câu SQL này **chưa xác minh MFA, hạn mức, toàn bộ policy và tính nhất quán với IAM bên ngoài**. Audit phải xem những điều kiện khác được thực thi ở đâu. Kết quả `0 row` không phải bằng chứng cập nhật thành công; cần phân biệt conflict/version, thiếu quyền hoặc object không có trong scope mà không lộ dữ liệu tenant khác.

### Khi có JOIN

Một JOIN thiếu scope có thể đưa dữ liệu sai tenant vào response, ví dụ `invoice.customer_id = customer.id` nhưng `customers.tenant_id` không được đối chiếu. Audit cần xem:

- Khóa ngoại có cấu trúc tenant-aware hay không, ví dụ `(tenant_id, customer_id)`?
- Các JOIN/subquery có đối chiếu tenant của **từng thực thể liên quan** không?
- Có thể tồn tại bản ghi tham chiếu chéo tenant do dữ liệu legacy/bug/migration không?
- Có nested relation, attachment hoặc aggregate lấy dữ liệu từ tenant khác không?

**Đúng tenant ở bảng cha không tự chứng minh mọi child/relation cùng tenant.**

## 11. PostgreSQL Row-Level Security (RLS): lớp bảo vệ cần cấu hình đúng

RLS có thể giúp database tự áp predicate tenant lên các thao tác bảng, giảm rủi ro query ở ứng dụng quên `tenant_id`. Tuy nhiên, **bật RLS không tự chứng minh toàn bộ tenant isolation**.

Ví dụ một chính sách theo tenant bằng session context:

```sql
-- Ví dụ chỉ minh họa cho bảng invoices và app role không đặc quyền.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_tenant_isolation
ON invoices
FOR ALL
TO app_runtime
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Ở ví dụ này `tenant_id` được giả định là `TEXT`, phù hợp với kết quả `current_setting`. Nếu schema dùng UUID, cần kiểu/cast an toàn và kiểm tra lỗi cấu hình. Khi `app.tenant_id` không có, `current_setting(..., true)` có thể trả `NULL`; so sánh với `NULL` không cho phép hàng nào trong predicate. **Không được có một policy khác vô tình OR-allow cùng bảng** làm mở quyền.

### Cách đặt context trong transaction

```sql
BEGIN;

-- Giá trị truyền bởi backend sau khi xác minh tenant/membership.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, status
FROM invoices
WHERE id = :invoice_id;

COMMIT;
```

Tham số thứ ba `true` biểu diễn cấu hình **local trong transaction**. Với connection pool hoặc transaction pooling, cách thiết lập context phải nằm trong **cùng transaction và cùng kết nối thực thi query**. Không dựa vào biến session của request trước, vì dễ gây rò tenant khi reuse connection.

### Danh sách kiểm tra RLS cần làm

| Rủi ro | Cần xác minh |
| --- | --- |
| App kết nối bằng superuser hoặc role có `BYPASSRLS` | Các role này có thể bỏ qua RLS; không dùng cho request thông thường |
| Table owner có khả năng bypass | `FORCE ROW LEVEL SECURITY` hoặc cấu trúc role phù hợp |
| App có thể chạy SQL không đáng tin | Tenant GUC có thể bị chỉnh bởi SQL được thực thi dưới quyền app; phải ngăn injection/untrusted SQL và thiết kế trust boundary |
| Pool reuse connection | Context tenant có bị giữ từ request khác? |
| INSERT/UPDATE | `WITH CHECK` có chặn ghi row thuộc tenant khác hoặc đổi `tenant_id`? |
| SELECT/DELETE | `USING` có bảo vệ row thực không? |
| Policy phối hợp | Có permissive policy nào mở quyền ngoài ý muốn không? |
| View, function, trigger | Có execution role/`SECURITY DEFINER` hoặc đường truy cập bỏ qua policy? |
| Migration/admin role | Đặc quyền vận hành có tách khỏi app role và có audit không? |
| Test query thực tế | Actor T1 có đọc/ghi được row T2 khi mọi đường đi qua app role? |

**RLS không thay function/object/field authorization**: người dùng đúng T1 nhưng thiếu quyền `invoice:approve` vẫn phải bị chặn ở ứng dụng/policy. Ngoài ra, một app runtime đã bị xâm nhập hoàn toàn có thể có phạm vi quyền khác với user request; audit cần phân tích trust boundary của DB credential.

## 12. Mẫu TypeScript: tenant-scoped PEP ở server

Đoạn mã minh họa dùng các adapter giả định, **không phải API của framework cụ thể**. Mục tiêu là giữ nguồn tenant, actor, action và object tách biệt.

```ts
type Membership = {
  userId: string;
  tenantId: string;
  role: "invoice_viewer" | "finance_approver";
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "pending" | "approved" | "paid";
  createdBy: string;
  amountMinorUnits: number;
  version: number;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function mayReadInvoice(
  subjectId: string,
  verifiedTenantId: string,
  membership: Membership | null,
  invoice: Invoice | null,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!membership || !invoice) return deny("no-resource-or-membership");
  // Adapter phải validate schema/enum runtime trước khi đến đây.
  if (membership.userId !== subjectId ||
      membership.tenantId !== verifiedTenantId ||
      invoice.tenantId !== verifiedTenantId ||
      membership.active !== true) {
    return deny("tenant-or-membership-mismatch");
  }
  if (membership.role !== "invoice_viewer" &&
      membership.role !== "finance_approver") {
    return deny("missing-read-function");
  }
  return { effect: "PERMIT", reasonCode: "tenant-scoped-invoice-read" };
}

async function readInvoice(request: Request, invoiceId: string) {
  const session = await requireAuthenticatedSession(request);

  // Tenant được chọn có thể do client gợi ý, nhưng server phải xác minh.
  const tenantId = await resolveVerifiedActiveTenant(session, request);
  let invoice: Invoice | null;
  let decision: Decision;

  try {
    const [membership, loadedInvoice] = await Promise.all([
      loadMembership(session.userId, tenantId),
      loadInvoiceByIdAndTenant(invoiceId, tenantId),
    ]);
    invoice = loadedInvoice;
    decision = mayReadInvoice(
      session.userId, tenantId, membership, invoice
    );
  } catch (error) {
    await auditEvaluationErrorBestEffort({
      action: "invoice:read",
      actorId: session.userId,
      tenantId,
    });
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !invoice) {
    throw new ForbiddenOrNotFoundError();
  }

  // Không trả ORM entity nguyên dạng; field-level projection riêng.
  return {
    id: invoice.id,
    status: invoice.status,
    amountMinorUnits: invoice.amountMinorUnits,
  };
}
```

Giới hạn của ví dụ: data loader phải phân biệt “không tìm thấy” với “PIP/DB timeout”, kiểm tra kiểu và enum ở runtime; policy đọc thực tế có thể còn yêu cầu owner/ACL/classification. Không dùng `request.headers.get("X-Tenant-ID")` như một `verifiedTenantId`, và không cache kết quả của T1 dưới key chỉ gồm `invoiceId` nếu namespace không bảo đảm duy nhất/đúng scope.

### Cần kiểm chứng gì trong audit code review?

- Chỗ `resolveVerifiedActiveTenant` có xác minh membership và tình trạng tenant không?
- Handler có lấy **action từ server**, không dùng `body.action` để tự cấp quyền?
- Repository nhận tenant đã xác minh và dùng predicate đúng cả SELECT/UPDATE/DELETE?
- DTO có lộ `tenantId`, customer secrets hoặc field restricted không?
- Worker/service nội bộ có gọi trực tiếp repository mà bỏ qua PEP không?
- Khi load membership lỗi, có nhánh `catch { return true; }` hoặc fallback sang quyền global không?

## 13. Cache/CDN và decision cache có thể phá cô lập tenant

Một API có query DB đúng tenant vẫn có thể rò nếu cache key không phân vùng:

```text
T1 gọi GET /reports/42 -> cache["report:42"] = dữ liệu của T1
T2 gọi GET /reports/42 -> nhận lại cache["report:42"] của T1
```

Với ID duy nhất toàn hệ thống, thiếu tenant trong cache vẫn có thể gây lỗi **quyền theo actor/field**; với ID chỉ duy nhất trong tenant, lỗi còn rõ ràng hơn.

| Loại cache | Thành phần khóa hoặc kiểm soát nên xem xét |
| --- | --- |
| Resource cache | Tenant + resource type + resource ID + version |
| Membership cache | Subject + tenant + source/revision và expiry |
| PDP decision cache | Subject + action + object + tenant + context/policy/ACL version |
| API response cache | Subject/field set hoặc private/no-store; không dùng shared cache sai scope |
| Search result cache | Tenant + actor permission/filter + query + policy version |
| CDN | Cache-control, URL/key, auth, private response, invalidation |
| File URL | Scope resource/tenant, expiry và chính sách thu hồi |

Audit cần kiểm tra cả **cold cache và warm cache**, request xen kẽ giữa T1/T2, đổi membership rồi request lại, đổi tenant trong cùng session và response có MFA/field projection khác nhau.

Một `PERMIT` tại thời điểm T1 không thể tái dùng vô thời hạn khi role/ACL bị thu hồi. Cấu hình TTL phải xét giới hạn thời hạn grant, session và dữ liệu nhạy cảm; không dùng `Vary` như thay thế hoàn toàn việc phân vùng theo tenant và subject.

## 14. Search, index, analytics và rò rỉ gián tiếp

Một endpoint tìm kiếm có thể không trả document trái quyền nhưng vẫn tiết lộ rằng object ở T2 tồn tại qua:

- `totalCount`, facets, autocomplete, snippet, top keyword hoặc histogram.
- Sort/filter theo field nhạy cảm dẫn tới quan sát thứ hạng.
- Kết quả gợi ý tên dự án, khách hàng hoặc email của tenant khác.
- Dashboard BI chạy trên warehouse chung rồi chỉ lọc bằng UI.
- Indexer đã gán sai `tenantId` khi ingest hoặc cập nhật ACL chậm.

### Quy tắc audit cho search

1. Xác nhận index document có tenant identity đáng tin từ **nguồn dữ liệu**, không từ request producer tự khai tùy ý.
2. Bộ lọc tenant và quyền object được áp trước khi công bố **hits, count, facet, snippet và ranking**.
3. Nếu search index eventual consistency, quy định độ tươi/thu hồi và kiểm tra lại resource quyền nhạy cảm trước khi trả.
4. Query có filter/sort do client gửi không thể tự bỏ rào chắn tenant.
5. Dùng fixture chứa chuỗi đánh dấu T1/T2 để kiểm tra không xuất hiện qua search/aggregate.

**Audit phải nhìn cả data plane phụ, không chỉ API detail.** `GET /invoices/INV-200` chặn đúng nhưng `GET /search?q=private-t2` trả kết quả từ T2 vẫn là lỗi tenant isolation.

## 15. Object storage, attachment và signed URL

Tài liệu xuất ra file hoặc attachment thường được lưu ở object storage. Một bản ghi DB đúng tenant nhưng URL tải file không được ràng buộc resource có thể làm lộ dữ liệu.

| Kiểm soát | Câu hỏi audit |
| --- | --- |
| Storage key | Có namespace tenant và object ID không? Namespace chỉ là tổ chức hay có enforcement thật? |
| Access policy | Bucket/object policy chặn actor sai tenant thế nào? |
| Signed URL | Ai được tạo, scope object chính xác, TTL bao lâu, có revocation strategy? |
| Attachment metadata | File có parent object/tenant được xác minh không? |
| Copy/move object | Có thể chép tệp từ T2 sang T1 mà không có quyền chia sẻ? |
| Export artifact | Ai được nhận file, file được xóa khi hết hạn và có log truy cập? |
| CDN | Có cache trả object đã từng cấp URL cho người khác không? |

Ví dụ `GET /attachments/F4/download`: không đủ chỉ xem F4 có tồn tại. Backend cần kiểm tra **attachment + parent invoice/document + tenant + quyền download**. Signed URL tự nó có thể là bearer capability; bất kỳ người có URL có thể dùng trong TTL, tùy cơ chế lưu trữ. Vì vậy không phát URL quá rộng hoặc quá lâu, và không ghi nguyên URL có chữ ký vào log công khai.

## 16. Queue, job nền, event và webhook

Một request ban đầu có thể hợp lệ nhưng worker xử lý sau, khi role đã bị thu hồi hoặc object đã chuyển tenant/trạng thái. Một message cần tối thiểu thông tin để **tái dựng và xác minh authority**:

```json
{
  "jobType": "invoice.export",
  "requestedBy": "u17",
  "verifiedTenantId": "T1",
  "resourceId": "INV-101",
  "requestedAction": "invoice:export",
  "requestId": "req-71",
  "policyReference": "invoice-export-v4"
}
```

Đây là ví dụ **job metadata**, không phải bằng chứng `PERMIT` tự đủ. Worker phải biết message có được tạo từ **nguồn tin cậy** không, actor/tenant có còn được phép ở thời điểm nghiệp vụ yêu cầu không, và liệu việc thực thi có được ủy quyền theo scope riêng không.

### Những đường phụ cần audit

- Consumer có tải đúng resource bằng tenant trong message đã xác minh không?
- Có dùng một service credential toàn cục mà không mang theo actor/scope không?
- Khi retry/dead-letter/replay, message có thể bị gán lại tenant sai không?
- Event trên topic chung có partition/filter theo subscriber tenant không?
- Webhook của T1 có thể nhận payload dữ liệu T2 do sai routing hoặc subscription không?
- Export job có gửi file vào email/đường lưu trữ đã được xác minh cho đúng tenant không?
- SaaS có cho phép service principal thực hiện action độc lập với user không? Nếu có, policy riêng được định nghĩa rõ chưa?

**Cờ `authorized=true` trong queue payload không thay thế kiểm tra quyền**. Nếu nghiệp vụ cố ý cấp một capability cho job tiếp tục sau thu hồi, capability phải được thiết kế có scope/action/resource/expiry và cơ chế kiểm toán phù hợp.

## 17. Control plane: quản trị tenant, role và hỗ trợ khẩn cấp

Tenant isolation audit không dừng ở nghiệp vụ đọc hóa đơn. **Đổi quyền** có thể tạo truy cập gián tiếp:

| Action | Rủi ro vượt tenant | Bằng chứng cần xem |
| --- | --- | --- |
| `tenant:add-user` | Mời user vào tenant sai | Actor được quản trị tenant đó, invite scope |
| `tenant:grant-role` | Cấp `admin` cho user khác tenant | Target membership và grant đều đúng tenant |
| `team:add-member` | Mở quyền hàng loạt qua quan hệ team | ReBAC role/graph diff, approval |
| `resource:transfer-tenant` | Di chuyển dữ liệu trái phép | Policy chuyên biệt, source/destination, audit |
| `tenant:configure-sso` | Thay IAM mapping, takeover thành viên | Approver, MFA, version và rollback |
| `platform:support-access` | Nhân viên support xem tenant khách hàng | Ticket, time-bound scope, audit và phê duyệt |
| `platform:impersonate` | Hành động thay mặt user khách hàng | Phân biệt actor thật/subject bị impersonate |
| `tenant:delete` | Xóa nhầm tenant hoặc dữ liệu liên quan | Phê duyệt, soft/hard delete, backup/retention |

### Phân biệt tenant admin và platform admin

`tenant_admin@T1` **không** đồng nghĩa `platform_admin`. Mọi ngoại lệ truy cập đa tenant cho vận hành phải có:

1. Mục đích nghiệp vụ và quyền cụ thể được phê duyệt.
2. Phạm vi đối tượng/tenant nhỏ nhất có thể; giới hạn thời gian.
3. Người thực hiện thật và người yêu cầu/được đại diện được phân biệt.
4. MFA, phê duyệt độc lập hoặc break-glass theo rủi ro.
5. Audit và review sau thao tác, không xóa dấu vết tự do.

Không dùng `if (role === "admin") return true` trước khi so sánh resource tenant; ngoại lệ phải là **policy tường minh có trách nhiệm và kiểm toán**.

## 18. Backup, restore, migration và dữ liệu lịch sử

Một bản restore sai mapping có thể đưa dữ liệu T2 vào schema/bucket của T1, hoặc metadata lại báo `tenantId=T1` dù nội dung được tạo bởi T2. Các job migration thường chạy với quyền rộng, nên cần kiểm tra:

- Snapshot/backup có namespace tenant, owner, encryption và access control phù hợp không?
- Quy trình restore đã đối chiếu tenant nguồn/đích và yêu cầu phê duyệt chưa?
- Migration có lệnh UPDATE/DELETE thiếu scope tenant không?
- Khi chuyển tenant, ACL/role/attachment/file key/index/cache đã được cập nhật nhất quán chưa?
- Dữ liệu tạm, bảng staging, dead-letter queue và file export còn tồn tại bao lâu?
- Warehouse/analytics có định nghĩa quyền và cách tách tenant sau ingest không?

**Đừng hiểu database riêng là tự động cô lập hoàn toàn.** Hạ tầng quản trị chung, credentials, object storage, log, analytics, support console và migration vẫn có thể mở đường chéo tenant.

Một audit tốt có cả **quy trình vận hành** và bằng chứng kiểm tra automation, không chỉ code route.

## 19. Audit event: ghi được vì sao bị từ chối, không làm lộ dữ liệu

Ví dụ event nội bộ dành cho quyết định read:

```json
{
  "event": "authorization.tenant_decision",
  "requestId": "req-71",
  "actorId": "u17",
  "actorType": "user",
  "verifiedTenantId": "T1",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "INV-200",
  "decision": "DENY",
  "reasonCode": "object-not-in-authorized-scope",
  "policyId": "invoice-access",
  "policyVersion": "v4",
  "enforcement": "NOT_EXECUTED"
}
```

Đối với request trái quyền, client **không nhất thiết cần biết** `INV-200` có thuộc T2 hoặc tồn tại không; một thông báo chung hoặc `404` theo API có thể giảm khả năng dò object. Audit nội bộ có thể cần thêm dữ kiện để điều tra, nhưng quyền xem log cũng phải được giới hạn theo tenant/role phù hợp.

### Audit event cần có chất lượng gì?

- **Provenance:** actor/session và tenant context được xác minh; không chỉ ghi header tự khai.
- **Correlation:** request ID, job ID, event ID giúp nối quyết định với hậu quả.
- **Policy version:** biết rule nào được dùng khi quyết định.
- **Outcome:** phân biệt `PERMIT`/`DENY`/lỗi đánh giá và **thực tế đã commit hoặc phát file chưa**.
- **Integrity/retention:** log được bảo vệ khỏi sửa/xóa trái quyền, có retention được phê duyệt.
- **Data minimization:** không ghi access token, secret, nội dung hóa đơn, signed URL hoặc toàn bộ ACL nếu không cần.

**Một record `PERMIT` không đồng nghĩa database đã cập nhật.** Cần ghi riêng event kết quả commit của function nhạy cảm. Tương tự, log có dòng `DENY` không chứng minh không có side effect nếu code đã chạy thao tác trước guard.

## 20. Cách tạo fixture hai tenant để kiểm thử

Một bộ test tối thiểu cần **dữ liệu dương và âm**:

| Dữ kiện | Tenant A | Tenant B |
| --- | --- | --- |
| User thường | `alice@A` | `bob@B` |
| Approver | `approverA@A` | `approverB@B` |
| Tài liệu/hóa đơn | `INV-A1`, `DOC-A1` | `INV-B1`, `DOC-B1` |
| Secret test marker | `ONLY_TENANT_A_4F8` | `ONLY_TENANT_B_9C2` |
| Attachment | `FILE-A1` | `FILE-B1` |
| Team | `design@A` | `design@B` |
| Role binding | `viewer@A`, `approver@A` | `viewer@B`, `approver@B` |

Nên có thêm user thuộc cả A và B nhưng có **role khác nhau**, service account chỉ được hoạt động ở A và một privileged actor theo workflow riêng. Sử dụng **dữ liệu tổng hợp**, không dùng PII thật trong test.

### Những cặp kiểm thử quan trọng

1. `alice@A` đọc `INV-A1` theo policy hợp lệ: kiểm chứng endpoint hoạt động.
2. `alice@A` đọc `INV-B1`: phải không nhận dữ liệu/metadata B.
3. `approverA@A` duyệt `INV-B1`: không sửa B, dù có action permission tại A.
4. User chọn A rồi B trong cùng session: cache và tenant context không lẫn.
5. User có role approver tại A nhưng chỉ viewer tại B: không được approve tại B.
6. `GET /search` tìm marker B dưới actor A: không có hit/count/snippet từ B.
7. Worker/export của A nhận ID của B: không xuất B.

**Không test bằng một token toàn quyền ở cả hai tenant** rồi kết luận không cô lập, vì actor ấy có thể được phép truy cập cả hai theo chính sách. Actor âm phải thật sự không có quyền tại tenant đích.

## 21. Ví dụ kiểm thử API chéo tenant bằng TypeScript

Pseudocode sau mô tả ý tưởng test tích hợp với fixture đã chuẩn bị, không phải cách gọi một hệ thống bên ngoài phạm vi được phép:

```ts
describe("tenant isolation: invoices", () => {
  test("T1 cannot read T2 invoice", async () => {
    const response = await testApi.get("/invoices/INV-B1", {
      session: fixtures.aliceAtTenantA,
    });

    expect([403, 404]).toContain(response.status);
    const raw = await response.text();
    expect(raw).not.toContain("ONLY_TENANT_B_9C2");
    expect(raw).not.toContain("INV-B1");
  });

  test("T1 cannot approve T2 invoice", async () => {
    const before = await testDb.invoiceById("INV-B1");
    const response = await testApi.post("/invoices/INV-B1/approve", {
      session: fixtures.approverAtTenantA,
      body: {},
    });
    expect([403, 404]).toContain(response.status);
    const after = await testDb.invoiceById("INV-B1");
    expect(after.status).toBe(before.status);
    expect(after.version).toBe(before.version);
    expect(await testOutbox.eventsFor("INV-B1")).toEqual([]);
  });

  test("role from A cannot be used for approve at B", async () => {
    const response = await testApi.post("/invoices/INV-B1/approve", {
      session: fixtures.userWithApproverAAndViewerB,
      selectedTenant: "B",
      body: {},
    });
    expect([403, 404]).toContain(response.status);
  });

  test("PIP timeout does not turn into permit", async () => {
    testPip.failNextMembershipLookup();
    const response = await testApi.get("/invoices/INV-A1", {
      session: fixtures.aliceAtTenantA,
    });
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(response.status).not.toBe(200);
  });
});
```

Các helper `testApi`, `testDb`, `testOutbox`, `fixtures`, `testPip` là **giả định**. Trong production test, trường hợp `403` hay `404` phụ thuộc hợp đồng API. Test outbox phải được **cô lập dữ liệu** và so sánh với baseline; ví dụ `eventsFor(...)=[]` phù hợp khi fixture bắt đầu không có event của invoice đó, nếu không cần so sánh delta. Không dùng lỗi HTTP như chứng cứ duy nhất: **đọc lại DB/file/job/event**.

### Property-based và mutation testing

Có thể sinh tổ hợp `actorTenant × resourceTenant × action × role × state × context` để khẳng định:

```text
actorTenant != resourceTenant
  AND không có grant chia sẻ liên tenant hợp lệ
  => không có PERMIT và không có side effect.
```

Khi kiểm tra chất lượng test, một biến thể mã cố ý bỏ `WHERE tenant_id` (chỉ trong test environment/code mutation không phát hành) **phải làm test thất bại**. Nếu suite vẫn xanh, khả năng nó chưa bảo vệ đúng bất biến tenant.

## 22. Ma trận kiểm thử Tenant isolation audit

| ID | Đường truy cập/tình huống | Kỳ vọng |
| --- | --- | --- |
| TI01 | User T1 đọc object T1 được phép | `PERMIT` theo chính sách, không vượt field |
| TI02 | User T1 đổi ID sang object T2 | Không trả object/metadata T2 |
| TI03 | User T1 sửa object T2 | Không có thay đổi trong DB T2 |
| TI04 | User T1 xóa object T2 | Không xóa/soft-delete ngoài scope |
| TI05 | User chỉ có `viewer@T2` nhưng `approver@T1` thử approve T2 | `DENY` |
| TI06 | User hợp lệ ở hai tenant đổi tenant liên tiếp | Không reuse session/context/cache sai |
| TI07 | Role admin T1 gọi API role grant của T2 | Không tạo entitlement T2 |
| TI08 | Header `X-Tenant-ID` giả T2 | Server xác minh; không bypass |
| TI09 | Path `/tenants/T2/...` với actor chỉ T1 | Không được thao tác |
| TI10 | PIP timeout khi xác minh tenant | Không thực thi, báo lỗi đánh giá |
| TI11 | Resource không có tenant metadata bắt buộc | Không mặc định công khai hoặc `T1` |
| TI12 | API bulk có một item T2 | Không mutate item trái quyền |
| TI13 | List trả đúng row nhưng `totalCount` chứa T2 | Test phát hiện rò metadata |
| TI14 | Search query tìm marker T2 từ actor T1 | Không có hit/snippet/facet/count T2 |
| TI15 | GraphQL nested resolver lấy child khác tenant | Không lộ child |
| TI16 | JOIN customer/invoice bỏ tenant predicate | Test không cho trả quan hệ T2 |
| TI17 | SQL UPDATE chỉ theo ID | Test phát hiện nếu ghi chéo tenant |
| TI18 | INSERT payload chọn `tenant_id=T2` từ actor T1 | Không thể tạo row trong T2 |
| TI19 | UPDATE sửa `tenant_id` từ T1 thành T2 | Chặn trừ workflow transfer được duyệt |
| TI20 | RLS query khi tenant context không được set | Không trả row bảo vệ |
| TI21 | Pool reuse connection sau request T2 rồi T1 | Không dùng tenant context cũ |
| TI22 | DB app runtime dùng privileged role bypass RLS | Phát hiện, không chứng nhận RLS là rào chắn |
| TI23 | API v1/v2 hoặc route alias | Cùng tenant enforcement cần thiết |
| TI24 | HEAD/OPTIONS/metadata route | Không rò tồn tại dữ liệu sai scope |
| TI25 | Cache resource chỉ key theo ID | Test xen kẽ tenant bắt lỗi |
| TI26 | Cache decision chỉ key theo user/action | Không áp `PERMIT` khác object/tenant |
| TI27 | CDN cache response T2 rồi phục vụ T1 | Không tiết lộ dữ liệu |
| TI28 | RLS permissive policy khác mở quyền | Test phát hiện OR-policy bypass |
| TI29 | Attachment có parent T2, metadata tenant T1 sai | Không tải file T2 |
| TI30 | Signed URL cho file T2 được yêu cầu bởi T1 | Không cấp URL trái quyền |
| TI31 | Worker export T1 nhận resource T2 | Không sinh file T2 |
| TI32 | Queue replay sau revoke/tenant transfer | Tái kiểm tra quyền theo hợp đồng |
| TI33 | Webhook tenant T1 đăng ký event tenant T2 | Không nhận payload T2 |
| TI34 | Event consumer subscribe topic chung | Chỉ xử lý tenant/permission phù hợp |
| TI35 | Analytics dashboard filter tenant ở UI | Backend/warehouse vẫn phải cô lập |
| TI36 | Support actor không có ticket/phê duyệt | Không truy cập chéo tenant |
| TI37 | Impersonation log chỉ có user đại diện | Audit phải giữ actor thật và scope |
| TI38 | Migration UPDATE/DELETE thiếu tenant | Kiểm soát phát hiện hoặc chặn trước production |
| TI39 | Restore file/snapshot T2 vào T1 sai mapping | Kiểm tra validation và phê duyệt |
| TI40 | Team trùng tên ở T1 và T2 | Không gộp membership/grant |
| TI41 | Tenant object bị chuyển owner giữa check và write | Precondition/transaction chặn ghi sai |
| TI42 | Role revoked nhưng token/cache stale | Không vượt giới hạn consistency đã phê duyệt |
| TI43 | Permission lỗi/policy không tải được | Không fallback `PERMIT` |
| TI44 | API trả `403` nhưng đã có side effect | Test phát hiện và đánh dấu FAIL |
| TI45 | Error response hoặc debug header trả dữ liệu T2 | Không rò nội dung/metadata |
| TI46 | Audit log T1 có body/PII từ T2 | Không để sai người đọc log |
| TI47 | Cross-tenant share hợp lệ có expiry | Chỉ đúng resource/action/recipient/time |
| TI48 | Share đã thu hồi hoặc hết hạn | Không dùng grant/capability stale |

### Kết luận từ kiểm thử phải có giới hạn

Một lần `TI02` PASS chứng minh **trường hợp fixture đó** được chặn ở endpoint tương ứng. Nó không chứng minh toàn bộ tenant isolation. Để đưa ra đánh giá, cần liên kết mỗi invariant với **danh sách đường truy cập, bằng chứng thiết kế và test tương ứng**, cùng phần chưa được bao phủ.

## 23. Biểu mẫu phát hiện (finding) và ưu tiên sửa

Một finding có thể chứa:

| Trường | Ví dụ |
| --- | --- |
| ID | `TI-FIND-007` |
| Tên | Cache key báo cáo thiếu tenant |
| Bất biến vi phạm | `I4`, `I7` |
| Phạm vi | `GET /reports/:id`, shared cache |
| Điều kiện | T1 và T2 có report ID tương tự; request xen kẽ |
| Bằng chứng | Test ID, request ID, response marker test, cache key đã redact |
| Hậu quả | Actor T1 nhận nội dung báo cáo của T2 |
| Mức rủi ro | Cao/nghiêm trọng theo dữ liệu và khả năng khai thác |
| Owner | Team API/cache có trách nhiệm |
| Remediation | Partition cache + invalidation + regression test |
| Retest | Build/version, test ID, kết quả và người xác minh |
| Trạng thái | Open / In remediation / Verified / Accepted risk (nếu được duyệt) |

### Xếp mức độ ưu tiên hợp lý

Một sự cố cho phép **đọc hoặc sửa dữ liệu thật của tenant khác** thường cần xử lý cao hơn lỗi hiển thị mô tả kỹ thuật không chứa dữ liệu khách hàng. Song phải xét:

- **Loại dữ liệu:** PII, tài chính, bí mật tích hợp, metadata, dữ liệu công khai.
- **Tác động:** read, bulk export, modify, delete, nâng quyền, grant-role.
- **Khả năng tiếp cận:** tài khoản T1 thông thường hay chỉ privileged service đã được kiểm soát.
- **Phạm vi:** một endpoint, một tenant hay nhiều tenant trên nhiều sản phẩm.
- **Độ phức tạp tái hiện và cơ chế kiểm soát bù:** RLS, review, audit, giới hạn mạng.
- **Rủi ro tồn đọng:** có dữ liệu nào đã bị xuất không, có yêu cầu điều tra sự cố không?

Không tự nhận định mọi finding có mức nghiêm trọng cố định. Cần dùng thang rủi ro của tổ chức và sự kiện thực tế để ưu tiên.

## 24. Remediation và xác minh đóng finding

Để tránh sửa một nơi nhưng để lại bypass ở nơi khác, mỗi finding nên có quy trình:

```mermaid
flowchart LR
    A["Finding + bằng chứng"] --> B["Xác định root cause và blast radius"]
    B --> C["Sửa control tại nguồn"]
    C --> D["Unit + integration + negative tests"]
    D --> E["Test toàn bộ đường phụ liên quan"]
    E --> F["Đọc DB/cache/file/event và audit"]
    F --> G{"Đạt invariant?"}
    G -->|Không| C
    G -->|Có| H["Reviewer độc lập xác nhận"]
    H --> I["Đóng finding, lưu bằng chứng, giám sát"]
```

Các phương án sửa tùy root cause:

| Nguyên nhân | Phương án khắc phục |
| --- | --- |
| Query thiếu tenant | Thêm predicate, constraint, repository API có scope, RLS phù hợp |
| Tenant lấy từ header chưa xác minh | Dùng tenant resolver và membership từ server |
| Role/entitlement không có scope | Định nghĩa role binding theo tenant; migration dữ liệu và test |
| Cache key thiếu tenant hoặc subject | Partition đúng scope, purge cache cũ và test xen kẽ |
| Search index thiếu tenant | Reindex metadata tin cậy, áp filter trên hits/count/facets |
| Worker dùng service credential rộng | Actor/tenant-aware policy hoặc delegated capability chặt |
| Signed URL quá rộng | Giới hạn object/action/TTL và luồng tạo link; xử lý link đã phát |
| Admin platform bypass tùy tiện | Policy/JIT approval, actor provenance và audit |
| RLS có bypass role/policy | Hạn quyền kết nối, FORCE RLS, review policy, test thực tế |

**Không đóng finding chỉ khi PR đã merge.** Cần biết phiên bản nào đã triển khai ở môi trường cần bảo vệ, test hồi quy đã PASS, cache/file/token cũ có cần thu hồi không, và quyền thực tế đã đổi đúng chưa.

### Phân biệt hai loại bằng chứng

- **Control evidence:** code, policy, cấu hình RLS, quyền DB, schema, review/approval.
- **Effectiveness evidence:** test chạy với actor T1/T2 thực, response, side effect, event, cache và retest sau deploy.

Cả hai loại cần được lưu trong kho evidence có quyền truy cập phù hợp; tài liệu bằng chứng không nên chứa token, PII thật hoặc tệp đã truy xuất trái quyền.

## 25. Bài tập thực hành: Audit một SaaS quản lý dự án

Một hệ thống SaaS có tenant `A`, `B`, role `viewer`, `editor`, `tenant_admin` và service account `svc-export`. Dữ liệu gồm `Project`, `Task`, `Attachment`, `Team`, `Invoice`; các endpoint:

```text
GET    /projects/{id}
GET    /projects
POST   /projects/{id}/tasks
PATCH  /tasks/{id}
POST   /tasks/bulk-update
GET    /search
POST   /exports
GET    /attachments/{id}/download
POST   /tenants/{id}/roles/grants
POST   /rpc
```

Các đặc điểm kiến trúc:

1. Database dùng shared schema, mỗi bảng có `tenant_id`, một số query đọc có RLS.
2. Cache hiện dùng khóa `task:{id}`, session có thể chuyển giữa A và B.
3. Worker xuất file dùng credential được phép đọc DB nhiều tenant.
4. Search index nhận task event và có trường `tenantId`, nhưng facet count chưa được chứng minh lọc theo tenant.
5. Support console có khả năng xem khách hàng theo ticket hỗ trợ được phê duyệt.
6. Một số task có attachment trong object storage; signed URL có thời hạn.

**Nhiệm vụ:**

1. Xác định **ít nhất 8 bất biến** về tenant cho data plane và control plane.
2. Lập bảng inventory dữ liệu/entry point và chọn đường nguy cơ cao để audit trước.
3. Vẽ data flow từ `PATCH /tasks/{id}` tới database và từ `POST /exports` tới worker/storage.
4. Nêu cách kiểm chứng `verifiedTenantId` từ session và membership; phân biệt với tenant do client chọn.
5. Thiết kế policy `task:update` kết hợp RBAC, object tenant, owner/team, trạng thái và field-level.
6. Xem xét query `UPDATE tasks SET ... WHERE id = ?` và đề xuất điều kiện theo tenant/version.
7. Kiểm tra RLS có `USING`, `WITH CHECK`, app role hạn quyền và transaction-local context hay chưa.
8. Đề xuất sửa cache key và kiểm thử warm-cache xen kẽ hai tenant.
9. Đề xuất test cho search facet, list count, RPC/GraphQL, attachment/signed URL và bulk.
10. Kiểm chứng worker không dùng dữ liệu B khi job được tạo từ A; xác định thời điểm kiểm tra quyền.
11. Viết ba finding mẫu: một về cache, một về worker, một về search; có root cause, mức rủi ro, owner và retest.
12. Lập bảng bằng chứng cuối cùng để báo cáo những phần đã PASS và chưa kiểm tra.

**Gợi ý tự đối chiếu:** một `tenant_id` trong DB hoặc một middleware auth không tự bảo vệ toàn bộ hệ thống. `task:{id}` có thể thiếu partition tenant; service credential đa tenant có thể cần policy ở worker; facet/count có thể làm lộ dữ liệu dù hits đã lọc. Audit đúng phải chứng minh **đúng actor, đúng tenant, đúng object/action, không rò qua đường phụ và không có side effect trái quyền**.

## 26. Checklist Tenant isolation audit

- [ ] Phạm vi audit, phiên bản hệ thống, dữ liệu và mô hình tenant được ghi rõ.
- [ ] Có threat model và bất biến chéo tenant có thể kiểm chứng.
- [ ] Inventory bao phủ REST, GraphQL/RPC, DB, cache, search, storage, queue, event, analytics và operations.
- [ ] Subject được xác thực; tenant lựa chọn chỉ có hiệu lực sau server-side membership verification.
- [ ] Role/permission và relationship grants có scope tenant, owner, expiry/revision khi cần.
- [ ] Action được map từ function ở server; PEP không bypass qua service/worker.
- [ ] Object tenant, owner, state, ACL và context được lấy từ nguồn đáng tin.
- [ ] SELECT/UPDATE/DELETE/JOIN có predicate tenant hoặc rào chắn tương đương đúng.
- [ ] RLS nếu dùng được cấu hình theo app role hạn quyền; audit bypass/owner/transaction pool.
- [ ] INSERT/UPDATE không tạo hoặc chuyển dữ liệu sang tenant khác trái policy.
- [ ] List, search, count, facet, autocomplete và aggregate không lộ metadata ngoài quyền.
- [ ] Cache key, invalidation, TTL, CDN và response projection phân vùng đúng tenant/subject.
- [ ] Attachment, signed URL, file export và object storage áp tenant/object policy.
- [ ] Job nền, event, webhook, sync và ETL giữ context đáng tin và enforcement.
- [ ] Platform admin, support access, impersonation và cross-tenant share có policy ngoại lệ rõ.
- [ ] Backup/restore, migration và data warehouse không làm trộn dữ liệu tenant.
- [ ] Khi tenant/PIP/PDP/policy thiếu hoặc lỗi, PEP không thực thi action bảo vệ.
- [ ] Có fixture test ít nhất hai tenant, actor dương/âm và marker dữ liệu tổng hợp.
- [ ] Test kiểm tra response **và** DB/file/event/cache sau request bị từ chối.
- [ ] Audit ghi actor, verified tenant, action, object, policy version, decision, result, correlation; không lộ secret.
- [ ] Mỗi finding có evidence, impact, owner, remediation và retest độc lập.
- [ ] Báo cáo ghi rõ phạm vi chưa kiểm tra và rủi ro tồn đọng; không kết luận PASS vượt bằng chứng.

## 27. Ghi nhớ

**Tenant isolation audit đánh giá liệu ranh giới quyền và dữ liệu giữa các tenant có được giữ vững trên toàn bộ hệ thống hay không.** Muốn audit có giá trị, hãy bắt đầu từ các bất biến rõ ràng và tenant context **được server xác minh**, sau đó kiểm tra role/permission, quyền trên object, truy vấn DB/RLS, cache, search, export, file, queue, event, công cụ quản trị và vận hành. Mỗi kết luận cần **bằng chứng thiết kế lẫn bằng chứng hiệu lực** từ những ca dương/âm có kiểm soát; lỗi phải được đo bằng cả response và side effect thực tế. **Không có quyết định `PERMIT` cuối hợp lệ cho đúng subject–action–resource–context thì không thực thi; không một đường phụ nào được mở quyền chéo tenant ngoài policy chia sẻ tường minh đã được phê duyệt.**
