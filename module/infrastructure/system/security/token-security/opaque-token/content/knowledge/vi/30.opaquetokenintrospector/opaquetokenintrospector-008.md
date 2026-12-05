# Tùy biến OpaqueTokenIntrospector trong Spring Security: xác minh, ánh xạ và bảo vệ opaque access token

Trong chương **OpaqueTokenIntrospector** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Tùy biến introspector** hướng dẫn cách mở rộng Spring Security OAuth 2.0 Resource Server khi ứng dụng nhận **opaque access token** và phải kiểm tra hiệu lực thông qua **Token Introspection theo RFC 7662**.

Theo mục tiêu module, opaque token không mang claims mà Resource Server (RS) có thể tự tin cậy chỉ nhờ đọc chuỗi. Authorization Server (AS) nắm trạng thái phát hành, expiry, scope, audience, revocation và thông tin binding. Một introspector cung cấp **cầu nối AS → RS**; việc *tùy biến* có thể bổ sung kiểm tra metadata, chuẩn hóa principal, giới hạn authorities, chọn HTTP transport an toàn, cache theo chính sách hoặc phục vụ nhiều resource/issuer. Nhưng nó cũng là nơi dễ tạo lỗ hổng nếu **tự coi token active, bỏ qua audience, bắt lỗi AS rồi cho qua, hoặc bỏ proof-of-possession**.

**Điểm cần nhớ:** hãy **giữ việc xác thực token ở nguồn có thẩm quyền**, sau đó *giảm quyền hoặc bổ sung ràng buộc* ở RS. Không dùng custom introspector để phát minh quyền mới hay “cứu” availability bằng authenticated principal giả.

**Phạm vi API:** Các ví dụ Java nhắm đến **Spring Boot 3.x, Spring Security 6.x, Servlet Resource Server, Java 17+**. Một số lớp xây HTTP introspector và builder có thể đổi tên hoặc chữ ký qua phiên bản; cần đối chiếu Javadoc/tham khảo của phiên bản dự án trước khi dùng production. Hợp đồng interface `OpaqueTokenIntrospector` và các nguyên tắc an toàn là trọng tâm.

**Mục tiêu học tập:**

1. Hiểu vị trí `OpaqueTokenIntrospector` trong đường `BearerTokenAuthenticationFilter → AuthenticationManager → OpaqueTokenAuthenticationProvider`.
2. Biết khi nào nên tùy biến introspector, khi nào nên để Spring Security xử lý tiêu chuẩn, và khi nào phải đưa logic sang authorization hoặc request proof filter.
3. Viết wrapper theo mô hình **delegate → validate → transform → return principal**; fail closed với dữ liệu thiếu/sai.
4. Kiểm issuer, audience, exp, scope và ngữ cảnh caller theo hợp đồng AS–RS; tránh nhầm RFC 7662 optional fields với policy bắt buộc.
5. Ánh xạ scope/authorities theo whitelist, bảo đảm không có elevation of privilege hay rò PII qua principal.
6. Thay transport/credential/timeouts/TLS khi AS không dùng client secret Basic thông thường.
7. Tổ chức cache, invalidation, revocation window, rate limiting và error taxonomy đúng semantics.
8. Giải thích vì sao `introspect(String token)` **không tự xác minh** chứng chỉ mTLS hoặc DPoP proof của request.
9. Viết unit, MockMvc/integration, fault-injection và multi-tenant test; áp dụng checklist triển khai.

---

## 1. OpaqueTokenIntrospector là gì?

Trong Spring Security, `OpaqueTokenIntrospector` là interface bên phía **Resource Server** dùng để **xác minh một chuỗi access token opaque và lấy principal/attributes** từ nguồn xác minh được tin cậy. Hình dạng cốt lõi:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là hình dạng khái niệm của API; triển khai thật còn bao gồm runtime exceptions và chi tiết phiên bản. Thành phần gọi interface không nên tin chuỗi token là credential hợp lệ **trước khi** introspector chứng minh được điều đó.

### 1.1. Đường đi tiêu chuẩn trong Servlet Resource Server

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| F["BearerTokenAuthenticationFilter"]
    F --> B["BearerTokenAuthenticationToken<br>chưa xác thực"]
    B --> M["AuthenticationManager / ProviderManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> CI["Custom OpaqueTokenIntrospector"]
    CI --> DI["AS-backed delegate OpaqueTokenIntrospector"]
    DI -->|"POST /introspect + RS caller credentials"| AS["Authorization Server"]
    AS --> ST[("Token / Grant State")]
    ST --> AS
    AS -->|"active, aud, scope, exp, cnf..."| DI
    DI --> CI
    CI -->|"OAuth2AuthenticatedPrincipal đã kiểm"| P
    P --> AU["BearerTokenAuthentication / SecurityContext"]
    AU --> AZ["Request / Method / Object authorization"]
```

**Lớp nào làm việc gì?**

| Thành phần | Công việc | Không phải trách nhiệm mặc định |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Nhận bearer credential từ request | Không quyết định audience và object ownership |
| `AuthenticationManager` | Điều phối xác thực | Không phải endpoint introspection của AS |
| `OpaqueTokenAuthenticationProvider` | Dùng introspector để xác minh token, tạo `Authentication` | Không cấp toàn quyền nghiệp vụ |
| `OpaqueTokenIntrospector` | Hỏi AS/nguồn xác minh và trả `OAuth2AuthenticatedPrincipal` | Không biết đầy đủ HTTP request proof nếu chỉ nhận token string |
| `OAuth2AuthenticatedPrincipal` | Attributes và authorities sau xác thực | Không phải DTO được phép log/trả public |
| `AuthorizationManager` hoặc route/method policy | Đánh giá `SCOPE_*` / quyền phương thức | Không thay thế AS token validity |
| Business service | Kiểm resource ownership/tenant/transaction policy | Không tự tin token từ input chưa xác minh |

### 1.2. Tại sao có chữ “custom”?

Spring Security có implementation introspector sử dụng HTTP Token Introspection. Đa số dịch vụ chỉ cần properties và cấu hình resource server. Tùy biến hữu ích khi AS trả metadata khác profile chuẩn, RS cần thêm **audience validation**, phân quyền scope chi tiết, principal pseudonymization, client authentication khác Basic, cache theo revoke SLA, hoặc cần kiểm response theo contract riêng.

**“Custom” không đồng nghĩa tự viết lại RFC 7662 HTTP client**. Bắt đầu bằng wrapper nhỏ quanh implementation được framework hỗ trợ để giữ behavior chuẩn.

## 2. RFC 7662: điều gì được chứng minh bởi introspection?

Request thông dụng:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

Response active ví dụ:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "subject-786",
  "client_id": "inventory-worker",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "exp": 1893456900
}
```

Response inactive tối thiểu:

```json
{"active": false}
```

**RFC 7662 yêu cầu `active` có kiểu boolean**; các trường `scope`, `client_id`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, `jti` là metadata **tùy chọn theo chuẩn**. Tuy nhiên, một **hợp đồng riêng của RS** có thể yêu cầu `aud`, `exp` hoặc `iss` để thực thi chính sách. Không coi field vắng mặt là quyền vô hạn.

### 2.1. Ba tình trạng không thể nhập làm một

| Sự kiện | Ý nghĩa | Hành động của RS |
| --- | --- | --- |
| HTTP 200, `active:true` và metadata đạt contract | Token được AS xác nhận hoạt động trong ngữ cảnh | Tiếp tục kiểm audience/scope/binding/object |
| HTTP 200, `active:false` | Verified inactive | Từ chối token, thường 401 |
| AS timeout/5xx/429, TLS lỗi, response sai schema | Không có kết luận có thẩm quyền | **Không cấp quyền**; trả lỗi phù hợp và giám sát |

HTTP 200 **không đồng nghĩa `active:true`**. Và HTTP 503 không phải “`active:false`” để negative-cache vô thời hạn.

### 2.2. Introspection authentication khác token authentication

- **RS introspection caller credential:** credential RS dùng để chứng minh với AS rằng nó có quyền introspect.
- **Raw opaque access token:** credential OAuth client trình bày tại RS, được AS tra trạng thái.
- **Client ID trong introspection metadata:** danh tính OAuth client sở hữu/được cấp token, không nhất thiết là RS caller.

Nếu chỉ cấu hình caller credential mà AS cho RS kiểm mọi token, có thể tạo **metadata disclosure**. AS phải quản lý authorization theo caller, token, issuer, audience/tenant.

## 3. Chọn đúng extension point trước khi code

| Nhu cầu | Extension point ưu tiên | Vì sao? |
| --- | --- | --- |
| Đặt URI, client ID, client secret của AS | Boot `opaquetoken` properties | Tận dụng HTTP introspection framework |
| Kiểm `iss`, `aud`, expiry, contract metadata | **Wrapper `OpaqueTokenIntrospector`** | Token chưa được đánh dấu authenticated trước policy |
| Chỉ giữ một phần scope/authorities | Wrapper hoặc converter được hỗ trợ bởi phiên bản | Tránh nâng quyền |
| Xóa PII khỏi principal nội bộ | Wrapper projection với allowlist | Giảm thông tin trong SecurityContext |
| AS yêu cầu `private_key_jwt`, mTLS hoặc HTTP client khác | AS-backed introspector/HTTP transport adapter | Caller auth khác secret Basic |
| Timeout, retry budget, pool, TLS trust | HTTP client của introspector | Không phải business handler |
| Positive/negative cache và TTL | Caching introspector decorator | Cần bound bằng `exp` và revoke policy |
| Multiple trusted issuers / audiences | Chain/resolver tin cậy + introspector riêng | Tránh gửi token và caller credential sai AS |
| DPoP proof, `htm`/`htu`/`jti`/`ath` | Request-level PoP validation kết hợp introspected `cnf` | `introspect(String)` không có request context |
| mTLS certificate của request hiện tại | TLS adapter + request-level binding validation | Không tin header client tự khai |
| `GET` cần `SCOPE_orders:read` | Spring request/method authorization | Kiểm quyền cho từng route |
| User có quyền với `order_id` cụ thể? | Business authorization | Scope không giải quyết BOLA |

**Càng ít tự sửa lõi xác thực, càng ít khả năng tạo fallback hoặc đường bypass ngoài ý muốn.**

## 4. Định nghĩa hợp đồng trước khi tùy biến

Ví dụ một Orders API dùng AS tin cậy `https://auth.example.test` với opaque **Bearer** access token.

Contract giả định:

- AS introspection URI cố định từ configuration, caller RS được xác thực qua TLS.
- Token dành cho Orders phải có `active:true`, `iss` đúng URL issuer, `aud` chứa `orders-api`.
- Response phải có `exp` rõ ràng và còn ở tương lai; representation `Instant` hoặc Unix seconds được adapter normalize theo policy.
- RS chỉ cấp authorities `orders:read` và `orders:write` khi những scopes thực sự nằm trong grant.
- `scope` vắng mặt có nghĩa **không có scope đủ** cho các route này.
- Route này chỉ chấp nhận **Bearer thuần**; token có `cnf` sender constraint phải đi qua một pipeline binding riêng, không được downgrade.
- Business handler vẫn kiểm owner/tenant của mỗi order.
- AS timeout hoặc schema invalid → không tạo principal.
- Không log raw token hoặc full introspection response.

### 4.1. Trước khi dùng code, làm rõ optional vs required

| Field | RFC 7662 | Hợp đồng Orders trong ví dụ | Hành động khi thiếu |
| --- | --- | --- | --- |
| `active` | Required | Phải true | Reject |
| `iss` | Optional | Required | Reject |
| `aud` | Optional | Required | Reject |
| `exp` | Optional | Required | Reject |
| `scope` | Optional | Cần cho route scope | Không grant scope; route deny |
| `sub` | Optional | Chỉ cần nếu thao tác theo người dùng | Reject cho user-owned operation nếu thiếu |
| `client_id` | Optional | Cần nếu workload auth dựa trên client | Reject khi workload contract yêu cầu |
| `cnf` | Mở rộng theo token profile | Bearer-only route: không chấp nhận token bound | Reject để tránh downgrade |

**Nếu AS có contract khác** (ví dụ `active` đã được tính theo audience và không trả `aud`), phải ghi rõ, có test AS–RS và trust statement tương đương. Không tự đưa rule ví dụ này lên mọi hệ thống.

### 4.2. Request validation khác response projection

- **Validation:** kiểm token có đáng tin trong ngữ cảnh hiện tại không.
- **Authority mapping:** giới hạn những quyền Spring được phép hiểu từ metadata.
- **Projection:** giảm field được gắn vào principal và downstream logs.
- **Authorization:** dùng authorities/identity đã xác minh để bảo vệ routes/objects.

Một wrapper có thể làm cả ba bước đầu, nhưng không được nhầm **projection che field** với **thay đổi grants đã phát hành trên AS**.

## 5. Cấu hình Spring Boot để tạo đường introspection cơ bản

### 5.1. Dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
</dependencies>
```

Không tự trộn các bản Spring Security khác bộ dependency management của Spring Boot nếu chưa kiểm compatibility.

### 5.2. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Biến môi trường `${OAUTH2_RS_INTROSPECTION_SECRET}` chỉ là placeholder. Để runtime nạp từ secret manager, **không commit secret production**.

Ba properties dùng để cấu hình **AS endpoint và credential của RS introspection caller**; chúng **không phải** config mặc định bắt buộc audience hay scope, không tự bật DPoP và không tự đặt TTL cache.

### 5.3. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurity {
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

Đây là mẫu **Servlet 6.x**. Với API chỉ dùng Bearer header, có thể cấu hình CSRF theo threat model; **không tự tắt CSRF cho ứng dụng có browser cookie/session authentication**. Kiểm tất cả `SecurityFilterChain`, route matchers và thứ tự của chúng.

## 6. Cách tổ chức custom introspector theo Decorator

Một cách mở rộng dễ kiểm thử:

```mermaid
flowchart LR
    P["OpaqueTokenAuthenticationProvider"] --> C["ScopedPolicyIntrospector"]
    C -->|"introspect(token)"| D["ASBackedIntrospector"]
    D -->|"RFC 7662"| AS["Trusted Authorization Server"]
    AS -->|"active + metadata"| D
    D -->|"principal"| C
    C -->|"issuer/audience/expiry checks"| V{"Đủ bằng chứng?"}
    V -->|Không| DENY["BadOpaqueTokenException"]
    V -->|Có| MAP["Scope/authority allowlist"]
    MAP --> MIN["Minimal OAuth2AuthenticatedPrincipal"]
    MIN --> P
```

Tư tưởng cơ bản:

```java
public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
    validateContext(verified);
    return mapAndMinimize(verified);
}
```

**Delegate** chịu trách nhiệm HTTP, caller authentication và kiểm `active`; **wrapper** chỉ bổ sung các ràng buộc cần thiết. Wrapper không được “khôi phục” token khi delegate từ chối.

### 6.1. Không bắt Exception chung rồi cấp quyền

Sai:

```java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makePrincipal("guest", "SCOPE_orders:read");
}
```

Đây là **fail-open**. Mất kết nối AS hoặc token inactive đều không thể tạo authenticated principal nếu chưa có bằng chứng hợp lệ.

## 7. Ví dụ đầy đủ: wrapper kiểm issuer, audience và expiry

Ví dụ này minh họa Java 17, theo hợp đồng `iss` phải là `String`, `aud` có thể là `String` hoặc `Collection<String>`, `exp` được adapter đưa về `Instant` hoặc số nguyên Unix seconds.

### 7.1. Lớp validator có thể kiểm thử

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictOrdersIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public StrictOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Empty access token");
        }

        // Delegate phải tự kiểm RFC 7662 active, caller auth và trust AS.
        // Nếu delegate ném exception, để nó propagate; KHÔNG fail-open.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        if (principal == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object issuer = principal.getAttribute("iss");
        if (!(issuer instanceof String)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Issuer not accepted");
        }

        if (!matchesAudience(
                principal.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Audience not accepted");
        }

        Instant expiry = readExpiry(principal.getAttribute("exp"));
        if (expiry == null || !clock.instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Token expired or exp missing");
        }

        // Ví dụ route chỉ chấp nhận Bearer thuần.
        // Sender-constrained tokens phải đi qua pipeline bảo vệ riêng.
        if (principal.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token not accepted on Bearer-only route");
        }

        return principal;
    }

    static boolean matchesAudience(Object raw, String expected) {
        if (raw instanceof String s) {
            return s.equals(expected);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                element -> element instanceof String s
                    && s.equals(expected));
        }
        return false;
    }

    static Instant readExpiry(Object raw) {
        // Tùy implementation/adapter, exp có thể được convert sang Instant.
        if (raw instanceof Instant instant) {
            return instant;
        }
        // RFC 7662 định nghĩa exp là NumericDate tính bằng Unix seconds.
        // Ví dụ chỉ chấp nhận số nguyên, không âm thầm cắt số thực.
        if (raw instanceof Integer i) {
            return Instant.ofEpochSecond(i.longValue());
        }
        if (raw instanceof Long l) {
            return Instant.ofEpochSecond(l);
        }
        return null;
    }
}
```

