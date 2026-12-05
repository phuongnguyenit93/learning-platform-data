# Ánh xạ scope thành authority

## 1. Bài toán của dự án

Một opaque access token không công khai claims để Resource Server tự đọc. Resource Server (RS) gửi token tới Authorization Server (AS) qua introspection; AS trả về trạng thái `active` và metadata được phép sử dụng, chẳng hạn `scope`, `aud`, `client_id`, `sub` và `exp`.

Sau khi xác minh token, RS cần biến quyền được cấp thành quyết định truy cập cụ thể. Trong Spring Security, quyết định này thường dựa trên `GrantedAuthority`. Dự án này xây dựng một quy tắc rõ ràng để ánh xạ OAuth scope thành application authority, sau đó áp dụng quy tắc vào endpoint và service method.

Ví dụ, AS cấp scope `orders.read`. RS xác minh token active và đúng audience `orders-api`, rồi ánh xạ scope đó thành authority `PERM_ORDER_READ`. Endpoint đọc đơn hàng yêu cầu đúng authority này. Một token chỉ có `orders.write` không tự động được quyền đọc hoặc duyệt đơn hàng.

**Scope và authority liên quan nhưng không đồng nghĩa:**

- **OAuth scope** là quyền mà AS cấp cho access token trong một resource context.
- **Spring authority** là tên quyền mà ứng dụng dùng để kiểm tra authorization.
- **Application role** như `ROLE_ADMIN` biểu thị vai trò trong mô hình ứng dụng; không nên tự suy ra role từ một scope có tên gần giống.
- **Object-level permission** là quyền trên một tài nguyên cụ thể, ví dụ người dùng có được xem đơn hàng thuộc tenant của họ hay không. Scope rộng không thay thế kiểm tra này.

### 1.1. Mục tiêu học tập

Sau dự án, người học có thể:

- Đọc scope từ introspection response mà không decode opaque token.
- Phân biệt scope, authority, role và quyền trên từng resource.
- Thiết kế bảng ánh xạ scope sang authority theo allowlist.
- Viết custom `OpaqueTokenIntrospector` để bổ sung authority của ứng dụng.
- Kiểm tra audience trước khi tin scope của token.
- Áp dụng `hasAuthority` và `@PreAuthorize` cho endpoint/service.
- Giữ nguyên nguyên tắc deny-by-default khi scope thiếu, lạ hoặc không hợp lệ.
- Viết test cho scope đúng, scope thiếu, scope lạ, sai audience, token inactive và tenant boundary.

### 1.2. Kết quả bàn giao

| Thành phần | Kết quả mong đợi |
| --- | --- |
| Authorization Server | Cấp opaque token có scope theo policy và audience của Orders API |
| Introspection | Trả `active`, `scope`, `aud`, expiry và metadata theo contract |
| Scope mapper | Chỉ ánh xạ scope nằm trong allowlist |
| Resource Server | Xác minh active/audience trước khi tạo authority |
| HTTP security | Endpoint yêu cầu authority tối thiểu theo hành động |
| Service security | Quyền nhạy cảm được kiểm tra tại service boundary |
| Domain layer | Tenant và quyền trên từng đơn hàng được kiểm tra riêng |
| Tests | Có positive/negative tests và chứng minh không có privilege escalation |

## 2. Luồng xử lý từ token tới quyết định truy cập

### 2.1. Sơ đồ

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant M as Scope-to-authority mapper
    participant P as Authorization policy

    C->>R: Request + Bearer opaque token
    R->>A: Introspection request (authenticated RS)
    A-->>R: active, aud, scope, exp, sub
    R->>R: Validate active, audience and expiry
    R->>M: Trusted introspection principal
    M->>M: Allowlist scope -> GrantedAuthority
    M-->>R: Authenticated principal + authorities
    R->>P: Check required authority
    P-->>R: Permit or deny
```

Thứ tự quan trọng:

1. RS nhận Bearer token từ Authorization header.
2. RS authenticate chính nó với introspection endpoint bằng client authentication hoặc mTLS theo cấu hình.
3. AS trả introspection response.
4. Introspector xác minh token active; RS kiểm tra audience dành cho chính resource của nó.
5. Mapper đọc scope từ principal đã được introspection xác thực.
6. Mapper chỉ thêm authority đã khai báo trong allowlist.
7. Spring Security kiểm tra authority mà endpoint/service yêu cầu.
8. Domain service tiếp tục kiểm tra quyền trên tenant và object cụ thể.

Không tạo authority trước khi token được introspect thành công. Không lấy scope từ query parameter, request body, header tùy ý hoặc dữ liệu do client tự gửi.

### 2.2. Vì sao opaque token không được decode?

Opaque token là một chuỗi định danh/credential do AS quản lý. Không có cam kết rằng token là JWT hoặc chứa JSON có thể decode. Việc tách quyền phải dựa trên introspection response tin cậy:

```text
opaque token
  -- introspection -->
