# Limitations of Snapshot Privileges Captured at Issuance Time

## 1. The Problem: The Token Is Still Valid, Yet Permissions Have Changed

A JSON Web Token (JWT) access token often carries claims describing identity, scope, roles, permissions, or organization context at the moment the token was issued. Once the API verifies the signature and token constraints, it can read those claims without querying the issuer on every request.

This property is useful for distributed systems: multiple APIs can verify tokens independently, reducing calls to the identity system and avoiding a central bottleneck on every request. However, it introduces a major limitation:

> **A self-contained JWT only proves statements signed at issuance time. A valid signature does not prove those permissions are still active right now.**

Example:

- 09:00: an employee is granted the **invoice_approver** role and an access token containing the **invoice.approve** permission.
- 09:10: an administrator revokes the approval role because the employee transferred departments.
- 09:12: the employee still sends the old token to the API.
- 09:30: the token finally expires.

If the API only verifies signature, issuer, audience, and expiration and trusts the permission claim, the old token can continue to be used until expiration. The system changed permissions at 09:10, yet the APIs remain unaware of that change.

This is **revocation latency** or the **stale permission acceptance window**. It is an inherent consequence of packaging authorization state into a time-bounded, independently verifiable credential.

This article falls under general Security for JSON Web Tokens (JWT), applying to APIs, distributed services, and multi-tenant applications. The focus is on the lifecycle of privileges after token issuance, risk bounding, and choosing suitable revocation mechanisms, independent of any programming language or framework.

## 2. Why Do Privileges in a JWT Become Stale?

A JWT is a structured message. With a signed JWT, the recipient can verify that the payload has not been altered since the issuer signed it. Signing does not make the data update automatically when external state changes.

Suppose a token contains:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "iat": 1900000000,
  "exp": 1900003600,
  "jti": "access-7d31",
  "tenant_id": "company-a",
  "roles": ["invoice_approver"],
  "permissions": ["invoice.read", "invoice.approve"]
}
~~~

The payload above is a decoded example, not a live usable token. The claims **roles**, **permissions**, and **tenant_id** are application conventions. When the issuer signs the token, they reflect the state the issuer used to decide at issuance time. If roles, membership, tenant, policy, or account status change afterward, the bytes inside the token remain unchanged.

### 2.1. Types of Changes That Can Make Claims Stale

| Change After Issuance | Claim or Decision That May Become Stale | Risk |
| --- | --- | --- |
| User locked or disabled | Account/login status | Token is still accepted even though the account is no longer permitted to operate. |
| User removed from organization | **tenant_id**, tenant roles, or tenant permissions | Continued access to organization data after membership ends. |
| Role revoked or modified | **roles** | User keeps receiving permissions derived from the old role. |
| Direct permission revoked | **permissions** | Sensitive operations continue under stale permissions. |
| Client application authorization revoked | **client_id**, scope, or grant | Client keeps calling APIs with tokens issued before grant revocation. |
| Login session terminated | Session ID or session state | Stolen tokens continue working even after the user logged out. |
| Business policy changed | Conditions derived from roles/permissions | A previously valid privilege may violate new rules. |
| Resource changed owner or state | Object-level access | Token is valid, yet the principal may no longer access the current resource. |

Some changes can be checked outside the JWT. For example, an API can always load the invoice record and check **owner_id** or current state. However, changes to account status, membership, roles, or grants will not appear in old tokens unless the API consults an additional state source.

### 2.2. Newly Granted Privileges Also Lag

The issue is not solely revocation. If a user is newly granted **invoice.export**, an existing token may not yet include that permission. As a result:

- Revoked privileges: old tokens may **allow for too long**.
- Newly granted privileges: old tokens may **not allow soon enough**.

These are two sides of the same phenomenon: a token is a snapshot at issuance time. The API only learns about new privileges when the token is re-issued or when the API queries live authorization state.

## 3. Distinguishing Token Expiration, Session Termination, and Permission Revocation