**Các giới hạn rõ ràng của code:**

- Chưa kiểm `nbf`, `token_type`, client/grant state, revocation consistency hoặc AS caller authorization — những bước đó thuộc delegate/AS contract hoặc validator khác.
- Chưa enforce scope trong wrapper; Spring request authorization vẫn kiểm authorities sau đó.
- Chưa giảm PII trong principal; phần sau trình bày authority/principal projection.
- Không có request HTTP, chứng chỉ TLS hoặc DPoP proof trong `introspect(String)`; vì vậy không dùng class này làm PoP verifier.
- Đang **yêu cầu `exp`, `iss`, `aud` theo hợp đồng ví dụ**, dù RFC 7662 chỉ coi các trường này là tùy chọn. Không dùng trên AS không cung cấp chúng mà không sửa contract.
- Với `Long` epoch quá xa, production có thể giới hạn giá trị time domain và xử lý `DateTimeException` như protocol error; không để exception parsing trở thành cho phép.
- So sánh issuer bằng chuỗi exact theo AS contract đã cấu hình, không lấy từ request header.

### 7.2. Tại sao không chỉ kiểm active?

Giả sử token active nhưng dành cho Billing:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "billing:write",
  "exp": 1893456900
}
```

Nếu Orders chỉ kiểm `active:true` thì có nguy cơ **cross-resource token substitution**. Wrapper phải từ chối trước khi Spring Security tạo authenticated principal có thể dùng tại Orders.

### 7.3. Timestamp boundary

Khi `now == exp`, token không còn trong khoảng hợp lệ. `clock.instant().isBefore(expiry)` bảo đảm không chấp nhận ở đúng mốc hết hạn.

Nếu AS có clock skew/precision khác, thống nhất clock policy. **Không cộng một khoảng grace tùy tiện sau expiry** chỉ để tránh 401 trong load test.

## 8. Tùy biến ánh xạ scope thành GrantedAuthority

`OAuth2AuthenticatedPrincipal` có attributes và `Collection<? extends GrantedAuthority>`. Spring resource server thông dụng ánh xạ scope thành authorities `SCOPE_<scope>`.

Ví dụ:

```text
scope từ AS:
    "orders:read orders:write payroll:admin"

Authorities an toàn cho Orders API:
    SCOPE_orders:read
    SCOPE_orders:write

Không grant:
    SCOPE_payroll:admin
    ROLE_ADMIN
```

### 8.1. Nguyên tắc whitelist, không tự nâng quyền

Một biến thể wrapper có thể **giao** một `OAuth2AuthenticatedPrincipal` mới dựa trên metadata AS đã xác minh với authorities chỉ thuộc scopes được Orders công nhận.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

static OAuth2AuthenticatedPrincipal limitAuthorities(
        OAuth2AuthenticatedPrincipal verified) {

    Set<String> allowed = Set.of("orders:read", "orders:write");
    Set<String> granted = parseScopes(verified.getAttribute("scope"));

    List<GrantedAuthority> auth = new ArrayList<>();
    for (String scope : allowed) {
        if (granted.contains(scope)) {
            auth.add(new SimpleGrantedAuthority("SCOPE_" + scope));
        }
    }

    // Để minh họa chỉ áp dụng ở route Bearer thuần
    // đã được kiểm tra issuer/audience/expiry trước.
    Map<String, Object> attributes = new LinkedHashMap<>();
    for (String key : List.of("iss", "aud", "exp", "scope")) {
        Object value = verified.getAttribute(key);
        if (value != null) {
            attributes.put(key, value);
        }
    }

    Object subject = verified.getAttribute("sub");
    Object clientId = verified.getAttribute("client_id");
    String principalName = subject instanceof String s && !s.isBlank()
        ? s
        : clientId instanceof String c && !c.isBlank()
            ? c : null;

    if (principalName == null) {
        throw new BadOpaqueTokenException("Required principal ID missing");
    }

    // Chỉ giữ định danh phù hợp; không copy email, username, risk score, jti.
    if (subject instanceof String s) {
        attributes.put("sub", s);
    } else if (clientId instanceof String c) {
        attributes.put("client_id", c);
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        principalName, attributes, auth);
}

static Set<String> parseScopes(Object value) {
    if (value instanceof String s) {
        if (s.isBlank()) return Set.of();
        return new java.util.HashSet<>(
            java.util.Arrays.asList(s.trim().split("\\s+")));
    }
    if (value instanceof Collection<?> entries) {
        Set<String> out = new java.util.HashSet<>();
        for (Object entry : entries) {
            if (!(entry instanceof String s) || s.isBlank()) {
                throw new BadOpaqueTokenException("Invalid scope metadata");
            }
            out.add(s);
        }
        return out;
    }
    return Set.of();
}
```

