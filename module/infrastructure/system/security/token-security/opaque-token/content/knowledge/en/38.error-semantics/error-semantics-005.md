# Expired Token

## 1. Scenario: an access token is still sent yet no longer valid

An **OAuth 2.0 Client** calls `orders-api` using a previously issued opaque access token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

The Resource Server (RS) uses **token introspection per RFC 7662** to query the Authorization Server (AS). At the time of the request, access token `T1` has **expired**. The AS may return a minimal response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

The RS must not build an authorized `Authentication` from this response. For an API protected by Bearer tokens, the RS typically responds to the Client with **HTTP 401** and a **Bearer challenge** carrying the `invalid_token` error code:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

These are **two HTTP responses on two connections with two different meanings**:

- **AS → RS:** HTTP **200** means the **introspection call succeeded at the protocol level**; `active:false` means the token is not active in the AS/caller context.
- **RS → Client:** HTTP **401** means the access token sent to the protected resource is not accepted to authenticate the request.

**Do not confuse introspection HTTP 200 with successful access.** Also do not assume every `active:false` means "expired": the token could have been revoked, be nonexistent, be the wrong type, or be hidden from the caller by the AS.

The lesson **"Expired Token"** belongs to the **Error semantics** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its goal is explaining **opaque access tokens**, RFC 7662, RFC 6750, expiry/clock skew, revocation, scope/audience, caching, and verification errors when the Authorization Server fails; and from there designing **accurate, secure, and operable** Client responses.

> **Principle:** **Expiry is a token state; 401 is a Resource Server response; 200 from introspection is the HTTP status of the state-lookup call.** Never assign one layer's meaning to another layer.

## 2. Terms to distinguish right from the start

| Term | Meaning | Not synonymous with |
| --- | --- | --- |
| **Opaque access token** | Bearer/reference string whose content the RS is not allowed to infer on its own | Locally self-verifiable JWT |
| **`exp`** | Expiration timestamp in NumericDate or equivalent representation per contract | Read timeout, HTTP request deadline |
| **`expires_in`** | Token duration in seconds announced by AS upon issuance | A mandatory field in introspection responses |
| **`active`** | Result where AS confirms the token is active in the introspection caller context | A single indicator of expiry alone |
| **`invalid_token`** | Bearer error code for invalid/unacceptable access tokens | `invalid_grant` at the token endpoint |
| **`invalid_grant`** | OAuth token endpoint error code when grant/refresh token is invalid for the scenario | Error code RS returns when access token expired |
| **401** | Request lacks valid Bearer authentication | Client missing scope after authenticating |
| **403** | Valid authentication yet request is unauthorized per policy | Every expired token |
| **Read timeout** | RS did not receive an introspection response in time | Proof that the token expired |
| **Positive cache TTL** | Duration the RS reuses a verified snapshot | True lifetime of the access token |
| **Revocation** | AS/grant state invalidated by policy | Natural token expiration over time |

**Core idea of this lesson:** an expired token must not be used **even if it has scope, audience, or an old cache hit**. Yet **how the RS knows it expired** can come from `active:false` from the AS, a trusted `exp` in metadata, or another state/contract mechanism agreed between AS and RS.

## 3. Standard flow from Client to AS and back

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    participant S as Authoritative token state
    C->>R: GET /api/orders/42 + Bearer T1
    R->>A: POST /introspect, token=T1, RS caller auth
    A->>S: Lookup T1 + expiry/grant/revocation policy
    S-->>A: T1 đã hết hạn
    A-->>R: HTTP 200 + {"active":false}
    Note over R: Không cấp Authentication
    R-->>C: HTTP 401 + WWW-Authenticate Bearer invalid_token
    C->>C: Quyết định refresh hoặc đăng nhập lại theo Client policy
```

If the Client holds a valid **refresh token**, a separate **Client→AS token endpoint** flow may issue a new access token. **The RS must never receive refresh tokens to renew on its own**.

```text
Client -> RS:      access token để truy cập resource
RS -> AS:         access token để introspect
Client -> AS:     refresh token grant để xin access token mới (nếu áp dụng)
```

Do not mix the three activities: an HTTP 401 from the RS **does not perform refresh itself**, and not every type of OAuth Client is guaranteed to have a refresh token.

## 4. RFC 7662: `active:false` does not reveal a distinct cause

According to **RFC 7662**, a successful introspection response has a **mandatory `active` field**. Fields like `iss`, `aud`, `scope`, `client_id`, `sub`, and `exp` are **optional per RFC**, though they may be mandatory under the AS–RS contract.

The AS may return `active:false` in multiple situations:

1. Token **has expired**.
2. Token **was revoked**.
3. Token **does not exist or is unrecognized by the AS**.
4. Token is invalid per **grant/client/account/token-type policy**.
5. The AS applies **caller authorization/resource-specific disclosure**, withholding the metadata from the caller.

The response:

```json
{"active": false}
```

**does not specify which of these five causes occurred**. This can be **intentional security design** to avoid leaking token status to inappropriate callers.

**Wrong:**

```text
if response.active == false:
    log "Token definitely expired at exp=X"
    send "Your token expired exactly 47 seconds ago"
