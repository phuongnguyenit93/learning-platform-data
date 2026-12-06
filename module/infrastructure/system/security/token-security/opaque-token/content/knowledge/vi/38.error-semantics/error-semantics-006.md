# Scope không đủ: ngữ nghĩa lỗi khi xác thực opaque access token

Một **Resource Server (RS)** nhận opaque access token từ client và gọi **Authorization Server (AS)** qua **OAuth 2.0 Token Introspection (RFC 7662)**. AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Client gửi token này để thực hiện:

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
Content-Type: application/json

{"itemId":"item-7","quantity":1}
```

Ứng dụng yêu cầu scope `orders.write` cho thao tác tạo order. Token **đang active**, không bị thu hồi, chưa hết hạn và dành đúng Orders API, nhưng chỉ được cấp `orders.read`. RS cần từ chối với lỗi **insufficient_scope**: **scope không đủ**.

Vấn đề tưởng đơn giản này liên quan trực tiếp đến ngữ nghĩa HTTP, OAuth 2.0 Bearer errors, introspection response, ánh xạ quyền trong Spring Security, phân biệt authentication và authorization, thông tin được phép lộ ra client, retry/refresh token và quan sát sự cố bảo mật. Nếu trả nhầm `401 invalid_token`, client có thể đăng nhập lại vô ích; nếu trả `503`, vận hành tưởng AS outage; nếu mặc định cấp quyền khi AS không cung cấp `scope`, đó là **fail open**.

Bài **“Scope không đủ”** thuộc chương **Error semantics** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài tập trung vào **opaque access token của OAuth 2.0**, đồng thời so sánh ngắn với JWT để thấy rằng **định dạng token không thay đổi ngữ nghĩa của `insufficient_scope`**. Ví dụ dựa trên RFC 6749, RFC 6750, RFC 7662, RFC 8707, RFC 7009 và cách Spring Boot 3.x / Spring Security 6.x xây dựng principal/authorities và xử lý access denied. Kiểm tra API chính xác theo phiên bản thư viện trước khi dùng production.

> **Quy tắc nhớ nhanh:** Token **không hợp lệ** → lỗi xác thực token, thường **401 `invalid_token`**. Token **hợp lệ nhưng thiếu scope cần thiết để gọi resource** → lỗi phân quyền theo OAuth Bearer, thường **403 `insufficient_scope`**. Token **đủ scope nhưng user không được xem order thuộc tenant khác** → lỗi **domain/object authorization**, thường 403 hoặc 404 theo chính sách, **không nhất thiết `insufficient_scope`**.

## 1. Hai câu hỏi không được gộp làm một

Để RS cho request đi tiếp, cần trả lời hai câu hỏi:

1. **Authentication/token validation:** Token có được AS đáng tin xác nhận `active:true` không? Issuer, audience, expiry, revocation và sender binding (nếu có) có hợp lệ không?
2. **Authorization:** Principal đã xác minh có quyền thực hiện **operation này** trên **resource/object/tenant này** không?

Trong OAuth Resource Server, scope là một trong các đầu vào của bước thứ hai, không phải toàn bộ quyết định quyền.

### 1.1. Luồng xử lý

```mermaid
flowchart TD
    A["Client requests Orders API with Bearer T"] --> B{"Bearer credential structurally acceptable?"}
    B -->|Không| X["Reject malformed/missing credential<br/>400/401 by case"]
    B -->|Có| C["Introspect opaque token at trusted AS<br/>RFC 7662"]
    C --> D{"Trusted response active=true<br/>and token valid for this RS?"}
    D -->|Không| Y["401 invalid_token<br/>or dependency error if AS unavailable"]
    D -->|Có| E{"Required OAuth scope present?"}
    E -->|Không| Z["403 insufficient_scope<br/>RFC 6750"]
    E -->|Có| F{"Tenant/object/domain permission?"}
    F -->|Không| G["403/404 by domain policy"]
    F -->|Có| H["Proceed to application operation"]
```

Sơ đồ cố ý gom một số trường hợp. Cụ thể **lỗi AS HTTP 401 do RS caller credential sai không phải bằng chứng Bearer token invalid**, và AS HTTP 503/timeout là dependency failure. Hãy phân loại riêng thay vì đặt mọi AS failure vào nhánh `invalid_token`.

### 1.2. Một bảng quyết định thực dụng

| Đầu vào/trạng thái | Kết quả ở RS | Lý do |
| --- | --- | --- |
| Không có Bearer token trên endpoint yêu cầu auth | Thường `401`, Bearer challenge | Chưa được xác thực |
| Header Bearer có nhiều phương thức/giá trị mâu thuẫn | `400 invalid_request` hoặc reject phù hợp profile | Request token transmission sai |
| AS trả `200 {"active":false}` | Thường `401 invalid_token` | Token inactive/revoked/expired/not visible |
| Token đã xác minh `active:true` nhưng không đúng audience | Deny, thường coi token không hợp lệ cho RS | Sai resource boundary |
| Token `active:true` đúng audience, thiếu `orders.write` | **`403 insufficient_scope`** | Token thiếu quyền OAuth yêu cầu |
| Scope đủ, user không được sở hữu order | `403` hoặc `404` theo domain privacy policy | Không phải thiếu OAuth scope |
| AS HTTP 401 vì RS introspection secret sai | Authentication dependency/integration failure; fail closed | Caller RS→AS bị từ chối |
| AS HTTP 503 / kết nối timeout | Không có bằng chứng token hợp lệ; fail closed | Dependency unavailable, không phải kết luận scope |
| Token đúng scope nhưng tenant sai | Deny theo tenant policy | Scope không bù được tenant authorization |
| Token hết `exp` dù vẫn có `orders.write` | `401 invalid_token` | Quyền trong token hết hiệu lực |

**Không dùng status code làm nguồn quyết định duy nhất**: phải hiểu **ai phát status code**, request nào nhận nó và token đã được xác minh hay chưa.

## 2. Chuẩn RFC 6750 định nghĩa `insufficient_scope`

**RFC 6750 — OAuth 2.0 Bearer Token Usage**, phần error codes, nêu lỗi:

- **`invalid_request`:** request thiếu tham số cần, dùng tham số/giá trị không hỗ trợ, truyền token qua nhiều cơ chế, hoặc malformed theo Bearer protocol; thông thường `400 Bad Request`.
- **`invalid_token`:** token expired, revoked, malformed hoặc invalid theo một lý do khác; thông thường `401 Unauthorized`.
- **`insufficient_scope`:** request cần quyền cao hơn quyền token đã được cấp; RS **SHOULD** trả **`403 Forbidden`** và **MAY** gồm thuộc tính `scope` xác định phạm vi cần thiết.

Một phản hồi minh họa:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders",
                  error="insufficient_scope",
                  scope="orders.write"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.orders.example/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

**Lưu ý quan trọng:**

1. `WWW-Authenticate` là header thuộc Bearer challenge mechanism; ví dụ được ngắt dòng để dễ đọc, khi gửi trên wire phải serialize đúng định dạng header.
2. `error="insufficient_scope"` là mã chuẩn, không phải chuỗi tự nghĩ như `missing_roles`.
3. `scope="orders.write"` là **tùy chọn** theo RFC 6750; chỉ công bố khi chính sách cho phép lộ required scope.
4. Body JSON là **mẫu Problem Details do ứng dụng tự chọn**, không phải body bắt buộc của RFC 6750. Nếu dùng `application/problem+json`, thực hiện đúng RFC 9457 và contract API.
5. `Cache-Control: no-store` là biện pháp thận trọng khi phản hồi auth/error chứa thông tin nhạy cảm; chính sách caching của toàn API cần được kiểm tra riêng.
6. Không đưa **raw access token**, RS Basic secret, thông tin nội bộ của AS hoặc dữ liệu về tenant không liên quan vào response.

### 2.1. `scope` trong challenge có nghĩa gì?

`scope` trong `WWW-Authenticate` nêu **scope cần cho resource được yêu cầu**, không phải mọi scope token đang có, và không phải cam kết client sẽ được cấp scope đó khi xin lại token.

Ví dụ:

```http
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.write"
```

có nghĩa: RS đã xác nhận token không đáp ứng yêu cầu `orders.write` cho operation này. Client **có thể** dùng thông tin đó để quyết định xem có nên khởi động flow xin quyền bổ sung hay không, nhưng quyết định cấp scope thuộc về AS/consent/policy.

### 2.2. Có bắt buộc đưa scope vào response không?

**Không.** RFC 6750 cho phép `scope` trong `insufficient_scope` nhưng không bắt buộc. Khi công bố scope:

- Dùng tên scope canonical mà AS/client đã thỏa thuận.
- Không tự đưa tên vai trò nội bộ, permission SQL, object IDs hoặc tenant membership vào challenge.
- Đừng phản hồi một danh sách mọi quyền của user hay “scope của admin”.
- Với endpoint nhiều điều kiện phức tạp, có thể không công bố `scope` để tránh mô tả sai rule.

Nếu response có `scope`, phải bảo đảm nó là scope thực sự liên quan đến operation, không phải “gợi ý” client tự thêm vào Bearer token.

### 2.3. Vì sao không trả 401?

`401 Unauthorized` về mặt HTTP nghĩa là client **chưa cung cấp xác thực hợp lệ** cho resource. Trong trường hợp đang xét, token đã được xác minh là hợp lệ; vấn đề là token thiếu quyền cụ thể. `403 Forbidden` thể hiện sự khác biệt này rõ ràng và tránh vòng lặp client tự refresh/login lại với cùng scopes.

### 2.4. Khi nào 403 mà **không** phải `insufficient_scope`?

Một user đã có `orders.read` và token hợp lệ nhưng order thuộc tenant Beta trong khi user chỉ thuộc Alpha. Response có thể là `403 Forbidden` hoặc `404 Not Found` theo chính sách hạn chế resource enumeration. Tuy nhiên **thêm scope `orders.read` một lần nữa không sửa được quyền object**.

Chỉ sử dụng `insufficient_scope` khi thực sự thiếu **OAuth scope** đã được định nghĩa, không dùng làm tên chung cho mọi lỗi access denied.

## 3. Ba nguồn lỗi thường bị trộn lẫn

Trong kiến trúc opaque token, cùng một con số `401`/`403` có thể xuất hiện ở những kết nối khác nhau:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: POST /orders (Bearer T)
    RS->>AS: POST /introspect (token=T; RS caller auth)
    AS-->>RS: 200, active=true, scope=orders.read
    RS->>RS: Route requires orders.write
    RS-->>C: 403, Bearer insufficient_scope
```

So với:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server

    C->>RS: POST /orders (Bearer T)
    RS->>AS: POST /introspect (invalid RS client secret)
    AS-->>RS: 401 Unauthorized (RS caller authentication)
    RS->>RS: Cannot validate T
    RS-->>C: Fail closed; mapped dependency error
