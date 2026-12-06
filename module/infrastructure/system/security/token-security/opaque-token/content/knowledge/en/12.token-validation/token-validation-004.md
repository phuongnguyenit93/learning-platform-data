# Checking Expiration Time

**Chapter:** Token validation  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, an **access token may only be used within the time window permitted by the Authorization Server (AS)**. An opaque access token is a string that does not expose decodable metadata such as issuance or expiration timestamps. Therefore, a **Resource Server (RS)** must not infer expiration from the shape of the token string; typically it queries the AS via **token introspection (RFC 7662)** to learn whether the token is still active and, when provided, the relevant timestamps.

**Checking expiration time** is one part of token verification, not a complete authorization decision. A token may be unexpired yet already revoked, have the wrong audience, lack scope, or no longer match permissions on a specific resource. Conversely, an introspection response with `active: true` that contains a past `exp` must be treated cautiously by the RS as an inconsistent result, **not automatically granting access**.

This lesson focuses on `exp`, `nbf`, `iat`, `expires_in`, clocks, cache lifetime calculation, revocation, fault tolerance, and edge cases when implementing **opaque access token** verification.

## 1. Why must tokens have an expiration time?

Suppose `orders-web` receives an opaque access token and uses it to call `orders-api`. If the access token is a **bearer token**, anyone obtaining a valid token can try to use it within the granted scope. Limiting the lifetime reduces the window during which a leaked token can be abused.

Expiration supports several goals:

- **Limiting exposure risk**: expired tokens cannot continue to be used just because an attacker knows the string.
- **Forcing re-evaluation of authorization conditions** on the next token issuance, depending on grant and AS policy.
- **Session control and operational policy**: shorter lifetimes can be used for sensitive permissions or high-risk environments.
- **Bounding cache lifecycle**: the RS must not continue using an introspection decision past the token's expiration time.

However, expiration **does not replace revocation**. If a token is stolen with 10 minutes left, the holder can still try using it during that window unless other controls exist (e.g., revocation or sender-constrained tokens).

### Related entities

| Component | Responsibility regarding expiration |
|---|---|
| **Authorization Server** | Decides lifetime at issuance; manages expiration timestamp, revocation status, and introspection results. |
| **OAuth Client** | Tracks `expires_in` from token responses to schedule usage/refresh; does not extend token validity itself. |
| **Resource Server** | Verifies token status and time/authorization constraints on incoming requests; rejects tokens no longer valid. |
| **Token state store** | Stores or looks up status, `expires_at`, and other metadata under AS control. |

## 2. Distinguishing `exp`, `nbf`, `iat`, and `expires_in`

Four field names frequently appear around time handling but have different semantics:

| Field | Where commonly seen? | Meaning |
|---|---|---|
| **`exp`** | Introspection response or JWT claims. | **Absolute expiration timestamp**, expressed in Unix epoch seconds per RFC 7662. |
| **`nbf`** | Introspection response or JWT claims. | **Not before**: the token is not yet valid before this timestamp, if the AS uses that constraint. |
| **`iat`** | Introspection response or JWT claims. | **Issued at**: time the token was issued. Does not replace `exp`. |
| **`expires_in`** | OAuth 2.0 token endpoint response. | **Validity duration in seconds** in the token issuance response; helps the Client estimate when to refresh. |

In **RFC 7662**, `active` is the required field of a valid introspection response; `exp`, `iat`, `nbf`, and other metadata are **optional**. Thus, the RS cannot assume every AS returns `exp` just because a token is active. The RS must have a **clear security contract** on which fields are required for each API.

### Example: absolute timestamps vs. duration

The AS issues an access token with an illustrative TTL of **600 seconds**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in: 600` means **600 seconds**, not a Unix epoch timestamp. The AS may store `issued_at` and `expires_at` in its state store. When the RS introspects the token, the AS may return epoch-formatted timing metadata:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893455400,
  "nbf": 1893455400,
  "exp": 1893456000
}
```

In the example, `exp - iat = 600` seconds. The epoch values are chosen to **illustrate the calculation**, not to represent an active token at the time of reading. In real systems, `expires_in` and absolute timestamps may be rounded or subject to network latency; the Client should not infer an exact introspection record from the token response.

