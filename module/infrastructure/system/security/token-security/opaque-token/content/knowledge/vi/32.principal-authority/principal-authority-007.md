# Custom authority converter: ánh xạ quyền an toàn từ opaque token trong Spring Security

Trong Spring Security, **principal** trả lời câu hỏi *“ai hoặc ứng dụng nào đã được xác thực?”*, còn **authority** diễn đạt những quyền hoặc thuộc tính quyền mà hệ thống có thể dùng để **ra quyết định cho phép truy cập**. Một Resource Server (RS) nhận **opaque OAuth 2.0 access token** không tự đọc được quyền từ chuỗi token: nó thường hỏi **Authorization Server (AS)** thông qua **Token Introspection (RFC 7662)**. Sau khi token được xác nhận, Spring Security tạo `OAuth2AuthenticatedPrincipal` và ánh xạ thông tin được AS cấp thành các `GrantedAuthority`.

**Custom authority converter** là một lớp chuyển đổi **metadata đã xác minh** thành tập authority **phù hợp chính sách riêng của ứng dụng**. Ví dụ, scope `orders.read` do AS cấp có thể được biểu diễn bằng `SCOPE_orders.read` để tương thích OAuth và, nếu chính sách nội bộ quy định, thêm `PERM_ORDER_READ` cho hệ thống service cũ. Converter phải **giới hạn đặc quyền**, không biến giá trị header, query parameter hoặc dữ liệu chưa xác minh thành `ROLE_ADMIN`.

Bài thuộc chương **Principal và authority** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, kết nối opaque token với JWT, scope, audience, thời hạn, thu hồi, introspection, caching và khả năng chịu lỗi. Ví dụ chính sử dụng **Spring Security Servlet/MVC**, Java 17+ và API Spring Security hiện đại. Tên API và cách wiring có thể khác theo phiên bản; phần kiểm thử phân biệt rõ **unit test converter** và **integration test thực sự gọi AS**.

> **Quy tắc quan trọng:** chuyển đổi authority **sau** khi token đã được xác minh. Converter được phép *diễn giải* quyền đã cấp theo một **allowlist và policy đáng tin**, nhưng không được *tạo ra grant mới* từ dữ liệu client tự khai. Một `Authentication` có nhiều authorities vẫn chưa đủ để bỏ kiểm **audience, tenant, resource ownership hoặc trạng thái thu hồi**.

## 1. Phân biệt principal, authority, role, scope và permission

Năm khái niệm có quan hệ nhưng **không đồng nghĩa**:

| Khái niệm | Ví dụ | Nguồn đáng tin | Ý nghĩa |
| --- | --- | --- | --- |
| **Principal** | `sub=user-123` hoặc client service `sales-worker` | AS introspection và hợp đồng token | Chủ thể được xác thực |
| **Scope** | `orders.read` | AS cấp quyền và xác nhận qua introspection | Phạm vi năng lực OAuth đã được cấp |
| **GrantedAuthority** | `SCOPE_orders.read` | Spring Security mapper/converter đã kiểm | Chuỗi quyền được authorization engine so khớp |
| **Role** | `ROLE_ORDER_OPERATOR` | Policy nội bộ hoặc role metadata AS đáng tin | Nhóm quyền theo mô hình ứng dụng |
| **Permission** | `PERM_ORDER_READ` | Mapping scope/entitlement đã xác minh | Quyền thao tác cụ thể của domain |

**`GrantedAuthority` là khái niệm kỹ thuật**, thường có dạng `SimpleGrantedAuthority("...")`. Spring Security so sánh authority theo chuỗi; **không có quy tắc mặc định rằng `ROLE_ADMIN` luôn mạnh hơn `SCOPE_orders.read`**, trừ khi ứng dụng định nghĩa quy tắc phân quyền như vậy.

**`hasAuthority("SCOPE_orders.read")`** kiểm chính xác chuỗi authority đó. **`hasRole("ADMIN")`** theo mặc định thường kiểm `ROLE_ADMIN`. Một role không phải OAuth scope, và scope không tự tạo role. Việc đổi `orders.read` thành `ROLE_ADMIN` chỉ vì chữ “admin” xuất hiện ở đâu đó là một lỗi **privilege escalation**.

## 2. Luồng opaque token đến authorities và SecurityContext

Giả sử client gửi:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Luồng điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant F as BearerTokenAuthenticationFilter
    participant D as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant M as Custom authority converter
    participant SC as SecurityContext
    participant S as Controller / Service
    C->>F: Authorization: Bearer opaque T1
    F->>D: introspect(T1)
    D->>AS: POST /introspect + credential của RS
    AS-->>D: active=true, scope, aud, sub, exp
    D-->>M: Principal từ metadata đã xác minh
    M-->>F: Authorities được ánh xạ theo policy
    F->>SC: BearerTokenAuthentication
    SC->>S: Principal + GrantedAuthority
    S->>S: Kiểm scope, permission, ownership/tenant
    S-->>C: Response phù hợp chính sách
```

Sơ đồ diễn đạt **mô hình khái niệm**. Nếu customize qua một `OpaqueTokenIntrospector` decorator, việc mapping xảy ra **bên trong đoạn D → principal**; nếu dùng `OpaqueTokenAuthenticationConverter`, nó xảy ra **sau khi introspection thành công, khi tạo Authentication**.

**Không được coi một token “có hình dạng opaque hợp lệ” là đã xác thực**. AS phải xác nhận `active:true` hoặc một nguồn trạng thái tin cậy tương đương. Nếu AS không thể xác minh, không được cấp authorities rồi cho request chạy tiếp.

## 3. Hành vi mặc định: Spring Security ánh xạ scope thành `SCOPE_`

Một introspection response theo RFC 7662:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "exp": 1999999999
}
```

Spring Security opaque-token Resource Server mặc định ánh xạ các scope được công nhận thành authorities:

```text
orders.read  -> SCOPE_orders.read
orders.write -> SCOPE_orders.write
```

Sau xác thực, `Authentication.getPrincipal()` thường là `OAuth2AuthenticatedPrincipal`, và `Authentication` thường là `BearerTokenAuthentication`. Ở các phiên bản Spring Security mới, framework còn có thể thêm authority **`FACTOR_BEARER`** phục vụ mô hình yếu tố xác thực. **Không thay thế hoặc xóa authority do framework cần nếu chưa hiểu semantics của phiên bản đang chạy.**

**Lưu ý về dạng dữ liệu:** trên **HTTP wire**, `scope` của RFC 7662 thường là một **chuỗi phân cách bởi dấu cách**. Khi đi qua thư viện introspection, attribute có thể được **chuẩn hóa thành `Collection<String>`**, ví dụ `List<String>`. Vì vậy, converter phải làm việc với **kiểu dữ liệu thực tế của principal** và hợp đồng AS, không ép cứng một kiểu rồi bỏ kiểm tra.

