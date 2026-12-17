# Binding Token Tenants to Requested Resources

In a multi-tenant SaaS application, the same API can serve multiple organizations, customers, or workspaces. Users from Tenant A and Tenant B can call the same endpoint, but each may only access data and perform actions within their granted scope. Therefore, upon receiving an access token, the Resource Server (RS) must determine whom the token represents, which tenant context the token carries, and which tenant owns the target resource.

A tenant claim in a token is part of the context issued by the Authorization Server (AS) or Identity Provider (IdP). It can represent the login tenant, active tenant, subject's organization, or another scope per the provider's profile. This claim does not by itself prove the user has permissions over every resource in that tenant. The RS must still verify the token, determine the resource's actual tenant from a trusted data source, check membership/roles/policies, and bind these contexts together.

A typical risk is confused deputy or insecure direct object reference (IDOR): a user holds a valid token for Tenant A yet alters `tenant_id`, URL, header, or resource identifier to request Tenant B's data. If the API only verifies the token signature without binding the resource's tenant to the principal's permissions, data can be accessed cross-tenant even though the token is cryptographically valid.

This lesson falls within general OAuth 2.0/OpenID Connect (OIDC) scope for web, SPAs, native apps, APIs, gateways, and workloads. It does not depend on Java, Spring, or Spring Security.

## 1. Tenant Concepts to Distinguish

A "Tenant" is typically an organizational or customer boundary in a shared system. However, systems may have multiple types of tenants and multiple representations. Before designing tokens or authorization policies, align on the meaning of each identifier.

| Concept | Meaning | Example |
| --- | --- | --- |
| Home tenant | Tenant where the user's identity is managed or initially signed in. | An employee of company Alpha signs in using Alpha's IdP. |
| Resource tenant | Tenant that owns the resource the request is accessing. | An invoice is stored under tenant Beta. |
| Active tenant / context tenant | Tenant the user selected as the current working context, if the product supports tenant switching. | A user has memberships in Alpha and Beta, currently working in Beta. |
| Tenant membership | Relationship between a principal and a tenant, including status and permissions. | A user is an analyst in Beta but only a viewer in Alpha. |
| Client / application tenant | Tenant or organization that owns/registered the client application. | An integration app operated by partner Gamma. |
| Workload / service tenant | Tenant on which a service principal or workload is authorized to operate. | An invoice processing job is authorized only for tenant Delta. |
| Platform / operator context | Platform-wide administrative privileges that may span normal tenant boundaries. | Operations staff resolving an incident via a break-glass workflow. |

These concepts are not necessarily represented by different claims across all issuers. A claim named `tenant_id`, `tid`, `org_id`, or `organization` is meaningful only when the issuer's profile explicitly defines its semantics. Never assume home tenant, active tenant, and resource tenant are identical merely because a token contains a tenant claim.

### 1.1. A Tenant Claim Is Not a Membership Database

A token may carry a tenant identifier and roles/scopes at issuance time. However, membership can change after the token is issued: the user may be removed from the tenant, suspended, downgraded in role, or lose access to a specific project.

For systems requiring rapid permission revocation, the RS must check membership/policy state from an authoritative source or apply appropriate token lifetimes, introspection, revocation/events, and caching policies. Never assume that tenant and role claims in a JWT always reflect current state for the entire token lifetime.

### 1.2. A Tenant Identifier Is Not a Secret

A tenant ID is usually an identifier, not a credential. Hiding tenant IDs does not replace authorization. Attackers can guess them or retrieve them from URLs, logs, documentation, or other responses. The system must remain secure even when a user knows another customer's tenant ID.

## 2. How Tokens Carry Tenant Context

OAuth 2.0 does not mandate a unified tenant claim name for all access tokens. The issuer, deployment profile, or contract between AS and RS determines which claim is used and its meaning. The illustrative example below uses `tenant_id`; in real systems, follow the exact metadata and documentation of the issuer.

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": "billing-api",
  "exp": 1796400000,
  "scope": "invoices.read invoices.export",
  "tenant_id": "tenant-alpha"
}
~~~

