# Choosing lifetime by risk

In OAuth 2.0 and OpenID Connect (OIDC), **token lifetime** is the duration during which a token is permitted to be used from issuance until expiration. Choosing a lifetime is both a security and an operational decision: the longer a token lives, the less often clients must request new tokens, but stolen credentials can also be abused for longer. Overly short lifetimes reduce the risk window but increase load on the authorization server, refresh complexity, and the chance of request disruptions.

No single fixed TTL fits every token type, client, and API. The authorization server must choose lifetimes based on data sensitivity, privilege level, token exposure likelihood, how resource servers verify tokens, revocation speed, and system availability requirements. This is a system policy decision; the OAuth/JWT RFCs specify how lifetimes are represented and used, without prescribing a universal lifetime number for all deployments.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, lifetime decisions must be made alongside audience, scope, token type, storage location, sender-constraint mechanisms, refresh/rotation, and revocation. A short TTL is one layer of risk mitigation; it does not replace least privilege, proper token validation, or incident revocation capabilities.

## 1. What is lifetime and which tokens does it apply to?

Lifetime is how long a token remains accepted under policy. For JWTs, the `exp` claim represents the absolute expiration timestamp as a NumericDate. In OAuth token responses, `expires_in` typically indicates the lifespan in seconds. For opaque tokens, lifetime can be stored in the token registry and returned via introspection if provided by the authorization server.

Do not treat all credentials in OAuth/OIDC as sharing the same lifecycle:

| Type | Purpose | Lifetime decision considerations |
|---|---|---|
| Access token | Accessing resource servers | TTL must match API sensitivity, scope, audience, and revocation capability. |
| Refresh token | Obtaining new access tokens | Requires idle lifetime, absolute lifetime, rotation, and reuse detection per client type. |
| ID token | Confirming an authentication event for an OIDC client | `exp` bounds how long the assertion is accepted; do not use an ID token as an access token to call APIs. |
| Authorization code | Exchanging for tokens at the token endpoint | Short-lived, single-use, bound to client, redirect URI, and PKCE where applicable. |
| Client assertion | Authenticating clients, e.g., `private_key_jwt` | Short validity window, exact token endpoint audience, and replay protection. |
| Session | Maintaining login state at the application/IdP | Idle timeout, absolute timeout, and re-authentication requirements independent of access tokens. |

A 5-minute access token does not mean the login session only lasts 5 minutes. Conversely, an active login session does not mean every old access token must continue to be accepted. Clients can request new access tokens as long as the grant, session, and policy still permit.

### `exp` and `expires_in`

- `exp` is the absolute expiration time inside a JWT. Resource servers must check that the token is still valid at verification time.
- `expires_in` is the lifespan returned by the authorization server in the token response. Clients should use this value to schedule usage/refresh.
- Response transmission time and client processing shrink the actual remaining lifetime. Do not wait until the exact second of `expires_in` to request a new token.
- Opaque tokens may not expose `exp` to the client; the client uses `expires_in` if returned, while the resource server relies on introspection or server-side state.

RFC 6749 describes `expires_in` in token responses without prescribing how many seconds every access token must live. The JWT profile for OAuth access tokens in RFC 9068 requires the time claims specified by the profile, including `exp`; the exact duration remains up to the authorization server.

## 2. Why must lifetime be risk-based?

Lifetime determines the window during which a token can be used if exposed or if the principal's permissions change. An access token that only reads a public catalog carries different consequences than one authorized to issue refunds, export personal data, or alter security configurations.

When choosing a TTL, evaluate at least the following factor groups:

1. **Impact if abused:** public data, personal data, money, administrative privileges, irreversible actions, or ability to mint further credentials.
2. **Permission scope:** narrow or broad scope, single audience or multiple APIs, single tenant or multiple tenants.
3. **Exposure likelihood:** browser, mobile device, workload server, logs, shared machines, CI environments, or third-party systems.
4. **Client type:** public client, confidential client, service account, BFF, native app, or workload inside controlled infrastructure.
5. **Token binding mechanism:** pure bearer, DPoP, or mutual TLS sender-constrained tokens.
6. **How resource servers verify:** offline JWT, opaque token with introspection, denylist, or online authorization state.
7. **Desired revocation speed:** whether the system must block old tokens within seconds, minutes, or can wait for natural expiration.
8. **Operational requirements:** authorization server availability, latency, traffic volume, network connectivity, and job runtime duration.
9. **Underlying session and grant:** whether the token is issued on behalf of a user, actor, or a workload with its own lifecycle.
10. **Governance obligations:** re-authentication requirements, privileged action controls, auditing, and retention policies.

Risk assessment is not just scoring likelihood. A low-probability event with severe impact can still require a short TTL and online state checks. Conversely, a low-sensitivity read API can use a longer TTL if audience/scope are narrow, tokens are well protected, and revocation capability meets requirements.

## 3. Classifying access privilege risk tiers

A practical approach is to classify by the consequences of actions and data, then combine with token exposure.

| Risk tier | Example resources/actions | Lifetime guidance |
|---|---|---|
| Low | Reading public data, non-sensitive catalogs, health/read-only endpoints. | Can use longer TTLs within policy bounds; still restrict audience and scope. |
| Medium | Reading internal data, user profiles, reversible business operations. | Short to moderate TTL; clear controls on refresh, sessions, and revocation. |
| High | Sensitive personal data, payments, exports, permission changes, or high-impact operations. | Short TTL; very narrow scope/audience; prefer state checks and require re-authentication for critical actions. |
| Very high/privileged | IAM administration, credential creation, signing key changes, granting admin rights, destructive actions. | Short-lived tokens/authorizations, temporary privileges, step-up authentication, approval, and dedicated auditing. |

This is a reference classification, not a legal standard. A read-only endpoint can still be high-risk if the data is sensitive or extractable in bulk. A write operation can be low-risk if its scope is small and easily reversible. Classify by actual impact.

### Token risk does not come from scope alone

A token with scope `orders.read` yet a system-wide audience and a long lifetime can still be abused more broadly than intended if many APIs accept it. Designs should combine:

- specific audience/resource;
- minimal scope;
- appropriate lifetime;
- token binding where possible;
- current tenant/membership checks when needed;
- revocation and monitoring mechanisms.

A short TTL cannot compensate for an overly broad token. If a token only needs to read one API, narrow the audience and scope before lengthening or shortening the TTL.

## 4. Risk-based lifetime selection matrix

The following table gives illustrative time ranges to start policy discussions. These are not mandatory numbers from OAuth, OIDC, or NIST. Each organization must validate against its threat model, authorization server capacity, and revocation SLOs.

| Risk tier | Illustrative starting access token TTL | Supplementary controls to consider |
|---|---:|---|
| Low | 15–60 minutes | Narrow audience/scope, HTTPS, full validation, anomaly monitoring. |
| Medium | 5–15 minutes | Controlled refresh, grant revocation, introspection or version check as needed. |
| High | 1–5 minutes | Dedicated audience, minimal scope, fast state checks, step-up for sensitive actions. |
| Very high/privileged | A few minutes or shorter per task | Ephemeral tokens, sender constraints, approval, re-authentication, and detailed auditing. |

These ranges are solely starting policy examples. Systems with offline tokens, long-running workloads, and no revocation channel may require different designs. Do not copy this table directly into production without measuring load, evaluating the threat model, and defining the maximum acceptable revocation time.

### Adjusting by client exposure

If two tokens share the same scope and audience yet are stored in different places, their risks still differ:

- Tokens used in backend workloads protected by secret managers, network policies, and workload identities can have lower exposure than tokens stored in browser JavaScript.
- Tokens on mobile devices can be affected by device loss, insecure backups, or jailbroken/rooted devices.
- Tokens used in CI/CD can appear in build logs, artifacts, or job environments if pipelines are misconfigured.
- Tokens passed through third-party systems introduce additional trust boundaries and log retention outside the organization's control.

