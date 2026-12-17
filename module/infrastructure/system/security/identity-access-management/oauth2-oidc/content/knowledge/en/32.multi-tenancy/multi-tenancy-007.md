# Never Trust Unverified Tenants from URLs or Headers

In a multi-tenant system, a single API often serves multiple organizations on shared infrastructure. Requests may carry a tenant name in the hostname, URL path, query parameter, or a header like `X-Tenant-ID`. These values help route the request to the right data scope, yet they come from the client or network layer and can be modified.

**A tenant stated in a request is only a context-selection signal; it does not prove the caller has permission to access that tenant.** The server must identify the user or workload, verify membership and resource-level permissions, and only then establish a trusted tenant context. Using URLs or headers directly as the basis for querying data allows attackers to swap tenant IDs to read or modify another organization's data.

In OAuth 2.0 and OpenID Connect, access tokens can carry information about the user, client, scopes, and tenant. However, only claims verified against a trusted issuer, audience, signature, and profile may participate in access decisions. Even a verified tenant claim must be cross-checked against membership and resource server policies.

## 1. A Tenant Selector Is Not Authorization Proof

A request can convey a tenant in several ways:

- Hostname: `acme.api.example.com`.
- Path: `/tenants/acme/orders/123`.
- Query parameter: `?tenant_id=acme`.
- Custom header: `X-Tenant-ID: acme`.
- Access token claim: `tenant_id` or a provider-specific claim.
- Context established from a login session or server-stored membership.

The first four are request-carried inputs. They are useful for indicating which tenant the user intends to work in, yet clients can alter them at will. The last option can serve as a trusted server-side data source if established after authentication and permission checks. Token claims are trustworthy only after full token verification and provided the claim has agreed-upon semantics.

For example, a user belonging to tenant `acme` sends `GET /tenants/contoso/invoices` or the header `X-Tenant-ID: contoso`. The server must not switch to `contoso`'s data merely because the request names that tenant. The server must check whether the user holds appropriate membership in `contoso` and has permission to read the requested invoices. If not, the request must be rejected.

### 1.1. Separating Three Questions

A secure design must answer three questions independently:

1. **Who is calling?** Verify the user or workload from authenticated credentials.
2. **Which tenant is the request targeting?** Identify the tenant selector and confirm it is on the list of valid tenants.
3. **Is the principal allowed to operate in that tenant?** Check membership, roles, scopes, resource permissions, and current policies.

Never collapse these three questions into a single string comparison. Successful authentication does not automatically grant access to all tenants; knowing a tenant ID does not prove membership.

## 2. Why Can URLs and Headers Be Spoofed?

HTTP requests are constructed on the client side. If an API accepts a tenant ID in a header without verification, a client can send any value:

    GET /api/orders HTTP/1.1
    Host: api.example.com
    Authorization: Bearer <access-token>
    X-Tenant-ID: victim-tenant

If middleware extracts `X-Tenant-ID` and plugs it directly into a database query, an ordinary user can swap the header to access another tenant's data. This is a tenant isolation failure, typically classified under broken object-level authorization or insecure direct object reference (IDOR).

URLs are no more trustworthy than headers. Users can replace a tenant slug in the path, edit query parameters, or hit a different hostname. Having a hostname that looks like an enterprise domain does not prove the request was routed safely; the `Host` header can be spoofed in misconfigured proxies or virtual hosts.

### 2.1. `Host` Header and Reverse Proxies

Some applications determine the tenant from the hostname, such as `acme.example.com`. This can work if domains are registered and mapped to tenants server-side. However, you must verify:

- The received host is in the list of registered domains with verified ownership.
- The reverse proxy or load balancer forwards only validated hosts.
- `Forwarded`, `X-Forwarded-Host`, and similar headers are trusted only from configured trusted proxies.
- The proxy strips or overwrites client-sent forwarding headers coming from the Internet.
- The application never uses an arbitrary host to construct redirect URLs, callbacks, or password reset links.
- Tenant mapping rejects unverified domains or domains removed from a tenant.

If the application sits behind a proxy, the original host value may arrive in a header. Trust that header only when the proxy lies within the trust boundary and has stripped forged inputs. Never allow external clients to dictate `X-Forwarded-Host` and treat it as tenant identity.

### 2.2. Custom Headers

Headers like `X-Tenant-ID`, `X-Organization`, or `X-Workspace` carry no cryptographic authenticity. HTTPS protects transport, yet it does not stop a legitimate client from sending a different header value. TLS proves the connection to the server and may authenticate a client in certain models; it does not prove the client is authorized for the tenant it declares.

