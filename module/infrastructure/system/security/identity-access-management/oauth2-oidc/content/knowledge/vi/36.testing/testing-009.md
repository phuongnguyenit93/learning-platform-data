# Phân quyền API theo scope, đối tượng và tenant

Một access token hợp lệ chưa đủ để cho phép mọi request đến API. Resource Server (RS) phải quyết định principal có được gọi loại API đó không, có được thao tác trên đối tượng cụ thể không và đối tượng đó có thuộc tenant mà principal được phép truy cập không. Ba lớp này thường được gọi là phân quyền theo **scope**, **object** và **tenant**.

Scope mô tả nhóm hành động mà client được phép yêu cầu trên một API, ví dụ `invoices.read` hoặc `orders.cancel`. Object authorization quyết định principal có quyền trên bản ghi cụ thể hay không, chẳng hạn người dùng chỉ đọc được hóa đơn của mình hoặc dự án mà họ tham gia. Tenant isolation giữ dữ liệu và thao tác trong ranh giới tổ chức/khách hàng; người dùng của Tenant A không thể truy cập tài nguyên Tenant B chỉ bằng cách thay ID trong URL hoặc header.

Quyết định cuối cùng thường phải thỏa mãn đồng thời nhiều điều kiện: token được xác minh, audience đúng, scope đủ, principal có quan hệ/quyền trên object và tenant context khớp tenant sở hữu tài nguyên. Nếu chỉ kiểm tra scope ở API gateway hoặc chỉ so sánh `tenant_id` trong request, hệ thống vẫn có thể mắc lỗi Broken Object Level Authorization (BOLA/IDOR) hoặc rò rỉ dữ liệu chéo tenant.

Bài học thuộc phạm vi OAuth 2.0 và OpenID Connect (OIDC) tổng quát cho web, SPA, native app, API, gateway và workload. Nội dung không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Ba lớp phân quyền giải quyết ba câu hỏi khác nhau

| Lớp | Câu hỏi | Ví dụ | Nguồn quyết định thường gặp |
| --- | --- | --- | --- |
| Scope/API permission | Client được gọi loại API hoặc hành động nào? | `invoices.read`, `payments.create` | Access token đã được AS cấp, client registration và grant/consent. |
| Object-level authorization | Principal được thao tác trên đối tượng cụ thể nào? | User được đọc invoice `inv-100` nhưng không được đọc `inv-200`. | Ownership, membership, relationship, attributes và policy nghiệp vụ. |
| Tenant isolation | Đối tượng thuộc tenant nào và principal có được hoạt động trong tenant đó không? | Token context Tenant A không được truy cập invoice thuộc Tenant B. | Resource ownership, tenant membership/assignment và tenant policy. |

Ba lớp bổ sung cho nhau:

- Scope đúng nhưng object không thuộc quyền principal: từ chối.
- Object thuộc principal nhưng tenant không được phép: từ chối.
- Tenant đúng nhưng token thiếu scope cho hành động: từ chối.
- Token không hợp lệ hoặc không dành cho API: dừng ở bước xác thực token.

### 1.1. Scope không phải quyền truy cập mọi object

`invoices.read` thường có nghĩa client được phép yêu cầu API đọc invoice trong phạm vi grant. Nó không có nghĩa user được đọc tất cả invoice của mọi khách hàng. RS phải tiếp tục kiểm tra tenant, ownership, membership và policy trên từng invoice.

### 1.2. Tenant claim không phải membership database

Claim tenant trong token mô tả ngữ cảnh theo semantics của issuer. Nó không nhất thiết phản ánh membership mới nhất và không chứng minh user có quyền trên mọi record của tenant. Membership có thể bị thu hồi hoặc role có thể thay đổi trong khi JWT vẫn còn hạn.

### 1.3. Object ID không phải bằng chứng quyền

UUID dài hoặc ID khó đoán chỉ làm giảm khả năng đoán tài nguyên. Attacker có thể lấy ID từ response, browser history, log hoặc một người dùng khác. API phải kiểm tra quyền trên object ngay cả khi ID không thể đoán.

## 2. Xác minh access token trước khi phân quyền

Trước khi dùng claim `sub`, `scope`, `tenant_id`, `roles` hoặc `client_id`, RS phải xác minh access token theo profile được cấu hình.

Với JWT access token, các kiểm tra thường gồm:

- Chữ ký hợp lệ bằng khóa của issuer được tin cậy.
- Thuật toán ký nằm trong allowlist; không để token tự chọn thuật toán không được phép.
- `iss` khớp chính xác issuer được cấu hình.
- `aud` chứa định danh của API đang xử lý request.
- `exp`, `nbf` và các điều kiện thời gian hợp lệ.
- Token type/profile phù hợp với access token mà API chấp nhận.
- Các claim bắt buộc của profile hiện diện và có kiểu dữ liệu đúng.

Với opaque token, RS có thể dùng introspection hoặc cơ chế status được AS hỗ trợ. Không decode một chuỗi token rồi coi các trường suy ra là đáng tin cậy nếu chưa xác minh trạng thái.

