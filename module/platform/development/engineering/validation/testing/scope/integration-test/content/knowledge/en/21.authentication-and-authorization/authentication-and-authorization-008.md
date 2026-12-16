# Authorization by Resource, Tenant, and User Data

## 1. Why Is Successful Login Insufficient to Protect an API?

Suppose a SaaS application uses Spring Boot, PostgreSQL, and JWTs. User Alice belongs to Tenant A and is allowed to view her own orders. User Bob belongs to Tenant B and is also validly logged in. If Bob swaps the IDs in the path:

~~~http
GET /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/11111111-1111-4111-8111-111111111111
Authorization: Bearer <Bob's-token>
~~~

and the application returns Alice's order details, the bug is not JWT authentication: Bob **is authenticated**, yet is not allowed to access **that specific resource**.

This is a form of **Broken Object Level Authorization (BOLA)**, often discussed alongside **IDOR — Insecure Direct Object Reference**. An endpoint checking `isAuthenticated()` or `hasRole("USER")` can still leak data if it never checks which tenant owns the order, who the owner is, and what current permissions the caller holds on that exact order.

In the **Authentication and Authorization** chapter, this lesson focuses on **"Authorization by Resource, Tenant, and User Data."** It is part of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: learning to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies—practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

### Learning Objectives

After this lesson, you can:

1. Distinguish authentication, coarse-grained authorization, object-level authorization, and field-level permissions.
2. Define tenants, memberships, resource ownership, roles, scopes, and permission lifecycle states.
3. Design **default-deny**, fail-closed permissions with necessary and sufficient conditions per operation.
4. Build integration tests on real PostgreSQL to prevent cross-tenant access, cross-owner access, batch ID leaks, filter/search/count/export leaks, and unauthorized ownership transfers.
5. Understand the boundaries of Spring Security filter chains, `@PreAuthorize`, service domain policies, and repository queries.
6. Distinguish tests using `jwt()`/`@WithMockUser` from tests verifying real JWT signatures and claims.
7. Verify unauthorized writes trigger zero database, cache, or event side effects.
8. Create multi-tenant, multi-role fixtures with distinct IDs, avoiding false-passing tests where one user always has full permissions.
9. Add targeted tests for RLS, background jobs, cache keys, concurrency, and CI by risk.
10. Document clear evidence so you never claim "security was tested" from bare HTTP 401/403 checks alone.

## 2. Four Layers to Test Independently

| Layer | Question to answer | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? Are token signature, issuer, audience, and expiry valid? | JWT has `sub=user-B` |
| **Operation-level authorization** | May this principal invoke this kind of operation? | Scope `orders:read` allows calling GET |
| **Tenant/resource-level authorization** | Does that order belong to an allowed tenant, owner, and relationship? | User B cannot GET a Tenant A order |
| **Data/field-level authorization** | Which exact fields or records may the caller view or edit? | `MEMBER` sees only own order email; `ADMIN` may see more per policy |

A valid token answers only the first layer (and partially role/scope when trusted). It **never** proves the request body, resource ID, or tenant path is authorized.

### 2.1. One dangerous line of code

~~~java
@GetMapping("/orders/{id}")
public OrderEntity get(@PathVariable UUID id) {
    return repository.findById(id).orElseThrow();
}
~~~

Even when the controller requires an authenticated principal, `findById(id)` expresses neither tenant nor owner. Returning the entity directly also risks exposing internal fields, lazy associations, and user details outside the API contract.

### 2.2. A single role check is not enough either

~~~java
@PreAuthorize("hasRole('USER')")
public OrderView getOrder(UUID orderId) { ... }
~~~

`ROLE_USER` proves only a **general role**, not permission to view a **specific `orderId`**. Even `ROLE_ADMIN` does not necessarily grant access across all tenants: a **tenant admin** holds privileges within one tenant, not global superuser power.

### 2.3. Security tests must protect both queries and side effects

A test asserting only:

~~~java
mvc.perform(get("/api/orders/{id}", foreignOrderId)
    .with(jwt()))
    .andExpect(status().isForbidden());
~~~

may be inadequate. Why?

- The real endpoint might return `404` to avoid disclosing resource existence.
- `jwt()` might lack scope, causing the security filter to return `403` **before reaching the service**—so the test never exercised cross-tenant policy.
- If the test did not seed a real foreign order, `404` might just mean absent row.
- A write API might return an error after SQL or events already ran before authorization.
- JSON bodies or headers might leak fields/IDs despite an error status.

**The right way:** give the caller enough outer-layer permission to reach the object policy, seed a real resource belonging to another tenant/owner, and inspect both the response and database state.

## 3. Running Permission Model: Multi-Tenant Ordering SaaS

Suppose the application models:

- **User:** stable identity (UUID), mapped from verified tokens.
- **Tenant:** data space and organization owning a set of orders.
- **Membership:** user–tenant relationship carrying `role` and `active`; the same user can belong to multiple tenants with different roles.
- **Order:** carries `id`, `tenant_id`, `owner_user_id`, `status`, `buyer_email`, `customer_note`, and `version`.
- **Actor:** current principal; may be a user or a service account under its own policy.
- **Operation:** get one, list, create, patch, delete, export, grant access.

~~~mermaid
flowchart TD
    U[User / principal] --> M[Tenant membership]
    M --> T[Tenant]
    T --> O[Order]
    O --> OW[Owner user ID]
    O --> D[User data: email/note]
    O --> V[Status + version]
    P[Policy] --> M
    P --> O
    P --> D
    P --> OP[Requested operation]
~~~

### 3.1. Illustrative policy set

| Operation | Tenant `MEMBER` | Tenant `ADMIN` | Outside tenant |
| --- | --- | --- | --- |
| GET one order | Own orders only | Any order in tenant | No |
| GET list | Own orders only | All orders in tenant | No |
| CREATE order | Yes, caller is owner | Yes, owner per business rule | No |
| PATCH `DRAFT` order | Own orders only | Any order in tenant | No |
| DELETE order | No | Yes per status policy | No |
| Export orders | Only data visible to self, if feature enabled | Scoped by tenant | No |
| Grant tenant membership | No | Permitted roles only | No |

This is a **learning-example policy**, not a universal rule. Real systems may let auditors view selected fields, restrict exports to admins, or enforce approval workflows. What cannot remain vague is this: **the policy must be specified concretely so tests have a clear oracle**.

### 3.2. Roles are not global authorities

One person can have:

~~~text
User = U-123
  Membership Tenant A: TENANT_ADMIN, active
  Membership Tenant B: MEMBER, active
  Membership Tenant C: revoked
~~~

Putting `ROLE_TENANT_ADMIN` into a JWT and checking that role on every tenant ID accidentally makes the user an admin in B and C. Roles must bind to the exact tenant; for revocable rights, check **current membership** from a trusted source or use controlled revocation/caching.

### 3.3. Owner ID is relational data, not sufficient proof of permission

`order.owner_user_id == jwt.subject` can be a necessary condition when a member views an order. Yet it still omits active tenant membership, account state, and operation scope. An owner whose tenant membership was revoked must not automatically keep viewing everything.

## 4. Authentication vs. Authorization; How Far Should Token Claims Be Trusted?

A valid JWT typically carries `sub`, `iss`, `aud`, `exp`, `scope`/`scp`, or tenant-related claims. **Never treat arbitrary client-supplied payloads as identity.** If a service reads `X-User-ID` directly from an HTTP header and trusts it, an attacker can impersonate any owner.

With OAuth2 Resource Server, verify signatures, issuer, audience, expiration/not-before, and token-type/clock-skew rules. These belong to the **authentication boundary**; resource authorization afterward must consult real data.

### 4.1. Scopes and roles differ from membership

- **Scope `orders:read`:** token is permitted to invoke the order-reading API category.
- **Role `TENANT_ADMIN` in Tenant A:** principal holds admin rights specifically within Tenant A.
- **Ownership:** order's owner is the principal.
- **Resource state:** order in `DRAFT` state may be edited per policy.
- **Data sensitivity:** email/phone fields are withheld when the caller has only summary read permission.

A caller with `orders:read` who does not belong to Tenant A must still be denied.

### 4.2. Mock JWT tests do not test JWT signatures

Spring Security Test provides:

~~~java
mvc.perform(get("/api/tenants/{tid}/orders/{oid}", tid, oid)
        .with(jwt()
            .jwt(token -> token.subject(userId.toString()))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

`jwt()` sets an authenticated JWT principal on the request. It is ideal for testing **authorization behavior** assuming trusted claims/authorities, yet **never** produces a signed JWT or proves `JwtDecoder` rejects bad tokens.

To test signatures, issuer, audience, `exp`/`nbf`, or JWKS rotation, maintain a separate **authentication integration suite** using test-key-signed tokens, a real `JwtDecoder`, and a local JWKS stub when needed. Never call a production identity provider from CI.

### 4.3. Does `@WithMockUser` fit?

`@WithMockUser` works nicely for MVC/method-security authorization tests based on simple usernames/authorities. However, if production code expects `JwtAuthenticationToken` and `sub`, a non-JWT mock user may fail to match the real principal structure.

Choose principal fixtures matching how code resolves actors, and never run every test as a default superadmin.

## 5. Protection Boundary Map: Beyond the Controller

~~~mermaid
sequenceDiagram
    participant C as Client
    participant SEC as Spring Security
    participant API as Controller
    participant S as Service policy
    participant DB as PostgreSQL
    participant OUT as Outbox / Kafka

    C->>SEC: GET /tenants/T/orders/O + Bearer token
    SEC->>SEC: Verify caller + operation authority
    SEC->>API: Trusted principal
    API->>S: Read order in T
    S->>DB: Check active membership in T
    DB-->>S: Role
    S->>DB: Find O scoped by tenant T
    DB-->>S: Order row or empty
    S->>S: Check owner/admin + field policy
    alt Allowed
       S-->>API: Safe DTO
       API-->>C: 200
    else Denied or hidden
       S-->>API: Not-found/denied
       API-->>C: 404/403
    end
~~~

Each layer holds distinct responsibilities:

1. **Filter chain:** authentication and coarse-grained endpoint/method permissions.
2. **Service/method policy:** tenant, owner, state, operation, and user data rules.
3. **Repository:** tenant-scoped queries—never load the whole table hoping the controller filters it.
4. **Database/RLS if used:** extra row-level guardrail, not a substitute for application semantics.
5. **DTO/serializer:** return only allowed fields; never serialize raw JPA entity graphs.
6. **Background workers:** bypass controllers and HTTP security filters yet must still enforce tenant/resource boundaries.

With multi-tenant data, defense in depth reduces the impact if a developer forgets a guard on a new controller path.

## 6. Illustrative PostgreSQL Schema and Integrity Invariants

A minimal schema for integration tests:

~~~sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE users (
    id UUID PRIMARY KEY,
    login_name VARCHAR(120) NOT NULL UNIQUE,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE tenant_memberships (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    user_id UUID NOT NULL REFERENCES users(id),
    role VARCHAR(30) NOT NULL
        CHECK (role IN ('MEMBER', 'TENANT_ADMIN')),
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    owner_user_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL
        CHECK (status IN ('DRAFT', 'SUBMITTED', 'PAID')),
    buyer_email VARCHAR(254) NOT NULL,
    customer_note TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE INDEX idx_orders_tenant_owner
    ON orders(tenant_id, owner_user_id);

CREATE INDEX idx_orders_tenant_status
    ON orders(tenant_id, status);
~~~

This is a **learning schema**, not a universal production migration. Keeping membership rows with `active=false` when a user leaves preserves foreign-key history. If deleting memberships is required, design ownership reassignment or historical references separately.

### 6.1. Invariants to enforce

- Every order belongs to **exactly one tenant**.
- `tenant_id` on an order must never be taken blindly from the body without verifying path and actor.
- `owner_user_id` must hold an eligible membership at creation time unless an explicit service-level rule says otherwise.
- Roles apply strictly within their tenant; a Tenant A role grants zero rights in Tenant B.
- Tenant A's orders never appear in B's lists, counts, or exports.
- Non-admin members cannot read or modify another member's orders in the same tenant when policy restricts to owners.
- Rejected writes never modify `version`, `updated_at`, outbox, or emit events.
- PII fields are returned strictly per **field-level contract**, never merely because a row was readable.

### 6.2. Do not infer authorization from a foreign key alone

A composite FK on `(tenant_id, owner_user_id)` ensures relational integrity that the owner belongs to the tenant. It **does not** prove the membership is active or that the current caller may read or edit the row. Database constraints protect structural integrity; policy services authorize actions.

## 7. Two Query Patterns: Scoped vs. Unscoped

Anti-pattern:

~~~sql
SELECT id, tenant_id, owner_user_id, buyer_email
FROM orders
WHERE id = :orderId;
~~~

If the controller/service uses the returned row without checking tenant, orders from other tenants can leak.

Safer pattern at the data-access boundary:

~~~sql
SELECT id, tenant_id, owner_user_id, status,
       buyer_email, customer_note, version
FROM orders
WHERE id = :orderId
  AND tenant_id = :tenantId;
~~~

**Yet this is still incomplete:** a member in the same tenant could still guess another member's order ID. You also need owner/admin constraints.

### 7.1. Query for `MEMBER`

~~~sql
SELECT id, status, buyer_email
FROM orders
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorUserId
ORDER BY id
LIMIT :pageSize;
~~~

### 7.2. Query for `TENANT_ADMIN`

~~~sql
SELECT id, status, buyer_email
FROM orders
WHERE tenant_id = :tenantId
ORDER BY id
LIMIT :pageSize;
~~~

Run either query only after verifying **active membership in the tenant and operation scope**. Never trust a client-sent `role=TENANT_ADMIN` query parameter.

### 7.3. Filter in the database rather than in Java

Anti-pattern:

~~~java
return repository.findAll().stream()
        .filter(o -> o.getTenantId().equals(tenantId))
        .filter(o -> admin || o.getOwnerUserId().equals(actorId))
        .toList();
~~~

This pulls other tenants' data into memory, risking leaks through logs, caches, serialization, broken pagination, and metrics. Run scoped queries at the database; for dynamic criteria, use verified Specifications/Criteria queries with database-side pagination.

### 7.4. Tenant ID in the URL is a selector, not an authority

~~~http
GET /api/tenants/{tenantId}/orders/{orderId}
~~~

The path tenant ID is user-selected input; the service must verify the actor belongs to that tenant. Never treat knowing a tenant UUID or sending an `X-Tenant-ID` header as proof of membership.

## 8. Spring Security: Coarse-Grained Gate and Service-Level Policy

A Bearer JWT API might define:

~~~java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                    Customizer.withDefaults()));

        return http.build();
    }
}
~~~

This is a Spring Security 6 fragment for a configured JWT Resource Server. For stateless bearer-only REST APIs, align CSRF policy with the authentication transport; **never** disable CSRF mechanically if cookies/sessions are used. Configure CORS, error handling, and method security to fit the app.

### 8.1. Coarse scope at the service entry point

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@Transactional(readOnly = true)
public OrderView details(UUID tenantId, UUID orderId) {
    // Check tenant membership and object ownership below.
}
~~~

Method security executes only when annotation/proxy interception is enabled and calls go through the Spring-managed bean. **Self-invocation** (one method calling another on `this`) skips AOP method security in standard proxy mode.

### 8.2. Watch out for authority mapping

`jwt()` in Spring Security Test can assign whatever authorities a test specifies; production `JwtAuthenticationConverter` maps `scope`/`scp` claims to `SCOPE_*` per config. If tests manually inject `SCOPE_orders:read` while production mapping differs, **authorization tests still pass**.

Maintain at least one dedicated test for **claim-to-authority conversion** using the real decoder/converter or a `Jwt` fixture, while keeping policy tests focused on tenant/resource rules.

### 8.3. Never grant permissions from an implicit "global admin"

If production has a global service operator/admin, model it as a distinct audited authority with explicit policy. Never let any `ROLE_ADMIN` token or client-sent `isAdmin=true` bypass tenant filters automatically.

## 9. Consistent Policy Implementation: Membership, Tenant, Ownership

The Java example below illustrates a query service that never trusts a user ID from queries or bodies. The actor comes from the verified Spring Security context.

### 9.1. `CurrentActor` abstraction

~~~java
@Component
public class CurrentActor {

    public UUID userId() {
        Authentication auth =
                SecurityContextHolder.getContext()
                    .getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken token)
                || !auth.isAuthenticated()) {
            throw new AccessDeniedException(
                    "JWT authentication required");
        }

        String subject = token.getToken().getSubject();
        try {
            return UUID.fromString(subject);
        } catch (RuntimeException ex) {
            throw new AccessDeniedException(
                    "Invalid subject", ex);
        }
    }
}
~~~

Requires `UUID` and Spring Security core/context/oauth2-resource-server imports. This design fits apps where `sub` is a UUID. Where `sub` is an opaque IdP-specific string, use a **verified internal mapping** rather than blindly calling `UUID.fromString`.