**RFC 7662 chỉ bắt buộc field `active`**. Các field `scope`, `sub`, `client_id`, `aud`, `exp` là tùy chọn trong response theo chuẩn. Tuy nhiên, nếu RS cần chúng để kiểm authorization, **thiếu trường vẫn phải bị xử lý fail-closed theo hợp đồng RS–AS**.

## 4. Khi nào cần custom authority converter?

Không nên tùy biến chỉ để “có thêm code”. Các trường hợp hợp lý:

1. **Domain permissions:** ánh xạ `orders.read` thành `PERM_ORDER_READ` để sử dụng cùng hệ thống method security cũ.
2. **Giảm đặc quyền:** chỉ giữ những scope được RS hiểu, không tự nhập toàn bộ roles từ một claim bất kỳ.
3. **Tương thích nhiều hệ thống:** một AS phát scope thống nhất, các RS khác nhau dùng các authority có tên riêng.
4. **Role/entitlement có kiểm soát:** RS thật sự cần một role do AS cấp, nhưng chỉ chấp nhận các giá trị trong allowlist rõ ràng.
5. **Phân biệt principal user và client:** quyền cho Client Credentials token khác quyền delegated-user token.
6. **Migration:** dần chuyển authorization policy từ role-based sang permission-based mà không cấp quyền rộng hơn.
7. **Security auditing:** kiểm soát nguồn gốc từng authority và đo các trường hợp mapping bị từ chối.

**Không cần converter** nếu `hasAuthority("SCOPE_orders.read")` đã đáp ứng toàn bộ yêu cầu. Một mapping không được quản lý tốt có thể làm tăng rủi ro hơn là dùng scope trực tiếp.

### Không nên đặt gì trong converter?

Converter thường **không phải nơi** tự kiểm ownership của `order-42`, truy vấn tenant business table hay gọi nhiều remote APIs theo mỗi request. Đó là trách nhiệm **authorization theo operation và đối tượng** trong service/database. Converter cũng không xác minh DPoP/mTLS proof của **HTTP request hiện tại** chỉ bằng principal attributes.

## 5. Threat model: nguồn authority có thể bị giả mạo ở đâu?

| Nguồn dữ liệu | Độ tin cậy | Có thể dùng để cấp authority? |
| --- | --- | --- |
| `scope` trong introspection response của AS được xác thực | Đáng tin **trong phạm vi issuer/audience/caller contract** | Có, theo allowlist và policy |
| `client_id`, `sub` từ introspection được xác minh | Danh tính/metadata do AS xác nhận | Có thể dùng làm điều kiện bổ sung, **không tự là quyền** |
| Role claim từ AS có schema và provenance được quản lý | Phụ thuộc hợp đồng và tenant | Có thể, **chỉ mapping giá trị đã cho phép** |
| Header `X-Role: ADMIN` do client gửi | Không tin cậy | **Không** |
| JSON body `{"permissions":["ALL"]}` do client gửi | Không tin cậy | **Không** |
| Query `?scope=orders.write` | Không chứng minh token đã được cấp scope | **Không** |
| JWT payload chưa xác minh chữ ký | Không tin cậy | **Không** |
| Cache principal của token khác cùng `sub` | Sai context | **Không** |
| Data từ API profile bên thứ ba chưa ràng buộc principal/issuer | Chưa đủ tin cậy | Không tự nâng quyền |

Một lỗi điển hình:

```java
// SAI: client điều khiển header, không phải AS cấp quyền.
String role = request.getHeader("X-Role");
authorities.add(new SimpleGrantedAuthority("ROLE_" + role));
```

Một lỗi khác:

```java
// SAI: cắt bớt tên scope rồi suy ra quyền quản trị.
if (scope.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
```

**Authority phải xuất phát từ dữ liệu đã được xác minh và mapping minh bạch.** Tên claim “roles” không tự chứng minh nguồn đáng tin; AS phải kiểm token và chỉ trả metadata caller được phép xem.

## 6. Hai điểm mở rộng: authority converter và authentication converter

Trong Spring Security có **hai con đường liên quan nhưng khác nhau**:

| Điểm mở rộng | Nhận gì? | Trả gì? | Dùng khi nào? |
| --- | --- | --- | --- |
| **Custom `OpaqueTokenIntrospector` / decorator** | Raw token; gọi delegate xác minh và nhận `OAuth2AuthenticatedPrincipal` | Một `OAuth2AuthenticatedPrincipal` mới với authorities đã mapping | Phần lớn trường hợp chỉ muốn đổi authority |
| **`OpaqueTokenAuthenticationConverter`** | Raw token **và** principal của **introspection thành công** | `Authentication` hoàn chỉnh | Cần kiểm soát cách khởi tạo Authentication, principal hoặc authorities |
| **`Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>` do ứng dụng tự viết** | Principal đã xác minh | Collection authorities | Tách logic mapping để dùng/test trong hai điểm mở rộng trên |

**`OpaqueTokenAuthenticationConverter` là interface thật** trong package `org.springframework.security.oauth2.server.resource.introspection`; chữ ký trọng tâm:

```java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

Spring Security cung cấp extension point này từ **5.8**, ví dụ `OpaqueTokenAuthenticationProvider#setAuthenticationConverter(...)`. Cách một bean/DSL thực tế được chọn phụ thuộc **phiên bản Spring Security và cách cấu hình filter chain**. Trong phần mã thực hành dưới đây, cách chính được lựa chọn là **decorator `OpaqueTokenIntrospector`**, đơn giản hơn khi yêu cầu chỉ là map authorities.

**Không nhầm với `JwtAuthenticationConverter`**: converter đó dành cho pipeline JWT. Gắn một `JwtGrantedAuthoritiesConverter` vào ứng dụng opaque mà không có bridge thích hợp sẽ **không tự thực hiện authority mapping** cho `OAuth2AuthenticatedPrincipal`.

## 7. Định nghĩa hợp đồng mapping trước khi viết Java

Giả sử RS có tên `orders-api` và policy được xác nhận:

| Scope AS đã cấp | Authority chuẩn được giữ | Permission ứng dụng có thể bổ sung | Operation dự kiến |
| --- | --- | --- | --- |
| `orders.read` | `SCOPE_orders.read` | `PERM_ORDER_READ` | GET đơn hàng, sau khi kiểm owner |
| `orders.write` | `SCOPE_orders.write` | `PERM_ORDER_WRITE` | Tạo/cập nhật đơn hàng theo policy |
| `orders.approve` | `SCOPE_orders.approve` | `PERM_ORDER_APPROVE` | Phê duyệt đúng tenant/quy trình |
| `billing.read` | **Không mapping trong Orders API** | Không | Scope thuộc API khác |
| `orders.admin` nhưng chưa có trong allowlist | **Không mapping** | Không | Không tự cấp quyền quản trị |

**Quy tắc mapping:** chỉ cấp `PERM_X` khi **đúng scope AS đã cấp** và scope đó nằm trong **mapping server-side**. Với một scope không biết, converter **bỏ qua** hoặc từ chối token theo policy được thiết kế trước; tuyệt đối không tự đặt authority từ chuỗi scope không qua kiểm soát.