```

**Better:** classify `active:false` as **token not confirmed active by AS**; RS grants no access. Record **"expired"** only if there is **separate trusted evidence** from prior metadata or an AS contract supporting differentiation, and never leak internal info in public responses.

## 5. Timing rule: when does a token expire?

Under the standard expiry model, a token is no longer valid for acceptance when:

```text
now >= exp
```

Suppose the AS issued:

```json
{
  "active": true,
  "exp": 1893456000
}
```

At `now=1893455999`, `exp` has not been reached; at `now=1893456000`, the token has **reached expiration** and is not accepted under a zero-leeway policy. These numbers are **Unix seconds**, not milliseconds.

**`exp` is not "remaining time."** If Java code compares `Instant.now().toEpochMilli()` with `exp` in seconds, the token will be mis-evaluated. Time representations must be standardized via the AS–RS contract.

A token can **be revoked before exp**. Conversely, a far-future `exp` does not prove the token was not revoked. Hence **expiry validation does not replace the AS active check**.

## 6. `exp` differs from `iat`, `nbf`, and `expires_in`

| Field | Common meaning | Example |
| --- | --- | --- |
| `iat` | Time when the token was issued | `1893455400` |
| `nbf` | Must not be used before this time if profile applies | `1893455400` |
| `exp` | Absolute expiration timestamp | `1893456000` |
| `expires_in` | Duration in seconds upon token issuance | `600` |

Example token endpoint return:

```json
{
  "access_token": "otk_example_T1",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

If the Client receives the response around `t0`, it can **schedule a refresh earlier than 600 seconds**. However, `expires_in` is **Client←AS token response** data, **not a required field in RFC 7662 introspection**, and gives the RS no right to reconstruct `exp` from a Client-supplied header.

**`iat` does not act as `nbf` by itself.** If `iat` is in the future, apply the specific AS–RS profile policy; do not treat `iat` as a validity start bound when `nbf` is absent.

## 7. Introspection HTTP 200 does not mean the access token is accepted

An illustrative table:

| AS HTTP response | Body | RS conclusion |
| --- | --- | --- |
| 200 | `{"active":false}` | Do not authenticate token |
| 200 | `{"active":true}`, metadata satisfies contract | Can create Authentication, then check authorization |
| 200 | Missing `active` | Contract/protocol violation, do not authenticate |
| 200 | `"active":"true"` as a string | Wrong boolean type; reject per contract |
| 200 | `active:true` yet `exp` passed | Not accepted per RS policy |
| 200 | `active:true` yet wrong `aud` | Not accepted for RS |
| 200 | `active:true` yet missing scope | May be authenticated, yet route authorization fails |
| 401/403 | AS rejects **RS introspection caller** | RS caller credential/policy error; do not conclude token expired |
| 429/5xx | AS did not serve successfully | Availability/rate-limit failure, no reliable new state |
| Timeout/TLS error | No complete verification response | Do not authenticate; fail closed |

**HTTP 200 is the status of a query to the AS**, not the final decision for `GET /api/orders/42`. This is especially important when reading logs, dashboards, or writing health checks.

## 8. RFC 6750: RS uses 401 and `invalid_token` when the access token is invalid

**OAuth 2.0 Bearer Token Usage (RFC 6750)** defines how the RS demands Bearer credentials via `WWW-Authenticate` and error codes such as `invalid_request`, `invalid_token`, and `insufficient_scope`.

For an **expired** Bearer access token, the response is typically:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Length: 0
```

A challenge may include `error_description`:

```http
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token", error_description="The access token is invalid"
```

However, **disclosing the reason "expired" is not required**. A generic `invalid_token` notice usually avoids revealing the difference between a nonexistent, revoked, and expired token.

**Never send** raw tokens, `client_secret`, refresh tokens, subject/email, token hash fingerprints, or AS state details in error bodies/headers.

## 9. Missing Bearer token: 401 challenge normally omits `invalid_token`

A request without an Authorization header:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
```

The RS may respond:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Per RFC 6750 Bearer guidance, if a request **lacks authentication information**, the server **should not** attach detailed error codes as if a token had been checked and rejected. Never log "expired token" when **no token was sent**.

Distinguish:

```text
Missing credential:
    401 + Bearer challenge (thường không có error code)

Credential present but expired/invalid:
    401 + error="invalid_token"
```

This is also why **you must not log `invalid_token` for every anonymous request**; it pollutes expiry analytics and token-theft detection.

## 10. Insufficient scope: an active token normally leads to 403, not "expired"

Example token still active and intended for orders API:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

Client calls:

```http
POST /api/orders/42/refund HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_read_only
```

If refund requires `orders.refund`, the Client **has a valid token yet lacks scope**. Under Bearer semantics, an appropriate response may be:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.refund"
Cache-Control: no-store
```

`scope` in the challenge is optional and must weigh **whether the required scope should be disclosed**. If the endpoint has a policy to hide resource existence, the application may choose **403/404** appropriately at the business layer; do not claim every object authorization failure is `insufficient_scope`.

**Do not return `invalid_token` merely for missing scope** if the token is actually active and valid; doing so causes futile Client token refreshes and skews analytics. Likewise **do not add permissions to the token** to avoid 403.

## 11. Malformed Bearer request: `invalid_request` differs from expired token

Example:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer
```

Or a request passing Bearer tokens via **multiple mechanisms at once** against contract (e.g., header and query) or invalid syntax. This can be a **malformed authentication request**, not an expired token.

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
```

Exact status/challenge depends on the error and how Spring `BearerTokenResolver` or the gateway handles it; RFC 6750 defines `invalid_request` and HTTP 400 as the appropriate status for malformed/improper Bearer request usage.

**Accept Bearer tokens only in the Authorization header for ordinary APIs**; RFC 6750 mentions other transports under tight constraints, yet **query-string tokens are discouraged** due to easy leakage in URL logs, browser history, referrers, or monitoring.

Do not try to "fix" missing-token requests by reading tokens from `?access_token=...` to eliminate 401 errors; that alters the security model and increases credential leakage risk.

## 12. Quick decision table: 400, 401, 403, or 503?

| Scenario | Valid authenticated principal? | Decision | Typically appropriate HTTP code |
| --- | --- | --- | --- |
| Bearer header absent on protected resource | No | Bearer challenge | **401** |
| Malformed Bearer syntax/multiple methods | No | Invalid request | **400** if applicable |
| Access token expired | No | `invalid_token` | **401** |
| Token revoked/unknown | No | `invalid_token` | **401** |
| Token wrong issuer/audience/resource | Invalid for RS | Reject token per profile | **401** |
| AS active, right token, missing required route scope | Yes | Insufficient scope | **403** |
| Token and scope right, different object owner | Yes | Business authorization denied | **403/404** per policy |
| AS introspection timeout | **Not yet verified** | Fail closed, dependency error | **503** when app has proper classification/handler |
| AS introspection 5xx/TLS failure | Not yet verified | Fail closed | **5xx**, usually 503/502 per contract |
| AS returns 401/403 to **RS caller** | Token unverified | Fix RS caller identity/secret | **5xx** per service error policy, do not infer token expired |
| Refresh token expired at AS token endpoint | Not an RS resource call | OAuth token endpoint error | **400 `invalid_grant`** in applicable cases |

**This is a semantic map**, not a guarantee Spring Security always maps every error into the right column by default. Specifically, **AS timeouts may be wrapped into authentication exceptions** in various versions; distinguishing HTTP 503 from 401 requires **explicitly designing and testing error handling**.

## 13. Expiration vs. AS unavailability: do not assign the same cause code

The RS is introspecting a token yet encounters an **HTTP read timeout**:

```text
RS -> AS: POST /oauth2/introspect
AS connection: established
Read timeout: 800 ms
Response: no complete RFC 7662 result
```

At this point:

- The RS **does not know whether the token is active or inactive**.
- It cannot conclude the token expired/was revoked from a network error.
- It should not increment `expired_token_total++` or return `error_description="token expired"`.
- The RS **must not grant access** without a policy-valid cached validation.
- Separate the **`introspection_dependency_unavailable`** metric/incident from **`invalid_token`**.

```mermaid
flowchart TD
    R[Bearer credential present] --> C{Trusted cache hit còn TTL và policy?}
    C -- Có --> P[Use validated metadata, enforce exp and binding]
    C -- Không --> A[Call trusted AS introspection]
    A --> T{Received valid RFC 7662 response?}
    T -- Yes, active=false --> I[Reject invalid token, commonly 401]
    T -- Yes, active=true --> V[Check issuer, audience, exp, scope]
    V --> P
    T -- No: timeout/5xx/TLS --> U[Verification unavailable, fail closed]
    U --> E[Operational error, e.g. 503 with explicit handler]
    P --> B[Per-request object/tenant authorization]
```

**HTTP 503 is only a viable option once the system classifies dependency errors accurately.** Never assume Spring turns every timeout into 503, and never send `WWW-Authenticate: Bearer error="invalid_token"` with 503 and mislead Clients into thinking the token was revoked.

## 14. When AS introspection returns 401/403: whose credential was rejected?

There are **two separate authentication relationships**:

```text
Client -> RS:
  Authorization: Bearer access-token-of-user

RS -> AS introspection:
  Authorization: Basic RS_client_id:RS_client_secret
  (hoặc một RS client authentication mechanism được AS hỗ trợ)
```

If the AS returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

then normally the issue may be that the **RS introspection caller** lacks valid credentials, a secret was rotated, AS authorization is wrong, or the endpoint was misconfigured. **Do not conclude the user's Bearer token expired** from an HTTP 401 on **AS→RS introspection**.

Accurate diagnosis:

1. Credential version, AS caller registration/allowlist, mTLS/Basic config.
2. AS introspection endpoint URI and metadata disclosure policy.
3. Whether the HTTP client sends the secret to the right trusted AS over TLS.
4. Whether faulty retries on AS 401/403 are causing a retry storm.
5. Whether a cache or authentication error mapper is converting AS 401 into user `invalid_token`.

**Never log the RS client secret or Bearer token to debug.** Use secret version IDs, request IDs, and AS audit outcomes with appropriate access control.

## 15. Token endpoint: expired access token is not RS `invalid_grant` error

A Client with a valid refresh token can call the AS token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credential-neu-ap-dung>

grant_type=refresh_token&refresh_token=rtk_example_R1
```

When the refresh token is still valid and the Client is permitted, the AS may issue a new access token:

```json
{
  "access_token": "otk_example_T2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

If the **refresh token is expired/revoked/wrong Client or grant is invalid**, the token endpoint may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

This is an **OAuth 2.0 token endpoint error** per RFC 6749; it differs from **`WWW-Authenticate: Bearer error="invalid_token"`** returned by the RS when an access token used to access an API is no longer valid.

**Never send refresh tokens to the Resource Server.** The RS should not accept `grant_type=refresh_token` and renew tokens itself when access-token introspection returns inactive. Only the Client/BFF authorized to hold refresh tokens executes grants at the AS.

## 16. Token endpoint `invalid_client` error also does not mean access token expired

If a Client must authenticate with the AS yet uses the wrong `client_id/client_secret` or mTLS assertion, the AS token endpoint may return **`invalid_client`** per OAuth error semantics, with a status/challenge fitting the Client authentication method.

Comparison:

| Where it occurs | Credential checked | Typical error |
| --- | --- | --- |
| **RS protected API** | Client's access token | `invalid_token` in Bearer challenge |
| **AS token endpoint** | Refresh token/grant | `invalid_grant` |
| **AS token endpoint** | OAuth Client authentication | `invalid_client` |
| **AS introspection endpoint** | RS introspection caller | AS caller unauthorized; usually HTTP 401/403 |

**Do not lump all of these into "token expired."** Doing so both logs users out unnecessarily and hides **secret rotation, grant revocation, AS outage, or Client config** issues.

A refresh request failing from a **network timeout** also **does not prove the refresh token is invalid**. Especially if the AS uses **refresh token rotation**, the refresh request may have succeeded at the AS while the response was lost; retrying the exact old refresh token needs an anti-reuse/race policy, not infinite retries.

## 17. Expiration and revocation: both unacceptable, different causes

| Scenario | Source state | RS observation | Difference |
| --- | --- | --- | --- |
| Token passed `exp` | Token lifetime elapsed | AS may return `active:false` | Natural expiration |
| Token revoked before `exp` | AS/grant state canceled | AS may return `active:false` | State change via action/policy |
| Grant revoked | Grant/refresh family/account policy | Related access tokens may become inactive per AS policy | Revocation scope must be defined |
| Unissued/unknown token | No matching token state | `active:false` | Token unrecognized |
| Token wrong audience | May be active at AS yet not for this RS | Metadata/policy rejection | Not expiry |

RFC 7009 describes **Token Revocation**, yet one must not assume every revoke action **instantly deletes all tokens/grants at every RS** unless AS policy specifies it. An RS with caching may temporarily use a verified snapshot within the **approved staleness window**.

**Decision order:** if the token is expired, reject even if the grant state is not revoked; if the token is unexpired yet the AS returns inactive, reject even if `exp` is far in the future. **Either condition can block**, without needing to prove a single cause in the public response.

## 18. AS is the source of state; RS is where resource policy is enforced

For opaque tokens:

```text
AS:
  - cấp access token và xác định validity/grant state
  - duy trì expiry/revocation/client state
  - giới hạn introspection caller và metadata disclosure

RS:
  - chỉ tin metadata từ trusted AS/introspection
  - kiểm issuer, audience, exp, scope, cnf theo contract
  - kiểm user/tenant/object-level permissions
  - bảo vệ cache TTL và fail-closed behavior
```

An AS may return `active:true` without an `exp` field. Because `exp` is optional in RFC 7662, this is **not automatically an RFC violation**. However, if **orders-api requires `exp` to guarantee expiry and cache budgets**, missing `exp` is an **AS–RS contract violation** and the RS should reject per policy.

**Do not pull expiration dates from Client-provided `X-Token-Expires`, query parameters, or token names** to fill missing metadata. That is data unverified by the AS.

## 19. Clock skew: unsynchronized clocks can produce false expiry errors

Suppose:

```text
AS clock đúng: 12:00:00
RS clock nhanh: 12:00:04
Token exp:      12:00:03
```

The AS just evaluated the token as valid at one moment, yet the RS comparing `exp` against a fast clock may treat it as prematurely expired. If the RS clock is slow, the opposite risk arises: **accepting a token after real expiration** when relying solely on local timestamps.

Countermeasures:

- Synchronize clocks using NTP/trusted time sources; monitor drift between AS and RS.
- Use **UTC/`Instant`** for absolute expiry, never calculating in local timezones.
- Define **finite clock tolerance/leeway** per threat model/contract.
- Never use leeway to override `active:false` returned by the AS.
- Never extend positive caches past the **revocation staleness/expiry budget**.
- For sensitive operations, require **fail closed at exp** rather than tolerating slow clocks.

**Leeway widens the acceptance window**, carrying a security cost. If a grace period is intentionally designed by the AS, it should be reflected in the contract/state; **never add a few extra minutes at the RS just to dodge 401s**.

## 20. Exact `exp` boundary: before, equal, and after

By default on an RS with zero positive leeway:

| RS time | `exp=1000` | Expectation |
| --- | --- | --- |
| `now=999` | Not yet reached | Still needs AS active and other policies |
| `now=1000` | Exact boundary | **Expired** |
| `now=1001` | Past boundary | **Expired** |
| `now=0` due to invalid clock | Untrusted | Detect clock fault; never grant access arbitrarily |

Comparison in Java:

```java
import java.time.Clock;
import java.time.Instant;

boolean expiredAtOrBefore(Instant expiration, Clock clock) {
    return !expiration.isAfter(clock.instant());
}
```

You must **not use the machine's timezone to parse epoch seconds as local datetime**. `Instant.ofEpochSecond(...)` is already in UTC.

If `exp` is returned as a JSON numeric fraction, Java parsers/HTTP clients might represent it as `BigDecimal`; avoid calling `longValue()` blindly without checking if the contract permits fractional NumericDates. **Agree on a clear representation** and unit-test it.

## 21. Token has `active:true` yet `exp` in the past: how to handle?

Illustrative AS response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

Suppose `now > 1893456000`. This signals **contradictory metadata** under a profile requiring `exp`. The RS should:

1. **Reject the token**, refusing to let `active:true` bypass expiry.
2. Record an **AS–RS contract/clock inconsistency** event without leaking the token.
3. Check whether `exp` and now use the same unit (seconds vs. milliseconds) and check clock drift.
4. Check AS replica lag, caches, or an AS bug.
5. Never "patch" expiry to `now+600s`.

**The Client does not need to know about AS clock bugs or grant state.** A Bearer `invalid_token` response can suffice, while metrics/alerts isolate the internal cause once verified.

## 22. Absent `exp`: three explicit design options

RFC 7662 **does not mandate `exp` in every successful response**. For opaque access tokens, the RS has three options:

| Option | Safety condition | Trade-off |
| --- | --- | --- |
| **A. Mandate `exp` per AS–RS contract** | AS supplies it and RS validates strictly | Easy to cap cache TTL; fails closed when missing |
| **B. Trust AS `active` with no cache or very short TTL** | AS explicitly contracts expiry state; frequent introspection | Increases AS QPS and availability dependency |
| **C. AS supplies expiry via another field/profile** | Verified metadata, clear contract version, accurate validator | Increases complexity; never infer from raw token |

**Never do**:

```text
if exp_missing:
    exp = now + 10 years
    mark_active = true
```

In a **token-bound high-security API**, A is usually simplest to audit. With legacy ASs returning only `active`, B may fit per risk assessment. Whichever you choose, **never assume missing exp means "never expires"** if the AS defines finite tokens.

## 23. Opaque token vs. JWT when checking expiration

| Property | Opaque access token | JWT access token |
| --- | --- | --- |
| Can `exp` be read from raw token? | **Cannot be assumed**, usually an opaque reference | Yes if the token is a JWT and payload is parsed after verification |
| Trust source of `exp` | AS/introspection or equivalent contract | Claim inside **JWT with verified signature, issuer, audience, algorithm** |
| AS outage | Cache misses have no fresh state | Can verify locally if trusted keys/metadata are available |
| Early revocation | Introspection can reflect revocation per cache/replication | Local verification typically unaware of revocation without extra state |
| Error for expired at RS | Bearer `invalid_token` | Bearer `invalid_token` |
| Raw token privacy | Opaque does not self-expose claims | JWS payloads are usually readable; do not treat as encrypted |

**Never fall back to decoding an opaque token like a JWT** during an AS timeout. An opaque string can be arbitrary and lacks a JWT signature for the RS to self-verify.

A JWT with `exp` in an **unverified** payload is also not a trusted source. Both token types still require **issuer/audience/scope/subject/sender-binding and object authorization** per policy, not time checks alone.

## 24. Token expires while a request is already processing

A request may span several steps:

```text
t0 = 12:00:00: token active, còn 2s
t1 = 12:00:01: RS tạo Authentication, kiểm scope
t2 = 12:00:03: token vừa hết hạn
t3 = 12:00:04: DB write đang chạy
```

There is no universal OAuth rule requiring every Resource Server to **abort a transaction at the exact second of `exp`** once the token was verified at request entry. An explicit **operation authorization policy** is needed:

- **Normally:** verify token at request admission; short operations complete within transaction boundaries. Avoid holding open-ended streams/sessions based on a single initial check.
- **Sensitive or long-running actions:** may **recheck expiry/revocation/authorization before commit** or before an irreversible step, per SLO/risk.
- **Streaming/WebSockets:** define token lifetime/session renewal/re-authentication and disconnect upon expiration per contract.
- **Background jobs:** never store an HTTP request's `Authentication` and reuse it indefinitely; use appropriate delegated short-lived capabilities/workload identities.

**Do not invent a rule "every request must succeed if started before exp"** without assessing hours-long operations. And do not assume a token expiring mid-transaction means the AS must roll back the entire business operation; that is an application decision.

## 25. Introspection caching: TTL must not "resurrect" expired tokens

An RS can cache `active:true` introspection results to lower latency. However, **cache TTL is a snapshot reuse window**, not a new token expiration.

```text
AS: T1 active=true, exp=12:00:03
RS: policy positive cache max TTL = 10 seconds
Cache insert at 12:00:00

Sai:
    Cache hit tới 12:00:10 cho T1.

Đúng:
    TTL thực <= 3 seconds,
    và luôn chặn nếu now >= exp.
```

A mental formula:

```text
positive_ttl = min(
  maximum_cache_ttl,
  max(0, exp - now),
  revocation_staleness_budget,
  other_resource_security_limits
)
```

Limits may need to be **more conservative** if there is AS replica lag, introspection latency, clock skew risk, or delayed revocation events. Because `exp` is optional in RFC 7662, this formula applies when **the AS–RS contract provides reliable expiry**.

| Cache policy | Consequence |
| --- | --- |
| `expireAfterWrite` TTL capped by `exp` | Bounded, potentially appropriate |
| `expireAfterAccess` resets TTL on every hit | Easily extends acceptance of expired tokens without a hard cap |
| `refreshAfterWrite` keeps old entry during revalidation | Requires very strict stale-result semantics |
| Infinite "stale-if-error" | **Unsafe** for security decisions |
| Cache miss → introspection timeout → allow | **Fail-open**, forbidden |
| Cache hit within TTL → continue scope/object policy | Potentially appropriate if security budget allows |

**Using hash/HMAC for cache keys only reduces raw token exposure**; it does not solve expiry/revocation. Never use `sub` as the token-cache key: the same user can hold multiple tokens with different `exp`, scopes, audiences, and revocation states.

## 26. Race between AS response, expiry, and cache write

An AS may evaluate a token as active at `t0`, yet the response arrives at the RS at `t1`:

```text
12:00:00.900 AS đánh giá T1 active, exp=12:00:01.000
12:00:01.100 RS nhận JSON active=true
12:00:01.110 RS tính cache TTL
```

If the RS blindly trusts `active:true` without comparing `exp` against **RS local time**, it could accept a token **that already expired before the response arrived**. When the AS–RS contract provides expiry, the RS must reject or skip positive caching once the token reaches expiration.

Another race occurs when a token is **revoked right after the AS check**, before the RS receives the event. For revocation, even a token with a distant `exp` can be stale; thus **expiry TTL and revocation TTL are two independent bounds**.

Rules:

1. Use **synchronized clocks** and a clear NumericDate contract.
2. Check `exp` **before returning a new principal** and when using a cached principal.
3. Never compute TTL from Client-obtained `expires_in` if the RS lacks AS evidence.
4. Cache keys must isolate **token, issuer/RS, and policy/tenant trust context**.
5. Cache invalidation must account for **old loaders writing values after a revoke event** (generation/tombstone or short TTL).
6. When the AS provides no fresh trusted result, **never renew an expired entry**.

**Do not treat `active:true` as a promise that the token will remain valid for N seconds after introspection.** It is a snapshot per AS policy at the moment of lookup; the RS must respect expiry and consistency budgets.

## 27. When should the Client refresh an access token?

A Client knowing the access token lifetime from the AS token response can **proactively request a new token before expiration**, reducing HTTP 401s on user journeys:

```text
AS cấp access_token T1 và expires_in=600s

Client:
  t0: nhận T1
  t0+540s: nếu có refresh token hợp lệ, chủ động refresh
  t0+600s: T1 hết hạn theo contract
```

The 540/600-second numbers are **examples**, not mandatory rules. The Client should use **monotonic elapsed time** to track duration, record receipt time, allow a network transit buffer, and handle races when requests are queued. **Never self-extend token lifetimes.**

When the RS returns **401 `invalid_token`**:

- May request a new access token **if the Client was issued a refresh token and remains eligible to use it**.
- Retry the request **a strictly bounded number of times** after getting the new token; never retry the rejected T1 repeatedly.
- If the refresh grant returns `invalid_grant`, **reauthorization/reauthentication** is usually needed depending on Client UX and policy.
- If the AS token endpoint times out or returns 5xx, classify as an **availability error**; do not wipe the user session merely for a dependency fault.
- Do not assume a 401 from an arbitrary host is an OAuth invalid-token from a trusted RS; prevent credential forwarding/refresh loops to spoofed endpoints.

**The RS does not decide for the Client to refresh immediately.** The `invalid_token` challenge signals the access token was not accepted; the Client chooses behavior per grant/profile and refresh-token ownership.

## 28. Single-flight refresh and refresh token rotation

A mobile/SPA/BFF app may send 10 API requests concurrently using the same access token T1 that just expired:

```mermaid
sequenceDiagram
    autonumber
    participant U as UI / API callers
    participant C as Client token manager
    participant R as Resource Server
    participant A as Authorization Server
    U->>R: Request 1...10, Bearer T1 expired
    R-->>U: 401 invalid_token
    U->>C: Ask for refresh
    Note over C: Single-flight: one refresh promise/lock
    C->>A: grant_type=refresh_token, R1
    A-->>C: T2, optionally rotated R2
    C-->>U: New access token T2
    U->>R: Retry bounded requests using T2
```

**Why does single-flight matter?**

- Multiple tabs/threads refreshing concurrently can cause **refresh token rotation races**.
- If the AS rotates R1→R2, a second request using R1 may be flagged as **reuse** under the AS replay-detection policy.
- The Client might lose the T2/R2 response due to a timeout even after the AS committed rotation; retrying the exact old R1 is not always safe.
- Thousands of Clients refreshing at a synchronized instant can trigger a **refresh storm**.

Practice:

1. The token manager keeps **one in-flight refresh operation** per session/grant, while other API callers await its result.
2. Update **access+refresh token state atomically** within the Client's protected storage.
3. Bound API retries; never loop infinitely between 401 and refresh.
4. Add jitter on proactive refreshes to reduce synchronized spikes.
5. Never send the refresh token to **orders-api**.
6. Never treat every `401` as expired (it could be revoked, wrong audience, or unknown token).

**RFC 9700 security guidance** requires appropriate replay detection mechanisms for public clients' refresh tokens (e.g., sender-constraining or rotation), per the applicable profile. **Refresh token rotation does not mean a Bearer access token can be reused after `exp`**; they are two separate lifecycles.

## 29. BFF, SPA, mobile, and machine-to-machine handle expiry differently

| Client type | Has refresh token? | Appropriate reaction when access token expires |
| --- | --- | --- |
| **BFF/server-side confidential Client** | Possibly, kept server-side | Controlled server/BFF refresh; cookie/session per policy |
| **Mobile public Client** | Possibly, per AS policy and secure storage | Initial PKCE/authorization code, refresh rotation/binding, and single-flight |
| **SPA browser public Client** | Depends on AS security policy | Consider BFF; if holding refresh token, protect rotation, storage, XSS |
| **Backend machine-to-machine** | Usually no refresh token with `client_credentials` | Request new access token via Client auth when needed |
| **CLI/dev tool** | Depends on device/authorization flow | Per grant/UX, obtain new token or reauthorize |

**There is no rule that "every Client has a refresh token."** The AS decides refresh token issuance based on grant, Client type, and risk profile.

**Do not put refresh tokens in `localStorage` as default advice for SPAs.** Browsers face XSS/exfiltration risks; BFF architectures, protected cookies, and token manager models require dedicated threat models.

With `client_credentials`, a server can usually acquire a new token using its own Client authentication rather than simulating a user refresh flow. If the AS is temporarily unavailable, enforce a **retry budget and fail-closed**, never using an expired token to "keep the service running."

## 30. DPoP and mTLS must not bypass expiry

An opaque access token can be a **sender-constrained token**:

- **DPoP (RFC 9449):** token binds `cnf.jkt`, Client presents a DPoP proof signed with its private key; RS checks `ath`, `htm`, `htu`, `iat`, `jti`, and nonce where applicable.
- **mTLS certificate-bound token (RFC 8705):** token binds `cnf["x5t#S256"]`, RS matches thumbprint against the **authenticated client certificate** on the Client→RS channel.

Yet even with a **valid proof**, an expired access token must still be rejected:

```text
AS says active=false
DPoP proof signature valid
Proof URL/method correct

Decision: DENY (the access token is not active)
```

Similarly, a token that is `active:true` and unexpired **does not allow a request missing a DPoP proof or having the wrong mTLS certificate**. These are **independent** checks.

**Do not confuse proof `iat` with token `exp`.** `iat` in a DPoP proof is the proof's issuance time for checking freshness; token `exp` defines the access token's lifetime. A fresh proof **never extends** an old access token.

If a token requires the DPoP profile, the RS must not downgrade `Authorization: DPoP` to Bearer-only when the AS is slow or the token expired. **Sender-constraining mitigates replay of stolen tokens; it does not make an expired token valid.**

## 31. Tenant, audience, and expiry: why errors must be classified properly

A token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "user-42",
  "tenant_id": "acme",
  "exp": 1893456000
}
```

Requests:

| Request | State/constraint | Result |
| --- | --- | --- |
| `GET /api/tenants/acme/orders/A-42` | Token active, unexpired, matching owner/tenant | May allow |
| `GET /api/tenants/beta/orders/B-81` | Tenant claim Acme, request Beta | Deny tenant authorization (403/404 per policy) |
| Send orders token to `billing-api` | Wrong audience | Do not authenticate token for billing (usually 401) |
| Send token after `exp` | Expired | Do not authenticate, usually 401 |
| POST refund with `orders.read` only | Missing required scope | 403 `insufficient_scope` when applicable |

**Do not use "expired" to mask all internal policy denials**: that triggers futile Client refreshes and churn. Yet also **do not expose tenant/object existence** just to explain the denial reason. Balance **operational semantics and privacy**.

With **multi-tenant + AS issuer federation**, token expiry/issuer/audience/tenant context must come from a **trusted AS**. Never use a Client-claimed issuer URL or `tenant_id` to choose an introspection endpoint and send raw bearer tokens arbitrarily; that creates **SSRF and token exfiltration** risks.

## 32. Spring Boot Resource Server: configuring opaque token introspection

For **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```kotlin
// build.gradle.kts: version do project/BOM quản lý.
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_INTROSPECTION_SECRET}
```

**RS credentials must be managed in a secret manager** and sent only to trusted AS endpoints over TLS. They differ from refresh tokens or Client Bearer tokens.

A filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> {}))
        .build();
  }
}
```

This example is for a **stateless API accepting Bearer tokens in headers**; if browser cookies/sessions exist, evaluate **CSRF** rather than disabling it arbitrarily. `securityMatcher("/api/**")` does not protect other routes, so an explicit **fallback SecurityFilterChain** is mandatory.

**Do not assume `scope` suffices for checking tenant/order ownership.** `hasAuthority` only checks authorities; object-level permissions stay in business policy.

**Spring can auto-create and use an introspector from `opaquetoken` properties**, yet validating issuer/audience/expiry extension fields depends on the AS–RS contract and additional config/decorators. To require `exp` strictly, use the pattern in the next section.

## 33. Spring decorator: reject if `exp` is missing, wrong type, or reached

When the AS–RS contract mandates `exp`, wrap the standard introspector. **Java 17** example, assuming `exp` is converted by Spring to `Instant` or **integer-second NumericDate**:

```java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpiryPolicyOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Clock clock;

  public ExpiryPolicyOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String expectedIssuer,
      String expectedAudience,
      Clock clock) {
    this.delegate = delegate;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    // Delegate gọi AS, từ chối RFC 7662 active:false và bảo vệ
    // caller credentials/HTTP contract theo implementation.
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Instant exp = parseIntegerEpochSeconds(principal.getAttribute("exp"));

    if (!expectedIssuer.equals(issuer)
        || !includesAudience(audience, expectedAudience)
        || exp == null
        || !exp.isAfter(clock.instant())) {
      throw new BadOpaqueTokenException(
          "Opaque token rejected by expiry/resource policy");
    }
    return principal; // Không tự bổ sung scope hoặc thay sub.
  }

  private static boolean includesAudience(Object value, String expected) {
    if (value instanceof String single) {
      return expected.equals(single);
    }
    return value instanceof Collection<?> many && many.contains(expected);
  }

  private static Instant parseIntegerEpochSeconds(Object value) {
    try {
      if (value instanceof Instant instant) {
        return instant;
      }
      if (value instanceof Number number) {
        // Tránh làm tròn số thập phân hoặc overflow silent.
        long seconds = new BigDecimal(number.toString()).longValueExact();
        return Instant.ofEpochSecond(seconds);
      }
    } catch (NumberFormatException
             | ArithmeticException
             | DateTimeException invalid) {
      return null;
    }
    return null;
  }
}
```

### Why does the code not parse the raw token directly?

**Opaque tokens have no mandatory claims format.** `principal.getAttribute("exp")` is trustworthy only because **the delegate queried the AS via introspection** and verified the response. Code must never do:

```java
// SAI: không thể mặc định opaque token là JWT có payload exp.
// parseJwtWithoutSignatureVerification(rawToken)
```

### Decorator contract/limitations

- `active` is still handled by the **trusted delegate**; `active:false` must fail authentication.
- `iss`, `aud`, and `exp` are **optional per RFC 7662** yet **mandatory under this application policy**.
- Fractional NumericDate `exp` values **are rejected** in this sample; if your AS profile permits fractions, add an exact parser.
- `Instant` from the introspector may also result from client-library type conversion; test against real AS responses.
- Does not cover `nbf`, token kind, tenant, grant state, user suspension, or sender-binding; add those policies per contract.
- The code only returns a **principal**; HTTP 401/challenge is determined by **Spring's authentication failure path**.
- If the AS times out, **never catch the exception and return a fake valid principal**.
- Production deployment still requires **HTTP connect/read deadlines, TLS, secret management, and caching policies** at the proper layers.

**Do not apply this decorator to an AS model that omits `exp`** and silently assign a long max TTL. Choose a transparent contract or another validation mechanism per security requirements.

## 34. Wiring the right introspector into the filter chain and testing errors outside controllers

With a Spring config using the standard delegate:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class ExpiryOpaqueConfig {

  @Bean
  OpaqueTokenIntrospector expiryOpaqueIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    return new ExpiryPolicyOpaqueIntrospector(
        delegate, "https://auth.example.test",
        "https://orders.example.test", Clock.systemUTC());
  }
}
```