trusted metadata
  -- allowlist mapping -->
GrantedAuthority
```

Nếu token không active, introspection lỗi hoặc audience không khớp, RS không được dùng scope để cấp quyền.

## 3. Thiết kế scope và authority contract

### 3.1. Scope matrix cho Orders API

Dự án sử dụng các scope độc lập:

| OAuth scope | Ý nghĩa | Application authority |
| --- | --- | --- |
| `orders.read` | Đọc danh sách/chi tiết đơn hàng trong phạm vi được phép | `PERM_ORDER_READ` |
| `orders.write` | Tạo hoặc cập nhật đơn hàng | `PERM_ORDER_WRITE` |
| `orders.approve` | Phê duyệt đơn hàng | `PERM_ORDER_APPROVE` |
| `orders.refund` | Khởi tạo hoàn tiền theo policy | `PERM_ORDER_REFUND` |

Các scope này không tự bao hàm nhau. Có `orders.write` không đồng nghĩa có `orders.read`; có `orders.approve` không tự động cho phép `orders.refund`. Nếu nghiệp vụ cần một quyền bao hàm, hãy biểu diễn rõ trong policy và test, không suy luận từ tên scope.

### 3.2. Phân biệt các loại quyền

| Khái niệm | Ví dụ | Nơi quyết định |
| --- | --- | --- |
| Scope | `orders.read` | AS cấp vào token |
| Authority | `PERM_ORDER_READ` | RS tạo từ scope đã xác minh |
| Role | `ROLE_SUPPORT` | Identity/role policy riêng được tin cậy |
| Tenant context | `tenant_id=tenant-17` | Claim/identity đã xác minh và tenant policy |
| Object permission | Có được đọc order `ord-123` không | Domain service/repository policy |

Không map `orders.admin` thành `ROLE_ADMIN` chỉ vì tên có chữ admin. Role có thể mở quyền trên nhiều module; một scope thường chỉ có ý nghĩa trong resource/API cụ thể. Nếu ứng dụng cần role, định nghĩa claim/authority role riêng, kiểm soát issuer và mapping riêng.

### 3.3. Allowlist thay vì tạo authority tùy ý

Không tạo authority bằng cách nối prefix vào mọi chuỗi scope nhận được. Cách đó làm contract ứng dụng phụ thuộc trực tiếp vào mọi giá trị AS có thể phát hành, kể cả scope thử nghiệm hoặc scope không dành cho RS này.

Dùng allowlist tĩnh hoặc cấu hình được review:

```text
orders.read     -> PERM_ORDER_READ
orders.write    -> PERM_ORDER_WRITE
orders.approve  -> PERM_ORDER_APPROVE
orders.refund   -> PERM_ORDER_REFUND
unknown.scope   -> no application authority
```

Scope lạ không được biến thành quyền ứng dụng. Có thể giữ authority chuẩn `SCOPE_unknown.scope` do Spring introspector cung cấp để chẩn đoán, nhưng không endpoint nào được cấp quyền dựa trên authority đó.

### 3.4. Quyền tối thiểu theo endpoint

| HTTP method | Route | Authority bắt buộc |
| --- | --- | --- |
| GET | `/orders`, `/orders/{id}` | `PERM_ORDER_READ` |
| POST | `/orders` | `PERM_ORDER_WRITE` |
| PUT/PATCH | `/orders/{id}` | `PERM_ORDER_WRITE` |
| POST | `/orders/{id}/approve` | `PERM_ORDER_APPROVE` |
| POST | `/orders/{id}/refund` | `PERM_ORDER_REFUND` |

Mỗi route chỉ yêu cầu quyền cần thiết. Không dùng `authenticated()` như policy cuối cùng cho endpoint nghiệp vụ nhạy cảm.

## 4. Introspection response và dữ liệu đầu vào

### 4.1. Ví dụ response

Ví dụ response RFC 7662 đã được rút gọn cho Orders API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "orders-bff",
  "aud": ["orders-api"],
  "scope": "orders.read orders.approve",
  "exp": 1796500000,
  "iat": 1796496400,
  "tenant_id": "tenant-17"
}
```

