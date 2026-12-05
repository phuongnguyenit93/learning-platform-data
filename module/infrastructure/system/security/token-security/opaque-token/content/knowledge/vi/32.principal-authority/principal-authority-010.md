# Kiểm thử quyền trong Spring Security Resource Server với opaque access token

> **Chương:** Principal và authority  
> **Bài học:** Kiểm thử quyền  
> **Bối cảnh:** OAuth 2.0 opaque access token, Authorization Server (AS), Resource Server (RS), RFC 7662 introspection, Spring Security Servlet/MVC, principal và `GrantedAuthority`.  
> **Mục tiêu:** Thiết kế kiểm thử xác thực và phân quyền theo nhiều lớp: trạng thái token, issuer, audience, scope, principal, tenant, owner, role, HTTP method, method security và side effects. Phân biệt test dùng principal giả với test thật qua Bearer filter/introspection; chứng minh quyền tối thiểu, deny-by-default và fail-closed bằng các tình huống dương, âm và ranh giới.

## 1. Kiểm thử quyền là kiểm thử điều gì?

Trong một Resource Server nhận opaque access token, **kiểm thử quyền** là chứng minh một chủ thể chỉ thực hiện được những hành động trên tài nguyên mà chính sách cho phép, và bị từ chối trong mọi trường hợp khác.

Ví dụ client gửi:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Một access token có thể hợp lệ nhưng **không được phép** đọc đơn hàng này vì:

- Token chỉ dành cho Billing, không dành cho Orders.
- Scope chỉ có `orders:write`, thiếu `orders:read`.
- Chủ thể thuộc tenant B trong khi order thuộc tenant A.
- Chủ thể là Bob nhưng order do Alice sở hữu.
- Token của một service client không được dùng ở endpoint yêu cầu user.
- Dù thông tin token hợp lệ, user có thể bị thu hồi entitlement trong dữ liệu nghiệp vụ.

Một test `status().isOk()` với token hợp lệ chỉ chứng minh **một đường được phép**. Bài kiểm thử quyền hoàn chỉnh phải bao gồm **đường bị từ chối, không có side effects, không rò dữ liệu và kiểm thử chéo ranh giới**.

## 2. Bốn câu hỏi phải kiểm độc lập

| Lớp | Câu hỏi | Ví dụ kiểm |
| --- | --- | --- |
| **Authentication** | Token và principal có được xác thực không? | AS trả `active:true`, bearer filter tạo Authentication đúng |
| **Resource binding** | Token có đúng issuer/audience và thời gian không? | Orders RS từ chối token dành cho Billing |
| **Coarse-grained authorization** | Chủ thể có scope/role cho hành động không? | `SCOPE_orders:read` cho GET, `SCOPE_orders:write` cho POST |
| **Fine-grained authorization** | Chủ thể có quyền trên đối tượng cụ thể không? | Alice không được đọc order của Bob hoặc tenant B |

Mô hình hóa:

```text
ALLOW(request) =
    token_is_usable
    AND issuer_is_trusted
    AND audience_matches_this_RS
    AND sender_binding_valid_if_required
    AND required_scope_or_entitlement_is_present
    AND principal_kind_is_allowed
    AND tenant_boundary_matches
    AND resource_owner_or_acl_allows
    AND business_context_allows
```

Đây là **biểu thức khái niệm**, không phải thuật toán RFC bắt buộc hay lời khuyên gộp mọi rule vào một hàm. Các điều kiện có thể được AS, Spring Security hoặc application service thực hiện theo contract, nhưng hệ thống phải chứng minh **không lớp nào bị bỏ qua**.

## 3. Kiểm thử authentication khác kiểm thử authorization

AS trả:

```json
{
  "active": true,
  "sub": "alice-orders",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

RS có thể tạo:

```text
Authentication:
  principal = OAuth2AuthenticatedPrincipal(sub=alice-orders)
  authorities = [SCOPE_orders:read]
  authenticated = true
```

Nhưng:

```text
GET  /api/orders/A-101 -> ALLOW nếu owner=alice-orders
GET  /api/orders/A-102 -> DENY nếu owner=bob-orders
POST /api/orders       -> DENY nếu cần SCOPE_orders:write
```

Vì vậy không dùng `authentication.isAuthenticated()` làm kiểm quyền nghiệp vụ duy nhất. Nó mô tả trạng thái Authentication, không phải quyền trên từng hành động hoặc bản ghi.

**Tiêu chí tốt:** test phải trả lời rõ **vì sao** request được phép hoặc bị từ chối, không chỉ “API chạy và trả 200”.

## 4. Spring Security đặt kiểm quyền ở những đâu?

```mermaid
flowchart TD
    R[HTTP request + Bearer T] --> F[BearerTokenAuthenticationFilter]
    F --> AM[AuthenticationManager]
    AM --> OP[OpaqueTokenAuthenticationProvider]
    OP --> IN[OpaqueTokenIntrospector]
    IN --> AS[Authorization Server RFC 7662]
    AS -->|active=false| E401[Reject authentication]
    AS -->|active=true + metadata| OP
    OP --> SC[SecurityContext / principal + authorities]
    SC --> HTTP[AuthorizationFilter HTTP rules]
    HTTP -->|deny| E403[Access denied]
    HTTP -->|allow| MS[Method security @PreAuthorize]
    MS -->|deny| E403
    MS -->|allow| ACL[Business tenant/owner/ACL]
    ACL -->|deny| E403
    ACL -->|allow| DB[Authorized DB operation]
```

Trong **Servlet stack**, các thành phần điển hình:

- `BearerTokenAuthenticationFilter`: lấy token và khởi tạo authentication.
- `OpaqueTokenIntrospector`: xác minh opaque token qua AS.
- `Authentication`: chứa principal và authorities.
- `AuthorizationFilter`: áp luật HTTP `authorizeHttpRequests`.
- `@PreAuthorize`, `@PostAuthorize`, `AuthorizationManager`: kiểm lời gọi method.
- Service/repository: kiểm tenant, owner, ACL và policy nghiệp vụ.

Kiểm thử phải biết đang quan sát **lớp nào**. Test controller trực tiếp có thể vô tình bỏ qua filter; test MockMvc có thể bỏ qua proxy method security nếu cấu hình sai.

## 5. Chọn một hệ thống minh họa nhất quán: Orders API

Ví dụ ứng dụng Orders:

```text
Issuer:
  https://auth.example.com

Resource audience:
  https://api.example.com/orders

Endpoints:
  GET    /api/orders/{id}         -> orders:read + owner/tenant
  GET    /api/orders              -> orders:read, chỉ order trong tenant/quyền
  POST   /api/orders              -> orders:write, tạo order trong tenant của caller
  PATCH  /api/orders/{id}         -> orders:write + owner/tenant
  DELETE /api/orders/{id}         -> orders:delete + owner/tenant/policy
  POST   /api/internal/reconcile  -> service principal + orders:reconcile
