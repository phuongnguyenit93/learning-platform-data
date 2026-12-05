# Expired State

**Chapter:** Token state  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, **expired** is the state of a token that **has passed the validity end time** specified by the Authorization Server (AS). If the token carries access rights as an **opaque access token**, the token string itself cannot tell the Client or Resource Server (RS) when the token expires. The AS manages authoritative state; the RS usually queries the AS using **OAuth 2.0 Token Introspection (RFC 7662)** and only accepts tokens that remain active per policy.

An **expired token is no longer permitted to access resources**, even if the Client still holds the string, the user has not logged out, or old metadata previously showed sufficient scope. Checking expiration is especially important with bearer tokens: anyone holding a valid token can try to use it, so expiration limits how long a leaked token can be abused.

**Do not equate `expired` with `revoked`, `inactive`, or a failed introspection call.** This lesson explains the exact expired condition, how the AS determines state, RS checking via introspection, time/cache mistakes, and how to handle expired tokens.

## 1. What state is expired?

Suppose an AS issues an opaque access token at 09:00 UTC and sets a 10-minute validity period. The token may be valid at 09:05 but **no longer valid from 09:10**, unless the system has another defined policy. Typically, the boundary is expressed as:

```text
issued_at  = 09:00:00 UTC
expires_at = 09:10:00 UTC

09:09:59  → chưa hết hạn (nếu các điều kiện khác đều đạt)
09:10:00  → expired
09:10:01  → expired

expired = now >= expires_at
```

In a metadata model carrying a Unix timestamp `exp` claim, the corresponding check condition is **`now >= exp`**. At the exact time `exp`, the token **has expired**, not having one extra second.

### Important properties

- **Expired is a time-based evaluation result:** the AS can compute it from `expires_at` whenever needed, without necessarily running a background job to change a `status` column at the exact second the token expires.
- **Expiration does not mean the record is deleted:** the AS may keep metadata for some time for auditing, anomaly detection, or policy-driven cleanup. A remaining record **does not revive the token**.
- **Expired does not auto-renew:** even if the Client keeps requesting, the RS must not extend validity. The Client must obtain a **new** token via a valid grant if still permitted.
- **Expiration is a limit independent of permissions:** a token with sufficient scope/audience that is expired still cannot access resources.
- **Do not confuse expired with connection failure:** an AS timeout only indicates the state **cannot yet be verified**, not proving the token has expired.

OAuth 2.0 does not require every AS to store a column with the exact string `expired`. A system may store `active`/`revoked` states and derive expired from `expires_at`. **What must be ensured is that the verification decision does not accept expired tokens**, regardless of how state is stored.

## 2. Distinguishing expired, revoked, inactive, and not yet valid

These concepts can produce the same **deny access** result, but their causes and operational behaviors differ:

| Concept | Meaning | Necessarily caused by `exp`? | Typical introspection result |
|---|---|---|---|
| **Expired** | Reached/exceeded the validity end time. | **Yes**, if the AS uses `expires_at`/`exp` to bound lifetime. | `active: false`. |
| **Revoked** | AS/authorized subject actively invalidated the token before or regardless of expiration. | No. | `active: false`. |
| **Not yet valid** | Token has not reached its `nbf` validity start time if present. | No, related to `nbf`. | `active: false` in time-evaluating designs. |
| **Unknown token** | AS does not recognize the token string or finds no state. | No. | `active: false`. |
| **Inactive** | Conclusion that the token is not currently active per AS. | May be due to expired, revoked, or another cause. | `active: false`. |
| **Introspection error** | RS cannot query AS, is denied permission, or receives invalid data. | Cannot be inferred. | **No reliable introspection result**. |

A token can be **both expired and revoked** if it was revoked and then passed its expiration time. The AS is not required to disclose the detailed reason to the RS; **`active: false` is enough for the RS to deny**.