```java
// Đoạn này là phần đăng ký trong SecurityFilterChain đang dùng:
// .oauth2ResourceServer(oauth2 -> oauth2
//     .opaqueToken(opaque -> opaque
//         .introspector(expiryOpaqueIntrospector)))
```

**Important:**

1. Do not build a `RestTemplate` or introspector with expiry policy while **the `SecurityFilterChain` uses a different bean**.
2. With **multiple `SecurityFilterChain`s**, verify the API route matches the intended chain.
3. `@ControllerAdvice` only catches exceptions reaching MVC; authentication errors can occur **in filters before the Controller**, so never assume ControllerAdvice will turn expiry into JSON 401.
4. `BearerTokenAuthenticationEntryPoint` or an equivalent entry point handler must be configured and tested on your Spring version.
5. Do not turn every `AuthenticationException` into "expired"; many exceptions are **AS network outages or caller secret failures**.
6. Custom mapping/typed errors can be used for outages while preserving **fail closed and challenge semantics**.

The goal of this code is **tightening expiry policy after introspection**, not rewriting HTTP RFC 7662 from scratch. Verify actual constructors/APIs against the deployed Spring Security version.

## 35. Designing error classification and HTTP responses in Spring

An architecture can classify errors into three layers:

```text
Authentication failure:
  missing/invalid/expired Bearer token
  -> usually 401 Bearer challenge

Authorization failure:
  authenticated but lacking scope/tenant/object rights
  -> usually 403 or policy-driven 404

Authentication dependency failure:
  AS introspection timeout, AS caller secret invalid, AS 5xx
  -> fail closed, operational status (e.g. 503)
```