**Cần import `BadOpaqueTokenException` như phần trước nếu đưa đoạn này vào một class riêng.** Đây là trích đoạn phương thức minh họa, không phải class độc lập có thể biên dịch bằng copy một lần.

**Phạm vi chuẩn hóa:** parser minh họa đưa scope dạng chuỗi về tập, nên duplicate scope không tự tạo thêm authority. Nếu hợp đồng AS–RS coi duplicate hoặc scope malformed là lỗi protocol, hãy bổ sung validation tường minh và unit test; không để lỗi parser không được phân loại biến thành authenticated success.

### 8.2. Cẩn thận khi “giảm scope” trong attributes

Nếu attributes `scope` vẫn chứa toàn bộ granted scopes nhưng authorities chỉ có Orders, **phân quyền phải dùng authorities đã giới hạn**, không đọc chuỗi `scope` từ attributes rồi suy cấp quyền riêng. Nếu muốn projection cả `scope`, chỉ trả **subset scope đã được cấp** và có contract rằng đây là scoped view, không phải toàn bộ token grant.

**Không bao giờ cộng một scope không có trong AS metadata** chỉ vì route cần nó.

### 8.3. Principal name và riêng tư

Nếu `sub` là global subject ID, có thể hỗ trợ correlation giữa nhiều RS. Một hệ thống có thể cấp **resource-scoped subject reference** để giảm rủi ro này. Nhưng không được tạo random name cho mỗi request nếu business authorization cần identity ổn định.

`DefaultOAuth2AuthenticatedPrincipal` được tạo lại chỉ giảm field lưu ở RS, **không làm AS ngừng gửi PII trên wire**. Muốn giảm tiết lộ từ gốc, thay **AS introspection response projection** theo caller.

## 9. Tạo delegate AS-backed và đăng ký bean đúng cách

Cách đơn giản nhất là để Spring Boot dựng introspector từ `spring.security.oauth2.resourceserver.opaquetoken.*` rồi dùng trong Resource Server DSL nếu **không cần tùy biến**.

Khi cần wrapper, phải thiết kế **bean nào tạo delegate** để tránh vòng phụ thuộc và auto-configuration rút lui.

### 9.1. Ví dụ xây delegate rõ ràng cho phiên bản có Nimbus constructor

Trong một số phiên bản Spring Security 6.x, có thể dùng `NimbusOpaqueTokenIntrospector`:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector asDelegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return new StrictOrdersIntrospector(
            asDelegate,
            "https://auth.example.test",
            "orders-api",
            Clock.systemUTC());
    }
}
```

**Chú ý phiên bản:** constructor/class bên trên có thể khác hoặc đã bị deprecate/thay thế trong phiên bản Spring Security mới; có phiên bản hỗ trợ `SpringOpaqueTokenIntrospector` và builder khác. Chọn **một implementation đã được tài liệu của phiên bản đang chạy hỗ trợ**. Mục tiêu đoạn code là minh họa rằng **delegate được tạo từ URI/credentials tin cậy**, rồi bọc bằng validator.

**Không tạo một bean `OpaqueTokenIntrospector` wrapper với constructor inject `OpaqueTokenIntrospector` không có qualifier** và kỳ vọng Boot vẫn auto-create delegate khác: nếu bean custom có mặt, auto-config có thể không cung cấp delegate; dẫn đến circular dependency/ambiguous injection.

### 9.2. Gắn custom bean vào SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector opaqueTokenIntrospector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(opaqueTokenIntrospector)))
        .build();
}
```

**Ví dụ chain có matcher chỉ `/api/orders/**`**, nên mọi route khác phải được bảo vệ bởi chain khác hoặc chính sách deny mặc định. Khi copy code phải bổ sung imports, cấu hình CSRF/session phù hợp và test actual filter chain.

### 9.3. Trật tự decorator

Khi dùng cả validation, authority mapping và cache:

```text
AS-backed introspector
    -> context validation
    -> authority mapping / data minimization
    -> optional scoped cache
    -> Resource Server

Ví dụ:
    cache lookup (key đã namespace)
       -> nếu miss: AS -> validation -> projection
       -> store chỉ verified result còn hạn
       -> mỗi request vẫn kiểm policy + sender proof cần thiết
```

**Chọn cache vị trí nào phụ thuộc hợp đồng**: nếu cache nằm **trước** validation policy mà policy thay đổi, có thể reuse metadata cũ trái policy. Nếu cache nằm **sau** projection theo RS caller, phải namespace theo issuer/RS/tenant/policy version và có invalidation.

## 10. ConfigurationProperties cho policy tùy biến

Các mục `expected-issuer`, `expected-audience`, `cache-ttl` **không phải keys built-in chung** dưới `opaquetoken`. Nên đặt trong namespace dự án:

```yaml
app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      allowed-scopes:
        - orders:read
        - orders:write
      cache-ttl: 5s
      max-inflight: 64
```

Định nghĩa type-safe binding:

```java
import java.time.Duration;
import java.util.Set;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.oauth")
public record OpaquePolicyProperties(
    String expectedIssuer,
    String expectedAudience,
    Set<String> allowedScopes,
    Duration cacheTtl,
    int maxInflight
) {}
```

Phải đăng ký bằng `@EnableConfigurationProperties` hoặc `@ConfigurationPropertiesScan`. **Mới chỉ khai báo record không làm issuer/audience/cache policy có hiệu lực**; code validator, caching adapter và concurrency limiter phải thực sự đọc những trường đó.

### 10.1. Startup validation

Nên fail fast khi:

- Expected issuer/audience rỗng.
- Introspection URI không HTTPS hoặc host không nằm trong allowlist.
- Credential caller thiếu hoặc lấy nhầm client ID.
- `cacheTtl` âm/quá dài so với risk appetite.
- `maxInflight` không dương.
- Allowed scope không phù hợp resource.
- Route yêu cầu sender constraint nhưng pipeline không có proof verifier.
- Custom bean đã tạo nhưng `SecurityFilterChain` không sử dụng.

Không in secret để chứng minh có cấu hình.

## 11. Tùy biến HTTP transport: khi AS không dùng Basic hoặc cần timeout riêng

AS có thể yêu cầu:

- `client_secret_basic` hoặc một authentication method khác đã đăng ký.
- `private_key_jwt` với khóa riêng của RS.
- Mutual TLS client authentication tại introspection endpoint.
- Proxy/CA nội bộ và custom timeout/pool.

Việc thay HTTP transport **không** phải thay business authorization. Có thể sử dụng HTTP introspector đã có nếu framework hỗ trợ cấu hình `RestOperations`/HTTP client, hoặc viết một **AS-backed adapter** tuân thủ RFC 7662, nhưng chỉ khi thật sự cần.

### 11.1. Contract transport cần đúng

```text
request:
    method: POST
    content-type: application/x-www-form-urlencoded
    field token: raw opaque token, form encoded
    authentication: RS caller credential theo AS contract
    transport: HTTPS + verified peer
response:
    parse JSON with bounds
    active must be boolean
    inactive => verified inactive (not auth success)
    malformed / timeout / 429 / 5xx => indeterminate, not success
```

`token_type_hint=access_token` chỉ là hint, **không phải bằng chứng loại token**.

### 11.2. Đừng chọn URL theo request

Sai:

```java
String uri = request.getHeader("X-Introspection-Url");
sendTokenAndClientSecret(uri, token);
```

Khi attacker kiểm soát host, RS có thể làm lộ cả bearer token và RS caller credential qua SSRF/redirect. Chỉ dùng AS/issuer registry tin cậy và **không tự follow redirect đến host lạ** kèm Authorization/form body.

### 11.3. Timeout và retry

```text
connect timeout        <= request deadline
TLS handshake timeout  <= request deadline
read/response timeout  <= request deadline
retry attempts         bounded, backoff/jitter
max in-flight          bounded
response size          bounded
cache entries          bounded
```

Các giá trị phải được gắn **vào HTTP client/introspector thật**, không chỉ đặt tên properties trong YAML. Không retry token `active:false`; HTTP 429/503 có thể yêu cầu backoff theo policy, nhưng vẫn không tạo authenticated principal.

## 12. Exception taxonomy: inactive, unavailable và schema error

Một custom introspector **không nên catch everything** thành một nhãn “invalid token”.

| Tình huống | Bằng chứng | Kết quả an toàn |
| --- | --- | --- |
| AS trả HTTP 200 + `active:true`, metadata đúng | Verified active | Trả principal |
| AS trả HTTP 200 + `active:false` | Verified inactive | Authentication failure |
| Active nhưng `aud`/`iss` sai | Không hợp lệ cho RS | Authentication failure |
| Token active nhưng thiếu field contract bắt buộc | Evidence không đủ | Authentication failure/protocol problem, không grant |
| HTTP 401/403 do RS caller credentials sai | Không có kết luận token | Fail closed; alert config/RS identity |
| AS HTTP 429 | Chưa xác minh | Fail closed; backoff/limit |
| AS HTTP 5xx, DNS/TLS timeout | Chưa xác minh | Fail closed; lỗi tạm thời |
| Introspection JSON sai schema `active:"true"` | Không có bằng chứng hợp lệ | Fail closed; protocol error |
| DPoP/mTLS proof sai | Binding không hợp lệ | Fail closed tại request proof layer |
| Token active đúng scope, sai owner/tenant | Không được phép thao tác | Deny tại business authorization |

**Không nhất thiết mọi lỗi AS tự thành HTTP 503 khi dùng Spring mặc định.** Để có `401` khi credential invalid, `403` khi thiếu scope và `503` khi verification unavailable, cần **exception translation** và test `SecurityFilterChain`/HTTP handlers của ứng dụng.

### 12.1. Lỗi có thể phân loại nhưng không được tiết lộ token

Log tốt:

```json
{
  "event": "oauth.introspection_failed",
  "service": "orders-api",
  "reason": "as_timeout",
  "request_id": "req-404",
  "retryable": true
}
```

Không log `Authorization`, client secret, raw token, full JSON introspection hay principal PII. Đừng dùng exception message chứa dữ liệu credential.

## 13. Positive/negative cache: tùy biến để giảm độ trễ mà không bỏ revocation

Opaque access token có thể được AS thu hồi trước `exp`. Cache introspection tăng throughput nhưng có **cửa sổ chấp nhận token revoked** khi cache chưa hết hạn.

