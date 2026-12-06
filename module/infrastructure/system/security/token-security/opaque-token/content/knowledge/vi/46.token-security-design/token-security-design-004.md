# Thiết kế scope cho OAuth 2.0 opaque access token

**Chương:** Thiết kế token security  
**Bài học:** Chọn scope  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Scope xác định **nhóm quyền mà một access token được phép đại diện** khi gọi Resource Server (RS). Với opaque access token, Authorization Server (AS) giữ trạng thái token và RS hỏi introspection để lấy scope cùng metadata được phép. Chọn scope vì vậy là quyết định thiết kế authorization xuyên suốt từ đăng ký OAuth Client, consent và token issuance đến introspection, kiểm tra quyền tại API, audit và thu hồi.

Một scope tốt phải mô tả quyền rõ ràng, ổn định và có phạm vi hẹp; có thể cấp đúng theo client, user, tenant, audience và loại grant; và được RS thực thi nhất quán. Scope quá rộng làm tăng blast radius nếu token bị lộ. Scope quá nhỏ hoặc quá nhiều làm hệ thống khó cấp phát, khó vận hành và dễ phát sinh các quyền tổng hợp không rõ nghĩa.

**Mục tiêu của bài:** biết cách suy ra scope từ nghiệp vụ/API, đặt tên và phân nhóm scope, tính quyền thực tế khi cấp token, phân biệt scope với audience/role/claim/object-level policy, triển khai kiểm tra ở RS, và kiểm thử các trường hợp thiếu quyền, vượt quyền, sai tenant/resource hoặc token bị thu hồi.

> **Nguyên tắc cốt lõi:** Scope là **giới hạn quyền được ủy quyền cho access token**. Nó không thay thế audience, xác thực người dùng/client, tenant isolation, kiểm tra ownership của từng resource hay policy nghiệp vụ. Một token chỉ được dùng khi **đúng issuer/trust domain, đúng audience, còn active, còn hạn, có scope cần thiết và thỏa các policy còn lại**.

## 1. Scope giải quyết vấn đề gì?

Một API có thể cung cấp nhiều thao tác:

- Đọc đơn hàng.
- Tạo đơn hàng.
- Hủy đơn hàng.
- Xem thông tin thanh toán.
- Khởi tạo thanh toán.
- Hoàn tiền.
- Quản trị người dùng.

Nếu chỉ xác thực rằng token tồn tại, RS vẫn chưa biết Client được phép làm gì. Scope cho phép AS phát hành một tập quyền có thể được RS kiểm tra khi xử lý request.

Ví dụ, một token có:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "aud": ["api://orders"],
  "client_id": "support-portal",
  "sub": "user-482",
  "exp": 1796472000
}
```

Token này có thể được dùng cho thao tác đọc và hủy đơn hàng trong resource `api://orders`, nếu các điều kiện khác cũng đạt. Nó không tự cấp quyền tạo đơn hàng, hoàn tiền hoặc truy cập API thanh toán.

### Scope tạo ra ranh giới quyền ở mức API/resource

Scope thường biểu diễn quyền ở mức **action + resource/domain**, chẳng hạn `orders.read` hoặc `payments.refund`. Nó giúp phân biệt quyền theo chức năng mà Client cần, thay vì cấp một quyền tổng quát cho toàn bộ API.

Scope không tự chứng minh:

- Người dùng hiện tại sở hữu order cụ thể.
- Đơn hàng thuộc tenant hiện tại.
- Người dùng còn là nhân viên hỗ trợ.
- Khoản thanh toán có thể hoàn theo trạng thái nghiệp vụ.
- Client đang gọi đúng API/audience.
- Token vẫn còn active sau khi AS revoke.

Các kiểm tra này thuộc các lớp authorization khác.

## 2. Phân biệt scope, audience, role, claim và object policy

Các khái niệm này thường bị gộp thành một danh sách permissions, dẫn tới cấp quyền sai.

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Issuer / AS** | Ai phát hành và chịu trách nhiệm về token? | `https://id.example.com` |
| **Audience / resource** | Token được phát hành để gọi API/resource nào? | `api://orders` |
| **Scope** | Token được phép thực hiện nhóm thao tác nào? | `orders.read` |
| **Role** | User thuộc vai trò nghiệp vụ nào trong hệ thống? | `support-agent` |
| **Claim** | AS cung cấp thuộc tính/context nào? | `sub`, `client_id`, `tenant_id` |
| **Object-level policy** | Subject có quyền trên bản ghi cụ thể này không? | User chỉ đọc order của tenant mình |
| **Sender constraint** | Token có được ràng buộc với key/certificate của caller không? | DPoP hoặc mTLS confirmation |

Một request hợp lệ có thể được diễn đạt:

\[
Allow =
Active
\land IssuerTrusted
\land AudienceMatches
\land ScopeGranted
\land TenantMatches
\land ObjectPolicyAllows
\land SenderProofValid
\]

Không phải hệ thống nào cũng có đủ mọi điều kiện, nhưng phải xác định điều kiện nào áp dụng cho từng API.

### Ví dụ

User có role `support-agent`, nhưng access token chỉ được cấp `orders.read`. User có thể đọc order được phép xem, nhưng không thể hủy order chỉ vì role có tên support-agent. Nếu nghiệp vụ cho phép hủy, AS phải cấp `orders.cancel` theo consent/policy và RS vẫn kiểm trạng thái order/ownership.

## 3. Suy scope từ API contract, không suy từ tên role

Bắt đầu từ các thao tác thực tế của API. Với mỗi endpoint, xác định:

