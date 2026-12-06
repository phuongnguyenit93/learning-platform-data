# Invalid Token

## 1. A deceptively simple error: `invalid_token`

An OAuth Client calls the Resource Server (RS):

```http
GET /api/documents/42 HTTP/1.1
Host: documents-api.example.com
Authorization: Bearer opq_SYNTHETIC_EXPIRED_TOKEN
```

The RS sends the opaque access token to the Authorization Server (AS) via introspection. The AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

The RS may return to the Client:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
```

**AS HTTP 200** only indicates that the HTTP introspection was processed successfully; it **does not assert the token is active**. `active=false` is a negative token-state result. **RS HTTP 401** is a response on a different hop: the Client did not provide credentials accepted by the RS.

If the AS timed out instead of returning `active=false`, the RS could not yet know whether the token is active or inactive. If the token is active yet lacks the `documents:write` scope, the Client may receive **403 insufficient_scope**, not 401 invalid_token. If the Authorization header is malformed, the request may receive **400 invalid_request**.

Conflating these cases can cause the Client to refresh infinitely, mis-cache active tokens as revoked, trigger false alarms, and expose internal security state.

This lesson belongs to the **Error semantics** chapter, topic **Invalid Token**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Module objectives: understand OAuth 2.0 opaque access tokens, contrast them with JWTs, RS verification via introspection; manage scope, audience, expiry, revocation, caching, and resilience.

> **Invariant:** "Unable to verify token" differs from "AS confirmed inactive." Do not create an authenticated principal from an AS timeout/protocol error; do not resurrect a token for which the AS returned `active=false`; do not relax scope/audience to dodge errors.

## 2. Learning objectives

After this lesson, the learner can:

1. Distinguish missing credentials, malformed Bearer requests, invalid tokens, and insufficient scope.
2. Explain `active=false` on AS HTTP 200 and `invalid_token`/401 on the RS.
3. Produce/parse `WWW-Authenticate: Bearer` per RFC 6750.
4. Choose 400/401/403 and handle AS dependency errors without misattributing causes.
5. Distinguish expired, revoked, unknown, wrong-audience, wrong-type, and sender-proof failure tokens.
6. Enforce issuer, aud, expiry, scope, tenant, and object policies independently.
7. Implement typed outcomes instead of catch-all exceptions that poison caches.
8. Design negative caching, revoked-token precedence, and fail-closed behavior.
9. Integrate Spring Security opaque introspection, bearer filter, and authentication entry point.
10. Guide Client refresh/retry timing and avoid refresh-token rotation races.
11. Design metrics, tracing, privacy-safe error responses, and operational runbooks.
12. Test the full flow with raw Bearer tokens, mock AS, and security negative cases.

Examples use **Java 17+, Spring Boot 3.x, Spring Security 6.x Servlet**. Behavior/constructors depend on version, so compile/test against exact dependencies. With WebFlux, use reactive equivalents.

## 3. Identifying the two HTTP paths accurately

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant I as Opaque Introspector
    participant AS as Authorization Server

    C->>RS: GET /api/documents Bearer T
    RS->>I: Verify T
    I->>AS: HTTPS POST /introspect token=T + RS caller auth
    AS-->>I: HTTP 200 JSON active=false
    I-->>RS: Verified inactive result
    RS-->>C: HTTP 401 Bearer invalid_token
```

| Hop | Status/response | Semantics |
|---|---|---|
| Client → RS | `401` | Lacks valid authentication credentials for the API. |
| Client → RS | `403` | Authenticated, but not permitted to perform this action/resource. |
| Client → RS | `400` | Bearer request has invalid syntax/transport per protocol. |
| RS → AS | `200 {"active":false}` | AS processed introspection and confirmed the token is not active. |
| RS → AS | `200 {"active":true}` | Token is active per AS; resource policy checks still required. |
| RS → AS | `401` | RS introspection caller credentials may be wrong; does not prove user token expired. |
| RS → AS | `403` | RS caller may lack introspection permission. |
| RS → AS | `429` | AS throttled; no token-state result yet. |
| RS → AS | `5xx`/timeout | Dependency error, not `active=false`. |

An RS may use **503** when a dependency cannot verify the token per a custom availability policy. However, Spring Security/framework exception mapping may differ; **do not assert built-in defaults return 503 automatically**.

## 4. Authentication, authorization, and availability are three decision categories

| Layer | Question | Examples |
|---|---|---|
| Authentication/token validation | Is the credential accepted for this RS? | Missing token, expired, revoked, wrong audience. |
| Authorization | What is the verified credential permitted to do? | Insufficient scope, tenant mismatch, object ACL deny. |
| Availability/resilience | Can the RS obtain verification evidence? | AS 429/5xx/timeout, caller auth misconfiguration, TLS failure. |

**Counter-example:**

```java
// SAI: mọi lỗi bị biến thành confirmed revoked.
try {
    return introspector.introspect(token);
} catch (RuntimeException any) {
    throw new TokenRevokedException("revoked");
}
```

Network errors, JSON errors, AS caller secrets, and inactive tokens have different remediations.

### 4.1. A token can be active yet lack permissions

`active=true` with `scope=documents:read` is insufficient for `POST /api/documents` requiring write. The Client should understand this as an authorization issue, not necessarily a token needing refresh.

### 4.2. A token can be active for another resource

A token with `aud=billing-api` may still be active at the AS, yet Documents RS must reject it. Wrong audience is an invalid credential **for the current resource**, not a reason for the RS to add the Billing audience to its allowlist.

### 4.3. AS outage grants no permissions

If a token has never been verified or the cached snapshot is invalid, the RS must fail closed. Timeouts never open routes to public access and never fabricate principals.

## 5. RFC 6750: standard errors when using Bearer tokens

| Scenario | Bearer error | Common HTTP status | Key point |
|---|---|---|---|
| No credentials sent to protected API | Omit error code if request lacks auth info. | `401` | Send Bearer challenge. |
| Request contains invalid Bearer syntax/transport | `invalid_request` | `400` | Not AS-confirmed inactive. |
| Token expired, revoked, malformed, or otherwise invalid | `invalid_token` | `401` | Do not disclose secret/token state details. |
| Token active yet missing OAuth scope | `insufficient_scope` | `403` | May send required scope if disclosure policy permits. |
| Token active, denied by tenant/object policy | Not necessarily `insufficient_scope` | `403` or safe `404` | Do not pretend only OAuth scope is missing. |
| AS timeout, 429/5xx, or TLS trust failure | No standard Bearer error code specifically for AS outage. | Fail closed; custom availability mapping, e.g. 503. | Do not treat AS unavailable as `active=false`. |

RFC 6750 `3/`3.1 specifies Bearer challenges and the three error codes above. HTTP 503 is an implementation-level choice for dependency failure, not a Bearer error code added by RFC 6750.

### 5.1. `401 Unauthorized` does not mean missing role

The name HTTP 401 is easily misleading; the core semantics mean credentials were not accepted or an authentication challenge is required. HTTP 403 typically expresses an authenticated caller denied permission.

### 5.2. Do not expose internal AS reasons

The AS may intentionally avoid disclosing whether a token is unknown, revoked, or expired. `invalid_token` does not necessarily specify which; do not arbitrarily return "revoked by admin" when the AS did not verify that.

### 5.3. Scope is an upper bound

A `documents:read` token does not automatically become `documents:write` because of a user's editor role. The Client may need authorization/consent to request a new scope; refreshing does not grant additional permissions on its own.

## 6. `WWW-Authenticate: Bearer` and auth-params

A response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
```

Or, if a safe description is helpful:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token", error_description="The access token is invalid"
Cache-Control: no-store
```

Missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope", scope="documents:write"
```

Meaningful fields:

- `realm`: protection space; do not place sensitive tenant names or raw subjects here.
- `error`: error code such as `invalid_token`, `invalid_request`, `insufficient_scope`.
- `error_description`: short, sanitized explanation; do not reflect exception messages.
- `error_uri`: public, trusted error documentation link; must not contain tokens in query parameters.
- `scope`: required scopes, which may be hinted on `insufficient_scope` but must consider disclosure policy.

### 6.1. Do not echo tokens/PII

```http
# PHẢN VÍ DỤ: làm lộ Bearer credential và user state
WWW-Authenticate: Bearer error="invalid_token",
  error_description="Token opq_abcdef user@example.com revoked on node-3"
```

Gateways/logs/APM/browsers may record response headers; do not include tokens, principals, grant IDs, or internal DB reasons in HTTP errors.

### 6.2. Do not concatenate challenges from untrusted strings

Header syntax/quoting/escaping follows HTTP rules. Use framework handlers or safe fixed strings to avoid CRLF injection/response splitting and encoding errors.

## 7. Missing Bearer token: return challenge, do not blame the token

```http
GET /api/documents HTTP/1.1
Host: documents-api.example.com
```

A typical response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api"
```

RFC 6750 instructs omitting `error` when a request lacks authentication information; no token was presented to label `invalid_token`.

### 7.1. Client behavior

A Client without a token executes a valid authorization flow; M2M uses Client Credentials if granted. Do not repeatedly refresh tokens on a contextless `401`.

### 7.2. Public vs. protected routes

A publicly exposed health endpoint can return 200 without a token; however, `SecurityFilterChain` policies must ensure other APIs do not accidentally become public due to faulty matchers.

## 8. Malformed Bearer requests and `invalid_request`

Invalid examples:

```http
Authorization: Bearer
```

```http
Authorization: Bearer invalid token with spaces
```

```http
Authorization: Basic <BASIC_VALUE>
Authorization: Bearer <ACCESS_TOKEN>
```

A Client might send a Bearer token via multiple methods in the same request or construct a header missing the token. When violating the Bearer usage protocol, the RS may return:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="documents-api", error="invalid_request"
Cache-Control: no-store
```

### 8.1. Header grammar must not be oversimplified with arbitrary regexes

RFC 6750 specifies `b64token` and the `Bearer` scheme. Distinguish a transport-layer malformed request from a nonexistent opaque handle evaluated inactive by the AS. Use a Bearer token resolver tested for framework interoperability.

### 8.2. Do not turn malformed requests into AS load

If the header contains no valid credential, reject before calling introspection. Do not call the AS for every meaningless string sent by bots and exhaust the AS connection pool.

### 8.3. Multiple credentials can create ambiguity

If a Client sends Bearer in both the Authorization header and form/query, block ambiguity per policy and RFC. Avoid accepting one token at the gateway while the service verifies another.

### 8.4. Header length and DoS

Limit request-header size, body/query length, timeouts, and request rates. Still, never expose raw tokens in exceptions/bodies/logs. Avoid echoing the full header during debugging.

## 9. `invalid_token`: token not accepted as a Bearer credential

Per RFC 6750, `invalid_token` covers expired, revoked, malformed, or otherwise invalid tokens. Causes that **may** lead to 401 at the RS:

- AS confirms `active=false`.
- Token does not exist, was revoked, passed `exp`, or grant was invalidated.
- Token is not accepted by the RS due to audience/issuer/token-kind mismatch.
- Token fails a mandatory trusted metadata contract at the RS.
- Sender-constrained token has an invalid proof/certificate (error semantics may follow dedicated DPoP/mTLS profiles).
- A Bearer token formatting error classified as an invalid credential at validation rather than a malformed request.
- Other security policies requiring credential rejection.

### 9.1. `invalid_token` does not necessarily reveal the cause

The Client can know the credential was not accepted by the RS; it does not necessarily need to know whether the token was revoked/expired/unknown. Do not turn error descriptions into an oracle for attackers probing token states.

### 9.2. A token invalid for one resource is not necessarily globally invalid

An active token meant for Billing must not be used at Documents. The RS must not alter its audience allowlist to dodge 401; nor has the AS necessarily revoked the token for Billing.

### 9.3. Do not create a user principal for invalid credentials

Without proof of an active token in the right context, the RS must not insert an Anonymous/Guest principal with read permissions into a protected handler just to return 200.

## 10. `insufficient_scope`: valid token lacking operation permissions

AS returns:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000
}
```

