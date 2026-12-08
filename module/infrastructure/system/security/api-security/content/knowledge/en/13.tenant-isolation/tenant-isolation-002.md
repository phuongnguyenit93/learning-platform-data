# Never Trust Tenant ID from Body or Query Alone

In a multi-tenant system, multiple organizations or customers share a single application and infrastructure while their data must remain isolated. A common vulnerability occurs when an API reads `tenantId` directly from the request body or query string and uses that value to query data. A caller can simply swap the tenant ID to attempt accessing another organization's data. This is a form of Broken Object Level Authorization (BOLA) and can break tenant boundaries across the entire system.

The design principle is: **a client-supplied tenant ID is only the requested tenant, never proof that the caller has permissions within that tenant**. The server must authenticate the principal, verify that the principal holds an appropriate membership and permissions for the requested tenant, and then construct a trusted tenant context. All queries, updates, caches, files, jobs, and business operations must use this verified context.

## 1. What Is Tenant Isolation?

A tenant is a unit of business isolation, such as a company, organization, enterprise customer, school, or workspace. A user may belong to one tenant or multiple tenants. In a SaaS model, multiple tenants may share application servers, databases, message brokers, and object storage; what matters is that one tenant cannot read, modify, delete, or infer another tenant's data without explicit authorization.

Tenant isolation spans multiple layers:

- **Identity isolation:** identifying the user, service account, or workload calling the API.
- **Membership and authorization:** verifying which tenants the principal belongs to, and what roles and permissions they hold in each tenant.
- **Data isolation:** scoping all data operations within a valid tenant context.
- **Resource isolation:** ensuring caches, files, search indexes, queues, jobs, quotas, and logs do not leak or mix data across tenants.
- **Operational isolation:** ensuring platform administrators, operators, and internal services access tenants only according to assigned duties and controlled workflows.

Tenant IDs are often UUIDs or unpredictable strings, but unpredictability is not an authorization control. A random ID can still leak through URLs, logs, exports, documentation, responses, or another valid request. Security must rely on server-side membership and policy, not on whether an attacker can guess an ID.

## 2. Why You Must Not Trust Tenant IDs from Body or Query

Suppose a user belonging to `TENANT-A` sends a request:

```http
GET /api/invoices?tenantId=TENANT-A HTTP/1.1
Authorization: Bearer <access-token>
```

If the caller changes it to:

```http
GET /api/invoices?tenantId=TENANT-B HTTP/1.1
Authorization: Bearer <access-token>
```

and the server returns data for the new value without verifying membership, the user can read tenant B's invoices.

The same vulnerability occurs with the request body:

```http
POST /api/invoices/search HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "tenantId": "TENANT-B",
  "status": "UNPAID"
}
```

Or with tenant IDs in the path and header:

```http
GET /api/tenants/TENANT-B/invoices/INV-900 HTTP/1.1
X-Tenant-ID: TENANT-B
Authorization: Bearer <access-token>
```

Body, query, path, and custom headers are all client-controlled inputs. Moving the tenant ID from the body to a header does not make it any more trustworthy.

### 2.1. Error-Prone Implementation Patterns

| Implementation Pattern | Problem |
|---|---|
| `repository.findByTenantId(request.tenantId())` | Client chooses the query scope directly |
| Use `tenantId` from query if present, otherwise fall back to token | Two sources of tenant context can conflict; easy for a branch to skip checks |
| Trust `X-Tenant-ID` because the gateway adds the header | Client can send a spoofed header if the gateway does not strip and overwrite incoming headers |
| Only check whether the tenant ID exists | Existence does not mean the principal is authorized to access it |
| Rely on unpredictable UUIDs instead of authorization | IDs can leak; unpredictability is not access control |
| Check tenant on the frontend | Users can call the API directly and tamper with requests |
| Filter by tenant only on list endpoints | Detail, update, delete, export, or bulk endpoints may still allow cross-tenant access |

## 3. Trusted Sources of Tenant Context

Tenant context must be constructed after authentication and membership verification. There is no single source that fits every architecture; what matters is that the client cannot assert its own tenant membership.

### 3.1. Authenticated Principal and Server-Side Membership