1. Resource/domain mà endpoint thao tác.
2. Action có ý nghĩa nghiệp vụ.
3. Mức tác động khi quyền bị lạm dụng.
4. Loại caller: user-facing client, service-to-service hay background worker.
5. Resource/audience và tenant context.
6. Các điều kiện bổ sung như ownership, approval, transaction state.

### Ví dụ API-to-scope matrix

| API operation | Scope cần có | Kiểm tra bổ sung |
|---|---|---|
| `GET /v1/orders` | `orders.read` | Filter theo tenant và user visibility. |
| `GET /v1/orders/{id}` | `orders.read` | Kiểm order thuộc tenant/subject được phép. |
| `POST /v1/orders` | `orders.create` | Validate customer, quota và business rules. |
| `POST /v1/orders/{id}/cancel` | `orders.cancel` | Order còn ở trạng thái có thể hủy. |
| `GET /v1/payments/{id}` | `payments.read` | Kiểm quyền xem payment của order. |
| `POST /v1/payments` | `payments.initiate` | Idempotency, amount limits, fraud policy. |
| `POST /v1/payments/{id}/refund` | `payments.refund` | Refund limit, approval, settlement state. |
| `GET /v1/admin/users` | `admin.users.read` | Admin tenant boundary và audit. |
| `PATCH /v1/admin/users/{id}` | `admin.users.update` | Step-up auth/approval nếu cần. |

Một endpoint có thể cần nhiều điều kiện. Ví dụ refund có thể yêu cầu `payments.refund` **và** approval claim/policy, giới hạn amount, ownership của merchant và trạng thái payment hợp lệ.

### Tránh gộp mọi thao tác thành read/write

`orders.write` có thể bao gồm create, update, cancel, import và delete. Nếu các hành động có mức rủi ro khác nhau, gộp chúng khiến Client phải nhận quyền quá rộng. Dùng scope riêng cho action nhạy cảm như `orders.cancel`, `payments.refund`, `users.disable`.

Scope tổng hợp chỉ nên tồn tại khi có một khái niệm nghiệp vụ ổn định, có owner và semantics được tài liệu hóa. Đừng tạo `admin` hay `full_access` chỉ để giảm số scope.

## 4. Quy tắc đặt tên scope

Một convention dễ hiểu thường có dạng:

```text
<resource>.<action>

orders.read
orders.create
orders.cancel
payments.read
payments.initiate
payments.refund
inventory.adjust
admin.users.read
admin.users.update
```

Tên scope cần:

- Dùng lowercase nhất quán.
- Có resource/domain đứng trước để nhìn ra phạm vi.
- Dùng action cụ thể, có nghĩa nghiệp vụ rõ.
- Giữ tên ổn định qua phiên bản API nếu semantics không đổi.
- Tránh tên mơ hồ như `write`, `manage`, `all`, `root`, `super`.
- Không nhét user ID, order ID, email, tenant ID hay dữ liệu động vào scope.

OAuth 2.0 biểu diễn scope trong một chuỗi các scope-token phân tách bằng dấu cách. Scope-token có cú pháp giới hạn theo RFC 6749 và **giá trị scope phân biệt chữ hoa/chữ thường**. Convention lowercase giúp tránh hai tên gần giống nhưng được xử lý như hai quyền khác nhau.

### Dấu chấm, dấu hai chấm hay dấu gạch ngang?

OAuth không bắt buộc một hệ thống phải dùng dấu chấm. `orders.read`, `orders:read` hoặc `orders-read` đều có thể là tên scope hợp lệ nếu tuân ABNF. Quan trọng là chọn một convention, giữ nhất quán và không để delimiter làm thay đổi semantics. Ví dụ trong bài dùng dấu chấm để thể hiện resource/action.

### Scope không phải URL

Tránh dùng nguyên endpoint URL làm scope như `GET:/v1/orders`. API route có thể đổi, versioning có thể thay, trong khi quyền nghiệp vụ vẫn giữ nguyên. Scope nên mô tả capability ổn định; RS map capability đó tới một hoặc nhiều endpoint.

## 5. Chọn mức hạt: không quá rộng, không quá vụn

Có ba mức thường gặp:

| Mức | Ví dụ | Đánh giá |
|---|---|---|
| Quá rộng | `api.access`, `orders.manage`, `admin` | Khó biết quyền thật; blast radius lớn. |
| Vừa đủ | `orders.read`, `orders.cancel`, `payments.refund` | Gắn với capability nghiệp vụ và kiểm soát được. |
| Quá vụn | `orders.read.field.customerEmail`, `orders.cancel.order-123` | Tăng số scope, khó consent/registration và không phù hợp object policy. |

### Quy tắc chọn

- Tách scope khi hành động có rủi ro, owner hoặc approval khác nhau.
- Tách scope khi Client A cần capability nhưng không cần capability khác.
- Có thể gộp endpoint vào cùng scope nếu cùng một capability và cùng mức rủi ro.
- Không tạo scope theo từng record; dùng object-level authorization.
- Không tạo scope cho mọi cột/field trừ khi đó thực sự là ranh giới dữ liệu độc lập.
- Review số scope và độ phức tạp quản trị trước khi tạo taxonomy mới.

### Câu hỏi kiểm tra granularity

Nếu một Client chỉ cần đọc order nhưng taxonomy buộc cấp `orders.manage`, scope quá rộng. Nếu muốn đọc một order phải phát hành một scope riêng cho từng `order_id`, scope quá vụn. Scope phù hợp thường nằm ở giữa: capability có ý nghĩa, còn ownership/record filtering được kiểm tra ở RS.

## 6. Scope là quyền tối đa được ủy quyền, không phải quyền tự thân

Một cách mô hình hóa hữu ích:

\[
EffectivePermissions =
GrantedScopes
\cap ClientAllowedScopes
\cap SubjectEntitlements
\cap TenantPolicy
\cap ResourcePolicy
\]

Đây là mô hình khái niệm; implementation có thể đánh giá từng policy ở AS, RS hoặc cả hai.

### Với authorization code / user-delegated token

Quyền thực tế bị giới hạn bởi:

- Client registration được phép yêu cầu scope nào.
- User đã consent scope nào hoặc policy cho phép scope nào.
- User còn entitlement/role tương ứng hay không.
- Tenant/resource policy.
- AS quyết định scope nào thực sự được grant.

### Với client credentials / machine token

Không có user resource owner đứng sau grant. Scope cần giới hạn theo service identity, client registration, workload purpose, tenant và resource. Không giả tạo `sub` là một user chỉ để làm authorization dễ hơn.

Ví dụ: `invoice-exporter` chỉ cần `invoices.read` và `reports.export`, không cần `users.read` hoặc `payments.refund`.

### Quyền không được mở rộng ở RS

Nếu token chỉ có `orders.read`, RS không được suy ra `orders.cancel` từ role hoặc tên Client. Role có thể là input cho AS policy lúc cấp token; sau issuance, RS phải enforce token scope cùng policy bổ sung đã định nghĩa.

## 7. Requested scope và granted scope

OAuth Client có thể gửi scope mong muốn trong authorization/token request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.cancel
```

AS phải kiểm tra scope request với client registration, grant type, subject/consent, audience/resource và policy.

### Requested không đồng nghĩa granted

| Trường hợp | AS behavior |
|---|---|
| Tất cả requested scopes hợp lệ và được phép. | Có thể grant đúng tập requested. |
| Scope không được hỗ trợ/không được phép. | Có thể trả `invalid_scope` theo contract. |
| Policy chỉ cho một tập nhỏ hơn. | Chỉ grant tập được phép và thể hiện granted scope theo OAuth response rules. |
| Không gửi scope. | Áp dụng default scope/policy đã công bố; không mặc định grant toàn bộ. |
| User consent từ chối một phần/toàn bộ. | Không grant quyền chưa được consent hoặc policy cho phép. |

Theo RFC 6749, nếu scope được grant giống requested scope thì token response có thể bỏ trường `scope`; nếu khác thì AS phải trả scope thực tế được grant. Client không được tự coi requested scope là granted scope.

### Ví dụ

Client yêu cầu:

```text
orders.read orders.cancel payments.refund
```

AS policy chỉ cho:

```text
orders.read orders.cancel
```

RS phải enforce **granted scope thực tế** trong introspection/token metadata. `payments.refund` không được cấp chỉ vì Client đã yêu cầu.

## 8. Default scope khi Client không gửi scope

Scope omission cần được định nghĩa rõ trong AS policy. Có thể:

- Dùng một tập default nhỏ theo Client/grant.
- Yêu cầu Client gửi scope rõ ràng.
- Áp dụng scope mặc định theo resource/audience.
- Từ chối request nếu flow/policy yêu cầu explicit scope.

**Không dùng “không gửi scope = mọi scope”.** Đây là đường cấp quyền quá mức rất dễ bị bỏ sót trong review.

Default scope nên:

1. Nhỏ nhất đủ cho use case phổ biến.
2. Không chứa thao tác nhạy cảm như refund/delete/admin nếu không có lý do rõ.
3. Được audit như một policy decision.
4. Có test cho từng Client/grant.
5. Được review khi Client registration hoặc product capability đổi.

## 9. Scope theo từng OAuth grant

Không nên dùng một danh sách scope giống hệt cho mọi grant type.

| Grant | Scope decision cần chú ý |
|---|---|
| Authorization Code + PKCE | User consent, client allowed scopes, subject entitlements, audience/resource. |
| Client Credentials | Client/workload identity, service purpose, tenant/resource; không có user consent. |
| Refresh Token | Không vượt quyền đã được grant ban đầu; scope hẹp hơn nếu AS hỗ trợ downscope. |
| Token Exchange | Giới hạn theo subject token, actor, target audience/resource và policy delegation. |
| Device Authorization | User consent và giới hạn Client/device flow. |
| CIBA / backchannel flows | Consent/authorization context và client policy của deployment. |

Chỉ bật grant type được use case và AS implementation hỗ trợ. Không dùng password grant cho thiết kế mới.

### Refresh token không phải cơ chế nâng scope

Refresh request không được dùng để xin scope vượt quá authorization ban đầu. Theo RFC 6749, scope của refresh token không thể vượt scope ban đầu; Client có thể yêu cầu scope nhỏ hơn khi AS hỗ trợ. Nếu cần thêm quyền, thực hiện authorization/consent flow thích hợp.

## 10. Scope và audience phải đi cùng nhau

Scope trả lời “được làm gì”; audience/resource trả lời “được làm ở đâu”. Token có `orders.read` nhưng audience chỉ là `api://billing` không tự động hợp lệ tại `api://orders`.

### Ma trận minh họa

| Audience | Scope | Kết quả |
|---|---|---|
| `api://orders` | `orders.read` | Có thể đọc order nếu các policy khác pass. |
| `api://orders` | `payments.refund` | Không có quyền cho order read; deny. |
| `api://payments` | `payments.refund` | Có thể refund nếu các policy/approval pass. |
| `api://billing` | `orders.read` | Sai audience cho Orders API; deny. |
| Không có/không xác minh được audience khi API yêu cầu | `orders.read` | Deny theo contract; không đoán resource. |

Một số AS trả `aud` trong introspection response, một số deployment có contract khác. RS phải biết issuer/endpoint tin cậy và audience semantics của AS. Không tự suy audience chỉ từ tên scope.

