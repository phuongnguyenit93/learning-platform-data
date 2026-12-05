# Authority mapping trong Spring Security Resource Server dùng opaque token

> **Chương:** Principal và authority  
> **Chủ đề:** Authority mapping  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách Spring Security chuyển **metadata đã được xác minh** từ **OAuth 2.0 opaque access token introspection** thành **GrantedAuthority**; phân biệt **OAuth scope**, **Spring authority**, **role** và **quyền trên đối tượng nghiệp vụ**. Biết khi nào sử dụng ánh xạ mặc định **scope → SCOPE_**, khi nào viết custom **OpaqueTokenIntrospector** và cách kiểm soát audience, expiration, revocation, tenant, caching, sender binding và hành vi fail-closed để không tạo lỗ hổng nâng quyền.

## 1. Authority mapping là gì?

**Authority mapping** là quá trình biến dữ liệu quyền của một token hoặc nguồn chính sách đã được xác minh thành tập hợp **GrantedAuthority** mà Spring Security sử dụng cho các quyết định HTTP/method authorization.

Ví dụ, Authorization Server (AS) phản hồi từ introspection endpoint:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Sau khi kiểm tra tính hợp lệ của token và policy Resource Server (RS), Spring có thể biểu diễn các scope thành:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

Một method kiểm tra quyền đọc:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderSummary readOrder(String orderId, ActorContext actor) {
    return orderAuthorizationService.readAuthorized(orderId, actor);
}
~~~

**Mapping không phải token validation.** Nó không chứng minh token do AS cấp, còn active, đúng audience, chưa hết hạn hoặc được phép đọc một order cụ thể. Những điều kiện đó thuộc các bước xác minh và authorization khác.

### 1.1. Đường đi từ opaque token đến quyền

~~~mermaid
flowchart TD
    A["Client: Authorization Bearer opaque token"] --> B["Spring Bearer authentication filter"]
    B --> C["OpaqueTokenIntrospector"]
    C --> D["AS introspection: active, aud, exp, scope"]
    D --> E{"Verified, đúng policy RS?"}
    E -->|"Không"| F["Reject; no trusted authorities"]
    E -->|"Có"| G["Verified principal attributes"]
    G --> H["Authority mapper"]
    H --> I["GrantedAuthority collection"]
    I --> J["HTTP/method security"]
    J --> K["Domain, tenant and ownership checks"]
~~~

### 1.2. Hai câu hỏi khác nhau

- **Authentication:** Token được trình có thực sự hợp lệ cho Resource Server này không?
- **Authorization:** Người hoặc Client được token đại diện có được thực hiện hành động này trên tài nguyên này không?

Authority mapping là một bước giữa hai câu hỏi, nhưng không thay thế cả hai.

## 2. Scope, authority, role và permission

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **OAuth scope** | orders:read | Phạm vi truy cập do AS cấp cho token |
| **Spring authority** | SCOPE_orders:read | Biểu diễn một quyền để Spring kiểm tra |
| **Application role** | ROLE_ORDER_SUPPORT | Vai trò theo chính sách ứng dụng |
| **Domain permission** | Đọc order 123 của tenant-a | Quyết định trên một đối tượng thực tế |
| **Authentication factor authority** | FACTOR_BEARER | Có thể xuất hiện ở một số phiên bản Spring Security |

### 2.1. Scope không phải role

Một token có scope **orders:read** không tự chứng minh subject mang role **ROLE_ORDER_SUPPORT**, cũng không mang quyền đọc mọi order trong hệ thống.

Ngược lại, một nhân viên có ROLE_ORDER_SUPPORT trong hệ thống nội bộ không có nghĩa OAuth token hiện tại đã được cấp scope orders:read cho đúng API.

### 2.2. Authority là string có nguồn gốc tin cậy

~~~java
GrantedAuthority authority =
        new SimpleGrantedAuthority("SCOPE_orders:read");
~~~

Đối tượng trên chỉ là dữ liệu Java. Nó không tự trở nên đáng tin khi được tạo từ untrusted HTTP header như:

~~~http
X-Role: ROLE_ADMIN
X-Scope: orders:write
~~~

Các trường do Client tự khai **không được nâng thành GrantedAuthority**.

### 2.3. Domain permission phụ thuộc đối tượng

~~~text
token active
AND token audience includes orders-api
AND SCOPE_orders:read present
AND order belongs to authorized subject/client/tenant
~~~

Một scope đúng vẫn có thể dẫn đến **403** nếu tài nguyên không thuộc quyền người gọi. Không dùng scope thay thế ownership/tenant authorization.

### 2.4. Authority khác claim

Một claim là dữ liệu mô tả token/principal, ví dụ **client_id, sub, aud, scope**. Một authority là biểu diễn quyền sau bước ánh xạ. Không phải mọi claim đều tạo quyền.

## 3. Các thành phần Spring Security liên quan

| Thành phần | Nhiệm vụ |
|---|---|
| **BearerTokenAuthenticationFilter** | Nhận Bearer credential từ HTTP |
| **BearerTokenAuthenticationToken** | Credential chưa xác minh |
| **OpaqueTokenIntrospector** | Xác minh token và trả principal |
| **SpringOpaqueTokenIntrospector** | Implementation HTTP introspection |
| **OAuth2AuthenticatedPrincipal** | Name, attributes và authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | Implementation principal thường dùng |
| **GrantedAuthority** | Contract cho một quyền |
| **SimpleGrantedAuthority** | Implementation authority dạng chuỗi |
| **BearerTokenAuthentication** | Authentication kết quả cho opaque flow |
| **SecurityContext** | Chứa Authentication hiện tại |
| **AuthorizationManager / @PreAuthorize** | Kiểm tra quyền được ánh xạ |

### 3.1. Principal interface

~~~java
OAuth2AuthenticatedPrincipal principal = /* trusted introspection result */;

String name = principal.getName();
Map<String, Object> attributes = principal.getAttributes();
Collection<? extends GrantedAuthority> authorities =
        principal.getAuthorities();
~~~

Trong ví dụ này, biến principal **được giả định đã đến từ một introspector tin cậy**. Chỉ gọi getAuthorities() không phải một thao tác xác minh token mới.

### 3.2. Introspector contract

~~~java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Đây là dạng chữ ký rút gọn; package:

~~~text
org.springframework.security.oauth2.server.resource.introspection
~~~

Trong opaque flow, extension point cho custom mapping thường là **OpaqueTokenIntrospector** hoặc decorator của nó. Không nhầm với **JwtGrantedAuthoritiesConverter**, được dùng cho pipeline JWT.

### 3.3. Authentication và principal không giống nhau

Spring thường tạo **BearerTokenAuthentication**, trong đó getPrincipal() là một OAuth2AuthenticatedPrincipal. Không ép cast Authentication thành principal, hoặc mặc định nó là OAuth2User/OidcUser trong Resource Server opaque flow.

### 3.4. Lưu ý phiên bản

Spring Security 6.x/7.x có thể khác về constructors, builder, mặc định authorities và test APIs. Luôn xem Java API theo BOM của dự án. Không viết business policy phụ thuộc vào số lượng authorities cố định nếu phiên bản có thêm authority biểu diễn authentication factor.

## 4. Spring mapping scope mặc định

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) mô tả một introspection response thường có trường scope:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write"
}
~~~

Trong cấu hình Spring Security opaque Resource Server tiêu chuẩn, scopes thường được ánh xạ thành authorities có tiền tố **SCOPE_**:

~~~text
orders:read   -> SCOPE_orders:read
orders:write  -> SCOPE_orders:write
~~~

### 4.1. Kiểm tra bằng hasAuthority

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

Đừng dùng hasRole("orders:read") để kiểm scope, vì quy ước hasRole thường làm việc với tiền tố **ROLE_**, không phải **SCOPE_**.

### 4.2. Case-sensitive

Các chuỗi **SCOPE_orders:read** và **SCOPE_Orders:Read** thường là hai authorities khác nhau. Không tự lowercase/uppercase scope nếu AS contract không cho phép.

### 4.3. Exact match, không prefix/substring

Sai:

~~~java
if (authority.getAuthority().startsWith("SCOPE_orders")) {
    // Nguy hiểm: có thể nhầm read với write hoặc admin.
}
~~~

Đúng là kiểm **SCOPE_orders:read** hoặc một bảng mapping explicit, không tự suy quan hệ quyền từ tên gần giống.

### 4.4. Kiểu Java của scope claim

Response JSON theo RFC có thể là chuỗi cách nhau khoảng trắng, nhưng Spring có thể normalize claim trong principal thành **Collection<String>**. Vì vậy:

~~~java
String scope = principal.getAttribute("scope");
~~~

