# Tránh nhầm tenant khi xác minh opaque access token trong hệ thống OAuth 2.0

## 1. Bài toán: token hợp lệ nhưng dữ liệu lại thuộc tenant khác

Một nền tảng SaaS quản lý đơn hàng có hai tổ chức:

- **Tenant A — Acme:** có order `A-42`.
- **Tenant B — Beta:** có order `B-81`.

User `alice` là nhân viên của Acme, gửi một opaque access token đến `orders-api`:

```http
GET /api/tenants/beta/orders/B-81 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_acme_user
Accept: application/json
```

Resource Server (RS) gọi Authorization Server (AS) qua **token introspection RFC 7662**. AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000,
  "tenant_id": "acme"
}
```

Đây là **token có hiệu lực cho orders-api**, nhưng token/identity đang được cấp theo **tenant Acme**, trong khi URL yêu cầu dữ liệu của **Beta**. Nếu controller chỉ kiểm `active:true` và `SCOPE_orders.read` rồi query:

```sql
-- SAI: ID không đi kèm ràng buộc tenant.
SELECT * FROM orders WHERE order_id = :order_id;
```

thì có thể trả về order của **Beta** cho user chỉ được phép ở **Acme**. Lỗi này thường được gọi là **cross-tenant data leak**, **tenant confusion** hoặc **broken object-level authorization (BOLA/IDOR)** tùy đường khai thác.

Bài **“Tránh nhầm tenant”** thuộc chương **Multi-tenant**, nằm trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: học OAuth 2.0 opaque access token, phân biệt JWT, introspection, scope, audience, expiration, revocation, cache và fault tolerance để xây hệ thống an toàn.

> **Thông điệp cốt lõi:** **Token hợp lệ không tự chứng minh quyền với tenant trong URL, hostname, header hoặc bản ghi được yêu cầu.** RS phải xác định **tenant đáng tin**, kiểm **membership/delegation/quyền theo tenant** và ràng buộc mọi truy vấn dữ liệu theo **tenant đã được ủy quyền**.

## 2. “Tenant” nghĩa là gì trong kiến trúc này?

**Tenant** là ranh giới phân chia dữ liệu, cấu hình, chính sách và/hoặc quyền truy cập của một khách hàng/tổ chức trong hệ thống nhiều khách hàng dùng chung hạ tầng.

Trong ví dụ:

| Thuật ngữ | Ví dụ | Vai trò |
| --- | --- | --- |
| Tenant | `acme`, `beta` | Phân vùng quyền và dữ liệu |
| Issuer | `https://auth.example.test` | AS có thẩm quyền phát token |
| Subject | `user-42` | Định danh chủ thể theo namespace issuer |
| OAuth Client | `shop-web` | Ứng dụng xin token |
| Resource Server | `orders-api` | API bảo vệ tài nguyên |
| Audience | `https://orders.example.test` | Resource mà token được cấp để dùng |
| Scope | `orders.read` | Quyền thao tác được cấp trong contract |
| Resource object | `order B-81` | Bản ghi cụ thể thuộc tenant Beta |
| Tenant membership | User có quyền ở Acme | Quan hệ user–tenant và quyền nghiệp vụ |

**Issuer không đồng nghĩa tenant**. Một AS có thể phát token cho **hàng trăm tenant**. Ngược lại, một tenant có thể tin nhiều issuers theo cấu hình federation. Vì vậy không thể tự suy `tenant_id = issuer`.

**Audience cũng không đồng nghĩa tenant**. `aud=orders-api` chứng minh token được cấp cho API orders, nhưng không nói user có quyền với **mọi tenant sử dụng API**.

**Scope cũng không đồng nghĩa tenant**. `orders.read` cho biết loại quyền thao tác, nhưng cần xác định **trong tenant nào và trên đối tượng nào**.

## 3. Ba ranh giới phải kiểm độc lập

Một request chỉ được xử lý khi vượt qua ba nhóm kiểm tra:

1. **Authentication/token validity:** access token có active, issuer tin cậy, audience đúng RS, chưa hết hạn, sender-binding (nếu có) hợp lệ?
2. **Tenant authorization:** chủ thể/Client có quyền làm việc trong **tenant mục tiêu**, với vai trò/delegation còn hiệu lực không?
3. **Object authorization:** bản ghi được truy vấn thực sự thuộc **tenant đã được ủy quyền** và người gọi có quyền với chính bản ghi/operation đó không?

```mermaid
flowchart TD
    C[Client: Bearer opaque access token] --> F[Spring Bearer token filter]
    F --> I[AS token introspection]
    I --> V{Token active, issuer, aud, exp, cnf OK?}
    V -- Không --> D[Reject unauthenticated]
    V -- Có --> T[Resolve requested tenant selector]
    T --> M{Verified tenant claim / membership / delegation OK?}
    M -- Không --> X[Reject tenant access]
    M -- Có --> O[Query with authorized tenant context]
    O --> P{Record belongs to tenant and subject has access?}
    P -- Không --> Y[Forbidden / Not found by policy]
    P -- Có --> A[Return scoped result]
```

**Chỉ đạt bước 1 là chưa đủ.** Nếu tenant được đưa vào `WHERE tenant_id = ...` nhưng lấy trực tiếp từ query/header chưa kiểm, lỗi vẫn tồn tại. **Tenant selector** và **tenant đã được xác thực/ủy quyền** phải được phân biệt rõ.

## 4. RFC 7662 có định nghĩa `tenant_id` bắt buộc không?

**Không.** RFC 7662 định nghĩa token introspection response, trong đó **`active` là field bắt buộc** trong response thành công. `iss`, `sub`, `aud`, `scope`, `client_id`, `exp`... là những field tùy chọn theo chuẩn, dù AS–RS contract có thể yêu cầu.

`tenant_id`, `org_id`, `organization`, `tenant_roles` thường là **extension metadata theo profile của AS**, không phải field tenant phổ quát bắt buộc bởi RFC 7662.

Ví dụ introspection cho **token giới hạn một tenant**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000,
  "tenant_id": "acme",
  "tenant_context_version": 12
}
```

Những câu hỏi contract phải trả lời:

- `tenant_id` là **ID ổn định** hay chỉ là tên hiển thị?
- Nó mô tả **tenant bị ràng buộc với token**, **tenant mặc định UI**, hay **tenant phát hành tài khoản**?
- Một token được phép làm việc với **một tenant** hay **nhiều tenant**?
- Tenant membership thay đổi trong khi token còn hiệu lực được phản ánh thế nào?
- AS có kiểm danh sách tenants mà RS introspection caller được phép biết không?
- Trường này có được **AS xác minh trước khi phát** hay lấy từ Client request chưa kiểm?

**Không dùng một field có tên giống `tenant_id` nhưng semantics không rõ** làm quyết định phân quyền. Cần hợp đồng có version và test negative cho missing/unknown/mismatched tenant.

## 5. Những nguồn tenant thường gặp: nguồn nào được tin?

| Nguồn | Ví dụ | Độ tin cậy ban đầu |
| --- | --- | --- |
| URL path | `/api/tenants/acme/orders` | **Selector do Client chọn**, chưa phải quyền |
| Subdomain | `acme.saas.example.test` | Có thể là selector qua host/proxy, phải xác thực mapping |
| Header | `X-Tenant-ID: acme` | **Không được tin** nếu Client tự gửi |
| Request body | `{"tenant_id":"acme"}` | **Không được tin** làm authorization source |
| Cookie/localStorage | `selectedTenant=acme` | UI preference, không phải bằng chứng quyền |
| AS introspection metadata | `tenant_id: acme` | Có thể tin **khi qua introspection + contract** |
| Trusted membership service | `user-42 ∈ acme` | Có thể tin sau service authentication, policy và freshness |
| Object database row | `orders.tenant_id=acme` | Nguồn của tenant ownership bản ghi |
| Gateway assertion | `X-Verified-Tenant` | Chỉ tin **nếu gateway thật sự xác minh**, xóa header giả, kênh protected |

Một **tenant selector không phải credential**. Nó có thể chọn dữ liệu mà user muốn làm việc, nhưng RS phải **kiểm user/Client có quyền với selector đó**.

Với hệ nhiều tenant và user có membership ở nhiều nơi, việc Client chủ động chọn tenant **có thể hợp lệ**. Sai lầm không nằm ở việc nhận `tenant_id` từ path, mà nằm ở **bỏ qua bước xác thực quyền đối với tenant đã chọn**.

## 6. Mẫu tốt: token bị ràng buộc với đúng một tenant

Một phương án đơn giản cho các API nhạy cảm là cấp **tenant-bound access token**:

```text
T_acme:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  tenant_id = acme

T_beta:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  tenant_id = beta
```

Hai token có thể thuộc **cùng user** nhưng là **hai authorization contexts khác nhau**. RS chỉ chấp nhận `GET /tenants/acme/...` với token có `tenant_id=acme`, và tương tự Beta.

Ưu điểm:

- Tenant được gắn với **token issuance/grant** theo AS policy.
- Giảm nguy cơ tenant selector bị thay trong một request.
- Dễ phân vùng cache theo token/audience/tenant.
- Quyền scope có thể hiểu rõ **trong tenant đã ràng buộc**.
- Khi đổi tenant UI, Client có thể xin token **đúng tenant**, nếu được phép.

Giới hạn:

- AS phải kiểm user thật sự có membership/consent/quyền khi cấp.
- Token cấp trước khi membership bị thu hồi có thể còn active nếu state/invalidation không được cập nhật.
- Người dùng nhiều tenant có thể cần **nhiều token** hoặc cơ chế chuyển tenant được thiết kế.
- Token-bound tenant **không thay kiểm quyền với order cụ thể**.

**Không lấy `tenant_id` trong token do Client tự khai, không được AS xác thực**. Opaque value không tự cho RS biết tenant; hãy dùng metadata đã qua introspection từ AS được tin.

## 7. Mẫu khác: token cho nhiều tenant, chọn tenant tại request

Một user có thể là thành viên Acme và Beta. AS có thể cấp token với **quyền thao tác chung**, còn RS xác thực membership của tenant chọn tại request:

```text
Token:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  [không có tenant_id ràng buộc một tenant]

Request:
  GET /api/tenants/beta/orders/B-81

RS:
  1) token hợp lệ?
  2) user-42 hiện là thành viên beta?
  3) user-42 có quyền orders.read trong beta?
  4) order B-81 thuộc beta và được user này đọc?