### Một token nhiều audience

Nếu token được cấp cho nhiều resource, mỗi RS phải kiểm đúng audience của mình. Cân nhắc phát hành token riêng cho từng resource khi giảm blast radius và tách trust boundary quan trọng hơn tiện lợi.

## 11. Scope không thay thế tenant isolation

Không nên tạo hàng nghìn scope như:

```text
tenant-001.orders.read
tenant-002.orders.read
tenant-003.orders.read
```

Tenant là context/partition của dữ liệu và policy. Scope thường mô tả capability, ví dụ `orders.read`; tenant context được xác định bằng issuer/claim/session/workload context đáng tin và được kiểm tại RS.

### Quy tắc multi-tenant

- Tenant context phải đến từ trusted identity/policy layer.
- Không tin `X-Tenant-ID` do Client tự gửi nếu chưa xác minh quyền truy cập.
- Cache/introspection context phải namespace theo issuer/tenant/RS nếu cần.
- Query database phải filter tenant theo server-side context.
- Token của tenant A không được dùng trong tenant B dù scope string giống nhau.
- Scope `admin.users.read` không có nghĩa admin toàn hệ thống; xác định tenant boundary và admin realm.

### Ví dụ

Token:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-001",
  "sub": "user-482"
}
```

RS kiểm `orders.read`, audience và trusted tenant context. Khi truy vấn order, phải áp `tenant_id=tenant-001` và kiểm ownership/visibility. Không dùng scope string làm tenant boundary.

## 12. Scope và resource ownership

Scope là coarse-grained permission. Một token có `orders.read` không có nghĩa subject được đọc mọi order trong database.

Ví dụ:

- `orders.read` cho phép gọi chức năng đọc order.
- Tenant policy giới hạn tập order thuộc tenant.
- Object policy xác định user có thể đọc order cụ thể hay không.
- Data policy có thể ẩn trường nhạy cảm.

Không đưa từng order ID vào scope. Thay vào đó, RS kiểm object ownership/relationship bằng dữ liệu tin cậy.

### Phòng BOLA/IDOR

Mỗi endpoint nhận object identifier phải kiểm quyền trên object sau khi xác minh scope. Đổi `/orders/123` thành `/orders/124` không được mở quyền chỉ vì token có `orders.read`.

## 13. Scope và role: mapping ở đâu?

Role thường mô tả vị trí/nhóm trách nhiệm của user trong một tổ chức; scope mô tả capability được cấp cho token/client khi gọi resource. Có thể dùng role làm input cho AS policy:

```text
user role + client registration + consent + tenant policy
                         |
                         v
                 AS granted scopes
                         |
                         v
                  access token
                         |
                         v
                RS checks scopes
                         |
                         v
          object / business authorization
```

### Không map role một-một một cách mù quáng

`support-agent` không nhất thiết luôn được cấp `orders.cancel`; quyền có thể phụ thuộc tenant, region, case assignment, approval hoặc user training. Đừng để RS tự đoán scope từ role name.

### Role thay đổi sau khi token được cấp

Nếu role/entitlement thay đổi, AS và RS cần policy về thời gian phản ánh thay đổi:

- Revoke token/grant/session liên quan.
- Dùng introspection freshness phù hợp.
- Phát event invalidation nếu có.
- Kiểm các cache ở AS/RS/Gateway.
- Định nghĩa revoke-to-deny SLA.

Token opaque không tự làm mọi role change có hiệu lực tức thời nếu cache hoặc policy không được cập nhật.

## 14. Thiết kế scope cho user-delegated access

Với authorization code, AS có thể kết hợp:

- Client allowed scopes.
- User consent hoặc pre-approved consent.
- Subject entitlements.
- Organization/tenant policy.
- Resource/audience requested.
- Risk/step-up requirements.

Ví dụ user đăng nhập vào support portal:

```text
Client requested:
    orders.read orders.cancel payments.refund

User consent / organization policy:
    orders.read orders.cancel

AS granted:
    orders.read orders.cancel
```

RS chỉ thấy granted scope. Không suy `payments.refund` từ role hoặc requested parameter. Nếu refund yêu cầu step-up, AS/policy cần xác minh điều kiện đó trước khi cấp scope; RS có thể kiểm thêm assurance/authentication context.

## 15. Thiết kế scope cho machine-to-machine

Client Credentials phù hợp khi một workload gọi API bằng identity của chính nó. Scope phải mô tả nhiệm vụ của workload:

| Workload | Scope hợp lý | Scope không cần |
|---|---|---|
| `invoice-exporter` | `invoices.read reports.export` | `payments.refund users.disable` |
| `shipment-worker` | `shipments.read shipments.update` | `admin.users.read` |
| `billing-reconciler` | `payments.read invoices.read` | `payments.initiate` nếu không khởi tạo giao dịch |
| `support-bff` (user delegated) | Theo user/client consent | Không dùng client credentials để giả user. |

### Workload identity

Client ID là identity của workload; client secret/private key/mTLS certificate xác thực workload với AS. Access token scope giới hạn quyền API của workload. Không cấp một `service.admin` token chung cho mọi microservice.

### Tách read và write

Workload báo cáo thường chỉ cần read/export. Nếu chỉ cần đọc dữ liệu, không cấp write chỉ vì cùng service. Nếu worker có nhiệm vụ update trạng thái, cấp đúng action đó và giới hạn audience/resource.

## 16. Scope downscoping và delegation

Một service trung gian không nên chuyển tiếp toàn bộ quyền của token đầu vào nếu downstream chỉ cần một phần.

Ví dụ:

```text
Incoming token:
    aud = api://platform
    scope = orders.read orders.cancel payments.read payments.refund

