# The iat Field

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of **`iat` (issued at)** in an **OAuth 2.0 Token Introspection** response and why this field is **optional** per RFC 7662.
- Read `iat` accurately as a **timestamp in seconds since the Unix epoch**, distinguishing it from milliseconds, local time, and token lifetime.
- Distinguish `iat` from **`exp`**, **`nbf`**, **`expires_in`**, **`auth_time`**, and database record creation times.
- Describe how the Authorization Server (AS) stores and returns the issuance time of an **opaque access token**, while the Resource Server (RS) uses that data under a trusted policy.
- Know when `iat` can support **maximum token age limits**, **auditing**, or **incident troubleshooting**, and when `iat` **must not** replace checks for status, scope, or audience.
- Design parsing, caching, and error handling for introspection responses when `iat` is present or missing, including clock skew and revoked tokens.

## 1. What is `iat`?

In OAuth 2.0, a **Client** is issued an access token by the **Authorization Server (AS)** to send to a **Resource Server (RS)**. When the access token is **opaque**, the RS typically cannot read metadata from the token string itself. Instead, the RS can use the AS's **introspection** endpoint per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

The **`iat`** field stands for **issued at**: **the time the token was issued**. In the introspection response, RFC 7662 describes `iat` as **an integer timestamp, measured in the number of seconds since 01/01/1970 UTC**, referencing the *issued at* concept of JWT in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519).

Illustrative introspection response example:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1700000000,
  "exp": 1700000600,
  "token_type": "Bearer"
}
~~~

In this example, `iat = 1700000000` corresponds to **14/11/2023 22:13:20 UTC**; `exp = 1700000600` is **10 minutes later**. Both timestamps are only used to illustrate calculation, **not a token currently active on today's date**. The **`active: true`** value in the JSON snippet is a hypothetical example at a point when the token is still valid.

**Core point:** `iat` tells **when the token was issued**. It does **not** by itself answer **whether the token is still valid**, **whether it has been revoked**, **whether the Client has sufficient scope**, or **whether the RS is permitted to serve the current resource**.

### Is `iat` required?

**No.** Per RFC 7662, a successful introspection response must contain the Boolean **`active`** field; **`iat` is optional metadata**.

A valid response can simply be:

~~~json
{"active": true}
~~~

or:

~~~json
{"active": false}
~~~

Therefore, systems **must not assume every AS returns `iat`**. If the RS needs `iat` to enforce a mandatory policy, the integration team must agree with the AS on presence, data type, semantics, and handling of the missing field. If `iat` is only used for auditing or internal display, its absence may be permitted.

## 2. Where does `iat` sit in the opaque token flow?

Consider an example system:

| Role | Component | Responsibility |
|---|---|---|
| **Client** | shopping-web | Requests access token and sends token to API. |
| **Authorization Server** | auth.example.test | Issues tokens, stores metadata such as `iat`, `exp`, scope, audience, status. |
| **Resource Server** | orders-api | Receives Bearer token, queries introspection, then checks permissions. |
| **Resource Owner** | user-42 | User holding authority over orders when the flow requires user authorization. |

An AS design may issue an unguessable **opaque token handle** and store metadata in a separate state store:

~~~text
access_token  = opq_8Gk2aN7vT4mP9qX1  # chỉ là dữ liệu giả
client_id     = shopping-web
subject       = user-42
scope         = orders:read
audience      = orders-api
issued_at     = 2023-11-14T22:13:20Z
expires_at    = 2023-11-14T22:23:20Z
status        = active
~~~

The AS may not store the plaintext Bearer token, storing a cryptographic lookup key of the token instead. **How records are stored, column names, and token format are not mandated by RFC 7662**. The `issued_at` timestamp in the record can be converted by the AS into `iat` when returning introspection.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant TS as Token Store
    participant RS as Resource Server (orders-api)

    C->>AS: Xin access token qua grant được phép
    AS->>AS: Ghi nhận thời điểm phát hành
    AS->>TS: Lưu token/lookup key, iat, exp, quyền và trạng thái
    AS-->>C: Opaque access token + expires_in
    C->>RS: Authorization: Bearer <opaque-token>
    RS->>AS: Introspection (RS được xác thực)
    AS->>TS: Tra cứu token và trạng thái
    TS-->>AS: Metadata + iat của token
    AS-->>RS: active: true, iat, scope, aud, exp... nếu được phép
    RS->>RS: Kiểm tra trạng thái, thời gian và quyền
    RS-->>C: Trả dữ liệu hoặc từ chối
