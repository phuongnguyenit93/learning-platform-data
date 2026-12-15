# Short Lifetime

Suppose the Invoice API accepts a **bearer access token** to read An's invoices. The token has a valid signature and the right `aud` and `scope`. An attacker obtains the **entire token string** from proxy logs or a compromised client. The attacker does not need An's password to try replaying the request:

~~~http
GET /api/invoices/INV-42 HTTP/1.1
Host: invoice.example.test
Authorization: Bearer <stolen-access-token>
~~~

If the token is still valid and not sender-constrained, the Resource Server (RS) **may accept the copied token**. When the token has a **short lifetime**, the attacker has **less time to abuse the copy**. Yet a token that lives for 3 minutes can still be replayed **immediately after theft**.

**First conclusion:** **Short lifetime is a control that *reduces the exploitation window* (exposure/replay window), not an absolute anti-replay mechanism.** To prevent someone else from using a copied token while it remains valid, you also need **sender-constrained tokens** (such as DPoP/mTLS), proper object-level authorization, transport and storage protection, and token/grant revocation where appropriate.

This **"Short Lifetime"** lesson belongs to the **Replay protection** chapter of the **Security Token Security Fundamentals** module. It explains:

- Why shortening an access token's lifetime reduces **token theft/replay** risk.
- How to understand `exp`, `nbf`, `iat`, clock skew, and when an RS rejects JWT/opaque tokens.
- Why lifetimes for **access tokens**, **refresh tokens**, **authorization codes**, **sessions**, and **DPoP proofs** are not identical.
- How to coordinate token TTLs with **issuer, audience, scope, introspection, revocation, refresh token rotation, and DPoP/mTLS**.
- How to pick risk-based TTL policies, Java/Spring Security illustrations, negative tests, and an operational checklist.

## 1. What Is Replay and How Far Does "Short Lifetime" Go?

A **replay attack** happens when a previously used or observed message or credential is **re-presented** so the system accepts it as a valid request. With an OAuth 2.0 Bearer token, an attacker can simply copy the token value and send it to the API. There is no need to alter JWT claims, forge signatures, or decrypt JWE.

### Distinguishing Scenarios

| Scenario | What the Attacker Has | How Short Lifetime Helps | What Else Is Needed |
|---|---|---|---|
| Bearer access token leaked via logs | Full token string | Shrinks how long the RS accepts the token | Redact logs, revoke, audience/scope, sender binding |
| MITM captures token due to misconfigured HTTP | Token in transit | Token expires sooner | **TLS** with server verification; never send Bearer over HTTP |
| Token copied on client machine | Access token in memory/storage | Narrows the window to use the copy | Storage hardening, BFF if suitable, DPoP/mTLS |
| Refresh token stolen | Long-lived refresh token | Short access token TTL is **not enough** | Refresh rotation, reuse detection, sender binding, family revocation |
| Signed DPoP proof replayed | A JWT proof for method/URI/token | Short proof TTL limits time window | `jti` replay store, `htm`/`htu`/`ath`, nonce policy |
| Payment POST repeated | Access token + old request | Blocked after token expiry | Idempotency key, transaction binding, business state |
| Authorization code intercepted before exchange | Authorization code | Short code TTL narrows use window | **Single use**, client binding, and PKCE |

**Do not confuse two types of replay:** (1) replaying a **credential/token** to bypass authentication/authorization, and (2) replaying a **business operation** such as a money transfer to cause a second side effect. A completely fresh token can still trigger a repeated POST unless the API enforces business idempotency.

### Foundational Threat Model

~~~text
Authorization Server (AS)
  |
  | issue access token A1, exp=T0+300s
  v
Client / BFF --- Authorization: Bearer A1 ---> Invoice API (RS)
     |
     +--- token leaked at T0+60s ---> Attacker
                                         |
                                         +-- replay at T0+65s  -> may succeed
                                         +-- replay at T0+299s -> may succeed
                                         +-- replay at T0+301s -> must be rejected
                                             (aside from configured valid clock leeway)
~~~

Lifetime does not make a token "single-use." If an access token is designed for multiple API calls, **the same valid token may serve multiple legitimate requests**; marking `jti` as seen and banning every subsequent call breaks normal functionality.

## 2. Whose "Lifetime" Are We Talking About?

When someone says "reduce token lifetime," first clarify **the credential, subject, and authority checking expiry**.

| Artifact | Issued/Set By | Purpose | Why TTLs Must Differ |
|---|---|---|---|
| **Access token** | AS per client/resource/scope policy | Client calls RS | Must be short to shrink the bearer replay window |
| **Refresh token** | AS when grant/client is permitted | Client obtains new access tokens | Can live longer but needs strong protection; needs idle/absolute lifetime and rotation/reuse policy |
| **Authorization code** | AS in OAuth Authorization Code Flow | Client exchanges code once at token endpoint | **Short and single-use**, PKCE/client binding |
| **Device code / user code** | AS in Device Authorization Grant | Lets device wait for user approval | `expires_in` fits UX; not an access token |
| **OIDC ID token** | OP | RP verifies authentication event | `exp` bounds ID token acceptance, **not** API access-token TTL |
| **DPoP proof JWT** | Client holding DPoP private key | Proves current request binds to key, method, URI, and token | **Very short, with `jti`/replay detection**; does not replace access-token lifetime |
| **RP/browser session** | Application / RP | Maintains browser session | Idle timeout / absolute timeout / logout distinct from token `exp` |
| **Introspection cache entry** | RS per policy | Reduces AS calls when checking opaque/reference tokens | TTL must be shorter than / never exceed token `exp` and must fit revoke SLO |

### Two Clocks

A system can run two validity mechanisms simultaneously:

- **Protocol validity:** JWT `exp`, `nbf`, AS token status, `expires_in` at issuance.
- **Application/session validity:** user session idle timeout, logout, disabled account, revoked grant, risk re-evaluation.

An unexpired `exp` **does not guarantee** the application session is still active; and an active session **does not allow** an RS to ignore an access token's `exp`.

### Should an API Decide Token TTL Itself?

**The AS is where issuance lifetime is decided** based on registration, scope, resource, grant, and policy. The RS is responsible for **verifying** expiry and may enforce an extra policy such as "accept only access tokens with lifetime at most L" if agreed between AS and RS.

Never allow a client to pass `expires_in=86400` to the token endpoint and treat that as entitlement to a one-day token; the AS must enforce its own policy. Resource Servers must also never trust a browser-sent `ttl` parameter to extend a JWT.

## 3. JWT `exp`, `nbf`, `iat`: Three Timestamps That Do Not Replace Each Other

Common JWT claims per **RFC 7519** use **NumericDate**, essentially seconds since the Unix epoch (UTC) for timestamps:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "invoice-api",
  "client_id": "invoice-web",
  "scope": "invoice:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000300,
  "jti": "access-token-id-example-01"
}
~~~

This is an **illustrative payload**, not a signed JWT. `exp - iat = 300 seconds` in the example **only holds when both claims genuinely describe issuance and expiration of the same token**. Never decode a payload without verifying the signature to make decisions.

| Claim | Meaning | Core Rule |
|---|---|---|
| **`exp`** | Token expiration time | RS **must not** accept when current time is **no longer before `exp`** (within small policy leeway if configured) |
| **`nbf`** | Not-before time | RS rejects token before `nbf` (minus small leeway) |
| **`iat`** | Issued-at time | Useful for token age / sanity checks; **does not replace `exp`** |
| `jti` | JWT identifier | Aids audit/denylist/dedupe per contract; **does not automatically make a token single-use** |
| `auth_time` (OIDC) | User authentication time | **Not `iat`**; used for re-authentication/step-up freshness per OIDC policy |

### Timing Invariants

With trusted current time `now` and a small permitted clock tolerance `δ`:

~~~text
Valid timing (simplified):
  exp exists under local profile
  now < exp + δ
  now + δ >= nbf     (when nbf is present)
  iat <= now + δ     (when iat is present/required by policy)
  exp > iat          (if profile uses both for token lifetime)

Optional stricter policy:
  exp - iat <= maximumIssuedLifetime
~~~

**Leeway can stretch the acceptance window beyond the published lifetime**; therefore, never pick an oversized `δ` just to mask bad clocks. For endpoints demanding strict boundaries, architectures may set `δ=0` or a small reviewed tolerance. RFC 7519 allows small leeway for clock skew, yet **does not mandate "must be 60 seconds."**

### Timestamps Are Seconds, Not Milliseconds

~~~text
iat = 1800000000   // Unix seconds
exp = 1800000300   // Unix seconds (300 s later)

Wrong:
  Instant.ofEpochMilli(exp)

Right:
  Instant.ofEpochSecond(exp)
~~~

A milliseconds/seconds conversion bug can make tokens appear immediately expired or stay valid far too long.

### Valid `exp` with Wrong `iss`/`aud` Must Still Be Rejected

