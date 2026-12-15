# Migrating Between Reference Tokens and JWTs Based on Revocation Requirements

## 1. The Migration Problem

An OAuth 2.0 system can issue access tokens as reference tokens (typically opaque tokens) or JSON Web Tokens (JWTs). When migrating between the two models, the decisive factor is usually not how the token string is encoded, but access revocation requirements.

A reference token is typically a random value carrying no directly readable claims. The resource server sends the token to the Authorization Server (AS) via Token Introspection to ask whether the token is still active and authorized for that resource. The AS can inspect the current state of the token, grant, user, and policy.

A JWT access token is typically a self-contained signed JWS carrying claims. Resource servers can verify the signature, issuer, audience, and expiration using pre-distributed keys and make decisions without calling the AS on every request. This eliminates round trips and online dependencies, but signature verification alone cannot inform the resource server that a token was revoked after issuance.

Therefore, migration must begin with the question: **After a user logs out, permissions are revoked, an account is locked, or a token is stolen, how quickly must the system stop accepting that access token?**

If near-real-time revocation is required, locally verified JWTs alone will not satisfy that requirement. If the system tolerates a bounded residual acceptance window, short-lived JWTs can fit. If both performance and fast revocation are required, JWTs can be paired with a state-checking layer, or reference tokens can be used for sensitive resources.

## 2. Distinguishing Token Format from State-Checking Model

Do not equate "opaque" with "immediately revocable" or "JWT" with "irrevocable." These are two orthogonal design axes:

- **Token format:** whether the resource server sees an unparsed reference string or a verifiable self-contained JWT structure.
- **State-checking model:** whether the resource server queries the AS, looks up shared state, checks a denylist, or validates purely from local data.

A JWT can still be sent to an introspection endpoint. Conversely, a reference token can still be cached at a resource server and therefore not reflect immediate revocation state.

| Deployment pattern | Format | Check at resource server | Effective revocation |
| --- | --- | --- | --- |
| Reference token with per-request introspection | Opaque/reference | Queries AS on every request | Near real-time once AS state and nodes update |
| Reference token with introspection cache | Opaque/reference | Uses cached result within TTL | Bounded stale window from cache and propagation delay |
| Locally verified JWT | JWT/JWS | Verifies signature and claims | Unaware of post-issuance revocation; typically valid until `exp` |
| JWT with `jti` denylist | JWT/JWS | Verifies signature and queries `jti` status | Depends on denylist consistency, cache, and availability |
| JWT with introspection | JWT/JWS | Sends JWT to AS | Matches AS state and cache policy |
| JWT with online session/grant check | JWT/JWS | Verifies JWT then checks session/grant state | Tracks state update and query latency |

OAuth 2.0 does not mandate a single access token format. RFC 9068 standardizes a JWT access token profile so ASes and resource servers share a common claims/validation contract. RFC 7662 standardizes how resource servers query token state and metadata. The two standards address different parts of the architecture.

## 3. How Reference Tokens Work

A reference token is typically an unguessable string generated from a cryptographic random source. This value acts as a handle pointing to a record or state managed by the AS.

Example flow:

1. The client obtains an access token from the AS.
2. The client sends the token to the resource server in the `Authorization` header.
3. The resource server authenticates itself to the introspection endpoint and submits the token.
4. The AS determines whether the token exists, is unexpired, is unrevoked, matches the resource, and remains authorized.
5. The AS returns `active=true` with allowed metadata, or `active=false`.
6. The resource server processes the request only when both token status and authorization policy pass.

### Example Introspection Request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<reference-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is only a hint to help the AS locate the token type; it does not replace actually identifying and validating the token.

### Example Response for an Active Token

~~~json
{
  "active": true,
  "iss": "https://identity.example.test/",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["https://api.example.test/orders"],
  "scope": "orders.read",
  "iat": 1893452400,
  "exp": 1893452700
}
~~~

Example response for an inactive token:

~~~json
{
  "active": false
}
~~~

RFC 7662 defines `active` as a mandatory boolean. The exact meaning of `active` is determined by the AS; normally the token must have been issued by that AS, remain unexpired, remain unrevoked, and be valid for the introspecting resource server. For inactive tokens, the AS should avoid leaking reasons or extra metadata so internal state is not exposed.

### Revocation Advantage

Once the AS marks a token revoked, a fresh introspection call can return `active=false`. The resource server does not need to wait for signature expiration to learn the token is no longer accepted.

This is especially useful when a user logs out or revokes consent, an administrator locks an account or terminates a session, a refresh token or authorization grant is revoked, a token leaks and must be invalidated quickly, or permissions and business state change frequently.

### Operational Cost

Each uncached request incurs an extra network call to the AS. That increases latency, introspection endpoint load, and dependency on AS availability. If the AS suffers an outage, resource servers must have an explicit policy for requests whose token state cannot be determined.