~~~

**Two important points in the diagram:**

1. **When the AS issues the token:** `iat` is determined by the issuance time.
2. **When the RS introspects:** the AS returns token metadata at inspection time, which may include the `iat` **recorded since issuance**.

Thus, when the RS introspects the token at 10:05 and introspects again at 10:06, **`iat` of the same token usually does not change**. This value is **not the time the AS answered the introspection query**.

If the Client is issued **a new access token** after refreshing or performing a new grant, the new token has its own issuance time. Do not keep the old token's `iat` as the new token's `iat` if the contract defines issued-at per token.

## 3. Time Representation of `iat`

### 3.1. Unix timestamp in seconds

The Unix epoch starts at **1970-01-01T00:00:00Z**. With `iat`, the AS and RS exchange seconds since the epoch, rather than sending a standard string date such as `"14/11/2023"`.

Example:

~~~json
{"iat": 1700000000}
~~~

Corresponds to:

~~~text
UTC:              2023-11-14T22:13:20Z
Asia/Ho_Chi_Minh: 2023-11-15T05:13:20+07:00
~~~

This is **the same point in time**, only displayed in two timezones. The timestamp does not change with the RS's timezone; only **its presentation** changes.

**Do not confuse seconds with milliseconds:**

~~~text
iat đúng đơn vị giây:      1700000000
Mốc đó nếu viết mili giây: 1700000000000
~~~

Mistaking milliseconds for seconds pushes the time far into the future; treating seconds as milliseconds makes the token look issued in the 1970s.

### 3.2. Conversion in JavaScript

A pure JavaScript example to display the `iat` timestamp:

~~~javascript
const response = { active: true, iat: 1700000000 };

if (
  response.active === true &&
  Number.isSafeInteger(response.iat)
) {
  const issuedAtUtc = new Date(response.iat * 1000);
  console.log(issuedAtUtc.toISOString());
  // "2023-11-14T22:13:20.000Z"
}
~~~

**`Date` in JavaScript takes milliseconds**, so `iat` must be multiplied by 1,000 before conversion. In other languages, use a time conversion function that accepts **seconds** directly.

The example above is for **displaying time**, not code for granting API access. Before relying on `iat` for security, the RS needs to validate the response from a trusted AS, data type rules, time range, and business contract.

### 3.3. Data type and abnormal values

In an **introspection response**, RFC 7662 describes `iat` as an **integer timestamp**. JSON strings like `"1700000000"`, Boolean values, or objects should not be arbitrarily accepted as substitutes without a transparent conversion contract.

| Received data | Assessment |
|---|---|
| `"iat": 1700000000` | Integer in seconds; check range and context. |
| `"iat": "1700000000"` | **String**, not matching the described integer type; do not silently treat as valid for security policy. |
| `"iat": 1700000000000` | Looks like **milliseconds** or abnormal value; do not auto-fix via division to grant access. |
| `"iat": null` | Not equivalent to a valid `iat`; check contract or treat field as unusable. |
| Missing `iat` | Compliant with RFC 7662 if policy does not require this field. |
| `"iat": -1` | Negative seconds before epoch are mathematically representable, yet highly unusual for modern access tokens; RS policy must check. |
| `"iat": 999999999999` | Abnormal timestamp; review system bounds, data types, and unit mismatch risk. |

**Standards distinction:** RFC 7519 defines *NumericDate* in JWT as a numeric value representing seconds from epoch that may have a non-integer fractional part in general semantics; **RFC 7662 specifically describes introspection's `iat` as an integer timestamp**. Do not mix the two schemas when building parsers.

## 4. How Does `iat` Differ from `exp`, `nbf`, `expires_in`, and `auth_time`?

This is the most important section for avoiding wrong security conclusions from a timestamp.

