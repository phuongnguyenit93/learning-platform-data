# Distinguishing Introspection from Local Signature Validation

## 1. Two Ways to Answer "Is This Access Token Trustworthy?"

In the **Introspection** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, this lesson distinguishes two methods commonly used by a resource server (RS) to decide whether to accept an **OAuth 2.0 access token**:

1. **Token introspection:** the RS calls a trusted endpoint on the authorization server (AS) per **RFC 7662**, submitting the token under check and receiving its status plus disclosable metadata, notably `active`.
2. **Local signature validation:** the RS verifies the **signature of a digitally signed JWT (JWS)** locally using trusted keys, then validates claims and policies for lifetime, issuer, audience, scope, and token type.

The two mechanisms have **different trust boundaries**. Introspection relies on a **query-time decision from the AS** (potentially delayed by caching). Local verification relies on **cryptographic signatures and claims inside the token** at the RS, typically avoiding per-request AS calls.

Suppose `orders-api` receives a bearer token from `sales-dashboard`:

~~~text
Client                 orders-api / RS                    Authorization Server
  | Bearer AT                 |                                  |
  |-------------------------->|                                  |
  |                           |-- Introspection approach ------>|
  |                           |   token=<opaque-or-JWT>          |
  |                           |<-- active + permitted metadata --|
  |                           |                                  |
  |                           |-- Local JWT approach ---------->|
  |                           |   Fetch/cache trusted JWKS      |
  |                           |<-- Public signing keys ---------|
  |                           |   Verify JWS + claims LOCALLY    |
  |<--------------------------|                                  |
~~~

The lower path only fetches/refreshes **JWKS as needed**, rather than querying the AS for every token. The introspection path returns token state according to the AS, yet the RS must still confirm **the response came from a trusted endpoint and applies to this specific API**.

> **Foundational takeaway:** **`active=true` does not automatically mean "all actions permitted."** **A valid JWT signature likewise does not automatically mean "right audience, scope, lifetime, or unrevoked."** Both are merely parts of token verification; the final decision requires **resource authorization and business permissions**.

### Learning Objectives

After this lesson, you will be able to:

- Describe accurately the **RFC 7662** request/response, the role of `active`, and optional metadata fields.
- Explain how local JWT **JWS signature verification** differs from **JWT claim validation** and RS permission checks.
- Identify why **JWTs can still be introspected** and why **opaque tokens are not necessarily unsigned JWTs**.
- Compare **revocation freshness, latency, AS dependency, caching, key rotation, outages, and scalability** across both approaches.
- Configure both mechanisms in **Java/Spring Security Resource Server**, enforcing expected issuer/audience/scope and preventing token confusion.
- Design test cases separating token authentication failures, authorization errors, network failures, wrong audiences, and stale caches.

In the examples, `example.test` addresses, tokens, secrets, and timestamps are for learning only—never production addresses or credentials.

## 2. Who Trusts Whom? Trust Model Between Client, AS, and RS

An OAuth request typically involves:

| Component | Role | Must Not Assume |
| --- | --- | --- |
| **Client** | Requests access tokens and sends them to resource APIs | Client can self-declare scopes/audiences or validate its own token |
| **Authorization Server (AS)** | Issues tokens, binds scope, audience, subject/client, lifetime, and status | Every AS-issued token is valid at **every** RS |
| **Resource Server (RS)** | Validates tokens and decides resource access | Valid signature or `active=true` suffices to access any object |
| **JWKS endpoint** | Serves trusted public signing keys for JWT validation | A URL taken from an unverified token can be trusted automatically |
| **Introspection endpoint** | Returns token state/metadata to authorized callers | Endpoint is public or returns identical responses to every RS |

### 2.1. Local JWT Trust Path

For JWS-signed JWT access tokens:

~~~mermaid
flowchart LR
    C["Client"] -->|"Authorization: Bearer JWT"| RS["orders-api / RS"]
    CFG["Trusted issuer + JWKS config"] --> RS
    JWKS["AS JWKS endpoint"] -->|"Public key fetched/cached"| RS
    RS -->|"Verify signature + alg/kid"| SIG["Cryptographic trust"]
    SIG -->|"Validate iss, aud, exp, nbf, typ, scope"| POL["Token policy"]
    POL -->|"Tenant + object ACL"| DATA["Allowed resource"]
~~~

The RS **never** trusts a public key merely because a token supplies a `kid`, `jku`, or `x5u`. The RS must have **issuer/key trust configuration independent of the token**. `kid` only helps select a key from the **trusted key set** by design.

### 2.2. Introspection Trust Path

~~~mermaid
flowchart LR
    C["Client"] -->|"Authorization: Bearer AT"| RS["orders-api / RS"]
    CFG["Configured AS + RS credentials + TLS"] --> RS
    RS -->|"POST /introspect, token"| AS["Trusted AS"]
    AS -->|"Authenticated/authorized RS?"| CHECK["Introspection access policy"]
    CHECK -->|"active + authorized metadata"| RS
    RS -->|"Check active + aud/scope/time + ACL"| DATA["Allowed resource"]
~~~

The AS knows which callers may introspect and can **return only metadata permitted to that RS**. RFC 7662 allows inactive token responses to carry **only `active=false`**, omitting subject or cause. The RS must never infer from missing metadata that a token is "probably fine."

### 2.3. Introspection Does Not Replace RS Authentication

The AS should protect the introspection endpoint with TLS and **RS authentication/authorization**. A resource server typically has a client ID/secret, `private_key_jwt`, mTLS, or another AS-permitted mechanism. These allow **the RS to prove it is an authorized caller**; they are not the end-user's OAuth credentials.

If an attacker probes the introspection endpoint to scan Alice's tokens, the AS must never accidentally disclose `sub`, scopes, audiences, `client_id`, and sensitive state to an unauthorized caller.

### 2.4. Relationship to JWT, Opaque, AT, and RT

| Type | Does Introspection Apply? | Does Local Signature Validation Apply? |
| --- | --- | --- |
| **Opaque access token** | Usually the natural fit when RS has no separate store to look up tokens | Cannot verify a **JWT/JWS signature** if the token contains no JWS; custom schemes may exist, not called JWT validation |
| **JWS-signed JWT access token** | **Yes**, if AS accepts that token and returns status | **Yes**, if RS trusts the right issuer/keys and checks all claims |
| **JWE-encrypted JWT** | Can introspect if supported by AS | Cannot simply "verify JWS signature" on ciphertext; requires decrypting and checking signature/claim layers per profile |
| **OIDC ID token** | Endpoint may return data per separate policy, **not a way for RS to accept ID token as AT** | RP verifies ID token per OIDC; RS APIs must reject when it is not an access token |
| **Refresh token** | May have state at AS, yet never send RTs to resource APIs | RT is not an API access token even if formatted like a JWT |

**There is no rule that "introspection is only for opaque" or "JWTs never need introspection."** **Token format** and **RS state-validation strategy** are two independent decisions.

## 3. Token Introspection per RFC 7662: Request and Response

### 3.1. Endpoint and Request Contract

The AS may publish the introspection endpoint via trusted metadata, or the RS may be configured with a static URL. Per RFC 7662, the RS sends **HTTP POST** with an `application/x-www-form-urlencoded` body and required `token` field:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Field meanings:**

- `token` (**REQUIRED**): the credential the RS is evaluating. Must be handled like a **secret** and never written raw into logs/traces.
- `token_type_hint` (**OPTIONAL**): advisory hint helping the AS locate the token faster; per RFC 7009/RFC 7662, common values are `access_token` and `refresh_token`. **Not proof of token type**; the AS must verify the true token.
- `Authorization: Basic ...` illustrates **RS authentication**. The AS may register mTLS, `private_key_jwt`, or an equivalent mechanism; never assume the endpoint accepts any caller holding a token.
- **HTTPS** with certificate/hostname validation is mandatory at the trust boundary. Never follow redirects carrying tokens to unfamiliar hosts.

`token_type_hint=access_token` does not turn a refresh token into an access token, nor force the AS to let the RS introspect RTs. If the hint is wrong, the AS may still find the token via other means per spec and policy, yet the RS **must never override token purpose based on the hint**.

### 3.2. Active Response

Illustrative response when the AS confirms the token is active and grants the RS metadata access:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "alice-742",
  "client_id": "sales-dashboard",
  "token_type": "Bearer",
  "scope": "orders.read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "iat": 1893455700,
  "nbf": 1893455700,
  "jti": "at-example-3091"
}
~~~

This is **example JSON**, not a live response. `exp`, `iat`, `nbf` use **`NumericDate` seconds since Unix epoch**, not milliseconds. RFC 7662 makes **`active` mandatory**; all other fields are **optional** or depend on the AS/token profile. `sub`, `scope`, and `aud` are useful, yet **never assume they are always present** without a contract.

Metadata meanings:

| Field | Meaning and Proper Usage |
| --- | --- |
| `active` | AS reports token is active under its definition/state and caller disclosure rights |
| `scope` | Granted scopes as a space-delimited string per RFC |
| `client_id` | OAuth client issued the token; distinct from user identity |
| `username` | Display/login name if provided by AS; **never use as an immutable identity key** |
| `sub` | Token subject per AS contract; can be a user or appropriate principal |
| `token_type` | E.g., `Bearer`; does not replace separating access tokens from ID/refresh tokens |
| `exp` | Token expiry as `NumericDate`; validate when provided and per contract |
| `iat` | Timestamp when token was issued |
| `nbf` | Timestamp when token becomes valid |
| `aud` | Intended audience; RS must prove token targets this API |
| `iss` | Issuing AS; must bind to a trusted AS |
| `jti` | Token ID if present; for audit/replay/revocation per policy |

### 3.3. Response When Inactive or Undisclosed

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Per RFC 7662, this response covers **inactive** tokens (possibly nonexistent, expired, revoked, outside introspection caller scope, etc.) or tokens the caller is not permitted to inspect. No `sub` or details like "Alice's token was just locked" need to be returned.

