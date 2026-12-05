# Checking Not-Before Time

> **Chapter:** Token validation  
> **Lesson:** Checking not-before  
> **Scope:** OAuth 2.0, opaque access token, introspection response per RFC 7662, token validity window, and Resource Server decision.  
> **Goal:** Accurately understand `nbf`, check time boundaries properly, distinguish `nbf` from `iat`/`exp`, handle clock skew and caching, and never accept tokens early or ignore verification errors.

## 1. What does Not-before protect against?

An access token is not necessarily permitted for use at the exact moment it is issued. A system may prepare a token in advance for a scheduled activation, an access window, or an authorization grant that takes effect in the future. The **`nbf` (not before)** field expresses the **earliest time at which the token is permitted to be accepted for processing**.

For example, the Authorization Server (AS) creates an opaque access token at 10:00 UTC, but permission to read the Orders API only starts at 10:05 UTC. Then:

```text
Token được phát hành: 2030-01-01 10:00:00 UTC
Not-before (nbf):    2030-01-01 10:05:00 UTC
Expiration (exp):    2030-01-01 11:00:00 UTC

10:04:59 UTC  -> chưa được phép sử dụng
10:05:00 UTC  -> đã đạt not-before, tiếp tục kiểm các điều kiện khác
11:00:00 UTC  -> đã hết hạn, không được sử dụng
```

Because an opaque token is usually just a **secret string used as a reference**, `nbf` does not need to reside in the token characters. The AS stores or computes this timestamp according to authorization state and can return metadata via **OAuth 2.0 Token Introspection**. The Resource Server (RS) must evaluate time **together with** active status, audience, scope, and resource permissions before letting a request run.

**Key point:** passing the `nbf` timestamp **does not** mean the API call is authorized. The token can still be revoked, expired, have the wrong issuer, wrong audience, lack scope, or lack permission on the requested resource.

## 2. How do RFC standards define `nbf`?

According to [RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2), `nbf` in an **introspection response** is an **OPTIONAL** field of type **integer timestamp**, measured in **seconds** since 1970-01-01 00:00:00 UTC, indicating the time before which the token is not to be accepted for processing.

[RFC 7519, section 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) defines the `nbf` claim for JWTs with the rule: the current time must be **greater than or equal to** the not-before time. RFC 7519 allows a small leeway to account for clock skew, yet the leeway must be designed and controlled.

Three points to remember:

1. **`nbf` is the start boundary of validity**, not the expiration time.
2. **`nbf` is not required to be present** in every RFC 7662 introspection response. The AS–RS contract may be stricter than the standard.
3. **Do not interpret `nbf` as a date string, minutes, or milliseconds** in an RFC 7662 response: the standard format is integer Unix seconds.

Example introspection response containing `nbf`:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "nbf": 1893492300,
  "exp": 1893495600
}
```

This example only makes sense when the AS and RS are checking **after the `nbf` timestamp**, other conditions remain valid, and the AS has determined `active: true`. If the current time has not reached `nbf`, an `active: true` response contradicts the token's purpose of not being used early; the RS must ensure it does not accept early per its policy.

### How does `nbf` in introspection differ from `nbf` in JWT?

**The time semantics are the same**, yet the data source checked by the RS differs:

- For **opaque reference tokens**, the AS holds state and may include `nbf` in the introspection result; the AS may return `active: false` if the token has not yet reached its effective time.
- For **JWT access tokens verified locally by the RS**, the RS verifies the signature and the `nbf` claim is protected by the signature, without querying the AS on every request by default.
- For **JWTs that are also introspected**, the RS must follow the combined policy: verify the AS result and any required claims or constraints per contract.

Never rely on a token string "looking like a JWT" or "looking random" to skip time checks.

## 3. Three timestamps `iat`, `nbf`, `exp`: do not confuse them

| Field | Meaning | Time checking rule |
| --- | --- | --- |
| `iat` (*issued at*) | Time the token **was issued** | Metadata about token age; does not make the token active |
| `nbf` (*not before*) | **Earliest time accepted** | Under strict comparison: `now >= nbf` |
| `exp` (*expiration time*) | Time the token **is no longer accepted** | Under strict comparison: `now < exp` |

Suppose the timestamps issued by the AS are consistent with one another:

```text
             iat                nbf                    exp
              |                  |                      |
