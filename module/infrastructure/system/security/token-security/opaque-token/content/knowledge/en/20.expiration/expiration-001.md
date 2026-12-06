# Access Token Lifetime

In the **Expiration** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson focuses on **access token lifetime** (*access token lifetime/expiration*): how long a token can be used, who decides its lifetime, when the client knows to request a new token, and how the Resource Server (RS) should handle tokens that are about to expire, have expired, or have been revoked.

The primary context is **opaque access tokens in OAuth 2.0**. An opaque token string has no claims structure that the client or RS is allowed to self-interpret; the **Authorization Server (AS)** holds issuance state and decides validity, while the RS typically uses **RFC 7662 Token Introspection** to verify it. Lifetime management must work together with **scope, audience, issuer, revocation, caching, clock skew, and fault tolerance**.

**After this lesson, you can:**

1. Distinguish between `TTL`, `expires_in`, `exp`, `iat`, `nbf`, and revocation time.
2. Understand how `expires_in` in **RFC 6749** differs from `exp` in **RFC 7662**.
3. Design an AS to ensure an opaque token does not work after its expiration time, even when the record remains in the database.
4. Write a client that proactively renews/requests a new token without creating a *refresh stampede* or using an expired token.
5. Calculate the TTL for an introspection cache without accepting expired tokens.
6. Distinguish between expired, revoked, insufficient scope, and AS errors to return the appropriate HTTP status.
7. Evaluate trade-offs between short-lived tokens, introspection latency, revocation, and availability.

## 1. What does it mean for an access token to "expire"?

**Access token expiration** is the point in time after which a token **can no longer be used as a valid credential** to request resource access. When the system sets an expiration, the Authorization Server must not continue treating an expired token as active simply because the token string still exists in storage.

For example, the AS issues an opaque access token to Inventory Worker:

```text
Thời điểm phát hành:          10:00:00 UTC
Thời gian sống (TTL):          900 giây = 15 phút
Thời điểm hết hạn:            10:15:00 UTC

Khoảng thời gian dùng hợp lệ:
[10:00:00, 10:15:00)  # giả sử không có nbf/revocation khác

Tại 10:14:59:           chưa hết hạn
Tại 10:15:00 trở đi:    đã hết hạn
```

The notation `[start, end)` represents **including the start time, excluding the end time**. When comparing time at second resolution, a commonly used condition is `now < expires_at`. If `now >= expires_at`, the token has expired.

**Expiration does not mean deleting the token record immediately.** Many systems retain token metadata for an additional period for auditing, cleanup, or managing replication. The `active` decision must be based on **the authoritative expiration and state**, not merely checking whether a record exists.

### Terms to keep separate

| Term | Meaning | Key point to remember |
| --- | --- | --- |
| **Lifetime / TTL** | The duration a token is intended to remain valid | For example, 900 seconds |
| **`expires_in`** | Number of seconds of remaining validity reported by the AS in the OAuth token response | It is a **duration**, not a Unix timestamp |
| **`exp`** | Expiration time expressed as a NumericDate/Unix time in the appropriate metadata | It is an **absolute point in time** |
| **`iat`** | Time when the token was issued | Does not by itself guarantee the token is still valid |
| **`nbf`** | Not before: the token must not be used before this time | Not every token has one |
| **Revocation** | A decision to make a token no longer accepted before expiration | Does not change the meaning of `exp` |
| **Refresh token** | Credential used at the AS to request a new access token when issued | Does not by itself "extend" the same access token |

## 2. `expires_in` in an OAuth token response per RFC 6749

When the token endpoint returns a successful response, **RFC 6749, section 5.1** defines `expires_in` as a **RECOMMENDED** field: the lifetime of the access token in **seconds** from the time the response was generated according to the specification.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Meaning:

- `access_token` is the credential the client will present at the RS.
- `token_type=Bearer` identifies the mechanism for using the credential.
- `expires_in=900` indicates a **duration of 900 seconds**, not 900 milliseconds and not 1970 + 900 seconds.
- `scope` indicates the granted permissions, but does not replace audience or data permissions.
- The `Cache-Control: no-store` header helps prevent the response from being stored by standard HTTP caches; **it does not by itself prevent raw body logging**.

### Is `expires_in` required?

**Not required at the protocol level in RFC 6749**, though it is recommended. If it is absent, the AS must provide the lifetime by another means or the client must have an appropriate contract established; one should not guess that the token lives forever.

For example, the following response can be valid in OAuth structure if other necessary conditions are met:

```json
{
  "access_token": "opaque-token-value",
  "token_type": "Bearer"
}
```

However, a client **cannot accurately deduce the lifetime** from an opaque token value. The solution is to specify the lifetime in AS documentation/configuration, or adjust the AS to return `expires_in` when the integration profile requires the client to manage TTL itself.

**Do not split an opaque token string or Base64-decode it to look for `exp`.** An opaque format makes no guarantee of containing self-interpretable metadata.

### Distinguishing when counting starts

`expires_in` expresses a duration from when the token response was generated; the client does not know the exact instant the AS generated the response. The client can take the time **before sending the request** as a conservative baseline, or record the time the response is received and subtract a **safety margin** sufficient for latency. One should not add the entire network time onto the token's expiration.

## 3. `exp` in an introspection response per RFC 7662

