# Testing Cross-Tenant Access

> **Chapter:** Multi-tenant  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Trust model and secure token lifecycle; JWTs, opaque tokens, access tokens, refresh tokens; verifying claims, scopes, audiences, storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **cross-tenant access** and why it is a critical risk in multi-tenant SaaS systems.
2. Identify trusted sources of tenant context, distinguishing a tenant in a verified token from client-sent tenant inputs.
3. Design a testing matrix covering APIs, data, CRUD operations, bulk operations, search, exports, caching, and asynchronous tasks.
4. Test the combination of **subject, tenant, audience, scope, role, and resource ownership**.
5. Detect IDOR/BOLA, unauthorized tenant switching, cache leakage, connection pool contamination, and tenant mix-ups in messages/events.
6. Automate negative tests and tenant isolation tests across API, service, database, and integration flows.

## 1. What Is Cross-Tenant Access?

In a multi-tenant architecture, a single application serves multiple organizations or customers on the same platform. Each tenant has its own data space and access permissions. **Cross-tenant access** occurs when a principal belonging to tenant A can read, modify, delete, infer, or act upon resources belonging to tenant B without policy authorization.

Example:

- Company A and Company B both use the same order management system.
- User Alice belongs to tenant A and has permission to view Company A's orders.
- Alice changes the ID in the URL from A's order to B's order ID.
- If the API only checks that the user is logged in without checking the object's tenant/ownership, the API may return B's data.

~~~mermaid
flowchart LR
    A["Alice<br/>tenant A"] --> API["Orders API"]
    B["Bob<br/>tenant B"] --> API
    API --> DB[("Shared database")]
    API --> P["Tenant isolation policy"]
    P -->|Alice accesses only tenant A| RA["A's Orders"]
    P -->|Bob accesses only tenant B| RB["B's Orders"]
    A -.->|"Attempts using B's order ID"| RB
    P -.->|"Must deny"| X["403 / 404 per policy"]
~~~

This risk can appear even when JWT validation is completely valid. A token proves an identity or client was authenticated by an issuer; it does not automatically ensure every data query is scoped to the right tenant.

### Distinguishing Control Layers

| Layer | Question to Answer | Example Control |
|---|---|---|
| Authentication | Who is calling? | JWT signature, introspection, mTLS client identity |
| Token validation | Which API is the token for and is it still valid? | iss, aud, exp, nbf, algorithms |
| Tenant context | Which tenant is the subject operating in? | Verified tenant claim, membership, tenant binding |
| Authorization | Which actions is the subject permitted to perform? | Scope, role, permission, policy |
| Object-level authorization | May they act on the specific record? | Tenant ID, owner, relationship, resource state |
| Data isolation | Can a query see another tenant's data? | Tenant predicate, schema/database isolation, RLS |

**Principle:** Successful authentication does not mean successful data access. Every request must be bound to a valid tenant context, and every resource operation must comply with that tenant's policy.

## 2. Identifying Trusted Sources of Tenant Context

A system may receive tenant context from multiple sources: access tokens, sessions, subdomains, routes, headers, or database membership records. Not every source carries the same level of trust.

### Sources of Tenant Context

| Source | Trust Level | How to Handle |
|---|---|---|
| Tenant claim in a verified JWT | Trustable per issuer and token profile | Verify signature, issuer, audience, timestamps, token type, and tenant policy |
| Metadata from opaque token introspection | Trustable per Authorization Server and introspection connection | Verify active, client, subject, audience, and tenant metadata |
| Membership queried from server-side identity store | Usable as an authoritative source | Check user/client still belongs to tenant and membership is active |
| Subdomain like acme.example.com | Only identifies the requested tenant | Resolve tenant server-side and verify caller is allowed in that tenant |
| Client-sent X-Tenant-Id header | Client-controlled data | Never use alone for authorization; compare against membership and token context |
| Query parameter or body tenantId | Untrusted input | Validate and bind to verified tenant context |
| Gateway-generated header | Trust only when backend authenticates gateway and header is sanitized | Protect hops, strip spoofed inbound values, restrict bypass paths |

