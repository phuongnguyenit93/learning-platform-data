# Boundary giữa API khi có nhiều Resource Server sử dụng opaque access token

> **Chương:** Nhiều resource server  
> **Bài học:** Boundary giữa API  
> **Phạm vi:** OAuth 2.0 opaque access token, Authorization Server (AS), nhiều Resource Server (RS), RFC 7662 Token Introspection, audience/scope/issuer, Spring Security Resource Server, API gateway và microservices.  
> **Mục tiêu:** Thiết kế và kiểm thử **ranh giới tin cậy giữa các API** để một token được cấp cho Orders không tự nhiên dùng được ở Billing, dữ liệu và quyền của RS này không bị tái sử dụng ở RS khác, đồng thời phân biệt đúng token forwarding, token exchange, service-to-service authorization, cache, tenant, sender binding và identity propagation.

## 1. “Boundary giữa API” là gì?

**API boundary** là ranh giới mà tại đó một dịch vụ phải xác lập lại các điều kiện tin cậy trước khi nhận request và cho phép truy cập tài nguyên của **chính dịch vụ đó**.

Ví dụ có ba API:

```text
Orders API  -> xem và sửa đơn hàng
Billing API -> xem hóa đơn và quản lý thanh toán
Profile API -> xem hồ sơ người dùng
```

Cả ba có thể cùng tin một Authorization Server và nhận **opaque access token**, nhưng **không nên coi một token active ở AS là được phép sử dụng tại cả ba**.

Ví dụ:

```text
Token T_orders:
  active = true
  audience = https://api.example.com/orders
  scope = orders:read
  subject = alice

Orders API  => có thể nhận T_orders để kiểm quyền đọc đơn
Billing API => phải từ chối T_orders nếu không có Billing audience
Profile API => phải từ chối T_orders nếu không có Profile audience
```

Đây không chỉ là cách tổ chức mạng hay package code. API boundary là **hợp đồng bảo mật** gồm issuer, audience, scope, subject/tenant, quyền sở hữu dữ liệu, transport, credentials và cả metadata mà AS cho RS nhìn thấy.

## 2. Tại sao cùng một Authorization Server vẫn cần chia boundary?

Một AS có thể phục vụ hàng trăm OAuth clients và nhiều RS. AS xác nhận một token “đang active” không đồng nghĩa mọi RS đều là người nhận hợp lệ.

Nếu một API chỉ làm:

```text
T -> AS introspection -> active=true -> ALLOW
```

thì bất kỳ token active nào thuộc cùng hệ sinh thái có nguy cơ trở thành **vé thông hành toàn cục**.

Luồng đúng phải gần với:

```text
T -> AS introspection / trusted cached result
  -> active=true
  -> đúng issuer
  -> đúng audience của API này
  -> scope/entitlement phù hợp hành động
  -> đúng principal/tenant/owner
  -> sender binding đúng nếu cần
  -> ALLOW hoặc DENY
```

**Tập token đang active** thường lớn hơn **tập token được phép gọi một API**. Việc giới hạn tập này là cốt lõi của API boundary.

## 3. Sơ đồ ba Resource Server với ranh giới riêng

```mermaid
flowchart LR
    Client[OAuth client] -->|Bearer token cho Orders| Gateway[API gateway]
    Gateway --> Orders[Orders Resource Server]
    Gateway --> Billing[Billing Resource Server]
    Gateway --> Profile[Profile Resource Server]
    Orders -->|introspect, RS credential Orders| AS[Authorization Server]
    Billing -->|introspect, RS credential Billing| AS
    Profile -->|introspect, RS credential Profile| AS
    Orders --> ODB[(Orders DB)]
    Billing --> BDB[(Billing DB)]
    Profile --> PDB[(Profile DB)]
```

Cần đọc sơ đồ theo hai chiều:

1. **Inbound:** gateway đưa request tới API đích; API đó xác thực token theo **policy của mình**.
2. **Introspection outbound:** mỗi RS gọi AS bằng credential/registration đáng tin dành cho RS đó; AS có thể trả projection khác nhau theo caller.
3. **Data:** mỗi API kiểm owner/tenant và quyền với dữ liệu nó quản lý, không tự tin quyết định của API khác.
4. **Internal calls:** nếu Orders gọi Billing, phải có **credential được Billing cho phép**, không mặc định chuyển nguyên token Orders.

Gateway giúp routing, TLS hoặc các chính sách edge; **nó không tự xóa trust boundary của các backend**.

## 4. Bốn danh tính cần phân biệt trong một request

Xét browser gọi Orders API:

| Giá trị | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **End-user subject** `sub` | `orders-alice-4d2` | Chủ thể có thể là người dùng cuối |
| **OAuth client** `client_id` của token | `storefront-web` | Ứng dụng xin/được cấp token |
| **Resource Server** | `orders-rs` | API đang bảo vệ tài nguyên |
| **Introspection caller** | `orders-rs-introspect-client` | Danh tính/credential dùng để RS hỏi AS |

Các giá trị này **không tự đồng nhất**. Một `storefront-web` có thể phục vụ nhiều người dùng. Một `orders-rs` có thể vừa là RS khi nhận inbound request, vừa là **OAuth client khác** khi gọi Billing hoặc gọi introspection.

Khi test, hãy gọi đúng tên role thay vì dùng biến chung `clientId` cho cả client phát sinh token, RS đang xử lý và caller introspection.

## 5. Hợp đồng RFC 9700: phải kiểm audience ở Resource Server