~~~text
Token A:
  exp = future
  aud = invoice-api
  scope = invoice:read

Token B:
  exp = future
  aud = payroll-api
  scope = invoice:read

Invoice API:
  A -> may continue to remaining checks.
  B -> REJECT: wrong audience, even though unexpired.
~~~

An **unexpired** token is not valid at **every API**. Each RS must check issuer, audience, token type/profile, scopes, client/subject, signature or introspection, and object permissions.

## 4. Replay Window and Why Short Lifetime Only "Reduces Probability"

Suppose the AS issues a Bearer access token at `T_issue`, expiring at `T_exp`; an attacker copies the token at `T_leak`.

Without sender-binding, revocation, or extra controls, the remaining time the attacker **can attempt** to use the copy is:

\[
W_{\mathrm{replay}}=\max(0,T_{\mathrm{exp}}-T_{\mathrm{leak}})
\]

If the RS applies clock leeway `δ`, the worst-case acceptance window extends by `δ`. If AS/RS revokes early and every RS learns of the revocation, the effective window can be shorter; **the formula is only a simplified model**.

### Visual Example

Token issued at `T=0`; attacker steals it 60 seconds later:

| Token Lifetime | Expiration Time | Remaining Time to Replay If Unblocked |
|---|---:|---:|
| 1 hour | T+3,600 s | 3,540 s |
| 15 minutes | T+900 s | 840 s |
| 5 minutes | T+300 s | 240 s |
| 2 minutes | T+120 s | 60 s |

Values are **illustrative arithmetic**, not probabilities or universal TTL recommendations. If the attacker replays immediately at `T+61s`, all four tokens **are still valid** in this scenario.

### Replay Timeline Graph

~~~mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant C as Client
    participant X as Attacker
    participant RS as Resource Server
    AS-->>C: T0: issues Bearer A1 (exp=T0+300s)
    C->>RS: T0+10s: legitimate request
    Note over C,X: T0+60s: A1 leaks from logs
    X->>RS: T0+65s: replay A1
    RS-->>X: May return 200 if token/permissions still valid
    X->>RS: T0+301s: replay A1
    RS-->>X: 401 invalid_token (expired, assuming no leeway)
~~~

**Never infer from a short lifetime that data-loss risk is small:** within 60 seconds, an attacker can send **many parallel requests**. You still need rate limiting, least privilege, object-level authorization, monitoring, token binding, or transaction approvals based on sensitivity.

### Shrinking Permissions Alongside Shrinking Time

A token with `aud=invoice-api` and `scope=invoice:read` has a **smaller blast radius** than a token accepted across every API with admin rights, even with the same TTL. A token encrypted as JWE can still have its **raw ciphertext replayed** if it is Bearer.

Therefore, the standard strategy combines **short TTL + narrow audience + minimal scope + secure transport/storage + revocation/sender binding**.

## 5. Choosing Access-Token Lifetimes by Risk and Operational Needs

There is no single **universal mandatory lifetime** for every OAuth access token. AS/RS must weigh replay risk, device/client posture, API sensitivity, renewal capability, AS SLA, clock synchronization, and validation cost.

| Illustrative System Category | Example TTL for Discussion | Critical Complementary Conditions |
|---|---|---|
| Low-sensitivity read API via BFF | 10–15 minutes | TLS, server-side storage, narrow scope/audience |
| Sensitive API with browser clients | 2–5 minutes | BFF or sender-binding, strongly protected refresh, revocation SLO |
| Internal server-to-server workloads | 5–15 minutes | Workload identity, client authentication, mTLS/DPoP, and rotation |
| One-time financial approval action | A few-minute access token is **insufficient** | Transaction binding, fresh authentication, idempotency, and anti-fraud |
| Long-running offline/batch jobs | Short tokens with controlled renewal | Never mint "multi-day tokens" just for long jobs; checkpoint/retry |

**All numbers in the table are design examples**, **not normative TTLs from an RFC**. Different systems need different lifetimes; quantify data sensitivity, latency, outages, token issuance/refresh volume, and credential leakage risk before choosing.

### Context-Aware Policies

An AS can evaluate inputs such as:

~~~text
token_lifetime_policy(
  registered_client,
  grant_type,
  requested_resource,
  granted_scopes,
  sender_constrained_or_bearer,
  risk_class,
  session_policy
) -> approved_lifetime
~~~

The final decision must be enforced by the **trusted AS**. The RS can enforce an additional **maximum token lifetime** per contract to guard against an issuer misissuing overly long tokens or a client picking the wrong profile.

### Avoiding Tokens That Are "Short" Only on Paper

~~~text
AS returns:
  expires_in = 300

Actual JWT:
  iat = 1800000000
  exp = 1800086400   // 24 hours

BAD:
  Client trusts expires_in alone to think the token lives 5 minutes.
  Resource Server checks only exp so the token works all day.
~~~

This is an **inconsistent token issuance bug**. The AS must verify its issuance policy, the RS must verify `exp`/max lifetime properly, and integration tests should compare `expires_in` metadata against token claims/state when both are provided by the profile.

### Token TTL Must Never Depend on the Client Clock

Clients can use `expires_in` to **proactively renew before expiry**, yet **never decide token acceptance at the RS**. A browser with an altered clock, sleep, or resume must never cause an API to skip expiry checks.

## 6. AS Token Issuance: Binding `iat`, `nbf`, `exp`, and `expires_in`

When issuing a JWT, the AS must derive timestamps from a trusted, synchronized clock:

~~~text
now = trusted AS clock
lifetime = policyFor(client, scope, audience, grant)   // e.g. 300s

iat = now
nbf = now                          // or per profile
exp = now + lifetime

OAuth token response:
  access_token = signed JWT or opaque reference
  token_type = Bearer / profile
  expires_in = lifetime (if provided)
~~~

### Illustrative OAuth Token Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<redacted-access-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoice:read",
  "refresh_token": "<redacted-refresh-token>"
}
~~~

`refresh_token` is **optional**, depending on grant, client, and policy. Never assume every token response includes a refresh token or that the refresh token also expires in 300 seconds. **`expires_in` in the token response describes the access token's lifetime**, not the refresh token lifetime or OIDC browser session lifetime.

### Protecting Issuance Across Multiple Nodes

- **Synchronize AS clocks** across regions/nodes; never issue tokens with `exp` in the past or lifetimes outside policy.
- Enforce **client registration, audience/resource indicator, scope, and grant type** before choosing TTL.
- Never let a client dictate `exp` from untrusted input.
- If issuing **opaque tokens**, the AS stores/enforces expiry in token state and returns `active=false` via introspection upon expiry per contract.
- Sign JWTs per the right **alg/key/issuer profile**; well-formed `iat`/`exp` values cannot replace a signature.
- If using the **RFC 9068** JWT access token profile, comply with all corresponding claims, token type, and validation requirements.

### Authorization Codes Also Have a "Short Lifetime" but Differ from Access Tokens

An authorization code in the Authorization Code Flow typically has a very short validity and must be **single-use**, bound to the client, redirect URI, and PKCE verifier by design. **Short TTL alone does not stop an attacker from exchanging a stolen code before the client.** Likewise, device codes and user codes carry `expires_in` to bound the user authorization session, yet cannot replace code binding, user approval, and polling rules.

## 7. Offline JWTs vs. Opaque Tokens: Same Expiry Goal, Different Enforcement

A **JWT access token** can carry `exp` directly in its payload; after checking signature and profile, the RS decides acceptance locally. An **opaque access token** is usually just a reference, so the RS asks the AS via introspection or an agreed validation mechanism.

| Aspect | Offline-Validated JWT Access Token | Opaque/Reference Token via Introspection |
|---|---|---|
| **Where is expiry?** | `exp` inside signed JWT | Token state/metadata at AS; introspection may return `exp` |
| **Who confirms validity?** | RS verifies signature, `exp`, `nbf`, and claims | AS returns `active`; RS verifies response/trust contract and claims |
| **Revocation before expiry** | Not automatic when purely offline; needs denylist/event/introspection | AS can return `active=false`, subject to cache/availability |
| **Scope/audience changes post-issuance** | Old token claims don't update automatically; RS needs extra policy or new token | AS can reflect dynamic state per introspection contract |
| **During AS outage** | RS can still verify already-issued unexpired JWTs | Cannot introspect new tokens without a valid cache |
| **Replay risk** | Unexpired Bearer copy can be used | Same, while active and Bearer tokens are accepted |

### JWT Signatures Do Not Stop Replay

~~~text
JWT token A1:
  signed by AS, valid iss/aud/scope/exp

First legitimate request:
  GET /invoices/INV-42 with A1
  -> 200

Attacker copies exact A1:
  GET /invoices/INV-42 with A1
  -> may also be 200 before exp

RS verifies signature both times:
  signature == valid for both requests.
~~~

A signature proves the token **was not altered by someone lacking the signing key**, not that **the current request actually came from the original client**. Binding a token to the sender requires proof-of-possession.