```

Đây là một **mô hình có thể hợp lệ**, nhưng phức tạp hơn tenant-bound token vì:

- **Membership và roles là state động**, cần có nguồn tin cậy và cơ chế refresh/revoke/cache.
- Một cached token principal **không được thay thế** tenant-specific authorization.
- Không được tự áp quyền admin của **Acme** sang **Beta**.
- Phải xác định nguồn **current tenant** rõ trong mỗi request, job hoặc async context.

**Quyết định giữa hai mô hình phải dựa trên threat model, user workflow và revocation SLO.** Không áp dụng một quy tắc “mọi token luôn phải có `tenant_id`” cho mọi kiến trúc, nhưng phải có **một tenant authorization contract rõ ràng**.

## 8. Tenant-bound token và multi-membership token: ma trận so sánh

| Thuộc tính | Token gắn một tenant | Token dùng cùng nhiều tenant qua membership |
| --- | --- | --- |
| Tenant context khi cấp token | AS chọn/xác minh tenant cụ thể | Có thể chưa gắn một tenant |
| Tenant trong request | Phải khớp tenant của token | RS xác minh membership cho selector |
| Cross-tenant confusion | Dễ chặn mismatch tại RS | Dễ lỗi nếu thiếu membership check |
| Membership revocation | AS token/grant state + RS cache TTL | Membership service/policy freshness + token state |
| Quyền `orders.read` | Nên được hiểu theo tenant token | Cần map thêm quyền trong tenant |
| UI chuyển tenant | Có thể xin token mới | Có thể dùng token cũ + check mới |
| Cache | Token-keyed với đúng tenant context | Tách token authentication cache và tenant authorization cache |
| Service-to-service | Dễ giới hạn service credential theo tenant | Cần workload-to-tenant permissions rõ |

**Không có phương án nào tự chặn IDOR** nếu query database không ràng buộc đúng tenant hoặc service bỏ kiểm object ownership.

## 9. Subject collision: cùng `sub` không có nghĩa cùng người và tenant

Ví dụ hai issuer:

```text
Issuer A: https://login.acme.example.test
  sub = "user-42"

Issuer B: https://login.beta.example.test
  sub = "user-42"
```

Nếu RS dùng `authentication.getName() == "user-42"` làm database owner ID toàn cục, hai chủ thể thuộc issuer khác nhau có thể bị **trộn định danh**.

Một identity key có thể cần:

```text
IdentityRef {
  trusted_issuer_id: "issuer-a"
  subject_ref: "user-42"
}

TenantAuthorizationContext {
  identity: IdentityRef
  tenant_id: "acme"
  membership_version: 21
}
```

Đối với hệ multi-tenant, khóa database/audit nên phản ánh **namespace của subject** và tenant scope, không chỉ `sub` thô. Tuy nhiên **tenant không phải lúc nào cũng là thành phần của user identity**: một người có thể có cùng identity xuyên nhiều tenants. **Identity và membership phải được mô hình hóa riêng**, tránh tạo user identity mới thiếu kiểm soát chỉ vì đổi tenant UI.

**Email, username, display name và tenant slug** thường không ổn định và có thể thay đổi/tái sử dụng; không nên coi chúng là authorization key chuẩn nếu chưa có mapping được quản lý.

## 10. Issuer và audience trong multi-tenant: hai phép kiểm độc lập

Một SaaS có thể tin:

```text
Trusted AS:
  https://auth.example.test

Protected RS:
  https://orders.example.test

Tenants:
  acme, beta, gamma
```

Đối với token có:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "user-42",
  "scope": "orders.read",
  "tenant_id": "acme"
}
```

RS phải kiểm **issuer đúng trusted AS**, **audience chứa orders-api**, và **tenant context phù hợp request**. Đúng issuer/audience **không chứng minh quyền với Beta**.

Trường hợp **mỗi tenant có issuer riêng** cần một **trust registry/allowlist** và mapping issuer→tenant(s) có thẩm quyền. Không xây introspection URL từ:

```text
https://{request.header["X-Issuer"]}/oauth2/introspect
```

vì Client có thể ép RS **gửi raw Bearer token và RS caller secret tới endpoint giả** (SSRF/credential exfiltration).

Nếu có **dynamic tenant resolution**, hãy chọn AS bằng **trusted routing policy** (ví dụ ingress đã xác thực, tenant registry có quyền, `AuthenticationManagerResolver` phù hợp), sau đó vẫn xác minh `iss`/`aud`/tenant metadata.

## 11. Scope không tự mang “tenant admin” sang mọi tenant

Các tình huống:

| Token/identity | Tenant mục tiêu | Scope/role | Quyết định |
| --- | --- | --- | --- |
| T_acme `tenant_id=acme` | acme | `orders.read` | Có thể đọc order được phép |
| T_acme `tenant_id=acme` | beta | `orders.read` | **Từ chối mismatch** |
| User có role admin ở Acme | beta | `orders.read` và admin Acme | **Không thành admin Beta** |
| User member của Acme, Beta | beta | `orders.read` + Beta membership | Có thể nếu policy/order cho phép |
| Service batch Acme | beta | `orders.export` | Từ chối nếu không có delegated Beta grant |
| User thuộc Beta nhưng order của Acme | beta | `orders.read` | Từ chối do object tenant mismatch |

Trong Spring, scope thường được biểu diễn dưới dạng `GrantedAuthority` có tiền tố **`SCOPE_`**:

```text
scope="orders.read"
  -> GrantedAuthority("SCOPE_orders.read")
```

**`hasAuthority("SCOPE_orders.read")` chỉ chặn thao tác chưa có scope**, không kiểm **tenant membership hoặc object ownership**. Nhiều đội phát triển nhầm `role=ADMIN` hoặc `SCOPE_admin` là global. Role nên có **scope tenant hoặc resource** được định nghĩa rõ trong policy, tránh quyền admin lan ngang.

## 12. Tại sao `active:true` không đủ cho việc chuyển tenant?

Một token được AS trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "tenant_id": "acme",
  "exp": 1893456000
}
```

Khi Client đổi URL thành:

```http
GET /api/tenants/beta/orders/B-81 HTTP/1.1
Authorization: Bearer otk_example_acme_user
```

**AS không hề thay đổi token state**. `active:true` có thể tiếp tục đúng, nhưng **tenant của request không khớp token**. Nếu code hiểu `active` nghĩa “được truy cập mọi tenant” thì sai.

Với token multi-membership, tình huống tinh tế hơn: `active:true` vẫn đúng nhưng user có thể **đã bị xóa khỏi Beta**; RS phải kiểm membership freshness.

**Các kết luận cần tách:**

- Token còn active **cho hợp đồng/issuer/audience**.
- Chủ thể có quyền **chọn tenant Beta**.
- Chủ thể có quyền **đọc order B-81 trong Beta**.

Ba sự thật này có nguồn dữ liệu và vòng đời khác nhau. Cần kiểm độc lập tại request phù hợp.

## 13. Thiết kế TenantContext: chỉ tạo sau khi xác minh

Một lỗi phổ biến là viết:

```java
// SAI: header do Client gửi được coi là tenant đã được cấp quyền.
TenantContext.setCurrentTenant(
    request.getHeader("X-Tenant-ID"));
```

Sau đó mọi repository dựa vào `TenantContext` để lọc dữ liệu. Nếu Client sửa `X-Tenant-ID` từ `acme` sang `beta` thì ứng dụng có thể chạy query trong tenant Beta.

Một model tốt tách hai loại dữ liệu:

```text
RequestedTenant:
  tenantSelector = "beta"
  source = "validated-path-routing"
  authorized = false

AuthorizedTenantContext:
  tenantId = "beta"
  identity = (trustedIssuer, subjectRef)
  tokenReference = (validated token context)
  authoritySource = membership-service / AS contract
  policyVersion = "tenant-policy-v4"
  authorizedAt = trusted decision time
```

**RequestedTenant không được tự biến thành AuthorizedTenantContext.** Một thành phần authorization phải xác nhận subject/Client có quyền với tenant đó bằng **metadata token tin cậy** hoặc **membership service tin cậy**.

Thiết kế code có thể hạn chế việc tự khởi tạo `AuthorizedTenantContext` bằng constructor/package visibility hoặc factory gọi security policy. Tuy nhiên **type system không thay thế kiểm runtime**, nhất là khi dữ liệu đi qua JSON, ORM hoặc async queues.

**Không lưu authorized context vô thời hạn:** membership, token state, account suspension và delegated roles có thể thay đổi.

## 14. Cơ chế kiểm tenant tối thiểu trong một HTTP request

Đối với **tenant-bound token**:

```text
Given:
  validated token tenant_id = acme
  requested tenant selector = beta

if requestedTenant != validatedTokenTenant:
    DENY

if object.tenant_id != validatedTokenTenant:
    DENY

if subject cannot operate on object:
    DENY
```

Đối với **multi-membership token**:

```text
Given:
  validated subject = (iss, sub)
  requested tenant = beta

membership = trustedMembershipService.lookup(iss, sub, beta)
if membership not active or required tenant role missing:
    DENY

if object.tenant_id != beta:
    DENY

if token scope does not permit operation:
    DENY
```

**Quan trọng:** `object.tenant_id` phải đến từ **database đáng tin**; Client không được đưa `tenant_id` của bản ghi trong body rồi được tin rằng object thuộc tenant đó.

Nếu không có tenant-bound token và membership service unavailable, phải **fail closed** đối với operation yêu cầu membership. Không fallback dùng “tenant lần trước” của cùng user/thread.

## 15. Spring Resource Server: cấu hình opaque-token authentication

Ví dụ **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
    tenant-mode: token-bound
```

Những thuộc tính `app.security.*` là **config riêng của ứng dụng**, không phải Spring Boot tự áp dụng cho token validation. Hệ thống phải **bind và sử dụng chúng** trong introspector/authorization policy.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurityConfig {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http,
      OpaqueTokenIntrospector ordersOpaqueIntrospector)
      throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersOpaqueIntrospector)))
        .build();
  }
}
```

### Những giới hạn của cấu hình này

- `hasAuthority` **chưa kiểm tenant**; các policy bên dưới sẽ thực hiện.
- `securityMatcher("/api/**")` chỉ chi phối matching API chain; phải có **fallback SecurityFilterChain** hoặc quy tắc rõ cho các endpoints khác.
- Ví dụ `csrf.disable()` chỉ phù hợp khi API **stateless xác thực bằng Authorization header**; ứng dụng dùng cookies/session/BFF phải đánh giá CSRF riêng.
- `OpaqueTokenIntrospector` phải kiểm token active và **AS–RS contract** theo issuer/audience/expiry/tenant fields; không mặc định mọi field được Spring validate theo policy ứng dụng.
- DPoP/mTLS sender-bound tokens cần **request-specific verifier**; `opaqueToken(...)` một mình không đủ.

**Credential `client-secret` là RS→AS introspection caller secret**, không phải access token hay secret của Client/browser. Dùng secret manager, TLS, quyền introspection giới hạn và không ghi vào source control.

## 16. Custom OpaqueTokenIntrospector kiểm issuer, audience và tenant claim

Một **decorator** bọc introspector chuẩn có thể áp dụng **token-bound tenant contract** trước khi tạo authentication. Nó không thể tự biết tenant selector của request nếu chỉ nhận `introspect(String rawToken)`, vì vậy **kiểm equality với path/header phải được làm ở request authorization layer**.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String issuer;
  private final String audience;
  private final Clock clock;

  public TenantBoundOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String issuer,
      String audience,
      Clock clock) {
    this.delegate = delegate;
    this.issuer = issuer;
    this.audience = audience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);

    Object tokenIssuer = p.getAttribute("iss");
    Object tokenAud = p.getAttribute("aud");
    Object tokenExp = p.getAttribute("exp");
    Object tokenTenant = p.getAttribute("tenant_id");

    if (!issuer.equals(tokenIssuer)
        || !audienceMatches(tokenAud, audience)
        || !notExpired(tokenExp)
        || !(tokenTenant instanceof String tenant)
        || tenant.isBlank()) {
      throw new BadOpaqueTokenException(
          "Opaque token violates tenant-bound resource policy");
    }

    // Không tự thêm scope/role hoặc thay tenant từ request header.
    return p;
  }

  private static boolean audienceMatches(Object value, String expected) {
    return (value instanceof String audience
                && expected.equals(audience))
        || (value instanceof Collection<?> values
                && values.contains(expected));
  }

  private boolean notExpired(Object value) {
    try {
      Instant expiration;
      if (value instanceof Instant instant) {
        expiration = instant;
      } else if (value instanceof Number number) {
        expiration = Instant.ofEpochSecond(number.longValue());
      } else {
        return false;
      }
      return expiration.isAfter(clock.instant());
    } catch (java.time.DateTimeException badTimestamp) {
      return false;
    }
  }
}
```