Nếu muốn giữ `SCOPE_...` để sử dụng `hasAuthority`, chỉ giữ **các scope được RS công nhận**. Nếu một endpoint dùng mỗi `authenticated()` mà không kiểm scope/permission, việc loại unknown scope không tự bảo vệ endpoint đó. **Default deny và per-route authority check** vẫn rất quan trọng.

**Lưu ý về role:** không tự đổi `orders.approve` thành `ROLE_ADMIN`. Nếu thực sự cần role, hãy có **quy tắc được xem xét và kiểm toán riêng** gắn với grant/entitlement được AS xác nhận.

## 8. Java: viết một converter authority tái sử dụng

Ví dụ sau sử dụng `Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>` của Spring Framework. Nó chấp nhận cả **`scope` dạng String từ RFC 7662** và **collection đã được thư viện chuẩn hóa**, kiểm schema, rồi chỉ mapping **scope có trong allowlist**.

```java
package example.security;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

public final class OrdersAuthorityConverter
        implements Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>> {

    private static final Map<String, String> PERMISSION_BY_SCOPE = Map.of(
        "orders.read", "PERM_ORDER_READ",
        "orders.write", "PERM_ORDER_WRITE",
        "orders.approve", "PERM_ORDER_APPROVE"
    );

    @Override
    public Collection<GrantedAuthority> convert(OAuth2AuthenticatedPrincipal principal) {
        Objects.requireNonNull(principal, "verified principal is required");
        Set<String> grantedScopes = parseScopes(principal.getAttribute("scope"));
        Set<GrantedAuthority> result = new LinkedHashSet<>();

        for (String scope : grantedScopes) {
            String permission = PERMISSION_BY_SCOPE.get(scope);
            if (permission == null) {
                continue; // Không mở rộng quyền cho unknown/unrelated scope.
            }
            result.add(new SimpleGrantedAuthority("SCOPE_" + scope));
            result.add(new SimpleGrantedAuthority(permission));
        }
        return List.copyOf(result);
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of(); // Missing scope => zero application permissions.
        }
        Set<String> scopes = new LinkedHashSet<>();
        if (raw instanceof String value) {
            // RFC 7662: scope trong HTTP response là chuỗi phân cách bằng SP.
            if (value.isBlank()) {
                return Set.of();
            }
            for (String item : value.split(" ", -1)) {
                if (!item.isEmpty()) {
                    validateScope(item);
                    scopes.add(item);
                }
            }
        } else if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException("Invalid scope schema");
                }
                validateScope(scope);
                scopes.add(scope);
            }
        } else {
            throw new BadOpaqueTokenException("Unsupported scope schema");
        }
        return scopes;
    }

    private static void validateScope(String scope) {
        if (scope.isBlank() || scope.length() > 128
                || scope.indexOf(' ') >= 0
                || scope.indexOf('\t') >= 0) {
            throw new BadOpaqueTokenException("Invalid scope value");
        }
    }
}
```

### Những quyết định trong đoạn mã

1. **Không phân tích token raw**: converter chỉ thấy principal mà delegate đã xác nhận.
2. **Không lấy scope từ client request**: chỉ từ `principal.getAttribute("scope")` đã được AS/implementation introspection cung cấp.
3. **Allowlist tường minh**: không có mapping `billing.read` hay `orders.admin` nên chúng không biến thành authority của Orders API.
4. **Không thêm role không được cấp**: `PERM_ORDER_READ` là tên nội bộ có mapping chính xác từ `orders.read`, không phải một quyền quản trị suy diễn.
5. **Không mở quyền khi thiếu scope**: collection rỗng; protected route phải thực sự dùng `hasAuthority`/`hasScope` chứ không chỉ `authenticated()`.
6. **Không tự loại bỏ `FACTOR_BEARER` nếu ứng dụng dùng multi-factor policy**: ví dụ chỉ trả authorities liên quan scope; nếu sử dụng converter ở tầng tạo `Authentication`, phải kiểm framework còn giữ các marker/factors cần thiết hay không.
7. **Giới hạn schema là policy triển khai**: max length 128 là ràng buộc minh họa của RS, không phải một chiều dài cố định mà RFC 7662 bắt buộc.

**Không lạm dụng `split("\\s+")` mà không có hợp đồng**: RFC biểu diễn scope bằng dấu cách ASCII. Chuẩn hóa tùy tiện dữ liệu không hợp lệ có thể che vấn đề giữa AS và RS. Với thư viện trả `Collection<String>`, kiểm từng phần tử trước mapping.

## 9. Java: bọc OpaqueTokenIntrospector để áp audience và converter

Một **decorator** gọi introspector đã được cấu hình, kiểm audience chính xác rồi trả `DefaultOAuth2AuthenticatedPrincipal` với authorities do converter tạo:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Converter<OAuth2AuthenticatedPrincipal,
        Collection<GrantedAuthority>> authorityConverter;
    private final String expectedAudience;

    public OrdersPolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            Converter<OAuth2AuthenticatedPrincipal,
                Collection<GrantedAuthority>> authorityConverter,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.authorityConverter = Objects.requireNonNull(authorityConverter);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Nếu AS trả inactive hoặc lỗi, delegate ném exception.
        // Tuyệt đối không catch rồi tự tạo principal hợp lệ.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !audienceMatches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Token audience not accepted");
        }
        Collection<GrantedAuthority> mapped = authorityConverter.convert(verified);

        // Giữ subject/name và attributes đã được xác minh.
        // Không tự viết claim 'sub', 'scope', 'client_id' từ request.
        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), verified.getAttributes(), mapped);
    }

    private boolean audienceMatches(Object aud) {
        if (aud instanceof String single) {
            return expectedAudience.equals(single);
        }
        if (aud instanceof Collection<?> list && !list.isEmpty()) {
            for (Object item : list) {
                if (!(item instanceof String value) || value.isBlank()) {
                    return false;
                }
            }
            return list.contains(expectedAudience);
        }
        return false;
    }
}
```

**Tại sao kiểm audience trước khi mapping?** Nếu token `aud=billing-api` nhưng cũng mang scope có tên `orders.read`, RS **không** được tiếp tục như token dành cho Orders. Audience và scope là **hai điều kiện khác nhau**, không thay thế cho nhau.

**Không dùng `aud.toString().contains("orders-api")`**. Audience cần exact match; collection phải được kiểm schema. Nếu AS không gửi `aud` nhưng RS yêu cầu, đó là **lỗi contract** và cần xử lý fail-closed, không cho phép fallback sang một value do client khai.

**Giữ metadata đã xác minh** có ích cho policy phía sau như subject/tenant/`cnf`. Tuy nhiên, đừng log/serialize toàn bộ principal. Nếu cần cắt metadata vì privacy, phải có **hợp đồng RS–AS rõ** và chắc chắn không xóa field mà các kiểm tra bảo mật khác cần.

## 10. Cấu hình Spring Boot: bean và SecurityFilterChain

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Phân biệt danh tính:** `orders-api-introspection` là credential của **RS gọi AS introspection**. Nó không bắt buộc bằng `client_id=sales-portal` trong metadata của token do AS cấp cho OAuth client. Không commit secret thật vào YAML, log hay URL.

Một cấu hình bean minh họa trên **Spring Security 6.5+/7.x** (đối chiếu builder theo version dự án):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret,
        @Value("${app.security.expected-audience}")
        String expectedAudience) {

        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), expectedAudience);
    }
}
```