**Note:** `iat` describes when the token was created, **not necessarily when validity starts** in every contract. If the AS uses `nbf`, `nbf` must be checked per policy. `exp` defines when validity ends, not a suggestion for the RS to extend the token further.

## 3. How does the AS determine whether a token is still unexpired?

With opaque tokens, the AS typically stores timing metadata separately from the token string. A conceptual record:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_DEMO",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": "2030-01-01T00:10:00Z",
  "not_before": "2030-01-01T00:10:00Z",
  "expires_at": "2030-01-01T00:20:00Z",
  "revoked": false
}
```

This is an **illustrative internal schema**, not a mandatory OAuth 2.0 format. An implementation may use SQL, a key-value store, or another authoritative data source. Tokens should be generated with a CSPRNG of sufficient entropy; storing a lookup digest rather than the raw token can help reduce the risk of bearer token exposure from the data store.

### Time checks at the AS

With properly managed server clocks, the conceptual condition is:

```text
now = trusted_AS_clock_utc()

time_valid =
    (not_before is absent or now >= not_before)
    and now < expires_at

active =
    token_exists
    and not_revoked
    and grant_or_account_policy_allows_token
    and time_valid
```

When `now == expires_at`, the token is **expired**; there is no default grace period after `exp`. If the AS chooses to apply clock-skew tolerance in a specific design, that tolerance must be **bounded and transparently governed by policy**, never making a token valid indefinitely.

The `active` condition also depends on how the AS is implemented. Some systems revoke tokens when an account is locked; others apply policy changes only when issuing new tokens. Do not assume that every logout or role change automatically turns all tokens into `active: false`.

## 4. Resource Server flow for checking expiration via introspection

The RS cannot read `exp` directly from an opaque token. It receives the bearer token, calls the AS, and decides based on a **trusted response** and API policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders với Bearer opaque token
    RS->>RS: Tìm cache introspection còn hợp lệ nếu được phép
    alt Không có kết quả cache hợp lệ
        RS->>AS: POST /introspect qua HTTPS, xác thực RS
        AS->>S: Tra token, thời hạn và trạng thái thu hồi
        S-->>AS: Metadata token
        AS-->>RS: active, exp, nbf, scope, aud...
    end
    RS->>RS: Kiểm active, thời gian và dữ liệu bắt buộc
    alt Token còn hiệu lực, audience/scope/quyền phù hợp
        RS-->>C: 200 OK
    else Token inactive, hết hạn hoặc không đủ quyền
        RS-->>C: 401 hoặc 403 theo nguyên nhân
    else AS lỗi, kết quả không đáng tin
        RS-->>C: Không cấp quyền, có thể 503
    end
```

The RS sends a request to the AS-configured introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_TOKEN&token_type_hint=access_token
```

The request uses `application/x-www-form-urlencoded` with the required parameter `token`; `token_type_hint` is an optional hint. The RS must be authenticated/authorized by the AS to introspect. Credential strings in the example are placeholders only. Do not take the introspection address from Client input, as that can cause issuer confusion or create an SSRF path.

### Case A: Token unexpired

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "nbf": 1893455400,
  "exp": 1893456000
}
```

If the time the RS checks is **before** `exp` and **not before** `nbf`, the token passes the local time check. The RS still verifies exact audience, scope, token type if needed, sender binding, and permissions per order. **`active: true` does not mean every endpoint is allowed**.

### Case B: Token expired or revoked

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

HTTP 200 only confirms the AS processed the introspection query. **`active: false` means the token is not accepted**; the RS usually rejects the Bearer token with HTTP 401. The AS does not need to disclose whether the token expired or was revoked, avoiding sensitive information leakage.

### Case C: `active: true` yet `exp` has passed

A response with `active: true` where `exp` is less than or equal to the check time (per clock/policy limits) is a **contradiction between status and expiration metadata**.

The RS **should not allow access** and ignore `exp`. This may indicate a clock, cache, AS data, or integration contract bug; it must be monitored and investigated. If policy requires `exp`, a wrong type or missing field must also prevent the RS from granting access based on guesswork.

