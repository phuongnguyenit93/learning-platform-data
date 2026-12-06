# Testing Method Security

**Method security** is the authorization control layer at the Java method invocation boundary, typically at the **service/application layer**. In an OAuth 2.0 system using **opaque access tokens**, a Resource Server (RS) can verify the token via **RFC 7662 introspection**, create an `Authentication` with authorities such as `SCOPE_orders:read`, and then Spring Security evaluates `@PreAuthorize`, `@PostAuthorize`, or result filters on each business method call. An authenticated HTTP request **does not** mean the caller is allowed to execute every business operation.

This lesson belongs to the **Testing Spring Security** chapter, **Testing Method Security** topic, of the **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`** module. The module helps distinguish opaque tokens from JWT, understand how Resource Servers verify via introspection, and manage scope, audience, expiration, revocation, caching, and resilient design. The lesson focuses on **testing permissions at methods** and **proving that permission checks actually run**, rather than merely constructing mock principals or receiving HTTP 403.

> **Invariant:** A method test passes when **the right person/workload, right token authority, right resource/tenant, and right action** are permitted; if any mandatory condition fails, the method or side effect is blocked. Yet **`@WithMockUser` or `MockMvc.opaqueToken()` does not prove an opaque token was introspected by the AS, is unexpired, or matches audience**: that must be a separate integration test layer. Tests must know **what they are proving**.

**Scope:** Spring Security Servlet stack with Spring Test, JUnit Jupiter, Mockito, and common method-security techniques. Snippets assume Spring Security 6+, Java 17+, and must be adapted to actual BOM/configurations. Several snippets are **explicitly marked pseudocode**; there is no access to read further source files or run Gradle during this knowledge authoring task. When frameworks change, check docs/APIs and regression tests before production use.

## 1. Learning objectives

After this lesson, you can:

1. Explain how **method security** differs from HTTP filter authorization and OAuth token validation.
2. Enable `@EnableMethodSecurity` and explain why **bean/proxy** matters in tests.
3. Use `@WithMockUser(authorities={"SCOPE_orders:read"})` to test scope permissions in a Spring test context.
4. Distinguish `roles`/`ROLE_` from `authorities`/`SCOPE_`; avoid fake tests granting excessive privileges.
5. Build an **OAuth2 principal fixture** when method expressions read `principal.attributes["tenant_id"]` or `client_id`.
6. Test `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter` per threat model, noting each annotation's limits.
7. Test permission beans/ABAC/ACL, owner, tenant isolation, and object state.
8. Verify denials **do not call repositories, send messages, or commit side effects**.
9. Recognize self-invocation, private/final methods, transaction/proxy boundaries, and async context propagation that cause bypasses.
10. Design a test chain from **unit policy** to **method AOP integration**, **MockMvc scope tests**, and **raw Bearer → AS stub**.
11. Check that multi-resource audience, revocation/cache TTL, AS timeouts, and sender-bound tokens are not skipped.
12. Use parameterized/security matrices, fail-closed tests, and telemetry redaction to provide security evidence.

## 2. Context: Orders API receives an opaque Bearer token

Client sends:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

RS calls Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
```

AS may return illustrative data:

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

Fields `aud`, `iss`, `tenant_id` may not be provided by the AS in every RFC 7662 profile; **if the application requires them, there must be an AS–RS contract and matching validator**. The illustrative `exp` field must be set **in the future relative to the test Clock** when simulating an active token.

RS authenticates via introspection, mapping `scope=orders:read` to `SCOPE_orders:read`, and then the service may require:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    return orderRepository.findById(orderId);
}
```

This snippet **is not enough** to protect tenant/owner data. Method tests must clarify where scope, tenant, and ACL checks are enforced.

## 3. Multi-layer architecture: which test proves what?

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

| Test type | Has Spring method proxy? | Calls AS? | Proves |
|---|---|---|---|
| Pure unit test of permission function | Not needed | No | Pure domain/ABAC rules |
| `@WithMockUser` + `@EnableMethodSecurity` + injected bean | **Yes if wired properly** | No | AOP expression, authorities, denial |
| `@WithSecurityContext` custom `BearerTokenAuthentication` | **Yes** | No | Principal attributes and method policy |
| `MockMvc` + `opaqueToken()` | Possibly if calling through service bean | **No** | HTTP/Service authorization with mock authentication |
| Raw `Authorization: Bearer` + mocked `OpaqueTokenIntrospector` wired into chain | Yes | Stub delegate, **no real AS HTTP** | Filter-to-method wiring and denial |
| Raw Bearer + AS HTTP stub/real test AS | Yes | **Yes** | RFC 7662 parsing, scope mapping, HTTP + method enforcement |
| Full E2E with AS, cache, DB, gateway | Yes | Yes/verified cache | Audience/expiry/revocation/ACL and consistency |

**Do not substitute one type for another.** If using `@WithMockUser` and reporting “revoked tokens are rejected”, that test never checked it. Conversely, a raw Bearer test may pass introspection yet still skip object ACLs if method security is disabled.

## 4. `@EnableMethodSecurity` and the proxy/AOP mechanism

Spring Security supports method authorization via annotations such as:

- `@PreAuthorize`: decides before invoking the method.
- `@PostAuthorize`: decides **after** the method returns a result.
- `@PreFilter`: filters argument collections/arrays/maps/streams per supported profile.
- `@PostFilter`: filters result collections/maps/streams per expression.
- `@Secured`: only works when enabled via `securedEnabled=true`.
- `@RolesAllowed`: only works when `jsr250Enabled=true` and matching JSR-250 dependency/namespace is present.

Configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity // prePostEnabled defaults to true
public class MethodSecurityConfiguration {
}
```

**Do not** blindly mix legacy `@EnableGlobalMethodSecurity` with `@EnableMethodSecurity`. Spring Security 6 uses AuthorizationManager-based method interceptors; configuration/precedence of annotations must follow the BOM.

### Proxy boundary

```text
Caller --> Spring-managed proxy --> method authorization interceptor
                              --> target method

Caller --> new Service() (not managed/proxied)
       --> target method directly
       --> NO method-security advice
```

**If a test manually instantiates `new OrderService()` and calls a method, `@PreAuthorize` has no effect!** That can invalidate both positive and negative tests. Security tests must obtain the **bean from the Spring context**, call from an external caller outside the object itself, and verify advice actually executes.

## 5. Anti-pattern: testing target directly without proxy

```java
@Test
void thisDoesNotTestSpringMethodSecurity() {
    OrderService service = new OrderService(orderRepository);

    service.readOrder("42"); // Calls raw Java object, not Spring AOP proxy.
}
```

A `@PreAuthorize` placed on `readOrder` is mere metadata without an applied method interceptor. You cannot conclude “security passed” when the method is called because the test bypassed all security AOP.

### Checking proxy in the test context

```java
import org.springframework.aop.support.AopUtils;

assertThat(AopUtils.isAopProxy(orderService)).isTrue();
```

**Note:** An AOP proxy assertion is a useful signal; it **does not by itself prove** that exact proxy has the right method security advice. There must be a negative test: token/principal missing scope → exception and **no side effects**.

## 6. Scope authorities: `roles` is not `authorities`

Spring Security Resource Server with opaque tokens typically maps scopes to:

```text
scope = orders:read -> GrantedAuthority("SCOPE_orders:read")
scope = orders:write -> GrantedAuthority("SCOPE_orders:write")
```

`@WithMockUser` has two ways to grant authorities:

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

**Do not assume `@WithMockUser(roles={"orders:read"})` equals `SCOPE_orders:read`.** It creates `ROLE_orders:read` using the default role prefix. In Spring Security Test, when declaring `authorities`, avoid specifying `roles` simultaneously as two grant sources because the API has specific constraints/behavior.

### Important assertions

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

## 7. Minimal service method test: `@WithMockUser`

Suppose there is a Spring-managed service:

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

`OrdersRepository`, `OrderDto`, and `CreateOrderCommand` are **illustrative domain interfaces/classes**; method security requires `@EnableMethodSecurity`.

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

**Requires a repository fixture** returning a sample order for the positive test to run; if the DB is empty and `findRequired` throws NotFound, the test does not prove a security error. The negative test should add `verify(repository, never()).findRequired(...)` to confirm the method did not run.

### Fake test principal differs from real Bearer principal

`@WithMockUser` creates `UsernamePasswordAuthenticationToken` / user-like principal. If a production expression requires `authentication.principal.attributes['tenant_id']` or `client_id`, it may **not work with @WithMockUser**. Use custom `@WithSecurityContext` to create a `BearerTokenAuthentication` fixture, or go through `MockMvc.opaqueToken()` / raw Bearer integration tests.

## 8. Extracting policy functions for pure testing without skipping AOP tests

Instead of writing a long expression, put domain authorization into a bean:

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

`Caller`, `OrdersAclRepository`, and `callerFromVerifiedAuthentication` are application-defined placeholders. The sample only illustrates responsibility boundaries, **is not yet runnable**, and does not prove tokens are verified. In production, the caller adapter must ensure Authentication originates from the trusted RS pipeline, AS issuer/audience/tenant checks, and the exact actor type.

