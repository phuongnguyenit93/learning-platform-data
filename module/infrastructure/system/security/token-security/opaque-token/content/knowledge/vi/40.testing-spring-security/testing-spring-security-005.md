# Test method security trong Spring Security với OAuth 2.0 opaque token: từ `@PreAuthorize` đến kiểm chứng ACL và introspection

**Method security** là lớp kiểm soát quyền tại ranh giới gọi phương thức Java, thường ở **service/application layer**. Trong hệ thống OAuth 2.0 sử dụng **opaque access token**, Resource Server (RS) có thể xác minh token qua **RFC 7662 introspection**, tạo `Authentication` cùng authorities như `SCOPE_orders:read`, rồi Spring Security kiểm `@PreAuthorize`, `@PostAuthorize` hoặc bộ lọc kết quả tại từng lời gọi business method. Một HTTP request đã được xác thực **không** đồng nghĩa caller được phép thực hiện mọi nghiệp vụ.

Bài này thuộc chương **Testing Spring Security**, đề mục **Test method security**, của module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. Toàn module giúp phân biệt opaque token với JWT, hiểu Resource Server xác minh qua introspection, quản lý scope, audience, expiration, revocation, caching và thiết kế chịu lỗi. Bài tập trung **kiểm thử quyền ở phương thức** và **đưa bằng chứng rằng kiểm soát quyền thực sự chạy**, không chỉ dựng mock principal hoặc nhận HTTP 403.

> **Bất biến:** Một method test đạt khi **đúng người/đúng workload, đúng token authority, đúng resource/tenant, đúng hành động** được phép; sai bất kỳ điều kiện bắt buộc nào thì phương thức hoặc side effect bị chặn. Nhưng **`@WithMockUser` hoặc `MockMvc.opaqueToken()` không chứng minh opaque token đã được AS introspect, chưa hết hạn hay đúng audience**: đó phải là một lớp integration test riêng. Test phải biết mình **đang chứng minh điều gì**.

**Phạm vi:** Spring Security Servlet stack với Spring Test, JUnit Jupiter, Mockito và các kỹ thuật method-security phổ biến. Các snippets giả định Spring Security 6+, Java 17+ và cần điều chỉnh theo BOM/cấu hình thật. Một số đoạn là **pseudocode được ghi rõ**; không có quyền đọc thêm source files hoặc chạy Gradle trong nhiệm vụ viết kiến thức này. Khi framework thay đổi, kiểm docs/API và regression tests trước khi dùng production.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **method security** khác HTTP filter authorization và OAuth token validation.
2. Biết bật `@EnableMethodSecurity` và lý do **bean/proxy** quan trọng trong test.
3. Dùng `@WithMockUser(authorities={"SCOPE_orders:read"})` để kiểm quyền scope trong một Spring test context.
4. Phân biệt `roles`/`ROLE_` với `authorities`/`SCOPE_`; tránh test giả tạo cấp quá quyền.
5. Tạo một **OAuth2 principal fixture** khi method expression đọc `principal.attributes["tenant_id"]` hoặc `client_id`.
6. Kiểm `@PreAuthorize`, `@PostAuthorize`, `@PreFilter` và `@PostFilter` theo threat model, nêu hạn chế của mỗi annotation.
7. Test permission beans/ABAC/ACL, owner, tenant isolation và trạng thái object.
8. Kiểm denial **không gọi repository, không gửi message và không commit side effect**.
9. Nhận biết self-invocation, private/final methods, transaction/proxy boundary và async context propagation gây bypass.
10. Thiết kế chuỗi test từ **unit policy** đến **method AOP integration**, **MockMvc scope test** và **raw Bearer → AS stub**.
11. Kiểm multi-resource audience, revocation/cache TTL, AS timeout và sender-bound token không bị bỏ qua.
12. Dùng parameterized/security matrix, fail-closed tests và telemetry redaction để đưa bằng chứng bảo mật.

## 2. Bối cảnh: Orders API nhận opaque Bearer token

Client gửi:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

RS gọi Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

AS có thể trả dữ liệu minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-842",
  "client_id": "web-bff",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a",
  "exp": 1924992000
}
```

Các trường `aud`, `iss`, `tenant_id` có thể không được AS cung cấp theo mọi profile RFC 7662; **nếu ứng dụng yêu cầu chúng, phải có hợp đồng AS–RS và validator tương ứng**. Trường `exp` minh họa phải được đặt **ở tương lai so với Clock của test** khi mô phỏng token active.

RS xác thực bằng introspection, mapping `scope=orders:read` sang `SCOPE_orders:read`, rồi service có thể yêu cầu:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    return orderRepository.findById(orderId);
}
```

Đoạn này **chưa đủ** để bảo vệ dữ liệu tenant/owner. Method test phải làm rõ kiểm scope, tenant và ACL được thực thi ở đâu.

## 3. Kiến trúc nhiều lớp: test nào chứng minh được gì?

```mermaid
flowchart TD
    C["Client raw opaque Bearer token"] --> F["BearerTokenAuthenticationFilter"]
    F --> I["OpaqueTokenIntrospector + trusted AS"]
    I --> T{"active, issuer, audience, expiry valid?"}
    T -- "No/unknown" --> X["DENY: no authentication"]
    T -- "Yes" --> A["BearerTokenAuthentication + SCOPE authorities"]
    A --> H["HTTP authorization: route/method rules"]
    H --> P["Spring AOP Method Security Proxy"]
    P --> PRE["@PreAuthorize / permission bean"]
    PRE --> S["Business service + repository"]
    S --> POST["@PostAuthorize / @PostFilter when configured"]
    POST --> R["Only authorized response"]
```

| Loại test | Có Spring method proxy? | Gọi AS? | Chứng minh |
|---|---|---|---|
| Pure unit test permission function | Không cần | Không | Quy tắc domain/ABAC thuần |
| `@WithMockUser` + `@EnableMethodSecurity` + injected bean | **Có nếu wiring đúng** | Không | AOP expression, authorities, denial |
| `@WithSecurityContext` custom `BearerTokenAuthentication` | **Có** | Không | Principal attributes và method policy |
| `MockMvc` + `opaqueToken()` | Có thể nếu gọi qua service bean | **Không** | HTTP/Service authorization với mock authentication |
| Raw `Authorization: Bearer` + mocked `OpaqueTokenIntrospector` wired vào chain | Có | Stub delegate, **không HTTP AS thực** | Filter-to-method wiring và denial |
| Raw Bearer + AS HTTP stub/real test AS | Có | **Có** | RFC 7662 parsing, scope mapping, HTTP + method enforcement |
| Full E2E với AS, cache, DB, gateway | Có | Có/verified cache | Audience/expiry/revocation/ACL và consistency |

**Không thay thế một loại bằng loại khác.** Nếu dùng `@WithMockUser` mà báo rằng “token revoked bị từ chối” thì test đó không hề kiểm tra điều này. Ngược lại raw Bearer test có thể qua introspection nhưng vẫn bỏ qua object ACL nếu method security chưa bật.

## 4. `@EnableMethodSecurity` và cơ chế proxy/AOP

Spring Security hỗ trợ method authorization bằng annotations như:

- `@PreAuthorize`: quyết định trước khi gọi method.
- `@PostAuthorize`: quyết định **sau** khi method trả kết quả.
- `@PreFilter`: lọc argument collections/arrays/maps/streams theo profile được hỗ trợ.
- `@PostFilter`: lọc collection/map/stream kết quả theo expression.
- `@Secured`: chỉ hoạt động khi được bật qua `securedEnabled=true`.
- `@RolesAllowed`: chỉ hoạt động khi bật `jsr250Enabled=true` và có dependency/namespace JSR-250 phù hợp.

Cấu hình:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity // prePostEnabled defaults to true
public class MethodSecurityConfiguration {
}
```

**Không nên** vừa dùng `@EnableGlobalMethodSecurity` legacy vừa dùng `@EnableMethodSecurity` một cách mù quáng. Spring Security 6 sử dụng AuthorizationManager-based method interceptors; cách cấu hình/ưu tiên annotations cần theo BOM.

### Proxy boundary

```text
Caller --> Spring-managed proxy --> method authorization interceptor
                              --> target method

Caller --> new Service() (not managed/proxied)
       --> target method directly
       --> NO method-security advice
```

**Nếu test tự `new OrderService()` rồi gọi method, annotation `@PreAuthorize` không có tác dụng!** Điều đó có thể khiến cả positive lẫn negative tests sai. Test security phải lấy **bean qua Spring context**, gọi từ một caller nằm ngoài chính object, và kiểm thực tế advice chạy.

## 5. Anti-pattern: test trực tiếp target không qua proxy

```java
@Test
void thisDoesNotTestSpringMethodSecurity() {
    OrderService service = new OrderService(orderRepository);

    service.readOrder("42"); // Calls raw Java object, not Spring AOP proxy.
}
```

Một `@PreAuthorize` đặt trên `readOrder` chỉ là metadata nếu không có method interceptor được áp. Không thể kết luận “security pass” khi method được gọi vì test đã tránh toàn bộ security AOP.

### Kiểm proxy tại test context

```java
import org.springframework.aop.support.AopUtils;

assertThat(AopUtils.isAopProxy(orderService)).isTrue();
```

**Lưu ý:** AOP proxy assertion là tín hiệu hữu ích, **không tự chứng minh** chính proxy đó có method security advice đúng. Phải có test âm: token/principal thiếu scope → exception và **không có side effect**.

## 6. Scope authorities: `roles` không giống `authorities`

Spring Security Resource Server với opaque token thường map scope thành:

```text
scope = orders:read -> GrantedAuthority("SCOPE_orders:read")
scope = orders:write -> GrantedAuthority("SCOPE_orders:write")
```

`@WithMockUser` có hai cách cấp authority:

```java
// ĐÚNG: cấp literal authority tương ứng access token scope.
@WithMockUser(
    username = "user-842",
    authorities = {"SCOPE_orders:read"}
)

// KHÁC NGHĨA: roles sẽ tạo ROLE_...
@WithMockUser(
    username = "user-842",
    roles = {"ADMIN"}
)
// grants ROLE_ADMIN, not SCOPE_orders:read
```

**Không giả định `@WithMockUser(roles={"orders:read"})` tương đương `SCOPE_orders:read`.** Nó tạo `ROLE_orders:read` theo role prefix mặc định. Trong Spring Security Test, khi khai báo `authorities`, tránh đồng thời dùng `roles` như hai nguồn cấp quyền cùng lúc vì API có ràng buộc/hành vi riêng.

### Assertion quan trọng

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(String id) { ... }
```

Test:

```text
SCOPE_orders:read -> allowed (subject to object ACL)
SCOPE_orders:write only -> DENIED
ROLE_ADMIN only -> DENIED unless explicit additional policy
SCOPE_billing:read only -> DENIED
no Authentication -> DENIED
```

## 7. Test method service tối giản: `@WithMockUser`