The token above may indicate that the issuer asserts subject `user-1842` within an Alpha tenant context and targets `billing-api`. That is not enough to conclude the subject may read every invoice in Alpha. The RS must still verify membership, roles, permissions on the specific invoice, resource state, and business policies.

### 2.1. Tenant Claims Must Come from a Trusted Source

The RS may use a tenant claim only after verifying the token:

- Verify signature or perform introspection per the configured token profile.
- Check that `iss` matches the trusted issuer.
- Check that `aud` contains the exact identifier of the API.
- Check `exp`, `nbf`, and time conditions.
- Check allowed token type/profile and signing algorithms.
- Check required scopes/claims per the API contract.
- Determine tenant claim semantics per the specific issuer/profile.

Never decode a JWT and use `tenant_id` before verifying the signature. Never accept a browser-sent tenant claim in the request body/header as if it were an issuer-asserted claim.

### 2.2. Claims May Not Always Be Present

Some tokens do not carry a tenant claim because:

- The client was issued a token for a shared API and tenant context is determined via the resource.
- The token represents a workload/platform principal rather than a single-tenant user.
- The issuer manages membership out-of-band from tokens.
- The token carries multiple tenant memberships or multiple organization contexts.
- The API uses opaque tokens and retrieves tenant context via introspection.

The absence of a tenant claim does not mean the request is permitted to access every tenant. The RS must have a reliable way to determine the principal and tenant context from trusted sources; if mandatory decision info is missing, reject the request or require an appropriate authorization flow.

## 3. The Tenant in the Token Must Match the Resource's Tenant

When handling a request, the API must determine the target resource's tenant. This tenant must be retrieved from authoritative data or resource relationships, not solely from client-supplied values.

Endpoint example:

~~~http
GET /tenants/tenant-alpha/invoices/inv-9001 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN
Accept: application/json
~~~

The request contains `tenant-alpha` in the path. The RS must not implicitly trust this path. It needs to load invoice `inv-9001` from the data store, determine which tenant actually owns the invoice, and then verify:

1. The token is valid and intended for the billing API.
2. The principal holds appropriate membership/roles in the tenant owning the invoice.
3. The tenant context is permitted access by the token/authorization policy.
4. The invoice belongs to the exact tenant targeted by the request.
5. Scopes and business permissions allow the read invoice action.

If the invoice actually belongs to `tenant-beta`, the API must reject the request even if both the path and token claim state `tenant-alpha`. Resource ownership must be established from a trusted data source.

### 3.1. Basic Binding Rule

For a single-tenant operation:

The `token tenant context` must be allowed by policy to access the `resource tenant`.

In simple cases, policy may require:

`token.tenant_id == resource.tenant_id`

However, equality is not a universal rule. A user may have memberships across multiple tenants; a platform operator may have cross-tenant support permissions; a workload may be granted permissions on a specific set of tenants. These cases must be expressed via explicit policies and relationships rather than implicit exceptions.

### 3.2. Tenant Values from URLs/Headers/Bodies Are Only Routing Inputs

Values such as:

- `/tenants/{tenantId}/...`
- `X-Tenant-ID`
- `tenantId` in a JSON body
- an `organization` query parameter

can help the application pick a context or route queries. They are not authorization proof. The server must verify that the principal is allowed to access that value and that it matches the tenant owning the resource.

Never take a client-sent tenant header and use it as the sole condition for filtering data. If a gateway overwrites the header with a verified value, downstream services must still trust that header only within a defined trust boundary, with gateway-to-service authentication and without allowing clients to send forged headers directly.

## 4. Authorization Flow at the Resource Server

A multi-tenant request should be processed through an ordered sequence of checks:

~~~mermaid
flowchart TD
    A[Receive API request] --> B[Verify access token]
    B -->|Invalid| X[401 Unauthorized]
    B -->|Valid| C[Identify principal and client]
    C --> D[Read resource from trusted data source]
    D --> E[Determine resource tenant]
    E --> F[Read tenant context and membership policy]
    F --> G{Principal allowed in tenant?}
    G -->|No| Y[403 or 404 per policy]
    G -->|Yes| H{Permissions sufficient for action/resource?}
    H -->|No| Y
    H -->|Yes| I[Execute tenant-scoped operation]
    I --> J[Audit tenant, principal, and resource]
