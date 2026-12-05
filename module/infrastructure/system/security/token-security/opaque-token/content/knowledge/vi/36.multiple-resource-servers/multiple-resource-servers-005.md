# Scope riêng từng API khi có nhiều Resource Server: phân quyền OAuth 2.0 opaque token theo ranh giới tài nguyên

Khi hệ thống có nhiều **Resource Server** (RS) như **Orders API**, **Billing API**, **Inventory API** và **Admin API**, một opaque access token không nên được coi là chìa khóa chung mở mọi dịch vụ. Mỗi API cần công bố **scope riêng tương ứng với quyền thao tác**, kiểm tra **audience/resource binding**, chỉ tin metadata introspection từ **Authorization Server** (AS) đáng tin cậy, và áp dụng **quyền trên đối tượng/tenant** trong nghiệp vụ.

Bài **“Scope riêng từng API”** nằm trong chương **“Nhiều resource server”** của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Module hướng đến hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh qua introspection, quản lý scope, audience, expiration, revocation, caching và khả năng chịu lỗi. Trọng tâm của bài là **thiết kế ranh giới cấp quyền giữa các APIs**, từ lúc AS cấp token, RS introspect và kiểm tra scope, đến khi service gọi service khác.

> **Nguyên tắc số một:** **Scope và audience giải quyết hai câu hỏi khác nhau**. `scope=orders:read` nói token được cấp một quyền thao tác có tên như vậy; `aud=orders-api` nói token dành cho Orders API. Một token cho Billing **không trở thành token hợp lệ của Orders** chỉ vì bên trong có chuỗi `orders:read`. Ngược lại, một token có audience Orders nhưng không có scope cần thiết vẫn **không được** đọc đơn hàng.

Các ví dụ dùng OAuth 2.0, RFC 7662 introspection và Spring Security Servlet Resource Server. **Các trường `iss`, `aud`, `tenant_id` trong introspection response phụ thuộc hợp đồng AS–RS; RFC 7662 không bắt buộc mọi AS phải trả tất cả trường đó.** Hệ thống yêu cầu audience phải cấu hình AS cung cấp thông tin phù hợp hoặc bảo đảm tính dành riêng cho RS bằng cơ chế introspection/trust khác đã đặc tả. Khi không có đủ bằng chứng, **fail closed**, không “bỏ qua audience cho chạy được”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `scope`, `audience`, `issuer`, `client_id`, `subject` và quyền trên dữ liệu.
2. Thiết kế bộ scope **độc lập cho từng API** theo nguyên tắc least privilege.
3. Mô tả cách Authorization Server giới hạn scope theo client, consent/grant, resource và chính sách.
4. Hiểu RFC 8707 **Resource Indicators** và trường hợp AS cấp token có audience cụ thể.
5. Hiểu vì sao RFC 7662 `active:true` **không tự đủ** nếu RS không xác minh audience/scope trong đúng trust context.
6. Cấu hình Spring Security `hasAuthority("SCOPE_...")` cho Orders/Billing, không gộp mọi API vào `authenticated()`.
7. Bọc `OpaqueTokenIntrospector` để kiểm audience từ metadata đáng tin mà không cấp principal khi thiếu/sai dữ liệu.
8. Thiết kế gateway, BFF và service-to-service calls không chuyển tiếp token sang sai API.
9. Phân vùng introspection cache theo AS/RS/audience/policy, và giữ expiration/revocation SLO.
10. Kiểm thử cross-API replay, scope confusion, multi-tenant/ACL, token exchange, outage và configuration drift.

## 2. Bài toán thực tế: một AS, nhiều Resource Server

Giả sử một tổ chức có các APIs:

| Resource Server | Dữ liệu chính | Audience logic | Các scope ban đầu |
|---|---|---|---|
| Orders API | Đơn hàng | `orders-api` | `orders:read`, `orders:write` |
| Billing API | Hóa đơn/thanh toán | `billing-api` | `billing:read`, `billing:charge` |
| Inventory API | Kho | `inventory-api` | `inventory:read`, `inventory:adjust` |
| Admin API | Quản trị hệ thống | `admin-api` | `admin:audit`, `admin:users:manage` |

Những tên `orders-api` và scope trên là **ví dụ contract do hệ thống định nghĩa**, không phải giá trị bắt buộc của OAuth. Audience thực tế có thể là URI (`https://api.example.com/orders`) hoặc identifier theo hợp đồng với AS. Điều quan trọng là **AS và RS thống nhất chính xác cách biểu diễn/so khớp**.

### Điều gì xảy ra nếu chỉ kiểm token “đã đăng nhập”?

Một Billing API có rule:

```java
.anyRequest().authenticated()
```

Nếu nó chấp nhận mọi token active của cùng AS, token chỉ dành cho Orders có thể bị sử dụng để gọi Billing. **Authentication thành công không chứng minh authorization đúng resource.**

### Thiết kế đúng hơn

```text
Access token T:
  issuer   = trusted AS
  audience = orders-api
  scope    = orders:read

GET /orders/42:
  audience check PASS, scope PASS, Order ACL required

GET /billing/invoices/42:
  audience check FAIL before business handler
  even if token contains another overlapping scope string
```

## 3. Bốn ranh giới ủy quyền phải xét độc lập

```mermaid
flowchart TD
    C["Client sends opaque Bearer token T"] --> R["Resource Server receives T"]
    R --> A["Introspection with trusted Authorization Server"]
    A --> V{"Verified active and metadata valid?"}
    V -- "No / unknown" --> X["DENY / fail closed"]
    V -- "Yes" --> I{"Issuer / AS trust domain correct?"}
    I -- "No" --> X
    I -- "Yes" --> U{"Audience belongs to this API?"}
    U -- "No" --> X
    U -- "Yes" --> S{"Required API scope present?"}
    S -- "No" --> Y["DENY insufficient permission"]
    S -- "Yes" --> D{"Tenant / object ACL permits?"}
    D -- "No" --> Y
    D -- "Yes" --> H["Execute protected handler"]
```

Bốn lớp chính:

1. **Trust/issuer**: token có được kiểm bởi AS mà RS tin cậy, với đúng AS client authentication và profile không?
2. **Resource binding/audience**: token có dành cho RS này không?
3. **Action authorization/scope**: token có quyền đọc/ghi/điều chỉnh tương ứng với endpoint không?
4. **Domain authorization/ACL**: chủ thể/client có được thao tác với **record, tenant, account** cụ thể không?

**Không thay một lớp bằng lớp khác**. Một token active với scope `orders:read` vẫn có thể bị từ chối khi Order thuộc tenant khác.

## 4. Scope là gì, ai định nghĩa và ai diễn giải?

Trong OAuth 2.0, `scope` là tập các chuỗi chỉ phạm vi quyền được cấp cho access token. **RFC 6749** xác định cú pháp của scope, nhưng ý nghĩa cụ thể của từng giá trị do AS và resource ecosystem định nghĩa.

Ví dụ:

```text
orders:read
orders:write
billing:read
billing:charge
inventory:read
inventory:adjust
```

### Điều cần nắm

- `orders:read` **không phải chuẩn toàn cầu**. Đây là scope do tổ chức đặt tên.
- `read` chung chung dễ bị trùng ý nghĩa giữa APIs; **namespace** giúp người đọc/configuration rõ ràng hơn.
- Spring Security mặc định có thể chuyển scope thành `GrantedAuthority("SCOPE_orders:read")`.
- Scope **không phải URL path**; bạn phải map endpoint/action → required authorities.
- Scope **không tự nói** người dùng là chủ của một tài nguyên.
- Scope là **một giới hạn cấp quyền**, không phải yêu cầu mọi request có token là phải được phép.
- AS có thể cấp scope ít hơn scope client đã yêu cầu.
- Scope cũng có thể gắn với machine-to-machine client, không nhất thiết có end-user consent.

### Không nên thiết kế scope như sau

```text
read
write
admin
all
api
user
full_access
```

Những tên này dễ dẫn đến quyền quá rộng khi nhiều RS chia sẻ một AS. Nếu vẫn dùng scope chung theo policy, cần bảo đảm **audience binding và mapping riêng**, đồng thời có tài liệu không gây nhầm lẫn.

## 5. Audience khác scope ra sao?

| Thuộc tính | Scope | Audience |
|---|---|---|
| Câu hỏi | Caller được làm loại thao tác nào? | Token dành cho resource nào? |
| Ví dụ | `orders:read` | `orders-api` |
| Định nghĩa | Authorization semantics của hệ sinh thái | AS–RS resource identifier contract |
| Có thể có nhiều giá trị? | Có | Có theo profile/AS |
| Được Spring map thành `SCOPE_`? | Thường có | **Không tự động là authorization rule** |
| Thay object ACL không? | Không | Không |
| Ngăn dùng token Orders tại Billing? | Chưa đủ nếu không audience | Có khi RS enforce chính xác |
| Cần validate từ AS đáng tin? | Có | Có |

**Không coi prefix của scope là phép kiểm audience.** Một token có `scope="orders:read billing:read"` nhưng `aud="orders-api"` **không được** sử dụng tại Billing, trừ khi hệ thống có thêm bằng chứng/contract hợp lệ cho Billing audience.

### Một token nhiều audiences?

Một AS có thể phát token với `aud=["orders-api","billing-api"]` theo profile được phê duyệt. Khi đó token có **blast radius rộng hơn**: bị lộ ở Orders có thể được mang sang Billing nếu scope Billing cũng hiện diện. Ưu tiên **token audience hẹp** khi khả thi; việc dùng nhiều audience phải là quyết định bảo mật có chủ ý.

## 6. `client_id` và `sub` không thay audience

Introspection response có thể chứa:

```json
{
  "active": true,
  "client_id": "web-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

- `client_id`: client được AS xác nhận đã nhận token, không phải nơi token được phép dùng.
- `sub`: subject identifier (có thể là user, hoặc theo profile); không tự là audience.
- `aud`: token dành cho resource nào theo AS contract.
- `scope`: những permissions loại thao tác nào.

Một BFF `client_id=web-bff` có thể xin **hai access tokens khác nhau**, một dành cho Orders, một dành cho Billing. Dùng chung client ID không có nghĩa nên dùng chung access token.

### Machine-to-machine

Một client credentials token có thể có `client_id=settlement-worker` và **không có user `sub`**. Billing API vẫn có thể xác minh audience và `billing:charge`, rồi kiểm business policy cho workload. Không gán `sub=client_id` một cách tùy tiện để “fix null”.

## 7. Introspection RFC 7662 trong hệ thống nhiều RS

Mỗi RS gọi endpoint introspection được AS cấp quyền, thường bằng credential của chính RS:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders RS
    participant B as Billing RS
    participant A as Authorization Server
    C->>O: Bearer T_orders
    O->>A: introspect(T_orders), client=orders-rs
    A-->>O: active=true, aud=orders-api, scope=orders:read
    O-->>C: Authorized Orders response
    C->>B: Reuse Bearer T_orders
    B->>A: introspect(T_orders), client=billing-rs
    A-->>B: active=false OR active=true with aud=orders-api
    Note over B: Billing must reject in either case
    B-->>C: Protected request denied
```

