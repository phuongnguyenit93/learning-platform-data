# Permissions by Operation, Role, Scope, and Attribute

## 1. Asking the Right Authorization Question in a REST API

A valid JWT does not mean the caller can view another tenant's order, modify prices, or cancel a shipped order. **Authentication** verifies identity; **authorization** decides permissions.

In the **INTEGRATION_API_REST** module, authorization must align with resources/URIs, HTTP methods/status codes, OpenAPI, pagination, caching, idempotency, and tests: **Who can do what on which resource, and when?**

OmniOrder serves multiple tenants: buyers view their own orders, support agents view assigned orders, and administrators manage orders within a tenant. Knowing an ID does not grant access.

After this lesson, learners should be able to:

1. Distinguish **action-based permissions**, **roles (RBAC)**, **OAuth2 scopes**, **attribute-based rules (ABAC)**, and owner/member relationships (ReBAC).
2. Build a **permission matrix** by resource, method, data, and business state; choose a **deny by default** and least-privilege policy.
3. Design authorization enforcement points in the gateway, Spring Security, services, and data queries; prevent **BOLA/IDOR**, **BFLA**, and over-posting.
4. Return semantic HTTP **401/403/404/409/412** responses without leaking unauthorized information.
5. Test authorization across multiple identities, tenants, resources, attributes, and update timings.

> **Principle:** Having a scope to invoke an **operation type** is not enough to prove permission to act on a **specific resource**. The server must check **both action and object/attributes** at the exact time of execution.

## 2. A Testable Permission Matrix

Design resources around behavior instead of attaching every permission to an **ADMIN** label:

| HTTP operation | Business permission | Additional conditions |
|---|---|---|
| **GET /api/orders** | orders.read | Return only visible orders; filter tenant/owner/assignment in the query |
| **GET /api/orders/{id}** | orders.read | Order belongs to an allowed tenant and valid owner/assignee/manager |
| **POST /api/orders** | orders.create | Customer is within caller's scope; price/tenant are determined by the server |
| **PATCH /api/orders/{id}** | orders.update | Only allowed fields can be edited, in valid state and version |
| **POST /api/orders/{id}/cancellations** | orders.cancel | Order not shipped yet, within deadline, caller has appropriate relationship |
| **GET /api/orders/{id}/audit-events** | orders.audit.read | Audit role, valid purpose, and allowed tenant |

The paths in the table are an **illustrative contract**. Modeling order cancellation as a cancellation resource is one option; another transition model can be used as long as HTTP method semantics and business conditions remain clear. **Do not use GET to cancel an order**: GET must be safe.

A request is allowed when **all** relevant conditions are satisfied:

~~~text
allow =
    authenticated_subject
    AND requested_action_is_granted
    AND resource_is_in_allowed_tenant
    AND required_relationship_is_true
    AND resource_state_allows_action
    AND policy_context_is_valid
~~~

This is an **illustrative model**, not a replacement for complex policies; transparent exception branches must be defined (for example, on-shift support staff, controlled emergency access). The fundamental rule remains **missing data required for an authorization check → deny**, never fail open to allow.

### 2.1. HTTP Contract: Authorization Is Not an Input Error

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

If the token is valid and the order is within the allowed scope:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"11111111-1111-4111-8111-111111111111","status":"CONFIRMED","totalAmount":350000}
~~~

If the caller is not allowed to see the order, the API can return **403 Forbidden** or **404 Not Found** depending on the resource-existence hiding policy; it must be **consistent** so it does not become an ID enumeration oracle.

## 3. How Do Permission, Role, Scope, Attribute, and Relationship Differ?

| Concept | Question answered | Example |
|---|---|---|
| **Permission** | What *action* is allowed? | orders.read, orders.cancel |
| **Role / RBAC** | Which group of permissions is assigned to the user? | BUYER, SUPPORT_AGENT, TENANT_MANAGER |
| **OAuth2 scope** | Which API capability class was the access token issued for? | orders.read, orders.write |
| **Resource attribute / ABAC** | Are attribute conditions satisfied? | order.tenantId, order.status, amount, caller.department |
| **Relationship / ReBAC** | What relationship does the caller have with the resource? | order.owner, team member, assigned agent |
| **Policy context** | In what context is the request happening? | Within cancellation window, strong MFA, delegated session |

