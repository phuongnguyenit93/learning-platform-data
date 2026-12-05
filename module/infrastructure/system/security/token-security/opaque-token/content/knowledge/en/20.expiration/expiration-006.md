# Soon-to-Expire Tokens

An **opaque access token** is issued by an Authorization Server (AS) for a client to call a Resource Server (RS) for a defined period. As expiration approaches, the client risks sending a token that was valid when preparing the request yet expired before the API processed it; the system may return bursts of `401` errors, perform multiple concurrent refreshes, or cause unnecessary user disruption.

**"Soon-to-expire token" is not a separate standard state in RFC 6749 or RFC 7662.** It is an **operational and policy concept**: the token has not expired, but its remaining validity is too short relative to a safety threshold designed by the client or system. It must be distinguished from an **expired token**, **revoked token**, **expired refresh token**, **no-longer-valid authorization grant**, and **Authorization Server error**.

In opaque-token systems, the AS typically stores `issued_at`, `expires_at`, scope, audience, and state server-side. The RS receives the token via `Authorization: Bearer ...`, introspects with the AS, and enforces `active`, `exp`, `aud`, `scope`, and business permissions. **Proactive client renewal before expiration** is a UX-improvement technique; it **must not cause the Resource Server to accept tokens past expiration**.

This lesson belongs to the **Expiration** chapter and focuses on detecting soon-to-expire tokens, calculating safety margins, refreshing early without being too early, handling concurrency/rotation, in-flight requests, introspection caches, revocation, fail-closed behavior, monitoring, and practical testing.

## 1. Distinguishing four easily conflated states

| Situation | Example | What can be done | What must not be inferred |
|---|---|---|---|
| **Unexpired and not near expiry** | 8 minutes left, refresh threshold 1 minute | Continue using if token and request are valid | Do not infer the token is definitely unrevoked |
| **Soon-to-expire** | 40 seconds left, refresh threshold 60 seconds | Proactively request a new token if a valid grant exists | Do not treat the old token as expired solely because it crossed the threshold |
| **Expired** | `now >= exp` | Do not continue accepting; client requests a new token per permitted flow | Do not arbitrarily add a 60-second "grace" period |
| **Revoked before expiry** | AS revoked it, `exp` still 5 minutes away | Fresh introspection may return `active:false` | Do not keep using it just because `exp` has not arrived |

**Near-expiry is a scheduling signal, not authorization evidence.** The client may use the old token while still unexpired during refresh preparation if policy allows, whereas the RS must still verify that the token is genuinely permitted at request time.

### 1.1. Two different perspectives

The **Client** primarily wants to answer: *"If I start an API request right now, should I get a new access token first?"*

The **Resource Server** wants to answer: *"Is the access token presented in this request still accepted and authorized for my API right at verification time?"*

The **Authorization Server** wants to answer: *"Is this token/grant/refresh credential still valid under current state and permitted to issue a subsequent token?"*

These three questions are related but cannot be replaced by a single time comparison.

## 2. Time markers and data sources

An OAuth token has multiple time-related metadata fields. For opaque access tokens, values are typically stored in the token store and may be published by the AS via introspection.

| Field/marker | Context | Meaning | Use when soon-to-expire |
|---|---|---|---|
| **`expires_in`** | RFC 6749 token endpoint response | Access token lifetime in **seconds** reported by AS to client | Client schedules early renewal |
| **`exp`** | RFC 7662 introspection; also a JWT claim in JWT contexts | **Absolute** expiration time, usually Unix seconds | RS/AS check expiration and cap caches |
| **`iat`** | Introspection metadata | When the token was issued, Unix seconds | Auditing/observability; does not by itself prove validity |
| **`nbf`** | "Not before" metadata when supported by profile | Timestamp before which the token is not yet valid | Do not assume having `iat` means always immediately usable |
| **`received_at`** | Measured on client | When client received the token response | Estimate renewal deadline |
| **`refresh_at`** | Client-designed schedule | When to **start trying** to get a new token | Proactively avoid errors at the `exp` boundary |
| **RT expiry / idle expiry** | Refresh token policy | When the refresh credential can no longer be used | Prepare re-authorization if the RT is no longer valid |
| **`revoked_at`** | Internal AS state | When the token/grant was revoked | Can make the token inactive despite many seconds left until `exp` |

Per RFC 7662, **`active` is a mandatory field** in an introspection response; `exp` and `iat` are **optional** fields. If RS policy requires knowing an absolute deadline while the AS does not return `exp`, it needs another designed guarantee mechanism; do not guess expiration from token length or request arrival time.

### 2.1. Example calculating remaining time

The AS issues an access token at **09:00:00 UTC on 2026-12-05**:

```text
issued_at = 2026-12-05T09:00:00Z
iat       = 1796461200
TTL       = 600 giây
exp       = 1796461800  (09:10:00 UTC)
```

When the client or RS measures time at **09:09:20 UTC**, the token has **40 seconds** left until `exp`. If the client's proactive refresh threshold is **60 seconds**, the token is in the **near-expiry** zone for the client even though it has not expired.

```text
remaining_seconds = max(0, expires_at - now)
near_expiry       = remaining_seconds <= refresh_margin_seconds
expired           = now >= expires_at
```

In this example, `near_expiry=true` and `expired=false`. **Do not confuse these two booleans.**

### 2.2. Seconds vs. milliseconds

`expires_in=600` means **600 seconds**, not 600 milliseconds. `exp=1796461800` is **Unix seconds**, not local timezone time. JavaScript typically returns `Date.now()` in **milliseconds**:

```javascript
const nowSeconds = Math.floor(Date.now() / 1000);
const remainingSeconds = Math.max(0, expUnixSeconds - nowSeconds);
const nearExpiry = remainingSeconds <= 60;
```

When comparing, align units. Use `long` or sufficiently wide integer types for Unix seconds on the backend to avoid 32-bit integer limits.

## 3. How early before expiration should a client refresh?

There is no mandatory "60 seconds" or "20% of TTL" threshold in OAuth 2.0. **Refresh margin** is a client policy chosen based on:

1. Network latency between client and AS, especially at p95/p99.
2. Queue wait and processing time at the AS/token endpoint.
3. Clock skew among client, AS, and RS.
4. API request duration and how long processing may take.
5. Access token TTL and application request frequency.
6. Number of clients refreshing together and AS load capacity.
7. Risk of using a nearly expired token for an operation that cannot safely auto-retry.

One way to choose a margin:

```text
refresh_margin =
    bounded_margin(
      network_latency_p99
      + token_endpoint_processing_budget
      + clock_skew_budget
      + scheduling_and_request_buffer
    )
```

`bounded_margin` is a **policy function** setting min/max bounds appropriate for the token lifetime. It is not a standard OAuth algorithm; real data must be measured to calibrate it.

### 3.1. Examples of suitable thresholds by TTL

| Access token lifetime | Illustrative margin | Client starts refresh when remaining | Remarks |
|---|---|---|---|
| 60 minutes | 2 minutes | 120 seconds | No need to refresh too early if network is stable |
| 10 minutes | 60 seconds | 60 seconds | Usually enough room for a refresh cycle, though p99 must be measured |
| 2 minutes | 15 seconds | 15 seconds | Watch mobile network latency/clock skew |
| 30 seconds | 5 seconds | 5 seconds | Short token TTL; may need architectural review if deadlines are often missed |

These are only **example parameters**, not universal defaults. The margin should not be so large that the client refreshes immediately after receiving a token, nor so small relative to actual latency.

### 3.2. Margin is not "giving the token extra lifetime"

```text
Token hết hạn lúc:      09:10:00
Client refresh từ:      09:09:00  (margin 60 giây)
RS ngừng chấp nhận:     theo exp/policy AS, không phải 09:11:00
```

**Do not add the margin onto `exp` on the RS side.** Margin is how *the client acts early*, not an extension of access token validity.

### 3.3. Not every app needs a background timer

A client with sparse traffic can do **lazy refresh** right before a request if the token is near expiry. Apps calling APIs continuously can combine a proactive refresh schedule with a check **right when the request is created**.

A one-shot timer set at login is unreliable: machines can sleep, tabs get background-throttled, mobile apps get suspended, instances restart, or system clocks change. **Remaining time must be checked at token usage time**; timers are only a UX optimization.

## 4. Computing the client-side deadline from `expires_in`

The token endpoint typically returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**The client cannot decode an opaque token to read `exp`.** It relies on `expires_in` or a separate metadata contract, recording when the response arrived and adding a safety buffer.

### 4.1. Conservative scheduling

```text
received_at_monotonic = monotonic_now()
expires_in_seconds    = 600
margin_seconds        = 60

refresh_when_elapsed >= expires_in_seconds - margin_seconds
```

With a monotonic clock in **the same process**, elapsed-time calculation is unaffected by wall-clock adjustments. For instance, JavaScript can use `performance.now()` within a page session, but cannot carry that value across a process restart. When restoring an app, securely stored timestamps or early refreshes are needed if time certainty is lost.

**The moment the AS computes `expires_in` may precede when the client receives the response.** If the client only computes `received_at + expires_in`, its predicted time may lag actual expiry due to network latency. The safety margin must cover this latency and error; do not interpret client receipt time as proof of exact issuance time.

### 4.2. More conservative formula accounting for RTT

If a client measures request start at `t_start` and response receipt at `t_end`, one option is:

```text
predicted_expiry_bound = t_start + expires_in_seconds
refresh_deadline       = predicted_expiry_bound - safety_margin
```

This **intentionally refreshes earlier**, avoiding treating the entire network delay as live token time. However, exact `expires_in` semantics, AS latency, and clock measurement still must be confirmed with the client library/AS in use; do not claim this formula produces exact `exp`.

### 4.3. Clock synchronization for Resource Servers

Resource Servers typically receive `exp` as a **Unix timestamp** from the AS; they need a trusted synchronized wall clock to verify it. When an API applies clock skew to JWT/introspection metadata, it must explicitly bound the seconds and security impact. **Never use clock skew as an unlimited "grace period" after expiry.**

## 5. Real-world "soon-to-expire token" scenarios

### 5.1. API request arrives before expiration but finishes after expiration

```text
09:09:58  Client gửi AT1 (exp 09:10:00)
09:09:59  Gateway xác minh token hợp lệ
09:10:02  Backend hoàn tất request
```

**Must a request be aborted if the token expires mid-flight?** There is no single mandatory OAuth rule applying identically to every request type. Systems must define **validity checkpoints**:

- For short HTTP requests, checking when the request is accepted is common.
- For long tasks, async jobs, WebSockets/streaming, or high-value actions, **re-checking authorization** at critical steps may be needed.
- Never let an expired token grant a long task perpetual authorization; also avoid arbitrarily aborting already-committed transactions mid-flight merely because the clock crossed `exp`.

This is **task-execution policy**, distinct from client proactive refresh policy.

### 5.2. Token has enough time for a GET request, not for a long operation

Suppose a report-download operation takes about 2 minutes. The client sees 25 seconds left on the token. If the backend only checks at entry and proceeds afterward, behavior may be valid per contract; however, if the task invokes downstream APIs needing the bearer token, those steps may fail once the AT expires.

Proper design specifies **per-hop tokens**, re-authentication, and service-to-service delegation. **Never forward a nearly expired token to microservices outside its audience** or try extending `exp`.

### 5.3. App went idle and was just reopened

A client might sleep for 15 minutes while the AT only lives 10 minutes. When the app wakes up, do not rely on a previously scheduled timer. Re-check the deadline; if the AT has expired or is near expiry, use a refresh grant if RT remains valid, or otherwise start a new authorization flow per policy.