### Case D: `active: true` without `exp`

Because `exp` is **optional under RFC 7662**, this is not automatically a non-compliant response. There are two clear design choices:

- **RS/AS contract requires `exp`:** treat absence as a contract error; do not authorize and emit a configuration alert.
- **RS trusts AS-evaluated active status and contract does not require `exp`:** may use the online result for the current request if other constraints hold; **do not infer an infinite cache TTL** when no expiration timestamp exists.

Never treat a missing `exp` as meaning the token never expires.

## 5. Expiration-checking algorithm at the Resource Server

The RS needs to distinguish **two time layers**:

1. **Token validity window** per AS (e.g., `active`, `exp`, `nbf`).
2. **Remaining usable lifetime of a cached introspection result** per AS/RS policy.

Expiration checking can follow this order:

1. Receive a syntactically valid bearer token from the `Authorization` header; do not take tokens from ambiguous sources.
2. Call introspection or retrieve a **cache result still within TTL and allowed to be cached**.
3. Accept only responses with `active` strictly boolean `true` from a trusted AS.
4. If `exp` is present, verify **finite numeric type, proper format, and bounds**; reject when the token has reached or passed expiration per policy.
5. If `nbf` is present, disallow using the token before the permitted time.
6. If `exp` is required by contract and is missing, mistyped, or untrusted, do not authorize.
7. Independently verify audience, scope, and resource permissions; only then process the request.

### Illustrative TypeScript for time claim checking

```typescript
type TimeClaims = {
  active?: unknown;
  exp?: unknown;
  nbf?: unknown;
  iat?: unknown;
};

type TimeDecision =
  | { ok: true; expiresAt?: number }
  | { ok: false; reason: string };

function isEpochSeconds(value: unknown): value is number {
  return typeof value === "number"
    && Number.isSafeInteger(value)
    && value >= 0;
}

function checkTimeClaims(
  claims: TimeClaims,
  nowSeconds: number,
  requireExp: boolean
): TimeDecision {
  if (claims.active !== true) {
    return { ok: false, reason: "inactive" };
  }

  if (claims.exp !== undefined) {
    if (!isEpochSeconds(claims.exp)) {
      return { ok: false, reason: "invalid_exp" };
    }
    if (nowSeconds >= claims.exp) {
      return { ok: false, reason: "expired" };
    }
  } else if (requireExp) {
    return { ok: false, reason: "missing_exp" };
  }

  if (claims.nbf !== undefined) {
    if (!isEpochSeconds(claims.nbf)) {
      return { ok: false, reason: "invalid_nbf" };
    }
    if (nowSeconds < claims.nbf) {
      return { ok: false, reason: "not_yet_valid" };
    }
  }

  if (claims.iat !== undefined &&
      !isEpochSeconds(claims.iat)) {
    return { ok: false, reason: "invalid_iat" };
  }

  return {
    ok: true,
    ...(claims.exp !== undefined ? { expiresAt: claims.exp as number } : {})
  };
}

// Dùng đồng hồ UTC ở server, epoch giây.
const nowSeconds = Math.floor(Date.now() / 1000);
const decision = checkTimeClaims(
  { active: true, nbf: 1893455400, exp: 1893456000 },
  nowSeconds,
  true
);
```

**Limitations of the example:** the function only checks time claims of an **already verified introspection response**; it does not call the AS, parse full JSON/HTTP, check audience/scope/issuer, or verify sender-constraining. Epoch values in the example may already be in the past or still in the future depending on when executed; do not use them as invariant "must succeed" test data.

Decisions `inactive`, `expired`, or `not_yet_valid` all lead to **denying access**, while messages to the Client should avoid leaking token metadata. In production, time fields may need extra policy checks for unreasonably distant bounds and clock-skew protection.

## 6. Clocks, time units, and clock skew

Expiration bugs frequently stem from **unsynchronized clocks or unit mismatches**.

### Unix epoch seconds vs. milliseconds

In introspection, `exp` and `nbf` are expressed in Unix epoch time **in seconds**. Many languages provide system clocks **in milliseconds**.

