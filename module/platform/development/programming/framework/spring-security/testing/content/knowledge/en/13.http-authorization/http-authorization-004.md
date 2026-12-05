# Owner- and Tenant-Based Authorization at the HTTP and Business Layers

## 1. Logged In with the Right Role, Yet Still Forbidden to View the Resource

Suppose Alice and Bob are both logged in and both have the `SCOPE_orders.read` authority. Alice owns order `A-101`. If Bob changes the ID in the URL from his own order to `A-101` and manages to read its contents, the system suffers from **Broken Object Level Authorization (BOLA)**, often referred to as a form of **IDOR (Insecure Direct Object Reference)**. In multi-organization systems, the bug is even more severe: an account from tenant B can access tenant A's orders.

A URL rule such as:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

only proves that the caller has permission to read **a category of resource**. It does not prove the caller has permission to read **the specific object** in the URL. To protect properly, the application must verify all of the following together:

1. **HTTP authorization:** Is the caller authenticated and holding the scope/role required for the operation?
2. **Tenant boundary:** Does the caller genuinely belong to the requested tenant, and does the resource reside in that tenant?
3. **Business authorization:** Is the caller the owner, an administrator of the **right tenant**, or granted explicit business access?
4. **Data query:** Does the query read/modify only data within the permitted tenant and user scope?

In **SPRING_SECURITY_TESTING**, we verify these boundaries using `spring-security-test` on **Servlet** with `MockMvc` and **Reactive** with `WebTestClient`. Tests using `SecurityContext`, `@WithMockUser`, or simulated JWT/OAuth2/OIDC principals must maintain a clear distinction: simulating an identity tests **authorization logic**, whereas token signatures, trusted claims, and real login flows require separate tests.

### Expected Outcomes After This Lesson

- Distinguish HTTP-layer authorization from record/resource-level authorization and tenant scope.
- Design a **deny-by-default** policy that never trusts client-supplied user/tenant IDs.
- Check ownership based on an authenticated identity and trusted server-side data.
- Use `@PreAuthorize`/service policies and tenant-scoped repository queries; understand the risk of checking first and then querying/updating without conditions.
- Write complete test cases covering permitted, wrong owner, wrong tenant, missing scope, and unauthenticated requests in MockMvc/WebTestClient.
- Know when `403` or `404` is the right API choice and how to verify there is no data leakage or side effect.

## 2. Example Model: Orders Belonging to Users and Organizations

Suppose an order-management API follows a multi-tenant model:

```text
Tenant A
 ├─ alice (USER)       ── owns order A1
 ├─ bob (USER)         ── owns order A2
 └─ admin-a (TENANT_ADMIN)

Tenant B
 ├─ charlie (USER)     ── owns order B1
 └─ admin-b (TENANT_ADMIN)
```

Principals are only granted permissions within their authenticated tenant. `ROLE_TENANT_ADMIN` does **not** mean administering every tenant; it only grants administrative permissions within the corresponding tenant after passing the tenant check.

The API exposes two main endpoints:

| Request | HTTP-layer authority | Business-layer authority |
| --- | --- | --- |
| `GET /api/tenants/{tenantId}/orders/{orderId}` | Authenticated and has `SCOPE_orders.read` | Tenant matches identity **and** caller is the owner or an admin of the tenant |
| `PATCH /api/tenants/{tenantId}/orders/{orderId}` | Authenticated and has `SCOPE_orders.write` | Tenant matches identity **and** caller is the owner or an admin of the tenant |

In this example, the active tenant is carried in the `tenant_id` claim of a JWT **already verified by the Resource Server**. The `sub` claim is the user identifier; an order record stores `tenantId` and `ownerSubject`. We intentionally use bearer tokens for the API to focus on authorization; CSRF is disabled **only in an API configuration that does not use cookies for authentication**. If a frontend uses sessions/cookies, apply CSRF appropriately—never copy a CSRF-disabled configuration blindly.

Hard-to-guess UUIDs **do not replace** authorization. Attackers can still obtain IDs from logs, shared links, other APIs, or leaked data.

## 3. Three Control Layers and Each Layer's Responsibilities