Downstream service needs:
    aud = api://orders
    scope = orders.read

Delegated/downscoped token:
    aud = api://orders
    scope = orders.read
```

### Nguyên tắc downscope

- Target audience/resource phải được xác định rõ.
- Scope đầu ra là tập con được phép từ subject token/actor/client policy.
- Không tăng scope chỉ vì intermediary có credential mạnh hơn.
- Gắn actor/delegation context nếu flow cần phân biệt user và service.
- Token đầu ra có lifetime phù hợp, thường ngắn theo risk.
- Audit ai tạo token, từ subject token/client nào và cho resource nào.

OAuth Token Exchange (RFC 8693) có thể hỗ trợ delegation/impersonation theo AS implementation. Không giả định mọi AS đều hỗ trợ; kiểm policy và semantics cụ thể.

## 17. Định nghĩa scope catalog có owner

Một scope catalog cần được quản trị như API contract:

| Field | Nội dung |
|---|---|
| Scope name | Tên canonical, ví dụ `orders.cancel`. |
| Description | Capability chính xác và điều gì không bao gồm. |
| Resource owner | Team/domain chịu trách nhiệm. |
| Audience/resource | API có thể enforce scope. |
| Allowed grant types | Authorization Code, Client Credentials, Token Exchange… |
| Eligible clients | Client/workload nào có thể request. |
| Consent behavior | User consent, admin consent hoặc pre-approved. |
| Risk classification | Low/medium/high/critical theo policy. |
| Additional policy | Approval, step-up, tenant, ownership, rate limits. |
| Deprecation/version | Migration window và replacement scope. |
| Audit events | Request, grant, denial, use/revocation theo policy. |

### Description phải tránh mơ hồ

Tốt:

```text
orders.cancel:
    Allows cancellation of an order only when the order is
    in a cancellable state and belongs to the caller's tenant.
    Does not grant refund or cross-tenant access.
```

Không tốt:

```text
orders.manage:
    Full order access.
```

Description không thay enforcement, nhưng giúp client owners, security reviewers và API teams hiểu đúng semantics.

## 18. Policy tại Authorization Server

AS cần quyết định scope được request có thể grant hay không. Một policy review nên kiểm:

1. Client registration có allow scope đó không?
2. Grant type hiện tại có được phép dùng scope đó không?
3. Resource/audience có tương thích không?
4. User đã consent hoặc policy cho phép pre-approval chưa?
5. User/workload có entitlement tương ứng không?
6. Tenant có bật capability không?
7. Scope có cần step-up/approval không?
8. Có policy deny/restriction theo risk, device, network hoặc client state không?
9. Có giới hạn số scope/maximum token lifetime không?
10. Có audit đầy đủ requested/granted/denied reason không?

### Pseudocode quyết định cấp scope

```text
requested = parseScopeParameter(request.scope)

if requested contains duplicate or malformed values:
    reject invalid_request

if requested contains unsupported scope:
    reject invalid_scope

allowed = client.allowedScopes
          intersect grantType.allowedScopes
          intersect subjectOrWorkload.entitlements
          intersect tenant.enabledScopes
          intersect resource.allowedScopes

granted = requested intersect allowed

if policy requires exact requested set and granted != requested:
    reject according to AS contract

if granted is empty and protected access requires explicit scope:
    reject according to AS contract

issue token with granted scopes only
audit requested, granted, denied, client, subject, tenant and resource
```

Đây là mô hình policy; OAuth error mapping và partial-grant behavior phải được định nghĩa nhất quán trong AS contract.

## 19. Introspection response và cách RS đọc scope

Theo RFC 7662, introspection response có thể trả `scope` dưới dạng chuỗi scope phân tách bằng dấu cách. RS cần parse thành tập giá trị chính xác, không dùng substring matching.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "client_id": "support-portal",
  "sub": "user-482",
  "aud": ["api://orders"],
  "exp": 1796472000,
  "iss": "https://id.example.com"
}
```

### Parse chính xác

- Tách theo whitespace theo protocol, chuẩn hóa thành set.
- So sánh scope theo exact, case-sensitive value.
- Không dùng `contains("orders.read")` trên chuỗi vì có thể match nhầm tên khác.
- Scope thiếu/empty không có nghĩa được cấp default quyền.
- Nếu `active` không phải Boolean `true`, không xác thực request.
- Nếu response thiếu trường cần thiết theo AS contract (ví dụ audience bắt buộc), fail closed.

### Ví dụ lỗi substring

Nếu code kiểm `scopeString.contains("orders.read")`, một tên như `legacy.orders.read.all` có thể bị hiểu nhầm. Parse set rồi kiểm `grantedScopes.contains("orders.read")`.

## 20. Resource Server enforce scope

Scope chỉ có ý nghĩa khi RS map scope vào authorization decision tại endpoint/method. Với Spring Security opaque-token support, các scope được map thành authorities dạng `SCOPE_<scope>` theo default behavior.