**Mỗi bước trong bean đều cần kiểm:**

- `SpringOpaqueTokenIntrospector` thực sự gọi **AS tin cậy qua HTTPS**, xác thực RS caller và kiểm `active`.
- Không tạo hai bean `OpaqueTokenIntrospector` khiến filter chain dùng **delegate thô** thay vì wrapper.
- Khi custom bean được khai báo, Boot auto-configuration có thể **back off**; integration test phải chứng minh bean được sử dụng.
- Không tạo circular dependency khi một bean decorator tự inject chính interface `OpaqueTokenIntrospector` rồi lại được resolve về nó.
- Introspection timeout/TLS/secret rotation phải được cấu hình cho HTTP client hoặc component được hỗ trợ theo phiên bản.
- Nếu dùng Client Credentials hoặc multiple AS, mapping/grant/issuer policy phải rõ, không chọn AS từ request header.

### SecurityFilterChain sử dụng authorities đã mapping

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp cho API không xác thực bằng browser cookie.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("PERM_ORDER_READ")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Chú ý:** `PERM_ORDER_READ` không phải authority mặc định của Spring Security; nó phải **thực sự được converter tạo**. Một bug wiring khiến converter không chạy thì GET có thể nhận 403, **không được sửa bằng `permitAll()`**. Với BFF/cookie-based authentication cần xem lại CSRF protection; không copy `csrf.disable()` máy móc.

## 11. Trực tiếp dùng OpaqueTokenAuthenticationConverter: phạm vi và giới hạn

Nếu cần tùy biến **`Authentication`** chứ không chỉ `GrantedAuthority`, Spring Security có interface `OpaqueTokenAuthenticationConverter`. Khác với `OpaqueTokenIntrospector`, converter này nhận **raw token và principal đã được introspection thành công**.

Chữ ký đầy đủ về ý nghĩa:

```java
@FunctionalInterface
public interface OpaqueTokenAuthenticationConverter {
    Authentication convert(
        String introspectedToken,
        OAuth2AuthenticatedPrincipal authenticatedPrincipal
    );
}
```

Mã minh họa tạo Authentication sau khi principal đã được xác minh:

```java
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenAuthenticationConverter;

OpaqueTokenAuthenticationConverter authenticationConverter =
    (rawToken, verifiedPrincipal) -> {
        var accessToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER, rawToken, null, null);
        var mapped = new OrdersAuthorityConverter().convert(verifiedPrincipal);
        return new BearerTokenAuthentication(verifiedPrincipal, accessToken, mapped);
    };
```

**Đây là fragment minh họa API, không tự động wiring vào mọi Spring Boot application.** Đối với provider do bạn tự quản lý, `OpaqueTokenAuthenticationProvider#setAuthenticationConverter(...)` là một điểm cấu hình. Với Resource Server do Spring Boot/Spring Security dựng, phải kiểm cách khai báo bean/DSL tương ứng **version và filter chain đang chạy**, không cho rằng một local variable như trên sẽ tự được sử dụng.

**Vì sao cách này cần cẩn trọng hơn?**

- Raw Bearer token được truyền vào để tạo `Authentication`, **không được ghi log**.
- Token phải được introspector **xác minh trước**, không coi converter là chỗ tự quyết `active`.
- Nếu thay `Authentication` tùy biến, cần bảo toàn **principal, credentials semantics và marker/factor authorities** mà version Spring Security dùng, kể cả `FACTOR_BEARER` khi áp dụng.
- Một Authentication loại mới có thể khiến controller, audit, method security hoặc thư viện dùng `BearerTokenAuthentication` bị sai assumption; phải test.
- Chỉ map quyền thông thường thì dùng **decorated introspector** đơn giản hơn, ít xâm lấn framework hơn.

## 12. Role mapping có kiểm soát: tại sao không biến scope thành ROLE_ADMIN?

Giả sử AS trả metadata được bảo vệ theo hợp đồng nội bộ:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "roles": ["ORDER_REVIEWER"]
}
```

**`roles` không phải field bắt buộc của RFC 7662**; đây là một thuộc tính **mở rộng của AS**, chỉ đáng tin trong hợp đồng issuer/RS/tenant cụ thể. Không tự nhận `roles` từ một JWT chưa xác minh, request body hoặc user profile endpoint chưa được ràng buộc.

Một mapping role được phê duyệt có thể là:

| AS role đã xác minh | Authority nội bộ được cấp | Điều kiện bổ sung |
| --- | --- | --- |
| `ORDER_REVIEWER` | `ROLE_ORDER_REVIEWER` | Token đúng `aud=orders-api`, grant/user được phép |
| `ORDER_OPERATOR` | `ROLE_ORDER_OPERATOR` | Token đúng RS, role hợp lệ theo tenant |
| `ORDER_ADMIN` | Chỉ cấp nếu **security policy riêng** cho phép | Kiểm grant/entitlement, MFA/PoP nếu bắt buộc |
| Bất kỳ giá trị không có trong allowlist | **Không cấp authority** | Không ghép trực tiếp chuỗi ngoài allowlist |

Một quyền quản trị thường có tác động lớn hơn scope read/write; nếu cần nó, hãy để **AS chính thức cấp entitlement** và RS chỉ map có điều kiện. Tránh đặt converter tự động cấp `ROLE_ADMIN` khi `client_id` thuộc một tổ chức, vì một client có thể đại diện cho nhiều người dùng và quyền khác nhau.

**Client Credentials token** cần policy riêng: đây có thể là service principal, không phải delegated end user. Không tự biến `client_id` thành `sub` của người dùng để tái sử dụng một role user-centric.

## 13. Principal identity không được thay đổi tùy tiện khi convert

Một `DefaultOAuth2AuthenticatedPrincipal` gồm:

- `getName()`: tên principal theo ánh xạ của AS/library (thường từ `sub` nếu có);
- `getAttributes()`: metadata như subject, client ID, audience, scope, expiration, token binding;
- `getAuthorities()`: các quyền đã được ánh xạ.

Trong decorator ở mục 9, ta giữ `getName()` và `getAttributes()` **nguyên ý nghĩa** khi tạo principal mới. Nếu custom converter gán tên mới bằng email do client tự khai hoặc đổi subject thành client ID, các lớp audit/authorization sau đó có thể đánh giá **sai chủ thể**.

| Ngữ cảnh | Principal có thể biểu diễn | Sai lầm cần tránh |
| --- | --- | --- |
| Authorization Code flow với user | End user `sub` do AS xác minh | Dùng email không được AS xác nhận làm owner |
| Client Credentials flow | Client/service principal | Giả định luôn có end user |
| Token Exchange / delegation | Subject và có thể actor theo profile | Xóa actor rồi cấp quyền như user trực tiếp |
| Multi-tenant client | User/client cùng tenant context đã được AS xác minh | Chọn tenant từ header `X-Tenant` một cách độc lập |

**Một token có thể được xác thực mà vẫn thiếu metadata cần cho endpoint**. Khi endpoint yêu cầu user identity hoặc tenant policy, thiếu `sub`/tenant thì phải từ chối hoặc truy vấn **nguồn authorization đáng tin**, không tự tạo giá trị giả.

## 14. Audience, scope, tenant và object ownership: bốn lớp khác nhau

```mermaid
flowchart TD
    T["Opaque token đã introspect"] --> A{"aud có bao gồm orders-api?"}
    A -- "Không" --> N1["Reject: wrong audience"]
    A -- "Có" --> S{"Có scope orders.read?"}
    S -- "Không" --> N2["403 insufficient_scope"]
    S -- "Có" --> M["Custom converter tạo PERM_ORDER_READ"]
    M --> TEN{"Tenant được phép?"}
    TEN -- "Không" --> N3["Deny: tenant boundary"]
    TEN -- "Có" --> OBJ{"Principal sở hữu/được xem order 42?"}
    OBJ -- "Không" --> N4["403 hoặc 404 theo policy"]
    OBJ -- "Có" --> OK["Cho phép đọc order 42"]