```typescript
// JavaScript Date.now() trả về milliseconds.
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

// ĐÚNG: so sánh hai giá trị cùng đơn vị.
const expired = nowSeconds >= introspection.exp;

// SAI: so milliseconds với exp tính bằng giây.
// const expired = Date.now() >= introspection.exp;
```

Do not interpret `exp: 600` as "600 seconds from now": that is the kind of value `expires_in` represents, whereas `exp` is an **absolute timestamp**.

### AS and RS clocks can drift apart

The AS may issue and introspect using its own clock, while the RS uses its machine clock to additionally check `exp`. If the RS runs a few seconds fast, it may reject tokens early; if it runs slow, it may accept a token already expired according to the AS if time checks are mishandled.

Proper design:

- **Synchronize node clocks** via managed time infrastructure and monitor drift.
- **Choose a bounded skew tolerance policy** if needed, documenting its impact on the validity window. Never use clock skew as a way to extend tokens indefinitely.
- **Be conservative at the expiration boundary** when risk is high; rejecting a few seconds early can prevent post-expiration acceptance, trading off user experience.
- **Monitor contradictions** such as the AS reporting `active: true` while `exp` has passed according to the RS clock; distinguish clock bugs, data bugs, and cache bugs.

Within the check mechanism in this lesson, the conservative choice is **`now >= exp` → reject**. If tolerance is implemented, risks must be assessed and behavior aligned between AS and RS; do not arbitrarily add large tolerances in middleware just to reduce errors.

### Wall-clock time vs. monotonic clocks

To compare against absolute Unix timestamps, the RS needs a **trusted UTC wall-clock**. To measure **elapsed durations** for cache TTLs/timeouts, a **monotonic** clock avoids impact when the system clock is adjusted. Do not replace `Date.now()` with a monotonic clock and compare directly against Unix epoch; they have **different origins**.

## 7. Introspection cache must not outlive the token

The RS can cache introspection responses to reduce latency and AS load. However, if a token expires in 15 seconds and the RS caches `active: true` for 60 seconds, the RS risks using stale results past token expiration.

Here is the key rule:

> **Positive cache TTL must not exceed the token's remaining lifetime, and must respect AS cache directives.**

With a valid `exp` and AS permission to cache:

```text
remaining = max(0, exp - now)
effective_cache_ttl = min(
    local_cache_policy_ttl,
    AS_permitted_cache_ttl,
    remaining
)

if response_has_cache_control_no_store:
    do_not_cache()
```

Here `AS_permitted_cache_ttl` is the effective limit if provided by the AS or allowed by policy; it is **not a required field in RFC 7662**. If the AS does not return `exp`, the RS needs a finite TTL and an authoritative contract or direct lookup; never default to indefinite caching.

### Example TTL calculation at a point in time

Suppose the RS introspects at `now = 1893455940`, receiving:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

The token has `1893456000 - 1893455940 = 60` seconds left. If cache policy max is 30 seconds and the AS allows caching, the **maximum effective TTL is 30 seconds**. If cache policy is 90 seconds, the maximum effective TTL is **only 60 seconds**, before subtracting a safety margin for latency and clock skew.

Near `exp`, the RS may apply a safety margin:

```text
effective_cache_ttl = max(
    0,
    min(local_policy_ttl, AS_permitted_ttl, exp - now)
    - safety_margin_seconds
)
```

A safety margin **reduces** cache duration rather than extending the time granted by the AS. Once an `active: true` result expires from cache, the RS must re-introspect or deny when unable to verify.

### Revocation occurs before `exp`

A token can be revoked right after the RS caches `active: true`. If the RS caches for 20 seconds, revocation may not take effect immediately for requests during this window unless reliable invalidation exists.

Therefore, **introspection cache TTL is bounded not only by `exp` but also by revocation latency targets**. Sensitive APIs may need ultra-short caches, per-request introspection, or cache-invalidation events. Each option affects latency, AS traffic, and fault tolerance.

### Re-check expiration even on cache hit

Even if a cache entry has not yet been evicted due to TTL bugs, middleware should **check time conditions every time a cached result is used**. This is an extra defense layer, not a replacement for TTL management.