### 13.1. Thời hạn cache an toàn

Với `exp` Unix seconds:

\[
TTL_{\mathrm{effective}}=\max(0,\min(TTL_{\mathrm{configured}},exp-now-margin))
\]

Ví dụ `TTL_configured=20s`, token còn 7 giây, clock margin 1 giây → chỉ nên cache positive result tối đa **6 giây**.

Nếu `exp` vắng mặt nhưng hợp đồng RS yêu cầu, từ chối. Nếu AS/RS có contract cho phép không có `exp`, phải dùng TTL được quy định và kiểm chứng, **không suy token vô hạn**.

### 13.2. Cache key phải đúng trust context

```text
cache_key =
  trusted_issuer_id + ":" +
  authenticated_rs_identity + ":" +
  expected_audience + ":" +
  tenant_context + ":" +
  policy_version + ":" +
  HEX(HMAC_SHA256(cache_secret, raw_token))
```

- Không dùng raw bearer token làm Redis key hay metric label.
- Không lấy issuer/audience/tenant từ header chưa xác minh.
- Nếu AS trả per-RS metadata, không reuse full response của RS A tại RS B.
- Policy version thay đổi cần invalidate hoặc namespace cache.
- Cached `cnf` không thay cho proof verification trên request mới.

### 13.3. Negative cache và sự cố AS

Cache `active:false` rất ngắn có thể giảm việc hỏi lại cùng token rác; tuy nhiên:

- Không negative-cache HTTP 429/503/timeout thành token inactive.
- Giới hạn kích thước và TTL vì attacker có thể gửi vô số token khác nhau.
- Tránh false inactive dài khi AS vừa cấp token nhưng read replica chưa hội tụ.
- Không cache response trước khi validation context/policy hoàn tất nếu cache có thể được dùng bởi caller khác.

### 13.4. Pseudocode decorator cache

```text
function introspect(token):
    key = scopedHmacCacheKey(token, issuer, rs, tenant, policyVersion)
    entry = cache.get(key)

    if entry != null AND entry.notExpired(trustedClock()):
        return validateCurrentPolicy(entry.principal)

    result = delegate.introspect(token)  // may reject or be unavailable
    checked = validateAndProject(result)

    ttl = min(configuredTtl, checked.exp - now - clockMargin)
    if ttl > 0:
        cache.put(key, checked, ttl, boundedCapacity)

    return checked

# AS unavailable + no fresh entry -> throw, never fabricate principal.
```

Điều kiện tồn tại `entry.notExpired` phải xét **TTL cấu hình, token expiry và policy version**. Nếu cache có dữ liệu nhạy cảm, phải giới hạn access control, encryption/retention theo policy.

### 13.5. Cache và revocation end-to-end

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Lookup state
    DB-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active trong TTL cho phép
    C->>AS: Revoke T hợp lệ
    AS->>DB: Commit revoked
    DB-->>AS: Commit OK
    C->>RS: Gửi lại T
    Note over RS: Cache vẫn có thể fresh
    RS->>AS: Introspect sau cache expiry
    AS-->>RS: active=false
    RS-->>C: 401/deny
```

**HTTP 200 từ revocation endpoint không chứng minh tất cả RS đã ngừng nhận token ngay lập tức.** Phải đo **revocation enforcement lag** bao gồm AS replica và RS cache. Muốn revoke gần tức thời có thể cần invalidation/eventing/consistency mạnh hơn, cân bằng với availability và throughput.

## 14. Single-flight và chống introspection flood

Attackers có thể gửi nhiều token ngẫu nhiên để tạo cache miss. Một custom introspector quá đơn giản (không limit) có thể biến mỗi request ngoài thành nhiều truy vấn đến AS/token store.

Các lớp chống tải:

| Lớp | Cách giảm tải | Giới hạn |
| --- | --- | --- |
| Gateway | Rate limit, header size bound trước xác thực | IP-based limit có false positives |
| RS cache | Positive/negative cache bounded TTL | Token ngẫu nhiên dễ tạo cache miss |
| RS introspector | Concurrency cap, deadline, single-flight | Single-flight chỉ gộp cùng token |
| HTTP client | Pool bounds, timeout, retry budget | Retry sai gây amplification |
| AS | Auth RS caller, per-RS quota/fair-share | Không được biến 429 thành active |
| DB | Index/HMAC token lookup, read consistency | Replica stale gây revocation delay |

**Quan trọng:** khi hết quota xác minh, RS không được thay bằng `active:true`. “AS bận” là **verification unavailable**, không phải một token hợp lệ.

## 15. mTLS và DPoP: giới hạn cứng của introspect(String)

`OpaqueTokenIntrospector.introspect(String token)` chỉ có **chuỗi token**, **không có đầy đủ `HttpServletRequest`, TLS peer certificate hoặc DPoP header/proof**.

AS có thể trả metadata:

**mTLS-bound token — RFC 8705:**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

**DPoP-bound token — RFC 9449:**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"
  }
}
```

### 15.1. Tách token state và request proof validation

| Bước | Nguồn dữ liệu | Phải kiểm |
| --- | --- | --- |
| Introspection | AS token state/metadata | `active`, issuer, audience, expiry, `cnf` |
| mTLS request validation | TLS verified peer cert | Thumbprint của cert **request hiện tại** khớp `cnf.x5t#S256` |
| DPoP request validation | `DPoP` HTTP proof + access token | Signature, JWK thumbprint `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay, `ath` và nonce nếu yêu cầu |
| Business authorization | Authenticated principal + object policy | Scope, owner/tenant/transaction constraints |

**Không nói “đã có `cnf` trong principal nên token đã proof-of-possession”**. Đó mới chỉ là binding metadata, chưa phải proof của mỗi request.

### 15.2. Không hạ cấp bound token

Sai:

```text
if cnf is present:
    verifyProof()
else:
    acceptBearer()
```

Đúng với route bắt buộc binding:

```text
if route.requiresBinding:
    require active token and correct cnf binding
    require verified proof/certificate for this request
    otherwise deny
```

Nếu `cnf` thiếu hoặc proof sai, **phải từ chối**. Không coi đây là lý do để bỏ mTLS/DPoP và thử Bearer thuần. Spring Security bearer opaque-token configuration **không tự bảo đảm full DPoP verification**; cần profile-aware request filter/adapter và tests.

### 15.3. Gateway / service mesh

Nếu TLS kết thúc ở gateway, RS chỉ được tin certificate identity do **gateway/service mesh đã xác thực** chuyển qua kênh nội bộ được bảo vệ, có sanitize/overwrite headers. Không tin `X-Client-Cert` do client public tự gửi.

DPoP proof `htu` phải tính từ **effective trusted target URI** theo RFC; không tin `X-Forwarded-Host` chưa được gateway kiểm soát để bypass URI binding.

## 16. Multi-issuer, multi-audience và multi-tenant

Với opaque token, **chuỗi token không nhất thiết có định dạng công khai để RS suy issuer**. Một hệ thống có nhiều AS/tenant nên dùng:

- `SecurityFilterChain` riêng theo **server-controlled route**.
- `AuthenticationManagerResolver<HttpServletRequest>` với trusted route/issuer registry.
- Một hoặc nhiều AS-backed introspectors được cấu hình trước theo issuer.
- Cache namespace riêng theo issuer/RS/tenant/policy version.
- Token audience validation cho đúng resource.
- Scoped subject/client reference phù hợp privacy.

### 16.1. Chống token exfiltration qua dynamic URL

Không làm:

```text
issuer = request.header["X-Issuer"]
introspectionUrl = issuer + "/introspect"
delegate = createIntrospector(introspectionUrl, sharedClientSecret)
```

Attacker có thể ép RS gửi raw access token và RS secret tới host của họ. **Issuer routing phải đến từ trusted configuration**, không từ raw token, query/header hoặc JWT-like substring chưa được kiểm chứng.

### 16.2. Cross-context cache pollution

```text
Same token string T:
    AS A / Orders -> cache active=true
    AS B / Billing -> must NOT reuse AS A result
```

Ngay cả khi token values hiếm khi trùng, **không dựa vào xác suất va chạm để làm tenant isolation**. Namespace cache theo trust context.

## 17. Quyền nghiệp vụ phải được kiểm sau introspection

Một opaque token có thể active với:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42"
}
```

Điều này cho RS biết user có quyền **loại hành động đọc đơn hàng**. Nó **không** chứng minh user đó được đọc đơn hàng của user khác.

Trách nhiệm riêng:

1. Introspector xác minh token/metadata và giới hạn principal.
2. Spring request/method authorization kiểm `SCOPE_orders:read`.
3. Business service kiểm `order.owner_id == authenticatedSubject` hoặc tenant policy có thẩm quyền.
4. Database query nên filter theo tenant/owner thay vì nhận raw object ID rồi mặc định hợp lệ.

**Cắt `sub` khỏi principal để giảm PII nhưng vẫn muốn kiểm object ownership sẽ làm logic thiếu dữ liệu.** Cần scoped subject reference ổn định, không bỏ identity một cách máy móc.

## 18. Vì sao không nên tự viết HTTP introspector từ đầu?

Một custom HTTP implementation dễ sai ở các điểm:

- Gửi token ở query string khiến proxy log/browser history lưu lại.
- Dùng GET thay vì POST form theo contract RFC 7662.
- Không xác thực RS caller hoặc gửi client secret tới endpoint tùy ý.
- Tắt TLS hostname verification.
- Coi HTTP 200 là token active dù `active:false`.
- Chấp nhận `active:"true"` là string truthy.
- Deserialize JSON không giới hạn kích thước.
- Trả token metadata cho caller không được quyền.
- Catch AS outage rồi tạo principal.
- Retry vô hạn gây introspection storm.
- Log raw token trong error message.
- Không hiểu `exp` là Unix seconds ở wire và có adapter normalize sang `Instant`.

**Ưu tiên implementation tiêu chuẩn + decorator**. Chỉ thay HTTP client khi có yêu cầu thực, có test AS contract và peer review bảo mật.

## 19. Không biến introspector thành cơ sở dữ liệu hồ sơ người dùng

Kết quả introspection có thể chứa `sub`, `username`, `client_id`, `iat`, `jti`, scope hoặc metadata riêng.

### 19.1. Field nào nên xuất hiện trong principal?