### Ví dụ method security

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {

    @GetMapping
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    List<OrderView> listOrders() {
        return orderService.listVisibleOrders(currentTenant());
    }

    @PostMapping("/{id}/cancel")
    @PreAuthorize("hasAuthority('SCOPE_orders.cancel')")
    void cancel(@PathVariable String id) {
        orderService.cancelIfAllowed(id, currentTenant(), currentSubject());
    }
}
```

Method authorization kiểm scope; `listVisibleOrders` và `cancelIfAllowed` vẫn phải thực thi tenant/ownership/business policy.

### Ví dụ cấu hình Resource Server

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Endpoint health public ở ví dụ phải chỉ trả trạng thái phù hợp, không lộ metadata hoặc thông tin vận hành nhạy cảm. Introspection URI và RS client credentials được cấu hình riêng bằng secret manager/config an toàn.

### Phân biệt 401 và 403

- Token thiếu, inactive, expired hoặc introspection không thể xác minh: authentication failure; thường map 401 hoặc dependency error theo contract.
- Token active nhưng thiếu scope: authenticated principal không đủ authority; thường trả 403.
- Token có scope nhưng object/tenant policy từ chối: 403 hoặc response privacy-preserving theo API contract.

Không biến AS outage thành “thiếu scope”; giữ error semantics riêng.

## 21. Endpoint policy matrix

Một bảng authorization giúp review scope coverage:

| Route | Required scope | Audience | Tenant/object check | High-risk control |
|---|---|---|---|---|
| `GET /orders` | `orders.read` | `api://orders` | Tenant + visibility filter | Rate limit |
| `GET /orders/{id}` | `orders.read` | `api://orders` | Order ownership | Audit read nếu nhạy cảm |
| `POST /orders` | `orders.create` | `api://orders` | Customer/tenant | Idempotency |
| `POST /orders/{id}/cancel` | `orders.cancel` | `api://orders` | Cancellable state | Audit action |
| `GET /payments/{id}` | `payments.read` | `api://payments` | Merchant/order ownership | Data minimization |
| `POST /payments` | `payments.initiate` | `api://payments` | Merchant/account | Fraud/amount controls |
| `POST /payments/{id}/refund` | `payments.refund` | `api://payments` | Payment ownership/state | Step-up/approval |
| `PATCH /admin/users/{id}` | `admin.users.update` | `api://admin` | Admin tenant/realm | Strong auth + audit |

### Coverage review

Mỗi protected route phải có:

- Required scope rõ ràng.
- Expected audience/resource.
- Tenant/object-level check.
- Error response khi scope thiếu.
- Test positive và negative.
- Owner của policy.

Route không có required scope phải được đánh giá rõ: public, authenticated-only hay bug cấu hình. Không để “authenticated” mặc nhiên có nghĩa “authorized”.

## 22. Scope evolution và backward compatibility

Scope là contract giữa AS, Clients và RS. Đổi semantics một scope đã tồn tại có thể mở rộng quyền cho mọi token/Client đang dùng nó.

### Thêm scope

1. Xác định capability mới và owner.
2. Thêm scope catalog/AS policy.
3. Cấp quyền request cho đúng Clients/grants.
4. Thêm RS enforcement và negative tests.
5. Chỉ phát scope khi consent/entitlement phù hợp.
6. Theo dõi usage/audit trước khi mở rộng rollout.

### Đổi semantics

Không âm thầm đổi `orders.read` từ “đọc order trong tenant” thành “đọc mọi order toàn hệ thống”. Nếu semantics thay đổi đáng kể, tạo scope mới hoặc versioned policy, migrate Clients và retire scope cũ theo thời hạn.

### Deprecate scope

- Ngừng grant mới trước, nếu cần.
- Xác định Clients/tokens còn dùng scope.
- Thông báo owner và migration window.
- Revoke/expire tokens cũ theo risk.
- Bỏ enforcement cũ sau khi usage bằng 0 và tests cập nhật.

### Scope alias/bundle

Nếu AS có bundle như `orders.manage` map sang nhiều scope, định nghĩa expansion tại một nơi và audit canonical granted permissions. Tránh để mỗi RS tự expand alias khác nhau. Bundle không được tự tăng quyền so với catalog.

## 23. Token lifetime và scope risk

Scope nhạy cảm có thể cần token lifetime ngắn hơn hoặc kiểm tra bổ sung. Ví dụ `payments.refund`, `admin.users.update` có thể yêu cầu:

- Access token lifetime ngắn.
- Step-up authentication/assurance context.
- Approval workflow hoặc dual control.
- Sender-constrained token (mTLS/DPoP) nếu phù hợp.
- Audit bắt buộc và anomaly detection.
- Rate/amount limits.
- Revoke-to-deny freshness chặt hơn.

Scope không tự mang theo mọi risk control. AS và RS phải phối hợp policy; không cấp quyền refund chỉ vì token có lifetime ngắn.

## 24. Scope và token introspection cache

Nếu RS cache introspection result, cache entry có thể giữ scope cũ sau khi:

- Token bị revoke.
- Client scope permissions bị thay đổi.
- User role/entitlement bị thu hồi.
- Tenant capability bị disable.
- Scope semantics/policy version đổi.

### Yêu cầu

- Cache TTL không vượt token expiry và revoke freshness policy.
- Invalidation khi token/grant/client/tenant policy thay đổi nếu hệ thống hỗ trợ.
- Cache key tách issuer, RS caller, tenant, audience/resource và token fingerprint khi cần.
- Cache metadata không thay thế authorization/object checks mỗi request.
- Không stale-serve scope nhạy cảm khi AS unavailable nếu policy chưa phê duyệt.

Scope được cache cùng introspection metadata phải được coi là một **authorization decision có thời hạn**, không phải config bất biến.

## 25. Threat model khi thiết kế scope