```

Tập dữ liệu giả:

| Order ID | Tenant | Owner |
| --- | --- | --- |
| `A-101` | `tenant-A` | `alice-orders` |
| `A-102` | `tenant-A` | `bob-orders` |
| `B-201` | `tenant-B` | `carol-orders` |

Actors:

| Caller | Tenant | Scopes minh họa |
| --- | --- | --- |
| Alice | A | `orders:read` |
| Alice writer | A | `orders:read orders:write` |
| Bob | A | `orders:read` |
| Carol | B | `orders:read orders:write` |
| Reconcile worker | Service account | `orders:reconcile` |
| Anonymous | Không có | Không có |

Tất cả token, subject, order IDs và dữ liệu trong bài **đều là fixtures giả**, không sử dụng production credentials.

## 6. Tập hợp bất biến bảo mật trước khi viết test

Hãy ghi rõ các bất biến thay vì chỉ viết test theo implementation hiện tại:

1. **Deny by default:** route/method không được public rõ ràng phải cần xác thực và quyền.
2. **Audience isolation:** token dành cho RS khác không được dùng tại Orders.
3. **Least privilege:** quyền đọc không tạo quyền viết, quyền tenant A không tạo quyền tenant B.
4. **Owner isolation:** cùng tenant nhưng khác owner vẫn bị từ chối nếu policy yêu cầu.
5. **Principal kind:** machine token không tự biến thành end-user token.
6. **Fail closed:** khi token không thể xác minh, hệ thống không trả dữ liệu bảo vệ.
7. **No side effects on deny:** request bị từ chối không tạo, sửa, xóa, gửi event hay khởi chạy job trái phép.
8. **No information leak:** không lộ bản ghi người khác qua body, headers, logs hoặc thời gian phản hồi có thể kiểm soát.
9. **Policy consistency:** HTTP rule, method rule và database authorization không tạo một đường bypass khác.
10. **Revocation freshness:** principal/cache đã bị revoke không được dùng quá window cho phép.

**Test chính là đặc tả của chính sách:** khi một kiểm tra fail, cần phân biệt policy có thay đổi có chủ ý hay code đã mở rộng quyền ngoài dự kiến.

## 7. Mô hình “được phép, không được phép, thiếu dữ liệu”

Một policy matrix tốt không chỉ có **allow/deny** mà còn test tình huống **không xác định**:

| Kết quả kiểm token | Kết quả kiểm quyền | Quyết định |
| --- | --- | --- |
| Đã xác minh | Đủ quyền | Có thể ALLOW sau owner/tenant checks |
| Đã xác minh | Thiếu scope/ACL | DENY |
| Token inactive | Bất kỳ | DENY |
| AS timeout/không thể xác minh | Bất kỳ | **Không ALLOW** |
| Audience vắng nhưng RS bắt buộc kiểm | Có scope | DENY |
| Subject/tenant vắng với endpoint user-only | Có scope | DENY |
| Attribute sai kiểu | Không xác định | DENY / lỗi được kiểm soát |

**Không chuyển unknown → allow** chỉ để duy trì availability khi AS gặp sự cố. Có thể dùng cache còn hạn theo policy đã phê duyệt, nhưng không tự dựng `active:true`.

Một phép kiểm quyền không tìm thấy owner record cũng không được mặc định cấp quyền vì “không có bản ghi nào để so”.

## 8. Cấu hình HTTP security làm chuẩn kiểm thử

Một Spring MVC Resource Server có thể dùng:

```java
@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:delete")
                .requestMatchers(HttpMethod.POST, "/api/internal/reconcile")
                    .hasAuthority("SCOPE_orders:reconcile")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Giới hạn minh họa:** cần bổ sung imports, dependencies và `OpaqueTokenIntrospector` config; phải xem matcher ordering thực tế và yêu cầu CSRF/CORS. Ví dụ này **không** bảo vệ routes ngoài `/api/**` bằng chain trên: hệ thống có Actuator, health hoặc web UI cần `SecurityFilterChain`/policy thích hợp cho các đường khác.

Quan trọng: HTTP rule này kiểm **scope** nhưng **không** tự kiểm owner/tenant. Những luật đó được triển khai/test ở service/domain layer.

## 9. Bẫy requestMatchers và HTTP method

Ví dụ matcher:

```java
.requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/api/orders").hasAuthority("SCOPE_orders:write")
```

Nếu quy tắc rộng match trước, `POST` có thể bị xử lý theo rule đọc, tùy matcher cụ thể và thứ tự khai báo.

Test cần gửi **cùng URL với các method khác nhau**:

| Endpoint | GET | POST | PATCH | DELETE |
| --- | --- | --- | --- | --- |
| `/api/orders` | Read policy | Write policy | Theo policy rõ | Theo policy rõ |
| `/api/orders/A-101` | Read + owner | Tùy route, không tự suy | Write + owner | Delete + owner |
| `/api/orders/A-101/details` | Policy explicit | Policy explicit | Policy explicit | Policy explicit |

Không chỉ test GET; một thay đổi matcher có thể khiến POST/PATCH/DELETE được cấp quyền rộng hơn. **Test phải khẳng định request bị chặn bởi đúng chính sách**, không chỉ bị 404 do controller không có route.

## 10. Phân biệt scope, role và authority trong test

Spring Security opaque Resource Server thông thường map introspection:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

sang authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Với Spring:

```java
.hasAuthority("SCOPE_orders:read")
.hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:admin")
.hasRole("ADMIN")
```

`hasAuthority("SCOPE_orders:read")` kiểm đúng chuỗi. `hasRole("ADMIN")` theo convention thường tìm `ROLE_ADMIN`, **không** tương đương `SCOPE_orders:read`.

Một test với:

```java
@WithMockUser(roles = "ADMIN")
```

không chứng minh một opaque access token có `orders:read` được map đúng. Ngược lại, nếu ứng dụng cố ý dùng role từ AS, phải test rõ nguồn role và mapper, tránh tạo `ROLE_ADMIN` từ dữ liệu client tùy ý.

## 11. Test “quyền tối thiểu” bằng phép tăng và giảm quyền

Thay vì chỉ kiểm một token chứa nhiều scope, xây cặp test:

```text
Actor 1:
  scopes = [orders:read]
  GET owned order  -> ALLOW
  POST new order   -> DENY

Actor 2:
  scopes = [orders:write]
  GET owned order  -> DENY (nếu policy cần read riêng)
  POST new order   -> ALLOW

Actor 3:
  scopes = [orders:read, orders:write]
  GET owned order  -> ALLOW
  POST new order   -> ALLOW
```

Đây là kiểm thử **least privilege**. Nếu chỉ dùng token admin chứa mọi scope, lỗi thiếu kiểm quyền sẽ khó lộ ra.

Với chính sách dựa OR, AND hoặc hierarchy, cần test từng nhánh:

- `read OR audit` không được vô tình đổi thành `read OR anyAuthenticated`.
- `write AND tenantAdmin` không được vô tình thành `write OR tenantAdmin`.
- `ROLE_ADMIN` hierarchy phải được phê duyệt và test cả quyền kế thừa, không chỉ role gốc.

## 12. Tạo principal test với đúng attributes và authorities

Spring Security Test cung cấp `opaqueToken()` cho MockMvc. Một fixture reusable:

```java
import java.util.List;
import java.util.Map;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;

final class TestCallers {

    static RequestPostProcessor user(
            String subject,
            String tenantId,
            String... scopes) {

        var granted = java.util.Arrays.stream(scopes)
            .map(scope -> new SimpleGrantedAuthority("SCOPE_" + scope))
            .toList();

        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                subject,
                Map.of(
                    "sub", subject,
                    "tenant_id", tenantId,
                    "aud", List.of("https://api.example.com/orders"),
                    "iss", "https://auth.example.com"
                ),
                granted
            );

        return opaqueToken().principal(principal);
    }
}
```

**Đây là helper test**, cần thêm classpath Java/Spring Test thích hợp. `tenant_id` là claim mở rộng tùy AS contract, không phải field bắt buộc RFC 7662.

Đặc biệt, **helper chủ động tạo Authentication đã được chấp nhận**. Nó không tự gọi AS, không kiểm `active` và không chứng minh audience validator production đã chạy. Chỉ dùng helper này để test HTTP/method/business authorization dựa trên principal và authorities được kiểm soát.

## 13. MockMvc: test Alice được đọc order của chính mình