Đây là metadata từ AS, không phải nội dung giải mã từ opaque token. Trong production, chỉ expose những field RS thực sự cần. `tenant_id` trong ví dụ chỉ đáng tin nếu AS bảo đảm nguồn gốc và semantics của claim; domain vẫn phải kiểm tra tenant/resource ownership.

### 4.2. Scope có thể được biểu diễn thế nào?

RFC 7662 mô tả `scope` như chuỗi các scope phân tách bằng dấu cách. Một số AS hoặc adapter có thể trả collection để tích hợp nội bộ. Mapper cần theo đúng contract đã thống nhất:

- Chuỗi: tách theo khoảng trắng và bỏ phần tử rỗng.
- Collection: chỉ nhận phần tử kiểu String.
- Null hoặc kiểu dữ liệu không hỗ trợ: xem như không có scope; không tạo authority.
- Không tự động đọc `scp`, `permissions`, `roles` hoặc claim khác nếu chưa có contract rõ ràng.

Không dùng substring matching. Ví dụ `orders.read.all` không được coi là `orders.read`; so khớp phải chính xác.

### 4.3. Audience là ranh giới của scope

Scope chỉ được áp dụng trong resource context phù hợp. Một token có `orders.read` nhưng audience chỉ là `billing-api` không được cấp quyền đọc Orders API.

RS phải kiểm tra audience mong đợi, ví dụ `orders-api`, theo contract của AS. Có thể `aud` là một string hoặc collection các string. Nếu thiếu audience, sai audience hoặc claim sai kiểu, từ chối authentication cho resource đó.

## 5. Cấu hình Spring Security Resource Server

Ví dụ cấu hình Servlet application với opaque token introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
```

Credential ở trên là credential của RS để gọi introspection endpoint, không phải access token của người dùng. Đưa secret vào secret manager hoặc cơ chế secret injection của môi trường; không commit giá trị thật.

### 5.1. SecurityFilterChain

```java
@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("PERM_ORDER_READ")
                .requestMatchers(HttpMethod.POST, "/orders")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.PUT, "/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.PATCH, "/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.POST, "/orders/*/approve")
                    .hasAuthority("PERM_ORDER_APPROVE")
                .requestMatchers(HttpMethod.POST, "/orders/*/refund")
                    .hasAuthority("PERM_ORDER_REFUND")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resourceServer ->
                resourceServer.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

Đây là skeleton cho Servlet stack. Hãy kiểm tra route matcher theo cấu trúc endpoint thực tế và đặt các rule cụ thể trước rule tổng quát. Nếu ứng dụng có endpoint public, khai báo `permitAll()` tường minh. `anyRequest().authenticated()` chỉ yêu cầu đã xác thực; endpoint nghiệp vụ vẫn phải có authority rule phù hợp.

### 5.2. Authority mặc định của Spring

Introspector opaque token mặc định của Spring Security thường chuyển scope thành authority có prefix `SCOPE_`:

| Scope trong introspection | Authority mặc định |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |

Nếu chỉ cần policy theo scope, có thể dùng trực tiếp:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Dự án này bổ sung authority theo ngôn ngữ nghiệp vụ (`PERM_ORDER_READ`) để minh họa custom mapping. Giữ prefix và convention nhất quán; không trộn lẫn `ROLE_`, `SCOPE_` và `PERM_` tùy tiện.

## 6. Viết custom OpaqueTokenIntrospector

### 6.1. Quy tắc triển khai

Custom introspector sẽ:

1. Ủy quyền việc gọi introspection cho delegate chuẩn của Spring.
2. Chỉ tiếp tục khi delegate đã xác nhận token active.
3. Kiểm tra audience dành cho `orders-api`.
4. Đọc scope từ principal trả về.
5. Giữ các authority do delegate tạo.
6. Thêm authority nghiệp vụ chỉ với scope có trong allowlist.
7. Trả về principal mới, giữ nguyên attributes cần thiết.

Không tự parse HTTP response introspection trong controller. Tập trung logic xác minh và mapping tại security boundary.

### 6.2. Implementation

