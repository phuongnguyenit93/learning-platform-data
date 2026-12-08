# Tenant ID Derived from Trusted Identity and Policy

## 1. Why the Source of Tenant ID Matters

In a multi-tenant application, multiple organizations share a single API and may share a database. Every record, operation, and resource must be bound to a specific tenant. If a request from tenant A can cause the server to read or write tenant B's data, the system has violated the data isolation boundary.

A common mistake is taking `tenantId` directly from the request body, query string, or header and using that value in a query:

```http
GET /api/invoices?tenantId=tenant-b
Authorization: Bearer <tenant-a-token>
```

If the server trusts `tenantId` without verifying identity and access permissions, the caller can swap the value to access another organization's data. Unpredictable UUIDs, UI selectors that only display the user's own tenant, or using HTTPS will not prevent this vulnerability.

The core principle is: **tenant context must be derived from a verified identity and trusted server-side policy**. Tenant data sent by the client can only serve as a context selector; it does not prove that the caller has permission for that tenant.

## 2. Distinguishing Identity, Tenant Selector, and Tenant Context

These three concepts must be clearly separated:

| Concept | Meaning | Example | Can be used directly for authorization? |
|---|---|---|---|
| Identity | Identity of the authenticated principal. | `user-123`, `service:billing-worker`. | Yes, after verifying credentials and required attributes. |
| Tenant selector | Value indicating which tenant the client requests to operate in. | `X-Tenant-ID` header, `/tenants/{id}` path, or tenant selected in the UI. | No. Must verify the principal is allowed to select that tenant. |
| Tenant context | Tenant determined by the server after checking membership/delegation and policy. | `tenant-456` bound to an authorized request. | Yes, within the scope of the request and corresponding policy. |

For example, a consultant may work for multiple tenants. They choose the active tenant in the UI. The client sends `X-Tenant-ID` to say "I want to operate in this tenant." The server authenticates the user, looks up an active membership, and verifies that the user is allowed to perform the requested action in that tenant. Only after these checks succeed does the server create a trusted tenant context for the request.

If a user belongs to only one tenant, the server can derive the tenant from membership or a verified trusted claim without needing a client selector. For service-to-service calls, tenant context can come from workload identity along with an authenticated delegation/authorization context. A service should never be assumed to have access to every tenant simply because it is an internal service.

## 3. Trusted Sources of Identity and Claims

Identity can be verified via session, OAuth/OIDC access token, mTLS workload certificate, or API key. Regardless of the mechanism used, a tenant ID is only trustworthy when the identity issuer and policy mapping are controlled.

### When Using JWT/OIDC

Before reading `sub`, `tenant_id`, `roles`, or `scope`, the resource server must verify at minimum:

- Signature using a key matching the configured issuer; do not select an arbitrary algorithm or key from untrusted data in the token.
- `iss` matches a trusted issuer and `aud` includes the current API.
- `exp`, `nbf`, and appropriate time conditions; handle clock skew according to policy.
- Token type and claims are used in the right context; do not use an ID token instead of an access token to call APIs.
- Principal, client, or workload is mapped correctly; the tenant claim is issued by an authoritative issuer and has unambiguous semantics.

A valid signature only proves the token was issued by the issuer and has not been tampered with. It does not prove that membership is still active at the moment of the request. If a user was just removed from a tenant or had permissions revoked, an old access token may still carry the tenant claim until expiration. For sensitive operations, check current membership/policy or use appropriate revocation mechanisms and token lifetimes.

Do not trust a tenant claim from an arbitrary JWT simply because it is formatted as a JWT. Verify the token's issuer, audience, purpose, and claim issuer. If the API accepts multiple token types from multiple issuers, policy must specify which issuer is authorized to assert which tenants.

### When Using Sessions or API Keys

With a session cookie, the server retrieves the principal from the authenticated session and looks up tenant membership from a trusted data/policy store. Do not take the tenant from an auxiliary cookie set by the client if that cookie is not protected by appropriate authentication mechanisms.

With a system-issued API key, the server-side record must bind the key to its owner, tenant, scopes, expiration, and status. After verifying the key, the server retrieves the tenant from that record. Do not allow the caller to switch tenants by modifying a header unless the key is specifically designed for multi-tenant access and policy verifies tenant selection permissions.