| Field | Meaning | Common unit/source | What can be inferred? |
|---|---|---|---|
| **`iat`** | Time **the token was issued**. | Unix seconds; AS metadata returned in introspection if present. | When the token was issued, token age relative to current clock. |
| **`exp`** | Time **the token expires**. | Unix seconds; optional in introspection. | Token must not be used at or after the expiration point per policy. |
| **`nbf`** | *Not before*: earliest time the token **is permitted to be used**. | Unix seconds; optional. | Token must not be accepted before the allowed time. |
| **`expires_in`** | Number of seconds the token remains valid at the time of the **token endpoint** response. | Relative duration, e.g., `600`. | Client has basis to compute when to request a new token. |
| **`auth_time`** | Time **the user authenticated**, used in OIDC context when applicable. | Usually Unix seconds per OIDC; not a mandatory RFC 7662 introspection field. | Helps check recency of user authentication when system requires it. |
| **Internal `created_at`** | Time **the system created the storage record**. | Depends on database and application. | Does not necessarily match token issuance time. |
| **Introspection time** | When the RS queries the AS and receives a response. | RS/AS system clock. | Not the token's `iat`. |

### Example of `iat`, `nbf`, and `exp`

Suppose:

~~~json
{
  "active": true,
  "iat": 1700000000,
  "nbf": 1700000060,
  "exp": 1700000600
}
~~~

One interpretation in this illustrative scenario:

- **22:13:20 UTC** — token was **issued** (`iat`).
- **22:14:20 UTC** — token **becomes eligible for use** per `nbf`.
- **22:23:20 UTC** — token **expires** per `exp`.

A token being issued **does not mean it is immediately valid for use** if `nbf` or AS policy imposes restrictions. Conversely, an access token with `iat` from last year is not automatically expired just because it is "old" if no max-age policy exists and `exp`/status haven't been checked; however, that is a signal to review TTL design.

**Do not assume a universal rule forcing `iat <= nbf < exp` in all cases.** Many AS implementations generate timestamps in this logical order, yet the RS should not invent mandatory ordering relationships for every system. Instead, enforce the agreed AS/RS rules and reject metadata inconsistent with its own policy.

### Distinguishing `iat` and `auth_time`

Suppose a user logs in at **09:00**, then the system issues a new access token at **09:30**:

~~~text
auth_time = 09:00  # lần người dùng xác thực
iat       = 09:30  # lần phát hành access token này
~~~

If the RS needs to ensure **the user recently re-authenticated** before a sensitive operation, `iat` **does not prove that**. A Client can obtain a new access token via a refresh token without the user logging in again. For re-authentication requirements, a proper OIDC/AS mechanism and evidence are needed, such as `auth_time` or a properly protected **step-up authentication** step.

## 5. What Decisions Can `iat` Support?

### 5.1. Auditing and token lifecycle analysis

By looking at `iat`, operations teams can investigate:

- Was the token issued before or after a policy update?
- Why is a Client using a token issued long ago?
- What is the average age of tokens when the RS receives requests?
- Was an unusual batch of tokens issued clustered around an incident timeframe?
- How long is the gap between **issuance time** and **first time the token was used**?

However, never write **raw Bearer tokens** to logs to trace `iat`. Use request IDs, Client IDs, permitted metadata, and protected internal identifiers. If token correlation across multiple requests is needed, use a safely derived identifier key and restrict access rights.

### 5.2. Maximum token age

Some sensitive APIs may enforce an extra policy: a token must not be older than **N seconds since issuance**, even if the AS still returns `active: true`.

Example:

~~~text
now = 1700000240
iat = 1700000000
tokenAgeSeconds = now - iat = 240  # 4 phút

policyMaxAge = 300  # 5 phút
=> token đạt điều kiện tuổi tối đa
~~~

If `now` is `1700000360`, token age equals **360 seconds**, exceeding 300 and **failing the max-age policy**.

Maximum token age can be useful when:

- The API enforces a maximum usage window shorter than the lifetime set by the AS.
- Policy wants to avoid reusing tokens issued too long before a critical action.
- The system has an explicit contract that `iat` is reliable and will be returned to the RS.

