# Tenant Isolation and Verifying Resource Ownership

## 1. Problem: One API, Multiple Tenants, Multiple Owners

Suppose the **Shop API** SaaS system shares an application and database across multiple stores (tenants). Tenant A has employees An and Binh; Tenant B has employee Chi. An owns order A-101, Binh owns A-102, and Chi owns B-201.

An logs in validly and holds an access token with `orders.read` permission. If An changes the request from `/api/tenants/A/orders/A-101` to `/api/tenants/B/orders/B-201`, will the API return Tenant B's data? If An keeps tenant A but changes `orderId` to A-102, will An be allowed to read Binh's private order? Both answers depend on **server-side authorization**, not on whether An has a valid JWT, hard-to-guess UUIDs, or a hidden view button in the UI.

Failing to check permissions on a resource is called **Broken Object Level Authorization (BOLA)**, often appearing as **Insecure Direct Object Reference (IDOR)**. This vulnerability class leaks or corrupts data across customers or between users in the same organization. The risk goes beyond GET: POST can create records under another tenant, PATCH can change owners, DELETE can delete unauthorized records, search queries can export out-of-scope data, or caches can serve a previous tenant's response.

**Learning objectives:** Learners can design multi-tenant REST URIs/resources, distinguish authentication from membership/ownership, implement Java/Spring Security and SQL controls, return proper HTTP status codes, build BOLA/cross-tenant tests, and apply supporting measures like foreign key constraints, RLS, cache keys, and tenant context for background jobs.

## 2. Five Boundaries to Separate Clearly

| Layer | Question | Trusted data | Example |
|---|---|---|---|
| **Authentication** | Who is the caller? | Access token verified by Resource Server: signature/introspection, `iss`, `aud`, `exp`, `sub` | `sub=alice-sub`, `aud=shop-api` |
| **Tenant membership** | Does this person belong to the requested tenant? | Server-verified membership table/authority source; ACTIVE status | An is MEMBER at Tenant A |
| **Action permission** | Allowed to use this operation type? | Scope + per-tenant role/permission | `orders.read`, `orders.write` |
| **Tenant isolation** | Does the resource belong to the right tenant? | `resource.tenant_id` in DB; query filter/RLS | A-101 has `tenant_id=A` |
| **Object ownership** | May the caller view/edit this specific record? | `owner_user_id`, tenant/object role/policy | A-101 belongs to An; A-102 belongs to Binh |

**Scope is a general operation permission, not a pass to read every record.** A token with `orders.read` lacking Tenant B membership must be rejected. A Tenant A member may not be allowed to read another member's personal orders. A `TENANT_ADMIN` in A is also not an admin in B. For shared resources without an individual owner (e.g., store configuration), policies can rely on tenant and role rather than `owner_user_id`.

Reference rule for **owner-only** endpoints:

`ALLOW = valid_access_token AND correct_scope AND active_membership(user, tenant) AND resource.tenant_id = tenant AND resource.owner_user_id = user`

When tenant admins may read other members' orders, the policy must state so explicitly:

`ALLOW_READ = valid_token AND active_membership AND same_tenant AND (is_owner OR tenant_role_allows_read_any)`

Never use a global `isAdmin` check that accidentally bypasses tenant boundaries. Define a separate **platform support/cross-tenant** function with approval, auditing, and explicit scope if the system genuinely requires multi-tenant support access.

### 2.1. Principals Never Come from Client-Sent Parameters

A request may contain three sources of information:

- **`Authorization: Bearer <access-token>`**: source of identity/permissions only after verification. APIs must not accept OIDC ID tokens intended for web clients as access tokens.
- **`tenantId` in URL or header**: the tenant choice requested by the client; corresponding membership must be verified. `X-Tenant-Id` is also untrusted if clients can set it directly.
- **`userId`, `ownerId` in body/query**: business data; never used as the caller's identity. Owner fields should only change via dedicated actions with explicit policies.