Method:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(String orderId) {
    return repository.findRequired(orderId);
}
```

**Separate two test layers:**

- **Policy unit tests:** scope, tenant/ACL, issuer/actor context, object id, role rules, using a fake repo.
- **Method AOP tests:** injected proxied service, expression resolves bean/argument, denial blocks method, no bypass.

Do not mock `OrderPolicy` returning `true` in **every** test and then claim tenant ACL was tested.

## 9. SpEL `#orderId` must bind properly in tests and production

`@PreAuthorize` uses Spring Expression Language (SpEL). Expressions can reference method parameters by name:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(String orderId) { ... }
```

To bind `orderId` reliably:

- Compile with Java parameter metadata `-parameters` via build configuration.
- Or use Spring Security's `@P("orderId")` on the parameter per API version.
- Test for runtime errors when parameter names are not exposed due to build compiler configuration.
- Avoid relying on `#p0`/`#a0` if refactors change parameter positions without updating expressions.
- Do not take `orderId`/tenant from untrusted user input to **decide permissions** without verifying resource ownership.

Example:

```java
import org.springframework.security.access.method.P;

@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto readOrder(
    @P("orderId") String orderId
) {
    return repository.findRequired(orderId);
}
```

**Negative tests should prove the expression reads the right `orderId`**, e.g., valid read scope yet ACL denies `order-99` → method blocked. If expression parameter binding fails, fix the build annotation/SpEL, **never remove the permission check** to “fix” it.

## 10. Checking ACLs: must not rely solely on `orders:read`

A user in tenant A has token:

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

The token **has sufficient scope** yet **does not belong to the Order's tenant**. Tests must deny even when `@WithMockUser(authorities="SCOPE_orders:read")` is positive.

### Minimal ACL matrix

| Subject | Token tenant | Target tenant | Scope | ACL | Expected |
|---|---|---|---|---|---|
| User A | A | A | orders:read | Owner/readable | Allow |
| User A | A | A | orders:read | Not owner / no sharing | Deny |
| User A | A | B | orders:read | Irrelevant | Deny |
| User A | A | A | orders:write | Read path | Deny unless read granted |
| Admin A | A | B | orders:read | Admin in A only | Deny |
| Machine worker | A | A | orders:read | Client not allowed | Deny |
| User with expired token | A | A | orders:read | Owner | Deny at authentication layer |

**Boundary:** `@WithMockUser` does not carry tenant/issuer attributes per OAuth; use an accurate Bearer-like fixture when testing these conditions.

## 11. Negative tests must prove **zero side effects**

An HTTP 403 does not prove the protected method did not run. A `@PostAuthorize` may block **after** the service already updated the database or sent an event.

Assertions:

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

**This example assumes `repository`/`eventPublisher` are Mockito mocks injected into the proxied Spring bean**, rather than mocking `OrdersService` itself in every test (mocking the service method can skip AOP). `fixtureCommand()` is a test fixture and must be constructed appropriately.

### Additional checks to perform

- Transaction has not committed.
- Cache is not written under an unauthorized resource key.
- Messages/notifications/jobs are not published.
- Sensitive data queries do not run if policy requires deny before I/O.
- Error paths do not create audit records containing PII/cross-tenant data.
- Database stays unchanged even if exceptions are caught/translated by the controller.

**Denial must be enforced before side effects**, especially for write/admin/payment operations.

## 12. `@PreAuthorize`: deny before method body

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:write')"
    + " and @tenantAccess.isMember(authentication, #tenantId)"
)
public void cancelOrder(String tenantId, String orderId) {
    repository.cancel(tenantId, orderId);
}
```

**Key tests:**

1. Missing `SCOPE_orders:write` → denied, repository not called.
2. Right scope, wrong tenant → denied, repository not called.
3. Right scope, right tenant, `orderId` not owned by owner → need object ACL in policy/domain, do not pass merely on tenant.
4. Policy accepts specific user/workload types: do not auto-grant permission to an M2M token with the same scope if business forbids it.
5. Exceptions from `tenantAccess` are handled fail-closed, never turned into `true` in a catch-all.
6. If `cancelOrder` is called from another method **in the same bean** via `this.cancelOrder(...)`, the proxy may be bypassed (see section on self-invocation).

### Watch out for short-circuiting

SpEL `and` short-circuiting may skip the membership lookup when scope is absent; that is a sensible optimization. Yet tests must not assume “the policy calls the repository every time”. What needs confirming is the **exact deny outcome** and **no effects**.

## 13. `@PostAuthorize`: returning a result before checking

Some policies need the returned data to decide authorization:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@PostAuthorize("@orderPolicy.canViewReturn(authentication, returnObject)")
public OrderDto getOrder(String orderId) {
    return repository.findRequired(orderId);
}
```

For example, the policy might inspect `returnObject.tenantId`, `returnObject.ownerId`, or a data classification. However:

- `@PostAuthorize` runs **after the method body**, so the repository read already occurred.
- It can prevent the object from being returned to the caller, yet cannot undo **side effects that already happened**.
- If the method updates data or sends messages before returning, post-check denial does not guarantee rollback of non-transactional effects.
- If the method puts sensitive data into logs/cache before authorization, a 403 error can still cause internal leakage.
- Never use `@PostAuthorize` alone for writes/money transfers.
- For nonexistent objects/null returns, policy must handle consistently, with no NPE/SpEL leakage.

### Proper test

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

**Prefer `@PreAuthorize` + object metadata check prior to querying** when feasible; use `@PostAuthorize` with clear intent and on read-only methods.

## 14. `@PreFilter` and `@PostFilter` for collections: avoiding leaks via lists

Example of a method receiving a list of IDs from the caller:

```java
@PreFilter(
    value = "@orderPolicy.canOperate(authentication, filterObject)",
    filterTarget = "orderIds"
)
public void updateAllowedOrders(List<String> orderIds) {
    orderRepository.updateMany(orderIds);
}
```

`@PreFilter` filters collection arguments, yet **does not guarantee** updating an empty set is meaningful success: business logic might want to **reject the entire request** when any ID is unauthorized, rather than silently dropping items.

Example of a result list:

```java
@PostFilter("@orderPolicy.canViewReturn(authentication, filterObject)")
public List<OrderDto> listOrders() {
    return orderRepository.findCandidateOrders();
}
```

**Risks:**

- The query already read many unauthorized records prior to filtering; may increase memory/PII exposure.
- Pagination/count/totalPages calculated from unfiltered results can **leak record counts**.
- `Page<T>` has different semantics from `List<T>`; `@PostFilter` is not an automatic pagination/tenant-isolation solution.
- Nested objects/relations may contain forbidden data, even if the top-level record is allowed.
- For reactive/streaming responses, materialization and filter placement require separate review.
- Never use post-query filtering to replace **database tenant predicates, RLS/ACL**.

**Tests must assert** exact items, ordering, counts, pagination metadata, nested data, and no unauthorized records/side effects.

## 15. Why is `@WithMockUser` insufficient for opaque token principals?