### When Using mTLS or Workload Identity

Certificates can identify workloads such as `billing-service` or `report-worker`. Workload identity does not imply access to every tenant. The server needs a policy specifying which tenants and operations the service is allowed to access. When a service calls on behalf of a user, it must pass an authenticated delegation/user context with an appropriate audience and scope; do not simply forward an `X-User-ID` or `X-Tenant-ID` header supplied arbitrarily by upstream.

## 4. Workflow for Creating a Trusted Tenant Context

A typical per-request workflow:

1. Authenticate credentials and construct the principal from a trusted identity source.
2. Read the tenant selector if business logic allows the user to choose a tenant; if no selector is present, determine the tenant from membership or identity policy.
3. Verify whether the principal has an active membership or delegation in that tenant.
4. Check functional permissions and relevant conditions: roles, scopes, resource relationships, account status, quotas, or approval requirements.
5. Create an immutable tenant context for the request, containing only the approved tenant and verified principal.
6. Use this context for all queries, caches, events, storage, and downstream service calls.
7. Clear the context when the request ends; do not let the previous request's tenant leak into the next request.

```mermaid
flowchart TD
    A[HTTP request] --> B[Verify session / token / key / mTLS]
    B -->|Failed| X[401 or reject handshake]
    B -->|Succeeded| C[Build verified principal]
    C --> D[Read tenant selector or membership]
    D --> E[Check membership / delegation]
    E -->|Invalid| F[403 or 404 per policy]
    E -->|Valid| G[Check function and resource policy]
    G -->|Denied| F
    G -->|Allowed| H[Create trusted tenant context]
    H --> I[Query / cache / event / downstream]
    I --> J[Destroy context when request ends]
```

Do not construct a tenant context solely from middleware that reads a header. Middleware must run after or together with authentication, and must complete membership/policy checks before the context is used.

## 5. Implementation Example in Spring

Suppose an access token has been verified by Spring Security and `Authentication` contains the principal along with claims issued by a trusted issuer. A tenant resolver service must verify membership before returning a tenant context.

```java
public record TenantContext(
        UUID tenantId,
        String principalId,
        String source) {
}

@Service
public class TenantContextResolver {
    private final TenantMembershipRepository memberships;

    public TenantContextResolver(TenantMembershipRepository memberships) {
        this.memberships = memberships;
    }

    public TenantContext resolve(
            Authentication authentication,
            UUID requestedTenantId) {

        if (authentication == null || !authentication.isAuthenticated()) {
            throw new AccessDeniedException("Authenticated principal required");
        }

        String principalId = authentication.getName();
        if (principalId == null || principalId.isBlank()) {
            throw new AccessDeniedException("Principal identity is missing");
        }

        boolean activeMember = memberships.existsActiveMembership(
            principalId, requestedTenantId);
        if (!activeMember) {
            throw new AccessDeniedException("Tenant access denied");
        }

        return new TenantContext(requestedTenantId, principalId, "membership");
    }
}
```

This code illustrates the flow where a user selects a tenant. `requestedTenantId` is an untrusted selector; `existsActiveMembership` must verify server-side membership data, including active status and required conditions. In a real application, you must also check functional permissions and resource-level authorization once the tenant context is established. For service account principals, use a dedicated policy rather than assuming user membership always exists.

A controller may accept a tenant selector via header or path, but must only pass it to the resolver:

```java
@GetMapping("/api/invoices")
public Page<InvoiceDto> listInvoices(
        @RequestHeader("X-Tenant-ID") UUID requestedTenantId,
        Authentication authentication,
        Pageable pageable) {

    TenantContext tenant = tenantContextResolver.resolve(
        authentication, requestedTenantId);

    return invoiceService.listForTenant(tenant, pageable);
}
```

Do not pass `requestedTenantId` directly into a repository before the resolver verifies it. If the API takes the tenant from a claim, the resolver still needs to verify that the claim is trusted and fresh enough for business requirements.

### Preventing Tenant Context Leakage Across Requests

If the application uses `ThreadLocal` to propagate tenant context, it must be set and cleared inside a `try/finally` block or a filter/interceptor with a clear lifecycle. Thread pools reuse threads; forgetting to clear the context can cause subsequent requests to run under the previous tenant.