These three concepts are related but distinct.

| Concept | What Happens? | Does It Immediately Invalidate Old JWT Access Tokens? |
| --- | --- | --- |
| **Token expiration** | The **exp** time arrives; the API stops accepting the token per time policy. | Yes, when the API enforces time checks properly without excessive clock skew. |
| **Logout / session termination** | The system marks the session or authentication state inactive. | No, if the API only verifies JWTs independently without checking session state. |
| **Refresh token revocation** | Prevents further use of the refresh token to obtain new access tokens. | Not necessarily; already-issued access tokens may remain valid until expiration. |
| **Access token revocation** | A specific token or group of tokens is marked unacceptable. | Only when the API can detect revocation status, e.g., via introspection, denylist, or authz version. |
| **Role/permission revocation** | The principal's privileges change in the authorization system. | No, if old privileges are embedded in the JWT and the API does not check live privilege sources. |
| **Signing key revocation** | The API stops trusting a token-signing key or key set. | Can invalidate many tokens, though its blast radius is broad and depends on key distribution. |

**Logging out does not mean revoking all issued access tokens.** An application may delete the token from the user's device, yet a previously copied token can still be used elsewhere. To block copied tokens, the system needs a mechanism the API actually checks.

Similarly, revoking a refresh token primarily stops obtaining new tokens. It does not alter the signature, claims, or **exp** of existing access tokens.

## 4. Quantifying the Stale-Privilege Acceptance Window

Suppose:

- An access token is issued at \(t_i\).
- The token expires at \(t_e\).
- Permissions are revoked at \(t_r\).
- The API verifies JWTs offline and does not check revocation state.

Then the maximum remaining time an old token can still be accepted is approximately:

\[
W = \max(0, t_e - t_r)
\]

This is the **exposure window** after revocation. If a token has a 30-minute lifetime and privileges are revoked right after issuance, the window can be nearly 30 minutes. If revoked right before expiration, the window is smaller.

Example:

Consider a token with a 30-minute TTL issued at 09:00, with permissions revoked at 09:10:

| Time | Event | API Verifying JWT Offline Only |
| --- | --- | --- |
| **09:00** | Token issued | Accepts valid token. |
| **09:10** | Permission revoked at source system | Still accepts old token because claims have not changed. |
| **09:30** | Token expires | Rejects token via **exp** check. |

**Window where stale permissions may still be accepted: 20 minutes** (from 09:10 to 09:30).

Actual time also depends on allowed clock skew, key distribution delay, caching, or deployment policies. Short-lived tokens must not be described as "instant revocation"; they only **bound** the remaining window.

### 4.1. When Caching or State Propagation Is Involved

If an API queries a state source but caches results, the risk window depends on:

- Cache entry lifetime (TTL).
- Delay in publishing and delivering revocation events to APIs.
- Delay in updating the state store.
- Behavior when the cache or check service is unavailable.
- Clock skew and how expiration limits are applied.

For example, a system with a 60-second permission cache whose revocation events normally reach APIs within 5 seconds can still suffer latency close to the full cache TTL depending on invalidation behavior. **Do not mechanically add or take the minimum of numbers** without modeling the exact lookup and cache order.

What is essential is defining a **revocation latency SLO**: for example, sensitive privileges must be blocked within at most 10 seconds after revocation is committed. Then design data paths and failure handling to meet that SLO rather than picking an arbitrary TTL.

## 5. Strategies for Limiting Stale Privileges

No single strategy fits every API. The following approaches can be used individually or combined.

### 5.1. Short-Lived Access Tokens

Set **exp** closer to issuance time, such as 5–10 minutes depending on risk and UX. When permissions change, old tokens expire sooner and the client must acquire a new token.

**Advantages**

- Resource servers can still verify tokens offline.
- No per-access-token state storage required.
- Clearly bounds the exposure window to remaining lifetime.
- Easy to roll out across multiple APIs if TTL policies align.

**Limitations**