**HTTP 200 + `active=false` is a protocol-valid introspection result indicating the token is **invalid for access**.** Do not confuse it with `401` at the introspection endpoint when the RS's own credentials are invalid.

### 3.4. Errors That Must Be Distinguished

| Outcome | Interpretation | RS Decision |
| --- | --- | --- |
| HTTP 200, `active=true`, valid metadata | AS confirms token status; remaining policies must still be checked | Continue authorization only if `aud`/scope/type/ACL match |
| HTTP 200, `active=false` | Token not verified active for this caller | **`401 invalid_token`** at resource API where appropriate |
| HTTP 401/403 at introspection | RS credentials/permissions insufficient | **Fail closed**, alert config/trust; never treat token as active |
| Timeout/DNS/TLS handshake error | Cannot reach trusted AS | **Fail closed** or approved cache within freshness/SLA bounds; never auto-allow |
| HTTP 5xx/429 | AS error/rate limiting | Circuit breaker/backoff, bounded concurrency, avoid flooding |
| Malformed JSON/missing `active` | Protocol/contract error | Never default to `active=true` |
| `active=true` yet missing required audience | Insufficient proof token targets API | Reject or rely on another explicitly designed trust contract |

**Never forward raw introspection error bodies to users** if they contain sensitive data or config details. The resource API should return OAuth errors per RFC 6750 while minimizing external details.

### 3.5. `active` Depends on Both State and Caller

The AS may deem a token inactive due to expiry, not-before, revocation, grant/client/user status, or because the RS caller lacks authority to introspect it. RFC 7662 does not require disclosing the exact reason. Therefore, **the RS must never assume `active=false` solely means expired**, nor probe a stronger RS credential or another AS hoping to find `active=true`.

## 4. Local JWT Signature Verification: Exact Steps Required

For a **JWS compact JWT access token**, a proper verifier needs multiple layers:

~~~text
Untrusted Authorization header
  ↓ bound size, token kind, syntax
Parse JWS protected header and payload with safe parser
  ↓
Select algorithm/key from trusted AS issuer config
  ↓
Verify digital signature over exact JWS signing input
  ↓
Validate token profile/typ, iss, aud, exp, nbf, iat, scope
  ↓
Map verified subject/client/actor and granted scopes
  ↓
Check route authorization + tenant/object ACL
  ↓
ALLOW / DENY
~~~

**"Signature valid" proves only that bytes were signed by a corresponding key** assuming key/algorithm trust is sound. It **does not prove** the token targets this API, remains active at the AS, the user is still enabled, or the scope permits the requested action.

### 4.1. Not Every JWT Is a JWS

A JWT may be signed (JWS), encrypted (JWE), or follow profile-specific structures. Never classify every "three-dot string" as a valid JWT AT. An encrypted JWT cannot be verified directly like a three-segment compact JWS before decrypting the proper layer; even successful JWE decryption does not itself prove issuer/audience/scope.

OAuth ATs per JWT Profile RFC 9068 have specific header/claim rules. OIDC ID tokens are also JWTs, yet serve **end-user authentication at the RP**, not API access at the RS. The RS must distinguish **token purpose**, not merely inspect `iss` and `sub`.

### 4.2. Trusted Keys, Algorithms, and `kid`

The RS must configure **expected issuers** and verified JWKS sources. Given token header:

~~~json
{"alg":"RS256","typ":"at+jwt","kid":"key-2026-11"}
~~~

the RS selects `kid` **from the trusted issuer's key set**, then verifies with an allowlisted algorithm. Never:

- Let tokens choose `alg=none` or algorithms outside policy.
- Misuse a symmetric secret as a public verification key via algorithm confusion.
- Arbitrarily follow `jku`/`x5u` from unverified headers.
- Accept a new key solely because its `kid` matches one used by another issuer.
- Trust issuer B's token merely because it shares a key type or `kid` with issuer A.

### 4.3. Validating Registered Claims and Profiles

| Check | Why Needed |
| --- | --- |
| **`iss`** | Token came from **the exact AS** approved by the resource server |
| **`aud`** | Token was issued for **this RS/resource**; stops cross-resource token substitution |
| **`exp`** | Token has not expired, with bounded clock skew policy |
| **`nbf`** | Token has reached its valid start time |
| **`iat`** | Consistent with timing/TTL policy when present and required by profile |
| **`typ`/token profile** | Reject OIDC ID tokens, JWT client assertions, and RTs masquerading as ATs |
| **`scope`/`scp`** | Granted permissions per AS profile; parse exactly, never substring |
| **`sub`/`client_id`/`act`** | Distinguish user-delegated, app-only, and actor tokens; avoid impersonating end-users |
| **Tenant/object policy** | Valid scope still does not allow reading every record |

Missing `aud`, wrong `typ`, or missing profile-required claims must **fail closed**. Never grant access just because a token has a "valid signature" when audience is missing. Claim checks must rely on **approved issuer/resource configs and profiles**, never trusting self-asserted issuance claims.

### 4.4. `exp` Is Not Real-Time Revocation

Example:

~~~text
10:00 AS issues JWT AT, exp=10:15, aud=orders-api
10:03 Admin revokes Alice's grant
10:04 orders-api verifies JWT offline: signature/exp still pass
10:15 JWT expires
~~~

If the RS checks only signature and claims inside the JWT, the 10:03 grant revocation **does not automatically appear inside the signed JWT**. Blocking access at 10:03 requires a denylist, session/user status check, introspection, or another authorization state system meeting the SLA.

### 4.5. JWKS Caching Does Not Mean Token Status Caching

An RS may cache **public signing keys** across requests to avoid hammering JWKS. That tells **nothing** about whether a token was revoked. Key caches aid signature checks while token-status caches (introspection/denylists) are a separate layer; never equate their TTLs.

When the AS rotates signing keys, the RS needs proper JWKS refresh and a grace period holding old keys for remaining valid tokens. When a private key is compromised, merely waiting for JWTs to expire may violate incident SLAs; evaluate key revocation/denylists and rollbacks.

## 5. Direct Comparison: Introspection vs. Local Signature Validation

| Criterion | Introspection (RFC 7662) | Local JWS/JWT Validation |
| --- | --- | --- |
| **RS input** | Opaque AT **or JWT AT** if AS supports | **Signed JWT** access token matching profile |
| **Source of truth** | Response from AS trusted and callable by RS | JWS signature + claims + trusted issuer/JWKS |
| **Active/revocation semantics** | AS can reflect current state **at query time** | Blind to post-issuance revocation without extra state checks |
| **Network per API call** | Typically yes unless cached | Typically no; only JWKS refresh as needed |
| **Latency** | Adds RTT/network/AS processing, reducible via cache | Mainly local crypto/parse/claim checks |
| **AS availability dependency** | Direct dependency without valid cache | Can continue during AS outages with trusted keys and unexpired tokens |
| **AS control over metadata** | AS can return filtered metadata per RS caller | Claims sit inside token; RS reads token fields |
| **Payload exposure to client** | Opaque hides claims from client | JWT claims usually decodable even without altering signature |
| **Quotas/rate limits** | Requires introspection traffic limits and backoff | Bound JWKS fetches/key refreshes and CPU DoS |
| **Caching** | Token-state cache risks stale revocation | JWKS/key cache differs from token-state cache |
| **Key rotation** | Usually internal to AS; RS protects RS credentials/TLS | RS must keep trusted JWKS/key sets updated |
| **Network errors** | Requires fail-closed and cache freshness SLA design | Offline verification survives introspection outages |
| **Authorization goal** | RS still checks audience/scope/tenant/ACL | RS still checks audience/scope/tenant/ACL |
| **RS complexity** | Endpoint config, RS auth, timeouts, cache, claim mapping | JWS parser, trusted keys, algorithms, claim validators, JWKS lifecycle |

### 5.1. Neither Method Is "Always Better"

If a system prioritizes **rapid revocation** or keeping token contents hidden from clients, opaque + introspection deserves serious consideration. If a system handles **massive traffic with tight latency** and accepts short AT TTLs paired with a separate revocation strategy, offline JWT verification may fit better.

Never conclude "opaque is always secure" or "JWT is always fast and simple." An introspection RS with broken audience checks accepts tokens meant for other APIs. A JWT RS checking signatures while skipping `aud` falls victim to confused deputy attacks. **Security policy matters more than format.**

## 6. Caching and Revocation Lag: The Most Important Trade-Off

An API may serve thousands of requests per second. Calling introspection **on every request** incurs network cost and burdens the AS. Caching introspection results cuts load, yet widens the window where the RS may trust an **`active=true` that has become stale**.

### 6.1. When AS Revokes Differs from When RS Knows

Suppose:

~~~text
T0       RS introspects AT -> active=true.
T0+1s    AS revokes AT/grant.
T0+2s    RS reads cached active=true.
T0+30s   Cache expires, RS re-introspects -> active=false.
~~~

If the `active=true` cache entry has a 30-second TTL, the RS may continue accepting the revoked token **until the cache expires** (plus any AS node sync delay). Never advertise "opaque tokens revoke instantaneously" if the RS caches active status for minutes.

A design-level upper bound model:

\[
\text{revocation visibility delay}
\lesssim \text{positive cache TTL} +
\text{AS propagation delay} +
\text{clock/scheduling effects}
\]

This is an **estimate**, not a strict mathematical guarantee: network errors, CDN/proxy caches, retries, in-flight requests, distributed AS stores, and other middleware can shift outcomes. Measure the end-to-end SLA.

### 6.2. Computing Positive Cache TTL

For a token with expiry `exp`, policy may bound:

~~~text
remaining = max(0, exp - now - safetyMargin)
effectivePositiveCacheTtl = min(
    configuredMaxPositiveTtl,
    remaining,
    revocationFreshnessBudget
)
~~~

