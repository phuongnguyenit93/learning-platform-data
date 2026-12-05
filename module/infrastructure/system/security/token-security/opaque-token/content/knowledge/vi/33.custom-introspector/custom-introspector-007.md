# Thêm authority

## 1. Vì sao cần thêm authority vào opaque token Resource Server?

Trong OAuth 2.0, client trình một **opaque access token** cho Resource Server (RS). Khác với JWT tự chứa claims, opaque token thường chỉ là một chuỗi không cho RS biết user, scopes, audience hay trạng thái. RS có thể gọi **Authorization Server (AS)** qua **token introspection endpoint** theo RFC 7662 để xác minh token và nhận metadata được phép.

Spring Security Servlet thường biến introspection response thành một đối tượng `OAuth2AuthenticatedPrincipal`, gồm attributes và các `GrantedAuthority`. Từ claims `scope`, Spring thường ánh xạ sang những authority có prefix `SCOPE_`, ví dụ `orders.read` thành `SCOPE_orders.read`. Nhưng ứng dụng có thể cần một số quyền **được suy ra từ chính sách đáng tin** như `PERMISSION_ORDER_EXPORT` hoặc `ROLE_ORDER_MANAGER`, không trùng hoàn toàn với OAuth scopes.

**Thêm authority** là bước **làm giàu kết quả xác thực bằng các quyền ứng dụng hợp lệ và có giới hạn**, sau khi token và metadata nguồn đã được xác minh. Không phải là thao tác lấy một string bất kỳ từ JSON rồi gắn `ROLE_ADMIN`.

Ví dụ AS trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

RS có thể tạo một tập authorities sau khi kiểm tra đầy đủ:

~~~text
SCOPE_orders.read
SCOPE_orders.export
PERMISSION_ORDER_EXPORT  # Chỉ khi scope + role + policy cùng hợp lệ
~~~

Khi controller hoặc service kiểm tra:

~~~java
@PreAuthorize("hasAuthority('PERMISSION_ORDER_EXPORT')")
public ExportFile exportOrders(...) { /* ... */ }
~~~

thì authority bổ sung có thể biểu diễn một điều kiện **nội bộ của Orders API**. Tuy nhiên quyền export **còn phải bị giới hạn bởi tenant, owner, phạm vi bản ghi, trạng thái nghiệp vụ và chính sách dữ liệu** nếu những điều kiện này áp dụng.

Đây là bài **Thêm authority** thuộc chương **Custom introspector** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là mở rộng `OpaqueTokenIntrospector` trong Spring Boot mà vẫn giữ nguyên các yêu cầu kiểm tra opaque token qua RFC 7662, scope, audience, thời hạn, revocation, caching, quyền riêng tư và fail-closed.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **scope, authority, role, permission, claim và business ACL**.
2. Giải thích luồng `BearerTokenAuthenticationFilter → OpaqueTokenIntrospector → OAuth2AuthenticatedPrincipal → Authentication → AuthorizationFilter`.
3. Giữ authorities mặc định `SCOPE_*` và thêm authorities bằng **allowlist**, không nâng quyền tùy ý.
4. Tạo `DefaultOAuth2AuthenticatedPrincipal` mới mà vẫn giữ name, attributes và authorities đáng tin.
5. Ràng buộc authority được thêm với **issuer, audience, token lifetime, AS contract, client/subject và tenant**.
6. Phân biệt lỗi introspection với token thiếu quyền; hiểu khi nào trả HTTP 401, 403 và lỗi phụ thuộc AS.
7. Kiểm thử custom introspector, chu kỳ cấp/quản lý authority, revocation/cache và negative security cases.

## 2. Authority nằm ở đâu trong luồng xác minh opaque token?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant BF as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant CI as Custom OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as Authorization / Business ACL
    C->>BF: Authorization Bearer T1
    BF->>P: BearerTokenAuthenticationToken(T1)
    P->>CI: introspect(T1)
    CI->>AS: POST introspect + RS credentials
    AS-->>CI: active, scopes, aud, iss, roles, exp
    CI->>CI: Delegate validates; policy checks; authority mapping
    CI-->>P: OAuth2AuthenticatedPrincipal + GrantedAuthority
    P-->>BF: BearerTokenAuthentication
    BF->>AZ: Authenticated principal + authorities
    AZ-->>C: Allow / 401 / 403 theo kết quả
~~~

**Điểm tin cậy quan trọng:** Custom introspector **không được tạo principal trước khi token được AS xác minh**. Một chuỗi token có prefix hợp lệ hoặc một JSON được client gửi trực tiếp chưa phải dữ liệu đáng tin.

### 2.1. Năm đối tượng dễ nhầm

| Đối tượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **OAuth scope** | Phạm vi ủy quyền AS cấp cho token, theo hợp đồng của API | `orders.read`, `orders.export` |
| **Spring `GrantedAuthority`** | Giá trị mà `AuthorizationManager` / `hasAuthority` kiểm tra | `SCOPE_orders.read`, `PERMISSION_ORDER_EXPORT` |
| **Role ứng dụng** | Nhóm quyền theo policy nội bộ, có thể được AS cung cấp như custom claim | `ORDER_MANAGER` |
| **Business permission** | Quyền hành động nghiệp vụ cụ thể, có thể điều kiện hóa theo dữ liệu | Export các order được phép của tenant |
| **ACL/ABAC policy** | Quyết định quyền trên *đối tượng và ngữ cảnh cụ thể* | user-42 được export order 123 trong tenant-A |

Một scope có thể tạo một authority, nhưng **không mọi authority đều là OAuth scope**; một role có thể mở ra permissions, nhưng **role thường không tự chứng minh quyền trên mọi bản ghi**.

### 2.2. Authorization khác authentication

~~~text
Authentication:
    token T1 là active, đúng issuer/audience/time, principal=user-42

Authority enrichment:
    thêm PERMISSION_ORDER_EXPORT theo policy đã duyệt

Authorization:
    endpoint yêu cầu permission đó

Business ACL:
    user-42 có quyền export đúng tenant/order được chọn không?
~~~

Nếu hệ thống bỏ qua bước đầu và tự map role từ một header `X-Role: ADMIN` do client gửi, đó là **privilege escalation** chứ không phải “custom introspection”.

## 3. Spring Security mặc định đã có `SCOPE_*`

Với opaque token, Spring Security cấu hình sẵn introspection thường:

1. Gọi AS bằng credentials của RS.
2. Chỉ chấp nhận token mà AS xác nhận active.
3. Đọc claim `scope` và ánh xạ mỗi scope thành `GrantedAuthority` với prefix `SCOPE_`.
4. Tạo `OAuth2AuthenticatedPrincipal` và `BearerTokenAuthentication`.
5. Gắn Authentication vào `SecurityContext` cho authorization.

Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders.read orders.export"
}
~~~

cho authorities thông thường:

~~~text
SCOPE_orders.read
SCOPE_orders.export
~~~

Một số phiên bản Spring Security có thêm **authentication-factor authority** như `FACTOR_BEARER` trên Authentication. Vì vậy khi kiểm thử, nên assert **sự hiện diện của các authority cần thiết**, không giả định `authentication.getAuthorities()` chứa đúng hai phần tử và không có gì khác.

### 3.1. Không cần tự map scopes lần thứ hai

Nếu chỉ muốn:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
~~~

thì thường **không cần custom introspector**: Spring đã hiểu `scope`. Chỉ mở rộng khi có một yêu cầu khác biệt đủ rõ, chẳng hạn:

- Scope cộng với trusted role thành quyền xuất báo cáo.
- AS có custom claim đã được phê duyệt nhưng framework mặc định không chuyển thành authority.
- Ứng dụng dùng namespace authority nội bộ, cần map từ semantics có hợp đồng.
- Cần giới hạn roles theo resource/tenant/client ID đã được xác minh.
- Cần lọc hoặc thu hẹp quyền mà AS trả về cho đúng RS.

Đừng thêm custom code vào authentication boundary chỉ để đổi tên một `hasAuthority`, nếu có thể viết authorization rule rõ ràng bằng API chuẩn.

### 3.2. `hasAuthority` và `hasRole` không tương đương

~~~java
hasAuthority("SCOPE_orders.read")
hasAuthority("PERMISSION_ORDER_EXPORT")
hasAuthority("ROLE_ORDER_MANAGER")
hasRole("ORDER_MANAGER")
~~~

Với prefix role mặc định thường gặp, `hasRole("ORDER_MANAGER")` kiểm tra authority `ROLE_ORDER_MANAGER`, **không phải** `ORDER_MANAGER` hay `SCOPE_ORDER_MANAGER`.

Trong khi đó `hasAuthority("PERMISSION_ORDER_EXPORT")` kiểm tra **chuỗi chính xác**. Không tự thêm prefix `ROLE_` / `SCOPE_` vào claims chưa tin cậy.

### 3.3. Không suy write từ read, delete từ write

Scope OAuth là **các giá trị độc lập** theo hệ thống. AS có thể định nghĩa `orders.write` khác `orders.read`, `orders.delete` và `orders.refund`. Một mapper:

~~~text
if scope == orders.write:
    add ROLE_ADMIN
~~~

là nguy hiểm nếu không có hợp đồng và approval rõ, vì biến một quyền viết hẹp thành quyền quản trị hệ thống rộng.

## 4. Introspection response: dữ liệu nào có thể dùng để cấp authority?

AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

**RFC 7662 chỉ bắt buộc `active`** trong successful introspection response. Những trường như `scope`, `iss`, `aud`, `exp` là tùy chọn theo chuẩn nhưng có thể **bắt buộc theo hợp đồng AS–RS cụ thể**. `roles` là **custom claim**, không phải field role chuẩn bắt buộc trong RFC 7662.

### 4.1. Phân loại claims trước khi sử dụng

| Trường | Tác dụng | Rủi ro nếu xử lý sai |
| --- | --- | --- |
| `active` | Xác định token được AS đánh giá active | HTTP 200 bị hiểu thành active dù `active:false` |
| `iss` | Định danh AS đáng tin | Nhận issuer giả/khác tenant rồi map quyền cao |
| `aud` | Ràng buộc tài nguyên được dùng token | Dùng Payments token để lấy role tại Orders |
| `exp`, `nbf` | Thời hạn sử dụng token | Token hết hạn hoặc chưa active vẫn được cấp quyền |
| `scope` | Quyền OAuth đã cấp | Parse bằng substring hoặc tự diễn giải hierarchy |
| `roles` | Role extension theo hợp đồng riêng | Cấp `ROLE_ADMIN` từ string do client điều khiển |
| `permissions` | Extension mô tả quyền | Tin quyền không có ranh giới audience/tenant |
| `sub` | Chủ thể token | Nhầm subject hai issuers/tenant hoặc dùng username thay subject |
| `client_id` | OAuth client gốc được cấp token | Nhầm với RS introspection client ID |
| `tenant_id` | Tenant được AS xác thực nếu contract bảo đảm | Tin raw `X-Tenant-ID`, gây cross-tenant access |
| `cnf` | Sender binding metadata theo profile | Có claim nhưng RS bỏ qua proof DPoP/mTLS |