không chắc đúng trên mọi introspector/version. Tốt nhất dùng **getAuthorities()** đã được mapping hoặc validate type theo hợp đồng trước khi tự parse.

### 4.5. Unknown scope

Nếu AS trả scope mới không nằm trong app policy, không tự ánh xạ nó thành quyền admin hoặc quyền toàn cục. Nếu cần hỗ trợ, cập nhật **allowlist, tests và version policy**.

## 5. RFC 7662 và hợp đồng dữ liệu quyền

Ví dụ introspection:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

| Trường | Đóng góp vào authorization | Ghi chú |
|---|---|---|
| **active** | Điều kiện trước khi tin token | AS xác nhận trạng thái |
| **scope** | Quyền OAuth có thể map sang SCOPE_ | Không đồng nghĩa domain permission |
| **aud** | Giới hạn Resource Server | RS phải kiểm tra khi contract yêu cầu |
| **exp** | Giới hạn thời gian | Quan trọng với cache và policy |
| **iss** | Ngữ cảnh AS/issuer | Trust phải đến từ AS connection/config |
| **sub** | Subject được token đại diện | Không luôn là end-user |
| **client_id** | OAuth Client | Không tự là role |
| **cnf** | Confirmation metadata | Không chứng minh sender proof đã được kiểm |
| **app_roles** | Custom extension | Chỉ map nếu AS có thẩm quyền cấp role |

### 5.1. active=true không đủ cho mọi API

Một token dành cho **payments-api** có thể được AS báo active=true trong một profile introspection. Nó không vì thế được dùng tại **orders-api**. Audience validation phải diễn ra ở một trust boundary rõ ràng.

### 5.2. Metadata optional

Ngoài active, nhiều metadata của RFC 7662 là **tùy chọn**, gồm aud, exp, sub và scope. Nếu RS cần aud/exp để cấp quyền đúng, phải đặt yêu cầu trong hợp đồng AS–RS hoặc áp chính sách tương đương.

### 5.3. token_type_hint không là bằng chứng access token

Introspection request có thể có:

~~~text
token_type_hint=access_token
~~~

Đây chỉ là gợi ý. AS/RS phải bảo đảm refresh token, authorization code hoặc ID token không bị chấp nhận như access token dùng tại RS.

### 5.4. Không tự nâng quyền từ client_id

Client ID như **orders-web** nhận diện OAuth Client; nó không tự mang quyền ROLE_ADMIN hoặc ROLE_ORDER_SUPPORT. Nếu cần Client-based authorization, phải có policy riêng đã xác minh.

## 6. Quy ước đặt tên authority rõ ràng

| Namespace | Ví dụ | Cơ sở cấp quyền |
|---|---|---|
| **SCOPE_** | SCOPE_orders:read | OAuth access token scope |
| **ROLE_** | ROLE_ORDER_SUPPORT | Role do app hoặc trusted policy cấp |
| **PERM_** | PERM_ORDER_VIEW | Permission theo mapping tường minh |
| **FACTOR_** | FACTOR_BEARER | Yếu tố authentication theo framework |

### 6.1. Không nhầm ROLE_ với scope

Nếu AS đưa scope có tên **ROLE_ADMIN**, Spring mặc định có thể tạo **SCOPE_ROLE_ADMIN**, không phải **ROLE_ADMIN**. Không viết code “thấy chữ ADMIN thì tự cấp role”.

### 6.2. Role mapping cần nguồn có thẩm quyền

Trước khi map custom claim **app_roles**:

- AS có kiểm tra role này hay chỉ chuyển tiếp Client profile?
- Role áp dụng cho đúng ứng dụng và tenant?
- Ai được phép cấp/thay đổi nó?
- Claim có thể bị Client tự nhập qua token request không?
- Quyền role có cần bị thu hồi ngay sau khi nhân sự đổi vị trí?
- Audience và identity đã được kiểm chứng chưa?

### 6.3. Một permission không nên quá rộng

Ví dụ:

~~~text
orders:read -> PERM_ORDER_VIEW
orders:write -> PERM_ORDER_CREATE
orders:cancel -> PERM_ORDER_CANCEL
~~~

Đây là bảng **policy minh họa**, không phải mapping mặc định của Spring. Đừng map **orders:write** thành **ROLE_GLOBAL_ADMIN**.

### 6.4. Augment hay replace?

- **Augment:** Giữ các SCOPE_ authorities gốc, thêm PERM_ đã được phê duyệt. Hữu ích khi migration.
- **Replace:** Chỉ giữ permissions đã map. Cần migration đầy đủ, tránh phá rule đang kiểm SCOPE_ và tránh vô tình cấp quyền mới.

Không custom chỉ vì muốn có nhiều authorities; mặc định SCOPE_ đã đủ cho nhiều API.

## 7. Trust boundary trước khi tạo authorities

~~~mermaid
flowchart TD
    A["Opaque access token"] --> B["AS introspection over HTTPS"]
    B --> C{"active and trusted AS?"}
    C -->|"Không"| D["No trusted principal"]
    C -->|"Có"| E{"Token class, aud, exp match policy?"}
    E -->|"Không"| D
    E -->|"Có"| F["Verified scopes/claims"]
    F --> G["Explicit authority mapping"]
    G --> H["OAuth2AuthenticatedPrincipal"]
    H --> I["HTTP/method authorization"]
    I --> J["Object and tenant policy"]
~~~

### 7.1. Không tin dữ liệu do Client tự gửi

Các đầu vào sau **không** thể trở thành authority nếu thiếu trusted validation:

~~~text
X-Role: ROLE_ADMIN
X-Scope: orders:write
?role=admin
JSON body: scope = orders:write
X-Tenant-ID: arbitrary-tenant
Unverified JWT payload
Untrusted forwarded-user header
~~~

### 7.2. Không bỏ qua introspection nếu token có vẻ hợp lệ

Opaque token có thể chỉ là chuỗi ngẫu nhiên; token dài hoặc có dấu chấm không chứng minh nó active. Trình tự đúng là **đọc → verify → map → authorize**.

### 7.3. Không tạo principal khi AS unavailable

Một AS timeout/5xx là sự cố không thể xác minh token, **không** phải lý do tạo principal với ROLE_USER mặc định. Thiết kế **fail closed**, có thể dùng verified cache còn hạn đúng risk budget.

### 7.4. Sender-constrained token

Nếu AS trả **cnf.jkt** cho DPoP hoặc **cnf.x5t#S256** cho mTLS, mapping scopes không thay việc xác minh proof/key/certificate trong request. Đừng downgrade sang Bearer khi proof thiếu/sai.

## 8. Cấu hình Spring Boot opaque Resource Server

### 8.1. Maven

~~~xml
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
~~~

Dùng Spring Boot dependency management/BOM, không ép version không tương thích.

### 8.2. application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: REPLACE_WITH_RUNTIME_SECRET
~~~

Dùng secret manager/environment được bảo vệ. **Không commit Client secret thật** hoặc log nguyên cấu hình khi startup.

### 8.3. HttpSecurity

~~~java
@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

Ví dụ cần imports phù hợp và policy riêng cho PUT/PATCH/DELETE. **HTTP route rules không thay domain ownership check.** Nếu có session cookies, đánh giá CSRF riêng thay vì tắt theo thói quen.

### 8.4. Principal injection

~~~java
@GetMapping("/whoami")
Map<String, String> whoami(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Map.of("name", principal.getName());
}
~~~

Đây là ví dụ trả về field tối thiểu; không trả toàn bộ attributes/principal, vì có thể lộ metadata nhạy cảm.

## 9. SecurityFilterChain và method security

### 9.1. HTTP-level authorization

~~~java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

Spring so sánh chính xác authority string đã mapping, không tự kiểm object ownership.

### 9.2. Method-level authorization

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String id, TrustedActor actor) {
        return orderRepository.getAuthorized(id, actor);
    }
}
~~~

Các abstraction **TrustedActor** và **getAuthorized** do dự án tự triển khai. Nếu thiếu @EnableMethodSecurity trong cấu hình liên quan, annotation có thể không bảo vệ method như kỳ vọng: cần test.

### 9.3. OR và AND rất khác nhau

~~~java
@PreAuthorize("hasAnyAuthority('SCOPE_orders:read', 'ROLE_ORDER_SUPPORT')")
~~~

cho phép **một trong hai** quyền. Nếu business policy bắt buộc cả scope OAuth lẫn role nội bộ, không dùng OR; thiết kế điều kiện AND theo đúng nhu cầu và kiểm thử trường hợp chỉ có một quyền.

### 9.4. Chỉ authenticated() là chưa đủ

~~~java
.anyRequest().authenticated()
~~~