### 2.1. Access token và ID token có mục đích khác nhau

Access token dành cho Resource Server để quyết định truy cập API. ID token của OIDC là assertion về kết quả xác thực dành cho OIDC client. RS không nên chấp nhận ID token thay access token chỉ vì ID token có chữ ký hợp lệ hoặc chứa `sub`.

ID token có audience dành cho client đăng nhập; access token cần audience dành cho API. Dùng sai loại token có thể dẫn đến token substitution và nhầm lẫn trust boundary.

### 2.2. Audience phải khớp API

Một access token dành cho `orders-api` không tự động hợp lệ với `billing-api`. RS phải kiểm tra audience thực tế trong token/introspection response, không suy ra từ URL, host header hoặc tham số do client gửi.

### 2.3. Claim scope có thể khác tên theo issuer

OAuth định nghĩa tham số `scope` trong authorization/token request và cách biểu diễn scope dạng chuỗi phân tách bằng dấu cách. Trong access token, issuer có thể dùng claim `scope`, `scp` hoặc một cấu trúc riêng theo profile. RS phải tuân theo hợp đồng của issuer, không giả định mọi JWT đều dùng cùng tên hoặc định dạng claim.

Không sử dụng scope mà client đã yêu cầu ở authorization request làm bằng chứng quyền. Hãy kiểm tra scope thực tế được AS cấp trong access token hoặc introspection response.

## 3. Scope: quyền ở cấp API/action

Scope là chuỗi định danh quyền được client yêu cầu và AS có thể cấp theo client registration, grant, consent và policy. Scope thường có phạm vi tương đối rộng để mô tả loại hành động API, không mô tả đầy đủ mọi điều kiện nghiệp vụ trên một record.

Ví dụ:

| Scope | Ý nghĩa API có thể quy ước |
| --- | --- |
| `invoices.read` | Gọi API đọc invoice. |
| `invoices.export` | Yêu cầu export invoice theo policy. |
| `invoices.approve` | Yêu cầu thao tác phê duyệt invoice. |
| `payments.create` | Tạo yêu cầu thanh toán. |
| `payments.cancel` | Hủy thanh toán nếu policy cho phép. |
| `users.manage` | Gọi API quản lý user trong phạm vi được cấp. |

Tên chỉ là ví dụ. Cần tránh đặt tên gây hiểu nhầm như `admin` nếu không nói rõ phạm vi. `users.manage` có thể là quyền quản lý user trong một tenant, không phải quản trị toàn nền tảng.

### 3.1. Scope được yêu cầu khác scope được cấp

Client có thể yêu cầu:

~~~text
scope=openid profile invoices.read invoices.export
~~~

AS có thể chỉ cấp:

~~~text
scope=invoices.read
~~~

RS phải dùng tập quyền được cấp, không dùng danh sách client đã yêu cầu. Nếu request cần export nhưng token chỉ có `invoices.read`, API phải từ chối hành động export.

### 3.2. Scope và consent

Consent cho phép client truy cập một phạm vi dữ liệu/hành động theo grant. Consent không thay thế quyền của user trên object hoặc tenant membership. User có thể consent cho client gọi `documents.read`, nhưng chỉ được đọc document trong project và tenant mà user có quyền.

Consent cũng không đồng nghĩa mọi request tương lai đều hợp lệ. Grant có thể bị thu hồi; membership có thể thay đổi; object có thể chuyển trạng thái; policy có thể yêu cầu xác thực tăng cường cho một hành động cụ thể.

### 3.3. Scope quá rộng và wildcard

Tránh cấp scope kiểu `admin`, `all`, `*` cho client thông thường nếu không có yêu cầu và policy đặc biệt. Scope quá rộng làm tăng thiệt hại khi token bị lộ và khiến việc kiểm tra quyền khó hiểu.

Scope quá chi tiết đến từng object cũng có thể làm token lớn, khó quản lý consent và khó cập nhật. Thông thường scope nên mô tả API/action ở mức hợp lý; object-level policy được kiểm tra tại RS.

## 4. Phân biệt delegated permission và application permission

OAuth access token có thể đại diện cho quyền được ủy quyền bởi user hoặc quyền ứng dụng của workload.

| Loại principal | Ý nghĩa | Kiểm tra bổ sung |
| --- | --- | --- |
| Delegated user | Client gọi API thay mặt user đã xác thực/ủy quyền. | Scope được cấp, user membership, ownership và policy của user. |
| Application/workload | Service gọi API bằng danh tính ứng dụng, thường qua Client Credentials. | Client identity, application permission, workload tenant assignment và resource policy. |
| Delegated downstream actor | Backend gọi API khác trong ngữ cảnh user và service/actor. | Subject, actor/delegation semantics, audience và quyền của cả chuỗi gọi. |
| Platform operator | Nhân sự vận hành có quyền hỗ trợ xuyên tenant theo quy trình riêng. | Step-up, ticket/approval, tenant đích, thời hạn và audit. |