Giả sử có Spring-managed service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrdersService {

    private final OrdersRepository repository;

    public OrdersService(OrdersRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto read(String orderId) {
        return repository.findRequired(orderId);
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void create(CreateOrderCommand command) {
        repository.save(command);
    }
}
```

`OrdersRepository`, `OrderDto` và `CreateOrderCommand` là **domain interfaces/classes minh họa**; method security cần `@EnableMethodSecurity`.

Test context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest
class OrdersServiceSecurityTest {

    @Autowired OrdersService orders;

    @Test
    @WithMockUser(authorities = "SCOPE_orders:read")
    void readScopeCanCallReadMethod() {
        OrderDto result = orders.read("order-42");
        assertThat(result).isNotNull();
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders:write")
    void writeOnlyDoesNotGrantRead() {
        assertThatThrownBy(() -> orders.read("order-42"))
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

**Cần fixture repository** trả order mẫu để positive test chạy; nếu DB trống và `findRequired` ném NotFound, test không chứng minh security lỗi. Test negative nên bổ sung `verify(repository, never()).findRequired(...)` để khẳng định method không chạy.

### Test principal giả khác Bearer principal thật

`@WithMockUser` tạo `UsernamePasswordAuthenticationToken` / user-like principal. Nếu production expression cần `authentication.principal.attributes['tenant_id']` hoặc `client_id`, nó có thể **không hoạt động với @WithMockUser**. Dùng custom `@WithSecurityContext` để tạo `BearerTokenAuthentication` fixture, hoặc qua `MockMvc.opaqueToken()` / raw Bearer integration test.

## 8. Tách policy function để test thuần mà không bỏ test AOP

Thay vì viết một expression dài, đặt domain authorization vào bean:

```java
@Component("orderPolicy")
public class OrderPolicy {

    private final OrdersAclRepository acl;

    public OrderPolicy(OrdersAclRepository acl) {
        this.acl = acl;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (auth == null || !auth.isAuthenticated()) {
            return false;
        }
        if (!hasAuthority(auth, "SCOPE_orders:read")) {
            return false;
        }
        Caller caller = callerFromVerifiedAuthentication(auth);
        return acl.canRead(
            caller.issuer(),
            caller.tenantId(),
            caller.subject(),
            orderId
        );
    }

    private static boolean hasAuthority(
        Authentication auth, String required
    ) {
        return auth.getAuthorities().stream()
            .anyMatch(a -> required.equals(a.getAuthority()));
    }

    private static Caller callerFromVerifiedAuthentication(
        Authentication auth
    ) {
        // Application adapter; must type-check principal and claims.
        throw new UnsupportedOperationException(
            "Implement verified principal to Caller mapping");
    }
}
```

`Caller`, `OrdersAclRepository` và `callerFromVerifiedAuthentication` là application-defined placeholders. Mẫu chỉ minh họa responsibility boundary, **chưa runnable** và không tự chứng minh token là verified. Trong production, caller adapter phải bảo đảm Authentication được tạo từ trusted RS pipeline, AS issuer/audience/tenant checks và actor type chính xác.

Method:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(String orderId) {
    return repository.findRequired(orderId);
}
```

**Tách hai lớp kiểm thử:**

- **Policy unit tests:** scope, tenant/ACL, issuer/actor context, object id, role rules, bằng fake repo.
- **Method AOP tests:** injected proxied service, expression resolves bean/argument, denial chặn method, không bypass.

Không mock `OrderPolicy` trả `true` ở **mọi** test rồi tuyên bố tenant ACL đã được kiểm.

## 9. SpEL `#orderId` phải được bind đúng trong test và production

`@PreAuthorize` dùng Spring Expression Language (SpEL). Expression có thể tham chiếu method parameters bằng tên:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(String orderId) { ... }
```

Để bind `orderId` ổn định:

- Compile với Java parameter metadata `-parameters` qua build configuration.
- Hoặc dùng `@P("orderId")` của Spring Security trên parameter theo API version.
- Kiểm lỗi runtime khi parameter name không được expose do build compiler configuration.
- Tránh dựa vào `#p0`/`#a0` nếu refactor làm thay đổi vị trí parameters mà không update expression.
- Không lấy `orderId`/tenant từ untrusted user input để **quyết định quyền** nếu chưa kiểm resource ownership.

Ví dụ:

```java
import org.springframework.security.access.method.P;

@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(
    @P("orderId") String orderId
) {
    return repository.findRequired(orderId);
}
```

**Test âm nên chứng minh expression đọc đúng `orderId`**, ví dụ scope read hợp lệ nhưng ACL deny `order-99` → method bị chặn. Nếu expression parameter binding lỗi, hãy sửa build annotation/SpEL, **không bỏ permission check** để “fix”.

## 10. Kiểm ACL: không được chỉ dựa `orders:read`

Một user thuộc tenant A có token:

```text
issuer=https://auth.example.com
sub=user-842
aud=orders-api
tenant_id=tenant-a
scope=orders:read
```

Order:

```text
id=order-42
tenant_id=tenant-b
owner=user-901
visibility=private
```

Token **đủ scope** nhưng **không thuộc tenant của Order**. Test phải deny ngay cả khi `@WithMockUser(authorities="SCOPE_orders:read")` positive.

### Ma trận ACL tối thiểu

| Subject | Token tenant | Target tenant | Scope | ACL | Expected |
|---|---|---|---|---|---|
| User A | A | A | orders:read | Owner/readable | Allow |
| User A | A | A | orders:read | Not owner / no sharing | Deny |
| User A | A | B | orders:read | Irrelevant | Deny |
| User A | A | A | orders:write | Read path | Deny unless read granted |
| Admin A | A | B | orders:read | Admin in A only | Deny |
| Machine worker | A | A | orders:read | Client not allowed | Deny |
| User with expired token | A | A | orders:read | Owner | Deny at authentication layer |

**Ranh giới:** `@WithMockUser` không mang tenant/issuer attributes theo OAuth; dùng fixture Bearer-like chính xác khi test các điều kiện này.

## 11. Negative test phải chứng minh **không có side effect**

Một HTTP 403 chưa chứng minh phương thức protected không chạy. Một `@PostAuthorize` có thể chặn **sau** khi service đã cập nhật database hoặc gửi event.

Các assertion:

```java
@Test
@WithMockUser(authorities = "SCOPE_orders:read")
void noWriteScopeMeansSaveNeverRuns() {
    CreateOrderCommand command = fixtureCommand();

    assertThatThrownBy(() -> orders.create(command))
        .isInstanceOf(AccessDeniedException.class);

    verify(repository, never()).save(any());
    verify(eventPublisher, never()).publish(any());
}
```

**Ví dụ này giả định `repository`/`eventPublisher` là Mockito mocks được inject vào Spring bean proxied**, không phải mỗi test tự mock `OrdersService` (mock method service thì có thể bỏ qua AOP). `fixtureCommand()` là test fixture, phải tạo phù hợp.

### Nên kiểm thêm

- Transaction chưa commit.
- Cache không bị ghi vào unauthorized resource key.
- Message/notification/job không được publish.
- Query sensitive data không chạy nếu policy yêu cầu deny trước I/O.
- Không tạo audit record chứa PII/cross-tenant data do error path.
- Database không thay đổi dù exception bị catch/translate bởi controller.

**Từ chối phải được thực thi trước tác dụng phụ**, đặc biệt với write/admin/payment operations.

## 12. `@PreAuthorize`: deny trước method body

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:write')"
    + " and @tenantAccess.isMember(authentication, #tenantId)"
)
public void cancelOrder(String tenantId, String orderId) {
    repository.cancel(tenantId, orderId);
}
```

**Test quan trọng:**

1. Thiếu `SCOPE_orders:write` → denied, repository không được gọi.
2. Scope đúng, tenant wrong → denied, repository không được gọi.
3. Scope đúng, tenant đúng, `orderId` không thuộc owner → cần object ACL trong policy/domain, không cho qua chỉ nhờ tenant.
4. Chính sách chấp nhận user/workload type cụ thể: không tự cấp permission cho M2M token có cùng scope nếu nghiệp vụ không cho.
5. Exception từ `tenantAccess` được xử lý fail-closed, không biến thành `true` trong catch-all.
6. Nếu `cancelOrder` được gọi từ method khác **cùng bean** qua `this.cancelOrder(...)`, proxy có thể bị bypass (xem mục về self-invocation).

### Cẩn thận với short-circuit

SpEL `and` short-circuit có thể tránh membership lookup khi scope không có; đó là tối ưu hợp lý. Nhưng test không nên giả “policy gọi repository mọi lúc”. Điều cần xác nhận là kết quả **deny đúng** và **không có effect**.

## 13. `@PostAuthorize`: trả kết quả rồi mới kiểm

Một số policy cần data trả về mới biết có quyền:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@PostAuthorize("@orderPolicy.canViewReturn(authentication, returnObject)")
public OrderDto getOrder(String orderId) {
    return repository.findRequired(orderId);
}
```

Ví dụ policy có thể xem `returnObject.tenantId`, `returnObject.ownerId` hoặc một data classification. Tuy nhiên:

- `@PostAuthorize` chạy **sau method body**, nên repository read đã thực hiện.
- Nó có thể ngăn đối tượng được trả ra tới caller, nhưng không sửa được **side effect đã xảy ra**.
- Nếu method cập nhật dữ liệu hoặc gửi message trước return, deny hậu kiểm không bảo đảm rollback của effect ngoài transaction.
- Nếu method trả dữ liệu nhạy cảm vào logs/cache trước khi authorization, error 403 vẫn có thể có leakage nội bộ.
- Không dùng `@PostAuthorize` đơn lẻ cho write/money transfer.
- Với object không tồn tại/return null, policy phải có xử lý nhất quán, không NPE/SpEL leakage.

### Test đúng

```text
Given authenticated subject with SCOPE_orders:read
And Order 42 belongs to other tenant
When calling proxied service.getOrder("42")
Then:
  call is denied by @PostAuthorize
  OrderDto is NOT returned to caller
  no unauthorized side effects
  sensitive Order content not logged/serialized
```

**Ưu tiên `@PreAuthorize` + object metadata check trước truy vấn** khi khả thi; dùng `@PostAuthorize` với mục đích rõ và đọc-only method.

## 14. `@PreFilter` và `@PostFilter` cho collection: tránh lộ qua list

Ví dụ một method nhận danh sách IDs từ caller:

```java
@PreFilter(
    value = "@orderPolicy.canOperate(authentication, filterObject)",
    filterTarget = "orderIds"
)
public void updateAllowedOrders(List<String> orderIds) {
    orderRepository.updateMany(orderIds);
}
```

`@PreFilter` lọc collection arguments, nhưng **không đảm bảo** update một tập rỗng là thành công có ý nghĩa: nghiệp vụ có thể muốn **reject toàn bộ request** khi bất kỳ ID trái quyền, thay vì âm thầm bỏ qua phần tử.

Ví dụ danh sách kết quả:

```java
@PostFilter("@orderPolicy.canViewReturn(authentication, filterObject)")
public List<OrderDto> listOrders() {
    return orderRepository.findCandidateOrders();
}
```

**Nguy cơ:**

- Query đã đọc nhiều records ngoài quyền trước khi filter; có thể tăng memory/PII exposure.
- Pagination/count/totalPages tính từ kết quả chưa lọc có thể **lộ số lượng records**.
- `Page<T>` có semantics khác `List<T>`; `@PostFilter` không phải giải pháp pagination/tenant isolation tự động.
- Nested objects/relations có thể chứa dữ liệu cấm, dù top-level record được phép.
- Với reactive/streaming responses, materialization và filter placement phải review riêng.
- Không dùng filter hậu truy vấn để thay **tenant predicate, RLS/ACL** của database.

**Test cần assert** đúng items, order, count, pagination metadata, nested data và không có unauthorized records/side effects.

## 15. Vì sao `@WithMockUser` không đủ cho principal của opaque token?

Method expression trong hệ thống opaque token có thể đọc:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
    + "@tenantPolicy.canRead(authentication, #orderId)"
)
public OrderDto readOrder(String orderId) { ... }
```

`tenantPolicy` cần `sub`, `client_id`, `iss`, `tenant_id`, đôi khi `aud` và actor kind. Với `@WithMockUser`, `authentication.principal` thường là `UserDetails`, **không phải `OAuth2AuthenticatedPrincipal`**. Test có thể:

- Ném lỗi cast/class mismatch dù production flow đúng.
- Vô tình dùng `username` như `sub`, làm mất issuer context.
- Mock toàn bộ permission bean và không test mapping principal thật.
- Không phát hiện thiếu `tenant_id`/`aud`.
- Gán role admin không tương đương scope access token.

### Cần hai loại fixture

1. **Fixture đơn giản** dùng `@WithMockUser` khi expression chỉ kiểm `hasAuthority`/`hasRole`.
2. **Fixture Bearer-like** có `BearerTokenAuthentication`/`OAuth2AuthenticatedPrincipal`, khi expression đọc OAuth attributes hoặc test integration với method policy.

Không dùng Bearer-like fixture để tuyên bố AS đã chứng thực claims. **Fixture tự tạo là dữ liệu tin cậy giả định**; AS contract vẫn phải được kiểm ở integration tests.

## 16. Tạo `BearerTokenAuthentication` fixture với attributes rõ ràng

Spring Security Resource Server có `BearerTokenAuthentication`, một `Authentication` chứa token và principal. Mẫu test-only builder:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

public final class MockOpaqueAuthentications {

    private MockOpaqueAuthentications() {}

    public static Authentication userInTenantA(
        String... scopeAuthorities
    ) {
        var authorities = java.util.Arrays.stream(scopeAuthorities)
            .map(SimpleGrantedAuthority::new)
            .toList();

        Instant now = Instant.now();
        Map<String, Object> claims = Map.of(
            "sub", "user-842",
            "iss", "https://auth.example.com",
            "aud", List.of("orders-api"),
            "client_id", "web-bff",
            "tenant_id", "tenant-a",
            "exp", now.plusSeconds(300)
        );

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-842", claims, authorities
        );

        var accessToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "synthetic-opaque-token-not-valid-at-any-as",
            now,
            now.plusSeconds(300)
        );

        return new BearerTokenAuthentication(
            principal, accessToken, authorities
        );
    }
}
```