As exposure rises, shorten TTLs, strengthen sender constraints, narrow scopes and audiences, and improve storage and revocation capabilities. Never rely solely on TTL to compensate for insecure token storage.

## 5. Choosing lifetime by token type

### 5.1. Access token

Access tokens are credentials used by resource servers to make access decisions. TTL should reflect:

- API sensitivity level;
- granted permissions and audience;
- client trust level;
- how far the token can be replayed;
- whether the resource server checks current state;
- whether the system can issue new tokens quickly and reliably.

For high-privilege access tokens, a short TTL shrinks the window during which a stolen token can be used. However, if an attacker can continuously mint new tokens using a compromised refresh token or client credential, shortening the access token TTL alone is insufficient. You must also protect the token-issuing source and underlying grants.

Access tokens should not live long just because an application wants to avoid calling the token endpoint. Optimize using secure caching, controlled refresh, and audience-scoped token exchange rather than stretching TTLs beyond acceptable risk.

### 5.2. Refresh token

Refresh tokens typically live longer than access tokens because their purpose is to preserve the ability to obtain new access tokens without forcing users to log in repeatedly. However, refresh tokens are high-value targets: anyone obtaining a refresh token can keep requesting access tokens while the grant remains valid.

Refresh token policies should separately specify:

- **Idle lifetime:** the token expires if unused for a period of time.
- **Absolute lifetime:** the grant or token family expires after a maximum point in time, even if actively used.
- **Rotation:** each refresh issues a new token and invalidates the old one per policy.
- **Reuse detection:** detects reuse of an old token; can revoke the token family.
- **Binding:** binds to the client and potentially a sender-constrained mechanism.
- **Revocation:** logout, user disablement, client disablement, password/security events, or admin actions can revoke the grant.

Avoid infinite sliding expiration, where every refresh extends the grant forever. Enforce an absolute lifetime and require re-authentication after the maximum duration. For public clients, RFC 9700 recommends refresh token protections such as rotation or sender constraints to mitigate replay risks.

The Client Credentials Grant generally does not need refresh tokens: confidential clients can re-authenticate with the authorization server to obtain new access tokens. Do not issue refresh tokens by default to every service account.

### 5.3. ID token

An ID token is an OpenID Provider's assertion to an OIDC client about an authentication event. It is not a credential for calling resource APIs. An ID token's `exp` limits how long the client accepts the assertion; the application's session can have its own lifetime.

When selecting an ID token lifetime, consider authentication timing, freshness requirements, replay risk, and session-creation workflows. If an application requires recent authentication for sensitive actions, use `auth_time`/`max_age` and step-up authentication per OIDC instead of assuming an unexpired ID token proves the user just authenticated.

### 5.4. Authorization code and client assertion

Authorization codes must be short-lived and single-use; they must be bound to the client and redirect URI, and use PKCE where appropriate. Client assertions must also have short validity windows, exact token endpoint audiences, and replay defenses such as `jti`/state tracking per deployment contract.

These values must never be used in place of access tokens or kept long-term in browser storage. If they appear in callback URLs or logs, treat them as sensitive credentials.

## 6. How do JWT and opaque tokens affect lifetime decisions?

Token format does not dictate TTL on its own, yet how resource servers verify tokens directly affects revocation capabilities.

| Characteristic | JWT access token | Opaque access token |
|---|---|---|
| Verification method | Resource server verifies signature and claims, potentially offline. | Typically calls introspection or checks registry via authorization server. |
| Revocation status | Offline verifiers do not automatically know a token was revoked. | Authorization server can return `active: false` once state is updated. |
| Network dependency | May not need to call authorization server on every request. | Introspection creates a network dependency unless cached or otherwise handled. |
| Risk window | Token may still be accepted until `exp` without additional checks. | Depends on introspection/caching and state update speed. |
| TTL impact | Short TTL is usually more critical when limiting revocation time is required. | Can be more flexible when state is checked online, though lifetime bounds are still needed. |