### Simple state model

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Usable: Đã tới nbf và chưa hết hạn
    Issued --> Expired: now >= exp
    Issued --> Revoked: AS thu hồi
    Usable --> Expired: now >= exp
    Usable --> Revoked: AS thu hồi
    Revoked --> [*]: Hết thời gian lưu giữ
    Expired --> [*]: Hết thời gian lưu giữ
```

The diagram illustrates **decision conditions**, not the only state model OAuth 2.0 requires an AS to implement. If a token has no `nbf`, it may be eligible to be active immediately upon issuance. If a token is revoked after already expiring, the introspection conclusion remains inactive; a practical state diagram may allow multiple concurrent state flags.

**What must not be done:** checking only `status == "active"` in the database while ignoring `expires_at`. A record with an active flag whose expiration has passed must still be denied.

## 3. AS stores expiration and determines expired

When creating an opaque access token, the AS typically:

1. Verifies the grant, Client, and issuance conditions.
2. Determines scope, audience, and lifetime according to policy.
3. Generates a high-entropy token string using CSPRNG.
4. Stores authoritative state with issuance/expiration timestamps and revocation info.
5. Only releases the token once the necessary state has been written consistently enough for verification.

Example of an **internal AS record**, not content embedded inside the opaque token:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_DEMO",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "scopes": ["orders:read"],
  "audiences": ["orders-api"],
  "issued_at": "2030-01-01T00:00:00Z",
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked_at": null
}
```

Data storage format depends on the AS: SQL, key-value, distributed state store, or another system. There is no RFC 7662 requirement that metadata must use these exact internal JSON fields.

### Decision rules at the AS

```text
function token_is_active(record, now):
    if record is absent:
        return false
    if record.revoked_at is set:
        return false
    if record.expires_at is set and now >= record.expires_at:
        return false
    if record.not_before is set and now < record.not_before:
        return false
    if not policy_allows_token(record):
        return false
    return true
```

This is **policy pseudocode**. An AS may add checks for revoked grants, account status, token type, sender constraints, or RS introspection permissions. If a system permits tokens without an absolute expiration, there must be clear verification policies and usage limits; **do not default every token to never expiring just because `exp` is optional in RFC 7662**.

### Expiration does not require an instant state-update job

Suppose an expired-record cleanup job only runs hourly. A token expires at 09:10 and the record remains in the store until 10:00. **If the AS always compares `now >= expires_at` during introspection, the result is still correctly `active: false` starting at 09:10.**

Conversely, if the AS relies only on whether the record still exists in the store and the deletion process runs late, the token could continue being treated as valid past expiration. Garbage collection is a storage operation; **time verification is security logic**.

## 4. How is expired reflected in the introspection response?

RFC 7662 defines an endpoint for the RS to check token state. With opaque tokens, the RS typically sends a POST form over HTTPS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

The AS must authenticate/authorize the introspecting party. `token_type_hint` is an optional hint, not proof of a valid token. The AS and RS must use a configured trusted endpoint; do not take the introspection URL from the Client.

### Active token

If at the time the AS evaluates, the token is unexpired and other conditions pass, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893456000,
  "exp": 1893456600
}
```

The two numeric timestamps above represent a 600-second token lifetime between `iat` and `exp`. They are **illustrative Unix epoch seconds**, not an active token at the moment the reader accesses this lesson.

### Expired token

When the AS determines the token is no longer active because the expiration time has passed, the typical response is:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 does not mean the token is valid.** It only states that the introspection request was processed by the AS. The RS must check that **`active` is a Boolean**, and deny the token if it is `false`. The AS typically does not disclose expiration time/identifiers for inactive tokens to prevent probing information.

### Must the AS return a `status: "expired"` field?

**No.** RFC 7662 does not define a standard status field named `status` with value `expired`. The standard mechanism the RS relies on is **`active`**. An AS may have custom extension fields for operations, but uncontracted extension fields must not replace checking `active`.

An expired, revoked, or nonexistent token can all be represented by `{"active":false}`. This is both simple for the RS and reduces disclosure of denial reasons.

### What if the AS returns `active: true` while `exp` has passed?

This is a sign of **inconsistency between the state conclusion and time metadata**. The RS should not allow the token just because it sees `active: true` when `exp`, if present and trusted, has already expired under verification policy.

If `exp` is **absent**, the response is not automatically non-compliant: RFC 7662 treats `exp` as optional. The AS–RS contract must decide whether the API requires receiving `exp` or can trust online `active` evaluation without knowing the absolute expiration. **Do not fill in an infinite expiration or cache infinitely** for a token missing `exp`.

## 5. Client sees expiration differently from RS

In an OAuth 2.0 token response, the AS typically returns `expires_in`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in` is a **duration in seconds** in the token issuance response; it is not a Unix timestamp. Meanwhile, `exp` if provided in an introspection response is an **absolute point in time** in Unix epoch seconds.

