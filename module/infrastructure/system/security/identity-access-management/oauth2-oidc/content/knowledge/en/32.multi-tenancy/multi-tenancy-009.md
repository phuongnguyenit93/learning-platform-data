# Preventing Cross-Tenant Access When Tokens Remain Valid

In a multi-tenant system, multiple organizations share one application and one API infrastructure. A user's access token may be validly signed, unexpired, and carry appropriate scopes, yet the request must still not be allowed to read another tenant's data. A token signature proves that the token was issued by a trusted issuer and has not been tampered with; it does not prove the caller may access every tenant or every record.

With OAuth 2.0 and OpenID Connect (OIDC), the system must combine token verification with checks on tenant context, membership, business permissions, and per-object authorization. This lesson focuses on binding tokens to the active tenant and preserving tenant boundaries across APIs, databases, caches, queues, and background tasks.

## 1. Why Can Valid Tokens Still Cause Cross-Tenant Access?

Suppose user `user-17` is a member of two tenants: `northwind` and `contoso`. The application completes sign-in and receives a validly signed access token. While the user is working in `northwind`, the frontend sends a request to fetch orders. If the API checks only signature, expiration, and scope `orders:read`, and then executes `GET /orders/contoso-order-91` without checking which tenant owns the order, the user can read `contoso`'s data.

This is a tenant-level or object-level authorization failure, commonly associated with Insecure Direct Object Reference (IDOR) or Broken Object Level Authorization (BOLA). A valid token authenticates credentials and some coarse permissions; the application must still determine which tenant owns the resource and whether the principal has permissions on that resource.

Common root causes:

- The API trusts `tenant_id` sent by the frontend in query, path, or header without checking it against a verified context.
- The token carries only generic scopes like `orders:read` without binding to a specific tenant, and the API treats the scope as sufficient proof to access all tenants.
- The user belongs to multiple tenants, yet the application fails to bind requests to the selected tenant.
- Data queries filter by `resource_id` while omitting the tenant predicate.
- Caches, queues, or background tasks use keys lacking a tenant ID, causing one tenant's data or jobs to leak to another tenant.
- Internal services trust tenant headers forwarded by a gateway or client without verifying source and integrity.

## 2. Identity and Permission Layers in Multi-Tenant Systems

A multi-tenant request involves several concepts that must remain separate:

| Concept | Meaning | Example |
|---|---|---|
| Issuer (`iss`) | Authorization server issuing the token | `https://identity.example.com/` |
| Subject (`sub`) | User or workload represented by the token | `user-17` |
| Client (`client_id`) | Application requesting the token | `web-console` |
| Tenant | Organization or data space on which the request operates | `northwind` |
| Audience (`aud`) | Resource server permitted to receive the token | `https://api.example.com/orders` |
| Scope/permission | Type of operation granted | `orders:read` |
| Resource/object | Specific record or resource | `order-91` belonging to `northwind` |

Never conflate these values. `sub` identifies the subject within the issuer's scope; tenant identifies the data space; `client_id` identifies the application; `aud` identifies the receiving API; scopes describe API-level permissions. Final access rights also depend on membership and policies for the specific object.

For example, `user-17` may belong to both `northwind` and `contoso`, yet the current token was issued solely for tenant `northwind`. The API must not automatically switch to `contoso` simply because the user holds membership there. The user must go through a tenant selection/switching workflow supported by the application and authorization server, after which the API must verify the new token's tenant context.

## 3. Verifying Tokens Before Reading Tenant Claims

Tenant claims are trustworthy only after the resource server verifies the token per the exact profile. For JWT access tokens, the API must verify at minimum:

1. Valid signature using a key from a trusted configured issuer.
2. Signing algorithm on the allowlist; never take arbitrary key sources from token headers.
3. `iss` matches the expected issuer exactly.
4. `aud` contains the current resource server.
5. `exp`, `nbf` (if present), and time rules are satisfied.
6. The token is an access token matching the profile accepted by the API, not an ID Token sent by mistake.
7. Required scopes or permissions for the endpoint are granted.

Only after these steps should the API read the signed, verified tenant claim. Never decode the payload and read `tenant_id` before verifying the signature. Arbitrary JWTs can be forged; Base64URL decoding is not verification.

If using opaque tokens, the resource server needs introspection or a trusted lookup mechanism to confirm the token is `active` and fetch allowed metadata. `active: true` still does not automatically grant tenant access. The API must verify audience, scopes, tenant context, and object permissions per its contract.

