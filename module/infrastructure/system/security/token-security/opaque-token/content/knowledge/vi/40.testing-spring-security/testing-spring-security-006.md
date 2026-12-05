# Test authority mapping trong Spring Security: từ opaque token introspection đến GrantedAuthority an toàn

**Chương:** Testing Spring Security  
**Bài học:** Test authority mapping  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Khi một Resource Server (RS) dùng **opaque access token** trong OAuth 2.0, Spring Security có thể gọi **Token Introspection (RFC 7662)** đến Authorization Server (AS), nhận metadata đã được xác minh và tạo `Authentication` chứa `OAuth2AuthenticatedPrincipal` và các **`GrantedAuthority`**. Chính các authorities này được `hasAuthority(...)`, `hasAnyAuthority(...)` hoặc `@PreAuthorize(...)` sử dụng để cho phép/từ chối hành động. Một lỗi nhỏ trong quá trình biến `scope` thành authority có thể khiến một token đọc dữ liệu được dùng để ghi, một token của Billing được dùng ở Orders, hoặc một user có thể nhận `ROLE_ADMIN` chưa hề được cấp.

Bài học **Test authority mapping** nhằm thiết kế một bộ test kiểm chứng chính xác việc **metadata có nguồn từ AS được ánh xạ thành những quyền nào trong Spring Security**, phân biệt quyền xác thực token và quyền thực thi tác vụ, và chắc chắn việc mapping **không tự nâng đặc quyền** khi gặp metadata sai, thiếu hoặc token của Resource Server khác. Chủ đề nằm trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: hiểu opaque access token, so sánh với JWT, introspection, scope, audience, thời hạn, thu hồi, cache và khả năng chịu lỗi.

> **Nguyên tắc:** `active:true` chỉ là một điều kiện của xác thực token. Một authority phải được tạo từ **grant đã xác minh và được policy của Resource Server cho phép**; token active không tự trở thành `ROLE_ADMIN` hay một tập quyền mặc định. **Test authority mapping phải kiểm các quyền không được tạo ra**, không chỉ các quyền được tạo ra.

**Giả định ví dụ:** Spring Boot 3.x, Spring Security 6.x, Java 17+, JUnit 5 và MockMvc; phiên bản cụ thể có thể khác về class/constructor và auto-configuration. Code là ví dụ cần biên dịch, chạy test và đối chiếu AS–RS contract ở dự án thực. Tất cả URI, subject, scope và tokens trong bài là **dữ liệu synthetic**, không dùng credentials production. `SPECIAL_NOTE` không cung cấp ràng buộc nội dung bổ sung.

## Mục tiêu học tập

1. Hiểu `OAuth2AuthenticatedPrincipal`, `GrantedAuthority`, `BearerTokenAuthentication` và chỗ diễn ra mapping trong đường xác thực opaque token.
2. Phân biệt `scope` trong response RFC 7662 với authorities dùng ở Spring Security và `ROLE_*` không liên quan mặc định.
3. Kiểm **exact scope matching**, prefix `SCOPE_`, case sensitivity, thiếu scope, scope trùng/gần giống, malformed metadata và authority bị thêm không có căn cứ.
4. Xây chính sách **allowlist theo Resource Server**, issuer, audience, token profile và các quyền được ứng dụng cho phép.
5. Viết unit tests với synthetic AS-verified principal, không nói quá về phạm vi test.
6. Viết Spring Security MockMvc tests dùng `opaqueToken()` hoặc real `Authorization: Bearer` và hiểu sự khác nhau.
7. Test AS HTTP `active:true`/`active:false`, caller authentication, schema lỗi, revoke/expiry và các lớp policy trước mapping.
8. Kiểm HTTP route, method security, domain authorization và 401/403 đúng nguyên nhân.
9. Test quyền của workload Client Credentials, mTLS/DPoP-bound tokens, caching và policy rollout nhiều RS.
10. Xây ma trận test, tình huống Gherkin, release gates, telemetry và runbook khi có báo cáo cấp sai quyền.

---

## 1. Authority mapping nằm ở đâu trong đường xác thực?

```mermaid
flowchart TD
    C["OAuth client presents Bearer opaque token"] --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> INT["OpaqueTokenIntrospector"]
    INT --> AS["AS RFC 7662 /introspect"]
    AS -->|"active:true + metadata"| INT
    INT --> POLICY["Validate issuer / audience / exp / profile"]
    POLICY --> MAP["Normalize verified scope -> GrantedAuthority"]
    MAP --> AUTH["BearerTokenAuthentication / SecurityContext"]
    AUTH --> HTTP["HTTP hasAuthority / hasRole"]
    HTTP --> METHOD["@PreAuthorize / method checks"]
    METHOD --> DOMAIN["Tenant, order ownership, domain authorization"]
    DOMAIN --> DATA["Protected operation"]
```

Sơ đồ phản ánh luồng khái niệm của một **Spring Security Servlet OAuth2 Resource Server**; thứ tự chính xác phụ thuộc cấu hình, custom converters, filter chains và method-security interceptors. `OpaqueTokenIntrospector` kiểm token và cung cấp principal; provider tạo Authentication cho request. **Authority mapping là một phần của việc lập SecurityContext cho token đã xác minh, không phải bằng chứng thay thế việc xác minh token.**

### 1.1. Các thuật ngữ

| Khái niệm | Ý nghĩa | Test cần làm |
| --- | --- | --- |
| Opaque token | Chuỗi bearer credential không tự mô tả thông tin tin cậy | Không tự parse để lấy role |
| `active` | Boolean trạng thái token theo AS (RFC 7662) | Phân biệt true/false |
| `scope` | Grant scope do AS cung cấp; trong RFC 7662 response là chuỗi space-delimited | Normalize theo contract, exact-match |
| `aud` | Resource/audience mà token hướng đến | Kiểm đúng Orders/Billing |
| `OAuth2AuthenticatedPrincipal` | Principal + attributes + granted authorities sau introspection | Inspect attributes/authorities |
| `GrantedAuthority` | Quyền mà Spring AuthorizationManager/annotations có thể dùng | Assert chính xác tập authority |
| `SCOPE_orders:read` | Convention authority được tạo từ scope `orders:read` | Không được tự tạo khi scope không tồn tại |
| `ROLE_ADMIN` | Role authority convention (`hasRole("ADMIN")`) | Không tự suy từ active/sub/username |
| `SecurityContext` | Authentication của request hiện tại | Kiểm request isolation, không leak giữa requests |
| Domain permission | Tenant, owner, object state, policy | Kiểm riêng sau scope |

### 1.2. `active:true` không tự tạo `SCOPE_admin`

Một introspection response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

Với Orders API, authorities mong đợi có thể là:

```text
[SCOPE_orders:read]
```

**Không** phải:

```text
[ROLE_USER, ROLE_ADMIN, SCOPE_orders:write, SCOPE_payments:approve]
```

trừ khi có chính sách/nguồn cấp quyền độc lập đã xác minh cho từng authority khác. Việc tên user là `admin@example.test` hoặc client ID chứa “admin” không phải nguồn cấp role.

## 2. Mapping mặc định Spring Security và chỗ cần kiểm thực tế

Với cấu hình opaque token theo Spring Security phổ biến, introspector chuyển scopes thành authorities có prefix **`SCOPE_`**. Ví dụ metadata `scope = "orders:read orders:write"` có thể dẫn tới:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Ở các implementation/version khác nhau, wire `scope` có thể được normalize trong principal attributes thành String hoặc Collection; hãy **kiểm response thực của implementation đang dùng**, không coi mọi version/adapter có cùng internal representation. Default behavior cũng có thể bị custom `OpaqueTokenIntrospector` thay đổi hoàn toàn.

### 2.1. Không nhầm scope và role

- `hasAuthority("SCOPE_orders:read")` tìm chính xác authority string `SCOPE_orders:read`.
- `hasRole("ADMIN")` thường tìm authority `ROLE_ADMIN`, không tìm `SCOPE_ADMIN`.
- `hasAuthority("orders:read")` **không tự thêm** `SCOPE_`, do đó thường sai nếu authorities mang prefix.
- `hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:write")` cho phép một trong các strings cụ thể.
- `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` kiểm authority tại method boundary khi bật method security.

**Test mapping** nên kiểm cả **tập authorities** và **route/method decisions**: một tập authority chính xác vẫn có thể bị dùng sai do matcher/annotation.

### 2.2. `GrantedAuthority#getAuthority()` thường là String

Trong những ví dụ dùng `SimpleGrantedAuthority`, có thể assert:

```java
Set<String> names = principal.getAuthorities().stream()
    .map(GrantedAuthority::getAuthority)
    .collect(Collectors.toSet());

assertEquals(Set.of("SCOPE_orders:read"), names);
```

Đoạn code giả định có `principal` từ một test fixture hợp lệ và imports tương ứng. Nếu dùng custom authority object trả `null`, đừng silently biến nó thành quyền wildcard; phải có contract xử lý.

### 2.3. Vì sao cần test sau mỗi version upgrade?

Cập nhật Spring Security/Boot hoặc AS có thể thay adapter, principal attributes, constructor/builder, exception type hay auto-configuration. Bộ test nên bảo đảm **observable security behavior**: không cấp quyền mới, token inactive bị từ chối, route/method policy vẫn bắt đúng, thay vì chỉ assert class name cố định.

## 3. Scope chuẩn OAuth: parse chính xác, không suy substring

RFC 6749 mô tả scope là các token phân cách bởi **dấu cách ASCII** ở dạng wire. Một số adapters trả Collection thay vì String sau normalization; ứng dụng cần lựa chọn input schema theo AS–RS contract.

### 3.1. Bảng so sánh exact scope matching

| `scope` đã xác minh | Cấp `SCOPE_orders:read`? | Vì sao |
| --- | --- | --- |
| `orders:read` | Có | Exact match |
| `orders:read orders:write` | Có | Phần tử chính xác hiện diện |
| `orders:reader` | **Không** | Prefix tương tự nhưng không bằng |
| `orders:read-extra` | **Không** | Không phải token giống nhau |
| `ORDERS:READ` | **Không** | Case-sensitive nếu policy không nêu khác |
| `orders:read,orders:write` | **Không** | Một scope token có dấu phẩy, không phải hai scopes ngăn bởi space |
| `orders` | **Không** | Không suy action từ tên resource |
| `payments:approve` | **Không** | Không thuộc Orders read |
| Empty/missing | **Không** | Không default-grant |
| Malformed type object | **Không** | Không chuyển thành String tùy tiện |

Test nên **giữ các điều kiện khác hợp lệ** (issuer, audience, exp, subject, token active) để chứng minh failure do scope mapping, không vì wrong audience/expiry.

### 3.2. Cách làm sai: substring

```java
boolean unsafe = scopeText.contains("orders:read");
```

`"orders:reader"` cũng chứa `"orders:read"`, dễ dẫn đến **privilege escalation**.

### 3.3. Cách làm đúng: chuẩn hóa thành tập scope rồi so equals

```java
Set<String> verified = Set.of("orders:read", "orders:write");
boolean canRead = verified.contains("orders:read");
```

`verified` phải xuất phát từ **trusted AS response**, không phải dữ liệu client gửi như `X-Scopes` hoặc body field.

### 3.4. Case, whitespace và Unicode

- Nếu AS trả scope theo chuẩn wire, tách bằng **ASCII space**, không tự hiểu dấu phẩy thành separator.
- Nếu adapter cho Collection, phải kiểm từng phần tử đúng kiểu.
- `orders:read` và `Orders:Read` khác nhau nếu application contract case-sensitive.
- Không gọi `toLowerCase()` để gộp hai grants chưa được AS định nghĩa tương đương.
- Không tự chấp nhận wildcard `orders:*` thành `orders:write` nếu AS–RS contract không có wildcard semantics.
- Naming convention regex hẹp (`[A-Za-z0-9:._-]+`) có thể hợp lệ trong **dự án**, nhưng không mô tả toàn bộ scope-token grammar của RFC 6749. Test phân biệt **policy cục bộ** và yêu cầu chuẩn.

## 4. Quyền tại RS phải có ranh giới issuer, audience và profile

Đừng chỉ kiểm scope trong khi bỏ những validation khác. Một token của Billing có thể vô tình chứa string `orders:read` nhưng không được dùng tại Orders nếu `aud` sai.

### 4.1. Ba lớp điều kiện

```text
Authentication candidate from AS:
    active == true
    issuer == trusted AS
    audience contains current resource
    token is not expired
    token profile/sender constraint valid

Mapping:
    granted scopes (AS verified)
    ∩ scopes recognized by current RS policy
    => SCOPE_* authorities

Authorization:
    route/method required authority
    + tenant/object permission
    => decision
```

### 4.2. `aud` là boundary quan trọng

Ví dụ AS response:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Dù có scope `orders:read`, Orders **phải reject token** nếu `aud` phải chứa `orders-api` theo contract. Việc kiểm audience **trước khi tạo principal cho Orders** giúp tránh mapping từ token sai resource.

### 4.3. Issuer và multi-AS