Không coi `client_id` là user ID hoặc tenant ID. Không dùng application permission rộng để bỏ qua quyền của user đã khởi tạo request. Nếu backend gọi API thay mặt user, phải giữ ngữ cảnh delegated hoặc dùng token exchange/OBO theo policy của AS.

## 5. Object-level authorization

Object-level authorization quyết định principal được làm gì trên một đối tượng cụ thể. Object có thể là invoice, order, document, project, user profile, payment hoặc bất kỳ record nào có ID.

Một policy có thể dựa trên:

- Ownership: user sở hữu object.
- Membership: user là thành viên project/workspace chứa object.
- Relationship: user được chia sẻ object hoặc có quan hệ với owner.
- Attribute: object có trạng thái, phân loại hoặc mức nhạy cảm phù hợp.
- Role: user có vai trò cụ thể trong tổ chức hoặc project.
- Context: thời gian, mức xác thực, thiết bị hoặc workflow state.

### 5.1. Ví dụ quyền đọc invoice

Một user có thể gọi API đọc invoice nếu:

1. Token hợp lệ và audience là `billing-api`.
2. Token có scope `invoices.read`.
3. User có membership active trong tenant sở hữu invoice.
4. User có role hoặc relationship cho phép đọc invoice đó.
5. Invoice ở trạng thái mà policy cho phép đọc.

Chỉ có scope `invoices.read` là chưa đủ.

### 5.2. BOLA/IDOR

Broken Object Level Authorization (BOLA), thường được gọi là IDOR trong các ví dụ truyền thống, xảy ra khi API kiểm tra người gọi có được gọi endpoint nhưng không kiểm tra người đó có quyền trên object được chỉ định.

Ví dụ không an toàn:

~~~http
GET /api/invoices/inv-2002
Authorization: Bearer TOKEN_WITH_INVOICES_READ
~~~

API xác minh token và scope thành công rồi trả invoice `inv-2002` mà không kiểm tra tenant hoặc ownership. Attacker có thể thay ID từ invoice của mình sang invoice của người khác.

Biện pháp:

- Tải object theo principal/tenant context đã xác minh.
- Kiểm tra ownership, membership hoặc relationship trên object.
- Áp dụng authorization cho từng object trong bulk request.
- Không dựa vào ID khó đoán.
- Không chỉ bảo vệ endpoint GET; kiểm tra cả update, delete, export, approve và action phụ.

### 5.3. Kiểm tra quyền trên từng action

Quyền đọc không đồng nghĩa quyền cập nhật, xóa hoặc phê duyệt. Một object có thể có policy riêng theo action:

| Action | Ví dụ điều kiện |
| --- | --- |
| Read | User thuộc tenant và có quan hệ được xem object. |
| Update | User là owner/editor, object chưa khóa và field được phép sửa. |
| Delete | User có quyền quản lý object và trạng thái cho phép xóa. |
| Approve | User có vai trò approver, không phải người tạo giao dịch nếu separation-of-duties yêu cầu. |
| Export | Scope export được cấp, user có quyền trên toàn bộ tập object và dữ liệu được phép xuất. |

Không suy ra quyền từ HTTP method một cách máy móc. Ví dụ POST có thể tạo object, thực hiện thanh toán hoặc chạy một action nhạy cảm; policy cần dựa trên semantics API.

## 6. Tenant isolation

Tenant là ranh giới tổ chức/khách hàng/workspace. Trong SaaS multi-tenant, API phải ngăn principal của Tenant A đọc hoặc thay đổi dữ liệu Tenant B.

Phân biệt:

- **Home tenant:** nơi danh tính được quản lý hoặc đăng nhập.
- **Active tenant/context tenant:** tenant người dùng đang chọn làm ngữ cảnh làm việc.
- **Resource tenant:** tenant sở hữu object đang truy cập.
- **Client/workload tenant:** tenant hoặc tổ chức gắn với ứng dụng/service principal.
- **Platform operator context:** quyền vận hành xuyên tenant có policy riêng.

Một claim tên `tenant_id`, `tid`, `org_id` hoặc `organization` chỉ có ý nghĩa theo issuer/profile. Không mặc nhiên coi home tenant là resource tenant.

### 6.1. Tenant claim không tự cấp quyền

Token có thể chứa:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": "billing-api",
  "scope": "invoices.read",
  "tenant_id": "tenant-alpha",
  "exp": 1796400000
}
~~~

Claim `tenant_id` có thể biểu diễn context do issuer xác nhận. RS vẫn phải xác định invoice thực tế thuộc tenant nào từ dữ liệu có thẩm quyền và kiểm tra membership/policy hiện tại.

### 6.2. Tenant trong request chỉ là input

Các giá trị sau không phải bằng chứng quyền:

- `/tenants/{tenantId}/...` trong path.
- `X-Tenant-ID` trong header.
- `tenantId` trong JSON body.
- Query parameter `organization`.

Chúng có thể dùng để định tuyến hoặc chọn context. Server phải xác minh principal được truy cập tenant đó và object thực sự thuộc tenant đó.