## 6. Flow diagram for refreshing before API calls

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Orders API
    participant K as Token Store
    Note over C: AT1 còn 40 giây, margin=60 giây
    C->>C: Phát hiện near-expiry
    C->>A: POST /token grant_type=refresh_token + RT1
    A->>K: Xác minh RT1, client, grant và rotation
    K-->>A: RT1 hợp lệ, commit rotation nếu cần
    A-->>C: AT2 (expires_in=600), RT2 nếu rotation
    C->>R: Authorization: Bearer AT2
    R->>A: POST /introspect token=AT2
    A->>K: Kiểm tra trạng thái AT2
    K-->>A: AT2 active, aud, scope, exp
    A-->>R: active=true, aud=orders-api, scope=orders:read
    R->>R: Kiểm tra audience, scope, TTL và quyền đơn hàng
    R-->>C: Kết quả nghiệp vụ
```

Clients **do not necessarily have a refresh token** in every grant. With `client_credentials`, confidential clients typically authenticate themselves to request a **new access token**; RFC 6749 states refresh tokens should generally **not** be issued in this grant. For browser public clients using Authorization Code + PKCE, storing and using RTs must satisfy AS policy, rotation, or appropriate sender constraints.

## 7. Refresh token grant when AT is soon to expire

When holding a valid refresh token, the client sends a request to the **token endpoint**, **never** sending the RT to a Resource Server:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

In this example, the client is a **confidential client** accepted via HTTP Basic by the AS; public clients use other identification/binding methods per registration and grant. The AS must verify the RT, client, grant, lifetime, rotation state, scope/audience, and current policies.

A response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2-opaque-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-opaque-value"
}
```

If the AS enforces **refresh token rotation**, the client must replace RT1 with RT2 per contract. Never continue sending RT1 after it has been consumed. If the AS does not return a new refresh token, handling the existing RT must follow the AS's policy/contract; do not assume rotation always happens or that the RT always stays unchanged.

### 7.1. A new token does not automatically gain more permissions

Suppose AT1 has `scope=orders:read`, `aud=orders-api`. Refreshing is not a flow for the client to add `orders:write` or switch to `payments-api` outside the grant. The AS must verify requested scope/resource against the grant and policy. A new AT2 may:

- Have the same or narrower scope/audience than originally permitted.
- Be rejected if the grant or client was disabled/revoked.
- Have its own lifetime starting from AT2 issuance, not copying AT1's `exp`.

**A "newer" token does not mean a "more privileged" token.**

### 7.2. Refresh tokens can also be soon to expire

If the RT expires or is revoked, renewing AT **cannot** continue with that RT. Distinguish:

- `AT soon to expire` → proactively exchange using a valid RT if present.
- `RT soon to expire` → prepare user re-authorization, session continuation, or a new grant issuance process per policy.
- `RT already consumed` due to rotation → do not resend the old RT; can trigger replay detection.
- `Client/grant disabled` → do not keep auto-refreshing to "bypass" security state.

## 8. Avoiding concurrent refreshes: single-flight

An application may fire 20 parallel requests when AT has 30 seconds left. If each request calls the token endpoint independently, it can trigger **20 refreshes** for the same RT. Under refresh token rotation, multiple requests using the same RT1 risk being flagged by the AS as replay and **revoking the entire RT family** per security policy.

### 8.1. Common race condition

```text
GET /orders:   thấy near-expiry -> refresh(RT1)
GET /profile:  thấy near-expiry -> refresh(RT1)
GET /reports:  thấy near-expiry -> refresh(RT1)

AS nhận nhiều lần dùng RT1; một request thắng, các request khác thất bại.
```

**Solution:** use **single-flight** or a coordination mechanism so at most **one** refresh request runs at a time per client/session/grant pair; other requests await the same result.

```mermaid
sequenceDiagram
    autonumber
    participant Q1 as API Request 1
    participant Q2 as API Request 2
    participant M as Token Manager
    participant A as Authorization Server
    Q1->>M: getValidAccessToken()
    M->>M: AT gần hết hạn; tạo một refresh promise
    Q2->>M: getValidAccessToken()
    M-->>Q2: Chờ cùng refresh promise
    M->>A: Refresh RT1 (một lần)
    A-->>M: AT2 + RT2
    M->>M: Cập nhật AT/RT atomically trong session
    M-->>Q1: AT2
    M-->>Q2: AT2
```

### 8.2. TypeScript example: single-flight within one process

This snippet illustrates a **backend/BFF keeping credentials in a secure place**, not guidance to put RTs into public browser JavaScript. `refreshAtTokenEndpoint` is an integration function assumed to already authenticate the client to the AS, protect secrets, handle TLS, and parse responses.

```typescript
type TokenState = {
  accessToken: string;
  refreshToken: string;
  expiresAtMs: number;
};

type RefreshResult = {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
};

let tokenState: TokenState;
let refreshInFlight: Promise<string> | null = null;

declare function refreshAtTokenEndpoint(
  refreshToken: string
): Promise<RefreshResult>;

async function getAccessToken(): Promise<string> {
  const marginMs = 60_000; // Example policy; tune to latency and TTL.

  if (tokenState.accessToken &&
      tokenState.expiresAtMs - Date.now() > marginMs) {
    return tokenState.accessToken;
  }

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      const result = await refreshAtTokenEndpoint(tokenState.refreshToken);
      if (!result.access_token ||
          !Number.isFinite(result.expires_in) ||
          result.expires_in <= 0) {
        throw new Error("Invalid token endpoint response");
      }

      // Conservative clock margin is also applied when using this token.
      tokenState = {
        accessToken: result.access_token,
        refreshToken: result.refresh_token ?? tokenState.refreshToken,
        expiresAtMs: Date.now() + result.expires_in * 1000
      };
      return tokenState.accessToken;
    })();
  }

  const currentTask = refreshInFlight;
  try {
    return await currentTask;
  } finally {
    if (refreshInFlight === currentTask) {
      refreshInFlight = null;
    }
  }
}
```

**Very important limitations of this example:**