### 3.1. Permission Is the Unit of Behavior Expression

The permission **orders.read** is clearer than **CAN_USE_ORDERS**; **orders.cancel** differs from **orders.update** because cancellation carries higher risk than editing notes. Every permission needs a clear action/resource, scope (tenant/field), owner, and policy tests.

Do not let **route naming** decide permissions mechanically. **GET /orders/{id}/audit-events** should not be granted by default to anyone with orders.read. **POST /orders/{id}/cancellations** requires cancel permission even though the URL is nested under orders.

### 3.2. Role-Based Access Control (RBAC)

RBAC groups permissions into roles:

~~~text
BUYER          -> orders.create, orders.read (own orders)
SUPPORT_AGENT  -> orders.read (assigned orders)
TENANT_MANAGER -> orders.read, orders.update, orders.cancel (within tenant)
AUDITOR        -> orders.audit.read (per audit policy)
~~~

**A role does not inherently determine object scope.** A TENANT_MANAGER in A cannot view tenant B; with multiple roles, the tenant bound to each role must be determined.

RBAC can cause **role explosion** if roles are created for every state/region; use ABAC/relationships for record-level conditions.

### 3.3. OAuth2 Access Token Scope

In OAuth2, **scope represents the capability granted to the client/token by the authorization server**, not automatically all permissions of the user on every object. The resource server must still verify:

1. **Valid token:** signature (or introspection depending on token type), issuer, expiration/not-before as configured.
2. **Correct audience/resource server:** a token issued for API A must not be accepted by API B.
3. **Correct client/subject/tenant context** per business policy.
4. **Scope matches the operation**, followed by object-level/attribute policy checks.

For example, a valid access token with **scope=orders.read** must still be blocked when requesting **GET /api/orders/ord-of-other-tenant**. Nor should OAuth2 scopes be equated with internal role strings: **Spring Security by default typically maps scope/scp to authorities formatted as SCOPE_...**, whereas custom roles/permissions must be explicitly declared and mapped with verification.

**An ID token is not an access token for a REST API**, and user claims must not be taken from a client-crafted JWT or trusted from an X-Role header as proof of authorization. When using opaque tokens, verify via a trusted introspection mechanism rather than guessing scopes from strings.

### 3.4. Attribute-Based and Relationship-Based Access

For example, **orders.cancel** is only allowed if:

~~~text
caller.tenant == order.tenant
AND (caller.subject == order.owner
     OR caller is assigned support manager)
AND order.status IN {CREATED, CONFIRMED}
AND current_time <= order.cancellation_deadline
AND caller has permission orders.cancel
~~~

The state/deadline part is a **business condition**; scope/role is an **authorization condition**. They can be combined in the same decision, but errors must be reported semantically: if the caller lacks permission, prioritize denying with **403/404** before revealing what state the order is in; when allowed to view but the state does not permit cancellation, typically use **409 Conflict**.

ReBAC is useful when permissions come from owner, member, assignee, or folder/project sharing relationships. Those relationships must be fetched from a **trusted source of truth**, never trusting a self-declared ownerId in the request body.

## 4. Authorization Enforcement Architecture: PEP, PDP, PIP

A good policy separates **decision** from **enforcement** to avoid scattered checks:

~~~mermaid
flowchart LR
    C[Client] --> G[Gateway / AuthN]
    G --> P[PEP: Spring Security / service]
    P --> D[PDP: evaluate policy]
    D --> I[PIP: identity, tenant, membership, order state]
    D -->|Allow| B[Business transaction]
    D -->|Deny| E[403/404 response]
~~~

- **PEP (Policy Enforcement Point):** the point that intercepts and enforces decisions, such as filters, method interceptors, and use cases/repositories.
- **PDP (Policy Decision Point):** computes allow/deny from action, resource, subject, and context; can be domain logic, a policy library, or a policy service.
- **PIP (Policy Information Point):** supplies verified attributes: tenant membership, owner, state, transaction type, deadline.
- **PAP/administration:** manages policies, owners, versions, reviews, and change audits.

Small applications can use Spring Security + an authorization service. With a remote PDP, **timeouts, cache TTL, and fail closed** are required; never allow writes when the PDP is unresponsive.

### 4.1. Defense in Depth, with a Single Source of Truth for Decisions

