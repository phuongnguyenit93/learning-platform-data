# Verifying Revoked Permissions at the Resource Server

## Context and Objectives

This lesson belongs to module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, in the **Token Revocation** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and explore authorization code, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defenses against attacks on web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

When the Authorization Server revokes a token or grant, the resource server (RS) must know that the access right is no longer valid so it rejects subsequent requests. This matters because access tokens can still exist on clients, in caches, or in logs after permissions are revoked. A self-contained JWT may still carry a valid signature and not yet have reached `exp`, yet that does not prove the grant remains active or that the subject is still permitted to access the resource.

The RS must combine two sets of checks:

- **Token/grant status**: is the token or authorization grant still active according to state managed by the Authorization Server?
- **Current authorization policy**: does the subject still have permission to perform the action on the specific resource within the current tenant and context?

Introspection, denylists, grant state lookups, and event emission mechanisms can help the RS recognize revoked permissions. Implementations must balance revocation latency, availability, Authorization Server call overhead, and business consistency requirements.

After this lesson, learners will be able to:

- Explain why JWT signature verification alone is insufficient to detect all cases where permissions have been revoked.
- Use OAuth Token Introspection to check token status when appropriate.
- Design denylists or token/grant status lookups for self-verifying JWTs.
- Understand how caching, event propagation, and synchronization latency affect when access is blocked.
- Distinguish an inactive token from an active token lacking permissions on a specific resource.
- Design fail-closed behavior, monitoring, and post-revocation verification testing.

## Why Must the Resource Server Re-Verify Permissions?

An access token is issued at a point in time. Afterward, state can change:

- The user withdraws consent or the authorization grant is revoked.
- An administrator locks the account or removes the user from the organization/tenant.
- A service account is disabled or a workload stops operating.
- Client credentials are leaked and revoked.
- Access to a resource is removed, the resource changes state, or ACLs change.
- The Authorization Server detects refresh token reuse or risky behavior and revokes the token family/grant.

The RS cannot assume permissions valid at token issuance remain intact throughout the token's lifetime. A JWT signature proves the token was signed by the holder of the corresponding key and its content was not altered after signing; it does not update automatically when permissions or grants are later revoked.

### Three Independent Questions

| Question | Example Check | Required Outcome |
|---|---|---|
| Is the token cryptographically and temporally valid? | Signature, issuer, audience, `exp`, `nbf` | Token comes from the right source, targets the right API, and is within its time window. |
| Is the token/grant still active? | Introspection, grant state, denylist, or revocation events | Not revoked, disabled, or marked invalid. |
| Is the request authorized? | Scope, role, tenant, ownership, resource state, and policy | Subject is permitted to perform the specific action on the specific resource. |

A request is permitted only when all mandatory checks pass. An active token does not mean the caller has permission to read every record; conversely, business permissions cannot make an expired or revoked token valid.

## The Authorization Server Is the Source of Token/Grant State

The Authorization Server manages authorization grants, refresh tokens, and associated state. Resource servers generally do not retain the full token issuance/revocation history, so they need a reliable way to learn current state.

OAuth Token Revocation per RFC 7009 lets clients request that the Authorization Server revoke tokens at the Revocation Endpoint. However, the client sending a revocation request and the RS rejecting the token are two separate parts:

1. The client sends the token to revoke to the Revocation Endpoint over HTTPS.
2. The Authorization Server authenticates the client when needed and updates token/grant state.
3. The RS must learn the new state via introspection, local denylist/state, or deployed event mechanisms.
4. The RS rejects requests using tokens/grants that are no longer active.

HTTP 200 from the Revocation Endpoint is not proof that every RS has received the update or that all related access tokens were blocked immediately. RFC 7009 is designed to avoid disclosing initial token state; the RS must verify state via its own verification mechanism.

## Approach 1: Token Introspection

OAuth Token Introspection per RFC 7662 defines an endpoint for a protected resource to ask the Authorization Server about a token's status. The RS sends the token to the Introspection Endpoint; the Authorization Server returns metadata about the token, where the `active` claim indicates whether the token is active per the server's interpretation.

Example request:

```http
POST /introspect HTTP/1.1
Host: identity.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-access-token&token_type_hint=access_token
```

The Introspection Endpoint is a protected endpoint. The RS must authenticate per its registered configuration, typically using client authentication. Never allow browser or mobile clients to call introspection directly with RS credentials.

Example response when token is active:

```json
{
  "active": true,
  "scope": "invoice.read invoice.write",
  "client_id": "billing-client",
  "sub": "user-1842",
  "aud": "invoice-api",
  "iss": "https://identity.example",
  "exp": 1893456300,
  "iat": 1893452700
}
```

Example response when token is inactive:

```json
{
  "active": false
}
```

