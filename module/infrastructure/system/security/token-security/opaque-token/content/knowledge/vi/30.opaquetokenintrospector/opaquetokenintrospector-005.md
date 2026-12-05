# Đọc introspection response

## 1. Từ opaque token đến quyết định xác thực

Trong OAuth 2.0, **opaque access token** là giá trị mà client không cần biết cấu trúc nội bộ; Resource Server (RS) thường không thể tự lấy các quyền và trạng thái của token bằng cách giải mã chuỗi. Khi nhận token dạng **Bearer**, RS gửi yêu cầu tới **Authorization Server (AS)** theo **RFC 7662 — OAuth 2.0 Token Introspection**. AS trả JSON cho biết token có đang active hay không và, nếu phù hợp, những metadata được phép cung cấp cho RS.

Với **Spring Security**, `OpaqueTokenIntrospector` chính là interface tại ranh giới biến **opaque token đầu vào** thành **`OAuth2AuthenticatedPrincipal` đã được xác minh**. Bài này tập trung cách **đọc, diễn giải, kiểm tra và sử dụng introspection response**, không chỉ cách cấu hình URL.

Ví dụ response từ AS:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "exp": 1893456000,
  "iat": 1893455100,
  "token_type": "Bearer"
}
~~~

Đọc response đúng phải trả lời **hai nhóm câu hỏi riêng**:

1. **Authentication/token validity:** AS đã xác thực quyền của RS caller chưa? Response có hợp lệ không? `active` có đúng Boolean `true` không? Token có đúng issuer/audience, chưa hết hạn, không bị thu hồi và đáp ứng binding policy của hệ thống không?
2. **Authorization:** Token có scope nào, chủ thể nào, client gốc nào? Request hiện tại có đủ quyền của API và quyền trên đúng bản ghi/tài nguyên/tenant không?

**Không được đánh đồng:** `HTTP 200` chỉ chứng tỏ AS xử lý introspection request thành công ở tầng giao thức; `active:true` cho biết AS đánh giá token đang active theo context của nó; **cả hai chưa tự động bảo đảm mọi endpoint của mọi RS được phép sử dụng token** nếu AS–RS chưa có hợp đồng issuer/audience/authorization thích hợp.

Bài thuộc chương **OpaqueTokenIntrospector** trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Chủ đề kết nối opaque token với JWT, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi theo đúng mô tả của module.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **HTTP status**, trạng thái `active` và nội dung metadata trong RFC 7662.
2. Đọc đúng các field `scope`, `aud`, `iss`, `exp`, `iat`, `nbf`, `sub`, `client_id` và `token_type`.
3. Giải thích Spring Security dùng `OpaqueTokenIntrospector` để tạo `OAuth2AuthenticatedPrincipal` và `BearerTokenAuthentication` thế nào.
4. Tạo wrapper introspector để **kiểm tra issuer, audience, hạn token và contract metadata** mà không cấp quyền mặc định.
5. Phân loại token inactive, caller-auth failure, lỗi JSON, AS timeout và policy deny.
6. Thiết kế kiểm thử, logging, cache/revocation và error handling an toàn cho hệ thống nhiều RS.

## 2. Kiến trúc Spring Security: response đi qua những lớp nào?

Spring Security Resource Server trên **Servlet stack** thường đi theo luồng:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant Z as Authorization Manager / Business ACL
    C->>F: HTTP Authorization: Bearer T1
    F->>P: BearerTokenAuthenticationToken(T1)
    P->>I: introspect(T1)
    I->>AS: HTTPS POST introspection + RS credentials
    AS-->>I: JSON active, scope, aud, exp, ...
    I-->>P: OAuth2AuthenticatedPrincipal hoặc exception
    P-->>F: BearerTokenAuthentication đã xác minh
    F->>Z: SecurityContext có Authentication
    Z-->>C: Allow hoặc deny dựa trên scope/ACL
~~~

Ý nghĩa từng lớp:

| Thành phần | Chức năng | Không chịu trách nhiệm mặc định |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Nhận Bearer credential từ request, khởi tạo luồng authentication | Không tự biết token opaque còn hiệu lực |
| `OpaqueTokenAuthenticationProvider` | Dùng introspector để xác thực, tạo Authentication | Không tự biết ACL của đơn hàng |
| **`OpaqueTokenIntrospector`** | Introspect và xác minh token, trả principal đã được tin cậy hoặc lỗi | Không tự cấp mọi quyền nghiệp vụ |
| `OAuth2AuthenticatedPrincipal` | Chứa tên, attributes và authorities liên quan token | Không phải raw JSON chắc chắn giữ nguyên kiểu |
| `BearerTokenAuthentication` | Authentication được Spring đưa vào SecurityContext | Không cho phép mọi endpoint chỉ vì authenticated |
| Authorization rules/service layer | Kiểm tra scope, route, tenant, ownership, điều kiện nghiệp vụ | Không được bỏ qua authentication |

Trong tài liệu Spring Security Servlet hiện hành, một authentication opaque Bearer thành công tạo `BearerTokenAuthentication` có principal là `OAuth2AuthenticatedPrincipal`; tùy phiên bản, framework có thể bổ sung authority biểu thị yếu tố Bearer bên cạnh scope authorities. **Không giả định toàn bộ authorities chỉ gồm `SCOPE_*` khi viết code kiểm tra chính xác số lượng**.

### 2.1. Hợp đồng của interface

Ở mức Java:

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Đoạn trên minh họa **chữ ký cốt lõi của interface**, không định nghĩa lại class trong project. Hãy import interface thật từ Spring Security.

Quy ước rất quan trọng: **trả về `OAuth2AuthenticatedPrincipal` biểu thị token đã được xác minh**. Một token inactive hoặc response không đạt policy **không được trả một principal “rỗng” để Spring tự đoán**; implementation cần ném exception xác thực phù hợp.

### 2.2. Cần phân biệt OAuth client và RS caller

~~~text
OAuth client gốc của T1: shop-web
Chủ thể của T1: user-42
Audience của T1: Orders API
RS caller khi introspect T1: orders-api-introspector
~~~

Nếu response có `"client_id": "shop-web"`, đây thường là metadata **OAuth client được cấp token**, **không phải** ID/secret mà Orders RS dùng để xác thực khi hỏi AS. Một bug phổ biến là so `response.client_id == rs.introspection_client_id` và từ chối token hợp lệ.

## 3. HTTP request và ba kết quả cần tách biệt

Introspection endpoint nhận token của client trong form body; RS tự xác thực với AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-orders-rs-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Hai credential khác nhau**:

- `Authorization: Basic ...`: RS chứng minh **quyền gọi introspection**.
- `token=<opaque-access-token>`: credential do OAuth client trình cho RS và đang được kiểm tra.

Basic chỉ dùng Base64 encoding cho credential, **không phải mã hóa**. Luồng phải dùng TLS, xác minh certificate/hostname và không log nguyên header/body.

### 3.1. Response A — caller hợp lệ, token active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

AS nói rằng token active **theo ngữ nghĩa/hợp đồng của nó**. RS vẫn phải áp dụng scope, audience, thời gian và ACL theo context; nếu một field bắt buộc trong hợp đồng bị thiếu, **không tự điền quyền mặc định**.

### 3.2. Response B — caller hợp lệ, token inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Token có thể unknown, expired, revoked, sai context hoặc là token mà RS caller không được phép biết. **Không phân biệt được chắc chắn nguyên nhân chỉ từ `active:false`**.

RFC 7662 quy định một truy vấn được xác thực/ủy quyền đúng đối với token inactive **không phải lỗi HTTP**; AS trả `active:false`. AS **SHOULD NOT** tiết lộ thêm thông tin về token inactive để giảm rò rỉ trạng thái nội bộ. **Không tạo principal**.

### 3.3. Response C — request introspection không hợp lệ hoặc AS lỗi

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error": "invalid_client"}
~~~

Ví dụ này cho thấy **credential của RS gọi AS không hợp lệ**, không chứng minh token của người dùng đã revoked. Tùy AS/auth method, caller authorization có thể gặp 401/403; network/TLS/timeout/429/5xx có ý nghĩa **lỗi dịch vụ xác minh**.

**Không gộp ba trường hợp thành cùng một kết luận “token invalid” trong audit/metrics**. Đối với API client, RS vẫn phải **fail closed**, nhưng nên phân biệt lỗi xác minh/hạ tầng (có thể trả 503 theo contract) với token không hợp lệ (thường 401 Bearer).

### 3.4. Bảng quyết định ban đầu

| AS result | Có thể tạo principal? | Ý nghĩa |
| --- | --- | --- |
| HTTP 200, Boolean `active:true`, contract/policy đạt | **Có**, sau kiểm tra đầy đủ | Token được xác minh cho RS này |
| HTTP 200, Boolean `active:false` | **Không** | Token không active/không được phép biết |
| HTTP 200, thiếu `active` | **Không** | Response không đạt schema |
| HTTP 200, `active:null` | **Không** | Không có chứng cứ active |
| HTTP 200, `active:"true"` | **Không trong strict contract** | Sai kiểu Boolean theo RFC; không ép kiểu trong validator nghiệp vụ |
| HTTP 200, `active:1` | **Không** | Không phải Boolean |
| HTTP 401/403 từ introspection | **Không** | RS caller authentication/authorization failure |
| HTTP 429/5xx/timeout/TLS error | **Không**, trừ cache còn hợp lệ theo chính sách | Không thể lấy kết quả xác minh mới |
| HTTP 200, JSON bị hỏng | **Không** | Không thể đọc metadata tin cậy |

Một implementation Spring có thể áp dụng một số chuyển đổi kiểu để tương thích AS; **đừng diễn giải điều đó thành giấy phép để AS trả `"true"` thay vì Boolean**. Cần kiểm tra behavior phiên bản thực tế và có **strict contract tests** nếu hệ thống yêu cầu RFC-conformant inputs.

## 4. Các trường trong RFC 7662: đọc gì và dùng vào đâu?

Trong response introspection thành công, **`active` là field bắt buộc**; những field sau là tùy chọn theo RFC, dù AS–RS contract có thể buộc phải có để xác minh an toàn.

