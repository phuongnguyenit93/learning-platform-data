# Response Claims from Introspection

An **Invoice API** receives a request carrying an access token string `Authorization: Bearer ...`. This token may be an **opaque token** that the API cannot read on its own. The API calls the Authorization Server's (AS) **introspection endpoint** to ask: *"Is this token currently active, which client/subject was it issued to, which resource is it intended for, what scopes does it carry, and until when is it valid?"* The AS returns **JSON containing the introspection response claims**. The Resource Server (RS) must interpret each claim according to the protocol and **never permit an operation merely because `active=true` is present**.

The topic **"Response Claims from Introspection"** belongs to the **Introspection** chapter in the **Security Token Security Fundamentals** module. It focuses on **RFC 7662 — OAuth 2.0 Token Introspection**: the mandatory `active` claim, optional claims `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, `jti`; authentication/authorization semantics; JSON types; caching, revocation; handling JWT/opaque and bearer/sender-constrained tokens; and the checks required before returning data to the caller.

**Core point:** Introspection is **the AS supplying token state information to an authorized querying party**, not the API "reading a token and blindly assuming every claim is valid." A `{"active":true}` response confirms only the active condition **according to the AS at the time of inspection**. The RS must still verify **issuer/trust context, audience, scope, lifetime per contract, token type, subject/client binding, and permissions on individual resources**.

## 1. Where Does Introspection Fit in the OAuth Model?

| Component | Example | Role |
|---|---|---|
| **OAuth Client** | Invoice Web or Billing Worker | Obtains access token and sends it to the Invoice API |
| **Authorization Server** | `https://auth.example.test` | Issues tokens, manages token state, and returns introspection responses |
| **Resource Server** | Invoice API | Verifies tokens and decides API access |
| **User/Resource Owner** | An, in a user-delegated grant | May be the subject/approver of the grant; not present in every `client_credentials` flow |
| **Introspection endpoint** | `https://auth.example.test/oauth2/introspect` | A **protected** endpoint where RSs or authorized parties query token info |

A request to the Invoice API follows this flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Invoice API / Resource Server
    participant AS as Authorization Server
    C->>RS: GET /invoices/INV-42, Bearer token T1
    RS->>AS: POST /introspect with T1 + RS credentials
    AS->>AS: Authenticate/authorize introspection caller
    AS->>AS: Determine state and disclosable claims
    AS-->>RS: JSON active, scope, client_id, sub, aud, iss, exp...
    RS->>RS: Check active, audience, issuer, scope, time
    RS->>RS: Check tenant and ownership of INV-42
    alt All conditions pass
        RS-->>C: 200 authorized invoice
    else Token/permissions unsuitable
        RS-->>C: 401 or 403 per error type
    end
~~~

There are **two trust channels**:

1. **Client → RS:** The access token is presented to prove API calling rights under OAuth. The RS must never trust claims injected by the caller outside the token.
2. **RS → AS:** The RS uses **its own credentials/authorization** to call the introspection endpoint over TLS to the configured AS. Access token T1 is **the subject under inspection**, not implicitly a credential authorizing the RS to access the introspection endpoint.

**Do not confuse:** `client_id` of the **introspected token** is usually the OAuth client that received the token; the `client_id`/credential used to **authenticate the RS calling introspection** may be **a different client registration**. Mixing these two identifiers easily leads to wrong authorization or misattributed logs.

## 2. Request and Response per RFC 7662

The RS sends an HTTP **POST** request with an `application/x-www-form-urlencoded` body:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<percent-encoded-opaque-access-token>&token_type_hint=access_token
~~~

- `token`: **required**, the exact token string to inspect. In an actual POST form, properly **URL-encode** the token value rather than concatenating raw strings into URLs.
- `token_type_hint`: **optional**, hints at the token type to help the AS look it up efficiently; common values are `access_token` or `refresh_token` per registry/contract. **Hints are not proof of token type**, and the AS must never trust the hint over the real token.
- `Authorization: Basic ...`: in the example, how the **RS authenticates/is authorized** to access the introspection endpoint. Other ASs may support mTLS/private keys or other protected mechanisms. Never put client secrets in URLs or hardcode them in source.

### Response When the Token Is Active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "invoice:read invoice:export",
  "client_id": "invoice-web",
  "username": "an@example.test",
  "token_type": "Bearer",
  "exp": 1800000900,
  "iat": 1800000000,
  "nbf": 1800000000,
  "sub": "user:an",
  "aud": ["invoice-api"],
  "iss": "https://auth.example.test",
  "jti": "illustrative-token-id-01"
}
~~~

This is a **complete example for learning claims**; not every AS returns all fields. Under RFC 7662, **only `active` is required**; other claims are **optional** and may be filtered by the AS based on RS permissions. For this reason, a production system must **negotiate a response contract**: which claims the API needs, whether missing ones cause rejection or use an alternative trusted source, and what disclosure permissions the AS grants.

### Response When the Token Is Inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
~~~

**HTTP 200 + `active=false` is a valid introspection outcome**, not a network error. RFC 7662 recommends **not including claims other than `active`** when a token is inactive, avoiding leaking data about invalid, revoked, or undisclosed tokens to the caller.

Upon receiving `active=false`, the RS must **not accept that token for API access**, regardless of what `scope` or `sub` the client sends in the request. Inactive state can cover nonexistent, expired, or revoked tokens, or tokens withheld from the RS by policy; **never use the response to probe detailed causes and expose them to untrusted callers**.

### HTTP 401 Differs from `active=false`

If the **RS is not permitted to call introspection** (e.g., invalid/expired credentials), the AS may return HTTP 401 per endpoint protection rules. That **does not prove the user's access token is inactive**; it proves the introspection check **could not be reliably performed**. The RS must not "fail open" and allow the request merely because introspection is unavailable.

## 3. Mandatory Claim: What Exactly Does `active` Mean?

**`active`** is a **required JSON boolean**:

~~~json
{"active":true}
~~~

or:

~~~json
{"active":false}
~~~

Do not substitute the string `"true"`, the number `1`, `null`, or a missing field for a boolean. A strict RS implementation should **reject schema-invalid responses** rather than performing loose JavaScript/Python-style type coercion.

### Active from the AS's Perspective

Per RFC 7662, `active=true` typically means the token was issued by the AS, is within its valid lifetime, and has not been revoked; the AS may apply **additional conditions of its own** when determining `active`, such as client state or RS introspection permissions.

However, `active` **does not by itself confirm**:

- The token belongs to the **right issuer** trusted in the Invoice API configuration.
- The token carries an **audience targeting the Invoice API**.
- The token holds `invoice:read` or `invoice:approve`.
- The token is an **access token** (rather than a refresh token or another token type).
- Sender-bound proof was validly verified on the **current request**.
- The user or service is authorized to read the **specific invoice** or access the current tenant.
- The introspection response will remain valid forever in a cache.

### `active=false` Is Not a Root-Cause Classification Code

Never add logic like:

~~~text
if active=false and "exp" absent:
    assume revoked