**Giải thích:**

- `DefaultOAuth2AuthenticatedPrincipal` cung cấp attributes đúng kiểu cho domain policy.
- `SimpleGrantedAuthority("SCOPE_orders:read")` tương đương authority đã được mapping từ `scope`, **nhưng mapping này là test fixture tự cấp**, không chứng minh AS response.
- `OAuth2AccessToken` ở đây là synthetic và tồn tại chỉ trong JVM test. Đừng log, export hay dùng fixture này làm credentials production.
- Claims `exp` lấy từ `Instant.now()` để fixture còn hạn, nhưng **method security không tự kiểm `exp`** chỉ vì field tồn tại.
- `BearerTokenAuthentication` giúp test adapter đọc principal type gần production hơn `@WithMockUser`.
- Nếu project dùng custom principal converter/authority mapper, test cả fixture thật đi qua converter; không hard-code giả định sai.
- `List.of("orders-api")` là intended audience **giả định**, và method test không tự xác minh audience trừ khi service policy có check.

## 17. Dùng `@WithSecurityContext` tạo annotation dành cho opaque token

Để không phải tự set/clear SecurityContext ở mọi test, có thể tạo custom annotation trong **test source set**:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.Target;
import static java.lang.annotation.ElementType.METHOD;
import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

import org.springframework.security.test.context.support.WithSecurityContext;

@Retention(RUNTIME)
@Target({METHOD, TYPE})
@WithSecurityContext(factory = WithMockOpaqueUserFactory.class)
public @interface WithMockOpaqueUser {
    String[] authorities() default {"SCOPE_orders:read"};
}
```

Factory:

```java
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithMockOpaqueUserFactory
        implements WithSecurityContextFactory<WithMockOpaqueUser> {

    @Override
    public SecurityContext createSecurityContext(
        WithMockOpaqueUser annotation
    ) {
        SecurityContext context =
            SecurityContextHolder.createEmptyContext();

        context.setAuthentication(
            MockOpaqueAuthentications.userInTenantA(
                annotation.authorities()
            )
        );
        return context;
    }
}
```

Test:

```java
@Test
@WithMockOpaqueUser(authorities = {"SCOPE_orders:read"})
void tenantAUserCanReadOwnOrder() {
    assertThat(orders.readOrder("a-owned-order")).isNotNull();
}

@Test
@WithMockOpaqueUser(authorities = {"SCOPE_billing:read"})
void billingReadDoesNotGrantOrdersRead() {
    assertThatThrownBy(
        () -> orders.readOrder("a-owned-order")
    ).isInstanceOf(AccessDeniedException.class);
}
```

### Giới hạn

- Custom `@WithSecurityContext` chạy khi có Spring Security Test context/listeners. Với thuần JUnit không có Spring Test extension thì annotation không tự có tác dụng.
- Factory tạo principal giả từ code test: **không introspect AS**.
- Mẫu mặc định tenant A; nếu cần tenant B/subject/workload, mở annotation parameters **đúng contract** và xây synthetic attributes tương ứng.
- Không dùng fixture `tenant-a` trong negative test tenant B rồi kết luận code production kiểm đúng tenant nếu `orderPolicy` bị mock thành true.
- Kiểm lifecycle của context khi test song song, custom extensions và async execution.

## 18. Test trực tiếp `SecurityContextHolder`: dùng khi thật sự cần

Với parameterized tests, có thể tạo Authentication theo từng trường hợp:

```java
import org.springframework.security.core.context.SecurityContextHolder;