Một cấu hình bean theo **Spring Security 6.x có `NimbusOpaqueTokenIntrospector` constructor phù hợp**:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueTenantConfiguration {
  @Bean
  OpaqueTokenIntrospector ordersOpaqueIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String secret,
      @Value("${app.security.expected-issuer}") String issuer,
      @Value("${app.security.expected-audience}") String audience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, secret);
    return new TenantBoundOpaqueIntrospector(
        delegate, issuer, audience, Clock.systemUTC());
  }
}
```

### Những điều ví dụ cố ý không tự làm

1. **Không thay AS active validation:** delegate chịu trách nhiệm xác minh introspection `active` theo RFC 7662.
2. **Không kiểm tenant từ URL** ở introspector; tầng này chưa có request/object context.
3. **Không kiểm membership version/revocation**; AS và service chính sách phải định nghĩa.
4. **Không tự cấp `SCOPE_orders.read`** nếu token không có scope.
5. **Không áp cho service token thiếu user `sub`** nếu route yêu cầu user; phải có principal-type policy riêng.
6. **Không kiểm `cnf` DPoP/mTLS request proof**; phải có verifier đúng tầng.
7. **Không xử lý hết các biến thể NumericDate fractional, `nbf`, AS client auth/TLS timeout, cache**, cần thỏa thuận AS–RS contract và bổ sung production implementation.

Ví dụ giả định AS công bố `tenant_id` của **token-bound profile** như một String ổn định. Nếu token dành cho **multi-membership model không có `tenant_id`**, không được dùng decorator này và tự thêm tenant giả; cần policy khác.

## 17. Method security: so tenant trong route với tenant token

Với token-bound profile, có thể đặt kiểm ở service boundary bằng **Spring Method Security**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

Một bean policy:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("tenantPolicy")
class TokenBoundTenantPolicy {

  public boolean matchesTokenTenant(
      Authentication auth, String requestedTenantId) {
    if (auth == null || !auth.isAuthenticated()
        || !(auth.getPrincipal() instanceof
             OAuth2AuthenticatedPrincipal principal)) {
      return false;
    }

    Object tenantValue = principal.getAttribute("tenant_id");
    if (!(tenantValue instanceof String trustedTenant)) {
      return false;
    }

    return !trustedTenant.isBlank()
        && trustedTenant.equals(requestedTenantId);
  }
}
```

Service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @tenantPolicy.matchesTokenTenant(authentication, #tenantId)")
  public OrderDto readOrder(String tenantId, String orderId) {
    // Ngoài tenant match, truy vấn/phân quyền object phải scoped.
    return loadAndCheckOrderInTenant(tenantId, orderId);
  }

  private OrderDto loadAndCheckOrderInTenant(
      String tenantId, String orderId) {
    // Minh họa: repository và policy ở mục kế tiếp.
    throw new UnsupportedOperationException("Example only");
  }
}
```

`OrderDto` và repository là thành phần của ứng dụng, **không phải class Spring built-in**. Method security dùng proxy; **self-invocation cùng class** có thể bỏ qua interception. Phải test ở service boundary thật, không coi annotation tự động chạy mọi lời gọi.

**Một tenant match chưa đủ nếu database query không scoped**; order ID có thể thuộc tenant khác hoặc user không có quyền xem order đó.

Để expression `#tenantId` hoạt động ổn định, build cần cung cấp **method parameter names** (chẳng hạn Java compiler `-parameters`) hoặc khai báo tham số theo cơ chế Spring Security hỗ trợ. Test method security qua proxy thật để phát hiện expression không resolve được tham số.

## 18. Repository: tenant predicate phải nằm trong truy vấn thật

Thay vì:

```sql
-- SAI: có thể trả order của bất kỳ tenant.
SELECT * FROM orders WHERE order_id = :order_id;
```

hãy ràng buộc tenant:

```sql
SELECT order_id, tenant_id, owner_subject_ref, amount
FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
```

Với Spring Data JPA:

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<OrderEntity, OrderKey> {

  @Query("""
      select o from OrderEntity o
      where o.tenantId = :tenantId
        and o.orderId = :orderId
      """)
  Optional<OrderEntity> findInTenant(
      @Param("tenantId") String authorizedTenantId,
      @Param("orderId") String orderId);
}
```

**Lưu ý:** Java parameter tên `authorizedTenantId` ở đây **không tự chứng minh đã được authorized**; caller/service phải đưa **tenant đã vượt qua token/membership policy**, không truyền trực tiếp header chưa kiểm.

`OrderEntity`, `OrderKey` là **application JPA models minh họa**. Nếu dùng khóa composite như schema `(tenant_id, order_id)` bên dưới, `OrderKey` cần được ánh xạ bằng `@EmbeddedId`/`@IdClass` tương ứng, đồng thời các property JPQL phải khớp entity thật. Không copy repository này nguyên xi khi entity chỉ có một `String id`.

Đối với list APIs cũng phải filter theo tenant:

```sql
SELECT order_id, amount
FROM orders
WHERE tenant_id = :authorized_tenant
ORDER BY created_at DESC
LIMIT :page_size OFFSET :offset;
```

Không chỉ filter một lần tại Controller rồi gọi repository helper **không có tenant predicate**. Lỗi có thể xuất hiện qua **report/export, admin search, GraphQL, background jobs, file download hoặc endpoint batch**.

### Đặt composite key/unique constraint

Nếu order IDs có thể trùng giữa tenants, dữ liệu có thể dùng khóa:

```sql
CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  order_id TEXT NOT NULL,
  owner_issuer TEXT NOT NULL,
  owner_subject_ref TEXT NOT NULL,
  amount NUMERIC(18, 2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, order_id)
);
```

**Phải đưa tenant vào cả unique constraints và foreign keys khi cần**, tránh cross-tenant foreign key references. Ví dụ `order_items` nên tham chiếu **`(tenant_id, order_id)`**, không chỉ `order_id` nếu IDs chỉ duy nhất trong một tenant.

## 19. Quyền theo đối tượng: tenant đúng vẫn chưa chắc được đọc order

User A và User B đều thuộc tenant Acme. User A chỉ được đọc đơn hàng của mình, còn User B có vai trò support được phép đọc nhiều orders.

Một policy cần:

```text
Token status: active
Scope: orders.read
Tenant: acme
Identity: (trustedIssuer, userA)
Order tenant: acme
Order owner: userB
Delegation/support role: none

=> DENY
```

Ví dụ ở service:

```java
public OrderDto read(
    String authorizedTenant,
    String orderId,
    TrustedIdentity identity) {

  OrderEntity order = repository
      .findInTenant(authorizedTenant, orderId)
      .orElseThrow(OrderNotFoundException::new);

  if (!orderAccessPolicy.canRead(identity, authorizedTenant, order)) {
    throw new AccessDeniedException("Order access denied");
  }
  return OrderDto.from(order);
}
```

`TrustedIdentity`, `OrderAccessPolicy`, `OrderNotFoundException` là **application abstractions minh họa**. Triển khai phải xác định issuer/subject/tenant từ **đường xác minh tin cậy**, không lấy `identity` từ request JSON do Client tự tạo.

**Phân biệt:**

- **Tenant authorization:** được phép thao tác ở Acme không?
- **Object authorization:** được phép thao tác với order A-42 cụ thể không?
- **Field/attribute authorization:** được xem địa chỉ/số tiền/PII nào trong response?

Cả ba có thể cần chính sách khác nhau. **Tenant-level role ADMIN không mặc nhiên có tất cả quyền với mọi trường nhạy cảm**, trừ khi đó là quy tắc đã được phê duyệt.

## 20. PostgreSQL Row-Level Security (RLS) là lớp phòng vệ bổ sung

Đối với shared-database multi-tenancy, PostgreSQL **Row-Level Security** có thể giúp hạn chế query vô tình thiếu `tenant_id`:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation ON orders
  USING (
    tenant_id = current_setting('app.tenant_id', true)
  )
  WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
  );
```

Trước khi query, ứng dụng có thể đặt **trusted tenant context trong transaction**:

```sql
BEGIN;

-- Giá trị tenant này chỉ được phép đến từ authorization policy đã qua kiểm.
SELECT set_config('app.tenant_id', :authorized_tenant_id, true);

SELECT * FROM orders WHERE order_id = :order_id;

COMMIT;
```

**Quan trọng về production:**

1. Dùng **`SET LOCAL` / `set_config(..., true)` trong transaction**, tránh làm rò tenant context qua reused database connection pool.
2. Tenant value phải qua **token/membership authorization trước**; RLS không chứng minh ai được phép khai `app.tenant_id`.
3. **DB role của ứng dụng không nên là superuser hoặc có `BYPASSRLS`**; table owner/special roles có semantics khác, cần cấu hình và test `FORCE ROW LEVEL SECURITY` đúng cách.
4. **Connection pool/transaction boundaries** cần đảm bảo context được set trên **cùng connection** thực thi query.
5. Nếu dùng async jobs/read replicas/schema-per-tenant thì phải thiết kế RLS phù hợp, không giả định một policy dùng cho mọi datastore.
6. Với `tenant_id` kiểu UUID, phải parse/cast chính xác hoặc lưu canonical text theo schema; không tự nối SQL string từ header.
7. RLS chỉ là **defense in depth**; service vẫn phải kiểm **scope/role/object rights**.

Một policy RLS sai hoặc DB role có quyền bypass có thể tạo cảm giác an toàn giả. Cần integration tests chạy **đúng DB role và connection pool của ứng dụng**, không chỉ test bằng tài khoản superuser.

## 21. Cache introspection: đừng dùng `sub` hoặc `tenant_id` làm khóa

Giả sử user `user-42` có hai tokens:

```text
T_acme:
  sub=user-42, tenant_id=acme, scope=orders.read

T_beta:
  sub=user-42, tenant_id=beta, scope=orders.write
```

Nếu RS cache `OAuth2AuthenticatedPrincipal` theo `sub="user-42"` thì cache hit có thể **trả nhầm metadata token Acme cho request Beta** hoặc nhầm scope read/write.

**Cache phải theo token và trust context**, không theo user:

```text
cacheKey = (
  trustedIssuerPartition,
  resourceServerId,
  introspectionCallerProfile,
  policyEpoch,
  HMAC(K_RS_cache, domain || context || rawToken)
)
```

Với token-bound tenant, cache value phải giữ **tenant_id đã được AS xác minh**. Cache key có thể chứa thêm **trusted tenant partition** nếu introspection/authorization được định tuyến theo tenant, nhưng **không được lấy tenant selector chưa xác minh để tái sử dụng quyền sai**.