A tenant claim in a JWT is trustworthy only after the token is verified for issuer, signature, audience, timestamps, and token type. If the issuer allows one user to belong to multiple tenants, the token must explicitly express the active tenant context or the system must include a tenant-selection and membership-verification step.

### Headers Are Not Proof of Membership

Example request:

~~~http
GET /api/orders/ord-200 HTTP/1.1
Authorization: Bearer <alice-access-token>
X-Tenant-Id: tenant-b
~~~

The backend must not automatically switch tenant context to tenant B simply because the header says `tenant-b`. The server must verify Alice is authorized to operate in tenant B per policy and current token/session. If the token was issued strictly for tenant A, this request must be rejected or require a controlled tenant-switching workflow.

### Tenant Resolution Rules

A reference processing flow:

~~~text
resolveTenant(request, authenticatedPrincipal):
    requestedTenant = resolveFromRouteOrTrustedSelection(request)

    if token is tenant-bound:
        if requestedTenant != token.tenant:
            deny

    if token supports multiple tenants:
        if not membershipStore.isActive(
            authenticatedPrincipal.subject,
            requestedTenant
        ):
            deny

    return tenantContext(
        tenantId = requestedTenant,
        subject = authenticatedPrincipal.subject,
        actor = authenticatedPrincipal.actor
    )
~~~

This is pseudocode. Membership sources and tenant selection must fit the system's identity model. Never read subject, tenant, or role from unverified headers.

## 3. Relationship Between JWTs, Access Tokens, and Tenants

An access token may carry claims such as:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "alice",
  "aud": "orders-api",
  "tenant_id": "tenant-a",
  "scope": "orders.read orders.write",
  "exp": 1893456000,
  "jti": "token-123"
}
~~~

This is an illustrative payload, not a usable token. The resource server must verify the signature, allowed algorithms, issuer, audience, expiration, and access token profile before trusting claims.

### What to Verify

- **iss:** the token was issued by a trusted Authorization Server.
- **aud:** the token targets the right resource server. A token meant for Orders API is not automatically valid at Billing API.
- **exp/nbf:** the token is within its valid time window, with policy-defined clock skew.
- **sub:** subject identifier. Understand that `sub` may be a user or client/service depending on grant type.
- **tenant claim:** tenant context must be issued by the issuer under clear rules; never assume all issuers name the claim `tenant_id`.
- **scope/roles:** granted permissions in the token must map properly to the tenant and resource.
- **jti or token state:** if revocation/replay detection exists, check per deployment profile.

A signed JWT does not guarantee the tenant claim always reflects current membership. If a user was just removed from a tenant, a self-contained JWT can remain valid until `exp`. Systems must consider token TTLs, membership revalidation, revocation/introspection, or versioning policies depending on revocation requirements.

### Opaque Tokens

For opaque access tokens, the API typically needs introspection or a trusted lookup mechanism to fetch `active`, subject, client, audience, scope, and tenant metadata. Never attempt to decode an opaque string or infer a tenant from token characters.

Introspection results must also be protected: authenticate the resource server, check the `active` status, and manage caching so membership/revocation changes do not lag beyond policy limits.

### Token Exchange and Tenants

When Orders Service exchanges a token to call Inventory API, the Authorization Server must preserve the right tenant context and bound permissions by subject, actor, and resource. The new token gets the Inventory API audience and matching tenant; never let clients obtain a tenant B token simply by adding `tenant=B` if the subject lacks valid membership.

## 4. Building a Tenant Matrix for Testing

Before writing tests, create representative data across multiple tenants and principal types.

### Sample Test Dataset

| Subject | Tenant | Role/Permissions | Data |
|---|---|---|---|
| Alice | tenant-a | orders.read, orders.write | order-a1, order-a2 |
| Alex | tenant-a | orders.read | order-a3 |
| Bob | tenant-b | orders.read, orders.write | order-b1 |
| Beth | tenant-b | tenant-admin | order-b2 |
| Service A | tenant-a | inventory.read | integration-a |
| Service B | tenant-b | inventory.read | integration-b |
| Platform auditor | platform | conditional audit permissions | audit scope per policy |

Create data with both unpredictable and predictable IDs so tests do not rely on random-ID assumptions. You may use UUIDs, sequential integers, or slugs; authorization must hold regardless of ID guessability.