### 6.3. Ràng buộc resource tenant

Với thao tác tenant-scoped đơn giản, policy có thể yêu cầu:

~~~text
token.tenant_id == resource.tenant_id
~~~

Nhưng không phải hệ thống nào cũng chỉ có một tenant claim hoặc chỉ cho phép equality. User có thể có membership ở nhiều tenant; workload có thể được gán tập tenant; operator có thể có quyền hỗ trợ tạm thời. Các ngoại lệ phải được mô hình hóa rõ ràng và có audit.

### 6.4. Xác định tenant từ nguồn dữ liệu

Không lấy resource tenant chỉ từ path. Tải object và xác định ownership từ record hoặc quan hệ được bảo vệ. Có thể đưa tenant filter ngay vào truy vấn:

~~~sql
SELECT id, tenant_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

`:authorized_tenant_id` phải là context đã được server xác minh theo policy, không phải header/body chưa kiểm tra. Với object không tồn tại hoặc không thuộc quyền caller, API có thể trả 404 để tránh tiết lộ sự tồn tại, tùy chính sách.

## 7. Kết hợp scope, object và tenant trong một quyết định

Một quyết định allow có thể biểu diễn bằng logic:

~~~text
ALLOW =
    token_is_valid
    AND token_audience_matches_api
    AND required_scope_is_granted
    AND principal_is_active
    AND tenant_context_allows_resource_tenant
    AND principal_has_relationship_or_permission_on_object
    AND action_is_allowed_for_object_state
~~~

Mọi điều kiện bắt buộc đều phải đạt. Nếu thiếu dữ liệu cần thiết để quyết định, mặc định từ chối (deny by default) thay vì suy đoán allow.

### 7.1. Ví dụ policy cho invoice

~~~text
function canReadInvoice(principal, token, invoice):
    if not token.hasScope("invoices.read"):
        return DENY

    if not principal.isActive:
        return DENY

    resourceTenant = invoice.tenantId

    if not tenantMembership.isActive(principal.subject, resourceTenant):
        return DENY

    if not tenantPolicy.allows(principal, resourceTenant):
        return DENY

    if not relationshipPolicy.canRead(principal, invoice):
        return DENY

    if invoice.status == "sealed" and not principal.hasRole(resourceTenant, "auditor"):
        return DENY

    return ALLOW
~~~

Đây là pseudocode minh họa. Hệ thống thực tế cần xác định nguồn dữ liệu membership, cache freshness, semantics scope và policy evaluator cụ thể.

### 7.2. Sơ đồ quyết định tại RS

~~~mermaid
flowchart TD
    A[API request] --> B[Xác minh access token]
    B -->|Sai chữ ký, issuer, audience hoặc hết hạn| X[401 Unauthorized]
    B -->|Hợp lệ| C[Kiểm tra scope/action API]
    C -->|Thiếu scope| Y[403 Forbidden]
    C -->|Đủ scope| D[Tải object từ nguồn dữ liệu tin cậy]
    D --> E[Xác định resource tenant]
    E --> F[Kiểm tra tenant membership/context]
    F -->|Không được phép| Z[Từ chối theo policy]
    F -->|Được phép| G[Kiểm tra ownership/relationship/attribute]
    G -->|Không được phép| Z
    G -->|Được phép| H[Kiểm tra trạng thái/action policy]
    H -->|Không được phép| Z
    H -->|Được phép| I[Thực thi trong tenant scope và audit]
~~~

## 8. Thiết kế scope cho API

Scope nên đủ rõ để client và RS hiểu quyền, nhưng không nên thay thế toàn bộ business policy.

### 8.1. Scope theo resource và action

Một cách đặt tên dễ hiểu:

~~~text
orders.read
orders.create
orders.update
orders.cancel
invoices.read
invoices.export
payments.create
payments.approve
users.read
users.manage
~~~

Tên chỉ là ví dụ. Cần tránh đặt tên gây hiểu nhầm như `admin` nếu không nói rõ phạm vi. `users.manage` có thể là quyền quản lý user trong một tenant, không phải quản trị toàn nền tảng.

### 8.2. Bảng endpoint-to-scope

| API | Method/action | Scope tối thiểu | Kiểm tra object/tenant bổ sung |
| --- | --- | --- | --- |
| `/invoices` | GET list | `invoices.read` | Chỉ trả invoice trong tenant và tập object caller được xem. |
| `/invoices/{id}` | GET | `invoices.read` | Kiểm tra invoice ownership, membership và trạng thái. |
| `/invoices/{id}` | PATCH | `invoices.update` | Kiểm tra editor/owner, field allowlist và trạng thái. |
| `/invoices/{id}/export` | POST | `invoices.export` | Kiểm tra quyền export trên từng invoice và giới hạn dữ liệu. |
| `/payments` | POST | `payments.create` | Kiểm tra account nguồn, hạn mức, tenant và workflow. |
| `/payments/{id}/approve` | POST | `payments.approve` | Kiểm tra approver, separation-of-duties và payment state. |
| `/users/{id}` | GET | `users.read` | Kiểm tra tenant membership và quyền xem hồ sơ. |
| `/users/{id}` | PATCH | `users.manage` | Kiểm tra tenant admin và field có thể thay đổi. |