### Opaque Introspection Also Does Not Automatically Stop Replay

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<percent-encoded-access-token>&token_type_hint=access_token
~~~

Response while the AS still considers the token active:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "exp": 1800000300,
  "client_id": "invoice-web",
  "sub": "user:an"
}
~~~

**`active=true` is not proof that the token was never copied.** It only states that the AS considers the token active per contract at check time. The RS still needs right audience, issuer, token type/purpose, scope, subject/tenant/object, and sender proof if configured.

If the AS returns `{"active":false}`, the RS **must not** allow the API call. If introspection fails with an HTTP/TLS/timeout error, never treat that failure as `active=true`.

## 8. Introspection Caching and Revocation Alter the Replay Window

An access token with a 5-minute TTL that an RS **wrongly** caches as `active=true` for 1 hour creates a flaw: the RS relies on a **stale decision** instead of enforcing expiry or revocation.

### Timeline of a Revoked Token

~~~text
T0=10:00:00  AS issues opaque A1, expires at 10:05:00.
T1=10:00:30  RS introspects -> active=true; cache TTL 30s.
T2=10:00:35  User/security team revokes A1 at AS.
T3=10:00:40  Attacker replays A1.
              RS still caches active=true -> may still accept.
T4=10:01:01  Cache expires, RS re-introspects -> active=false.
              Attacker is rejected.
~~~

**If the system requires blocking revoked tokens within 10 seconds, a 30-second active cache without invalidation fails**, even if the original token has a 5-minute TTL. Choose TTLs based on your **revoke propagation SLO**, AS capacity, and replay risk.

### Two Distinct Deadlines

When caching `active=true`:

1. **Token expiration deadline:** `exp` confirmed by the AS (if provided in the response) or the trusted lifetime of token state.
2. **Introspection response cache deadline:** `now + cacheTtl`, which must never exceed token expiry and must respect HTTP `Cache-Control` / AS contract.

A conservative design formula when `exp` is present:

\[
TTL_{\text{usable}}
=\max\left(0,\min\left(
TTL_{\text{configured}},
T_{\text{exp}}-T_{\text{now}}-\Delta
\right)\right)
\]

where `Δ` is a reviewed safety margin for clock skew, network latency, and operation time. **RFC 7662 forbids caching an introspection response past `exp` when `exp` is present.** If the response omits `exp`, the system needs an explicit contract; never pick an unbounded cache.

### Key Cache Decisions by Token and RS Context

Never use a single global cache keyed solely by `token` when **the AS may return different claims depending on the RS's permissions**. Key entries with:

~~~text
CacheKey {
  tokenDigest: HMAC(serverCacheKey, accessTokenBytes)
  trustedIssuer: "https://auth.example.test"
  rsIdentity: "invoice-api"
  expectedAudience: "invoice-api"
  policyVersion: "v3"
}
~~~

Never place **raw bearer tokens in logged cache keys**. Cached results remain sensitive data requiring ACLs, TTLs, and eviction. When the AS revokes a token and the RS receives an invalidation event, **invalidate or mark terminal** so a delayed in-flight introspection response cannot overwrite the new state.

### Can You Use the Cache During an AS Outage?

**Only if policy permits and the cache entry has not expired**, never extending `active=true` beyond `exp` or the revoke-lag SLO. For highly sensitive APIs, fail closed if fresh status cannot be verified. This is an availability-vs-security trade-off, not a bug to "fix" by letting every request pass.

## 9. Refresh Tokens: Enabling Longer UX While Creating New Attack Surface

Access tokens lasting 3–5 minutes expire frequently. To avoid prompting users to sign in repeatedly, some OAuth clients receive a **refresh token** to request new access tokens per AS policy.

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as Client / BFF
    participant AS as Authorization Server
    participant RS as Resource Server
    Client->>AS: Auth code + PKCE or appropriate grant
    AS-->>Client: Access A1 (TTL=300s) + Refresh R1 if permitted
    Client->>RS: Use A1 to call API
    RS-->>Client: 200 if A1 and permissions valid
    Note over Client: Near expiry, proactively renew
    Client->>AS: POST /token grant_type=refresh_token, R1
    AS->>AS: Verify client, grant, expiry, and rotation/reuse policy
    AS-->>Client: Short-lived Access A2 + Refresh R2 (if rotated)
    Client->>RS: Use A2 for new requests
~~~

**Note:** Not every client/grant receives a refresh token, and rotation behavior depends on the AS. A **public client** cannot rely on an embedded app secret to protect refresh tokens the way a confidential backend does.

### Short Access Tokens and Long Refresh Tokens Must Be Managed Differently

| Property | Access Token | Refresh Token |
|---|---|---|
| Typical lifetime | Kept short to shrink replay window | May be longer per policy, but never infinite |
| Target recipient | Resource Server | **Token endpoint**, never sent to APIs |
| Permission bounds | Audience, scope, resource, subject/client | Bound to client/grant/family, AS policy |
| Replay threat | Stolen Bearer calls API until `exp`/revoke | Stolen refresh token can mint **many access tokens** |
| Extra defenses | DPoP/mTLS, audience, scope, revocation | Rotation, reuse detection, sender binding, secure storage, family revocation |
| Revocation | Revoke token / denylist / introspection | Revoke refresh token, family, or grant per policy |

### Refresh Token Rotation and Reuse Detection

Suppose:

~~~text
AS issues refresh token R1.
Client uses R1 -> AS issues R2 and marks R1 consumed.

Attacker reuses R1:
  AS detects reuse of consumed token per family policy.
  AS can revoke the entire family/grant, forcing re-authorization.
~~~

Reuse detection reduces the risk of **a stolen refresh token continually minting new tokens**, yet requires atomic/transactional family state to prevent races when concurrent refresh calls happen.

**Rotation does not prevent replaying an unexpired access token `A1`.** If an attacker already copied `A1`, they do not need `R1` to call the Invoice API before `A1` expires.

### Idle Timeout and Absolute Lifetime

A refresh token policy can enforce:

- **Idle lifetime:** the refresh token/grant becomes invalid if unused for longer than a set period.
- **Absolute lifetime:** the grant/refresh credential expires outright even if the client refreshes continuously.
- **Rotation:** swap the refresh token on every use and detect reuse.
- **Scope/consent/session constraints:** disallow refresh if the user logged out, the account was disabled, the grant was revoked, or policy requires re-authentication.

**Never let refresh rotation extend a grant indefinitely just because access tokens are short.** Separate **access TTL**, **refresh idle/absolute bounds**, and **RP/OP session lifetime**.

### A Stolen Refresh Token Is More Urgent Than "Waiting for the Access Token to Expire"

When refresh token exposure is suspected, act on the AS grant/refresh family and revoke related access tokens within RS capabilities. Cutting access TTL to 60 seconds while leaving an exposed refresh token active for months **does not eliminate sustained exploitation**.

## 10. DPoP/mTLS: Blocking Copied Tokens Even Within Their Lifetime

**Short lifetime shrinks the usage window; sender-constrained tokens stop a token from being used by anyone who cannot prove key possession.**

### DPoP (RFC 9449)

DPoP enables a client to prove **proof-of-possession of a private key** via a JWT proof bound to the HTTP request and access token.

An illustrative proof JWT payload:

~~~json
{
  "jti": "proof-unique-random-001",
  "htm": "GET",
  "htu": "https://invoice.example.test/api/invoices/INV-42",
  "iat": 1800000010,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-provided-nonce-if-required>"
}
~~~

`nonce` appears when provided/required by the server under the DPoP nonce mechanism; not every DPoP proof carries a nonce.

A DPoP-bound access token can carry key thumbprint `cnf.jkt` (JWT access token or introspection response per profile). The RS must:

1. Verify the **proof signature** with the right public key and confirm the thumbprint matches the token binding.
2. Verify `htm` matches the actual HTTP method.
3. Verify `htu` matches the target URI per DPoP normalization rules.
4. Verify `iat` falls inside the **proof freshness window**, plus `nonce` when required by policy.
5. Verify `jti` has not been reused within the applicable window.
6. Verify `ath` matches the hash of the **access token being presented** at the Resource Server.
7. Still verify access token `exp`, `iss`, `aud`, `scope`, and business permissions.

**An attacker holding only a copy of the access token** without the private DPoP key cannot easily forge a valid proof for a new request. However, if the attacker steals both the token and DPoP private key, or abuses a compromised signing oracle/endpoint, sender-binding may not stop them.

### Replaying a DPoP Proof Must Also Be Blocked

~~~text
Attacker captures both:
  access_token = A1
  DPoP proof   = P1 for GET /invoices/INV-42

P1 has:
  jti = J1
  iat = T

If RS accepts identical proof repeatedly within its time window:
  replay of P1 may succeed.

Correct RS:
  verify proof signature/binding/time
  reject duplicate jti according to replay-store policy
  optionally enforce nonce/challenge
~~~