else if active=false and "sub" absent:
    assume token never existed
~~~

Those claims are **optional** even when active, so detailed state cannot be deduced from their absence. The RS should convert `active=false` into an **unacceptable token** and return an appropriate response per API security policy, never building an endpoint letting callers probe "whether a token ever existed."

## 4. Table of All Standard RFC 7662 Response Claims

| Claim | JSON Type per RFC 7662 | Meaning | What RS Must Remember |
|---|---|---|---|
| **`active`** | **boolean, required** | Whether AS deems the token currently active | `true` is insufficient alone to permit API access |
| `scope` | **string**, optional | **Space-separated** list of OAuth scopes | Match scopes by exact token, not substring |
| `client_id` | **string**, optional | Identifier of OAuth client issued the token | Not the subject/end-user or a secret |
| `username` | **string**, optional | Human-readable name of authorizing Resource Owner | Unsuitable as an immutable identity/authorization key |
| `token_type` | **string**, optional | Token usage style per OAuth token type, e.g., `Bearer` | `Bearer` does not prove token is a purpose-matched access token |
| `exp` | **JSON number** carrying `NumericDate`, optional | Timestamp after which token is no longer accepted | Unit is **seconds since Unix epoch**, not milliseconds |
| `iat` | **JSON number** carrying `NumericDate`, optional | Timestamp when token was issued | Not OIDC's `auth_time` |
| `nbf` | **JSON number** carrying `NumericDate`, optional | Token must not be used before this time | Reject too early; handle bounded clock skew |
| `sub` | **string**, optional | Subject to whom token was issued within issuer context | Do not assume end-user for `client_credentials` |
| `aud` | **string or array of strings**, optional | Intended audience/resource(s) of the token | Check **exact RS audience**, never check host via `contains` |
| `iss` | **string**, optional | Token issuer | Check trusted issuer per contract; never read from caller input |
| `jti` | **string**, optional | Token identifier | Does not automatically prove single-use code/token |

**Important:** In RFC 7662, all claims other than `active` **are optional at the protocol level**. A production Invoice API may require `iss`, `aud`, `exp`, and `scope` under an **internal contract with the AS**; that is a **stricter policy than the RFC**, not a claim that the RFC forces every AS to return them.

### Extended Claims May Exist

RFC 7662 permits additional fields per registry/profile/AS contract, for example:

- `cnf` to represent token binding when sender-constrained profiles are supported.
- `authorization_details` in systems using Rich Authorization Requests (RFC 9396) per contract.
- `tenant_id`, `roles`, or `permissions` defined by the AS.
- Custom-named claims describing token class, grant, or session, if agreed by AS/RS.

**Never trust extended claims simply because they appear.** Verify which issuer produced them, schema/type, integrity/TLS delivery, decision authority, lifetime, and visibility rules. **A trusted AS-issued `tenant_id` does not replace per-record ownership checks.**

## 5. Reading `scope`: String, Not Array

Per RFC 7662, `scope` **if returned** is a **JSON string** containing a **space-separated** list of scopes:

~~~json
{
  "active": true,
  "scope": "invoice:read invoice:export"
}
~~~

Never assume the response will be:

~~~json
{
  "active": true,
  "scope": ["invoice:read", "invoice:export"]
}
~~~

The array in the second example is **not the standard RFC 7662 `scope` format**. If an AS extends the schema with a different format, build an explicit contract-aligned adapter; never silently coerce arbitrary types or treat schema errors as "all scopes granted."

### Matching Scopes by Exact Element

~~~text
scope = "invoice:read invoice:export"

Need invoice:read    -> MATCH
Need invoice:approve -> NO MATCH
Need invoice         -> NO MATCH
Need read            -> NO MATCH
~~~

**Do not use:**

~~~java
// WRONG: substring matching; "invoice:read-all" also contains "invoice:read".
boolean allowed = scopeString.contains("invoice:read");
~~~

**Do use:** split on spaces, discard empty elements per valid parser rules, then perform **exact, case-sensitive** matching per scope. `invoice:read` differs from `Invoice:Read` unless a specific profile defines normalization.

Scope is a **necessary condition**, not full data authorization: a token with `invoice:read` whose subject is in tenant A must still not read tenant B's invoices.

## 6. `client_id`, `sub`, and `username`: Three Distinct Identities

Example user-delegated token:

~~~json
{
  "active": true,
  "client_id": "invoice-web",
  "sub": "user:an",
  "username": "an@example.test",
  "scope": "invoice:read",
  "aud": "invoice-api"
}
~~~

Read accurately:

- **`client_id=invoice-web`:** the OAuth client that received the token under the grant.
- **`sub=user:an`:** the token's subject per issuer/profile; usable to bind identity in the API **after verifying the right issuer and contract**.
- **`username=an@example.test`:** a human-readable display name that can change or lack uniqueness; **never use as a stable authorization key**.

### Is `client_credentials` Different?

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "invoice:sync",
  "aud": ["invoice-api"],
  "iss": "https://auth.example.test",
  "exp": 1800000900
}
~~~

This is an illustrative **workload** token, not representing an interactive end user. `sub` or `username` may be **absent**; in some profiles, `sub` may be a **service/client identity**, not a person. **Never invent `user_id=client_id` or grant user permissions to a workload solely from the `client_id` claim.**

If an API has both **delegated user** and **service-to-service** modes, distinguish token class/purpose per AS/RS contract and authorize each mode separately; never rely on the presence or absence of `sub` as the sole classifier.

## 7. `aud`, `iss`, and `token_type`: Right Target, Right Source, Right Purpose

### Audience Is Where the Token Is Allowed to Be Used

`aud` can be a **string**:

~~~json
{"active":true,"aud":"invoice-api"}
~~~

or an **array of strings**:

~~~json
{"active":true,"aud":["invoice-api","reporting-api"]}
~~~

The Invoice API must accept the token only if **the audience matches the configured RS identifier**. Never check `aud` with `contains("invoice")`, URL suffixes, or assume an AS-active token works for every API.

If `aud` is **absent** yet the API enforces audience isolation, that response **fails policy**. Never infer audience from the HTTP request path, proxy hostname, or `client_id`.

### Issuer Is a Trust Boundary

`iss` identifies the token's issuer. The RS must receive introspection responses from a **configured trusted AS**, and if `iss` is present per contract, match it **exactly** against the expected issuer:

~~~text
Expected issuer: https://auth.example.test
Received iss:    https://other.example.test
Decision:        REJECT
~~~

Do not pick introspection URLs arbitrarily from caller-sent tokens or HTTP headers. An API supporting multiple issuers needs an explicit mapping **issuer → introspection endpoint → credential → audience/policy** to prevent OAuth mix-up/token substitution.

### What Does `token_type` Say?

`token_type="Bearer"` states the **token presentation/usage style** per OAuth contract; it is insufficient to conclude "this is definitely an access token and cannot be a refresh token." `token_type_hint=access_token` in the request is also only a **hint**.

