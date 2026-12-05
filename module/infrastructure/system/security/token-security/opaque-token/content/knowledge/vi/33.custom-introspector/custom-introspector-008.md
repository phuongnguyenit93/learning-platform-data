# Thêm principal attribute bằng custom OpaqueTokenIntrospector trong Spring Security

**Chương:** Custom introspector  
**Bài học:** Thêm principal attribute  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN

Bài học này hướng dẫn cách **bổ sung thuộc tính có kiểm soát vào `OAuth2AuthenticatedPrincipal`** khi một Spring Security Resource Server nhận **opaque access token** và xác minh token qua **OAuth 2.0 Token Introspection (RFC 7662)**. Mục tiêu không chỉ là viết `attributes.put(...)`, mà là trả lời: **thuộc tính đến từ đâu, có được tin không, gắn với identity nào, dùng để làm gì, có trở thành quyền truy cập hay dữ liệu nhạy cảm ngoài ý muốn không?**

Bối cảnh của module: **Authorization Server (AS)** quản lý vòng đời opaque token; **Resource Server (RS)** dùng introspection để biết token đang active, scope, audience, expiry và những metadata được AS cho phép xem. Spring Security chuyển kết quả thành principal/authorities, rồi mới áp dụng phân quyền. Thêm principal attribute là một **phép làm giàu dữ liệu sau xác minh**, không phải cách thay thế AS, tạo scope mới hoặc bỏ kiểm revocation.

> **Nguyên tắc:** chỉ đưa một giá trị vào principal khi nguồn cung cấp có thẩm quyền đối với giá trị đó, identity được liên kết chính xác và việc thêm thuộc tính **không tạo đặc quyền chưa được cấp**. Nếu thuộc tính bắt buộc để cấp quyền nhưng không thể xác minh, phải **từ chối hoặc không cấp quyền đó**, tuyệt đối không “default admin”.

**Phạm vi phiên bản:** ví dụ Java 17+ dùng kiểu cấu hình Spring Boot 3.x / Spring Security 6.x Servlet Resource Server. Một số tên implementation, constructor hoặc DSL có thể khác giữa các phiên bản; luôn kiểm Javadoc của bộ dependency thật. Ví dụ dùng AS/URL/token/identity **giả lập**, không chứa credential production.

## Mục tiêu sau bài học

1. Phân biệt `principal`, `attributes`, `authorities`, `credentials`, OAuth `scope` và business authorization.
2. Hiểu chính xác điểm chèn custom `OpaqueTokenIntrospector` vào đường xác minh opaque token.
3. Phân loại attribute **được AS xác minh**, **do RS suy ra từ dữ liệu đã xác minh**, **do nguồn nội bộ đáng tin trả về**, và **do client tự khai**.
4. Thực hiện decorator `delegate.introspect(token) → validate → enrich → project → new principal`.
5. Bảo vệ các trường `iss`, `sub`, `client_id`, `aud`, `exp`, `scope`, `cnf` khỏi overwrite trái phép.
6. Thêm các field như `app:tenant_id`, `app:account_tier`, `app:policy_version` với kiểu dữ liệu và lifecycle rõ ràng.
7. Đọc principal attribute từ controller, method/service policy mà không biến một claim thành authority vượt quyền.
8. Xử lý lỗi lookup, cache, revocation, identity mapping, multi-tenant, PII và observability theo fail-closed.
9. Viết unit/integration/MockMvc tests và kiểm soát nâng cấp Spring Security.

---

## 1. Vì sao cần thêm principal attribute?

Introspection response chỉ chứa **token metadata mà AS biết và được phép công bố**. Ứng dụng RS có thể cần thêm ngữ cảnh thuộc **domain riêng**.

Ví dụ Orders API nhận token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-subject-741",
  "client_id": "web-orders",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Orders muốn trả kết quả theo tenant, nhưng AS **không quản lý tenant membership nghiệp vụ**. Dữ liệu tin cậy có thể nằm trong **Tenant Directory** của Orders:

```text
(issuer=https://auth.example.test, sub=orders-subject-741)
    -> tenant_id = tenant-12
    -> account_tier = standard
    -> membership_revision = 91
```

Custom introspector có thể tạo principal mới:

```text
principal.name                   = orders-subject-741
principal.attributes["iss"]      = https://auth.example.test
principal.attributes["sub"]      = orders-subject-741
principal.attributes["aud"]      = [orders-api]
principal.attributes["scope"]    = orders:read
principal.attributes["exp"]      = ...
principal.attributes["app:tenant_id"]    = tenant-12
principal.attributes["app:account_tier"] = standard
principal.attributes["app:policy_version"] = 91

principal.authorities            = [SCOPE_orders:read]
```

**Sự khác nhau quan trọng:** `app:tenant_id` đến từ Directory có thẩm quyền, **không phải AS đã cấp một scope mới**. Quyết định truy cập một order vẫn phải kiểm subject/tenant/object theo policy.

### 1.1. Những nhu cầu thêm attribute thực tế

- Tenant identifier **đã xác minh** để tra cứu dữ liệu theo tenant.
- Identity type: `user` hoặc `workload` để chọn policy phù hợp.
- Internal account ID theo một mapping ổn định từ issuer/subject.
- Local policy revision để kiểm cache và audit.
- Feature eligibility **phi nhạy cảm** cho business logic, nếu nguồn đáng tin và có contract.
- Resource-scoped subject reference nhằm giảm liên kết PII đa dịch vụ.
- Organization membership summary có giới hạn, nếu thực sự cần tại RS.

### 1.2. Những gì không nên làm

- Chép `X-Tenant-ID` hoặc `X-Role` vào trusted principal mà không kiểm chứng.
- Thêm `role=ADMIN`/`SCOPE_orders:write` vì endpoint cần quyền đó.
- Đổi `sub` thành ID do request client gửi hoặc dùng email chưa kiểm chứng làm identity key.
- Đánh dấu token active chỉ vì Directory trả membership.
- Lưu raw access token hoặc RS introspection secret trong attributes.
- Gắn hồ sơ người dùng đầy đủ vào principal “để dùng dần”.
- Mặc định `tenant_id=public` hoặc `tier=premium` khi lookup trả lỗi, nếu giá trị ảnh hưởng authorization.