| Field | Dạng thường gặp theo chuẩn | Nghĩa | RS nên xử lý |
| --- | --- | --- | --- |
| **`active`** | JSON Boolean | AS đánh giá token đang active | Chỉ xác thực nếu đúng `true` và các điều kiện khác đạt |
| `scope` | String gồm các scope phân cách bởi dấu cách | Quyền token đã được cấp | Ánh xạ thành authorities, đối chiếu route |
| `client_id` | String | OAuth client mà token được cấp cho | Policy client gốc nếu cần, không so mặc định với RS caller ID |
| `username` | String | Định danh người dùng dễ đọc, tùy AS | Không dùng làm khóa định danh bền vững nếu tên có thể đổi |
| `token_type` | String, thường `Bearer` | Loại token | Kiểm tra phù hợp contract/transport; không suy proof-of-possession từ tên |
| `exp` | Number (NumericDate) | Thời điểm token hết hạn, **giây Unix** | Không nhận khi thời điểm hiện tại đã đến/hết hạn |
| `iat` | Number (NumericDate) | Thời điểm phát hành | Kiểm tra consistency nếu cần; không đồng nghĩa hết hạn |
| `nbf` | Number (NumericDate) | Thời điểm chưa được dùng trước | Không nhận khi vẫn chưa tới thời điểm hợp lệ |
| `sub` | String | Chủ thể của token theo issuer | Dùng kết hợp issuer/tenant để định danh nghiệp vụ |
| `aud` | String hoặc danh sách strings | API/resource được token dành cho | Phải chứa expected audience theo contract |
| `iss` | String | Authorization Server phát hành token | Chỉ tin issuer đã cấu hình/được phép |
| `jti` | String | Định danh token nếu được cung cấp | Không mặc định là proof anti-replay |
| `cnf` | Object extension/profile | Binding tới khóa/chứng chỉ DPoP/mTLS | RS cần verifier của sender constraint nếu token bound |
| Custom claims | Theo profile AS đã đăng ký | Tenant, roles, organization, resource context... | Chỉ dùng khi có contract, type/issuer/authorization checks |

### 4.1. Không biến field tùy chọn thành quyền tùy ý

Ví dụ Orders RS yêu cầu `aud=Orders` và `exp` rõ, nhưng AS trả:

~~~json
{
  "active": true,
  "scope": "orders.read"
}
~~~

Nếu không có **bảo đảm tương đương đáng tin** (ví dụ AS đã xác định scope/audience theo caller và chỉ `active:true` cho đúng RS theo contract), RS **không được suy** rằng token dùng được ở mọi API hoặc không bao giờ hết hạn.

### 4.2. Tách kết luận token active và quyết định nghiệp vụ

~~~text
AS: active=true
RS: audience=Orders PASS
RS: scope=orders.read PASS
RS: user-42 có sở hữu order-123 không? NO

=> HTTP 403 hoặc 404 theo policy, dù authentication hợp lệ.
~~~

Một `OpaqueTokenIntrospector` có thể xử lý token-level constraints; còn **quyền trên từng đơn hàng/tenant** thường phải kiểm tra trong service/authorization layer, không biến `active:true` thành quyền truy cập mọi bản ghi.

## 5. Đọc `active` an toàn: trường đơn giản nhưng dễ sai

### 5.1. RFC 7662 cho `active` ý nghĩa gì?

AS quyết định ý nghĩa cụ thể của “active”, thường là token được chính AS phát hành, chưa hết hạn, chưa bị thu hồi và hợp lệ trong context của protected resource gọi introspection.

Ví dụ:

~~~json
{"active": true}
~~~

**Không nên tự rút gọn:**

~~~text
active = token_row_exists_in_database
~~~

Token tồn tại trong database nhưng `exp` đã qua, grant đã revoked, resource không được phép hoặc client bị disable có thể **không active**.

### 5.2. Inactive response không tiết lộ chi tiết

~~~json
{"active": false}
~~~

AS có thể không tiết lộ token đã bị revoke, không tồn tại, hết hạn hay bị từ chối do RS không đủ quyền. Điều này **giảm nguy cơ introspection endpoint trở thành công cụ dò token**. Lý do chi tiết nếu cần cho nội bộ nên ở **security audit riêng có phân quyền**, không nhồi thêm vào mọi inactive response.

### 5.3. Vì sao không dùng `Boolean.parseBoolean(String.valueOf(value))` tùy tiện?

Một đoạn mã:

~~~java
boolean active = Boolean.parseBoolean(String.valueOf(json.get("active")));
~~~

coi chuỗi `"true"` là tương đương Boolean `true`. Nhưng contract RFC yêu cầu **JSON Boolean**, không phải JSON String. Một lớp Spring library có thể làm normalization vì tương thích; với custom parser/validator nên **kiểm tra type nghiêm ngặt**:

~~~java
Object active = response.get("active");
if (!Boolean.TRUE.equals(active)) {
    throw new IllegalArgumentException("Token is not active");
}
~~~

Đây là **ví dụ kiểm tra response tại ranh giới parser của ứng dụng**. Trong một custom `OpaqueTokenIntrospector` nên ném lỗi Spring authentication phù hợp (ví dụ `BadOpaqueTokenException` cho token invalid) thay vì dùng `IllegalArgumentException` để biểu đạt mọi nguyên nhân.

### 5.4. Chỉ đọc field sau khi có bằng chứng response tin cậy

JSON hợp lệ không đủ:

~~~text
JSON hợp lệ nhưng nguồn không được xác thực -> KHÔNG TIN
AS HTTP 200 nhưng caller không được phép -> KHÔNG TIN
Response proxy HTTP cache sai tenant -> KHÔNG TIN
AS trả active=true, audience Payments tại Orders -> KHÔNG CHO PHÉP
~~~

AS endpoint phải thuộc **trusted configuration**, kết nối TLS được xác minh, RS được AS xác thực/ủy quyền, response không bị hoán đổi context, và các bước token/authorization validation phải đạt.

## 6. Đọc `scope` và ánh xạ sang `GrantedAuthority`

Trong RFC 7662, `scope` thường là **một chuỗi các giá trị scope phân cách bởi dấu cách**. Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders.read orders.write"
}
~~~

Spring Security opaque-token support thông thường sẽ tạo authorities:

~~~text
SCOPE_orders.read
SCOPE_orders.write
~~~

Do đó một endpoint có thể dùng:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Đoạn này minh họa **Servlet SecurityFilterChain**; cần imports và Spring Boot dependencies tương ứng. Cấu hình route-level scope không thay thế ACL/ownership.

### 6.1. Mapping xảy ra sau khi response được xác minh

~~~text
JSON scope: "orders.read orders.write"
          |
          v
Spring introspection response conversion
          |
          v
OAuth2AuthenticatedPrincipal.getAuthorities()
          |
          +-- SCOPE_orders.read
          +-- SCOPE_orders.write
          |
          v
AuthorizationManager.hasAuthority(...)
~~~

**Không tự nối `ROLE_` vào scopes** trừ khi có policy role mapping rõ. Trong Spring, `hasRole("ADMIN")` thường có semantics tương ứng authority `ROLE_ADMIN`, còn scope access token thông thường thành `SCOPE_...`. Sai prefix có thể tạo lỗi 403 hoặc cấp nhầm quyền nếu code trộn role và scope.

### 6.2. `scope` trong JSON và attribute trong Java không nhất thiết cùng kiểu

Ở ranh giới RFC:

~~~json
{"active": true, "scope": "orders.read orders.write"}
~~~

Nhưng implementation Spring Security có thể **normalize** `scope` thành `Collection<String>` trong `OAuth2AuthenticatedPrincipal.getAttributes()`, chứ không giữ nguyên chuỗi JSON. Vì vậy:

~~~java
// SAI nếu bạn giả định attribute luôn là raw String JSON.
String scope = (String) principal.getAttribute("scope");
~~~

có thể gây `ClassCastException`. Trong code sử dụng `getAuthorities()` để kiểm tra scope-based privileges thường an toàn hơn việc parse lại string bằng tay:

~~~java
boolean canReadOrders = principal.getAuthorities().stream()
    .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));
~~~

Nếu cần đọc attribute raw/normalized, hãy **xác minh contract của phiên bản Spring Security hiện dùng** và validate type thay vì ép kiểu mù quáng. Có thể dùng class/helper chuyên dụng từ framework theo phiên bản.

### 6.3. `scope` có thể thiếu

Một token active cho public endpoint hoặc token có quyền được biểu đạt bằng cơ chế riêng có thể thiếu `scope`. Thiếu scope **không có nghĩa “mọi quyền”**.

~~~text
Endpoint yêu cầu orders.write
Response active=true nhưng thiếu scope
=> Không có SCOPE_orders.write
=> DENY, trừ khi có chính sách quyền tương đương đã được phê duyệt.
~~~

### 6.4. Custom mapping khi AS có role claim

Một AS có thể trả:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["ORDER_MANAGER"],
  "aud": ["https://api.example.com/orders"]
}
~~~

`roles` **không phải field bắt buộc trong RFC 7662**. Đừng tự tin `roles=["ADMIN"]` nếu nó xuất phát từ token chưa validate hoặc header client. Nếu AS và RS có hợp đồng rõ về role names/tenant, custom introspector có thể map role đã được validate thành `ROLE_ORDER_MANAGER` hoặc authority có namespace riêng.

**Không map mọi string bất kỳ thành high-privilege role**. Nên dùng allowlist, issuer/tenant validation và kiểm thử trường hợp role lạ.

## 7. Đọc `exp`, `iat` và `nbf`: NumericDate và clock

Theo định nghĩa NumericDate của JWT/RFC 7519 được RFC 7662 dẫn chiếu, các timestamps như `exp`/`iat`/`nbf` biểu diễn thời gian theo **giây Unix**, không phải milliseconds.

Ví dụ:

~~~json
{
  "active": true,
  "iat": 1893455100,
  "nbf": 1893455100,
  "exp": 1893456000
}
~~~

### 7.1. Mã số và thời điểm được chuyển đổi

~~~text
JSON exp: 1893456000                  # NumericDate (seconds)
Java Instant: Instant.ofEpochSecond(1893456000L)

SAI:
Instant.ofEpochMilli(1893456000L)
~~~

Một sai lầm dùng `ofEpochMilli` thay vì `ofEpochSecond` có thể biến năm/tháng kiểm tra thành thời điểm hoàn toàn khác, gây 401 bất thường hoặc lỗi xác thực nghiêm trọng.

### 7.2. Spring có thể chuyển timestamps thành `Instant`

Trong implementation `SpringOpaqueTokenIntrospector`, các claims chuẩn có thể được **normalize sang kiểu Java thuận tiện**, ví dụ `exp`/`iat`/`nbf` thành `Instant`, `aud` thành collection và `scope` thành collection.

Do đó không viết:

~~~java
long expSeconds = (Long) principal.getAttribute("exp");
~~~

như một giả định cho mọi phiên bản/AS. Có thể nhận `Instant` sau normalization, hoặc kiểu khác nếu dùng custom introspector. Validation layer nên có **type contract rõ**.

### 7.3. Kiểm tra hạn token

Pseudocode:

~~~text
now = trusted_clock_utc()

if exp is required:
    require exp is valid NumericDate/Instant
    require now < exp

if nbf is provided:
    require now >= nbf, subject to bounded clock-skew policy

if iat is provided:
    reject implausible future-issued tokens if contract requires
~~~

Lưu ý:

- `exp` là **thời điểm tuyệt đối**, không phải TTL còn lại. TTL cache phải tính từ `exp - now`.
- `iat` chỉ cho biết thời điểm phát hành; **không** chứng minh token còn hợp lệ.
- `nbf` ngăn dùng trước thời điểm được phép.
- Một AS có thể đã tính `exp`/`nbf` vào `active`; RS vẫn cần contract về cách xử lý metadata và cache để tránh sai lệch.
- Clock skew margin phải **giới hạn** theo threat model; không cộng thêm vài phút tùy tiện chỉ vì cần giảm 401.