[RFC 9700, `2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3) đưa ra Best Current Practice: quyền gắn với access token nên giới hạn tối thiểu, đặc biệt token **nên audience-restricted** tới một RS cụ thể hoặc tập nhỏ RS.

Với một token đã audience-restricted, **mỗi RS phải kiểm** token có dành cho mình và **phải từ chối** request nếu không đúng audience.

```text
AS issues token for Orders only.
Orders accepts based on Orders audience and other checks.
Billing receives same token.
Billing checks intended recipients.
Billing rejects even if active=true.
```

Nội dung áp dụng cho cả **opaque token**: audience có thể được AS trả qua **introspection response**, hoặc AS có một caller-specific introspection contract đủ mạnh để ràng buộc token với RS.

**Không hiểu sai:** `active:true` không phải một field mang ý nghĩa “valid for every resource server”.

## 6. RFC 8707: dùng resource indicator để xin đúng token

[RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707.html) định nghĩa tham số `resource` để client chỉ ra API mà nó muốn dùng token.

Ví dụ client yêu cầu token cho Orders:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
&resource=https%3A%2F%2Fapi.example.com%2Forders
&scope=orders%3Aread
```

Trong một request form thực, các trường được ghép thành một body form-urlencoded hợp lệ; ngắt dòng ở ví dụ chỉ để dễ đọc.

AS có thể cấp một opaque token có effective audience tương ứng Orders. `resource`:

- Phải là URI tuyệt đối theo RFC 8707, không chứa URI fragment.
- Nên cụ thể đủ để phân biệt API.
- Có thể là URI định danh, không nhất thiết mọi lúc là endpoint gọi trực tiếp.
- Được AS xử lý theo policy; không phải client muốn resource nào cũng được AS chấp nhận.
- Có thể xuất hiện nhiều lần, nhưng multi-resource token mang rủi ro riêng.

**Không dùng `scope` như một cơ chế thay thế hoàn toàn cho audience**; `orders:read` chỉ nói hành động, không luôn chứng minh resource đích.

## 7. Resource URI, route và audience value không phải luôn trùng chữ

Một hệ thống có:

```text
External URL:   https://api.example.com/v2/orders/123
Resource value: https://api.example.com/orders
Gateway route:  /v2/orders/**
Backend host:   http://orders.svc.cluster.local:8080
Audience:       https://api.example.com/orders
```

Điều này **có thể hợp lệ** nếu AS và RS cùng thống nhất resource identifier như một **định danh logic**.

Lưu ý:

- Không lấy backend pod DNS làm expected audience chỉ vì HTTP request cuối chạy qua pod.
- Không tự lấy Host header client kiểm soát làm expected audience.
- Nếu AS ánh xạ `resource` thành một audience string khác, RS phải biết mapping đáng tin.
- Chuẩn hóa URL phải theo contract explicit, không dùng `startsWith` hoặc substring lỏng.
- Version API đổi route không nhất thiết audience đổi; cần quyết định migration rõ.
- Resource URI càng rộng (ví dụ chỉ `https://api.example.com/`) thì boundary giữa Orders/Billing càng yếu.

**Audience là ràng buộc người nhận**, không phải phép khớp URL “gần giống”.

## 8. RFC 7662: AS có thể trả response khác nhau cho từng RS

[RFC 7662, `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) cho phép AS **phản hồi khác nhau cho những protected resources khác nhau** khi họ introspect cùng token.

Ví dụ mô hình hợp lệ theo policy:

```text
Orders introspection caller:
  T -> active=true
       scope=orders:read
       sub=orders-pairwise-7a1

Billing introspection caller:
  T -> active=false
```

Hoặc nếu T cố ý được cấp cho nhiều APIs:

```text
Orders caller:
  active=true, scope=orders:read, sub=orders-pairwise-7a1

Billing caller:
  active=true, scope=billing:read, sub=billing-pairwise-2c9
```

AS có thể giới hạn scope và identity metadata mỗi RS nhận để bảo vệ privacy. Vì vậy **không thể mặc định kết quả introspection là toàn cục bất kể ai gọi**.

Một cache/shared service dùng token làm key nhưng bỏ qua RS identity có nguy cơ biến Orders projection thành Billing projection, phá vỡ cả authorization lẫn quyền riêng tư.

## 9. `active:false` không luôn chỉ có nghĩa token revoked

Theo RFC 7662, khi RS caller đã được phép gọi introspection endpoint nhưng **token không active, không tồn tại, hoặc RS không có quyền xem token cụ thể**, AS phải trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Do đó Billing có thể nhận `active:false` khi introspect token chỉ dành cho Orders, dù Orders nhận `active:true`.

Phân biệt:

| Quan sát từ AS | Ý nghĩa |
| --- | --- |
| HTTP 200, `active:true` | Token usable theo AS contract **cho caller đó**, còn phải kiểm policy RS |
| HTTP 200, `active:false` | Không sử dụng token ở RS này, không được suy lý do cụ thể |
| HTTP 401 từ AS | Credential của **RS gọi introspection** sai/không được xác thực |
| AS 429/503/timeout | Không thể có kết luận đáng tin; fail closed |
| Response malformed | Lỗi contract; không tạo principal |

**Không gọi token “bị revoke toàn hệ thống”** chỉ từ một `active:false` của Billing; nó có thể chỉ không được phép nhìn token Orders.

## 10. Ranh giới phải kiểm nhiều lớp chứ không chỉ `aud`

Một Request vào Orders nên thỏa:

```text
1. HTTP Bearer transport accepted by Orders security chain.
2. AS trusted, active=true, token not expired/revoked.
3. Intended audience includes Orders, or equivalent validated AS contract.
4. Required scopes/permissions for action are present.
5. Principal kind (user / machine / delegated) fits endpoint.
6. Tenant context is trusted and matches resource.
7. Owner / ACL / row-level policy permits this object.
8. Sender-binding proof checked where applicable.
9. Response contains only data Orders is authorized to expose.
```

Một token có audience Orders và scope `orders:read` **vẫn không được đọc mọi đơn hàng**. Audience chỉ giới hạn API nhận token; scope chỉ giới hạn hành động; owner/tenant ACL còn giới hạn đối tượng.

Ngược lại, owner/tenant đúng không sửa được một token bị AS revoke hoặc có audience Billing.

## 11. Token substitution: khi token của API này bị dùng ở API khác

Giả sử attacker có token:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Attacker gửi:

```http
GET /api/billing/invoices HTTP/1.1
Authorization: Bearer <orders-token>
```

Billing lỗi nếu code chỉ kiểm:

```java
if (introspectionResult.active()) {
    return invoiceData;
}
```

Billing đúng phải kiểm:

```text
is active AND audience contains Billing
AND scope contains billing:read
AND caller allowed for requested invoice
```

Nếu **không** kiểm audience, đây là dạng **access-token substitution/cross-resource token reuse**. Cùng AS, cùng `sub`, cùng credential issuer không làm Billing được phép bỏ audience validation.

## 12. Multi-audience token: có thể hợp lệ nhưng mở rộng blast radius

RFC 8707 cho phép client yêu cầu nhiều `resource`, nhưng cũng cảnh báo: bearer token có nhiều intended recipients có thể được một RS dùng để gọi RS khác, nên cần mức tin cậy cao giữa họ.

Ví dụ:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing"
  ],
  "scope": "orders:read billing:read"
}
```

Nếu Orders nhận token dạng Bearer, Orders **có khả năng gửi token ấy đến Billing** với cùng quyền trong token. Nếu Orders bị compromise hoặc logs lộ token, attacker có thêm đường truy cập.

Khi thiết kế:

- Ưu tiên **token riêng cho từng audience** khi khả thi.
- Nếu multi-audience là bắt buộc, giới hạn số RS và scopes thật chặt.
- Đánh giá mức tin cậy giữa các RS; mỗi RS có thể thấy token toàn cục.
- Không giả định các RS đều hoạt động ở cùng mức tin cậy.
- Cân nhắc DPoP/mTLS sender constraints để giới hạn việc dùng token bị đánh cắp.
- Giữ nguyên owner/tenant checks ở mọi API.

**Không nhầm “AS cho phép nhiều audience” với “kiến trúc này ít rủi ro”.**

## 13. Scope nên có namespace rõ theo API

Các scope quá chung:

```text
read
write
admin
```

gây rủi ro vì Billing có thể hiểu `read` khác Orders. Một mô hình dễ kiểm hơn:

```text
orders:read
orders:write
orders:cancel
billing:invoice:read
billing:payment:write
profile:read
```

Lợi ích:

- Rule quyền nằm rõ trong domain.
- Giảm nhầm lẫn giữa quyền của RS khác nhau.
- Audit/consent dễ hiểu.
- Test có thể xác nhận Orders không nhận `billing:invoice:read` làm quyền đọc Orders.
- Resource indicators và scope có thể kết hợp để giới hạn privilege.

Tuy vậy **prefix scope không thay audience**. Nếu Billing có một bug nhìn `orders:read` rồi cho qua, namespace cũng không chữa được nếu thiếu policy đúng.

## 14. Phân biệt scope, role, tenant và quyền sở hữu

| Điều kiện | Ví dụ | Nơi kiểm chính |
| --- | --- | --- |
| Audience | `aud=Orders` | AS contract hoặc Orders RS introspector validator |
| Scope | `orders:read` | Spring Security HTTP/method authorization |
| Role nội bộ | `merchant-support` | Entitlement service/AS mapping được tin cậy |
| Tenant | `tenant-A` | Trust context + domain query |
| Owner | `owner=alice` | Orders DB/ACL |
| Session/device | `device-123` bị khóa | AS/session state hoặc domain policy |
| Request intent | `PATCH` vs `GET` | Route/method security |
| Data sensitivity | Đơn hàng có PII | Field-level data policy |

**Một OAuth access token không tự chứng minh người dùng sở hữu mọi resource cùng audience**. API boundary phải giữ cả **coarse-grained** (scope/role) và **fine-grained** (owner/ACL) permissions.

## 15. `sub`, `client_id` và pairwise identifiers giữa các RS

AS có thể trả cùng subject hoặc pseudonymous subject khác nhau cho Orders và Billing:

```text
Orders: sub=orders-user-8f31
Billing: sub=billing-user-29ac
```

Đây có thể là chủ đích **privacy** theo [RFC 7662, `5](https://www.rfc-editor.org/rfc/rfc7662.html#section-5).

Không nên:

- So sánh `sub` của Orders và Billing rồi mặc định chúng phải bằng nhau.
- Đưa một user subject toàn cục vào tất cả service logs để “dễ join”.
- Trả nguyên introspection JSON cho downstream.
- Dùng `client_id` thay cho `sub` khi xác định owner order/invoice.
- Gắn email làm subject key xuyên APIs khi không cần.

Nếu business workflow cần liên kết người dùng giữa APIs, nên dùng **mapping service hoặc delegation contract được kiểm soát**, không phá pairwise identity bằng cách xuất metadata toàn cục.

## 16. Mỗi RS có credential introspection riêng khi khả thi

Ví dụ đăng ký:

```text
orders-rs-introspect-client -> /introspect; allowed view Orders tokens
billing-rs-introspect-client -> /introspect; allowed view Billing tokens
profile-rs-introspect-client -> /introspect; allowed view Profile tokens
```

Phân tách này giảm blast radius:

- Lộ credential Orders không tự cho phép introspect token Billing.
- AS có thể áp per-caller token disclosure policy.
- Audit ghi đúng protected resource nào đã hỏi token.
- Rotation/revoke credential của một RS không cần làm tất cả API gián đoạn.
- Cache namespace tương ứng với caller identity.

**Ràng buộc không phải chỉ đổi tên `client-id`.** AS phải thực sự xác thực và **ủy quyền** caller đến introspection resource/tokens, theo RFC 7662.

Không dùng một credential siêu quyền cho toàn hệ thống chỉ vì tiện cấu hình nếu không có lý do/threat model và compensating controls.

## 17. Introspection request: token thuộc client khác credential của RS

Client → Orders:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
```

Orders → AS:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<orders-access-token>
```

Có hai bí mật riêng:

1. **Bearer access token** do client trình Orders.
2. **Introspection caller credential** do Orders dùng để được AS cho phép hỏi token.

Không gửi raw token bằng URL query. Không forward RS Basic secret cho downstream. TLS trust/hostname checks, redirects và egress allowlist phải đúng AS đã đăng ký.

Nếu AS trả HTTP 401 vì introspection caller secret sai, đó là lỗi RS–AS, **không phải bằng chứng user token đã bị revoke**.

## 18. “Cùng namespace service” không có nghĩa cùng trust boundary

Trong Kubernetes:

```text
orders.default.svc.cluster.local
billing.default.svc.cluster.local
profile.default.svc.cluster.local
```

Các service có thể cùng cluster, namespace, service mesh hoặc nhóm phát triển. Nhưng:

- Một pod bị compromise có thể gọi services khác.
- Network ACL có thể bị cấu hình nhầm.
- API gateway có thể route nhầm.
- Internal HTTP headers có thể bị giả mạo.
- Một service có thể xử lý dữ liệu tài chính nhạy cảm hơn service khác.
- JWT/opaque token loại khác cũng không thay nhu cầu kiểm resource scope.

**Network locality ≠ authorization.** Service trong mạng riêng vẫn cần credential, audience, scope và access policy đúng khi thực hiện hành động nhạy cảm.

mTLS service identity là một lớp tốt cho caller authentication, nhưng không luôn biểu diễn **user-level authorization** và không tự kiểm owner/tenant.

## 19. Gateway có kiểm token thì backend còn cần làm gì?

Có ba kiến trúc thường gặp:

| Kiến trúc | Đặc điểm | Rủi ro phải kiểm |
| --- | --- | --- |
| **Gateway chỉ route, RS tự introspect** | Mỗi API sở hữu policy/token validation | AS load và consistency giữa APIs |
| **Gateway xác thực chung, RS kiểm claims/permission** | Edge xác minh token, truyền danh tính qua trust boundary nội bộ | Header forgery, gateway audience quá rộng, backend bỏ ACL |
| **Gateway/token exchange + RS xác thực downstream token** | Gateway lấy token đúng audience backend | Complexity, session/delegation và exchange policy |

Không có mẫu đúng cho mọi hệ thống. Nếu gateway là nơi duy nhất thực thi bearer authentication:

- Backend phải **không thể bị gọi trực tiếp** bởi client không qua gateway, hoặc có cơ chế xác thực tương đương.
- Identity context phải được **ký/ràng buộc với gateway đáng tin**, không tin raw `X-User-Id` từ Internet.
- Gateway phải chọn policy đúng từng RS, không cho mọi token active qua.
- Backend vẫn phải kiểm **business owner/tenant/ACL**.
- Gateway và backend phải thống nhất scope, audience, expiry, revoke/caching SLO.

**Gateway `200 authorized` không phải một permission toàn năng cho mọi endpoint downstream.**

## 20. Vì sao forward token Orders nguyên vẹn sang Billing là sai mặc định?

Luồng anti-pattern:

```mermaid
sequenceDiagram
    participant Client
    participant Orders
    participant Billing
    participant AS

    Client->>Orders: Bearer T_orders
    Orders->>AS: introspect T_orders
    AS-->>Orders: active=true, aud=Orders
    Orders->>Billing: Bearer T_orders
    Billing->>AS: introspect T_orders
    AS-->>Billing: active=false hoặc aud=Orders
    Billing-->>Orders: DENY
```

**Đây là hành vi đúng nếu T_orders không được cấp cho Billing.** Orders không được sửa header hoặc “đọc metadata rồi thay audience” để ép Billing nhận token.

Để Orders gọi Billing hợp pháp, có thể:

- **Client credentials:** Orders xin app-token dành riêng Billing để làm thao tác hệ thống được phê duyệt.
- **Token exchange/on-behalf-of:** Orders trao đổi token được phép tại AS để lấy delegated token đúng Billing audience/scope.
- **Dedicated service delegation:** dùng một cơ chế domain authorization có xác thực và audit phù hợp.

Chọn mẫu theo việc Billing cần biết **ứng dụng Orders** hay cần biết cả **người dùng Alice được ủy quyền**.

## 21. RFC 8693: token exchange khi cần gọi downstream thay user

[RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html) cho phép một client trao đổi subject token (và có thể actor token) để xin một security token thích hợp cho tài nguyên downstream.

Luồng minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant Alice as User/Client
    participant Orders as Orders API
    participant AS as Authorization Server
    participant Billing as Billing API

    Alice->>Orders: Bearer T_orders (aud Orders)
    Orders->>Orders: Validate T_orders, authorize operation
    Orders->>AS: Token exchange subject_token=T_orders, resource=Billing, scope=billing:invoice:read
    AS->>AS: Verify grant, caller Orders, delegation, requested audience
    AS-->>Orders: T_billing (aud Billing, limited scope)
    Orders->>Billing: Bearer T_billing
    Billing->>AS: Introspect T_billing using Billing caller credentials
    AS-->>Billing: active=true, aud Billing, delegated context
    Billing->>Billing: Verify scope + owner/tenant/actor policy
    Billing-->>Orders: Authorized invoice data
```

**AS phải kiểm Orders có quyền xin exchange hay không**. Orders không được tự đúc `T_billing` hoặc thay scope bằng string tùy ý.

RFC 8693 mô tả protocol; semantics **user delegation, act-as, audit actor, token lifetime, revocation propagation** cần contract AS/app rõ ràng.

## 22. HTTP token exchange tối giản và các kiểm tra

Một ví dụ với `subject_token`:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-exchange-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<orders-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.com%2Fbilling
&scope=billing%3Ainvoice%3Aread
```

Form fields trên được hiển thị nhiều dòng để dễ đọc; client thật phải encode và gửi body hợp lệ. Credential `<orders-exchange-client-credentials>` là **credential của Orders khi đóng vai OAuth client**, không phải HTTP Bearer token của user và có thể khác introspection credential.

AS trả về có thể gồm:

```json
{
  "access_token": "<new-opaque-billing-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "billing:invoice:read"
}
```

**Không mặc định AS hỗ trợ token exchange**. Phải kiểm endpoint, OAuth client authorization, scopes/resources, actor/subject semantics và phản hồi lỗi. Đặc biệt không tin rằng token output sẽ mang mọi claim của token input một cách máy móc.

## 23. Exchange không tự tạo quan hệ revocation chặt giữa hai token

Một nuance quan trọng của RFC 8693:

- Trao đổi token là **một sự kiện cấp token mới**.
- Không nhất thiết làm token input mất hiệu lực.
- **Revoke token input không tự động revoke mọi output token** theo protocol mặc định.
- Token output có thể có expiry khác, subject/actor metadata khác.
- AS/deployment phải định nghĩa **delegation lineage, expiry limit và revocation propagation** nếu nghiệp vụ yêu cầu.

Ví dụ:

```text
12:00  T_orders issued, expires at 12:30.
12:05  Orders exchanges for T_billing, expires at 12:08.
12:06  T_orders revoked.
12:06  Does T_billing immediately revoke? Depends on AS policy, not guaranteed.
```

Nếu yêu cầu “logout/revoke Alice cắt mọi downstream access”, phải kiểm **output tokens** có được thu hồi/giới hạn theo lineage và SLO không. Không hứa token exchange tự giải quyết revoke toàn graph.

## 24. OBO: subject, actor và confused deputy

Một request “Orders thay Alice gọi Billing” chứa nhiều thông tin:

```text
End-user subject: Alice
Acting service: Orders
Target resource: Billing
Requested action: billing:invoice:read
Business intent: invoice linked to Alice's order
```

Một AS/token exchange profile có thể thể hiện actor thông qua `act` metadata, hoặc cơ chế khác. Billing cần kiểm:

- Người dùng nào đang được đại diện?
- Dịch vụ nào đang hành động thay?
- Orders có quyền được ủy quyền hành động đó không?
- Resource/tenant/billing account có thuộc quyền user không?
- Scope có đúng hành động không?
- Token được phát cho Billing, không phải Orders?

**Confused deputy** xảy ra khi một dịch vụ có quyền mạnh hơn bị lợi dụng để thực hiện hành động mà caller thật không được phép. Tránh dùng service credential “Billing admin” để thực hiện mọi request do user điều khiển nếu không có authorization của user và audit.

## 25. Client credentials: khi downstream chỉ cần service identity

Không phải mọi gọi giữa APIs đều cần end-user delegation. Ví dụ Orders gửi sự kiện kế toán đã được phép:

```text
Orders service -> Billing
grant_type=client_credentials
resource=Billing
scope=billing:reconcile
client identity=orders-worker
```

Billing kiểm:

1. Access token active.
2. Audience Billing.
3. `billing:reconcile` authority.
4. OAuth client/workload identity nằm trong allowlist/entitlement.
5. Request payload/khoản giao dịch hợp lệ theo business contract.
6. Không suy có user owner từ `client_id=orders-worker`.

Nếu API Billing là user-only, không tự cho service token qua vì nó có scope giống user. Cần **principal kind policy**: user, machine, delegated khác nhau về ranh giới.

Không tự đặt `sub=client_id` rồi coi đó là một người dùng thật nếu AS không định nghĩa.

## 26. Ranh giới giữa transport identity và application identity

mTLS service mesh có thể xác nhận:

```text
TLS peer identity = spiffe://cluster/ns/orders/sa/orders-service
```

OAuth token có thể xác nhận:

```text
sub = orders-pairwise-alice
aud = Billing
scope = billing:invoice:read
actor = Orders service (nếu AS profile cung cấp)
```

Hai lớp không trùng nhau:

| Lớp | Chứng minh | Không tự chứng minh |
| --- | --- | --- |
| mTLS peer | Kết nối đến từ workload có cert được tin | End-user có quyền đọc invoice 123 |
| OAuth access token | Token active và có audience/scopes theo AS | Caller TCP hiện tại đúng workload nếu bearer có thể bị sao chép |
| DPoP/mTLS-bound token | Proof/cert khớp confirmation | Owner/tenant của mọi invoice |
| Domain authorization | Owner/tenant/business policy | Token issued by trusted AS nếu bỏ authentication |

Có thể kết hợp mTLS workload identity với OAuth token context, nhưng phải kiểm matching/caller binding theo policy; không coi chỉ có mTLS là giấy phép truy cập dữ liệu người dùng.

## 27. Bearer, DPoP và mTLS-bound token khi qua nhiều APIs

Bearer token có tính chất **ai giữ token đều có thể trình nó** cho RS nơi token hợp lệ. Khi nhiều RS có cùng audience, blast radius tăng.

Với DPoP (RFC 9449):

- Access token có thể gắn với key thumbprint `cnf.jkt`.
- RS cần kiểm DPoP proof signature, public key, `htu`/`htm`, `ath`, freshness, `jti` và nonce khi áp dụng.
- Token dành cho Orders mà được exchange thành token Billing có thể có sender binding phù hợp **client Orders gọi Billing**, không mặc nhiên copy proof từ client ban đầu.
- DPoP proof cho `GET /orders` không thể được tái sử dụng như proof cho `POST /billing`.

Với mTLS (RFC 8705):

- Access token có thể bound tới certificate thumbprint `cnf.x5t#S256`.
- Billing phải kiểm client certificate của **kết nối tới Billing** phù hợp binding.
- TLS termination tại gateway/mesh cần trust contract; không lấy cert thumbprint từ header Internet client tùy khai.

**Introspection trả `active:true` kèm `cnf` chưa chứng minh sender hiện tại sở hữu khóa**. Phải kiểm ở request boundary đúng API.

## 28. Issuer boundary: không trộn AS staging và production

Ví dụ:

```text
https://auth-staging.example.com
https://auth.example.com
```

Nếu Orders production chấp nhận token staging vì cùng `scope=orders:read`, đây là lỗi **issuer isolation**.

Mỗi RS cần:

- Allowlist issuer/trust configuration chính xác.
- Introspection endpoint, client credentials và TLS trust tương ứng.
- Không route sang issuer khác chỉ vì token có prefix “stage”.
- Không chấp nhận issuer từ `X-Issuer` không đáng tin.
- Cache namespace tách environment/issuer/RS.
- Không dùng một `client_secret` test ở production.
- Khi AS outage, không thử “AS nào trả active thì dùng” qua các issuers độc lập.

Vì opaque token không có payload tự kiểm, RS không thể quyết định issuer đáng tin chỉ bằng cách giải mã token. Routing multi-issuer phải dựa trên **context đã được xác minh hoặc trusted configuration**.

## 29. Multi-tenant boundary bổ sung chiều thứ tư

Một Orders RS có thể phục vụ nhiều tenants:

```text
Issuer=Auth
Audience=Orders
Scope=orders:read
Tenant=tenant-A
Subject=alice
```

Client Alice gửi:

```http
GET /api/orders/B-201 HTTP/1.1
Authorization: Bearer <token-for-tenant-A>
X-Tenant-Id: tenant-B
```

Orders không được dùng header `X-Tenant-Id` không đáng tin để chuyển sang tenant B nếu principal/AS contract không cho phép.

Ranh giới cần kiểm:

- Tenant trong token/AS projection hoặc trusted membership mapping.
- Tenant của resource.
- Tenant của cache context và index/query.
- Permission khi user có nhiều tenant (cách chọn active tenant đáng tin).
- Delegation tenant khi Orders gọi Billing.
- Không lấy global `sub` và tự suy tenant mọi nơi.

**Audience Orders đúng vẫn chưa đủ** khi đối tượng nằm ở tenant khác.

## 30. Owner/ACL: qua boundary không được bỏ kiểm tài nguyên

Giả sử token hợp lệ cho Orders:

```text
aud=Orders
scope=orders:read
sub=alice
tenant=tenant-A
```

Orders cần truy vấn:

```sql
SELECT id, owner_subject, tenant_id, total_amount
FROM orders
WHERE id = :requested_order_id
  AND owner_subject = :trusted_subject
  AND tenant_id = :trusted_tenant;
```

Khi Orders gọi Billing để lấy invoice liên quan, Billing vẫn phải kiểm invoice đó được phép truy cập theo delegated subject/actor/service policy; không coi “Orders bảo có quyền” là sự thật tuyệt đối.

Một backend BFF/gateway hay message broker có thể giúp truyền context, nhưng ranh giới dữ liệu và quyền **không tự chuyển giao**.

## 31. Caching introspection phải partition theo RS caller

Vì RFC 7662 cho phép per-RS projection, cache key chỉ dựa token là **không đủ** khi nhiều resource servers dùng chung cache.

Sai:

```text
cache[HMAC(T)] -> {active:true, scope:orders:read, sub:orders-alice}
Billing asks T -> cache hit Orders response
```

Một key mẫu:

```text
issuer_id
  | introspection_caller_id
  | resource_server_id
  | expected_audience
  | trusted_tenant_context (nếu projection phụ thuộc tenant)
  | policy_version
  | HMAC-SHA256(K_cache, raw_access_token)
```

Các nguyên tắc:

- Không lưu raw token trong cache key/log/metrics.
- HMAC key được quản lý như secret, không dùng hash ngắn làm token surrogate.
- Cache positive TTL không vượt `exp` nếu AS trả trường này.
- Cache hết TTL + AS outage = không có principal mới đáng tin.
- Không tái dùng scope/projection của Orders cho Billing.
- Nếu AS per-RS trả pairwise `sub`, cache không làm mất tính pairwise.
- Cache invalidation/revocation phải tới mọi RS instances theo SLA.

**Một shared cache “tiết kiệm 80% introspection calls” có thể làm yếu API boundary nếu namespace không đúng.**

## 32. Revocation window giữa API không nhất thiết giống nhau

Một token được AS revoke ở `t0`:

```text
Orders RS: cache TTL 5 seconds
Billing RS: cache TTL 60 seconds
Profile RS: no cache
```

Nếu token multi-audience, thời điểm từng RS thấy `active:false` có thể khác. Do đó các API có thể đưa ra quyết định không nhất quán trong khoảng thời gian sau revoke.

Nên thiết kế:

- SLO revoke-to-deny riêng cho từng API/rủi ro.
- Expiry và cache TTL tính theo giới hạn của từng RS.
- Invalidation events nếu cần gần real time.
- Không giả định logout/revoke refresh token tự đồng nghĩa mọi access tokens revoked.
- Quan sát AS replica lag và L1/L2 cache staleness.
- Test đồng thời các RS, không chỉ một endpoint.
- High-risk Billing operations có thể yêu cầu fresh authorization.

**Ràng buộc audience không giải quyết revocation; và revocation nhanh không giải quyết audience substitution.** Đây là hai điều kiện độc lập.

## 33. Shared gateway cache và nguy cơ tráo projection

Một gateway có thể cache response introspection cho tất cả APIs. Nếu nó dùng duy nhất fingerprint token làm key:

```text
1. Client gửi T_orders qua gateway.
2. Gateway introspects cho Orders -> active=true.
3. Client gửi T_orders đến /billing.
4. Gateway cache hit active=true, route đến Billing.
5. Backend tin gateway -> có thể bỏ audience kiểm sai.
```

Để gateway đóng vai PDP/authorization proxy đáng tin:

1. Cache key gắn với **route/resource audience** và caller registration.
2. Gateway phải có policy **theo từng API**, không chỉ active.
3. Backend không được bị bypass trực tiếp.
4. Identity headers được bảo vệ end-to-end và client-supplied headers bị strip.
5. Backend tiếp tục kiểm owner/tenant/ACL.
6. AS per-RS projection và privacy được bảo toàn.
7. Audit ghi policy decision, không log raw token.
8. Test request trái audience qua gateway trả deny.

**Kiến trúc centralized auth không đồng nghĩa centralized “allow everything”.**

## 34. Ranh giới trong Spring Security: mỗi ứng dụng có resource-server policy riêng

Một ứng dụng Orders riêng có thể cấu hình:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
```

Một Billing service riêng có giá trị khác:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: billing-rs
          client-secret: ${BILLING_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/billing
```

**Phân biệt properties chuẩn và tự định nghĩa:**

- `spring.security.oauth2.resourceserver.opaquetoken.*` là properties Spring Boot.
- `app.security.expected-issuer`/`expected-audience` là **application-specific**: phải có code bind và thực thi kiểm.
- Không có gì bảo đảm chỉ đặt `expected-audience` trong YAML là Spring Security sẽ tự validate audience.
- Mỗi RS phải dùng secret đúng AS client registration, qua secret manager/environment.

Nếu tự khai báo custom bean `OpaqueTokenIntrospector`, cần kiểm nó thực sự dùng URI, client credentials và audience tương ứng, không bỏ qua auto-config một cách vô tình.

## 35. Java: validator audience cho opaque introspection

Một decorator tối giản cho Orders:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceBoundIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        if (principal == null || principal.getAttributes() == null) {
            throw new BadOpaqueTokenException("Invalid introspection principal");
        }

        Object audience = principal.getAttribute("aud");

        boolean allowed = (audience instanceof String value
                && expectedAudience.equals(value))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!allowed) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        // Không tự thêm scope, role hoặc user metadata.
        return principal;
    }
}
```

**Hợp đồng giả định:** AS trả `aud` dạng String hoặc collection; nếu vắng, wrapper **fail closed**. RFC 7662 coi `aud` tùy chọn, nên nếu AS dùng cơ chế **caller-specific `active`** không xuất `aud`, cần có trust contract khác được chứng minh qua integration test — không tự tắt audience enforcement.

Wrapper này **không tự kiểm issuer/expiry/tenant/DPoP** và chưa phải production policy hoàn chỉnh; các điều kiện đó phải được AS/RS xử lý theo contract.

## 36. Khởi tạo delegate độc lập để tránh circular dependency

Với Spring Security APIs tương thích builder:

```java
@Configuration(proxyBeanMethods = false)
class OrdersIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersOpaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String rsSecret,
            @Value("${app.security.expected-audience}")
                String audience) {

        OpaqueTokenIntrospector http =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(rsClientId)
                .clientSecret(rsSecret)
                .build();

        return new AudienceBoundIntrospector(http, audience);
    }
}
```

**Snippet cần imports và Spring Security/Boot BOM phù hợp release thực tế.** Không inject một `OpaqueTokenIntrospector` vào chính `@Bean OpaqueTokenIntrospector` mà không qualifier/delegate riêng; có thể tạo vòng phụ thuộc.

Để xác nhận code có dùng đúng bean:

- Gửi raw `Authorization: Bearer test-T` qua Spring filter.
- Stub AS trả active=true nhưng `aud=Billing`.
- Orders phải reject.
- Verify AS stub nhận request bằng **Orders introspection client**.
- Nếu test chỉ dùng `.with(opaqueToken())`, nó bỏ qua introspection/validator này.

## 37. Multiple SecurityFilterChain trong một Spring Boot process

Đôi khi Orders và Billing nằm trong **cùng JVM** nhưng khác route. Khi đó mỗi chain có thể dùng introspector khác:

```java
@Configuration(proxyBeanMethods = false)
class MultiApiSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
                OpaqueTokenIntrospector orders) throws Exception {

        http.securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(orders)));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain billingChain(
            HttpSecurity http,
            @Qualifier("billingIntrospector")
                OpaqueTokenIntrospector billing) throws Exception {

        http.securityMatcher("/api/billing/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/billing/**")
                    .hasAuthority("SCOPE_billing:invoice:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(billing)));

        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

Đây là **bản mẫu định hướng**; cần đầy đủ imports và chính sách CSRF/CORS, actuator, health/management, API version và endpoint-specific rules của ứng dụng thật.

Những điểm sống còn:

- `securityMatcher` **chọn cả filter chain**.
- `requestMatchers` **quyết định quyền trong chain đã chọn**.
- Chain được đánh giá theo `@Order`; **first matching chain wins**.
- Nếu không có chain phù hợp, request có thể không được Spring Security bảo vệ.
- Fallback `denyAll` giúp tránh route mới vô tình công khai.
- `ordersIntrospector` và `billingIntrospector` phải dùng caller credentials/audience khác nhau.

**Không copy một chain generic `anyRequest().authenticated()` rồi đặt trước hai chains chuyên biệt**, vì nó có thể match trước và phá policy phân API.

## 38. Bẫy matcher: URL trùng và route không được bảo vệ

Các tình huống nguy hiểm:

```text
/orders/** and /orders-admin/**  -> naive prefix confusion
/api/** first, /api/billing/** second -> broad chain captures Billing
/api/v1/orders/** protected; /api/v2/orders/** forgotten
/actuator/** or /internal/**  -> accidentally exposed
/graphQL route can reach Billing data via Orders resolver
```

Test phải có:

- Route happy-path của từng API.
- Wrong audience ở từng route.
- Các path gần giống, encoded/normalized variants.
- API version mới/cũ và trailing slash.
- OPTIONS/preflight theo CORS policy.
- Admin, actuator, diagnostics, export/download và batch routes.
- Fallback cho unknown routes.
- Reverse proxy path rewriting và forwarded headers.
- Không có route nào bypass security chain do matcher không khớp.

**Một token bị từ chối ở `/api/billing/**` nhưng được chấp nhận ở `/internal/billing/**` vẫn là boundary failure.**

## 39. Client outbound: không lấy inbound Authentication để dùng tùy tiện

Một anti-pattern trong Orders:

```java
String token = extractBearerTokenFromCurrentRequest();
webClient.get()
    .uri("https://api.example.com/billing/invoices")
    .headers(h -> h.setBearerAuth(token))
    .retrieve();
```

Code **tự forward token Orders** cho Billing. Nếu Orders token không có Billing audience thì Billing phải reject; nếu token vô tình multi-audience thì Orders vừa được trao một quyền cross-API rộng hơn có thể không cần.

Thay bằng interface thiết kế rõ:

```java
interface BillingCredentialProvider {
    String obtainBillingTokenFor(BillingCallContext context);
}
```

Provider đó phải thực hiện **client credentials** hoặc **token exchange** qua AS với scopes/resource/actor phù hợp, kiểm token response và lưu trữ credential an toàn.

**Không khuyên build raw token strings thủ công**; trong Spring app thực tế có thể dùng OAuth2 Client support/authorized client manager hoặc thư viện token exchange được kiểm soát, nhưng các extension/phiên bản khác nhau cần test.

## 40. Outbound HTTP client và SSRF/token leakage

Ngay cả khi có token Billing đúng audience, nếu URL đích do user điều khiển:

```text
User submits:
  callback_url = https://evil.example/collect

Orders creates Billing token T_billing.
Orders sends Authorization: Bearer T_billing to callback_url.
```

Access token bị lộ.

Ranh giới outbound:

- URL Billing lấy từ trusted service discovery/config, không từ unvalidated request.
- Egress allowlist và DNS/TLS hostname verification.
- Không follow redirect cross-origin kèm Bearer token/RS secret.
- Không log full HTTP Authorization headers.
- Scope và TTL tối thiểu cho token downstream.
- Token exchange/client credential service có quyền hạn nhỏ, không “admin all billing”.
- Không đính kèm inbound token mặc định vào mọi HTTP request qua global interceptor.

**Token đúng audience vẫn là bí mật**; phải bảo vệ đường chuyển nó tới đúng recipient.

## 41. Identity headers: chỉ tin qua trust boundary đã xác thực

Một edge proxy có thể truyền:

```http
X-Authenticated-Subject: orders-sub-42
X-Authenticated-Tenant: tenant-A
X-Authenticated-Scope: orders:read
```

Nếu backend cho phép Internet client gửi trực tiếp các headers này, attacker có thể giả identity/scope.

Phải có contract:

1. Edge/gateway strip các headers có tên reserved từ requests không tin cậy.
2. Gateway chỉ thêm headers **sau khi** xác minh token đúng audience.
3. Backend không thể bị gọi bypass gateway hoặc tự xác thực peer bằng mTLS/ký message.
4. Claims có integrity, audience/expiry và replay controls nếu là signed assertion.
5. Backend kiểm owner/tenant/ACL riêng.
6. Audit ghi gateway identity và downstream service identity.
7. Key rotation và fail-closed khi header thiếu/sai.

Không tự biến header thành `OAuth2AuthenticatedPrincipal` nếu không có security provenance có thể kiểm chứng.

## 42. Data leakage xuyên API qua logging, tracing và analytics

RS khác nhau có thể nhận different projection:

```text
Orders: sub=orders-pairwise-42, scope=orders:read.
Billing: sub=billing-pairwise-77, scope=billing:invoice:read.
```

Nếu shared observability system tự log mọi introspection response cùng raw token hoặc global subject, có thể **phá vỡ mục đích privacy của per-RS projection**.

Không log:

- Raw access token/refresh token, Basic AS credentials.
- Toàn bộ introspection JSON.
- Email, username, `sub` toàn cục và raw tenant IDs như high-cardinality metric labels.
- `Authorization` header từ inbound/outbound.
- DPoP proof JWT hoặc mTLS private key material.
- Downstream credentials trong exceptions.

Metrics nên theo category:

```text
introspection_result{resource_server="orders", outcome="active"}
introspection_result{resource_server="billing", outcome="inactive"}
audience_rejection_total{resource_server="billing"}
cross_api_policy_denials_total{resource_server="orders"}
outbound_token_exchange_total{target="billing", result="success"}
```

Đây là metric names minh họa, không tự có trong Spring. Nếu cần correlation subject, dùng controlled mapping/HMAC theo purpose/retention.

## 43. HTTP 401, 403 và AS errors: phân biệt theo boundary

| Tình huống | Ở API nhận request | Ý nghĩa |
| --- | --- | --- |
| Thiếu token | Thường `401` | Chưa authentication |
| Token `active:false` | Thường `401 invalid_token` | Không tạo authenticated principal |
| Token active nhưng audience sai | Reject authentication/policy theo config | Không phải recipient hợp lệ |
| Token active đúng audience nhưng thiếu scope | Thường `403 insufficient_scope` | Authenticated, không đủ quyền hành động |
| Scope đủ, owner/tenant sai | `403` hoặc `404` theo privacy policy | Resource-level deny |
| AS introspection 401 | Không trả dữ liệu; infra/caller credential error | Không kết luận user token revoked |
| AS 429/503/timeout | Fail closed, error mapping rõ | Không thể xác minh |
| Token exchange trả `invalid_target` | Orders không được tự fallback sang audience khác | AS từ chối resource |

**Không cứng nhắc mọi network outage phải trả 401**. Public status có thể phụ thuộc Spring Security exception handler; bất biến là **không có protected data và không tạo principal giả**.

## 44. Threat model: sáu cách boundary bị phá

**1. Token substitution** — Billing chỉ kiểm `active:true`, không kiểm `aud`.

**2. Scope confusion** — Billing dùng scope `read` chung, chấp nhận nhầm token Orders.

**3. Credential over-sharing** — Các RS dùng chung introspection caller có quyền xem mọi token; compromised RS có thể introspect metadata của hệ khác.

**4. Cache poisoning/cross-projection** — Shared cache key chỉ token, trả Orders metadata cho Billing.

**5. Confused deputy/token forwarding** — Orders sử dụng quyền Billing service để làm hành động user chưa được cho phép, hoặc forward token sai audience.

**6. Gateway bypass** — Backend tin `X-User-Id` mà không xác thực gateway, attacker gọi thẳng backend.

**Các cách phòng vệ khác nhau**, không một lớp “kiểm OAuth token” nào tự giải quyết cả sáu.

## 45. Bảng kiểm thử liên API: positive/negative cases

Ví dụ `T_O` là token Orders, `T_B` là token Billing, `T_OB` là multi-audience token đã được AS phê duyệt.

| # | Input và luồng | Kỳ vọng |
| --- | --- | --- |
| 1 | `T_O` → Orders GET, scope Orders read | Có thể pass sau ACL |
| 2 | `T_O` → Billing GET | DENY wrong audience |
| 3 | `T_B` → Billing GET, scope Billing read | Có thể pass sau ACL |
| 4 | `T_B` → Orders GET | DENY wrong audience |
| 5 | `T_O` → Profile GET | DENY |
| 6 | Token active của AS nhưng không có `aud` khi RS yêu cầu | DENY |
| 7 | `aud` là String Orders | Orders nhận nếu conditions khác đạt |
| 8 | `aud` là list chứa Orders | Theo multi-audience policy |
| 9 | `aud` là list chỉ Billing | Orders DENY |
| 10 | Audience `/orders-admin` gần giống Orders | DENY nếu không exact |
| 11 | Token staging → prod Orders | DENY wrong issuer |
| 12 | Token prod → staging Billing | DENY |
| 13 | Token user A tenant A → Orders A object | Có thể pass |
| 14 | Token user A tenant A → Orders tenant B | DENY |
| 15 | Token user A → order của user B cùng tenant | DENY |
| 16 | Token client_credentials service → user-only route | DENY theo principal-kind policy |
| 17 | User token → machine-only reconcile | DENY nếu không được phép |
| 18 | Token Orders chỉ `orders:read` → Orders POST | DENY insufficient scope |
| 19 | Token Billing chỉ `billing:invoice:read` → Orders GET | DENY |
| 20 | Token `active:false` do AS trả | DENY |
| 21 | AS 401 introspection caller | Fail closed, báo lỗi RS–AS |
| 22 | AS timeout | Fail closed, không dữ liệu |
| 23 | Orders RS introspection T_O | AS trả Orders projection |
| 24 | Billing RS introspection T_O | `active:false` hoặc policy-approved projection |
| 25 | Shared cache Orders metadata → Billing | **Không cross-RS hit** |
| 26 | Shared cache issuer staging/prod | Không cross-env hit |
| 27 | Shared cache tenant A/B | Không cross-tenant hit |
| 28 | Cache positive hết `exp` | Không reuse |
| 29 | Revoke T_O khi cache Orders còn TTL | Chỉ trong revocation SLO |
| 30 | AS outage + expired cache | Fail closed |
| 31 | Orders forward T_O nguyên vẹn tới Billing | Billing DENY |
| 32 | Orders xin T_B qua exchange, audience Billing | Billing có thể pass nếu đúng policy |
| 33 | Exchange request scope lớn hơn grant | AS deny/narrow theo contract |
| 34 | Exchange caller Orders không được phép exchange | AS deny |
| 35 | Revoke T_O sau khi issue T_B | Theo explicit revocation propagation policy |
| 36 | Orders service credential gọi Billing | Chỉ machine routes/entitlements được phép |
| 37 | Browser thêm `X-User-Id` rồi gọi gateway | Headers bị strip/không nâng quyền |
| 38 | Browser gọi trực tiếp backend có trusted headers | Backend reject nếu không có trusted gateway peer |
| 39 | Billing gateway route dùng Orders validator | Test phải phát hiện wrong chain |
| 40 | `/api/billing/**` bị generic chain match trước | Test fail, rule chuyên biệt phải có hiệu lực |
| 41 | Unknown route không có security chain | Deny fallback/không public |
| 42 | Versioned route mới `/api/v2/orders/**` | Policy đúng version |
| 43 | Gateway rewrite route nhưng audience khác | Theo logical audience contract |
| 44 | AS per-RS pairwise `sub` | Không ép global sub |
| 45 | Billing introspection response chứa Orders-only PII | Privacy test fail |
| 46 | DPoP token Orders thiếu proof | Deny sender-bound path |
| 47 | DPoP proof dành Orders request dùng ở Billing | Deny proof htm/htu/ath/binding |
| 48 | mTLS-bound token được trình qua cert khác | Deny |
| 49 | Outbound Billing request redirect sang host lạ | Không forward bearer token |
| 50 | Token exchange credential bị lộ trong logs | Test/redaction fail |
| 51 | AS per-RS credential rotation | RS tương ứng fail closed cho tới khi sửa |
| 52 | AS token active, owner/ACL sai | Deny dù audience/scope đúng |
| 53 | M2M token có client_id không có sub user | Không tự giả user subject |
| 54 | Role admin do client header tự khai | Không tạo authority |
| 55 | Two simultaneous APIs share same token key | Không trộn principal/authorities |
| 56 | Token contains both audiences, only Orders scope | Billing không tự suy `billing:read` |
| 57 | CSRF/CORS preflight ở gateway | Không nhầm browser CORS với auth boundary |
| 58 | Export/download/GraphQL chạm Billing data | Phải áp đúng Billing policy |
| 59 | AS 429/503 nhiều requests | Bounded retry, không accept-any |
| 60 | Introspection policy thay đổi khi rolling deploy | Không dùng cache projection/version cũ sai |

Không phải tất cả ca cần chạy trong unit CI; nhưng **mỗi ranh giới phải có ít nhất một phép kiểm integration và negative case có khả năng phát hiện bypass**.

## 46. JUnit/MockMvc: kiểm Orders không chấp nhận Billing token

Có thể kiểm HTTP pipeline bằng `@SpringBootTest` + `@AutoConfigureMockMvc` và WireMock AS stub. Một skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersAudienceBoundaryIT {

    @Autowired
    MockMvc mvc;

    @Test
    void rejectsBillingAudienceToken() throws Exception {
        // AS stub returns:
        // active=true, aud=["https://api.example.com/billing"]
        // scope="orders:read", sub="alice".
        // Orders custom introspector must be wired to this AS stub.

        mvc.perform(get("/api/orders/A-101")
                .header("Authorization", "Bearer billing-token-for-test"))
            .andExpect(status().isUnauthorized());

        // Verify stub received an introspection POST with Orders RS credential.
        // Verify protected response body has no order data.
    }
}
```

**Chưa phải test runnable đầy đủ**: cần stub setup, Spring configuration, fixture Orders, imports và error handler phù hợp. Trong một số ứng dụng audience violation có mapping status khác; test assertion phải theo chính sách đã định. Quan trọng hơn HTTP status: **token không được authenticated/authorized, và không có business data**.

**Không dùng `.with(opaqueToken())` để chứng minh audience introspection**, vì helper Spring Security Test đó tạo Authentication giả và không gọi AS.

## 47. Test hợp đồng AS caller projection

Một HTTP contract suite có thể stub AS theo introspection caller:

```text
Given Basic client ID = orders-rs:
  token=T_O -> 200 active=true, scope=orders:read, aud=Orders

Given Basic client ID = billing-rs:
  token=T_O -> 200 active=false

Given Basic client ID = billing-rs:
  token=T_B -> 200 active=true, scope=billing:invoice:read, aud=Billing
```

Test phải xác nhận:

- Orders dùng đúng Basic credential của Orders.
- Billing dùng đúng credential Billing.
- Token nằm trong `application/x-www-form-urlencoded` POST body, không URL query.
- AS không tiết lộ metadata nhạy cảm cho caller sai resource.
- `active:false` không bị diễn giải thành một lỗi caller credential.
- Nếu AS trả `active:true` nhưng `aud` sai, RS validator vẫn reject.
- Cache namespace không trộn hai caller.
- TLS/redirect/timeout xử lý fail closed.

**Một contract chỉ kiểm token đúng nhưng không kiểm caller nào đang hỏi sẽ bỏ sót phần bảo mật quan trọng nhất của mô hình nhiều RS.**

## 48. Case study: Orders cần hiển thị số tiền trên invoice

Một yêu cầu nghiệp vụ:

> “Trong màn hình Orders, hiển thị tổng tiền hóa đơn tương ứng mà Billing quản lý, cho user Alice.”

Thiết kế sai thường thấy:

```text
Browser -> Orders with T_orders.
Orders validates T_orders.
Orders forwards T_orders to Billing.
Billing accepts any active token.
Billing returns invoice for any invoiceId.
```

Có ít nhất ba lỗi: **sai audience**, **Billing thiếu ACL**, **Orders được phép thành confused deputy**.

Thiết kế có boundary:

1. Browser xin và dùng token Orders, scope `orders:read`.
2. Orders xác minh token, kiểm owner/tenant của order.
3. Orders xác định chính xác invoice liên quan từ dữ liệu đáng tin.
4. Nếu cần user delegation, Orders xin token Billing via AS exchange, yêu cầu scope `billing:invoice:read`, audience Billing.
5. AS kiểm grant và quyền Orders dùng exchange; tạo token đúng target và, nếu áp dụng, actor/sub semantics.
6. Billing introspect token **bằng credential của Billing**, kiểm audience/scope/subject/actor/tenant và invoice ACL.
7. Billing trả **chỉ số tiền/fields được phép**, không toàn bộ thông tin thanh toán.
8. Orders trả API response tối thiểu cho browser, không lộ token Billing.
9. Audit ghi operation và service/user context theo privacy policy.
10. Token Billing hết hạn/revoke theo AS contract; không cache output token vô hạn.

Để kiểm, hãy thử Alice đổi order ID/tenant hoặc attacker gửi trực tiếp T_orders đến Billing: cả hai phải bị từ chối.

## 49. Checklist production cho ranh giới nhiều Resource Server

### Token và AS

- [ ] Mỗi RS có audience/resource identifier được định nghĩa rõ.
- [ ] RS kiểm audience hoặc AS-specific verified per-caller contract trên mọi request.
- [ ] Scope/role mapping riêng theo domain, không dùng quyền “read” chung thiếu contract.
- [ ] AS caller credentials được tách theo RS khi khả thi.
- [ ] Introspection `active:false` được hiểu đúng với caller-specific policy.
- [ ] AS không tiết lộ cross-RS metadata không cần thiết.
- [ ] Token issuance dùng `resource` theo RFC 8707 khi AS hỗ trợ.
- [ ] Multi-audience được xem như ngoại lệ có threat model rõ.
- [ ] Issuer staging/prod và tenants tách trust/caches.
- [ ] Revocation/expiry và cache stale windows được đo theo SLO.

### Gateway, backend và downstream

- [ ] Gateway route đúng RS; không coi active=true là permit toàn cục.
- [ ] Backend không thể bị gọi bypass gateway thiếu xác thực tương đương.
- [ ] Identity headers được strip/verify; không tin client self-asserted identity.
- [ ] Không forward inbound token cho API khác nếu sai audience.
- [ ] Nếu dùng token exchange, AS kiểm subject/actor/resource/scope/consent.
- [ ] Machine tokens có principal-kind và entitlements riêng.
- [ ] Downstream HTTP URLs có allowlist, TLS trust, no secret forwarding on redirects.
- [ ] Không leak raw tokens/RS secrets trong logs/traces/metrics.
- [ ] DPoP/mTLS proof/cert được kiểm tại request boundary đích khi áp dụng.
- [ ] Backend luôn kiểm domain owner/tenant/ACL.

### Spring Security và tests

- [ ] Mỗi Spring Security chain áp đúng audience validator và scope rules.
- [ ] `securityMatcher`/`requestMatchers`/`@Order` được kiểm cả path gần giống.
- [ ] Có catch-all/fallback bảo vệ những routes không được gắn chain riêng.
- [ ] Test raw Bearer header + HTTP AS stub, không chỉ mock `opaqueToken()`.
- [ ] Có negative tests token Orders → Billing và ngược lại.
- [ ] Test AS per-RS introspection caller credentials/projections.
- [ ] Test cache isolation issuer/RS/tenant/policy.
- [ ] Test AS outage/401/503 fail closed, không tạo principal.
- [ ] Test owner/tenant thay đổi, revocation và stale window.
- [ ] Test outbound token exchange/credential selection và no token leakage.
- [ ] Test secret rotation, API version mới và unknown route.
- [ ] Đảm bảo audit/privacy policy cho pairwise `sub` và dữ liệu PII.

## 50. Câu hỏi tự kiểm tra

**1. Một token `active:true` có dùng được tại mọi RS cùng AS không?**  
Không. RS phải xác nhận token có audience phù hợp và quyền cho chính API đó.

**2. Audience khác scope ở điểm nào?**  
Audience giới hạn **người nhận/API**; scope giới hạn **hành động/phạm vi quyền**.

**3. RFC nào khuyến nghị audience-restricted access tokens và yêu cầu RS từ chối token sai audience?**  
RFC 9700, OAuth 2.0 Security Best Current Practice.

**4. RFC 8707 `resource` giúp gì?**  
Cho client chỉ ra protected resource muốn dùng access token để AS có thể cấp token theo resource/audience policy.

**5. `resource` có nhất thiết trùng URL endpoint backend không?**  
Không. Nó có thể là URI định danh logic và AS có thể ánh xạ thành audience khác theo contract.

**6. Vì sao AS có thể trả response introspection khác nhau cho cùng T?**  
RFC 7662 cho phép AS giới hạn metadata/scopes theo protected resource caller để thực thi quyền và privacy.

**7. Billing nhận `active:false` với T_orders có chắc T_orders đã revoke toàn cục không?**  
Không. Billing có thể đơn giản không được phép introspect token đó.

**8. Vì sao không nên dùng chung một introspection credential quá quyền cho mọi RS?**  
Tăng blast radius, làm khó caller-specific authorization và privacy projection.

**9. Vì sao token multi-audience rủi ro hơn?**  
Một RS có thể dùng token Bearer đó tại RS khác; token lộ ở một nơi có nhiều recipient hợp lệ hơn.

**10. Khi Orders cần gọi Billing thay Alice, cách làm chuẩn là gì?**  
Dùng token đúng Billing audience; nếu cần delegated identity có thể dùng token exchange theo RFC 8693 được AS cho phép.

**11. Token exchange có tự làm token đầu vào mất hiệu lực hoặc tự revoke token đầu ra khi input revoke không?**  
Không phải thuộc tính mặc định; cần AS-specific lineage/revocation policy và tests.

**12. Khi nào dùng client_credentials thay vì OBO?**  
Khi Billing chỉ cần service/workload identity và hành động theo quyền ứng dụng, không cần đại diện end-user.

**13. mTLS giữa hai pods đã đủ thay OAuth audience/scope chưa?**  
Chưa. mTLS xác thực workload/channel, không tự cấp user/tenant/resource permissions.

**14. `OAuth2AuthenticatedPrincipal.getName()` có thể được dùng làm global user key giữa mọi RS không?**  
Không mặc định; AS có thể dùng pairwise subject identifiers khác nhau theo RS.

**15. Vì sao shared introspection cache key chỉ token là sai?**  
Nó có thể trộn projection và quyền của Orders/Billing, sai caller identity/issuer/tenant.

**16. Vì sao gateway xác thực token không tự làm backend an toàn?**  
Có thể có direct access, forged identity headers, route mismatch và thiếu business ACL.

**17. Khi dùng Spring nhiều `SecurityFilterChain`, điều gì quan trọng?**  
First matching chain wins; `securityMatcher` chọn chain, `requestMatchers` kiểm quyền trong chain, và cần fallback bảo vệ routes khác.

**18. Spring Boot có tự validate `app.security.expected-audience` tùy ý thêm vào YAML không?**  
Không. Phải có code/AS contract và test thực thi.

**19. Có thể dùng token Orders ở Billing chỉ vì scope tên giống nhau không?**  
Không. Audience và Billing-specific authorization vẫn bắt buộc.

**20. Nguyên tắc tổng quát để giữ API boundary là gì?**  
**Mỗi API xác thực token dành cho mình, áp quyền tối thiểu và ACL của chính mình; mọi gọi qua API khác phải có credential/delegation đúng đích, không kế thừa lòng tin chỉ vì cùng hệ thống.**

## 51. Tài liệu tham khảo

- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): `2.3 access-token privilege restriction, audience restriction và yêu cầu RS từ chối token sai recipient.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): `resource`, resource identification, single/multi-audience và hạn chế token forwarding.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authorization, per-protected-resource response và privacy.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): `subject_token`, `actor_token`, target resource/audience/scope, issuance và revocation semantics.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS, RS, client, resource owner, grants và client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token transport, errors và credential confidentiality.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation lifecycle.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): key binding, `htm`/`htu`/`ath` và replay proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS caller/certificate-bound tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope authorities và custom introspector.
- [Spring Security — Java Configuration: Multiple HttpSecurity Instances](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): multiple `SecurityFilterChain`, `securityMatcher`, `requestMatchers`, filter-chain order.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): outbound OAuth client credentials/authorized clients.
- [Spring Security — Spring MVC OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` tạo mock authentication không gọi introspection.
- [OWASP API Security 2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA ở boundary dữ liệu.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, kiểm soát truy cập API.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token/credential/PII protection trong logs.

> **Ghi nhớ:** **API boundary tồn tại kể cả khi tất cả microservices tin cùng một Authorization Server.** `active:true` không là phép cho phép toàn hệ thống. Theo RFC 9700, RS phải từ chối access token không dành cho chính nó; RFC 8707 hỗ trợ xin token theo `resource`; RFC 7662 cho phép AS trả introspection metadata khác nhau theo caller. Mỗi API phải áp **issuer, audience, scope, principal kind, tenant, owner/ACL**, và sender binding nếu có. Khi Orders cần gọi Billing, không mặc định forward token Orders: hãy xin token đúng đích bằng client credentials hoặc token exchange được AS cho phép. Cache/credentials/gateway/filter chains phải tách theo RS để không trộn danh tính và quyền. **Không một API nào được thừa kế quyền từ API khác chỉ vì chúng cùng một hệ thống.**