| Layer | Available information | What should be checked | What cannot be concluded from this layer alone |
| --- | --- | --- | --- |
| **HTTP security** | Method, path, Authentication, GrantedAuthority | Authenticated status, permission to call the endpoint type, deny unknown paths by default | Whether the user owns `orderId` |
| **Service/domain policy** | Trusted principal, tenant, record, business state | Valid tenant, ownership, role within the organization, modifiable state | Whether the decoder verified a real JWT if tests use a mock principal |
| **Repository/database** | Raw data and query predicates | Always filter by tenant; on update/delete add ownership/role predicates when needed | That the query alone replaces all HTTP rules |

A valid request typically flows through this chain:

```mermaid
flowchart TD
    A[HTTP request] --> B{Valid authentication?}
    B -- No --> C[401 or login redirect]
    B -- Yes --> D{Has endpoint scope or role?}
    D -- No --> E[403]
    D -- Yes --> F{Valid and matching tenant?}
    F -- No --> G[403 or 404 per API policy]
    F -- Yes --> H{Is owner or authorized in tenant?}
    H -- No --> G
    H -- Yes --> I[Tenant-scoped query/update]
    I --> J[Business response]
```

**Core principle:** The URL may contain `tenantId` and `orderId` for routing, but they are **untrusted input**. Never infer permission from the caller knowing an ID or sending an `X-Tenant-Id` header. If the system allows a user to switch between multiple tenants, the server must verify membership and the active tenant from a trusted source before applying permissions.

## 4. Authorization Matrix by Owner and Tenant

Suppose the database contains these records:

| Record | Tenant in DB | `ownerSubject` |
| --- | --- | --- |
| `A1` | `tenant-a` | `alice` |
| `A2` | `tenant-a` | `bob` |
| `B1` | `tenant-b` | `charlie` |

For all authenticated `GET` requests in the following table, assume the principal is granted `SCOPE_orders.read`; `PATCH` cases use `SCOPE_orders.write`. This example **returns 403** when the service policy denies access to an object, including objects not found within the tenant. An application may instead choose to hide resources with `404`; decide on one convention and test it consistently.

| Identity | Request | Outcome | Reason |
| --- | --- | ---: | --- |
| Anonymous | `GET tenant-a/A1` | `401` | No identity |
| Alice, tenant A | `GET tenant-a/A1` | `200` | Right tenant, right owner |
| Bob, tenant A | `GET tenant-a/A1` | `403` | Same tenant but not the owner |
| Admin A, tenant A | `GET tenant-a/A1` | `200` | Admin privilege in the right tenant |
| Charlie, tenant B | `GET tenant-a/A1` | `403` | Wrong tenant despite having scope |
| Admin B, tenant B | `GET tenant-a/A1` | `403` | Tenant B admin does not administer tenant A |
| Alice, tenant A, **missing read scope** | `GET tenant-a/A1` | `403` | Blocked at HTTP layer |
| Alice, tenant A | `PATCH tenant-a/A1` | `204` | Right tenant, owner, write scope |
| Bob, tenant A | `PATCH tenant-a/A1` | `403` | Neither owner nor admin |
| Admin A, tenant A | `PATCH tenant-a/A1` | `204` | Admin in the right tenant, has write scope |
| Alice, tenant A, **missing write scope** | `PATCH tenant-a/A1` | `403` | Blocked at HTTP layer |

Key takeaway: **Two users with the exact same role and scope still get different outcomes** when one owns the object and the other does not. Likewise, admins of two different tenants do not share access scopes.

## 5. Servlet HTTP Configuration: Checking the Operation Type

Spring MVC example using a JWT Bearer Resource Server:

```java
@Configuration
@EnableMethodSecurity
class OrderSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET,
                    "/api/tenants/{tenantId}/orders/{orderId}"
                ).hasAuthority("SCOPE_orders.read")
                .requestMatchers(
                    HttpMethod.PATCH,
                    "/api/tenants/{tenantId}/orders/{orderId}"
                ).hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

Assume this API only uses `Authorization: Bearer ...` and does not use session cookies for state-changing operations. In systems that also use web sessions/cookies, separate the filter chains appropriately and **keep CSRF enabled where protection is needed**. Every change to CSRF configuration must be verified by actual tests.

This configuration has two limitations to keep in mind:

- `hasAuthority("SCOPE_orders.read")` ensures the principal holds that authority **after JWT mapping**. It does not check tenant or ownership by itself.
- `@EnableMethodSecurity` enables method security, but it only takes effect when calls go through the **Spring proxy** of the protected bean; internal calls within the same object (`self-invocation`) can bypass the interceptor.

A JWT Resource Server needs a properly configured `JwtDecoder` to verify signature, issuer, expiration, and other token requirements. A test using `spring-security-test`'s `jwt()` simulates the principal and **does not run full signature decoding**.

## 6. Obtaining the Tenant from a Trusted Source

With a single tenant per access token, an authenticated `JwtAuthenticationToken` might contain:

```json
{
  "sub": "alice",
  "tenant_id": "tenant-a",
  "scope": "orders.read orders.write"
}
```

To trust `tenant_id` and `sub` in real requests, the application must verify that the token comes from an accepted issuer, check its signature, expiration, and any required constraints (such as audience). If the token is untrusted, both the tenant and subject in the claims could be forged.

In an API with the URL `/api/tenants/tenant-a/orders/...`, **compare the tenant from the path against the trusted tenant in Authentication**. For instance, a JWT carrying `tenant_id=tenant-b` must not be able to change the URL to `tenant-a` to read tenant A's data.

For systems where one account belongs to multiple tenants, do not stuff a list of permissions into a header and trust that header. Valid approaches include:

1. The token carries an active tenant confirmed by a trusted issuing system with controlled tenant switching; or
2. The server receives the requested tenant and looks up the principal's membership/role in that tenant from a **trusted data source**.

An unverified tenant from a route or header is merely a **request parameter**, not an access permission.

## 7. Checking Ownership at the Business Layer

Suppose the `orders` table has columns `id`, `tenant_id`, `owner_subject`, and `title`. The Spring Data JPA repository should provide a query scoped by both ID and tenant:

```java
interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByIdAndTenantId(UUID id, String tenantId);
}
```

Do not call `findById(orderId)` and assume that just because the ID is valid, the order belongs to the caller's tenant. A tenant-conditioned lookup creates an extra data boundary and reduces the risk of missing a check in another business branch.

Next, define a policy bean. It checks the token, tenant, scope, and record-level permission together:

```java
@Component("orderPolicy")
class OrderPolicy {
    private final OrderRepository repository;

    OrderPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication auth, String tenantId, UUID orderId) {
        return allowed(auth, tenantId, orderId, "SCOPE_orders.read");
    }

    public boolean canRename(Authentication auth, String tenantId, UUID orderId) {
        return allowed(auth, tenantId, orderId, "SCOPE_orders.write");
    }

    private boolean allowed(
            Authentication auth, String tenantId, UUID orderId,
            String requiredScope) {

        if (tenantId == null || orderId == null
                || !(auth instanceof JwtAuthenticationToken jwtAuth)
                || !auth.isAuthenticated()
                || !tenantId.equals(
                    jwtAuth.getToken().getClaimAsString("tenant_id"))
                || jwtAuth.getToken().getSubject() == null
                || !hasAuthority(auth, requiredScope)) {
            return false;
        }

        // Only query after the tenant from the JWT matches the requested tenant.
        return repository.findByIdAndTenantId(orderId, tenantId)
            .map(order -> canAccessLoaded(auth, tenantId, order, requiredScope))
            .orElse(false);
    }

    public boolean canAccessLoaded(
            Authentication auth, String tenantId,
            OrderEntity order, String requiredScope) {

        if (!(auth instanceof JwtAuthenticationToken jwtAuth)
                || !auth.isAuthenticated()) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken();
        String tokenTenant = jwt.getClaimAsString("tenant_id");
        String subject = jwt.getSubject();

        if (tokenTenant == null || subject == null
                || !tokenTenant.equals(tenantId)
                || !tenantId.equals(order.getTenantId())
                || !hasAuthority(auth, requiredScope)) {
            return false;
        }

        boolean isOwner = subject.equals(order.getOwnerSubject());
        boolean isTenantAdmin =
            hasAuthority(auth, "ROLE_TENANT_ADMIN");

        return isOwner || isTenantAdmin;
    }

    private boolean hasAuthority(Authentication auth, String authority) {
        return auth.getAuthorities().stream()
            .anyMatch(a -> authority.equals(a.getAuthority()));
    }
}
```

**Why does the policy accept both `tenantId` and `orderId`?** The tenant from the URL is the requested target, while the tenant in the JWT defines the identity's authorized scope. The record itself must also belong to that same tenant. Checking all three avoids overlooking a critical link.

This policy grants `ROLE_TENANT_ADMIN` access within the current tenant. If a tenant admin has different permissions from an owner—for instance, read-only without edit rights—separate the `canRead` and `canRename` rules rather than sharing the same permission as in this example.

### Limitations of `@WithMockUser`

The policy above requires a `JwtAuthenticationToken` and the `tenant_id`/`sub` claims. A test using only:

```java
@WithMockUser(username = "alice", roles = "USER")
```

does not automatically carry those two claims and does not create a `JwtAuthenticationToken`. Applied as-is, the policy will return `false`. In tests for a **JWT-based application**, use `jwt()` (MockMvc), `mockJwt()` (WebFlux), or a `@WithSecurityContext` factory tailored to the application's Authentication type.

For session-login applications, the policy should accept a domain-specific principal, or look up tenant membership on the server using `Authentication.getName()`; do not force a session application to use `JwtAuthenticationToken` just to match this JWT example.

## 8. Attaching the Policy to the Service and Keeping Tenant Conditions in Queries

The service enforces permissions at the business boundary:

```java
@Service
class OrderService {
    private final OrderRepository repository;
    private final OrderPolicy policy;