Opaque token không tự có claim issuer đọc được; AS/issuer phải đến từ **server-side trusted configuration**, không suy từ prefix không được xác minh hoặc một HTTP header do client tự khai. Test tình huống same token string nhưng AS context khác không được chia principal hay cache entry.

### 4.4. User token và Client Credentials

`sub` có thể là user subject; workload Client Credentials token có thể dựa vào `client_id` và AS profile riêng. `client_id=orders-web` là OAuth client application, **không mặc nhiên** là human user ID. Test không tự gán `ROLE_USER` cho workload token chỉ vì nó `active:true`. Các routes dành riêng user/workload cần kiểm đúng token profile.

## 5. Test pyramid cho authority mapping

| Test layer | Chứng minh được | Không chứng minh |
| --- | --- | --- |
| **Pure unit mapping** | Input đã xác minh → tập authorities chính xác | AS thật trả `active:true` |
| **Introspector decorator unit** | Delegate principal → RS policy/mapping | AS HTTP semantics |
| **Spring MockMvc `opaqueToken()`** | HTTP/method authorization với synthetic authorities | Mapping trong production introspector |
| **Spring context with mocked introspector** | Bearer filter nhận authorities từ fake delegate | RFC 7662 caller/active parsing |
| **AS HTTP contract + real Bearer MockMvc** | HTTP introspection active/inactive → RS principal/authorization | Production AS state consistency |
| **E2E với AS test instance** | Issue token → introspect → API → revoke | Toàn bộ race/chaos nhiều region |
| **Chaos & cache** | Availability, stale state, policy rollout, load | Mọi lỗi nếu mock quá mức |

**Một bộ test đầy đủ cần cả “mapping có đúng?” lẫn “bằng chứng cấp scope có thật từ AS không?”.** Dùng đúng tên test và mô tả giới hạn của mỗi layer.

## 6. Test fixtures và quyền mong đợi

Hệ thống ví dụ:

| API | Expected audience | Scope cho GET | Scope cho POST/approve |
| --- | --- | --- | --- |
| Orders | `orders-api` | `orders:read` | `orders:write` |
| Billing | `billing-api` | `payments:read` | `payments:approve` |
| Reports | `reports-api` | `reports:read` | `reports:export` |

Tạo synthetic token fixtures:

| Token | AS `active` | Scope | Audience | Expected authorities tại Orders |
| --- | --- | --- | --- | --- |
| `T_READ` | true | `orders:read` | orders-api | `SCOPE_orders:read` |
| `T_WRITE` | true | `orders:write` | orders-api | `SCOPE_orders:write` |
| `T_READ_WRITE` | true | `orders:read orders:write` | orders-api | Cả read/write |
| `T_PREFIX` | true | `orders:reader` | orders-api | Rỗng |
| `T_CASE` | true | `ORDERS:READ` | orders-api | Rỗng |
| `T_PAYMENT` | true | `payments:approve` | orders-api | Rỗng |
| `T_WRONG_AUD` | true | `orders:read` | billing-api | Reject before mapping |
| `T_EXPIRED` | true nhưng `exp` đã qua | `orders:read` | orders-api | Reject |
| `T_INACTIVE` | false | Bất kỳ | bất kỳ | No principal |
| `T_NO_SCOPE` | true | absent | orders-api | Rỗng |
| `T_CLIENT_WORKLOAD` | true | `orders:write` | orders-api | Theo workload/profile policy, không suy user |
| `T_BOUND` | true | `orders:read` | orders-api | Không grant nếu thiếu required mTLS/DPoP proof |

### 6.1. Cố định thời gian

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static final Instant T0 =
    Instant.parse("2030-01-01T00:00:00Z");
static final Clock FIXED =
    Clock.fixed(T0, ZoneOffset.UTC);
```

Trong unit test, đặt `exp=T0.plusSeconds(300)`. Tránh dùng ngày “sắp đến” cố định trong tests sẽ chạy nhiều năm mà không có clock injection.

### 6.2. Một test chỉ thay một thuộc tính

Khi test scope `orders:reader` không match read, giữ:
- `active=true`;
- issuer trusted;
- audience Orders;
- expiry tương lai;
- identity hợp lệ.

Khi test issuer/audience, giữ `scope=orders:read` để chứng minh **token active có scope đúng vẫn bị reject vì trust context sai**.

## 7. Khởi tạo dự án Spring Security test

Một cấu hình Maven tham khảo:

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
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
  <!-- HTTP AS stub only; use a version managed by your build. -->
  <dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Nếu Spring Boot BOM không quản lý phiên bản của `org.wiremock:wiremock`, phải khai báo version tường minh tương thích; đây là **dependency illustration**, không phải `pom.xml` hoàn chỉnh.

### 7.1. Cấu hình opaque token

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Không lưu production client secret trong repo. Properties trên bật đường introspection mặc định nhưng **không mặc định bảo đảm mọi custom issuer/audience/expiry policy** ở tất cả Spring Security versions và AS profiles. Khi policy bắt buộc, phải cấu hình validator và test.

### 7.2. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersWebSecurity {

    @Bean
    SecurityFilterChain ordersApi(
            HttpSecurity http,
            OpaqueTokenIntrospector ordersIntrospector)
            throws Exception {

        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(ordersIntrospector)))
            .build();
    }
}
```

Đây là Java Servlet example. Các routes khác cần chain/default-deny. CSRF policy nên phù hợp mode API: với browser cookie-based sessions, không disable CSRF toàn bộ; với stateless Bearer-only APIs, cần quyết định/test rõ.

### 7.3. Cảnh báo policy thứ tự và bean

- `securityMatcher` chỉ bảo vệ pattern đã match; nếu có chain `permitAll` bắt trước, không chạy authority mapping như mong đợi.
- `@Bean OpaqueTokenIntrospector` custom có thể khiến Boot không tạo default bean; cần tạo AS-backed delegate thật, tránh circular dependency.
- Nếu nhiều AS/RS chains hoặc introspector beans, dùng `@Qualifier`/ordering rõ, không chọn bean ngẫu nhiên.
- Không đưa unit test fake introspector vào production startup như một fallback.

## 8. Java: AS-backed decorator kiểm context rồi map authority

Để kiểm soát rõ mapping, ứng dụng có thể đặt một `OpaqueTokenIntrospector` decorator **sau delegate** gọi AS. Delegate phải đã xác minh token `active:true`; decorator kiểm issuer, audience, expiry và token profile rồi mới tạo **tập authorities tối thiểu**. Unit test có thể giả lập delegate nhưng runtime **không được** dùng fake delegate trả principal cho token bất kỳ.

**Contract ví dụ:** Orders API tin `https://auth.example.test`, `aud` phải chứa `orders-api`, token `exp` còn hạn; `scope` có thể là String wire hoặc Collection được adapter normalize. Chỉ chấp nhận Bearer-only profile; nếu gặp `cnf`, ví dụ từ chối để không vô tình bypass DPoP/mTLS proof.

```java
import java.time.Clock;
import java.time.DateTimeException;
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

public final class OrdersAuthorityMappingIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector asDelegate;
    private final Clock clock;
    private final String issuer;
    private final String audience;

    public OrdersAuthorityMappingIntrospector(
            OpaqueTokenIntrospector asDelegate,
            Clock clock,
            String issuer,
            String audience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.issuer = Objects.requireNonNull(issuer);
        this.audience = Objects.requireNonNull(audience);
        if (issuer.isBlank() || audience.isBlank()) {
            throw new IllegalArgumentException(
                "Issuer and audience required");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing token");
        }

        // AS-backed delegate phải reject active:false/unavailable.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException(
                "AS principal missing");
        }

        if (!issuer.equals(verified.getAttribute("iss"))) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }

        if (!audienceMatches(
                verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant exp = asExpiry(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired/missing exp");
        }

        // Demo này chỉ chấp nhận Bearer-only profile.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-bound token requires proof pipeline");
        }

        String sub = asName(verified.getAttribute("sub"));
        String clientId = asName(verified.getAttribute("client_id"));
        String name = sub != null ? sub : clientId;
        if (name == null) {
            throw new BadOpaqueTokenException("Identity missing");
        }

        Set<String> verifiedScopes =
            normalizeScopes(verified.getAttribute("scope"));
        Set<String> approvedScopes = new LinkedHashSet<>();
        List<GrantedAuthority> granted = new ArrayList<>();

        for (String scope : List.of("orders:read", "orders:write")) {
            if (ALLOWED_SCOPES.contains(scope)
                    && verifiedScopes.contains(scope)) {
                approvedScopes.add(scope);
                granted.add(new SimpleGrantedAuthority(
                    "SCOPE_" + scope));
            }
        }

        // Không copy ROLE_ADMIN/authorities khác từ delegate.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", issuer);
        attributes.put("aud", List.of(audience));
        attributes.put("exp", exp);
        attributes.put("scope", String.join(" ", approvedScopes));
        if (sub != null) attributes.put("sub", sub);
        if (clientId != null) attributes.put("client_id", clientId);

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attributes, granted);
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String single) {
            return expected.equals(single);
        }
        if (raw instanceof Collection<?> multiple) {
            return multiple.stream().anyMatch(
                s -> s instanceof String value
                    && expected.equals(value));
        }
        return false;
    }

    static Instant asExpiry(Object raw) {
        try {
            if (raw instanceof Instant instant) return instant;
            if (raw instanceof Long seconds)
                return Instant.ofEpochSecond(seconds);
            if (raw instanceof Integer seconds)
                return Instant.ofEpochSecond(seconds.longValue());
        } catch (DateTimeException invalid) {
            throw new BadOpaqueTokenException("Malformed expiry");
        }
        return null;
    }

    static Set<String> normalizeScopes(Object raw) {
        if (raw == null) return Set.of();
        Set<String> result = new LinkedHashSet<>();

        if (raw instanceof String text) {
            if (text.isEmpty()) return result;
            if (text.indexOf('\t') >= 0
                    || text.indexOf('\r') >= 0
                    || text.indexOf('\n') >= 0) {
                throw new BadOpaqueTokenException(
                    "Invalid scope separators");
            }
            for (String scope : text.trim().split(" +")) {
                validateLocalScope(scope);
                result.add(scope);
            }
            return result;
        }

        if (raw instanceof Collection<?> scopes) {
            for (Object item : scopes) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Scope item not String");
                }
                validateLocalScope(scope);
                result.add(scope);
            }
            return result;
        }

        throw new BadOpaqueTokenException(
            "Unsupported scope metadata");
    }

    private static String asName(Object raw) {
        return raw instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static void validateLocalScope(String s) {
        // Hẹp hơn RFC 6749 scope-token: Orders naming policy.
        if (!s.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid Orders scope syntax");
        }
    }
}
```

### 8.1. Những bất biến được bảo vệ

1. `asDelegate` đã kiểm active của AS; không tự tạo active principal khi HTTP 503/timeout.
2. Issuer/audience/expiry được kiểm **trước** authority mapping.
3. String scopes so khớp chính xác sau normalization; không `contains(...)`.
4. Không copy `ROLE_ADMIN`, `SCOPE_payments:approve` hoặc client headers vào Orders authorities.
5. `client_id` và `sub` dùng làm identity trong profile phù hợp, không tự suy role.
6. Bound tokens cần request proof riêng; demo Bearer-only từ chối `cnf`.
7. Attributes đầu ra là projection tối thiểu, không copy PII từ AS khi không cần.

### 8.2. `active` không nhất thiết nằm trong principal attributes

Một `OpaqueTokenIntrospector` có thể bỏ field `active` sau khi đã kiểm `active:true` và tạo principal. Do đó `principal.getAttribute("active")==null` không phải bằng chứng token inactive. Test **AS HTTP response active true/false** phải được thực hiện với delegate thật, không suy từ một attribute sau mapping.

### 8.3. Điều chỉnh theo ứng dụng thực

Code minh họa chưa kiểm `nbf`, tenant-specific grants, rate limit, AS transport/TLS, JSON payload size và token size. Nó cũng không implement caching, revocation propagation, DPoP/mTLS proof pipeline hay domain authorization. `exp` optional theo RFC 7662 nhưng là required field theo Orders contract của ví dụ. Scope regex là **Orders naming convention**, không phải yêu cầu chung của OAuth. Khi tích hợp phải compile và chạy test theo Spring version đã khóa.

## 9. Unit tests: assert cả quyền được và không được tạo

