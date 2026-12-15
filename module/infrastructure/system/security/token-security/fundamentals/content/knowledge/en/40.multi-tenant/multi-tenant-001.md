# Tenant Claim and Tenant Boundary

> **Chapter:** Multi-tenant  
> **Scope:** Token security fundamentals — authentication, authorization, access token/refresh token lifecycle, and data boundaries between tenants.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a `tenant claim` represents, which sources are permitted to assert the claim, and why a claim in a JWT does not automatically grant access permissions.
2. Distinguish `tenant_id` from `sub`, `iss`, `aud`, `scope`, roles, organizations, and an identity provider's tenant ID.
3. Design **tenant boundary** enforcement rules from token validation through data queries, caching, background jobs, and service-to-service calls.
4. Identify cross-tenant access vulnerabilities, especially when an API only checks resources by ID or trusts client-supplied headers.
5. Build test cases proving that a user in tenant A cannot read, modify, or create data belonging to tenant B.

## 1. Tenant, Tenant Claim, and Tenant Boundary

In a multi-tenant SaaS application, a **tenant** is the security isolation domain of a customer or organizational unit using the system. For example, Alpha Corp and Beta Corp both use the same order management application, but their data, permissions, and operations must remain separated.

- **Tenant ID:** a stable identifier for the isolation domain, such as the UUID of an organization in the application database.
- **Tenant claim:** an attribute attached to a token or returned via token introspection by a trusted token issuer to indicate the tenant within which the token is authorized to operate; for example, `tenant_id`.
- **Tenant context:** the tenant established by the server for a request or task after authentication and applying authorization rules.
- **Tenant boundary:** the set of rules ensuring a request or task can only operate on resources belonging to the allowed tenant context.

**Authentication** answers "who or which client is calling?". **Authorization** answers "which actions are allowed?". **Tenant isolation** further requires "on which tenant's data?". All three conditions must hold.

Suppose Alice belongs to Alpha and Bob belongs to Beta. Alice having the `orders.read` permission does not mean Alice can view all orders across the entire system. Read permission must be evaluated **within tenant Alpha**, on orders belonging to Alpha, and according to the specific resource access policy.

### Trust Boundary Model

~~~mermaid
flowchart LR
    U["User / client"] --> AS["Authorization Server"]
    M["Trusted membership and policy"] --> AS
    AS -->|"Access token with tenant_id"| API["Resource Server"]
    API --> V{"Validate token + check audience, scope, tenant"}
    V -->|Valid| S["Service / authorization"]
    S --> Q["Query with tenant_id / RLS"]
    Q --> D[("Tenant data")]
    V -->|Invalid| X["Deny"]
~~~

The critical boundary lies at the **resource server** and everywhere data is accessed. A JWT signature proves that the claims came from a trusted issuer; the signature **does not prove** that the caller has permissions on every resource whose ID is passed in.

## 2. Where Does the Tenant Claim Live and What Does It Mean?

Example payload of a **JWT access token** for an order management API (illustrative only):

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1900000000,
  "nbf": 1900000000,
  "exp": 1900000900,
  "tenant_id": "9f66a815-0e25-42c7-912f-23344e58ac85",
  "scope": "orders.read orders.write"
}
~~~

| Claim or Attribute | Role | What Must Not Be Inferred |
| --- | --- | --- |
| `iss` | Identifies the issuer that issued the token | Does not mean this issuer is trusted for every API |
| `sub` | Identifies the subject (user or service principal) | Not synonymous with tenant ID |
| `aud` | Identifies the resource/API the token is intended for | Does not prove permissions on a specific tenant or order |
| `exp`, `nbf`, `iat` | Restricts the token's validity window | An unexpired token may still carry revoked permissions |
| `scope` | Expresses operation permissions granted to the token | `orders.read` is not permission to read orders of every tenant |
| `tenant_id` | Active tenant, per the system-defined convention | Only trustworthy after validating the token and claim issuance flow |
| Role/permission | Business role/permission tied to the subject and tenant | `ADMIN` of tenant A is not a system-wide admin |