~~~

### 4.1. Verify the Token Before Using Claims

Never use `sub`, tenant claims, roles, or scopes before the token is verified. For JWTs, check the signature with the trusted issuer's key and algorithm allowlist. For opaque tokens, use configured introspection and verify the AS response. Only then construct the internal principal for the request.

### 4.2. Determine Resource Tenant from Data

For invoices, projects, documents, or customer records, retrieve tenant ownership from the record queried by a trusted key. If the tenant ID is in the path, it may be used to scope the initial query, provided you verify the record genuinely belongs to that tenant.

A safe query can bind the tenant directly within the query clause:

~~~sql
SELECT id, tenant_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

`:authorized_tenant_id` must be a policy-verified server-side tenant context. Never substitute unverified body/header values. When the query returns no rows, the API may return 404 to avoid disclosing the existence of another tenant's resource, depending on product policy.

### 4.3. Check Membership and Permissions

Membership checks may cover:

- Active/suspended/removed status.
- Roles within the tenant.
- Group or project memberships.
- Per-resource permissions.
- Conditions based on time, device, or authentication level.

Scopes in an access token usually represent API permissions granted to the client; they do not replace membership and per-object authorization. `invoices.read` may allow calling the invoice-reading API category, but the user can still only read invoices in tenants and projects permitted by policy.

### 4.4. Execute Operations Within Tenant Scope

Once authorization succeeds, all subsequent queries must continue carrying the tenant scope. Never check the tenant at the start of a request and then run an auxiliary query without a tenant filter. Background jobs, exports, batch APIs, and downstream calls must also preserve the verified tenant context.

## 5. Token Patterns and Tenant Context

There is no single token structure for all SaaS platforms. Common models include:

| Model | Representation | What to Verify |
| --- | --- | --- |
| Tenant-specific token | Token issued in the context of a single tenant. | Issuer/audience and tenant claim must match; never use for another tenant. |
| Home-tenant token | Token recording the tenant where the user is managed/signed in. | Do not assume the home tenant is the resource tenant. |
| Multi-tenant membership token | Token carrying multiple tenants or membership claims. | Use only issuer-asserted memberships; check status and permissions for the selected tenant. |
| Context-selected tenant-scoped token | New token issued for the active tenant. | Bind tenant context to transaction and grant; verify it cannot be altered via headers. |
| Workload token | Token representing a service principal/workload. | Check client identity, tenant assignment, and application permissions. |
| Platform operator token | Token for cross-tenant operational privileges. | Special privileges, narrow scope, short lifetime, step-up auth, and strict auditing. |

### 5.1. Home Tenant Is Not Necessarily Resource Tenant

A user may belong to company Alpha yet be invited to collaborate in workspace Beta. The IdP may issue a token with Alpha as the home tenant; the application must still check the user's membership in Beta before granting access to Beta's resources.

If the system uses a single tenant claim for home tenant, never treat that claim as the active tenant unless semantics dictate it. Query membership or request a token/context issued for the target tenant.

### 5.2. Multi-Tenant Tokens

A token can contain multiple tenant memberships, though that increases token complexity and size. When using this model:

- The claim must have a clear schema with bounded count and size.
- Each membership must pair with roles/permissions having explicit semantics.
- The RS must pick the tenant context per request transaction and verify the corresponding membership.
- Never infer access across all tenants merely because a tenant ID appears in a list.
- Have mechanisms to handle memberships revoked after token issuance.

With high tenant counts or frequently changing memberships, server-side membership lookups or issuing per-tenant tokens may be more suitable.

## 6. Secure Tenant Switching

An application allowing users to switch from Tenant A to Tenant B must treat tenant switching as an authorization context change, not merely a UI display update.

### 6.1. Tenant Switching Flow

A general workflow:

1. The user selects tenant B from the tenant list displayed by the application.
2. The server verifies the user has an active membership in B.
3. The server verifies the client is permitted to request a token/context for B.
4. If needed, the application requests a new token or token exchange from the AS with audience/resource and tenant context allowed by policy.
5. The AS verifies subject, client, grant, consent, and permissions in tenant B.
6. The client receives the new token/context and binds it to session/transaction B.
7. APIs verify the new token and check resource tenant on every request.
8. The application clears or isolates Tenant A's caches/state to prevent displaying stale data after switching.

### 6.2. Do Not Switch Tenants by Changing a Request Header

Suppose an access token carries `tenant_id=tenant-alpha`. If the client changes `X-Tenant-ID: tenant-beta`, the RS must not switch to tenant Beta merely because the header changed. The server must check membership/authorization for Beta and verify whether the token supports that tenant context.

If the architecture requires tenant-specific tokens, the client must obtain an appropriate token via the AS. Never modify JWT payloads client-side or inject claims into requests to switch tenants.

### 6.3. Binding Transactions During Tenant Switching

Tenant switching requires CSRF and response mix-up defenses just like other context-changing operations. For browser sessions, protect the switch endpoint with appropriate CSRF controls. If switching initiates a new authorization request, bind the callback to the exact `state`, PKCE verifier, and issuer; never accept a response belonging to another tenant/issuer transaction.

### 6.4. Handling Tabs and Caches

When switching tenants, define how other tabs handle context:

- Each tab maintains its own session/context and clearly displays the active tenant.
- Or an app-wide tenant switch is broadcast as a token-free event.
- Cache keys must include the verified tenant ID.
- Open data from the previous tenant must be cleared or kept in a separate namespace per policy.
- In-flight requests for the old tenant must not write results into the new tenant's state.

Never share access tokens across tabs purely to synchronize tenants. Broadcast only the context switch state; each tab revalidates its session and obtains appropriate tokens.

## 7. Delegated Access and Tenant Authorization

With delegated access, a token represents permissions granted for a client to act on a user's behalf. However, user consent for an API-level scope does not mean the user has rights over every tenant or every record.

Example:

- The client holds delegated scope `documents.read`.
- The user signs in via Alpha's IdP.
- The user is invited to workspace Beta with role `viewer`.
- Requests to read documents in Beta are permitted only if the Beta membership is active and the document belongs to Beta.
- Requests to read documents in Gamma must be denied if no valid membership or sharing relationship exists.

Scopes answer "which API category is the client allowed to call per the grant"; tenant membership and resource policy answer "which resources may the principal perform that action on".

### 7.1. Do Not Use Generic Roles in Place of Tenant Roles

A claim `roles=["Admin"]` may be an application-wide role, a tenant role, or a client role depending on the issuer. The RS must understand exact semantics. Never use a tenantless `Admin` role to allow administration across all tenants.

If a role is bound to a tenant, role data must explicitly link the tenant ID and be checked against the resource tenant. For example, `tenant_roles` can represent the `(subject, tenant_id, role)` relationship.

### 7.2. Consent Does Not Equal Membership

Consent is approval for a client to access data/permissions under a grant. Membership is the user's relationship with a tenant. A user may consent to a client using `documents.read` without being a member of every tenant the client serves.

The AS and RS must keep these concepts separate:

- User consent/grant for a client and scopes/resources.
- User membership/role within a tenant.
- Authorization on a specific resource.

## 8. Application Permissions and Workloads in Multi-Tenant Environments

Client Credentials typically represent applications/workloads rather than users. A service principal may be granted permissions on one tenant, multiple specific tenants, or the entire platform per policy. Never infer that a workload may access all tenants simply because it holds an application permission.

### 8.1. Workload Tenant Assignment

A workload may have:

- A client identity authenticated by the AS.
- A list of tenants permitted for processing.
- Per-API/action permissions.
- Purpose and time boundaries.
- Relationships to customer subscriptions or deployments.

The RS must verify the client/workload principal and tenant assignment. If the token carries `client_id` or an application role claim, semantics must be defined by the issuer; never treat `client_id` as a tenant ID.

### 8.2. Batch Processing

A job processing multiple tenants must obtain its authorized tenant list from a trusted server-side source. Never accept an arbitrary tenant list from a message queue and process it with global service privileges.