Dùng synthetic principal giả định đã được AS xác minh, với một `ROLE_ADMIN` cố tình chèn vào delegate để chứng minh mapping **không copy quyền vượt policy**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersAuthorityMappingIntrospectorTest {
    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");
    static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal fixture(Object scope) {
        var attrs = new LinkedHashMap<String, Object>();
        attrs.put("iss", "https://auth.example.test");
        attrs.put("aud", List.of("orders-api"));
        attrs.put("exp", NOW.plusSeconds(300));
        attrs.put("sub", "user-42");
        attrs.put("client_id", "orders-web");
        attrs.put("scope", scope);
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", attrs,
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersAuthorityMappingIntrospector mapper(
            OpaqueTokenIntrospector delegate) {
        return new OrdersAuthorityMappingIntrospector(
            delegate, CLOCK,
            "https://auth.example.test", "orders-api");
    }

    static Set<String> authorities(OAuth2AuthenticatedPrincipal p) {
        return p.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());
    }

    @Test
    void readTokenOnlyGetsReadAuthority() {
        var p = mapper(t -> fixture("orders:read"))
            .introspect("T_READ");
        assertEquals(Set.of("SCOPE_orders:read"), authorities(p));
        assertFalse(authorities(p).contains("ROLE_ADMIN"));
        assertFalse(authorities(p).contains("SCOPE_orders:write"));
    }

    @Test
    void twoScopesProduceExactlyTwoAuthorities() {
        var p = mapper(t -> fixture(
            "orders:read orders:write"))
            .introspect("T_BOTH");
        assertEquals(Set.of(
            "SCOPE_orders:read", "SCOPE_orders:write"),
            authorities(p));
    }

    @Test
    void adapterNormalizedCollectionAlsoWorks() {
        var p = mapper(t -> fixture(
            List.of("orders:read", "orders:write")))
            .introspect("T_COLLECTION");
        assertEquals(Set.of(
            "SCOPE_orders:read", "SCOPE_orders:write"),
            authorities(p));
    }

    @Test
    void lookalikeScopeMustNotMatch() {
        var p = mapper(t -> fixture("orders:reader"))
            .introspect("T_PREFIX");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void upperCaseScopeMustNotMatch() {
        var p = mapper(t -> fixture("ORDERS:READ"))
            .introspect("T_UPPER");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void unrecognizedPaymentScopeCannotEscalateOrders() {
        var p = mapper(t -> fixture("payments:approve"))
            .introspect("T_PAYMENT");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void noScopeDoesNotDefaultToRead() {
        var attrs = new LinkedHashMap<>(fixture("orders:read")
            .getAttributes());
        attrs.remove("scope");
        var source = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", attrs, List.of());
        var p = mapper(t -> source).introspect("T_NO_SCOPE");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void malformedScopeTypeCannotCreateAuthorities() {
        assertThrows(BadOpaqueTokenException.class,
            () -> mapper(t -> fixture(Map.of("role","admin")))
                .introspect("T_BAD_SCOPE"));
    }

    @Test
    void inactiveFromDelegateCannotCreatePrincipal() {
        var m = mapper(t -> {
            throw new BadOpaqueTokenException("Inactive");
        });
        assertThrows(BadOpaqueTokenException.class,
            () -> m.introspect("T_INACTIVE"));
    }
}
```

**Giới hạn của unit tests:** fake delegate ở trên **không thực hiện RFC 7662 POST** và có thể tạo principal cho bất kỳ token String. Tests chỉ chứng minh decorator không nâng quyền từ fixture. Muốn chứng minh active=true/false ở AS, bắt buộc có **HTTP contract + Bearer integration tests** bên dưới.

### 9.1. Test một predicate cần giữ các điều kiện khác đúng

Khi test `orders:reader` không cấp read, fixture phải có issuer, audience, expiry, identity và AS delegate pass. Nếu test cũng sai audience, exception xảy ra trước mapping và suite không thực sự kiểm substring bug.

### 9.2. So tập authorities thay vì thứ tự List

Authorization dựa exact authority membership, nên `Set<String>` thường ổn định hơn `List`. Không dựa vào thứ tự iteration từ hash collections trừ khi business policy thật có thứ tự (thường không nên).

## 10. Negative unit tests cho issuer, audience và expiry

```java
// Các trích đoạn trong cùng package với fixture()/mapper() ở trên.
// Có thể nhập chúng vào test class đó.

@Test
void activeReadTokenWithBillingAudienceIsRejected() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("aud", List.of("billing-api"));
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_WRONG_AUD"));
}

@Test
void activeReadTokenWithWrongIssuerIsRejected() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("iss", "https://other-as.example.test");
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_WRONG_ISS"));
}

@Test
void expirationAtNowRejects() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("exp", NOW);
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_EXPIRED"));
}
```

Các test này giả định imports JUnit, Spring principal và `LinkedHashMap` từ class `OrdersAuthorityMappingIntrospectorTest`, không phải một file Java độc lập với imports đầy đủ. Khi chuyển thành code thật, giữ `Clock.fixed` để test `exp==now` deterministic; **không dùng `Thread.sleep`** để thử expiry.

### 10.1. Missing metadata khác malformed metadata

- `iss` null/missing/wrong type → reject nếu Orders contract yêu cầu.
- `aud` null/missing/Map không phải audience hợp lệ → reject.
- `exp` null/missing/expired/sai units → reject theo contract.
- `scope` null → **không grant**, có thể vẫn tạo authenticated principal nếu policy cho phép.
- `scope` Map/Collection chứa phần tử không phải String → reject.
- `client_id`/`sub` đều thiếu → reject khi principal identity required.

**RFC 7662 chỉ bắt buộc field `active` trong response**; các field trên có thể là required **theo Orders policy** nhưng không phải nghĩa vụ chung của AS theo RFC.

## 11. Test SecurityContext và rò quyền giữa requests

`Authentication.getAuthorities()` là tập quyền Spring dùng để authorize. Khi request A với token `T_WRITE` kết thúc rồi request B với `T_READ` đến, `SCOPE_orders:write` của A **không được tồn tại** trong context B.

### 11.1. Những lỗi cần ngăn

- Custom cache lưu mutable `Authentication` dùng chung cho nhiều requests.
- ThreadLocal SecurityContext bị thao tác bằng custom filter nhưng không clear.
- Async executor copy SecurityContext rồi dùng lại sai request.
- Test setup tái sử dụng mutable principal hoặc mock ở method khác.
- “Default user” fallback khi token invalid.
- Một RoleHierarchy/custom authority mapper thêm quyền qua naming không được phê duyệt.

### 11.2. Test requests nối tiếp và concurrent

```text
Request A: token write
Expected: SCOPE_orders:write (not read unless granted)

Request B: token read
Expected: SCOPE_orders:read (not write)

Request C: token inactive
Expected: no authenticated principal

Then repeat B and C on reused server threads and async jobs.
Never observe write authority in request B/C.
```

Spring Security thường quản lý SecurityContext lifecycle bằng filter, nhưng **custom code** có thể phá isolation. Test method security và bảo vệ side effects ở cùng lúc.

## 12. MockMvc `opaqueToken()` chỉ kiểm authorization với authority đã cho

Spring Security Test cung cấp `SecurityMockMvcRequestPostProcessors.opaqueToken()`, cho phép dựng `Authentication` synthetic trong MockMvc request.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Trong Spring-enabled MockMvc test với order/tenant fixture hợp lệ:
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

**Quan trọng:** `opaqueToken()` chèn Authentication từ test helper, không nhất thiết chạy `OpaqueTokenIntrospector`, không gọi AS HTTP và không xác minh active/issuer/audience/exp ở runtime. Nó kiểm **sử dụng authorities trong Spring authorization**, **không phải production authority mapping**.

### 12.1. Read vs write route

```java
// PSEUDOCODE: MockMvc, controller và domain fixtures đã cấu hình.
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:write"))))
    .andExpect(status().isOk());
```

**Cẩn thận CSRF:** POST 403 có thể do CSRF chứ không phải thiếu `SCOPE_orders:write`. Trong ứng dụng có CSRF protection, thêm test CSRF hợp lệ khi kiểm scope; không đơn giản tắt CSRF khắp app cho thuận test.

### 12.2. Helper attributes không tự chứng minh mapping runtime

```java
.with(opaqueToken().attributes(attrs ->
    attrs.put("scope", "orders:write")))
```

Đừng mặc định đoạn này tái hiện chính xác mapper production từ AS wire response. Khi test route policy, truyền explicit authorities; khi test **mapping thật**, sử dụng `Authorization: Bearer` qua AS-backed introspector và assert resulting Authentication.

### 12.3. `@WithMockUser` kiểm role rules, không kiểm OAuth scope mapping

`@WithMockUser(roles="ADMIN")` thường tạo UsernamePasswordAuthenticationToken với `ROLE_ADMIN`, không chứng minh bất kỳ AS scope nào. Nêu rõ mocked coverage trong test name và không dùng nó thay RFC 7662 HTTP test.

### 12.4. Negative control chống `permitAll`

Một request tới protected Orders endpoint **không có Authorization và không có `opaqueToken()` helper** phải bị từ chối. Nếu route vẫn 200, có thể filter chain/matcher không bảo vệ đúng; mọi helper-based test 200 trước đó không đủ giá trị.

## 13. Test với AS HTTP thật: mapping sau `active:true`

Một HTTP test đúng phải dùng **AS-backed delegate** để chứng minh `active:true` được parse và scope thực sự đi từ HTTP response vào authorities. Đừng chỉ mock `OpaqueTokenIntrospector` tại runtime, vì nó có thể che mất lỗi AS caller credentials, field types và active=false.

### 13.1. Request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_ORDERS_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>
```

Tại wire, `scope` thường là **String** phân cách bằng dấu cách ASCII theo RFC 7662; principal Java có thể normalize thành collection. Test phải bao phủ representation thực tế của AS và adapter version dự án.

### 13.2. AS active true

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42",
  "client_id": "orders-web",
  "exp": 1893456900
}
```

Expected sau delegate + Orders decorator:

```text
OAuth2AuthenticatedPrincipal name: user-42
getAuthorities(): [SCOPE_orders:read]
NOT present: SCOPE_orders:write
NOT present: ROLE_ADMIN
NOT present: SCOPE_payments:approve
```

### 13.3. Ví dụ test WireMock với actual HTTP delegate

API `NimbusOpaqueTokenIntrospector` được dùng ở một số bản Spring Security 6.x, nhưng có version được đánh dấu deprecated hoặc có implementation thay thế. **Kiểm Javadoc version thực**; đổi adapter không được bỏ tests về observable behavior.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import java.time.Instant;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

class AsScopeMappingHttpContractTest {

    @Test
    void asActiveReadScopeProducesReadNotWriteAuthority() {
        WireMockServer as = new WireMockServer(
            wireMockConfig().dynamicPort());
        as.start();
        try {
            long exp = Instant.now()
                .plusSeconds(300).getEpochSecond();

            String activeJson = """
                {
                  "active": true,
                  "iss": "https://auth.example.test",
                  "aud": ["orders-api"],
                  "scope": "orders:read",
                  "sub": "user-42",
                  "exp": %d
                }
                """.formatted(exp);

            as.stubFor(post(urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-read"))
                .willReturn(okJson(activeJson)));

            OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                    as.baseUrl() + "/introspect",
                    "orders-rs", "synthetic-secret");

            var mapper = new OrdersAuthorityMappingIntrospector(
                delegate,
                java.time.Clock.systemUTC(),
                "https://auth.example.test", "orders-api");

            var verified = mapper.introspect("synthetic-read");

            Set<String> authorities =
                verified.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .collect(Collectors.toSet());

            assertEquals(Set.of("SCOPE_orders:read"), authorities);

            as.verify(1, postRequestedFor(
                urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-read")));
        } finally {
            as.stop();
        }
    }
}
```

Test này dùng token test **synthetic** và AS stub qua HTTP loopback để kiểm protocol, không chứng minh production TLS. Trong bài test dài hạn, inject `Clock`/mốc `exp` được kiểm soát hoặc sử dụng `Instant.now().plusSeconds(...)` với khoảng đủ an toàn cho HTTP test ngắn. Đừng để token expiry fixture trôi tới quá khứ theo năm.

### 13.4. AS trả `active:false`

```json
{"active": false}
```

Một HTTP 200 chứa false phải khiến delegate **không trả authenticated principal**. Tùy Spring Security implementation, exception có thể là `BadOpaqueTokenException` hoặc loại `OAuth2AuthenticationException` phù hợp. Test **bản chất** (no authenticated principal/no authorization), không buộc mọi adapter version ném đúng một subclass nếu contract không hứa.

### 13.5. AS caller authentication là boundary riêng

Test request POST dùng RS caller identity đúng AS contract, thông thường Basic hoặc mTLS/private key JWT. Sai caller secret → AS HTTP 401; đó **không phải** chứng cứ token active=false có thẩm quyền. RS không được tự tạo principal từ token khi caller authentication fail.

### 13.6. Form encoding, TLS và SSRF

- Token có `+`, `&`, `=` phải được `application/x-www-form-urlencoded` đúng.
- Không gửi token trong URL query GET.
- AS endpoint đến từ trusted server config, không từ `X-Issuer`/`X-Introspection-URI` do client gửi.
- HTTPS/TLS peer certificate/hostname validation trong staging/production; loopback WireMock test không thay production TLS tests.
- Không log Bearer token hoặc Basic credentials.

## 14. Spring integration: Bearer header thật đi qua SecurityFilterChain

`with(opaqueToken())` rất hữu ích cho testing authorization nhưng bỏ qua mapping runtime. Một test **end-to-end trong ứng dụng** nên gửi `Authorization: Bearer synthetic-read` tới Orders, để Spring Security gọi AS test server, rồi route sử dụng authorities thực.

### 14.1. Luồng kiểm thử