### Offline-verified JWTs

If the resource server only verifies the signature and `exp`, already-issued access tokens can continue being accepted until expiration, even if the user, client, or tenant is disabled afterward. In this model, the TTL must match the maximum time the organization tolerates old tokens remaining active.

This window can be shrunk with introspection, a `jti` denylist, authorization versioning, or online client/tenant status checks. When adding these mechanisms, account for cache delays and event propagation latency.

### Opaque tokens with introspection

Opaque tokens generally allow the authorization server to reflect centralized revocation state. Resource servers call introspection per RFC 7662 and reject when `active=false`. If `active=true` responses are cached, tokens may continue to be accepted until the cache expires or is invalidated.

Therefore, token TTL and introspection cache TTL must be designed together. Longer caches reduce load more effectively, but increase revocation lag. For sensitive APIs, consider shorter caches or more frequent online checks.

## 7. Lifetime must align with revocation goals

Before picking a TTL, answer this question: after a token is stolen or permissions are revoked, what is the maximum time the system accepts old tokens remaining active?

### Offline JWT model

Without a denylist, introspection, or online state, the remaining time until `exp` is the token's natural bound. When a token has just been issued and permissions are revoked, the window can be nearly the full TTL plus whatever clock tolerance verifiers permit.

### Cached introspection model

If the resource server caches active status, revocation delay can include event emission time, invalidation, and remaining cache TTL. Measure actual propagation, not just cache configuration.

### Authorization version model

Tokens can carry `client_authz_version`, `tenant_authz_version`, or `membership_version` depending on the design. When permissions change, the system increments the version and resource servers compare against current state. Version claims are ineffective if resource servers cannot fetch the current version from a trusted source.

### Deriving TTL from a revocation SLO

Suppose an organization sets a target: administrative action tokens must stop working at most 2 minutes after permissions are revoked. If resource servers verify JWTs completely offline with no denylist/version checks, TTL and clock skew must be bounded to meet that goal. With a 15-minute TTL, the current architecture cannot meet a 2-minute SLO using `exp` alone.

If revocation is required within a few seconds, shrinking TTL down to a few seconds can cause severe load and complexity. Online state, introspection/cache invalidation, or short-lived authorization decisions are usually needed rather than endlessly shrinking TTL.

## 8. Formula for capping new token lifetimes

An authorization server can calculate the new token's expiration from policy TTL and underlying authorization bounds. One representation:

```text
candidate_exp = issued_at + policy_ttl

new_exp = min(
  candidate_exp,
  session_exp,
  grant_exp,
  subject_token_exp,
  actor_token_exp,
  delegation_exp
)
```

This is a policy pattern, not a mandatory RFC formula. Include only the bounds that actually apply. For example, if there is no `actor_token`, there is no `actor_token_exp`; a service-to-service workload without a user session has no corresponding `session_exp`.

When a new token represents delegated permissions from a subject or actor token, the system should generally ensure the new token does not outlive the remaining delegated authority, unless an independent grant and explicit policy allow it. Never use Token Exchange to inadvertently extend an already-expired permission.

### Lifetime calculation example

Suppose the authorization server needs to issue an access token for the Payments API:

| Bound | Timestamp |
|---|---:|
| Issuance time | 10:00:00 |
| Policy TTL for Payments API | 5 minutes |
| Expiration per policy TTL | 10:05:00 |
| Subject token expires | 10:03:00 |
| Session/grant expires | 10:20:00 |
| Actor/delegation limit | 10:04:00 |

If policy requires the new token's authority not to exceed the subject token and delegation, `new_exp` is 10:03:00. The token lives only about 3 minutes, even though Payments API's maximum TTL is 5 minutes.

If the subject token remained valid until 10:30:00 and all other bounds allowed, the new token could expire at 10:05:00. `expires_in` in the response must reflect the actual granted lifespan, not the configured maximum TTL.

## 9. Lifetimes for different client models

### Browsers and SPAs