If a gateway injects a tenant header after verifying the token, backends should trust that header only when the backend authenticates the gateway or internal channel. The gateway must strip any same-named header sent by the client before adding the verified value. Otherwise, a client can send duplicate headers or exploit parser differences in picking the first vs. last value.

## 3. Verifying Identity and Tenant in OAuth/OIDC

The access token is an input to API access decisions. The resource server must verify the token per the issuer's profile before using any claims.

For JWT access tokens, steps typically include:

1. Select the issuer from trusted configuration.
2. Verify the signature using a key fetched from trusted JWKS.
3. Verify the signing algorithm is permitted.
4. Verify `iss` matches the configured issuer.
5. Verify `aud` contains the current API/resource server.
6. Verify `exp`, `nbf`, and time bounds.
7. Confirm the exact token type and access token profile.
8. Read subject, client, scopes, and tenant claims per the agreed contract.

For opaque access tokens, the resource server can use introspection to verify token state and attributes. Introspection responses must also come from a trusted endpoint and be authenticated per configuration. Never use unverified introspection data to select tenants or grant permissions.

### 3.1. Tenant Claims in Tokens

A provider may emit claims such as `tenant_id`, `org_id`, or `tid`. Claim names lack universal meaning across all providers; you must know exactly which issuer minted the claim, what it represents, and its scope.

Before trusting a tenant claim, the resource server must confirm:

- The token has a valid signature or authenticated introspection response.
- `iss` is a configured issuer.
- `aud` targets the API handling the request.
- The token is an appropriate access token, not an ID token sent by mistake.
- The tenant claim belongs to the issuer's profile or issuance contract.
- The claim is not confused with a default tenant, login tenant, or admin tenant.
- Policy allows the subject/client to access the stated tenant.

Not all tokens carry a tenant claim. When absent, the API must rely on membership or another verified tenant context, or reject the request if a tenant is mandatory. Never guess a tenant from an email domain or header to fill the gap.

### 3.2. ID Tokens Are Not Proof for Calling APIs

OIDC ID tokens are intended for clients to confirm authentication results. An ID token's audience is usually the client ID, not an API. APIs must not accept ID tokens in place of access tokens simply because they carry `sub` or `tenant_id` claims.

When an application needs to call an API, send an access token issued for that API. The resource server checks audience, scopes, and claims per the access token profile. The client can use the ID token to establish a local login session after OIDC validation, yet tenant membership must still be evaluated under the appropriate policy.

## 4. Constructing a Trusted Tenant Context

A tenant context is the server-side context attached to a request once the system has resolved the tenant and checked permissions. It may contain:

- Normalized internal tenant ID.
- Verified issuer and subject.
- Client ID or workload identity.
- Principal's membership or role in the tenant.
- Evaluated scopes and permissions.
- Correlation ID and required audit fields.

Do not let controllers, services, or repositories arbitrarily pull a tenant from request headers and write it into the context. There should be a single point responsible for resolving the tenant and an explicit policy for verifying membership.

General processing flow:

    Receive request
        |
        v
    Validate access token
        |
        v
    Extract verified subject/client/claims
        |
        v
    Read tenant selector (host/path/header if present)
        |
        v
    Normalize and resolve tenant from trusted registry
        |
        v
    Does subject/client have valid membership?
        |
        +---- No ---> Reject
        |
        v
    Create server-side tenant context
        |
        v
    Check permissions on resource and action
        |
        v
    Query data with tenant scope

The tenant selector only proposes a scope. The tenant registry and membership store are the authoritative sources governing mapping. The context is created only after verification and must remain immutable for the rest of the request. If a tenant switch occurs, it must be an explicit authentication/authorization step, not a mid-request context mutation.

### 4.1. Choosing Tenant from Multiple Sources

An application may simultaneously receive tenant hints from hostname, path, and token claims. Specify which sources act as selectors and which act as verification constraints.

For example:

- Hostname identifies the requested tenant.
- Token claim restricts which tenant the token was issued for.
- Membership store confirms the subject currently holds rights in that tenant.
- Resource server verifies scopes/actions on the object.

If sources conflict, never automatically pick the source with broader permissions. Reject the request and log a security event for investigation. Avoid rules like "header overrides token" or "URL overrides membership" if such rules let clients bypass permission boundaries.

### 4.2. Tenant Switching