## 4. Binding Tokens to Tenant Context

The system needs explicit rules to determine which tenant a token represents in the current request. It can use a custom claim emitted by the authorization server, such as `tenant_id` or a namespaced claim:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-17",
  "aud": "https://api.example.com/orders",
  "client_id": "web-console",
  "scope": "orders:read orders:create",
  "https://api.example.com/claims/tenant_id": "northwind",
  "exp": 1796386600
}
```

This is an illustrative extension claim, not a standard OAuth/OIDC claim name. The issuer and resource server must agree on the claim's name, data type, semantics, and scope in their contract. Never infer a tenant from an email domain, display name, or unauthenticated header.

A secure tenant context must answer:

- Which tenant does the token represent in this transaction?
- Does the subject hold an active membership in that tenant?
- Is this client or workload permitted to operate in that tenant?
- Do the scopes and permissions allow the requested operation?
- Does the specific object belong to that tenant context?

The API may accept a tenant ID in the route, such as `/tenants/northwind/orders`, to specify the requested resource. However, route values are client-supplied inputs, not proof of access rights. The API must compare them against the verified tenant context and check membership/policy. If the route tenant differs from the token-bound tenant, the request must be rejected unless the authorization model explicitly allows a multi-tenant scope.

### Single-Tenant Claims vs. Multi-Tenant Tokens

For many applications, the simplest and easiest-to-control approach is binding each access token to one tenant context. When the user switches tenants, the client runs the appropriate token issuance workflow to receive a token with the new tenant context. This reduces ambiguity when resource servers process requests.

Some systems issue tokens carrying a list of tenants or multi-tenant permissions. If choosing that model, the token must clearly express the permitted tenant set and the permission scope per tenant. The API must confirm the target tenant is in the granted set and never infer that membership in one tenant grants access across all tenants. Multi-tenant tokens also increase blast radius if leaked and complicate caching, auditing, and revocation.

## 5. Membership and Permissions Must Be Checked per Tenant

One subject can hold different roles across tenants. For instance, the same user is `tenant_admin` in `northwind`, `viewer` in `contoso`, and holds no permissions in `fabrikam`. Thus, a global role in the token is insufficient to decide permissions in each tenant when memberships are tenant-scoped.

Illustrative membership data model:

| user_id | tenant_id | role | status |
|---|---|---|---|
| `user-17` | `northwind` | `tenant_admin` | `active` |
| `user-17` | `contoso` | `viewer` | `active` |
| `user-17` | `fabrikam` | `editor` | `suspended` |

When receiving a request in tenant `northwind`, the API must identify the principal from the verified token and then check membership for `(issuer, subject, tenant)` and current status per policy. Never take roles sent by the frontend or rely solely on a global role inside the token.

Roles/scopes inside tokens can reduce lookups, yet you must account for propagation delay when permissions change. If a user is removed from a tenant or downgraded, old tokens may still carry earlier claims until expiration. For sensitive actions, systems may need live membership checks, permission versioning, introspection, revocation, or short TTLs to shrink the stale-permission window.

Decision logic should combine:

```text
allow(request) =
    valid_access_token
    AND expected_issuer
    AND expected_audience
    AND token_tenant == requested_tenant
    AND active_membership(subject, requested_tenant)
    AND required_scope_granted
    AND object_belongs_to_tenant(resource, requested_tenant)
    AND business_policy_allows(subject, action, resource)
```

This is a conceptual logic model. Depending on the system, there may also be actor/workload policies, device conditions, consent, time bounds, or sender constraints. All mandatory conditions must be evaluated on the trusted side.

## 6. Object-Level Tenant Checks: Preventing IDOR/BOLA

Cross-tenant flaws often occur when an API checks endpoint-level permissions yet forgets to verify the specific record. For example, an endpoint requires `orders:read` and then runs:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

This query filters only by `order_id`. If the user swaps the URL ID to another tenant's order, the API can return data even though the token is completely valid.

A safer query must bind the tenant directly inside the retrieval condition:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

`authorized_tenant_id` must come from a verified tenant context and evaluated policy, never directly from body or query string. Filtering right inside the query avoids loading the record first and forgetting the tenant check in another code branch.

When creating data, the tenant ID must likewise be assigned from the trusted context:

```text
function createOrder(request, principal, tenantContext):
    require(principal.hasScope("orders:create"))
    require(tenantContext.isActiveMember(principal.subject))

    order = new Order(
        tenant_id = tenantContext.tenantId,
        customer_id = validateCustomerInTenant(request.customerId, tenantContext),
        items = validateItemsInTenant(request.items, tenantContext)
    )
    save(order)