@Test
void explicitContextMustBeCleanedUp() {
    var context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(
        MockOpaqueAuthentications.userInTenantA(
            "SCOPE_orders:read"
        )
    );

    try {
        SecurityContextHolder.setContext(context);
        assertThat(orders.readOrder("a-owned-order"))
            .isNotNull();
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

**Không dùng `SecurityContextHolder.getContext().setAuthentication(...)` rồi quên cleanup.** JUnit có thể chạy nhiều test trên cùng worker thread, dẫn đến test sau **thừa hưởng authority của test trước** và tạo false-positive. Spring Security Test `WithSecurityContextTestExecutionListener` quản lý context cho annotations đúng, nhưng khi bạn **tự set context**, tự đảm bảo test isolation.

### Khi dùng test song song

- Không chia sẻ static mutable `SecurityContext` giữa tests.
- Không bật `MODE_GLOBAL` hoặc `MODE_INHERITABLETHREADLOCAL` để “giúp test pass”.
- Fixture theo mỗi invocation, không reuse Authentication mutable.
- Có regression test khi pipeline JUnit chạy parallel/reused threads.
- Không gán OAuth principal của user A vào thread xử lý job B.

## 19. Parameterized tests: tạo ma trận scope × tenant × ACL

Một method permission decision là ứng cử viên cho `@ParameterizedTest`:

| Case | Scope | Tenant | ACL | Expected |
|---|---|---|---|---|
| A | orders:read | A | owner | Allow |
| B | orders:write only | A | owner | Deny read |
| C | billing:read | A | owner | Deny Orders |
| D | orders:read | B | no membership | Deny |
| E | orders:read | A | not owner | Deny |
| F | none | A | owner | Deny |
| G | orders:read | A | membership revoked | Deny |
| H | orders:read | A | tenant suspended | Deny |

### Pseudocode parameterized JUnit

```java
// PSEUDOCODE: test uses a per-case fake Clock, FakeAclRepository,
// dynamic OAuth2 Authentication fixture and proxied OrdersService.
// A policy denial must not invoke business repository.
@ParameterizedTest
@MethodSource("readCases")
void checksReadPolicy(
    String[] authorities,
    String tenant,
    boolean aclAllows,
    boolean expected
) {
    Authentication auth = fixtureBearerAuth(
        authorities, tenant
    );
    fakeAcl.setAllow(aclAllows);

    try (var ignored = installContextAndRestore(auth)) {
        if (expected) {
            assertThat(orders.readOrder("order-42"))
                .isNotNull();
        } else {
            assertThatThrownBy(
                () -> orders.readOrder("order-42")
            ).isInstanceOf(AccessDeniedException.class);
            verify(businessRepository, never())
                .findRequired(anyString());
        }
    }
}
```

`fixtureBearerAuth`/`installContextAndRestore` là **test helpers phải implement**, không phải APIs built-in. Nếu fake ACL lại được stub `true` cho mọi case, table không chứng minh tenant/owner; cần mô phỏng ACL logic **dựa trên dữ liệu** và xác minh permissions theo method parameter.

### Test scope semantics chính xác

- `orders:read` không tự bao hàm `orders:write`.
- `orders:write` không nhất thiết bao hàm `orders:read`.
- `billing:read` không cấp quyền Orders.
- Authority matching thường **case-sensitive**.
- Role `ROLE_ADMIN` không tự là scope `SCOPE_orders:read`.
- Với chính sách “read or admin”, admin authority phải được xác minh tại **đúng tenant/resource**.

## 20. Unit-test permission bean/PermissionEvaluator và Spring AOP riêng

Nếu policy có cấu trúc:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
    + "@orderAccess.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) { ... }
```

Nên tách:

**Test 1 — Permission logic** (không cần Spring context):

```java
@Test
void tenantAUserCannotReadTenantBOrder() {
    FakeOrdersAclRepo repo = new FakeOrdersAclRepo();
    repo.put("order-b", "tenant-b", "user-b");

    OrderAccess access = new OrderAccess(repo);
    assertThat(access.canRead(
        fixtureAuthentication("user-a", "tenant-a",
            "SCOPE_orders:read"),
        "order-b"
    )).isFalse();
}
```

**Test 2 — AOP wiring** (cần Spring):

```java
@Test
@WithMockOpaqueUser(authorities = {"SCOPE_orders:read"})
void actualProxyRejectsAclDeniedOrder() {
    fakeAcl.deny("a-private-order");

    assertThatThrownBy(
        () -> ordersService.getOrder("a-private-order")
    ).isInstanceOf(AccessDeniedException.class);

    verify(businessRepository, never())
        .findRequired("a-private-order");
}
```

Những fake classes là **mẫu**, cần implementation phù hợp. Mục tiêu là kiểm cả **truth table của policy** lẫn **expression được gọi bởi proxy**.

### `PermissionEvaluator`

Một số ứng dụng dùng `hasPermission(#orderId, 'Order', 'read')` với custom `PermissionEvaluator`. Cần test:

- `targetId`/`targetType` đúng và không ambiguous.
- Permission check dùng trusted principal, không caller header.
- ACL denies khi object không tồn tại/cross-tenant.
- Failure của ACL dependency **không trả true**.
- Cache ACL phân vùng tenant/issuer/resource và có invalidation policy.
- SpEL root/bean/wiring đúng trên proxy.
- Không log owner/tenant internal trong public errors.

## 21. Self-invocation: vì sao `this.securedMethod()` có thể bypass?

```java
@Service
class OrdersService {
    public void processBatch(List<String> ids) {
        // RỦI RO: internal invocation avoids proxy advice.
        for (String id : ids) {
            this.cancelOne(id);
        }
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void cancelOne(String id) {
        repository.cancel(id);
    }
}
```

Trong Spring AOP proxy mode, lời gọi nội bộ qua `this` thường **không đi qua interceptor của proxy**. Nếu `processBatch` được gọi từ controller mà không có policy, caller có thể thực hiện hủy đơn dù `cancelOne` có annotation.

### Test “bẫy” có chủ đích

```text
Given authenticated principal with only SCOPE_orders:read
When calling proxied ordersService.processBatch(["order-42"])
Then operation MUST NOT cancel order
```

Nếu test phát hiện repository.cancel được gọi, **đã phát hiện bypass**. Đừng sửa test để chỉ gọi `ordersService.cancelOne(...)` trực tiếp rồi thấy deny; bug nằm ở đường gọi batch.

### Cách sửa kiến trúc

- Đặt authorization trực tiếp trên **entry-point method `processBatch`** với policy cho cả batch.
- Hoặc tách `cancelOne` sang **Spring bean khác** và inject proxy, không gọi `this`.
- Hoặc dùng programmatic `AuthorizationManager` ở domain boundary có kiểm thử.
- Không dựa vào self-injection vòng bean mà không hiểu lifecycle và proxy.
- Không dùng “AOP works on all private methods” làm giả định.

## 22. Method private/final, visibility và proxy type

`@PreAuthorize` chỉ được thực thi khi method phù hợp với cơ chế interception:

- **Private methods** không thể được Spring proxy advice intercept như public API.
- **Final methods** trên class-based proxies không thể override, thường không được advice.
- **Final classes** có thể không tương thích với CGLIB subclass proxy; interface-based proxies có đặc điểm khác.
- **Interface vs implementation annotations** có semantics phụ thuộc JDK proxy, inheritance và version; cần kiểm trên proxy thật.
- **Non-Spring-managed objects** không được method AOP tự động bao phủ.
- **Self-invocation** có thể bỏ qua proxy dù method public và không final.

### Ví dụ test phải kiểm đường gọi đúng

```text
Controller -> injected IOrderService proxy -> method
                      PASS security expected

Test -> new OrdersService() -> method
                      NOT an AOP test

Service.methodA -> this.methodB (annotated)
                      MAY BYPASS methodB advice
```

**Test không chỉ assert annotation tồn tại bằng reflection**. Phải invoke Spring-managed bean và xác minh negative case không chạy domain code.

## 23. Mockito: mock dependency, không mock chính service bảo vệ

Anti-pattern:

```java
@Mock OrdersService ordersService;

@Test
@WithMockUser(authorities = {"SCOPE_orders:read"})
void fakeTest() {
    when(ordersService.read("order-42"))
        .thenReturn(new OrderDto(...));

    // Nothing checks @PreAuthorize:
    ordersService.read("order-42");
}
```

Mock `OrdersService` thay thế implementation/proxy và thường không có method-security advice. Mockito chỉ đang trả stubbed value.

### Đúng hơn

- Autowire **service bean được proxy**.
- Mock/fake **repository, event publisher, external service, ACL storage** phù hợp để kiểm side effects.
- Với `@MockitoBean` (Spring Framework Test version mới) hoặc `@MockBean` (Spring Boot version cũ), hiểu tool đang replace bean nào; **không replace secured service**.
- Chỉ dùng `@SpyBean`/`@MockitoSpyBean` khi hiểu proxy wrapping, spying method/proxy interplay; tốt hơn verify dependency calls.
- Có ít nhất một negative test mà **controller/service method không được thực thi**.
- Nếu thiếu `@EnableMethodSecurity`, test âm phải **fail** (hoặc assertion security proxy absent) chứ không vô tình pass.

## 24. Transaction boundary và `@PostAuthorize`: kiểm side effect thật

Một protected write:

```java
@Transactional
@PostAuthorize("@policy.canSeeReturn(authentication, returnObject)")
public OrderDto chargeAndReturn(String orderId) {
    paymentGateway.charge(orderId);       // External side effect.
    repository.savePayment(orderId);
    return repository.getOrder(orderId);
}
```

**Nguy hiểm** vì `@PostAuthorize` chạy sau method body. Dù transaction có rollback database trong một số exception/AOP ordering scenarios, **external paymentGateway.charge` không thể undo bằng database rollback**.

### Test cần khẳng định

- User thiếu quyền bị từ chối **trước khi** gọi payment gateway.
- Test Mockito `verify(paymentGateway, never()).charge(...)`.
- Database không commit unauthorized payment.
- Message broker không nhận event.
- Retry/circuit breaker không gọi lại một giao dịch đã có side effect.
- Nếu requirement cần kiểm output, dùng `@PreAuthorize`/domain policy trước write hoặc tách rõ immutable read & post-filter layer.
- Với Spring AOP, order giữa `@Transactional` và method security advice có thể ảnh hưởng rollback/exception; **test transaction commit và external calls trên integration topology**, không dựa vào suy đoán.

**Không giải quyết lỗi bằng cách chỉ sửa exception mapping**. Phải chặn hành động trước khi nó xảy ra.

## 25. Exception types: assert đúng nhưng đừng khóa nhầm version

Khi authenticated principal thiếu authority và method `@PreAuthorize` denies, thường nhận **`AccessDeniedException`** tại caller dùng Spring proxy. Khi không có authentication, class cụ thể có thể là authentication-related exception hoặc access-denied tùy interceptor/config/security context.

### Test nên assert

```java
@Test
@WithMockUser(authorities = {"SCOPE_billing:read"})
void ordersReadIsDenied() {
    assertThatThrownBy(() -> ordersService.read("order-42"))
        .isInstanceOf(AccessDeniedException.class);
}
```

### Với unauthenticated caller

```text
SecurityContextHolder has no Authentication
 -> method should not run
 -> security exception according to configured Spring policy
 -> repository not called
```

Nếu không có auth, test không nhất thiết phải ép `401` — **method invocation thuần Java không trả HTTP**. HTTP status được map tại web/security boundary khác, nơi một authentication exception thường thành 401, còn access denied của authenticated principal thường thành 403.

**Không dùng `assertThrows(Exception.class)` quá rộng**: một NullPointerException trong method/fixture có thể làm test âm pass dù security không hoạt động. Có thể assert `AccessDeniedException` với authenticated deny, và kiểm **không side effect**.

## 26. `@WithAnonymousUser` và missing authentication cases

Spring Security Test hỗ trợ `@WithAnonymousUser` để mô phỏng anonymous principal. Tùy `AnonymousAuthenticationToken`, thuộc tính `isAuthenticated()` có thể true về mặt API, nhưng **Spring Security expression `isAuthenticated()` có semantics loại anonymous**. Vì vậy:

```java
@PreAuthorize("isAuthenticated()")
public String viewPrivate() { ... }
```

Nên test:

```java
@Test
@WithAnonymousUser
void anonymousCannotCallPrivateMethod() {
    assertThatThrownBy(
        () -> service.viewPrivate()
    ).isInstanceOf(AccessDeniedException.class);
}
```

Với **no SecurityContext** khác anonymous, test riêng. Exception class tùy framework/version, nên nếu assertion class thay đổi giữa versions, cần xác minh đúng behavior chứ không sửa thành catch-all.

**Nguy cơ:** một custom permission method dùng `auth.isAuthenticated()` thuần có thể coi `AnonymousAuthenticationToken` là authenticated. Nên dùng Spring trust resolver/`isAuthenticated()` expression hoặc kiểm actor context đáng tin thay vì chỉ nhìn boolean.

## 27. `@PostFilter` với pagination, count và nested data

Giả sử endpoint list orders trả:

```json
{
  "items": [{"id":"a-1","tenant":"A"}],
  "totalElements": 243,
  "totalPages": 25
}
```

Nếu 243 là số orders **của tất cả tenants** còn `items` đã được `@PostFilter` về 1 item, caller vẫn nhận aggregate count của người khác.

### Testing strategy

1. Seed repo Orders A: 2 records; Orders B: 5 records.
2. Login as tenant A with `SCOPE_orders:read`.
3. Call list method through proxy.
4. Assert **only** 2 A records visible.
5. Assert `totalElements=2`, `totalPages` theo A records, không 7.
6. Assert nested owner/contact/payment data không chứa B.
7. Không cho count/search errors tiết lộ B.
8. Dùng tenant predicate/ACL **trong query** thay vì chỉ lọc sau khi fetch.
9. Với large lists, kiểm perf/memory không tăng theo toàn bộ tenant data.
10. Nếu method chỉ trả List, không suy rằng HTTP Page metadata tự được bảo vệ.

**Post-filter là defense bổ sung**, không thay data isolation trước truy vấn. Một method test positive trả `List` đúng nhưng HTTP response tổng thể vẫn có thể leak count.

## 28. MockMvc `opaqueToken()`: kiểm web/method authorization, không kiểm AS

Spring Security Test cung cấp request post-processor `opaqueToken()` để tạo `Authentication` giả lập cho request. Mẫu:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Test
void ordersReadScopeCanReachService() throws Exception {
    mockMvc.perform(get("/api/orders/a-owned-order")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isOk());
}

@Test
void billingScopeDoesNotGrantOrdersRead() throws Exception {
    mockMvc.perform(get("/api/orders/a-owned-order")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_billing:read"))))
        .andExpect(status().isForbidden());
}
```

**Giả định:** Controller đi qua **Spring-managed proxied OrdersService**, repository có dữ liệu fixture và ACL cho request dương. Nếu controller mock thẳng `OrdersService`, 403 chỉ chứng minh HTTP route rule, **không chứng minh `@PreAuthorize` ở service**.

### Attributes

```java
mockMvc.perform(get("/api/orders/a-owned-order")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "user-842");
                attrs.put("tenant_id", "tenant-a");
                attrs.put("aud", List.of("orders-api"));
                attrs.put("iss", "https://auth.example.com");
            })
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders:read"))));
```

**Đây vẫn là mock principal:** Không gọi `OpaqueTokenIntrospector`, không chứng minh AS cấp issuer/audience/scope, không biết token đã revoke/expired hay chưa. Dùng để test **authorization decision với một Authentication được giả định hợp lệ**.

### Chứng minh method layer, không chỉ HTTP matcher

Để bảo đảm `@PreAuthorize` thực sự tham gia, có một test mà HTTP layer cho authenticated request đi đến service, còn **method layer** deny theo tenant/object policy; verify repository/event publisher chưa chạy. Nếu HTTP matcher deny trước, service method chưa được gọi và không thể coi 403 đó là test method security.

## 29. Raw Bearer integration: từ HTTP filter qua introspection tới proxy

```mermaid
sequenceDiagram
    autonumber
    participant C as Test HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant I as Validated OpaqueTokenIntrospector
    participant A as Trusted AS HTTP Stub
    participant H as Orders Controller
    participant S as Proxied OrdersService
    C->>F: GET /api/orders/42; Authorization Bearer T
    F->>I: introspect(T)
    I->>A: authenticated POST /introspect
    A-->>I: active=true; aud Orders; scope orders:read
    I-->>F: verified principal and SCOPE_orders:read
    F->>H: request authentication
    H->>S: readOrder(42)
    S->>S: @PreAuthorize scope + ACL
    S-->>H: result or AccessDenied
    H-->>C: authorized result or safe error
```

### Test request thật

```java
mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-orders-token"))
    .andExpect(status().isOk());
```

**Không kết hợp `opaqueToken()` post-processor với raw Bearer trong cùng test.** Nếu test tự đưa `@WithMockUser` context vào filter, request có thể rẽ nhánh ngoài dự định. Dùng AS HTTP stub hoặc remote delegate mock được wire chính xác, assert `introspect("synthetic-orders-token")` đã chạy.

### Hai loại integration

- **Mock remote delegate:** Test filter, audience wrapper, authority mapping và method proxy; **không** test TLS/HTTP/JSON introspection wire format.
- **AS HTTP stub:** Test `POST /introspect`, caller authentication, `active` JSON type, scope parsing, issuer/audience/expiry validation, method layer và no-side-effect denial.

**Không mock cả audience/expiry wrapper**, vì nó sẽ che bug cần bắt. Nếu có hai `OpaqueTokenIntrospector` beans, dùng `@Qualifier` hoặc DSL `.introspector(validated)` và kiểm chain thật; một bean tồn tại trong context không chứng minh đang được Spring Security sử dụng.

## 30. Test audience, scope và expiry từ AS response

Response minh họa:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["orders-api"],
  "sub": "user-842",
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "exp": 1956528000
}
```

**Không hardcode thời điểm `exp` đã qua trong test positive.** Dùng fixed/test Clock và generate `exp` epoch seconds ở tương lai, còn negative expired dùng timestamp đã qua.

| AS result | HTTP request | Method/handler | Expected |
|---|---|---|---|
| Active, correct aud/iss, read, ACL allow | GET Orders | Read method | Allow |
| Active, `billing:read` only | GET Orders | Require orders:read | Deny |
| Active, aud Billing | GET Orders | **Not reached** | Invalid resource/token |
| Active, exp past | GET Orders | **Not reached** | Deny expired |
| `active:false` | GET Orders | **Not reached** | Deny inactive |
| Active, tenant B, route tenant A | GET Orders A | Validator/ACL deny | Deny |
| AS timeout/5xx | GET Orders | **Not reached** | Fail closed |
| Active, valid scope, ACL revoked | GET Orders | Method ACL deny | No read effect |
| Active, read-only token | POST Orders | Write check | No save |

**Method tests với `@WithMockUser` không chứng minh issuer/audience/exp.** Chúng cần filter/adapter integration; method có thể nhìn thấy principal đã được dựng dù dữ liệu gốc không thật.

## 31. `@WithUserDetails` thích hợp với session actor, không thay Bearer fixture

`@WithUserDetails` nạp một `UserDetails` từ `UserDetailsService` theo Spring Security Test context:

```java
@WithUserDetails("internal-admin")
@Test
void internalAdminMethodCanBeChecked() {
    // Scope of this test: UserDetails/role-based authorization.
}
```

Trong opaque Resource Server, principal có thể là `OAuth2AuthenticatedPrincipal` với `sub`, `client_id`, `iss`, `aud` và `tenant_id`. `UserDetails` **không tự mang contract này**. Không dùng user database để giả đã kiểm RFC 7662.

Với ứng dụng hỗn hợp session UI và Bearer API, cần test **hai actor kinds riêng**, không để `ROLE_ADMIN` của UI tự cấp quyền Bearer API trái thiết kế. Kiểm cả `SecurityFilterChain` matching và method policy.

## 32. Multi-tenant method security: scope không đủ để đọc tenant khác

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
    + "@tenantAccess.allowed(authentication, #tenantId)"
)
public OrderDto readOrder(
    String tenantId, String orderId
) {
    return repository.findAuthorized(
        tenantId, orderId, identityFromAuthentication()
    );
}
```

Thành phần `tenantAccess` phải đọc **trusted principal context**; `tenantId` từ route chỉ là đối tượng caller muốn truy cập, không tự là quyền. `findAuthorized` phải áp tenant/owner ACL trong query.

### Ma trận bắt buộc

1. Token A + route A + read + owner A → allow.
2. Token A + route B + read → deny.
3. Token B + route A + read → deny.
4. Token A + write only + read endpoint → deny.
5. Token A + read + order thuộc tenant B → deny.
6. Admin A + target B → deny.
7. M2M client chỉ allowed A + target B → deny.
8. Tenant A suspended + active cached token → domain policy deny.
9. Hai issuers có `sub` giống nhau → không merge principal.
10. Thiếu `tenant_id` từ AS khi contract requires → no authentication; method not reached.

Method test tạo fixture tenant A/B để kiểm policy; **raw Bearer integration** để chứng minh token thật được verify đúng tenant/audience tại adapter.

## 33. Nhiều Resource Server: method scope không thay audience

Orders và Billing cùng dùng AS:

```text
T_orders: aud=orders-api, scope=orders:read
T_billing: aud=billing-api, scope=billing:read
```

Billing service:

```java
@PreAuthorize("hasAuthority('SCOPE_billing:read')")
public InvoiceDto readInvoice(String invoiceId) { ... }
```

Một `@WithMockUser(authorities="SCOPE_billing:read")` có thể pass method dù fixture cố tình mang `aud=orders-api`. Đây là **giới hạn của method unit test**, không có nghĩa `@PreAuthorize` tự kiểm audience.

**Test hai tầng**: method authority/ACL; raw Bearer token Orders gửi Billing phải **bị từ chối trước method** do AS resource policy/audience validator. Cache introspection của Orders không được reuse tại Billing nếu trust context khác. Với downstream, dùng client credentials/token exchange để lấy Billing-scoped token; không forward raw Orders token.

## 34. Machine-to-machine và delegated user có scope giống nhưng actor khác

Một Billing API có thể nhận token `billing:charge` của end-user hoặc `settlement-worker`:

| Actor | Authority | Domain permission | Result |
|---|---|---|---|
| Delegated user U | billing:charge | Owner/account approval | Allow |
| Delegated user U | billing:charge | No approval | Deny |
| Worker W | billing:charge | Client allowlisted + account permitted | Allow |
| Unknown worker | billing:charge | Client not allowed | Deny |
| Worker no end-user `sub` | billing:charge | Workload path policy | Không NPE/fake user |
| Delegated user | billing:read only | Any | Deny charge |

Method policy phải phân biệt actor kind, `client_id`, `sub`/issuer, tenant/account, fraud/idempotency. **Không tự đặt `sub=client_id`**, và không map role rộng từ tên scope do client tự khai.

## 35. Expiration/revocation/caching: giới hạn điều method test thấy được

```text
t=00 AS introspection active=true, exp+600s, scope orders:read
t=01 RS caches positive response for 20s
t=05 AS revokes token
t=08 cache hit may still construct Authentication;
     @PreAuthorize could permit if domain policy still allows
t=21 cache expired; AS active:false -> no Authentication
```

Nếu revocation phải áp trong 2 giây, TTL 20 giây **không đáp ứng security SLO** nếu thiếu invalidation thực sự đáng tin. Test method `@WithMockUser` không chứng minh revoke.

Tách coverage:

- **Method test:** Với Authentication hợp lệ, scope/tenant/ACL cho allow hoặc deny.
- **Introspection cache test:** TTL không vượt `exp`, policy version/revocation event invalidates.
- **AS integration test:** `active:false` → no principal, method không chạy.
- **Domain policy test:** User mất membership dù token vẫn active cached → deny theo freshness contract.
- **Sender constraint test:** mTLS/DPoP proof sai → no method invocation.

## 36. AS outage: method test không thay lớp fail-closed authentication

Với opaque access token, một cache miss có thể cần remote AS introspection. Khi AS không trả được trạng thái hợp lệ, **không có bằng chứng để tạo authenticated principal**.

```mermaid
flowchart TD
    REQ["Raw Bearer token arrives"] --> C{"Verified cache hit still within TTL?"}
    C -- "Yes" --> P["Construct Authentication from verified metadata"]
    C -- "No" --> AS["Trusted AS introspection"]
    AS --> V{"AS trusted response?"}
    V -- "active:true and all checks" --> P
    V -- "active:false" --> DENY["Reject token"]
    V -- "timeout, TLS failure, AS 401/5xx, malformed" --> UNK["State unknown"]
    UNK --> FAIL["Fail closed; NO principal"]
    P --> M["@PreAuthorize / tenant ACL"]
    M --> RESULT{"Permitted?"}
    RESULT -- "Yes" --> RUN["Run protected method"]
    RESULT -- "No" --> NO["Deny; no side effect"]
```

### Phân biệt chính xác

| AS outcome | Có xác thực token mới thành công không? | Kết quả |
|---|---|---|
| `200 {"active":true}` và resource metadata hợp lệ | Có | Có thể tạo Authentication |
| `200 {"active":false}` | AS xác nhận inactive | Deny |
| HTTP 401 của AS do RS credential sai | Không | Unknown/dependency failure |
| HTTP 5xx hoặc 429 | Không | Unknown/dependency failure |
| TLS/DNS/connect/read timeout | Không | Unknown/dependency failure |
| JSON `active:"true"` sai kiểu | Không | Reject protocol error |
| Cache verified còn TTL và policy cho phép | Có dữ liệu đã xác minh trước đó | Có thể dùng có giới hạn |

**Không viết `catch (Exception) return principalWithScope("SCOPE_orders:read")`**. Method `@PreAuthorize` sẽ thấy authority giả đó và có thể allow. Một **raw Bearer integration test** phải mô phỏng AS error, assert không tạo Authentication, service call count 0 và DB không thay đổi.

### HTTP status khác direct method exception

AS outage có thể được application custom map thành safe 503 hoặc framework trả 401 theo entry point; **không khẳng định mặc định 503**. Method call thuần Java không tự trả HTTP status. Test đúng tầng, không dùng `assertThat(status).is503()` trong pure service test.

## 37. Mất SecurityContext giữa threads: test async có cần quyền request không?

Servlet Spring Security thường lưu SecurityContext qua ThreadLocal. Nhưng method chạy trên `@Async`/thread pool có thể diễn ra **sau khi request thread đã trả**:

```java
@Async
@PreAuthorize("hasAuthority('SCOPE_reports:export')")
public CompletableFuture<Report> export(String reportId) {
    return CompletableFuture.completedFuture(
        reports.create(reportId)
    );
}
```

Vì có nhiều advisors, thứ tự `@Async` và method-security advice cần được test **trên cấu hình thật**, không suy quyền được kiểm trong request thread hay worker thread.

### Test kịch bản

1. Caller có `SCOPE_reports:export`; export được phép khi domain policy đạt.
2. Caller chỉ có `SCOPE_orders:read`; export bị deny, report không được tạo.
3. SecurityContext trên worker thread không có → không tự fail open.
4. Executor tái sử dụng thread xử lý user A rồi user B → context A không bị giữ lại.
5. Tác vụ chạy sau token `exp`/revoke → áp authorization lifecycle của background job.
6. Exception trong `CompletableFuture`/`Mono` không làm lộ raw token trong logs.
7. Controlled executor/test scheduler thay cho `Thread.sleep`.
8. Nếu dùng `DelegatingSecurityContextAsyncTaskExecutor` hoặc tương đương, test propagation và cleanup.

**Không đặt `SecurityContextHolder.MODE_GLOBAL` hoặc `MODE_INHERITABLETHREADLOCAL` để “chữa” test async**, vì có thể chia sẻ identity qua threads ngoài ý định.

## 38. SecurityContext lifecycle: test isolation rất quan trọng

Test được chạy liên tiếp trên worker thread; nếu không clear `SecurityContextHolder`, authority của test trước có thể tràn sang test sau.

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(auth);

try {
    SecurityContextHolder.setContext(context);
    securedService.call();
} finally {
    SecurityContextHolder.clearContext();
}
```

- `@WithMockUser`/`@WithSecurityContext` có test listener quản lý trong Spring test context.
- Nếu tự set context hoặc chạy code trên threads riêng, tự cleanup đúng.
- Không reuse static mutable Authentication giữa tests.
- Parallel JUnit cần isolated fake repositories/fixtures.
- Không chia sẻ `lastPrincipal` singleton hoặc cache session Authentication để “tăng tốc”.
- Một số test frameworks copy context vào child thread; phải kiểm đúng strategy, không mặc định.
- Không in `SecurityContext` nguyên object khi assertion fail; nó có thể chứa token/PII.

### Security regression

```text
Request A:
  tenant A, SCOPE_orders:read, user A

Request B:
  no Authorization header, tenant B

Expected:
  B has no inherited Authentication from A
  no method execution
  no tenant B data
```

Một test isolation lỗi có thể làm nhiều test quyền khác **dương tính giả**, đặc biệt khi suite chạy theo thứ tự khác nhau.

## 39. Reactive `@EnableReactiveMethodSecurity` là một pipeline khác

Spring WebFlux dùng Reactor Context cho SecurityContext, không chỉ Servlet ThreadLocal:

```java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfiguration {}

@Service
class ReactiveOrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public Mono<OrderDto> findOrder(String orderId) {
        return reactiveOrdersRepository.findRequired(orderId);
    }
}
```

Một skeleton test:

```java
Authentication auth =
    MockOpaqueAuthentications.userInTenantA(
        "SCOPE_orders:read");

StepVerifier.create(
    reactiveOrdersService.findOrder("order-42")
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(auth)
        )
)
.expectNextMatches(order -> "order-42".equals(order.id()))
.verifyComplete();
```

**Chưa tự chạy độc lập:** Cần imports, Reactor Test, mock reactive repo, reactive proxy context và fixture Order. Với WebFlux còn cần test **subscription time**, `Mono.empty()`, error path, cancellation, context loss và không business side effect. Đừng sao chép nguyên `@WithMockUser` Servlet test rồi tin nó cover mọi reactive publisher.

**Opaque token trong reactive resource server** thường dùng `ReactiveOpaqueTokenIntrospector`; test raw Bearer/AS ở WebFlux layer theo APIs tương ứng, không nhầm với Servlet `OpaqueTokenIntrospector`.

## 40. Error semantics và confidentiality khi method bị deny

Một method policy có thể ném exception:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto getOrder(String orderId) { ... }
```

