# Tenant-scoped token

## 1. What is a tenant-scoped token?

In a multi-tenant system, the same person can belong to multiple organizations and hold different permissions in each organization. If an API knows only who the caller is without knowing which tenant the permissions apply to, a role like `ADMIN` can easily be misinterpreted as platform-wide administrative power.

A **tenant-scoped token** is a token valid within the scope of one clearly identified tenant. In this lesson, the term primarily refers to an **access token** used to call APIs. The API must verify the token's tenant scope alongside identity, token audience, action permissions, and the target resource.

For example, Lan holds two memberships:

| Tenant | Lan's role | Typical permitted actions |
| --- | --- | --- |
| Sao Mai Company, `tnt_sao_mai` | Project Administrator | Read, create, and update projects per policy |
| Dai Duong Company, `tnt_dai_duong` | Viewer | Read granted projects |

When Lan operates in Sao Mai, the system may issue a token scoped solely to `tnt_sao_mai`. That token must not be used to perform operations at Dai Duong, even though Lan is also a member of Dai Duong.

This separates two questions:

- **Identity:** which human or workload is calling?
- **Authorization scope:** what is the caller permitted to do, on which API, and in which tenant?

A tenant-scoped token helps express the second scope. It does not remove the API's responsibility to check permissions.

## 2. Tenant, audience, and scope are three distinct dimensions

An access token can carry information spanning multiple authorization dimensions:

| Component | Question to answer | Example |
| --- | --- | --- |
| Issuer | Who issued and takes responsibility for the token? | `https://identity.example.com/` |
| Subject or principal | Which identity is represented? | `user_lan` |
| Audience | Which API or resource server may accept the token? | `project-api` |
| Tenant | Which organizational scope is permitted for operations? | `tnt_sao_mai` |
| Scope or permission | Which set of actions is granted? | `projects:read` |
| Expiration | Within what window is the token accepted? | Expiration timestamp |
| Client or authorized party | Which application participated in the grant flow? | Project management app |

Exact fields depend on the token type, issuer, and contract among components. Not every access token carries all information in the same format.

A token for the right tenant but wrong audience must still be rejected. A token for the right API and tenant carrying only read permissions must not be allowed to delete data.

The access decision can be expressed with this model:

```text
Allow when:
  token is authenticated and valid
  AND issuer is trusted for the scope under evaluation
  AND audience matches current API
  AND token tenant matches target tenant
  AND tenant state and access relationship permit access
  AND token permissions and policy allow the action
  AND resource belongs to the right tenant and satisfies access conditions
```

This is a mental model, not an expression replacing full policy design. Some systems also check authentication strength, device conditions, resource ownership, or approval requirements.

## 3. Representing the tenant in a token

### 3.1. JWT access token example

Illustrative payload:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user_lan",
  "aud": "project-api",
  "iat": 2000000000,
  "exp": 2000000600,
  "jti": "at_f83b12",
  "tenant_id": "tnt_sao_mai",
  "scope": "projects:read projects:write",
  "tenant_roles": ["PROJECT_ADMIN"]
}
```

`tenant_id` and `tenant_roles` in this example are application-contract claims. Never assume all identity providers use them or that similarly named claims always carry the same meaning.

The ten-minute lifetime in the example is purely illustrative. Production lifetimes must be based on risk, revocation requirements, and how the system checks state.

The meaning of the role here must be unambiguous:

```text
PROJECT_ADMIN in tnt_sao_mai
```

Never interpret it as:

```text
PROJECT_ADMIN in any tenant whose ID user_lan knows
```

The `jti` claim helps identify a token for tracking or building a blocklist, yet having this claim does not create token revocation by itself. Services must actually consult the corresponding state source if the design relies on it.

Signed JWTs typically protect only integrity and issuer provenance; the payload is not encrypted by default. Never place secrets, passwords, or unnecessary sensitive data inside tokens.

### 3.2. Tenant-scoped does not mean JWT

An opaque access token can also be bound to a tenant. In that case, the tenant and permissions are stored server-side or retrieved by the API via a token-state verification mechanism, such as introspection when supported by the system.

```text
Opaque token
   → verify or look up trusted state
   → principal + tenant + audience + permissions + validity
