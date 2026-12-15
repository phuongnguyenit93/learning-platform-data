# Access Token Revocation

## Learning Objectives

Module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** examines the trust model and lifecycle of security tokens, distinguishing **JWT/opaque tokens** and **access/refresh tokens** in OAuth 2.0/OIDC authentication and authorization; verifying claims, scope, audience, issuance, storage, revocation, and preventing token theft or replay. In the **Revocation** chapter, **"Access Token Revocation"** dives deep into a critical operational decision: **how do we make a Resource Server (RS) stop accepting an access token before its natural expiration time arrives?**

After this lesson, you will be able to:

- Distinguish **access token revocation**, expiration, refresh token revocation, consent/grant revocation, logout, and API permission changes.
- Explain why **revoking at the Authorization Server (AS)** is not enough if the **Resource Server** still accepts tokens via the old verification path.
- Properly use the **RFC 7009 Token Revocation Endpoint**: POST `token`, `token_type_hint=access_token`, client authentication/binding, `200 OK` responses even for unrecognized tokens, and proper error handling.
- Design revocation for **opaque access tokens with introspection** (RFC 7662) and **offline-verified JWT access tokens**, understanding options: token-ID denylist, grant version/check, cutoff timestamp, synchronous introspection/check, event propagation, or short AT TTLs.
- Evaluate the **remaining token usability window** under caching, clock skew, event lag, multiple RSs, network partitions, and in-flight API requests.
- Understand why revoking one AT **does not automatically** revoke the refresh token or entire grant; distinguish **a single token**, **a session**, **an entire client grant**, and **a compromised account**.
- Write Java/Spring-style pseudocode for a revoke endpoint, RS token validator, revocation store, auditing, and race/fail-closed testing.
- Build policies for user communication, state observability, replay prevention, permission management, and minimizing token leakage in logs.

> **Core Principle:** **A token is only truly revoked for an API when that API knows about and enforces the revocation state.** The AS can mark it `REVOKED`, but an RS that only verifies JWT signature, `iss`, `aud`, and `exp` without checking revocation state can still accept the token **until expiration**.

## 1. What Is an Access Token and Why Revoke It Early?

An OAuth **access token (AT)** is a credential a client presents to a **Resource Server** to access protected resources. The AS issues the AT according to the grant and policy; the AT is bound to a resource/audience, scope, subject or client, expiration, and other conditions. The RS verifies the token and then applies authorization per operation/object.

### Two Common Formats

| Characteristic | Opaque Access Token | JWT Access Token |
| --- | --- | --- |
| Appearance | Reference string with no self-decoded claims useful to client/RS. | Structured token, typically a JWS containing claims like `iss`, `aud`, `exp`, `scope`. |
| Verification method | RS typically calls AS introspection (RFC 7662) or queries trusted token state. | RS can verify signature/claims offline using the issuer's keys. |
| Early revocation | AS changes token state to inactive; RS must receive the new state, accounting for caching. | The JWT signature **does not change** after revocation; requires additional denylist/grant version/introspection state, or waiting for `exp`. |
| Strengths | Enables near-real-time centralized state control. | Fast RS verification with low AS dependency during API calls. |
| Trade-offs | Introspection incurs latency/availability/caching concerns. | Revoking an individual token before expiry requires design beyond JWS verification. |

**JWTs are not inherently "irrevocable."** They are **hard to revoke instantaneously when verified strictly offline**. A JWT-based system can still enforce revocation at the RS if paired with an appropriate protocol/cache/storage layer.

### Reasons to Revoke an Access Token

1. **Token exposure detected:** an access token appears in logs, browser storage, or tickets, or is sent to the wrong recipient.
2. **User or admin terminates a session/device:** policy requires tokens from that session to stop working.
3. **Client compromised:** keys/secrets/runtime are hijacked, requiring issued tokens to be blocked.
4. **Consent or authorization grant revoked:** the user withdraws the app's permission to access the API; old ATs must be handled.
5. **Permission, tenant, role, or account status change:** claims/rights embedded in the AT no longer reflect current policy.
6. **Anomalous activity detected:** token reuse, bearer token theft, sender-constraint violation, or suspected replay.

**Revoking an access token does not erase data previously returned to the client.** It aims to block **subsequent requests**, and may still have limits regarding requests already accepted by the API prior to revocation.

## 2. How Revocation Differs from Expiration, Logout, and Grant Revocation

| Concept | Primary Action | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Natural AT expiration** | RS rejects from `exp` onward per validator/clock policy. | RT, user session, or consent also expiring. |
| **Revoke one AT** | That specific token is no longer accepted by RSs per the revocation mechanism. | The client cannot use a valid RT to obtain a **new AT**. |
| **Revoke refresh token/family** | AS blocks issuing new ATs via that RT/family. | Previously issued ATs are immediately rejected by all RSs. |
| **Revoke authorization grant/consent** | AS withdraws the underlying authorization, issuing no new tokens from that grant. | Already-issued ATs expire instantly if RSs trust JWTs strictly offline. |
| **RP/app logout** | Ends the application session, local cookies/tokens per policy. | AS grants, RTs on other devices, or OP SSO sessions are revoked. |
| **OP/SSO logout (OIDC)** | Ends the login session at the OP per logout profile. | All issued ATs become invalid immediately at APIs. |
| **Scope/role/ACL change** | Business authorization policy changes. | Old scopes inside a JWT automatically update. |
| **Signing key rotation** | Replaces trust material used to verify JWTs. | Only one targeted token is invalidated without affecting others. |

### Example: Revoking an AT While the RT Remains Active

```text
User: user-42
Client: sales-portal
Access token AT1: exp 10:15
Refresh token RT1: authorized to refresh under grant G1

10:02  AS/RS marks AT1 revoked
10:03  Client sends AT1 to Orders -> revocation-aware RS rejects
10:04  Client sends RT1 to AS /token
10:04  If G1/RT1 is still active, AS may issue AT2.
```

**Conclusion:** to **completely cut off a client's access**, revoking only AT1 may **not be enough**. Choose the right scope: revoke a specific AT, all ATs in a session, a refresh family, a grant, or all grants for a client/user per policy. Conversely, if the goal is to eliminate one leaked AT without breaking other valid sessions, **do not over-revoke** unnecessarily.

### Revocation Decision Matrix

| Situation | Scope to Consider | Why? |
| --- | --- | --- |
| AT1 accidentally leaked in a trace/log, RT remained secret. | Revoke AT1 immediately; evaluate rotating RT or revoking the family based on compromise level. | Blocks the exposed bearer credential while limiting disruption. |
| RT leaked or reused after rotation. | Revoke family/grant per policy; address all related ATs. | Attacker can mint new ATs if the RT remains valid. |
| User selects "Disconnect App X." | Revoke App X's grant/consent and RT families; invalidate related ATs. | Ensures X cannot simply request a new AT. |
| Role downgraded admin → read. | Block ATs carrying old privileges or check dynamic grant version/ACL. | Old JWT claims do not lose privileges automatically. |
| A session on one device is hijacked. | Revoke that session's AT/RT family; consider locking other sessions based on risk. | Isolates the compromised device, avoiding broad logouts if unnecessary. |
| Issuer private key compromised. | Execute trust/key rotation incident response; evaluate all tokens signed by the key. | Not normal token-level revocation; large blast radius. |

## 3. Access Token Lifecycle and Where Revocation Fits

```mermaid
flowchart TD
    A["Valid authorization grant<br/>AS issues AT"] --> B["AT ACTIVE"]
    B --> C{"RS receives API request"}
    C --> D["Check token type,<br/>iss, aud, signature/introspection, time"]
    D --> E{"Token revoked<br/>per RS policy?"}
    E -- Yes --> X["401 invalid_token<br/>do not return resource"]
    E -- No --> F{"Scope + object policy<br/>authorized?"}
    F -- No --> Y["403 insufficient_scope<br/>or 403/404 object policy"]
    F -- Yes --> G["Allow request"]
    B -->|"AS/user/admin revoke"| R["AT REVOKED at source of truth"]
    R --> P["RS receives state via<br/>introspection/denylist/event/check"]
    P --> E
    B -->|"Reaches exp"| Z["AT EXPIRED"]
    Z --> X
```

**State-based revocation can be asynchronous.** If the AS transitions an AT to REVOKED but the RS has not received the update (or is serving cached `active=true`), the RS may still take the ACTIVE branch. This is the **revocation propagation lag window** that must be quantified and controlled.

### Required Invariants

- A token marked revoked **must never revert to ACTIVE** due to retries or out-of-order events.
- The RS must verify **revocation state before permitting operations** per the API contract, rather than trusting `exp` alone.
- A revocation notice sent to the AS **must not be treated as proof** that RSs have updated state without an ack/consistency mechanism.
- **Do not equate unknown/unavailable with active** in architectures requiring strict revocation checks.
- When revoking an entire grant, the AS must also block **issuing new tokens** under that grant; that differs from revoking a single AT.
- Revoking an AT does not delete already downloaded data or roll back all in-flight requests.

## 4. RFC 7009 — OAuth 2.0 Token Revocation Endpoint

**RFC 7009** standardizes the endpoint for an OAuth client to notify the AS that an issued token is no longer needed. From this lesson's perspective, the focus is a **revocation request containing an access token** and its propagation effects.

### 4.1. HTTP Request to Revoke an Access Token

Example confidential client using `client_secret_basic` client authentication registered with the AS:

```http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<access-token-to-revoke>&token_type_hint=access_token
```

Explanation:

- **`token`** is the token to revoke; must be in the **POST body**, never put raw tokens in URL query parameters.
- **`token_type_hint=access_token`** is a lookup optimization hint. **It does not verify the token type**, and the AS must not trust a different token type merely because the client declared it.
- The client must use the **trusted AS's HTTPS endpoint**. Never send tokens to URLs chosen arbitrarily from resources, callbacks, emails, or unverified request parameters.
- **Confidential clients** must perform registered client authentication. **Public clients** have no hideable shared secret in SPAs/mobile apps; the AS applies appropriate client identification/binding rules.
- The AS must verify the token belongs to the client authorized to request revocation per standard/policy; do not let client A revoke client B's tokens via guessable IDs.
- **Never put raw tokens, client secrets, `Authorization` headers, token responses, or cookies** into logs/APM/tickets.

**The `/oauth2/revoke` endpoint path is only an example**; the actual path depends on the AS. With OAuth metadata/discovery, the client must use the trusted configured endpoint provided by the issuer.

### 4.2. A `200 OK` Response Does Not Prove the Token Ever Existed

When processed successfully, the AS returns:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Under RFC 7009, the AS also returns **`200 OK` with an empty body for invalid or unrecognized tokens**, preventing the endpoint from becoming an **oracle confirming whether a token exists**.

This has two consequences:

1. **The client must not use a 200 response to conclude** the token was actually ever active or belonged to a particular user.
2. **Do not use 200 to claim every RS has blocked the token immediately.** AS acceptance of revocation differs from every API having updated its cache/state.

### 4.3. Is the AS Required to Support Access Token Revocation?

RFC 7009 sets these requirements:

- AS **MUST support revocation of refresh tokens**.
- AS **SHOULD support revocation of access tokens**.

Therefore, clients must verify **AS capabilities and contract** instead of assuming every server can revoke ATs. If the AS does not support that token type, RFC 7009 defines the `unsupported_token_type` error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"unsupported_token_type"}
```

Upon receiving this error, the client must not "pretend the AT was blocked"; it must handle it using alternative controls: revoking the grant/RT when appropriate, relying on short AT TTLs, or configuring revocation-aware RSs.

### 4.4. Does Revoking an AT Automatically Revoke the RT?

**There is no default rule that revoking an AT = revoking the entire grant.** RFC 7009 permits the AS to affect related tokens and grants per policy; when an access token is revoked, the AS **MAY** also revoke the related refresh token. When an RT is revoked, the AS should invalidate ATs bound to the same grant if the AS supports AT revocation per the RFC.

Thus, distinguish carefully:

```text
Revoke AT1:
  AT1 -> revoked
  RT1 -> may remain active depending on AS policy
  AT2 -> may remain active

Revoke RT1:
  RT1 -> revoked
  AT1/AT2 -> depends on AS policy / AT revocation support

Revoke Grant G1:
  AS stops issuance from G1
  RT families of G1 -> revoked per policy
  ATs under G1 -> handled per RS revocation contract
```

**Do not build a "completely disconnect app" feature using a single AT revoke command** if the AS still holds an RT or grant capable of minting new tokens.

### 4.5. Operational Errors and Retryability

| Outcome | Meaning | What Client Should Do |
| --- | --- | --- |
| `200 OK`, empty body. | AS processed the revocation request per RFC without disclosing token existence. | Update local state appropriately; monitor propagation if needed. |
| `unsupported_token_type`. | AS does not support revoking the presented token type. | Do not report immediate revocation; use other controls per policy. |
| `invalid_client` or client auth failure. | Client was not authenticated properly. | Do not retry by dropping client auth; fix registration/credentials. |
| HTTP `503`/network failure. | Uncertain whether AS processed the request. | Retry with backoff/idempotency; do not claim revocation is confirmed. |
| Token was already revoked. | Resending the token does not restore ACTIVE state. | Handle idempotently; do not mint new tokens on your own. |

Errors at the **Token Revocation Endpoint** differ from `invalid_token` at an RS or `invalid_grant` at the AS token endpoint. Never return raw tokens, personal claims, or issuer/private key details in error messages.

## 5. Revoking Opaque Access Tokens via Centralized State

With an **opaque access token**, clients and RSs cannot directly infer claims from the token string. A common approach is for the RS to send the token to the AS's **RFC 7662 Token Introspection Endpoint** to check whether the token is still active and retrieve necessary metadata.

### 5.1. Introspection Before Revocation

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <trusted-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Example valid response:

```json
{
  "active": true,
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "client_id": "sales-portal",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

**`active=true` does not mean the user is allowed to operate on every order.** The RS must still check the audience intended for its API, scope/action, subject/client/tenant, and object permissions, while validating the AS response over a trusted channel. A token intended for Billing API must never be accepted at Orders API merely because introspection says active.

### 5.2. After Revocation

The AS updates the token state from `ACTIVE` to `REVOKED` in the trusted store, or marks the related grant/token invalid:

```json
{
  "active": false
}
```

Under RFC 7662, a token that is inactive or cannot be disclosed to the introspecting RS may be answered with `active=false` without stating a reason. **Do not return detailed claims for an inactive token** just to "aid debugging," as that can expose subject, client, scopes, or revocation source.

An AS may use a **token reference hash/HMAC** for lookup rather than storing raw bearer tokens in the database or audit logs. The state store must support TTL/expiry and revocation updates consistent with issuer/client binding.

### 5.3. Caching `active=true` Creates "Revocation Lag"

Suppose:

```text
10:00:00  RS introspects AT1 -> active=true
10:00:00  RS caches result for 300 seconds
10:01:00  AS revokes AT1
10:02:00  Client resends AT1
10:02:00  RS uses cached active=true -> may still let it through
10:05:00  Cache expires; RS introspects again -> active=false
```

If the product requires **near-real-time** revocation, a 300-second cache is far too wide unless paired with **invalidation events** or special API policies. Choose the introspection TTL based on the **revocation SLA**, not solely to reduce AS load.

### 5.4. Opaque Token Verification Variants

| Verification Method | Benefit | Risk/Condition |
| --- | --- | --- |
| RS introspects on **every request**. | State stays closest to AS. | Adds latency, load, and AS availability dependency; needs timeouts, rate limits. |
| RS introspects with **short cache**. | Reduces load while bounding staleness window. | Maximum lag depends on TTL and consistency. |
| AS emits **revocation events** for RS cache eviction. | Can narrow the lag window. | Event lag/loss, offline consumers; still needs TTL/reconciliation. |
| RS uses a **shared token status store**. | Can check directly by ref. | Needs trust boundary, access control, versioning, and HA. |
| Gateway introspects on behalf of RS. | Centralizes verification policy. | API must trust gateway has bypass protection; object-level auth stays at RS. |

**Introspection is not a public token-debug endpoint.** The AS must authenticate/authorize the introspecting RS party, limit metadata disclosure, prevent SSRF, and avoid becoming an oracle for arbitrary bearer tokens.

## 6. Revoking JWT Access Tokens Before `exp`

JWT access tokens are commonly JWS tokens whose signatures are verified offline by the RS. If the AS revokes in its database without the RS querying state, the token signature remains valid. That is a property of **signature-based verification**, not a hash/signature bug.

**Illustrative** payload following an internal API profile:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "sales-portal",
  "scope": "orders:read orders:write",
  "jti": "at-7db2d28c",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "grant_ref": "grant-5a31",
  "grant_version": 3
}
```

`grant_ref` and `grant_version` are **organization-defined extension claims**, not mandated by JWT RFC 7519 or JWT Access Token Profile RFC 9068. `jti` can serve as a token identifier **when the AS token profile actually issues it**; uniqueness and namespacing must be enforced.

### 6.1. Denylist by `jti` or Token Reference

Idea:

1. The AS/Revocation Service verifies the caller is authorized to revoke the AT.
2. From a recognized token, extract a **safe token ID/ref** and trusted `exp` timestamp from verified token state/claims.
3. Write a denylist entry like `(issuer, token_id) → REVOKED`, with a TTL covering remaining token validity plus clock skew.
4. After standard JWT verification, the RS must **look up the denylist** before permitting the API call.
5. Prevent a `REVOKED` entry from being dropped early by out-of-policy eviction or overwritten with `ACTIVE` by stale events.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant D as Revocation Store
    participant RS as Orders API
    C->>AS: POST /revoke token=AT1
    AS->>AS: Verify token + client binding
    AS->>D: Mark (iss,jti) revoked until exp+skew
    D-->>AS: Commit
    AS-->>C: 200 OK
    C->>RS: GET /orders + AT1
    RS->>RS: Verify signature, iss, aud, exp, type
    RS->>D: Check (iss,jti) revoked?
    D-->>RS: REVOKED
    RS-->>C: 401 invalid_token
```

**Design considerations:**

- `jti` must be **collision-resistant/unique within an issuer**, and the RS must look up by **issuer + token ID**, not just `jti`, which could collide across multiple ASs.
- The token must be verified before trusting the `jti` claim for lookup; do not accept an arbitrary client-supplied ID token to write into the denylist.
- The denylist entry must persist **at least through the entire window the AT could still be accepted**, accounting for clock skew and RS caching; afterward it can be cleaned up.
- If the AT lacks `jti`, design a **token fingerprint** or trusted token reference. An HMAC over the raw token with a properly managed key avoids storing raw bearer tokens; AS and RS must agree on computation and manage key rotation.
- The denylist can become a **hotspot/single point of failure** under high traffic; plan caching, HA, latency budgets, and fail-closed policies.