| Information | Who typically uses it? | Proper usage |
|---|---|---|
| `expires_in = 600` | OAuth Client. | Estimate when to refresh or request a new access token. |
| `exp = 1893456600` | AS/RS via introspection; also often a JWT claim. | Check absolute timestamp. |
| `active = false` | RS receiving from AS. | Deny token; no need to know specific cause. |
| `revoked_at` | Internal AS state if present. | Early revocation or audit management; RS usually does not receive directly. |

The Client may think the token is still valid according to `expires_in` while the RS still rejects it because the token was revoked. The reverse is also important: **the Client must not extend a token itself by incrementing a local TTL counter**. The AS is the source that decides validity.

### Can an expired access token be refreshed?

**A new access token can be requested** if the Client holds a **valid refresh token** and the AS allows that grant. However, **a refresh token is a separate credential** with its own expiration and revocation/rotation policy; it does not make the old expired access token active again.

If the Client has no refresh token or the refresh token is no longer valid, a new grant may need to be performed, such as Authorization Code + PKCE via browser per policy. With Client Credentials, the Client can request a new token using its application credentials. **Do not send a refresh token to the RS** in place of an expired access token.

## 6. Time: `exp`, `nbf`, `iat`, and clock skew errors

Time fields have distinct semantics:

| Field | Meaning | Typical check |
|---|---|---|
| **`exp`** | Validity end time. | `now >= exp` ⇒ expired. |
| **`nbf`** | Validity start time, if used by AS. | `now < nbf` ⇒ not yet valid. |
| **`iat`** | Time the token was issued. | Audit/logic reference per policy; **does not replace `exp`**. |
| **`expires_in`** | Validity duration returned to Client. | Schedule usage/refresh on Client, does not prove token active to RS. |

An introspection response per RFC 7662 only requires `active`; time fields are optional. If the AS/RS requires `exp` as an API security condition, **wrong type or missing `exp` must lead to denial**, never assuming the token is permanent.

### Watch time units

RFC 7662 `exp` is in **Unix epoch seconds**. Some platforms return time in **milliseconds**:

```typescript
// JavaScript Date.now() dùng milliseconds.
const nowMillis = Date.now();
const nowSeconds = Math.floor(nowMillis / 1000);

// ĐÚNG: so giây với giây.
const expired = nowSeconds >= introspection.exp;

// SAI: so milliseconds với exp tính bằng giây.
// const expiredWrong = Date.now() >= introspection.exp;
```

At the exact time `now === exp`, the correct result is **expired**. Do not use `now > exp` as the expiration condition because that opens a loose window right at the end boundary.

### AS and RS clocks can drift

In distributed systems, AS and RS clocks can drift by a few seconds. An RS clock running fast may deny early; running slow may create the risk of accepting expired tokens if relying only on local checks.

**Synchronize clocks**, monitor drift, and agree on a bounded tolerance policy. Tolerance (clock skew/leeway), if used, must be an explicit security decision; **do not add large leeway just to reduce user errors**. For high-risk APIs, one may choose conservative checks or subtract a safety margin from the usable window.