Client calls:

```http
POST /api/documents HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_READ_ONLY
Content-Type: application/json

{"title":"Quarterly report"}
```

The RS verified the token, yet `documents:write` is absent. Reference response:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope", scope="documents:write"
```

### 10.1. 403 does not mean the token expired

The Client should not repeatedly refresh and retry with the same scope/grant. Requesting extra permissions must go through an appropriate AS authorization/consent/grant policy.

### 10.2. Scope in the challenge does not have to expose all permissions

The RS may hint the required scope per RFC, but must restrict disclosure if scopes reveal admin capabilities, tenant secrets, or resource existence. Do not return role graphs/tenant grants in errors.

### 10.3. Do not call every 403 `insufficient_scope`

If scope is sufficient yet the user does not belong to the tenant or the object is private, the cause is tenant/object authorization. Use 403 or safe 404 per policy, without pretending broader scope is all that is needed.

### 10.4. HTTP 401 vs. 403 in the lifecycle

A token that is both expired and missing write scope: handle invalid authentication first, rather than revealing the endpoint's required write permission to an invalid credential.

## 11. Error semantics decision tree

```mermaid
flowchart TD
    REQ[Protected API request] --> C{Có Bearer credential?}
    C -->|Không| N[401 Bearer challenge, thường không error]
    C -->|Có| B{Bearer usage syntax hợp lệ?}
    B -->|Không| IR[400 invalid_request]
    B -->|Có| V[Verify token at trusted AS or eligible snapshot]
    V --> O{Verification outcome?}
    O -->|Confirmed inactive / invalid for RS| IT[401 invalid_token]
    O -->|Unavailable / trust or protocol failure| OUT[Fail closed: safe error mapping]
    O -->|Verified active and correct resource| SC{Scope đủ?}
    SC -->|Không| IS[403 insufficient_scope]
    SC -->|Có| POL{Tenant / object / domain policy đủ?}
    POL -->|Không| D[403 or safe 404]
    POL -->|Có| OK[Authorize operation]
```

### 11.1. Check in order to avoid state leakage

When a token is invalid, do not call object policy to disclose whether record 42 exists. Authentication first, authorization second; when hiding object existence, return consistent errors.

### 11.2. Status belongs to the handling layer

The tree is a **semantic decision**; it does not promise Spring maps dependency timeouts to 503 by default. Production requires custom handlers, framework configuration, and integration tests.

### 11.3. Unknown/malformed tokens must not be auto-"repaired"

If a Client sends a token with strange characters or missing an AS-contract prefix, the RS must not add/normalize characters or try it against another AS. Opaque tokens must be treated as verbatim credential strings.

## 12. RFC 7662 `active=false`: negative token-state result, not an HTTP error

RS calls AS introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TOKEN&token_type_hint=access_token
```

An AS processing it successfully may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

`active` is a Boolean. From a trusted AS, the result above is enough to **reject the token as a credential at the RS**. It does not necessarily provide a reason.

### 12.1. Reasons that can be folded into inactive by the AS

| Potential reason | Can it be asserted from `active=false` alone? |
|---|---|
| Opaque handle is absent from the token store. | No. |
| Token expired. | No. |
| Token revoked by user/admin/AS. | No. |
| Grant/client/user state invalidated. | No. |
| Token deemed not yet valid by AS policy. | No. |
| Caller not permitted to know token state. | Possible reason per AS policy; RS must not guess. |

**The only safe conclusion:** the AS did not confirm the token active in this introspection context.

### 12.2. `token_type_hint` is only a hint

`token_type_hint=access_token` may assist AS lookup, yet does not prove the real token is an access token. The RS must verify token kind per contract and never accept refresh tokens/ID tokens on the API.

### 12.3. 200 does not equal active

```java
// PHẢN VÍ DỤ: nhầm HTTP thành token state.
boolean active =
    introspectionHttpResponse.getStatusCode().value() == 200;
```

The right approach is parsing the JSON Boolean `active` and verifying trusted AS metadata. HTTP 200 with `active=false` must deny.

### 12.4. Do not fabricate positive snapshots from errors

Upon receiving a malformed response, timeout, or AS credential failure, never write active=true to the cache "so users aren't disrupted."

## 13. Specific reasons for inactive: expired, revoked, unknown, not yet valid

Operationally meaningful reason groups:

### 13.1. Expired access token

The token expired per AS state or `exp` metadata. The RS must not use a cached snapshot when `now >= exp`. The Client may refresh via the proper flow if permitted.

### 13.2. Revoked token

The token/grant was revoked by the AS. The RS must stop accepting it upon authoritative revocation; confirmed `active=false` beats positive caches. Clients must not "retry the same token until the AS forgets the revocation."

### 13.3. Unknown token

The AS does not recognize the opaque handle. It may be a random string, another issuer's token, or evicted from the store. Do not try Client-suggested AS endpoints one by one; prevent token exfiltration.

### 13.4. Not-yet-valid/restricted token

Some ASs enforce a validity start time or another policy. The RS should rely on verified AS state and the metadata contract; do not assume every token carries `nbf` like a JWT.

### 13.5. User/client/grant disabled

The AS may return inactive if the principal/client/grant is disabled, or the RS's current tenant policy may deny. Separate token status from domain authorization in internal logs/audits; do not expose user or tenant status in HTTP errors.

## 14. Expiration and clock skew: preventing acceptance of expired tokens

```text
Token exp:  2030-01-01T00:00:00Z
Request:    2030-01-01T00:00:00Z
Rule:       now >= exp -> invalid
```

### 14.1. Token expiry and cache TTL are two deadlines

```text
snapshot.verified_at = 23:59:55Z
snapshot.cache_until = 23:59:58Z
token.exp            = 00:00:00Z

At 23:59:57Z: cached verification may be eligible.
At 23:59:58Z: cache expired -> cannot use snapshot.
At 00:00:00Z: token expired -> deny regardless of cache.
```

### 14.2. Cache expiry must not be extended on AS timeout

```java
// PHẢN VÍ DỤ: sliding TTL trong dependency outage.
if (asTimedOut) {
    cache.setExpiration(rawToken, now.plusSeconds(60));
    return cache.get(rawToken);
}
```

This can turn an expired/revoked token into indefinitely prolonged access.

### 14.3. Clock synchronization and skew

Drifting RS clocks break expiry handling. Environments needing clock-skew tolerance require an approved policy; never add a "5-minute grace period" past `exp` for convenience. For security-sensitive operations, strict deadlines and AS-authoritative state take precedence.

### 14.4. If the introspection response lacks `exp`

RFC 7662 does not require every AS to return `exp`. If a cached fallback policy requires an expiry upper bound and no other trusted contract provides one, **do not cache indefinitely**. You can still verify online per request; policy decides.

## 15. Revocation and `invalid_token` in a multi-RS system

A token can be revoked at the AS while still having a positive snapshot in an RS L1/L2 cache.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant CA as Verified Cache

    C->>RS: Request Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache verified active until fixed deadline
    C->>AS: Revoke T (authorized operation)
    AS->>AS: Commit revocation
    AS-->>C: Revocation response
    AS-->>RS: Revocation invalidation event if architecture supports
    RS->>CA: Tombstone/invalidate T
    C->>RS: Request Bearer T
    RS-->>C: 401 invalid_token once authoritative revoke visible
```

### 15.1. RFC 7009 revocation response and RS visibility

AS HTTP 200 from the revocation endpoint does not automatically prove every RS stopped accepting the token at that exact instant. Measure **commit-to-last-RS-deny** against the internal revocation SLO, including replication/caching.

### 15.2. Confirmed inactive must not fall back to active cache

If a trusted AS just returned `active=false` for T, invalidate the positive cache and deny. Never "take yesterday's cached active entry" to return 200.

### 15.3. Known revoked tombstone beats snapshot

If a revocation ledger/version exists, cache lookups must reject known-revoked tokens even within TTL. Atomic version fencing is needed to prevent an old in-flight `active=true` response from repopulating the cache after revocation.

### 15.4. HTTP error does not reveal revocation cause

The RS can return `invalid_token`/401 for a revoked token, but the Client should not receive the revoking admin's identity, revocation timestamp, grant ID, or list of affected organizations.

## 16. Unknown and malformed opaque tokens: protecting the AS from abuse

A bot can send millions of strings:

```text
opq_RANDOM_0001
opq_RANDOM_0002
opq_RANDOM_0003
...
```

None have a token store entry. If the RS calls the AS for every string, the AS is easily saturated.

### 16.1. Where to classify accurately?

- Header violates Bearer grammar → `invalid_request` at the RS parser.
- Header valid yet opaque handle unknown → trusted AS may return `active=false` → `invalid_token` at the RS.
- AS timeout due to flood → dependency error, **no** verdict that the token is inactive.
- Unauthenticated Client → 401 challenge, no AS introspection needed.

### 16.2. Bounded negative caching

Cache only **confirmed inactive** results from a trusted AS within a bounded TTL/capacity, since random tokens can create massive negative entries. Never store raw tokens as cache keys or metric labels; use HMAC-protected digests scoped to trust context.

### 16.3. Request admission/rate limiting

Bound header sizes, per-IP/client/service rates per threat model, concurrent AS introspections, retry budgets, and single-flight for repeated tokens. Never assume negative caching alone solves unique-token sprays.

### 16.4. Avoid token enumeration

Do not return overly detailed different responses for "token previously existed but revoked" vs. "token never existed." Latency differences can also form a side channel; consider normalization/rate-limiting where needed.

## 17. Token type confusion: access token, refresh token, and ID token

Tokens serve distinct purposes:

| Type | Used by | Can be sent as Bearer access token to RS? |
|---|---|---|
| **Access token** | Client calling API/RS per authorization grant. | Yes, if valid issuer/aud/type/validity/scope. |
| **Refresh token** | Client calling AS token endpoint for new access tokens. | **No**. |
| **OpenID Connect ID token** | Client verifying identity info (OIDC). | **No**, do not substitute for OAuth access token at API. |
| **Authorization code** | Client exchanging at AS token endpoint. | **No**. |
| **DPoP proof JWT** | Proving key possession per RFC 9449. | Not an access token. |

### 17.1. `token_type_hint` is not a validator

The RS may call introspection with `token_type_hint=access_token`; the AS may ignore the hint and still respond if given another token type. The RS needs a **verified token kind contract**.

### 17.2. If the AS does not provide an explicit token kind

The RS needs trusted inference via AS endpoints/policies or an explicit issued-token registry; if the token cannot be proven a valid access credential, reject rather than accepting any opaque string.

### 17.3. Do not accept an ID token because it has `sub`

`sub` on an ID token is an identity assertion for the Client, not API authorization by itself. Using ID tokens as access tokens can lead to token substitution and cross-audience bugs.

### 17.4. Client refresh tokens are not API retries

When an access token gets `invalid_token`, the Client can use its refresh token at the AS if the grant permits. **Never send a refresh token to the RS** to "fix 401."

## 18. Wrong issuer, audience, and client binding

A token may be `active=true` at the AS yet unacceptable to the RS.

### 18.1. Audience mismatch

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "scope": "invoices:read",
  "exp": 1893456000
}
```

