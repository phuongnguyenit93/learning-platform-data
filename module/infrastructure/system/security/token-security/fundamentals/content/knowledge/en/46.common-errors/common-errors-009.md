# Excessively Long Token Lifetime

An access token is proof allowing a client to call a resource server. If a token remains valid for too long, a user may log out, have their account locked, or lose permissions while a leaked token can still continue to be used. With a Bearer token, any party who obtains the token can replay it for as long as the token remains valid, unless sender constraints or timely revocation checks are enforced.

**Excessively long token lifetime** is a credential lifecycle design flaw: the token's validity period exceeds the level of risk and exposure window the system can tolerate. This flaw does not live solely in the `exp` claim; it also involves refresh tokens, sessions, caches, introspection, revocation, clock skew, and when user permissions change.

This lesson belongs to the **Common Errors** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects to trust models and token lifecycles: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; understanding issuance, validating claims, scopes, audiences, storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

After this lesson, you will be able to:

- Explain why long-lived access tokens increase the abuse window when stolen.
- Distinguish lifetimes of access tokens, refresh tokens, ID tokens, and login sessions.
- Set lifetimes based on sensitivity, client type, audience, sender constraints, and revocation capabilities.
- Understand revocation limitations of offline JWTs, opaque tokens, and introspection caches.
- Design refresh token rotation, idle timeouts, absolute lifetimes, and re-authentication requirements.
- Test `exp`, `nbf`, `iat`, clock skew, caching, logout, and revocation.

## 1. What Is Token Lifetime?

Token lifetime is the duration a token is permitted to be used under issuance and verification policies. For JWTs, expiration is typically represented by the `exp` (expiration time) claim, alongside time claims such as `iat` and `nbf`. For opaque tokens, lifetimes can be managed at the Authorization Server (AS) and returned via introspection, e.g., the `exp` field if provided by the AS.

Several concepts must be kept distinct:

| Concept | Meaning |
|---|---|
| **Access token lifetime** | Duration a resource server may accept an access token |
| **Refresh token lifetime** | Duration a refresh token may still be used to obtain new access tokens |
| **ID token lifetime** | Duration an ID token remains valid under OIDC client validation |
| **Session lifetime** | Duration of a login session at the IdP/BFF/client |
| **Idle timeout** | Session/token expires if there is no activity within a specified period |
| **Absolute lifetime** | Maximum total duration cap, even if the session is continuously active |
| **Revocation latency** | Delay from revocation until all resource servers stop accepting the token |
| **Clock skew/leeway** | Clock drift tolerance allowed by validators when checking time claims |

An expired access token does not mean the login session has ended. The client can use a refresh token to request a new access token if the session and refresh grant remain valid. Conversely, an active session does not mean old access tokens should be accepted indefinitely.

## 2. Why Is an Excessively Long Lifetime Dangerous?

### 2.1. Increases the Replay Window When Stolen

A Bearer token is a possession-based credential: whoever holds the token can use it according to its granted permissions. If a token leaks in browser storage, logs, proxies, crash dumps, lost devices, or malware-infected machines, an attacker can replay the token to resource servers.

For example, suppose a token has an 8-hour lifetime. An attacker steals the token after 1 minute, and without checked revocation mechanisms, the remaining window can be nearly 7 hours and 59 minutes. The longer the token lives, the larger the unauthorized usage window.

### 2.2. Stale Permissions Persist After State Changes

While a token remains valid:

- An employee may have been disabled or left the company.
- A user may have been removed from a tenant or lost a role.
- Consent or delegation may have been revoked.
- A client/service account may have been disabled.
- A signing key or source credential may have been compromised.

JWTs usually hold a snapshot of claims at issuance time. A resource server verifying signatures offline does not automatically know that membership or policy just changed. With long lifetimes and no supplementary state checks, stale permissions can continue to be accepted.

### 2.3. Increases Incident Blast Radius

If a token carries broad scopes, multiple audiences, or sensitive permissions, a long lifetime amplifies both the duration and scope an attacker can exploit. For example, a token carrying `payments:charge` and `payments:refund` valid for 12 hours creates far higher risk than a token carrying only `orders:read` scoped specifically to `orders-api`.

### 2.4. Slows Revocation Response