```

**AS HTTP 401 tại `/introspect` không phải RS `401 invalid_token` từ RFC 6750.** Nếu AS credential sai, mọi token có thể bị ảnh hưởng; chuyển thành `invalid_token` sẽ khiến client logout/login hàng loạt và che giấu sự cố cấu hình.

### 3.1. Ba lớp giao thức

| Lớp | Giao tiếp | Lỗi đáng chú ý |
| --- | --- | --- |
| OAuth Client → AS | Authorization/token endpoint | `invalid_scope`, `invalid_client`, `access_denied` theo từng endpoint/flow |
| RS → AS | RFC 7662 introspection | `active:false`, AS caller `401/403`, `429/5xx` |
| Client → RS | Protected resource | Bearer `invalid_request`, `invalid_token`, **`insufficient_scope`** |

### 3.2. `invalid_scope` khác `insufficient_scope`

**`invalid_scope`** là mã lỗi trong OAuth authorization/token request context khi client yêu cầu scope không hợp lệ, không được phép, không xác định hoặc vượt phạm vi được AS cho phép, tùy flow. **`insufficient_scope`** là mã lỗi Bearer resource access khi token client đang sử dụng **không đủ scope** cho API operation.

Ví dụ:

```text
Client -> AS: request scope=orders.admin
AS -> Client: invalid_scope (depending on endpoint/flow/policy)

Client -> RS: existing T with scope=orders.read
RS -> Client: 403 insufficient_scope for POST /orders
```

Không đổi `insufficient_scope` thành `invalid_scope` ở protected-resource response chỉ vì cả hai có chữ “scope”.

### 3.3. `invalid_token` khác `insufficient_scope`

Một token đã bị revoke:

```json
{"active": false}
```

Dù trước revoke token từng có `scope="orders.write"`, RS không được trả 403 theo scope cũ; phải từ chối **token không còn hợp lệ**.

Ngược lại, một token active có `scope=orders.read` không nên bị gắn `invalid_token` chỉ vì request POST cần `orders.write`.

### 3.4. `401` không có token và `401` có token invalid

Khi thiếu credentials, RS nên challenge client theo security configuration mà không cần đưa error description chi tiết. Khi đã có token mà AS xác minh invalid, `invalid_token` thường thích hợp. Nếu request cố truyền hai Bearer tokens qua các cơ chế khác nhau, lỗi có thể thuộc `invalid_request`. **Test implementation/framework thực tế** vì HTTP status của malformed header có thể phụ thuộc parsing/exception mapping.

## 4. RFC 7662: `active` là bước đầu, `scope` là metadata phân quyền

Một response hợp lệ:

```json
{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "aud": "https://api.orders.example",
  "exp": 1893456000,
  "iat": 1893452400
}
```

- `active`: kết luận token đang active theo AS policy tại thời điểm introspection.
- `scope`: danh sách các scopes token được cấp, dưới **space-delimited string** theo OAuth scope syntax.
- `aud`: audience/resource token được dùng cho.
- `exp`: thời điểm hết hạn (NumericDate/Unix seconds theo response contract).
- `client_id`, `sub`: context thêm; không tự cấp mọi quyền.

**`scope`, `aud` và `exp` là các trường có thể không xuất hiện trong một RFC 7662 response**, tùy AS token profile/contract. RS không được phát minh một scope khi metadata thiếu. Nếu route yêu cầu `orders.write` mà response không có scope, kết luận **không đủ scope** hoặc deny theo policy; đừng suy “AS không trả scope = tất cả scopes”.

### 4.1. RFC 7662 nói gì về loại scope?

Trong OAuth 2.0, `scope` là **chuỗi các scope-token phân tách bằng dấu cách**, thường được ánh xạ ở RS thành tập giá trị. Không coi:

```json
{"scope": ["orders.read", "orders.write"]}
```

là chuẩn mặc định của RFC 7662. Nếu AS vendor trả mảng, đó là **profile/extension** cần adapter có schema validation riêng.

### 4.2. Cách so scope chính xác

Sai:

```java
// PHẢN VÍ DỤ:
if (scopeString.contains("orders.read")) {
    allow();
}
```

`orders.readall` hoặc `admin:orders.read:any` có thể bị match nhầm.

Đúng về nguyên tắc:

```java
Set<String> granted = Arrays.stream(scopeString.split(" "))
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toUnmodifiableSet());

if (!granted.contains("orders.read")) {
    denyInsufficientScope();
}
```

Đây là ví dụ parsing ở mức ý tưởng; production cần dùng parser/authorities của framework theo AS contract, strict schema/character validation và giới hạn độ dài/cardinality. **Exact match theo scope-token** là yêu cầu cốt lõi.

### 4.3. Scope case-sensitive

`orders.read`, `Orders.Read` và `orders.READ` là ba chuỗi khác nhau theo so sánh thông thường. Nếu AS và RS dùng case-normalization riêng, phải có hợp đồng rõ, không tự lowercase mọi quyền vì có thể biến token scope khác thành scope có quyền cao hơn.

### 4.4. Scope không phải role

`orders.write` không đương nhiên là `ROLE_ADMIN`. Role/permission từ domain hoặc AS có thể được ánh xạ sang Spring authorities theo convention, nhưng đó là **policy mapping riêng**. Không tự cho `orders.write` quyền `billing.refund`.

### 4.5. Phân biệt scope token được cấp và scope endpoint cần

```text
Token granted scopes:
    orders.read
    orders.export

Route required scopes:
    orders.write

Effective missing:
    orders.write
```

Nếu token đồng thời có các scopes khác không liên quan, không in toàn bộ vào WWW-Authenticate; chỉ nêu required scope khi được policy cho phép.

## 5. Audience và tenant phải được kiểm tra trước khi “thiếu scope”

Một token có:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.write billing.read"
}
```

được gửi tới `https://api.orders.example`. Dù `orders.write` tồn tại, đây là token **không dành cho Orders API**. Xử lý thành `403 insufficient_scope` sẽ che lỗi audience và có thể khiến client nghĩ chỉ cần thêm scope để dùng Billing token ở Orders.

**Thứ tự logic gợi ý:**

1. Bearer transport hợp lệ.
2. AS/issuer đáng tin, token `active:true` và token type đúng.
3. Token chưa expired/revoked và sender binding hợp lệ.
4. Token đúng **audience/resource**.
5. Token có **required OAuth scope**.
6. Domain tenant/object/role/ABAC policy cho phép operation.

Các bước có thể được tổ chức khác nhau trong framework, nhưng **mọi điều kiện đều phải thỏa**. Khi nhiều lỗi cùng tồn tại, không cung cấp response làm lộ chi tiết token hoặc thông tin tenant cho attacker.

### 5.1. Audience không thay cho scope

`aud=https://api.orders.example` chỉ nói token dành cho Orders. Nó **không tự cho quyền** ghi order. Ngược lại, `scope=orders.write` không bù được sai audience.

### 5.2. Tenant không thay cho scope

Token của Alpha có thể đúng `aud`, `scope=orders.write` nhưng user cố ghi order của Beta. Đó là lỗi tenant authorization, không phải chỉ là thiếu scope. `403/404` và body phải tuân privacy policy để không tiết lộ order Beta tồn tại.

### 5.3. Object ownership không thể suy từ scope

`SCOPE_orders.read` không bảo đảm một subject được đọc mọi order. Trong Spring, `hasAuthority("SCOPE_orders.read")` mới là **route-level gate**; service layer phải kiểm tra owner/tenant/ACL tại thời điểm thao tác.

### 5.4. Cross-resource API gateway

Nếu gateway verify scope trước nhưng downstream API yêu cầu scope khác, cả hai cần một **scope vocabulary và audience mapping thống nhất**. Không được assume gateway trả 200 thì mọi downstream permission tự động hợp lệ. Không tin `X-Scopes` do client tự gửi qua Internet.

## 6. Mô hình quyền AND/OR: “thiếu scope” không phải lúc nào cũng một chuỗi

Một endpoint có nhiều yêu cầu:

```text
POST /api/orders/{id}/approve

Policy:
  orders.approve
  AND orders.read
  AND user is assigned to order's department
```

Nếu token chỉ có `orders.approve`, thiếu `orders.read`, lỗi OAuth scope rõ. Nếu đủ cả hai nhưng user không thuộc department, đó là domain policy denial.

### 6.1. AND policy

Một route yêu cầu tất cả scopes:

\[
\mathrm{Granted}(T) \supseteq \{\text{orders.read},\ \text{orders.approve}\}.
\]

```text
Granted = {orders.approve}
Required = {orders.read, orders.approve}

Missing = {orders.read}
=> insufficient_scope
```

Nếu header `scope` được thêm, có thể nêu đầy đủ set required hoặc tối thiểu missing theo API contract. **Đừng tự suy rằng client chỉ cần một phần danh sách nếu policy là AND**.

### 6.2. OR policy

Một route chấp nhận **bất kỳ một** scope:

```text
Required:
  orders.read
  OR orders.admin
```

`WWW-Authenticate: ... scope="orders.read orders.admin"` có thể bị client hiểu là cần **cả hai** scopes do syntax là danh sách space-delimited, trong khi policy thực tế chỉ cần một. Khi không thể thể hiện rõ điều kiện OR bằng Bearer scope attribute, **có thể bỏ scope khỏi challenge**, hoặc có tài liệu chính thức cho route/permissions.

### 6.3. Scope hierarchy phải explicit

Nếu AS/RS muốn `orders.admin` hàm ý `orders.read`, cần policy mapping được phê duyệt, ví dụ:

```text
orders.admin -> orders.read + orders.write + orders.approve
```

Không tự assume các prefix:

```text
orders.* includes all scopes
orders.write includes orders.read
SCOPE_admin automatically gives ROLE_ADMIN
```

trừ khi đã được định nghĩa và kiểm thử. Token scope là data; diễn giải quyền là security policy.

### 6.4. Dynamic required scopes

Một endpoint `POST /orders/{id}/refund` có thể yêu cầu `billing.refund` chỉ cho tổ chức nhất định. Khi policy phụ thuộc tenant/order state, **đừng đưa toàn bộ logic nội bộ vào challenge `scope`**. Trả 403 với error code an toàn, lưu detail trong audit bảo vệ và tài liệu client.

## 7. Ví dụ HTTP: những response cần phân biệt

### 7.1. Không có Bearer token

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
```

Ví dụ response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
```

Không cần công bố `scope` hoặc internal user/tenant data khi request chưa được xác thực.

### 7.2. Token bị revoke hoặc inactive

```http
GET /api/orders HTTP/1.1
Authorization: Bearer opq_REVOKED_SYNTHETIC
```

AS:

```json
{"active": false}
```

RS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Không retry `active:false` rồi hy vọng AS trả active true. Nếu có AS replication lag, trusted deny marker phải được ưu tiên.

### 7.3. Token active, scope không đủ

```http
POST /api/orders HTTP/1.1
Authorization: Bearer opq_VALID_READ_ONLY_SYNTHETIC
Content-Type: application/json

{"itemId":"item-7"}
```

AS:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

RS:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders",
                  error="insufficient_scope",
                  scope="orders.write"
Cache-Control: no-store
```

### 7.4. Token active, đủ scope, sai quyền trên object

```http
GET /api/orders/beta-secret-order HTTP/1.1
Authorization: Bearer opq_VALID_ALPHA_READ_SYNTHETIC
```

Token Alpha có `orders.read`. Domain service xác định object thuộc Beta. Response theo privacy policy:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Not Found","status":404}
```