**Important condition:** This is a **Resource Server's own rule**, not a capability automatically provided by `iat`. The RS is still required to check **active**, audience, scope, expiration, and data authorization. A token age limit **does not prove the user just logged in** and does not replace token revocation.

### 5.3. Supporting "issued before incident cutoff" rules

Suppose an organization changes a security policy at **12:00** and wants the RS to reject tokens issued before that point. One implementation could compare `iat` with a trusted cutoff:

~~~text
if iat < policyEffectiveAt:
    rejectByLocalPolicy()
~~~

However, this approach is only viable if:

- The AS issues `iat` accurately and the RS receives it from a trusted source.
- All RS instances share the same policy cutoff, clock, rule version, and sync mechanism.
- There are rules for when `iat` is **missing**, **wrong type**, **in the future**, or **equal to the cutoff**.
- The system understands the policy scope clearly: per Client, per user, per tenant, or across the whole issuer.

**Do not use `iat` as the default single-token revocation mechanism.** An issuance timestamp cannot tell which token was stolen or revoked. When selective revocation is needed, prefer token/session state, permission versioning, denylists, or introspection reflecting policy-compliant revocation.

### 5.4. Monitoring clock and configuration anomalies

If the AS returns an `iat` far in the future relative to the RS, there may be:

- Unsynchronized AS/RS clocks.
- Confusion between **milliseconds** and **seconds**.
- Faulty data conversion pipeline or time library.
- Corrupted metadata or invalid token per policy.
- A request mistakenly reading data from another issuer/tenant.

The RS should not self-correct an abnormal value in a way that permits the token. For systems with token age rules, define an **allowed clock skew threshold** and clear error reporting. This tolerance limit must have a rationale and must not become a window for expired or indefinitely extended revoked tokens.

## 6. Things `iat` Cannot Prove

**A valid `iat` does not guarantee:**

1. The token is **active**: the AS may have revoked the token before `exp`.
2. The token is **unexpired**: requires `exp` or a reliable validity policy.
3. The token is **currently permitted for use**: must consider `nbf` and AS/RS conditions.
4. The token has **appropriate scope**: `iat` carries no permission info.
5. The token has **the right audience**: the token may have been issued for another API.
6. The subject has **permission on the resource**: business policy must be checked.
7. The user **just re-authenticated**: access token `iat` differs from `auth_time`.
8. The token **has not been stolen**: an attacker can hold a brand-new Bearer token and still use it if valid.
9. The Client is **truly the sender**: Bearer credentials can be replayed; sender-constrained tokens require additional binding proof.
10. The AS **never changes permissions**: authorization data can change during the token's lifetime per policy.

In opaque token systems, the AS can use `iat` for metadata, but **`active` and policy constraints are the essential inputs** for the RS to evaluate the token.

## 7. Processing Flow at the Resource Server

A secure RS should never run `if (iat < now) allow()`. Instead, `iat` is only used **after obtaining a trusted introspection response** and as **an additional check**.

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B{"Có đúng credential?"}
    B -->|"Không"| C["401 hoặc lỗi cú pháp phù hợp"]
    B -->|"Có"| D["Introspection / cache còn hạn"]
    D --> E{"Có phản hồi tin cậy?"}
    E -->|"Không"| F["503 hoặc lỗi phụ thuộc<br/>Không cấp quyền"]
    E -->|"Có"| G{"active là Boolean true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng audience, thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Cần kiểm tra iat theo policy?"}
    J -->|"Có"| K{"iat hợp lệ và token đủ mới?"}
    K -->|"Không"| L["Từ chối theo policy<br/>Không tự cấp quyền"]
    J -->|"Không"| M["Kiểm tra scope và quyền dữ liệu"]
    K -->|"Có"| M
    M -->|"Không đạt"| N["403 hoặc 404 phù hợp"]
    M -->|"Đạt"| O["Xử lý request"]
~~~

**Not every RS needs a max token age limit.** The diagram illustrates an API choosing to apply this policy; if not applied, `iat` can be used purely for auditing or omitted.

### 7.1. Pseudocode with a token age policy