------------- 10:00 ------------ 10:05 ---------------- 11:00 -------->
              |  CHƯA ĐƯỢC DÙNG  |    CỬA SỔ CÓ THỂ DÙNG |
                                 (nếu các điều kiện khác thỏa)
```

The typical time condition for a token having `nbf` and `exp` is:

```text
now >= nbf && now < exp
```

That is, the valid time window is **[`nbf`, `exp`)**: inclusive of exact `nbf`, exclusive of exact `exp`.

`iat` **does not replace** `nbf`. For instance, a token issued at 10:00 may have `nbf` at 10:05. If code uses `iat` to check start validity, the token could be used 5 minutes early.

### Is `iat <= nbf < exp` mandatory?

This is a **sensible data constraint for pre-issued token examples**, and the AS should validate timestamps to avoid issuing unusable tokens. However, one must not assert that all three fields always exist or share that relationship as a mandatory requirement for every OAuth token: all fields are optional metadata in RFC 7662, and AS policies vary.

For example, `nbf >= exp` leaves an empty usage window under strict checking. The AS should detect this misconfiguration when issuing or computing validity, rather than trying to accept the token by loosening the condition.

## 4. Understanding time boundaries accurately

Consider a token with `nbf = 1893492300` (2030-01-01 10:05:00 UTC) and `exp = 1893495600` (11:00:00 UTC).

| RS clock (UTC) | Relation to `nbf` | Status of `nbf` check alone | Overall decision |
| --- | --- | --- | --- |
| 10:04:58 | `now < nbf` | Not reached | Reject, even if scope/audience match |
| 10:04:59 | `now < nbf` | Not reached | Reject |
| **10:05:00** | **`now == nbf`** | **Reached** | May continue checking other conditions |
| 10:05:01 | `now > nbf` | Reached | May continue checking |
| 10:59:59 | Past `nbf` | Reached | If unexpired and authorized, may accept |
| **11:00:00** | Past `nbf` | Reached | **Reject due to `exp`**, even though `nbf` passed |

With `now >= nbf`, a common off-by-one mistake is using `now > nbf`. This wrongly rejects at the exact second `nbf`. Conversely, using `now > nbf - 60` accepts tokens **up to 60 seconds early**, which must be treated as an intentional security decision rather than a harmless tweak.

### `nbf` is a time threshold, not a scheduled job

The AS does not necessarily run a background job flipping status from `pending` to `active` at the exact `nbf` second. It can store the timestamp and evaluate current time upon introspection. What matters is that **every decision point** uses consistent checks; a replica or cache must not hold stale status too long, causing tokens to be accepted early or rejected past expiration.

## 5. Checking Unix timestamps and second units

One of the most dangerous bugs is comparing **milliseconds** against **seconds**.

In JavaScript:

```javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(Date.now() / 1000);

// Ví dụ phản hồi RFC 7662:
// nbf = 1893492300 (giây Unix)
const nbf = 1893492300;

// ĐÚNG: cùng đơn vị giây.
const mayStart = nowSeconds >= nbf;

// SAI: trộn milliseconds với seconds.
// Giá trị Date.now() thường lớn hơn nbf rất nhiều lần.
const incorrectlyAllowed = nowMilliseconds >= nbf;
```

Comparing mismatched units can allow a token before it reaches `nbf`. Do not use `new Date(nbf)` because JavaScript's `Date` constructor interprets the number as **milliseconds**; if you need a date representation for auditing, use `new Date(nbf * 1000)`.

Under RFC 7662, `nbf` is an **integer**. Data errors must be handled explicitly:

```json
{"active": true, "nbf": 1893492300}
```

Matches the expected type. Conversely:

```json
{"active": true, "nbf": "1893492300"}
```

Wrong type under the RFC 7662 contract. And:

```json
{"active": true, "nbf": 1893492300000}
```

This looks like **milliseconds** mistakenly placed into a field specified in seconds. Do not divide by 1,000 based on guesswork if the contract does not permit it: "auto-fixing" malformed data can mask integration bugs.

**Implementation recommendation:** for JSON introspection responses, check `Number.isSafeInteger(nbf)` in JavaScript when the field is present; do not cast `"1893492300"` to a number and do not default `null` to 0.

## 6. How should the Authorization Server compute validity?

In the opaque reference token model, the AS holds the state: token existence, whether the grant is still valid, whether the token was revoked, and timestamps such as `not_before` or `expires_at`.

A simple logical model:

```text
token_active =
    token_exists
    AND token_not_revoked
    AND grant_is_usable
    AND (not_before_is_absent OR now >= not_before)
    AND now < expires_at
    AND other_AS_policy_conditions
