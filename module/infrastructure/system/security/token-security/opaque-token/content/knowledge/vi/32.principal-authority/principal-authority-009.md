# Principal trong method security với opaque access token và Spring Security

**Chương:** Principal và authority  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Một Resource Server (RS) dùng **opaque access token** có thể xác minh token bằng **OAuth 2.0 Token Introspection (RFC 7662)**, chuyển metadata thành `OAuth2AuthenticatedPrincipal` và gắn `Authentication` vào `SecurityContext`. Tuy nhiên, token `active:true`, có scope `orders:read` và được HTTP filter chấp nhận **chưa có nghĩa** người gọi được đọc mọi đơn hàng. Hệ thống vẫn phải kiểm **principal, audience, tenant, quyền thao tác và quyền trên tài nguyên cụ thể**.

**Method security** của Spring Security thực thi các kiểm tra đó ở **ranh giới phương thức Java**, thường tại service/domain layer, thông qua `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize` và các policy beans. Khác với chỉ bảo vệ URL trong `SecurityFilterChain`, method security có thể bảo vệ một thao tác nghiệp vụ được gọi từ nhiều Controller, message handlers hoặc entry points khác nhau — **với điều kiện lời gọi thực sự đi qua cơ chế interception của Spring Security**.

Bài học **“Principal trong method security”** giải thích cách đọc `Authentication` và principal từ `SecurityContext` trong biểu thức SpEL, sử dụng `sub`/`client_id`/`tenant_id` một cách đáng tin, ánh xạ scope sang authority, thiết kế **object-level authorization** chống BOLA/IDOR, và kiểm thử cả các tình huống **self-invocation, AS outage, caching, revocation, DPoP/mTLS, privacy**. Những ví dụ được đánh dấu rõ giữa **mã có thể áp dụng** và **mã minh họa chính sách**.

> **Phạm vi:** Spring Security **Servlet Resource Server 6.x/7.x**, Java 17+ và phương thức service được Spring quản lý. `@EnableMethodSecurity` là cơ chế hiện đại; cấu hình `@EnableGlobalMethodSecurity` thuộc thế hệ cũ. Chi tiết proxying, biểu thức, authorities/factors hoặc exception handling cần được kiểm với phiên bản đang triển khai. Reactive WebFlux có ngữ cảnh bảo mật và cơ chế interception/reactor context khác, không sao chép nguyên xử lý `ThreadLocal` trong bài.

## 1. Vì sao cần method security nếu HTTP route đã được bảo vệ?

Giả sử người dùng sở hữu đơn hàng `order-42` và có token:

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-a",
  "exp": 2000000600
}
```

HTTP rule:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

Rule này kiểm **khả năng đọc đơn hàng nói chung**. Nó **chưa biết** `order-99` thuộc `ord_sub_bob` hoặc một tenant khác. Nếu Controller gọi `orderRepository.findById(orderId)` rồi trả dữ liệu ngay, người dùng Alice có thể thử thay `42` bằng `99` và đọc tài nguyên không thuộc mình (**Broken Object Level Authorization – BOLA / IDOR**).

Method security cho phép đặt thêm điều kiện tại service:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "@orderAuthorization.canRead(authentication, #orderId)")
public OrderDto getOrder(@P("orderId") UUID orderId) {
    // Thực thi chỉ khi cả scope và chính sách sở hữu đều đạt.
    return orderRepository.getOrderDto(orderId);
}
```

Ví dụ trên giả định `orderAuthorization` là bean do ứng dụng định nghĩa và `@P` là annotation Spring Security giúp SpEL tìm tham số theo tên. Chúng ta sẽ triển khai cụ thể ở các mục sau.

### Không phải “URL security hoặc method security”

| Lớp | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| **Resource Server filter** | Credential có được xác thực từ AS đáng tin? | Opaque token có `active:true` qua introspection. |
| **HTTP authorization** | URL/method có yêu cầu authentication và scope nào? | GET `/orders/**` cần `SCOPE_orders:read`. |
| **Method security** | Tác vụ service được phép cho principal này? | `getOrder(orderId)` cần scope và ownership. |
| **Repository/domain policy** | Bản ghi nào thuộc đúng subject và tenant tại thời điểm thao tác? | Câu SQL giới hạn `tenant_id` và `owner_subject`. |

**Ưu tiên phòng thủ nhiều lớp**, không “cứ có `@PreAuthorize` là bỏ HTTP security”. Không lớp nào mặc định thay thế được mọi lớp còn lại.

## 2. Principal từ opaque introspection đi vào phương thức thế nào?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Method Security Interceptor
    participant S as OrderService
    participant DB as Order Repository
    C->>F: Authorization: Bearer A
    F->>I: Verify opaque token A
    I->>AS: POST /introspect + RS credential
    AS-->>I: active=true, sub, scope, aud, tenant, exp
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>F: Create Authentication and SecurityContext
    F->>A: Invoke proxied service method
    A->>A: Evaluate @PreAuthorize using Authentication
    A->>DB: Check record owner + tenant
    DB-->>A: Ownership/tenant match?
    alt Authorization passes
      A->>S: Invoke getOrder(orderId)
      S-->>C: Allowed order result
    else Authorization fails
      A-->>C: AccessDeniedException / denial
    end
```

Trong Servlet pipeline thông thường:

1. `BearerTokenAuthenticationFilter` lấy Bearer credential từ request.
2. `AuthenticationManager` chọn provider phù hợp, thường `OpaqueTokenAuthenticationProvider` khi dùng opaque-token mode.
3. `OpaqueTokenIntrospector` gọi AS và trả `OAuth2AuthenticatedPrincipal` sau khi token được xác minh.
4. Provider tạo `BearerTokenAuthentication`; filter thiết lập `SecurityContext` cho request.
5. Spring Method Security interceptor **đọc `Authentication` hiện tại** và đánh giá biểu thức trước khi cho phương thức chạy.
6. Phương thức được gọi sau kiểm tra (đối với `@PreAuthorize`) hoặc kết quả bị kiểm sau gọi (đối với `@PostAuthorize`).

**Method security không tự introspect raw token một lần nữa**. Nó thường dựa vào `Authentication` đã được thiết lập trên đường request. Vì thế **tính mới** của trạng thái token phụ thuộc cách xác thực/filter/cache được thiết kế; không thể giả định annotation trên method luôn kiểm AS ở ngay thời điểm nghiệp vụ chạy.

## 3. `Authentication`, `principal` và `authorities` trong SpEL

Các biểu thức trong `@PreAuthorize` sử dụng một **security evaluation context**. Những đối tượng quan trọng:

| Tên trong expression | Ý nghĩa | Dùng cho |
|---|---|---|
| **`authentication`** | `Authentication` hiện tại trong `SecurityContext`. | Kiểm principal, authorities, name, trạng thái đã xác thực. |
| **`principal`** | Principal của `Authentication` hiện tại. | Đọc subject hoặc attributes khi type tương ứng. |
| **`hasAuthority("...")`** | Kiểm một `GrantedAuthority` đúng tên. | Scope-to-authority và quyền ứng dụng. |
| **`hasAnyAuthority(...)`** | Kiểm một trong các authority. | Chính sách chấp nhận nhiều quyền. |
| **`hasRole("ADMIN")`** | Kiểm role theo prefix mặc định `ROLE_`, trừ khi ứng dụng cấu hình khác. | Role authorization đã mapping rõ nguồn tin cậy. |
| **`#orderId`, `#tenantId`** | Tham số phương thức được SpEL tham chiếu theo tên. | Gọi policy bean kiểm resource cụ thể. |
| **`returnObject`** | Kết quả sau gọi phương thức (một số biểu thức post-authorization). | `@PostAuthorize` kiểm giá trị trả. |