**There is no universal standard requiring every JWT to contain `tenant_id`.** Claim names, formats, and semantics form a contract between the issuer and the resource server. When integrating an external Identity Provider, a `tid` claim may merely identify the Identity Provider's own directory/tenant and **is not automatically equivalent to a tenant in your SaaS**. The application must map external identities to internal tenants through trusted configuration and membership records.

With an **opaque access token**, the API does not decode the payload itself; it calls a trusted introspection mechanism (or an internal authentication service) to obtain the `active` status and corresponding tenant/scope/audience information. Whether the token is a JWT or opaque, the tenant boundary rules remain the same.

**An OpenID Connect ID token is used to confirm a login session to the client; it must not be used in place of an access token to call an API.** The resource server must validate an access token issued specifically for that API.

### Who Decides the Tenant Claim?

A valid flow typically follows these steps:

1. The user authenticates successfully.
2. The server checks which tenants the user belongs to and what permissions remain valid using a trusted membership/policy source.
3. If the user belongs to multiple tenants, they select an **active tenant**; the server validates that choice before issuing an access token bound to the selected tenant.
4. The resource server validates the token and uses the verified tenant to process the request.

A tenant value in a form, query, URL, cookie, or header sent by the client is only a **selection/request** that must be matched; it must never be promoted directly into an authoritative tenant context. Never issue a claim simply by copying an `X-Tenant-ID` from the request without checking membership.

## 3. Security Invariants Across the Request

In a design where **each access token is bound to one active tenant**, let:

- `T_token`: the tenant ID extracted from a **validly verified** access token.
- `T_request`: the tenant specified in the route/header if the API accepts that field.
- `T_resource`: the tenant that actually owns the accessed data.

Minimum requirements for a valid operation:

~~~text
token is valid for the API
AND subject/client has permission to operate within T_token
AND (request does not select another tenant OR T_request == T_token)
AND T_resource == T_token
AND resource permission policy allows the action
~~~

Example:

~~~http
GET /api/tenants/alpha/orders/ord-101
Authorization: Bearer <access-token-tenant-alpha>
~~~

A request that changes the path to `/tenants/beta/orders/ord-202` must be rejected if the token remains bound to Alpha. Even when the route contains Alpha, the order query must still constrain `tenant_id = Alpha`; checking only the route and then looking up `order_id` across the entire table creates a vulnerability.

**Putting the tenant in the URL is not mandatory.** An API can use `/api/orders/{id}` and derive the tenant from the token. The critical invariant is that every operation establishes the tenant from a verified source and filters every resource by that tenant.

### Processing Sequence at the Resource Server

1. **Validate the token:** JWT signature using the configured issuer's keys, allowed algorithms, `iss`, `aud`, `exp`, and `nbf`; for opaque tokens, validate the introspection response over a trusted channel and check the `active` status.
2. **Validate claims:** `tenant_id` must be present, have the right type/format, and belong to a tenant supported by the API; tokens without an explicit tenant require a dedicated policy and must never default to the first tenant.
3. **Check authorization:** scope, role/membership of the subject **within this tenant**, resource-level permissions, and business conditions.
4. **Match request tenant:** if the URL/header/body contains a tenant, match it against the tenant context or apply an explicit tenant-switching policy.
5. **Access data scoped to the tenant:** filter at the query layer and, where appropriate, reinforce with database constraints or Row-Level Security (RLS).
6. **Preserve context across layers:** caches, messages, jobs, file/object storage, and internal services must maintain the same boundary.

Error distinction: **401** for unauthenticated/invalid tokens; **403** for a valid token lacking permission. For resources accessed by ID, **404** may be used consistently for resources not belonging to the tenant to limit leaking data existence.

## 4. Implementation Example with Java / Spring Security

Assume the resource server is configured with `oauth2ResourceServer().jwt()`, validates the issuer and **audience = orders-api** using a validator, and enables method security to check scopes. The following example illustrates the tenant-binding step of an endpoint; it does not replace the full token validation configuration.