Applications should map the **`(iss, sub)`** pair from a verified token to an internal user ID. The same `sub` can appear across different issuers; email is not an immutable identity key. With `client_credentials` access tokens, `sub` may represent a client/service rather than a human user. Owner-only endpoints must verify an appropriate principal type and valid internal mapping.

### 2.2. Users Belonging to Multiple Tenants

An may simultaneously belong to Tenant A and Tenant C. The app sends An's selected tenant via URI, yet the backend must still verify ACTIVE membership **in that tenant**. If the access token embeds a tenant/role list, use it only after token verification and weigh it against policy and acceptable revocation latency. Where near-instant revocation is required, verify server-side membership on every call or use caches with proper invalidation. Never trust the UI-displayed tenant as proof of access.

## 3. Data Model and Tenant Invariants

PostgreSQL example with a shared schema:

~~~sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE users (
    id UUID PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    UNIQUE (issuer, subject)
);

CREATE TABLE tenant_memberships (
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    user_id UUID NOT NULL REFERENCES users(id),
    role TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'SUSPENDED', 'LEFT')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    owner_user_id UUID NOT NULL REFERENCES users(id),
    status TEXT NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_orders_tenant_owner_created
    ON orders (tenant_id, owner_user_id, created_at DESC);

CREATE INDEX idx_orders_tenant_id
    ON orders (tenant_id, id);
~~~

In this schema, `orders.id` is a globally unique UUID, yet resource queries **must still filter by tenant**. In systems where IDs are only unique per tenant, use `PRIMARY KEY (tenant_id, id)` or `UNIQUE (tenant_id, id)` and require child tables to include `tenant_id` in foreign keys. For example:

~~~sql
-- When orders already has UNIQUE(tenant_id, id):
CREATE TABLE order_items (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    sku TEXT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES orders (tenant_id, id)
);
~~~

Composite foreign keys prevent an item in Tenant A from referencing an order in Tenant B. However, they do not prove the caller may view/edit the item: every query still needs tenant checks, parent relationship checks, and parent permissions.

`tenant_memberships` is the source verifying which tenant a user belongs to and in what role. The FK `orders.owner_user_id REFERENCES users(id)` **only** ensures the owner user exists, not that the owner belongs to the order's tenant. On creation or ownership transfer, the service must verify target-tenant membership; deeper composite constraints can be designed to fit membership and staff-history rules.

## 4. REST Contract and HTTP Decisions

Illustrative endpoints:

| HTTP | URI | Access rule |
|---|---|---|
| GET | `/api/tenants/{tenantId}/orders` | Filter tenant and owner/role **before** pagination and total counts |
| GET | `/api/tenants/{tenantId}/orders/{orderId}` | Verify membership, order's tenant, and ownership/permission |
| POST | `/api/tenants/{tenantId}/orders` | Server assigns tenant + owner; client sends only allowed data |
| PATCH | `/api/tenants/{tenantId}/orders/{orderId}` | Conditional update by tenant, owner/role, and state |
| DELETE | `/api/tenants/{tenantId}/orders/{orderId}` | Dedicated delete permission, permitted state, and audit |
| GET | `/api/tenants/{tenantId}/orders/{orderId}/attachments/{attachmentId}` | Both attachment and order belong to same tenant, with parent read rights |

Example of user An requesting an order:

~~~http
GET /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Accept: application/json
~~~

**Note:** `tenantId` in the path is only the tenant the caller **requests**. It must not be trusted for queries until authentication, membership, and policy checks pass.

| Scenario | Appropriate HTTP status | Reason |
|---|---|---|
| Missing token, invalid/expired token, or wrong audience | **401 Unauthorized** | API authentication is invalid |
| Valid token lacking `orders.read` | **403 Forbidden** | Missing operation permission |
| No membership in secret tenant; ID of another tenant/owner's order | **404 Not Found** per hiding policy | Do not disclose tenant/order existence |
| Caller knows resource exists but policy disallows action | **403 Forbidden** if contract intentionally uses 403 | Transparent permission denial |
| Owner permitted to read order | **200 OK** | Return restricted DTO |
| Created successfully | **201 Created** + Location | New resource with server-assigned owner/tenant |
| Body fails schema | **400 Bad Request** | Invalid input data |
| ETag/`If-Match` mismatch | **412 Precondition Failed** | Protects concurrent updates |