Ở đây `404` giúp không khẳng định object Beta tồn tại. Một hệ thống khác có thể chọn `403`. **Không nên trả `insufficient_scope`** khi scope đã đủ và nguyên nhân là object/tenant authorization.

### 7.5. Request có Bearer header sai định dạng

Ví dụ client gửi duplicate credentials, dùng nhiều phương thức token transmission hoặc header malformed:

```http
GET /api/orders HTTP/1.1
Authorization: Bearer token-A
# Client còn cố gửi access_token=token-B qua form/query
```

Phải reject theo Bearer input handling, thường thuộc `invalid_request`. Đoạn trên là **minh họa request không hợp lệ**, không phải wire example cho phép truyền comment line. Không chấp nhận ngầm token đầu tiên/đã parse được.

### 7.6. AS không trả lời

```text
RS -> AS: POST /introspect
AS -> RS: timeout/HTTP 503
```

RS không thể xác minh token nếu không có cached metadata còn hiệu lực theo security policy. Response có thể là `503 Service Unavailable` theo custom API mapping (không phải một Bearer OAuth error code chuẩn cho lỗi AS outage), nhưng **không dùng `403 insufficient_scope`** vì chưa xác minh được token có những scopes nào.

### 7.7. RFC 6750 không buộc error body JSON

Một số API chỉ gửi `WWW-Authenticate` và status mà không có body; một số dùng Problem Details. Hãy chọn contract thống nhất và test theo clients. Quan trọng hơn body là **không đổi authentication failures thành authorization failures hoặc ngược lại**.

## 8. Từ AS metadata đến Spring authorities

Spring Security Resource Server với opaque token thường ánh xạ OAuth scopes thành **GrantedAuthority** có tiền tố `SCOPE_`.

Ví dụ:

```text
RFC 7662 scope:
  orders.read orders.export

Spring authorities:
  SCOPE_orders.read
  SCOPE_orders.export
```

Một endpoint cần `hasAuthority("SCOPE_orders.write")` sẽ deny vì principal không có authority đó.

### 8.1. Scope string và authority string khác nhau

| OAuth scope | Spring authority convention |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `billing.refund` | `SCOPE_billing.refund` |

Đừng gửi `scope="SCOPE_orders.write"` trong Bearer challenge nếu tên OAuth scope thực sự là `orders.write`. `SCOPE_` là convention của Spring, không phải một phần bắt buộc của RFC 6749.

### 8.2. `hasRole` và `hasAuthority`

`hasRole("ADMIN")` thường kiểm tra `ROLE_ADMIN`; `hasAuthority("SCOPE_orders.write")` kiểm tra authority scope tương ứng. Không thay:

```java
.hasAuthority("SCOPE_orders.write")
```

bằng:

```java
.hasRole("orders.write")
```

rồi giả định cùng nghĩa. Nếu custom introspector ánh xạ roles và scopes khác nhau, phải có policy mapping explicit, tránh privilege escalation.

### 8.3. Custom introspector có thể làm mất authority mapping

Nếu tự xây `OpaqueTokenIntrospector` và trả một `OAuth2AuthenticatedPrincipal` không chứa `SCOPE_*` authorities dù AS response có scope, mọi route sẽ 403. Trường hợp này **không phải client cần xin scope mới**, mà là **RS mapping bug**.

Đừng “sửa” bằng:

```java
// PHẢN VÍ DỤ NGUY HIỂM:
return new DefaultOAuth2AuthenticatedPrincipal(
    attributes,
    List.of(new SimpleGrantedAuthority("SCOPE_orders.write"))
);
```

cho mọi token. Phải parse scope metadata đã được AS xác minh, map đúng và review default/custom mapping.

## 9. Spring Boot cấu hình Resource Server opaque token

Một `application.yml` minh họa:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

- `introspection-uri` phải là trusted HTTPS endpoint cấu hình phía server.
- `client-id`/`client-secret` là danh tính RS khi gọi AS; không phải Bearer token của người dùng.
- Thông số secret phải đến từ secrets manager hoặc environment phù hợp.
- Không có property trong snippet tự cấu hình `orders.write`; đó là **authorization policy** trong Spring Security/ứng dụng.
- Không dùng client request header để override AS URI, secret, expected audience hoặc required scope.

### 9.1. Authorization route trong Spring Security MVC

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurityChain(HttpSecurity http)
            throws Exception {

        return http
            // Suitable only for this stateless Bearer API example.
            // Cookie/session apps need a separate CSRF assessment.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {})
            )
            .build();
    }
}
```

**Ý nghĩa:**

- Client có token chỉ `orders.read` có thể GET khi qua đủ auth/domain checks nhưng bị từ chối POST.
- `anyRequest().denyAll()` tránh route mới vô tình public.
- Opaque token configuration cần dependency và `introspection-uri`/client auth đúng.
- `/actuator/health` public chỉ là giả định demo; giới hạn health details/exposure theo môi trường.
- `csrf.disable` chỉ phù hợp khi endpoint thực sự stateless Bearer header, không phải quy tắc chung cho mọi browser/BFF app.
- Route policy chưa kiểm tra tenant/order object permissions hoặc expected audience nếu AS/RS contract không bảo đảm; cần validator/domain layer.
- Việc có header `WWW-Authenticate: Bearer error="insufficient_scope"` phụ thuộc Spring Security Bearer access denied handler và authentication context; phải kiểm thử bản Spring đang dùng.

### 9.2. Vì sao không ném `BadOpaqueTokenException` khi thiếu scope?

Một lỗi thiết kế:

```java
// PHẢN VÍ DỤ: đặt scope gate sai lớp.
OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
if (!principal.getAuthorities().contains(
        new SimpleGrantedAuthority("SCOPE_orders.write"))) {
    throw new BadOpaqueTokenException("Insufficient scope");
}
```

Vì introspector ném lỗi token không hợp lệ, Spring thường xử lý như **authentication failure (401)**, trong khi token active nhưng route POST thiếu quyền nên **authorization failure (403)**.

**Đúng kiến trúc hơn:**

1. Introspector xác minh token active, audience, exp, issuer/profile, ánh xạ **chỉ scopes đã cấp**.
2. Spring authorization layer yêu cầu `SCOPE_orders.write` cho operation.
3. Khi principal xác thực hợp lệ nhưng thiếu authority, access-denied handling tạo `403` và Bearer semantics phù hợp.

Nếu ứng dụng muốn cưỡng chế scope tối thiểu “để token được coi hợp lệ với API” tại authentication layer, phải hiểu tác động status/error semantics; đừng ngầm gọi mọi scope mismatch là invalid token.

### 9.3. AccessDeniedHandler trong Spring Security

Spring Security cung cấp **`BearerTokenAccessDeniedHandler`** cho trường hợp authenticated OAuth2 resource access bị từ chối; với điều kiện thích hợp, handler có thể đặt Bearer challenge với `insufficient_scope`.

Ví dụ cấu hình có chủ đích:

```java
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;

// Inside HttpSecurity configuration, when handler override is needed:
http.exceptionHandling(exceptions ->
    exceptions.accessDeniedHandler(
        new BearerTokenAccessDeniedHandler()
    )
);
```

**Cảnh báo:**

- Resource Server DSL có thể đã cấu hình Bearer handler phù hợp; **không cần override nếu default đã đúng**.
- Khi override `ExceptionTranslationFilter`/access denied handling ở ứng dụng, kiểm tra không làm mất Bearer headers.
- Handler không tự biết scope string cụ thể nào cần ở method/object policy; `scope` attribute trong response **không bảo đảm được tạo**.
- Handler có thể trả khác nhau theo việc người dùng đã xác thực bằng OAuth2 hay chưa; test cả authenticated và anonymous.
- Bảo đảm các lỗi tenant/object authorization không bị báo “insufficient_scope” gây hiểu nhầm nếu custom handler chung cho mọi `AccessDeniedException`.

### 9.4. Method security cho operation có nhiều scopes

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize(
    "hasAuthority('SCOPE_orders.read')"
)
public OrderView getOrder(String orderId) {
    return orderService.readAuthorizedOrder(orderId);
}

@PreAuthorize(
    "hasAuthority('SCOPE_orders.approve')"
    + " and hasAuthority('SCOPE_orders.read')"
)
public void approveOrder(String orderId) {
    orderService.approveAuthorizedOrder(orderId);
}
```

Để method annotations có hiệu lực, ứng dụng cần bật method security như `@EnableMethodSecurity`. Service methods trên cũng phải kiểm tra object/tenant policy trong `orderService`, không chỉ scope.

### 9.5. Controller tự trả 403 có thể bỏ mất Bearer challenge

Sai về consistency:

```java
@PostMapping("/api/orders")
ResponseEntity<Void> create(...) {
    if (!someScopeCheck()) {
        return ResponseEntity.status(403).build();
    }
    ...
}
```

Controller trả 403 thủ công có thể không có `WWW-Authenticate`, khó phân biệt thiếu OAuth scope với domain 403. **Ưu tiên Spring authorization mechanisms** cho route/method scope gates, rồi dùng handler/response contract đã test nếu cần header chuẩn.

## 10. Spring WebFlux: reactive authorization vẫn cùng semantics

Trong WebFlux, cấu hình `SecurityWebFilterChain`:

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveOrdersSecurity {

    @Bean
    SecurityWebFilterChain ordersChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {})
            )
            .build();
    }
}
```

- Spring Reactive Resource Server sử dụng `ReactiveOpaqueTokenIntrospector` nếu tùy biến introspection.
- Không dùng `block()` trên Netty event loop.
- Token active với scope read-only gửi POST phải bị từ chối theo authorization, không tự restart AS introspection.
- Khi cần custom reactive `ServerAccessDeniedHandler`, hãy giữ nguyên Bearer semantics và kiểm thử response ở HTTP level.
- Reactive `SecurityContext` gắn với Reactor Context; không đặt authority/tenant vào một `ThreadLocal` mutable chung.
- Cũng cần expected audience, tenant và object authorization khi phù hợp.

### 10.1. Rủi ro custom reactive introspector

Nếu `ReactiveOpaqueTokenIntrospector` trả `Mono.just(principalWithAdminAuthority)` khi AS timeout, hệ thống fail open. Nếu nó catch `BadOpaqueTokenException` rồi return `Mono.empty()` không xử lý đúng, request có thể mất ngữ nghĩa authentication failure. **Không biến lỗi mạng thành bổ sung scope**.

### 10.2. Scope gate và event loop

Scope check thường là thao tác trên in-memory authorities, nhưng domain permission có thể cần DB/query. Không block event loop để đọc ACL; dùng reactive persistence hoặc bounded blocking boundary theo kiến trúc. Không vì giảm latency mà bỏ domain authorization.

## 11. Custom mapping scope từ opaque introspection

Một AS nội bộ có thể trả metadata scope theo vendor-specific field, ví dụ `permissions`. Khi chuyển sang Spring authorities, phải xác định **nguồn nào là authoritative**.

### 11.1. Metadata chuẩn và extension

Chuẩn RFC 7662 có `scope` là space-delimited string. Một số AS có extension:

```json
{
  "active": true,
  "scope": "orders.read",
  "permissions": ["orders.write"],
  "aud": "https://api.orders.example"
}
```

**Không tự merge `permissions` vào `scope`** trừ khi AS–RS contract nói permissions đó được cấp cho resource, caller được phép xem và semantics tương đương.

### 11.2. Nguy cơ scope escalation khi mapping

Sai:

```text
scope = orders.read
role = tenant-admin
mapper combines all roles into SCOPE_orders.write
```

Nếu role đến từ nguồn không đáng tin hoặc khác tenant, bạn đã cấp OAuth operation scope mà AS không phát hành. Việc chuyển role thành authority có thể đúng cho một policy được thiết kế riêng, nhưng không được ngầm mô tả nó là “token có scope orders.write”.

### 11.3. Ánh xạ minh họa

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

static List<GrantedAuthority> scopesToAuthorities(String scopeString) {
    if (scopeString == null || scopeString.isBlank()) {
        return List.of();
    }

    return Arrays.stream(scopeString.split(" "))
        .filter(s -> !s.isEmpty())
        .distinct()
        .map(s -> (GrantedAuthority)
            new SimpleGrantedAuthority("SCOPE_" + s)
        )
        .toList();
}
```