The browser is a public client environment; client secrets cannot be kept safely in JavaScript. Tokens can be exposed via XSS, extensions, third-party dependencies, or storage. Consider:

- Short-lived access tokens with narrow scopes/audiences.
- Authorization Code Flow with PKCE.
- BFF to keep access/refresh tokens server-side if the architecture fits.
- If an SPA holds refresh tokens, apply rotation/reuse detection or sender constraints per provider capabilities.
- Avoid storing long-lived tokens in `localStorage` if the threat model does not accept XSS reading tokens.
- Never place tokens in URLs, fragments, analytics, or browser history.

Shrinking access token TTL while still letting XSS steal refresh tokens may not reduce risk much. Protect both the token-refresh path and refresh token storage.

### Native/mobile applications

Mobile devices can go offline, be lost, or be compromised. Use Authorization Code Flow with PKCE, OS-provided secure storage, refresh token rotation/sender constraints where supported, and device/risk detection mechanisms. TTLs must balance offline usability against how long credentials can be abused if a device is lost.

### Confidential backend clients

Backends can authenticate clients via secrets, private keys, or mTLS. Access tokens are typically issued on demand and cached in memory or secure stores with TTLs. Never hardcode client secrets in code or logs. If a client credential leaks, an attacker can repeatedly fetch new tokens; rotate/disable the client rather than just shortening the access token TTL.

### Service-to-service and workloads

Workloads can usually acquire new tokens automatically via Client Credentials or workload identities. This allows short-lived access tokens without user interaction. Requirements:

- Dedicated audience per service or resource.
- Minimal scope for the job.
- Short TTL matched to sensitivity.
- Managed credential/workload identity lifecycle and rotation.
- Cache tokens keyed by `client + audience + scope` to avoid calling the token endpoint too frequently.
- Do not share tokens across workloads in different trust boundaries.

A job running for many hours does not need a single access token that lives for many hours. The worker can fetch a fresh token before the current one expires, provided the grant and workload identity remain valid.

## 10. Lifetime and sender-constrained tokens

Bearer tokens can be used by anyone possessing the token string. Sender-constrained tokens like DPoP or mTLS bind the token to a key or certificate, reducing an attacker's ability to use a stolen token in another environment.

Sender constraints can justify a different risk assessment than plain bearer tokens, yet do not make tokens immune:

- Private keys or certificates can be stolen alongside tokens.
- Devices or workloads can be compromised.
- Proofs can be misimplemented or replayed if not verified properly.
- Tokens can still carry overly broad scopes/audiences or unsuitable lifetimes.

Therefore, sender constraints are a risk-reduction factor, not an automatic reason to lengthen TTLs. Evaluate key protection, storage, replay protection, and device/workload control level.

## 11. Clock skew and refresh timing

Services may drift by a few seconds due to time synchronization, network delays, or runtime factors. Resource servers can permit a small clock skew tolerance when checking `exp`/`nbf`, but it must be consistent and bounded.

Principles:

- Synchronize clocks using NTP or a managed time service.
- Choose a small clock skew based on measured drift; never use large tolerances to stretch token lifetimes.
- Clients refresh ahead of expiration with a safety margin.
- Never compute `exp` using an untrusted client clock.
- Never accept expired tokens just because a service caches validation results too long.

For example, a client receives `expires_in=300` seconds. It can schedule refresh before expiration with a safe margin based on network latency and jitter; do not hardcode a margin larger than the TTL or refresh constantly with plenty of time left.

Under concurrent requests, clients should use single-flight or synchronization so only one flow refreshes the token. If every request refreshes simultaneously, races with refresh token rotation can occur and cause the old token to be flagged for reuse.

## 12. Token caching and performance

Short TTLs increase token issuance frequency. Design caches appropriately without letting caching keep tokens past expiration.

Cache keys should include the attributes governing permissions, for example:

```text
cache_key = client_id + audience + normalized_scope + subject_context
```