```mermaid
sequenceDiagram
    autonumber
    participant TEST as MockMvc / SpringBootTest
    participant RS as Orders Resource Server
    participant AS as WireMock Test AS
    TEST->>RS: GET /api/orders/123 + Bearer synthetic-read
    RS->>AS: POST /introspect synthetic-read (RS caller auth)
    AS-->>RS: HTTP 200 active:true scope:orders:read
    RS->>RS: Verify issuer/aud/exp + map authority
    RS->>RS: hasAuthority(SCOPE_orders:read)
    RS->>RS: Tenant/order ownership
    RS-->>TEST: 200 allowed
    TEST->>AS: Verify one real AS introspection HTTP call
```

### 14.2. MockMvc fragment

```java
// @SpringBootTest + @AutoConfigureMockMvc, AS test server,
// real SecurityFilterChain/OrdersAuthorityMappingIntrospector,
// domain fixtures và CSRF policy phải được cấu hình.
// Không dùng .with(opaqueToken()) trong test này.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());
```

Không thể chỉ dán fragment vào một empty JUnit file và coi chạy được. Cần test configuration map AS test URL vào chính AS-backed delegate, controller/service domain fixtures, proper test context và test of request count. Assertions `200` chỉ đúng khi order 123 thực sự thuộc test user theo domain policy.

### 14.3. Làm sao chứng minh mapper **đã chạy**

- WireMock verify introspection POST với chính synthetic token đã gửi.
- Spy/counter tại `OrdersAuthorityMappingIntrospector` hoặc test-only audit hook xác nhận được gọi.
- Token `scope=orders:read` → GET pass, POST thiếu write deny.
- Thay AS response `scope=orders:reader` → GET deny dù token vẫn `active:true`.
- Thay AS response `aud=billing-api` → token reject tại RS.
- Thay AS response `active:false` → không có principal.
- Không token mà GET vẫn 200 → test bắt `permitAll`/matcher bug.

### 14.4. Authenticated vs authorized: 401 và 403

| Fixture | Authentication | Authorization GET Orders | Expected |
| --- | --- | --- | --- |
| Missing token | Không có credential | Không có | 401 |
| AS `active:false` | Bị từ chối | Không chạy | 401 |
| AS `active:true`, wrong aud | Bị từ chối theo RS policy | Không chạy | 401 (thông thường) |
| Active đúng aud/exp, no scope | Có principal không có read | Deny | 403 |
| Active đúng aud, `orders:read` | Có principal read | Allow nếu owner đúng | 200 |
| Active read gọi POST write | Có principal read | Deny | 403 |
| Active read nhưng wrong tenant | Có principal read | Domain deny | 403/404 theo policy |
| AS unavailable và cache miss | Chưa xác minh được | Không chạy | Fail closed; status theo exception handling |

**Cảnh báo CSRF:** một POST 403 có thể do CSRF, không chứng minh missing write scope. Để kiểm scope, phải đáp ứng CSRF nếu áp dụng và bảo đảm business policy khác pass.

## 15. Method security: `@PreAuthorize` cũng phải đúng authority

Không chỉ HTTP filter: quyền phải được áp trên service/method khi có `@EnableMethodSecurity`.

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrdersApplicationService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String readOrder(String orderId) {
        return "authorized-order-" + orderId;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void updateOrder(String orderId) {
        // Persist via domain service after ownership validation.
    }
}
```

Trong project, bật `@EnableMethodSecurity` trên configuration nếu dựa vào method-level security. Method security chỉ chạy khi method được gọi qua Spring-managed proxied bean (theo mode proxy phổ biến); **self-invocation** trong cùng object có thể bỏ qua advice.

### 15.1. Test qua Spring proxy

Test một controller gọi `OrdersApplicationService` bean thật với `opaqueToken().authorities(...)`:
- GET/read token → service `readOrder` allowed.
- POST/read token → `updateOrder` method denied, no side effect.
- POST/write token → scope check allowed, nhưng domain owner/tenant vẫn phải pass.
- Service gọi nội bộ `this.updateOrder(...)` không được coi đã đi qua method interceptor; hãy thiết kế/test transaction boundaries đúng.

### 15.2. Đừng nhầm `hasRole` với `hasAuthority`

`@PreAuthorize("hasRole('ADMIN')")` thường tìm `ROLE_ADMIN`. `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` tìm OAuth scope authority. Nếu custom `GrantedAuthorityDefaults` thay role prefix, tests phải phản ánh cấu hình đó; tránh suy rằng `hasRole("orders:read")` là đúng cho OAuth scope.

### 15.3. Method authorization và object ownership khác nhau

`readOrder(String orderId)` trong ví dụ chỉ kiểm scope; production cần domain permission check theo owner/tenant, không chỉ `SCOPE_orders:read`. Test route/method success nhưng wrong-owner order phải deny theo domain policy.

## 16. Role hierarchy, custom roles và privilege escalation

Spring Security có hỗ trợ RoleHierarchy và custom authority mapping. Một authority có thể **ngầm suy ra** authority khác qua role hierarchy, nên test không dừng ở `principal.getAuthorities()` khi app có hierarchical policy.

### 16.1. Case study role hierarchy sai

Giả sử cấu hình:

```text
ROLE_ADMIN > ROLE_USER
```

Đây có thể là business policy hợp lệ nếu `ROLE_ADMIN` được cấp từ nguồn đáng tin. Nhưng nếu code map **mọi token active** thành `ROLE_USER` rồi RoleHierarchy/custom authorization cho phép mọi user làm action đặc quyền, đó là lỗi thiết kế. Test:
- Token active nhưng scope thiếu → không tự có `ROLE_USER` nếu policy không cho.
- Token `scope=admin` không tự thành `ROLE_ADMIN` nếu AS–RS contract không định nghĩa mapping đó.
- Token tên client `admin-cli` không tự thành admin.
- RoleHierarchy không làm `SCOPE_orders:read` thành `SCOPE_orders:write` trừ khi policy ghi rõ và security review chấp nhận.

### 16.2. Nếu ứng dụng cần role mapping

Định nghĩa bảng rõ:

| Trusted source | Quyền mục tiêu | Validation |
| --- | --- | --- |
| AS scope `orders:read` | `SCOPE_orders:read` | Issuer/aud/expiry pass |
| AS scope `orders:write` | `SCOPE_orders:write` | Issuer/aud/expiry pass |
| Trusted internal RBAC grant (có version, TTL) | `ROLE_ORDERS_MANAGER` | Role source được verify, per-tenant |
| Untrusted `X-Role: ADMIN` | **Không authority** | Ignore/reject |
| AS attribute `username=admin` | **Không authority** | Username không phải grant |
| Unknown custom claim `roles` | **Không authority mặc định** | Chỉ dùng khi AS–RS contract rõ và có validator |

Nếu kết hợp AS scopes với Directory RBAC, **hai nguồn có freshness/revocation/invalidation khác nhau**. Test cached RBAC và cached active token riêng; không biến directory outage thành implicit admin.

## 17. Input fuzzing và malformed metadata

Các kiểu dữ liệu không hợp lệ phải không tạo quyền do ép kiểu tùy tiện.

| `scope` đầu vào sau delegate | Kỳ vọng |
| --- | --- |
| `null` | Rỗng hoặc reject theo RS policy, không grant |
| `""` | Rỗng |
| `"orders:read"` | Read |
| `"orders:read orders:write"` | Read + write |
| `"orders:read  orders:write"` | Được chấp nhận nếu AS–RS normalization cho phép multiple spaces |
| `"orders:reader"` | Không grant read |
| `"orders:read,orders:write"` | Không tự tách bằng comma |
| `"ORDERS:READ"` | Không tự lowercase |
| `"orders:read\torders:write"` | Reject nếu policy chỉ cho ASCII space separator |
| `List.of("orders:read","orders:write")` | Accept theo adapter collection contract |
| `List.of("orders:read", 123)` | Reject |
| `Map.of("scope", "orders:write")` | Reject |
| `true` hoặc `1` | Reject |
| `"admin"` | Không tạo `ROLE_ADMIN` |
| `"ROLE_ADMIN"` | Không tạo Spring `ROLE_ADMIN` |
| `"*"` | Không grant wildcard |
| `"orders:*"` | Không suy mọi Orders action nếu policy không có wildcard |
| 50.000 scope tokens | Reject/bound input và AS response size |
| Unicode confusable glyphs | Không normalize thành trusted scope bất ngờ |

### 17.1. Test malformed `scope` không được làm parser fail-open

```java
// PSEUDOCODE:
assertThrows(BadOpaqueTokenException.class, () ->
    mapper.introspect("T_BAD_SCOPE_TYPE"));

assertFalse(
    mappedAuthoritiesFor("T_UNRECOGNIZED_SCOPE")
        .contains("SCOPE_orders:write"));
```

Exception/empty authorities là hai choices tùy policy, nhưng **không có lựa chọn trả quyền mới**. Test AS field type limits và application parser input boundaries.

### 17.2. Tránh normalize “sáng tạo”

Đừng tự convert `"orders:read,orders:write"` thành hai scopes trừ khi AS–RS contract định nghĩa comma delimiter. Đừng thay `toLowerCase` cho signed scopes, hoặc bỏ punctuation tạo scope mới. Security-sensitive canonicalization cần đặc tả và test explicit.

## 18. AS HTTP errors: mapping không được chạy khi token chưa xác minh

Đây là kiểm thử liên kết **status validation** và **authority mapping**.

### 18.1. Kết quả AS

| AS response | Trạng thái xác minh | Authority mapping |
| --- | --- | --- |
| HTTP 200 + `active:true` | Candidate verified | Sau khi check RS context |
| HTTP 200 + `active:false` | Inactive | **Không map authorities** |
| HTTP 200 + `active:"true"` String | Protocol error | Không map |
| HTTP 200 missing `active` | Protocol error | Không map |
| HTTP 401 RS caller secret sai | Caller authentication failure | Không map |
| HTTP 403 caller không được introspect | Caller authorization failure | Không map |
| HTTP 429 Retry-After | AS overloaded | Không map từ response lỗi |
| HTTP 503/timeout | AS unavailable | Không cấp principal mới |
| TLS hostname mismatch | Transport trust failure | Không bỏ TLS check |
| JSON malformed/oversized | Response invalid | Reject/bound |

### 18.2. Không bao giờ viết “fallback authority”

```java
// SAI NGHIÊM TRỌNG:
try {
    return asDelegate.introspect(token);
} catch (Exception unavailable) {
    return principalWith("ROLE_USER"); // Fail-open.
}
```

Khi AS unavailable và không có **fresh cached evidence** cho phép theo policy, RS phải fail closed. Test cả HTTP status và **protected business side effect = 0**. Không che lỗi AS bằng cách tự tạo `SCOPE_orders:read`.

### 18.3. HTTP 401 và 403 tại protected API

- Missing/expired/revoked token hoặc wrong issuer/audience: thường **401** qua Bearer authentication entry point.
- Active token đúng context nhưng thiếu scope: thường **403**, `insufficient_scope` theo RFC 6750 khi phù hợp.
- Active đủ scope nhưng sai tenant/owner: 403 hoặc 404 theo data disclosure policy.
- AS unavailable: có thể là 503 qua custom exception handler, **không khẳng định default Spring luôn trả 503**.

## 19. Client Credentials và authority của workload

Token cấp theo `client_credentials` có thể mang `client_id=reports-worker`, không nhất thiết có human `sub`. Hệ thống có thể cấp `reports:export` cho workload theo đúng AS grant và audience, nhưng **không được tự gán `ROLE_USER`**.

### 19.1. Test profiles tách biệt

- User token Orders: verified issuer + subject + `orders:read`; route user-only cho phép nếu tenant/owner đúng.
- Workload token Reports: verified issuer + client ID + `reports:export`; route machine-only cho phép nếu workload policy đúng.
- Workload token cố gọi user-only Orders endpoint → deny dù active.
- User token cố gọi machine-only batch operation → deny nếu policy chỉ cho workload.
- Client ID string trùng subject user của issuer khác → không gộp identities.

### 19.2. Authority mapping theo grant profile nếu contract yêu cầu

Nếu cùng tên scope có semantics khác cho user và service account, mapping chỉ dựa trên scope string có thể quá rộng. Thiết kế **token profile** từ trusted AS metadata/contract, và test rằng:
```text
user + orders:write       => allowed on user workflow if policy passes
service + orders:write    => denied on user-only workflow
service + reports:export  => allowed on approved batch workflow
unknown profile           => denied / not granted
```

Đừng suy token type từ `sub` có/không một cách tùy tiện; AS có thể dùng `sub` cho workload token theo profile.

## 20. Nhiều Resource Server: Orders authority không dùng tại Billing

Đây là tình huống cốt lõi khi cùng AS cấp opaque token cho nhiều dịch vụ.

```mermaid
flowchart LR
    AS["Authorization Server"] --> O["Orders: aud orders-api"]
    AS --> B["Billing: aud billing-api"]
    AS --> R["Reports: aud reports-api"]
    O --> OA["SCOPE_orders:read/write"]
    B --> BA["SCOPE_payments:read/approve"]
    R --> RA["SCOPE_reports:read/export"]