An organization might disable a user immediately while resource servers keep accepting old JWTs until `exp`. If APIs do not check a denylist, introspection, or session state, the moment an account is disabled does not mean all tokens are invalidated.

### 2.5. Increases Operational Burden

Long-lived tokens often bring long caches, difficult state synchronization, stale claims, painful permission rotation, and logout exceptions. Systems may end up having to deploy denylists, introspection, event invalidation, or online permission checks to compensate.

## 3. There Is No Single Fixed Lifetime for Every Token

OAuth 2.0 does not mandate a single lifetime number applicable to all access tokens. Lifetimes must be based on threat models, data sensitivity, token storage, client type, audience, revocation capability, and tolerance for disruption when the AS is unavailable.

A starting reference table for design:

| Token Type / Context | Design Direction | Rationale |
|---|---|---|
| Access token for browser/BFF | Short-lived, renewed via a protected session | Reduces replay window on token leak |
| Access token for mobile/native app | Short-lived; refresh token protected in secure storage | Devices can be lost or compromised |
| Access token for sensitive APIs | Even shorter, narrow scope/audience, consider sender constraints and state checks | Shrinks abuse window for high-impact permissions |
| Service-to-service access token | Short-lived, dedicated workload credentials, specific audience | Limits impact when secrets/workloads are exposed |
| Refresh token | Idle timeout, absolute lifetime, rotation, and reuse detection when supported | Prevents sessions from lasting indefinitely |
| ID token | Per OIDC client configuration; used only for client authentication purposes | Never used in place of access tokens to call APIs |

Durations like 5 minutes, 10 minutes, or 15 minutes are sometimes used as design starting points, but **they are not mandatory OAuth/OIDC values**. Validate choices against risk, user experience, refresh frequency, AS load, and actual revocation goals of the system.

## 4. Assessing Lifetime by Risk

Use the following factors to select lifetimes:

| Factor | Risk Increases When | Control Direction |
|---|---|---|
| Sensitivity | Token carries payment, personal data, or admin permissions | Short lifetime, narrow scope, step-up/re-auth for critical actions |
| Client type | Browser public clients, unmanaged devices, malware-prone environments | Reduce lifetime, protect refresh/sessions, use sender constraints where suitable |
| Token storage | Token sits where JavaScript or other processes can read it | Shorten lifetime, reduce exposure, use BFF/secure storage |
| Audience | One token is accepted by multiple APIs | Separate tokens per resource server |
| Scope | Broad write/delete/admin permissions | Narrow scopes, short lifetime, resource-level authorization |
| Revocation | Offline-verified JWTs with no denylist/introspection | Short lifetime or supplementary state mechanisms |
| Cache | Long introspection/JWKS/decision caches | Cap TTL to token expiry and revocation SLA |
| Sender constraint | Bearer token can be used from another device | Consider mTLS/DPoP while still keeping reasonable lifetimes |
| Permission volatility | Membership/roles/consent change frequently | Re-check entitlements, event invalidation, or short tokens |
| Availability | AS struggles with frequent refreshes/introspections | Tune TTL carefully with AS redundancy; do not extend arbitrarily |

A practical mental model is to define the **maximum acceptable exposure window** when a token leaks, then factor in revocation latency and caching:

```text
effective_exposure_window
  ≈ min(token_time_remaining, revocation_detection_and_propagation)
    if revocation is reliably checked

effective_exposure_window
  ≈ token_time_remaining + relevant_cache_staleness
    if the resource server still accepts stale cached state
```

This is a conceptual model, not a standardized formula. Actual exposure also depends on when the attacker captured the token, subsequent checks, cache topology, and invalidation capabilities at each resource server.

## 5. Access Tokens and Refresh Tokens Have Different Lifecycles

### 5.1. Access Tokens

Access tokens are sent to resource servers to access APIs. They should:

- Have a lifetime aligned with risk and revocation targets.
- Have an audience matching the receiving API.
- Contain only necessary scopes.
- Have an explicit `exp` verified by validators on every request.
- Never be extended by modifying claims or re-signing on the client.
- Be protected during storage, transmission, and logging.

When an access token expires, the resource server rejects it. The client can obtain a new token via a refresh grant or another permitted flow. Do not implement sliding access tokens by extending the `exp` of the old token itself.

### 5.2. Refresh Tokens