With opaque tokens, the RS typically queries the AS using **Token Introspection**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-value&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
```

This is an **illustrative example**, with timestamps in seconds differing by 900 seconds.

According to **RFC 7662, section 2.2**:

- `active` is a **required** boolean field.
- `exp` is an **optional** field representing the time when the token expires.
- `iat` and `nbf` are also **optional**, when provided by the AS.
- `scope`, `aud`, `iss`, `client_id`, and other metadata are fields depending on the contract and caller permissions.

**`expires_in` and `exp` are different:**

| Property | `expires_in` | `exp` |
| --- | --- | --- |
| Where commonly seen | RFC 6749 token endpoint response | RFC 7662 introspection response, or JWT claims per profile |
| Value format | Duration in seconds | NumericDate, absolute point in time in seconds since Unix epoch |
| Consumer | OAuth client | RS, AS, or token verification system |
| Requirement per relevant RFC | RECOMMENDED in token response | OPTIONAL in introspection response |
| Example | `900` | `1893456900` |
| Common misconception | Treating it as milliseconds/Unix timestamp | Treating it as TTL seconds from the time of introspection |

The AS is the authoritative place for calculating expiration. The RS can use `exp` to bound the acceptance time of cached metadata, but **should not replace the entire introspection decision with a single `exp` comparison**.

### When the AS does not return `exp`

An introspection response:

```json
{
  "active": true,
  "scope": "reports:read",
  "aud": ["reports-api"]
}
```

does not violate RFC 7662 merely by omitting `exp`. However, if RS policy requires knowing an absolute deadline to control caching and usage time, it needs to:

1. Require the AS to return `exp` by contract; **or**
2. Use the `active` result within a defined short cache window and re-verify frequently, with another lifetime guarantee from the AS; **or**
3. Reject if sufficient evidence required by policy is missing.

**Do not infer "`active=true` and no `exp` ⇒ the token never expires."**

## 4. Who decides token lifetime?

In an opaque token architecture, the **AS decides the lifetime at issuance** based on the grant, client, scope, audience, and policy. The RS can only apply stricter limits at its own API.

An AS policy may consider:

- **Grant type:** Client Credentials, Authorization Code, or extension grants.
- **Client type and credential protection level:** confidential backend, public/mobile/browser, or workload identified via mTLS.
- **Scope:** sensitive operations such as `payments:write` may need shorter tokens than `reports:read`.
- **Audience/resource:** administrative or payment APIs may enforce different limits.
- **Session risk level:** authentication context, device, organizational policy, user/client status.
- **Revocation capability and consistency level:** cache, replicas, response latency at the RS.
- **Sender constraint:** mTLS/DPoP binding can alter risk assessment, but does not make a token immortal.

### There is no mandatory standard TTL for every access token

OAuth 2.0 does not require every access token to live 15 minutes or 1 hour. This is a **policy decision**.

| Workload example | Illustrative TTL | Reason for choice |
| --- | ---: | --- |
| Sensitive transaction API | 5 minutes | Reduce window if token is leaked |
| Internal reporting API | 15 minutes | Balance security and performance |
| Low-sensitivity batch job | 30 minutes | Reduce frequency of token requests |
| Token issued for a short task | 1–2 minutes | Limit the credential's existence window |

These numbers are **educational examples, not universal recommendations**. Choose TTL from your threat model, SLOs, detection/revocation capability, and actual refresh/introspection cost.

**The shorter the TTL, the less time a leaked token can be used**, but it can also increase token request frequency and outage risk when the AS is unavailable. Do not optimize one side while ignoring the other.

## 5. Where is opaque token expiration data stored?

An opaque token is typically an unpredictable CSPRNG string. The AS may store a **lookup identifier** and authoritative metadata in a token store.

Minimal example schema:

```sql
CREATE TABLE access_tokens (
    lookup_id      BYTEA PRIMARY KEY,
    issuer_id      TEXT NOT NULL,
    client_id      TEXT NOT NULL,
    subject_id     TEXT,
    scope          TEXT[] NOT NULL,
    audience       TEXT[] NOT NULL,
    issued_at      TIMESTAMPTZ NOT NULL,
    not_before     TIMESTAMPTZ,
    expires_at     TIMESTAMPTZ NOT NULL,
    revoked_at     TIMESTAMPTZ
);
```

`lookup_id` can be an HMAC of the raw token with a secret lookup key; that is an **implementation design**, not an RFC 6749 requirement.

The AS determines status from multiple facts:

```text
active(token, now, caller) =
    token_exists(token)
    AND token_was_issued_validly(token)
    AND (not_before absent OR now >= not_before)
    AND now < expires_at
    AND revoked_at IS NULL
    AND grant/client/subject_policy_permits(token)
    AND introspection_caller_authorized(caller, token)
```

This is an **illustrative model**, not a mandatory definition for every AS. An AS may evaluate grant, consent, subject, or sender-binding status under different policies.

**Key point:** `expires_at` is authoritative data, whereas `active` is a decision computed at verification time. A record with `revoked_at = NULL` cannot guarantee the token is active if it has passed expiration.

### Do not wait for cleanup to invalidate a token

```text
10:15:00  token hết hạn
10:25:00  job cleanup mới xóa token record
```

During that 10-minute gap, the AS must still return the token as **inactive**. Cleanup is data housekeeping, **not the enforcer of the security deadline**.

## 6. Expiration, not-before, and revocation are three different conditions

A token can be unusable for independent reasons:

| Condition | Description | Example |
| --- | --- | --- |
| **Not yet valid** | Not yet reached `nbf`/`not_before` | Token scheduled for use from 10:05, currently 10:04 |
| **Expired** | Reached or passed `exp`/`expires_at` | Expires 10:15, currently 10:15 |
| **Revoked** | AS or an authorized party revoked before expiration | Token expires 10:15 but revoked at 10:07 |
| **Grant/policy inactive** | Grant, client, or subject no longer permitted by policy | Client disabled, consent revoked if enforced by AS |
| **Wrong audience/scope** | Token is active but unusable at the called API/route | Billing token sent to Orders |
| **Wrong object/tenant** | Token valid in scope/audience but lacks data permission | User A reads User B's order |

**`exp` only speaks to expiration; it does not prove the token has not been revoked.** Nor should one look at remaining token lifetime as a reason to skip introspection or resource authorization.

## 7. Issuance, verification, and expiration flow with opaque tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant AS as Authorization Server
    participant S as Token State
    participant RS as Reports API
    C->>AS: POST /token (grant, scope, resource)
    AS->>AS: Xác thực client/grant, chọn lifetime
    AS->>S: Ghi token reference, expires_at, metadata
    S-->>AS: Commit thành công
    AS-->>C: access_token + token_type + expires_in=900
    C->>RS: GET /reports + Bearer opaque token
    RS->>AS: Introspect token (RS tự xác thực)
    AS->>S: Đánh giá expiry, revoke, policy
    S-->>AS: Trạng thái token
    AS-->>RS: active=true, exp, aud, scope...
    RS->>RS: Audience/scope/object policy
    RS-->>C: Kết quả API được phép
    Note over AS,S: Đến expires_at: token không còn active
    C->>RS: Gửi lại token đã hết hạn
    RS->>AS: Introspect sau cache miss/expiry
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

The diagram has no step where the "token changes itself" upon expiration. The opaque token value remains the same string; **the AS changes the validity conclusion over time**, and the RS may only accept it while verification evidence remains valid.

### Consistency point when issuing tokens

The AS should only return an access token successfully **after issuance state can be verified according to the consistency contract**. If a token was just written to the primary but introspection only reads an unsynchronized replica, the RS may receive `active:false` immediately after issuance. That is a **read-after-write visibility** bug, not a reason for the RS to skip checks.

## 8. How does a Resource Server verify expiration?

The RS receives a request:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

With an opaque token, the RS:

1. Parses the Bearer credential strictly, without modifying the token string.
2. Selects a **configured trusted AS/introspection endpoint**; never let the caller supply the introspection URL.
3. Obtains a fresh introspection result or a cache entry **still valid per policy**.
4. Requires `active=true`; if `active=false`, rejects.
5. If the response includes `exp`, rejects when the deadline has passed and caps cache TTL by the remaining time.
6. Checks issuer context, audience, scope, and other metadata per contract.
7. Checks permissions on the specific report/tenant.
8. Checks sender binding when the token requires mTLS/DPoP.

### Middleware pseudocode

```text
function handleProtectedResource(request):
    token = parseExactlyOneBearerCredential(request)
    if token missing_or_malformed:
        return HTTP_401

    evidence = introspectOrFreshCache(token, trustedAs, currentRS)

    if evidence unavailable_or_malformed:
        return HTTP_503   # Không cấp quyền dựa trên đoán

    if evidence.active is not true:
        return HTTP_401

    if evidence.exp present AND trustedNow >= evidence.exp:
        return HTTP_401

    if evidence.nbf present AND trustedNow < evidence.nbf:
        return HTTP_401

    requireTrustedIssuerAndCorrectAudience(evidence)
    requireEndpointScope(evidence)
    requireSenderProofIfConfigured(evidence, request)
    requireObjectAndTenantAuthorization(evidence, request)

    return handleBusinessOperation()