**Caching xác minh token khác với caching tenant membership**:

| Cache | Khóa thích hợp | Freshness |
| --- | --- | --- |
| Introspection/token authentication | Token fingerprint + issuer/RS/policy context | `exp`, AS revoke budget |
| Tenant membership | Trusted issuer+subject+tenant+role/policy version | Membership changes/revoke |
| Object permission | Trusted identity+tenant+object+action+policy epoch | Object ACL/ownership changes |

Nếu user bị xóa khỏi Beta, một token vẫn active có thể **không được đọc dữ liệu Beta**; membership cache phải có TTL/invalidation phù hợp riêng, không dùng positive token cache để bypass business policy.

## 22. Expiration, revocation và tenant membership thay đổi

Tenant confusion không chỉ xuất hiện khi Client cố ý đổi header. Nó còn xảy ra khi **quyền thay đổi trong lúc token còn active**.

```mermaid
sequenceDiagram
    autonumber
    participant U as User/Client
    participant R as orders-api
    participant A as Authorization Server
    participant M as Membership service
    U->>R: Token T, requestedTenant=beta
    R->>A: Introspect T
    A-->>R: active=true, sub=user-42, scope=orders.read
    R->>M: Membership(user-42, beta)?
    M-->>R: active=true, role=reader
    R-->>U: Allowed after object authorization
    Note over M: Admin revokes user-42 membership in beta
    U->>R: Same token T, requestedTenant=beta
    R->>M: Membership(user-42, beta)?
    M-->>R: active=false
    R-->>U: Denied despite token active=true
```

Với **tenant-bound tokens**, AS có thể:

- Revoke các tokens/grants gắn với Beta khi membership bị thu hồi.
- Cập nhật **tenant/security epoch** và khiến introspection trả inactive.
- Dùng token TTL ngắn và RS online membership check cho hành động nhạy cảm.

Với **multi-membership tokens**, RS thường phải có **membership freshness policy** độc lập.

**Không mặc định RFC 7009 tự động revoke mọi access token khi người dùng bị xóa khỏi tenant**. Đây là **AS/application security policy** phải thiết kế và test. Nếu cache dương còn hiệu lực, cần định nghĩa **staleness budget đo được**.

## 23. Kịch bản tenant switch: Client phải làm gì?

Một user là thành viên cả Acme và Beta, UI có dropdown đổi tenant.

### Mẫu tenant-bound token

```text
Step 1: Client đang dùng T_acme.
Step 2: User chọn Beta.
Step 3: Client thực hiện authorization/token flow được AS cho phép
        để có access token ràng buộc Beta.
Step 4: Client gọi /api/tenants/beta/... bằng T_beta.
Step 5: RS kiểm AS metadata tenant_id=beta,
        rồi kiểm order tenant/ownership.
```

Không nên chỉ đổi:

```http
X-Tenant-ID: beta
Authorization: Bearer T_acme
```

rồi cho qua. Client có thể gửi selector Beta nhưng **RS phải phát hiện token vẫn ràng buộc Acme**.

### Mẫu multi-membership token

```text
Step 1: Client giữ T_multi.
Step 2: User chọn Beta.
Step 3: Client gửi requestedTenant=beta.
Step 4: RS kiểm membership/roles của (iss, sub) trong Beta.
Step 5: RS tạo AuthorizedTenantContext cho request này.
Step 6: Repo query tenant=beta và business object authorization.
```

**Không “sticky tenant” bằng global static/ThreadLocal giữ mãi qua các requests**. Trong mỗi request cần xây hoặc xác minh đúng tenant context với policy freshness phù hợp.

## 24. HTTP host, subdomain và reverse proxy: tránh tenant spoofing

Một số SaaS dùng:

```text
acme.orders.example.test
beta.orders.example.test
```

Subdomain có thể là một **tenant selector hợp lệ**. Nhưng:

- HTTP `Host`/`Forwarded`/`X-Forwarded-Host` có thể bị Client thao túng nếu proxy/backend nhận trực tiếp.
- Gateway phải **chỉ chấp nhận hostnames được đăng ký**, áp dụng TLS/SNI/certificate phù hợp.
- Header do proxy chuyển phải nằm trên **kênh nội bộ tin cậy**, và proxy phải **strip/overwrite** bản Client tự gửi.
- Backend không nên tự chấp nhận mọi subdomain wildcard như một tenant tồn tại.
- Tenant selector từ host vẫn phải **so với tenant của token hoặc membership**.

```mermaid
flowchart LR
    C[Internet Client] --> G[Trusted Gateway]
    G -->|Strip forged forwarding headers| H[Validated tenant host mapping]
    H --> R[Resource Server]
    R --> A[Opaque token validation]
    A --> P[Tenant membership or token-bound match]
    P --> D[Scoped database access]
```

Nếu gateway đã xác minh tenant và đưa thông tin qua một **signed/trusted assertion**, backend vẫn phải xác định **assertion ràng buộc với request, thời hạn, audience và quyền**. Một header tên `X-Verified-Tenant` **không tự đáng tin chỉ vì có chữ Verified**.

## 25. Tenant trong body và mass assignment

Ví dụ Client tạo order:

```http
POST /api/tenants/acme/orders HTTP/1.1
Authorization: Bearer otk_example_acme_user
Content-Type: application/json

{
  "productId": "sku-27",
  "quantity": 2,
  "tenantId": "beta",
  "ownerSubject": "some-other-user"
}
```

Nếu server map trực tiếp JSON body sang ORM entity và save, user có thể **ép tenantId=beta** dù URL/token là Acme.

Đúng hơn:

```java
// DTO chỉ chứa fields Client được phép quyết định.
record CreateOrderRequest(
    String productId, int quantity) {}

OrderEntity createOrder(
    AuthorizedTenantContext tenant,
    TrustedIdentity identity,
    CreateOrderRequest request) {

  OrderEntity order = new OrderEntity();
  order.setTenantId(tenant.tenantId());
  order.setOwnerIssuer(identity.issuer());
  order.setOwnerSubjectRef(identity.subject());
  order.setProductId(request.productId());
  order.setQuantity(request.quantity());
  return repository.save(order);
}
```

Các class `AuthorizedTenantContext` và `TrustedIdentity` là **application types minh họa**. Giá trị của chúng chỉ an toàn nếu được tạo **sau xác thực/tenant authorization**, không phải deserialize trực tiếp từ Client.

**Không mass-assign `tenantId`, `role`, `isAdmin`, `ownerSubject`, `grantId` hoặc `scope` từ body**. Những trường đó thuộc server-side trusted context hay workflow đặc biệt có authorization riêng.

## 26. GraphQL, search, export và batch endpoints: những đường dễ bỏ lọc tenant

Ngay cả khi các REST endpoints cơ bản đã kiểm `tenant_id`, hệ thống thường còn:

- **GraphQL resolvers** cho nested object relationship.
- **Search service** trên Elasticsearch/OpenSearch.
- **CSV/PDF export** và reports.
- **Batch read/write** nhận danh sách order IDs.
- **WebSocket subscriptions**, server-sent events.
- **Files/object storage** download links.
- **Admin API**, customer support và analytics.

Một query search không an toàn:

```json
{
  "query": {
    "match": {
      "customerName": "Alice"
    }
  }
}
```

Nếu index có data của mọi tenants, phải thêm **tenant filter đã được ủy quyền**:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "acme" } },
        { "match": { "customerName": "Alice" } }
      ]
    }
  }
}
```

`tenantId=acme` trong ví dụ **phải lấy từ `AuthorizedTenantContext`**, không từ JSON Client tự gửi. Nếu search hỗ trợ cross-tenant admin, đó là **profile/quyền riêng** với mục đích, audit và hạn chế disclosure.

Với batch API, **không chỉ kiểm tenant của phần tử đầu tiên**:

```text
Request orderIds = [A-42, A-43, B-81]
Authorized tenant = acme

Sai: kiểm A-42 thuộc acme, rồi load cả 3 IDs.
Đúng: query tất cả IDs trong tenant acme,
      hoặc từ chối toàn request nếu bất kỳ ID ngoài phạm vi.
```

Chọn semantics trả kết quả một phần hay toàn bộ phải được document, tránh tiết lộ **sự tồn tại của IDs ở tenant khác**.

## 27. Cache dữ liệu nghiệp vụ: tránh khóa cache thiếu tenant

Một bug hay gặp:

```java
// SAI: order IDs có thể lặp giữa tenants.
@Cacheable(value = "orders", key = "#orderId")
public OrderDto getOrder(String tenantId, String orderId) { ... }
```

Cache key nên chứa **tenant đã được ủy quyền**, không chỉ order ID:

```java
// Chỉ an toàn nếu tenantId đã được xác thực/ủy quyền
// TRƯỚC khi method chạy.
@Cacheable(value = "orders", key = "#tenantId + ':' + #orderId")
public OrderDto getOrder(String tenantId, String orderId) { ... }
```

Tuy nhiên **đặt tenant vào cache key vẫn chưa đủ** nếu method nhận tenant trực tiếp từ Client và không kiểm. Một user Acme có thể khai `tenantId=beta` rồi đọc cached Beta order.

Để tránh bug:

1. Resolve **trusted identity + authorized tenant** trước cache/business lookup.
2. Cache key chứa **tenant, object type, object ID và policy/data version khi cần**.
3. Value không chứa raw opaque token hoặc PII dư thừa.
4. Có invalidation khi bản ghi/ownership/permissions thay đổi.
5. Cache ACL/namespace của tenant cần được bảo vệ; shared Redis write access có thể gây cache poisoning.
6. Không trả cached object từ tenant khác chỉ vì subject IDs trùng.

**Introspection cache** và **business object cache** có hai mục đích và TTL riêng. Không dùng một cache entry principal `active:true` làm dấu cho phép truy xuất mọi business keys.

## 28. Async jobs, message queues và scheduled tasks: tenant context phải được truyền có kiểm soát

Một API xuất báo cáo có thể thực hiện:

```text
Client request
  -> orders-api authenticated as user-42, tenant=acme
  -> enqueue export job
  -> background worker
  -> query reports database
  -> write CSV to object storage