**RFC 7662 `active` có ngữ nghĩa chịu ảnh hưởng context**: AS có thể trả `active:false` cho RS không có quyền biết/dùng token. Một AS khác có thể trả `active:true` nhưng đưa `aud` để RS tự enforce. **Không được giả định** AS luôn trả một kiểu hành vi duy nhất, hay `active:true` tự có nghĩa token hợp lệ cho mọi RS.

### Các trường introspection cần hiểu

| Trường | Ý nghĩa | Lưu ý |
|---|---|---|
| `active` | Kết quả AS cho biết token active trong context | Field boolean bắt buộc trong phản hồi introspection thành công |
| `scope` | Space-separated scope values theo RFC | Tránh cast sai khi library normalize |
| `client_id` | Client được AS xác nhận | Không suy audience |
| `sub` | Subject | Không mặc định email/user của mọi grant |
| `aud` | Intended audience | Field tùy chọn theo RFC 7662; AS–RS cần hợp đồng |
| `iss` | Issuer | Field tùy chọn; nếu không có, trust anchor cần đến từ AS endpoint config |
| `exp` | Expiration timestamp | NumericDate epoch seconds trên wire |
| `nbf`, `iat` | Not-before/issued-at | Không thay `exp`/cache TTL |
| `cnf` / extensions | Sender binding hoặc metadata khác | Chỉ tin khi profile AS hỗ trợ và RS verify proof |

**Không tự tạo `active:true` từ response lỗi, `HTTP 200` với JSON sai schema hoặc cache đã hết hạn.**

## 8. Mẫu introspection của token Orders

Request từ **Orders Resource Server** đến AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-authentication>
Content-Type: application/x-www-form-urlencoded

token=<opaque-orders-token>
```

Response minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "web-bff",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

**Đánh giá tại Orders**:

- AS trust/credentials chính xác? Có.
- `active` là boolean true? Có.
- `aud` chứa `orders-api`? Có.
- Token chưa hết hạn và chưa bị revoke theo policy? AS/RS validation và cache SLO.
- `scope` chứa `orders:read`? Có.
- User có quyền với Order cụ thể trong tenant A? **Phải kiểm tiếp**, không thể suy từ scope.

**Đánh giá tại Billing**: `aud` không có `billing-api` nên từ chối, **ngay cả nếu** AS vì cấu hình nào đó trả `active:true`.

## 9. Thiết kế scope registry: chủ sở hữu và naming convention

Một hệ sinh thái có nhiều APIs nên có **scope registry** rõ:

| Scope | API owner | Nghĩa được cho phép | Không bao hàm |
|---|---|---|---|
| `orders:read` | Orders team | Đọc order được ACL cho phép | Hóa đơn/payment/card |
| `orders:write` | Orders team | Tạo/cập nhật order theo policy | Quản trị user |
| `billing:read` | Billing team | Đọc billing records theo ACL | Thực hiện charge |
| `billing:charge` | Payments team | Tạo yêu cầu charge theo contract | Hoàn tiền/admin |
| `inventory:read` | Inventory team | Đọc tồn kho được phép | Điều chỉnh tồn |
| `inventory:adjust` | Inventory team | Điều chỉnh tồn theo policy | Duyệt role của user |
| `admin:audit` | Security/Admin team | Đọc audit records được phép | Tạo quyền admin mới |

### Scope contract cần lưu

1. Tên scope chuẩn, phân biệt chữ hoa/thường, version/purpose.
2. API owner và intended audience.
3. Client types được phép request scope.
4. User consent/approval requirements nếu có.
5. Danh sách endpoint/action dùng scope, methods cụ thể.
6. Phân biệt scope coarse-grained và domain/tenant ACL.
7. Default scopes và khả năng cấp tập con.
8. Quy trình revoke/deprecate/migrate.
9. Audit, security review và test ownership.
10. Có thể dùng policy-as-code cho AS registration và RS authorization, nhưng không tự sinh broad grants.

**Namespace là quy ước đặt tên, không phải ranh giới mật mã**: boundary thực sự đòi AS issuance policy, audience binding và RS enforcement.

## 10. Chọn độ hạt scope: không quá rộng, không quá vụn

**Quá rộng**:

```text
api:all
orders:admin
system:write
```

Rủi ro: khi một token bị lộ, attacker có thể làm nhiều loại thao tác.

**Quá vụn**:

```text
orders:read:order-42:line-2:field-status
orders:read:order-43:line-5:field-price
...
```

Rủi ro: scope explosion, grant/consent khó quản lý và stale authorization khi ownership thay đổi.

### Phân tầng đề nghị

- **Scope**: loại thao tác trên một API/capability, ví dụ `orders:read`.
- **Audience**: API nhận token, ví dụ `orders-api`.
- **Role/entitlement**: quyền công việc trong tổ chức (nếu có) từ nguồn tin cậy.
- **Object ACL/ABAC**: bản ghi, tenant, owner, trạng thái order, phân loại dữ liệu.
- **Risk approval**: thao tác đặc biệt như payment charge/refund cần thêm kiểm soát.

Một API có ít endpoint có thể dùng `orders:read` + `orders:write`. Một Payments API nên phân biệt `billing:read`, `billing:charge`, `billing:refund` vì rủi ro khác nhau. Thiết kế từ **threat model và nghiệp vụ**, không chọn số lượng scope vì trend.

## 11. Default scopes và nguyên tắc least privilege

Nếu authorization request không nêu scope, AS có thể cấp **default scope** theo chính sách AS. Điều này không có nghĩa default phải là toàn bộ scopes của client.

### Cấu hình xấu

```yaml
# PSEUDOCODE policy anti-pattern
client: web-bff
allowed-scopes: [orders:read, orders:write, billing:charge]
default-scopes: [orders:read, orders:write, billing:charge]
```

Frontend chỉ định đọc Orders cũng vô tình có token với Billing charge nếu AS cấp rộng theo default.

### Cấu hình chặt hơn

```yaml
# PSEUDOCODE AS policy, không phải YAML schema chuẩn của Spring.
clients:
  web-bff:
    allowed-audiences: [orders-api, billing-api]
    allowed-scopes:
      orders-api: [orders:read, orders:write]
      billing-api: [billing:read]
    default-scope-per-audience:
      orders-api: [orders:read]
      billing-api: [billing:read]
```

**Đây chỉ là ví dụ policy ngữ nghĩa**, mỗi AS có schema/feature khác nhau. Client request một scope **không đảm bảo** AS cấp nó; RS phải kiểm scope **được cấp thực tế**, không dựa vào scope client đã yêu cầu.

## 12. Phân quyền của AS không thay kiểm soát của RS

Khi client yêu cầu:

```text
scope=orders:read billing:charge
resource=orders-api
```

AS nên xác định scope nào có ý nghĩa và được phép với audience Orders. Có thể:

- Từ chối yêu cầu không hợp lệ.
- Cấp tập con theo chính sách.
- Cấp token audience Orders với `orders:read` nhưng không cấp `billing:charge`.
- Trả lỗi theo chuẩn/profile nếu request không phù hợp.

**Không có một quy tắc chung rằng mọi AS bắt buộc tự lọc scope theo prefix**, vì prefix là naming contract riêng. Do đó RS phải luôn validate **audience AND required scope**.

### Ví dụ authorization decision

```text
AS:
  authenticated client web-bff
  user approved Orders read
  resource request orders-api
  issues token T with aud=orders-api, scope=orders:read

Orders RS:
  verifies T via introspection
  checks aud, scope, issuer/tenant
  grants Orders read only if domain ACL permits

Billing RS:
  rejects T because aud!=billing-api
```

## 13. RFC 8707 Resource Indicators: yêu cầu token dành đúng API

**RFC 8707** định nghĩa tham số **`resource`** để client có thể chỉ định resource server mục tiêu, thường dùng tại authorization endpoint và token endpoint theo profile/hỗ trợ của AS.

Ví dụ **minh họa** authorization request (URL đã giản lược, không chứa secrets):

```http
GET /oauth2/authorize?response_type=code&client_id=web-bff&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders&redirect_uri=https%3A%2F%2Fclient.example.com%2Fcb&state=<random-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

**Lưu ý:** Request này biểu diễn một **authorization-code + PKCE** workflow, với state/challenge placeholders; code exchange/redirect validation bắt buộc theo OAuth security BCP. `resource` chỉ có ý nghĩa nếu AS hỗ trợ và hợp đồng audience mapping rõ.

Tại token endpoint, AS có thể chấp nhận `resource` tương ứng khi đổi authorization code hoặc theo grant được hỗ trợ. **Không giả định cứ thêm `resource` là AS tự enforce audience**, hay client có thể tùy ý xin mọi resource. AS phải áp client registration/grant/consent policy.

### Resource identifier và audience value không luôn cùng chuỗi

`resource=https://api.example.com/orders` có thể được AS map sang `aud=["orders-api"]` theo contract. Nếu RS so đúng URI mà AS trả identifier khác, cần thống nhất mapping. Không viết:

```java
// RỦI RO: bỏ aud check vì "URL không giống literal".
return principal;
```

Hãy dùng audience verifier với tập identifiers được phép **đã cấu hình tin cậy**.

## 14. Authorization code grant: một client, hai scopes có thể cần hai access tokens

Một BFF cần đọc Orders rồi đọc Billing cho cùng user. Thiết kế thường an toàn hơn:

```mermaid
flowchart LR
    U["User + BFF client"] --> AS["Trusted AS"]
    AS --> O["T_orders: aud orders-api, scope orders:read"]
    AS --> B["T_billing: aud billing-api, scope billing:read"]
    O --> ORS["Orders Resource Server"]
    B --> BRS["Billing Resource Server"]
    O -. "Must NOT reuse T_orders" .-> BRS
```

AS có thể cho phép lấy token cho từng resource qua authorization code/refresh/token exchange theo profile. **Không phải mọi OAuth deployment mặc định hỗ trợ nhiều access tokens cho một grant**, nên cần thiết kế explicit AS/client workflow.

### Khi dùng chung access token đa audience

Có thể hợp lý trong hệ thống tightly coupled được review. Cần xem:

- Client và AS có chính sách phát token đa audience rõ không?
- Scope của từng API có được giới hạn không?
- Nếu một RS/edge log làm lộ token, attacker có thể sang RS còn lại không?
- Token revocation có ảnh hưởng toàn bộ APIs cùng lúc không?
- Introspection cache và RS validation có cùng semantics không?
- Có sender-constrained token (mTLS/DPoP) để hạn chế replay không?

**Mặc định ưu tiên audience hẹp** để giảm blast radius và ranh giới trách nhiệm rõ.

## 15. Client credentials grant: scope riêng cho workload và API

Khi service **Settlement Worker** cần Billing API, nó có thể xin token theo **client credentials** nếu AS cấp quyền cho client ấy:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <settlement-worker-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Acharge&resource=https%3A%2F%2Fapi.example.com%2Fbilling
```

Response minh họa:

```json
{
  "access_token": "<opaque-token-for-billing>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "billing:charge"
}
```

Resource Server **không dựa vào response token endpoint mà client tự kể lại**. Nó phải **introspect raw token** hoặc xác minh qua trusted AS cache/policy, nhận audience, scope và client identity. `expires_in` là thời lượng token endpoint công bố cho client; khi cache introspection, RS dùng `exp`/AS contract và thời gian còn lại theo policy của RS.

### Cấp scope theo client

AS có thể định nghĩa:

```yaml
# PSEUDOCODE AS registration policy.
clients:
  settlement-worker:
    grant-types: [client_credentials]
    audiences: [billing-api]
    scopes: [billing:charge, billing:read]
  inventory-worker:
    grant-types: [client_credentials]
    audiences: [inventory-api]
    scopes: [inventory:read, inventory:adjust]
```

**Không cho inventory-worker tự xin `billing:charge`** chỉ vì nó biết tên scope. AS phải xác minh client registration, grant, allowed resources và scopes. RS vẫn xác minh những quyền đã được cấp.

### Machine token và user identity

`client_credentials` thường không mang end-user `sub` theo nghĩa delegated user. Billing cần nhận diện workload bằng `client_id` hoặc subject theo AS profile, kiểm **client allowlist**, business tenant/account contract, idempotency và giao dịch. Scope `billing:charge` **không tự là quyền trừ tiền của mọi tài khoản**.

## 16. Service-to-service: Orders cần gọi Billing thì dùng token nào?

Một flow phổ biến:

```mermaid
sequenceDiagram
    autonumber
    participant U as User / BFF
    participant O as Orders API
    participant A as Authorization Server
    participant B as Billing API
    U->>O: Bearer T_orders (aud=orders-api)
    O->>A: Acquire Billing-scoped token (client credentials or token exchange)
    A-->>O: T_billing (aud=billing-api, scope=billing:read)
    O->>B: Bearer T_billing
    B->>A: Introspect T_billing as billing-rs
    A-->>B: active=true, aud=billing-api, scope=billing:read
    B->>B: Check Billing ACL and caller delegation
    B-->>O: Billing response
```

**Không làm:**

```java
// RỦI RO: chuyển tiếp token dành cho Orders sang API Billing.
String incomingToken = request.getHeader("Authorization");
billingClient.getInvoice(incomingToken);
```

### Hai ngữ cảnh có ý nghĩa khác nhau

**Service identity:** Orders backend gọi Billing với quyền của chính service, xin token `billing:read` qua client credentials nếu AS và business policy cho phép. Billing cần biết request là Orders service và giới hạn những invoices service được xem.

**Delegated user identity:** Orders muốn gọi Billing **thay mặt user**. Cần token exchange/delegation profile đã được AS hỗ trợ, audience Billing, scopes phù hợp và kiểm caller/subject/tenant, không tự gắn header `X-On-Behalf-Of: user-123` để tạo authority.

**Bảo mật không được giảm** khi chuyển từ HTTP ingress sang internal network. Internal request vẫn là một request tới một resource khác.

## 17. OAuth 2.0 Token Exchange (RFC 8693) và scope đích

**RFC 8693** định nghĩa OAuth 2.0 Token Exchange. Một hệ thống có thể dùng token hiện tại (subject token) để yêu cầu AS cấp token mới cho Billing theo một policy delegation cụ thể.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<incoming-orders-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.com%2Fbilling&scope=billing%3Aread
```

Đây là **request minh họa**: AS phải hỗ trợ grant, resource indicators, client authentication và delegation policy. Client **không có quyền** nhận Billing token chỉ vì nó sở hữu Orders token.

### Chính sách AS cần kiểm

1. Subject token có active và từ issuer/trust context được phép không?
2. Client `orders-service` có được phép token exchange không?
3. Token được trao đổi có thể đại diện user hay chỉ workload?
4. Được chuyển sang Billing audience không?
5. Có được xin `billing:read` khi subject token chỉ có `orders:read` không?
6. Có cần consent/actor information hoặc approval bổ sung không?
7. Tenant nào được phép gọi Billing?
8. Token mới sống bao lâu, revocation có liên kết với subject token không?
9. Billing introspection có trả đủ actor/delegation context đáng tin không?
10. Có audit chain của giao dịch liên dịch vụ không?

**Scope mới không mặc nhiên là tập con theo tên chuỗi** của scope cũ; AS phải có **policy chuyển quyền** rõ. Không diễn giải token exchange như cách “nâng scope bằng cách đổi tên”.

## 18. Một token nhiều audiences: rủi ro lateral movement

Giả sử AS cấp:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders:read billing:read",
  "sub": "user-123",
  "exp": 1924992000
}
```

Các RS có thể cùng chấp nhận token trong giới hạn scopes riêng. Điều này **có thể là thiết kế được chấp thuận**, nhưng đòi hỏi:

- Client thực sự cần dùng cùng credential cho cả hai APIs?
- Token bị leak ở một RS có thể được replay ở RS kia?
- Cùng TTL/revocation behavior có hợp lý cho cả hai domains?
- Có thể thay bằng hai audience-specific tokens mà overhead vẫn chấp nhận được?
- Token có sender constraint không?
- Domain-specific scopes có thực sự được enforce mỗi nơi không?
- Cache không dùng entry đã validate tại Orders để “vouch” cho Billing mà bỏ policy khác?

### Scope không thể bù blast radius audience

Dù mỗi API đòi scope riêng, một access token có cả hai scope vẫn có **quyền trên hai APIs**. Khi token bị lộ, rủi ro có thể tăng đáng kể. **Least privilege là phối hợp của scope hẹp + audience hẹp + thời hạn ngắn + sender binding + domain ACL**, không chỉ một yếu tố.

## 19. Tên scope bị trùng giữa các hệ thống

Giả sử cả Orders và Billing trước đây đều dùng scope tên `read`. Một token:

```json
{"active":true,"scope":"read","aud":["orders-api","billing-api"]}
```

Khi mỗi API dùng `hasAuthority("SCOPE_read")`, token có thể truy cập cả hai nơi nếu audience cũng phù hợp, dù người cấp quyền chỉ muốn “đọc Orders”.

### Tách namespace

```text
orders:read
billing:read
inventory:read
```

Nhưng không chỉ đổi tên trong RS! AS registration, consent screens, default grants, clients, token exchange, tests và policy docs **phải thay đồng bộ**.

### Migration có kiểm soát

- Định nghĩa scope mới và ownership.
- Audit các clients hiện xin `read`.
- Chuyển AS phát `orders:read` cho Orders và `billing:read` cho Billing.
- Chuyển RS policies, đưa integration tests cho token mới/cũ.
- Trong transition có thể tạm hỗ trợ scope cũ **chỉ khi audience và client restrictions cực chặt**; xác định deadline để bỏ.
- Không giữ `read OR orders:read` vĩnh viễn ở mọi APIs.
- Ghi metrics deprecation theo client category, không log raw token.

**Một alias scope cũ quá rộng có thể vô hiệu hóa toàn bộ mục tiêu phân quyền riêng theo API.**

## 20. Từ scope được cấp đến `GrantedAuthority` trong Spring Security

Spring Security Resource Server cho opaque token thường nhận kết quả từ `OpaqueTokenIntrospector` rồi map các scope thành `GrantedAuthority` với prefix **`SCOPE_`**.

Ví dụ AS trả:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "aud": ["orders-api"]
}
```

Authentication có thể chứa:

```text
SCOPE_orders:read
SCOPE_orders:write
[other framework/version-specific authorities]
```

Trong Spring Security bản mới có thể có **factor authority** như `FACTOR_BEARER`; đừng giả định collection authorities chỉ có đúng hai phần tử.

### Điều rất quan trọng

`hasAuthority("SCOPE_orders:read")` kiểm **chuỗi authority do converter cấp**. Nó **không tự kiểm** issuer/audience/expiration/tenant, trừ khi những kiểm tra đó đã được thực hiện ở introspector/validator/filter.

```java
// Chỉ có scope rule, chưa phải toàn bộ token validation:
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

**Đừng dùng `hasRole("orders:read")`** khi bạn muốn kiểm default scope authority: `hasRole` mặc định kiểm prefix `ROLE_`, khác `SCOPE_`.

## 21. Orders Resource Server: Spring Boot + opaque introspection

Một service Orders triển khai **riêng**, có AS credentials riêng được cấp cho **orders-rs**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_INTROSPECTION_SECRET}

security:
  resource:
    expected-audience: orders-api
```

Resource Server route rules:

```java
import static org.springframework.http.HttpMethod.*;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain security(
        HttpSecurity http,
        OpaqueTokenIntrospector ordersAudienceIntrospector
    ) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(ordersAudienceIntrospector)
                )
            )
            .build();
    }
}
```

**Các imports và bean cụ thể của introspector được triển khai ở mục tiếp theo.** Đây là ví dụ security skeleton; production phải quyết định CSRF/CORS/session/Actuator và các HTTP methods khác. Đừng thêm `.anyRequest().authenticated()` nếu mọi endpoint đều có quyền cụ thể hoặc fallback deny hợp lý.

## 22. Billing Resource Server: cấu hình cùng AS nhưng quyền khác

Billing API có **RS client credential** riêng nếu AS supports distinct introspection clients:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: billing-rs
          client-secret: ${BILLING_INTROSPECTION_SECRET}

security:
  resource:
    expected-audience: billing-api