```

**Authority converter chỉ giải quyết một bước**, không thay mọi bước:

1. **Audience:** `aud=orders-api` chứng minh token được cấp cho RS đích; không phải scope.
2. **Scope:** `orders.read` chứng minh khả năng thao tác đã được AS cấp; không chứng minh quyền trên mọi object.
3. **Tenant authorization:** business tenant của subject/client phải được đối chiếu với tenant thực tế.
4. **Object-level authorization:** `order-42` có thể thuộc user khác dù token có read scope.

Nếu RS chỉ dùng `hasAuthority("PERM_ORDER_READ")` mà không kiểm tenant/object, kẻ có token hợp lệ có thể đọc dữ liệu **ngoài phạm vi quyền nghiệp vụ**. Đặt kiểm ownership trong service/database, kết hợp method security hoặc query filter, có chiến lược chống TOCTOU phù hợp.

## 15. Method security và kiểm quyền theo tài nguyên

Ví dụ cấu hình:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Trong một Spring-managed service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('PERM_ORDER_READ') and "
                + "@orderPolicy.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return repository.getAuthorizedOrder(orderId);
    }
}
```

`OrderDto`, `repository` và `orderPolicy` là **domain placeholders** cần triển khai. `orderPolicy.canRead` phải dùng subject, tenant, client/actor đã được xác minh; không lấy role/user ID trực tiếp từ header/query client gửi.

**Những điều cần kiểm:**

- `@EnableMethodSecurity` được bật; không mặc định nó tự bật chỉ vì có starter Spring Security.
- Bean được Spring quản lý; **self-invocation** có thể bypass proxy-based method security.
- SpEL `#orderId` chỉ dùng đúng khi Spring nhận diện được parameter name; cần compile metadata/annotation tương ứng.
- Quyền đọc object phải được kiểm trong cùng transaction/policy thích hợp, tránh TOCTOU nếu dữ liệu thay đổi giữa kiểm và truy vấn.
- Code được gọi từ job/messaging ngoài HTTP phải có security principal/delegation phù hợp, không tự tạo user.

**Không thêm authority theo kết quả một query object tại thời điểm login rồi tái dùng mãi**: quyền object thay đổi nhanh hơn access token, cần kiểm tại thời điểm sử dụng.

## 16. Các lỗi thường gặp khi ánh xạ authorities

| Anti-pattern | Hậu quả | Cách đúng |
| --- | --- | --- |
| `scope.contains("read")` | Ghép nhầm scope giống tên | Exact mapping |
| Chuyển `scope` thành `ROLE_` bằng cách nối chuỗi | Role escalation | Allowlist role/entitlement riêng |
| Converter chạy trên header `X-Scope` | Client tự cấp quyền | Chỉ dùng metadata introspection đã xác minh |
| Giữ mọi unknown scope thành quyền domain | Future scope vô tình mở API | Deny unknown hoặc map allowlist |
| Bỏ audience check vì scope trùng | Token RS khác được dùng tại Orders | Kiểm `aud` độc lập |
| Dùng `hasRole("PERM_ORDER_READ")` | Sai prefix `ROLE_`, gây 403/bug | `hasAuthority("PERM_ORDER_READ")` |
| Nhầm `client_id` với end-user `sub` | Truy cập sai người/tenant | Tách client identity và user identity |
| Cache authorities theo user ID | Trộn token khác scope/audience | Cache theo token + issuer + caller context |
| Bắt AS timeout rồi tạo `ROLE_USER` | Fail-open | Không cấp quyền khi verification unavailable |
| Log mọi authorities kèm raw token | Credential/PII leakage | Log outcome/route/correlation ID |
| Test dùng `with(opaqueToken())` rồi kết luận mapping chạy | Converter có thể không được gọi | Integration test AS stub + real bearer |
| Converter xóa `FACTOR_BEARER` trong version cần marker | Thay semantics factor-based auth | Kiểm version/factor contract |
| Mapping admin role từ client name gần đúng | Privilege escalation | AS-granted entitlement + server-side policy |
| Từ chối toàn bộ request vì thấy scope unrelated | Ứng dụng không dùng được token hợp lệ nếu scope mở rộng | Policy rõ: ignore unknown hoặc deny có chủ đích |

Đặc biệt, **cấu hình `anyRequest().authenticated()`** có thể cho truy cập dù converter trả **collection authority rỗng**. Các endpoint nhạy cảm phải khai báo `hasAuthority`/`hasScope` hay domain policy thích hợp. “Không mapping quyền” chỉ an toàn nếu authorization thực sự **kiểm quyền**.

## 17. Revocation và introspection cache ảnh hưởng converter ra sao?

Giả sử AS cho biết T1 có `orders.read` lúc 10:00. Sau đó scope bị thu hồi hoặc token bị revoke lúc 10:05. Nếu RS cache principal/introspection result quá lâu, converter có thể tiếp tục tạo `PERM_ORDER_READ` từ metadata **đã cũ**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: GET Orders với T1
    RS->>AS: introspect T1
    AS-->>RS: active=true, scope=orders.read
    RS->>RS: Converter -> PERM_ORDER_READ
    RS-->>C: Cho phép sau object policy
    AS->>AS: Revoke T1 (commit)
    C->>RS: GET Orders lần nữa
    RS->>Cache: Đọc state còn TTL
    alt Cache positive còn hạn
        Cache-->>RS: Có thể còn scope cũ
    else Hết hạn hoặc invalidated
        RS->>AS: introspect lại
        AS-->>RS: active=false
        RS-->>C: 401 invalid_token
    end