~~~java
@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    OrderDto getOrder(
            @PathVariable UUID tenantId,
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {

        UUID tokenTenant = requireTenantId(jwt);
        if (!tokenTenant.equals(tenantId)) {
            throw new AccessDeniedException("Tenant mismatch");
        }

        // Service/repository always uses the verified tenant.
        return orderService.findByTenantIdAndId(tokenTenant, orderId)
                .orElseThrow(() ->
                    new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    private static UUID requireTenantId(Jwt jwt) {
        String raw = jwt.getClaimAsString("tenant_id");
        if (raw == null || raw.isBlank()) {
            throw new AccessDeniedException("Missing tenant_id");
        }
        try {
            return UUID.fromString(raw);
        } catch (IllegalArgumentException ex) {
            throw new AccessDeniedException("Invalid tenant_id");
        }
    }
}
~~~

The repository layer must also constrain the tenant:

~~~sql
SELECT id, tenant_id, amount, status
FROM orders
WHERE tenant_id = :tenantId
  AND id = :orderId;
~~~

Key takeaways from the example:

- `@AuthenticationPrincipal Jwt` is only safe within a pipeline that has already verified the access token's signature/issuer/audience/expiration. Decoding the Base64 payload and trusting claims is wrong.
- `@PreAuthorize` only checks a **scope**; the system must also verify that the user/service principal is granted that scope within the tenant and check permissions on individual orders when business rules require it.
- Repository methods accept the tenant from the verified token, never an arbitrary tenant from the client.
- **UPDATE/DELETE/INSERT** operations must also enforce tenant checks in write conditions/foreign keys; protecting only GET is insufficient.
- For users belonging to multiple tenants, selecting the active tenant must be verified during token issuance/exchange; never automatically grant permissions across all tenants from a generic role claim.

If the API uses a gateway, the gateway can reject invalid requests early, but **the data-handling service must still enforce the boundary**. A gateway-protected route alone does not guarantee that every downstream service accesses only the right tenant.

## 5. Enforcing Tenant Boundaries at the Data Layer

### 5.1. Preventing Cross-Tenant Access in All Operations

With shared tables, most business tables require a `tenant_id` column. When reading, updating, or deleting by ID, always include the corresponding tenant condition:

~~~sql
UPDATE orders
SET status = :newStatus
WHERE id = :orderId
  AND tenant_id = :tenantId;
~~~

For relationships between two tables, composite foreign keys can prevent linking one tenant's data to another tenant's resource:

~~~sql
-- Illustrative example for PostgreSQL.
ALTER TABLE projects
    ADD CONSTRAINT uq_projects_tenant_id_id
    UNIQUE (tenant_id, id);

ALTER TABLE orders
    ADD CONSTRAINT fk_orders_project_same_tenant
    FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id);
~~~

This model assumes `orders.tenant_id`, `orders.project_id`, and `projects.tenant_id` are already declared, and that data relationships permit such a foreign key. Additional rules must be designed if `project_id` can be `NULL`.

### 5.2. Row-Level Security as a Reinforcement Layer

With PostgreSQL, applications can use RLS to force queries to see only rows belonging to the tenant context:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_boundary ON orders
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

Inside a **transaction** handling an authenticated request, set the tenant context using a safe parameter before running business queries:

~~~sql
SELECT set_config('app.tenant_id', :verifiedTenantId, true);
~~~

The third parameter `true` scopes the setting to the current transaction. When no tenant context is set, the policy above returns no rows (fail closed). You must ensure the same transaction/connection is used throughout the operation; connection pools, asynchronous flows, and database account privileges must be configured carefully. Roles with `BYPASSRLS` or ownership privileges in certain configurations can bypass RLS; therefore, RLS must never be treated as the sole layer of defense.

RLS, tenant-filtered queries, and composite foreign keys can complement each other; architectures with separate databases or schemas per tenant also require an accurate boundary at the connection/datasource selection step.

## 6. Tenant Boundaries Do Not Stop at the Controller

| Component | Common Risk | Protection |
| --- | --- | --- |
| URL, query, header | Trusting client-supplied `tenantId` | Bind to verified token/membership |
| Repository/ORM | `findById(id)` fetches a resource from another tenant | Query by `(tenant_id, id)`; enforce composite relationships |
| Cache | Using shared key `order:{id}` or caching without tenant | Use tenant namespaces/keys and check permissions before returning data |
| File/object storage | Accessing another tenant's object key | Verify metadata tenant and signed URL scope |
| Search/index | Forgetting tenant filter in search queries | Apply tenant filters at the search layer; test exports/reports too |
| Queue/job | Message lacks tenant or worker reads forged payload tenant | Attach trusted tenant context, verify message origin, enforce permissions in consumer |
| Service-to-service | Downstream trusts `X-Tenant-ID` without authenticating caller | Use service identity, proper `aud` token, and tenant-scoped permissions; validate forwarded context |
| Log/metrics | Mixing tenant data or leaking tokens | Log tenant ID for controlled auditing; mask tokens/PII |
| Admin/support | Using "super-admin" to inadvertently bypass tenant checks | Dedicated privileged access mechanism, full audit, scoped/time-bound |

For example, even if the GET endpoint filters properly by tenant, an export job running a few minutes later can still leak data if it only stores `reportId` without storing and verifying the tenant context. Similarly, cache invalidation or search index updates must use the same tenant key as the underlying data.

At service boundaries, a user token intended for `orders-api` is not implicitly valid for `billing-api`; each resource server must validate `aud`. When delegation is required, use an appropriate token exchange/on-behalf-of mechanism while preserving the verified tenant and permissions. Operational service tokens without a user also require tenant binding or explicit privilege policies; `client_credentials` does not automatically grant permissions across all tenants.

## 7. Switching Tenants, Revoked Permissions, and Token Lifecycle

A user may belong to both Alpha and Beta. There are two common design approaches:

- **One active tenant per access token:** the user selects a tenant, the authorization server verifies membership, and issues a new access token with the corresponding `tenant_id`. This gives resource servers an unambiguous tenant context.
- **Token carrying multiple memberships:** the API may accept a client-selected tenant if it verifies the tenant is in the granted set and satisfies the corresponding permissions. This design is more complex, especially when scopes/roles differ across tenants; never use a single shared role to grant permissions uniformly across all tenants.

In the single-active-tenant model, **switching tenants is not a client-side claim modification**: a signed JWT cannot be validly modified, and an opaque token must reference the new context at the authorization server. Switching tenants should go through a token issuance flow that checks membership and session/refresh token policies.

Membership can be revoked while a JWT is still unexpired. Therefore, combine measures appropriate to the risk level: short access token TTL, protected refresh tokens with rotation, session/token revocation when needed, checking current membership for sensitive operations, or using token introspection/policy versions. When designing permission caches, account for the revocation propagation delay.

For refresh tokens, the server must bind them to the authorized subject, client, and session; never accept a new tenant parameter to issue an access token for a tenant the subject does not belong to. A locked/deleted tenant, downgraded permissions, or a user leaving an organization must be reflected at the next token issuance, even if an old refresh token still exists.

## 8. Common Design Mistakes

**Mistake 1 — IDOR/BOLA via resource ID.** The API validates the token and scope but runs `SELECT * FROM orders WHERE id = ?`. A caller only needs to know a valid ID from another tenant to read data. Fix by requiring every tenant-scoped resource query to bind `tenant_id`, checking object-level policies, and testing cross-tenant access.

**Mistake 2 — Trusting tenant from headers.** The gateway forwards `X-Tenant-ID: beta` to a service and the service uses it directly. If clients can control the header or the service does not authenticate the source, the boundary breaks. Fix by establishing context from verified identity, stripping forged client headers, using trusted internal connections, and verifying appropriate claims/delegation.

**Mistake 3 — Treating `scope`/`role` as system-wide permissions.** `ADMIN` usually means "admin in tenant A", not "admin of all tenants". Roles must be scoped, and resource servers must check both tenant and object.

**Mistake 4 — Using the Identity Provider's `tid` as the internal tenant.** One directory can contain multiple application organizations, or one organization can span multiple directories. Define explicit mappings and claim contracts.

**Mistake 5 — Protecting only read paths.** Write endpoints, bulk imports, downloads, exports, webhooks, background tasks, and file attachments are all access surfaces requiring a tenant boundary.

**Mistake 6 — Validating the JWT without checking `aud`.** An access token issued for service A is sent to service B; if B only checks the signature and `exp`, it may erroneously accept the token. Every API must verify that the token was issued for itself.

**Mistake 7 — Tenant context leaking across requests/jobs.** Storing the tenant in a global variable or `ThreadLocal` without lifecycle management can cause a subsequent request to inherit the previous tenant, especially when a thread pool reuses workers. Context must be set, propagated, and cleared per request/transaction/job scope.

## 9. Mandatory Test Suite

Set up tenants **A** and **B**, each with its own users and orders; prepare a valid access token for A.

| Test Case | Expected Result |
| --- | --- |
| Token A reads an order belonging to A, with matching scope | Succeeds per business permissions |
| Token A reads/updates/deletes an order belonging to B even when knowing its ID | Denied; no data leaked |
| Token A calls route `/tenants/B/...` | Denied due to tenant mismatch |
| Token A sends header `X-Tenant-ID: B` | Does not alter the verified tenant context |
| Token missing `tenant_id`, wrong type, or lacking permission | Denied per policy |
| Modifying payload `tenant_id` from A to B without a valid signature | Token rejected |
| Token with valid signature but wrong `aud` or expired | Token rejected |
| Token A has `orders.read` but lacks `orders.write` | Cannot update |
| Member of A has permissions revoked and attempts refresh/new token | Not re-issued A permissions; old token handled per revocation policy |
| Export report, cache, job, search query with A/B data | No B data appears in A results |
| Creating order A referencing a project belonging to B | Constraint violation or blocked at business layer |
| Internal call lacking trusted identity/tenant scope | Denied; do not infer "internal service = full access" |

Test single-item queries, paginated lists, batch operations, aggregations/statistics, exports, asynchronous processing, and admin paths. A test case with "valid token but resource ID belonging to another tenant" is especially important because it catches missing tenant checks even when JWT validation works properly.

## 10. Applied Exercise

**Scenario:** A SaaS platform has two tenants `alpha` and `beta`. Alice is an admin of `alpha`. The endpoint `GET /orders/{id}` uses `hasAuthority('SCOPE_orders.read')` but the repository calls `findById(id)`, while the `orders` table has a `tenant_id` column.

1. Explain why a request with Alice's token can still leak `beta`'s data.
2. Rewrite the repository contract to enforce passing the tenant obtained from the verified token.
3. Describe how to handle Alice switching to `beta` when she currently has no membership in that tenant.
4. Propose two API test cases and one test case for an asynchronous export job.

**Answer hint:** `orders.read` only permits the action type, not data ownership. The repository should query `findByTenantIdAndId(tenantId, id)`; the server denies the request to select `beta` if membership does not allow it and does not issue a token with `tenant_id=beta`. Tests should use real resource IDs from another tenant even with a valid-scope token, and verify that exports contain no records outside the tenant.

## Key Takeaways

- **A tenant claim is an authorization fact issued by a trusted source**, not an arbitrary parameter chosen by the client.
- **A valid token is a necessary condition**, not sufficient for resource access: you must check audience, scope/permission, active tenant, and object-level permissions.
- **The tenant boundary must exist on every data access path**, including databases, caches, files, search, queues, and downstream services.
- **Tenant switching and membership revocation are token lifecycle concerns**; they must be designed consistently with the authorization server and session policy.

### Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OWASP API Security Top 10 2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