```

This is a logical model, not full production middleware. **`exp` and `nbf` are optional fields per RFC 7662**; when they are absent, the RS must follow the verification contract with the AS rather than assigning an arbitrary expiration.

## 9. TypeScript example checking expiry and token conditions

The following code evaluates **metadata already obtained via introspection from a trusted AS**. It does not itself perform HTTP, TLS, introspection caller authentication, or object permission checks.

```typescript
type Introspection = {
  active: unknown;
  exp?: unknown;       // Unix seconds nếu có
  nbf?: unknown;       // Unix seconds nếu có
  aud?: unknown;
  scope?: unknown;
};

type Policy = {
  audience: string;
  requiredScope: string;
  requireExp: boolean;
};

type Decision =
  | { ok: true }
  | { ok: false; reason: string };

function evaluateToken(
  data: Introspection,
  nowSeconds: number,
  policy: Policy
): Decision {
  if (data.active !== true) {
    return { ok: false, reason: "inactive" };
  }

  if (!Number.isFinite(nowSeconds)) {
    return { ok: false, reason: "invalid_clock" };
  }

  if (data.exp === undefined) {
    if (policy.requireExp) {
      return { ok: false, reason: "missing_exp" };
    }
    // Không có exp chỉ được chấp nhận khi AS-RS có
    // hợp đồng thời hạn/xác minh khác đủ an toàn.
  } else if (
    typeof data.exp !== "number" ||
    !Number.isFinite(data.exp) ||
    nowSeconds >= data.exp
  ) {
    return { ok: false, reason: "expired_or_malformed_exp" };
  }

  if (data.nbf !== undefined) {
    if (
      typeof data.nbf !== "number" ||
      !Number.isFinite(data.nbf) ||
      nowSeconds < data.nbf
    ) {
      return { ok: false, reason: "not_yet_valid" };
    }
  }

  const audiences =
    typeof data.aud === "string"
      ? [data.aud]
      : Array.isArray(data.aud) ? data.aud : [];

  if (
    !audiences.every(x => typeof x === "string") ||
    !audiences.includes(policy.audience)
  ) {
    return { ok: false, reason: "wrong_audience" };
  }

  if (typeof data.scope !== "string") {
    return { ok: false, reason: "missing_scope" };
  }

  const scopes = new Set(data.scope.trim().split(/\s+/).filter(Boolean));
  if (!scopes.has(policy.requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  return { ok: true };
}
```

**Things to remember about the example:**

- `nowSeconds` is Unix time in **seconds**, not the raw result of `Date.now()` (milliseconds) passed directly.
- `requireExp` is an **application** policy, not a mandatory requirement in RFC 7662.
- `{ok:true}` cannot be treated as complete API permission: issuer/AS, token type, sender proof, and object/tenant policy still must be checked.
- Checking `exp` does not replace `active`. The AS may revoke a token **before** expiry.
- JSON data over the network must be type-validated; TypeScript interfaces do not enforce runtime data.

## 10. Seconds, milliseconds, and NumericDate: a very common unit bug

In JavaScript:

```typescript
const millisecondsSinceEpoch = Date.now();
const secondsSinceEpoch = Math.floor(Date.now() / 1000);
```

Token response `expires_in` and introspection `exp` commonly use **seconds**, whereas `Date.now()` gives **milliseconds**.

Common bug:

```typescript
// SAI: cộng 900 (giây) trực tiếp vào mili giây.
const deadlineBad = Date.now() + 900;

// ĐÚNG về đơn vị, nếu lấy thời điểm client nhận response làm mốc.
const deadlineMs = Date.now() + 900 * 1000;
```

Even with the right unit, the second formula still needs a **safety margin** because the token may have been issued before the client received the response.

### Conversion formulas

```text
expires_in_seconds  = 900
issued_at_seconds   = 1893456000
exp_seconds         = issued_at_seconds + expires_in_seconds

exp_ms              = exp_seconds * 1000
now_seconds         = floor(now_ms / 1000)
```

This is an **illustrative example**; in practice `issued_at` and `expires_in` are not always in the same place or at the same precision.

### Timezones do not change Unix timestamps

Unix timestamps are defined relative to UTC. The UI can display local time, but the system should store and compare timestamps using timezone-independent representations. Do not convert `exp` to local time and compare it as text strings.

## 11. Clock skew: when AS, RS, and client do not share the same time

In a distributed system, machine clocks can drift apart. An RS running a few seconds fast may reject a token **earlier than expected**; an RS running slow may accidentally accept a token **after the actual deadline** if it checks time locally using an inaccurate clock.

### Three sources of time discrepancy

1. **Clock skew:** AS/RS/client clocks differ.
2. **Network latency:** requests and responses take time to travel across the network.
3. **Scheduling delay:** tokens are issued, cached, or processed late due to queues, CPU, or retries.

### Handling principles

- Synchronize clocks using NTP or trusted time infrastructure.
- Use an appropriate time source within the AS to determine `expires_at`.
- Distinguish **wall clock** (Unix time) from **monotonic clock** (measuring durations/cache TTL); do not use wall clock to measure elapsed time if the system can adjust the clock.
- The client should request a new token **early before the deadline** to avoid boundary errors.
- The RS must restrict accepting tokens after `exp` per security policy.

### Should leeway after `exp` be allowed?

Some JWT libraries allow **clock leeway** to tolerate clock drift when comparing claims. However, leeway after `exp` means **expired tokens may be accepted** within that window. With opaque tokens, the RS typically relies on the AS's `active` status, so it should not arbitrarily extend lifetime beyond the authoritative decision.

If the system allows a tolerance, it must clearly specify **the limit, responsibility, and security impact**. For strict expiry enforcement, prioritize **clock synchronization, client-side safety margins, and tight cache TTLs** instead of extending token validity at the RS.

## 12. Introspection caching: do not use expired active results

An RS can cache introspection results to reduce network latency and AS load. However, once `exp` is reached, a previously cached `active:true` **is no longer grounds to permit access**.

Example:

```text
10:14:52  RS introspect token:
          active=true, exp=10:15:00

TTL cấu hình RS: 30 giây
Thời gian token còn: 8 giây

TTL cache hợp lệ <= 8 giây
Nếu safety margin 1 giây: <= 7 giây
```

### Illustrative TTL formula

```text
time_left = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, time_left))
```

If the RS knows another limit (policy expiration, issuer disable, session limit), the TTL must be bounded by that limit as well.

**Do not set a fixed 5-minute TTL for all tokens** when some tokens only have 20 seconds left to live. Nor should you use the `expires_in` of another client's token as the bound for the entire cache.

### TypeScript example for calculating TTL

```typescript
type CacheTtlInput = {
  nowSeconds: number;
  expSeconds?: number;           // Có thể thiếu theo RFC 7662
  configuredMaxSeconds: number;
  safetyMarginSeconds: number;
  maxSecondsWhenExpMissing: number;
};