~~~text
authorizeOrderRead(request):
    token = extractBearerToken(request)
    if token missing:
        return 401 Unauthorized

    try:
        metadata = introspectOrUseValidCache(token, trustedAS, "orders-api")
        requireValidIntrospectionSchema(metadata)
    catch timeout, as_auth_error, invalid_json, dependency_failure:
        return 503 Service Unavailable  // không có xác minh tin cậy

    if metadata.active is not exactly true:
        return 401 invalid_token

    if not matchesTrustedAudience(metadata, "orders-api"):
        return 401 invalid_token

    if metadata.exp exists and nowSeconds() >= metadata.exp:
        return 401 invalid_token

    if metadata.nbf exists and nowSeconds() < metadata.nbf:
        return 401 invalid_token

    // Chính sách bổ sung chỉ áp dụng cho endpoint nhạy cảm.
    if requiresMaxTokenAge(request.endpoint):
        if metadata.iat missing or not integerSeconds(metadata.iat):
            return rejectAccordingToMandatoryMetadataPolicy()

        age = nowSeconds() - metadata.iat
        if age < -allowedClockSkewSeconds:
            return rejectAccordingToTimePolicy()

        if age > maxTokenAgeSeconds:
            return rejectAccordingToTokenAgePolicy()

    if not hasScope(metadata.scope, "orders:read"):
        return 403 insufficient_scope

    if not isAllowedToReadOrder(metadata.sub, request.orderId):
        return 403 Forbidden

    return processRequest()
~~~

The code is **pseudocode**, not a runnable API/framework. It illustrates three independent decisions:

- **Token validity:** exact-type `active`, status, and time constraints.
- **Token age policy (optional):** `iat` meets maximum age if the endpoint requires it.
- **Authorization:** audience, scope, and data permissions enforced by the RS.

**Especially when `iat` is mandatory metadata**, if the field is missing/wrongly typed, **the request must not be allowed**. Returning HTTP 401, 403, or a dependency error must be defined by root cause and API contract; do not turn malformed JSON returned by the AS into a conclusion that "the Client intentionally used a revoked token".

### 7.2. Do not take `iat` from untrusted sources

The RS should only use `iat` from a **trusted AS** via authenticated introspection over TLS, or from a token verified by an equivalent mechanism. **Do not use**:

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer opq_example
X-Token-Issued-At: 1700000000
~~~

where `X-Token-Issued-At` is set by the Client itself to determine validity. An attacker can modify that header to make the token look newer. If a gateway forwards verified context downstream to the RS via internal headers, the gateway–RS channel must be protected and Clients must not be able to spoof those headers.

## 8. How Does `iat` Relate to Introspection Caching?

**`iat` is not a cache TTL.** It only records when the token was issued. Cache TTL must rely on **cache policy** and **token expiration**, not computed by taking "an arbitrary duration minus `iat`".

Example of an RS with introspection caching:

~~~text
AS phát hành:     10:00:00  -> iat
RS introspect:    10:04:00  -> active: true
RS cache:         10:04:00 tới 10:04:20 (TTL 20 giây)
AS thu hồi token: 10:04:05
RS thấy thu hồi:  khi cache hết hạn và introspect lại
~~~

The token's `iat` stays **10:00:00** throughout the entire process. The RS does not update `iat` on every cache read or every re-introspection.

When the response has `exp`, the RS should cap positive result caching so it never exceeds token expiration:

~~~text
remaining = max(0, exp - currentTimeSeconds)
cacheTTL = min(configuredMaxTTL, remaining)
~~~

If the endpoint has a **maxAge** token age limit, the cache limit may need to be tighter:

~~~text
remainingUnderAgePolicy = max(0, (iat + maxAge) - currentTimeSeconds)
cacheTTL = min(configuredMaxTTL, remainingUnderExp, remainingUnderAgePolicy)
~~~

Here `remainingUnderExp` must be determined from `exp` if present. If the AS **does not return `exp`**, the RS must have an agreed finite TTL limiting mechanism; never infer an expiration date from `iat` alone.