Đây là demo dựa vào input đã qua schema validation. Production nên validate scope-token theo RFC 6749, giới hạn chuỗi, từ chối schema sai, không tự cắt bỏ ký tự khiến hai scopes khác nhau thành một. **Scopes không có trong metadata → authorities scope rỗng**, không cấp wildcard.

### 11.4. Thứ tự deny ở custom validator

Nếu AS trả `active:true` nhưng `aud` sai, **đừng trả principal** trước rồi nhờ route scope gate “bắt lỗi”. Với token sai audience, validator phải từ chối token dùng sai resource; sau đó route scope/authorization mới có ý nghĩa.

## 12. 403 có nhất thiết chứng minh token active?

**Không**, nếu chỉ nhìn status code thô từ API. HTTP 403 có thể đến từ:

- Token active nhưng thiếu OAuth scope.
- Domain/tenant ACL từ chối.
- Gateway policy.
- Network/API access policy (IP restriction, contract).
- CSRF protection.
- WAF/security middleware.
- Client không được phép thực hiện một loại request.
- Custom error handler không phân loại đúng.

Client cần dựa trên **documented API contract**, Bearer `WWW-Authenticate` error và identity of issuer/endpoint; không suy chỉ từ con số 403 rằng cần xin thêm scope.

### 12.1. Khi nào challenge có `insufficient_scope`?

Khi Resource Server biết một **OAuth2-authenticated principal hợp lệ** đã bị từ chối bởi scope authorization policy. Với Spring Security, handler mặc định có thể dựa trên authenticated context, không phải một phân loại business reason hoàn toàn tự động.

Nếu application dùng handler chung cho mọi AccessDeniedException, việc gắn `insufficient_scope` cho tenant/object denial có thể không chính xác. Có thể cần **tách scope authorization denial và domain authorization denial**, hoặc chọn response header/body ít tiết lộ hơn theo contract.

### 12.2. HTTP 403 từ upstream không được proxy mù

Nếu RS gọi downstream internal service và nhận `403`, không nên tự copy:

```text
WWW-Authenticate: Bearer error="insufficient_scope"
```

trở lại user khi downstream dùng **khác token/identity** (service credential hoặc exchanged token). Lỗi downstream có thể là scope của **service-to-service token**, không phải scope của token client. Phải phân biệt token owner và responsibility boundary.

### 12.3. Trạng thái theo `WWW-Authenticate`

Ví dụ một cách phân loại nội bộ:

```text
status=401, bearer_error=invalid_token:
  token validation failed

status=403, bearer_error=insufficient_scope:
  scope authorization failed (subject to handler correctness)

status=403, bearer_error absent:
  could be business ACL or some other denial

status=503, no bearer_error:
  could be AS dependency outage mapped by application
```

Tài liệu hóa API contract giúp client không phải đoán bằng substring của error description.

---

## 13. Client nên làm gì khi nhận `insufficient_scope`?

Một client có thể nhận:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.write"
```

Điều đó **không có nghĩa** client nên gửi lại cùng request ngay lập tức với cùng token. Scope của **access token đang có** không thay đổi chỉ vì client retry, làm mới kết nối hoặc đổi HTTP method.

### 13.1. Decision tree phía client

```mermaid
flowchart TD
    A["Client receives HTTP response"] --> B{"Bearer error code?"}
    B -->|insufficient_scope| C{"Operation truly requires additional OAuth scope?"}
    C -->|Không rõ| D["Show appropriate no-permission state<br/>inspect documented API contract"]
    C -->|Có| E{"Is incremental authorization permitted by product/AS?"}
    E -->|Có| F["Begin explicit authorization/consent flow<br/>with scope/resource restrictions"]
    E -->|Không| G["Explain operation not permitted<br/>do not retry unchanged token"]
    B -->|invalid_token| H["Token lifecycle handler<br/>refresh/re-auth if policy allows"]
    B -->|Không có Bearer error| I["Handle documented domain/dependency error"]
    F --> J["Obtain NEW token from AS"]
    J --> K["Retry only original intended operation<br/>with replay/idempotency safeguards"]
```

Không auto-nâng quyền chỉ vì API trả `scope="orders.write"`. Scope cần nằm trong **client registration, user consent, AS policies, tenant entitlements và resource constraints**.

### 13.2. OAuth authorization request cần scope mới

Ví dụ mô tả (giá trị state/code challenge là synthetic):

```http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fclient.example%2Fcallback&scope=orders.read%20orders.write&state=synthetic_state&code_challenge=synthetic_pkce_challenge&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

Đây là **minh họa authorization code + PKCE flow**, không phải URL copy chạy production. Client phải tạo `state`/`code_verifier`/`code_challenge` bằng quy trình cryptographic thực, xác minh callback/state và tuân redirect URI policy. Nếu AS chấp thuận, token **mới** có thể được cấp scope rộng hơn; không có bảo đảm.

### 13.3. Refresh token có làm scope tăng không?

**Không mặc định.** Refresh token grant trong OAuth 2.0 không cho client tự ý yêu cầu quyền rộng hơn grant gốc. Nếu một token được cấp chỉ `orders.read`, refresh thường không biến nó thành `orders.write` chỉ vì client gắn `scope=orders.write`. AS có thể trả `invalid_scope`/denial theo chính sách.

Sai:

```text
403 insufficient_scope
    -> refresh existing token forever
    -> retry POST /orders forever
```

Đúng hơn:

```text
403 insufficient_scope
    -> assess whether additional permission is possible
    -> obtain user/admin consent through appropriate flow
    -> AS decides new authorized scopes
    -> use only newly issued token when authorized
```

### 13.4. Machine-to-machine client

Với client credentials:

```text
client_id=invoice-worker
requested scope=orders.write
```

Nếu AS registration chỉ cho `orders.read`, worker **không thể tự tạo quyền** bằng retry. Cần thay đổi client registration/role policy đã được phê duyệt và xin token mới theo grant phù hợp. Tránh đề xuất login UI cho background worker.

### 13.5. Token exchange không mặc nhiên mở rộng quyền

Nếu backend gọi downstream Billing bằng **OAuth 2.0 Token Exchange (RFC 8693)**, token được đổi phải có **audience và scope thích hợp theo AS policy**. Không được “đổi” một token read-only thành write trên resource khác nếu không có delegation/authorization được xác minh.

### 13.6. Không retry write operation bừa bãi

Nếu client nhận 403 trước khi nghiệp vụ chạy, token mới có thể được dùng để **gửi lại request sau khi được cấp quyền**. Nhưng nếu network response không rõ trạng thái commit (timeout ở bước khác), **không tự lặp POST tạo order** mà thiếu idempotency key/transaction semantics.

`insufficient_scope` là lỗi policy, không phải tín hiệu rằng mọi business operation đều an toàn để retry tự động.

## 14. Cache introspection: khi nào scope “không đủ” có thể do cache?

Opaque token RS thường gọi AS introspection rồi cache result để giảm độ trễ. Một bản ghi:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

có thể được giữ tối đa vài giây theo security policy. Khi gọi POST cần `orders.write`, RS trả 403. Trong hầu hết mô hình token scopes cố định trong lifetime, **không nên kỳ vọng scope của token cũ tự được nâng lên**; client cần token mới.

### 14.1. Không “sửa” 403 bằng cách xóa cache rồi hỏi AS liên tục

Sai:

```text
scope_missing(T, orders.write)
  -> evict cache
  -> retry introspection 5 times
  -> maybe allow if some AS replica differs
```

Nếu AS đã trả metadata hợp lệ có scope `orders.read`, đây là **authorization denial**. Re-introspect liên tục để tìm replica trả metadata quyền cao hơn có thể dẫn tới state inconsistency, retry storm và bypass policy.

### 14.2. Nếu AS thay đổi scopes động thì sao?

Một số AS có thể thay đổi token entitlements trước khi hết hạn. Nếu contract cho phép, cần:

- Quy tắc metadata/version/freshness rõ ràng.
- Introspection revalidation hoặc event invalidation có xác thực.
- Token-scoped cache TTL ngắn phù hợp security SLO.
- Không tự thêm scope cho cached principal trước AS decision.
- Phân biệt permissions từ domain ACL với OAuth scope.

**Không giả định mọi opaque AT hỗ trợ tăng scope động**, vì thông thường scope là quyền được cấp tại token issuance.

### 14.3. Cache key phải tách resource/issuer/tenant

Sai:

```text
cache[rawToken] -> principal
```

nếu một RS tin nhiều issuers/resource contexts và caller permissions khác nhau. Key phải xét:

```text
(
  trustedIssuer,
  tenantOrTrustedContext,
  targetResource,
  introspectionCallerProfile,
  HMAC(rawToken)
)
```

Một cache hit `orders.write` từ RS khác **không được** biến thành `SCOPE_orders.write` của token hiện tại nếu AS caller/resource policy không tương thích.

### 14.4. `exp` giới hạn positive cache lifetime

\[
TTL_{\mathrm{positive}}
=
\max(0,\min(TTL_{\max},exp-now-skew)).
\]

RFC 7662 không bắt buộc `exp` có mặt; nếu thiếu, chọn TTL hữu hạn theo AS–RS contract hoặc không cache. Không dùng sliding TTL để giữ principal active vô hạn khi cache hit.

### 14.5. Token revoked nhưng cache vẫn giữ scope cũ

Một token có `orders.write` trong cache vẫn **không hợp lệ** sau revoke; quyền cũ không “cứu” token. Trusted deny markers/revocation events phải có cơ chế invalidate/fence. Nếu request trả 403 vì thiếu scope nhưng token thực ra đã revoke, cần xem AS state/caching đúng, không chỉ so label trên response.

### 14.6. Dữ liệu cache không tự là authorization