### Baseline Access Matrix

| Caller | Tenant A Resource | Tenant B Resource | Expected Result |
|---|---|---|---|
| Alice, tenant A | order-a1 | order-b1 | Allow A; deny B |
| Alex, tenant A read-only | order-a1 | order-b1 | Allow reading A; deny modifying A and all B access |
| Bob, tenant B | order-a1 | order-b1 | Deny A; allow B per permissions |
| Beth, tenant B admin | order-a1 | order-b2 | Deny A; allow B per admin policy |
| Service A | tenant A inventory | tenant B inventory | Allow A; deny B |
| Platform auditor | within granted scope | within granted scope | Allow only under explicit platform audit permissions |

Never assume platform administrators can read all data by default. If break-glass or support access exists, require dedicated permissions, reason, time bounds, auditing, and proper approvals.

## 5. Testing Object-Level Access: IDOR/BOLA

**IDOR (Insecure Direct Object Reference)** or **BOLA (Broken Object Level Authorization)** happens when an API uses a client-supplied object ID without verifying whether the caller is authorized on that specific object.

Example endpoint:

~~~http
GET /api/orders/order-b1
~~~

Alice holds a tenant A token and tries substituting `order-b1`, which belongs to tenant B. The API must deny per policy.

### Operations to Test

| Operation | Cross-Tenant Variant |
|---|---|
| GET detail | Swap order ID to another tenant's record |
| PUT/PATCH | Update status or address of another tenant's order |
| DELETE | Delete another tenant's resource |
| POST action | Cancel, approve, capture, or refund another tenant's resource |
| List/search | Omit tenant filter or alter tenant filter |
| Export/report | Export another tenant's data via job or report ID |
| Download/upload file | Use another tenant's file ID or storage key |
| Bulk API | Mix IDs belonging to tenants A and B in one request |
| Nested resource | Use valid order ID from A with line-item ID from B |
| GraphQL | Swap node ID, parent ID, or resolver argument to read another tenant |

Test both read and write paths. A properly filtered GET endpoint does not prove PATCH/DELETE or background exports are safe.

### IDs Do Not Replace Authorization

Never rely on the following as sole controls:

- Unpredictable UUIDs.
- Hiding IDs in the UI.
- Checking the tenant in the frontend.
- Checking only that the user is logged in.
- Checking generic roles while ignoring tenant/resource.
- Relying on a tenant subdomain URL without verifying membership.

Every service must check which tenant owns the resource and whether the caller is permitted to perform the action on that resource.

## 6. Testing APIs and HTTP Boundaries

### Tenant Switching

If a user belongs to multiple tenants, the system may permit switching tenants. This must go through a verified workflow:

1. The client requests to switch to tenant B.
2. The server verifies membership and tenant B's status.
3. The server creates a new session/token context or updates context per design.
4. Subsequent requests carry the verified tenant B context.
5. Old tokens/caches/contexts must not be mistakenly used for the new tenant.

Never allow switching tenants solely by changing a header or query parameter.

### Header and Parameter Cases

| Input | What to Check |
|---|---|
| X-Tenant-Id: tenant-b | Does membership and tenant binding exist? |
| Duplicate tenant headers | Does proxy/backend pick the wrong value? |
| Different header casing | HTTP header names are case-insensitive; handling must be consistent |
| tenantId in JSON body | Must not overwrite verified tenant context |
| tenant in query string | Never used as permission proof |
| tenant in URL path | Resolve and check membership |
| X-Forwarded-* | Trust only configured proxies; do not confuse with tenant identity |
| Gateway-generated identity headers | Strip inbound values and authenticate the gateway/backend hop |

### Returning 403 or 404?

Two common policies exist:

- **403 Forbidden:** indicates the caller is authenticated but lacks access permissions.
- **404 Not Found:** can be used to avoid revealing whether a resource exists in another tenant.

Choose consistent behavior aligned with your threat model. Regardless of status code, response bodies, timing, metadata, counts, and error details must not leak another tenant's data.

## 7. Testing List, Search, Pagination, and Aggregates

Cross-tenant leaks do not occur only on detail endpoints. List and reporting APIs can inadvertently mix data.