**401** usually includes `WWW-Authenticate: Bearer`; missing scope can return `403` with `insufficient_scope` per RFC 6750. For sensitive resources, use **404 for both non-existent and invisible resources** to limit information leaks. Keep policy consistent across endpoints, response timing, and bodies; never disclose `actualTenantId`, owner names, or internal details to unauthorized callers.

Example:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

Use RFC 9457 Problem Details for structured errors and correlation/request IDs for internal lookup. Never echo full token payloads or sensitive DB constraint details.

## 5. Correct Verification Flow: From Token to Record

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Security filter
    participant S as OrderService
    participant M as Membership DB
    participant O as Orders DB
    C->>F: GET /tenants/A/orders/A-101 + Bearer
    F->>F: Verify signature, iss, aud, exp, and scope
    alt Invalid token or missing scope
        F-->>C: 401 or 403
    else Valid token, right scope
        F->>S: Principal + tenant A + order A-101
        S->>M: Map iss/sub to user; check ACTIVE membership(A, user)
        alt No membership
            S-->>C: 404
        else ACTIVE
            S->>O: SELECT id WHERE id=A-101 AND tenant=A AND owner=user
            alt No authorized row
                O-->>S: Empty
                S-->>C: 404
            else Valid row
                O-->>S: Order
                S-->>C: 200 + OrderDTO
            end
        end
    end
~~~

**Owner-only** query:

~~~sql
SELECT id, tenant_id, owner_user_id, status, note
FROM orders
WHERE id = :orderId
  AND tenant_id = :validatedTenantId
  AND owner_user_id = :authenticatedUserId;
~~~

Both `:validatedTenantId` and `:authenticatedUserId` are verified/bound by the server, never taken from the body. Use prepared parameters; never concatenate SQL strings.

Mistake:

~~~java
// WRONG: knowing a UUID is not access permission.
OrderEntity order = repo.findById(orderId).orElseThrow();
return mapper.toView(order);
~~~

Even with an `if` checking owner after reading, unscoped queries are easily misused in new branches, caches, mappings, or logging. Best practice puts tenant/owner predicates directly in the repository and checks membership in the service.

### 5.1. Lists and Pagination

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :validatedTenantId
  AND owner_user_id = :authenticatedUserId
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

**Filter permissions before `LIMIT/OFFSET` or cursors**, otherwise pages may appear oddly sparse, leak unauthorized total counts, or expose cross-tenant pagination metadata. `COUNT(*)`, search, sorting, exports, and aggregations must share the same policy. For client-supplied cursors, bind cursors to tenant/filter/caller (e.g., signed state or server-side verification) so a Tenant A cursor cannot be carried into Tenant B.

## 6. Java/Spring Security: Verifying Access Tokens and Scopes

Example for Spring Boot 3.x, Spring Security 6.x, Java 17+ with `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-web`, and `spring-boot-starter-data-jpa`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurity {
    static final String ISSUER = "https://login.example.test";
    static final String AUDIENCE = "shop-api";

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            // Appropriate only for stateless APIs authenticating via Bearer header,
            // not using browser cookies to authenticate requests.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tenants/*/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/tenants/*/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.PATCH, "/api/tenants/*/orders/*")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://login.example.test/.well-known/jwks.json")
            .build();

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience() != null && jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error(
                    "invalid_token", "Wrong audience", null));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audience));
        return decoder;
    }
}
~~~

The API verifies signature via trusted JWKS, issuer, expiry, and audience. Spring Security maps standard scopes to `SCOPE_...` authorities. When providers use custom scope/permission claims, configure an explicit converter. A valid JWT **is not enough**: SecurityFilterChain only checks operation permission; business layers must verify membership and ownership. Never use OIDC ID tokens with a web-client audience as API bearer tokens. For opaque access tokens, use authenticated introspection against the Authorization Server and check audience/permissions per provider contract.