**Nguồn duy nhất không phải HTTP client tự khai**: custom roles/permissions dùng để nâng quyền phải đến từ **AS đáng tin hoặc một authorization service nội bộ đáng tin được RS truy vấn có xác thực**, không lấy từ request JSON, URL query hay headers mà attacker sửa được.

### 4.2. Không tạo authorities khi `active:false`

~~~json
{"active": false}
~~~

Một custom `OpaqueTokenIntrospector` đúng phải **để delegate từ chối token inactive**, không trả principal “chưa có roles”, không tự đổi response thành `active:true`. Theo RFC 7662, AS không nên tiết lộ thêm metadata khi token không active.

### 4.3. Vai trò của claim conversion

Trong Spring, response JSON có thể được chuẩn hóa thành kiểu Java:

- `scope` → collection của các scope strings.
- `aud` → collection trong một số implementation.
- `exp` / `iat` / `nbf` → `Instant` nếu delegate chuẩn hóa.
- `iss` → String hoặc `URI` tùy implementation/version.
- `roles` custom → `List`, `String` hoặc cấu trúc khác tùy AS contract.

Đừng viết:

~~~java
String scope = (String) principal.getAttribute("scope");
~~~

rồi mặc định luôn đúng. Khi sử dụng **đã được Spring xác thực**, để kiểm scope hãy ưu tiên `principal.getAuthorities()` với `SCOPE_*` exact matching. Với custom claims, phải **kiểm tra kiểu dữ liệu** trước khi diễn giải.

## 5. Trust boundary: thêm authority chỉ sau những kiểm tra nào?

~~~mermaid
flowchart TD
    T["Opaque Bearer token từ client"] --> AS["Trusted AS introspection qua TLS"]
    AS --> I{"active là Boolean true?"}
    I -->|"Không"| DENY["Không tạo principal"]
    I -->|"Có"| ISS{"Issuer đáng tin?"}
    ISS -->|"Không"| DENY
    ISS -->|"Có"| AUD{"Audience đúng Orders?"}
    AUD -->|"Không"| DENY
    AUD -->|"Có"| TIME{"exp / nbf / binding policy đạt?"}
    TIME -->|"Không"| DENY
    TIME -->|"Có"| M["Giữ SCOPE_* mặc định"]
    M --> R{"Role đúng kiểu, allowlist, scope guard?"}
    R -->|"Có"| ADD["Thêm authority hẹp đã phê duyệt"]
    R -->|"Không"| KEEP["Không thêm quyền cao"]
    ADD --> P["OAuth2AuthenticatedPrincipal"]
    KEEP --> P
    P --> AUTHZ["Route & Method security"]
    AUTHZ --> ACL["Tenant/record ownership & business rules"]
~~~

### 5.1. Các ranh giới tối thiểu

1. **AS endpoint phải được tin cậy**, chọn từ cấu hình; không rút URL từ opaque token hay header của client.
2. **RS introspection caller phải được AS xác thực/ủy quyền**; `client-id` của RS và `client_id` của token gốc có ý nghĩa khác.
3. **Token phải active**; không biến HTTP 200 thành success khi `active:false`.
4. **Issuer/audience phải phù hợp** với Orders RS theo contract hoặc bảo đảm tương đương được chứng minh.
5. **Thời hạn và sender constraint** phải được bảo đảm nếu bắt buộc; thiếu `cnf`/proof không được hạ cấp DPoP/mTLS thành Bearer thuần.
6. **Mapper là allowlist**, không tự tin mọi roles/permissions từ nguồn chưa rõ.
7. **Authorities không thay thế business ACL**; `ROLE_ORDER_MANAGER` không đồng nghĩa xem mọi tenant.

### 5.2. Không dùng substring hoặc tên role giống nhau để cấp quyền

Các phép so sánh sai:

~~~text
if role.contains("ADMIN"): grant ROLE_ADMIN
if scope.contains("orders.read"): grant SCOPE_orders.read
if aud.startsWith("https://api.example.com/orders"): allow
~~~

Chúng có thể match `NON_ADMIN`, `orders.readonly` hoặc `orders.evil`. Cần **exact matching** trên bộ giá trị đã parse hợp lệ, và mapping theo policy có version.

### 5.3. Hợp đồng cho một quyền bổ sung

Ví dụ định nghĩa **`PERMISSION_ORDER_EXPORT`**:

~~~text
Issuer = https://auth.example.com
Audience includes https://api.example.com/orders
Token active and unexpired
Scope contains exact orders.export
Role claim contains exact ORDER_MANAGER
Subject type = user principal (if policy requires)
Tenant binding validated by AS/business service

Then:
  Grant PERMISSION_ORDER_EXPORT

Else:
  Do not grant this authority.
~~~

Đây là **ví dụ chính sách ứng dụng**, không phải quy tắc OAuth chuẩn. Mỗi tổ chức phải phê duyệt nguồn roles, cách cấp scope, tenant isolation và điều kiện hủy quyền.

## 6. Giữ nguyên scopes và chỉ bổ sung những authority cần thiết

### 6.1. Nguyên tắc không xóa nhầm `SCOPE_*`

Khi một delegate trả:

~~~text
principal.getAuthorities():
    SCOPE_orders.read
    SCOPE_orders.export
~~~

Custom mapper có thể thêm:

~~~text
SCOPE_orders.read
SCOPE_orders.export
PERMISSION_ORDER_EXPORT
~~~

Nếu chỉ muốn *thêm* quyền, phải sao chép các authorities đã được delegate xác minh sang collection mới, ví dụ `LinkedHashSet<GrantedAuthority>` để tránh trùng.

**Anti-pattern:**

~~~java
return new DefaultOAuth2AuthenticatedPrincipal(
    principal.getName(),
    principal.getAttributes(),
    List.of(new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"))
);
~~~

Nếu user cũng cần `SCOPE_orders.read`, đoạn này vô tình làm mất scope. Mất authority thường dẫn đến 403 khó hiểu; tệ hơn, các hệ thống thấy role mới và suy nhầm role đó bao phủ toàn bộ scopes.

### 6.2. Không tự gắn role vào `scope` attribute

Không nên sửa:

~~~text
scope="orders.read orders.export"
    -> "orders.read orders.export ROLE_ADMIN"
~~~

vì scope là quyền OAuth đã cấp, trong khi `ROLE_ADMIN` là authority trong domain Spring Security. Thêm authority ở **collection authorities**, không giả mạo scope đã được AS cấp; giữ claims gốc cho audit, hiểu đúng metadata.

### 6.3. Đặt tên authorities với namespace rõ

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| OAuth scope | `SCOPE_orders.read` | AS cấp scope cho token |
| Business permission | `PERMISSION_ORDER_EXPORT` | API suy ra quyền hẹp theo policy |
| Application role | `ROLE_ORDER_MANAGER` | Nhóm quyền ứng dụng được xác minh |
| Tenant-scoped privilege | `PERMISSION_TENANT_A_EXPORT` (chỉ khi mô hình thật sự cần) | Quyền giới hạn tenant, có thể quá nhiều cardinality |
| Authentication factor (framework/version) | `FACTOR_BEARER` | Biểu thị phương thức/factor, **không phải** quyền export |

Không mặc định `ROLE_ADMIN` là “quyền cao nhất” ở mọi module; đặt role/permission theo **đúng resource và action** để tránh role explosion và cross-service privilege escalation.

## 7. Ví dụ Java: custom `OpaqueTokenIntrospector` thêm authority có kiểm soát

Đây là ví dụ Servlet Spring Security sử dụng **decorator/delegate**. Nó không gọi lại introspection thủ công ở controller, không tự tin raw token và không thay thế phần xác thực của Spring.

### 7.1. Chính sách của ví dụ

Orders Resource Server chỉ thêm `PERMISSION_ORDER_EXPORT` khi:

- Delegate đã xác minh token active với AS.
- `iss` là `https://auth.example.com`.
- `aud` chứa đúng `https://api.example.com/orders`.
- `exp` tồn tại và lớn hơn thời điểm hiện tại.
- `nbf` (nếu có) không ở tương lai.
- Có subject không rỗng theo contract user-token.
- Authorities đã xác minh chứa chính xác `SCOPE_orders.export`.
- Custom claim `roles` chứa chính xác `ORDER_MANAGER`.

Không cố đưa tenant/ownership vào trường authority tĩnh. Quyền trên **order cụ thể** vẫn kiểm tra trong service.

### 7.2. Implementation hoàn chỉnh theo hợp đồng đã nêu

~~~java
package example.orders.security;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SafeAuthorityIntrospector
        implements OpaqueTokenIntrospector {

    private static final String REQUIRED_SCOPE = "SCOPE_orders.export";
    private static final String REQUIRED_ROLE = "ORDER_MANAGER";
    private static final String ADDED_PERMISSION = "PERMISSION_ORDER_EXPORT";

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public SafeAuthorityIntrospector(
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
        // Delegate là nguồn xác minh token; inactive/error phải ném exception.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Map<String, Object> claims = principal.getAttributes();

        validateIssuer(claims.get("iss"));
        validateAudience(claims.get("aud"));
        validateTime(claims.get("exp"), claims.get("nbf"));

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        // Không suy quyền từ role nếu không có scope gốc đã được AS cấp.
        boolean hasScope = authorities.stream()
            .anyMatch(a -> REQUIRED_SCOPE.equals(a.getAuthority()));

        boolean hasRole = containsTrustedRole(claims.get("roles"));

        Object subject = claims.get("sub");
        boolean hasUserSubject =
            subject instanceof String text && !text.isBlank();

        if (hasScope && hasRole && hasUserSubject) {
            authorities.add(new SimpleGrantedAuthority(ADDED_PERMISSION));
        }

        // Bảo toàn name, claims đã xác minh và mọi authorities của delegate.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            claims,
            authorities);
    }

    private void validateIssuer(Object value) {
        String issuer = (value instanceof URI uri)
            ? uri.toString()
            : (value instanceof String text ? text : null);

        if (!expectedIssuer.equals(issuer)) {
            throw invalidTokenPolicy();
        }
    }

    private void validateAudience(Object value) {
        if (value instanceof String single) {
            if (expectedAudience.equals(single)) {
                return;
            }
            throw invalidTokenPolicy();
        }

        if (value instanceof Collection<?> audiences
                && audiences.stream().allMatch(String.class::isInstance)
                && audiences.contains(expectedAudience)) {
            return;
        }
        throw invalidTokenPolicy();
    }

    private void validateTime(Object expValue, Object nbfValue) {
        // Ví dụ kỳ vọng Spring delegate chuẩn hóa NumericDate thành Instant.
        if (!(expValue instanceof Instant exp)
                || !clock.instant().isBefore(exp)) {
            throw invalidTokenPolicy();
        }

        if (nbfValue != null) {
            if (!(nbfValue instanceof Instant nbf)
                    || clock.instant().isBefore(nbf)) {
                throw invalidTokenPolicy();
            }
        }
    }

    private boolean containsTrustedRole(Object value) {
        if (value == null) {
            return false;  // Không có role thì không thêm permission.
        }

        if (!(value instanceof Collection<?> roles)) {
            throw invalidTokenPolicy(); // Sai schema AS–RS.
        }

        // Không silently convert Map/Number thành String role.
        if (!roles.stream().allMatch(String.class::isInstance)) {
            throw invalidTokenPolicy();
        }

        return roles.contains(REQUIRED_ROLE);
    }

    private static BadOpaqueTokenException invalidTokenPolicy() {
        // Không xuất toàn bộ claims hay raw token vào exception message.
        return new BadOpaqueTokenException("Token policy validation failed");
    }
}
~~~