Cache đã lưu metadata verified vẫn phải được so với operation hiện tại. Ví dụ token chỉ `orders.read` được cache khi GET, rồi client chuyển sang POST. RS **không được cache luôn “đã được xác thực” theo nghĩa đủ quyền mọi route**. Cần tách:

```text
Token validation cache:
  active + verified metadata for T

Request authorization:
  (T, HTTP method, route, tenant, object, current policy)
```

## 15. Revocation và expiration thắng scope check

Một token có `orders.write` nhưng đã hết hạn:

```json
{
  "active": false
}
```

hoặc có trusted expiration thời gian đã qua. Phải từ chối dưới **token validation**, không nói “scope đủ nên ALLOW”.

### 15.1. Thứ tự đánh giá tránh rò thông tin

Nếu token chưa được xác minh mà server trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="billing.admin"
```

chỉ vì nhìn route, attacker có thể thu thập scope vocabulary/operation existence mà không có credentials. Thông thường nên **xác minh token trước rồi mới công bố scope detail**, và cân nhắc không công bố required scope ở các route nhạy cảm.

### 15.2. AS outage không phải token thiếu scope

```text
AS /introspect times out
RS has no fresh trusted cache
=> cannot determine whether token active or what scopes it has
=> fail closed (often dependency error)
```

Không đặt `Scope missing` chỉ vì metadata chưa lấy được.

### 15.3. Revoke-to-deny và stale scope

AS có thể revoke token trong khi RS đang thực hiện introspection/cache hit. Nếu một response active cũ tới sau revoke event, phải có **deny-wins/fencing**, không để cache tái lưu principal. Chỉ dùng `cache.evict` có thể không đủ nếu in-flight active response ghi sau eviction.

Để kiểm chứng tính đúng đắn, theo dõi **revoke-to-deny SLO**: thời gian từ khi AS commit revoke đến khi mọi đường Resource Server liên quan từ chối token ổn định, kể cả sau các phản hồi `active:true` đến muộn. Một token đã revoked không được trở thành HTTP 403 `insufficient_scope` dựa trên principal stale; kết luận chính xác là token không còn hợp lệ để xác thực. Chỉ số này đo trạng thái bảo mật chứ không chỉ số lượng sự kiện cache eviction.

### 15.4. Dấu hiệu stale policy

Một endpoint vừa đổi required scope từ `orders.write` sang `orders.approve`. RS pod A còn policy cũ, pod B đã cập nhật. Cùng token có thể nhận 200 hoặc 403 tùy pod. Đây là **policy deployment/version skew**, không phải token “thỉnh thoảng mất scope”. Cần rollout policy đồng bộ, test contract và quan sát version.

## 16. Sender-constrained token: proof failure không phải thiếu scope

Opaque token có thể được ràng buộc với **DPoP (RFC 9449)** hoặc **mTLS certificate-bound access token (RFC 8705)**.

### 16.1. DPoP token

AS introspection metadata có thể trả `cnf.jkt`:

```json
{
  "active": true,
  "scope": "orders.write",
  "aud": "https://api.orders.example",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS phải xác minh holder proof của **request hiện tại**: chữ ký, key thumbprint, `htm`/`htu`, `ath`, `iat`/`jti`, nonce/replay policy. Nếu token được trình qua DPoP auth scheme, challenge/error handling phải theo **DPoP profile**, không ép mọi lỗi thành `WWW-Authenticate: Bearer`. Bài này đang dùng Bearer token as baseline.

**Proof sai hoặc thiếu dù scope đủ** là lỗi token presentation/sender authentication, **không phải `insufficient_scope`**.

### 16.2. mTLS-bound token

Với introspection `cnf["x5t#S256"]`, RS phải kiểm tra client certificate đã được TLS layer xác thực trên **client→RS**. Certificate RS dùng để gọi AS `/introspect` không phải chứng cứ holder.

Một token có `orders.write` nhưng holder certificate không khớp vẫn phải bị từ chối; không báo “xin scope khác”.

### 16.3. Replay cùng token không thể tăng scope

Attacker lấy được một Bearer read-only token không thể biến nó thành write token chỉ bằng replay nhiều lần, trừ khi AS/RS có lỗi validation/mapping/cache. Điều quan trọng là chặn token leakage, downgrade, scope confusion và revoked token acceptance, không coi `403 insufficient_scope` là “hệ thống đã hoàn toàn an toàn”.

## 17. Multiple Resource Servers và scope vocabulary

Hệ thống có Orders và Billing:

| API | Audience | Scope cho thao tác |
| --- | --- | --- |
| Orders GET | `https://api.orders.example` | `orders.read` |
| Orders POST | `https://api.orders.example` | `orders.write` |
| Orders approve | `https://api.orders.example` | `orders.approve` |
| Billing GET | `https://api.billing.example` | `billing.read` |
| Billing refund | `https://api.billing.example` | `billing.refund` |

Một token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.write billing.refund"
}
```

không được dùng tại Billing nếu `aud` chỉ có Orders. **Đừng trả insufficient_scope để ám chỉ muốn dùng token này tại Billing chỉ cần xin `billing.refund`**; token còn thiếu audience/resource binding.

### 17.1. Scope naming conflicts

Nếu mỗi team định nghĩa `write` chung chung, một token có `write` cho Orders có thể bị Billing hiểu là quyền refund. Nên dùng tên scope đủ phân biệt resource/operation hoặc quản lý scope registry/version rõ ràng. **Đặt tên scope không thay audience enforcement**.

### 17.2. API gateway trả 403 và downstream trả 403

Gateway có thể yêu cầu `orders.read`, Orders yêu cầu `orders.write`. Nếu user gọi POST với token read-only:

```text
Gateway:
  may pass if it checks broad authentication only

Orders:
  denies with insufficient_scope
```

Nếu gateway chặn trước và tự gửi challenge, phải bảo đảm nó biết **real downstream required scope** hoặc không công bố scope. Gateway không nên gửi header `scope=orders.read` cho POST mà actual operation cần `orders.write`.

### 17.3. Downstream service-to-service scope

Orders có thể gọi Billing với **client credentials/token exchange token riêng**. Nếu Billing trả `403 insufficient_scope`, đó có thể là scope của **Orders→Billing service token**, không phải Bearer token end user ban đầu. Gateway/Orders không được tự nói với browser rằng thêm `billing.refund` vào end-user token sẽ sửa được một lỗi service account thiếu scope.

### 17.4. Tenant isolation

Nếu resource URL chứa `/tenants/beta` và token tenant Alpha có `orders.write`, deny là tenant-policy mismatch. Challenge nên tránh lộ thông tin rằng Beta có object cụ thể hay cần “scope đặc biệt để đọc Beta”.

## 18. Trả error body an toàn và nhất quán

Ngoài status và `WWW-Authenticate`, ứng dụng có thể trả **RFC 9457 Problem Details**.

### 18.1. Một schema ứng dụng minh họa

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store

{
  "type": "https://api.orders.example/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE",
  "traceId": "synthetic-trace-42"
}
```

`type` URI ở đây chỉ là định danh lỗi minh họa; không cần khẳng định endpoint thực tế tồn tại. `code` và `traceId` là **extensions của ứng dụng**. Không echo raw `Authorization`, introspection response hoặc client secret trong Problem Details.

### 18.2. Error description có nên nêu “cần orders.write” không?

Tùy risk/UX:

- Với developer API công khai đã công bố scope catalog, có thể hữu ích.
- Với operation nội bộ nhạy cảm hoặc multi-tenant, công bố toàn bộ quyền nội bộ có thể gây enumeration.
- Không lấy `error_description` từ exception stack trace hoặc AS caller auth error.
- Không mô tả số lượng record/tenant memberships cho một principal không được phép.

RFC 6750 cho phép error metadata trong header theo syntax và privacy constraints. **Không bắt buộc mô tả chi tiết nội bộ**.

### 18.3. CORS và frontend

Trên browser SPA/BFF, frontend muốn đọc `WWW-Authenticate` có thể cần CORS `Access-Control-Expose-Headers: WWW-Authenticate` với origins/credentials policy phù hợp. Không đặt wildcard CORS và không phản hồi token qua origin không tin cậy chỉ để dễ debug.

**Với BFF**, server-side BFF có thể đọc challenge từ API rồi hiển thị “Bạn không có quyền thực hiện thao tác này” thay vì để browser thấy raw tokens. Không đẩy access token/refresh token vào browser logs/storage không cần thiết.

### 18.4. Reverse proxy có thể thay đổi status/header

Gateway hoặc WAF đôi khi:

- Đổi upstream 403 thành 401/200 với error JSON.
- Xóa `WWW-Authenticate`.
- Thêm Bearer error sai.
- Chuyển thiếu scope thành login redirect `302`.

Mỗi thay đổi có thể làm client hiểu sai semantics. Test **trên public path end-to-end**, không chỉ MockMvc ở backend.

### 18.5. Đừng HTTP 200 cho “business denied”

Sai:

```http
HTTP/1.1 200 OK

{"success":false,"reason":"INSUFFICIENT_SCOPE"}
```

Client intermediaries/metrics nhìn đây là success. Nếu tài liệu API yêu cầu một lỗi authorization, trả HTTP 403 cùng contract thích hợp, trừ khi API thực sự có giao thức khác được thiết kế rõ.

### 18.6. Tránh HTML login page cho API Bearer

Một API stateless nhận Bearer token không nên redirect client đến trang login HTML khi token thiếu scope. BFF có thể điều hướng UI qua một **flow riêng**, nhưng upstream protected resource nên giữ status/error semantics có thể lập trình được.

## 19. Quan sát và log: scope denial phải phân loại riêng

Metrics hữu ích:

| Metric | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `resource_requests_total` | Inbound API requests theo route/method | Không label raw URL object IDs |
| `oauth_insufficient_scope_total` | Token active thiếu required scope | Tách khỏi invalid_token |
| `oauth_invalid_token_total` | Token expired/revoked/malformed | Tách khỏi AS outage |
| `oauth_invalid_request_total` | Bearer transport malformed | Theo parser classification |
| `oauth_access_denied_domain_total` | Tenant/object/ACL denied | Không gọi là thiếu scope |
| `oauth_audience_mismatch_total` | Token cho resource khác | Phát hiện token confusion |
| `introspection_active_false_total` | AS xác nhận token inactive | Không count là AS dependency failure |
| `introspection_caller_auth_failure_total` | AS HTTP 401/403 với RS credential | Alert deployment/rotation |
| `introspection_dependency_errors_total` | AS 429/5xx/timeout | SLO, retry/circuit breaker |
| `scope_authority_mapping_error_total` | Metadata→authorities mismatch | Nếu có khả năng xác định |
| `oauth_required_scope_policy_version` | Version policy route/scope | Detect deployment skew |
| `oauth_token_revoke_to_deny_latency` | Token revocation correctness | Security SLO |
| `oauth_403_response_without_challenge_total` | 403 thiếu WWW-Authenticate khi cần | API contract monitoring |

### 19.1. High cardinality và token leakage

Không dùng metric labels:

```text
access_token=opq_SECRET
authorization_header=Bearer opq_SECRET
user_email=user@example
order_id=ord-123456789
client_secret=secret-value
```