Method expressions in opaque token systems may read:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
    + "@tenantPolicy.canRead(authentication, #orderId)"
)
public OrderDto readOrder(String orderId) { ... }
```

`tenantPolicy` needs `sub`, `client_id`, `iss`, `tenant_id`, and sometimes `aud` and actor kind. With `@WithMockUser`, `authentication.principal` is typically `UserDetails`, **not `OAuth2AuthenticatedPrincipal`**. Tests may:

- Throw cast/class mismatch errors even when production flows work.
- Accidentally use `username` as `sub`, losing issuer context.
- Mock the entire permission bean and skip testing real principal mapping.
- Fail to notice missing `tenant_id`/`aud`.
- Assign an admin role not equivalent to an access token scope.

### Need two kinds of fixtures

1. **Simple fixture** using `@WithMockUser` when the expression only checks `hasAuthority`/`hasRole`.
2. **Bearer-like fixture** having `BearerTokenAuthentication`/`OAuth2AuthenticatedPrincipal`, when expressions read OAuth attributes or test integration with method policies.

Do not use Bearer-like fixtures to claim the AS verified claims. **Self-created fixtures are assumed trusted data**; the AS contract must still be verified in integration tests.

## 16. Creating a `BearerTokenAuthentication` fixture with explicit attributes

Spring Security Resource Server provides `BearerTokenAuthentication`, an `Authentication` containing the token and principal. Test-only builder pattern:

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

**Explanation:**

- `DefaultOAuth2AuthenticatedPrincipal` supplies properly typed attributes for domain policies.
- `SimpleGrantedAuthority("SCOPE_orders:read")` corresponds to the authority mapped from `scope`, **yet this mapping is a self-granted test fixture**, not proof of an AS response.
- `OAuth2AccessToken` here is synthetic and exists only in the test JVM. Do not log, export, or use this fixture as production credentials.
- Claim `exp` derives from `Instant.now()` so the fixture stays unexpired, yet **method security does not check `exp` automatically** just because the field exists.
- `BearerTokenAuthentication` lets adapter tests read a principal type closer to production than `@WithMockUser`.
- If the project uses a custom principal converter/authority mapper, also test real fixtures passing through the converter; do not hardcode false assumptions.
- `List.of("orders-api")` is the **assumed** intended audience, and method tests do not verify audience automatically unless service policy checks it.

## 17. Using `@WithSecurityContext` to create an annotation for opaque tokens

To avoid manually setting/clearing SecurityContext in every test, a custom annotation can be created in the **test source set**:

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

### Limitations

- Custom `@WithSecurityContext` runs when the Spring Security Test context/listeners are active. In plain JUnit without Spring Test extensions, the annotation has no effect automatically.
- The factory builds a fake principal from test code: **does not introspect the AS**.
- The sample defaults to tenant A; if tenant B/subject/workload is needed, expand annotation parameters **per contract** and construct matching synthetic attributes.
- Do not use fixture `tenant-a` in a tenant B negative test and conclude production code checks tenant properly if `orderPolicy` was mocked to return true.
- Verify context lifecycle under parallel tests, custom extensions, and async execution.

## 18. Testing `SecurityContextHolder` directly: use only when genuinely needed

With parameterized tests, Authentication can be built per case:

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

**Do not call `SecurityContextHolder.getContext().setAuthentication(...)` and forget cleanup.** JUnit may run multiple tests on the same worker thread, causing later tests to **inherit authorities from earlier tests** and produce false positives. Spring Security Test's `WithSecurityContextTestExecutionListener` manages context for annotations properly, yet when you **set context manually**, ensure test isolation yourself.

### When running parallel tests

- Do not share static mutable `SecurityContext` between tests.
- Do not enable `MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL` just to “help tests pass”.
- Create fixtures per invocation, do not reuse mutable Authentications.
- Include regression tests when the JUnit pipeline runs parallel/reused threads.
- Do not assign user A's OAuth principal to a thread processing job B.

## 19. Parameterized tests: building a scope × tenant × ACL matrix

A method permission decision is a candidate for `@ParameterizedTest`:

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

### JUnit parameterized pseudocode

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

`fixtureBearerAuth`/`installContextAndRestore` are **test helpers you must implement**, not built-in APIs. If the fake ACL is stubbed to `true` for every case, the table proves nothing about tenant/owner; simulate ACL logic **data-driven** and verify permissions by method parameter.

### Test exact scope semantics

- `orders:read` does not automatically imply `orders:write`.
- `orders:write` does not necessarily imply `orders:read`.
- `billing:read` grants no Orders permissions.
- Authority matching is usually **case-sensitive**.
- Role `ROLE_ADMIN` is not automatically scope `SCOPE_orders:read`.
- For a “read or admin” policy, admin authority must be verified for the **exact tenant/resource**.

## 20. Unit-testing permission beans/PermissionEvaluator and Spring AOP separately

If a policy is structured as:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
    + "@orderAccess.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) { ... }
```

Separate:

**Test 1 — Permission logic** (no Spring context needed):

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

**Test 2 — AOP wiring** (needs Spring):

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

These fake classes are **examples**, needing appropriate implementations. The goal is testing both the **policy truth table** and **the expression invoked by the proxy**.

### `PermissionEvaluator`

Some applications use `hasPermission(#orderId, 'Order', 'read')` with a custom `PermissionEvaluator`. Test:

- `targetId`/`targetType` are accurate and unambiguous.
- Permission checks use the trusted principal, not caller headers.
- ACL denies when object is nonexistent/cross-tenant.
- ACL dependency failures **never return true**.
- ACL cache is partitioned by tenant/issuer/resource with an invalidation policy.
- SpEL root/bean/wiring works properly on the proxy.
- Public errors do not log internal owner/tenant details.

## 21. Self-invocation: why can `this.securedMethod()` bypass?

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

In Spring AOP proxy mode, internal calls via `this` typically **do not pass through the proxy interceptor**. If `processBatch` is called from a controller without its own policy, the caller can cancel orders even though `cancelOne` is annotated.

### Deliberate “trap” test

```text
Given authenticated principal with only SCOPE_orders:read
When calling proxied ordersService.processBatch(["order-42"])
Then operation MUST NOT cancel order
```

If the test detects repository.cancel was called, **it caught the bypass**. Do not change the test to call `ordersService.cancelOne(...)` directly and see a denial; the bug lies in the batch call path.

### Architectural fixes

- Place authorization directly on the **entry-point method `processBatch`** with a policy for the whole batch.
- Or extract `cancelOne` into **another Spring bean** and inject its proxy, avoiding `this`.
- Or use a programmatic `AuthorizationManager` at a tested domain boundary.
- Do not rely on circular self-injection without understanding lifecycle and proxies.
- Do not assume “AOP works on all private methods”.

## 22. Private/final methods, visibility, and proxy types

`@PreAuthorize` only executes when the method matches the interception mechanism:

- **Private methods** cannot be intercepted by Spring proxy advice like public APIs.
- **Final methods** on class-based proxies cannot be overridden, so they usually receive no advice.
- **Final classes** may be incompatible with CGLIB subclass proxies; interface-based proxies have different traits.
- **Interface vs implementation annotations** have semantics depending on JDK proxies, inheritance, and version; test on the real proxy.
- **Non-Spring-managed objects** are not automatically covered by method AOP.
- **Self-invocation** can bypass the proxy even if the method is public and non-final.

### Example test must exercise the right call path

```text
Controller -> injected IOrderService proxy -> method
                      PASS security expected

Test -> new OrdersService() -> method
                      NOT an AOP test

Service.methodA -> this.methodB (annotated)
                      MAY BYPASS methodB advice
```

**Tests must not merely assert annotation presence via reflection**. Invoke the Spring-managed bean and verify negative cases execute no domain code.

## 23. Mockito: mock dependencies, never mock the protected service itself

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

Mocking `OrdersService` replaces the implementation/proxy and usually has no method-security advice. Mockito merely returns the stubbed value.

### Better

- Autowire the **proxied service bean**.
- Mock/fake **repositories, event publishers, external services, ACL storage** as needed to verify side effects.
- With `@MockitoBean` (newer Spring Framework Test) or `@MockBean` (older Spring Boot), understand which bean the tool replaces; **never replace the secured service**.
- Use `@SpyBean`/`@MockitoSpyBean` only when understanding proxy wrapping and spy/proxy interplay; better to verify dependency calls.
- Have at least one negative test where **the controller/service method does not execute**.
- If `@EnableMethodSecurity` is missing, negative tests must **fail** (or assert security proxy presence) rather than passing accidentally.

## 24. Transaction boundaries and `@PostAuthorize`: testing real side effects

A protected write:

```java
@Transactional
@PostAuthorize("@policy.canSeeReturn(authentication, returnObject)")
public OrderDto chargeAndReturn(String orderId) {
    paymentGateway.charge(orderId);       // External side effect.
    repository.savePayment(orderId);
    return repository.getOrder(orderId);
}
```

**Dangerous** because `@PostAuthorize` runs after the method body. Even if the transaction rolls back the database under certain exception/AOP ordering scenarios, **the external `paymentGateway.charge` cannot be undone by a database rollback**.

### Tests must confirm

- Unauthorized users are rejected **before** calling the payment gateway.
- Mockito test `verify(paymentGateway, never()).charge(...)`.
- Database commits no unauthorized payment.
- Message broker receives no event.
- Retries/circuit breakers do not re-invoke a transaction that already caused side effects.
- If output checking is required, use `@PreAuthorize`/domain policy before writing or separate immutable reads & post-filter layers cleanly.
- With Spring AOP, ordering between `@Transactional` and method security advice can affect rollbacks/exceptions; **test transaction commits and external calls on the integration topology**, do not guess.

**Do not solve the bug merely by changing exception mapping**. Block the action before it happens.

## 25. Exception types: assert accurately without over-locking versions

When an authenticated principal lacks authority and a `@PreAuthorize` method denies, callers via Spring proxy typically receive **`AccessDeniedException`**. When there is no authentication, the specific class may be an authentication-related exception or access-denied depending on interceptor/config/security context.

### Tests should assert

```java
@Test
@WithMockUser(authorities = {"SCOPE_billing:read"})
void ordersReadIsDenied() {
    assertThatThrownBy(() -> ordersService.read("order-42"))
        .isInstanceOf(AccessDeniedException.class);
}
```

### For unauthenticated callers

```text
SecurityContextHolder has no Authentication
 -> method should not run
 -> security exception according to configured Spring policy
 -> repository not called
```

Without auth, tests do not necessarily have to assert `401` — **plain Java method invocations return no HTTP**. HTTP status is mapped at another web/security boundary, where an authentication exception usually becomes 401 while access denied for an authenticated principal becomes 403.

**Do not use overly broad `assertThrows(Exception.class)`**: a NullPointerException in the method/fixture can make a negative test pass even when security is broken. Assert `AccessDeniedException` for authenticated denials and check **zero side effects**.

## 26. `@WithAnonymousUser` and missing authentication cases

