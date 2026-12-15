# Self-Contained Tokens and Instant Revocation Limits

A **self-contained access token** carries enough data for a Resource Server (RS) to independently verify its signature, issuer, audience, lifetime, and encoded permissions **without contacting the Authorization Server (AS) on every request**. In OAuth 2.0, the most common form is a **JWS-signed JWT access token**. This approach is fast, scalable, and avoids an introspection bottleneck on every API call. However, that very advantage of **offline verification** introduces a critical limitation: **an RS can keep accepting an issued JWT even after the account, session, grant, or token was just revoked at the AS**.

For example, an employee accesses Orders API with a JWT whose `exp` is 12 minutes away. An administrator disables the account or revokes connected-app access right now. If Orders API checks only **JWS signature, `iss`, `aud`, `exp`, and `scope`**, the old token continues passing every check until expiration. **Deleting the token from the browser or revoking the refresh token at the AS does not make copies of the JWT held on other devices vanish.**

The lesson **"Self-Contained Tokens and Instant Revocation Limits"** belongs to the **Revocation** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. It connects trust models, lifecycles of JWT/opaque access tokens and refresh tokens, OAuth 2.0/OIDC, issuers, claims, scopes, audiences, storage, revocation, token theft, and replay. It focuses squarely on the question: **"When does revocation truly take effect across all Resource Servers, and which architecture can prove it?"**

> **Core Principle:** **A validly signed JWT does not mean the grant is still active.** If a Resource Server does not check revocation state fresher than what sits inside the token, it **cannot know** the AS just revoked it. "Instant revocation" requires **online state checks or a strong state-distribution mechanism with a proven latency bound**, not merely calling the revocation endpoint.

## 1. What Is a Self-Contained Token?

A **self-contained token** is a credential carrying the information needed for the recipient to validate it against a set of criteria without querying a central token record per request. For a **signed JWT access token**, that information sits in payload claims integrity-protected by a JWS signature:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload_claims)
.
BASE64URL(signature)
~~~

Illustrative JWT access token:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "reports-web",
  "scope": "orders.read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "random-access-token-id"
}
~~~

**This is an illustrative payload, not a real signed JWT.** Required fields depend on the token profile; for instance, **RFC 9068** defines a specific profile for OAuth JWT access tokens. Multi-tenant systems may add a custom `tenant_id` claim, yet that is **not a mandatory standard claim** across every issuer.

Resource Servers typically check:

- Whether **`iss`** is a trusted issuer;
- **JWS signature** via the issuer's public keys/JWKS, with a strict **algorithm allowlist**;
- **`aud`** matches the receiving API/resource;
- **`exp`, `nbf`, `iat`** and clock skew policy;
- Token type/profile and granted **`scope`**;
- Principal type (user-delegated vs. app-only), tenant, and resource permissions;
- **`cnf`/DPoP/mTLS binding** when the token is sender-constrained.

**Even when every check above passes, it does not guarantee the AS has not revoked the grant since `iat`.**

### 1.1. Self-Contained vs. Reference/Opaque Tokens

| Feature | Signed Self-Contained JWT | Opaque / Reference Token |
| --- | --- | --- |
| Token form | Structured JWT containing signed claims | String with no claims for RS to parse itself |
| Typical verification | Signature/issuer/audience/time at RS | Introspection (RFC 7662) or trusted lookup |
| Per-request AS dependency | Not required | Usually needs AS state/metadata, unless cached |
| Immediate revoke visibility | **Not built-in** with offline JWT verification alone | Depends on real-time lookup and caching |
| API cost | Low, decentralized | Extra HTTP/DB lookup and potential AS bottleneck |
| Embedded info | Claims are readable if JWS-only (unencrypted) | Content typically opaque from string alone |
| Risk if Bearer copied | Replay until expiry or RS learns of revoke | Replay while active unless sender-constrained |

**Never equate "JWT" with "irrevocable."** An AS can issue JWTs while RSs enforce a denylist, introspection, or online policy checks. Conversely, **opaque tokens can also be accepted post-revocation** if introspection caches hold `active=true` too long.

### 1.2. Self-Contained Does Not Mean Encrypted

Standard JWS JWTs are **signed, not encrypted**: anyone holding the token string can Base64url-decode the payload and read its claims. Never embed unneeded sensitive secrets into tokens (passwords, private keys, full medical records). For confidentiality, consider JWE/appropriate profiles, yet **JWE alone does not solve revocation either**.

### 1.3. OIDC ID Tokens Differ from OAuth Access Tokens

An **ID token** is meant for the OIDC client to verify a login event and typically has `aud=client_id`. An **access token** is meant for a Resource Server and is checked against API audience/scope. A validly signed ID token **must never be accepted in place of an access token at Orders API**, even though it is a self-contained JWT.

## 2. What Gets Revoked? Tokens, Grants, Sessions, and User Rights

"Log out" or "Revoke access" are business actions, yet a system may need to invalidate **several distinct objects**:

| Object | Meaning | Consequence of Revocation |
| --- | --- | --- |
| **Specific access token** | Unexpired API-calling credential | That token copy must stop being accepted by RSs per policy |
| **Refresh token** | Credential to obtain new access tokens | Client cannot exchange that RT for new tokens |
| **Refresh-token family** | Group of tokens in a rotation chain | Copies/lineages are invalidated per policy |
| **OAuth authorization grant/consent** | Delegated client permission | AS stops issuing new access under the revoked grant |
| **AS login/session cookie** | User auth session at AS/OP | Browser loses login session; **does not delete JWTs at RSs** |
| **User account** | Identity and login status | Policy needed to block access; offline JWTs may stay unaware |
| **Role/tenant membership** | Current business privileges | RS must re-evaluate rights or accept defined lag |
| **Client credential/signing key** | App identity or token-signing key | Stops new issuance; already-issued tokens need separate checks |

**You cannot infer a single revocation effect from a UI button label.** "Log out of system" might clear only a BFF cookie, or also call AS RT revocation and RS AT denylisting. Define an explicit **consequence contract** and SLA for every action.

### 2.1. Revoking an Access Token Differs from Blocking New Issuance

Example:

~~~text
10:00  AS issues access token A (exp=10:15)
10:05  Admin revokes refresh token R
10:06  Client cannot use R to get a new access token
10:07  Holder of copied A still calls an offline-JWT RS
10:15  A expires naturally per exp
~~~

**Revoking refresh token R cuts off new token issuance; it does not necessarily invalidate already-issued JWT A.** An AS may proactively revoke related access tokens, yet RSs must **receive and enforce** that state. Distinguish AS-side actions from RS-side enforcement.

### 2.2. Revoking Resource Rights Can Be Independent of Tokens

Suppose a user still holds an `orders.read` token yet was removed from tenant Acme. If Orders API verifies current membership in a trusted source on every request, it rejects Acme order reads **even while the JWT is unexpired**. Conversely, if the API trusts a static `tenant_id=acme` claim inside the old JWT, access can linger until expiry or revocation delivery.

**Object-level authorization is a separate layer**: a valid scope never grants permission to read arbitrary records.

## 3. Why Can't a Self-Contained JWT Know It Was Just Revoked?

Consider two system states at time `t0`:

- **World A:** JWT is unexpired, signature valid, grant still active.
- **World B:** exact same JWT, same public key, same clock, yet AS just revoked the grant.

If an RS reads **only the JWT string and unchanged local config**, its verification inputs in A and B are **identical**. Nothing informs the RS of the new revocation event. Hence the same verification algorithm produces **the exact same result** in both worlds.

This is an **information** boundary, not a bug in Java, Spring Security, JWT libraries, or RS256.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client or attacker holding JWT A
    participant AS as Authorization Server
    participant RS as Offline-verifying Resource Server
    AS-->>C: JWT A, 15 minutes until exp
    C->>RS: Bearer A
    RS->>RS: Signature, iss, aud, exp, scope OK
    RS-->>C: 200
    Note over AS,RS: Admin revokes A/grant at AS
    C->>RS: Bearer A again
    RS->>RS: Has only A + old key + clock, unaware of revocation
    RS-->>C: May still return 200 until A expires
~~~

### 3.1. JWT `jti` Is Not Automatically a Revocation Lookup

`jti` is a JWT ID, useful for distinguishing tokens and indexing state. Yet if an RS merely checks that `jti` **is present**, it cannot tell which `jti` was revoked. You need an explicit **denylist/allowlist or online state check**. Nor is `jti` by default a single-use nonce for access tokens; **a valid JWT Bearer access token is normally reused across many requests**.

### 3.2. A JWT Signature Does Not Reflect Live User State

A signature proves the issuer signed the payload at issuance time and the payload wasn't tampered with. It **does not confirm**:

- The user is still active right now;
- All roles/tenant memberships remain intact;
- The client is still approved by administrators;
- The refresh token has not been revoked;
- The session is still logged in;
- The token has not been stolen or newly denylisted.