    OrderService(OrderRepository repository, OrderPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    @PreAuthorize(
        "@orderPolicy.canRead(authentication, #tenantId, #orderId)")
    @Transactional(readOnly = true)
    public OrderView read(
            @P("tenantId") String tenantId,
            @P("orderId") UUID orderId) {

        OrderEntity order = repository
            .findByIdAndTenantId(orderId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new OrderView(order.getId(), order.getTitle());
    }

    @PreAuthorize(
        "@orderPolicy.canRename(authentication, #tenantId, #orderId)")
    @Transactional
    public void rename(
            @P("tenantId") String tenantId,
            @P("orderId") UUID orderId,
            RenameOrderRequest request) {

        OrderEntity order = repository
            .findByIdAndTenantId(orderId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        // Re-check permissions on the record to be modified inside the transaction.
        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();
        if (!policy.canAccessLoaded(
                auth, tenantId, order, "SCOPE_orders.write")) {
            throw new AccessDeniedException("Cannot update order");
        }

        order.setTitle(request.title()); // JPA dirty checking within the transaction
    }
}

record OrderView(UUID id, String title) {}

record RenameOrderRequest(String title) {}
```

The `@P` annotation here comes from `org.springframework.security.access.method.P`, ensuring SpEL resolves `#tenantId` and `#orderId` reliably even if compiler settings do not preserve parameter names. The snippet assumes `OrderEntity` is a JPA entity with appropriate getters and setters.

The controller simply passes request parameters to the service; it does not validate permissions based on client-supplied values:

```java
@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    OrderView read(
            @PathVariable String tenantId,
            @PathVariable UUID orderId) {
        return orders.read(tenantId, orderId);
    }

    @PatchMapping("/{orderId}")
    ResponseEntity<Void> rename(
            @PathVariable String tenantId,
            @PathVariable UUID orderId,
            @RequestBody RenameOrderRequest request) {

        orders.rename(tenantId, orderId, request);
        return ResponseEntity.noContent().build();
    }
}
```

The example checks ownership both in `@PreAuthorize` and inside the write operation. The reason: an evaluation before the service runs can become stale if ownership or the resource changes concurrently; for critical updates, ensure the tenant/owner condition still holds **at write time**.

To prevent **time-of-check/time-of-use (TOCTOU)** bugs, in addition to checking inside the transaction, you can use an `UPDATE ... WHERE id = ? AND tenant_id = ? AND owner_subject = ?` statement or appropriate locking/versioning, then verify the number of rows actually updated. These measures matter for high-concurrency operations or mutable ownership data. If the policy allows a tenant admin to modify any order in the tenant, the update statement must accurately reflect both permission branches.

**Performance caveat:** The example `@PreAuthorize` and service read the repository twice for clarity. In a production application, you can design a single service method that loads the record by tenant, checks permissions on the loaded record, and performs the operation within a transaction, or uses conditional queries to reduce round-trips. Never sacrifice consistency just to shorten a policy expression.

## 9. MockMvc: Testing Access Control on Real Objects

To prove both HTTP rules and `@PreAuthorize`, use tests that run through the **real security filter chain and real service**. If you use `@WebMvcTest` and mock the entire `OrderService`, the service method with `@PreAuthorize` may never be invoked; a `200` or `403` from the HTTP slice alone does not prove ownership enforcement.

One option is `@SpringBootTest` + `@AutoConfigureMockMvc`, keeping the real service and policy while mocking the repository in a controlled manner for permission tests. The examples below assume Spring Boot 3.4+ with `@MockitoBean`; on older versions, adjust to the supported mock bean mechanism. With `@SpringBootTest`, the context also needs a valid `JwtDecoder` or mock decoder bean to initialize the Resource Server, even though `jwt()` may bypass the decoder step during request execution.

Fixture setup:

```java
static final UUID A1 = UUID.fromString(
    "11111111-1111-1111-1111-111111111111");
static final UUID B1 = UUID.fromString(
    "22222222-2222-2222-2222-222222222222");

@MockitoBean OrderRepository repository;

@BeforeEach
void fixture() {
    when(repository.findByIdAndTenantId(A1, "tenant-a"))
        .thenReturn(Optional.of(
            new OrderEntity(A1, "tenant-a", "alice", "alice order")));
    when(repository.findByIdAndTenantId(B1, "tenant-b"))
        .thenReturn(Optional.of(
            new OrderEntity(B1, "tenant-b", "charlie", "charlie order")));
}
```

In this example, `OrderEntity(...)` is a test constructor taking `id`, `tenantId`, `ownerSubject`, and `title`. The tests use static imports for Mockito's `when`, Spring Security Test's `jwt`, and MockMvc's `get`, `patch`, and `status`.

Create a helper to supply an identity with a tenant and authorities:

```java
private RequestPostProcessor principal(
        String subject, String tenant, String... authorities) {

    SimpleGrantedAuthority[] granted = Arrays.stream(authorities)
        .map(SimpleGrantedAuthority::new)
        .toArray(SimpleGrantedAuthority[]::new);

    return jwt()
        .jwt(token -> token
            .subject(subject)
            .claim("tenant_id", tenant))
        .authorities(granted);
}
```

### Positive and Negative Cases for the Same Order

The following methods belong in a test class with `@Autowired MockMvc mvc` and the fixture above:

```java
@Test
void ownerCanReadOwnOrder() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("alice", "tenant-a", "SCOPE_orders.read")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.title").value("alice order"));
}

@Test
void sameTenantDifferentOwnerIsForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("bob", "tenant-a", "SCOPE_orders.read")))
       .andExpect(status().isForbidden());
}

@Test
void tenantAdminCanReadWithinOwnTenant() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal(
                "admin-a", "tenant-a",
                "SCOPE_orders.read", "ROLE_TENANT_ADMIN")))
       .andExpect(status().isOk());
}

@Test
void otherTenantIsForbiddenEvenWithReadScope() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("charlie", "tenant-b", "SCOPE_orders.read")))
       .andExpect(status().isForbidden());
}

@Test
void otherTenantAdminIsAlsoForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal(
                "admin-b", "tenant-b",
                "SCOPE_orders.read", "ROLE_TENANT_ADMIN")))
       .andExpect(status().isForbidden());
}

@Test
void ownerWithoutReadScopeIsForbiddenByHttpRule() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("alice", "tenant-a", "SCOPE_profile.read")))
       .andExpect(status().isForbidden());
}

@Test
void anonymousMustAuthenticate() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/orders/{id}", A1))
       .andExpect(status().isUnauthorized());
}
```

The owner and tenant tests intentionally grant the **same `SCOPE_orders.read` scope** so that a `403` comes from the business policy rather than a missing scope. Conversely, the missing-scope test uses the valid owner and tenant to isolate the HTTP-layer condition.

### Testing Write Operations and Side Effects

For a Bearer Resource Server not using session cookies as in this example, CSRF is disabled for this API. If your application uses sessions/cookies, `PATCH` tests must send a valid CSRF token so you do not confuse a CSRF `403` with an object-permission `403`.

```java
@Test
void ownerWithWriteScopeCanRename() throws Exception {
    mvc.perform(patch("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("alice", "tenant-a", "SCOPE_orders.write"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"renamed\"}"))
       .andExpect(status().isNoContent());
}

@Test
void anotherUserCannotRenameOwnersOrder() throws Exception {
    mvc.perform(patch("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("bob", "tenant-a", "SCOPE_orders.write"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"stolen\"}"))
       .andExpect(status().isForbidden());
}

@Test
void ownerWithoutWriteScopeCannotRename() throws Exception {
    mvc.perform(patch("/api/tenants/tenant-a/orders/{id}", A1)
            .with(principal("alice", "tenant-a", "SCOPE_orders.read"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"stolen\"}"))
       .andExpect(status().isForbidden());
}
```

With a mocked repository fixture, you can hold a reference to the `OrderEntity` and check its `title` after a forbidden request to verify the service did not run the update branch. **Never** treat that as proof that real persistence was not modified. Add an integration test using a test database and re-read the record after a `403` request, especially for writes with side effects or asynchronous events.

### Distinguishing Mocked Repository Tests from Database Tests

| Test type | What it can prove | What it does not fully prove |
| --- | --- | --- |
| MockMvc + real service/policy, mocked repository | Filter chain, method security, owner/tenant logic against fixture data | Whether real SQL filters by tenant properly, race conditions, write transactions |
| `@DataJpaTest`/repository integration | `findByIdAndTenantId` query, database mapping, tenant isolation | The full HTTP security chain |
| End-to-end/integration with real DB or Testcontainers | Request → authentication/authorization → service → query → data | Signature validation of mocked tokens, unless a real Bearer token is sent through the decoder |

You should have at least one test verifying the real query:

```java
assertThat(repository.findByIdAndTenantId(A1, "tenant-a")).isPresent();
assertThat(repository.findByIdAndTenantId(A1, "tenant-b")).isEmpty();
```

Place these assertions in a repository test backed by real database fixtures; do not use them as proof of SQL queries if the repository is mocked.

## 10. Reactive/WebFlux: Keeping Tenant in the Reactor Context

On WebFlux, HTTP authorization uses `SecurityWebFilterChain`. You can keep the same scope rules:

```java
@Configuration
class ReactiveOrderSecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET,
                    "/api/tenants/{tenantId}/orders/{orderId}")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.PATCH,
                    "/api/tenants/{tenantId}/orders/{orderId}")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

In WebFlux, do not retrieve identity by expecting Servlet's `ThreadLocal`-based `SecurityContextHolder` to persist across a reactive stream. Use `ReactiveSecurityContextHolder` or pass the verified principal into the service method.

Reactive service example using `ReactiveOrderRepository` with `Mono<OrderEntity> findByIdAndTenantId(UUID id, String tenantId)`:

```java
@Service
class ReactiveOrderService {
    private final ReactiveOrderRepository repository;

    ReactiveOrderService(ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderView> read(String tenantId, UUID orderId) {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .filter(auth -> auth instanceof JwtAuthenticationToken)
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Missing JWT authentication")))
            .flatMap(auth -> {
                Jwt jwt = ((JwtAuthenticationToken) auth).getToken();
                if (!tenantId.equals(jwt.getClaimAsString("tenant_id"))
                        || jwt.getSubject() == null) {
                    return Mono.error(
                        new AccessDeniedException("Tenant mismatch"));
                }
                return repository.findByIdAndTenantId(orderId, tenantId)
                    .switchIfEmpty(Mono.error(
                        new ResponseStatusException(HttpStatus.NOT_FOUND)))
                    .flatMap(order -> {
                        boolean owner =
                            jwt.getSubject().equals(order.getOwnerSubject());
                        boolean tenantAdmin = auth.getAuthorities().stream()
                            .anyMatch(a -> "ROLE_TENANT_ADMIN"
                                .equals(a.getAuthority()));
                        if (!owner && !tenantAdmin) {
                            return Mono.error(
                                new AccessDeniedException("Not permitted"));
                        }
                        return Mono.just(
                            new OrderView(order.getId(), order.getTitle()));
                    });
            });
    }
}
```

The code above checks tenant and ownership inside the reactive pipeline, while `SecurityWebFilterChain` checks the read scope before entering the handler. If the service can be invoked from outside HTTP, move the scope condition into the policy/service as well to protect all entry points. Using a blocking synchronous repository in WebFlux can cause performance problems; choose an appropriate Reactive driver/repository or isolate blocking I/O properly.

WebFlux tests simulate JWTs using `mockJwt()` in `SecurityMockServerConfigurers`:

```java
@Test
void reactiveOwnerCanRead() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt.subject("alice")
                .claim("tenant_id", "tenant-a"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")))
          .get().uri("/api/tenants/tenant-a/orders/{id}", A1)
          .exchange()
          .expectStatus().isOk();
}

@Test
void reactiveOtherTenantCannotRead() {
    client.mutateWith(mockJwt()
            .jwt(jwt -> jwt.subject("charlie")
                .claim("tenant_id", "tenant-b"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")))
          .get().uri("/api/tenants/tenant-a/orders/{id}", A1)
          .exchange()
          .expectStatus().isForbidden();
}
```

This snippet assumes `WebTestClient client` is bound to the Reactive application and the test repository returns record A1; without that record/fixture, the permitted case may return `404`. Use `@WebFluxTest` importing the service and security configuration, or a full integration context accordingly. `mockJwt()` does not verify real token signatures; when testing the authentication pipeline, test with a real Bearer token and Reactive JWT decoder.

## 11. 403 or 404 for Out-of-Scope Resources?

Two common strategies:

| Strategy | Meaning | Benefits and requirements |
| --- | --- | --- |
| **403 Forbidden** | Object was rejected by policy | Clearly reflects authorization decisions, though care is needed not to leak object existence through response differences |
| **404 Not Found** | Reveals nothing about out-of-scope resources to the caller | Helps hinder ID enumeration; must be applied consistently between nonexistent records and unauthorized records |

The `OrderPolicy` example in section 7 returns `false` if the repository finds no record in the tenant, so `@PreAuthorize` typically returns **403** even for objects that do not exist in the tenant. If your API chooses `404` for unauthorized resources, design a uniform query/exception-handling flow while keeping the rule **never to read or return data outside the tenant**.

Never rely solely on `404` as a security control: even when hiding the status code, differences in response timing, response body, or side effects can still leak information. More importantly, ensure permissions are verified and data is only queried within the valid scope.

## 12. Listings, Search, Aggregations, and Other Access Paths

Checking authorization on `GET /orders/{id}` is not enough if the API also exposes:

- `GET /orders` or filtered search: queries must restrict by tenant and the caller's allowed scope.
- CSV/PDF exports, summary reports: must enforce the same tenant/ownership rules before generating files or aggregating data.
- Attachment downloads, image fetches, update history: related URLs must also bind to the tenant and parent resource.
- Batch APIs or bulk updates: check **every requested object**, or use queries with tenant/owner predicates guaranteeing updates cannot cross boundaries.
- WebSockets, background jobs, or message consumers: without an HTTP request, you cannot rely solely on a request `SecurityContext`; propagate and validate the principal/tenant in the business context.

Example listing query for a regular user:

```java
List<OrderEntity> findAllByTenantIdAndOwnerSubject(
    String tenantId, String ownerSubject);
```

For a tenant admin, `findAllByTenantId(tenantId)` can be used **after** verifying the principal's role within the requested tenant. Avoid calling `findAll()` and filtering in Java after loading every tenant's data: it risks leaks in logs, caches, and pagination while wasting resources.

If using an ORM with tenant filters, database row-level security, or tenant partitioning, those layers are useful as **defense in depth**; they do not replace verifying the tenant source and object-level permissions.

## 13. Testing Mistakes That Create the Illusion Ownership Is Protected

| Mistake | Why it is dangerous | Test/fix |
| --- | --- | --- |
| Using only `@WithMockUser(roles = "USER")` with a policy expecting a JWT tenant claim | Fixture lacks `tenant_id`; every negative `403` test may pass for the wrong reason | Use `jwt()`/`mockJwt()` or the matching domain principal type |
| Testing only same tenant, same owner | Misses IDOR or cross-tenant leaks | Add **same tenant, different owner** and **different tenant, same scope** |
| Asserting only status `403` | CSRF, missing scope, or routing might be the real cause | Supply valid scope/CSRF before testing owner/tenant |
| Mocking the entire service that holds `@PreAuthorize` | Method security on the real bean does not run | Test the real service through the Spring proxy |
| Using `findById(id)` on multi-tenant data | Easy to forget tenant enforcement as code evolves | Test real `findByIdAndTenantId` queries and mutations |
| Using a global `ADMIN` role for tenant administration | Tenant B admin can view tenant A data | Always bind the role to verified membership/tenant |
| Trusting client-sent `X-Tenant-Id` or `tenantId` | Trivial to spoof tenant scope | Match against verified claim or server-side membership |
| Only mocking JWTs without decoder tests | Fails to catch invalid signature/issuer/expired tokens | Add integration tests sending Bearer tokens through the decoder |
| Testing blocked requests without checking data | Side effects may still occur before an error is returned | Verify DB, events, or state after negative cases |

### Distinguishing 401, 403, 404, and CSRF

- `401 Unauthorized`: typically when a Bearer token is missing or invalid; depends on the authentication entry point configuration.
- `403 Forbidden`: principal is authenticated but lacks the scope/role, or was rejected by business policy; can also come from CSRF in CSRF-enabled configurations.
- `404 Not Found`: resource does not exist in the query scope, or the API intentionally conceals unauthorized resources.
- `302 Found`: form-login applications may redirect anonymous users to the login page instead of `401`.

In the cookie-free Bearer-token API example, CSRF is disabled. When adapting the example to cookies/sessions, add MockMvc `csrf()` or WebFlux Test `csrf()` for write operations and test CSRF separately. Whenever a negative case receives `403`, identify which filter or service denied it before treating the test as proof of ownership enforcement.

## 14. Practice: Break and Then Fix a Tenant Boundary

A document system exposes these endpoints:

```text
GET    /api/tenants/{tenantId}/documents/{documentId}
PATCH  /api/tenants/{tenantId}/documents/{documentId}
GET    /api/tenants/{tenantId}/documents
```

Policy:

- Readers need `SCOPE_documents.read`; editors need `SCOPE_documents.write`.
- Regular members may read/edit only documents they own within a valid tenant.
- `ROLE_TENANT_ADMIN` may view/edit documents belonging to members within **their own tenant**, when also holding the corresponding scope.
- Users from another tenant may not view documents, even if they know the ID or hold an admin role in the other tenant.

Complete these steps:

1. Create fixture data for at least two tenants; within tenant A, have at least two users owning two different documents.
2. Write matchers for HTTP methods and scopes, ending with `denyAll()`.
3. Write a service-layer policy verifying the tenant from a trusted principal, ownership, or tenant-admin role; ensure the repository always filters data by tenant.
4. Write MockMvc/WebTestClient tests: owner can read, another user in the same tenant is denied, same-tenant admin can read, other-tenant admin is denied, missing scope is denied, anonymous must authenticate.
5. For `PATCH`, verify that the document **remains unchanged** after wrong-owner/wrong-tenant or missing-scope requests. For the `GET` listing, verify no documents from other tenants or other users are returned.
6. Add database tests for tenant queries and real Bearer-token integration tests when the application needs to prove trusted decoding/claims.

**Completion criteria:** every row of the matrix has a positive or negative test verifying the exact boundary; HTTP scopes never substitute for owner/tenant checks; service and data layers both enforce tenant constraints; an account knowing an ID still cannot read/modify records outside its rights; and forbidden requests cause no data changes.