| Layer | Appropriate checks | Must not replace |
|---|---|---|
| **Gateway/WAF** | TLS, rate limiting, preliminary token checks, routing | Object-level ACL and business logic |
| **Spring Security filter** | Authentication, audience/scope, and route-level guards | Tenant/owner of individual orders |
| **Controller boundary** | DTO validation, HTTP mapping, permission type | Domain invariants or SQL tenant filters |
| **Application service** | Object/action authorization, workflow | Database transactions/concurrency |
| **Repository/database** | Tenant predicates, row ownership, unique/FK, RLS if used | Principal validation and policy review |

Avoid **TOCTOU**: checking permissions on stale state and writing after owner/status has changed. Use transactions, optimistic versioning, locks, or conditional SQL appropriately.

### 4.2. Default Deny and Least Privilege

**Deny by default**; minimal scopes/roles per tenant. Emergency access must be granted temporarily, audited with purpose, approved, and revoked.

A permission may apply per field: support can edit the shipping address before dispatch, **not** totalAmount or merchantId. **Field-level authorization** differs from validation: a field with a valid Java type can still be forbidden to modify.

## 5. Spring Security: Route Scopes, Data Permissions in Use Cases

### 5.1. Resource Server Verifies Access Tokens Before Reaching Controllers

In a Spring Boot application using **Spring MVC and Spring Security OAuth2 Resource Server**, guards by HTTP method/path can be configured as follows:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Only when the API is pure bearer token, not using cookies/sessions
            // for browser authentication:
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                // Specific routes must precede general routes.
                .requestMatchers(HttpMethod.GET,
                        "/api/orders/*/audit-events")
                    .hasAuthority("SCOPE_orders.audit.read")
                .requestMatchers(HttpMethod.POST,
                        "/api/orders/*/cancellations")
                    .hasAuthority("SCOPE_orders.cancel")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.create")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.update")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Technical notes:**

- Requires **spring-boot-starter-security** and **spring-boot-starter-oauth2-resource-server** dependencies, along with an appropriate JwtDecoder/issuer and audience validator. A SecurityFilterChain bean alone does not configure the token verification source.
- **Matcher order matters**: if GET /api/orders/** comes before GET /api/orders/*/audit-events, users with orders.read could reach the audit endpoint without audit permission.
- With standard converter configuration, JWT **scope/scp** is mapped to **SCOPE_orders.read**. If the authorization server emits a different claim, configure JwtAuthenticationConverter rather than assuming hasAuthority understands it automatically.
- **Do not automatically trust an admin role in a token** as cross-tenant permission. If the system needs roles, hasRole("TENANT_MANAGER") can be used once mapped to ROLE_TENANT_MANAGER, with tenant scope checked separately.
- Disabling CSRF is only appropriate when the API authenticates via bearer headers and **does not rely on automatically sent cookies**. For browser/cookie sessions, design CSRF protection suited to that model.
- If actuator, OpenAPI UI, or health routes exist, **intentionally** declare their corresponding permissions; default denyAll prevents new endpoints from being exposed unintentionally.

### 5.2. From Jwt to a Trusted Actor

Controllers can receive the principal already verified by Spring Security:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import java.util.UUID;

record Actor(String subject, String tenantId) {}
record OrderView(UUID id, String status, long totalAmount) {}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrderQueryService queries;

    OrdersController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = verifiedActor(jwt);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(queries.findVisible(id, actor));
    }

    private Actor verifiedActor(Jwt jwt) {
        String subject = jwt.getSubject();
        String tenant = jwt.getClaimAsString("tenant_id");
        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new org.springframework.security.access.AccessDeniedException(
                "Missing required authorization context");
        }
        return new Actor(subject, tenant);
    }
}
~~~

This is a **fragment** for an application with configured JWT authentication; never invoke the controller directly with an unverified JWT. **The tenant_id claim can only be trusted if the issuer/audience/claim contract is trusted**; for accounts with access across multiple tenants, verify membership and the active tenant in the system. Do not read tenant from request query/body to populate Actor.

If the token lacks a valid tenant per policy, deny; do not fall back to a default tenant or infer the tenant from the order ID. For service-to-service tokens, subject may represent an application rather than a user: policy must explicitly define delegated user, client identity, purpose, and delegated permissions.

