# Chọn audience cho opaque access token

## Mục tiêu học tập

Bài **“Chọn audience”** thuộc chương **“Thiết kế token security”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** hướng dẫn xác định Resource Server nào được phép nhận và sử dụng một opaque access token trong OAuth 2.0. Audience là ranh giới quan trọng giữa một credential còn hiệu lực và một credential được phép dùng tại đúng API.

Opaque token thường không chứa claims mà Resource Server có thể tự đọc. Resource Server (RS) gọi Authorization Server (AS) qua Token Introspection để nhận trạng thái và metadata đã được AS xác minh. Vì vậy, thiết kế audience phải bao phủ cả **yêu cầu resource khi cấp token, AS authorization policy, metadata introspection, RS validation, cache isolation và domain authorization**.

Sau bài này, người học có thể:

- Phân biệt audience, resource indicator, scope, issuer, subject và client identity.
- Thiết kế identifier chuẩn cho từng Resource Server/API.
- Dùng tham số `resource` theo RFC 8707 khi AS hỗ trợ, và hiểu AS mới là bên quyết định token được cấp cho resource nào.
- Thiết kế opaque token issuance gắn với đúng audience và kiểm tra metadata `aud` qua RFC 7662 introspection.
- Hiểu vì sao `active: true` không đồng nghĩa token hợp lệ cho mọi API.
- Xử lý `aud` dạng string hoặc array theo AS–RS contract, kiểm tra exact match và từ chối metadata thiếu/sai kiểu.
- Quyết định single-audience hay multi-audience, tách token theo resource và dùng token exchange khi cần delegation.
- Phân biệt audience với scope, tenant và object-level authorization.
- Cô lập cache theo issuer, token identity, resource context và policy; tránh cross-resource privilege bleed.
- Tích hợp audience validation vào Spring Security `OpaqueTokenIntrospector`.
- Kiểm thử cross-resource replay, confused deputy, multi-tenant, token exchange, revocation và AS outage.
- Xây dựng checklist và runbook khi token được phát sai audience hoặc RS chấp nhận nhầm.

> **Nguyên tắc cốt lõi:** Audience trả lời câu hỏi **“token này dành cho Resource Server nào?”**; scope trả lời **“token cho phép loại hành động nào?”**. Một opaque token có `active: true` nhưng không có audience phù hợp với API hiện tại phải bị từ chối.

## 1. Audience là gì?

### 1.1. Audience xác định intended recipient

Trong access-token security, audience (`aud`) biểu thị resource server hoặc nhóm resource server mà token được phát hành để sử dụng. RS cần kiểm tra token được cấp cho chính resource đó trước khi thực thi request.

Ví dụ hệ thống có:

- `orders-api`: đọc và cập nhật đơn hàng.
- `payments-api`: tạo giao dịch và truy vấn thanh toán.
- `inventory-api`: đọc và điều chỉnh tồn kho.
- `profile-api`: truy cập hồ sơ người dùng.

Token dành cho `orders-api` không tự động có quyền truy cập `payments-api`, kể cả khi:

- Token vẫn còn hạn.
- AS trả `active: true`.
- Subject là người dùng hợp lệ.
- Client đã xác thực đúng với AS.
- Token có một scope tên gần giống quyền của API khác.

Audience tạo ranh giới resource; scope tạo ranh giới permission bên trong resource đó.

### 1.2. Audience không phải danh tính người dùng

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Issuer (`iss`) | Ai phát hành token? | `https://auth.example.test` |
| Subject (`sub`) | Token đại diện cho ai/chủ thể nào? | `user-42` |
| Client ID | Client nào nhận token? | `orders-web` |
| Audience (`aud`) | Token dành cho resource nào? | `orders-api` |
| Scope | Token được phép làm hành động nào? | `orders:read` |
| Tenant | Context dữ liệu/khách hàng nào? | `tenant-17` |
| Expiration (`exp`) | Token hết hạn lúc nào? | Unix timestamp |
| Token state | AS hiện coi token active không? | `active: true/false` |

Không dùng `sub`, `client_id` hoặc tenant ID thay cho audience. Một user hoặc Client có thể truy cập nhiều APIs với quyền và token khác nhau.

### 1.3. Audience không phải endpoint introspection

Introspection endpoint là endpoint RS gọi để hỏi AS về token. Audience là resource nhận access token. Hai giá trị có thể cùng thuộc một hệ thống nhưng không được nhầm:

~~~text
AS introspection endpoint:
https://auth.example.test/oauth2/introspect

Resource audience:
https://api.example.test/orders
~~~

RS gọi introspection endpoint của AS bằng credential của RS; sau đó RS xác minh audience trong metadata token theo contract.

### 1.4. Vì sao opaque token vẫn cần audience?

Opaque token không cho RS tự decode claims, nhưng không loại bỏ resource restriction. Nếu RS chỉ kiểm `active: true`, một token còn active có thể bị replay sang API khác.

Ví dụ:

~~~text
Token O:
  active = true
  aud = payments-api
  scope = payments:read

Request:
  GET https://orders-api.example.test/orders
~~~

`orders-api` phải từ chối token vì audience không khớp, kể cả khi `payments-api` và `orders-api` cùng dùng một AS.

## 2. Audience trong OAuth 2.0 và Resource Indicators

### 2.1. OAuth 2.0 không buộc mọi token response có trường `aud`

OAuth 2.0 core định nghĩa access token như credential đại diện authorization được cấp; cách biểu diễn token phụ thuộc AS. RFC 7662 định nghĩa introspection response, trong đó `active` là thành phần cốt lõi; các metadata như `aud`, `scope`, `client_id`, `sub`, `exp` có thể được AS cung cấp theo profile và policy.

Vì vậy:

- Không giả định mọi opaque token introspection response luôn có `aud`.
- Không suy audience từ hostname request hoặc Client ID.
- Không tự thêm audience dựa vào query/header do Client gửi.
- Phải thống nhất AS–RS contract về field, type, semantics và missing-field behavior.
- Nếu RS cần audience để bảo vệ resource, thiếu metadata phải được xử lý như lỗi xác minh hoặc cần một binding thay thế được thiết kế và kiểm thử rõ ràng.

### 2.2. RFC 8707 Resource Indicators

RFC 8707 định nghĩa tham số `resource` để Client chỉ ra resource server mà access token dự kiến được sử dụng. Ví dụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

`resource` giúp AS hiểu token được yêu cầu cho resource nào. AS vẫn phải:

1. Xác thực Client/authorization grant.
2. Kiểm tra Client được phép yêu cầu resource đó.
3. Kiểm tra user/grant/consent/policy nếu có.
4. Cấp token với quyền phù hợp và ràng buộc resource.
5. Trả metadata/token response theo contract.
6. Cho RS introspect và kiểm audience tương ứng.

Tham số `resource` là **yêu cầu của Client**, không phải bằng chứng Client có quyền truy cập resource đó.

### 2.3. Resource URI và audience identifier

Resource indicator thường là URI định danh resource. Audience trong token có thể là URI hoặc một identifier theo profile AS. Cần thống nhất:

- Giá trị canonical.
- Có phân biệt chữ hoa/chữ thường không.
- Trailing slash có ý nghĩa không.
- Có cho phép aliases/legacy identifiers không.
- Scheme/host/path thay đổi có làm đổi resource identity không.
- Có nhiều audience không và RS xử lý thế nào.

Không tự normalize URI bằng cách lower-case toàn bộ path hoặc xóa trailing slash nếu contract chưa quy định; điều đó có thể làm hai resource khác nhau bị coi là một.

### 2.4. Chọn một định danh ổn định

Ví dụ catalog audience:

| Resource Server | Audience identifier | Mô tả |
|---|---|---|
| Orders API | `https://api.example.test/orders` | Quản lý đơn hàng. |
| Payments API | `https://api.example.test/payments` | Thanh toán. |
| Inventory API | `https://api.example.test/inventory` | Tồn kho. |
| Profile API | `https://api.example.test/profile` | Hồ sơ. |

Các giá trị là ví dụ minh họa. Trong hệ thống thật, audience nên ổn định qua deployment/region và không thay đổi chỉ vì load balancer hostname hoặc internal pod address thay đổi.

### 2.5. Không dùng wildcard audience tùy tiện

Các thiết kế như:

~~~text
aud = *
aud = all-apis
aud = internal
aud = platform
~~~

có thể mở rộng blast radius đáng kể. Nếu một token được chấp nhận bởi mọi RS, audience không còn thực hiện tốt nhiệm vụ resource isolation.

Nếu có gateway hoặc API family cần shared audience, phải xác định chính xác trust boundary, shared resource policy, downstream authorization, token forwarding rules và threat model. Không dùng wildcard chỉ để tránh quản lý nhiều resource identifiers.

## 3. Thiết kế resource catalog và audience naming

### 3.1. Audience phải có owner

Mỗi audience identifier cần gắn với:

- Resource Server/service owner.
- API domain và môi trường.
- Issuer/AS được trust.
- Scope namespace.
- Token lifetime/risk tier.
- Client registrations được phép yêu cầu.
- Introspection profile.
- Rotation/deprecation policy.
- Contact/on-call khi cấp sai audience.

Không để nhiều team tự đặt tên audience gần giống nhau mà không có catalog hoặc governance.

### 3.2. Tách environment

Không dùng cùng audience cho staging và production nếu điều đó có thể khiến token test được chấp nhận tại production. Ví dụ:

~~~text
https://staging-api.example.test/orders
https://api.example.test/orders
~~~

RS production phải reject token dành cho staging, dù cùng issuer hoặc subject.

### 3.3. Tách resource identity khỏi network address

Không dùng pod IP, ephemeral DNS hoặc region-specific node address làm audience. Audience định danh logical resource/API; routing tới instance/region là vấn đề hạ tầng.

Nếu mỗi region là security boundary riêng, có thể cần audience riêng theo region hoặc resource partition. Quyết định phải thể hiện trong authorization policy và failover plan.

### 3.4. Naming convention