| Field | Nên giữ khi nào? | Rủi ro nếu giữ sai |
| --- | --- | --- |
| `iss` | Khi cần issuer trust/context | Endpoint/tenant confusion |
| `aud` | Khi cần resource validity | Cross-resource token substitution |
| `scope` | Khi cần authority mapping | Grant leak ngoài resource |
| `exp` | Khi cần expiry/cache TTL | Chấp nhận token hết hạn |
| `sub` | Khi cần user/object authorization | Cross-service user correlation |
| `client_id` | Khi cần workload identity/quota/audit | Cross-service client correlation |
| `username`/email | Chỉ khi thật sự có mục đích/phân quyền | PII vào logs/downstream |
| `jti` | Chỉ profile thật sự cần token ID | Theo dõi token/metrics cardinality |
| `cnf` | Khi sender binding profile yêu cầu | Bỏ sẽ gây token downgrade |
| Raw token | **Không lưu trong principal attributes** | Credential exposure |

**Điều kiện tối thiểu không phải “xóa tất cả”**, mà là đủ cho security policy. Ví dụ Billing cần `cnf` thì không được xóa trong projection của route đó.

### 19.2. Không log cả Authentication

```java
// SAI:
log.info("Authentication: {}", SecurityContextHolder
    .getContext().getAuthentication());
```

Một `Authentication` có thể chứa token hoặc principal attributes nhạy cảm; hãy log **outcome, route group, request ID, reason enum** không chứa credential. Không đặt raw token hoặc token HMAC fingerprint vào metric label.

## 20. Unit test wrapper: kiểm đúng context, không cần AS thật

Một ưu điểm của mô hình decorator là `StrictOrdersIntrospector` có thể được kiểm thử độc lập với network. Chỉ cần một delegate stub trả `OAuth2AuthenticatedPrincipal` hoặc ném lỗi như AS adapter.

### 20.1. Fixture kiểm thử bằng JUnit 5

```java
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

import static org.junit.jupiter.api.Assertions.*;

class StrictOrdersIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal validPrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-7",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "sub", "orders-subject-7",
                "exp", NOW.plusSeconds(300)),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }

    static StrictOrdersIntrospector with(
            OpaqueTokenIntrospector delegate) {
        return new StrictOrdersIntrospector(
            delegate,
            "https://auth.example.test",
            "orders-api",
            CLOCK);
    }

    @Test
    void acceptsValidIssuerAudienceAndExpiry() {
        OpaqueTokenIntrospector delegate = token -> validPrincipal();
        assertNotNull(with(delegate).introspect("synthetic-active"));
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("billing-api"),
                    "exp", NOW.plusSeconds(300)),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-active"));
    }

    @Test
    void rejectsExpiredAtExactBoundary() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("orders-api"),
                    "exp", NOW),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-expired"));
    }

    @Test
    void propagatesTransportOutageWithoutCreatingPrincipal() {
        IllegalStateException simulatedOutage =
            new IllegalStateException("synthetic network outage");
        OpaqueTokenIntrospector delegate = token -> {
            throw simulatedOutage;
        };

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> with(delegate).introspect("synthetic-token"));
        assertSame(simulatedOutage, error);
    }

    @Test
    void rejectsUnexpectedSenderBindingOnBearerOnlyRoute() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("orders-api"),
                    "exp", NOW.plusSeconds(300),
                    "cnf", Map.of("jkt", "synthetic-jwk-thumbprint")),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-bound-token"));
    }
}
```

**Giới hạn:** đây là **unit test cho wrapper**, không kiểm chứng HTTP client Spring dùng đúng authentication method, không xác minh `active` từ AS, và không chạy request qua filter chain. `IllegalStateException` chỉ là lỗi mô phỏng, không đại diện cho mọi exception type của HTTP adapter thật.

### 20.2. Test matrix nhỏ cho `StrictOrdersIntrospector`

| Input từ delegate | Expected |
| --- | --- |
| Issuer đúng, audience đúng, exp tương lai, không `cnf` | Trả principal |
| `iss` thiếu | Reject |
| `iss` khác expected | Reject |
| `aud` thiếu | Reject |
| `aud` là string `orders-api` | Accept nếu contract cho phép |
| `aud` chứa `orders-api` trong collection | Accept |
| `aud` chỉ có `billing-api` | Reject |
| `exp` thiếu | Reject |
| `exp` bằng `now` | Reject |
| `exp` là `Instant` tương lai | Accept |
| `exp` là `Long` Unix seconds tương lai | Accept |
| `exp` là chuỗi tùy ý | Reject theo contract |
| `cnf` có trong Bearer-only profile | Reject |
| Delegate ném error do token inactive | Propagate, không tạo principal |
| Delegate ném error do AS outage | Propagate, không tạo principal |

**Đừng dùng token đã hết hạn trong test audience**: request bị từ chối do expiry sẽ không chứng minh audience validation hoạt động.

## 21. Test authority mapping: không cấp thừa scope/role

Các trường hợp nên thử riêng với `limitAuthorities`/`parseScopes`:

- `scope="orders:read"` → chỉ `SCOPE_orders:read`.
- `scope="orders:reader"` → **không** `SCOPE_orders:read`.
- `scope="orders:read payroll:admin"` → không có `SCOPE_payroll:admin`.
- `scope=[]` → không tự cấp quyền.
- `scope` là object thay vì string/collection → không cấp quyền; nếu schema bắt buộc nên reject.
- `scope` trùng lặp → chuẩn hóa hoặc reject rõ ràng, không để cache chứa kết quả bất nhất.
- `scope` có giá trị không hợp lệ/empty entry → reject theo contract.
- `client_id` từ trusted AS metadata được dùng cho workload policy, không đọc `X-Client-ID` do client tự đặt.
- `ROLE_ADMIN` không được tạo từ `scope=admin` nếu policy không cho phép.
- Nếu principal cần `sub` cho ownership, thiếu `sub` phải được xử lý đúng contract, không tự dùng một placeholder chung cho mọi user.

### 21.1. Một unit test rút gọn

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

import static org.junit.jupiter.api.Assertions.*;

class AuthorityMappingTest {
    @Test
    void limitsAuthoritiesToResourceScopes() {
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-7",
            Map.of(
                "sub", "orders-subject-7",
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "scope", "orders:read payroll:admin",
                "exp", java.time.Instant.parse("2030-01-01T00:10:00Z")
            ),
            List.of()
        );

        var mapped = limitAuthorities(verified);

        Set<String> names = mapped.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), names);
        assertFalse(names.contains("SCOPE_payroll:admin"));
    }
}
```

Đoạn test giả định `limitAuthorities` là phương thức đã được đặt trong utility class để gọi; import/static import và package wiring cần bổ sung. Test phải được chạy với **bản code thực**, không phải chỉ copy assertion.

### 21.2. Token scope khác data field authority

Nếu `verified.getAuthorities()` đã có `ROLE_ADMIN` do một delegate tùy chỉnh sai, không nên chỉ nối thêm `SCOPE_orders:read` vào collection cũ. Hãy **xây danh sách authorities mới từ metadata đã kiểm và allowlist**; nếu không sẽ giữ nguyên một authority vượt quyền.

## 22. Contract test HTTP introspection với AS test server

Unit test không chứng minh delegate gọi đúng AS hoặc parse RFC 7662 đúng cách. Cần test HTTP integration riêng bằng WireMock, MockWebServer hoặc AS test cô lập.

### 22.1. Kiểm request tới AS

```http
POST /oauth2/introspect HTTP/1.1
Host: as.test.example.test
Authorization: Basic <TEST_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_TOKEN>
```

Test cần chứng minh:

1. URL/host được chọn từ config, không từ token/client header.
2. Method `POST`, body `application/x-www-form-urlencoded`.
3. Credential của RS caller theo phương thức AS yêu cầu.
4. Token nằm ở form body, không đi qua URL query hoặc logs.
5. TLS hostname/CA verification đúng.
6. Response parser phân biệt `active:true` và `active:false`.
7. `token_type_hint` chỉ là hint; sai hint không được xem là bằng chứng quyền.
8. Không auto-follow redirect tới attacker host kèm credential.
9. Response JSON size/schema bounds được kiểm.
10. AS trả metadata per-RS caller theo authorization policy.

### 22.2. Các HTTP responses phải mô phỏng

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

**Không nhập cả ba thành “token expired”.** Với 503/429, AS chưa đưa ra kết luận token; tùy exception translation của ứng dụng, RS có thể trả lỗi tạm thời, nhưng tuyệt đối không cho business handler tiếp tục.

### 22.3. Synthetic token và PII

Dùng token giả trong test, **không dùng credential production**. Nếu cần test secret redaction, dùng marker độc lập và kiểm marker không xuất hiện trong **application logs, proxy logs, APM export và test reports**.

## 23. MockMvc và filter chain: tích hợp custom introspector thật

Một `OpaqueTokenIntrospector` bean có mặt trong Spring context **không bảo đảm** `BearerTokenAuthenticationFilter` của route thực đang dùng nó.

Test với `MockMvc` hoặc real HTTP server phải đi qua đúng `SecurityFilterChain`:

```java
// PSEUDOCODE: cần MockMvc áp Spring Security filters,
// controller test, AS test server và cấu hình route phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-only-token"))
    .andExpect(status().isForbidden());
```

**Để kiểm `403` do thiếu scope**, cần bảo đảm token active, audience đúng, không bị CSRF ngăn trước (tùy mô hình web), và business handler không có lỗi khác. Nếu `POST` bị 403 do CSRF, đó **không** là bằng chứng scope mapping an toàn.

### 23.1. Không chỉ dùng @WithMockUser

`@WithMockUser` giúp test authorization ở service/controller, nhưng có thể **bỏ qua bearer token filter và introspection** bằng cách dựng sẵn SecurityContext. Phải bổ sung test request có `Authorization: Bearer ...` thật với AS stub.

### 23.2. Wiring tests không được bỏ sót chain ordering

- `securityMatcher("/api/orders/**")` chỉ áp cho đường tương ứng.
- Nếu có chain `permitAll` hoặc `@Order` không hợp lý, API có thể bị bắt trước và bypass introspector.
- Nếu custom bean `OpaqueTokenIntrospector` không được dùng, unit test wrapper vẫn pass nhưng HTTP E2E fail.
- Nếu nhiều AS, test từng route có đúng manager/AS/caller credentials.
- Nếu app có cookies, form login hoặc session, test route cần cơ chế credential nào.

## 24. Kiểm thử dependency failure và chaos

Một hệ thống bình thường có thể che lỗi “fail-open” chỉ xuất hiện khi AS/Redis gặp sự cố.

### 24.1. Bảng fault injection

| Fault | Kỳ vọng |
| --- | --- |
| AS HTTP 500 | Không cấp quyền, có metric AS unavailable |
| AS HTTP 503 + Retry-After | Không gọi handler, retry theo budget |
| AS HTTP 429 | Không cache inactive giả |
| AS timeout | Không trả principal giả |
| DNS failure | Không chuyển sang host tùy ý |
| TLS cert invalid | Không tắt hostname validation |
| AS trả JSON không có `active` | Không coi token active |
| AS trả `active:"true"` | Reject schema |
| AS trả active true thiếu `aud` cần thiết | Reject |
| AS trả exp quá khứ | Reject |
| AS replica stale khi revoke | Đo độ trễ, không cho cache kéo dài |
| Cache backend outage | Không trả principal thiếu xác minh |
| Cache chỉ có expired entry | Không dùng stale active |
| Rate limit bị chạm | Không dùng fallback allow |
| DPoP replay store down | Không bỏ replay prevention ở route yêu cầu |
| Certificate header spoofing | Không suy mTLS proof từ header public |

### 24.2. Failure của AS không nhất thiết là 401

Nếu AS unavailable, token **có thể vẫn hợp lệ**; RS không thể xác minh. Phản hồi `503` có thể phù hợp nếu API có handler/error taxonomy riêng. **Đừng khẳng định Spring tự ánh xạ mọi exception từ HTTP introspector sang 503**. Kiểm hành vi thực tế và tránh phân loại outage là token revoked.

## 25. Nhiều trường hợp cần custom transport chứ không custom principal

Ví dụ AS dùng **mutual TLS client authentication** cho RS introspection caller:

```text
Resource Server (HTTP client with RS certificate)
    -> mTLS handshake
    -> AS introspection endpoint
    -> caller authenticated
    -> token state/metadata response