```

**Khác nhau giữa ba cache:**

- **Introspection cache:** lưu kết quả AS theo token, TTL và issuer/caller context.
- **Authority mapping cache:** nếu tự thêm, có thể lưu kết quả mapping từ metadata **đã xác minh** và policy version.
- **SecurityContext:** ngữ cảnh authentication của **request đang xử lý**, không phải cache hợp lệ để dùng lại không giới hạn.

Một cache key hợp lý cần xét **issuer/AS, token fingerprint có bảo vệ, RS caller/policy projection và version mapping**. **Không cache theo `sub` đơn lẻ**, vì một user có thể có nhiều token khác nhau về audience/scope/expiration/binding.

TTL không được vượt token `exp` nếu có và phải phù hợp **revocation SLO**. Không tự kéo dài positive cache khi AS outage. Nếu converter policy thay đổi, cache authority cũng cần **invalidate/versioned** để không dùng quyền cũ.

## 18. AS outage và fail-closed: converter không được cứu token

| Introspection outcome | Điều biết chắc | Quyết định |
| --- | --- | --- |
| `active:true`, metadata hợp lệ, aud đúng | AS xác nhận token trong ngữ cảnh caller | Mapping rồi kiểm endpoint/object |
| `active:false` | Token không được công nhận | Không gọi converter để cấp quyền; thường 401 |
| Timeout/HTTP 5xx/TLS failure | Chưa xác minh được token | **Không cấp quyền**, lỗi dependency có thể 503 |
| AS trả response thiếu scope | Không đủ chứng cứ quyền scope | Converter cấp zero permission hoặc từ chối theo policy |
| AS trả schema scope sai | Metadata không đạt contract | Fail-closed; không tự bỏ qua rồi cấp full role |
| Token active nhưng aud khác | Token không dành cho RS | Từ chối trước authority mapping |
| Cached `active:true` hết TTL | Bằng chứng cũ không còn hợp lệ theo cache policy | Không dùng để cấp quyền |

**Không viết**:

```java
// SAI: khi AS lỗi, tự cho người gọi quyền đọc.
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return principalWithAuthority("PERM_ORDER_READ");
}
```

**Đừng biến mọi network failure thành `BadOpaqueTokenException`** chỉ để HTTP trả 401; điều đó vừa che dấu AS outage vừa gây negative cache không đúng. Lỗi token/metadata không hợp lệ và lỗi dependency nên được phân biệt trong vận hành, dù cả hai đều **không cấp quyền**.

## 19. DPoP và mTLS: authority không thay bằng chứng sở hữu token

Sender-constrained opaque token có thể mang metadata:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

Theo **RFC 9449**, DPoP cần **proof JWT ký bằng private key** cho request hiện tại: kiểm `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi được yêu cầu, so thumbprint với `cnf.jkt`. Theo **RFC 8705**, mTLS certificate-bound token đòi **chứng chỉ client đã được xác minh** và khớp `cnf["x5t#S256"]`.

**Authority converter chỉ thấy `OAuth2AuthenticatedPrincipal`**, không đủ thông tin để tự kiểm request-level proof của DPoP hoặc TLS client certificate. Một token có `PERM_ORDER_READ` nhưng thiếu proof hợp lệ **vẫn phải bị từ chối** nếu AS cấp sender-constrained token. Không downgrade sang Bearer để “không làm phiền converter”.

Nếu proxy kết thúc TLS, backend không được tin `X-Client-Cert` do client tự gửi; cần verified metadata qua trusted gateway/mTLS. Việc ánh xạ authorities không làm mất điều kiện kiểm `cnf`.

## 20. Quyền riêng tư khi converter thấy client information

Introspection có thể cho RS thấy `client_id`, `sub`, `aud`, `scope` và metadata khác. Dù raw opaque token không tự mô tả, converter vẫn có thể vô tình lộ những dữ liệu đó nếu logging sai.

```java
// SAI: có thể log raw bearer credential + toàn bộ user/client metadata.
log.debug("Token {} principal {}", token, principal);

// NÊN: chỉ ghi outcome và loại permission/policy có cardinality thấp.
log.info("Authority mapping outcome={} component={}",
         "scope_not_mapped", "orders-api");
```

**Không log:**

- Raw Bearer access token, refresh token, introspection form body, client secret.
- Toàn bộ `OAuth2AuthenticatedPrincipal`, `Authentication.getCredentials()`, `getAttributes()`.
- User ID, email, client/tenant association hoặc `cnf` thumbprint vào metric labels công khai.
- Full URL query chứa token hay authorization code không cần thiết.

**Observability nên gồm:** số request mapping thành công, unknown-scope count, audience mismatch, introspection dependency failure, quyền bị từ chối theo route và revocation latency. Ghi **correlation ID** thay vì raw token để đối chiếu sự kiện.

Nếu AS hạn chế metadata theo introspection caller, converter không được tự truy vấn nơi khác để “lấy thêm” thông tin AS cố ý không công bố. Cache metadata cũng phải **partition theo caller/policy** để không làm lộ thông tin giữa các RS.

## 21. Unit test converter: kiểm allowlist, scope schema và bất biến

Ví dụ JUnit 5 dùng `DefaultOAuth2AuthenticatedPrincipal` làm principal **đã xác minh giả lập**. Test này kiểm **logic converter**, không chứng minh AS đã cấp token.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class OrdersAuthorityConverterTest {
    private final OrdersAuthorityConverter converter = new OrdersAuthorityConverter();

    private OAuth2AuthenticatedPrincipal principal(Object scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("sub", "user-123", "scope", scope),
            List.of());
    }

    @Test
    void mapsOnlyAllowedScope() {
        var granted = converter.convert(principal(List.of(
            "orders.read", "billing.read")));
        Set<String> values = granted.stream()
            .map(a -> a.getAuthority())
            .collect(Collectors.toSet());
        assertEquals(Set.of("SCOPE_orders.read", "PERM_ORDER_READ"), values);
    }

    @Test
    void supportsRfcScopeString() {
        var granted = converter.convert(principal("orders.read orders.write"));
        assertEquals(4, granted.size());
    }

    @Test
    void unknownScopeDoesNotCreateAdmin() {
        var granted = converter.convert(principal(List.of("orders.admin")));
        assertTrue(granted.isEmpty());
    }

    @Test
    void malformedScopeTypeFails() {
        assertThrows(BadOpaqueTokenException.class,
            () -> converter.convert(principal(List.of(42))));
    }

    @Test
    void missingScopeCreatesNoPermissions() {
        var p = new DefaultOAuth2AuthenticatedPrincipal(
            "user-123", Map.of("sub", "user-123"), List.of());
        assertTrue(converter.convert(p).isEmpty());
    }
}
```

**Các phép thử cần bổ sung:** scope khác chữ hoa/thường, duplicate scope, chuỗi rỗng, collection chứa null, scope chứa tab, unknown scope trong AS metadata, thay đổi allowlist, không sinh `ROLE_ADMIN`, đồng thời kiểm **không mutate original principal**.

**Không nhầm test này với security integration test**: principal tạo từ `Map.of` là dữ liệu giả; nó không đi qua `BearerTokenAuthenticationFilter` hay AS introspection.

## 22. Unit test decorator: AS lỗi thì không cấp authority

Unit test lớp `OrdersPolicyIntrospector` nên dùng delegate giả có hành vi cố định:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersPolicyIntrospectorTest {

    @Test
    void rejectsWrongAudienceEvenWhenScopeMatches() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("aud", "billing-api", "scope", List.of("orders.read")),
                List.of());

        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }

    @Test
    void propagatesInvalidTokenFromDelegate() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Inactive token");
        };
        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T2"));
    }

    @Test
    void acceptsVerifiedPrincipalAndMapsPermissions() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("aud", List.of("orders-api"), "scope", List.of("orders.read")),
                List.of());
        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        var result = introspector.introspect("opq_test_T3");
        assertTrue(result.getAuthorities().stream()
            .anyMatch(a -> "PERM_ORDER_READ".equals(a.getAuthority())));
    }
}
```