```

This is an **illustrative implementation rule**, not a mandatory formula for every Authorization Server. The AS may also bind to client, subject, session, device, and grant policies. If setting a future `nbf`, the AS should ensure the token **is not considered active prior to that timestamp**.

### When a token has not reached `nbf`, what does the AS return?

Under [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), the `active` field is a **required** boolean; a token not yet within its permitted usage window typically yields:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Important: this response **does not necessarily tell the RS the reason**. The token may be before `nbf`, expired, revoked, non-existent, or the introspection caller may not be allowed to know its state. RFC 7662 directs **not disclosing extra metadata** in inactive responses to prevent probing attacks.

Therefore, the RS **must not expect** `nbf` in an `active: false` response to display "please retry at 10:05" to the client. Returning sensitive validity timestamps externally requires a separate contract, disclosure risk assessment, and must not break introspection semantics.

### AS-side pseudocode

```javascript
async function introspectOpaqueAccessToken(rawToken, authenticatedRs) {
  // Giả định caller introspection đã được xác thực và phân quyền.
  // tokenStore và grantStore là nguồn dữ liệu tin cậy.
  const token = await tokenStore.findBySecretHandle(rawToken);
  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);

  if (
    token.revokedAt !== null ||
    (token.notBefore !== null && now < token.notBefore) ||
    now >= token.expiresAt
  ) {
    return { active: false };
  }

  const grant = await grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt !== null) {
    return { active: false };
  }

  if (!canInspectToken(authenticatedRs, token)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    nbf: token.notBefore ?? undefined,
    exp: token.expiresAt
  };
}
```

This is only pseudocode showing where **time comparison** occurs. In practice, `findBySecretHandle` can use hash/HMAC lookup instead of storing raw tokens; this function cannot replace full OAuth validation, input validation, TLS, auditing, and error handling. If the token/grant store times out, **never return `active: true`**. When verification fails due to infrastructure error, distinguish operational failures from an AS-confirmed inactive result.

## 7. What must the Resource Server do with `nbf` in an introspection response?

The RS sends the opaque token to the AS over the configured, protected introspection endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

If the AS returns `{"active": false}`, the RS **rejects the API request immediately**; do not assume the token will soon become valid and allow it early. For an active token, the RS continues checking required fields per implementation contract:

1. `active` must be a true boolean `true`.
2. If `nbf` is present, verify integer type and that current time is **not earlier than `nbf`**, minus any small policy-permitted clock-skew leeway.
3. `exp` is valid, and the token matches the expected issuer and audience.
4. Scope is sufficient for the endpoint; sender constraints if any are verified.
5. Permissions on the specific object (owner, tenant, ACL) must still be evaluated.

```mermaid
flowchart TD
    A[RS nhận opaque access token] --> B[Gọi introspection hoặc đọc cache còn hợp lệ]
    B --> C{Có kết quả xác minh đáng tin?}
    C -->|Không| D[Từ chối, thường 503 nếu lỗi hạ tầng]
    C -->|Có| E{active === true?}
    E -->|Không| F[401 invalid_token]
    E -->|Có| G{nbf có mặt?}
    G -->|Có| H{nbf đúng kiểu và đã đến giờ?}
    H -->|Không| F
    H -->|Có| I[Kiểm exp, iss, aud, scope, binding]
    G -->|Không| I
    I -->|Không đạt| J[401/403 tùy lý do]
    I -->|Đạt| K{Quyền đối tượng hợp lệ?}
    K -->|Không| L[403 hoặc 404 theo chính sách]
    K -->|Có| M[Cho phép xử lý request]