**A short DPoP proof TTL without checking `jti`/nonce per profile still allows replaying the same proof inside the window.** Conversely, the replay store needs to apply only to **proof `jti`**, never marking **access-token `jti`** as single-use.

### mTLS Certificate-Bound Tokens (RFC 8705)

With mTLS, the AS can issue an access token bound to a **client certificate**, typically expressed as `cnf.x5t#S256`. The RS checks that the client's TLS certificate on the request has a thumbprint matching the token binding.

~~~text
Stolen token string A1:
  no matching mTLS client private key/certificate
  -> RS rejects request despite A1 not yet expired.

Legitimate client:
  A1 + matching mTLS client certificate
  -> may proceed to issuer/audience/scope/authorization.
~~~

**TLS between a proxy and the RS changes the trust boundary**: if TLS terminates at a gateway, the RS must trust certificate information only over a protected proxy-to-backend channel, stripping/overwriting Internet-originated headers. Never accept free-form `X-Client-Cert` headers from callers as proof.

### DPoP/mTLS Do Not Replace Access-Token Expiry

Sender-constrained tokens still require a **reasonably short `exp`**, revocation, and minimal scope/audience. Client keys can leak or be misused; proof-of-possession adds one anti-replay layer rather than granting infinite validity.

## 11. Short Lifetime on Authorization Codes, Nonces, and One-Time Transactions

Some credentials are **consumed exactly once**; they require short lifetimes, yet their anti-replay rules **differ** from multi-request access tokens.

### Authorization Codes

~~~text
AS issues authorization code C1:
  expires_at = T0 + short window
  bound_to = client_id, redirect_uri, PKCE challenge, grant context

Token exchange #1:
  C1 + correct client auth/PKCE -> success; C1 becomes consumed.

Token exchange #2 (same C1):
  MUST reject reuse, even if expires_at not reached.
~~~

RFC 6749 recommends a **short authorization code lifetime of at most 10 minutes**; many ASs pick even shorter windows. **PKCE (RFC 7636)** further binds the code to `code_verifier`. Short TTL alone without single use/PKCE leaves codes exposed to interception.

### OAuth `state` and OIDC `nonce`

`state` lets the client correlate the authorization response with the original request and mitigate CSRF/login mix-up by design. OIDC `nonce` binds the ID token to the authentication request per flow/profile.

- Generated with a CSPRNG, unpredictable, and bound to **one transaction**.
- Carries a **TTL** and is **consumed** properly once the callback completes.
- Never accept stale callbacks or `state`/`nonce` from another tab or session.
- Never reuse one static `nonce`/`state` across all login requests.
- Run issuer binding, PKCE, and redirect URI validation alongside them; never treat `state`/`nonce` as replacements.

### Business Idempotency Differs from Single-Use Tokens

~~~http
POST /api/payments HTTP/1.1
Host: payments.example.test
Authorization: DPoP <redacted-access-token>
DPoP: <redacted-proof-jwt>
Idempotency-Key: payment-intent-unique-42
Content-Type: application/json

{"amount":1200000,"currency":"VND","beneficiary":"approved-account"}
~~~

A short-lived access token and valid proof **do not automatically prevent two identical payment commands**. The server needs an **idempotency key**, payment-intent state, amount/beneficiary binding, and double-spend/retry defenses. Conversely, an idempotency key **is not a mechanism to stop an attacker from using a stolen access token to read other data**.

### Step-Up Authentication and Freshness

For sensitive actions, an RP can request OIDC `max_age` or an appropriate ACR and verify **`auth_time`**. **A recent access token `iat` does not prove the user just re-authenticated**; a refresh token can mint a fresh access token even though the authentication event is hours old.

Short lifetime and user re-authentication freshness are **two separate policies**:

~~~text
Access token expiry:
  "How long is the API-calling credential still alive?"

OIDC auth_time/max_age:
  "When did the user last actively authenticate?"

Transaction approval:
  "Did the user explicitly approve this specific operation?"
~~~

## 12. Clock Skew, Drift, and Time Synchronization Requirements

If the AS and RS have drifted clocks, short-lived tokens easily suffer **false rejections** or **post-expiry acceptance**. This is why deployments require **time synchronization**, without introducing oversized clock leeway.

### Skew Scenarios

~~~text
AS correct clock:  T0 = 12:00:00
Token iat:         12:00:00
Token exp:         12:02:00

RS clock ahead +35s:
  Token is treated as expired earlier than AS intended.

RS clock behind -35s:
  Token may be accepted 35s past expiry.

If RS adds 60s leeway:
  Worst-case replay window can be further extended.
~~~

**Never assume "skew=60 seconds" is safe when access token TTL=60 seconds.** Leeway can drastically expand the effective acceptance window relative to policy lifetime. Measure actual drift, use secure NTP/time sync, and choose the smallest reasonable leeway.

### At What Processing Point Is `exp` Checked?

An RS normally checks access tokens **at the start of an HTTP request**. If an already-accepted request takes longer than `exp` to finish, it may complete depending on architecture; JWT expiry does not automatically roll back a database transaction at the exact second of expiration.

For long-running or high-impact operations:

- Re-check **permissions and transaction state** before commit when required by the threat model.
- Never allow **new requests** to start with an expired token.
- Enforce **max request processing time**, cancellation, and transaction timeouts.
- Avoid "the token was accepted at T0 so allow infinite data streaming" when business rules require continuous authorization reassessment.

### Monotonic Clocks vs. Wall Clocks

JWT `exp` is represented as a **UTC wall-clock timestamp**, requiring a synchronized system clock. A **monotonic clock** is useful for measuring elapsed time, timeouts, or refresh backoff; it cannot directly replace JWT NumericDate.

Clients can compute renewal deadlines from `expires_in` using monotonic elapsed time to resist system clock jumps, yet **the RS still evaluates token expiry** using its trusted server clock. Never let a client-controlled `Date` header, request timestamp, or local timezone determine `now` at the RS.

### When Server Time Becomes Anomalous

If drift grows large or a clock jumps backward/forward unexpectedly:

1. Mark the node unhealthy or restrict issuance/validation per policy.
2. Alert the time synchronization service and verify trusted NTP/time sources.
3. Never automatically widen clock skew to minutes or hours to "silence errors."
4. Verify acceptance across all RS replicas and regions, not just a single test node.

**Short lifetime only works if all participants enforce consistent, controlled time rules.**

## 13. Java 17: Checking Lifetime on an **Already-Verified** Token

The example below illustrates **Invoice Resource Server policy**, not a JWT parser. A `VerifiedAccessToken` object **is constructed only after** a JWT/JOSE library has verified signature, issuer/key/algorithm/token profile, or after the RS uses a trusted introspection adapter that authenticated the AS and validated the response.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record VerifiedAccessToken(
    String issuer,
    String subject,
    String clientId,
    Set<String> audiences,
    Set<String> scopes,
    Instant issuedAt,
    Instant notBefore,
    Instant expiresAt,
    String tokenType,
    String tokenId
) {}

record AccessTokenPolicy(
    String expectedIssuer,
    String expectedAudience,
    String requiredScope,
    String expectedTokenType,
    Duration maximumIssuedLifetime,
    Duration allowedClockSkew
) {}

final class AccessTokenLifetimeEvaluator {

    static boolean permitsInvoiceRead(
            VerifiedAccessToken token,
            AccessTokenPolicy policy,
            String expectedSubject,
            Clock clock) {

        Objects.requireNonNull(token);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(clock);

        Instant now = clock.instant();
        Duration skew = policy.allowedClockSkew();

        // Claims have already passed cryptographic/trust contract verification.
        if (!policy.expectedIssuer().equals(token.issuer())) {
            return false;
        }
        if (token.audiences() == null ||
            !token.audiences().contains(policy.expectedAudience())) {
            return false;
        }
        if (token.scopes() == null ||
            !token.scopes().contains(policy.requiredScope())) {
            return false;
        }
        if (!policy.expectedTokenType().equals(token.tokenType())) {
            return false;
        }
        if (!Objects.equals(expectedSubject, token.subject())) {
            return false;
        }

        // This example policy requires both iat and exp.
        if (token.issuedAt() == null || token.expiresAt() == null) {
            return false;
        }
        if (!token.expiresAt().isAfter(token.issuedAt())) {
            return false;
        }

        Duration issuedLifetime =
            Duration.between(token.issuedAt(), token.expiresAt());
        if (issuedLifetime.compareTo(
                policy.maximumIssuedLifetime()) > 0) {
            return false;  // AS must not issue overly long tokens.
        }

        if (token.issuedAt().isAfter(now.plus(skew))) {
            return false;  // iat is too far in the future.
        }

        // When skew = 0: now >= exp => expired.
        // With skew > 0, acceptance may extend by skew.
        if (!now.minus(skew).isBefore(token.expiresAt())) {
            return false;
        }
        if (token.notBefore() != null &&
            token.notBefore().isAfter(now.plus(skew))) {
            return false;
        }

        // Invoice ownership/tenant rights must still be checked separately.
        // Sender proof/revocation state are not checked by this method.
        return true;
    }