- Does not immediately block stolen tokens or newly revoked privileges.
- Increases refresh or re-issuance frequency.
- If the refresh token remains valid and the issuer skips reading current privileges, the client may keep getting new access tokens with old permissions.
- Overly short TTLs can overload the issuer and degrade UX on unstable networks.

**Critical condition:** when issuing a new access token, the issuer must read live privilege state or a cache with bounded staleness. Simply reducing TTL without updating issuance logic fails to stop new tokens from carrying revoked permissions.

### 5.2. Token Introspection

With **introspection**, the resource server asks the authorization server or token management service whether a token is still active. RFC 7662 describes OAuth 2.0 Token Introspection.

Illustrative response:

~~~json
{
  "active": true,
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "scope": "invoice:read",
  "exp": 1900003600
}
~~~

Actual responses depend on the introspection contract and may contain more or fewer fields. The resource server must authenticate the communication channel, verify authorization to call introspection, check token type, and follow the provider's semantics for the **active** field.

When permissions are revoked, the authorization server can return **active: false** or updated claims depending on design. The resource server can reject immediately upon seeing an inactive state.

**Advantages**

- Provides a centralized source of state to detect revoked tokens or grants.
- Can support revocation by token, session, or permission.
- Avoids forcing every API to maintain its own revocation list.

**Limitations**

- Each check adds latency and network load.
- The authorization server becomes an availability dependency.
- Caching introspection responses introduces a new staleness window.
- The introspection endpoint must be protected and callers authorized.

A system may introspect every sensitive request while briefly caching less sensitive requests. Caching policies must align with the revocation SLO.

### 5.3. Denylist by Token Identifier

A JWT can include **jti** (JWT ID), a token identifier. When an access token is revoked, the system records that identifier in a denylist. Resource servers check **jti** before accepting a token.

Storage keys should be scoped by issuer, for example:

~~~text
revoked-token:<issuer-id>:<jti>
~~~

Do not use a global **jti** key alone if multiple issuers could generate colliding values. Also avoid storing raw JWTs as keys or in logs, since tokens are bearer credentials.

**Denylist entry retention:** entries typically only need to remain until after the token's expiration plus allowed clock skew. Once a token cannot be accepted by any API, the record is no longer needed.

**Advantages**

- Revokes a specific token without affecting other tokens of the same user.
- Supports handling compromised tokens or single-device logout.
- Combines well with self-contained JWT verification.

**Limitations**

- Resource servers must query state or replicate the denylist.
- Record count grows with the number of revoked tokens.
- APIs must synchronize revocation data; slow caches or replication increase latency.
- If an attacker uses the token before revocation reaches the API, the request may still succeed.

Example decision:

~~~text
verify JWT signature and standard claims
if (issuer, jti) is in denylist:
    reject token
else:
    continue with authorization policy
~~~

### 5.4. Authorization Version or Session Version

Instead of storing every revoked token, the system can store a **state version** server-side. Tokens carry the version from issuance time; APIs or verification services compare it against the current version.

Illustrative token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "authz_version": 12,
  "session_version": 4,
  "exp": 1900003600
}
~~~

The fields **authz_version** and **session_version** are application-defined custom claims, not standard JWT registered claims.

For example, when a user's roles change:

~~~text
Issued token:   authz_version = 12
Current state:  authz_version = 13
Comparison:     12 != 13 -> token is no longer valid
~~~

**Version scopes can vary:**

- **User authorization version:** invalidates all older tokens for a user when their permissions change.
- **Session version:** terminates one or more sessions according to the session store model.
- **Tenant membership version:** invalidates tokens when a user's membership in an organization changes.
- **Client/grant version:** revokes permissions granted to a client application.
- **Global policy version:** forces re-evaluation of tokens when global policy changes.

**Advantages**

- Avoids storing individual **jti** values when invalidating a group of old tokens.
- Easily models permission changes at user, tenant, or client level.
- Reduces state size compared to per-token denylists.

**Limitations**