**Cần thêm test** khi delegate trả null, `aud` sai kiểu, list `aud` chứa number, audience không tồn tại, AS timeout exception và policy change. Nếu delegate ném lỗi transport, wrapper phải **không biến thành principal** hoặc giả `active:false` không có căn cứ.

## 23. MockMvc và integration test: kiểm wiring thật

Spring Security Test có `opaqueToken()` để tạo **Authentication giả lập**, ví dụ:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mvc.perform(get("/api/orders/42").with(opaqueToken()
        .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isOk());
```

**Đây chỉ là fragment**: `mvc` và domain test fixture cần được tạo trong lớp test; cần import `SimpleGrantedAuthority`. Điều đặc biệt quan trọng: `with(opaqueToken())` **bỏ qua hoặc thay thế một phần luồng introspection thật**, do đó **không chứng minh converter hoặc bean decorator đang chạy**.

Để kiểm chính xác wiring, cần **integration test với AS stub**:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Security RS thật
    participant AS as Introspection Stub
    T->>RS: Bearer opq_test_read
    RS->>AS: POST /introspect + RS test credential
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: Converter tạo PERM_ORDER_READ
    RS-->>T: 200 nếu order ownership đạt
    T->>RS: Bearer opq_test_unrelated
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=orders-api, scope=billing.read
    RS-->>T: 403 (không có PERM_ORDER_READ)
    T->>RS: Bearer opq_test_wrong_aud
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api, scope=orders.read
    RS-->>T: Reject (wrong audience)
```

**Test phải chứng minh** request đi qua **filter chain thật**, kết nối AS test URI/credential đúng, introspector đã kiểm `active`, wrapper đã kiểm audience, converter đã map authorities, và policy `hasAuthority("PERM_ORDER_READ")` thực sự quyết định quyền. Không sử dụng production token/client secret trong các test này.

## 24. HTTP status: converter không quyết định toàn bộ mã lỗi

| Tình huống | Kết luận | Phản hồi thường gặp |
| --- | --- | --- |
| Không Bearer token ở protected endpoint | Chưa được xác thực | `401 Unauthorized` |
| Token bị AS từ chối `active:false` | Invalid token | `401 invalid_token` |
| Token active nhưng sai audience | Token không dành cho RS | Thường `401 invalid_token` |
| Token active đúng audience, scope không mapping | Auth có thể hợp lệ nhưng không đủ authority | **403 insufficient_scope** hoặc `403` theo policy |
| Token có `PERM_ORDER_READ` nhưng sai object/tenant | Không có quyền nghiệp vụ | `403` hoặc `404` theo policy |
| AS timeout, không có cache hợp lệ | Không xác minh được | Không cấp quyền; lỗi dependency có thể `503` |
| DPoP-bound token thiếu proof | Không có sender proof | Từ chối theo DPoP policy |
| Custom converter bị lỗi schema | Không đủ bằng chứng quyền | Không cấp quyền; lỗi được phân loại theo implementation |

Ví dụ scope thiếu:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Đừng khẳng định `hasAuthority("PERM_ORDER_READ")` mặc định luôn sinh Bearer challenge `insufficient_scope`**: tùy phiên bản, exception handler và lớp authorization, kết quả có thể là 403 thông thường. Nếu API muốn contract lỗi OAuth cụ thể, phải cấu hình và kiểm thử `AccessDeniedHandler`/`AuthenticationEntryPoint` phù hợp, không tiết lộ PII/secret.

## 25. Ma trận kiểm thử an toàn cho custom authority converter

| Kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| `scope=orders.read` từ AS đã xác minh | Có `SCOPE_orders.read` và `PERM_ORDER_READ` |
| `scope=orders.write` | Có `PERM_ORDER_WRITE`, không tự có read nếu policy không cấp |
| `scope=orders.approve` | Có `PERM_ORDER_APPROVE`, vẫn cần approval/object policy |
| Scope chỉ có `billing.read` | Không có Orders permission |
| Scope unknown `orders.admin` | Không tạo `ROLE_ADMIN` hay full access |
| Scope `Orders.Read` khác case | Không match `orders.read` |
| Scope lặp hai lần | Authority output không trùng |
| Scope String với SP separators | Parse đúng theo contract |
| Scope List<String> từ thư viện | Map đúng các phần tử |
| Scope collection có number/null | Từ chối schema |
| Scope field không tồn tại | Zero permission, protected route từ chối |
| AS trả `active:false` | Không gọi converter để cấp quyền |
| AS trả HTTP 200 + `active:false` | Không hiểu nhầm 200 là token hợp lệ |
| AS timeout/TLS error | Không tự tạo `PERM_ORDER_READ` |
| `aud=billing-api` nhưng scope orders.read | Reject trước mapping |
| `aud` thiếu/sai kiểu | Reject theo RS contract |
| Expected audience đọc từ `X-Audience` do caller gửi | Cấu hình bị test phát hiện và loại bỏ |
| Request có `X-Role: ADMIN` | Không phát sinh `ROLE_ADMIN` |
| Custom `roles` từ AS không có allowlist | Không tự thêm role |
| Client Credentials token thiếu user subject | Không tự giả mạo end user |
| User có scope read nhưng order khác tenant | Domain policy từ chối |
| Converter được đăng ký nhưng filter chain dùng delegate thô | Integration test phát hiện |
| `with(opaqueToken())` test thành công | Không xem đó là bằng chứng AS/converter chạy |
| AS stub trả active đúng aud/scope | Integration test xác minh authority qua HTTP |
| Revoked T1, cache cũ hết TTL | Không còn quyền sau revocation SLO |
| Hai token cùng sub khác audience/scope | Không chia sẻ cached authorities |
| Mapping policy thay đổi | Cache version/invalidation được áp dụng |
| DPoP token thiếu proof nhưng có scope | Bị từ chối, không downgrade Bearer |
| mTLS-bound token có forwarded cert giả | Không chấp nhận chứng chỉ chưa được xác minh |
| Debug serialization của Authentication | Không lộ raw token/PII |
| Converter bị gọi đồng thời | Không có mutable shared state gây trộn quyền |
| `PERM_ORDER_READ` có mặt nhưng không đủ ownership | Vẫn deny object trái quyền |

**Test theo lớp:** unit test converter, unit test wrapper, MockMvc test controller/route, AS-stub integration test, E2E qua gateway nếu có token sender constraint hoặc proxy đặc thù. Không dùng token production, client secret thật hoặc user data thật làm fixture.

## 26. Tình huống xuyên suốt: cùng client, khác token, khác permission

Giả sử AS phát:

```text
Token T_READ:
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.read
  active    = true

Token T_WRITE:
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.write
  active    = true

Token T_BILL:
  client_id = sales-portal
  sub       = user-123
  aud       = billing-api
  scope     = billing.read
  active    = true
```

| Request | Mapping | Kết quả theo policy |
| --- | --- | --- |
| T_READ → GET order 42 của user-123 | `PERM_ORDER_READ` | Có thể cho phép sau kiểm ownership |
| T_READ → POST tạo order | Không `PERM_ORDER_WRITE` | 403 |
| T_WRITE → POST theo đúng tenant | `PERM_ORDER_WRITE` | Có thể cho phép; kiểm business invariants |
| T_WRITE → GET nếu chỉ đòi read | Không tự có `PERM_ORDER_READ` | 403 trừ khi policy cấp riêng read |
| T_BILL → GET Orders | Audience sai | Reject token, không chạy converter Orders |
| T_READ → GET order 99 của user-999 | Read authority có nhưng owner sai | 403/404 |
| T_READ sau khi bị AS revoke | Introspection inactive sau cache SLO | 401 |
| T_READ khi AS outage và không cache hợp lệ | Không có bằng chứng xác minh | Fail-closed, không cấp quyền |

**Bài học:** cùng `client_id` hoặc `sub` không có nghĩa hai token có quyền giống nhau. **Mỗi request phải dùng authorities của chính token đã xác minh**, đúng audience và trạng thái, rồi mới áp domain authorization. Converter không nên cache quyền theo user/client identity để dùng lại cho tất cả token khác nhau.

## 27. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist trước production

- Nắm rõ **principal, scope, role, authority, permission**; không tự coi chúng là cùng một field.
- Xác minh opaque token qua **AS introspection RFC 7662** trước khi mapping authorities.
- Phân biệt `client_id` của OAuth client với credential của **RS introspection caller**.
- Dùng **allowlist server-side**, exact scope mapping; không tạo `ROLE_ADMIN` từ header/client input.
- Kiểm expected audience từ cấu hình đáng tin trước khi cho converter cấp permission.
- Chấp nhận kiểu `scope` theo AS/framework contract (String/List), fail-closed với schema lạ.
- Chỉ cấp permissions gắn với grant đã được xác minh; unknown scopes không tự mở quyền.
- Không xóa principal name/attributes hoặc framework factor authorities một cách không kiểm soát.
- Chọn extension point đúng: introspector decorator cho mapping thông thường; `OpaqueTokenAuthenticationConverter` khi cần Authentication tùy biến.
- Xác minh bean/filter chain thực sự dùng converter hoặc introspector đã cấu hình.
- Routes và services kiểm `hasAuthority`/scope, không chỉ `authenticated()` cho dữ liệu nhạy cảm.
- Object/tenant authorization được thực thi tại service/database; method security được bật và test.
- Không nhầm Client Credentials principal với end-user subject.
- Cache introspection theo issuer/token/caller và TTL/revocation SLO; cache authority version hóa theo policy.
- AS outage/credential lỗi không fail-open; phân biệt invalid token và dependency unavailable.
- Sender-constrained token phải kiểm DPoP/mTLS proof tại request, không dùng permission thay thế proof.
- Không log raw token, toàn bộ principal, client secret, DPoP JWT hoặc user–tenant metadata không cần.
- Có unit tests mapping, AS-stub integration, revoke/cache/fault injection và E2E policy.

### Câu hỏi tự kiểm tra

1. `OAuth2AuthenticatedPrincipal` khác `GrantedAuthority` ở điểm nào?
2. `scope=orders.read` thường được Spring Security ánh xạ thành authority gì?
3. `hasRole("ADMIN")` và `hasAuthority("ROLE_ADMIN")` quan hệ thế nào?
4. Tại sao việc thêm `ROLE_ADMIN` từ `X-Role` là lỗi bảo mật?
5. Custom `Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>` được dùng ở đâu trong pipeline opaque token?
6. `OpaqueTokenIntrospector` decorator khác `OpaqueTokenAuthenticationConverter` ở đầu vào/đầu ra nào?
7. Vì sao converter phải có allowlist cho scope không biết?
8. Một token `active:true` có `orders.read` nhưng `aud=billing-api` có được dùng tại Orders không?
9. Tại sao token có scope `orders.read` chưa đủ để đọc mọi order?
10. Khi `scope` được thư viện chuyển thành `List<String>`, converter parse như `String` sẽ gặp rủi ro gì?
11. Nếu `scope` không tồn tại, vì sao trả collection authorities rỗng **chưa đủ** bảo đảm API an toàn khi route chỉ cấu hình `authenticated()`?
12. Vì sao `with(opaqueToken())` trong MockMvc không chứng minh AS đã được gọi hoặc converter thực sự chạy?
13. Hai token cùng `sub` nhưng khác scope/audience có được dùng chung cached authority không?
14. Khi token bị revoke, những cache nào quyết định độ trễ RS ngừng cấp quyền?
15. Một token DPoP-bound có đủ `PERM_ORDER_READ` nhưng không có proof hợp lệ thì sao?
16. Khi AS timeout, converter có thể tự cấp một default user role để giữ availability không?

**Ghi nhớ:** **Custom authority converter là bộ dịch quyền của token đã được AS xác minh**, không phải nơi tự tạo grant. Trong Spring Security opaque Resource Server, có thể ánh xạ `scope` đã được introspection thành `SCOPE_...` hoặc permission nội bộ thông qua **converter có allowlist**, rồi áp dụng trong **decorated `OpaqueTokenIntrospector`** hoặc `OpaqueTokenAuthenticationConverter` khi thực sự cần tùy biến Authentication. Muốn an toàn, phải kiểm **audience, scope, principal loại user/client, tenant, object-level authorization, cache/revocation và khả năng chịu lỗi**; không dùng client headers, token raw hay metadata chưa được xác minh làm nguồn cấp quyền.

**Tài liệu chuẩn và Spring Security tham khảo:**

- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*, mục Extracting Authorities Manually: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenAuthenticationConverter API*: https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html
- Spring Security — *OpaqueTokenAuthenticationProvider API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html
- Spring Security — *DefaultOAuth2AuthenticatedPrincipal API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