chỉ đòi authentication. Nó **không** tự yêu cầu orders:write trên POST hoặc giới hạn quyền theo tenant.

## 10. Nguyên tắc custom authority mapping

Trước khi viết code custom, đánh giá liệu mặc định SCOPE_ có đáp ứng được không. Nếu cần custom:

1. Chỉ nhận **verified principal** từ introspector thật.
2. Enforce audience/exp/token class theo RS contract.
3. Map bằng **exact allowlist**, không substring/regex tùy tiện.
4. Không cấp ROLE_ADMIN từ fields do Client khai.
5. Chọn rõ giữ hoặc thay authorities gốc.
6. Không để missing/malformed claims cấp quyền mặc định.
7. Giữ principal name/attributes nhất quán.
8. Không log raw access token, Client secret hoặc toàn bộ principal.
9. Cache/invalidation theo phiên bản policy và revocation budget.
10. Test cả trường hợp granted đúng và **không** cấp vượt quyền.

### 10.1. Anti-pattern substring

~~~java
if (scopeText.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
~~~

Chỉ cần một scope khác có phần “admin” trong tên đã có thể gây nâng quyền. Dùng policy map chính xác.

### 10.2. Anti-pattern ép type bừa bãi

~~~java
String scopes = String.valueOf(principal.getAttribute("scope"));
~~~

Nếu dữ liệu là collection/map/number, giá trị toString không phản ánh format AS contract. Đối với scopes, ưu tiên dùng những **SCOPE_ authorities do delegate chuẩn hóa**, hoặc normalize claim bằng code kiểm kiểu rõ.

## 11. Từ OAuth scope sang permission ứng dụng

Khi Spring đã ánh xạ scope thành SCOPE_ authorities, ứng dụng đôi khi muốn tạo thêm quyền có tên độc lập với OAuth như **PERM_ORDER_VIEW**. Đó là **mapping do ứng dụng phê duyệt**, không phải behavior mặc định của RFC 7662.

| Verified authority | Permission được thêm | Phạm vi được hiểu |
|---|---|---|
| SCOPE_orders:read | PERM_ORDER_VIEW | Xem đơn hàng có quyền truy cập |
| SCOPE_orders:write | PERM_ORDER_CREATE | Tạo order theo tenant policy |
| SCOPE_orders:cancel | PERM_ORDER_CANCEL | Hủy order theo điều kiện nghiệp vụ |
| SCOPE_reports:read | PERM_REPORT_VIEW | Xem báo cáo được phép |
| SCOPE_reports:export | PERM_REPORT_EXPORT | Xuất báo cáo được phép |

### 11.1. Chỉ map exact strings

Không dùng **startsWith("SCOPE_orders")** để tạo một quyền admin hoặc suy orders:read bao gồm orders:write. Tên giống nhau không tạo quan hệ thứ bậc tự động.

### 11.2. Giữ SCOPE_ hay thay thế?

- **Augment:** giữ các SCOPE_ authorities đã được delegate tạo, rồi thêm PERM_ được phê duyệt. Phù hợp khi vẫn còn các HTTP/method rules kiểm OAuth scope.
- **Replace:** chỉ để lại PERM_ hoặc ROLE_ được chuẩn hóa. Phải rà toàn bộ policy và có migration tests vì có thể khiến các endpoint cũ sai quyền.

Trong nhiều hệ thống, **không cần custom mapping**: dùng SCOPE_ trực tiếp là đơn giản và an toàn hơn.

### 11.3. Unknown scope không nên tự sinh permission

Nếu AS cấp scope mới **orders:delete-all**, mapper chưa được cập nhật thì không được tự cấp PERM_ORDER_DELETE_ALL bằng suy tên. Thêm scope mới cần review và tests.

## 12. Java: decorator ánh xạ authority một cách an toàn

Dưới đây là một **OpaqueTokenIntrospector decorator**. Nó gọi delegate có xác minh AS, kiểm tra audience/expiration theo hợp đồng API, giữ authorities gốc rồi chỉ bổ sung permissions từ bảng allowlist.

### 12.1. Implementation

~~~java
package example.security;

import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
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

    private static final Map<String, String> MAPPING = Map.of(
        "SCOPE_orders:read", "PERM_ORDER_VIEW",
        "SCOPE_orders:write", "PERM_ORDER_CREATE",
        "SCOPE_orders:cancel", "PERM_ORDER_CANCEL",
        "SCOPE_reports:read", "PERM_REPORT_VIEW",
        "SCOPE_reports:export", "PERM_REPORT_EXPORT"
    );

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public OrdersAuthorityMappingIntrospector(
            OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Xac minh truoc, map sau.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(rawToken);

        Map<String, Object> attributes = verified.getAttributes();

        if (!hasAudience(attributes.get("aud"), "orders-api")) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant expiration = toInstant(attributes.get("exp"));
        if (expiration == null
                || !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token expired");
        }

        List<GrantedAuthority> result =
                new ArrayList<>(verified.getAuthorities());

        Set<String> names = new HashSet<>();
        for (GrantedAuthority authority : result) {
            if (authority.getAuthority() != null) {
                names.add(authority.getAuthority());
            }
        }

        for (GrantedAuthority verifiedAuthority
                : verified.getAuthorities()) {
            String target = MAPPING.get(
                    verifiedAuthority.getAuthority());

            if (target != null && names.add(target)) {
                result.add(new SimpleGrantedAuthority(target));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(),
                attributes,
                List.copyOf(result)
        );
    }

    private static boolean hasAudience(
            Object rawAudience, String required) {
        if (rawAudience instanceof String aud) {
            return required.equals(aud);
        }
        if (rawAudience instanceof Collection<?> audiences) {
            return audiences.stream().anyMatch(required::equals);
        }
        return false;
    }

    private static Instant toInstant(Object rawExp) {
        if (rawExp instanceof Instant instant) {
            return instant;
        }
        if (rawExp instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (rawExp instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null;
    }
}
~~~

### 12.2. Điều kiện sử dụng

Ví dụ này **không phải implementation cho mọi AS**. Nó giả định:

- Delegate được cấu hình với AS đáng tin, xác minh active và chỉ nhận **access token** hợp lệ.
- AS/RS contract bắt buộc metadata **aud** và **exp**.
- Spring hoặc delegate đã tạo **SCOPE_ authorities** đúng từ verified scopes.
- Policy ứng dụng phê duyệt MAPPING ở trên.
- Sender-binding như DPoP/mTLS, nếu có, được xác minh ở boundary phù hợp.
- Quyền tenant/ownership còn được kiểm tra ở domain layer.

RFC 7662 không yêu cầu mọi introspection response có aud/exp. Với RS yêu cầu hai trường này, thiếu giá trị phải bị từ chối theo **hợp đồng triển khai** chứ không tự coi RFC mặc định bắt buộc.

### 12.3. Tại sao dùng verified.getAuthorities()?

Vì Spring có thể normalize scope từ chuỗi JSON thành Collection, mapper dùng các authorities đã được delegate chuẩn hóa. Nhưng **delegate cũng phải đáng tin**; nếu nó tùy tiện cấp ROLE_ADMIN, mapper giữ lại role nguy hiểm. Cần code review/test toàn bộ chuỗi xác thực.

### 12.4. Clock và exp types

Inject **Clock** giúp test mốc now=exp; ví dụ chỉ hỗ trợ Instant/Long/Integer. Production nên chuẩn hóa epoch seconds, chống overflow/type sai, và có clock-skew policy rõ ràng. Không tạo expiration giả nếu AS thiếu field.

### 12.5. Không ghi raw token để debug

Các exception chỉ chứa error category. Không ghi rawToken, Authorization header hoặc toàn bộ attributes khi map thất bại.

## 13. Đăng ký custom introspector trong Spring Boot

~~~java
@Configuration
class OpaqueAuthorizationConfig {

    @Bean
    Clock authorizationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            IntrospectionSettings settings,
            Clock authorizationClock) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new OrdersAuthorityMappingIntrospector(
                delegate, authorizationClock);
    }
}
~~~

Các imports của những kiểu này nằm trong Spring Context, Java Time và package introspection của Spring Security. **IntrospectionSettings** là configuration record do dự án tạo, không phải class Spring built-in:

~~~java
record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret) {}
~~~

### 13.1. Version-specific builder

Builder **SpringOpaqueTokenIntrospector.withIntrospectionUri(...)** thuộc các dòng Spring Security mới (chẳng hạn 6.5+); API các dòng cũ có thể dùng constructor/lớp khác. Luôn kiểm tra Javadoc và dependency BOM thực tế.

### 13.2. Không chồng nhiều beans mâu thuẫn