### 7.4. Khi `exp` vắng mặt

Theo RFC 7662, `exp` là **optional**. Việc RS cần nó hay không phụ thuộc hợp đồng AS–RS.

Nếu bắt buộc hard expiry tại RS/caching, có thể:

1. Yêu cầu AS trả `exp` với token type này.
2. Dùng AS đảm bảo liveness/expiry tại mỗi introspection request và **không cache** nếu không có `exp`.
3. Áp policy cache dựa trên một hợp đồng thời hạn tối đa cụ thể và đã được chứng minh, không tự chế từ token prefix.

**Không suy diễn token không có `exp` nghĩa là token vĩnh viễn.**

### 7.5. Lỗi dữ liệu thời gian

| Giá trị | Rủi ro | Chính sách khuyến nghị |
| --- | --- | --- |
| `"exp": 1893456000` | Hợp lệ về dạng Number | Chuyển qua Instant và so thời gian |
| `"exp": "1893456000"` | Sai type so với NumericDate chuẩn | Từ chối theo strict contract hoặc normalize có kiểm soát |
| `"exp": null` | Thiếu expiry hữu dụng | Áp missing-field policy |
| `"exp": -999999999999999999999` | Out-of-range/overflow | Từ chối an toàn, không crash toàn RS |
| `"exp": 1893456000000` | Có thể bị nhầm milliseconds | Không tự chia 1000 nếu AS contract yêu cầu seconds |
| `"nbf" > "exp"` | Token chưa được phép nhưng đã hết hạn | Từ chối theo consistency policy |
| `"iat" > "exp"` | Metadata bất thường | Từ chối/cảnh báo theo hợp đồng |

Một custom implementation nên kiểm tra Number finite/representable range, JSON types và overflow. Đừng để malformed metadata của AS hoặc proxy làm hỏng request processing không có log an toàn.

## 8. Đọc `aud` và `iss`: phân quyền đúng Resource Server

Hai field này giúp trả lời:

- **`iss`:** token thuộc AS nào?
- **`aud`:** token được phát cho API/resource nào?

Ví dụ Orders RS:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read"
}
~~~

### 8.1. Kiểm tra issuer

~~~text
configured_issuer = "https://auth.example.com"
response.iss       = "https://auth.example.com"
=> PASS nếu đúng trusted issuer contract
~~~

**Không lấy expected issuer từ chính response** rồi so với nó — phép kiểm đó vô nghĩa. Expected issuer phải đến từ **trusted configuration**, issuer registry hoặc context được AS/RS xác minh.

Không vô tình coi `https://auth.example.com` và `https://auth.example.com.evil.test` là giống nhau bằng cách so `startsWith`. Cần so **định danh chuẩn đã thỏa contract**, tránh normalization tùy tiện làm đổi ý nghĩa issuer.

### 8.2. Kiểm tra audience với String hoặc list

RFC 7662 dùng conventions của JWT. AS có thể trả:

~~~json
{"active": true, "aud": "https://api.example.com/orders"}
~~~

hoặc:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/orders-admin"
  ]
}
~~~

Ở tầng Java, một implementation có thể normalize String thành collection. Validator nên chấp nhận **những kiểu đã được thỏa thuận**, còn phần tử audience phải là chuỗi/URI có format đáng tin:

~~~text
require expected_audience in validated_audience_set
~~~

Không dùng:

~~~text
if response.aud.contains("orders"):
    allow()
~~~

vì có thể chấp nhận audience không đúng như `https://api.example.com/orders-evil`.

### 8.3. `active:true` không có nghĩa phù hợp mọi audience

AS có thể trả `active:true` cho token hợp lệ **ở cấp issuer/grant**, nhưng RS phải biết token có dành cho API hiện tại hay không.

~~~text
Orders token T1:
  active=true
  aud=Orders

Payments RS:
  introspection may still return active=true at some AS
  but Payments MUST NOT authorize from that alone.
~~~

Một số AS có caller-scoped introspection và trả `active:false` cho caller không được phép; **đây là contract/policy riêng cần kiểm chứng**, không phải mặc định của mọi triển khai.

### 8.4. Cache partition theo issuer, caller và audience

Nếu AS lọc scopes/aud theo RS caller, một kết quả cache `active:true` của Orders không dùng trực tiếp cho Payments.

Gợi ý cache key:

~~~text
cache_key = (
    trusted_issuer,
    authenticated_rs_introspection_client_id,
    expected_resource_audience,
    HMAC_SHA256(local_cache_secret, raw_opaque_token)
)
~~~

Đây là mẫu kiến trúc, không phải cấu trúc bắt buộc trong Spring Security. Không dùng raw token làm metric label/log cache key; cần TTL không vượt `exp` và chịu được revoke.

## 9. `sub`, `client_id`, `username` và `jti`: bốn loại định danh khác nhau

Ví dụ:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "username": "lan.nguyen",
  "jti": "tok-7d2",
  "scope": "orders.read"
}
~~~

| Claim | Ai/điều gì được định danh? | Điều không được suy diễn |
| --- | --- | --- |
| `client_id` | OAuth client được AS cấp token | Không nhất thiết là người dùng, không phải RS introspection caller |
| `sub` | Chủ thể token theo issuer/profile | Không mặc định duy nhất toàn cầu nếu khác issuer/tenant |
| `username` | Tên người dùng dễ đọc | Không ổn định; có thể đổi/tái sử dụng, không dùng làm ACL key mặc định |
| `jti` | Định danh token nếu AS cung cấp | Không tự chứng minh DPoP proof chưa bị replay |

### 9.1. Quyền theo chủ thể, không theo username hiển thị

Nếu controller kiểm tra:

~~~text
order.owner_username == principal.username
~~~

và username được phép rename/tái sử dụng, ACL có thể sai. Thường nên dùng **subject ID ổn định trong phạm vi issuer/tenant** hoặc mapping nội bộ tin cậy. Không tự đoán rằng `sub` và `username` luôn bằng nhau.

### 9.2. Client Credentials grant

Một service token:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "scope": "inventory.read",
  "aud": ["https://api.example.com/inventory"]
}
~~~

có thể **không có `username`** và tùy AS/profile có thể không có `sub` hoặc `sub` biểu thị client identity. Không yêu cầu `username` tồn tại cho mọi token; policy phải phân biệt human-user token với machine/service token.

### 9.3. Token ID và proof ID khác nhau

Nếu access token response có `jti` thì đó thường là ID của **access token**. Với **DPoP**, proof JWT của **từng request** cũng có `jti` riêng để kiểm tra freshness/replay.

~~~text
Access token T1: token_jti = tok-7d2
Request 1 DPoP proof: proof_jti = proof-a10
Request 2 DPoP proof: proof_jti = proof-b11
~~~

Không lấy `token_jti` làm replay uniqueness key cho mọi request DPoP; một access token có thể được dùng hợp lệ nhiều lần, trong khi proof cho mỗi request phải thỏa freshness/replay policy.

## 10. Đọc `cnf`: metadata ràng buộc sender

AS có thể phát **sender-constrained access token**: chỉ bên chứng minh được sở hữu khóa/chứng chỉ tương ứng được sử dụng token. Metadata ràng buộc có thể có dạng `cnf` theo các profile liên quan, ví dụ DPoP (RFC 9449) và mTLS certificate-bound access token (RFC 8705).

### 10.1. DPoP key thumbprint

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "cnf": {
    "jkt": "example-public-jwk-thumbprint"
  }
}
~~~

RS phải xác minh **DPoP proof cho request** (ký đúng, `htm`, `htu`, `iat`/nonce, `ath`, `jti` replay) và đối chiếu key thumbprint proof với `cnf.jkt` từ AS.

**Chỉ thấy `cnf.jkt` trong introspection response không phải bằng chứng client đã trình proof.** Nếu RS bỏ qua DPoP header/validation, token bound có thể bị sử dụng như Bearer thường, làm mất sender-constraining.

### 10.2. mTLS certificate thumbprint

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "example-cert-sha256-thumbprint"
  }
}
~~~

RS cần đối chiếu thumbprint với **chứng chỉ client thực sự đã được xác thực** ở TLS trust boundary. Nếu TLS terminate tại gateway, RS phải có assertion nội bộ **được bảo vệ** hoặc kiểm tra tại gateway theo hợp đồng; không tin `X-Client-Cert` do caller tự gửi.

### 10.3. Nếu token bắt buộc có binding nhưng `cnf` vắng mặt?

~~~text
Endpoint Payments requires DPoP-bound token
AS response: active=true, scope=payments.charge
AS response: cnf missing

=> Không cho phép dùng như Bearer chỉ vì thiếu binding metadata.
~~~

Một policy an toàn phải yêu cầu **binding metadata hoặc bảo đảm tương đương được xác minh** trước khi cấp quyền. `OpaqueTokenIntrospector` mặc định cho Bearer opaque không tự thay thế DPoP/mTLS request-level proof validation; integration cần support đúng scheme và trust boundary.

### 10.4. Quyền riêng tư của metadata

`sub`, `client_id`, `aud`, `username`, certificate IDs hoặc key thumbprints có thể tiết lộ thông tin liên quan người dùng/tổ chức. AS nên **chỉ trả field RS caller cần**; RS không log toàn bộ response như một thói quen debug.

## 11. Cấu hình Spring Boot để đọc introspection response

Ví dụ một RS tên **Orders API**, AS cấp opaque token:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Đây là các thuộc tính dành cho **RS gọi introspection**. Secret lấy từ secret manager hoặc runtime environment, không đưa giá trị production vào repository.

Dependencies ví dụ dùng **Gradle Groovy DSL** và Spring Boot dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
~~~

Khi có cấu hình phù hợp, Spring Boot có thể tự cấu hình resource server để dùng introspection. Không nhất thiết phải tự gửi HTTP POST bằng `RestClient` cho từng controller.

### 11.1. Luồng mặc định trong Spring

~~~text
Incoming request:
  Authorization: Bearer ot_7e...example

Spring:
  1. Extracts Bearer token.
  2. Calls configured OpaqueTokenIntrospector.
  3. Introspector talks to AS and validates response.
  4. Builds OAuth2AuthenticatedPrincipal with attributes/authorities.
  5. Builds BearerTokenAuthentication.
  6. Places Authentication in SecurityContext.
  7. Runs route/method/business authorization checks.
~~~

**Không nên ghi giá trị token trong log** ở bất kỳ bước nào. Dùng request ID, AS result category, route template và duration là đủ cho đa số sự cố.

### 11.2. Khởi tạo introspector có chủ đích