Một convention hữu ích:

~~~text
https://api.example.test/<resource-name>
~~~

hoặc một stable URN/identifier nếu AS và RS thống nhất. Điều quan trọng là uniqueness, stability, ownership và exact-match semantics; không phải dùng URI bằng mọi giá.

### 3.5. Không reuse audience giữa các API có trust khác nhau

Nếu `orders-api` và `payments-api` có data classification, team ownership hoặc privilege boundary khác nhau, nên dùng audience riêng. Chỉ share audience khi chúng thực sự là một logical resource boundary với policy thống nhất và được threat-model review.

## 4. Gắn audience vào quá trình cấp token

### 4.1. Client yêu cầu resource, AS quyết định quyền

Một Client có thể gửi resource indicator để xin token cho một API:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders:read&
resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

AS không được cấp token chỉ vì Client tự khai một resource URI. AS cần kiểm tra:

- Client registration có được phép truy cập resource không.
- Grant/subject/consent có quyền tới resource không.
- Scope được yêu cầu có hợp lệ với resource không.
- Resource identifier có nằm trong registry/allowlist không.
- Policy có yêu cầu sender constraint, tenant restriction hoặc step-up không.
- Token lifetime và token class có phù hợp risk không.

### 4.2. Requested scope và requested resource là hai chiều độc lập

Ví dụ:

~~~text
resource = https://api.example.test/orders
scope    = orders:read
~~~

Resource chỉ ra nơi token được dùng; scope chỉ ra permission được yêu cầu. Client xin `orders:write` không làm token có audience payments. Client xin resource payments cũng không tự có `payments:write`.

AS có thể giảm scope, từ chối resource hoặc yêu cầu consent/policy bổ sung. RS phải enforce kết quả AS thực sự cấp, không tin scope/resource request do Client gửi.

### 4.3. AS issuance policy minh họa

Pseudo-policy:

~~~text
if client is not allowed to request resource:
    deny token request

if requested_resource not in registered_resources:
    deny token request

granted_scopes = intersection(
    requested_scopes,
    client_allowed_scopes,
    subject_or_grant_allowed_scopes,
    resource_allowed_scopes
)

if granted_scopes is empty:
    deny or issue according to explicit grant policy

issue opaque token bound to:
    issuer
    resource audience
    granted scopes
    client/subject/grant context
    expiry
    sender constraint (if required)
~~~

Đây là mô hình policy minh họa; AS implementation có thể biểu diễn state theo schema riêng. Điểm bắt buộc là token được bind với resource đã được AS authorize.

### 4.4. Token response không cần lộ cấu trúc opaque

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Token string không cho Client suy audience bằng cách decode. Client không nên tự ghi nhớ resource indicator như bằng chứng token thật sự được cấp cho resource đó; AS và RS cần có authoritative metadata/introspection contract.

### 4.5. Authorization Code và Client Credentials

Với Authorization Code + PKCE, resource indicator/requested audience phải phù hợp với user consent, client registration và authorization policy. Với Client Credentials, AS kiểm service Client và allowed resources/scopes. Hai grant có subject semantics khác nhau nhưng đều cần resource restriction.

Không mặc định `client_id` là audience. Client là caller/requesting party; audience là resource nhận token.

## 5. Introspection response và audience contract

### 5.1. RFC 7662 response

Một introspection response có thể có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://api.example.test/orders"],
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "exp": 1893492600
}
~~~

Ví dụ là AS profile minh họa. RFC 7662 định nghĩa `active` và các metadata có thể được trả về; không giả định mọi AS luôn trả đầy đủ `iss`, `aud`, `scope`, `sub` hoặc `exp`.

### 5.2. AS–RS contract phải nói rõ field bắt buộc

Đối với mỗi resource:

| Field | Cần thống nhất |
|---|---|
| `active` | Boolean, semantics inactive/unknown/expired/revoked theo AS policy. |
| `aud` | Bắt buộc hay được ràng buộc qua resource-specific endpoint/caller; string hay array. |
| `iss` | Có trả không; issuer nào được trust; exact comparison. |
| `scope` | String space-delimited hay custom list; mapping authority. |
| `exp` | Unix seconds hay representation khác; clock skew. |
| `client_id` | Client identity và allowed client classes. |
| `sub` | Subject semantics; user/service identity. |
| Tenant metadata | Trusted source, type, allowed tenant context. |
| Token type | Access token vs refresh/other token class. |
| Sender binding | DPoP/mTLS confirmation data nếu profile dùng. |

Nếu RS cần `aud` nhưng AS không trả, hai bên phải bổ sung profile/claim hoặc resource-specific validation binding. Không được mặc định `active:true` tương đương audience match.

### 5.3. Active không đồng nghĩa authorized

RS cần kiểm ít nhất:

1. Introspection response được lấy từ trusted AS qua authenticated TLS connection.
2. `active` đúng Boolean `true`.
3. Issuer/trust context hợp lệ.
4. Audience bao gồm chính resource đang xử lý.
5. Token chưa hết hạn theo thời gian hiện tại và clock policy.
6. Scope đủ cho action.
7. Tenant/sender constraints phù hợp nếu có.
8. Domain/object authorization cho resource record.

Ví dụ token `active:true`, `aud=payments-api`, `scope=payments:read` không được phép đọc orders.

### 5.4. Không suy audience từ caller authentication

RS caller authentication xác định **RS nào đang gọi introspection**. Nó không nhất thiết chứng minh token được cấp cho chính RS đó, trừ khi AS profile explicitly binds introspection caller/resource và kiểm tra binding đó. Cần tránh một introspection credential có quyền hỏi mọi token rồi trả active:true cho mọi RS mà không giới hạn resource.

### 5.5. Introspection visibility và token privacy

AS có thể hạn chế metadata trả về tùy introspection caller. Nếu response chỉ trả `active`, RS cần một thiết kế khác để bảo đảm resource binding. Nếu AS trả `aud` và tenant metadata, chỉ trả cho RS có quyền cần thiết; không log raw introspection response vì có thể chứa PII/permissions.

## 6. Quy tắc validation audience tại Resource Server

### 6.1. Xác định expected audience từ cấu hình tin cậy

Mỗi RS phải có expected audience do deployment/security configuration cung cấp:

~~~yaml
security:
  oauth2:
    resourceserver:
      opaque:
        expected-audience: https://api.example.test/orders
~~~

Đây là YAML ứng dụng minh họa, không phải field chuẩn Spring Boot. Giá trị không được lấy từ query parameter, request header do Client tự gửi, Host header chưa trust hoặc token chưa verify.

### 6.2. Exact match

Nếu AS trả audience là URI canonical, RS nên so sánh theo contract exact-match. Không tự động:

- Bỏ scheme `https`.
- Lower-case toàn bộ path.
- Xóa trailing slash.
- Chấp nhận substring/contains.
- Chấp nhận suffix/prefix.
- Resolve DNS để coi hai hostnames là một.
- Cho phép wildcard.

Ví dụ:

| Expected audience | Token audience | Kết quả |
|---|---|---|
| `https://api.example.test/orders` | `https://api.example.test/orders` | Match. |
| `https://api.example.test/orders` | `https://api.example.test/payments` | Reject. |
| `https://api.example.test/orders` | `https://api.example.test/orders/` | Reject nếu contract không khai báo alias. |
| `https://api.example.test/orders` | `http://api.example.test/orders` | Reject. |
| `https://api.example.test/orders` | `https://staging-api.example.test/orders` | Reject. |
| `https://api.example.test/orders` | `https://api.example.test/orders-admin` | Reject. |

### 6.3. `aud` là string hoặc array

Theo token/introspection profile, audience có thể được biểu diễn thành một string hoặc một array. RS cần parser strict:

- Nếu string: so sánh exact value.
- Nếu array: chỉ chấp nhận array hợp lệ gồm các strings; expected audience phải là một phần tử đúng.
- Nếu null, missing, empty, number, object hoặc array có phần tử sai type: reject hoặc báo metadata contract failure.
- Không gọi `toString()` trên arbitrary object rồi so sánh.
- Không dùng regex rộng để match host/path.

### 6.4. Multi-audience policy

Nếu token có nhiều audience, RS có thể kiểm membership theo contract; nhưng cần đánh giá blast radius. Token chứa cả `orders-api` và `payments-api` có thể bị replay tới cả hai APIs nếu mỗi RS chấp nhận membership.

Mặc định nên phát token cho một resource/audience cụ thể. Multi-audience chỉ phù hợp khi nhiều endpoints thực sự thuộc cùng một trust boundary, quyền được review và không thể tách token hợp lý.

### 6.5. Missing audience là lỗi bảo mật

Nếu RS yêu cầu audience nhưng introspection response không có field đó:

- Không suy audience từ URL request.
- Không lấy từ Client ID.
- Không assume `active:true` là đủ.
- Không tự dùng default audience.
- Không cho phép token chỉ vì scope trùng tên.
- Emit metadata-contract error và alert.
- Reject request theo fail-closed policy.

Một ngoại lệ chỉ được chấp nhận khi AS/RS contract có resource-specific introspection binding khác được xác minh, ví dụ một introspection endpoint/caller identity chỉ trả active cho một resource cụ thể. Binding phải được enforce ở AS, không chỉ là comment trong RS config.

### 6.6. Audience mismatch và HTTP response

Với Bearer token không hợp lệ cho resource hiện tại, RS thường trả 401 `invalid_token` theo RFC 6750 semantics. Nếu token hợp lệ cho resource nhưng scope không đủ, trả 403 `insufficient_scope` theo API/error policy. Không tiết lộ metadata audience nội bộ cho caller ngoài mức cần thiết.

## 7. Audience khác scope như thế nào?

### 7.1. Hai trục authorization