Một API có thể cần nhiều scope hoặc permission; hợp đồng phải quy định logic AND/OR. Không để mỗi service tự hiểu khác nhau về cùng một scope.

### 8.3. Scope không phải role

Scope thường mô tả quyền client được cấp để gọi API. Role mô tả vai trò của principal trong một tổ chức, tenant hoặc nghiệp vụ. Một role như `billing-admin` có thể được ánh xạ thành nhiều quyền API, nhưng RS vẫn phải biết role thuộc tenant nào và có còn hiệu lực không.

Không nên nhúng mọi role nghiệp vụ vào access token nếu số lượng lớn hoặc thay đổi thường xuyên. Token có thể mang một số claim cần thiết, còn policy chi tiết được truy vấn từ nguồn server-side.

## 9. List API, search, export và bulk operation

Object-level authorization không chỉ áp dụng cho endpoint nhận một object ID. Các endpoint trả danh sách hoặc xử lý nhiều object cũng cần filter theo principal và tenant.

### 9.1. List và search

Một lỗi phổ biến là bảo vệ `GET /invoices/{id}` nhưng để `GET /invoices` trả toàn bộ invoice rồi lọc ở frontend. Điều này vẫn làm lộ dữ liệu.

List/search phải áp dụng tenant và object filter ngay ở server-side query. Pagination count, facets, autocomplete và search snippets cũng có thể tiết lộ dữ liệu chéo tenant.

### 9.2. Bulk operation

Với request chứa nhiều ID:

~~~json
{
  "invoice_ids": ["inv-100", "inv-101", "inv-900"]
}
~~~

API phải kiểm tra từng object hoặc thực hiện một truy vấn đã ràng buộc tenant/relationship cho toàn bộ tập. Không kiểm tra quyền trên object đầu tiên rồi mặc định các object còn lại hợp lệ.

Nếu một phần object không được phép, API cần có semantics rõ: từ chối toàn bộ batch (atomic) hoặc trả kết quả từng item mà không làm lộ sự tồn tại của object trái quyền. Không để response phân biệt quá chi tiết giữa “không tồn tại” và “tồn tại nhưng thuộc tenant khác” nếu threat model yêu cầu che giấu.

### 9.3. Export và report

Export thường gom dữ liệu từ nhiều object. Cần áp dụng cùng policy với list/read, kiểm tra giới hạn tenant và tránh tạo file chứa dữ liệu ngoài quyền. Signed URL tải file phải được tạo sau khi kiểm tra quyền, có thời hạn và phạm vi object cụ thể.

## 10. Update, mass assignment và field-level authorization

Một user có quyền cập nhật object không đồng nghĩa được cập nhật mọi field. API cần allowlist field theo role, trạng thái và policy.

Ví dụ request nguy hiểm:

~~~json
{
  "display_name": "New name",
  "tenant_id": "tenant-beta",
  "owner_id": "user-admin",
  "role": "tenant-admin",
  "status": "approved"
}
~~~

Nếu API bind toàn bộ body vào object persistence, caller có thể tự đổi tenant, owner, role hoặc trạng thái phê duyệt. Đây là mass assignment/property-level authorization failure.

Biện pháp:

- Chỉ nhận field được phép cho action hiện tại.
- Field tenant/owner/role/state do server quản lý phải được loại khỏi input thông thường.
- Tách action nghiệp vụ nhạy cảm thành endpoint/command riêng có policy riêng.
- Kiểm tra object state trước và sau update.
- Không tin `tenant_id` hoặc `owner_id` trong body để xác định quyền.

## 11. Tenant switching và quyền nhiều tenant

Một user có thể thuộc nhiều tenant với vai trò khác nhau. Việc chọn tenant active là thay đổi authorization context, không chỉ thay nhãn trên UI.

Khi user chuyển từ Tenant A sang Tenant B:

1. Server xác minh membership của user trong B còn active.
2. Client được phép yêu cầu context/resource B theo policy.
3. Nếu cần, AS cấp token/context mới hoặc token exchange theo profile.
4. Client gắn session và cache với context B.
5. Mọi request tiếp theo vẫn kiểm tra resource tenant và object policy.

Không cho phép chuyển tenant chỉ bằng cách sửa `X-Tenant-ID`. Nếu access token tenant-specific, cần token phù hợp được AS cấp. Nếu token cho phép nhiều tenant, RS vẫn phải xác minh membership cho tenant được chọn.

### 11.1. Cross-tenant operator

Platform operator có thể cần hỗ trợ khách hàng ở nhiều tenant. Đây là principal và policy riêng, không phải ngoại lệ tự động cho user tenant admin.

Quyền hỗ trợ nên có:

- Ticket/case reference và lý do.
- Tenant đích được chọn rõ ràng.
- Scope/action tối thiểu, ưu tiên read-only.
- Step-up authentication/MFA.
- Thời hạn ngắn và tự động hết quyền.
- Approval bổ sung cho hành động rủi ro cao.
- Audit bất biến và review sau sự cố.

## 12. Service-to-service và giữ ngữ cảnh người dùng

Một backend có thể nhận token từ frontend rồi gọi downstream API. Nếu backend thay token user bằng một service token rộng mà không truyền hoặc kiểm tra quyền caller, nó có thể trở thành confused deputy.

### 12.1. Phân biệt subject và actor

Trong delegated flow, cần giữ rõ:

- Subject: user hoặc principal mà hành động được thực hiện thay mặt.
- Actor/client: service thực sự gửi request downstream.
- Audience/resource: API đích được phép nhận token.
- Scope/permission: quyền được cấp cho thao tác downstream.

Nếu AS hỗ trợ Token Exchange/OBO, backend có thể đổi token đầu vào lấy token dành cho API downstream theo policy. AS phải kiểm tra subject token, actor/client, target audience, scope và delegation rule.

### 12.2. Không forward token sai audience

Token dành cho `orders-api` không nên được gửi nguyên trạng đến `billing-api`. Backend cần token dành cho audience đích. Billing API vẫn phải kiểm tra subject/actor semantics, scope, tenant và ownership của invoice.

### 12.3. Workload không có user

Với Client Credentials, principal là workload/service. RS kiểm tra client identity, application permission và tenant assignment. Không giả định `sub` luôn là người dùng cuối hoặc workload được truy cập mọi tenant.

## 13. Policy enforcement, gateway và service

API gateway có thể thực hiện kiểm tra coarse-grained:

- Token có hợp lệ không?
- Audience có đúng gateway/API group không?
- Scope có đủ để gọi route không?
- Rate limit và quota có bị vượt không?

Service sở hữu dữ liệu phải thực hiện object/tenant authorization:

- Object có thuộc tenant phù hợp không?
- Principal có relationship/membership không?
- Action có được phép trên trạng thái object không?
- Field nào được đọc/ghi?

Gateway không thể thay thế mọi policy nghiệp vụ nếu nó không có dữ liệu và quan hệ của object. Nếu service tin assertion nội bộ từ gateway, cần xác thực trust boundary, audience, chữ ký/thời hạn và chặn client bên ngoài giả mạo header nội bộ.

### 13.1. PEP và PDP

- Policy Enforcement Point (PEP) là nơi chặn hoặc cho request đi tiếp, ví dụ API middleware, gateway hoặc service.
- Policy Decision Point (PDP) đánh giá policy dựa trên principal, action, resource và context.

PDP có thể là thư viện policy, service tập trung hoặc logic domain trong service. Dù dùng mô hình nào, phải đảm bảo PEP áp dụng quyết định ở mọi đường truy cập và không có endpoint phụ bỏ qua policy.

### 13.2. Deny by default

Nếu không tìm thấy policy, claim bắt buộc, membership hoặc resource ownership thì từ chối. Không mặc định allow khi PDP timeout hoặc không đọc được tenant membership, trừ khi có degradation policy được đánh giá và phê duyệt cho trường hợp cụ thể.

## 14. Cache quyết định phân quyền

Cache có thể giảm tải khi membership và relationship lookup tốn kém. Nhưng cache authorization sai có thể giữ quyền cũ sau khi user bị xóa khỏi tenant hoặc object đổi owner.

Cache key của quyết định cần phân biệt đủ ngữ cảnh, có thể gồm:

- Issuer và subject/principal.
- Client/actor identity.
- Audience/resource API.
- Scope/permission đã được cấp.
- Tenant context và resource tenant.
- Resource ID và action.
- Policy version, membership version hoặc object version.

Không cache kết quả `allow` chỉ theo resource ID. Cần TTL phù hợp, invalidation khi membership/role/object thay đổi và giới hạn stale authorization. Với hành động nhạy cảm, có thể cần đọc trạng thái hiện tại hoặc kiểm tra version trước khi thực thi.

### 14.1. TOCTOU

Time-of-check to time-of-use xảy ra khi quyền được kiểm tra, rồi trạng thái object/membership thay đổi trước lúc thao tác hoàn tất. Với thanh toán, phê duyệt hoặc xóa dữ liệu, cần kiểm tra trạng thái và thực thi trong transaction hoặc dùng version/locking phù hợp.

## 15. Phản hồi lỗi và tránh rò rỉ thông tin

Thông thường:

- `401 Unauthorized`: token thiếu, sai, hết hạn, không xác minh được hoặc không dành cho API.
- `403 Forbidden`: token hợp lệ nhưng thiếu scope hoặc principal không có quyền theo policy.
- `404 Not Found`: có thể dùng để che giấu sự tồn tại của object mà caller không được phép biết.

Hợp đồng API cần nhất quán. Không trả chi tiết như “invoice tồn tại nhưng thuộc tenant Beta” nếu điều đó tiết lộ dữ liệu. Audit nội bộ vẫn nên ghi lý do đủ để điều tra, nhưng không đưa raw token hoặc thông tin nhạy cảm vào response.