The Resource Server needs to know **token purpose** via profile/AS contracts and AS-side checks; never accept a refresh token as an access token merely because introspection returned `active=true` or a caller claimed a token type. If the AS supports introspecting multiple token classes, enforce **protections distinguishing token types** and RS introspection permissions.

## 8. `exp`, `iat`, `nbf`, and `jti`: Time and Identification

In introspection responses, timestamps like `exp`/`iat`/`nbf` are **`NumericDate` in Unix epoch seconds**:

~~~json
{
  "active": true,
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "illustrative-token-id-01"
}
~~~

### Checking Time Independently of `active`

| Condition | Meaning |
|---|---|
| `now < nbf` | Token has not yet reached its valid start time |
| `now >= exp` | Token has expired |
| `iat` unreasonably far in the future | Possible clock/issuer error or invalid data |
| Duplicate `jti` across tokens | Usable for audit/dedupe per profile; does not itself stop replay |

The AS normally evaluates timestamps when returning `active`, yet the RS can **double-check** against `exp`/`nbf` per contract. An RS cache lifetime **must never exceed `exp`** when that claim is present. Watch the difference between **epoch seconds** and **epoch milliseconds**: confusing units can cause tokens to be accepted far too long or wrongly rejected.

### Does `jti` Prevent Replay?

`jti` is a **token identifier**, **not a proof-of-possession mechanism**. A bearer token with a fixed `jti` can still be copied; the RS checks signature/state and can use `jti` in denylists/revocation/audits **when designed synchronously**, but should not blindly enforce single-use per API request, which would break normal access token usage.

### `auth_time` Is Not `iat`

In OIDC, `auth_time` (if issued per profile) records **when end-user authentication occurred**, whereas `iat` on an introspected access token records **when the token was issued**. If an API needs authentication freshness or ACR for sensitive actions, require appropriate **claims or trust contracts** (such as RFC 9470 step-up), never assuming a "newly minted token" means "the user just re-entered a password/MFA."

## 9. Resource Server Processing Flow: `active=true` Is Insufficient

A secure API must turn an introspection response into a **multi-layered decision**, not a single flag check.