- Still requires querying or caching the current version.
- Broad version bumps may force users to acquire new tokens across many devices or sessions.
- Requires defining version scope and exactly which events increment the version.
- Stale version caches still introduce revocation latency.

If you increment **authz_version** on role changes but forget to increment it when removing membership or revoking direct permissions, the mechanism fails to cover the omitted changes. The list of version-bumping events must be part of the business contract.

### 5.5. Checking Live Permissions at Request Time

An API can verify the token to identify the principal, then load current roles, permissions, or membership from an authoritative data source:

~~~text
principal = verifyAndResolvePrincipal(accessToken)
currentMembership = loadMembership(principal, tenant)
currentPermissions = loadPermissions(principal, tenant)

if not currentMembership.active:
    deny
if requiredAction not in currentPermissions:
    deny
continue with resource-specific policy
~~~

**Advantages**

- Permissions reflect current state rather than a token snapshot.
- Revocations take effect quickly, bounded by data-source consistency.
- Supports complex tenant- or business-specific policies easily.

**Limitations**

- Increases latency and load on the data store or authorization service.
- Requires caching design and handling when the permission source is unavailable.
- Requires preventing different APIs from implementing inconsistent permission calculation rules.

You do not necessarily have to remove all authorization claims from the JWT. One design treats token scopes/permissions as an **upper bound**, while live backend privileges decide whether to allow. This prevents tokens from gaining privileges when server state narrows.

### 5.6. Signing Key Revocation

If a signing key is compromised or no longer trusted, the system can remove it from the trusted key set. JWTs signed with that key will fail verification once the key removal propagates to resource servers.

This is a broad-impact measure:

- Affects all tokens signed by that key, including tokens of unrelated users.
- Resource servers may cache JWKS, so key removal does not reach every API instantaneously.
- If the old key is still needed to verify valid tokens during a transition period, compatibility and risk must be balanced.

Key revocation is appropriate for key compromise or trust-anchor changes, **not** as a routine mechanism to revoke one user's privileges.

## 6. Comparing the Strategies

| Strategy | Individual Revocation | Requires External State on API Call? | Revocation Latency | Cost / Notes |
| --- | --- | --- | --- | --- |
| Short token TTL | Not directly | No | Up to remaining lifetime | Increases issuance/refresh rate; not instant. |
| Introspection | Possible | Yes, service call or cache | Per consistency and cache | Depends on introspection service availability. |
| **jti** denylist | Yes | Yes, denylist lookup | Per distribution/lookup delay | Stores state for revoked tokens. |
| Authorization/session version | By version scope | Yes, version comparison | Per version read/update delay | Can revoke groups of tokens. |
| Live permission lookup | By principal, tenant, resource | Yes | Per permission source consistency | Increases load; fits dynamic decisions. |
| Signing key revocation | Not per-user selective | Trust/key set update | Per key distribution/cache | Very wide blast radius. |

Mechanisms can be combined, for example:

- Short-lived JWTs + session-managed refresh tokens.
- JWT + denylist for compromised-token incidents.
- JWT + authorization version for per-user permission changes.
- JWT + live membership check for multi-tenant systems.
- JWT + introspection or direct permission lookup for high-risk operations.

## 7. Refresh Tokens Do Not Replace Access Token Revocation

A common flow:

1. The user authenticates and receives an access token and a refresh token.
2. The access token is sent to resource servers.
3. When the access token expires, the client sends the refresh token to the authorization server to obtain a new access token.
4. The authorization server checks the refresh token, session state, grant, and current permissions before issuing a new token.

**Refresh tokens** have a different lifecycle and purpose from access tokens. They are typically sent only to the authorization server, not to resource APIs to access data.

When privileges are revoked:

- Revoking the refresh token or session prevents new tokens from being issued.
- Existing access tokens may still be accepted until expiration unless resource servers check revocation or live state.
- If the authorization server fails to read live permissions during refresh, it may continue issuing new tokens carrying old permissions.