```

The essential property is that **authorization scope is established and enforced**, not whether the client can read the tenant inside the token string.

Clients do not need to parse access tokens themselves to determine actual privileges. The UI may display the currently selected tenant, while the API remains where access control is enforced.

## 4. Issuing tokens for the right tenant

### 4.1. Input tenant is a selection request

When Lan selects Sao Mai, the `tnt_sao_mai` value from the UI or URL expresses only intent. The token issuer must check:

1. Identity or login session is authenticated.
2. Target tenant exists and is in a state permitting authorization grants.
3. User has a membership or appropriate access relationship with the tenant.
4. Client is authorized to participate in this grant flow.
5. Target API and requested permissions fall within granted bounds.
6. Additional conditions such as MFA or session policies are satisfied if required by the action.

The token issuer must never copy the tenant from a client parameter into a token and sign it while skipping these checks.

Example conceptual flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Application
    participant A as Authorization Service
    participant M as Membership Store
    participant R as Project API

    U->>C: Select Sao Mai tenant
    C->>A: Request authorization for target tenant and API
    A->>A: Authenticate session, client, and request
    A->>M: Check permissions in Sao Mai tenant
    M-->>A: Active membership and permission bounds
    A-->>C: Access token scoped to Sao Mai
    C->>R: Call API with token
    R->>R: Verify token, tenant, and resource permissions
    R-->>C: Result within Sao Mai scope
```

The diagram does not prescribe a standard OAuth endpoint or parameter for tenant switching. Exact mechanisms depend on the authorization server and supported protocols.

### 4.2. Issued permissions must stay within the intersection of bounds

Not every scope requested by a client is granted.

```text
Granted permissions
  lie within principal's active permissions in the tenant
  AND permissions the client is allowed to request
  AND permissions supported by the target API
  AND constraints of the token-issuance policy.
```

If Lan has only read permissions at Dai Duong, sending `projects:write` in the request must not produce a token that writes data at Dai Duong.

If a tenant uses its own IdP, the authorization server must verify exactly which connection or issuer holds authority for that tenant. Never rely solely on user email or client-supplied domain names to establish memberships and roles.

A valid signature from a known IdP is insufficient to trust that IdP to assert admin rights for every tenant on the platform.

## 5. Verifying tokens at the resource server

### 5.1. Validate the token before trusting claims

For JWTs, the resource server must perform validation per its token contract, including appropriate checks such as:

- Correct token type accepted by the API.
- Valid signature using an allowed algorithm and key.
- Issuer matching the configured trusted source.
- Audience intended for the current API.
- Token unexpired and meeting relevant time constraints.
- Required claims present, properly typed, and semantically valid.

Never equate successfully decoding the payload with validation. Also never substitute a login ID token for an API access token.

For opaque tokens, the API must rely on verification results from a trusted source per system contract; never infer a tenant from characters inside the token string.

Verification keys or endpoints must be obtained from trusted configuration. Never fetch a URL supplied inside an unverified token and treat the result as trusted proof.

### 5.2. Cross-checking the token tenant against the target tenant

Suppose the request is:

```http
GET /tenants/tnt_dai_duong/projects/project_42
Authorization: Bearer <access-token-for-sao-mai>
```

A valid token for Sao Mai must not work for this request. The API must reject it because the target tenant differs from the token tenant.

Do not silently rewrite the request to Sao Mai just to continue processing, because other components may already have used the URL tenant to build cache keys, select data stores, or write audit logs. Such inconsistency can lead to reading or writing across the wrong boundary.

Tenants supplied in headers or bodies must obey the same rule. Having one verified tenant claim does not make other tenant values appearing elsewhere in the request trustworthy.

### 5.3. Binding resources to the established tenant

Once a valid tenant is established, resource queries must preserve the tenant constraint:

```sql
SELECT id, name, owner_id
FROM projects
WHERE tenant_id = :verified_tenant_id
  AND id = :project_id;
```

`:verified_tenant_id` comes from the server-verified context. Never take raw values from the body as the query scope.

Finding the right resource inside the tenant still does not replace action-level policy. Someone permitted to view a project is not automatically allowed to edit, delete, or grant access to others.

Java-style pseudocode:

```java
ProjectView readProject(
    HttpRequest request,
    String requestedTenant,
    String projectId
) {
    VerifiedAccessToken token =
        accessTokens.requireValidFor(request, "project-api");

    String tenantId = tenantIds.requireCanonical(
        token.requireStringClaim("tenant_id")
    );

    if (!tenantId.equals(tenantIds.requireCanonical(requestedTenant))) {
        throw accessDenied();
    }

    tenantAuthority.requireIssuerAllowed(token.issuer(), tenantId);
    tenantRegistry.requireActive(tenantId);

    TenantAccessContext context =
        tenantAccess.requireCurrentAccess(token, tenantId);

    Project project = projects.findByTenantAndId(tenantId, projectId)
        .orElseThrow(this::notFound);

    permissions.require(context, "projects:read", project);

    return views.forAuthorizedReader(context, project);
}
```

The code above is architectural illustration, not a complete program. `requireCurrentAccess` represents state checking per the system's chosen model; not every API must query the membership database directly on every request.

APIs may use caches or authorization state inside tokens, provided revocation latency, invalidation mechanisms, and failure behavior when mandatory conditions cannot be verified are clearly specified.

## 6. Switching tenants means changing authorization scope

### 6.1. Never alter claims on the client

The Sao Mai token was issued for a specific scope. Clients cannot rewrite `tenant_id` to Dai Duong and continue using the token. With signed JWTs, modifying the payload breaks signature verification.

The proper way to switch tenants is via an authorization flow supported by the system:

```text
Current session or identity
  → request switch to target tenant
  → verify permissions in target tenant
  → issue new context or token with matching scope.
```

If token exchange is used, the system must explicitly support and govern that flow. Never assume every authorization server permits exchanging a token for another tenant.

Old tokens continue carrying their old meaning until they expire or are invalidated by design. Changing tenants in the UI does not alter the content or validity of already-issued tokens.

### 6.2. Multiple tabs and in-flight requests

Suppose Tab A has Sao Mai open and Tab B has Dai Duong open. If the app stores a single shared `currentToken` variable without scope management, Tab B can swap the token while Tab A is still displaying Sao Mai data and URLs.

Consistency must be maintained across:

- The tenant displayed in the UI.
- The target tenant in the request.
- The tenant of the access token used for that request.
- Client-side data caches.
- In-flight requests and returned responses.

When switching tenants, the application must prevent responses from old-tenant requests from rendering under the new tenant. In-flight requests can be canceled or stale responses discarded if context has changed.

The resource server must still cross-check token tenant against target tenant, because client consistency improves UX and reduces errors; it is not a security boundary.

### 6.3. Refresh tokens are not tickets to select any tenant

A refresh token represents an authorization grant managed by the authorization server. Whether it can mint access tokens for one or multiple tenants depends on the system's contract and policy.

Never blindly accept requests like:

```text
refresh token for tenant A grant
  + tenant_id=B
  → tenant B access token
```

Before issuing a new token, the authorization server must verify that the target tenant falls within the grant scope and current permissions still allow it. If a separate tenant-switch flow is required, clients must use that flow.

If refresh tokens are stored in browser or web sessions, endpoints consuming them must be protected according to credential storage and session mechanics, including defenses against forged requests when cookies are sent automatically.

## 7. Permission changes while a token remains unexpired

### 7.1. Access tokens can carry a stale snapshot of permissions

Scenario:

```text
09:00  Lan receives a token with write permission at Sao Mai.
09:02  Administrator revokes write permission.
09:03  Lan sends a request using the old token.
09:10  Token reaches expiration.
```

If the API validates only signature, expiration, and permissions embedded in the token, stale permissions may continue being accepted until expiration. This is a property that must be designed and documented—never fixed merely by naming the token "tenant-scoped."

Options that can be combined:

| Mechanism | Effect | Trade-offs |
| --- | --- | --- |
| Short-lived access tokens | Limits the window for using stale permission snapshots | Does not guarantee immediate revocation |
| Server-side token status checks | Reflects revoked tokens or grants | Depends on availability and status-cache TTL |
| Live membership or policy checks | Evaluates permissions against fresher state than the token | Lookup cost and data consistency |
| Authorization version checks | Detects tokens carrying older permission versions if fully implemented | Requires a trustworthy source of current version |
| Revoked token or session lists | Blocks specific invalidated identifiers | Requires state distribution and lifecycle management |

A custom claim like `authorization_version` has zero revocation effect unless the API actually compares it against the current version.

Membership caches, introspection caches, and version caches also introduce lag. Cache lifetimes must fit within the system's permission-revocation targets.

### 7.2. Revoking membership vs. disabling global identity

Lan can be removed from Sao Mai while remaining a valid member of Dai Duong. Revocation workflows must match the exact scope:

- Block minting new tokens for Sao Mai.
- Handle tokens, refresh grants, or sessions associated with Sao Mai per design.
- Update or invalidate Sao Mai permission caches.
- Preserve or revoke permissions in other tenants strictly according to the business event.

Do not delete the global identity by default when only one membership is revoked. Conversely, when a global identity is disabled, blocking only one tenant is insufficient.

Suspended tenants also require explicit enforcement rules for unexpired tokens. Client-side logout does not guarantee every issued access token is revoked across every service.

## 8. Workload tokens and special support privileges

### 8.1. Workloads also need tenant scope

A data-sync service or report-export job may operate without an interactive user. When using workload identities, the system still needs to determine:

```text
Which workload?
Which tenants may it access?
Which APIs may it call?
Which actions may it perform?
During what time window?
```

Never conclude that an authenticated client may pick any arbitrary `tenant_id`.

For example, the `billing-exporter` service holds a grant to read invoices for Sao Mai. If it requests a token for Dai Duong, the authorization server must verify an independent grant or matching policy.

For background jobs, a user's access token may expire before the job runs. Do not solve this by copying the user's token into a queue and arbitrarily extending its validity. Explicitly define whether the job runs on behalf of the user, under a workload identity, or via a bounded delegation mechanism.

### 8.2. Cross-tenant privileges must be modeled separately

Support staff or operations services may need to operate across multiple tenants. That case warrants a governed special-grant mechanism rather than turning normal tenant tokens into global powers.

Record the acting identity, affected tenant, allowed actions, time limit, and authorization basis. If a token still acts on behalf of someone else, preserve the distinction between the impersonated user and the actor who actually initiated the operation.

A value like `tenant_id="*"` has no standard meaning on its own. If a product has cross-tenant admin tokens, APIs must govern them with an explicit contract and policy; never let regular tenant endpoints treat wildcards as skipping tenant isolation.

## 9. Propagating tokens and context across services

Suppose API A receives a token intended for A, then calls API B. That token is not automatically valid at B, even when both APIs serve the same tenant.

Use a system-supported token issuance or exchange mechanism to obtain a credential suitable for B. Downstream permissions must remain bounded by tenant, action, and allowed delegation relationships.

```text
Client
  → token for API A, Sao Mai tenant
  → API A verifies request
  → appropriate credential for API B via supported mechanism
  → API B independently verifies caller, tenant, and permissions.
```

Avoid giving API A an overly broad credential and letting it act on whatever tenant the client asks for. Over-privileged services become intermediaries executing actions beyond the caller's rights.

If a gateway forwards the tenant via an internal header, authenticate the header source and prevent clients from spoofing it or bypassing the gateway directly to backends. A header name alone never makes data trustworthy.

Downstream caches, audits, and data queries must also use the same established tenant context. Never let one layer use the token's tenant while another layer trusts an unverified tenant in the body.

## 10. Testing the boundaries of tenant-scoped tokens

| Scenario | Expected outcome |
| --- | --- |
| Tenant A token sent to tenant B path | Rejected due to tenant scope mismatch |
| Validly signed tenant A token with wrong audience | Rejected by the unintended API |
| Token with tenant claim but invalid signature | Never trust any claim to grant access |
| Read-only token used for an update | Rejected by action permission checks |
| Tenant A's issuer asserts permissions for tenant B outside authority | Rejected per issuer-to-tenant trust mapping |
| Valid token, yet target project belongs to another tenant | Cannot read or modify that project |
| User modifies tenant in token-issuance request | Issued only if target tenant access is verified |
| Refresh token used to switch tenants outside grant | Cannot arbitrarily expand scope |
| Membership removed while token remains unexpired | Behavior meets designed revocation targets |
| Two tabs switch tenants independently | Tokens, URLs, and displayed data do not mix scopes |
| Workload requests an ungranted tenant | Cannot obtain or exercise that tenant's permissions |
| API A's token forwarded verbatim to API B | B rejects if audience and contract do not match |
| Required status-verification source is unreachable | Never fail open on unverified authorization conditions |

Tenant-scoped tokens work when scope is preserved from token issuance all the way to resource access. Tokens must be issued only after checking tenant permissions, verified by APIs per explicit contracts, and combined with permission state, policies, and data constraints. Simply adding a tenant claim to a payload without enforcing these conditions does not create tenant isolation.