```

An important detail: if the AS returns `active: true` **while `nbf` is still in the future**, the RS should not ignore that contradiction. Under strict policy, the RS rejects the token while emitting an operational signal to inspect clocks or AS logic.

### When `nbf` is absent from the response

`nbf` is OPTIONAL under RFC 7662, so its absence **does not automatically make the response non-compliant**. There are two models:

- **Contract A:** The AS is responsible for enforcing all activation conditions before setting `active: true`; the RS does not require `nbf` to be returned. Without `nbf`, the RS must still check `active`, expiry/audience/scope, and business permissions per policy.
- **Contract B:** The RS must check `nbf` locally due to audit or authorization requirements. The AS must commit to returning `nbf` in the schema; if missing, the RS must **fail closed** and alert an integration error.

Never substitute a missing `nbf` with `iat`, `exp`, request arrival time, or a client-supplied value. Nor should `nbf: null` be coerced to `0` and treated as valid.

## 8. Clock skew: why can two machines disagree on time?

**Clock skew** is the discrepancy between clocks at the AS, RS, gateway, or other servers. Example:

```text
Thời gian chuẩn thực tế: 10:05:00
AS clock:             10:05:00
RS clock:             10:04:58  (chậm 2 giây)

nbf của token:        10:05:00
```

At actual time 10:05:00, the AS may consider the token active, whereas an RS running 2 seconds slow with strict checking sees `now < nbf` and rejects for 2 extra seconds. That is a **false negative** caused by clock drift. A more dangerous case is an RS **running fast**: if the AS does not enforce `nbf` inside `active`, the RS may permit the token **earlier than actual time**.

### What does a small leeway help with and what is the trade-off?

If policy allows a clock-skew leeway of `L` seconds, the rule at the RS may be:

```text
now + L >= nbf
```

With `L = 2`, the RS may accept the token **up to 2 seconds early according to its own clock**. That reduces boundary false negatives, yet also reduces the strictness of the activation time. **Leeway is not a default right to always open early**: for tokens unlocked only after a strict security/regulatory event, choosing `L = 0` or centralized time verification is safer.

| Policy | Condition | Impact |
| --- | --- | --- |
| **Strict** | `now >= nbf` | Never allows early locally; may briefly reject if RS clock lags |
| **2-second leeway** | `now + 2 >= nbf` | Reduces rejections from small skew, accepts up to 2 seconds early per RS clock |
| **5-minute leeway** | `now + 300 >= nbf` | Can permit several minutes early; risky if activation time is strictly enforced |

[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) acknowledges small leeway to compensate for clock skew when verifying JWTs. With introspection, how the AS and RS use leeway must be **explicitly agreed**. If the AS returns `active: false`, the RS must never override it just because its local clock reached `nbf` or leeway is configured.

**Preferred approach:** synchronize clocks with reliable time infrastructure, monitor skew, use UTC/Unix timestamps, and bound leeway per threat model. Do not use large leeway to mask chronic clock synchronization failures.

## 9. Distinguishing pre-`nbf` rejection from introspection errors

These states **are not the same**:

| Situation | What does the AS return? | What should the RS do? |
| --- | --- | --- |
| Token has not reached `nbf`, AS verified status | Usually HTTP `200`, JSON `{"active": false}` | Reject token, usually `401 invalid_token` |
| AS returns `active: true` yet `nbf` metadata exceeds RS clock beyond allowed leeway | Metadata contradicts acceptance policy | RS rejects as not yet usable; log time/policy discrepancy |
| `nbf` is present with wrong type, e.g., string or `null` | Response violates optional field schema | Reject; log contract/integration error if needed |
| AS returns HTTP `401` due to wrong RS credentials | Authentication error of **introspection caller** | RS fails closed, handles as config/infra error, does not blame user token |
| AS returns `5xx`, timeout, or TLS error | No trusted status result | RS fails closed, usually `503` if no valid cache per policy |
| AS returns `200` without `active` | Response violates RFC 7662 contract | Do not allow; alert integration error |

Sample RS response for an access token not recognized as active by the AS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Do not expose `nbf` details or revocation reasons to the client when the AS only says `active: false`, avoiding turning the API into a token-status oracle. The system may have a separate admin channel explaining activation schedules to authorized users, but that is a separate contract from RFC 7662.

## 10. Caching introspection before and after `nbf`

Caching can create **two distinct problems** for tokens not yet at activation time.

### 10.1. Caching `active: false` too long blocks the token after activation time

Example:

```text
10:00:00  AS cấp opaque token, nbf=10:05:00.
10:04:50  RS introspect -> active=false.
          RS cache kết quả inactive trong 30 giây.