```java
try {
    TenantContextHolder.set(tenantContext);
    filterChain.doFilter(request, response);
} finally {
    TenantContextHolder.clear();
}
```

With a reactive stack, do not use `ThreadLocal` as the default context mechanism because requests can switch threads; use Reactor Context or a framework-supported context mechanism. For asynchronous tasks, pass the verified and validated tenant context explicitly in the command/event rather than relying on the original request's thread-local state.

## 6. Enforcing Tenant Isolation at the Data Layer

Filtering by tenant only in the controller is not enough. A code branch that misses the condition can return another tenant's data. The data access layer should require all operations to execute within a tenant context.

### Binding Tenant in Queries

Example repository:

```java
public interface InvoiceRepository extends JpaRepository<Invoice, UUID> {
    Page<Invoice> findAllByTenantId(UUID tenantId, Pageable pageable);

    Optional<Invoice> findByIdAndTenantId(UUID id, UUID tenantId);
}
```

The service uses the verified tenant context:

```java
public InvoiceDto getInvoice(UUID invoiceId, TenantContext tenant) {
    Invoice invoice = invoices
        .findByIdAndTenantId(invoiceId, tenant.tenantId())
        .orElseThrow(InvoiceNotFoundException::new);

    authorization.require(tenant.principalId(), "invoice:read", invoice);
    return mapper.toDto(invoice);
}
```

Including `tenantId` in the query predicate prevents out-of-tenant data from being loaded before checks occur. Object-level authorization is still required because different users in the same tenant may have different permissions. Do not expose a generic `findById(id)` repository method for tenant request flows unless there is a clear justification and guard.

### Composite Keys and Foreign Keys

For multi-tenant schemas, composite keys can enforce same-tenant data relationships:

```sql
CREATE TABLE customer (
    tenant_id   UUID NOT NULL,
    customer_id UUID NOT NULL,
    name        TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE invoice (
    tenant_id   UUID NOT NULL,
    invoice_id  UUID NOT NULL,
    customer_id UUID NOT NULL,
    amount      NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, customer_id)
);
```

A composite foreign key prevents an invoice in tenant A from referencing a customer in tenant B. Child tables, join tables, and unique constraints must also include the tenant in their keys if uniqueness is only meaningful within a tenant. Placing a global `UNIQUE(email)` constraint when emails only need to be unique per tenant can cause unintended behavior; conversely, omitting tenant from a constraint when business logic requires global uniqueness can also cause bugs.

### Row-Level Security (RLS)

PostgreSQL RLS can add an enforcement layer in the database. Illustrative example:

```sql
ALTER TABLE invoice ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_isolation
ON invoice
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
```

The application sets the tenant within the scope of a transaction:

```sql
BEGIN;
SET LOCAL app.tenant_id = '7a9d9bb0-b7c0-4c90-a51c-89c5e8c0b3c1';
SELECT invoice_id, amount FROM invoice;
COMMIT;
```

`USING` restricts which rows are visible or affected; `WITH CHECK` validates that inserted or updated rows belong to the current tenant. `SET LOCAL` persists only for the current transaction, preventing tenant settings from leaking across the connection pool once the transaction ends. Ensure all tenant queries run inside a transaction where the context has been established.

RLS must be configured alongside appropriate database privileges: the application role should not be the table owner or have `BYPASSRLS`; verify `FORCE ROW LEVEL SECURITY` and other policies. A custom setting like `app.tenant_id` set by the application itself is not a boundary against a compromised application or SQL injection running under the same DB role, because SQL running with the same privileges can change the setting. RLS is a defense-in-depth layer, not a replacement for application-level tenant verification and SQL injection prevention.

## 7. Tenant Isolation Outside the Database

Tenant context must follow the entire data lifecycle. A properly tenant-scoped database query can still leak data through caches, search indexes, object storage, or event queues.

### Cache

Cache keys must include the verified tenant ID:

```text
invoice:{tenantId}:{invoiceId}
tenant:{tenantId}:dashboard:{period}
```

If you only use `invoice:{invoiceId}`, a colliding key or an ID accessible from another tenant creates a risk of cache collision/data leak. Cache invalidation must also be tenant-scoped. Never allow clients to specify a cache namespace or cache key as an authorization source.