Fields other than `active` depend on token type and Authorization Server policy. The RS should only rely on metadata standardized in its deployment profile. Do not assume every response includes `sub`, `scope`, `aud`, or the exact same set of claims.

### Interpreting `active`

- `active: true`: the Authorization Server indicates the token is active per its state and policy at the time of introspection. The RS must still verify audience, scope, and resource permissions.
- `active: false`: the RS must reject the token for requests requiring it. Never use stale cached payloads to allow access.
- No valid response received: the RS does not know whether the token is active. This is an **unknown** state and must never be treated as `active: true`.

Introspection does not replace full verification/authorization. If the response shows the token is active but `aud` is not for this API or scopes are insufficient, the RS must still reject.

### When to Use Introspection?

Introspection fits when:

- Access tokens are opaque and the RS cannot verify them via signature.
- Near real-time token/grant status checking is needed.
- The Authorization Server is the single source of truth managing token state.
- The system accepts the network cost and availability dependency on the introspection service.

Introspection can also be used with JWT access tokens if supported by the Authorization Server and required by the architecture for centralized state checking. JWTs do not have to be verified offline.

## Approach 2: JWT Validation Combined with a Denylist

An RS can verify JWT access tokens directly using the issuer's public keys. This lowers latency and dependency on the Authorization Server per request, but a valid signature does not tell whether the token was revoked after issuance.

To detect revoked tokens, the RS can perform additional local state lookups:

- Denylist by `jti` if tokens carry that claim.
- Denylist by token fingerprint/hash if specific tokens need to be distinguished.
- Grant/session/principal state synced from the Authorization Server or identity system.
- Principal or grant version/epoch to invalidate a batch of tokens issued before a threshold.

Example logic:

```text
function authorizeRequest(jwt, request):
    claims = verifyJwtSignatureAndStandardClaims(jwt)

    if claims.iss != trustedIssuer:
        deny("untrusted_issuer")

    if not audienceIncludes(claims.aud, thisResourceServer):
        deny("wrong_audience")

    if isExpiredOrNotYetValid(claims.exp, claims.nbf):
        deny("token_time_invalid")

    if revocationStore.contains(tokenKey(claims)):
        deny("token_revoked")

    if grantStore.isRevoked(claims.grant_id):
        deny("grant_revoked")

    if not currentPolicyAllows(claims, request):
        deny("not_authorized_for_resource")

    allow()
```

This is illustrative pseudocode. Claims such as `grant_id`, `jti`, or principal version are not guaranteed in every JWT; use them only when the issuer and RS have defined an explicit contract. Never derive lookup keys from unverified claims.

### Denylist Design

A denylist should store token identifiers or fingerprints rather than raw bearer tokens unless strictly needed. When using `jti`, combine the lookup key with the issuer to avoid collisions across issuers:

```text
revocation_key = hash(issuer || ":" || jti)
```

Each denylist entry must be retained at least until the corresponding token can no longer be accepted. TTL can be set based on `exp` plus allowed clock skew. Do not retain indefinitely unless required by an approved audit or investigation policy.

The RS must ensure the denylist is checked across all protected request paths. If a secondary service skips the store or holds stale cache, revoked tokens can slip through that path.

### Revoking by Grant or Principal

Some events require revoking many tokens at once, such as disabling a user or withdrawing an app's consent. If the system defines a grant/session/principal version identifier, the RS can check that state instead of inserting every individual `jti` into the denylist.

For example:

- Each token carries a `grant_id` issued by the issuer.
- When the grant is revoked, the `grant_id` status transitions to revoked.
- The RS checks grant state before allowing requests.

Or:

- Each principal has an `authz_version`.
- Tokens carry the version present at issuance.
- When a principal's permissions are broadly invalidated, the current version increments.
- The RS rejects tokens carrying a version lower than the current version.

These are implementation patterns, not mandatory OAuth/OIDC claims. Access to mutate state must be controlled, data synchronized, and erroneous version bumps avoided to prevent accidentally invalidating legitimate users.

## Approach 3: Event Propagation and Distributed Revocation State

In systems with multiple resource servers, the Authorization Server or permission administration system can emit events when tokens, grants, principals, or consents change. RSs consume events and update local caches/denylists.

Example flow:

```mermaid
flowchart TD
    A[User/admin revokes grant] --> B[Authorization Server updates state]
    B --> C[Emit revocation event]
    C --> D[Event bus / authenticated channel]
    D --> E[Invoice API updates denylist/grant cache]
    D --> F[Reporting API updates denylist/grant cache]
    D --> G[Files API updates denylist/grant cache]
    E --> H[Subsequent request rejected]
    F --> H
    G --> H
```