**Không echo** exception message nếu nó chứa:

```json
{
  "error": "forbidden",
  "message": "Order 42 belongs to bob@tenant-b.example",
  "required_role": "TENANT_B_FINANCE_ADMIN"
}
```

### Kiểm hai mặt

- **Authorization:** No principal/insufficient scope/ACL deny, repository chưa bị gọi.
- **Confidentiality:** 403/404 body generic, không disclose owner/tenant/role/email.
- `WWW-Authenticate` có Bearer semantics phù hợp, không raw token, AS client secret, introspection JSON hoặc stack trace.
- AS 401 do RS credential sai không bị copy thành `invalid_token`/AS body cho caller.
- Log/trace không dump `Authentication`, principal attributes hoặc token.
- `request_id` chỉ để correlation; không cho phép ai có ID truy cập log nội bộ.
- Test HTTP headers và body riêng, cùng redaction ở gateway/APM nếu có.

**Một 403 không tự là an toàn** nếu error body/trace tiết lộ metadata của tenant khác.

## 41. Threat model: lỗi trong method-security tests

| Threat | Anti-pattern | Kết quả sai có thể xảy ra | Test cần có |
|---|---|---|---|
| Missing AOP | `new Service()` | Test tưởng annotation được áp nhưng thực tế không | Proxy/negative test |
| Self-invocation | `this.cancelOrder()` | Bypass `@PreAuthorize` | Test outer entrypoint |
| Wrong mock | Mock secured service bean | Không method advice | Autowire service proxy |
| Wrong authority | `roles={"orders:read"}` | `ROLE_` vs `SCOPE_` | Exact authority matrix |
| Mock principal mismatch | `@WithMockUser` thay Bearer claims | Không test tenant/issuer/actor | Bearer fixture |
| AS validation bypass | Chỉ `opaqueToken()` | Token wrong aud/expired có thể đi qua | Raw Bearer integration |
| Cross-tenant access | Chỉ kiểm scope | IDOR/data leak | Tenant ACL table |
| Multi-RS replay | Orders token dùng Billing | Lateral movement | Audience validator test |
| Side effect before deny | `@PostAuthorize` trên write | Charge/save vẫn xảy ra | Never-called dependencies |
| Filter order mismatch | HTTP 403 trước method | Bài test không kiểm service annotation | Method layer verification |
| Context leakage | Static `SecurityContext` | User B thừa hưởng A | Parallel/reused thread tests |
| Revocation lag | Cache giữ `active:true` quá lâu | Method vẫn allow revoked token | TTL/invalidation tests |
| AS outage fail-open | Fabricated principal on timeout | Unauthorized 200 | Fault injection |
| Unsafe exception | Error chứa `sub`/owner/secret | Privacy breach dù status 403 | Header/body/log tests |
| Over-mocking ACL | Policy luôn trả true | False confidence | Independent policy unit tests |
| Stale membership | Role revoked vẫn cached | Old permission persists | Freshness/revision tests |