### Search Indexes and Analytics

- Store the tenant ID in documents and enforce a tenant filter on every search query.
- Do not rely on filters sent by the frontend; the server must apply the filter from the tenant context.
- Check exports, aggregations, dashboards, and reports because aggregate queries can inadvertently combine data across tenants.
- If using per-tenant indexes, verify index/alias permission mappings and avoid wildcard queries that broaden the scope.

### Object Storage and Files

- Bind the tenant to metadata/object keys; issue signed URLs only after the server verifies file and tenant access permissions.
- Signed URLs should have short lifetimes and be scoped to a specific method and object; do not use URLs that allow access to every file in a bucket.
- Never construct object paths directly from an unverified client-supplied tenant ID.
- When processing files asynchronously, events must carry a trusted tenant context and workers must check permissions/storage destinations before processing.

### Message Queues and Events

- Include tenant ID, actor/service principal, operation ID, and schema version in events under an explicit contract.
- Verify the producer or message signature/identity; do not trust a tenant ID merely because it appears in the payload.
- Consumers must verify the tenant context and workload permissions before reading/writing data.
- Dead-letter queues, retries, replays, and event archives must also preserve tenant boundaries.
- Do not let a consumer with global privileges process arbitrary payloads without per-tenant controls.

### Downstream Services and Background Jobs

When calling other services, propagate tenant context via tokens/delegation or metadata protected within a trusted channel. Downstream services must verify the source and policy; do not accept `X-Tenant-ID` from arbitrary callers. For scheduled jobs running across multiple tenants, obtain the tenant list from a controlled data/policy source, process each tenant in its own context, and isolate errors between tenants.

## 8. Multi-Tenant Storage Models

Tenant isolation also depends on the storage architecture:

| Model | Organization | Points to Protect |
|---|---|---|
| Shared database, shared schema | Tenants share tables; each row has `tenant_id`. | Query filters, composite constraints, RLS, caches, and indexes. |
| Shared database, schema per tenant | Each tenant has a dedicated schema. | Select schema from a trusted mapping; never concatenate schema names from unverified input; migrations and connection pools. |
| Database per tenant | Each tenant has a dedicated database. | Tenant-to-database mapping, secrets/connection pools, backups, migrations, and operational permissions. |

No model is automatically secure. Dedicated schemas or databases can reduce the risk of cross-tenant queries, but misconfigured mappings or connection pools targeting the wrong database still cause data leaks. Shared schemas reduce costs but require every query and constraint to respect tenant boundaries.

## 9. Common Tenant Isolation Anti-Patterns

| Anti-pattern | Risk | Prevention |
|---|---|---|
| Reading tenant ID from body/query and querying immediately | Caller changes tenant to read/write cross-tenant. | Resolve tenant from identity and membership/policy; selector is only a request. |
| Trusting client-supplied `X-Tenant-ID` | Header can be spoofed or modified. | Verify membership/delegation before building context. |
| JWT tenant claim without issuer/audience checks | Token from another source is used to spoof a tenant. | Verify signature, issuer, audience, expiration, and claim semantics. |
| Membership revoked while old token remains valid | User continues accessing the former tenant. | Check current membership for sensitive actions; manage token lifetime/revocation. |
| Repository query missing tenant predicate | A code branch returns another tenant's data. | Require tenant context in repository APIs; use DB RLS/constraints as defense-in-depth. |
| Cache key missing tenant | Cache serves another tenant's data. | Namespace by verified tenant. |
| Search/export missing tenant filter | Data leakage via reports or search. | Enforce server-side filters and test queries/aggregations. |
| Overly broad or long-lived signed URL | Files shared outside the tenant. | Issue URLs scoped to specific object, method, lifetime, and permissions. |
| Worker trusts tenant inside message payload | Producer spoofs tenant or cross-tenant event replay. | Verify producer and policy; consumer enforces tenant. |
| ThreadLocal not cleared | Next request inherits previous tenant. | Use lifecycle cleanup; proper context propagation for async/reactive flows. |
| DB role has RLS bypass privileges | Database policy is not enforced. | Use an application role that is not owner/BYPASSRLS; verify effective permissions. |

## 10. Testing Tenant Isolation