    private AccessTokenLifetimeEvaluator() {}
}
~~~

### Example Policy

~~~java
AccessTokenPolicy invoicePolicy = new AccessTokenPolicy(
    "https://auth.example.test",
    "invoice-api",
    "invoice:read",
    "Bearer",
    Duration.ofMinutes(5),
    Duration.ofSeconds(10)
);

boolean tokenAcceptable =
    AccessTokenLifetimeEvaluator.permitsInvoiceRead(
        verifiedAccessToken,    // Must come from verified JWT / introspection only.
        invoicePolicy,
        expectedUserSubject,
        Clock.systemUTC()
    );
~~~

`verifiedAccessToken` and `expectedUserSubject` are supplied **by previously authenticated system components**, never from caller-supplied body/header inputs.

### Understanding the Code's Limitations

1. **No JWS verification in the snippet.** If an attacker can instantiate `VerifiedAccessToken` from an unsigned JWT payload or HTTP JSON, all timing checks are meaningless.
2. **`expectedTokenType` must be clearly defined per token profile.** The string `Bearer` describes how a token is presented, not proof that the token is an OAuth access token rather than a refresh or ID token; the adapter must verify purpose/`typ`/contract at the trust layer.
3. **`expectedSubject` is used for a user-delegated invoice route.** For `client_credentials`, do not fabricate an end-user subject; enforce a dedicated **M2M policy** and client/workload authorization.
4. **The policy constructor must validate** that maximum lifetime and skew are non-negative and issuer/audience/scope are non-blank, avoiding negative or unbounded skew.
5. **`Duration.between(iat, exp)`** is meaningful only if `iat` and `exp` come from an AS-trusted token; verify clock sources and formats too.
6. **Checking `exp` with leeway** can accept a token past `exp` up to `skew`. For strict expiry, choose `Duration.ZERO` per policy.
7. The method does not verify **DPoP/mTLS**, revocation state, business idempotency, rate limits, or permission on a specific invoice.
8. On long requests, account for start vs. commit time and transaction policies; this method does not halt an in-flight operation at the instant `exp` passes.

### Example Results with a Fake Clock

~~~text
Issued:   T0
Expires:  T0 + 300s
Skew:     10s
Lifetime policy: max 300s

now = T0 + 100s => timing passes
now = T0 + 300s => may pass only due to configured skew
now = T0 + 310s => rejects (boundary now == exp+skew)
now = T0 + 500s => rejects

Issuer, audience, scope, subject, and token purpose must still be valid.
~~~

**Never use configured leeway as a "grace period for clients to refresh" outside policy.** Clients should renew proactively **before** expiry; the RS should not tolerate stale tokens to hide refresh bugs.

## 14. Spring Security Resource Server: Validation and Maximum Lifetime Configuration

With **Spring Security 6.x**, applications can configure a JWT decoder from a **trusted issuer/JWKS URI**. The library handles signatures and timestamps via validators; the application adds **audience** and **maximum issued lifetime** per local contract.

### Java Spring Security Example (Illustrative)

~~~java
import java.time.Duration;
import java.time.Instant;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class InvoiceJwtValidationConfig {
    private static final String ISSUER =
        "https://auth.example.test";
    private static final String JWKS =
        "https://auth.example.test/.well-known/jwks.json";
    private static final String AUDIENCE = "invoice-api";

    @Bean
    NimbusJwtDecoder jwtDecoder() {
        // Issuer/JWKS here must be trusted config, NOT a URL
        // read from an unverified token or client request.
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS).build();

        OAuth2TokenValidator<Jwt> audienceAndLifetime = jwt -> {
            Instant iat = jwt.getIssuedAt();
            Instant exp = jwt.getExpiresAt();

            if (jwt.getAudience() == null ||
                !jwt.getAudience().contains(AUDIENCE) ||
                iat == null || exp == null ||
                !exp.isAfter(iat) ||
                Duration.between(iat, exp)
                    .compareTo(Duration.ofMinutes(5)) > 0) {

                return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token profile/lifetime not accepted",
                        null));
            }
            return OAuth2TokenValidatorResult.success();
        };

        // Pick a SPECIFIC skew per policy; avoid wide defaults.
        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(Duration.ofSeconds(10)),
                new JwtIssuerValidator(ISSUER),
                audienceAndLifetime
            ));

        return decoder;
    }
}
~~~

### Additional Production Requirements

- **Token type/profile:** if using RFC 9068 JWT access tokens, verify `typ=at+jwt` and issuer profile/algorithm/key requirements; never accept an ID token as a bearer access token.
- **Algorithm allowlist:** lock decoder/signature verification to AS-registered algorithms to prevent algorithm/key confusion; look up unverified `kid` headers only in **trusted JWKS/keyrings**.
- **Authorization:** passing the JWT filter is insufficient; controllers/services/repositories must check scopes, roles, `aud`, tenant, and object ownership.
- **Client/subject:** distinguish `client_credentials` from user-delegated grants, verifying binding where required by the API.
- **Revocation:** offline JWT validation **does not automatically learn of revocations**; pair appropriate TTLs with denylist/introspection/event policies when required.
- **DoS and availability:** bound JWKS fetches, parser sizes, timeouts, and key rotation; never fetch keys from arbitrary token-supplied URLs.
- **If using OAuth2 Resource Server auto-configuration**, ensure custom validators do not drop required profile validators. The example above explicitly includes timestamp/issuer/custom; teams must review the full production policy.

### A Very Common Timing Misconfiguration

~~~text
AS:
  access token lifetime: 2 minutes

RS:
  default JWT timestamp tolerance: 60 seconds

Consequence:
  Token may be accepted for almost 3 minutes,
  undermining part of the 2-minute replay-window target.
~~~

This is a **design warning**: frameworks may use default tolerances that differ from your requirements. Check the **exact default of your library version** and test at `exp-1s`, `exp`, and `exp+δ`.

## 15. Combining Short Lifetime with Key Rotation, Logout, and Revocation

An expired token and a revoked token are two different states:

~~~text
Expiry:
  token reaches exp;
  RS must reject based on time validation.

Revocation:
  AS/issuer marks token/grant invalid before exp;
  RS must become aware through its enforcement mechanism.

Logout:
  RP/OP session is terminated;
  existing access token may still be valid unless separately rejected.

Key rotation:
  signing/encryption keys change;
  old tokens may remain valid under retained verification keys
  unless revoked/expired by policy.
~~~

### Does Logout Immediately Block Stolen Tokens?

**Not automatically.** Clearing cookies and terminating the RP session does not revoke a copy of an access token an attacker already captured. Even if the app revokes the refresh token, an attacker holding the **old access token** can replay it for its remaining lifetime unless the RS learns the token was revoked or the token is sender-constrained.

A 2-minute access token limits risk, yet if policy requires "log out all devices and block API calls within 5 seconds," a 2-minute TTL alone **misses the SLA**. Coordinate revocation propagation, RS denylists/introspection, and session/grant invalidation.

### Key Rotation Is Not Expiry or Revocation Either

An RS can keep using an old public signing key to verify unexpired JWTs; that is normal **staged key rotation**. If a signing key is compromised, you may need to stop trusting that key early, revoke affected tokens, and run an emergency procedure—not merely "wait for tokens to hit `exp`."

For JWE, old keys may need to remain **decrypt-only** for unexpired tokens. Deleting decryption keys early causes outages rather than compliant OAuth revocation.

### Never Use Token Lifetime to Excuse Missing Object-Level Authorization

A token valid for only 60 seconds that carries `admin:*` and a broad `aud` remains dangerous. An attacker can abuse that copy within **seconds** to read or delete data in bulk. Key protections:

- Narrow audience per RS.
- Minimal functional scopes.
- Check subject/client/grant/tenant.
- Object ownership and business rules at the API.
- Rate limiting and abuse monitoring per account/client/resource.
- Sender-binding and transaction-specific approval when appropriate.

### Multi-Region Consistency for JWT Expiry

Suppose RS A's clock is accurate while RS B lags 90 seconds behind. A JWT access token expired at RS A may be wrongly accepted at RS B. That is a **configuration/time-drift incident**, not a valid OAuth feature.

Architectures need NTP/time monitoring, consistent security leeway policies across RSs, regional failover testing, and drift alerts before drift widens the replay window.

## 16. Anti-Patterns That Undermine "Short Lifetime"