### 9.2. Membership repository

~~~java
public interface MembershipRepository
        extends JpaRepository<MembershipEntity, MembershipId> {

    Optional<MembershipEntity>
        findByTenantIdAndUserIdAndActiveTrue(
                UUID tenantId, UUID userId);
}
~~~

This assumes entity/embedded-ID property paths align; if `MembershipEntity` uses an `@EmbeddedId`, Spring Data derived queries may require paths like `findByIdTenantIdAndIdUserIdAndActiveTrue`. Match method names to your mapping. Equivalent SQL, independent of property naming:

~~~sql
SELECT tenant_id, user_id, role, active
FROM tenant_memberships
WHERE tenant_id = :tenantId
  AND user_id = :userId
  AND active = TRUE;
~~~

### 9.3. Order repository

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantId(
            UUID id, UUID tenantId);

    Page<OrderEntity> findByTenantIdAndOwnerUserId(
            UUID tenantId, UUID ownerId, Pageable pageable);

    Page<OrderEntity> findByTenantId(
            UUID tenantId, Pageable pageable);
}
~~~

Scoped repository methods reduce cross-tenant mistakes. Production often uses DTO projections to select only allowed fields and avoid lazy/N+1 queries.

### 9.4. Service policy for GET order

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository orders;
    private final MembershipRepository memberships;
    private final CurrentActor currentActor;

    public OrderQueryService(
            OrderRepository orders,
            MembershipRepository memberships,
            CurrentActor currentActor) {
        this.orders = orders;
        this.memberships = memberships;
        this.currentActor = currentActor;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    @Transactional(readOnly = true)
    public OrderView details(UUID tenantId, UUID orderId) {
        UUID userId = currentActor.userId();

        MembershipEntity m = memberships
                .findByTenantIdAndUserIdAndActiveTrue(
                        tenantId, userId)
                .orElseThrow(() -> notFound());

        OrderEntity o = orders
                .findByIdAndTenantId(orderId, tenantId)
                .orElseThrow(() -> notFound());

        boolean admin = m.getRole() == TenantRole.TENANT_ADMIN;
        boolean owner = o.getOwnerUserId().equals(userId);

        if (!admin && !owner) {
            throw notFound();
        }

        return new OrderView(
                o.getId(), o.getStatus(),
                o.getBuyerEmail());
    }

    private ResponseStatusException notFound() {
        return new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Order not found");
    }
}
~~~

`MembershipEntity`, `TenantRole`, `OrderEntity`, DTO `OrderView`, and imports are illustrative domain types. Minimal models:

~~~java
public enum TenantRole {
    MEMBER, TENANT_ADMIN
}

public record OrderView(
        UUID id, String status, String buyerEmail) {
}
~~~

**Boundary:** callers never pass `actorUserId` into the service as a free parameter. The service reads the subject from `SecurityContext`, checks active membership in the **requested tenant**, queries the order by `id + tenant_id`, and checks owner/admin.

### 9.5. Why 404 instead of 403?

This example intentionally returns `404 Not Found` for non-existent IDs, other-tenant orders, and same-tenant orders the caller cannot view. That limits probing for resource existence. When the principal lacks the operation scope, `@PreAuthorize` still returns `403`; when unauthenticated, filters return `401`.

There is no universal rule requiring 404 for every unauthorized resource. APIs may choose 403 when callers are permitted to know a resource exists. **Tests must follow the published policy**, not guess status codes arbitrarily. Keep bodies, messages, timings, and headers consistent enough not to leak sensitive details.

### 9.6. DTOs expose only permitted fields

Returning `OrderView` instead of the entity avoids leaking `tenantId`, `ownerUserId`, internal notes, audit fields, or relationships to other users. If reading `buyerEmail` requires stricter rights than reading `status`, introduce field-level projections/DTO variants and assert exact visible fields. A DTO does not guarantee authorization if its mapper copies too many fields.

## 10. Creating Resources: Tenant and Owner Never Come from Untrusted Payloads

A safe input DTO:

~~~java
public record CreateOrderRequest(
        String buyerEmail,
        String customerNote) {
}
~~~

Do not include `tenantId` or `ownerUserId` in the request body merely to simplify entity construction. When `tenantId` is a path parameter, the backend must verify the caller is an active member and take owner from the authenticated principal.

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:write')")
@Transactional
public UUID create(UUID tenantId, CreateOrderRequest request) {
    UUID actorId = currentActor.userId();

    MembershipEntity m = memberships
        .findByTenantIdAndUserIdAndActiveTrue(
                tenantId, actorId)
        .orElseThrow(() -> notFound());

    UUID orderId = UUID.randomUUID();
    OrderEntity order = new OrderEntity(
            orderId, tenantId, actorId,
            "DRAFT", request.buyerEmail(),
            request.customerNote());

    orders.save(order);
    return orderId;
}
~~~

This snippet belongs inside a command service with matching dependencies; `MembershipEntity m` verifies active membership exists. If only admins may `CREATE`, add a role check; in this example policy both `MEMBER` and `ADMIN` may create.

### 10.1. Mass assignment / overposting

The risk when a controller binds JSON directly onto an entity:

~~~json
{
  "buyerEmail": "example@test.invalid",
  "tenantId": "someone-elses-tenant",
  "ownerUserId": "admins-id",
  "status": "PAID",
  "role": "TENANT_ADMIN"
}
~~~

If entity setters bind directly to the database without an allowlist, clients can assign arbitrary tenants, owners, statuses, or privileges.

**Key negative test:** send forged fields, then assert the created resource **did not** move to another tenant/owner, `status` did not jump illegally, and no privilege or side effect occurred. The API may reject unknown fields (`400`) or ignore them per JSON contract, but must never treat them as authoritative.

## 11. Updates and Deletes: Authorization Must Happen Before Side Effects

Suppose a Tenant B user tries to `PATCH` a Tenant A order:

~~~http
PATCH /api/tenants/{tenantA}/orders/{orderA}
Authorization: Bearer <valid-token-user-B>
Content-Type: application/json

{"status":"SUBMITTED"}
~~~

Returning `404` after running SQL is not enough. Tests must verify:

1. Response matches policy (e.g., 404).
2. Tenant A's order retains its original status and `version`.
3. Zero unauthorized audit or outbox events were created.
4. No unnecessary cache invalidations or notifications fired.
5. Same-tenant orders owned by another `MEMBER` are also blocked for `MEMBER` callers.
6. A `TENANT_ADMIN` in A succeeds per operation policy, while an admin role in B has zero effect in A.

### 11.1. Check-after-write anti-pattern

~~~java
orders.save(modified);
if (!canModify(actor, modified)) {
    throw new AccessDeniedException("Denied");
}
~~~

Even if an exception inside the same transaction rolls back SQL, never rely on rollback to excuse wrong ordering. External side effects, JPA flushes, `REQUIRES_NEW` outbox writes, or listeners may already have fired. **Authorize before mutating/writing**, and test no-side-effects on error paths.

### 11.2. Scoping tenant directly in `UPDATE` when appropriate

For updates expressible as conditional SQL:

~~~sql
UPDATE orders
SET status = :next,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_user_id = :actorId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
~~~

If update count is 0, it may mean not found, denied, invalid transition, or version conflict. The API must define a response policy that avoids leaking cross-tenant resource existence. Admins can use a separate query after verifying membership/role—never accept `isAdmin` from the client.

Advantage: owner/tenant/status/version are checked **atomically inside the same update statement**, shrinking check–then–act windows. However, this query alone does not check active membership; if a membership was just revoked, pair it with consistency/locking matching business risk.

### 11.3. Deletes and cascades

`DELETE` order must protect child tables, outbox, audit records, and cross-tenant references. An unauthorized `DELETE` test must assert the order and all related rows remain intact. For soft deletes, test API visibility, entity query filters, and the physical DB flag—never assert only that `repository.findById` returns empty.

## 12. List, Search, Count, and Export Are All Authorization

BOLA is not limited to `GET /orders/{id}`. Collection APIs leak data even more easily:

- `GET /orders` with a `tenantId` or `ownerId` filter.
- `GET /orders/search?q=email`.
- `GET /orders/count?status=PAID`.
- `GET /orders/export.csv`.
- `POST /orders/bulk-read` with a list of IDs spanning tenants.
- `GET /tenants/{t}/customers/{u}/orders` (nested resources).
- GraphQL field resolvers and connections.
- Dashboard totals and autocomplete.
- File attachment metadata, downloads, and presigned URLs.
- Webhook events, search indexes, and analytics projections.