| Threat | Cách xảy ra | Kiểm soát |
|---|---|---|
| **Over-scoping** | Client xin/được cấp `admin` hoặc `*.write`. | Least privilege, client allowlist, exact grants. |
| **Scope escalation** | Client sửa request/refresh để thêm scope. | AS validates allowed scopes, consent and grant bounds. |
| **Confused deputy** | Service trung gian dùng credential mạnh để gọi thay user. | Downscoping, audience restriction, actor/delegation context. |
| **Audience confusion** | Scope hợp lệ nhưng token gửi sai API. | Exact audience/resource validation. |
| **Tenant crossover** | Scope chung được dùng với tenant header giả. | Trusted tenant context, server-side data filters. |
| **Role drift** | Role đổi nhưng token/cache cũ còn quyền. | Revoke/invalidation/freshness policy. |
| **Scope parsing bug** | Substring/case normalization sai. | Parse exact case-sensitive set; negative tests. |
| **Default-scope escalation** | Scope parameter bị bỏ trống nhưng AS grant tất cả. | Minimal documented defaults or explicit scope requirement. |
| **Refresh escalation** | Refresh request thêm scope mới. | Bound refresh grant to original grant; reauthorize for elevation. |
| **Token theft/replay** | Token bị lộ và dùng trong thời hạn. | Short lifetime, revoke, sender constraint, monitoring. |
| **Stale authorization** | Introspection cache giữ scope sau revoke. | TTL cap, invalidation, revoke-to-deny tests. |
| **Privilege alias drift** | Bundle được mở rộng nhưng Clients không được review. | Versioned catalog, owner and audit. |

## 26. Anti-pattern chọn scope

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Một scope `api.access` cho toàn bộ API. | Không phân biệt read/write/admin. | Capability scopes theo domain/action. |
| Một scope `admin` cho mọi admin endpoint. | Blast radius lớn. | Tách `admin.users.read`, `admin.users.update`, v.v. |
| Dùng role name làm scope trực tiếp. | Role thay đổi theo tổ chức, không phản ánh capability/resource. | Role là input của AS policy; token chứa granted capability. |
| Scope chứa tenant ID hoặc object ID. | Taxonomy phình to và scope không phải object ACL. | Tenant/object context + policy riêng. |
| Không gửi scope nghĩa là grant all. | Scope escalation mặc định. | Minimal default hoặc explicit scope. |
| RS tin requested scope. | Client có thể request quyền chưa được grant. | Enforce granted scope từ trusted introspection. |
| Substring match scope. | Có thể match nhầm scope khác. | Parse exact set, case-sensitive. |
| Mọi grant dùng cùng scope allowlist. | Machine và user grants có rủi ro khác nhau. | Policy theo grant/client/subject/resource. |
| Gộp refund/cancel/delete vào write. | Action nhạy cảm không được tách. | Tách capability có risk khác nhau. |
| Scope thay audience. | Token bị dùng tại resource sai. | Kiểm audience độc lập. |
| Scope thay ownership. | User đọc object của người khác. | Object-level authorization. |
| Bundle scope không có owner/semantics. | Expansion khác nhau giữa AS/RS. | Canonical catalog, central expansion, audit. |
| Mở rộng nghĩa scope cũ âm thầm. | Token cũ có thể nhận quyền mới. | New scope/versioned policy + migration. |
| Cấp scope rộng để chữa 403. | Mở quyền vượt yêu cầu. | Tìm đúng client/consent/registration/policy. |

## 27. Kiểm thử scope end-to-end

Một test plan cần bao phủ AS issuance, introspection và RS enforcement.

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| **S01** | Token có `orders.read`, gọi GET orders. | Cho phép nếu audience/tenant/object policy pass. |
| **S02** | Token chỉ có `orders.read`, gọi cancel. | 403. |
| **S03** | Token có `orders.cancel`, gọi refund. | 403. |
| **S04** | Token có scope đúng nhưng sai audience. | Deny. |
| **S05** | Token active nhưng scope field thiếu cho API protected. | Deny. |
| **S06** | Token inactive, dù scope có đủ. | Authentication failure. |
| **S07** | Client request scope không được allow. | AS trả invalid_scope hoặc contract-defined deny. |
| **S08** | Requested scope rộng hơn granted scope. | RS chỉ enforce granted scope. |
| **S09** | Scope viết hoa khác canonical. | Exact case-sensitive behavior; không tự normalize để grant. |
| **S10** | `orders.read.extra` khi API cần `orders.read`. | Không match bằng substring. |
| **S11** | Không gửi scope. | Minimal default hoặc explicit rejection theo policy. |
| **S12** | Client Credentials xin user-only scope. | AS từ chối. |
| **S13** | Refresh request xin scope lớn hơn grant ban đầu. | AS không nâng scope. |
| **S14** | Tenant A token dùng tenant B context. | Deny. |
| **S15** | Token có scope nhưng không sở hữu order. | Deny object policy. |
| **S16** | User role bị revoke sau issuance. | Revoke/invalidation/freshness policy được áp dụng. |
| **S17** | `payments.refund` cần step-up nhưng assurance thiếu. | Deny. |
| **S18** | Delegated token downscope sang Orders API. | Chỉ `orders.read`, đúng audience. |
| **S19** | Scope bundle expansion thay đổi. | Version/policy migration và audit rõ. |
| **S20** | Introspection cache giữ scope sau revoke. | Token bị deny trong revoke freshness SLA. |
| **S21** | AS 503/timeout. | Không tạo authority/principal mới; fail closed. |
| **S22** | RS caller không có quyền introspect. | AS 401/403 được phân loại riêng; không báo token thiếu scope. |
| **S23** | API route mới không có scope mapping. | Test/config review phát hiện trước release. |
| **S24** | Token scope có whitespace/duplicate values. | Parser chuẩn hóa an toàn, exact set semantics. |

### Test matrix theo lớp