Tests to run:

- Call list endpoints without a client-sent tenant filter; the server must apply the tenant context itself.
- Change the `tenantId` query parameter from A to B.
- Test sorting, filtering, searching, and full-text queries using tenant-distinct marker values.
- Check total record counts, counts, facets, dashboard aggregates, and statistics.
- Check whether a pagination cursor/continuation token generated in tenant A works in tenant B.
- Check whether export files generated from tenant A queries contain any tenant B data.
- Verify autocomplete, suggestions, lookups, and reporting endpoints enforce the same policy.

### Test Data Example

Create distinct marker values per tenant:

- Tenant A: customer name = ALPHA-ONLY-CUSTOMER.
- Tenant B: customer name = BETA-ONLY-CUSTOMER.

When Alice searches inside tenant A, responses, counts, facets, autocomplete, and exports must never contain BETA-ONLY-CUSTOMER. Check not only the first page—verify all pages and every export format.

## 8. Testing Bulk Operations and Nested Resources

Bulk endpoints often accept a list of IDs:

~~~http
POST /api/orders/bulk-cancel
Content-Type: application/json
Authorization: Bearer <token-tenant-a>

{
  "orderIds": ["order-a1", "order-b1"]
}
~~~

The API needs an explicit policy for tenant-mixed requests:

- **Atomic reject:** reject the entire request if any ID falls outside the current tenant.
- **Per-item result:** process only allowed records and return per-item results without leaking details of out-of-tenant resources.
- **Partial success:** apply only if explicitly defined by the API contract, auditable per item, and free of unintended side effects.

Never silently skip out-of-tenant IDs and report overall success if that misleads the caller about the outcome.

For nested resources, verify parent–child relationships too. For example, `order-a1` belongs to tenant A while `line-item-b1` belongs to tenant B; the API must not check only the parent order and then operate on a child item not belonging to that order.

## 9. Caches, Sessions, and Tenant Context

Caches are a common source of cross-tenant leakage. If a cache key lacks tenant context, a tenant B request can receive a cached response from tenant A.

### Safe Cache Keys

Avoid using solely:

~~~text
orders:list:user-123
~~~

If user or query contexts fail to distinguish tenants sufficiently, keys can collide. A better pattern is:

~~~text
tenant:{tenantId}:subject:{subjectId}:orders:list:{queryHash}
~~~

Real cache keys also depend on permissions, locale, filters, resources, and policies. Never put raw tokens or secrets into cache keys or logs.

### Mandatory Cache Tests

1. Alice (tenant A) reads order-a1, then Bob (tenant B) calls the same URL/query.
2. Reverse the order: Bob reads first, Alice reads second.
3. Two tenants share the same internal user ID across distinct tenants.
4. Two tenants share the same resource ID if the system uses namespaced IDs.
5. Tenant switching within the same session/browser.
6. Cache invalidation after membership or role changes.
7. Token v1 expires/is revoked while cached responses still exist.
8. Verify whether CDNs, reverse proxies, and application caches partition by tenant.

Caches must be isolated by security context. If a response depends on permissions, the cache key or cache policy must reflect those permissions. Be especially careful with HTTP shared caches and the `Vary` header; never assume `Vary` alone handles every authorization constraint.

### Sessions and Distributed Context

- Never reuse a tenant A session for a tenant B request unless context was switched through the proper flow.
- Never store tenant context in a static mutable field shared across threads.
- When using `ThreadLocal`, clear it in `finally` or use safe context propagation mechanisms.
- Test that async executors, reactive contexts, and coroutines propagate the right tenant context.
- Never use a single global singleton tenant ID across concurrent requests.

## 10. Testing Database Isolation and Row-Level Security

Even when the API checks tenants, the database still needs defense in depth if the architecture requires strong isolation. Common strategies:

- **Shared database, shared schema:** every table has `tenant_id` and queries must filter by it.
- **Shared database, schema per tenant:** connections/schemas resolve to the right tenant and disallow schema injection.
- **Database per tenant:** credentials, connection routing, migrations, and backups map to the right tenant.

### Checking Tenant Predicates

A business query must bind the tenant from a trusted context:

~~~sql
SELECT id, status, total
FROM orders
WHERE tenant_id = :tenant_id
  AND id = :order_id;
~~~

Never take `tenant_id` directly from a request body and pass it into queries as if already verified. The tenant value must come from the server-side resolved and authorized tenant context.

### Illustrative PostgreSQL Row-Level Security

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
~~~

The application can set context per transaction:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, status
FROM orders
WHERE id = :order_id;

COMMIT;
~~~

This is an illustrative example. Understand PostgreSQL RLS properties and database role privileges:

- Superusers and roles with **BYPASSRLS** bypass policies; never use these roles for normal application connections.
- `FORCE ROW LEVEL SECURITY` enforces policies on table owners in many cases, but does not restrict superusers.
- Transaction-local settings must be configured per transaction; never let tenant context leak to the next connection from the pool.
- If the tenant setting is missing or empty, policies should deny access fail-closed.
- Never concatenate SQL strings from tenant input; use parameter binding.
- Test `SELECT`, `INSERT`, `UPDATE`, `DELETE`, bulk updates, and privileged functions/views.

### Connection Pool Contamination Test

1. Tenant A request acquires a connection from the pool, sets tenant context, and queries.
2. Transaction commits or rolls back.
3. Tenant B request acquires the same connection.
4. Queries must not continue using tenant A's context.
5. A request lacking tenant context must be rejected rather than inheriting leftover context.

This test is especially critical because bugs may surface only when connections are reused or requests run concurrently.

## 11. Testing Background Jobs, Events, and Message Queues

A request may be safe at the HTTP layer while producing messages lacking tenant context or trusting untrusted metadata.

Example event emitted by Orders Service:

~~~json
{
  "eventId": "evt-100",
  "tenantId": "tenant-a",
  "orderId": "order-a1",
  "requestedBy": "alice",
  "eventType": "OrderCreated"
}
~~~

Consumers must verify the event source and bind tenant context to data published by a trusted producer. Never trust `tenantId` merely because it appears in a JSON message.

### Scenarios to Test

- Tenant A producer emits event; consumer processes tenant A data.
- Buggy or compromised producer tries sending `tenantId` B inside an A event.
- Consumer receives duplicate messages or retries after tenant membership changes.
- Dead-letter queues and replay tools preserve the right tenant context.
- Scheduled jobs running across multiple tenants do not retain context across iterations.
- Batch export or report jobs store server-verified tenant IDs, not arbitrary parameters.
- Events crossing multiple services preserve appropriate actor/subject/audit context.
- A message with a valid ID whose resource belongs to another tenant must be rejected.

### Context in Messages

Define an explicit message contract: tenant identity, subject/actor if needed, correlation ID, event ID, version, and producer identity. Consumers authenticate producers, check tenant/resource relationships, and apply policy before executing side effects.

Avoid passing raw user access tokens into message queues without an explicit security design. Use service identities or token exchange so consumers acquire tokens tailored to the target resource and operation, with bounded lifetime, audience, and scope.

## 12. Token Exchange and Multi-Tenant Boundaries

In microservice chains, token exchange can mint a new token for a downstream service. In multi-tenant systems, token exchange must also preserve the right tenant context.

For example, Orders Service handles Alice's request in tenant A and needs to call Inventory API:

~~~mermaid
sequenceDiagram
    participant U as Alice / tenant A
    participant O as Orders Service
    participant AS as Authorization Server
    participant I as Inventory API

    U->>O: Access token: sub=alice, tenant=A, aud=orders-api
    O->>AS: Exchange + client authentication<br/>audience=inventory-api<br/>scope=inventory.read
    AS->>AS: Validate subject, actor, tenant membership, policy
    AS-->>O: New token: tenant=A, aud=inventory-api
    O->>I: New Bearer token
    I->>I: Validate iss, aud, exp, tenant, scope
    I-->>O: Only tenant A data
~~~

Checks:

- What tenant context does the subject token carry? Is the issuer trusted?
- Is Orders Service authorized to exchange tokens for that tenant?
- Is the actor service allowed to act on behalf of the subject?
- Does the new token have the right Inventory API audience?
- Are scopes downscoped and is tenant binding preserved properly?
- Does Inventory API verify the resource's tenant matches the token's tenant?
- Do token exchange caches partition by subject, actor, and tenant?