```java
package com.example.orders.security;

import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ScopeMappingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Map<String, String> authorityByScope;
    private final String expectedAudience;

    public ScopeMappingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            Map<String, String> authorityByScope,
            String expectedAudience) {
        this.delegate = delegate;
        this.authorityByScope = Map.copyOf(authorityByScope);
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate performs the authenticated RFC 7662 introspection
        // and rejects inactive/invalid tokens.
        OAuth2AuthenticatedPrincipal principal = this.delegate.introspect(token);

        if (!hasAudience(principal.getAttribute("aud"), this.expectedAudience)) {
            throw new OAuth2IntrospectionException(
                    "Token is not intended for this resource server");
        }

        Set<GrantedAuthority> authorities =
                new HashSet<>(principal.getAuthorities());

        for (String scope : readScopes(principal.getAttribute("scope"))) {
            String mappedAuthority = this.authorityByScope.get(scope);
            if (mappedAuthority != null) {
                authorities.add(new SimpleGrantedAuthority(mappedAuthority));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                principal.getName(),
                principal.getAttributes(),
                authorities);
    }

    private static Set<String> readScopes(Object rawScope) {
        if (rawScope instanceof String value) {
            return Arrays.stream(value.trim().split(" +"))
                    .filter(scope -> !scope.isBlank())
                    .collect(Collectors.toUnmodifiableSet());
        }

        if (rawScope instanceof Collection<?> values) {
            return values.stream()
                    .filter(String.class::isInstance)
                    .map(String.class::cast)
                    .filter(scope -> !scope.isBlank())
                    .collect(Collectors.toUnmodifiableSet());
        }

        return Set.of();
    }

    private static boolean hasAudience(Object rawAudience, String expected) {
        if (rawAudience instanceof String value) {
            return expected.equals(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            return values.stream()
                    .anyMatch(value -> expected.equals(value));
        }

        return false;
    }
}
```

Các điểm cần lưu ý:

- Delegate phải là introspector đáng tin cậy được cấu hình với endpoint và client authentication của RS.
- Audience thiếu hoặc sai làm token không được chấp nhận cho Orders API.
- Mapper so khớp scope chính xác, không tạo quyền từ chuỗi tùy ý.
- Mapper giữ authority chuẩn do delegate tạo, ví dụ `SCOPE_orders.read`.
- `PERM_*` là quyền nghiệp vụ do allowlist của RS định nghĩa.
- Code giả định Java 17+ và Spring Security có các API được import; điều chỉnh package/version nếu project dùng phiên bản khác.
- Nếu AS có response contract khác RFC 7662, hãy viết adapter tường minh và test schema; không đoán tên claim.

### 6.3. Đăng ký bean

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                        introspectionUri, clientId, clientSecret);

        Map<String, String> mapping = Map.of(
                "orders.read", "PERM_ORDER_READ",
                "orders.write", "PERM_ORDER_WRITE",
                "orders.approve", "PERM_ORDER_APPROVE",
                "orders.refund", "PERM_ORDER_REFUND"
        );

        return new ScopeMappingOpaqueTokenIntrospector(
                delegate, mapping, "orders-api");
    }
}
```

Khi ứng dụng khai báo bean `OpaqueTokenIntrospector` tùy chỉnh, bean đó được Resource Server sử dụng thay cho introspector tự cấu hình mặc định. Kiểm tra wiring trong application context để tránh vô tình gọi nhầm endpoint hoặc tạo hai đường introspection.

Trong hệ thống cần mTLS, custom HTTP client, timeout/retry hoặc connection pool riêng, cấu hình delegate theo yêu cầu của AS. Không tắt TLS certificate validation để làm cho lab chạy được.

## 7. Sử dụng authority tại controller và service

### 7.1. Endpoint authorization

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public List<OrderSummary> listOrders() {
        return orderService.listVisibleOrders();
    }

    @PostMapping
    public OrderView createOrder(@RequestBody CreateOrderRequest request) {
        return orderService.create(request);
    }

    @PostMapping("/{orderId}/approve")
    public OrderView approve(@PathVariable String orderId) {
        return orderService.approve(orderId);
    }
}
```

Controller không cần tự đọc scope hoặc parse Authorization header. Filter chain đã xác thực token và áp dụng authority rule trước khi gọi handler.

### 7.2. Service-level authorization

Một số thao tác nhạy cảm cần được bảo vệ ngay tại service boundary để không bị bỏ qua khi service được gọi từ một controller hoặc message handler khác.

```java
@Service
public class OrderApprovalService {

    @PreAuthorize("hasAuthority('PERM_ORDER_APPROVE')")
    public OrderView approve(String orderId) {
        // Load the order and perform domain-level authorization.
        return approveWithinAllowedTenant(orderId);
    }
}
```

`@EnableMethodSecurity` phải được bật. Đảm bảo method được gọi qua Spring proxy theo cách method security hỗ trợ; self-invocation trong cùng bean có thể bỏ qua proxy interception.

