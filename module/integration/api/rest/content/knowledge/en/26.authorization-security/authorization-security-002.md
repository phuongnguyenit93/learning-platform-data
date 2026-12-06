# Per-Object Authorization Checks to Prevent BOLA and IDOR

## 1. An HTTP-Valid API Can Still Leak Data

Alice is logged in and has the `orders:read` scope. Order `o-101` belongs to Alice, `o-202` belongs to Bob. Alice sends:

```http
GET /api/orders/o-202 HTTP/1.1
Authorization: Bearer <alice-token>
Accept: application/json
```

If the server only checks the token/scope and then calls `repository.findById("o-202")`, Alice receives Bob's order even though the API returns valid JSON and HTTP 200. That is **Broken Object Level Authorization (BOLA)**, often manifested as **Insecure Direct Object Reference (IDOR)**: changing an ID to access an unauthorized object.

This lesson belongs to the **Authorization and Security** chapter, module **INTEGRATION_API_REST** (resources/URIs, HTTP methods/status codes, API contracts, pagination, caching, idempotency, OpenAPI, security, and Java/Spring tests). Goal: build actor–action–object–tenant policies, scoped queries/updates, 401/403/404 handling, prevent leaks in lists/batches/files/async jobs, and test cross-user/tenant access.

**UUIDs, a valid JWT, HTTPS, or hidden UI buttons do not replace server-side authorization.**

## 2. BOLA, IDOR, and Related Vulnerabilities

| Scenario | Vulnerability type |
|---|---|
| Alice changes `/orders/o-101` to `/orders/o-202` to read Bob's order | **BOLA/IDOR**: missing object-level authorization check |
| A buyer calls `POST /admin/recalculate` | **Broken Function Level Authorization** |
| JSON containing `{"ownerId":"bob","isAdmin":true}` gets bound to an entity | **Property-level authorization/mass assignment** |
| Client changes `X-Tenant-ID` to query another organization | **BOLA/tenant isolation** |

BOLA emphasizes **an incorrect authorization decision at the object boundary**; IDOR emphasizes how the object reference is manipulated. IDs can also appear in query parameters, bodies, cursors, or event streams, not only paths. **Hard-to-guess IDs do not mean anyone knowing the ID is allowed to view it.**

## 3. Authentication, Scope, and Object Authorization Are Three Steps

1. **Authentication:** the token/session is genuinely valid, with matching issuer/audience/expiry; identifies who the caller is.
2. **Function authorization:** possesses the `orders:read` or `orders:write` scope/role.
3. **Object authorization:** the resource belongs to the tenant/owner, ACL, or granted share relationship; can the operation execute in the current state?

Alice having read scope **does not imply** reading every order. An illustrative policy:

```text
allow = authenticated(subject)
    AND hasPermission(subject, action)
    AND object.tenantId IN authorizedTenants(subject)
    AND (object.owner == subject
         OR hasValidShareGrant(subject, object)
         OR tenantScopedSupportRole(subject, object.tenantId))
```

A real policy can use RBAC/ABAC/ReBAC/ACL, but must always rely on **trusted identity and relationship data**. Never infer permissions solely from URLs, broad token scopes, or controller names.

## 4. Trust Boundaries of Tenant and Subject

`orderId` is the **requested object**, not proof of permission. `tenantId`, `owner`, or `role` in the URL/body/headers can all be altered by the client.

With OAuth2 Resource Server/JWT, use `sub` and issuer-verified claims, verify `iss`/`aud`/expiry/signature, and map `scope` to authorities. `tenant_id` is only trustworthy if the token comes from a trusted source and policy confirms the subject is allowed to use that tenant.

```http
GET /api/tenants/tenant-b/orders/o-202 HTTP/1.1
Authorization: Bearer <alice-token>
X-Tenant-ID: tenant-b
```

If the system lets users **select an active tenant** via path/header, it must **verify membership/authorization for the selected tenant**; never trust a request header merely because the client is logged in. For tokens scoped to multiple tenants, enforce specific tenant policies per operation.