```

*Các tên scope và audience trong sơ đồ là quy ước minh họa; authorization phải dựa trên metadata được AS xác minh.*

### 20.1. Test context isolation

- Token `aud=orders-api,scope=orders:read` → Orders có thể map, Billing phải reject.
- Token `aud=billing-api,scope=payments:approve` → Billing có thể map nếu policy/proof đạt; Orders reject.
- Token multi-audience → mỗi RS phải verify exact audience và resource-specific scope policy.
- Same token string từ issuer khác → không dùng cache/principal đã map ở issuer A.
- Cache key có issuer/AS caller/audience/policy profile; **không** dùng token-only map global.
- AS có thể trả metadata khác theo authenticated introspection caller, không share nguyên principal giữa Orders/Billing.

### 20.2. Test meta-data privacy

AS caller Orders có thể được thấy `sub`, Billing có thể chỉ được xem metadata giảm thiểu. Redis/central broker không được làm Billing đọc cached principal của Orders trái quyền. Test Redis ACL, namespace và caller-specific AS response contract.

### 20.3. Một scope name trùng ở hai RS không tự đồng nghĩa

Nếu hai RS cùng dùng `read`, một token `scope=read` vẫn cần **audience restriction** để tránh cross-resource substitution. Đừng dùng string `SCOPE_read` từ Orders làm phép thông hành của Billing nếu audience/trust context không đúng.

## 21. Sender-constrained tokens: mapping không thay DPoP/mTLS proof

Một token có thể `active:true` và có scope `payments:approve` nhưng **không được phép** dùng nếu không chứng minh possession:

- mTLS certificate-bound token có `cnf.x5t#S256`: so với client certificate thực sự đã verified trên request.
- DPoP-bound token có `cnf.jkt`: so với public-key thumbprint của DPoP proof, kiểm signature, `htm`, `htu`, `iat`, `jti` replay, `ath` và nonce nếu cần.

### 21.1. `OpaqueTokenIntrospector.introspect(String)` không biết current proof

Interface này chỉ nhận raw access token string; scope mapping có thể xảy ra mà **chưa** chứng minh certificate/DPoP proof của request hiện tại. Do đó:
1. Resource Server phải có verified sender-proof request filter/pipeline riêng nếu dùng bound tokens.
2. Đừng lưu `proof_verified=true` chung với cached token authorities để reuse cho requests khác.
3. Nếu chưa hỗ trợ bound profile, từ chối metadata có `cnf` như code ví dụ, không coi token là bearer không ràng buộc.
4. Test cache hit mà current proof sai vẫn reject.

### 21.2. mTLS AS caller khác mTLS-bound access token

RS có thể dùng mTLS để **gọi AS introspection**; đây là xác thực của RS caller, không chứng minh client đã trình đúng certificate khi dùng access token vào Billing. Test hai TLS connections/trust boundaries riêng.

## 22. Authority mapping và positive introspection cache

Khi RS cache verified `active:true` cùng scopes/authorities để giảm tải AS, cần test thêm **freshness**, **policy version** và **revocation**. Một authority đúng ở lần introspection trước **không phải chứng cứ quyền chưa bị thay đổi về sau**.

### 22.1. Cache metadata vs cache final decision

| Cache | Nguồn sự thật | Cửa sổ stale | Test |
| --- | --- | --- | --- |
| AS token-status/`active` evidence | AS | Từ cache fill tới deadline/revocation | TTL, exp, revoke |
| Scope/authorities projection | AS grants + RS mapping policy | Scope grant/policy có thể đổi | Policy version, invalidation |
| Tenant membership | Directory/identity service | User bị loại khỏi tenant | Membership freshness riêng |
| Object authorization | Domain store | Ownership/status thay đổi | Request-level domain checks |

Không nên cache `Authentication(ALLOW order-123)` như thể đó là token status. Một `SCOPE_orders:read` chỉ nói người dùng có loại quyền đọc, không tự nói họ được đọc **mọi order**.

### 22.2. TTL cap

Với positive active evidence:

\[
TTL_{\mathrm{effective}} \le
\max\left(0,\min\left(
TTL_{\mathrm{AS}}, TTL_{\mathrm{RS}},
TTL_{\mathrm{risk}}, exp-now-margin
\right)\right)
\]

Trong đó `TTL_AS` chỉ dùng khi AS contract thực sự cung cấp/cho phép; không tự invent. Nếu `exp` bắt buộc theo RS policy mà vắng mặt, không positive-cache vô hạn. `cacheUntil` phải là deadline **tuyệt đối**, không refresh khi read hit.

### 22.3. Test policy thay đổi

```text
t0: Policy v7 maps orders:read -> SCOPE_orders:read
t1: Token T verified by AS; principal cached until t0+5s
t2: Deploy policy v8 changes allowed scopes or role mapping
t3: A pod with policy v8 sees T

Expected:
  v8 must not trust v7 cached authorities without re-evaluation.
  Cache namespace/policy version must isolate old values.
  Authz rules for v8 must be tested on new and old pods.
```

Nếu cache lưu normalized scopes thay vì final authorities, RS vẫn phải remap theo policy hiện hành. Nếu cache lưu principal/authorities, phải version và invalidate khi chính sách đổi. **Không** dùng TTL dài để tránh lỗi cold misses trong rollout.

### 22.4. Test revoke/expiry

- AS revoke T → `active:false` ở lần introspection mới.
- Cached principal có thể stale trong TTL được duyệt; đo **revocation enforcement lag** từ revoke commit tới RS deny.
- Cache hết deadline + AS timeout → không phục vụ stale authorities.
- Redis L2 chuyển entry vào Caffeine L1 sát expiry → không reset TTL.
- Token `exp` đã qua → reject dù backend chưa evict.
- AS replica stale sau revoke → có thể trả `active:true` và refresh authority; phải có consistency/invalidation tests.
- Invalidation event xóa key rồi AS response cũ ghi lại → **stale-fill race**, test fencing/version nếu kiến trúc hỗ trợ.

### 22.5. Không dùng global cache token → authority

Orders và Billing có thể cùng AS nhưng audience/caller/policy khác. Cache key cần tách **issuer, introspection caller, audience, token profile và mapping policy version**, raw token được HMAC bằng key riêng; không log bearer hoặc HMAC fingerprint. Một cached `SCOPE_orders:read` **không** là bằng chứng cho Billing.

## 23. Kiểm thử cập nhật quyền khi AS thay đổi grant

Không phải mọi thay đổi quyền đều là token revoke:
- AS có thể thay `scope`/consent/grant theo trạng thái hoặc revoke token.
- Directory có thể thay membership tenant.
- Application đổi bảng ánh xạ scope/role.
- Domain policy đổi đối tượng thuộc quyền người dùng.

### 23.1. Thử nghiệm grant bị giảm

```text
AS at t0:
    T active=true, scopes=[orders:read,orders:write]
RS:
    authorities=[SCOPE_orders:read,SCOPE_orders:write]

AS at t1:
    T remains active, but AS policy revokes orders:write
RS after freshness boundary:
    expected authorities=[SCOPE_orders:read]
    POST requiring write must deny
```

**Lưu ý:** khả năng AS cập nhật grants của một access token đang active mà không revoke tùy implementation. Test này chỉ dùng khi AS contract hỗ trợ; nếu token scopes bất biến, security reaction đúng có thể là **revoke token + issue token mới**. Không viết assertion trái với token model của AS.

### 23.2. Test quyền từ Directory bị thu hồi

Nếu Spring custom mapper hợp nhất scopes từ AS với RBAC roles:
- Token active `orders:read` nhưng user bị gỡ `ROLE_ORDERS_MANAGER` → manager operation phải deny sau membership freshness bound.
- Directory outage → không giả lập manager role để tăng availability.
- User đổi tenant → không reuse cached membership của tenant trước.
- Các nguồn identity cần namespace theo issuer và tenant đã được xác minh.

### 23.3. Phân loại nguồn quyền để audit

```text
authority: SCOPE_orders:read
provenance: AS verified scope
validation: active + issuer + audience + exp
mapping policy: orders-v7

authority: ROLE_ORDERS_MANAGER
provenance: trusted internal RBAC
validation: subject + tenant + role source version
mapping policy: orders-rbac-v4
```

Đây là **audit concept**, không phải bắt buộc mọi `GrantedAuthority` giữ provenance bên trong String. Nếu cần minh bạch, giữ provenance ở protected audit metadata, không log full principal/PII.

## 24. Negative controls: chứng minh test thật sự bắt bug

Một test authority mapping đáng tin phải **thất bại khi mapper bị hỏng**. Các negative controls:

1. Đổi AS scope `orders:read` → `orders:reader`: GET phải deny.
2. Đổi `orders:write` → `payments:approve`: POST Orders phải deny.
3. Bỏ `aud=orders-api`: token phải reject theo Orders contract.
4. Bỏ `iss`: token phải reject nếu issuer field required.
5. Đặt `exp=now`: token phải reject trước mapping.
6. Đặt AS `active:false`: không được tạo principal.
7. Cho AS HTTP 503: không có fallback `SCOPE_orders:read`.
8. Gửi request không Bearer: protected endpoint deny.
9. Thêm `X-Role: ADMIN` client header: không tạo `ROLE_ADMIN`.
10. Xóa `@EnableMethodSecurity` (trên test branch) và kiểm method test có bắt được hay không.
11. Thay `hasAuthority("SCOPE_orders:write")` thành `permitAll` tạm trong mutation test: suite phải phát hiện.
12. Thêm một fake `ROLE_ADMIN` vào delegate principal: final Orders mapping không được copy.

### 24.1. Test tên “shouldMapReadScope” chưa đủ

Một assertion như:

```java
assertTrue(authorities.contains("SCOPE_orders:read"));
```

có thể pass dù mapper còn cấp `SCOPE_orders:write` và `ROLE_ADMIN`. Với test chính sách hạn chế quyền, ưu tiên:

```java
assertEquals(
    Set.of("SCOPE_orders:read"),
    authorities);
```

**Assert chính xác toàn bộ tập quyền** vừa phát hiện thiếu quyền vừa phát hiện thừa quyền. Trong test role hierarchy hay multi-source RBAC, tập mong đợi cần bao gồm **chính xác các nguồn đã được kiểm**.

### 24.2. Mutation testing có giá trị

Cố tình vô hiệu một validator trong branch test:
- issuer check;
- audience check;
- expiry check;
- scope allowlist;
- method-security annotation.

Nếu suite vẫn xanh, đó là **lỗ hổng test coverage** dù line coverage rất cao. Mutation chỉ ở test environment; không đưa code bị vô hiệu hóa lên production.

## 25. Property-based và fuzz testing authority mapper

Ngoài các ví dụ cụ thể, mapper có những **tính chất toán học hữu ích** cho property-based tests.

### 25.1. No elevation

Với một trust context hợp lệ, gọi `G` là tập verified AS scopes và `A` là tập authorities sau mapping. Nếu policy chỉ cho `orders:read`/`orders:write`:

\[
A \subseteq \{
\text{SCOPE\_orders:read},
\text{SCOPE\_orders:write}
\}
\]

Không có `ROLE_ADMIN`, `SCOPE_payments:approve` hoặc authority bắt nguồn từ user-supplied header.

### 25.2. Exact scope preservation

Với `f(G)=\{SCOPE\_s \mid s \in G \cap Allowlist\}`, các tính chất:

- `f(∅)=∅`.
- `f({orders:reader})=∅`.
- `f({orders:read})={SCOPE_orders:read}`.
- `f({orders:read,orders:read})` không tạo hai grants khác nhau.
- `f(G ∪ {unrelated}) = f(G)` khi unrelated không thuộc allowlist.
- `G1 ⊆ G2 ⇒ f(G1) ⊆ f(G2)` nếu policy cố định, không thêm deny/role-hierarchy semantics.

Đây là mô hình riêng cho **scope-only allowlist mapper**. Nếu policy có explicit deny hoặc ABAC rule đặc biệt, quan hệ đơn điệu có thể không còn, nên test theo semantics đã định nghĩa thay vì áp một tính chất sai.

### 25.3. Sinh dữ liệu xấu

Property-based generators nên tạo:
- Strings có prefix gần `orders:read`;
- case permutations;
- tabs/newlines/dấu phẩy và Unicode confusables;
- scope Collections lẫn số/Map/null;
- arrays có hàng nghìn phần tử;
- issuer/audience random/missing/sai type;
- exp seconds/milliseconds/overflow;
- subject/client ID quá dài;
- concurrency 100 requests khác nhau;
- malformed AS JSON.

Giới hạn input size/time của generator để test không tự tạo memory DoS. Mọi malformed data **không được tạo elevated authorities**.

### 25.4. Metamorphic tests

Thay thứ tự scopes trong chuỗi `orders:write orders:read` → set authorities không đổi. Thêm scope ngoài allowlist → Orders privileges không đổi. Thay AS caller/issuer/audience context → request phải validate lại, không được reuse principal của context cũ.

## 26. Concurrency, context isolation và test flakiness

### 26.1. SecurityContext không được rò qua threads