**Do not hash `sub` alone** to revoke a specific token, as that would accidentally block the entire user. Revoking an entire user/session is a **broader policy type** that must be explicitly named.

### 6.2. Revoking by Grant ID/Version

If the AT belongs to grant G1, the RS can verify that the grant is still ACTIVE and the token's version matches:

```text
Token AT1:
  grant_ref = G1
  grant_version = 3

AS:
  Grant G1 = REVOKED, version = 4

RS:
  verify AT1 signature/aud/exp PASS
  check G1 status/version FAIL
  -> reject AT1
```

**Advantage:** invalidates multiple ATs under the same grant without listing every `jti`. **Disadvantage:** cannot revoke a **single AT** while keeping other ATs alive if the RS only knows grant state; requires transaction consistency, versioning, and policy propagation.

If a user only withdraws `orders:write` scope while retaining read permission, incrementing `grant_version` and issuing a new `orders:read` token under the re-evaluated grant can be an option; old ATs carrying `orders:write` must be rejected by the RS via version mismatch.

### 6.3. Cutoff Timestamp / "Tokens Issued Before"

Some systems store `not_valid_before` or `tokens_valid_after` per subject, client, session, or grant:

```text
revoke_all_tokens_for_session_at = 10:03:00 UTC

Token:
  iat = 09:59:00 -> reject if before cutoff
  iat = 10:04:00 -> may continue if grant/other policies PASS
```

This is a **broad revocation** mechanism, not single-token revocation. Limitations:

- `iat` has second-level granularity and may equal the cutoff; clear boundary rules are needed to avoid letting old tokens slip through or falsely blocking new ones.
- The RS must receive/update the cutoff; **clock skew** and issuance races must be handled.
- Relying on `iat` from an **unverified** JWT violates the trust boundary.
- If the client still has a valid RT/grant, it can mint new ATs after the cutoff; preventing this requires handling the grant/RT.
- A user-level cutoff may disconnect all of the user's clients—broader than revoking one AT.

### 6.4. Short-TTL JWT Access Tokens

Another strategy is **no dynamic revocation check**, instead issuing very short-lived ATs and tightly managing RTs:

```text
AT issued 10:00, exp 10:05
AT revoked in AS at 10:01
Offline RS JWT validator may still accept AT until 10:05
Maximum remaining exposure ≈ under 4 minutes + related skew/delay.
```

Advantages: simple, high performance, RS works while AS is offline. Disadvantage: **no instant per-token revocation**. This is only valid if business/security explicitly accepts **bounded exposure**; financial operations, highly sensitive data, or compromised accounts may demand faster blocking.

### 6.5. Why Not "Revoke a JWT by Deleting the Signing Key"?

If a signing key serves millions of JWTs, removing it from the JWKS or distrusting it can render **millions of tokens unverifiable**, not just one exposed token. Key rotation is for key management and **trust-material** compromise response; it is not a practical tool for per-token revocation.

Changing keys must also account for **JWKS caching** at the RS, token `kid`s, rollover, and propagation time of the new key; do not misuse it as a guaranteed path to immediate revocation.

## 7. Choosing a Revocation Architecture Based on SLA

No single strategy fits every application. Define a **Revocation Service Level Objective (SLO)** based on risk and operational capability before choosing caching/token formats.

| Architecture | Ability to Block Issued ATs | Latency/Dependencies | Best Suited For |
| --- | --- | --- | --- |
| **Offline JWT + short TTL** | After `exp`; does not block immediately on a simple revoke event. | Independent RS, low latency. | APIs accepting a short exposure window. |
| **JWT + per-token denylist** | Can block quickly once the denylist is visible to RS. | Lookup/cache/events; requires HA. | Revoking specific exposed tokens. |
| **JWT + grant-version check** | Blocks multiple ATs belonging to a revoked grant/session. | Lookup/version propagation. | Device logout, client grant revocation, role changes. |
| **Opaque + per-request introspection** | Closest to AS state without stale caching. | Extra request and AS/RS connectivity dependency. | APIs requiring dynamic control. |
| **Opaque + short introspection cache** | Blocks after at most the defined cache TTL/event lag. | Optimizes performance but has a stale window. | Balancing risk and throughput. |
| **Event invalidation + periodic reconciliation** | Can shrink latency, does not automatically create strong consistency. | Bus, consumer lag, duplicates/out-of-order. | Distributed multi-RS architectures. |
| **Hybrid: denylist/grant state + short AT TTL** | Defense in depth, mitigates event loss. | Operational and testing complexity. | High risk / explicit SLA requirements. |

### Example Selections by Risk Level

- **Low-sensitivity internal dashboard:** 5-minute AT, RT rotation, and a documented policy that revocation can lag up to the remaining TTL; communicate limits clearly.
- **Customer-data editing API:** JWT + grant revocation check, very short caching, combined with object policies and controlled logging.
- **Financial transaction approval API:** strict introspection/grant checks or permission invariance right before business commit; fail closed when unable to verify.
- **Public SPA:** short AT, XSS protection, RT replay protection; never treat clearing `localStorage` as AS-side revocation.

**These durations are architectural examples**, not mandatory TTL/SLA values in OAuth RFCs.

## 8. When Revocation Takes Effect: Commit, Cache, and In-Flight Requests

Every system should clearly distinguish three timestamps:

1. **`revocation_requested_at`:** client/user/admin submits the request.
2. **`revocation_committed_at`:** AS/token state store durably records REVOKED.
3. **`revocation_enforced_at(resource_server)`:** RS enforces that state, accounting for caches/in-flight requests.

**These three timestamps can differ.** Never use a UI button click timestamp as evidence that RSs have rejected all requests.

### 8.1. "Immediate" Must Be Qualified

Suppose revocation commits at 10:00:00:

```text
Orders API (strict, synchronous check)
  10:00:01 -> sees revoked -> rejects AT

Reports API (caches active=true for 30 seconds)
  10:00:10 -> may still accept AT from stale cache
  10:00:31 -> cache expires or invalidated -> rejects

Offline worker (JWT local only)
  -> may accept AT until exp if no state check exists
```

Thus "immediate revocation" holds only if **all relevant verification points** have matching mechanisms and guarantees. If **bounded staleness** is accepted, define, test, and actually measure that bound.

### 8.2. Requests Authorized Before Revocation

A request may begin processing before the AS commits revocation:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant U as User/Admin
    participant AS as Authorization Server
    C->>RS: POST /payments/approve with AT1
    RS->>RS: Verify AT1 while still ACTIVE
    U->>AS: Revoke AT1 (commit)
    RS->>RS: Continue business processing before commit
    Note over RS: If policy demands blocking even<br/>in-flight operations, add a re-check
    RS-->>C: Outcome per business/consistency policy
```

**Revocation does not automatically roll back business operations already underway.** For sensitive actions, consider **revalidating authorization near the commit point** or stronger transaction/authorization coordination, while acknowledging that in distributed systems "no in-flight request can ever complete" may be unattainable without an explicit consistency contract.

### 8.3. Clock Skew, Token Expiry, and Tombstone TTL

With JWTs, RSs often allow a small clock skew when evaluating `exp`/`nbf`. If a denylist entry is deleted right at `exp` per the AS clock while an RS still accepts the token during a skew window, the token can **resurrect during that window**.

**Design:** retain revoked markers until `exp + allowed_clock_skew + propagation_margin` per policy, then clean up safely. For opaque tokens, state/expiry and cache cleanup need similar handling. Never retain raw tokens indefinitely just to ensure revocation lookups work.

### 8.4. Two APIs with Different Risk Profiles

An access token whose `aud` lists multiple resources (if permitted by the system) could be accepted by both RS A and RS B. If only A applies the denylist while B does not, **the token is not revoked across its full usage scope**.

**Prefer ATs with narrow audiences/resources**, minimal scopes, and consistent RS validators aligned with AS revocation capabilities. When issuing tokens for multiple APIs, identify **every affected Resource Server** rather than updating only a gateway on one route.

## 9. Building a Revocation Store and Token Verification API

An implementation typically consists of at least three components:

1. **Authorization Server/Revocation Service** receiving authenticated revocation requests and durably updating state.
2. **Revocation Store** persisting token identifiers, grant state, or cutoffs as appropriate.
3. **Resource Servers** using the prescribed verification mechanism to detect revoked tokens.

### 9.1. Illustrative Schema for Per-Token Revocation

```json
{
  "issuer": "https://identity.example.com",
  "token_ref": "hmac-ref-95fe02",
  "token_type": "access_token",
  "jti": "at-7db2d28c",
  "client_ref": "sales-portal",
  "grant_ref": "grant-5a31",
  "revoked_at": "2027-02-10T10:00:00Z",
  "token_expires_at": "2027-02-10T10:15:00Z",
  "retain_until": "2027-02-10T10:16:00Z",
  "reason_code": "TOKEN_EXPOSED",
  "state": "REVOKED"
}
```

This schema illustrates the **data model** only, not an OAuth standard. Actual storage may use in-memory + distributed DB, persisted Redis/kvstore, or a token-status table depending on SLOs, availability, and threat model.

**Notes:**

- Use a **trusted token reference** (e.g., `iss` + `jti` on a verified JWT, or an HMAC of an opaque token) rather than the raw bearer token.
- Never extract `jti`/`exp` from an unverified JWT and trust them as AS metadata.
- `reason_code` and actor may be sensitive; apply separate auditing and access control.
- Record TTL must cover the full window the RS might still accept the token, including clock skew.
- Revocation markers only transition **toward invalid**, avoiding races that turn REVOKED back into ACTIVE.
- Per-token revocation differs from grant revocation: the schema must keep **scope explicit** to prevent unintended over-blocking.

### 9.2. Key Namespacing and Issuer Isolation

Two ASs could both issue a JWT with `jti=abc123`. If an RS keys its denylist solely by `jti`, AS A revoking a token could cause AS B's JWT to be rejected or vice versa. Keys should include the **verified issuer** and, where needed, token type, client, or profile:

```text
Revocation key = HMAC(secret, canonical_trusted_issuer || token_kind || token_id)