10:05:00  Token đạt nbf; AS giờ có thể trả active=true.
10:05:05  RS vẫn dùng cache active=false -> từ chối.
10:05:20  Cache hết; RS introspect lại -> active=true.
```

This is a **false negative from negative caching**. If the system must allow usage close to `nbf`, it can choose **not to cache `active: false`** or cache very briefly. When the AS does not reveal the inactive reason and omits `nbf`, the RS **cannot calculate accurately** when the token will become active. Never infer `nbf` from token structure to optimize caching.

### 10.2. Caching `active: true` while skipping local time checks

If the AS returns metadata containing `nbf`, the RS must not turn cached data into an indefinitely valid `authorized=true` flag. The RS must still apply `nbf`, `exp`, audience, scope, and business permissions at **the time of each request**.

An `active: true` response with a future `nbf` is an anomalous signal and must be rejected per policy; caching such a response does not turn it into evidence permitting early use.

### 10.3. Caching relative to revocation and expiry

Even after a token passes `nbf`, the AS may revoke it before `exp`. The RS may continue using an `active: true` cache until TTL expires if invalidation is absent, creating a **stale-state window**.

For active responses with `exp`, TTL bounds are typically designed as:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Never cache past `exp`, and never extend TTL indefinitely due to an AS outage. When fast revocation is required, short TTLs or reliable invalidation are needed. **`nbf` governs the start**, **`exp` governs the end**, and **revocation** dynamically alters validity; all three must be evaluated in context.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant X as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Gọi API trước nbf
    RS->>X: Tra cache
    X-->>RS: Miss
    RS->>AS: Introspect
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
    Note over RS,AS: Nếu cache inactive thì phải TTL ngắn theo policy
    C->>RS: Gọi lại sau nbf
    RS->>X: Tra cache (miss/hết TTL)
    RS->>AS: Introspect lại
    AS-->>RS: active=true, nbf, exp, scope, aud
    RS->>RS: Kiểm đầy đủ và quyền đối tượng
    RS-->>C: Kết quả theo phân quyền
```

## 11. Resource Server pseudocode for checking `nbf`

The following JavaScript snippet focuses on **checking time boundaries** and minimal API conditions. It assumes `info` is an introspection response **already fetched from a trusted AS and parsed successfully**; network errors, introspection HTTP `401`, timeouts, and invalid schemas must be handled separately at the caller layer.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

// Chọn 0 nếu chính sách yêu cầu không sử dụng sớm.
// Không tự đặt leeway lớn để sửa lỗi đồng hồ.
const NBF_LEEWAY_SECONDS = 0;

function validateOrdersReadToken(info, nowSeconds) {
  if (!info || info.active !== true) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  if (!Number.isSafeInteger(nowSeconds)) {
    throw new Error("nowSeconds must be integer Unix seconds");
  }

  // nbf OPTIONAL theo RFC 7662. Nếu được trả phải là integer.
  const hasNbf = Object.prototype.hasOwnProperty.call(info, "nbf");
  if (hasNbf && !Number.isSafeInteger(info.nbf)) {
    return {
      allowed: false,
      status: 503,
      code: "invalid_introspection_contract"
    };
  }

  if (hasNbf && nowSeconds + NBF_LEEWAY_SECONDS < info.nbf) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  if (
    info.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isSafeInteger(info.exp) ||
    nowSeconds >= info.exp
  ) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  if (typeof info.scope !== "string") {
    return {
      allowed: false,
      status: 503,
      code: "invalid_introspection_contract"
    };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allowed: false, status: 403, code: "insufficient_scope" };
  }

  // Chưa phải quyết định cuối: cần kiểm owner, tenant, ACL.
  return {
    allowed: true,
    principal: info.sub ?? null,
    clientId: info.client_id ?? null
  };
}

const now = Math.floor(Date.now() / 1000);
// const decision = validateOrdersReadToken(introspectionResponse, now);
```

In the pseudocode, `503 invalid_introspection_contract` is simply an **illustrative API contract choice** to distinguish integration errors from tokens verified as inactive. Systems may choose other suitable infrastructure error codes, but must never turn a mistyped field into "allow".

**Limitations to remember:**

- This function cannot be treated as a complete OAuth middleware: it omits RS-to-AS authentication, timeouts, token protection, token-type checking, mTLS/DPoP binding if applicable, and business authorization.
- If the application **requires `nbf` to be present**, add a `hasNbf` check and fail closed when absent. Under a contract relying solely on `active`, missing `nbf` can be accepted.
- `active: false` must cause rejection before any leeway. Leeway must never override an AS inactive decision.
- `nbf` is an integer in Unix seconds per RFC 7662; do not accept strings, null, milliseconds, or substitute `iat`.
- Code must not execute business operations before all authorization steps complete.

### Small boundary test examples

```javascript
const base = {
  active: true,
  iss: "https://auth.example.com",
  aud: ["https://api.example.com/orders"],
  scope: "orders:read",
  sub: "customer-42",
  nbf: 1893492300,  // 10:05:00
  exp: 1893495600   // 11:00:00
};