Trong các phiên bản Spring Security hỗ trợ builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)`, có thể cấu hình explicit bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector() {
        return SpringOpaqueTokenIntrospector
            .withIntrospectionUri("https://auth.example.com/oauth2/introspect")
            .clientId("orders-rs-introspection")
            .clientSecret(System.getenv("ORDERS_RS_INTROSPECTION_SECRET"))
            .build();
    }
}
~~~

**Minh họa API cho các phiên bản có builder (ví dụ Spring Security 6.5+/7.x)**. Với project đang dùng phiên bản khác hoặc cách xác thực AS khác Basic, hãy dùng API/HTTP client phù hợp. Giá trị `System.getenv(...)` minh họa nguồn bí mật, không phải lời khuyên lưu secret trong biến môi trường mà không bảo vệ.

Khi tạo bean `OpaqueTokenIntrospector` riêng, nó có thể **thay bean mặc định** do Boot tạo; cần chắc chắn không tồn tại nhiều introspector beans không được chọn rõ trong cùng SecurityFilterChain.

## 12. Wrapper `OpaqueTokenIntrospector`: xác minh các claim bắt buộc

Khi AS–RS contract nói token của Orders **phải có issuer, audience và expiry cụ thể**, có thể wrap default introspector để xác minh sau khi delegate hoàn thành introspection.

### 12.1. Ví dụ Java tập trung kiểm tra token-level policy

~~~java
import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersTokenPolicyIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final URI expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public OrdersTokenPolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            URI expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh active và bảo vệ AS request.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Map<String, Object> attributes = principal.getAttributes();

        if (!matchesIssuer(attributes.get("iss"), expectedIssuer)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        if (!containsAudience(attributes.get("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        Object exp = attributes.get("exp");
        // Contract ví dụ: delegate chuẩn hóa exp thành Instant.
        if (!(exp instanceof Instant expiration)
                || !clock.instant().isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token policy validation failed");
        }

        Object nbf = attributes.get("nbf");
        if (nbf != null) {
            if (!(nbf instanceof Instant notBefore)
                    || clock.instant().isBefore(notBefore)) {
                throw new BadOpaqueTokenException("Token policy validation failed");
            }
        }

        // Để nguyên authorities mà delegate đã tạo.
        return principal;
    }

    private static boolean matchesIssuer(Object value, URI expected) {
        if (value instanceof URI uri) {
            return expected.equals(uri);
        }
        if (value instanceof String text) {
            return expected.toString().equals(text);
        }
        return false;
    }

    private static boolean containsAudience(Object value, String expected) {
        if (value instanceof String audience) {
            return expected.equals(audience);
        }
        if (value instanceof Collection<?> audiences) {
            return audiences.stream().allMatch(String.class::isInstance)
                && audiences.contains(expected);
        }
        return false;
    }
}
~~~

**Đọc kỹ giả định của code:** delegate là một implementation đáng tin đã kiểm tra `active`, response và thông tin AS; `exp`/`nbf` được normalization thành `Instant`. Nếu dùng delegate custom không thực hiện normalization này, **không được ép nhận một Number không kiểm soát**; phải thay code bằng converter có kiểm tra NumericDate, range và lỗi.

### 12.2. Những điều ví dụ thực hiện

1. Không tự parse opaque token.
2. Delegate cho Spring introspection implementation tin cậy.
3. Chỉ nhận issuer đã cấu hình.
4. Chỉ nhận audience đúng Orders.
5. Buộc response có `exp` dạng `Instant` và chưa hết hạn.
6. Nếu có `nbf`, token phải đến thời điểm được dùng.
7. Không tự nâng scope thành `ROLE_ADMIN` hay bỏ token-type binding.
8. Dùng lỗi xác thực token, không tạo principal “guest” khi policy thất bại.

### 12.3. Những điều ví dụ cố ý chưa giải quyết

- **Scope**: delegate/`SecurityFilterChain` và business layer kiểm tra; nếu custom mapping, cần validation riêng.
- **ACL/tenant ownership**: thường cần dữ liệu business của đơn hàng, nên nằm ở service layer.
- **DPoP proof/mTLS certificate binding**: cần dữ liệu request hoặc TLS peer và verifier ngoài token metadata.
- **`client_id` allowlist**: chỉ thêm nếu AS/RS contract có yêu cầu client gốc.
- **Cache/revocation events**: ví dụ không tự tạo cache.
- **Multi-issuer token routing**: ví dụ tin duy nhất `https://auth.example.com`.
- **Lỗi hạ tầng**: delegate ném lỗi introspection phải được giữ như một lỗi verification unavailable; không ép thành `BadOpaqueTokenException` để đánh dấu token revoked.

### 12.4. Wiring custom introspector vào Spring Boot

~~~java
import java.net.URI;
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TokenValidationConfiguration {

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector remote =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersTokenPolicyIntrospector(
            remote,
            URI.create("https://auth.example.com"),
            "https://api.example.com/orders",
            Clock.systemUTC());
    }
}
~~~

Đoạn code hoạt động theo **hợp đồng kiểu attributes của delegate** và phiên bản có API builder. Khi thực tế, đưa expected issuer/audience ra cấu hình được quản trị, không hardcode thành hằng cho multi-environment. Để tránh rò secrets, không log các đối số `clientSecret` hoặc raw `token`.

### 12.5. Khi nào cần custom `OpaqueTokenIntrospector`?

| Yêu cầu | Nơi xử lý đề xuất |
| --- | --- |
| Chỉ introspect active và map scope thông thường | Built-in introspector |
| Bắt buộc issuer/audience/expiry ở token level | Wrapper introspector như ví dụ |
| Map roles/tenant claims đã được xác minh | Custom introspector hoặc authentication converter theo version |
| Cần phân biệt user token và service token | Policy theo token metadata/AS contract |
| Cần quyết định quyền xem order cụ thể | Service-level ACL, method authorization |
| Cần anti-replay DPoP proof | DPoP-aware authentication/request validator + replay store |
| Cần kiểm tra mTLS-bound token | TLS client identity + token `cnf` binding validator |
| Cần cache kết quả xác minh | Caching wrapper có hard TTL/revocation semantics |

**Cẩn thận với chức năng của wrapper:** nếu introspector trả principal và Spring coi Authentication đã thành công, kiểm tra token-level quan trọng **không nên bị bỏ qua** ở một filter có thứ tự không bảo đảm.

## 13. Custom authorities: giữ đúng semantics của scope

Spring thường ánh xạ `scope` thành `SCOPE_*`. Nhưng một AS có thể dùng một claim extension `permissions` hoặc `roles`. Nếu muốn thêm authorities:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "permissions": ["ORDER_EXPORT"],
  "aud": ["https://api.example.com/orders"]
}
~~~

Bạn có thể viết một decorator:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthoritiesIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersAuthoritiesIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        List<GrantedAuthority> authorities =
            new ArrayList<>(principal.getAuthorities());

        Object permissions = principal.getAttribute("permissions");
        if (permissions instanceof Collection<?> values) {
            for (Object value : values) {
                if ("ORDER_EXPORT".equals(value)) {
                    authorities.add(
                        new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"));
                }
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities
        );
    }
}
~~~

**Điều kiện quan trọng:** `delegate` trong ví dụ phải là **introspector đã kiểm tra issuer/audience/expiry** hoặc wrapper này phải được đặt **sau** lớp token policy. Nếu dùng AS không xác thực đúng hoặc token sai audience, không được map `permissions` thành authority chỉ vì trường có trong JSON.

Không map bất kỳ chuỗi vai trò không biết tới thành admin; dùng **allowlist** và policy theo issuer/resource/tenant. Một ứng dụng có thể cần namespace `ROLE_*` cho role chuẩn hoặc `PERMISSION_*` cho business permissions; không đánh đồng cả hai với scopes do OAuth cấp.

### 13.1. Thứ tự các decorator

~~~text
Trusted remote AS introspector
      -> validates active, parses claims
      -> token policy (issuer, aud, exp, bindings)
      -> optional minimal/allowlisted authorities mapping
      -> OAuth2AuthenticatedPrincipal
      -> Authentication
      -> request/record authorization
~~~

**Thứ tự này là một kiến trúc gợi ý.** Có thể gộp các lớp trong cùng một custom implementation, nhưng phải bảo đảm **token-level validation trước khi cấp privileged authorities**, tránh một mapper biến JSON chưa tin cậy thành quyền.

### 13.2. Không mất authorities khi tạo principal mới

Anti-pattern:

~~~java
return new DefaultOAuth2AuthenticatedPrincipal(
    principal.getName(),
    principal.getAttributes(),
    List.of()    // vô tình bỏ mọi SCOPE_... authorities
);
~~~

Nếu muốn thêm quyền, hãy **bảo tồn** các authorities hợp lệ từ delegate rồi bổ sung trong allowlist. Nếu muốn **loại bỏ** quyền không phù hợp, phải áp policy chủ ý và kiểm thử route.

## 14. Đọc attributes ở Controller và Service mà không lộ token

Sau khi authentication thành công, Spring có thể expose `BearerTokenAuthentication` và `OAuth2AuthenticatedPrincipal`:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderIdentityController {

    @GetMapping("/api/me")
    public String currentSubject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        // Chỉ là ví dụ hiển thị tên subject; production cần privacy policy.
        String subject = principal.getAttribute("sub");
        return subject == null ? "unknown" : subject;
    }
}
~~~

Đoạn code minh họa access vào principal. Trong production, không nên phản hồi subject ID không cần thiết; nếu `sub` bị thiếu khi API yêu cầu user identity, **đừng tự coi caller là một user chung tên "unknown"** rồi cho phép đọc dữ liệu. Thay bằng contract validation hoặc từ chối chức năng yêu cầu user subject.

### 14.1. Đọc token attributes từ `BearerTokenAuthentication`

~~~java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

@GetMapping("/api/identity-info")
public Map<String, Object> identity(BearerTokenAuthentication auth) {
    // Chỉ minh họa API getTokenAttributes(); tránh trả toàn bộ map.
    Object clientId = auth.getTokenAttributes().get("client_id");
    return Map.of("client", clientId == null ? "unspecified" : clientId);
}
~~~

Trong ứng dụng thật, **không expose `getTokenAttributes()` đầy đủ** cho caller: có thể gồm `sub`, scopes, issuer, device metadata, key IDs, internal claims. Ví dụ cần import `Map` và chỉ chạy trên route đã xác thực; có thể áp response DTO được duyệt.

### 14.2. Không dùng `getName()` làm user identity toàn cầu

Spring thường dùng `sub` làm name khi có; nhưng `sub` phải được hiểu **trong phạm vi issuer và tenant/profile**. Hai issuer khác nhau đều có `sub=user-42` không nhất thiết cùng người.

Key identity có thể là:

~~~text
(trusted_issuer, tenant_or_realm, subject_id)
~~~

theo contract của hệ thống. Không dùng `username` hiển thị để quyết định quyền của đơn hàng nếu có thể đổi tên.

### 14.3. Không log principal attributes nguyên vẹn

~~~java
// Không phù hợp: có thể ghi PII và metadata nhạy cảm.
logger.info("principal={}", principal.getAttributes());

// Phù hợp hơn khi policy cho phép:
logger.info("auth success route={} result={} requestId={}",
    routeTemplate, "ACCEPTED", requestId);
~~~

Nếu security audit cần user/client IDs, log tại một pipeline riêng với **verified identifiers, minimum fields, access controls và retention**, không dump mọi introspection response vào access logs/APM.