If the AS omits `exp`, the RS **cannot know how long the token remains valid**; cache only under a contract or ultra-short policy-approved TTL. Never cache `active=true` indefinitely because `exp` was missing. Once `exp` passes, reject even if the cache entry has not yet expired.

**Illustrative** figures, **not standard recommendations**:

| API | Revocation Freshness Target | Example Positive Introspection Cache |
| --- | --- | --- |
| Sensitive resource needing revocation within seconds | Very tight | A few seconds or no cache; size AS for load |
| Ordinary business API tolerating short lag | Moderate | 10–30 seconds if SLA/throughput permit |
| Low-risk read-only resource, AS rate-limited | More flexible | Longer TTL, still bounded by `exp`/SLA |

Never copy these numbers blindly into production: risk, regulatory controls, request volume, AS latency, cache invalidation, and security needs determine TTLs.

### 6.3. Positive and Negative Caching Carry Different Risks

| Response | Cacheable? | Risk |
| --- | --- | --- |
| `active=true` | Cache only within approved bounds, never past expiry | Token revoked while RS still grants access |
| `active=false` | May cache briefly per policy to curb token probing | Token newly activated/re-authorized stays denied; easy DoS if keys lack context |
| HTTP 401/403 from introspection endpoint | **Never** cache as valid token inactive verdict | Masks RS credential/authorization failures |
| HTTP 429/5xx or timeout | **Never** cache as active | Prevents fail-open and state cache poisoning |
| Schema-invalid response/missing `active` | Never cache as validation success | Prevents parser bugs/unknown responses |

Some systems choose **not to cache `active=false`** to avoid prolonging rejection of new tokens; that choice still requires rate limiting against token probing.

### 6.4. Cache Keys Cannot Rely Arbitrarily on Token Strings Alone

If RS A is permitted to introspect a token while RS B is not, a shared cache:

~~~text
cache[token] = {"active": true, "scope": "...", "aud": ["A"]}
~~~

could carry a result validated in A's context over to B. Caches should bind:

~~~text
issuer / AS configuration
introspection endpoint / authorized RS identity
token fingerprint or protected token reference
expected token purpose and resource/audience
policy or validator version where relevant
~~~

Never put **raw bearer tokens** as directly readable keys in cache metrics/logs, key monitoring, or exceptions. A suitably keyed hash/HMAC can index entries while protecting against inference/replay, avoiding exposing tokens to unencrypted/unprotected cache systems. Cache values containing `sub`, scopes, and metadata are also sensitive data requiring access controls.

### 6.5. Cache Stampede and Single-Flight

When a popular token's cache TTL expires, hundreds of concurrent requests hitting introspection can trigger a **thundering herd**. An RS can use:

- **Single-flight** per token fingerprint and trust context: one introspection request shared by waiting API requests.
- Bounded concurrency/semaphores to avoid saturating the AS.
- Bounded timeouts + backoff/circuit breakers; never retry endlessly.
- Thoughtful jitter to avoid synchronized cache expirations.
- Short negative caching/rate-limiting for invalid tokens per policy.

Never share **user/route A's authorization decision** with another request simply because they use the same token. Introspection verifies only the **credential**; route/resource ACLs must be evaluated per request or use a separate, properly managed cache domain.

### 6.6. JWKS Cache and Introspection Cache Are Not the Same

| Cache | What It Stores | Primary Risk |
| --- | --- | --- |
| **JWKS public key cache** | Keys RS uses to verify JWT signatures | Rotated/compromised keys not yet refreshed |
| **Introspection response cache** | `active` state and claims/metadata of **one token** | Permissions revoked while positive result lives |
| **Authorization decision cache** | Decision permitting read/write on object/tenant | ACL/role/ownership changed while still allowing |

Never use JWT `exp` as the TTL for a policy decision cache. A token with 15 minutes left does not guarantee the user keeps record ownership for 15 minutes if the domain requires immediate updates.

## 7. Revocation Methods and Limits of Each Model

### 7.1. Revoking a Refresh Token Does Not Automatically Revoke Access Tokens

When a user logs out, the AS may revoke the **refresh token (RT)** to stop minting new ATs. Yet already-issued bearer access tokens may remain unexpired:

~~~text
RT revoked at 10:03 → Cannot mint future AT via that RT.
JWT AT exp 10:10     → May remain valid until exp if RS checks only JWT.
Opaque AT             → Can become inactive if AS revokes AT/grant;
                        RS sees it upon next trusted introspection.
~~~

If the AS internally treats grant revocation as rendering all opaque ATs inactive, introspection reflects it. If the AS revokes only the RT, opaque ATs may stay active. **Never infer AS behavior from token format**; test against the contract.

### 7.2. Immediate Cutoff: Options

When blocking within seconds of compromise or user disabling is required:

1. **Opaque AT + introspection** with small caches/tight freshness policies.
2. **JWT AT + denylist/session state check** at the RS or gateway.
3. **JWT AT + supplementary introspection** for sensitive routes, if supported by AS.
4. **Very short AT TTLs** plus refresh-token controls, accepting a bounded maximum lifetime window.
5. **Domain-level authorization state**, e.g., reading user/tenant/object state prior to sensitive actions.

None of these options are free: introspection/denylists add latency and availability coupling; short TTLs increase token issuance/refresh load; state invalidation requires distributed synchronization.

### 7.3. Signed JWTs Are Not "Auto-Canceled" on Key Rotation

If the AS adds a new signing key while **retaining the old key** in JWKS to verify unexpired tokens, JWTs signed by the old key remain valid. Dropping the old key abruptly breaks valid tokens. On key **compromise**, the RS may have to untrust the key quickly per incident policy, even at the cost of rejecting older tokens.

Never treat key rotation as a routine per-user revocation mechanism without threat-model and blast-radius analysis. It affects every client/tenant sharing that key.

### 7.4. Clock Skew and Expiry Policies

Local JWT signature validation and introspection both involve time, yet **the deciding authority differs**:

- Local JWT: RS uses its own clock to check `exp`, `nbf`, `iat` per policy with small leeway.
- Introspection: AS normally already evaluated time when computing `active`, yet the RS should still check `exp`/`nbf` if provided by response/profile or required by policy.

Excessive leeway lets expired tokens stay accepted longer. A 60-second clock skew is merely an **illustrative example**, not a mandatory standard. Sync clocks with NTP and test boundary timestamps.

### 7.5. Logout, Consent Withdrawal, and Token Status

| Event | What to Verify |
| --- | --- |
| User logs out of local session | Did app clear session/token cache, and did AS revoke RT/grant if required by policy? |
| User withdraws consent | Does AS block new issuance/refreshes and mark old ATs inactive per contract? |
| Admin disables client | Does AS stop issuing tokens; does introspection treat old ATs as inactive? |
| Admin disables user | Does RS have sufficiently fresh status/ACL checks beyond token signatures? |
| Key compromise | JWKS trust updates, token invalidation/denylists, credential rotation, incident response? |

Each scenario requires an explicit SLA; never promise "instant revocation" while caches hold `active=true` or offline JWTs verify until `exp`.

## 8. Protecting the Introspection Endpoint and User Metadata

### 8.1. RS Authentication/Authorization Is a Distinct Boundary

Introspection is an API serving **resource servers or authorized protected resources**, not an endpoint for arbitrary clients to test guessed bearer tokens. The AS should:

1. Require TLS and client authentication or equivalent protection per RFC/policy.
2. Allow registered callers to query only needed token types, resources, and metadata.
3. Return `active=false` for tokens outside the caller's scope when preventing leakage.
4. Bound attempts, request sizes, concurrency, and rates.
5. Write safe audit logs keyed by caller/client/token fingerprint, without raw tokens.

An AS can filter responses per resource—for instance, disclosing only scopes and principal references needed for the RS to operate. The RS must never trust metadata from an endpoint unapproved by the AS, even if JSON says `active=true`.

### 8.2. RS Credentials and Bearer ATs Are Two Separate Secrets

An introspection request may carry:

~~~text
Authorization: Basic <rs-client-id-and-secret>
Body: token=<alice-access-token>
~~~

Both require protection:

- **RS client secret** authenticates the RS to the AS; never send it to API clients/browsers.
- **Access token** is the credential Alice/client sent to the RS; the RS never prints it in logs or forwards it to arbitrary hosts.
- Introspection responses can contain personal/scope/tenant details; share only with trusted services under bounded retention.

Never use Alice's access token to authenticate the **RS** at the introspection endpoint if the AS requires dedicated RS credentials; nor use the RS client secret as a Bearer AT at APIs.

### 8.3. Preventing SSRF via Tokens or Dynamic Issuers

An API receives a JWT with payload `iss=https://attacker.example.test` and constructs a URL:

~~~text
https://attacker.example.test/oauth2/introspect
~~~

If the RS sends the token or client secret there, attackers harvest credentials. Hence **introspection endpoints must come from verified trusted configuration/discovery metadata**, never from unverified token claims, request headers, or un-allowlisted tenant strings.

In multi-issuer setups, the RS selects strictly **from an approved issuer list** with resource-specific settings. If no valid issuer matches, fail closed.

### 8.4. Never Mix Cached Metadata Across Callers

The AS may respond differently to `orders-api` vs. `payments-api` for the same token. A shared caching proxy unaware of RS identity could feed orders' `active=true`/claims to payments. Use:

- Internal caches keyed by authorization context/caller or service-local caches.
- `Cache-Control`/proxy configurations aligned with security contracts.
- Never cache PII-bearing responses on uncontrolled shared CDNs.
- Encryption in transit and log redaction.

### 8.5. Never Leak Causes of Inactive Tokens

If Alice's token was revoked because her account was locked, the RS must not return:

~~~json
{"error":"invalid_token","reason":"alice account disabled by HR"}
~~~