- Only coordinates within **one process**; two BFF instances sharing an RT still need per-session lock/CAS/ownership.
- `Date.now()` is used here to illustrate a relative deadline; production should add network allowances and handle clock changes.
- Updating AT and **the new rotated RT must be saved securely and consistently**; mutating an in-memory variable is insufficient if sessions live in a database.
- Fully validate `token_type`, scope, RT policy, and OAuth errors in the response; not just `access_token`/`expires_in`.
- If the new AT has a lifetime shorter than the 60-second margin, the function could refresh continuously. **Cap margin by TTL** and handle cases with no further RT.
- If refresh fails, the application must classify errors and decide on re-authorization/backoff; never log RTs.

### 8.3. Single-flight does not replace multi-instance coordination

In multi-process systems, options include:

- Distributed locks or leases per session/grant with deadlines and fencing tokens.
- Compare-and-swap on **RT generation/version** in the session store.
- A single token manager service responsible for refreshing for the session.
- Atomic refresh-token rotation on the AS, where **single-use** is enforced independently of client behavior.

Do not place a Redis lock without expiry/fencing and assume all races are solved. If a lease expires during a slow refresh, two processes can still use the old RT simultaneously. **AS-side RT state must still prevent replay/overwrites.**

## 9. Proactive refresh and retrying when an API returns 401

Renewing early lowers the probability of `401` from expiry, but does not eliminate it entirely:

- Clock skew makes the client think the token is unexpired.
- Token was revoked or client/grant disabled before `exp`.
- Token sent with wrong audience or missing sender proof.
- Request queued too long and arrived at RS after `exp`.
- Gateway/RS caches, timeouts, or policies evaluate tokens differently from the client.

### 9.1. Do not treat every 401 as "expired"

| API/AS response | Likely cause | Handling |
|---|---|---|
| API `401`, `invalid_token` and old AT was near/past expiry | Access token expired | Client may refresh **once** if grant is valid |
| API `401` with a fresh AT | Wrong audience/issuer, revoked token, wrong scheme, or policy | Do not refresh infinitely; check contract |
| API `403`, `insufficient_scope` | Token active yet lacks permissions | Needs appropriate grant/scope; **refreshing the same grant will not raise permissions** |
| API `503` | Unable to verify or API unavailable | Retry/backoff per API semantics; do not force login |
| AS token endpoint `invalid_grant` | RT/grant expired, revoked, consumed, or invalid | Stop using old RT; re-authorize per policy |
| AS `invalid_client` | Client authentication problem | Fix credentials/config; do not auto-retry infinitely |
| AS `429/5xx/timeout` | Rate-limit/infra error or unknown outcome | Backoff/jitter; handle uncertain refresh outcomes carefully especially with RT rotation |

**Timeouts during refresh can be tricky:** the AS may **have consumed RT1 and issued RT2**, yet the response never reached the client. Immediately retrying RT1 can be seen as replay by the AS. Design recovery around AS capabilities, rotation policy, and credential safety; never assume every timeout means "the refresh didn't happen."

### 9.2. Do not automatically resend every business request

If a `GET` without side effects gets `401` due to token expiration, the client can refresh and retry once per policy. However, a `POST /payments`, `POST /orders`, or write command risks **executing twice** if the application blindly retries on timeouts or unclear results.

For requests with side effects:

1. Design **idempotency keys** or operation IDs when supported by the API.
2. Retry only when there is assurance the previous attempt did not execute or retries are guaranteed idempotent by the API.
3. Never reuse the same idempotency key across different transactions.
4. Never create infinite `401 -> refresh -> retry` loops.
5. Do not auto-replay non-rereadable body streams, large file uploads, or sensitive credentials.

**API failure outcomes differ from AS token endpoint failure outcomes.** State/idempotency must be tracked at the right layer.

## 10. How should a Resource Server verify a soon-to-expire token?

With opaque access tokens, the RS typically sends introspection to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-value&token_type_hint=access_token
```

`Authorization: Basic ...` in this example is **the RS's own credential** with the AS; `token=...` is the client's access token to inspect. The client token must not be used as the RS's own introspection credential.

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1796461200,
  "exp": 1796461800
}
```

**The RS must not conclude "this token is definitely usable up to the last minute" merely from `active:true`** if the request itself arrived late, or if it is using a stale cache. It must continue to:

- Compare time against `exp` per policy.
- Check audience, scope, token type/sender constraint.
- Evaluate subject, tenant, and specific data-object permissions.
- Only reuse introspection caches still within TTL.

### 10.1. `active:true` with a very close `exp`

Suppose the AS returns `active:true` at 09:09:58, and the token expires at 09:10:00. The RS might process that response late, say at 09:10:01. If RS policy requires the token to remain unexpired when accepting the request, the token **is no longer valid** and must be rejected, even though the AS returned active earlier.

Some systems verify at **entry**; others additionally require "at least N seconds of remaining validity" for long jobs. These requirements must be defined per business logic and tested. **Do not silently extend `exp` to protect availability.**

### 10.2. If the introspection response omits `exp`

Per RFC 7662, `exp` is **optional**, while `active` is mandatory. An API can rely on AS-confirmed `active` for the current decision if the contract matches; however, **it must not invent an `exp`** or cache positive results indefinitely. If policy mandates an absolute TTL in the response, missing `exp` is a contract violation and the API should reject/alert.

## 11. Introspection caching when a token is soon to expire

An RS can cache `active:true` results to cut latency and AS load. However, the cache has **its own expiration**, which must never exceed the expiry of the token being verified.

```text
positive_cache_ttl =
    min(configured_cache_ttl, max(0, token_exp - now))
```

Example:

| `exp - now` when caching | Cache policy | Illustrative max TTL |
|---|---|---|
| 300 seconds | 15 seconds | 15 seconds |
| 30 seconds | 15 seconds | 15 seconds |
| 4 seconds | 15 seconds | 4 seconds |
| 0 seconds | 15 seconds | 0 seconds, do not cache `active:true` |
| Past `exp` | 15 seconds | Reject token per expiry |

Add clock skew/system latency safety allowances per policy when using absolute timestamps to keep caches from outliving `exp` at the RS.

### 11.1. AS returns `active:false`

```json
{"active": false}
```

