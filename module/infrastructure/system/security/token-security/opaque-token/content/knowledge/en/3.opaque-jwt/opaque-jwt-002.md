# Validation Differences

In OAuth 2.0, the Resource Server receives an **access token** from the client to decide whether to allow an API access request. Two common choices are **opaque access tokens** and **JWT access tokens**. The biggest difference lies in the **source of evidence for verifying the token**:

- **Opaque token:** The Resource Server typically has to query the Authorization Server via **introspection** (RFC 7662), or use a trusted state-lookup mechanism designed by the system.
- **Signed JWT access token (JWS):** The Resource Server can verify the **cryptographic signature and claims** using trusted keys directly at the API; it usually does not need to call the Authorization Server on every request.

This difference affects latency, fault tolerance, scope, audience, expiration, revocation, and caching. However, with both, **a validated token does not mean the client is allowed to perform every operation**: the Resource Server must also check permissions on the specific data object.

> **Scope limitation:** JWT is a data format under RFC 7519 that can be signed (JWS), encrypted (JWE), or nested. This lesson compares **opaque access tokens** with **signed JWS JWT access tokens** — the form commonly used when the Resource Server verifies locally. If encrypted JWTs are used, an appropriate decryption/cryptographic verification step is required.

## 1. Understanding validation and authorization properly

Example call received by the Orders API:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
```

The Resource Server needs to handle **two layers of checks**.

**Token validation** answers: was the token issued by a trusted system? Is it still valid? Is it intended for the Orders API (**audience**)? Is it expired, not yet valid, or revoked? Which **subject**, **client**, and **scope** does the token represent? Are the signature, algorithm, and signing key valid if it is a JWT?

**Request authorization** answers: does the scope include `orders.read`? Is the subject allowed to view the specific order `ord-123`? Do the tenant, organization, ACL, ownership relationship, and business policy allow it?

Even with `active: true` (opaque) or a valid signature (JWT), the request must still be rejected if the **audience is wrong**, **scope is missing**, or **permission on the order is lacking**.

## 2. How is an opaque token validated?

An opaque token is a string whose format **clients and Resource Servers cannot rely on to read granted permissions themselves**:

```text
opq_7b2e9C4vQmL0n9...random...
```

This string may be a random identifier referencing a record at the Authorization Server or have a secret structure managed by the issuer. **Do not guess claims by Base64-decoding or slicing the string.** Whether the token has a special prefix, dots, or a JWT-like structure does not determine validity.

### 2.1. Introspection: querying the authoritative source

When the Resource Server and Authorization Server are separate components, OAuth 2.0 Token Introspection (RFC 7662) provides a standard interface to query token status and metadata.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>AS: POST /introspect (RS xác thực với AS)
    AS->>AS: Kiểm tra token và chính sách
    AS-->>RS: active + metadata khi được phép
    RS->>RS: Kiểm tra aud/scope/quyền đối tượng
    alt Thỏa tất cả điều kiện
        RS-->>C: 200 OK
    else Không thỏa
        RS-->>C: 401 / 403 / lỗi theo chính sách
    end
```

The Resource Server sends the token to a preconfigured endpoint over HTTPS; this endpoint must authenticate and authorize the caller according to Authorization Server policy:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <credentials-of-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7b2e9C4vQmL0n9...random...
```

Example response:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

According to RFC 7662, the **`active` field is required** in a successful introspection response. Other fields such as `sub`, `aud`, `exp`, and `scope` depend on configuration and the integration contract; it must not be assumed that they are always returned.

- **`active: true`:** The Authorization Server confirms the token is active in the inspected context. This is **not yet** a decision to allow every API call.
- **`aud`:** The token must be intended for the Orders API, not just any API of the same system.
- **`scope`:** The API must check for `orders.read` when reading an order.
- **`sub` and `client_id`:** Identify the subject/client context to apply authorization.
- **`exp`:** Expiration time as a Unix timestamp in **seconds**; if present, both time constraints and cache policy must account for it.

Invalid, inactive, or unauthorized-to-disclose tokens typically produce:

```json
{"active": false}
```

One should not guess a specific reason from `active: false`: the token may be expired, revoked, nonexistent, or invalid in the caller's context. **HTTP 200 from introspection does not mean the token is valid**; the `active` field must be checked.

If the system requires a piece of metadata for authorization, but the introspection response lacks it and there is no trusted alternative source, **it must deny**, not infer “allowed”.

### 2.2. Does opaque require introspection?

**Not required in every architecture.** A Resource Server may have a trusted internal token state lookup mechanism; or an API Gateway may verify and forward trusted context over a controlled protocol. However, **one cannot look solely at an opaque token string and prove it is still valid**. Whether implemented with HTTP introspection or a custom mechanism, there must be a trusted state-confirmation source and a protected transport/context.

## 3. How is a JWT access token validated?

A JWT access token signed using JWS compact typically has the form:

```text
base64url(header).base64url(payload).base64url(signature)
```

Illustrative header:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "key-2026-12"
}
```