**Caching `active: true` creates a revocation delay window:** if the RS caches for 30 seconds and the AS revokes a token right after the RS caches it, the RS may keep accepting the old token for nearly 30 seconds. `iat` does not help the RS detect on its own that the AS revoked the token while the cache is valid.

Cache keys must consider **AS/issuer, Resource Server, tenant, and introspection context** when returned data differs across callers. Never store verbatim tokens in logs/metrics or externally exposed cache keys.

## 9. `iat` and Clock Synchronization Incidents

A real system has many clocks: AS, RS, API gateway, data stores, and Client machines. When using `iat` to evaluate token age, determine which clock is trusted and the skew tolerance.

### Scenario A — AS is 20 seconds ahead of RS

~~~text
Thời gian thực:  10:00:00
AS clock:        10:00:20
RS clock:        10:00:00
iat do AS cấp:   10:00:20
RS thấy:         iat nằm trong tương lai 20 giây
~~~

Do not immediately conclude the token was forged just because `iat > now`; it could be clock skew. If policy allows up to 30 seconds skew, the RS can accept this difference for **the token age check**, **after** the token has been verified by the AS and all other checks pass.

However, **clock tolerance is not a license to ignore `active:false`, `exp`, or `nbf`**. For `exp`/`nbf`, a separate time validation policy aligned with the AS contract and API risk level is required.

### Scenario B — Milliseconds interpreted as seconds

The AS (or translation layer) returns:

~~~json
{"active": true, "iat": 1700000000000}
~~~

The RS thinks it is seconds, leading to an abnormal timestamp. **Do not guess and divide by 1,000 to allow the request** in a security policy; fix the data/integration contract and re-test.

### Scenario C — Incident cutoff with one-second resolution

Suppose an administrator wants to revoke all tokens issued **before 10:00:00**. Two tokens both have `iat = 10:00:00`, yet one token was actually issued **before** and one **after** the event within the same second. Comparing `iat < cutoff` cannot separate them.

For precise revocation decisions, use **session/token state or security version**, instead of comparing second-granularity timestamps alone. If policy accepts an uncertain window, document the scope and test it.

### Scenario D — Keeping old `iat` after issuing a new token

A refresh system may issue **a new access token** without the user logging in again. The `iat` of **the new access token** should reflect when the new token was issued per contract; **it must not be confused with user authentication time** or initial refresh token issuance time.

If an API requires "user authenticated within the last 5 minutes", using the new access token's `iat` gives the wrong answer. Dedicated authentication/step-up evidence from the identity system is required.

## 10. Distinguishing `iat` in Opaque Token Introspection vs. JWT

The same name **`iat`** can appear in two places:

1. **JWT access token:** `iat` is an optional claim inside the JWT payload, set by the issuer. The Resource Server can read the claim **after verifying a trusted JWT** per policy.
2. **Introspection response:** `iat` is an optional metadata field **returned by the AS** when the RS introspects a token, which can be opaque **or JWT** if supported by the AS.

| Criterion | Opaque access token + introspection | Self-verified JWT access token |
|---|---|---|
| Where does RS get `iat`? | From metadata **returned by AS via introspection** if present. | From JWT claim **after verifying signature/issuer** if present. |
| Is `iat` mandatory? | No, RFC 7662 treats it as optional. | No, RFC 7519 treats claim `iat` as optional. |
| Should RS trust time self-reported by Client? | No. | No; trust claims in JWT only after verification and applying policy. |
| Does `iat` itself tell if token is revoked? | No; use `active`/AS state. | No; need a revocation state mechanism beyond verifying signature and `iat`. |
| If `iat` is missing? | Handle per contract and RS policy. | Handle per JWT profile and RS policy. |
| Checking API permissions? | Still need scope, audience, and business authorization. | Still need scope, audience, and business authorization. |

**A JWT can have a valid `iat`, an unreached `exp`, yet already be revoked by the AS.** If the RS only verifies JWTs locally without a denylist, session state, or introspection, it may continue accepting the JWT before expiration. **`iat` is not a revocation mechanism.**

Conversely, an opaque token with a very recent `iat` can also be revoked immediately after issuance. The RS must rely on `active` from the AS or a verification mechanism designed to reject revoked tokens.