To compare `exp`, the RS needs real UTC wall-clock time. To measure cache TTL, timeouts, and elapsed intervals, a **monotonic** clock can be used. The two clock types have different origins; do not compare a monotonic value directly against Unix epoch.

## 7. Introspection cache and the risk of allowing expired tokens

The RS often caches introspection results to reduce AS calls and latency. However, **an `active: true` result is a state snapshot at a point in time**, not a license for the token to stay active forever.

Suppose:

1. At 09:09:50, the RS introspects a token and receives `active: true`, `exp=09:10:00`.
2. The RS has a default cache configuration of 60 seconds.
3. At 09:10:05, the Client resends the token.

If the RS uses the positive cache for the full 60 seconds without regard to `exp`, an expired token can still be accepted. **This is a security vulnerability.**

### TTL bounding formula

When the AS **permits** caching introspection results and a valid `exp` is present:

```text
remaining_lifetime = max(0, exp - now)

effective_cache_ttl = min(
    local_policy_ttl,
    AS_permitted_cache_ttl,
    remaining_lifetime
)

if response_has_cache_control_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` in the pseudocode is a limit from headers/contract if any, **not a mandatory RFC 7662 field**. The RS must obey `Cache-Control: no-store`; do not cache responses that the AS forbids storing. If `exp` is absent, an authoritative finite TTL policy or per-request introspection is needed, never infinite caching.

### Example TTL calculated in seconds

Suppose currently `now=1893456590` and `exp=1893456600`: the token only has **10 seconds** remaining. If RS policy allows 30-second caching and AS permits it, the positive cache duration **must not exceed 10 seconds**. An additional safety margin can be subtracted to account for network delay or clock skew, but never add minutes to "avoid expiring mid-request".

When the cache TTL expires, the RS must look up again or deny access if unable to verify. Even if a cache entry has not yet been evicted on time, the RS should **re-check `exp` upon use** to avoid allowing past expiration due to eviction bugs.

### Revocation occurring before expiration

If the AS revokes a token before `exp` while the RS is caching `active: true`, the RS may not see the new state until TTL expires or it receives a cache invalidation event. Therefore there are **two limits that must be respected**:

- **Remaining lifetime of the token**: do not cache past `exp`.
- **Acceptable revocation lag**: cache TTL may have to be *much shorter* than the token's remaining lifetime.

For particularly sensitive APIs, one can introspect on every request, reduce TTL, or use a reliable invalidation mechanism. Revocation lag is a **measurable architectural metric**, not a promise automatically granted when using opaque tokens.

## 8. How should a Resource Server handle expired?

An RS can verify in the following sequence:

1. Accept **a single** bearer token in the `Authorization` header; do not take tokens from leaky or ambiguous locations.
2. Obtain the introspection response from the configured AS, or a cache **that is still valid and permitted for use**.
3. If introspection has a network/HTTP error or untrusted JSON, **do not grant access**; do not assume the token is active.
4. Check `active` is exact Boolean type. If `false`, deny the token.
5. If `exp` is present, check data type and the `now >= exp` boundary. If the contract requires `exp` and it is missing, deny.
6. Check `nbf` if present, audience, scope, issuer/tenant, and sender binding per policy.
7. Finally check authorization on the specific resource before returning data.

### Decision pseudocode

```text
function authorize_read_order(request, order_id):
    token = extract_single_bearer_token(request)
    if token absent_or_malformed:
        return 401

    lookup = trusted_introspection_or_permitted_valid_cache(token)
    if lookup.network_error or lookup.protocol_error:
        return 503                   # Không có bằng chứng mới đáng tin

    result = lookup.json
    if result.active is not boolean_true:
        return 401

    now = trusted_utc_epoch_seconds()
    if result.exp is present:
        if not valid_numeric_epoch_seconds(result.exp):
            return 401
        if now >= result.exp:
            return 401              # Token đã expired
    else if API_policy_requires_exp:
        return 401

    if result.nbf is present and now < result.nbf:
        return 401
    if not expected_audience(result.aud, "orders-api"):
        return 401
    if not has_exact_scope(result.scope, "orders:read"):
        return 403
    if not sender_binding_valid_if_required(request, result):
        return 401
    if not can_read_order(result.sub, order_id):
        return 403

    return order_data(order_id)
```