**Never confuse** a failure **authenticating the user token** with a failure **when the RS calls the AS**. A library might wrap both into `OAuth2AuthenticationException` or subtypes; **you cannot infer HTTP status from a generic exception class**.

### A typed-errors design direction

```text
Trusted HTTP introspection adapter:
    records AS transport/caller errors
    -> returns metadata ONLY when protocol response valid
    -> raises typed VerificationUnavailable on timeouts/5xx

Spring authentication provider/filter:
    receives invalid-token from trusted introspector
    -> maps to 401 Bearer invalid_token

Operational error path:
    receives VerificationUnavailable
    -> fails closed, may map to 503 with no-store

Route/business authorization:
    receives authenticated principal lacking scope/permissions
    -> maps to 403/404 according to contract
```

This is a **flow model**, not built-in class/API names to copy verbatim. Implement `VerificationUnavailable` and filter/error handling so they do not bypass Spring Security, swallow errors across threads, or attach unverified auth info to 503 responses.

### Do not leak overly detailed expiry reasons

An appropriate Client-facing body might simply be:

```json
{
  "type": "https://docs.example.test/problems/invalid-access-token",
  "title": "Access token is invalid",
  "status": 401,
  "requestId": "req-90e2"
}
```

This JSON body is an **application-specific Problem Details convention**, **not a replacement for `WWW-Authenticate`** per RFC 6750 when a Bearer challenge is required. Keep **HTTP status/header/body consistent**; avoid including `sub`, raw tokens, or internal secrets.