### 12.1. Count and pagination queries must share the exact scope

If the list data query filters `WHERE tenant_id=?` yet the count query runs `COUNT(*)` across the table, callers can infer other tenants' order counts from `totalElements`.

**Test:** seed Tenant A with 2 orders and Tenant B with 5 orders; User A's list/count must reflect only A's permitted count, never 7. If Member A owns one of A's two orders, owner-scoped count must be 1. Test empty pages, sorting, filters, and `totalPages`.

### 12.2. Never let an owner filter widen scope

If an endpoint accepts `?ownerUserId={otherUser}`, constrain results by caller permissions. A `MEMBER` must not use query parameters to read another owner; a tenant `ADMIN` may filter owners within their own tenant per policy. Never build queries by dropping the owner predicate whenever a client passes an optional filter.

### 12.3. Bulk operations

~~~json
{
  "orderIds": [
    "11111111-1111-4111-8111-111111111111",
    "22222222-2222-4222-8222-222222222222"
  ]
}
~~~

If the second ID belongs to another tenant, define the policy clearly: fail the entire request, or return only permitted entries without disclosing details of denied IDs. Never blindly run `findAllById(ids)` and return everything. Bulk updates also need clear transaction/atomicity rules to avoid unauthorized partial writes.

## 13. Sensitive Fields and the Response Contract

Permission to read a row does not grant permission to read every field:

| Data | Risk | Protection approach |
| --- | --- | --- |
| Status | Safe to show owner | Operation-specific DTO |
| Buyer email | Personal data | Owner/role/field policy |
| Payment token, bank details | Sensitive secrets | Omit from standard `OrderView` |
| Internal fraud note | Internal-only privilege | Dedicated endpoint/projection/permission |
| Owner user ID | Can expose user directory | Include only when required by contract |
| Tenant internal ID | Can aid object probing | Never treat UUIDs as secrets; still scope queries |
| Audit actor/IP | PII and internal diagnostics | Restricted audit API |
| Attachments/file URLs | Access outside JSON response | Enforce permissions at download and bound URL TTL |

Never rely solely on `@JsonIgnore` on an entity: another serialization path might use a different mapper, record, or CSV exporter. Return minimal use-case DTOs/projections, and assert exact JSON properties, CSV columns, download links, and nested objects.

### 13.1. Field-level denial test

Given a member allowed to read status yet **not** internal notes: when calling GET on the resource, the JSON must omit `internalNote`, contain no raw nested entity fields, and contain no seeded sentinel value. If the API represents hidden fields as `null` instead of omitting them, follow the contract; omission and `null` are distinct choices.

### 13.2. Do not turn 404 into an ID-probing oracle

Even with status 404, a body saying `Order belongs to another tenant` or a header carrying an owner ID leaks existence. Avoid differing messages for "does not exist," "wrong tenant," and "wrong owner" when concealing existence; internal logs can record the exact reason under a correlation ID with restricted access.

## 14. Integration Test Matrix to Design Before Coding

A suite with only one user/tenant misses BOLA bugs. Seed at least **two tenants, multiple users, and varied ownership combinations**.

| Caller | Membership | Requested order | Scope | Sample GET outcome |
| --- | --- | --- | --- | --- |
| Alice | Active `MEMBER` in A | Alice's order in A | `orders:read` | 200 |
| Bob | Active `MEMBER` in A | Alice's order in A | `orders:read` | 404 |
| Admin A | Active `TENANT_ADMIN` in A | Alice's order in A | `orders:read` | 200 |
| Admin B | Active `TENANT_ADMIN` in B | Alice's order in A | `orders:read` | 404 |
| Alice | Active `MEMBER` in A | Order in Tenant B | `orders:read` | 404 |
| Alice | Revoked membership in A | Alice's order in A | `orders:read` | 404 |
| Alice | Active `MEMBER` in A | Alice's order in A | Wrong scope | 403 |
| Anonymous | No principal | Alice's order in A | No token | 401 |
| Alice | Active `MEMBER` in A | Non-existent UUID | `orders:read` | 404 |

These statuses reflect Section 9's **illustrative policy**; if your product chooses 403 for a given case, match the contract oracle. Most importantly: out-of-tenant or non-owner callers must never view or modify data despite valid tokens.

### 14.1. Three dimensions to vary consistently

Tests should vary across:

- **Actor:** user ID, active flag, membership, role, scopes.
- **Resource:** owner, tenant, lifecycle state, deletion status, data sensitivity.
- **Operation:** GET one, list, count, create, PATCH, DELETE, export, batch.

A good matrix need not be a full Cartesian product, yet must cover critical boundaries and representative negative cases.

### 14.2. Separating genuine negative tests from false-passing tests

For example, "Bob cannot view Alice's order" must ensure:

1. Alice and Bob are distinct users.
2. Bob holds a **valid read scope** so he clears the operation gate.
3. Bob has an active membership in the **same Tenant A** as Alice.
4. Alice's order **genuinely exists**.
5. The test intentionally targets Alice's order ID, not a random absent UUID.

If any of those preconditions fails, `404` does not prove ownership enforcement.

## 15. PostgreSQL Testcontainers and Spring TestContext Setup

### 15.1. Why use real PostgreSQL?

Authorization bugs arise in query filters, joins, composite foreign keys, constraints, row-level security, transaction isolation, and pagination. A mocked `findById()` configured to return `Optional.empty()` passes without ever executing a tenant-scoped query.

PostgreSQL Testcontainers lets you verify:

- SQL generated by JPA/QueryDSL/jOOQ/`JdbcTemplate`.
- `tenant_id` predicates on both data and count queries.
- DB constraints when clients attempt invalid owner/tenant writes.
- Isolation and locking during concurrent updates or membership revocations.
- RLS when the project connects with the real app DB role.
- Data committed across separate requests and transactions.

### 15.2. Core dependencies

Maven snippet for Spring Boot 3.x with compatible version management:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

If the app uses Flyway, include `flyway-core` and the matching PostgreSQL module; the DB schema must come from the app's **real migrations**, not test-only DDL that quietly alters semantics. Verify artifacts and annotations for your exact Spring Boot / Testcontainers version.

### 15.3. Providing the PostgreSQL container

Spring Boot 3.1+ example using `@ServiceConnection`:

~~~java
@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

With the container bean managed by the Spring context and compatible dependencies, datasource properties wire automatically into the context. Docker must be running in CI. If using a class-scoped JUnit `@Container` rather than a Spring-managed bean, ensure the container outlives any cached context referencing its datasource.

### 15.4. `JwtDecoder` and policy tests

In policy tests using `jwt()`, Spring Security Test supplies the request principal without needing a real IdP/JWKS. Still, the application context may require a `JwtDecoder` bean for Resource Server startup. Provide a **test-only decoder** in the policy test context, or configure a decoder with test keys / a local JWKS stub per project setup.

Example test-only bean denying raw bearer tokens by default:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class AuthPolicyTestConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new JwtException(
                "Raw bearer tokens are not used in policy tests");
        };
    }
}
~~~

This avoids external JWKS discovery during policy tests where `jwt()` supplies principals/authorities directly. Never use this bean when testing token signatures, issuers, or expiration, as it rejects all raw tokens. For authentication suites, replace it with a real decoder and signed test tokens.

## 16. Fixture with Four Users, Two Tenants, and Three Orders

Sample dataset:

~~~text
Tenant A ── Alice   [MEMBER, active]
         ├─ Bob     [MEMBER, active]
         └─ Ada     [TENANT_ADMIN, active]

Tenant B ── Mallory [TENANT_ADMIN, active]

Order OA1: tenant A, owner Alice,   DRAFT, email alice-order@test.invalid
Order OA2: tenant A, owner Bob,     DRAFT, email bob-order@test.invalid
Order OB1: tenant B, owner Mallory, DRAFT, email b-order@test.invalid
~~~