Event propagation reduces the need for per-request introspection, but introduces distributed systems challenges: events may be delayed, duplicated, out of order, or lost. The system must provide:

- Authenticated and integrity-protected publishing/receiving channels.
- Event IDs/versions to deduplicate and ignore stale events.
- Retries, acknowledgements, and dead-letter/quarantine handling as appropriate.
- Full state resynchronization capability after a consumer reconnects.
- Metrics measuring latency from revocation until all RSs update.
- Fail-safe rules when the latest state cannot be determined.

Do not assume OAuth automatically provides a revocation event bus for every RS. An event channel is normally part of the deployment architecture or a supported related specification. If using a specific event standard, verify issuer, audience, signature, expiration, and event type before updating state.

## Caching and Revocation Time Bounds

Caching reduces introspection or state-store load, but can allow revoked tokens to continue being accepted for a period.

Example:

1. The RS introspects a token at T0 and receives `active: true`.
2. The RS caches the result for 5 minutes.
3. The user withdraws consent at T1; the Authorization Server revokes the grant.
4. The RS continues using the stale cached result until TTL expires or the cache is invalidated.

In this case, maximum revocation latency can approach TTL plus event/network/clock delays. If business requirements demand blocking permissions within seconds, a 5-minute cache is unsuitable.

### Cache Design

- Set TTL by risk and token lifetime; do not use a single long TTL for all APIs.
- Cache keys must distinguish issuer, token or grant, and state type.
- `active: false` cache entries may be retained until token expiration per policy, since the token is already known to be inactive.
- `active: true` cache entries need shorter TTLs when fast revocation is required.
- Support invalidation upon receiving revocation events.
- During refresh token rotation or grant changes, update caches by version so stale responses never overwrite newer state.
- Never let stale cache entries convert an unknown status into allow.

### Setting Revocation Latency Targets

Systems should clearly define the maximum time from permission revocation until RSs reject requests. For example:

| Risk Level | Potentially Suitable Strategy | Trade-off |
|---|---|---|
| Low, short-lived tokens | Offline JWT validation and short access token lifetimes | Revocation can be delayed until token expiration. |
| Medium | Introspection with short cache TTL or event invalidation | Depends on availability and synchronization latency. |
| High, sensitive data/operations | Per-request or near-per-request introspection or strong state lookup, event invalidation, and commit-time policy checks | Increases latency, cost, and state-service dependency. |

No single TTL number fits every system. Determine RTO/revocation SLA, request load, Authorization Server availability, and the impact if an old token remains accepted for a short window.

## Fail-Closed When Status Cannot Be Determined

If an RS cannot call introspection or its state store fails, the RS does not know whether the token is still active. Distinguish:

- **Inactive**: Authorization Server returns `active: false`; reject the token.
- **Invalid**: token has bad signature, issuer, audience, or expiration; reject the token.
- **Unknown/unavailable**: state cannot be determined due to timeout, network error, or backend failure.

Never convert unknown into active solely to boost availability. For sensitive data, payments, or administrative actions, fail-closed is usually the safe default: reject temporarily or return a service error instead of allowing the request.

Some low-risk APIs may use cached active results still within TTL when introspection temporarily fails. This is a deliberate policy that must explicitly bound maximum stale duration and must never apply to every endpoint. Never extend TTL indefinitely when the Authorization Server disconnects.

HTTP responses should be consistent:

| Scenario | Typically Appropriate Response |
|---|---|
| Expired, bad signature, inactive, or revoked token | `401 Unauthorized` with appropriate challenge/error per API profile. |
| Active token lacking scope or subject lacking permission on resource | `403 Forbidden` or `404` per policy against resource-existence disclosure. |
| Introspection/state backend unavailable under fail-closed policy | `503 Service Unavailable` may be more appropriate than `401`, as the error does not prove the token is invalid. |

Never return sensitive details such as whether a token existed, which grant was revoked, or internal failure reasons to callers unauthorized to know them.

## Issued Tokens and Per-Request Decisions

RSs must avoid two opposite mistakes:

1. **Trusting tokens too long**: the JWT signature is valid so the API permits access until `exp`, even though the grant or permission was revoked.
2. **Treating inactive tokens as the only issue**: an active token with insufficient scopes or object permissions is still allowed.

A verification workflow can include:

1. Confirm the access token is the right type and extract it from the `Authorization` header.
2. Verify the token per profile: signature/introspection, issuer, audience, expiration, and token type.
3. Check revoked/inactive status via introspection, denylist, or grant state if required by architecture.
4. Extract the verified principal and map it to an internal account/service identity.
5. Evaluate scopes/roles and policies by subject, action, resource, tenant, and current context.
6. For sensitive operations, re-check permissions immediately before committing to reduce TOCTOU.
7. Emit audit events without raw tokens.