To check dynamic conditions, **RSs require information fresher than the JWT**, such as online lookups, event-driven state, or token lifetimes short enough for requirements.

## 4. JWT Lifetime and the Non-Instant-Revocation Window

Suppose a token issued at `t_issued` has `exp=t_issued+L`, where `L` is access-token lifetime. If the AS cuts off access at `t_revoke` while the RS **verifies strictly offline**, issued tokens remain acceptable up to `exp`, plus clock skew if configured leeway applies to `exp`.

**Remaining exposure window for a specific token:**

\[
W_{\mathrm{offline}} \lesssim
\max(0,\; \mathrm{exp}-t_{\mathrm{revoke}})+\Delta_{\mathrm{clock}}
\]

where \(\Delta_{\mathrm{clock}}\) represents RS leeway/clock behavior. This is a **conservative estimate** for an RS honoring expiry per check; custom authentication caches/sessions extending beyond `exp` create additional risk.

### 4.1. Timeline Illustration

~~~text
09:00:00  AS issues JWT A, exp=09:15:00
09:07:00  Admin disables account and revokes grant
09:07:01  Refresh token invalidated at AS
09:07:02  Offline RS has no revocation state
09:12:00  Holder of A can still call API if token validates at RS
09:15:00  Token expires (plus configured leeway)
~~~

**Never claim "revoked immediately" simply because step 09:07:00 finished at the AS.** An accurate statement is: "AS stopped accepting refreshes/new grants; issued access tokens will expire or be blocked by RSs per specific revocation mechanics."

### 4.2. Short Lifetimes Shrink the Window Without Eliminating It

| Access-Token Lifetime | Max Remaining Window When Freshly Issued | Trade-Off |
| --- | --- | --- |
| 60 seconds | ~1 minute (+ leeway) | Higher issuance/refresh load; higher failure risk on AS outages |
| 5 minutes | ~5 minutes (+ leeway) | More balanced for typical APIs |
| 15 minutes | ~15 minutes (+ leeway) | Fewer refreshes; slower cutoff of copied tokens |
| 1 hour | ~1 hour (+ leeway) | Hard to satisfy urgent revocation needs |

These figures are **illustrative architectural choices**, not mandatory standards. Weigh threat models, AS capacity, rate limits, client retry/backoff, token storage, network availability, and business needs.

### 4.3. `exp`, `nbf`, and Clock Skew

RSs must reject tokens after expiration per policy; allowing small leeway for AS/RS clock drift is reasonable, yet **excessive leeway widens the attack window**. NTP sync and clock monitoring are operational security controls, not just logging hygiene.

**`iat` is issuance time**, not "valid until user logs out." If an RS applies `maxAge` based on `iat`, ensure that policy aligns coherently with `exp` and refresh workflows.

## 5. RFC 7009 Revocation API and Scope of Impact

**RFC 7009 — OAuth 2.0 Token Revocation** defines a revocation endpoint allowing OAuth clients to ask the AS to invalidate tokens within their authority.

Example request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token>&token_type_hint=refresh_token
~~~

The body is illustrative; real forms require proper URL-encoding. **`token_type_hint` is a hint, not proof of token type**. The AS must authenticate confidential clients per policy and verify the client owns/may revoke the token within endpoint scope.

### 5.1. Which Token Types Must RFC 7009 Support?

Under RFC 7009, an AS **MUST** support revocation of **refresh tokens**, and **SHOULD** support revocation of **access tokens**. Exposing the endpoint does not imply offline RSs notice JWT revocation immediately.

Revoking a refresh token may affect related access tokens or grants depending on implementation/standard and policy. **Never assume all sessions/JWTs across every API are immediately dead**; verify exact issuer-supported consequences.

### 5.2. Why Does the Revocation Endpoint Usually Return 200 for Invalid Tokens?

For already-revoked tokens or invalid tokens submitted by an authorized client, the endpoint typically returns **HTTP 200** to **avoid revealing token status** to anyone guessing credential strings. HTTP 200 from a revocation request **does not prove every resource server received the revocation**.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Errors such as failed client authentication or unsupported token types follow distinct RFC error behaviors. **Never build audit logic claiming "200 means the token definitely existed and was purged from all RSs."**

### 5.3. Revocation Endpoint vs. Introspection Endpoint

| Endpoint | Question Asked | Typical Caller | Limitations |
| --- | --- | --- | --- |
| **Revocation, RFC 7009** | "AS, invalidate this token/grant per my authority" | Authorized OAuth client | Does not guarantee RSs have updated |
| **Introspection, RFC 7662** | "Is this token active and what metadata applies to this RS?" | Resource server with separate caller auth | May suffer cache/staleness and AS availability limits |
| **Authorization/Token endpoint** | "Issue new tokens?" | Client/user under grant | Says nothing about whether old tokens died at RSs |
| **JWKS endpoint** | "Which key verifies signatures?" | RS verifier | Key rotation is not equivalent to revoking a specific token |

### 5.4. Logout Does Not Replace Token Revocation by Default

Deleting session cookies at the frontend/BFF or logging out of OIDC at the OP stops new interactions. Yet a copied Bearer JWT can still work until `exp` if RSs verify offline. If **logout-all-devices** is required, explicitly coordinate session/grant/refresh-family scope and how RSs block issued access tokens.

## 6. Evaluating "Immediate Revocation" by Assurance Level

Before picking technologies, define what "immediate" means:

| Assurance Level | Verifiable Formulation | Suggested Architecture |
| --- | --- | --- |
| **Stop new issuance at AS** | Post-revoke, new refreshes/grants are rejected | Revoke refresh token/grant at AS |
| **Bounded window** | Old access tokens blocked after at most `L` (+ leeway) | Short JWT TTL; RS enforces `exp` strictly |
| **Near-real-time** | RS receives events within seconds when network is healthy | Denylist/version propagation with lag metrics |
| **Bounded stale state** | Each RS has at most `D` seconds of stale state | Online lookup / cache TTL `D`, explicit fail policy |
| **Strong per-request current state** | Every API request checks fresh state per consistency contract | Online introspection / central policy lookup, fail closed |
| **No acceptance during partition** | RS refuses tokens when unable to verify required state | Fail closed, accepting availability trade-off |

**"Absolute instantaneity" across a distributed network is an extremely strong claim.** If an RS drops offline right before revocation, it cannot simultaneously keep accepting old tokens offline and know about an event it hasn't received. To refuse old tokens during partitions, the RS must **stop accepting or require an online authority** while unable to verify.

### 6.1. Matching SLAs to Risk Contexts

Example API tiers:

~~~text
Public catalog:
  accepts 5–15 minute access-token TTL if risk is low.

Reading private orders:
  short TTL, frequent tenant policy checks,
  optional denylist for urgent revocations.

Refunds / security email changes:
  requires online state check, step-up/re-auth,
  and fail closed when unable to verify.
~~~

These are **suggested scenarios**, not mandatory standard times. When specifying "invalidate immediately," make it testable: **which API paths, within what time, and how disconnected nodes behave**.

## 7. Comparing JWT Revocation Strategies

| Strategy | RS Revocation Detection | Advantages | Limitations |
| --- | --- | --- | --- |
| **Short `exp` only** | No revoke check; natural expiry | Simple, scales well | Cannot block freshly stolen tokens inside lifetime |
| **Token-ID denylist** | RS checks local/shared denylist | Precise per-token revocation | Needs state storage, sync, caches, outage policy |
| **Session/grant version or `revoked_after`** | RS checks fresh version/cutoff | Group revocation; manages logout-all | Needs lookup/events and matching claim/version |
| **Per-request introspection** | RS queries AS live status | Contract-fresh decisions | Latency, AS availability/capacity, caller auth |
| **Cached introspection** | RS uses recent metadata | Cuts online load | Revocation lag equals TTL or worse if misdesigned |
| **Event-driven push/invalidation** | RS updates state via message bus | Fast, avoids hot-path lookups | Event loss/partitions, eventual consistency, needs fallback |
| **Signing key withdrawal/rotation** | RS distrusts key | Can invalidate many tokens | Overbroad, JWKS caches/partitions; unsuitable for one token |
| **Sender-constrained tokens (DPoP/mTLS)** | RS verifies sender proof | Stops copy-only replay | Does not replace revocation; compromised key+proof stays risky |

**You don't have to pick only one.** A common pattern combines **short JWT TTL + refresh token rotation + incident denylist + online checks for sensitive actions**. Each layer has distinct purposes and latencies.

## 8. Strategy 1: Short-Lived Access Tokens and Controlled Refresh Tokens

This limits the impact of having **no online access-token revocation state**:

1. Access tokens have short lifetimes fitted to risk, audience, and scope.
2. Refresh tokens live in secure storage and are never sent to RSs.
3. Upon access token expiry, clients use the refresh token grant per policy.
4. AS verifies grant/session/account status on refresh, rejecting if revoked.
5. For public clients, enforce **refresh token rotation or sender constraints** per security best practices.
6. Upon refresh token family theft/reuse, handle the token family and trigger reauthentication.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Offline JWT Resource Server
    AS-->>C: Access token A (5 min) + refresh R
    C->>RS: Bearer A
    RS-->>C: 200 while JWT valid
    Note over AS: User revokes grant/refresh family
    C->>AS: refresh_token R
    AS-->>C: invalid_grant / revoke response
    C->>RS: Old unexpired Bearer A
    RS-->>C: May still return 200 without revocation check
    Note over RS: After A's exp, RS rejects
~~~

### 8.1. Why Not "Refresh on Every Request"?

Refreshing on every API request hammers the AS/token endpoint, spreads refresh tokens across too many client code paths, and risks race/refresh-token-reuse false positives. If every request needs fresh state, **use online authorization/introspection built for RSs** rather than forcing infinite client refreshes.

### 8.2. Refresh Token Rotation Differs from JWT Revocation

With rotation, the AS issues a new refresh token and marks the old one consumed. If the old one is re-presented, the AS treats it as a **reuse signal** and can revoke the token family per policy. Still, **already-issued JWT access tokens** need their own `exp`/denylist/online checks. Never impose single-use-per-request semantics on Bearer access tokens.

### 8.3. Protecting Refresh Token Storage

With BFFs/backends, keep refresh tokens server-side and give browsers only `Secure`, `HttpOnly`, `SameSite` session cookies when architecture permits. Native apps use secure OS storage/keystores. Public SPAs face XSS threat models; never store long-lived refresh tokens in JavaScript-accessible storage purely for convenience.

## 9. Strategy 2: Denylist by JWT ID or Token Fingerprint

To block **a specific JWT before `exp`**, the AS or security control plane stores **"this token ID is revoked."** Resource Servers check that list after validating token signature/claims.

### 9.1. `jti` and Lookup Keys

A logical key:

~~~text
revocation_key =
  trusted_issuer
  + token_purpose
  + token_id_jti
~~~

**Never use `jti` as a global standalone key** if multiple issuers might emit overlapping IDs. If tokens lack `jti`, use an **HMAC fingerprint of the raw token** with a dedicated key, depending on trust model and token length. Either way, **RSs must verify signature/issuer/audience before trusting `jti` from a JWT**.

### 9.2. Never Store Raw Bearer Tokens in the Denylist

Instead of:

~~~text
REVOKED_TOKEN = eyJhbGciOiJSUzI1NiIs...
~~~

Prefer:

~~~text
fingerprint = HMAC_SHA256(K_revocation, token_identifier)

record:
  issuer_alias
  fingerprint
  revoked_at
  expires_at
  reason_category
~~~

`K_revocation` is a **dedicated HMAC key for the revocation system**, not the JWT signing key, client secret, or refresh token. HMAC protects low-entropy identifiers or stores/logs prone to exposure; manage key rotation and dual-lookup transition windows.

**Hashing `jti` does not itself make a token unreplayable.** The RS must query the denylist per request or SLA and fail closed if mandatory state is unreachable.

### 9.3. Denylist Retention Duration

Once a JWT expires, keeping its revocation marker is unnecessary to block it **provided RSs always enforce `exp` properly**. Record TTL can track `exp` plus clock-skew margins and operational buffers:

~~~text
denylist_retention_until =
  token.exp + allowed_clock_leeway + controlled_safety_margin
~~~

**Never purge denylist entries early** while an RS's leeway or key/cache settings might still consider the token unexpired; **never store PII/plaintext tokens indefinitely** unnecessarily.

### 9.4. Denylists Are Stateful Validation

Adding a denylist means the RS **is no longer purely offline regarding revocation state**. Using Redis, databases, or push-to-local caches requires solving:

- Store consistency and outage/failover handling;
- Event loss and propagation delay;
- Lookup performance;
- TTLs and cache invalidation;
- Multi-issuer/multi-audience/multi-tenant partitioning;
- Preventing stale negative caches (checked "not revoked" before a new event arrived).

## 10. Strategy 3: Token Versions, Session Versions, and `revoked_after`

Per-`jti` denylists work well when you know **exactly which token** leaked. Yet "log out all devices," revoking **all tokens in a session**, or invalidating **all tokens of a grant** often calls for a **group** approach.

### 10.1. User/Session/Grant-Level Versioning

Authorization Server stores state:

~~~text
principal=user-42
tenant=acme
current_session_version=7

Issued JWT:
  sub=user-42
  tenant_id=acme
  session_version=6
~~~

On session revocation, the AS bumps `current_session_version` from 6 to 7. The Resource Server accepts tokens only when the version claim **matches the current value** in a trusted state source:

~~~text
if jwt.session_version != state.current_session_version:
    deny
~~~

**Key point:** the RS must **know `current_session_version=7`** via online lookup, events, or refreshed caches. Merely reading `session_version=6` inside the JWT **creates zero instant revocation**.

### 10.2. Choosing the Right Granularity

| Version / Cutoff Key | Invalidation Scope | Best Fit |
| --- | --- | --- |
| `user_version` | All prior user tokens | Account lock, logout all |
| `session_version` or `sid` state | Tokens belonging to one session | Single-device logout |
| `grant_version` | Tokens under one OAuth grant/client | Revoking a connected app |
| `tenant_membership_version` | Org-scoped privileges | User leaves tenant or permissions change |
| `client_version` | Old tokens of a workload/client | Service principal compromise |

These names are **custom claims/metadata**, not mandatory standard JWT access token claims. Define clear issuer/profile and RS semantics; never put one global version that inadvertently knocks out unrelated tenants.

### 10.3. Cutoff Timestamp: `revoked_after`

A variant stores:

~~~text
revoke all tokens issued at/before 10:00:00 UTC

RS accepts only tokens whose trusted iat
is strictly newer than the revocation cutoff,
subject to issuer/profile/precision rules.
~~~

Watch out for **timestamp precision** (seconds/milliseconds), ordering between issuance and revocation, clock skew, and concurrent request races. Two tokens minted in the same second share the same `iat`. When strict semantics are needed, **AS-issued monotonic versions/counters** are less ambiguous than timestamp comparisons.

### 10.4. Concurrency Between Revoke and Issuance

If issuance reads `version=6`, then an admin revokes bumping to 7, yet the AS still signs/returns a token carrying `version=6` **after reporting revocation succeeded**, RSs must reject it once state checks see 7. To guarantee "no old-version token ever issues post-revocation commit," enforce transactions/ordering at the issuer and run concurrency tests rather than bumping a counter in one service while the issuer reads a stale cache.

### 10.5. Versioning Does Not Replace Data Authorization Checks

A token with a valid session version and `scope=orders.read` can still be denied access to another tenant's order. Version tracking is only **one state signal**; scope/audience/tenant/ownership still require validation.

## 11. Strategy 4: Introspection or Online Authorization

With **RFC 7662 Token Introspection**, the Resource Server calls the AS to learn whether a token is `active` and fetch authorized metadata. If the AS manages revocation centrally and **the RS avoids stale caches**, revocation takes effect much closer to AS commit than with offline JWTs.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client with access token T
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: API request Bearer T
    RS->>AS: POST introspect T + RS caller credential
    AS->>AS: Verify caller auth and token state
    AS-->>RS: active=true, aud/scope/exp
    RS-->>C: 200 if resource policy also passes
    Note over AS: Admin revokes T/grant and commits
    C->>RS: API request Bearer T
    RS->>AS: POST introspect T
    AS-->>RS: active=false
    RS-->>C: 401 or non-disclosing error
~~~

### 11.1. What Online Checks Solve and What They Don't

**Can solve:** RS receives fresh status under its AS trust contract without waiting for JWT expiration. **Does not solve alone:** latency/availability, stale AS caches, races between state checks and business mutations, audience/scope/ownership validation, and sender constraints.

A request might introspect `active=true` **before** revocation commits and execute its mutation **after** commit. When business requires stopping any operation from completing post-revocation, perform an **authorization check near business transaction commit**, possibly sharing a consistency/authorization service, and define explicit "in-flight request" semantics.

### 11.2. Caller Authentication on Introspection Is Mandatory

Under RFC 7662, introspection endpoints must enforce **caller authentication** and **disclosure controls**; never give secrets to public browsers to query tokens directly. RSs can use Basic client secrets, JWT assertions, mTLS, or AS-supported methods, scoped to allowed resources/audiences/token types.

The **token being introspected** goes in the `token=T` form body; the **RS's caller credential** is a **separate** value. Never use Bearer token T as its own introspection authentication credential unless an explicit AS profile safely specifies it.