console.assert(
  validateOrdersReadToken(base, 1893492299).allowed === false,
  "Trước nbf một giây phải từ chối"
);
console.assert(
  validateOrdersReadToken(base, 1893492300).allowed === true,
  "Đúng tại nbf đạt điều kiện thời gian"
);
console.assert(
  validateOrdersReadToken(base, 1893495600).allowed === false,
  "Đúng tại exp phải từ chối"
);
console.assert(
  validateOrdersReadToken({ ...base, nbf: "1893492300" }, 1893492400)
    .allowed === false,
  "Sai kiểu nbf phải từ chối"
);
```

These `console.assert` checks only test pure logic of the example function, **not running in a live system**. Real integration tests still need an AS, RS, cache, injectable clock, and network error cases.

## 12. Real-world scenario: token for a reporting session starting at 10:05

Suppose the system has:

```text
AS:                 https://auth.example.com
RS:                 https://api.example.com/reports
Client:             analytics-client
Scope:              reports:read
Token được cấp:     10:00 UTC
Kích hoạt:          10:05 UTC
Hết hạn:            10:30 UTC
Loại:               opaque bearer access token
```

The AS may return the token at 10:00 yet store `not_before = 10:05`. In the 10:00–10:05 window, the client may still send requests, but the RS must **reject**. When the client retries at 10:05, the AS can return `active: true` and metadata; the RS still checks audience, scope, expiry, and reporting policy.

| Time | Introspection response in example design | RS reaction |
| --- | --- | --- |
| 10:04:59 | `{"active": false}` | `401 invalid_token`, do not reveal `nbf` details |
| **10:05:00** | `active: true` and metadata when other conditions are valid | Continue full checks |
| 10:10:00 | `active: true`, unexpired | Can allow if scope/audience/permissions match |
| 10:20:00, token just revoked | `active: false` once AS receives new state | Reject once RS sees new state |
| **10:30:00** | `active: false` due to expiration | Reject |
| AS unresponsive at 10:15 | No trusted result | Fail closed or use unexpired cache if policy allows |

If the client retries infinitely starting at 10:00, it generates unnecessary load. Applications can learn published schedules via a **separate management API** to schedule calls appropriately, instead of relying on `active: false` responses and asking the AS to leak `nbf` for arbitrary tokens.

## 13. Token validation across multiple regions and skewed clocks

A multi-region system may have multiple AS replicas, RS replicas, and gateways. Common situations:

| Incident | Consequence | Mitigation |
| --- | --- | --- |
| AS replica clock runs ahead of true time | May consider token past `nbf` early | Synchronize clocks; monitor time drift and leeway policy |
| RS replica clock lags | RS may reject for a few extra seconds despite AS active | Synchronize clocks; small leeway if risk permits |
| Same token introspected by two AS replicas with differing clocks | Active response may differ near `nbf` | Monitor clock sync; enforce consistent policy |
| RS caches inactive past activation time | Permitted token still gets `401` | Short negative-cache TTL or avoid caching inactive |
| RS caches active while token is revoked in another region | May still allow within TTL | Cap TTL, invalidation, and measure revocation latency |
| Cannot read token/grant state due to network partition | AS lacks verification facts | Never return `active: true` without evidence; infra error |
| Mixing `Date.now()` with `nbf` in milliseconds | Wrong boundary checks | Standardize schema to integer Unix seconds, validate inputs |

If there is a requirement **never to allow use before a strict global timestamp**, clock synchronization alone is insufficient to guarantee zero skew. A time trust model, skew policy, and possibly centralized AS checks or a strictly designed stateful activation condition must be defined.

Locally verified `nbf` in JWTs carries similar clock-drift risks. The difference is that the RS does not necessarily have an additional `active` decision from the AS as a safeguard.

## 14. Common not-before implementation mistakes

### Mistake 1: using `iat` instead of `nbf`

```javascript
// SAI: token có thể được cấp sớm và chỉ có hiệu lực sau.
const valid = nowSeconds >= info.iat;