## 11. Error Handling and Resilience Related to `iat`

To ensure both security and operability, the RS must **distinguish missing `iat` from introspection errors** and **distinguish metadata errors from inactive tokens**.

| Situation | What RS knows | Reference behavior |
|---|---|---|
| **HTTP 200, `active:true`, no `iat`** | Token confirmed active by AS; `iat` optional per standard. | Continue if endpoint **does not** require iat; if required, reject per published policy. |
| **HTTP 200, `active:true`, valid `iat`** | Reliable issuance timestamp per AS response. | Can evaluate token age; still check scope/audience/permissions. |
| **HTTP 200, `active:false`** | Token is inactive in the inspection context. | Reject token, typically **401 invalid_token**, regardless of `iat`. |
| **HTTP 200, `active:true`, wrong-type `iat`** | Metadata violates contract if policy uses `iat`. | Do not grant access using malformed `iat`; treat as schema/policy error and investigate. |
| **HTTP 200, missing `active`** | Response violates required schema. | **Do not grant access**; handle verification error. |
| **Introspection HTTP 401/403** | RS may have wrong auth or authz with AS. | Handle configuration/dependency error; do not label token inactive. |
| **HTTP 429/5xx, timeout, or TLS error** | No reliable fresh result. | Fail closed if no unexpired cache; may return **503**. |
| **Unexpired active cache, valid `iat`** | Previously verified metadata within TTL. | Use per policy; re-check token age at request time. |
| **Expired cache, AS unavailable** | No reliable active result left. | Do not use cache indefinitely; return dependency error per policy. |

According to **[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)**, a Bearer resource server typically returns **401** when a token is invalid, **403** when a token is valid but lacks scope, and can use **503** for verification dependency outages. With a token age policy, clear semantics and error codes must be defined. Do not return **401 invalid_token** simply because **the AS returned wrongly typed JSON** if the true cause is an integration error.

**Log protection:** never log Bearer tokens, Client secrets, introspection credentials, or full sensitive HTTP bodies. Recording `iat` for statistics must accompany data controls and privacy per system design.

## 12. Real-World Scenario: Issuance Time and API Policy

Suppose:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Audience:** orders-api.
- **Read scope:** orders:read.
- **Token:** opaque Bearer token whose state and metadata are stored by the AS.
- **Sensitive endpoint:** `POST /orders/{id}/confirm`, requiring tokens issued **no more than 5 minutes before the request** in addition to normal validity/permission checks.

AS returns an illustrative introspection response:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "scope": "orders:read orders:confirm",
  "aud": ["orders-api"],
  "iat": 1700000000,
  "exp": 1700000600
}
~~~

Here, the timestamps are **historical data for illustrative calculation**; assume the RS is evaluating at a corresponding time in the example, not today's date.

| Evaluation time | Token age | Max 5-minute policy | Result after checking active, audience, scope, and permissions |
|---|---:|---|---|
| `now=1700000120` | 120 seconds | Passes | May allow if business permissions also pass. |
| `now=1700000300` | 300 seconds | Passes at exact threshold if policy defines **age <= 300**. | May allow per chosen boundary rule. |
| `now=1700000360` | 360 seconds | Fails | Reject per token age policy even though `exp` not reached. |
| `now=1700000610` | 610 seconds | Fails; also past `exp`. | Not accepted. |

This is an **example policy of orders-api**, not a new permission automatically granted by OAuth. To check whether a user re-authenticated within 5 minutes, a trusted authentication timestamp source is needed instead of the access token's `iat`.

### Essential test suite