### 7.1. Refresh Token Rotation and Reuse Detection

With refresh token rotation, each successful refresh issues a new refresh token and invalidates the previous one. If an old refresh token is reused, the system can detect potential token theft and revoke the entire associated token family or session per policy.

Rotation helps govern the refresh token lifecycle, but it does not automatically revoke previously issued JWT access tokens. To shrink the access token risk window, appropriate TTLs or supplemental state checks are needed.

### 7.2. Recomputing Permissions on Token Issuance

On refresh, the authorization server should:

- Verify the refresh token is valid and bound to the right client/grant.
- Verify the user, service account, and session remain active.
- Read live permissions or a cache with bounded staleness.
- Never grant scopes broader than requested and approved.
- Re-apply audience and purpose constraints on the access token.
- Audit refresh and revocation events per policy.

## 8. Consistency in Distributed Systems

Even with denylists, introspection, or authorization versions, "instant revocation" remains an architectural challenge. An API might read stale cache, a deployment region might miss an event, or the authorization service might be temporarily unavailable.

### 8.1. Revocation Event Distribution Model

A common architecture:

~~~mermaid
flowchart LR
    A["Administrator revokes permission"] --> B["Authorization service"]
    B --> C["Update permission state"]
    C --> D["Publish revocation event"]
    D --> E["Cache/API region 1"]
    D --> F["Cache/API region 2"]
    E --> G["Reject old tokens"]
    F --> H["Reject old tokens"]
~~~

An event payload might carry:

~~~json
{
  "event_id": "evt-9081",
  "event_type": "principal.authorization.changed",
  "issuer": "https://identity.example.test",
  "subject": "user-514",
  "tenant_id": "company-a",
  "authorization_version": 13,
  "occurred_at": "2030-03-17T09:10:00Z"
}
~~~

This is an illustrative internal event payload, not a JWT or OAuth standard format. Never include access tokens or secrets inside events.

### 8.2. Requirements for Reliable Revocation Events

- **Source authentication:** only authorized privilege-management sources may publish events.
- **Idempotency:** receiving the same event multiple times does not corrupt state.
- **Ordering:** if a version 13 event arrives after version 14, consumers must not downgrade state to 13.
- **Durability:** events are not lost when consumers pause or networks hiccup.
- **Replay/recovery:** consumers can replay events from a checkpoint or reconcile against a current state snapshot.
- **Bounded cache:** caches have defined TTLs and invalidation mechanisms.
- **Observability:** track when revocation was committed, when each region applied it, and maximum lag.

Events should typically include a **monotonically increasing version** or sequence number so consumers can distinguish newer from older state. Do not rely solely on timestamps because clocks can skew across systems.

### 8.3. Setting Measurable Revocation Targets

For example, a system might set:

~~~text
SLO: 99.9% of sensitive API calls block revoked privileges in <= 10 seconds.

Milestones to measure:
T0: revocation operation committed
T1: event durably published
T2: API/region receives event
T3: stale permission cache invalidated
T4: subsequent request rejected

Revocation latency = T4 - T0
~~~

If a region misses events, the system needs a reconciliation mechanism or synchronous check path. Otherwise, the SLO only holds in healthy regions and masks failure modes.

## 9. Caching and Policies When the State Source Is Unavailable

Caching reduces latency and load, yet caching an **ALLOW** decision also means the system might keep allowing access based on stale data.

### 9.1. What Can Be Cached?

Candidates for caching:

- Token introspection state keyed by token identifier.
- Authorization version per principal or tenant.
- Current membership and permission sets.
- Policy evaluation results for a specific resource.

Every cache type needs a sufficiently narrow key. A result permitting **user-514 to read invoice-100** must never be reused for **invoice-200** or action **invoice.approve**. Caches must key on the exact issuer, principal, tenant, action, resource, and relevant version/policy.

### 9.2. Fail-Open and Fail-Closed

When the authorization check service is unreachable:

- **Fail-closed:** deny or halt the checked operation because there is insufficient evidence to allow.
- **Fail-open:** continue allowing based on the token or stale cache to preserve availability.

Neither option is free. Fail-closed can disrupt service; fail-open increases the risk of accepting revoked permissions. Operations must be classified:

| Operation Category | Typical Appropriate Approach |
| --- | --- |
| Money transfer, refund, admin account changes | Fail-closed when current permissions cannot be verified. |
| Reading sensitive internal data | Usually fail-closed or very short cache with clear SLO. |
| Reading low-sensitivity or public-eligible content | May tolerate longer caching if data policy permits. |
| Writes that alter permissions or policies | Require trusted permission verification at execution time. |

If the system allows using stale cache briefly during state-source outages, that duration must be counted in the **maximum revocation window**. Do not call that instant revocation.

## 10. Permissions Changing Between Check Time and Execution Time

Even when an API queries live permissions, a gap can still exist:

1. 09:10:00.000: API checks that the user still holds approval permission.
2. 09:10:00.050: administrator revokes the permission.
3. 09:10:00.100: API writes the invoice status as approved.

This is the **time-of-check to time-of-use (TOCTOU)** problem. For critical operations, consider evaluating authorization and mutating data within a consistent boundary:

- Evaluate permissions inside a transaction or appropriate synchronization mechanism.
- Use conditional writes checking permission version/status or resource version/state.
- Apply locking or concurrency control where necessary.
- For financial actions, consider requiring confirmation or step-up authentication close to execution.
- Audit the principal, action, resource, and applied decision.

Not every operation requires long-held transaction locks. The goal is ensuring a consistency level proportional to the action's consequences without creating unnecessary bottlenecks.

## 11. Choosing Mechanisms by Risk Level

A practical design approach is defining the **maximum acceptable stale-privilege window** before choosing mechanisms.

| Example Risk Tier | Suggested Revocation Target | Approaches to Consider |
| --- | --- | --- |
| Low-sensitivity read-only content | A few minutes acceptable depending on data | Short/medium JWT TTL, basic resource checks. |
| Per-tenant enterprise data | Short and bounded window | JWT + live membership/version, short cache, tenant checks. |
| Personal data or sensitive reports | Very short, able to block specific sessions | Introspection or version/denylist with short caching. |
| Transaction approvals, transfers, admin changes | Near execution time | Live permission checks, fail-closed, TOCTOU controls, and audit. |
| Signing key compromise | Emergency key-wide response | Untrust key, distribute new config, and evaluate all affected tokens. |

These are classification guidelines, not fixed compliance thresholds. Actual limits must derive from impact analysis, business requirements, deployment architecture, and operational capability.

### 11.1. A Simple Decision Matrix

First ask:

1. If stale permissions work for 5 extra minutes, what is the consequence?
2. Do we need to revoke **one token**, **one session**, **all tokens of a user**, or **all tokens of a client/issuer**?
3. Can the API depend on an online verification service?
4. When the check service fails, can operations pause or must they continue?
5. Are the revocation targets measurable and testable?

Example choices:

- Need to revoke a lost device: manage sessions or denylist token/session.
- Need to revoke all of a user's rights in a tenant: bump per-tenant authorization version or query live membership.
- Need to revoke an application's grant: check client/grant state or use introspection.
- Need to immediately block transfers when a role is removed: check live permissions and transaction state at write time.
- Need to respond to a compromised signing key: revoke the key and accept the impact on all dependent tokens.

## 12. Pseudocode Example for Multi-Layer Checks

The example below illustrates an invoice API using JWT access tokens. Claims in the token serve as issuance-time bounds; session, membership, and live permissions come from trusted sources.