API responses should stay constrained like `401 invalid_token` per RFC 6750. Detailed causes belong in **trusted audits/monitoring**, not returned to unauthenticated callers or attackers probing tokens.

## 9. Choosing an Architecture by Risk and Traffic

### 9.1. Three Deployment Models

**Model A — Pure Opaque Introspection**

~~~text
Client → RS (opaque AT)
         RS → AS /introspect (with/without short cache)
         RS → ACL/route policy → response
~~~

Pros: AS controls status directly; opaque tokens hide claims from clients. Cons: latency, rate, AS availability, RS credentials, cache consistency.

**Model B — Pure Local JWT Verification**

~~~text
Client → RS (signed JWT AT)
         RS verifies JWS + claims using trusted cached JWKS
         RS → ACL/route policy → response
~~~

Pros: fewer round trips to AS, scales well under heavy load. Cons: unexpired JWTs **miss new revocations** without extra state checks; key rotation/compromise requires handling; claims are readable by holders.

**Model C — Hybrid by Route/Token Policy**

~~~text
Low-risk read requests:
    verify JWT offline + domain ACL
Sensitive payouts/admin actions:
    verify JWT + trusted AS state/introspection or denylist + step-up ACL
Opaque tokens:
    trusted introspection with strict freshness
~~~

Hybrid balances performance and freshness by risk tier, yet requires **explicit policy and bypass testing**; attackers must not force an "offline-only route" via headers or unverified token types.

### 9.2. Architecture Decision Table

| Requirement | Preferred Option | Verification Condition |
| --- | --- | --- |
| API needs fast revocation after user disable | Introspection/denylist/state check | Measure actual propagation + positive-cache TTL |
| High throughput, low latency, short token TTL | Local JWT verification | RS validates issuer/aud/typ/expiry/scope completely |
| Client should not see user claims inside token | Opaque AT + AS metadata via introspection | RS auth/TLS, metadata exposure controls |
| AS may go down yet read APIs must stay up | Local JWT with cached trusted keys | Accepted risk of honoring unexpired ATs and policy sign-off |
| Sensitive financial transactions | State-aware validation or hybrid | Never rely solely on signature or `active`; require domain approval/step-up |
| Multiple ASs/tenants | Explicit issuer routing + per-issuer validation config | Never read AS URL from unverified tokens |
| API serves public and confidential clients | Both use RS-verified ATs | Never use `client_secret` to infer user authorization |

### 9.3. Never Confuse Format Choice with Grant Choice

Authorization Code + PKCE, Client Credentials, Device Authorization Grant, and Token Exchange can all yield ATs issued as either JWTs or opaque tokens depending on the AS. `grant_type` **does not dictate** whether the RS introspects or verifies locally, and `scope=openid` does not force JWTs.

Example:

~~~text
Authorization Code + PKCE → JWT AT → local verification.
Authorization Code + PKCE → opaque AT → introspection.
Client Credentials        → opaque AT → introspection.
Client Credentials        → JWT AT → local verification.
Device Authorization      → JWT/opaque AT per AS policy.
~~~

### 9.4. Never Accept Wrong-Format Tokens via Auto-Fallback

An API supporting both opaque and JWTs must not write:

~~~text
Try local JWT validation.
If invalid signature/audience -> call introspection.
If introspection active=true -> accept anyway.
~~~

If a token **was supposed to be a JWT for that API yet failed signature/audience**, unconditional fallback defeats the validator. Use a **routing strategy driven by trusted token issuer/profile/registration**; introspection success must still pass **exact audience, token purpose, and authorization policy**. Never let attackers pick a weaker path by altering headers or lengths.

### 9.5. Quantitative Performance Model

Suppose an API sees `Q=10_000 requests/s`, where local signature verification takes minimal CPU compared to network calls. Without caching, introspection could force nearly **10,000 token-status requests/s** onto the AS alongside token issuance. With cache hit rate `h=95%`, theoretical introspection load drops to roughly:

\[
Q_\text{introspection} \approx Q(1-h)
= 10\,000 \times 0.05 = 500\ \text{requests/s}.
\]

This is an **illustrative calculation**, not a benchmark; concurrency, cache key cardinality, token diversity, TTL churn, burst traffic, and retries can shift real load sharply. Even a high cache hit rate does not guarantee your revocation SLA. Measure **P95/P99 latency, error rates, AS QPS, cache freshness, revocation lag, and false-allow/false-deny rates**.

## 10. Spring Security Resource Server: Local JWT Validation

In Java/Spring Boot, **OAuth2 Resource Server JWT** uses decoders and validators to verify JWS signatures and token claims. The following example is `orders-api` trusting `https://auth.example.test` and accepting ATs with `aud=orders-api` and scope `orders.read`.

### 10.1. Configuring the Trusted Issuer

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

When `issuer-uri` is set, Spring can use issuer metadata to discover the JWKS URI and validate the issuer per framework/version. **Never** take an issuer directly from an unverified JWT to configure decoders dynamically without bounds; issuers must be controlled.

### 10.2. Adding an Expected Audience Validator

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class OrdersJwtDecoderConfig {

    @Bean
    JwtDecoder ordersJwtDecoder() {
        String issuer = "https://auth.example.test";
        String expectedAudience = "orders-api";

        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withIssuerLocation(issuer)
                .build();

        OAuth2TokenValidator<Jwt> defaults =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(expectedAudience)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Access token audience mismatch",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaults, audienceValidator));
        return decoder;
    }
}
~~~

**What this illustrative code accomplishes:**

- Fetches/verifies JWS against trusted issuer/JWKS per decoder configuration.
- Applies Spring's standard issuer/time validators plus the **API's specific audience**.
- Rejects JWTs whose `aud` lacks `orders-api`, even from the same issuer with a valid signature.

**What still needs configuration/checks in production:**

- Access token **type/profile**, e.g., JWT ATs per RFC 9068 carrying `typ=at+jwt`, preventing OIDC ID token confusion.
- Allowed JWS algorithms per AS contract, preventing algorithm/key confusion.
- JWKS caching/key rotation, decoder timeouts, and trusted metadata sources.
- Never trust `scope` from caller headers/queries; use only granted scopes inside the verified token.
- User-vs-service principals, tenant/actor bindings, and object-level authorization.
- If the AS requires tight denylist/revocation SLAs, add a state check **after JWT verification**; the decoder snippet alone does not do that.

Spring APIs and default `typ`/algorithm behaviors change across versions; always verify against **the exact documentation of your deployed Spring Security version** rather than treating this snippet as a full RFC 9068 validator.

### 10.3. Route-Level and Domain Authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApiChain(HttpSecurity http)
        throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

    http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

This is a route skeleton for a resource API; add CSRF/session policies fitting your architecture, security config, and exception handling per Spring version. A token with `SCOPE_orders.read` **does not** permit viewing all orders:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') " +
    "and @orderPolicy.canRead(authentication, #orderId)")
public OrderView getOrder(String orderId) {
    Order order = repository.findById(orderId)
            .orElseThrow();
    return OrderView.from(order);
}
~~~

`orderPolicy` is an abstraction verifying tenant/ownership/role/actor from the **trusted principal** and order record. Enable method security and ensure parameter-name binding per version. If an app-only service AT lacks an end-user, the policy must validate the service identity rather than inventing Alice from `client_id`.

### 10.4. Local Verification Cannot Ask the AS "Is the Token Still Active?"

If `sales-dashboard` logs out at 10:03 while the JWT AT has `exp=10:10`, the decoder above may still accept the signature/exp until TTL expires. For **fast revocation**:

- Design a domain/state validator or denylist, or
- Add introspection by route/risk policy if supported by the AS, or
- Keep AT TTLs small and explicitly accept the window, or
- Switch to opaque/introspection if latency/SLAs fit.

**Never add a `revoked=false` claim inside a JWT** expecting it to flip when the AS revokes after issuance. A signed JWT is immutable unless re-issued.

## 11. Spring Security Resource Server: Opaque Token Introspection

Spring Security supports verifying bearer tokens via **Opaque Token Introspection**. The name `opaqueToken` is the framework branch name; **it does not prevent the implementation from introspecting a JWT** if the AS supports it. With the config below, the RS sends the bearer token to the introspection endpoint and builds principals/authorities from the accepted response.

### 11.1. Configuring the Introspection Endpoint and RS Credentials

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: INJECTED_RS_INTROSPECTION_SECRET
~~~

`INJECTED_RS_INTROSPECTION_SECRET` is a placeholder; inject from a secret manager, **never placing real secrets in repositories**. `orders-resource-server` is the client/identity authorizing the RS to introspect at the AS; do not equate it with `sales-dashboard`, the OAuth client requesting Alice's AT.

### 11.2. Enabling Opaque-Token Mode

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain opaqueResourceChain(HttpSecurity http)
        throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

    http.oauth2ResourceServer(oauth ->
            oauth.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Within a single application, choose the **right security filter chain and token strategy** per architecture. The JWT and opaque fragments in these two sections are **alternative illustrative configs**, not two filter chains to copy together to compete over the same endpoints.

**Important:** Never assume AS introspection returns `iss`/`aud` by default, nor trust `active=true` alone. If a resource server requires audience (almost always true in multi-resource designs), **negotiate introspection metadata** and configure a custom validator—or ensure the AS returns active status only for tokens targeting that specific RS. An API sharing **one issuer across multiple audiences** must never treat `active=true` as permission to call any API.

### 11.3. Checking Introspection Metadata with Explicit Policy

The snippet below illustrates a **decorator** enforcing expected issuer and audience, relying on an AS contract **requiring `iss` and `aud` in active responses**. If the AS lacks those fields, fix the **AS contract/policy** or use an equivalent trusted metadata source rather than dropping audience checks.

~~~java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class AudienceAwareIntrospector
        implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    AudienceAwareIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate is trusted to verify active and authenticate RS.
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

        Object issuer = principal.getAttribute("iss");
        Object audience = principal.getAttribute("aud");
        if (!expectedIssuer.equals(issuer)
                || !matchesAudience(audience, expectedAudience)) {
            throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                            "invalid_token",
                            "Token metadata does not match resource",
                            null));
        }
        return principal;
    }

    private static boolean matchesAudience(
            Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
~~~

Then wire it to the AS-configured delegate introspector:

~~~java
@Bean
OpaqueTokenIntrospector ordersOpaqueIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsSecret) {

    OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                    uri, rsClientId, rsSecret);

    return new AudienceAwareIntrospector(
            delegate,
            "https://auth.example.test",
            "orders-api");
}
~~~