## 15. Spring Security Servlet khác Reactive WebFlux

Đây là một lỗi kiến trúc thường gặp khi copy code:

| Servlet Spring MVC | Reactive Spring WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `HttpSecurity`/`SecurityFilterChain` | `ServerHttpSecurity`/`SecurityWebFilterChain` |
| `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |

Trong WebFlux, không gọi một HTTP client blocking bên trong reactive chain theo cách làm nghẽn event-loop. Sử dụng implementation reactive hoặc scheduler/adapter có chủ đích và đánh giá latency/backpressure.

Ví dụ chữ ký core:

~~~java
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class MyReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public MyReactiveIntrospector(ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token)
            .map(principal -> {
                // Áp policy đồng bộ, không được bỏ validation.
                return principal;
            });
    }
}
~~~

Ví dụ này chỉ minh họa **API reactive và điểm mở rộng**, chưa xác minh token-level policy. Với error mapping, `Mono.error(...)` phải được xử lý bằng security/error pipeline mà không đổi lỗi AS outage thành token inactive.

## 16. Phân loại exception: `BadOpaqueTokenException` và lỗi introspection

Spring Security có các exception liên quan đến introspection, ví dụ:

- `BadOpaqueTokenException`: token opaque không hợp lệ theo ngữ nghĩa của introspector.
- `OAuth2IntrospectionException`: loại lỗi cơ sở của xử lý introspection.

Các exceptions cụ thể và cách chuyển sang HTTP response có thể thay đổi theo phiên bản/cấu hình authentication entry point. Nhưng một yêu cầu kiến trúc không thay đổi:

**Token inactive, request caller không được AS chấp nhận và AS không sẵn sàng là ba tình huống khác nhau.**

### 16.1. Bảng phân loại lỗi

| Nguồn và kết quả | Lý do kỹ thuật | Hướng xử lý |
| --- | --- | --- |
| HTTP 200, `active:false` | Token không active/AS không tiết lộ | Từ chối token; Bearer 401 thông thường |
| HTTP 200, `active:true` nhưng sai `aud`/`iss` | Token không đáp ứng policy RS | Từ chối xác thực ở ranh giới token |
| HTTP 200, `active:true` nhưng thiếu `scope` cần thiết | Token có thể authenticated nhưng không đủ authority | 403 `insufficient_scope` nếu authentication hợp lệ |
| AS HTTP 401 | Credential của RS caller sai/không hợp lệ | Fail closed, báo lỗi tích hợp, không tự kết luận token revoked |
| AS HTTP 403 | Caller không được introspect đối tượng/context | Fail closed, kiểm tra AS registration/permissions |
| AS HTTP 429 | AS rate-limited | Bounded backoff/circuit breaker, không trả quyền mặc định |
| AS HTTP 5xx | AS không thể xác minh | Fail closed, xử lý availability |
| DNS/TLS timeout/cert mismatch | Đường tin cậy RS→AS lỗi | Fail closed, không tắt TLS verification |
| JSON malformed/field type sai | Không có response đáng tin theo contract | Reject/verification failure, alert AS integration |
| Token-level business ACL sai | Authentication có thể hợp lệ, nhưng dữ liệu không thuộc quyền | 403/404 theo policy nghiệp vụ |

### 16.2. Vì sao không bọc mọi lỗi thành `BadOpaqueTokenException`?

Anti-pattern:

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    throw new BadOpaqueTokenException("Invalid token");
}
~~~

Đoạn này **che giấu AS outage, TLS, credential rotation failure và lỗi lập trình** dưới cùng nhãn “invalid token”. Client có thể tự refresh access token liên tục trong khi lỗi thật là RS không đăng nhập được vào AS. SRE không biết cần sửa network hay secret.

Với wrapper kiểm tra policy, chỉ tạo token-invalid exception khi **có kết quả đã xác minh nhưng không đạt điều kiện token**. Với lỗi AS transport/authorization, bảo tồn loại lỗi hoặc wrap trong exception **dependency verification unavailable** phù hợp cho error pipeline của ứng dụng; **không fail open**.

### 16.3. HTTP API response cho client

Token thật sự invalid:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

Không thể introspect vì AS outage:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 là lựa chọn minh họa ở tầng API**, không phải mã tự động được bảo đảm bởi Spring Security khi AS timeout. Phải cấu hình/kiểm thử exception translation tại security filter chain và reverse proxy nếu muốn có contract này.

### 16.4. Không rò thông tin AS trong message công khai

Không trả nguyên:

~~~json
{
  "error": "introspection failed with Basic secret super-secret",
  "token": "ot_real_token",
  "as_response": {"sub": "user-42", "scope": "payments.charge"}
}
~~~

Thay bằng mã lỗi chung cho client, còn logs nội bộ được scrub có request ID, service, upstream status, reason code, duration. AS introspection response có thể chứa dữ liệu người dùng; không dump trong exceptions.

## 17. Cache sau introspection: response đã đọc nhưng có thể cũ

Introspection đưa ra trạng thái **tại thời điểm AS xử lý yêu cầu**. Nếu RS cache kết quả `active:true`, nó giảm tải AS nhưng có thể bỏ lỡ một lần revoke xảy ra sau đó.

### 17.1. Ví dụ revoke và positive cache

~~~text
10:00:00 Orders RS introspect T1 -> active=true.
         Cache positive metadata trong 20 giây.

10:00:05 AS revoke T1.
10:00:06 AS introspection mới -> active=false.

10:00:10 RS vẫn còn cached active=true.
         Nếu policy chấp nhận positive cache, request có thể qua.

10:00:20 Cache TTL hết; RS gọi AS -> active=false.
         Request bị từ chối.
~~~

**Revoke tại AS không đồng nghĩa mọi RS ngừng chấp nhận tức thời** nếu có caches. Thời gian này phải nằm trong revocation propagation SLO được chấp nhận.

### 17.2. Công thức giới hạn cache TTL

Một chính sách minh họa:

\[
TTL=\max\left(0,\min(TTL_{\text{policy}},exp-now-\delta)\right)
\]

Trong đó `δ` là clock safety margin hợp lý.

~~~text
max_positive_ttl = 15 s
exp - now = 7 s
safety_margin = 2 s

cache_ttl = max(0, min(15, 7-2)) = 5 s
~~~

Nếu token chỉ còn 7 giây tới `exp`, đừng cache `active:true` 15 giây.

### 17.3. Những điều cần biết về cache trong Spring

Chỉ cấu hình:

~~~yaml
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri: https://auth.example.com/oauth2/introspect
~~~

**không tự bảo đảm** bạn đã có một cache positive TTL như mong muốn. Hãy kiểm tra phiên bản/framework và các custom wrappers, gateway/proxy hoặc service caches thực tế.

Nếu tự viết caching `OpaqueTokenIntrospector`, cần:

- Cache **chỉ kết quả đã được AS/validator xác minh**.
- Giữ `OAuth2AuthenticatedPrincipal` cùng attributes/authorities tương ứng nhưng tối thiểu hóa dữ liệu.
- Context key gồm issuer/RS caller/audience/tenant nếu response có thể khác theo caller.
- Hard TTL không vượt `exp`; không sliding-extend `active:true` khi cache hit.
- Invalidation khi AS revoke nếu hệ thống cần propagation nhanh.
- Không cache AS 401/500/timeout thành token `active:false`.
- Không lưu raw token trong logs/metrics/cache names dễ quan sát.

### 17.4. Pseudocode caching wrapper

~~~text
function introspect_cached(raw_token, trusted_context):
    cache_key = keyed_fingerprint(
        trusted_issuer, rs_identity, expected_audience, raw_token
    )

    entry = cache.get(cache_key)
    if entry is valid and entry.hard_expiry > trusted_clock_now():
        return entry.verified_principal

    principal = validating_introspector.introspect(raw_token)
    expiry = verified_token_expiry(principal)
    cache_ttl = bounded_positive_ttl(expiry, policy, clock_margin)

    if cache_ttl > 0:
        cache.put(cache_key, principal, ttl=cache_ttl)
    return principal
~~~

**Không coi đây là Java code chạy ngay.** Cần xử lý races, eviction, cache serialization/cross-version, revoke invalidation và availability. Nếu chính sách RS bắt buộc truy vấn trạng thái mới mỗi lần, **không dùng positive cache** chỉ để tăng throughput.

### 17.5. Response `active:false` và negative caching

Negative caching có thể giúp giảm tải từ token giả, nhưng cần TTL ngắn, quota và bảo đảm không nhầm timeout/AS 500 với inactive. Ngoài ra, multi-region AS replication có thể gây token vừa cấp chưa xuất hiện ở một replica; cache âm quá lâu có thể làm client hợp lệ bị từ chối.

**Chỉ cache kết quả `active:false` khi đó là câu trả lời hợp lệ từ AS**, với TTL và trade-offs được chấp thuận.

## 18. Hiệu năng và khả năng chịu lỗi khi đọc response

Một opaque token thường đòi hỏi network round-trip tới AS, trừ khi dùng cache hoặc một cơ chế state lookup tin cậy khác.

### 18.1. Ngân sách latency minh họa

Giả sử trên một môi trường thử nghiệm:

| Thành phần | Độ trễ giả định |
| --- | ---: |
| Parse Bearer header | 0.2 ms |
| HTTP RS→AS + AS token lookup | 18 ms |
| JSON parse + principal/authority mapping | 0.8 ms |
| Kiểm tra issuer/aud/exp | 0.2 ms |
| Route/ACL check | 1.5 ms |
| **Phần liên quan authz/verification** | **20.7 ms** |

Những số này **chỉ để minh họa phương pháp đo**, không phải benchmark chính thức. Production còn phụ thuộc network RTT, AS database, TLS connections, cache hit, JVM GC và tải.

### 18.2. Các timeout phải hữu hạn

Không để:

~~~text
HTTP introspection call hangs indefinitely
    -> servlet threads exhausted
    -> all protected endpoints degraded
~~~

Nên cấu hình connection/read timeout phù hợp SLO, quản lý connection pool, bounded retries và circuit breaker. Cấu hình API cụ thể khác theo phiên bản Spring/HTTP client; không nên dựa vào default timeout không được kiểm chứng ở môi trường production.

### 18.3. Retries không phải miễn phí

Khi AS timeout:

- Retry ngay liên tục có thể làm AS quá tải.
- Một AS 401 do RS client secret sai **không được chữa bằng retry**, chỉ gây 401 storm.
- Backoff/jitter chỉ áp cho lỗi có cơ hội phục hồi, với giới hạn tổng thời gian.
- Không gửi raw token sang **AS endpoint khác không đáng tin** để “thử xem”.

### 18.4. Cache giúp availability có giới hạn

Khi AS outage:

~~~text
Case A: cache positive còn hạn + same issuer/caller/audience
        -> có thể dùng theo policy nếu được cho phép.

Case B: không cache hoặc cache hết hard TTL
        -> fail closed, không cấp Authentication.

Case C: only stale result expired 5 minutes ago
        -> không dùng để vượt qua outage.
~~~

**Fail closed** là không cho truy cập khi thiếu bằng chứng xác minh bắt buộc; nó không nhất thiết là “trả 401 invalid token cho mọi sự cố”. Cần phân biệt lỗi hạ tầng để client và SRE phản ứng đúng.

### 18.5. HA và sự phụ thuộc RS→AS

Phân tích:

- AS có nhiều instances/regions và consistency của token state thế nào?
- Replica đã thấy revoke chưa?
- Introspection caller credentials đã được provision tại mọi AS replica chưa?
- Load balancer có chuyển sang một AS khác issuer/tenant trái policy không?
- Rate limit/circuit breaker có bảo vệ AS khỏi traffic burst không?
- Cache TTL có làm hỏng revocation SLO không?
- Restore backup có thể làm revoked token active lại không?

**Đọc response đúng là điều kiện cần, nhưng trạng thái mà response mô tả phải được AS duy trì nhất quán** nếu hệ thống muốn phân quyền đáng tin qua nhiều vùng.

## 19. Observability và privacy khi introspect opaque token

Một response introspection có thể mang metadata **nhạy cảm**: subject, client ID, audience, scope và key/cert binding. Nếu in response đầy đủ vào APM, security audit hoặc log, đội vận hành có thể vô tình tạo một kho lịch sử hành vi người dùng.

### 19.1. Mẫu log được kiểm soát

~~~json
{
  "event": "opaque.introspection.completed",
  "resource_server": "orders-api",
  "trusted_issuer_id": "commerce-as",
  "result": "active",
  "response_validation": "pass",
  "http_status": 200,
  "duration_ms": 19,
  "request_id": "req-901"
}
~~~

Không có raw `Authorization`, Basic secret, form `token`, raw response, subject email hay DPoP proof.

### 19.2. Error log đúng category

~~~json
{
  "event": "opaque.introspection.failed",
  "resource_server": "orders-api",
  "as": "commerce-as",
  "failure_class": "UPSTREAM_AUTHENTICATION",
  "upstream_status": 401,
  "duration_ms": 28,
  "trace_id": "t-75a"
}
~~~

**Không log token prefix/suffix, plain token SHA-256 hoặc toàn bộ `principal.getAttributes()` mặc định**. Nếu cần liên kết sự kiện theo token, dùng token ID nội bộ hoặc fingerprint HMAC có khóa và retention riêng, cân nhắc quyền riêng tư.

### 19.3. Metrics gợi ý

| Metric | Mục đích |
| --- | --- |
| `introspection_result_total{result}` | Active/inactive, không gộp lỗi AS |
| `introspection_http_status_total{status}` | Phát hiện AS 401/429/5xx |
| `introspection_latency_seconds` | Theo dõi p95/p99 và SLO |
| `introspection_cache_hit_ratio` | Đánh giá cache policy |
| `introspection_policy_reject_total{reason}` | Sai issuer/audience/exp/binding |
| `as_caller_auth_error_total` | RS client credentials sai/expired |
| `revocation_visibility_lag_seconds` | Đo propagation đến từng RS |

Các tên là **gợi ý thiết kế**, không phải Spring metrics bắt buộc. Labels nên là những categories/IDs đã được phê duyệt; tuyệt đối không dùng raw token, email, subject IDs hoặc full introspection JSON làm nhãn metric.

### 19.4. Error response không lộ lý do AS nội bộ

Nếu AS trả `active:false`, client không có quyền mặc định biết đó là token unknown, bị revoke vì nghi gian lận, user bị khóa hay RS caller bị thiếu quyền xem. API nên trả lỗi tối thiểu theo Bearer semantics; an ninh nội bộ xử lý reason codes từ AS audit riêng nếu thực sự cần.

### 19.5. Tránh introspection không cần thiết trên public endpoints

Một request vào `/health` hoặc static/public route không nên tự gửi Bearer token đến AS nếu không cần. Cần xác định rõ SecurityFilterChain và route policies; nếu một client vô tình gửi credential vào endpoint public, hệ thống vẫn phải bảo vệ log/transport, không echo token.

Không tối ưu bằng cách tắt authentication toàn bộ khi có lỗi AS; chỉ những route thực sự public, có policy minh bạch mới được bypass.

## 20. Case study: Orders, Payments và những response dễ bị hiểu sai

### 20.1. Bối cảnh

Giả sử:

- AS: `https://auth.example.com` phát opaque access tokens.
- Orders RS: audience `https://api.example.com/orders`.
- Payments RS: audience `https://api.example.com/payments`.
- OAuth client `shop-web`: đăng nhập qua Authorization Code + PKCE.
- OAuth client `warehouse-worker`: dùng Client Credentials.
- Orders RS introspection caller: `orders-rs-introspection`.
- Payments RS introspection caller: `payments-rs-introspection`.
- Cả hai RS dùng Spring Security và có policy issuer/audience/expiry/ACL.