**Không đồng nhất `principal` với username.** Với opaque token, principal thường là `OAuth2AuthenticatedPrincipal`, có thể mang `sub` pseudonymous, `client_id` và các attributes do AS cung cấp.

### Biểu thức lấy thông tin

```java
// Kiểm scope đã được Spring ánh xạ:
@PreAuthorize("hasAuthority('SCOPE_orders:read')")

// Chỉ minh họa expression đọc subject; phải có contract đảm bảo kiểu:
@PreAuthorize("principal.attributes['sub'] == #expectedSubject")

// Giao toàn bộ kiểm thuộc tính + quyền cho một policy bean:
@PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
```

Ba annotation trên là **các ví dụ độc lập**, không đặt liên tiếp trên cùng một method để kỳ vọng cộng tất cả điều kiện. Khi logic phức tạp hoặc cần truy vấn DB, **policy bean** dễ test và ít lỗi hơn chuỗi SpEL dài.

## 4. Kích hoạt method security đúng cách

Spring Security 6+/7 sử dụng:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`@EnableMethodSecurity` bật khả năng áp dụng các method security annotations phù hợp, bao gồm `@PreAuthorize` và `@PostAuthorize` theo cấu hình mặc định. **Không mặc định nghĩ Spring Boot bật method security chỉ vì có OAuth2 Resource Server starter.** Hãy khai báo và kiểm test proxy.

### So với cấu hình thế hệ cũ

```java
// Cấu hình thế hệ cũ, không phải lời khuyên cho dự án mới:
// @EnableGlobalMethodSecurity(prePostEnabled = true)

// Cách hiện đại:
@EnableMethodSecurity
```

Method security thường sử dụng **Spring AOP / method interception** với các Spring beans. Điều này kéo theo yêu cầu về **proxy, method visibility, lời gọi xuyên bean và transaction boundaries** sẽ được phân tích kỹ ở mục 17.

### Những điều cần có ở ứng dụng

- Service là bean do Spring quản lý (`@Service`, `@Component` hoặc `@Bean`).
- Có security context chứa `Authentication` hợp lệ khi service được gọi.
- Annotation được đặt ở phương thức/class mà **interceptor thật sự nhìn thấy**.
- Lời gọi đi **qua Spring-managed proxy**, không bypass bằng `new` hoặc `this.method()`.
- Các dependencies Spring Security và test setup phù hợp với Spring Boot BOM.

## 5. Cấu hình Resource Server trước khi dùng principal

Method security sử dụng authentication hiện tại, vì vậy phải cấu hình **opaque token authentication** đúng ở tầng HTTP.

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Ba cấu hình trên phục vụ **RS → AS introspection**. `client-id`/`client-secret` là credential của RS được AS cho phép kiểm token, **không phải** Bearer token của người gọi API.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpResourceSecurity {

    @Bean
    SecurityFilterChain resourceApi(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

Đây là **Servlet HTTP-layer configuration**. Method security sẽ bảo vệ **service method**, nhưng không thay trách nhiệm phân quyền URL, HTTP methods và các chính sách CSRF phù hợp. Nếu ứng dụng có cookie/session tự động gửi, **không sao chép `csrf.disable()` một cách mù quáng**.

### Chưa có `@EnableMethodSecurity` thì sao?

`@PreAuthorize` đặt trên service **không nhất thiết được thực thi** nếu cơ chế method security chưa bật hoặc lời gọi không đi qua interception. Luôn có integration test xác nhận **method thật sự bị từ chối khi thiếu quyền**.

## 6. Scope và authority: kiểm cái nào ở method?

Introspection theo RFC 7662 có thể trả:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "ord_sub_alice",
  "aud": ["api://orders"]
}
```

Trong Spring Security opaque-token pipeline, scope thường được ánh xạ thành `GrantedAuthority` có prefix `SCOPE_`:

```text
scope = "orders:read orders:write"

authorities:
  SCOPE_orders:read
  SCOPE_orders:write
```

Sử dụng kiểm tra exact:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(UUID id) {
    return repository.load(id);
}

@PreAuthorize("hasAuthority('SCOPE_orders:write')")
public void updateOrder(UUID id, UpdateOrderCommand command) {
    // ...
}
```

**Không dùng `hasRole("orders:read")` khi authority thực là `SCOPE_orders:read`**. `hasRole` thường xử lý prefix `ROLE_`, thích hợp khi ứng dụng đã mapping roles đúng chính sách. `hasAuthority` kiểm chính xác tên authority.

### Hai cảnh báo

1. `orders:read` là quyền thao tác tổng quát, **không chứng minh** quyền sở hữu `order-99`.
2. Spring Security có thể bổ sung **authentication factor authorities** ở các phiên bản/đường xác thực mới; không viết test giả định `getAuthorities().size()` luôn bằng số scope.

## 7. `sub`, `client_id`, `username` và `getName()` khác nhau

AS có thể trả:

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "username": "linh.nguyen",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| Thuộc tính | Định danh | Rủi ro nếu dùng sai |
|---|---|---|
| **`sub`** | Subject theo AS. Có thể là pseudonym theo audience/tenant. | Nhầm subject giữa các issuers/tenants hoặc coi mọi subject là người dùng. |
| **`username`** | Tên đăng nhập/hiển thị; có thể đổi hoặc tái sử dụng. | Dùng làm khóa ownership, tạo lỗi khi đổi tên; lộ PII. |
| **`client_id`** | OAuth Client được cấp token. | Coi Client là user, phân quyền nhầm grant máy–máy. |
| **`authentication.getName()`** | Tên do authentication/principal implementation quyết định. | Giả định nó luôn bằng `sub` hoặc email trong mọi custom converter. |

### Đừng xác minh quyền bằng username từ URL

```http
GET /orders?username=linh.nguyen HTTP/1.1
Authorization: Bearer opa_TOKEN_B
```

Nếu code dùng `@PreAuthorize("#username == authentication.name")`, bảo mật sẽ phụ thuộc **cách tạo name**, có thể không tương đương user ID. Tốt hơn: không nhận username như căn cứ cấp quyền; dùng `sub`/tenant đáng tin và xác minh quyền đối tượng trong DB.

### Client Credentials Grant

Với token cấp bằng `client_credentials`, có thể **không có user `sub`**. Authorization theo user subject không được tự tạo một người dùng giả hoặc fallback sang username lấy từ request. Hệ thống cần **service principal policy** riêng (dựa trên `client_id`, audience, scope và service permissions).

## 8. `@AuthenticationPrincipal` tại Controller không phải phép màu cho service

`@AuthenticationPrincipal` thường được dùng bởi **Spring MVC argument resolver** để inject principal vào **Controller handler method**:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/me")
    public String me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object sub = principal.getAttribute("sub");
        return sub instanceof String s ? s : "subject-not-provided";
    }
}
```

**Không giả định annotation này tự inject tham số khi bạn gọi một service method Java thông thường**:

```java
// KHÔNG đúng nếu trông chờ lời gọi service() tự inject principal:
public OrderDto serviceMethod(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    // Java caller vẫn phải cung cấp tham số.
    return null;
}
```

Tại service, method security **đọc authentication từ SecurityContext để đánh giá biểu thức**. Nếu business code cần principal, có thể dùng một collaborator nhận `Authentication` từ context qua API chuyên biệt hoặc truyền một **ActorContext được tạo trong trusted layer**.

### Cách phù hợp

- **Controller:** `@AuthenticationPrincipal` khi cần trình bày thuộc tính cho response đã được phép.
- **Service authorization:** `@PreAuthorize("@policy.canRead(authentication, #orderId)")`.
- **Domain logic:** actor/policy context có nguồn từ `Authentication` đáng tin, không trực tiếp từ query/header do Client khai.

Không trả toàn bộ `principal.getAttributes()` làm JSON chỉ vì Controller có thể inject được.

## 9. Method security expression với tham số: `#orderId`