## 5. Policy Matrix Before Implementation

| Operation | Function permission | Object conditions |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Tenant + owner/grant |
| `GET /orders` | `orders:read` | Visible set only |
| `PATCH /orders/{id}` | `orders:write` | Tenant + editor + state |
| `DELETE /orders/{id}` | `orders:delete` | Tenant + cancellation permission |
| `GET /orders/{id}/files/{fileId}` | `orders:read` | File belongs to the order, separate permission if needed |
| `GET /orders/{id}/events` | `orders:read` | Stream belongs to a visible object |
| Export/batch | `orders:export` or equivalent | Every item and result stays within scope |
| Tenant support | Dedicated role | **Only within granted tenant**, audited |

`orders:read` **is not** `read all tenants`. Special support access requires time bounds, tenant limits, granter approval, and auditing. When ownership/ACLs change, clearly define when access revocation takes effect.

## 6. Pushing Authorization Decisions into Data Queries

Anti-pattern:

```java
@GetMapping("/{id}")
OrderView get(@PathVariable UUID id) {
    return repository.findById(id)
        .map(mapper::toView)
        .orElseThrow(NotFoundException::new);
}
```

This only looks up by ID: anyone who can reach the route can read any order. **Do not fix this by checking whether the ID is long enough or a UUID v4.**

The simplest design when only the owner can view:

```sql
SELECT id, tenant_id, owner_subject, status, total_minor
FROM orders
WHERE id = :orderId
  AND tenant_id = :trustedTenant
  AND owner_subject = :trustedSubject;
```

The query **scopes directly in the database**, so unauthorized objects look "non-existent" to the caller. For complex policies, conditions can include membership/ACL/tenant roles via relationships; avoid adding an `OR is_admin = true` clause that accidentally drops the tenant boundary.

**Especially for lists and COUNT:** the same authorization predicate must apply to data `SELECT`, count, `EXISTS`, search, and aggregates. If the list filters rows but `totalElements` counts the entire tenant, metadata still leaks information.

A helpful code-review principle:

> Never load an object by bare ID in a public application flow and hope every caller remembers to invoke authorization. Every read/write path must use a scoped repository or a mandatory, tested authorization guard.

## 7. Spring Security: Protects Entry Points, Not Enough for BOLA

Spring Boot 3.x/Spring Security 6.x resource server example; requires dependencies and JWT decoder configuration checking issuer/audience per deployment:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:delete")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()))
            .build();
    }
}
```

Key imports include `@Configuration`, `@Bean`, `@EnableMethodSecurity`, `SecurityFilterChain`, `HttpSecurity`, `SessionCreationPolicy`, `HttpMethod`, and `Customizer` from their respective Spring packages. **This configuration only illustrates read/patch/delete** and does not list all production routes/roles.

For APIs using **only** bearer tokens without cookies/sessions, configure CSRF appropriately for the threat model. **Do not unconditionally disable CSRF** if browsers send cookies automatically. JWT signature, issuer, audience, timestamps, key rotation, and authority mapping must all be configured and tested in practice; a valid-looking `SecurityFilterChain` **does not prove** tokens are properly validated.

`hasAuthority("SCOPE_orders:read")` only checks **function permission**. It **does not check** whether `orderId` belongs to the caller. Therefore, objects must be protected in services/repositories.

## 8. Spring/JPA Pattern: Scope Tenant + Owner in the Repository

Minimal definitions for the example (getters/constructors/DB mappings omitted):

```java
@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private UUID id;
    @Column(nullable = false)
    private String tenantId;
    @Column(nullable = false)
    private String ownerSubject;
    @Column(nullable = false)
    private String status;
    // getters, lifecycle, and other fields...
}

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantIdAndOwnerSubject(
        UUID id, String tenantId, String ownerSubject);

    Slice<OrderEntity> findByTenantIdAndOwnerSubject(
        String tenantId, String ownerSubject, Pageable page);

    Optional<OrderEntity> findByIdAndTenantId(
        UUID id, String tenantId); // use only after tenant-wide policy
}
```

Requires Spring Data JPA (`JpaRepository`, `Slice`, `Pageable`), Jakarta Persistence (`@Entity`, `@Table`, `@Id`, `@Column`), and Java (`UUID`, `Optional`) imports. In production, `@Entity` needs a no-arg constructor/appropriate JPA visibility and complete entity mapping.

`findByIdAndTenantIdAndOwnerSubject` builds the **object and caller** predicate simultaneously. However:

- Use `findByIdAndTenantId` for reading **all orders in a tenant** only after an explicit policy grants it.
- When data is shared by group, replace the owner condition with a verified ACL/relation query.
- Add indexes matching access paths (e.g., tenant, owner, ID), preserving security predicates during SQL optimization.
- Never expose this repository directly to controllers or let endpoints pick a "less strict" method.

## 9. Service and Controller: Per-Request Authorization

Code example combining Spring Security JWT, JPA, and Spring MVC; in practice classes reside in separate files with full imports/dependencies:

```java
record OrderView(UUID id, String status) {}