Refresh tokens are used with the Authorization Server to obtain new access tokens. They usually outlive access tokens, yet remain high-value credentials that must be tightly managed:

- Have an idle timeout so long-inactive tokens expire.
- Have an absolute lifetime so sessions cannot continue indefinitely.
- Rotation: each refresh issues a new token and invalidates the old one if supported by the AS.
- Reuse detection: detects reuse of an old refresh token and can revoke the token family/session.
- Bound to client, grant, subject, and granted permissions.
- Revoked on logout, compromise, account state changes, or security events per policy.
- Stored in secure storage or server-side session stores appropriate to the client type.

Do not confuse access token expiration with refresh token expiration. As long as a refresh token remains valid, the client can keep obtaining new access tokens; thus, refresh token controls govern the effective session duration.

### 5.3. Idle Timeout and Absolute Lifetime

Example of a refresh token policy:

```text
idle_timeout = 7 days
absolute_lifetime = 30 days

last_used_at = 2026-11-20T10:00:00Z
issued_at    = 2026-11-01T10:00:00Z
```

Values are illustrative only. If a user is steadily active, the idle timeout may slide per policy; however, the absolute lifetime still caps the session after the maximum total duration. Once the absolute lifetime expires, require re-authentication instead of chaining refresh tokens endlessly.

Never apply sliding extensions without an absolute ceiling, or a refresh token could sustain a session for months or years even if originally designed to be short-lived.

## 6. Validating `exp`, `iat`, `nbf`, and Clock Skew

### 6.1. `exp` — Expiration Time

JWT `exp` is a NumericDate representing the time after which the token must not be accepted. The resource server must check the current time against its own clock and apply a small, configurable leeway.

