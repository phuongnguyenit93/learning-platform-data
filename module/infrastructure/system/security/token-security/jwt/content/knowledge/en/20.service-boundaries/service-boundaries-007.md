# Tenant Claims and Preventing Cross-Organization Privilege Leakage

## 1. Why must tenant boundaries be enforced across multiple layers?

In a multi-tenant system, a single platform serves multiple organizations (tenants) on shared infrastructure. A user may belong to one or more organizations; each organization has its own data, members, roles, and policies.

JWTs typically carry the principal's identity and part of the permission data. Systems may add a tenant claim to specify the organizational context for which the token was issued. However, **a tenant claim is only an input to authorization decisions; it does not by itself create a data isolation boundary**.

Cross-tenant privilege leakage occurs when a request is properly authenticated, yet the application applies the wrong organizational context. Examples:

- A user in Tenant A sends their valid token but changes the invoice ID to an ID belonging to Tenant B.
- An API reads `tenant_id` from the request body or header and directly uses it to query data.
- An internal service trusts `X-Tenant-ID` sent by a caller without checking whether the caller is permitted to operate in that tenant.
- A cache uses only resource ID as the key without including tenant in the key, causing A's data to be returned to B.
- A background job is created in Tenant A, yet a worker processes it under Tenant B's context or a default context.
- An `admin` role is interpreted as platform-wide authority even though it is only an admin role within a single tenant.

Proper protection combines JWT verification, membership checks, binding tenants to resources, service-level authorization, and isolation in databases/caches/queues. A token with a valid signature can still be misused across tenants if these layers are inconsistent.

This lesson belongs to the **Service Boundaries** chapter of the **Security - JSON Web Token (JWT)** course (`SECURITY_TOKEN_SECURITY_JWT`). Content applies to multi-tenant architectures and JWT/JOSE in general, independent of Java, Spring Security, or any specific framework.

## 2. What is a tenant claim?

A tenant claim is a system-defined claim expressing the token's tenant context. JWT does not prescribe a universal tenant claim carrying identical semantics across all products.

Some systems use names like:

- `tenant_id`
- `org_id`
- `organization`
- `tid`

These are usually custom/private claims defined by an organization's profile. Two systems using the same claim name may still interpret it differently. Therefore, the issuer and resource servers must agree on the claim's name, data type, issuing source, and semantics.

### 2.1. Use stable identifiers, not display names

Use a stable, opaque tenant identifier that conveys no sensitive business meaning, such as `tn_8f3a...`. Avoid using organization names, email domains, customer names, or display names as security identifiers.

Display names can change or collide. A tenant may rename, merge, or change domains while retaining the same internal ID.

Tenant IDs are not secrets. In standard JWS tokens, payloads are merely Base64url-encoded, so anyone holding the token can read claims. Never place personal data or secrets into tenant claims.

### 2.2. Tenant claims need an explicit contract

A profile should specify:

- Claim name and data type.
- Which system issues the Tenant ID.
- Whether the claim indicates the active tenant or a list of tenants where the principal holds membership.
- Whether the claim applies to the entire token or only a specific audience/service.
- Whether roles and scopes apply within that tenant or platform-wide.
- How revoked memberships, suspended tenants, or disabled users are handled.
- How versioning is managed when claim semantics change.

If multiple organizations or vendors exchange JWTs, consider collision-resistant namespaced claim names per an agreed profile. Never assume a custom claim name is a universal standard.

## 3. Tenant-scoped token model

A manageable design is issuing access tokens bound to **one active tenant context**. When the user switches tenants, the client requests a new token after the server verifies membership in the target tenant.

Example JWS payload:

```json
{
  "iss": "https://identity.example",
  "sub": "user-42",
  "aud": "billing-api",
  "iat": 1794859200,
  "nbf": 1794859200,
  "exp": 1794860100,
  "jti": "at-7d91c2",
  "client_id": "web-console",
  "tenant_id": "tn-8f3a",
  "scope": "invoice:read invoice:approve",
  "tenant_roles": ["billing-operator"],
  "token_use": "access"
}
```