Users may belong to multiple tenants. Switching from tenant A to tenant B is a new access decision. The application can let the user select a tenant, yet the server must verify the subject's membership in the target tenant.

If the current token is restricted to tenant A, the client cannot simply change a header to B to expand access. The system needs one of the following well-designed approaches:

- The authorization server issues a new token with appropriate tenant/audience/scopes after checking membership.
- The backend verifies current membership and policy for the target tenant before each required operation.
- Use token exchange to issue a narrow token for the target resource/tenant when supported by the authorization server and permitted by policy.

The new token must have the proper audience and least-privilege permissions. Never issue an all-tenant token simply because a user can access one arbitrary tenant.

## 5. Checking Tenant-Scoped Membership and Permissions

Membership answers whether a user or workload has a relationship with a tenant. Roles and permissions answer what they may do inside that tenant. These are two distinct steps.

For example, a person can be an admin in tenant A, a viewer in tenant B, and have no membership in tenant C. A global role claim like `admin` must not automatically make that person an admin across every tenant. Roles must be scoped, e.g., bound to a specific tenant and validity period.

An access decision may rely on the tuple of attributes:

    (issuer, subject, client, tenant, resource, action, context)

Policy may check:

- Does the authenticated subject hold an active membership in the tenant?
- Is the client/workload permitted to call this API in that tenant?
- Does the tenant-scoped role permit the action?
- Are the scopes in the access token sufficient?
- Does the resource belong to the selected tenant?
- Are additional conditions such as account status, environment, or assurance level satisfied?

Never use a tenantless role claim to grant cross-tenant privileges. If permissions are cached, cache keys and TTLs must include the tenant and appropriate policy/membership version.

## 6. Protecting Data Queries and Object-Level Authorization

Even when middleware verifies the tenant, data layers still need protection. A common mistake is querying by object ID without binding the tenant:

    SELECT * FROM invoices WHERE id = :invoice_id;

If IDs are guessable or exposed, a user can access invoices belonging to another tenant. Queries must include the verified tenant:

    SELECT * FROM invoices
    WHERE tenant_id = :trusted_tenant_id
      AND id = :invoice_id;

`trusted_tenant_id` must come from the verified server-side tenant context, never directly from query parameters or headers. For updates or deletes, the tenant condition must be inside the statement itself or an equivalent data control mechanism; do not merely check in a prior step and then mutate the object by ID alone.

Additional measures:

- Every tenant-scoped table has an explicit tenant key.
- Use composite keys or tenant-scoped unique constraints where appropriate.
- Enforce database row-level security (RLS) if supported by the platform.
- Check object-level permissions for every action.
- Never let clients set the tenant ID on creation; the server assigns the tenant from context.
- Test for IDOR by tampering with object IDs and tenant selectors.
- For file/object storage, include the tenant in authorization checks, not just in folder names.

RLS is a defense-in-depth layer, not a replacement for application authentication and authorization. If using session variables or database contexts for RLS, connection pools must reset context on every request and clear it before returning connections to the pool.

## 7. Isolating Caches, Files, Jobs, and Messages

Tenant isolation does not end at database queries. Supporting systems can also leak data if tenant context is omitted.

### 7.1. Caches

Cache keys must include the verified tenant and any factors affecting permissions. For example:

    cache_key = tenant_id + resource_type + resource_id + policy_version

Using only `invoice:123` risks serving tenant A's cached data to tenant B's request if IDs collide or caches are shared. Also account for per-subject permissions if responses vary by user or role.

### 7.2. Object Storage and Files

Never treat a client-supplied file path as proof of tenant. The server must verify object metadata, tenant owner, and access permissions before generating a signed URL or downloading a file. Shared buckets require separate namespaces and policies; per-tenant buckets still require authorization checks before access.

### 7.3. Background Jobs and Message Queues

When a request enqueues an asynchronous job, tenant context must be propagated as verified, integrity-protected data. Workers should not trust an arbitrary `tenant_id` field in a message if producers are unauthenticated or messages can be tampered with.

Messages should carry the internal tenant ID, subject/client, correlation ID, and required policy details. Workers must verify the message source, check that the tenant is still active, and enforce permissions before reading or writing data. Never rely on a leftover tenant context from a prior request in a shared worker.

### 7.4. Search Indexes, Analytics, and Exports

Search indexes and data warehouses often aggregate data from multiple tenants. Every document/row needs an explicit tenant boundary; queries and exports must filter by verified tenant context. Platform-wide administrative reports require a dedicated cross-tenant permission, auditing, and proper approval.