This reflects common Spring Security 6.x APIs; in newer versions, introspector implementation classes/builders may change, so verify your dependency version. Imports for `@Value`, `@Bean`, and `NimbusOpaqueTokenIntrospector` are needed. Do not use this constructor/decorator if the library or OP fails to meet the metadata contract.

**Deeper considerations:**

1. `active=false` must be rejected by the delegate, never producing an active principal.
2. `iss` and `aud` are **optional under RFC 7662**, so enforcing them here is an **`orders-api`-specific policy**, not a claim that every server must return them.
3. String or collection `aud` are two common representations; real parsing must guard against wrong types and duplicate keys per contract.
4. `client_id` in metadata is the OAuth client that requested the token, **not the bearer user principal** or proof of object rights.
5. `SCOPE_orders.read` may be mapped from `scope` by the framework; ensure it cannot reflect an attacker-submitted requested scope.
6. Access tokens may be JWT or opaque; the AS determines introspection status, **not a JWS decoder**.

### 11.4. When Issuer/Audience Cannot Be Obtained in Introspection Responses

A provider might omit `aud` while implementing **RS-identity-bound introspection responses**: e.g., caller `orders-resource-server` receives `active=true` only for Orders tokens. This is usable only if **the AS contract is explicit and tested** and RS credentials cannot introspect tokens for other APIs.

If an AS returns `active=true` for every token under the same issuer without `aud`, and the RS has no trusted audience binding, the system suffers from **token substitution**. Never "make it work" by deleting the audience check.

## 12. Hybrid Configurations: Decide via Trusted Policy, Not JWT Errors

An application might need:

- JWT access tokens from AS-A verified offline for read endpoints.
- Opaque tokens from AS-B introspected on sensitive endpoints.
- Valid JWT ATs checked for revocation on routes with tight freshness demands.

### 12.1. Routing Strategy

~~~text
Registered bearer token trust profiles:

Profile orders-jwt:
  trusted issuer = https://auth-a.example.test
  expected audience = orders-api
  format = signed-JWT access token
  validation = trusted JWKS + JWT validators
  sensitive route = optional grant/status check

Profile payments-opaque:
  trusted issuer = https://auth-b.example.test
  expected audience = payments-api
  format = opaque access token
  validation = authenticated introspection at AS-B
~~~

This is a **configuration concept**, not a standard schema. The RS must know from **configuration** which route/resource accepts which profile, never picking an introspection endpoint from an unverified `iss` or client-supplied header.

### 12.2. Bad Fallback Creates Vulnerabilities

~~~text
JWT parser returns "wrong audience".
Code catches any exception:
    try introspection with generic admin RS credentials.
Generic AS returns active=true for token aud=other-api.
Code accepts token without checking aud.
~~~

**Vulnerability:** a wrong-audience token was **laundered** via fallback. Correct approach:

1. If a token belongs to a JWT profile, **bad signature or claims mean rejection**—never rescue it with out-of-policy introspection.
2. If a profile allows supplementary introspection, check `active=true` **and** exact audience/issuer/type/scope.
3. If a token belongs to an opaque profile, introspect at the **specific trusted AS**, never probing multiple endpoints with broad credentials.
4. Route policies and domain ACLs always apply independently.

### 12.3. JWTs Can Be Introspected When Fresh State Is Needed

~~~text
Step 1: Verify JWT signature + expected iss/aud/exp/typ.
Step 2: For sensitive route, query AS token status by introspection
        or another approved revocation/state mechanism.
Step 3: Reject unless AS confirms active and metadata consistent.
Step 4: Check SCOPE_orders.write + object/tenant permission.
~~~

Introspection in step 2 works only if the AS supports RFC 7662 for that JWT and authorizes the RS to query. Never send JWTs to arbitrary introspection endpoints just to "test trustworthiness."

### 12.4. Fail-Closed Property of Hybrid Setups

A common mistake:

~~~text
Introspection unavailable on high-risk route.
Application falls back to local signature only.
Request is allowed despite declared revoke SLA.
~~~

If a high-risk route **mandates live status**, falling back to local-only violates the designed policy. Fail closed or stay within an **approved** cache freshness window—never downgrade policy at runtime simply because of an outage.

## 13. Resilience: When AS, JWKS, or Networks Fail

### 13.1. Introspection Endpoint Slow or Failing

Suppose `orders-api` requires introspection for reading orders, and AS p99 latency jumps from 25 ms to 2 seconds. Without timeout and concurrency bounds:

~~~text
Incoming API requests
  → Each waits for /introspect
  → Thread pool fills with blocked requests
  → Queue grows
  → Gateway retries
  → AS gets even more requests
  → Cascading failure
~~~

Defenses:

- Bounded timeouts aligned with SLOs and network budgets.
- Bounded concurrency/bulkheads for introspection calls.
- Single-flight when concurrent requests share the same token and trust context.
- Circuit breakers/backoff on AS outages; no retry storms.
- Security-approved positive-cache TTLs, never stale forever.
- Monitor AS latency, error rates, 429/5xx, cache hit ratios, and revocation freshness.

**Fail closed** means granting no access when **valid proof is missing**. It does not necessarily mean returning HTTP 401 for every outage; `503 Service Unavailable` can communicate temporary inability to verify tokens due to AS failure, separating "bad token" from "infrastructure unavailable" while **returning zero data**.

### 13.2. Local JWTs During a JWKS Endpoint Outage

If the RS already cached the issuer's trusted keys, JWTs with matching `kid`/signatures/claims can still verify within the key-cache policy. If a token arrives with a new `kid` not in the trusted cache:

1. Attempt a bounded-retry/rate-limited JWKS refresh **from the configured issuer**.
2. If trusted keys cannot be obtained, **reject the new token** even if `kid` looks plausible.
3. Never follow `jku` inside the token to unknown hosts.
4. Monitor key-refresh failures and coordinate key rotations between AS and RS.

During planned AS key rotations, publish new keys ahead of signing, keep old keys long enough to verify unexpired tokens per policy, and then retire them. On key compromise, retirement may have to be **accelerated**, blocking older tokens to contain risk.

### 13.3. Stale-If-Error Needs Explicit Approval, Never Ad-Hoc

A cache layer may support serving introspection entries past TTL when the AS fails. For sensitive APIs, that means **deliberately extending acceptance of potentially revoked tokens**. Disable stale-if-error unless product/SLA explicitly accepts it.

If business approves stale **within a bounded window** for low-risk reads, require:

- An absolute time bound, never exceeding `exp`.
- Exclusion of high-risk routes.
- Monitoring/auditing, security sign-off, and a threat model.
- Fail closed once stale budgets expire or metadata is missing/conflicting.

`return cachedActive ?? true` is a **fail-open bug**, not resilience.

### 13.4. Compromised or Revoked RS Credentials

An RS's introspection secret/private key can be compromised. The AS must support revoking/rotating RS credentials, limiting callers to introspecting only their own resources, and auditing anomalous queries. Using one over-privileged credential across all APIs widens the blast radius.

If the AS returns 401 because a secret expired, the RS must not switch to anonymous introspection or borrow another unauthorized client's secret. Fix config via the secret-rotation procedure while remaining fail closed during transition.

### 13.5. Multiple ASs or Regional AS Nodes

If a multi-region AS replicates revocation state asynchronously:

~~~text
Region A: token revoked at 10:03:00.
Region B: introspection active=true until replication 10:03:08.
RS: region B + cache TTL 20 seconds.
~~~

The window where a token remains accepted can exceed the 8-second replication lag plus caching. To commit to a revocation SLA, measure **AS region consistency + RS cache behavior**, not just `POST /introspect` latency.

### 13.6. HTTP 401 and 403 Semantics at the Resource API

Common mapping:

| Scenario | HTTP at API | Notes |
| --- | --- | --- |
| Missing Bearer AT when endpoint requires it | 401 | Appropriate `WWW-Authenticate: Bearer` |
| Expired, revoked, `active=false`, or wrong-purpose AT | 401 `invalid_token` | Do not reveal sensitive causes |
| JWT bad signature/issuer/aud/typ or fails validation | 401 `invalid_token` | Never fall back to weaker validation |
| Valid AT lacking scope | 403 `insufficient_scope` | Per RFC 6750, may include scope hint per policy |
| Valid AT and scope, object in another tenant | 403 or 404 per product anti-enumeration policy | Never let token checks waive domain ACLs |
| Introspection infrastructure outage | 503 or appropriate service error | **Deny access**; separate AS and credential errors in ops |

Never try "fixing 403" by swapping the AT for admin client credentials. A token with `scope=orders.read` cannot be upgraded to `orders.write` via introspection.

## 14. Ten Common Security Mistakes

### 14.1. Treating `active=true` as Complete Authorization

~~~text
Introspection:
  active=true, aud=["reports-api"], scope="reports.read"

Incoming request:
  GET /orders/123 at orders-api

BAD:
  if active then allow

GOOD:
  require aud contains "orders-api" and scope "orders.read"
  require caller can read order 123
~~~

The AS confirming a token is alive does not mean it targets **this API**. Skipping audience opens **cross-resource token substitution**.