**Chọn test scenarios từ threat model thực**, không đo coverage chỉ bằng số lượng annotations hoặc 200/403 response status.

## 42. Case study A: `@PreAuthorize` có nhưng self-invocation bypass

**Bối cảnh giả định:** Service:

```java
@Service
class InventoryService {
    public void adjustBatch(List<String> skuIds) {
        for (String sku : skuIds) {
            this.adjustOne(sku);
        }
    }

    @PreAuthorize("hasAuthority('SCOPE_inventory:adjust')")
    public void adjustOne(String sku) {
        stockRepository.increment(sku);
    }
}
```

Test developer viết:

```text
call injected inventoryService.adjustOne("SKU-1")
with SCOPE_inventory:read
Expected: denied  -> passes
```

Tuy nhiên endpoint thực gọi `adjustBatch` với `SCOPE_inventory:read`. Self-invocation `this.adjustOne` bỏ method proxy advice, tồn kho bị chỉnh.

### Test đúng

- Gửi command tới **đúng entrypoint `adjustBatch`** bằng principal thiếu scope.
- Verify `stockRepository.increment` không được gọi.
- Test `@PreAuthorize` trên outer batch hoặc tách method vào bean khác.
- Kiểm HTTP controller route không lộ alternative code path.
- Không sửa bằng cách chỉ tăng Mockito stubs/trả 403 từ controller sau khi update.

**Bài học:** Một test âm đúng một method không chứng minh mọi đường gọi tới implementation đều đi qua proxy.

## 43. Case study B: token đúng scope nhưng sai tenant vẫn xem được Order

**Bối cảnh giả định:**

```text
T_A: sub=user-a, tenant_id=A, scope=orders:read
GET /tenants/B/orders/order-42

Order order-42: tenant_id=B
```

Method:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto read(String orderId) {
    return repo.findById(orderId);
}
```

Test `@WithMockUser(authorities={"SCOPE_orders:read"})` trả 200 với Order fixture A, nhưng không có B negative case. Production bị IDOR.

### Sửa và kiểm

1. Với strict audience theo tenant, AS/RS introspection phải reject T_A ở B **trước method**.
2. Dù dùng shared audience, token tenant binding/membership và object ACL trong domain policy phải deny B.
3. `@PreAuthorize`/policy bean đọc trusted principal và `orderId`, không tin `X-Tenant` tự khai.
4. Repository query có tenant predicate và owner/ACL.
5. Test T_A→A own, T_A→A other, T_A→B own/nonexistent.
6. Test HTTP 403/404 không tiết lộ owner/tenant B.
7. Test `read` không gọi repository cho denied operation nếu precheck được.

**Bài học:** Scope kiểm loại thao tác, không kiểm record/tenant. Cần cả phương thức và AS/resource validation.

## 44. Case study C: `@PostAuthorize` sau khi gửi thanh toán

**Bối cảnh giả định:**

```java
@PostAuthorize("@billingPolicy.canView(authentication, returnObject)")
@Transactional
public Receipt charge(String accountId, Money amount) {
    gateway.charge(accountId, amount);
    repository.saveCharge(accountId, amount);
    return receipt(accountId);
}
```

Test chỉ kiểm denied response, không verify payment side effect. Khi policy từ chối, external `gateway.charge` đã chạy.

### Khắc phục

- Chuyển authorization `billing:charge`, account ACL, actor risk policy vào **precondition trước gateway call**.
- Test `verify(gateway, never()).charge(...)` trên mọi denied cases.
- Integration test transaction commit/rollback và idempotency.
- Không tin `@Transactional` sẽ rollback external network side effects.
- Với output post-check nếu cần, tách query read-only khỏi mutation.
- AS outage/failure phải chặn trước transaction có effect.
- Với money transfer, kiểm fraud/step-up authorization và double charge prevention riêng.

**Bài học:** Method security phải được đặt ở **đúng thời điểm** để chặn side effects, không chỉ làm mất quyền nhận kết quả.

## 45. Case study D: test dùng `opaqueToken()` báo sai “đã test revoked token”

**Bối cảnh giả định:** Developer chạy:

```java
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Sau đó ghi “revoked token vẫn bị chặn đúng nhờ `@PreAuthorize`”. Nhưng test không có token revocation, không gọi AS.

### Test đúng

1. Raw Bearer `T` qua `BearerTokenAuthenticationFilter`.
2. AS stub lần đầu trả `active:true` với scope/audience/exp phù hợp.
3. Nếu caching bật, đo positive TTL và fake Clock/ticker.
4. AS revoke, stub trả `active:false` cho lần introspection tiếp theo.
5. Sau TTL/invalidation, request T bị chặn **trước method**.
6. Verify Orders service/repository không bị gọi khi revoked.
7. Lặp lại với AS timeout để xác nhận no principal, không fail-open.
8. Test mTLS/DPoP proof nếu token sender-constrained.
9. Không báo “immediate revocation” nếu cache policy cho phép cửa sổ stale >0.

**Bài học:** Mock principal tests kiểm authorization với **identity đã được giả định hợp lệ**, không kiểm token lifecycle.

## 46. Ma trận 110 test cases cho method security và opaque token

Đây là **bộ test plan**, không phải claim mọi ca đã được chạy. Các tình huống thuộc nhiều lớp: unit policy, Spring AOP/method integration, MockMvc, AS HTTP stub, gateway, cache, database và fault injection. Với ca bị từ chối, luôn kiểm **không side effect, không thông tin tenant khác, không principal giả**; status chỉ có ý nghĩa ở tầng HTTP.