Dùng allowlisted `resourceAlias`, `routeTemplate`, `method`, `errorCategory`, `issuerAlias` và safe policy ID. Scope names có thể là finite enum nhưng vẫn cần review vì custom dynamic scopes có thể tạo cardinality và reveal internal permissions.

### 19.2. Structured log an toàn

```json
{
  "event": "oauth.authorization_denied",
  "route": "POST /api/orders",
  "resourceAlias": "orders",
  "issuerAlias": "as-primary",
  "reason": "INSUFFICIENT_SCOPE",
  "requiredScopeKey": "ORDERS_WRITE",
  "status": 403,
  "traceId": "synthetic-trace-42",
  "token": "REDACTED",
  "introspectionSecret": "REDACTED"
}
```

`requiredScopeKey` là enum an toàn của ứng dụng; không cần log danh sách mọi scopes user đang có. Đặc biệt **đừng log raw introspection JSON** vì có thể chứa `sub`, `username`, `client_id`, tenant details và PII.

### 19.3. Những spike cần cảnh báo khác nhau

- **Tăng 403 insufficient_scope trên POST Orders** sau deployment: có thể route policy đổi hoặc BFF đang xin sai scope.
- **Tăng 401 invalid_token đồng loạt**: token expiration/revocation, clock skew, AS state.
- **Tăng AS caller 401 trên toàn bộ tenants**: secret rotation/integration issue.
- **Tăng AS 503**: dependency outage, có thể làm cache miss fail closed.
- **Tăng tenant/object 403/404**: domain policy change hoặc attempted IDOR.
- **Gateway trả 401 nhưng backend logs 403**: proxy đang normalize sai status.

Không chữa mọi spike bằng việc nới scope hay bỏ kiểm tra `hasAuthority`.

## 20. Rate limits, token spraying và error oracle

Nếu unauthenticated attacker có thể hỏi:

```text
POST /orders with random T -> "need orders.write"
POST /refund with random T -> "need billing.refund"
```

hệ thống vô tình công bố quyền của các routes trước khi xác minh token. Scope names thường là tài liệu công khai trong developer portal, nhưng không phải mọi permission/internal route đều nên tiết lộ qua error. Policy nên cân bằng developer experience và confidentiality.

### 20.1. Chỉ công bố required scope khi phù hợp

Một thiết kế an toàn:

1. Reject malformed credentials.
2. Xác minh token từ AS hoặc cache còn hiệu lực.
3. Kiểm tra token đúng audience/issuer/tenant context.
4. Scope gate xác định thiếu quyền.
5. Trả 403/`insufficient_scope` và optional `scope` nếu disclosure policy cho phép.

### 20.2. Không làm AS quá tải vì lỗi scope

Một attacker có token read-only vẫn có thể gửi POST hàng loạt. Sau khi token verified/cached, RS có thể deny nhanh theo scope policy. Không re-introspect token mỗi 403 để “thử AS lần nữa” nếu kết quả đang fresh theo security policy.

### 20.3. Rate limit attribution

Không tính quota hoàn toàn dựa `X-Tenant-Id` do client khai. Sử dụng đã xác minh principal/tenant nếu có, cùng anonymous/IP/edge rate limits cho traffic chưa xác thực; tránh một tenant gây noisy-neighbor khiến AS không xác minh được các tenants khác.

### 20.4. Scope catalog versioning

Nếu API thay scope requirement đột ngột mà client cũ không thể được AS cấp scope mới, client sẽ nhận 403 hàng loạt. Cần contract/version review, deprecation policy, staged rollout và monitoring, không mặc định cho phép mọi token cũ.

## 21. Lỗi scope trong multi-tenant và quyền điều kiện

Một token có `orders.write` nhưng không có membership tenant Beta. Có hai failure axes:

```text
OAuth scope:
  Allows class of action? yes

Domain entitlement:
  Allows target tenant/object? no
```

Trả domain access denied đúng contract, đừng đưa `scope="tenant-beta-admin"` như thể một OAuth scope mới có thể giải quyết vấn đề nếu AS không hề có scope đó.

### 21.1. Quyền theo hàng dữ liệu

Để đọc order:

```sql
SELECT id, tenant_id, owner_id, status
FROM orders
WHERE tenant_id = :verifiedTenantId
  AND id = :orderId;
```

Một query chỉ theo `id` có thể tiết lộ data ngoài tenant dù token authentication và scope đều chính xác. Đây là **Broken Object Level Authorization**, không phải insufficient scope.

### 21.2. Role từ nhiều nguồn

Spring principal có thể có:

```text
SCOPE_orders.read
ROLE_SUPPORT_AGENT
TENANT_alpha
```

Không tự diễn giải `ROLE_SUPPORT_AGENT` thành quyền read order Beta nếu role không được scoped. Domain role policy phải có tenant/object dimension và kiểm chứng nguồn.

### 21.3. Scope đủ nhưng account bị suspended

Nếu AS token còn `active:true` nhưng tenant/account status đã suspended, service phải deny theo current policy. Đừng trả scope insufficient nếu bổ sung scope không khắc phục suspension. Nếu AS contract coi suspension làm `active:false`, lúc đó token validation denial có thể là `invalid_token`. Phân loại theo nguồn trạng thái thực.

## 22. Negative tests trong Spring Security

Một lỗi dễ xảy ra: unit test chỉ gọi controller với mock principal có `SCOPE_orders.write` nên pass, nhưng integration thực với AS không map `scope` vào authorities.

Cần test cả:

- **MockMvc/WebTestClient** authorization gates.
- **HTTP contract** giữa RS và mock AS introspection endpoint.
- **Principal authority mapping** từ response thật.
- **Expected audience/issuer/tenant validation**.
- **Bearer challenge/status** qua gateway.
- **Revocation/caching** và các failure paths.

### 22.1. Spring MockMvc với mock opaque token

Spring Security Test cung cấp khả năng dựng authentication cho opaque token qua `opaqueToken()` request post-processor, để kiểm tra route policy.

Ví dụ (import/test fixture cần theo version):

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readOnlyTokenCannotPostOrder() throws Exception {
    mockMvc.perform(
        post("/api/orders")
            .with(opaqueToken()
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                ))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"itemId\":\"item-7\"}")
    )
    .andExpect(status().isForbidden());
}
```

**Lưu ý:** `opaqueToken()` mock tạo Authentication cho tests và có thể **bỏ qua HTTP introspection**. Test này xác minh **route policy**, **không chứng minh** RS gọi AS đúng, AS `active:false` bị reject, secret hợp lệ hoặc scope mapping từ actual JSON đúng. Cần HTTP integration riêng.

### 22.2. Test HTTP 403 và Bearer challenge

```java
// Conceptual assertion in integration test:
// expect HTTP 403
// expect WWW-Authenticate contains error="insufficient_scope"
// optionally expect scope="orders.write" IF configured by app
// ensure no raw Bearer token in response or logs
```

Không assert `scope="orders.write"` nếu handler/framework contract không cấu hình header này, vì RFC 6750 cho phép omit scope.

### 22.3. Scope mapping unit test

```text
Input:
  {"active":true,"scope":"orders.read"}

Expected:
  Authentication has SCOPE_orders.read
  Authentication does NOT have SCOPE_orders.write
  POST /api/orders -> 403