## 2. Đường đi của token và chỗ custom introspector tham gia

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| BF["BearerTokenAuthenticationFilter"]
    BF --> MANAGER["AuthenticationManager / ProviderManager"]
    MANAGER --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> CUSTOM["EnrichingOpaqueTokenIntrospector"]
    CUSTOM --> BASE["AS-backed OpaqueTokenIntrospector"]
    BASE -->|"POST /introspect"| AS["Trusted Authorization Server"]
    AS --> TS[("Token & Grant State")]
    TS --> AS
    AS -->|"active + token metadata"| BASE
    BASE --> VERIFIED["Verified OAuth2AuthenticatedPrincipal"]
    VERIFIED --> CHECK["Validate issuer, audience, expiry & profile"]
    CHECK -->|"Trusted issuer + subject"| DIR["Tenant Directory / policy source"]
    DIR --> ENRICH["Add app:* attributes, preserve identity"]
    ENRICH --> PRINCIPAL["New minimal OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> PROVIDER
    PROVIDER --> CTX["BearerTokenAuthentication / SecurityContext"]
    CTX --> AUTHZ["Scope + tenant + object authorization"]
```

Thứ tự an toàn là:

1. Filter nhận Bearer credential.
2. Manager/provider chọn cách xác minh opaque token.
3. **Delegate introspector** xác thực caller của RS với AS, gửi token, yêu cầu `active:true` và lấy principal.
4. Wrapper kiểm issuer/audience/expiry/binding profile cần thiết.
5. Wrapper xác định **identity key có thẩm quyền**.
6. Wrapper đọc đúng thuộc tính nghiệp vụ từ một **trusted service** với quyền truy cập tối thiểu.
7. Wrapper tạo **principal mới** chứa metadata cần thiết và attributes đã làm giàu, với authorities không vượt grants AS.
8. Spring tạo `Authentication` thành công, rồi authorization layer kiểm route/method/object.

**Không nên lookup Directory trước khi xác minh token active:** làm vậy có thể tiết lộ tồn tại identity, tăng tải và mở đường enumeration từ token rác.

## 3. Interface và các đối tượng phải phân biệt

Hợp đồng rút gọn:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

**Các khái niệm:**

| Đối tượng | Ý nghĩa | Rủi ro nếu nhầm |
| --- | --- | --- |
| `OpaqueTokenIntrospector` | Xác minh token và trả principal từ nguồn tin cậy | Biến lookup domain thành token verifier |
| `OAuth2AuthenticatedPrincipal` | Name, attributes và authorities sau khi xác minh | Coi attributes là public profile |
| `DefaultOAuth2AuthenticatedPrincipal` | Implementation giúp tạo principal mới | Tạo principal “active” trước khi delegate kiểm |
| `BearerTokenAuthentication` | `Authentication` đại diện bearer token đã xác thực | Serialize đầy đủ có thể lộ credential |
| `GrantedAuthority` | Quyền Spring Security dùng ở authorization | Tạo authority mới từ client-supplied field |
| `scope` | Quyền của OAuth access token do AS xác minh | Nhầm với local business role |
| `app:tenant_id` | Thuộc tính RS xác minh từ domain source | Dùng như quyền truy cập vô điều kiện |
| `AuthenticationManager` | Điều phối provider xác thực | Nhầm là OAuth Authorization Server |
| `AuthorizationManager` | Ra quyết định quyền tại route/method | Bỏ kiểm ownership/tenant ở service |

**Attributes không phải authorities.** Một attribute `app:account_tier="premium"` không tự là `SCOPE_payments:approve` và không có `ROLE_ADMIN`.

## 4. Nguồn gốc của attribute và cấp độ tin cậy

Trước khi thêm field, tạo bảng **provenance**.

| Nguồn | Ví dụ | Có thể đưa vào principal tin cậy? | Điều kiện |
| --- | --- | --- | --- |
| **AS introspection đã xác minh** | `iss`, `sub`, `client_id`, `aud`, `scope`, `exp` | Có, trong contract | Delegate và AS caller auth đúng, `active:true` |
| **Suy ra xác định từ metadata đã xác minh** | `app:identity_kind` dựa trên token profile | Có với policy rõ | Không suy loại grant từ giá trị mơ hồ |
| **Domain service có thẩm quyền** | `app:tenant_id` từ Tenant Directory | Có, sau xác minh liên kết | Query bằng issuer+subject, ACL, consistency, TTL |
| **Cache của nguồn tin cậy còn hạn** | Membership revision 91 | Có trong policy | Key/TTL/invalidations đúng trust context |
| **HTTP request public** | `X-Tenant-ID`, `X-Role`, query `role=admin` | **Không trực tiếp** | Chỉ là input để kiểm theo principal |
| **Proxy header chưa sanitize** | `X-Verified-User`, `X-Client-Cert` | Không | Chỉ tin gateway assertion đã xác minh qua kênh bảo vệ |
| **Cookie/browser local storage** | `preferredOrganization` | Không như security evidence | Có thể là selection, phải kiểm membership |
| **Profile lookup không có provenance** | Email từ service bên thứ ba | Không nên dùng để cấp quyền | Cần hợp đồng identity binding/verification |

### 4.1. “AS đã xác minh” không có nghĩa tất cả claims đều đủ quyền

AS trả `sub`, `scope`, `aud`; chỉ biết danh tính và token grants. RS cần domain source nếu muốn kiểm `order.owner_id` hoặc tenant membership. Không dùng `client_id` như human subject hoặc dùng `sub` làm organization ID mà không có contract.

### 4.2. Provenance nên hiện rõ qua key namespacing

```text
AS namespace (giữ semantics OAuth):
    iss, aud, sub, client_id, scope, exp, iat, cnf

RS application namespace:
    app:tenant_id
    app:identity_kind
    app:account_tier
    app:membership_revision
```

Key `app:*` là **quy ước nội bộ minh họa**, không phải key chuẩn của OAuth hay một namespace được Spring tự hiểu. Ưu điểm là tránh overwrite một claim mang semantics đã được AS quy định.

## 5. Metadata nền không được ghi đè tùy tiện

Các field nhạy cảm gồm:

- `active`: AS quyết định token state; wrapper không được tự sửa false thành true.
- `iss`: xác định issuer, không lấy từ user input.
- `aud`: giới hạn resource server nào được nhận token.
- `exp`/`nbf`: thời hạn token, không kéo dài để giữ cache.
- `sub`/`client_id`: identity binding; đổi bừa có thể gây account confusion.
- `scope`: AS-granted privileges; không thêm missing scope.
- `cnf`: binding token với certificate/public key; xóa sẽ gây sender-constraint downgrade.
- `jti`: token identifier, có thể nhạy cảm/correlatable; không tự đổi rồi tuyên bố revocation đã xử lý.

**Pattern sai:**

```java
Map<String, Object> attributes =
    new HashMap<>(verified.getAttributes());

attributes.put("scope", "orders:read orders:write"); // SAI!
attributes.put("sub", request.getHeader("X-User"));  // SAI!
attributes.put("exp", Instant.now().plusSeconds(3600)); // SAI!
```

**Pattern phù hợp:** lấy validated metadata, đưa local claims vào `app:*`, xây projection tối thiểu và chỉ tạo authorities được phép từ verified scopes.

### 5.1. Collision không chỉ là trùng tên

Một Java `Map.put("tenant_id", value)` trông vô hại nhưng có thể ghi đè `tenant_id` do AS trả, trong khi các dịch vụ khác hiểu nó có ý nghĩa khác. Dùng namespace riêng, hoặc **phát hiện collision và từ chối** nếu hệ thống có extension claims được chuẩn hóa.

### 5.2. Không thay principal.name thiếu lý do

`DefaultOAuth2AuthenticatedPrincipal` có `name` riêng với attributes. Nếu đổi `name` từ `sub` sang email hoặc display name, code downstream có thể dùng `Authentication.getName()` làm authorization key và dẫn tới **identity confusion**. Hãy giữ name ổn định theo contract; nếu cần display name, dùng field phi-bảo-mật riêng và tránh expose PII.

## 6. Thiết kế đúng use case trước khi viết code

Giả định **Orders API** sử dụng:

- Trusted AS issuer: `https://auth.example.test`.
- Required token audience: `orders-api`.
- Verified `sub`: subject ID có namespace theo issuer.
- Required `exp`: token chưa hết hạn.
- Scope `orders:read` hoặc `orders:write` do AS cấp.
- Local Directory cung cấp một **tenant membership hiện hành** và account tier; mô hình chính **mỗi subject có đúng một tenant active** để tránh việc chọn tenant mơ hồ.
- Custom introspector chỉ nhận token Bearer không có `cnf`; sender-constrained routes cần pipeline riêng.
- Business service tiếp tục kiểm đúng order owner/tenant.
- Directory unavailable ở route bắt buộc tenant → **không cấp quyền**, không giả định tenant mặc định.

### 6.1. Định nghĩa contract dữ liệu

| Field | Nguồn có thẩm quyền | Bắt buộc? | Quy tắc |
| --- | --- | --- | --- |
| `iss` | AS | Có trong ví dụ | Exact trusted issuer |
| `sub` | AS | Có cho user flow ví dụ | Nonblank, namespace theo issuer |
| `aud` | AS | Có | Phải chứa `orders-api` |
| `exp` | AS | Có | Instant hoặc integer Unix seconds, phải ở tương lai |
| `scope` | AS | Có cho routes cần scope | Parse chính xác, no elevation |
| `app:tenant_id` | Tenant Directory | Có trên Orders protected routes | Bằng chứng membership cho `(iss, sub)` |
| `app:account_tier` | Tenant Directory | Optional cho hiển thị; required nếu làm policy | Enum allowlist; no default premium |
| `app:membership_revision` | Directory | Có khi dùng cache/invalidation | Nonnegative version, không phải token state |
| `cnf` | AS profile metadata | Không có ở Bearer-only profile | Bound route dùng pipeline riêng |

RFC 7662 **chỉ yêu cầu `active` trong response**, các field còn lại optional theo chuẩn. Vì vậy các “bắt buộc” nêu trên là **hợp đồng riêng của Orders** chứ không phải một tuyên bố mọi AS phải trả đủ.

## 7. Mô hình xác minh rồi enrichment

Có thể hiểu custom introspector như **Decorator**:

```mermaid
flowchart TD
    A["introspect(raw token)"] --> DELEGATE["delegate.introspect(token)"]
    DELEGATE --> ASOK{"AS xác minh token active?"}
    ASOK -->|"Không / unavailable"| FAIL["Throw; no authenticated principal"]
    ASOK -->|"Có"| V["Check issuer, aud, exp, token profile"]
    V --> VALID{"Context hợp lệ?"}
    VALID -->|Không| DENY["Deny, no enrichment lookup"]
    VALID -->|Có| KEY["Form verified identity key: issuer + sub"]
    KEY --> D["Tenant Directory lookup"]
    D --> FOUND{"Membership valid + fresh?"}
    FOUND -->|Không| ERR["Deny / unavailable according to policy"]
    FOUND -->|Có| MAP["Map allowlisted app:* attributes"]
    MAP --> PRINC["Build minimal principal with original grants"]
    PRINC --> POLICY["Request and object authorization"]
```

**Ba điểm thiết kế:**

1. **Delegate trước, enrichment sau**: không làm profile lookup cho token giả/rác.
2. **Validation trước domain lookup**: token sai audience/issuer không được truy vấn Directory.
3. **Enrichment chưa phải grant**: metadata tenant giúp business authorization xác định scope đối tượng, không tự sinh `ROLE_ADMIN` hay OAuth scope.

## 8. Cấu hình Spring Boot resource server cơ bản

### 8.1. Dependencies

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

Các dependency phải khớp phiên bản Spring Boot/Spring Security mà ứng dụng chạy. Ví dụ dưới đây thuộc **Servlet**, không phải WebFlux Reactive.

### 8.2. Properties kết nối AS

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

`client-id`/`client-secret` ở đây là credentials của **RS introspection caller** để xác thực với AS, không phải bearer token của người gọi API. Phải inject secret từ runtime/secret manager; không commit secret thật, không tắt TLS validation.

### 8.3. SecurityFilterChain và scope

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/orders/**")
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

**Chú ý:** matcher `/api/orders/**` không bảo vệ mọi route khác; hệ thống cần các filter chains riêng và default-deny appropriate. CSRF cần được đánh giá theo **cơ chế browser cookie/session hay bearer-only**; không tùy tiện tắt CSRF cho mọi ứng dụng.

**Thêm principal attribute không thay route authorization**. Token active với attribute tenant đúng nhưng thiếu `orders:write` vẫn bị từ chối POST theo `hasAuthority`.

## 9. Type-safe contract của Directory

Thay vì truyền cả `HttpServletRequest` vào Directory, hãy tra cứu theo **identity đã xác minh từ AS**.

```java
public record VerifiedSubject(String issuer, String subject) {}

public record MembershipSnapshot(
    String tenantId,
    AccountTier tier,
    long revision) {}

public enum AccountTier {
    STANDARD, PREMIUM
}

public interface TenantDirectory {
    // Có thể trả null khi membership không tồn tại;
    // lỗi transport phải ném exception riêng, KHÔNG giả null.
    MembershipSnapshot findActiveMembership(VerifiedSubject subject);
}
```

**Ví dụ thiết kế API:** đây là các type ứng dụng tự định nghĩa. Với production, nên dùng `Optional<MembershipSnapshot>` hoặc result type phân biệt **NOT_FOUND** và **UNAVAILABLE** thay vì một `null` mơ hồ.

### 9.1. Tại sao identity key gồm issuer?

`sub="123"` của issuer A có thể khác hoàn toàn `sub="123"` của issuer B. Khóa Directory phải dùng `(trusted_issuer, sub)` hoặc scoped identity theo registry, không chỉ số ID ngắn.

### 9.2. Không dùng email làm authorization key

Email có thể đổi, dùng lại, chưa xác minh hoặc xuất hiện ở nhiều issuer. Nếu Directory map từ email thay vì stable subject, cần chứng minh identity binding và tránh account takeover. User-visible email có thể là display profile nhưng không nên là default unique security key.

### 9.3. Mô hình multi-tenant phức tạp hơn

Nếu user thuộc nhiều tenants, introspector `introspect(String token)` **không có request context** để chọn tenant đích. Không lấy “tenant đầu tiên” rồi coi đó là tất cả. Có thể project **bounded list of memberships** có nguồn và revision rõ, rồi ở request authorization kiểm tenant được chọn có trong membership; hoặc làm domain lookup theo request ở layer authorization. Bài minh họa **single-active-tenant** để giữ code có thể kiểm chứng.

## 10. Java: custom introspector thêm attribute theo allowlist

Lớp sau thể hiện đầy đủ các bước **xác minh → thêm thuộc tính → xây principal**. Nó **không sửa AS response**, không tự xác minh AS thay delegate, không tạo authorities mới từ Directory.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class EnrichingOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final TenantDirectory directory;
    private final Clock clock;

    private final String trustedIssuer;
    private final String expectedAudience;

    private static final Set<String> RESOURCE_SCOPES =
        Set.of("orders:read", "orders:write");

    public EnrichingOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            TenantDirectory directory,
            Clock clock,
            String trustedIssuer,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.directory = Objects.requireNonNull(directory);
        this.clock = Objects.requireNonNull(clock);
        this.trustedIssuer = Objects.requireNonNull(trustedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Việc xác minh active, TLS và caller authentication
        // thuộc AS-backed delegate. Failures phải propagate.
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("Principal unavailable");
        }

        String issuer = requiredString(
            verified.getAttribute("iss"), "iss");
        if (!trustedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Issuer not accepted");
        }

        String subject = requiredString(
            verified.getAttribute("sub"), "sub");

        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Audience not accepted");
        }

        Instant expiry = parseExpiry(
            verified.getAttribute("exp"));

        if (expiry == null || !clock.instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException(
                "Token expired or exp unavailable");
        }

        // Profile này chỉ nhận Bearer thuần.
        // Bound token cần route/proof verifier riêng.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof verification");
        }

        Set<String> verifiedScopes =
            parseScopes(verified.getAttribute("scope"));

        // Query bằng identity đã kiểm chứng, KHÔNG bằng request header.
        MembershipSnapshot membership =
            directory.findActiveMembership(
                new VerifiedSubject(issuer, subject));

        if (membership == null
                || membership.tenantId() == null
                || membership.tenantId().isBlank()
                || membership.tier() == null
                || membership.revision() < 0) {
            throw new BadOpaqueTokenException(
                "Required membership unavailable");
        }

        // Với policy single-active-tenant được công bố.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", issuer);
        attributes.put("sub", subject);
        attributes.put("aud", List.of(expectedAudience));
        attributes.put("exp", expiry);

        // Chỉ giữ scope đã cấp và phù hợp resource.
        Set<String> allowedScopes = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : RESOURCE_SCOPES) {
            if (verifiedScopes.contains(scope)) {
                allowedScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        attributes.put("scope", String.join(" ", allowedScopes));

        // app:* là namespace RIÊNG của Resource Server.
        attributes.put("app:tenant_id", membership.tenantId());
        attributes.put("app:account_tier", membership.tier().name());
        attributes.put(
            "app:membership_revision", membership.revision());
        attributes.put("app:identity_kind", "user");

        // Giữ name ổn định theo trusted subject.
        // Không copy email/username hoặc full Directory record.
        return new DefaultOAuth2AuthenticatedPrincipal(
            subject, attributes, authorities);
    }

    static String requiredString(Object raw, String field) {
        if (!(raw instanceof String s) || s.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required token field invalid: " + field);
        }
        return s;
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String s) {
            return expected.equals(s);
        }
        if (raw instanceof Collection<?> items) {
            return items.stream().anyMatch(
                item -> item instanceof String s
                    && expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        // Một số Spring adapters normalize exp thành Instant.
        if (raw instanceof Instant time) {
            return time;
        }
        // RFC 7662 exp dạng NumericDate: Unix SECONDS.
        if (raw instanceof Integer s) {
            return Instant.ofEpochSecond(s.longValue());
        }
        if (raw instanceof Long s) {
            return Instant.ofEpochSecond(s);
        }
        return null;
    }

    static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> parsed = new LinkedHashSet<>();
        if (raw instanceof String text) {
            if (text.isBlank()) {
                return Set.of();
            }
            for (String part : text.trim().split(" +")) {
                validateScope(part);
                parsed.add(part);
            }
            return parsed;
        }
        // Hỗ trợ AS-backed adapters normalize scope thành collection.
        if (raw instanceof Collection<?> values) {
            for (Object value : values) {
                if (!(value instanceof String s)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope metadata");
                }
                validateScope(s);
                parsed.add(s);
            }
            return parsed;
        }
        throw new BadOpaqueTokenException(
            "Unsupported scope representation");
    }

    private static void validateScope(String scope) {
        // Naming convention hẹp của Orders, KHÔNG phải toàn bộ RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException("Invalid scope syntax");
        }
    }
}
```

### 10.1. Những giả định kỹ thuật cần hiểu trước khi copy

- **AS-backed delegate bắt buộc:** nếu delegate tự chế trả principal không kiểm `active` thì wrapper không làm nó an toàn. Cần test transport/caller authentication và RFC 7662.
- `iss`/`sub`/`aud`/`exp` **bắt buộc theo contract Orders**, dù nhiều field optional trong RFC 7662. Với AS khác, phải định nghĩa tương đương.
- Code chỉ nhận **Bearer-only profile** và chủ động từ chối khi có `cnf`; nếu app dùng mTLS/DPoP, cần pipeline binding riêng.
- `scope` có thể được Spring implementation normalize từ string sang list; code hỗ trợ cả hai dưới contract được kiểm. Regex tên scope hẹp hơn syntax OAuth hợp lệ tổng quát: phải chỉnh theo profile AS mà không cấp quyền trái policy.
- `RESOURCE_SCOPES` là allowlist, **không cấp scope mới**. Không copy `verified.getAuthorities()` toàn bộ vì có thể có roles/scopes ngoài RS policy.
- `app:tenant_id` đến từ Directory, không phải caller input; **mỗi subject có đúng một tenant active** là giả định của ví dụ.
- `MembershipSnapshot` có thể chứa nhiều field; chỉ project ba giá trị thực sự cần. Nếu tier ảnh hưởng quyền, phải kiểm chính sách eligibility riêng; tier không tự tạo `SCOPE_orders:write`.
- Đoạn code không giới hạn length input, body size hay Directory response; production cần bounds tại HTTP/adapter, timeouts, permission checks và caching.
- Nếu `Instant.ofEpochSecond` nhận số vượt domain, xử lý lỗi parser như **verification failure**, không catch rồi cấp quyền.
- Để ngăn time-of-check/time-of-use, business service vẫn phải đánh giá membership/tenant policy nhất quán ở thời điểm thực hiện thao tác nhạy cảm.

### 10.2. Vì sao dùng principal mới thay vì sửa map cũ?

Một `OAuth2AuthenticatedPrincipal` có thể giữ map không cho sửa. Kể cả map có thể mutable, sửa trực tiếp có thể gây **shared-state contamination**, nhất là khi delegate/cache tái sử dụng principal. `LinkedHashMap` mới và `DefaultOAuth2AuthenticatedPrincipal` giúp thiết lập **projection độc lập** với dữ liệu nguồn.

### 10.3. Vì sao không sao chép nguyên authorities cũ?

Nếu delegate của hệ thống trả `ROLE_ADMIN` hoặc `SCOPE_payroll:admin`, Orders không nên tự giữ chúng. Đoạn code xây lại authorities từ verified scope **giao với allowlist Orders**. Mapper có thể giảm quyền, không được nâng quyền.

## 11. Đăng ký custom introspector vào Spring Security

Để dùng custom principal, cần **đúng bean và đúng SecurityFilterChain**. Có hai đường: mặc định Spring Boot tự dựng AS-backed introspector từ properties hoặc ứng dụng **tự tạo AS-backed delegate** rồi bọc bằng `EnrichingOrdersIntrospector`.

### 11.1. Xây delegate rõ ràng

Ví dụ cho **các phiên bản Spring Security 6.x còn hỗ trợ constructor này**:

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
            String endpoint,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            TenantDirectory directory) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                endpoint, clientId, clientSecret);

        return new EnrichingOrdersIntrospector(
            delegate, directory, Clock.systemUTC(),
            "https://auth.example.test", "orders-api");
    }
}
```

**Lưu ý phiên bản:** class/constructor `NimbusOpaqueTokenIntrospector` có thể bị deprecated hoặc thay bằng implementation/builder khác trong các phiên bản Spring Security. Luôn chọn AS-backed implementation theo Javadoc/dependency thực tế. Ví dụ nhằm minh họa **trusted delegate → decorator**, không cam kết code chạy nguyên xi trên mọi version.

### 11.2. Buộc filter chain dùng đúng bean

```java
@Bean
SecurityFilterChain ordersChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
}
```

Đây là method trong configuration đã có imports/bean wiring; cần chain riêng hoặc default-deny cho routes ngoài `/api/orders/**`. Test HTTP Bearer thật mới chứng minh đúng filter đã dùng custom bean.

### 11.3. Circular dependency và auto-configuration

Khi khai báo bean `OpaqueTokenIntrospector` custom, một số auto-configuration Spring Boot có thể không còn tạo default delegate. Không tạo wrapper có constructor inject một bean **cùng type chưa phân biệt delegate** rồi nghĩ chắc chắn Boot vẫn auto-create. Dễ xảy ra circular dependency hoặc filter chain dùng sai bean. Hãy tạo delegate tường minh/qualifier và test startup + integration.

### 11.4. Introspector singleton phải thread-safe

Nhiều request có thể gọi chung một introspector. Không lưu `currentTenant`, `lastSubject`, raw token hay request context trong instance fields; dùng local variables và immutable principal snapshots. Không dùng một mutable Map dùng chung cho mọi requests.

## 12. Đọc principal attribute tại controller và service

Một principal do custom introspector trả về có thể được Spring đặt trong `SecurityContext` sau khi xác thực bearer token.

### 12.1. @AuthenticationPrincipal

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TenantDemoController {
    @GetMapping("/api/orders/internal-tenant")
    String demoTenant(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        if (principal == null) {
            throw new IllegalStateException("Authentication required");
        }
        return principal.getAttribute("app:tenant_id");
    }
}
```

**Đây là demo nội bộ.** Không tự trả tenant ID hoặc full attributes qua API production khi chưa có quyền công bố; `getAttribute` có thể null nếu profile khác và controller nên xử lý bằng contract.

### 12.2. @PreAuthorize dùng authority và domain policy

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {
    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAccessPolicy.canRead(authentication, #orderId)")
    public OrderDto getOrder(String orderId) {
        return loadAuthorizedOrder(orderId);
    }
}
```

Cần `@EnableMethodSecurity`. `orderAccessPolicy` là bean của ứng dụng, trong đó policy dùng `app:tenant_id` từ **principal đã xác minh** và kiểm ownership của từng order. `OrderDto`/`loadAuthorizedOrder` cần code riêng. Với self-invocation qua Spring proxy, method security có thể không chạy như người viết mong muốn; cần integration tests cho các đường gọi thật.

### 12.3. Không chỉ so một tenant string

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public boolean canRead(
        Authentication auth, String orderId) {
    if (auth == null || !auth.isAuthenticated()) return false;

    if (!(auth.getPrincipal()
            instanceof OAuth2AuthenticatedPrincipal principal)) {
        return false;
    }

    Object tenant = principal.getAttribute("app:tenant_id");
    if (!(tenant instanceof String verifiedTenant)
            || verifiedTenant.isBlank()) {
        return false;
    }

    // Query subject + tenant đã được xác minh từ Directory.
    return ordersRepository.existsAccessibleTo(
        orderId, verifiedTenant, principal.getName());
}
```

Đây là **trích đoạn policy**, chưa phải class có đủ collaborators/imports. Với thao tác ghi, ràng buộc ownership/tenant vào transaction/UPDATE conditions để tránh **time-of-check/time-of-use (TOCTOU)**.

## 13. Attribute không tự trở thành authority

`app:account_tier=PREMIUM` là **dữ liệu**, không tự là quyền:

```text
Token được AS cấp:
  scope = "orders:read"

Directory xác minh:
  app:tenant_id = "tenant-12"
  app:account_tier = "PREMIUM"

Authorities hợp lệ từ scope:
  SCOPE_orders:read

KHÔNG tự thêm:
  SCOPE_orders:write
  ROLE_ADMIN
  PAYMENTS_APPROVE
```

Nếu business muốn cho premium users vào feature riêng, có thể kiểm **đồng thời** scope, tier, tenant và resource. Với tier ảnh hưởng giao dịch nhạy cảm, phải tính freshness của membership, không tin cached tier cũ vô hạn.

### 13.1. Khi nào có thể tạo GrantedAuthority từ local source?

Chỉ khi local source là **nguồn có thẩm quyền** cấp permission liên quan, mapping có policy rõ và không vượt scope/audience của token. Một cách an toàn là lấy **giao**:

```text
effective_capability =
    verified_token_grants
    INTERSECT
    resource_policy
    INTERSECT
    local_entitlement_policy

NOT:
    token_grants UNION client_header_role UNION default_admin
```

Local business roles có thể cần `AuthorizationManager`/ABAC riêng chứ không nên ép thành OAuth `SCOPE_*`, đặc biệt khi scope của AS không biểu diễn quyền đó.

### 13.2. Attribute optional cho hiển thị

Một field như màu giao diện hoặc display tier có thể bị bỏ khi Directory unavailable **chỉ khi không tham gia authorization**. Không có default `premium` hoặc `active_member=true` khi field ảnh hưởng quyền. Tách presentation lookup khỏi security-enrichment path nếu có thể.

## 14. Type contract, namespace và ngăn collision

Spring không tự ép schema cho custom principal attributes. Cần công bố **tên, kiểu, provenance, thời hạn và phạm vi dùng**:

| Field | Java type | Nguồn | Security meaning |
| --- | --- | --- | --- |
| `iss` | String | AS | Trusted issuer identity |
| `sub` | String | AS | User identity key |
| `client_id` | String | AS | OAuth client identity |
| `aud` | String/Collection | AS/adapter | Resource restriction |
| `scope` | String/Collection | AS/adapter | Token grants |
| `exp` | Instant/Unix seconds | AS/adapter | Token lifetime |
| `cnf` | Map theo profile | AS | Sender binding evidence |
| `app:tenant_id` | String | Directory | Tenant membership evidence |
| `app:account_tier` | Validated enum String | Directory | Business entitlement data |
| `app:membership_revision` | Long | Directory | Consistency/cache invalidation |
| `app:identity_kind` | Enum String | Verified token profile | Select user/workload policy |

`app:*` là **quy ước ứng dụng**, không phải chuẩn Spring/OAuth.

**Type confusion:** không dùng `String.valueOf(value)` để chấp nhận mọi object thành tenant ID. Validate type/length/format và từ chối khi metadata security-critical sai kiểu. Không đưa mutable Directory collection nguyên bản vào principal; tạo defensive snapshot.

**Collision:** tránh `attributes.putAll(verified.getAttributes()); attributes.putAll(directoryRecord);` khi các key có thể trùng. Chỉ project **allowlisted fields**, hoặc reject collision. Không ghi đè `iss/sub/scope/aud/exp/cnf`.

## 15. User principal và Client Credentials khác nhau

### 15.1. User flow

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-scoped-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
```

Directory lookup dùng `(iss, sub)`; `client_id` là ID của OAuth client ứng dụng, **không phải user ID**.

### 15.2. Workload flow

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-batch-worker",
  "aud": ["orders-api"],
  "scope": "orders:sync"
}
```

Không bịa `sub=guest` rồi đưa vào Tenant Directory user. Dùng **Workload Registry** theo `(issuer, client_id)` và profile riêng. Nếu AS có `sub` cho machine token, không chỉ dựa vào presence/absence của field để phân loại: dùng token profile/grant type contract được AS xác minh.

### 15.3. Ngăn identity collision

`sub="42"` của issuer A và issuer B có thể thuộc hai người khác nhau. Directory key và principal identity context phải bao gồm trusted issuer hoặc một canonical scoped identity, không chỉ ID string. Với workload, registry key phải giữ issuer/caller namespace.

## 16. Multi-tenant: một user nhiều memberships

Mẫu code phần 10 giả định **một subject có đúng một active tenant**. Trong hệ thống thật, một user có thể thuộc tenant A và B với roles khác nhau.

Không chọn “tenant đầu tiên” từ Directory rồi dùng cho mọi request. Hai kiến trúc hợp lý:

1. Principal chứa **bounded trusted membership summary + revision**, còn request-level authorization kiểm tenant đích và role theo membership, đồng thời đảm bảo freshness.
2. Principal chỉ chứa trusted identity key, authorization layer **lookup membership theo tenant của resource** tại request/action boundary.

`OpaqueTokenIntrospector.introspect(String)` không nhận `HttpServletRequest`, vì thế không nên lấy `X-Tenant-ID` qua thread-local/request context để chọn tenant trong một shared singleton introspector.

Đừng nhầm tenant đích trong URL/header với quyền truy cập; phải kiểm membership/delegation có thẩm quyền. Membership list cũng là dữ liệu nhạy cảm, không expose qua API/metrics vô tình.

## 17. ABAC và thời điểm xác minh attribute

Attribute-Based Access Control có thể kết hợp principal, action, resource và environment:

```text
allow read report if:
  token active and aud=reports-api
  AND SCOPE_reports:read
  AND app:account_tier=PREMIUM from trusted source
  AND report.tenant_id is permitted for actor
  AND report.classification <= allowed_data_class
  AND membership freshness meets policy
```

Phân biệt:

- **Stable token-scoped facts:** có thể đặt ở introspector.
- **Membership thay đổi nhanh:** cần cache rất ngắn/invalidation hoặc lookup ở authorization layer.
- **Object ownership:** phải kiểm service/database.
- **Request-specific proof:** kiểm ở request filter/authorization, không phải chỉ trong `introspect(String)`.
- **Quotas/balance:** thường cần atomic transactional authorization.
- **Background job chạy trễ:** kiểm lại quyền vào thời điểm thực thi, không dùng snapshot principal nhiều giờ trước.

Nếu tỷ lệ thay đổi cao, enrichment ở introspector có thể là **sai abstraction** dù code rất dễ viết.

## 18. Khi Directory lookup thất bại

Không gộp “không có membership” với “Directory không trả lời”. Hai tình huống có semantics khác nhau.

| Directory outcome | Ý nghĩa | Cách xử lý attribute security-critical |
| --- | --- | --- |
| `FOUND` | Membership active và dữ liệu hợp lệ | Tiếp tục |
| `NOT_FOUND` | Subject không có membership theo contract | Deny route/tenant access |
| `SUSPENDED` | Membership bị đình chỉ | Deny |
| `UNAVAILABLE` | Timeout/5xx/network error | **Không cấp quyền**; lỗi tạm thời |
| `MALFORMED` | Snapshot sai kiểu/schema | Deny và alert |
| `STALE` | Snapshot quá freshness limit | Refresh hoặc deny |
| `CONFLICT` | Nhiều memberships trong single-tenant profile | Deny, sửa model |
| `OPTIONAL_MISSING` | Field chỉ phục vụ hiển thị vắng mặt | Có thể bỏ field nếu không ảnh hưởng authorization |

Sai:

```java
try {
    return directory.findActiveMembership(key);
} catch (Exception error) {
    return new MembershipSnapshot(
        "public", AccountTier.PREMIUM, 0);
}
```

Đây có thể là **privilege escalation**.

### 18.1. Exception taxonomy ở HTTP boundary

- AS báo `active:false` → thường `401 invalid_token`.
- Token active, subject không có tenant membership → thường authorization `403` nếu policy được tách sau authentication.
- Nếu membership là bắt buộc để tạo principal, custom introspector có thể reject ở authentication stage, nhưng cần reason riêng để không nhầm `active:false` với “không có quyền business”.
- Directory timeout/AS outage → **không có đủ evidence**; có thể trả `503` bằng exception handler riêng nếu contract yêu cầu, **không mặc định Spring tự map như vậy**.
- Không catch toàn bộ HTTP 429/503 và cache như `active:false`.

## 19. Cache token validity khác cache Directory membership

Hai nguồn sự thật độc lập:

1. **Authorization Server:** token active/expiry/revocation/scope/audience/binding.
2. **Directory:** membership, tenant, tier, suspension, revision.

Nếu cache principal đã enrich, TTL tổng hợp không được vượt **bất kỳ** nguồn có giới hạn:

\[
TTL_{\mathrm{enriched}} \leq
\min(TTL_{\mathrm{tokenEvidence}},TTL_{\mathrm{membership}}, exp-now-margin)
\]

Ví dụ:

```text
Token remaining lifetime: 80s
Introspection positive cache TTL: 15s
Membership cache TTL: 5s
Clock safety margin: 1s
Effective enriched-principal TTL: <= 5s
```

### 19.1. Cache key và namespace

```text
token_cache_key =
    trusted_issuer_id + ":" + rs_identity + ":" +
    expected_audience + ":" + principal_profile + ":" +
    policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))

membership_cache_key =
    trusted_issuer_id + ":" + verified_subject + ":" +
    membership_policy_version
```

Không dùng raw access token làm Redis key/log/metric label. HMAC secret có purpose và rotation plan riêng. Đừng cache principal của Orders để dùng lại ở Billing, hoặc của issuer khác có subject trùng.

### 19.2. Đừng cache lỗi hạ tầng thành quyết định nghiệp vụ

- `active:false` đã được AS xác minh có thể negative-cache ngắn, bounded.
- Directory `NOT_FOUND` có TTL/policy riêng, không mặc nhiên như token inactive.
- AS/Directory 429, 503, timeout, TLS failure **không** được cache như negative security verdict.
- Nếu policy version hoặc Directory revision đổi, invalidate hoặc version cache.
- Positive cache không vượt expiry/revocation SLA/suspension propagation.
- Khi cache backend outage, không tự cấp quyền hoặc dùng stale active ngoài hạn.

## 20. Token revocation khác membership suspension

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DIR as Tenant Directory
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true, sub, scope, aud, exp
    RS->>DIR: Lookup issuer + sub
    DIR-->>RS: tenant-12 active, revision 91
    Note over RS: Cache enriched evidence đúng TTL
    DIR->>DIR: Suspend tenant membership, revision 92
    C->>RS: Gửi lại T
    Note over RS: Revision 91 có thể còn trong TTL
    RS->>DIR: Refresh khi TTL hết/invalidation
    DIR-->>RS: suspended, revision 92
    RS-->>C: Deny tenant operation
    Note over AS: Token có thể vẫn active nếu chưa revoke
```

AS revoke token và Directory đình chỉ membership là **hai thay đổi độc lập**. RS phải đo độ trễ enforcement của cả hai. Giảm token cache TTL không tự giải quyết Directory replica lag; giảm membership TTL không giải quyết AS replica stale.

Token `exp` và `membership_valid_until` có semantics khác nhau: không lấy thời hạn của membership làm thời hạn token. Với thao tác high-risk kéo dài, nên reauthorize ở transaction/actual execution boundary.

## 21. Sender-constrained tokens và giới hạn của principal enrichment

`OpaqueTokenIntrospector.introspect(String token)` chỉ nhận **chuỗi token**; nó không trực tiếp nhận `HttpServletRequest`, DPoP proof hoặc verified TLS client certificate.

AS có thể trả metadata binding:

**mTLS-bound access token (RFC 8705):**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"}
}
```

**DPoP-bound access token (RFC 9449):**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

### 21.1. Chỉ thêm tenant attribute không xác minh được người cầm token

- Introspection chứng minh AS xác nhận trạng thái token và `cnf`.
- mTLS proof đòi verified client certificate **của request hiện tại** khớp `cnf.x5t#S256`.
- DPoP proof đòi kiểm signature/JWK, `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay, `ath` và nonce khi cần.
- Business object authorization đòi scope + principal + tenant/owner policy.

Một field `app:sender_verified=true` do introspector tự đặt mà **không biết current request proof** là bằng chứng giả. Trên route yêu cầu token bound, không được cắt `cnf` khi project principal, cũng không được chấp nhận token như Bearer thuần nếu thiếu proof.

### 21.2. Nếu TLS kết thúc tại gateway

Gateway/mesh phải xác minh TLS peer certificate và truyền identity/proof qua **kênh bảo vệ có xác thực**, sanitize mọi header `X-Client-Cert` do public client có thể giả. Đừng đọc header từ client rồi đặt `app:mtls_valid=true`.

### 21.3. Phân biệt hai phiên mTLS

| Kênh | Client chứng minh identity | Ý nghĩa |
| --- | --- | --- |
| **RS → AS** introspection | RS dùng mTLS/client secret/private-key assertion | AS biết ai được phép hỏi token |
| **OAuth client → RS** protected API | Client chứng minh possession của access token bound | RS xác minh người trình bày đúng sender |

Dùng mTLS để xác thực **RS introspection caller** không tự khiến access token trở thành mTLS-bound tại API.

## 22. TLS, transport và chống token exfiltration

Opaque token là **credential bí mật**. Nó không an toàn để log chỉ vì RS không tự decode được.

AS-backed delegate phải:

1. Gọi HTTPS introspection endpoint **từ trusted config**.
2. Kiểm TLS peer certificate, hostname, trust chain và không trust-all.
3. Xác thực RS caller theo AS contract.
4. Gửi token trong POST `application/x-www-form-urlencoded`, không đưa vào URL query.
5. Hạn chế redirect; không gửi token/RS credential sang host ngoài allowlist.
6. Validate response JSON `active` và các field cần thiết; giới hạn body size/schema.
7. Có connect/read timeout, concurrency cap, bounded retry/backoff/circuit breaker.
8. Không log Authorization Basic, bearer token, full introspection body hoặc Directory credentials.

**SSRF anti-pattern:**

```java
String endpoint = request.getHeader("X-Issuer") + "/introspect";
sendTokenAndClientSecret(endpoint, token); // SAI
```

Attacker có thể khiến RS tiết lộ cả raw token và client secret. Issuer/AS endpoint phải chọn theo registry/route **do server kiểm soát**, không theo header token chưa xác minh. Với nhiều issuer, thường cần filter chains riêng hoặc resolver có trusted mapping.

## 23. Data minimization: thêm attribute nhưng phải giữ lượng dữ liệu tối thiểu

Một AS introspection response có thể bao gồm `username`, email, `sub`, `client_id`, `jti`, scope và thông tin profile bổ sung. Directory cũng có thể lưu số điện thoại, địa chỉ, tổ chức, trạng thái tài chính.

**Sai:** vì đã gọi Directory, thêm cả record vào principal:

```java
attributes.putAll(directoryRecord.toMap()); // SAI: không whitelist.
```

**Đúng:** đưa **những trường có lý do sử dụng rõ** như `app:tenant_id`, `app:membership_revision`, và tier nếu cần. Không lưu full record, raw token, email hay secret chỉ để debug.

### 23.1. Một field là PII dù trông chỉ là ID

`sub`, `app:tenant_id`, `jti` hoặc token fingerprint có thể cho phép **correlation** giữa services và requests. Cần hạn chế logs, metrics, retention và người được quyền xem. Nếu UI cần profile, dùng API riêng theo consent/access policy.

### 23.2. Data minimization tại AS và Directory

Project tại RS chỉ làm giảm dữ liệu trong SecurityContext; nó **không làm AS/Directory ngừng truyền dữ liệu thừa trên mạng**. Thiết kế AS introspection response per-caller allowlist và Directory minimal projection.

### 23.3. Auditing provenance

Có thể ghi field **name/provenance/version** như “`app:tenant_id` sourced_from TenantDirectory policy v4”, nhưng không cần ghi tenant ID thực vào metrics. Nếu audit nghiệp vụ bắt buộc biết actor/tenant, dùng audit store có RBAC/retention phù hợp; không serialize full principal vào exception.

## 24. Observability không lộ dữ liệu nhạy cảm

Các metrics/telemetry có ích:

- `oauth_introspection_requests_total` theo safe outcomes.
- `oauth_introspection_duration_seconds` theo trusted AS alias.
- `principal_enrichment_lookup_duration_seconds` theo Directory alias.
- `principal_enrichment_result_total` theo `found`, `missing`, `suspended`, `unavailable`, `invalid_schema`.
- `principal_enrichment_cache_hit_ratio` và eviction.
- `authorization_denied_total` theo reason `missing_scope`, `tenant_mismatch`, `membership_suspended`.
- `token_revocation_enforcement_lag_seconds` và `membership_suspension_enforcement_lag_seconds`.
- `principal_attribute_contract_violations_total` theo field category (không value).
- `introspection_inflight`/`directory_inflight` và dependency error rate.

Structured log ví dụ:

```json
{
  "event": "principal_enrichment_failed",
  "service": "orders-api",
  "route_group": "orders-read",
  "reason": "directory_unavailable",
  "request_id": "req-593",
  "policy_version": "v4"
}
```

**Không dùng** `sub`, raw token, `jti`, DPoP `jti`, email, tenant ID, HMAC token fingerprint làm Prometheus labels; vừa có nguy cơ liên kết danh tính vừa làm cardinality tăng. Tránh log nguyên `Authentication` hoặc `principal.getAttributes()`.

## 25. Unit test introspector bằng JUnit 5: kiểm đúng dữ liệu được thêm

Lợi thế của decorator: có thể stub delegate và Directory để test **không cần AS thật**. Tuy nhiên unit test **chưa chứng minh** RFC 7662 HTTP client hoạt động.

### 25.1. Fixture có clock cố định

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class EnrichingOrdersIntrospectorTest {

    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static final Clock FIXED_CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal activePrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-741",
            Map.of(
                "iss", "https://auth.example.test",
                "sub", "orders-subject-741",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "exp", NOW.plusSeconds(300),
                "email", "should-not-be-copied@example.test"
            ),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
        );
    }

    static EnrichingOrdersIntrospector wrapper(
            OpaqueTokenIntrospector delegate,
            TenantDirectory directory) {

        return new EnrichingOrdersIntrospector(
            delegate, directory, FIXED_CLOCK,
            "https://auth.example.test", "orders-api");
    }

    static TenantDirectory validDirectory() {
        return key -> {
            assertEquals(
                new VerifiedSubject(
                    "https://auth.example.test", "orders-subject-741"),
                key);
            return new MembershipSnapshot(
                "tenant-12", AccountTier.STANDARD, 91L);
        };
    }

    @Test
    void addsTenantAndTierWithoutPrivilegeElevation() {
        var introspector = wrapper(
            token -> activePrincipal(), validDirectory());

        var result = introspector.introspect("synthetic-active");

        assertEquals("orders-subject-741", result.getName());
        assertEquals("tenant-12",
            result.getAttribute("app:tenant_id"));
        assertEquals("STANDARD",
            result.getAttribute("app:account_tier"));
        assertEquals(91L,
            result.getAttribute("app:membership_revision"));

        Set<String> authorities = result.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), authorities);
        assertFalse(result.getAttributes().containsKey("email"));
    }

    @Test
    void rejectsMissingMembership() {
        TenantDirectory absent = key -> null;
        assertThrows(BadOpaqueTokenException.class, () ->
            wrapper(token -> activePrincipal(), absent)
                .introspect("synthetic-active"));
    }

    @Test
    void propagatesDirectoryOutageWithoutFakePrincipal() {
        IllegalStateException outage =
            new IllegalStateException("synthetic directory outage");

        TenantDirectory unavailable = key -> {
            throw outage;
        };

        IllegalStateException observed = assertThrows(
            IllegalStateException.class,
            () -> wrapper(token -> activePrincipal(), unavailable)
                .introspect("synthetic-active"));

        assertSame(outage, observed);
    }

    @Test
    void rejectsWrongAudienceBeforeDirectoryLookup() {
        var wrong = new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-741",
            Map.of(
                "iss", "https://auth.example.test",
                "sub", "orders-subject-741",
                "aud", List.of("billing-api"),
                "scope", "orders:read",
                "exp", NOW.plusSeconds(300)),
            List.of()
        );

        TenantDirectory mustNeverBeCalled = key -> {
            fail("Directory must not be queried for wrong audience");
            return null;
        };

        assertThrows(BadOpaqueTokenException.class, () ->
            wrapper(token -> wrong, mustNeverBeCalled)
                .introspect("synthetic-active"));
    }
}
```

Code dùng `TenantDirectory`, `VerifiedSubject` và `MembershipSnapshot` của phần trước. Vì `VerifiedSubject` là record, `equals` trong fixture so sánh cả issuer và subject. `Clock.fixed` giúp test expiry deterministic.

### 25.2. Những assertions quan trọng ngoài happy path

- `app:tenant_id` đúng Directory, không phải HTTP header.
- `app:account_tier` có type/enum hợp lệ, không default premium.
- `app:membership_revision` đúng snapshot, không âm.
- `sub`/principal name không bị thay bằng email/display name.
- Không copy `ROLE_ADMIN` từ delegate.
- Scope ngoài Orders không tạo authority ngoài RS.
- Directory **không được gọi** khi issuer/audience/exp validation thất bại.
- Nếu delegate ném inactive/error, wrapper propagate và không gọi Directory.
- Nếu Directory unavailable, không trả cached/fake membership quá policy.
- Local attributes không được ghi đè `scope`, `aud`, `iss`, `exp` hoặc `cnf`.

### 25.3. Không dùng unit test để kết luận AS Caller authentication đúng

Stub `token -> activePrincipal()` **tự trả một principal được coi là verified**, trong khi production chỉ được làm vậy **sau RFC 7662 introspection**. Chạy HTTP contract test ở phần tiếp theo để chứng minh đường xác minh thật.

## 26. Test malformed metadata và boundary conditions

Một matrix unit tests chuyên cho validation/parser:

| Input | Expected |
| --- | --- |
| `iss` đúng expected string | Continue |
| `iss` thiếu | Reject |
| `iss` khác expected | Reject |
| `sub` nonblank | Directory lookup bằng `(iss, sub)` |
| `sub` thiếu hoặc blank | Reject trước lookup |
| `aud` String `orders-api` | Match nếu contract cho phép |
| `aud` list chứa `orders-api` | Match |
| `aud` chỉ có `billing-api` | Reject trước lookup |
| `aud` sai kiểu | Reject |
| `exp` `Instant` tương lai | Continue |
| `exp` integer Unix seconds tương lai | Continue |
| `exp` đúng bằng `now` | Reject |
| `exp` quá khứ | Reject |
| `exp` String không được normalize | Reject |
| `scope` vắng mặt | Không tự cấp scope |
| `scope` là String có hai scopes | Parse và allowlist |
| `scope` collection của adapter | Chỉ chấp nhận String elements đúng contract |
| `scope` chứa quyền ngoài Orders | Không tạo authority ngoài resource |
| `scope` duplicate | Không nâng quyền do duplicate |
| `scope="orders:reader"` | Không tạo `SCOPE_orders:read` |
| `cnf` hiện diện trong Bearer-only profile | Reject |
| `app:tenant_id` từ lookup null/rỗng | Reject protected profile |
| `revision` âm | Reject |
| `tier` null/sai enum | Reject |
| Directory trả hai memberships cho single-tenant profile | Deny model conflict |
| Directory lỗi hạ tầng | Fail closed, không fake identity |

**Điểm đáng chú ý:** Regex strict trong ví dụ Java có naming convention hẹp hơn toàn bộ `scope-token` của RFC 6749. Nó phù hợp **hợp đồng Orders minh họa**, không phải toàn bộ OAuth ecosystem; trước production kiểm hợp đồng AS và implementation Spring adapter.

## 27. Integration test RFC 7662 HTTP/AS → principal

Unit test không chứng minh delegate đã xác minh token active, AS caller credential hay TLS. Cần test HTTP integration với **WireMock, MockWebServer hoặc Authorization Server thử nghiệm**.

### 27.1. Request phải đúng protocol

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example.test
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>
```

Các assertions:

- Endpoint/host đến từ config tin cậy; không do header client chọn.
- RS caller authentication đúng theo AS contract.
- Dùng POST form-urlencoded và TLS verify; không đưa token/secret vào query URL.
- JSON response `active` phải là boolean.
- `active:false` không tạo authenticated principal, không gọi Directory.
- `active:true` rồi mới kiểm issuer/audience/exp và lookup Directory.
- AS HTTP 401/403 caller auth thất bại ≠ token inactive.
- AS 429/503/timeout → không tạo principal, không negative-cache giả.
- Body size/JSON schema/redirect/proxy behavior có bounds.

### 27.2. Test response active

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-subject-741",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

### 27.3. Test response inactive

```json
{"active": false}
```

**HTTP 200 + `active:false` là token không hoạt động**, không phải token hợp lệ. Không request Directory trước khi AS cho active verdict.

### 27.4. Test HTTP errors độc lập

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

Đây là **verification unavailable**, không phải một token inactive có thẩm quyền. Đừng cache thành `active:false` và cũng không trả authenticated principal giả để giữ availability.

## 28. MockMvc kiểm cả filter chain và business authorization

Spring context có custom `OpaqueTokenIntrospector` bean **không đủ chứng minh** filter chain thật dùng bean đó. Cần test HTTP:

```java
// PSEUDOCODE: MockMvc cần Spring Security filters,
// AS test server, Tenant Directory stub và Orders controller.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isForbidden());
```

**Đừng tự coi 403 là bằng chứng scope mapping**: có thể 403 xuất hiện vì CSRF, ownership hoặc method security khác. Fixtures phải giữ mọi điều kiện khác hợp lệ và kiểm đúng cause. Với privacy policy, wrong tenant có thể trả 404 thay 403 để không tiết lộ object existence.

### 28.1. @WithMockUser chỉ kiểm một phần

`@WithMockUser` tạo sẵn SecurityContext; nó **không chứng minh** `Authorization: Bearer` → introspection → enrichment → principal đã chạy. Cần ít nhất một E2E request đi qua Bearer filter thật.

### 28.2. Đừng bỏ negative route coverage

Test nhiều `SecurityFilterChain`, `securityMatcher` và thứ tự chain; không được có `permitAll` matcher rộng bắt trước route Orders, khiến principal enrichment bị bypass.

### 28.3. Verify principal attribute không bị leak

Sau HTTP 200 của API, response body chỉ chứa business DTO theo quyền. Không trả mặc định `principal.attributes` với `sub`/`app:tenant_id`/`exp`. Test logs/APM bằng synthetic marker để phát hiện rò secret hoặc PII.

## 29. Chaos/fault-injection: thêm một dependency cần thêm một chiến lược chịu lỗi

Các lỗi phải được thử riêng:

| Dependency | Fault | Expected behavior |
| --- | --- | --- |
| AS | HTTP 500/503 | Không xác minh, không enrich |
| AS | HTTP 429 | Bounded backoff, không fake active |
| AS | TLS/hostname invalid | Không tắt certificate verification |
| AS | HTTP 200, `active:false` | Không gọi Directory |
| AS | HTTP 200, missing `active` | Protocol error, không principal |
| AS | Token wrong audience | Deny trước Directory lookup |
| Directory | HTTP 503 | Không default membership |
| Directory | Timeout | Không cấp quyền tenant |
| Directory | Stale snapshot | Revalidate/deny |
| Directory | Conflicting memberships | Deny single-tenant contract |
| Cache | Positive token expired | Không dùng stale |
| Cache | Membership revision stale | Invalidate/recheck |
| Cache | Unavailable | Không auto-grant |
| Gateway | Spoofed tenant/cert headers | Không tin client input |
| Multi-AS | User-provided `X-Issuer` | Không SSRF/token exfiltration |
| DPoP | `jti` replay | Request proof verifier deny |
| mTLS | Cert mismatch | Bound token reject |
| Logs | Raw bearer in APM | Privacy test fail |
| High traffic | 1,000 random tokens | Concurrency/rate budget AS |
| High traffic | Directory lookup storm | Cache/single-flight/quotas có bounds |

### 29.1. Single-flight chỉ gộp cùng key

Nếu 300 request cùng token và principal enrichment cache miss, có thể gộp một introspection/Directory lookup khi phù hợp. Nhưng 300 token ngẫu nhiên khác nhau vẫn tạo cache misses; cần **pre-auth rate limit, concurrency cap và AS caller quota**.

### 29.2. Retry không được nhân tải ngoài kiểm soát

Với 1000 cache misses/s, 3 retries mỗi lần và nhiều RS instances, AS/Directory có thể bị khuếch đại tải. Retry budget, deadline, circuit breaker, backoff/jitter và request admission control là một phần của an toàn — **không phải lý do fail-open**.

## 30. Ma trận 80 trường hợp kiểm thử thêm principal attribute

Mỗi hàng là một **yêu cầu kiểm chứng**, không tự động được coi là test đã chạy. Cần ánh xạ test ID sang unit/integration/E2E/fault-injection và lưu kết quả trong pipeline của dự án.

| # | Tình huống kiểm thử | Kỳ vọng |
| ---: | --- | --- |
| 1 | AS xác minh token active, issuer/audience/exp đúng | Delegate trả principal đã xác minh |
| 2 | Directory trả membership active single tenant | Thêm `app:tenant_id` đúng |
| 3 | Directory trả tier `STANDARD` | Thêm `app:account_tier=STANDARD` |
| 4 | Directory trả tier `PREMIUM` | Không tự thêm `SCOPE_orders:write` |
| 5 | Directory trả revision 91 | Lưu `app:membership_revision=91` |
| 6 | Token có `scope=orders:read` | Chỉ tạo `SCOPE_orders:read` |
| 7 | Token có `scope=orders:read orders:write` | Tạo hai authorities tương ứng |
| 8 | Token có `scope=orders:reader` | Không suy thành `orders:read` |
| 9 | Token có `scope=payroll:admin` | Không tạo authority Payroll tại Orders |
| 10 | Delegate đã gắn `ROLE_ADMIN` không thuộc policy | Không copy role đó |
| 11 | AS không trả scope | Không tự cấp quyền |
| 12 | `scope` String rỗng | Không tạo authority |
| 13 | `scope` collection String đã normalize đúng contract | Parse từng scope exact |
| 14 | `scope` là object/map | Reject metadata sai schema |
| 15 | `scope` có duplicate entries | Không thêm quyền do duplicate |
| 16 | `scope` gần giống/case khác | Không normalize sai quyền |
| 17 | Token `active:false` | Không gọi Directory, không tạo principal |
| 18 | AS HTTP 200 thiếu `active` | Không coi token active |
| 19 | AS trả `active:"true"` kiểu String | Reject protocol |
| 20 | Token random chưa phát hành | Không làm giàu identity |
| 21 | Token revoked | Không cấp principal sau enforcement window |
| 22 | Token expired tại `now==exp` | Từ chối |
| 23 | `exp` thiếu khi contract bắt buộc | Từ chối |
| 24 | `exp` là `Instant` tương lai | Accept nếu các điều kiện khác hợp lệ |
| 25 | `exp` Integer/Long Unix seconds | Normalize đúng đơn vị |
| 26 | `exp` sai kiểu/string | Reject hoặc normalize có contract, không đoán |
| 27 | `iss` vắng mặt | Reject trước Directory |
| 28 | `iss` của issuer khác | Reject trước Directory |
| 29 | `aud` không chứa Orders API | Reject trước Directory |
| 30 | `aud` sai kiểu | Reject |
| 31 | `sub` rỗng | Không query Directory bằng blank identity |
| 32 | `sub` không có trong user profile | Reject theo contract |
| 33 | `sub` trùng chuỗi giữa hai issuer | Lookup không trộn identities |
| 34 | `client_id` từ AS ở workload profile | Dùng Workload Registry đúng trust context |
| 35 | `X-User` do client gửi | Không đổi principal `sub` |
| 36 | `X-Tenant-ID` do client gửi | Không trực tiếp gán `app:tenant_id` |
| 37 | `X-Role=ADMIN` do client gửi | Không tạo `ROLE_ADMIN` |
| 38 | `X-Issuer` chứa attacker URL | Không SSRF/token exfiltration |
| 39 | Directory lookup theo verified issuer+subject | Đúng key/provenance |
| 40 | Token sai audience | Directory không được gọi |
| 41 | Directory trả `NOT_FOUND` | Không tự đặt tenant mặc định |
| 42 | Directory trả `SUSPENDED` | Không cấp quyền tenant |
| 43 | Directory timeout | Không tạo principal có membership giả |
| 44 | Directory HTTP 503 | Không cache thành membership inactive vô hạn |
| 45 | Directory trả malformed tenant ID | Reject |
| 46 | Directory trả tier không hợp lệ | Reject hoặc bỏ nếu optional và không ảnh hưởng quyền |
| 47 | Directory trả revision âm | Reject |
| 48 | Directory trả hai tenants trong single-tenant profile | Reject model conflict |
| 49 | User thuộc nhiều tenants với request tenant B | Request authorization kiểm đúng membership B |
| 50 | User thuộc tenant A, request order tenant B | Domain authorization deny |
| 51 | Token đúng scope nhưng owner khác | Deny object-level |
| 52 | `app:account_tier` đổi khi cache còn hạn | Enforcement đúng freshness/SLA |
| 53 | Membership bị suspend lúc token vẫn active | Deny sau propagation window |
| 54 | AS revoke token nhưng Directory vẫn active | Token validity vẫn deny |
| 55 | AS replica stale sau revoke | Đo revoke enforcement lag |
| 56 | Directory replica stale sau suspend | Đo membership enforcement lag |
| 57 | Positive enriched cache vượt `exp` | Không dùng |
| 58 | Enriched TTL vượt membership TTL | Không dùng |
| 59 | Token cache key thiếu issuer/RS audience | Test phát hiện cross-context reuse |
| 60 | Membership cache key thiếu identity namespace | Test phát hiện cross-issuer collision |
| 61 | Cache policy version cũ | Invalidate/reproject trước khi dùng |
| 62 | Cache backend outage | Không fail-open |
| 63 | AS HTTP 429/503/timeout | Không tạo principal, không negative-cache inactive |
| 64 | Directory HTTP 429/503/timeout | Không tạo membership giả |
| 65 | Positive cache hit với mTLS token nhưng cert sai | Vẫn reject request binding |
| 66 | Positive cache hit với DPoP token nhưng proof sai | Vẫn reject request proof |
| 67 | DPoP `jti` lặp qua hai RS instances | Replay store/policy ngăn replay |
| 68 | Client giả `X-Client-Cert` | Không chấp nhận spoofed mTLS proof |
| 69 | Introspection URI bị đổi bằng request header | Không gửi token/secret tới host lạ |
| 70 | AS TLS certificate sai hostname | Reject connection |
| 71 | Introspection body/Directory response rất lớn | Size bounds chống memory DoS |
| 72 | Raw Bearer token xuất hiện trong logs | Privacy test fail |
| 73 | Full `OAuth2AuthenticatedPrincipal` bị log | Privacy test fail |
| 74 | Full Directory record bị serialize vào attributes | Projection test fail |
| 75 | Email, username dư bị copy vào principal | Field allowlist test fail |
| 76 | Cached principal bị mutable map sửa ở request khác | Immutable projection/thread-safety test |
| 77 | Bean custom không được `SecurityFilterChain` dùng | Bearer E2E test phát hiện |
| 78 | `@WithMockUser` pass nhưng introspection hỏng | Test HTTP Bearer thật phát hiện |
| 79 | POST trả 403 do CSRF chứ không phải tenant/scope | Test xác định đúng nguyên nhân |
| 80 | Nâng Spring Security đổi introspector/attributes converter | Regression contract tests phát hiện |

### 30.1. Phân loại bằng chứng kiểm thử

- **Unit tests:** mapping, type/provenance, key collision, required attributes, authorities allowlist, clock, Directory errors.
- **AS HTTP contract tests:** `active`, introspection caller authentication, TLS, JSON schema, metadata normalization.
- **Spring MVC/E2E tests:** filter chain, correct bean, controller principal, route scope, tenant/object policy.
- **Concurrency/chaos tests:** cache, directory lag, AS timeout, token spraying, revocation, membership suspension.
- **Privacy tests:** raw credential không xuất hiện trong request logs, APM, metrics, error responses, support dumps.
- **Security review:** nguồn dữ liệu có thẩm quyền, issuer namespace, multi-tenant design, rate/timeout, proof-of-possession.

**Test 401 hoặc 403 đơn lẻ không chứng minh nguyên nhân**. Ví dụ để test wrong-tenant policy, giữ token active, issuer/aud/scope/exp đúng, Directory membership đã được xác minh, và kiểm business handler đã thực sự deny vì object tenant.

## 31. Gherkin: thêm principal attribute theo nguồn có thẩm quyền

```gherkin
Feature: Thêm principal attribute khi introspect opaque token

  Scenario: User token hợp lệ được enrich tenant attribute
    Given AS xác minh token T active cho orders-api
    And T có issuer auth.example.test và subject orders-subject-741
    And Tenant Directory trả tenant-12 với revision 91
    When custom OpaqueTokenIntrospector introspect T
    Then principal có app:tenant_id bằng tenant-12
    And principal có app:membership_revision bằng 91
    And principal chỉ có authorities do AS cấp và Orders cho phép

  Scenario: Token inactive không được lookup Directory
    Given AS trả {"active": false} cho T
    When client gửi T tới Orders API
    Then RS từ chối credential
    And Tenant Directory không được gọi
    And không có principal được làm giàu

  Scenario: Token sai issuer không được dùng identity mapping
    Given AS-backed metadata có iss không thuộc trusted issuer
    When wrapper xác minh metadata
    Then wrapper từ chối
    And Directory không được gọi bằng subject từ issuer sai

  Scenario: Client header không được giả mạo tenant
    Given AS cấp T cho orders-subject-741
    And Directory trả tenant-12
    And client gửi X-Tenant-ID bằng tenant-admin
    When Orders xử lý request
    Then app:tenant_id vẫn là tenant-12
    And client không tự nhận quyền tenant-admin

  Scenario: Tier không tạo write scope
    Given token T chỉ có scope orders:read
    And Directory trả account_tier PREMIUM
    When custom introspector tạo authorities
    Then chỉ có SCOPE_orders:read
    And không có SCOPE_orders:write hoặc ROLE_ADMIN

  Scenario: Membership bị suspend sau khi token được cấp
    Given token T vẫn active tại AS
    And Directory đã suspend membership của subject
    When client dùng T để đọc protected Order
    Then RS từ chối theo tenant policy
    And không suy token inactive nếu AS chưa nói vậy

  Scenario: Directory timeout không được tạo tenant mặc định
    Given AS xác minh T active
    And Directory timeout
    When RS cần tenant attribute để cấp quyền
    Then không có membership principal thành công
    And business operation không chạy

  Scenario: User có nhiều tenants phải được kiểm theo object
    Given user thuộc tenant-A và tenant-B
    And request muốn đọc order của tenant-B
    When authorization đánh giá request
    Then membership tenant-B được xác minh riêng
    And không chọn tenant-A chỉ vì đứng đầu danh sách

  Scenario: DPoP proof sai dù token và tenant đều hợp lệ
    Given token T active và Directory trả tenant đúng
    And T yêu cầu DPoP binding
    And request proof có ath sai
    When RS xác minh request
    Then request bị từ chối
    And cached principal không bỏ qua proof

  Scenario: Principal không làm lộ thông tin dư thừa
    Given AS/Directory có email, username và profile fields
    When RS tạo principal
    Then principal chỉ chứa allowlisted fields
    And logs không chứa raw token, secret hay full profile

  Scenario: Chính sách đổi thì enriched cache phải invalid
    Given cache có principal theo membership policy revision 91
    And Directory đổi membership revision sang 92
    When resource cần kiểm quyền với revision mới
    Then RS không dùng stale authorization vượt freshness policy
```

Các kịch bản là **đặc tả hành vi**, không phải test executable nếu chưa có fixtures, step definitions và assertions.

## 32. Case study: Orders, Billing, Reports

**Giả định kiến trúc minh họa:**

- AS phục vụ opaque access tokens tại `https://auth.example.test`.
- Mỗi RS có **introspection caller riêng**, chỉ đọc metadata phù hợp với audience/caller permission.
- Orders cần `sub` và tenant membership từ Tenant Directory.
- Billing cần mTLS-bound token, `cnf` và transaction authorization.
- Reports thường nhận Client Credentials token có `client_id`, và lookup workload policy riêng.
- AS có revocation state; Directory có membership/suspension state.

| RS | AS metadata cần | Local attribute cần | Validation tiếp theo |
| --- | --- | --- | --- |
| Orders | `active, iss, sub, aud, scope, exp` | `app:tenant_id`, optional tier/revision | Order owner/tenant policy |
| Billing | `active, iss, aud, scope, exp, cnf` | App-local transaction policy context | Verified client cert + transaction authorization |
| Reports | `active, iss, client_id, aud, scope, exp` | `app:workload_group` từ Workload Registry | Workload quota/access policy |

### 32.1. Trường hợp đúng

AS xác minh T active với `scope=orders:read`. Wrapper kiểm issuer/audience/exp, Directory trả `tenant-12`. Principal mới có `app:tenant_id=tenant-12` và `SCOPE_orders:read`. HTTP GET tới order của tenant-12 pass nếu object policy cho phép; order tenant-13 bị deny.

### 32.2. Trường hợp sai: dùng Directory để bù scope

AS trả chỉ `orders:read`, Directory nói account_tier PREMIUM. Nếu developer thêm `SCOPE_orders:write` để “phản ánh tier”, premium user có thể ghi dữ liệu dù token không được AS cấp write. **Giải pháp:** policy tier là điều kiện **bổ sung**, không được bypass token scopes.

### 32.3. Trường hợp sai: gộp user và workload lookup

Reports batch dùng `client_id=reports-job`, không có human `sub`. Nếu code tự đặt `sub=guest` rồi gọi Tenant Directory, mọi workload có thể bị gán một tenant chung. **Giải pháp:** tách identity profiles, Workload Registry và authorization policy.

### 32.4. Trường hợp sai: Directory outage khiến cả API mất khả năng phục vụ

Nếu mọi request phải lookup Directory, AS khỏe vẫn không đủ để Orders chạy khi Directory timeout. Có thể thiết kế cache TTL ngắn, admission control, bulkheads hoặc chuyển membership check sang business authorization cho routes thật sự cần. **Không** bỏ qua membership verification để giữ 200 OK.

### 32.5. Trường hợp sai: cache trộn principal giữa nhiều resources

Nếu một Redis key chỉ dựa raw token và lưu toàn bộ enriched principal, một RS khác có thể vô tình nhận `app:tenant_id` và authorities của Orders. **Giải pháp:** keys theo issuer, RS identity, audience, identity profile, policy version và HMAC token; AS response projection theo caller.

### 32.6. Trường hợp sai: mTLS binding bị cắt khi làm giàu

Billing token có `cnf.x5t#S256` nhưng wrapper project attributes chỉ gồm `iss, aud, exp, tenant`; nếu request verifier phụ thuộc `cnf`, token có thể bị hạ cấp. **Giải pháp:** bound-token pipeline phải giữ/kiểm `cnf` và verified TLS cert ở mỗi request, hoặc từ chối profile không được hỗ trợ.

## 33. Các anti-pattern cần tránh

| Anti-pattern | Hậu quả | Biện pháp |
| --- | --- | --- |
| Gọi Directory trước khi kiểm AS `active` | Enumeration/DoS/identity leak | Verify token trước |
| Lấy tenant từ `X-Tenant-ID` không kiểm | Tenant spoofing | Lookup trusted membership |
| Lấy role từ `X-Role` | Privilege escalation | Trusted metadata + policy |
| Đổi `sub` sang email | Identity confusion | Stable scoped subject |
| Key Directory chỉ dùng `sub` mà thiếu issuer | Cross-issuer collision | Composite issuer+subject |
| `putAll` full Directory record vào principal | PII/secret leak | Allowlisted projection |
| Ghi đè `scope` để thêm missing write | Elevation of privilege | Map scope from AS only |
| Copy tất cả delegate authorities | Role/scope leak | Resource allowlist |
| Ghi đè `exp` để tăng TTL | Expired token accepted | Preserve expiry |
| Bỏ `cnf` của bound token | Sender-binding downgrade | Separate PoP validation |
| Default tier PREMIUM khi Directory lỗi | Unauthorized feature access | Fail closed |
| NOT_FOUND và UNAVAILABLE chung một kết quả | Incorrect negative caching | Error taxonomy |
| Cache enriched principal quá token `exp` | Expired token still accepted | Combined TTL |
| Cache membership lâu hơn suspension SLA | Suspended user still authorized | Invalidate/freshness |
| Cache chung Orders/Billing/Reports | Cross-resource metadata leak | Scoped namespaces |
| Dùng raw token làm cache key | Credential exposure | Scoped HMAC key |
| Dùng principal như full user profile | Privacy/retention risk | Separate profile API |
| Serialize `Authentication` vào logs | Token/PII leak | Structured allowlist events |
| Dùng singleton mutable `currentTenant` | Cross-request state leakage | Immutable local results |
| Đọc request header trong introspector singleton | Coupled, untrusted request context | Request authorization layer |
| Lấy issuer URL từ token/header tùy ý | SSRF/token exfiltration | Trusted registry |
| Tắt TLS certificate validation | MITM credential leak | Proper trust store |
| AS timeout → fake principal | Fail-open | Deny/unavailable |
| Directory timeout → fake membership | Privilege escalation | Deny/unavailable |
| Unit tests chỉ mock active principal | Không test RFC 7662/HTTP | Integration AS tests |
| Test `@WithMockUser` và coi là E2E opaque token | Bỏ qua bearer validation | HTTP Bearer test |
| 403 do CSRF bị hiểu là scope/tenant deny | False test confidence | Kiểm đúng cause |
| Thêm app:tenant_id nhưng không check order | BOLA/IDOR | Domain object authorization |

## 34. Runbook triển khai custom principal attribute

### Trước khi code

1. Xác định **attribute thực sự cần**: tên, type, retention, owner, data classification và consumer.
2. Đánh dấu attribute nào là **security-critical**, attribute nào chỉ phục vụ hiển thị.
3. Xác nhận AS–RS introspection contract: caller auth, `active`, required issuer/sub/aud/exp/scope/cnf.
4. Định nghĩa authoritative Directory/registry và identity key (issuer + subject/client).
5. Chốt domain policy về tenant/member, user vs workload, single/multi-tenant.
6. Chốt freshness SLA, Directory cache TTL, revocation và suspension propagation.
7. Chọn có thật cần enrichment ở introspector hay nên đặt lookup tại authorization layer.

### Trong triển khai

1. Cấu hình AS-backed delegate tin cậy qua TLS.
2. Gọi `delegate.introspect(token)` trước Directory.
3. Validate issuer, audience, expiry, token profile; reject thiếu chứng cứ.
4. Lookup Directory bằng stable identity key đã xác minh.
5. Phân biệt NOT_FOUND, SUSPENDED, UNAVAILABLE và MALFORMED.
6. Chỉ thêm `app:*` fields theo allowlist; không overwrite token metadata.
7. Giữ `OAuth2AuthenticatedPrincipal.getName()` ổn định theo contract.
8. Tạo authorities chỉ từ verified scopes/resource policy.
9. Giữ sender-binding metadata nếu route cần; request verifier độc lập.
10. Đảm bảo `SecurityFilterChain` dùng đúng custom bean.

### Trước rollout

1. Chạy JUnit unit tests validation/enrichment/error handling.
2. Chạy HTTP contract tests AS introspection và Directory lookup.
3. Chạy MockMvc/E2E tests qua Bearer filter thật.
4. Test 401 inactive, 403 insufficient_scope, 403/404 tenant mismatch và outage riêng.
5. Test cache TTL, `exp`, revocation, suspension, multi-issuer, multi-tenant.
6. Test TLS/redirect anti-SSRF, mTLS/DPoP bound profiles nếu dùng.
7. Test secrets/PII redaction, log/metrics/cardinality.
8. Canary, monitor AS+Directory p95/p99 và authorization deny rates.
9. Có rollback plan không hạ thấp security policy.

### Sau rollout

1. Đo hai loại lag: token revoke và membership suspension.
2. Review principal field allowlist và thông tin nào xuất hiện trong diagnostics.
3. Kiểm concurrency/connection budgets của AS và Directory.
4. Rotate caller credentials, Directory access identity và HMAC cache secrets theo policy.
5. Chạy lại regression tests khi nâng Spring Security/Boot hoặc thay AS schema.

**Khi xảy ra sự cố, không “tạm” đặt `permitAll`, bỏ tenant checks hoặc cho custom introspector tạo principal mặc định.** Ưu tiên xử lý dependency/capacity và giữ protected route fail-closed.

## 35. Checklist trước production

### Tin cậy và nguồn dữ liệu

- [ ] AS introspection URL cố định theo trusted configuration, dùng HTTPS.
- [ ] RS introspection caller được xác thực và cấp đúng quyền metadata.
- [ ] Token `active:true` trước khi Directory lookup.
- [ ] Issuer/audience/expiry/profile fields được validate theo contract.
- [ ] Directory truy vấn bằng verified identity + issuer.
- [ ] Client headers/query/cookies không tự tạo trusted attributes.
- [ ] User và workload identity profiles được tách rõ.

### Principal projection và authorization

- [ ] Chỉ có `app:*` fields được định nghĩa, có type/provenance/version.
- [ ] Không overwrite `iss/sub/client_id/aud/scope/exp/cnf`.
- [ ] Principal name ổn định; không lấy email/display name làm security key.
- [ ] Không copy full Directory/AS records hoặc credentials.
- [ ] Không thêm authority/token scope AS chưa cấp.
- [ ] Spring route/method authorization vẫn kiểm `SCOPE_*`.
- [ ] Business object/tenant ownership được kiểm độc lập.
- [ ] Multi-tenant membership không chọn tùy ý.
- [ ] mTLS/DPoP proof vẫn được kiểm từng request nếu profile yêu cầu.

### Resilience, cache và privacy

- [ ] Directory NOT_FOUND khác UNAVAILABLE.
- [ ] Không có fallback tenant/tier/role làm tăng quyền.
- [ ] Combined cache TTL không vượt token expiry, membership freshness và policy.
- [ ] Cache keys phân vùng issuer/RS/audience/profile/policy.
- [ ] AS/Directory 429/503/timeout không sinh authenticated principal.
- [ ] Có bounded HTTP timeouts, retries, concurrency, cache capacity.
- [ ] Có đo revoke/suspension lag theo SLA.
- [ ] Logs/traces/metrics không chứa raw token, PII và full principal.
- [ ] Không expose Actuator env/configprops công khai.

### Testing và vận hành

- [ ] Unit tests cho enrich output và no-elevation.
- [ ] Unit tests không gọi Directory khi token sai.
- [ ] HTTP contract tests với `active:true/false`, AS/Directory failures.
- [ ] MockMvc/E2E test đúng SecurityFilterChain.
- [ ] Có test scope/tenant/object authorization theo đúng nguyên nhân.
- [ ] Có anti-SSRF, TLS trust và replay tests cho profile liên quan.
- [ ] Có canary/rollback, owner và incident runbook.
- [ ] Có regression tests khi đổi AS schema/Directory contract/Spring version.

## 36. Câu hỏi tự kiểm tra

1. `OAuth2AuthenticatedPrincipal` chứa những thành phần gì?
2. Principal attributes khác `GrantedAuthority` ở điểm nào?
3. Vì sao `app:tenant_id` không tự tương đương `SCOPE_orders:write`?
4. Tại sao phải introspect token trước khi lookup Directory?
5. Vì sao identity key Directory nên gồm issuer và subject?
6. `client_id` có phải human user ID trong mọi grant không?
7. RFC 7662 bắt buộc trường nào trong introspection response?
8. Nếu AS không trả `aud` nhưng RS bắt buộc audience check, cần làm gì?
9. Vì sao không được ghi đè `iss`, `sub`, `exp` hoặc `scope`?
10. Key namespace `app:*` giải quyết vấn đề gì?
11. Khi nào principal attribute chỉ phục vụ hiển thị, không phục vụ authorization?
12. Vì sao Directory tier PREMIUM không tự thêm `ROLE_ADMIN`?
13. Khi nào local entitlement source có thể tham gia domain authorization?
14. Tại sao cần giữ name của principal ổn định?
15. Khi Directory trả nhiều tenants, có nên dùng tenant đầu tiên không?
16. `OpaqueTokenIntrospector.introspect(String)` có đủ request context để chọn tenant không?
17. Tại sao một multi-tenant request cần kiểm tenant của object?
18. `@AuthenticationPrincipal` giúp controller truy cập field nào?
19. Vì sao không trả toàn bộ principal attributes cho public API?
20. `@PreAuthorize` có thể bị bypass bởi self-invocation trong một số cấu hình nào?
21. Directory NOT_FOUND khác timeout thế nào?
22. Khi Directory timeout, tại sao không nên tạo `tenant=public` mặc định?
23. Vì sao phân biệt inactive token với membership suspended?
24. Có thể cache enriched principal lâu hơn token `exp` không?
25. Nếu membership TTL ngắn hơn introspection TTL, combined TTL tính thế nào?
26. Cache key theo raw token có những rủi ro nào?
27. Tại sao cache issuer A không được dùng ở issuer B dù subject string trùng?
28. Vì sao giảm AS cache TTL chưa chắc giảm Directory suspension lag?
29. `cnf.x5t#S256` phải gắn với chứng chỉ nào?
30. `cnf.jkt` có chứng minh DPoP request proof hợp lệ không?
31. Vì sao AS caller mTLS khác certificate-bound access token?
32. Khi gateway chuyển `X-Client-Cert`, điều kiện trust nào cần?
33. Unit test với stub delegate có chứng minh `active:false` được xử lý không?
34. `@WithMockUser` có chứng minh bearer introspection thật không?
35. Tại sao POST 403 do CSRF không chứng minh thiếu scope?
36. Trong hệ thống Orders/Billing/Reports, vì sao không share full principal cache?
37. Những metrics nào phát hiện Directory lookup outage?
38. Vì sao không dùng subject/token fingerprint làm Prometheus labels?
39. Khi nào nên bỏ việc thêm field trong introspector và lookup tại service?
40. Những điều kiện nào cho phép xác nhận custom principal enrichment an toàn?

## 37. Ghi nhớ

**Thêm principal attribute không phải là thêm quyền.** Trong Spring Security OAuth2 Resource Server, token opaque phải được AS xác minh trước. Custom `OpaqueTokenIntrospector` có thể **bọc delegate**, kiểm issuer/audience/expiry, lấy dữ liệu từ Directory/registry có thẩm quyền rồi tạo một `OAuth2AuthenticatedPrincipal` mới với **các `app:*` attributes tối thiểu**.

**Thuộc tính phải có provenance, type, trust boundary và freshness contract.** Không dùng client header làm trusted tenant/role, không overwrite `sub/scope/aud/exp/cnf`, không copy toàn bộ hồ sơ người dùng. Authorities vẫn phải tương ứng với token grants và resource policy; việc đọc một order vẫn cần business tenant/ownership authorization.

**Hai nguồn trạng thái phải cùng đúng:** token validity từ AS và membership từ Directory. Cache enriched principal không được sống lâu hơn một trong hai, và AS/Directory unavailable **không được tạo quyền giả**. mTLS/DPoP yêu cầu proof trên request hiện tại, không tự được xác minh bằng một attribute.

**Đường triển khai đáng tin:**

```text
Bearer token
    -> AS-backed introspection (RFC 7662)
    -> issuer/audience/expiry/profile validation
    -> trusted issuer+subject / issuer+client identity
    -> authoritative Directory lookup
    -> minimal app:* enrichment
    -> verified token scope -> SCOPE_* authorities
    -> SecurityContext
    -> request/method + object/tenant authorization
```

Khi lựa chọn enrichment, luôn cân nhắc **đặt đúng dữ liệu ở đúng lớp**: thuộc tính ổn định/ngắn hạn có thể ở principal; permission theo object, transaction, current request hay realtime membership nên ở authorization/domain layer.

### Tài liệu chuẩn và tham khảo

**Spring Security và Spring Boot:**

- [Spring Security Reference — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection, custom `OpaqueTokenIntrospector` và principal.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `AuthenticationProvider`, `SecurityContext`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authority/routing policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, profiles, secret injection và config precedence.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource-server auto-configuration.

**OAuth và các tiêu chuẩn liên quan:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): clients, grants, access tokens và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `sub`/`client_id`, scope, audience, expiry và introspection caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS binding và `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP `cnf.jkt`, proof verification và replay.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): thumbprints dùng trong DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization và security controls cho API.

*Các URI, subject, tenant, tokens, code Java, TTL và test data chỉ là ví dụ. Việc viết Markdown ở STEP 4 xác nhận hoàn tất kỹ thuật nội dung, không thay vòng Content QA/refactor chuyên môn tại STEP 6 sau các bước học liệu tiếp theo.*