| Token | Audience | Scope | Kết quả tại Orders API |
|---|---|---|---|
| A | orders-api | orders:read | Có thể đọc nếu domain policy pass. |
| B | orders-api | orders:write | Có thể ghi nếu domain policy pass. |
| C | payments-api | payments:read | Reject vì audience sai. |
| D | orders-api | payments:read | Audience đúng nhưng scope không cấp quyền Orders. |
| E | orders-api | orders:read payments:write | Chỉ quyền Orders phù hợp được dùng; scope lạ không tạo quyền Payments. |
| F | orders-api | *(empty)* | Reject/deny theo contract; không tự cấp default scope. |

### 7.2. Scope không sửa được audience sai

Một token có `orders:read` nhưng audience `payments-api` không được dùng ở `orders-api`. Scope chỉ có nghĩa trong resource context mà token được cấp. Không để RS bỏ audience check vì scope có tên trùng API.

### 7.3. Audience đúng không làm scope tự động hợp lệ

Token audience `orders-api` nhưng chỉ có `orders:read` không được phép `POST /orders` nếu endpoint yêu cầu `orders:write`. RS phải kiểm authority theo route/action; không dùng `authenticated()` làm authorization đầy đủ.

### 7.4. Scope namespace

Dùng namespace rõ:

~~~text
orders:read
orders:write
payments:read
payments:refund
inventory:read
inventory:adjust
~~~

Mỗi RS chỉ map scopes liên quan resource. Nếu một token multi-audience được phép, cần mô tả scope namespace và semantics cho từng resource, không để cùng một tên scope có nghĩa khác nhau giữa APIs.

### 7.5. Object-level authorization

Audience và scope vẫn chưa đủ để cho phép mọi record. Ví dụ `orders:read` không có nghĩa user-42 được đọc mọi order trong mọi tenant. RS tiếp tục kiểm subject/tenant/ownership/relationship/ABAC policy tại business layer.

## 8. Single-audience, multi-audience và token exchange

### 8.1. Single-audience token

Một token cho một RS:

~~~text
Token O1:
  aud = orders-api
  scope = orders:read

Token P1:
  aud = payments-api
  scope = payments:read
~~~

Ưu điểm:

- Giảm cross-resource replay.
- Scope và audience mapping đơn giản.
- Cache isolation rõ.
- Token leak có blast radius hẹp hơn.
- Dễ revoke và audit theo resource.

Nhược điểm là Client có thể cần nhiều access tokens khi gọi nhiều APIs. Đây thường là trade-off đáng chấp nhận với high-value resources.

### 8.2. Multi-audience token

Một token có nhiều resource recipients:

~~~json
{
  "active": true,
  "aud": [
    "orders-api",
    "inventory-api"
  ],
  "scope": "orders:read inventory:read"
}
~~~

Chỉ dùng khi AS policy và resource boundary cho phép. Mỗi RS vẫn phải exact-match audience của chính mình và enforce scope riêng. Một RS không được suy quyền của RS khác từ việc token có nhiều audience.

### 8.3. Token forwarding là rủi ro

Anti-pattern:

~~~text
Client -> Orders API with token aud=orders-api
Orders API -> Payments API forwards the same token
~~~

`payments-api` phải reject token nếu audience chỉ là `orders-api`. Orders không được tự ý forward credential của caller sang downstream resource.

### 8.4. Token exchange

Nếu Orders cần gọi Payments thay mặt user, có thể dùng OAuth Token Exchange theo RFC 8693 nếu AS hỗ trợ:

~~~text
Original token:
  aud = orders-api
  scope = orders:read

Orders authenticates to AS and requests exchanged token:
  subject_token = original token
  audience = payments-api
  scope = payments:read (only if delegated policy permits)

Exchanged token:
  aud = payments-api
  scope = payments:read
~~~

AS phải kiểm subject token, actor/client, delegation policy, requested audience và scope; không cấp quyền vượt grant gốc. RS Payments chỉ chấp nhận exchanged token có audience phù hợp.

### 8.5. Token exchange không phải token copy

Token exchange tạo credential mới theo policy AS. Không copy `Authorization` header vào mọi downstream requests; không tạo opaque token mới bằng cách lưu raw token cũ dưới key khác; không tự sửa audience metadata ở gateway.

### 8.6. Chọn giữa nhiều tokens và token exchange

| Tình huống | Hướng cân nhắc |
|---|---|
| Client trực tiếp gọi 3 APIs độc lập | Xin token riêng theo từng resource. |
| Backend gọi downstream thay mặt user | Token exchange/delegation nếu AS hỗ trợ. |
| APIs thuộc cùng một resource boundary | Có thể xem xét multi-audience sau threat review. |
| Payment/admin và read-only APIs khác risk | Tách audience và token. |
| Gateway chỉ forward request | Giữ token dành đúng downstream resource hoặc exchange theo policy. |
| Không có AS delegation support | Thiết kế service identity riêng hoặc không forward user token. |

## 9. Tích hợp audience validation với Spring Security

### 9.1. Default opaque introspection chưa thay thế toàn bộ resource policy

Spring Security Resource Server có hỗ trợ opaque token introspection. Introspector xác thực token qua AS và tạo principal/authorities. Ứng dụng vẫn cần kiểm tra audience theo AS–RS contract nếu resource restriction là yêu cầu.

Không giả định mọi phiên bản Spring Security tự biết expected audience của từng API. Hãy kiểm tra behavior/version đang dùng và thêm validator rõ ràng nếu chưa có.

### 9.2. Decorator cho OpaqueTokenIntrospector

Ví dụ decorator kiểm exact audience, hỗ trợ metadata `aud` dạng string hoặc collection:

~~~java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceValidatingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceValidatingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = this.delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean matches = false;

        if (aud instanceof String value) {
            matches = this.expectedAudience.equals(value);
        } else if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String audienceValue)) {
                    throw new OAuth2IntrospectionException(
                            "Introspection audience metadata has an invalid type");
                }
                if (this.expectedAudience.equals(audienceValue)) {
                    matches = true;
                }
            }
        }

        if (!matches) {
            throw new OAuth2IntrospectionException(
                    "Token audience is missing or does not match this resource");
        }

        return principal;
    }
}
~~~

Đây là ví dụ Java dùng API Spring Security Servlet Resource Server; kiểm tra constructor/API theo version thực tế. Decorator giữ nguyên principal và authorities do delegate trả về. Exception không chứa raw token, token fingerprint hoặc toàn bộ introspection response.

### 9.3. Cấu hình decorator

Ví dụ wiring khái niệm:

~~~java
@Bean
OpaqueTokenIntrospector ordersIntrospector(
        OpaqueTokenIntrospector asIntrospector,
        @Value("${security.oauth2.resourceserver.opaque.expected-audience}")
        String expectedAudience) {

    return new AudienceValidatingOpaqueTokenIntrospector(
            asIntrospector,
            expectedAudience);
}
~~~

Trong ứng dụng thật, `asIntrospector` cần được cấu hình với introspection URI, authenticated RS client và TLS trust. Không tạo hai bean cùng type gây vòng lặp/dependency ambiguity; có thể đặt tên riêng cho delegate và wrapper.

### 9.4. Resource Server authorization