Avoid:
  revocation_key = jti_without_verified_issuer
```

In this example, canonicalization must preserve the **exact configured issuer identifier**, never arbitrarily normalizing URLs in ambiguous ways. HMAC key lifecycle/rotation and token reference selection must be threat-modeled; raw tokens are bearer credentials and must not serve as widely logged DB keys.

### 9.3. TTL Storage and Garbage Collection

Suppose an AT has `exp=10:15:00Z` and the RS permits up to 60 seconds of clock skew. If the AS stores the revocation marker only until 10:15:00Z, during **10:15:00–10:16:00** the RS may still accept the token under skew while the revocation check has already lost the marker.

The design requires:

```text
revokeMarkerTTL >= max(token_exp - now, 0)
                   + clock_skew_budget
                   + cache/propagation safety margin
```

This is an **illustrative policy formula**; calculate from real timestamps and avoid overflow or negative TTLs. Meanwhile, at the RS, **`exp` remains mandatory**: an absent marker never makes an expired token valid.

### 9.4. Once Revoked, Tokens Must Be Blocked on Every Route

A microservice might rely on a shared gateway to validate ATs, yet internal paths like gRPC, message consumers, scheduled jobs, or admin routes can **bypass the gateway**. Saying "the gateway checked revocation" is insufficient if clients or other services can call the RS directly.

Establish a unified **security boundary**: gateway token verification can reduce duplicate work, but Resource Servers must ensure they cannot be called outside authenticated channels and must still enforce **object-level authorization**. Revoked tokens must also be handled when background jobs store ATs to call downstream APIs.

## 10. Synchronizing Revocation State in Distributed Systems

In a multi-RS system, the AS must push revocation state to enforcement points using **synchronous checks**, **event-driven invalidation**, or a combination.

### 10.1. Transactional Outbox for Events

```mermaid
flowchart LR
    C["Authorized revocation request"] --> AS["AS Revocation Handler"]
    AS --> DB["Token status / Grant Store<br/>commit REVOKED"]
    AS --> OB["Outbox in same transaction"]
    OB --> PUB["Publisher retry/backoff"]
    PUB --> BUS["Authenticated Event Bus"]
    BUS --> A["Orders RS cache"]
    BUS --> B["Billing RS cache"]
    BUS --> G["API Gateway cache"]
    DB --> CHECK["Synchronous revocation check"]
    A --> R1["Requests rejected"]
    B --> R2["Requests rejected"]
```

If the AS commits revoked in the DB but crashes before emitting an event, an **outbox** allows the publisher to recover notifications. Fire-and-forget publishing after commit risks leaving RSs trusting cached ACTIVE state until TTL expiration.

### 10.2. Safe Event Payload

```json
{
  "event_type": "ACCESS_TOKEN_REVOKED",
  "event_id": "evt-9e172",
  "issuer": "https://identity.example.com",
  "token_ref": "hmac-ref-95fe02",
  "grant_ref": "grant-5a31",
  "revocation_version": 6,
  "revoked_at": "2027-02-10T10:00:00Z",
  "expires_at": "2027-02-10T10:15:00Z"
}
```

These fields are an **illustrative system-specific schema**; RFC 7009 does not emit events itself. The event bus must enforce publisher/consumer authentication, read authorization, integrity, transport/storage encryption, and retention. **Never publish raw access tokens or refresh tokens onto a message queue** merely for cache invalidation.

### 10.3. Out-of-Order Events, Duplicates, and Revocation Tombstones

Suppose:

```text
Event 20: Token AT1 REVOKED, version 6
Event 19: Token AT1 ACTIVE,  version 5 (arrives late)
```

The RS must retain version 6 REVOKED; never let an older ACTIVE event overwrite it. A clear rule:

```text
Apply event iff:
  issuer/token_ref belongs to trusted namespace
  event.authentic == true
  event.version > local.version

If newer event is REVOKED:
  write revocation marker/tombstone
  never accept a later ACTIVE event with a lower version.
```

**In practice, there should be no "unrevoke token" event**: a revoked token can only be replaced by a new token via valid issuance/authorization, never by turning an old token ACTIVE again.

### 10.4. Guarding Against Lost Notifications

- **Retries** with backoff, dead-letter queues, and alerts on excessive consumer lag.
- **Periodic reconciliation** between RS caches and AS token/grant state when events may be dropped.
- **Bounded cache TTL** as a second line of defense: a lost event will not keep ACTIVE state alive forever.
- **Outbox retention** long enough for offline consumers to catch up; fall back to snapshot/rebuild beyond that.
- **Monitoring** of commit-to-RS-enforcement lag, requests accepted within the defined window, and introspection errors.
- **Security tests** verifying duplicates/out-of-order delivery, retries, network partitions, and fail-closed behavior.

Event propagation **does not turn an eventually consistent system into strict instant revocation**. APIs demanding strong guarantees still require synchronous checks against an authoritative source or another consistency mechanism.

## 11. Race Conditions: Revoke, Refresh, and Issuance

For individual access tokens, distinguish **issuance before/after revocation** and the **revocation target**:

### 11.1. Revoking Only AT1

```text
T0: RT1/grant G1 still ACTIVE
T1: AT1 becomes REVOKED
T2: Token endpoint receives RT1 and issues new AT2

=> May be right if policy revokes only AT1.
=> Wrong if user thought they completely disconnected the client/grant.
```

**The issue is not necessarily a race**: it may be **wrong scope design**. Clarify **AT-only** vs. **grant-level** revocation before building APIs/UI.

### 11.2. Concurrent Grant Revocation and Refresh

```mermaid
sequenceDiagram
    autonumber
    participant U as User/Admin
    participant S as Grant/Revocation Service
    participant DB as Shared Token+Grant Store
    participant C as OAuth Client
    participant TE as AS Token Endpoint
    par Withdraw grant
        U->>S: Revoke G1
        S->>DB: Atomic ACTIVE -> REVOKED<br/>version + 1
    and Refresh request in-flight
        C->>TE: POST /token refresh_token=RT1
        TE->>DB: Lock/read grant G1 and RT state
    end
    alt Refresh decides after revoke commit
        DB-->>TE: REVOKED
        TE-->>C: invalid_grant
    else AT2 already minted/committed before revoke
        DB-->>TE: Issued token AT2
        TE-->>C: AT2 response or lost response
        Note over DB,TE: AT2 must fall within<br/>RS revocation enforcement scope
    end
```

**Grant-level invariant:** after the REVOKED commit/linearization point, the AS **issues no new ATs from that grant**. A refresh handler that reads ACTIVE from an old cache and commits an AT after revocation is a bug that must be solved via transaction isolation, locking, or optimistic compare-and-swap/version checks.

### 11.3. Concurrent API Requests

An AT revoked while an API request is already executing:

- RS rejected before business logic: no operation executes.
- RS permitted before revocation: the request may be running; depending on consistency needs, recheck before sensitive operations/commits.
- RS had a stale ACTIVE cache: requests may continue to be accepted until cache invalidation within SLA limits.
- RS is an offline JWT validator: without a revocation check, the AT can work until `exp` even if marked REVOKED at the AS.

**Do not return "revoke succeeded" and assume every in-flight transaction was rolled back.** That capability requires separate business process cancellation/transaction policies outside RFC 7009.

## 12. When the Resource Server Cannot Verify State

In a **revocation-aware** architecture, the RS may lose reachability to the AS, datastore, or introspection endpoint. Distinguish:

```text
ACTIVE  = Evidence exists that the token is currently valid.
REVOKED = Evidence exists that the token was invalidated.
UNKNOWN = Unable to verify, e.g. timeout/expired cache.