This is **pseudocode**, not a production implementation. The RS must also validate data types of all required fields, `nbf`, issuer/tenant, protect cache keys, handle clock skew, rate limit requests, and handle connection errors. Do not use a Client-claimed `exp` value to decide opaque token expiration.

### Common HTTP codes

| Case | Typically appropriate API response |
|---|---|
| Access token expired or AS returned `active: false`. | **401 Unauthorized**, with `WWW-Authenticate: Bearer` per RFC 6750 when appropriate. |
| Token active but lacking scope or resource permission. | **403 Forbidden**, optionally with `insufficient_scope` per RFC 6750. |
| AS introspection timeout, HTTP/JSON error, no valid cache. | **503 Service Unavailable** or dependency error code per contract, not turning timeout into `active: true`. |

Example of an expired token rejected:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Do not return an `error_description` containing timestamps, `sub`, or detailed revocation reasons to an unauthorized party. Logs should only contain **non-secret** error codes/trace IDs, not raw bearer tokens.

## 9. What should the Client do when an access token expires?

The Client has two distinct tasks: **limit failing requests** and **respect RS/AS conclusions**.

### Proactively before expiration

The Client typically reads `expires_in` when receiving a token, records the response time, and can request a new token **a short margin before expiration**. The refresh margin helps avoid requests starting while the token is valid but processing until the token has expired.

For example, if a token lives 10 minutes, the Client may proactively refresh about 30 seconds early per policy. **Early refresh does not change the `exp` of the old token**, and the AS can still revoke the token before that time.

### Handling HTTP 401 after token rejection

If the RS returns 401 due to `invalid_token`, the Client can:

1. Stop using the rejected token.
2. If holding a valid refresh token and allowed by the AS, perform refresh via the token endpoint; store the new token securely.
3. If unable to refresh, initiate an appropriate grant (such as Authorization Code + PKCE for user-facing apps).
4. Retry requests only within limits and according to the **idempotency of the business operation**; do not automatically resend side-effecting operations without evaluation.

**Do not retry infinitely upon receiving 401.** If new tokens keep getting rejected due to wrong audience/scope/config, a refresh loop will not solve the problem.

### Refresh tokens also have their own lifecycle

A refresh token is not an access token; it can expire or be revoked/rotated according to AS policy. If a refresh token is no longer valid, the token endpoint typically returns `invalid_grant`. The Client must not send refresh tokens to the RS.

With refresh token rotation, **single-flight refresh** should be used to prevent concurrent requests from using the same old refresh token. Losing connection after the AS has rotated the token can leave the refresh outcome uncertain; do not blindly retry the old token if the AS has no safe recovery mechanism.

## 10. Common expired implementation bugs

| Mistake | Consequence | How to avoid |
|---|---|---|
| Checking only that the token record exists, without comparing expiration. | Tokens still in the store past expiration are treated as active. | Compute `now >= expires_at` on verification; separate garbage collection. |
| Using `now > exp` instead of `now >= exp`. | Opens a gap right at the expiration boundary. | Apply the exact strict boundary. |
| Comparing Unix epoch seconds with `Date.now()` milliseconds. | Token is considered expired almost immediately. | Convert to the same unit. |
| Treating `expires_in` as a timestamp. | Miscalculates token lifetime, refreshes incorrectly. | `expires_in` is duration; `exp` is absolute timestamp. |
| Reading an opaque token as a JWT to find `exp`. | Trusts an unguaranteed structure. | Use AS/introspection per contract. |
| Treating `active: true` as enough to pass all checks. | Wrong audience/scope or `exp`-expired tokens pass the API. | Independently check mandatory constraints. |
| Caching `active: true` past `exp`. | Allows expired tokens. | Cache TTL must not exceed remaining lifetime; check `exp` on cache use. |
| Ignoring `Cache-Control: no-store`. | Stores state even when AS forbids caching. | Respect cache directives and AS contract. |
| Treating access token expiration as full SSO session expiration. | Unnecessarily forces user to re-login. | Distinguish access, refresh, and session. |
| Treating introspection timeout as expired token. | Mishandles error type and may cause Client login loops. | Distinguish token state from dependency failures. |
| Adding excessive clock skew to avoid 401s. | Uncontrolled acceptance of tokens past expiration. | Synchronize clocks, bound tolerance, and test boundaries. |