~~~mermaid
flowchart TD
    A["API receives access token in Authorization header"] --> B{"Exactly one Bearer token, valid scheme/profile?"}
    B -- "No" --> X["401 per OAuth Bearer policy"]
    B -- "Yes" --> C["Call trusted introspection endpoint with RS auth"]
    C --> D{"Connection and JSON response verified?"}
    D -- "No" --> Y["Fail closed / 503 or 401 per policy"]
    D -- "Yes" --> E{"active is boolean true?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Issuer, audience, token purpose valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"exp, nbf, and sender proof valid?"}
    G -- "No" --> X
    G -- "Yes" --> H{"Scope and business permissions sufficient?"}
    H -- "No" --> Z["403 or denial response per policy"]
    H -- "Yes" --> I["Execute API, return only permitted data"]
~~~

Middleware ordering may vary, yet the **invariants** remain fixed:

1. **Extract token via proper channel**: use `Authorization: Bearer <token>` per RFC 6750 when supporting Bearer; do not prioritize query strings or untrusted custom headers.
2. **Call the right AS**: preconfigured endpoint/issuer or chosen via trusted mapping, TLS verified, and RS authorized for introspection.
3. **Validate response types**: `active` must be boolean; `active=false` or bad schemas never allow access.
4. **Check token purpose and binding**: response must describe a token valid for this exact RS, with expected audience, issuer, and grant/profile; if sender-constrained, verify request proof.
5. **Check lifetimes**: `exp`/`nbf` and cache deadlines (if any) per policy, never using stale data past expiry.
6. **Check scope/role/tenant/object**: allow only after all business conditions hold.

### Example: Two Requests Both Having `active=true`

~~~text
Introspection response A:
  active = true
  aud = ["invoice-api"]
  scope = "invoice:read"
  sub = "user:an"

Call GET /invoices/INV-42 (belongs to user:an):
  may be allowed after checking issuer, expiry, ownership.

Introspection response B:
  active = true
  aud = ["payments-api"]
  scope = "invoice:read"
  sub = "user:an"

Call GET /invoices/INV-42:
  REJECT because token is not intended for the Invoice API.
~~~

Even response A does not let An read Binh's or another tenant's invoices. **Active = token state**, whereas **authorization = permission for the specific request**.

### Introspection Does Not Replace API Client Authentication

With Bearer tokens, whoever possesses the token can try using it. `active=true` does not prove the current caller is the original holder. If the threat model requires proof-of-possession, use sender constraints (DPoP/mTLS) and verify proofs rather than expecting `sub` or `client_id` to solve token theft.

## 10. JWTs and Opaque Tokens with Introspection

An **opaque token** is normally just a reference string; the RS cannot parse its claims and must ask the AS. A **JWT access token** can be verified offline by the RS using signatures/JWKS and profile claims, yet can still use **introspection** when dynamic state (revocation/grant status) is needed.

| Aspect | Opaque Token + Introspection | Offline JWT Access Token | JWT + Introspection |
|---|---|---|---|
| RS reads token content directly? | No | Yes, but must **verify signature/claims** | Possible, but does not replace checking response |
| Check token active/revoked at AS | Via introspection | Not automatically if offline-only | Via introspection per policy |
| Depends on AS availability per call | Yes, aside from controlled cache | No for local signature validation | Yes, aside from controlled cache |
| Audience and scope | Based on AS response + local policy | Based on verified JWT + local policy | Needs consistent authority and clear precedence rules |
| Revocation propagation | Depends on AS and introspection cache | Can lag up to `exp` without denylist/version check | Depends on AS, cache, and combined mechanisms |

### What If JWT and Introspection Response Disagree?

Example:

~~~text
Verified JWT:
  aud = invoice-api
  scope = invoice:read
  exp = 1800000900

Introspection response from AS:
  active = true
  aud = ["payments-api"]
  scope = "payment:read"
~~~

This is a **trust contract conflict**. Never pick the broader permission set, nor merge `aud` from the JWT with `scope` from the response to "assemble" greater privileges. Design must define the **source of authority**, token profile, and consistency rules; whenever consistency cannot be verified, **fail closed and alert**.

### Never Send ID Tokens/Refresh Tokens to a Resource Server

An OIDC **ID token** is for the RP to verify end-user authentication and normally has `aud` targeting the client. A **refresh token** is for the token endpoint to request new access tokens. The RS must never accept ID/refresh tokens in place of access tokens simply because the AS can introspect them.

`token_type_hint` does not determine token usage; the server must check the actual **token class** per AS/RS agreement. If an introspection response lacks reliable token-class info on an RS handling multiple token types, update the AS/RS contract or reject ambiguous cases.

## 11. Introspection Caching: Calculating TTL, Revocation Limits, and Races

Calling AS introspection on **every API request** provides fresher status at the expense of network latency/AS capacity. Many RSs cache results per token and policy. This optimization carries a **security trade-off**: revoked tokens may still be accepted during the cache window.

### Timeline Model

~~~text
T0  RS introspects T1 -> active=true, exp=T0+15 min.
T1  RS caches result for up to 15 seconds per policy.
T2  AS revokes T1 at second 3.
T3  RS may continue using stale active=true until TTL expires
    if no other invalidation/revoke event arrives.
T4  RS re-introspects -> active=false and rejects.
~~~

If the system requires **near-instant** revocation, long cache TTLs will fail. You need short TTLs or invalidation/per-request introspection, balancing SLOs and capacity.

### Safe TTL Formula

Assuming an active response with `exp`, trusted `now`, and configured `maxIntrospectionCacheAge`:

\[
TTL_{\mathrm{effective}} =
 \max\Bigl(0,\;\min(
    TTL_{\mathrm{configured}},
    \mathrm{exp}-\mathrm{now}-\Delta
 )\Bigr)
\]

where `Δ` is a safety margin for clock skew, response/network latency, and request duration. **RFC 7662 requires not caching responses past `exp` when the `exp` claim is present.** Policy TTL may be even shorter for revocation-speed requirements.

Example:

~~~text
Introspection: active=true, exp in 9 minutes.
RS configured max cache age: 20 seconds.
Safety margin: 5 seconds.

Usable cache TTL = min(20 s, ~9 minutes - 5 s)
                 = 20 seconds.

If exp has only 4 seconds left:
  TTL = max(0, min(20, 4-5)) = 0 seconds.
  Do not cache/use near-expiry data.
~~~

If an `active=true` response **lacks `exp`**, the RFC permits omitting that claim, yet a system requiring expiry assurance may **reject** or use the decision only at query time per contract. **Never pick an infinite cache TTL** when `exp` is absent.

### Cache Keys Must Be Partitioned by Query Authority

The AS may return **different introspection contents to different protected resources**. Therefore, never maintain a global unpartitioned cache:

~~~text
BAD:
  cache[rawAccessToken] = introspectionResponseForInvoiceApi

Payment API:
  reads that response despite lacking permission for those claims.
~~~

Keys should include context:

~~~text
IntrospectionCacheKey {
  tokenDigest: HMAC-SHA256(token, server-side cache-key secret)
  trustedIssuer: "https://auth.example.test"
  resourceServerIdentity: "invoice-api"
  expectedAudience: "invoice-api"
  policyVersion: "v3"
}
~~~

Never store **raw bearer tokens** as cache keys visible in logs/Redis UI/metrics. Hashing/HMAC only mitigates key exposure; the **cache value remains sensitive**, and if the design stores the token string it must protect it under the same threat model. HMAC keys must be stored securely with a rotation policy.

### Should `active=false` Be Cached?

Negative caching can curb load when attackers spam invalid tokens, but risks **false/stale denials** in eventually consistent systems and creates a state-probing channel. If used, apply a **very short TTL scoped by source and policy**, or skip negative caching. Never interpret an expired `active=false` entry as `active=true`.

### Can You Cache When the Response Has `Cache-Control: no-store`?

**Respect HTTP cache-control and the AS contract.** RFC 7662 allows RSs to use controlled caching, not to override specific response/cache policies enforced by the AS. Never place raw introspection responses in CDNs/shared public caches; application-level caching must be approved in the trust contract with explicit TTLs, access control, and invalidation.

### Late 401s and Cache Versioning

If the RS stores active token results per policy version, **invalidate the exact entry/version** when policy changes or revocation events arrive. Never let a slow introspection response from a concurrent request **overwrite** a newer revoked state in cache. Use versions/CAS or processing watermarks rather than "last response wins."

## 12. Introspection Errors: 401, 403, 429, 5xx, and Fail Closed

An RS must not handle only `HTTP 200 + JSON` and lump all other failures into "token inactive." Distinguish:

| AS/HTTP Signal | Meaning | RS Behavior |
|---|---|---|
| **`200 {"active":true,...}`** | Token active per AS | Check audience, issuer, scope, purpose, expiry, sender binding, business policy |
| **`200 {"active":false}`** | AS does not accept/disclose token as active to caller | Deny access; typically return `401 invalid_token` per Bearer API policy |
| **`401` introspection** | RS credentials/authorization to introspect invalid | **Deny request**, alert config/credentials; not a conclusion that user's token was revoked |
| **`403` introspection** | RS not permitted to query endpoint/out-of-scope token | Fail closed, fix AS/RS permissions |
| **`429`** | AS enforcing quota/rate limit | Backoff, circuit breaker, avoid flooding; fail closed without permitted cache |
| **`500/502/503/504`** | AS/gateway/network failure | Do not turn error into `active=true`; fall back only to policy-valid cache |
| **Timeout/TLS error** | Result cannot be verified | Fail closed, never disable TLS validation |
| **200 schema-invalid JSON** | Missing `active`, `"active":"true"`, wrong claim types | Fail closed, alert AS contract/schema issue |

### What Status Should the RS Return to the API Client?

There is no single mandatory HTTP mapping for **every internal introspection error**. A common policy:

- **Inactive/missing/invalid token** → `401 Unauthorized` with appropriate Bearer challenge.
- **Active token lacking scope/permission** → `403 Forbidden` or appropriate business error; `insufficient_scope` when profile matches.
- **AS introspection unavailable** without valid cache → deny access; architecturally `503 Service Unavailable` may distinguish an outage from invalid credentials without **exposing internal credentials**.

**Never forward the raw `401` from the introspection endpoint or bodies containing internal credentials/metadata to Invoice API callers.** The RS should return minimal errors without distinguishing nonexistent/expired/revoked tokens if doing so creates an oracle.

### Circuit Breakers Are Only Overload Protection

If the AS repeatedly times out, the RS can open a circuit breaker, apply backoff/jitter, and measure the outage. However, **a circuit breaker is not a policy to "bypass authentication/authorization until the AS recovers."** Verified **active cache entries still within approved TTL** may continue serving if business tolerates revocation lag; never use expired results or extend `exp`.

## 13. Sender-Constrained Tokens: `cnf` and Request Proof

Introspection can be used with **sender-constrained access tokens**. In that case, the introspection response per profile may contain **confirmation information** (e.g., `cnf`) telling the RS which key/certificate the token is bound to.

### mTLS Certificate-Bound Access Token (RFC 8705)

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "exp": 1800000900,
  "cnf": {
    "x5t#S256": "<base64url-sha256-thumbprint-of-certificate>"
  }
}
~~~

`x5t#S256` (per profile) represents the fingerprint of the certificate binding the access token. The RS **must verify the actual certificate** on the mTLS connection (and trust boundary if behind a reverse proxy) and match the thumbprint strictly. A caller copying the token string without the matching private key/certificate **cannot use the token** simply because `active=true`.

### DPoP-Bound Access Token (RFC 9449)

~~~json
{
  "active": true,
  "client_id": "mobile-client",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "exp": 1800000900,
  "cnf": {
    "jkt": "<base64url-thumbprint-of-DPoP-public-key>"
  }
}
~~~