Token status and policy checks must be enforced consistently across all replicas, API gateways, and resource-handling services. A secondary endpoint or background worker skipping revocation checks can become a bypass path.

## Post-Revocation Verification

After the Authorization Server or an administrator revokes a token/grant, verify that RSs actually reject that token. Do not stop at checking that the Revocation Endpoint returned success.

Verification procedure:

1. Create a test client/user and issue an access token with clear permissions to a test API.
2. Send a pre-revocation request to confirm the token works for the intended scope/resource.
3. Revoke the refresh token or grant via the Revocation Endpoint / admin action per test case.
4. Verify introspection returns `active: false` if tokens are managed via introspection.
5. Resend a request to the RS using the old access token; confirm the RS rejects it within the target window.
6. Check that all replicas/regions/API gateways/workers received the updated state or event.
7. Check caches: stale active token caches are invalidated or expire within SLA.
8. Verify other tokens under the same grant are handled per Authorization Server semantics.
9. Inspect audit logs for revoke events and deny decisions, ensuring no raw tokens appear.

Additional test scenarios:

- Token expires naturally without being revoked.
- Token has a valid signature but wrong audience.
- Inactive token still sitting in a stale active cache.
- Introspection endpoint timeout.
- Duplicate, delayed, or out-of-order revoke events.
- An RS disconnects, reconnects, and must resynchronize state.
- User is disabled or removed from a tenant while the token has not yet expired.
- An active token still lacks permissions on a specific object.

## Combined Example

An invoicing application uses JWT access tokens for `invoice-api`. A user holds the `invoice.read` scope. Later, an administrator revokes the application's grant due to a lost device.

1. The Authorization Server marks the grant/refresh token revoked.
2. The system emits a revoke event to `invoice-api` and related resource servers, while introspection state transitions to inactive if supported.
3. `invoice-api` receives the event, updates grant/denylist state, and invalidates any active cache entry for the token.
4. A new request using the old JWT still carries a valid signature and future `exp`, but the RS sees the grant is revoked and returns `401`.
5. If a request uses another active token attempting to read an invoice belonging to a different tenant, object-level policy rejects with `403` or `404` per design.
6. If the event has not yet arrived and introspection temporarily fails, the API applies its fail-closed policy or uses an active cache only within approved TTL bounds; it never treats unknown as active.
7. Audits log the revoked grant, event propagation latency, and rejected requests.

This example demonstrates that JWT signature, token/grant state, and object-level permissions are distinct layers of verification. They must work together so revoked access is genuinely blocked at the resource server.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Verifying only JWT signatures | Revoked tokens remain accepted until `exp` | Add introspection, denylists, grant state, or events per revocation requirements. |
| Thinking RFC 7009 automatically notifies all RSs | RSs never receive updates and continue accepting tokens | Design separate introspection/state/event channels; verify propagation. |
| Treating `active: true` as access to all resources | Active tokens with wrong audience/scope/object are allowed | Check audience, scope, and authorization policy on every request. |
| Treating introspection timeouts as active | Attackers could exploit backend errors to gain access | Distinguish unknown from active; fail-closed based on risk. |
| Caching active too long | Revocation lags beyond SLA | Use risk-appropriate short TTLs, event invalidation, and measure revocation latency. |
| Keying denylist by `jti` alone without issuer | Collisions across issuers or wrong lookups | Use composite keys of issuer and `jti`; trust claims only after verifying the token. |
| Updating only one replica | Other replicas keep permitting tokens | Monitor event consumers/regions, run reconciliation, and test all request paths. |
| Ignoring duplicate/out-of-order events | Newer state gets overwritten by older events | Use event IDs/versions, idempotency, and monotonic state transitions. |
| Checking only revocation while omitting object policies | Active tokens can access unauthorized data | Always evaluate subject/action/resource/context. |

## Key Principles to Remember

- A valid JWT signature does not prove the token/grant remains active; RSs need a mechanism to receive revocation state if blocking before `exp` is required.
- Introspection per RFC 7662 supplies `active`; `false` must be rejected, while timeouts/errors are unknown—never active.
- `active: true` does not replace checking issuer, audience, scope, and permissions on specific resources.
- Offline JWT validation can be combined with `jti` denylists, fingerprints, grant state, or principal versions when a clear claim contract exists.
- Event propagation updates multiple RSs, but requires authentication, versioning, retries, idempotency, reconciliation, and latency measurement.
- Active caching is a trade-off between availability and revocation latency; TTL must fit the SLA, and events can invalidate caches.
- Fail-closed when state cannot be determined is the safe default for sensitive resources; never turn unknown into allow.
- Verify revocation by re-submitting old tokens to every RS/replica within the target window, rather than relying solely on the Revocation Endpoint response.