After verifying an access token or session, the server obtains a principal representing the user or workload. The principal may contain a subject ID and claims signed by a trusted issuer. The server looks up current memberships and permissions to determine which tenants the principal is allowed to act in.

Example data model:

```text
User
  id
  status

Tenant
  id
  status

TenantMembership
  user_id
  tenant_id
  status
  role
  permissions
```

A user can have multiple `TenantMembership` rows. When the user selects tenant A, the server verifies the principal's membership in A as well as tenant/membership status before creating the context. If membership has been revoked, the user cannot continue accessing tenant A simply by resending the old ID.

### 3.2. Tenant Claim in Access Tokens

Some systems issue access tokens bound to a specific tenant, such as a `tenant_id` claim. The resource server should trust this claim only after verifying the token's signature or introspection result, issuer, audience, expiration, and required claims. The token must also be issued for the right client/resource server and the right purpose.

However, the limitations of claims must be understood:

- A token containing tenant A only proves that the authorization server issued the token for tenant A at issuance time, according to the issuer's policy.
- If a user can switch tenants, a flow is needed to select a tenant and issue a new token/context based on membership.
- If membership or permissions are revoked, an old JWT may continue carrying the stale claim until expiration unless revocation, token versioning, or current-state checks are implemented.
- Never inject query/body claims into the principal or overwrite verified claims.

For tokens capable of accessing multiple tenants, a tenant list claim is only a policy input. The server must still verify that the selected tenant falls within the token's scope and current membership according to security requirements.

### 3.3. Tenant ID in Path/Header as a Selector

An API may need to accept the requested tenant in the path, such as `/api/tenants/{tenantId}/invoices`, or in the `X-Tenant-ID` header. This is useful when a user belongs to multiple tenants, but that value is only a *selector* telling the server which tenant the user wants to work in.

Proper workflow:

1. Authenticate the token/session and obtain a trusted principal.
2. Read the tenant selector from path/header/body if required by the API.
3. Verify that the tenant exists, is active, and the principal holds appropriate membership/permissions.
4. Create the tenant context from the server-verified result.
5. Use that context for all request processing; do not continue using the raw selector.

If an API gateway injects `X-Tenant-ID`, the gateway must strip any client-sent header of the same name before attaching the verified value. The application should still validate the trust boundary between gateway and service; never blindly trust a header just because its name looks internal.

### 3.4. Reject When No Clear Tenant Context Exists

For endpoints requiring a tenant, a missing context, invalid tenant, or unverified membership must result in rejection. Never fall back to a default tenant, the first tenant in a list, or the client-supplied tenant ID when a lookup fails.

Truly public endpoints that do not belong to any tenant should be designed separately. Never use a "no tenant" case to accidentally bypass tenant filters on endpoints meant to isolate data.

## 4. Workflow for Verifying and Creating Tenant Context

A typical processing flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate token/session]
    B --> C{Valid principal?}
    C -->|No| X[401 Unauthorized]
    C -->|Yes| D[Read tenant selector if required by API]
    D --> E[Look up membership and tenant status]
    E --> F{Allowed to use tenant?}
    F -->|No| Y[403 or 404 per policy]
    F -->|Yes| G[Create server-side tenant context]
    G --> H[Function and object authorization]
    H --> I[Tenant-scoped data read/write]
    I --> J[Safe response and audit]