function calculateIntrospectionCacheTtl(
  x: CacheTtlInput
): number {
  const configured = Math.max(0, x.configuredMaxSeconds);

  if (x.expSeconds === undefined) {
    // Chỉ dùng fallback nếu hợp đồng AS-RS cho phép cache ngắn
    // khi introspection không trả exp.
    return Math.min(
      configured,
      Math.max(0, x.maxSecondsWhenExpMissing)
    );
  }

  if (!Number.isFinite(x.expSeconds) ||
      !Number.isFinite(x.nowSeconds)) {
    return 0;
  }

  const remaining =
    x.expSeconds - x.nowSeconds - Math.max(0, x.safetyMarginSeconds);

  return Math.max(0, Math.min(configured, remaining));
}
```

**Function limitations:** configuration inputs must be validated separately (non-negative, finite, valid units); use floats/seconds appropriate for the cache store. The function does not cache by itself, does not handle `active:false`, does not measure monotonic time, and does not decide access permissions. It must only be called when **the introspection response has been verified as valid**.

### Do not use the raw bearer token as a cache key

A cache key can use:

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Cached results must be bound to the issuer/RS/policy context; do not use Orders API metadata to make decisions for Billing API. The HMAC key must be protected and rotated. This is an implementation choice, not a mandatory OAuth formula.

**Expiry is the upper bound of an active cache, but TTL must also reflect revocation lag and endpoint sensitivity.**

## 13. Early revocation and the stale cache window

Suppose a token has `expires_at=10:15:00`, but is revoked at 10:07:00.

- The AS updates revocation state in the authoritative token/grant store.
- A fresh introspection from a consistent read source must conclude inactive.
- The RS may be holding `active:true` in cache from 10:06:58 with a 20-second TTL.
- Without invalidation, the RS may continue using the cache until nearly 10:07:18, even though the AS has revoked it.

**Expiry and revocation are two different ways a token stops working:**

| Aspect | Expiry | Revocation |
| --- | --- | --- |
| Known in advance? | Usually known at issuance | Can happen at any time before expiration |
| Related metadata | `expires_at`, `exp`, `expires_in` | `revoked_at`, grant status, policy |
| Predictable by RS via introspection? | Can bound cache using `exp` if received | Cannot be predicted from `exp` |
| Cache handling | Do not use after deadline | Bound TTL, invalidation/event if available |
| Impact of AS disconnection | RS can still block based on `exp` | Cannot learn new revocations if only keeping old cache |

### Revocation can propagate slowly from the AS itself

Even if the RS does not cache, the AS might read from a replica that has not received the revoke record yet. In that case, the AS may inadvertently return `active:true` after the revocation write time.

The actual stale-state window depends on:

```text
authoritative revoke commit
  -> AS replica/AS cache propagation
  -> RS introspection cache expiry/invalidation
  -> enforcement tại API
```

**Do not conclude "revocation takes effect within at most 20 seconds" just because the RS sets TTL=20 seconds** if AS replicas also have lag. You must measure end-to-end and document the AS consistency contract.

## 14. Clients should request a new token before expiration

An OAuth client should not wait until `expires_in=0` to request a token, because an in-flight request may arrive at the RS after the deadline.

### Simple client timeline

```text
10:00:00  Nhận access token, expires_in=900
10:14:00  Chủ động chuẩn bị token mới (trừ 60s safety margin)
10:14:05  Nhận token mới theo grant/refresh flow hợp lệ
10:14:06  Request tiếp theo dùng token mới
10:15:00  Token cũ hết hạn dù client còn giữ chuỗi
```

**60 seconds is only an example**, not a mandatory OAuth rule. The margin needs to account for network, AS latency, clock skew, sensitivity, and total TTL. If a token only lives 30 seconds, a 60-second margin makes no sense.

### Computing the deadline on the client

A conservative strategy:

1. Capture the timestamp **before sending the token request**.
2. Receive `expires_in` from the AS.
3. Set local deadline = request-start + `expires_in`, then subtract the safety margin.
4. Use **monotonic elapsed time** for in-process lifecycle if available, avoiding anomalies from wall-clock adjustments.
5. If the AS returns a new token, atomically update token+deadline; subsequent requests use a valid snapshot.
6. Do not retain a token indefinitely just because token refresh failed.

Illustrative TypeScript example on Node.js:

```typescript
import { performance } from "node:perf_hooks";