## 36. Unit testing expiry policy with a controllable `Clock`

A test verifying token expiration alone should avoid real `Instant.now()` because tests can flake at boundaries. Use **`Clock.fixed`** and a fake delegate producing principals to test pure policy.

JUnit 5 example for `ExpiryPolicyOpaqueIntrospector`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ExpiryPolicyOpaqueIntrospectorTest {
  private static final Instant NOW = Instant.ofEpochSecond(2_000_000_000L);
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders.example.test";

  private static OAuth2AuthenticatedPrincipal principal(Object exp) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "iss", ISS,
            "aud", List.of(AUD),
            "scope", "orders.read",
            "exp", exp),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }

  private static ExpiryPolicyOpaqueIntrospector policy(
      OpaqueTokenIntrospector fakeDelegate) {
    return new ExpiryPolicyOpaqueIntrospector(
        fakeDelegate, ISS, AUD, Clock.fixed(NOW, ZoneOffset.UTC));
  }

  @Test
  void acceptsFutureExpiration() {
    var tested = policy(token -> principal(NOW.plusSeconds(60)));
    assertEquals("user-42", tested.introspect("T1").getName());
  }

  @Test
  void rejectsAtExactExpirationBoundary() {
    var tested = policy(token -> principal(NOW));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void rejectsPastExpiration() {
    var tested = policy(token -> principal(NOW.minusSeconds(1)));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void rejectsNumericDateOverflow() {
    var tested = policy(token -> principal(
        new java.math.BigDecimal("999999999999999999999999")));
    assertThrows(BadOpaqueTokenException.class,
        () -> tested.introspect("T1"));
  }

  @Test
  void propagatesInactiveTokenFailure() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector inactive = token -> {
      calls.incrementAndGet();
      throw new BadOpaqueTokenException("AS: inactive");
    };
    assertThrows(BadOpaqueTokenException.class,
        () -> policy(inactive).introspect("T1"));
    assertEquals(1, calls.get());
  }
}
```

**Scope note:** the fake delegate only simulates `OAuth2AuthenticatedPrincipal`/exceptions; it **does not prove Spring calls AS HTTP, validates `active`, sends RS caller credentials, or builds Bearer challenges**. Those require integration tests.

### Testing missing `exp` data

`Map.of` rejects null values, so to test a missing attribute, build a map **without the `exp` key**:

```java
var attributesWithoutExp = Map.<String, Object>of(
    "iss", ISS,
    "aud", List.of(AUD),
    "scope", "orders.read");

var noExpiryPrincipal = new DefaultOAuth2AuthenticatedPrincipal(
    "user-42", attributesWithoutExp,
    List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));

var tested = policy(token -> noExpiryPrincipal);
assertThrows(BadOpaqueTokenException.class,
    () -> tested.introspect("T1"));
```

**`iss`, `aud`, and `exp` are mandatory only in this test's policy**; do not claim RFC 7662 requires them globally.

## 37. Integration tests and 401/403/503 error matrix

### Must pass through the Spring Bearer filter, not just mock principals

Spring Security Test `opaqueToken()` post-processor and `@WithMockUser` help test authorization with mocked principals. However, they **may bypass `OpaqueTokenIntrospector` and HTTP introspection**, so such tests do not prove AS expiry handling or end-to-end Bearer challenges.

A true integration test must include:

1. An HTTP request with `Authorization: Bearer test-token` through the real `SecurityFilterChain`.
2. A test AS/stub returning controlled RFC 7662 responses/transport failures.
3. The real RS introspector and policy decorator wired as the actual bean.
4. Assertions on **status + `WWW-Authenticate` header + response body**, not 401 alone.
5. Assertions that Controller/Service **did not run** when the token was inactive/expired.
6. Negative tests for wrong audience, wrong issuer, scope, clock boundary, and AS outage.
7. Verification that raw tokens/RS secrets never appear in debug HTTP logs, traces, or exception bodies.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test client
    participant F as Spring Bearer filter
    participant I as OpaqueTokenIntrospector + expiry policy
    participant A as Stub AS /introspect
    participant S as Orders service
    T->>F: Authorization: Bearer test-expired
    F->>I: introspect(test-expired)
    I->>A: POST /introspect with RS client auth
    A-->>I: HTTP 200 {"active":false}
    I--xF: Invalid token
    F-->>T: HTTP 401 Bearer invalid_token
    Note over S: Không được gọi
```