Ví dụ dùng Java 17+ (pattern matching `instanceof`), Spring Security có `OpaqueTokenIntrospector` và `DefaultOAuth2AuthenticatedPrincipal`. Nó minh họa **một hợp đồng rất cụ thể**: delegate trả `exp`/`nbf` dạng `Instant` và custom `roles` dạng `Collection<String>`. Với AS hoặc framework converter khác, phải xây parser có kiểm tra kiểu/range, không ép cast hoặc sửa `String`/`long` tùy ý chỉ để test pass.

### 7.3. Tại sao phải giữ authorities gốc?

Dòng:

~~~java
Set<GrantedAuthority> authorities =
    new LinkedHashSet<>(principal.getAuthorities());
~~~

giữ `SCOPE_orders.read`, `SCOPE_orders.export` và những authorities hợp lệ khác. Nếu chỉ muốn **bổ sung** thì không nên thay bằng một collection chỉ chứa permission mới.

`LinkedHashSet` còn loại bỏ authority trùng (với equality semantics của từng `GrantedAuthority`) mà không tạo ra phép “thừa kế scope”. Mỗi authority vẫn là một giá trị chính xác.

### 7.4. Tại sao không chỉ nhìn `roles`?

Nếu chỉ:

~~~java
if (roles.contains("ORDER_MANAGER")) {
    authorities.add(new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"));
}
~~~

thì một token được cấp cho **mục đích đọc** nhưng vẫn mang role Order Manager có thể bất ngờ có quyền export. Ví dụ an toàn yêu cầu **cả token scope cụ thể `orders.export` và role đúng**.

Tuy nhiên policy `scope AND role` là **quyết định mẫu của Orders**, không phải quy tắc bắt buộc cho mọi ứng dụng. Một tổ chức có thể định nghĩa mapping khác, nhưng phải được review và kiểm thử.

### 7.5. Tại sao ném `BadOpaqueTokenException` khi sai issuer/audience/expiry?

Đây là **token-level policy**: RS không thể coi principal được phép xác thực cho Orders khi issuer/audience/time sai. Ném exception ở introspector ngăn trả principal với authority đáng tin sai.

Ngược lại, **roles thiếu** không nhất thiết làm toàn token sai: nếu `orders.read` vẫn hợp lệ và Orders cho phép đọc mà không có role manager, code giữ `SCOPE_orders.read` và **không thêm** permission export.

Phân biệt:

~~~text
active=true, issuer/aud/exp sai       -> fail token-level authentication
active=true, roles thiếu              -> no extra permission
active=true, scope orders.export thiếu-> no extra permission
active=true, permission thiếu ở route -> authorization denied (403)
~~~

Nếu API profile quy định `roles` là trường **bắt buộc ngay cả cho authentication**, có thể chọn fail closed với thiếu roles. Nhưng điều đó cần được ghi rõ trong AS–RS contract, không làm mặc định cho mọi token.

### 7.6. Tại sao không đưa tên người dùng vào authority?

Không:

~~~java
authorities.add(new SimpleGrantedAuthority(
    "ROLE_" + principal.getAttribute("username")));
~~~

Usernames có thể đổi, chứa ký tự không phù hợp, hoặc bị tái sử dụng; còn authority của Spring là **quyền**, không phải identity. Việc dùng tên người dùng làm role làm nhầm ranh giới **who** với **what can do**.

## 8. Wiring delegate và custom introspector trong Spring Boot

Spring Boot cấu hình opaque RS:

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

**Client ID ở đây là ID mà RS dùng để xác thực khi gọi AS**, không phải `client_id=shop-web` mà token được cấp cho. Secret phải được cung cấp qua secret manager/runtime config có bảo vệ, không ghi production value vào Git.

### 8.1. Tạo bean `OpaqueTokenIntrospector`

~~~java
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenSecurityConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        Clock securityClock) {

        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return new SafeAuthorityIntrospector(
            delegate,
            "https://auth.example.com",
            "https://api.example.com/orders",
            securityClock);
    }
}
~~~