```

Nếu job chỉ lưu:

```json
{
  "exportId": "exp-812",
  "requestedBy": "user-42"
}
```

thì worker thiếu **issuer, tenant, authorization context và request intent**. Nếu worker dùng “tenant mặc định” của pod hoặc một static variable từ job trước, có thể xuất dữ liệu **Beta** vào file của **Acme**.

Một message nội bộ cần **trusted provenance** và đủ ngữ cảnh:

```json
{
  "jobType": "EXPORT_ORDERS",
  "jobId": "exp-812",
  "tenantId": "acme",
  "requester": {
    "issuerRef": "primary-as",
    "subjectRef": "user-42"
  },
  "requestedAction": "orders.export",
  "policyVersion": "orders-v4",
  "requestedAt": "2027-01-01T10:00:00Z"
}
```

**Message payload có cấu trúc không tự đáng tin**. Queue producer phải được authenticated/authorized, queue có ACL/integrity, worker phải kiểm job authorization theo **thời điểm chạy** hoặc dùng một **delegated capability ngắn hạn được cấp bởi hệ thống tin cậy**.

Các nguyên tắc:

- Không đưa **raw access token/refresh token** vào queue hoặc DLQ để worker dùng lại vô thời hạn.
- Không dùng `SecurityContextHolder` từ HTTP thread trong một worker khác.
- Nếu enqueue dựa trên membership đã kiểm, cần định nghĩa **quyền có bị thu hồi trước lúc job chạy hay không**.
- Object storage key/path phải có **tenant partition**, access policy và signed URL TTL phù hợp.
- Audit log ghi **tenant+issuer+subject+action**, hạn chế PII, và có retention policy.

Nếu job cần quyền riêng, dùng **workload identity/token riêng đúng audience và tenant**, không giả danh user bằng cách copy `sub` vào một header.

## 29. Spring SecurityContext, ThreadLocal và reactive context

Trong Servlet stack, Spring Security thường đưa `Authentication` vào `SecurityContext` trong quá trình xử lý request. Một số ứng dụng đặt thêm `CurrentTenant` vào `ThreadLocal`.

Anti-pattern:

```java
// SAI: không clear, có thể rò tenant sang request khác
static final ThreadLocal<String> CURRENT_TENANT = new ThreadLocal<>();

void handleRequest(String fromHeader) {
  CURRENT_TENANT.set(fromHeader);
  // ...
}
```

Nếu dùng thread-local thật sự cần thiết, phải:

1. Xây tenant từ **validated/authorized context**, không từ header raw.
2. Thiết lập **sau authentication/tenant authorization**, không trước.
3. Luôn **clear trong `finally`** kể cả exception.
4. Không giả định tự propagate qua `@Async`, executors, Kafka consumers.
5. Kiểm **concurrent requests, thread reuse, nested calls** để không rò.
6. Không giữ `Authentication` hoặc tenant context quá thời hạn cần thiết.

Trong WebFlux, reactive security context dùng **Reactor Context**; ThreadLocal Servlet tùy tiện không bảo đảm đúng tenant khi xử lý async/nonblocking. Phải dùng **context propagation phù hợp** và test luồng reactive.

**Dù dùng cơ chế nào, tầng database vẫn nên nhận/đọc tenant đã được ủy quyền rõ**, tránh dựa vào implicit mutable global state duy nhất.

## 30. Cross-tenant support và delegation cần profile riêng

Một nhân viên hỗ trợ nội bộ có thể cần xem dữ liệu Beta để giải quyết sự cố. Đây là **cross-tenant access hợp lệ theo business**, nhưng không nên làm bằng:

```text
if role == "SUPPORT":
    ignoreTenantCheck = true
```

Một authorization contract phù hợp hơn:

```text
Actor: support-agent-17
Target tenant: beta
Purpose: support-ticket-934
Approved scope: orders.read
Approval/expires: short-lived
Audit: actor + subject/tenant + reason + records accessed
```

Đối với delegated actions, cần phân biệt:

- **Actor**: ai/ứng dụng nào thực hiện.
- **Subject**: thay mặt ai, nếu có cơ chế delegation.
- **Target tenant**: tổ chức nào được truy cập.
- **Allowed resources/actions**: đọc/sửa/xuất dữ liệu nào.
- **Time/purpose/approval**: điều kiện khi quyền có hiệu lực.

Các cơ chế như **OAuth Token Exchange (RFC 8693)** có thể được dùng nếu AS/profile hỗ trợ để cấp token đúng audience và delegation context. Nhưng **đó không phải quyền năng tự động của opaque token hoặc Spring**; cần actor authorization/tenant policy và AS implementation cụ thể.

Không tin một header Client tự gửi:

```http
X-Acting-As-User: beta-admin
X-Tenant-ID: beta
```

để cấp quyền support. Nếu có gateway assertion, nó phải được authenticated/signed hoặc bảo vệ bằng kênh tin cậy, có **audience/expiry/issuer, anti-replay và scope** phù hợp.

## 31. Token dành cho service-to-service và tenant partition

Một batch worker gọi orders API bằng **client credentials grant**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "orders-nightly-exporter",
  "aud": ["https://orders.example.test"],
  "scope": "orders.export",
  "exp": 1893456000,
  "tenant_id": "acme"
}
```

Một token service không nhất thiết có `sub` của user theo cách user-bound grant. Không được:

```java
// SAI: giả định mọi token có user subject.
String userId = authentication.getName();
return repository.findOrdersByOwner(userId);
```

Thiết kế service principal nên có:

- **`client_id` hoặc workload identity** từ AS introspection đã xác minh.
- **Audience, scope, tenant allowlist và purpose** phù hợp.
- Nếu job được cấp cho **Acme**, token không được export **Beta**.
- **Least privilege**: service dùng `orders.export` chỉ trong những tenants được cấp, không mặc định global admin.
- **Revocation/rotation** của workload credentials và access token theo policy.
- Quyền service-to-service không làm biến mất object/tenant isolation.

**`client_id` là OAuth Client identity, không tự chứng minh membership ở tenant bất kỳ.** Nếu AS phát token không tenant-bound, RS cần kiểm **service-to-tenant entitlement** ở nguồn có thẩm quyền.

## 32. Nhiều Authorization Server/tenant federation: tránh nhầm issuer

Một SaaS nhận tokens từ hai issuers:

```text
Acme SSO:  https://login.acme.example.test
Beta SSO:  https://login.beta.example.test
RS:        https://orders.example.test
```

Với opaque tokens, RS không thể tin rằng token string “bắt đầu `acme_`” là của Acme nếu prefix chỉ do Client tạo. **Không dùng Client-provided issuer URL để gọi introspection tự do**.

Các thiết kế phù hợp:

1. **Trusted tenant/issuer registry**: tenants được onboard qua quy trình quản trị có xác thực.
2. **AuthenticationManagerResolver/request-aware routing** nếu gateway/host đã được kiểm, nhưng selector vẫn chưa tự cấp quyền.
3. **AS broker nội bộ** có token lookup/trust mapping rõ, không gửi raw token đến endpoints chưa tin.
4. **Per-issuer introspector credentials**, TLS/hostname verification và caller disclosure policy.
5. Sau introspection, RS kiểm `iss`, `aud` và **issuer↔tenant mapping** theo registry.
6. Không trộn `sub` của issuer A và issuer B, kể cả nếu cùng email/username.

Một rủi ro **confused deputy**: Client yêu cầu tenant Acme nhưng dùng token do issuer Beta cấp; nếu RS chỉ so `scope=orders.read` mà bỏ issuer↔tenant binding, nó có thể dùng quyền Beta để đọc dữ liệu Acme.

**Đừng coi `iss` optional theo RFC 7662 là lý do bỏ qua issuer policy** nếu hệ nhiều issuers cần nó. AS–RS contract phải cung cấp issuer evidence đủ tin cậy; nếu không, từ chối các trường hợp chưa xác định trust.

## 33. DPoP và mTLS sender-constraining không thay thế tenant authorization

Một token có thể bị ràng buộc với bên gửi:

- **DPoP (RFC 9449)** gắn token với public-key thumbprint `cnf.jkt`; RS kiểm DPoP proof signature, `ath`, `htm`, `htu`, `iat`, `jti` và nonce khi áp dụng.
- **mTLS certificate-bound (RFC 8705)** gắn token với client certificate thumbprint `cnf["x5t#S256"]`; RS kiểm authenticated peer certificate trong kênh Client→RS.

Những cơ chế này giúp giảm **replay token bị đánh cắp bởi một bên không có khóa/chứng chỉ**, nhưng vẫn có thể có request:

```text
Token:
  active = true
  tenant_id = acme
  cnf.jkt = K

Request:
  valid DPoP proof signed by K
  GET /api/tenants/beta/orders/B-81

Result:
  DENY — sender hợp lệ nhưng tenant không được cấp quyền
```

**Proof-of-possession không đồng nghĩa proof-of-tenant-membership**. Kẻ điều khiển Client hợp lệ, bug ở UI hoặc API automation vẫn có thể cố đọc tenant khác. RS cần **cả sender proof và tenant/object authorization**.

Một `OpaqueTokenIntrospector` chỉ có `introspect(String token)` không tự có đủ HTTP method/URL/DPoP proof/peer cert cho full sender validation. Đặt ở **request/TLS authentication layer**, không hạ cấp thành bearer-only khi introspection không trả `cnf`.

## 34. HTTP response và bảo vệ sự tồn tại của tenant

Phân loại lỗi:

| Tình huống | Trạng thái logic | HTTP thường phù hợp |
| --- | --- | --- |
| Không có bearer token | Chưa authenticated | 401 |
| Token invalid/inactive/expired | Authentication thất bại | 401 |
| Token active, sai audience/issuer | Token không hợp lệ cho RS | 401 theo authentication policy |
| Token active, `tenant_id=acme` nhưng request Beta | Không được phép tenant | 403 hoặc 404 theo concealment policy |
| Token active, scope không đủ | Authenticated nhưng thiếu quyền thao tác | 403 |
| Tenant đúng, order thuộc người khác | Bị chặn object authorization | 403/404 theo policy |
| Tenant không tồn tại | Không tiết lộ hoặc response theo contract | Thường 404 |
| Introspection AS timeout | Không thể xác minh token | Fail closed; 503 nếu handler phân loại được |
| Membership service unavailable | Không xác minh được quyền tenant | Fail closed; 503 theo contract nếu phù hợp |

**Không có một HTTP status duy nhất bắt buộc cho mọi multi-tenant design.** Chọn 403 hoặc 404 cần cân nhắc **rò thông tin tồn tại của tenant/object**, API semantics và UX. Dù chọn cách nào, không trả dữ liệu.