```

A tenant context can contain:

```java
public record TenantContext(
        UUID tenantId,
        UUID subjectId,
        Set<String> permissions,
        String requestId) {
}
```

This is internal data created by the server after verification; never deserialize `TenantContext` directly from a request body. For workloads/service accounts, the subject may be a client/workload ID rather than a user ID. Membership policy must reflect the exact principal type.

### Example Context Resolver Service

```java
public TenantContext resolveTenantContext(
        AuthenticatedPrincipal principal,
        UUID requestedTenantId,
        String requestId) {

    TenantMembership membership = membershipRepository
            .findActiveBySubjectAndTenant(
                    principal.subjectId(), requestedTenantId)
            .orElseThrow(AccessDeniedException::new);

    if (!tenantRepository.isActive(requestedTenantId)) {
        throw new AccessDeniedException("Tenant is unavailable");
    }

    return new TenantContext(
            requestedTenantId,
            principal.subjectId(),
            membership.permissions(),
            requestId);
}
```

This example assumes `AuthenticatedPrincipal` was created by the framework after authentication. In production systems, also verify principal type, account status, membership expiration, tenant policies, and specific permissions. External error messages should avoid leaking whether a tenant exists if that information is sensitive.

## 5. Applying Tenant Context to Every Query

Once the context is created, repositories and services must read the tenant ID from the context. Never pass an arbitrary tenant ID from the controller down through layers hoping every layer validates it properly.

### 5.1. Always Scope Queries by Tenant

List query:

```java
public Page<Invoice> listInvoices(
        TenantContext context,
        InvoiceStatus status,
        Pageable pageable) {

    return invoiceRepository.findByTenantIdAndStatus(
            context.tenantId(), status, pageable);
}
```

Detail/update/delete queries must also include the tenant:

```java
public Invoice getInvoice(TenantContext context, UUID invoiceId) {
    return invoiceRepository
            .findByIdAndTenantId(invoiceId, context.tenantId())
            .orElseThrow(NotFoundException::new);
}
```

For updates, a single statement with a tenant predicate avoids a time window between reading and writing:

```sql
UPDATE invoice
SET status = :new_status
WHERE id = :invoice_id
  AND tenant_id = :tenant_id;