This is a custom profile example, not a mandatory JWT claim set. Key points:

- `iss` identifies the trusted issuer.
- `sub` identifies the principal within the issuer's namespace.
- `aud` restricts which resource server may accept the token.
- `exp`, `nbf`, and `iat` support time validation.
- `jti` identifies the token; by itself it does not prevent replay.
- `tenant_id` identifies the token's tenant context.
- `scope` and `tenant_roles` carry meaning only within the specified tenant context.
- `client_id` can help distinguish the calling application, but does not replace subject identity or authorization.

With JWS, these claims are not encrypted. If concealing the payload is required, JWE can be used per an appropriate profile, though encryption does not replace tenant authorization checks.

### 3.1. One tenant per access token

Binding a token to a single tenant reduces ambiguity:

- Every request has a clear tenant context.
- Roles and scopes are evaluated within the same tenant.
- Caches and queries can take the tenant context from the verified token.
- When membership changes, the server can issue a new token for the appropriate tenant.
- Downstream services receive a concrete context instead of a broad list of permissions.

This approach is not mandatory for every system, but it is typically simpler than tokens carrying permissions across hundreds of tenants.

### 3.2. Why can tokens containing a list of tenants be dangerous?

A token with `tenant_ids: ["A", "B", "C"]` can be convenient, yet raises difficult questions:

- Is the user permitted to perform the exact same action in all tenants?
- Is the user's role in A the same as their role in B?
- Can membership be revoked before the token expires?
- Does a large list bloat the token and expose organizational relationships?
- Might services accidentally interpret the membership list as permission to access all resources?

If a multi-tenant token must be used, represent membership and permissions per tenant, restrict audience/scope, and still verify current membership for sensitive actions. Never infer global admin privileges just because a tenant appears in a list.

## 4. Token issuance: grant tenant context only after verifying membership

Clients can request switching to a specific tenant, yet must never self-assert authoritative tenant claims.

A token issuance flow should:

1. Authenticate the principal and client.
2. Receive the requested tenant from the tenant-selection flow.
3. Look up the principal's current membership in that tenant.
4. Check that the tenant is active, the account is not locked, and membership has not been revoked.
5. Determine roles/scopes within that exact tenant.
6. Check whether the client is permitted to request that audience and scope.
7. Issue a token with verified tenant context, specific audience, and appropriate lifetime.

Never take `tenant_id` from the client and copy it straight into the JWT. A client selecting a tenant is merely a request; the server must decide whether that request is valid.

### 4.1. Do not confuse membership with permissions

Membership only indicates that the principal has a relationship with a tenant. It does not automatically grant permission for every action.

For example, a user may be:

- `tenant-admin` in Tenant A.
- Strictly `invoice-reader` in Tenant B.
- Without any permissions in Tenant C.

The issuer must issue permissions per corresponding tenant. Do not use a global role like `admin` if that role actually applies only within one tenant.

### 4.2. Switching tenants must be an authorization decision

When a user selects Tenant B:

- The server verifies the user holds valid membership in B.
- The server issues a new token with `tenant_id = B` and B's roles/scopes.
- The client swaps its active token through a secure flow.
- APIs accept only the new token for subsequent requests.

Never alter the JWT payload on the client to change tenants. Changing claims invalidates the signature; if a system accepts a token after client-side tampering, that is a severe verification flaw.

## 5. Verifying tokens and establishing tenant context

The resource server must verify the token before using any claim as a basis for authorization.

### 5.1. Verification steps

- Check token format and the token type accepted by the endpoint.
- Verify the JWS signature or JWE authenticated decryption per policy.
- Accept only algorithms and key types on the allowlist.
- Select keys from the trust store/JWKS configured for the trusted issuer.
- Check `iss`, `aud`, `exp`, `nbf`, and token type.
- Check that the tenant claim exists, has the right type, and belongs to a valid namespace.
- Build an immutable tenant context from verified claims.
- Pass only this context into authorization and data access layers.

Never use decode-only token parsing to obtain `tenant_id`. Never trust `X-Tenant-ID` headers, query parameters, hostnames, or request bodies as an authoritative tenant source.