```

### 22.4. AS introspection contract test

Mock AS yêu cầu:

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <ORDERS_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

Verify HTTP method, content type, form-encoding, Basic caller authentication và TLS/trust settings trong môi trường test thích hợp. AS response `active:true` + `scope=orders.read` phải map đúng authorities; `active:false` không được đi vào route scope policy như token valid.

### 22.5. Mocking giúp cô lập lỗi nhưng không thay end-to-end

Một MockMvc `opaqueToken().authorities("SCOPE_orders.write")` sẽ pass route dù production AS không bao giờ trả scope đó. Phải có ít nhất một end-to-end staging test kiểm tra AS issuance/introspection, Spring mapping và scope denial đúng sau deployment.

## 23. Ma trận kiểm thử Error semantics: Scope không đủ

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Không có Authorization header | `401` và Bearer challenge phù hợp |
| 02 | Bearer token active + `orders.read` gọi GET Orders | Qua scope gate |
| 03 | Bearer token active + `orders.read` gọi POST Orders | **403 insufficient_scope** |
| 04 | Bearer token active + `orders.write` gọi POST Orders | Qua scope gate nếu các checks khác đạt |
| 05 | AS trả `active:false` | 401 invalid_token, không 403 scope |
| 06 | Token revoked nhưng metadata cũ có `orders.write` | Không dùng scope cũ để allow |
| 07 | Token hết `exp` nhưng còn scope | Invalid token |
| 08 | Token wrong issuer | Reject as invalid for RS |
| 09 | Token wrong audience dù có `orders.write` | Reject audience, không chỉ 403 scope |
| 10 | Token đúng audience nhưng scope trống | 403 nếu route yêu cầu scope |
| 11 | RFC 7662 thiếu `scope` | Không tự cấp wildcard |
| 12 | RFC 7662 trả `scope:null` | Strict contract handling, no authority escalation |
| 13 | RFC 7662 `scope` sai kiểu array không theo contract | Reject/strict adapter |
| 14 | RFC 7662 `scope` có duplicate tokens | Không cấp quyền mới |
| 15 | `orders.readall` với route cần `orders.read` | Exact-match deny |
| 16 | `Orders.Read` với route cần `orders.read` | Case-sensitive deny |
| 17 | `orders.write` scope bị nối vào `ROLE_ADMIN` | Security mapping test chặn |
| 18 | `hasRole("orders.write")` thay `hasAuthority` | Mapping test phát hiện |
| 19 | `SCOPE_orders.read` nhưng POST cần `SCOPE_orders.write` | 403 |
| 20 | Route thiếu anyRequest denyAll | Test endpoint mới không public |
| 21 | Endpoint policy AND hai scopes, token thiếu một | 403 |
| 22 | Endpoint policy OR hai scopes, token có một | Allowed by scope policy |
| 23 | OR policy bị ghi thành scope challenge như AND | API contract review chặn hiểu lầm |
| 24 | Scope hierarchy `orders.admin` không được định nghĩa | Không auto match `orders.read` |
| 25 | Custom introspector ném BadOpaqueTokenException vì thiếu scope | Test phát hiện 401 sai semantics |
| 26 | Custom introspector quên map scopes thành authorities | Test phát hiện lỗi RS mapping |
| 27 | Default opaque mapping `orders.read` | `SCOPE_orders.read` |
| 28 | Custom mapping tự thêm `SCOPE_orders.write` khi AS chỉ cấp read | Fail privilege escalation test |
| 29 | AS trả HTTP 200 + `active:"true"` | Invalid response, no principal |
| 30 | AS trả HTTP 200 thiếu `active` | Invalid response, no principal |
| 31 | AS HTTP 401 vì caller Basic secret sai | Fail closed; không report insufficient_scope |
| 32 | AS HTTP 403 caller không được introspect | Integration failure, no principal |
| 33 | AS HTTP 429 | Bounded retry/dependency handling, không scope denial |
| 34 | AS HTTP 503/timeout | Fail closed, không chế scope metadata |
| 35 | TLS AS certificate mismatch | Không retry trust error/fail open |
| 36 | Client Bearer header malformed | Reject theo Bearer input policy |
| 37 | Client gửi token qua header và query cùng lúc | `invalid_request` / reject |
| 38 | Client gửi Bearer token ở URL query | Reject according to transport policy |
| 39 | Client không auth nhưng API công bố required admin scope | Sensitive disclosure test |
| 40 | Token active thiếu scope, response HTTP 401 | Regression test phát hiện |
| 41 | Token active thiếu scope, response HTTP 200 error JSON | Regression test phát hiện |
| 42 | 403 trả `error="invalid_scope"` | Sai protected-resource semantics |
| 43 | 403 trả `error="insufficient_scope"` | Đúng Bearer error khi thực sự thiếu scope |
| 44 | Header `scope` vắng mặt | Vẫn hợp lệ theo RFC 6750 |
| 45 | Header `scope` chứa only required safe scopes | Đúng disclosure policy |
| 46 | Header `scope` lộ dynamic internal permissions | Security review chặn |
| 47 | Header `scope` trong OR policy gây hiểu sai | Omit hoặc document rõ |
| 48 | WWW-Authenticate bị gateway xóa | End-to-end test phát hiện |
| 49 | Gateway đổi backend 403 thành login 302 | API contract regression |
| 50 | Gateway đổi 403 thành 401 | Client handling regression |
| 51 | Browser không đọc được challenge do CORS | Expose headers theo trusted CORS policy |
| 52 | Problem Details body chứa raw token | Redaction test chặn |
| 53 | Problem Details body chứa RS Basic secret | Redaction test chặn |
| 54 | Body không có `scope` nhưng 403 chuẩn | Client vẫn xử lý được |
| 55 | AS issuance request scope không được phép | AS `invalid_scope`/policy error, không RS insufficient_scope |
| 56 | Client refresh RT rồi token vẫn read-only | Không auto-loop đến vô hạn |
| 57 | Client xin scope mở rộng qua consent flow | AS quyết định grant mới |
| 58 | Client tự chèn `orders.write` vào opaque token string | Token invalid |
| 59 | Client credentials grant không có write permission | Không tự tăng scope |
| 60 | Token exchange downstream không có Billing scope | Chỉ downstream policy xử lý |
| 61 | Downstream 403 dùng service credential khác | Không copy challenge mù tới browser |
| 62 | Tenant Alpha token đủ scope gọi Beta object | Domain/tenant deny, không gọi insufficient_scope nếu scope đủ |
| 63 | Token đủ scope nhưng không sở hữu order | Domain 403/404 |
| 64 | Token đủ scope nhưng account suspended | Domain/AS state deny theo contract |
| 65 | Token đủ scope nhưng ABAC location/time denies | Business authorization deny |
| 66 | Token đủ scope nhưng DPoP proof thiếu | Sender-auth failure |
| 67 | DPoP proof sai `ath` | Sender-auth failure |
| 68 | DPoP proof `jti` replay | Sender-auth failure |
| 69 | mTLS-bound token wrong certificate | Sender-auth failure |
| 70 | mTLS-bound token scope read-only | Scope 403 nếu holder valid và write requested |
| 71 | Cache key chỉ theo `sub` gây scope bleed | Cache isolation test chặn |
| 72 | Cache key không tách issuer/resource | Cross-resource test chặn |
| 73 | Cached read token dùng POST | Không auto ALLOW vì cache hit |
| 74 | Cached token revoked nhưng scope write | Deny marker thắng |
| 75 | Late active response sau revoke event | Không tái cache ALLOW |
| 76 | Cache positive TTL vượt `exp` | Cap TTL |
| 77 | Cache sliding TTL trên mỗi hit | Test chặn stale indefinite |
| 78 | AS error negative-cached thành token inactive | Test phát hiện lỗi dependency |
| 79 | AS scope metadata trở nên khác giữa replicas | Consistency contract/test |
| 80 | Deployment scope policy lệch pod A/B | Policy-version monitoring |
| 81 | MockMvc `opaqueToken()` test pass nhưng AS mapping sai | Bổ sung HTTP integration test |
| 82 | MockMvc read-only POST denies 403 | Route scope gate verified |
| 83 | WebTestClient read-only POST denies 403 | Reactive gate verified |
| 84 | Spring exception handler custom làm mất Bearer header | Handler contract regression |
| 85 | Challenge default handler không gửi `scope` | Không coi là sai RFC |
| 86 | AccessDenied handler gắn insufficient_scope cho mọi domain ACL | Semantics review/test |
| 87 | Scope mismatch metric tăng sau deploy | Phân biệt policy vs AS outage |
| 88 | AS 401 caller credential tăng sau secret rotation | Không coi client AT invalid |
| 89 | Metrics labels có raw Bearer token | Security test chặn |
| 90 | Metrics labels có unbounded dynamic scope | Cardinality policy |
| 91 | Error logs có full introspection JSON PII | Redaction test chặn |
| 92 | Invalid token spraying gây nhiều AS requests | Edge rate limit/bulkhead |
| 93 | Cache miss trên mỗi 403 tạo introspection storm | Reuse fresh metadata, no scope retry |
| 94 | Browser tự retry POST vô hạn trên 403 | Client loop test chặn |
| 95 | BFF hiện raw security response cho frontend | Sanitize according to UX policy |
| 96 | 403 chứa tenant ID khác | Enumeration/privacy regression |
| 97 | HTTP 403 bị cache shared intermediary sai | Response cache-policy test |
| 98 | HTTP status 503 từ AS outage bị chuyển thành 403 | Dependency observability regression |
| 99 | Resource server trả Bearer challenge cho DPoP-only profile | Token-type/profile test |
| 100 | End-to-end token active thiếu scope | Stable 403, no business side effect |

**Chạy test bằng synthetic tokens, test credentials và AS mock/staging được ủy quyền**; không dùng production client secrets trong fixtures, không gửi raw access tokens tới online public inspection tools. Negative tests quan trọng hơn chỉ kiểm tra “token có scope đúng thì 200”.

## 24. Bài thực hành: xây một Orders API xử lý thiếu scope đúng chuẩn

Mục tiêu: client có token chỉ `orders.read` không thể tạo order và nhận **403 insufficient_scope**, trong khi token revoked/hết hạn bị xử lý như **invalid token**.

### Bước 1 — Chọn OAuth policy

```text
Resource:
    https://api.orders.example

GET /api/orders:
    orders.read

POST /api/orders:
    orders.write

POST /api/orders/{id}/approve:
    orders.approve AND orders.read
```

Ghi scope catalog và API contract, không suy hierarchy tự động.

### Bước 2 — Mock AS RFC 7662

Đối với token test `T_READ`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Đối với `T_WRITE`:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Đối với `T_REVOKED`:

```json
{"active": false}
```

**Đặt test clock tương ứng với `exp` fixture**: nếu thời điểm chạy đã vượt `exp`, token không nên được coi hợp lệ.

### Bước 3 — Cấu hình Spring Resource Server

Cấu hình AS trusted URI, RS caller credential và OpaqueTokenIntrospector đúng version. Route/method authorization dùng `hasAuthority("SCOPE_orders.read")` hoặc `hasAuthority("SCOPE_orders.write")`.

### Bước 4 — Thử GET với token read-only

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_READ
```

Expected: qua scope gate, sau đó domain policy quyết định kết quả. Nếu có mock domain data hợp lệ, 200.

### Bước 5 — Thử POST với token read-only

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_READ
Content-Type: application/json

{"itemId":"item-7"}
```

Expected: 403, Bearer error `insufficient_scope` nếu handler/profile hỗ trợ và được cấu hình; **không có order được tạo**. Header `scope` tùy chọn, không bắt buộc.

### Bước 6 — Thử token write

```http
POST /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer T_WRITE
Content-Type: application/json