### MockMvc skeleton

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.containsString;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

// Cần @SpringBootTest + @AutoConfigureMockMvc và
// HTTP test AS fixture có các responses dưới đây.
class ExpiredTokenHttpIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void expiredAccessTokenIsChallenged() throws Exception {
    // Test AS: token="test-expired" => HTTP 200 {"active":false}
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer test-expired"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")));
  }

  @Test
  void missingTokenGetsBearerChallenge() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")));
  }
}
```

This is a **test skeleton**, not a standalone runnable class. It needs a test AS server, URI/secret configuration, a test Spring context, and a protected endpoint. **Status/challenge expectations reflect the application's Bearer contract** and must be verified against the real implementation; if the app uses a different entry point, adjust per contract while preserving Bearer semantics.

### Detailed matrix

| ID | Signal/input | RS expectation |
| --- | --- | --- |
| E01 | Protected route missing Bearer | 401 + Bearer challenge, do not invent expired error |
| E02 | Malformed Bearer syntax | Error per `invalid_request`/resolver policy |
| E03 | Active token, future `exp` | May authenticate; continue to scope/object |
| E04 | AS `active:false` because expired | Reject; usually 401 `invalid_token` |
| E05 | AS `active:false` because revoked | Reject; no need to disclose revocation |
| E06 | AS `active:false` because unknown token | Reject; do not guess specific reason |
| E07 | AS 200 missing `active` | Contract violation; do not accept |
| E08 | AS 200 wrong `active` type | Reject, do not coerce string to true arbitrarily |
| E09 | `active:true` and `exp=now-1` | Reject per expiry policy |
| E10 | `active:true` and `exp=now` | Reject at exact boundary |
| E11 | `active:true` and `exp=now+1` | May accept if other policies pass |
| E12 | `exp` missing when contract requires it | Reject; do not assign fake expiry |
| E13 | `exp` in milliseconds yet client reads seconds | Schema/contract test detects |
| E14 | `exp` overflows/noninteger against contract | Reject |
| E15 | RS clock 5 seconds ahead of AS | Test false-expiry and leeway policy |
| E16 | RS clock 5 seconds behind AS | Test not accepting beyond risk budget |
| E17 | `iat` in the future without `nbf` | Test policy does not conflate fields |
| E18 | Unexpired token yet wrong issuer | Reject per trust policy |
| E19 | Unexpired token yet wrong audience | Reject, do not treat matching scope as sufficient |
| E20 | Unexpired token missing scope `orders.write` | 403 `insufficient_scope` when applicable |
| E21 | Active token, right scope, wrong order owner | 403/404 business policy |
| E22 | AS introspection HTTP 200 yet malformed JSON | Contract failure, fail closed |
| E23 | AS introspection HTTP 401/403 due to RS secret | Dependency/caller failure, do not infer expired |
| E24 | AS introspection HTTP 429 | Rate-limit/dependency handling, do not cache token inactive |
| E25 | AS introspection HTTP 5xx | Fail closed, operational error classification |
| E26 | AS read timeout | Do not treat token as expired, grant no access |
| E27 | AS TLS certificate verification fail | No HTTP fallback, fail closed |
| E28 | Positive cache hit for unexpired token | Use within TTL, still check scope/object |
| E29 | Positive cache TTL longer than remaining `exp` | Hard cap not exceeding expiry |
| E30 | Cache entry expired, AS timeout | No infinite stale-if-error |
| E31 | AS revokes while RS positive cache still within TTL | Staleness within security SLO |
| E32 | Cache uses `expireAfterAccess` extending TTL | Test catches bug or enforces hard deadline |
| E33 | Refresh token expired at token endpoint | AS token endpoint `invalid_grant`, not RS Bearer error |
| E34 | Wrong Client secret at token endpoint | `invalid_client` per Client auth semantics |
| E35 | Refresh request network timeout | Do not declare grant invalid without response |
| E36 | 10 concurrent API requests receive `invalid_token` | Single-flight refresh and bounded retries |
| E37 | AS rotates R1→R2, retry R1 after lost response | Test Client reuse/race handling |
| E38 | Client credentials flow access token expired | Request new token via Client auth, do not simulate user refresh |
| E39 | Valid DPoP proof yet expired access token | Reject |
| E40 | Active token yet missing/invalid DPoP proof | Reject per sender-bound profile |
| E41 | mTLS-bound token expired | Reject even with valid peer cert |
| E42 | Active token, wrong mTLS certificate | Reject, do not downgrade |
| E43 | `active:false` AS response leaks internal reason in error body | Privacy review; minimal response |
| E44 | AS client-secret rotation triggers introspection 401 | Alert dependency, do not count as expired users |
| E45 | Custom `AuthenticationEntryPoint` catches wrong exception | End-to-end status/header classification test |
| E46 | Two `SecurityFilterChain`s for different APIs | Verify right introspector/decorator is invoked |
| E47 | Token expires between request and DB commit | Follow operation policy, do not assume a universal rule |
| E48 | Long-lived WebSocket/stream past expiry | Test session reauth/termination policy |
| E49 | Tenant mismatch even though token active and unexpired | Reject per tenant policy, do not call expired |
| E50 | Newly issued token temporarily returns inactive due to AS replica lag | Do not fail-open; observe false negatives |
| E51 | `WWW-Authenticate` header contains raw bearer token | Test detects credential leak |
| E52 | HTTP 503 from AS verification outage triggers infinite refresh | Client bounded retry, no refresh storm |

**Must include at least E01–E12, E18–E30, E33–E36, E39–E42, and E45** for systems implementing those profiles. Not all tests require production tokens; use a stub AS and synthetic credentials.

## 38. Case study: orders-api mistakes AS timeout for expired access token

### 38.1. Context

An illustrative e-commerce platform operates:

- **Authorization Server:** `https://auth.example.test`, issuing 10-minute opaque access tokens.
- **Resource Server:** `orders-api` running Spring Security 6.x with RFC 7662 introspection.
- **Clients:** mobile and BFF, with different refresh-token policies.
- **Route:** `GET /api/orders/{id}` requiring `SCOPE_orders.read` and right ownership/tenant.
- **RS positive introspection cache:** max TTL 2 seconds, enforcing `exp` and revoke budget.
- **AS introspection HTTP client:** connect/read timeouts configured on the real HTTP client.

When the AS is normal:

```text
Request token active:
    RS -> AS -> HTTP 200 active:true
    RS -> Client -> 200 nếu scope+object đạt

Request token expired:
    RS -> AS -> HTTP 200 active:false
    RS -> Client -> 401 invalid_token
```

### 38.2. First bug: `catch(Exception)` turns AS timeout into token expired

An old wrapper had faulty logic:

```java
// KHÔNG DÙNG: mọi lỗi AS bị coi là invalid token.
// try {
//     return delegate.introspect(accessToken);
// } catch (Exception anyFailure) {
//     throw new BadOpaqueTokenException("Access token expired");
// }
```

When the AS database slowed down, introspection HTTP calls hit **read timeouts**, yet the RS turned every timeout into **Bearer 401 invalid_token**. Mobile Clients interpreted the tokens as expired and all sent refresh requests to the AS.

Consequences:

1. An already overloaded AS received additional **refresh-token requests**.
2. Concurrent requests using the same refresh token caused **rotation races**.
3. Mobile displayed **"session expired"** and logged users out even though access tokens had not actually expired.
4. Dashboards showed `invalid_token_total` spiking while **`introspection_timeout`** stayed flat, misleading investigation.
5. The retry storm prolonged the outage.

**There was zero evidence the tokens expired** in those timed-out requests. This was an **error-classification** and availability incident, not an AS token-state validation result.

### 38.3. Fix decisions

The team made these changes:

- **Separate typed dependency errors** of the introspection HTTP client from the `active:false`/invalid Bearer path.
- **Fail closed** in both cases, while recording distinct **reason categories**.
- For genuinely expired tokens: `401 Bearer invalid_token`.
- For AS verification unavailable: operational error `503` per API contract, with a handler guaranteed not to bypass authentication.
- Clients receiving `503` perform **bounded backoff/jitter**, never unconditionally auto-refreshing access tokens.
- Clients receiving `401 invalid_token` from a trusted RS may **refresh once with single-flight**, then perform bounded retries.
- AS/RS dashboards separate **expired/invalid rejections, timeouts, caller 401, 5xx, and 403 insufficient_scope**.
- Positive caches keep TTL ≤ `exp` and revocation budget, **no stale-if-error**.

### 38.4. Incident timeline

```mermaid
sequenceDiagram
    autonumber
    participant U as Mobile Client
    participant R as orders-api
    participant A as AS introspection
    participant T as AS token endpoint
    U->>R: GET /orders/42 + T1 (actually active)
    R->>A: Introspect T1
    A--xR: HTTP read timeout
    Note over R: Old bug: timeout -> expired
    R-->>U: 401 invalid_token (sai nguyên nhân)
    U->>T: refresh_token R1
    T-->>U: T2 and rotated R2
    U->>R: Retry GET + T2
    R->>A: Introspect T2
    A--xR: Timeout tiếp
    R-->>U: 401 invalid_token lần nữa
    Note over U,R: Refresh/retry storm nếu không có giới hạn
```