### 7.3. Scope không thay object-level authorization

Ví dụ một principal có `PERM_ORDER_READ`. Điều đó chỉ nói principal có khả năng đọc đơn hàng trong phạm vi API được cấp. Nó không có nghĩa principal được đọc mọi order trong mọi tenant.

Domain service cần kiểm tra:

- Tenant của principal có khớp tenant của order không?
- Người dùng/client có quan hệ hợp lệ với order đó không?
- Trạng thái order có cho phép thao tác không?
- Có policy bổ sung như ownership, delegation hoặc separation of duties không?

Ví dụ pseudocode:

```java
Order order = repository.findByIdAndTenantId(
        orderId, currentPrincipal.tenantId())
    .orElseThrow(OrderNotFoundException::new);
```

Ưu tiên query có tenant predicate ngay từ repository thay vì tải object bất kỳ rồi chỉ kiểm tra ở UI. Không tin `tenant_id` do client gửi lên để thay thế tenant context đã xác minh.

## 8. Policy cho nhiều loại principal

### 8.1. User-delegated token và client-credentials token

Hai token có thể có scope giống nhau nhưng principal semantics khác nhau:

- User-delegated token đại diện cho client hành động trong phạm vi user/consent.
- Client-credentials token đại diện cho workload/client, không nhất thiết có người dùng cuối.
- `sub` có thể là user, client hoặc subject theo quy ước AS; không tự suy luận chỉ từ việc claim tồn tại.
- API cần phân biệt actor/client/subject khi audit và áp dụng policy.

Nếu endpoint chỉ dành cho workload, kiểm tra client identity/authorized party theo introspection contract. Nếu endpoint cần user delegation, yêu cầu đúng principal context. Không biến `client_id` thành `ROLE_ADMIN`.

### 8.2. Vai trò ứng dụng

Nếu AS phát hành role claim, hãy định nghĩa mapping riêng, ví dụ:

| Claim đã xác minh | Application authority |
| --- | --- |
| `app_roles: ["support"]` | `ROLE_SUPPORT` |
| `app_roles: ["auditor"]` | `ROLE_AUDITOR` |

Chỉ làm điều này nếu claim có contract, issuer và semantics rõ. Không tự đọc một thuộc tính `roles` tùy ý từ token hoặc cho phép client tự thêm role vào request. Scope-to-authority mapper trong dự án này chỉ xử lý scope; role mapper nên là component riêng để dễ review và test.

## 9. Xử lý scope thiếu, lạ và không hợp lệ

| Trường hợp | Xử lý |
| --- | --- |
| Token inactive | Authentication thất bại |
| Introspection không thành công | Không tạo principal đã xác thực; xử lý dependency failure theo policy |
| Sai/thiếu audience | Từ chối token cho Orders API |
| Scope claim không có | Principal không có application permission từ scope |
| Scope rỗng | Không cấp authority |
| Scope lạ | Không tạo authority nghiệp vụ |
| Scope có ký tự gần giống nhưng không chính xác | Không match |
| Có `orders.read` nhưng endpoint cần approve | Từ chối authorization |
| Có scope đúng nhưng tenant sai | Domain authorization từ chối |
| Token hết hạn hoặc bị revoke | AS trả inactive; RS từ chối theo trạng thái đã xác minh |

Không tự nâng quyền khi metadata thiếu. Với endpoint yêu cầu quyền, thiếu authority thường dẫn tới 403 sau khi authentication hợp lệ; token invalid thường dẫn tới 401. Dependency outage cần được quan sát và phân loại riêng, tránh biến lỗi AS thành một kết quả `active=false` giả.

## 10. Cache và cập nhật mapping

### 10.1. Mapping scope không phải cache token

Bảng ánh xạ scope sang authority thường là cấu hình tĩnh trong phiên bản ứng dụng. Introspection cache là cache kết quả xác minh token. Hai thứ có vòng đời khác nhau:

- Mapping thay đổi khi deploy/reload cấu hình và cần review như authorization policy.
- Introspection cache thay đổi theo token state, expiry và revocation freshness.
- Không cache một quyết định authorization cuối cùng quá lâu nếu domain permission thay đổi thường xuyên.

Nếu authority mapping thay đổi, cần triển khai đồng bộ các RS liên quan. Token đã active không tự nhận quyền mới nếu AS không cấp scope tương ứng và mapper chưa có allowlist entry.

### 10.2. Thời điểm revoke