@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderView findVisible(UUID orderId, Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        String subject = jwt.getSubject();

        if (tenant == null || tenant.isBlank()
                || subject == null || subject.isBlank()) {
            throw new AccessDeniedException("Missing identity claims");
        }

        OrderEntity entity = repository
            .findByIdAndTenantIdAndOwnerSubject(orderId, tenant, subject)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));

        return new OrderView(entity.getId(), entity.getStatus());
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) { this.orders = orders; }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {
        return ResponseEntity.ok(orders.findVisible(id, jwt));
    }
}
```

Key imports beyond the previous section: `@Service`, `@Transactional`, `@PreAuthorize`, `Jwt`, `AccessDeniedException`, `ResponseStatusException`, `HttpStatus`, `@RestController`, `@GetMapping`, `@PathVariable`, `@AuthenticationPrincipal`, and `ResponseEntity`.

**Why separate controller and service?** The controller handles HTTP requests/paths; the service enforces policies before returning DTOs. The same service must be invoked by other entry points (schedulers, message handlers, GraphQL, admin APIs) with **appropriate context/authorization**. Never bypass the service by calling the repository directly from a new endpoint.

`@PreAuthorize` runs only when method security is enabled and calls go through a matching Spring proxy; **internal self-invocation within the same class may skip proxy advice**. `@PreAuthorize` checks scope, while the scoped query checks the object. For complex ACL-based authorization, you can use `@orderAuth.canRead(authentication, orderId)` or `AuthorizationManager`, while still constraining database queries/operations by tenant whenever possible.

## 10. HTTP 401, 403, 404, and Hiding Object Existence

| Scenario | Reference contract status |
|---|---|
| Missing or invalid token | **401** from authentication entry point |
| Valid token but missing `orders:read` | **403** |
| Has scope but object does not exist | **404** |
| Has scope but object belongs to another user/tenant | **404** when hiding existence |
| Allowed to know object exists but not perform action | **403** may be appropriate |
| State conflict or bad `If-Match` after permission passes | **409** / **412** |

Return the **same 404 body/code** for non-existent and unauthorized IDs, avoiding messages like `"Order belongs to Bob"`:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Resource not found","status":404,
 "code":"RESOURCE_NOT_FOUND"}
```

`code` is a Problem Details extension. 404 does not eliminate timing/count/cache side channels. **Do not catch all exceptions as 404** because that hides 500s. Security filters may return 401/403 before `@RestControllerAdvice`; integration tests must verify the full chain.

## 11. PATCH/DELETE: Read Permission Is Not Enough to Edit

A user may be able to read a completed order without having permission to change its amount or status. Every **operation** needs its own policy:

```text
canEdit =
    caller has "orders:write"
    AND order.tenantId == trustedTenant
    AND order.owner == trustedSubject
    AND order.status == "DRAFT"
    AND request updates only editable fields
```