Cache keys should not contain raw tokens in logs/metrics; an HMAC/digest keyed with issuer, tenant, and RS context can be used per design. Introspection results must also only be disclosed to authorized RSs, avoiding metadata sharing across trust boundaries.

## 8. When introspection results or clocks are untrusted

Certain failures can cause confusion between "token expired" and "unable to verify token":

| Situation | Available evidence | Appropriate RS behavior |
|---|---|---|
| AS returns HTTP 200 + `active: false`. | AS concludes token is inactive. | Reject token, usually 401. |
| AS returns `active: true`, `exp` already passed. | Conflicting expiration metadata or token expired per RS. | Do not authorize; monitor data/clock bug. |
| AS returns `active: true`, `exp` in future and constraints valid. | Evidence that token is active at verification time. | Continue checking audience/scope/business permissions. |
| `exp` is a string like `"1893456000"`, but contract requires number. | Wrong data type. | Do not silently coerce to grant access. |
| Missing `exp`, yet API requires this field. | Missing mandatory metadata per contract. | Do not authorize; alert integration error. |
| AS returns HTTP 401/403 at introspection endpoint. | RS authentication or query authorization may be misconfigured. | Do not authorize; fix RS–AS configuration. |
| AS returns 5xx, times out, or invalid JSON. | No fresh trusted status evidence. | Fail closed; can return dependency error 503. |
| Valid cache within TTL and before `exp`. | Previously verified evidence within permitted window. | Use only per AS/RS policy; still check other permissions. |
| Cache TTL expired or `exp` passed. | No sufficiently fresh evidence remains. | Do not extend cache indefinitely to stay up. |

**Fail closed** means not authorizing when valid evidence is missing; it does not mean every error must return 401. When the AS cannot be reached, **503 Service Unavailable** may be more appropriate because it is not yet known whether the Client has a bad token.

Operational safeguards should include timeouts, bounded retries with backoff for transient errors, concurrency limits, circuit breakers, clock-drift monitoring, and monitoring `active: false` rates and introspection failures. Never use a "fail open" mechanism that allows requests when the AS fails.

## 9. Token lifetime differs from login session and refresh token lifetime

A design flaw is treating access tokens, refresh tokens, and AS login sessions as having the same lifetime.

| Object | Purpose | How does expiration affect it? |
|---|---|---|
| **Opaque access token** | Used by Client to call RS within granted scope. | RS rejects when token is inactive/expired. |
| **Refresh token** | Sent by Client to AS to request a new access token if issued and permitted. | Client may need a new grant/authentication; never send refresh tokens to RS. |
| **Authorization code** | Short-lived, single-use credential exchanged for tokens. | Expiration or reuse causes token endpoint rejection, usually `invalid_grant`. |
| **SSO session at AS** | Stores user login state to support subsequent authentication/authorization. | May require re-login; previously issued access tokens are not automatically revoked unless AS links that state. |
| **Client session** | Maintains login state in the app, e.g., via session cookie. | Client may lose session even if a previously issued access token has not expired. |

The AS may issue an opaque access token lasting 10 minutes while the refresh token lives longer per policy. **That does not mean the RS may accept refresh tokens or extend access token TTL**. After an access token expires, the Client can request a new token if the grant and session state permit.

Logout or account lockout must explicitly define whether **active tokens are revoked**, and how quickly the RS sees the new state via introspection/cache.

## 10. Common implementation mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Reading opaque token and trying to decode `exp` like JWT. | Cannot find metadata or trusts unauthoritative data. | Use introspection/trusted AS status source. |
| Comparing Unix seconds with `Date.now()` in milliseconds. | Token treated as expired way too early. | Convert to same unit before comparing. |
| Treating `expires_in` as a Unix timestamp. | Completely wrong expiration calculation. | `expires_in` is seconds duration; `exp` is absolute timestamp. |
| Checking `iat` instead of `exp` to determine expiration. | Tokens can outlive expiration unblocked. | Use `active` and `exp`/`nbf` per contract. |
| Trusting `active: true` even when `exp` has passed. | Accepts token outside validity window. | Check time constraints if provided and investigate contradictions. |
| Treating missing `exp` as a token that never expires. | Infinite authorization/caching. | Define AS–RS contract and finite cache TTL. |
| Caching `active: true` past `exp` or ignoring `no-store`. | Continues using expired tokens or violates cache policy. | Cap TTL and respect AS directives. |
| Severely drifted server clocks. | Accepts past expiration or rejects early. | Synchronize, monitor drift, and use bounded clock-skew policy. |
| On AS timeout, assuming token is unexpired because Client says so. | Bypasses status/revocation checks. | Fail closed or use permitted unexpired cache, never Client claims. |
| Assuming expired SSO session means all access tokens are revoked. | Misses tokens still active at AS. | Explicitly design token revocation per session/grant and cache delay. |

