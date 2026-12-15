# Avoiding Issuing Over-Privileged or Over-Scoped Tokens

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This article applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. Why Must Tokens Never Carry More Privileges Than Needed?

An access token is a credential that a client presents to a resource server to request resource access. Claims such as `scope`, `roles`, `permissions`, `tenant_id`, or business-specific privileges can directly influence authorization decisions.

If an issuer issues a token with broader permissions than needed, a bug in a client, API, or workflow can turn into excessive access. When a token is exposed, the blast radius is also larger. Therefore, each token must follow the principle of **least privilege**: carrying only the permissions necessary for the specific purpose, subject, client, resource, and duration.

Distinguish three permission sets:

- **Requested permissions/scopes:** permissions asked for by the client or user.
- **Eligible permissions:** permissions the subject, client, grant, and policy permit in the current context.
- **Granted permissions:** permissions the issuer actually decides to grant and write into the token.

Typically:

\[
Granted \subseteq Requested \cap Eligible
\]

The granted set must not exceed either the request or the legitimate rights of the subject/client/grant. Depending on the protocol and policy, the issuer may grant a subset (downscope) or reject the entire request if it cannot be fulfilled safely.

**Never copy scopes/roles directly from the request into the JWT.** The request is only a proposal; the issuer must compute permissions server-side from authoritative sources.

## 2. Precisely Identifying Needs Before Granting Permissions

Before creating an access token, understand clearly what the token will be used for. Looking only at the requested scope string is insufficient. Evaluate:

1. **Subject:** which user, client, service account, or workload is being represented?
2. **Client:** which application requests the token, and which grants is that client permitted to use?
3. **Resource/audience:** which API or resource is the token meant for?
4. **Action:** which operations are genuinely needed, such as read, create, update, delete, or refund?
5. **Object/tenant boundary:** which record, account, organization, or tenant do the permissions apply to?
6. **Context:** session state, authentication level, consent, organization policy, and current risk?
7. **Duration:** how long do permissions need to persist, and is re-authentication needed for sensitive actions?

For example, an order-management app only needs to view orders belonging to `tenant-a`. Requesting a token with `orders:read` for the Orders API may be appropriate. Granting `orders:write`, `orders:refund`, `users:manage`, or another tenant's permissions is unnecessary and risks privilege escalation.

### 2.1. Describing Permissions by Action and Resource

Scopes should have clear semantics. For example:

| Illustrative Scope | Meaning |
| --- | --- |
| `orders:read` | Read orders per resource policy |
| `orders:create` | Create orders |
| `orders:update` | Update permitted attributes |
| `orders:cancel` | Cancel orders |
| `orders:refund` | Execute or request refunds |
| `users:read` | Read user data within granted scope |
| `users:manage` | Administer users per dedicated policy |

This is a system-specific convention, not a universal standard scope list. Overly broad scopes like `admin` or `full_access` are hard to control and easily misused beyond their original intent. If a broad scope is unavoidable for certain tasks, tightly constrain the subject, audience, lifetime, and stepped-up authentication requirements.

### 2.2. Scopes Do Not Replace Per-Resource Authorization Checks

Scopes in a token typically express the types of operations a client/subject may request. They do not automatically prove the subject may access every record of that resource type.

For example, `orders:read` does not mean a user can view every order. The resource server still needs to verify:

- whether the order belongs to the permitted subject or organization;
- whether the subject holds active membership in the tenant owning the order;
- whether ownership, data partitioning, or business relationship rules apply;
- whether the resource's state permits that operation.

This is the distinction between **coarse-grained permission** in the token and **fine-grained authorization** at access time.

## 3. Computing Granted Permissions from Multiple Constraints

A safe way to model final permissions is as the intersection of constraints:

\[
Granted = Requested \cap SubjectPolicy \cap ClientPolicy \cap GrantPolicy \cap ResourcePolicy
\]

Where:

- `Requested`: scopes/actions proposed by the request.
- `SubjectPolicy`: current permissions of the subject.
- `ClientPolicy`: permissions the client is permitted to request.
- `GrantPolicy`: permissions consented or authorized within the grant.
- `ResourcePolicy`: permissions valid for the audience, tenant, and resource.

This permission set is still subject to additional conditions such as authentication level, account status, lifetime, risk policy, and business constraints.

Example:

| Constraint | Permitted Rights |
| --- | --- |
| Client requests | `orders:read orders:refund` |
| Subject permissions | `orders:read orders:cancel` |
| Grant/consent | `orders:read orders:refund` |
| Client policy | `orders:read orders:refund` |
| Resource policy for current tenant | `orders:read` |
| **Result** | **`orders:read`** |

Even though the subject and client might be eligible for refund permissions in other contexts, the current resource policy permits only reading. The issuer places only `orders:read` into the token.

### 3.1. Do Not Expand Privileges with Default Scopes

Some systems apply a default scope when a request omits the scope field. Clearly define what the default is and ensure it does not accidentally grant broad access:

- Defaults must be the minimum permission set suitable for the client and resource.
- Never default to `admin`, `write`, or administrative privileges when a request lacks scope.
- If the client omits scope and no safe default exists, reject or apply an agreed profile.
- Do not let default scopes differ silently across nodes or environments.

**Omitting a request does not imply consenting to full permissions.**

### 3.2. Avoid Uncontrolled Wildcards

Values like `*`, `orders:*`, or `admin:*` may seem convenient but expand privilege surface area. If wildcards are supported:

- define exactly which actions a wildcard covers;
- allow only approved clients/roles to use them;
- check audience and tenant;
- never let wildcards bypass deny rules;
- audit and test permission combinations;
- prefer explicit action lists for sensitive permissions.

## 4. Distinguishing Role, Scope, and Permission

These three concepts are related but not identical:

- **Role:** a bundle of responsibilities or functions assigned to a subject within a domain.
- **Permission:** a specific right on an action/resource.
- **Scope:** the access boundary a client is permitted to exercise per the protocol or authorization server.

For example, `finance_manager` may be a role in an organization, yet it does not necessarily grant every financial permission across every tenant. A policy engine can translate roles into concrete permissions based on resource, state, and context. Tokens should carry scopes/permissions suited to the audience and actual need, rather than copying all user roles.

| Data | Safe Usage |
| --- | --- |
| Role from directory | Input for policy engine evaluation; verify source and scope |
| Permission from policy engine | Can be placed in token if needed and matching audience |
| Scope from request | Strictly a request; must be bounded by grant and policy |
| Admin flag from client | Untrusted; must come from an authoritative source |
| Tenant membership | Verify current status and binding to subject/resource |

Do not turn every directory group into a scope. A group may exist for org charts, reporting, or HR classification rather than API access rights.

## 5. Audience and Resource Are Also Permission Boundaries

A token with the right scopes but an overly broad audience can still be accepted in more places than intended. Constrain privileges by resource simultaneously:

- Select audience from the resource registry or configured policy.
- Never let clients request an arbitrary URL and turn it into an audience.
- Issue separate tokens per resource server when architecture and protocol require.
- Never reuse an access token for an API with a different authorization model.
- If a profile supports multiple audiences, each resource server must verify its own permissions and audience; avoid including unnecessary recipients.

Example: `orders:read` meant for the Orders API must not work by default on the Payments API. Even for the same subject and client, permissions must be re-evaluated per resource.

OAuth Resource Indicators (RFC 8707) provide a mechanism for clients to indicate intended resources; the authorization server must still verify the client/grant has access to that resource. A resource indicator is not a license for a client to pick any arbitrary resource.

## 6. Handling Scope Requests: Downscope or Reject?

When a client requests more scopes than can be granted, the issuer needs a consistent policy:

### 6.1. Downscope

Issue a subset when:

- permitted by the protocol/profile;
- the remaining permissions still fulfill a valid purpose of the request;
- the client can handle the actual result;
- the response clearly reports granted scopes so the client has no misunderstanding.

Example: a client requests `orders:read orders:refund` but is granted only `orders:read`. The issuer returns an access token with only the granted scope and reflects the actual scope set per protocol rules.

### 6.2. Reject the Entire Request

Reject when:

- a scope mandatory for the business operation is disallowed;
- downscoping renders the transaction meaningless or could create an unsafe state;
- the client requests an invalid audience or grant;
- privilege escalation, spoofing, or policy violation is detected;
- it is unclear which permissions are legitimately allowed.

Never silently issue a different scope set without the client being able to observe it. The API contract must define how actual granted scopes, errors, and denied permissions are represented.

### 6.3. Never Self-Elevate Scopes During Refresh

A refresh token only permits obtaining new access tokens within the existing grant/session and active policies. If a client requests extra scopes during refresh:

- check whether the grant permits expansion;
- require new consent or authorization when required by protocol;
- re-evaluate subject, client, audience, and tenant permissions;
- never expand scopes simply because the client holds a valid refresh token.

A refresh token is evidence for continuing an already-issued grant, not a privilege to arbitrarily mint a new grant.

## 7. Distinguishing Client Credentials and Delegated Access

### 7.1. Client Credentials / Machine-to-Machine

In the client credentials flow, the client acts on its own behalf. The issuer must constrain:

- the authenticated client/workload identity;
- audiences/resources the client is permitted to call;
- scopes registered and granted to the workload;
- tenants, environments, or resources the workload may access;
- TTL and credential rotation conditions.

Never grant a user's permissions just because the client sends a user ID. If business logic requires a workload to act on behalf of a user, use an appropriate delegation mechanism.

### 7.2. Delegated Access

In delegated access, a client acts on behalf of a subject. Final permissions must be bounded by both the subject's permissions and the client's permissions/consent:

\[
DelegatedGrant \subseteq SubjectPermissions \cap ClientPermissions \cap Consent
\]

Example: a user grants the dashboard permission to read and update orders, while the dashboard is registered only for read scope. The dashboard's token must not receive update scope even though the user can update orders when using a different application.

Clearly establish:

- who the subject is;
- which client/actor is acting;
- within what bounds permissions are delegated;
- whether consent remains active;
- whether resource, tenant, time, or conditional constraints apply.

With token exchange, the subject token and actor token may carry distinct roles. The new token may only grant permissions within the allowed delegation and policy boundaries; never turn an input token with narrow rights into a new token with broader rights.

## 8. Enforcing Permissions by Tenant and Object

In multi-tenant systems, generic scopes may not suffice to constrain access. Combine tenant context with per-object checks.

Example request:

~~~json
{
  "resource": "orders-api",
  "tenant_id": "tenant-a",
  "scope": "orders:read orders:refund"
}
~~~

The issuer must not blindly trust `tenant_id` and `scope` in the request. It must:

1. Verify the subject is authenticated.
2. Check that the subject holds active membership in `tenant-a`.
3. Verify the client/grant is permitted to access the tenant and resource.
4. Compute effective scopes from the policy engine for subject/client/tenant.
5. Place only permitted tenant and scopes into the JWT.
6. The resource server continues checking ownership or per-order policies.

If a subject belongs to tenant A and tenant B but holds read permission only in tenant A, a token carrying tenant B or tenant B permissions is invalid. Never mix permission caches across tenants, and never look up roles by subject key alone when data requires tenant context.

## 9. Permission Claims Must Be Minimal and Timely

Do not place every permission of a subject into the token simply because the issuer can query them. The payload must serve the specific audience and point in time:

- Include only scopes/permissions the resource server needs to make decisions.
- Avoid coarse role claims when the API expects specific permissions.
- Limit the count and length of scopes/permissions.
- Omit internal administrative details or permissions belonging to other APIs.
- Recompute permissions at issuance time, especially after refresh or token exchange.
- Use short-lived access tokens and appropriate revocation/status checks if permissions change rapidly.
- Never treat permission claims as a substitute for resource-specific checks.