This is a valid response when a token is inactive, revoked, expired, or the AS withholds status from the caller. `exp` metadata is not required for inactive tokens.

**Do not use `scope`, `aud`, or `exp` saved in an older cache to override a fresh trusted `active:false` result.**

### 11.2. Soon-to-expire token while positive cache still has time

The client sends the same AT1 repeatedly. The RS can reuse the introspection result until cache TTL expires **and before token expiration**, per chosen policy. Cached data must bind to the token, AS/issuer, Resource Server/audience, and relevant verification conditions.

Cache keys should use fingerprints/HMAC or equivalent protection, keeping raw bearer tokens out of logs or metric labels.

### 11.3. AS unavailable

| Situation | Safe handling |
|---|---|
| Positive cache unexpired and allowed by policy | May use within remaining TTL, still checking `exp`/permissions |
| Cache expired | Do not extend cache merely because AS timed out |
| Token never introspected before | Do not allow merely because Bearer header looks valid |
| Introspection HTTP 401 | RS's own credentials with AS may be wrong; do not conclude AT was revoked |
| Introspection HTTP 429/5xx/timeout | No fresh result; fail closed if no valid cache exists |

A 503 error from the API due to an introspection outage **differs from** a 401 due to an expired token; clients should not force users to re-login over network errors.

## 12. Revocation before `exp`: expiry and revocation are independent

An access token can be revoked at 09:07 even though `exp` is 09:10. Once the AS updates state, fresh introspection can return `active:false` from when the revocation takes effect.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: AT1 với exp=09:10
    R->>A: Introspect AT1 lúc 09:06
    A-->>R: active=true
    Note over A: 09:07 Admin revoke AT1
    C->>R: AT1 còn hạn, gửi tiếp
    R->>A: Introspect mới (hoặc sau cache TTL)
    A-->>R: active=false
    R-->>C: 401 invalid_token khi phù hợp
```

**Renewing before expiration does not cure revocation** if the authorization grant/client/RT family itself was invalidated. A refresh request may be rejected with `invalid_grant` or another policy error.

### 12.1. Revocation lag

Even when the AS has revoked a token, the RS may still hold an `active:true` cache for its TTL. **Revocation-to-denial latency** depends on:

- Time to update token/grant state at the AS.
- Replication lag and token store consistency.
- Introspection cache TTL at the RS/gateway.
- Presence and reliability of invalidation.
- Already-verified, in-flight requests.

If revocation within at most 5 seconds is required, a 30-second cache without invalidation **misses the target**. "The token is naturally expiring soon" does not replace emergency revocation capability.

### 12.2. Disabled clients and old tokens

When a client is disabled, the AS can:

- Block issuing new ATs/RTs.
- Make old tokens `active:false` via client-state gating.
- Revoke old grants/RTs/tokens and use a security epoch to prevent resurrection after re-enabling.

This is **token-state policy**, not an automatic consequence of RFC 6749. A disabled client can cause refreshes to fail even while AT1 has 2 minutes left; the RS must evaluate status per AS rather than trusting `exp` alone.

## 13. Soon-to-expire tokens and sender-constrained tokens

Not every access token is a pure Bearer token. In **DPoP** systems (RFC 9449), each request may require a proof signed by the key bound to the token; in mTLS certificate-bound tokens (RFC 8705), the RS must check the certificate against `cnf` metadata.

Refreshing a soon-to-expire AT **does not allow bypassing** those constraints:

1. Clients only use tokens with the matching token type/authorization scheme.
2. Fresh DPoP proofs must match the HTTP method/target, access token hash `ath`, key, and replay/nonce requirements per profile.
3. mTLS-bound tokens must have a certificate matching the request/connection.
4. If the AS issues AT2 bound to a new key per policy, client/RS must use AT2's binding rather than reusing assumptions from AT1.

**Do not downgrade a DPoP token to `Authorization: Bearer AT1` just because AT1 is about to expire and the client wants a quick retry.**

## 14. Handling multiple tabs, multiple devices, and multiple instances

**Single-process single-flight** does not solve every environment:

- Multiple browser tabs may each try to refresh the same session.
- Two BFF instances behind a load balancer may read RT1 simultaneously.
- A mobile app and backend may hold different credentials sharing a grant.
- The AS may run multi-region, have lagging replicas, or experience retry storms.

### 14.1. Coordination boundary

Identify **who actually shares the same RT**:

```text
scope_of_coordination =
    same_client
    + same_authorization_grant_or_session
    + same_refresh_token_family
```

Do not use a single global mutex across all users unnecessarily, as it creates a bottleneck; nor should you key Redis/logged locks by raw RTs. Use protected session IDs/family IDs or HMAC fingerprints.

### 14.2. Enforcing safe rotation at the AS

Upon receiving RT1, the AS needs a **single-use/atomic** mechanism:

```text
BEGIN_ATOMIC_ROTATION
    verify RT1 is current, active, bound to client and grant
    verify client/grant policy and absolute expiry
    mark RT1 as consumed
    create RT2 and new AT2 with allowed aud/scope
    save family generation/version