Các giá trị token, user IDs và timestamps dưới đây đều là **dữ liệu giả minh họa**.

### Trường hợp A — Token user hợp lệ tại Orders

Client gửi:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer T-orders
~~~

AS trả cho Orders:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Với thời điểm yêu cầu trước `exp`:

1. Introspector xác minh AS response và token-level policy.
2. Framework ánh xạ `scope=orders.read` thành authority `SCOPE_orders.read`.
3. Rule GET cần `SCOPE_orders.read` nên qua scope check.
4. `OrderService` kiểm tra `user-42` được xem **order 123**.

**Kết luận:** request chỉ được cho phép sau cả authentication và business authorization. `active:true` không bỏ qua ACL.

### Trường hợp B — Token bị revoke, AS vẫn HTTP 200

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Nếu một developer chỉ kiểm tra HTTP status:

~~~text
if response.status == 200:
    authenticated = true
~~~

thì **nguy hiểm**. Spring introspector đúng phải xử lý `active:false` như token invalid và không tạo principal. Không cần AS tiết lộ lý do revoke cho RS trong response inactive.

### Trường hợp C — Orders dùng credential introspection hết hạn

AS trả:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error": "invalid_client"}
~~~

Điều này có thể có nghĩa secret của `orders-rs-introspection` đã rotate hoặc registration bị disable. **Không kết luận T-orders bị revoke** và không để Orders thử xác thực token bằng prefix `T-`. RS fail closed, báo đúng lớp lỗi hạ tầng/caller authentication và vận hành sửa secret.

### Trường hợp D — Token dành cho Payments được gọi tại Orders

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.charge",
  "exp": 1893456000
}
~~~

AS có thể coi token active trong issuer. **Orders RS phải từ chối** vì `aud` không chứa Orders. Nếu chỉ kiểm tra `active` và client ID `shop-web`, Orders có thể chấp nhận nhầm token dành cho API khác.

### Trường hợp E — Scope có tên gần giống

~~~json
{
  "active": true,
  "scope": "orders.readonly",
  "aud": ["https://api.example.com/orders"]
}
~~~

Endpoint cần `SCOPE_orders.read`. Không dùng:

~~~text
if scopeString.contains("orders.read"):
    allow
~~~

vì `orders.readonly` **chứa chuỗi con** nhưng không phải cùng scope. Spring authorities mapping cần so **giá trị scope chính xác**.

### Trường hợp F — Timestamp bị nhầm milliseconds

Một client test tự tạo response:

~~~json
{"active": true, "exp": 1893456000000}
~~~

Nếu AS contract yêu cầu NumericDate, đây là giá trị đáng nghi do dùng milliseconds. Một validator dễ dãi có thể chấp nhận token kéo dài hàng chục nghìn năm. **Không tự diễn giải mọi số lớn thành timestamp hợp lệ**; kiểm tra range, thứ tự `iat/nbf/exp`, AS schema và policy expiry.

### Trường hợp G — Service token thiếu `username`

AS cấp token cho `warehouse-worker`:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.write",
  "exp": 1893456000
}
~~~

Token có thể thiếu `username` và `sub` theo AS contract. Đừng ép có username của con người khi grant là Client Credentials. Nếu Orders cần phân quyền service, phải có một client/service identity policy có thể tin được.

### Trường hợp H — DPoP metadata có nhưng không có proof

AS trả:

~~~json
{
  "active": true,
  "scope": "payments.charge",
  "cnf": {"jkt": "thumbprint-K1"}
}
~~~

Nếu endpoint Payments đòi DPoP nhưng client chỉ gửi:

~~~http
Authorization: Bearer T-bound
~~~

thì **không được chấp nhận** bằng cách chỉ đọc `active:true` và scope. Cần proof JWT của request, binding với K1 và replay protection theo RFC 9449.

### Trường hợp I — Positive cache còn hạn sau revoke

Orders cached `active:true` cho T-orders 20 giây. AS revoke tại giây thứ 5. Đến giây thứ 10, nếu cache vẫn hợp lệ, RS có thể tạm chấp nhận theo policy cache.

Thiết kế phải:

- Đo revocation propagation.
- Có hard TTL không vượt `exp`.
- Tránh stale response hồi sinh cache sau revoke invalidation.
- Chọn TTL/invalidation phù hợp mức rủi ro.

### Trường hợp J — `sub=user-42` ở hai issuers

AS Commerce và AS Partner cùng trả `sub="user-42"`. Đây **không tự động là cùng người**. Identity trong ứng dụng có thể cần issuer/realm/tenant context. Nếu RS dùng `sub` đơn lẻ làm owner key toàn cục, dữ liệu có thể bị ghép sai.

### Trường hợp K — Client ID gốc bị nhầm với RS caller ID

~~~text
RS introspection credential: orders-rs-introspection
Response client_id: shop-web

Đúng: token được cấp cho shop-web; caller là Orders RS.
Sai: từ chối vì hai tên không bằng nhau, hoặc sửa RS để dùng secret shop-web.
~~~

Đây là lỗi phổ biến khi đọc response mà không hiểu **ai đang nói về ai**.

### Trường hợp L — AS timeout và không có cache tin cậy

RS gọi AS nhưng kết nối timeout. Không có một `OAuth2AuthenticatedPrincipal` đã được xác minh mới. Không thể cho qua vì:

~~~text
token startsWith("ot_") == true
~~~

Opaque token không có cấu trúc mà RS có thể dùng để kiểm chứng. Cần fail closed và phân loại lỗi availability đúng với client/SRE.

### 20.2. Bài học tổng hợp

| Hiện tượng | Tầng cần quyết định |
| --- | --- |
| HTTP 200 + `active:false` | Introspection validity, không tạo principal |
| AS 401 từ RS caller | Credential/transport integration |
| `aud` sai | Token-level policy |
| `scope` không khớp | Route/method authorization |
| User không sở hữu order | Business ACL |
| DPoP `cnf` có mà thiếu proof | Sender-constrained request authentication |
| Cache positive stale | Revocation/availability design |
| Thiếu `username` ở machine token | Client grant/identity contract |

**Không có một field JSON nào thay tất cả các tầng bảo mật còn lại.**

## 21. Unit tests cho custom `OpaqueTokenIntrospector`