Permissions in a JWT are a snapshot at issuance time. If a role or membership is revoked right afterward, a self-contained token may stay valid until `exp` unless the resource server performs additional status checks. Token lifetime, introspection, denylists, or dynamic policy checks must be chosen according to risk.

## 10. Pre-Signing Permission Calculation Flow

~~~mermaid
flowchart TD
    A["Receive token request"] --> B["Verify client, grant, and subject"]
    B --> C{"Evidence and grant valid?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D["Determine resource, audience, and tenant"]
    D --> E{"Client permitted for resource/tenant?"}
    E -- "No" --> X
    E -- "Yes" --> F["Read requested scopes/actions"]
    F --> G["Compute subject, client, consent, and resource policies"]
    G --> H["Intersect permitted rights"]
    H --> I{"Rights satisfy request purpose?"}
    I -- "No" --> J["Reject or downscope per protocol"]
    I -- "Yes" --> K["Build claims from allowlist"]
    J --> L{"Valid permission set to issue?"}
    L -- "No" --> X
    L -- "Yes" --> K
    K --> M["Validate schema and permission limits"]
    M --> N{"Payload valid?"}
    N -- "No" --> X
    N -- "Yes" --> O["Sign JWT and return actual scopes"]
~~~

Core steps:

1. Verify client, grant, subject, and status.
2. Select resource/audience and tenant from permitted sources.
3. Treat requested scopes/actions as proposals.
4. Compute effective permissions from the policy engine and consent.
5. Intersect the request with all constraints.
6. Downscope or reject per contract.
7. Construct the payload from an allowlist, never copying the request.
8. Validate schema, scopes, audience, tenant, and lifetime.
9. Sign with the configured key; return the actual granted permissions.

## 11. Pseudocode for Issuing Least-Privilege Tokens

~~~text
function issueLeastPrivilegeToken(request, verifiedContext):
    client = clientRegistry.requireActive(verifiedContext.client)
    subject = identityStore.resolveVerifiedSubject(verifiedContext)
    grant = grantStore.requireActive(verifiedContext.grant)

    resource = resourceRegistry.requireKnown(request.resource)
    require clientPolicy.permitsResource(client, resource)
    require grantPolicy.permitsResource(grant, resource)

    tenant = tenantPolicy.resolveAndVerify(
        subject,
        client,
        grant,
        request.requestedTenant
    )

    requested = scopeParser.parse(request.requestedScopes)
    require requested.hasValidSyntax

    subjectPermissions = policyEngine.permissionsFor(
        subject,
        resource,
        tenant
    )
    clientPermissions = clientPolicy.permissionsFor(client, resource)
    grantPermissions = grantPolicy.permissionsFor(grant, resource)
    resourcePermissions = resource.policyAllowedPermissions

    eligible = intersect(
        subjectPermissions,
        clientPermissions,
        grantPermissions,
        resourcePermissions
    )

    granted = intersect(requested, eligible)
    if not policy.permitsDownscoping and granted != requested:
        reject("requested_scope_not_fully_granted")

    if granted is empty:
        reject("no_permitted_scope")

    claims = buildClaimsFromTrustedSources(
        issuer = configuredIssuer,
        subject = subject.stableId,
        audience = resource.audience,
        client = client.id,
        tenant = tenant.id,
        scopes = granted,
        expiration = tokenPolicy.expirationFor(resource, granted)
    )

    tokenProfile.validate(claims)
    return signWithConfiguredKey(claims, grantedScopeResponse = granted)
~~~

The pseudocode assumes permissions are expressed in the same comparable domain. In real systems, scopes, permissions, and resource policies may differ structurally; intersection must follow policy semantics rather than naive string matching. Rejection/downscoping and response formatting must comply with the protocol in use.

## 12. Practical Example: Dashboard Requests Broader Permissions

A dashboard wants to display a user's orders in tenant A. The client sends:

~~~json
{
  "resource": "orders-api",
  "requested_scope": "orders:read orders:update orders:refund",
  "requested_tenant": "tenant-a"
}
~~~

After verification:

| Constraint | Result |
| --- | --- |
| Subject | `user-84` active |
| Membership | `user-84` belongs to `tenant-a` |
| Client | `dashboard` permitted to access Orders API |
| Grant/consent | Permits only `orders:read` and `orders:update` |
| Subject policy | Holds `orders:read` and `orders:update`; lacks `orders:refund` |
| Client policy | Dashboard may only request read and update |
| Resource policy | Orders API allows both scopes above |
| **Granted scopes** | **`orders:read orders:update`** |

The issuer may downscope to the two valid scopes if the protocol allows and the client can handle it. If the business task strictly requires refund permission, the issuer should reject rather than returning a token that misleads the client into thinking the transaction was fully authorized.

The issued JWT payload might be:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "client_id": "dashboard",
  "tenant_id": "tenant-a",
  "scope": "orders:read orders:update",
  "iat": 1900000000,
  "exp": 1900000600
}
~~~