| Anti-Pattern | Why Is It Dangerous? | Replace With |
|---|---|---|
| **5-minute AT TTL, yet RS skips checking `exp`** | Tokens work indefinitely | JWT/introspection validation and expiry tests |
| **RS takes `now` from client request** | Attacker adjusts time | Trusted RS clock |
| **Clock leeway as large as lifetime** | Effective replay window expands substantially | Time sync and small, reviewed skew |
| **Client sends `expires_in` and AS trusts it** | Client extends its own tokens | AS selects TTL per registration/risk policy |
| **AS returns `expires_in=300` while JWT `exp` is one day** | Inconsistent and exploitable | Issuance integration tests and RS max lifetime |
| **JWT decoded without verifying signature** | Attacker alters `exp`/`scope`/`sub` | JOSE SDK verifying signature/alg/issuer/key |
| **Valid JWT `exp` without checking audience** | Cross-API token substitution | Exact audience validation |
| **Substring scope check** | `read-all` wrongly matches `read` | Tokenize scopes and match exact values |
| **JWE encrypted so checks skipped** | Encryption does not replace issuer/aud/authz | Decrypt + verify profile + claims |
| **Introspection `active=true` cached past expiry** | Revoked/expired tokens accepted | TTL never exceeds `exp`; policy/AS contract |
| **AS outage → "temporarily skip checks"** | Fails open during attack window | Fail closed or valid cache per policy |
| **Refresh token with no idle/absolute limit** | Stolen refresh credential persists indefinitely | Rotation/reuse detection/revocation and bounds |
| **Refresh token in XSS-exposed JS storage** | Long-lived credential stolen | BFF/secure storage and XSS mitigation per architecture |
| **Short DPoP proof TTL without checking `jti`** | Signed proof replayed inside window | Replay cache, nonce, `htm`/`htu`/`ath` |
| **Banning access-token `jti` on second request** | Breaks multi-use tokens | Distinguish multi-use ATs from single-use proofs/codes |
| **Seeing fresh access token ⇒ user just did MFA** | Confuses `iat` with OIDC `auth_time` | Check `auth_time`/ACR and step-up |
| **Extending lifetimes whenever AS times out** | Increases risk right when validation weakens | AS HA/backoff/circuit breaker, fail closed |
| **Concurrent refreshes without rotation race control** | False reuse detection revokes token family | Single-flight/atomic rotation and retry policy |
| **Long tokens so batch jobs never interrupt** | Hours/days of theft exposure | Workload renewal and checkpoints |
| **Logout deletes cookie without revoking tokens** | Stolen bearer copy still works | Coordinated AS/RS revocation per SLA |
| **Fresh token on every payment POST retry** | Transaction may execute twice | Idempotency/transaction binding |
| **Ignoring drift across RS replicas** | Some nodes accept expired tokens | Multi-region time synchronization/metrics |

**Short lifetime is a policy parameter, not a standalone shield.** A system missing audience/scope/object authorization or leaking refresh tokens remains insecure even if TTL drops from 15 minutes to 5 minutes.

## 17. Rolling Out a New TTL Policy: Rollout, Observability, and Incident Handling

Cutting access-token TTL from 30 minutes to 5 minutes can increase token-endpoint calls, refresh token rotations, and `401 invalid_token` rates if clients fail to renew on time. Good security policy requires an **observable rollout**, not flipping one config value and calling it done.

### Illustrative Rollout Process

1. **Inventory token consumers:** Browser SPA/BFF, mobile, CLI, server-to-server jobs, API gateways, SDKs, and RS offline JWT/opaque introspection.
2. **Define security objective:** "After a token leaks, an attacker cannot replay beyond N minutes **without other credentials**," or "after revocation, all RSs reject within M seconds." Those two goals are distinct.
3. **Lock issuance contract:** Per client/resource/scope/grant, AS configures max TTL and defines refresh policy.
4. **Verify client refresh behavior:** Proactive renewal before expiry, bounded refresh concurrency, keep refresh tokens out of unnecessary browser storage.
5. **Verify RS validation:** Signature/introspection, issuer, audience, token purpose, `exp`/`nbf`, clock tolerance, and token-lifetime cap.
6. **Verify clock drift:** AS and RS across all regions are synchronized; no node accepts expired tokens.
7. **Canary by client class:** Lower TTL for a small cohort; measure 401s, token-endpoint load, latency, refresh errors, and session churn.
8. **Monitor rollout:** Ensure RS supports the new policy before the AS issues tokens; account for older tokens still carrying longer `exp` values.
9. **Address legacy tokens:** Changing issuance TTL **does not revoke old JWTs** issued earlier; if urgent, revoke/denylist/rotate per policy.
10. **Finalize runbooks:** Cover AS outage, refresh races, clock drift, revoke lag, and access/refresh token exposure incidents.

### Metrics Must Never Contain Raw Tokens

| Metric/Signal | Operational Meaning | Action on Anomaly |
|---|---|---|
| `access_token_issued_lifetime_seconds` (histogram) | Distribution of AS-issued TTLs | Alert if exceeding per-client/resource policy |
| `jwt_invalid_expired_total` | Requests rejected as expired | Check client refresh timing and clock skew |
| `jwt_invalid_nbf_total` | Tokens with not-before in the future | Check AS/RS time drift |
| `jwt_issued_lifetime_exceeded_total` | JWT `exp-iat` exceeds policy | Investigate AS issuance misconfiguration |
| `refresh_token_exchange_total` | Refresh rate as TTL decreases | Capacity planning and abuse monitoring |
| `refresh_token_reuse_detected_total` | Consumed refresh token reused | Distinguish client races from stolen tokens |
| `dpop_proof_replay_rejected_total` | Replayed proof `jti`s | Alert on abuse and verify replay-store consistency |
| `introspection_cache_hit_total` | Cached active-result usage rate | Weigh against revoke lag and AS load |
| `token_revocation_lag_seconds` | Time until RS stops accepting revoked tokens | Compare against security SLO |
| `server_clock_offset_seconds` | AS/RS clock drift | Alert before exceeding allowed skew |
| `api_request_token_age_seconds` | Access token age at time of use | Investigate overly old tokens / AS misissuance |
| `jwt_audience_mismatch_total` | Token sent to wrong RS | Investigate token substitution or client routing |

**Never place raw token strings, `jti`, user IDs, subjects, unbounded raw `client_id`s, or session IDs into high-cardinality metric labels.** For incident correlation, use an **HMAC digest or audit ID in an access-controlled store**, never printing credentials in logs.

### Token Endpoint Overload After Reducing TTL

~~~text
Before rollout:
  10,000 active clients
  access token TTL = 60 min
  roughly 167 renewals/minute if uniformly distributed

After rollout:
  10,000 active clients
  access token TTL = 5 min
  roughly 2,000 renewals/minute if uniformly distributed

Difference: ~12x under the simplified model.
~~~

These **illustrative calculations** assume all clients keep sessions active and renew once per lifetime uniformly; real load depends on idle clients, caching, proactive renewal, grants, and traffic patterns. The challenge is not only higher AS CPU, but **refresh bursts** when thousands of clients received tokens at the same time.

### Designing Refresh Without Thundering Herds

- Clients renew near expiry **without constantly renewing too early**, adding jitter and concurrent-refresh protection (single-flight).
- Backends can cache access tokens appropriately **within client/resource trust boundaries**, never sharing bearer caches across tenants.
- When refresh token rotation creates `R2`, store `R2` safely/atomically so workers do not reuse `R1` and trigger false reuse detection.
- During AS downtime, use backoff, circuit breakers, and clear UI feedback; **never extend token `exp` at the RS**.
- Long-running jobs can **checkpoint, pause, renew**, and resume; never issue multi-day tokens just to avoid renewal logic.

## 18. Short Lifetime and Token Replay Test Matrix

Assumptions:

~~~text
Trusted AS:        https://auth.example.test
Resource Server:   Invoice API, aud=invoice-api
Access token:      Bearer JWT or opaque per test
Required scope:    invoice:read
Expected subject:  user:an (delegated user route)
AS access TTL:     300 seconds (example)
Max issued TTL RS: 300 seconds
Clock skew:        10 seconds (policy example)
Refresh rotation:  ON
DPoP proof age:    per RS/AS policy if DPoP used
~~~