Under the DPoP profile, the RS must verify the proof JWT **on the current request**: signature with the public key matching `jkt`, HTTP method (`htm`), target URI (`htu`), `iat`, `jti`, access-token hash (`ath`), and nonce/replay policies where applicable.

**Never cache an `active=true` introspection result and skip verifying the DPoP proof/mTLS certificate on each request.** Caching saves introspection calls; **sender proof is a separate per-request requirement** that must be re-verified.

### `token_type` Does Not Replace `cnf`

A `token_type` string describes only the token presentation type per profile. It does not carry full proof-of-possession. For bound tokens, the RS requires **both the binding claim/profile and valid proof**, never inferring security from the name `Bearer` or `DPoP` alone.

## 14. Java 17: Parsing Introspection Responses and Making Safe Decisions

The example below illustrates the **parsing and authorization-context evaluation step** after the RS receives **JSON from a trusted introspection client**. It uses Jackson `JsonNode` to verify **exact data types**, avoiding reading text with implicit coercion.

### 14.1. Stricter-than-RFC-7662 Contract for Invoice API

In this example, the Invoice API requires:

~~~text
Trusted issuer:        https://auth.example.test
Expected audience:     invoice-api
Required scope:        invoice:read
Accepted token type:   Bearer
Required exp:          yes (API-specific policy)
Required iss/aud/scope:yes (API-specific policy)
Optional subject:      present for delegated-user routes;
                       absent may be allowed for authorized M2M routes
~~~

**To be clear:** RFC 7662 **does not require `iss`, `aud`, `exp`, or `scope` to appear**. The Java example deliberately **fails closed when they are missing**, because the Invoice API agreed on a strict response contract with the AS. Another system may use a different policy if it has an equivalent trusted information source.

### 14.2. Parsing JSON into a Typed Structure

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

record IntrospectionClaims(
    boolean active,
    String issuer,
    String clientId,
    String subject,
    String tokenType,
    Set<String> audiences,
    Set<String> scopes,
    Instant expiresAt,
    Instant notBefore
) {}

final class IntrospectionClaimsParser {

    static IntrospectionClaims parse(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Invalid introspection JSON");
        }

        JsonNode activeNode = root.get("active");
        if (activeNode == null || !activeNode.isBoolean()) {
            throw new IllegalArgumentException(
                "active must be a JSON boolean");
        }

        if (!activeNode.booleanValue()) {
            // Do not read further claims on an inactive response.
            return new IntrospectionClaims(
                false, null, null, null, null,
                Set.of(), Set.of(), null, null);
        }

        // The following fields are required by Invoice API's contract,
        // even though RFC 7662 only requires active.
        String issuer = requireText(root, "iss");
        String clientId = requireText(root, "client_id");
        String tokenType = requireText(root, "token_type");
        Set<String> audiences = requireAudiences(root.get("aud"));
        Set<String> scopes = requireScopes(root.get("scope"));

        JsonNode subjectNode = root.get("sub");
        String subject = null;
        if (subjectNode != null && !subjectNode.isNull()) {
            if (!subjectNode.isTextual()) {
                throw new IllegalArgumentException("Invalid subject type");
            }
            subject = subjectNode.textValue();
        }

        Instant expiry = requireEpochSeconds(root, "exp");
        Instant notBefore = optionalEpochSeconds(root, "nbf");

        return new IntrospectionClaims(
            true, issuer, clientId, subject, tokenType,
            audiences, scopes, expiry, notBefore);
    }

    private static String requireText(JsonNode root, String field) {
        JsonNode node = root.get(field);
        if (node == null || !node.isTextual() ||
            node.textValue().isBlank()) {
            throw new IllegalArgumentException(
                "Missing or invalid claim: " + field);
        }
        return node.textValue();
    }

    private static Set<String> requireAudiences(JsonNode aud) {
        if (aud == null || aud.isNull()) {
            throw new IllegalArgumentException("Missing aud");
        }
        Set<String> audiences = new HashSet<>();
        if (aud.isTextual()) {
            if (aud.textValue().isBlank()) {
                throw new IllegalArgumentException("Invalid aud");
            }
            audiences.add(aud.textValue());
        } else if (aud.isArray()) {
            for (JsonNode value : aud) {
                if (!value.isTextual() || value.textValue().isBlank()) {
                    throw new IllegalArgumentException("Invalid aud item");
                }
                audiences.add(value.textValue());
            }
        } else {
            throw new IllegalArgumentException("Invalid aud type");
        }
        if (audiences.isEmpty()) {
            throw new IllegalArgumentException("Empty aud");
        }
        return Collections.unmodifiableSet(audiences);
    }

    private static Set<String> requireScopes(JsonNode scope) {
        if (scope == null || !scope.isTextual()) {
            throw new IllegalArgumentException("Missing or invalid scope");
        }
        String s = scope.textValue();
        if (s.isBlank()) {
            return Set.of();
        }
        Set<String> values = new HashSet<>();
        for (String value : s.trim().split(" +")) {
            if (value.isBlank()) {
                throw new IllegalArgumentException("Invalid scope");
            }
            values.add(value);
        }
        return Collections.unmodifiableSet(values);
    }

    private static Instant requireEpochSeconds(
            JsonNode root, String field) {
        Instant time = optionalEpochSeconds(root, field);
        if (time == null) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return time;
    }

    private static Instant optionalEpochSeconds(
            JsonNode root, String field) {
        JsonNode value = root.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        if (!value.isIntegralNumber() || !value.canConvertToLong()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        try {
            return Instant.ofEpochSecond(value.longValue());
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException("Out-of-range " + field, ex);
        }
    }

    private IntrospectionClaimsParser() {}
}
~~~

**Note on `NumericDate`:** RFC 7662 references `NumericDate` as a JSON number for `exp`/`iat`/`nbf`, and `NumericDate` in general can include non-integer values. The parser **intentionally accepts only integer seconds** per the Invoice API example contract; that is an application constraint, **not a rule that every valid introspection response must use integers**.

### 14.3. Evaluating Claims After Parsing

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Set;

record IntrospectionPolicy(
    String trustedIssuer,
    String expectedAudience,
    String expectedClientId,
    Set<String> acceptedTokenTypes,
    String requiredScope
) {}

final class IntrospectionAuthorizer {

    static boolean permitsRead(
            IntrospectionClaims claims,
            IntrospectionPolicy policy,
            Clock clock) {

        if (claims == null || !claims.active()) return false;
        if (!policy.trustedIssuer().equals(claims.issuer())) return false;
        if (!claims.audiences().contains(
                policy.expectedAudience())) return false;
        if (!policy.expectedClientId().equals(claims.clientId())) {
            return false;
        }
        if (!policy.acceptedTokenTypes().contains(
                claims.tokenType())) return false;
        if (!claims.scopes().contains(
                policy.requiredScope())) return false;

        Instant now = clock.instant();
        if (claims.expiresAt() == null ||
            !now.isBefore(claims.expiresAt())) {
            return false;
        }
        if (claims.notBefore() != null &&
            now.isBefore(claims.notBefore())) {
            return false;
        }

        // Still must check subject/tenant/object ownership
        // per API permissions. Do not treat this as complete authz.
        return true;
    }
    private IntrospectionAuthorizer() {}
}
~~~