Trong SpEL, `#orderId` tham chiếu **tham số phương thức**. Nhưng tên tham số cần được framework khám phá ổn định từ bytecode hoặc annotation. Khi build không có metadata `-parameters`, method security có thể không biết tên tham số.

**Cách rõ ràng:** chú thích tên bằng `@P`:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;

public interface SecuredOrderQueries {

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    OrderDto getOrder(@P("orderId") UUID orderId);
}
```

Ví dụ interface chỉ minh họa tên tham số. Trong implementation, nên đặt annotation tại vị trí phù hợp với proxy mode/interface/implementation của dự án và kiểm integration test.

### Dùng cấu hình compiler `-parameters`

Ở Java build, giữ metadata tên tham số cũng giúp SpEL phát hiện:

```gradle
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += "-parameters"
}
```

**Không phụ thuộc vào tên `arg0`/`arg1` trong nhiều build**. Với method security quan trọng, `@P` hoặc test khám phá tham số là cách tránh lỗi policy âm thầm không hoạt động đúng.

### Dữ liệu tham số không đáng tin theo mặc định

`#orderId` đến từ Controller/Client input, chỉ là **ID đối tượng người dùng muốn thao tác**, không phải bằng chứng được phép. Chính sách phải so ID đó với bản ghi **đã được truy xuất có giới hạn subject/tenant**.

## 10. Thiết kế policy bean cho object-level authorization

Giữ SpEL ngắn, còn logic kiểm tra đặt trong bean **có thể test độc lập**. Ví dụ một policy xác nhận **principal, audience, tenant và owner**:

```java
import java.util.Collection;
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("orderAuthorization")
public final class OrderAuthorization {

    private static final String EXPECTED_AUDIENCE = "api://orders";
    private final OrderRepository orders;

    public OrderAuthorization(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, UUID orderId) {
        if (auth == null || !auth.isAuthenticated() || orderId == null) {
            return false;
        }
        if (!(auth.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object subValue = p.getAttribute("sub");
        Object tenantValue = p.getAttribute("tenant_id");
        Object audienceValue = p.getAttribute("aud");

        if (!(subValue instanceof String subject) || subject.isBlank()) {
            return false;
        }
        if (!(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
            return false;
        }

        boolean correctAudience =
                EXPECTED_AUDIENCE.equals(audienceValue)
                || (audienceValue instanceof Collection<?> audiences
                        && audiences.contains(EXPECTED_AUDIENCE));
        if (!correctAudience) {
            return false;
        }

        // Repository method trả true chỉ khi tất cả điều kiện cùng đúng.
        return orders.existsByIdAndTenantIdAndOwnerSubject(
                orderId, tenantId, subject);
    }
}
```

**Giả định của mã:** `OrderRepository` là repository ứng dụng với method `existsByIdAndTenantIdAndOwnerSubject(UUID, String, String)`; AS đã cấp `sub`, `aud` và extension `tenant_id` theo hợp đồng tin cậy. Nếu ứng dụng chỉ dùng user tokens, principal type guard trên phù hợp; nếu API còn nhận service principals, cần policy **tách riêng cho service identity**. Trường audience được cấu hình **nội bộ**, không lấy từ Client request.

### Vì sao trả `false` khi metadata thiếu?

- Không gán subject/tenant mặc định nếu AS thiếu field cần thiết.
- Không dùng `username` trong URL làm fallback cho `sub`.
- Không chấp nhận tenant từ `X-Tenant-Id` bên ngoài nếu chưa xác minh.
- Không đọc dữ liệu rồi “lọc bằng username” sau khi đã có side effect.

**Quy tắc:** thiếu dữ liệu authorization bắt buộc → **không cấp quyền**. Lỗi hạ tầng cần được quan sát rõ ràng; không đổi sang `true` để “giữ hệ thống chạy”.

## 11. Kết hợp scope với policy bean trong `@PreAuthorize`

### Service có phương thức đọc

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAuthorization.canRead(authentication, #orderId)")
    public OrderDto getOrder(@P("orderId") UUID orderId) {
        // Chỉ gọi khi scope + subject + tenant + owner đều hợp lệ.
        return orders.getOrderDto(orderId);
    }
}
```

**Điều kiện triển khai:** `OrderRepository#getOrderDto` và `OrderDto` thuộc domain model của dự án. Policy bean được Spring inject, `@EnableMethodSecurity` bật, và lời gọi `getOrder` đi qua **Spring proxy**.

### Controller gọi service qua bean

```java
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderQueryService orders;

    public OrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{orderId}")
    public OrderDto read(@PathVariable UUID orderId) {
        return orders.getOrder(orderId);
    }
}
```

Khi HTTP route được bảo vệ và Controller gọi `orders.getOrder(...)` trên Spring bean, Method Security interceptor có cơ hội đánh giá annotation. **Không tạo `new OrderQueryService(...)` bên trong Controller** vì điều đó có thể bypass Spring proxy và dependency lifecycle.

### Không kiểm scope bằng substring

```text
SAI: rawScope.contains("read")
ĐÚNG: hasAuthority("SCOPE_orders:read")
```

Scope có thể có tên gần giống, ví dụ `orders:read-own` so với `orders:read-all`. **Exact authority matching** tránh cấp quyền sai do substring.

## 12. Chính sách ghi dữ liệu và rủi ro TOCTOU

Với thao tác đọc, kiểm `existsBy...` trong policy rồi `getOrderDto` có thể phát sinh **khoảng trống thời gian** giữa lúc kiểm ownership và lúc dữ liệu được truy xuất; quyền có thể đổi trong khoảng này. Với thao tác **ghi/hoàn tiền/hủy đơn hàng**, rủi ro TOCTOU càng quan trọng.

### Pattern không nên dùng cho write

```text
1. @PreAuthorize hỏi DB: user còn là owner?
2. Một giao dịch khác chuyển ownership/order state.
3. Service cập nhật bằng UPDATE orders SET ... WHERE id = :id
4. Update vẫn thành công dù owner đã đổi.
```

### Pattern an toàn hơn: atomic authorization predicate

```sql
-- SQL minh họa; các tên cột chỉ là ví dụ.
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject
  AND status = 'PENDING';
```

Kiểm **số hàng bị cập nhật**: nếu `0`, không được khẳng định thao tác thành công. Các giá trị `verified_subject`/`verified_tenant` phải đến từ principal/authorization contract đáng tin, **không phải** request body do Client gửi. Luật scope `SCOPE_orders:write` vẫn nên ở `@PreAuthorize`.

### Transaction và consistency

- Dùng transaction/isolation phù hợp với nghiệp vụ; đừng giả định tất cả các interceptor chạy cùng thứ tự trên mọi version.
- Đảm bảo query đọc dữ liệu cũng **lọc tenant và owner**, hoặc thực hiện một policy read trong snapshot phù hợp.
- Với hành động nhạy cảm, kiểm quyền tại thời điểm **thực hiện side effect**, không chỉ thời điểm render nút ở UI.
- Nếu có message/event phát ra, chỉ gửi **sau khi** thay đổi hợp lệ được commit theo thiết kế transactional outbox/transaction boundary.