Payload example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1795507200,
  "nbf": 1795507200,
  "exp": 1795507500
}
```

The timestamps above are illustrative data only. `exp - iat` indicates the lifetime declared by the token; validators should also enforce a maximum cap if system policy dictates access tokens may not exceed a threshold.

### 6.2. `iat` — Issued At

`iat` indicates when the token was issued. If `iat` is too far in the future or the token age exceeds policy, the validator can reject it. However, `iat` alone is insufficient to prove validity; `exp`, issuer, audience, signature, and other conditions must still be verified.

### 6.3. `nbf` — Not Before

If `nbf` is in the future, the token is not yet valid for use. Tests should cover timestamps before, exactly at, and after the `nbf` boundary, accounting for leeway.

### 6.4. Clock Skew

Clocks on the AS and resource servers can drift apart. Too small a leeway can cause intermittent failures during clock drift; too large a leeway extends token validity past `exp` or accepts tokens before `nbf`.

Practices:

- Synchronize time using NTP or a reliable time sync service.
- Use a small, consistent leeway across gateways and backends.
- Measure and alert on clock drift.
- Do not increase leeway merely to mask a time synchronization bug.
- Test boundaries of `exp`, `nbf`, and tokens with anomalous `iat`.

## 7. Offline JWTs and Opaque Tokens: Different Revocation Lifetimes

### 7.1. JWT

Signed JWTs are commonly verified offline by resource servers using public keys fetched from JWKS. This reduces network dependency on the AS, with consequences:

- When a user is disabled, already-issued JWTs may still be accepted until `exp`.
- When roles/tenants change, claims inside the token remain an old snapshot.
- When a key is compromised, a plan is required to rotate/revoke the key and handle tokens signed with the old key.
- Without a denylist or state checks, lifetime is a crucial natural boundary on the token.

Therefore, offline JWTs typically require short lifetimes commensurate with tolerance for stale authorization. Do not assume updating JWKS or disabling a user automatically invalidates all JWTs held by clients.

### 7.2. Opaque Tokens

Opaque tokens are usually introspected by the resource server at the AS. The AS can return `active=false` when a token is revoked or invalidated. However, if the resource server caches `active=true` results, the token may still be accepted until the cache expires.

Example:

```text
AS introspection: active=true
Resource server cache TTL: 120 seconds
Token revoked at AS: 10:00:00
Cached active result may remain usable until cache expires
```

This is why cache staleness must be factored into the revocation SLA. Cache TTL must never exceed the token's remaining `exp` and must align with acceptable revocation lag. For sensitive APIs, shorter caches or online state checks may be necessary.

### 7.3. Comparison

| Criterion | Offline JWT | Opaque + Introspection |
|---|---|---|
| Per-request check | Signature and claims at the resource server | AS/introspection or cache |
| Immediate revocation | Difficult without state checks | Can reflect faster, depending on cache and AS |
| AS dependency during API calls | Usually low once JWKS is fetched | Usually higher if uncached |
| Long lifetime | Expands stale/replay window | Still dangerous if cache/state is not updated |
| What to measure | `exp`, key rotation, denylist/state checks | `exp`, introspection latency, cache freshness |

Opaque tokens do not automatically make long lifetimes safe. Nor do JWTs have to carry long lifetimes to reduce AS load; combine JWKS caching, refresh flows, and appropriate token lifetimes.

## 8. Token Revocation and Compromise Response

### 8.1. Revocation Mechanisms

- **OAuth token revocation endpoint (RFC 7009):** clients send tokens to the AS to request revocation per granted permissions.
- **Introspection (RFC 7662):** resource servers query the AS on whether a token is still active.
- **Denylist/revocation list:** resource servers check revoked `jti` values or token references.
- **Session/client disable:** invalidating associated sessions, clients, or grants.
- **Key rotation:** replacing signing keys on key incidents; tokens signed with old keys must be handled per policy.
- **Event-driven invalidation:** broadcasting revocation events to gateway/service caches to reduce lag.

Each mechanism has its own cost and limitations. Calling the revoke endpoint alone does not guarantee offline JWTs are immediately rejected by every API unless resource servers check state.

### 8.2. Procedure When a Token Leaks

1. Identify token type, issuer, subject/client, audience, scope, and expiration time from redacted logs/audits; never ask users to paste raw tokens into chat or tickets.
2. Revoke the token/refresh token/session or disable associated clients/credentials per AS capabilities.
3. If a refresh token leaked, revoke the token family or associated grant/session and handle reuse detection.
4. Check denylist/introspection/cache propagation; verify every resource server has stopped accepting the token.
5. If a private signing key leaked, execute the key compromise procedure: rotate keys, update JWKS, retire trust in the old key per plan, and assess signed tokens.
6. Audit logs to identify unauthorized requests, accessed resources, and side effects that occurred.
7. Issue new credentials after resolving the root cause of leakage; require re-authentication if necessary.
8. Record detection time, revocation time, and the last timestamp the token was accepted to measure revocation latency.

Do not rely solely on `exp` to resolve an incident if a token holds sensitive permissions and has leaked. Verify the actual revocation path.

## 9. Renewal, Re-Authentication, and Step-Up

Refreshing an access token and re-authenticating a user are two different things:

- **Refresh:** AS issues a new access token based on a still-valid refresh token/grant.
- **Re-authentication:** the user proves their identity again, e.g., logging in again or verifying an appropriate factor.
- **Step-up authentication:** requiring a stronger authentication level before a sensitive action.

Do not simply refresh a token to continue a session when the user needs to be verified again. For example, high-value fund transfers, MFA changes, changing payout accounts, or admin actions may require step-up/re-auth per policy.

A fresh access token may carry `auth_time`, `acr`, or `amr` if supported by OIDC/profiles and the AS; resource servers/clients must validate the exact semantics of those claims. Do not assume that a newly refreshed token means the user just re-entered their password.

### Flow Example

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/BFF
    participant A as Authorization Server
    participant R as Resource Server
    C->>R: Request + access token T1
    R-->>C: 401 token expired
    C->>A: Refresh grant + refresh token RT1
    A->>A: Check idle/absolute lifetime and rotation
    A-->>C: Access token T2 + refresh token RT2
    C->>R: Retry request + T2
    R-->>C: Response per current permissions
```

If `RT1` is expired, revoked, or reuse is detected, the AS rejects the refresh and the client must restart authorization/re-authentication per flow. Never loop retries infinitely with an old refresh token.

## 10. Example Lifetime Policy

Conceptual configuration example:

```yaml
tokenPolicy:
  accessToken:
    defaultLifetimeSeconds: 600
    highRiskLifetimeSeconds: 180
    maximumLifetimeSeconds: 900
    clockSkewSeconds: 30

  refreshToken:
    idleTimeoutSeconds: 604800
    absoluteLifetimeSeconds: 2592000
    rotationEnabled: true
    reuseDetectionEnabled: true

  sensitiveActions:
    payments.refund:
      requireRecentAuthentication: true
      maximumAuthenticationAgeSeconds: 300
```