## 11. Testing and scenario exercises

When implementing `orders-api` with introspection, test the following:

| Test case | Expectation |
|---|---|
| `active: true`, `exp > now`, `nbf <= now`, valid audience/scope and business permissions. | Allow per API policy. |
| `active: true`, `exp == now`. | Reject because expiration time has been reached. |
| `active: true`, `exp < now`. | Reject, log data/clock contradiction if applicable. |
| `active: true`, `nbf > now`. | Reject because start time has not been reached. |
| `active: false`, even with `exp` in the future. | Reject because token is inactive. |
| `active: true` but mistyped or missing `exp` when required by contract. | Do not authorize; trigger integration alert. |
| Token has 5 seconds left, max cache policy is 60 seconds. | Positive cache lives at most 5 seconds, minus safety margin if configured. |
| AS revokes token after RS caches `active: true`. | Observe revocation delay per committed TTL/invalidation. |
| AS timeout, RS only has expired-TTL cache. | Do not authorize, return appropriate dependency error. |
| RS clock skewed +30 seconds relative to AS. | Test shows boundary impact; system detects drift. |
| Client sends token meant for `payments-api` to `orders-api`. | Reject for wrong audience even though token is unexpired. |

### Self-check questions

**1. Introspection returns `active: true`, `exp = 1893456000`, RS is at `now = 1893456000`. Should access be granted?**  
No. Right at the expiration timestamp, `now < exp` is no longer true.

**2. A token has 20 seconds left, max cache policy is 120 seconds. Can `active: true` be cached for 120 seconds?**  
No. TTL must not exceed 20 seconds, and must also respect AS directives and any configured safety margin.

**3. AS returns `active: true` without `exp`. Is RFC 7662 violated?**  
Not automatically. `exp` is optional metadata. However, the RS must follow its contract: if the API requires `exp`, do not permit when missing.

**4. Why is `expires_in` in the token response insufficient for the RS to allow a token?**  
Because it is information sent to the Client at issuance, not proof that the token is **currently** active, unrevoked, or has the right audience/scope at the RS.

**5. AS temporarily fails, Client says "this token has 5 minutes left". Should the RS let it pass?**  
No. The RS only uses authoritative evidence from the AS or permitted unexpired cache; otherwise fail closed.

## 12. Key Takeaways

- **Opaque access token lifetime is determined by the AS**; the RS cannot read `exp` from an opaque string and typically verifies via introspection.
- **`active` is a required Boolean** in valid introspection responses; `exp`, `nbf`, `iat` are **optional** metadata requiring a clear RS–AS contract if mandated by the API.
- **`exp` is a Unix timestamp in seconds; `expires_in` is a number of seconds** from the issuance response. Do not confuse units or meanings.
- With a verified expiration timestamp, **`now >= exp` → reject**; with `nbf`, **`now < nbf` → not yet valid** per policy.
- **`active: true` is not enough to grant access**: still verify audience, scope, token type/sender binding, and business permissions.
- **Introspection cache must have finite TTL, never exceeding token expiration**, obey AS directives, and bound revocation delay.
- **Never turn AS failures, drifted clocks, or missing metadata into allow decisions**. Fail closed and time monitoring are core parts of a secure token verification system.

### Standard documents

- [RFC 7662 — OAuth 2.0 Token Introspection (section 2.2)](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6749 — OAuth 2.0 Authorization Framework (section 5.1)](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