~~~java
@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        @Qualifier("ordersIntrospector")
        OpaqueTokenIntrospector introspector) throws Exception {

    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

Audience decorator xác minh resource recipient; authorization rules xác minh scope/action. Business layer tiếp tục kiểm tenant, order ownership và object policy. Cấu hình production cần xem xét CSRF/CORS, statelessness, session, exception handling và public endpoints.

### 9.5. Một introspector cho mỗi resource

Nếu một deployment phục vụ nhiều logical resources, mỗi route/resource cần expected audience riêng. Có thể:

- Tách service/FilterChain theo resource.
- Dùng resolver/manager có policy mapping rõ.
- Dùng separate AS client/endpoint nếu AS profile yêu cầu.
- Giữ một introspector chung nhưng audience validator riêng theo trusted route.

Không lấy expected audience từ request parameter hoặc header do caller tự chọn. Nếu route mapping không xác định rõ resource, thiết kế API boundary trước.

### 9.6. Test audience decorator

Unit tests tối thiểu:

- `aud` string exact match.
- `aud` array chứa expected audience.
- `aud` array không chứa expected audience.
- `aud` missing/null.
- `aud` empty array.
- `aud` number/object.
- `aud` array có non-string element.
- Trailing slash/case/HTTP vs HTTPS mismatch.
- Delegate báo inactive hoặc technical failure.
- Exception/log không chứa token.

## 10. Cache audience và introspection metadata đúng cách

### 10.1. Cache phải giữ resource binding

Một introspection cache entry không chỉ là “token active”. Nó là kết quả xác minh trong context cụ thể:

- Trusted issuer/AS.
- Token identity (dùng safe keyed fingerprint trong cache key nếu cần, không log raw token).
- Introspection caller/authorization context.
- Resource/audience context.
- Metadata profile/version.
- Expiration và freshness deadline.
- Revocation/invalidation generation nếu có.

Nếu cùng token được introspect bởi `orders-api` và `payments-api`, không được dùng kết quả audience của Orders để authorize Payments.

### 10.2. Cache key không được chỉ là subject hoặc Client ID

Không dùng `sub`, `client_id`, tenant ID hoặc scope name làm token identity. Một subject có thể có nhiều tokens khác audience/scope/expiry/revocation state. Cache theo subject dễ làm privilege bleed giữa tokens.

### 10.3. Cache TTL bị giới hạn bởi exp và revoke SLO

Positive cache entry cần hard expiry:

~~~text
cache_deadline = min(
    introspection_time + configured_ttl,
    token_expiration,
    revocation_freshness_deadline
)
~~~

Nếu AS không trả `exp`, phải có token lifetime/freshness contract thay thế; không cache vô hạn. Không reset hard deadline khi cache hit (tránh sliding TTL kéo dài trạng thái active).

### 10.4. Negative cache và technical errors

- AS trả HTTP 200 với `active:false`: có thể negative-cache trong TTL ngắn theo policy.
- AS timeout/connection failure/5xx/429: technical error, không chuyển thành `active:false`.
- AS caller 401/403: lỗi credential/authorization của RS, không phải token inactive.
- Malformed response/missing required audience: metadata-contract failure.
- Không cache technical failure như invalid token; alert và giữ fail-closed behavior.

### 10.5. Cache invalidation và revoke

Nếu AS hỗ trợ revoke events, event phải authenticated, versioned, idempotent và có replay/recovery strategy. Cache invalidation cần ngăn in-flight stale active response ghi đè kết quả revoke mới hơn. Nếu không có invalidation guarantee, TTL phải nằm trong revoke freshness budget.

### 10.6. Multi-region cache

Một region không được assume cache của region khác đã cập nhật revoke. Thiết kế:

- Cache namespace theo issuer/resource/region policy.
- Invalidation propagation đo được.
- Replica lag có upper bound và alert.
- Failover không làm cache freshness reset.
- Token issued/revoked read-after-write consistency rõ.
- DR restore không làm revoked token trở lại active.

### 10.7. Audience validation không được bỏ qua khi cache hit

Cache hit là metadata đã xác minh trước đó, nhưng request hiện tại vẫn cần áp dụng resource policy. Nếu cache key không bind resource hoặc deployment config đổi audience, cache entry cũ có thể không còn hợp lệ. Version policy/audience configuration hoặc invalidate cache khi resource mapping đổi.

## 11. Multi-tenant và audience

### 11.1. Audience thường định danh API, tenant định danh data boundary

Một token có thể dành cho `orders-api` nhưng chỉ được dùng trong tenant `tenant-17`. Audience không thay tenant restriction.

RS cần xác minh:

1. Audience đúng `orders-api`.
2. Scope đủ `orders:read`.
3. Tenant context lấy từ trusted token metadata/identity mapping.
4. Request tenant thuộc tập tenant subject/client được phép.
5. Object/order thuộc tenant đó.
6. Domain policy cho phép hành động.

### 11.2. Không tạo audience theo tenant một cách máy móc

Nếu có hàng triệu tenants, audience riêng cho từng tenant có thể tạo config, registry và cache cardinality lớn. Thường audience định danh resource/API; tenant được enforce ở authorization context riêng.

Audience per-tenant chỉ hợp lý khi tenant là security boundary độc lập với issuer/resource lifecycle riêng và có ownership/governance phù hợp.

### 11.3. Không tin tenant header để sửa audience

Ví dụ anti-pattern:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN>
X-Tenant-ID: tenant-99
~~~

Header tenant có thể là selector/request context, nhưng không phải proof token được cấp cho tenant đó. RS phải so với trusted tenant authorization context. Không đổi audience dựa vào header.

### 11.4. Cache tenant isolation

Cache key/policy phải không cho cùng token metadata của tenant A được dùng ở tenant B. Nếu token có thể truy cập nhiều tenants, AS/RS contract phải mô tả semantics; RS vẫn kiểm từng object/tenant theo request. Không cache kết quả domain authorization rộng hơn resource context.

## 12. Audience trong API Gateway và microservices

### 12.1. Gateway không tự động là audience của mọi downstream API

Nếu token có audience `api-gateway`, điều đó không nhất thiết cho phép token được forward tới `orders-api`, `payments-api` hoặc `inventory-api`. Gateway phải:

- Validate token cho chính gateway resource nếu nó thực thi authorization.
- Xác định downstream API/resource.
- Giữ token nếu token đã có đúng downstream audience và policy cho phép forwarding.
- Hoặc thực hiện token exchange để có token dành cho downstream.
- Không forward token rộng hơn audience contract.

### 12.2. Gateway pass-through

Pass-through phù hợp khi token được phát cho downstream API và gateway chỉ proxy, không dùng token như credential của gateway. Gateway vẫn cần bảo vệ header, TLS/mTLS hop, logging và routing; downstream RS phải tự validate.

### 12.3. Gateway terminate và exchange

Nếu gateway là resource nhận token rồi gọi nhiều downstream APIs, nó có thể cần token exchange hoặc service identity riêng. Không dùng một audience wildcard để thuận tiện. Tách user delegation khỏi workload identity và ghi rõ actor/subject semantics.

### 12.4. Service-to-service chain

~~~mermaid
flowchart LR
    C["Client"] -->|"Token aud=orders-api"| O["Orders API"]
    O -->|"Token exchange / service identity"| AS["Authorization Server"]
    AS -->|"Token aud=payments-api"| O
    O -->|"Bearer token for payments"| P["Payments API"]
    P -->|"Check aud + scope + domain policy"| R["Payment operation"]
~~~

Token của Client dành cho Orders không tự nhiên trở thành credential dành cho Payments. Mỗi hop phải có resource identity và delegation policy.

### 12.5. Audience không thay mTLS giữa services

Audience ràng buộc token với intended resource. mTLS xác thực peer/hop và có thể ràng buộc token với certificate theo profile. Hai controls bổ sung nhau; mTLS connection không làm token sai audience trở thành hợp lệ.

## 13. Audience và các lỗi thiết kế phổ biến

### 13.1. Dùng một audience chung cho toàn platform

Nếu tất cả APIs cùng chấp nhận `aud=internal-platform`, token bị lộ ở một service có thể được replay tới nhiều services. Ranh giới resource bị xóa dù mỗi service có scope khác nhau. Chỉ dùng shared audience khi các endpoints thực sự là một resource boundary được thiết kế chung, không phải vì cấu hình tiện hơn.

### 13.2. Không kiểm audience vì đã kiểm active

`active` trả lời trạng thái token theo AS profile; audience trả lời intended resource. Chỉ kiểm active tạo confused-deputy/cross-resource acceptance. RS phải reject audience mismatch độc lập với active state.

### 13.3. Suy audience từ URL hoặc Host header

Host header có thể bị proxy rewrite, request routing có thể thay đổi và public hostnames có thể có aliases. Expected audience phải đến từ trusted service configuration/route mapping, không lấy trực tiếp từ untrusted request data.

### 13.4. Suy audience từ Client ID

Một Client có thể được cấp tokens cho nhiều resources; Client ID là requesting party, không phải intended recipient. Không map `client_id=orders-web` thành `aud=orders-api` nếu AS contract không enforce ràng buộc đó.

### 13.5. Chấp nhận substring hoặc wildcard

Ví dụ sai:

~~~java
if (audience.contains("orders")) {
    allow();
}
~~~

`orders-admin`, `orders-staging` hoặc `not-orders` có thể vô tình match. Dùng exact identifier match theo contract; aliases phải được khai báo tường minh và có migration date.

### 13.6. Tin active nhưng bỏ scope

Audience đúng chỉ cho phép token tới resource, không cấp mọi action. `orders:read` không cho phép update/delete/refund. Map scope chính xác và kiểm theo endpoint/action.

### 13.7. Chấp nhận thiếu audience vì backward compatibility

Nếu legacy tokens không có `aud`, không nên silently allow tất cả. Lựa chọn migration:

- Tách issuer/endpoint/policy cho legacy tokens với boundary rõ và sunset date.
- Phát hành lại token có audience.
- Dùng resource-specific AS validation binding được chứng minh.
- Reject legacy token trên high-risk resources.

Không để fallback không thời hạn hoặc default audience.

### 13.8. Multi-audience quá rộng

Token cho Orders, Payments, Admin và Profile làm tăng blast radius. Nếu Client cần nhiều resources, xin nhiều tokens hoặc token exchange theo delegation policy. Multi-audience phải có lý do kiến trúc và threat review.

### 13.9. Forward token sai audience giữa microservices

Orders nhận token `aud=orders-api` rồi forward sang Payments. Payments không được accept token chỉ vì caller là internal service. Dùng token exchange hoặc workload credential riêng; authenticate hop và authorize downstream resource.

### 13.10. Cache không bind audience

Cache entry active của Payments không thể được reuse cho Orders. Cache key cần resource context; policy change phải invalidate/version cache. Không cache chỉ theo subject, client hoặc token prefix.

### 13.11. Audience alias drift

Một service có thể dùng `orders-api`, hostname cũ và URI mới song song. Aliases không được thêm tùy tiện; catalog phải có owner, canonical identifier, migration window và deprecation date. Không để exact-match biến thành fuzzy-match.

### 13.12. Không kiểm token class

Một opaque token có thể là access token, refresh token hoặc token type khác theo AS profile. Không coi mọi token introspection active là access token dành cho API. RS cần token-type policy, audience, issuer, expiry và scope.

## 14. Error semantics và fail-closed behavior

### 14.1. Phân loại outcome

| Tình huống | Ý nghĩa | RS behavior |
|---|---|---|
| HTTP 200, `active:false` | AS xác nhận token inactive theo profile. | Reject token. |
| HTTP 200, `active:true`, wrong `aud` | Token active nhưng dành resource khác. | Reject token. |
| HTTP 200, `active:true`, missing required `aud` | Không đủ metadata để xác minh resource. | Reject/contract error. |
| HTTP 200, correct `aud`, insufficient scope | Authentication/resource binding pass; permission thiếu. | Deny action. |
| HTTP 401/403 từ introspection endpoint | RS caller auth/authorization sai. | Dependency/config alert; không gán user token inactive. |
| HTTP 429 | AS rate limit. | Bounded backoff; fail closed khi không có fresh proof. |
| HTTP 5xx/timeout/TLS/DNS error | AS/dependency không xác minh được. | Fail closed; technical error. |
| Malformed JSON/type | AS contract hoặc protocol error. | Reject; alert. |

### 14.2. Không biến dependency failure thành inactive

AS timeout không chứng minh token inactive; nó chỉ có nghĩa RS không thể xác minh trạng thái mới. Không negative-cache timeout hoặc 5xx như `active:false`. RS vẫn phải fail closed khi cache miss/expired, nhưng error classification cần phản ánh dependency failure để on-call phân biệt.

### 14.3. Không fail open khi thiếu audience

Nếu response thiếu `aud`, RS không được cấp default audience hoặc assume request host. Nếu API không thể xác minh resource binding, không tạo principal cho protected route. Có thể trả authentication failure/5xx theo API contract; không trả thành công.

### 14.4. 401 hay 403?

- Token inactive, malformed, expired, wrong issuer/audience hoặc không được chấp nhận cho resource: thường là 401 `invalid_token`.
- Token đã xác minh hợp lệ cho resource nhưng thiếu scope/quyền cần thiết: 403 `insufficient_scope` hoặc authorization denial theo API policy.
- AS dependency unavailable: response mapping phụ thuộc gateway/API contract; không mô tả sai thành verified inactive. Vẫn không cấp quyền.

### 14.5. Error response không tiết lộ audience nội bộ

Không trả danh sách audience hợp lệ, token metadata hoặc AS topology cho caller. Client chỉ cần biết credential không được chấp nhận hoặc permission không đủ. Chi tiết kỹ thuật được log bằng bounded reason code và safe correlation ID.

## 15. Observability cho audience policy

### 15.1. Metrics gợi ý

| Metric | Type | Dimensions |
|---|---|---|
| `oauth_introspection_total` | Counter | AS cluster, RS, outcome. |
| `oauth_introspection_duration_seconds` | Histogram | AS cluster, RS. |
| `oauth_audience_validation_total` | Counter | RS, result=match/mismatch/missing/malformed. |
| `oauth_scope_authorization_total` | Counter | RS, action class, allow/deny. |
| `oauth_token_cache_total` | Counter | RS, hit/miss/expired/invalidation. |
| `oauth_revocation_detection_seconds` | Histogram | RS/region, synthetic test. |
| `oauth_introspection_errors_total` | Counter | timeout/caller_auth/429/5xx/malformed. |

Tên metric là conventions minh họa, không phải chuẩn OAuth.

### 15.2. Không dùng audience động làm label nếu cardinality không kiểm soát

Nếu audience catalog hữu hạn, có thể dùng bounded resource identifier hoặc service name đã duyệt. Không dùng raw token, subject, arbitrary tenant ID, full URL, request host hoặc raw exception message làm labels. Với nhiều tenants, aggregate theo bounded tenant tier hoặc service cohort.

### 15.3. Tỷ lệ audience mismatch

Ví dụ PromQL:

~~~promql
sum by (resource_server) (
  rate(oauth_audience_validation_total{result="mismatch"}[5m])
)
/
clamp_min(
  sum by (resource_server) (
    rate(oauth_audience_validation_total[5m])
  ),
  0.000001
)
~~~

Query chỉ hợp lệ nếu counter ghi một outcome cuối cùng cho mỗi audience validation attempt và label cardinality được kiểm soát. Mismatch tăng có thể là Client config drift, audience alias change, cross-resource probing hoặc AS issuance bug; cần correlate với deployment/issuer policy.

### 15.4. Không coi mismatch bằng zero là đủ

Zero mismatch có thể do traffic chưa tới, validator chưa chạy, metric scrape lỗi hoặc mọi request bị reject trước audience check. Theo dõi validation count, telemetry freshness, synthetic tests và canary tokens dành cho từng resource.

### 15.5. Alert quan trọng

- Missing/malformed audience đột ngột tăng.
- Wrong audience acceptance test thất bại.
- Introspection caller 401/403.
- AS latency/timeout/429/5xx vượt budget.
- Cache stale age vượt revoke/resource policy.
- Cross-region audience config drift.
- Token được phát với resource không nằm trong registry.
- Unknown audience xuất hiện.
- Audience mismatch spike theo Client cohort.
- Raw token/introspection body bị ghi vào logs/traces.

### 15.6. Log an toàn

Log `resource_server`, expected audience identifier đã duyệt, bounded reason, issuer alias, AS status class và correlation ID. Không log raw access token, introspection request body, toàn bộ response, token fingerprint cố định hoặc PII không cần thiết.

## 16. Kiểm thử audience end-to-end

### 16.1. Test layers

| Layer | Nội dung |
|---|---|
| AS issuance | Resource request authorization, granted audience, scope restriction. |
| Introspection contract | `active`, `aud` type/value, issuer, scope, exp, token class. |
| RS validator | Exact match, missing/malformed/multi-audience behavior. |
| Authorization | Scope/action, tenant, object ownership. |
| Cache | Resource isolation, hard TTL, invalidation, config version. |
| Gateway/microservices | Forwarding, token exchange, wrong downstream audience. |
| Resilience | AS outage, caller auth, replica lag, malformed response. |
| Security | Replay, confused deputy, wildcard, aliases, cross-environment. |

### 16.2. AS issuance tests

- Client được phép xin Orders resource.
- Client không được phép xin Payments resource.
- Client xin unknown resource.
- Requested scope vượt allowed scopes.
- AS giảm scope đúng policy.
- AS phát token với expected audience.
- Client tự gửi resource khác qua header/query.
- Grant/consent revoke trước token issuance.
- Client disabled hoặc tenant disabled.
- Refresh/reacquire giữ resource binding đúng.
- Token exchange không vượt original delegation.
- Staging token không được cấp production audience.

### 16.3. Introspection tests

- `active:true` và đúng audience.
- `active:true` nhưng wrong audience.
- `active:false`.
- Missing `aud`.
- `aud` string.
- `aud` array có expected audience.
- `aud` array không có expected audience.
- `aud` array empty/null/mixed types.
- `exp` expired/near expiry.
- Wrong issuer hoặc unexpected token type.
- Caller 401/403, timeout, 429, 5xx.
- Malformed JSON hoặc wrong field type.

### 16.4. RS authorization tests

- Đúng audience + đúng scope + đúng tenant: allow nếu object policy pass.
- Đúng audience + thiếu scope: deny.
- Wrong audience + đúng scope name: reject.
- Đúng audience + tenant mismatch: deny.
- Đúng audience + object owner mismatch: deny.
- Multi-audience: mỗi RS chỉ chấp nhận theo explicit policy.
- Missing audience không tạo default principal.
- AS unavailable + cache miss: fail closed.
- Active cache hit ở Payments không authorize Orders.
- Audience config đổi phải invalidate/version cache.

### 16.5. Token exchange tests

- Subject token đúng issuer/audience.
- Actor/client có quyền exchange.
- Requested audience nằm trong allowed delegation.
- Requested scope không vượt original grant/policy.
- Exchanged token audience đúng downstream RS.
- Replay subject token hoặc exchanged token theo policy.
- Token exchange caller unauthorized.
- Token exchange response malformed/timeout.
- Downstream RS từ chối original token.
- Audit không log raw tokens.

### 16.6. Multi-region tests

- Same logical resource có stable audience across regions nếu đó là policy.
- Region-specific resource boundary có audience khác nếu cần.
- Config drift không tạo unintended acceptance.
- Replica lag không trả stale active/audience metadata.
- Cache key không cross region/resource.
- Failover giữ issuer/audience trust policy.
- DR restore không làm token sai audience được chấp nhận.
- Synthetic probes kiểm tất cả RS instances/regions.

## 17. Runbook xử lý sự cố audience

### 17.1. Phân loại triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| AS trả active:true nhưng RS trả 401 | Wrong/missing audience, issuer mismatch, expiry. | Introspection metadata contract và expected audience config. |
| Client gọi Orders nhưng token có Payments audience | Sai resource request hoặc AS issuance policy. | Token request/resource indicator, Client registration. |
| Tất cả APIs cùng accept một audience | Shared/wildcard audience policy quá rộng. | Resource registry và RS validators. |
| Chỉ một region reject token | Audience config drift hoặc AS profile/cache khác nhau. | Config revision, issuer/AS region, cache namespace. |
| Token mới bị wrong audience | AS issuance mapping hoặc stale registration. | AS policy decision/audit và token record. |
| Token cũ thiếu aud sau deployment | Legacy token profile. | Token age, issuer/version và compatibility policy. |
| Audience match nhưng API trả 403 | Scope/tenant/object policy. | Granted scope, route authority, domain authorization. |
| Token được Payments chấp nhận ở Orders | Audience validation bypass/cache bleed. | RS filter chain, cache key, gateway forwarding. |
| aud có type object/number | AS metadata contract/schema error. | Response parser and AS version. |
| Mismatch tăng sau hostname change | Audience canonicalization/alias drift. | Resource catalog and deployment config. |
| Token exchange trả audience sai | AS delegation/exchange policy. | Subject token, requested audience, actor/client. |
| Gateway forwards token downstream | Pass-through design thiếu audience binding. | Route target, token aud, exchange policy. |
| Cache hit ở resource sai | Cache key thiếu resource context. | Cache key dimensions and policy version. |
| Staging token accepted in production | Environment audience reused. | Issuer/resource identifiers and production validator. |
| Introspection only returns active | Metadata profile thiếu aud. | AS contract and resource-specific binding. |

### 17.2. Quy trình điều tra 15 bước

1. **Xác định Resource Server:** route, service, region, expected audience và policy version.
2. **Xác định token source:** issuer, Client registration, grant type và token acquisition path.
3. **Không copy raw token:** dùng restricted introspection tooling hoặc synthetic test token.
4. **Kiểm introspection caller:** authenticated RS identity và đúng AS endpoint.
5. **Kiểm active state:** phân biệt active:false với caller auth/timeout/5xx.
6. **Kiểm audience metadata:** presence, type, canonical value và multi-audience behavior.
7. **Kiểm issuer/profile:** AS deployment, metadata version, trusted issuer/realm.
8. **Kiểm resource indicator:** Client gửi resource nào, AS policy đã authorize resource nào.
9. **Kiểm scope riêng:** audience pass không có nghĩa scope pass.
10. **Kiểm tenant/domain policy:** request context và object ownership.
11. **Kiểm cache:** key resource-bound, TTL, exp, invalidation, config version.
12. **Kiểm gateway forwarding:** token có bị gửi sang downstream resource khác không.
13. **Chạy canary:** đúng audience, wrong audience, missing aud, malformed aud.
14. **Khắc phục:** sửa AS issuance mapping/RS expected audience/cache/gateway; không nới wildcard để giảm 401.
15. **Post-incident:** xác định requests/resources bị ảnh hưởng, revoke token nếu cần, cập nhật tests/catalog/runbook.

### 17.3. Khi AS phát token sai audience

- Freeze Client/resource cohort bị ảnh hưởng.
- Kiểm registration, resource indicator và AS authorization policy revision.
- Xác định phạm vi tokens đã issue và Resource Servers có thể accept.
- Revoke impacted tokens/grants nếu cần theo risk.
- Sửa AS mapping và verify bằng token mới.
- Giữ RS exact audience validation; không tắt validation để giảm lỗi.
- Kiểm cache entries cũ và invalidate khi policy đổi.
- Đo propagation tới mọi AS/RS regions.
- Kiểm audit log và không log raw tokens.
- Chỉ resume khi canary chứng minh đúng audience và wrong audience bị reject.

### 17.4. Khi RS nhận nhầm audience

Đây là security incident nếu token được accept tại resource không được cấp:

1. Stop affected route/traffic path hoặc áp policy deny an toàn.
2. Xác định token audiences và APIs đã chấp nhận.
3. Kiểm validator/filter chain có bị bypass không.
4. Kiểm cache key có thiếu resource context không.
5. Kiểm gateway forward hoặc audience alias wildcard.
6. Revoke affected tokens nếu cần.
7. Xác minh all RS/regions reject.
8. Kiểm resource access audit để xác định data/actions.
9. Fix and add regression test trước khi mở traffic.
10. Ghi incident scope và residual risk.

### 17.5. Khi audience thiếu trong introspection response

- Kiểm AS profile/version và caller visibility.
- Xác minh response có bị redacted theo introspection caller permissions không.
- Kiểm RS có đang gọi đúng issuer/endpoint không.
- Không suy audience từ request Host/Client ID.
- Tạo AS–RS contract có aud hoặc resource-specific validation binding.
- Giữ fail closed trong thời gian thiếu evidence.
- Test active:true nhưng missing aud phải reject.

### 17.6. Khi cache dùng nhầm audience

- Kiểm cache key: issuer + token identity + resource context + policy version.
- Kiểm L1/L2 cache promotion có giữ original freshness deadline không.
- Kiểm invalidation khi audience config/resource catalog thay đổi.
- Kiểm in-flight introspection response không ghi đè generation mới.
- Invalidate namespace bị ảnh hưởng.
- Chạy cross-resource canary với cùng synthetic token.
- Xác minh Orders không chấp nhận Payments token và ngược lại.

## 18. Case studies

### 18.1. Case study A — active token của Payments bị Orders chấp nhận

**Bối cảnh:** Một platform có Orders và Payments dùng chung AS. Orders RS chỉ kiểm `active:true` và scope prefix, không kiểm audience. Một Client có token `aud=payments-api`, `scope=payments:read`.

**Sự cố:** Client gửi token tới Orders. AS trả active:true; Orders cho request đi qua vì validator không kiểm resource recipient.

**Root cause:**

- Active state bị hiểu nhầm là authorization đầy đủ.
- Không có expected audience trong Orders config.
- Test chỉ kiểm valid/inactive token, thiếu wrong-audience negative test.
- Gateway và RS đều assume internal token có thể dùng cross-service.

**Khắc phục:**

1. Thêm audience contract bắt buộc trong AS introspection profile.
2. Cấu hình Orders expected audience canonical.
3. Wrap introspector để reject missing/wrong audience.
4. Giữ scope/action và object authorization riêng.
5. Revoke tokens bị phát sai nếu cần.
6. Kiểm audit và cross-resource requests.
7. Thêm regression test cùng token vào Orders/Payments.

**Bài học:** active:true là trạng thái token; audience xác định intended resource. Hai kiểm tra không thay thế nhau.

### 18.2. Case study B — multi-audience token tạo blast radius quá rộng

**Bối cảnh:** Một mobile Client gọi Orders và Profile. Đội phát một token có cả hai audiences để giảm số lần token request. Sau đó Profile API phát hiện scope mapping có quyền đọc dữ liệu nhạy cảm.

**Sự cố:** Token bị lộ từ một integration ít bảo vệ hơn và vẫn được dùng tại Profile vì Profile nằm trong audience list. Scope/profile policy quá rộng làm impact lớn hơn dự kiến.

**Root cause:**

- Multi-audience được chọn vì tiện, không có threat model.
- Hai APIs có data classification/owner khác nhau.
- Token lifetime và scopes được cấp theo union của resources.
- Cache và revocation được quản lý chung.

**Khắc phục:**

- Tách token theo resource.
- Dùng token exchange/delegation nếu backend thực sự cần gọi resource thứ hai.
- Giới hạn scope/lifetime theo resource.
- Revoke token family bị ảnh hưởng.
- Test multi-audience only where explicitly approved.

**Bài học:** Multi-audience là mở rộng trust boundary, không phải tối ưu transport miễn phí.

### 18.3. Case study C — URI audience thay đổi khi đổi hostname

**Bối cảnh:** API chuyển từ `https://api-old.example.test/orders` sang `https://api.example.test/orders`. AS tiếp tục phát audience cũ; RS config đổi sang URI mới.

**Sự cố:** Token mới bị reject dù resource logic không đổi. Một nhóm khác thêm substring matching để "tương thích", vô tình chấp nhận `orders-admin`.

**Root cause:**

- Không có canonical resource identifier catalog.
- Hostname deployment bị nhầm với logical resource identity.
- Không có alias migration window.
- Exact-match bị thay bằng fuzzy matching.

**Khắc phục:**

1. Chọn canonical audience ổn định, độc lập instance/region.
2. Nếu cần alias, khai báo exact alias set có owner/expiry.
3. Phát hành token mới theo canonical value.
4. RS hỗ trợ alias trong thời gian chuyển có kiểm soát.
5. Không dùng substring/prefix matching.
6. Gỡ alias sau khi old tokens hết hạn/revoke.

**Bài học:** Audience là security identifier cần governance; hostname change phải có migration plan.

### 18.4. Case study D — Orders forward token sang Payments

**Bối cảnh:** Orders nhận user token `aud=orders-api` và gọi Payments bằng cách copy Authorization header. Payments trước đó chỉ kiểm issuer/signature hoặc active state.

**Sự cố:** Payments chấp nhận token không được cấp cho nó. Khi Payments bổ sung audience validation, Orders workflow bắt đầu fail.

**Khắc phục:**

- Dùng token exchange theo RFC 8693 nếu AS hỗ trợ và delegation policy cho phép.
- Hoặc dùng workload identity của Orders với scope service-to-service riêng.
- Payments kiểm audience `payments-api`, scope và actor/subject context.
- Không forward raw user token ngoài audience.

**Bài học:** Token hợp lệ ở một hop không tự động hợp lệ ở downstream hop.

### 18.5. Case study E — Cache key theo subject gây cross-resource bleed

**Bối cảnh:** Cache introspection được key theo `sub` để tránh giữ token raw. Cùng user có một token Orders và một token Payments.

**Sự cố:** Cache entry active/authorities của Payments được reuse cho Orders; expected audience không nằm trong cache context.

**Khắc phục:**

- Cache key dựa token identity an toàn và issuer/resource/policy context.
- Không key chỉ theo subject/client.
- Hard TTL bị chặn bởi exp/revoke freshness.
- Invalidate cache khi audience config đổi.
- Regression test cùng subject, hai tokens, hai resources.

**Bài học:** Subject identity không phải token identity và không phải audience binding.

## 19. Ma trận kiểm thử audience

**Quy ước:** Dùng AS/RS test environment, synthetic opaque tokens và test identities. Không đưa raw bearer token vào logs hoặc test artifacts. Mặc định token thiếu/wrong audience phải bị reject; multi-audience chỉ pass khi policy ghi rõ.

### 19.1. Resource catalog và AS issuance

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AU001** | Client được phép xin Orders resource. | AS cấp token bound đúng Orders audience. |
| **AU002** | Client không được phép xin Payments resource. | AS từ chối. |
| **AU003** | Client xin unknown resource indicator. | AS từ chối theo policy. |
| **AU004** | Client gửi resource qua query/header ngoài contract. | Không dùng làm trusted issuance policy. |
| **AU005** | Resource indicator hợp lệ nhưng scope vượt quyền. | AS giảm scope hoặc deny. |
| **AU006** | Client xin scope không thuộc resource. | AS deny hoặc không cấp scope đó. |
| **AU007** | Grant/consent không cho resource. | AS từ chối token. |
| **AU008** | Client disabled. | AS không cấp token. |
| **AU009** | Tenant bị disable trước issuance. | AS áp dụng tenant policy, không cấp quyền stale. |
| **AU010** | AS issue opaque token. | Store ghi đúng issuer/resource/scope/expiry. |
| **AU011** | Token response không chứa aud. | Client không tự suy audience; RS contract vẫn có authoritative source. |
| **AU012** | AS node có policy revision cũ. | Config drift được phát hiện, rollout dừng. |
| **AU013** | Staging Client xin production resource. | AS deny. |
| **AU014** | Client Credentials xin user-only resource. | AS policy deny hoặc yêu cầu đúng grant. |
| **AU015** | Authorization Code Client xin resource ngoài consent. | AS deny/require consent theo policy. |
| **AU016** | Refresh token được dùng sau resource policy change. | AS re-evaluate resource/scope policy. |
| **AU017** | AS cấp token với wrong audience do mapping bug. | Canary/test phát hiện trước production. |
| **AU018** | Resource alias đã hết sunset. | AS ngừng cấp token theo alias cũ. |
| **AU019** | URI canonical có trailing slash khác. | Contract xác định rõ; không fuzzy match. |
| **AU020** | Resource registry thiếu owner. | Governance no-go. |

### 19.2. Introspection metadata và audience parsing

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AU021** | active true, đúng audience string. | RS accept authentication. |
| **AU022** | active true, audience array có expected value. | RS accept nếu multi-aud profile cho phép. |
| **AU023** | active true, wrong audience. | RS reject. |
| **AU024** | active false, correct audience. | RS reject. |
| **AU025** | Missing aud khi bắt buộc. | RS reject/contract error. |
| **AU026** | aud null. | RS reject. |
| **AU027** | aud empty string. | RS reject. |
| **AU028** | aud empty array. | RS reject. |
| **AU029** | aud number. | RS reject malformed metadata. |
| **AU030** | aud object. | RS reject malformed metadata. |
| **AU031** | aud array có non-string element. | RS reject malformed metadata. |
| **AU032** | aud array có duplicate values. | Handle deterministically; no broader access. |
| **AU033** | aud contains expected and unrelated resource. | Accept only if explicit multi-aud policy permits. |
| **AU034** | aud URI case differs in path. | Exact contract behavior; no implicit normalization. |
| **AU035** | aud uses HTTP instead of HTTPS. | Reject nếu canonical resource là HTTPS. |
| **AU036** | aud uses staging host. | Production RS reject. |
| **AU037** | aud is prefix of expected audience. | Reject. |
| **AU038** | aud is suffix/substring match. | Reject. |
| **AU039** | introspection response issuer unexpected. | Reject/contract error. |
| **AU040** | token type là refresh token. | RS không accept như access token. |

### 19.3. RS authorization, scope và tenant

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AU041** | Correct aud + orders:read + GET. | Allow nếu domain policy pass. |
| **AU042** | Correct aud + orders:read + POST. | Deny nếu cần orders:write. |
| **AU043** | Wrong aud + orders:read. | Reject vì audience sai. |
| **AU044** | Correct aud + payments:read. | Không tạo Orders authority. |
| **AU045** | Correct aud + no scope. | Deny theo scope contract. |
| **AU046** | Correct aud + tenant mismatch. | Deny. |
| **AU047** | Correct aud + object owner mismatch. | Domain deny. |
| **AU048** | Correct aud + disabled user. | AS/RS policy deny theo state contract. |
| **AU049** | Correct aud + invalid DPoP proof. | Reject. |
| **AU050** | Correct aud + wrong mTLS certificate binding. | Reject. |
| **AU051** | Token active nhưng expired exp. | Reject. |
| **AU052** | Token exp boundary exactly now. | Clock policy deterministic; no extension. |
| **AU053** | Unknown scope. | Không map thành authority mặc định. |
| **AU054** | Scope string duplicated. | Normalize/reject theo contract, không tăng quyền. |
| **AU055** | Case-changed scope. | Exact policy; no implicit privilege. |
| **AU056** | Tenant ID do caller header tự chọn. | Không override trusted tenant context. |
| **AU057** | Audience đúng nhưng resource record thuộc tenant khác. | Deny/no side effects. |
| **AU058** | User subject token dùng tại workload-only endpoint. | Deny nếu client/subject class không được phép. |
| **AU059** | Client Credentials token dùng tại user-only route. | Deny theo subject/client policy. |
| **AU060** | Missing required authorization metadata. | Fail closed. |

### 19.4. Multi-audience, gateway và token exchange

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AU061** | Single-audience Orders token tới Orders. | Accept nếu mọi policy pass. |
| **AU062** | Single-audience Orders token tới Payments. | Reject. |
| **AU063** | Multi-audience token tới Orders. | Chỉ accept nếu Orders nằm trong approved audience list. |
| **AU064** | Multi-audience token tới resource không nằm trong list. | Reject. |
| **AU065** | Multi-audience token có broad scopes. | Security review/no-go nếu privilege union quá rộng. |
| **AU066** | Orders forward original token sang Payments. | Payments reject wrong audience. |
| **AU067** | Orders token-exchanges sang Payments. | AS cấp token mới đúng delegation policy. |
| **AU068** | Token exchange xin audience ngoài allowed set. | AS deny. |
| **AU069** | Token exchange xin scope vượt subject grant. | AS deny/reduce scope. |
| **AU070** | Actor/client không được exchange. | AS deny. |
| **AU071** | Exchanged token audience sai. | Payments reject. |
| **AU072** | Exchanged token subject/actor metadata sai. | RS reject/authorization deny. |
| **AU073** | Gateway token audience chỉ là gateway. | Không forward như downstream credential. |
| **AU074** | Gateway pass-through token đúng downstream audience. | Downstream tự validate. |
| **AU075** | Gateway route mapping lấy từ untrusted header. | Security test FAIL. |
| **AU076** | Service workload identity gọi downstream. | Audience/scope/service identity đúng. |
| **AU077** | Token exchange unavailable. | Không fallback forward token sai audience. |
| **AU078** | Original token revoked sau exchange. | Propagation/derived token semantics theo AS policy được test. |
| **AU079** | Multi-region token exchange. | Issuer/audience/delegation consistent. |
| **AU080** | Cross-environment exchanged token. | Reject. |

### 19.5. Cache, observability và resilience

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AU081** | Cache key có issuer/token/resource context. | Không cross-resource reuse. |
| **AU082** | Cache key chỉ theo subject. | Security test FAIL. |
| **AU083** | Same token được hỏi bởi Orders và Payments. | Hai resource contexts không bleed. |
| **AU084** | Cache hit sau audience config version đổi. | Old entry invalidated/rejected. |
| **AU085** | Cache TTL vượt exp. | Test FAIL; hard cap. |
| **AU086** | Sliding TTL kéo dài active state. | Test FAIL. |
| **AU087** | AS revoke event đến cache. | Invalidation đúng generation. |
| **AU088** | In-flight active response tới sau revoke. | Không repopulate stale entry. |
| **AU089** | AS timeout + cache miss. | Fail closed; technical error. |
| **AU090** | AS caller 401. | Alert integration, không coi token inactive. |
| **AU091** | AS 429/5xx. | Bounded retry; no fail-open. |
| **AU092** | AS replica stale. | Consistency policy/lag bound được enforce. |
| **AU093** | Region failover. | Audience config/cache namespace đúng. |
| **AU094** | DR restore. | Wrong-audience/revoked tokens vẫn reject. |
| **AU095** | Audience mismatch spike. | Metric/alert đúng; no token labels. |
| **AU096** | Metric no samples. | Telemetry gap alert, không coi zero mismatch là pass. |
| **AU097** | Raw token/introspection body trong log. | Security test FAIL. |
| **AU098** | AS returns active only, no aud. | RS fail closed trừ khi resource binding thay thế được enforce. |
| **AU099** | Resource catalog alias sunset. | Old alias bị từ chối sau deadline. |
| **AU100** | Synthetic cross-resource canary. | Mọi RS chỉ accept đúng audience; evidence được lưu an toàn. |

### 19.6. Điều kiện nghiệm thu

- Tất cả Resource Servers có expected audience được quản lý.
- AS chỉ cấp resource mà Client/grant được phép yêu cầu.
- Introspection response có metadata/binding đủ để xác minh intended resource.
- Wrong/missing/malformed audience không được accept.
- Scope, tenant và object authorization được kiểm độc lập.
- Multi-audience và token exchange có policy rõ.
- Cache key/resource context và hard TTL không tạo privilege bleed.
- Gateway/microservices không forward token sai audience.
- Tests bao gồm AS outage, replica lag, cache invalidation và config drift.
- Metrics/logs không chứa raw token hoặc sensitive introspection payload.

## 20. Checklist thiết kế audience

### 20.1. Resource catalog

- [ ] Mỗi logical Resource Server có canonical audience identifier.
- [ ] Audience có owner, description, environment và security boundary.
- [ ] Audience không phụ thuộc pod IP/ephemeral hostname.
- [ ] Staging và production có resource identifiers tách biệt.
- [ ] Aliases được quản lý, có migration window và sunset.
- [ ] Không dùng wildcard/shared audience nếu chưa có threat review.
- [ ] Client registrations và grants được map tới allowed resources.

### 20.2. AS issuance và introspection

- [ ] AS xác thực Client/grant trước khi chấp nhận resource indicator.
- [ ] Requested resource nằm trong registry/allowlist.
- [ ] Scope được intersect với client/grant/resource policy.
- [ ] AS ràng buộc token state với resource audience.
- [ ] Introspection contract định nghĩa aud presence/type/semantics.
- [ ] AS trả metadata chỉ cho authorized introspection callers.
- [ ] Caller authentication và TLS được bảo vệ.
- [ ] Refresh/reissue/token exchange giữ resource binding đúng.
- [ ] AS config revisions đồng nhất qua nodes/regions.
- [ ] Unknown resource không được cấp token theo default.

### 20.3. Resource Server validation

- [ ] Expected audience lấy từ trusted configuration.
- [ ] RS kiểm active Boolean và audience độc lập.
- [ ] aud string/array được parse strict theo profile.
- [ ] Exact match; không substring, suffix, prefix hoặc wildcard.
- [ ] Missing/malformed audience fail closed.
- [ ] Issuer/trust context và token type đúng.
- [ ] Expiry/clock skew được kiểm.
- [ ] Scope được kiểm theo endpoint/action.
- [ ] Tenant/object/sender binding được kiểm riêng.
- [ ] Error semantics phân biệt invalid token, insufficient scope và dependency failure.

### 20.4. Token architecture

- [ ] Single-audience là mặc định nếu resources có trust boundaries khác nhau.
- [ ] Multi-audience có lý do và scope semantics rõ.
- [ ] Token không được forward sang resource sai audience.
- [ ] Token exchange/delegation policy không vượt original grant.
- [ ] Gateway pass-through/terminate/exchange behavior được document.
- [ ] Workload identity khác user delegation.
- [ ] mTLS/DPoP binding vẫn được enforce khi dùng.
- [ ] Audience không bị nhầm với tenant hoặc Client ID.

### 20.5. Cache, operations và evidence

- [ ] Cache key bind issuer + token identity + resource/policy context.
- [ ] Không cache theo subject/client only.
- [ ] Hard TTL không vượt exp/revoke freshness deadline.
- [ ] Cache invalidation có version/fencing và multi-region tests.
- [ ] AS outage/cache miss fail closed.
- [ ] Audience mismatch/missing/malformed metrics có dashboard/alert.
- [ ] Không log raw token/introspection body.
- [ ] Synthetic cross-resource probes chạy cho mọi RS.
- [ ] Load/latency/revoke/DR tests có evidence.
- [ ] Architecture Decision Record ghi alternatives và residual risks.

## 21. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Opaque token không có audience vì không có claims đọc được.” | Audience có thể là server-side metadata trả qua introspection hoặc binding trong AS profile. |
| “active:true nghĩa mọi API đều được dùng.” | Active chỉ là trạng thái token; RS phải kiểm audience của mình. |
| “Audience là Client ID.” | Client là requesting party; audience là intended resource. |
| “Audience là introspection URL.” | Introspection URL là AS endpoint; audience là resource nhận token. |
| “Scope orders:read đủ để gọi Orders.” | Còn phải kiểm audience orders-api. |
| “Đúng audience thì được mọi action.” | Scope và domain authorization vẫn bắt buộc. |
| “AS trả aud luôn trong mọi RFC 7662 response.” | Metadata ngoài active phụ thuộc AS/profile; contract phải quy định. |
| “Client gửi resource thì AS phải cấp.” | AS phải authorize resource theo Client/grant/consent/policy. |
| “Chỉ cần lấy Host header làm expected audience.” | Host/request routing không phải trust source mặc định. |
| “Có thể lowercase/xóa slash để match URI.” | Canonicalization phải theo contract, không tự ý làm thay đổi identity. |
| “Substring contains orders là đủ.” | Có thể chấp nhận resource khác; exact matching. |
| “Wildcard internal-platform tiện hơn.” | Mở rộng blast radius và làm yếu resource isolation. |
| “Một token nhiều audiences luôn tốt vì giảm token requests.” | Multi-audience mở rộng trust boundary; cần review. |
| “Token của Orders có thể forward sang Payments nội bộ.” | Payments phải reject nếu audience không dành cho Payments. |
| “Gateway audience tự động bao gồm mọi downstream.” | Gateway và downstream là resources khác nhau trừ khi policy nói rõ. |
| “Token exchange chỉ đổi chuỗi token.” | AS phải authorize delegation, actor, audience và scope. |
| “Token exchange có thể cấp scope rộng hơn token gốc.” | Không vượt grant/delegation policy. |
| “mTLS connection làm sai audience trở nên hợp lệ.” | mTLS xác thực hop; audience vẫn cần match. |
| “Cache theo subject giúp tránh lưu token.” | Một subject có nhiều tokens khác nhau; cache có thể privilege bleed. |
| “Cache key chỉ cần token hash.” | Cần issuer/resource/policy context và safe token identity. |
| “Cache hit không cần kiểm audience.” | Cached metadata phải được bind resource và policy version. |
| “AS timeout là active:false.” | Timeout là technical failure, không chứng minh token inactive. |
| “Thiếu aud có thể default theo API hiện tại.” | Missing required audience phải fail closed trừ binding thay thế được enforce. |
| “Mọi token active đều là access token.” | Cần kiểm token type/profile; refresh token không được dùng như access token. |
| “Một audience per tenant luôn tốt.” | Có thể tạo cardinality/config explosion; tenant thường là authorization context riêng. |
| “Tenant header chứng minh tenant của token.” | Header chỉ là request context; phải xác minh bằng trusted identity/policy. |
| “Audience đúng là đủ cho multi-tenant.” | Vẫn cần tenant/object-level authorization. |
| “Alias có thể giữ mãi.” | Alias phải có owner, sunset và deprecation. |
| “Đổi hostname không ảnh hưởng audience.” | Nếu URI audience gắn hostname, cần migration/alias plan. |
| “Zero audience mismatch chứng minh policy đúng.” | Có thể validator/telemetry chưa chạy; cần synthetic tests và freshness. |
| “Một region pass thì toàn hệ thống pass.” | Cần kiểm mọi regions, cache, AS nodes và config revisions. |
| “Introspection caller auth ràng buộc audience tự động.” | Chỉ khi AS profile enforce caller/resource binding rõ. |
| “Scope prefix có thể thay audience.” | Scope không xác định intended resource. |
| “Audience có thể được sửa tại gateway.” | Không sửa token metadata; dùng AS token exchange hoặc đúng issuance. |
| “AS active response có thể log để debug.” | Response có thể chứa PII/permissions; log bounded metadata. |
| “RS có thể chấp nhận missing aud cho legacy vô thời hạn.” | Legacy policy cần boundary, owner và sunset; high-risk routes fail closed. |

## 22. Câu hỏi tự kiểm tra và bài thực hành

### 22.1. Câu hỏi khái niệm

1. Audience trong access token trả lời câu hỏi nào?
2. Audience khác issuer, subject và Client ID ra sao?
3. Audience khác scope như thế nào?
4. Vì sao opaque token vẫn cần audience?
5. Vì sao active:true không đủ để authorize request?
6. RFC 7662 quy định field nào là cốt lõi trong introspection response?
7. Vì sao không giả định mọi AS trả aud?
8. Resource Indicator trong RFC 8707 dùng để làm gì?
9. Client gửi resource có đồng nghĩa AS phải cấp token cho resource đó không?
10. Resource URI và audience identifier cần canonicalization như thế nào?

### 22.2. Câu hỏi thiết kế AS–RS

11. Một resource catalog cần những thông tin nào?
12. Vì sao staging và production cần audience tách biệt?
13. Khi nào dùng audience URI, URN hoặc stable logical identifier?
14. Vì sao không dùng pod IP làm audience?
15. AS cần kiểm những policy nào trước khi bind token với audience?
16. Introspection response chỉ có active thì RS có thể làm gì để chứng minh resource binding?
17. Khi nào resource-specific introspection endpoint/caller có thể là binding thay thế?
18. Vì sao introspection caller identity không tự động chứng minh token audience?
19. Nếu aud là string, RS kiểm như thế nào?
20. Nếu aud là array, RS xử lý multi-audience ra sao?

### 22.3. Câu hỏi authorization và architecture

21. Vì sao audience đúng vẫn cần scope?
22. Vì sao scope đúng vẫn không sửa được audience sai?
23. Audience và tenant khác nhau như thế nào?
24. Vì sao object-level authorization vẫn cần sau audience/scope?
25. Khi nào single-audience token phù hợp?
26. Multi-audience token có thể làm tăng blast radius ra sao?
27. Khi nào token exchange phù hợp hơn forward token?
28. Token exchange phải kiểm subject, actor, audience và scope ra sao?
29. Gateway pass-through khác gateway terminate/exchange như thế nào?
30. Vì sao mTLS không thay audience validation?

### 22.4. Câu hỏi implementation và operations

31. Expected audience phải lấy từ nguồn nào?
32. Vì sao không dùng substring/prefix matching?
33. Spring Security OpaqueTokenIntrospector có thể được decorate để kiểm audience thế nào?
34. Nếu introspection thiếu audience, RS nên xử lý ra sao?
35. Vì sao cache key theo subject có thể gây privilege bleed?
36. Cache TTL cần bị giới hạn bởi những deadline nào?
37. Vì sao không cache timeout thành active:false?
38. Khi AS outage và cache miss, RS phải làm gì?
39. Những metric nào giúp phát hiện audience mismatch hoặc config drift?
40. Khi token bị accept ở wrong resource, runbook cần những bước nào?

### 22.5. Bài thực hành A — thiết kế audience catalog

Một platform có Orders, Payments, Inventory và Profile APIs, mỗi API có staging/production. Thiết kế canonical audience identifiers, owner, environment, scope namespace, allowed Client registrations, introspection profile và sunset policy cho aliases. Giải thích vì sao không dùng một audience internal-platform.

### 22.6. Bài thực hành B — đánh giá introspection response

Cho response synthetic:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:read",
  "client_id": "mobile-shop",
  "exp": 1893492600
}
~~~