type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

// Hàm do ứng dụng cung cấp: xin token qua grant hợp lệ.
// Nó phải giữ bí mật credential và không log token response.
declare function fetchNewToken(): Promise<TokenResponse>;

type CachedToken = {
  value: string;
  safeUntilMonotonicMs: number;
};

let cache: CachedToken | undefined;
let inFlight: Promise<CachedToken> | undefined;

async function getUsableAccessToken(): Promise<string> {
  const now = performance.now();
  if (cache && now < cache.safeUntilMonotonicMs) {
    return cache.value;
  }

  // Single-flight: nhiều request cùng chờ một lần xin token.
  if (!inFlight) {
    inFlight = (async () => {
      const requestStartedAt = performance.now();
      const response = await fetchNewToken();

      if (typeof response.token_type !== "string" ||
          response.token_type.toLowerCase() !== "bearer" ||
          typeof response.expires_in !== "number" ||
          !Number.isFinite(response.expires_in) ||
          response.expires_in <= 0 ||
          typeof response.access_token !== "string" ||
          response.access_token.length === 0) {
        throw new Error("Invalid OAuth token response");
      }

      // Margin minh họa: nhỏ hơn TTL; tối đa 60 giây.
      const marginSeconds = Math.min(
        60,
        Math.max(1, response.expires_in * 0.1)
      );
      const safeLifetimeSeconds =
        Math.max(0, response.expires_in - marginSeconds);

      const next: CachedToken = {
        value: response.access_token,
        safeUntilMonotonicMs:
          requestStartedAt + safeLifetimeSeconds * 1000
      };
      cache = next;
      return next;
    })().finally(() => {
      inFlight = undefined;
    });
  }

  const next = await inFlight;
  if (performance.now() >= next.safeUntilMonotonicMs) {
    throw new Error("Token already too close to expiry");
  }
  return next.value;
}
```

**Example limitations:**

- The model only works **within a single process**; it does not synchronize tokens across multiple pods/instances.
- `fetchNewToken` may use Client Credentials or Refresh Token Grant depending on the client; one must not assume any grant is always valid.
- If the new token is already close to expiry because the AS request was too slow, the code **does not** use that token for subsequent requests.
- Timeout/retry/backoff, retry-then-401 policy, full schema validation, AS call rate limiting, or startup recovery are not yet implemented.
- Do not store raw access tokens to disk/logs/metrics; in-memory `cache` also needs secure management.
- `performance.now()` is suitable for measuring elapsed time within a process; on process restart, credentials must be requested/recovered through a secure procedure.

**The primary optimization is not using an expired token**, not "trying to keep the old token when fetching a new one fails."

## 15. What to do when an access token expires: refresh token and re-requesting a grant

An expired access token **cannot be revived by sending the same old string with `refresh=true` to the RS**.

Depending on the grant/client, the client can:

- **Use a refresh token** at the token endpoint if the AS issued one and the client is allowed.
- **Re-execute the Client Credentials Grant** using the client's credentials to obtain a new access token.
- **Restart the authorization flow** if the grant/refresh token is no longer valid or the user needs to re-authenticate/re-consent.
- **Stop the operation and report an appropriate error** if a new token cannot be obtained.

### Refresh tokens have their own lifetime

`refresh_token` is not identical to an access token:

| Property | Access token | Refresh token |
| --- | --- | --- |
| Target | Resource Server | Authorization Server token endpoint |
| Purpose | Request API access | Request new access tokens per grant/policy |
| Lifetime | Usually shorter | Can be longer, depending on policy |
| Revocation | Can be revoked directly | Can be revoked/rotated independently |
| Introspection | Can be introspected if supported by AS | May be introspectable per profile/caller permission; should not be used at RS |
| Credential leak | Can be used on APIs currently allowing it | Can request new tokens if not sufficiently protected |

RFC 6749 states that **a refresh token should generally not be issued with the Client Credentials Grant**. In that flow, the client typically requests a new token using client credentials when needed.

**Refresh token rotation** and reuse detection are useful measures depending on the threat model and current security standards. When the AS rotates a refresh token after a single use, the client must store the new token securely and not assume the old refresh token remains valid.

### Handling `invalid_grant` errors

If a refresh token has expired, been revoked, or is no longer valid, the AS may return an `invalid_grant` error per OAuth. The client should not retry indefinitely with the same refresh token; it needs to fall back to re-login/re-authorization or handle the service error per policy.

## 16. When multiple requests hit the deadline together

In systems with hundreds of concurrent requests, an expiry boundary can cause a **thundering herd**:

```text
Nhiều request -> cache thấy token sắp hết hạn
              -> cùng gọi /token
              -> tăng tải AS
              -> timeout/retry dây chuyền