```

Never take `tenant_id` from the payload and persist it blindly. If an API requires the client to specify a tenant, verify that the tenant is permitted by the token and membership before creating the record. All relationships—such as customer, product, invoice, and attachments—must also be checked for the same tenant; an order belonging to the right tenant that references another tenant's customer is still a data isolation flaw.

## 7. Maintaining Tenant Boundaries in Databases

API-layer checks are essential, yet they can be overlooked when adding new endpoints or queries. The database can provide an additional layer of protection.

### Shared Database, Shared Schema

Multiple tenants share tables, and every tenant-scoped table has a `tenant_id` column. This saves infrastructure, yet requires every read/write query to include a tenant predicate. Best practices:

- Include `tenant_id` in every table holding tenant-scoped data.
- Create appropriate composite indexes, such as `(tenant_id, order_id)`.
- Use foreign keys or constraints so relationships between records cannot cross tenants mistakenly.
- Apply Row-Level Security (RLS) if the database supports it and the operational model fits.
- Set tenant context per transaction and reset context when returning connections to the pool.
- Test raw SQL queries, batch jobs, migrations, and reports outside the ORM.

### Shared Database, Separate Schemas

Each tenant gets its own schema within the same database. This introduces a namespace separation layer, yet the application must still resolve the right schema from a trusted tenant context. Never concatenate schema names from unverified inputs; use a configuration mapping and check permissions before selecting the schema.

### Dedicated Database per Tenant

Each tenant has its own database or cluster, establishing a stronger boundary at the cost of higher operational, migration, backup, monitoring, and connection management overhead. Services must resolve the right database from a trusted mapping and never allow clients to specify arbitrary connection strings or databases.

No single storage model fits every system. Regardless of model, the API must still verify principal, tenant context, and business permissions; database isolation is an additional layer, not a replacement for authentication and authorization.

## 8. Row-Level Security and Transaction Context

With a shared schema, Row-Level Security can force all queries to see only rows matching the active tenant context. Conceptual PostgreSQL example:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_orders
ON orders
USING (tenant_id = current_setting('app.tenant_id')::text)
WITH CHECK (tenant_id = current_setting('app.tenant_id')::text);
```

The application sets `app.tenant_id` after verifying token and membership, within the same transaction as business queries. This is an illustrative example; configure database roles, owner/bypass-RLS permissions, unset-setting handling, and proper context cleanup. A role with `BYPASSRLS` or a table missing an enabled policy can defeat this protection.

With connection pooling, a connection can be reused for another tenant's request. If a session variable lingers, the subsequent request could execute under the prior tenant context. Use transaction-scoped settings or guaranteed resets at transaction end; if tenant context cannot be established, queries must fail closed.

Never allow a request to set a database session variable to an arbitrary tenant before authorization completes. The value must originate from a backend-verified context, not from client-controlled headers or bodies.

## 9. Tenant Isolation in Caches, Queues, and Background Tasks

Tenant boundaries do not end at the database. Many cross-tenant bugs appear in caches, object storage, message brokers, search indexes, and background workers.

### Caches

Cache keys must include tenant context whenever data is tenant-dependent. Example:

```text
orders:{tenant_id}:{order_id}
tenant-config:{tenant_id}
permissions:{issuer}:{subject}:{tenant_id}:{policy_version}
```

If a cache uses only `order_id`, two tenants can accidentally read the same entry when IDs collide or namespaces are not global. Permission caches must also account for tenant, issuer, subject, and policy version. When membership or permissions change, ensure an appropriate invalidation strategy exists.

Never use a client-supplied tenant ID as a cache namespace before verifying permissions. If cache keys are built from an untrusted tenant context, attackers can probe or pollute another tenant's cache keys.

### Queues and Events

Internal messages or events must carry the verified tenant context along with correlation IDs and necessary business identifiers. Consumers must verify message origin, schema, and tenant/resource mappings; never trust `tenant_id` inside a payload simply because the message arrived from a broker.

Event example:

```json
{
  "event_type": "order.created",
  "tenant_id": "northwind",
  "order_id": "order-91",
  "correlation_id": "txn-7f31a2c9"
}
```

The consumer must verify that `order_id` genuinely belongs to `tenant_id` in the event and access only that tenant's resources. Workload publish/consume permissions should also be restricted by topic, queue, or tenant partition where appropriate.

### Background Jobs and Schedulers

Jobs running asynchronously after a request may no longer have the original access token. Persist the authorized tenant context at job creation time along with actor, purpose, and minimal required permissions. Workers must verify the job came from a trusted queue, check tenant status, and execute operations inside a transaction bound to the exact tenant.

Never use a global tenant variable inside a multithreaded worker. Each job must receive its own explicit context and clear it after processing. If a batch job processes multiple tenants, iterate per tenant with an isolated context and explicit transaction boundaries.

### Object Storage and Search

Object keys, buckets, prefixes, and search indexes must be namespaced per tenant or enforce tenant-checking policies on every operation. Never let clients construct arbitrary keys to read another tenant's files. Pre-signed URLs are also credentials: restrict object, action, and duration, and issue them only after verifying permissions on the tenant-owned object.

## 10. Switching Tenants and Issuing New Tokens

Multi-tenant users frequently need to switch tenants within the same application. This workflow must transition the tenant context in a controlled manner.

Reference flow:

1. The user selects a tenant from the system-permitted list.
2. The backend verifies current membership for `(issuer, subject, tenant)` and account/tenant status.
3. The application requests a token matching the selected tenant context via an authorization server-supported mechanism—such as a new authorization request, Token Exchange, or a specified token issuance flow.
4. The authorization server verifies client, subject, tenant selection permission, and policy; issues a token with appropriate audience/scopes/tenant context.
5. The client replaces the old token/session context with the new context in a way that avoids mixing in-flight requests.
6. APIs verify the new token and check tenant context on every request.

Never simply swap `X-Tenant-ID` on the frontend while continuing to use the old token without API binding checks. If the token is bound to `northwind`, a request carrying `X-Tenant-ID: contoso` must be rejected or require an explicit authorization flow.

When switching tenants, handle concurrent requests, other tabs, client-side caches, and displayed data. An in-flight request from the prior tenant must not write data into the new tenant's state or cache. Attach a tenant context/version to client state and cancel pending requests upon switching tenants.

## 11. Multi-Issuer or Federation Scenarios

A system may trust multiple identity providers. Subject IDs are not necessarily globally unique; identical `sub` values from two issuers can represent two different identities. The principal key should include `(iss, sub)`.

Tenant mappings must be governed by identity source and federation policy. Never infer tenant from `iss` if a single issuer serves multiple organizations. Likewise, never treat an email domain as proof of membership, because domains can be shared, changed, or unverified.

If multiple issuers emit custom tenant claims, the resource server must specify which issuers are permitted to emit those claims and how they map to internal tenants. Same-named claims from untrusted issuers must be rejected. During issuer transitions or account linking, verify subject and membership conflicts before merging data.

## 12. Auditing and Telemetry Without Leaking Tenant Data

Audit logs must show who did what in which tenant without logging raw tokens or full business payloads. An event might include:

```json
{
  "event": "order.read.denied",
  "issuer_alias": "primary-idp",
  "subject_ref": "pseudonymous-user-ref",
  "tenant_id": "northwind",
  "resource_type": "order",
  "resource_ref": "order-91",
  "decision": "deny",
  "reason_code": "tenant_mismatch",
  "correlation_id": "txn-7f31a2c9"
}
```

The event above is an example; `subject_ref` should follow pseudonymization policies and should not be an email or access token. Audit log read access must also be restricted by tenant and operational role. Support staff for one tenant must not implicitly view logs containing another tenant's data.

Never use arbitrary tenant IDs or subjects as high-cardinality metric labels. Metrics can use bounded-value sets like `tenant_tier`, `client_class`, `decision`, or error categories. To investigate a specific request, use a correlation ID in log/trace systems protected by access control and retention policies.

## 13. Testing Cross-Tenant Access Prevention

Tests must prove that a Tenant A request cannot read or modify Tenant B's data even while User A's access token remains valid.

### Testing APIs and Object-Level Authorization