For each item:

1. Extract tenant ID and resource ID from the message.
2. Verify the tenant is within the workload's assignment.
3. Load the resource with a tenant filter.
4. Check policy/action and business state.
5. Record an audit entry with tenant, workload, and correlation ID.

If a job is permitted to process multiple tenants, grant explicitly scoped multi-tenant permissions and audit per tenant. Avoid unconstrained "all tenants" tokens for every job.

## 9. Cross-Tenant Administration and Break-Glass

Certain operational roles require cross-tenant access to support customers or resolve incidents. This is a sensitive exception requiring dedicated policies and must not be mixed with standard tenant admin roles.

### 9.1. Scoped Support Privileges

Designs may require:

- Operational principals belonging to separately managed operator identities/groups.
- Support justification and ticket/case references.
- Explicitly selected target tenant.
- Read-only permissions or specific actions as needed.
- Step-up authentication/MFA before sensitive operations.
- Short duration with automatic privilege expiration.
- Immutable auditing and tenant notification where appropriate.
- Two-person approval for high-risk actions.

### 9.2. Do Not Use a User's Tenant Claim to Unlock Platform Admin

A user with a valid tenant claim does not thereby gain cross-tenant privileges. Platform operators need separate principals/roles/policies. The RS must distinguish user principals, service principals, and operator principals.

### 9.3. Break-Glass

Break-glass is controlled emergency access, not a routine shortcut. It requires activation justification, time limits, alerting, auditing, and post-incident review. Never create a client-settable `is_admin=true` claim or an unguarded global scope.

## 10. Token Exchange and Tenant Context for Downstream APIs

A backend may receive a token intended for an API gateway or API A and then need to call API B. Do not forward the token verbatim if its audience does not cover B or if B requires a different tenant context/permissions.

OAuth Token Exchange (RFC 8693) allows the AS to issue a new token for a downstream resource/audience per policy. Token exchange does not automatically broaden permissions; the AS must verify the subject token, actor/client, target resource, scopes, and tenant context.

### 10.1. Example

- Frontend holds a token for `orders-api` with tenant context Alpha.
- Orders service needs to call `invoice-api` to read an order's invoice.
- The service requests a new token for `invoice-api`, preserving subject/actor semantics and tenant context Alpha if permitted by policy.
- Invoice API verifies issuer, audience, scopes, tenant context, and ownership of the invoice.

If the invoice actually belongs to Beta, Invoice API must deny the request even if token exchange succeeded. Token exchange proves the AS permitted the downstream token per policy; it does not replace resource ownership checks.

### 10.2. Do Not Trust Tenant Context Simply Because a Backend Requests It

The AS must verify that the backend is authorized to request tenant B, that the subject holds valid membership or delegation in B, and that the target resource is permitted. Never let a client arbitrarily pass `tenant_id=tenant-beta` for the AS to sign into a claim without policy checks.

## 11. Preventing IDOR and Confused Deputy

IDOR occurs when an API allows callers to access objects merely by swapping IDs in the URL/body without checking ownership/relationships. In multi-tenant environments, IDOR frequently becomes cross-tenant data exposure.

Confused deputy occurs when a broadly privileged service is tricked by a caller into accessing resources outside the caller's permissions. For example, a backend holds a service token able to read all tenants, takes `tenant_id` from the browser, and runs queries without checking user membership.

### 11.1. Defensive Principles

- Retrieve resource tenant from server-side data.
- Constrain queries with the verified tenant ID.
- Verify the principal holds membership/permissions in the tenant.
- Check specific actions and resources.
- Never rely solely on client-supplied tenant headers for authorization decisions.
- Never let a backend use broader service privileges while bypassing caller permissions.
- Propagate tenant context across downstream calls and message queues.
- Use auditing to detect cross-tenant access attempts.

### 11.2. Avoid Checking Tenant Only at the First Controller

A request may invoke multiple services or enqueue background jobs. If the controller checks the tenant, yet a downstream service fetches a document by ID without a tenant filter, the vulnerability persists. Tenant context must be propagated across layers via a verified structure, and each data-owning service must enforce its own policies.