**Method security là ranh giới chính sách, không tự tạo tính nguyên tử của database.**

## 13. Audience và issuer phải được kiểm trước object authorization

Một token có `active:true` từ AS nhưng dành cho `payments-api` **không được dùng** ở `orders-api`.

```json
{
  "active": true,
  "sub": "pay_sub_alice",
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

Lý tưởng, RS từ chối token sai audience ở tầng **introspector/validator** trước khi method security chạy. Policy bean ở mục 10 cũng kiểm audience như **defense in depth**, nhưng không nên để việc xác thực audience phụ thuộc vào từng service method có nhớ thêm điều kiện hay không.

### Decorator introspector kiểm audience

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);
        Object aud = p.getAttribute("aud");

        boolean valid = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                        && values.contains(expectedAudience));
        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Token audience does not match Resource Server");
        }
        return p;
    }
}
```

Đây là **implementation minh họa cho một RS có audience cố định**. Trong gateway phục vụ nhiều backend, expected audience phải đến từ **route đích đã xác thực**, không từ header/query tự khai. Ngoài audience, cần cố định **issuer/AS, tenant boundary, token type, expiration và sender-binding policy** theo hợp đồng.

### Không suy issuer từ chuỗi opaque

Opaque token không bảo đảm chứa field `iss` có thể tin. Hãy cấu hình **AS/introspection endpoint theo trust domain** và không cho Client cung cấp URL endpoint tùy ý; sai cấu hình có thể dẫn tới **SSRF hoặc làm lộ raw token**.

## 14. Kiểu principal: không assume luôn là user

Method security có thể nhận nhiều loại `Authentication` nếu ứng dụng hỗ trợ nhiều cơ chế:

| Cơ chế | Principal thường gặp | Lưu ý với policy |
|---|---|---|
| Opaque Resource Server | `OAuth2AuthenticatedPrincipal` trong `BearerTokenAuthentication`. | Claims/authorities từ introspection. |
| JWT Resource Server | `Jwt`/principal trong `JwtAuthenticationToken`. | Claims do `JwtDecoder` xác minh. |
| Username/password/session | `UserDetails` hoặc principal custom. | Không mặc định có `sub`/`aud`. |
| Client Credentials Grant | Service/Client principal theo AS contract. | Không nhất thiết có user subject. |
| Anonymous | Anonymous principal/`AnonymousAuthenticationToken`. | Không được coi là user token hợp lệ cho dữ liệu riêng tư. |

**Đừng viết `(OAuth2AuthenticatedPrincipal) authentication.getPrincipal()` rồi tin mọi route luôn dùng opaque token**, nếu cùng API còn cho phép session hoặc JWT. Code policy nên **type-check/fail-closed** hoặc định nghĩa một adapter chuyển từ từng authentication mechanism sang ActorContext đáng tin.

### Custom principal/converter

Nếu ứng dụng đã dùng `OpaqueTokenAuthenticationConverter` để tạo một loại `Authentication` riêng, biểu thức `principal.attributes['sub']` có thể không còn đúng. Trước khi đổi converter, test mọi `@PreAuthorize` liên quan và đảm bảo policy bean nhận actor đúng schema.

### Không đưa Client ID vào user permission

`client_id=orders-web` xác định OAuth Client, **không chứng minh** người dùng là Alice. Muốn user-bound ownership, cần `sub` hoặc một identity mapping do AS/identity service được ủy quyền. Muốn service-to-service access, dùng policy riêng cho service principal.

## 15. `@PostAuthorize`: kiểm kết quả sau khi method chạy

`@PostAuthorize` dùng được khi quyết định quyền **phụ thuộc vào kết quả trả về**. Ví dụ khái niệm:

```java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final OrderRepository repository;

    public OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    @PostAuthorize(
        "returnObject != null and " +
        "returnObject.ownerSubject == principal.attributes['sub']")
    public OrderView loadOrder(UUID orderId) {
        return repository.loadOrderView(orderId);
    }
}
```

**Giả định:** `OrderView` có JavaBean property `ownerSubject`/getter phù hợp và `principal` là `OAuth2AuthenticatedPrincipal` có `sub` đúng contract. Ví dụ cố ý đơn giản, **chưa kiểm tenant/audience/scope**; không phải mẫu bảo vệ production hoàn chỉnh.

### Khi nào không nên dùng?

- **Không dùng riêng `@PostAuthorize` cho thao tác ghi, gửi email, thanh toán hoặc phát event**: side effect có thể đã xảy ra trước khi annotation từ chối.
- Với dữ liệu nhạy cảm, method đã load bản ghi không thuộc quyền trước khi check; cần hạn chế khả năng leak qua logs, external calls hoặc cache.
- Với DB query lớn, post-authorization không thay thế **query scoped theo subject/tenant**.
- Không mặc định `returnObject` có trường `ownerSubject`, phải kiểm kiểu/contract.

**Ưu tiên kiểm trước khi truy xuất hoặc thay đổi dữ liệu** qua `@PreAuthorize` + repository predicate; dùng `@PostAuthorize` như một lớp chính sách bổ sung ở các trường hợp phù hợp.

## 16. `@PostFilter` và `@PreFilter`: không thay query an toàn

Spring Security có thể lọc collection dựa trên biểu thức:

```java
import java.util.List;
import org.springframework.security.access.prepost.PostFilter;

@PostFilter(
    "filterObject.ownerSubject == principal.attributes['sub']")
public List<OrderView> loadCandidateOrders() {
    return repository.loadCandidateOrders();
}
```

**Ý nghĩa:** kết quả đã tạo được lọc theo điều kiện SpEL trước khi trả caller. Nhưng:

- Repository vẫn có thể đã **đọc toàn bộ dữ liệu** của nhiều người dùng; tốn tài nguyên và tăng rủi ro log/cache side effect.
- Pagination, total count, sorting hoặc stream handling có thể sai/nghiêng khi lọc sau truy vấn.
- `@PostFilter` không bù cho lỗi đọc dữ liệu nhạy cảm bằng query không giới hạn.
- Nếu trả object mutable, phải kiểm nguy cơ side effects trong lúc xử lý collection.

`@PreFilter` lọc input collection **trước khi method chạy**, nhưng cũng không nên dùng để “âm thầm bỏ” các object người dùng không được quyền sửa rồi báo thành công chung. Với lệnh batch quan trọng, thường nên **từ chối toàn bộ request khi một phần không được phép** theo hợp đồng nghiệp vụ.

**Mẫu tốt hơn cho danh sách riêng tư:** Query repository đã lọc `tenant_id` và `owner_subject` từ principal đáng tin, cộng method security kiểm scope.

## 17. AOP proxy và self-invocation: lỗi dễ khiến annotation không chạy

Phần lớn Spring Method Security dựa trên **method interception qua Spring AOP proxy**. Nếu một method trong cùng bean gọi một method khác bằng `this.`, lời gọi nội bộ có thể **không đi qua proxy**, khiến `@PreAuthorize` ở method đích **không được thực thi**.