This is an illustrative example for policy discussion, not standard defaults or values recommended for verbatim adoption. Adjust to your threat model, client type, business requirements, AS capacity, refresh frequency, availability, and revocation targets.

Important controls:

- `maximumLifetimeSeconds` must be enforced at the AS and tested, not merely documented.
- Clock skew must be accounted for in validators and kept smaller than acceptable bounds.
- Refresh tokens must enforce both idle timeout and absolute lifetime.
- Rotation/reuse detection must work correctly when concurrent refresh requests occur.
- `requireRecentAuthentication` must rely on appropriate authentication evidence, not merely when the access token was refreshed.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| 8–24 hour access tokens without justification | Stolen tokens have a long replay window | Shorten lifetime per risk and audience |
| One lifetime for all APIs | Sensitive APIs receive tokens as long-lived as simple read APIs | Policy per resource/action |
| Assuming signed JWTs cannot be stolen | Bearer JWTs can still be replayed | Protect storage, logs, TLS; consider sender constraints |
| Missing `exp` or ignoring `exp` | Tokens may lack clear validity boundaries | Require expiry per profile and enforce validation |
| Client extends `exp` itself | Loss of issuer and lifecycle control | Only the AS issues new tokens |
| Refresh tokens without absolute lifetime | Sessions extend indefinitely | Set absolute expiry and require re-auth |
| Refresh tokens without rotation/reuse detection | Stolen old tokens can be replayed undetected | Rotation and token family revocation per AS capabilities |
| Logout only deletes client-side tokens | Copied tokens remain usable | Revoke sessions/grants and check propagation |
| Expecting instant revocation with offline JWTs | APIs keep accepting old tokens until expiry | Short TTL or state checks/denylists |
| Caching introspection too long | Revoked tokens stay active in cache | Reduce TTL and define a revocation SLA |
| Excessive clock skew leeway | Expired tokens keep being accepted far longer | Sync clocks, use small leeway |
| Not capping `iat`/lifetime age | Misconfigured AS can issue overly long-lived tokens | Enforce maximum token age/lifetime |
| Using refresh tokens as Bearer access tokens | Credentials exposed to business APIs | Send refresh tokens only to the AS |
| Refreshing when step-up is required | Sensitive actions lack fresh user authentication | Enforce re-auth/step-up per policy |
| Authorization caches without expiry | Stale permissions remain usable after token expiry | TTL must not exceed token expiry/revocation SLA |
| Infinite refresh retries | Increases AS load, client loops, and cascading failures | Bounded retries, backoff, handle `invalid_grant` |

## 12. Lifetime and Revocation Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| L01 | Valid access token, valid claims and audience | Accept if authorization passes |
| L02 | `now` is after `exp` | Reject |
| L03 | `now` is right on `exp` boundary per validator/profile | Result consistent with expiry and leeway rules |
| L04 | `nbf` is in the future | Reject before valid-from time |
| L05 | `iat` is too far in the future | Reject per policy |
| L06 | `exp - iat` exceeds maximum lifetime | AS refuses to issue or resource server rejects |
| L07 | `exp` missing/wrong type | Reject per token profile |
| L08 | Resource server clock drift within leeway | Operates consistently |
| L09 | Clock drift exceeds limit | Reject and emit operational signal |
| L10 | JWT revoked without state check | Verify limitation: may remain accepted until `exp` |
| L11 | JWT revoked and denylist updated | Reject within SLA |
| L12 | Opaque token introspection returns `active=false` | Reject |
| L13 | Opaque token revoked while `active=true` cache still has TTL | Verify revocation latency does not exceed target |
| L14 | Refresh token exceeds idle timeout | AS rejects refresh |
| L15 | Refresh token exceeds absolute lifetime | AS rejects and requires authorization/re-auth |
| L16 | Successful refresh token rotation | Old RT invalidated, new RT stored safely |
| L17 | Reuse of old refresh token | Detected and handled per token family/session policy |
| L18 | Two concurrent refresh requests | No race allowing old RT reuse |
| L19 | Logout/session revocation | Tokens/refresh grants handled per revocation design |
| L20 | High-scope token used for sensitive action after stale auth | Require step-up/re-auth |
| L21 | Expired token with warm response cache | API does not use cache to bypass token expiry |
| L22 | AS/JWKS/introspection unavailable | Never fail open; handle per availability policy |
| L23 | Sender-constrained token presented from another key | Reject proof/token binding |
| L24 | Access token refreshed multiple times | Each new token still obeys maximum lifetime and current policies |