COMMIT
```

If RT1 is sent again, handle per replay detection policy. When changes span multiple stores (SQL/Redis/event bus), a single KV script **does not create a cross-system transaction**; explicit recovery/consistency design is needed.

### 14.3. Jitter to prevent "refresh storms"

If tens of thousands of clients have tokens expiring at 10:00:00, all refreshing at exactly 09:59:00 can overload the token endpoint.

You can use **bounded jitter to renew earlier**, e.g.:

```text
base_margin = 60 giây
jitter      = random(0..20 giây)
refresh_at  = exp_estimate - base_margin - jitter
```

Apply jitter **earlier** than the safe boundary; never add jitter pushing refresh past the deadline. Also check minimum lifetime so clients do not refresh immediately upon receiving tokens or loop continuously.

## 15. Client Credentials without refresh tokens: requesting a new AT

A `warehouse-sync` service permitted to use the `client_credentials` grant can receive an AT with `expires_in=600`. When the AT is about to expire, the backend **does not need an RT** if the AS designed the grant that way: it uses **valid client authentication** to request a new AT.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

The client must keep client secrets/private keys in a secrets manager, not embedded in frontends or arbitrarily readable images. During AS failures, the backend needs backoff, single-flight, and to honor the old AT's TTL rather than self-extending access. AS issuance rejections from a disabled client cannot be overcome by continuous retries.

### 15.1. Do not reuse AT when expired

If the token endpoint fails while the old AT has 15 seconds left, the backend may keep using the old AT **within its remaining lifetime** if API policy allows and risk is acceptable. Once expired, however, the backend must not keep sending it hoping the Resource Server will "extend the deadline" because the AS is down.

Even while unexpired, the Resource Server can still reject due to revocation, wrong audience, or insufficient scope.

## 16. Client-side access token caching vs. introspection caching

Systems often have **two easily confused caches**:

| Cache | Owner | Stores what? | Expires based on what? |
|---|---|---|---|
| **Client token cache** | Client/BFF/backend | Access token and usage lifetime metadata | `expires_in`/conservative deadline, refresh margin, session |
| **RS introspection cache** | Resource Server/gateway | AS-verified result, `active`, scope, aud, exp | Policy TTL, `exp`, and invalidation |

A client refreshing AT1 into AT2 **does not automatically purge** AT1's introspection cache entries at the RS. Similarly, an RS seeing AT1 `active:false` does not always mean the client's RT is invalid; refreshing is decided at the AS per grant/RT state.

**Do not put raw bearer tokens into Redis keys or readable logs.** Client token caches and RS caches must live in separate protected stores, with isolated read/write permissions and purge plans on logout, revocation, or incidents.

## 17. Optimizing UX without weakening security

### 17.1. "Refresh first, send API request after"

When the AT is near expiry and a request has side effects or high latency, prioritize finishing the refresh **before** sending the new request. This reduces mid-flight rejections and client replays.

### 17.2. Bounded "stale-while-refresh"

Some apps may keep using AT1 **while the token is still unexpired** while fetching AT2 in the background. This is not an OAuth requirement and carries trade-offs:

- Better suited for short, low-risk GETs with sufficient time left on the token.
- For sensitive APIs or very close `exp`, **wait for refresh** instead of sending AT1.
- Never use AT1 after `exp` simply because refresh is slow.
- If AT1 has been revoked, requests must still be rejected by the RS despite an active refresh.

### 17.3. Avoid mass logouts during temporary AS failures

An AS `503` or timeout during refresh **does not mean the refresh token was revoked**. Clients should back off, display service status if needed, and avoid wiping all sessions. However, if no valid AT remains and refresh cannot complete, the client must not call protected APIs with invalid credentials.

Only for genuine auth/grant errors such as `invalid_grant` should you transition to re-authorization per policy. Avoid unbounded retries that overload the AS.

## 18. Controlled token manager pseudocode design

The pseudocode below separates the **decision point** and **refresh point**; it is not a complete OAuth implementation:

```text
get_token_for_api(request_kind):
    current = load_protected_client_token_state()

    if current.access_token is missing:
        return perform_permitted_authorization_flow()

    remaining = estimate_remaining_validity(current)
    if remaining > configured_margin(request_kind, current.lifetime):
        return current.access_token

    if refresh_credential_or_client_grant_available:
        result = SINGLE_FLIGHT_REFRESH_BY_SESSION_OR_GRANT()

        if result.success:
            persist_AT_and_rotated_RT_consistently(result)
            return result.new_access_token

        if result.invalid_grant_or_client_disabled:
            mark_session_for_reauthorization()
            return AUTHORIZATION_REQUIRED

        if result.transient_error:
            if remaining > min_safe_remaining_for_request(request_kind):
                return current.access_token  # Only while genuinely valid.
            return TEMPORARILY_UNAVAILABLE

    return AUTHORIZATION_REQUIRED