### 5.2. Requests with a tenant selector

An API sometimes needs to accept a tenant selector, such as a user picking a tenant in the URL or header. The selector can assist routing, but must be compared against the verified context.

Example:

```text
verified = verifyAccessToken(token, trustedPolicy)

tokenTenant = verified.claims.tenant_id
requestedTenant = request.path.tenantId

if requestedTenant != tokenTenant:
    reject()

authorizeWithinTenant(
    subject = verified.claims.sub,
    tenant = tokenTenant,
    action = "invoice:read"
)
```

If the token supports multiple tenants, replace the simple equality check with a per-tenant and per-action membership check. Never treat a client-supplied selector value as proof that the client has permissions in that tenant.

### 5.3. Tenant context must be passed explicitly

After verification, the service should build a context containing at minimum:

- Principal or service identity.
- Verified Tenant ID.
- Issuer and audience.
- Relevant scopes/roles.
- Correlation/request ID.
- Required delegation attributes, if any.

The context must be created at the authentication boundary and passed across layers under an explicit contract. Avoid reading tenant from global variables, uncleaned thread-locals, arbitrary request headers, or default values.

For asynchronous processing, pass the tenant context alongside authenticated jobs/messages and re-verify at the consumer.

## 6. Preventing IDOR/BOLA and cross-tenant access

A common bug occurs when an API verifies the token properly, yet queries resources strictly by ID.

Insecure example:

```text
invoice = database.findInvoice(request.invoiceId)
return invoice
```

If `invoiceId` belongs to Tenant B and a user in Tenant A knows that ID, the API may return B's data even though A's token is completely valid.

This is a form of IDOR/BOLA (Insecure Direct Object Reference / Broken Object Level Authorization).

The fix is binding the query to the verified tenant context:

```text
invoice = database.findInvoice(
    id = request.invoiceId,
    tenant_id = verifiedTenantContext.tenantId
)

if invoice is missing:
    rejectAsNotFound()

authorize(
    principal = verifiedPrincipal,
    tenant = verifiedTenantContext.tenantId,
    action = "invoice:read",
    resource = invoice
)

return invoice
```

Key points:

- Never check tenant only at the controller or gateway and assume all subsequent queries are safe.
- Every read, modify, delete, export, and data relationship operation must preserve the tenant boundary.
- Never let a valid ID in another tenant grant access.
- When creating resources, Tenant ID must come from the verified context or a verified parent relationship.
- For updates/deletes, the tenant condition must be part of the data operation itself or a protective transaction.

### 6.1. Enforcing tenant constraints in data relationships

Suppose an invoice belongs to Tenant A and a customer belongs to Tenant B. If the database only checks that `customer_id` exists, the application might inadvertently link data across two tenants.

Ensure relationships maintain tenant consistency, for example:

- Composite unique keys `(tenant_id, resource_id)` where appropriate.
- Foreign keys or constraints ensuring parent and child belong to the same tenant.
- Joins with tenant predicates on both sides.
- Updates/deletes with tenant predicates.
- Never allow clients to assign a child object's Tenant ID without authorization.

### 6.2. Tenant boundaries in the database

Multiple defense layers can be used:

- Queries always include a `tenant_id` predicate.
- Repository/data access layers require an explicit tenant context.
- Row-level security (RLS) if the database supports it and it fits the architecture.
- Database roles limiting access permissions.
- Constraints protecting data relationships.
- Auditing sensitive queries or operations by tenant.

RLS can serve as an additional defense layer, but tenant context must be safely set per transaction/connection without leaking context across connection pools. Never use RLS as an excuse to skip application-level authorization checks.

## 7. Distinguishing tenant roles, global roles, and service roles

One of the most dangerous mistakes is interpreting roles without scope.

| Authority type | Example | Scope |
| --- | --- | --- |
| Tenant role | `tenant-admin`, `invoice-approver` | Strictly within the specified tenant |
| Platform role | `platform-support`, `platform-security-admin` | Platform-wide or explicitly delegated tenants |
| Service/workload role | `billing-worker`, `report-exporter` | Actions the service is permitted to perform |
| Delegated role | Service permissions acting on behalf of subject | Strictly within the granted delegation and tenant context |