- **AS unit tests:** scope parser, allowlist, default scope, grant-type policy, consent, downscoping.
- **AS integration tests:** token issuance/refresh/token exchange, granted scope response, introspection metadata.
- **RS unit tests:** exact scope mapping, audience and tenant checks, method authorization.
- **RS integration tests:** real filter chain with synthetic introspection responses.
- **Security tests:** over-scope, cross-tenant, confused deputy, stale cache, revoked token.
- **Contract tests:** canonical scope names, error semantics, metadata and deprecation compatibility.

## 28. Ví dụ review scope request và token

### Request

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=invoices.read%20reports.export
```

### Token response minh họa

```json
{
  "access_token": "<opaque-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoices.read reports.export"
}
```

### Introspection minh họa

```json
{
  "active": true,
  "scope": "invoices.read reports.export",
  "client_id": "invoice-exporter",
  "aud": ["api://reporting"],
  "exp": 1796472000
}
```

RS `api://reporting` chỉ cho phép export nếu route có yêu cầu `reports.export`, token còn active/exp hợp lệ, tenant/resource policy pass và workload identity đúng. Scope `invoices.read` không tự cấp quyền gọi Payments API.

Các giá trị token, client, subject, expiry và host ở ví dụ là giả lập.

## 29. Checklist chọn scope cho một API mới

### Capability

- [ ] Scope mô tả resource/action cụ thể?
- [ ] Các thao tác có risk/approval khác nhau đã được tách?
- [ ] Không dùng `all`, `admin`, `manage` hoặc `write` mơ hồ?
- [ ] Không tạo scope theo từng user, tenant ID, record ID hoặc field không cần thiết?

### AS grant policy

- [ ] Client registration allowlist được scope?
- [ ] Grant type có được phép dùng scope?
- [ ] User consent/subject entitlement hoặc workload policy được kiểm?
- [ ] Requested và granted scope được phân biệt?
- [ ] Default scope tối thiểu và được audit?
- [ ] Refresh/token exchange không tăng quyền vượt grant/subject token?

### Resource boundaries

- [ ] Audience/resource được xác minh độc lập?
- [ ] Tenant context đến từ nguồn tin cậy?
- [ ] Object ownership/business policy vẫn được kiểm?
- [ ] Delegation/downscoping có target audience và actor rõ?

### RS enforcement

- [ ] Endpoint/method có required scope rõ?
- [ ] Scope parse exact/case-sensitive?
- [ ] Thiếu scope trả deny?
- [ ] Token inactive/expired và AS dependency error được phân loại?
- [ ] Cache không giữ scope quá freshness/revocation policy?
- [ ] DPoP/mTLS proof được kiểm riêng nếu áp dụng?

### Lifecycle

- [ ] Scope catalog có owner, description, risk và allowed clients?
- [ ] Có quy trình thêm/deprecate/đổi semantics?
- [ ] Có audit requested/granted/denied và scope usage?
- [ ] Có positive/negative/tenant/refresh/revocation tests?

## 30. Câu hỏi ôn tập

**1. Scope trả lời câu hỏi nào?**  
Scope mô tả nhóm capability mà access token được cấp để gọi resource, ví dụ `orders.read`.

**2. Scope khác audience thế nào?**  
Scope nói được làm gì; audience nói token dành cho API/resource nào. Cả hai phải được kiểm độc lập.

**3. Scope có thay thế role không?**  
Không. Role có thể là input của AS policy; granted scope là capability được ủy quyền cho token. RS vẫn áp dụng policy bổ sung.

**4. Vì sao `orders.read` không đủ để đọc mọi order?**  
Vì scope chỉ là coarse-grained permission; tenant, ownership, visibility và object policy vẫn giới hạn từng record.

**5. Requested scope có đồng nghĩa granted scope không?**  
Không. AS kiểm client, grant, subject/consent, tenant/resource policy và quyết định tập thực tế.

**6. Khi Client không gửi scope, AS nên làm gì?**  
Áp dụng default scope tối thiểu đã công bố hoặc yêu cầu explicit scope theo policy; không mặc định grant all.

**7. Client Credentials scope khác user-delegated scope ở đâu?**  
Client Credentials đại diện workload/client, không có resource owner user; quyền phải dựa trên client/workload registration và policy.

**8. Refresh token có thể nâng scope không?**  
Không vượt quyền grant ban đầu. Muốn tăng quyền phải thực hiện authorization/consent phù hợp.

**9. Vì sao không đưa tenant ID vào scope?**  
Scope biểu diễn capability ổn định; tenant là security/data context cần xác minh riêng và áp vào query/object policy.

**10. Vì sao substring matching scope nguy hiểm?**  
Tên gần giống có thể match nhầm; phải parse thành tập scope exact, case-sensitive.

**11. Vì sao một service trung gian nên downscope token?**  
Để downstream chỉ nhận capability và audience cần thiết, giảm blast radius và tránh confused deputy.

**12. Khi scope semantics thay đổi, vì sao cần version/migration?**  
Token cũ và Clients cũ có thể tiếp tục dùng scope cùng tên; đổi nghĩa âm thầm có thể mở rộng quyền ngoài ý muốn.

**Ghi nhớ cốt lõi:** Chọn scope bằng cách bắt đầu từ capability của API và rủi ro nghiệp vụ, sau đó cấp **tập quyền nhỏ nhất** phù hợp với Client, grant, subject/workload, tenant và resource. AS quyết định granted scope; introspection chuyển quyết định đó tới RS; RS kiểm tra exact scope cùng audience, expiry, tenant và object policy. Scope không phải role, không phải audience, không phải ACL của từng record. Một taxonomy rõ, có owner, least privilege và test negative đầy đủ giúp opaque token vừa dễ vận hành vừa giới hạn được blast radius khi credential bị lộ.

## 31. Tài liệu tham khảo chính thức

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.3 (Access Token Scope)](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP API Security Top 10 — Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/)