```

Điều này khác với **mTLS certificate-bound access token** mà client API trình bày tới RS:

| Quan hệ | Thành phần chứng minh identity | Mục đích |
| --- | --- | --- |
| RS → AS introspection | RS client credential, mTLS hoặc private-key assertion | AS biết ai đang hỏi token state |
| OAuth client → RS resource request | Bearer token hoặc token + sender proof/cert | RS biết request sở hữu token hợp lệ |
| AS → RS metadata | Token status, audiences, scopes, `cnf` | RS thực thi policy token |
| RS → Business layer | Authenticated principal và route policy | Authorization trên tài nguyên cụ thể |

**Bật mTLS cho kết nối RS→AS không tự làm access token trở thành mTLS-bound** khi client gọi RS. Đó là hai trust boundaries.

### 25.1. HTTP client production cần được cấu hình đúng

Có thể cần:

- Client certificate và private key ở keystore/secret store.
- Trust store và hostname verification của AS.
- Connection/read timeouts, TLS handshake timeout.
- Redirect policy và proxy authentication tách khỏi AS caller auth.
- Response size limit, JSON schema validation.
- Retry budget/backoff và circuit breaker.
- Credential rotation và rollout đồng bộ.
- Observability chỉ log outcome/latency, không log token/secret.

**Một cấu hình TLS cho embedded Spring Boot server không mặc nhiên áp lên HTTP client của introspector**. Kiểm đúng version/wiring và test network path thật.

## 26. Ma trận kiểm thử tổng hợp — tùy biến introspector

Bảng dưới đây là bộ **test cases minh họa**; kết quả chỉ được coi đạt khi có test/observation tương ứng. Có thể ánh xạ mỗi ID vào test class, issue và runbook.

| # | Tình huống | Assertion cần đạt |
| ---: | --- | --- |
| 1 | Delegate trả principal với `iss/aud/exp` đúng | Custom introspector trả principal |
| 2 | Token string rỗng | Reject không log raw token |
| 3 | Token null từ adapter lỗi | Reject |
| 4 | Delegate trả null principal | Reject |
| 5 | AS trả `active:false` | Không có Authentication thành công |
| 6 | AS trả HTTP 200 nhưng `active` thiếu | Không cấp quyền |
| 7 | AS trả `active:"true"` dạng string | Reject schema |
| 8 | Token không tồn tại | 401 token invalid |
| 9 | Token revoked | Từ chối sau enforcement window |
| 10 | Token expired | Từ chối |
| 11 | `iss` đúng string exact | Accept nếu các kiểm tra khác đạt |
| 12 | `iss` thiếu | Reject theo contract |
| 13 | `iss` từ issuer khác | Reject |
| 14 | `iss` type number | Reject |
| 15 | `aud` string `orders-api` | Accept nếu contract cho phép |
| 16 | `aud` list chứa `orders-api` | Accept |
| 17 | `aud` là `billing-api` | Reject |
| 18 | `aud` thiếu | Reject |
| 19 | `aud` có kiểu map/number | Reject |
| 20 | `exp` Instant tương lai | Accept |
| 21 | `exp` Long Unix seconds tương lai | Accept |
| 22 | `exp` đúng bằng now | Reject |
| 23 | `exp` trong quá khứ | Reject |
| 24 | `exp` thiếu | Reject nếu contract yêu cầu |
| 25 | `exp` string không được adapter normalize | Reject theo contract |
| 26 | Scope `orders:read` | Map thành `SCOPE_orders:read` |
| 27 | Scope `orders:reader` | Không map thành read |
| 28 | Scope `payroll:admin` từ AS | Không cấp quyền payroll cho Orders |
| 29 | Scope vắng mặt | Không tự cấp quyền |
| 30 | Scope giá trị sai kiểu | Không tạo authority vượt quyền |
| 31 | Scope có duplicate entries | Normalize/reject có test rõ |
| 32 | Legacy delegate trả `ROLE_ADMIN` ngoài allowlist | Không truyền nguyên authority đó |
| 33 | Mapping custom thêm scope không có trong AS | Test phải fail |
| 34 | Thiếu `sub` với user-owned operation | Reject hoặc fail object authorization theo contract |
| 35 | Client Credentials không có human `sub` | Không tự bịa user identity |
| 36 | Principal có username/email từ AS | Projection không đưa field ngoài nhu cầu vào downstream |
| 37 | Logs serialize raw token | Secret scanner/test phát hiện |
| 38 | Logs serialize full principal | Privacy test phát hiện |
| 39 | AS credential bị log | Test/monitor báo rò |
| 40 | `cnf.jkt` có trên Bearer-only route | Reject downgrade theo ví dụ |
| 41 | DPoP-bound route thiếu `cnf.jkt` | Reject |
| 42 | DPoP proof sai `ath` | Request proof verifier reject |
| 43 | DPoP proof `jti` replay across replicas | Replay store ngăn chấp nhận lặp |
| 44 | mTLS-bound route thiếu cert | Reject |
| 45 | Token cert A dùng cert B | Reject |
| 46 | Client spoof `X-Client-Cert` | Gateway/RS không tin header tùy ý |
| 47 | AS HTTP 401 do RS caller credential | Không trả principal |
| 48 | AS HTTP 403 due introspection authorization | Không rò token metadata |
| 49 | AS HTTP 429 | Không cache inactive giả |
| 50 | AS HTTP 503 | Không fail-open |
| 51 | AS timeout | Không tạo authenticated principal giả |
| 52 | AS trả JSON cực lớn | Response body bound có hiệu lực |
| 53 | AS trả redirect tới host lạ | Không gửi token/credential ra host lạ |
| 54 | AS certificate invalid | Không bỏ TLS peer validation |
| 55 | Cache có active metadata còn TTL | Dùng theo policy, vẫn kiểm binding/request |
| 56 | Cache active đã qua `exp` | Không dùng |
| 57 | Cache active hết TTL, AS unavailable | Không dùng stale |
| 58 | Negative cache bị flood bởi token ngẫu nhiên | Có bounded size/eviction |
| 59 | Cache key không chứa issuer | Test cross-issuer pollution thất bại |
| 60 | Cache key không chứa RS caller/policy version | Test cross-caller data leak thất bại |
| 61 | Token AS A mang tới AS B route | Không gửi secret sai AS hay cấp quyền |
| 62 | Request header tự chọn introspection URL | Không SSRF/exfiltration |
| 63 | Một AS-backed bean bị custom bean ẩn | Integration test thấy đúng delegate |
| 64 | Bean tồn tại nhưng chain khác bắt route | Protected route vẫn không bypass |
| 65 | `@WithMockUser` test pass nhưng bearer filter hỏng | E2E test phải phát hiện |
| 66 | Active token thiếu scope cần cho POST | 403 do scope (không phải do CSRF/expiry) |
| 67 | Scope đúng nhưng user khác tenant | Object authorization reject |
| 68 | Client gửi token sai audience có scope giống Orders | Audience validation reject |
| 69 | AS replica stale sau revoke | Đo enforcement lag mọi region |
| 70 | Store rollback làm revoked token active trở lại | Test state consistency phát hiện |
| 71 | Introspector proxy có retry vô hạn | Retry budget/concurrency test fail |
| 72 | Một RS token spraying làm AS quá tải | Fair-share/load test bảo vệ RS khác |
| 73 | Change policy scope không invalidate cache cũ | Versioning/invalidation test |
| 74 | Secret rotation C1→C2 | Mọi instance dùng C2 trước retire C1 |
| 75 | HTTP transport dùng private CA không đúng | Test TLS từ chối |
| 76 | Spring Security upgrade thay introspector builder | Version compatibility tests phát hiện |
| 77 | RFC 7662 `active:false` response kèm metadata user | AS minimization contract test thất bại |
| 78 | Token state có `exp` Unix seconds, adapter hiểu milliseconds | Boundary test phát hiện |
| 79 | Cùng DPoP token nhưng proof sai ở request sau khi cache hit | Request-level proof vẫn bị kiểm |
| 80 | AS caller authorized một audience khác | Token metadata không bị tiết lộ |

### 26.1. Cách xác định test coverage thực sự

- **Unit tests:** kiểm trực tiếp logic validate/normalize/transform; không cần AS HTTP.
- **Integration tests:** kiểm URI, RS caller credentials, RFC 7662 schema, TLS và errors.
- **MVC/E2E tests:** đi qua bearer filter, AuthenticationManager, provider, introspector, authorization.
- **Concurrent/chaos tests:** kiểm cache, replay store, AS outage/replica lag, load shedding.
- **Privacy tests:** kiểm token/PII không vào logs, traces, error responses hoặc metrics.
- **Security review:** xác minh AS trust, issuer routing, scope/authority mapping, data retention.

**Test HTTP 401 đơn lẻ không chứng minh đúng nguyên nhân bị từ chối**; giữ mọi điều kiện khác hợp lệ khi kiểm một validation predicate.

## 27. Gherkin Given–When–Then cho những tình huống cốt lõi

```gherkin
Feature: Tùy biến OpaqueTokenIntrospector an toàn

  Scenario: Token active với đúng context được xác thực
    Given RS dùng AS-backed OpaqueTokenIntrospector
    And token T active có issuer auth.example.test
    And token T có aud=orders-api và exp tương lai
    When client gửi T đến Orders API
    Then custom validator chấp nhận metadata
    And Spring Security còn phải kiểm scope và object policy

  Scenario: Token active nhưng sai audience bị chặn
    Given token T còn active
    And token T có aud=billing-api
    And Orders chỉ chấp nhận aud=orders-api
    When Orders introspect T
    Then validator từ chối T
    And không tạo authenticated principal cho Orders

  Scenario: Delegate trả inactive không được khôi phục quyền
    Given AS trả {"active": false}
    When custom introspector gọi delegate
    Then introspection kết thúc bằng từ chối xác thực
    And không có authenticated principal giả

  Scenario: AS outage vẫn fail closed
    Given không có cache introspection còn hạn
    And AS HTTP 503 hoặc timeout
    When client gửi Bearer token đến protected API
    Then RS không cấp quyền truy cập
    And business handler không chạy

  Scenario: Phép ánh xạ scope không tạo quyền mới
    Given token active có scope orders:read payroll:admin
    And Orders chỉ cho phép orders:read và orders:write
    When custom introspector ánh xạ authorities
    Then principal chỉ có SCOPE_orders:read
    And không có SCOPE_payroll:admin hoặc ROLE_ADMIN

  Scenario: Cache có token metadata nhưng DPoP proof sai
    Given RS có cached active=true và cnf.jkt của T
    And request hiện tại chứa DPoP proof có ath sai
    When request đến route bắt buộc DPoP
    Then proof verifier từ chối
    And cached active không bỏ qua sender binding

  Scenario: AS trả token đã revoke qua replica stale
    Given T đã revoked tại nguồn có thẩm quyền
    And một replica đang chậm hội tụ
    When staging chạy revoke consistency test qua mọi vùng
    Then test đo và báo enforcement lag
    And rủi ro ngoài contract không bị che bởi cấu hình cache

  Scenario: Không dùng issuer URL từ header tự khai
    Given client gửi header X-Introspection-Url do attacker chọn
    When RS nhận opaque token
    Then RS chỉ dùng endpoint từ trusted registry/config
    And raw token và RS secret không bị gửi ra ngoài allowlist

  Scenario: Custom bean không biến protected API thành public
    Given Spring có nhiều SecurityFilterChain
    And một chain có custom OpaqueTokenIntrospector
    When request tới protected Orders route
    Then bearer filter thực sự chạy trên route đó
    And request thiếu token bị từ chối

  Scenario: Không lộ credential trong observability
    Given introspection HTTP client gọi AS bằng secret của RS
    When request thành công hoặc thất bại
    Then logs không chứa Bearer token, RS secret hoặc full introspection body
    And metrics chỉ có safe outcome/route dimensions