If a token carries `roles: ["admin"]`, the resource server does not know whether that admin is a tenant admin or a platform admin unless the profile explicitly defines it.

Express scope explicitly, for example:

```json
{
  "tenant_id": "tn-8f3a",
  "tenant_roles": ["tenant-admin"],
  "scope": "invoice:read invoice:approve"
}
```

If platform admins exist, use separate claims or policies with explicit namespaces and usage conditions. Never let `tenant-admin` in A be interpreted as admin authority in B.

### 7.1. Cross-tenant operational support

Support staff or platform operators sometimes need access to multiple tenants. This is a privileged capability and should not be modeled by issuing tokens with `tenant_id = *` for ordinary requests.

A secure flow should:

- Require a dedicated platform role and stronger authentication when needed.
- Record the target tenant, reason, and ticket/case.
- Grant temporary, narrowly scoped, short-lived access.
- Fully audit subject, actor, tenant, resource, and action.
- Potentially require approval or step-up authentication for sensitive data.
- Distinguish support actions from actions taken on behalf of a tenant user.

## 8. Tenant isolation between services

In a microservices architecture, a request may pass through the API gateway, identity service, billing service, reporting service, and storage service. Every service must understand and protect the tenant context.

### 8.1. Do not trust internal headers just because the request came from the internal network

A gateway may pass `X-Tenant-ID` to downstream services. This header is trustworthy only if:

- The gateway verified the token and established the tenant context.
- External clients cannot supply headers of the same name to bypass the gateway.
- The gateway-to-service connection is authenticated and protected.
- Downstream services trust headers only from authorized gateway identities.
- The tenant context is tied to the principal/delegation and cannot be arbitrarily altered.

In environments with service-to-service tokens, pass the tenant context via signed/authorized claims or context per profile, and have downstream verify audience, caller identity, and tenant authorization. Never forward the user's raw access token to all services if the token was not issued for those audiences.

### 8.2. Token exchange and delegation

A service may need to call another service with narrower permissions. When doing so, use token exchange or an appropriate delegation mechanism to issue a new token:

- Preserve the verified tenant context.
- Restrict audience to the downstream service.
- Narrow scope to the task at hand.
- Specify actor/caller and represented subject if supported by the protocol.
- Never escalate permissions just because an intermediary service has broader authority.
- Downstream services still check tenant and resource ownership.

Token exchange does not automatically guarantee tenant isolation; issuance policies for the new token and downstream checks still determine actual access.

### 8.3. Background jobs and message queues

Tenant context is frequently lost or corrupted when work runs asynchronously.

A message/job should contain:

- Tenant ID verified at creation time.
- Subject or service actor.
- Resource IDs to process.
- Job purpose and correlation ID.
- Token/delegation reference or authorization proof if required.
- Creation time and processing deadline.

The consumer must verify the producer, tenant context, and permissions on the resource before processing. Never fall back to a default tenant when a message lacks a tenant. Never let an untrusted message payload self-determine the tenant.

If a job may run for a long time, consider that membership or tenant status may have changed; revalidate according to the action's sensitivity.

## 9. Caches, search indexes, object storage, and logs must also isolate tenants

Tenant isolation does not stop at the primary database.

| Component | Common mistake | Prevention |
| --- | --- | --- |
| Cache | Key contains only resource ID without tenant | Include tenant in cache key and check ownership on read |
| Search index | Query lacks tenant filter or uses client-supplied filter | Filter with verified tenant context; check permissions per document |
| Object storage | Using predictable object keys or shared URLs unbound to tenant | Tenant-based prefixes/namespaces, policies, and short-lived signed URLs |
| File export | Worker generates file from resource ID without checking tenant | Bind job to tenant and verify before exporting |
| Message queue | Consumer processes messages missing or spoofing tenant context | Verify producer, schema, tenant, and resource ownership |
| CDN | Caching private responses by URL without identity/tenant | Avoid caching shared sensitive data; configure appropriate cache keys and policies |
| Logs/analytics | Sensitive tenant or user data exposed in broadly accessible logs | Minimize data, enforce access controls, and partition per policy |
| Metrics | Uncontrolled tenant labels leaking data or causing high cardinality | Use appropriate IDs, restrict labels, and control access |