| # | Tình huống | Kỳ vọng/điểm kiểm |
|---:|---|---|
| 1 | `@EnableMethodSecurity` được bật | Spring proxy có method advice |
| 2 | `@EnableMethodSecurity` bị bỏ | Negative regression phát hiện quyền không được enforce |
| 3 | Dùng `new OrdersService()` | Không được coi là method security test |
| 4 | Dùng injected Spring OrdersService bean | Advice chạy khi method được gọi |
| 5 | AOP proxy tồn tại nhưng annotation sai | Negative test phát hiện, không chỉ proxy assert |
| 6 | `@WithMockUser` có `SCOPE_orders:read` | Read method qua proxy được phép theo ACL |
| 7 | Chỉ có `SCOPE_orders:write` gọi read | Deny |
| 8 | Chỉ có `SCOPE_billing:read` gọi Orders read | Deny |
| 9 | Chỉ có `ROLE_ADMIN` gọi Orders read | Deny trừ explicit policy cho phép |
| 10 | `roles={"orders:read"}` | Không nhầm `ROLE_` với `SCOPE_` |
| 11 | Authority case mismatch | Deny theo exact string policy |
| 12 | Authority duplicate | Không nhân thêm quyền |
| 13 | Empty authorities | Deny protected method |
| 14 | Anonymous caller vào private method | Deny |
| 15 | No SecurityContext ở method call | Deny / security exception |
| 16 | Context từ previous test bị giữ lại | Isolation test phát hiện |
| 17 | Principal `UserDetails` cast thành OAuth principal | Test phát hiện type mismatch |
| 18 | Bearer fixture có `OAuth2AuthenticatedPrincipal` | Policy đọc attributes an toàn |
| 19 | Bearer fixture thiếu `sub` khi user required | Deny, không fake user |
| 20 | M2M principal không có user `sub` | Client actor policy xử lý đúng |
| 21 | Bearer fixture issuer A | Policy dùng issuer/trust context đúng |
| 22 | Issuer B, trùng `sub` với issuer A | Không trộn identity |
| 23 | Bearer principal tenant A | Chỉ dùng cho tenant A |
| 24 | Scope đúng, tenant mismatch | Deny |
| 25 | Scope đúng, same tenant, order owner khác | Deny |
| 26 | Scope đúng, same tenant, owner/read grant hợp lệ | Allow |
| 27 | Membership vừa revoked | Domain policy deny theo freshness contract |
| 28 | Tenant suspended | Domain policy deny |
| 29 | Admin tenant A truy cập tenant B | Deny |
| 30 | Cross-tenant data in error message | Confidentiality test fail |
| 31 | `#orderId` bind đúng với `@P` | Permission check chọn đúng object |
| 32 | Build thiếu `-parameters` và không có `@P` | Test phát hiện binding lỗi |
| 33 | SpEL gọi sai permission bean name | Test fail, không bypass |
| 34 | `@PreAuthorize` thiếu scope | Method body không chạy |
| 35 | `@PreAuthorize` ACL deny | Repository read/save không được gọi |
| 36 | ACL policy throw exception | Fail closed, không true fallback |
| 37 | ACL dependency timeout | Deny/dependency classification, no unauthorized call |
| 38 | Mock permission bean always true | Không được dùng làm bằng chứng ACL correctness |
| 39 | Unit policy function actor A/record B | Deny |
| 40 | Unit policy function allowed actor/record | Allow |
| 41 | `@PostAuthorize` denies returned private record | No response data leak |
| 42 | `@PostAuthorize` method đọc private object trước deny | Audit I/O/exposure, có policy riêng |
| 43 | `@PostAuthorize` trên payment mutation | Security test phát hiện side effect |
| 44 | `@PreFilter` loại ID trái quyền | Chỉ permitted IDs được xử lý nếu semantics cho lọc |
| 45 | `@PreFilter` drop tất cả IDs | Ứng dụng quyết định empty/no-op vs error có kiểm soát |
| 46 | `@PostFilter` list Orders A+B | Chỉ Orders caller có quyền |
| 47 | Pagination total count bị lộ tenant B | Test fail |
| 48 | Nested field email/payment bị lọt qua post-filter | Test fail |
| 49 | Batch update thuộc tenant khác | Không update unauthorized records |
| 50 | `this.securedMethod()` self-invocation | Test outer entrypoint phát hiện bypass |
| 51 | Protected private method | Không giả nó được proxy advice |
| 52 | Protected final method với class-based proxy | Test phát hiện limitation |
| 53 | Final class không proxy được | Startup/integration test fail rõ |
| 54 | Interface annotation và implementation mapping | Test đúng version/proxy type |
| 55 | Proxy gọi từ controller | Method advice thực sự chạy |
| 56 | SecurityFilterChain chặn trước service | Không gán HTTP 403 cho method layer |
| 57 | HTTP matcher cho request đến service | Method negative test xác minh advice |
| 58 | Mocked secured service bean | Phát hiện AOP coverage missing |
| 59 | Mock repository beneath proxied service | Verify no side effect |
| 60 | Mock event publisher beneath service | Không publish unauthorized event |
| 61 | `@Transactional` + denied `@PreAuthorize` | No DB commit |
| 62 | `@PostAuthorize` + external gateway charge | Không charge trước authorization |
| 63 | DB rollback nhưng message đã publish | Side-effect test fail |
| 64 | API GET Orders với `opaqueToken()` read scope | Test coarse-grained authz |
| 65 | API GET Orders với `opaqueToken()` billing scope | 403 theo policy |
| 66 | `opaqueToken()` fixture có wrong aud | Không coi đó là introspection validation test |
| 67 | `@WithMockUser` fixture `exp` quá hạn | Không coi đó là token-expiry test |
| 68 | Raw Bearer header đi qua filter | Introspector được gọi |
| 69 | Raw Bearer thiếu token | Protected route không vào method |
| 70 | Raw Bearer malformed | Deny, không tạo Authentication |
| 71 | AS HTTP 200 `active:true`, correct claims | Scope/tenant method policy chạy |
| 72 | AS HTTP 200 `active:false` | Method never reached |
| 73 | AS `active:"true"` string | Protocol reject, no principal |
| 74 | AS response thiếu `active` | Protocol reject |
| 75 | AS wrong audience Orders token tại Billing | No Billing method invocation |
| 76 | AS correct scope but foreign issuer | No method invocation |
| 77 | AS expired `exp` | No method invocation |
| 78 | AS `nbf` future theo profile | No method invocation |
| 79 | AS thiếu `aud` khi contract requires | Deny |
| 80 | AS missing tenant metadata khi required | Deny |
| 81 | AS HTTP 401 vì RS secret sai | Unknown, no fake principal |
| 82 | AS HTTP 429/503 | Fail closed, bounded retries |
| 83 | AS read timeout | Fail closed, no method side effect |
| 84 | AS TLS/cert invalid | Fail closed |
| 85 | AS malformed scope claims | Reject/normalize theo strict contract |
| 86 | Caffeine positive introspection entry còn TTL | Method policy vẫn enforce |
| 87 | Caffeine cache entry đã hết `exp` | No Authentication |
| 88 | Cache TTL vượt `exp` do rounding | Security test fail |
| 89 | AS revoke, cache vẫn còn verified TTL | Đo revoke enforcement lag/SLO |
| 90 | AS revoke, cache hết TTL và re-introspect | Deny |
| 91 | Revoke event rồi delayed AS active response | Không reinsert stale cache |
| 92 | Cache Orders entry reuse tại Billing | Namespace/policy check deny |
| 93 | Cache tenant A reuse tại tenant B | Namespace/policy check deny |
| 94 | DPoP token cached nhưng proof request sai | Deny trước method |
| 95 | mTLS token dùng wrong certificate | Deny trước method |
| 96 | Client-credentials token trên delegated-user-only method | Deny |
| 97 | Service token allowlisted workload/account | Allow đúng domain policy |
| 98 | Reactive method lacks Reactor Context | Deny, no publisher side effect |
| 99 | Reactive method correct context and scope | StepVerifier allow |
| 100 | Reactive method wrong scope | StepVerifier error/deny |
| 101 | Servlet async executor không propagate context | Bắt lỗi rõ, không implicit allow |
| 102 | Thread pool reused A→B | Không thừa hưởng SecurityContext A |
| 103 | Long-running job sau token expiry | Reauthorization/workload policy |
| 104 | Error `AccessDeniedException` chứa tenant B owner email | Public response redaction test fail |
| 105 | Introspection HTTP logs chứa raw token | Telemetry redaction test fail |
| 106 | AS credential xuất hiện trong trace | Telemetry security test fail |
| 107 | Method denied nhưng controller bắt exception và trả 200 | HTTP security regression |
| 108 | Multi SecurityFilterChain một chain thiếu method security | Whole app regression |
| 109 | Spring Security/test library upgrade thay proxy/authority mapping | Contract regression suite |
| 110 | Production bật fake allow-all introspector | Startup/security integration test fail |

### Acceptance criteria cho một endpoint protected

```text
A successful request requires:
  trusted token validation or verified fresh cache
  correct issuer and audience/resource context
  active/not-expired token
  expected granted SCOPE authorities
  correct actor (user or workload)
  tenant membership and object-level ACL
  request-specific sender proof if bound
  no unintended side effects

A rejected request requires:
  no privileged business handler execution
  no DB changes, payment, event publish or job queue write
  no PII/credential exposure in public errors or telemetry
  safe documented authn/authz error mapping
```

**Đối với direct service tests**, không assert HTTP status vì không có HTTP. **Đối với full-chain tests**, đừng chỉ assert 401/403: kiểm AS call count, Spring proxy interaction, repository writes, token/secret redaction và tenant isolation.

## 47. Quy trình xây bộ test có độ tin cậy cao

### Giai đoạn A — Chốt contract

- Định nghĩa scope → method/action; scope riêng API (Orders/Billing) và actor types.
- Định nghĩa issuer/audience/`tenant_id`/`exp` required metadata của AS.
- Định nghĩa owner/ACL/ABAC và tenant suspension/membership freshness.
- Định nghĩa quyền của M2M client và delegated user.
- Định nghĩa revocation enforcement SLO, cache TTL/invalidation.
- Định nghĩa error contract 401/403/404/503, redaction và request IDs.

### Giai đoạn B — Pure policy unit tests

- Truth table với allowed/denied tenant-owner-scope combinations.
- Fake ACL repo có data thực, không always-true stubs.
- Không cần Spring context, tests nhanh và deterministic.
- Assert policy denies khi thiếu principal attrs, actor kind hoặc dependency failure.
- Test exact scope matching và SpEL parameter name assumptions riêng.

### Giai đoạn C — Spring method-security AOP tests

- `@EnableMethodSecurity` bật trong test application.
- Autowire proxied service bean.
- Dùng `@WithMockUser` cho simple authority cases.
- Dùng `@WithMockOpaqueUser`/`@WithSecurityContext` cho claims.
- Denied request phải throw security exception, no repository/event side effect.
- Test self-invocation, private/final methods và transaction boundary.

### Giai đoạn D — Web-to-method tests

- Dùng MockMvc `opaqueToken()` để test controller+service policy khi Authentication được giả.
- Dùng raw Bearer với mock delegate/AS HTTP stub để test authenticating filter và scope converter.
- Test bearer missing, wrong audience, expired/inactive, AS outage.
- Test nhiều `SecurityFilterChain` routes, fallback deny và mixed auth modes.
- Test public error không rò token/principal/tenant.

### Giai đoạn E — Cross-service và production-like tests

- AS real test instance nếu có, gateway/ingress path, TLS, per-RS client identities.
- Revocation/cache TTL propagation, multi-node invalidation và concurrency.
- Tenant IDOR tests dùng database fixture/row-level security nếu có.
- Token exchange/workload boundary, mTLS/DPoP proofs nếu dùng.
- Load/fault injection với AS outage: không fail-open và không retry storm.
- Regression tests khi Spring Security/BOM/compiler flags thay đổi.

**Một quality gate hợp lý cần có cả test dương/âm ở mỗi layer**, chứ không chỉ đạt số dòng coverage của method được bảo vệ.

## 48. Checklist production: Test method security với opaque token

### Spring configuration và AOP

- [ ] Có `@EnableMethodSecurity` trong configuration/test context phù hợp.
- [ ] Phương thức được bảo vệ gọi qua **Spring-managed bean proxy**, không `new` thủ công.
- [ ] Test âm phải thất bại nếu method advice bị vô hiệu hoặc annotation không hoạt động.
- [ ] Hiểu default `prePostEnabled`, nếu dùng `@Secured`/`@RolesAllowed` đã bật settings tương ứng.
- [ ] Method protected không nằm ở private/final/self-invocation path không được advice.
- [ ] Interface/implementation annotations được kiểm theo proxy mode và version.
- [ ] Có tests cho path outer method→inner protected method, không chỉ inner unit.
- [ ] `SpEL #parameter` được bind ổn định qua `-parameters` hoặc `@P`.
- [ ] Method and transaction advice order được test trên operations có side effects.
- [ ] Mỗi public service entrypoint nhạy cảm có explicit authorization contract.

### Authentication, scopes và principal

- [ ] Exact `SCOPE_` authorities được test; `ROLE_` không vô tình cấp OAuth scope.
- [ ] `@WithMockUser` chỉ dùng cho method tests không cần OAuth attributes.
- [ ] Bearer-like principal fixture dùng `OAuth2AuthenticatedPrincipal`/`BearerTokenAuthentication` khi policy cần claims.
- [ ] Không nhầm synthetic fixture với đã xác thực AS qua RFC 7662.
- [ ] Principal attributes sai kiểu hoặc thiếu phải fail closed theo contract.
- [ ] Issuer/subject/client ID mapping phân biệt end-user và client-credentials actor.
- [ ] Multi-AS identity không merge chỉ bằng `sub`/email.
- [ ] Method expression/permission bean không đọc trực tiếp untrusted `X-Role`/`X-Tenant`.
- [ ] Domain policy kiểm scope **và** tenant/member/owner/ACL.
- [ ] Không đưa `ROLE_ADMIN` của tenant A thành quyền tenant B.
- [ ] Client machine scope phải được áp workload allowlist/account restrictions.

### Business side effects, ACL và data isolation

- [ ] Mọi denied write phải assert repository save/update không được gọi.
- [ ] Không enqueue job hoặc publish event cho unauthorized caller.
- [ ] Không gọi external payment/notification service trước pre-authorization.
- [ ] `@PostAuthorize` chỉ dùng nơi đọc/post-check hợp lý; test exposure/rollback implications.
- [ ] `@PreFilter` semantics empty/partial results phù hợp business contract.
- [ ] `@PostFilter` không làm leak pagination count/nested data.
- [ ] Repository query dùng trusted tenant predicate và owner/ACL.
- [ ] Cross-tenant IDOR tests có cả token đúng scope và token đúng tenant nhưng sai owner.
- [ ] Domain dependency failure không được biến thành true/allow.
- [ ] Không chỉ assert exception; assert database/event/side effects thật khi cần.