- Use two test tenants with recognizable yet non-overlapping resource IDs.
- Create a user belonging only to Tenant A, a user belonging to both A and B with different roles, and a user whose membership was removed.
- Use A's valid token to access a resource ID belonging to B; expect denial or a response that does not disclose existence per API policy.
- Try altering tenant in path, query, body, and header; no value may bypass the verified tenant context.
- Test read, create, update, delete, export, download, and bulk operations.
- Test nested relationships: order, customer, invoice, attachments, and owner must share the same tenant or have an explicitly authorized sharing relationship.

### Testing Data and Infrastructure

- Execute direct queries, ORMs, raw SQL, stored procedures, reports, and batch jobs with different tenant contexts.
- Test RLS when context is unset, mis-set, connections are reused, and database roles hold elevated privileges.
- Use identical synthetic resource IDs in two tenants to verify cache keys always include tenant.
- Send messages with tampered `tenant_id` or mismatched resource IDs; consumers must reject.
- Verify concurrent workers executing jobs across tenants do not share context.
- Attempt accessing another tenant's object storage keys and pre-signed URLs.
- Verify search indexes, export files, and backups respect tenant boundaries.

### Testing Permission Changes

- Remove membership or downgrade a role while an old access token remains unexpired.
- Verify sensitive APIs reflect changes within the defined SLA via membership lookups, policy versioning, revocation, or TTLs.
- Switch tenants while a request is in flight and confirm stale results are not attached to the new context.
- Test tokens with wrong issuer, audience, tenant claim, or scopes.

## 14. Common Design Mistakes

- **Trusting tenant ID from the frontend:** clients can tamper with headers/paths/bodies. Tenant context must be checked against tokens and membership.
- **Checking only signature and scopes:** a valid token does not prove a resource belongs to the current tenant. Enforce object-level authorization.
- **Using global roles across all tenants:** one user can hold different roles per tenant. Permissions must be evaluated inside the tenant context.
- **Filtering tenant only on select endpoints:** export, bulk, download, or background job endpoints are easily missed. Use shared policy enforcement and test every access path.
- **Querying by standalone ID:** leads to IDOR/BOLA. Include tenant predicates in queries and data relationships.
- **Cache keys missing tenant:** can serve data from another tenant. Namespace caches by tenant and subject/resource where appropriate.
- **Blindly trusting internal messages:** queues may carry malformed messages or come from compromised workloads. Authenticate sources and verify tenant-resource mappings at consumers.
- **Not updating permissions while tokens remain unexpired:** stale memberships in claims may keep being accepted. Define TTLs and mechanisms to reflect permission changes.
- **Using `sub` as a global identifier:** multiple issuers can emit identical values. Use the `(iss, sub)` pair.
- **Using email domains to infer tenants:** domains are not authorization proof. Use verified memberships and mappings.

## 15. Design and Operations Checklist

Before launching a multi-tenant API to production, teams should confirm:

- [ ] Access tokens are fully verified: signature/active state, issuer, audience, expiration, and token type.
- [ ] Tenant context is derived from verified claims or trusted mappings; never trust client-supplied tenant IDs.
- [ ] Subjects are identified by `(issuer, subject)`; membership is checked in the active tenant.
- [ ] Scopes/roles are evaluated per tenant and specific operation.
- [ ] Every tenant-scoped data query carries a tenant predicate or equivalent RLS layer.
- [ ] Record creation/updates assign tenant from verified context; cross-record relationships also verify tenant.
- [ ] Cache keys, queue messages, events, search indexes, object storage, and background jobs preserve tenant boundaries.
- [ ] Gateways/proxies block clients from spoofing tenant headers; backends trust metadata only from authenticated sources.
- [ ] Membership/role changes have clear propagation SLAs and are tested while old tokens remain valid.
- [ ] Tenant switching issues or selects appropriate tokens/contexts, handles concurrent requests, and clears client caches.
- [ ] Audit logs capture tenant and required decisions without storing tokens or unnecessary personal data.
- [ ] Negative cross-tenant tests cover read/write/delete/export/download, caches, queues, and jobs.
- [ ] Alerts exist for denials caused by tenant mismatches and anomalous cross-tenant access attempts.

Tenant boundaries must be upheld everywhere data and permissions flow. A valid token is a necessary condition to authenticate a request, while tenant access requires a trusted tenant context, active membership, appropriate scopes, and verification that the resource belongs to the exact tenant. Only when APIs, databases, caches, queues, and workers enforce these conditions together can a system consistently prevent cross-tenant access.