Anti-pattern:

```java
OrderEntity order = repo.findById(orderId).orElseThrow();
order.setStatus(request.status()); // missing tenant, owner, state guards
repo.save(order);
```

Better: use a **scoped query inside a transaction** and update only permitted fields. When state or owner can change concurrently, use optimistic locking (`@Version`), row locks, or **conditional updates**:

```java
@Modifying
@Query("""
  update OrderEntity o
     set o.status = 'CANCELLED'
   where o.id = :id
     and o.tenantId = :tenant
     and o.ownerSubject = :subject
     and o.status = 'DRAFT'
""")
int cancelOwnedDraft(@Param("id") UUID id,
                     @Param("tenant") String tenant,
                     @Param("subject") String subject);
```

The illustrative query uses JPQL; requires importing `org.springframework.data.repository.query.Param` and a transactional service on the caller side. When the updated count is 0, it could mean non-existent ID, missing permission, **or** state is no longer DRAFT. Choose a generic 404 error or distinguish 409 after **a safe permission check** without leaking existence.

**JPA bulk updates do not automatically apply `@Version` like entity-managed updates.** If optimistic concurrency is needed, include version in the predicate and increment version explicitly, or use an appropriate entity locking/versioning mechanism. Do not treat `@Transactional` alone as a cure-all for TOCTOU.

## 12. Nested Resources: Check Both Parent and Child

Consider:

```http
GET /api/orders/o-101/attachments/f-202
GET /api/projects/p-01/tasks/t-99
GET /api/tenants/t-a/reports/r-77
```

The server must verify that the **child object belongs to the exact parent object** and the caller is authorized for that relationship. Do not merely check the order is visible and then fetch `f-202` with a bare `findById`.

```sql
SELECT a.*
FROM order_attachments a
JOIN orders o ON o.id = a.order_id
WHERE o.id = :orderId
  AND a.id = :attachmentId
  AND o.tenant_id = :trustedTenant
  AND o.owner_subject = :trustedSubject;
```

A child object can have stricter permissions than its parent—for example, an attachment containing financial receipts restricted to accountants. In that case, policy must evaluate **parent visibility, attachment scope, and download permissions together**.

Do not trust a URL containing parent/tenant IDs as proof of relationship; attackers can swap either ID. `Location` or HATEOAS links returned by an API do not replace authorization at the target endpoint.


## 13. Lists, Search, Counts, and Pagination Must Also Be Scoped

`GET /orders` can expose hundreds of objects if the query filters only by status and forgets the caller. For example:

```java
@Transactional(readOnly = true)
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public Slice<OrderView> listVisible(Jwt jwt, Pageable pageable) {
    String tenant = requireTrustedTenant(jwt);
    String subject = requireSubject(jwt);
    return repository.findByTenantIdAndOwnerSubject(
            tenant, subject, pageable)
        .map(e -> new OrderView(e.getId(), e.getStatus()));
}
```

`requireTrustedTenant/requireSubject` are claim-checking helpers; never take identity from query parameters. Add filters/sorts inside the **scoped database query**, never load everything and filter in Java.

Apply the same predicate to **search, total count, exists, aggregates, exports, reports, pagination, and caches**. If `totalElements` counts unauthorized orders, metadata still leaks. `Slice` avoids COUNT when total is unnecessary, but **does not enforce permissions automatically**. Cache keys/invalidation must distinguish tenant/subject.

## 14. Batches and Multiple IDs in One Body

```http
POST /api/orders/batch-read HTTP/1.1
Content-Type: application/json

{"ids":["o-101","o-202","o-303"]}
```

Suppose only `o-101` belongs to Alice. **Do not check only the first ID and call `findAllById(ids)`**; every item requires an object-level decision.

Choose an **all-or-nothing** contract (reject the batch if any item is unauthorized) or **partial results** (return only visible items). If returning per-ID status, avoid disclosing whether hidden IDs exist. Limit ID count/response size, tenant scope, and concurrency. For bulk writes, define atomicity/partial commit, idempotency, auditing, and transaction policy. A single permission check before the transaction does not solve races with concurrent ACL changes.