Ví dụ response tối giản khi từ chối:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/resource-not-available",
  "title": "Resource not available",
  "status": 404,
  "requestId": "req-91f3"
}
```

**Không trả** nội dung như “User Acme không được phép xem invoice B-81 thuộc Beta, chủ sở hữu là bob@beta.example” nếu điều đó rò dữ liệu tenant khác.

**Spring không tự phân loại AS timeout thành 503 cho mọi version**, cần error handling và integration test. Không nên ép mọi lỗi outage thành `401 invalid_token` khiến Client refresh/logout sai lý do.

## 35. Observability: ghi tenant an toàn nhưng không tạo rò rỉ mới

Audit multi-tenant cần đủ dữ liệu để phát hiện cross-tenant access:

```json
{
  "event_id": "evt-8cf1",
  "request_id": "req-91f3",
  "actor_ref": "pseudonym-17",
  "issuer_ref": "as-primary",
  "resource_server": "orders-api",
  "requested_tenant_ref": "beta",
  "authorized_tenant_ref": "acme",
  "action": "orders.read",
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "tenant-policy-v4"
}
```

Đây là **schema audit nội bộ minh họa**, không phải RFC. Chỉ ghi cả requested/authorized tenant khi có **mục đích điều tra, phân quyền truy cập log và retention** phù hợp; ở môi trường nhiều khách hàng, tenant ID vẫn có thể là dữ liệu nhạy cảm.

Không ghi:

- Raw access/refresh token, DPoP proof hoặc RS introspection secret.
- Email, số điện thoại, full user profile nếu không cần.
- Object payload hoặc query nhạy cảm từ tenant khác.
- Raw token hash/HMAC fingerprint làm **metric label** cardinality cao.
- Internal hostnames/AS caller Basic headers trong error response.

Các metrics hữu ích có cardinality thấp:

| Metric tên minh họa | Mục đích |
| --- | --- |
| `tenant_authorization_denied_total` | Đếm tenant mismatches và membership denial |
| `cross_tenant_object_denied_total` | Đếm object ownership/tenant mismatch |
| `membership_validation_latency_ms` | Theo dõi membership service |
| `introspection_wrong_audience_total` | Phát hiện token cross-resource |
| `introspection_dependency_failures_total` | AS outage tách với token inactive |
| `membership_cache_hit_ratio` | Đánh đổi freshness/hiệu năng |
| `tenant_context_missing_total` | Lỗi context trong async/jobs/requests |
| `rls_policy_denied_total` | Defense-in-depth database deny khi có instrumentation |

**Không dùng `sub` hoặc tenant ID động làm label Prometheus/Micrometer đại trà**; có thể bùng nổ cardinality và tạo tracking privacy risk. Dashboard có thể dùng **tenant tier/plan/region** thay vì ID cá nhân/tổ chức thô.

## 36. Case study: một bug export dữ liệu chéo tenant trong SaaS orders

Hệ thống giả định:

- **AS:** `https://auth.example.test` phát opaque access tokens, AS kiểm user/membership khi phát theo profile.
- **RS:** `orders-api` viết bằng Spring Boot 3.x/Spring Security 6.x.
- **Tenants:** `acme`, `beta`, `gamma`.
- **User:** `user-42` có quyền `orders.read` trong Acme, không thuộc Beta.
- **Database:** một PostgreSQL cluster chứa bảng `orders` với `tenant_id`.
- **Cache:** Caffeine cho introspection, Redis cho business objects.
- **Worker:** service export CSV xử lý qua queue.

### 36.1. Trạng thái ban đầu — một API endpoint đúng, một endpoint sai

`GET /api/tenants/acme/orders/A-42` có code:

```java
OrderDto read(String requestedTenant, String orderId, Authentication auth) {
  if (!tenantPolicy.matchesTokenTenant(auth, requestedTenant)) {
    throw new AccessDeniedException("Tenant denied");
  }
  return repo.findInTenant(requestedTenant, orderId)
      .map(OrderDto::from)
      .orElseThrow(OrderNotFoundException::new);
}
```

Nhưng export endpoint chạy:

```java
// SAI: tưởng scope đủ và truyền trực tiếp tenant từ request body.
ExportJob createExport(ExportRequest input, Authentication auth) {
  requireScope(auth, "SCOPE_orders.read");
  queue.publish(new ExportJob(input.tenantId(), input.orderIds()));
  return jobCreated();
}
```

**Bug:** Client Acme gửi `{"tenantId":"beta"}`. Worker đọc **Beta orders** vì đã tin tenant trong body. Kiểm scope `orders.read` không phát hiện vì scope không mang tenant-specific authorization ở implementation này.

### 36.2. Khắc phục — tenant context phải là kết quả của policy

```mermaid
sequenceDiagram
    autonumber
    participant U as Acme Client
    participant R as orders-api
    participant A as AS introspection
    participant P as Tenant policy
    participant Q as Authenticated job queue
    participant W as Export worker
    participant D as Tenant-scoped database
    U->>R: POST /api/tenants/beta/exports + T_acme
    R->>A: Introspect T_acme
    A-->>R: active=true, aud=orders, tenant_id=acme
    R->>P: Compare requested beta with trusted acme
    P-->>R: DENY
    R-->>U: Forbidden or Not Found
    Note over Q,W: Không tạo job Beta
    U->>R: POST /api/tenants/acme/exports + T_acme
    R->>P: Validate Acme scope/tenant/export permission
    P-->>R: Authorized context Acme
    R->>Q: Signed/trusted job with tenant=acme
    Q->>W: Job for Acme
    W->>P: Recheck job entitlement / trusted capability
    P-->>W: Allowed under current policy
    W->>D: Query WHERE tenant_id=acme
    D-->>W: Acme records only
```

**Chi tiết quan trọng:** `orders.read` có thể chưa đủ để **export số lượng lớn**. Nếu export là operation riêng, dùng `orders.export` hoặc policy/approval tương ứng; đừng nâng scope ở middleware chỉ vì feature cần quyền.

### 36.3. Sửa tại nhiều lớp để giảm lỗi lặp lại

| Lớp | Thay đổi |
| --- | --- |
| AS | Token-bound `tenant_id` có contract; revoke/membership linkage rõ |
| Spring introspector | Kiểm `active, iss, aud, exp, tenant_id` theo profile |
| Authorization | So tenant token với selector/path và operation-specific scope |
| Controller DTO | Không nhận tenant/owner/role từ body để mass assign |
| Domain service | Tạo `AuthorizedTenantContext` từ policy, không từ Client |
| Repository | Bắt buộc predicate `tenant_id` và object ownership |
| PostgreSQL RLS | Phòng vệ bổ sung dưới DB role không bypass |
| Queue/worker | Trusted tenant/job origin, recheck quyền hoặc capability ngắn hạn |
| Redis | Cache key chứa authorized tenant, object ID, policy context |
| Logs | Alert tenant mismatch, không lộ bearer token/PII |
| QA | Negative tests xuyên REST/export/worker/DB |

### 36.4. Hai sự kiện cần phân biệt

Sự kiện **user bị xóa membership khỏi Acme** và sự kiện **access token `T_acme` bị revoke** không nhất thiết cùng thời điểm. Nếu chỉ chặn token revoked nhưng không cập nhật membership policy, request có thể còn quyền không đúng.

Ngược lại, nếu token đã revoke nhưng membership còn active, **không được dùng membership để bỏ qua authentication**.

**Bài học:** Security boundary cần đi xuyên từ **token → tenant context → query/cache/queue → kết quả**, không chỉ thêm một câu lệnh `if` ở Controller.

## 37. Ma trận kiểm thử: tenant confusion, opaque token và trạng thái phân tán

| ID | Tình huống | Kết quả phải chứng minh |
| --- | --- | --- |
| MT01 | Token Acme active, request Acme | Được xử lý nếu scope và object policy đều đạt |
| MT02 | Token Acme active, request Beta | **Từ chối tenant mismatch** |
| MT03 | Header `X-Tenant-ID: beta` nhưng token Acme | Header không nâng quyền |
| MT04 | Body `tenantId=beta` trên POST Acme | Không mass-assign Beta |
| MT05 | URL path Acme, Host Beta | Có quy tắc mismatch rõ và fail closed |
| MT06 | Header `X-Forwarded-Host` bị Client giả | Gateway strip/overwrite, không đổi tenant trust |
| MT07 | Token active nhưng sai issuer | Reject |
| MT08 | Token active nhưng sai audience | Reject trước business layer |
| MT09 | `scope=orders.write` nhưng GET yêu cầu `orders.read` | Deny nếu contract không cho write bao gồm read |
| MT10 | Token thiếu `tenant_id` theo token-bound contract | Reject, không tự dùng default tenant |
| MT11 | `tenant_id` là array/number sai schema | Reject theo contract |
| MT12 | AS trả `active:false` | Không tạo principal |
| MT13 | AS timeout hoặc introspection 5xx | Fail closed, phân biệt outage |
| MT14 | RS client credential bị AS từ chối | Không coi là user token revoked |
| MT15 | Token hết `exp` | Không chấp nhận, cache không kéo dài |
| MT16 | Token chưa tới `nbf`, nếu profile áp dụng | Không dùng sớm |
| MT17 | User thuộc Acme và Beta, token-bound Acme | Không tự dùng Beta |
| MT18 | Multi-membership token, user có Beta membership | Chỉ Beta request đúng role được phép |
| MT19 | Multi-membership token, user không thuộc Beta | Deny dù token active |
| MT20 | User bị xóa khỏi Beta sau khi token cấp | Membership freshness/invalidation chặn trong SLO |
| MT21 | Role ADMIN Acme, role VIEWER Beta | Không nâng quyền admin tại Beta |
| MT22 | Cùng `sub` giữa issuers A/B | Tách identity theo issuer |
| MT23 | Cùng user hai tokens khác tenant/scope | Cache introspection theo từng token, không `sub` |
| MT24 | Tenant membership cache hết hạn, service outage | Fail closed; không dùng stale allow tùy tiện |
| MT25 | Redis có `orderId=A-42` trùng giữa tenants | Cache key phân vùng tenant và access policy |
| MT26 | Repo gọi `findById` không tenant predicate | Test phát hiện hoặc RLS chặn |
| MT27 | JDBC connection pool tái dùng connection | Tenant RLS context không rò giữa requests |
| MT28 | DB role có `BYPASSRLS` | Test phát hiện defense-in-depth không có tác dụng |
| MT29 | Join qua foreign key sang tenant khác | DB schema/RLS/joins chặn cross-tenant |
| MT30 | Batch order IDs gồm Acme và Beta | Không trả Beta dữ liệu/không leak existence |
| MT31 | Search index chứa nhiều tenants | Filter bằng authorized tenant, không request raw |
| MT32 | GraphQL nested resolver | Áp tenant/permission cho nested objects |
| MT33 | Export job nhận tenant từ body | Reject hoặc thay bằng authorized context |
| MT34 | Queue payload tenant bị sửa bởi producer không có quyền | ACL/integrity/worker validation chặn |
| MT35 | Job chạy sau khi membership revoked | Recheck hoặc capability policy đúng thời điểm |
| MT36 | Support actor cross-tenant không có approval | Từ chối |
| MT37 | Support actor có approval giới hạn thời gian/tenant | Chỉ truy cập tài nguyên được cấp và audit |
| MT38 | Service token Acme gọi Beta | Chặn thiếu workload-to-tenant entitlement |
| MT39 | DPoP-bound token có proof hợp lệ nhưng tenant sai | Deny tenant |
| MT40 | DPoP token thiếu proof nhưng tenant đúng | Deny sender binding |
| MT41 | mTLS-bound token với peer cert không khớp | Deny dù tenant đúng |
| MT42 | Multi-issuer routing lấy URL AS từ Client | Không có outbound token exfiltration |
| MT43 | AS returns `tenant_id` khác với host path | Deny mismatch |
| MT44 | User đổi email nhưng `sub` ổn định | Không mất ownership/nhầm tenant do email |
| MT45 | Tenant được rename slug | Stable tenant ID mapping và policy không trộn |
| MT46 | Tenant bị xóa rồi slug được tái sử dụng | Không gán quyền cho tenant mới theo slug cũ |
| MT47 | Resource không tồn tại trong tenant | Response không tiết lộ tenant khác |
| MT48 | Two concurrent requests khác tenant cùng thread pool | Không rò ThreadLocal/SecurityContext |
| MT49 | WebFlux request context chuyển scheduler | Tenant context đúng theo reactive chain |
| MT50 | AS revoke token và cache positive còn hạn | Enforce trong revocation budget, không stale vô hạn |
| MT51 | Policy epoch/membership version đổi | Cache không tái dùng allow sai |
| MT52 | Một test chỉ dùng `opaqueToken()` post-processor | Không được coi là HTTP introspection integration |

### Tổ chức kiểm thử