## 8. Cross-Tenant Administrative Privileges

Certain operations or support staff need access across multiple tenants. This is a special privilege that must not be inferred from a header or an ordinary role.

Designs should:

- Use dedicated roles or permissions for cross-tenant operations.
- Require an access justification and record audit events.
- Time-bound support access sessions.
- Require step-up authentication or approval when accessing sensitive data.
- Clearly display the tenant currently being supported to prevent accidental actions.
- Separate platform administration rights from tenant administration rights.
- Monitor read, edit, export, and impersonation actions.

For support impersonation, the system must record both the actor (support staff) and the subject (impersonated user). Never overwrite the staff identity with the simulated subject; audit logs must preserve both roles.

## 9. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `X-Tenant-ID` directly in queries | Clients swap header to access another tenant | Resolve tenant and check membership server-side |
| Trusting tenant slug in the URL | IDOR or cross-tenant access | Compare tenant against verified context |
| Trusting arbitrary `Host`/`X-Forwarded-Host` | Host spoofing, wrong tenant routing | Allowlist domains and trust only authenticated proxies |
| Treating `tenant_id` claim as sufficient permission | Stale tokens or wrong-semantics claims still grant access | Verify token, current membership, and policies |
| Using ID tokens for APIs | Confused audience and token purpose | Accept only access tokens intended for the API |
| Applying global roles to all tenants | Admin privileges bleed into other tenants | Bind roles to specific tenants |
| Cache keys missing tenant | Tenant A's data appears in Tenant B | Partition caches by tenant and permissions |
| Background jobs trusting message fields | Spoofed messages or mixed tenant contexts | Authenticate producers and verify tenant at workers |
| Querying by standalone object ID | Cross-tenant IDOR | Always bind tenant in queries |
| Trusting client headers through proxies | Header spoofing or duplicate headers | Proxy strips and overwrites headers; backend authenticates proxy |
| Mutable tenant context mid-request | Parts of a request read/write the wrong tenant | Immutable context; tenant switching is a separate flow |

## 10. Secure Request Processing Example

Suppose a user holds an access token intended for the Orders API. The token is verified, indicating subject `user-482` and issuer `https://identity.example`. The request selects tenant `acme` in the path:

    GET /tenants/acme/orders/123

A safe flow:

1. The API verifies the access token's signature or introspection state.
2. The API checks issuer, audience, expiration, token type, and scope `orders:read`.
3. The API reads tenant selector `acme` from the path.
4. The tenant registry maps slug `acme` to an internal tenant ID.
5. The membership service confirms `(issuer, subject)` holds an active membership in that tenant.
6. The authorization policy checks whether the user is permitted to read order `123` in that tenant.
7. The database query uses both the trusted tenant ID and order ID.
8. The API records an audit entry with tenant, subject, client, action, and outcome.

If the user changes the URL to `/tenants/contoso/orders/123`, the membership step must fail if they lack permissions in `contoso`. The API must not proceed merely because the access token remains valid for the Orders API.

Pseudocode:

    handleRequest(request):
        principal = verifyAccessToken(request.authorization)
        tenantSelector = parseTenantSelector(request)
        tenant = tenantRegistry.resolve(tenantSelector)

        if tenant is missing:
            reject(404_or_policy_error)

        membership = membershipStore.findActive(
            issuer = principal.issuer,
            subject = principal.subject,
            tenantId = tenant.id
        )

        if membership is missing:
            reject(403)

        tenantContext = immutableContext(
            tenantId = tenant.id,
            principal = principal,
            membership = membership
        )

        authorize(
            tenantContext,
            resource = request.resource,
            action = request.action
        )

        return executeWithTenantScope(tenantContext)

This pseudocode illustrates the flow. Production implementations must handle errors, timeouts, membership caching, transactions, and auditing per system architecture.

## 11. Tenant Claims and Multi-Tenant Tokens

There are several token patterns:

- Tokens bound to a single specific tenant.
- Tokens carrying a list of tenants the principal is permitted to access.
- Tokens containing no tenant; the API looks up membership from a server-side source.
- Tokens for workloads, where the tenant is determined by policy and resource.

Single-tenant tokens are generally easier to validate and reduce scope-confusion risk. Multi-tenant tokens can reduce token issuance frequency, yet require accurate management of tenant lists and permissions; tokens should not carry overly broad or stale lists. Tenantless tokens require APIs to look up memberships, which can suit environments where memberships change frequently.