## 11. Testing expired boundaries

When testing an RS using introspection, do not only test one "valid" token and one "invalid" token. Test time and state boundaries:

| Case | Expectation |
|---|---|
| `now = exp - 1`, `active: true`, valid audience/scope. | Passes time check; continues permission checks. |
| `now = exp`, even if `active: true`. | **Denied** due to expiration per `exp`. |
| `now = exp + 1`. | Denied. |
| `active: false` while `exp` is still in the future. | Denied; may have been revoked early. |
| `active: true`, `nbf > now`. | Denied because validity start time has not arrived. |
| `exp` is string or `null` when contract requires number. | Do not grant access due to mistyped metadata. |
| Missing `exp`, RS requires this field. | Do not grant access, alert contract error. |
| Missing `exp`, RS only requires online `active` per trusted contract. | May decide for current request; do not infer infinite caching. |
| Token has 5 seconds left, cache configured for 60 seconds. | Positive cache at most 5 seconds (or shorter). |
| Token expired while record not yet deleted by cleanup job. | AS still returns `active: false`. |
| AS revokes token before `exp`, RS holds 20-second positive cache. | Measure revocation lag per TTL/invalidation; do not promise instant revocation. |
| Introspection timeout, cache expired. | Fail closed; do not return resource. |
| Client has valid refresh token and expired access token. | Can obtain new access token per policy; old token does not revive. |

### Case scenarios

**Scenario A — Slow token deletion job.** Token store records `expires_at=09:10` but the record is only deleted at 10:00. At 09:30, the RS introspects the token. **Correct result:** `active: false`, because expiration must be verified by time, not by data cleanup schedule.

**Scenario B — Cache causes over-expiration.** AS returns `active: true` when token has 8 seconds left. RS caches for 60 seconds. After 30 seconds, RS still allows it. **Bug:** cached past remaining token lifetime; must block via `exp` and never use cache past TTL.

**Scenario C — Logout and token.** User logs out of the application while the access token has 5 minutes left. Can we conclude the token is expired? **No.** Logout/revocation must be designed separately; expired is tied to a time boundary.

**Scenario D — AS network failure.** RS receives no introspection response, Client claims token is unexpired. Can data be returned? **Not by default.** RS may only rely on trusted AS evidence or permitted unexpired cache; if unavailable, fail closed.

## 12. Takeaways

- **Expired** means a token has reached/exceeded its validity end time: with trusted `exp`, **`now >= exp`**.
- For **opaque access tokens**, expiration information resides at the AS; RS typically verifies via **RFC 7662 introspection**, not by reading the token string.
- **Expired, revoked, inactive, and introspection errors are distinct.** Introspection may return `active: false` for many reasons, while a network error is not proof of an inactive token.
- **`active: true` is not enough to grant access**; RS still checks expiration when metadata is present, audience, scope, and data permissions.
- **`expires_in` is a duration** in the token response, **`exp` is an absolute timestamp**. Do not confuse milliseconds/seconds units.
- **Introspection cache must not exceed token expiration** and must respect `no-store`, revocation lag, and the AS contract.
- **An expired token must not be "resurrected"**; the Client must obtain a new token via a valid grant and protect any issued refresh token.

### Standard documents

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