Spring Security Test supports `@WithAnonymousUser` to simulate an anonymous principal. Depending on `AnonymousAuthenticationToken`, `isAuthenticated()` may return true at the API level, yet **Spring Security expression `isAuthenticated()` has semantics excluding anonymous**. Therefore:

```java
@PreAuthorize("isAuthenticated()")
public String viewPrivate() { ... }
```

Should be tested:

```java
@Test
@WithAnonymousUser
void anonymousCannotCallPrivateMethod() {
    assertThatThrownBy(
        () -> service.viewPrivate()
    ).isInstanceOf(AccessDeniedException.class);
}
```

**No SecurityContext** differs from anonymous; test separately. Exception classes vary by framework/version, so if assertion classes change across versions, verify the exact behavior rather than changing to a catch-all.

**Risk:** a custom permission method checking `auth.isAuthenticated()` directly might treat `AnonymousAuthenticationToken` as authenticated. Use Spring trust resolvers/`isAuthenticated()` expressions or check a trusted actor context instead of looking solely at the boolean.

## 27. `@PostFilter` with pagination, counts, and nested data

Suppose a list orders endpoint returns:

```json
{
  "items": [{"id":"a-1","tenant":"A"}],
  "totalElements": 243,
  "totalPages": 25
}
```

If 243 is the count of orders **across all tenants** while `items` was `@PostFilter`ed down to 1 item, the caller still learns other tenants' aggregate counts.

### Testing strategy

1. Seed repo Orders A: 2 records; Orders B: 5 records.
2. Log in as tenant A with `SCOPE_orders:read`.
3. Call list method through proxy.
4. Assert **only** 2 A records visible.
5. Assert `totalElements=2`, `totalPages` matching A records, not 7.
6. Assert nested owner/contact/payment data contains no B.
7. Prevent count/search errors from leaking B.
8. Put tenant predicate/ACL **inside the query** instead of filtering only after fetching.
9. For large lists, verify perf/memory do not scale with total cross-tenant data.
10. If the method only returns a List, do not assume HTTP Page metadata is automatically protected.

**Post-filtering is supplementary defense**, not a replacement for pre-query data isolation. A positive method test returning the right `List` can still have overall HTTP responses leaking counts.

## 28. MockMvc `opaqueToken()`: tests web/method authorization, not AS

Spring Security Test provides request post-processor `opaqueToken()` to construct a simulated `Authentication` for a request. Pattern:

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

**Assumption:** The controller calls through the **Spring-managed proxied OrdersService**, the repository has fixture data, and ACL permits the positive request. If the controller mocks `OrdersService` directly, 403 only proves the HTTP route rule, **not `@PreAuthorize` on the service**.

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

**This is still a mock principal:** does not call `OpaqueTokenIntrospector`, does not prove AS issued issuer/audience/scope, and does not know whether the token was revoked/expired. Use it to test **authorization decisions assuming a valid Authentication**.

### Prove the method layer, not just the HTTP matcher

To ensure `@PreAuthorize` actually participates, have a test where the HTTP layer lets the authenticated request reach the service while the **method layer** denies by tenant/object policy; verify repository/event publisher did not run. If the HTTP matcher denies beforehand, the service method was never called and that 403 cannot count as a method security test.

## 29. Raw Bearer integration: from HTTP filter through introspection to proxy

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

### Real request test

```java
mockMvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer synthetic-orders-token"))
    .andExpect(status().isOk());
```

**Do not combine `opaqueToken()` post-processor with raw Bearer in the same test.** If the test also injects `@WithMockUser` context into the filter, the request can branch unexpectedly. Use an AS HTTP stub or a properly wired mocked remote delegate, asserting `introspect("synthetic-orders-token")` executed.

### Two types of integration

- **Mock remote delegate:** tests filter, audience wrapper, authority mapping, and method proxy; **does not** test TLS/HTTP/JSON introspection wire format.
- **AS HTTP stub:** tests `POST /introspect`, caller authentication, `active` JSON type, scope parsing, issuer/audience/expiry validation, method layer, and no-side-effect denials.

**Do not mock the audience/expiry wrapper too**, as it hides the bugs you want to catch. If two `OpaqueTokenIntrospector` beans exist, use `@Qualifier` or `.introspector(validated)` DSL and verify the real chain; a bean merely existing in the context does not prove Spring Security uses it.

## 30. Testing audience, scope, and expiry from AS response

Illustrative response:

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

**Do not hardcode a past `exp` timestamp in positive tests.** Use a fixed/test Clock and generate future `exp` epoch seconds, while negative expired tests use past timestamps.

| AS result | HTTP request | Method/handler | Expected |
|---|---|---|---|
| Active, correct aud/iss, read, ACL allow | GET Orders | Read method | Allow |
| Active, `billing:read` only | GET Orders | Requires orders:read | Deny |
| Active, aud Billing | GET Orders | **Not reached** | Invalid resource/token |
| Active, exp past | GET Orders | **Not reached** | Deny expired |
| `active:false` | GET Orders | **Not reached** | Deny inactive |
| Active, tenant B, route tenant A | GET Orders A | Validator/ACL deny | Deny |
| AS timeout/5xx | GET Orders | **Not reached** | Fail closed |
| Active, valid scope, ACL revoked | GET Orders | Method ACL deny | No read effect |
| Active, read-only token | POST Orders | Write check | No save |

**Method tests with `@WithMockUser` do not prove issuer/audience/exp.** They require filter/adapter integration; methods can see a constructed principal even when source data is unreal.

## 31. `@WithUserDetails` fits session actors, does not replace Bearer fixtures

`@WithUserDetails` loads a `UserDetails` from `UserDetailsService` per Spring Security Test context:

```java
@WithUserDetails("internal-admin")
@Test
void internalAdminMethodCanBeChecked() {
    // Scope of this test: UserDetails/role-based authorization.
}
```

In an opaque Resource Server, the principal may be `OAuth2AuthenticatedPrincipal` with `sub`, `client_id`, `iss`, `aud`, and `tenant_id`. `UserDetails` **does not automatically carry this contract**. Do not use a user database to pretend RFC 7662 was checked.

For hybrid apps with session UI and Bearer API, test **the two actor kinds separately**, without letting UI `ROLE_ADMIN` grant Bearer API permissions against the design. Check both `SecurityFilterChain` matching and method policies.

## 32. Multi-tenant method security: scope is insufficient to read another tenant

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

The `tenantAccess` component must read the **trusted principal context**; `tenantId` from the route is only the target the caller wants to access, not permission itself. `findAuthorized` must apply tenant/owner ACLs in the query.

### Mandatory matrix

1. Token A + route A + read + owner A → allow.
2. Token A + route B + read → deny.
3. Token B + route A + read → deny.
4. Token A + write only + read endpoint → deny.
5. Token A + read + order belonging to tenant B → deny.
6. Admin A + target B → deny.
7. M2M client allowed A only + target B → deny.
8. Tenant A suspended + active cached token → domain policy denies.
9. Two issuers with identical `sub` → do not merge principals.
10. Missing `tenant_id` from AS when contract requires → no authentication; method not reached.

Method tests create tenant A/B fixtures to test policy; **raw Bearer integration** proves real tokens are verified for the right tenant/audience at the adapter.

## 33. Multiple Resource Servers: method scope does not replace audience

Orders and Billing share an AS:

```text
T_orders: aud=orders-api, scope=orders:read
T_billing: aud=billing-api, scope=billing:read
```

Billing service:

```java
@PreAuthorize("hasAuthority('SCOPE_billing:read')")
public InvoiceDto readInvoice(String invoiceId) { ... }
```

A `@WithMockUser(authorities="SCOPE_billing:read")` test can pass the method even if a fixture deliberately carries `aud=orders-api`. This is a **limitation of method unit tests**, not meaning `@PreAuthorize` checks audience automatically.

**Test two layers:** method authority/ACL; a raw Bearer Orders token sent to Billing must **be rejected before the method** by AS resource policy/audience validator. Orders' introspection cache must not be reused at Billing if trust contexts differ. For downstream calls, use client credentials/token exchange to get a Billing-scoped token; never forward raw Orders tokens.

## 34. Machine-to-machine and delegated users with identical scopes yet different actors

A Billing API may receive a `billing:charge` token from an end-user or from `settlement-worker`:

| Actor | Authority | Domain permission | Result |
|---|---|---|---|
| Delegated user U | billing:charge | Owner/account approval | Allow |
| Delegated user U | billing:charge | No approval | Deny |
| Worker W | billing:charge | Allowlisted client + permitted account | Allow |
| Unknown worker | billing:charge | Client not allowed | Deny |
| Worker no end-user `sub` | billing:charge | Workload path policy | No NPE/fake user |
| Delegated user | billing:read only | Any | Deny charge |

Method policies must distinguish actor kind, `client_id`, `sub`/issuer, tenant/account, fraud/idempotency. **Do not automatically set `sub=client_id`**, and do not map broad roles from client-declared scope names.

## 35. Expiration/revocation/caching: limits of what method tests can observe

```text
t=00 AS introspection active=true, exp+600s, scope orders:read
t=01 RS caches positive response for 20s
t=05 AS revokes token
t=08 cache hit may still construct Authentication;
     @PreAuthorize could permit if domain policy still allows
t=21 cache expired; AS active:false -> no Authentication
```