A `@SpringBootTest` class with Spring Security and PostgreSQL:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import({PostgresITConfig.class, AuthPolicyTestConfig.class})
class OrderAuthorizationIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    UUID tenantA;
    UUID tenantB;
    UUID alice;
    UUID bob;
    UUID ada;
    UUID mallory;

    UUID orderAlice;
    UUID orderBob;
    UUID orderMallory;

    @BeforeEach
    void seed() {
        tenantA = UUID.randomUUID();
        tenantB = UUID.randomUUID();
        alice = UUID.randomUUID();
        bob = UUID.randomUUID();
        ada = UUID.randomUUID();
        mallory = UUID.randomUUID();

        orderAlice = UUID.randomUUID();
        orderBob = UUID.randomUUID();
        orderMallory = UUID.randomUUID();

        insertTenant(tenantA, "A");
        insertTenant(tenantB, "B");

        insertUser(alice, "alice");
        insertUser(bob, "bob");
        insertUser(ada, "ada");
        insertUser(mallory, "mallory");

        insertMembership(tenantA, alice, "MEMBER");
        insertMembership(tenantA, bob, "MEMBER");
        insertMembership(tenantA, ada, "TENANT_ADMIN");
        insertMembership(tenantB, mallory, "TENANT_ADMIN");

        insertOrder(orderAlice, tenantA, alice,
                "alice-order@test.invalid");
        insertOrder(orderBob, tenantA, bob,
                "bob-order@test.invalid");
        insertOrder(orderMallory, tenantB, mallory,
                "b-order@test.invalid");
    }

    private void insertTenant(UUID id, String name) {
        jdbc.update("""
            INSERT INTO tenants(id, display_name)
            VALUES (?, ?)
            """, id, name);
    }

    private void insertUser(UUID id, String name) {
        jdbc.update("""
            INSERT INTO users(id, login_name, active)
            VALUES (?, ?, TRUE)
            """, id, name + "-" + id);
    }

    private void insertMembership(
            UUID tenant, UUID user, String role) {
        jdbc.update("""
            INSERT INTO tenant_memberships(
                tenant_id, user_id, role, active)
            VALUES (?, ?, ?, TRUE)
            """, tenant, user, role);
    }

    private void insertOrder(
            UUID order, UUID tenant, UUID owner,
            String email) {
        jdbc.update("""
            INSERT INTO orders(
                id, tenant_id, owner_user_id,
                status, buyer_email, customer_note, version)
            VALUES (?, ?, ?, 'DRAFT', ?, 'PRIVATE', 0)
            """, order, tenant, owner, email);
    }

    @AfterEach
    void cleanup() {
        // Delete only rows owned by this test fixture.
        jdbc.update("""
            DELETE FROM orders
            WHERE id IN (?, ?, ?)
            """, orderAlice, orderBob, orderMallory);

        jdbc.update("""
            DELETE FROM tenant_memberships
            WHERE tenant_id IN (?, ?)
            """, tenantA, tenantB);

        jdbc.update("""
            DELETE FROM users
            WHERE id IN (?, ?, ?, ?)
            """, alice, bob, ada, mallory);

        jdbc.update("""
            DELETE FROM tenants WHERE id IN (?, ?)
            """, tenantA, tenantB);
    }
}
~~~

This is a test class skeleton: JUnit/`JdbcTemplate`/`MockMvc`/`UUID`/Testcontainers/Spring imports and app entities/controllers/services must be present; add the test methods from the next sections. If a test creates additional orders, audit rows, outbox entries, or attachments, expand cleanup by ownership or use isolated DBs/schemas. Avoid cleanup strategies that mask root causes on failure; design transaction, fixture, and failure-logging policies carefully.

### 16.1. Why shouldn't test methods be `@Transactional`?

When `@SpringBootTest` + `MockMvc` run synchronously on the test thread, a test-managed transaction wraps the service calls. Rolling back afterward keeps the DB "clean," yet hides commit boundaries, post-commit cache invalidation, outbox writes, and async consumer behavior.

For integration tests checking **real side effects**, the fixture above uses JDBC auto-commit with no outer test transaction; test methods are not `@Transactional`. Service requests manage their own transactions, and post-request state can be observed from independent transactions.

For repository-only query/mapping checks, `@DataJpaTest` rollback is fine—just do not extrapolate it to HTTP security and commit behavior.

## 17. Positive Test: Owner Reads Their Own Order

Add to `OrderAuthorizationIT`:

~~~java
@Test
void ownerCanReadOwnOrder() throws Exception {
    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id")
                .value(orderAlice.toString()))
        .andExpect(jsonPath("$.status")
                .value("DRAFT"))
        .andExpect(jsonPath("$.buyerEmail")
                .value("alice-order@test.invalid"));
}
~~~

**What this test actually proves:** with a test-constructed JWT principal, valid `orders:read` scope, active membership, and matching tenant/owner, the service returns the expected DTO. This is an **authorization/persistence integration test**, not a cryptographic JWT verification test.

### 17.1. Verify DB fixture before negative tests

A negative `404` test must assert the precondition that the resource genuinely exists:

~~~java
Integer exists = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders WHERE id = ?",
    Integer.class,
    orderAlice);

assertThat(exists).isEqualTo(1);
~~~

Without this check, `404` could merely indicate an uncommitted fixture or wrong ID.

### 17.2. Same-tenant `ADMIN` case

~~~java
@Test
void tenantAdminCanReadOrderWithinOwnTenant()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(ada.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id")
                .value(orderAlice.toString()));
}
~~~

Ada is permitted via her **Tenant A `TENANT_ADMIN` membership**, not via a global `ROLE_ADMIN` granted on the test token.

## 18. Negative Tests: Same Tenant Different Owner, Different Tenant, and Revoked

### 18.1. Same tenant, different owner