```

Rules:

```java
@Bean
SecurityFilterChain billingSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector billingAudienceIntrospector
) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/invoices/**")
                .hasAuthority("SCOPE_billing:read")
            .requestMatchers(POST, "/api/charges/**")
                .hasAuthority("SCOPE_billing:charge")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(billingAudienceIntrospector)
            )
        )
        .build();
}
```

**Chú ý:** Đây là **một ứng dụng Billing riêng**, không phải một bean thứ hai có thể copy vào cùng Spring Boot app Orders mà không thiết kế chain matching/bean qualification. Nếu hai APIs ở chung deployment, cần `securityMatcher` và `@Order` đúng, xem mục 26.

### Tại sao tách client introspection?

- AS có thể hạn chế RS nào được introspect token nào.
- Credential lộ ở Orders không nên truy vấn token/metadata của Billing.
- Dễ revoke/rotate từng RS credential, audit/tracing theo API.
- AS có thể trả `active:false` khi RS không có quyền.
- Caching cần phân vùng theo **RS client identity** để tránh dùng kết quả từ RS khác.

**Không phải mọi AS bắt buộc cho mỗi RS một client ID**, nhưng cần identity/trust boundary rõ ràng tương đương.

## 23. `OpaqueTokenIntrospector` wrapper kiểm audience có kiểm soát

`Default` introspection pipeline tập trung vào `active` và chuyển metadata/scope thành principal. Để enforce **audience riêng từng API**, một pattern là bọc delegate `OpaqueTokenIntrospector`.

```java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceBoundIntrospector(
        OpaqueTokenIntrospector delegate,
        String requiredAudience
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        if (requiredAudience == null || requiredAudience.isBlank()) {
            throw new IllegalArgumentException("Audience is required");
        }
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token); // Only trusted AS validation.

        Object rawAud = principal.getAttribute("aud");
        boolean matched =
            (rawAud instanceof String audience
                && requiredAudience.equals(audience))
            || (rawAud instanceof Collection<?> audiences
                && audiences.stream().anyMatch(
                    requiredAudience::equals));

        if (!matched) {
            throw new BadOpaqueTokenException(
                "Access token not intended for this resource");
        }

        return principal;
    }
}
```

### Ý nghĩa chính xác

- Nếu AS trả `aud` là String hoặc Collection, so khớp **chính xác** intended API identifier.
- `aud` sai hoặc vắng khi contract yêu cầu → từ chối.
- Delegate phải xác minh AS response, `active`, issuer/trust anchor và metadata khác trước khi wrapper trả principal.
- Exception không được chuyển thành “tạo principal default”.
- Wrapper **không tự kiểm scope hay domain ACL**; đó là lớp authorization riêng.
- Collection `aud` không được phép chứa giá trị không hợp lệ rồi bỏ qua validation; contract AS nên định nghĩa allowed cardinality/naming.
- Nếu AS không trả `aud` theo profile, **không xóa wrapper để bypass**. Phải đổi contract: AS audience-aware introspection hoặc resource binding đảm bảo khác có thể kiểm chứng.

### Ranh giới không làm giả

**Không được lấy `requiredAudience` từ request header `X-Audience` do caller tự gửi.** Nó phải là cấu hình server tin cậy cho từng RS. Không tự chọn một RS khác vì token không khớp.

## 24. Wiring một introspector audience-bound theo application

Ví dụ Orders:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration(proxyBeanMethods = false)
public class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersAudienceIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${security.resource.expected-audience}")
        String audience
    ) {
        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceBoundIntrospector(remote, audience);
    }
}
```

API builder trong ví dụ thuộc các bản Spring Security hỗ trợ `withIntrospectionUri(...).clientId(...).clientSecret(...).build()`. Trên version khác, có thể dùng `SpringOpaqueTokenIntrospector(String, RestOperations)` hoặc `RestClientOpaqueTokenIntrospector` phù hợp, **nhưng luôn test bean wiring**.

### Hạn chế quan trọng

1. Mã chỉ kiểm audience; production còn phải xem `iss`/AS trust domain, `exp`/`nbf`, tenant/client policies và sender constraint.
2. Nếu `aud` trong AS response là dạng phức tạp khác String/Collection, phải normalize **theo hợp đồng có kiểm kiểu**, không chấp nhận mọi `toString()`.
3. HTTP client phải có HTTPS trust, timeout, AS credential và response validation chính xác.
4. `@Bean` loại này có thể làm Boot auto-config back off; xác minh Spring Security chain sử dụng **đúng bean**.
5. Không để `clientSecret` hiển thị trong logging/config dump.
6. Nếu có nhiều AS issuers, dùng routing/trust selection **từ nguồn được xác minh**, không cố introspect token ở mọi AS.
7. Scope filtering/authorization nhất quán với AS; `SCOPE_orders:read` không thay audience check.

## 25. Nhiều SecurityFilterChain trong cùng deployment

Đôi khi Orders và Billing cùng nằm trong một Spring Boot deployment nhưng vẫn có **hai nhóm endpoints/resource policies**. Khi đó cần dùng matcher và order tường minh:

```java
@Bean
@Order(1)
SecurityFilterChain ordersChain(
    HttpSecurity http,
    @Qualifier("ordersAudienceIntrospector")
    OpaqueTokenIntrospector orders
) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque -> opaque.introspector(orders))
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain billingChain(
    HttpSecurity http,
    @Qualifier("billingAudienceIntrospector")
    OpaqueTokenIntrospector billing
) throws Exception {
    return http
        .securityMatcher("/api/billing/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(GET, "/api/billing/invoices/**")
                .hasAuthority("SCOPE_billing:read")
            .requestMatchers(POST, "/api/billing/charges/**")
                .hasAuthority("SCOPE_billing:charge")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque -> opaque.introspector(billing))
        )
        .build();
}

@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().denyAll())
        .build();
}
```

**Ví dụ yêu cầu imports `GET/POST` static, `@Order`, `@Qualifier` và hai introspector beans thực sự có tên tương ứng.** Spring chọn **SecurityFilterChain đầu tiên match** request; không tự “cộng quyền” hoặc tự chạy lần lượt hai chains. Một fallback deny giúp không bỏ lọt paths ngoài chủ đích.

### Cảnh báo cùng một app

- `@Order` và `securityMatcher` phải test đủ methods, path normalization, gateway rewrites và actuator routes.
- `/api/billing/**` chain không được vô tình dùng Orders introspector.
- Đừng tạo catch-all `permitAll()` trước protected chains.
- Default form login/Basic/session mechanisms có thể làm API nhận caller không Bearer nếu được bật.
- Nếu users dùng browser cookies/BFF, CORS/CSRF cần policy cụ thể, không tự disable để sửa 403.
- Một request thiếu Bearer thường không gọi AS; protected route bị từ chối, không tự là token inactive.

## 26. Method security và domain ACL theo từng API

HTTP scope rules chỉ là coarse-grained. Nếu Orders service có một method:

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(
    CurrentCallerContext caller, String orderId
) {
    return ordersRepository.findAuthorized(
        caller.issuer(),
        caller.subject(),
        caller.tenantId(),
        orderId
    );
}
```

`CurrentCallerContext`, `OrderDto` và `ordersRepository` là domain types giả định. `findAuthorized` phải kiểm tenant membership/ownership/ACL bằng query an toàn, không chỉ lọc chuỗi từ request.

### Yêu cầu

- Bật `@EnableMethodSecurity` trên Spring configuration khi dùng `@PreAuthorize`.
- Đảm bảo gọi qua Spring proxy/interceptor; **self-invocation** có thể bỏ qua advice.
- `authentication` từ `OpaqueTokenIntrospector` đã được AS/issuer/audience validate.
- Phân biệt service/workload tokens với user tokens.
- Không tự gán `ROLE_ADMIN` từ `scope=admin` trừ policy mapping được kiểm chứng.
- Request `GET /api/orders/42` của tenant A không được thấy Order tenant B dù `SCOPE_orders:read`.
- Một Billing service có thể áp billing-specific ACL và fraud/idempotency controls ngoài scope.

**Đừng đưa toàn bộ `OAuth2AuthenticatedPrincipal`/raw Bearer vào domain database layer** nếu chỉ cần verified caller context với identifier/scope đã giới hạn.

## 27. Scope riêng từng API và tenant/organization boundaries

Ví dụ:

```text
Token:
  aud = orders-api
  scope = orders:read
  tenant_id = tenant-a
  sub = user-123

Order #42:
  tenant_id = tenant-b
  owner = user-999
```

AS có thể xác nhận token dành cho Orders và có `orders:read`; vẫn phải **DENY** Order #42.

| Nguồn kiểm tra | Thành phần thường thực thi |
|---|---|
| AS issuer trust | Opaque introspector / authentication adapter |
| Intended audience | Resource-bound introspector / token policy |
| Scope authorization | Spring HTTP/method authorization |
| Tenant membership | IAM/domain authorization service |
| Object-level ACL/ownership | Domain service + data access query |
| Risk/fraud/idempotency | Business transaction controls |

**Không lấy `X-Tenant` tự khai để mở rộng quyền**. Nếu API cho phép chọn active tenant qua request, nó phải kiểm người dùng/workload thuộc tenant ấy theo nguồn tin cậy.

## 28. Error handling: token sai API, thiếu scope hay AS down?

| Điều kiện | Bằng chứng RS có | Kết quả thường dùng |
|---|---|---|
| Không có Bearer tại protected API | Không credential | 401 + `WWW-Authenticate: Bearer` |
| Bearer không active theo AS | AS xác nhận `active:false` | 401 `invalid_token` |
| Token active nhưng `aud` không có API hiện tại | Resource validation thất bại | 401 hoặc token-not-acceptable theo contract; **deny** |
| Token active, audience đúng, thiếu scope | Authenticated nhưng thiếu authority | 403 `insufficient_scope` khi áp dụng |
| Scope đúng nhưng Order khác tenant | Domain authorization deny | 403 hoặc 404 theo anti-enumeration policy |
| AS introspection timeout | Không biết token state | Fail closed; có thể 503 theo custom mapping |
| RS introspection client credential sai | Không xác minh được token | Dependency/configuration failure, không suy end-user token expired |
| Token đã hết `exp` | Trusted expiration bound | Không tạo authenticated principal |

**HTTP status phụ thuộc handlers/config và version**; bảng trên là mô hình ngữ nghĩa cho Bearer resource API, không khẳng định mọi Spring app mặc định trả đúng mã đó.

### `WWW-Authenticate`

Ví dụ thiếu credential:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

Ví dụ token active nhưng không có scope cần thiết:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
```

`scope` trong challenge chỉ nên công bố nếu policy cho phép; tránh tiết lộ chi tiết nội bộ, quyền admin chưa cần thiết hoặc data của tenant khác. Không báo `expired` khi thực chất token sai audience hoặc AS timeout.

## 29. Introspection cache phải tách ranh giới API

Một shared cache nguy hiểm nếu chỉ lưu `HMAC(token) → active:true` rồi cho tất cả các RS dùng chung. AS có thể trả trạng thái **phụ thuộc danh tính Resource Server gọi introspection**: Orders được nhận `active:true` cho token Orders, trong khi Billing phải từ chối.

### Key theo trust context

```text
cache_key = (
    trusted_AS_id,
    RS_introspection_client_id,
    expected_audience,
    policy_version,
    HMAC_SHA256(secret, raw_token)
)
```

Không nhất thiết dùng đầy đủ mọi trường trong một triển khai; **phải có đủ ngữ cảnh để tránh reuse kết quả xác thực khác resource**. Token fingerprint HMAC không thay điều kiện phân vùng; nếu HMAC key bị rotate thì cache cũ phải được xử lý rõ.

### Điều kiện cache hit

- Positive entry từng được AS và RS policy **xác minh**.
- AS trust/issuer, intended audience và RS identity phù hợp.
- `exp` và cache deadline chưa qua; TTL không vượt `exp` khi response có trường ấy.
- Policy version/tenant context còn hợp lệ.
- Scope authorization vẫn chạy theo endpoint.
- Domain ACL, mTLS/DPoP sender proof kiểm **trên request hiện tại**.
- Entry không có nguồn gốc từ timeout hoặc JSON malformed.

**Không cache toàn bộ `SecurityContext` và dùng lại giữa requests/users.** Cache introspection metadata đã xác minh không có nghĩa được tái sử dụng một authentication/authority context từ HTTP request khác.

## 30. TTL và revocation khác nhau theo API

Bài toán:

```text
t=00 Billing caches token T: active=true, aud=billing-api,
     scope=billing:charge, positive TTL=30s
t=05 Security admin revokes T
t=12 Cache can still show active=true
t=30 Cache expires
t=31 AS says active=false; Billing denies
```

Nếu Billing yêu cầu **revoke trong tối đa 5 giây**, TTL 30 giây không đáp ứng dù token `exp` còn 10 phút. Cần chọn TTL ngắn hơn, hoặc event-driven invalidation đáng tin, hoặc online recheck ở giao dịch nhạy cảm.

| Resource | Thay đổi quyền điển hình | Cần đo |
|---|---|---|
| Orders read | User mất quyền đọc Order | ACL freshness / revoke lag |
| Inventory adjust | Khóa workload điều chỉnh kho | Client revoke propagation |
| Billing charge | Fraud signal revoke token | Enforcement lag cực ngắn theo risk policy |
| Admin user management | Role privilege bị gỡ | Fresh role/revocation policy |

**Không có TTL mặc định thích hợp mọi API**. Ngoài cache TTL, phải xét AS replication, multi-region, in-flight introspection và invalidation race. `active:true` của AS lúc bắt đầu request không biến quyền thành bất biến suốt một job nhiều giờ.

## 31. AS outage không cho phép đổi API hoặc cấp scope giả

Một request có token Orders đi vào Billing; Billing hỏi AS nhưng AS timeout. **Trạng thái là unknown**: không có bằng chứng token hợp lệ cho Billing. Không được:

```java
// ANTI-PATTERN:
catch (Exception ex) {
    return authenticatedPrincipalWith("SCOPE_billing:charge");
}
```

Cũng không được thử token lần lượt qua một loạt AS khác để tìm AS trả active=true. **Opaque token không thể tự phân biệt issuer một cách đáng tin**; routing nhiều AS phải dựa vào trust/config có thẩm quyền, không vào token prefix hoặc header client tự khai.

### Fail-closed resilience

- Connect/read/overall timeout hữu hạn.
- Retry có budget và backoff khi phù hợp.
- Circuit breaker và bulkhead theo AS dependency.
- Cached verified entry **còn TTL** có thể được dùng nếu policy cho phép.
- Stale entry đã hết TTL không được tự gia hạn khi AS down.
- Lỗi `active:false` không được coi AS outage để kích hoạt retry storm.
- RS credential `401` từ AS không mặc nhiên có nghĩa user token hết hạn.
- HTTP dependency status (chẳng hạn 503 được custom map) phải phân biệt với invalid-token 401.

**Không nới `anyRequest().permitAll()` hay tạo default `SCOPE_...` trong sự cố AS.**

## 32. Threat model: token bị tái sử dụng giữa các APIs

| Mối đe dọa | Đường khai thác | Phòng vệ |
|---|---|---|
| Cross-API replay | T_orders được Billing chấp nhận | Verify `aud` ở Billing |
| Scope collision | `read` ở Orders và Billing cùng được hiểu | Namespaced scopes, AS policy |
| Token đa audience quá rộng | Token leak ở Orders gọi Billing được | Narrow audience, constrained sender |
| Broad default scope | Web client vô tình có `billing:charge` | Least privilege issuance |
| Wrong introspector bean | Billing chain dùng Orders AS credential | Explicit bean qualification + tests |
| Cache confusion | Billing dùng verified cache entry Orders | AS/RS/audience/policy cache partition |
| Forged identity headers | Client set `X-Audience` hoặc `X-Role` | Strip/verify at trusted gateway |
| Client credentials abuse | Inventory worker xin Billing charge | AS client registration allowlist |
| Token exchange privilege gain | Orders đổi token sang Billing admin | AS delegation rules |
| Tenant IDOR | Scope read nhưng truy cập tenant khác | Object ACL |
| Revocation lag | Cached active token vẫn được chấp nhận | TTL/invalidation SLO |
| Fail-open outage | AS timeout sinh principal giả | Fail closed |
| Credential logging | Raw Bearer có trong traces | Redaction, retention controls |
| Session mode bypass | Bearer-only API vô tình nhận Basic/session | Separate chain/auth scheme tests |

Một policy đúng cần trả lời **ai cấp token, cho client nào, dùng tại API nào, thao tác gì, trên đối tượng nào, tới thời điểm nào**.

## 33. Gateway: forward token hay xác thực thay backend?

Một gateway có hai mô hình khác nhau:

**Mô hình A — Forward Bearer:**

```text
Client -- T_orders --> Gateway -- T_orders --> Orders RS
Orders RS -> AS introspection -> aud=orders-api, scope=orders:read
```

Orders RS phải tự verify token. Gateway chỉ được forward đúng upstream, không log Authorization, không chuyển token Orders sang Billing.

**Mô hình B — Authenticate at gateway:**

```text
Client -- T_orders --> Gateway
Gateway introspects T_orders, validates AS/audience/scope
Gateway -- trusted identity assertion --> Orders backend
Orders backend verifies gateway trust + audience + domain ACL
```

Nếu backend không còn introspect, phải có **pre-authentication trust contract**: gateway strips untrusted headers, kết nối được xác thực/mTLS, asserted principal/authorities được ký hoặc bind theo thiết kế, có deadline/audience và audit. **Không tin header `X-User-Id`/`X-Scope` do browser tự gửi.**

### Không trộn mô hình

Nếu gateway tiêu thụ Bearer header nhưng downstream RS vẫn mong raw token, request sẽ 401 vì thiếu credential. **Sửa forwarding/trust contract**, không disable RS security.

## 34. Sender-constrained tokens không thay scope hay audience

Với RFC 8705 mTLS hoặc RFC 9449 DPoP, token có thể gắn với một key/certificate (ví dụ `cnf`). Điều này giúp giảm khả năng replay của token bị sao chép, nhưng:

- Token vẫn cần đúng `aud`.
- Endpoint vẫn phải kiểm `SCOPE_orders:read` hay `SCOPE_billing:charge`.
- Domain ACL/tenant membership vẫn bắt buộc.
- Sender proof phải được kiểm **trên từng HTTP request**, kể cả cache hit.
- Header `X-Client-Cert` hoặc `DPoP` không tự được tin nếu gateway/RS chưa xác minh.
- JWT vs opaque token validation khác nhau; không tự decode opaque string như JWT để tìm proof.
- Token exchange sang resource mới phải có AS authorization, không chỉ ký DPoP proof mới.

**Bốn việc khác nhau:** caller owns key, token intended for API, token permits action, actor authorized for object.

## 35. Browser/BFF, CORS và CSRF không cấp OAuth scope

Browser có thể gọi nhiều APIs trực tiếp hoặc gọi một BFF:

- **SPA gọi API trực tiếp**: phải dùng access token đúng audience của từng API theo AS/SDK contract.
- **BFF**: browser giữ session cookie; BFF giữ token Orders/Billing server-side và gọi mỗi RS bằng credential phù hợp.
- **Gateway-session**: identity assertions cần trust contract, còn cookie mutations cần CSRF threat model.

CORS preflight `OPTIONS` thường không có Bearer. CORS allowance chỉ cho phép browser gửi request; **không cấp `billing:charge`**. Không tắt CSRF trên cookie-backed BFF chỉ để tránh 403 của POST. Không đưa access token vào query URL, analytics logs hay browser storage trái policy.

## 36. Scope versioning và migration

API version mới **không nhất thiết** cần scope mới nếu permission semantics không đổi:

```text
GET /v1/orders/{id} -> orders:read
GET /v2/orders/{id} -> orders:read
POST /v2/orders/{id}/cancel -> orders:cancel
```

Scope `orders:cancel` mới có ý nghĩa nghiệp vụ khác `orders:write`. Billing có thể cần `billing:refund` riêng với `billing:charge`.

### Quy trình migration

1. Kiểm kê AS client registrations, grants và legacy scopes.
2. Thiết kế scope mới với API owner, audience và action semantics.
3. Đăng ký scope/consent policy ở AS trước khi yêu cầu clients dùng.
4. Update RS authorize rules/validator; test thiếu quyền.
5. Phát hành client SDK/config và cấp token mới đúng audience.
6. Nếu có legacy aliases, giới hạn client/audience và **sunset date**.
7. Đo usage của scope cũ mà không ghi raw token.
8. Loại broad legacy scope khỏi default grants.
9. Test downstream token exchange và domain ACL.
10. Kiểm tra các API khác không vô tình bị ảnh hưởng bởi scope mới.

**Không giữ `read OR orders:read` vĩnh viễn trên mọi RS**, vì điều đó có thể vô hiệu hóa mục tiêu phân tách.

## 37. Wildcard scopes và vai trò nội bộ

Một số AS hỗ trợ scope như `orders:*`, nhưng đây **không phải wildcard semantics chuẩn áp dụng tự động bởi OAuth hay Spring Security**.

```java
.hasAuthority("SCOPE_orders:read")
```

thường kiểm **exact authority**, không tự coi `SCOPE_orders:*` bao hàm nó. Nếu hệ thống tự mở rộng wildcard, phải làm trong một mapper/policy đáng tin, kiểm client/audience và audit các quyền phát sinh.

### Role khác scope

- `ROLE_ADMIN` có thể là role của người dùng trong hệ thống.
- `SCOPE_orders:read` là một quyền của **access token**.
- `aud=orders-api` xác định token dành cho Orders.
- Role admin **không tự cấp** Billing charge cho một token chỉ dành cho Orders.

**Quyền thực tế phải là phép giao các điều kiện**, không phải hợp của mọi quyền user từng có.

## 38. Observability và audit theo Resource Server

Metrics nên phân loại:

| Metric | Mục đích |
|---|---|
| `oauth_introspection_requests_total` theo RS/AS | Tải remote call |
| `oauth_introspection_inactive_total` | Verified inactive, không gộp network error |
| `oauth_wrong_audience_total` | Token dùng sai API |
| `oauth_insufficient_scope_total` | Authenticated nhưng thiếu scope |
| `oauth_domain_acl_denied_total` | Tenant/object-level denial |
| `oauth_introspection_timeout_total` | AS không xác minh được |
| `oauth_cache_hit_total` theo RS/context | Hiệu quả cache |
| `oauth_revocation_enforcement_delay_seconds` | Tốc độ từ chối token revoked |
| `oauth_token_exchange_denied_total` | AS từ chối mở rộng quyền |
| `oauth_legacy_scope_use_total` | Tiến độ migration |

**Không** tag theo raw access token, email, subject ID, secret hoặc full request URI có query. Dùng **route template, logical AS/RS ID, audience alias, scope category** dưới kiểm soát cardinality và privacy.

Event minh họa:

```json
{
  "event": "oauth.resource_access.denied",
  "resource_server": "billing-api",
  "as_id": "auth-main",
  "reason": "wrong_audience",
  "expected_audience": "billing-api",
  "request_id": "req-817a",
  "token_logged": false
}
```

AS timeout/unknown phải có event khác `wrong_audience`. Không in introspection response đầy đủ để điều tra vì có thể lộ `sub`, tenant, scope và metadata nhạy cảm.

## 39. Kiểm thử ma trận token × API × scope

Một hệ thống hai APIs có thể bắt đầu với ma trận:

| Token fixture | Orders `GET /orders` | Orders `POST /orders` | Billing `GET /invoices` | Billing `POST /charges` |
|---|---|---|---|---|
| Không token | 401 | 401 | 401 | 401 |
| `T_orders_read`: aud Orders, scope `orders:read` | Đủ scope, còn ACL | 403 | **Deny wrong audience** | Deny |
| `T_orders_write`: aud Orders, scope `orders:write` | 403 | Đủ scope, còn ACL | Deny | Deny |
| `T_billing_read`: aud Billing, scope `billing:read` | Deny | Deny | Đủ scope, còn ACL | 403 |
| `T_billing_charge`: aud Billing, scope `billing:charge` | Deny | Deny | 403 | Đủ scope, còn fraud/account policy |
| `T_multi`: aud Orders+Billing, scopes read của cả hai | Đủ scope, còn ACL | 403 | Đủ scope, còn ACL | 403 |
| Token inactive/revoked | 401 | 401 | 401 | 401 |
| Token đúng scope nhưng expired | Deny | Deny | Deny | Deny |
| Token đúng scope nhưng foreign issuer | Deny | Deny | Deny | Deny |

**Các mã HTTP chỉ là expected theo chính sách Bearer-only**. Với token sai audience, nên assert **denied + controller không được gọi** trước, rồi assert status chính xác theo error mapping của ứng dụng. Khi user token chưa được map vào đúng principal hoặc có session authentication khác, mã có thể khác. Ở mỗi ô “đủ scope, còn ACL”, test tenant/owner riêng.

### Coverage bắt buộc ngoài happy path

- AS trả `active:false` hoặc response JSON malformed.
- AS trả `active:true` nhưng thiếu `aud`/issuer theo AS contract.
- `aud` là String vs Array; không cast sai.
- Scope String có khoảng trắng bất thường, duplicate scope hoặc case mismatch.
- Gateway rewrite sai đường dẫn làm chọn sai `SecurityFilterChain`.
- AS introspection client credentials bị đổi/lộ.
- Shared cache dùng cached result của RS khác.
- User token vs M2M client token.
- Token exchange không được client phép.
- Role/tenant revoke và AS outage.
- Sender proof DPoP/mTLS sai hoặc không có.

**Mọi test từ chối phải xác minh không có business side effect hoặc rò cross-tenant data**, không chỉ một mã HTTP.

## 40. Spring Security MockMvc: test scope không đồng nghĩa test audience

Spring Security Test cung cấp `opaqueToken()` để tạo một `Authentication` giả lập. Nó phù hợp test HTTP authorization:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrdersScopeTests {

    @Autowired MockMvc mockMvc;

    @Test
    void ordersReadScopeCanPassCoarseGrainedCheck()
            throws Exception {
        mockMvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void billingReadScopeDoesNotGrantOrdersRead()
            throws Exception {
        mockMvc.perform(get("/api/orders/42")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_billing:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Để chạy:** Cần Spring Test context, controller fixtures `GET /api/orders/42`, `SecurityFilterChain` và domain policy cho phép order 42 ở test dương tính. Nếu Order 42 không tồn tại thì 404 hợp lý, không phải test lỗi framework.

### Điểm giới hạn rất quan trọng

`opaqueToken()` **không gọi AS introspection**, không dùng token string thật, và không chứng minh `AudienceBoundIntrospector` chạy. Bạn có thể tạo fake token với `aud=billing-api` nhưng vẫn truyền `SCOPE_orders:read` ở test và qua HTTP scope check nếu test bỏ bước introspection. Do đó:

> **MockMvc `opaqueToken()` test phân quyền scope đã map; raw Bearer + introspector thật/stub mới test audience enforcement trong authentication pipeline.**

Đừng báo “cross-API replay được chặn” chỉ từ unit test scope.

## 41. Integration test: raw Bearer đi qua đúng introspector

Một integration test cần:

```text
Client sends:
  GET /api/orders/42
  Authorization: Bearer opaque-test-T

Orders Spring Security:
  BearerTokenAuthenticationFilter resolves token
  AudienceBoundIntrospector delegates trusted AS client
  AS test stub returns active=true, aud=orders-api, scope=orders:read
  Spring Security grants SCOPE_orders:read
  Domain ACL checks Order 42
```

### Hai biến thể then chốt

**Token Orders vào Orders API:**

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-123",
  "exp": 1924992000
}
```

→ Xác thực đúng audience, đủ scope; xử lý tiếp ACL. **Lưu ý** `exp` trong JSON là giá trị minh họa: test phải đặt expiration **ở tương lai so với test Clock**, không copy một timestamp cố định đã qua rồi mặc định token valid.

**Chính token ấy vào Billing API:**

```text
Billing AS stub behavior A:
  active=false (AS hides token from billing-rs)

OR behavior B:
  active=true, aud=["orders-api"], scope="orders:read"

Expected in either case:
  Billing authentication fails / request denied
  Billing handler/service not called
  No Billing invoice data
```

### Skeleton kiểm thử bean wiring

```java
// PSEUDOCODE: fixture test có MockMvc, Mockito stubs, TestConfiguration,
// các Order/Billing controllers và beans đã wire như production.
@Test
void ordersTokenCannotBeUsedAtBilling() throws Exception {
    when(remoteBillingIntrospector.introspect("orders-only-token"))
        .thenReturn(principal(
            "orders-api", "orders:read", "user-123"
        ));

    mockMvc.perform(get("/api/billing/invoices/9")
            .header("Authorization", "Bearer orders-only-token"))
        .andExpect(status().isUnauthorized());

    verify(billingService, never()).readInvoice(anyString());
}
```

**`principal(...)` là helper giả định**, và `AudienceBoundIntrospector` phải thực sự bọc `remoteBillingIntrospector` trong chain Billing. Nếu app map sai audience to 403, assert đúng **error contract**, nhưng invariant là không đến Billing domain handler. Không mock cả wrapper cùng lúc: như vậy sẽ bỏ lỡ bug của wrapper.

### Nên có test AS HTTP thật

Với AS mock HTTP endpoint, kiểm:

- Introspection request đến đúng URI và dùng đúng **Billing RS client credential**.
- Phản hồi `active`, `aud`, `scope`, `exp` được parse theo đúng schema.
- AS HTTP 401/5xx/timeout không tạo principal.
- Token raw không xuất hiện trong logs.
- Cache không dùng entry Orders ở Billing.
- Caller/tenant ACL được enforce sau khi authn đạt.

## 42. Hai case study về scope riêng từng API

### Case study A — Billing chấp nhận Orders token vì chỉ kiểm `active`

**Bối cảnh giả định:** AS phát token:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "web-bff"
}
```

Orders và Billing dùng chung AS. Billing Resource Server có rule:

```java
.anyRequest().authenticated()
```

Nếu Billing introspector chấp nhận `active:true` nhưng không kiểm audience, request mang T_orders có thể vượt authn mà vào controller Billing. Nếu domain endpoint thiếu thêm ACL, dẫn đến **cross-API access**.

**Sửa đúng:**

1. Đặt `aud=billing-api` là điều kiện bắt buộc ở Billing.
2. Dùng riêng `SCOPE_billing:read`/`SCOPE_billing:charge` theo method/action.
3. Chỉ cho Billing introspect bằng đúng AS client credential/trust context.
4. Nếu `aud` không có, yêu cầu AS contract mới hoặc AS-side resource-specific introspection.
5. Kiểm domain ACL/fraud policy.
6. Thêm test `T_orders → Billing denied` và `T_billing → Orders denied`.
7. Kiểm cache phân vùng theo RS/audience.
8. Không dùng broad `permitAll`/`authenticated` để thay chốt scope.

### Case study B — Token Exchange mở rộng quyền ngoài ý định

**Bối cảnh giả định:** Orders service nhận user token `aud=orders-api`, `scope=orders:read`. Do AS policy thiếu kiểm, service trao token lấy token mới `aud=billing-api`, `scope=billing:charge`.

Dù token Billing mới có audience đúng, đây vẫn là **privilege amplification**: chỉ có quyền đọc Orders đã bị dùng để xin quyền charge Billing.

**Sửa đúng:**

- AS chỉ cho token exchange với clients được phép.
- Scope chuyển đổi phải qua explicit delegation policy (không suy từ token cũ).
- Actor/subject/tenant constraints phải giữ đúng.
- Thao tác charge cần user consent/approval hoặc service-specific business authorization theo profile.
- Billing phải kiểm `billing:charge` **và** account/tenant/fraud policy.
- Không cấp refresh token hoặc long-lived token mới chỉ vì subject token có mặt.
- Ghi audit chain mà không log raw token.
- Test denial khi Orders xin `billing:charge` nhưng không có approval.

**Bài học chung:** AS issuance correctness và RS authorization correctness phải cùng đúng. Audience đúng nhưng scope cấp sai cũng nguy hiểm; scope đúng nhưng audience sai cũng nguy hiểm.

## 43. Ma trận 88 trường hợp kiểm thử “Scope riêng từng API”

Test plan chia thành issuance, introspection, audience/scope/ACL, delegation, caching, gateway và failure. Kỳ vọng HTTP cụ thể tùy application contract, nhưng mọi test âm phải xác minh **không có quyền trái phép, không business side effect và không rò dữ liệu/token**.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | AS cấp T_orders, aud Orders, scope orders:read | Orders đọc đúng ACL |
| 2 | T_orders vào Billing GET | Deny vì sai audience |
| 3 | T_billing vào Orders GET | Deny vì sai audience |
| 4 | T_orders_write vào Orders POST | Qua scope, còn domain ACL |
| 5 | T_orders_read vào Orders POST | 403 thiếu orders:write |
| 6 | T_orders_write vào Orders GET | 403 nếu thiếu orders:read |
| 7 | T_billing_read vào Billing GET | Qua scope, còn ACL |
| 8 | T_billing_read vào Billing charge | 403 thiếu billing:charge |
| 9 | T_billing_charge vào Billing charge | Qua scope, còn account/fraud policy |
| 10 | T_billing_charge vào Inventory adjust | Deny sai audience |
| 11 | Token active với scope `read` cũ | Không tự cấp orders:read |
| 12 | Token có `orders:read` nhưng aud Billing | Deny |
| 13 | Token aud Orders nhưng scope `billing:read` | Deny trên Orders read |
| 14 | Token aud Orders và scope cả Orders/Billing | Billing vẫn deny nếu aud không chứa Billing |
| 15 | Token aud Orders+Billing, scope read cả hai | Chỉ allow đúng read + ACL theo mỗi API |
| 16 | Token aud Orders+Billing, chỉ scope Orders | Billing deny thiếu Billing scope |
| 17 | Token aud Billing, scope Billing, issuer không tin | Deny |
| 18 | Token aud Billing nhưng `active:false` | Deny |
| 19 | Introspection trả `active:"true"` string | Reject malformed |
| 20 | Introspection thiếu `active` | Reject malformed |
| 21 | AS trả `aud` là String hợp lệ | Accept khi exact match |
| 22 | AS trả `aud` là array hợp lệ | Accept khi chứa expected audience |
| 23 | AS trả `aud` null/vắng khi required | Deny |
| 24 | AS trả `aud` dạng number/map | Reject |
| 25 | AS trả `aud` trùng case khác | Exact-match policy không tự lowercase |
| 26 | Expected audience lấy từ header `X-Audience` | Security test fail |
| 27 | Expected audience lấy từ query `?aud=...` | Security test fail |
| 28 | Client gửi `X-Scope: billing:charge` | Không cấp Billing scope |
| 29 | Client gửi `X-Role: admin` | Không cấp admin |
| 30 | Client thay `sub` trong request body | Principal không thay đổi |
| 31 | Token `sub` của issuer A trùng issuer B | Không nhầm identity |
| 32 | AS trả `active:true` nhưng `exp` quá hạn | Deny |
| 33 | AS trả đúng scope nhưng `nbf` tương lai | Deny theo profile |
| 34 | M2M token không có user `sub` | Không tạo fake user |
| 35 | Inventory worker xin billing:charge | AS deny request |
| 36 | Web BFF được cấp Orders read mặc định | Không được tự cấp Billing charge |
| 37 | Client xin nhiều scopes, AS chỉ cấp tập con | RS dựa vào scope được cấp |
| 38 | Client request scope không đăng ký | AS deny hoặc không cấp theo policy |
| 39 | Client request resource không cho phép | AS deny |
| 40 | AS không hỗ trợ RFC 8707 `resource` | Client/profile phải xác định contract, không suy audience đúng |
| 41 | Resource URI map sang `aud` identifier khác | Dùng mapping tin cậy đã cấu hình |
| 42 | Authorization code token không đúng client/redirect/PKCE | AS deny theo protocol |
| 43 | Token exchange chưa được client cấp quyền | AS deny |
| 44 | Token exchange Orders read → Billing charge không approval | AS deny |
| 45 | Token exchange có delegated user đúng policy | Billing xác minh actor, scope, audience, ACL |
| 46 | Service identity token gọi Billing có scope read | Không ngầm có human user identity |
| 47 | Service ID không nằm trong allowlist Billing | Deny dù scope đã cấp |
| 48 | Token đa audience bị lộ ở Orders | Threat/PoP tests hạn chế replay |
| 49 | Sender-constrained token thiếu mTLS cert | Deny |
| 50 | DPoP proof sai `htu/htm/jti` | Deny |
| 51 | Cache Orders verified `active:true` | Billing không dùng chung entry sai context |
| 52 | Cache key chỉ HMAC(token) không AS/RS | Test phát hiện cross-resource reuse |
| 53 | Cache policy version đổi | Old entry invalidate/miss |
| 54 | Cached entry quá `exp` | Reject |
| 55 | AS revoke T, cache còn positive TTL | Đo lag trong SLO |
| 56 | Invalidation event đến trước delayed AS response | Không reinsert stale entry |
| 57 | Cached `active:true` nhưng domain ACL đã đổi | ACL hiện tại deny |
| 58 | AS connection timeout trên Billing | Fail closed, không fake Billing principal |
| 59 | AS HTTP 5xx | Unknown, không suy inactive |
| 60 | AS HTTP 401 do billing-rs secret sai | Dependency error, không suy user token expired |
| 61 | AS HTTP 200 `active:false` cho Orders token tại Billing | Billing deny, không retry storm |
| 62 | AS trả `active:true` Orders token tại Billing nhưng aud Orders | Billing wrapper deny |
| 63 | Wrong introspector bean trong Billing chain | Raw Bearer test phát hiện |
| 64 | Hai `SecurityFilterChain` order đảo | Route mapping regression test |
| 65 | `/api/billing/**` không match chain nào | Fallback deny |
| 66 | Broad `permitAll("/api/**")` đứng trước rules | Security test fail |
| 67 | Bearer-only API chấp nhận Basic/session ngoài ý định | Test phát hiện auth scheme confusion |
| 68 | GET Orders token thiếu Authorization | 401 Bearer challenge, no introspection |
| 69 | OPTIONS CORS preflight không Bearer | CORS xử lý đúng, không business auth |
| 70 | POST cookie-backed BFF không CSRF token | CSRF security vẫn áp |
| 71 | Gateway làm mất Authorization header | RS 401, không bypass |
| 72 | Gateway tự set trusted identity header nhưng không strip client input | Security test fail |
| 73 | Gateway token assertion sai audience | Backend deny |
| 74 | Proxy log raw Authorization token | Redaction test fail |
| 75 | AS logs introspection `token=...` | Redaction test fail |
| 76 | Metrics label raw access token | Test privacy/cardinality fail |
| 77 | User A có orders:read, Order của tenant B | Domain ACL deny |
| 78 | Billing charge đúng scope nhưng account ngoài allowlist | Domain/fraud policy deny |
| 79 | Inventory adjust đúng scope nhưng kho ngoài tenant | Deny |
| 80 | Admin role nhưng token chỉ có Orders scope | Không được Billing/admin action |
| 81 | Legacy `read` được enable quá sunset date | Migration test fail |
| 82 | `SCOPE_orders:*` tự diễn giải như read khi không có policy | Deny |
| 83 | `hasRole("orders:read")` nhầm default prefix | Test phát hiện |
| 84 | `MockMvc.opaqueToken()` pass nhưng audience wrapper không wire | Raw Bearer test phát hiện |
| 85 | AS issuer context phụ thuộc RS credential | Cache không dùng chéo RS |
| 86 | Production giả lập AS bằng allow-all introspector | Startup/security test fail |
| 87 | Framework nâng version thay scope conversion | Regression test authorities |
| 88 | Long-lived job tiếp tục sau token revoke/expire | Reauthorization/delegation policy rõ |

### Chạy test theo lớp

**Unit:** scope registry, audience matcher, mapper `SCOPE_`, domain ACL policy, client registration rule.

**Spring MVC:** `@WebMvcTest`/`MockMvc` với `opaqueToken()` để test **scope-based authorization**; không thay AS validation.

**Filter integration:** raw `Authorization: Bearer`, AS stub hoặc mock delegate được wire đúng chain, assert **audience fail closed**.

**Gateway integration:** đường client→gateway→RS, đảm bảo forwarding, audience routing, header stripping, CORS/CSRF contract.

**End-to-end security:** AS thực trong môi trường thử nghiệm, user and M2M grants, token exchange, revocation/caching, multi-tenant data và cross-API replay.

### Acceptance criteria mẫu

```text
For token T_orders = (trusted AS, aud orders-api, scope orders:read):
  GET Orders         -> only when ACL permits
  POST Orders        -> deny if no orders:write
  GET Billing        -> deny due to wrong audience
  POST Billing       -> deny
  GET Inventory      -> deny
  AS timeout/cache miss -> no verified principal
  Stolen token with wrong sender proof -> deny
  Cross-tenant Order -> deny
```

**Không chỉ assert `status=401`**: kiểm introspector nào được gọi, scope/AS context, controller/service call count, database side effects và response/log redaction.

## 44. Checklist triển khai scope riêng từng API

### Thiết kế AS, resource và scope

- [ ] Mỗi API có **resource identifier/audience** được thống nhất giữa AS và RS.
- [ ] Scope registry có owner, semantics, endpoint actions và review process.
- [ ] Các tên `orders:read`/`billing:read` không bị hiểu là namespace bảo mật tự động.
- [ ] Default client scopes tuân least privilege.
- [ ] AS giới hạn scopes theo client registration, grant, audience và consent.
- [ ] `resource` RFC 8707 chỉ dùng khi AS thực sự hỗ trợ và kiểm policy.
- [ ] Token mới dành đúng resource, không phát đa audience mặc định thiếu review.
- [ ] Client credentials/M2M scopes không tự là user scopes.
- [ ] Token exchange RFC 8693 có delegation policy, không nâng quyền tự động.
- [ ] Scope names không chứa nhầm role/ACL toàn cục.
- [ ] Có quy trình migrate/deprecate legacy broad scopes.

### Spring Security Resource Server

- [ ] Orders và Billing dùng đúng `OpaqueTokenIntrospector` của từng trust context.
- [ ] AS introspection credentials được bảo vệ, rotate/revoke riêng nếu khả thi.
- [ ] `active:true` được kiểm từ AS/trust đáng tin, không từ request headers.
- [ ] `aud` được kiểm đúng API, không chỉ `active`/`scope`.
- [ ] Khi AS không có `aud`, có resource binding contract khác đáng tin hoặc deny.
- [ ] `iss`/AS trust anchor được validate, không suy từ token string chưa xác minh.
- [ ] `exp`/`nbf` và token state được enforce theo profile.
- [ ] `SCOPE_` authorities mapping đúng tên và case.
- [ ] Routes GET/POST/PATCH/DELETE có rules cụ thể; unknown default deny.
- [ ] Mỗi `SecurityFilterChain` có `securityMatcher`/`@Order` đúng và fallback.
- [ ] Mixed Basic/session/Bearer authentication chỉ bật trên routes có chủ đích.
- [ ] `@PreAuthorize`/domain policy không bị bỏ qua do self-invocation.
- [ ] Client/user identity và tenant/object ACL được kiểm trong domain layer.

### Caching, revocation và resilience

- [ ] Cache key phân vùng AS, RS, audience/policy context.
- [ ] Không lưu raw access token trong key, logs hoặc shared metrics.
- [ ] Positive TTL không vượt `exp`, đáp ứng revoke SLO.
- [ ] Cache hit vẫn giữ audience/issuer/authorities constraints.
- [ ] Sender proof mTLS/DPoP verify trên request hiện tại.
- [ ] Khi token revoked, cache/invalidation propagation đến đúng mọi RS.
- [ ] Có tests stale in-flight response sau revoke.
- [ ] AS outage/cache miss xử lý fail closed, không tạo principal giả.
- [ ] Retry/bulkhead/circuit breaker có giới hạn và không trigger vì `active:false`.
- [ ] Multi-region AS failover chỉ trong trust domain hợp lệ, có state replication contract.

### Gateway/BFF/privacy

- [ ] Gateway không forward token Orders sang Billing.
- [ ] Gateway không cho client tự giả `X-User`/`X-Audience`/`X-Scope`.
- [ ] Nếu edge authenticate thay RS, có verified assertion/mTLS/trust architecture.
- [ ] BFF giữ per-resource tokens server-side theo session security policy.
- [ ] Browser CORS được xử lý riêng, không dùng CORS thay authentication.
- [ ] CSRF trên session/cookie-backed mutations không bị bỏ qua.
- [ ] Traces, request dumps và tickets không chứa bearer/introspection credentials.
- [ ] Error descriptions không tiết lộ ACL/token metadata không cần thiết.

### Verification trước release

- [ ] Test scope-audience matrix cả chiều Orders→Billing và Billing→Orders.
- [ ] Test malformed/absent/wrong-audience token không đến business handler.
- [ ] Test AS token exchange/allowed client scopes và M2M.
- [ ] Test client requests scope rộng hơn AS cho phép.
- [ ] Test AS HTTP 401, `active:false`, 5xx, timeout phân loại đúng.
- [ ] Test cache cross-RS isolation và revocation freshness.
- [ ] Test tenant/owner ACL, không có database side effect trái quyền.
- [ ] Test security matcher order/fallback qua gateway path rewrite.
- [ ] Test CORS preflight, CSRF, mixed authentication rõ.
- [ ] Test không leak token/PII trong response/logs/metrics.
- [ ] Có security owner ký nhận broad scope/multi-audience exceptions.
- [ ] Regression suite khi đổi AS profile, Spring Security version hay scope registry.

## 45. 24 câu hỏi tự kiểm tra

**1. Scope riêng từng API giải quyết vấn đề gì?**

Làm rõ và giới hạn quyền thao tác do token mang với **một API/capability**. Nó giúp tránh nhầm `read` giữa các APIs, nhưng phải đi cùng audience validation.

**2. Vì sao `orders:read` không thay `aud=orders-api`?**

Scope nói loại quyền; audience nói resource được phép nhận token. Token có scope đó nhưng audience Billing vẫn phải bị Orders từ chối nếu Orders không là intended audience.

**3. `active:true` qua introspection đã đủ cấp quyền ở mọi RS chưa?**

Chưa. AS có thể trả khác theo RS context. RS còn phải kiểm issuer/trust, audience, scope, expiry, tenant và ACL.

**4. Vì sao mỗi RS có thể cần introspection credential riêng?**

Để AS giới hạn thông tin/trạng thái mà RS được phép xem, phân quyền trust boundary, rotate/revoke và audit riêng.

**5. `scope="orders:read billing:read"` có tự chứng minh token được nhận ở cả hai APIs không?**

Không. Token chỉ dùng ở audience được AS cho phép. Scope không tự tạo audience.

**6. Tên `read` có bị OAuth cấm không?**

Không. Đây là tên có thể được định nghĩa, nhưng quá mơ hồ với nhiều APIs. Namespace riêng giúp rõ nghĩa.

**7. Spring Security mặc định ánh xạ `orders:read` thành authority gì?**

Thường là `SCOPE_orders:read` trong opaque Resource Server.

**8. Có thể dùng `hasRole("orders:read")` thay `hasAuthority("SCOPE_orders:read")` không?**

Không tương đương theo default: `hasRole` thường dùng prefix `ROLE_`.

**9. Audience là optional field trong RFC 7662; nếu AS không trả thì sao?**

Phải có AS–RS resource-binding contract khác đáng tin và được kiểm chứng, hoặc từ chối token khi audience là điều kiện bắt buộc. Không bỏ check để “fix”.

**10. RFC 8707 `resource` có nghĩa gì?**

Client có thể chỉ định target resource với AS khi flow/profile hỗ trợ; AS phải áp registration/grant/consent và mapping audience.

**11. Một user dùng BFF có thể cần hai tokens không?**

Có. Một token audience Orders và một token audience Billing thường giảm blast radius hơn token nhiều audiences, tùy AS/client capabilities.

**12. Khi Orders cần gọi Billing, có nên forward nguyên token Orders?**

Không nếu token không dành cho Billing. Dùng service token hoặc token exchange/delegation được AS cho phép và audience Billing.

**13. RFC 8693 Token Exchange có tự nâng Orders read thành Billing charge không?**

Không. AS phải có explicit delegation policy. Token exchange không tự cho phép escalation.

**14. Client credentials token có luôn một `sub` của người dùng cuối không?**

Không. Workload identity thường gắn `client_id` hoặc theo AS profile; không tạo fake user.

**15. Token đúng audience nhưng thiếu scope nên bị gì?**

Thường 403/`insufficient_scope` trong Bearer API sau khi token đã xác thực, tùy error handlers và policy.

**16. Token sai audience nhưng có đúng scope nên bị gì?**

Bị từ chối khi xác minh token cho resource; không được gọi business handler.

**17. Vì sao `orders:read` không cho quyền đọc mọi Order?**

Vì đó là quyền coarse-grained; tenant/owner/object ACL còn quyết định bản ghi nào được xem.

**18. Shared introspection cache theo HMAC(token) đơn lẻ có thể nguy hiểm vì sao?**

AS có thể trả kết quả khác theo RS credential/audience/policy. Cache key cần trust/resource context.

**19. AS timeout có nghĩa token `active:false` không?**

Không. Trạng thái unknown; fail closed nếu không có verified cache còn hạn được policy chấp thuận.

**20. Một token đã revoke nhưng còn positive cache thì sao?**

RS có thể thấy stale active trong TTL. Cần revocation SLO, TTL/invalidation propagation và tests nhiều RS.

**21. DPoP/mTLS sender proof có thay audience check không?**

Không. Proof xác minh sender, audience xác minh destination, scope xác minh action.

**22. Vì sao `MockMvc.opaqueToken()` không chứng minh API chặn token sai audience?**

Nó tạo Authentication giả, bỏ qua introspection/wrapper. Cần raw Bearer + AS stub/real introspector integration.

**23. Gateway có được tin `X-User-Id` của browser khi không có Bearer không?**

Không. Phải strip/verify assertions, định nghĩa trusted gateway-to-RS identity contract.

**24. Khi API thêm version v2 có cần scope `orders:v2:read` không?**

Không bắt buộc. Scope mới nên phản ánh permission semantics thực sự khác, không chỉ đổi URL version.

## Ghi nhớ

**Scope riêng từng API là một phần của kiến trúc bảo vệ nhiều Resource Servers, nhưng không thay audience binding.** Với opaque token, Resource Server phải hỏi **Authorization Server đáng tin qua RFC 7662** hoặc dùng **verified cache còn hạn**, xác định token dành cho API đó, rồi kiểm đúng `SCOPE_...` và domain/tenant ACL. `orders:read` không cho Billing access, cũng không cho đọc mọi Order của tenant khác.

**AS và từng RS phải cùng áp least privilege**: AS giới hạn scope theo client/grant/consent/resource, RS giới hạn scope theo route/action và kiểm audience/issuer/expiration/revocation. Với service-to-service, tránh forward token sai resource; dùng client credentials hoặc token exchange theo policy. Khi có nhiều APIs, cache phải phân vùng theo AS/RS/audience, event revocation và sender-binding phải đúng context, AS outage không được làm hệ thống fail-open.

**Một triển khai đã đúng cần được kiểm bằng ma trận token × API × scope, raw Bearer integration tests, cross-API replay/tenant ACL security cases, cache/AS failure tests và không rò credentials**, thay vì chỉ unit test `authenticated()` hay một request happy path.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax, authorization code/client credentials, token responses và client registration.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, context của Resource Server, scope, audience và caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter và resource-bound access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/service access token exchange.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protected resource responses, `WWW-Authenticate`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation state.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims including `aud`; dùng để đối chiếu với opaque introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token protection và OAuth threat model.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449).
- [Spring Security — OAuth 2.0 Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, `SCOPE_` authority, customizing validation.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, request matchers và authorization policies.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` và service-layer checks.
- [Spring Security — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `jwt()` và tests.

**Ghi chú về phiên bản và ví dụ:** Spring Security/Boot APIs, annotation support và introspector constructors có thể thay đổi theo BOM; các cấu hình AS client policies và domain helpers trong bài là **pseudocode hoặc illustrative skeleton** chứ không phải schema đầy đủ của một nhà cung cấp AS. Phải hoàn thiện imports, bean wiring, HTTP client credentials, URI validation, timeout, error mapping và integration tests theo dự án trước khi triển khai production. Đây là bài học **STEP 4**, chưa thay thế vòng đánh giá chuyên môn **STEP 6**.