Documents RS expects `https://documents-api.example.com`. It must reject using an exact audience policy; never use `startsWith` or suffix matching.

### 18.2. Issuer trust mismatch

If a system has AS-A and AS-B, a token active under AS-A cannot automatically be accepted by an RS trusting only AS-B. A trusted issuer registry and clear token routing are required, never probing every AS until one says active.

### 18.3. Client binding and authorized callers

Some APIs restrict which OAuth Clients may call them. `client_id` in introspection metadata can be checked by the RS per policy; do not treat the Client ID string as a permission unless confirmed by the AS.

### 18.4. Scope mismatch vs. audience mismatch

Wrong audience should usually be treated as an invalid token **for this RS** (401), not 403 insufficient_scope. A token with the right audience yet missing `documents:write` is the standard case for 403 insufficient_scope.

### 18.5. Multi-issuer token routing carries exfiltration risk

If a Client sends `X-Issuer: https://attacker.example` and the RS POSTs the raw token to that URL, both the Bearer token and RS caller credentials can be leaked. Never trust AS endpoints from unverified headers/token strings.

## 19. Tenant, object ACL, and "invalid token" are not the same error

A token verified by the AS:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "tenant_id": "alpha"
}
```

Client calls `GET /api/tenants/beta/documents/42`. The token is active and has read scope, yet only grants access for Alpha. This is a **tenant authorization deny**.

### 19.1. Tenant metadata is an extension

`tenant_id` is not required by RFC 7662; an AS/RS schema contract is needed. If the RS requires tenant binding and the token lacks it, reject per policy rather than assigning a default tenant.

### 19.2. 403 or 404?

For an active token with the wrong tenant/forbidden resource visibility, the service may choose 403 or safe 404 to prevent resource enumeration. Choose consistent error semantics without revealing the tenant exists.

### 19.3. Object-level denial

An Alpha user has `documents:read`, yet document 42 belongs to a private team; this is an ACL/domain deny, not necessarily OAuth `insufficient_scope`. The RS must use tenant-scoped queries such as `WHERE tenant_id=:verifiedTenant AND id=:id`.

### 19.4. Do not refresh to cure authorization

A Client receiving 403 with a valid token lacking tenant membership will not gain rights after refreshing. Entitlement/consent/governance changes are required, not retrying the token endpoint.

## 20. DPoP, mTLS, and sender-bound access tokens: profile-specific error semantics

Plain Bearer tokens can be used by anyone holding the string. DPoP (RFC 9449) and mTLS-bound tokens (RFC 8705) bind the access token to the sender.

### 20.1. Invalid DPoP proof

DPoP uses an HTTP proof JWT header and may use the `DPoP` auth scheme instead of `Bearer` for DPoP-bound access tokens. The RS verifies signature, key thumbprint, method/URI, `iat`/`jti`, `ath`, and nonce/replay policy per RFC 9449.

DPoP-specific error codes/challenges such as `invalid_dpop_proof` or `use_dpop_nonce` have dedicated semantics under RFC 9449. **Do not mechanically turn every DPoP header failure into Bearer `invalid_token`**; implement the deployed DPoP profile properly.

### 20.2. mTLS-bound token

The RS verifies certificate/key binding, verified TLS context, and `cnf` metadata per deployment. Introspection `active=true` does not exempt checking the certificate on this request.

### 20.3. Caching does not replace current request proof

If access token state is cached, the DPoP proof on each new request must still be checked. Accepting a token purely from cached `active=true` while skipping proof opens a sender-binding bypass.

### 20.4. TLS termination at the gateway

The RS may only trust certificate context/proofs passed by a trusted gateway over authenticated internal hops that have stripped spoofed Client headers. Never trust arbitrary `X-Client-Cert` from the Internet.

### 20.5. Do not escalate permissions to "avoid profile errors"

A missing DPoP nonce or mTLS proof must not be resolved by accepting the token as a plain Bearer token, unless the AS/RS issued a token matching that profile; downgrading breaks the sender constraint.

## 21. AS introspection HTTP 401: RS caller error, not user access token

Two independent requests:

```text
Client → RS:
    Authorization: Bearer T-user

RS → AS:
    Authorization: Basic RS_CLIENT_ID:RS_CLIENT_SECRET
    form token=T-user
```

If the AS returns `401 Unauthorized` to the second request, it may be because:

- The RS client secret rotated yet the RS still uses the old secret.
- The RS Client ID is wrong or its credential was revoked.
- The AS requires mTLS/private_key_jwt yet the RS uses Basic.
- An AS gateway blocks the caller or authentication policy changed.
- A proxy stripped the authorization header or the endpoint changed.
- AS introspection caller authorization/permissions are not satisfied.

**There is no basis to conclude T-user is expired, revoked, or unknown.** The AS could not even process token-state introspection because RS caller authentication failed.

### 21.1. Distinguishing three perspectives

| Observation | Meaning |
|---|---|
| AS HTTP 401 on `POST /introspect` | RS caller authn/authz failed. |
| AS HTTP 200 `active=false` | Negative token state. |
| RS HTTP 401 `invalid_token` | Client credential not accepted by RS for API. |

### 21.2. Harm of wrong mapping

An implementation turning AS HTTP 401 into `active=false` can negative-cache thousands of legitimate tokens. Even after the RS secret is fixed, the poisoned negative cache keeps denying users wrongly.

### 21.3. Remediation

Emit health/alert `AS_CALLER_AUTH_FAILURE`; check secret manager, AS Client registration, truststore/mTLS, config deployment, and credential rotation. **Fail closed** while unverified; do not relax permissions or send RS secrets to another host.

### 21.4. HTTP response to the Client

A safe service-unavailable error per application contract can be used, avoiding leaking AS Client ID/secret or security config details. In Spring, actual response status depends on handlers; test end-to-end.

## 22. AS 403, 429, 5xx, timeout, and TLS errors: do not pretend `invalid_token`

### 22.1. AS 403 Forbidden

Usually means the RS caller is not permitted to introspect or AS policy blocked access. There is no active/inactive token result. Fail closed, alert on authorization/config; do not negative-cache T-user.

### 22.2. AS 429 Too Many Requests

Rate limit/capacity signal. May carry `Retry-After`; Client-facing RS policy needs bounded retry/backoff/bulkhead to avoid retry storms. Do not mark T-user invalid.

### 22.3. AS 500/502/503

AS gateway/handler/server failure: no token state yet. Circuit breakers, deadlines, single-flight, and verified-cache fallback may be used only within security-approved absolute TTL and route policies.

### 22.4. TCP/DNS timeout

Do not infer expiry/revocation. Never try a Client-provided host to "verify instead" because that can leak raw tokens.

### 22.5. TLS hostname/certificate mismatch

This is a **trust/integrity failure**, not an ordinary transient AS 5xx. Never `trustAll`, disable hostname verification, or downgrade HTTPS → HTTP. Under high-assurance policies, disable automatic cached fallbacks for integrity incidents.

### 22.6. AS HTTP 3xx redirect

The introspection client should not follow redirects to untrusted origins carrying tokens/RS Client credentials. Endpoints must stay in an allowlist/trusted registry, limiting redirects.

## 23. Malformed AS responses: HTTP 200 is not enough to build a principal

Invalid examples:

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"token_type":"Bearer","scope":"documents:read"}
```

```json
{"active":null}
```

Per RFC 7662, `active` must be a Boolean and present in successful responses. String `"true"`, number `1`, `null`, or missing must not be coerced into active.

### 23.1. Protocol error ≠ confirmed inactive

Without a verified `active=false`, do not negative-cache the token as revoked. Record `AS_PROTOCOL_ERROR`, fail closed, and alert on AS contract/version mismatch.

### 23.2. Metadata active=true yet fails RS policy

```json
{
  "active":true,
  "scope":"documents:read",
  "aud":"https://other-api.example.com"
}
```

The RS must reject wrong audience even when the AS response is schema-valid. Log internal `RESOURCE_CONTEXT_REJECTED` separately from `AS_PROTOCOL_ERROR` for investigation.

### 23.3. Bound response size/depth

Never parse introspection JSON unbounded; limit maximum response bytes, nesting depth, and number of grants/scopes. Do not log full responses containing PII and tenant memberships on parser errors.

### 23.4. `exp` may be absent

RFC 7662 does not require every AS to return `exp`. If the RS needs an upper validity bound for caching and lacks a trusted bound, never create an infinite positive cache.

## 24. Designing typed outcomes before HTTP mapping

A classification design:

```java
// Application-specific model, KHÔNG phải API Spring chuẩn.
sealed interface VerificationOutcome
    permits VerifiedActive, ConfirmedInactive,
            TemporarilyUnavailable, TrustProtocolFailure,
            ResourceContextRejected {}

record VerifiedActive(VerifiedTokenContext context)
    implements VerificationOutcome {}

record ConfirmedInactive()
    implements VerificationOutcome {}

record TemporarilyUnavailable(String safeReasonClass)
    implements VerificationOutcome {}

record TrustProtocolFailure(String safeReasonClass)
    implements VerificationOutcome {}

record ResourceContextRejected(String safeReasonClass)
    implements VerificationOutcome {}
```

### 24.1. `ConfirmedInactive` only from authoritative AS

`HTTP 200 {"active":false}` after trusted AS/protocol validation is a negative result. Timeouts, malformed responses, or caller HTTP 401 **cannot produce** this outcome.

### 24.2. `VerifiedActive` must hold valid context

`VerifiedTokenContext` may contain issuer alias, audience, token type, scope, subject/client identity, tenant binding, `exp`, verifiedAt, cacheNotAfter, and revoke epoch per AS/RS contract. It must be built **after** validation, not from a single parsed JSON flag alone.

### 24.3. `ResourceContextRejected` differs from scope deny

A token active at the AS yet intended for another resource cannot serve as a credential at this RS. Wrong audience/issuer/type mapping can become RS `401 invalid_token`; insufficient scope on a valid credential becomes `403`.

### 24.4. `TemporarilyUnavailable` does not become a principal

An AS call failure does not justify creating temporary user permissions. Fallback, if permitted, must rely on an **already-existing verified positive snapshot**, matching TTL/expiry/revoke/context/route tier; without a snapshot, fail closed.

### 24.5. `TrustProtocolFailure` may prohibit fallback

TLS mismatch, unknown redirects, malformed AS JSON, or credential misconfiguration may not be safe to treat as "slow network." Depending on threat model, fail closed and alert on integrity/config without downgrading.

## 25. Mapping outcomes to external responses without leaking internals

| Internal outcome | Reference API result | Should Client auto-refresh? | Operational alert |
|---|---|---|---|
| Missing Bearer. | 401 + Bearer challenge, usually no error. | Not by default. | Traffic-dependent. |
| Invalid Bearer usage syntax. | 400 `invalid_request`. | No, fix request. | On spike/abuse. |
| ConfirmedInactive. | 401 `invalid_token`. | May refresh **once** if grant supports; not guaranteed to fix. | By rate/incident. |
| Wrong audience/issuer/token kind. | 401 `invalid_token` or policy-safe deny. | Do not loop refresh with same config. | On spike/config. |
| VerifiedActive missing scope. | 403 `insufficient_scope`. | No, requires authorization/grant. | Possibly not. |
| VerifiedActive tenant/object ACL deny. | 403/safe 404. | No. | On abuse. |
| TemporarilyUnavailable. | Fail closed; possibly safe 503. | No refresh storm. | SRE availability. |
| TrustProtocolFailure. | Fail closed safe response. | No. | Security/config alert. |
| Known revocation tombstone. | 401 `invalid_token` when token-state rejected. | Do not retry revoked token. | Revoke/audit. |