// ĐÚNG HƯỚNG: tách riêng mốc phát hành với mốc kích hoạt.
const startReached = info.nbf == null || nowSeconds >= info.nbf;
```

This only illustrates the comparison; in production, the **type of `nbf`** must also be checked—do not treat `null` as validly absent if it was returned violating schema and the contract forbids it.

### Mistake 2: wrong boundary operator

```javascript
// SAI: từ chối tại đúng thời điểm nbf.
const valid = nowSeconds > info.nbf;

// ĐÚNG: tại nbf được phép bắt đầu (nếu điều kiện khác thỏa).
const validStart = nowSeconds >= info.nbf;
```

### Mistake 3: comparing milliseconds with seconds

```javascript
// SAI
const valid = Date.now() >= info.nbf;

// ĐÚNG
const nowSeconds = Math.floor(Date.now() / 1000);
const validStart = nowSeconds >= info.nbf;
```

### Mistake 4: assuming `active: false` means "waiting for nbf"

`active: false` can also result from revocation, expiration, non-existence, or the caller not being permitted to query. The RS cannot conclude for certain that the token will become valid later. If a waiting-for-activation UI is needed, a **separate schedule/policy source** for legitimate clients is required.

### Mistake 5: returning `active: true` before checking `nbf`

If the AS sets `active: true` merely because the token has a database row and is unrevoked, it ignores the time window. Then RSs relying only on `active` may accept early. The AS must treat the validity window as part of the active decision.

### Mistake 6: caching inactive results too long

A token before `nbf` may become active in seconds, yet the RS keeps returning `401` due to a 5-minute `active: false` cache. Negative caching must be weighed separately—never reuse the active cache TTL for all states.

### Mistake 7: permitting large leeway without recording it in security requirements

A system advertising "access starts at 10:05" while configuring a 5-minute `nbf` leeway can allow access from 10:00. If early usage is forbidden, large leeway violates the security goal.

### Mistake 8: treating `nbf` as the sole authorization source

A token past `nbf` may still lack scope, have the wrong audience, or lack permission for the resource. Never replace comprehensive authorization with a time comparison.

## 15. Minimal test matrix

| Test case | Expectation |
| --- | --- |
| `now = nbf - 1` | Reject when strict leeway is 0 |
| **`now = nbf`** | Pass not-before check; other checks still required |
| `now = nbf + 1` | Pass not-before check |
| `now = exp - 1` | Unexpired if other conditions are valid |
| **`now = exp`** | Reject because expired |
| `nbf` is string, `null`, or float in RFC 7662 response | Reject invalid schema if field is present |
| `nbf` sent in milliseconds in a seconds field | Do not auto-fix; reject and alert contract violation |
| Missing `nbf`, RS does not require this field | May proceed based on `active` and other conditions |
| Missing `nbf`, RS requires this field | Fail closed and report contract error |
| AS returns `active: false` before activation timestamp | RS returns `401 invalid_token` |
| AS returns `active: true` with future `nbf` | RS rejects per policy and monitors clock drift |
| Cache `active: false` before `nbf`, retry after `nbf` | Not blocked beyond acceptable negative-cache TTL |
| Token revoked after reaching `nbf` | RS rejects once new state takes effect |
| AS timeout, cache expired | Fail closed, never infer token active |
| RS clock fast/slow by 1–3 seconds | Result matches configured and documented leeway |
| Token valid for `nbf` but wrong audience | Reject |
| Token valid for `nbf` but missing scope or wrong owner | Reject at proper authorization layer |

Time tests should use an **injected mock clock** rather than making tests sleep waiting for `nbf`. This reproduces `nbf - 1`, `nbf`, and `nbf + 1` precisely and prevents OS-clock test flakiness.

## 16. Implementation checklist

### Authorization Server

- [ ] Clearly define when a token becomes usable; if using delayed activation, store `not_before` consistently.
- [ ] `nbf` returned via RFC 7662 is an **integer in Unix seconds**; never put millisecond timestamps or ISO strings in the same field.
- [ ] Compute `active` including start time, expiry, revocation, and grant/policy constraints.
- [ ] When token is inactive, return `active: false` without disclosing sensitive metadata.
- [ ] Validate `nbf` and `exp` at issuance to avoid contradictory time windows.
- [ ] Authenticate/authorize introspection callers, use TLS, and protect logs/secrets.
- [ ] Synchronize clocks across replicas, monitor drift and state consistency.

### Resource Server

- [ ] Distinguish `active: false` responses from HTTP/TLS/timeout errors during introspection.
- [ ] If `nbf` is present, verify **integer** type and apply `now >= nbf` per policy.
- [ ] Do not substitute `iat` or request arrival timestamp for `nbf`.
- [ ] Do not blindly accept `active: true` if `nbf` is still in the future and policy forbids it.
- [ ] If `nbf` is missing, handle per AS–RS contract; do not infer or coerce.
- [ ] Clock-skew leeway is configured deliberately, small, and measured; never use leeway to bypass `active: false`.
- [ ] Continue checking issuer, audience, expiry, scope, binding, and resource permissions.
- [ ] Keep negative cache TTL short or skip caching if tokens may activate soon.
- [ ] Active cache never exceeds `exp` or maximum acceptable revocation window.
- [ ] Execute no business logic when verification evidence is lacking; fail closed on upstream failure.

## 17. Self-check questions

**Question 1.** A token has `nbf = 1893492300`. At `now = 1893492299`, may the RS accept the token?

**Answer:** No if leeway policy is 0. Current time has not reached `nbf`.

**Question 2.** At exact `now = nbf`, does the not-before check pass?

**Answer:** Yes, because the boundary is **greater than or equal to**. The token must still pass the remaining checks.

**Question 3.** `iat = 10:00`, `nbf = 10:05`, `exp = 11:00`. Client calls the API at 10:03; is the token valid yet?

**Answer:** Not yet. `iat` only marks issuance time, not replacing `nbf`.

**Question 4.** Does RFC 7662 require the AS to always return `nbf`?

**Answer:** No, `nbf` is OPTIONAL. If the RS needs local checking, it must define a contract requiring the field.

**Question 5.** The AS returns `HTTP 200 {"active": false}` before activation time. Can the RS allow it because `nbf` is only 2 seconds away?

**Answer:** No. `active: false` means the AS does not consider the token active. Proximity to the timestamp does not permit overriding that decision.

**Question 6.** The AS returns `active: true`, future `nbf`, and unexpired `exp`. Under a strict RS policy, what must be done?

**Answer:** Reject because `nbf` has not been reached; log the discrepancy between active status and timestamp to investigate AS clocks/policy.

**Question 7.** Why might caching `active: false` for 5 minutes be inappropriate?

**Answer:** A token before `nbf` might become valid within seconds, while a long inactive cache causes the RS to keep rejecting after the activation time.

**Question 8.** Is `Date.now() >= nbf` in JavaScript correct when `nbf` follows RFC 7662?

**Answer:** No. `Date.now()` is in milliseconds, while `nbf` is in seconds. Current time must be converted to seconds before comparing.

**Question 9.** What is the effect of setting leeway `L = 30` seconds?

**Answer:** The condition `now + 30 >= nbf` can accept tokens 30 seconds early according to the RS clock. Use only when this tolerance meets security requirements.

**Question 10.** A token passes `nbf` and has the right scope, yet the audience is wrong—can it be used?

**Answer:** No. Passing `nbf` is only a timing condition; audience, scope, and other authorization steps remain mandatory.

## 18. References

- [RFC 7662 — OAuth 2.0 Token Introspection, section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): required `active`, optional `nbf` as integer Unix seconds timestamp.
- [RFC 7519 — JSON Web Token, section 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5): `nbf` semantics, `now >= nbf` boundary, and small leeway for clock skew.
- [RFC 7519 — JSON Web Token, sections 4.1.4 and 4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html): distinguishing `exp` and `iat` from `nbf`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, access token, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): how the RS receives bearer tokens and responds with `invalid_token`, `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): tokens can be revoked prior to expiration, independent of `nbf`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying the target resource/audience for which a token is used.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): case where access tokens are represented as JWTs and verified at the RS.

> **Key takeaway:** `nbf` is the **earliest time to accept a token**, not issuance time or expiration time. Per RFC 7662, it is an optional field of type **integer Unix seconds**; when present, the RS must apply exact boundary comparisons and clock-skew policy. For opaque tokens, the Authorization Server should reflect pre-activation state via `active`, while the Resource Server still checks `nbf` (when present), issuer, audience, expiry, scope, and business permissions. Caching, clock drift, and introspection errors must all be designed **never to allow early use or access without valid evidence**.