## 16. Audit và quan sát quyết định phân quyền

Với quyết định nhạy cảm, audit nên ghi:

- Issuer, client/application identity và principal reference.
- Tenant context đã xác minh và resource tenant.
- Resource type/ID và action.
- Scope/permission decision.
- Policy version hoặc decision reference.
- Kết quả allow/deny và lý do tổng quát.
- Request/correlation ID và thời điểm.

Không ghi raw access token, refresh token, ID token hoặc cookie. Không ghi toàn bộ object body nếu có PII hoặc dữ liệu nhạy cảm không cần thiết.

Các tín hiệu đáng theo dõi:

- Một principal liên tục thử object ID không thuộc quyền.
- Token tenant A yêu cầu resource tenant B.
- Scope thiếu lặp lại trên một nhóm endpoint.
- Workload truy cập tenant ngoài assignment.
- Tỷ lệ 403/404 tăng bất thường sau thay đổi policy.
- List/export endpoint trả số lượng dữ liệu khác thường.

Không tự động coi mọi 403 là tấn công; có thể do UI lỗi hoặc permission chưa được cấp. Kết hợp principal, client, tenant, resource và tần suất để cảnh báo.

## 17. Ví dụ tổng hợp: đọc một invoice

Giả sử user `user-1842` có access token với audience `billing-api`, scope `invoices.read` và tenant context `tenant-alpha`. Request:

~~~http
GET /tenants/tenant-alpha/invoices/inv-9001 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN
~~~

RS thực hiện:

1. Xác minh token, issuer, audience, thời hạn và token profile.
2. Kiểm tra scope thực tế được cấp có `invoices.read`.
3. Tải invoice `inv-9001` và xác định resource tenant từ record.
4. Xác minh tenant path khớp tenant của invoice.
5. Kiểm tra membership active của user trong tenant.
6. Kiểm tra user có relationship/role được đọc invoice.
7. Kiểm tra invoice state có cho phép đọc không.
8. Trả dữ liệu tối thiểu cần thiết và ghi audit.

Nếu attacker thay path thành `tenant-beta` hoặc thay invoice ID thành invoice của Beta, request phải bị từ chối. Token vẫn có thể hợp lệ về chữ ký và scope; điều đó không làm request cross-tenant trở nên hợp lệ.

## 18. Ma trận kiểm thử scope, object và tenant

| # | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Token hợp lệ, audience đúng, scope đủ, object và tenant đều được phép | Cho phép. |
| 2 | Token hết hạn hoặc chữ ký sai | 401; không dùng claim để phân quyền. |
| 3 | Token có scope `invoices.read` nhưng request export | Từ chối vì thiếu `invoices.export`. |
| 4 | Client yêu cầu scope rộng nhưng AS chỉ cấp scope hẹp | RS chỉ dùng scope thực tế được cấp. |
| 5 | Token đúng scope nhưng user không có ownership/relationship trên invoice | Từ chối. |
| 6 | Token tenant Alpha truy cập invoice thuộc Beta | Từ chối; không trả dữ liệu Beta. |
| 7 | Path tenant Alpha nhưng resource ID thuộc Beta | Từ chối hoặc 404 theo policy. |
| 8 | Client sửa `X-Tenant-ID` từ Alpha sang Beta | Không làm thay đổi authorization context. |
| 9 | User có membership viewer nhưng gọi action approve | Từ chối do role/action policy. |
| 10 | User bị xóa khỏi tenant sau khi token được cấp | Từ chối theo membership freshness/revocation policy. |
| 11 | Token đúng audience nhưng là ID token | RS từ chối sai token type/profile. |
| 12 | Token có scope đủ nhưng audience dành cho API khác | 401/invalid token theo hợp đồng. |
| 13 | List API có scope đúng nhưng query không filter tenant | Test phải phát hiện dữ liệu chéo tenant. |
| 14 | Bulk request gồm object được phép và object không được phép | Xử lý theo semantics batch; không lộ object trái quyền. |
| 15 | Update body chứa `tenant_id`, `owner_id` hoặc `role` | Server bỏ qua/từ chối field được bảo vệ. |
| 16 | Export tạo file từ nhiều object | Mỗi object đều được kiểm tra scope, object và tenant. |
| 17 | Backend dùng service token rộng nhưng bỏ quyền caller | Test phải từ chối confused-deputy path. |
| 18 | Token exchange sang downstream API với scope/audience vượt policy | AS từ chối hoặc cấp quyền bị giới hạn. |
| 19 | Cache allow được tạo trước khi membership bị revoke | Cache invalidation/TTL ngăn quyền cũ tồn tại quá giới hạn. |
| 20 | Object chuyển tenant giữa lúc check và update | Transaction/version check ngăn thao tác sai tenant. |
| 21 | Platform operator có ticket, step-up và quyền tạm thời đúng tenant | Chỉ cho phép trong phạm vi/thời hạn và audit. |
| 22 | Principal thử nhiều ID không thuộc quyền | Từ chối, audit và phát hiện hành vi bất thường. |

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra token hợp lệ | Token hợp lệ vẫn có thể truy cập object/tenant khác. | Kiểm tra scope, object và tenant riêng. |
| Dùng scope thay ownership | User có quyền gọi API nhưng không có quyền trên record. | Kiểm tra relationship/attribute trên từng object. |
| Dùng role chung không gắn tenant | Tenant admin có thể bị hiểu thành platform admin. | Xác định semantics role và tenant context. |
| Tin tenant ID trong URL/header/body | Caller có thể đổi tenant bằng cách sửa request. | Xác minh tenant context và resource ownership server-side. |
| Chỉ bảo vệ GET detail | List/search/export/bulk vẫn rò dữ liệu. | Áp dụng policy trên mọi đường truy cập dữ liệu. |
| Dùng UUID để thay authorization | Attacker vẫn có thể lấy ID từ nguồn khác. | Kiểm tra quyền bất kể ID có đoán được hay không. |
| Dùng application permission thay user permission | Backend trở thành confused deputy. | Giữ delegated subject/actor hoặc token exchange có policy. |
| Không filter tenant ở database/cache/search | Dữ liệu chéo tenant có thể bị trả nhầm. | Tenant-aware query và namespace ở mọi lớp dữ liệu. |
| Cache allow quá lâu | Membership/role đã revoke nhưng quyền cũ còn hiệu lực. | TTL, versioning và invalidation. |
| Cập nhật field nhạy cảm từ body | Caller tự đổi owner, tenant, role hoặc trạng thái. | Field allowlist và field-level authorization. |
| Không kiểm tra từng item trong bulk | Một object hợp lệ mở đường cho object trái quyền. | Authorize từng object hoặc query có điều kiện. |
| Trả lỗi quá chi tiết | Tiết lộ object/tenant tồn tại. | Chuẩn hóa 403/404 theo threat model; audit nội bộ. |

