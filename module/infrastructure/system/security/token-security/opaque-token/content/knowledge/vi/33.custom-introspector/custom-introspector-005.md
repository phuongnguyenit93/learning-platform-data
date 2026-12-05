# Parse response tùy biến với Custom OpaqueTokenIntrospector trong Spring Security

Một **OAuth 2.0 Resource Server (RS)** nhận opaque access token không thể dựa vào nội dung chuỗi token để tự đọc quyền. RS thường gọi **Authorization Server (AS)** qua endpoint **token introspection** của RFC 7662 để xác minh token còn hiệu lực hay không, audience nào được phép sử dụng, scope gì đã được cấp và thời điểm hết hạn. Trong Spring Security, lớp **`OpaqueTokenIntrospector`** là ranh giới biến token raw thành **`OAuth2AuthenticatedPrincipal` đáng tin**.

Trong hệ thống thực tế, không phải AS nào cũng trả metadata với cách biểu diễn giống hệt mong đợi của ứng dụng. Có nơi bổ sung `permissions` hoặc `tenant_id`, có nơi trả `aud` dạng chuỗi hay danh sách, có nơi cần ánh xạ một scope cũ sang authority mới. Vì vậy người phát triển cần **parse response tùy biến**, nhưng **không được vô tình biến dữ liệu chưa được xác minh thành `Authentication` hợp lệ**.

Bài **“Parse response tùy biến”** thuộc chương **Custom introspector** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun bao quát opaque token trong OAuth 2.0, so sánh với JWT và cách RS xác minh qua introspection, đồng thời quản lý scope, audience, expiration, revocation, caching và chịu lỗi. Bài này tập trung vào **thiết kế parser/adapter an toàn**, chọn đúng điểm mở rộng của Spring Security, xây dựng các ví dụ Java có kiểm tra type, phân biệt HTTP error với `active:false` và kiểm thử các response bất thường.

> **Nguyên tắc bất biến:** Tùy chỉnh **cách biểu diễn metadata** không phải tùy chỉnh **sự thật về hiệu lực token**. Một custom parser không được đổi `active:false` thành `true`, bịa scope/audience/expiration, nuốt lỗi TLS/timeout hoặc tạo principal khi AS chưa xác nhận token.

**Phạm vi công nghệ:** Ví dụ chính theo **Spring Boot 3.x / Spring Security 6.5+** trên Servlet/Spring MVC. Với Spring Security 7 và Spring Boot 4 cần đối chiếu package/API và BOM thật; với WebFlux dùng `ReactiveOpaqueTokenIntrospector`. Mọi hostname và credential là dữ liệu giả.

## 1. Parse response tùy biến thực sự có nghĩa gì?

Cụm từ này có **ba cấp độ khác nhau**, mỗi cấp cần điểm mở rộng khác nhau:

| Cấp độ | Nhu cầu | Nên triển khai ở đâu |
|---|---|---|
| **A. Chuẩn hóa metadata đã được xác minh** | Đổi `aud` chuỗi thành danh sách, kiểm tra `tenant_id`, chỉ giữ field cần dùng | Decorator của `OpaqueTokenIntrospector` sau khi delegate thành công |
| **B. Tùy chỉnh principal/authority mapping** | Scope `order.read` thành `SCOPE_orders:read` theo allowlist; đổi principal name có căn cứ | Decorator hoặc `SpringOpaqueTokenIntrospector#setAuthenticationConverter` |
| **C. Parse wire response đặc thù** | AS trả JSON bọc `data`/`payload`, JSON không theo RFC 7662, content-type riêng | Ưu tiên sửa/adapter tại AS; nếu bất khả thi mới tự xây client + parser + introspector |

**Đừng bắt đầu từ cấp C khi chỉ cần cấp A hoặc B.** Viết lại HTTP client, Basic/mTLS credentials, parser JSON và exception mapping nghĩa là tự nhận nhiều trách nhiệm bảo mật mà framework đã xử lý.

### 1.1. Tình huống minh họa

AS trả response hợp chuẩn với extension:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "permissions": ["order.view", "order.export"]
}
```

RS cần:

1. Xác minh `active=true` qua introspector chuẩn.
2. Đảm bảo `aud` chứa `orders-api`.
3. Đảm bảo `exp` chưa quá hạn theo hợp đồng bảo mật.
4. Đọc `tenant_id` đúng kiểu `String` và không rỗng.
5. Chỉ ánh xạ `order.view` sang `SCOPE_orders:read` khi policy đã cho phép (không cấp quyền mới ngoài AS authorization).
6. Trả principal/authorities với những field thực sự cần cho Orders API.

Đây là **custom metadata parsing**, không nhất thiết là **custom wire protocol**.

## 2. RFC 7662 là hợp đồng nền

Một introspection request thường có dạng:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS-CLIENT-CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE-ACCESS-TOKEN>&token_type_hint=access_token
```

AS trả HTTP 200 với JSON:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "scope": "orders:read orders:write",
  "sub": "employee-123",
  "aud": "orders-api",
  "iss": "https://auth.example.test",
  "iat": 1893451200,
  "exp": 1893456000
}
```

Theo **RFC 7662**, `active` là **trường bắt buộc kiểu JSON boolean**. `scope`, `client_id`, `token_type`, `sub`, `aud`, `iss`, `exp` và nhiều metadata khác **không phải đều bắt buộc theo RFC**. Tuy vậy, AS và RS **có thể cần hợp đồng chặt hơn RFC** khi dùng audience, scope, expiration hoặc tenant để ra quyết định.

### 2.1. Response inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

AS có thể trả inactive cho token đã hết hạn, bị revoke, không tồn tại hoặc một token mà caller RS không được phép biết chi tiết. Theo RFC 7662, khi được hỏi hợp lệ về token inactive, AS **không nên trả thêm metadata không cần thiết** để tránh lộ tình trạng token/user.

### 2.2. Không đánh đồng HTTP 401 với token inactive

| Kết quả từ AS | Cách hiểu | Hành động RS |
|---|---|---|
| HTTP 200 + `{"active":true}` | Token được AS chấp nhận tại thời điểm kiểm tra | Tiếp tục kiểm tra audience/scope/expiry và policy |
| HTTP 200 + `{"active":false}` | Token không được xác nhận active | Authentication failure, thường 401 ở RS |
| HTTP 200 thiếu `active` | Response không hợp lệ | Không cấp principal |
| HTTP 200 `"active":"true"` | Sai type: string không phải boolean | Không cấp principal |
| HTTP 401 từ endpoint introspection | **RS caller** với AS không được xác thực/ủy quyền | Báo lỗi tích hợp, không kết luận token user inactive |
| HTTP 429/5xx/timeout | AS không cung cấp trạng thái đáng tin | Fail closed, phân loại dependency failure |
| HTTP 200 + JSON sai định dạng | Không thể parse đáng tin | Fail closed, ghi safe error code |

**Không viết `Boolean.parseBoolean(String.valueOf(value))` như một cách “dung hòa” mọi giá trị `active`** nếu AS không cung cấp boolean chuẩn; nó có thể che lỗi hợp đồng và biến hệ thống thành parser permissive khó kiểm toán.

## 3. Pipeline Spring Security: nơi parser tham gia

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as SpringOpaqueTokenIntrospector
    participant A as Authorization Server
    participant M as Custom Metadata Mapper
    participant S as SecurityContext
    C->>F: Authorization: Bearer AT1
    F->>P: BearerTokenAuthenticationToken (chưa xác thực)
    P->>I: introspect(AT1)
    I->>A: HTTP POST /introspect + RS credentials
    A-->>I: HTTP 200, active=true + metadata
    I-->>M: Verified OAuth2AuthenticatedPrincipal
    M->>M: Check aud/exp/tenant, map authorities
    M-->>P: Mapped OAuth2AuthenticatedPrincipal
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>F: Authentication thành công
    F->>S: Lưu authentication của request
```

`OpaqueTokenIntrospector` **trả về principal** chứ không trực tiếp trả `Authentication`. `OpaqueTokenAuthenticationProvider` dùng kết quả được xác minh để tạo `BearerTokenAuthentication` theo converter. Vì thế một decorator parse metadata thường nên **trả principal đã được chuẩn hóa**, không thay toàn bộ `AuthenticationProvider` hoặc tự đặt `SecurityContextHolder`.

### 3.1. Khi introspector thất bại

```mermaid
flowchart TD
    A[Bearer token từ request] --> B[Trusted introspector]
    B --> C{AS trả phản hồi đáng tin?}
    C -->|Không, lỗi transport/protocol| X[Fail closed: dependency error]
    C -->|Có| D{active boolean = true?}
    D -->|Không| Y[Authentication failure]
    D -->|Có| E[Verified principal]
    E --> F{aud/exp/tenant đủ theo policy?}
    F -->|Không| Y
    F -->|Có| G[Map metadata/authorities]
    G --> H[BearerTokenAuthentication]
    H --> I[Route/object authorization]
```

**Không có đường `timeout → principal ẩn danh → private API`**. Tùy chọn anonymous chỉ có ý nghĩa khi request **không đưa credential được xác minh** và route policy cho phép, không phải cách cứu một bearer credential không thể kiểm tra.

## 4. Kiểu dữ liệu: raw JSON không giống typed principal

Một wire response JSON có:

```json
{
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Sau khi Spring introspector xử lý, giá trị `principal.getAttribute(...)` **có thể đã được chuyển kiểu**:

- `scope`: có thể là `Collection<String>` thay vì raw space-delimited `String`.
- `aud`: có thể được chuẩn hóa thành danh sách.
- `exp`: có thể thành `Instant` thay vì `Long`.
- `iss`: có thể được converter chuyển thành `URL` hoặc kiểu được profile định nghĩa.
- Extension fields: có thể vẫn là `String`, `List<?>`, `Map<?,?>` từ JSON decoder.

**Không cast tất cả field theo hình dạng JSON ban đầu**. Điều quan trọng là phân biệt **wire parser** (JSON → Java types), **claims converter** (types → canonical claims) và **policy validator** (canonical claims → accept/deny).

### 4.1. Ma trận kiểu dữ liệu đề nghị

| Field | RFC/contract đầu vào | Kiểu sau normalization mong đợi | Khi sai |
|---|---|---|---|
| `active` | JSON boolean | Được trusted introspector xử lý | Reject; không ép từ string/number |
| `scope` | Space-delimited JSON string theo RFC 7662 | Collection các scope độc lập | Reject/omit theo policy; không tự thêm scope |
| `aud` | Audience string hoặc list theo profile/AS | Set/list các audience | Reject khi thiếu hoặc sai trên RS cần audience |
| `exp` | Unix epoch **seconds**, integer khi có | `Instant` | Reject nếu bắt buộc mà thiếu/sai/quá hạn |
| `iat` | Unix epoch seconds khi có | `Instant` | Kiểm tra mốc tương lai bất thường nếu policy yêu cầu |
| `nbf` | Unix epoch seconds khi có | `Instant` | Không chấp nhận trước thời điểm sử dụng |
| `sub` | String identifier | String trong namespace issuer | Không suy email hoặc tenant |
| `client_id` | String | String | Không tự suy ra audience |
| `tenant_id` | Extension String được duyệt | String/identifier riêng từng issuer | Không tin client-supplied header thay thế |
| `permissions` | Extension list/enum theo AS contract | Set<String> trong allowlist | Không cấp quyền tùy ý |
| `cnf` | Confirmation object theo sender-constraint profile | Structured binding metadata | Không thay kiểm tra DPoP/mTLS proof |

**Các extension fields không có nghĩa thống nhất giữa các AS.** Chỉ parser hiểu phiên bản/schema contract đã được thỏa thuận mới nên dùng extension để cấp quyền.

## 5. Năm nguyên tắc thiết kế parser an toàn

### 5.1. Chỉ parse từ nguồn được xác thực

Các metadata quyết định quyền phải đến từ **AS đã được định danh và kết nối qua TLS xác minh**, hoặc backing store tin cậy. Không lấy `scope`, `aud`, `tenant_id`, `role` từ HTTP header do client tự đặt rồi gộp thành verified principal.

### 5.2. Fail closed khi kiểu/field quyết định quyền không hợp lệ

Nếu Orders API bắt buộc `aud=orders-api` nhưng response không có `aud`, parser phải **từ chối**, không gán default audience. Nếu `exp` phải có mà giá trị sai kiểu, cũng không đoán “còn 1 giờ”.

### 5.3. Cho phép extension có kiểm soát

Không nhất thiết reject mọi JSON field lạ vì RFC 7662 cho phép extension. Nhưng **không dùng unknown field để tạo authorities**. Chỉ whitelist những field mà AS/RS đã thống nhất phiên bản, type và ý nghĩa.

### 5.4. Không tự nâng quyền

Một `permissions` string từ AS có thể được ánh xạ sang authority nếu contract cho phép. Không dùng substring `contains("admin")` hoặc tự cấp `ROLE_ADMIN` vì response chứa một field giống tên role. Ánh xạ phải cụ thể và có guard scope/audience/issuer/client cần thiết.

### 5.5. Không làm lộ token trong lỗi parser

Không đính raw `token`, HTTP request body, Basic secret, nguyên response hay stack context chứa credential vào exception/public response. Dùng mã lỗi như `INTROSPECTION_SCHEMA_INVALID`, `AUDIENCE_MISMATCH`, `AS_TIMEOUT` và request ID an toàn.

## 6. Chọn đúng điểm mở rộng của Spring Security

| API / extension point | Dùng để làm gì | Điều cần tránh |
|---|---|---|
| `OpaqueTokenIntrospector` | Xác minh token và trả verified principal | Return principal giả không gọi trusted source |
| Decorator implement `OpaqueTokenIntrospector` | Check audience, exp, tenant; map verified authorities | Nuốt exception delegate rồi tạo `active:true` |
| `SpringOpaqueTokenIntrospector#setAuthenticationConverter` | Tùy chỉnh `OAuth2TokenIntrospectionClaimAccessor` → principal | Nhầm đây là converter tạo HTTP request hay `BearerTokenAuthentication` |
| `OpaqueTokenAuthenticationConverter` | Tạo `Authentication` từ verified principal/token | Chỉ đổi metadata nhưng tự gánh toàn bộ auth factors |
| `ReactiveOpaqueTokenIntrospector` | Tương tự trong WebFlux | Blocking HTTP client trên Reactor event loop |
| AS-side adapter/gateway | Chuyển legacy wire payload thành RFC 7662 | Che lỗi `active=false` hoặc bỏ yêu cầu xác thực |

**Hai converter dễ nhầm:**

```text
SpringOpaqueTokenIntrospector.setAuthenticationConverter(
    Converter<OAuth2TokenIntrospectionClaimAccessor,
              ? extends OAuth2AuthenticatedPrincipal>
)
    -> tạo / tùy chỉnh principal từ claims đã xác minh

OpaqueTokenAuthenticationConverter.convert(
    String rawToken,
    OAuth2AuthenticatedPrincipal verifiedPrincipal
)
    -> tạo Authentication cho Spring Security Provider
```

Khi mục tiêu chỉ là **parse response tùy biến**, hãy ưu tiên **decorator** hoặc **converter tạo principal**, không tự thay authentication filter.

## 7. Cấu hình Spring Boot cơ bản trước khi tùy biến

Với Spring Boot 3.x:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${OAUTH_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_RS_INTROSPECTION_CLIENT_SECRET}
```

Đây là **credential của Resource Server để gọi AS introspection**, không phải token của người dùng. Dùng runtime secret injection, không commit secret thật vào repo hoặc log.

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Chú ý:** Đây là security chain minh họa, cần điều chỉnh CSRF/session/CORS cho API thực tế. `anyRequest().denyAll()` từ chối các route chưa được mở rõ. Với **Bearer-only stateless API không dựa vào cookie**, có thể cấu hình session stateless và CSRF riêng theo threat model; không tắt CSRF theo thói quen ở BFF/cookie-based app.

## 8. Mẫu response extension để custom parser xử lý

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "scope": "orders:read orders:export",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "permissions": ["order.view", "order.export"],
  "policy_version": "orders-v3"
}
```

**Yêu cầu của Orders Resource Server:**

- Chỉ nhận token đã được AS chấp thuận.
- `aud` bắt buộc có `orders-api`.
- `exp` bắt buộc và chưa đến hạn.
- `tenant_id` bắt buộc là non-empty String.
- `permissions` nếu có phải là danh sách String trong allowlist; trường sai kiểu phải từ chối.
- Chỉ mapping `order.view` khi token có `SCOPE_orders:read`; `order.export` cần `SCOPE_orders:export`.
- Không phản chiếu nguyên metadata trong public API hoặc logs.

## 9. Decorator: chuẩn hóa verified principal và kiểm tra policy

Đây là **mẫu ưu tiên** khi AS đã trả RFC 7662 response đúng chuẩn và chỉ có **extension claims tùy biến**. `delegate` vẫn chịu trách nhiệm xác minh `active`/HTTP/credentials; decorator chỉ làm việc trên principal đã được xác minh.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersMetadataIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public OrdersMetadataIntrospector(
            OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = delegate;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Không được bỏ qua bước này.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        if (!hasOrdersAudience(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Instant exp = parseExpiration(verified.getAttribute("exp"));
        if (exp == null || !exp.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Object tenantValue = verified.getAttribute("tenant_id");
        if (!(tenantValue instanceof String tenant) || tenant.isBlank()) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(verified.getAuthorities());

        // Đây là extension field từ verified AS metadata.
        Object permissionsValue = verified.getAttribute("permissions");
        if (permissionsValue != null) {
            if (!(permissionsValue instanceof List<?> permissions)) {
                throw new BadOpaqueTokenException("invalid_token");
            }

            for (Object rawPermission : permissions) {
                if (!(rawPermission instanceof String permission)) {
                    throw new BadOpaqueTokenException("invalid_token");
                }
                switch (permission) {
                    case "order.view" -> {
                        if (hasAuthority(authorities, "SCOPE_orders:read")) {
                            authorities.add(
                                new SimpleGrantedAuthority("ORDER_VIEW"));
                        }
                    }
                    case "order.export" -> {
                        if (hasAuthority(authorities, "SCOPE_orders:export")) {
                            authorities.add(
                                new SimpleGrantedAuthority("ORDER_EXPORT"));
                        }
                    }
                    default -> {
                        // Không cấp quyền cho extension chưa được phê duyệt.
                    }
                }
            }
        }

        Map<String, Object> attributes = verified.getAttributes();
        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), attributes, authorities);
    }

    private static boolean hasOrdersAudience(Object value) {
        if ("orders-api".equals(value)) {
            return true;
        }
        if (value instanceof Collection<?> audiences) {
            return audiences.contains("orders-api");
        }
        return false;
    }

    private static Instant parseExpiration(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (value instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null;
    }

    private static boolean hasAuthority(
            Collection<? extends GrantedAuthority> authorities,
            String required) {
        return authorities.stream()
            .anyMatch(a -> required.equals(a.getAuthority()));
    }
}
```

### 9.1. Vì sao mẫu này an toàn hơn tự parse token?

1. `delegate.introspect(token)` là **điểm kiểm tra tin cậy**. Nếu token inactive hoặc AS không thể xác minh, delegate ném exception; wrapper **không tạo principal**.
2. Audience bắt buộc; không suy từ `client_id` hoặc header `Host`.
3. Expiration bắt buộc theo **policy Orders** và được so với `Clock` inject, giúp test đúng boundary. RFC 7662 không bắt buộc `exp` cho mọi AS.
4. `tenant_id` đúng kiểu mới được dùng; không tự lấy tenant từ query request.
5. `permissions` là extension tùy chọn nhưng nếu xuất hiện sai kiểu thì fail closed.
6. Authority mới chỉ xuất hiện khi **permission extension và OAuth scope tương ứng đều hiện diện**.
7. Không đưa raw token hoặc metadata nhạy cảm vào exception.

### 9.2. Điều kiện và giới hạn của ví dụ

- Mẫu phù hợp **Java 17+** (pattern matching `instanceof` và switch arrow).
- `exp` sau khi Spring xử lý có thể là `Instant`; parser cũng hỗ trợ `Integer`/`Long` từ nguồn đã chuẩn hóa, **không chấp nhận string** hoặc ép số thực.
- Nếu AS trả `aud` là tập giá trị khác (ví dụ URL resource indicator), sửa **allowlist của API** theo contract, không bỏ check.
- Nếu `tenant_id` hoặc `permissions` nằm trong JSON lồng nhau, cần một adapter type-safe bổ sung (xem mục tiếp).
- `DefaultOAuth2AuthenticatedPrincipal` chứa các thuộc tính được giữ lại, nên không serialize nguyên principal ra public response.
- Một authority `ORDER_VIEW` ở đây là **quyền ứng dụng tùy biến**, không phải scope OAuth. Đừng cho `ORDER_VIEW` tự động thay các kiểm tra tenant/object.

## 10. Đăng ký custom introspector trong Spring Boot

Spring Boot sẽ dùng bean kiểu `OpaqueTokenIntrospector` của ứng dụng khi có bean phù hợp, thay vì tự tạo bean mặc định. Vì vậy custom bean phải **chủ động tạo và dùng verified delegate**, không thể giả định Spring “tự introspect thêm lần nữa”.

Ví dụ Spring Security **6.5+**:

```java
package com.example.orders.security;

import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersMetadataIntrospector(delegate, Clock.systemUTC());
    }
}
```

**Chú ý phiên bản:** Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` được ghi nhận từ **Spring Security 6.5**; nếu dự án đang ở Spring Security 6.0–6.4, dùng API tương thích của phiên bản đó hoặc cách cấu hình được tài liệu chính thức của phiên bản cho phép. Không nâng thủ công một JAR bảo mật rời khỏi Spring Boot BOM.