### 5.3. Preventing BOLA with Data-Filtering Queries

A use case for reading **an owner's order** can enforce the permission condition directly in the repository:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

interface OrderRepository {
    // Query must filter id, tenant_id, owner_subject simultaneously.
    java.util.Optional<OrderRecord> findByIdAndTenantIdAndOwnerSubject(
            UUID id, String tenantId, String ownerSubject);
}

@Service
class OrderQueryService {
    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView findVisible(UUID id, Actor actor) {
        OrderRecord order = repository
            .findByIdAndTenantIdAndOwnerSubject(
                id, actor.tenantId(), actor.subject())
            .orElseThrow(OrderNotVisibleException::new);
        return new OrderView(
            order.getId(), order.getStatus(), order.getTotalAmount());
    }
}
~~~

**OrderRecord and OrderNotVisibleException are application types that must be defined.** The example only shows the **owner** branch; supporting assignees/tenant managers requires adding verified relationships or a repository query **visible to actor**. Do not remove the tenant predicate just because a user has a tenant admin role. When no visible record is found, map to **404** per policy; scope checks can return **403** before querying.

**Filtering by tenant in SQL** reduces entity exposure and ensures properly scoped pagination. Test actual queries for each relationship; repository method names alone do not guarantee safe SQL.

### 5.4. Method Security and Object-Level Checks

**@EnableMethodSecurity** enables annotations such as **@PreAuthorize**. Example cancellation use case:

~~~java
@Service
class CancelOrderService {
    private final OrderPolicy policy;
    private final OrderRepositoryForUpdate orders;