```

Additional conditions required in an implementation:

1. `estimate_remaining_validity` uses a trusted time source and handles restarts, latency, and clock skew.
2. Margins are **capped within lifetime bounds**; never create infinite refresh loops.
3. Refresh-token rotation and storage updates have system-appropriate atomicity or CAS.
4. Protect client secrets/RTs; never log raw tokens or sensitive refresh request details.
5. Clients do not expand scope/audience beyond the grant.
6. Using the old AT while still unexpired stays within the request's risk policy.
7. API `401` responses do not trigger endless retry loops.

## 19. Error analysis: 401, 403, 429, and 503

| Where it occurs | Symptom | Possible cause | Recommended action |
|---|---|---|---|
| Resource Server | `401 invalid_token` | AT expired, revoked, wrong audience/token type | If appropriate, refresh once and re-evaluate; do not assume expiry is the only cause |
| Resource Server | `403 insufficient_scope` | Token valid yet lacks permissions | Obtain proper permission/grant; do not merely refresh old RT to escalate scope |
| Resource Server | `503` | AS/introspection unavailable or system error | Backoff/retry per API semantics; do not force login |
| Token endpoint | `invalid_grant` | RT/grant invalid, expired, revoked, consumed | Stop using RT; re-authorize per policy |
| Token endpoint | `invalid_client` | Client authentication rejected by AS | Fix configuration/credentials; do not retry blindly |
| Token endpoint | `invalid_scope` | Requested scope outside allowed permissions | Fix request/obtain new grant; do not ask for arbitrary scopes |
| Token endpoint | HTTP `429` | Rate limited | Respect `Retry-After` if present, jitter/backoff, and cap total retries |
| Token endpoint | Timeout/`5xx` | Issuance/rotation outcome may be uncertain | Separate transient errors, account for RT rotation, avoid dangerous replays |
| Introspection endpoint | HTTP `401` to RS | RS introspection credentials faulty | Integration error; do not assume user's AT was revoked |
| Introspection endpoint | HTTP `200`, `active:false` | Token inactive | RS rejects token even if `exp` is far away |

RFC 6750 `WWW-Authenticate` fields can convey `invalid_token` or `insufficient_scope` on APIs. **Do not return an OAuth `invalid_grant` error as though it came directly from a Resource Server**; `invalid_grant` belongs to token endpoint/grant processing.

## 20. Real-world scenario: Orders Portal with a soon-to-expire AT

Suppose:

```text
AS cấp AT1:        09:00:00 UTC
AT1 exp:           09:10:00 UTC
AT1 audience:      orders-api
AT1 scope:         orders:read
Client margin:     60 giây
RS cache TTL:      15 giây tối đa, không vượt exp
Refresh token:     RT1 có rotation
```

### 20.1. Success flow

| UTC Time | Event | Decision |
|---|---|---|
| 09:08:30 | Client needs to read order, AT1 has 90s left | Can send AT1 if other conditions are valid |
| 09:09:00 | AT1 has 60s left | Client initiates proactive refresh |
| 09:09:01 | Two concurrent API requests need a token | Token manager **performs only one refresh** |
| 09:09:02 | AS receives RT1, rotates to RT2, and issues AT2 | Client stores AT2/RT2 consistently |
| 09:09:03 | Client calls Orders API with AT2 | RS introspects AT2, verifies scope/audience and order permissions |
| 09:10:00 | AT1 reaches `exp` | AT1 is not accepted past expiration per policy |

### 20.2. AS failure flow near expiration

| UTC Time | Event | Appropriate behavior |
|---|---|---|
| 09:09:00 | Client attempts refresh, AS returns 503 | Bounded backoff; do not delete RT by default |
| 09:09:20 | AT1 has 40s left | A safe GET can use AT1 if policy permits |
| 09:09:59 | AT1 has 1s left | For long/sensitive requests, wait for refresh instead of sending AT1 |
| 09:10:00 | AT1 expired | Stop using AT1 |
| 09:10:05 | AS still failing, no valid AT | Return temporarily unavailable/prompt re-login as appropriate; do not self-extend token |

### 20.3. Revoked flow

If the AS revokes the client's RT family at 09:08:00, token AT1 may **or may not** be invalidated immediately depending on grant/AT coupling policy. When the client requests AT2 with RT1, the AS must reject if RT1 is revoked. When the RS introspects AT1, results must also follow **token-state policy**, not merely `exp` time.

This scenario shows that **near-expiry scheduling**, **refresh grant validity**, and **RS authorization** are three separate layers.

## 21. Operational observability and alerting

A well-operated system should measure:

| Metric / event | Operational question |
|---|---|
| Remaining lifetime when client sends request | Is the client frequently sending ATs with only seconds left? |
| Proactive refresh success rate | Is the margin safe enough and is the AS stable? |
| Token endpoint latency p50/p95/p99 | How much latency must the margin cover? |
| Refresh attempts per session/grant | Is there a refresh storm or missing single-flight? |
| RT reuse/replay detected | Are there concurrent refresh races or stolen tokens? |
| `invalid_grant` and `invalid_client` | Policy errors or client configuration errors? |
| API 401s due to expired AT | Is the client refreshing too late or is API clock skew occurring? |
| API 403 insufficient_scope | Was the new token downscoped or wrong endpoint permission? |
| Introspection cache hit/miss and TTL distribution | Are caches outliving `exp` or delaying revocations? |
| Revocation-to-denial latency | How quickly do APIs block old tokens? |
| AS/RS/client server clock drift | Are clock errors causing wrong token acceptance/rejection? |
| AS 429/503/timeouts | Is refresh concurrency/rate worsening incidents? |

**Do not log raw access tokens, refresh tokens, DPoP proofs, client secrets, or `Authorization` headers.** To correlate events, use request IDs, protected session IDs, or token fingerprints/HMACs. Never attach sensitive values to metric labels.

### 21.1. Useful alerts

- Many `401 invalid_token` responses right after a successful refresh batch: check audience, AS consistency, exp, and RS clocks.
- RT reuse spikes after deploying parallel requests: check single-flight/rotation CAS.
- AS load spikes at round 10-minute marks: add jitter or adjust issuance patterns.
- RS positive caches still used near expiry: check TTL caps and clocks.
- Too many RTs expiring without a client recovery path: improve the re-authorization flow.

## 22. Soon-to-expire token testing matrix

Tests need **clock injection** and simulated AS/RS latency, rather than waiting in real time to test boundaries.

| Test case | Input / scenario | Expectation |
|---|---|---|
| AT has plenty of lifetime left | 300s remaining, 60s margin | No pointless refresh |
| AT right at threshold | Remaining = 60s | Triggers refresh per `<=` rule |
| AT unexpired yet below threshold | 40s remaining | Near-expiry; not treated as expired |
| AT expires at exact mark | `now == exp` | AT rejected per expiry |
| AT past expiry | `now > exp` | Refresh/request new token; RS rejects old AT |
| `expires_in` misread as milliseconds | `600` treated as 600ms | Test catches unit mismatch |
| Client/AS clock skew | Clock off within/outside threshold | Conservative margin and consistent skew policy |
| Browser tab suspended | Timer does not fire on time | Checks deadline when a new request starts |
| Client restart | In-memory deadline lost | Does not treat old AT as valid indefinitely |
| 20 concurrent requests | Same RT1 and near-expiry | Only one refresh in-process |
| Two concurrent BFF instances | Same RT1 session | Coordination/CAS avoids unintended replay |
| Successful RT rotation | AS returns AT2/RT2 | Consistent update; does not resend RT1 |
| RT refresh timeout after AS commit | Client did not receive RT2 | Recovery policy exists; does not blindly retry RT1 |
| AS `invalid_grant` | RT expired/revoked | Transitions to re-authorization flow |
| AS `503` before AT exp | AT1 still valid | Can use AT1 per policy; does not self-extend |
| AS `503` after AT exp | No valid AT left | Does not call API with expired AT |
| API 401 due to revoked | AT unexpired yet inactive | Does not retry refresh infinitely |
| API 403 insufficient scope | New AT active yet downscoped | Does not escalate permissions by retrying |
| Non-idempotent POST | Timeout/request outcome unknown | Does not blindly replay |
| Introspection `active:false` | AT still has seconds per `exp` | RS rejects |
| Introspection 200, active=true exp 1s left | High network delay | RS does not allow once past exp |
| Positive cache, 4s left to exp | 15s policy TTL | Cache max 4s or less |
| Expired cache and AS outage | No verification result | Fail closed, service error |
| Client disabled during refresh | AS denies new token | Does not bypass policy via retries |
| Jitter across 10,000 clients | ATs expiring at same mark | Refreshes distributed earlier than deadline |
| DPoP/mTLS-bound AT2 | Sender proof/cert must match new token | No downgrade to Bearer |
| Long-running stream/job | Expires mid-execution | Recheck behavior matches business contract |
| Multi-region AS/RS | Replication and skewed clocks | Policy consistency verified, SLO measured |

Integration tests should traverse **client/BFF → gateway → RS → AS/token store** and include failure injection at the token endpoint, introspection, caches, and multi-region nodes.

## 23. Common misconceptions

**"Soon-to-expire means the token is no longer valid."** False. Near-expiry is a separate scheduling threshold; the token may still be accepted by the RS up to `exp` unless invalidated for another reason.

**"OAuth 2.0 mandates refreshing 60 seconds early."** False. Margin is chosen by the client based on TTL, latency, clock skew, and risk policy.

**"`expires_in=600` means the token definitely lives 600 seconds from when the client receives the response."** Uncertain. When the AS computed TTL and network latency can leave the client with less remaining time; use a safety margin.

**"Opaque tokens contain `exp` inside for the client to read."** False. Metadata typically resides on the AS; the client relies on `expires_in` and trusted contracts.

**"If `active:true`, we can cache 15 seconds even with 1 second left until `exp`."** False. Positive TTL must never exceed the token's expiry timestamp.

**"Add 60 seconds of grace onto `exp` to avoid 401s."** Wrong unless an approved, security-assured time policy exists. Proactively refresh early instead of loosening RS enforcement.

**"A soon-to-expire refresh token can be handled by continuously refreshing access tokens."** Not automatically. RTs have their own lifetime/idle expiration; re-authorization may be required.

**"20 concurrent requests will safely refresh the RT because the AS knows how to handle it."** Do not assume so. With rotation, replay can revoke the RT family; client single-flight and AS atomicity are needed.

**"Retrying every POST after 401/timeout is safe."** False. Consider idempotency and whether the request was already processed.

**"An AS timeout means the access token was revoked."** False. It means fresh verification evidence is missing; it must not be turned into an authoritative `active:false`.

**"A newly issued token definitely has enough permissions for every API."** False. AT2 still has its own scope/audience/grant and sender constraints.

**"Disabling a client makes all old tokens inactive per standard OAuth."** Not automatically. Explicit AS token-state/revocation policy is needed.

**"A new `iat` means the user just re-authenticated."** False. AT2 may have been issued from a refresh token of an old login session; `auth_time`/fresh authentication is needed if business logic requires it.

## 24. Implementation checklist

1. **Define near-expiry thresholds** per client/request type, calibrated to p99 latency, clock skew, and lifetime.
2. **Use `expires_in` in proper second units**, keep conservative deadlines, and check before each important request.
3. **Never use timers as the sole source of truth**; handle sleep, backgrounding, restarts, and clock changes.
4. **Never extend `exp` on the Resource Server** just because the client has not refreshed in time.
5. **Use the right grant:** refresh token if present and valid; with Client Credentials, typically request a new AT using client authentication.
6. **Never widen scope/audience on refresh** beyond the grant and permitted resources.
7. **Implement single-flight** per session/grant, coordinating across instances if sharing an RT.
8. **Make refresh token rotation atomic**, store new AT/RT consistently, and establish replay detection/recovery policies.
9. **Bound jitter before the deadline** to avoid refresh storms without refreshing too early relative to lifetime.
10. **Classify API 401/403/503 and AS `invalid_grant`/`invalid_client`/429/5xx**; do not retry infinitely.
11. **Retry business requests only per idempotency policy**, especially POSTs/operations with side effects.
12. **RS verifies `active`, `aud`, `scope`, `exp`**, sender constraints, and specific data permissions.
13. **Positive introspection caches never exceed `exp`**, never extend on timeout, and bind to the right issuer/RS.
14. **Separate AT expiry from revocation/client disabled**; ensure current AS state verification.
15. **Design behavior for long requests/jobs**, defining recheck points and in-flight task handling.
16. **Protect ATs/RTs/credentials** in secrets managers, storage, gateways, logs, and tracing.
17. **Observe near-expiry traffic**, refresh latency, RT replay, expired 401s, cache hit/miss, and revocation latency.
18. **Test time boundaries and concurrent refreshes** across multiple processes/regions and after failovers.

## 25. Conclusion

A **soon-to-expire token** is a state defined by **a client's proactive threshold**, not a separate permission state standardized by OAuth 2.0. Clients can use `expires_in` with a safety margin to refresh **before** access tokens expire, while preventing refresh storms and properly handling refresh token rotation/single-flight, clock skew, timeouts, and idempotent retries.

With **opaque access tokens**, the Authorization Server remains the source managing expiration and state; the Resource Server needs introspection or an equivalent trusted mechanism to check **`active`, `exp`, audience, scope, sender constraints, and business permissions**. **Caches must never outlive token expiration**, and AS failures never turn old tokens valid indefinitely. Choosing proper refresh thresholds combined with state checks, revocation, and fail-closed behavior preserves smooth UX without extending permissions past granted time.

**Reference standards:** RFC 6749 (OAuth 2.0 Authorization Framework: `expires_in`, token response, and refresh grant), RFC 6750 (Bearer Token Usage, `invalid_token`/`insufficient_scope`), RFC 7009 (Token Revocation), **RFC 7662 (Token Introspection: `active`/`exp`)**, RFC 8705 (mTLS certificate-bound access tokens), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice on refresh token rotation/sender constraints), RFC 9110 (HTTP Semantics, idempotent methods).