### Ví dụ nguy hiểm

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class BadOrderService {

    public void controllerCallsThis() {
        // Self-invocation: có thể bypass interception của @PreAuthorize.
        this.restrictedOperation();
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void restrictedOperation() {
        // Side effect nhạy cảm.
    }
}
```

Nếu Controller gọi `controllerCallsThis()`, annotation trên `restrictedOperation()` **không phải bằng chứng chắc chắn** policy được áp dụng. Vấn đề tương tự xuất hiện khi:

- Dùng `new Service()` thay Spring-managed bean.
- Dùng method `private` hoặc `final` không thể được interception theo proxy strategy.
- Gọi method nằm ngoài phạm vi proxy đã tạo.
- Đưa annotation ở interface/implementation không được interceptor nhìn thấy theo cấu hình và chưa test.

### Cách tổ chức đúng hơn

```java
@Service
public class SecuredOrderWriter {
    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void restrictedOperation() {
        // ...
    }
}

@Service
public class OrderWorkflow {
    private final SecuredOrderWriter writer;

    public OrderWorkflow(SecuredOrderWriter writer) {
        this.writer = writer;
    }

    public void perform() {
        writer.restrictedOperation(); // Call sang Spring bean/proxy.
    }
}
```

**Chú ý:** tách bean không tự loại bỏ mọi lỗi. Các beans phải được Spring quản lý, proxy được tạo, method/class cho phép interception và security context có authentication đúng. Hãy kiểm **thực tế method bị từ chối** trong test, không chỉ kiểm annotation tồn tại trong source.

### Có nên dùng AspectJ thay proxy?

Một số cấu hình method security có thể dùng hình thức weaving/interception khác để xử lý self-invocation, nhưng cấu hình, build và debugging phức tạp hơn. Đối với phần lớn ứng dụng, **tổ chức boundaries qua Spring beans và test proxy** là lựa chọn dễ duy trì; không tự chuyển cơ chế chỉ để sửa một lời gọi nội bộ mà chưa đánh giá tác động.

## 18. Method security, transactions và đổi quyền trong khi thực thi

`@Transactional` và `@PreAuthorize` đều dựa trên cơ chế interception. **Thứ tự advice** có thể ảnh hưởng thời điểm policy query vào DB và thời điểm transaction bắt đầu. Không mặc định rằng mọi rule đều chạy trong cùng transaction nếu chưa kiểm cấu hình.

### Nguy cơ nghiệp vụ

```text
T0: principal đã xác thực, scope=orders:write
T1: @PreAuthorize kiểm owner của order-42 -> true
T2: quyền owner bị thay đổi bởi transaction khác
T3: method update order-42 bằng ID trần
T4: side effect xảy ra dưới quyền đã thay đổi
```

Các cách giảm rủi ro:

- **Atomic SQL predicate** cho thao tác write, kiểm tenant/owner/status trên cùng update.
- Dùng transaction và isolation phù hợp, kết hợp optimistic locking/version column khi cần.
- Đối với nghiệp vụ cực nhạy cảm, cân nhắc **revalidation at use time** theo policy và khả năng truy cập AS/authorization service.
- Nếu chính sách quyền thay đổi tức thì là yêu cầu bắt buộc, đo và xử lý **stale principal/introspection cache**.
- Không gửi side effect ra hệ thống ngoài trước khi chắc chắn authorization và transaction state.

**Spring Method Security không tự bảo đảm serializability hay quyền bất biến từ đầu đến cuối request.**

## 19. Xử lý 401, 403 và kết quả method security

| Tình huống | Lớp phát hiện | Kết quả thường gặp |
|---|---|---|
| Không có Bearer token ở protected HTTP route. | Filter/HTTP security. | **401** với Bearer challenge theo cấu hình. |
| Token expired/revoked/`active:false`. | Opaque introspector/provider. | **401** `invalid_token` thường gặp. |
| Token hợp lệ nhưng thiếu `SCOPE_orders:read`. | HTTP rule hoặc `@PreAuthorize`. | **403** với authenticated caller. |
| Token đúng scope nhưng không sở hữu `order-42`. | Policy bean/method security. | **403** hoặc domain-specific 404 theo policy chống enumeration. |
| Không tìm thấy principal type/`sub`/tenant bắt buộc. | Policy bean. | **Không cấp quyền**; mã lỗi cần map thích hợp. |
| AS introspection timeout/500. | Dependency trong authentication phase. | **Fail closed**, có thể custom 503; không giả định default. |
| Service method bị gọi ngoài HTTP, không có SecurityContext. | Method security. | Exception/denial theo cơ chế hiện có, **không tự là HTTP response**. |

Thông thường, Spring Security ném `AccessDeniedException` khi một phương thức bị từ chối. Trong web request, exception translation/handler ánh xạ ra HTTP response. Trong **scheduled jobs, message consumers hoặc test gọi service trực tiếp**, có thể thấy exception Java thay vì HTTP 403.

### Lỗi không phải xác thực

Một repository bị down không nên bị bắt rồi trả `true` trong `canRead(...)`. Policy có thể ném lỗi dependency; kết quả quan trọng là **không chạy protected action**. Nếu API cần phân biệt outage với thiếu quyền, cấu hình exception handling an toàn và giám sát đúng.

### Không để thông báo lỗi tiết lộ danh tính

```text
KHÔNG NÊN:
  "Alice không được xem đơn hàng 42 của Bob."

NÊN:
  "Bạn không có quyền truy cập tài nguyên này."
```

Audit có phân quyền có thể ghi actor reference, route, quyết định và request ID — không copy raw token, username/email hoặc toàn bộ principal attributes vào log thông thường.

## 20. SecurityContext qua thread/async và scheduled tasks

Trong Servlet applications, `SecurityContextHolder` thường dùng chiến lược gắn context với **thread hiện tại**. Nếu code chuyển sang executor, `@Async`, event consumer hoặc scheduled job, **không mặc định context request tự có mặt trong thread mới**.

### Ví dụ rủi ro

```java
// Minh họa anti-pattern, không copy cho nghiệp vụ nhạy cảm:
@Async
public void processLater(UUID orderId) {
    // Authentication hiện tại có thể null/khác thread gọi.
    // Không được mặc định quyền user đã được truyền.
    orderWriter.restrictedOperation();
}
```

Những cách thiết kế:

1. Với task cần quyền user hiện tại, dùng cơ chế **ủy quyền/propagate security context được Spring hỗ trợ** như `DelegatingSecurityContextExecutor` hoặc các wrapper tương ứng, và hiểu vòng đời/tính mới của token.
2. Với background service task, dùng **service principal có quyền tối thiểu**, không giả mạo một end-user.
3. Tránh truyền một `Authentication` chứa **raw bearer credential** vào hàng đợi dài hạn; token có thể hết hạn/revoke trước lúc chạy.
4. Với thao tác bất đồng bộ có side effect, kiểm lại quyền theo **authorization snapshot/intent được chấp thuận** hoặc cơ chế revalidation phù hợp hợp đồng.
5. **Không đặt `MODE_INHERITABLETHREADLOCAL` như một “fix” toàn cục** mà không đánh giá thread pools, context leakage và nhiều requests chạy song song.

Trong **reactive applications**, ngữ cảnh bảo mật thường liên quan đến Reactor context, không tự suy từ ThreadLocal của Servlet. Chọn đúng APIs của stack thực tế.

## 21. Privacy: đừng biến SpEL/Policy thành điểm phát tán PII

Opaque access token giúp hạn chế claims đọc trực tiếp từ token string, nhưng introspection response và `OAuth2AuthenticatedPrincipal` vẫn có thể chứa:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

Nếu một custom method security handler log `authentication.principal.attributes` khi deny, PII có thể bị ghi ở mọi lần truy cập thất bại.

### Chính sách giảm dữ liệu

- AS chỉ trả **những metadata RS cần** để kiểm quyền; có thể dùng pseudonymous `sub` thay username/email.
- Không đặt nguyên `Authentication`, bearer token hoặc `principal.attributes` vào exception/error response.
- Không dùng `SHA256(username)` làm public correlation ID: username entropy thấp, có thể bị dictionary attack.
- Dùng `request_id` ngẫu nhiên để liên kết log; audit theo user cần **định danh nội bộ có phân quyền và retention**.
- Một subject alias theo audience giảm một kênh liên kết, **không có nghĩa ẩn danh tuyệt đối**.
- Nếu cần hiển thị hồ sơ, dùng Profile API có authorization riêng thay vì lạm dụng introspection/Principal.

### Tenant và subject có thể là dữ liệu nhạy cảm

Ngay cả `sub="ord_sub_7x9q"` cũng có thể cho phép **liên kết các request của cùng một chủ thể** trong `orders-api`. Không trả alias ở response hoặc log nếu không có mục đích, và không tái sử dụng global subject giữa các RS độc lập khi không cần.

## 22. Caching introspection ảnh hưởng method security thế nào?

Method security kiểm một `Authentication` đã tạo từ metadata được xác minh trước đó. Nếu RS cache `active:true`, token đã bị thu hồi tại AS có thể còn được chấp nhận trong cửa sổ cache.

```text
T0: AS phát opaque token A, exp=T0+600
T1: RS introspect A -> active=true, scope=orders:read
T2: RS cache metadata trong positive TTL
T3: AS revoke A vì user logout/incident
T4: RS cache hit -> Authentication vẫn có SCOPE_orders:read
T5: @PreAuthorize cho kiểm tiếp theo scope + owner
T6: Cache invalidated/expires -> introspect lại -> active=false
```

**`@PreAuthorize` không tự phát hiện token đã revoke** nếu filter dùng cache stale `Authentication` theo policy. Một lần check ownership đúng không chứng minh token vẫn active.

### Giới hạn TTL an toàn

```text
remaining_token_lifetime = max(0, exp - now)
positive_cache_ttl = min(
    local_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

Các giới hạn TTL là **hợp đồng triển khai**, không phải field bắt buộc của RFC 7662. Nếu `exp` thiếu và không có hợp đồng TTL thay thế, cân nhắc không cache. Không dùng raw token làm log/metrics label; cache key phải phân biệt issuer/tenant/audience và quyền của introspection caller.

### Khi AS outage

Chỉ tiếp tục với **metadata đã được xác minh và còn trong thời hạn cache được phép**; nếu không có bằng chứng hợp lệ, **fail closed**. Tuyệt đối không tạo `Authentication` mới hoặc thêm `SCOPE_*` từ HTTP request khi introspection thất bại.

## 23. DPoP/mTLS-bound token và method-level access

Opaque token có thể là **bearer token thuần** hoặc **sender-constrained token**. AS có thể trả metadata như:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

**Method security không tự biến `cnf.jkt` thành proof-of-possession**. Với **DPoP (RFC 9449)**, RS phải kiểm signed DPoP proof, `htm`, `htu`, `iat`, `ath`, `jti`/nonce và key thumbprint phù hợp; với **mTLS-bound tokens (RFC 8705)**, RS phải đối chiếu chứng chỉ TLS Client đã xác thực với binding.

### Ranh giới kiểm

| Việc cần kiểm | Nơi phù hợp |
|---|---|
| Token active/issuer/exp/revocation | Introspection/Resource Server authentication. |
| DPoP proof/certificate binding cho HTTP request | RS/gateway request authentication middleware. |
| Scope và quyền tác vụ service | HTTP authorization + method security. |
| Subject/tenant/ownership hiện tại | Policy bean/domain/repository. |

Nếu route yêu cầu token sender-bound, **không cho token raw Bearer đi qua vì `@PreAuthorize` đã thấy scope đúng**. Proof check phải hoàn thành trước khi method được phép thực thi.

## 24. Test method security đúng cách: phải gọi qua Spring bean

**Unit test `OrderAuthorization.canRead`** có thể tạo principal giả và repository stub. Tuy nhiên, **để test `@PreAuthorize` thực sự hoạt động**, phải gọi một **Spring-managed proxied service bean**, không gọi `new OrderQueryService(...)` thuần.

### Unit test policy bean độc lập

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

class OrderAuthorizationUnitTest {

    @Test
    void onlyOwnerInCorrectTenantAndAudienceMayRead() {
        var repo = mock(OrderRepository.class);
        var policy = new OrderAuthorization(repo);
        UUID id = UUID.randomUUID();

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_alice",
                Map.of(
                    "sub", "ord_sub_alice",
                    "tenant_id", "tenant-a",
                    "aud", List.of("api://orders")),
                List.of());
        var auth = new TestingAuthenticationToken(
                principal, "test-only", "SCOPE_orders:read");
        auth.setAuthenticated(true);

        when(repo.existsByIdAndTenantIdAndOwnerSubject(
                id, "tenant-a", "ord_sub_alice")).thenReturn(true);

        assertTrue(policy.canRead(auth, id));
        assertFalse(policy.canRead(auth, UUID.randomUUID()));
    }

    @Test
    void refusesIncorrectAudience() {
        var repo = mock(OrderRepository.class);
        var policy = new OrderAuthorization(repo);
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_alice",
                Map.of(
                    "sub", "ord_sub_alice",
                    "tenant_id", "tenant-a",
                    "aud", List.of("api://payments")),
                List.of());
        var auth = new TestingAuthenticationToken(principal, "test-only");
        auth.setAuthenticated(true);

        assertFalse(policy.canRead(auth, UUID.randomUUID()));
        verifyNoInteractions(repo);
    }
}
```

Ví dụ dùng JUnit 5 + Mockito và các **domain interfaces `OrderRepository`** ở mục 10. `TestingAuthenticationToken` là **fixture đã đánh dấu authenticated**, không chứng minh AS introspection thật; không dùng nó để thay production authentication. Với các tests, cũng thêm trường hợp thiếu `sub`/`tenant_id`, principal sai type và repository trả false.

### Test không chỉ kiểm `canRead` trả true

Policy có thể đúng nhưng `@PreAuthorize` không chạy vì self-invocation/bean not proxied. Để chứng minh interception cần một **integration test Spring context** gọi service bean với authentication có authorities khác nhau và quan sát **`AccessDeniedException`/không side effect**.

## 25. `@WithMockUser` và `opaqueToken()` khác nhau

Spring Security Test cung cấp nhiều helper. Chọn đúng:

| Test helper | Tạo gì? | Dùng khi |
|---|---|---|
| **`@WithMockUser`** | Mock user authentication với username/authorities. | Kiểm rule đơn giản như `hasAuthority(...)`; **không tự có OAuth2 principal attributes**. |
| **`opaqueToken()` trong MockMvc** | Mock opaque-token authentication/principal cho Servlet request. | Kiểm @PreAuthorize và business policy dùng `sub`/`aud`/`tenant_id`. |
| **Mock HTTP AS / WireMock** | Một endpoint introspection thực sự được HTTP client gọi. | Kiểm HTTP POST, credential RS, parsing `active`, timeout, errors, token revoked. |
| **Integration test gọi service Spring bean** | Kích hoạt method security interception. | Chứng minh proxy và method annotation từ chối/cho phép thật. |

### `@WithMockUser` có hạn chế gì?

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void methodWithOnlyScopeRuleCanPass() {
    // Có authority SCOPE_orders:read.
    // Nhưng principal mặc định thường là Spring Security UserDetails,
    // KHÔNG phải OAuth2AuthenticatedPrincipal có sub/aud/tenant.
}
```