Một positive introspection cache có thể giữ token active trong một khoảng thời gian sau khi AS revoke. TTL phải nằm trong revocation freshness SLO và không vượt expiry. Nếu hệ thống cần thu hồi gần như tức thời, cần invalidation event hoặc cơ chế online check phù hợp; không tuyên bố cache ngắn là tức thời.

### 10.3. Không đưa raw token vào cache key

Nếu cần cache introspection, dùng HMAC fingerprint của token với key riêng và ràng buộc cache key theo issuer/resource/policy context. Không dùng scope string do request gửi lên làm cache key. Không để cache entry từ Orders API được tái sử dụng ở Billing API.

## 11. Kiểm thử mapping và authorization

### 11.1. Unit test cho mapper

Có thể test mapper bằng delegate giả, không cần gọi AS thật:

```java
@Test
void mapsOnlyAllowlistedScopesAndChecksAudience() {
    OAuth2AuthenticatedPrincipal trustedPrincipal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "scope", "orders.read orders.approve unknown.scope",
                "aud", List.of("orders-api")
            ),
            List.of()
        );

    OpaqueTokenIntrospector delegate =
        token -> trustedPrincipal;

    OpaqueTokenIntrospector mapper =
        new ScopeMappingOpaqueTokenIntrospector(
            delegate,
            Map.of(
                "orders.read", "PERM_ORDER_READ",
                "orders.approve", "PERM_ORDER_APPROVE"
            ),
            "orders-api"
        );

    OAuth2AuthenticatedPrincipal result =
        mapper.introspect("synthetic-token");

    assertThat(result.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("PERM_ORDER_READ", "PERM_ORDER_APPROVE")
        .doesNotContain("PERM_UNKNOWN_SCOPE");
}
```

Test này kiểm tra allowlist mapping với principal do delegate giả trả về. Nó không thay integration test cho HTTP introspection, client authentication, TLS hoặc response parsing của AS.

### 11.2. Ma trận kiểm thử

| ID | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| SC01 | Active token, aud Orders, scope `orders.read` | Có `PERM_ORDER_READ` |
| SC02 | Active token, scope `orders.write` | Có `PERM_ORDER_WRITE`, không tự có READ |
| SC03 | Active token, scope `orders.approve` | Có `PERM_ORDER_APPROVE` |
| SC04 | Scope chứa `unknown.scope` | Không tạo application authority cho scope lạ |
| SC05 | Scope claim null | Không có permission từ scope |
| SC06 | Scope claim kiểu không hỗ trợ | Không có permission từ scope |
| SC07 | Audience thiếu | Reject authentication cho Orders API |
| SC08 | Audience chỉ có Billing API | Reject authentication cho Orders API |
| SC09 | Token inactive | Authentication thất bại |
| SC10 | Introspection timeout | Không fail open |
| SC11 | `orders.read` gọi endpoint approve | 403 |
| SC12 | `orders.approve` gọi endpoint read | 403 nếu policy không cấp READ |
| SC13 | Authority đúng nhưng tenant không khớp | Domain access denied/not found theo API contract |
| SC14 | Client-credentials token vào user-only route | Reject theo principal policy |
| SC15 | Scope có ký tự gần giống | Không match |
| SC16 | Revoke token khi cache positive | Bị từ chối trong freshness SLO |
| SC17 | Thêm scope mapping chưa được review | Không tự xuất hiện trước khi deploy policy |
| SC18 | Role claim không được cấu hình | Không tạo `ROLE_*` authority |
| SC19 | Duplicate scope | Kết quả authority không bị nhân đôi |
| SC20 | Scope collection theo provider contract | Parse đúng các phần tử String hợp lệ |

### 11.3. Integration test cho endpoint

Với Spring Security Test, có thể tạo authentication opaque token giả có authority để kiểm tra filter chain:

```java
mvc.perform(get("/orders")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isOk());

mvc.perform(post("/orders")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isForbidden());
```

Đây là test authorization rule của endpoint; nó không kiểm tra introspector thật. Cần test riêng mapper và một integration test với introspection endpoint giả hoặc AS test realm để bao phủ toàn bộ đường đi.

## 12. Lab thực hành theo từng giai đoạn

Dùng AS test realm, synthetic user/client, dữ liệu đơn hàng giả và token thử nghiệm. Không dùng token production.

### Phase 0 — Chuẩn bị

1. Tạo Orders API với Spring Security Resource Server.
2. Cấu hình introspection URI và RS client authentication.
3. Đăng ký audience `orders-api`.
4. Tạo các scope `orders.read`, `orders.write`, `orders.approve`, `orders.refund`.
5. Cấp test token với các tổ hợp scope khác nhau.
6. Chuẩn bị tenant `tenant-17` và `tenant-29` cùng synthetic orders.