    CancelOrderService(
            OrderPolicy policy, OrderRepositoryForUpdate orders) {
        this.policy = policy;
        this.orders = orders;
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_orders.cancel')")
    public void cancel(UUID id, Actor caller) {
        var order = orders.findByIdAndTenantForUpdate(
                id, caller.tenantId())
            .orElseThrow(OrderNotVisibleException::new);
        policy.requireCanCancel(caller, order); // tenant, owner, state
        order.cancel();                        // domain transition
    }
}
~~~

The snippet is a **fragment**: OrderPolicy, lock repository, states, and entity must be implemented. Query **findByIdAndTenantForUpdate** must filter tenant directly in SQL; **OrderPolicy checks owner/assignee relationship and cancellation conditions before revealing state**. State transitions must use optimistic/row locking or conditional writes to prevent race conditions; test with a real DB transaction.

With @PreAuthorize expressions calling an object-check bean, such as **@orderPolicy.canRead(authentication, #id)**, treat the DB lookup inside the policy as part of the performance/security design; do not run unbounded per-item queries. Note that **Spring proxy-based method security does not apply to normal self-invocation**; internal calls within the same bean may bypass the interceptor. Therefore **service policies/DB filters must not rely solely on proxy annotations**.

**Field-level update:** input DTOs accept fields like shippingAddress, excluding tenantId, totalAmount, or ownerSubject. @NotBlank validation only checks format; who can edit which field depends on policy. Avoid binding **@RequestBody directly to a JPA entity** (mass assignment/over-posting).

## 6. HTTP Status Codes, Problem Details, and Avoiding Unauthorized Information Disclosure

| Scenario | HTTP status | Explanation |
|---|---|---|
| Missing access token on protected API | **401 Unauthorized** | Authentication required; include appropriate WWW-Authenticate |
| Expired token / invalid signature/issuer/audience | **401** | Do not turn an invalid token into 403 |
| Valid token but missing scope/permission | **403 Forbidden** | Requested action not granted |
| Sufficient scope but object belongs to another tenant | **403 or 404** | Per hiding policy; do not return 200/null |
| Object does not exist | **404 Not Found** | Do not imply authorization passed just because 404 was returned |
| Caller has permission but state disallows operation | **409 Conflict** | E.g., order already shipped, cannot cancel |
| Caller has permission but If-Match does not match | **412 Precondition Failed** | Do not overwrite newer version |
| Malformed JSON or invalid field type | **400** (or 422 per contract) | Validation differs from authorization |
| Policy engine/authorization DB disconnected | **Controlled 5xx** or fail-closed | Never default to allow; do not fake 404 when data is unknown |

### 6.1. 401 Must Reflect the Authentication Challenge

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

For an invalid bearer token, the entry point may include standard protocol error codes; **do not put tokens or secret verification reasons in the response body**. A client cannot resolve a 403 by retrying the same request; for 401, token refresh should only happen via a valid, rate-limited token issuance mechanism.

### 6.2. 403/404 and Anti-Enumeration Policy

If tenant A asks for tenant B's ID, the system can mask it with 404:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No accessible order found",
  "code": "ORDER_NOT_FOUND"
}
~~~

Under **Problem Details (RFC 9457)**, **type/title/status/detail/instance** have standard semantics; **code** is an API-defined extension. Do not distinguish between messages like "order exists but you lack permission" and "ID does not exist" if the policy aims to hide existence. Beyond body/status, consider **response timing, headers, response size, caching, and logging exposure**.

However, **404 is not always better than 403**. For instance, a user already permitted to know a project exists but lacking export permission may find 403 clearer and more helpful. Choose a documented, tested policy for each resource/operation type.

### 6.3. Security Filters and Exception Advice Have Different Scopes

**Spring Security AuthenticationEntryPoint/AccessDeniedHandler** typically handle 401/403 errors before or outside controllers. **@RestControllerAdvice** is suited for mapping domain/validation errors from controllers/services, such as **OrderNotVisibleException → 404** and **OrderStateConflictException → 409**.

Do not assume a single advice catching RuntimeException standardizes all auth errors. To return **application/problem+json** for 401/403, configure the corresponding security handlers, **preserve WWW-Authenticate for 401**, use the same error taxonomy, and test actual HTTP responses.

An error response needs a **stable code** and correlation/trace identifier per policy, without exposing internal roles, other tenants, SQL, stack traces, or raw claims/tokens. **Cache-Control: no-store** is a common safe choice for sensitive responses; cache policies must account for representations and product requirements.

## 7. Authorization Must Span Lists, Caches, Updates, and Batches

### 7.1. Collection Queries: Filter at the Database, Before Pagination

For example, GET /api/orders?limit=20&cursor=... must filter by tenant and authorized relationships **before LIMIT/cursor is applied**. Fetching 20 records system-wide and then filtering in Java can yield underfilled pages, wrong total counts, or leak information about other tenants.

~~~sql
SELECT o.id, o.status, o.total_amount
FROM orders AS o
WHERE o.tenant_id = :verified_tenant
  AND (
       o.owner_subject = :verified_subject
       OR EXISTS (
           SELECT 1 FROM order_assignments AS a
           WHERE a.order_id = o.id
             AND a.agent_subject = :verified_subject
       )
  )
  AND (o.created_at, o.id) < (:cursor_time, :cursor_id)
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_limit;
~~~

This is **illustrative keyset pagination**, requiring the cursor predicate to apply only when a cursor is present; tuple comparison syntax and indexes depend on the database. For managers permitted to view all orders in a tenant, the policy branch must be added **in a controlled way** without dropping the tenant condition. Never return a global record count or a cursor that can be used to bypass ACLs.

### 7.2. ETag, 304, and Cache Sharing

GET with If-None-Match may return **304 Not Modified only after authentication, authorization verification, and selected representation determination**. If a user's permission is revoked, do not return 304 just because the ETag from a prior read matches: doing so can confirm the resource still exists and allow stale cached data to be used without authorization.

For private data, consider **Cache-Control: no-store**. When using private caches/revalidation, cache keys must depend on the right **identity/authorization dimensions** by design. **Vary: Authorization does not automatically solve all shared-cache risks**; gateway/CDN configuration, permissions, and actual cache invalidation are required.

### 7.3. PATCH, Field-Level Authorization, and Lost Updates

~~~http
PATCH /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"shippingAddress":{"city":"Hue"}}
~~~

Before applying changes, the server must check **update permission**, permission to edit **shippingAddress**, tenant/owner, and order status, then evaluate precondition/version. If the caller lacks permission to view the order, do not expose version info; if allowed but ETag mismatches, return **412**. Never let clients PATCH tenantId, ownerSubject, totalAmount, or role/permission fields just because the JSON is valid.

An authorization check before a transaction followed by an UPDATE afterward is vulnerable to races. Use row locks/optimistic versioning or **UPDATE ... WHERE tenant_id = ... AND version = ... AND status = ...**, then check the affected row count, so the decision cannot drift from write time.