UNKNOWN does not equal ACTIVE.
```

### 12.1. Risk-Based Fail-Closed Policies

| Policy | When AS/Introspection/Revocation Store Is Unavailable | Trade-Off |
| --- | --- | --- |
| **Strict validation** | Reject request / return appropriate `503` when status evidence is insufficient. | Safer against revoked tokens; reduces availability during infrastructure incidents. |
| **Pre-designed bounded cache fallback** | May use evidence within a tight policy TTL if business accepts the stale window. | Must define max staleness and alerting; never extend indefinitely. |
| **Offline JWT by design** | Verifies signature/`exp` and claims without contacting AS. | High availability; **does not provide instant AT revocation**. |

**Never write an ad-hoc try/catch** that "treats the token as valid if introspection errors out" when security policy mandates revocation checking. That is **fail-open**, turning an AS outage into an attack window using revoked ATs.

### 12.2. Infrastructure Failures Differ from Invalid Tokens

If there is evidence a token is revoked/expired, the RS returns a profile-appropriate authentication failure (typically `401 invalid_token`). If the RS **cannot verify** due to a backend failure, return an appropriate infrastructure error (typically `503 Service Unavailable`), without necessarily telling the client "access token wrong" or triggering an infinite refresh loop.

In a layered system:

- **Gateway** may return 503 because the introspection service is down.
- **API** may return 401 when receiving a token verified as revoked.
- **Client** must distinguish backoff retries on 503 from handling 401 `invalid_token`/reauthorization per policy.

**Do not retry every 401 by refreshing the RT infinitely.** If the grant is revoked, refreshes will fail, and the client must stop or send the user through new authorization when appropriate.

## 13. HTTP Responses at the Resource Server After Revocation

The **RFC 7009** revocation endpoint is completely separate from HTTP APIs where clients present access tokens. When an RS detects an AT is no longer valid, it typically responds according to **RFC 6750 Bearer Token Usage**.

### 13.1. `401 invalid_token` for a Revoked AT

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <revoked-access-token>
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token"}
```

This is an **illustrative** response from a Bearer-protected API. Keep error details neutral: never disclose user IDs, clients, internal revocation reasons, or token references to a caller lacking valid authentication. `WWW-Authenticate` must match the RS's supported syntax/policy; returning an extra JSON body does not replace the required Bearer challenge header.

### 13.2. `403 insufficient_scope` Is Not Revocation

If the token is still **ACTIVE** but lacks the scope for an operation:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Type: application/json

{"error":"insufficient_scope"}
```

`insufficient_scope` is an **authorization failure**, whereas `invalid_token` is a **credential validation failure**. A user may have authenticated cleanly via OIDC with a validly signed AT yet lack `orders:write`. Do not "fix" 403s by injecting scopes into JWT payloads or skipping revocation checks.

### 13.3. `403`/`404` for Object-Level Permissions

If an AT is valid and carries read scope, yet user A attempts to view tenant B's order, the API must enforce separate owner/tenant/ACL/ABAC policies:

```text
AT ACTIVE            = PASS
iss/aud/exp          = PASS
scope orders:read    = PASS
order.tenant         = tenant-B
user.tenant          = tenant-A
object authorization = DENY (403/404 per anti-enumeration policy)
```

**Revocation does not replace object-level authorization.** An unrevoked AT does not grant access to every object matching the scope name.

### 13.4. Backend Revocation Check Unavailable

When the RS cannot verify token state because introspection timed out, it has neither proof of `active=false` nor current proof of `active=true`. Under strict policy, **fail closed** and return an appropriate infrastructure error, typically:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

Do not fake `401 invalid_token` when the verification system itself failed and cause clients to loop requesting new tokens; equally, never serve data when unable to verify. Omit internal details/stack traces from public responses, keeping correlation IDs for operational logs.

### 13.5. Client Behavior After Receiving 401

- If the AT expired, the client can use a **valid RT** at the AS per policy to get a new AT.
- If the AT was revoked individually while the RT/grant remains active, the AS **may** allow refreshing; this should align with the original revocation goal.
- If the grant or RT is revoked, refresh typically fails with `invalid_grant`; the client should stop looping, delete local credentials, and prompt new authorization **if user-initiated and allowed by policy**.
- On 403 `insufficient_scope`, refreshing the AT with the same grant **does not add new scopes**; a step-up/consent flow per AS policy is needed, or the action is denied.
- On 503 due to RS backend error, retry with backoff per policy; never put raw ATs in URLs, analytics, or support tickets.

## 14. Java Pseudocode: Enforcing Revocation and API Verification

The Java examples below illustrate **security boundary logic**; interface/exception names and transaction methods are **pseudocode**, not complete Spring Authorization Server or Spring Security APIs. Production requires standard frameworks, end-to-end tests, transaction isolation, and explicit trust configuration.

### 14.1. AS Revocation Handler

```java
RevocationResult revokeAccessToken(
        RevokeRequest request, AuthenticatedOAuthClient client) {
    requireTrustedRevocationEndpointRequest(request);
    requireClientAuthenticatedAsRegisteredIfApplicable(client);
    requireBoundedFormSizeAndTokenSyntax(request);

    // Do not use token_type_hint as proof of token type.
    TokenReference ref = tokenReferenceService.referenceOf(request.token());

    return transaction.execute(() -> {
        Optional<AccessTokenRecord> maybeToken =
            issuedAccessTokens.lockAndFindByReference(ref);

        if (maybeToken.isEmpty()) {
            // RFC 7009: unrecognized token -> 200, empty body.
            return RevocationResult.successNoBody();
        }

        AccessTokenRecord token = maybeToken.get();
        if (!clientCanRevokeThisToken(client, token)) {
            // Do not disclose whether token exists or which client owns it.
            return safeResponseForUnauthorizedToken(client, token);
        }

        if (token.status() != REVOKED) {
            issuedAccessTokens.markRevoked(
                token.id(), trustedClock.instant());
            revocationOutbox.insertTokenRevoked(
                token.safeReference(), token.issuer(),
                token.expiresAt(), token.revocationVersion() + 1);
            audit.recordSafeTokenRevoked(
                token.safeReference(), client.safeReference());
        }

        // Issue no new tokens; return no token state/subject to caller.
        return RevocationResult.successNoBody();
    });
}
```

**Limitations/Notes:**

- `AuthenticatedOAuthClient` may be an authenticated confidential client or a public client identified/bound per registration; a public client **does not prove secrecy** using `client_id` alone.
- The AS must verify the token was actually **issued by the matching issuer and client registration**. Never accept a seemingly valid JWT signed by another issuer to write arbitrary revocations.
- `safeResponseForUnauthorizedToken` must follow RFC 7009/client authorization policy without **creating a token-existence oracle**.
- For JWT tokens not stored individually as rows, the AS can verify the token against issuer/keys/claims, derive its reference, and write the denylist; enforce proper trust and anti-DoS checks.
- If the client needs to **withdraw consent/grant**, it must call an authorized grant-management API or rely on AS cascade policy; **do not assume** this command blocks RTs automatically.
- The revocation marker and outbox event must commit in the **same transaction** or ensure `200 OK` is never returned until state is durably persisted.

### 14.2. JWT Resource Server Validator

```java
AuthorizationDecision authenticateAndAuthorize(
        HttpRequest request, Order order) {

    String rawToken = bearerTokenResolver.requireSingleToken(request);

    VerifiedAccessToken token = trustedJwtVerifier.verify(
        rawToken,
        allowedIssuers,
        allowedJwsAlgorithms,
        configuredJwksAndKeyPolicy
    );

    requireAudience(token, "api://orders");
    requireAccessTokenPurpose(token);
    requireTimeWindowValid(token);  // exp, nbf, iat if profile requires
    requireScope(token, operationRequiredScope(request));

    // Key must be built only from verified issuer/token identity.
    RevocationDecision status = revocationChecker.check(
        token.issuer(), token.trustedTokenReference(),
        token.grantReferenceIfSupported()
    );

    if (status == RevocationDecision.REVOKED) {
        throw new InvalidTokenException();
    }
    if (status == RevocationDecision.UNKNOWN) {
        throw new VerificationBackendUnavailableException();
    }

    // Passing authentication + revocation is still not enough for a specific order.
    requireTenantAndOwnerPermission(token.subject(), order, request);
    return AuthorizationDecision.allow();
}
```

**Safe ordering:** verify signature, issuer, audience, time, and token kind **before trusting claims** and looking up revocation under the issuer's namespace. If signature or `aud` fails, reject immediately without calling the revocation store. If the RS lacks a trusted `grant_ref` field, **never** read a client-supplied grant ID as a substitute.

### 14.3. Opaque Resource Server Validator

```java
AuthorizationDecision authorizeOpaqueToken(
        String opaqueToken, HttpRequest request) {

    // Connect only to the trusted issuer's introspection endpoint.
    IntrospectionResult result =
        trustedIntrospectionClient.introspect(opaqueToken);

    if (!result.active()) {
        throw new InvalidTokenException();
    }

    // Active introspection does not replace audience, scope, or object policies.
    requireTrustedIssuer(result.issuer());
    requireAudience(result.audiences(), "api://orders");
    requireTimeWindowValid(result);
    requireScope(result.scopes(), operationRequiredScope(request));
    requireObjectPermission(result.subject(), request.resourceId());
    return AuthorizationDecision.allow();
}
```

**Important:** if introspection times out or fails, the SDK must report **UNAVAILABLE/UNKNOWN**, never fabricating `active=true`. If the RS caches introspection, cache lifetime must fit the revocation SLO with proper invalidation/reconciliation.

### 14.4. Spring Security Integration Guidance

In Spring Security Resource Server, the typical approach is:

- Use a standard **JWT decoder** or **opaque token introspector**, configuring the trusted issuer/JWKS/introspection endpoint.
- For JWTs, add a **custom `OAuth2TokenValidator<Jwt>`** or policy layer checking revocation after signature/claims validation; never remove default `iss`/`exp` validators.
- For opaque tokens, use a trusted introspector, handling `active=false` and AS connectivity errors separately.
- Use **BearerTokenAuthenticationEntryPoint** and **BearerTokenAccessDeniedHandler** (or equivalents) to return RFC 6750-compliant 401/403 responses.
- Still enforce **method security** and tenant/owner authorization in controllers/services; an active token does not grant access to all data.

Conceptual configuration example:

```java
// Pseudocode, NOT copy-paste production Spring Security configuration.
JwtDecoder decoder = standardJwtDecoder(trustedIssuer, trustedJwks);
decoder.addValidators(
    standardIssuerAudienceExpiryValidator(),
    customRevocationValidator(revocationChecker)
);