Tests must run against real resource servers or real decoder/introspection adapters. Unit tests checking only time-calculation helpers are insufficient to prove gateways, caches, and services all enforce lifetimes consistently.

## 13. Operational Monitoring

Measure the following events and metrics:

- Distribution of access token age when used, not only configured lifetime.
- Count of tokens rejected due to `expired`, `not_yet_valid`, or lifetime exceeding policy.
- Refresh success/failure rates and `invalid_grant` counts.
- Count of refresh token reuse detections.
- Time from revocation until the last time a resource server accepts the token.
- Introspection latency, cache TTL/freshness, and cache hit/miss rates.
- Clock drift across AS, gateways, and resource servers.
- Rate of requests arriving with fresh tokens yet rejected due to stale claims or audience/scope mismatch.

Never record raw tokens, refresh tokens, or PII in metrics/logs. Use bounded reason codes, issuer aliases, resource server names, and protected correlation IDs. During incident investigation, correlate audit events with revocation timestamps and verification outcomes across each API.

### Revocation SLO

Define a measurable target:

```text
revocation_latency =
  last_time_any_resource_server_accepts(token)
  - revocation_requested_at
```

Measure separately by token type and verification path. Offline JWTs may have to wait for `exp` without state checks; opaque introspection may be bounded by cache TTL. Do not advertise "instant logout" unless you have measured every resource server, gateway, and cache.

## 14. Design Checklist

- Classify risk for each access token by data, action, audience, and client.
- Set short access token lifetimes matching the acceptable exposure window.
- Avoid using one overly broad token across multiple resource servers.
- Enforce `exp`, `nbf`, `iat`, and maximum lifetime in validators.
- Synchronize clocks; configure small, consistent clock skew leeway.
- Separate lifetimes of access tokens, refresh tokens, ID tokens, and sessions.
- Enforce idle timeout, absolute lifetime, secure storage, rotation, and reuse detection for refresh tokens where supported.
- Test propagation and cache invalidation for logout/revocation.
- Have a strategy for old offline JWTs when users/roles/keys are revoked.
- Cap opaque introspection cache TTLs to match token expiry and revocation SLAs.
- Require appropriate re-authentication/step-up for sensitive actions.
- Never extend `exp` client-side or use refresh tokens to bypass step-up.
- Test time boundaries, clock skew, refresh concurrency, reuse, revocation, and fail-closed behavior.
- Measure actual revocation latency and store redacted audits.

### Thought Exercise

An API accepts a JWT access token with `iat` at 09:00 and `exp` at 17:00. A user is disabled at 09:10. The resource server verifies JWTs offline, with no introspection and no denylist.

**Question 1:** Does simply disabling the user at the AS guarantee the API rejects the JWT immediately at 09:10?

**Answer:** No. The resource server does not query current state and the JWT signature remains valid; the token can continue being accepted until `exp` per the validator.

**Question 2:** If the access token lifetime is reduced to 10 minutes, does that completely eliminate the risk?

**Answer:** No. It shrinks the replay/stale-claim window, yet you still need token protection, refresh token controls, cache controls, and revocation mechanisms for sensitive cases.

**Question 3:** If opaque token introspection caches `active=true` for 5 minutes, will a revocation at 09:10 take effect immediately?

**Answer:** Not necessarily. The resource server can serve the cached result until the TTL expires or an invalidation event arrives. Revocation latency must be measured and bounded.

**Question 4:** Does a user refreshing an access token at 09:11 mean they just re-authenticated?

**Answer:** No. Refreshing relies on a still-valid refresh grant; re-authentication/step-up requires verifying the user again at the appropriate assurance level.

**Core principle:** *Lifetime caps how long a token can be used, but actual protection also depends on refresh tokens, caching, and revocation capabilities. Set lifetimes based on risk, measure revocation lag, and require re-authentication when actions demand fresh evidence.*

### Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