Vì `OrderAuthorization` yêu cầu `OAuth2AuthenticatedPrincipal`, dùng `@WithMockUser` để test policy này có thể bị từ chối, **đúng với type guard** nhưng không chứng minh OAuth2 flow. Hãy dùng `opaqueToken()` hoặc tạo đúng `Authentication` trong security context test.

### MockMvc với `opaqueToken()`

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMethodSecurityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ownerWithScopeCanRead() throws Exception {
        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(a -> {
                        a.put("sub", "ord_sub_alice");
                        a.put("tenant_id", "tenant-a");
                        a.put("aud", List.of("api://orders"));
                    })
                    .authorities(new SimpleGrantedAuthority(
                            "SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void missingScopeIsDenied() throws Exception {
        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(a -> {
                        a.put("sub", "ord_sub_alice");
                        a.put("tenant_id", "tenant-a");
                        a.put("aud", List.of("api://orders"));
                    })
                    .authorities()))
            .andExpect(status().isForbidden());
    }
}
```

**Điều kiện ví dụ:** test app có `GET /orders/{orderId}` nhận `UUID` và fixture đơn hàng `00000000-0000-0000-0000-000000000042` thuộc `ord_sub_alice` trong `tenant-a`. MockMvc `opaqueToken()` **không introspect qua AS**, nên không dùng test này để khẳng định network/security của AS đúng.

### Nên test toàn bộ proxy, không chỉ status

Với method `POST /orders`, nếu thiếu scope hoặc sai owner, ngoài HTTP `403` hãy assert **không có DB row/event/side effect mới**. Không chỉ dựa vào Controller trả lỗi, vì side effect có thể đã xảy ra nếu policy bị chạy muộn.

## 26. Integration test với AS giả và quy trình kiểm end-to-end

Để kiểm **method security thật cùng opaque authentication**, dùng mock HTTP AS trả introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example
Authorization: Basic <TEST_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_TEST_ACCESS_TOKEN
```

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-a",
  "exp": 2000000600
}
```

Test cần xác nhận:

1. Servlet filter thực sự trích Bearer token và gọi đúng `OpaqueTokenIntrospector`.
2. AS nhận **POST form-encoded** và credential riêng của RS qua HTTPS/môi trường test phù hợp.
3. `active:false` không tạo authenticated principal; không có method invocation được phép.
4. Token active nhưng thiếu scope, sai `aud`, sai tenant hoặc sai owner bị từ chối.
5. AS timeout/500, JSON `active` sai kiểu hoặc thiếu metadata bắt buộc → **fail closed**.
6. Cache TTL/revocation window đáp ứng policy; không dùng token expired ngoài `exp`.
7. AOP self-invocation hoặc thiếu `@EnableMethodSecurity` được phát hiện bởi test từ chối method.
8. Request từ một entry point thứ hai (batch/message handler) cũng không bypass policy khi có security context phù hợp.

**Môi trường test** dùng user/token/secret giả; không gửi token production tới fake AS. Khi mô phỏng DB/network outage, theo dõi **authorization decision** và **side effects**, không log raw token.

## 27. Ma trận kiểm thử Method Security với principal

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **M01** | Không có token và HTTP route yêu cầu authentication. | 401, protected service không được phép. |
| **M02** | Introspection `active:false`. | Authentication thất bại, không chạy service. |
| **M03** | Token active, đúng audience/scope, đúng owner/tenant. | `@PreAuthorize` cho phép đọc. |
| **M04** | Token active nhưng thiếu `SCOPE_orders:read`. | Denied, không side effect. |
| **M05** | Có scope đọc nhưng order thuộc subject khác. | Denied, không trả dữ liệu. |
| **M06** | Chủ thể đúng nhưng tenant khác. | Denied, chống cross-tenant. |
| **M07** | Token active nhưng `aud=api://payments`. | Denied trước resource access. |
| **M08** | AS trả `sub` rỗng hoặc thiếu. | Không tự fallback sang username. |
| **M09** | Principal là `UserDetails` thay vì OAuth2 principal. | Type guard từ chối hoặc policy riêng được dùng. |
| **M10** | Client Credentials token không có user subject. | Dùng service policy riêng; user-bound policy từ chối. |
| **M11** | Client gửi `X-User-Id` hoặc `?username=admin`. | Không thay đổi actor từ AS. |
| **M12** | Method gọi qua Spring bean/proxy. | `@PreAuthorize` chạy và kiểm authority. |
| **M13** | Method được gọi bằng `this.securedMethod()`. | Test phát hiện khả năng bypass; cấu trúc lại. |
| **M14** | Spring Method Security chưa bật. | Test thất bại khi policy không được thực thi. |
| **M15** | Method argument không có metadata tên. | `@P` hoặc `-parameters` giúp SpEL resolve đúng. |
| **M16** | `@PostAuthorize` trên method có side effect. | Thiết kế được sửa; không kiểm muộn sau write. |
| **M17** | Repository owner đổi giữa pre-check và update. | Atomic SQL predicate ngăn update trái quyền. |
| **M18** | Token revoked nhưng positive cache còn active. | Độ trễ denial nằm trong SLA cache/revocation. |
| **M19** | AS outage và cache đã hết TTL. | Fail closed, không grant principal tạm. |
| **M20** | Token expired nhưng record còn trong Token Store. | Không được cấp quyền. |
| **M21** | DPoP-bound token thiếu/không khớp proof. | Sender-bound route từ chối. |
| **M22** | Service chạy trên `@Async` thread không có context. | Không được tự nhận principal cũ hoặc fail open. |
| **M23** | `@WithMockUser` có scope đúng nhưng thiếu opaque principal. | Policy OAuth2 type guard không tự cho phép. |
| **M24** | MockMvc `opaqueToken()` passes. | Chỉ kết luận method/authz test, chưa chứng minh AS integration. |
| **M25** | Log đầy đủ `authentication.principal.attributes`. | Phát hiện và redact PII/metadata. |
| **M26** | `hasRole("orders:read")` thay `hasAuthority("SCOPE_orders:read")`. | Test bắt sai mapping role/scope. |
| **M27** | `@PostFilter` trên danh sách nhiều tenant. | Không thay DB query có subject/tenant predicate. |
| **M28** | Không kiểm số hàng của UPDATE có ownership predicate. | Test phát hiện update không được phép/không được báo success. |