Illustrative payload:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "token-id-example-001"
}
```

The examples above **are not genuinely signed JWTs**. `typ: at+jwt` is the type commonly used in the RFC 9068 JWT access token profile; that RFC also specifies claim/profile rules that the Resource Server must follow if the system adopts it.

**Warning:** Base64URL decoding only reads data; **it does not prove integrity**. Anyone can craft a JSON payload with scope `admin`; the API must only trust the payload after verifying the signature and relevant conditions.

### 3.1. Local verification flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API / Resource Server
    participant AS as Authorization Server / JWKS
    C->>RS: GET /orders/ord-123 + Bearer signed JWT
    RS->>RS: Parse header/payload dưới dạng chưa tin cậy
    opt Chưa có public key phù hợp
        RS->>AS: Lấy JWKS từ endpoint đã cấu hình
        AS-->>RS: Public keys
    end
    RS->>RS: Verify JWS signature
    RS->>RS: Validate typ/iss/aud/exp/nbf/profile
    RS->>RS: Validate scope + quyền trên ord-123
    RS-->>C: 200 OK hoặc lỗi phù hợp
```

Required steps:

1. **Identify trusted token type and issuer.** The API must know which JWT access tokens it accepts and under which profile. Do not accept a token merely because it has three dot-separated segments.
2. **Parse with bounds and do not trust initial data.** Control size, structure, and claim complexity.
3. **Allow only the right algorithms and key sources.** Configure an accepted `alg` list (e.g., RS256 when the system uses RSA). `kid` is only a hint to look up a key **within the trusted key set**, not proof to trust another key source.
4. **Verify the JWS signature with the appropriate key.** Keys are usually fetched from the issuer's **configured JWKS URL**, optionally cached; keys must be bound to the proper issuer/algorithm.
5. **Validate required claims.** Match `iss` exactly, the API's `aud`, `exp`, `nbf` if present, `iat`, and profile-required conditions. Allow a small bounded clock skew if specified by policy.
6. **Validate token type/profile.** Do not use an OpenID Connect ID token as an access token; if applying RFC 9068, check `typ` and that profile's rule set.
7. **Validate access permissions.** Scope must be sufficient, then check subject/client/tenant and permissions on the API object.

### 3.2. Claims that must be understood accurately

| Claim / property | Check to perform | Consequence if skipped |
| --- | --- | --- |
| **JWS signature** | Verify with trusted key and algorithm | Trusting a tampered payload |
| **`iss`** | Match the configured issuer exactly | Trusting tokens from an unknown issuer |
| **`aud`** | Contains the audience of the **exact API** | Tokens for another API used cross-service |
| **`exp`** | Not yet expired | Using an expired token |
| **`nbf`** | If present, the token's effective time has been reached | Using a token too early |
| **`iat`** | Check per profile, token-age/time-skew rules | Accepting anomalous time metadata |
| **`typ`** | Matches required access token type | Confusing ID tokens or other JWT types |
| **`scope`** | Sufficient permissions for the operation | Accepting out-of-scope permissions |
| **`sub` / `client_id`** | Interpret per OAuth flow, check resource permissions | Misidentifying user/client |

Per RFC 7519, `aud` can be a **string** or an **array of strings**. Do not check audience using URL prefixes or vague substring `contains` matching. `sub` in a Client Credentials flow may represent a client, which does not mean every token represents a logged-in user.