`expectedClientId` is an illustrative requirement when the Invoice API **only** accepts tokens from one specific client. In systems serving multiple clients, the policy will be a set of allowed client registrations with separate scope/tenant rules rather than forcing every token to share one client ID.

**Do not copy the Java example directly into production as-is.** It lacks HTTP/TLS/client authentication, caching, DPoP/mTLS proof, clock-skew policy, rate limiting, and object-level authorization; those should be implemented via a maintained framework. To illustrate the validation chain, the code examines only claims already parsed from a **trusted response**, without implementing the introspection protocol itself.

### 14.4. Separating Token Introspection from Object Permissions

~~~text
Valid introspection claims:
  active=true
  iss=https://auth.example.test
  aud=invoice-api
  client_id=invoice-web
  sub=user:an
  scope=invoice:read

Request:
  GET /invoices/INV-42

Authorization at Invoice API:
  load invoice INV-42 using tenant-scoped query
  check invoice.tenant == authenticated.tenant
  check invoice.owner == authenticated.subject
  apply organization-specific rules
  only then return invoice
~~~

If `sub` is missing and the endpoint requires a **delegated user token**, reject or rely on another trusted subject source **per contract**. Never equate `client_id=invoice-web` with user An.

## 15. Spring Security Resource Server: Opaque Token Introspection

In Spring Security 6.x with Spring Boot 3.x, one way to configure **opaque token introspection** is:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: "https://auth.example.test/oauth2/introspect"
          client-id: "invoice-api-introspection"
          client-secret: "<inject-from-secret-manager-at-runtime>"
~~~

This is an **illustrative configuration**, not a complete production setup:

- `client-id`/`client-secret` here are used by the **RS to authenticate to the introspection endpoint**; they **do not necessarily match `client_id` returned in the response** (e.g., `invoice-web`).
- Never commit plaintext secrets into Git/container images; use a secret manager or a secure client authentication method supported by the AS.
- Configure TLS hostname verification, timeouts, connection pools, controlled retries/backoff, and caching/invalidation policies per revocation SLA requirements.
- Spring can map introspection scopes into authorities (commonly `SCOPE_...`); **never treat that as complete authorization** for tenants/objects.
- Consult the extension/`OpaqueTokenIntrospector` mechanisms of your Spring Security version to add checks for issuer, audience, token purpose, sender binding, and custom claims. **Framework defaults do not replace an API-specific validation policy.**
- If the application uses JWT Resource Server validation instead of introspection, it carries different trust/cache/revocation trade-offs. Do not enable both modes without clear rules on which tokens go through which mode.

### Three Layers in a Secure Service

~~~text
HTTP Security Filter Chain:
  1. Extract bearer token, call trusted introspector.
  2. Check active/schema/issuer/audience/expiry/token purpose.
  3. Build Authentication/Principal with normalized authorities.

Controller/Application Service:
  4. Check scope/role appropriate for the action.

Domain/Repository:
  5. Check tenant/owner/resource-level policy at the data source.
~~~

**Never pass raw introspection JSON into every controller and let each decide `active` independently.** Have a centralized, testable middleware/adapter with a clear contract, preventing endpoint A from checking `aud` while endpoint B forgets.

## 16. Protecting Introspection Access and Returned Data

Introspection can return data more sensitive than a business API needs: `sub`, `username`, client identifier, scopes, token lifetime, audience, session context. Therefore, **never expose the introspection endpoint as a public service letting anyone ask "does this token exist?"**.

### AS-Side Endpoint Protection

1. **Authenticate/authorize the RS or permitted caller:** The contract must specify who may introspect which tokens and what information they may receive.
2. **TLS and secure credentials:** Connect to the AS over HTTPS with hostname/certificate verification, using secret managers, `private_key_jwt`, or mTLS per configuration.
3. **Restrict content:** Do not return unnecessary claims to out-of-scope RSs; when a token is inactive, return minimally `{"active":false}`.
4. **Rate limiting and anti-abuse:** Prevent introspection from becoming an oracle for token brute-forcing, user enumeration, or AS DoS.
5. **Per-resource authorization:** An RS must not implicitly inspect token details belonging exclusively to another RS or another tenant.
6. **Monitoring/audit:** Log token inspection events as safe metadata, without raw tokens.

RFC 7662 lets the AS decide what information to disclose based on the **caller's authorization**. Consequently, two RSs may receive different outcomes/claims for the exact same token string. **Never share introspection cache responses across RSs without verifying equivalent access rights and contracts.**

### RS-Side Protection

| Risk | Mitigation |
|---|---|
| Token placed in introspection URL | Use POST form only; keep token out of query strings |
| Basic credentials logged | Redact `Authorization`, never include in error responses |
| Raw introspection JSON with PII in traces | Redact `sub`/`username`/token metadata per policy; minimal auditing |
| Token from another issuer causing SSRF | Endpoint/issuer configured from trusted config, never derived from token/caller |
| AS returns unrecognized extension claims | Parse strict profile, ignore/deny per policy instead of granting access |
| Cross-tenant lookup | Bind token context and enforce tenant/object checks in DB/API |
| Introspection cache read out of scope | ACLs, TLS, encryption/storage policy, and key partitioning |
| Stale response after revocation | Short TTLs, event invalidation, measured revocation SLAs |

### What Should Never Be Logged?

~~~text
NEVER:
  token=eyJ... or real opaque-access-token
  Authorization: Bearer <raw-access-token>
  Authorization: Basic <raw-introspection-client-credential>
  refresh_token=<raw-secret>
  "username":"an@example.test" in public logs without justification
  raw full introspection JSON containing sensitive claims

BETTER:
  event=introspection_decision
  target_resource=invoice-api
  trusted_issuer=auth-prod
  result=inactive
  reason_class=token_not_accepted
  cache_hit=false
  latency_ms=42
  correlation_id=<random-trace-id>
~~~

`jti` or an HMAC digest may be used in **access-controlled audit stores** when genuinely needed for investigation, but avoid high-cardinality metric labels or exposing token identities/structures.

### Privacy: `username` Should Not Be a Domain Key

`username` may be an email/username that changes, gets reused, or renders differently across applications. To identify a subject, use **issuer + subject per contract**, plus tenant/context if required by design. Never treat `username` in introspection as proof that a user completed MFA, holds an admin role, or still owns the account today.

## 17. Test Matrix for Response Claims from Introspection

Assumptions:

~~~text
Trusted AS issuer:  https://auth.example.test
Introspection URL: https://auth.example.test/oauth2/introspect
RS identity:       invoice-api-introspection
Expected aud:      invoice-api
Required scope:    invoice:read
Expected token:    access token for Invoice API
Acceptable type:   Bearer per local contract
User route:        must have verified subject and matching tenant
~~~