## 12. Tenant Isolation Across Data and Infrastructure Layers

Binding tenant in tokens is only one part of isolation. The same tenant boundary must be maintained across layers:

| Layer | Control |
| --- | --- |
| API | Verify token, tenant context, membership, and resource ownership. |
| Database | Tenant-aware queries, composite keys, and row-level security where appropriate. |
| Object storage | Tenant-scoped buckets/prefixes/key namespaces; verify permissions before issuing download URLs. |
| Cache | Cache keys include verified tenant ID; avoid standalone object IDs. |
| Search index | Mandatory tenant filters; prevent clients from stripping filters. |
| Message queue | Messages carry authenticated tenant context; consumers verify tenant assignments. |
| Background job | Job context binds tenant and principal/actor; re-verify prior to execution. |
| Export/report | Files and download links bound to tenant; explicit permissions and expiration. |
| Audit/log | Record tenant, principal, resource, and correlation ID; avoid logging unnecessary tokens/PII. |

### 12.1. Cache Keys

Never use `invoice:inv-9001` as a cache key if invoice IDs are not guaranteed globally unique or if the cache is shared across tenants. Use a namespace containing the verified tenant context, such as `tenant-alpha:invoice:inv-9001`.

When tenant context changes, stale caches must not be reused mistakenly. Cache invalidation must also include the tenant namespace.

### 12.2. Object Storage and Signed URLs

A signed URL allows downloading a file without an access token on every request. Before generating the URL, the API must verify tenant ownership and file access permissions. URLs should have short expirations, restrict methods/objects, and prevent substituting object keys to download another tenant's file.

### 12.3. Database Row-Level Security

Row-level security (RLS) provides an extra layer of defense. However, the tenant context passed into the DB session must come from a verified server layer; if clients can set the tenant session variable themselves, RLS offers no protection. Check connection pooling so context from one request does not leak to the next request.

## 13. Secure Request Processing Example

The pseudocode below illustrates the language- and framework-agnostic order of checks:

~~~text
function readInvoice(request):
    token = extractBearerToken(request)
    principal = verifyAccessToken(token, expectedIssuer, billingApiAudience)

    requestedTenant = request.path.tenantId
    invoiceId = request.path.invoiceId

    invoice = repository.findInvoice(invoiceId)
    if invoice is missing:
        return notFound()

    resourceTenant = invoice.tenantId

    if requestedTenant != resourceTenant:
        return notFoundOrForbidden()

    if not tenantPolicy.canAccess(principal, resourceTenant):
        return notFoundOrForbidden()

    if not authorization.can(principal, "invoices.read", invoice):
        return forbidden()

    audit.record(
        principal=principal.subject,
        tenant=resourceTenant,
        resource=invoice.id,
        action="invoices.read"
    )

    return invoice
~~~

In real implementations, the repository can query directly by invoice ID and policy-verified tenant context to avoid loading unnecessary objects. The crucial requirement is that the resource tenant is verified and permissions are enforced on the actual object.

## 14. Handling Missing, Incorrect, or Ambiguous Tenant Tokens

Never guess the tenant context when token semantics are unclear.

| Scenario | Safe Behavior |
| --- | --- |
| Token lacks a tenant claim, yet API requires a tenant-scoped principal | Reject or require an appropriate authorization/context flow; never default to all tenants. |
| Tenant claim does not belong to a trusted issuer/profile | Reject the token or claim per policy. |
| Path tenant differs from verified active tenant | Reject, unless policy permits controlled context switching. |
| User has membership, but membership is suspended | Reject based on current status. |
| Token has roles, but it is unclear which tenant the roles apply to | Do not use those roles to grant tenant permissions. |
| Resource lacks valid tenant ownership | Deny access; route to malformed-data/quarantine handling. |
| Workload requests a tenant outside its assignment | Reject and record audit/alert. |
| Duplicate or mis-mapped tenant IDs across issuers | Use namespaced/issuer-aware identifiers; never compare raw ID strings alone. |

If multiple issuers can generate identical tenant ID values, internal identifiers must incorporate the appropriate issuer or namespace. Never compare a string tenant ID while ignoring the authority that issued it.