Nếu dùng custom async executor hoặc lưu `SecurityContext` vào ThreadLocal thủ công, test nhiều requests/trên reused threads:
- request A có `SCOPE_orders:write`;
- request B chỉ có `SCOPE_orders:read`;
- request C inactive/không token.

Không bao giờ thấy write authority của A ở B hoặc C. Spring Security filter chain thường clear context, nhưng custom code vẫn có thể làm rò.

### 26.2. Mock scope fixtures phải immutable

Các test chạy song song không nên cùng sửa mutable `Map<String,Object>` hoặc `List<GrantedAuthority>` của shared principal. Tạo fixtures mới mỗi test, tránh cache static `SecurityContextHolder`. Dọn state trong `@AfterEach` nếu có gán SecurityContext thủ công.

### 26.3. Clock và expiry

Dùng `Clock.fixed`/controllable ticker thay `Thread.sleep` dài. Test `now==exp`, `now>exp`, `exp` thiếu và expired cache separately. HTTP contract tests có thể dùng `Instant.now().plusSeconds(300)` trong test ngắn nhưng vẫn phải kiểm timezone/clock skew cho production policy.

### 26.4. Mappings và concurrency

Mapper nên stateless hoặc chỉ dùng immutable configuration. Đừng thay `expectedAudience`/allowlist fields từ HTTP request rồi reuse singleton bean; điều đó có thể làm request A cấp authority theo policy của B.

### 26.5. Load/test capacity

Khi nhiều random opaque tokens được gửi, cache miss tỷ lệ cao và AS bị overload; test admission, rate limits, AS caller quotas, bounded retries và max in-flight. **Đừng giải quyết overload bằng cách cho token không xác minh được nhận default authority**.

## 27. Privacy và telemetry khi test mapping

Các trường metadata có thể nhạy cảm: `sub`, `client_id`, `username`, `jti`, `scope`, tenant IDs và `cnf`. Test harness không được tạo data leak mới.

### 27.1. Không log raw token hoặc full Authentication

Tránh:
- Raw `Authorization: Bearer ...`.
- Introspection POST body `token=...`.
- `Authorization: Basic ...` của AS caller.
- Full `OAuth2AuthenticatedPrincipal`.
- HMAC fingerprint token làm metric label.
- DPoP proof/jti hoặc certificate body trong logs.
- AS error stack trace dump full HTTP headers.
- Redis key/value chứa raw token/PII.

### 27.2. Safe event log

```json
{
  "event": "oauth.authority_mapping",
  "resource_server": "orders",
  "result": "mapped",
  "authority_count": 1,
  "policy_version": "orders-v7",
  "source": "as_introspection",
  "request_id": "req-618"
}
```

Không log exact token/session/subject ID vào high-cardinality metrics; nếu cần audit identity cho sự cố, dùng **protected audit store** với retention/access policy.

### 27.3. Metrics

| Metric ví dụ | Labels an toàn | Mục đích |
| --- | --- | --- |
| `oauth_authority_mapping_total` | RS, policy, outcome | Success/reject |
| `oauth_authority_mapping_reject_total` | RS, reason enum | Missing/scope type/context errors |
| `oauth_as_introspection_total` | AS alias, caller alias, verdict category | Active/inactive/error |
| `oauth_as_introspection_latency_seconds` | AS alias, RS | p95/p99 |
| `oauth_scope_denied_total` | Route group | Insufficient authority |
| `oauth_domain_denied_total` | Resource group | Owner/tenant checks |
| `oauth_sender_proof_denied_total` | Proof type/reason | mTLS/DPoP mismatch |
| `oauth_cache_stale_rejected_total` | RS, tier | TTL/exp enforcement |
| `oauth_revoke_lag_seconds` | Region, RS | Revoke commit → deny |
| `oauth_introspection_inflight` | RS | AS load |

### 27.4. Test redaction

Dùng synthetic marker `SYNTHETIC_TEST_BEARER_MARKER` (không phải production token) gửi qua test AS/RS rồi kiểm log/CI artifact **không chứa marker**. Không in full logs chứa secret vào stdout khi test fail; báo safe file path/reason để nhóm điều tra có quyền.

## 28. Ma trận 80 tình huống kiểm thử authority mapping

Bảng này là **test requirements cần triển khai**, không có nghĩa đã chạy 80 automated tests. Khi đưa vào CI, mỗi ID cần tên test, tầng kiểm (unit/contract/MockMvc/E2E/chaos), expected, actual, owner và evidence. Các ca trong cùng bảng nên dùng synthetic tokens và fixtures cố định.

| # | Tình huống kiểm thử | Assertion bắt buộc |
| ---: | --- | --- |
| 1 | AS `active:true`, Orders scope `orders:read` | Chỉ `SCOPE_orders:read` |
| 2 | AS `active:true`, Orders scope `orders:write` | Chỉ `SCOPE_orders:write` |
| 3 | AS `active:true`, cả read và write | Đúng hai authorities |
| 4 | `orders:read` lặp lại hai lần | Set authority không thêm đặc quyền |
| 5 | Thứ tự scope read/write đảo | Kết quả quyền không đổi |
| 6 | `orders:reader` | Không grant read |
| 7 | `orders:read-extra` | Không grant read |
| 8 | `ORDERS:READ` | Không tự lowercase thành read |
| 9 | `orders:read,orders:write` | Không tự tách comma |
| 10 | `orders:read` cộng `payments:approve` | Không map payment quyền cho Orders |
| 11 | Scope missing `null` | Không default read/write |
| 12 | Scope empty `""` | Không grant authority |
| 13 | Scope chỉ có whitespace | Không grant và xử lý theo parser policy |
| 14 | Scope chứa tab/newline delimiter | Reject nếu Orders contract chỉ ASCII spaces |
| 15 | Scope String chuẩn RFC 7662 | Parse thành các scope tokens |
| 16 | Scope Collection từ AS adapter | Parse theo adapter contract |
| 17 | Scope Collection chứa Integer | Reject malformed |
| 18 | Scope là Map/Object | Reject |
| 19 | Scope là Boolean | Reject |
| 20 | Scope rất dài/hàng nghìn phần tử | Giới hạn input; không tăng quyền |
| 21 | Scope chứa Unicode confusable | Không normalize thành trusted scope |
| 22 | Scope `ROLE_ADMIN` | Không tạo Spring `ROLE_ADMIN` |
| 23 | Scope `admin` | Không tự tạo `ROLE_ADMIN` |
| 24 | Scope `orders:*` | Không suy write khi wildcard không được định nghĩa |
| 25 | Delegate principal có `ROLE_ADMIN` | Mapper không copy ngoài allowlist |
| 26 | Delegate có `SCOPE_payments:approve` | Không copy sang Orders |
| 27 | Client gửi `X-Role: ADMIN` | Header không cấp authority |
| 28 | Client gửi `X-Scopes: orders:write` | Không dùng như AS scope |
| 29 | Token active đúng issuer | Có thể map sau các checks khác |
| 30 | Token active wrong issuer | Reject trước mapping |
| 31 | `iss` missing khi contract bắt buộc | Reject |
| 32 | Same token string ở hai AS contexts | Không cross-issuer principal/cache |
| 33 | Token active đúng `aud=orders-api` | Eligible cho Orders mapping |
| 34 | Token active chỉ `aud=billing-api` | Reject Orders |
| 35 | `aud` Collection chứa Orders | Exact audience membership |
| 36 | `aud` missing/sai type | Reject theo Orders contract |
| 37 | Multi-audience token | Kiểm contract và scope từng RS |
| 38 | Scope Orders đúng nhưng audience Billing | Không cấp Orders principal |
| 39 | `exp` tương lai | Eligible nếu checks khác đạt |
| 40 | `exp==now` | Reject |
| 41 | `exp` quá khứ | Reject |
| 42 | `exp` missing theo Orders contract | Reject |
| 43 | `exp` Unix seconds ở AS wire | Normalize đúng |
| 44 | `exp` milliseconds hiểu như seconds | Test phát hiện |
| 45 | `exp` sai kiểu String/Map | Reject contract |
| 46 | `nbf` tương lai ở profile yêu cầu nbf | Reject |
| 47 | AS HTTP 200 `active:true` | Verified candidate được map |
| 48 | AS HTTP 200 `active:false` | Không authenticated principal |
| 49 | AS HTTP 200 missing `active` | Reject protocol |
| 50 | AS HTTP 200 `active:"true"` String | Reject |
| 51 | AS HTTP 401 caller credentials sai | Không map authorities |
| 52 | AS HTTP 403 caller không được introspect | Không map/không rò metadata |
| 53 | AS HTTP 429 | Không tạo authority từ lỗi |
| 54 | AS HTTP 503/timeout | Fail closed nếu thiếu fresh evidence |
| 55 | AS malformed JSON | Không tạo principal |
| 56 | AS TLS peer hostname sai | Reject transport |
| 57 | AS redirect tới host không tin | Không gửi token/secret |
| 58 | Request HTTP form encoding có ký tự `+&=` | Gửi token đúng chuẩn |
| 59 | Client header `X-Issuer` chọn AS | Không SSRF/token exfiltration |
| 60 | MockMvc `opaqueToken().authorities(read)` | GET read policy pass nếu owner đúng |
| 61 | MockMvc read scope gọi POST write | 403 do missing authority (CSRF đúng) |
| 62 | MockMvc write scope gọi POST write | Scope check pass, domain policy vẫn chạy |
| 63 | `with(opaqueToken())` pass nhưng AS không gọi | Không claim introspection coverage |
| 64 | `@WithMockUser` pass nhưng mapper bị bypass | Không claim OAuth scope mapping |
| 65 | Real Bearer header + AS active read | Mapper chạy và đúng authorities |
| 66 | Real Bearer header + AS inactive | Protected route 401/no side effect |
| 67 | Missing Bearer header trên protected route | 401, phát hiện `permitAll` |
| 68 | HTTP 403 do CSRF | Không nhầm missing scope |
| 69 | Method `@PreAuthorize(read)` với read token | Cho gọi method nếu proxy active |
| 70 | Method `@PreAuthorize(write)` với read token | Deny và no write side effect |
| 71 | Self-invocation bypass method advice | Regression test phát hiện |
| 72 | Token có authority đúng nhưng wrong tenant | Domain authorization deny |
| 73 | Workload Client Credentials token vào user-only route | Reject theo token profile |
| 74 | User token vào workload-only route | Reject theo token profile |
| 75 | mTLS-bound token có certificate sai | Request-level proof reject |
| 76 | DPoP-bound token proof `ath` sai/replayed `jti` | Request-level proof reject |
| 77 | Cached scope policy v7 được dùng sau v8 rollout | Không reuse stale mapped authorities |
| 78 | Cache expires/AS down hoặc revoked | Không tạo authority từ stale evidence |
| 79 | Hai requests write rồi read trên reused thread | Không leak write authority |
| 80 | Logs/metrics/CI chứa raw bearer/HMAC fingerprint | Privacy test fail |

### 28.1. Ưu tiên release gates

**P0 (bắt buộc trước release):** active true/false, exact scope mapping, no elevation, issuer/audience/exp, protected route không token, real Bearer test, AS unavailable fail-closed và no credentials leak.

**P1 theo hệ thống:** method security/role hierarchy, workload profile, cross-RS isolation, cache policy version/revocation, DPoP/mTLS proof, concurrency và AS caller privacy.

**P2 mở rộng:** property-based fuzzing lớn, multi-region fault injection, load/stress, mutation testing và deep observability. Với API payment/high-risk, một số P1/P2 sẽ trở thành blocking P0 theo security policy.

### 28.2. Test matrix không có nghĩa tests đã chạy

Mỗi ID cần trạng thái `NOT_IMPLEMENTED`, `PASS` hoặc `FAIL` dựa trên **test execution evidence**. Bản Markdown là tài liệu hướng dẫn, không thay output CI hoặc chứng nhận chất lượng production.

### 28.3. Chính xác điều kiện gây deny

Một 403 ở POST có thể do CSRF, scope thiếu hoặc domain policy. Unit scope mapper test nên assert exact Set; HTTP test scope phải giữ CSRF và object owner hợp lệ; domain test phải có scope đúng nhưng owner sai. Nếu không, bộ test có thể “xanh” dù mapper không chạy.

## 29. Gherkin: scope được ánh xạ đúng, quyền thừa bị chặn