Regardless of the model, tokens do not replace object-level authorization checks. A tenant-specific token does not mean the user can access every object in that tenant. APIs must still check scopes, roles, ownership, and resource policies.

### 11.1. Token Exchange for Tenant or Service Transitions

Token exchange can swap an incoming token for a new token with a narrower audience/resource and scope. If a user holds permissions in tenant B, the authorization server can issue a new token after checking subject, actor, membership, and policy.

Never let a client pass tenant B in an exchange parameter and issue a token without checking membership. Token exchange is a policy enforcement point, not an automatic privilege escalation mechanism. The target token should have explicit tenant/resource bindings, a short lifetime, and minimal required scopes.

## 12. Testing Tenant Isolation

Tests must actively alter tenant selectors and object IDs to confirm boundaries hold:

- A user in tenant A changes a header to tenant B; the API must deny.
- A user in tenant A changes the tenant slug in the path; the API must deny if they lack membership in B.
- Send multiple or duplicate tenant headers; proxies and backends must follow deterministic rules and never pick an unintended client-controlled value.
- Spoof `Host` or `X-Forwarded-Host`; tenant resolution must reject unregistered domains.
- Send a token with a valid signature yet wrong audience; the API must deny.
- Send an ID token in place of an access token; the API must deny.
- Token has tenant claim A yet request selects tenant B; the API must deny or require a valid tenant-switching flow.
- Membership is revoked; caches must update within policy bounds.
- Attempt to read an object ID belonging to another tenant; queries must return no data.
- Populate a cache entry in tenant A and request the same resource ID in tenant B; tenant A's data must not be returned.
- Worker receives a message with a tampered `tenant_id`; it must verify source and deny.
- Using connection pools with RLS; verify tenant context does not leak between consecutive requests.
- Test cross-tenant support access; only principals with dedicated permissions and full auditing succeed.
- Verify exports, search, analytics, and signed URLs enforce exact tenant scope.

Build a test matrix with two tenants A/B, two principals with differing memberships, and potentially colliding object IDs. Test read, create, update, delete, list, export, and background processing. Testing a single endpoint alone is insufficient to prove end-to-end data isolation.

## 13. Observability and Responding to Tenant Mismatches

Logs and telemetry should help detect requests attempting out-of-scope tenant access without exposing sensitive data.

Record:

- Received tenant selector and resolved internal tenant ID, per data protection policies.
- Issuer, subject, or protected correlation reference.
- Client/workload identity.
- Membership and authorization outcomes.
- Denied resource/action.
- Source of the tenant selector such as host, path, or header.
- Correlation ID, timestamp, and processing outcome.

Never log access tokens, refresh tokens, ID tokens, or unnecessary personal data. Avoid overly detailed error responses that let attackers enumerate whether tenants exist; status codes should balance security and operability.

Signals to monitor:

- One principal repeatedly probing multiple tenant IDs.
- Hostnames or forwarding headers outside the allowlist.
- Token tenant claims mismatching the tenant selector.
- Abnormal 403/404 rates by client or source address.
- Caches or queries returning tenant IDs that mismatch context.
- Background jobs executing against nonexistent or inactive tenants.

When a tenant isolation flaw is discovered, block the access path, preserve necessary audit logs, identify affected data and tenants, revoke credentials if compromise is suspected, and inspect caches, exports, search indexes, file storage, and job queues. Do not simply patch middleware and assume data is protected everywhere.

## 14. Key Principles to Remember

- URLs, queries, hostnames, and headers carried in requests are tenant selectors; they do not prove access rights.
- Authenticating the principal, resolving the tenant, and checking membership/permissions are separate steps.
- Use tenant claims only after verifying the token against trusted issuer, audience, signature, and profile.
- ID tokens do not replace access tokens when calling APIs.
- Tenant context must be constructed server-side after verification and cannot be mutated by clients mid-request.
- Enforce tenant checks across all data queries, caches, files, search indexes, exports, and background jobs.
- Roles must be tenant-scoped; cross-tenant privileges require dedicated permissions and auditing.
- Proxies must strip/overwrite client-sent headers; trust forwarding metadata only from trusted proxies.
- Tenant switching requires checking membership or obtaining new tokens per policy; changing a header is not switching permissions.
- Test by tampering with tenant IDs and object IDs, and monitor mismatches in production.

A secure multi-tenant system must prove that tenant context originates from verified sources, the principal holds rights in that tenant, and every data operation preserves the tenant boundary.