## 15. Tenant Context in API Gateways and Microservices

A gateway may verify the initial token and attach tenant context to internal requests. However, a gateway must not cause all services to trust a tenant header without a trust boundary.

Options:

- Each service independently verifies the access token and tenant policy.
- The gateway verifies the token and issues a signed/protected internal assertion, which services verify.
- Service-to-service calls use workload identity and tokens dedicated to the downstream API.

Whichever approach is chosen:

- Block external clients from sending internal headers like `X-Verified-Tenant`.
- Authenticate gateway-to-service connections and restrict network paths.
- Bind internal assertions/tokens to audience, expiration, and issuer.
- Never let a service accept tokens intended for another API.
- Data-owning services must enforce tenant isolation at the data boundary.

## 16. Auditing and Monitoring Tenant Access

Audit records for sensitive decisions should include:

- Issuer and client/application identity.
- Subject or workload principal reference.
- Verified tenant context.
- Resource tenant and resource identifier.
- Requested action.
- Scope/role/policy decision reference.
- Allow/deny outcome and generalized reason.
- Correlation/request ID and timestamp.

Do not log raw access tokens, refresh tokens, ID tokens, or cookies in audit logs. Avoid logging excessive personal data unless necessary for investigation.

Signals worth monitoring:

- A principal repeatedly probing tenant IDs outside its membership.
- Request path tenant mismatching resource tenant.
- A workload accessing tenants outside its assignment.
- Spikes in cross-tenant 403/404 rates.
- Cache/search queries missing tenant filters.
- A token/client appearing in an unusual tenant context.
- Rapid tenant switching or context changes after a sensitive request has started.

Do not automatically assume an attack from a single mismatched-tenant request; it could be a UI bug or stale data. Correlate frequency, principal, resource, client, and behavior to alert appropriately.

## 17. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Trusting client-sent `tenant_id` in headers/body | Users can pick another tenant by modifying the request. | Verify tenant context from token/membership/policy; treat headers as input. |
| Only verifying JWT signature | Valid tokens can still be used to access another tenant's resources. | Check audience, scopes, tenant context, membership, and ownership. |
| Equating home tenant with resource tenant | Users invited to other tenants fail to get proper access or get wrong permissions. | Separate home, active, and resource tenants. |
| Using URL tenant ID as the sole condition | IDOR/cross-tenant access when changing the URL. | Load the resource and verify tenant ownership. |
| Using scopes in place of membership | User has API scope yet does not belong to the resource's tenant. | Check tenant-scoped membership and policies. |
| Using tenantless `Admin` role | Tenant role may be interpreted as platform admin. | Define role semantics and bind explicitly to tenants. |
| Switching tenants by changing a header | Old token is used in a new context not granted by the AS. | Verify membership and obtain a new context/token when needed. |
| Backend using broad service token instead of user policy | Confused deputy lets callers access other tenants. | Preserve subject/actor and enforce delegated authorization. |
| Token exchange changing audience without checking tenant | Downstream token carries unauthorized context. | AS validates subject, actor, tenant, resource, and scopes. |
| Cache keys lacking tenant | Data from one tenant can be returned to another. | Namespace caches by verified tenant. |
| RLS relying on caller-set tenant variables | Callers can switch DB tenant context. | Set context only from verified server code; check pooling. |
| Gateway trusting `X-Verified-Tenant` from the Internet | Attackers spoof internal tenant context. | Strip incoming headers, authenticate the gateway, and protect internal assertions. |
| Workloads holding unrestricted all-tenants rights | A single bug/compromise impacts all customers. | Use tenant assignments, least privilege, and per-tenant auditing. |
| Operators using cross-tenant rights routinely | Difficult to govern customer data access. | Use temporary support privileges, step-up auth, approval, and auditing. |