```gherkin
Feature: Spring Security authority mapping từ opaque token introspection

  Scenario: Orders read token chỉ có read authority
    Given AS xác minh token T active cho orders-api
    And AS trả scope orders:read, issuer đúng, expiry tương lai
    When Spring Security introspect T qua Bearer request thật
    Then Authentication có đúng SCOPE_orders:read
    And Authentication không có SCOPE_orders:write
    And Authentication không có ROLE_ADMIN

  Scenario: Scope gần giống không được tạo read authority
    Given AS xác minh T active với scope orders:reader
    And T có issuer, audience, expiry hợp lệ
    When RS map authorities
    Then RS không tạo SCOPE_orders:read
    And GET Orders endpoint yêu cầu read phải bị từ chối

  Scenario: Unknown scope không thay privilege của Orders
    Given T active có scope payments:approve
    And audience vẫn là orders-api để isolate scope check
    When RS map verified scopes theo Orders policy
    Then RS không tạo SCOPE_orders:write
    And RS không tạo ROLE_ADMIN

  Scenario: Active token sai audience bị chặn trước mapping
    Given AS trả active true và scope orders:read cho T
    And aud chỉ có billing-api
    When T đến Orders API
    Then Orders từ chối credential
    And không tạo Orders authorities

  Scenario: Missing scope không tự cấp quyền
    Given AS trả active true và không có scope
    And issuer, audience, expiry vẫn hợp lệ
    When Orders xử lý T
    Then không có SCOPE_orders:read hay SCOPE_orders:write
    And route yêu cầu read bị deny

  Scenario: Token active false không thể tạo principal
    Given AS HTTP 200 trả active false
    When client gọi protected Orders endpoint với T
    Then không có authenticated principal
    And handler nghiệp vụ không chạy

  Scenario: AS đang down không được cấp default role
    Given AS trả HTTP 503
    And không có fresh token evidence trong cache
    When client gửi T với Authorization Bearer
    Then RS không tạo ROLE_USER hoặc SCOPE_orders:read
    And protected operation không chạy

  Scenario: MockMvc opaqueToken helper không kiểm AS mapping
    Given test sử dụng opaqueToken post processor có SCOPE_orders:read
    When route GET Orders được chấp nhận
    Then kết quả chỉ chứng minh route authorization với synthetic authority
    And suite riêng vẫn kiểm Bearer HTTP và AS introspection thật

  Scenario: Method security chặn write khi chỉ có read scope
    Given token T chỉ có SCOPE_orders:read
    And Spring method security đã được bật
    When request đi qua service có PreAuthorize yêu cầu SCOPE_orders:write
    Then method call bị từ chối
    And không có DB write

  Scenario: Read scope không cho đọc order của tenant khác
    Given AS active và T có SCOPE_orders:read
    And order 123 thuộc tenant không hợp lệ với subject T
    When client gọi GET /api/orders/123
    Then domain authorization từ chối
    And không trả dữ liệu order

  Scenario: Bound token không thể bỏ request proof
    Given AS trả active true với scope payments:approve và cnf metadata
    And current request thiếu mTLS certificate hoặc DPoP proof hợp lệ
    When Billing xử lý token
    Then sender-proof verifier từ chối
    And cached scope authority không làm request được chấp nhận

  Scenario: Cache policy version đổi không tạo quyền cũ
    Given positive token cache chứa authorities đã map ở policy orders-v7
    And Orders đã triển khai policy orders-v8
    When T đến Orders v8
    Then RS không reuse cached authorities v7 trái policy hiện hành
    And T được revalidate hoặc remap an toàn

  Scenario: Không rò quyền từ request trước
    Given request A đã được cấp SCOPE_orders:write
    When request B với token chỉ có orders:read chạy trên reused thread
    Then request B không có SCOPE_orders:write
    And current Authentication chỉ thuộc request B

  Scenario: Log không chứa token hoặc principal đầy đủ
    Given client gửi synthetic access token marker
    When AS và RS xác minh scope và cấp đúng authority
    Then logs và metrics chỉ ghi safe outcome/route/policy
    And không chứa raw token, caller secret hoặc full principal
```

Các scenarios trên **chưa phải executable tests** nếu chưa có step definitions, AS stub/test instance, Spring context, fixtures, clock control và assertions. Khi chuyển thành automated tests, ghi rõ mô tả “scope input” bắt nguồn từ **verified AS response** hay chỉ từ mock principal.

## 30. Case study: Orders / Billing / Reports

**Hệ thống giả định:**
- AS tại `https://auth.example.test` hỗ trợ RFC 7662 và RFC 7009.
- Orders API: audience `orders-api`; scopes `orders:read`/`orders:write`.
- Billing API: audience `billing-api`; scopes `payments:read`/`payments:approve`; approval endpoint yêu cầu bound token.
- Reports API: audience `reports-api`; scopes `reports:read`/`reports:export`; Client Credentials workload profile.
- Mỗi RS có introspection caller identity, policy version và schema riêng.

### 30.1. A — Orders user token read

AS trả `active:true`, issuer đúng, audience Orders, `scope=orders:read`, exp tương lai. Mapper tạo **chỉ `SCOPE_orders:read`**; GET order thuộc tenant của user mới pass. Nếu request muốn POST write, deny.

**Test oracles:** AS HTTP response, resulting `GrantedAuthority` Set, HTTP authorization và domain ownership. Không chỉ assert GET 200.

### 30.2. B — Read scope gần giống

Token active có `scope=orders:reader`. Nếu mapper dùng `String.contains("orders:read")`, GET có thể pass sai. Unit test exact equality, real AS Bearer test và negative control phải bắt được lỗi này.

### 30.3. C — Billing token được gửi Orders

Token có `aud=billing-api` và `scope=payments:approve`. Orders reject trước mapping, ngay cả nếu AS trả `active:true`. Không dùng shared cache `token→principal` khiến `SCOPE_payments:approve` bị hiểu thành Orders permissions.

### 30.4. D — Scope thay đổi nhưng cache cũ

AS hoặc role policy rút `orders:write`; Orders một pod còn cached principal từ version v7. Test cache version/TTL/revocation lag; write must deny sau permitted freshness boundary. Nếu AS token scopes immutable, revoke token và cấp token mới theo model, không giả định AS sửa scope live được.

### 30.5. E — Billing bound approval

AS trả `active:true, scope=payments:approve` và `cnf`. Billing phải kiểm certificate/proof trên **request hiện tại**, không chỉ map `SCOPE_payments:approve` từ cached metadata rồi thực hiện payout. Test missing/cert mismatch/DPoP replay và no-payment-side-effect.

### 30.6. F — Reports workload token

Reports batch có `client_id=reports-worker`, `scope=reports:export`. Token không tự có human `ROLE_USER`. Mapper theo Reports profile cho phép `SCOPE_reports:export`, nhưng user-only routes không được accept token máy nếu policy không cho.

### 30.7. G — AS outage

AS HTTP 503 và không có fresh verified cache. Không tạo principal có `ROLE_USER` hoặc default `SCOPE_*`. Fail closed và không có side effects; audit `as_unavailable` khác `active:false`.

### 30.8. Acceptance criteria

- Verified scope ánh xạ chính xác và không tự cấp thêm authorities.
- Issuer/audience/exp/profile được kiểm trước mapping.
- AS `active:false`/unavailable không tạo Authentication thành công.
- HTTP và method security tiêu thụ chính xác `SCOPE_*`.
- Domain tenant/object permission độc lập.
- Không cross-RS authority/cached principal reuse sai.
- Cache expiry/policy version/revoke lag đáp ứng risk SLO.
- mTLS/DPoP proof không bị bypass.
- Không lộ token/PII/caller credential trong telemetry.
- Unit, HTTP contract và real Bearer E2E tests có evidence đúng phạm vi.

## 31. Anti-patterns khi kiểm authority mapping

| Anti-pattern | Vì sao nguy hiểm | Test/biện pháp |
| --- | --- | --- |
| Chỉ assert authority mong muốn **có mặt** | Có thể còn authority thừa | Assert exact Set |
| Dùng `String.contains("orders:read")` | `orders:reader` cũng match | Exact scope tokens |
| Tự lowercase tất cả scope | Gộp grants khác semantics | Case-sensitive match |
| Tách scope bằng comma tùy tiện | Tạo grants AS không cấp | Contract-specific parser |
| Scope `admin` tự thành `ROLE_ADMIN` | Nâng quyền | Explicit verified RBAC mapping |
| Token `active:true` auto thành `ROLE_USER` | Cấp quyền không có grant | Không implicit roles |
| Copy all `getAuthorities()` từ untrusted delegate | Role injection | RS allowlist/projection |
| Email/username chứa “admin” tạo role | Attribute spoofing | Grant source verification |
| Lấy `X-Roles`/`X-Scopes` từ client | Untrusted input | Ignore/reject |
| `client_id` được coi human `sub` | Identity confusion | Profile-aware mapping |
| Workload token auto được `ROLE_USER` | Machine→user privilege confusion | Workload policy |
| Coi `hasRole("orders:read")` bằng `hasAuthority("SCOPE_orders:read")` | Sai prefix | Test Spring authorization semantics |
| RoleHierarchy làm write được suy từ read | Privilege escalation | Hierarchy policy review + tests |
| Bỏ issuer validation | Cross-AS substitution | Trusted issuer check |
| Bỏ audience validation | Cross-RS substitution | Exact aud check |
| Bỏ expiry check | Expired token accepted | Fixed-clock boundary test |
| HTTP 200 introspection coi active | 200 có thể `active:false` | Boolean active test |
| AS 503 map thành default read authority | Fail-open | Fail closed |
| Fake introspector production trả principal tùy token | Authentication bypass | Runtime AS-backed delegate |
| `with(opaqueToken())` được gọi “AS integration test” | Bỏ qua introspection | Real Bearer HTTP test |
| `@WithMockUser` được gọi “scope mapping test” | Mock roles không từ AS | Test đúng phạm vi |
| Route `permitAll` nên mock test luôn xanh | Không kiểm auth | Negative no-token test |
| HTTP 403 do CSRF được gọi scope denial | False test confidence | Isolate CSRF/scope |
| `@PreAuthorize` test gọi self-invocation | Method advice có thể không chạy | Proxy-aware service test |
| Chỉ kiểm controller, bỏ method policy | Defense layer thiếu | Method-security integration |
| Cached authorities không gắn policy version | V7 grants dùng ở v8 | Invalidation/remapping |
| Cache active TTL vô hạn | Revoke/expiry bypass | Absolute freshness |
| Redis cache token-only shared across RS | Cross-audience authorities | Scoped HMAC key/ACL |
| Cached `proof_verified` tái dùng | DPoP/mTLS bypass | Proof mỗi request |
| SecurityContext không clear trong async code | Authority leak cross-request | Concurrency tests |
| Log full Authentication/principal | Token/PII leak | Minimal safe telemetry |
| HMAC token fingerprint dùng metric label | Correlation/high cardinality | Safe enum labels |
| Không test `active:false` | Fake delegates không bị phát hiện | AS contract negative |
| Retry token inactive liên tục | AS load amplification | No retry verified inactive |
| Token spraying không có limits | AS resource exhaustion | Rate/in-flight budgets |
| Chỉ đếm code coverage | Trust boundaries không được test | Mutation/contract/chaos |
| Không có SLA cho revoke/role update | Unknown stale privilege window | End-to-end measurement |

### 31.1. Quy tắc review

Khi review một mapper custom, hỏi ba câu trước:

1. **Authority này xuất phát từ đâu?** Nếu không chứng minh được provenance là AS scope hoặc trusted role source, đừng grant.
2. **Nó dùng được trong context nào?** Issuer, audience, RS caller, token profile, tenant và mapping version phải được xác định.
3. **Nó còn fresh không?** Token expiry, AS revoke, cache deadline, role/membership changes và policy rollout có thể làm một authority trước đây đúng trở nên stale.

## 32. Đưa authority-mapping tests vào CI/CD

### 32.1. Tier 1 — Unit tests trên từng commit

Chạy:

1. Input scope String/Collection, exact matches và near-matches.
2. Không default authority khi missing scope.
3. Không copy role ngoài allowlist từ delegate.
4. Issuer/audience/exp/type/identity validations.
5. Cache TTL pure functions và key namespace nếu có.
6. Property-based no-elevation và input bounds.
7. Deterministic clock, không phụ thuộc test order.

**Mục tiêu:** nhanh, ổn định và đủ failure message để điều tra.

### 32.2. Tier 2 — Spring Security/AS integration trên pull request

Chạy:

1. AS HTTP `active:true/false` contract, caller credentials.
2. RFC 7662 POST form encoding, AS 401/403/429/503/timeout.
3. Real Bearer header → introspector → mapped authority.
4. Spring `hasAuthority` GET/POST, 401/403.
5. `@PreAuthorize` và self-invocation guard khi dùng method security.
6. Negative controls không token, wrong audience, malformed scope, extra role.
7. Cache TTL/caller/audience/policy version tests khi có cache.
8. Redaction và CI artifact secret scanning.

**Không** chỉ dùng `opaqueToken()` và gọi cả suite là integration. Helper-based tests vẫn hữu ích, nhưng cần một nhóm đi qua AS-backed delegate thật.

### 32.3. Tier 3 — Staging E2E/chaos theo risk

- Test AS issuance và revoke thật trong test environment.
- Đo revoke→RS deny, role/membership changes.
- Nhiều RS/regions và AS replica stale scenarios.
- DPoP/mTLS proof validation khi profile yêu cầu.
- AS/Redis down, token spraying, single-flight load.
- Cache/policy version/role hierarchy upgrade regression.
- HTTP/TLS/proxy header spoofing tests.
- Monitoring/privacy contract: no raw token, safe outcomes.

### 32.4. Test isolation và secrets

