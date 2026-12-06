# Testing Authorization Rules

> **Chapter:** Principals and Authorities  
> **Lesson:** Testing authorization rules  
> **Context:** OAuth 2.0 opaque access tokens, Authorization Server (AS), Resource Server (RS), RFC 7662 introspection, Spring Security Servlet/MVC, principals, and `GrantedAuthority`.  
> **Objective:** Design multi-layered authentication and authorization tests: token status, issuer, audience, scope, principal, tenant, owner, role, HTTP method, method security, and side effects. Distinguish tests using fake principals from real tests through the Bearer filter/introspection; prove least privilege, deny-by-default, and fail-closed with positive, negative, and boundary cases.

## 1. What does testing authorization rules test?

In a Resource Server receiving opaque access tokens, **testing authorization rules** means proving that a subject can only perform actions on resources permitted by policy, and is denied in all other cases.

For example, the client sends:

```http
GET /api/orders/A-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

An access token can be valid yet **not permitted** to read this order because:

- The token is only intended for Billing, not Orders.
- Scope only has `orders:write`, missing `orders:read`.
- The subject belongs to tenant B while the order belongs to tenant A.
- The subject is Bob while the order is owned by Alice.
- A service client's token must not be used on an endpoint requiring a user.
- Even when token information is valid, the user's entitlement may have been revoked in business data.

A `status().isOk()` test with a valid token only proves **one allowed path**. A complete authorization test suite must include **denied paths, zero side effects, zero data leaks, and cross-boundary testing**.

## 2. Four questions that must be tested independently

| Layer | Question | Test example |
| --- | --- | --- |
| **Authentication** | Are the token and principal authenticated? | AS returns `active:true`, bearer filter creates proper Authentication |
| **Resource binding** | Does the token match issuer/audience and time? | Orders RS rejects a token intended for Billing |
| **Coarse-grained authorization** | Does the subject have the scope/role for the action? | `SCOPE_orders:read` for GET, `SCOPE_orders:write` for POST |
| **Fine-grained authorization** | Does the subject have permission on the specific object? | Alice cannot read Bob's order or tenant B's order |

Formalization:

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

This is a **conceptual expression**, not a mandatory RFC algorithm or advice to cram every rule into one function. Conditions may be enforced by AS, Spring Security, or application services per contract, yet the system must prove **no layer is skipped**.

## 3. Testing authentication differs from testing authorization

AS returns:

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

RS may create:

```text
Authentication:
  principal = OAuth2AuthenticatedPrincipal(sub=alice-orders)
  authorities = [SCOPE_orders:read]
  authenticated = true