Với wrapper kiểm tra issuer/audience/expiry ở phần 12, có thể test **không cần gọi AS thật** bằng cách tạo một delegate giả trả principal đã xác minh.

### 21.1. Test helper giả lập principal

Ví dụ dùng JUnit 5, Java 17+ và những class Spring Security tương ứng:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersTokenPolicyIntrospectorTest {

    private static final String ORDERS =
        "https://api.example.com/orders";

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private final Clock clock =
        Clock.fixed(NOW, ZoneOffset.UTC);

    private OpaqueTokenIntrospector wrap(Map<String, Object> claims) {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                claims,
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
            );

        return new OrdersTokenPolicyIntrospector(
            delegate,
            URI.create("https://auth.example.com"),
            ORDERS,
            clock
        );
    }

    @Test
    void acceptsExpectedIssuerAudienceAndFutureExpiration() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of(ORDERS),
            "exp", NOW.plusSeconds(60)
        ));

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("fake-test-token");

        assertNotNull(principal);
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of("https://api.example.com/payments"),
            "exp", NOW.plusSeconds(60)
        ));

        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("fake-test-token"));
    }

    @Test
    void rejectsExpiredToken() {
        OpaqueTokenIntrospector introspector = wrap(Map.of(
            "iss", URI.create("https://auth.example.com"),
            "aud", List.of(ORDERS),
            "exp", NOW.minusSeconds(1)
        ));

        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("fake-test-token"));
    }
}
~~~

**Giới hạn test:** delegate giả ở trên **không kiểm tra `active` và không gọi AS**. Mục tiêu chỉ là unit-test wrapper policy, không chứng minh Spring HTTP introspection integration đã an toàn. Test này cần class `OrdersTokenPolicyIntrospector` từ phần 12 trong cùng module test/classpath.

### 21.2. Test delegate ném lỗi

Một test bổ sung nên xác nhận wrapper **không đổi AS outage thành “token invalid”**:

~~~java
OpaqueTokenIntrospector failingDelegate = token -> {
    throw new OAuth2IntrospectionException("AS unavailable");
};

OpaqueTokenIntrospector introspector =
    new OrdersTokenPolicyIntrospector(
        failingDelegate,
        URI.create("https://auth.example.com"),
        "https://api.example.com/orders",
        Clock.systemUTC()
    );

assertThrows(OAuth2IntrospectionException.class,
    () -> introspector.introspect("fake-test-token"));
~~~

Ví dụ cần import `OAuth2IntrospectionException` và JUnit assertions, và chỉ kiểm tra **exception propagation** của wrapper. Để test HTTP mapping, cần integration test của SecurityFilterChain/entry point.

### 21.3. Test bằng mock AS endpoint

Một kiểm thử integration:

~~~text
Given:
  Orders RS uses client-id=orders-rs-introspection-test
  Mock AS registered caller=test ID + test secret

When:
  Send GET /api/orders/123 with Bearer fake-T1

Then:
  Mock AS receives HTTPS/HTTP test transport POST /introspect
  Request has caller credential correct for the mock AS
  Form contains token=fake-T1
  Response active=true, aud=Orders, scope=orders.read
  Orders endpoint proceeds to business ACL.
~~~

Trong test, có thể dùng server mock/isolated HTTP client; **đừng ghi Basic credential hoặc fake token dưới dạng raw HTTP dump lên CI logs**. Với production, yêu cầu TLS đúng; mock HTTP local trong test chỉ chấp nhận khi cách ly và không dùng credentials thật.

## 22. Ma trận kiểm thử response theo RFC 7662 và Spring Security

| Test | Introspection response/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Active đúng kiểu | `{"active":true}` và contract phù hợp | Có thể tạo principal |
| Inactive | `{"active":false}` | Không tạo Authentication |
| Active chuỗi | `{"active":"true"}` | Strict-contract test nhận biết sai kiểu |
| Active số | `{"active":1}` | Không xác thực |
| Active null | `{"active":null}` | Không xác thực |
| Thiếu active | `{"scope":"orders.read"}` | Không xác thực |
| JSON malformed | Invalid JSON body | Fail closed |
| HTTP 200 nhưng HTML | Sai content contract | Không tạo principal |
| AS 401 | RS credential sai | Không coi token revoked; báo integration error |
| AS 403 | Caller không được quyền introspect | Fail closed |
| AS 429 | Rate limited | Bounded retry/backoff; không cấp quyền |
| AS 5xx | Outage | Fail closed theo cache policy |
| TLS certificate sai | SSL verification fail | Không tắt certificate verification |
| AS redirect sang host lạ | 302 khác origin | Không gửi token/Basic secret sang origin không tin |
| Unknown opaque token | AS trả inactive | Không dùng token prefix làm validation |
| Token revoked | AS trả inactive | Từ chối |
| Token expired nhưng AS trả active | `exp<=now` khi contract yêu cầu | Wrapper phải từ chối |
| Missing exp | Không có `exp` | Theo policy field bắt buộc; không cache vô hạn |
| Exp kiểu string | `"exp":"1893456000"` | Normalize có contract hoặc từ chối |
| Exp milliseconds | Số 13 chữ số thay seconds | Không tự chấp nhận thời hạn phi thực tế |
| Exp overflow | NumericDate ngoài phạm vi | Không crash, từ chối an toàn |
| Nbf tương lai | `nbf>now` | Từ chối theo policy |
| Iat tương lai | `iat>now+skew` | Kiểm tra consistency theo contract |
| Audience single string | `aud="Orders"` | Normalize/check chính xác |
| Audience string array | `aud=["Orders","OrdersAdmin"]` | Chấp nhận Orders nếu đúng expected |
| Audience sai | `aud=["Payments"]` | Từ chối tại Orders |
| Audience substring collision | `aud=["OrdersEvil"]` | Không so contains |
| Audience thiếu | Không có `aud` | Contract riêng, không mặc định all |
| Issuer đúng | `iss=trusted` | Có thể tiếp tục policy |
| Issuer sai | `iss=attacker-AS` | Từ chối |
| Issuer prefix collision | `https://auth.example.com.evil` | Từ chối |
| Issuer thiếu khi bắt buộc | Không có `iss` | Từ chối theo contract |
| Scope đúng | `scope="orders.read"` | Có `SCOPE_orders.read` |
| Scope nhiều giá trị | `scope="orders.read orders.write"` | Map đúng từng authority |
| Scope gần giống | `scope="orders.readonly"` | Không có `SCOPE_orders.read` |
| Scope thiếu | Không có field `scope` | Không tự cấp quyền |
| Scope attribute normalized | Collection thay vì raw String | Code không ép `(String)` mù quáng |
| Client_id token gốc khác caller RS | `shop-web` vs `orders-rs-introspection` | Không coi là sai |
| Client_credentials thiếu username | Không có `username` | Token loại service xử lý theo policy |
| Sub trùng giữa issuers | `user-42` ở AS-A và AS-B | Identity includes issuer/tenant |
| Unknown custom role | `roles=["SUPERUSER"]` | Không tự cấp admin quyền |
| Custom role allowlist | `permissions=["ORDER_EXPORT"]` | Map đã phê duyệt |
| DPoP cnf present, proof missing | `cnf.jkt` nhưng request Bearer thuần | Từ chối nếu binding là bắt buộc |
| DPoP key mismatch | Proof K2, token bound K1 | Từ chối |
| mTLS cert mismatch | `cnf.x5t#S256` không khớp peer | Từ chối |
| Revocation cache TTL | AS revoked, cache positive còn TTL | Đo propagation và không vượt SLO |
| Cache quá exp | Entry TTL > token expiry | Không chấp nhận |
| Cache cross-audience | Orders result tái sử dụng ở Payments | Không chấp nhận |
| Cache stale after revoke event | Response cũ đến sau invalidation | Không cache lại active cũ |
| Async/timeout | AS không trả kịp | Fail closed, bounded timeout |
| HTTP error translation | AS outage | Không báo token invalid sai ngữ nghĩa |
| Token raw in logs | HTTP/exception/trace captures | Không log token/Basic secret/response |
| Unauthorized RS caller | Credential introspection sai | AS không tiết lộ metadata |
| ACL failed after authentication | User không sở hữu order | Deny 403/404 theo policy |
| Servlet/Reactive mismatch | WebFlux dùng blocking introspector | Test phát hiện blocking/event-loop problem |

**Ưu tiên test:** response inactive, issuer/audience, exp, scope mapping, caller-auth failure, cache revocation, malformed JSON và sender-constrained binding. Các ca này bắt được lỗi “đã parse JSON thành công nhưng vẫn xác thực sai”.

## 23. Troubleshooting: triệu chứng, nguyên nhân và cách xác minh

### 23.1. Mọi token đều báo 401 sau deploy

Không kết luận ngay rằng tất cả access tokens đã hết hạn.

**Kiểm tra theo thứ tự:**

1. AS có trả HTTP 401/403 **khi RS gọi introspection** không?
2. `introspection-uri` có thuộc đúng AS/environment không?
3. `client-id`/`client-secret` của RS còn hợp lệ theo AS registration không?
4. TLS truststore/SNI/hostname có phù hợp không?
5. AS response có `active:false` thật hay lỗi HTTP khác?
6. Token đang thử có issuer/audience/scope đúng RS không?
7. Custom wrapper có đang kỳ vọng `exp` là `Long` trong khi delegate trả `Instant` không?
8. Một instance/region có chạy cấu hình cũ sau rotation không?

**Không bật HTTP wire logging in Basic secret/token** trong production để chẩn đoán. Dùng sanitized status/reason codes và fake token test ở môi trường cách ly.

### 23.2. HTTP 200 từ AS nhưng Spring vẫn trả 401

Các nguyên nhân hợp lệ:

- `active:false` trong JSON.
- `active` thiếu hoặc JSON sai định dạng.
- Custom issuer/audience/expiry validator từ chối.
- AS trả `active:true` nhưng dữ liệu thời gian không hợp đồng.
- Bound token thiếu request-level proof/cert khi policy bắt buộc.
- Framework converter/exception bị lỗi kiểu dữ liệu.

**Chỉ nhìn HTTP status chưa đủ.** Cần kiểm tra kết quả đã được scrubbed và contract field types, không ghi raw token vào logs.

### 23.3. Spring trả 403 dù token đã active

Khả năng:

- Thiếu `SCOPE_orders.read`, scope string khác ký tự hoặc prefix sai.
- `hasRole(...)` được dùng khi token chỉ có `SCOPE_*` authorities.
- Business ACL từ chối user/tenant/record.
- Method Security khác route-level rules.
- Custom authority mapper vô tình bỏ scopes hoặc gắn sai prefix.

**403 không nhất thiết là introspection failure.** Xác minh Authentication đã được tạo và route/business policy đang áp điều kiện nào; log reason code, không dump principal đầy đủ.

### 23.4. `ClassCastException` ở `getAttribute("exp")`

Spring có thể chuẩn hóa `exp` thành `Instant`, còn code đã viết:

~~~java
Long exp = principal.getAttribute("exp");
~~~