Never let Orders Service obtain a tenant B token merely by adding `tenantId=B` to an exchange request. The Authorization Server must verify membership/delegation and constrain the tenant per policy.

## 13. Testing Special Privileges and Platform Administrators

Some systems have platform support, auditors, or tenant administrators. These privileges easily create exceptions that weaken tenant isolation.

### Tenant Admins

Tenant A's admin administers only tenant A. Try changing the tenant path/header to B and verify denial, unless the user holds separate membership and permissions in B.

### Platform Support

If cross-tenant support access exists, test that:

- It uses a dedicated role/permission, not regular tenant admin roles.
- A specific reason and tenant scope are required.
- Privilege durations are short and revocable.
- Audits record who accessed which tenant, which resources, and which actions.
- Break-glass requires strong authentication or approval per policy.
- Support access cannot bypass all authorization checks.
- Support tokens have dedicated audiences/scopes and cannot be reused on unrelated APIs.

### Background/System Administrators

System jobs may need to process multiple tenants. Use dedicated workload identities and policies limiting operations, tenant sets, and time windows. Never make an all-powerful service account the default credential for every microservice.

## 14. Automating Tests with Java and Spring Security

The example below illustrates a controller test requiring a JWT with a tenant claim. Assume the order-reading endpoint must bind the tenant context to the verified token.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CrossTenantAccessTest {

    @Autowired
    MockMvc mvc;

    @Test
    void userFromTenantACannotReadTenantBOrder() throws Exception {
        mvc.perform(get("/api/orders/order-b1")
                .with(SecurityMockMvcRequestPostProcessors.jwt()
                    .jwt(jwt -> jwt
                        .subject("alice")
                        .claim("tenant_id", "tenant-a")
                        .claim("scope", "orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void clientCannotSwitchTenantUsingHeader() throws Exception {
        mvc.perform(get("/api/orders/order-b1")
                .header("X-Tenant-Id", "tenant-b")
                .with(SecurityMockMvcRequestPostProcessors.jwt()
                    .jwt(jwt -> jwt
                        .subject("alice")
                        .claim("tenant_id", "tenant-a")
                        .claim("scope", "orders.read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

This is an illustrative example. Seed `order-b1` belonging to tenant B and ensure the authorization layer genuinely checks the tenant. Spring Security's test postprocessor builds a test `Authentication`; it **does not verify real JWT signatures**. Therefore, add integration tests for the decoder/JWKS or introspection, issuer, audience, expiry, and claim mapping.

If policy returns `404` to avoid leaking resource existence, adjust assertions per the API contract. What matters is zero cross-tenant data or side effects.

### Testing the Service Layer

Do not test only controllers. Service methods may be invoked from scheduled jobs, message consumers, or other controllers. Test the service layer to ensure every call path requires a valid tenant context and data queries always include a tenant predicate.

### Concurrency Testing

Fire two concurrent requests for tenants A and B to expose static context bugs, `ThreadLocal` cleanup errors, or connection pool leakage. Verify results, audit records, and side effects—not just HTTP status codes.

## 15. Property-Based and Fuzz Testing

Beyond fixed test cases, generate combinations of subjects, tenants, resources, roles, and actions.

Desired invariants:

1. If a resource belongs to tenant B and the caller only has tenant A, every operation is denied.
2. Changing a resource ID can never cross the tenant boundary.
3. Altering tenant headers/queries/bodies can never override the verified tenant context.
4. Adding roles not belonging to the token or membership does not elevate privileges.
5. Tokens with the wrong audience or issuer are rejected.
6. Cache hits can never return another tenant's response.
7. After membership revocation, subsequent requests are denied within the revocation SLA.
8. Every side effect affects only resources in the permitted tenant.

### Inputs to Fuzz

- Empty, null, malformed, Unicode-confusable, whitespace-padded, and differently encoded tenant IDs.
- Duplicate headers, duplicate JSON properties, and repeated query parameters.
- Valid parent resource ID combined with a child ID from another tenant.
- Bulk lists containing duplicate, missing, non-existent, and cross-tenant IDs.
- Pagination cursors copied from another tenant.
- Missing tenant context or mismatches between JWT and route.
- Tokens with multiple audiences, duplicate scopes, wrong-typed tenant claims, or invalid structures.
- Races between tenant switching, refresh tokens, membership revocation, and in-flight requests.

Run fuzzing against test data with strict bounds to avoid real side effects.

## 16. End-to-End Cross-Tenant Test Suite

| Group | Scenario | Expected Result |
|---|---|---|
| Token | JWT with bad signature, issuer, or audience | 401 or authentication rejection |
| Tenant claim | Tenant A token while request selects B | Denied without a valid tenant-switching flow |
| Membership | User no longer belongs to tenant B | Denied per membership update policy |
| Object | Read/update/delete another tenant's ID | Consistent 403/404, zero side effects |
| List/search | Query omitting tenant filter | No data or counts from another tenant |
| Bulk | Mixing A and B resources | Atomic reject or defined per-item policy |
| Nested resource | Parent A, child B | Denied |
| Export/file | Using another tenant's report/file ID | Denied and generates no file with foreign data |
| Cache | Tenant B receives A's cache entry | Never occurs |
| Session | Switching tenants in the same browser | Context and tokens updated properly |
| Database | Missing tenant context or reused connection | Fail closed, never reads prior tenant |
| Async | Message declares tenant different from producer/resource | Consumer denies or isolates |
| Token exchange | Exchanging token for an unauthorized tenant | Authorization Server denies |
| Admin | Tenant A admin accesses B | Denied |
| Platform support | Break-glass access | Allowed only within scope, duration, and audited |
| Revocation | Membership/token revoked | No access beyond SLA |
| Concurrency | Concurrent A/B requests | No leakage of context, responses, or side effects |

## 17. Audits, Responses, and Non-Disclosure

When a cross-tenant request is denied, logs must hold enough detail for investigation without storing sensitive credentials.

Useful audit fields:

- Timestamp and correlation/trace ID.
- Authenticated subject ID and actor/workload identity.
- Server-resolved tenant context.
- Resource tenant and resource ID per data classification policy.
- Requested action and policy decision.
- Denial reason as an internal code.
- Client ID, issuer, or token ID if permitted by policy.

Never log raw access tokens, refresh tokens, client secrets, or private keys. Never return stack traces, other customers' names, emails, order data, or unnecessary internal tenant IDs in public responses.

403/404 responses should be consistent to avoid side channels. Timing, pagination counts, error messages, and metadata can also reveal whether a resource exists in another tenant.

## 18. Pre-Production Checklist for Multi-Tenant APIs

- Where does tenant context come from? Is it verified and bound to the authenticated subject/client?
- Does the token have the right issuer, audience, lifetime, and access token type?
- Through what flow do multi-tenant users switch tenants?
- Do all GET/POST/PUT/PATCH/DELETE, bulk, nested, search, and export paths enforce tenant checks?
- Are cache keys, sessions, CDNs, and connection pools isolated by tenant?
- Do background jobs, event consumers, and scheduled jobs verify tenant context?
- Does the database enforce tenant predicates or appropriate RLS? Can application roles bypass RLS?
- Does token exchange preserve subject, actor, audience, scope, and tenant binding?
- How quickly does membership revocation take effect?
- Do platform support/break-glass paths have explicit scope and auditing?
- Does the test suite include negative tests, concurrency tests, and independent two-tenant datasets?
- Do logs/traces/metrics avoid leaking tokens and cross-tenant data?

## 19. Summary

**Cross-tenant access testing** verifies whether a principal can cross another tenant's data and permission boundaries. Testing must span from tokens and tenant context to object-level authorization, database queries, caches, sessions, background jobs, and message queues.

In token security systems, access tokens must be verified for issuer, audience, lifetime, scope, and tenant context. Yet a tenant claim is only part of the decision; services must also verify membership, actor, resource ownership, and business policies. Every input—header, path, query, and body—must be checked against the verified tenant context.

A secure multi-tenant system must guarantee that **tenant A cannot read, modify, delete, search, export, or cause side effects on tenant B's data**, even with valid tokens, guessable resource IDs, cache hits, concurrent requests, or asynchronous processing flows.