```

Solutions:

- **In-process single-flight**: one request fetches the token, other requests share the same result.
- **Jittered renewal scheduling** across multiple instances, while still staying before the security deadline.
- **Bounded retry/backoff** when the AS encounters transient errors.
- **Classify 401s:** if the RS rejects an inactive token, do not retry indefinitely with the same token.
- **Do not temporarily use an expired token** to weather an outage.
- **Limit grant exchange attempts** per request to avoid loops when credentials or grants are invalid.

### Do not automatically retry non-idempotent operations

If the API request is `POST /payments`, the token may expire right while the request is being processed. The client must control **idempotency** and outcome state before re-sending the business operation after obtaining a new token. Re-sending the same payment can cause duplicate effects if the API lacks an idempotency key or appropriate retry contract.

Exchanging for a new token **does not prove the old request was not processed**.

## 17. When introspection or the AS fails near expiration

This is when **availability** and **security** conflict most sharply.

Example:

```text
10:14:58   RS có cache active, token exp=10:15:00
10:15:00   Cache phải hết hiệu lực chậm nhất tại deadline
10:15:01   AS introspection timeout
```

The RS **must not use an active cache past its deadline** just because the AS cannot answer. Without valid verification evidence, the RS must **fail closed**, returning a temporary error or requiring another token per contract.

| Situation | Conclusion | Appropriate RS behavior |
| --- | --- | --- |
| Introspection HTTP 200 + `active=true`, before `exp`, sufficient permissions | Active evidence present | Proceed to evaluate API/tenant |
| HTTP 200 + `active=false` | Inactive token | Reject, typically 401 |
| HTTP 200 + `active=true` but `exp <= now` | Insufficient valid time evidence | Reject, typically 401 or integration error per contract |
| AS timeout/5xx, active cache within policy TTL | Acceptable snapshot within agreed window | Can use cache and continue permission checks |
| AS timeout/5xx, cache expired | No valid verification evidence | Do not grant access; temporary error |
| Introspection response has wrong `active`/`exp` types | Protocol/schema error | Do not grant access |
| Wrong token issuer/audience even if not expired | Wrong token context | Reject |
| Insufficient scope, token not expired | Insufficient permissions | Reject, typically 403 |

**Do not blindly turn timeouts into `active=false` in operational analysis**, because an inactive token and inability to verify have different root causes. However, neither is a condition for allowing the request.

### Increasing fault tolerance without opening access

- Multiple AS introspection instances behind a trusted load balancer.
- Short, bounded timeouts, bounded retry/backoff, circuit breaker.
- Positive caching during valid windows, with TTL capped by `exp` and policy.
- Manage replicas/consistency so the AS does not return stale state for too long.
- Early alerting on token endpoint failures and client-side refresh failures.
- Design SLOs for latency and state verification.

**Do not send an opaque token to an arbitrary introspection URL suggested by the client** to "try another AS" when the primary AS fails; doing so can leak credentials.

## 18. HTTP status codes related to access token expiry

When the RS receives an expired token, **RFC 6750** describes `invalid_token` for expired or invalid tokens.

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
Cache-Control: no-store
```

The client can handle this `401` by requesting a new access token via a valid flow and retrying only when safe.

If the token is **not expired** but lacks scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
Cache-Control: no-store
```

If the RS cannot verify due to an AS outage and has no valid cache, the API may use `503 Service Unavailable` per contract and the fail-closed principle.

### Avoid disclosing too many details

There is no need to return the exact revocation timestamp, token lookup ID, user info, or raw token to the caller to explain `invalid_token`. Those details can aid enumeration or leak data.

In internal logs as well, record only **reason enum, request ID, route, latency**, and minimal permitted metadata; do not log the full Bearer header.

## 19. Expiry in multi-region and replica architectures

Multi-region deployments may look like:

```mermaid
flowchart TD
    C["OAuth Client"] --> GW["API Gateway"]
    GW --> RSA["RS vùng A"]
    GW --> RSB["RS vùng B"]
    RSA --> IA["AS Introspection A"]
    RSB --> IB["AS Introspection B"]
    IA --> DB[("Token State primary/quorum")]
    IB --> REP[("Token State replica")]
    DB -.-> REP