~~~text
function authorizeSensitiveInvoiceAction(request, action):
    token = extractBearerToken(request)
    verified = validateAccessToken(
        token,
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/billing",
        allowedAlgorithms = ["RS256"]
    )
    if verified.failed:
        return UNAUTHENTICATED

    claims = verified.claims
    if claims.jti is missing or claims.sub is missing:
        return DENY

    if denylist.contains(claims.iss, claims.jti):
        return UNAUTHENTICATED

    principal = resolvePrincipal(claims.iss, claims.sub)
    if principal is null:
        return DENY

    current = authorizationState.load(
        principal = principal,
        tenant = claims.tenant_id
    )
    if current.unavailable:
        return DENY_OR_TEMPORARILY_UNAVAILABLE

    if not current.active:
        return DENY
    if claims.authz_version != current.authz_version:
        return UNAUTHENTICATED_OR_REQUIRE_NEW_TOKEN

    requiredScope = scopeFor(action)
    requiredPermission = permissionFor(action)
    if requiredScope not in parseExactScopes(claims.scope):
        return DENY
    if requiredPermission not in claims.permissions:
        return DENY
    if requiredPermission not in current.permissions:
        return DENY

    resource = loadResourceInTenant(claims.tenant_id, request.resourceId)
    if resource is null:
        return NOT_FOUND
    if not resourcePolicyAllows(principal, action, resource, current):
        return DENY

    return ALLOW
~~~

This is pseudocode, not a complete library or implementation algorithm. The API must define which error a version mismatch maps to, maximum allowable state cache staleness, and how writes are protected against TOCTOU. If a particular API does not need a denylist or version check, omit that layer per contract; never add checks without clear data ownership and update policies.

## 13. Observability, Auditing, and Revocation Operations

A revocation mechanism is only trustworthy when operations teams can verify it works. Track:

- Count of tokens rejected due to expiration, denylist, version mismatch, or introspection returning inactive.
- Latency from revocation commit until the last API applies it.
- Number of APIs/regions that missed events or are running on stale caches.
- Error rates and latency of introspection / authorization-state services.
- Rate of requests rejected when state sources are unavailable.
- Rejected refresh token attempts and refresh token reuse signals.
- Changes to roles, permissions, memberships, grants, and signing keys.

Logs and audits should record **necessary identifiers** such as issuer, subject, tenant, client, policy-redacted jti, action, resource, decision, reason, and timestamp. Avoid logging raw access tokens, refresh tokens, secrets, or payloads containing sensitive data.

When a user reports "permissions were revoked yet access still works," investigations should determine:

1. When was the token issued, what is its **exp**, and what are its audience and issuer?
2. Does the API only verify the JWT or also query live state?
3. In which source was the permission change committed, and did it bump version / publish an event?
4. What caches is the API using, with what cache keys and TTLs?
5. Have all deployment regions received the revocation event?
6. When was the last request allowed and based on which facts?

You cannot diagnose solely from "the token is not expired yet"; inspect the actual decision path.

## 14. Common Mistakes

| Mistake | Why It Is Dangerous | Mitigation |
| --- | --- | --- |
| Assuming a valid signature means current permissions are still valid | Signatures only protect signed contents at issuance. | Separate token verification from live permission checks. |
| Assuming logout invalidates all JWTs | Copied tokens can still be used offline. | Manage sessions, denylists, introspection, or versions per requirements. |
| Revoking refresh tokens while ignoring existing access tokens | Access tokens remain usable until **exp**. | Bound TTL or check access token status. |
| Shortening TTL while the issuer keeps issuing stale permissions | New tokens keep carrying revoked state. | Recompute live permissions on every issuance/refresh. |
| Using a denylist that APIs skip checking or cache too long | Revocation never reaches enforcement points. | Verify propagation paths and enforce cache/invalidation SLOs. |
| Bumping version while missing one type of permission change | Some stale tokens keep passing checks. | Enumerate every event that must increment the version. |
| Treating event published as applied everywhere | Consumers may fail or regions may partition. | Measure per-consumer/region acknowledgments and provide recovery. |
| Unbounded fail-open when the permission source errors | Old tokens keep granting inappropriate privileges. | Classify operations and bound stale cache usage. |
| Revoking a signing key to handle a single user | Disrupts all tokens tied to that key. | Match the mechanism to the required revocation scope. |
| Checking permissions then writing later without concurrency guards | Permissions can be revoked between the two steps (TOCTOU). | Synchronize decisions and sensitive writes. |
| Caching ALLOW keyed only by user | Privileges from one tenant/resource leak elsewhere. | Key caches on issuer, principal, tenant, action, resource, and required versions. |