### 9.1. Cache keys must include tenant context

Unsafe:

```text
cacheKey = "invoice:" + invoiceId
```

Safer:

```text
cacheKey = "tenant:" + verifiedTenantId + ":invoice:" + invoiceId
```

The tenant in the cache key must come from the verified context. Never read it directly from query parameters or untrusted headers.

Even when the cache key includes the tenant, still check authorization when retrieving data. Cache partitioning is a data isolation layer, not the final permission decision.

## 10. Tenant membership changes and stale tokens

JWTs are typically verified offline. Once an issuer issues a token, a resource server may continue accepting it until expiration if signature and claims remain valid.

This creates issues when:

- A user is removed from a tenant.
- A tenant is suspended or deactivated.
- A role is downgraded from admin to reader.
- An account is locked or an employee leaves the organization.
- A service integration is revoked.

Options:

1. **Short-lived access tokens:** reduce the window during which stale permissions remain valid.
2. **Introspection or authorization lookup:** check current token/membership state with the authorization server or policy service.
3. **Membership/policy version:** token carries a version; resource server compares against current version when operations require freshness.
4. **Revocation/denylist:** revoke specific tokens or sessions when needed.
5. **Event-driven invalidation:** publish cache/policy update events to services, paired with mechanisms for delayed or lost events.

There is no perfect solution for every system. The choice depends on data sensitivity, availability requirements, and tolerance for stale permissions remaining active for a window.

### 10.1. Membership version

Example token carrying:

```json
{
  "tenant_id": "tn-8f3a",
  "membership_version": 17,
  "exp": 1794860100
}
```

When a role or membership changes, the server increments the current version. The resource server compares the version in the token against the current version before sensitive actions. If they differ, the token is rejected or re-issuance is required.

This is a custom mechanism requiring synchronization and clear definition. If the resource server uses a long-cached version, incrementing the version will not take effect immediately. Define TTL, invalidation, and behavior when the policy service is unreachable.

## 11. Design mistakes that commonly lead to cross-tenant data leakage

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Trusting client-sent `tenant_id` | Client selects another tenant arbitrarily | Use verified claims and check membership |
| Verifying signature only, skipping tenant/resource checks | Valid token accesses another tenant's objects | Tenant-scoped authorization on every operation |
| Using unscoped `admin` role | Tenant admin becomes platform admin | Separate tenant roles from platform roles |
| Token with broad tenant list, lacking per-tenant permission checks | Authority from one tenant leaks into another | Tenant-scoped tokens or per-tenant membership/role checks |
| Filtering tenant only at API gateway | Downstream can query the wrong tenant | Each service enforces tenant boundaries independently |
| Cache keys lacking tenant | A's data returned to B | Tenant-aware cache keys and authorization |
| Background jobs not bound to tenant | Jobs process wrong data | Immutable context, verified at consumer |
| Tenant membership revoked while token remains long-lived | Stale permissions persist | Short TTL, introspection/version/revocation |
| Data joins lacking tenant checks | Links records across two organizations | Constraints and tenant-aware joins |
| Support accounts using wildcard permissions | Uncontrolled access to all data | Just-in-time access, narrow scopes, and auditing |

## 12. Tenant-based authorization check pattern

An access decision should simultaneously evaluate principal, tenant, action, and resource:

```text
function authorizeTenantResource(token, action, resourceId):
    claims = verifyTokenAndValidateClaims(token)

    tenantId = claims.tenant_id
    if tenantId is missing:
        reject()

    membership = membershipStore.get(
        subject = claims.sub,
        tenant = tenantId
    )

    if membership is inactive:
        reject()

    resource = resourceStore.get(
        id = resourceId,
        tenant = tenantId
    )

    if resource is missing:
        rejectAsNotFound()

    if not policyAllows(
        subject = claims.sub,
        tenant = tenantId,
        roles = membership.roles,
        scopes = claims.scope,
        action = action,
        resource = resource
    ):
        reject()

    return resource
```