**Unit tests** kiểm pure tenant policy với metadata đã xác minh; **integration tests** gửi Bearer request qua Spring filter chain tới **stub/test AS RFC 7662**; **repository tests** dùng database thực với đúng DB role; **system tests** kiểm gateway, queues, cache, SSO/AS routing và nhiều instances.

Không chỉ test “user có tenant Acme đọc order Acme được”. Bộ negative tests phải cố tình **ghép sai tenant/token/object**, vì đây là ranh giới thường bị bỏ qua.

## 38. Mẫu unit test, integration test và những giới hạn của MockMvc helper

Tách core tenant-bound policy thành một hàm dễ kiểm:

```java
public final class TenantBoundAccessPolicy {
  private TenantBoundAccessPolicy() {}

  public static boolean tokenAllowsTenant(
      String tokenTenantId,
      String requestedTenantId) {
    return tokenTenantId != null
        && !tokenTenantId.isBlank()
        && requestedTenantId != null
        && !requestedTenantId.isBlank()
        && tokenTenantId.equals(requestedTenantId);
  }
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TenantBoundAccessPolicyTest {

  @Test
  void acceptsMatchingTenant() {
    assertTrue(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "acme"));
  }

  @Test
  void deniesCrossTenantRequest() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "beta"));
  }

  @Test
  void deniesMissingTenantInToken() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant(null, "acme"));
  }

  @Test
  void doesNotNormalizeTenantWithoutContract() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "Acme"));
  }
}
```

**Lưu ý:** Tenant IDs nên là **canonical immutable IDs**. Nếu cần hỗ trợ slug/alias case-insensitive, resolve alias sang **ID chuẩn từ tenant registry có thẩm quyền** trước khi so sánh; **không tự lowercase subject/token tenant ID** như một phép sửa không có contract.

### MockMvc có thể kiểm gì?

Spring Security Test có `opaqueToken()` post-processor để tạo một authenticated principal giả. Nó giúp kiểm `@PreAuthorize`/route authorization; **không bảo đảm custom introspector hoặc HTTP `/introspect` đã được gọi**.

Để kiểm end-to-end, test phải:

1. Khởi động Spring test application context với **security chain thật** và introspection URI trỏ test AS.
2. AS stub nhận `POST /introspect`, xác thực **RS caller credential test**.
3. Stub trả `active:true, iss, aud, scope, exp, tenant_id` theo profile.
4. MockMvc gửi `Authorization: Bearer test-acme-token` tới `/api/tenants/beta/orders/B-81`.
5. Kiểm API từ chối; **không gọi repository hoặc export queue**.
6. Đổi URL thành Acme và test **order ownership** trước khi kỳ vọng thành công.
7. Lặp lại với wrong issuer/audience, missing tenant, token revoked, AS timeout.

Ví dụ skeleton:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class CrossTenantHttpIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void acmeTokenMustNotReadBetaOrder() throws Exception {
    // Test AS trả active=true, tenant_id=acme,
    // iss/aud/scope/exp đúng.
    mvc.perform(get("/api/tenants/beta/orders/B-81")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer test-acme-token"))
        .andExpect(status().isForbidden());
  }
}
```

Đây là **test skeleton, không chạy độc lập**: cần `@SpringBootTest`/`@AutoConfigureMockMvc` hoặc setup tương đương, test AS, route/controller/service/policy và proper test fixture. **Kỳ vọng 403 giả định handler/authorization policy trả 403 khi mismatch**; nếu hệ chọn concealment 404, test phải khớp contract. Nếu authentication fails trước tenant authorization, một 401 có thể là đúng; cần assert nguyên nhân ở đúng layer.

### Những test dễ bị “PASS giả”

- Chỉ test `TenantBoundAccessPolicy.tokenAllowsTenant()` nhưng production route không gọi nó.
- Dùng `@WithMockUser` rồi kết luận opaque token thật có `tenant_id`.
- Test `opaqueToken()` nhưng không test AS introspection HTTP.
- Chạy SQL/RLS test bằng superuser có thể bypass policy.
- Test controller nhưng bỏ background export worker.
- Test một tenant duy nhất, không tạo record **cùng order ID** ở tenant khác.
- Không test **concurrent requests** và DB connection reuse.

**Kết quả tốt cần bằng chứng từ nhiều tầng**, không chỉ unit test của một hàm so chuỗi.

## 39. Checklist production, runbook và các anti-pattern nguy hiểm

### 39.1. Checklist trước khi triển khai

| Kiểm tra | Bằng chứng PASS cần có |
| --- | --- |
| Tenant model là token-bound hay multi-membership? | Versioned AS–RS authorization contract |
| `tenant_id` nghĩa chính xác là gì? | AS metadata schema/semantics document |
| Tenant selector có nguồn nào? | Path/Host/header routing review |
| Tenant từ request có được xem là quyền ngay không? | **Không**; code path kiểm match/membership |
| Issuer/audience đúng resource và tenant trust? | Wrong issuer/audience tests |
| Subject identity có namespace theo issuer không? | Cross-issuer collision test |
| User/service principal được phân biệt? | Client credentials và user-grant tests |
| Tenant-bound token missing `tenant_id` có bị chặn? | Contract negative test |
| Multi-membership token có check membership current? | Membership revoke/timeout tests |
| Scope có được gắn tenant policy đúng? | Roles Acme vs Beta negative tests |
| Object ownership và tenant DB predicate luôn chạy? | Repository/IDOR tests |
| Foreign keys/unique constraints tenant-aware? | Database schema/integrity tests |
| RLS có đúng DB role/transaction không? | App-role, pooled-connection integration test |
| CSRF/session/browser design được đánh giá? | Threat model; không disable vô điều kiện |
| Cache authentication theo token chứ không `sub`? | Two-token different-tenant tests |
| Cache business objects theo authorized tenant? | Cross-tenant cache collision tests |
| Membership/authorization cache có revoke SLO? | Event/TTL/freshness tests |
| AS outage fail closed, không dùng principal cũ? | HTTP timeout/stale cache tests |
| Gateway có strip các forwarded headers giả? | Host/forwarding spoof tests |
| Body DTO ngăn mass assignment? | POST tenant/owner injection tests |
| GraphQL/search/export/batch có tenant filter? | Negative tests từng surface |
| Async jobs dùng trusted tenant provenance? | Queue ACL + worker authorization test |
| Job sau membership revoke có policy rõ? | Deferred-execution test |
| Support/delegation có approval, expiry, audit? | Break-glass access tests |
| DPoP/mTLS có kiểm sender proof mỗi request? | Wrong-key/cert/proof tests |
| Error responses tránh tenant enumeration? | 403/404 concealment review |
| Logs/metrics không lộ raw token/PII? | SIEM/APM/Actuator inspection |
| Tenant rename/reuse có migration policy? | Stable ID/alias/retention test |
| Có runbook xử lý cross-tenant disclosure? | Owner, incident steps, drills |
| Có negative suite chạy mỗi deploy? | CI/CD release gate |

### 39.2. Runbook khi nghi ngờ lộ dữ liệu giữa hai tenants

1. **Khoanh vùng** tenants, API routes, thời gian, object IDs và token/Client profile liên quan; không paste bearer token thô vào incident ticket.
2. **Cô lập đường truy cập** bằng cách tắt feature/route nguy hiểm hoặc thêm deny policy, không mở quyền toàn hệ thống.
3. **Kiểm metadata** từ AS: `active, iss, aud, scope, exp, tenant_id` và contract. Phân biệt token invalid với bug tenant authorization.
4. **Đối chiếu request selector** (path/Host/header/body) với **trusted tenant context** và **database row ownership**.
5. **Rà soát cache keys/values**: cache introspection có key theo `sub` không; business cache có thiếu tenant không?
6. **Kiểm background jobs, queues, exported files và search index** để xác định lộ dữ liệu ngoài REST route.
7. **Đánh giá RLS**: app DB role có bypass không, có reuse connection sai tenant không?
8. **Thu hồi access tokens/grants hoặc tenant memberships liên quan** theo AS/application policy nếu có nguy cơ tiếp tục lạm dụng; không ngộ nhận revoke đồng nghĩa mọi stale cache đã hết.
9. **Bảo vệ bằng chứng và privacy**: audit logs, access events, metadata tối thiểu, IAM và retention.
10. **Sửa toàn bộ đường dữ liệu** từ trusted tenant authorization tới query/cache/queue/download; không chỉ vá `if` ở controller lỗi.
11. **Chạy negative regression tests** với hai tenants có cùng object ID và hai users có cùng subject string ở issuers khác.
12. **Đo hiệu lực khắc phục** trên mọi pods/regions và kiểm tenant permission revocation SLO; cập nhật runbook.

### 39.3. Runbook khi membership service hoặc AS introspection không sẵn sàng

Phân biệt hai dependency:

```text
AS introspection unavailable:
  -> không có bằng chứng token mới đáng tin
  -> dùng cache validation còn TTL nếu policy cho phép
  -> nếu không: fail closed, 503 theo contract nếu handler hỗ trợ

Tenant membership unavailable:
  -> token có thể active, nhưng tenant permission chưa xác minh
  -> dùng membership cache còn hạn theo policy và security risk
  -> nếu không: fail closed; không dùng "tenant mặc định" toàn cục