## 15. POST/PUT and Protecting Privileged Fields

Creation endpoints also involve object-level authorization. A client might send:

```json
{
  "customerId":"c-42",
  "tenantId":"tenant-b",
  "ownerSubject":"bob",
  "status":"APPROVED",
  "items":[{"sku":"SKU-1","quantity":2}]
}
```

If the server binds JSON directly to an entity and calls `save`, the caller can create a resource in another tenant or self-assign privileged status. **Never let clients control internal owner/tenant/role/status** simply because the property exists in the database.

Design a whitelisted DTO:

```java
record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> items
) {}

record OrderLineRequest(
    @NotBlank String sku,
    @Positive int quantity
) {}
```

In the service: take tenant and subject **from the verified security context**, verify the caller is allowed to create an order for `customerId`, and only then set owner/tenant and initialize the domain-determined state. `@Valid` only validates data format; it **does not verify the caller has permission** for `customerId`.

For PUT/PATCH, use a separate DTO containing only editable fields; verify owner/scope and state transitions; avoid generic reflection mappers updating every property from JSON. This reduces **property-level authorization** risks while remaining consistent with object-level checks.

## 16. Async Jobs, Exports, SSE, and Signed Downloads

`POST /report-jobs` may accept multiple order IDs, after which a worker runs for minutes. **Protect both submission and result-reading paths**:

- Check permissions on every order at submission; never trust job payloads to assert permissions.
- `GET /report-jobs/{id}` and `/download` check job owner/tenant and policy on the resulting data.
- SSE `/events` authorizes subscriptions and defines TTL/reauthorization when permissions are revoked.
- Signed object-storage links are **capabilities**: generate after authorization, scoped to the exact file, with a short TTL.
- If a job continues after a user loses access, publish an explicit **authorization snapshot vs. recheck** rule; do not infer it from HTTP connection lifetime.

A random job ID or hard-to-guess signed URL **does not replace** access control at the point of issuance or consumption.

## 17. TOCTOU: Check Then Write May Be Too Late

```java
if (aclService.canWrite(user, orderId)) {
    repository.update(orderId, request); // ACL/owner/state may have changed
}
```

Between check and update, ownership transfers, grant revocations, or state changes can occur. Mitigate the risk with:

- **Conditional updates** with `WHERE` tenant/owner/state and affected-row checks.
- Transactions + locks/versions when multiple tables/ACLs must stay synchronized.
- `@Version`/`If-Match` prevents lost updates, **does not replace authorization**.
- If permissions live in another service, define consistency/revocation SLAs; do not assume a prior HTTP check guarantees commit safety.
- Never cache `allow` indefinitely; use appropriate scopes and TTL/invalidation.

The goal is for permissions to still hold **at the moment side effects execute** when required by policy.

## 18. Cache, Metadata, and Anti-Enumeration

Use the same 404 for non-existent/unauthorized IDs while avoiding leaks through side channels:

- Error codes/bodies must not name other owners; internal logs must be protected.
- `Cache-Control: private/no-store` per sensitivity level, ensuring CDNs never share responses across tenants.
- `ETag`/`If-None-Match`: **check permissions before returning 304**.
- `HEAD`, links, counts, pagination metadata, and exports must not disclose hidden objects.
- Rate limits/audits help curb ID guessing but **do not replace** object authorization.

Keep policy consistent across GET/HEAD, conditional requests, and alternative representations.

## 19. Unit Tests for Policy: Permission Decisions Must Be Clear

Extract policies into a test table covering both allow and deny cases:

| Caller | Object | Operation | Expected |
|---|---|---|---|
| Alice with `orders:read` | Alice's order, tenant A | GET | Allow |
| Alice with `orders:read` | Bob's order, tenant A | GET | Deny |
| Alice with `orders:read` | Alice's order, tenant B | GET | Deny |
| Alice missing `orders:write` | Alice's order, tenant A | PATCH | Deny |
| Alice with `orders:write` | Alice's order, `DRAFT` | PATCH | Allow if fields valid |
| Alice with `orders:write` | Alice's order, `PAID` | PATCH | Deny or domain conflict |
| Tenant support with `read:any` | Bob's order in same tenant | GET | Allow per policy/audit |
| Tenant support with `read:any` | Other tenant's order | GET | Deny |
| Token missing required tenant claim | Any | GET | Deny |

Unit tests can invoke a pure `OrderAuthorizationPolicy` with mocked principal, tenant, ACL, and state. If policy uses the DB, verify queries include tenant/owner and test ACL revocation. **Do not write tests only for the happy-path owner:** the most critical test is **same token, swapped object ID** proving no cross-user data access.

Avoid creating admin `Authentication` objects in every fixture: that accidentally makes tests "pass" despite missing ownership checks.

## 20. MockMvc: Testing BOLA Over HTTP with Spring Security