```

Scenarios to note:

1. **Newly issued token:** token store committed, but region B replica has not seen it yet; introspection in B may temporarily return inactive.
2. **Nearly expired token:** region B RS has clock drift causing cache TTL miscalculation.
3. **Revoked token:** region B AS reads a stale replica and returns active even though region A AS wrote the revoke.
4. **Failover:** old cache or state is restored; the system must not resurrect expired/revoked tokens.
5. **Connection partition:** one cannot simultaneously guarantee infinite availability using stale state and guarantee immediate enforcement of new revoke/expiry decisions.

### Architectural decisions to formalize in a contract

- At what point is a token considered **successfully issued**?
- Does introspection read from primary, quorum, or replica; what read-after-write guarantees exist?
- How is propagation lag of revocations and policy changes bounded?
- Are AS/RS clocks synchronized and monitored for skew?
- What is the maximum stale-cache limit for each API category?
- When the AS loses verification capability, what is the fail-closed policy for sensitive routes?

**Access token TTL and introspection cache TTL are two different quantities.** Token TTL may be 900 seconds, while the validity-check cache may be only a few seconds or tens of seconds depending on risk.

## 20. Comparing expiry of opaque tokens and JWT access tokens

| Aspect | Opaque access token + introspection | Self-contained JWT access token |
| --- | --- | --- |
| Where expiry metadata is stored | Usually at AS/token state | `exp` claim in signed JWT, optionally with AS state |
| How RS knows token is expired | AS returns `active=false` or `exp` via introspection; RS bounds cache | RS verifies signature and checks `exp`/claims per profile |
| Early revocation | AS can update status; RS is subject to cache/replica lag | Claims do not change; needs state check/denylist or short TTL for fast revocation |
| AS dependency on cache miss | Usually yes | Can verify locally if keys/policies remain valid |
| Clock skew consequences | AS/RS/client need a time contract | RS needs to handle `exp`/`nbf` and clock sync |
| Scope/audience | Metadata provided by AS; RS checks | Verified claims; RS checks |
| After expiry | Not accepted | Not accepted |

**JWTs are not unrevocable by default; opaque tokens are not immediately revocable by default.** The difference lies in how evidence is provided and state dependency, whereas cache/revocation consequences are determined by the specific architecture.

Do not assume that only tokens with three dot-separated segments have expiration. **Opaque access tokens have complete expiration even though the token string does not contain a readable `exp`.**

## 21. Real-world scenario: Inventory Worker and Reports API

**Context:**

- Inventory Worker uses the **Client Credentials Grant** to request an opaque access token.
- The AS issues a token for `reports-api`, scope `reports:read`.
- Access token TTL: 900 seconds.
- Reports API introspects with a trusted AS and caches active results for at most 30 seconds.
- Cache policy subtracts 1 second safety margin if `exp` is present.
- No refresh token; the worker re-requests a token using client credentials when needed.

### Timeline

| UTC Time | Event | Meaning |
| --- | --- | --- |
| 10:00:00 | AS issues T1, `expires_in=900`, expires 10:15:00 | Client stores token and deadline |
| 10:00:02 | Worker uses T1 to call Reports API | RS introspects, checks audience/scope |
| 10:14:00 | Worker proactively requests T2 before expiry | Avoids new requests using an expiring token |
| 10:14:52 | An in-flight request with T1 arrives at RS | AS returns `active=true`, `exp=10:15:00` if not revoked |
| 10:14:52 | RS computes cache TTL | 30s configured, but only 8s left; minus 1s margin leaves at most 7s |
| 10:14:55 | Administrator revokes T1 (hypothetically) | AS source of truth marks inactive |
| 10:14:56 | RS may still have active cache for T1 | Stale-revocation window within designed TTL |
| 10:14:59 | Max cache for T1 expired per margin | RS must re-introspect before allowing |
| 10:15:00 | T1 reaches absolute expiry | T1 is not accepted, even if record remains in store |
| 10:15:01 | AS times out if RS tries to introspect T1 | RS denies because no valid evidence remains |

**Analysis:**

- The Worker requesting T2 **does not automatically revoke T1**. T1 is only invalidated by expiry, revocation, or another AS rule.
- If T1 is revoked at 10:14:55, a cache entry fetched with `active:true` at 10:14:52 may allow some requests up to nearly 10:14:59 **without invalidation**, though never past expiry.
- An RS requiring **near-instant revocation** must strengthen read consistency/invalidation or tighten TTLs further; `expires_in=900` alone is not enough.
- The Worker must distinguish expired-token errors from `403` insufficient permissions. Requesting a new token with **the same scope cannot fix an object/tenant authorization error**.

## 22. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `expires_in=900` as a timestamp | Token falsely considered expired | Treat as duration in seconds |
| Comparing `Date.now()` directly against `exp` | Off by a factor of 1000 | Convert to the same unit |
| Waiting until exact deadline to request new token | Requests arrive at RS after expiry | Refresh early with a reasonable margin |
| Treating missing `expires_in` as an infinite token | Client uses credentials forever | Establish a clear lifetime/renewal contract |
| Treating missing `exp` in introspection as always violating RFC | Unnecessary integration rejections | `exp` is OPTIONAL; policy may require it separately |
| Treating missing `exp` as having no expiration | RS caches indefinitely | Short TTL and AS contract |
| Checking only `expires_at`, ignoring revocation | Revoked token still works | Introspect/evaluate full state |
| Caching `active:true` longer than `exp` | Accepting expired tokens | Cap cache TTL by expiry |
| Computing cache TTL at issuance instead of introspection | Using snapshot for too long | Compute from remaining time |
| Reading token store from a lagging replica without contract | New tokens false inactive, revoked false active | Design consistency/read path |
| Allowing infinite stale cache during AS outage | Fail open | Never use expired cache |
| Retrying token requests en masse near expiration | AS overload | Single-flight, jitter, bounded backoff |
| Auto-retrying non-idempotent POST after 401 | Can create duplicate actions | Use idempotency/result verification |
| Treating `client_id` or scope as proof token is active | Bypasses verification layer | Check `active` and policies |
| Using unexpired Billing token at Orders | Cross-resource replay | Audience validation |
| Logging raw token to debug `invalid_token` | Credential leak | Audit ID/reason enum without token |
| Assuming expired access token means expired refresh token | Leads to unnecessary re-logins | Distinguish the lifecycles of both credentials |
| Assuming a valid refresh token revives T1 | Using stale expired token | Obtain and use the new token |
| Using adjustable wall-clock to measure cache TTL uncontrolled | TTL drifts/miscalculates | Sync clocks, use monotonic elapsed time |

## 23. Testing expiration and the verification chain

The test matrix should cover the **AS, client, RS, replica, cache, and clock** layers.

| Scenario | Expected result |
| --- | --- |
| Newly issued token, `expires_in=900` | Client understands duration of 900 seconds correctly |
| Token with future `exp` and AS `active=true` | RS can proceed to check audience/scope/policy |
| `now == exp` | Token is considered expired |
| `now > exp` | Token is not accepted |
| `now < nbf` | Not yet accepted |
| `exp` is a string instead of number per contract | Reject invalid metadata |
| Introspection missing `exp` when policy requires it | Reject per contract |
| Introspection missing `exp` when contract permits | Can proceed with tight TTL |
| AS returns HTTP 200 + `active=false` | RS returns 401, does not treat HTTP 200 as active |
| Record still in DB after expiry | AS returns inactive |
| Token revoked before `exp` | AS confirms inactive once state is consistent |
| RS caches `active:true` with 30s TTL, token has 4s left | Cache TTL does not exceed remaining lifetime minus margin |
| RS active cache expires, AS times out | Fail closed, do not use stale cache |
| Client receives token response after high network latency | Client deadline has conservative margin |
| Client uses `Date.now()` with wrong units | Test detects and fixes it |
| RS clock drifts fast/slow | Behavior within published clock policy limits |
| Hundreds of requests see token near expiry simultaneously | Client single-flights, does not send hundreds of token requests |
| Newly issued token not yet visible to AS replica | Detects read-after-write lag; does not skip validation |
| AS replica hasn't synced revoke | Measures end-to-end revoke enforcement lag |
| Token expired and client refresh fails | Client does not use old token |
| Access token expired, refresh token still valid | Client requests new token per grant/policy |
| Refresh token expired/revoked | Client handles `invalid_grant`, does not retry infinitely |
| Client Credentials Grant | Can request new access token via client credentials; no default refresh token |
| Unexpired token with wrong Billing audience | Orders API rejects |
| Unexpired token lacking scope | RS rejects, typically 403 |
| Unexpired token, sufficient scope, wrong tenant | RS rejects per object-level policy |
| mTLS/DPoP-bound token missing proper proof | RS rejects even if `exp` is in the future |
| API POST executed but client received 401/timeout | Retry only per idempotency contract |

### A Given–When–Then scenario

```gherkin
Feature: Hết hạn opaque access token tại Resource Server

  Scenario: Token vừa tới hạn hết hạn
    Given AS đã cấp opaque token T với exp là 10:15:00 UTC
    And Reports API dùng introspection/cached evidence hợp lệ
    When request tới tại 10:15:00 UTC
    Then token T không được chấp nhận
    And Reports API không trả dữ liệu được bảo vệ

  Scenario: Cache introspection không được vượt thời hạn token
    Given token còn hiệu lực 6 giây
    And cache TTL cấu hình là 30 giây
    When RS cache introspection active=true
    Then TTL thực tế không được vượt 6 giây
    And nếu có safety margin thì TTL phải ngắn hơn

  Scenario: AS timeout khi cache đã hết hạn
    Given token introspection cache không còn hiệu lực
    And Authorization Server không thể trả response
    When client gọi protected resource
    Then RS không coi token active
    And RS trả lỗi tạm thời theo API contract