Reference tokens are also still bearer credentials. Anyone who steals the token string can replay it within its granted scope unless sender constraints are applied. Opaqueness alone does not prevent replay or theft.

## 4. How JWT Access Tokens Work

A JWT access token per RFC 9068 is a signed token. The resource server verifies the signature using the AS's key, then validates the claims and token profile. The profile requires header `typ` to be `at+jwt` or `application/at+jwt`, along with issuer, audience, expiration, and corresponding validation rules.

Example header:

~~~json
{
  "alg": "RS256",
  "kid": "access-signing-2026-01",
  "typ": "at+jwt"
}
~~~

Example claims:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-42",
  "aud": "https://api.example.test/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1893452400,
  "exp": 1893452700,
  "jti": "at-8e7b2f4d"
}
~~~

Resource servers can verify the token locally:

1. Validate structure and protected header.
2. Accept only allowlisted algorithms.
3. Obtain the public key from trusted issuer JWKS or metadata.
4. Verify the signature.
5. Validate `typ`, `iss`, `aud`, `exp`, and profile claims.
6. Enforce scope and authorization policy for the specific resource.

Never merely decode the payload and trust its claims. A signed JWT does not mean the payload is encrypted; a JWS payload is readable by anyone holding the token.

### Performance and Distribution Advantages

Once public keys are cached and tokens are valid, resource servers can verify without calling the AS on each request. This suits high-throughput systems, multi-region deployments, or architectures seeking to reduce central service dependencies.

### Revocation Limitations of Local Verification

A signature only proves the token was signed by the corresponding key and has not been tampered with. It does not prove the token has not been revoked since issuance.

If a token has `exp` 10 minutes in the future and the AS revokes it right now, a resource server checking only signature, issuer, audience, and time will keep accepting the token for the remaining duration. Revoking the refresh token prevents issuing new access tokens under that grant, but does not automatically invalidate already-issued JWT access tokens at offline-verifying resource servers.

Therefore, short lifetimes only **bound the risk window**; they are not an immediate revocation mechanism.

## 5. RFC 7009 and RFC 7662 Solve Different Roles

Two protocols are frequently confused:

| Standard | Who calls? | Purpose |
| --- | --- | --- |
| RFC 7009 — Token Revocation | OAuth client calls AS | Notifies AS that a token is no longer needed and requests invalidation |
| RFC 7662 — Token Introspection | Resource server calls AS | Queries active status and metadata of a token before serving a request |

The revocation endpoint is not an automatic broadcast to every resource server. It updates state at the AS and related systems per deployment policy. Introspection is one way for resource servers to learn that updated state.

RFC 7009 specifies that the AS returns success for valid revocation requests; clients must not infer from the response whether a token previously existed or was active. Invalidation happens at the AS, though the RFC acknowledges propagation delays may occur across servers.

Per AS policy:

- Revoking a refresh token may trigger revocation of access tokens issued from the same grant; RFC 7009 marks this as SHOULD when the AS supports revoking access tokens.
- Revoking an access token may trigger revocation of the associated refresh token; this is MAY.
- Systems must explicitly define whether revocation targets a single token, the entire grant, a session, or all login sessions.

Avoid promising "immediate" revocation with zero delay when state is replicated across nodes, caches, or regions.

## 6. Defining Revocation Requirements Before Choosing a Format

Before migrating, define a Service Level Objective (SLO) for the maximum elapsed time from confirming a revocation event until all resource servers stop accepting the affected tokens.

| Requirement tier | Illustrative target | Suitable models |
| --- | --- | --- |
| Very strict | Stop accepting within seconds or within measured propagation time | Uncached or ultra-short-cache introspection; JWT with consistent online state check |
| Bounded | Risk window capped by an approved short TTL | Short-lived JWT plus refresh/grant revocation and optional supplementary checks |
| Token-lifetime based | Old tokens may persist until `exp` | Locally verified JWT with appropriate lifetime, narrow permissions, and sender constraints if needed |
| Per sensitive action | Most requests verified locally; critical actions check fresh state | Local JWT plus online introspection/authorization for high-risk actions |

The timeframes in the table illustrate classification only. Each system must set its SLO based on potential impact, operational capacity, and real-world latency rather than copying a generic industry number.

### Events That Must Be Defined Individually

- User clicks logout on one device.
- Administrator revokes a specific login session.
- User revokes client consent.
- Account is locked or disabled.
- Password or authentication factor changes after an incident.
- Refresh token replay is detected.
- Access token is leaked or suspected stolen.
- Permissions on a resource or tenant change.

Logging out on device A might revoke only session A or all user sessions. That is a business policy decision; it cannot be inferred solely from whether tokens are JWT or opaque.

## 7. Comparing the Two Models Against Revocation Requirements