## 18. Tenant Isolation Test Matrix

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Tenant Alpha token reads Alpha resource with active membership | Allowed if scope/action policy is satisfied. |
| 2 | Tenant Alpha token reads Beta resource | Denied; Beta data not returned. |
| 3 | Path says Alpha, yet resource ID belongs to Beta | Denied or 404 per policy. |
| 4 | `X-Tenant-ID` header changed from Alpha to Beta | Does not alter authorization context without verification. |
| 5 | User with home tenant Alpha has viewer membership in Beta | Grants only viewer permissions on relevant Beta resources. |
| 6 | User membership removed after token issuance | Denied per the system's freshness/revocation mechanism. |
| 7 | Token missing tenant context on API requiring tenant-specific access | Denied or prompts for valid context issuance. |
| 8 | Token has right tenant yet wrong audience | RS denies. |
| 9 | Token has right tenant/audience yet lacks scope | RS denies authorization. |
| 10 | Scope is sufficient, yet user lacks permission on specific invoice | RS denies. |
| 11 | Workload assigned Alpha requests Beta | Denied and audited. |
| 12 | Platform operator permitted to support Beta with valid ticket and step-up auth | Allowed strictly within approved scope/duration and audited. |
| 13 | Operator token support window expires | Cross-tenant access denied. |
| 14 | Token exchange requests tenant outside membership/assignment | AS denies or refuses to issue that context. |
| 15 | Cache key relies solely on resource ID shared across tenants | Test catches issue and requires tenant namespace. |
| 16 | Message queue contains forged tenant ID | Consumer checks workload assignment and resource ownership; denies. |
| 17 | Gateway receives forged internal header from client | Gateway strips/overwrites it; service does not trust unauthenticated headers. |
| 18 | DB connection pool reuses connection from tenant Alpha for Beta | Context is reset/re-set; no cross-tenant data leakage. |

## 19. Implementation Checklist

**Token and identity**

- [ ] Verify signature/active status, issuer, audience, lifetime, and token profile before using claims.
- [ ] Define exact semantics of tenant claims per issuer.
- [ ] Distinguish home tenant, active tenant, resource tenant, and client/workload tenant.
- [ ] Do not treat tenant IDs as secrets or proof of authorization.
- [ ] Do not use ambiguous claims/roles to grant tenant permissions.

**Resource authorization**

- [ ] Determine resource tenant from a trusted server-side data source.
- [ ] Bind tenant context to resource tenant per policy.
- [ ] Check membership, status, role, scope, and object/action permissions.
- [ ] Never rely solely on path, query, body, or tenant headers.
- [ ] Maintain tenant scope across queries, transactions, exports, and downstream calls.
- [ ] Distinguish delegated users, workload principals, and platform operators.

**Tenant switching and services**

- [ ] Tenant switching verifies membership and establishes an appropriate context/token.
- [ ] State/PKCE/nonce and CSRF protection are properly preserved when authorization redirects occur.
- [ ] Caches, tabs, background requests, and UI state are isolated per tenant.
- [ ] Token exchange preserves subject/actor, audience, scopes, and tenant context.
- [ ] Workloads have explicit tenant assignments; batch jobs verify each tenant.
- [ ] Cross-tenant admin requires step-up auth, approval, expiry, and auditing.

**Data isolation and operations**

- [ ] Databases, object storage, caches, search, queues, and exports enforce tenant boundaries.
- [ ] Gateways strip internal tenant headers from clients and authenticate trust boundaries.
- [ ] Audit tenant/principal/resource/action and alert on cross-tenant anomalies.
- [ ] Run negative tests across tenants and direct access paths.
- [ ] Membership revocation and token freshness meet security goals.

## 20. Conclusion

A tenant claim in an access token is contextual data asserted by the issuer once the token is verified; it does not automatically grant access to every resource in that same tenant. Each request must bind the principal and tenant context to the resource's actual tenant, current membership, scopes, and business policies. Tenant values supplied by clients in URLs, headers, or bodies are merely inputs, not proof of access rights.

Distinguish home tenant, active tenant, resource tenant, and workload assignments; handle tenant switching as an authorization context change; maintain tenant boundaries end-to-end across APIs, databases, caches, storage, queues, and downstream services. For cross-tenant privileges, use dedicated principals and policies with time limits and auditing. Test valid tokens paired with resources belonging to other tenants to prove that tenant isolation is genuinely enforced.