## 20. Checklist triển khai

**Token và scope**

- [ ] Xác minh chữ ký/active status, issuer, audience, thời hạn và token type trước khi dùng claim.
- [ ] Chỉ dùng access token dành cho API; không nhận ID token thay access token.
- [ ] Kiểm tra scope thực tế được AS cấp, không dùng scope client chỉ yêu cầu.
- [ ] Tài liệu hóa semantics scope và mapping endpoint/action.
- [ ] Phân biệt delegated user, application/workload và operator principal.

**Object authorization**

- [ ] Kiểm tra ownership, relationship, membership, attributes và trạng thái object.
- [ ] Kiểm tra quyền cho từng action: read, update, delete, approve, export.
- [ ] Bảo vệ detail, list, search, bulk, export và background job.
- [ ] Field tenant/owner/role/state được bảo vệ khỏi mass assignment.
- [ ] Không dựa vào UUID hoặc ID khó đoán như biện pháp authorization.

**Tenant isolation**

- [ ] Phân biệt home tenant, active tenant, resource tenant và workload assignment.
- [ ] Lấy resource tenant từ nguồn dữ liệu server-side đáng tin cậy.
- [ ] Ràng buộc tenant context với resource tenant theo policy.
- [ ] Kiểm tra membership hiện tại và quyền trên object.
- [ ] Tenant filter được áp dụng trong database, cache, search, storage, queue và export.
- [ ] Cross-tenant operator có principal, approval, expiry và audit riêng.

**Vận hành**

- [ ] Gateway thực hiện kiểm tra coarse-grained; service sở hữu dữ liệu thực hiện object/tenant checks.
- [ ] Deny by default khi thiếu dữ liệu hoặc policy không xác định.
- [ ] Cache authorization có context đầy đủ, TTL và invalidation.
- [ ] Xử lý TOCTOU cho giao dịch và thao tác nhạy cảm.
- [ ] Audit có principal, client, tenant, resource, action và decision reference; không ghi raw token.
- [ ] Có negative tests cho BOLA/IDOR và cross-tenant access.

## 21. Kết luận

Phân quyền API an toàn cần kết hợp ba câu hỏi: token cho phép client gọi loại API/action nào, principal được thao tác trên object cụ thể nào và object thuộc tenant nào. Scope là lớp quyền API; ownership/relationship/attribute là lớp object; tenant membership và resource ownership giữ ranh giới dữ liệu giữa khách hàng. Một lớp không thay thế được lớp còn lại.

RS cần xác minh access token trước, kiểm tra audience và scope thực tế được cấp, xác định resource tenant từ dữ liệu tin cậy, rồi áp dụng policy trên object và action. Tenant ID trong URL/header/body chỉ là input; consent không thay membership; application permission không thay delegated user permission. Hãy kiểm thử các trường hợp token hợp lệ nhưng thiếu scope, object không thuộc principal hoặc resource thuộc tenant khác để chứng minh API không chỉ xác thực credential mà còn bảo vệ đúng dữ liệu và hành động.