| Test Case | Input / State | Expected Outcome |
|---|---|---|
| **Valid unexpired token** | `now=iat+60s`, `exp=iat+300s` | Timing passes; proceed to remaining checks |
| **Just before expiry** | `now=exp-1s` | Passes if other conditions hold |
| **At expiry, skew=0** | `now=exp` | Reject |
| **After expiry, skew=0** | `now=exp+1s` | Reject |
| **At expiry, skew=10s** | `now=exp` | May be accepted per configured leeway |
| **Leeway exhausted** | `now=exp+10s` | Reject at boundary `now >= exp+δ` |
| **Missing `exp`** | JWT lacks expiry required by RS profile | Reject |
| **Wrong `exp` type** | `"exp":"1800000300"` string | Reject schema; do not coerce loosely |
| **`exp` in milliseconds** | 13-digit epoch value outside profile | Reject or flag max-lifetime/issuer anomaly |
| **Future `iat`** | `iat=now+5min`, allowed skew 10s | Reject |
| **Missing `iat`** | RS requires `exp-iat` max lifetime | Reject per local contract |
| **`exp <= iat`** | Exp not after issued-at | Reject |
| **`exp-iat` too long** | AS issued 2h instead of 5min | Reject per max issued lifetime |
| **Future `nbf`** | `nbf=now+60s` | Reject until `nbf` is valid |
| **Missing `nbf`** | Profile treats `nbf` as optional | Still verify `exp` and other required claims |
| **Fast AS clock** | Token issued with `iat` too far in future | Alert time sync and reject per policy |
| **Slow RS clock** | Node accepts expired tokens | Time-drift test must detect |
| **Excessive clock leeway** | RS permits ±90s on 60s TTL | Security validation fails against design requirement |
| **Invalid JWT signature** | Attacker alters `exp` without signing | Reject before timing-based authorization |
| **`alg=none`** | Unsigned token | Reject |
| **Unknown `kid`** | JWT header points outside trusted JWKS | Reject; do not fetch attacker URL |
| **Wrong issuer** | `iss` points to another OP | Reject despite valid expiry |
| **Wrong audience** | `aud=payroll-api` | Invoice API rejects |
| **Insufficient scope** | `scope=invoice:export` when read needed | Authorization rejects |
| **Scope substring trap** | `invoice:read-all` when `invoice:read` needed | Must not substring match |
| **Wrong subject** | `sub=user:binh` on request for An | Reject or enforce object authorization properly |
| **Client credentials token** | Workload token with no end-user subject | M2M route/policy only; never fabricate user |
| **Long-lived legacy JWT** | AS just lowered TTL, old token has `exp=tomorrow` | RS max-lifetime/denylist handles; changing issuance doesn't delete old tokens |
| **Bearer replay before expiry** | Attacker copies token 1 min before `exp` | May succeed unless sender-bound/revoked; test demonstrates TTL limit |
| **Bearer replay after expiry** | Attacker copies token and waits past expiry | RS rejects right at boundary |
| **JWE-encrypted Bearer** | Attacker holds raw token ciphertext | Can replay before `exp` if RS accepts Bearer; encryption doesn't replace sender binding |
| **Previously seen `jti`** | Legitimate access token calls API twice | Do not reject merely for repeated token `jti`, unless single-use token profile |
| **Valid DPoP proof** | Right `htm`/`htu`/`ath`/`iat`/`jti`/signature | Proof validation passes, then check access token |
| **Duplicate DPoP proof `jti`** | Repeated proof `P1` inside window | Reject per replay-store policy |
| **DPoP proof wrong method** | GET proof used for POST | Reject |
| **DPoP proof wrong target URI** | Proof signed for API A used at API B | Reject |
| **DPoP proof wrong `ath`** | Proof for A1 sent with A2 | Reject |
| **Stale DPoP proof** | Proof `iat` outside accepted window | Reject |
| **Missing/wrong DPoP nonce** | RS requires server nonce | Challenge/reject per profile |
| **DPoP key mismatches `cnf.jkt`** | Attacker holds token with different key | Reject |
| **Wrong mTLS client cert** | Token bound to cert A, request uses cert B | Reject |
| **Rotated refresh token** | `R1` exchanged for `R2` | `R1` can no longer be used validly |
| **Refresh token replay** | Attacker sends `R1` after rotation | AS detects reuse and applies family policy |
| **Multi-threaded refresh race** | Two refresh requests share `R1` | Never issue inconsistent descendants; clear policy/idempotency |
| **Expired refresh** | Idle/absolute deadline passed | Issue no new access tokens |
| **Access expired, refresh valid** | Client renews successfully | Only **`A2`** works; RS still rejects expired `A1` |
| **Revoked refresh** | AS revokes grant, client still tries refresh | AS rejects; never silently issue new tokens |
| **Introspection `active=true`** | Unexpired opaque token, valid claims | RS proceeds to issuer/aud/scope/ownership checks |
| **Introspection `active=false`** | Expired or revoked token | RS rejects |
| **Cached past `exp`** | RS retains `active=true` after token expiry | Reject; violates cache policy |
| **Cached inside revoke window** | Token revoked while cache still within TTL | Measure revoke propagation lag; never promise instant |
| **Response cached from another RS** | Shared cache not partitioned by RS/audience | Never trust wrong-authority metadata |
| **AS introspection 503** | No valid cached entry | Fail closed / 503 per service policy |
| **Short AT TTL without TLS** | Token easily sniffed on wire | Security test fails; enforce HTTPS |
| **Authorization code replay** | `C1` exchanged twice before expiry | Second attempt rejected by single use |
| **Wrong PKCE verifier** | Unexpired code with invalid verifier | Token endpoint rejects |
| **Stale OIDC authentication** | Recent access token `iat`, old `auth_time` | Step-up freshness is not satisfied automatically |
| **Duplicate payment POST** | Two POSTs with same access token | Business idempotency prevents double execution |
| **Request starts right before `exp`** | Valid at start, expires before commit | Enforce dedicated processing/transaction policy |
| **Client refresh burst** | 1,000 clients renew simultaneously | Rate limit/capacity/jitter; never widen TTL arbitrarily |
| **Multi-region skew** | RS A accepts, RS B rejects same token outside policy | Test catches config/time inconsistency |
| **Token leaked in logs** | Proxy logs `Authorization` header | Redaction test fails; enforce storage/log policy |
| **Logout before access token revoked** | RP session invalidated while `A1` remains valid | Acknowledge residual replay window; never promise global revoke |

### Fake-Clock Boundary Test Case

~~~text
Token:
  iat = T0
  nbf = T0
  exp = T0 + 300 seconds
Policy:
  skew = 10 seconds
  maxIssuedLifetime = 300 seconds

Test 1: now = T0 + 299s -> ACCEPT timing
Test 2: now = T0 + 300s -> ACCEPT timing only because skew=10s
Test 3: now = T0 + 309s -> ACCEPT timing only because skew=10s
Test 4: now = T0 + 310s -> REJECT timing
Test 5: now = T0 + 311s -> REJECT timing

Repeat with skew=0:
  now = T0 + 300s -> REJECT timing
~~~

**Tests must also verify all other security conditions**; never equate passing timing with allowed API access. For policies permitting zero leeway past `exp`, test with `skew=0` and require rejection at `now=exp`.

### Race: Refresh Token Rotation and Access Expiry

~~~text
T0: Client has A1 (exp=T0+300s), R1.
T1: Worker A requests refresh with R1.
T2: Worker B concurrently requests refresh with R1.
T3: AS atomically consumes R1, issues A2/R2 to one request.
T4: Other request gets error or contract-defined safe response.
T5: Client persists R2 safely; old R1 cannot be reused.

Assert:
  No unauthorized refresh descendant survives rotation conflict.
  A1 expires when its own exp is reached.
  R2/refresh state is not silently overwritten by an older response.
~~~

Run these tests against a **multi-node AS / shared transaction store** if production runs multiple replicas; `synchronized` in one JVM does not prove system-wide race safety.

## 19. Scenario Exercise: Invoice API, Refresh Rotation, and Copied Token

System components:

~~~text
Issuer/AS:    https://auth.example.test
Client:       invoice-web (BFF)
Resource:     invoice-api
Scope:        invoice:read
User:         user:an
Access token: JWT Bearer A1
Access TTL:   300 seconds
Refresh:      R1, rotation on
RS skew:      10 seconds
RS validation: signed JWT offline, no denylist

T0=10:00:00  AS issues A1, exp=T0+300s.
T0+60s       A1 leaks in proxy log.
T0+65s       Attacker calls Invoice API with A1.
T0+120s      User clicks local logout at BFF.
T0+121s      BFF revokes R1; AS stops accepting R1.
T0+180s      Attacker replays A1.
T0+311s      Attacker keeps sending A1.
~~~

**Question 1. At `T0+65s`, since `A1`'s signature is valid, can the attacker call the API?**

**Yes.** A valid signature does not prove the caller is the original BFF. Because `A1` is Bearer, unrevoked, matches issuer/audience/scope, and the endpoint requires no sender proof, the copied token may be accepted by the RS. Object authorization still restricts which data the attacker can read.

**Question 2. If TTL is lowered from 5 minutes to 2 minutes, can the attacker still use `A1` at `T0+180s`?**

**No**, provided the new token was actually issued with `exp=T0+120s`, the RS enforces expiry, and allowed skew does not extend to `T0+180s`. However, an **`A1` issued before the TTL change** retains its original `exp` unless AS/RS revokes/denylists it or enforces a new validation policy.

**Question 3. The user clicks logout at `T0+120s` and the BFF revokes refresh token `R1`. Is `A1` immediately rejected by the RS?**

**Not necessarily.** With an offline JWT lacking a denylist or introspection, `A1` can still be accepted by the RS until `exp` plus configured leeway. Revoking the refresh token stops minting new access tokens from `R1` but **does not erase the copied `A1`**.

**Question 4. What happens if the attacker tries `A1` at `T0+311s`?**