## 15. Essential Test Scenarios

Tests must verify revocation timing and scope, not merely token expiration.

~~~text
1. Valid token, active live permissions
   -> ALLOW if resource and action match.

2. Permissions revoked, API verifies JWT offline only
   -> old token may still be accepted until exp.
   -> measure expected exposure window.

3. Permissions revoked, API uses authorization version
   -> old-version token rejected once API receives new version.

4. Single jti denylisted
   -> exact token rejected; other tokens unaffected unless policy requires otherwise.

5. Refresh token revoked, old access token unexpired
   -> refresh rejected; old access token blocked only if a separate mechanism exists.

6. Duplicate or out-of-order revocation events
   -> state does not regress; handling is idempotent.

7. One region misses events
   -> detected via monitoring; recovery/reconciliation restores correct state.

8. Authorization check service unavailable
   -> fail-open/fail-closed behavior matches published risk tier.

9. Permissions revoked between check and write
   -> behavior follows consistency/TOCTOU policy.

10. Tokens with different issuers, audiences, or jtis
    -> no cross-issuer or cross-token revocation confusion.
~~~

Integration tests should invoke actual APIs performing real operations. Unit-testing a version-comparison helper alone does not prove every resource server receives and enforces that version.

## 16. Revocation Policy Design Checklist

Before issuing a type of access token, answer:

1. **Which privileges are snapshotted into the token?** What do scope, roles, permissions, tenant, client, and session mean?
2. **Which changes make claims stale?** Account lock, membership removal, role change, grant revocation, session end, resource owner change?
3. **What is the maximum exposure window?** Measured from revocation commit until requests are blocked.
4. **What is the revocation scope?** One token, one session, one user, one tenant membership, one client/grant, or one key?
5. **Where does live state reside?** Who owns the data and guarantees consistency?
6. **Which mechanism is chosen?** TTL, introspection, denylist, version, direct permission lookup, or a combination?
7. **How do caches and events work?** TTL, invalidation, ordering, replay, recovery, and SLO?
8. **What happens when the check source fails?** Which actions fail-closed, and which may use bounded stale cache?
9. **Does refresh recompute permissions?** How long do old access tokens stay accepted?
10. **Is TOCTOU prevented?** Are permission checks consistent with sensitive execution time?
11. **Is it measurable?** Do audits and metrics confirm all APIs block stale permissions?
12. **Is it rehearsed?** Test compromised token revocation, locked accounts, removed tenant rights, key compromise, and disconnected regions.

## 17. Key Takeaways

- Authorization claims in a JWT are a **snapshot at issuance time**; a valid signature does not keep them synchronized with live state.
- Offline-verified tokens can usually still be accepted until **exp** unless the API checks revocation status.
- Revoking roles, logging out, or revoking refresh tokens **does not automatically** invalidate previously issued access tokens.
- Short TTLs bound the exposure window; introspection, denylists, versions, and live permission checks offer supplemental state awareness.
- Caching and event distribution introduce lag; define and measure a **revocation SLO** across all APIs and deployment regions.
- Permissions for sensitive operations must be checked close to execution time with TOCTOU controls.
- Choose mechanisms according to revocation scope, risk level, availability requirements, and acceptable latency; no single technique fits every situation.

**Technical references:** RFC 7519 (JSON Web Token, registered claims such as **exp**, **iat**, **jti**); RFC 8725 (JWT Best Current Practices); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 9700 (Best Current Practice for OAuth 2.0 Security). RFCs specify token mechanisms and protocols; permission revocation policies, SLOs, and distributed consistency must still be designed per system.