Example HTTP integration test with Spring Boot/Spring Security test (Spring 6.x). Assumes fixtures contain `aliceOrderId`, `bobOrderId` in tenant A and `tenantBOrderId` in tenant B:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void aliceCannotReadBobsOrder() throws Exception {
    mockMvc.perform(get("/api/orders/{id}", bobOrderId)
            .with(jwt()
                .jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.id").doesNotExist());
}

@Test
void aliceCanReadOwnOrder() throws Exception {
    mockMvc.perform(get("/api/orders/{id}", aliceOrderId)
            .with(jwt()
                .jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(aliceOrderId.toString()));
}
```

These methods are **test fragments**, not a standalone class: they require `@SpringBootTest`, `@AutoConfigureMockMvc`, or a security-enabled test slice, an injected `MockMvc`, and data fixtures with proper tenant/owner. `jwt()` in `spring-security-test` **mocks security authentication** and does not actually verify JWT signatures. Add integration tests with real tokens/decoders to verify issuer, audience, scope mapping, expiry, and actual CSRF/cookie policies.

Include at least these additional tests: missing token (401), missing scope (403), tenant B (404), PATCH changing owner/tenant (400/403 per contract), child attachment under wrong parent (404), list containing only Alice's orders, count not leaking Bob's orders, batch including Bob's order, concurrent cancel/update, and cache/CDN not reusing another tenant's body.

## 21. Code Review Anti-Patterns to Block

| Anti-pattern | Fix with |
|---|---|
| Checking only JWT or `isAuthenticated()` | Scope **and** object policy |
| Admin role unrestricted by tenant | Tenant-scoped support role + audit |
| Controller calling `findById(id)` | Scoped query/mandatory guard |
| Trusting `X-Tenant-ID` or `ownerId` in body | Trusted identity + membership |
| Hard-to-guess UUIDs or hidden UI buttons | Server-side authorization |
| Checking parent only, skipping child | Relation/ACL query validating both |
| Filtering list but not count/export | Shared authorization predicate |
| Checking ACL then updating by bare ID | Conditional update/transaction |
| Catching all exceptions into 404 | Distinguish 4xx from 500 |
| Caching by ID ignoring tenant/user | Scoped caches and revocation |
| Auth on async job submit, public download | Recheck job/result/download |
| Testing only owner happy path | Cross-user/tenant negative tests |

## 22. Auditing and Responding to BOLA Signals

Log denied decisions in a controlled manner: subject pseudonym, tenant, operation, resource type, decision, reason code, correlation ID, timestamp; **do not log raw tokens/PII**. Track spikes in 401/403/404, sequential ID probing, cross-tenant attempts, and sudden surges in batches/downloads. Metrics should avoid high-cardinality labels using full IDs.

When detected, throttle abuse, trace all entry points sharing the repository, check CDN/cache/export/log leaks, and add **negative regression tests**. You can return 404 to the caller while recording reason `NOT_VISIBLE` in security audits.

## 23. Practice Lab: Closing BOLA in the Orders System

### Initial Code

```java
@GetMapping("/api/orders/{id}")
public OrderEntity get(@PathVariable UUID id) {
    return repository.findById(id).orElseThrow();
}

@PatchMapping("/api/orders/{id}")
public OrderEntity patch(@PathVariable UUID id,
                         @RequestBody OrderEntity update) {
    OrderEntity order = repository.findById(id).orElseThrow();
    order.setStatus(update.getStatus());
    return repository.save(order);
}
```

**Context:** Alice and Bob share tenant A, but each may only read/edit their own orders; Carol belongs to tenant B. A support account has permission to view all orders **within its granted tenant**, and must not see other tenants.

**Lab requirements:**

1. Write a BOLA/IDOR threat model for GET, PATCH, list, attachment, and export; list resource identifiers manipulable in path/query/body.
2. Design a policy matrix for owner, tenant support, read-only, and write permissions; choose 401/403/404 so existence does not leak.
3. Replace `findById` with JPA scoped queries; extract `sub`/tenant from the trusted principal, never from JSON or self-declared `X-Tenant-ID`.
4. Write appropriate Spring Security filter rules and `@PreAuthorize`; demonstrate that roles/scopes do not enforce ownership automatically.
5. Fix PATCH: use a whitelisted DTO, enforce owner/tenant/state constraints, handle concurrency with `@Version` or conditional updates.
6. Protect `GET /orders/{id}/attachments/{fileId}` via a JOIN enforcing the parent–child relationship.
7. Fix list/count/search/export to share the authorization predicate; limit batch sizes and concurrent open streams/jobs.
8. Write MockMvc tests for Alice→Bob, Alice→Carol, support→tenant B, missing token/scope, hard-to-guess UUID, child file under wrong parent, and count leaks.
9. Test two concurrent PATCH requests while ownership changes; define expected outcomes.
10. Review caches, signed download links, logs/metrics, and behavior when permissions are revoked.

### Acceptance Criteria

With fixtures in tenant A, `GET /orders/{bobId}` using Alice's token with `orders:read` must **not return any of Bob's fields**; if the policy hides existence, return 404 identical to a missing ID. PATCH must not modify Bob's data; count/list/export must contain only Alice's scope. With a support token, only the granted tenant appears. Tests should run through the **Spring Security filter chain and a real DB** at the integration stage, not merely mocking policy objects.

## 24. Release Checklist

- [ ] Actor–action–object–tenant–state policy exists for every operation.
- [ ] JWT has valid issuer/audience/expiry; scope/role/membership are tested.
- [ ] Tenant/subject come from trusted identity; active tenant has guards.
- [ ] GET and nested resources use scoped queries/ACLs.
- [ ] PATCH/DELETE check permissions before writing, preventing TOCTOU/unsafe fields.
- [ ] List/count/search/batch/export/caches share the visible data scope.
- [ ] 401/403/404/409/412 errors do not disclose hidden objects.
- [ ] Async/SSE/downloads, signed URLs, and revocation policies are verified.
- [ ] MockMvc + DB/security integration tests cover cross-user/tenant, tokens, and concurrency.
- [ ] Audits/logs/rate limits neither leak PII nor mask authorization errors.

## 25. Conclusion

**BOLA/IDOR occurs when an API permits operations on an object based solely on an ID or general functional permissions**, missing the decision "is this caller authorized for this specific resource?". JWTs, HTTPS, UUIDs, scope-based `@PreAuthorize`, and accurate HTTP status codes are necessary, **but do not replace authorization at the object boundary**.

A solid design combines an **authenticated principal**, tenant/owner/ACL policies, **scoped queries and updates**, DTOs that disallow modifying privileged fields, non-leaking 401/403/404 responses, and cross-user/tenant testing across every endpoint—including lists, files, batches, caches, and async jobs. When authorization is a mandatory condition on every read/write path, the REST API honors both the HTTP contract and per-object data protection.