**Pass:** RS introspect được token active và đọc được scope/audience theo contract.

### Phase 1 — Dùng authority mặc định

1. Bật opaque token support.
2. Tạo endpoint chỉ cho `SCOPE_orders.read`.
3. Gọi endpoint bằng token có `orders.read`.
4. Gọi bằng token chỉ có `orders.write`.
5. Gọi bằng token inactive.

**Pass:** scope đúng được phép; scope thiếu hoặc token inactive bị từ chối.

### Phase 2 — Cài custom mapper

1. Tạo `ScopeMappingOpaqueTokenIntrospector`.
2. Khai báo allowlist scope-to-authority.
3. Giữ authority chuẩn từ delegate.
4. Thêm audience check cho `orders-api`.
5. Đăng ký bean custom trong application context.
6. Xác minh bean custom được Resource Server sử dụng.
7. Test scope dạng chuỗi, collection, null và scope lạ.

**Pass:** chỉ scope được allowlist mới tạo `PERM_*`; token sai audience không tạo authenticated principal cho Orders API.

### Phase 3 — Bảo vệ endpoint và service

1. Cấu hình HTTP route theo bảng quyền.
2. Bật method security.
3. Thêm `@PreAuthorize` cho thao tác approve/refund.
4. Thêm tenant predicate vào repository query.
5. Test user có quyền nhưng tenant không khớp.
6. Test token workload ở endpoint chỉ cho user delegation.

**Pass:** quyền API và quyền trên object được kiểm tra độc lập.

### Phase 4 — Negative testing

1. Gửi token thiếu scope.
2. Gửi token có scope gần giống nhưng khác chính tả.
3. Gửi token có audience khác.
4. Gửi token revoked/expired.
5. Mô phỏng introspection timeout.
6. Gửi scope lạ hoặc claim sai kiểu.
7. Thử thêm scope mapping ngoài allowlist.
8. Xác nhận mọi trường hợp đều deny theo policy.

**Pass:** không có đường nâng quyền từ claim thiếu, scope lạ hoặc dependency failure.

### Phase 5 — Quan sát và vận hành

1. Ghi event mapping outcome mà không ghi raw token.
2. Đo introspection latency và failure rate.
3. Theo dõi 401/403 tách biệt.
4. Theo dõi số request bị từ chối do audience/scope policy.
5. Kiểm tra cache TTL và revocation freshness.
6. Audit thay đổi mapping như thay đổi authorization policy.

**Pass:** có thể giải thích vì sao request được phép/từ chối bằng metadata an toàn và correlation ID.

## 13. Vận hành và observability

### 13.1. Log an toàn

Ví dụ event:

```text
event=authorization_decision
resource=orders-api
route=POST /orders/{id}/approve
client_id=orders-bff
decision=deny
reason=missing_authority
required_authority=PERM_ORDER_APPROVE
request_id=...
```

Không log raw opaque token, refresh token, Authorization header hoặc toàn bộ introspection response. Giới hạn subject/tenant identifiers theo data classification. Không dùng user ID, token fingerprint hoặc scope combinations làm metric label có cardinality cao.

### 13.2. Metrics cần theo dõi

- Introspection request count, latency và error rate.
- Token inactive count.
- Audience mismatch count.
- Scope/authority denial count theo route hoặc policy code.
- AS dependency timeout và circuit breaker state.
- Cache hit/miss và thời gian từ revoke tới deny.
- Tỷ lệ client dùng scope không còn được hỗ trợ.
- Mapping version đang chạy trên từng RS instance.

Metrics phải đủ tổng hợp để không làm lộ thông tin người dùng hoặc credential.

### 13.3. Thay đổi scope contract

Khi thêm hoặc bỏ scope:

1. Xác định resource server và client bị ảnh hưởng.
2. Cập nhật AS grant policy và consent nếu có.
3. Review scope-to-authority mapping như code security-sensitive.
4. Thêm positive và negative tests.
5. Triển khai RS tương thích trước khi phát hành token dùng scope mới.
6. Theo dõi phiên bản mapping và quyết định authorization.
7. Thu hồi hoặc để hết hạn token cũ theo migration policy.

Không thêm mapping chỉ để làm một request đang bị 403 trở thành thành công. Trước hết xác minh AS đã cấp đúng scope cho đúng client/resource.

## 14. Lỗi thiết kế thường gặp