| Criterion | Reference token + introspection | Locally verified JWT |
| --- | --- | --- |
| Token verification | State lookup at AS | Signature and claims verification |
| Awareness of revoked tokens | After AS state updates and caches expire/invalidate | Unaware without an extra state check |
| Per-request latency | Network round trip if uncached | Lower once keys are cached |
| Online AS dependency | Higher | Lower for cryptographic verification |
| Behavior during AS outage | Depends on cache and fail policy | Can continue verifying until token expiration if keys/policy remain valid |
| Reflecting live permission changes | Can reflect via fresh introspection | Claims in token are a snapshot until expiration |
| Token data visibility | No readable claims need to be embedded in token | Claims in JWS are readable |
| Caching | Reduces load but introduces stale window | Caches JWKS and revocation state if used |
| Scaling across many resource servers | Requires scaling AS/introspection or caches | Easy to distribute public keys, harder to distribute revocation state |
| Operations | Manage state store, introspection capacity, and caches | Manage signing keys, TTL, denylist, or supplemental revocation |

No single choice fits every system. One architecture can use reference tokens for payment APIs, health data, or administrative operations, while using JWTs for high-throughput low-sensitivity read APIs.

## 8. Introspection Caching and the Stale Window

Introspection caching trades performance against token state freshness.

- Short TTL: resource servers query the AS more often, revocation surfaces sooner, but load and latency rise.
- Long TTL: reduces AS calls, but resource servers may keep accepting revoked tokens while caches remain valid.
- No cache: eliminates cache staleness, but every request depends on AS and network availability.

RFC 7662 requires systems to weigh this trade-off. If the introspection response includes `exp`, the response must not be cached past `exp`.

### Bounding Revocation Visibility from Caching

~~~text
revocation_visibility_window =
    AS_state_propagation_delay
  + maximum_positive_introspection_cache_ttl
  + resource_server_invalidation_delay
~~~

This is a time budget that must be measured and bounded. Do not sum TTLs mechanically if push invalidation or tiered caches are used; measure the actual end-to-end path from revocation to every node.

### Safe Caching Rules

1. Never cache an `active` response past `exp`.
2. Never cache `active` results longer than the approved revocation SLO.
3. Implement cache eviction by token, grant, or session upon receiving revocation events.
4. Define behavior when events are dropped or a node is network-partitioned.
5. Never use a cached `inactive` entry to infer other tokens are inactive.
6. Partition caches by issuer and resource server; never share introspection results across audiences.
7. Never log raw tokens as cache keys. Use a controlled digest for internal cache keys if needed.

If the AS is unreachable, never default to treating tokens as active. For sensitive APIs, policy is normally fail-closed. If cached `active` results are permitted during outages, bound them strictly by approved TTL and SLO.

## 9. Ways to Add Revocation Capability to JWTs

Locally verified JWTs provide no revocation status. To revoke before `exp`, the system must add a state source or accept the risk window until expiration.

### 9.1. Short-Lived Access Tokens

Set `exp` close to issuance time to cap how long a leaked or grant-revoked token can be used.

Advantages:

- No need to store every access token in a denylist.
- Resource servers verify locally.
- Limits staleness of embedded claims.

Limitations:

- Tokens remain valid until expiration.
- Clients must acquire fresh tokens more frequently.
- AS must handle corresponding issuance/refresh load.
- Clock skew and key/policy cache durations still count toward the SLO.

Do not confuse short lifetimes with immediate revocation.

### 9.2. Denylist by `jti`

JWTs can carry a unique `jti`. Upon revocation, the AS emits an event or writes a denylist entry for the `(issuer, jti)` pair.

Logical record example:

~~~text
revoked-token:
  issuer: https://identity.example.test/
  jti: at-8e7b2f4d
  revoked_at: 1893452500
  expires_at: 1893452700
~~~

The resource server verifies the signature first, then checks whether the token is denylisted. Entries may be purged after `exp` plus clock skew and a safe cleanup margin.

Advantages:

- Can revoke individual JWTs before `exp`.
- Useful for stolen tokens or emergency revocations.

Limitations:

- Must store and query state on every request or use a TTL-bounded cache.
- Denylist must synchronize across nodes and regions.
- Dropped or delayed revocation events let un-updated nodes accept tokens.
- Denylist grows with issued token volume and token lifetime.

Never use `jti` alone as a global key across multiple issuers; scope by issuer or trusted namespace to avoid collisions.

### 9.3. Revocation by Session or Grant

If multiple access tokens belong to one session, embed a session/grant identifier in the token, such as custom claim `sid` or `grant_id`. Resource servers check current session/grant status.

When a session is revoked, the AS marks the session inactive; JWTs carrying that identifier are rejected once resource servers receive the updated state.

Advantages:

- One action invalidates many related tokens.
- Effective for full-session logout or account security events.

Limitations:

- Requires querying session/grant state or consuming sync events.
- `sid`/`grant_id` are application claims; issuer, audience, scope, and lifecycle must be defined.
- Never treat an unverified session claim as proof of current state.

### 9.4. Token Version or Authorization Epoch

The AS can maintain a state version for a subject or grant. The JWT carries the version at issuance time; the resource server compares it against the current version.

Example:

~~~json
{
  "sub": "user-42",
  "authz_ver": 17,
  "exp": 1893452700
}
~~~

When revoking all tokens for a subject or changing security state, the AS increments the version. Resource servers reject JWTs carrying older versions.

This is a custom mechanism, not a mandatory standard JWT claim. It still requires state lookups or reliable version distribution; long version caches reintroduce a revocation lag window.

### 9.5. JWT Introspection for Sensitive Operations

A system can verify JWTs locally for routine requests while calling introspection or checking grant/session state online before high-risk actions such as fund transfers, privilege changes, or bulk exports.

This cuts online lookup overhead on ordinary requests while enforcing near-real-time state checks on critical operations.

### 9.6. Revocation Events and Distributed Invalidation

The AS can publish revocation events to gateways, caches, and resource servers. Each node updates local state or invalidates matching caches.

To use this safely, authenticate event producers and secure the transport channel, include event IDs and state versions to handle duplicates and out-of-order delivery, provide retries and durable delivery, handle dead letters, reconcile periodically against the AS, measure propagation per region, and fail closed when state freshness cannot be guaranteed within policy bounds.

Push events do not automatically deliver instant consistency. They form a distributed system that must be tested under packet loss, lag, duplicates, and replays.

## 10. Choosing a Model by Resource Sensitivity

A system does not have to use the same access token format for every API.

| Resource or action | Model to consider | Rationale |
| --- | --- | --- |
| Low-sensitivity catalog read API | Short-TTL JWT, local verification | High throughput, bounded risk window |
| User profile API | Narrow-audience JWT with minimal claims; state check on sensitive edits | Balances performance and privacy |
| Payment or transfer API | Reference token introspection or JWT with online grant check | Fast revocation and current privilege state are critical |
| Administrative API | Reference token with very short/no cache or JWT + online session state | High privileges, high abuse impact |
| High-volume internal API | Short-lived JWT, specific audience, sender-constrained if appropriate | Reduces AS dependency, limits replay and scope |
| Long-running background job | Dedicated workload token, narrow audience/scope, refresh/rotation, and grant revocation | Long lifecycle requires dedicated management |

These are design patterns to evaluate, not rigid rules. Each resource needs its own threat model and revocation SLO.

## 11. Migrating from Reference Tokens to JWTs

This direction usually aims to cut introspection load, lower latency, or allow independent verification at resource servers. Before switching, decide how the new tokens will meet revocation requirements.

### Phase 1: Inventory

List clients receiving reference tokens, resource servers calling introspection, issuers/audiences/scopes/grants, access and refresh token TTLs, revocation events, propagation times, and APIs with strict revocation requirements.

Do not measure only introspection call counts; measure latency, error rates, cache hit ratios, and elapsed time from revoke to request rejection.

### Phase 2: Finalize the JWT Token Profile

Agree on:

- JWT access token profile, preferring RFC 9068 where appropriate.
- `typ`: `at+jwt` or `application/at+jwt`.
- `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, and required claims.
- Signing algorithm allowlist and JWKS public key distribution.
- Scope, audience, token type, and key rollover rules.
- Custom session/grant/version claims if group revocation is needed.

Do not embed unnecessary profile data or privileges. Never use an ID Token in place of an access token. Resource servers must verify signature, issuer, audience, lifetime, and profile before trusting claims.

### Phase 3: Choose the Revocation Mechanism

Pick one or combine: accept up to `exp` with short JWT TTL; denylist keyed by `iss + jti`; session/grant version check; introspection for sensitive operations; or revocation events with invalidation and reconciliation.

Document the SLO, propagation latency, behavior when state is unreachable, and operational ownership.

### Phase 4: Deploy Verifiers First

Resource servers must be able to verify the new JWTs before the AS begins issuing them. Deploy public keys, allowlists, token profiles, audiences, and test vectors across all nodes.

Test valid tokens as well as wrong issuer, wrong audience, wrong `typ`, bad signature, expired, unpublished key, and disallowed algorithms.

### Phase 5: Controlled Parallel Issuance

During compatibility, the AS may issue reference tokens to legacy clients/resources and JWTs to ready clients/resources. Format selection should be governed by registered client, resource, or profile configuration.

Never let a resource server try decoding an arbitrary token and automatically fall back to introspection without explicit routing rules. Ambiguous fallbacks can create downgrade paths and complicate investigations.

Each token must be processed by its configured validator. Tokens that do not match an identified profile must be rejected.

### Phase 6: Monitor and Shift Traffic

Track reference token vs. JWT ratios by client/resource, JWT validation failures by `iss`/`aud`/`typ`/`kid`/`alg`, remaining introspection volume, tokens rejected by denylist/session revocation, revocation propagation time, and client failures from expiration or failed refreshes.

Migrate additional clients/resources only when both revocation SLOs and validation metrics pass.

### Phase 7: Retire Legacy Reference Tokens

Stop issuing new reference tokens for the migrated scope. Keep introspection and legacy state alive until the final reference token expires or is revoked, then purge state and secrets per retention policy.

Never delete legacy token records simply because the AS stopped issuing them. Resource servers may still receive unexpired legacy tokens during the compatibility window.

## 12. Migrating from JWTs to Reference Tokens

This direction is typically chosen when fast revocation, immediate privilege updates, reduced claim exposure, or centralized token state management are needed.

### Phase 1: Build Introspection Capacity

Before changing the issuer, deploy a secured introspection endpoint; authenticate calling resource servers; enforce TLS and server certificate verification; return only metadata required by the resource server; add rate limiting, timeouts, circuit breakers, and error telemetry; set cache TTLs aligned with revocation SLOs; and define fail policies when the AS or network is unavailable.

The introspection endpoint is sensitive because it accepts tokens and returns authorization metadata. Never expose it to end clients or parties unauthorized to introspect tokens.

### Phase 2: Map Claims and Policy

Identify JWT claims currently consumed by resource servers: subject/client, issuer/audience, scope/role/entitlement, tenant/session/grant, issuance/expiration times, and sender constraints or confirmation data.

Translate them into an introspection metadata schema explicitly. Do not assume every custom JWT claim can move verbatim into an introspection response field without adjusting policy.

### Phase 3: Deploy Resource Servers Using Introspection

Resource servers must send reference tokens to the trusted issuer's exact introspection endpoint, authenticate to the AS, request the proper token type if supported, reject unless `active` is boolean `true`, validate audience/scope/client/subject and required metadata, and allow requests only after both token status and authorization policy pass.

Never check only `active=true` while ignoring audience or permissions. `active` reflects AS token status; the resource server must still confirm the token authorizes the specific resource and action.

### Phase 4: Dual Validation

During transition, resource servers may have to process legacy JWTs and new reference tokens. Both token types must be routed by explicit configuration or defined format indicators, never by arbitrary fallback.

For legacy JWTs, if pre-`exp` revocation is required, keep a state check such as a denylist, introspection, or session check active throughout the compatibility window. Switching the issuer to reference tokens does not invalidate already-issued JWTs.

### Phase 5: Completion and Cleanup

Once old JWTs expire or are revoked per policy, stop accepting legacy-profile JWTs, remove unused public keys and caches per rollover schedules, purge temporary denylist/session state once no lookup tokens remain, ensure all resource servers accept only registered token profiles, and update runbooks, dashboards, and regression tests.

## 13. Using OAuth Token Exchange When Format Translation Is Needed

RFC 8693 defines OAuth 2.0 Token Exchange so a client or resource server can send a `subject_token` to the AS and request a new security token for a different resource or context. The output can be a JWT or another token type per policy.

Example flow:

1. Client sends a reference token to an API gateway.
2. Gateway validates the incoming token via its configured mechanism.
3. Gateway calls token exchange to obtain a narrow-audience JWT for a backend.
4. Backend verifies the JWT issued for its exact audience and scope.

Token exchange helps migrate incrementally between legacy and modern systems or downscope privileges for downstream services.

### Critical Note on Revocation

RFC 8693 does not automatically establish a tight revocation link between the input token and the output token. Ordinarily, exchanging a token does not alter the validity of `subject_token`; the output token is a new credential. The RFC notes that propagating revocation events may be appropriate, but it is not a universal protocol guarantee.

Thus, if the input reference token is revoked after the gateway exchanges it for a JWT, the backend can keep accepting the output JWT until it expires if it verifies only locally.

To preserve revocation guarantees, deployments must implement one of:

- Cap output JWT TTL to no more than the input token's remaining lifetime and accept that residual window.
- Track parent-child or grant lineage; when the input token is revoked, revoke linked output tokens.
- Attach a session/grant ID to the output token and check live state.
- Have the backend introspect the output token or check online state for sensitive actions.
- Issue a reference output token instead of a JWT if centralized control is required.

Never assume that because the AS validated the input token at exchange time, the output token automatically becomes invalid when the input token is revoked.

### Scoping Privileges in Token Exchange

When exchanging tokens, authenticate both the input token and the exchanging client; restrict audience/resource to the exact target backend; never broaden scopes beyond policy limits; record subject and actor/delegation if context requires it; bound output token lifetime to the input token and policy; and define how output tokens are revoked when the grant or input token is revoked.

## 14. Refresh Tokens and Access Tokens Must Have Separate Lifecycles

Refresh tokens are used to obtain new access tokens. Revoking a refresh token primarily stops further token issuance under that grant; it does not automatically notify resource servers that an already-issued JWT access token was revoked.

RFC 9700 requires refresh tokens for public clients to be sender-constrained or use refresh token rotation to detect replay. When rotation detects reuse of an old refresh token, the AS may revoke active refresh tokens associated with that grant.

In migration design:

- Access tokens need TTLs and revocation mechanisms matched to their resources.
- Refresh tokens need protection, client binding, and rotation or sender constraints as required.
- Refresh token revocation must specify whether access tokens under the same grant are also revoked.
- Logout must define session/grant/device scope.
- Never store refresh tokens inside access tokens or JWT claims.
- Never allow clients to continue using tokens after a successful revocation response.

## 15. Sender Constraints Reduce Replay but Do Not Replace Revocation

Sender-constrained access tokens bind a token to a specific client or key. RFC 9700 recommends considering mTLS (RFC 8705) or DPoP (RFC 9449) to prevent thieves from replaying stolen tokens from a different sender.

Sender constraints benefit both reference tokens and JWTs. However, they do not replace revocation:

- If the client device or private key is compromised, an attacker can still produce valid proofs.
- When a user logs out or a grant is revoked, tokens must still become inactive or expire.
- When a client key is revoked, resource servers must learn and update binding state.

Sender constraints are a replay-mitigation layer; introspection, denylists, session state, and expiration still solve lifecycle and revocation.

## 16. Securing Introspection and State Stores

The introspection endpoint must be protected on par with other sensitive endpoints:

- Only authorized resource servers may introspect matching tokens.
- Enforce TLS and authenticate clients/resource servers.
- Prefer `POST` so tokens do not appear in URLs, proxy logs, or browser history.
- Never log raw tokens in request logs, traces, or exceptions.
- Inactive responses should reveal only `active=false` unless further info is required.
- Scope returned claims to the calling resource so resource servers do not learn excess system state.
- Defend against token scanning with authentication and rate limiting.
- Never allow end clients to use the introspection endpoint as an arbitrary token oracle.

### Protecting the Reference Token State Store

The AS can store token digests/hashes rather than raw tokens. Because reference tokens must be unguessable, values must have high entropy generated from a cryptographic RNG.

A state record might hold:

~~~text
token_digest
client_id
subject_id
grant_id
resource_audience
scope_set
issued_at
expires_at
revoked_at
status
~~~

Avoid storing more claims or personal data than necessary for introspection and auditing. Restrict access to the state store and enforce retention policies for expired tokens.

## 17. Designing Behavior When the AS Is Unreachable

This is a critical security decision when moving from offline JWT verification to online introspection.

| Condition | Behavior to decide |
| --- | --- |
| Introspection returns `active=false` | Reject token |
| Introspection times out | Never treat timeout as `active=true`; apply fail policy |
| AS returns 5xx errors | Fail closed for sensitive resources; may use unexpired cached `active` only if policy approves |
| Cached `active` entry past TTL | Re-query AS; never silently extend TTL |
| Revocation event arrives late | Measure propagation; enforce SLO and reconcile |
| JWKS endpoint temporarily fails | May use unexpired cached public key per policy, never skip validation |
| Denylist unreachable | Never assume token is unrevoked; apply evaluated fail policy |

No single fail-open/fail-closed policy fits every system. For payments, admin actions, or sensitive data, allowing requests when revocation state is unknown carries severe risk. If caching is permitted for availability, explicitly bound maximum staleness and prove it stays within SLO.

## 18. Testing Migration and Revocation

Tests must validate behavior across multiple resource servers, nodes, and regions—not just a single request.

| Case | Reference token | Local JWT | Expected outcome |
| --- | --- | --- | --- |
| Valid token, right audience and scope | Introspection active | Signature/claims valid | Accept |
| Expired token | `active=false` | `exp` passed | Reject |
| Newly revoked token | Introspection inactive after propagation | Signature still valid without state check | Verify defined revocation window |
| Revoked refresh token | AS stops issuing new; access token per policy | Issued JWT still needs TTL/state check | Never assume access JWT vanishes automatically |
| User logs out of one session | Session/grant state inactive | Check session/denylist or wait TTL per policy | Revoke exact scope only |
| Admin revokes entire grant | Same-grant tokens inactive per policy | Denylist/epoch/session event applies | No grant tokens accepted past SLO |
| Introspection cache still `active` on revoke | May stay stale until TTL unless invalidated | Not applicable | Measure exact stale window |
| Introspection endpoint timeout | Fail policy applies | Irrelevant if local JWT | Never treat timeout as active |
| JWT in denylist | Not applicable | Rejected before authorization | Reject |
| Denylist out of sync across regions | Not applicable | Another region may accept token | Test propagation and fail policy |
| JWT wrong `iss`, `aud`, `typ`, or signature | Not applicable | Rejected | No fallback |
| Unknown reference token | `active=false` | Not applicable | Reject |
| Exchange attempted on already-revoked input token | AS rejects exchange if checking live state | Not applicable | No output token issued |
| Input token revoked after exchange | Per lineage policy | Output JWT may remain valid unless linked | Revoke child tokens within designed SLO |
| Duplicate revocation event | State stays inactive | Idempotent denylist/session update | Never restore active status |
| Lost revocation event | AS/cache reconciliation | Denylist/session state reconciliation | System detects and recovers |
| Stale JWKS/cache during rollover | Not applicable | Use cached key per policy | Never skip signature or allowlist |

### Load and Resilience Testing

- Measure introspection p50/p95/p99 latency.
- Measure AS load when every request introspects vs. when cached.
- Simulate AS timeouts, DNS failures, TLS errors, and network partitions.
- Simulate delayed, dropped, duplicated, or out-of-order revocation events.
- Test multiple nodes handling the same token immediately after revocation.
- Measure elapsed time from revocation API response to the last moment a resource server accepts the token.
- Test cache eviction, node restarts, and post-deploy warm-up.
- Confirm no raw tokens appear in logs, traces, metric labels, or crash dumps.

## 19. Operational Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Introspection request rate | State-checking load on AS |
| Introspection latency p95/p99 | Latency added to request path |
| Introspection error/timeout rate | AS and network availability |
| Active cache hit ratio | Round-trip reduction and cache reliance |
| Revocation propagation lag | Time from revoke until nodes update |
| Revoked-token acceptance count | Requests accepted with already-revoked tokens |
| JWT validation failure by reason | Surfaces `iss`, `aud`, `exp`, `typ`, `kid`, signature errors |
| Denylist lookup latency/error | Cost and availability of JWT revocation state |
| Refresh token reuse detections | Signal of replay or buggy client rotation |
| Legacy-token traffic | Progress toward retiring legacy token format |

Never put raw access tokens, refresh tokens, `jti`, or subjects directly into metric labels. For investigative correlation, use protected reference IDs or digests with bounded retention.

## 20. Common Migration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Migrating reference tokens to JWTs without revocation controls | Revoked tokens accepted until `exp` | Choose TTL, denylist, introspection, or session check per SLO |
| Assuming RFC 7009 auto-broadcasts revocations to all APIs | Resource servers unaware of new state | Use introspection, invalidation events, or shared state |
| Caching introspection too long | Revoked tokens remain accepted | Bound TTL and support invalidation |
| Assuming JWTs cannot be introspected | Misses centralized state-check option | JWTs can be introspected if AS supports it and policy requires |
| Revoking only the refresh token | Already-issued JWT access tokens remain valid | Revoke grant's access tokens per policy or use state check/TTL |
| Adding `jti` without storing/querying state | `jti` alone creates no revocation capability | Implement an actual denylist or state store |
| Partially synced denylist | Some regions keep accepting tokens | Test consistency, event delivery, and reconciliation |
| Token exchange without linking input/output tokens | Child token stays valid after parent revoked | Design explicit lineage and propagation |
| Treating introspection timeouts as active | Requests allowed when state is unknown | Explicit fail policy, normally fail-closed for sensitive resources |
| Dual validation by trying every parser | Creates downgrade paths and profile drift | Route by config/token profile; reject unknown |
| Sharing one TTL across all APIs | Sensitive APIs get overly long risk windows | Per-resource SLOs and policies |
| Logging tokens for debugging | Exposes bearer credentials | Redact tokens and use correlation IDs |
| Testing only on a single node | Misses propagation lag | Test multi-node and multi-region |

## 21. Rollback and Incident Response Plan

Before switching production, define how to roll back without resurrecting revoked tokens.

A rollback plan must:

1. Identify safe rollback versions for issuers and resource servers.
2. Retain state checks for unexpired legacy tokens.
3. Never reactivate revoked refresh tokens or grants.
4. Never restore algorithms, keys, or token profiles retired due to security incidents.
5. Track which tokens were issued by format, issuer, audience, and time window.
6. Support bulk revocation by grant/session or `jti` if a leak occurs.
7. Verify caches, event consumers, and denylists after rollback.

If reference tokens or JWTs are compromised, revoke tokens/grants per investigation scope, invalidate associated refresh tokens, evaluate output tokens from token exchange, and audit requests served during the risk window.

Do not rely solely on rotating signing keys to fix every JWT incident. Where resource servers verify offline, rotating keys invalidates all tokens signed by the old key and can cause major outages; distinguish token compromise from signing-key compromise and state-propagation failure.

## 22. Decision and Deployment Checklist

- [ ] Identify what tokens are issued: reference tokens, JWTs, or both.
- [ ] Identify whether each resource server checks state online or locally.
- [ ] Define revocation SLOs per resource type and event.
- [ ] Measure current propagation delays, cache TTLs, and node event delivery times.
- [ ] Define whether revocation targets one token, a session, a grant, or an entire account.
- [ ] Define the relationship among access token, refresh token, and grant.
- [ ] If using JWT, lock down profile, `typ`, `iss`, `aud`, `exp`, `jti`, algorithms, and JWKS.
- [ ] If using reference tokens, secure the introspection endpoint, token store, and caches.
- [ ] If using a JWT denylist, key by issuer and `jti`, retaining entries past `exp`.
- [ ] If using session/version claims, define the state source and synchronization.
- [ ] Define fail policies when AS, denylist, or event bus is unavailable.
- [ ] If using token exchange, design lineage and revocation propagation for output tokens.
- [ ] Test dual-format handling and reject unidentified profiles.
- [ ] Test multi-node, multi-region, stale caches, and lost/duplicated events.
- [ ] Monitor revoked-token acceptance and propagation lag.
- [ ] Maintain a rollback plan that never reactivates revoked tokens/grants.
- [ ] Purge legacy data and keys once old tokens expire and retention permits.

## 23. Decision Flow Based on Revocation Requirements

~~~mermaid
flowchart TD
    A[Define revocation SLO] --> B{Need near-real-time rejection?}
    B -- Yes --> C{Can depend on online AS or state service?}
    C -- Yes --> D[Reference token + short or no introspection cache]
    C -- No --> E[JWT + consistent state check/denylist/event invalidation]
    B -- No --> F{Accept window up to exp?}
    F -- Yes --> G[Appropriate JWT TTL + revoke refresh/grant]
    F -- No --> H[JWT + introspection or session/grant check]
    D --> I[Measure propagation and fail policy]
    E --> I
    G --> I
    H --> I
    I --> J[Test revoke, outages, caches, and multi-region]
    J --> K{Meets SLO?}
    K -- No --> L[Adjust TTL, cache, state lookup, or architecture]
    L --> I
    K -- Yes --> M[Migrate per client/resource]
~~~

## 24. Migration Flow via Token Exchange

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / STS Client
    participant AS as Authorization Server
    participant R as Backend Resource
    C->>G: Request with reference token
    G->>AS: Introspect subject token
    AS-->>G: active=true, scope, aud, exp
    G->>AS: Token Exchange (subject_token)
    AS->>AS: Validate policy and issue target token
    AS-->>G: Narrow-audience JWT
    G->>R: Request with JWT
    R->>R: Verify signature, iss, aud, exp, typ
    Note over AS,R: Revoking input token does not automatically revoke output JWT
    AS-->>R: Revoke state/event or introspection when policy requires
    R->>R: Check lineage/session before sensitive action
~~~

This diagram illustrates one deployment option. Revocation event channels and how backends check lineage are deployment-specific decisions; RFC 8693 does not define them natively.

## 25. Principles to Remember

1. Reference tokens and JWTs are two access token representations; effective revocability depends on how resource servers check state.
2. Reference tokens with introspection let the AS decide `active` status from live state, though caches and propagation still create a stale window.
3. Locally verified JWTs optimize latency and distribution, yet signatures cannot reveal post-issuance revocation.
4. RFC 7009 is the protocol for clients asking the AS to revoke; RFC 7662 is the protocol for resource servers querying status.
5. Revoking a refresh token prevents new issuance; already-issued access tokens require separate policy handling.
6. Short TTLs bound the risk window; they are not an immediate revocation mechanism.
7. `jti` only identifies a token; a denylist or state lookup is what enables pre-`exp` rejection.
8. Session/grant versions and invalidation events still require shared state, consistency, retries, and reconciliation.
9. JWTs can be introspected; reference tokens can be cached. Never infer semantics from format alone.
10. Token exchange creates no automatic revocation link between subject token and output token; deployments must design lineage if needed.
11. Sender constraints reduce replay of stolen tokens but do not replace revocation.
12. Choose models based on SLO, resource sensitivity, latency, availability, and operational capability; hybrid models are valid.

### Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, grants, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer access tokens to protected resources.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and handling related tokens/grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status, introspection metadata, endpoint protection, and caching trade-offs.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, `typ`, claims, and validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constrained access tokens, audience restrictions, and refresh token rotation.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject token, actor token, token exchange, and limits on linking/revocation propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying resource/audience for access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender constraint via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): application-layer proof-of-possession sender constraint.

**Conclusion:** Select the token format after determining the revocation window each resource must meet. Reference tokens with introspection fit when central state must be checked continuously; locally verified JWTs fit when a bounded validity window or supplemental state mechanism is acceptable. When migrating or using token exchange, preserve links among tokens, sessions, and grants so revocation events are never lost across the format boundary.