Never share tokens when audience, scope, tenant, or subject context differs. Cache entries need expiration timestamps, eviction, and memory protection. When a token is revoked or a client/tenant is disabled, invalidate per policy.

Never cache access tokens longer than `exp`/`expires_in`. If caching tokens across multiple services, account for synchronization delays and potential exposure in memory dumps, diagnostic snapshots, or heap dumps.

### Backoff and jitter

If all workloads start simultaneously and tokens expire at the same time, the authorization server can hit a traffic spike. Clients can add jitter to early-refresh timing, but must never use a token past expiration. When the token endpoint errors, retries must be bounded with backoff and respect grant/client errors; never retry indefinitely with an already-consumed refresh token.

## 13. Lifetimes for privileged operations and step-up authentication

A user having a valid session does not mean every operation should use the same access token and the same assurance level.

For sensitive actions such as changing MFA methods, granting admin rights, creating client secrets, or changing payment details, require:

- Recent re-authentication close to the operation time.
- Step-up authentication with a stronger factor.
- Checking `auth_time` and `max_age` per OIDC where appropriate.
- Temporary/JIT access instead of standing admin roles.
- Access tokens with dedicated scope/audience and short TTL.
- Additional approval and detailed audit events.

Do not rely solely on an unexpired access token to conclude the user authenticated recently. The token may have been issued earlier and remain valid even though the login session is old. Authentication freshness is a distinct property from token lifetime.

## 14. Lifetimes in Token Exchange and delegation

Token Exchange can mint new access tokens intended for downstream resources. The new token's lifetime is decided by the authorization server based on audience, scope, subject, actor, and delegation policy.

When designing:

- Downstream token TTL must not exceed the relevant delegation/session/grant limits if permissions depend on them.
- Each audience can have a different TTL according to resource risk.
- The new token's scope must not exceed delegated permissions.
- Both actor token and subject token must be valid at exchange time.
- Re-exchanging must re-check current client, tenant, and grant status.
- Never chain exchanges to extend permissions indefinitely across multiple services.

For example: the Gateway receives a token permitting order reads and exchanges it for a token dedicated to the Shipping API. The shipping token can have a shorter TTL than the source token if downstream operations carry higher risk. Having 20 minutes left on the source token does not force the new token to live 20 minutes.

## 15. Lifetime decision workflow

A consistent workflow avoids picking TTLs based on habit or legacy defaults.

1. **Identify token purpose:** access, refresh, ID token, client assertion, or token exchange.
2. **Identify resources and actions:** which APIs, which data, read/write/admin/export, or privileged operations.
3. **Classify impact:** consequences if the token is stolen, replayed, or keeps working after permissions are revoked.
4. **Assess exposure:** client type, token storage, network boundaries, logging, and key protection capability.
5. **Define revocation objective:** maximum time an old token is allowed to continue working after revocation/disabling.
6. **Choose verification mechanism:** offline JWT, introspection, denylist, authorization version, or hybrid.
7. **Propose TTL and refresh policy:** select starting values, idle/absolute lifetimes, and rotation.
8. **Verify operational capacity:** token endpoint throughput, latency, caching, network failures, and job durations.
9. **Test threat scenarios:** token theft, replay, expiry boundaries, revocation, refresh races, client/tenant disabling.
10. **Measure and approve:** monitor issuance/refresh/errors, record rationale and policy owner.
11. **Review periodically:** update when scopes, resources, client types, threat models, or regulatory requirements change.

### Decision template

| Field | Example entries to document |
|---|---|
| Token type | JWT access token |
| Client type | Confidential backend workload |
| Audience | `payments-api` |
| Scope | `payments.read` |
| Risk tier | High |
| Exposure | Token in workload memory; secret manager protects client credentials |
| Validation mode | Offline JWT + client authorization version |
| Revocation objective | Block old tokens within at most 2 minutes |
| Access token TTL | Approved value after SLO testing |
| Refresh policy | Client Credentials re-authentication; no refresh token issued if unnecessary |
| Clock skew | Small tolerance based on measured clock drift |
| Owner/review date | Service owner and security reviewer |