~~~java
@Test
void memberCannotReadAnotherMembersOrder()
        throws Exception {

    assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Integer.class, orderAlice)).isEqualTo(1);

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(bob.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

Bob holds an active membership in the **very same Tenant A** and a token with the right scope. Receiving `404` proves **object ownership**, rather than anonymous rejection, missing permission, or missing row.

### 18.2. Admin of Tenant B does not become admin of Tenant A

~~~java
@Test
void adminOfAnotherTenantCannotReadAOrder()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(mallory.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

This is a regression test against an unscoped `hasRole(TENANT_ADMIN)` bug. Mallory holds a **real** admin role in Tenant B in the database, catching code that forgets to check the tenant.

### 18.3. User with revoked membership

~~~java
@Test
void revokedMemberCannotReadPreviouslyOwnedOrder()
        throws Exception {

    jdbc.update("""
        UPDATE tenant_memberships
        SET active = FALSE
        WHERE tenant_id = ? AND user_id = ?
        """, tenantA, alice);

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
~~~

The token still holds `SCOPE_orders:read` and `sub=Alice`, yet DB membership was revoked. This proves policy checks current membership instead of trusting stale roles embedded in tokens. If production caches memberships, define a clear revocation SLA and test TTL/invalidation explicitly; one synchronous test does not prove cluster-wide cache consistency.

### 18.4. Wrong scope and anonymous

~~~java
@Test
void validPrincipalWithWrongScopeIsForbidden()
        throws Exception {

    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_profile:read"))))
        .andExpect(status().isForbidden());
}

@Test
void anonymousCallerIsUnauthorized() throws Exception {
    mvc.perform(get(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice))
        .andExpect(status().isUnauthorized());
}
~~~

If the application filter chain uses login redirects or HTTP Basic instead, the anonymous status may differ. For Section 8's bearer-only REST API, `401` is expected. **Do not cite these two tests as BOLA proof**, since both stop before reaching object policy.

## 19. Negative Write Tests: Zero Rows Changed

Suppose policy says: `MEMBER` may `PATCH` only own orders in `DRAFT`; tenant `ADMIN` may act per status rules; users outside the tenant are denied.

### 19.1. Test both response and database

~~~java
@Test
void crossTenantPatchCannotChangeRow() throws Exception {
    String before = jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class, orderAlice);

    Long versionBefore = jdbc.queryForObject(
        "SELECT version FROM orders WHERE id = ?",
        Long.class, orderAlice);

    mvc.perform(patch(
                "/api/tenants/{tid}/orders/{oid}",
                tenantA, orderAlice)
            .with(jwt()
                .jwt(token -> token.subject(mallory.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:write")))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"status":"SUBMITTED"}
                """))
        .andExpect(status().isNotFound());

    assertThat(jdbc.queryForObject(
        "SELECT status FROM orders WHERE id = ?",
        String.class, orderAlice))
        .isEqualTo(before);

    assertThat(jdbc.queryForObject(
        "SELECT version FROM orders WHERE id = ?",
        Long.class, orderAlice))
        .isEqualTo(versionBefore);
}
~~~

This illustrative method relies on a `PATCH` endpoint implemented per policy. If the service emits Kafka events, invalidates caches, or writes outbox records, tests must assert **zero unauthorized side effects** using the specific resource/event IDs, not merely unchanged SQL rows.

### 19.2. Testing `DELETE` and child resources

~~~text
Given:
  Order A belongs to Tenant A, with line items and audit history.
  Caller is Tenant B admin with scope orders:delete.
When:
  DELETE /api/tenants/A/orders/orderA
Then:
  404/403 per policy.
  Order still exists with unchanged version/status.
  Line items remain intact; no orphan removal occurred.
  No unauthorized OrderDeleted outbox event exists.
~~~

Running on PostgreSQL Testcontainers catches JPA/cascade surprises. With a mocked repository, verifying `delete()` was not called proves only that mock interaction in that test.

### 19.3. Create with forged owner/tenant in JSON

~~~http
POST /api/tenants/{tenantA}/orders
Content-Type: application/json

{
  "buyerEmail":"new@test.invalid",
  "ownerUserId":"admins-uuid",
  "tenantId":"tenant-Bs-uuid",
  "status":"PAID"
}
~~~

Under strict DTO validation, the request may fail with `400` for disallowed fields. Under DTOs selecting only valid fields, extra fields may be ignored per Jackson config. Tests must verify the persisted row **did not** receive the forged owner, tenant, or status; checking response status alone cannot catch mass assignment.

### 19.4. Ownership transfer is a dedicated operation

If the app supports transferring ownership, never expose a `setOwnerUserId` setter through a generic `PATCH`. Model an explicit operation with its own policy: tenant admins can reassign to an **active member in the same tenant**, logging actor/reason and checking constraints and concurrency. Test that regular members cannot reassign someone else's order to themselves or move it across tenants.

## 20. List/Search/Count/Pagination: Where Bulk Data Leaks Happen

From our fixture:

~~~text
Tenant A: orderAlice, orderBob
Tenant B: orderMallory

Alice   (MEMBER in A)       may see: orderAlice
Bob     (MEMBER in A)       may see: orderBob
Ada     (TENANT_ADMIN in A) may see: orderAlice, orderBob
Mallory (TENANT_ADMIN in B) may see: orderMallory
~~~

### 20.1. Testing response content and `totalElements`

~~~java
@Test
void memberListContainsOnlyOwnRows() throws Exception {
    mvc.perform(get("/api/tenants/{tid}/orders", tenantA)
            .with(jwt()
                .jwt(token -> token.subject(alice.toString()))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders:read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.totalElements").value(1))
        .andExpect(jsonPath("$.content.length()").value(1))
        .andExpect(jsonPath("$.content[0].id")
                .value(orderAlice.toString()));
}
~~~

This models a Spring `Page<OrderView>` or DTO with `content` and `totalElements`. For cursor pagination, adapt assertions to token/`hasNext` contracts. Ensure Bob's and Mallory's orders exist **before the request**.

### 20.2. Tenant admins must still remain bounded

~~~text
Given: Ada admin of Tenant A, Mallory admin of Tenant B.
When: Ada calls GET /api/tenants/A/orders
Then:
  content contains orderAlice and orderBob.
  Does not contain orderMallory, even with wildcard search/filters.
  totalElements = 2, not the system-wide total.
~~~

### 20.3. User search filters must never widen scope

Example request:

~~~http
GET /api/tenants/{tenantA}/orders?ownerUserId={bob}&q=order
~~~

Alice may try filtering `ownerUserId=Bob`. The backend must combine policy predicates with **AND**, never an accidental `OR` like:

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  OR owner_user_id = :requestedOwnerId;
~~~

Due to SQL operator precedence, that returns `requestedOwnerId` rows even across other tenants. Even adding parentheses does not fix letting a member pick another owner when policy restricts them to their own orders. Right approach: policy defines the **permitted set** first, and user filters only narrow that set:

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  AND (:filterStatus IS NULL OR status = :filterStatus);
~~~

Tenant A admins can run a scoped query with an owner filter verified to belong to A. Tests should include a filter intentionally targeting a Tenant B user.

### 20.4. Exports, counts, and batches must enforce the same policy

Lists, CSV exports, PDF exports, search indexes, and counts must share identical authorization semantics. If lists are filtered yet CSV export runs an unscoped query returning all rows, data still leaks. For bulk IDs spanning tenants, decide explicitly whether to fail the entire request or return only permitted IDs without disclosing sensitive details for denied IDs.

## 21. Nested Resources and Confused Deputy

Example:

~~~http
GET /api/tenants/{t}/orders/{o}/attachments/{attachmentId}
~~~

Do not check only that the attachment exists and Order O belongs to Tenant T. Prove:

1. The caller has membership and operation permission in Tenant T.
2. Order O genuinely belongs to Tenant T and the caller may read it.
3. The attachment belongs to **Order O itself**, not merely the same tenant.
4. The attachment type/field is permitted for download.
5. When issuing pre-signed object-storage URLs, token/TTL/path match that exact object.

If an attacker swaps `attachmentId` for another order's file and the endpoint returns bytes, that is BOLA at the **nested resource boundary**.

### 21.1. SQL guarding parent–child relationships

~~~sql
SELECT a.id, a.object_key, a.file_name
FROM order_attachments a
JOIN orders o ON o.id = a.order_id
WHERE a.id = :attachmentId
  AND o.id = :orderId
  AND o.tenant_id = :tenantId
  AND (o.owner_user_id = :actorId OR :isTenantAdmin);
~~~

Compute `isTenantAdmin` strictly from DB membership/internal authority, never bind it from HTTP input. With RLS, ensure attachment tables are also covered by matching policies rather than only `orders`.

### 21.2. Confused deputy via internal services

A service holding privileged database/storage credentials may be called by a controller with user-supplied IDs. If the service assumes "the controller already authenticated," it can fetch cross-tenant data. Sensitive operations must receive or read trusted actor context and enforce resource scope **at the service boundary** where actions take place.

## 22. Field-Level Tests: DTOs, CSV, JSON, and Logs

Being permitted to view an order does not imply permission to view:

- Account numbers or payment tokens.
- Internal fraud flags, auditor notes, IP addresses.
- Other users' emails/phones when authorized only for summaries.
- Attachments from other orders.
- Internal system IDs outside the API contract.
- Audit actors or event payloads carrying PII.
- Debug exception messages printing raw SQL or tenant identifiers.

### 22.1. Sentinel data testing

Seed:

~~~text
buyer_email = alice-order@test.invalid
customer_note = DO_NOT_EXPOSE_INTERNAL_SECRET_7f2a
~~~

If an endpoint policy exposes only summary data, the response must **omit** `customerNote` and never contain the sentinel string anywhere, including nested objects or error messages.

~~~java
mvc.perform(get("/api/tenants/{tid}/orders/{oid}/summary",
                tenantA, orderAlice)
        .with(jwt()
            .jwt(token -> token.subject(alice.toString()))
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.internalFraudNote").doesNotExist());
~~~

If the response leaks the sensitive field under a different name, `doesNotExist` on one field name passes falsely. Assert **allowed-field schemas** or scan the full response body for seeded sentinels in realistic tests.

### 22.2. Leaks often appear in exports and reports

JSON controllers may map DTOs safely while CSV exports run `SELECT * FROM orders` and dump every column to file. Field-level permission tests must cover exports, automated reports, and webhook payloads whenever data leaves system boundaries.

### 22.3. Leaks through errors and telemetry

A `404` saying `order belongs to tenant B` still discloses existence and tenant mapping. Internal logs can record denial reasons, yet must never log raw JWTs, secret tokens, or unnecessary PII. Contract tests can assert problem responses contain no other-tenant names, emails, or stack traces.

## 23. PostgreSQL Row-Level Security as an Additional Defense Layer

PostgreSQL supports **Row-Level Security (RLS)** to restrict which rows a database role can view or modify. In multi-tenant SaaS, RLS mitigates the risk of a repository forgetting a `tenant_id` filter. However, tenant-level RLS **does not enforce per-user ownership** automatically and does not replace Spring Security or service policies.

### 23.1. Tenant-level policy example

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::uuid
);
~~~

Explanation:

- `USING` limits which rows are visible or targetable by operations under the policy.
- `WITH CHECK` constrains rows written via `INSERT`/`UPDATE`.
- `current_setting(..., true)` returns null if the custom setting is unset, causing the predicate to deny access in this illustrative configuration.
- `NULLIF(...,'')` avoids attempting to cast empty strings to `uuid`.
- Policies apply per database role; privileged roles can bypass them.

**Very important:** PostgreSQL superusers and roles with `BYPASSRLS` ignore RLS. Table owners also bypass it unless `FORCE ROW LEVEL SECURITY` is enabled. Tests running as the `postgres` superuser in Testcontainers **may not test RLS like the real app role**.

### 23.2. Tenant context must follow the exact transaction and connection

Once the backend verifies active membership, it can set trusted tenant context inside the same PostgreSQL transaction:

~~~sql
SELECT set_config('app.tenant_id', :validatedTenantId, true);
~~~

The final `true` scopes the setting to the current transaction. With a Spring/JPA pool:

~~~text
Tenant A request:
  Authenticate caller.
  Validate active membership A.
  Begin transaction with app DB role.
  Set local tenant context = A.
  Execute scoped SQL.
  Commit/rollback.

Tenant B request:
  Start new transaction with tenant context B.
  Must never inherit A's tenant context.
~~~

Using session-scoped `SET` without resetting before returning connections to the pool can leak Tenant A's context into Tenant B's request. Transaction-local settings reduce that leak, yet all code paths and transaction boundaries still need verification.

### 23.3. Testing RLS properly

A real PostgreSQL test should:

1. Seed A/B orders via migration/test setup with proper privileges.
2. Query using the **non-`BYPASSRLS` application database role**, never superuser.
3. In transaction T1 with tenant A set, run a query intentionally omitting `WHERE tenant_id` and assert only A rows appear.
4. In transaction T2 with tenant B set, assert only B rows appear.
5. In transaction T3 with no tenant set, assert neither A nor B appears under default-deny policy.
6. Under context A, attempt `INSERT` or `UPDATE` with `tenant_id=B` and assert rejection.
7. Reuse the connection pool repeatedly to confirm zero tenant-context leakage.

When combining multiple RLS policies, understand how PostgreSQL evaluates permissive vs. restrictive policies rather than inferring from one policy in isolation. Never claim RLS alone protects `MEMBER`s from other owners in the same tenant if the policy checks only `tenant_id`.

## 24. Caching: An Easy Path to Bypass Permissions

Suppose a Tenant A admin GETs an order, caching an `OrderView` holding buyer email and internal notes. Next, Bob holds read scope yet does not own the order. If `@Cacheable` checks the cache before running business authorization, Bob can receive the admin's cached value directly.

Anti-pattern:

~~~java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderView details(UUID tenantId, UUID orderId) {
    // Policy runs only inside method body.
}
~~~

Questions to answer:

- Is authorization enforced **before** a cache hit returns data?
- Does the cache key include tenant ID and projection/permission context?
- Does the same order have different DTOs per user/role?
- When membership is revoked, how are cached authorization decisions invalidated?
- Do any nodes hold a local near-cache while another node invalidates Redis?

A tenant-namespaced key might look like:

~~~text
orders:tenant:{tenantId}:order:{orderId}:summary:v2
~~~

Yet a **tenant-prefixed key does not replace owner checks**. If policies vary by actor, enforce permissions before serving cached DTOs, or partition cache entries cleanly by permission scope and test across users.

### 24.1. Membership caching and revocation timing

If Alice's membership is set `active=false` in the DB while Redis still caches `active=true`, a valid JWT can keep accessing data until cache expiration. That is not merely a performance detail—it is **stale authorization**.

Define explicitly:

- Must revocation take effect immediately or within an acceptable TTL?
- How does cache invalidation run after DB commit?
- If Redis `DEL` fails, does the system fail closed or allow eventual revocation?
- May an in-flight service transaction started before revocation complete?

Run integration tests for revoke → GET/PATCH denial against SLA using real PostgreSQL and Redis whenever both drive decisions. `@CacheEvict` or post-commit events do not automatically guarantee global immediate revocation.

### 24.2. Search indexes and report caches

Even when SQL APIs filter by tenant, an Elasticsearch/OpenSearch search endpoint missing a tenant filter can still leak hits, snippets, facets, or total counts. Test search indexes and batch/report caches whenever they hold multi-tenant data; poll async indexing with deadlines after fixture setup.

## 25. Kafka, Outbox, and Background Workers Bypass `SecurityFilterChain`

An HTTP controller may authorize cleanly while a Kafka consumer or scheduler with broad DB credentials processes messages carrying a publisher-supplied `tenantId`:

~~~json
{
  "eventId": "test-event-001",
  "tenantId": "tenant-A",
  "orderId": "order-A",
  "action": "EXPORT"
}
~~~

A `tenantId` field does not prove an event was authorized. Verify producer trust, topic auth/ACLs, origin principal, that operations were authorized **before writing the outbox event**, and whether processing-time rechecks are needed.

A sound workflow typically looks like:

~~~text
HTTP command:
  Authenticate actor.
  Authorize tenant + resource + operation.
  Write business change + outbox in PostgreSQL transaction.
  Commit.

Relay/consumer:
  Check trusted source/event provenance.
  Use tenant-scoped queries.
  Enforce idempotency and current resource state.
  Emit only permitted data.
~~~

### 25.1. Unauthorized operations must create zero downstream side effects

If Bob tries to delete Alice's order, integration tests verify:

- Order row, version, and child records remain unchanged.
- No unauthorized `OrderDeleted` business outbox row exists.
- No Kafka publish, webhook/email, or cache invalidation ran for the denied action.
- Security denial audit logs may be recorded if permitted by policy, distinct from business events.

You need not boot a broker for every test; guard the DB outbox first, then add Kafka Testcontainers for end-to-end delivery paths requiring proof.

### 25.2. Service principals are not implicitly global admins

Scheduled jobs, batch processors, or M2M APIs should use dedicated workload identities rather than user JWTs. **Never** alter `CurrentActor` to return a default "system admin" whenever `SecurityContext` is empty. Define service principals with explicitly configured allowed tenants/scopes and test their boundaries separately.

## 26. Membership Revoked Concurrently with a Write

Consider a race:

~~~text
T1: Service W checks Alice has active membership.
T2: Admin service R revokes Alice and COMMITs.
T3: W proceeds to UPDATE order.
~~~

A check at the start of a method does not automatically guarantee "instant revocation" semantics. Policies must distinguish:

- **Request-start authorization:** requests authorized at entry may finish.
- **Commit-time authorization:** requests cannot commit if revocation took effect before commit.
- **Eventual revocation:** caches/tokens carry bounded TTLs per SLA.

To tighten check–then–act windows, an update can fold conditions into one SQL statement:

~~~sql
UPDATE orders AS o
SET status = :nextStatus,
    version = version + 1
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_user_id = :actorUserId
  AND o.status = 'DRAFT'
  AND o.version = :expectedVersion
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.tenant_id = o.tenant_id
        AND m.user_id = :actorUserId
        AND m.active = TRUE
  );
~~~

This checks membership, tenant, owner, resource state, and version **in one atomic statement**. Even so, under concurrent revocation, PostgreSQL transaction snapshots and locking determine real outcomes. When policy demands strict commit-time semantics, design locking, serializable transactions, or protocols accordingly and test them against the real DB.

### 26.1. Testing with two real transactions

1. Open two transactions on two separate connections.
2. Thread W prepares to update; Thread R revokes membership.
3. Use latches/barriers to control ordering—never fixed `Thread.sleep`.
4. Finish both transactions and inspect the DB from an independent transaction.
5. Assert outcomes per policy; on conflicts, test retry/version handling.
6. Verify zero forbidden business events/side effects occurred.
7. Clean up threads/executors in `finally` so CI never hangs.

Two Java references to one managed entity inside a single JPA transaction do not make a concurrency test.

## 27. `404`/`403` Errors and Logging Must Not Leak Data

When returning `404` to hide resource existence, responses must not say "order belongs to tenant B" or expose buyer emails, owner IDs, SQL errors, or stack traces. Example response:

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

Security logs may record **internal reasons** by correlation ID under restricted access:

~~~text
trace=it-42 action=ORDER_READ principal=U123
requestedTenant=T-A object=O1 decision=DENY
internalReason=OWNER_MISMATCH
~~~

Never log raw JWTs, tokens, passwords, or PII beyond what decisions require. Metrics should count 401/403/404 by endpoint/category, avoiding high-cardinality tenant/user/order UUIDs in metric labels. Test both error response contracts and logging policies, especially when hiding resources.

## 28. Anti-Patterns and Fixes

| Anti-pattern | Risk | How to test/fix |
| --- | --- | --- |
| Requiring only `authenticated` | IDOR/BOLA | Seed foreign resource and test object policy |
| Checking only `ROLE_USER` | Same role reads all orders | Check active tenant membership + owner |
| Treating tenant admin as global | Admin B views Tenant A | Scope roles by tenant membership |
| Trusting `userId`/`tenantId` from body/header | Spoofed principal | Derive from verified actor + DB |
| `findById` without tenant filter | Cross-tenant row leaks | Scoped queries and DB assertions |
| Filtering `findAll` in Java | Row/memory/count leaks | Filter directly in SQL |
| SQL `OR` widening scope | Search/list escapes tenant | Policy predicates must combine via `AND` |
| Negative `404` using absent UUID | False-passing test | Seed real foreign resource fixture |
| Testing with scope-lacking JWT | Stopped at filter; never tests BOLA | Valid scope, wrong owner/tenant |
| Testing only as superadmin | Misses owner restrictions | Multiple principals, roles, and tenants |
| Binding HTTP input directly to JPA entity | Mass assignment, PII leaks | Allowlisted request DTOs |
| Authorizing after `save` | Side effects before denial | Authorize before writing |
| Unscoped count/export | Leaks counts/records | Test list/count/export under same policy |
| Caching by `orderId` alone | Cross-user cached data | Authorize before cache / separate projections |
| Testing RLS as superuser | Bypasses policy | Non-`BYPASSRLS` app DB role |
| Session-wide `SET` tenant on pooled connection | Cross-request tenant leak | Transaction-local context |
| Self-invocation skips `@PreAuthorize` | Bypassed method guards | Invoke via Spring proxy + service auth |
| Using `jwt()` to claim JWT signatures work | Decoder never ran | Separate signed-token/JWK integration suite |
| Untested async consumers | Privileged background bypass | Trust boundaries and scoped messages |
| `@Transactional` on test masks commits | False-passing outbox/DB checks | Probe outside application transaction |

## 29. Practice Exercises

### Exercise 1 — Valid JWT yet another tenant's order

Bob is `TENANT_ADMIN` of Tenant B and knows an order ID in Tenant A. He calls GET with a valid token and scope `orders:read`.

**Task:** Design a test guaranteed to fail if code checks only the role.

**Hint:** Seed Tenants A/B, Bob's admin membership **strictly in B**, an existing order in A, and assert 404/403 per policy.

### Exercise 2 — Same tenant, different owner

Alice and Bob are both `MEMBER`s in A; Bob tries to GET Alice's order.

**Task:** How do you know `404` came from ownership rather than missing scope or a non-existent ID?

**Hint:** Valid read scope, Bob's active membership, and assert Alice's order exists in PostgreSQL before the request.

### Exercise 3 — Mass assignment

A client POSTs `ownerUserId`, `tenantId`, and `status=PAID` outside allowed fields.

**Task:** Verify the client cannot assign permissions or privileged fields.

**Hint:** Reject `400` or ignore unknown fields per contract, then probe the database; owner/tenant/status must come from the server.

### Exercise 4 — Broken SQL `OR`

~~~sql
WHERE tenant_id = :tenantId
  AND owner_user_id = :actorId
  OR owner_user_id = :requestedId
~~~

**Task:** Prove this query can return rows from another tenant. Write the fixed query and integration test.

**Hint:** SQL operator precedence and user-supplied predicates must never widen permitted scope.

### Exercise 5 — Pagination count leak

Alice owns one order; the API returns one item yet `totalElements` reports total orders system-wide.

**Task:** What must the test assert?

**Hint:** Content IDs, `totalElements`, `totalPages`, and filters must share the same scoped policy.

### Exercise 6 — Revoked member

Alice still holds an unexpired JWT while her Tenant A membership is set inactive.

**Task:** How should GET/PATCH behave post-revocation, and how should it be tested?

**Hint:** Define revocation SLA, inspect membership caching, and test DB + cached responses.

### Exercise 7 — RLS tested as PostgreSQL superuser

A test creates an RLS policy yet queries as `postgres` superuser and sees all tenants.

**Task:** Explain why the test is insufficient and how to fix it.

**Hint:** Connect with a non-`BYPASSRLS` app DB role, set tenant per transaction, and test pool reuse.

### Exercise 8 — CSRF causing a false pass

A cross-tenant `PATCH` returns `403` due to a missing CSRF token before reaching the service.

**Task:** Fix the test so it genuinely exercises object policy.

**Hint:** If the test security config keeps CSRF enabled, attach `.with(csrf())` on mutating requests with sufficient scope; if production is a stateless bearer API with different CSRF rules, run the real production chain.

### Exercise 9 — Nested attachment IDOR

Attachment X belongs to Order A, yet an attacker puts attachment ID X under Order B in the URL.

**Task:** Which query must guard the nested relationship?

**Hint:** Join attachment to order, constraining `attachmentId`, `orderId`, `tenantId`, and owner/admin.

### Exercise 10 — Cache serving admin DTO to a member

Admin A reads an order, caching a DTO containing an internal note. Member Bob reads with the same key and receives it.

**Task:** Fix the authorization/caching design and write a two-principal test.

**Hint:** Check permissions before cache hits, cache separate projections per allowed field set, and invalidate on revocation.

### Exercise 11 — Over-privileged Kafka consumer

A consumer uses strong service credentials and processes messages carrying arbitrary `tenantId` values.

**Task:** Identify the confused-deputy risk and controls.

**Hint:** Verify event provenance/trust, operation authorization, tenant scoping, idempotency, and zero sensitive data leaks.

### Exercise 12 — Concurrent revocation and update

Thread W checks membership, Thread R revokes and commits, and W updates the order.

**Task:** What must the product policy define, and how should it be tested?

**Hint:** Request-start vs. commit-time authorization, two independent transactions, barriers, and final database state.

## 30. Authorization Integration Test Review Checklist

- [ ] Actor identity comes from trusted authentication; `userId`/`tenantId` from inputs are never trusted as authority.
- [ ] Clear policies exist for operations, tenants, roles, owners, resource states, and fields.
- [ ] Tenant admins are tenant-scoped, never extrapolated from a global role.
- [ ] Active membership is verified within the revocation SLA.
- [ ] Single-record GET DB queries filter by tenant and enforce owner/admin policy.
- [ ] List, search, count, export, pagination, and nested resources enforce identical scope.
- [ ] User filters cannot widen the permitted result set.
- [ ] Request DTOs prevent mass assignment of owner, tenant, status, or privileges.
- [ ] Services authorize before mutations and side effects.
- [ ] Denied PATCH/DELETE tests assert DB state, version, and outbox remain unchanged.
- [ ] Negative BOLA tests seed **real resources** with valid caller scope and active membership.
- [ ] Suites test multiple tenants, owners, same-tenant admins, other-tenant admins, and revoked principals.
- [ ] `jwt()` is treated strictly as mock principal/policy testing, not token signature proof.
- [ ] Separate signed-token/JWK/issuer/audience tests exist when authentication is in scope.
- [ ] Test CSRF and Spring Security filters match real application config.
- [ ] PostgreSQL Testcontainers run real migrations with unique fixture IDs.
- [ ] No `@Transactional` on HTTP tests masks side effects via rollback.
- [ ] If using RLS, tests connect as a non-bypass DB role with transaction-local tenant context.
- [ ] Pooled connections never leak tenant context across requests.
- [ ] DTOs, JSON, and CSVs never return out-of-policy sensitive fields.
- [ ] Cache hits never bypass authorization; membership revocation enforces an invalidation policy.
- [ ] Kafka consumers and background jobs verify provenance and tenant scope.
- [ ] Concurrency tests use independent transactions/connections and explicit deadlines.
- [ ] Cleanup removes only test-owned rows/keys/events without truncating shared data.
- [ ] CI JUnit reports confirm `*IT` tests actually executed.
- [ ] Logs and error messages never expose other-tenant resources, secrets, or PII.
- [ ] Conclusions state only what real boundaries proved, never overclaiming from mocks.

## 31. Summary

**Authentication, scopes, and roles are only entry prerequisites; access to a resource must be decided by the exact tenant, owner, operation, state, and data being accessed.** A user with a valid token can still be an outsider to a tenant or non-owner of an order; a Tenant Admin in B is not an admin in A.

To test meaningfully, build multi-tenant and multi-owner fixtures on real PostgreSQL, supply Spring Security Test principals with sufficient scope to reach resource policies, and test both positive and negative cases. For writes, never stop at HTTP `403`/`404`—verify database rows, versions, outbox tables, and side effects stayed untouched. For lists, search, counts, exports, and nested resources, test every path so data never leaks through a side door.

JUnit, Spring TestContext, Testcontainers, DTO projections, tenant-scoped repositories, and—where appropriate—PostgreSQL RLS provide layered protection. Caches, messaging, and background workers must equally preserve trusted tenant and resource contexts. A trustworthy integration suite proves **the right user holds the right permissions on the exact right resource and data**, backed by repeatable, crystal-clear CI evidence.