```

Gherkin trên mô tả hành vi mong muốn, không phải các bước executable nếu chưa triển khai fixtures, AS stub, step definitions và assertions.

## 28. Case study: ba Resource Servers, một Authorization Server

**Giả định kiến trúc:**

- AS: `https://auth.example.test` phát hành opaque access tokens.
- **Orders API:** đọc/sửa đơn hàng theo user và tenant.
- **Billing API:** dữ liệu tài chính, bắt buộc mTLS-bound token.
- **Reports API:** machine-to-machine Client Credentials, scope `reports:read`.
- AS trả metadata theo quyền của từng RS introspection caller.
- Mỗi RS có credential riêng và một introspector/profile riêng.
- Token có expiry và có thể bị revoked; RS có cache theo risk appetite.

### 28.1. Policy đúng cho từng RS

| RS | Introspection caller | Metadata cần | Kiểm bổ sung |
| --- | --- | --- | --- |
| Orders | `orders-rs` | `active, iss, aud, scope, exp, sub` | User/object/tenant checks |
| Billing | `billing-rs` | `active, iss, aud, scope, exp, cnf.x5t#S256` | TLS cert binding + transaction policy |
| Reports | `reports-rs` | `active, iss, aud, scope, exp, client_id` nếu cần | Workload authorization/quota |

**Không chia sẻ một cached full principal giữa ba RS** chỉ vì token value giống nhau. AS có thể trả metadata projection khác nhau theo caller.

### 28.2. Sai lầm 1: reuse `StrictOrdersIntrospector` cho Billing

Wrapper Orders ở phần 7 từ chối `cnf` để bảo vệ Bearer-only route. Đưa nguyên wrapper đó sang Billing sẽ khiến token mTLS-bound hợp lệ bị từ chối hoặc đội phát triển sửa bằng cách xóa check `cnf` rồi **bỏ luôn proof verification**.

Giải pháp: **profile riêng theo RS**, với validator context và request-level proof layer của Billing. Không dùng một boolean `ignoreBinding=true` mà người gọi public có thể bật.

### 28.3. Sai lầm 2: ánh xạ quyền chung cho mọi API

Nếu Orders mapper giữ `SCOPE_billing:write` của token đa audience, mã downstream có thể vô tình coi đó là quyền tại Billing khi reused auth context.

Giải pháp: **authority allowlist theo đúng resource**, scope/audience hẹp từ lúc cấp token, và test cross-resource confusion.

### 28.4. Sai lầm 3: AS introspection replica stale

AS trả `active:true` từ replica 90 giây sau revoke, trong khi RS chỉ cache 5 giây. Giảm TTL thêm không làm phục hồi consistency.

Giải pháp: đo **end-to-end revoke lag**, điều chỉnh AS state read/invalidation/versioning, và tránh “đọc replica cũ” như fallback availability cho route nhạy cảm.

### 28.5. Sai lầm 4: token spraying và retry storm

Attacker thay token mỗi request, khiến cache hit gần 0, AS cạn capacity. Adapter retry 3 lần cho mỗi timeout lại làm nặng hơn.

Giải pháp: pre-auth rate limit, AS quota theo RS caller, concurrency cap, retry budget và circuit breaker. **Không cho qua khi budget hết**.

## 29. Observability: biết introspector đang làm gì mà không lộ dữ liệu

Những metrics an toàn có thể gồm:

- `oauth_introspection_requests_total` theo RS, outcome enum.
- `oauth_introspection_duration_seconds` theo AS trusted alias và route group.
- `opaque_token_validation_denied_total` theo `wrong_audience`, `expired`, `wrong_issuer`, `binding_missing`.
- `introspection_unavailable_total` theo `timeout`, `429`, `5xx`, `tls_error`.
- `opaque_introspection_cache_hit_ratio` và eviction count.
- `opaque_introspection_inflight` và rejected due to budget.
- `revocation_enforcement_lag_seconds` từ AS commit đến RS deny.
- `privacy_introspection_unexpected_fields_total` theo field name allowlist.
- `security_policy_version` theo deployment, không có secret.

Không dùng `sub`, `jti`, token fingerprint, raw token, DPoP `jti` hoặc email làm Prometheus metric labels. Chúng vừa tạo **cardinality cao**, vừa trở thành correlation identifier.

### 29.1. Tracing nên giới hạn gì?

Trace span có thể lưu `service.name`, `route.template`, outcome, AS alias, latency và error category. Không gắn full URL có query secrets, raw Authorization header, introspection form body, client secret hoặc full `OAuth2AuthenticatedPrincipal`.

### 29.2. Audit kỹ thuật và audit nghiệp vụ khác nhau

- **Security audit:** lưu sự kiện xác minh và lý do deny theo safe enum.
- **Business audit:** lưu hành động đã được ủy quyền theo subject/client scoped ID và object ID đúng retention.
- **Incident diagnostics:** có thể cần token correlation riêng nhưng phải bảo vệ bằng RBAC, HMAC key riêng và retention ngắn.

Không biến custom introspector thành nơi ghi tất cả PII chỉ để “tiện điều tra”.

## 30. Các anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách đúng |
| --- | --- | --- |
| Bắt `Exception` rồi tạo principal mặc định | **Fail-open** | Propagate error, không cấp quyền |
| Tin HTTP 200 mà không kiểm `active` | Nhận inactive token | Dùng AS-backed RFC 7662 adapter |
| Bỏ `aud` vì “AS đã kiểm active” | Token API khác được dùng | Audience validation hoặc contract tương đương |
| Xóa `iss` mà không có AS trust binding | Issuer confusion | Trusted AS config + issuer policy |
| Bỏ `exp` rồi cache vô hạn | Token hết hạn vẫn được nhận | TTL chặn bởi expiry |
| Parser scope dùng `contains("read")` | Nâng quyền sai | Tokenize scope chính xác |
| Thêm `ROLE_ADMIN` từ một field user-controlled | Elevation of privilege | Trusted metadata + allowlist |
| Copy nguyên delegate authorities không lọc | Quyền ngoài resource | Whitelist và tests |
| Return full database/token JSON làm principal | Lộ PII/secret | Minimal projection |
| Log raw token để debug | Credential exposure | Safe request ID / outcome |
| Dùng `token` làm cache key Redis rõ chữ | Token bị lộ trong key listing | HMAC scoped key |
| Cache chung mọi issuer/tenant/RS | Cross-context data leak | Cache namespaces |
| Cache 503 như `active:false` | False inactive, outage bị che | Unavailable độc lập |
| Dùng stale active sau cache expiry | Revoked token có thể đi qua | Fail closed |
| Dùng client header chọn AS | SSRF + token/credential exfiltration | Trusted issuer registry |
| Tắt TLS peer verification | MITM lấy token/secret | Trusted CA/hostname validation |
| Coi `cnf` trong introspection đã đủ DPoP | Bỏ request proof | Proof verifier mỗi request |
| Tin `X-Client-Cert` công khai | mTLS spoofing | Trusted gateway + verified cert |
| DPoP replay cache riêng từng pod | Replay xuyên replicas | Atomic/shared replay policy |
| Tự viết provider toàn bộ chỉ để check aud | Tăng lỗi xác thực | Decorator introspector |
| Custom bean làm Boot mất delegate | Startup error hoặc wrong wiring | Delegate explicit / qualifier |
| Chỉ unit test wrapper | Bỏ qua filter/AS caller/TLS | HTTP integration/E2E |
| Chỉ dùng `@WithMockUser` | Không kiểm bearer introspection | Bearer-header integration tests |
| Coi 401 từ AS là token revoked | Sai chẩn đoán sự cố | Distinguish caller auth vs token state |
| Dùng một config cho Billing và Orders | Sai audience/binding profile | Per-resource policies |
| Chạy chaos test bằng credential thật | Secret leakage và tác động production | Synthetic test tokens |

## 31. Runbook: rollout custom introspector an toàn

### Trước khi viết code

1. Chốt AS–RS contract: caller identity, `active`, required metadata, aud, issuer, scope, exp, `cnf`.
2. Xác định route/profile: Bearer-only, mTLS-bound hay DPoP-bound; không gộp bừa.
3. Quyết định extension point nhỏ nhất: wrapper, HTTP transport, cache hay request proof filter.
4. Xác định policy khi AS lỗi, cache TTL, revoke lag và người chịu trách nhiệm.
5. Xem dữ liệu/PII nào thực sự cần trong principal và logs.
6. Chọn test AS, synthetic tokens và cách xác minh dependencies.