http.oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> jwt.decoder(decoder)));

// Controller/business service:
@PreAuthorize("hasAuthority('SCOPE_orders:write')")
void updateOrder(String orderId, UpdateOrderRequest body) {
    requireOrderBelongsToAuthenticatedTenant(orderId);
    // After token validity passes, enforce object-level policy.
}
```

The snippet above uses a symbolic `addValidators` helper rather than claiming that exact method exists on every `JwtDecoder`. In real code, configure validators via the exact API of your Spring Security version and test validator ordering and semantics.

### 14.5. Common Code Bug: "Valid Signature Means Allow"

```java
// ANTI-PATTERN — UNSAFE when revocation-aware validation is required.
Claims claims = verifyJwtSignatureAndExpiration(accessToken);
if (claims.audience().contains("api://orders")) {
    return allowRequest(); // SKIPS REVOKED status and object policy.
}
```

Fix this by checking token kind, scope, revocation policy, and object/tenant permissions before allowing. **Never roll your own cryptography verifier** when a battle-tested framework validator is available.

## 15. Stolen Tokens: How Do DPoP and mTLS Help?

Bearer access tokens have a fundamental property: **anyone holding the token string can try presenting it** to the API unless additional protection exists. Sender-constrained tokens mitigate the risk of **stealing only a copy of the token string**.

### 15.1. DPoP (RFC 9449)

DPoP can bind an AT to a public key (e.g., `cnf.jkt` per profile). A client calling the RS must send a valid DPoP proof for that request and token. An attacker possessing only the token string **without the private key/valid proof** cannot easily replay the token at the RS.

**However:** DPoP **does not itself revoke tokens**. If the key holder (or an attacker who compromised the runtime/key) can still generate proofs, the token remains usable until the RS learns of revocation or `exp` passes. When the AS revokes, the RS still needs a **denylist/introspection/grant check** per contract.

### 15.2. Mutual TLS (RFC 8705)

With mTLS sender-constrained ATs, the RS verifies the client certificate matches the token binding. This also reduces standalone bearer-copy replay risk, yet **does not replace revocation**: a token may be invalidated by policy/user revocation even while the client certificate remains valid.

### 15.3. Preventing Token Type/Purpose Confusion

| Credential | Where It Is Used | When Revocation Is Needed |
| --- | --- | --- |
| OAuth access token (Bearer/DPoP/mTLS-bound) | Resource Server with matching audience/profile. | AS/RS coordinate token validity handling. |
| OAuth refresh token | AS token endpoint, refresh grant. | AS prevents new issuance; rotation/reuse detection. |
| OIDC ID Token | OIDC client/Relying Party verifying user authentication. | Not used as access token; separate session/logout policy. |
| Authorization code | AS token endpoint, single exchange. | Short code TTL, single-use consumption, client/redirect/PKCE binding. |
| Client assertion (e.g., `private_key_jwt`) | AS client authentication endpoint per profile. | Separate key/credential/client registration lifecycle. |

**Never use a single access-token revocation mechanism to claim all credentials above are revoked.** Each has its own purpose, audience, storage location, and lifecycle policy.

## 16. Security Logging, Auditing, and Privacy

Revocation is a key security event, yet investigations **should not require logging raw access tokens**. A revoked token may still be unexpired at an RS or in a cache; logging it creates another copy ready to be stolen.

### 16.1. Safe Audit Event

```json
{
  "event_type": "ACCESS_TOKEN_REVOKED",
  "event_id": "evt-a91b",
  "correlation_id": "req-d102",
  "issuer": "https://identity.example.com",
  "token_ref": "hmac-ref-95fe02",
  "client_ref": "sales-portal",
  "revocation_scope": "SINGLE_ACCESS_TOKEN",
  "reason_code": "TOKEN_EXPOSED",
  "committed_at": "2027-02-10T10:00:00Z",
  "rs_propagation_policy": "BOUNDED_CACHE",
  "outbox_event_version": 6
}
```

This is an **illustrative internal schema**, not an OAuth/RFC audit schema. `token_ref` must be a **reference unusable as a bearer credential**; if it can look up personal data, enforce access controls and retention. `reason_code` and actor info should only be visible to authorized personnel.

### 16.2. Data That Must Not Enter Broad-Access Logs

| Data | Reason to Restrict | Replace With |
| --- | --- | --- |
| Raw JWT/opaque access token | Bearer credential or sender-constrained credential valuable in other contexts. | Token reference/HMAC or verified namespaced `jti`, access-restricted. |
| Refresh token/family secret | Can mint new access tokens while active. | Family reference and outcome. |
| Raw authorization code/`code_verifier` | Could help an attacker exchange an unconsumed code. | Transaction/correlation ID. |
| Client secret, private key, DPoP signing material | Can impersonate the client or forge proofs. | Client auth method and success/failure category. |
| `Authorization`/`Cookie` headers | Contains credentials/sessions. | Allowed route template and request ID. |
| Query URLs containing tokens or callback codes | Easily swept into gateway/browser analytics. | Log redacted route path, strip query when unnecessary. |
| Emails/full user claims/unneeded PII | Leaks privacy data and widens blast radius. | Controlled subject/tenant reference, appropriate short retention. |

**Redaction is needed across multiple layers:** reverse proxies/gateways, HTTP framework filters, tracing/APM, error reporting, job logs, event buses, support tools, and metric labels. A handler that avoids `logger.info(rawToken)` is still unsafe if a proxy captures request bodies.

### 16.3. Metrics Worth Observing

- **Revocation commits:** count of successful AT revocations by client/issuer/resource class, never using raw tokens as metric labels.
- **Propagation lag:** from AS commit until each RS cache/enforcer receives/applies state, measuring p50/p95/p99 if telemetry allows.
- **Stale authorization acceptance:** count of requests allowed after revoke commit under observable conditions; document instrumentation limits clearly.
- **Introspection cache age/hit/miss:** helps determine how long RSs continue trusting stale `active=true`.
- **Denylist store availability/latency:** if slow/unavailable, API latency or 503s may spike.
- **Revocation endpoint outcomes:** `200`, `unsupported_token_type`, client auth failures, and backend errors, without distinguishing token existence on public channels.
- **Refresh after revoke:** when revoking a grant, rejected refreshes and especially **ATs issued after grant revoke commit** (target: 0).
- **Event backlog/reconciliation:** which RS missed notices, consumer lag, out-of-order events.

### 16.4. Public Clients and the Revocation Endpoint

An SPA/native app may wish to revoke its own AT at logout. However:

- Never put `client_secret` in a JavaScript/mobile bundle and treat it as secret.
- CORS/endpoint accessibility, client identification, and token binding depend on AS policy; do not assume every revocation endpoint accepts direct browser requests.
- With a **BFF**, the confidential backend can revoke tokens server-to-server, clear the token vault, and terminate the session cookie.
- Deleting the AT from browser storage **is only local cleanup**, not a substitute for AS-side revocation if the AT was stolen.

## 17. Real-World Scenarios

### 17.1. Bearer Access Token Leaked via Access Logs

**Incident:** a reverse proxy accidentally logged `Authorization: Bearer AT1`. AT1 targets Orders API with 12 minutes left before `exp`.

**Response:**

1. Scope the token, issuer/audience/client/subject from trusted AS records; **do not copy the token into tickets/chats**.
2. AS revokes AT1, writing the token reference to the denylist or updating opaque token state.
3. Ensure Orders RS **observes the state**; if strict immediacy is needed, perform synchronous checks/acks rather than only writing the AS database.
4. Assess whether RTs/keys/sessions were also exposed to decide on broader revocation.
5. Fix logging configuration, check backups/copies of recorded data, monitor anomalous requests, and notify per policy.

**Limitation:** if Orders only verifies JWTs offline, revoking at the AS does not stop AT1 from working until `exp`. In that case, an emergency revocation-aware enforcement plan or incident risk acceptance is needed.

### 17.2. User Logs Out of One Device

A user uses `sales-portal` on both laptop and phone. They choose **"Log out laptop"**:

- The laptop BFF/mobile session is closed.
- The laptop AT should be revoked per policy; the laptop RT family should be invalidated to **prevent obtaining new ATs**.
- The phone AT/RT can remain active if the user did not select log-out-all and policy does not require broader action.
- If the user selects **"Revoke app access,"** the scope may be the entire grant for that client rather than one device session.

**Do not equate** "local logout" with "revoke every token ever issued to the user."

### 17.3. JWT Holds Admin Scope After User Is Downgraded

Issued AT:

```text
aud: api://orders
scope: orders:read orders:admin
exp: 10:30
```

At 10:05, an admin changes the user's role from admin → read. If the RS only verifies JWT `scope` and `exp`, the user can still exercise admin privileges in the token until 10:30.

**Solution:** block old ATs via denylist/grant version/cutoff, or have the RS **check dynamic business authorization policy** for admin operations. Issue a new AT with only `orders:read` if the grant/user remains valid. A role change does not rewrite an already signed JWT.

### 17.4. Opaque Introspection Cache TTL Is Too Long

The AS revokes an AT at 14:00, yet the RS caches `active=true` for 15 minutes. The user still calls the API successfully at 14:03.

**Analysis:** not because the AS refused to revoke; the RS still trusts its pre-revocation cache. Fix with a shorter TTL matching the SLO, event invalidation/reconciliation, or synchronous introspection/checks for sensitive operations. **Do not simply send more requests to RFC 7009**, as that does not clear RS caches on its own.

### 17.5. API A Calls API B with an Exchanged Token

A client holds AT1 for API A. API A performs **Token Exchange (RFC 8693)** via the AS to obtain AT2 for API B per policy. If AT1 or the underlying grant is revoked, examine:

- Is AT1 rejected at API A?
- Does the AS stop allowing new exchanges based on that grant/source token?
- Is the already-issued unexpired AT2 invalidated at API B via provenance/grant mapping?
- Does API B verify **its own audience** and scope/delegation chain?

Do not assume an RFC 7009 call on AT1 **automatically revokes all exchanged tokens**. Appropriate policies and mapping/state-propagation mechanisms must exist.

### 17.6. User Is Logged In via OIDC, Yet AT Is Revoked

An OIDC RP holds a valid ID Token `aud=portal-bff` and an active user session. The AS/RS just revoked the Orders access token `aud=api://orders`:

- The RP session **may remain active**, because user authentication state differs from OAuth token permissions.
- Orders RS must reject the revoked AT per policy.
- If the grant/RT remains active, the BFF can refresh a new AT if policy permits; if the grant is revoked, it **must not continue** using the old RT.
- Never present the **ID Token** to Orders to bypass `invalid_token`.

### 17.7. Sender-Constrained Token Is Exposed

A DPoP-bound AT is exposed, while the private key is not. An attacker may not be able to use the AT via simple bearer replay. Nevertheless:

- If the threat model requires revocation, AS/RS must still enforce the state.
- Check whether the private key/proof or runtime was also compromised.
- Do not infer DPoP/mTLS **proves a token never needs revocation**; it is an additional risk-reduction layer.

## 18. Access Token Revocation Test Matrix

Test environment setup:

```text
Issuer:           https://identity.example.com
Client A:         sales-portal
Client B:         billing-dashboard
Orders RS:        api://orders
Billing RS:       api://billing
AT1:              Client A JWT access token, 10 minutes left before exp
AT2:              Another Client A JWT AT under the same grant
AT3:              Client A opaque AT
RT1:              Refresh token under the same grant as AT1
Revocation mode:  Per-token denylist for JWT; introspection for opaque
```

| Test Case | Expected Outcome |
| --- | --- |
| RFC 7009 receives valid `token=AT1` from an authorized client. | HTTP `200 OK` empty body; revocation state is durably persisted. |
| RFC 7009 receives an unrecognized token. | HTTP `200 OK` empty body; token existence not disclosed. |
| Client A tries to revoke client B's token. | No effect on B's token/grant; response follows client authorization/security policy without leaking metadata. |
| Confidential client sends wrong credentials. | Revocation endpoint rejects client authentication; no unauthorized revocation occurs. |
| Public client presents self-declared `client_id` to revoke an arbitrary token. | AS checks token/client binding and policy; grants no cross-client power. |
| `token_type_hint=refresh_token` while actual token is AT. | AS does not treat hint as proof of token type; processes correctly per RFC/policy. |
| AS does not support access token revocation. | Returns `unsupported_token_type` per RFC; client does not report revocation took effect. |
| Already REVOKED token is revoked again. | Does not become ACTIVE; processed idempotently per contract. |
| JWT AT1 validly signed, not `exp`, yet `(iss,jti)` is in denylist. | Orders RS rejects with `401 invalid_token`. |
| JWT AT2 not in denylist, grant still ACTIVE. | Not blocked **merely because AT1 was revoked**, if per-token scoped. |
| JWT AT missing `jti` when design relies on `jti`. | Fail closed or use defined token-reference mechanism; do not skip checks arbitrarily. |
| JWT `jti` collides between two issuers. | Revocation namespace includes issuer; no cross-issuer collision. |
| Opaque AT3 before revocation introspects `active=true`. | RS still checks audience, scope, expiry, and object policy. |
| Opaque AT3 after revocation introspects `active=false`. | RS rejects with `401 invalid_token`. |
| RS caches `active=true` with unexpired TTL when AS revokes AT3. | Stale window conforms to policy; invalidation or bounded TTL takes effect. |
| REVOKED event lost, RS cache misses invalidation. | TTL/reconciliation ensures ACTIVE is not kept indefinitely, with alerts. |
| REVOKED event version 6 arrives before ACTIVE version 5. | Consumer does not downgrade state back to ACTIVE. |
| Duplicate REVOKED event delivered. | Consumer is idempotent; does not mistakenly delete other grants/tokens. |
| AS/RS revocation store unavailable in strict mode. | Fail closed with appropriate infrastructure error; never auto-accept token. |
| Denylist entry purged at `exp` while RS allows +60s clock skew. | Test catches potential token resurrection; retain marker past skew. |
| AT1 revoked while RT1 remains active; client refreshes. | Under AT-only policy, may issue new AT; test confirms explicit revocation scope. |
| User revokes grant linking RT1/AT1/AT2. | RT1 cannot issue new ATs; RS rejects related ATs per grant revocation policy. |
| Refresh reads ACTIVE before revoke and tries to issue after revoke commit. | Transaction/version check prevents issuance after commit. |
| RS request allowed before revoke, still in-flight. | Verify recheck/cancellation policy if required by business; do not assume rollback. |
| AT1 with `aud=api://orders` presented to Billing API. | Billing rejects wrong audience even though token is not revoked. |
| AT1 active with read scope, yet updating order requires write scope. | RS returns `403 insufficient_scope`; do not confuse with revocation. |
| AT1 active with sufficient scope, order belongs to another tenant. | Denied by object-level authorization (403/404 policy). |
| Client sends ID Token instead of AT. | RS rejects wrong token kind/audience. |
| DPoP-bound token with invalid proof. | RS rejects sender proof; do not assume grant revoked from bad proof alone. |
| Revocation endpoint/proxy logs raw AT or client secret. | Security test FAILS; end-to-end redaction required. |
| UI claims "disconnected immediately" while offline JWT RS still accepts AT1. | UX/contract test FAILS; fix enforcement or disclose limitations. |

### 18.1. Concurrency and Cache Testing

Set up **controlled barriers** across two tracks:

```text
Barrier A:
  RS1 cached AT1 = ACTIVE
  AS commits AT1 = REVOKED
  RS1 receives request before event propagation
Expected: per strict/bounded-stale contract, never claim instant if still accepted.

Barrier B:
  Refresh handler reads Grant G1 ACTIVE
  Revoke G1 commits REVOKED
  Refresh handler tries to mint AT2
Expected: no new issuance commits based on stale ACTIVE.
```

Tests must involve **multiple AS/RS instances**, not just single-process `synchronized` blocks. Test network partitions, failovers, repeated revocations, event lag, clock skew, and cache eviction.

### 18.2. Test Pseudocode

```java
// Illustrative test doubles, not a standalone compilable JUnit fixture.
@Test
void revokedJwtIsRejectedBeforeExp() {
    revocationService.revoke(accessTokenAt1, authorizedClientA);
    assertApiError(401, "invalid_token", () ->
        ordersApi.getOrders(accessTokenAt1));
}

@Test
void unknownTokenRevocationDoesNotBecomeExistenceOracle() {
    HttpResult result = revokeEndpoint.revoke("unknown-token", clientA);
    assertEquals(200, result.status());
    assertEquals("", result.body());
}

@Test
void singleTokenRevokeDoesNotImplicitlyDeleteAnotherGrant() {
    revocationService.revoke(accessTokenAt1, authorizedClientA);
    assertFalse(revocationStore.isRevoked(accessTokenAt2));
}

@Test
void strictRsFailsClosedOnRevocationBackendOutage() {
    revocationBackend.simulateUnavailable();
    assertApiError(503, "temporarily_unavailable", () ->
        ordersApi.getOrders(accessTokenAt1));
}

@Test
void grantRevokePreventsRefreshTokenIssuance() {
    grants.revoke(grantG1);
    assertOAuthError("invalid_grant", () ->
        tokenEndpoint.refresh(refreshTokenRt1, clientA));
}
```

**Limitations:** the first test **assumes the RS has a denylist/revocation-aware validator**. If the RS only verifies JWTs offline, the expected result is that **the token may still be accepted until `exp`**; tests must reflect the real architecture rather than an idealized model. The third test checks per-token policy only; if the AS policy revokes the token family as well, test expectations shift per contract.

## 19. Self-Check Questions