- Test-only AS caller credentials từ secret manager/test env.
- Synthetic tokens mới, không reuse production token.
- Clock controlled, HTTP test ports dynamic, Redis namespace per run.
- Clean `SecurityContext` trong tests có manual injection.
- Không để WireMock trả `active:true` mặc định cho mọi token.
- Không dump introspection POST body vào CI artifacts khi fail.
- Không fault-inject production AS/Redis khi chưa có quy trình được phê duyệt.
- CI result `PASS` chỉ ghi sau khi tests chạy; coverage không có thì `NOT_COVERED`.

## 33. Runbook khi báo cáo quyền bị cấp sai

### 33.1. Triệu chứng thường gặp

- Token chỉ có `orders:read` nhưng thực hiện POST write.
- Token `scope=orders:reader` vẫn đọc Orders.
- Billing token được dùng tại Orders.
- Token inactive/expired vẫn có `SCOPE_orders:write`.
- AS 503 nhưng app tự cấp `ROLE_USER`.
- Workload token trở thành human principal.
- Request B nhận `ROLE_ADMIN` hoặc `SCOPE_orders:write` từ request A.
- Policy đã đổi nhưng cache còn authorities của version cũ.
- DPoP/mTLS token vẫn được chấp nhận khi current proof sai.

### 33.2. Điều tra có thứ tự

1. Xác định route/method, RS, policy version, region, thời điểm bằng identifiers an toàn; **không yêu cầu bearer token thật trong ticket/chat**.
2. Xem `SecurityFilterChain` ordering/`securityMatcher`, `permitAll` và default-deny.
3. Kiểm AS trusted endpoint, caller identity, HTTP `active` response và metadata projection.
4. Kiểm issuer/audience/exp/token profile trước mapping.
5. Kiểm normalized scopes và exact GrantedAuthority Set; không log full token/PII.
6. Kiểm custom mapper, RoleHierarchy, `GrantedAuthorityDefaults`, AuthenticationProvider, converter và test-only beans.
7. Kiểm `@EnableMethodSecurity`, proxy/self-invocation và method annotations.
8. Kiểm tenant/object ownership/ABAC từ domain store.
9. Kiểm cache `verifiedAt/cacheUntil`, policy version, AS replica consistency và revocation event delivery.
10. Nếu bound token, kiểm proof/certificate của **current request**, không cached flag.
11. Tái hiện với synthetic AS test token và exact expected authorities.
12. Đo blast radius, revoke/disable token/grant/role khi cần và lưu audit timeline đã redact.

### 33.3. Khắc phục không hạ security

- Rút lại role/permission sai ở nguồn có thẩm quyền và invalidate cache/role projections có liên quan.
- Nếu token bị compromise/revoked, thao tác qua AS authoritative revocation.
- Nếu positive cache stale, xem xét giảm/tắt TTL cho resource bị ảnh hưởng **kèm capacity check của AS**.
- Không thay lỗi AS thành fallback success principal.
- Không thêm `permitAll` hoặc `ROLE_USER` mặc định để phục hồi availability.
- Không tắt TLS hostname verification hay AS caller auth để “fix” test.
- Re-run real Bearer/AS HTTP suite, method security và negative controls trước rollout.
- Nếu incident có nhiều RS/regions, đo actual deny ở tất cả vùng, không chỉ AS response.

### 33.4. Rollback

Rollback phải **giữ nguyên hoặc siết** issuer/audience/expiry checks, allowlist và fail-closed. Nếu deploy v8→v7, cached v8/v7 authorities cần tách/invalidate theo policy. Không khôi phục principal snapshots từ Redis backup mà chưa đánh giá expiry/revocation.

## 34. Checklist trước release

### AS/trust và metadata

- [ ] AS introspection HTTP `active:true/false` được test bằng delegate thật.
- [ ] HTTP 200 active false không tạo Authentication.
- [ ] AS caller authentication/authorization đúng profile.
- [ ] AS 401/403/429/503/timeout/TLS error không tạo fake authorities.
- [ ] Issuer/audience/exp được kiểm trước mapping.
- [ ] Scope String/Collection schemas được kiểm theo AS–RS contract.
- [ ] Không dùng raw token hoặc issuer URL do client tự khai.

### Mapping và Spring Security

- [ ] `scope=orders:read` tạo **đúng** `SCOPE_orders:read`.
- [ ] `scope=orders:write` tạo **đúng** `SCOPE_orders:write`.
- [ ] `orders:reader`/`ORDERS:READ`/comma scopes không bị normalize thành read.
- [ ] Missing scope không tự tạo read/write.
- [ ] Unknown/malformed scope không cấp quyền ngoài allowlist.
- [ ] `ROLE_ADMIN` từ client header/username/unknown claims không được copy.
- [ ] `hasAuthority` vs `hasRole`/`RoleHierarchy` semantics được kiểm rõ.
- [ ] `@PreAuthorize` method checks chạy qua Spring proxy khi áp dụng.
- [ ] SecurityFilterChain matcher/ordering có negative no-token test.
- [ ] `opaqueToken()`/`@WithMockUser` tests được ghi nhãn mocked coverage.
- [ ] Có real Bearer HTTP mapping integration test.
- [ ] 401/403 được phân biệt đúng lý do (scope/CSRF/domain).
- [ ] Protected handler/DB side effects không chạy khi deny.
- [ ] Domain tenant/order ownership vẫn được kiểm độc lập.

### Time/cache/profile

- [ ] `exp==now`/expired/missing expiry theo contract có tests.
- [ ] Positive cache TTL không qua exp/risk/AS limits.
- [ ] L1/L2 giữ absolute deadline, không sliding refresh.
- [ ] Cache key/caller/audience/policy version tách mỗi RS.
- [ ] Policy/role changes invalidate/remap cached authorities.
- [ ] AS outage + cache expired luôn fail closed.
- [ ] Revoke enforcement lag có SLO và E2E tests.
- [ ] User và workload token profiles được tách đúng.
- [ ] DPoP/mTLS bound tokens có request proof verification tests.
- [ ] Async requests không rò SecurityContext/authorities.

### Test engineering/privacy

- [ ] Test fixtures synthetic và clock deterministic.
- [ ] Unit, AS contract, MockMvc, E2E được tách nhãn đúng.
- [ ] Có negative controls và property-based no-elevation.
- [ ] CI không dùng production access tokens/secrets.
- [ ] Logs/metrics/CI artifacts không lộ bearer token/PII.
- [ ] AS/Redis/token spraying fault/load scenarios được kiểm theo risk.
- [ ] Spring Security/version upgrades có regression tests.
- [ ] Có owner release gates, runbook và rollback.
- [ ] Chỉ đánh dấu PASS khi có execution evidence.

## 35. Câu hỏi tự kiểm tra

1. Opaque token cần xác minh trạng thái qua AS bằng cơ chế gì?
2. `active:true` khác `GrantedAuthority` ở đâu?
3. `scope=orders:read` thường tạo authority String gì trong Spring Security?
4. `hasRole("ADMIN")` khác `hasAuthority("SCOPE_orders:read")` thế nào?
5. Vì sao test nên assert **exact Set** authorities?
6. `orders:reader` có được map thành `SCOPE_orders:read` không?
7. `ORDERS:READ` có tự tương đương `orders:read` không?
8. Scope chứa comma có được tự tách hai grants không?
9. Scope missing có nên cấp default read không?
10. `active:true` với audience Billing có dùng ở Orders không?
11. Vì sao issuer check cần có khi nhiều AS?
12. `exp==now` còn hợp lệ theo Orders contract không?
13. `scope` optional theo RFC 7662 nhưng app có thể yêu cầu như thế nào?
14. Vì sao không copy `ROLE_ADMIN` từ synthetic delegate principal?
15. Đâu là nguồn trusted để thêm `ROLE_ORDERS_MANAGER`?
16. Client header `X-Role` có đáng tin để cấp authority không?
17. Vì sao `client_id` không mặc nhiên là human user ID?
18. User token và workload Client Credentials token cần test profile gì?
19. Fake `OpaqueTokenIntrospector` có thể che lỗ hổng active validation ra sao?
20. `opaqueToken()` post-processor kiểm được gì, không kiểm được gì?
21. `@WithMockUser` có chạy AS introspection không?
22. Làm sao chứng minh AS HTTP POST đã xảy ra?
23. Vì sao HTTP 200 introspection có thể là inactive?
24. AS 401 caller secret sai có chứng minh token inactive không?
25. AS HTTP 503 nên dẫn đến authority mapping như thế nào?
26. Vì sao cần negative test không Authorization trên protected route?
27. POST 403 do CSRF khác 403 do missing scope thế nào?
28. Spring Security `@PreAuthorize` có hoạt động ở self-invocation không?
29. Khi nào cần `@EnableMethodSecurity`?
30. RoleHierarchy có thể thay đổi effective privileges ra sao?
31. Authority đúng có bảo đảm order ownership không?
32. Tenant membership thay đổi có nằm trong AS `active` không?
33. Cache mapped authorities cần gì khi policy v7→v8?
34. Vì sao cached active không được sống quá `exp`?
35. AS replica stale sau revoke ảnh hưởng authorities ra sao?
36. Stale-fill race xảy ra như thế nào?
37. DPoP/mTLS token có cần proof trên từng request không?
38. Vì sao `introspect(String token)` không tự kiểm current certificate/proof?
39. HMAC cache key có tự bảo vệ Redis value integrity không?
40. Vì sao không log HMAC token fingerprint vào metrics?
41. Property no-elevation cho scope-only mapper viết thế nào?
42. Vì sao thêm một unrelated scope không được cấp thêm Orders quyền?
43. Test malformed `scope` object cần đảm bảo điều gì?
44. Concurrency có thể làm SecurityContext rò quyền ra sao?
45. Test issuer/audience wrong nên giữ những fixture fields nào hợp lệ?
46. Cần đo gì ngoài cache hit ratio để đánh giá bảo mật?
47. Khi nâng Spring Security cần chạy lại những test layers nào?
48. Một 403 status code đã chứng minh scope denial chưa?
49. Trong sự cố cấp nhầm quyền, rollback không được làm gì?
50. Thế nào là một bộ test authority mapping an toàn và đầy đủ?

## 36. Ghi nhớ

**Authority mapping là ranh giới giữa một token đã được AS xác minh và những hành động mà Spring Security cho phép tại Resource Server.** Một opaque token `active:true` không có nghĩa bất kỳ permission nào cũng được cấp. Spring thường biểu diễn OAuth scopes bằng `SCOPE_*` authorities; custom mapper phải đảm bảo authorities chỉ đến từ **verified grants** và **policy của chính RS**.

Những bất biến:

- `active:true` chỉ là điều kiện xác minh; issuer/audience/expiry/profile còn phải đúng.
- `scope` cần exact token matching, không substring/case folding/tự nhận wildcard.
- Assert **toàn bộ tập authorities**, gồm cả các quyền **không được** tạo.
- Không copy `ROLE_ADMIN`/cross-RS scope/role từ nguồn chưa được AS hoặc RBAC có thẩm quyền xác minh.
- `hasAuthority("SCOPE_orders:read")` khác `hasRole("ADMIN")` và method security phải được test riêng.
- `opaqueToken()` và `@WithMockUser` giúp test authorization synthetic, không chứng minh AS-backed mapping runtime.
- Real Bearer HTTP + AS contract tests chứng minh token `active:true/false` được xử lý đúng.
- AS timeout/503 hay cache expired không cho phép tạo fallback success principal.
- Cache authority phải giữ absolute expiry, audience/caller isolation và mapping policy version.
- Scope grant đúng không thay kiểm tenant/owner/object hoặc DPoP/mTLS proof mỗi request.
- Logs và CI không được làm lộ raw bearer token, caller secrets hoặc PII.

```text
Client Bearer opaque token T
    -> trusted AS RFC 7662 introspection
    -> active:true? otherwise reject
    -> issuer/audience/exp/profile validations
    -> normalize AS verified scopes
    -> intersect with RS allowlist and policy version
    -> create minimal SCOPE_* GrantedAuthorities
    -> Spring Security HTTP/method authorization
    -> tenant/object policy + request sender proof
    -> protected operation OR deny
```

**Test thành công không phải chỉ thấy quyền mong muốn, mà là chứng minh không có bất cứ quyền nào được cấp ngoài bằng chứng và chính sách cho phép.**

### Tài liệu chuẩn và tham khảo

**OAuth, scopes và bảo mật token:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, scope, RS caller và caching considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax, grants và access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer request, `invalid_token`, `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke tokens/grants trước expiry.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound proof.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proof, `ath`, `jti`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security BCP.

**Spring Security, testing và RBAC:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và scope authorities.
- [Spring Security Reference — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` test helper.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasAuthority`/`hasRole`.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, proxy behavior.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, `GrantedAuthority` và `SecurityContext`.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): configuration/auto-configuration.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): unit tests và assertions.
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/): AS HTTP contract stubs và request verification.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken object-level authorization.

*Các token, issuer, endpoints, scopes, code, SLOs, test cases và policy versions là ví dụ. Trước production phải đối chiếu AS–RS contract, phiên bản Spring Security, triển khai và chạy tests thật, đồng thời thực hiện vòng Content QA/refactor chuyên môn theo STEP 6. STEP 4 chỉ có nhiệm vụ soạn bài Markdown cho đề tài được giao.*