**Không đặt credential thật trong source**; các property trên nên đến từ secret manager/environment injection. Hạn chế quyền introspection caller tại AS và bảo vệ kết nối TLS. Nếu AS yêu cầu mTLS hoặc `private_key_jwt` thay Basic, cần cấu hình HTTP client tương ứng, không mặc định các thuộc tính đơn giản tự đáp ứng mọi client authentication method.

### 10.1. Nhiều beans và nhiều filter chains

Nếu ứng dụng có nhiều `OpaqueTokenIntrospector` beans, phải chỉ rõ bean/chain nào phục vụ API nào. Nếu một filter chain dùng `.introspector(custom)` ở DSL, nó có thể **override** introspector của auto-configuration. Test request thật để xác nhận Orders route không vô tình dùng Payments introspector, và đừng cho client chọn introspection URL bằng request parameter (rủi ro SSRF / untrusted issuer).

## 11. Tùy biến `OAuth2TokenIntrospectionClaimAccessor` bằng converter

Spring Security có thêm điểm mở rộng trực tiếp trên `SpringOpaqueTokenIntrospector`: phương thức **`setAuthenticationConverter(...)`** với converter từ **`OAuth2TokenIntrospectionClaimAccessor`** sang **`OAuth2AuthenticatedPrincipal`** (được ghi nhận từ Spring Security 6.3).

Tên phương thức dễ gây hiểu nhầm: converter này **tạo principal**, không phải trực tiếp tạo `BearerTokenAuthentication`. Sau đó `OpaqueTokenAuthenticationProvider` vẫn chịu trách nhiệm tạo Authentication từ verified principal.

### 11.1. Khi nên dùng converter này?

- Cần đọc `claims.getScopes()`, `claims.getAudience()`, `claims.getExpiresAt()` dưới dạng API có kiểu.
- Cần ánh xạ tên principal theo `sub` hoặc `client_id` mà AS đã xác minh.
- Cần tạo danh sách authorities từ các metadata đã được nhận diện.
- Muốn thêm policy bên trong việc tạo principal, thay vì hậu kiểm ở decorator.

**Converter chỉ được gọi trong luồng introspection đã xác minh**, không phải endpoint public để client gửi raw claims. Tuy vậy, **các quyết định mới do converter đưa ra vẫn phải được kiểm thử và fail closed**.

### 11.2. Ví dụ `setAuthenticationConverter`

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2TokenIntrospectionClaimAccessor;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

public final class ClaimsToPrincipal {

    private ClaimsToPrincipal() {
    }