### 25.1. Internal reason codes should not become public reason strings

Use codes like `TOKEN_INACTIVE_CONFIRMED`, `AS_CALLER_AUTH_FAILURE`, `AS_TIMEOUT`, `RESOURCE_AUDIENCE_MISMATCH`, `TENANT_DENIED` in restricted metrics/audits. Public bodies/challenges only need safe semantics.

### 25.2. 503 is not always emitted automatically by the framework

Spring authentication providers can translate exceptions depending on version. If a client-specific 503 is required, build custom error translation tested at the exact position in the filter chain. Do not merely change exception text to "unavailable."

## 26. Negative caching: store only AS-confirmed inactive

An RS wanting to avoid repeating AS calls for rejected tokens can store a negative cache:

```text
T -> confirmed inactive (from trusted AS)
  -> protected HMAC token digest key
  -> short fixed negative TTL
  -> future request denied without new AS call
```

### 26.1. Cases that must NOT be negative-cached as inactive tokens

- AS HTTP 401/403 RS caller credentials/permissions.
- AS HTTP 429 throttling.
- AS 5xx/timeout/TLS failures.
- Malformed JSON/non-Boolean `active`.
- Redis unavailable or circuit breaker OPEN.
- Malformed client bearer header lacking a canonical token value.

### 26.2. Can invalid state change?

A previously unknown token might be validly issued in another system if issuer namespace/context changes; negative caches must partition by trusted issuer/recipient/token type to prevent mix-ups. Negative TTL and admission must be bounded.

### 26.3. Random token DoS

Bots sending millions of distinct tokens can fill a negative cache with near-zero hit ratios. Use admission limits, max sizes, rate limits, HMAC digest keys, and no raw-token logging.

### 26.4. Confirmed inactive beats positive cache

If the cache holds a positive snapshot and a trusted AS subsequently returns `active=false`, delete/tombstone the positive entry. Never "prefer the cached active because the first response was faster."

### 26.5. Negative caching does not replace scope authorization

An active token lacking scope should not be negative-cached at the **token-state level** as inactive; scopes vary by operation and the token may still be valid on read routes.

## 27. Invalid tokens during an AS outage: fail closed, do not mark as "revoked"

Suppose a token has never been introspected by the RS, and the AS times out.

```text
RS cache: no verified positive snapshot for T
RS → AS: connect/read timeout
Trusted token state: UNKNOWN (not confirmed inactive)

Security decision:
    deny protected operation
    do not synthesize OAuth2AuthenticatedPrincipal
    do not negative-cache as active=false
    record AS_DEPENDENCY_UNAVAILABLE
    return safe failure according to API policy
```

### 27.1. Can positive cache fallback be used?

Only when the system has a reviewed policy for **unexpired verified positive snapshots**:

- Snapshot was created from AS `active=true` after full metadata validation.
- `now` is before immutable `cacheNotAfter` and token expiry upper bound.
- No known revoke/tombstone exists.
- Trusted issuer/audience/token type/scope/tenant binding still match.
- Request belongs to an operation tier permitting bounded cached evidence.
- Current request's sender proof is verified if required.
- Object/membership authorization still runs.

If a critical admin/payment endpoint requires fresh introspection, **do not use cache fallback** even if the snapshot has not expired.

### 27.2. Do not extend TTL during an outage

```text
verifiedAt = 10:00:00
cacheNotAfter = 10:00:03

10:00:02 AS timeout -> can use verified snapshot for approved low-risk operation
10:00:04 AS still timeout -> deny; deadline cannot be reset
```

### 27.3. "Fail closed" does not mean every response must be 401

The security principle is **never permit** when evidence is absent. The API can express availability via 503 if implemented properly; HTTP 401 might trigger wrong Client refreshes/logins. Still, the final HTTP code depends on Spring handlers/profiles and security threat models.

### 27.4. Do not fail over to an arbitrary AS

Never use a URL from a token prefix, request header, or untrusted redirect to pick a backup AS. Opaque tokens and RS client credentials could be exfiltrated.

## 28. Client handling `401 invalid_token`: controlled retry

A common Client flow:

```text
Request with access token T
 -> RS 401 Bearer invalid_token
 -> inspect whether the request has already been refreshed/retried
 -> if grant/refresh credential is valid and policy permits:
      perform one coordinated refresh at AS
      retry once with NEW access token
 -> otherwise:
      remove invalid credential / request reauthorization
```

### 28.1. Do not refresh on every 401

A 401 can occur due to a missing token, wrong audience, AS dependency mapping bug, authorization server client configuration issue, or DPoP proof error. Clients should use **Bearer challenge/error semantics** and context, not status code alone.

### 28.2. Single-flight refresh

If 20 concurrent requests get 401, do not let 20 threads simultaneously use a rotating refresh token. Single-flight per session/grant avoids refresh-token reuse detection and out-of-order responses.

### 28.3. Replaying business actions after refresh

Automatically retrying POST/transfer after refresh can cause duplicate side effects if the first request partially executed and its response was lost. Retry only when idempotency is designed with server-side idempotency keys/transaction semantics; `Idempotency-Key` is not authentication.

### 28.4. Retry limits

Do not create an infinite loop:

```text
RS 401 -> refresh -> RS 401 -> refresh -> RS 401 -> ...
```

Use at most one refresh/retry per request/workflow, circuit breakers for AS outages, and re-authentication when necessary.

### 28.5. Refresh tokens do not replace API tokens

Clients must never send a refresh token to the RS in `Authorization: Bearer` to get past `invalid_token`. Refresh tokens go only to the AS token endpoint.

## 29. Client handling `400 invalid_request`, `403 insufficient_scope`, `503 unavailable`

| API response | Client action to consider | What NOT to do |
|---|---|---|
| `400 invalid_request` | Fix Bearer transport/serialization; do not repeat same request. | Futilely refresh token for malformed header. |
| `401` missing auth challenge | Start authorization/token acquisition if needed. | Assume user token was revoked when no token was sent. |
| `401 invalid_token` | One bounded refresh/re-auth per grant and challenge. | Loop refreshes or self-escalate permissions. |
| `403 insufficient_scope` | Request proper authorization/consent or notify missing permission. | Refresh same scope infinitely. |
| `403` tenant/object deny | Show permission denied per product policy. | Swap tenant header to try bypassing. |
| `404` safe concealment | Do not enumerate resource/tenant IDs. | Brute-force IDs to infer permissions. |
| `503` availability failure | Bounded backoff/retry per idempotency/`Retry-After` if present. | Force refresh or discard token. |

### 29.1. OAuth Clients should not rely on arbitrary `error_description`

`error_description` is human-readable; machine logic should rely on standardized `error` and status/profile plus internal retry policy. Do not parse substrings like "expired" or "revoked" in free text.

### 29.2. Not all errors should display full details

User-facing UX can say "Session expired" or "No permission to perform this action" without exposing accounts, grants, tenants, or security diagnostics.

### 29.3. For M2M Client Credentials

An M2M Client can request a new access token when the old one is invalid, yet must check issuer/audience/scope configuration; if revoked due to compromise, repeated token issuance may be blocked by policy. Never send the Client secret to the RS.

## 30. Suggested state machine for OAuth Clients

```mermaid
stateDiagram-v2
    [*] --> CallAPI
    CallAPI --> Success: 2xx
    CallAPI --> NeedAuth: 401 missing credentials
    CallAPI --> Invalid: 401 invalid_token
    CallAPI --> FixRequest: 400 invalid_request
    CallAPI --> NeedPermission: 403 insufficient_scope
    CallAPI --> Forbidden: 403/404 policy deny
    CallAPI --> Unavailable: 503 dependency unavailable

    Invalid --> Refreshing: refresh allowed and not attempted yet
    Invalid --> NeedAuth: refresh forbidden/unavailable/rejected
    Refreshing --> CallAPI: one retry with new token
    Refreshing --> NeedAuth: refresh failed
    FixRequest --> [*]
    NeedPermission --> [*]
    Forbidden --> [*]
    Unavailable --> RetryLater: bounded safe retry
    RetryLater --> [*]
    Success --> [*]
    NeedAuth --> [*]
```

### 30.1. Refresh results can arrive out of order

If two refresh operations run and access/refresh tokens rotate, an older response may overwrite a newer one. Use single-flight/atomic state updates; never use refresh grace as a security bypass.

### 30.2. The Client cannot know all AS state

A 401 invalid_token does not guarantee refresh will succeed: the grant may be revoked, user logged out, Client credential invalid, or refresh family invalidated. The Client needs graceful reauthorization.

## 31. Spring Boot opaque Resource Server: foundational configuration

A Spring Boot Servlet application typically configures:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Sample dependencies (Gradle Kotlin DSL):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 31.1. No automatic caching

`spring.security.oauth2.resourceserver.opaquetoken.*` configures introspection, yet **does not automatically provide** positive/negative caching, circuit breakers, AS failover policies, 503 error mapping, or custom tenant/audience validation.

### 31.2. Do not hardcode Client secrets

Secrets must be injected from a secret manager/config/environment with access controls and rotation. Avoid printing secret values through Actuator/env/HTTP logs, test outputs, or stack traces.

### 31.3. AS URL must be fixed/trusted

Never read the AS URI from an unverified Client/tenant header. The RS must validate HTTPS endpoints/certificates, redirects, and caller authentication.

## 32. Spring Security filter chain: separating authentication and scope authorization

An example Spring Security 6.x Servlet policy:

```java
package example.docs.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
        throws Exception {
        http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

### 32.1. Bearer authentication runs before domain authorization

`BearerTokenAuthenticationFilter` processes Bearer credentials, the provider/introspector verifies them, and then authorization filters/method checks inspect scope/role. An `active=false` token must never establish a principal and reach scope checks.

### 32.2. Request matchers require exact route testing

`/api/documents/**` patterns, servlet paths, HTTP methods, and multi-chain `@Order` can create unexpected route behavior. Test GET/POST/PUT/PATCH/DELETE/new API versions with no token and wrong scope.

### 32.3. CSRF

`csrf.disable()` only suits stateless Bearer APIs not using browser cookie/session authorization. BFF/web apps using cookies may still need CSRF controls.

### 32.4. Role vs. scope

Spring normally maps OAuth scopes into `SCOPE_...` authorities. `hasAuthority("SCOPE_documents:write")` is not equivalent to `hasRole("ADMIN")`; custom introspector authority mapping must preserve least privilege.

## 33. Spring Security Bearer error components: extension points

Components typically involved in a Servlet Resource Server:

| Component | Responsibility |
|---|---|
| `BearerTokenAuthenticationFilter` | Extracts Bearer token and performs authentication via AuthenticationManager. |
| `BearerTokenResolver`, e.g., `DefaultBearerTokenResolver` | Parses/validates how the Client transmits the Bearer token. |
| `OpaqueTokenAuthenticationProvider` | Uses `OpaqueTokenIntrospector` to create an authenticated principal. |
| `OpaqueTokenIntrospector` | Calls the AS or custom validation logic for opaque tokens. |
| `BearerTokenAuthenticationEntryPoint` | Generates Bearer challenges on authentication failures. |
| `BearerTokenAccessDeniedHandler` | Handles access denial, optionally emitting an insufficient_scope challenge. |
| `ExceptionTranslationFilter` | Translates security exceptions at the appropriate stage of the filter chain. |

### 33.1. Do not promise 401/403 mapping from exception names alone

`BadOpaqueTokenException` and `OAuth2IntrospectionException` may be handled differently across wrappers/providers and Spring Security versions. Test **actual HTTP status + `WWW-Authenticate` header**; do not infer every exception class automatically maps to the right RFC error code.

### 33.2. What causes the filter not to run?

If a test uses mock authentication (e.g., `spring-security-test` `opaqueToken()`), the actual Bearer token filter/introspection may be bypassed. Testing real status/error semantics requires sending raw synthetic Bearer headers through the full security chain.

### 33.3. Never use `permitAll` as an error fallback

If during an AS outage a team disables `oauth2ResourceServer()` or switches to `anyRequest().permitAll()`, the protected API fails open. Safety means denying or returning an availability error, never dropping authentication.

## 34. Writing safe Bearer challenges in Spring

Spring Security provides `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler`; prefer the framework when standardizing Bearer headers.

Illustrative entry point/denied handler configuration:

```java
package example.docs.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenAuthenticationEntryPoint;
import org.springframework.security.oauth2.server.resource.web.access.BearerTokenAccessDeniedHandler;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerErrorConfiguration {

    @Bean
    SecurityFilterChain bearerApi(HttpSecurity http)
        throws Exception {
        http
            .securityMatcher("/secured/**")
            .authorizeHttpRequests(a -> a
                .requestMatchers("/secured/admin/**")
                    .hasAuthority("SCOPE_admin:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .authenticationEntryPoint(
                    new BearerTokenAuthenticationEntryPoint()
                )
                .accessDeniedHandler(
                    new BearerTokenAccessDeniedHandler()
                )
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

### 34.1. Limitations and placement

This snippet only illustrates configuring entry points/denied handlers on a single chain; it is not a copy-paste entire application. APIs/methods may vary by Spring Security version; with multiple `SecurityFilterChain`s, ensure consistent fallback deny chains and matchers to avoid route gaps.

### 34.2. Realm and scope metadata

If you want realm/documentation codes, use supported framework configuration/verified tests. Never take `realm` values from Client headers/exception messages.

### 34.3. JSON body can supplement but must not contradict

An API may return `application/problem+json` per RFC 9457 when appropriate, yet should retain the `WWW-Authenticate` challenge per Bearer protocol and must not state revoked when only an AS timeout occurred. Error bodies should contain only stable codes, correlation IDs, and generic messages; never raw tokens.

## 35. Custom introspector: validate resource metadata before creating principal

When the AS returns `active=true`, the RS may still need to verify exact audience/type/issuer per resource policy. An illustrative decorator:

```java
package example.docs.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class ResourceIntrospectorConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, secret
            );

        return rawToken -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(rawToken);

            if (!audienceMatches(
                principal.getAttribute("aud"),
                "https://documents-api.example.com"
            )) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted by this resource"
                );
            }

            // Thêm verified issuer/type/expiry policy theo AS contract.
            // Không lấy issuer/audience cho phép từ Client header.
            return principal;
        };
    }

    private static boolean audienceMatches(
        Object actual, String expected
    ) {
        if (actual instanceof String s) {
            return expected.equals(s);
        }
        if (actual instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 35.1. This code does not cover the full security contract

- The `NimbusOpaqueTokenIntrospector` constructor may be deprecated/changed depending on version. Check exact Spring APIs.
- `aud` mapping may be String/Collection or another form; verify the AS's metadata format.
- Issuer/type/expiry checks, tenant, sender constraints, revocation, and cache TTL still need implementation.
- The AS may omit `aud`/`exp`; if required by the security contract and absent, never allow by default.
- Error messages must not leak tokens/principals.
- HTTP client timeouts/mTLS/redirects/body limits must be configured.
- Audience validation does not replace scope/tenant/object authorization.

### 35.2. Never catch exceptions and then allow

```java
// PHẢN VÍ DỤ — bypass.
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException any) {
    return defaultAdminPrincipal();
}
```

Never synthesize principals/roles just because the AS is failing.

## 36. AS outage and error mapping in Spring: design explicitly, do not infer from exception names

A production implementation should separate:

1. **HTTP transport adapter:** classify AS `active=false`, AS 401 caller, 429/5xx/timeout, TLS trust errors, and malformed JSON.
2. **Token verification policy:** verify issuer/audience/exp/type and metadata provenance.
3. **Authorization layer:** scope/tenant/object policies.
4. **Failure translator:** safe external HTTP response/status/challenge per result.
5. **Telemetry:** internal reason classes, request correlation, and AS dependency health.

### 36.1. Put failure handling in the right place

Authentication errors caught by `BearerTokenAuthenticationFilter` can go directly to the authentication failure handler/entry point, without passing through Spring MVC `@ControllerAdvice`. A Controller `@ExceptionHandler` will not automatically handle all AS introspection errors raised before the controller.

### 36.2. 503 mapping requires integration tests

If you want an AS outage to return 503 instead of 401, you need an appropriate integration point in the **authentication filter/provider failure path** or a bounded preceding middleware, while preserving Bearer semantics. Never assume `throw new OAuth2IntrospectionException("unavailable")` is enough for HTTP 503 to appear.

### 36.3. Avoid catch-alls in the authentication entry point

Do not convert every `AuthenticationException` into 503; invalid tokens still need an authentication challenge, and missing credentials still return 401. Separate typed errors and maintain a test matrix.

### 36.4. Caution with custom `AuthenticationEntryPoint`

When writing responses directly, keep the `WWW-Authenticate` header for appropriate 401s, avoid double-committed responses, verify filter/matcher behavior, and never send internal reasons in JSON/bodies.

## 37. Testing error semantics requires three layers

### 37.1. Unit tests

Test Bearer header parsers, typed outcome classifiers, error mappers, and challenge builders. Use enums/fixed error classes; never send raw tokens to test outputs.

### 37.2. HTTP integration tests

Boot Spring Boot with a fake HTTPS/test AS endpoint or mock HTTP client checking transport. Send **raw synthetic `Authorization: Bearer T`** through the real security filter chain and assert:

- AS HTTP call uses the right method/path/authentication/form body.
- AS HTTP 200 `active=false` leads to RS rejection.
- AS HTTP 200 `active=true` with valid metadata leads to authn and continues to scope/tenant/object authorization.
- AS 401 caller, 429/503/timeout are classified as dependency/config failures, not confirmed inactive.
- RS HTTP status/challenge is verified for the exact version/config.
- Controller and DB do not run when authentication/authorization fails.

### 37.3. End-to-end and race tests

Issue real synthetic tokens from a test AS environment; exercise introspection, revocation, cache expiry, token refresh/rotation, AS outages, and multi-region invalidation. Check final responses, side effects, and privacy-safe telemetry.

### 37.4. Why `spring-security-test` `opaqueToken()` is not enough

The test helper can bypass actual introspection to inject a principal; it is useful for testing authorization/controllers, yet **does not verify AS HTTP status, token parser, cache, TLS, or `WWW-Authenticate` from a real Bearer flow**. Raw Bearer integration tests are mandatory.

### 37.5. Fake clock instead of `Thread.sleep`

Expiry/cache tests should inject a `Clock` or fake monotonic scheduler. Test `now==exp` and `now==cacheNotAfter` boundaries instead of sleeping for many seconds and causing flakiness.

## 38. "Invalid token" test matrix: 80 scenarios

Every case should verify **outcome classification, client-facing HTTP response, `WWW-Authenticate` where appropriate, principal, AS call count, side effects, cache changes, and logging**.

| # | Group | Scenario | Expectation |
|---|---|---|---|
| 1 | Bearer | Protected route without Authorization. | 401 challenge, usually no error code. |
| 2 | Bearer | `Authorization: Bearer` missing token. | Reject malformed credential, do not create principal. |
| 3 | Bearer | Bearer token with grammar-invalid whitespace. | 400 invalid_request per policy/profile. |
| 4 | Bearer | Two conflicting Bearer headers. | Reject ambiguous/malformed request. |
| 5 | Bearer | Bearer header and form token simultaneously. | Reject invalid_request per Bearer usage policy. |
| 6 | Bearer | Overlong header. | Bounded reject, do not log token. |
| 7 | Bearer | Public health route without token. | Served per public policy, do not open protected APIs. |
| 8 | Bearer | Unsupported auth scheme at Bearer API. | Challenge or reject per protocol, no false principal. |
| 9 | AS | AS HTTP 200 `active=false`. | RS 401 invalid_token, do not use cached active. |
| 10 | AS | AS HTTP 200 `active=true` complete metadata. | Authn passes, continue authz. |
| 11 | AS | AS HTTP 200 `"active":"true"`. | Protocol failure; no positive cache. |
| 12 | AS | AS HTTP 200 `"active":1`. | Protocol failure. |
| 13 | AS | AS HTTP 200 missing `active`. | Protocol failure. |
| 14 | AS | AS HTTP 200 `"active":null`. | Protocol failure. |
| 15 | AS | AS returns oversized JSON. | Bounded parse failure; no principal. |
| 16 | AS | AS returns invalid content type/body. | Fail closed according to protocol contract. |
| 17 | AS | AS HTTP 401 old RS Client secret. | Caller-auth failure, not confirmed inactive. |
| 18 | AS | AS HTTP 403 RS caller lacks permission. | Dependency/config authorization failure. |
| 19 | AS | AS HTTP 429 throttling. | No inactive, bounded retry/backoff. |
| 20 | AS | AS HTTP 500/502/503. | No inactive, fail closed or approved fallback. |
| 21 | AS | Connect timeout. | No principal from unknown token. |
| 22 | AS | Read timeout. | Bounded deadline, no false revoked reason. |
| 23 | AS | TLS hostname mismatch. | Fail closed, do not disable TLS. |
| 24 | AS | Untrusted redirect 307. | No token/secret forwarding. |
| 25 | AS | `token_type_hint=access_token` yet AS receives refresh token. | Reject kind confusion. |
| 26 | Token | Opaque token unknown at AS. | active=false → invalid_token; do not enumerate. |
| 27 | Token | Opaque token revoked. | Reject, invalidate positive snapshot. |
| 28 | Token | Opaque token expired. | Reject, do not extend `exp`. |
| 29 | Token | `now==exp` boundary. | Reject expired. |
| 30 | Token | AS contract requires `exp` yet missing. | Reject/disable caching per policy. |
| 31 | Token | Token not yet valid per AS policy. | Reject per verified state. |
| 32 | Token | Token active at right AS yet wrong audience. | RS credential rejected, do not permit. |
| 33 | Token | Token active at AS-A, RS trusts only AS-B. | Reject issuer mismatch. |
| 34 | Token | Active Billing token at Documents. | Reject resource substitution. |
| 35 | Token | Refresh token used as API Bearer. | Reject. |
| 36 | Token | ID token used as API Bearer. | Reject. |
| 37 | Token | Token type metadata unverified. | Do not assume access-token kind. |
| 38 | Token | AS `active=true` yet insufficient scope. | 403 insufficient_scope. |
| 39 | Token | AS active yet tenant mismatch. | 403 or safe 404, do not impersonate. |
| 40 | Token | AS active yet object ACL deny. | 403/safe 404; no data leak. |
| 41 | Header | Missing Bearer token challenge contains `error=invalid_token`. | Test detects inappropriate challenge. |
| 42 | Header | 401 invalid_token missing `WWW-Authenticate`. | Challenge contract test failure. |
| 43 | Header | 403 insufficient_scope missing scope hint. | Optional, per disclosure policy. |
| 44 | Header | `error_description` contains raw bearer token. | Security redaction failure. |
| 45 | Header | Description contains CRLF input. | Escape/reject injection. |
| 46 | Header | `error_uri` embeds token in query. | Security failure. |
| 47 | Header | JSON body says revoked when only AS timed out. | Incorrect semantic mapping. |
| 48 | Header | AS HTTP 401 reported as user invalid_token. | Test detects caller-auth misclassification. |
| 49 | Cache | Positive snapshot past deadline. | Unusable, fail closed. |
| 50 | Cache | Positive snapshot token exp precedes cache TTL. | Token expiry wins. |
| 51 | Cache | AS active=false while positive cache remains. | Invalidate/deny, no fallback. |
| 52 | Cache | Known revoked tombstone and cached active. | Tombstone wins. |
| 53 | Cache | Old in-flight active version arrives after revoke. | Version/CAS fencing blocks stale write. |
| 54 | Cache | AS 429 negative-cached as inactive. | Regression test detects bug. |
| 55 | Cache | AS 401 caller negative-cached as inactive. | Regression test detects bug. |
| 56 | Cache | AS malformed JSON negative-cached. | Regression test detects bug. |
| 57 | Cache | Random invalid token spray. | Bounded negative-cache admission/memory. |
| 58 | Cache | Token string stored directly as Redis key. | Security review/test fails. |
| 59 | Cache | L1 promotion resets TTL. | Test fixed deadline invariant. |
| 60 | Cache | AS outage with no verified snapshot. | Protected request fails closed. |
| 61 | Client | 401 invalid_token and valid refresh grant. | At most one coordinated refresh/retry. |
| 62 | Client | 401 missing credentials. | Auth acquisition, no blind refresh loop. |
| 63 | Client | 403 insufficient_scope. | Permission/consent workflow, no refresh storm. |
| 64 | Client | 400 malformed header. | Fix request, no token refresh loop. |
| 65 | Client | RS safe 503 AS outage. | Bounded retry/idempotency, no auth bypass. |
| 66 | Client | 20 parallel 401s under refresh rotation. | Single-flight, no old refresh reuse. |
| 67 | Client | New token still wrong audience. | Stop retry, fix AS/Client config. |
| 68 | Client | Refresh returns invalid_grant. | Stop, reauthorize; do not send refresh to RS. |
| 69 | Client | Retry POST after unknown completion. | No duplicate mutation without idempotency. |
| 70 | Client | Error description wording changed. | Machine behavior unchanged. |
| 71 | Bound | DPoP-bound token missing current proof. | Reject per DPoP profile. |
| 72 | Bound | DPoP nonce challenge. | Follow valid `use_dpop_nonce` semantics. |
| 73 | Bound | DPoP proof `jti` replay. | Reject proof, do not cache token as globally revoked. |
| 74 | Bound | mTLS-bound token lacks expected cert. | Reject, no downgrade to Bearer. |
| 75 | Bound | Gateway forwards attacker `X-Client-Cert`. | Header ignored/stripped, binding fails. |
| 76 | Observability | Metric label includes raw token/sub. | Privacy/cardinality security failure. |
| 77 | Observability | AS HTTP 401/403 grouped with token inactive. | Classifier/metrics regression detected. |
| 78 | Observability | No revocation probes running, dashboard 0 failures. | Coverage alert, no false assurance. |
| 79 | E2E | Issue → verify → revoke → RS 401. | Timely deny in revocation SLO, no stale resurrection. |
| 80 | E2E | AS outage → recovery → correct token-state. | No fabricated negative cache or fail-open. |

### 38.1. Minimum assertions for every error

- **Authentication principal:** was one created? If `active=false` or AS state unknown, no principal may exist.
- **Status/header:** exact `WWW-Authenticate` and code per tested profile/config.
- **Business side effects:** did controller/database/payment/queue run when the request was denied?
- **AS call count:** were there retries, which AS was called, any untrusted redirects?
- **Cache:** were wrong positive/negative entries written, TTLs extended, or revoked tokens resurrected?
- **Privacy:** did raw Bearer, refresh token, RS secret, PII, or full AS responses leak into logs/metrics?

### 38.2. Need at least one "AS HTTP 200 + inactive" test

A test mocking only AS HTTP 401 does not prove inactive token handling is right. **AS `HTTP 200 {"active":false}`** is the core case of RFC 7662.

### 38.3. Need at least one "AS caller HTTP 401" test

If the RS Client secret is wrong, the RS response must **not accuse the user's token of being revoked**. Test config failure and recovery after secret rotation.

### 38.4. Do not test status codes alone

An RS might return the right 401 yet accidentally commit a business side effect before the filter blocks, or log the token. Verify protected controller invocations, DB writes, and security telemetry.

## 39. Case study A — AS HTTP 401 causes thousands of tokens to be marked revoked

### 39.1. Context

The Authorization Server rotates `introspection-client-secret`. A group of RS pods has not yet received the new secret. Every `POST /introspect` call receives AS HTTP 401.

### 39.2. Implementation bug

```java
// PHẢN VÍ DỤ: lấy status AS làm trạng thái token.
if (asResponse.statusCode() == 401) {
    negativeTokenCache.put(tokenKey, "revoked", ttl);
    throw new InvalidBearerTokenException("revoked");
}
```

Valid access tokens are negative-cached and Clients repeatedly refresh/re-login. Even after the new secret finishes rolling out, the RS keeps denying due to the poisoned negative cache.

### 39.3. Root cause

Failed to separate **AS caller authentication failure** from **AS active=false token state**. The error classifier lacked typed outcomes.

### 39.4. Fix

- Treat only AS HTTP 200 `active=false` under a trusted schema as confirmed inactive.
- AS 401/403 → caller credentials/permissions/config failure, **do not negative-cache tokens**.
- Fix secret rollout, AS Client auth profile, truststore, and request headers.
- Fail closed during outage, using approved verified-cache fallback only if genuinely within policy.
- Alert on distinct `AS_CALLER_AUTH_FAILURE` and verify recovery.

### 39.5. Lesson

**An HTTP status from the AS must never be used as the Client's `invalid_token` cause without parsing a token-state result.**

## 40. Case study B — Revoked token resurrected by "add TTL on every timeout" cache

### 40.1. Context

The RS has a 5-second positive introspection cache TTL. During an AS outage, code does:

```text
if remoteTimeout:
    if any cached principal:
        cache.expiry = now + 5 minutes
        return cachedPrincipal
```

The AS just revoked token T. Because the AS is unreachable, each request extends the TTL and the revoked token retains access.

### 40.2. Impact

The RS may permit the token beyond the revocation SLO and token `exp`, while metrics only show "99% cache hit rate."

### 40.3. Fix

- Cache only verified active snapshots.
- Immutable `cacheNotAfter` from successful verification, clamped to `exp` and revoke budget.
- Known revoke tombstones/version fencing beat cache.
- Critical routes fresh-only.
- Synthetic revoke probes across all RS instances.
- When deadline expires, fail closed.

### 40.4. Lesson

**An outage never permits the RS to extend the lifetime of an access token.**

## 41. Case study C — Client refreshes token on every 403

### 41.1. Context

An SPA has an active token with scope `documents:read` and calls POST requiring `documents:write`. The RS returns `403 insufficient_scope`. The HTTP interceptor has a rule "refresh on any 4xx."

### 41.2. Problem

The Client refreshes/rotates the refresh token repeatedly, yet the grant lacks write scope, creating a refresh storm and refresh-token reuse risk under parallel requests.

### 41.3. Fix

- Only consider refreshing on 401 invalid_token per grant policy, not every 4xx.
- 403 insufficient_scope → authorization/consent/permission workflow.
- 400 invalid_request → fix request.
- 503 → bounded availability retry, no refresh.
- Single-flight and retry budget.

### 41.4. Lesson

**HTTP code + Bearer error tell the Client the remediation; 403 does not mean the access token expired.**

## 42. Case study D — Response exposes raw token and "admin revoke" reason

### 42.1. Context

A developer debugs a token failure by returning:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token",
  error_description="opq_REAL_SECRET revoked by admin@example.com at 2026-..."
```

### 42.2. Impact

HTTP response/error headers pass through gateway logs, browser devtools, and customer support tools. Raw Bearer credentials, staff identities, and user/grant state leak.

### 42.3. Fix

Use a fixed sanitized `invalid_token` description or error code only, with an opaque request correlation ID containing no token. Internal reasons stay in protected audit logs with explicit access control and retention; scan logs/APM for prior leaks and handle incidents if needed.

### 42.4. Lesson

**An authentication error must provide enough semantics to the Client without turning the HTTP challenge into a secret-leakage channel.**

## 43. Case study E — JWT validation rule misapplied to an opaque token

### 43.1. Context

A team migrates from JWT access tokens to opaque tokens, yet the old filter still tries to split the token on `.` and base64-decode it to read `exp`/`sub`. For the new opaque handles, the filter reports "malformed JWT" and returns 400 for every request.

### 43.2. Root cause

Confusing **token format** with **token validity**. Opaque tokens do not necessarily have JWT segments; valid state comes only from AS introspection/trusted verified context.

### 43.3. Fix

- Configure `oauth2ResourceServer().opaqueToken(...)` properly.
- Never run a JWT parser on an opaque string.
- Configure AS introspection client authentication and metadata contract properly.
- Separate the JWT self-validation branch if both profiles must be supported, based on **trusted explicit routing**, never random token sniffing.
- Test that opaque tokens containing characters without `.` are still verified by the AS if the AS format allows it.

### 43.4. Lesson

**An opaque token cannot be concluded invalid merely because it does not look like a JWT.**

## 44. Case study F — Wrong audience reported as insufficient scope and mistakenly granted permission

### 44.1. Context

A Billing token with `aud=billing-api`, `scope=invoices:read` is presented to Documents API. The RS skips audience checks, inspects only scope, and returns 403 insufficient_scope.

### 44.2. Problem

The OAuth Client gets the signal "just missing documents:read," and the team adds that scope to the Billing token to make the request pass. Although the new scope appears, the token is still not intended for Documents; token substitution risk increases.

### 44.3. Fix

- Check exact issuer/audience/token type/expiry **before** business scope authorization.
- Wrong-audience tokens must be rejected as invalid credentials for this RS.
- AS issues proper resource-targeted tokens per RFC 8707/issuance policy.
- Test Billing→Documents negative cases.

### 44.4. Lesson

**Scope does not fix a wrong audience; both are independent boundaries.**

## 45. Case study G — DPoP token accepted as Bearer for "compatibility"

### 45.1. Context

The AS issues a DPoP-bound token, yet an older gateway strips the DPoP proof header. The backend sees AS introspection active=true and lets it through via Bearer authentication.

### 45.2. Impact

The sender constraint is dropped; an attacker holding only the raw token string can replay it. DPoP error paths are not classified per profile.

### 45.3. Fix

- Mark tokens as sender-bound from verified `cnf`/profile.
- Accept only the matching auth scheme/proof/certificate per RFC 9449/8705.
- Verify DPoP proof on every request: key, URI, method, `ath`, `jti`, nonce/timestamp as applicable.
- Strip spoofed proxy headers; never downgrade freely to Bearer.
- Configure error handling per DPoP profile without building wrong Bearer challenges.

### 45.4. Lesson

**An active token is insufficient if its presentation does not satisfy the proof-of-possession policy.**

## 46. Runbook for handling an `invalid_token` spike in production

### Step 1 — Confirm which hop the spike is at

Inspect RS response status/`WWW-Authenticate`, AS outbound status, and endpoint aliases separately. **RS 401** differs from **AS 401**. Do not rely on an unlayered `http_401_total` metric name.

### Step 2 — Check volume of requests with vs. without tokens

If the spike happens because a load balancer/gateway suddenly strips the Authorization header, the RS returns a `401` challenge without an error code; do not conclude user tokens were mass-revoked.

### Step 3 — Separate malformed Bearer usage

Check `invalid_request`/400, duplicate headers, token length, and Client releases. Never dump raw Authorization headers into logs/tickets.

### Step 4 — Check AS trusted introspection results

Separate:
- AS HTTP 200 `active=false` — confirmed inactive.
- AS HTTP 200 `active=true` yet rejected by resource policy.
- AS HTTP 401/403 caller auth/config.
- AS HTTP 429/5xx/timeout/TLS/protocol failure.
- Malformed AS JSON.

### Step 5 — Check deployments/secret rotation

If AS caller 401/403 rises, inspect RS Client ID/secret, mTLS certificate/truststore, AS introspection permission, config precedence, endpoint URI, and rollout version. Never turn a caller auth issue into user token revoked.

### Step 6 — Check issuer/audience/token type

A Client that recently changed AS/resource indicator might send a Billing token to Documents. Check trusted issuer aliases, expected audience, type contracts, scopes, and grants; never relax audience to fix it.

### Step 7 — Check expiration and clocks

Token lifetime/`exp`, RS node clocks, positive cache `cacheNotAfter`, AS replication. If requests with `now >= exp` are still accepted, treat that as a priority security bug.

### Step 8 — Check revocation/grant changes

Did the AS execute a global logout, tenant suspension, admin revocation, or refresh-family reuse detection? Rely on protected authoritative AS/IAM audits, not public error descriptions.

### Step 9 — Check negative/positive caches

Did the negative cache turn AS timeouts/401s into `active=false`? Did the positive cache resurrect revoked tokens, use sliding TTLs, suffer L1 invalidation lag, or hit stale-write races? Invalidate affected cache partitions per incident policy.

### Step 10 — Check Client behavior

Is there a refresh storm, parallel rotation reuse, repeated POST retries, token-selection cache bug, or wrong audience/issuer? Temporarily throttle Client retries via a controlled release without forcing users to re-login unnecessarily.

### Step 11 — Contain blast radius without failing open

Keep filters and authz intact; use rate limits, circuit breakers, bounded transport retries, custom service-unavailable handling, and verified cache fallback only within approved TTL/risk tiers. Never disable TLS, never use `permitAll`, never send tokens to untrusted ASs.

### Step 12 — Recover and verify

Use synthetic active/inactive/expired/revoked tokens and raw Bearer integration checks. Verify RS `401 invalid_token` when AS `active=false`, `403 insufficient_scope` on active tokens missing scope, proper AS caller 401 classification, and bounded Client refresh.

### Step 13 — Check for data leakage

Scan sanitized logs/APM/traces/headers for raw tokens, Client secrets, full introspection JSON, and subject/tenant PII. If credentials leaked, run incident response/revoke/rotate per scope.

### Step 14 — Postmortem

Record root cause, separate authentication vs. authorization vs. dependency failures, affected Clients/regions, revocation/expiry SLOs, scope of exposure, tests, and owners. Never use a vague "bad token" description instead of an evidence-backed conclusion.

## 47. Observability: metric contract that never mixes AS and RS errors

| Illustrative metric | Event boundary | Reasonable labels |
|---|---|---|
| `oauth.rs.authentication.result` | Every protected request checked for authn. | `verified|missing|invalid|unavailable`. |
| `oauth.rs.bearer.request.error` | Bearer resolver/parser. | `missing|malformed|duplicate`. |
| `oauth.rs.authorization.result` | Scope/tenant/object policy. | `allow|insufficient_scope|policy_denied`. |
| `oauth.as.introspection.http.attempts` | Every real outbound POST. | Status class, trusted AS alias. |
| `oauth.as.introspection.result` | Typed AS token-state result. | `active|inactive|unavailable|protocol_error`. |
| `oauth.as.caller.auth.failure` | AS HTTP 401/403 caller credential failure. | Trusted AS alias, region. |
| `oauth.rs.cache.negative.hit` | Confirmed inactive snapshot reused. | Cache layer, region. |
| `oauth.rs.cache.positive.eligible` | Verified positive snapshot still policy-valid. | Route tier, issuer alias. |
| `oauth.rs.token.revocation.probe.delay` | AS commit → last RS denial for synthetic T. | Region, route tier. |
| `oauth.rs.error.response.total` | Final response status/challenge. | Status + safe error code. |
| `oauth.client.refresh.attempts` | Client calling AS refresh. | Reason class, application release. |

These names are **proposed application metrics**, not metrics guaranteed to exist by default in Spring Security.

### 47.1. Clear denominators

The ratio of `invalid_token`/protected requests differs from AS `active=false`/introspection operations. An RS with a negative cache can return many 401s with few AS calls, so the two numbers will not match.

### 47.2. Low-cardinality labels

Use allowlisted enums and trusted AS alias, region, and route tier. Never attach raw tokens, HMAC token fingerprints, `sub`, emails, Client secrets, per-document IDs, arbitrary tenant IDs, or full URL queries as Prometheus labels.

### 47.3. Measure error rates without relying on metrics as validation

Even if a metrics exporter drops data, the RS must still validate tokens. "0 invalid tokens detected" may just be an instrumentation outage, not proof of security correctness.

### 47.4. Tiered alerts

- **Security page:** confirmed expired/revoked/wrong-audience token accepted, token/secret leaked, sender proof bypass.
- **Availability alert:** AS timeout/5xx/429 or caller auth failure.
- **Client integration alert:** malformed Bearer header spike, wrong audience, infinite refresh.
- **Capacity/abuse:** random token spray, negative cache size/evictions, retry amplification.

### 47.5. Latency is also error semantics

A 401 might arrive after 5 seconds of AS retries. Measure p50/p95/p99 of the full authentication path and AS HTTP attempts, timeouts, and pool acquisition; never sacrifice deadlines just to obtain a final `active=false`.

## 48. Privacy, avoiding oracles, and data minimization

### 48.1. A token is a credential, not a debug ID

Never put raw/prefix/suffix tokens into responses, exception messages, access logs, Redis keys, tracing span attributes, or customer support tickets. A keyed-HMAC token fingerprint may be used for restricted internal correlation when truly needed, yet remains sensitive data.

### 48.2. Do not build a token-state oracle

If the RS returns:

```text
T-unknown -> 401 "token was never issued"
T-revoked -> 401 "revoked by administrator at 09:30"
T-expired -> 401 "user session terminated for fraud"
```

an attacker can infer token presence/lifecycle and user/grant identities/timestamps. For public Clients, a generic `invalid_token` is normally sufficient.

### 48.3. AS introspection responses contain PII

`sub`, `username`, `client_id`, tenant grants, and scopes can be sensitive. The AS must supply only the metadata needed by authenticated/authorized RS callers. The RS must never return the full introspection JSON response in API errors.

### 48.4. Safe correlation IDs

You may emit a server-generated `X-Request-ID` or sanitized trace ID so support can search restricted logs; never use raw tokens or grant IDs as request IDs.

### 48.5. HTTP error bodies and caching intermediaries

Error responses for protected resources should carry appropriate `Cache-Control`, especially when containing user-related diagnostics. Never let a CDN cache a 401/403 containing tenant/user details and serve it to another caller.

### 48.6. Do not disclose the permission graph

`scope` in an insufficient-scope challenge is permitted by RFC, yet it must not expose full admin privilege lists, internal tenant configs, or security posture.

## 49. Error semantics implementation checklist

1. Separated Client→RS and RS→AS HTTP statuses?
2. Is AS HTTP 200 `active=false` prevented from being misread as active=true?
3. Is AS 401 caller auth prevented from being mislabeled as user token invalid?
4. Are AS 429/5xx/timeouts classified as unavailable rather than inactive?
5. Is AS JSON `active` prevented from coercing String/Number into Boolean?
6. Do missing credentials receive a Bearer challenge without carelessly adding invalid_token?
7. Is malformed Bearer usage rejected before the AS where possible?
8. Is `invalid_request`/400 separated from invalid credentials?
9. Is `invalid_token`/401 used for credentials rejected by the RS?
10. Is `insufficient_scope`/403 used only when the token is valid yet lacks scope?
11. Are wrong audience/issuer/token type rejected per resource trust policy?
12. Are tenant/object denials checked separately from scope?
13. Is `WWW-Authenticate` header syntax/escaping tested?
14. Does `error_description` avoid raw tokens/PII/internal secrets?
15. Is `error_uri` a trusted public URL containing no tokens?
16. Are response bodies verified not to contradict Bearer challenges?
17. Is authenticated-but-denied separated from unauthenticated?
18. Are principals prevented from being created on AS unavailable/protocol failure?
19. Is `permitAll` absent as an AS outage fallback?
20. Are AS caller 401 and 429/5xx/timeouts prevented from being negative-cached?
21. Does the negative cache hold only confirmed inactive entries with bounded size/TTL?
22. Does the positive cache have a deadline never exceeding token `exp`/revoke budget?
23. Do known revoke tombstones override positive caches?
24. Is fencing in place to stop stale active writes after revocation?
25. Is caching partitioned by trusted issuer/recipient/context?
26. Are AS TLS trust failures separated from temporary AS 5xx?
27. Is auto-following untrusted redirects disabled when POSTing tokens to the AS?
28. Is the DPoP/mTLS sender-proof profile enforced on every request?
29. Are DPoP-bound tokens prevented from downgrading to plain Bearer?
30. Does the Client refresh/retry boundedly only on appropriate 401 invalid_token?
31. Does the Client avoid auto-refreshing on 403 insufficient_scope?
32. Does the Client avoid sending refresh tokens as access tokens to the RS?
33. Is single-flight used for refresh token rotation?
34. Do Client business write retries require idempotency?
35. Do M2M Client credential/token acquisition errors have a dedicated policy?
36. Are Spring Bearer filter/entry point/denied handler tested on the exact version?
37. Do raw Bearer + fake AS integration tests exist, rather than only the `opaqueToken()` helper?
38. Do tests cover AS HTTP 200 inactive vs. AS HTTP 401 caller?
39. Do tests verify no principal/no DB side effects on denial?
40. Do tests cover wrong audience/tenant/exp/scopes/DPoP?
41. Do metrics distinguish authentication, authz, and availability?
42. Are metric labels free of tokens/PII/high-cardinality identifiers?
43. Are SLOs defined for expiry, revoke-to-deny, and AS dependency?
44. Do runbooks/owners exist for AS secret rotation, 429/5xx, and client refresh storms?
45. Does a security incident process exist for token leakage/unauthorized acceptance?

## 50. Self-check questions and answers

**1. Why can an AS HTTP 200 lead to an RS HTTP 401?**  
Because an AS HTTP 200 for a successfully processed introspection request can contain `{"active":false}`. The RS rejects the credential and returns 401 Bearer `invalid_token` to the OAuth Client.

**2. Does `active=false` prove the token was revoked by an admin?**  
No. It could be expired, unknown, revoked, or AS policy. Do not infer specific reasons from a Boolean alone.

**3. Does an AS HTTP 401 on introspection prove the user's access token is invalid?**  
No; the RS Client credentials/permissions may be wrong. That is a caller authentication failure.

**4. Can AS HTTP 429/503 be negative-cached as inactive?**  
No. The AS has not provided a token-state result.

**5. An active token with read scope on an API requiring write returns which error?**  
Normally 403 `insufficient_scope` per RFC 6750 for Bearer-protected resources.

**6. Can an active token with the wrong audience for the current RS be used?**  
No. The RS must verify exact intended audience, even if the AS returns active=true.

**7. What should be returned when no Bearer token is sent to a protected API?**  
Usually 401 with a Bearer challenge **without `error`**, per RFC 6750 guidance for missing auth info.

**8. Does an Authorization header violating Bearer grammar mean the AS revoked the token?**  
No. That can be `invalid_request` at the RS request parser, prior to the AS.

**9. Can `HTTP 200 {"active":"true"}` be coerced to active=true?**  
No. RFC 7662 `active` is a Boolean, not a String.

**10. Does RFC 7662 mandate `exp` in every response?**  
No. If caching needs an upper validity bound and the AS omits it without another trusted contract, do not cache indefinitely.

**11. What if token `exp` equals the current time?**  
`now >= exp` must reject.

**12. What if the cache still has 10s left while token `exp` has already passed?**  
Token expiry wins. A cached snapshot must never revive a credential.

**13. The AS already confirmed `active=false`, while the RS still holds an old positive cache?**  
Invalidate/tombstone and deny; do not fall back to the active cache.

**14. Does `token_type_hint=access_token` prove the token is an access token?**  
No, it is only a hint; token kind must be verified per AS/RS contract.

**15. Can a refresh token be sent directly to a Resource Server?**  
No. Refresh tokens are used only at the AS token endpoint under the appropriate OAuth grant.

**16. Can an OIDC ID token replace an API access token if it contains `sub`?**  
No. An ID token is not an OAuth access credential for an RS.

**17. If a DPoP-bound token has a cached active state, must a new proof still be checked?**  
Yes. Sender proof/current request binding must be verified per the DPoP profile.

**18. Should the RS return `invalid_dpop_proof` or `invalid_token`?**  
Per the specific DPoP profile/error condition; do not force every DPoP error into Bearer `invalid_token`.

**19. Why shouldn't every `401` trigger a refresh?**  
It might be a missing header, wrong audience/config, caller auth misclassification, or profile error. Use Bearer challenges and a bounded policy.

**20. Why shouldn't a Client refresh by default after `403 insufficient_scope`?**  
Refreshing the same grant does not expand scopes; authorization/consent/role policy changes are needed.

**21. Why are concurrent refreshes risky?**  
Refresh-token rotation can trigger reuse detection when multiple requests use an old token; use single-flight/atomic state.

**22. Can an AS outage grant temporary access using `permitAll`?**  
No. Fail closed or use verified cached fallback only within an approved absolute TTL and operation policy.

**23. Why doesn't 503 appear automatically when throwing `OAuth2IntrospectionException`?**  
HTTP error mapping depends on framework filter/entry-point/handler and version; custom integration/testing at the right hook is required.

**24. Does a `spring-security-test` `opaqueToken()` test prove AS HTTP 200 inactive leads to RS 401?**  
No. The helper injects an authentication, bypassing HTTP introspection; raw Bearer integration with a fake AS is required.

**25. What is the single most important error-semantics rule?**  
**Label a token invalid only when there is evidence the credential is unacceptable; clearly distinguish insufficient permissions from inability to verify, and fail closed without distorting token-state results.**

## 51. Practical exercises

### 51.1. Exercise A — Distinguish AS HTTP 200 inactive from AS HTTP 401 caller

Create a mock AS:
- For T-expired return `HTTP 200 {"active":false}`.
- For wrong RS secret return AS HTTP 401.

Send both requests through the full Spring Security chain, inspecting the distinct RS public status/challenge and internal reason classes. Assert AS caller 401 **does not** write a negative inactive cache entry.

### 51.2. Exercise B — Missing vs. malformed credentials

Send to a protected API:
- Missing `Authorization`.
- `Authorization: Bearer` missing token.
- Duplicate credential headers.
- Raw token with malformed grammar.

Check responses and Bearer challenges per implementation/RFC, with zero controller side effects.

### 51.3. Exercise C — `invalid_token` vs. `insufficient_scope`

AS returns active=true read scope for token T-read. Call GET read and POST write; GET is permitted when object policy passes, POST gets 403 insufficient_scope. AS active=false for T-expired must get 401 invalid_token, not 403.

### 51.4. Exercise D — Wrong issuer/audience

AS returns active=true yet Billing aud or an iss differing from the trusted AS. Documents RS must reject. Do not broaden scopes or accept the new issuer just to make tests pass.

### 51.5. Exercise E — Token kind confusion

Send a synthetic refresh token/ID token to the API. The AS stub may return a response resembling an active token to catch an RS lacking kind validation; must reject per profile.

### 51.6. Exercise F — Clock and expiry boundary

Use a fake `Clock` to test `now==exp`, `cacheNotAfter`, and skew policies. Assert expired tokens are never accepted even if a positive cache still exists.

### 51.7. Exercise G — Revocation race

Have an old-version in-flight `active=true` return after a new revoke tombstone. Test CAS/version fencing blocks stale positive writes and all RS instances deny within the SLO.

### 51.8. Exercise H — AS HTTP 429/5xx/timeout

Mock AS returning 429, 503, and connect timeout respectively. RS fails closed on cache miss; never negative-caches as `active=false`; bounded retries, no token leakage.

### 51.9. Exercise I — Client single-flight refresh

Simulate 20 parallel 401 invalid_token responses with a rotating refresh-token family. Ensure only one refresh operation occurs, subsequent requests use the new access token only after atomic update, and no infinite retries happen.

### 51.10. Exercise J — 403 missing scope triggers no refresh

Client calls write with a read token. RS returns `403 insufficient_scope`. Assert refresh API call count = 0 and UI transitions to a permission/consent workflow.

### 51.11. Exercise K — DPoP/mTLS binding

AS returns active=true for a sender-bound access token. Test missing proof, wrong `ath`, replayed `jti`, or wrong certificate. RS denies per profile; never falls back to Bearer.

### 51.12. Exercise L — Sanitized challenge/observability

Use a synthetic token containing a unique marker. Scan response headers/body, logs, traces, metrics/Redis keys to ensure the marker never appears; errors still carry correlation IDs and low-cardinality reason classes.

## 52. Common misconceptions

| Misconception | Truth |
|---|---|
| "AS returning 200 means the token is active." | Must read Boolean `active` from trusted JSON. |
| "AS 401 means the user's access token expired." | RS caller secret/permissions may be wrong. |
| "A token hitting AS timeout is invalid_token." | No token-state result yet; fail closed as unavailable. |
| "An active token means the API action is always allowed." | Scope, tenant, object, and sender policies are required. |
| "HTTP 401 means the user lacks a role." | 401 is an authentication challenge; 403 is usually an authorization deny. |
| "HTTP 403 means refreshing the token will fix it." | Does not expand scopes/tenant entitlements. |
| "Missing Bearer token should return error=invalid_token." | Usually challenge without an error code when auth info is absent. |
| "Every malformed header must be sent to AS to check token." | RS can reject `invalid_request` prior to introspection. |
| "`active=false` definitely means revoked by admin." | Internal reason cannot be inferred. |
| "A JWT parser can read every OAuth access token." | Opaque tokens do not necessarily have JWT structure. |
| "`token_type_hint` proves token kind." | A hint does not replace validation. |
| "An OIDC ID token with `sub` can call APIs." | An ID token is not an access token for an RS. |
| "Wrong audience is just missing scope." | Audience is a separate RS/resource boundary. |
| "Cache TTL can reset on AS errors." | Never extend beyond immutable deadline/exp/revoke budget. |
| "Negative-caching 500s reduces AS calls." | 500 is a dependency error, not confirmed inactive. |
| "Deleting the Redis key after revoke is enough." | Stale in-flight active writes can resurrect the token. |
| "Having a circuit breaker keeps auth automatically safe." | A breaker only reduces calls; it never grants principals. |
| "API returns 503 whenever throwing an exception named unavailable." | Requires proper filter/error translation and tests. |
| "Clients should refresh on any 4xx." | Wrong; distinguish 400/401/403. |
| "Retrying refresh multiple times is better." | Can cause retry storms/reuse detection. |
| "A new bearer token grants access to every tenant." | Scope/tenant/object policies must still be checked. |
| "DPoP-bound access tokens can work as plain Bearer." | Dropping proof is a sender-constraint downgrade. |
| "More detailed error descriptions are always better." | Can leak tokens/PII/grant state. |
| "An `opaqueToken()` test proves introspection HTTP status." | A mock principal can bypass real token processing. |
| "Rising invalid_token counts must mean user tokens were revoked." | Could be a malformed Client release, AS caller config, wrong audience, or cache bugs. |

## 53. References and scope limitations

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `WWW-Authenticate`, `invalid_request`, `invalid_token`, `insufficient_scope`, and HTTP response status guidance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS HTTP introspection, Boolean `active`, optional token metadata, authenticated caller, and privacy.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, token endpoint, scopes, and Client/AS/RS roles.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, leakage, sender constraints, and refresh protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): intended resource/audience separation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT validation contrasted with opaque access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication/certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof error/nonce semantics, sender constraints, and replay defenses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): standard HTTP API problem details, supplementary to Bearer challenges where appropriate.
- [Spring Security Reference — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and opaque authentication.
- [Spring Security Reference — Servlet Bearer Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer token processing/challenges.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filters/`SecurityFilterChain`/`ExceptionTranslationFilter`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authority/scope policy.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): Boot auto-configuration and security integration.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): failure handling, login/auth controls.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and policy denial.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive token/PII redaction and security audits.

Code snippets, metric names, TTLs, and availability status mappings are **illustrative models**, not built-in Spring features or mandatory RFC requirements beyond the described scope. Compatibility must be verified with the exact Spring Boot/Security version, AS profile, and OAuth Client before production use.

## 54. Conclusion: invalid tokens must be expressed with accurate semantics

For **opaque OAuth 2.0 access tokens**, the Resource Server must separate four conclusions:

1. **Missing/misformatted token presentation:** the request lacks a credential or Bearer usage is malformed. Use a `401` challenge without an error code when auth info is absent, or `400 invalid_request` for request errors per RFC 6750; never pretend the token is revoked.
2. **Token genuinely unacceptable:** a trusted AS returns `active=false`, or the RS verifies wrong issuer/audience/type/expiry/context. Use Bearer `401 invalid_token` appropriately without disclosing sensitive reasons and without letting cached allows override.
3. **Valid token lacking permissions:** scope, tenant, role, or object policy denies. Use `403 insufficient_scope` when scope is genuinely missing; for tenant/object denials use `403`/safe `404` per security policy.
4. **RS unable to verify token:** RS caller credential errors, AS 429/5xx/timeouts, TLS/protocol failures. **Fail closed**, never fabricate `active=false`, never open permissions. Availability mapping (such as `503`) must be explicitly implemented and tested.

**Accurate error semantics are part of security architecture, not just HTTP formatting.** A well-built application gives Clients clear signals to refresh/authorize/retry sensibly, helps operators separate token errors from AS outages, and consistently protects scopes, audiences, expiration, revocation, caching, and sensitive user data.