### 11.3. `active=false` Differs from AS Errors 401/503

| Outcome | Meaning | What RS Should Do |
| --- | --- | --- |
| HTTP 200, `active=true` | Token accepted by AS in context | Verify audience/scope/time/business policy |
| HTTP 200, `active=false` | Token inactive, invalid, or metadata restricted from caller | Reject token |
| HTTP 401 from introspection | Wrong/revoked RS credentials | **Never treat as T inactive**; fix caller/ops error, fail closed |
| HTTP 403 from introspection | RS lacks authority to call/inspect token | Fail closed, fix registration/policy |
| HTTP 429/5xx/timeout | AS did not return a reliable decision | Fail closed or use unexpired cache **per policy**, never auto-allow |

For dependency outages, an RS can return **503 Service Unavailable** instead of 401 "token invalid" per contract, yet **must never grant access without verifying mandatory state**.

### 11.4. Introspection Caching Alters the Revocation SLA

~~~text
10:00:00  RS introspects JWT T: active=true, cache TTL 60s
10:00:20  Token T is revoked at AS
10:00:45  RS serves cached active=true for T
10:01:00  Cache expires; AS returns active=false
~~~

These milestones show a lag window up to one minute. If the RS caches `active=true` for 60 seconds, "revocation under 1 second" cannot be guaranteed by that architecture.

Proper TTL bound:

\[
\mathrm{TTL}_{\mathrm{cache}}
\leq \min(\mathrm{TTL}_{\mathrm{policy}},
           \max(0,\mathrm{exp}-\mathrm{now}))
\]

Key caches by **trusted issuer, caller/resource policy, and token fingerprint**; never share Payments RS's cached metadata with Orders RS. If `exp` is absent, never cache indefinitely. **Never stretch stale caches during AS outages** solely for uptime.

## 12. Strategy 5: Pushing Revocation Events to Resource Servers

Instead of calling the AS per request, a control plane can **emit revocation events** so Resource Servers update denylists/session versions or invalidate caches.

~~~mermaid
flowchart TD
    A["Admin/user revokes grant"] --> B["AS commits authoritative revocation state"]
    B --> O["Transactional outbox / durable event"]
    O --> MB["Message broker / security event stream"]
    MB --> R1["Orders RS updates denylist"]
    MB --> R2["Payments RS updates version cache"]
    MB --> R3["Gateway updates invalidation"]
    R1 --> C["API checks + resource policy"]
    R2 --> C
    R3 --> C
~~~

### 12.1. Event Push Cuts Latency Without Magic

Under healthy networks, events reach many RSs quickly. Yet during **network partitions, consumer restarts, queue backlogs, event loss, or out-of-order replay**, an RS can miss new revocations.

**Measure and define:**

- When revocation state **commits** at the authority;
- When the event enters the durable outbox/broker;
- When each RS receives, authenticates, and **applies** the event;
- Whether ACKs/watermarks confirm consumers caught up;
- RS behavior if lag exceeds the SLA budget;
- Snapshot/resync recovery when a consumer drops events.

### 12.2. Outbox and Idempotent Consumers

If the AS updates the database and publishes an event in separate steps, crashing between them leaves state revoked with **no event**. A **transactional outbox** commits state and event record in the same transaction, handing delivery to the broker afterward.

Consumers should be **idempotent**, using event IDs/monotonic versions and refusing to let old `GRANT_ACTIVE` events restore newer `REVOKED` grants.

~~~text
grant_id = G123
event_version = 14
status = REVOKED

if event_version > local_version[G123]:
    apply status/version
else:
    ignore duplicate or stale event
~~~

### 12.3. Recovery When a Node Goes Offline

An RS node disconnected from the broker for an hour holds stale state. Before resuming traffic, it must **replay events or fetch a trusted snapshot/checkpoint**. If policy requires fast revocation, stale nodes must **fail closed / refuse sensitive routes** until caught up.

### 12.4. Events Should Not Carry Raw Tokens

Instead of broadcasting full JWTs over brokers, events can carry **grant IDs, session IDs, token-ID fingerprints, and versions** under system access controls. Protect topic ACLs, encryption, integrity, and retention, keeping event payloads out of public logs/metrics.

### 12.5. Event Ordering by Issuer and Scope

If multiple AS nodes emit events for the same grant, rely on **authoritative monotonic versions**; timestamps from machines with clock skew are insufficient for ordering. When revoking and re-authorizing the same client, issue a **new grant ID/version** or enforce lifecycle rules so the old grant cannot revive.

## 13. Strategy 6: Is Rotating the Signing Key Revocation?

**Key rotation** serves periodic key replacement, compromise response, and crypto agility. Yet **revoking a specific JWT by pulling its signing key** invalidates **every JWT signed by that key**, not just the stolen token.

### 13.1. JWTs Verified via JWKS

~~~text
AS signs:
  JWT A header: kid=key-1, alg=RS256
  JWT B header: kid=key-1, alg=RS256

RS trusts JWKS key-1:
  both A and B can verify.

AS removes/revokes key-1:
  RS stops accepting A/B only when key trust state
  updates per policy.
~~~

If an RS caches public key `key-1` unaware it was distrusted, it keeps verifying JWTs until cache expiration or refresh. Thus **removing a key from JWKS does not guarantee all RSs stop immediately**.

### 13.2. Key Rotation Pitfalls

- **Deleting a key** from JWKS without cache invalidation rarely takes effect instantly.
- **Changing `kid`** on new tokens does not invalidate old tokens.
- **Keeping the same `kid` while swapping key material** causes key confusion/cache inconsistency; plan rotations cleanly.
- **Revoking an exposed private signing key** requires coordinated trust-update distribution, denylists/cutover, and potentially pausing APIs if safety cannot be assured.
- Never disable signature verification or accept `alg=none` to "prevent rotation errors."

### 13.3. Emergency Key Compromise

If an attacker holds the JWT signing private key, they can forge brand-new tokens until RSs stop trusting that key—regardless of which IDs sit on any prior denylist. Incident response must therefore:

1. Halt signing with the compromised key at the AS;
2. Update trusted keys/algorithms and force RS trust caches to refresh;
3. Have a mechanism to **invalidate all tokens signed by the compromised key**;
4. Fail closed / isolate traffic on RSs not yet updated when risk demands;
5. Audit token issuance/trust changes and recover keys.

**This is key-level revocation, not an ordinary method to revoke a single session.**

## 14. How Do Sender-Constrained Tokens Help When a JWT Is Copied?

**Bearer tokens** allow anyone holding the string to present it to RSs while valid; if stolen, attackers can replay it. **Sender-constrained tokens** add proof of the sender's key/certificate:

| Mechanism | Proof | Benefit | Does Not Solve |
| --- | --- | --- | --- |
| **DPoP (RFC 9449)** | Per-request proof JWT, `cnf.jkt` key binding | Token copy **alone** is hard to replay | Both key + token stolen; revocation state |
| **mTLS-bound token (RFC 8705)** | Client certificate + `cnf.x5t#S256` | Requires possessing cert key | Key compromise, RS/AS skipping binding checks |
| **Bearer access token** | Token string | Simple | Copied token replayable while active |

### 14.1. DPoP Does Not Automatically Invalidate a JWT Upon Revocation

DPoP verifies `htm`, `htu`, `iat`, `jti`, `ath`, and key bindings. It rejects replayed proofs and enforces private key possession. Yet when a user/admin revokes a grant, the RS still needs to **learn the grant is revoked** or wait for JWT expiration. **DPoP is not a revocation signal.**

### 14.2. Certificate-Bound JWTs Are Not Permission State Either

An mTLS certificate-bound JWT can remain unexpired with the client still holding its certificate after tenant rights are withdrawn. RSs must verify business authorization or revocation state. **Sender proof answers "who is presenting this token," not "has access been withdrawn?"**

### 14.3. Certificate Revocation Differs from JWT Revocation

Cert revocation relies on CRL/OCSP or PKI mechanisms with their own caching and latency. Never assume all RSs run live online certificate revocation checks if they only verify the certificate thumbprint inside the JWT. Test certificate compromise, key rotation, and real sender-binding enforcement.

## 15. Session Logout, OIDC, and Grant Revocation

In OIDC, a user logs into an OpenID Provider (OP); the app has a **local session cookie**, the OP has an **SSO session**, and the RS receives an **access token**. These are distinct objects.

### 15.1. Items to Keep Distinct

~~~text
BFF browser cookie
   ≠ OP login session
   ≠ OAuth refresh token/grant
   ≠ issued JWT access token
   ≠ tenant/resource rights at RS
~~~

Example BFF logout:

1. Server invalidates local session and deletes session cookie;
2. BFF revokes refresh token/grant at AS if policy requires;
3. For issued JWT access tokens, enforce denylist/version/online state per security SLA;
4. Optionally trigger OP logout/back-channel logout per OIDC profile;
5. Resource servers still enforce token status and business permissions.

### 15.2. OIDC Logout Signals Do Not Automatically Replace JWT Access-Token Revocation

Front-Channel/Back-Channel Logout signals termination of **client/OP sessions** per profile, yet **does not by default erase or invalidate Bearer JWTs already distributed to resource servers**. Define explicit bindings among session ID `sid`, grants, and access-token revocation state.

### 15.3. "Log Out All Devices" Must State Exact Impact

A global logout feature may:

- Invalidate all local app sessions;
- Revoke refresh token families;
- Increment `user_version`/session generations;
- Emit events to RSs or require online checks;
- Revoke device grants;
- Block future logins when accounts are disabled.

Without RS state propagation while access tokens remain unexpired, **never promise users will be cut off everywhere immediately**. State exact upper bounds/technical limits for each system.

## 16. Designing a Consistent Denylist Across Multiple Resource Servers

### 16.1. Reference SQL Record

**Illustrative** PostgreSQL schema:

~~~sql
CREATE TABLE revoked_access_tokens (
    issuer_id       VARCHAR(200) NOT NULL,
    token_id_mac    VARCHAR(64) NOT NULL,
    revoked_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at      TIMESTAMPTZ NOT NULL,
    reason_category VARCHAR(64) NOT NULL,
    PRIMARY KEY (issuer_id, token_id_mac)
);

CREATE INDEX idx_revoked_access_tokens_expiry
    ON revoked_access_tokens (expires_at);

-- Cleanup runs after accounting for policy leeway:
DELETE FROM revoked_access_tokens
WHERE expires_at < NOW();
~~~

`token_id_mac` can store hex HMAC-SHA256 (64 hex chars) over **issuer+token ID** or the raw JWT per designed strategy; **it is not a JWS signature** and does not replace token verification. Manage the HMAC key outside the database.

### 16.2. Prevent Revocation from Being Overwritten by Concurrent Token Issuance

If the AS issues tokens in a transaction separate from revocation, enforce an **authoritative grant version/issuance policy** so tokens minted right after revocation cannot inherit stale rights:

- Mark grant `REVOKED` inside a transaction and write an outbox event;
- Have the issuer verify the committed grant state just before signing;
- Test concurrency across refresh, revocation, and JWT issuance;
- For per-token `jti` revocations, record IDs cleanly without duplicate issuances.

**Never update only a best-effort cache** and return 200 "revocation complete" before the authoritative store commits.

### 16.3. Reader Consistency and Outages

If an RS reads a lagging Redis replica, it can miss a denylist entry just written to primary. For endpoints needing strict guarantees:

- Read state from a consistency source meeting the SLA;
- Or rely on signed/versioned event state synced with watermarks;
- Or fail closed when a node cannot prove fresh state.

A fast Redis `GET` does not automatically guarantee **linearizable revocation**. Include network partitions, failovers, and replication lag in testing.

### 16.4. Liveness vs. Safety

**Safety:** RS never accepts a token rejected by policy within committed guarantees.

**Liveness/availability:** RS keeps serving requests when AS/stores are unreachable.

During a total network disconnect, no system can maximize both simultaneously: an RS cannot learn new revocations without reaching the state source. **Make an explicit risk-driven trade-off** instead of silently "allowing cached active forever."

## 17. Spring Security 6: Checking a Denylist Alongside JWT Verification

In **Spring Boot 3 / Spring Security 6**, a Resource Server can use `NimbusJwtDecoder` to verify JWTs. To also check revocation state, attach an **`OAuth2TokenValidator<Jwt>`** running after signature verification.

**Important:** The code below is an **illustrative security integration pattern**. It assumes the issuer always includes a reliably unique `jti` on access tokens and `RevocationLookup` is backed by a trusted state source—not an ad-hoc local `HashSet`.

### 17.1. Revocation State Interface

~~~java
public interface RevocationLookup {
    /**
     * Queries authoritative denylist or state with policy-compliant
     * consistency. Never return false when the backend fails.
     */
    boolean isRevoked(String trustedIssuer, String jwtId);
}
~~~

Implementations must apply HMAC/lookup namespaces matching issuer and token purpose, TTLs, and failure semantics; **never default to returning `false` on database timeouts**.

### 17.2. JWT `jti` Validator

~~~java
import java.net.URI;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class RevocationValidator
        implements OAuth2TokenValidator<Jwt> {

    private final RevocationLookup lookup;

    public RevocationValidator(RevocationLookup lookup) {
        this.lookup = lookup;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        URI issuer = jwt.getIssuer();
        String jti = jwt.getId();

        // AS's specific profile requires jti on access tokens.
        if (issuer == null || jti == null || jti.isBlank()) {
            return reject("Required issuer or JWT ID is missing");
        }

        // Lookup must fail closed when backend is unavailable:
        // never catch errors and treat token as unrevoked.
        if (lookup.isRevoked(issuer.toString(), jti)) {
            return reject("Access token revoked");
        }
        return OAuth2TokenValidatorResult.success();
    }

    private static OAuth2TokenValidatorResult reject(String detail) {
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", detail, null));
    }
}
~~~

**Do not expose sensitive internal details to API clients** if the library serializes validator errors into responses. Production requires proper error translation; client-facing responses typically need only `invalid_token`. If the revocation store is **unavailable**, handle the exception in infrastructure/authentication layers to **reject the request** and distinguish dependency outages from invalid tokens.

### 17.3. Checking Audience + Issuer + Signature + Revocation

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;

final class AudienceValidator implements OAuth2TokenValidator<Jwt> {
    private static final String EXPECTED =
        "https://api.example.com/orders";

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience() != null
                && jwt.getAudience().contains(EXPECTED)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Wrong audience", null));
    }
}

@Configuration
public class JwtRevocationConfiguration {
    @Bean
    JwtDecoder jwtDecoder(RevocationLookup lookup) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://auth.example.com/oauth2/jwks")
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(
                "https://auth.example.com"),
            new AudienceValidator(),
            new RevocationValidator(lookup)
        ));
        return decoder;
    }
}
~~~

In this architecture:

- **Signature/JWS algorithm** is verified by the decoder before secondary validators inspect claims;
- **Issuer/time validation** must remain enabled via `JwtValidators.createDefaultWithIssuer` or equivalent;
- **Audience** is enforced for Orders API;
- **Denylist** is queried using trusted `iss` and `jti` after validation;
- **Scope, principal type, tenant, and object-level permissions** still require enforcement in Spring Security filters/business layers.

**Version note:** Spring Security APIs and decoder configuration can vary across versions; verify against your version and write integration tests. The JWKS endpoint above is hypothetical; real URLs must come from **trusted issuer configuration**, never constructed from JWT header `jku`.

### 17.4. Failure Semantics Must Be Explicit

If `RevocationLookup` returns `false` on a **Redis timeout because code catches exceptions and "assumes not revoked,"** the layer becomes fail-open. Instead use:

~~~text
lookup result = REVOKED       -> deny token
lookup result = NOT_REVOKED   -> continue other policies
lookup result = UNAVAILABLE   -> fail closed / dependency error
~~~

Never write:

~~~java
// WRONG: outage turns into proof the token is valid.
try {
    return lookup.isRevoked(issuer, jti);
} catch (Exception ignored) {
    return false;
}
~~~

If the API should return **503** when the revocation store is unavailable, customize exception handling so you do not misreport it as "invalid token signature"—yet **safety means denying access whenever mandatory state is missing**, not necessarily returning 401.

### 17.5. Do Not Read All State from the JWT

A `revoked=false` claim signed inside a JWT at issuance reflects state **at issuance time**. An admin revoking it a minute later does not change the JWT's signature or claims. RSs must never read `revoked=false` and skip denylists or online policies.

## 18. Java 17: Generating Fingerprints Without Storing Plaintext Bearer Tokens