- **Tự decode opaque token:** token không phải JWT contract; dùng introspection.
- **Tạo authority từ mọi scope:** scope chưa review có thể trở thành quyền ứng dụng ngoài dự kiến.
- **Nhầm scope với role:** `orders.admin` không tự động là `ROLE_ADMIN`.
- **Bỏ qua audience:** token của Billing API có thể bị dùng sai tại Orders API.
- **Dùng substring matching:** `orders.read.all` không phải `orders.read`.
- **Cho scope bao hàm lẫn nhau ngầm:** write không tự động bao gồm read/approve.
- **Chỉ bảo vệ controller:** service có thể bị gọi từ đường khác; thao tác nhạy cảm cần method/domain policy.
- **Bỏ tenant/object check:** scope không cấp quyền đọc mọi bản ghi.
- **Dựa vào request để truyền quyền:** client không được tự gửi authority hoặc scope được tin cậy.
- **Gộp lỗi AS với token inactive:** dependency outage cần được quan sát và xử lý riêng; không fail open.
- **Cache authority quá lâu:** policy và revocation có thể thay đổi; giữ freshness boundary rõ ràng.

## 15. Tiêu chí nghiệm thu

| Nhóm | Điều kiện đạt |
| --- | --- |
| Introspection | Token active được xác minh qua AS; token inactive bị từ chối |
| Audience | Chỉ token dành cho `orders-api` được dùng tại RS |
| Scope parser | Xử lý đúng scope string/collection theo provider contract |
| Allowlist | Scope lạ không tạo application authority |
| Mapping | Scope map đúng một-một theo bảng policy |
| Spring Security | Route yêu cầu authority tối thiểu |
| Method security | Thao tác nhạy cảm được bảo vệ tại service boundary |
| Domain authorization | Tenant và object ownership được kiểm tra |
| Failure handling | Introspection failure không fail open |
| Tests | Có unit, endpoint và integration tests |
| Observability | Có lý do deny an toàn, không log raw token |
| Change management | Mapping thay đổi có review, version và rollout plan |

## 16. Câu hỏi tự đánh giá

1. Vì sao opaque token phải được introspect thay vì decode?
2. Scope khác authority trong Spring Security ở điểm nào?
3. Vì sao `orders.write` không tự động bao gồm `orders.read`?
4. Vì sao scope lạ không nên tự sinh authority?
5. Authority `SCOPE_orders.read` khác `PERM_ORDER_READ` ra sao?
6. Vì sao không nên map scope `orders.admin` thành `ROLE_ADMIN`?
7. Audience bảo vệ ranh giới nào?
8. Nếu token có scope đúng nhưng tenant sai, lớp nào phải từ chối?
9. User-delegated token khác client-credentials token như thế nào?
10. Vì sao không đọc scope từ request header do client tự gửi?
11. Custom introspector nên giữ authority mặc định nào?
12. Khi AS timeout, vì sao RS không được cấp quyền dựa trên scope cache miss?
13. Test mapper khác test HTTP authorization ở điểm nào?
14. Khi thêm scope mới, cần phối hợp thay đổi AS và RS ra sao?
15. Làm thế nào audit quyết định deny mà không ghi token?

## 17. Kết luận

Ánh xạ scope thành authority là ranh giới giữa quyền AS cấp và policy mà ứng dụng thực thi. RS cần xác minh token bằng introspection, kiểm tra audience, sau đó chỉ chuyển các scope đã được allowlist thành authority có ý nghĩa trong ứng dụng. Spring Security có thể cung cấp authority dạng `SCOPE_*`; custom mapper giúp dùng tên quyền nghiệp vụ như `PERM_ORDER_READ` mà vẫn giữ nguồn gốc từ scope đã xác minh.

Authority chỉ quyết định một capability ở cấp API. Tenant, ownership, trạng thái nghiệp vụ và quyền trên từng object vẫn phải được kiểm tra tại domain layer. Khi scope thiếu, lạ, sai audience hoặc introspection không khả dụng, hệ thống phải giữ nguyên nguyên tắc deny-by-default.

Luồng kiểm chứng của dự án:

```text
Receive opaque Bearer token
  -> Introspect with Authorization Server
  -> Require active token and expected audience
  -> Read trusted scope metadata
  -> Map allowlisted scopes to application authorities
  -> Enforce endpoint and service policy
  -> Enforce tenant/object-level authorization
  -> Record a safe decision event
```

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax and authorization grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token use and security considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [Spring Security — OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and opaque token principal.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorities and authorization decisions.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and method-level policy.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): security test support.