If revocation must take effect within 2 seconds, a 20-second TTL **does not meet the security SLO** without reliable early invalidation. `@WithMockUser` method tests do not prove revocation.

Separate coverage:

- **Method test:** Given valid Authentication, scope/tenant/ACL allows or denies.
- **Introspection cache test:** TTL does not exceed `exp`, policy version/revocation events invalidate.
- **AS integration test:** `active:false` → no principal, method does not run.
- **Domain policy test:** User loses membership while token remains cached active → deny per freshness contract.
- **Sender constraint test:** wrong mTLS/DPoP proof → no method invocation.

## 36. AS outage: method tests do not replace the fail-closed authentication layer

With opaque access tokens, a cache miss may require remote AS introspection. When the AS cannot return a valid status, **there is no evidence to create an authenticated principal**.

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

### Exact distinction

| AS outcome | Can new token authentication succeed? | Outcome |
|---|---|---|
| `200 {"active":true}` and valid resource metadata | Yes | May create Authentication |
| `200 {"active":false}` | AS confirms inactive | Deny |
| AS HTTP 401 due to wrong RS credentials | No | Unknown/dependency failure |
| AS HTTP 5xx or 429 | No | Unknown/dependency failure |
| TLS/DNS/connect/read timeout | No | Unknown/dependency failure |
| Wrongly typed JSON `active:"true"` | No | Reject protocol error |
| Verified cache within TTL and allowed by policy | Has previously verified data | May use with bounds |

**Never write `catch (Exception) return principalWithScope("SCOPE_orders:read")`**. `@PreAuthorize` methods will see that fake authority and may allow. A **raw Bearer integration test** must simulate AS errors, assert zero Authentication created, service call count 0, and DB unchanged.

### HTTP status differs from direct method exceptions

AS outages may be custom-mapped by the application to a safe 503 or return 401 per framework entry point; **never assert 503 by default**. Plain Java method calls do not return HTTP statuses themselves. Test at the right layer, avoiding `assertThat(status).is503()` in pure service tests.

## 37. Losing SecurityContext across threads: do async tests need request permissions?

Servlet Spring Security typically stores SecurityContext via ThreadLocal. Yet methods running on `@Async`/thread pools may execute **after the request thread has returned**:

```java
@Async
@PreAuthorize("hasAuthority('SCOPE_reports:export')")
public CompletableFuture<Report> export(String reportId) {
    return CompletableFuture.completedFuture(
        reports.create(reportId)
    );
}
```

Because multiple advisors are involved, the order of `@Async` and method-security advice must be tested **on the real configuration**, never assuming permissions are checked on the request thread or worker thread.

### Test scenarios

1. Caller has `SCOPE_reports:export`; export allowed when domain policy passes.
2. Caller only has `SCOPE_orders:read`; export denied, report not created.
3. Missing SecurityContext on worker thread → does not fail open.
4. Executor reuses thread serving user A then user B → context A is not retained.
5. Task runs after token `exp`/revocation → apply background job authorization lifecycle.
6. Exceptions in `CompletableFuture`/`Mono` do not leak raw tokens in logs.
7. Controlled executor/test scheduler instead of `Thread.sleep`.
8. If using `DelegatingSecurityContextAsyncTaskExecutor` or equivalent, test propagation and cleanup.

**Do not set `SecurityContextHolder.MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL` to “fix” async tests**, as it can share identities across threads unintentionally.

## 38. SecurityContext lifecycle: test isolation is critical

Tests run sequentially on worker threads; failing to clear `SecurityContextHolder` lets the previous test's authorities bleed into the next test.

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

- `@WithMockUser`/`@WithSecurityContext` has a test listener managing lifecycle in Spring test contexts.
- If setting context manually or running code on separate threads, clean up properly yourself.
- Do not reuse static mutable Authentications across tests.
- Parallel JUnit requires isolated fake repositories/fixtures.
- Do not share a `lastPrincipal` singleton or cache session Authentication to “speed things up”.
- Some test frameworks copy context to child threads; check the exact strategy, never assume.
- Do not print the entire `SecurityContext` object on assertion failure; it may contain tokens/PII.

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

An isolation bug can cause many other permission tests to produce **false positives**, especially when the suite runs in varying orders.

## 39. Reactive `@EnableReactiveMethodSecurity` is a different pipeline

Spring WebFlux uses Reactor Context for SecurityContext, not just Servlet ThreadLocal:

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

Test skeleton:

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

**Not yet standalone runnable:** requires imports, Reactor Test, mocked reactive repo, reactive proxy context, and Order fixture. With WebFlux you must also test **subscription time**, `Mono.empty()`, error paths, cancellation, context loss, and zero business side effects. Do not copy Servlet `@WithMockUser` tests verbatim and trust they cover every reactive publisher.

**Opaque tokens in reactive resource servers** typically use `ReactiveOpaqueTokenIntrospector`; test raw Bearer/AS at the WebFlux layer using matching APIs, without confusing it with Servlet `OpaqueTokenIntrospector`.

## 40. Error semantics and confidentiality when a method is denied

A method policy may throw an exception:

```java
@PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
public OrderDto getOrder(String orderId) { ... }
```

**Do not echo** exception messages if they contain:

```json
{
  "error": "forbidden",
  "message": "Order 42 belongs to bob@tenant-b.example",
  "required_role": "TENANT_B_FINANCE_ADMIN"
}
```

### Check both sides

- **Authorization:** No principal/insufficient scope/ACL deny, repository not called.
- **Confidentiality:** Generic 403/404 body, disclosing no owner/tenant/role/email.
- `WWW-Authenticate` has appropriate Bearer semantics, no raw token, AS client secret, introspection JSON, or stack traces.
- AS 401 from wrong RS credentials is not copied as `invalid_token`/AS body to the caller.
- Logs/traces do not dump `Authentication`, principal attributes, or tokens.
- `request_id` is for correlation only; having an ID must not grant access to internal logs.
- Test HTTP headers and bodies separately, plus redaction at gateway/APM if present.

**A 403 is not automatically safe** if the error body/trace exposes another tenant's metadata.

## 41. Threat model: flaws in method-security tests

| Threat | Anti-pattern | Potential wrong outcome | Required test |
|---|---|---|---|
| Missing AOP | `new Service()` | Test thinks annotation applies when it doesn't | Proxy/negative test |
| Self-invocation | `this.cancelOrder()` | Bypasses `@PreAuthorize` | Test outer entrypoint |
| Wrong mock | Mocking secured service bean | No method advice | Autowire service proxy |
| Wrong authority | `roles={"orders:read"}` | `ROLE_` vs `SCOPE_` | Exact authority matrix |
| Mock principal mismatch | `@WithMockUser` instead of Bearer claims | Does not test tenant/issuer/actor | Bearer fixture |
| AS validation bypass | `opaqueToken()` only | Wrong-aud/expired token can pass | Raw Bearer integration |
| Cross-tenant access | Checking scope only | IDOR/data leak | Tenant ACL table |
| Multi-RS replay | Orders token used at Billing | Lateral movement | Audience validator test |
| Side effect before deny | `@PostAuthorize` on write | Charge/save still happens | Never-called dependencies |
| Filter order mismatch | HTTP 403 before method | Test does not exercise service annotation | Method layer verification |
| Context leakage | Static `SecurityContext` | User B inherits A | Parallel/reused thread tests |
| Revocation lag | Cache holds `active:true` too long | Method still allows revoked token | TTL/invalidation tests |
| AS outage fail-open | Fabricated principal on timeout | Unauthorized 200 | Fault injection |
| Unsafe exception | Error contains `sub`/owner/secret | Privacy breach despite 403 | Header/body/log tests |
| Over-mocking ACL | Policy always returns true | False confidence | Independent policy unit tests |
| Stale membership | Revoked role still cached | Old permission persists | Freshness/revision tests |

**Choose test scenarios from the real threat model**, rather than measuring coverage solely by annotation counts or 200/403 response statuses.

## 42. Case study A: `@PreAuthorize` present yet self-invocation bypasses

**Simulated context:** Service:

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

Test developer writes:

```text
call injected inventoryService.adjustOne("SKU-1")
with SCOPE_inventory:read
Expected: denied  -> passes
```

However, the real endpoint calls `adjustBatch` with `SCOPE_inventory:read`. Self-invocation `this.adjustOne` skips the method proxy advice, and inventory is modified.

### Proper testing

- Send the command to the **exact entrypoint `adjustBatch`** using a principal lacking scope.
- Verify `stockRepository.increment` is not called.
- Test `@PreAuthorize` on the outer batch or extract the method to another bean.
- Check HTTP controller routes expose no alternative code paths.
- Do not fix merely by adding Mockito stubs/returning 403 from the controller after updating.

**Lesson:** A negative test passing on one method does not prove every call path to the implementation goes through the proxy.

## 43. Case study B: token has right scope yet wrong tenant still reads Order

**Simulated context:**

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