Hãy xác định kết quả khi request tới Orders API, Payments API, và Payments API với hành động refund. Phân biệt audience validation, scope authorization và domain permission.

### 22.7. Bài thực hành C — multi-audience hay token exchange

Một BFF gọi Orders rồi cần truy vấn Payments để hiển thị trạng thái thanh toán. So sánh token multi-audience với token exchange theo RFC 8693: privilege, actor/subject semantics, AS capacity, token lifetime, cache và audit. Đề xuất phương án.

### 22.8. Bài thực hành D — cache cross-resource

Một user có hai opaque tokens: token A dành Orders, token B dành Payments. Cache đang key theo subject. Dựng test chứng minh authority/audience có thể bleed; thiết kế lại cache key và hard TTL.

### 22.9. Bài thực hành E — xử lý sai audience

AS vô tình cấp token Payments audience cho Orders Client. Hãy lập runbook: freeze cohort, identify impacted tokens/RS, revoke nếu cần, sửa resource policy, invalidate cache, kiểm mọi regions và bổ sung negative tests.

**Ghi nhớ:** **Audience xác định Resource Server nhận token.** Với opaque access token, RS thường phải lấy metadata này từ trusted introspection response hoặc một resource-specific binding được AS enforce. active:true chỉ xác nhận trạng thái token theo AS profile; nó không cho phép mọi API dùng token. Dùng resource identifiers ổn định, exact matching, scope riêng theo resource, tenant/object checks ở business layer và cache có resource context. Single-audience là lựa chọn mặc định an toàn hơn khi APIs có trust boundaries khác nhau; multi-audience và token exchange cần policy rõ, delegation hợp lệ và kiểm thử cross-resource.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, grants and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token usage and resource error semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata including audience.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource parameter and resource targeting.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated token exchange, subject and actor semantics.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mutual TLS and sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): audience claim semantics in JWT.
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque introspection and principal mapping.
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): bearer token resolution and authentication.
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspector extension point.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny-by-default authorization.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level and function-level authorization risks.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): HTTP telemetry attributes and instrumentation.