This template helps reviewers understand why a TTL was chosen and what conditions trigger re-evaluation.

## 16. Observing and operating lifetime policies

After deployment, measure whether the lifetime delivers the intended protection and operational cost.

Useful metrics:

- Count of access tokens issued by client, audience, and grant type at controlled cardinality.
- Distribution of `expires_in` or granted TTLs by policy tier.
- Rate of requests rejected due to expired tokens.
- Refresh success/failure rates and refresh token reuse detections.
- Latency and error rates of token endpoint, introspection, and JWKS.
- Cache hit/miss rates, token refresh concurrency, and retry counts.
- Time from revocation/disabling until the last resource server rejects the token.
- Count of requests verified with old tokens after a policy version change.

Never include raw tokens, `jti`, user IDs, or client secrets in metric labels. Use bounded-cardinality service groups, grant types, risk tiers, and reason codes. When investigating a specific token, use an audit reference or secure fingerprint.

### Signs a TTL is too long

- Tokens remain accepted for too long after a user/client/tenant is disabled.
- Exposed tokens can access multiple APIs or scopes for an extended period.
- Revocation objective is missed due to offline JWT verification.
- Token caches hold credentials past expiration.

### Signs a TTL is too short

- Token endpoint experiences sudden request spikes.
- Clients frequently encounter 401 errors due to tokens expiring mid-request.
- Refresh race/reuse detections increase.
- API latency rises due to introspection or token acquisition.
- Long-running jobs are disrupted even though workload identity and grants remain valid.

Adjusting TTLs should be paired with adjustments to caching, refresh scheduling, audience/scope, or revocation architecture. Never increase TTL just to relieve token endpoint overload if the root cause is synchronized client refresh storms or misconfigured caching.

## 17. Common design mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one TTL for all APIs and clients | High-privilege tokens have overly long abuse windows; low-sensitivity APIs refresh too often. | Classify by risk, client, and resource. |
| Choosing TTL solely to reduce token endpoint load | Exposed credentials survive too long. | Optimize caching and refresh concurrency; keep TTL risk-based. |
| Thinking signed JWTs do not need short TTLs | Offline JWTs can be accepted until `exp` after revocation. | Combine TTL with introspection/version/denylist as required. |
| Thinking opaque tokens always revoke instantaneously | Introspection caches can retain stale active state. | Set cache TTL and invalidation to meet revocation objective. |
| Shortening access token TTL while leaving refresh tokens unbounded | Attackers with refresh tokens keep minting new access tokens. | Idle/absolute lifetimes, rotation, reuse detection, and grant revocation. |
| Using access token as session lifetime | Sessions may persist or terminate unexpectedly. | Manage session idle/absolute lifetimes independently. |
| Using ID tokens to call APIs | Wrong purpose and audience; resource servers may accept improper tokens. | Use only API-targeted access tokens. |
| Excessive clock skew | Expired tokens remain accepted longer than intended. | Synchronize clocks and enforce a small bounded tolerance. |
| Ignoring subject/actor bounds during exchange | Downstream tokens can extend delegated permissions unexpectedly. | Apply appropriate session/grant/delegation bounds. |
| Broad-scope tokens with short TTLs | Permissions remain overly broad inside the short window. | Narrow audience and scope first, then select TTL. |
| Treating sender-constrained tokens as unstealable | Keys or devices can still be compromised. | Protect keys, verify proofs, and still set appropriate TTLs. |
| Concurrent client refreshes | Rotation races, reuse detection, or sudden load spikes. | Single-flight, caching, and controlled jitter. |
| Having no lifetime metrics | No visibility into whether TTLs meet risk and SLOs. | Track granted TTLs, expirations, refreshes, and revocation delays. |

## 18. Lifetime test matrix