### 7.4. Batch, Export, and Derived Data

For **POST /api/orders/batch-cancel** or CSV exports, do not check the endpoint scope just once: evaluate **permissions per item** and define all-or-nothing vs. partial success per contract. Asynchronous jobs must verify identity/permissions at submission time **and before exporting data or executing side effects**, especially when tokens/permissions can be revoked. Exports, notifications, search indexes, pre-signed URLs, and WebSockets must not bypass ACLs simply because they do not go through a regular GET controller.

**Authorization is a system invariant**, not just an annotation on a handler.

## 8. OpenAPI Documents Operation Permissions, Does Not Enforce Object ACLs

OpenAPI can describe OAuth2 scopes for each HTTP operation:

~~~yaml
openapi: 3.1.0
info:
  title: OmniOrder API
  version: 1.0.0
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      security:
        - ordersOAuth: [orders.read]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200': {description: Order visible to current caller}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '404': {description: Not found or hidden by access policy}
  /api/orders/{id}/cancellations:
    post:
      operationId: cancelOrder
      security:
        - ordersOAuth: [orders.cancel]
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '201': {description: Cancellation created}
        '401': {description: Authentication required}
        '403': {description: Forbidden}
        '404': {description: Order not visible}
        '409': {description: Order state does not permit cancel}
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.test/oauth2/authorize
          tokenUrl: https://identity.example.test/oauth2/token
          scopes:
            orders.read: Read orders permitted by resource policy
            orders.cancel: Request permitted order cancellations
~~~

This is an **incomplete OAS 3.1 example** that omits response bodies, media types, schemas, and headers; the authorizationCode flow only fits certain client types. Service-to-service flows may use clientCredentials or another option suited to the token issuer. **A scope in OAS does not imply all orders are readable**: tenant, owner/assignment, state, and field-level policies must be documented in business specs and enforced at runtime.

When adding a new endpoint, review **router guards, service policies, query predicates, OpenAPI security, and tests** together. A linter flagging missing security declarations helps, but does not prove enforcement or protection against IDOR/BOLA.

## 9. Testing Authorization: Proving Boundaries Cannot Be Crossed

### 9.1. Negative Test Matrix

| Subject/resource/action | Expected |
|---|---|
| No token, GET private order | **401** and valid challenge |
| Forged/expired/wrong-issuer or wrong-audience token | **401**; does not reach service |
| Has orders.read, lacks orders.cancel, calls cancel | **403** |
| Has orders.read, order belongs to another tenant | **404/403** per policy, no data leak |
| TENANT_MANAGER in A queries order in B | **Denied** |
| Owner in right tenant, valid order | **200** and body contains only allowed fields |
| Unassigned SUPPORT_AGENT | **Denied** despite valid support role |
| Has cancel permission but order already shipped | **409** after permission confirmed |
| Has update permission but edits price/owner field | **Rejected**, no changes written |
| Stale If-Match after update permission passes | **412**, newer record not lost |
| List with limit/cursor | Only authorized records, count/cursor do not leak other tenants |
| Policy dependency error or missing tenant claim | **Fail closed**, safe log/alert |
| Permission revoked then GET with old ETag | Do not return **304** if no longer authorized |
| Two concurrent updates | Check authorization + state accurately at commit time |

**BOLA** is accessing another object via ID; **BFLA** is bypassing endpoint-level permissions; **Broken Object Property Level Authorization** is unauthorized field reading/writing. Always run negative tests.

### 9.2. MockMvc with a Simulated JWT Principal

Example JUnit/Spring Security Test fragment, assuming MockMvc, OrdersController, OrderQueryService, and repository fixtures are configured; IDs match the controller's UUID type:

~~~java
UUID otherTenantOrder =
    UUID.fromString("11111111-1111-4111-8111-111111111111");

mockMvc.perform(get("/api/orders/{id}", otherTenantOrder)
        .with(jwt()
            .jwt(token -> token.subject("buyer-17")
                .claim("tenant_id", "tenant-A"))
            .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isNotFound())
    .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));

mockMvc.perform(get("/api/orders/{id}", otherTenantOrder)
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_unrelated"))))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/{id}", otherTenantOrder))
    .andExpect(status().isUnauthorized());