{"itemId":"item-7"}
```

Expected: qua scope gate; domain validation và business logic quyết định 2xx/4xx phù hợp.

### Bước 7 — Thử token revoked

```text
AS returns active:false for T_REVOKED
```

Expected: 401 `invalid_token` theo Bearer contract, không gọi controller tạo order, không trả `insufficient_scope`.

### Bước 8 — Thử sai audience

AS trả `active:true`, `scope=orders.write` nhưng `aud=Billing`. Expected: token bị từ chối trước khi scope được coi là quyền tại Orders.

### Bước 9 — Thử object policy

Token `T_WRITE` đúng scope nhưng user không được ghi order của tenant khác. Expected: domain access denied, không có side effect. Chọn 403/404 theo privacy contract.

### Bước 10 — Thử AS outage

AS mock timeout và không có fresh cache hợp lệ. Expected: fail closed; thông tin lỗi dependency không trở thành `insufficient_scope` và không tạo order.

### Bước 11 — Thử frontend/BFF

Client nhận 403 insufficient_scope. Thay vì refresh/retry vô hạn, hiển thị “Bạn chưa được cấp quyền tạo đơn hàng”, hoặc điều hướng đến authorization flow được AS/consent policy hỗ trợ. Không gửi access token vào frontend logs.

### Bước 12 — Thử gateway public path

Đảm bảo gateway không thay 403 thành 401/302, không mất challenge, không thêm scopes sai. Test CORS expose header khi client browser cần đọc.

### Bước 13 — Thử observability

So sánh metrics `invalid_token`, `insufficient_scope`, domain-denied và AS dependency errors. Kiểm tra logs/traces không có raw token, RS Basic secret, full introspection metadata.

### Bước 14 — Thử cache và revocation

Tạo fresh cache cho `T_WRITE`, AS revoke T, truyền trusted revoke event, đảm bảo RS deny dù scope write còn trong cache cũ. Test late active response không làm token hồi sinh.

## 25. Runbook: vì sao API trả 403 insufficient_scope?

Khi sản phẩm thấy số lượng 403 tăng mạnh:

1. **Xác định source của 403:** gateway, RS AuthorizationManager, method security, domain service hay downstream?
2. **Kiểm tra `WWW-Authenticate`:** có `error="insufficient_scope"` thật không?
3. **Kiểm tra token validation:** `active:true`, issuer/audience/expiration đúng? Không đọc raw token trong logs.
4. **So sánh scopes đã verify với required scopes của route** trong môi trường test hoặc trace có quyền.
5. **Kiểm tra Spring authorities:** `orders.write` đã map thành `SCOPE_orders.write` chưa?
6. **Kiểm tra `hasAuthority`/`hasRole`:** có nhầm `SCOPE_` và `ROLE_` không?
7. **Kiểm tra route method matching:** POST có bị cấu hình cần scope GET không, hoặc catch-all deny?
8. **Kiểm tra policy rollout:** pods/regions có cùng version và scope catalog không?
9. **Kiểm tra AS token issuance:** client đang request scope nào; AS có grant đúng không?
10. **Kiểm tra BFF/client:** có đang refresh token cũ, luôn nhận scope read-only?
11. **Kiểm tra audience/resource:** client có đang dùng Billing token ở Orders?
12. **Kiểm tra domain ACL:** nếu scope đủ, 403 có thể do owner/tenant, không phải insufficient_scope.
13. **Kiểm tra token caches:** có mapping cũ hoặc wrong issuer context?
14. **Kiểm tra AS caller credentials:** nếu AS đang 401, vấn đề không phải scope user.
15. **Kiểm tra gateway response transforms:** status/header có bị normalize sai không?
16. **Khắc phục tại đúng owner:** client consent/registration, AS scope mapping, RS policy, handler hoặc domain entitlements.
17. **Thêm regression tests** cho lỗi được sửa, đặc biệt không vô tình fail open.
18. **Không tạm bỏ `hasAuthority`** chỉ để giảm tỷ lệ 403.

### 25.1. Client nói “tôi đã login rồi”

Login thành công hoặc token `active:true` không bảo đảm token có mọi quyền. Cần kiểm tra scope **của token đang trình** và AS grant; có thể user được đăng nhập nhưng ứng dụng chưa được cấp `orders.write`.

### 25.2. Một số pods 200, một số pods 403

Khả năng policy version skew, cache contamination hoặc filter chains khác nhau. Lấy safe policy-version/route/issuer metrics, xác minh deployments. Không fallback cho token qua pod “dễ” hơn để né chính sách.

### 25.3. GET thành công nhưng POST bị 403

Đây có thể hoàn toàn đúng: `orders.read` và `orders.write` là hai permissions khác nhau. Kiểm tra route mapping và business scope design trước khi sửa.

### 25.4. 403 sau secret rotation

Nếu RS mất quyền introspect vì Basic secret chưa được rollout đồng đều, lỗi **AS caller authentication** thường xuất hiện; đừng map tất cả như scope thiếu. Kiểm tra AS 401/403, secrets manager và deployment epoch.

### 25.5. 403 sau chuyển tenant

Nếu token scoped cho Alpha mà request target Beta, domain authorization phải deny dù scope giống nhau. Xin thêm `orders.read` chưa chắc giải quyết; có thể cần đúng tenant membership/grant theo AS/domain policy.

### 25.6. 403 do method security

Nếu endpoint HTTP route đã pass `orders.read` nhưng service method cần thêm `orders.approve`, việc 403 từ method interceptor là hợp lệ. Cần trace policy ID và phân biệt required OAuth scope với domain role để challenge không gây hiểu nhầm.

### 25.7. Scope trong token đã được “đổi” nhưng cache chưa cập nhật

Nếu AS cho phép dynamic scopes trong cùng token lifetime theo extension contract, cần revalidation/invalidation với freshness bound. Nếu AS dùng immutable token scopes, client phải xin token mới; việc xóa cache không làm AS tự tăng quyền.

### 25.8. Frontend login loop

Nếu frontend coi mọi 403 là “session expired” và refresh/re-auth ngay, user có thể bị lặp vô hạn. Cần client handling phân biệt `401 invalid_token`, `403 insufficient_scope`, `403 business-denied` và `503 dependency-unavailable`.

## 26. Mẫu API error contract cho nhóm phát triển

| HTTP status | `WWW-Authenticate` | Client action | Owner |
| --- | --- | --- | --- |
| 401 missing credentials | Bearer challenge (error có thể vắng) | Attach authorized token/login flow | Client/API |
| 401 `invalid_token` | Bearer error `invalid_token` | Refresh/re-auth nếu policy cho phép | Client/AS |
| 400 `invalid_request` | Bearer error `invalid_request` nếu phù hợp | Sửa token transport/request | Client |
| **403 `insufficient_scope`** | Bearer error `insufficient_scope`, optional `scope` | Hiển thị thiếu quyền hoặc consent flow phù hợp; không auto-retry same token | Client/AS/policy |
| 403/404 domain deny | Có thể không dùng insufficient_scope | Xem membership/owner/object entitlements; không tự tăng OAuth scopes | Domain |
| 401/403 at AS introspection | Không proxy nguyên AS header tới user | Sửa caller credentials/permissions; fail closed | Platform/AS |
| 429 from AS | Dependency/rate-limit policy | Bounded retry/backoff ở RS, không scope escalation | Platform |
| 503 AS unavailable | Dependency error theo API contract | Backoff/temporary UX, không tự login loop | Platform |

**Đừng đoán mã Bearer error từ HTTP status đơn lẻ.** Chỉ gắn `insufficient_scope` khi principal đã xác thực hợp lệ và nguyên nhân thực sự thuộc OAuth scope policy.

## 27. Checklist production

1. Phân biệt **token validation** và **OAuth scope authorization**.
2. AS `active:false` không được hiểu là thiếu scope.
3. AS caller HTTP 401 không phải user `invalid_token`.
4. Token đúng `active:true` nhưng thiếu operation scope → 403 theo RFC 6750.
5. Challenge có `error="insufficient_scope"` khi đúng Bearer error semantics.
6. `scope` trong challenge là **optional**, không bắt buộc.
7. Nếu có `scope`, dùng canonical OAuth scope names, không `SCOPE_` Spring prefix.
8. Không công bố scope/tenant/internal role details vượt disclosure policy.
9. `invalid_scope` ở AS khác `insufficient_scope` tại RS.
10. Không trả 401 chỉ vì token active thiếu scope.
11. Không trả 403 insufficient_scope khi AS chưa xác minh được token.
12. Không biến AS timeout/503 thành principal hoặc default scopes.
13. Có HTTP error mapping đúng cho dependency failure.
14. Không retry `active:false`/scope denied vì đã có kết luận policy.
15. Không refresh token với kỳ vọng tự tăng scope.
16. Incremental authorization phải đi qua AS/consent/client-registration policy.
17. Không tự retry business POST vô hạn sau 403.
18. Dùng exact-match scope tokens, không substring/prefix.
19. Scope case-sensitive nếu AS–RS contract không quy định khác.
20. Kiểm soát AND/OR policy, không làm `scope` challenge gây hiểu nhầm.
21. Scope hierarchy chỉ có nếu explicit policy.
22. `SCOPE_` Spring authority khác OAuth scope string.
23. Không dùng `hasRole` thay `hasAuthority` nếu intent là scope.
24. Custom introspector không tự thêm admin/write scope.
25. Custom introspector không ném token-invalid exception cho mọi thiếu quyền.
26. Có default/custom access denied handler phù hợp Bearer profile.
27. Kiểm thử header `WWW-Authenticate` qua public gateway.
28. Kiểm thử response body không lộ token/secret/PII.
29. API stateless Bearer có CSRF policy riêng với cookie/session apps.
30. Route/method policy và method-level policy không mâu thuẫn.
31. Token audience đúng resource trước khi dùng scope.
32. Tenant/object/ACL authorization không bị thay bằng scope gate.
33. Do not accept token của tenant A cho dữ liệu tenant B.
34. DPoP/mTLS proof failure không coi là thiếu scope.
35. Cache principal/metadata được scoped theo issuer/resource/caller/context.
36. Positive cache TTL không vượt `exp` khi có.
37. Revocation/deny marker thắng cached authorities.
38. Không dùng AS response stale để phục hồi revoked token.
39. Client xử lý 401/403/503 theo nguyên nhân và API contract.
40. BFF không để raw Bearer token rò ra browser logs.
41. Gateway không đổi 403 thành 302/200 bất ngờ.
42. CORS expose WWW-Authenticate khi cần và chỉ với trusted origins.
43. Metrics tách scope denial, invalid token, object denial và AS outage.
44. Không metric-label raw token, email, order ID hoặc unbounded dynamic scopes.
45. Có alerts khi policy-version skew gây 403 khác nhau theo replica.
46. Dùng synthetic tokens/credentials trong tests.
47. MockMvc/WebTestClient kiểm tra authority gates.
48. Mock AS HTTP integration kiểm tra RFC 7662 response mapping.
49. End-to-end test 403 scope, 401 revoke, 403/404 domain và 503 outage.
50. Test negative cases và no side effects khi scope thiếu.
51. Test custom AccessDeniedHandler không phá RFC 6750 challenge.
52. Test header disclosure policy và Problem Details nếu sử dụng.
53. Test client không auto-loop trên insufficient_scope.
54. Test AS `invalid_scope` trong issuance flow riêng.
55. Review Spring Security/AS version behavior trước khi release.
56. Có runbook để điều tra 403 bằng safe traces.
57. Không tạm `permitAll`/bỏ scope check để sửa incident.
58. Không copy challenge từ downstream khác identity/token.
59. Không dùng cache hit nghĩa là mọi route authorized.
60. Tài liệu API ghi rõ scope yêu cầu cho từng operation và các lỗi có thể xảy ra.

**Kết luận:** **“Scope không đủ”** là lỗi **authorization của một access token đã được xác minh hợp lệ**. Theo **RFC 6750**, Resource Server thường phản hồi **HTTP 403** với Bearer error **`insufficient_scope`**, có thể kèm `scope` yêu cầu nếu disclosure policy cho phép. **Không nhầm** lỗi này với `invalid_token` khi token hết hạn/revoke, `invalid_scope` ở AS trong flow xin token, lỗi caller credentials của RS khi introspect, hoặc domain/tenant/object access denied. Với opaque access token, RS lấy `scope` từ **trusted RFC 7662 introspection response**, ánh xạ sang Spring `SCOPE_*` authorities rồi áp route/method/domain policy chính xác. Client có thể xin quyền bổ sung qua AS khi được phép, nhưng **retry/refresh cùng token không tự biến read-only thành write**. Hệ thống đúng không chỉ trả status đúng: nó **không leak secrets, không tạo business side effects, không bỏ qua audience/revocation và không fail open** khi dependency lỗi.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scope syntax, authorization/token endpoint errors `invalid_scope`, client authorization.
- **RFC 6750 — The OAuth 2.0 Bearer Token Usage:** Bearer challenge, `invalid_request`, `invalid_token`, **`insufficient_scope`**, HTTP status guidance.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, space-delimited `scope`, `aud`, `exp`, protected introspection endpoint.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token invalidation/revocation semantics.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8693 — OAuth 2.0 Token Exchange:** audience- and scope-constrained downstream tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof/nonce/replay constraints and token presentation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security guidance and token misuse prevention.
- **RFC 9110 — HTTP Semantics:** HTTP 401/403 and `WWW-Authenticate` semantics.
- **RFC 9457 — Problem Details for HTTP APIs:** standard Problem Details representation, optional for an API's error body.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** `OpaqueTokenIntrospector`, scope-to-authority mapping.
- **Spring Security Reference — Servlet OAuth 2.0 Resource Server:** bearer authentication entry point và access denied behavior.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`, `SecurityWebFilterChain`.
- **Spring Security API — BearerTokenAccessDeniedHandler:** Bearer access denied response semantics.
- **Spring Security Test Reference — MockMvc / WebTestClient / opaqueToken():** scope-authorization tests, không thay HTTP introspection contract tests.
- **OWASP API Security Top 10:** Broken Object Level Authorization (BOLA) và broken authentication.
- **OWASP Logging Cheat Sheet:** không ghi raw access tokens, secrets và metadata PII trong logs/tracing.
- **OWASP Secrets Management Cheat Sheet:** AS introspection caller secret lifecycle và rotation.