Tests must prove that tenant A cannot read, modify, delete, search, export, or receive caches/files/events belonging to tenant B. Use at least two tenants with distinct tagged data and principals with separate permissions.

| Test Case | Action | Expected Result |
|---|---|---|
| Spoofed selector | User A sends B's `X-Tenant-ID`. | Rejected if A lacks membership/delegation in B. |
| Body/query tampering | Change tenant ID in body, query, or path. | Does not alter the server-approved tenant context. |
| Claim with wrong issuer/audience | Use token validly signed by another issuer or wrong audience. | Token is rejected. |
| Revoked membership | Revoke membership then reuse old token. | Sensitive actions are rejected within the revocation SLA. |
| Cross-tenant object ID | User A accesses B's invoice ID. | Cannot read or modify B's data. |
| Write tampering | Send create/update with B's `tenant_id`. | Server ignores or rejects client-supplied field; row belongs only to tenant context A. |
| Cache collision | Two tenants request the same logical resource key. | Cache returns separate data for each tenant. |
| Search/export | Search, aggregation, or export from tenant A. | Results contain only A's data. |
| Signed URL | User A requests URL for B's file. | URL is not issued; valid URLs access only authorized objects. |
| Queue replay | Inject tenant B event into consumer handling tenant A or spoof producer. | Consumer verifies and rejects out-of-context events. |
| Connection pool reuse | Request for tenant A followed by tenant B on the same pool/worker. | No leftover session settings/context from A in request B. |
| RLS bypass | Run with application DB role and attempt query without tenant predicate. | RLS restricts rows; role cannot bypass policy. |

Include automated tests for repositories, API integration, cache, search, file services, and consumers. Verify both responses and side effects: affected row counts, emitted events, created files, cache entries, and audit events. Do not test only for a `403` status code; prove that other tenants' data was neither read nor modified.

## 11. Monitoring and Cross-Tenant Incident Response

Audit events should record the principal, approved tenant context, tenant selector if different, identity source, endpoint/action, resource ID at an appropriate granularity, policy decision, request/correlation ID, and timestamp. Do not log tokens, API keys, or payloads containing sensitive data.

Monitor for:

- Requests with a selector outside the principal's memberships.
- Repeated accesses to object IDs not belonging to the current tenant.
- Unusual `403`/`404` rates, large export queries, or broad-scope searches.
- Workloads/service accounts accessing tenants outside an allowlist.
- Cache hits/misses, storage accesses, or queue events with missing or mismatched tenant context.
- Database queries without tenant context or disabled RLS/policies.
- Changes to memberships, roles, tenant mappings, and cross-tenant permissions.

When a cross-tenant data leak is detected, identify the affected tenants, principals, endpoints, time window, data types, and related copies such as caches, search indexes, object storage, event archives, and logs. Revoke relevant sessions/tokens/keys or workload credentials; block the vulnerable access path; preserve audit evidence; and execute notification procedures in accordance with organizational obligations.

## 12. Checklist for Every Multi-Tenant Request

- [ ] Is the principal authenticated from a verified session/token/key/certificate?
- [ ] Is any client-supplied tenant selector treated as untrusted input?
- [ ] Does the server verify current membership, delegation, and tenant status?
- [ ] Is the tenant context constructed from identity and policy, and immutable during the request?
- [ ] Are functional permissions and object/property-level permissions checked within that tenant?
- [ ] Are all queries, updates, deletes, and bulk operations tenant-scoped?
- [ ] Are database constraints/RLS configured properly and prevented from being bypassed by the application role?
- [ ] Do caches, searches, exports, object storage, signed URLs, and queue events enforce tenant boundaries?
- [ ] Is context safely propagated across async/reactive/downstream calls and cleaned up after the request?
- [ ] Are there cross-tenant tests covering read/write/cache/search/file/queue and connection pools?
- [ ] Are audit logging, alerting, and a cross-tenant incident response runbook in place?

A tenant ID is only trustworthy when bound to a verified identity and approved by server-side policy. A client-supplied value may help select a tenant, but it must pass membership or delegation checks before becoming a tenant context. Only when that same context is consistently enforced across APIs, databases, caches, search, storage, queues, and downstream services can a system maintain data boundaries between organizations.