```

The `gherkin` above is an illustrative scenario, not a complete executable test suite.

## 24. Monitoring and auditing token expiration

Metrics to track:

- **Token issuance rate** and `expires_in` distribution by grant/client/scope profile.
- **Token endpoint latency**, issuance failures, and client retry rate.
- **Introspection active/inactive ratio**, HTTP 5xx/timeouts, and p95/p99 latency.
- **Cache hit/miss**, actual TTL, and rate of entries expiring before `exp`.
- **Expired-token rejections**, revoked-token rejections, and scope/audience rejections; do not lump all types into one reason.
- **Clock drift** across AS/RS instances.
- **Read-after-write visibility lag** of newly issued tokens.
- **Revocation propagation/enforcement lag** across AS replicas and RS caches.
- **Refresh failures**, `invalid_grant`, and count of concurrent token requests.
- **API retry/idempotency failures** near token expiration.

### Auditing without leaking credentials

Example:

```json
{
  "event": "oauth.resource_access.denied",
  "request_id": "req-922",
  "service": "reports-api",
  "route": "GET /v1/reports/{id}",
  "reason": "invalid_token",
  "introspection_source": "fresh",
  "status_code": 401
}
```

Do not log:

- `Authorization` header or raw opaque access token.
- Refresh token, client secret, client assertion.
- Full token responses or raw introspection request bodies.
- Raw token as a cache key or metric label.
- `sub`/username/tenant ID when unnecessary for monitoring purposes.

If you need to correlate a token across requests, use a controlled internal audit ID or an HMAC fingerprint with a private key and privacy policy; do not turn tokens into high-cardinality labels.

## 25. Expiration lifecycle design checklist

### Authorization Server

- [ ] Has distinct lifetime policies by grant/client/resource/scope/risk.
- [ ] Returns `expires_in` when clients need to manage TTL; does not force clients to guess.
- [ ] Stores authoritative `expires_at` and compares using a trusted time source.
- [ ] Expired tokens are inactive even while records remain in the store.
- [ ] Introspection returns properly typed `active`, returning metadata only to authorized RSs.
- [ ] `exp`, `iat`, `nbf`, if returned, use NumericDate units properly.
- [ ] Has read-after-write and consistency design for issuance/revocation.
- [ ] Token/grant revocation has clear rules, distinct from expiry.
- [ ] Instances/replicas synchronize clocks and measure state lag.

### OAuth client

- [ ] Does not decode opaque tokens to infer expiry.
- [ ] Distinguishes `expires_in` (seconds) from Unix `exp` (seconds) if provided by contract.
- [ ] Uses an appropriate safety margin and proactive renewal mechanism.
- [ ] Single-flight/jitter/backoff to avoid overloading the token endpoint.
- [ ] Does not use expired tokens when the AS or refresh fails.
- [ ] Refresh tokens, if issued, have separate lifecycle and protection.
- [ ] Retries non-idempotent operations according to a safe contract.
- [ ] Does not log access/refresh tokens in requests, responses, or exceptions.

### Resource Server

- [ ] Introspection is sent only to a configured trusted AS over TLS.
- [ ] `active=false` is always rejected, even when HTTP introspection returns 200.
- [ ] Has clear rules when `exp` is missing or mistyped; does not assume infinite token life.
- [ ] Checks `now >= exp` when `exp` is present per contract.
- [ ] Cache TTL is bounded by `exp`, policy, and revocation lag requirements.
- [ ] Cache keys isolate issuer/RS/policy without exposing raw bearer tokens.
- [ ] If cache expires and AS cannot verify, does not open access.
- [ ] Scope, audience, principal, and object/tenant authorization are checked independently.
- [ ] mTLS/DPoP sender constraints are verified when required by profile.
- [ ] Has tests for expiry boundaries, skew, replica lag, revocation, and failover.

## 26. Self-check questions

1. Does `expires_in=900` mean 900 seconds of duration or a Unix timestamp?
2. Why can a token still be inactive before `exp` is reached?
3. Why must the AS not wait for cleanup before considering a token expired?
4. Is `exp` in an introspection response required by RFC 7662?
5. If a response omits `exp` but returns `active:true`, how should the RS decide?
6. Why should a client generally request a new token **before** expiration?
7. What is the problem with comparing `Date.now()` directly against NumericDate `exp`?
8. Is a 60-second introspection cache TTL valid when the token only has 7 seconds remaining?
9. Why might early revocation not take effect immediately at the RS?
10. When the RS cache TTL expires and the AS is in an outage, may the RS use stale metadata?
11. Do refresh tokens and access tokens have the same lifetime? Why?
12. In the Client Credentials Grant, what does the client typically do when the access token expires?
13. Why can multiple concurrent requests seeking a new token cause a thundering herd?
14. Why does requesting a new token after a `401` not fix a `403` insufficient scope or wrong tenant error?
15. For `POST` requests, why must retries after token errors consider idempotency?
16. How must an API handle a token that is not expired but has the wrong audience?
17. Which metrics demonstrate revocation lag bounds in a multi-region system?
18. What is the fundamental difference between checking expiry on an opaque token versus a JWT?

## 27. Key takeaways

**Access token lifetime** is a time boundary that the authentication system must enforce. **`expires_in` in an OAuth token response** is a duration in seconds that the client uses to schedule requesting a new token; **`exp` in an introspection response** is an absolute timestamp if provided by the AS. With opaque tokens, **the AS is the source of truth for validity**, while the RS relies on introspection and only caches evidence within **a window not exceeding expiry**.

**Expiration, revocation, insufficient scope, and wrong audience are independent reasons to reject a request.** An unexpired token does not by itself guarantee resource access permissions, and an expired token does not become active again simply because a refresh token is still usable or the AS is failing.

A secure design requires **client safety margins, correct time units, clock synchronization, bounded introspection cache TTLs, revoked-state handling, and fail-closed behavior when verification is impossible**. How long or short a TTL should be depends on actual risk, performance, availability, and revocation requirements — not a fixed number applied to every system.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): section 5.1 on `expires_in`, access token responses, and refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): mandatory `active`; optional `exp`, `iat`, `nbf`, and other metadata.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): handling expired bearer tokens, `invalid_token`, and HTTP challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access and refresh tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): NumericDate and meaning of `exp`, `nbf`, `iat` in JWTs.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based sender-constrained access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraints via proof-of-possession.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and time validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern recommendations on access tokens, grants, and client security.