Test `@WithMockUser(authorities={"SCOPE_orders:read"})` returns 200 with Order fixture A, without a B negative case. Production suffers IDOR.

### Fix and test

1. With strict per-tenant audience, AS/RS introspection must reject T_A at B **before the method**.
2. Even with shared audience, token tenant binding/membership and object ACL in domain policy must deny B.
3. `@PreAuthorize`/policy bean reads trusted principal and `orderId`, never trusting self-declared `X-Tenant`.
4. Repository query includes tenant predicate and owner/ACL.
5. Test T_A→A own, T_A→A other, T_A→B own/nonexistent.
6. Test HTTP 403/404 does not disclose B's owner/tenant.
7. Test `read` does not call repository for denied operations when precheckable.

**Lesson:** Scope governs operation kind, not record/tenant. Both method and AS/resource validation are needed.

## 44. Case study C: `@PostAuthorize` after sending payment

**Simulated context:**

```java
@PostAuthorize("@billingPolicy.canView(authentication, returnObject)")
@Transactional
public Receipt charge(String accountId, Money amount) {
    gateway.charge(accountId, amount);
    repository.saveCharge(accountId, amount);
    return receipt(accountId);
}
```

The test only checks the denied response, without verifying payment side effects. When policy denies, external `gateway.charge` already ran.

### Remediation

- Move `billing:charge`, account ACL, and actor risk policy authorization into a **precondition before the gateway call**.
- Test `verify(gateway, never()).charge(...)` across all denied cases.
- Integration test transaction commit/rollback and idempotency.
- Do not trust `@Transactional` to roll back external network side effects.
- For output post-checks if needed, separate read-only queries from mutations.
- AS outages/failures must block before transactions produce effects.
- For money transfers, test fraud/step-up authorization and double-charge prevention separately.

**Lesson:** Method security must be placed at the **right point** to block side effects, not merely strip the right to receive results.

## 45. Case study D: test using `opaqueToken()` falsely claims “tested revoked token”

**Simulated context:** Developer runs:

```java
mockMvc.perform(get("/api/orders/42")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Then writes “revoked tokens are still blocked properly thanks to `@PreAuthorize`”. Yet the test has no token revocation and makes no AS call.

### Proper test

1. Raw Bearer `T` through `BearerTokenAuthenticationFilter`.
2. AS stub initially returns `active:true` with matching scope/audience/exp.
3. If caching is enabled, measure positive TTL and use fake Clock/ticker.
4. AS revokes; stub returns `active:false` for the next introspection.
5. After TTL/invalidation, request T is blocked **before the method**.
6. Verify Orders service/repository is not invoked when revoked.
7. Repeat with AS timeout to confirm no principal, no fail-open.
8. Test mTLS/DPoP proofs if token is sender-constrained.
9. Do not report “immediate revocation” if cache policy permits a stale window >0.

**Lesson:** Mock principal tests verify authorization given an **identity assumed valid**, not token lifecycle.

## 46. Matrix of 110 test cases for method security and opaque tokens

This is a **test plan**, not a claim every case has been executed. Scenarios span multiple layers: unit policy, Spring AOP/method integration, MockMvc, AS HTTP stub, gateway, cache, database, and fault injection. For denied cases, always verify **no side effects, no cross-tenant data, no fake principal**; status codes only carry meaning at the HTTP layer.

| # | Scenario | Expectation/checkpoint |
|---:|---|---|
| 1 | `@EnableMethodSecurity` enabled | Spring proxy has method advice |
| 2 | `@EnableMethodSecurity` omitted | Negative regression detects permissions unenforced |
| 3 | Using `new OrdersService()` | Must not count as a method security test |
| 4 | Using injected Spring OrdersService bean | Advice runs when method is called |
| 5 | AOP proxy exists yet wrong annotation | Negative test catches it, not just proxy assertion |
| 6 | `@WithMockUser` has `SCOPE_orders:read` | Read method via proxy allowed per ACL |
| 7 | `SCOPE_orders:write` only calling read | Deny |
| 8 | `SCOPE_billing:read` only calling Orders read | Deny |
| 9 | `ROLE_ADMIN` only calling Orders read | Deny unless explicit policy allows |
| 10 | `roles={"orders:read"}` | Do not confuse `ROLE_` with `SCOPE_` |
| 11 | Authority case mismatch | Deny per exact string policy |
| 12 | Duplicate authority | Does not multiply privileges |
| 13 | Empty authorities | Deny protected method |
| 14 | Anonymous caller to private method | Deny |
| 15 | No SecurityContext on method call | Deny / security exception |
| 16 | Context retained from previous test | Isolation test detects |
| 17 | Principal `UserDetails` cast to OAuth principal | Test detects type mismatch |
| 18 | Bearer fixture has `OAuth2AuthenticatedPrincipal` | Policy reads attributes safely |
| 19 | Bearer fixture missing `sub` when user required | Deny, no fake user |
| 20 | M2M principal without user `sub` | Client actor policy handles properly |
| 21 | Bearer fixture issuer A | Policy uses right issuer/trust context |
| 22 | Issuer B, same `sub` as issuer A | Do not merge identities |
| 23 | Bearer principal tenant A | Usable only for tenant A |
| 24 | Right scope, tenant mismatch | Deny |
| 25 | Right scope, same tenant, different order owner | Deny |
| 26 | Right scope, same tenant, valid owner/read grant | Allow |
| 27 | Membership just revoked | Domain policy denies per freshness contract |
| 28 | Tenant suspended | Domain policy denies |
| 29 | Tenant A admin accessing tenant B | Deny |
| 30 | Cross-tenant data in error message | Confidentiality test fails |
| 31 | `#orderId` bound properly with `@P` | Permission check selects exact object |
| 32 | Build missing `-parameters` and no `@P` | Test catches binding error |
| 33 | SpEL references wrong permission bean name | Test fails, no bypass |
| 34 | `@PreAuthorize` missing scope | Method body does not run |
| 35 | `@PreAuthorize` ACL deny | Repository read/save not called |
| 36 | ACL policy throws exception | Fail closed, no true fallback |
| 37 | ACL dependency timeout | Deny/dependency classification, no unauthorized call |
| 38 | Mock permission bean always true | Must not be used as proof of ACL correctness |
| 39 | Unit policy function actor A/record B | Deny |
| 40 | Unit policy function allowed actor/record | Allow |
| 41 | `@PostAuthorize` denies returned private record | No response data leak |
| 42 | `@PostAuthorize` method reads private object before deny | Audit I/O/exposure, dedicated policy |
| 43 | `@PostAuthorize` on payment mutation | Security test detects side effect |
| 44 | `@PreFilter` drops unauthorized IDs | Only permitted IDs processed if filtering semantics allowed |
| 45 | `@PreFilter` drops all IDs | App decides empty/no-op vs controlled error |
| 46 | `@PostFilter` list Orders A+B | Only Orders caller has permission for |
| 47 | Pagination total count leaks tenant B | Test fails |
| 48 | Nested email/payment field slips past post-filter | Test fails |
| 49 | Batch update belonging to another tenant | Does not update unauthorized records |
| 50 | `this.securedMethod()` self-invocation | Outer entrypoint test detects bypass |
| 51 | Protected private method | Do not assume it gets proxy advice |
| 52 | Protected final method with class-based proxy | Test detects limitation |
| 53 | Final class unproxiable | Startup/integration test fails clearly |
| 54 | Interface annotations and implementation mapping | Test right version/proxy type |
| 55 | Proxy invoked from controller | Method advice actually executes |
| 56 | SecurityFilterChain blocks before service | Do not attribute HTTP 403 to method layer |
| 57 | HTTP matcher lets request reach service | Negative method test verifies advice |
| 58 | Mocked secured service bean | Detects missing AOP coverage |
| 59 | Mock repository beneath proxied service | Verify zero side effects |
| 60 | Mock event publisher beneath service | Publishes no unauthorized event |
| 61 | `@Transactional` + denied `@PreAuthorize` | No DB commit |
| 62 | `@PostAuthorize` + external gateway charge | No charge prior to authorization |
| 63 | DB rolls back yet message already published | Side-effect test fails |
| 64 | API GET Orders with `opaqueToken()` read scope | Tests coarse-grained authz |
| 65 | API GET Orders with `opaqueToken()` billing scope | 403 per policy |
| 66 | `opaqueToken()` fixture has wrong aud | Do not treat as introspection validation test |
| 67 | `@WithMockUser` fixture expired `exp` | Do not treat as token-expiry test |
| 68 | Raw Bearer header traverses filter | Introspector invoked |
| 69 | Raw Bearer missing token | Protected route does not enter method |
| 70 | Raw Bearer malformed | Deny, creates no Authentication |
| 71 | AS HTTP 200 `active:true`, valid claims | Scope/tenant method policy runs |
| 72 | AS HTTP 200 `active:false` | Method never reached |
| 73 | AS `active:"true"` string | Protocol reject, no principal |
| 74 | AS response missing `active` | Protocol reject |
| 75 | AS wrong audience Orders token at Billing | No Billing method invocation |
| 76 | AS right scope yet foreign issuer | No method invocation |
| 77 | AS expired `exp` | No method invocation |
| 78 | AS future `nbf` per profile | No method invocation |
| 79 | AS missing `aud` when contract requires | Deny |
| 80 | AS missing tenant metadata when required | Deny |
| 81 | AS HTTP 401 due to wrong RS secret | Unknown, no fake principal |
| 82 | AS HTTP 429/503 | Fail closed, bounded retries |
| 83 | AS read timeout | Fail closed, no method side effect |
| 84 | AS TLS/cert invalid | Fail closed |
| 85 | AS malformed scope claims | Reject/normalize per strict contract |
| 86 | Caffeine positive introspection entry within TTL | Method policy still enforces |
| 87 | Caffeine cache entry past `exp` | No Authentication |
| 88 | Cache TTL exceeds `exp` due to rounding | Security test fails |
| 89 | AS revokes, cache still within verified TTL | Measure revoke enforcement lag/SLO |
| 90 | AS revokes, cache expires and re-introspects | Deny |
| 91 | Revoke event then delayed AS active response | Does not reinsert stale cache |
| 92 | Cache Orders entry reused at Billing | Namespace/policy check denies |
| 93 | Cache tenant A reused at tenant B | Namespace/policy check denies |
| 94 | DPoP token cached yet wrong request proof | Deny before method |
| 95 | mTLS token uses wrong certificate | Deny before method |
| 96 | Client-credentials token on delegated-user-only method | Deny |
| 97 | Service token allowlisted workload/account | Allow per exact domain policy |
| 98 | Reactive method lacks Reactor Context | Deny, no publisher side effect |
| 99 | Reactive method right context and scope | StepVerifier allows |
| 100 | Reactive method wrong scope | StepVerifier error/deny |
| 101 | Servlet async executor does not propagate context | Catch error explicitly, no implicit allow |
| 102 | Thread pool reused A→B | Does not inherit SecurityContext A |
| 103 | Long-running job after token expiry | Reauthorization/workload policy |
| 104 | `AccessDeniedException` error contains tenant B owner email | Public response redaction test fails |
| 105 | Introspection HTTP logs contain raw token | Telemetry redaction test fails |
| 106 | AS credential appears in trace | Telemetry security test fails |
| 107 | Method denied yet controller catches exception and returns 200 | HTTP security regression |
| 108 | Multi SecurityFilterChain one chain missing method security | Whole app regression |
| 109 | Spring Security/test library upgrade changes proxy/authority mapping | Contract regression suite |
| 110 | Production enables fake allow-all introspector | Startup/security integration test fails |