`csrf.disable()` applies only to this stateless bearer API example that does not rely on automatic cookie credentials. If a web app uses session cookies, maintain dedicated CSRF protection. Production also requires HTTPS, restricting allowed JWT algorithms, key rotation, and never logging tokens.

## 7. Java/Spring Data JPA: Tenant + Owner in Repositories

### 7.1. Identity and Tenant Access

Assume `UserEntity` has `id`, `issuer`, `subject`; `TenantMembershipEntity` has `tenantId`, `userId`, `active`, `role`; `OrderEntity` has `id`, `tenantId`, `ownerUserId`, and `status`. These example classes mirror the schema above; concrete entity annotations and primary keys must be completed in the project.

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface UserRepository extends JpaRepository<UserEntity, UUID> {
    Optional<UserEntity> findByIssuerAndSubject(String issuer, String subject);
}

interface MembershipRepository
        extends JpaRepository<TenantMembershipEntity, MembershipKey> {
    boolean existsByTenantIdAndUserIdAndActiveTrue(
        UUID tenantId, UUID userId);
}

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByIdAndTenantIdAndOwnerUserId(
        UUID orderId, UUID tenantId, UUID ownerUserId);
}
~~~

`MembershipKey` is a composite tenant + user key mapped with `@EmbeddedId` or `@IdClass`. If the entity stores `status=ACTIVE` instead of boolean `active`, change the method to `existsByTenantIdAndUserIdAndStatus(tenantId, userId, ACTIVE)`. Never keep two conflicting status definitions in real code.

Owner-only service:

~~~java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

record OrderView(UUID id, UUID tenantId, String status) {}

@Service
class OrderService {
    private final UserRepository users;
    private final MembershipRepository memberships;
    private final OrderRepository orders;