**A JWT's signature can be verified offline, yet it cannot infer the latest permission state** from the signed payload alone. For example, a user loses permission on an order after the token was issued; the API must still enforce the current policy where needed.

### 3.3. Common crypto and trust mistakes

- Accepting `alg: none`, or only calling a “decode JWT” function and trusting the claims.
- Letting the token choose an arbitrary algorithm, leading to confusion between asymmetric keys and HMAC keys.
- Automatically fetching keys from `jku`/`x5u` or a URL taken from the token without binding to trust configuration.
- Skipping verification or trusting a key not belonging to the issuer when a `kid` is not found.
- Failing to check `iss`, `aud`, and token type even when the signature is valid.

Use a trusted JWT library and server-side configuration for **issuer, algorithm, JWKS URL, profile, and audience**. Follow JWT Best Current Practices (RFC 8725); do not build signature verification algorithms yourself.

## 4. Direct comparison

| Criterion | Opaque access token | Signed JWT access token (JWS) |
| --- | --- | --- |
| **Verification basis** | Introspection result or trusted state lookup | Cryptographic signature and verified claims |
| **Obtaining token info** | Metadata returned by AS/authoritative source | Claims protected inside the token |
| **Calling AS on every request** | Usually needed if not cached | Usually not needed if trusted keys are available |
| **Revocation status updates** | Seen on fresh introspection, delayed if cached | Not automatically known via signature/`exp` verification alone |
| **Audience and scope checks** | From metadata or other trusted rules | From verified claims |
| **Expiration check** | AS reflects via `active`; may include `exp` | RS checks `exp` and time claims |
| **Normal latency** | Has lookup cost (unless cached) | Mostly local verification |
| **Availability** | Depends on introspection/state service | Depends on trusted key set; JWKS can be cached |
| **Error risks** | Ignoring `active`, trusting expired cache, missing metadata | Skipping signature, issuer, audience, algorithm, token type |
| **Information visible in token** | No public claims by contract | JWS payload is readable, though signed |
| **Early revocation** | Usually favorable when state is centralized | Requires extra mechanisms like denylist/introspection/events |

It is impossible to rank “absolute security” based solely on token type. Both require TLS, Bearer token protection, least privilege, expiration, revocation policy, and object access checks.

## 5. Two policy-equivalent validation patterns

Suppose both token types must satisfy **audience** `https://api.orders.example`, scope `orders.read`, and read permission on order `ord-123`.

### 5.1. Opaque token: query state first

```text
function validateOpaque(token, orderId):
    if token missing or malformed: reject 401

    result = introspectSecurelyOrReadValidCache(token)
    if result unavailable: deny; do not assume valid
    if result.active is not exactly true: reject 401

    if audience cannot be confirmed for Orders API: reject 401
    if subject or scope metadata required but unavailable: reject 401

    if "orders.read" not in result.scope: reject 403
    if not canReadOrder(result.sub, result.client_id, orderId):
        reject per resource access policy

    allow
```

**Do not confuse an introspection HTTP 200 with `active: true`.** If the response lacks decisive information, the API must fail closed or use an equivalent pre-designed verification source.

### 5.2. JWT: verify then check claims

```text
function validateJwt(token, orderId):
    if token missing, malformed or too large: reject 401

    if header.alg or header.typ violates configured profile: reject 401
    key = selectKeyFromTrustedIssuerJwks(header.kid)
    if key unavailable: deny; never skip signature check

    claims = verifyJws(token, key, allowedAlgorithms)
    if signature invalid: reject 401

    if claims.iss != configuredIssuer: reject 401
    if configuredOrdersAudience not in claims.aud: reject 401
    if exp expired or nbf not yet valid: reject 401
    if required claim/profile checks fail: reject 401

    if "orders.read" not in claims.scope: reject 403
    if not canReadOrder(claims.sub, claims.client_id, orderId):
        reject per resource access policy

    allow
```

This is **pseudocode expressing check ordering**. Real code requires a dedicated JWT library and detailed profile configuration; do not write the crypto yourself.

With Bearer per RFC 6750, missing/invalid/expired tokens typically lead to **401 Unauthorized** with `WWW-Authenticate: Bearer`; authenticated tokens lacking scope typically yield **403 Forbidden** with `insufficient_scope`. When rejecting due to record-level permissions, the API may use 403 or 404 if policy requires hiding the resource's existence. When the verification system is temporarily unavailable, an appropriate service error may be returned, **without granting access**.