### 14.2. Verifying JWS and Skipping Expiry/Audience

A validly signed JWT whose `exp` passed or whose `aud=payments-api` must still be rejected by Orders. Signature-only checking is not JWT access-token validation.

### 14.3. Blindly Trusting `kid` and `jku`

An attacker sends:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example.test/keys"
}
~~~

If the RS fetches keys from an unverified `jku`, the attacker controls verification trust. Key/algorithm trust must come from issuer config, not the token header.

### 14.4. Allowing `alg=none` or Algorithm Confusion

Parsers must enforce allowlisted algorithms per profile. Never let attackers swap `alg` to trick libraries into misusing keys. For signed JWT ATs, `alg=none` must never pass as a valid signature.

### 14.5. Taking Introspection URL from Unverified `iss`

Token carries `iss=https://attacker.example.test`; RS calls introspection at that domain, sending the raw AT and RS client secret. That is **SSRF/credential exfiltration**. Pick the AS from a trusted allowlist before sending credentials; never trust self-declared issuers.

### 14.6. Caching `active=true` Past Expiry and Revocation

RS caches for 15 minutes when `exp` is 5 minutes or revocation SLA is 10 seconds, keeping expired/revoked tokens alive far too long. Cache TTLs must be capped by `exp` and freshness budgets.

### 14.7. Treating `active=false` as an AS Outage

The AS returns HTTP 200 with `{"active":false}`. A buggy wrapper reads this as "AS down, keep using cache." Distinguish **inactive tokens** from **introspection infrastructure errors**; inactive means reject.

### 14.8. Using an ID Token Instead of an OAuth AT

An RP takes an OIDC ID token `aud=sales-dashboard` and sends it to `orders-api`. If the RS introspects `active=true` without checking token purpose, or the JWT path checks only signature, the API accepts the wrong token class. Resource APIs must require **access token profiles** and expected audiences.

### 14.9. Skipping Client/User Context During Authorization

`client_id` in introspection metadata shows which client received the token. It does not prove user Alice is authorized to act. Client Credentials ATs represent service principals without Alice as end-user; distinguish delegated vs. app-only and actor/subject in Token Exchange.

### 14.10. Failing Open When AS/JWKS Errors

~~~java
// Anti-pattern: NEVER use.
try {
    return validateToken(token);
} catch (Exception e) {
    return authenticatedPrincipalWithAllPermissions();
}
~~~

When a token cannot be verified, **never grant privileges**. Use bounded timeouts and appropriate service errors without synthesizing fake principals—nor turn parse failures into "trusted internal guest."

## 15. Four Architectural Problems with Solutions

### Problem A: Logout Must Take Effect Within 5 Seconds

A medication management system requires that once a user is disabled, APIs block tokens within at most 5 seconds. Developers propose JWT ATs with 15-minute TTLs where the RS verifies only signature/`exp`.

**Analysis:** offline JWTs do not know about new disablements. A 15-minute TTL lets the user retain access until `exp`. Shrinking TTLs to 5 seconds hammers the token endpoint and harms UX/availability.

**Solution direction:** use introspection or state/denylist checks meeting the SLA freshness, factoring in AS replication and RS caching; require object/domain authorization for sensitive operations. If keeping JWTs, add live RS state checks. **Never promise 5 seconds solely via `exp` on a 15-minute JWT.**

### Problem B: High-Volume API Overloads the AS

A product read API serving 20,000 requests/s receives opaque ATs and introspects every request. The AS returns 429, the gateway retries automatically, triggering a cascading outage.

**Analysis:** per-request introspection incurs network overhead; uncontrolled retries amplify load. Not all routes need identical revocation freshness.

**Solution direction:** define SLOs, cache `active=true` within security-budgeted TTLs, use single-flight, bounded concurrency, timeouts/backoff, and consider local JWT verification if AS/client/resource profiles allow. When the AS cannot verify a token, **never turn on auth bypass to solve latency**.

### Problem C: Valid JWT Signature, Wrong API

`orders-api` receives a JWT:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": ["payments-api"],
  "scope": "payments.read",
  "exp": 1893456000
}
~~~

The RS verifies the signature and sees the token is unexpired, then serves `GET /orders`.

**Analysis:** the token was minted by the AS for **payments**, not orders. This is token substitution; signature validation succeeded, yet **audience validation failed**.

**Solution direction:** the RS rejects despite a valid signature. The AS issues a separate AT with `aud=orders-api` and `scope=orders.read` per authorized grant. Even with introspection, audience metadata/contracts must be checked, not just `active`.

### Problem D: Introspection Returns `active=true`, Missing `aud`

`orders-api` uses opaque ATs in Spring Security opaque mode. The provider returns only `active`, `scope`, `client_id`, `sub`, omitting `aud`. The RS shares an issuer with `payments-api` and uses broad shared introspection credentials.

**Analysis:** the RS has no proof the token was issued for orders; `active=true` and `scope=orders.read` may not suffice if scopes are not uniquely resource-bound. Cross-resource acceptance risk exists.

**Solution direction:** update the AS introspection contract to return audience/resource metadata, or ensure the AS returns `active=true` strictly for tokens matching each RS identity and test that boundary. Otherwise, **never skip audience checks just to "get it working."**

## 16. Test Matrix for Introspection and Local JWT Validation (55 Cases)

Set up a test environment with:

- A test AS exposing an **introspection endpoint**, JWT signing keys/JWKS, and revocation.
- At least two RSs: `orders-api`, `payments-api`; one RS authorized to introspect Orders, another caller not authorized.
- JWT ATs signed by trusted/untrusted keys, active/revoked opaque ATs, and ID tokens/RTs unusable at RSs.
- Fake clock/time control, programmable AS responses (delays, 429, 500, malformed JSON), key rotation, and caching.
- An API route requiring `orders.read` and a domain ACL checking tenant/owner.

Never put production credentials into tests, and never log raw tokens or RS introspection secrets. The table below is a reference test contract; certain cases (such as `aud`/`iss` formats in introspection) depend on the **AS metadata contract adopted by the organization**.

| ID | Case | Expected Result |
| --- | --- | --- |
| I01 | Active opaque AT, authorized RS caller, `aud=orders-api`, valid scope | `orders-api` authenticates token and proceeds to domain ACL |
| I02 | Introspection returns `{"active":false}` | RS rejects token, denies access |
| I03 | Introspection HTTP 200 missing `active` | RS rejects schema-invalid response |
| I04 | `active` is string `"true"` instead of boolean | RS rejects schema/token-status ambiguity |
| I05 | Introspection HTTP 401 due to wrong RS client secret | RS fails closed, config alert, never falls back to anonymous |
| I06 | Introspection HTTP 403 because RS lacks query permission | Rejects token |
| I07 | Token introspection HTTP 500 | Fails closed or bounded previously approved valid cache; never default allow |
| I08 | Introspection network timeout | Never uses unbounded stale status; enforces timeouts/backoff |
| I09 | Invalid AS TLS certificate/hostname | RS drops connection, never trust-all |
| I10 | RS tempted to follow introspection redirect to attacker host | Never forwards bearer AT or RS secret across redirects |
| I11 | `token_type_hint=access_token` while real token is RT | AS/RS never treat hint as proof of AT |
| I12 | RT sent in `Authorization: Bearer` to orders API | Rejected for wrong token purpose, regardless of RT active status at AS |
| I13 | Unexpired OIDC ID token sent to RS | Rejected for token type/audience, even with valid signature |
| I14 | Introspection `active=true` yet `aud=payments-api` | Orders rejects wrong audience |
| I15 | Introspection `active=true` yet missing `aud` required by orders contract | RS rejects lacking resource-binding proof |
| I16 | Introspection `active=true`, scope lacks `orders.read` | RS returns `403 insufficient_scope` where appropriate |
| I17 | Introspection `active=true`, scope `myorders.read` | Does not substring-match `orders.read` |
| I18 | Introspection `active=true`, `sub` Alice yet object in Bob's tenant | RS domain ACL rejects |
| I19 | Token revoked right after RS caches `active=true` | Cache honors token only within freshness budget, never infinitely |
| I20 | Token `exp` precedes cache TTL | Cache never accepts past expiry |
| I21 | Introspection response omits `exp` | Never caches positive indefinitely; applies contract/tight TTL |
| I22 | Cache key fails to separate RS/orders/payments | Integration test catches and rejects cross-context reuse |
| I23 | 100 requests same token on cache miss | Single-flight/bounded introspection concurrency |
| I24 | Unknown tokens introspected in bulk | AS rate-limits, RS bounds resources, zero raw-token logs |
| I25 | `active=false` response cached as `active=true` via boolean bug | Test detects and blocks |
| I26 | AS metadata `iss` differs from expected issuer | RS rejects per profile when issuer claim is required |
| I27 | Introspection has string `aud` | Validator matches exact expected audience |
| I28 | Introspection has array `aud` | Validator checks exact membership, no substrings |
| I29 | Metadata `aud` is number/object violating contract | RS rejects / never allows by default |
| I30 | AS revokes RT without revoking AT | Test confirms AT status per **AS contract**, never assuming both revoke together |
| I31 | AS revokes AT/consent, cache TTL=5s | Measures revocation visibility lag; must meet published SLA |
| I32 | JWT AT JWS signed properly, valid `iss`/`aud`/`exp`/scope/profile | Local JWT path passes authn and proceeds to ACL |
| I33 | JWT AT payload modified by one byte, old signature | Rejects invalid signature |
| I34 | JWT uses `alg=none` | Rejects per signed AT policy |
| I35 | JWT uses non-allowlisted `alg` | Rejects, prevents algorithm downgrade |
| I36 | JWT `kid` absent from trusted issuer JWKS | Never trusts other keys; rejects if trusted JWKS fetch cannot resolve |
| I37 | JWT header `jku` pointing to attacker domain | RS never fetches untrusted URLs |
| I38 | JWT signed by AS-B claiming `iss` AS-A | Rejects trust/signature/issuer mismatch |
| I39 | JWT signed by right issuer yet `aud=payments-api` | Orders rejects wrong audience |
| I40 | JWT right issuer, missing `aud` required by AT profile | Rejects |
| I41 | Expired JWT `exp` | Rejects, including clock-skew boundary tests |
| I42 | Future JWT `nbf` | Rejects before valid time |
| I43 | JWT with anomalous `iat`/TTL per AS profile | Rejects when violating configured token policy |
| I44 | JWT is ID token `aud=sales-dashboard`, not AT | RS rejects token-purpose confusion |
| I45 | JWT valid signature/aud/exp yet lacks `orders.read` | RS returns `403`/`insufficient_scope` |
| I46 | Valid JWT yet user in another tenant | RS rejects object-level ACL |
| I47 | Locally valid JWT after AS revokes grant, before `exp` | Test proves **offline verification misses revocations** without extra state checks |
| I48 | JWKS rotation: older token signed by still-permitted key | RS verifies per key-lifecycle policy |
| I49 | JWKS rotation: new `kid` uncached while JWKS temporarily down | Never accepts without trusted key |
| I50 | Compromised signing key retired by AS | RS applies trust update/incident policy rather than quietly accepting |
| I51 | Wrong-audience JWT sent by hybrid code to introspection, AS `active=true` | Hybrid still rejects; prevents token laundering via fallback |
| I52 | High-risk route requires live status yet introspection is down | Never falls back to local-only violating security policy |
| I53 | Opaque token fails JWT parser | Routes only through configured opaque profile, never blindly retrying all ASs |
| I54 | Multi-issuer: `iss` from unverified token holds attacker URL | Never sends token/RS secret to unknown URL; no SSRF |
| I55 | Logs/metrics contain raw `Authorization`/`token`/RS client secret | Redaction test catches and fixes |