### Checklist test đánh giá hiệu lực annotation

Mỗi test method security phải phân biệt **“annotation có trong code”** và **“annotation thật sự được interceptor đánh giá”**. Trong test từ chối, hãy kiểm method **không chạy** hoặc DB **không đổi**, chứ không chỉ assert một HTTP status. Cũng kiểm rằng Spring test context bật `@EnableMethodSecurity` và injection nhận **proxied bean**.

## 28. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ dùng `@PreAuthorize("isAuthenticated()")` cho mọi resource. | Token hợp lệ nhưng user đọc dữ liệu của người khác. | Scope + audience + object ownership + tenant. |
| Chỉ kiểm `hasAuthority("SCOPE_orders:read")` rồi đọc bằng ID. | BOLA/IDOR. | Policy bean + repository predicate. |
| Đọc `X-User-Id` làm principal đáng tin. | Identity spoofing. | Dùng verified principal từ AS/SecurityContext. |
| Coi `authentication.getName()` luôn là email. | Sai identity mapping. | Xác định hợp đồng `sub`, `client_id`, name. |
| Suy username từ `client_id` cho Client Credentials. | Audit/authorization sai chủ thể. | Service principal policy riêng. |
| Gọi secured method qua `this.method()`. | Bypass AOP advice. | Tách Spring bean/proxy và test interception. |
| Dùng `new Service()` ở Controller. | Không có Spring-managed proxy. | Dependency injection. |
| Đặt `@PreAuthorize` trên private/final method và cho rằng luôn chạy. | Policy có thể không được chặn. | Public interceptable methods, kiểm proxy strategy. |
| Dùng `@PostAuthorize` cho thanh toán/write. | Side effect có thể đã xảy ra trước deny. | `@PreAuthorize` + atomic DB predicate. |
| Dùng `@PostFilter` thay SQL scoped query. | Đọc dữ liệu ngoài quyền, performance/pagination sai. | Query hạn chế tenant/subject từ đầu. |
| Thực thi SpEL dài chứa truy vấn và ép kiểu tùy ý. | Khó review/test, lỗi runtime. | Bean policy rõ inputs/outputs. |
| Quên `@P`/`-parameters`. | `#orderId` có thể không resolve. | Metadata tên tham số + test. |
| Mapping mọi `roles` claim thành `ROLE_ADMIN`. | Privilege escalation. | Allowlist từ AS/audience đáng tin. |
| AS timeout thì tạo authenticated principal mặc định. | Fail open. | Không cấp quyền khi thiếu bằng chứng hợp lệ. |
| Cache token active quá `exp`/thu hồi SLA. | Token revoked/expired còn được dùng. | TTL/invalidation và test nhiều node. |
| Không kiểm `aud` vì `active:true`. | Token dành cho RS khác dùng sai nơi. | Audience validation trước service. |
| Cho raw bearer token vào async job. | Leak/replay, token hết hạn khi job chạy. | Service identity/ủy quyền lại theo intent. |
| Log `Authentication` và full principal attributes. | Lộ PII và raw credential. | Redaction, audit reference riêng. |
| Chỉ test `@WithMockUser` để xác minh opaque principal. | Không kiểm claims/AS flow. | `opaqueToken()` + HTTP mock AS. |