Ví dụ dựa trên API builder của các phiên bản Spring Security có hỗ trợ `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (chẳng hạn 6.5+/7.x). Phiên bản cũ/khác có thể sử dụng constructor hoặc `RestClientOpaqueTokenIntrospector` và cách cấu hình HTTP client tương ứng. **Đối chiếu phiên bản dự án trước khi copy code**.

Khi ứng dụng đã khai báo bean `OpaqueTokenIntrospector`, Spring Boot thường dùng bean tùy chỉnh đó thay vì tự sinh default. Đảm bảo không có một cấu hình DSL khác **override** nó bằng một introspector khác.

### 8.2. Cấu hình Resource Server và quyền API

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/orders/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            // Chỉ dành cho API thuần Bearer header, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                // Rule cụ thể đứng trước rule rộng.
                .requestMatchers(HttpMethod.POST, "/api/orders/export")
                    .hasAuthority("PERMISSION_ORDER_EXPORT")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

Ví dụ là **một chain chỉ áp dụng `/api/orders/**`**. Trong production cần fallback chain bảo vệ các routes ngoài phạm vi đó; nếu không có chain nào match, request có thể không được Spring Security bảo vệ. Các kiểm tra tenant/record vẫn ở business layer.

### 8.3. Spring Security dùng quyền mới như thế nào?

~~~text
POST /api/orders/export
   -> Bearer filter
   -> delegate introspection active=true
   -> custom SafeAuthorityIntrospector
      - issuer/aud/time PASS
      - SCOPE_orders.export PASS
      - roles contains ORDER_MANAGER PASS
      -> add PERMISSION_ORDER_EXPORT
   -> AuthorizationFilter
      - hasAuthority("PERMISSION_ORDER_EXPORT") PASS
   -> business layer
      - tenant/ownership/export policy PASS or DENY
~~~

**Một authority được thêm đúng không cho phép bỏ qua business layer.** Ví dụ user-42 có quyền export Orders của tenant A không có nghĩa được export dữ liệu tenant B.

## 9. Method Security và quyền đã thêm

Spring Security cho phép bảo vệ phương thức service:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Và tại service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderExportService {

    @PreAuthorize("hasAuthority('PERMISSION_ORDER_EXPORT')")
    public ExportResult exportAuthorizedOrders(
            String tenantId, ExportCriteria criteria) {

        // Kiểm tra tenant/record ACL bằng nguồn nghiệp vụ đáng tin.
        return performAuthorizedExport(tenantId, criteria);
    }
}
~~~

Đây là **ví dụ cấu trúc**, không phải chương trình có thể build riêng: `ExportResult`, `ExportCriteria`, `performAuthorizedExport` thuộc nghiệp vụ cần triển khai. Điều kiện `hasAuthority` chỉ kiểm **quyền tổng quát**, không kiểm chủ thể có được export dữ liệu của `tenantId` do caller gửi không.

### 9.1. Method Security phải được bật thật sự

`@PreAuthorize` không tự được enforce chỉ vì dependency security tồn tại; phải bật `@EnableMethodSecurity` hoặc cấu hình tương đương đúng version. Còn phải hiểu giới hạn Spring AOP: **self-invocation** trong cùng bean có thể bypass proxy/advice, tùy mô hình; test qua Spring-managed bean invocation.

### 9.2. Khi nào dùng controller rule, khi nào dùng method?

| Vấn đề | Tầng phù hợp |
| --- | --- |
| Endpoint export cần `PERMISSION_ORDER_EXPORT` | `SecurityFilterChain` hoặc Method Security |
| Một service method được gọi từ nhiều entry points | Method Security giúp enforce tập trung |
| User có quyền export order ID cụ thể | Business ACL/ABAC, cần truy cập order/tenant state |
| Token không hợp lệ / sai issuer/audience | `OpaqueTokenIntrospector`/token validator |
| Claim roles cần map có kiểm soát | Custom introspector hoặc authentication converter |

Nếu dùng cả web rule và method rule, hai điều kiện có thể tạo lớp phòng vệ, nhưng phải test behavior và hiệu năng. Đừng đưa thông tin yêu cầu business action động (order ID, tenant được truyền từ request) vào một authority toàn cục ở thời điểm introspection nếu không đủ context.

### 9.3. `hasRole` với role được thêm

Nếu policy thực sự quyết định thêm `ROLE_ORDER_MANAGER`:

~~~java
authorities.add(new SimpleGrantedAuthority("ROLE_ORDER_MANAGER"));
~~~

thì `@PreAuthorize("hasRole('ORDER_MANAGER')")` tương thích với prefix role mặc định. Tuy nhiên một role có thể là nhóm quyền rộng. Đối với hành động nhạy cảm như export/refund, tên `PERMISSION_ORDER_EXPORT` có thể giúp thể hiện **đúng action** và tránh role quá rộng.

Không lấy `roles = ["SUPER_ADMIN"]` từ AS extension chưa được thỏa thuận rồi map thẳng thành `ROLE_SUPER_ADMIN`.

## 10. So sánh ba kỹ thuật mở rộng quyền

| Kỹ thuật | Thời điểm áp dụng | Ưu điểm | Điều cần cẩn trọng |
| --- | --- | --- | --- |
| **Decorator `OpaqueTokenIntrospector`** | Sau introspection, trước principal được return | Dễ đọc claims và tạo principal/authorities mới | Chỉ map từ dữ liệu đã xác minh, tránh mất scopes/che lỗi |
| **`OpaqueTokenAuthenticationConverter`** | Biến principal đã introspect thành `Authentication` | Tùy biến Authentication type/authority mapping theo phiên bản hỗ trợ | Đừng thay token validity checks; giữ authenticated state đúng |
| **`AuthorizationManager` / Method Security** | Khi request/method đang được kiểm quyền | Phù hợp quyết định theo action/resource, có thể dùng dữ liệu nghiệp vụ | Không dùng để hợp thức hóa token chưa xác thực |

**Chọn theo yêu cầu:**

- Chỉ cần thêm authority từ trusted claims: custom introspector decorator là lựa chọn tự nhiên.
- Cần thay logic tạo `BearerTokenAuthentication` hoặc loại Authentication: xem converter API đúng Spring Security version.
- Quyền thay đổi theo **order/tenant/time/action**: dùng authorization layer thay vì “nhồi” toàn bộ thành authority lúc introspection.

### 10.1. Khi cần `OpaqueTokenAuthenticationConverter`

Spring Security có interface `OpaqueTokenAuthenticationConverter` để biến một successful introspection thành `Authentication`. Nó nhận cả chuỗi token và principal đã xác minh. Điều này không phải lời mời tin token text hoặc cấp quyền không validate.

API cốt lõi:

~~~java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
~~~

Nếu chỉ muốn thêm một `SimpleGrantedAuthority`, một decorator `OpaqueTokenIntrospector` thường đơn giản hơn. Khi thiết kế converter, cần bảo vệ raw token, không log `introspectedToken`, và kiểm tra behavior/provider/framework của phiên bản đang dùng.

### 10.2. Không lạm dụng `RoleHierarchy` để tăng quyền

Spring Security có `RoleHierarchy` hỗ trợ một số quan hệ role/permission theo chính sách. Ví dụ ứng dụng có thể định nghĩa một role quản trị bao hàm permission đọc, nhưng điều này **không có nghĩa OAuth scope có hierarchy mặc định**.

Không tự khai:

~~~text
SCOPE_orders.write > ROLE_ADMIN
~~~

nếu đó không phải chính sách được kiểm toán. Một hierarchy có thể mở rộng quyền **ở nhiều endpoints cùng lúc**, nên cần review, test và quản lý thay đổi chặt.

## 11. Dữ liệu role/permission lấy từ đâu?

Không phải tất cả hệ thống đều có custom claim `roles` từ AS. Một số giải pháp dùng:

1. AS đã biết roles/permissions của chủ thể, trả kèm introspection response.
2. RS nhận user/service identity qua `sub` và truy vấn một **authorization service nội bộ** được xác thực.
3. Một **policy engine** (ABAC/ReBAC) tính quyền tại thời điểm request trên dữ liệu resource/tenant.
4. RS duy trì một permissions database thuộc domain, có phiên bản và thu hồi.

### 11.1. Nguồn AS: đơn giản nhưng cần hợp đồng dữ liệu

Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders.export",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "roles": ["ORDER_MANAGER"]
}
~~~

RS chỉ nên tin `roles` khi biết rõ:

- Claim do **AS hoặc hệ thống quyền đáng tin** quyết định, không chỉ sao chép user-supplied metadata.
- Các roles thuộc **issuer/tenant/resource** nào.
- Quy trình cấp/thu hồi role, độ trễ cập nhật và audit.
- Schema chuẩn: String, JSON array of strings hay object có hierarchy?
- AS có lọc metadata theo **RS caller** và audience không?
- Lỗi thiếu/khác kiểu được xử lý thế nào?

**AS trả metadata qua HTTPS không tự bảo đảm một role đúng về nghiệp vụ** nếu AS vốn đọc role từ nguồn chưa được kiểm tra. Đây là vấn đề **data provenance** ngoài bảo vệ transport.

### 11.2. Nguồn authorization service nội bộ

~~~text
Opaque token T1
  -> AS introspection (active, issuer, aud, scope, subject)
  -> Internal Permission Service query:
       (trusted issuer, subject, tenant, action group)
  -> trusted role/permission result
  -> combine with OAuth scope policy
  -> verified principal authorities
~~~

Nếu thêm service query trong `OpaqueTokenIntrospector`, mọi HTTP request có thể cần **hai lượt network**. Cần:

- Caller authentication từ RS tới permission service.
- Bounded timeout, retry/circuit breaker có kiểm soát.
- Không gửi raw access token cho bên không được phép; thường chỉ gửi verified identity + context tối thiểu.
- Scope/audience/risk checks tại RS **trước** khi dùng permission response.
- Hard TTL, revocation invalidation và quản lý policy.
- Không coi service timeout là “user có quyền”.

### 11.3. Nguồn từ local DB

Một bảng local:

~~~text
principal_resource_roles(
    issuer_id,
    subject_id,
    tenant_id,
    role_code,
    valid_from,
    valid_until,
    policy_version
)
~~~

có thể là nguồn role nội bộ. Nhưng nếu lookup chỉ theo `sub`:

~~~sql
SELECT role_code
FROM principal_resource_roles
WHERE subject_id = 'user-42';
~~~

thì dễ ghép nhầm subject của **issuer khác hoặc tenant khác**. Policy cần khóa identity có ranh giới:

~~~sql
SELECT role_code
FROM principal_resource_roles
WHERE issuer_id = :trusted_issuer
  AND subject_id = :verified_subject
  AND tenant_id = :verified_tenant
  AND valid_from <= :now
  AND valid_until > :now;
~~~

SQL chỉ là ví dụ; tham số phải được binding an toàn, không tự nối chuỗi. Trong thực tế, xác định tenant đáng tin còn cần resource authorization.

### 11.4. Khi nào không nên gọi permission source ngay trong introspector?

Nếu quyền phụ thuộc **order ID và trạng thái order hiện tại**, ví dụ:

~~~text
user-42 có thể export order 123 nếu:
  - order thuộc tenant A
  - order chưa đóng sổ kế toán
  - user là owner của order
  - export quota trong ngày chưa vượt
~~~

thì introspector khi chỉ biết token **không đủ context**. Để ở **business authorization** nơi có orderId, tenantId, transaction context và domain data. Tránh gọi Permission Service vô điều kiện cho mọi request rồi cấp authority quá rộng.

## 12. Role và authority theo tenant: ngăn quyền vượt ranh giới

Một principal có thể là Order Manager của tenant A, nhưng viewer tại tenant B.

~~~text
Principal: (issuer=commerce-as, sub=user-42)

tenant A:
    ORDER_MANAGER

tenant B:
    ORDER_VIEWER
~~~

Nếu custom introspector thêm global:

~~~java
authorities.add(new SimpleGrantedAuthority("ROLE_ORDER_MANAGER"));
~~~

rồi API chỉ kiểm `hasRole("ORDER_MANAGER")` cho mọi tenant, một request tới tenant B có thể bị **privilege escalation**.

### 12.1. Ba cách thiết kế

| Mô hình | Phương án | Khi phù hợp |
| --- | --- | --- |
| **Authority theo action, ACL theo tenant** | `PERMISSION_ORDER_EXPORT` + service kiểm tenant membership/owner | Đơn giản, nhiều tenant |
| **Tenant-bound role claims** | AS trả roles có `tenant_id`, RS xác minh context | Số lượng tenant vừa phải, hợp đồng rõ |
| **Policy Engine theo request** | Quyết định từ `(sub,tenant,resource,action,context)` | Hành động nhạy cảm, quyền động |

**Không suy tenant từ URL hoặc header độc lập**:

~~~http
POST /api/tenants/tenant-b/orders/export
X-Tenant-ID: tenant-a
Authorization: Bearer T1
~~~

Client điều khiển cả path và header, nên phải kiểm identity đã xác minh, membership và resource ownership. `tenant-a` trong header không phải proof user-42 được phép truy cập tenant A.

### 12.2. Nếu AS trả roles có tenant

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.export",
  "aud": ["https://api.example.com/orders"],
  "tenant_roles": [
    {"tenant": "tenant-a", "role": "ORDER_MANAGER"},
    {"tenant": "tenant-b", "role": "ORDER_VIEWER"}
  ]
}
~~~

Đây là **extension của AS**, không phải RFC 7662 bắt buộc. Nếu muốn dùng:

1. Schema phải định nghĩa string fields, uniqueness, giới hạn entries và phiên bản.
2. AS phải có quyền cung cấp tenant role từ nguồn đã kiểm chứng.
3. RS không parse nested objects bằng cast mù quáng hoặc bỏ qua lỗi.
4. Authorization request xác định tenant hợp lệ theo object/path, rồi đối chiếu entry.
5. Không biến bất kỳ `ORDER_MANAGER` nào thành role toàn cục bất kể tenant.

### 12.3. Key identity không chỉ là `sub`

Hai AS độc lập có thể cùng phát:

~~~text
Issuer A: sub=user-42
Issuer B: sub=user-42
~~~

Không tự hiểu đó là cùng người. Khi xác định roles/ACL, dùng **trusted issuer + tenant/realm + subject** theo identity domain; nếu dùng pairwise subject IDs, quản lý mapping và retention.

## 13. User token và machine-to-machine token cần chính sách khác nhau

Với Authorization Code + PKCE, token có thể đại diện user. Với Client Credentials grant, token có thể đại diện **service/client**:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

Không có `username`, và tùy AS/profile có thể thiếu `sub` hoặc `sub` đại diện client. Không tự gắn `ROLE_ORDER_MANAGER` vì `client_id` chứa chữ `warehouse`; đó là heuristic dễ bị lạm dụng.

### 13.1. Client allowlist

Nếu backend service được phép một action riêng:

~~~text
Issuer = trusted
Audience = Orders
Client_id = warehouse-worker
Scope = orders.inventory.sync
Token type/grant profile = approved service token

Then:
  authority = PERMISSION_INVENTORY_SYNC
~~~

Đây là policy mẫu. Cần **client allowlist**, không so prefix `startsWith("warehouse")`. Nếu metadata grant type không có trong response, đừng đoán từ tên client ID; AS–RS cần hợp đồng loại subject/client.

### 13.2. Không chuyển service token thành user principal tùy tiện

Một service token không nên được biến thành:

~~~text
sub = "admin"
roles = ["ROLE_SUPER_ADMIN"]
~~~

chỉ để dùng chung endpoint với user-token. Model rõ:

~~~text
Human:
  principal_kind = USER
  identity = (iss, tenant, sub)

Service:
  principal_kind = SERVICE
  identity = (iss, client_id)
~~~

có thể giúp policy tránh nhầm human với workload. `principal_kind` là schema nội bộ minh họa, không phải field RFC 7662 bắt buộc.

### 13.3. Không so token `client_id` với RS introspection client ID

~~~text
Token được cấp cho OAuth client: shop-web
RS gọi AS introspection với identity: orders-rs-introspection
~~~

Đây là hai đối tượng khác nhau. Thêm quyền theo client gốc cần dùng verified `client_id` của token, không lấy `spring.security.oauth2.resourceserver.opaquetoken.client-id` như role user.

## 14. Quy trình cấp/thu hồi quyền: role update hiệu lực khi nào?

Một quyền có thể bị thu hồi ở AS, identity provider, HR system hoặc permission DB. Token và cache có thể giữ **snapshot cũ**.

### 14.1. Ví dụ độ trễ

~~~text
10:00:00 AS issue T1, roles=[ORDER_MANAGER].
10:00:05 RS introspect T1 -> active=true, roles=ORDER_MANAGER.
10:00:06 RS cache principal + PERMISSION_ORDER_EXPORT.
10:00:10 Admin removes ORDER_MANAGER from user-42.
10:00:12 Cached principal may still include permission.
10:00:20 Cache TTL expires; RS introspects again.
~~~

Nếu AS trả roles từ trạng thái hiện tại, lần introspect mới có thể bỏ quyền. Nếu AS lưu roles trong **grant/token metadata immutable** tới `exp`, quyền có thể tồn tại lâu hơn trừ khi revoke token/grant.

**Thiết kế phải xác định:** role bị thu hồi có đòi hỏi revoke token đang active ngay không, AS có tái tính roles khi introspect không, RS cache positive bao lâu?

### 14.2. Revoke token khác revoke role

| Hành động | Ý nghĩa | Tác động đến authority |
| --- | --- | --- |
| Revoke T1 | Token T1 không còn được AS chấp nhận | RS dừng tin authorities của T1 theo propagation |
| Remove role ORDER_MANAGER | Principal mất role trong nguồn policy | Cần invalidation/re-introspection hoặc revoke tùy mô hình |
| Remove scope from future grants | Token mới có scope hẹp hơn | Token cũ không tự đổi nếu AS giữ state cũ |
| Disable OAuth client `shop-web` | AS có thể ngăn cấp/refresh | Token active cần revocation/contract riêng |
| Disable RS introspection caller | RS không hỏi AS được | Không đồng nghĩa user tokens đều revoked |

### 14.3. Cache authority quyết định cửa sổ hiệu lực

Một cached `OAuth2AuthenticatedPrincipal` có:

~~~text
SCOPE_orders.export
PERMISSION_ORDER_EXPORT
~~~

sẽ tiếp tục chứa quyền tới lúc eviction/invalidation/hard TTL. Dù permission DB đã cập nhật, **cached enriched principal có thể cũ**.

Với quyền nhạy cảm như refund/export, cân nhắc:

- Không cache positive hoặc TTL ngắn.
- Event invalidation khi role/tenant membership đổi.
- Policy version/generation để stale cache không “hồi sinh” quyền cũ.
- Recheck quyền ở business layer trên nguồn gần-real-time.
- Revoke token/refresh family khi có sự kiện rủi ro.

### 14.4. Cache TTL không được vượt `exp`

Ví dụ:

\[
TTL_{\text{effective}}
= \max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

`δ` là safety margin hợp lý.

~~~text
max_positive_ttl = 20 seconds
token has 8 seconds until exp
clock_margin = 2 seconds
effective TTL = 6 seconds
~~~

Nếu introspection response thiếu `exp` nhưng contract bắt buộc expiry, **đừng tạo cache vô thời hạn**.

## 15. Authority enrichment và privacy: chỉ lưu trường cần

Claims như `sub`, `roles`, `tenant_id`, `department` hoặc `permissions` có thể tiết lộ hoạt động người dùng hoặc quan hệ tổ chức.

Không nên in:

~~~java
log.info("introspection principal={}", principal.getAttributes());
log.info("token={} roles={}", token, roles);
~~~

Raw token là **Bearer credential**, còn roles/subject/tenant có thể là dữ liệu cá nhân hoặc nhạy cảm.

### 15.1. Structured audit an toàn hơn

~~~json
{
  "event": "oauth.authority_enrichment",
  "resource_server": "orders-api",
  "trusted_issuer": "commerce-as",
  "policy_version": "orders-authority-v3",
  "result": "permission_added",
  "permission_code": "PERMISSION_ORDER_EXPORT",
  "request_id": "req-72"
}
~~~

Đây là log **minh họa**; một số đội không cần ghi enrichment từng request. Nếu audit cần subject/client ID, dùng pipeline riêng, IAM và retention phê duyệt.

### 15.2. Không sao chép mọi roles sang downstream

Khi RS gọi Order Export Worker, đừng gửi:

~~~text
X-User-Roles: ["ORDER_MANAGER", "FINANCE_AUDITOR", "HR_ADMIN"]
~~~

nếu worker chỉ cần quyết định `PERMISSION_ORDER_EXPORT` cho job đã ủy quyền. Downstream cần **service-to-service authentication**; một header tự khai không chứng minh quyền.

### 15.3. Pseudonymization không đồng nghĩa anonymization

Nếu `sub` được thay bằng pairwise ID, dữ liệu vẫn có thể được liên kết qua AS/hệ thống khác. Không coi HMAC fingerprint là dữ liệu hoàn toàn vô danh để giữ mãi.

## 16. Fail closed khi introspection hoặc nguồn quyền lỗi

### 16.1. Những lỗi cần phân biệt

| Lỗi | Trạng thái | Hướng xử lý |
| --- | --- | --- |
| AS trả `active:false` | Token inactive | Không tạo principal, thường 401 `invalid_token` |
| AS từ chối RS caller (401/403 upstream) | RS không được AS xác thực/ủy quyền | Fail closed, báo lỗi cấu hình nội bộ |
| AS timeout/5xx/TLS failure | Không thể lấy token decision mới | Không fail open, có thể 503 theo error contract |
| Token active nhưng thiếu role/scope export | Không đủ permission | Principal có thể valid, export trả 403 |
| Permission Service timeout | Không biết role mới | Không tự gán role, availability policy |
| Claim `roles` sai kiểu | Contract violation | Từ chối token hoặc không cấp quyền theo policy; alert |

### 16.2. Không catch mọi lỗi rồi cấp role

**Sai:**

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ignored) {
    return principalWithAdminAuthority();
}
~~~

Nếu AS/Permission Service không xác minh được, **không cấp permission nhạy cảm** để giữ availability.

### 16.3. Không biến mọi lỗi thành `BadOpaqueTokenException`

**Cũng sai:**

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

HTTP 401 của AS do RS secret hết hạn hoặc AS timeout **không chứng minh token revoked**. Vẫn fail closed nhưng phải giữ error classification cho SRE/client.

Trong ví dụ `SafeAuthorityIntrospector`, exceptions từ delegate được **propagate**, còn `BadOpaqueTokenException` chỉ dùng cho token-level policy của wrapper. Error translation 401/403/503 tùy Spring Security version và custom handlers, phải test thật.

### 16.4. Client-facing errors

Token inactive/sai policy:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Token active nhưng thiếu permission:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
~~~

AS unavailable, không còn cache hợp lệ:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 là ví dụ API contract thiết kế**, không phải mặc định bảo đảm của mọi `OpaqueTokenIntrospector` exception. Cần xử lý Spring `AuthenticationEntryPoint`/error mapping theo contract.

### 16.5. Graceful degradation chỉ khi giảm quyền

Một endpoint đọc ít nhạy cảm có thể có policy:

~~~text
Permission Service unavailable:
    no additional permissions granted
    permit only OAuth scope-based read access if:
        token was independently verified,
        issuer/audience/time valid,
        endpoint contract explicitly allows it
~~~

Đây là **degrade bằng cách giảm quyền**. Với export/refund/admin, từ chối khi không thể xác minh điều kiện quyền bắt buộc; không có fail-open chung mọi API.

## 17. Reactive WebFlux: cùng nguyên tắc, API khác Servlet

Spring Security có hai họ API:

| Servlet/Spring MVC | Reactive/WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Blocking call qua HTTP client được quản lý | Non-blocking publisher/`WebClient` theo implementation |

### 17.1. Custom decorator reactive

~~~java
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class EnrichingReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public EnrichingReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token)
            .map(principal -> {
                // Chỉ thêm quyền sau khi delegate xác minh token.
                // Hàm enrichTrustedPrincipal thực hiện full policy checks.
                return enrichTrustedPrincipal(principal);
            });
    }

    private OAuth2AuthenticatedPrincipal enrichTrustedPrincipal(
            OAuth2AuthenticatedPrincipal principal) {
        // Cần áp issuer/audience/exp/role/scope policy như bản Servlet.
        // Hàm này chưa triển khai chính sách nên trả lại principal.
        return principal;
    }
}
~~~

Đây là **skeleton** chỉ minh họa reactive API, **không phải bản hoàn chỉnh đã thêm authority**. Muốn production-safe, phải triển khai cùng trust checks/allowlist đã nêu ở phần 7, rồi viết WebFlux tests.

### 17.2. Không block event-loop để truy vấn roles DB

Anti-pattern:

~~~java
return delegate.introspect(token)
    .map(principal -> {
        var roles = blockingJdbcClient.queryRoles(principal.getName());
        return enrich(principal, roles);
    });
~~~

Nó có thể block Reactor event-loop, làm giảm throughput và kéo dài latency. Nếu cần DB/network query, dùng reactive client có authentication/timeouts hợp lệ, hoặc scheduler/adapter có kiểm soát khi bắt buộc legacy blocking code; **không để authz service timeout dẫn tới cấp quyền mặc định**.

### 17.3. Không dùng ThreadLocal security context của Servlet trong reactive chain

Reactive SecurityContext được truyền qua Reactor context. Một custom introspector reactive không nên giả định `SecurityContextHolder.getContext()` từ một thread sẽ đúng cho toàn bộ request. Chỉ dùng thông tin principal/token đã được xác minh và context trust có hợp đồng; nếu cần request-specific proof/tenant, đưa vào đúng reactive authentication/authorization integration.

## 18. Quản trị policy mapping: tránh “role creep”

Một mapper gắn roles thành authorities thường được thay đổi trong thời gian dài. Mỗi lần thêm rule có thể mở quyền cho hàng nghìn token/clients đang active.

### 18.1. Policy table thay vì chuỗi `if/else` vô kiểm soát

| Trusted role | Required scope | Issuer | Audience | Authority bổ sung |
| --- | --- | --- | --- | --- |
| `ORDER_MANAGER` | `orders.export` | Commerce AS | Orders API | `PERMISSION_ORDER_EXPORT` |
| `ORDER_AUDITOR` | `orders.read` | Commerce AS | Orders API | `PERMISSION_ORDER_AUDIT_VIEW` |
| `WAREHOUSE_SERVICE` | `inventory.sync` | Commerce AS | Inventory API | `PERMISSION_INVENTORY_SYNC` |
| `FINANCE_REVIEWER` | `payments.review` | Finance AS | Payments API | `PERMISSION_PAYMENT_REVIEW` |

**Đây là policy minh họa**, không phải OAuth standard. Từng mapping phải nêu owner, phê duyệt và negative tests. Không áp rule Orders sang Payments chỉ vì role string trùng.

### 18.2. Policy version và rollback

Ví dụ:

~~~text
orders-authority-v2:
  ORDER_MANAGER AND orders.export
  -> PERMISSION_ORDER_EXPORT

orders-authority-v3:
  ORDER_MANAGER AND orders.export AND trusted_client_class=USER
  -> PERMISSION_ORDER_EXPORT
~~~

Khi nâng version:

1. Xác định tác động đến principals hiện có.
2. Kiểm thử roles lạ, missing/malformed claims và cross-tenant.
3. Cập nhật cache key hoặc invalidate cache nếu policy mapping đổi.
4. Rollout theo canary với metrics tối thiểu.
5. Có rollback plan nhưng **không quay lại granting policy nguy hiểm** chỉ để chữa lỗi 403.

### 18.3. Đừng giả định authority đã được thêm là “quyền đã consent”

OAuth consent/scopes và app roles/permissions là các cơ chế khác. Nếu `orders.export` chưa được AS cấp, ứng dụng không nên gắn `PERMISSION_ORDER_EXPORT` chỉ vì user có role manager.

Một mapping có thể thỏa cả **OAuth delegated authority** và **local business role** bằng cách dùng phép AND, nhưng cần quyết định rõ **client nào được phép yêu cầu scope** và AS có enforce grant không.

### 18.4. Chính sách phải có test âm tính khi thay đổi

Mọi mapping mới nên đi kèm:

- Role đúng, scope thiếu → **không** grant.
- Scope đúng, role thiếu → **không** grant.
- Role và scope đúng nhưng audience sai → **reject**.
- Role và scope đúng nhưng issuer khác → **reject**.
- Role và scope đúng nhưng token expired → **reject**.
- Role sai kiểu hoặc claim do client tự khai → **không** tin.
- Thay policy version không để cached principal giữ quyền vượt hard TTL.

## 19. Unit test `SafeAuthorityIntrospector` bằng JUnit 5

Thực hiện STEP 4 chỉ cần **soạn nội dung**; không chạy Gradle/Java hoặc Content QA ở bước này. Nhưng lesson nên định nghĩa rõ kiểm thử để developer có thể tái hiện trong project Spring Boot.

### 19.1. Tạo delegate giả đã xác minh token

Một `OpaqueTokenIntrospector` có thể được stub bằng lambda:

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        trustedClaims,
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders.read"),
            new SimpleGrantedAuthority("SCOPE_orders.export")
        )
    );
~~~

Delegate giả này **không thật sự gọi AS hoặc kiểm `active`**. Nó chỉ dùng để cô lập logic **policy + authority mapping** trong unit test. Integration test qua mock AS vẫn là bắt buộc để chứng minh toàn đường xác minh.

### 19.2. Test code cho allowlist và giữ scope

~~~java
package example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.HashMap;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SafeAuthorityIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private static final String ISSUER = "https://auth.example.com";
    private static final String AUDIENCE = "https://api.example.com/orders";

    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    private Map<String, Object> validClaims() {
        Map<String, Object> claims = new HashMap<>();
        claims.put("iss", ISSUER);
        claims.put("aud", List.of(AUDIENCE));
        claims.put("exp", NOW.plusSeconds(300));
        claims.put("sub", "user-42");
        claims.put("roles", List.of("ORDER_MANAGER"));
        return claims;
    }

    private SafeAuthorityIntrospector wrap(
            Map<String, Object> claims,
            List<String> scopes) {

        OpaqueTokenIntrospector stub = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                claims,
                scopes.stream()
                    .map(s -> new SimpleGrantedAuthority("SCOPE_" + s))
                    .collect(Collectors.toList())
            );

        return new SafeAuthorityIntrospector(
            stub, ISSUER, AUDIENCE, CLOCK);
    }

    @Test
    void addsExportPermissionWhenRoleAndScopeAreTrusted() {
        var introspector = wrap(
            validClaims(), List.of("orders.read", "orders.export"));

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("synthetic-test-token");

        var authorityNames = principal.getAuthorities().stream()
            .map(a -> a.getAuthority()).collect(Collectors.toSet());

        assertTrue(authorityNames.contains("SCOPE_orders.read"));
        assertTrue(authorityNames.contains("SCOPE_orders.export"));
        assertTrue(authorityNames.contains("PERMISSION_ORDER_EXPORT"));
        assertEquals("user-42", principal.getName());
    }

    @Test
    void doesNotAddPermissionWithoutExportScope() {
        var principal = wrap(validClaims(), List.of("orders.read"))
            .introspect("synthetic-test-token");

        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> "PERMISSION_ORDER_EXPORT"
                .equals(a.getAuthority())));
        assertTrue(principal.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read"
                .equals(a.getAuthority())));
    }

    @Test
    void doesNotAddPermissionWithoutManagerRole() {
        var claims = validClaims();
        claims.put("roles", List.of("ORDER_VIEWER"));

        var principal = wrap(claims, List.of("orders.export"))
            .introspect("synthetic-test-token");

        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> "PERMISSION_ORDER_EXPORT"
                .equals(a.getAuthority())));
    }

    @Test
    void rejectsWrongIssuer() {
        var claims = validClaims();
        claims.put("iss", "https://attacker.example.test");

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsWrongAudience() {
        var claims = validClaims();
        claims.put("aud", List.of("https://api.example.com/payments"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsExpiredToken() {
        var claims = validClaims();
        claims.put("exp", NOW.minusSeconds(1));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsMalformedRolesSchema() {
        var claims = validClaims();
        claims.put("roles", "ORDER_MANAGER");

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }
}
~~~

Chương trình test này dùng JUnit 5, Spring Security types và class `SafeAuthorityIntrospector` từ phần 7. Lý do dùng `HashMap` là test có thể thay đổi claims; dữ liệu production không được sửa attributes của principal một cách tùy tiện sau xác minh.

**Lưu ý:** Unit test stub luôn trả principal nên **không kiểm chứng RFC 7662 `active:false`/HTTP 401**. Các trường hợp này cần integration tests với AS giả.

### 19.3. Test exceptions từ delegate không được nuốt

~~~java
OpaqueTokenIntrospector failedDelegate = token -> {
    throw new OAuth2IntrospectionException("AS dependency unavailable");
};

SafeAuthorityIntrospector wrapper = new SafeAuthorityIntrospector(
    failedDelegate, ISSUER, AUDIENCE, CLOCK);

assertThrows(OAuth2IntrospectionException.class,
    () -> wrapper.introspect("synthetic-test-token"));
~~~

Cần import `OAuth2IntrospectionException` từ package introspection tương ứng. **Không in raw token hoặc AS credentials vào exception message**; chuỗi ví dụ là token giả.

### 19.4. Test không có role extension

Nếu `roles` vắng mặt nhưng AS xác nhận token active và các claims bắt buộc đạt, wrapper vẫn có thể trả principal với **original `SCOPE_*` authorities**, nhưng **không** cấp `PERMISSION_ORDER_EXPORT`. Đây là behavior của chính sách ví dụ, không phải mặc định cho mọi endpoint.

## 20. Integration tests: kiểm tra toàn luồng RS → AS → authorization

Unit test ở phần 19 chưa chứng minh:

- RS gọi đúng introspection endpoint bằng credentials hợp lệ.
- AS trả `active:false` khiến Spring từ chối.
- `scope` JSON String được framework map thành `SCOPE_*` đúng.
- Custom bean thực sự được chọn trong `SecurityFilterChain`.
- HTTP 401/403 của API được mapping đúng.
- Tenant ACL được thực thi sau khi permission xuất hiện.

### 20.1. Mô hình integration test

~~~mermaid
flowchart LR
    TEST["JUnit / MockMvc"] -->|"HTTP Bearer T1"| RS["Spring Boot Orders RS"]
    RS -->|"POST introspect + test RS credential"| AS["Mock Authorization Server"]
    AS -->|"active/scopes/roles/aud/exp"| RS
    RS --> POL["SafeAuthorityIntrospector"]
    POL --> AZ["AuthorizationFilter / Method Security / ACL"]
    AZ --> TEST
~~~

### 20.2. Test data AS giả

~~~text
T_READ:
  active=true
  aud=Orders
  scope=orders.read
  roles=[ORDER_MANAGER]

T_EXPORT:
  active=true
  aud=Orders
  scope=orders.read orders.export
  roles=[ORDER_MANAGER]

T_ROLE_ONLY:
  active=true
  aud=Orders
  scope=orders.read
  roles=[ORDER_MANAGER]

T_SCOPE_ONLY:
  active=true
  aud=Orders
  scope=orders.export
  roles=[ORDER_VIEWER]

T_PAYMENTS:
  active=true
  aud=Payments
  scope=orders.export
  roles=[ORDER_MANAGER]

T_REVOKED:
  active=false
~~~

Mỗi token giả còn cần issuer/exp hợp lệ theo test contract; sử dụng fixed `Clock` hoặc timestamps tính từ thời điểm test, không dùng một Unix epoch trong ví dụ đã qua hạn.

### 20.3. Test expectation

| Request | Token | Kỳ vọng |
| --- | --- | --- |
| GET `/api/orders/123` | `T_READ` | Có thể qua scope, sau đó ACL |
| POST `/api/orders/export` | `T_EXPORT` | Có permission, sau đó ACL |
| POST `/api/orders/export` | `T_ROLE_ONLY` | **403**, thiếu scope export |
| POST `/api/orders/export` | `T_SCOPE_ONLY` | **403**, thiếu role manager |
| POST `/api/orders/export` | `T_PAYMENTS` | **Reject**, sai audience |
| POST `/api/orders/export` | `T_REVOKED` | **401**, không principal |
| POST `/api/orders/export` | Không token | **401** |
| POST `/api/orders/export` | AS 401 do RS client secret | Fail closed, phân loại integration error |
| POST `/api/orders/export` | AS timeout/503 | Fail closed, error contract riêng |

**Không chỉ assert HTTP response**: với export, cần chứng minh **không tạo file/export job/queue event** khi token hoặc permission bị từ chối.

### 20.4. Không dùng `@WithMockUser` để chứng minh opaque introspection

`@WithMockUser(roles="ORDER_MANAGER")` có thể hữu ích để test một service method, nhưng nó **bỏ qua luồng Bearer → AS introspection → custom mapper**. Nếu muốn chứng minh mapping `roles + scope → PERMISSION_ORDER_EXPORT`, test phải thật sự dùng custom introspector hoặc mock AS.

### 20.5. Không đưa production credentials vào mock AS tests

Test server có thể ghi request bodies/headers. Dùng **synthetic tokens và test-only introspection credentials**, kiểm tra test logs/HAR/CI artifacts không chứa secret thật. Khi test assert header Basic, chỉ kiểm trong memory/isolated fixture và không in expected/actual raw values.

## 21. Case study: thêm authority sai có thể trở thành privilege escalation

### 21.1. Bối cảnh chung

Ứng dụng Orders có:

- AS `https://auth.example.com` và một client web `shop-web`.
- RS Orders với audience `https://api.example.com/orders`.
- RS Payments với audience `https://api.example.com/payments`.
- Scope `orders.read` và `orders.export`.
- AS custom roles `ORDER_MANAGER`, `ORDER_VIEWER`.
- Custom introspector thêm `PERMISSION_ORDER_EXPORT` khi **scope export AND manager role**.
- Tenant A/B có danh sách order và membership riêng.

Những tình huống dưới đây minh họa **hành vi cần kiểm thử**, không phải dữ liệu/credential production.

### A. User có role manager và scope export đúng Orders

AS trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

Với token còn hạn, wrapper thêm `PERMISSION_ORDER_EXPORT`. Route export qua authority check, còn service kiểm đúng tenant/order. **Token có quyền nhưng không đương nhiên export được dữ liệu của người khác**.

### B. Manager role nhưng token chỉ có scope read

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["ORDER_MANAGER"]
}
~~~

Giả định các claims issuer/audience/exp khác đều hợp lệ. Nếu mapper **chỉ nhìn role**, nó có thể cấp quyền export dù AS không cấp scope tương ứng cho token. **Chính sách mẫu phải không thêm permission export**.

### C. Scope export nhưng role chỉ viewer

~~~json
{
  "active": true,
  "scope": "orders.export",
  "roles": ["ORDER_VIEWER"]
}
~~~

Scope có thể được cấp cho ứng dụng vì một lỗi grant hoặc vì client có quyền gọi route nào khác. **Không thêm permission nhạy cảm** vì role manager không có. Đây là nguyên tắc **scope AND role**, không phải OR.

### D. Roles string giống tên đúng

~~~json
{
  "active": true,
  "scope": "orders.export",
  "roles": ["NON_ORDER_MANAGER"]
}
~~~

Nếu code kiểm `role.contains("ORDER_MANAGER")`, giá trị `NON_ORDER_MANAGER` có thể được coi nhầm là manager. Mapper phải dùng **exact equality** với các role codes được phép.

### E. Payments token được gửi tới Orders

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/payments"],
  "scope": "orders.export",
  "roles": ["ORDER_MANAGER"]
}
~~~

AS có thể trả `active:true` theo ngữ nghĩa issuer; Orders RS phải **từ chối trước khi thêm authority** vì audience sai. Nếu cố “chữa” bằng cách bỏ audience check để role mapping chạy, đó là **cross-resource confused deputy**.

### F. Role của tenant A được dùng để export tenant B

User-42 là manager của tenant A nhưng không có quyền export ở tenant B. Nếu mapper tạo `ROLE_ORDER_MANAGER` global và controller chỉ kiểm `hasRole`, có thể xảy ra BOLA/IDOR.

**Sửa:** authority tổng quát chỉ là cửa đầu, service kiểm tenant/resource membership theo identity đã xác minh và data ownership. Nếu cần tenant-bound role, claim phải có tenant binding rõ và request-level matching.

### G. User mất role giữa vòng đời token

T1 cấp lúc user là manager; 5 phút sau admin thu hồi role. RS vẫn cache T1 active + `PERMISSION_ORDER_EXPORT` trong 30 giây.

**Rủi ro:** thời điểm revoke role và thời điểm RS ngừng grant có thể khác nhau. Với export có rủi ro cao, thiết kế có thể yêu cầu invalidation/refresh kiểm tra role hoặc revoke token. Không chỉ tăng `@Order` của filter để khắc phục.

### H. Client Credentials token bị nâng thành human-manager

Token của `warehouse-worker` có `scope=orders.read`; AS không có `sub` của user và không có role manager. Mapper gắn role manager vì client ID có chữ `warehouse` sẽ tạo lỗ hổng. Phải có policy service-token riêng, ID allowlist và scope/audience rõ.

### I. AS trả `roles` sai kiểu

~~~json
{
  "active": true,
  "roles": {"admin": true}
}
~~~

Nếu mapper chuyển object thành string rồi tìm `"admin"`, dữ liệu sai schema được biến thành quyền. Trong ví dụ phần 7, roles không phải collection of strings sẽ **bị từ chối theo contract**.

### J. AS introspection timeout

RS không có kết quả active mới, nhưng code catch exception rồi trả principal cũ có `ROLE_ADMIN` để tránh 503. Đây là **fail open**, làm hỏng trust boundary.

**Sửa:** chỉ dùng cache positive còn hard TTL và context đúng nếu policy cho phép; nếu không, fail closed. AS outage không phải bằng chứng token vẫn active.

### K. Mapper làm mất scopes gốc

Delegate có `SCOPE_orders.read` và `SCOPE_orders.export`. Mapper trả một principal chỉ chứa `PERMISSION_ORDER_EXPORT`.

**Hậu quả:** GET orders có thể trả 403 dù token còn scope read; các authorization rules bị sai. **Bảo tồn authorities gốc** khi mục tiêu là bổ sung.

### L. Nguồn role nội bộ trả dữ liệu từ issuer khác

Một local Permission Service lookup chỉ dựa vào `sub=user-42`; AS A và AS B cùng có subject đó. User của issuer B nhận role của user A.

**Sửa:** lookup theo trusted issuer/tenant/subject, không theo raw subject đơn lẻ; xác định account mapping khi có nhiều identity providers.

### M. Role mới xuất hiện trong AS mà application tự nhận

AS thêm `ORDER_SYSTEM_ADMIN` cho một service khác. Mapper động:

~~~text
for every role in roles:
    grant "ROLE_" + role
~~~

vô tình làm một role ở AS trở thành quyền cao trong Spring Orders API. **Sửa:** allowlist role mapping, policy version, approval và regression tests trước khi thêm role mới.

### N. Lộ metadata quyền trong audit

Một interceptor log `principal.getAttributes()` và `token` ở mọi request. Dù ứng dụng kiểm quyền đúng, nó vẫn tạo **credential leakage + user role/profile exposure**.

**Sửa:** log outcome category, policy version, request ID; giữ subject/role audit cá thể chỉ khi thật sự cần và có IAM/retention.

### O. Permission Service bị lỗi, nhưng scope read vẫn hợp lệ

Nếu API read không yêu cầu role nội bộ và token đã được AS xác minh, một chính sách rõ có thể **cho phép scope-based read mà không có extra permission** khi Permission Service unavailable. Nhưng export/refund/admin phải từ chối nếu permission lookup là điều kiện bắt buộc.

Đây là **giảm quyền theo policy**, không phải fail-open cho mọi request.

### 21.2. Bài học từ case study

**Authority enrichment an toàn là phép giao của nhiều giới hạn đáng tin**, không phải phép hợp bừa bãi:

~~~text
VerifiedToken
  AND TrustedIssuer
  AND CorrectAudience
  AND Unexpired
  AND RequiredScope
  AND AllowedRole
  AND TrustedIdentityContext
  -> NarrowPermission

NarrowPermission
  AND Tenant/Resource/BusinessPolicy
  -> AuthorizedAction
~~~

## 22. Ma trận kiểm thử authority enrichment

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Role + scope đủ | Manager + `orders.export` | Có `PERMISSION_ORDER_EXPORT` |
| Scope read vẫn giữ | Role + export scope + read scope | Còn `SCOPE_orders.read` |
| Scope export vẫn giữ | Role + export scope | Còn `SCOPE_orders.export` |
| Không có role | Chỉ `orders.export` | Không có permission export |
| Role viewer | `ORDER_VIEWER` | Không có permission export |
| Role lạ | `ORDER_SYSTEM_ADMIN` chưa allowlist | Không được tự tạo role Spring |
| Role substring | `NON_ORDER_MANAGER` | Không match manager |
| Scope substring | `orders.exportable` | Không match `SCOPE_orders.export` |
| Roles sai kiểu object | `{"roles":{"admin":true}}` | Từ chối theo strict schema |
| Roles sai kiểu string | `{"roles":"ORDER_MANAGER"}` | Từ chối hoặc theo contract riêng; ví dụ reject |
| Roles collection có số | `["ORDER_MANAGER",123]` | Không silently cast, ví dụ reject |
| Roles trùng lặp | `["ORDER_MANAGER","ORDER_MANAGER"]` | Permission không bị trùng |
| Missing subject | User policy yêu cầu `sub` | Không thêm user permission |
| Subject trống | `sub=""` | Không thêm user permission |
| Client Credentials | Service token không user role | Không gán human-manager authority |
| Client allowlist | `client_id=warehouse-worker` + đúng scope | Chỉ role/service permission được phê duyệt |
| Unknown client | `client_id=evil-worker` | Không gán quyền chỉ theo prefix |
| Sai issuer | `iss` không trusted | Từ chối trước mapping |
| Issuer prefix collision | `https://auth.example.com.evil` | Không so `startsWith` |
| Sai audience | Payments token tại Orders | Từ chối trước mapping |
| Audience substring | `orders-evil` | Không match Orders |
| Audience kiểu String | Single trusted Orders string | Chấp nhận nếu contract |
| Audience kiểu Collection | List chứa Orders | Chấp nhận nếu contract |
| Audience có non-string | Collection trộn Number | Từ chối theo policy |
| Audience thiếu | Contract Orders yêu cầu aud | Từ chối |
| Exp còn hạn | `exp > now` | Có thể tiếp tục |
| Exp đúng thời điểm now | `exp == now` | Token đã hết hạn, từ chối |
| Exp đã quá | `exp < now` | Từ chối |
| Exp thiếu | Contract yêu cầu exp | Từ chối |
| Exp kiểu Number khi delegate chuẩn hóa Instant | Sai type của principal contract | Từ chối, không cast mù |
| Nbf tương lai | `nbf > now` | Từ chối |
| AS inactive | `{"active":false}` | Delegate ném lỗi, mapper không chạy |
| AS HTTP 401 | RS introspection secret sai | Không tạo principal, báo lỗi integration |
| AS HTTP 503 | AS unavailable | Không fail open |
| AS timeout | Không có cache hợp lệ | Không thêm quyền |
| Source Permission Service timeout | Token valid nhưng lookup role lỗi | Không thêm quyền nhạy cảm |
| Cross-tenant | Manager ở A, export B | ACL từ chối |
| Cross-issuer subject collision | `sub=user-42` ở 2 AS | Role lookup không gộp |
| Revoked token còn cache | T1 revoked, cache còn TTL | Theo SLO; không vượt hard TTL |
| Role removed, cache còn | Manager role bị thu hồi | Invalidation/recheck theo policy |
| Policy version đổi | v2 → v3 | Cache invalidated/recomputed phù hợp |
| Cache key thiếu issuer | Hai AS cùng token string | Không reuse context khác |
| Cache key thiếu audience | Orders → Payments | Không reuse authorities |
| DPoP bound thiếu proof | `cnf.jkt` có nhưng không proof | Reject nếu binding bắt buộc |
| mTLS bound sai cert | `cnf.x5t#S256` mismatch | Reject |
| `@PreAuthorize` chưa bật | Method test bypass | Test phát hiện thiếu `@EnableMethodSecurity` |
| Method self-invocation | Method security proxy bypass | Test qua Spring-managed bean |
| Bean introspector không được dùng | DSL override bean | Integration test phát hiện |
| Trùng authorities | Delegate đã có permission mới | Không tạo duplicates ngoài ý muốn |
| Raw token trong logs | Debug path/exception | Test canary phát hiện leakage |
| Principal attrs trong logs | Full `roles/sub/aud` dump | Audit/privacy test fail |
| Negative response side effect | Export 403 | Không tạo file, queue event, DB mutation |
| WebFlux blocking lookup | DB query block event loop | Performance/security test phát hiện |

### 22.1. Ưu tiên test những trường hợp có thể nâng quyền

1. **Không đủ scope dù có role**.
2. **Không đủ role dù có scope**.
3. **Sai issuer hoặc audience**.
4. **Roles claim không đúng kiểu hoặc role lạ**.
5. **Cross-tenant user**.
6. **Machine token bị nhận như user token**.
7. **Token/role revoked nhưng cache còn quyền**.
8. **Lỗi AS hoặc Permission Service nhưng hệ thống vẫn cấp quyền**.

### 22.2. Test nên kiểm business side effects

Với export/refund/admin:

~~~text
Request denied by token/authority/ACL:
  - No export file generated.
  - No queue message published.
  - No order state mutated.
  - No payment/refund initiated.
  - No sensitive response body leaked.
  - No raw access token/secret written to logs.
~~~

Một response HTTP 403 nhưng một side effect đã thực hiện **vẫn là authorization failure**.

## 23. Observability, độ trễ và kiểm soát vận hành

### 23.1. Đo chi phí của custom enrichment

Introspection opaque có network round trip tới AS (trừ cache). Nếu mỗi request còn query permission database/service, authentication latency có thể tăng đáng kể.

| Thành phần (ví dụ giả định) | Độ trễ |
| --- | ---: |
| Bearer token extraction | 0.2 ms |
| AS introspection round-trip | 15 ms |
| Claim normalization + issuer/aud/exp validation | 0.4 ms |
| Custom scope/role mapping local | 0.1 ms |
| Remote Permission Service lookup (nếu có) | 12 ms |
| Business ACL DB lookup | 4 ms |

Số liệu **chỉ minh họa**, không phải benchmark thực tế. Phải đo p50/p95/p99 theo AS region, cache hit rate, kết quả permission lookup, tải và timeouts.

### 23.2. Metric gợi ý

| Metric | Mục đích |
| --- | --- |
| `introspection_result_total{result}` | Active, inactive riêng với upstream error |
| `authority_enrichment_result_total{policy,result}` | Added, not-applicable, denied/schema-error |
| `authority_enrichment_latency_seconds` | Đo mapping/permission lookup |
| `authority_policy_version` | Phát hiện deployment dùng policy cũ |
| `authority_source_error_total{source}` | Role provider unavailable/sai schema |
| `authorization_denied_total{reason}` | Scope/role/tenant/ACL failures |
| `introspection_upstream_status_total{status}` | AS 401, 429, 5xx |
| `permission_cache_hit_total{result}` | Cache behavior và staleness |
| `revocation_visibility_lag_seconds` | Thời gian revoke/role removal hiển thị tại RS |

Đây là **tên metrics gợi ý**, không phải Spring mặc định. Không đưa raw token, user ID, email, full roles list hoặc tenant IDs có cardinality cao vào metric labels.

### 23.3. Logging đúng ranh giới

Nên log:

~~~json
{
  "event": "authorization.permission_mapping",
  "resource_server": "orders-api",
  "issuer_id": "commerce-as",
  "policy_version": "orders-authority-v3",
  "decision": "not_added",
  "reason_code": "REQUIRED_SCOPE_MISSING",
  "request_id": "req-88"
}
~~~

Không log:

~~~text
Authorization: Bearer ot_live_token
Authorization: Basic orders-rs-introspection:secret
introspection response={"sub": "...", "roles": [...], ...}
raw principal.getAttributes()
~~~

Khi cần audit cá thể, giữ ở luồng được phê duyệt có IAM, retention, truy vấn chỉ theo mục đích và phân biệt **authentication failure**, **token policy rejection** và **business authorization denial**.

### 23.4. Runbook khi authority sai

~~~text
1. Xác định endpoint/action và authority đã cấp nhầm.
2. Ngăn tiếp tục thực thi action nhạy cảm theo incident policy.
3. Kiểm tra AS response schema/issuer/audience/provenance.
4. Kiểm tra policy mapper version và deployment regions.
5. Xác định scopes, roles, tenant identity và business ACL.
6. Revoke/invalidate affected tokens/caches nếu cần.
7. Kiểm tra access logs và side effects, không sao chép raw tokens.
8. Sửa allowlist/policy và thêm negative regression test.
9. Rollout canary, xác minh 401/403 và quyền hợp lệ vẫn hoạt động.
10. Lập audit/incident report với metadata tối thiểu.
~~~

**Không khôi phục policy từng cấp sai ROLE_ADMIN chỉ để giảm 403** sau khi incident được phát hiện. Xử lý trường hợp user hợp lệ bị từ chối bằng mapping đã được review, không mở quyền không kiểm soát.

## 24. Checklist production: custom introspector thêm authority

### 24.1. Nguồn dữ liệu và xác thực

1. **AS trust:** Introspection endpoint có trong trusted configuration, dùng TLS, xác minh hostname?
2. **Caller auth:** RS introspection client ID/credential đúng, AS phân quyền theo resource/tenant?
3. **Delegate:** Custom introspector gọi delegate đáng tin trước khi đọc roles/permissions?
4. **Active:** Không cấp principal nếu response `active:false` hoặc malformed?
5. **Issuer:** `iss` được so đúng với expected issuer, không so substring/prefix?
6. **Audience:** `aud` chứa đúng Orders API, không tự tin token cho Payments?
7. **Time:** `exp/nbf` được parse đúng NumericDate/Instant và kiểm thời gian?
8. **Binding:** Nếu token DPoP/mTLS-bound, request proof/certificate vẫn được xác minh đầy đủ?
9. **Claim provenance:** Roles/permissions do nguồn đã được AS/RS kiểm chứng, không phải client tự khai?
10. **Schema:** Kiểu `roles`, `scope`, `tenant_roles` được mô tả và validated?

### 24.2. Mapping và quyền nghiệp vụ

11. **Preserve scopes:** Các `SCOPE_*` authorities của delegate không bị bỏ nhầm?
12. **Namespace:** `SCOPE_`, `ROLE_`, `PERMISSION_` có ý nghĩa tách biệt?
13. **Allowlist:** Chỉ roles/codes đã duyệt mới được map?
14. **No substring:** So chính xác scope, role, audience và client ID?
15. **Scope AND role:** Permission export đòi đủ các điều kiện trong policy?
16. **No generic admin:** Không tự chuyển role mới thành `ROLE_ADMIN` rộng?
17. **User/service distinction:** Client Credentials không bị nhận nhầm human manager?
18. **Tenant binding:** Role tenant-A không tự có hiệu lực tại tenant-B?
19. **ACL:** Quyền trên order cụ thể được kiểm tại business layer?
20. **No side effects:** Action bị deny không tạo file, DB mutation hoặc queue event?
21. **Method Security:** `@EnableMethodSecurity` có hiệu lực và không bị AOP self-invocation bypass?
22. **Policy ownership:** Có người duyệt, version và audit mapping roles→permissions?

### 24.3. Spring integration

23. **Bean selection:** Bean `OpaqueTokenIntrospector` custom thật sự được SecurityFilterChain sử dụng?
24. **Version support:** Builder/converter API hợp với Spring Security version đang triển khai?
25. **Principal:** `DefaultOAuth2AuthenticatedPrincipal` giữ name, verified attributes và authorities?
26. **Exception:** AS outage khác token invalid và thiếu authority; không catch mọi lỗi thành admin?
27. **Reactive:** WebFlux dùng `ReactiveOpaqueTokenIntrospector`, không block event-loop?
28. **Security chain:** Route export có `hasAuthority("PERMISSION_ORDER_EXPORT")` và fallback deny?
29. **CSRF/session:** API Bearer và web session policy được đánh giá độc lập?

### 24.4. Revocation, cache và privacy

30. **Role revocation:** Role bị thu hồi có propagation/invalidation plan?
31. **Token revoke:** AS inactive token không được giữ quyền từ cached principal quá SLA?
32. **Cache TTL:** Không vượt token `exp`, không sliding extend vô hạn?
33. **Cache context:** Không reuse principal/authorities qua issuer/audience/RS/tenant sai?
34. **Policy version:** Cache được invalidated khi mapping thay đổi nếu cần?
35. **Availability:** Permission Service/AS unavailable không tự cấp permission cao?
36. **Secret hygiene:** Không log Bearer/Basic credentials hoặc DPoP proof?
37. **PII:** Không dump roles, subject, tenant và introspection response vào broad APM?
38. **Metrics:** Ghi result categories, reason/policy version, không đưa token/user IDs làm labels?

### 24.5. Kiểm thử và phát hành

39. **Positive test:** Scope+role+issuer+aud+expiry đúng cho permission bổ sung?
40. **Negative scope test:** Role đúng nhưng scope thiếu → không thêm authority?
41. **Negative role test:** Scope đúng nhưng role thiếu → không thêm authority?
42. **Wrong issuer/audience:** Không tạo principal có permission nếu context sai?
43. **Malformed metadata:** Roles không đúng kiểu bị xử lý an toàn?
44. **Machine token:** Không gắn quyền user từ heuristic?
45. **Tenant crossover:** User manager A không export B?
46. **Integration mock AS:** Kiểm thử HTTP active=false, RS client-auth errors, timeout?
47. **Method/route test:** Controller/service thực sự bị deny trước side effects?
48. **Deployment canary:** Policy version, error rate, 403 regressions và cache invalidation được theo dõi?
49. **Upgrade tests:** Spring Security upgrade không đổi mapping/types/exceptions ngoài dự kiến?
50. **Incident response:** Có runbook revoke/rotate/invalidate khi phát hiện authority escalation?

## 25. Kết luận

**Thêm authority** bằng custom `OpaqueTokenIntrospector` là khả năng mạnh của Spring Security, nhưng chính nó cũng là điểm có thể làm **nâng quyền trái phép** nếu role/scope/tenant metadata được hiểu sai.

Nguyên tắc cần nhớ:

1. **Xác minh trước, map quyền sau.** Delegate phải kiểm opaque token qua AS đáng tin; wrapper không tự coi raw token hoặc HTTP 200 là authenticated.
2. **Giữ scopes gốc.** Spring thường ánh xạ `scope` thành `SCOPE_*`; khi mục tiêu là thêm permission thì bảo tồn authorities có sẵn.
3. **Allowlist và điều kiện giao.** Một permission nhạy cảm nên dựa trên issuer, audience, expiry, scope, role và identity/tenant context đã được xác minh, không trên string tùy ý.
4. **Global authority không thay thế business ACL.** `PERMISSION_ORDER_EXPORT` chỉ là quyền hành động tổng quát; quyền trên order/tenant cụ thể phải kiểm riêng.
5. **Role revocation phải có hiệu lực thực tế.** Cache, AS token state, permission service, policy version và revoke propagation cần được quản lý cùng nhau.
6. **Fail closed và phân loại lỗi.** Token inactive, thiếu role và AS outage là những trạng thái khác nhau; không cho quyền mặc định để “cứu uptime”.
7. **Kiểm thử đủ đường.** Unit tests cho mapper, integration tests với AS giả và negative tests cho scope/role/issuer/audience/tenant/cache là bằng chứng cần thiết trước production.

Một sơ đồ tinh gọn:

~~~text
Opaque Bearer token
    -> trusted AS introspection
    -> active=true + issuer/audience/time checks
    -> original OAuth2AuthenticatedPrincipal
    -> preserve verified SCOPE_* authorities
    -> allowlisted scope AND role policy
    -> add narrow PERMISSION_*
    -> route/method authorization
    -> tenant/resource/business ACL
    -> allow/deny + sanitized audit
~~~

**Quyền càng nhạy cảm, nguồn cấp và điều kiện thu hồi càng phải rõ**. Custom introspector là chỗ hợp lý để chuẩn hóa những quyền cấp token đã được xác minh; còn quyền động gắn với đối tượng nghiệp vụ phải được quyết định tại nơi có đủ context.

## Tiêu chuẩn và tài liệu tham khảo

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default `SCOPE_*` mapping, custom `OpaqueTokenIntrospector` và `DefaultOAuth2AuthenticatedPrincipal`.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface và return contract.
- [Spring Security — OpaqueTokenAuthenticationConverter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html): converter cho successful introspection.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, authorization theo method và RoleHierarchy.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` và WebFlux.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, role prefix và `AuthorizationManager`.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): secret/runtime properties theo environment.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope, audience, metadata và privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, grant và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token bearer và 401/403 challenge semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation và quan hệ token/grant.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer, audience, subject và NumericDate conventions.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proof validation và replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, sender constraints và security policy.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): lý do authority tổng quát không thay tenant/object ACL.