In the fixed design:

```text
AS timeout -> fail closed + operational 503
Client retry -> bounded with jitter, không tự refresh
AS active:false -> 401 invalid_token
Client refresh -> single-flight nếu có refresh token phù hợp
RS scope denied -> 403 insufficient_scope
Business order owner denied -> 403/404 per policy
```

**Note:** Returning `503` is an **application-specific response contract that requires testing**, not an HTTP status guaranteed automatically by a default `NimbusOpaqueTokenIntrospector` constructor.

### 38.5. Second bug: positive cache outlives `exp`

An older cache used:

```java
// KHÔNG ĐỦ: 30 giây cố định bất kể token exp.
// Caffeine.newBuilder().expireAfterWrite(Duration.ofSeconds(30))
```

T1 had **2 seconds** left until `exp` yet the cache entry received a **30-second** TTL. When the Client kept using T1, the RS could hit the cache and grant Authentication even after the token expired.

Fix:

1. Read `exp` from trusted AS metadata and **compare time on every authentication** per policy.
2. Cap per-entry cache TTL by remaining lifetime.
3. Never use `expireAfterAccess` to reset expiry by request frequency.
4. Maintain independent invalidation/TTLs for revocations and tenant membership state.
5. Test **before, at, and after `exp`** with `Clock.fixed`/test Ticker.

### 38.6. Third bug: wrong semantics on the Client screen

The old UI always displayed:

```text
401/403/503 -> "Phiên đăng nhập hết hạn"
```

The new design distinguishes:

| Trusted signal | UX/Client behavior |
| --- | --- |
| `401 Bearer invalid_token` at trusted RS | Bounded refresh if entitled, otherwise reauthorize |
| `401 Bearer challenge` due to missing credential | Check login/session state |
| `403 insufficient_scope` | No infinite refresh; requires right permission/consent/operation |
| `403/404 object/tenant denied` | Show unauthorized or resource unavailable |
| `503 verification unavailable` | Show temporary error, bounded retry, keep session safe |
| `400 invalid_grant` from AS refresh endpoint | Reauthorize per grant/session policy |
| AS token endpoint timeout | Do not assume refresh token invalid, avoid reuse/rotation race |

### 38.7. Verification metrics to measure

Do not declare victory merely because 401 counts dropped. The team must measure:

- **Count of 401 invalid_token sourced from AS inactive** vs. cache-expired/contract rejects.
- **Introspection read/connect timeout rates** and AS 429/5xx.
- **Client refresh call rate** per active session/grant and reuse/race rate.
- **Time from token `exp` → last RS stopping acceptance**, across all pods/regions.
- **Revocation commit → last RS denial**, separately from expiry.
- **403 insufficient_scope and object policy denies** without mixing them with expired.
- **p95/p99 API latency**, in-flight AS calls, and cache hit ratio.
- Logs/APM free of **raw tokens, refresh tokens, and RS Basic secrets**.

**Case study conclusion:** Accurate error classification helps **Clients react properly**, curbs refresh storms, and clarifies incidents. Yet replacing `401` with `503` does not secure a system if there are **fail-open paths, stale positive caches, or audience/tenant/object bypasses**.

## 39. Production runbook and anti-patterns for "expired tokens"

### 39.1. Pre-deployment review checklist

| Question | PASS evidence |
| --- | --- |
| Does the AS–RS contract clearly define expiry and `active`? | RFC 7662 contract tests |
| Is AS HTTP 200 distinguished from `active:true`? | Test `active:false` → reject |
| Is `exp` mandatory or optional in the RS profile? | Approved contract/policy version |
| Does NumericDate use seconds, not milliseconds? | Boundary/time-unit tests |
| Is `now=exp` rejected properly? | `Clock.fixed` test |
| Is clock sync/drift measured? | NTP monitoring, alarm thresholds |
| Is leeway bounded with risk acceptance? | Security review |
| Are expired tokens answered per Bearer semantics? | HTTP 401 `WWW-Authenticate` test |
| Do missing credentials avoid fake expired errors? | HTTP 401 challenge test |
| Is missing scope not called expired? | HTTP 403 `insufficient_scope` test |
| Do tenant/object denials avoid data disclosure? | 403/404 policy tests |
| Are AS timeouts prevented from becoming expired? | Fault injection and typed errors |
| Do AS introspection caller 401s avoid logging users out? | Client behavior tests |
| Do Clients avoid infinite refresh/retry? | Bounded single-flight/rotation tests |
| Are refresh tokens kept at Client/BFF, never sent to RS? | Endpoint/storage review |
| Is token endpoint `invalid_grant` handled separately? | AS token endpoint test |
| Does AS positive cache TTL stay within token `exp`? | Cache Expiry/Ticker tests |
| Does expired cache + AS outage avoid fail-open? | Stale-if-error negative test |
| Is revocation enforced within SLO? | Multi-RS/region revoke tests |
| Are wrong audience/issuer blocked even when token is active? | RS policy tests |
| Are DPoP/mTLS proofs still verified when token is unexpired? | Sender-bound negative tests |
| Is the proper Spring `SecurityFilterChain` used? | HTTP filter integration test |
| Do AS endpoints/Client secrets use HTTPS trusted config only? | TLS/secret management review |
| Do logs avoid leaking tokens/PII/credentials? | APM/gateway/AS trace inspection |
| Do metrics distinguish invalid vs. outage vs. scope denial? | Dashboards with low-cardinality tags |
| Is there a playbook for expiry spikes/AS outages? | Operational runbook and owner |

### 39.2. Runbook when 401 `invalid_token` spikes

**Step 1 — Confirm source and error form:**

1. Verify the RS actually returned `WWW-Authenticate: Bearer error="invalid_token"` rather than a gateway/Client mislabeling.
2. Compare **AS introspection `active:false` rate** against **RS local `exp` rejects**.
3. Check **AS 401/403 of the RS introspection caller** separately; do not merge into user `invalid_token`.
4. Correlate with **AS uptime/5xx/429/read timeouts**; do not assume all user tokens simultaneously expired.
5. Check **token issuance TTL changes**, clock skew, cache policy deploys, and grant/revocation events.

**Step 2 — Determine impact:**

6. Break down errors by Client type (mobile/BFF/service), RS, AS alias/region, and release version.
7. Check whether **Client refresh-token rotation** replay/reuse alerts increased.
8. Measure **401→refresh→401 loops**, retries, and AS token endpoint QPS.
9. Check whether route-level **403 scope/tenant** errors were mis-mapped to 401.
10. Check for **tokens expiring right as AS responses arrive**, or cache TTLs exceeding `exp`.

**Step 3 — Safe mitigation:**

11. Never enable allow-all or drop introspection to "reduce 401s."
12. Never expand expiry leeway or positive cache TTLs indefinitely.
13. Never disable TLS verification or send tokens to AS endpoints outside the trust registry.
14. Never wipe user sessions en masse before classifying the true error.
15. During an AS outage, fail closed and return operational errors per contract, bounding retry load.

**Step 4 — Recovery and post-check:**

16. Fix root cause in **AS state, clocks, Client rotation, caller auth config, or exception mapping**.
17. Run Bearer 401/403/503 integration tests plus negative expiry/scope tests.
18. Re-measure expiry/revocation SLOs, AS introspection latency, and Client refresh traffic.
19. Verify incident logs contain no raw access/refresh tokens or Client secrets.
20. Update runbooks, alerts, and contract tests to prevent regression.

### 39.3. Anti-patterns to eliminate