The token omits `orders:refund` because that permission was not granted. The Orders API must still verify the token, check scopes, and validate the subject's permissions on the specific order.

## 13. Testing Against Over-Privileged Issuance

| Scenario | Expected Outcome |
| --- | --- |
| Client requests scope not in allowlist | Reject or strip invalid items per contract; grant no permission |
| Client requests scope broader than grant | Explicit downscope or reject |
| Subject lacks permission | Do not grant that permission even if requested by client |
| Client not registered for scope | Do not grant scope |
| Consent revoked | Deny revoked delegated permissions |
| Disallowed audience | Reject issuance for that resource |
| Tenant does not belong to subject | Reject or require selecting a valid tenant |
| Request sends `role=admin` | Does not affect permission claims |
| Request omits scope | Never auto-grant full access; use only defined minimal default |
| Refresh requests new scope | Do not auto-expand grant |
| Permission revoked prior to refresh | New token must not carry old permission |
| Policy engine unresponsive | Fail-safe per policy; never fall back to broad default permissions |
| Scope contains wildcard | Grant only if wildcard is defined and permitted by policy |
| Token has multiple unnecessary audiences | Reject or restrict per profile |

Also test combined scenarios: subject has permission but client does not; client has permission but consent is missing; permission is valid in tenant A but request targets tenant B; scope is valid for API A while audience is API B; and tokens issued before a permission was revoked.

## 14. Mistakes to Avoid

- Copying scopes or roles from the request into the JWT.
- Granting all of a user's roles instead of computing permissions per audience and purpose.
- Treating requested scope as granted permission.
- Using wildcards or `admin` as defaults.
- Failing to intersect subject, client, grant, consent, and resource policy permissions.
- Allowing arbitrary audiences or shared tokens across APIs.
- Treating scopes as access rights to every object in a resource.
- Granting user permissions for service-to-service calls merely because the client sent a user ID.
- Using a refresh token to expand scopes without fresh authorization/consent.
- Not recomputing permissions on refresh or token exchange.
- Using permission caches without tenant binding or freshness checks.
- Falling back to broad permission sets when the policy engine errors out.
- Not clearly returning the actual granted scopes to the client.
- Lacking negative tests against privilege escalation.

## 15. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope parameter, authorization grants, and access token issuance rules.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth, refresh tokens, and access rights.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and permission-related claims.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): indicating intended resource/audience for access tokens.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): expressing fine-grained permission requests via authorization details.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject, actor, and delegation constraints during token exchange.

**Remember:** A token should carry only the smallest permission set sufficient for its purpose, obtained by intersecting the request, subject permissions, client, grant/consent, resource, and tenant. Requests do not dictate authorization; a validly signed JWT cannot legitimize over-privileged issuance.