## 6. Differences when a token is revoked

**Expiration (`exp`)** is a predetermined point in time when the token stops being usable. **Revocation** is the act of invalidating a token before expiration, for instance when a user withdraws consent, an account is locked, or an administrator handles an incident.

### 6.1. Opaque token: fresh checks can see early revocation

If the Authorization Server marks the token inactive, a new introspection will return `active: false` (or an equivalent disallowing result). This supports centralized state control.

However, if the Resource Server has cached `active: true` for 60 seconds, a token revoked immediately afterward **may still be accepted until the cache expires**. Making revocation take effect faster requires reducing the TTL, bypassing cache for sensitive operations, or proactive invalidation.

### 6.2. JWT: a valid signature does not indicate revocation status

A properly signed, unexpired JWT can still pass offline verification **even if the grant has been revoked at the Authorization Server**. Additional strategies include:

- **Short-lived access tokens** to limit the window of risk.
- **Denylist** by `jti` or session ID, with a lookup mechanism at the Resource Server.
- **Token introspection for JWT** if supported by the Authorization Server and the API needs current state.
- **Revocation events / policy versions / permission changes** with a consistent synchronization mechanism.
- **Re-evaluating resource permissions** at the API on every request or according to a defined policy.

JWTs **can still be revoked** if appropriate additional mechanisms are implemented. The point is that **verifying the signature and `exp` alone cannot check early revocation**.

## 7. Caching and fault tolerance

### 7.1. Introspection caching for opaque tokens

Direct introspection for every request increases Authorization Server load and latency. Caching responses reduces load but creates a **delay window where revoked tokens are accepted**.

Some principles:

1. Only cache results from a trusted source. The cache key may use a **hash of the token** along with the issuer/resource server namespace; avoid writing raw Bearer tokens to logs/metrics.
2. Use a short TTL matching revocation requirements; if `exp` is present, **do not keep the cache beyond token expiration**.
3. Common bounding formula: `TTL = max(0, min(maxCacheTTL, exp - now))` (with clock skew accounted for). If metadata lacks `exp`, a finite maximum TTL must still be set.
4. Introspection metadata may depend on caller context; do not reuse Resource Server A's result for Resource Server B unless proven safe.
5. When the AS times out, **unexpired** cache may be used if policy permits. Expired cache or a token never previously verified is **insufficient to grant access**.
6. Particularly sensitive operations may require fresh introspection or proactive cache eviction to meet revocation goals.

Example: If a token has 20 seconds left before expiring, while `maxCacheTTL` is set to 60 seconds, the entry must not remain “valid” beyond those 20 seconds.

### 7.2. JWKS caching for JWT

JWS JWTs allow the Resource Server to cache **public keys** of trusted issuers, typically via a configured JWKS endpoint:

- Only load keys from trusted sources; do not read arbitrary key-loading URLs in the token header.
- `kid` helps select a key from the trusted key set. An unknown `kid` **must not** result in accepting the token without verification.
- Prepare for **key rotation**: new keys, old keys still having unexpired tokens, and compromised keys that must cease being trusted.
- Rate-limit retries and JWKS refreshes to prevent attackers from crafting many tokens with random `kid` values to force the API to repeatedly call the endpoint.
- When JWKS fails but the API has an old key **still permitted by policy to be trusted**, it may continue verifying tokens using that key. If no suitable key exists, reject.

**Caching public keys is not caching authorization decisions.** On each request, the Resource Server still needs to check the signature, expiration, audience, scope, and corresponding resource permissions.

### 7.3. Failure scenario table

| Scenario | Opaque token | Signed JWT |
| --- | --- | --- |
| AS introspection timeout | Only use unexpired cache if policy allows; otherwise reject | Does not affect normal offline validation |
| AS down, token never checked before | No evidence of valid token: reject | Can verify if trusted key is already cached |
| JWKS endpoint error | Usually does not impact introspection | Can use cached key still trusted; missing key must reject |
| Issuer rotates to a new key | AS usually handles internally before returning metadata | May need to fetch new JWKS and handle unknown `kid` |
| Token revoked right after caching | May be accepted until TTL expires | May be accepted until `exp` if only verifying offline |