| Scenario | Expected result |
|---|---|
| Unexpired token with right issuer/audience/scope | Accepted if current policy permits. |
| Token at or past `exp` | Rejected per time rules and configured clock skew. |
| Token with `nbf` in the future | Rejected until effective time. |
| Token nearing expiration | Client proactively refreshes/re-authenticates before expiry per safety margin. |
| `expires_in` smaller than max TTL because subject token expires sooner | Client receives and honors the actual granted lifespan. |
| Refresh token exceeds idle lifetime | Token endpoint rejects refresh. |
| Refresh token exceeds absolute lifetime | No new access token issued; re-authentication required per policy. |
| Refresh token reused after rotation | Reuse detection and token family revocation execute per policy. |
| Offline JWT revoked before `exp` | Resource server rejects per denylist/version/status check or measured residual TTL window. |
| Opaque token revoked | Introspection returns inactive; cache does not exceed revocation objective. |
| Introspection timeout | Fail-closed or approved policy behavior; never assume token valid. |
| Client/tenant disabled | No refresh/exchange/new issuance; old tokens blocked per chosen mechanism. |
| Token Exchange from near-expiring subject/actor | New token is capped by delegation/session/grant policy. |
| Two concurrent refresh requests | Client avoids uncontrolled races; single-flight/rotation handled properly. |
| Service clock drift within bounds | Valid tokens are not unexpectedly rejected. |
| Clock drift beyond bounds | System alerts and does not extend lifetimes indefinitely. |
| Job running longer than access token TTL | Workload acquires new tokens while grant remains valid; job does not need multi-hour tokens. |

Tests should cover time boundaries right before, exactly at, and right after `exp`, `nbf`, idle timeout, and absolute timeout. Use a controllable clock in tests rather than waiting in real time.

## 19. Lifetime policy approval checklist

**Risk and permissions**

- Data and actions classified by impact if tokens are abused.
- Audience/resource and scopes narrowed to what is strictly required.
- Evaluated client types, token storage, and exposure likelihood.
- Considered sender constraints where appropriate.

**Lifetimes and lifecycle**

- Access token TTL has risk-based rationale.
- Refresh token has idle and absolute lifetimes.
- Rotation/reuse detection applied where needed.
- Session lifetime managed independently of access tokens.
- Token Exchange does not unexpectedly extend delegated rights.
- Clock skew is small, measured, and consistently configured.

**Revocation and operations**

- Revocation objective defined as maximum acceptable duration.
- Offline JWTs have TTLs or supplementary mechanisms to meet the objective.
- Introspection cache and event propagation have clear latency bounds.
- Token caches never outlive expiration and never mix audience/scope/tenant.
- Metrics exist for expiry, refresh, issuance, revocation, and dependency health.
- Owner and review cadence established for when threat models or permissions change.

**Testing**

- Boundary tests for `exp`/`nbf`, refresh idle/absolute, and rotation.
- Tests for revocation, client/tenant disablement, and Token Exchange.
- Tests for clock skew, token endpoint outages, and concurrent refreshes.
- Tests for long-running jobs, token caching, and behavior near expiration.

## 20. Conclusion

Choosing lifetime by risk balances how long a token can be abused, revocation capability, client protection level, and operational cost. Access tokens for sensitive permissions need short lifetimes and narrow scopes; refresh tokens need idle/absolute lifetimes, rotation, and reuse detection; ID tokens, sessions, authorization codes, and client assertions have their own distinct purposes and lifecycles.

TTL must be chosen together with the token verification method. Offline-verified JWTs typically require shorter TTLs or supplementary revocation mechanisms; opaque tokens with introspection can reflect centralized state but remain affected by caching. Token Exchange must preserve delegation bounds. Finally, measure actual expirations, refreshes, revocation delays, and errors to confirm the policy satisfies approved risks and SLOs.

## Reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token responses, `expires_in`, refresh tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage and risks when tokens are exposed.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `nbf`, `iat` claims and NumericDate.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access tokens and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token status and the `active` attribute.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject tokens, actor tokens, and tokens issued via exchange.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and required claims.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens with DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, clients, and current OAuth 2.0 practices.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `auth_time`, `max_age`, and authentication freshness.