```

Check the affected row count. If zero rows were affected, return the result per policy; never run a second update filtering only by `id`.

### 5.2. Never Trust Tenant ID in Creation Payloads

When creating an invoice, the tenant ID must come from the context:

```java
public Invoice createInvoice(
        TenantContext context,
        CreateInvoiceRequest request) {

    Invoice invoice = new Invoice();
    invoice.setTenantId(context.tenantId());
    invoice.setCustomerId(request.customerId());
    invoice.setAmount(request.amount());
    invoice.setCurrency(request.currency());

    return invoiceRepository.save(invoice);
}
```

`CreateInvoiceRequest` does not need a `tenantId` field. If the API contract requires this field for compatibility, the server must compare it against the verified tenant context and reject mismatches; never let the request value overwrite the context.

### 5.3. Checking Objects Within a Tenant

A tenant filter is the first layer, not sufficient on its own to protect every object within the same tenant. User A in tenant X may still not be authorized to view user B's invoice in the same tenant. Therefore, combine:

- Tenant scope: the object belongs to the current tenant.
- Object authorization: the principal has an ownership, assignment, or delegation relationship with the object.
- Function authorization: the principal holds permission to perform the action.
- Business policy: object state and business rules allow the operation.

For example, `findByIdAndTenantId` blocks cross-tenant access, but if a user can only view their own invoices, the query or policy also needs an owner/customer predicate.

## 6. Tenant Constraints at the Database Layer

The application must enforce tenant checks in services/repositories; the database can add a protective layer to reduce the impact if a query omits a filter.

### 6.1. Tenant-Aware Keys and Relational Constraints

For tables containing tenant data, store `tenant_id` explicitly and create appropriate indexes. If a relationship between two tables must remain within the same tenant, use composite keys or composite foreign keys so the database rejects cross-tenant links.

Example:

```sql
CREATE TABLE customer (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE invoice (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    customer_id UUID NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, id)
);
```

The composite foreign key prevents an invoice in tenant A from accidentally referencing a customer in tenant B, even if both tables have their own IDs. Design indexes and query plans appropriately for actual workloads.

### 6.2. Row-Level Security

Some databases, such as PostgreSQL, support Row-Level Security (RLS). Policies can restrict rows based on a tenant context set within the transaction. Illustrative example:

```sql
ALTER TABLE invoice ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_policy ON invoice
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
```

The application must set the context inside the transaction before querying:

```sql
SET LOCAL app.tenant_id = '...verified-tenant-uuid...';
```

`SET LOCAL` scopes the value to the transaction, reducing the risk of context leaking across the connection pool once the transaction ends. Ensure all tenant queries run inside a transaction where the context is set; when no context is set, the policy must deny access. Never use a database role with RLS bypass privileges for normal application traffic. Table owners, superusers, and `BYPASSRLS` configurations can have special behavior; test using the exact database role used in production.

RLS is defense in depth, not a substitute for membership, function authorization, or object authorization. If the application can arbitrarily set `app.tenant_id` from client data, RLS is logically bypassed as well. Set this value only from a server-verified tenant context.

## 7. Tenant Isolation Outside the Database

A system can query the database for the right tenant and still leak data via cache, files, search, queues, or jobs. Tenant context must accompany the request across all of these components.

### 7.1. Cache

Cache keys must include the verified tenant ID and necessary authorization factors. Example:

```text
invoice:{tenantId}:{invoiceId}
invoice-list:{tenantId}:{filterHash}:{page}
```

Never key solely by `invoiceId` if IDs are not guaranteed globally unique or if content also depends on user permissions. For personalized responses, the cache key may require a subject/permission version, or shared caching should be avoided altogether. When permissions or memberships change, invalidate related caches or ensure stale permission views are not served.

### 7.2. Object Storage and Files

Storage paths must be namespaced by tenant or use server-side ownership metadata, for example:

```text
tenants/{tenantId}/invoices/{invoiceId}/document.pdf
```

Never let clients choose arbitrary buckets/keys and serve files merely because they know the URL. On download, the server must verify the tenant context and document permissions before issuing a signed URL (pre-signed URL). Signed URLs need short lifetimes, least privilege, and restriction to the exact object; if a URL leaks, anyone holding it can use it until it expires, so treat it as a bearer credential.

### 7.3. Search Indexes and Analytics

Every document in a search index must carry trusted tenant metadata. Queries must attach a tenant filter from the server context rather than relying solely on filters from the request body. Also check aggregations, facets, autocomplete, and exports because they can expose counts or metadata from other tenants. Shared analytics dashboards also require row-level filters and separate permissions.

### 7.4. Message Queues and Background Jobs

Messages/jobs must carry the tenant ID along with principal/service identity and correlation IDs, but consumers must not trust a message solely because it contains a `tenantId` field. Producers must construct payloads from a verified context; consumers must authenticate the message source, validate the schema, verify tenant/ownership per policy, and scope data before processing.

Example message:

```json
{
  "eventId": "EVT-9001",
  "tenantId": "TENANT-A",
  "invoiceId": "INV-100",
  "requestedBy": "USER-42",
  "eventType": "INVOICE_EXPORT_REQUESTED"
}
```

The consumer must look up the invoice by both `tenantId` and `invoiceId`, verify the job was created by an authorized principal, and reject forged messages trying to switch tenants. For long-running jobs, decide whether permissions are evaluated at creation time or execution time; sensitive operations typically require re-checking current membership/permissions at runtime.

### 7.5. Logs, Metrics, and Tracing

Verified tenant IDs may be logged for investigation, analysis, and quota tracking, but viewing access must be restricted and sensitive data excluded from logs. Never log raw tokens or secrets. Avoid unbounded-cardinality metric labels if the number of tenants is large; use appropriate analytical systems and limit identifying data.

## 8. Tenant Admins and Platform Admins

Not all admins share the same permissions:

- **Tenant administrator:** manages users, roles, configurations, and data within their own tenant.
- **Platform administrator:** operates the multi-tenant platform; tenant access must be restricted by duty, approval, time window, and auditing.
- **Operator/support:** may be granted temporary support access scoped to assigned tickets/tenants.

Never use a generic `ADMIN` role to bypass tenant filters. If cross-tenant support features exist, they require dedicated policies, strong authentication, access justification, short lifetimes, and full auditing. A platform admin should not automatically receive permission to read all business data; infrastructure operations can be separated from viewing customer data.

Impersonation or on-behalf-of tenant access must be designed as a separate privileged flow: who initiated it, which tenant, what reason, action scope, expiration, approver, and termination mechanism. Never silently switch tenant context mid-request or reuse a context from a prior request.

## 9. Risks When Tenant Context Leaks or Is Mishandled

### 9.1. Thread-Local and Uncleared Context

Some applications store tenant context in `ThreadLocal`. If context is not cleared after a request, a reused thread can carry the prior request's tenant into the next request. Set context inside a filter/interceptor with `try/finally`, always clear on exit, and test under thread pools.

With reactive stacks or asynchronous execution, threads can switch between steps; standard `ThreadLocal` does not propagate context safely. Use the framework's proper context propagation mechanism and ensure tenant contexts are neither lost nor mixed.

### 9.2. Connection Pools and Database Session State

If using session variables for RLS, set them locally within the transaction or reliably reset them. Leftover session-level settings on a reused connection can cause the next request to execute under the previous tenant. Test connection pools with alternating tenants and transaction rollbacks/exceptions.

### 9.3. Bulk Operations, Exports, and Reports

Export endpoints may use separate queries or background workers, bypassing normal repositories. Every query and exported file must be tenant-scoped; permissions must be verified both at request creation and during job execution. Enforce limits on record counts, execution time, size, and quotas to prevent one tenant from exhausting resources for others.

### 9.4. Errors and Side Channels

Do not return unnecessarily distinct error messages that reveal whether a tenant or object exists. Response timing, result counts, autocomplete, error details, and metrics endpoints can also leak metadata. Choose `403` or `404` consistently per policy and return only information the principal is allowed to know.

## 10. Testing Tenant Isolation

Tests must prove that tenant A cannot access tenant B's data by tampering with any input, and that all auxiliary flows preserve tenant context.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Body tampering | User A sends B's `tenantId` in JSON body | Rejected or field ignored per contract; no access to B |
| Query tampering | Change `?tenantId=A` to `?tenantId=B` | Membership is verified; no access to B |
| Path tampering | Change `/tenants/A/...` to `/tenants/B/...` | Server verifies selector against principal |
| Header spoofing | Send `X-Tenant-ID: B` or duplicate headers | Header is not trusted unverified; gateway strips/overwrites spoofed input |
| Missing context | Omit tenant selector or token lacks valid tenant | Rejected per contract; no unintended default tenant selected |
| Cross-tenant object | Use B's invoice ID within tenant A | Cannot read, update, or delete |
| Create tampering | Send creation body with `tenantId: B` | Record assigned tenant from context A or request rejected |
| Bulk/export | Export large list while adding another tenant's filter | No out-of-tenant data included |
| Cache poisoning/leak | Requests from A and B with same object key/filter | Cache does not serve another tenant's content |
| File access | Use another tenant's object key or pre-signed URL | URL not issued / file cannot be downloaded |
| Async job | Modify tenant ID in message or run job after membership revocation | Consumer verifies source and permissions per policy |
| RLS | Run query missing tenant filter under application DB role | RLS still restricts rows to the right tenant |
| Connection reuse | Request A then B on the same pool/thread | No tenant context leaked between the two requests |
| Privileged admin | Platform admin accesses tenant without assignment/approval | Rejected and audited per policy |

Create test data with at least two tenants, each with its own object IDs and users. Run tests through real security filters, services, repositories, caches, and storage in the test environment. Do not test only the controller; bugs frequently hide in secondary queries, exports, consumers, or caches.

## 11. Pre-Release Design Checklist

- [ ] Tenant IDs from body/query/path/header are treated as untrusted selectors.
- [ ] Principal is authenticated before resolving tenant context.
- [ ] Membership, tenant status, and permissions are verified on the server.
- [ ] Tenant context is created by the server and passed explicitly across processing layers.
- [ ] All list/detail/update/delete/bulk/export queries are tenant-scoped.
- [ ] Tenant ID on new records is taken from context, never directly from the payload.
- [ ] Object ownership/assignment is checked within the same tenant.
- [ ] Database has appropriate indexes/constraints; consider RLS as an additional defense layer.
- [ ] RLS cannot be bypassed by the application DB role; transactions and connection pools are tested.
- [ ] Cache keys, file paths, search indexes, messages, and background jobs all preserve tenant scope.
- [ ] Tenant admins, platform admins, and operators have separate policies; privileged access is audited.
- [ ] Context is properly cleared/propagated across thread pools, reactive flows, and async jobs.
- [ ] Tests cover body/query/path/header tampering, cross-tenant objects, cache, storage, queues, and RLS.
- [ ] Logs exclude tokens/secrets and record only necessary tenant metadata.

Tenant isolation is not achieved by hiding tenant IDs or using unpredictable IDs. The server must authenticate the principal, verify membership and permissions in the requested tenant, construct a trusted context, and enforce that context at every data and resource access point. When tenant context is controlled end-to-end from the HTTP request to the database, cache, storage, and background jobs, modifying a value in the body or query string cannot expand the caller's access scope.