    OrderService(UserRepository users,
                 MembershipRepository memberships,
                 OrderRepository orders) {
        this.users = users;
        this.memberships = memberships;
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderView getOwned(Jwt jwt, UUID tenantId, UUID orderId) {
        // Jwt has already passed Resource Server's JwtDecoder.
        UUID userId = users
            .findByIssuerAndSubject(
                jwt.getIssuer().toString(),
                jwt.getSubject())
            .map(UserEntity::getId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        if (!memberships.existsByTenantIdAndUserIdAndActiveTrue(
                tenantId, userId)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }

        OrderEntity order = orders
            .findByIdAndTenantIdAndOwnerUserId(orderId, tenantId, userId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new OrderView(order.getId(), order.getTenantId(),
            order.getStatus());
    }
}
~~~

Controller:

~~~java
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderView get(@PathVariable UUID tenantId,
                  @PathVariable UUID orderId,
                  @AuthenticationPrincipal Jwt jwt) {
        return service.getOwned(jwt, tenantId, orderId);
    }
}
~~~

Missing user/tenant/order records all return 404 under the hiding policy. If a token belongs to a service account without a user mapping, owner-only endpoints must reject it per the designed principal rules; separate service-to-service endpoints can be created with explicit roles and auditing.

### 7.2. Tenant Admins Need Separate Policies

If `TENANT_ADMIN` has `orders.read.any` permission in Tenant A, the service must read the **role at `membership(A, userId)`** and then select `findByIdAndTenantId(orderId, A)`. Regular members still go through `findByIdAndTenantIdAndOwnerUserId`. Never write `if (isAdmin) repo.findById(id)` because an admin in A remains isolated from B. Reading roles from JWT claims can supplement this, provided the claim is verified for the exact tenant and fresh enough under revocation policies. `@PreAuthorize` helps organize method authorization, yet scope-only expressions never replace per-object policies.

### 7.3. Creating Resources: Server Assigns Tenant and Owner

~~~http
POST /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer example-access-token
Content-Type: application/json

{
  "sku": "BOOK-001",
  "quantity": 2
}
~~~

The DTO exposes only client-controllable fields:

~~~java
record CreateOrderRequest(String sku, int quantity) {}
~~~

After checking `orders.write` and membership for the URI's tenant, the service creates `OrderEntity` and **assigns `tenantId` and `ownerUserId` from the verified context**. Avoid binding whole JPA entities from JSON, or clients can inject `ownerUserId`, `tenantId`, `role`, or privileged states (mass assignment). You can configure JSON/schema validation to reject undeclared fields with 400; if extra fields are ignored, never use them in authorization decisions.

Creating orders on someone else's behalf requires a dedicated **delegated creation** workflow with explicit permissions, verification that the target subject belongs to the same tenant, and auditing of both actor and subject. Never allow arbitrary owner/tenant updates via PATCH.

~~~http
HTTP/1.1 201 Created
Location: /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/33333333-3333-4333-8333-333333333333
Content-Type: application/json

{
  "id": "33333333-3333-4333-8333-333333333333",
  "status": "NEW"
}
~~~

### 7.4. Updates and Deletes: Predicates Directly in DML

Error-prone pattern:

~~~java
// WRONG: updates by ID while forgetting tenant/owner.
OrderEntity order = repo.findById(orderId).orElseThrow();
order.setNote(request.note());
repo.save(order);
~~~

Verify membership first and run a tenant + owner-scoped `UPDATE`, checking affected rows:

~~~java
import java.util.UUID;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;

interface OrderWriteRepository extends JpaRepository<OrderEntity, UUID> {
    @Modifying(clearAutomatically = true, flushAutomatically = true)
    @Query("""
        update OrderEntity o
           set o.note = :note
         where o.id = :orderId
           and o.tenantId = :tenantId
           and o.ownerUserId = :userId
        """)
    int updateOwnedNote(
        @Param("orderId") UUID orderId,
        @Param("tenantId") UUID tenantId,
        @Param("userId") UUID userId,
        @Param("note") String note
    );
}
~~~

The service runs inside `@Transactional`: map identity and membership; check `orders.write`; invoke update; if affected rows = 0, return 404/403 per policy without querying another tenant's order to craft a detailed error. Deletion requires `orders.delete` or a dedicated policy, matching tenant/owner, and state rules (e.g., disallow deleting paid orders).

**TOCTOU and concurrency:** Membership/ownership can change between service check and write; consider locks, transaction isolation, checking membership within the same DML, or RLS if actions need immediate revocation guarantees. To prevent two clients from overwriting each other, use optimistic locking (`@Version`) or `ETag/If-Match`. Bulk JPQL updates **do not automatically apply `@Version`** like entity updates; when needed, include version in the predicate and increment it explicitly, returning 412 for stale `If-Match`.

Cross-tenant transfers usually require a dedicated workflow verifying permissions in both source and target tenants; avoid updating `tenant_id` directly. When using `Idempotency-Key` on POST, scope idempotency storage/cache by tenant + caller + request fingerprint so two tenants never receive each other's responses for the same client-chosen key.

## 8. PostgreSQL RLS as a Second Line of Defense

In shared databases, PostgreSQL **Row-Level Security** (RLS) restricts rows by tenant at the DB layer, reducing the risk of a query missing `WHERE tenant_id` returning out-of-scope rows.

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
);

ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

After verifying the request's tenant, the application sets tenant context **inside the same transaction before any query**:

~~~sql
SELECT set_config('app.tenant_id', :validatedTenantUuidText, true);
~~~

The parameter must be bound from the membership-verified tenant. `true` scopes the setting to the current transaction, curbing tenant leaks across pooled connections. If tenant context is missing, comparing against NULL matches zero rows. With Spring, align transaction boundaries so `set_config` and real queries run on **the same connection in the same transaction**; testing connection reuse is essential.

This sample RLS limits only tenant, **not** owner, scopes, or tenant admin roles. RLS also depends on DB role privileges: superusers and roles with `BYPASSRLS` bypass policies; table owners bypass by default unless `FORCE ROW LEVEL SECURITY` is set (which still does not override higher bypass privileges). Never give the application DB role privileges that bypass RLS. Never let clients run arbitrary SQL setting `app.tenant_id`; always prevent SQL injection, follow least privilege, and monitor privileged DB actions.

Database-per-tenant or schema-per-tenant layouts offer different physical isolation yet still require authentication, authorization, safe tenant routing, migrations, and secure backups. Never treat separate databases as an excuse to drop API ownership checks.

## 9. Commonly Overlooked Tenant Leak Paths

| Surface | Real-world bug | Protection |
|---|---|---|
| List/search/filter/count | Detail query filters tenant, count query forgets | Share the same tenant + permission predicate across list, total, and aggregates |
| Pagination/cursor | Filtering after LIMIT or using Tenant A's cursor in B | Filter before paging; bind cursor to tenant/filter/caller |
| Nested resources | Fetching B's `attachmentId` via A's order URL | JOIN verifying tenant on both parent and child; check parent permissions |
| Cache/Redis/CDN | Key `orders:page:1` shared across tenants | Include tenant, permission class, and actor for private data; set proper cache headers |
| Object storage | Generating presigned URL before checking owner | Verify order/tenant/owner first, then issue short-TTL URL |
| Background jobs/queues | Worker lacks HTTP principal and reuses stale tenant context | Messages carry trusted tenant context; authorized service identity; set/clear per job |
| Exports/reports | CSV/PDF aggregates data system-wide | Job/query and download path share tenant/actor policy |
| Search index | Index returns B's hits on A's query | Tenant filter in search plus permission recheck when loading details |
| Imports/webhooks | Integration picks the wrong tenant | Bind subscriptions/credentials to tenant; verify webhooks and source mapping |
| Admin/support | Global `ADMIN` accidentally drops tenant predicate | Dedicated privileged routes, policies, audits, target-tenant limits |
| Batch update/delete | `WHERE status='NEW'` modifies all tenants | Always bind tenant and permissions; check affected-row count |
| Logs/traces | Logs tokens, PII, or other tenants' data | Never log tokens; audit actor, tenant, action, resource with restricted log access |
| Async/thread pools | Stale ThreadLocal retains previous request's tenant | Set/clear in `try/finally`, test context propagation |
| GraphQL/batch loaders | Resolver calls bare `findById` | Enforce tenant policy in every resolver/batch lookup |

Safe JOIN example when fetching order items:

~~~sql
SELECT i.id, i.sku, i.quantity
FROM order_items i
JOIN orders o
  ON o.id = i.order_id
 AND o.tenant_id = i.tenant_id
WHERE o.id = :orderId
  AND o.tenant_id = :tenantId
  AND o.owner_user_id = :userId;
~~~

Never use `itemId` alone to bypass order permissions. Caches and exports are especially risky because an initial request may be valid, then reused after the user switches tenants or loses membership. Authorization must follow **data results** all the way to delivery, not only at task initiation.

## 10. Testing Security and HTTP Behavior

### 10.1. Minimum Dataset

| Tenant | User | Membership | Order |
|---|---|---|---|
| A | An (`alice-sub`) | ACTIVE MEMBER | A1 (owner An) |
| A | Binh (`bob-sub`) | ACTIVE MEMBER | A2 (owner Binh) |
| B | Chi (`charlie-sub`) | ACTIVE MEMBER | B1 (owner Chi) |
| B | An | No membership | Cannot read B1 |

Include users belonging to both A/B while owning only certain records, an admin in A who is a member in B, a SUSPENDED membership, and a service principal. Every test must inspect **both HTTP response and DB state** after unauthorized requests, not only status codes.

### 10.2. MockMvc Testing Membership and Ownership Logic

With `spring-security-test`, `jwt()` creates a test principal to test filter scopes and service logic. Assume fixtures populate `tenantA`, `tenantB`, `orderA1`, `orderA2`, and user `alice-sub`:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderIsolationTest {
    @Autowired MockMvc mvc;

    @Test
    void missingTokenReturns401() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}", tenantA, orderA1))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void cannotReadAnotherOwnerInSameTenant() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}", tenantA, orderA2)
            .with(jwt()
                .jwt(j -> j.issuer("https://login.example.test")
                           .subject("alice-sub"))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void cannotReadUsingAnotherTenantPath() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}", tenantB, orderA1)
            .with(jwt()
                .jwt(j -> j.issuer("https://login.example.test")
                           .subject("alice-sub"))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void missingScopeReturns403() throws Exception {
        mvc.perform(get("/api/tenants/{t}/orders/{o}", tenantA, orderA1)
            .with(jwt()
                .jwt(j -> j.issuer("https://login.example.test")
                           .subject("alice-sub"))
                .authorities(new SimpleGrantedAuthority("SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }
}
~~~

`tenantA`, `tenantB`, `orderA1`, and `orderA2` are fixture variables initialized via setup or `@Sql` in a full test suite. `jwt()` **skips real JWT decoding and signature validation**: to test issuer, audience, expiry, signature, and key rotation, sign JWTs with test keys against a test JWKS server and send `Authorization: Bearer` headers through the real decoder.

### 10.3. Integration Test Matrix

| Scenario | Expected |
|---|---|
| Valid token, right scope, ACTIVE A, An reads A1 | 200, proper DTO |
| An reads Binh's A2 in A | 404, owner undisclosed |
| An requests B1 in B without B membership | 404, B not queried/returned |
| User has A+B membership but is not owner of B1 | Still 404 for B1 |
| Wrong issuer/audience, expired, bad signature | 401 |
| Valid token missing `orders.read` | 403 |
| Membership SUSPENDED or LEFT | Denied per revocation SLA |
| GET list + filter/sort/cursor/count | Zero orders/totals from other users/tenants |
| POST sending spoofed `tenantId`/`ownerId` | Cannot create records under spoofed privileges |
| PATCH/DELETE order B1 via tenant A | Zero rows modified/deleted |
| Tenant A admin reads Binh's order (if policy permits) | 200 in A; does not become admin in B |
| GET attachment B via parent A URL | 403/404 per policy; no file |
| Cache warmed by another user/tenant | Private data never reused |
| Tenant A export/job | File and download URL belong solely to A |
| RLS across connection pool and multiple transactions | Zero tenant context leakage across uses |

When using PostgreSQL RLS, run integration tests against real PostgreSQL via Testcontainers instead of H2 because policies and session settings differ. Add concurrency tests: membership revoked during update, ownership transferred concurrently with PATCH, and verify affected-row counts and transaction semantics match system guarantees.

### 10.4. Probing Controls in Test Environments

Using An's token, swap `tenantId`, `orderId`, and both sequentially; test items/attachments in another tenant; test POST with spoofed owner/tenant fields; test PATCH after membership suspension; test list filters, sorts, totals, exports, and cursors; test caching after switching tenants. BOLA is prevented only when **zero data leaks and zero unauthorized side effects occur**, even if error codes vary per contract.

## 11. Practice Exercises

### Exercise 1 — Identifying a BOLA Vulnerability

An API currently implements:

~~~java
@GetMapping("/orders/{orderId}")
OrderEntity get(@PathVariable UUID orderId) {
    return orderRepository.findById(orderId).orElseThrow();
}
~~~

Change the URI to `/api/tenants/{tenantId}/orders/{orderId}`, extract the trusted principal from the Resource Server, verify ACTIVE membership, and query with all three predicates `orderId + tenantId + authenticatedUserId`. Design at least six tests covering right owner, wrong owner in same tenant, other tenant, wrong-audience token, missing scope, and suspended membership.

**Acceptance criteria:** No tenantless `findById` path remains in controller/service; user ID is never read from query/body; tests catch cross-tenant/owner reads.

### Exercise 2 — Tenant Admin Scoped to One Tenant

An has `TENANT_ADMIN` in Tenant A and `MEMBER` in Tenant B. An tries to read Binh's order A2 and Chi's order B1. Build an `orders.read.any` policy tied to tenant membership; describe separate queries for admins and members. If An's admin role in A is revoked while the access token remains unexpired, how can the system honor revocation within one minute?

**Hint:** Evaluate policies/roles on the target tenant; use the membership source of truth or permission caches with appropriate TTL/invalidation. Tenant B never inherits admin privileges from A.

### Exercise 3 — Concurrent PATCH

A service loads an order via `findById`, checks `owner` in Java, and calls `save`. Simultaneously, another thread transfers ownership. Write an update statement with `WHERE id, tenant_id, owner_user_id, status='NEW'` and `version` if needed. Check affected-row count; specify HTTP status codes for 0 rows or stale `If-Match`. Design a two-thread test proving no resource outside the caller's ownership at write time gets modified.

**Acceptance criteria:** No bare-ID UPDATE remains; membership and edit permissions are verified; consistent handling exists when data changes concurrently.

### Exercise 4 — Auditing the Full Tenant Surface

A system filters tenant in GET detail, but `GET /orders?status=NEW` omits tenant; Redis cache key is `orders:page:1`; the CSV export worker runs with no SecurityContext. Propose fixes for the query, cache key, job payload, permission verification, and at least three tests ensuring results belong only to the authorized tenant/owner. Discuss what happens if a user switches tenants before downloading the CSV.

**Acceptance criteria:** Queries/counts, caches, and export files share the tenant policy; jobs carry server-verified context; stale context from prior tasks is never reused.

### Exercise 5 — RLS as a Second Line of Defense

Enable RLS on `orders`, set `app.tenant_id` in transaction A, and run `SELECT * FROM orders` without a WHERE clause. End the transaction and reuse the connection for transaction B. Also test missing tenant context and a `BYPASSRLS` role. Record results and explain why membership/ownership checks in the service remain necessary.

**Acceptance criteria:** RLS returns only rows for the configured tenant; missing context fails closed; privileged-role limits and missing owner policies are identified.

## 12. Self-Check Questions and References

1. **Does having `orders.read` allow viewing every order?** No; membership, tenant, and object permissions still apply.
2. **Is the URI's tenant ID immediately trustworthy?** No; it must be bound to a verified principal and membership.
3. **Do long UUIDs replace ownership checks?** No; IDs are identifiers, not permissions.
4. **Can an admin of Tenant A read Tenant B?** No, unless through an explicitly granted, audited privileged workflow.
5. **Does RLS enforce ownership automatically?** Not with a tenant-only policy; services or additional DB policies must enforce ownership.
6. **Do tests using `jwt()` verify JWT signatures?** No; use decoder/JWKS tests with real Bearer tokens.
7. **Why must queries filter before `LIMIT`?** So pagination, totals, and results are unaffected by unauthorized rows.
8. **How do you catch unauthorized updates?** Inspect affected-row counts, DB state, and tenant/owner predicates in DML, not HTTP status alone.

References:

- **OWASP API Security Top 10 2023 — API1 Broken Object Level Authorization:** https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- **OWASP API Security Top 10 2023 — API5 Broken Function Level Authorization:** https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/
- **OWASP Authorization Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OAuth 2.0 Bearer Token Usage, RFC 6750:** https://www.rfc-editor.org/rfc/rfc6750
- **Problem Details for HTTP APIs, RFC 9457:** https://www.rfc-editor.org/rfc/rfc9457
- **PostgreSQL Row-Level Security:** https://www.postgresql.org/docs/current/ddl-rowsecurity.html
- **Spring Security Resource Server:** https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html

**Remember:** Tenant isolation is an end-to-end invariant spanning access tokens, memberships, HTTP routes, services, SQL, caches, background processing, and exported files; ownership verification is a **per-resource** decision. To stop BOLA, every read/write path must prove the caller holds permissions in both the right tenant and the right object.