    public static OAuth2AuthenticatedPrincipal map(
            OAuth2TokenIntrospectionClaimAccessor claims,
            Clock clock) {

        List<String> audience = claims.getAudience();
        if (audience == null || !audience.contains("orders-api")) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Instant expiration = claims.getExpiresAt();
        if (expiration == null || !expiration.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String subject = claims.getSubject();
        String clientId = claims.getClientId();
        if ((subject == null || subject.isBlank())
                && (clientId == null || clientId.isBlank())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String principalName = subject != null && !subject.isBlank()
            ? subject
            : "service:" + clientId;

        List<GrantedAuthority> authorities = new ArrayList<>();
        List<String> scopes = claims.getScopes();
        if (scopes != null) {
            for (String scope : scopes) {
                if (scope == null || scope.isBlank()) {
                    throw new BadOpaqueTokenException("invalid_token");
                }
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // claims.getClaims() đã được trusted introspection xử lý.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName,
            claims.getClaims(),
            authorities);
    }
}
```

Ví dụ gắn converter với `SpringOpaqueTokenIntrospector`:

```java
SpringOpaqueTokenIntrospector introspector =
    SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
        .clientId(clientId)
        .clientSecret(clientSecret)
        .build();

introspector.setAuthenticationConverter(
    claims -> ClaimsToPrincipal.map(claims, Clock.systemUTC()));

return introspector;
```

Các biến `uri`, `clientId`, `clientSecret` là những giá trị đã được inject từ cấu hình an toàn vào method tạo bean, không phải biến toàn cục hay input HTTP từ client. Đoạn code cuối là **phần thân của một method tạo bean**, không phải class Java độc lập.

### 11.3. Vì sao phải tôn trọng scope authority mặc định?

Khi tự dùng `setAuthenticationConverter`, bạn chịu trách nhiệm **tạo authorities phù hợp với hệ thống**. Nếu code chỉ trả `ROLE_USER` và bỏ `SCOPE_orders:read`, mọi `hasAuthority("SCOPE_orders:read")` sẽ thất bại. Nếu code tự gán `ROLE_ADMIN` cho mọi `client_id` chứa chữ `admin`, nó có thể nâng quyền trái phép.

**Lựa chọn đơn giản hơn:** Nếu chỉ cần kiểm tra một field hoặc thêm một authority đã được whitelist, sử dụng **decorator trả verified principal** như mục 9 và giữ default conversion của Spring.

### 11.4. Spring Security 7 và authentication factors

Trong một số phiên bản Spring Security mới có **authentication factor authorities** như `FACTOR_BEARER`. Tùy biến principal authorities hoặc thay `OpaqueTokenAuthenticationConverter` có thể ảnh hưởng những rule sử dụng factor. Khi nâng từ Security 6.x lên 7.x:

- Không giả định danh sách authorities chỉ có `SCOPE_...`.
- Kiểm tra factor handling ở phiên bản dùng thực tế.
- Test authorization rules trước/sau khi đổi converter.
- Không chuyển đổi identity strength thành quyền nghiệp vụ.

## 12. Trường hợp JSON introspection không chuẩn RFC: nên xử lý thế nào?

Giả sử một legacy AS trả:

```json
{
  "active": true,
  "data": {
    "subject": {
      "id": "employee-123",
      "tenant": "tenant-blue"
    },
    "resource": "orders-api",
    "scopes": ["orders:read", "orders:export"],
    "expires_at": "2030-01-01T01:00:00Z"
  },
  "meta": {
    "schema_version": "legacy-v2"
  }
}
```

Đây **không phải response RFC 7662 hoàn chỉnh về cấu trúc metadata** mà Spring mặc định kỳ vọng: `sub`/`scope`/`aud`/`exp` đã bị đặt trong `data` với tên và kiểu riêng. `active` vẫn có ở top-level, nhưng parser mặc định không thể biết ý nghĩa `data.subject.tenant` hay `data.resource` để áp policy.

### 12.1. Ba phương án theo thứ tự ưu tiên

1. **Sửa AS trả thêm các top-level RFC fields**: `sub`, `scope` (space-delimited string), `aud`, `exp` (Unix seconds) trong khi giữ extension `data` nếu cần backward compatibility.
2. **Dùng adapter/gateway tin cậy gần AS** chuyển response legacy thành RFC 7662, bảo toàn `active` và phân quyền introspection caller.
3. **Viết custom HTTP introspector và strict parser trong RS** nếu không thay được AS/adapter; tổ chức phải chấp nhận thêm trách nhiệm về TLS, client credentials, retry, JSON parser, limits, error mapping và contract versioning.

**Không đề xuất sửa Spring Security bằng cách luôn trả `new DefaultOAuth2AuthenticatedPrincipal(...)` từ bất kỳ JSON nào.** Nếu cần cấp C, parser phải được gọi **chỉ sau khi** kết nối, xác thực AS, HTTP status và schema validation đạt.

### 12.2. Sơ đồ adapter

```mermaid
flowchart LR
    RS[Orders Resource Server] --> A[Trusted AS Adapter]
    A --> Legacy[Legacy Introspection Service]
    Legacy -->|Nested JSON| A
    A -->|RFC7662 active + canonical claims| RS
    RS --> V[Verified principal + policy]
    V --> Auth[BearerTokenAuthentication]
```

Adapter phải được xem là **một phần của ranh giới tin cậy**. Nó cần authentication/authorization, TLS, giới hạn audience của caller, và không chuyển `active:false` thành `active:true` chỉ vì payload cũ còn subject data. Đặt adapter ở gateway công khai không có xác thực sẽ tạo bề mặt lộ thông tin token.

## 13. Bộ parse thuần cho nested response: kiểm tra schema nghiêm ngặt

Có thể tách phần **chuyển JSON object → canonical metadata** ra thành một hàm thuần để unit test. Hàm này **không tự gọi AS**; do đó phải chỉ được gọi từ transport layer **đã xác minh response đến từ AS đáng tin**. Dùng nó trên body do public client gửi là không an toàn.

### 13.1. Java 17: Parse legacy envelope sang principal

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

public final class LegacyIntrospectionResponseParser {

    private final Clock clock;

    public LegacyIntrospectionResponseParser(Clock clock) {
        this.clock = clock;
    }

    public OAuth2AuthenticatedPrincipal parse(Map<?, ?> response) {
        // KHÔNG ép Boolean.parseBoolean(String.valueOf(...)).
        if (!Boolean.TRUE.equals(response.get("active"))) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        Map<?, ?> data = requireMap(response.get("data"));
        Map<?, ?> subject = requireMap(data.get("subject"));

        String subjectId = requireString(subject.get("id"));
        String tenant = requireString(subject.get("tenant"));
        String audience = requireString(data.get("resource"));
        if (!"orders-api".equals(audience)) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        String expirationText = requireString(data.get("expires_at"));
        Instant expiration;
        try {
            expiration = Instant.parse(expirationText);
        } catch (DateTimeParseException e) {
            throw new BadOpaqueTokenException("invalid_token");
        }
        if (!expiration.isAfter(clock.instant())) {
            throw new BadOpaqueTokenException("invalid_token");
        }

        List<String> scopes = requireStringList(data.get("scopes"));
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopes) {
            authorities.add(new SimpleGrantedAuthority("SCOPE_" + scope));
        }

        // Chỉ đưa những canonical fields cần thiết vào principal.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("sub", subjectId);
        attributes.put("tenant_id", tenant);
        attributes.put("aud", List.of("orders-api"));
        attributes.put("scope", List.copyOf(scopes));
        attributes.put("exp", expiration);

        return new DefaultOAuth2AuthenticatedPrincipal(
            subjectId, attributes, authorities);
    }

    private static Map<?, ?> requireMap(Object value) {
        if (value instanceof Map<?, ?> map) {
            return map;
        }
        throw new BadOpaqueTokenException("invalid_token");
    }

    private static String requireString(Object value) {
        if (value instanceof String str && !str.isBlank()) {
            return str;
        }
        throw new BadOpaqueTokenException("invalid_token");
    }

    private static List<String> requireStringList(Object value) {
        if (!(value instanceof List<?> list)) {
            throw new BadOpaqueTokenException("invalid_token");
        }
        List<String> result = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof String str) || str.isBlank()) {
                throw new BadOpaqueTokenException("invalid_token");
            }
            result.add(str);
        }
        return List.copyOf(result);
    }
}
```

### 13.2. Những điều parser đã làm đúng

- **`active` bắt buộc `Boolean.TRUE`**, không ép string/number thành boolean.
- `data` và `data.subject` phải là object, không được coi null là object rỗng.
- `sub`, `tenant_id`, `resource` phải là String không rỗng.
- `resource` bắt buộc khớp audience Orders trước khi cấp principal.
- `expires_at` phải parse được ISO-8601 bằng `Instant.parse` và còn hạn.
- `scopes` phải là list các String; không nhận map/null/number hay object lồng nhau.
- Authorities chỉ xuất phát từ danh sách scope của **trusted AS response**.
- Canonical principal chỉ giữ field được duyệt, không đưa toàn bộ `meta`, raw payload và extension không cần thiết.

### 13.3. Những điều parser **chưa** tự làm

Hàm trên **chưa chứng minh**:

- HTTP response đến từ AS đáng tin qua TLS và được authentication đúng.
- Caller RS được AS cho phép introspection token đó.
- Response là JSON được giải mã với giới hạn kích thước/độ sâu.
- HTTP 401/429/5xx đã được phân biệt chính xác.
- Token/RS secret không bị lộ trong HTTP client logs.
- `schema_version` của legacy AS có đúng phiên bản được chấp nhận.
- `exp`/`tenant` vẫn hợp lệ khi policy AS thay đổi sau đó hoặc cache stale.

**Chỉ dùng `LegacyIntrospectionResponseParser.parse(...)` trong một implementation `OpaqueTokenIntrospector` đã xây ranh giới tin cậy đầy đủ.** Mã không phải HTTP client hoàn chỉnh và không thay AS validation. Nếu legacy AS thật sự có schema version, cần xác nhận `meta.schema_version` trong adapter trước khi parse.

## 14. Pseudocode của custom HTTP introspector

Để tránh che lấp các bước an ninh bằng vài dòng HTTP client dễ copy sai, sau đây là **pseudocode quy trình**, không phải implementation network sản xuất:

```text
introspect(rawOpaqueAT):
    require rawOpaqueAT passes token format/length limits

    endpoint = configured_allowlisted_https_AS_endpoint
    callerIdentity = secret_manager.get_introspection_credential()

    response = http.post(
        endpoint,
        contentType = application/x-www-form-urlencoded,
        form = {"token": rawOpaqueAT, "token_type_hint": "access_token"},
        authenticate = callerIdentity,
        timeout = bounded,
        redirects = disabled_or_strictly_allowlisted,
        tlsVerification = mandatory
    )

    if response.status == 401:
        raise AS_CALLER_UNAUTHORIZED  // Không coi rawOpaqueAT invalid.
    if response.status == 429 or response.status >= 500:
        raise AS_UNAVAILABLE
    if response.status != 200:
        raise AS_PROTOCOL_ERROR

    require contentType is expected JSON media type
    require response byte size and nesting depth within limits
    json = parse_json_with_strict_schema_limits(response.body)
    require json is object
    require json.active is JSON boolean

    if json.active == false:
        raise INVALID_ACCESS_TOKEN

    require json.meta.schema_version is allowed
    principal = legacyParser.parse(json)
    require issuer/tenant/client/audience/expiration policies pass
    return principal
```

### 14.1. Không follow redirect tùy tiện

Nếu HTTP client tự follow `302` từ trusted introspection endpoint sang hostname do attacker điều khiển, nó có thể làm lộ **AT trong form body** hoặc RS credential, tùy behavior của thư viện/proxy. Chỉ chấp nhận endpoint đã cấu hình cố định, TLS, redirect policy rõ và không để request user đưa URL cho introspector.

### 14.2. Không coi `token_type_hint` là kết luận bắt buộc

Theo RFC 7662, `token_type_hint` là một hint. AS có thể bỏ qua hoặc dùng để tối ưu tra cứu. **RS vẫn cần xác định đúng access token type/profile qua AS contract**, không coi hint là chứng nhận token đó thật sự là AT. Không để refresh token hoặc ID token được chấp nhận làm Bearer AT của API.

### 14.3. Không log raw HTTP body

Request gửi `token=<opaque AT>` và RS credentials. Response có thể chứa subject/scope/audience/tenant/PII. Không bật wire logging toàn payload khi debug; dùng `request_id`, `AS_HTTP_STATUS_CLASS`, `INTROSPECTION_SCHEMA_INVALID`, duration/latency và kích thước response đã được duyệt.

## 15. Chính sách chuẩn hóa thời gian

Ba trường dễ gây lỗi nhất khi parse:

| Trường | RFC 7662 khi có | Ví dụ lỗi |
|---|---|---|
| `exp` | Unix epoch seconds | Client/AS gửi milliseconds nhưng RS coi là seconds |
| `iat` | Unix epoch seconds | Số âm hoặc tương lai không phù hợp policy |
| `nbf` | Unix epoch seconds | RS bỏ qua token chưa có hiệu lực |

**Không dùng `LocalDateTime.parse` không có múi giờ** để biểu diễn token expiry từ AS. Nên chuẩn hóa về `Instant` UTC và ghi rõ contract:

```java
Instant expiresAt = Instant.ofEpochSecond(1893456000L);
boolean stillValid = Instant.now().isBefore(expiresAt);
```

Nếu một AS legacy dùng `"expires_at":"2030-01-01T01:00:00Z"`, parse bằng `Instant.parse` **chỉ cho đúng field legacy đó**. Không tự lấy ISO string từ `exp` chuẩn mà suy có thể parse như Unix số, vì chuẩn không quy định vậy.

### 15.1. Biên expiration

```text
now < exp  -> có thể còn hiệu lực nếu các điều kiện khác đạt.
now = exp  -> hết hạn.
now > exp  -> hết hạn.
```

**Đừng gia hạn token bằng cách tự cộng 5 phút khi `exp` hết hạn.** Nếu hệ thống cần clock skew handling, nó phải có policy/hợp đồng kiểm chứng và không được khiến RS chấp nhận token vượt lifetime AS đã định một cách tùy tiện.

### 15.2. Overflow / số quá lớn

JSON parser có thể nhận một số thời gian rất lớn; `Instant.ofEpochSecond(...)` có thể ném `DateTimeException` với giá trị không thể biểu diễn. Parser sản xuất nên:

- Giới hạn range `exp` hợp lý theo token policy.
- Bắt lỗi type/range và từ chối bằng mã lỗi an toàn.
- Không đưa raw value vào exception hay logs.
- Test giá trị 0, âm, cực lớn, decimals, strings, null và số kiểu khác.

## 16. Scope, audience và principal name là ba khái niệm khác nhau

```json
{
  "active": true,
  "sub": "employee-123",
  "client_id": "orders-portal",
  "scope": "orders:read",
  "aud": "payments-api"
}
```

Token vẫn có thể **active** và có `scope=orders:read` nhưng **không được phép vào Orders API** vì `aud=payments-api`. Một custom parser không được chỉ nhìn scope rồi bỏ audience.

### 16.1. Không suy audience từ client ID

`client_id` định danh ứng dụng đã xin token, còn `aud` định danh resource được phép nhận token. Một client có thể có nhiều audience. Không có quy tắc “`client_id` chứa orders → `aud=orders-api`”.

### 16.2. `sub` và machine-to-machine token

Token `client_credentials` có thể không có người dùng `sub` theo AS contract. Với service token:

- Xác minh `client_id` và audience theo policy workload.
- Không tạo user `sub` giả như `anonymousUser` để vượt qua object authorization.
- Nếu cần một principal name, dùng service identity đã được AS xác minh và namespace phù hợp.
- Không bỏ qua yêu cầu user-context cho những API bắt buộc hành động thay mặt người dùng.

### 16.3. Không parse scope bằng substring

```text
Granted scopes: ["orders:read-all"]
Required scope: "orders:read"
```

`"orders:read-all".contains("orders:read")` là **true** nhưng hai quyền không đồng nghĩa. Áp exact scope matching, allowlist mapping và các quy tắc ALL-of/ANY-of đã định. Không tự suy `orders:write` bao gồm `orders:read` nếu AS/policy chưa định nghĩa.

## 17. Extension claims cho multi-tenant và quyền nghiệp vụ

Một AS có thể cung cấp:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "sub": "employee-123",
  "tenant_id": "tenant-blue",
  "department": "sales"
}
```

Parser có thể chuẩn hóa `tenant_id` để service dùng, nhưng:

1. `tenant_id` phải đến từ **verified introspection response**, không phải `X-Tenant-ID` mà client tự khai.
2. Resource Server vẫn cần kiểm tra order `123` có thuộc `tenant-blue` hay không.
3. `department=sales` không tự tạo `ROLE_ADMIN`.
4. Nếu AS có nhiều issuer, subject/tenant ID cần được định danh trong **issuer namespace** đáng tin.
5. Thay đổi tenant membership, grant hoặc account status có thể khiến metadata cache stale; có revocation/refresh policy.

### 17.1. Tránh attribute collision

Khi chuẩn hóa legacy field `data.tenant` thành canonical `tenant_id`:

- Nếu response đồng thời có `tenant_id` top-level nhưng khác giá trị, **từ chối** hoặc xử lý theo quy tắc có phiên bản, không âm thầm chọn một.
- Không cho client override `tenant_id` bằng query/header.
- Không dùng một generic merge `attributes.putAll(untrustedJson)`.
- Whitelist field được đưa vào principal để hạn chế PII/secret exposure.

### 17.2. Có nên loại extension không dùng?

Có. `OAuth2AuthenticatedPrincipal#getAttributes()` có thể được đọc bởi nhiều service/controller và vô tình log. Nếu RS chỉ cần `sub`, `aud`, `exp`, `scope`, `tenant_id`, có thể tạo canonical attribute map tối thiểu. Cần giữ những trường framework/converter khác dùng (ví dụ `iat`, `token_type` hoặc `cnf` khi profile yêu cầu), và không làm mất dữ liệu bảo mật cần xác minh.

## 18. `cnf` và sender-constrained token: parse không thay xác minh

AS có thể trả confirmation metadata theo các extension profile. Chẳng hạn một DPoP-bound access token có:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "cnf": {
    "jkt": "<JWK-THUMBPRINT>"
  }
}
```

**Đọc được `cnf.jkt` không tự chứng minh caller sở hữu private key tương ứng.** Đối với DPoP (RFC 9449), RS cần verify proof **của request hiện tại**: JWS signature/key, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi profile yêu cầu, đồng thời so `cnf.jkt` với thumbprint khóa của proof. `Authorization` có thể dùng scheme `DPoP`, không phải luôn Bearer.

Với mTLS certificate-bound token (RFC 8705), AS có thể trả `cnf["x5t#S256"]`; RS/gateway phải xác minh TLS client certificate thực và so thumbprint. **Custom introspector parser không được tự biến một sender-constrained token thành bearer thuần** chỉ vì application chưa có filter kiểm tra proof.

### 18.1. Khi nào cần giữ nguyên `cnf`?

Nếu sender constraint được enforce ở downstream filter hoặc gateway, principal metadata phải giữ `cnf` theo một schema rõ ràng, hoặc truyền thông tin binding tới đúng security component. Ngược lại, không đưa `cnf` vào public API response hoặc log raw proof/certificate để debug.

### 18.2. Không coi token string là claims

Opaque token có thể là chuỗi ngẫu nhiên. Không decode Base64, đếm dấu chấm hoặc regex extract `sub`/`aud` từ raw token để thay introspection. **Một chuỗi giống JWT vẫn có thể bị đưa qua opaque introspection** khi profile thiết kế vậy; validation source là cấu hình AS–RS, không phải format đoán từ client input.

## 19. Phân loại lỗi parser và lỗi xác thực

Custom parser thường nằm ngay tại ranh giới authn, nên việc báo lỗi sai có thể khiến client **logout vô ích**, gây retry storm hoặc bỏ qua vấn đề hạ tầng.

| Lỗi | Ý nghĩa | Kết quả chính sách |
|---|---|---|
| `active:false` | Token không được xác nhận active | `BadOpaqueTokenException` / invalid credential |
| `active` sai type/thiếu | Response không hợp lệ | Protocol/schema error, không tạo principal |
| `exp` thiếu trong profile bắt buộc | Không đủ dữ liệu kiểm tra thời hạn | Fail closed, phân loại contract violation |
| `aud` sai giá trị | Token không dành cho RS | Từ chối credential theo policy |
| `tenant_id` sai type | Metadata không đủ tin để phân quyền tenant | Fail closed |
| `permissions` chứa object bất thường | Extension field không đúng schema | Fail closed, không cấp authorities |
| HTTP 401 từ AS introspection | RS caller auth/client secret sai | Integration/dependency error, không suy token inactive |
| HTTP 403 từ AS | Caller thiếu quyền introspect | Integration/authorization error |
| HTTP 429 | AS rate limit | Bounded retry/backoff hoặc 503 theo contract |
| HTTP 5xx | AS server error | Không cấp quyền, xử lý availability |
| Connect/read timeout | Không nhận trạng thái đáng tin | Fail closed; không chuyển anonymous |
| TLS trust/hostname mismatch | Không bảo đảm danh tính AS | Chặn request và báo security/config error |
| Malformed UTF-8/JSON/depth | Response không thể parse an toàn | Không tạo principal; giới hạn resource usage |
| Response quá lớn | AS/gateway trả payload vượt giới hạn | Reject, tránh memory/CPU DoS |

### 19.1. Vì sao không dùng `BadOpaqueTokenException` cho mọi lỗi?

`BadOpaqueTokenException` biểu diễn token opaque không hợp lệ theo Spring Security API. Dùng nó cho **AS timeout** hoặc **RS credential sai** sẽ khiến operator nghĩ chính access token của user bị revoke, trong khi đó là vấn đề AS/RS integration. Cần **taxonomy nội bộ** và ánh xạ exception ở security layer, vẫn bảo đảm fail closed.

Spring Security cung cấp `OAuth2IntrospectionException` và `BadOpaqueTokenException`, nhưng cách từng loại lỗi đi tới HTTP response còn phụ thuộc provider/filter/entry point của phiên bản. **Không tuyên bố một exception class nhất định luôn tự động trả HTTP 503**; test hành vi thực tế trên stack đã triển khai.

### 19.2. Public response tối thiểu

Khi Bearer token inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Khi AS unavailable:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"code":"AUTH_SERVICE_UNAVAILABLE","request_id":"req-123"}
```

HTTP 503 trên là **API contract mong muốn trong ví dụ**, không phải cam kết mặc định của `SpringOpaqueTokenIntrospector`/Spring Boot. Muốn có response này cần custom error handling **trong security filter chain** nếu lỗi phát sinh trước controller. Không log raw token, Basic secret hoặc full exception context.

## 20. Response parser và khả năng chịu lỗi

Opaque introspection thường thêm một HTTP round-trip vào đường authentication. Custom parsing có thể tăng latency hoặc làm hệ dễ lỗi hơn nếu:

- Parse lại cùng JSON nhiều lần.
- Gọi thêm API identity/profile đồng bộ để bổ sung claims cho mỗi request.
- Retry vô hạn khi AS trả 500/429.
- Cache mọi response kể cả lỗi parser.
- Bắt mọi exception rồi **return principal giả**.
- Đọc response payload không giới hạn dung lượng vào memory.

### 20.1. Thiết kế timeout budget

Giả sử SLO của API là 300 ms:

```text
HTTP request total deadline     300 ms
  TLS/network/introspection      <= budget đã phê duyệt
  JSON parse + validation        <= budget hợp lý
  authorization + business call  <= phần còn lại
```

Không sao chép một timeout mặc định vào production mà không đo. Chọn connection/read timeout, bounded concurrency, circuit breaker và retry budget theo AS latency thực tế; **retry không được vượt deadline request** hoặc tạo amplification khi AS outage.

### 20.2. Không dùng AS outage làm lý do fail-open

```text
try:
    principal = introspector.introspect(token)
catch Timeout:
    return principalWithAllScopes()  # NGUY HIỂM
```

**Không có bằng chứng xác minh token còn hạn thì không tạo authenticated principal.** Nếu có positive cache hợp lệ theo policy, có thể dùng kết quả đã xác minh trong TTL cho phép; không dùng stale cache quá hạn.

## 21. Cache sau parsing: đúng authority nhưng có thể đã cũ

Một cache của custom introspector có thể giữ principal đã chuẩn hóa:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant K as Positive Cache
    participant A as Authorization Server
    C->>R: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, aud, scope, exp, permissions
    R->>R: Parse + normalize verified principal
    R->>K: Cache chính sách, TTL hữu hạn
    Note over A: AT1 bị revoke / đổi quyền
    C->>R: Bearer AT1 lần nữa
    R->>K: Cache lookup
    K-->>R: Có thể còn principal cũ
    R->>A: Introspection sau TTL/invalidation
    A-->>R: active=false
    R-->>C: Từ chối
```

**Vấn đề không chỉ `active` stale:** `scope`, `permissions`, `tenant_id` và policy version có thể thay đổi. Một cache có `active:true` và `ORDER_EXPORT` cũ có thể tiếp tục cấp quyền quá mức sau khi AS revoke grant.

### 21.1. TTL dương

```text
positive_cache_ttl_seconds =
    min(configured_ttl_seconds,
        max(0, token_exp_epoch_seconds - current_epoch_seconds))
```

Đây là công thức giới hạn bảo thủ khi `exp` có mặt và đáng tin. Nếu `exp` vắng, không suy rằng được cache vô hạn. Đối với Orders parser ví dụ, `exp` là bắt buộc; nếu thiếu, token bị từ chối.

### 21.2. Ràng buộc cache key

Không dùng raw token làm Redis key/log khi có thể tạo HMAC fingerprint. Cache key cần phản ánh các yếu tố khiến kết quả xác minh khác nhau:

- AS/issuer tin cậy.
- Token fingerprint có domain separation và key management.
- Audience/resource và introspection caller context khi AS giới hạn metadata theo caller.
- Policy/schema version của parser.
- Các thuộc tính binding bắt buộc khi thiết kế yêu cầu.

**Không dùng verified principal của Payments API ở Orders API chỉ vì token string trùng**. Không để client tự chọn AS endpoint hoặc cache namespace.

### 21.3. Cache invalidation không phải tức thời

AS revoke token rồi trả `active:false` nhưng cache ở RS có thể giữ principal đến TTL hoặc khi nhận event invalidation. Cần đo **revocation-to-denial SLO** trên đường API thật; có thể cần invalidation theo grant/client/session/security epoch. Không tuyên bố “opaque luôn revoke tức thì” khi cache chưa được xóa.

### 21.4. Parser change làm cache sai schema

Nếu chuyển parser từ `orders-v2` sang `orders-v3` và đổi ý nghĩa `permissions`, cache principal cũ có thể không còn hợp lệ. Cần invalidation/TTL hoặc cache key chứa **parser/policy version**, cùng kế hoạch rollout an toàn nhiều RS instances.

## 22. Privacy: parser là điểm giảm dữ liệu

AS introspection response có thể chứa `sub`, `username`, `email` (extension), client ID, device, tenant, roles và transaction/session metadata. Chỉ cần một controller serialize `principal.getAttributes()` là có thể lộ thông tin không dành cho client.

### 22.1. Nên giữ field nào?

| Field | Cần cho Orders API? | Chính sách |
|---|---|---|
| `sub` | Có nếu token đại diện user | Giữ identifier đúng issuer/tenant |
| `aud` | Có | Giữ để xác minh resource |
| `scope` | Có | Giữ canonical list cho authorization |
| `exp` | Có | Giữ Instant để TTL/lifetime |
| `tenant_id` | Có nếu multi-tenant | Giữ và phân quyền |
| `cnf` | Có khi sender constraint | Chỉ chuyển tới component xác minh proof |
| `username`/`email` | Thường không | Không giữ nếu service không cần |
| `device_info` | Tùy policy | Hạn chế, tránh telemetry |
| `raw_token` | Không phải metadata response nên lưu | Không đưa vào attributes |

**Opaque token không tự tạo privacy hoàn hảo.** Raw string không chứa claims đọc được, nhưng AS response và principal/cache/log vẫn có thể liên kết với người dùng. Parser có thể thực hiện **data minimization**, song không tự xóa những bản sao đã phát tán ở log hoặc AS.

### 22.2. Không coi hash/HMAC là vô danh

HMAC fingerprint của token dùng correlation/cache có thể vẫn liên kết được với subject/grant qua hệ thống. Nó không phải bearer credential nếu được thiết kế đúng, nhưng vẫn cần quyền truy cập và retention policy phù hợp. Không dùng token raw làm metric label.

## 23. Test unit: đúng type, đúng audience và authority

Hàm parser an toàn cần các kiểm thử **cả nhánh chấp nhận lẫn từ chối**. Với decorator `OrdersMetadataIntrospector`, có thể dùng verified delegate giả chỉ trong unit test.

### 23.1. Ví dụ JUnit 5 cho decorator

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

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

class OrdersMetadataIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC);

    @Test
    void mapsVerifiedPermissionsWithoutGrantingUncheckedScope() {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "sub", "employee-123",
                    "aud", List.of("orders-api"),
                    "exp", Instant.parse("2030-01-01T01:00:00Z"),
                    "tenant_id", "tenant-blue",
                    "permissions", List.of("order.view", "order.export")
                ),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

        OpaqueTokenIntrospector fakeVerified = token -> principal;
        var parser = new OrdersMetadataIntrospector(fakeVerified, CLOCK);

        var result = parser.introspect("FAKE_UNIT_TEST_AT");
        assertEquals("employee-123", result.getName());
        assertTrue(has(result, "ORDER_VIEW"));
        assertFalse(has(result, "ORDER_EXPORT"));
    }

    @Test
    void rejectsWrongAudience() {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "aud", List.of("payments-api"),
                    "exp", Instant.parse("2030-01-01T01:00:00Z"),
                    "tenant_id", "tenant-blue"
                ),
                List.of());

        var parser = new OrdersMetadataIntrospector(
            token -> principal, CLOCK);

        assertThrows(BadOpaqueTokenException.class,
            () -> parser.introspect("FAKE_UNIT_TEST_AT"));
    }

    private static boolean has(
            OAuth2AuthenticatedPrincipal principal, String authority) {
        return principal.getAuthorities().stream()
            .anyMatch(a -> authority.equals(a.getAuthority()));
    }
}
```

**Đây là unit test cho mapping logic**, không phải test AS. `fakeVerified` giả định principal đã được xác minh; không dùng lambda này trong production. Test chính xác: `ORDER_VIEW` được thêm vì `order.view` + `SCOPE_orders:read`; `ORDER_EXPORT` không được thêm dù extension có `order.export`, vì thiếu `SCOPE_orders:export`.

### 23.2. Test boundary expiration

- `exp` sau clock → có thể chấp nhận nếu policy khác đạt.
- `exp == now` → từ chối.
- `exp` trước clock → từ chối.
- `exp` null/thiếu/sai type → từ chối theo Orders contract.
- `exp` là milliseconds nhầm seconds → phát hiện qua schema/range policy và test.

Sử dụng `Clock.fixed(...)` để test không phụ thuộc thời gian chạy và tránh flaky tests. Nếu custom parser nhận `Instant`, không tự cộng thời gian sống cho token.

## 24. Test unit cho nested legacy schema

Mẫu parser ở mục 13 có `Clock` inject, nên dễ test:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class LegacyIntrospectionResponseParserTest {

    private final LegacyIntrospectionResponseParser parser =
        new LegacyIntrospectionResponseParser(
            Clock.fixed(
                Instant.parse("2030-01-01T00:00:00Z"),
                ZoneOffset.UTC));

    private Map<String, Object> validResponse() {
        return Map.of(
            "active", true,
            "data", Map.of(
                "subject", Map.of(
                    "id", "employee-123",
                    "tenant", "tenant-blue"
                ),
                "resource", "orders-api",
                "scopes", List.of("orders:read"),
                "expires_at", "2030-01-01T01:00:00Z"
            )
        );
    }

    @Test
    void acceptsStrictValidEnvelope() {
        var principal = parser.parse(validResponse());
        assertEquals("employee-123", principal.getName());
        assertEquals("tenant-blue", principal.getAttribute("tenant_id"));
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsInactiveToken() {
        assertThrows(BadOpaqueTokenException.class,
            () -> parser.parse(Map.of("active", false)));
    }

    @Test
    void rejectsStringActiveInsteadOfBoolean() {
        assertThrows(BadOpaqueTokenException.class,
            () -> parser.parse(Map.of("active", "true")));
    }
}
```

Thêm negative cases cho `data=null`, `subject` không phải object, `scopes` là string/map, `expires_at` thiếu hoặc sai, `resource` không đúng, giá trị thời gian sát boundary và JSON quá lớn (ở transport/parser boundary).

**Chú ý:** Hàm `parser.parse(Map)` không tự xác minh nguồn gốc response. Test của nó **chỉ xác nhận schema mapping**, không chứng minh RFC 7662 HTTP exchange an toàn.

## 25. HTTP integration test: không được mock mất ranh giới tin cậy

Unit tests trên chưa trả lời: **RS có thật sự gửi token đến AS, xác thực client, nhận JSON, parse active và từ chối khi AS outage?**

Với WireMock, MockWebServer hoặc HTTP stub tương đương trong môi trường test, hãy chạy **real HTTP filter/provider/introspector**:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Test Client
    participant F as Bearer Filter
    participant I as Actual Custom Introspector
    participant M as Mock AS Endpoint
    participant V as Parsed Principal + Policy
    T->>F: GET /api/orders/123 + Bearer FAKE_AT
    F->>I: introspect(FAKE_AT)
    I->>M: POST /introspect, token=FAKE_AT + RS test credential
    M-->>I: HTTP 200, active=true + JSON fields
    I->>V: Normalize/validate response
    V-->>F: Principal with approved authorities
    F-->>T: HTTP result sau authorization
```

### 25.1. Các assertion quan trọng

1. Request `Authorization: Bearer FAKE_AT` tới RS làm introspection **đúng AS test endpoint**.
2. Outbound request dùng `POST` form `token=FAKE_AT` và credential **riêng của RS**.
3. HTTP 200 `active:true` đủ metadata tạo verified principal đúng audience/scope.
4. HTTP 200 `active:false` **không** tạo principal và controller protected không chạy.
5. HTTP 401 tại AS **không** bị coi là `active:false` do user AT.
6. HTTP 5xx/timeout/invalid JSON không tạo authenticated principal, không dùng stale cache quá hạn.
7. JSON `active:"true"`/`active:1`/thiếu `active` không được chấp nhận.
8. Legacy schema chỉ được chuyển khi version/contract phù hợp, không tự động parse mọi payload.
9. Không lộ raw token hoặc RS client secret trong logs, traces, exceptions/public response.
10. Scope/audience và domain object authorization vẫn chạy **sau** authentication.

### 25.2. Không nhầm với `MockMvc opaqueToken()`

`spring-security-test` có `opaqueToken()` để dựng một authenticated principal trong MVC tests. Nó hữu ích cho authorization rules, **nhưng không gọi HTTP introspection**. Muốn test custom response parser, phải tạo test **trực tiếp vào parser** và test **filter + actual introspection client qua AS stub**, không chỉ `mvc.perform(...with(opaqueToken()))`.

## 26. Tình huống 1: AS đổi kiểu `scope` từ chuỗi sang array

Trước khi nâng cấp, AS trả:

```json
{"active":true,"scope":"orders:read orders:write","aud":"orders-api"}
```

Sau nâng cấp, AS trả:

```json
{"active":true,"scope":["orders:read","orders:write"],"aud":"orders-api"}
```

**Đây là thay đổi schema đáng kể.** RFC 7662 định nghĩa `scope` là **chuỗi** các scope phân tách bằng dấu cách. Array là extension/legacy convention, không phải biểu diễn chuẩn cho field `scope`.

**Cách xử lý ưu tiên:** sửa AS hoặc adapter trả lại chuỗi chuẩn và kiểm tra contract version. Không tự đổi `scope` từ mọi kiểu giá trị một cách âm thầm để tránh cấp nhầm authority khi payload không mong đợi.

Nếu cần hỗ trợ quá trình migration:

- Xác định **hai profile version được cho phép**, không nhận tùy ý tất cả shapes.
- Đảm bảo cả hai đều chỉ chứa các scope theo grammar/allowlist đúng.
- Có canary/metrics phát hiện số lượng response legacy vs canonical.
- Giới hạn thời gian hỗ trợ schema cũ.
- Test rằng mixed type/unknown scope **không nâng quyền**.

## 27. Tình huống 2: nested tenant claims và conflicting metadata

AS trả:

```json
{
  "active": true,
  "sub": "employee-123",
  "tenant_id": "tenant-red",
  "data": {
    "tenant": "tenant-blue"
  }
}
```

Một parser permissive dùng `data.tenant` nhưng authorization service khác dùng `tenant_id` top-level có thể tạo **tenant confusion**. Cùng authenticated principal có hai nguồn “tenant” mâu thuẫn.

**Hướng xử lý:** quy định canonical source theo AS contract, versioning và validation. Nếu cả hai cùng xuất hiện nhưng khác nhau, **fail closed** hoặc yêu cầu AS sửa dữ liệu; không “chọn cái đầu tiên có giá trị”. Không cho caller đặt `X-Tenant-ID` để thay kết quả đã xác minh.

Ngay cả khi tenant metadata hợp lệ, service vẫn phải kiểm tra object `order-123` thuộc tenant nào. **Tenant từ token không tự biến caller thành owner của mọi object**.

## 28. Tình huống 3: HTTP 401 của introspection bị parse thành invalid token

RS vừa rotate introspection `client_secret` nhưng một số pod vẫn dùng secret cũ. AS trả **HTTP 401** cho caller RS. Custom parser có logic:

```text
if status != 200:
    throw BadOpaqueTokenException("invalid_token")
```

Hậu quả: tất cả user bị trả 401, client tự refresh hoặc đăng nhập lại, tăng tải AS; log cho biết “invalid_token” mà không thấy cấu hình secret deployment sai.

**Sửa:** tách rõ `AS_CALLER_UNAUTHORIZED` với `TOKEN_INACTIVE`, triển khai secret rotation có overlap/canary và không in secret trong log. Authentication vẫn fail closed; outward status phải được test theo error contract, có thể `503` thay vì 401 đối với AS credential/config lỗi.

## 29. Tình huống 4: Cache giữ permission cũ sau khi revoke

RS cache principal:

```text
AT1 verified:
  aud = orders-api
  scope = orders:read
  permissions = [order.view, order.export]
  exp = 12:00

11:55  AS revoke AT1 hoặc bỏ order.export
11:56  RS cache cũ còn TTL -> vẫn cấp ORDER_EXPORT
```

Parser có thể đúng ở thời điểm introspect nhưng **quyết định cached principal không còn mới**. Giải pháp bao gồm:

- TTL dương ngắn và không vượt `exp`.
- Revoke/invalidation theo grant/client/subject hoặc policy epoch.
- Cấp quyền bổ sung ít nhất có thể.
- Test revocation-to-denial trên tất cả RS instances.
- Không coi `active:true` đã cache là sự thật vĩnh viễn.

## 30. Tình huống 5: AS trả payload chứa hàng nghìn permissions

Một AS/gateway bị lỗi trả một JSON `permissions` dài hàng chục nghìn phần tử, nested depth lớn và các object lạ. Nếu parser dùng `String.valueOf(...)` để convert mọi object rồi tạo authorities, có thể gây:

- CPU và memory pressure, tăng latency authentication.
- High-cardinality authority sets và log/metrics.
- Bất ngờ tạo authority không được duyệt.
- DoS khi request Bearer giả kích hoạt introspection nhiều lần.

**Biện pháp:**

1. Giới hạn response byte size và JSON depth **trước khi deserialize**.
2. Giới hạn số lượng scopes/permissions và độ dài từng chuỗi trong parser.
3. Kiểm tra schema/allowlist; unknown permission không cấp quyền.
4. Không append toàn bộ nguyên response vào exception/log.
5. Rate-limit request Bearer bất thường và bounded concurrency tới AS.
6. Có integration test vượt size/depth/element count để chứng minh fail closed.

## 31. Observable parsing: logs không chứa credential

Một safe event khi parser từ chối metadata:

```json
{
  "event_code": "INTROSPECTION_SCHEMA_INVALID",
  "request_id": "req-123",
  "resource_server": "orders-api",
  "issuer_alias": "trusted-as",
  "schema_version": "legacy-v2",
  "reason_category": "INVALID_AUDIENCE_TYPE",
  "latency_ms": 42
}
```

Không log:

```text
Authorization: Bearer <RAW_ACCESS_TOKEN>
Authorization: Basic <RS_CREDENTIAL>
token=<RAW_ACCESS_TOKEN>
full_introspection_response={"sub":"...","tenant_id":"..."}
```

### 31.1. Metrics đề nghị

| Metric/event | Mục đích |
|---|---|
| `introspection_requests_total` | Số lượt RS gọi AS |
| `introspection_latency_p95/p99` | Phân tích latency authentication |
| `introspection_active_false_total` | Theo dõi token không active |
| `introspection_transport_error_total` | AS timeout/TLS/5xx |
| `introspection_schema_invalid_total` | Contract drift/JSON malformed |
| `introspection_legacy_schema_total` | Migration từ format cũ |
| `introspection_audience_denied_total` | Token substitution attempt/misconfig |
| `introspection_expired_total` | Token hết hạn theo policy |
| `introspection_permissions_ignored_total` | Unknown extension bị bỏ qua |
| `introspection_cache_hit_total` | Chỉ khi có cache custom |
| `revocation_to_denial_seconds` | Độ trễ revoke trên RS |
| `raw_token_telemetry_leak_test_failed` | Sentinel/secret redaction test vi phạm |

Không dùng raw AT/RT, `sub`, email, client secret, JSON payload hoặc HMAC fingerprint làm metric label tùy tiện. Có thể dùng `schema_version` và `reason_code` từ allowlist để tránh cardinality và rủi ro privacy.

## 32. Ma trận kiểm thử response parser

Ma trận dưới đây bao gồm **wire protocol**, **schema/type validation**, **principal/authority mapping**, **OAuth policy** và **fault tolerance**. Không chỉ test happy path `active:true`.

| Test case | Đầu vào hoặc điều kiện | Kỳ vọng |
|---|---|---|
| `active:true` JSON boolean | HTTP 200 từ AS đáng tin | Cho parse metadata tiếp |
| `active:false` JSON boolean | HTTP 200 | Không trả principal |
| `active` bị thiếu | HTTP 200 `{"scope":"orders:read"}` | Fail closed |
| `active:"true"` | Sai kiểu String | Reject, không ép thành boolean |
| `active:1` | Sai kiểu Number | Reject |
| `active:null` | Trường null | Reject |
| `active:true` nhưng empty body khác | JSON incomplete | Không bịa field bắt buộc |
| JSON root array | `[{"active":true}]` | Reject schema |
| JSON root scalar | `true` hoặc `"ok"` | Reject schema |
| JSON duplicate `active` | Hai key conflicting | Parser policy từ chối/không cho nhập nhằng |
| JSON malformed | Thiếu dấu ngoặc, encoding sai | Reject, không log nguyên body |
| JSON vượt byte size | Payload quá lớn | Bị chặn trước deserialize |
| JSON nesting quá sâu | Nested map/list lớn | Bị chặn theo giới hạn parser |
| HTTP Content-Type sai | `text/html` hoặc binary | Reject hoặc xử lý rõ theo contract |
| HTTP 401 AS | RS caller client-secret sai | Không tự gán token user invalid |
| HTTP 429 AS | Rate limit | Fail closed, bounded retry/backoff |
| HTTP 500/503 AS | Dependency outage | Không tạo principal |
| TLS hostname mismatch | Kết nối đến AS không đáng tin | Fail closed |
| AS URL do client quyết định | Introspection URI từ header | Từ chối cấu hình nguy hiểm/SSRF |
| Redirect đến host khác | AS trả 302 | Không forward token/secret ngoài allowlist |
| `scope` string chuẩn | `orders:read orders:write` | Map exact authorities `SCOPE_...` |
| `scope` array không chuẩn | `["orders:read"]` | Chỉ chấp nhận khi legacy adapter/version cho phép |
| `scope` number/null/map | Sai type | Reject/deny theo contract |
| `scope` chứa substring | `orders:read-all` | Không tự cấp `orders:read` |
| Scope alias | `order.read` với approved mapping | Chỉ map alias theo allowlist |
| `scope` lặp | Duplicate values | Dedupe hoặc policy rõ, không thêm quyền |
| `scope` quá dài | Thousands of scopes | Reject theo size/count limit |
| `aud` string | `orders-api` | Chấp nhận nếu đúng |
| `aud` list | `["orders-api","other-api"]` | Membership check theo contract |
| `aud` wrong audience | `payments-api` | Reject |
| `aud` thiếu | Orders yêu cầu audience | Reject |
| `aud` không đúng type | `42`/map/null | Reject |
| `client_id` đúng, `aud` sai | Known client | Reject; hai field không tương đương |
| `exp` Instant | Sau giờ test | Chấp nhận nếu policy khác đạt |
| `exp` bằng giờ test | Boundary | Reject |
| `exp` quá khứ | Expired | Reject |
| `exp` bị thiếu | Orders bắt buộc | Reject |
| `exp` string | Không đúng canonical profile | Reject, trừ legacy parser đúng version |
| `exp` milliseconds | 13-digit number | Detect contract drift/range violation |
| `exp` overflow | Epoch cực lớn | Reject có mã lỗi an toàn |
| `iat` tương lai bất thường | Theo policy AS | Reject/alert khi policy yêu cầu |
| `nbf` trong tương lai | Theo token profile | Không chấp nhận sớm |
| `tenant_id` String hợp lệ | `tenant-blue` | Dùng cho tenant authorization |
| `tenant_id` missing | Multi-tenant API bắt buộc | Reject |
| `tenant_id` map/list/number | Sai type | Reject |
| `tenant_id` trùng nguồn mâu thuẫn | Top-level và nested khác nhau | Reject/schema conflict |
| `permissions` đúng list | `["order.view"]` | Chỉ map allowed permission |
| `permissions` string | `"order.view"` thay list | Reject khi contract bắt list |
| `permissions` chứa object | Mixed types | Reject |
| `permissions` unknown | `admin.everything` | Không cấp authority |
| `permissions` có quyền nhưng scope thiếu | `order.export`, không có `orders:export` | Không cấp `ORDER_EXPORT` |
| `permissions` và scope hợp lệ | Cả hai cùng có export | Cấp `ORDER_EXPORT` nếu policy cho phép |
| `permissions` quá nhiều phần tử | 10000 entries | Reject/quota |
| `sub` tồn tại | User token hợp lệ | Tên principal đúng hợp đồng |
| `sub` thiếu trong service token | Có `client_id` hợp lệ | Service identity theo policy, không bịa user |
| ID token gửi nhầm RS | OIDC ID token, không đúng AT contract | Reject |
| Refresh token gửi nhầm RS | RT không phải AT | Reject |
| `cnf.jkt` có mặt | DPoP-bound AT | RS vẫn phải verify proof của request |
| `cnf["x5t#S256"]` có mặt | mTLS-bound AT | RS vẫn phải verify client certificate |
| `cnf` thiếu khi profile bắt buộc | Sender-constrained endpoint | Reject |
| `active:false` có thêm metadata | AS trả PII không cần | Không sử dụng/tiết lộ metadata |
| Legacy `data` đúng | `schema_version` approved | Parser tạo canonical principal |
| Legacy `data` sai type | String thay map | Reject |
| Legacy expired ISO time | `expires_at` bằng giờ test | Reject |
| Legacy unknown version | `legacy-v999` | Reject/alert, không guess schema |
| Decorator bị bypass | Bean/chain dùng introspector mặc định | Integration test phải phát hiện audience check vắng |
| Custom converter mất authorities | Chỉ còn `ROLE_USER` | Test phải phát hiện mất `SCOPE_...` |
| AS revoke token | `active:false` ở lần gọi mới | RS deny |
| Cache dương sau revoke | TTL còn hạn | Đo revocation-to-denial SLO |
| Cache vượt `exp` | Positive result quá hạn | Không được dùng |
| AS timeout không cache | Không xác minh được | Fail closed |
| Parser logs | Sentinel raw token | Không xuất hiện ở bất kỳ sink |
| Multi-AS | Token từ issuer không nằm allowlist | Reject |
| Public route không token | Không Authorization | Không gọi introspection |

### 32.1. Tại sao cần hai tầng test?

**Unit tests** giúp xác minh parser đúng với giá trị Java ở mọi nhánh sai kiểu; **HTTP integration tests** mới chứng minh AS response thực được xử lý qua authentication filter, client credentials, network transport và exception translation. Khi đổi Spring Security/BOM, chạy lại cả hai nhóm; đừng dựa vào một `MockMvc opaqueToken()` test giả lập để tuyên bố parser thực hoạt động.

## 33. Những hiểu lầm phổ biến

**“Parse response tùy biến nghĩa là có thể bỏ qua `active`.”** Sai. `active` là điều kiện cốt lõi theo RFC 7662; custom parsing không được cấp quyền khi AS nói inactive.

**“RFC 7662 bắt buộc mọi response phải có `aud`, `sub`, `exp`.”** Sai. Chúng là các metadata tùy chọn theo RFC; **RS có thể bắt buộc theo contract riêng**.

**“HTTP 200 từ introspection nghĩa token active.”** Sai. HTTP 200 có thể mang `active:false`.

**“HTTP 401 từ introspection chứng minh bearer AT của user hết hạn.”** Sai. Nó thường là lỗi caller RS với AS.

**“Response `active:"true"` tương đương boolean `active:true`.”** Không theo chuẩn JSON/RFC; ép kiểu permissive che lỗi contract.

**“Scope là danh sách ở mọi JSON response chuẩn.”** Sai. RFC 7662 dùng space-delimited string; Spring may normalize to collection in principal.

**“`exp` luôn là Java `Long`.”** Sai. Sau Spring claims converter có thể là `Instant`; cần hiểu tầng representation.

**“`Instant.parse` nên dùng cho tất cả `exp`.”** Không. RFC `exp` là Unix epoch seconds, ISO string chỉ thuộc contract legacy cụ thể.

**“`client_id` có thể thay `aud` vì đều là chuỗi.”** Sai. Client và resource identity khác nhau.

**“Mọi extension claim đều đáng tin để cấp ROLE.”** Sai. Dữ liệu đến từ AS đáng tin vẫn cần schema, allowlist và policy authorization.

**“`permissions` chứa `admin` thì có thể gán `ROLE_ADMIN`.”** Không. Cần quyền được cấp đúng issuer/audience/scope và mapping được phê duyệt.

**“AS trả `tenant_id` nên không cần kiểm tra order.owner.”** Sai. Scope/audience/tenant từ token không chứng minh quyền trên object.

**“Opaque access token có thể decode thành JSON để lấy claims.”** Không tự suy; opaque thường chỉ là secret/reference, AS quyết định metadata.

**“Một custom `OpaqueTokenIntrospector` tự động được Spring bọc bởi default introspector.”** Không mặc nhiên. Custom bean có thể **thay thế default**; phải delegate đến nguồn tin cậy.

**“`setAuthenticationConverter` tạo `BearerTokenAuthentication` trực tiếp.”** Sai. Nó tùy chỉnh principal; provider/converter khác mới tạo Authentication.

**“Muốn map một authority phải tự thay Bearer filter.”** Không. Dùng decorator hoặc claims converter đúng lớp đơn giản hơn.

**“JSON parsing ở controller cũng an toàn vì đã có header Bearer.”** Không. Controller không nên tự coi raw payload là verified principal.

**“AS timeout thì tạo principal tạm với ít scope sẽ an toàn.”** Không. Không có kết quả xác minh thì không thể tùy tiện coi caller authenticated.

**“Mọi AS lỗi nên báo `invalid_token`.”** Không. Điều đó che lỗi TLS/secret/outage và gây retry/relogin storm.

**“Chỉ cần thêm positive cache là giải quyết AS outage.”** Không. Cache có stale-window và cần TTL, revoke SLO, issuer/resource binding.

**“Hủy cache key không liên quan privacy.”** Không. Cached principal có thể chứa subject/tenant/PII.

**“DPoP/mTLS chỉ cần parse `cnf`.”** Sai. Proof/cert của request hiện tại vẫn phải được verify.

**“`OAuth2AuthenticatedPrincipal#getAttributes()` an toàn để trả API.”** Không. Attributes có thể chứa claims nội bộ và dữ liệu cá nhân.

**“Unit test tạo fake principal chứng minh HTTP AS config đúng.”** Sai. Cần AS stub integration.

**“Để debug, log toàn bộ introspection response sẽ nhanh hơn.”** Nguy hiểm. Nó có thể lộ token/client secret/PII và nhân bản sang APM/alerts.

**“Unknown JSON field phải luôn khiến RFC introspection thất bại.”** Không nhất thiết; RFC cho phép extension. **Unknown field không được dùng để nâng quyền**; field quyết định policy sai kiểu phải bị xử lý nghiêm ngặt.

**“Không biết schema_version thì đoán phiên bản mới nhất.”** Không. Drift schema phải được phát hiện và xử lý theo allowlist, không fail-open.

## 34. Checklist triển khai custom introspection parser

1. Xác định **AS/issuer/resource** nào được phép xác minh token; không lấy introspection URI từ input client.
2. **Hiểu hợp đồng RFC 7662**: `active` bắt buộc kiểu boolean; inactive thường chỉ `active:false`.
3. Phân biệt **HTTP error** với token `active:false` ngay ở transport layer.
4. Ưu tiên **SpringOpaqueTokenIntrospector mặc định** và decorator trước khi tự viết HTTP client.
5. Với custom bean, **delegate đến trusted introspector thật** trước khi trả principal.
6. Dùng `setAuthenticationConverter` khi cần **tạo principal từ typed claim accessor**, không nhầm với authentication converter.
7. Khi AS trả JSON legacy, **ưu tiên chuẩn hóa ở AS/adapter**; nếu bắt buộc tự parse, xác định versioned schema.
8. **Chặn TLS hostname/cert verification failure**, không disable TLS verification.
9. Cấp **RS introspection credential riêng**, lưu trong secret manager và có rotation policy.
10. Không log raw Bearer AT, form `token=...`, Basic secret hoặc full HTTP request/response.
11. Giới hạn response byte size, JSON nesting depth và số lượng claims trước khi deserialize.
12. Chỉ chấp nhận `active` là **JSON boolean true**; `false` hoặc sai type không cấp principal.
13. Với field policy bắt buộc (`aud`, `exp`, `tenant_id`), **fail closed khi thiếu hoặc sai kiểu**.
14. Chuẩn hóa scope chính xác: `SCOPE_` mapping, exact match, không substring.
15. **Không tự tạo role từ unknown permission** hoặc một attribute do client tự khai.
16. Phân biệt `sub` với `client_id`; service token không tự biến thành user token.
17. Audience dùng allowlist đúng resource, không suy từ client ID.
18. Expiry dùng `Instant`/epoch seconds đúng unit, test overflow, null, boundary và skew policy.
19. Không bỏ `nbf`/issuer/sender constraint khi profile yêu cầu.
20. Với `cnf`, triển khai **DPoP/mTLS proof verification** riêng và không downgrade.
21. Bảo vệ tenant/object permissions trong service layer, không chỉ dựa vào scope.
22. Tách taxonomy `INVALID_ACCESS_TOKEN`, `AS_CALLER_UNAUTHORIZED`, `AS_UNAVAILABLE`, `SCHEMA_INVALID`.
23. **Fail closed trên mọi lỗi AS/JSON/parser** khi không có cache verified còn hạn.
24. Nếu cache, TTL dương không vượt `exp` và có revocation-to-denial SLO.
25. Cache key phải bind issuer/resource/parser version; không lưu raw AT làm key/log.
26. Invalidate/reconcile cache khi AS revoke hoặc parser/authorization policy thay đổi.
27. Chỉ giữ minimal principal attributes để hạn chế privacy leakage.
28. Có safe error response và logging allowlist; không đưa token/claims nhạy cảm vào exception.
29. **Unit test mapper** với `Clock.fixed`, active true/false, audience, scope, exp, tenant, permission sai kiểu.
30. **Unit test legacy parser** với JSON nested sai/thiếu field, schema version, thời gian và size.
31. **HTTP integration test thật** qua mock AS, không thay bằng `opaqueToken()`.
32. Test 401/403/429/5xx/timeout/TLS và chắc chắn không cấp principal khi không xác minh được.
33. Test multi-AS/multi-tenant, duplicate JSON keys và downgrade/redirect.
34. Đo metrics schema drift, parser errors, AS latency và revocation SLO mà không lưu raw token.
35. Rà soát API Spring Security 6.5/7.x và Boot BOM khi nâng cấp; có regression tests trước rollout.

## 35. Kết luận

**Parse response tùy biến** trong một **Custom OpaqueTokenIntrospector** không phải chỉ là chuyển JSON sang Java object. Đây là **ranh giới bảo mật** giữa dữ liệu token do AS xác minh và một `OAuth2AuthenticatedPrincipal` mà Spring Security sẽ dùng để tạo `BearerTokenAuthentication`. Một parser đúng phải giữ **`active`, scope, audience, expiration, issuer/tenant và sender-constraint semantics**, kiểm tra schema/type/range có chủ đích, không bịa quyền khi thiếu metadata và không cho token chưa được xác minh đi vào business API.

**Lựa chọn triển khai nên đi từ ít đặc quyền đến nhiều trách nhiệm:** dùng `SpringOpaqueTokenIntrospector` cho RFC 7662, viết **decorator** để kiểm tra/chuẩn hóa verified principal, sử dụng **`setAuthenticationConverter`** nếu cần mapping typed claims, và chỉ tự xây **HTTP client + strict wire parser** khi AS legacy thực sự không thể chuẩn hóa response. Cùng với error taxonomy, TLS/credential management, cache TTL/revocation SLO và test unit/integration đầy đủ, Resource Server mới có thể xử lý response tùy biến **mà không đánh đổi tính đúng đắn và an toàn của OAuth 2.0**.

**Tài liệu tham khảo chính thức:**

- [Spring Security 6.5 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security 7 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html).
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html) — `withIntrospectionUri`, `introspect`, `setAuthenticationConverter`.
- [Spring Security — OAuth2TokenIntrospectionClaimAccessor Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2TokenIntrospectionClaimAccessor.html) — `getScopes`, `getAudience`, `getExpiresAt`.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html).
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional claims, HTTP errors và caching risks.
- RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 8705 (mTLS Certificate-Bound Access Tokens); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