1. **"AS returns HTTP 200 means token valid."** No: `active:false` can accompany HTTP 200.
2. **"`active:false` definitely means expired."** No: revocation/unknown/caller policy can also cause inactive.
3. **"A token with a distant `exp` must be active."** No: it may be revoked early.
4. **"RS read timeout means token expired."** No: it is verification unavailable.
5. **"AS caller credential got 401 means Client access token expired."** No: two different authentication channels.
6. **"Expired token should return 403 insufficient_scope."** Wrong: there is no valid authenticated token.
7. **"Active token missing scope should return 401 invalid_token."** Usually wrong for Bearer semantics and Client behavior.
8. **"Missing Authorization header means token expired."** There is no credential to check.
9. **"All Bearer errors are invalid_request 400."** No: expired tokens are normally 401.
10. **"Expired refresh token means Resource Server returns invalid_grant."** Wrong: the AS token endpoint handles refresh grants.
11. **"Having no refresh token means the access token auto-renews."** No.
12. **"Clients must refresh after any 401 from any origin."** Risks loops/phishing/misrouting.
13. **"Parallel API calls should refresh in parallel for speed."** Can trigger rotation races.
14. **"AS token endpoint timeout definitely means invalid_grant."** No reliable AS response received.
15. **"Retry old refresh token infinitely after lost response."** Can trigger reuse detection.
16. **"`expires_in` is a claim RS can take from Client headers."** No: source must be trusted.
17. **"`exp` is milliseconds by Java default."** No: NumericDate is normally seconds.
18. **"Token is still valid when `now == exp`."** Not under a zero-leeway expiry policy.
19. **"`iat` acts as `nbf` automatically."** Not by default.
20. **"Clock skew can be fixed with several hours of leeway."** Opens a wide window of abuse.
21. **"AS `active:false` still passes if `exp` is in the future."** No.
22. **"`active:true` is accepted even if `exp` passed per RS contract."** No.
23. **"Missing `exp` grants a 10-year lifetime automatically."** No: the contract must be explicit.
24. **"Cache `expireAfterAccess` does not affect expiry."** Easily extends entries against policy.
25. **"AS outage permits using stale active:true forever."** Fail-open.
26. **"HMAC cache key automatically guarantees the token hasn't expired."** No: hashing does not verify state.
27. **"Unverified JWT payload `exp` is still trustworthy."** No.
28. **"Opaque tokens can be JWT-decoded to verify during AS errors."** No.
29. **"A new DPoP proof makes an old access token unexpired."** No.
30. **"Valid mTLS peer cert allows skipping `exp` check."** No.
31. **"Right scope means reading any tenant's objects."** No: object/tenant authorization is separate.
32. **"`@ControllerAdvice` always catches authentication errors before the controller."** No: security filters can process prior to MVC.
33. **"Adding a new `RestTemplate` bean automatically wires into Spring introspector."** Not unless wired explicitly.
34. **"Spring maps every AS timeout to 503 by default."** Cannot be assumed without testing.
35. **"Every 401 means the user must log in again immediately."** Not if the Client has a valid refresh, yet do not retry infinitely.
36. **"HTTP 503 will recover if Clients spam refreshes."** On the contrary, it can cause a cascade.
37. **"Logging raw tokens helps distinguish expired/revoked safely."** Tokens are credentials; do not log them.
38. **"Eliminating all 401s is the highest goal, even by skipping token checks."** Wrong: security invariants always take priority.
39. **"Tests using `opaqueToken()` prove RFC 7662 works."** No: fake principals can bypass networking.
40. **"A token expiring mid-request always has the same semantics for every business operation."** No: operation boundaries/commit policies must be defined.

## 40. Self-check questions, practical exercise, and key takeaways

### 40.1. Self-check questions

1. Why does **HTTP 200 from AS introspection** not mean the RS must allow the Client request?
2. According to RFC 7662, which field is **mandatory** in a successful introspection response?
3. Does an AS returning `{"active":false}` prove specifically that the token "expired"?
4. What causes besides expiry can make a token inactive?
5. Why should the RS not disclose "token revoked at time X" to arbitrary Bearer Clients?
6. For an opaque access token, where does the RS obtain `exp` if the token has no parseable claims?
7. How do `exp` and `expires_in` differ in where they appear and in their units?
8. Can `iat` substitute for `nbf` automatically without a contract?
9. With `exp=1000`, what are the decisions at `now=999`, `now=1000`, and `now=1001`?
10. What happens if a developer confuses Unix milliseconds with NumericDate seconds?
11. In what two directions can clock skew cause **false expiry** and **accept-after-expiry**?
12. Why is a very long leeway not a sustainable clock-fix measure?
13. How must a token with `active:true` and a past `exp` be handled if the contract mandates `exp`?
14. Why is `exp` optional in RFC 7662 yet can be mandatory in the orders API?
15. If a legacy AS omits `exp`, what architectural options does the RS have instead of guessing?
16. Does `invalid_token` belong to Bearer protected-resource errors or token-endpoint refresh errors?
17. When a request lacks Bearer, why should `error="invalid_token"` not be attached by default?
18. When a token is active yet lacks scope, why is `403 insufficient_scope` more appropriate than `401 invalid_token`?
19. When a Client sends a malformed Bearer, how does `invalid_request` differ from expiry?
20. By what rule should an object belonging to another tenant be denied, even when the token is unexpired?
21. Does AS introspection returning HTTP 401 due to a wrong RS secret make the user's access token expired?
22. What evidence about token validity does a read timeout during introspection give us?
23. Why might an AS outage need HTTP 503 rather than `401 invalid_token`?
24. Does Spring Security guarantee all AS timeouts are mapped to 503 automatically?
25. If a refresh token expires, at which endpoint does the Client see `invalid_grant`?
26. Why can a Client not send a refresh token to the RS to renew itself?
27. Does a 401 invalid_token guarantee the Client holds a valid refresh token?
28. How does single-flight refresh prevent refresh-token rotation reuse races?
29. If a refresh request succeeds at the AS yet the response is lost, what is the risk of retrying R1?
30. How should a service using `client_credentials` handle access token expiry differently from a user refresh flow?
31. How can Caffeine `expireAfterAccess` allow an expired token to keep being accepted?
32. Why must positive cache TTL be capped by `exp` and the revocation budget?
33. Can a cache miss during an AS timeout treat the token as valid because the cache previously held `active:true`?
34. How does DPoP `iat` differ from access token expiry?
35. How is an mTLS-bound token with a valid certificate yet past `exp` handled?
36. When an API has multiple Spring `SecurityFilterChain`s, what must be tested to confirm the expiry decorator runs?
37. Which parts of HTTP authentication can `@WithMockUser` and `opaqueToken()` skip?
38. In the case study, why did turning AS timeout into `401 invalid_token` trigger a refresh storm?
39. When a token expires between a long-running request and DB commit, what policy should govern it?
40. Which three metric groups must be separated to avoid confusing **invalid token**, **AS outage**, and **authorization failure**?

### 40.2. Practical exercise: designing an error contract for orders-api

Assumptions:

```text
Authorization Server:
  https://auth.example.test
Resource Server:
  https://orders.example.test
Token type:
  opaque access token (RFC 7662 introspection)
Access token lifetime:
  600 seconds
Resource routes:
  GET  /api/orders/{id}        -> orders.read
  POST /api/orders/{id}/refund -> orders.refund
Positive introspection cache:
  maximum 2 seconds, cap by exp and revocation budget
Spring:
  Boot 3.x / Security 6.x Servlet MVC
Clients:
  Mobile public client + confidential BFF + batch service
```

**Deliverables required:**

1. **Sequence diagram** illustrating Client→RS→AS when a token expires, with AS HTTP 200 `active:false` and RS HTTP 401 `invalid_token`.
2. **RFC 7662 table** showing mandatory fields, optional fields, and which fields orders additionally requires.
3. **Error matrix** for 401 missing token, 400 malformed bearer, 401 invalid/expired token, 403 missing scope, 403/404 order ownership denial, 503 AS outage, and 400 `invalid_grant` at the token endpoint.
4. **AS–RS expiry contract**: NumericDate unit, whether `exp` is mandatory, `nbf`, clock sync, and approved leeway.
5. **Spring `SecurityFilterChain`** with Bearer opaque introspection and route scope policies.
6. **`OpaqueTokenIntrospector` decorator** rejecting missing/invalid/expired `exp` and wrong issuer/audience without adding authorities.
7. **Unit tests** at `now=exp-1`, `now=exp`, and `now=exp+1` using `Clock.fixed`.
8. **HTTP integration tests** testing AS returning `active:false` and asserting `WWW-Authenticate: Bearer error="invalid_token"`.
9. **Fault injection tests** for AS read timeout, TLS failure, HTTP 401 from wrong RS caller secret, and AS HTTP 5xx; never labeling them user token expired.
10. **Cache tests** with TTL exceeding token remaining lifetime, AS outage after cache expiry, and token revoked before `exp`.
11. **Client policy** for mobile/BFF/batch, single-flight refresh, refresh rotation, retry budget, `invalid_grant`, and token endpoint outage.
12. **Telemetry/runbook** separating expired token, invalid/unknown, insufficient scope, AS dependency outage, and Client token refresh errors.

### 40.3. Evaluation criteria

A submission passes when:

- **Introspection HTTP 200** is not interpreted as a valid token when `active:false`.
- **No false expiry cause is disclosed** based solely on `active:false` or timeouts.
- **401 `invalid_token`** is reserved for invalid Bearer access tokens; **403 `insufficient_scope`** applies when the token is valid yet lacks permissions per contract.
- **Refresh grant `invalid_grant`** is handled separately at the AS token endpoint, never mixed with RS HTTP 401.
- Correct **time unit, `now >= exp` boundary, clock skew, and TTL bounded by exp/revocation**.
- **AS outage fails closed**, never caching or accepting unverified states.
- **Spring filters, method/object authorization, and sender-binding** all have negative tests.
- Clients do not refresh infinitely, and do not amplify **rotation reuse** or retry storms.
- Responses, logs, and metrics contain no raw bearer tokens, refresh tokens, or RS/Client secrets.

**Remember:** When an **opaque access token expires**, the Resource Server usually receives **introspection HTTP 200 with `{"active":false}`** from the Authorization Server, then rejects the protected request with **HTTP 401 and Bearer `invalid_token`** per RFC 6750. Yet **`active:false` does not prove expiration alone**; it can reflect revocation, an unknown token, or AS/caller policy. Clearly distinguish **expired token**, **active token lacking scope (403)**, **malformed Bearer request (400)**, **AS introspection timeout/5xx (verification unavailable, must fail closed)**, and **refresh-token `invalid_grant` at the AS token endpoint**. When the RS uses `exp` from verified metadata, it must handle **NumericDate, the `now >= exp` boundary, clock skew, and cache TTLs within the expiry/revocation budget** properly; never let a cache hit, DPoP/mTLS proof, or AS error "resurrect" a token. **Accurate error semantics are part of security: they preserve authentication boundaries, guide sensible Client refreshes, and help operations diagnose real incidents.**