Set timeouts, retry limits, circuit breakers, clock synchronization, and error-rate monitoring. **Fail closed** means that when a required condition cannot be verified, the system does not allow by default. This does not mandate that every dependency error return 401; depending on the cause, an appropriate service error may be returned while still not granting access.

## 8. Example: valid token but wrong audience

The Authorization Server issues a token marked as active:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.billing.example",
  "sub": "user-42"
}
```

The Orders API **must reject** because the token is intended for the **Billing API**, even though `active: true` and `orders.read` is present. If the same fields appear in a JWT with a valid signature, the conclusion is identical: **a valid signature does not replace audience checking**.

Another scenario: a token has the right audience, scope, and expiration, but `user-42` is only allowed to read `ord-123` while the request asks to read `ord-999`. The API must still check data permissions and reject `ord-999`. Scope limits the type of operation; **it does not grant permission on every record by default**.

## 9. Testing validation to avoid oversights

| Input | Correct result | Applies to |
| --- | --- | --- |
| Missing or malformed token | Reject | Both |
| Introspection returns HTTP 200 but `active: false` | Reject | Opaque |
| Introspection missing `active` | Reject | Opaque |
| Introspection timeout, no valid cache | Do not grant access | Opaque |
| JWT payload altered while keeping old signature | Reject | JWT |
| JWT `alg` outside allowlist or untrusted `kid` | Reject | JWT |
| JWT valid signature but wrong `iss` | Reject | JWT |
| JWT valid signature but `exp` passed | Reject | JWT |
| Valid token but `aud` of another API | Reject | Both |
| Valid token but missing `orders.read` | Reject read operation | Both |
| Valid token but lacking permission on record | Reject | Both |
| Token revoked while introspection cache is still valid | Measure revocation latency against TTL/policy | Opaque |
| JWT revoked at AS when RS only verifies offline | May continue passing local validation until `exp`; needs extra revocation mechanism | JWT |

Beyond pass/fail results, the system should measure **p95/p99 validation latency**, introspection counts, Authorization Server dependency errors, key synchronization speed, and **time from revocation until the Resource Server rejects the token**. These metrics clearly show the operational cost of each validation approach.

## 10. When to choose which mechanism?

**Opaque tokens with introspection** fit when centralized state is needed, revocation is frequent, limiting metadata exposure in the token string is desired, and the team accepts designing caching, timeouts, and Authorization Server fault tolerance.

**Signed JWT access tokens** fit when many Resource Servers need fast local verification, good public key/JWKS management processes exist, and short lifetimes can be accepted or an early-revocation mechanism has been designed.

The two mechanisms **can be combined**: an API verifies JWTs offline but additionally introspects for sensitive operations; or uses opaque tokens with internal state lookup instead of over-the-network HTTP calls. What matters is not “what the string looks like” but **what trusted source the API has to verify the token and permission state at request processing time**.

### Security contract to align between AS and RS

1. Access token type and profile, clearly distinguishing **access token** from **ID token**.
2. Trusted issuer, exact audience of each API, scopes, and how they map to business permissions.
3. Validation method: introspection endpoint + RS authentication + required metadata, or signing algorithms + JWKS + claim/profile checks.
4. Token lifetime, clock skew, revocation strategy, revocation effectivity SLA, and cache TTL.
5. Behavior on AS/JWKS failure: timeouts, retry limits, policy-compliant cache fallback, and fail-closed rules.
6. Incident monitoring, key rotation, rejection reasons; **never log raw Bearer tokens** in logs, URLs, or tracing.

With **opaque tokens**, validation typically relies on **authoritative looked-up state**. With **signed JWTs**, validation typically relies on **signatures and claims verified at the Resource Server**. Whichever is chosen, checking **audience, scope, expiration, and resource permissions** remains mandatory for designing a secure access token authentication system.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth 2.0 roles and flows.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer tokens, `invalid_token` and `insufficient_scope` errors.
- **RFC 7519 — JSON Web Token (JWT):** structure and claims.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata, and protecting the introspection endpoint.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT verification, algorithms, key sources, and token type confusion.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile rules.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security requirements.