```

However:

```text
GET  /api/orders/A-101 -> ALLOW nếu owner=alice-orders
GET  /api/orders/A-102 -> DENY nếu owner=bob-orders
POST /api/orders       -> DENY nếu cần SCOPE_orders:write
```

Therefore, never use `authentication.isAuthenticated()` as the sole business authorization check. It describes Authentication status, not permission on each action or record.

**Good criterion:** tests must clearly answer **why** a request was allowed or denied, not just "the API ran and returned 200."

## 4. Where does Spring Security place authorization checks?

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

In the **Servlet stack**, typical components:

- `BearerTokenAuthenticationFilter`: extracts the token and initiates authentication.
- `OpaqueTokenIntrospector`: verifies opaque tokens via AS.
- `Authentication`: holds principal and authorities.
- `AuthorizationFilter`: enforces HTTP rules `authorizeHttpRequests`.
- `@PreAuthorize`, `@PostAuthorize`, `AuthorizationManager`: check method invocations.
- Service/repository: checks tenant, owner, ACL, and business policy.

Tests must know **which layer** they are observing. Testing a controller directly can accidentally skip filters; MockMvc tests can skip method security proxies if misconfigured.

## 5. Choosing a consistent illustrative system: Orders API

Example Orders application:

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

Synthetic dataset:

| Order ID | Tenant | Owner |
| --- | --- | --- |
| `A-101` | `tenant-A` | `alice-orders` |
| `A-102` | `tenant-A` | `bob-orders` |
| `B-201` | `tenant-B` | `carol-orders` |

Actors:

| Caller | Tenant | Illustrative scopes |
| --- | --- | --- |
| Alice | A | `orders:read` |
| Alice writer | A | `orders:read orders:write` |
| Bob | A | `orders:read` |
| Carol | B | `orders:read orders:write` |
| Reconcile worker | Service account | `orders:reconcile` |
| Anonymous | None | None |

All tokens, subjects, order IDs, and data in this lesson **are fake fixtures**, using no production credentials.

## 6. Security invariants to define before writing tests

Explicitly write down invariants instead of only writing tests against the current implementation:

1. **Deny by default:** routes/methods not explicitly public require authentication and permissions.
2. **Audience isolation:** tokens intended for another RS must not work at Orders.
3. **Least privilege:** read permission grants no write permission; tenant A permission grants no tenant B permission.
4. **Owner isolation:** same tenant yet different owner is still denied if policy requires it.
5. **Principal kind:** machine tokens do not turn into end-user tokens.
6. **Fail closed:** when tokens cannot be verified, the system returns no protected data.
7. **No side effects on deny:** denied requests do not create, modify, delete, emit events, or start unauthorized jobs.
8. **No information leak:** do not expose other people's records via body, headers, logs, or controllable response timing.
9. **Policy consistency:** HTTP rules, method rules, and database authorization create no alternate bypass path.
10. **Revocation freshness:** revoked principals/caches must not be used past the permitted window.

**Tests are the specification of policy:** when a check fails, distinguish whether policy changed intentionally or code widened permissions unexpectedly.

## 7. The "allowed, denied, missing data" model

A good policy matrix tests not only **allow/deny** but also **indeterminate** scenarios:

| Token check outcome | Permission check outcome | Decision |
| --- | --- | --- |
| Verified | Sufficient permissions | May ALLOW after owner/tenant checks |
| Verified | Missing scope/ACL | DENY |
| Inactive token | Any | DENY |
| AS timeout/unable to verify | Any | **Do not ALLOW** |
| Audience absent while RS requires check | Has scope | DENY |
| Subject/tenant absent on user-only endpoint | Has scope | DENY |
| Wrong-type attribute | Indeterminate | DENY / controlled error |

**Do not turn unknown → allow** just to preserve availability during AS failures. Unexpired caches may be used per approved policy, but never fabricate `active:true`.

A permission check finding no owner record must also not default to granting access because "there was no record to compare."

## 8. HTTP security configuration as the test baseline

A Spring MVC Resource Server may use:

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

**Illustrative limits:** imports, dependencies, and `OpaqueTokenIntrospector` config must be added; actual matcher ordering and CSRF/CORS requirements must be reviewed. This example **does not** protect routes outside `/api/**` with the chain above: systems with Actuator, health, or web UI need appropriate `SecurityFilterChain`/policies for other paths.

Important: this HTTP rule checks **scope** yet **does not** automatically check owner/tenant. Those rules are implemented/tested at the service/domain layer.

## 9. `requestMatchers` and HTTP method traps

Matcher example:

```java
.requestMatchers("/api/orders/**").hasAuthority("SCOPE_orders:read")
.requestMatchers(HttpMethod.POST, "/api/orders").hasAuthority("SCOPE_orders:write")
```

If a broad rule matches first, `POST` may be processed under the read rule, depending on the exact matcher and declaration order.

Tests must send **the same URL with different methods**:

| Endpoint | GET | POST | PATCH | DELETE |
| --- | --- | --- | --- | --- |
| `/api/orders` | Read policy | Write policy | Explicit per policy | Explicit per policy |
| `/api/orders/A-101` | Read + owner | Route-dependent, do not infer | Write + owner | Delete + owner |
| `/api/orders/A-101/details` | Explicit policy | Explicit policy | Explicit policy | Explicit policy |

Do not test only GET; a matcher change can give POST/PATCH/DELETE broader access. **Tests must confirm the request was blocked by the exact policy**, not merely returning 404 because the controller lacked a route.

## 10. Distinguishing scope, role, and authority in tests

Spring Security opaque Resource Server normally maps introspection:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

to authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

With Spring:

```java
.hasAuthority("SCOPE_orders:read")
.hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:admin")
.hasRole("ADMIN")
```

`hasAuthority("SCOPE_orders:read")` checks the exact string. `hasRole("ADMIN")` by convention usually looks for `ROLE_ADMIN`, **not** equivalent to `SCOPE_orders:read`.

A test with:

```java
@WithMockUser(roles = "ADMIN")
```

does not prove an opaque access token with `orders:read` is properly mapped. Conversely, if an app intentionally uses roles from AS, explicitly test the role source and mapper, avoiding creating `ROLE_ADMIN` from arbitrary client data.

## 11. Testing "least privilege" by adding and removing permissions

Instead of testing only a token packed with many scopes, build test pairs:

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

This is **least privilege** testing. If you only use an admin token containing all scopes, missing permission checks will hardly surface.

For policies based on OR, AND, or hierarchies, test every branch:

- `read OR audit` must not accidentally turn into `read OR anyAuthenticated`.
- `write AND tenantAdmin` must not accidentally turn into `write OR tenantAdmin`.
- `ROLE_ADMIN` hierarchy must be approved and tested for inherited permissions, not just the root role.

## 12. Creating test principals with accurate attributes and authorities

Spring Security Test provides `opaqueToken()` for MockMvc. A reusable fixture:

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

**This is a test helper**, requiring suitable Java/Spring Test classpath entries. `tenant_id` is an extension claim depending on the AS contract, not a mandatory RFC 7662 field.

Especially, **the helper actively constructs an already-accepted Authentication**. It does not call AS, does not check `active`, and does not prove the production audience validator ran. Only use this helper to test HTTP/method/business authorization based on controlled principals and authorities.

## 13. MockMvc: testing Alice can read her own order

Example application having controller `GET /api/orders/{id}` and corresponding DB fixtures:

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

For the test to be meaningful:

- `A-101` must exist and belong to Alice in tenant A.
- Spring Security filter chain and `@EnableMethodSecurity` must be properly configured.
- `/api/orders/A-101` must pass through real controller/service/permission checks.
- The response must contain no confidential fields outside policy.

**An allow test only confirms the policy does not wrongly block a valid subject.** It must be paired with the deny tests in the following sections.

## 14. MockMvc: same scope yet different owner must be rejected

Bob has the same `orders:read` scope and same tenant A, yet order `A-101` belongs to Alice.

```java
@Test
void bobCannotReadAlicesOrder() throws Exception {
    mvc.perform(get("/api/orders/A-101")
            .with(TestCallers.user(
                "bob-orders", "tenant-A", "orders:read")))
        .andExpect(status().isForbidden());
}
```

If the API intentionally uses `404 Not Found` to avoid disclosing resource existence, the test can require `404` instead of `403`. **Only one of the two should be chosen per consistent policy**; never assert `is4xxClientError` loosely and miss policy bugs.

Similar test:

```text
Alice GET A-101 -> ALLOW
Bob   GET A-101 -> DENY
Alice GET A-102 -> DENY
Bob   GET A-102 -> ALLOW
```

That is the **subject × resource matrix**. It catches IDOR/BOLA bugs that a single "right scope" test misses.

## 15. Cross-tenant: same permissions still cannot cross tenants

Carol in tenant B has `SCOPE_orders:read` and can read order `B-201`. However, Carol **cannot read `A-101`**, even when knowing the ID.

```java
@Test
void tenantBCannotReadTenantAOrder() throws Exception {
    mvc.perform(get("/api/orders/A-101")
            .with(TestCallers.user(
                "carol-orders", "tenant-B", "orders:read")))
        .andExpect(status().isForbidden());
}
```

Negative tests should expand to:

- Changing query `?tenantId=tenant-A` does not alter the authenticated tenant.
- Changing header `X-Tenant-Id: tenant-A` opens no extra access if supplied by an Internet client.
- JSON payload containing `"owner":"alice-orders"` does not let Carol self-assign owner.
- List queries must filter tenants accurately, not just check single orders.
- Caches must be tenant-partitioned; never return tenant A's data or principal to B.

**The Tenant ID inside the principal must originate from AS or a verified trust mapping**, never taken from an untrusted `X-Tenant-Id` and treated as identity.

## 16. Testing read endpoint with read scope, write missing scope

For Alice having only `orders:read`:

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

Here `csrf()` is used **to isolate the scope check in a Spring Security chain with CSRF still enabled**. For pure stateless Bearer APIs, CSRF configuration may differ; never copy `csrf().disable()` across an entire application that has cookie-authenticated endpoints.

If a test fails solely from a **missing CSRF token**, it does not prove `SCOPE_orders:write` was checked. Supply valid HTTP preconditions first, then assert missing scope is the reason for denial via test-only logs or appropriate permission service/spy checks.

For denied requests, also verify **no new order was created**.

## 17. Testing zero side effects on deny

For POST/PATCH/DELETE, HTTP 403 can appear **after data was already modified** if security checks are misplaced.

A strong test:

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

Transaction rollback/DB assertions or spies on command services can be used depending on test type. **Do not assert only Mockito `verify(..., never())` when production code actually writes through another path**, especially in systems with event handlers, outboxes, or asynchronous processing.

For any sensitive operation, **denial must happen before side effects**. Otherwise, even the right HTTP status does not guarantee proper authorization.

## 18. `@PreAuthorize` protecting permissions at the method layer

HTTP rules can be bypassed when methods are called from queues, scheduled jobs, GraphQL resolvers, or other controllers. Method security places rules close to business services.

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Service example:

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

`OrderNotFoundException` and repository methods are hypothetical application code. `orderAccess` is an authorization bean to build/test separately.

**`@EnableMethodSecurity` does not turn on automatically just because Spring Security is a dependency.** Verify both test context and production context generate proper proxies/interceptors.

In SpEL, variable `#orderId` requires Java parameter names retained at compile time (typically via compiler option `-parameters`) or a Spring-supported parameter naming mechanism. If the name is unrecognized, calling `@orderAccess.canRead(...)` may pass null or throw an unintended error; tests must prove the rule checks the **right orderId** and didn't merely fail from an exception.

Tests must call `OrderReadService` via a **Spring-managed bean**, never `new OrderReadService(...)` directly when testing `@PreAuthorize`.

## 19. OrderAccess: checking owner/tenant from a trusted principal

An illustrative permission bean:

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

`OrderRepository` methods/names are examples, not built-in Spring APIs.

**Things to test:**

- Does owner ID match the **Orders RS's own pseudonymous `sub`**?
- Is `tenant_id` confirmed by AS or mapped from a trusted source?
- Is `canRead` properly invoked by Spring Expression Language?
- Are users missing `sub` or tenant denied?
- If the DB errors, does it fail closed rather than returning true?
- Can it be bypassed via client-supplied query/header data?

Design admin/support/delegation permissions separately rather than creating a shortcut `if (admin) return true` across all tenants without audit/policy.

## 20. Testing method security through the Spring proxy

A test invoking the real service bean:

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

**Example limitation:** `@WithMockUser` creates a `UsernamePasswordAuthenticationToken` with a `UserDetails`-type principal, **not** an `OAuth2AuthenticatedPrincipal` from an opaque token. Since `OrderAccess` mandates an OAuth principal, this test will be denied for **wrong principal type**, not yet proving an owner mismatch.

To test owner using a real OAuth principal, use an appropriate `@WithSecurityContext` factory or test via MockMvc `opaqueToken().principal(...)` calling the method through the proxy. Test conclusions must distinguish **denied by the right policy** from **denied due to setup missing metadata**.

**A "deny" test passing due to a configuration bug is not necessarily proof of accurate authorization.**

## 21. What is `@WithMockUser` good for and not good for?

`@WithMockUser` is suitable for testing:

- Whether `hasAuthority("SCOPE_orders:read")` works on a generic Authentication.
- `hasRole("ADMIN")` and role hierarchies.
- Whether method security blocks a caller lacking an authority.
- Rules requiring no OAuth-token-specific claims.

However, `@WithMockUser` is **insufficient** to test:

- `sub`, `client_id`, `aud`, `iss` from introspection.
- Distinguishing end-user tokens from `client_credentials` tokens.
- Owner/tenant extracted from `OAuth2AuthenticatedPrincipal`.
- Authentication originating from Bearer filter/AS.
- Scopes mapped from RFC 7662 `scope` field.

Thus a pure `@WithMockUser` method test proves only **general rules on a pre-built authentication**, not the production principal/opaque token contract.

## 22. Testing `@PreAuthorize` cannot be bypassed via self-invocation

Spring Method Security in proxy configuration has a common limitation:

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

If tests only call `deleteOrder` on the bean proxy from outside, they will pass; yet `runBatchDeletion` can create a path skipping method checks.

Needed:

1. Test **all entrypoints** calling sensitive services, including internal helpers.
2. Place permission checks where they cannot be bypassed, or use explicit authorization services.
3. Do not call protected methods via `this` expecting the proxy to intercept.
4. If using AspectJ weaving instead of proxies, verify the actual runtime mechanism.
5. In batch workers, use a dedicated service account policy; never pass fake user identities to get past guards.

**Do not merely inspect annotations in source**; test actual call paths.

## 23. `@PostAuthorize` and the risk of checking after writing

`@PostAuthorize` can check results after a method executes, useful for **read** cases:

```java
@PostAuthorize("returnObject.ownerSubject == authentication.name")
public OrderDto readOrder(String orderId) {
    return repository.findDtoById(orderId)
        .orElseThrow();
}
```

However, using:

```java
@PostAuthorize("hasAuthority('SCOPE_orders:write')")
public void deleteOrder(String orderId) {
    repository.deleteById(orderId);
}
```

is an **anti-pattern**: deletion may already have occurred before the permission check. Depending on transactions/interceptors, do not assume every side effect rolled back.

Test:

- For reads, unauthorized responses must not return the object when `@PostAuthorize` denies.
- For writes, prefer checking **before mutating**, via `@PreAuthorize`/permission services/DB constraints.
- For external events/emails/payments, DB rollback does not undo external side effects.
- Do not merely assert HTTP 403 while ignoring DB/outbox state.

**Deny-before-side-effect** is an invariant requiring explicit tests.

## 24. `@PreFilter`, `@PostFilter`, and collection permissions

Spring Method Security can filter collections by expression:

```java
@PostFilter("filterObject.tenantId == principal.attributes['tenant_id']")
public List<OrderDto> listVisibleOrders() {
    return repository.findRecentOrders();
}
```

This is a **syntax illustration example**; verify principal/SpEL types in your actual version. Do not treat it as the primary solution for large queries.

Issues to test:

- `listVisibleOrders` may load too many cross-tenant records before filtering.
- Aggregate metadata or logs may already have recorded unauthorized details.
- When returning pagination, post-filtering skews `totalElements` or page size.
- With data streaming, performance and security differ from in-memory collections.
- Another DB query might exist that bypasses the filtered method.

**Prefer filtering by tenant/owner in queries or appropriate Row-Level Security**, then optionally use `@PostFilter` as a backup layer. Verify **body list**, **total count**, **pagination metadata**, and that unauthorized data is never read.

## 25. Testing permissions on list and search APIs

`GET /api/orders` is often more dangerous than testing a single ID because of filters, sorting, and pagination.

Tests:

| Request | Actor | Expectation |
| --- | --- | --- |
| `GET /api/orders` | Alice tenant A | Only tenant A orders Alice may view |
| `GET /api/orders?tenant=B` | Alice tenant A | No tenant B data |
| `GET /api/orders?owner=bob` | Alice tenant A | Cannot view Bob's orders if policy is owner-only |
| `GET /api/orders?sort=createdAt` | Alice | Sort only within allowed set |
| `GET /api/orders?page=2` | Alice | No leak via page count/totals |
| `GET /api/orders?filter=secret` | Alice | Leaks no metadata of other orders |
| `GET /api/orders/export` | Alice | Export obeys same policy, does not bypass list |
| `GET /api/orders/search?q=...` | Carol tenant B | Finds no tenant A records |

**Do not only assert response length is under some number**. Assert **every returned order** belongs to the permitted set and total counts disclose no unauthorized data.

## 26. Testing direct object reference: swapping IDs suffices to detect BOLA

Scenario:

```text
Alice đăng nhập hợp lệ.
Alice GET /api/orders/A-101 -> 200.
Alice thay ID:
  /api/orders/A-102 -> phải DENY.
  /api/orders/B-201 -> phải DENY.
```

IDs may be UUIDs, auto-increment integers, or opaque references. **Never rely on ID unpredictability to replace owner/tenant authorization**.

Also test:

- Objects in the same tenant yet owned by someone else.
- Objects in another tenant.
- Archived/soft-deleted objects.
- Objects changing owners mid-request.
- Child resources such as `/orders/{id}/attachments/{attachmentId}`.
- Bulk endpoints accepting multiple IDs; one unauthorized ID must be handled per policy.
- Export/download links and signed URLs; never treat Bearer authorization as automatically sufficient for external URLs.

A common bug is checking tenant in the controller while forgetting it in repository/list/search or child-resource handlers.

## 27. Testing batch actions and partial authorization

Suppose:

```http
POST /api/orders/bulk-cancel HTTP/1.1
Authorization: Bearer <opaque-token>
Content-Type: application/json

{"ids":["A-101","A-102","B-201"]}
```

Alice is only allowed to cancel `A-101`. Policy must specify:

- **All-or-nothing:** if any item is unauthorized, reject the entire batch with zero side effects.
- **Controlled partial success:** process only permitted items, return minimal results per privacy policy, and avoid disclosing unauthorized objects.

Never silently allow `B-201` because the caller has cancel scope.

Tests verify DB state, events/outbox, and per-item responses; verify transaction boundaries and concurrency. If partial success is chosen, **do not return owner details of denied items** to "explain" to the user.

## 28. Testing user principals and service principals separately

A client credentials token may have `client_id=reporting-worker` without an end-user `sub`.

```json
{
  "active": true,
  "client_id": "reconcile-worker",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.com/orders"]
}
```

Test matrix:

| Caller kind | User-only `GET /api/orders/A-101` | Service-only `POST /api/internal/reconcile` |
| --- | --- | --- |
| Alice end-user + read | Possible, per owner | Denied |
| Bob end-user + read | Possible, per owner | Denied |
| Reconcile worker + reconcile | Denied if user-only | Possible, after client allowlist |
| Anonymous | Denied | Denied |

Do not set `sub = client_id` in tests and conclude app tokens have a user owner.

For service-only routes, test `client_id` introspected by AS rather than taken from client-declared headers; also verify issuer/audience/tenancy and service entitlements.

## 29. Testing principal kind per contract instead of guessing

Some ASs return `sub` for machine tokens as well. Thus a test saying "has `sub` means end-user" can be wrong.

Define an explicit contract:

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

If token exchange/delegation is used, test actor and subject respectively rather than merging all permissions.

**Tests lacking a principal-kind claim must not infer "definitely user" or "definitely machine."** Deny or use a profile rule agreed between AS and RS.

## 30. `@WithSecurityContext` when a specialized Authentication is needed

When wanting to test **method security directly** with `BearerTokenAuthentication`, you can create an annotation + `WithSecurityContextFactory`:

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

This is a **test-only example** needing imports, JUnit/Spring Test setup; token timestamps are fixtures, not proof AS verified them. A test:

```java
@Test
@WithOrdersToken(subject = "bob-orders", tenant = "tenant-A")
void methodSecurityDeniesOtherOwner() {
    assertThrows(AccessDeniedException.class,
        () -> orderReadService.read("A-101"));
}
```

Call the Spring bean proxy and verify the exact denial reason. Never put `@WithOrdersToken` into production runtime security logic.

## 31. Testing raw Bearer headers instead of fake Authentication

To prove the real path:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer token-alice-orders-read
```

Spring goes through:

```text
BearerTokenAuthenticationFilter
 -> OpaqueTokenAuthenticationProvider
 -> OpaqueTokenIntrospector
 -> OAuth2AuthenticatedPrincipal
 -> granted authorities
 -> HTTP/method ACL
```

An integration test can use Spring Framework 6.2+ `@MockitoBean`:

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

**Limitation:** this test goes through the filter/provider yet **mocks the introspector** returning an already-built principal; it does not verify the HTTP call to AS, does not verify AS returning `active:false`, and can bypass custom audience validators if the mock replaces the wrapper itself. Test validators separately or mock the delegate instead of the wrapper.

`@MockitoBean` belongs to Spring Framework 6.2+; older releases may use `@MockBean`. Spring Boot 4 test auto-config packages have differences; use imports/BOM matching your actual version.

## 32. Unit testing permission beans quickly and accurately

`OrderAccess` can be independently unit-tested using a fake/Mockito repository.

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

`authenticatedOpaque` is an assumed test helper creating Bearer authentication; not a Spring API. When testing `canRead(alice,"B-201")`, a Mockito mock repository returns false by default when unstubbed — add **parameter-matching interaction verification** or use a fake repository with real records to prove it is the tenant boundary, not "any other lookup returns false."

Cover all four branches:

- Right owner, right tenant → true.
- Wrong owner, right tenant → false.
- Right owner, wrong tenant → false.
- Principal missing field/wrong type/not OAuth → false.

**Unit testing the bean does not replace Spring SpEL wiring integration tests**; both are needed.

## 33. Direct HTTP authorization testing is not enough for business authorization

You might test:

```java
mvc.perform(get("/api/orders/A-101")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
    .andExpect(status().isOk());
```

If `OrderAccess` requires `tenant_id` and the fake principal lacks it, the test will be denied. That **does not prove the read feature is broken** — the test fixture failed to satisfy the contract.

Conversely, if a test injects `ROLE_ADMIN`/all scopes and everything passes, it can hide missing owner/tenant checks.

A good authorization test must **explicitly pin**:

- Principal name and `sub`.
- `tenant_id` (if required by contract).
- Audience/issuer used in adapters/validators.
- Authorities and effective roles.
- Order fixture data.
- Exact expected policy.

Avoid default `opaqueToken()` without specifying attributes in owner/tenant tests.

## 34. Testing with an RFC 7662 HTTP stub Authorization Server

To test permissions **from raw introspection metadata**, configure a real `SpringOpaqueTokenIntrospector` and an AS stub (WireMock/MockWebServer):

```http
POST /oauth/introspect HTTP/1.1
Host: 127.0.0.1:9090
Authorization: Basic <test-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=token-alice-orders-read
```

AS stub returns:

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

Test asserts:

1. RS sends token via POST form, not in query string.
2. RS uses the exact test-only introspection credential.
3. AS response translates into expected principal/authorities.
4. Token with `orders:read` scope has no write permission.
5. Billing audience does not pass Orders' validator.
6. Tenant B cannot read tenant A's order.
7. AS `active:false` creates no successful Authentication.

**Only when tests call the AS stub endpoint and verify the request** is introspection integration proven. `opaqueToken()` or mocked principals cannot do that.

## 35. AS inactive and AS outage must have distinct tests

Two situations:

**A. AS processed successfully yet token is unusable:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**B. AS could not verify due to connectivity/caller errors:**

```text
Connect timeout
Read timeout
AS 500/503
AS 401 vì credential RS sai
TLS certificate invalid
```

In both cases, **Orders data must not be returned**. However, metrics/audits and public error statuses may differ:

- Inactive tokens usually lead to `401 invalid_token` per Bearer handler.
- AS timeout/caller auth failures are infrastructure errors; classify properly, not necessarily `401`.
- If an unexpired security cache exists, using it per policy may be allowed; cache past TTL must fail closed.
- Never return raw AS credentials/tokens or stack traces to clients.

Tests should assert **no valid Authentication and no protected data**, with the appropriate reason category. Do not hardcode that all timeouts must return 401 across every Spring version.

## 36. Audience and issuer: testing token substitution

An attacker has a Billing token:

```json
{
  "active": true,
  "sub": "alice-orders",
  "scope": "orders:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com"
}
```

If RS looks only at `sub` and `scope`, this token could pass. **This is an audience binding bug**, not a missing scope.

Negative tests:

- Right `sub` + right scope + **wrong audience** → deny.
- Right audience + right scope + **unknown issuer** → deny.
- Right issuer/audience yet **different tenant** → deny.
- Missing or wrong-type `aud` when required by policy → deny.
- Similar audiences like `/orders-admin` → no substring matching.
- Staging AS token → production RS denies.

There are two ways to guarantee this: AS returns `active:true` only for the matching RS caller per contract, or RS validates `aud`/issuer from introspection. **Tests must prove the contract is actually enforced**, rather than assuming Spring knows the system's audience by default.

## 37. Scopes/roles from tokens must not be self-declarable

Do not trust:

```http
GET /api/orders/A-101 HTTP/1.1
Authorization: Bearer token-read-only
X-Roles: ROLE_ADMIN
X-Scope: orders:delete
X-User-Id: alice-orders
X-Tenant-Id: tenant-B
```

This test must prove custom HTTP headers do not create `GrantedAuthority` or override `sub`/tenant from introspection.

Similarly, JSON body:

```json
{
  "owner": "alice-orders",
  "tenant": "tenant-A",
  "permissions": ["orders:delete"]
}
```

must not allow the client to self-grant permissions. The server must draw identity/entitlements from verified Authentication and trusted business policies.

**If an internal gateway is authorized to attach trusted identity headers**, tests must confirm headers are accepted only from authenticated mTLS/trusted ingress, while client-supplied headers are stripped before forwarding.

## 38. Testing permissions when revocation and caching change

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

Tests must measure:

- Active token before revocation → valid path is permitted.
- Revoked token after cache invalidation/TTL → rejected.
- Do not store `active:true` cache past `exp`.
- Partition cache keys by issuer/RS/tenant/policy version.
- Never use Orders entries in Billing or another tenant.
- AS timeout when cache expires → do not fail open.
- Concurrent requests during revocation → behavior stays within the published revocation SLO.

**Do not claim opaque tokens revoke instantaneously if RS caches `active:true`.** Describe and test the staleness window.

## 39. Race conditions and TOCTOU when permissions change mid-request

A check:

```text
10:00:00 Service checks Alice owns order A-101 -> true
10:00:01 Order ownership transfers to Bob
10:00:02 Service updates A-101 as Alice
```

This is **time-of-check to time-of-use (TOCTOU)**. Testing only once with a static DB may miss it.

Mitigations:

- Perform conditional updates with tenant/owner inside **the same SQL statement/transaction**.
- Use optimistic locking/version columns where appropriate.
- Place authorization checks inside the same transaction boundary as mutations.
- Enforce row-level security/database policies in high-assurance systems.
- For external side effects, use outbox/transactional policies ensuring nothing publishes before authorization.

SQL example:

```sql
UPDATE orders
SET status = :next_status, version = version + 1
WHERE id = :order_id
  AND tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND version = :expected_version;
```

Tests must assert `affected_rows == 0` if owner/tenant/version mismatches, **never** turning a `0` result into "update succeeded."

## 40. Testing permissions with CSRF and CORS: do not measure the wrong thing

In Spring Security, POST may be blocked by CSRF before reaching the scope rule, while cross-origin browser requests may be blocked by CORS preflight.

Tests verifying `orders:write` must ensure:

- CSRF rules fit the architecture: stateless Bearer-only differs from cookie-authenticated web UIs.
- If CSRF is enabled, tests provide a valid CSRF token before asserting scope denial.
- CORS preflight `OPTIONS` is handled per policy, not requiring the real request's Bearer token.
- Actual `POST/GET` requests remain protected by tokens and permissions.
- Never disable CSRF globally just to make tests pass in an app that still has session-cookie endpoints.
- Never treat CORS as authentication: Postman/server-to-server can still send requests even when browser CORS blocks them.

**If a test gets 403 due to missing CSRF**, never record "pass: insufficient scope" without proving scope authorization actually ran.

## 41. Error codes and information that must not be leaked

| Situation | Typical HTTP | Additional checks to test |
| --- | --- | --- |
| No token, protected API | `401` | Returns no data |
| Inactive/invalid token | `401 invalid_token` | Leaks no AS metadata |
| Active token lacking scope | `403 insufficient_scope` when handler supports | Zero side effects |
| Sufficient scope, wrong owner | `403` or `404` | Does not disclose owner/resource |
| Different tenant | `403` or `404` | Does not leak tenant existence |
| AS timeout | Per exception mapping, usually 5xx | Fail closed, do not label token revoked |
| Non-existent route | `404` | Do not interpret as authorization evidence |
| Unsupported method | `405` | Do not interpret as successful scope check |
| JSON validation error | `400` | Do not mask permission tests |

To test permissions, send a **valid route/method/payload** first. Only then confirm denial came from the exact rule.

Error responses should never include raw access tokens, client secrets, another user's `sub`, AS scope lists, or unauthorized resource IDs.

## 42. Mutation testing to prove rules actually take effect

A test asserting "no permission gives 403" might pass due to a different bug. **Mutation testing** verifies suite strength via controlled modifications:

- Temporarily remove `hasAuthority` on a route.
- Change `&&` to `||` in policy.
- Remove the `tenant_id` predicate from a query.
- Change owner comparison to always true.
- Disable `@EnableMethodSecurity` in a test context.
- Remove audience checks in a custom introspector.
- Cache `active:true` tokens indefinitely.
- Flip missing `sub` from deny to allow.

**Expectation:** the suite must fail on the corresponding negative tests. If flipping a rule to "always allow" leaves tests green, authorization test coverage is lacking.

Within the scope of STEP 4, this is a **guided testing methodology**, not a requirement for workers to run a mutation framework or edit real code.

## 43. Complete authorization table to turn into parameterized tests

Example matrix:

| Caller | Token/aud/scope | Target | Expected |
| --- | --- | --- | --- |
| Anonymous | No token | GET A-101 | DENY/401 |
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
| Alice delete scope | Orders + delete | DELETE A-101 | Per owner/policy |
| Reconcile worker | Service + reconcile | Internal reconcile | ALLOW if client approved |
| Reconcile worker | Service + reconcile | GET user order | DENY |
| Alice user token | User read/write | Internal reconcile | DENY |
| Carol | Tenant B + write | POST with tenant A in body | Must not create tenant A order |
| Alice | Read scope + spoofed admin header | DELETE A-101 | DENY |
| Alice | Read + query owner=bob | GET list | Only Alice's records |
| Any | Revoked token yet cached within TTL | Any protected API | Per approved revocation SLA |
| Any | Expired cache + AS outage | Any protected API | DENY |
| Any | DPoP-bound token without proof | Any bound endpoint | DENY |
| Any | mTLS-bound token with wrong cert | Any bound endpoint | DENY |

The table can be turned into JUnit `@ParameterizedTest`/`@MethodSource`, while ensuring test data and assertions **target the right layer**. Do not force all invalid-token tests through `opaqueToken()` since that helper builds a pre-authenticated Authentication.

## 44. Parameterized tests: avoiding duplication while keeping causes clear

A JUnit structure:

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

This is an illustrative snippet; test class, imports, and database fixtures are required. For policies using 404 to hide objects, adjust expected status accordingly.

Advantage: the matrix is easy to extend; disadvantage: it does not directly state the reason when a row fails. Add **case descriptions** and dedicated tests for tricky conditions such as AS outages, race/TOCTOU, no-side-effect, or DPoP binding.

## 45. Testing against permission leaks via caches and auxiliary systems

A request denied at the controller does not mean the system is completely safe if data leaks elsewhere:

- CDN response caching returning Alice's body to Bob.
- Search index not filtered by tenant.
- GraphQL resolver bypassing method security.
- Export jobs using global queries without owner constraints.
- Event consumers trusting `sub` from unauthenticated payloads.
- Debug/Actuator endpoints exposing Authentication attributes.
- Metrics/logs using principal IDs or raw tokens as labels.
- File download endpoints checking only file ID without checking order owner.

Integration tests should cover **alternate entrypoints** reaching the same resource. Sharing a single policy across REST reads, exports, downloads, batches, and downstream workers reduces the risk of "one forgotten path."

For HTTP caches holding user data, test `Cache-Control` and variation keys matching authentication/tenant; never cache sensitive bodies as public responses.

## 46. Testing permissions in WebFlux and reactive principals

In WebFlux, scope and principal concepts are similar, yet infrastructure differs:

| Servlet | Reactive |
| --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `HttpSecurity` | `ServerHttpSecurity` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `MockMvc` | `WebTestClient` |
| `opaqueToken()` RequestPostProcessor | `mockOpaqueToken()` reactive test configurer |
| `SecurityContextHolder` request thread | Reactor security context |

Example WebFlux test structure:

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

This follows Spring Security reactive test support; appropriate imports and a `SecurityWebFilterChain` test context are needed. Like Servlet `opaqueToken()`, mock reactive tokens **do not prove HTTP introspection with AS**.

Separately test `Mono.error`/timeouts, Reactor context propagation, and business ACLs so principals never mix across subscribers/requests.

## 47. Pre-production authorization testing checklist

### Token authentication and binding

- [ ] Test missing tokens, invalid/inactive/revoked tokens, and AS outages.
- [ ] Test wrong AS caller credentials do not fail open.
- [ ] Wrong audience/issuer/tenant are rejected.
- [ ] `exp`/`nbf`/revocation cache follow trust contract.
- [ ] Sender-constrained tokens have proof/certificate tests where applicable.
- [ ] Only real Bearer header tests through the filter prove integration; `opaqueToken()` is strictly for authorization simulation.

### Principal and authorities

- [ ] Test accurate scope → `SCOPE_` authorities.
- [ ] Test read-only cannot write/delete.
- [ ] Test role hierarchy/OR/AND with negative cases.
- [ ] Test missing/wrong-type `sub`/`tenant_id` fail closed when endpoints require them.
- [ ] Test user tokens vs service tokens do not mix permissions.
- [ ] Test client-supplied `X-Role`/`X-User-Id`/query identities are not trusted.

### HTTP, methods, and data

- [ ] Test GET/POST/PATCH/DELETE individually with accurate matcher ordering.
- [ ] Test `@EnableMethodSecurity` and proxy wiring.
- [ ] Test self-invocation, batch, job, and export paths.
- [ ] Test same-tenant owner mismatch and cross-tenant.
- [ ] Test list/search/pagination counts leak no data.
- [ ] Test `@PostAuthorize` is used only appropriately, with zero side effects on write denial.
- [ ] Test race/TOCTOU and conditional DB updates where required by business logic.
- [ ] Test CSRF/CORS do not obscure scope checks.
- [ ] Test consistent 403/404 policies leaking no other identities.

### Runtime, privacy, and regression

- [ ] Caches partition properly by issuer/RS/tenant, TTL, and revoke SLO.
- [ ] Denied requests create no DB rows, outbox events, webhooks, or unauthorized jobs.
- [ ] SecurityContext does not leak across requests/reactive subscribers.
- [ ] Logs/metrics/responses contain no tokens/secrets/PII outside policy.
- [ ] Integration tests exist with an HTTP AS stub and staging E2E where needed.
- [ ] Test suite catches removal of permission checks via mutation tests/reviews.
- [ ] No production tokens/secrets are used in fixtures.

## 48. Self-check questions

**1. How does testing authorization differ from testing token validity?**  
Token validity proves only authentication; authorization also depends on audience, scope, principal, tenant, owner, and business rules.

**2. Is `active:true` enough to read every order?**  
No. `SCOPE_orders:read`, right audience/issuer, and owner/tenant/ACL are needed.

**3. Why must Alice reading Bob's order even in the same tenant be denied?**  
Because owner-level authorization is independent of tenant and scope.

**4. Does `@WithMockUser` create a default `OAuth2AuthenticatedPrincipal`?**  
No. Normally it creates `UsernamePasswordAuthenticationToken`/`UserDetails`.

**5. Does `opaqueToken()` in MockMvc actually call AS introspection?**  
No. It injects a fake Authentication into the test request.

**6. Which test proves Spring invokes introspection from a Bearer header?**  
MockMvc sending `Authorization: Bearer T` and verifying a mock `OpaqueTokenIntrospector`; or an HTTP AS stub to verify RFC 7662.

**7. Why does a 403 test on POST sometimes fail to prove a scope check?**  
It might come from a missing CSRF token, wrong route, or validation before the scope rule runs.

**8. Is `hasRole("ADMIN")` the same as `hasAuthority("SCOPE_orders:read")`?**  
No. Roles typically use `ROLE_`; OAuth2 scopes typically use `SCOPE_`.

**9. When `@PreAuthorize` is called internally via `this`, what must be tested?**  
Proxy-based method security may not intercept self-invocation; test real entrypoints.

**10. Why is `@PostAuthorize` dangerous for write operations?**  
Because code can execute side effects before permissions are checked.

**11. Is asserting only HTTP 403 for an unauthorized DELETE enough?**  
No. Assert the record still exists and no outbox event/webhook/job was emitted.

**12. Why do list APIs need to check `totalElements` and pagination?**  
Because count metadata can disclose unauthorized resources even when the body is filtered.

**13. Can a Billing token with the same `sub` and similar scopes to Orders be used at Orders?**  
No. Audience/resource binding must match the RS.

**14. Can tenant be taken from a client-declared `X-Tenant-Id` to grant permissions?**  
No, unless it is a header across a verified, trusted authentication boundary.

**15. Can a machine token with `client_id` be used on a user-only endpoint?**  
No. Explicit principal-kind policies and grant/identity contracts are required.

**16. Can an AS timeout temporarily treat a token as valid?**  
No. RS must fail closed, unless a policy-valid unexpired cache exists.

**17. Why use a fake Clock to test revocation/cache TTL?**  
To test exact time boundaries quickly and avoid flaky tests from `Thread.sleep`.

**18. When ownership transfers mid-request, what must be tested?**  
TOCTOU risk; conditional/transactional updates must prevent the old user from writing after losing permission.

**19. What bugs can mutation testing uncover in a permission suite?**  
If removing tenant/owner/scope checks leaves tests green, the suite lacks bypass detection.

**20. What is the success criterion for testing authorization rules?**  
**The right person does the right thing on the right resource; every other subject is denied before side effects, with zero data leaks and zero fail-open when verification fails.**

## 49. References

- [Spring Security — Servlet Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `AuthorizationManager`, authorities, and policy decisions.
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `authorizeHttpRequests`, matchers, deny/allow policies.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter`.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, authorities, principal/attribute injection, and test limits.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithSecurityContext`/security-context factories.
- [Spring Security — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `@WithMockUser`, RequestPostProcessor, and SecurityContext.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): RFC 7662 introspection, `SCOPE_` mapping, Authentication principal.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): HTTP Bearer extraction and transport.
- [Spring Security — Reactive Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOpaqueToken()` and WebFlux test utilities.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, revocation, privacy, and caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP `401`/`403` and `WWW-Authenticate`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): scope, audience, token replay/credential security.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience binding.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): grant/token lifecycle.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender constraint proof verification.
- [RFC 8705 — OAuth mTLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender binding.
- [OWASP API Security 2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): BOLA/IDOR and objects in APIs.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, authorization testing.
- [OWASP Testing Guide — Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/): methodology for testing permissions, IDOR, privilege escalation.

> **Remember:** **Testing authorization rules does not stop at `active:true` or HTTP 200.** Test all layers: **opaque token authenticated → valid issuer/audience → valid scope/authority → valid user/service principal → valid tenant/owner/ACL → zero side effects on deny**. Spring Security Test `opaqueToken()` fits simulating principals/authorities; **Bearer header + mock introspector** checks filter/provider wiring; **HTTP AS stub** checks real RFC 7662. Test both right and wrong users, same tenant and cross-tenant, GET/POST/PATCH/DELETE, list/bulk/export, AS errors, caching/revocation, self-invocation, and TOCTOU. **A secure system is one proven to block unauthorized requests from reading data or causing changes — even when the token is valid.**