Nếu app có nhiều OpaqueTokenIntrospector beans/FilterChains, xác minh đúng chain cho /orders/** thực sự dùng decorator có aud/exp checks. Nếu route đi qua chain khác, mapping mới có thể không được áp.

### 13.3. Không lấy endpoint introspection từ request

URI AS phải là cấu hình tin cậy. Nếu cho Client tự chọn endpoint qua header/query, RS có thể bị SSRF hoặc tin metadata từ hệ thống giả mạo.

### 13.4. Bảo vệ credential RS → AS

Client secret của introspection caller không phải access token của end user; nó cần secret manager, rotation, TLS và least-privilege authorization tại AS. Không log nguyên config object.

## 14. Custom role mapping: chỉ khi có nguồn có thẩm quyền

Một AS có thể cung cấp **custom claim** cho ứng dụng:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "app_roles": ["order_support"]
}
~~~

**app_roles không phải field bắt buộc của RFC 7662.** Chỉ map sang ROLE_ORDER_SUPPORT khi AS được tin là nguồn role đó, claim có audience/tenant phù hợp và Client không được tự sửa.

### 14.1. Explicit role mapping

~~~text
order_support  -> ROLE_ORDER_SUPPORT
order_auditor  -> ROLE_ORDER_AUDITOR
unknown value  -> no role
~~~

Không dùng **ROLE_ + arbitraryIncomingRole.toUpperCase()** rồi cấp quyền rộng vì claim không được validate.

### 14.2. Kiểm kiểu và allowlist

~~~java
Object rawRoles = verified.getAttribute("app_roles");

if (rawRoles instanceof Collection<?> values) {
    for (Object role : values) {
        if ("order_auditor".equals(role)) {
            // Khi issuer, audience, tenant và role
            // issuance contract đã được xác minh.
            authorities.add(new SimpleGrantedAuthority(
                "ROLE_ORDER_AUDITOR"
            ));
        }
    }
}
~~~

Chỉ là đoạn code minh họa, chưa thể hiện đầy đủ trusted role policy. Không đưa nó vào production khi chưa có kiểm chứng AS authority và tenant context.

### 14.3. Không bỏ OAuth scope vì có role

Một ứng dụng có thể yêu cầu **SCOPE_reports:export AND ROLE_ORDER_AUDITOR**. Role không mặc nhiên là lý do bỏ giới hạn scope của access token.

### 14.4. Role changes và revocation

Nếu role bị rút ở nguồn policy, principal được cache có thể vẫn mang role cũ trong TTL. Cần policy version, invalidation hoặc revalidation trước thao tác nhạy cảm.

## 15. Multi-issuer và namespace authority

Một Resource Server có thể tin nhiều AS. Cùng scope name **orders:read** không chắc có cùng meaning hoặc được phép ở cùng audience nếu hai AS có policy khác nhau.

### 15.1. Identity collisions

~~~text
Issuer A / sub=user-42
Issuer B / sub=user-42
~~~

Không tự xem là cùng người. Identity key có thể phải bao gồm **trusted issuer + subject**, cùng tenant context.

### 15.2. Không chọn AS từ token chưa xác minh

Opaque token có thể không có claim iss đọc được. RS phải chọn introspection endpoint dựa trên trusted configuration/routing, không đọc dữ liệu chưa xác minh trong token để chọn arbitrary endpoint.

### 15.3. Tách mapping theo issuer

~~~yaml
trusted_issuers:
  internal-as:
    audience: orders-api
    mapping_profile: internal-orders-v2
  partner-as:
    audience: orders-api
    mapping_profile: partner-orders-v1
~~~

Schema minh họa, không phải cấu hình Spring mặc định. Phải xác minh issuer, caller trust và mapping profile trước khi cấp permissions.

### 15.4. Không dùng role admin chung xuyên AS

Một partner token có custom claim **admin** không mặc nhiên thành ROLE_GLOBAL_ADMIN ở internal orders-api. Chỉ map role theo hợp đồng có giới hạn resource và tenant.

## 16. Tenant-aware authorities và object-level authorization

Một token có thể mang custom tenant metadata:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a"
}
~~~

**tenant_id** chỉ được tin nếu do AS/nguồn có thẩm quyền bảo đảm. Nó không tự là permission trên mọi order.

### 16.1. Tenant đúng là điều kiện cần, chưa đủ

~~~text
Token tenant: tenant-a
Requested order: tenant-b/order-123
Decision: deny
~~~

Đối chiếu tenant của object tại domain/data layer. Không tin tenant query/path của Client là bằng chứng người gọi được phép.

### 16.2. Role theo tenant

Nếu một user là ROLE_TENANT_ADMIN trong tenant-a, role này không tự áp cho tenant-b. Policy phải gắn role với tenant identity/relationship, hoặc dùng permission service có kiểm tra tenant.

### 16.3. Thứ tự kiểm tra

~~~text
AS active and trusted
AND audience includes orders-api
AND SCOPE_orders:read
AND trusted actor belongs to tenant
AND order belongs to tenant
AND actor can read this order
~~~

Không đưa toàn bộ logic ownership vào static role string kiểu ROLE_TENANT_ADMIN rồi quên kiểm resource.

## 17. Client-only token và service-to-service

Token được cấp qua **client_credentials** có thể đại diện một workload/Client, không có end-user.

~~~json
{
  "active": true,
  "client_id": "batch-order-sync",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

### 17.1. Client ID không phải user ID

Không tự coi principal.getName() hoặc client_id là user owner. Với delegated user APIs, xác định token profile/subject rõ; với service APIs, có workload permissions riêng.

### 17.2. Client scope vẫn có giới hạn

Client batch sync có orders:read không có quyền ghi orders:write. Nó cũng có thể chỉ được xem dữ liệu của một tổ chức nhất định.

### 17.3. Downstream audience

Nếu orders-api gọi inventory-api, không tự tái sử dụng token có aud=orders-api. Có thể cần token exchange (RFC 8693) hoặc access token riêng do AS cấp cho inventory-api.

### 17.4. Không biến Client scope thành role toàn hệ thống

Một máy có scope orders:read không được tạo ROLE_SUPERADMIN bằng client_id.startsWith("batch"). Policy mapping phải explicit và được audit.

## 18. OR và AND trong method authorization

### 18.1. Scope đơn thuần

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

có thể phù hợp với API chỉ yêu cầu scope và domain ownership.

### 18.2. Scope cộng role

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_reports:export') " +
    "and hasAuthority('ROLE_ORDER_AUDITOR')"
)
~~~

Cả hai quyền phải xuất hiện. Nếu role thuộc tenant cụ thể, phải có tenant authorization riêng.

### 18.3. Scope hoặc role

~~~java
@PreAuthorize(
    "hasAnyAuthority('SCOPE_orders:read', 'ROLE_ORDER_SUPPORT')"
)
~~~

Đây là **OR**, chỉ cần một quyền. Đừng dùng biểu thức này nếu policy buộc Client phải có OAuth scope dù có internal role.

### 18.4. Một role không mặc nhiên vượt qua scope

Nếu AS đã cấp access token chỉ cho read, việc user là admin trong app không tự làm token hợp lệ cho write. Một policy cho phép role override scope phải được thiết kế, phê duyệt và kiểm thử tường minh; với OAuth APIs, scope vẫn là giới hạn trọng yếu.

## 19. Caching authority mapping và độ trễ thu hồi

Opaque access token thường cần gọi AS qua network để introspect. Caching **verified principal** có thể giúp giảm latency và tải AS, nhưng tạo khoảng thời gian mà metadata/authorities không còn mới.

### 19.1. Revocation lag

~~~text
09:00  AS trả active=true, scope=orders:read.
09:00  RS cache principal có SCOPE_orders:read.
09:01  AS revoke token hoặc quyền bị rút.
09:02  Cache ở RS có thể vẫn còn active=true.
09:03  TTL hết; lần introspection kế tiếp nhận inactive.
~~~

**Principal đã map không tự biết token bị revoke**. Cần có revocation-lag budget và TTL/invalidation phù hợp với nghiệp vụ.

### 19.2. TTL theo exp

~~~text
remaining = token_expiration - now

positive_cache_ttl = max(
    0,
    min(
        resource_policy_max_ttl,
        remaining - safety_margin
    )
)
~~~

Không cache principal/authority vượt expiration. Nếu AS không trả exp nhưng contract cho phép, cần chính sách cache riêng có giới hạn ngắn và có phê duyệt, thay vì tự gán expiration giả.

### 19.3. Cache key có ngữ cảnh đầy đủ

Không dùng raw Bearer token làm Redis key, metric label hoặc log field. Có thể tạo:

~~~text
HMAC-SHA256(cache_secret, raw_token)
+ trusted_issuer_id
+ expected_resource_audience
+ mapping_policy_version
+ tenant_context_if_applicable
~~~

Ghép các thành phần theo encoding không nhập nhằng. Cache dành cho orders-api không tự hợp lệ cho payments-api, ngay cả khi token string giống nhau.

### 19.4. Cần cache trước hay sau mapping?

| Thiết kế | Lợi ích | Rủi ro |
|---|---|---|
| Cache verified AS metadata | Có thể áp policy mapping mới | Phải bảo vệ raw metadata, exp, aud |
| Cache mapped principal | Giảm CPU mapping | Policy/roles cũ tồn tại tới invalidation |
| Cache domain authorization | Rất nhanh ở resource cố định | Ownership/tenant có thể đổi độc lập |
| Cache sender proof | Không tương đương introspection cache | DPoP jti replay store phải cập nhật mỗi request |

### 19.5. Invalidation theo policy version

Khi mapping thay từ v1 sang v2, cache principal có PERM_ theo v1 có thể gây cấp quyền sai. Một giải pháp là namespace cache theo **mapping_policy_version** và vô hiệu hóa entries cũ.

### 19.6. Sender-bound access token

Cache introspection không cho phép bỏ qua DPoP proof/mTLS binding cho request tiếp theo. Nếu token chỉ hợp lệ khi Client sở hữu key/certificate, quyền không thể được áp khi proof sai.

## 20. Phân biệt invalid token và AS unavailable

| Tình huống | Nhóm vấn đề | Authority mapping |
|---|---|---|
| AS trả active=false | Credential invalid/inactive | Không map |
| Access token expired | Credential invalid | Reject |
| Sai audience | Token không dành cho RS | Reject |
| Refresh/ID token trình như AT | Token-class confusion | Reject |
| Introspection caller RS credential sai | AS caller authentication/config | Không tạo principal |
| AS timeout hoặc HTTP 500 | AS unavailable | Không tạo quyền từ dữ liệu chưa xác minh |
| AS trả malformed response | Hợp đồng dữ liệu thất bại | Không cấp quyền |
| Missing exp khi RS require | Policy check thất bại | Reject |
| Unknown scope | Không có mapping | Không tạo PERM_ mới |
| Không đủ scope | Authorization thất bại | Deny action |
| Đúng scope nhưng order sai tenant | Domain authorization thất bại | Deny object |

### 20.1. Không catch-all rồi cấp ROLE_USER

Anti-pattern:

~~~java
try {
    return delegate.introspect(rawToken);
}
catch (Exception exception) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback",
        Map.of("sub", "fallback"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

AS outage hoặc token giả đều được xác thực bằng fallback principal. Đây là **authentication bypass**; không dùng trong production.

### 20.2. Lỗi hạ tầng không chứng minh token expired

AS timeout không đồng nghĩa active=false. Cần phân loại lỗi để vận hành phát hiện AS outage, nhưng **không fail open**. HTTP 503 có thể là chính sách cho validation unavailable; không khẳng định Spring tự trả 503 cho mọi exception.

### 20.3. Response authorization phù hợp

- **401 invalid_token:** credential không được xác minh hợp lệ.
- **403 insufficient_scope:** token hợp lệ nhưng thiếu scope bắt buộc.
- **403 domain forbidden:** principal hợp lệ nhưng resource/tenant không được phép.
- **5xx theo policy:** hạ tầng AS/introspection không khả dụng.

Error mapping chi tiết phụ thuộc Spring Security version, AuthenticationEntryPoint và AccessDeniedHandler. Không đưa raw token, claims nhạy cảm hoặc Client secret vào error response.

## 21. Scope mapping phải giữ nguyên nguyên tắc least privilege

### 21.1. Đừng coi write ngầm định mọi quyền khác

Một số sản phẩm định nghĩa **orders:write** có thể bao gồm create/update nhưng không read hoặc cancel; sản phẩm khác có thể khác. Không tự suy quyền read/cancel/admin từ tên write nếu contract chưa quy định.

### 21.2. Quyền nguy hiểm phải explicit

Những quyền như:

~~~text
PERM_ORDER_DELETE_ALL
PERM_REPORT_EXPORT_ALL_TENANTS
ROLE_GLOBAL_ADMIN
PERM_USER_IMPERSONATE
~~~

cần nguồn cấp quyền, quản lý thay đổi, logging/audit và tests riêng. Không tự thêm bằng quy tắc “có scope orders:* thì cấp tất”.

### 21.3. Scope cho Token A không chuyển sang Token B

Hai access tokens của cùng subject có thể được cấp scope khác nhau. Không cache authorities theo **sub** đơn thuần rồi áp cho mọi token của user.

~~~text
Token A: sub=user-42, scope=orders:read
Token B: sub=user-42, scope=profile:read
~~~

Nếu cache theo user-42, Token B có thể vô tình thừa hưởng orders:read từ Token A — đây là lỗ hổng nghiêm trọng.

### 21.4. Role thay đổi theo thời gian

Một user từng là auditor nhưng vừa bị thu quyền cần revalidation/invalidation. Nếu role policy là nguồn ngoài AS, phải xác định thời điểm kiểm policy, không chỉ dùng cached principal từ lần login cũ.

### 21.5. Token dành cho Client A không tự dùng được cho Client B

AS có thể ràng buộc grant và scopes với Client. Nếu một Client không được phép có orders:write, mapper không được cấp bằng cách tin client_id field của HTTP request.

## 22. DPoP, mTLS và authority mapping

### 22.1. Authority không thay proof-of-possession

Một DPoP-bound token có thể có:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Dù principal có **SCOPE_orders:read**, RS phải xác minh DPoP proof, public key thumbprint, **htm, htu, ath, iat, jti, nonce** theo profile trước khi coi request hợp lệ.

### 22.2. Bearer scheme không thay DPoP scheme

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Không tự đổi sang Bearer rồi bỏ proof để tái sử dụng code mapping. **Bearer opaque introspection mặc định không bảo đảm hỗ trợ đầy đủ DPoP RFC 9449.**

### 22.3. mTLS-bound access token

Nếu AS trả **cnf.x5t#S256**, RS phải xác minh Client certificate trên kênh tin cậy và đối chiếu thumbprint. Chỉ đọc confirmation metadata trong principal chưa chứng minh Client có private key.

### 22.4. Multi-hop API

Nếu Gateway xác minh sender proof thay RS, backend phải có trust boundary vững chắc: kênh nội bộ được xác thực, không bypass, context có integrity và đầy đủ scope/audience/tenant. Không đơn giản tin X-Role do Client gửi.

## 23. WebFlux và reactive authority mapping

Với Spring MVC/Servlet, **OpaqueTokenIntrospector** là interface đồng bộ. Với WebFlux, dùng **ReactiveOpaqueTokenIntrospector**:

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

Chữ ký là mô tả rút gọn của API.

### 23.1. Mapping authority vẫn giống về ý nghĩa

OAuth2AuthenticatedPrincipal giữ name, attributes và authorities. Reactive hay Servlet **không làm scope/role tự động thay ý nghĩa**.

### 23.2. Reactive decorator

Một mẫu khung ý tưởng:

~~~java
public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
    return delegate.introspect(token)
        .map(verified -> mapVerifiedPrincipal(verified));
}
~~~

Hàm **mapVerifiedPrincipal** phải áp audience/exp/trusted mapping policy và ném error thích hợp nếu không đạt. Đây là pseudocode của class reactive, không phải implementation đầy đủ.

### 23.3. Không block event loop

Không gọi **block()** tùy tiện từ reactive pipeline để dùng Servlet introspector hoặc external policy DB client. Chọn HTTP client/permission service hỗ trợ reactive hoặc thiết kế scheduler phù hợp theo hướng dẫn framework.

### 23.4. SecurityContext khác nhau

Servlet thường dùng SecurityContextHolder; Reactive dùng Reactor Context/ReactiveSecurityContextHolder. Đừng cache principal vào static/global variable hoặc giả định ThreadLocal tự lan qua reactive tasks.

### 23.5. Kiểm thử WebFlux

WebTestClient có test hỗ trợ OAuth2 opaque token trong các dòng Spring Security phù hợp. Cần tách **mock principal authorization tests** với **reactive introspection integration tests**, như Servlet.

## 24. Unit tests: default scope và custom permission

Có thể unit-test mapper bằng fake delegate chỉ trong **test code**. Fake delegate không được đưa vào production vì nó tạo principal không gọi AS.

### 24.1. Fixed Clock

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

Dùng fake Clock để các trường hợp exp quyết định không phụ thuộc ngày chạy.

### 24.2. Verified-like principal trong test

~~~java
OpaqueTokenIntrospector stub = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    );

OrdersAuthorityMappingIntrospector subject =
    new OrdersAuthorityMappingIntrospector(stub, fixed);

OAuth2AuthenticatedPrincipal result =
    subject.introspect("TEST_ONLY_OPAQUE_TOKEN");

assertTrue(result.getAuthorities().stream()
    .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));

assertTrue(result.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_VIEW".equals(a.getAuthority())));

assertFalse(result.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_CREATE".equals(a.getAuthority())));
~~~

Đây là đoạn bên trong một **JUnit test** với imports phù hợp; không phải code production. Nó kiểm tra mapper **không biến read thành write**.

### 24.3. Reject wrong audience

~~~java
OpaqueTokenIntrospector wrongAudience = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("payments-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        wrongAudience, fixed).introspect("TEST_TOKEN"));
~~~

### 24.4. Reject expired

~~~java
OpaqueTokenIntrospector expired = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2029-12-31T23:59:59Z")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        expired, fixed).introspect("TEST_TOKEN"));
~~~

### 24.5. Delegate failure không được nuốt

~~~java
OpaqueTokenIntrospector invalid = token -> {
    throw new BadOpaqueTokenException("inactive");
};

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        invalid, fixed).introspect("TEST_INVALID_TOKEN"));
~~~

### 24.6. Unknown scope không tạo PERM_ mới

~~~java
OpaqueTokenIntrospector unknown = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_orders:delete-all"))
    );

OAuth2AuthenticatedPrincipal result =
    new OrdersAuthorityMappingIntrospector(
        unknown, fixed).introspect("TEST_TOKEN");

assertFalse(result.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().startsWith("PERM_")));
~~~

Do custom mapper **giữ SCOPE_ gốc**, unknown SCOPE_ có thể vẫn có mặt. Nhưng không có endpoint nào nên cấp quyền dựa trên wildcard hoặc prefix bất cẩn; nếu policy cần chặn unknown scopes hoàn toàn, bổ sung validation và test tương ứng.

### 24.7. Cần test thêm

- Null/empty/sai kiểu aud, exp.
- Boundary now=exp.
- Existing PERM_ authority và duplicate prevention.
- Role claim không có hoặc unknown.
- Scope casing mismatch.
- Token read không cấp write.
- Multi-tenant role không xuyên tenant.
- AS outage không trả principal fallback.

## 25. MockMvc: test authorization khác test introspection

Spring Security Test cung cấp **SecurityMockMvcRequestPostProcessors.opaqueToken()** để test controller với principal đã được giả lập.

### 25.1. Test có scope

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
    .andExpect(status().isOk());
~~~

Test giả định domain fixtures đúng và request được phép. **opaqueToken() không gọi AS** để xác minh token thật.

### 25.2. Test thiếu scope

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read")
        )))
    .andExpect(status().isForbidden());
~~~

Nếu trả 200, có thể route chưa được bảo vệ bởi authority rule hoặc thiếu method security. Phải kiểm cấu hình thực tế.

### 25.3. Test mapping-generated PERM_

~~~java
OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read"),
            new SimpleGrantedAuthority("PERM_ORDER_VIEW")
        )
    );

mvc.perform(get("/orders/123")
    .with(opaqueToken().principal(principal)));
~~~

Dùng để test method authorization khi đã có authorities. **Không chứng minh mapper custom chạy** — cần test mapper riêng.

### 25.4. Test header-to-AS path

Muốn kiểm filter thật đọc Authorization và introspector được gọi, gửi:

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_OPAQUE_TOKEN"));
~~~

Cấu hình test SecurityFilterChain thực và mock/test-only introspector ở boundary để verify exact token. Sau đó có AS integration test riêng kiểm actual HTTP introspection.

### 25.5. Không lấy mock opaqueToken làm production policy

Nếu viết unit tests chỉ chèn ROLE_ADMIN principal rồi endpoint trả 200, điều đó không chứng minh AS có thể xác minh role. Cần kiểm đủ **nguồn authorities** và AS/RS contract.

## 26. Integration tests cho mapping và AS

Một mock Introspector trả principal giả chỉ test policy trong app; cần kiểm AS HTTP response thật hoặc một AS stub đáng tin để xác minh các boundary.

### 26.1. Positive AS case

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Mốc exp cố định chỉ minh họa. Trong test thực, tạo exp theo test Clock để bài test không thất bại vì ngày tháng thay đổi.

### 26.2. Negative cases

- active=false.
- Token expired.
- Wrong audience.
- Missing aud hoặc exp khi required.
- Malformed scope/exp.
- AS trả 401/403 cho introspection caller.
- AS trả 500, 429 hoặc timeout.
- AS TLS certificate sai.
- Token thuộc refresh/ID class.
- Scope read dùng cho write.
- Same subject hai access tokens có scopes khác nhau.
- Cache stale sau revoke.
- Sender constraint proof sai hoặc thiếu.

### 26.3. Kiểm verified claims không bị Client thay

Thử thêm HTTP headers:

~~~http
X-Role: ROLE_ADMIN
X-Scope: orders:write
X-Tenant-ID: tenant-b
~~~

và xác nhận chúng **không tự thay đổi** authorities của principal nếu không có trusted delegation architecture.

### 26.4. Các quan sát an toàn

Đo latency, cache hit, AS unavailable rate, audience mismatch, denied actions và role-map policy version. Không log raw token, Client secret, request body introspection hoặc cả attributes map.

## 27. Case study 1: order-web đọc đơn hàng

### 27.1. Bối cảnh

~~~text
Authorization Server: auth.example.vn
Resource Server: orders-api
Token format: opaque
Audience required: orders-api
Scope: orders:read
Tenant: tenant-a
Policy mapping:
  SCOPE_orders:read -> PERM_ORDER_VIEW
~~~

### 27.2. Token introspection

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "tenant_id": "tenant-a"
}
~~~

### 27.3. Mapping result

~~~text
principal.name = user-42

authorities:
  SCOPE_orders:read
  PERM_ORDER_VIEW
~~~

### 27.4. Domain check

Request **GET /orders/123** chỉ được phép nếu order 123 thuộc tenant-a và user-42 hoặc delegation hợp lệ có quyền truy cập.

### 27.5. Tấn công dùng token của tenant khác

Nếu token đúng scope, đúng audience nhưng target order thuộc tenant-b, method authorization scope có thể pass; **domain authorization phải deny**.

### 27.6. Tấn công đổi scope từ query

Request có **?scope=orders:write** không khiến principal có PERM_ORDER_CREATE. Mapper chỉ tin scopes mà AS đã xác minh.

## 28. Case study 2: báo cáo nhạy cảm và role auditor

### 28.1. Policy

Để xuất báo cáo nội bộ, hệ thống yêu cầu:

~~~text
SCOPE_reports:export
AND ROLE_ORDER_AUDITOR from trusted policy
AND report belongs to actor's tenant
AND export permitted by data classification
~~~

### 28.2. Token chỉ có scope

~~~json
{
  "active": true,
  "scope": "reports:export",
  "aud": ["orders-api"],
  "sub": "user-99"
}
~~~

Nếu không có ROLE_ORDER_AUDITOR đáng tin thì **deny**; không tự cấp role khi scope chứa từ “export”.

### 28.3. Role chỉ ở tenant khác

Nếu user-99 là auditor tenant-a nhưng báo cáo thuộc tenant-b, không được cấp quyền cross-tenant chỉ bằng ROLE_ORDER_AUDITOR toàn cục. Chính sách tenant phải được kiểm tra.

### 28.4. Khi role bị revoke

Có thể cần revalidation/permission service trước thao tác xuất dữ liệu, thay vì dựa hoàn toàn vào cached authority của access token còn hạn.

### 28.5. Audit events

Ghi safe event có actor reference và outcome, không ghi raw access token hoặc toàn bộ introspection response. Hạn chế metadata PII theo policy.

## 29. Case study 3: mapping nhầm quyền giữa các Client

### 29.1. Hai token của cùng subject

~~~text
Token A:
  sub=user-42
  aud=orders-api
  scope=orders:read

Token B:
  sub=user-42
  aud=orders-api
  scope=profile:read
~~~

Nếu một cache permissions dùng **sub=user-42** làm key và lưu kết quả authority mapping của Token A, Token B có thể được trả về **PERM_ORDER_VIEW** dù không có scope orders:read.

### 29.2. Root cause

Hệ thống nhầm **user identity** với **per-token authorization decision**. Cùng subject không có nghĩa mỗi access token đều có cùng scopes, expiration, audience, sender-binding hoặc Client.

### 29.3. Cách sửa

- Cache verified token state theo token fingerprint có bảo vệ.
- Namespace theo issuer, audience, tenant và policy version.
- TTL không vượt exp, giới hạn revocation lag.
- Không gộp authorities của nhiều tokens chỉ vì cùng sub.
- Có test khẳng định Token B không nhận PERM_ORDER_VIEW.
- Nếu cần role độc lập token, kiểm rõ cách nó kết hợp với token scope.

### 29.4. Một biến thể nghiêm trọng

Token Client A có scope reports:export; Token Client B của cùng user chỉ có profile:read. Nếu cache authority theo user và không scope theo token, quyền export có thể bị áp cho token không có phạm vi đó.

**Bài học:** Authority mapping phải gắn với **token đã được AS xác minh và đúng ngữ cảnh Resource Server**, không suy từ subject trùng.

## 30. Logging và auditing authority mapping

### 30.1. Không log raw token hoặc toàn bộ principal

Sai:

~~~java
logger.info("Token={} principal={}", rawToken, principal);
~~~

Opaque access token là Bearer credential; ghi nó có thể tạo đường replay. Principal attributes cũng có thể chứa sub, tenant, Client ID, exp và thông tin nội bộ.

### 30.2. Safe structured event

~~~json
{
  "event": "oauth_authorization_decision",
  "request_id": "req-52af",
  "service": "orders-api",
  "route_template": "/orders/{id}",
  "auth_outcome": "allowed",
  "policy_version": "orders-v2",
  "required_permission": "PERM_ORDER_VIEW",
  "audience_valid": true,
  "mapping_rule": "orders-read-to-view",
  "duration_ms": 16
}
~~~

Ví dụ chỉ gồm những trường được duyệt. **Không gắn token/fingerprint không cần thiết** vào mọi log event.

### 30.3. Metrics phù hợp

| Metric | Ý nghĩa |
|---|---|
| oauth_authorization_decision_total | Allowed/denied theo policy |
| authority_mapping_unknown_scope_total | Scope không có custom mapping |
| authority_mapping_invalid_claim_total | Claim sai type/schema |
| token_audience_mismatch_total | Token dành resource khác |
| introspection_latency_ms | Độ trễ AS/RS |
| introspection_cache_hit_total | Sử dụng verified cache |
| authorization_policy_version | Theo dõi thay đổi mapping |
| access_denied_scope_total | Thiếu scope |
| access_denied_object_total | Không đủ object permission |

Metrics labels nên dùng enum service/reason/route, không dùng raw token hoặc user ID có độ phân tách cao.

### 30.4. Audit quyền nhạy cảm

Với export, impersonation hoặc hành động admin, audit log cần ai làm gì, trên đối tượng nào, kết quả, thời điểm và policy decision ID. Không vì audit mà ghi raw credentials hoặc key; nếu cần tương quan token, sử dụng định danh pseudonymous có kiểm soát.

### 30.5. Phát hiện mapping drift

Khi AS thay scope names, chính sách ROLE_ hoặc tenant metadata, cần cảnh báo khi mapping outcomes thay đổi bất thường: tỷ lệ denied tăng, unknown scopes tăng hoặc role mapping phình rộng ngoài dự kiến.

## 31. Những lỗi thường gặp và hậu quả

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi role và scope là một | Quyền nghiệp vụ và quyền OAuth bị trộn | Tách namespaces |
| Dùng hasRole cho SCOPE_ | Policy không khớp | hasAuthority chính xác |
| Dùng startsWith("SCOPE_orders") | Read có thể suy thành write/admin | Exact match/allowlist |
| Map ROLE_ADMIN từ Client header | Privilege escalation | Trusted AS/policy |
| Map role từ claim không có thẩm quyền | Người dùng có thể tự nâng quyền | Claim provenance contract |
| Mặc định cấp ROLE_USER khi scope thiếu | Mở quyền không có căn cứ | Deny by default |
| Bỏ audience validation | Cross-resource token replay | Enforce RS aud |
| Không kiểm token class | Refresh/ID token confusion | AS/RS token profile |
| Coi active=true là đủ mọi API | Sai quyền resource | Aud/exp/scope/ownership |
| Coi getName là user ID mọi grant | Nhầm workload với end-user | Validate actor type |
| Chỉ kiểm scope, bỏ ownership | BOLA/IDOR | Domain authorization |
| Dùng role tenant-a cho tenant-b | Cross-tenant access | Tenant-scoped policy |
| Scope unknown tự sinh permission | Quyền mới không review | Explicit mapping table |
| Replace authorities mà không migration | Endpoint cũ mất/đổi quyền | Regression tests |
| Preserve authority từ untrusted delegate | Thừa hưởng ROLE_ADMIN giả | Verify delegate |
| Catch AS timeout rồi cấp fallback role | Authentication bypass | Fail closed |
| Cache theo sub, không theo token | Token ít scope thừa hưởng token nhiều scope | Token/context cache key |
| Cache không giới hạn exp | Token hết hạn vẫn dùng | TTL và invalidation |
| Cache không có mapping version | Quyền cũ tồn tại sau policy change | Versioned cache |
| DPoP token nhưng bỏ key proof | Sender binding bypass | RFC 9449 validation |
| JWT converter dùng trong opaque path | Mapping không chạy như mong đợi | Opaque introspector decorator |
| Test chỉ MockMvc opaqueToken() | Bỏ qua AS verification | Unit + AS integration tests |
| Log raw token/attributes | Token leakage và PII exposure | Safe structured events |
| Multi-AS cùng scope name không kiểm contract | Scope semantics conflict | Per-issuer mapping |

### 31.1. Không coi tên scope là một ngôn ngữ lập trình

Những tên như **orders:read**, **orders:write**, **orders:admin**, **orders:** chỉ là strings theo hợp đồng AS/API. Tránh parser tự suy cấp quyền dựa trên dấu hai chấm hoặc hậu tố.

### 31.2. Phân biệt policy bug và authentication bug

Nếu token được introspect đúng nhưng endpoint cho phép xóa order chỉ vì SCOPE_orders:read, đó là **authorization/mapping bug**. Nếu custom introspector chấp nhận một chuỗi token bất kỳ, đó là **authentication bypass**. Cả hai nghiêm trọng nhưng cần xử lý đúng nơi.

## 32. Ma trận kiểm thử authority mapping

| Trường hợp | Kết quả mong đợi |
|---|---|
| Active token, đúng aud, chưa exp, scope read | Có SCOPE_orders:read |
| Mapper allowlist có rule read → view | Thêm PERM_ORDER_VIEW |
| Token chỉ có scope read | Không có PERM_ORDER_CREATE |
| Token chỉ có scope write | Không tự có ROLE_ADMIN |
| Scope khác case | Không tự cấp quyền tương đương |
| Scope unknown | Không có PERM_ mới từ allowlist |
| Không có scope | Không tự cấp scope hoặc role mặc định |
| Claim scope sai type | Không parse bừa thành quyền |
| Delegate trả active=false dưới dạng exception | Không tạo principal |
| Delegate báo token invalid | Không nuốt exception |
| AS timeout | Không tạo principal fallback |
| AS caller credential sai | Không tin metadata |
| Sai audience | Reject |
| Thiếu aud khi RS require | Reject |
| Aud dạng String đúng | Chấp nhận nếu policy cho phép |
| Aud dạng Collection chứa đúng API | Chấp nhận nếu các check khác pass |
| Aud dạng Number | Reject |
| Exp ở tương lai | Có thể pass |
| Exp đúng now | Reject |
| Exp trước now | Reject |
| Exp missing khi RS require | Reject |
| Exp kiểu bất thường | Reject theo policy |
| Token đã revoke | Không chấp nhận ở introspection mới |
| Positive cache còn trước TTL | Hành vi trong revocation budget |
| Cache sau exp | Không dùng |
| Token B cùng sub nhưng scope thấp hơn Token A | Không thừa hưởng authorities |
| Cache key không chứa issuer/aud | Test phát hiện context leak |
| Mapping policy version đổi | Cache được invalidated/namespaced |
| App role claim trusted và đúng audience | Có thể map theo allowlist |
| App role claim unknown | Không tạo role |
| Role từ X-Role header | Bị bỏ qua |
| Role tenant-a gọi order tenant-b | Deny |
| Scope đúng nhưng object thuộc user khác | Deny |
| Client-only token gọi user-only route | Deny nếu yêu cầu delegated user |
| HTTP route read | Requires SCOPE_orders:read |
| HTTP route write | Requires SCOPE_orders:write |
| @PreAuthorize chưa enable | Integration test phát hiện guard thiếu |
| hasRole vs hasAuthority | Đúng naming convention |
| Method OR policy | Test cả từng quyền độc lập |
| Method AND policy | Thiếu một quyền bị deny |
| DPoP token thiếu proof | Reject, không downgrade |
| DPoP JWK không match cnf.jkt | Reject |
| mTLS token không match cert | Reject |
| MockMvc opaqueToken() cấp SCOPE_ | Controller authz test pass đúng policy |
| MockMvc không có SCOPE_ cần thiết | Deny |
| AS HTTP stub active=false | Không tạo trusted principal |
| AS HTTP timeout | Fail closed |
| Token được ghi trong log lỗi | Security test phải fail |
| Principal attributes chứa PII | Không trả toàn bộ ra API |
| Multi-AS scope collision | Per-issuer policy kiểm đúng |
| Policy role bị revoke | Không dùng cache quá freshness budget |

### 32.1. Ba cấp độ kiểm thử

~~~text
Unit:
  scope -> permission mapping
  unknown scope / no role escalation
  wrong audience / expired / malformed claims

Spring integration:
  SecurityFilterChain
  @PreAuthorize
  Controller @AuthenticationPrincipal
  MockMvc opaqueToken() for authz

AS integration:
  Actual/token stub HTTP introspection
  caller credentials, TLS, active=false
  aud/exp/scope, revocation, outage, cache
~~~

**MockMvc opaqueToken() có thể chèn principal vào SecurityContext**, không phải bằng chứng AS xác minh token. Tách test authority mapping khỏi test HTTP introspection.

### 32.2. Kiểm thử không dùng production token

Sử dụng fake tokens và AS staging được kiểm soát. Không copy live access token, refresh token hay Client secret vào test fixture/CI logs.

## 33. Checklist cho production

### 33.1. Authentication trước mapping

- [ ] OpaqueTokenIntrospector có delegate xác minh thật với AS.
- [ ] AS endpoint được tin cậy và xác minh TLS.
- [ ] Introspection caller có credential và quyền giới hạn.
- [ ] Token active, đúng class/issuer/aud/exp theo AS–RS contract.
- [ ] Không tạo principal khi token invalid hoặc AS unavailable.
- [ ] Không cấp quyền từ header/body/query do Client tự khai.

### 33.2. Authority policy

- [ ] Dùng ánh xạ SCOPE_ mặc định khi đáp ứng nhu cầu.
- [ ] Phân biệt OAuth scopes, ROLE_ và PERM_.
- [ ] Dùng exact match, không substring/prefix để nâng quyền.
- [ ] Unknown scope không tạo custom permission.
- [ ] Role claims có provenance/authority contract.
- [ ] Không cấp ROLE_ADMIN từ profile fields không tin cậy.
- [ ] Mapping augment/replace có quyết định và migration tests.
- [ ] Scope write không tự suy delete-all/admin.
- [ ] Audience/issuer context được giữ trong multi-AS.
- [ ] Client-only và delegated user tokens được phân biệt.

### 33.3. Authorization và lifecycle

- [ ] HTTP/method rules dùng đúng hasAuthority/hasRole.
- [ ] @EnableMethodSecurity bật nơi cần.
- [ ] Domain service kiểm tenant và object ownership.
- [ ] Privileged operations có policy riêng và audit.
- [ ] Cache key theo token, issuer, audience, policy version.
- [ ] Không cache verified data vượt exp/revocation budget.
- [ ] Policy/role changes có invalidation/refresh strategy.
- [ ] DPoP/mTLS proof được kiểm tra bên ngoài authority mapping.
- [ ] AS outage không khiến API fail open.
- [ ] Logs không chứa raw token/Client secret/principal attributes.

### 33.4. Tests và vận hành

- [ ] Unit tests read-only scope không có write permission.
- [ ] Tests sai audience/expired/invalid claim.
- [ ] Tests unknown scope và role claim bị chặn.
- [ ] Tests token khác nhau cùng subject không dùng chung quyền.
- [ ] Tests role đúng tenant nhưng sai object bị deny.
- [ ] Tests Spring method security và FilterChain.
- [ ] AS integration tests bao phủ active=false và outage.
- [ ] Có monitoring mapping failure/unknown scopes/policy version.
- [ ] Kiểm tra Java API theo Spring Security BOM/version thực tế.

## 34. Câu hỏi tự kiểm tra

1. Authority mapping nằm giữa authentication và authorization như thế nào?
2. OAuth scope, GrantedAuthority, role và domain permission khác nhau ra sao?
3. Vì sao SCOPE_orders:read không tự cho phép đọc mọi order?
4. Spring Security opaque token thường gắn tiền tố gì với scope?
5. hasAuthority khác hasRole thế nào khi kiểm OAuth scope?
6. Tại sao không được dùng startsWith("SCOPE_orders") để cấp quyền?
7. getAttributes() và getAuthorities() khác chức năng thế nào?
8. Nếu AS trả scope dạng String còn Spring normalize thành Collection, code tự parse dễ sai ở đâu?
9. OpaqueTokenIntrospector làm gì trước custom mapping?
10. Vì sao không tự tạo DefaultOAuth2AuthenticatedPrincipal cho mọi token?
11. RFC 7662 có yêu cầu mọi response phải có aud/exp không?
12. Khi metadata bắt buộc thiếu, policy RS nên phản ứng thế nào?
13. Token class và token_type_hint khác nhau thế nào?
14. Khi nào cần PERM_ thay vì dùng SCOPE_ trực tiếp?
15. Unknown scope nên có custom permission không?
16. Augment và replace authorities khác nhau như thế nào?
17. Vì sao role mapping phải có nguồn cấp role được tin cậy?
18. Client-controlled role claim có thể gây privilege escalation ra sao?
19. Một principal name có luôn là end-user ID không?
20. Multi-issuer cần xét issuer và sub đồng thời vì sao?
21. Scope trùng tên giữa hai AS có tự đồng nghĩa không?
22. Vì sao tenant authorization không chỉ là ROLE_TENANT_ADMIN?
23. AND và OR trong @PreAuthorize cho quyền khác nhau thế nào?
24. Vì sao role nội bộ không tự vượt giới hạn OAuth scope?
25. Hai access tokens cùng user có thể có authorities khác nhau không?
26. Tại sao cache chỉ theo sub là không an toàn?
27. Cache TTL cần giới hạn theo exp và revocation thế nào?
28. Mapping policy version nên tham gia cache key vì sao?
29. DPoP/mTLS proof validation có được thay bằng authority mapping không?
30. AS timeout và token active=false khác nhau thế nào?
31. MockMvc opaqueToken() có kiểm HTTP introspection thật không?
32. Làm sao test wrong-audience, expired và unknown-scope?
33. Cần audit những sự kiện nào khi cấp quyền export/admin?
34. Lỗi mapping scope read thành admin khác lỗi chấp nhận token bất kỳ thế nào?
35. Ba tầng test nào giúp bảo đảm cả mapping lẫn token verification?

**Ghi nhớ:** **Authority mapping không cấp quyền từ khoảng không.** Trong Spring Security Resource Server dùng **opaque access token**, quyền phải đến từ **metadata đã được Authorization Server xác minh qua introspection** và một chính sách ánh xạ được duyệt. Mặc định, OAuth scopes thường trở thành **SCOPE_** GrantedAuthorities; các **ROLE_** và **PERM_** bổ sung phải có nguồn thẩm quyền, exact allowlist và kiểm thử chống nâng quyền. Trước khi dùng authorities, RS phải bảo đảm token active, đúng class, issuer, audience và chưa hết hạn; sau đó vẫn cần kiểm scope, tenant, ownership và sender proof nếu có. Cache làm giảm chi phí introspection nhưng có nguy cơ giữ quyền cũ sau revocation. **Không tạo principal giả khi AS lỗi, không cấp quyền từ untrusted request, và không coi scope là toàn bộ object-level authorization.**

## Tài liệu tham khảo

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): principal và SCOPE_ authority mapping mặc định.
- [Spring Security — OAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): name, attributes và authorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructor và getters.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): verified principal contract.
- [Spring Security — SpringOpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation và builder.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @EnableMethodSecurity, @PreAuthorize và authority checks.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): mock opaque token principal/authorities.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection và WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp, sub và caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, grants và OAuth actors.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transmission và error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Resource audience restrictions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange và delegation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof validation và sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth hiện đại.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken object-level authorization và access control.

**Lưu ý phiên bản:** Spring Security đổi một số API và cách khởi tạo qua các dòng 5.x, 6.x và 7.x. Các ví dụ sử dụng Java/Spring Security hiện đại để minh họa contract và policy; cần đối chiếu với **Javadoc và BOM thực tế**, chạy tests và kiểm tra exact authorities được framework tạo trước khi triển khai production. Vòng Content QA học thuật chuyên sâu thuộc STEP 6, không phải phạm vi của bước viết này.