### Khi triển khai

1. Viết delegate dựa trên framework nếu có thể; không phát minh HTTP client không cần thiết.
2. Thêm validator theo trusted config, fail-closed khi metadata thiếu/sai.
3. Giới hạn authorities thành tập quyền đã được AS cấp và RS công nhận.
4. Bảo đảm `SecurityFilterChain` dùng đúng bean/introspector.
5. Thêm TTL-bounded cache nếu risk appetite cho phép; không cache unavailable.
6. Bật timeout, concurrency limits, retry budget và AS quotas.
7. Giữ metadata `cnf` nếu profile yêu cầu proof; thêm request verifier riêng.
8. Bảo vệ secret manager/TLS trust/redirect policy.
9. Redact logs/metrics/tracing trước khi chạy integration tests.

### Trước production rollout

1. Unit tests issuer/audience/exp/scope/authority/projection.
2. Contract HTTP tests AS `active:true/false`, caller 401, AS 429/503, malformed response.
3. MockMvc/E2E tests filter chain, 401 vs 403, object authorization.
4. Fault injection AS outage, cache backend outage, replica lag.
5. Binding tests mTLS cert mismatch và DPoP proof/replay nếu route yêu cầu.
6. Privacy tests token/secret không xuất hiện trong logs/APM.
7. Canary từng RS, so validation-deny rate, AS p99, cache hit ratio, resource SLO.
8. Có rollback plan không vô hiệu hóa validation.

### Sau rollout

1. Đo revoke enforcement lag thực tế và so với contract.
2. Review config/AS credentials, cache and policy version.
3. Theo dõi wrong-audience, parsing-error và unavailable trends.
4. Audit data minimization, request traces và secret rotation.
5. Chạy lại integration tests sau Spring Security/Boot upgrade hoặc đổi AS implementation.
6. Tái đánh giá threat model nếu thêm issuer, RS hoặc token profile mới.

**Rollback không có nghĩa trở lại implementation “cho qua khi AS timeout”.** Một emergency change có thể tạm giảm chức năng hoặc trả lỗi tạm thời, nhưng không hạ thấp điều kiện xác thực cho protected route.

## 32. Checklist kiểm tra chất lượng triển khai

### Delegate và ranh giới tin cậy

- [ ] Introspection endpoint xuất phát từ trusted config/registry, không từ raw token/header.
- [ ] RS caller authentication/authorization đã được AS công nhận.
- [ ] TLS peer hostname/CA validation đúng, không có trust-all.
- [ ] Response `active` được kiểm boolean, inactive không tạo principal.
- [ ] Timeout, 429, 5xx và malformed responses không tạo authenticated principal.
- [ ] Client secret/token/PII không xuất hiện trong logs, exceptions hoặc metrics.
- [ ] Nếu custom transport, AS contract HTTP POST form được kiểm thử.

### Validation và authority mapping

- [ ] Issuer context đúng và không tin `iss` chưa xác minh.
- [ ] Audience bắt buộc được kiểm đúng theo AS–RS contract.
- [ ] `exp`, `nbf` và token type/profile được xử lý theo contract.
- [ ] Không thiếu metadata bắt buộc mà vẫn cấp quyền.
- [ ] Scope parser không dùng substring matching.
- [ ] Authorities không chứa scope/role ngoài tập được cấp và resource allowlist.
- [ ] Principal ID cho user/workload ổn định, không có PII dư thừa.
- [ ] Business object/tenant authorization vẫn tồn tại sau Spring auth.

### Cache, revocation và sender binding

- [ ] Positive cache TTL không vượt `exp`, có bounded entries.
- [ ] Negative cache giới hạn size/TTL và không cache lỗi hạ tầng.
- [ ] Cache key theo issuer/RS/tenant/policy version, không raw token.
- [ ] Có đo revoke lag bao gồm AS replicas và RS cache.
- [ ] DPoP/mTLS token không bị hạ cấp thành Bearer.
- [ ] `cnf` và request proof/cert được xác minh theo từng request.
- [ ] DPoP replay prevention phân tán/atomic theo profile.
- [ ] AS outage/cache miss không fail-open.
- [ ] Rate/concurrency limit chống token spraying và retry storms.

### Test và vận hành

- [ ] Unit test validator bằng `Clock.fixed`, không phụ thuộc đồng hồ thật.
- [ ] Test audience/issuer/expiry sai riêng biệt với những điều kiện còn lại hợp lệ.
- [ ] HTTP integration test introspection endpoint/credential/TLS.
- [ ] MockMvc/E2E kiểm filter chain và bearer-token path thực.
- [ ] Test 401/403/outage được phân loại đúng.
- [ ] Test multi-issuer/tenant data isolation và anti-SSRF.
- [ ] Test token replay/binding nếu ứng dụng dùng sender-constrained profiles.
- [ ] Privacy tests ở logs/APM/metrics và response body.
- [ ] Có runbook, audit/owner, config version, canary và rollback.
- [ ] Có regression tests khi nâng phiên bản Spring Security/AS.

## 33. Câu hỏi tự kiểm tra

1. `OpaqueTokenIntrospector` nằm ở đâu trong flow Spring Security Resource Server?
2. Vì sao Spring `AuthenticationManager` không phải OAuth Authorization Server?
3. `OpaqueTokenIntrospector.introspect(String)` nhận loại dữ liệu nào và trả loại object nào?
4. RFC 7662 yêu cầu field nào luôn có? Tại sao những field khác là tùy chọn theo chuẩn?
5. Khi nào nên bọc introspector, khi nào cần HTTP transport adapter?
6. Vì sao không nên tự viết HTTP client từ đầu chỉ để thêm kiểm audience?
7. Nếu AS trả `active:true` nhưng `aud=billing-api`, Orders có được tiếp tục không?
8. Nếu hợp đồng Orders yêu cầu `iss` mà response thiếu, phải làm gì?
9. `exp` trên wire và `exp` đã normalize trong Java có thể khác kiểu dữ liệu thế nào?
10. Tại sao dùng `Clock.fixed` trong unit test expiry tốt hơn phụ thuộc đồng hồ máy?
11. Scope `orders:reader` có nên tạo `SCOPE_orders:read` không?
12. Vì sao custom authority mapper không được copy `ROLE_ADMIN` từ principal chưa kiểm?
13. Một token không có `scope` có được mặc định mọi quyền không?
14. Tại sao `sub` có thể cần cho object ownership nhưng cũng là metadata nhạy cảm?
15. Có thể chỉ xóa PII ở Spring principal mà coi AS introspection đã tuân data minimization không?
16. Tại sao custom bean introspector có thể làm Boot auto-configuration rút lui?
17. Khi nào `NimbusOpaqueTokenIntrospector` constructor cần đối chiếu version?
18. Nếu HTTP 200 từ AS nhưng `active:false`, kết quả authentication là gì?
19. AS HTTP 429 khác gì với token inactive?
20. Vì sao không được tạo fake principal khi AS timeout?
21. Cache key tại sao cần issuer, RS caller và policy version?
22. Positive cache TTL có thể vượt `exp` không?
23. Khi AS revoke token, vì sao RS còn cache có thể tạm nhận token?
24. Vì sao AS replica stale có thể làm revoke lag lớn hơn cache TTL?
25. Single-flight có ngăn token spraying dùng nhiều token khác nhau không?
26. Rate limit có thể thay sender proof chống replay không?
27. `cnf.jkt` đủ để chứng minh DPoP proof của request hiện tại không?
28. `cnf.x5t#S256` phải so với dữ liệu TLS nào?
29. Vì sao không được tin `X-Client-Cert` do client public gửi?
30. Dynamic issuer routing từ `X-Issuer` có thể gây rủi ro gì?
31. `@WithMockUser` có chứng minh bearer filter/introspection thực sự chạy không?
32. Một test trả 403 do CSRF có chứng minh scope authorization đúng không?
33. Tại sao cần test HTTP 401 do caller secret sai tách khỏi `active:false`?
34. Khi Spring Security upgrade, những phần nào cần regression tests?
35. Thế nào là một custom introspector “fail closed nhưng vẫn có khả năng vận hành tốt”?

## 34. Ghi nhớ

**Tùy biến `OpaqueTokenIntrospector` nên là một lớp bảo vệ có mục đích rõ, không phải cách bỏ qua xác thực mặc định.** Với opaque access token, hãy để AS/AS-backed delegate kiểm tra token state theo RFC 7662, sau đó dùng wrapper để **ràng buộc issuer, audience, expiry, scope/authorities, principal projection và resource policy**.

**Không nâng quyền từ metadata chưa được chứng minh**, không trả principal giả khi AS 429/503/timeout và không coi HTTP 200 là token active. Phân biệt **invalid token**, **verification unavailable** và **authenticated-but-not-authorized** để xử lý đúng và giám sát được.

**Introspection có thể cache trạng thái token nhưng không thay thế revocation correctness**: TTL phải hữu hạn và chặn bởi `exp`, cache keys tách trust context, không cache lỗi hạ tầng như token inactive, và đo end-to-end revoke lag.

**`introspect(String token)` không tự có HTTP request proof**. Token bound mTLS/DPoP cần cả `cnf` đã xác minh **và** certificate/proof của request hiện tại, chống replay ở nơi phù hợp. Không hạ cấp binding thành Bearer.

**Thực hành an toàn nhất:** configuration và AS caller authentication tin cậy → delegate chuẩn → validation wrapper nhỏ → authority allowlist → request authorization/object policy → monitoring và tests. Custom code càng nằm gần security boundary, càng cần **negative tests, integration tests, fault injection và privacy review**.

### Tài liệu chuẩn và hướng dẫn tham khảo

**Spring Security / Spring Boot:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cách cấu hình opaque-token introspection, `OpaqueTokenIntrospector` và customization.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, providers, `SecurityContext`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authorities, scopes và route authorization.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource server auto-configuration theo phiên bản.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, precedence, environment và configuration binding.

**Chuẩn OAuth và token security:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access tokens, token endpoint và client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller auth, metadata và cache.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `cnf.jkt`, `ath`/`jti` và replay.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): tính public JWK thumbprint cho DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị OAuth security hiện đại.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): ví dụ BOLA và authorization lỗ hổng tại API.

*Endpoint, client credentials, epoch/TTL, Java code, JSON, cache key và test cases trong bài chỉ là ví dụ. Các đoạn code độc lập có thể cần imports/wiring hoặc API adjustment cho phiên bản Spring Security dự án đang dùng. Bài học này là bước soạn thảo STEP 4; Content QA/refactor chuyên môn được thực hiện ở STEP 6.*