| Test Case | Response / Input | Expected Behavior at Resource Server |
|---|---|---|
| **Valid active** | `active=true` and all policy-required claims valid | Passes token validation, proceeds to data permissions |
| **Minimal inactive** | `{"active":false}` | Rejects token; does not require AS to give reasons |
| **Inactive with extra claims** | `active=false, sub=user:an` | Still rejects; does not use extra claims to build user context |
| **Missing `active`** | JSON has `scope` but no `active` | Rejects schema-invalid response |
| **`active` as string** | `"active":"true"` | Rejects; does not coerce string to boolean |
| **`active` as number** | `"active":1` | Rejects; does not treat `1` as true |
| **`active` is null** | `"active":null` | Rejects |
| **Non-JSON response** | HTML proxy/login page | Fails closed, alerts endpoint/integration issue |
| **Truncated JSON** | Parser error | Fails closed, does not reuse old result past TTL |
| **Active with wrong `aud`** | `aud=payments-api` | Rejected at Invoice API |
| **`aud` as string** | `aud="invoice-api"` | Parses string properly, exact match |
| **`aud` as array** | `aud=["invoice-api","reporting-api"]` | Parses string array properly, does not skip invalid items |
| **Missing `aud`** | Active response omits `aud` | Rejected under API contract requiring audience |
| **Wrong `aud` type** | `aud=123` | Rejects |
| **`aud` substring trap** | `aud=invoice-api-attacker` | Does not match `invoice-api` |
| **Wrong `iss`** | `iss=https://other.example.test` | Rejects |
| **Missing `iss`** | AS omits `iss` | Rejects per local contract without claiming RFC requires it |
| **Matching scope** | `scope="invoice:read invoice:export"` | Matches `invoice:read` as independent token |
| **Insufficient scope** | `scope="invoice:export"` | `403`/`insufficient_scope` per API policy |
| **Scope substring trap** | `scope="invoice:read-all"` | Does not grant `invoice:read` |
| **Wrong scope case** | `scope="Invoice:Read"` | Does not match when policy requires `invoice:read` |
| **Wrong scope type** | `scope=["invoice:read"]` | Rejects per standard RFC 7662 schema |
| **Missing scope** | `active` true, no `scope` | Denies action requiring scope, even though claim is optional in RFC |
| **`exp` in seconds** | `NumericDate` `exp=1800000900` | Compares properly against epoch seconds |
| **`exp` in milliseconds** | Caller/AS sends non-profile 13-digit value | Rejects per expiry/schema policy, never silently extends token life |
| **`exp` in the past** | `active` true yet `exp` passed | Rejects per RS policy; alerts AS inconsistency |
| **`nbf` in the future** | `active` true yet `nbf` after now | Rejects or applies tightly bounded skew per contract |
| **Unusually future `iat`** | `iat` exceeds allowed skew | Alerts/rejects per time policy |
| **`username` changed** | New `username`, unchanged `sub` | Data permissions do not change due to display name |
| **`client_id` is workload** | `client_id=billing-worker`, no username | Does not invent fake user; uses M2M policy |
| **Missing `sub` on user route** | Access token lacks subject | Rejects user-specific authorization or applies trusted mapping |
| **Cross-client** | Token issued to disallowed client | Rejects if client allowlist is an API requirement |
| **Different token type** | RS receives refresh token or ID token | Rejects per token-purpose contract |
| **Wrong hint** | `token_type_hint=refresh_token` yet token is access token | AS does not treat hint as proof; RS uses accurate metadata |
| **Unfamiliar `jti` in response** | Has `jti` but no sender proof | Does not assume anti-replay; applies audit/denylist policy |
| **Opaque token** | No JWT segments, introspection `active=true` | RS uses AS claims without decoding JWT |
| **JWT revoked at AS** | Valid JWT signature, introspection `active=false` | Rejects when policy requires introspection/revocation |
| **JWT/response conflict** | Different `aud`/`scope` | Fails closed, does not merge claims to elevate privileges |
| **Valid DPoP `cnf.jkt`** | Proof signed by matching key, method, URI, `ath` | Passes binding check and proceeds to authz |
| **Missing DPoP proof** | `active=true`, DPoP-bound token | Rejects |
| **Wrong mTLS binding** | `cnf.x5t#S256` differs from caller certificate | Rejects |
| **Unexpired `active=true` cache** | Valid cached response in matching RS context | May be used per revocation SLA and policy |
| **Cache past `exp`** | Local TTL longer than token `exp` | Does not use response, denies access |
| **Revoked during cache window** | AS revokes token, RS not yet invalidated | Review revocation propagation SLA, lower TTL if unmet |
| **Shared cache between two RSs** | Invoice API response reused for Payment API | Rejects; partition cache properly by RS/issuer/aud |
| **Wrong RS introspection credentials** | AS returns HTTP 401 | Fails closed, alerts integration error; does not treat token as active |
| **AS 503/timeout** | No valid cache entry | Fails closed; may return 503, denies access |
| **AS rate limited** | HTTP 429 | Backoff/circuit breaker, never bypass token checks |
| **Wrong TLS certificate** | Introspection URL serves untrusted cert | Blocks request, never disables verification |
| **Token appears in logs** | Gateway/trace contains `token=...` | Test must fail; enable redaction and check retention |
| **Cross-tenant object** | Valid scope/active yet invoice belongs to another tenant | `403`/`404` per policy, returns no data |
| **Unagreed role claim** | `"roles":["admin"]` from AS outside trust contract | Never used to elevate privileges; requires policy/issuer authority |

### Testing Timing and Races

**Do not test parsers solely with static JSON.** Use a fake clock/AS stub to verify:

~~~text
T0:    AS returns active=true, exp=T0+60s.
T0+10: RS caches per 15s policy.
T0+12: AS revokes token.
T0+20: RS may still hold cache; measure revoke lag against SLA.
T0+26: Cache expired; RS introspects -> active=false.
T0+61: All code paths reject once exp has passed.

Concurrency test:
  request A introspection -> active=true, slow response
  revoke event invalidates token at RS
  request B introspection -> active=false, fast response
  request A's stale response arrives late

Assert:
  stale true from A must never overwrite newer revoked/false state.
~~~

To achieve near-instant revocation, merely changing the TTL to 15 seconds **is not enough**; invalidation, policy, and AS/RS guarantees are needed. Tests must measure real behavior under network delay, multi-instance setups, clock skew, and failover.

## 18. Scenario Exercise: One Token, Three APIs, and Two Identity Sources

System setup:

~~~text
Issuer AS: https://auth.example.test

Invoice API:
  audience = invoice-api
  required scope = invoice:read

Payment API:
  audience = payments-api
  required scope = payment:approve

Billing Worker:
  client_id = billing-worker
  uses client_credentials

Invoice Web:
  client_id = invoice-web
  acts for user An via authorization_code
~~~

Invoice Web calls the Invoice API with opaque access token T1; introspection returns:

~~~json
{
  "active": true,
  "client_id": "invoice-web",
  "sub": "user:an",
  "username": "an@example.test",
  "scope": "invoice:read",
  "aud": ["invoice-api"],
  "iss": "https://auth.example.test",
  "exp": 1800000900
}
~~~

**Question 1. Just because `active=true`, can the Invoice API return every invoice?**

**No.** The API must check issuer/audience/scope/expiry and permissions on the **requested invoice**. If `INV-99` belongs to another tenant, it must reject even while the token is active.

**Question 2. Can T1 be sent to the Payment API to approve a transaction?**

**No.** T1 has `aud=["invoice-api"]` and `scope="invoice:read"`; it is neither intended for the Payment API nor authorized for approval.

**Question 3. Is `username=an@example.test` an immutable user key?**

**No.** Usernames/emails can change or be reused; use issuer + stable subject per contract and check the application's tenant/identity mapping.

**Question 4. If Billing Worker gets an M2M token without `sub`, is the AS broken?**

**Not necessarily.** RFC 7662 makes `sub` optional. A `client_credentials` token may describe a service identity different from a user; the RS must apply an **M2M authorization policy**, never inferring user rights from `client_id`.

**Question 5. T1 is revoked at the AS, yet the RS caches active results for 30 seconds. Could access still succeed?**

**Possibly**, during the cache window if the RS has not yet received revocation notification. This is **revoke propagation lag** that must be measured against SLAs; instant revocation requires stronger checking/invalidation mechanisms.

**Question 6. The introspection endpoint returns HTTP 401 because the RS's client secret expired. Can it fall back to `active=true`?**

**No.** Invalid RS credentials make introspection **untrusted/unavailable**. Policy-valid cached entries may be used if the contract allows; otherwise fail closed, never allow through.

**Question 7. The AS returns `{"active":"true"}` (a string). May the RS coerce it to proceed?**

**No.** `active` must be a JSON boolean; a schema-invalid response is an integration error to block, never "fixed" silently to let requests through.

**Question 8. Introspection reports `token_type="Bearer"`. Is that enough proof it is an access token?**

**No.** `Bearer` describes how the token is presented, not its purpose. The RS needs an AS contract and type/grant validation, never accepting a refresh token as an access token.

**Question 9. T1 has a `jti`. If someone else copies the token, does `jti` automatically prevent replay?**

**No.** Bearer tokens can be replayed during their lifetime. Mitigating theft/replay requires TTLs, revocation, sender constraints, risk checks, and optionally `jti`-based denylists if designed.

**Question 10. The RS receives a DPoP-bound token with a valid `cnf.jkt`, yet the HTTP request has no DPoP proof. Is it permitted?**

**No.** Introspection returning binding metadata does not prove the caller owns the private key. The RS must verify the proof corresponding to the request.

## 19. Pre-Production Checklist for Introspection Responses

1. **Trusted endpoint:** Does the RS call the right fixed AS/introspection URI over verified HTTPS with dedicated credentials/authorization?
2. **No mixing tokens and introspection auth:** Is the caller's Bearer token solely the subject under check, separated from the RS credentials querying the AS?
3. **Strict `active` type:** Only JSON boolean accepted; missing/wrong types fail closed?
4. **Minimal inactive:** `active=false` leads to rejection without inferring detailed causes from present/absent claims?
5. **Contracted optional claims:** `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` handled with explicit types/policies without claiming RFC mandates fields beyond `active`?
6. **Proper scope parsing:** `scope` is a space-delimited string checked by exact match, never substring?
7. **Audience check:** String/array `aud` matched against configured RS identifier, never inferred from hostname or `client_id`?
8. **Issuer check:** `iss` matches expected issuer when required by profile; multi-AS setups use trusted mapping without issuer injection?
9. **Token purpose:** RS accepts only valid access tokens, never ID/refresh tokens solely because `active=true` or `Bearer` appears?
10. **Distinguished identities:** `client_id` is the OAuth client, `sub` follows issuer/profile, `username` is display-only; M2M never creates fake users?
11. **Standard lifetimes:** `exp`/`iat`/`nbf` in Unix seconds/`NumericDate`, bounded clock skew, expired tokens rejected?
12. **Do not authorize by `jti`:** Token ID serves auditing/denylists per policy, not replacing replay protection?
13. **Sender binding:** When `cnf.jkt` or `cnf.x5t#S256` is present, does the RS verify proof/certificate on every request?
14. **Consistent JWT/opaque handling:** Never merge conflicting claim sources to elevate privileges; understand each mode's revocation lag?
15. **Context-scoped caching:** Keys include token digest plus RS/issuer/policy context; TTL never exceeds `exp`; `Cache-Control`/AS contracts respected?
16. **SLA-backed revocation:** Revoked tokens are rejected by RS within acceptable time, with invalidation/denylists if required?
17. **AS errors fail closed:** `401` introspection auth, `429`, `5xx`, timeouts, TLS errors, or malformed JSON never grant access?
18. **Object permissions always checked:** Scope, tenant, owner, object, role, and data verified at the API/domain layer?
19. **Safe monitoring and logs:** Cache hit/miss, introspection latency/errors, `active=false`, revoke lag tracked without raw tokens, Basic secrets, or excess PII?
20. **Thorough negative tests:** Wrong audience/issuer/token type, bad JSON types, missing contracted fields, cross-tenant access, stale caches, concurrency, and sender proof?

**Remember:** **An RFC 7662 introspection response requires a boolean `active` claim, whereas `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, and `jti` are optional claims.** `active=false` means the RS must not accept the token; `active=true` is merely **a status check at the AS**. The Resource Server must still verify **the right issuer, audience, token type, time constraints, scope, sender binding, and data permissions**, grounded in its contract with the AS. Caching aids performance at the cost of revocation lag; caches must never exceed expiry or lead to fail-open behavior.

### Standards and References

- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, standard response claims, endpoint protection, metadata visibility, caching, and security considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, client authorization, token types, and OAuth grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** passing Bearer access tokens in API requests and `invalid_token`/`insufficient_scope` errors.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `sub`, `exp`, `iat`, `nbf`, `jti`, and `NumericDate` semantics.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and Resource Server validation requirements.
- **RFC 7009 — OAuth 2.0 Token Revocation:** distinguishing token/grant revocation at the AS from cache eviction at the RS.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** minting access tokens targeted at specific resources/audiences.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender binding via certificates and `cnf.x5t#S256`.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** per-request proofs and `cnf.jkt` binding.
- **RFC 9396 — OAuth 2.0 Rich Authorization Requests:** `authorization_details` in contracted profiles.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft, replay, authorization, and securing OAuth deployments.
- **OpenID Connect Core 1.0:** distinguishing ID tokens, access tokens, authentication claims, and relying parties.
- **Spring Security Reference — OAuth2 Resource Server / Opaque Token:** integrating introspection, mapping authorities, and RS policy extensions.
- **OWASP OAuth 2.0 Cheat Sheet and Authorization Cheat Sheet:** scope, audience, object-level authorization, token handling, least privilege, and logging.