## 29. Checklist triển khai và câu hỏi tự kiểm tra

Trước khi dùng principal trong method security cho opaque Resource Server:

1. **Kích hoạt `@EnableMethodSecurity`** và xác nhận service method được Spring proxy/intercept.
2. **Cấu hình opaque-token Resource Server** đúng, gọi introspection qua HTTPS bằng credential riêng của RS.
3. **Hiểu nguồn principal**: `Authentication` từ SecurityContext, principal thường `OAuth2AuthenticatedPrincipal` có metadata đã được AS xác minh.
4. **Phân biệt `principal`, `authentication`, `attributes`, `getName()` và `GrantedAuthority`**; không coi mọi metadata là quyền.
5. **Dùng `hasAuthority("SCOPE_...")`** cho scope; `hasRole` chỉ khi đã mapping role `ROLE_*` đáng tin.
6. **Xác định chính sách cho `sub`/`client_id`/`username`**, không mặc định token Client Credentials có end-user.
7. **Kiểm audience/issuer/tenant** trước khi dùng `sub` làm owner key.
8. **Gọi policy bean từ `@PreAuthorize`** với `Authentication` và `#orderId`/`@P` để kiểm quyền đối tượng.
9. **Dùng DB predicate/transaction đúng** cho data mutations; đừng chỉ kiểm trước rồi update bằng ID trần.
10. **Không dựa vào `@PostAuthorize` để ngăn side effects**, không dùng `@PostFilter` thay row-level data isolation.
11. **Chống AOP self-invocation**, private/final/interception mismatch; kiểm bằng integration test qua Spring-managed bean.
12. **Quản lý SecurityContext qua async/thread boundaries** rõ, không sao chép raw token vào job dài hạn.
13. **Tôn trọng exp/revocation/caching**, AS outage không dẫn tới authenticated success.
14. **Nếu token DPoP/mTLS-bound**, cần proof/certificate verification riêng trước method call.
15. **Giảm PII/logging**, không trả/ghi toàn bộ principal attributes nếu không có mục đích.
16. **Test theo nhiều tầng**: unit policy bean, method proxy, MockMvc `opaqueToken()` và HTTP introspection fake AS.

### Câu hỏi ôn tập

**1. Có `SCOPE_orders:read` là đủ để đọc `/orders/99` không?**  
Không. Phải kiểm principal/tenant có quyền với đơn hàng `99`; scope chỉ là một điều kiện.

**2. Trong `@PreAuthorize`, `principal` và `authentication` khác nhau thế nào?**  
`authentication` là toàn bộ Spring Security `Authentication`; `principal` là chủ thể trong authentication, với opaque-token pipeline thường là `OAuth2AuthenticatedPrincipal`.

**3. `@AuthenticationPrincipal` trên tham số một service method tự inject principal khi gọi bằng Java không?**  
Không. Spring MVC argument resolver thường xử lý annotation này ở Controller; service cần security context/actor được truyền có chủ đích và method security interceptor.

**4. Vì sao `this.securedMethod()` nguy hiểm?**  
Nó có thể không đi qua Spring AOP proxy; `@PreAuthorize` trên method đích có thể không chạy. Phải tổ chức bean boundaries và kiểm qua integration test.

**5. Khi nào dùng `@PostAuthorize`?**  
Khi quyền cần phụ thuộc vào **đối tượng trả về** và method không thực hiện side effect nguy hiểm trước khi bị từ chối. Với writes, ưu tiên pre-authorization và atomic DB predicate.

**6. `@WithMockUser` có tương đương opaque-token authentication không?**  
Không. Nó thường tạo `UserDetails`-based authentication, có thể thiếu `OAuth2AuthenticatedPrincipal` và introspection metadata. `opaqueToken()` tạo fixture phù hợp hơn cho authorization tests nhưng vẫn không gọi AS.

**7. `@PreAuthorize` có tự thấy token vừa bị revoke khi RS đang cache active metadata không?**  
Không. Method security dùng `Authentication` hiện tại; freshness phụ thuộc TTL/invalidation hoặc revalidation đã thiết kế.

**8. Nếu AS trả `cnf.jkt` thì method security có tự kiểm DPoP proof không?**  
Không. Token binding phải được xác minh tại request authentication middleware phù hợp; annotation chỉ nhìn authentication/authorities sau đó.

**Ghi nhớ cốt lõi:** **Principal trong method security là đầu vào đã được xác thực để quyết định *ai được thực hiện thao tác nào trên tài nguyên nào***. Với opaque token, metadata đến từ **AS introspection**; method security dùng `Authentication` và `OAuth2AuthenticatedPrincipal` trong `SecurityContext` để kiểm **scope, subject, tenant và quyền đối tượng**. Muốn chính sách thực sự hiệu lực cần **`@EnableMethodSecurity`, Spring AOP interception đúng đường gọi, policy bean tin cậy, query/transaction an toàn và tests chứng minh không bypass**. Phòng thủ vẫn phải bao gồm **audience, expiration, revocation, cache freshness, privacy và DPoP/mTLS khi áp dụng**.

### Tài liệu tham khảo tiêu chuẩn và Spring Security

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security API — OAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — EnableMethodSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html)
- [Spring Security API — PreAuthorize](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/access/prepost/PreAuthorize.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