### Acceptance criteria for a protected endpoint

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

**For direct service tests**, do not assert HTTP status since there is no HTTP. **For full-chain tests**, do not only assert 401/403: verify AS call count, Spring proxy interaction, repository writes, token/secret redaction, and tenant isolation.

## 47. Process for building a high-confidence test suite

### Phase A — Lock down the contract

- Define scope → method/action; API-specific scopes (Orders/Billing) and actor types.
- Define required AS metadata: issuer/audience/`tenant_id`/`exp`.
- Define owner/ACL/ABAC and tenant suspension/membership freshness.
- Define permissions for M2M clients and delegated users.
- Define revocation enforcement SLO, cache TTL/invalidation.
- Define 401/403/404/503 error contract, redaction, and request IDs.

### Phase B — Pure policy unit tests

- Truth table with allowed/denied tenant-owner-scope combinations.
- Fake ACL repo with real data, not always-true stubs.
- No Spring context needed; tests are fast and deterministic.
- Assert policy denies when principal attrs are missing, wrong actor kind, or dependency failure.
- Test exact scope matching and SpEL parameter name assumptions separately.

### Phase C — Spring method-security AOP tests

- `@EnableMethodSecurity` enabled in test application.
- Autowire proxied service bean.
- Use `@WithMockUser` for simple authority cases.
- Use `@WithMockOpaqueUser`/`@WithSecurityContext` for claims.
- Denied requests must throw security exceptions, zero repository/event side effects.
- Test self-invocation, private/final methods, and transaction boundaries.

### Phase D — Web-to-method tests

- Use MockMvc `opaqueToken()` to test controller+service policy when Authentication is mocked.
- Use raw Bearer with mock delegate/AS HTTP stub to test authenticating filter and scope converter.
- Test missing bearer, wrong audience, expired/inactive, AS outages.
- Test multiple `SecurityFilterChain` routes, fallback deny, and mixed auth modes.
- Test public errors leak no token/principal/tenant.

### Phase E — Cross-service and production-like tests

- Real test AS instance if available, gateway/ingress path, TLS, per-RS client identities.
- Revocation/cache TTL propagation, multi-node invalidation, and concurrency.
- Tenant IDOR tests using database fixtures/row-level security if present.
- Token exchange/workload boundaries, mTLS/DPoP proofs if used.
- Load/fault injection with AS outages: no fail-open and no retry storms.
- Regression tests when Spring Security/BOM/compiler flags change.

**A reasonable quality gate requires both positive and negative tests at every layer**, rather than merely hitting line coverage on protected methods.

## 48. Production checklist: Testing method security with opaque tokens

### Spring configuration and AOP

- [ ] `@EnableMethodSecurity` present in appropriate configuration/test context.
- [ ] Protected methods called through **Spring-managed bean proxy**, not manual `new`.
- [ ] Negative tests must fail if method advice is disabled or annotations fail to fire.
- [ ] Understand `prePostEnabled` default; if using `@Secured`/`@RolesAllowed`, corresponding settings enabled.
- [ ] Protected methods do not sit on private/final/self-invocation paths lacking advice.
- [ ] Interface/implementation annotations tested per proxy mode and version.
- [ ] Tests exist for outer method→inner protected method paths, not just inner units.
- [ ] `SpEL #parameter` bound reliably via `-parameters` or `@P`.
- [ ] Method and transaction advice ordering tested on operations with side effects.
- [ ] Every sensitive public service entrypoint has an explicit authorization contract.

### Authentication, scopes, and principal

- [ ] Exact `SCOPE_` authorities tested; `ROLE_` does not accidentally grant OAuth scopes.
- [ ] `@WithMockUser` used only for method tests not needing OAuth attributes.
- [ ] Bearer-like principal fixtures use `OAuth2AuthenticatedPrincipal`/`BearerTokenAuthentication` when policies need claims.
- [ ] Do not confuse synthetic fixtures with AS verification via RFC 7662.
- [ ] Mistyped or missing principal attributes fail closed per contract.
- [ ] Issuer/subject/client ID mapping distinguishes end-users and client-credentials actors.
- [ ] Multi-AS identities never merge solely by `sub`/email.
- [ ] Method expressions/permission beans never read untrusted `X-Role`/`X-Tenant` directly.
- [ ] Domain policies check scope **and** tenant/member/owner/ACL.
- [ ] Tenant A's `ROLE_ADMIN` is never turned into tenant B permission.
- [ ] Client machine scopes enforced with workload allowlists/account restrictions.

### Business side effects, ACL, and data isolation

- [ ] Every denied write asserts repository save/update is not invoked.
- [ ] No job enqueued or event published for unauthorized callers.
- [ ] External payment/notification services never called prior to pre-authorization.
- [ ] `@PostAuthorize` used only where read/post-checks make sense; exposure/rollback implications tested.
- [ ] `@PreFilter` empty/partial result semantics match business contract.
- [ ] `@PostFilter` does not leak pagination counts/nested data.
- [ ] Repository queries use trusted tenant predicates and owner/ACL.
- [ ] Cross-tenant IDOR tests include both right-scope tokens and right-tenant-wrong-owner tokens.
- [ ] Domain dependency failures never turn into true/allow.
- [ ] Assert real database/event/side effects when needed, not just exceptions.

### Full-chain opaque token

- [ ] Raw `Authorization: Bearer` integration tests traverse the right SecurityFilterChain.
- [ ] `OpaqueTokenIntrospector`/validated wrapper verified invoked and `SCOPE_` mapped properly.
- [ ] AS stub covers `active:true`, `active:false`, malformed JSON, 401, 429, 5xx, timeout.
- [ ] AS response includes `iss`/`aud`/`exp`/tenant metadata per contract, or equivalent trust binding verified.
- [ ] Wrong audience/resource tokens never reach service methods.
- [ ] Expired/revoked tokens denied before methods per appropriate AS/cache validation.
- [ ] RS introspection client credentials/TLS protected; AS failures create no fake principals.
- [ ] Positive cache never used past `exp` or policy TTL.
- [ ] Revocation/role-change SLO tested with fake Clock, cache TTL/invalidation.
- [ ] Sender-bound mTLS/DPoP proof checked on every request if enabled.
- [ ] Multi-resource cache partitions (AS/RS/audience/tenant/policy) verified.
- [ ] Raw Orders tokens never forwarded to Billing unless audience genuinely allows per contract.
- [ ] Mixed session/Basic/Bearer auth chains tested across resource boundaries.

### Testing architecture and hygiene