### Full-chain opaque token

- [ ] Có raw `Authorization: Bearer` integration test đi qua đúng SecurityFilterChain.
- [ ] Test `OpaqueTokenIntrospector`/validated wrapper được gọi và mapping `SCOPE_` đúng.
- [ ] AS stub có `active:true`, `active:false`, malformed JSON, 401, 429, 5xx, timeout.
- [ ] AS response có `iss`/`aud`/`exp`/tenant metadata theo contract, hoặc equivalent trust binding được kiểm.
- [ ] Token wrong audience/resource không được vào service method.
- [ ] Expired/revoked token bị deny trước method sau appropriate AS/cache validation.
- [ ] RS introspection client credentials/TLS được bảo vệ; AS failure không tạo principal giả.
- [ ] Positive cache không dùng quá `exp` hoặc policy TTL.
- [ ] Revocation/role change SLO được test với fake Clock, cache TTL/invalidation.
- [ ] Sender-bound mTLS/DPoP proof kiểm trên mỗi request nếu được bật.
- [ ] Multi-resource cache partition AS/RS/audience/tenant/policy được kiểm.
- [ ] Không forward raw Orders token sang Billing trừ khi audience thực sự cho phép theo contract.
- [ ] Mixed session/Basic/Bearer auth chains được test theo resource boundary.

### Testing architecture và hygiene

- [ ] `@WithSecurityContext` factory có lifecycle test listener, không global context leak.
- [ ] Parameterized cases bao phủ allow và deny, không over-mock permission checks.
- [ ] Mockito mock bên dưới proxy, không mock secured service để “test method security”.
- [ ] Test context setup xác thực `@EnableMethodSecurity` thực sự loaded.
- [ ] `@WithAnonymousUser` và no-context cases đều có test.
- [ ] Parallel test/thread reuse không thừa hưởng authority/tenant từ test khác.
- [ ] Async/`@Scheduled`/queue jobs có auth lifecycle và context propagation tests.
- [ ] WebFlux dùng reactive method security và Reactor Context tests thay cho Servlet-only assumptions.
- [ ] Test fixtures có `exp` tạo theo Clock chứ không hardcoded ngày cũ.
- [ ] HTTP test không chỉ `opaqueToken()`; raw Bearer kiểm đúng authn boundary.
- [ ] Denial không rò raw token, RS secret, principal, tenant owner trong response/logs.
- [ ] Security regression suite chạy khi upgrade Spring Security/Boot, test library, JDK hoặc compiler flags.
- [ ] Code snippets trong bài được chuyển thành tests runnable có imports/fixtures khi áp dự án.
- [ ] Security owner duyệt các scope/ACL/AS caching trade-offs và negative test acceptance criteria.

## 49. 30 câu hỏi tự kiểm tra

**1. Method security trong Spring giải quyết việc gì?**

Kiểm tra authorization tại điểm gọi phương thức được Spring AOP/authorization interceptor bao phủ; nó bổ sung HTTP route rules và domain ACL.

**2. Vì sao `@PreAuthorize` không chạy nếu test `new Service()`?**

Object không phải Spring-managed proxy; annotation chỉ là metadata khi không có AOP interceptor.

**3. `@EnableMethodSecurity` làm gì?**

Bật infrastructure cho method authorization annotations như `@PreAuthorize`/`@PostAuthorize` trong Spring context.

**4. Test nào chứng minh một method có proxy advice thật?**

Autowire bean, kiểm negative case thiếu quyền bị deny và repository/business method không chạy; `AopUtils.isAopProxy` chỉ là check bổ sung.

**5. `@WithMockUser(authorities={"SCOPE_orders:read"})` có gọi introspection không?**

Không. Nó tạo Authentication giả cho Spring test context.

**6. Vì sao `@WithMockUser(roles={"orders:read"})` không cấp `SCOPE_orders:read`?**

`roles` dùng prefix `ROLE_` theo mặc định; `authorities` cấp literal authority.

**7. Với opaque token, Spring thường map scope thành gì?**

`SCOPE_`-prefixed GrantedAuthority, ví dụ `orders:read` thành `SCOPE_orders:read`, theo converter/profile.

**8. Khi nào cần `@WithSecurityContext` custom?**

Khi method policy đọc OAuth2 principal attributes như `tenant_id`, `iss`, `aud` hoặc actor kind, mà `UserDetails` của `@WithMockUser` không đại diện đúng.

**9. `BearerTokenAuthentication` fixture có chứng minh AS đã cấp đúng `aud` không?**

Không. Claims do test tự điền; phải dùng raw Bearer + AS integration/wrapper test để xác minh audience.

**10. Test method policy theo `orderId` có cần chú ý gì?**

SpEL parameter binding qua `-parameters` hoặc `@P`; có test ACL denial cho đúng ID.

**11. Vì sao test với fake `OrderPolicy.canRead()` luôn true có thể nguy hiểm?**

Nó che lỗi ACL/membership/tenant policy; method AOP có thể pass dù authorization logic thật sai.

**12. `@PreAuthorize` khác `@PostAuthorize` ở đâu?**

Pre-check trước method body; post-check sau method đã chạy và return value được tạo. Post-check không đảm bảo ngăn side effects.

**13. Vì sao không đặt `@PostAuthorize` đơn lẻ trên payment charge?**

Gateway có thể charge trước khi deny; database rollback không hoàn tác network side effect.

**14. `@PreFilter` có nghĩa request chứa ID không hợp lệ sẽ tự fail toàn bộ không?**

Không. Nó có thể lọc phần tử trước method, nên business contract phải quyết định partial allow, reject toàn batch hay no-op.

**15. `@PostFilter` có thay row-level security/pagination ACL không?**

Không. Nó có thể đọc quá nhiều dữ liệu và lộ counts/nested fields; query phải giới hạn tenant và quyền.

**16. Self-invocation ảnh hưởng method security thế nào?**

`this.securedMethod()` thường bỏ qua Spring proxy, do đó có thể không chạy `@PreAuthorize`. Test outer entrypoint để phát hiện.

**17. Mockito mock chính secured service có tốt cho test method security không?**

Không. Mock thường bỏ proxy/annotation; hãy mock dependencies bên dưới Spring-managed proxied service.

**18. Test âm cần assert gì ngoài `AccessDeniedException`?**

Không gọi repository writes, payment gateway, event publisher/queue, không rò dữ liệu/PII; business side effects bằng 0.

**19. Nếu method thiếu scope, exception nào thường gặp?**

`AccessDeniedException` cho authenticated insufficient authority, nhưng no-auth path và framework details có thể khác; assert loại phù hợp và no side effect.

**20. `@WithAnonymousUser` có tương đương SecurityContext null không?**

Không hoàn toàn. Spring có anonymous token; expression `isAuthenticated()` xử lý anonymous theo semantics riêng. Test cả hai khi phù hợp.

**21. `MockMvc.opaqueToken()` kiểm những gì và không kiểm gì?**

Nó giúp test HTTP/method authorization với Authentication giả; không gọi AS, không kiểm RFC 7662 response/expiry/revocation thật.

**22. Làm sao test raw opaque token?**

Gửi `Authorization: Bearer T` qua đúng SecurityFilterChain và dùng mocked remote delegate hoặc AS HTTP stub; verify introspection, principal, method proxy và side effects.

**23. Scope đúng có thay audience validation không?**

Không. Audience xác nhận API intended recipient; method `hasAuthority` chỉ kiểm action authority.

**24. Vì sao token đúng `orders:read` vẫn phải bị chặn với Order tenant B?**

Scope không xác nhận tenant/owner/object ACL. Domain policy phải kiểm tenant binding và quyền với record.

**25. Token bị revoke khi RS đang cache positive 20 giây, method có thể còn allow không?**

Có trong cửa sổ freshness đã chấp thuận nếu thiếu invalidation sớm. Cần test revocation SLO qua cache/AS, không quy lỗi cho `@PreAuthorize`.

**26. AS timeout có nghĩa `active:false` không?**

Không. Token state unknown; không tạo principal, fail closed khi cache miss/expired.

**27. Tại sao một 401/403 từ MockMvc chưa đủ kết luận method security chạy?**

HTTP filter/matcher có thể chặn trước khi gọi service. Cần test direct proxied service hoặc kiểm invocation/side effects.

**28. Async method security cần lưu ý gì?**

Auth context có thể không propagate qua worker threads, advice order có thể khác, job có thể sống sau token expiry/revoke; test context lifecycle và authorization timing.

**29. Reactive method security dùng giống hệt Servlet SecurityContextHolder không?**

Không. WebFlux dựa trên Reactor Context và `@EnableReactiveMethodSecurity`; cần test publisher subscription, cancellation và context propagation.

**30. Một bài test bảo mật hoàn chỉnh chứng minh các bất biến nào?**

Đúng authentication/trust/scope/audience, đúng actor/tenant/object permission, denial không có side effect, lỗi không rò credential/PII, và trạng thái unknown không cấp Authentication.

## Ghi nhớ

**Test method security phải gọi Spring-managed service qua proxy và chứng minh cả ca bị từ chối.** `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `@PreFilter` và `@PostFilter` chỉ hiệu quả khi đặt đúng điểm chặn và đúng AOP path. Test quá đơn giản có thể bỏ qua self-invocation, principal type, SpEL parameter binding, batch side effects hoặc tenant ACL. **Không chỉ assert một exception/403; phải assert repository, payment, event/queue và data exposure**.

**Spring Security Test hỗ trợ `@WithMockUser`, custom `@WithSecurityContext` và `MockMvc.opaqueToken()` để dựng Authentication giả**, hữu ích kiểm method/HTTP authorization nhưng **không kiểm RFC 7662 introspection, issuer/audience/expiry/revocation hay sender proof**. Các điều kiện này cần **raw Bearer → Resource Server filter → validated introspector/AS stub → method proxy** integration tests, có verified cache TTL/revocation tests khi dùng caching.

**Opaque access token là credential mà RS không tự diễn giải claims từ token string.** Việc tạo `SCOPE_orders:read` trong test không chứng minh AS đã cấp scope đó cho đúng user/tenant/API. Bảo vệ đúng là giao của trusted token validation, scope, actor identity, tenant/object ACL, expiry, revocation freshness và sender binding. Mọi AS outage, token unknown, permission failure phải **fail closed**, không tiết lộ tokens/PII trong errors/logs.

### Tài liệu tham khảo

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`/`@PostAuthorize`, authorization managers và permission expressions.
- [Spring Security — Test Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, `@WithSecurityContext`, test context listeners.
- [Spring Security — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` vs `jwt()` MockMvc post-processors.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping và custom validation.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain` và route permissions.
- [Spring Security — Spring Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain/context/exception boundaries.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity` và Reactor Context.
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): self-invocation và proxy limitations.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): Spring Test context và bean fixture setup.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): Jupiter, `@ParameterizedTest` và lifecycle.
- [Mockito — Documentation](https://site.mockito.org/): mocks, spies, call verification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection response, `active`, scope/metadata và caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authentication and security errors.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token misuse và OAuth security.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation semantics.
- [RFC 8705 — OAuth 2.0 mTLS / Certificate-bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Ghi chú kỹ thuật:** Các đoạn code có application-specific `OrdersRepository`, `OrdersAclRepository`, `Caller`, `fixtureBearerAuth`, AS stub, test fixtures và imports phải được hiện thực theo BOM/Java/JUnit/Spring Security version cụ thể. Bài này **chỉ hoàn thành bước tác giả nội dung STEP 4**; chưa chạy Gradle hoặc security integration tests trong workspace và chưa thực hiện **Content QA chuyên môn STEP 6**.