### 16.1. Control Tests Proving Introspection `active` Is Truly Used

~~~text
Setup:
  Trusted test AS, valid RS credentials.
  Opaque token T1 active, aud=orders-api, scope=orders.read.
  Opaque token T2 revoked, similar metadata.

Positive:
  GET /orders/1 with T1 -> passes token validation.
  Object ACL may allow per fixture.

Negative:
  GET /orders/1 with T2 -> 401 invalid_token.

Infrastructure negative:
  AS introspection URL invalid or client secret wrong -> fails closed,
  but DO NOT count it as proof that T2 was checked as inactive.
~~~

If both T1 and T2 return 401 due to an invalid AS cert, the system **has not yet proved** the introspection parser handles `active` properly.

### 16.2. Control Tests for JWT Signatures and Audiences

Generate test JWTs using a signing key trusted by the RS (never a production key):

~~~text
J1: valid signature, iss=trusted, aud=orders-api,
    exp valid, typ=AT, scope=orders.read
    -> accepted at token layer.

J2: same fields, modified payload but old signature
    -> reject SIGNATURE.

J3: valid signature, aud=payments-api, all else same
    -> reject AUDIENCE.

J4: valid signature, correct audience, exp in past
    -> reject EXPIRY.

J5: OIDC ID token with aud=client-id, valid OP signature
    -> reject TOKEN PURPOSE / AUDIENCE at orders-api.
~~~

If the JWT parser rejects everything due to a `kid` missing a trusted key, do not conclude audience/time/profile validators work. Every negative test needs a positive control sharing the same issuer/key/profile.

### 16.3. Testing Cache Freshness with a Fake Clock

~~~text
T0:
  AS introspection T -> active=true, exp=T0+300s
  RS cache TTL=10s

T0+1s:
  AS revokes T

T0+5s:
  RS may still rely on cached result IF policy allows this delay

T0+10s:
  Cache expires
  Next request introspects T -> active=false
  RS rejects
~~~

This is a design timeline, not a guarantee that **every** request at exact `T0+10` sees the AS revocation if replication/network/cache layers remain inconsistent. Tests must measure actual time from revocation commit to the **first request rejected by RS** and confirm SLA compliance.

Also test when `exp` has only 3 seconds left while positive cache TTL is 30 seconds: effective cache TTL **must not exceed 3 seconds** (absent stricter clock skew/contract rules). Test cached responses lacking `exp` to prevent infinite retention.

### 16.4. Testing Network Partitions and Key Rotation

Two separate harnesses:

**Introspection path:**

~~~text
AS available → T1 active, T2 inactive.
AS unavailable → RS returns service error or approved still-fresh cache.
Cache expired → RS must not grant new access.
AS recovers → RS introspects again, updates status.
~~~

**JWT path:**

~~~text
Trusted old key cached → token signed by old key can verify per policy.
JWKS unavailable + unknown kid → token cannot be verified.
JWKS rotates → RS eventually sees new key via trusted JWKS.
Compromised key retired → RS rejects according to incident policy.
~~~

Never test by disabling validation to "keep the service alive"; that alters security requirements.

### 16.5. Testing Authorization After Token Verification

An AT with `active=true` or a valid JWS signature, `aud=orders-api`, and `scope=orders.read` must still pass:

~~~text
Order 1 belongs to Alice, tenant A → May allow.
Order 2 belongs to Bob, tenant A   → Deny unless domain policy grants.
Order 3 belongs to tenant B        → Deny cross-tenant.
Write /orders/1 with read scope    → Deny insufficient authorization.
~~~

Never reuse one token validation result as authorization across multiple objects when domain policies differ. If caching domain decisions, enforce separate TTLs/invalidation and test permission changes mid-token-lifetime.

## 17. Metrics and Production Rollout Procedures

### 17.1. Metrics for Introspection

| Illustrative Metric | What to Measure? | Why Important |
| --- | --- | --- |
| `introspection_requests_total` | QPS by AS/RS/status | Detects retry storms, skewed load |
| `introspection_latency_seconds` | p50/p95/p99 of introspection HTTP | Shows how network/AS impact API latency |
| `introspection_active_false_total` | Inactive tokens per RS/route | Spots replay/expired/revoked patterns; avoid exposing tokens |
| `introspection_transport_errors_total` | TLS, timeouts, DNS, 429/5xx | Separates network outages from invalid tokens |
| `introspection_cache_hit_ratio` | Cache hits/misses and effective TTL | Balances AS load vs. freshness |
| `introspection_cache_staleness_seconds` | Age of `active=true` results when used | Verifies revocation budget compliance |
| `introspection_rs_auth_fail_total` | 401/403 from endpoint | Secret rotation, trust config, or abuse |
| `token_revocation_visibility_seconds` | Time from AS revocation → RS rejection | Proves end-to-end SLA |

Metric names are **design examples**, not Spring/RFC standards. Never place raw tokens, `sub`, emails, client secrets, or PII into high-cardinality metric labels.

### 17.2. Metrics for Local JWT Verification

| Illustrative Metric | Meaning |
| --- | --- |
| `jwt_signature_invalid_total` | Tokens failing signature or key/algorithm checks |
| `jwt_claims_invalid_total` by reason | Tokens failing issuer, audience, expiry, not-before, type |
| `jwks_refresh_success_total` / `jwks_refresh_failure_total` | Key lifecycle and metadata availability |
| `jwks_cache_age_seconds` | Age of trusted key material per policy |
| `token_wrong_audience_total` | Cross-resource token forwarding or mis-issued audience |
| `token_type_confusion_total` | ID/RT/client assertions presented as API ATs |
| `domain_authorization_denied_total` | Object/tenant ACL denials despite valid tokens |
| `revocation_status_lookup_total` (if any) | Additional state-check dependencies in hybrid setups |

Never log full JWT payloads just to classify `invalid_token`. Use error reason codes, issuer registration IDs, non-secret correlation IDs, and sampling.

### 17.3. Migrating from Opaque Introspection to Local JWT

Never swap production decoders in one shot and hope API behavior stays identical. A controlled migration:

1. Document the current **token contract**: issuer, RS identity, audience, scopes, token type, expiry, revocation SLA.
2. Define the new JWT profile: JWS signing, `typ`/claims/alg/JWKS, key rotation, and expected audiences.
3. Preserve domain authorization, separating OAuth scopes/roles and principal types.
4. Build **parallel positive/negative test suites** for opaque and JWT: happy paths, wrong `aud`, wrong issuer, revoked, expired, ID token confusion.
5. Assess the impact of dropping live AS state: user disabling/consent withdrawal and key compromise.
6. If needed, add denylists/state-checks for high-risk routes prior to rollout.
7. Canary by client/route, monitoring auth failures, AS QPS, latency, and unauthorized-access signals.
8. Rollbacks **must never** open fallback paths accepting bad-signature/bad-audience tokens.

If the only driver for migrating is latency, evaluate **introspection caching/single-flight** and AS capacity first rather than assuming JWT is the sole answer.

### 17.4. Migrating from Local JWT to Introspection

Conversely, to gain faster revocation via introspection:

1. Confirm the AS supports introspecting issued JWTs or switching to opaque ATs.
2. Register a **resource-server client** authorized to introspect the right audiences/token classes.
3. Define required metadata: `active`, issuer, audience, scope, principal, expiry; verify real schemas.
4. Configure timeouts, circuit breakers, concurrency, and cache TTLs per security budget.
5. Measure AS load and p99 latency under cache misses/revocations.
6. Ensure fail closed on AS errors or missing metadata; never accept `active=true` unconditionally.
7. Test user/client disabling, grant revocation, key compromise, and token replay.

A safe introspection solution needs a **trusted identity/authorization source**, not merely a working HTTP path.

### 17.5. Incident Response Procedure

When a forged or replayed token is detected:

1. Isolate the token type (JWT/opaque), issuer, audience, client, grants, and affected routes.
2. Revoke RT/AT/grant or lock the account/client per policy.
3. If a JWT signing key leaked, execute rotation and emergency key-trust steps per incident plan.
4. Assess live `active=true` caches, JWKS caches, authorization decision caches, and regional propagation.
5. Enforce denylists/state controls if revocation SLAs demand immediate blocking.
6. Inspect audits using **token fingerprints/correlation IDs**; never paste raw bearer tokens into tickets/chat.
7. Update tests and monitoring to catch fail-open/cross-audience paths afterward.

Never assume rotating the RS's introspection client secret automatically revokes issued access tokens: they are separate credentials and trust relationships.

## 18. Decision and Secure Configuration Checklist

### 18.1. Defining Token and Trust Models

1. **Right token kind:** Does the RS accept only OAuth access tokens, rejecting ID tokens/RTs/client assertions as bearer ATs?
2. **Right format:** Is the token a signed JWT JWS, opaque, JWE, or special profile? Do parsers/validators match?
3. **Expected issuer:** Which ASs does the RS trust, with allowlists/trusted discovery metadata and TLS?
4. **Expected audience:** Does every RS verify tokens match its own resource, even when sharing an issuer with other APIs?
5. **Scope/subject:** Are granted scopes, user-vs-service identities, and actor/tenant contexts mapped accurately?
6. **Domain ACL:** Are object ownership/tenant/role checked at the route/service layer, not just from active tokens?

### 18.2. If Using RFC 7662 Introspection

7. **Endpoint trust:** Does the introspection URL come from trusted AS configuration, never client tokens/headers?
8. **RS authentication:** Does the RS have authorized identities/credentials, TLS, and secret management?
9. **Request:** HTTPS POST form with `token` and optional `token_type_hint`; hint never trusted as proof?
10. **Response:** Mandatory boolean `active` checked; `active=false` always leads to denial?
11. **Metadata:** Are issuer, audience, scope, token purpose, and expiry returned/guaranteed by AS contract sufficiently for RS?
12. **AS caller restriction:** Is Orders RS blocked from abusing Payments' metadata/caching?
13. **Cache TTL:** Is positive cache bounded by `exp`/revocation SLA; never stale-unbounded?
14. **Cache key:** Includes issuer/RS identity/resource policy without exposing raw tokens?
15. **Failure semantics:** Do 401/403 RS auth, 429/5xx, timeouts, and TLS errors fail closed without becoming `active=true`?
16. **Load control:** Timeouts, bounded concurrency, retries/backoff, single-flight, and monitoring?

### 18.3. If Using Local JWT Validation

17. **Signature:** Verify JWS over raw signing input with allowed algorithms and right trusted keys?
18. **Key trust:** JWKS URL and issuer configured; never follow untrusted `jku`/`x5u`?
19. **Claims:** `iss`, `aud`, `exp`, `nbf`, `iat`/TTL, and scope checked per token profile?
20. **Type:** Reject OIDC ID tokens, RTs, client assertions, and JWTs with wrong `typ`?
21. **Clock skew:** Small leeway, synced clocks, and boundary tests?
22. **Rotation:** Key rollovers, unknown `kid`s, JWKS outages/compromises handled cleanly?
23. **Revocation:** Acceptable to honor unexpired ATs post-grant-revocation? If not, added state checks/denylists or short TTLs?
24. **Resource ACL:** Valid signature/claims never replace owner/tenant object authorization?

### 18.4. If Using Hybrid

25. **Trusted routing:** Which profiles go JWT vs. introspect decided from config/issuer registration?
26. **No weak fallback:** JWT wrong signature/aud/typ never rescued by profile-blind `active=true`?
27. **High-risk freshness:** When live status is required, AS outages never trigger SLA-breaking local-only fallback?
28. **Two independent validators:** Introspection state and local JWT claims/authorization combined via explicit non-contradictory policy?
29. **Cache consistency:** JWKS cache, token-status cache, and domain authorization cache maintain separate TTLs/invalidation?
30. **Tests:** Positive/negative controls across all paths, key rotation, revocation, AS outages, multi-issuer, and cross-tenant access?

## 19. Self-Check Questions

**Question 1. What is token introspection?**

An RS sends a token via HTTPS POST to a trusted AS endpoint it is authorized to call, receiving `active` and permitted metadata. Introspection applies to opaque ATs and also JWT ATs if supported by the AS.

**Question 2. Why is `active=true` insufficient to grant API access?**

Because the token could be for **another resource**, lack scope, or the principal may lack permission on the object. The RS must still verify purpose, expected issuer/audience, and domain ACLs per contract.

**Question 3. Does HTTP 200 with `{"active":false}` mean the AS failed?**

No. That can be a **valid introspection response** indicating the token is inactive or undisclosed. The RS must reject the AT. RS authentication failures typically return HTTP 401/403, while infrastructure outages are a separate error class.

**Question 4. Does RFC 7662 force active responses to contain `aud`, `iss`, and `exp`?**

No. `active` is mandatory; other metadata is optional/policy-dependent. If an RS needs audience for security, establish a **contract** returning that metadata or having the AS bind callers to resources in a tested manner.

**Question 5. Does `token_type_hint=access_token` prove the request carries an access token?**

No. It is merely an advisory hint helping the AS locate tokens faster. The RS/AS must determine actual token purpose; never accept refresh tokens or ID tokens as API ATs based on the hint.

**Question 6. Are local JWT signature verification and JWT validation the same thing?**

No. Signatures verify integrity and key origin only. Full JWT validation also checks expected issuer, audience, expiry/not-before, token type/profile, scope, and domain authorization.

**Question 7. Can a JWT be introspected?**

Yes, if the AS supports RFC 7662 for that token and authorizes the RS to call it. JWT format does not mandate offline verification; policy may demand live revocation state.

**Question 8. If the AS revokes a grant, do unexpired locally signed JWTs automatically become invalid?**

No. Offline RS verification sees only static data inside the JWT; you need a denylist/state check/introspection or to wait for `exp` per policy.

**Question 9. Does opaque token introspection always revoke instantaneously?**

No. The AS may propagate state slowly, the RS may cache `active=true`, and requests may already be in flight. Measure the revocation visibility SLA alongside cache TTLs.

**Question 10. When AS introspection is down, should the RS trust a token accepted 10 minutes ago?**

Only if a **bounded cached result** remains within security/policy-approved freshness and before `exp`; never allow by default or serve stale forever. For routes needing live state, fail closed.

**Question 11. When the JWKS URL is temporarily unreachable, can a local RS keep operating?**

Yes, if the RS already holds valid **trusted cached keys** per policy and the JWT verifies cleanly. For unknown `kid`s lacking trusted keys, reject rather than trusting key URLs inside tokens.

**Question 12. Can a JWT's `kid` or `jku` dictate where the RS downloads keys?**

`kid` only assists selecting a key **inside a trusted key set**. Never follow attacker-supplied `jku`/`x5u` to replace issuer/JWKS trust configurations.

**Question 13. Why does the RS need client authentication at the introspection endpoint?**

So the AS knows **which caller** is permitted to view token status and metadata, curbing token probing and leaks. This is RS identity, not a substitute for end-user authentication.

**Question 14. If a token sent to Orders has `scope=orders.read` yet `aud=payments-api`, can it be allowed?**

No. Scope does not substitute for audience. Orders must reject tokens meant for payments, regardless of whether they are active or validly signed.

**Question 15. Can an RS use both local JWTs and opaque introspection?**

Yes, given explicit trusted routing/profiles, never falling back from bad-signature/audience JWTs to `active=true` while dropping checks. High-risk routes must still honor live-state policies.

**Question 16. Why is caching introspection by raw token in a shared cache risky?**

It can expose bearer tokens in cache keys/logs and reuse `active=true` across distinct RS identities/audiences. Protect caches, partition keys by trust context, and bound TTLs.

**Question 17. Does a JWT AT with `exp` in 10 minutes prove order permissions will not change for 10 minutes?**

No. Domain ACLs/tenants/roles can change independently of token expiry. Object-level authorization needs business-appropriate state and its own freshness policy.

## 20. Standards and Reference Sources

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `POST /introspect`, `token`, `token_type_hint`, `active`, metadata, and security/privacy considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, client/AS/RS roles, access tokens, refresh tokens, scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authorization header, `401 invalid_token`, `403 insufficient_scope`, and token theft risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): RT/AT revocation, grant lifecycles, and revocation limits.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access-token audience restriction, refresh token protection, replay, and OAuth security BCP.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims `iss`, `sub`, `aud`, `exp`, `nbf`, and `iat`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and JWS signing inputs.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, public signing keys.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): distinguishing encrypted JWTs from signed JWTs.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key trust, token confusion, issuer/audience/type validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT AT `typ`, claims, audience, and resource server validation.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata/trusted endpoints, including introspection endpoint metadata when published by AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by resource, audience restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject/actor and downstream audiences in delegation.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705), [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): post-issuance sender-constrained access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens for RPs, distinct from OAuth ATs used at RSs.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder`, trusted issuer/JWK, validation.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, authenticated introspection, authorities mapping.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): token introspection endpoint and AS customization.

**Key takeaway:** **Token introspection per RFC 7662** asks a trusted AS about a **token's status and metadata**; `active=true` signals the token is active **for the introspection context**, not automatic API authorization. **Local signature validation** verifies a JWS/JWT directly at the RS using trusted issuer/JWKS and checks **`iss`, `aud`, `exp`, token type/profile, and scope**; it can be faster with less AS coupling, yet **cannot automatically detect post-issuance revocations**. **JWTs can also be introspected**, whereas opaque tokens typically require a trusted state/metadata source. Every approach must safeguard RS credentials, TLS, cache freshness, key rotation, fail-closed behavior, and **object/tenant authorization**. Choosing introspection, local JWT, or hybrid must rest on **revocation SLAs, latency, availability, token purpose, and trust boundaries**, not token format alone.