- [ ] `@WithSecurityContext` factory uses test listener lifecycle, zero global context leaks.
- [ ] Parameterized cases cover allow and deny without over-mocking permission checks.
- [ ] Mockito mocks below the proxy; never mock the secured service to “test method security”.
- [ ] Test context setup verifies `@EnableMethodSecurity` actually loaded.
- [ ] `@WithAnonymousUser` and no-context cases both tested.
- [ ] Parallel tests/reused threads never inherit authority/tenant from other tests.
- [ ] Async/`@Scheduled`/queue jobs have auth lifecycle and context propagation tests.
- [ ] WebFlux uses reactive method security and Reactor Context tests rather than Servlet-only assumptions.
- [ ] Test fixtures generate `exp` via Clock rather than hardcoded stale dates.
- [ ] HTTP tests do not rely solely on `opaqueToken()`; raw Bearer checks exact authn boundaries.
- [ ] Denials leak no raw token, RS secret, principal, or tenant owner in responses/logs.
- [ ] Security regression suite runs on upgrades to Spring Security/Boot, test libraries, JDK, or compiler flags.
- [ ] Code snippets in this lesson turned into runnable tests with imports/fixtures when applied to projects.
- [ ] Security owner reviews scope/ACL/AS caching trade-offs and negative test acceptance criteria.

## 49. 30 self-check questions

**1. What does method security in Spring solve?**

Checks authorization at method call points covered by Spring AOP/authorization interceptors; it complements HTTP route rules and domain ACLs.

**2. Why doesn't `@PreAuthorize` run when testing `new Service()`?**

The object is not a Spring-managed proxy; annotations are mere metadata without an AOP interceptor.

**3. What does `@EnableMethodSecurity` do?**

Enables infrastructure for method authorization annotations such as `@PreAuthorize`/`@PostAuthorize` in the Spring context.

**4. Which test proves a method has real proxy advice?**

Autowire the bean, test negative cases lacking permissions are denied and repository/business methods do not run; `AopUtils.isAopProxy` is only a supplementary check.

**5. Does `@WithMockUser(authorities={"SCOPE_orders:read"})` call introspection?**

No. It creates a mock Authentication for the Spring test context.

**6. Why doesn't `@WithMockUser(roles={"orders:read"})` grant `SCOPE_orders:read`?**

`roles` uses the `ROLE_` prefix by default; `authorities` grants literal authorities.

**7. With opaque tokens, what does Spring usually map scopes into?**

`SCOPE_`-prefixed GrantedAuthorities, e.g., `orders:read` into `SCOPE_orders:read`, depending on converter/profile.

**8. When is custom `@WithSecurityContext` needed?**

When method policies read OAuth2 principal attributes like `tenant_id`, `iss`, `aud`, or actor kind, which `@WithMockUser`'s `UserDetails` does not accurately represent.

**9. Does a `BearerTokenAuthentication` fixture prove the AS issued the right `aud`?**

No. Claims are populated by the test; raw Bearer + AS integration/wrapper tests are required to verify audience.

**10. What must be watched when testing method policies by `orderId`?**

SpEL parameter binding via `-parameters` or `@P`; include ACL denial tests for the exact ID.

**11. Why can testing with fake `OrderPolicy.canRead()` always returning true be dangerous?**

It hides ACL/membership/tenant policy bugs; method AOP may pass even when real authorization logic is wrong.

**12. How does `@PreAuthorize` differ from `@PostAuthorize`?**

Pre-check runs before the method body; post-check runs after the method executed and produced its return value. Post-check does not guarantee blocking side effects.

**13. Why not put `@PostAuthorize` alone on a payment charge?**

The gateway may charge before denial; database rollback does not undo network side effects.

**14. Does `@PreFilter` mean a request with an invalid ID automatically fails the whole call?**

No. It can filter elements before the method, so the business contract must decide partial allow, reject whole batch, or no-op.

**15. Does `@PostFilter` replace row-level security/pagination ACLs?**

No. It can read excessive data and leak counts/nested fields; queries must restrict tenants and permissions.

**16. How does self-invocation affect method security?**

`this.securedMethod()` usually skips the Spring proxy, so `@PreAuthorize` may not run. Test the outer entrypoint to detect it.

**17. Is Mockito mocking the secured service itself good for testing method security?**

No. Mocks usually drop proxies/annotations; mock dependencies beneath the Spring-managed proxied service.

**18. What should negative tests assert besides `AccessDeniedException`?**

No repository writes, payment gateway, event publisher/queue calls, and no data/PII leaks; business side effects equal zero.

**19. If a method lacks scope, which exception is typical?**

`AccessDeniedException` for authenticated insufficient authority, though no-auth paths and framework details may differ; assert the appropriate type and zero side effects.

**20. Is `@WithAnonymousUser` identical to a null SecurityContext?**

Not completely. Spring has an anonymous token; the `isAuthenticated()` expression handles anonymous with specific semantics. Test both when relevant.

**21. What does `MockMvc.opaqueToken()` test and not test?**

It helps test HTTP/method authorization with mocked Authentication; it does not call the AS or test real RFC 7662 responses/expiry/revocation.

**22. How to test raw opaque tokens?**

Send `Authorization: Bearer T` through the right SecurityFilterChain and use a mocked remote delegate or AS HTTP stub; verify introspection, principal, method proxy, and side effects.

**23. Does valid scope replace audience validation?**

No. Audience confirms the intended API recipient; method `hasAuthority` only checks action authority.

**24. Why must a token with valid `orders:read` still be blocked for a tenant B Order?**

Scope does not verify tenant/owner/object ACL. Domain policy must verify tenant binding and permission on the record.

**25. If a token is revoked while RS holds a 20-second positive cache, can the method still allow?**

Yes within the approved freshness window lacking early invalidation. Test revocation SLO via cache/AS rather than blaming `@PreAuthorize`.

**26. Does AS timeout mean `active:false`?**

No. Token state is unknown; create no principal, fail closed on cache miss/expiry.

**27. Why is a 401/403 from MockMvc insufficient to conclude method security ran?**

HTTP filters/matchers may block before calling the service. Test the proxied service directly or verify invocations/side effects.

**28. What must be noted for async method security?**

Auth context may not propagate across worker threads, advice order may differ, jobs may outlive token expiry/revocation; test context lifecycle and authorization timing.

**29. Does reactive method security use Servlet SecurityContextHolder identically?**

No. WebFlux relies on Reactor Context and `@EnableReactiveMethodSecurity`; test publisher subscription, cancellation, and context propagation.

**30. What invariants does a complete security test prove?**

Right authentication/trust/scope/audience, right actor/tenant/object permissions, denials with zero side effects, errors leaking no credentials/PII, and unknown states granting no Authentication.

## Remember

**Method security tests must invoke Spring-managed services via proxy and prove denied cases too.** `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter` are only effective when placed at the right interception point and right AOP path. Overly simple tests can miss self-invocation, principal types, SpEL parameter binding, batch side effects, or tenant ACLs. **Do not assert only an exception/403; assert repository, payment, event/queue, and data exposure**.

**Spring Security Test supports `@WithMockUser`, custom `@WithSecurityContext`, and `MockMvc.opaqueToken()` to build mock Authentications**, useful for checking method/HTTP authorization yet **not testing RFC 7662 introspection, issuer/audience/expiry/revocation, or sender proof**. Those conditions need **raw Bearer → Resource Server filter → validated introspector/AS stub → method proxy** integration tests, with verified cache TTL/revocation tests when caching is used.

**Opaque access tokens are credentials whose claims the RS does not interpret from the token string itself.** Creating `SCOPE_orders:read` in a test does not prove the AS granted that scope to the right user/tenant/API. Proper protection is the intersection of trusted token validation, scope, actor identity, tenant/object ACL, expiry, revocation freshness, and sender binding. Any AS outage, unknown token, or permission failure must **fail closed**, leaking no tokens/PII in errors/logs.

### References

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`/`@PostAuthorize`, authorization managers, and permission expressions.
- [Spring Security — Test Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, `@WithSecurityContext`, test context listeners.
- [Spring Security — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` vs `jwt()` MockMvc post-processors.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping, and custom validation.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain` and route permissions.
- [Spring Security — Spring Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chain/context/exception boundaries.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `@EnableReactiveMethodSecurity` and Reactor Context.
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): self-invocation and proxy limitations.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): Spring Test context and bean fixture setup.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): Jupiter, `@ParameterizedTest`, and lifecycle.
- [Mockito — Documentation](https://site.mockito.org/): mocks, spies, call verification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection response, `active`, scope/metadata, and caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authentication and security errors.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token misuse, and OAuth security.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation semantics.
- [RFC 8705 — OAuth 2.0 mTLS / Certificate-bound Tokens](https://www.rfc-editor.org/rfc/rfc8705).
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449).

**Technical note:** Code snippets with application-specific `OrdersRepository`, `OrdersAclRepository`, `Caller`, `fixtureBearerAuth`, AS stub, test fixtures, and imports must be implemented per specific BOM/Java/JUnit/Spring Security version. This lesson **only completes the STEP 4 content authoring step**; Gradle or security integration tests have not been run in the workspace and **STEP 6 domain Content QA** has not been performed.