~~~

**Test fixtures must ensure the repository does not return order B for a tenant A Actor**; if a mocked service always throws 404, the test above does not prove the SQL tenant predicate. Add integration tests with a real DB/Testcontainers containing orders from A and B with concrete IDs/relationships to verify queries, pagination, and field serialization.

**jwt() is mock authentication**, which does not verify signatures/issuer/audience/expiry; separate JwtDecoder/integration tests are required. The test snippet is a fragment needing imports and fixtures.

### 9.3. Testing Policies as Decision Functions

A pure-logic OrderPolicy can be tested with a **decision table**:

~~~text
subject + scopes + roles + membership
        + order.tenant + order.owner + state
        -> ALLOW / DENY + internal reason code
~~~

Key cases: right permission but wrong tenant; right role but missing assignment; right owner but non-cancellable status; revoked permission; missing policy context; same-named role in another tenant; order ownership transferred mid-flight. For time-based authorization, inject a fixed Clock to test boundaries before/at/after the deadline.

Important policy failures should audit **who**, **action**, **resource type**, **outcome**, **policy version**, and correlation ID per policy, while avoiding logging PII or millions of high-cardinality per-order-ID metric labels. Manage audit retention and read permissions.

## 10. Practice Exercises

**Exercise 1 — RBAC is not enough.** A manager of tenant A has the TENANT_MANAGER role and orders.read scope, and calls GET /api/orders/{id} with an ID belonging to tenant B. Why must it be rejected? **Answer:** Roles/scopes only grant action types; ABAC must compare tenant and authorized relationships from verified data. Never return order B.

**Exercise 2 — Wrong matcher order.** Route GET /api/orders/** for orders.read is declared before GET /api/orders/*/audit-events for orders.audit.read. **Answer:** The general route can match first, opening audit access via the read scope. Move the audit matcher first and test it explicitly.

**Exercise 3 — 403 or 409?** A caller has cancel scope, but the order is already shipped; another caller lacking cancel permission also requests the same ID. **Answer:** Caller lacking permission → 403/404 per policy without revealing status; authorized caller whose state disallows cancel → 409.

**Exercise 4 — Pagination and field updates.** An API fetches 20 orders system-wide and then filters by tenant in Java; PATCH binds JSON directly to a JPA entity. **Answer:** Queries must filter permissions before pagination; use a field-allowlisted request DTO, policies, and conditional updates to prevent BOLA and over-posting.

**Exercise 5 — JWT and tests.** MockMvc with jwt() returns 200; does that prove tokens with invalid signatures are rejected? **Answer:** No. MockJwt does not verify signatures; real JwtDecoder/integration tests plus service-level scope/tenant checks are required.

**Exercise 6 — Policy unavailable.** A remote authorization service times out during order creation, and the code returns allow to avoid disruption. **Answer:** Wrong for sensitive operations; fail closed, return a safe 5xx error, retry per contract, and alert operations. Never write business data when an authorization decision is uncertain.

## 11. Checklist and Conclusion

- [ ] Does every endpoint/resource/action have a clear permission, owner, and policy?
- [ ] Are roles distinct from scopes; are token issuer/audience/signature/expiry verified?
- [ ] Default deny; least privilege; are role/tenant memberships verified?
- [ ] Do services/queries filter tenant/owner/assignment instead of checking permissions only at the gateway?
- [ ] Are field-level access, state, and version checked within the transaction?
- [ ] Are 401/403/404/409/412 semantically accurate without leaking other resources' info?
- [ ] Do pagination, cache/304, and batch/export/background jobs also enforce ACLs?
- [ ] Does OpenAPI describe scopes and errors while runtime enforces ABAC/ReBAC independently?
- [ ] Do tests cover authorized paths, wrong scopes, wrong tenants, different roles, concurrency, and policy outages?
- [ ] Is auditing purposeful, minimizing sensitive data exposure, and tracking policy changes?

**Conclusion:** **Permission** specifies the action, **role** groups capabilities, **OAuth2 scope** bounds the token; **attributes and relationships** decide whether that action can run on a **specific record**. A secure REST API needs authorization at both routes **and** services/queries, deny by default, re-checking at write time, semantic HTTP status codes, and negative tests covering every tenant, object, field, and state boundary.