| Test | Expectation |
|---|---|
| `active:true`, valid iat, right scope/audience/permissions, token age under threshold | Allow operation. |
| `active:true`, valid iat, token age exceeds threshold | Reject per policy even before token reaches exp. |
| `active:true`, iat missing on endpoint not requiring iat | Do not automatically reject merely for missing optional field. |
| `active:true`, iat missing on endpoint **requiring** token age | Do not grant access; return semantically meaningful error per policy. |
| `active:true`, string `"iat":"1700000000"` | Do not accept this value as a valid integer for policy. |
| `active:true`, iat higher than current time within defined leeway | Handle per clock skew policy; do not skip other checks. |
| `active:true`, iat far higher than current time | Do not grant access per policy, alert clock/schema error. |
| `active:false`, old or new iat | Reject token; iat does not change inactive conclusion. |
| `active:true`, fresh iat but wrong audience | Reject due to wrong audience. |
| `active:true`, fresh iat but missing scope | Reject due to insufficient scope, do not elevate permissions. |
| Introspection timeout, cache expired | Do not grant access; handle dependency error. |
| New token issued on refresh while user session is very old | Do not use new token's iat as proof user just logged in. |
| AS revoked token while RS still holds active cache within TTL | Revocation detection latency must stay within system's acceptable bounds; iat does not auto-detect revocation. |
| RS and AS clocks have different display timezones | Same Unix timestamp; do not add/subtract timezone offsets when computing token age. |

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "`iat` is the last time the RS checked the token." | `iat` is the **token issuance** time; it does not change per introspection. |
| "Having `iat` means the token is definitely still active." | No; the token can be expired, revoked, or fail policy. |
| "RFC 7662 requires `iat`." | No; only **`active`** is required in an introspection response. |
| "`iat` = `expires_in`." | `iat` is an **absolute timestamp**; `expires_in` is a **relative duration** in the token response. |
| "`iat` = time the user logged in." | No; access token issuance time differs from **`auth_time`**. |
| "`iat` in JSON is milliseconds." | Per RFC 7662 it is a **seconds** timestamp from Unix epoch. |
| "JWT has `iat` so no need to check revocation." | `iat` does not indicate revocation status; a separate revocation mechanism is needed. |
| "Newly issued tokens always have all permissions." | The RS must still check scope, audience, and data authorization. |
| "`iat` in the future is definitely a forged token." | May be clock skew/wrong unit; requires policy and trusted-source checks. |
| "Missing `iat` makes every introspection response violate the RFC." | `iat` is optional; only violates the contract if the system mandates that field. |
| "Active cache having `iat` means knowing if the token was just revoked." | No; stale cache does not automatically detect revocation events. |
| "If AS times out, RS can treat token as active because iat looks reasonable." | Without trusted verification, handle error safely; iat does not replace active. |

## 14. Self-Check Questions

1. What does **`iat`** mean in an introspection response and is it required per RFC 7662?
2. Is `iat = 1700000000` seconds or milliseconds? Why must JavaScript multiply by 1,000 when converting to `Date`?
3. The AS returns `active:true` with `iat` 30 minutes ago while `exp` has not been reached. Can the RS automatically conclude the token is invalid?
4. Why must the RS not use `iat` in place of checking **audience** or **scope**?
5. An access token is issued at 09:30 after the Client uses a refresh token, while the user logged in at 09:00. How do **`iat`** and **`auth_time`** describe two different events?
6. An API requires token age at most 5 minutes. With `iat=1700000000`, `now=1700000360`, what is the outcome if `active:true`?
7. The AS returns `{"active":true,"iat":"1700000000"}`. How should an RS requiring mandatory token age handle the data type?
8. When the RS receives `{"active":false,"iat":1700000000}`, what is the decision regarding token validity?
9. Why is `iat` not a signal that a session has been revoked?
10. When the AS revokes a token right after the RS cached `active:true` for 30 seconds, why doesn't `iat` make the RS reject immediately?
11. In a multi-region architecture, how should the RS handle clock skew and caching to enforce token age accurately without extending the revocation window against policy?
12. If the AS does not return `iat` yet an endpoint requires a token age rule, what must the integration team clarify before enabling the endpoint in production?

**Takeaway:** **`iat` is the token issuance timestamp**, represented as a Unix timestamp in **seconds** and **optional** in an introspection response per RFC 7662. It supports auditing and token age policies **when authenticated and explicitly defined**, but **does not prove the token is still active, unrevoked, has the right audience/scope, or is permitted to access data**. The Resource Server must rely on **`active`**, expiration, and permission constraints, while handling caching and AS errors safely.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT), NumericDate and iat](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