1. Why can a JWT access token still be accepted by an RS after the AS marks it REVOKED?
2. Which HTTP method does the RFC 7009 Token Revocation Endpoint use, and where is the token placed?
3. Is `token_type_hint=access_token` conclusive proof that the submitted token is an access token?
4. Under RFC 7009, which token type **MUST** an AS support revoking, and which **SHOULD** it support?
5. Why does the revocation endpoint return `200 OK` even for unrecognized tokens?
6. Does revoking AT1 by default make RT1 unusable? When is broader revocation needed?
7. For opaque tokens, what does `active=false` from introspection mean? Is `active=true` enough on its own to view any order?
8. If an RS caches introspection `active=true` for 10 minutes, how is revocation immediacy affected?
9. When using a JWT denylist, why key by `issuer + token ID` rather than `jti` alone?
10. Should a denylist entry be deleted **right at `exp`** if the RS allows clock skew?
11. How does a grant-version check differ from a per-token denylist in its impact on other access tokens?
12. How can a subject-level cutoff timestamp cause disruption beyond a single targeted token?
13. Does DPoP or mTLS automatically invalidate a token when a user withdraws consent?
14. When an RS cannot reach AS introspection in strict mode, why does "unknown" not mean the token is active?
15. How does `401 invalid_token` differ from `403 insufficient_scope`? When should an infrastructure error be returned?
16. Does revoking an access token delete data the client previously downloaded?
17. Why are transactional outboxes and versioning important when an AS serves multiple RSs?
18. Is an API request that passed authorization checks before a revocation commit guaranteed to be canceled?
19. If a refresh handler reads a grant as ACTIVE before a revocation commit and then mints an AT after commit, what bug is that?
20. Why should bulk signing key rotation not be used to revoke an individual access token?

**Suggested Answers:**

1. Because the JWT signature/claims do not change after AS revocation; an offline RS cannot know revocation state without dynamic checks.
2. `POST` to a trusted revocation endpoint, with the token in the `application/x-www-form-urlencoded` **request body**.
3. No. It is a **hint**; the AS must verify the real type.
4. **Refresh token: MUST**; **access token: SHOULD**.
5. Prevents a token-existence oracle; 200 does not prove RSs have updated.
6. No. The AS may keep the RT/grant active; fully cutting off a client requires scoping the grant/RT families and related ATs.
7. Inactive means the token is not considered active for the introspecting RS; active still requires checking issuer, audience, scope, time, and object policy.
8. The RS may serve stale cache for up to the remaining TTL without invalidation, failing immediate revocation.
9. `jti` can collide across issuers; namespacing must rely on the **verified issuer**.
10. No. Keep markers long enough to cover defined clock skew and propagation margins.
11. A per-token denylist blocks **a specific AT**; grant-versioning typically blocks **all ATs under that grant**.
12. A subject-level cutoff can block tokens across multiple clients/sessions, broader than revoking one AT.
13. No. Sender constraints mitigate replay when only the token string is stolen, yet revocation enforcement is still required.
14. Unknown status lacks valid proof; strict policies must fail closed, typically with an infrastructure error.
15. `401` when AT is invalid/revoked; `403` when AT is valid but lacks scope; `503` when verification backend is unavailable per policy.
16. No. Revocation blocks future requests, not data already stored at the client.
17. Outbox reduces the risk of losing events after commit; versioning stops stale ACTIVE events from overwriting newer REVOKED states.
18. No. In-flight requests require business re-checks/cancellation policies if completion after revocation must be prevented.
19. Stale-read issuance race; requires transactions/locking/CAS/version checks at commit.
20. Keys are shared across many JWTs; dropping a key can invalidate massive numbers of other tokens, and RSs still cache JWKS.

## 20. Access Token Revocation Implementation Checklist

### 20.1. Scope Definition

- [ ] Clearly distinguish **revoking one AT**, revoking a session, revoking an RT/family, revoking a grant/consent, and logout.
- [ ] Identify **who may request revocation**: owning client, Resource Owner, admin, or security response service per policy.
- [ ] Identify **all RSs that could accept the AT** via `aud`/resource and where tokens/issuers are trusted.
- [ ] Set a **revocation SLO**: immediate/strict, bounded staleness, or until-expiry; document UX limits.
- [ ] For suspected credential exposure, assess whether **RTs/families, grants, sessions, or client credentials** must be revoked beyond the AT.

### 20.2. Authorization Server / RFC 7009

- [ ] Revocation endpoint uses **HTTPS POST**, `token` in form body, `token_type_hint` treated strictly as a hint.
- [ ] AS supports **refresh token revocation** and supports AT revocation where policy/profile permits; never advertise unsupported capabilities.
- [ ] Client authentication/binding matches registration; public clients do not fake confidentiality with hard-coded secrets.
- [ ] Client A cannot revoke Client B's tokens or out-of-boundary tokens via self-declared IDs.
- [ ] Comply with RFC 7009 empty-body `200 OK` for invalid/unrecognized tokens; avoid existence oracles.
- [ ] Handle `unsupported_token_type`, client auth failures, network/timeouts; never report success before backend commit.
- [ ] Revocation operations are **idempotent**, never turning a REVOKED token back into ACTIVE.
- [ ] When revoking a grant, block refresh/new token issuance post-commit; use transactions/locks/CAS against races.

### 20.3. JWT and Opaque Access Tokens

- [ ] For opaque tokens, RS uses **trusted introspection** and checks `active` along with `aud`, `iss`, scope, time, and object policies.
- [ ] `active=true` introspection caching has a TTL matching the SLO plus invalidation/reconciliation, never kept indefinitely.
- [ ] For JWTs, RS verifies signature/`alg`, issuer, audience, `exp`/`nbf`, token kind, and scope before trusting claims.
- [ ] If JWTs must be revoked before `exp`, implement a **denylist/token ref**, grant version/cutoff, or scoped state check.
- [ ] Denylist keys include issuer namespace and **verified** identifier to avoid cross-issuer collisions.
- [ ] Revocation markers persist past token expiry plus clock skew/cache safety margins so ATs do not "resurrect."
- [ ] Never use mass key rotation to solve per-token revocation unless responding to trust-material compromise.
- [ ] DPoP/mTLS tokens still require revocation state checks when policy dictates; sender constraints do not replace AT revocation.

### 20.4. Resource Server and Consistency

- [ ] RS checks token revocation **on every access path** within the security boundary, including gateway bypasses/internal APIs if any.
- [ ] Event-driven invalidation includes outbox, retries, idempotency, ordering/versioning, and periodic reconciliation.
- [ ] Measure **revocation commit-to-enforcement lag**, cache staleness, and backend errors with telemetry containing no raw tokens.
- [ ] Strict mode: `UNKNOWN` revocation state **is never treated as ACTIVE**; fail closed with an appropriate infrastructure error.
- [ ] Distinguish `401 invalid_token`, `403 insufficient_scope`, and `503` verification unavailable; avoid infinite client retry/refresh loops.
- [ ] APIs still enforce **owner/tenant/object authorization** after token validation.
- [ ] Sensitive operations need policies for **in-flight requests** and pre-commit rechecks if business requires.
- [ ] With token exchange/delegation, determine which derived ATs and RSs must be handled when the source grant/token is revoked.

### 20.5. Token Storage, Auditing, and Operations

- [ ] Never log raw AT/RT, authorization codes, `code_verifier`, cookies, or client secrets in gateways/APM/errors.
- [ ] Use access-controlled token/grant references with proper TTL, retention, and safe correlation IDs.
- [ ] "Logout" or "Disconnect" buttons state the **exact scope** handled; never promise instant if offline JWT ATs remain unexpired.
- [ ] If browser/BFF clients delete local credentials, still evaluate **AS-side revocation** and propagation needs.
- [ ] Maintain an incident runbook for suspected token theft: revoke, verify RS enforcement, remediate leaks, investigate, and notify.
- [ ] Thoroughly test unknown tokens, client binding, per-token scope, `jti` denylists, opaque introspection, stale caches, and clock skew.
- [ ] Test failure modes: AS unavailable, duplicate/out-of-order events, concurrent refresh/revoke, unexpired ATs at offline RSs, two-RS consistency, and role changes.
- [ ] Periodically audit published revocation SLOs and limits against actual implementation behavior.

## Foundational Documents

- **RFC 7009 — OAuth 2.0 Token Revocation:** endpoint, `token_type_hint`, client authentication, 200 responses for invalid/unrecognized tokens, access/refresh token revocation support.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata for RSs; introspection security and caching effects on revocation.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** OAuth clients, AS, RS, access/refresh tokens, grants, and token endpoint.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending ATs in `Authorization` headers, `WWW-Authenticate`, `401 invalid_token`, `403 insufficient_scope`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, sender-constraining/replay protection, client/grant trust model.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, and JWT security considerations.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token JWT profile and purpose separation from OIDC ID Tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-bound/audience-restricted access tokens where supported by AS.
- **RFC 8693 — OAuth 2.0 Token Exchange:** access token delegation/exchange where supported by AS and related provenance/revocation issues.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constraining, proof checks, and limits regarding revocation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS access token binding.
- **OpenID Connect Core 1.0:** ID Tokens/OIDC user authentication; distinguishing RP sessions, OP sessions, and OAuth access tokens.
- **OWASP OAuth 2.0 Cheat Sheet / OWASP API Security Top 10:** token transport/storage, CSRF, BOLA/IDOR, secret redaction, and defense in depth.

**Key Takeaway:** **Access token revocation** requires two conditions: **the AS confirms the revoked state for the right scope** and **the Resource Server actually enforces that state**. For opaque tokens, introspection `active=false` must become visible to RSs without excessive delay; for offline-verified JWTs, signatures do not change upon revocation, so you must add a **denylist, grant/version check, revocation-aware validation**, or explicitly disclose the `exp` wait window. **RFC 7009 does not automatically revoke refresh tokens, consent, sessions, or all other access tokens when revoking a single AT**; cascading behavior depends on policy. A secure design requires **issuer/audience/scope checks, TTLs, caching bounds, clock skew handling, propagation, fail-closed policies, auditing/redaction, and per-resource authorization**, alongside clear revocation scopes for users.