This pseudocode emphasizes that a tenant claim does not replace membership and resource ownership. In some systems, membership may be cached or embedded into short-lived tokens; in that case, revocation latency must be accepted and controlled.

Never query a resource globally first and check tenant only at the display step. Queries and data mutations must include tenant predicates to reduce both authorization bugs and side channels revealing resource existence.

## 13. Testing tenant isolation

Testing must focus on verifying that Tenant A cannot read, modify, delete, export, or infer Tenant B's data.

### 13.1. Positive tests

- Valid member of Tenant A accesses A's resources per granted scopes/roles.
- Tenant A admin performs administrative operations within A.
- Users with lower roles perform only permitted operations.
- Users holding membership in A and B switch tenants via verified flows and receive corresponding contexts.
- Authorized services process jobs within the bound tenant.

### 13.2. Negative tests

| Test case | Expected result |
| --- | --- |
| Tenant A token requests resource belonging to B | Reject |
| Client changes `tenant_id` in body/header to B | Does not alter verified tenant context |
| Token missing tenant claim at tenant-required endpoint | Reject |
| Inactive tenant or revoked membership | Reject per policy |
| Admin role in A used to administer B | Reject |
| Token for service A's audience sent to service B | Reject |
| Cache entry for A requested from B's context | Does not return A's data |
| Tenant A job altered to Tenant B | Reject or re-verify against binding |
| Downstream receives tenant header from untrusted caller | Never use header as authorization basis |
| Child resource points to parent in another tenant | Constraint/authorization rejects |
| Platform support accesses tenant without a grant | Reject and audit |
| Old membership version used for action requiring latest policy | Reject or require new token issuance |

### 13.3. Multi-layer testing

Do not test only HTTP endpoints. Test:

- API gateway and every downstream service.
- Repository/data access and join queries.
- Database RLS/constraints if present.
- Cache, search, object storage, and exports.
- Queue consumers and background workers.
- Token exchange/delegation.
- Membership revocation and cache invalidation.

A test proving only that the gateway blocks a request is insufficient if downstream services can be called directly.

## 14. Checklist for tenant claims and service boundaries

- [ ] Tenant claim has clearly defined name, data type, and semantics.
- [ ] Tenant ID is a stable identifier; never use display names or personal data.
- [ ] Tokens are issued after the server verifies membership and tenant status.
- [ ] Access tokens preferably bind to a single clear tenant context.
- [ ] Never allow clients to self-determine tenant claims or roles in tokens.
- [ ] Verify signature/authenticated decryption, issuer, audience, expiration, and token type before using claims.
- [ ] Never use decode-only parsing or untrusted headers to establish tenant context.
- [ ] Tenant roles, platform roles, and service roles have distinct scopes.
- [ ] Every read/write/delete/export operation checks tenant and resource ownership.
- [ ] Queries, joins, constraints, and database policies maintain tenant consistency.
- [ ] Downstream services authenticate callers and tenant contexts; never trust internal headers blindly.
- [ ] Token exchange/delegation does not expand tenant or scope beyond initial permissions.
- [ ] Background jobs and messages are bound to immutable tenant contexts.
- [ ] Cache keys, search, object storage, CDNs, logs, and exports are partitioned by tenant.
- [ ] Maintain appropriate membership revocation, token TTL, version, or introspection policies.
- [ ] Cross-tenant platform support is a privileged capability, time-bounded and audited.
- [ ] Negative tests exist for cross-tenant read/write, cache leaks, job context, and direct downstream access.

**Conclusion:** Tenant claims indicate which organizational context a token operates within, but do not automatically guarantee data isolation. The server must verify membership before issuing tokens, resource servers must verify tokens and check tenant/resource ownership on every operation, and services, databases, caches, queues, and object storage must enforce the same boundary. Using tenant-scoped access tokens, separating tenant roles from platform roles, handling membership revocation, and running cross-tenant negative tests prevent privileges in one organization from leaking into another.

### Standards documents

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