When storing revocation markers per token, avoid storing raw tokens. This Java example computes an **HMAC-SHA256** over verified identifiers with domain separation to prevent mixing token types/issuers:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RevocationFingerprint {
    private RevocationFingerprint() {}

    public static String of(
            byte[] dedicatedHmacKey,
            String trustedIssuer,
            String verifiedJwtId) {

        if (dedicatedHmacKey == null
                || dedicatedHmacKey.length < 32
                || trustedIssuer == null
                || trustedIssuer.isBlank()
                || verifiedJwtId == null
                || verifiedJwtId.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid revocation fingerprint input");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                dedicatedHmacKey, "HmacSHA256"));

            // Domain separation: never share MAC across distinct types.
            String message = "access-token-jti"
                + "\0" + trustedIssuer
                + "\0" + verifiedJwtId;

            byte[] digest = mac.doFinal(
                message.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC-SHA256 unavailable", ex);
        }
    }
}
~~~

**Limitations and Notes:**

- `trustedIssuer` and `verifiedJwtId` must be extracted **after verifying JWT signature, issuer, and token type**, never taken from an unverified JWT as authoritative.
- Fetch the HMAC key from **KMS/secret manager**—never hardcode it, and never reuse client secrets or JWS signing keys.
- **Key rotation** requires versioned fingerprints/dual lookups during transition windows while older denylist entries remain valid.
- Create a fresh `Mac` per call; avoid sharing non-thread-safe instances across threads.
- Never print tokens, `jti`, HMAC keys, or user-linkable fingerprints into public logs.
- `HexFormat` requires Java 17; older runtimes need a tested alternative encoder.
- For **opaque tokens**, MAC the raw token via a separate path, keeping namespaces and lookup semantics distinct.

### 18.1. State Records Need Proper TTLs

~~~sql
INSERT INTO revoked_access_tokens (
    issuer_id, token_id_mac, revoked_at,
    expires_at, reason_category
) VALUES (
    :trusted_issuer,
    :token_id_mac,
    NOW(),
    :expires_at_with_leeway,
    'SECURITY_INCIDENT'
)
ON CONFLICT (issuer_id, token_id_mac)
DO UPDATE SET
    expires_at = GREATEST(
        revoked_access_tokens.expires_at,
        EXCLUDED.expires_at
    );
~~~

This SQL models an **idempotent upsert**. Real systems must verify revocation authority, types, clocks, transactions, audits, and DB/event-broker consistency. Tokens lacking a profile-valid `exp` must not be accepted by RSs; never invent infinite TTLs.

### 18.2. `jti` Collisions and Issuer Namespaces

The AS must generate unique `jti`s per profile. If two issuers both generate `jti=123`, a denylist keyed solely by `123` causes false blocks. Across multiple issuers, namespace keys by **trusted issuer** and token purpose, adding audience/tenant if contractually required.

## 19. Security Events, Caches, and Bounded Latency

An implementation combining **short JWT TTL + event-driven denylist + online fallback** must explicitly model RS states:

~~~text
UP_TO_DATE:
  applied events up to required watermark
  -> may use cache per policy.

LAGGING:
  has not received events within allowed lag bound
  -> sensitive routes require online check or fail closed.

DISCONNECTED:
  cannot prove current state
  -> block operations requiring strong revocation guarantees.
~~~

### 19.1. Estimating Propagation Latency

If revocation commits at `t0`, an RS begins rejecting only once it **applies** the event at `t1`:

\[
\Delta_{\mathrm{propagation}} = t_1 - t_0
\]

**Do not measure only producer emit time.** Measure from authoritative DB commit to the **RS request path actually enforcing the new policy**. Track p50/p95/p99/max and the share of consumers exceeding the lag SLA.

### 19.2. Denylist Cache State

If an RS caches "`jti` is not on the denylist," a fresh revocation event can stay invisible until that negative cache expires. For critical routes:

- Never cache negative revocation state past the SLA;
- Or invalidate via events/counters;
- Or query the authoritative online store;
- Or fail closed when the event stream lags.

**A fast cache hit does not mean fresh information.** Cache entries must tie to validity windows/versions.

### 19.3. Managing Multi-Layer TTLs

An API path can involve:

1. JWT `exp` validation leeway;
2. RS in-process authentication cache;
3. Redis denylist cache;
4. Introspection response cache;
5. API gateway decision cache;
6. Policy/tenant membership cache.

With **multiple layers** where even one lacks invalidation, effective delay can be **larger than expected**. Never sum or subtract TTLs blindly without mapping data flows; evaluate the **longest path on which a request can still be accepted**.

### 19.4. Never Let Caches Extend Tokens Past `exp`

Even when introspection or policy results are cached, RSs must **check token expiration per request** or guarantee cache entries cannot outlive `exp` plus allowed leeway. Avoid turning JWT authentication into an **infinite server-side session** lacking an independent TTL.

## 20. Distinguishing Token Revocation from Business Permission Changes

A system may need to withdraw **permissions** even without knowing which JWTs sit on clients.

### 20.1. Examples

| Event | Can Token Remain Cryptographically Valid? | Control That Must Update |
| --- | --- | --- |
| User leaves tenant Acme | Yes | Tenant membership/authorization state |
| Manager role removed | Yes | Role/permission policy at RS |
| Admin revokes client consent | Yes | OAuth grant/refresh, plus AT revoke if needed |
| Device lost | Yes | Device session/grant, refresh family, AT compromise window |
| Client secret leaked | Yes | Client credential rotation and client-issued tokens |
| User changes password | Yes | Session policy, account version, revocation per security contract |
| User logs out of browser | Yes | Separate local/OP sessions and token lifecycle |

**Do not force a single mechanism onto every permission change.** Database object-ownership rules belong in business services; conversely, stolen access tokens require denylisting/revoking across all affected routes.

### 20.2. Scopes Do Not Encode All Access Conditions

A JWT with `scope=orders.read` can be used across many requests within its lifetime, yet the RS must still verify **the order belongs to a tenant the principal is currently allowed to view**. Scope claims do not enforce record ownership unless APIs evaluate explicit policies.

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_authorized_tenant;
~~~

`:trusted_authorized_tenant` comes from verified token/grant and authoritative permission context; never trust client-declared `X-Tenant-Id` headers for access rights.

### 20.3. Step-Up / Reauthentication for High-Risk Actions

Even when a user holds a valid access token, operations like **refunds** or **changing security emails** can require recent authentication/MFA verified via `auth_time`/`acr` per OIDC policy or central approval. This adds an extra layer without replacing token validation, revocation, or business rights.

## 21. Responding When a JWT Access Token Is Stolen

**Scenario:** A service accidentally logs a user's Bearer token. An attacker grabs the JWT copy with 10 minutes left, while the user or admin demands "log out everywhere immediately."

### 21.1. Layered Incident Response Process

1. **Determine scope:** issuer, audience, client, principal, tenant, scopes, `jti`, issue/expiry times, leak vector, affected APIs. Never paste raw tokens into tickets/chats/logs.
2. **Cut off the leak:** disable logging of raw `Authorization`, fix APM/proxies, secret-store access, and exfiltration paths.
3. **Revoke new-token issuance:** revoke refresh tokens/families/grants and sessions per policy; disable compromised client credentials if involved.
4. **Invalidate issued access tokens:** if a `jti`/fingerprint denylist exists, write authoritative state and publish events; if using introspection, ensure it returns `active=false` per contract.
5. **Verify RS enforcement:** monitor event lag, cache state, timeouts, and probe **every API/region/instance** potentially affected.
6. **Audit accessed data:** inspect operations performed during the compromise window, especially exports/writes/deletes/refunds.
7. **Post-incident hardening:** consider password resets/step-up/reauth per threat model, without mistakenly thinking a password change stops an existing JWT.
8. **Notify and recover:** give users/admins accurate status on revocation, remaining exposure windows, and remediation steps.
9. **Regression testing:** confirm zero raw tokens in logs and verifiable metrics for revocation/propagation.

### 21.2. What If You Have No Denylist or Online Check Yet?

**You cannot promise instant revocation of JWT A via an AS command when all RSs verify offline.** Practical options:

- Block the client/session at a trusted common ingress gateway if one exists;
- Restrict or temporarily pause sensitive endpoints to block exploitation;
- Withdraw the signing key as an emergency option if blast radius allows (very disruptive; requires updating RS trust);
- Wait for `exp` while stopping new token issuance;
- Urgently add online state/denylists for high-SLA routes.

These are **operational decisions with explicit risks and trade-offs**, not a hidden flag in a JWT library.

### 21.3. Never Revoke Only One `jti` If the Root Credential Also Leaked

If an attacker also captured the **refresh token** or **client private key/secret**, they can mint new tokens with different `jti`s; denylisting one observed JWT won't stop them. Address the **issuance root** (refresh token family, grant, client credential, signing key) and all tokens issued from it.

### 21.4. Token Theft and Token Replay Are Different Signals

A normal Bearer access token legitimately appears across many API calls from the same client; **reuse alone does not prove theft**. Detect anomalies via network/device/ASN changes, impossible travel, user agent shifts, bulk exports, and concurrent use across incompatible contexts. Avoid triggering mass user revocations solely on IP shifts (mobile networks/NAT), which causes false positives.

**Anomaly detection only helps when paired with enforceable revocation.** Alerting "token invalidated" while offline RSs still honor it creates false security.

## 22. Reference Architecture Across Multiple Risk Tiers

A security module with diverse endpoints does not have to apply one rigid policy to every route:

~~~mermaid
flowchart TD
    C["Request with JWT access token"] --> V["RS verifies signature, iss, aud,\nexp, nbf, token type"]
    V --> R{"Classify request by risk"}
    R -->|Low| L["Short TTL + scope check\nand resource rights"]
    R -->|Medium| M["Denylist/version cache\nwith bounded TTL"]
    R -->|High| H["Online authoritative check\nor deny if unavailable"]
    L --> P["Business authorization:\ntenant, owner, entitlement"]
    M --> P
    H --> P
    P --> D{"All policies pass?"}
    D -->|Yes| A["Execute request"]
    D -->|No| E["Reject"]
~~~

### 22.1. Tiered Policy Example

| API | Token Policy | Revocation Policy | Notes |
| --- | --- | --- | --- |
| Read identified public data | Short-TTL JWT | Expiry-only may suffice if window accepted | Never use for sensitive PII |
| Read private orders | JWT + RS scope/tenant check | Denylist/session version with bounded lag | Membership changes may require online lookup |
| Create order | JWT + write scope | Denylist or online state per SLA | Idempotency, ownership, and business rules |
| Refund | JWT + step-up | Online grant/account state, fail closed | Verify limits/approvals at transaction time |
| Lock account | Strongly authenticated admin | Publish revoke state + audit propagation | Never report end-to-end success before guarantees hold |

Values in this table are **threat-model suggestions**, not universal product mandates.

### 22.2. One API Can Have Multiple Acceptance Windows

Combining short JWT TTLs and denylists, requests can fail:

- For wrong signature/issuer/audience;
- Past `exp`;
- Because the denylist updated;
- Due to stale session/grant version;
- Because user lost tenant access;
- For missing scope/step-up.

**Rejection can take effect before expiry**, yet if a required layer errors and fails open, the guarantee breaks. Logging should distinguish **reason categories** without leaking secrets.

### 22.3. "Instant" When Requests Are Already In Flight

A request passes RS authorization at `t1`, then an admin revokes at `t2` before the business DB transaction commits at `t3`. If the requirement is **"zero commits after `t2`,"** checking the access token at `t1` is not enough. Bind authorization state to the **commit point** or use compatible transaction/consistency controls.

This matters critically for payments, transfers, resource deletions, and admin privilege edits. Document **in-flight behavior** explicitly in security requirements.

## 23. Common Mistakes

### 23.1. "A Valid JWT Signature Means the User Is Still Active"

**False.** Signatures verify issuance/integrity, not account/session/grant state newer than the token.

### 23.2. "Calling RFC 7009 and Getting HTTP 200 Means All RSs Blocked the Token"

**False.** 200 is not an ACK from every RS; invalid tokens also return 200 to prevent token enumeration. Enforcement lag depends on RS design.

### 23.3. "Revoking the Refresh Token Revokes All Held Access Tokens"

**Not by default.** It primarily blocks new token issuance; issued access tokens need separate mechanisms or must wait for expiry.

### 23.4. "Having `jti` Means a JWT Can Be Revoked Instantly"

**False.** `jti` is merely an identifier; a denylist/online state and enforced lookup must exist.

### 23.5. "The RS Only Needs to Check `session_version` Inside the JWT"

**False.** The version claim must be compared against an **authoritative current version** from a live/updated source; claims inside old JWTs don't update themselves.

### 23.6. "Changing the JWKS `kid` Invalidates Old Tokens"

**False.** Tokens signed with the old key keep verifying while RSs trust/cache that key. Key revocation carries broad impact and requires coordinated trust rollout.

### 23.7. "Opaque Tokens Are Always Revoked Immediately"

**False when an RS caches `active=true`** too long or an AS/introspection replica has not yet seen the revocation commit.

### 23.8. "Redis TTL Makes a Denylist Strongly Consistent"

**False.** TTLs only expire entries; replica lag, failovers, lost events, and stale negative caches can still let old tokens through.

### 23.9. "On AS Timeout, Let the Request Through Temporarily"

**Dangerous.** That is fail-open. When a required state check is unreachable, sensitive routes must fail closed per contract.

### 23.10. "Browser Logout Deletes Bearer Tokens on Attacker Devices"

**False.** Clearing cookies/local tokens does not delete exfiltrated copies; handle grants/tokens at AS/RS.

### 23.11. "DPoP or mTLS Replaces Revocation"

**False.** Sender constraints stop token-only replay, yet do not replace revocation decisions or live business authorization.

### 23.12. "Access Token `jti` Can Only Be Used Once"

**False for normal Bearer access tokens**: legitimate clients make many requests using the same access token. One-time semantics apply to credentials/proofs like authorization codes, rotated refresh tokens, or DPoP proof `jti`s within a replay window.

### 23.13. "Removing a User from a Tenant Automatically Strips Rights Because the JWT Has a Tenant Claim"

**False.** Signed claims are snapshots; you need fresh membership state or must wait for expiry. RSs must verify data ownership rather than trusting caller-supplied tenant headers.

### 23.14. "Sharing One Global `jti` Denylist Across All Issuers"

**Risky.** Token IDs can collide across issuers/token profiles. Bind keys to trusted issuer/purpose with clear policies.

## 24. Real-World Scenarios

**Scenario A — User Clicks Logout, JWT Still Works.**

Frontend wipes the access token from memory, yet an attacker copied the JWT earlier. Orders RS verifies only signature/`exp`; the token keeps working for 8 minutes.

**Analysis:** local logout does not revoke copies. If SLAs demand immediate blocking, add a denylist, online state, or equivalent; otherwise clearly disclose the expiry window.

**Scenario B — Admin Disables a Departed Employee's Account.**

AS halts logins and refreshes, yet a microservice with cached JWTs still serves data.

**Analysis:** determine whether disabling an account requires online account checks/propagation. For sensitive resources, fail closed when state is stale.

**Scenario C — Refresh Token Rotation Detects Reuse.**

Client A presents an old refresh token copied by an attacker post-rotation. AS revokes the family.

**Analysis:** great for blocking **new** access tokens, yet JWTs already issued under that family live until `exp` unless RSs check denylists/grants.

**Scenario D — RS Reads JWT Version Claim Without Querying Version Store.**

JWT carries `session_version=5`, AS bumps current version to 6; RS only checks the version claim is present.

**Analysis:** provides zero revocation enforcement; compare against a trusted, updated state source.

**Scenario E — AS Records Revoke and Broker Drops Event.**

DB holds REVOKED, yet producer crashes before publish, leaving a remote RS still accepting the token.

**Analysis:** transactional outbox, replay/snapshots, consumer watermarks, and lag/partition handling are needed.

**Scenario F — RS Caches `active=true` for 30 Minutes While JWT Expires in 5.**

Middleware reuses cached Authentication without re-checking token `exp`.

**Analysis:** severe bug; caching must never extend token lifetimes. Effective TTL must never exceed token lifetime per policy.

**Scenario G — Dropping Old Signing Key from JWKS Assuming All Old JWTs Died.**

One RS node caches keys for 10 minutes and keeps accepting tokens signed by the old key.

**Analysis:** JWKS trust updates/cache invalidation are distributed processes; emergency key revocation must be verified on every RS.

**Scenario H — Payments Access Token Used at Orders.**

JWT has valid signature/expiry and isn't denylisted, yet `aud=payments`.

**Analysis:** Orders must reject on audience. Revocation state never replaces audience validation.

**Scenario I — Token Has `orders.read` After User Left Tenant.**

RS trusts old tenant claim and exposes the former org's orders.

**Analysis:** business entitlement/membership state must update; denylist user/grant or use online authorization per SLA.

**Scenario J — Redis Revocation Store Errors, Java Falls Back to `false`.**

Code swallows exceptions and lets requests pass.

**Analysis:** the very control built to stop token theft gets turned off during attacks or outages. Fail closed, monitor latency, and return proper dependency errors.

**Scenario K — User's DPoP-Bound Token Is Copied.**

Attacker holds only the token string without the private key; RS demands valid DPoP proof.

**Analysis:** token-only replay is curbed, yet if the user is revoked, RS still needs state checks or expiry. If the attacker compromises both key and token, sender binding is not enough.

**Scenario L — Two Authorization Nodes Issue JWTs During Admin Revoke.**

One issuer reads active grant pre-commit and mints a token just as revoke commits.

**Analysis:** need ordering/version transactions and RS checks; never assume "AS returned success" rules out issuance races.

**Scenario M — Refund API Executing During Revoke.**

Access check occurs before admin disables user; business commit finishes afterward.

**Analysis:** "instant revocation" policies must specify in-flight requests/commit boundaries, never relying solely on JWT expiry.

## 25. Mandatory Security Test Suite

| Test Case | Expected Result |
| --- | --- |
| Valid, unexpired JWT with right issuer/audience | Evaluated against scope/resource policy |
| JWT with bad signature or JWS algorithm outside allowlist | RS rejects even without denylist |
| JWT with wrong `iss` or `aud` | RS rejects |
| JWT past `exp` | RS rejects despite old active caches/introspection |
| JWT `nbf` in the future | RS rejects per clock policy |
| JWT `jti` on denylist | RS rejects before `exp` |
| JWT missing `jti` when required by profile | RS rejects |
| JWT with `jti` matching another issuer | Does not mix revocation namespaces |
| JWT `jti` read before signature verification | Security test fails; never trust unverified claims |
| Denylist HMAC key rotated | Dual-lookup/version window honors still-valid revoke entries |
| Denylist record purged before `exp`+leeway | Test fails due to premature revocation expiry |
| Revoke access token T at AS | RS rejects within committed SLA |
| Revoke refresh token R while access token A unexpired | Test documents exact guarantee (never falsely assumes A revoked) |
| RFC 7009 revokes invalid token | Client infers nothing about status from HTTP 200 |
| Client unauthorized to revoke another's token | AS rejects or protects disclosure per contract |
| JWT `session_version` less than current version | RS rejects when online/version policy applies |
| RS cannot reach version store | Fails closed; never assumes session active |
| JWT issued concurrently with grant revocation | No privilege issued violating ordering/version policy |
| User account disabled | RS enforcement meets SLA and route risk |
| User leaves tenant Acme | Cannot read Acme records under current authority |
| Valid scope token targeting another tenant's record | RS rejects object authorization |
| Normal Bearer access token used across multiple requests | Not confused with rotated refresh token replay |
| Old refresh token reused post-rotation | AS handles token family per policy |
| DPoP proof `jti` reused | RS enforces DPoP's own replay defense |
| DPoP-bound token missing valid proof/key | RS rejects sender constraint |
| mTLS-bound token missing matching certificate | RS rejects |
| Introspection returns `active=false` | RS rejects token |
| Introspection returns HTTP 401 on wrong caller secret | Does not treat token as active; alerts caller error and fails closed |
| Introspection returns 5xx/timeout | Fails closed/circuit-breaks; never skips revocation check |
| Introspection cache valid while grant revoked | Lag stays within stated SLA or event invalidation works |
| Cache `active` outlives token `exp` | Test fails; prohibited |
| Redis replica lag post-revocation | RS never violates published consistency guarantee |
| Two RSs receive revoke event at different times | Lag/alerts/fallbacks follow policy |
| RS loses broker connection | Fails closed on routes demanding fresh state |
| Duplicate/out-of-order revocation events | Idempotent consumer, monotonic versions |
| AS DB commits revoke then producer crashes | Outbox/recovery eventually emits event |
| JWKS key withdrawn urgently | RS stops accepting key-signed tokens per incident plan |
| RS still caches compromised signing key | Node marked stale or fails closed per policy |
| Client gets 200 from revocation endpoint | Never assumes all RSs blocked automatically |
| API gateway bypassed | Backend still enforces trust/resource policies |
| OIDC logout only clears SSO cookie | Test proves separate access token lifecycle |
| User/admin clicks log out all | Session/grant/token scope and SLA measurable |
| Raw secret/JWT logged in request/revoke events | Security test fails |
| Foreign issuer's token sent to arbitrary AS | No fan-out, no token exfiltration |
| High-risk refund authorized before revoke, commits after | In-flight behavior matches contract |

### 25.1. Testing Across Layers

**Unit:** JWT validators for `iss`, `aud`, `exp`, `jti`, negative cache TTLs, version comparisons, HMAC encoding.

**AS Integration:** RFC 7009 revocation, refresh-token family rotation, introspection `active`, and caller authentication.

**Resource Server:** Spring Security filter chains, denylist lookups, token purpose, DPoP/mTLS bindings, scope/tenant/object ownership.

**Distributed Systems:** multiple RS/AS instances, database/Redis failovers, event outboxes/brokers, event ordering, JWKS cache refreshes, partitions.

**Incident Drills:** revoke a real unexpired test JWT, measure from AS commit to **last accepted request across every region**, simulating network and store faults.

**Business Transactions:** races between revocation and sensitive business commits; enforce rules for in-flight actions.

### 25.2. Do Not Merely Check That the Revoke Endpoint Returns 200

A weak test:

~~~text
POST /revoke -> 200 => PASS
~~~

A much stronger test:

~~~text
1. Issue JWT A with >5 minutes TTL remaining.
2. Call RS with A pre-revoke -> valid scope-permitted behavior.
3. Send revoke, wait for authoritative commit.
4. Re-call every RS/region with A prior to exp.
5. Record exact time rejection begins.
6. Drop broker/AS/store and retry per fail-closed policy.
7. Verify cache expiry, key rotation, and unrelated token types.
8. Compare observed timing against signed revocation SLA.
~~~

Never use production tokens as fixtures; keep test credentials in isolated environments and redact test logs.

## 26. Production Checklist for Self-Contained Token Revocation

1. **Define revocation targets:** access token, refresh token/family, OAuth grant, session, user/client, or tenant rights.
2. **Define guarantees:** halt new issuance, bounded expiry window, near-real-time, or online per-request; state max lag and in-flight semantics.
3. **Complete JWT validation:** signature/algorithm allowlist, trusted `iss`, matching `aud`, `exp`, `nbf`, token profile/type.
4. **Risk-appropriate AT TTL:** never pick long lifetimes just to avoid refreshes; measure AS load/latency and clock skew.
5. **Secure refresh tokens:** safe storage, rotation or sender constraints for public clients per policy, revoke family on reuse.
6. **Know RFC 7009 limits:** HTTP 200 does not prove immediate RS blocking; check AS support for access-token revocation.
7. **Safe denylist identities:** trusted issuer + `jti`/fingerprint, dedicated HMAC key, TTL until token can no longer be accepted.
8. **Never read `jti` before verifying the JWT:** avoid issuer, token-purpose, and key-space confusion.
9. **Authoritative session/grant versions:** RS must query current version or consume events; static claims alone never change.
10. **Resilient event-driven propagation:** outbox, idempotency, ordering/versioning, consumer watermarks, resync.
11. **Protected introspection:** RS caller auth, per-RS disclosure limits, exact audience/token type, no token oracle.
12. **Bounded caches:** cache TTL never exceeds `exp` or revocation SLA; never reuse stale `active=true` indefinitely.
13. **Fail closed when required state is missing:** AS timeouts/Redis failovers/broker partitions must not turn into allow.
14. **Key rotation with runbooks:** JWKS caching, `alg`/key trust, emergency compromise, and blast radius.
15. **Sender binding as needed:** DPoP/mTLS curbs copied-token replay without replacing revocation.
16. **Protect object-level authorization:** scope/tenant/ownership and entitlements at access time.
17. **Separate OIDC logout and token revocation:** browser sessions, OP SSO, BFF cookies, refresh grants, and RS JWTs have distinct lifecycles.
18. **Partition trust domains:** per issuer/RS/token type; never share an unnamespaced `jti` list.
19. **Safe credentials/telemetry:** never log raw bearer/refresh tokens or JWS assertions; audit events use non-secret IDs.
20. **Measure revocation effectiveness:** metrics from AS commit → RS deny, p95/p99/max, alerts on state lag.
21. **Test under disconnection:** cache invalidation, network partitions, version lookup failures, key withdrawal.
22. **Incident runbooks:** token theft, signing-key compromise, client credential compromise, account/tenant breach.
23. **Avoid overpromising:** technical docs and UI accurately state timing and scope for invalidating issued tokens.

## 27. References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint, refresh/access-token support, and response semantics.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, `nbf`, `iat`, `jti`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWT signature protection, `alg`, `kid`, and protected headers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token type/profile, issuer/audience/time/scope validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller authentication, token metadata, and caching considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth grants, access tokens, refresh tokens, and client roles.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token replay, refresh token protection, sender constraints, and security guidance.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access tokens, transport, `invalid_token`, and `insufficient_scope`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP-bound tokens, proof `jti`, and anti-replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens and client authentication.
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted issuer/discovery metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience and scope.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and OP/client authentication/session distinctions.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): session logout signaling; does not replace access token revocation.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT signature/claims validators and Spring configuration.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): access-token scopes do not replace record permissions.

**Key Takeaway:** **Self-contained JWTs enable independent Resource Server verification, yet cannot inherently know about a revocation event occurring after the token was signed.** Revoking a refresh token/grant at the AS **stops new token issuance**, without automatically invalidating JWT access tokens held by clients/attackers. Bounding the risk window requires **short `exp`** and, when business demands, adding a **token-ID denylist, session/grant versioning, online introspection, or controlled event propagation**, while managing **caching, clock skew, disconnections, and distributed consistency**. DPoP/mTLS reduces replay without replacing revocation; RSs must always check **issuer, audience, token type, scope, tenant, and per-resource permissions**.