Điều này không an toàn nếu runtime attribute là `Instant`. Cần dùng accessors/types theo phiên bản, hoặc một converter đã được kiểm thử. **Không “sửa” bằng cách gọi `toString()` rồi parse vô điều kiện**, vì malformed claims có thể gây lỗi/cho qua sai.

### 23.5. Scope response là String, principal attribute là List

Nếu response của AS:

~~~json
{"active": true, "scope": "orders.read orders.write"}
~~~

nhưng `principal.getAttribute("scope")` trả `List<String>`, đó có thể là **normalization chủ ý** của Spring, không phải AS đã trả JSON sai.

Mục đích downstream thường là kiểm tra `principal.getAuthorities()` hoặc type-aware attributes. Đừng để code bám vào **cấu trúc raw wire JSON** khi interface đã trả **domain object normalized**.

### 23.6. Một lần revoke vẫn còn vài request 200

Cần kiểm tra:

- RS có positive introspection cache không?
- Gateway/service mesh có authentication cache không?
- Hard TTL đã vượt `exp` hoặc sliding extend chưa?
- Event invalidation có tới mọi pod/region chưa?
- AS replica có stale token state hoặc restore rollback không?

Không chỉ tăng tốc `OpaqueTokenIntrospector` để chữa revocation lag; vấn đề thường là **cache state propagation**.

### 23.7. AS active=true nhưng thiếu `aud`

Nếu API yêu cầu audience checking, cần xem **AS–RS contract**. Một AS có thể thực hiện caller-aware filtering và bảo đảm `active:true` chỉ khi token thuộc RS caller, nhưng nếu **chưa chứng minh** điều đó thì RS phải yêu cầu metadata `aud` hoặc từ chối.

**Không mặc định mọi token cùng issuer đều dùng được ở mọi RS.**

### 23.8. JWT được introspect có khác opaque token không?

RFC 7662 **có thể introspect cả token có cấu trúc như JWT**, không chỉ opaque strings. Tuy nhiên:

- Nếu RS chỉ sử dụng introspection, AS vẫn là nguồn trạng thái/token metadata trong luồng này.
- Nếu RS vừa tự xác minh JWT chữ ký/claims vừa introspect, phải xác định **quy tắc hợp nhất kết quả**, issuer/audience consistency và revocation behavior.
- Không parse JWT payload từ token opaque chỉ vì nó có dấu chấm hoặc prefix quen thuộc.
- Không thay caller authentication/AS authorization bằng một JWT header/payload chưa được xác minh.

**Token format** và **cách RS xác minh token** là hai lựa chọn liên quan nhưng không đồng nhất.

### 23.9. Tóm tắt troubleshooting theo tầng

| Triệu chứng | Tầng nên điều tra trước |
| --- | --- |
| AS HTTP 401/403 | RS introspection client authentication/authorization |
| AS HTTP 200 + inactive | Token state/AS policy |
| AS HTTP 200 + active nhưng RS 401 | Claims conversion/token-level policy |
| RS 403 với authenticated principal | Scope/method/ACL policy |
| AS timeout/TLS | Network/AS availability, truststore |
| Runtime type error | Spring version/claim normalization |
| Cache stale sau revoke | TTL/invalidation/replication |
| DPoP-bound token bị nhận như Bearer | Binding validation integration |

## 24. Checklist production: đọc response introspection đúng và an toàn

### 24.1. Kết nối RS–AS và response contract

1. **AS trust:** `introspection-uri` lấy từ trusted configuration, không từ input/token prefix?
2. **Caller authentication:** RS có client ID và secret/cert/key đúng phương thức AS hỗ trợ?
3. **Caller authorization:** AS giới hạn introspection theo issuer/audience/tenant hoặc resource policy phù hợp?
4. **TLS:** Kết nối dùng TLS, xác minh hostname/certificate, không forward secret qua redirect lạ?
5. **POST form:** Token được gửi đúng contract RFC 7662, không đưa secret vào URL?
6. **HTTP status:** Phân biệt AS HTTP 200 với HTTP 401/403/429/5xx và timeout?
7. **Boolean active:** Chỉ cấp Authentication khi có `active:true` đáng tin, không dựa vào HTTP 200?
8. **Inactive privacy:** AS không trả metadata thừa khi `active:false`?
9. **Malformed response:** JSON sai/kiểu sai/missing required claims không bị silently accepted?
10. **Contract:** Có ghi rõ claim nào bắt buộc cho RS này dù RFC 7662 cho tùy chọn?

### 24.2. Claims và authorities

11. **Issuer:** `iss` được so với expected issuer từ cấu hình, không `startsWith` domain?
12. **Audience:** `aud` chứa đúng expected resource, so giá trị nguyên vẹn, không substring?
13. **Time:** `exp/iat/nbf` hiểu đúng NumericDate seconds và type conversion sang `Instant`?
14. **Expiry:** Token đã `now >= exp` không được chấp nhận dù response/cached data còn true?
15. **Scope mapping:** `scope` map chính xác thành `SCOPE_*` authorities, không dùng `ROLE_*` sai?
16. **Scope missing:** Không tự cấp quyền khi thiếu scope cần thiết?
17. **Custom claims:** Roles/permissions được allowlist và chỉ lấy từ principal đã xác minh?
18. **Principal identity:** `sub` được hiểu trong issuer/tenant context, không dùng username làm khóa vĩnh viễn?
19. **Client identity:** `client_id` của token không nhầm với ID của RS khi gọi introspection?
20. **Machine tokens:** Không bắt buộc `username`/human `sub` cho mọi service token nếu contract không yêu cầu?
21. **Token type/binding:** DPoP/mTLS sender constraints có request-level validation riêng, không coi `cnf` là đủ?
22. **Business authorization:** ACL/tenant/owner được kiểm tra ngoài `active` và scope?

### 24.3. Spring Security integration

23. **Interface:** Custom class thực thi đúng `OpaqueTokenIntrospector` hoặc reactive counterpart cho stack?
24. **Delegate:** Có dùng AS-backed introspector hoặc token store đã được xác minh làm nguồn tin cậy?
25. **Contract of return:** Invalid token phải ném lỗi; không trả principal ẩn danh để “cứu” request?
26. **Auto-config:** Custom bean không vô tình bị bean/filter chain khác bỏ qua?
27. **Normalization:** Code không giả định raw JSON types của `scope, exp, aud, iss` khi đọc principal attributes?
28. **Authorities:** Custom mapper bảo toàn/thu hẹp quyền chủ ý, không cấp roles tùy tiện?
29. **SecurityContext:** Controller chỉ đọc verified principal trên protected routes?
30. **Servlet/Reactive:** Không dùng blocking introspector trên WebFlux event-loop?
31. **Version:** Đã đối chiếu API builder/converter/exception mapping với Spring Security version triển khai?

### 24.4. Cache, lỗi, privacy và vận hành

32. **Positive cache:** Hard TTL hợp lệ, không vượt `exp` và không kéo dài vô hạn khi AS outage?
33. **Caller context:** Cache partition theo issuer/RS/audience/tenant nếu policy yêu cầu?
34. **Revocation:** Có đo visibility lag từ AS đến RS/caches và đáp ứng SLO?
35. **Negative cache:** Không ghi AS 401/500/timeout thành `active:false` có TTL dài?
36. **Fail closed:** Khi không có kết quả xác minh đáng tin, không cấp Authentication?
37. **Error mapping:** Client có thể phân biệt token invalid và service verification unavailable theo contract?
38. **Timeout/retry:** AS introspection có deadline, bounded retries và circuit breaker đúng lỗi?
39. **Monitoring:** HTTP status AS, active/inactive, policy reject, cache hit và latency được đo riêng?
40. **Logging:** Không log raw token, Basic secret, form body, raw introspection response hoặc principal attributes tràn lan?
41. **PII minimization:** Chỉ giữ `sub/username/aud/scope` và dữ liệu riêng tư khi thật sự cần?
42. **Testing:** Có unit test wrapper, integration mock AS và negative tests đúng đường production?
43. **Incident:** Khi secret/opaque token lộ, có revoke/rotate và kiểm tra RS cache propagation?
44. **Ownership:** Có owner cho AS contract, Spring config, credential rotation, mapper và cache policy?

## 25. Kết luận

**Đọc introspection response** không chỉ là parse JSON rồi gán `authenticated=true`. Đó là việc biến **kết quả được AS xác thực và phân quyền** thành một principal/authorities có thể sử dụng **đúng ngữ nghĩa** tại Resource Server.

Những nguyên tắc then chốt:

- **HTTP 200 ≠ token hợp lệ.** Chỉ `active:true` từ nguồn tin cậy mới có thể là bước đầu của xác thực; `active:false` dù HTTP 200 vẫn phải từ chối token.
- **`OpaqueTokenIntrospector` trả `OAuth2AuthenticatedPrincipal` khi đã xác minh token**. Trong Spring, `scope` thường được ánh xạ thành `SCOPE_*` authorities và principal attributes có thể được chuẩn hóa kiểu.
- **`aud`, `iss`, `exp` và metadata binding** phải được xác minh theo AS–RS contract khi được yêu cầu; field optional của RFC không phải giấy phép bỏ trống ranh giới tin cậy.
- **Authentication khác authorization.** Token active và có scope không cho phép user đọc/sửa bản ghi của tenant khác; cần ACL nghiệp vụ.
- **AS 401/timeout ≠ `active:false`**. Một lỗi caller credential hoặc mạng phải fail closed và được chẩn đoán như lỗi xác minh, không báo nhầm token revoked.
- **Cache không làm token sống thêm**. Hard TTL không vượt `exp`, có chiến lược revocation/invalidation và không dùng kết quả của RS này để cấp quyền RS khác.
- **Không log token và metadata tùy tiện**. Cần event categories, request ID, latency, outcome đã được xác minh và retention giới hạn.

Một triển khai đúng có thể được mô tả bằng chuỗi:

~~~text
Trusted AS response
    -> active=true và claim types hợp lệ
    -> issuer/audience/time/binding đúng
    -> principal + authorities đã được xác minh
    -> route/method scopes đúng
    -> ACL cho đối tượng/tenant cụ thể
    -> allow/deny với audit tối thiểu
~~~

Đây là nền tảng để dùng opaque access token **an toàn, có khả năng thu hồi, có thể quan sát và chịu lỗi đúng mức** trong ứng dụng Spring Boot.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, `active`, claims tùy chọn, lỗi caller và caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, client authentication, access/refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, `invalid_token`, `insufficient_scope` và HTTP challenges.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): NumericDate, `aud`/`iss`/`sub`/`exp` để hiểu claim conventions.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh tokens và hiệu lực.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound `cnf.x5t#S256` và cách xác minh.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`/proof binding/replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security guidance, token theft/revocation/grant handling.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, default behavior, scope mapping, customizing authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface `introspect(String)` và principal return contract.
- [Spring Security — Reactive OAuth 2.0 Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` và WebFlux.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, YAML, environment variables và cấu hình an toàn theo environment.