```

Không:

- Tự thay `tenant_id` thiếu thành tenant đầu tiên trong database.
- Lấy role admin của Acme làm quyền global khi service lỗi.
- Dùng `ThreadLocal` của HTTP request trước.
- Kéo dài TTL vô hạn hoặc bỏ RLS để cứu latency.
- Cho user dùng một raw Bearer token sai issuer/audience.
- Gửi token/Client secret sang introspection URI mới do Client cung cấp.

### 39.4. Những hiểu lầm và anti-pattern phải loại bỏ

1. **“`active:true` nghĩa user có quyền ở mọi tenant.”** Sai: chỉ là token state theo AS context.
2. **“`scope=orders.read` cho phép đọc tất cả orders của mọi tenant.”** Sai: cần tenant và object authorization.
3. **“Tenant trong URL chắc đúng vì đã qua HTTPS.”** HTTPS không chứng minh user được quyền tenant.
4. **“Có `X-Tenant-ID` là đã xác thực tenant.”** Header Client gửi không phải bằng chứng quyền.
5. **“Nếu token thiếu tenant, cứ dùng tenant từ body.”** Sai cho token-bound contract.
6. **“Một user có một tenant mặc định nên không cần check.”** Sai khi user đổi tenant/membership.
7. **“`iss` chính là tenant.”** Không trong mô hình một AS phục vụ nhiều tenants.
8. **“`aud=orders-api` đồng nghĩa `aud=tenant-acme`.”** Không: resource và tenant là hai khái niệm riêng.
9. **“Hai issuers có cùng `sub` là cùng user.”** Sai: subject namespace issuer khác nhau.
10. **“Cùng email chứng minh hai subject ở hai tenants là một tài khoản.”** Không nếu chưa account-linking.
11. **“`client_id` là user ID.”** Sai: đó là OAuth Client identity.
12. **“Role ADMIN ở Acme cho phép ADMIN ở Beta.”** Sai nếu không có delegated/global policy rõ.
13. **“Tenant slug không bao giờ đổi hoặc tái sử dụng.”** Sai: cần canonical immutable ID và migration policy.
14. **“Tên principal là đủ làm object owner key toàn hệ thống.”** Sai nếu thiếu issuer/namespace.
15. **“Opaque token là random string nên không cần audience.”** Sai: audience nằm trong metadata/policy.
16. **“Decode opaque Base64 để biết tenant đáng tin.”** Không: format opaque không bắt buộc mang metadata.
17. **“Dùng query `WHERE order_id=?` là đủ vì order ID khó đoán.”** Sai: ID khó đoán không thay authorization.
18. **“Có RLS là không cần kiểm tenant membership.”** Sai: RLS cần authorized context.
19. **“`SET app.tenant_id` global trên pooled DB connection là vô hại.”** Sai: context có thể rò giữa requests.
20. **“DB superuser test PASS nghĩa RLS chạy trên app role.”** Sai: roles có thể bypass RLS.
21. **“JPA `findById` luôn tự lọc tenant.”** Không nếu chưa thiết kế predicate/ORM filter/RLS đúng.
22. **“Chỉ cần filter một endpoint REST, exports tự an toàn.”** Sai: mọi data access path phải scoped.
23. **“GraphQL nested resolver sẽ kế thừa tenant filter tự động.”** Không mặc định.
24. **“Cache theo orderId là đủ dù tenant IDs overlap.”** Sai: business cache phải tenant-scoped.
25. **“Cache introspection theo `sub` tăng hit ratio mà không đổi quyền.”** Sai: tokens khác scope/tenant/expiry.
26. **“Positive token cache thay thế membership check.”** Sai với mô hình dynamic multi-membership.
27. **“Membership revoke tự biến token inactive theo RFC 7662.”** Không nếu AS policy chưa thiết kế.
28. **“AS timeout có thể bỏ tenant check để giữ uptime.”** Sai: fail-open.
29. **“Membership service timeout có thể dùng role từ request trước.”** Sai: cross-request leakage.
30. **“Worker đọc queue có tenantId nên nó luôn đáng tin.”** Sai: queue origin/integrity phải được kiểm.
31. **“Giữ raw access token trong queue giúp worker xác thực tiện hơn.”** Có thể làm lộ credential/stale grants.
32. **“`@WithMockUser` chứng minh AS introspection trả tenant chính xác.”** Sai: mock bypass.
33. **“`opaqueToken()` trong test luôn gọi AS qua HTTP.”** Không: có thể tạo fake Authentication.
34. **“Giải quyết DPoP/mTLS là đã chống cross-tenant authorization.”** Không: sender-binding và tenant policy độc lập.
35. **“Support role có thể bỏ mọi tenant predicate.”** Chỉ khi có policy cực kỳ rõ, thường không nên.
36. **“Tenant mismatch nên trả toàn bộ thông tin tenant để giải thích 403.”** Sai: dễ tenant enumeration.
37. **“Một trường `tenant_id` luôn có nghĩa giống nhau ở mọi AS.”** Không: phải có schema contract.
38. **“Chỉ cần ghi `tenant_id` trong metrics labels.”** Có thể tạo cardinality/privacy risk.
39. **“Đổi tenant UI chỉ cần thay header, không cần kiểm token/membership.”** Sai trong cả hai mô hình.
40. **“Chặn cross-tenant data leak chỉ là việc của lớp authentication.”** Sai: cần authn, authz, query, cache, storage, jobs.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Tenant confusion khác **token invalid** ở điểm nào?
2. Vì sao `active:true`, đúng `iss` và `aud` vẫn có thể dẫn tới cross-tenant leak?
3. `tenant_id` có phải field bắt buộc của RFC 7662 không?
4. `sub`, `client_id`, `iss`, `aud`, `scope` và `tenant_id` phục vụ những câu hỏi khác nhau nào?
5. Vì sao một AS có thể phục vụ nhiều tenants mà không đặt mỗi tenant thành issuer riêng?
6. Tenant selector qua URL/Host/header khác tenant đã được cấp quyền ra sao?
7. Với **tenant-bound token**, request tenant Beta nhưng token Acme phải xử lý gì?
8. Với **multi-membership token**, cần những bằng chứng nào để cho user làm việc ở Beta?
9. Vì sao user có ADMIN ở Acme không mặc định có ADMIN ở Beta?
10. Khi AS không trả `tenant_id` cho token-bound contract, có được dùng header làm fallback không?
11. Tại sao issuer+subject khác với tenant membership?
12. Vì sao email/username/slug không phải identity key an toàn mặc định?
13. Một token của user dùng `client_credentials` khác token user-bound như thế nào?
14. `hasAuthority("SCOPE_orders.read")` kiểm được gì và không kiểm được gì?
15. Nếu service chỉ kiểm tenant match nhưng query không có tenant predicate thì nguy cơ gì?
16. Vì sao `(tenant_id, order_id)` có thể là composite primary key phù hợp?
17. PostgreSQL RLS cần được đặt trusted tenant context theo transaction như thế nào?
18. Vì sao dùng app DB role có `BYPASSRLS` là sai cho bài test RLS?
19. Khi Client gửi `tenantId=beta` trong POST body Acme, server nên làm gì?
20. Một GraphQL nested resolver có thể làm lộ dữ liệu tenant khác bằng cách nào?
21. Tại sao cache business object theo `orderId` là thiếu khi IDs trùng giữa tenants?
22. Tại sao cache introspection theo `sub` thay vì token fingerprint có thể trộn permissions?
23. Quyền membership bị revoke khi access token còn active được xử lý ra sao?
24. Tại sao membership cache TTL có thể khác introspection cache TTL?
25. Khi membership service lỗi, có được dùng tenant mặc định từ UI không?
26. Tenant context trong ThreadLocal/async worker có những rủi ro nào?
27. Job export chạy sau khi user mất quyền cần policy thời điểm chạy như thế nào?
28. Một support actor cross-tenant hợp lệ cần những ràng buộc approval/expiry/audit nào?
29. Khi có nhiều issuers, vì sao không lấy AS URL trực tiếp từ header Client?
30. DPoP/mTLS sender proof không thay tenant authorization như thế nào?
31. Vì sao token có `cnf.jkt` vẫn cần kiểm DPoP proof tại request?
32. Khi tenant mismatch, lựa chọn 403 vs 404 có ảnh hưởng gì tới data disclosure?
33. Vì sao test `opaqueToken()` của Spring không đủ chứng minh AS introspection chạy?
34. Test database cross-tenant nên chạy với DB role nào?
35. Trong case study export, đâu là ba lỗi ở controller, queue và worker?
36. Cần đo những chỉ số nào để phát hiện cross-tenant leakage và membership staleness?
37. Vì sao đổi tenant slug hoặc reuse slug có thể tạo nhầm quyền nếu không có immutable ID?
38. Token exchange/service credential có thể giúp gì khi orders-api cần gọi billing-api?
39. Khi issuer claim `iss` optional theo RFC, làm sao xác minh issuer trong hệ multi-AS an toàn?
40. Nếu AS revoke token nhưng RS đã cache dương, ranh giới an toàn nào còn cần đo?

### 40.2. Bài tập thực hành: xây SaaS orders-api có tenant isolation

Yêu cầu hệ thống:

```text
Authorization Server: https://auth.example.test
Resource Server: https://orders.example.test
Tenants: acme, beta, gamma
OAuth access token: opaque
Issuer: shared AS cho cả 3 tenants
User: user-42, member Acme và Beta, không member Gamma
API:
  GET  /api/tenants/{tenant}/orders/{id}
  POST /api/tenants/{tenant}/orders
  POST /api/tenants/{tenant}/exports
Storage: PostgreSQL + Redis + object storage
Async: export worker qua message queue
Token state: introspection RFC 7662, revocation/caching
```

**Hãy nộp 12 thành phần:**

1. **Threat model** gồm cross-tenant IDOR, token substitution, tenant header spoofing, DB/cache/queue mix-up, membership revocation.
2. Một **AS–RS contract** cho `active, iss, aud, scope, exp, sub, tenant_id` với lời giải thích trường nào là extension metadata.
3. Một **quyết định rõ** chọn tenant-bound token hay multi-membership token; mô tả cách UI switch tenants.
4. Sơ đồ **request validation → tenant authorization → object authorization** và xác định nguồn có thẩm quyền từng bước.
5. Cấu hình **Spring SecurityFilterChain** cho các routes, scope read/write và issuer/audience policy.
6. Java **`OpaqueTokenIntrospector` decorator** chặn missing/wrong issuer/audience/expiration và kiểm tenant-bound metadata nếu áp dụng.
7. **TenantAccessPolicy** không tin path/header/body tự nó, với negative tests token Acme gọi Beta.
8. Repository có **predicate `tenant_id`**, composite key và PostgreSQL **RLS defense in depth** với DB role thật.
9. Cache key cho **introspection, membership và business objects**, cùng TTL/invalidation và fail-closed policy.
10. Flow **export jobs** với trusted tenant context, queue ACL, worker reauthorization/capability và object storage partition.
11. **Integration tests** qua AS stub, hai tenants có cùng order ID, multi-issuer collision, AS/membership outage, concurrency và DPoP/mTLS nếu hỗ trợ.
12. Runbook **cross-tenant disclosure incident** với log redaction, revoke, cache flush, policy rollback không mở quyền và kiểm tác động dữ liệu.

### 40.3. Tiêu chí đạt bài thực hành

- Không request nào được đọc/ghi order của tenant khác chỉ vì **Bearer token active** và có scope.
- Requested tenant phải được kiểm với **trusted token-bound tenant hoặc membership**; không nhận quyền từ header/path/body.
- Mỗi data access path (REST, search, export, worker, cache, DB) đều giữ **authorized tenant partition**.
- Tenant membership/role có version/TTL/revocation policy và không bị dùng sau khi stale ngoài ngân sách được duyệt.
- Subject và service identities có namespace theo **issuer/tenant/resource khi phù hợp**, không dựa vào email/slug.
- AS/outage/membership service lỗi **fail closed**, không bỏ audience/scope/object/sender-binding.
- Tests có cả **positive paths và negative cross-tenant paths** qua các tầng.

**Ghi nhớ:** **Tránh nhầm tenant** trong hệ thống OAuth 2.0 opaque token không chỉ là thêm `tenant_id` vào introspection response. RS phải **xác minh token qua AS đáng tin** (ít nhất trạng thái active và các metadata bắt buộc theo contract như issuer, audience, scope, expiration), rồi tách **tenant selector do Client chọn** khỏi **tenant đã được cấp quyền**. Với **tenant-bound token**, tenant của request phải khớp metadata được AS xác minh; với **multi-membership token**, RS phải kiểm membership/roles hiện tại ở nguồn có thẩm quyền. Mọi truy vấn, cache, export, queue, file và job phải dùng **authorized tenant context** cùng **object-level authorization**; không tin path/Host/header/body, không trộn `sub` từ nhiều issuers và không lấy scope chung làm quyền toàn bộ tenants. **RLS, TTL/invalidation, DPoP/mTLS, least privilege, fail-closed và negative tests** là các lớp phòng vệ bổ sung. **Token hợp lệ cho một Resource Server không đồng nghĩa quyền truy cập mọi tổ chức mà Resource Server đó phục vụ.**