Ví dụ ứng dụng có controller `GET /api/orders/{id}` và fixtures DB tương ứng:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersPermissionIT {

    @Autowired MockMvc mvc;

    @Test
    void aliceCanReadOwnOrder() throws Exception {
        mvc.perform(get("/api/orders/A-101")
                .with(TestCallers.user(
                    "alice-orders", "tenant-A", "orders:read")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("A-101"));
    }
}
```

Để test có ý nghĩa:

- `A-101` phải tồn tại và thuộc Alice trong tenant A.
- Spring Security filter chain và `@EnableMethodSecurity` phải được cấu hình đúng.
- `/api/orders/A-101` phải đi qua controller/service/permission check thật.
- Response không được chứa các trường bí mật ngoài policy.

**Một test allow chỉ khẳng định chính sách không chặn nhầm chủ thể hợp lệ.** Nó phải đi cùng các test deny ở những mục tiếp theo.

## 14. MockMvc: cùng scope nhưng khác owner phải bị từ chối

Bob có cùng scope `orders:read` và cùng tenant A, nhưng order `A-101` của Alice.

```java
@Test
void bobCannotReadAlicesOrder() throws Exception {
    mvc.perform(get("/api/orders/A-101")
            .with(TestCallers.user(
                "bob-orders", "tenant-A", "orders:read")))
        .andExpect(status().isForbidden());
}
```

Nếu API cố tình dùng `404 Not Found` để không tiết lộ sự tồn tại tài nguyên, test có thể đòi `404` thay `403`. **Chỉ một trong hai được chọn theo chính sách nhất quán**, không assert tùy ý `is4xxClientError` mà bỏ sót lỗi policy.

Test tương tự:

```text
Alice GET A-101 -> ALLOW
Bob   GET A-101 -> DENY
Alice GET A-102 -> DENY
Bob   GET A-102 -> ALLOW
```

Đó là **matrix chủ thể × tài nguyên**. Nó bắt được lỗi IDOR/BOLA mà một test “đúng scope” đơn lẻ không phát hiện.

## 15. Cross-tenant: cùng quyền vẫn không vượt tenant

Carol ở tenant B có `SCOPE_orders:read` và có thể đọc order `B-201`. Nhưng Carol **không được đọc `A-101`**, kể cả khi biết ID.

```java
@Test
void tenantBCannotReadTenantAOrder() throws Exception {
    mvc.perform(get("/api/orders/A-101")
            .with(TestCallers.user(
                "carol-orders", "tenant-B", "orders:read")))
        .andExpect(status().isForbidden());
}
```

Negative test cần mở rộng:

- Đổi query `?tenantId=tenant-A` không thay được tenant xác thực.
- Đổi header `X-Tenant-Id: tenant-A` không mở thêm quyền nếu header do Internet client tự cung cấp.
- Payload JSON chứa `"owner":"alice-orders"` không cho phép Carol tự gán owner.
- Query list phải filter tenant đúng, không chỉ kiểm một order.
- Cache phải phân vùng tenant; không trả data hoặc principal của tenant A cho B.

**Tenant ID trong principal phải bắt nguồn từ AS hoặc trust mapping được xác minh**, không lấy từ `X-Tenant-Id` không đáng tin rồi coi đó là danh tính.

## 16. Test endpoint đọc đúng scope, viết thiếu scope

Với Alice chỉ có `orders:read`:

```java
@Test
void readScopeIsInsufficientToWrite() throws Exception {
    mvc.perform(post("/api/orders")
            .with(TestCallers.user(
                "alice-orders", "tenant-A", "orders:read"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book-1\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

Ở đây `csrf()` dùng **để cô lập phép kiểm scope trong một Spring Security chain còn bật CSRF**. Với API thuần Bearer stateless, có thể có cấu hình CSRF khác; không sao chép `csrf().disable()` sang toàn ứng dụng nếu có cookie-authenticated endpoints.

Nếu test chỉ thất bại vì **thiếu CSRF token**, nó không chứng minh `SCOPE_orders:write` đã được kiểm. Cần cung cấp preconditions HTTP hợp lệ, rồi assert thiếu scope là lý do bị từ chối, qua logs test-only hoặc gọi permission service/spy thích hợp.

Với request đã bị từ chối, còn phải xác minh **không có order mới được tạo**.

## 17. Test không có side effect khi bị deny

Đối với POST/PATCH/DELETE, HTTP 403 có thể xuất hiện **sau khi dữ liệu đã bị thay đổi** nếu security check đặt sai chỗ.

Một test mạnh:

```text
Before:
  count(orders in tenant-A) = 10
  order A-101 total = 100
  outbox events = 0

Send unauthorized PATCH/DELETE/POST.

Expect:
  response = 403 (or approved 404 policy)
  order A-101 unchanged
  no new order
  no delete tombstone
  outbox events still 0
  no external job/webhook dispatched
```

Có thể dùng transaction rollback/DB assertions hoặc spy vào command service, tùy loại test. **Đừng chỉ assert Mockito `verify(..., never())` khi production code thực sự ghi qua đường khác**, nhất là hệ thống có event handlers, outbox hoặc asynchronous processing.

Với một thao tác nhạy cảm, **deny phải xảy ra trước side effect**. Nếu không, HTTP status đúng vẫn không đảm bảo authorization đúng.

## 18. @PreAuthorize bảo vệ quyền ở method

HTTP rule có thể bị bỏ qua khi method được gọi từ queue, scheduled job, GraphQL resolver hoặc một controller khác. Method security giúp đặt luật gần business service.

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Ví dụ service:

```java
@Service
public class OrderReadService {

    private final OrderRepository repository;

    public OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') " +
        "and @orderAccess.canRead(authentication, #orderId)"
    )
    public OrderDto read(String orderId) {
        return repository.findDtoById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

`OrderNotFoundException` và repository method là application code giả định. `orderAccess` là bean authorization cần xây/test riêng.

**`@EnableMethodSecurity` không tự động bật chỉ vì có Spring Security dependency.** Kiểm xem test context và production context đã tạo proxy/interceptor đúng.

Trong SpEL, biến `#orderId` cần tên tham số Java được giữ lại khi biên dịch (thường qua compiler option `-parameters`) hoặc một cơ chế đặt tên tham số được Spring hỗ trợ. Nếu tên không được nhận diện, lời gọi `@orderAccess.canRead(...)` có thể dùng tham số null hoặc lỗi ngoài ý muốn; test phải chứng minh rule kiểm **đúng orderId** và không chỉ pass do exception.

Test cần gọi `OrderReadService` qua **Spring bean được quản lý**, không gọi `new OrderReadService(...)` trực tiếp nếu đang muốn kiểm `@PreAuthorize`.

## 19. OrderAccess: kiểm owner/tenant từ principal đáng tin

Một permission bean minh họa:

```java
@Component("orderAccess")
public final class OrderAccess {

    private final OrderRepository orders;

    public OrderAccess(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (auth == null ||
            !(auth.getPrincipal()
                instanceof OAuth2AuthenticatedPrincipal principal)) {
            return false;
        }

        Object sub = principal.getAttribute("sub");
        Object tenant = principal.getAttribute("tenant_id");

        if (!(sub instanceof String subject) || subject.isBlank()) {
            return false;
        }

        if (!(tenant instanceof String tenantId) || tenantId.isBlank()) {
            return false;
        }

        return orders.existsByIdAndTenantIdAndOwnerSubject(
            orderId, tenantId, subject
        );
    }
}
```

Các method/names của `OrderRepository` là ví dụ, không phải API Spring có sẵn.

**Vấn đề cần kiểm thử:**

- Owner ID có khớp **pseudonymous `sub` của chính Orders RS** không?
- `tenant_id` có được AS xác nhận hay được ánh xạ từ nguồn tin cậy không?
- Method `canRead` có được Spring Expression Language gọi đúng không?
- User thiếu `sub` hoặc tenant có bị deny không?
- Nếu DB lỗi, có fail closed thay vì trả true không?
- Có thể bypass bằng dữ liệu query/header client tự cung cấp không?

Cần thiết kế quyền admin/support/delegation riêng thay vì tạo một shortcut `if (admin) return true` ở mọi tenant không có audit/policy.

## 20. Test method security qua Spring proxy

Một test gọi service bean thật:

```java
@SpringBootTest
class OrderReadMethodSecurityIT {

    @Autowired OrderReadService service;

    @Test
    @WithMockUser(
        username = "bob-orders",
        authorities = "SCOPE_orders:read"
    )
    void cannotReadAnotherUsersOrder() {
        assertThrows(AccessDeniedException.class,
            () -> service.read("A-101"));
    }
}
```

**Giới hạn của ví dụ:** `@WithMockUser` tạo `UsernamePasswordAuthenticationToken` với principal kiểu `UserDetails`, **không phải** `OAuth2AuthenticatedPrincipal` từ opaque token. Nếu `OrderAccess` bắt buộc OAuth principal, test này sẽ bị từ chối do **sai principal type**, chưa chứng minh owner mismatch.

Muốn kiểm owner bằng principal OAuth thật, dùng `@WithSecurityContext` factory phù hợp hoặc test qua MockMvc `opaqueToken().principal(...)` gọi method qua proxy. Kết luận test phải phân biệt **bị deny vì đúng policy** hay **bị deny vì setup thiếu metadata**.

**Một test “deny” pass vì lỗi cấu hình không nhất thiết là bằng chứng authorization chính xác.**

## 21. @WithMockUser dùng được và không dùng được cho mục đích nào?

`@WithMockUser` thích hợp kiểm:

- `hasAuthority("SCOPE_orders:read")` hoạt động trên generic Authentication.
- `hasRole("ADMIN")` và role hierarchy.
- Method security có chặn một caller thiếu authority hay không.
- Quy tắc không cần claim riêng của OAuth token.

Nhưng `@WithMockUser` **không đủ** kiểm:

- `sub`, `client_id`, `aud`, `iss` từ introspection.
- Phân biệt end-user token với `client_credentials` token.
- Owner/tenant được lấy từ `OAuth2AuthenticatedPrincipal`.
- Authentication tới từ Bearer filter/AS.
- Scope được map từ RFC 7662 `scope` field.

Do vậy một test method thuần dùng `@WithMockUser` chỉ chứng minh **rule tổng quát đối với authentication được tạo sẵn**, không chứng minh hợp đồng principal/opaque token production.

## 22. Test @PreAuthorize không được bypass qua self-invocation

Spring Method Security trong cấu hình proxy có giới hạn thường gặp:

```java
@Service
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:delete')")
    public void deleteOrder(String orderId) {
        // write to DB
    }

    public void runBatchDeletion(String orderId) {
        // Trong proxy-based AOP, gọi nội bộ this.deleteOrder()
        // có thể không đi qua security interceptor.
        deleteOrder(orderId);
    }
}
```

Nếu test chỉ gọi bean proxy từ bên ngoài với `deleteOrder`, nó sẽ pass; nhưng `runBatchDeletion` có thể tạo đường đi bỏ qua kiểm method.

Cần:

1. Test **tất cả entrypoints** gọi service nhạy cảm, gồm internal helpers.
2. Đặt kiểm quyền ở nơi không thể bypass hoặc dùng authorization service rõ ràng.
3. Không tự gọi method được bảo vệ qua `this` rồi coi proxy sẽ intercept.
4. Nếu dùng AspectJ weaving thay proxy, xác minh cơ chế thực tế của runtime.
5. Trong batch worker, cần policy service account riêng; không truyền user identity giả để vượt guard.

**Không chỉ quan sát annotation trong source**; phải test đường gọi thực tế.

## 23. @PostAuthorize và rủi ro kiểm sau khi đã ghi

`@PostAuthorize` có thể kiểm kết quả sau khi method thực thi, hữu ích cho những trường hợp **đọc**:

```java
@PostAuthorize("returnObject.ownerSubject == authentication.name")
public OrderDto readOrder(String orderId) {
    return repository.findDtoById(orderId)
        .orElseThrow();
}
```

Nhưng dùng:

```java
@PostAuthorize("hasAuthority('SCOPE_orders:write')")
public void deleteOrder(String orderId) {
    repository.deleteById(orderId);
}
```

là **anti-pattern**: thao tác xóa có thể đã diễn ra trước khi kiểm quyền. Tùy transaction/interceptor, không được giả định mọi side effect đã rollback.

Test:

- Với read, response unauthorized không được trả object nếu `@PostAuthorize` từ chối.
- Với write, ưu tiên kiểm **trước khi mutate**, qua `@PreAuthorize`/permission service/DB constraint.
- Với external events/email/payment, rollback DB không tự hoàn tác side effects.
- Không chỉ assert HTTP 403 mà bỏ qua trạng thái DB/outbox.

**Deny-before-side-effect** là bất biến cần test cụ thể.

## 24. @PreFilter, @PostFilter và quyền trên collections

Spring Method Security có thể lọc collection dựa vào expression:

```java
@PostFilter("filterObject.tenantId == principal.attributes['tenant_id']")
public List<OrderDto> listVisibleOrders() {
    return repository.findRecentOrders();
}
```

Đây là **ví dụ minh họa syntax**, cần kiểm kiểu principal/SpEL theo phiên bản thực tế. Không xem nó là giải pháp chính cho query lớn.

Vấn đề cần test:

- `listVisibleOrders` có thể tải quá nhiều bản ghi trái tenant trước khi lọc.
- Một số metadata tổng hợp hoặc log có thể đã ghi thông tin không nên đọc.
- Khi trả pagination, lọc sau sẽ làm lệch `totalElements` hoặc page size.
- Với data streaming, hiệu quả và security khác collection trong bộ nhớ.
- Có thể có DB query khác không đi qua method filter.

**Ưu tiên filter theo tenant/owner ở query hoặc Row-Level Security thích hợp**, rồi có thể dùng `@PostFilter` như một lớp hỗ trợ. Kiểm cả **body list**, **total count**, **pagination metadata** và việc không đọc dữ liệu ngoài quyền.

## 25. Test quyền trên list và search API

`GET /api/orders` thường nguy hiểm hơn test một ID vì có filters, sort và pagination.

Các test:

| Request | Actor | Kỳ vọng |
| --- | --- | --- |
| `GET /api/orders` | Alice tenant A | Chỉ orders A mà Alice được xem |
| `GET /api/orders?tenant=B` | Alice tenant A | Không có dữ liệu tenant B |
| `GET /api/orders?owner=bob` | Alice tenant A | Không xem được order Bob nếu policy owner-only |
| `GET /api/orders?sort=createdAt` | Alice | Sort chỉ trong tập được phép |
| `GET /api/orders?page=2` | Alice | Không rò qua page count/tổng số |
| `GET /api/orders?filter=secret` | Alice | Không lộ metadata của order khác |
| `GET /api/orders/export` | Alice | Export tuân cùng policy, không bypass list |
| `GET /api/orders/search?q=...` | Carol tenant B | Không tìm thấy record tenant A |

**Đừng chỉ assert response length nhỏ hơn một giá trị**. Hãy assert **mọi order trả về** đều thuộc tập cho phép và tổng đếm cũng không tiết lộ dữ liệu ngoài quyền.

## 26. Test direct object reference: đổi ID là đủ phát hiện BOLA

Kịch bản:

```text
Alice đăng nhập hợp lệ.
Alice GET /api/orders/A-101 -> 200.
Alice thay ID:
  /api/orders/A-102 -> phải DENY.
  /api/orders/B-201 -> phải DENY.
```

ID có thể là UUID, số tăng dần hoặc opaque reference. **Không được dựa vào tính khó đoán của ID để thay owner/tenant authorization**.

Test cả:

- Object trong cùng tenant nhưng khác owner.
- Object tenant khác.
- Object đã bị archive/xóa mềm.
- Object chuyển owner trong lúc request xử lý.
- Child resource như `/orders/{id}/attachments/{attachmentId}`.
- Bulk endpoint nhận nhiều IDs; một ID trái quyền phải được xử lý đúng policy.
- Export/download link và signed URL; không tự động xem Bearer authorization đủ cho URL ngoài.

Một lỗi phổ biến là kiểm tenant ở controller nhưng quên trong repository/list/search hoặc child-resource handler.

## 27. Kiểm thử batch actions và partial authorization

Giả sử:

```http
POST /api/orders/bulk-cancel HTTP/1.1
Authorization: Bearer <opaque-token>
Content-Type: application/json

{"ids":["A-101","A-102","B-201"]}
```

Alice chỉ được hủy `A-101`. Chính sách phải chỉ rõ:

- **All-or-nothing:** nếu bất kỳ item nào trái quyền, từ chối toàn batch, không side effect.
- **Partial success có kiểm soát:** chỉ xử lý item được phép, trả kết quả tối thiểu theo privacy policy và tránh tiết lộ object không thuộc quyền.

Không được âm thầm cho phép B-201 vì caller có scope hủy.

Test kiểm trạng thái DB, event/outbox và response trên từng mục; kiểm transaction boundaries và concurrency. Nếu chọn partial success, **không trả owner details của item bị deny** để “giải thích” cho người dùng.

## 28. Kiểm thử user principal và service principal riêng

Một client credentials token có thể có `client_id=reporting-worker` nhưng không có `sub` biểu diễn end-user.

```json
{
  "active": true,
  "client_id": "reconcile-worker",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.com/orders"]
}
```

Test chính sách:

| Caller kind | `GET /api/orders/A-101` user-only | `POST /api/internal/reconcile` service-only |
| --- | --- | --- |
| Alice end-user + read | Có thể, theo owner | Từ chối |
| Bob end-user + read | Có thể, theo owner | Từ chối |
| Reconcile worker + reconcile | Từ chối nếu user-only | Có thể, sau client allowlist |
| Anonymous | Từ chối | Từ chối |

Không tự set `sub = client_id` trong test rồi kết luận app token có user owner.

Đối với service-only route, cần test `client_id` đã được AS introspect chứ không lấy từ header client tự khai; cũng cần kiểm issuer/audience/tenancy và service entitlements.

## 29. Kiểm thử principal kind theo contract thay vì đoán

Một số AS trả `sub` cho cả machine tokens. Do đó test “có `sub` tức end-user” có thể sai.

Nên định nghĩa explicit contract:

```text
User caller:
  issuer trusted
  audience Orders
  authorized grant/token profile for user
  subject exists and is mapped to user
  tenant context trusted

Service caller:
  issuer trusted
  audience Orders
  authorized client_id/actor/type
  service scopes/entitlements
  no user owner assumption
```

Nếu token exchange/delegation được dùng, cần kiểm actor và subject tương ứng thay vì gộp toàn bộ quyền.

**Test thiếu principal-kind claim không được suy “đây chắc chắn user” hoặc “đây chắc chắn machine”.** Cần deny hoặc dùng một quy tắc profile đã được AS–RS thống nhất.

## 30. @WithSecurityContext khi cần Authentication đặc thù

Khi muốn test **trực tiếp method security** với `BearerTokenAuthentication`, có thể tạo annotation + `WithSecurityContextFactory`:

```java
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithOrdersTokenFactory.class)
public @interface WithOrdersToken {
    String subject() default "alice-orders";
    String tenant() default "tenant-A";
    String[] scopes() default {"orders:read"};
}
```

```java
public final class WithOrdersTokenFactory
        implements WithSecurityContextFactory<WithOrdersToken> {

    @Override
    public SecurityContext createSecurityContext(WithOrdersToken input) {
        var authorities = java.util.Arrays.stream(input.scopes())
            .map(scope -> new SimpleGrantedAuthority("SCOPE_" + scope))
            .toList();

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            input.subject(),
            Map.of(
                "sub", input.subject(),
                "tenant_id", input.tenant(),
                "aud", List.of("https://api.example.com/orders")
            ),
            authorities
        );

        var bearer = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "test-only-access-token",
            Instant.parse("2030-01-01T00:00:00Z"),
            Instant.parse("2030-01-01T01:00:00Z")
        );

        var authentication =
            new BearerTokenAuthentication(principal, bearer, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Đây là **test-only example** cần imports, JUnit/Spring Test setup; thời gian trong token là fixtures, không chứng minh AS đã xác minh nó. Một test:

```java
@Test
@WithOrdersToken(subject = "bob-orders", tenant = "tenant-A")
void methodSecurityDeniesOtherOwner() {
    assertThrows(AccessDeniedException.class,
        () -> orderReadService.read("A-101"));
}
```

Cần gọi Spring bean proxy và test đúng lý do deny. Không đưa `@WithOrdersToken` vào runtime security logic của production.

## 31. Test raw Bearer header thay vì Authentication giả

Để chứng minh đường thật:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer token-alice-orders-read
```

Spring đi qua:

```text
BearerTokenAuthenticationFilter
 -> OpaqueTokenAuthenticationProvider
 -> OpaqueTokenIntrospector
 -> OAuth2AuthenticatedPrincipal
 -> granted authorities
 -> HTTP/method ACL
```

Một integration test có thể dùng Spring Framework 6.2+ `@MockitoBean`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BearerAuthorizationIT {

    @Autowired MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void validBearerTokenStillCannotReadSomeoneElsesOrder()
            throws Exception {

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "bob-orders",
            Map.of(
                "sub", "bob-orders",
                "tenant_id", "tenant-A",
                "aud", List.of("https://api.example.com/orders")
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

        when(introspector.introspect("token-bob-read"))
            .thenReturn(principal);

        mvc.perform(get("/api/orders/A-101")
                .header("Authorization", "Bearer token-bob-read"))
            .andExpect(status().isForbidden());

        verify(introspector).introspect("token-bob-read");
    }
}
```

**Giới hạn:** test này đi qua filter/provider nhưng **mock introspector** đã tạo principal; nó chưa kiểm HTTP call đến AS, không kiểm AS trả `active:false` và có thể bypass custom audience validator nếu mock thay chính wrapper. Hãy test validator ở mức riêng hoặc mock delegate thay vì wrapper.

`@MockitoBean` thuộc Spring Framework 6.2+; với release cũ có thể gặp `@MockBean`. Package test auto-config của Spring Boot 4 có khác biệt, cần dùng imports/BOM đúng phiên bản thực tế.

## 32. Unit test permission bean nhanh và chính xác

`OrderAccess` có thể được unit test độc lập bằng một repository fake/Mockito.

```java
@Test
void ownerMatchAndTenantMatchAreBothRequired() {
    when(repository.existsByIdAndTenantIdAndOwnerSubject(
            "A-101", "tenant-A", "alice-orders"))
        .thenReturn(true);

    Authentication alice = authenticatedOpaque(
        "alice-orders", "tenant-A", "orders:read"
    );

    assertTrue(orderAccess.canRead(alice, "A-101"));
    assertFalse(orderAccess.canRead(alice, "B-201"));
}
```

`authenticatedOpaque` là helper test giả định tạo Bearer authentication; không phải API Spring. Khi test `canRead(alice,"B-201")`, repository mock mặc định có thể trả false vì không stub — phải bổ sung **verify interaction đúng tham số** hoặc dùng fake repository có records thực để chứng minh đó là tenant boundary, không phải “mọi lookup khác đều false”.

Đủ bốn nhánh:

- Chủ đúng, tenant đúng → true.
- Chủ sai, tenant đúng → false.
- Chủ đúng, tenant sai → false.
- Principal thiếu field/sai kiểu/không OAuth → false.

**Unit test bean không thay được integration test Spring SpEL wiring**; cần cả hai.

## 33. Test trực tiếp HTTP authorization chưa đủ test business authorization

Có thể test:

```java
mvc.perform(get("/api/orders/A-101")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
    .andExpect(status().isOk());
```

Nếu `OrderAccess` yêu cầu `tenant_id` mà fake principal không có, test sẽ bị từ chối. Điều này **không chứng minh chức năng read bị lỗi** — dữ liệu test chưa đáp ứng contract.

Ngược lại, nếu một test inject `ROLE_ADMIN`/all scopes và mọi thứ pass, nó có thể che giấu owner/tenant checks.

Một test quyền tốt phải **chủ động cố định**:

- Tên principal và `sub`.
- `tenant_id` (nếu contract yêu cầu).
- Audience/issuer dùng trong adapter/validator.
- Authorities và effective roles.
- Dữ liệu order fixture.
- Policy chính xác được kỳ vọng.

Tránh default `opaqueToken()` không nêu attributes trong test owner/tenant.

## 34. Test với HTTP stub Authorization Server RFC 7662

Để kiểm quyền **từ raw introspection metadata**, cấu hình `SpringOpaqueTokenIntrospector` thật và AS stub (WireMock/MockWebServer):

```http
POST /oauth/introspect HTTP/1.1
Host: 127.0.0.1:9090
Authorization: Basic <test-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=token-alice-orders-read
```

AS stub trả:

```json
{
  "active": true,
  "sub": "alice-orders",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "tenant_id": "tenant-A"
}
```

Test khẳng định:

1. RS gửi token bằng POST form, không trong query.
2. RS dùng credential introspection test-only đúng.
3. AS response chuyển thành principal/authorities mong đợi.
4. Token scope `orders:read` không được quyền viết.
5. Audience Billing không đi qua validator của Orders.
6. Tenant B không được đọc order tenant A.
7. AS `active:false` không tạo Authentication thành công.

**Chỉ khi test gọi endpoint AS stub và verify request** mới chứng minh introspection integration. `opaqueToken()` hoặc mock principal không làm được điều đó.

## 35. AS inactive và AS outage phải có test khác nhau

Hai tình huống:

**A. AS xử lý thành công nhưng token không usable:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**B. AS không xác minh được vì kết nối/lỗi caller:**

```text
Connect timeout
Read timeout
AS 500/503
AS 401 vì credential RS sai
TLS certificate invalid
```

Trong cả hai, **không được trả dữ liệu Orders**. Nhưng metrics/audit và public error status có thể khác:

- Token inactive thường dẫn tới `401 invalid_token` theo Bearer handler.
- AS timeout/caller auth failure là lỗi hạ tầng; cần phân loại đúng, không nhất thiết `401`.
- Nếu có security cache còn hạn, dùng theo policy có thể được phép; cache hết TTL thì fail closed.
- Không trả nguyên AS credential/token hoặc stack trace cho client.

Test nên assert **không có Authentication hợp lệ và không có protected data**, cùng reason category thích hợp. Đừng hardcode toàn bộ timeout phải trả 401 trong mọi Spring version.

## 36. Audience và issuer: test token substitution

Attacker có token Billing:

```json
{
  "active": true,
  "sub": "alice-orders",
  "scope": "orders:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com"
}
```

Nếu RS chỉ nhìn `sub` và `scope`, token này có thể đi qua. **Đây là lỗi audience binding**, không phải thiếu scope.

Negative tests:

- Đúng `sub` + đúng scope + **sai audience** → deny.
- Đúng audience + đúng scope + **issuer lạ** → deny.
- Đúng issuer/audience nhưng **tenant khác** → deny.
- `aud` vắng hoặc sai kiểu khi policy bắt buộc → deny.
- Audience gần giống nhau như `/orders-admin` → không substring-match.
- Token của AS staging → production RS deny.

Có hai cách đảm bảo: AS chỉ trả `active:true` cho đúng RS caller theo contract, hoặc RS xác minh `aud`/issuer từ introspection. **Test phải chứng minh contract thực sự được thi hành**, không giả định mặc định Spring tự biết audience hệ thống.

## 37. Scope/role từ token phải không thể bị tự khai

Không tin:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer token-read-only
X-Roles: ROLE_ADMIN
X-Scope: orders:delete
X-User-Id: alice-orders
X-Tenant-Id: tenant-B
```

Test này cần chứng minh HTTP headers tùy biến không tạo `GrantedAuthority` hoặc override `sub`/tenant từ introspection.

Tương tự JSON body:

```json
{
  "owner": "alice-orders",
  "tenant": "tenant-A",
  "permissions": ["orders:delete"]
}
```

không được cho client tự cấp quyền. Server phải lấy identity/entitlements từ Authentication đã xác thực và policy nghiệp vụ đáng tin.

**Nếu một gateway nội bộ có quyền đính kèm trusted identity headers**, test phải xác nhận chỉ chấp nhận headers từ mTLS/trusted ingress đã xác thực, đồng thời loại bỏ headers client tự cung cấp trước khi forward.

## 38. Kiểm thử quyền khi revocation và cache thay đổi

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant CACHE as Introspection Cache
    participant AS as Authorization Server

    C->>RS: Bearer T (before revoke)
    RS->>CACHE: Lookup T
    CACHE-->>RS: Miss
    RS->>AS: Introspect T
    AS-->>RS: active=true, scope=orders:read
    RS->>CACHE: Save with bounded TTL
    RS-->>C: Authorized if owner/tenant checks pass
    AS->>AS: Revoke T
    C->>RS: Bearer T (after revoke)
    RS->>CACHE: Cached state maybe stale
    CACHE-->>RS: Depends on TTL/invalidation
    RS->>AS: Re-introspect after TTL/invalidation
    AS-->>RS: active=false
    RS-->>C: Deny
```

Test cần đo:

- Token active trước revoke → đường hợp lệ được phép.
- Token revoked sau cache invalidation/TTL → bị từ chối.
- Không lưu cache `active:true` vượt `exp`.
- Cache key partition theo issuer/RS/tenant/policy version.
- Không dùng entry Orders trong Billing hoặc tenant khác.
- AS timeout khi cache hết hạn → không fail open.
- Các request đồng thời trong lúc revoke → hành vi nằm trong revocation SLO đã công bố.

**Không tuyên bố opaque token revoke tức thì nếu RS cache `active:true`.** Cần mô tả và kiểm cửa sổ staleness.

## 39. Race condition và TOCTOU khi quyền thay đổi giữa request

Một kiểm tra:

```text
10:00:00 Service checks Alice owns order A-101 -> true
10:00:01 Order ownership transfers to Bob
10:00:02 Service updates A-101 as Alice
```

Đây là **time-of-check to time-of-use (TOCTOU)**. Chỉ test lần đầu với DB tĩnh có thể không thấy.

Các cách giảm rủi ro:

- Thực hiện update có điều kiện tenant/owner trong **cùng SQL statement/transaction**.
- Dùng optimistic locking/version columns nếu phù hợp.
- Đặt authorization check cùng ranh giới transaction với mutation.
- Ràng buộc row-level security/database policy ở hệ thống yêu cầu cao.
- Với external side effects, dùng outbox/transactional policy bảo đảm không publish trước authorization.

Ví dụ SQL:

```sql
UPDATE orders
SET status = :next_status, version = version + 1
WHERE id = :order_id
  AND tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND version = :expected_version;
```

Test phải assert `affected_rows == 0` nếu owner/tenant/version không khớp, **không** chuyển kết quả 0 thành “cập nhật thành công”.

## 40. Kiểm thử quyền với CSRF và CORS: đừng đo nhầm

Ở Spring Security, POST có thể bị chặn bởi CSRF trước khi đến scope rule, còn browser cross-origin có thể bị chặn bởi CORS preflight.

Test muốn kiểm `orders:write` cần chắc rằng:

- CSRF rules phù hợp kiến trúc: Bearer-only stateless không giống cookie-authenticated web UI.
- Nếu CSRF đang bật, test cung cấp CSRF token hợp lệ trước khi assert scope denial.
- CORS preflight `OPTIONS` được xử lý theo policy, không yêu cầu Bearer của request thực.
- Request thực `POST/GET` vẫn được bảo vệ bằng token và quyền.
- Không tắt CSRF toàn cục chỉ để test viết pass trong app còn session-cookie endpoints.
- Không coi CORS là authentication: Postman/server-to-server vẫn có thể gửi request dù browser CORS không cho.

**Nếu test nhận 403 vì CSRF missing**, không nên ghi “pass: insufficient scope” khi chưa chứng minh authorization scope được chạy.

## 41. Error codes và thông tin không được tiết lộ

| Tình huống | HTTP điển hình | Điều cần test thêm |
| --- | --- | --- |
| Không có token, API protected | `401` | Không trả dữ liệu |
| Token inactive/invalid | `401 invalid_token` | Không leak AS metadata |
| Token active thiếu scope | `403 insufficient_scope` khi handler hỗ trợ | Không side effect |
| Scope đủ, khác owner | `403` hoặc `404` | Không tiết lộ owner/tài nguyên |
| Tenant khác | `403` hoặc `404` | Không leak tenant existence |
| AS timeout | Theo exception mapping, thường 5xx | Fail closed, không gắn nhãn token revoked |
| Route không tồn tại | `404` | Không diễn giải thành bằng chứng authorization |
| Method không được hỗ trợ | `405` | Không diễn giải thành kiểm scope thành công |
| Validation JSON lỗi | `400` | Không che mờ permission tests |

Để test permission, phải gửi **route/method/payload hợp lệ** trước. Sau đó mới xác nhận việc bị từ chối đến từ đúng rule.

Lỗi response không nên chứa raw access token, client secret, `sub` của user khác, danh sách scope của AS hoặc id tài nguyên ngoài quyền.

## 42. Mutation testing để chứng minh rule thực sự có tác dụng

Một bài test “không có quyền thì 403” có thể pass vì một lỗi khác. **Mutation testing** giúp kiểm độ mạnh của suite bằng cách thay đổi có kiểm soát:

- Tạm bỏ `hasAuthority` ở một route.
- Thay `&&` bằng `||` trong policy.
- Bỏ điều kiện `tenant_id` khỏi query.
- Đổi owner comparison thành luôn true.
- Tắt `@EnableMethodSecurity` ở test context.
- Bỏ audience check ở custom introspector.
- Cache token `active:true` vô hạn.
- Đổi missing `sub` từ deny thành allow.

**Kỳ vọng:** suite phải fail ở các negative tests tương ứng. Nếu sửa một rule thành “luôn allow” mà tests vẫn xanh, coverage kiểm quyền đang thiếu.

Trong phạm vi bài STEP 4, đây là **phương pháp kiểm thử được hướng dẫn**, không phải yêu cầu worker chạy mutation framework hay sửa code thật.

## 43. Bảng phân quyền hoàn chỉnh để chuyển thành parameterized tests

Ví dụ matrix:

| Caller | Token/aud/scope | Target | Expected |
| --- | --- | --- | --- |
| Anonymous | Không token | GET A-101 | DENY/401 |
| Alice | Orders + read | GET A-101 | ALLOW |
| Alice | Orders + read | GET A-102 | DENY |
| Alice | Orders + read | GET B-201 | DENY |
| Alice | Orders + read | POST /orders | DENY |
| Alice writer | Orders + read/write | POST /orders | ALLOW |
| Alice writer | Orders + read/write | PATCH A-101 | ALLOW |
| Alice writer | Orders + read/write | PATCH A-102 | DENY |
| Bob | Orders + read | GET A-102 | ALLOW |
| Bob | Orders + read | GET A-101 | DENY |
| Carol | Orders + read | GET B-201 | ALLOW |
| Carol | Orders + read | GET A-101 | DENY |
| Alice | Billing audience + read | GET A-101 | DENY |
| Alice | Wrong issuer + Orders read | GET A-101 | DENY |
| Alice | `active:false` | GET A-101 | DENY |
| Alice | AS timeout, no usable cache | GET A-101 | DENY |
| Alice | Missing tenant | GET A-101 | DENY |
| Alice | Missing subject | GET A-101 | DENY |
| Alice | Read only | DELETE A-101 | DENY |
| Alice delete scope | Orders + delete | DELETE A-101 | Theo owner/policy |
| Reconcile worker | Service + reconcile | Internal reconcile | ALLOW nếu client approved |
| Reconcile worker | Service + reconcile | GET user order | DENY |
| Alice user token | User read/write | Internal reconcile | DENY |
| Carol | Tenant B + write | POST with tenant A in body | Không tạo order tenant A |
| Alice | Scope read + spoofed admin header | DELETE A-101 | DENY |
| Alice | Read + query owner=bob | GET list | Chỉ bản ghi Alice |
| Any | Token revoked but cached within TTL | Any protected API | Theo revocation SLA đã duyệt |
| Any | Expired cache + AS outage | Any protected API | DENY |
| Any | DPoP-bound token without proof | Any bound endpoint | DENY |
| Any | mTLS-bound token with wrong cert | Any bound endpoint | DENY |

Có thể biến bảng thành JUnit `@ParameterizedTest`/`@MethodSource`, nhưng cần bảo đảm test data và assertions **đúng tầng**. Không ép tất cả invalid-token tests qua `opaqueToken()` vì helper này tạo Authentication đã xác thực sẵn.

## 44. Test parameterized: tránh trùng lặp nhưng vẫn rõ nguyên nhân

Một cấu trúc JUnit:

```java
record PermissionCase(
    String subject,
    String tenant,
    String[] scopes,
    String orderId,
    int expectedStatus
) {}

static Stream<PermissionCase> readCases() {
    return Stream.of(
        new PermissionCase(
            "alice-orders", "tenant-A",
            new String[]{"orders:read"}, "A-101", 200),
        new PermissionCase(
            "bob-orders", "tenant-A",
            new String[]{"orders:read"}, "A-101", 403),
        new PermissionCase(
            "carol-orders", "tenant-B",
            new String[]{"orders:read"}, "A-101", 403)
    );
}

@ParameterizedTest
@MethodSource("readCases")
void enforcesOwnerAndTenant(PermissionCase c) throws Exception {
    mvc.perform(get("/api/orders/" + c.orderId())
            .with(TestCallers.user(
                c.subject(), c.tenant(), c.scopes())))
        .andExpect(status().is(c.expectedStatus()));
}
```

Đây là snippet minh họa; cần class test, imports và database fixtures. Với policy dùng 404 để ẩn object, thay expected status phù hợp.

Ưu điểm là matrix dễ mở rộng; nhược điểm là không thấy trực tiếp lý do khi một row fail. Nên thêm **mô tả case** và test riêng cho những điều kiện khó như AS outage, race/TOCTOU, no-side-effect hoặc DPoP binding.

## 45. Kiểm thử không rò quyền qua cache và hệ thống phụ

Một request bị deny ở controller chưa chắc hệ thống hoàn toàn an toàn nếu dữ liệu xuất hiện ở nơi khác:

- Response caching CDN trả body của Alice cho Bob.
- Search index chưa lọc tenant.
- GraphQL resolver bypass method security.
- Export job dùng query global không ràng buộc owner.
- Event consumer tin `sub` từ payload không được xác thực.
- Debug/Actuator endpoint phơi bày Authentication attributes.
- Metrics/logs dùng principal ID hoặc raw token làm label.
- File download endpoint chỉ kiểm ID tệp, không kiểm owner order.

Các integration tests nên kiểm **các entrypoints thay thế** đến cùng resource. Cùng một policy dùng cho REST đọc, export, download, batch và downstream worker sẽ giảm nguy cơ “một con đường quên kiểm”.

Với cache HTTP chứa dữ liệu người dùng, test `Cache-Control` và variation key đúng authentication/tenant; không cache body dữ liệu nhạy cảm như public response.

## 46. Test quyền trong WebFlux và reactive principal

Trong WebFlux, khái niệm scope và principal tương tự nhưng hạ tầng khác:

| Servlet | Reactive |
| --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `opaqueToken()` RequestPostProcessor | `mockOpaqueToken()` reactive test configurer |
| `SecurityContextHolder` request thread | Reactor security context |

Ví dụ cấu trúc WebFlux test:

```java
webTestClient.mutateWith(
        SecurityMockServerConfigurers.mockOpaqueToken()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))
    )
    .get()
    .uri("/api/orders/A-101")
    .exchange()
    .expectStatus().isOk();
```

Đây là ví dụ theo Spring Security reactive test support; cần đúng imports và `SecurityWebFilterChain` test context. Giống Servlet `opaqueToken()`, mock reactive token **không tự chứng minh HTTP introspection với AS**.

Test riêng `Mono.error`/timeout, Reactor context propagation và business ACL để không lẫn principal giữa các subscriber/requests.

## 47. Checklist kiểm thử quyền trước production

### Xác thực token và binding

- [ ] Kiểm đường không token, token invalid/inactive/revoked và AS outage.
- [ ] Test caller AS credential sai không dẫn tới fail-open.
- [ ] Audience/issuer/tenant khác bị từ chối.
- [ ] `exp`/`nbf`/revocation cache theo trust contract.
- [ ] Token sender-constrained có proof/certificate test khi áp dụng.
- [ ] Chỉ test Bearer header qua filter thật mới chứng minh integration; `opaqueToken()` chỉ dành cho authorization simulation.

### Principal và authorities

- [ ] Test scope → `SCOPE_` authorities đúng.
- [ ] Test read-only không được write/delete.
- [ ] Test role hierarchy/OR/AND có negative cases.
- [ ] Test missing/sai kiểu `sub`/`tenant_id` fail closed khi endpoint yêu cầu.
- [ ] Test user token vs service token không lẫn quyền.
- [ ] Test không tin `X-Role`/`X-User-Id`/query identity từ client.

### HTTP, method và dữ liệu

- [ ] Test GET/POST/PATCH/DELETE riêng, đúng matcher order.
- [ ] Test `@EnableMethodSecurity` và proxy wiring.
- [ ] Test các đường self-invocation, batch, jobs và export.
- [ ] Test owner mismatch cùng tenant và cross-tenant.
- [ ] Test list/search/pagination count không rò dữ liệu.
- [ ] Test `@PostAuthorize` chỉ dùng phù hợp, write denial không side effect.
- [ ] Test race/TOCTOU và conditional DB updates nếu nghiệp vụ yêu cầu.
- [ ] Test CSRF/CORS không che mờ phép kiểm scope.
- [ ] Test policy 403/404 nhất quán, không rò danh tính người khác.

### Runtime, privacy và regression

- [ ] Cache phân vùng đúng issuer/RS/tenant, TTL và revoke SLO.
- [ ] Denied requests không tạo DB rows, outbox events, webhook hoặc job ngoài quyền.
- [ ] SecurityContext không leak giữa requests/reactive subscribers.
- [ ] Logs/metrics/response không chứa token/secret/PII ngoài chính sách.
- [ ] Có integration test AS HTTP stub và staging E2E khi cần.
- [ ] Suite phát hiện được khi bỏ một permission check bằng mutation tests/review.
- [ ] Không dùng production token/secret trong fixtures.

## 48. Câu hỏi tự kiểm tra

**1. Kiểm thử quyền khác gì kiểm thử token hợp lệ?**  
Token hợp lệ chỉ chứng minh authentication; quyền còn phụ thuộc audience, scope, principal, tenant, owner và nghiệp vụ.

**2. `active:true` có đủ đọc mọi order không?**  
Không. Cần `SCOPE_orders:read`, đúng audience/issuer và owner/tenant/ACL.

**3. Vì sao Alice đọc order của Bob dù cùng tenant phải bị từ chối?**  
Vì owner-level authorization độc lập với tenant và scope.

**4. `@WithMockUser` có tạo OAuth2AuthenticatedPrincipal mặc định không?**  
Không. Thông thường nó tạo `UsernamePasswordAuthenticationToken`/`UserDetails`.

**5. `opaqueToken()` trong MockMvc có thật sự gọi AS introspection không?**  
Không. Nó đưa Authentication giả vào test request.

**6. Test nào chứng minh Spring gọi introspection từ Bearer header?**  
MockMvc gửi `Authorization: Bearer T` và verify mock `OpaqueTokenIntrospector`; hoặc HTTP AS stub để kiểm RFC 7662.

**7. Vì sao test 403 từ POST đôi khi chưa chứng minh scope check?**  
Nó có thể do thiếu CSRF token, sai route hoặc validation trước khi scope rule chạy.

**8. `hasRole("ADMIN")` có giống `hasAuthority("SCOPE_orders:read")` không?**  
Không. Role thường dùng `ROLE_`; scope của OAuth2 thường dùng `SCOPE_`.

**9. Khi `@PreAuthorize` được gọi nội bộ qua `this`, có điều gì cần kiểm?**  
Proxy-based method security có thể không intercept self-invocation; cần test entrypoint thực.

**10. Vì sao `@PostAuthorize` nguy hiểm với thao tác ghi?**  
Vì code có thể thực hiện side effect trước khi quyền được kiểm.

**11. Chỉ assert HTTP 403 cho DELETE trái quyền có đủ không?**  
Không. Phải assert bản ghi vẫn tồn tại, không có outbox event/webhook/job phát sinh.

**12. Tại sao list API cần kiểm `totalElements` và pagination?**  
Vì metadata đếm có thể tiết lộ tài nguyên ngoài quyền dù body đã được lọc.

**13. Token Billing có cùng `sub` và scope tương tự Orders được dùng ở Orders không?**  
Không. Audience/resource binding phải đúng RS.

**14. Có được lấy tenant từ `X-Tenant-Id` client tự khai để cấp quyền không?**  
Không nếu đó không phải header có trust boundary đáng tin đã xác thực.

**15. Machine token có `client_id` có thể tự dùng ở endpoint user-only không?**  
Không. Phải có policy principal kind và grant/identity contract rõ.

**16. AS timeout có thể tạm coi token hợp lệ không?**  
Không. RS phải fail closed, trừ khi có cache còn hợp lệ theo policy đã được thiết kế.

**17. Vì sao dùng Clock giả để test revocation/cache TTL?**  
Để kiểm ranh giới thời gian chính xác, nhanh và tránh flaky tests do `Thread.sleep`.

**18. Khi owner chuyển trong lúc request đang xử lý, cần test điều gì?**  
Rủi ro TOCTOU; update có điều kiện/transaction phải không cho user cũ ghi sau khi mất quyền.

**19. Mutation testing có thể tìm lỗi gì trong permission suite?**  
Nếu bỏ tenant/owner/scope check mà tests vẫn xanh, suite thiếu khả năng phát hiện bypass.

**20. Tiêu chí thành công của kiểm thử quyền là gì?**  
**Người đúng được làm đúng việc trên đúng tài nguyên; mọi chủ thể khác bị từ chối trước side effects, không rò dữ liệu và không fail open khi không thể xác minh.**

## 49. Tài liệu tham khảo

- [Spring Security — Servlet Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `AuthorizationManager`, authorities và policy decisions.
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests`, matchers, deny/allow policies.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `@PreFilter` và `@PostFilter`.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, authorities, principal/attribute injection và giới hạn test.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithSecurityContext`/security-context factories.
- [Spring Security — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `@WithMockUser`, RequestPostProcessor và SecurityContext.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RFC 7662 introspection, `SCOPE_` mapping, Authentication principal.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): HTTP Bearer extraction và transport.
- [Spring Security — Reactive Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOpaqueToken()` và WebFlux test utilities.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, revocation, privacy và caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP `401`/`403` và `WWW-Authenticate`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): scope, audience, token replay/credential security.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience binding.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): grant/token lifecycle.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender constraint proof verification.
- [RFC 8705 — OAuth mTLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender binding.
- [OWASP API Security 2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): BOLA/IDOR và đối tượng trong API.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, kiểm thử authorization.
- [OWASP Testing Guide — Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/): phương pháp kiểm thử quyền, IDOR, privilege escalation.

> **Ghi nhớ:** **Kiểm thử quyền không dừng ở `active:true` hay HTTP 200.** Hãy kiểm đủ tầng: **opaque token được xác thực → issuer/audience đúng → scope/authority đúng → user/service principal hợp lệ → tenant/owner/ACL đúng → không side effect khi deny**. Spring Security Test `opaqueToken()` phù hợp mô phỏng principal/authorities; **Bearer header + mock introspector** kiểm đường filter/provider; **HTTP AS stub** kiểm RFC 7662 thật. Test cả người dùng đúng và người dùng sai, cùng tenant và khác tenant, GET/POST/PATCH/DELETE, list/bulk/export, lỗi AS, cache/revocation, self-invocation và TOCTOU. **Một hệ thống bảo mật tốt là hệ thống chứng minh được rằng request trái quyền không thể lấy dữ liệu hoặc gây thay đổi — kể cả khi token hợp lệ.**