Under expiry policy `exp=T0+300s`, `skew=10s`, the boundary `now=exp+10s` **rejects**. `T0+311s` must definitely be rejected on timing if the RS clock is accurate and policy is enforced.

**Question 5. If the AS issued a new JWT `A2` at `T0+119s` from `R1` before revocation, until when can an attacker use a leaked `A2`?**

It depends on **`A2`'s own `exp`** and RS revocation/denylist policy. Revoking `R1` afterward does not guarantee already-issued `A2` tokens become inactive at an offline RS. Every token has its own lifecycle.

**Question 6. If JWT `A1` is replaced by an opaque token and the RS introspects every request, does that block replay right at `T0+65s`?**

**Not automatically.** The AS still sees the token as active and the attacker holds the exact Bearer string, so it can still be accepted. However, once the AS revokes the access token, fresh RS introspection calls return `active=false` to stop it early, subject to caching/propagation.

**Question 7. How does DPoP help when the attacker steals only the access token string?**

If `A1` was issued **DPoP-bound** and the RS verifies proofs properly, an attacker lacking the private key cannot forge a valid DPoP proof for a new request. Even so, the token still needs `exp`, scope/audience, and a revocation policy; losing both token and private key is a separate threat.

**Question 8. If the attacker copies a DPoP proof `P1` under 5 seconds old and the RS checks only `iat` without `jti`, what happens?**

`P1` can be replayed within the proof's acceptance window if other bindings also match. The RS must enforce replay detection / nonce policy per RFC 9449 rather than merely shortening proof TTL.

**Question 9. If client A is authorized to read An's invoices and the token lives only 5 seconds, yet its scope was mistakenly `invoice:admin`, is it safe?**

**No.** The attacker can fire destructive requests immediately within 5 seconds. You need least privilege, audience isolation, object-level authorization, risk policies, and abuse monitoring.

**Question 10. User completed MFA in the morning; in the evening the BFF refreshes and gets a new access token with a fresh `iat`. Does that prove the user just completed MFA?**

**No.** Access token `iat` is token issuance time; OIDC **`auth_time`** and ACR/AMR per contract describe the authentication event. Sensitive actions require a dedicated step-up/freshness policy.

**Question 11. Is extending `exp` for a 10-minute payment request a good solution?**

Never modify or extend tokens by client decision. Better design renews tokens before sending requests, uses transaction timeouts/idempotency, server-side state machines, and authorization checks at critical steps. Already-started requests can follow dedicated processing policies; never turn an old token into an immortal credential.

**Question 12. If lowering TTL to 60 seconds causes refresh spikes, should RS skew automatically be bumped to 120 seconds to "avoid errors"?**

**No.** Doing so lets 60-second tokens be accepted far longer than intended. Fix refresh scheduling, jitter, AS capacity, time sync, safe-scoped token caching, and operational policy instead.

**Question 13. An M2M worker has no refresh token, a 5-minute token, and a 2-hour job. Must it receive a 2-hour token?**

**Not necessarily.** The worker can use **`client_credentials`** to request fresh short-lived tokens when needed, paired with reliable client authentication, rate limits, checkpoints, and error handling. Never store client private keys or secrets in logs or container images.

**Question 14. Since `jti` appears in `A1`, must a second API request using `A1` be rejected immediately?**

**No** for access tokens designed for multiple requests. `jti` supports auditing/denylisting; per-request replay detection generally applies to **DPoP proof `jti`** or single-use artifacts like authorization codes, not banning legitimate reuse of `A1`.

## 20. Short Lifetime Anti-Token-Replay Checklist

1. **Clear threat model:** Is the system mitigating replay of Bearer access tokens, refresh credentials, DPoP proofs, or authorization codes?
2. **No false promises of absolute replay prevention:** Short TTL only shrinks the exploitation window; attackers can replay immediately?
3. **AS decides TTL:** Lifetimes by client/grant/resource/scope/risk enforced by the AS; clients never set `exp`?
4. **Accurate JWT time claims:** `iat`, `nbf`, `exp` are NumericDates in Unix seconds; `exp` checked at the RS?
5. **Expired tokens blocked:** With `skew=0`, `now>=exp` always rejects; with `skew > 0`, boundaries are reviewed and tested?
6. **Bounded clock skew:** AS/RS clocks synchronized across all regions; leeway much smaller than the protected TTL?
7. **Maximum issued lifetime:** RS enforces `exp-iat` policy and issuer signature per profile, catching overly long JWTs?
8. **Issuer and audience:** Trusted `iss` and exact `aud` matching the Resource Server; reject wrong-resource tokens even when unexpired?
9. **Token purpose/`typ`:** Never accept OIDC ID tokens or refresh tokens as access tokens; verify JWT profile/alg/key?
10. **Scope and object authorization:** Minimal `scope` and tenant/owner/role/business policy checked on every API request?
11. **HTTPS and storage:** Never pass Bearer tokens over plain HTTP, URL queries, logs, APM, or unnecessary browser storage?
12. **Clear JWT vs. opaque contract:** RS knows whether it validates offline or introspects; `active=true` alone does not authorize?
13. **Introspection cache with proper deadline:** Never exceeds `exp`, Cache-Control/AS contract, or revocation SLO; never fails open on AS error?
14. **Measurable revocation propagation:** When pre-expiry blocking is needed, use introspection/denylist/events per policy and measure lag?
15. **Strong refresh token protection:** Rotation/reuse detection, idle/absolute limits, family/grant revocation, secure storage, and sender constraints where needed?
16. **No old refresh reuse:** Concurrent refreshes handled atomically / single-flight; never issue descendants after revocation?
17. **Profile-compliant DPoP:** Verify proof signature/key binding, `htm`, `htu`, `ath`, `iat`, `jti`, and nonce when applicable?
18. **mTLS sender binding:** Request client certificate matches `cnf.x5t#S256`; caller-supplied proxy headers ignored?
19. **Single-use authorization codes:** Short lifetime paired with PKCE/client/redirect binding and atomic consumption?
20. **Separate OIDC freshness:** Use `auth_time`/ACR for re-authentication/step-up, not access-token `iat`?
21. **Business idempotency:** Payments/orders use dedicated idempotency keys, transaction bindings, and duplicate-processing defenses?
22. **Long-running jobs:** Renew tokens through valid grants with checkpoints/retries instead of stretching access TTLs indefinitely?
23. **Multi-device/session scope:** RP/OP logout differs from AS token revocation; never promise global logout from cookie deletion alone?
24. **Safe observability:** Track TTL histograms, expired rejections, refresh rates, DPoP replays, clock offsets, and revoke lag without logging raw tokens?
25. **Canary and negative tests:** Test `exp`/`nbf`/skew boundaries, legacy tokens, wrong `iss`/`aud`/`scope`, bad JWT signatures, inactive opaque tokens, DPoP replay, and concurrent refreshes?
26. **Incident plan:** When tokens leak, revoke/contain, verify RS enforcement and logs, and shrink blast radius instead of merely waiting for expiry?

**Takeaway:** **Short lifetime narrows the window during which a stolen access token can be replayed, yet does not prevent immediate replay.** Access-token `exp` must be verified by the RS with a trusted clock; `expires_in` does not entitle clients to self-extend tokens. Offline JWTs, opaque introspection, caches, and revocation each carry different propagation delays. Long-lived refresh tokens must be protected with rotation/reuse policies; sender-constrained tokens such as DPoP/mTLS block **copied tokens lacking the bound key**. Finally, **issuer, audience, scope, object-level authorization, and business idempotency** remain distinct security boundaries—short TTLs do not replace them.

### Standards and Reference Documentation

- **RFC 7519 — JSON Web Token (JWT):** `exp`, `nbf`, `iat`, `jti`, NumericDate, and token validation time semantics.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access-token JWT type, expiry, issuer/audience, and Resource Server validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay mitigations, refresh token rotation/sender constraint, audience/resource binding, and security best practices.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token behavior, `Authorization` header transport, and `invalid_token` errors.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access token `expires_in`, grant types, authorization code lifetime, and refresh tokens.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** binding authorization codes to code verifiers to mitigate code interception.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `exp`, introspection caching, and security considerations.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants before expiration and propagation limits.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** scoping issued tokens to specific resources/audiences.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** `jti`, `iat`, `htm`, `htu`, `ath`, nonce, and sender-constrained access tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding access tokens to client certificates.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithms, key confusion, token substitution, and validation.
- **OpenID Connect Core 1.0:** `auth_time`, `max_age`, `acr`, `amr`, and ID-token validation; distinct from access-token lifetime.
- **Spring Security Reference — OAuth2 Resource Server/JWT:** JWT decoders, issuer/audience/expiry validators, and clock skew policies.
- **OWASP OAuth 2.0 Cheat Sheet, Authentication Cheat Sheet, and Session Management Cheat Sheet:** token TTL, revocation, session/re-authentication, replay, and secure storage.
