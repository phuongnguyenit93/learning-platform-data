# Proactive Renewal Before Expiration

## Learning Objectives

After the **"Proactive Renewal Before Expiration"** lesson in the **Expiration** chapter, you can:

- Explain **proactive token renewal** and clearly distinguish **requesting a new access token** from modifying the lifetime of an already-issued token.
- Use `expires_in`, `exp`, token receipt time, clock skew, network latency, and **safety margin** to decide when a token needs renewal.
- Choose the right mechanism to request a new token: **refresh token grant** when permitted by the Authorization Server (AS), **client credentials grant** for appropriate workloads, or a new **authorization flow** when re-authorization is required.
- Design a token manager on the Client/BFF/backend: caching by issuer/resource/scope, **single-flight**, multi-instance coordination, preventing request bursts, and avoiding reusing rotated refresh tokens.
- Understand why **refresh token rotation**, token revocation, scope/audience changes, and `invalid_grant` errors can cause renewal to fail.
- Classify **401 invalid_token** and **403 insufficient_scope** errors at the Resource Server (RS) and token-issuance or introspection errors at the AS, enabling safe retry/backoff handling.
- Analyze the impact of **opaque tokens + RFC 7662 introspection**, cache TTL, revocation requirements, and AS outages on the renewal strategy.
- Write tests for near-expiration, clock skew, concurrent requests, browser tabs, crashes after rotation, network outages, and revoked tokens.

## 1. What is "proactive renewal before expiration"?

In OAuth 2.0, a **Client** is issued an **access token** by the **Authorization Server (AS)** to call a **Resource Server (RS)**. Access tokens typically have a finite lifetime, e.g., 10 minutes.

**Proactive renewal before expiration** is a strategy where the Client **proactively requests a new access token before the currently held token expires**, rather than waiting for an API request to fail and recovering afterward.

System example:

- **Client:** `shopping-web`.
- **AS:** `auth.example.test`.
- **RS:** `orders-api`.
- **Token type:** opaque Bearer access token.
- **Scope:** `orders:read`.
- **Audience:** `orders-api`.
- **Access token lifetime:** 600 seconds.

If the AS issues the token at 10:00:00 and it expires at 10:10:00, the Client can proactively request a new token starting at **10:08:30**, with a 90-second buffer. If successful, new requests can use the new token without waiting for the old token to expire.

**Important:** Renewal generally **does not modify the `exp` of the old token**. The AS issues **a new token** with its own identifier, issuance time, and lifetime. The old token may remain valid until it expires or is revoked by the AS, depending on policy.

### 1.1. Why not wait until the final second?

Suppose the Client prepares to send a request at 10:09:59, while the token expires at 10:10:00. Even if the token is unexpired on the Client, the request can still fail due to:

1. **Network latency:** the request arrives at the RS past expiration.
2. **Clock skew:** Client and AS/RS are not fully synchronized.
3. **Processing time:** the RS verifies the token after the deadline has passed.
4. **Retries or queues:** the request sits waiting before actually being sent.
5. **Slow AS:** renewing the token can require multiple network and storage round-trips.
6. **Introspection cache:** the RS has its own verification policy and can block the token once `exp` arrives, even if the Client still holds the old token.

Proactively renewing before expiration reduces avoidable failures and helps the Client tolerate a slow AS, though **it does not guarantee a token can always be renewed**.

### 1.2. Is proactive renewal mandatory in OAuth?

**No.** It is a **client-side operational strategy**, not a requirement forcing every Client to renew a fixed number of seconds early.

OAuth 2.0 defines token issuance mechanisms, refresh tokens, and expiration data. **When to proactively renew**, safety margin thresholds, caching, and fallbacks are system decisions based on risk, latency, and AS capacity.

## 2. Five time concepts you must distinguish

| Concept | Information | Who provides / uses it? | Common mistake |
|---|---|---|---|
| **`expires_in`** | Number of seconds the access token lives per token response. | AS returns at token endpoint; Client uses for scheduling. | Confusing it with an absolute timestamp. |
| **`exp`** | Unix timestamp in seconds indicating when the token expires. | May appear in introspection responses; RS/AS use during verification. | Confusing it with remaining seconds. |
| **`iat`** | Timestamp when the token was issued. | Optional metadata in introspection; can be used for audit/policy. | Treating `iat` as the time a Client may start introspecting. |
| **`nbf`** | Earliest time the token is allowed to be used. | AS/RS use per policy when present. | Assuming issuing a token always means it is immediately usable in all cases. |
| **Refresh-token lifetime** | Time/events during which a refresh token may still be used. | AS decides via grant, policy, rotation, and session state. | Assuming refresh tokens live forever or match access token lifetime. |

Illustrative token response example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_example_old_access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rt_example_rotating_secret"
}
~~~

The values above **are placeholder strings**. In reality, both access tokens and refresh tokens are sensitive credentials requiring protection.

**`expires_in=600`** means a lifetime expressed as **600 seconds**, not Unix timestamp `600`. If received at 10:00:00 in this example without significant delay, the expected expiration is around 10:10:00.

### 2.1. RS does not necessarily trust the Client's clock

With opaque tokens, the RS can introspect per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893492000,
  "exp": 1893492600
}
~~~

**`exp` and `iat`** are Unix timestamps in seconds in the introspection context. The AS may return `active:false` because the token has expired or been revoked. The RS must verify status and its own constraints; **the Client's renewal schedule does not replace checks at the RS**.

Neither `exp` nor `expires_in` guarantees the token will remain active until its expected expiration: the AS can revoke the token early, permissions can be removed, or the RS can reject due to wrong audience/scope.

### 2.2. Do not confuse access token lifetime with login session

An access token newly issued at 10:08 does not prove the user logged back in at 10:08. The AS can issue tokens via a **refresh token** without requiring user re-authentication.

If an API requires recent authentication, an appropriate **`auth_time` / step-up** mechanism is needed rather than inferring it solely from the new access token's `iat`.

## 3. Three common ways to obtain a new access token

### 3.1. Refresh token grant

A Client issued a **refresh token** by the AS can send the refresh token to the token endpoint to request a new access token per [RFC 6749, section 6](https://www.rfc-editor.org/rfc/rfc6749#section-6).

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credential-neu-can>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=rt_example_old
~~~

This is an example for a **confidential client** with an appropriate authentication method. For a **public client**, the AS may permit a token endpoint flow without a client secret, while enforcing refresh token protections suitable for the client type and security policy. Never ship a Client secret into an SPA/mobile app.

A response might be:

~~~json
{
  "access_token": "opq_example_new_access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "rt_example_new_rotated_secret"
}
~~~

The AS may return a **new refresh token** when rotating; some systems also omit a new refresh token on a refresh if the design does not rotate on that request. **The Client must follow the AS contract**, never assuming every refresh returns a refresh token identically.

**A new access token does not automatically revoke the old access token.** Both tokens may coexist briefly; the AS determines status and revocation mechanics.

### 3.2. Client credentials grant

A backend worker acting under the Client's own authority can request a new access token via **client credentials** whenever needed, instead of using a refresh token.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <backend-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Fapi.example.test%2Finventory
~~~

`resource` is a parameter per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707) when supported by the AS. In RFC 6749, refresh tokens **should generally not be issued** for the client credentials grant; the Client can authenticate to request a new access token under this grant.

**Do not apply client credentials directly to an SPA by embedding a shared secret in JavaScript.** A public client cannot protect long-lived secrets like a backend can.

### 3.3. A new authorization flow when re-authorization is needed

If the refresh token is **expired, revoked, flagged for reuse, or the grant/session is no longer valid**, the Client may need to restart an appropriate authorization flow, such as **Authorization Code + PKCE** for user-facing apps.

Not every failed refresh request should immediately trigger a new login. Distinguish:

- Temporary AS or network errors;
- Refresh token genuinely no longer accepted by the AS;
- Misconfigured client credentials/settings;
- Additional consent or re-authentication required;
- Target scope/resource no longer granted.

**A refresh token cannot escalate scope, change the subject, or bypass AS policy.**

## 4. Proactive renewal sequence from Client to Resource Server

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Token Manager
    participant AS as Authorization Server
    participant RS as Resource Server (orders-api)

    C->>AS: Xin token bằng grant đã được phép
    AS-->>C: Access Token A + expires_in=600 + refresh token nếu có
    C->>C: Lưu token bảo vệ, lập lịch làm mới trước hạn
    C->>RS: GET /orders/123 với Token A
    RS->>AS: Token introspection
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS-->>C: 200 nếu quyền dữ liệu đạt

    Note over C: Tới mốc renewAt trước khi token A hết hạn
    C->>AS: refresh_token grant hoặc grant phù hợp
    AS->>AS: Xác thực Client/grant, kiểm tra trạng thái và quyền
    AS-->>C: Access Token B mới, expiry mới, refresh token mới nếu rotate
    C->>C: Lưu an toàn bundle token mới
    C->>RS: Request tiếp theo với Token B
    RS->>AS: Introspection Token B
    AS-->>RS: active=true, metadata Token B
    RS-->>C: Kết quả theo policy

    Note over C,AS: Token A không tự được kéo dài thời gian sống
~~~

**Where the boundary lies:** the Client decides **when to request a new token**, but **only the AS decides whether to issue one**. The RS decides whether a request may access a resource based on current token verification and its own policies.

### 4.1. What changes after renewal?

Requesting a new token can produce:

| Property | Old token | New token | Note |
|---|---|---|---|
| Bearer token value | A | B | Never reuse A as B. |
| `iat` | A's issue time | B's issue time | Usually different, as they are two tokens. |
| `exp` | A's expiry | B's expiry | New expiry per AS; do not arbitrarily add onto old expiry. |
| Scope | `orders:read` | Same or narrower | AS may adjust granted permissions per policy. |
| Audience | `orders-api` | Must be issued for right resource | Never change audience from Client side. |
| Status of A | Active or revoked/expired | Not inferred from B | Old token may stay valid until expiry. |
| Refresh token | RT1 | RT2 if rotated | Must be updated atomically per rotation cycle. |

Each access token has an **independent lifecycle** per AS. If the AS only allows one active token per grant/session, token A may be invalidated when B is issued; that is a **specific AS policy**, not an OAuth default rule.

## 5. Computing the proactive renewal timestamp

A simple formula:

~~~text
expectedExpiry = tokenReceivedAt + expires_in
renewAt        = expectedExpiry - safetyMargin
~~~

However, in a distributed system, `tokenReceivedAt` and clocks have error margins. Choose a **conservative expiration estimate** and include a safety margin covering network, clock skew, and processing time.

### 5.1. Use a monotonic clock when possible

If the Client relies solely on `Date.now()` for short durations, user or NTP clock adjustments can skew the renewal schedule.

For tokens managed **within a running process**, a **monotonic clock** can measure elapsed time:

~~~text
t0 = monotonicNow()  // ngay trước token request
sendTokenRequest()
receiveTokenResponse(expires_in=600)
conservativeExpiry = t0 + 600 seconds
renewAt = conservativeExpiry - 90 seconds
~~~

Using `t0` before the request is a **conservative** choice: it implicitly subtracts network round-trip time instead of adding full `expires_in` from receipt time. If the response arrives so late that the token is already close to expiry under this measurement, the Client should request a new one or decline using the old token.

**Monotonic timestamps should not be persisted across process restarts.** After a restart, re-establish deadlines from trusted absolute time data or fetch a new token per policy. Never compare monotonic times from two different processes.

### 5.2. How to choose the safety margin?

A configuration model could be:

~~~text
safetyMarginSeconds = max(
    fixedMinimumMargin,
    estimatedTokenRequestLatencyBudget
      + estimatedClockSkewBudget
      + requestTransitAndQueueBudget
)

renewAt = conservativeExpiry - safetyMarginSeconds
~~~

Illustrative configuration example:

| Parameter | Example value | Meaning |
|---|---:|---|
| Access token lifetime | 600 seconds | 10 minutes. |
| Minimum margin | 60 seconds | Renew at least 1 minute before expiry. |
| Token endpoint latency budget | 15 seconds | Includes tail latency/bounded retries. |
| Clock skew budget | 10 seconds | Potential clock offset. |
| API transit/queue budget | 5 seconds | Delay before RS checks the token. |
| Chosen safety margin | 90 seconds | More conservative than the 30-second budget sum. |
| Renew at | ~510 seconds after conservative issue baseline | Roughly 10:08:30 if issued at 10:00. |

**No RFC requires every Client to renew 60 or 90 seconds early.** A token living only 30 seconds cannot use a fixed 90-second margin; policy must scale with lifetime, Client type, and real latency.

### 5.3. Safety margin may need to be capped by lifetime

If a token lives 60 seconds, a 90-second margin schedules `renewAt` before issuance itself. How to handle it:

~~~text
effectiveMargin = min(
    configuredSafetyMargin,
    maxAllowedMarginFraction * tokenLifetime
)

renewAt = expiry - effectiveMargin
~~~

For example, with `maxAllowedMarginFraction=0.2`, a 60-second token has at most a 12-second margin. However, if infrastructure **truly needs 20 seconds** to renew, a 60-second token lifetime may not fit service requirements. Do not shrink margins just to "make the formula valid" while ignoring risk; adjust the design/lifetime or enforce stricter request policies.

### 5.4. Jitter to avoid simultaneous refreshes

If one million Clients all receive 10-minute tokens and renew at minute 9, the AS can suffer a load spike. Choose **random yet bounded jitter** to spread timestamps:

~~~text
baseRenewAt = expiry - safetyMargin
jitter      = randomUniform(0, maxEarlyJitter)
renewAt     = baseRenewAt - jitter
~~~

Jitter here renews **earlier**, never pushing the timestamp close to or past expiration. Randomness for jitter does not need to make tokens unpredictable; **token generation must still use a CSPRNG**.

Bound jitter so Clients do not renew almost immediately after issuance and cause token request loops.

## 6. Never use a single timer as a security gate

Even when scheduling `renewAt`, the Client still needs to **check expiration right before using a token**. Browsers can sleep, devices can suspend, backends restart, timers get delayed, or requests get queued.

A two-layer strategy:

1. **Background/idle renewal:** when `renewAt` arrives, proactively renew if usage demand remains.
2. **On-demand guard:** before calling an API, check whether the token has sufficient remaining time per policy; if not, use a coordinated refresh or return an appropriate error.

Never assume "the timer hasn't fired yet" means the token is still safe. Expired access tokens must stop being sent by the Client and be rejected by the RS if presented.

### 6.1. Do not keep refreshing continuously when the app is unused

Indefinite timer-driven renewal can:

- Add unnecessary AS and network load;
- Keep sessions alive longer than intended;
- Increase issued access/refresh tokens and audit volume;
- Make revoking user permissions harder to manage if Clients fight to maintain sessions against policy.

Consider **refresh on demand** or background renewal only while the app is active, the session is valid, and the Client is genuinely about to need the API. The AS retains the right to enforce absolute lifetimes, inactivity timeouts, and re-authentication requirements.

## 7. Single-flight: preventing multiple requests from renewing together

A common bug when a token is near expiry:

~~~text
10:08:30: Request A thấy token gần hết hạn -> refresh.
10:08:30: Request B thấy token gần hết hạn -> refresh.
10:08:30: Request C thấy token gần hết hạn -> refresh.
~~~

If the Client uses **refresh token rotation**, sending **the same refresh token multiple times** may be seen by the AS as replay/reuse. Consequences can include revoking the entire token family per policy, or requests failing with `invalid_grant`.

### 7.1. Single-flight per token context

The solution is sharing **one in-flight refresh promise/transaction** for all requests in the same token context:

~~~text
getValidAccessToken(context):
    token = cache[context]
    if token is usable past requiredSafetyWindow:
        return token.value

    if refreshInFlight[context] exists:
        return await refreshInFlight[context]

    refreshInFlight[context] = refreshTokenOnce(context)
    try:
        return await refreshInFlight[context]
    finally:
        delete refreshInFlight[context]
~~~

**Context** may include issuer, Client ID, subject or tenant, resource/audience, approved scopes, and grant/session. **Never share tokens with mismatched audience/scope** simply because they come from the same AS.

### 7.2. TypeScript code for an in-process token cache

Design example with monotonic `performance.now()` and single-flight. `fetchNewBundle` is a **separately implemented dependency** performing a valid grant and storing refresh tokens securely; this snippet does not handle HTTP itself.

~~~typescript
type TokenBundle = {
  accessToken: string;
  expiresInSeconds: number;
  // Không đặt refresh token ở nơi có thể ghi log.
};

type CachedToken = {
  token: string;
  safeExpiryMonoMs: number;
};

class ProactiveTokenManager {
  private current?: CachedToken;
  private refreshInFlight?: Promise<string>;
  private readonly marginMs = 90_000;

  constructor(
    private readonly fetchNewBundle: () => Promise<TokenBundle>
  ) {}

  async getToken(): Promise<string> {
    const now = performance.now();

    if (this.current &&
        now + this.marginMs < this.current.safeExpiryMonoMs) {
      return this.current.token;
    }

    if (!this.refreshInFlight) {
      this.refreshInFlight = this.renewOnce();
    }
    return this.refreshInFlight;
  }

  private async renewOnce(): Promise<string> {
    // Lấy mốc trước network request để ước lượng expiry bảo thủ.
    const requestStartMonoMs = performance.now();
    try {
      const bundle = await this.fetchNewBundle();
      if (!Number.isFinite(bundle.expiresInSeconds) ||
          bundle.expiresInSeconds <= 0) {
        throw new Error("invalid_expires_in");
      }

      const safeExpiryMonoMs =
        requestStartMonoMs + bundle.expiresInSeconds * 1000;

      // Không nhận token quá gần hạn sau request chậm.
      if (performance.now() + this.marginMs >= safeExpiryMonoMs) {
        throw new Error("new_token_too_close_to_expiry");
      }

      this.current = {
        token: bundle.accessToken,
        safeExpiryMonoMs
      };
      return this.current.token;
    } finally {
      this.refreshInFlight = undefined;
    }
  }
}
~~~

**Limitations of the example:**

- Manages **a single process and a single token context**; production needs caches partitioned by issuer/audience/scope/subject and a failure policy when refresh fails.
- `performance.now()` cannot persist expiration across reloads/restarts; tokens may need to be re-requested.
- The snippet does not store/rotate refresh tokens. `fetchNewBundle` must comply with the AS's **token endpoint, credentials, and rotation**.
- For very short-lived tokens, the 90-second margin must be replaced by appropriate config.
- Never log raw access tokens or refresh tokens.
- Output here only supplies credentials to the Client; **the RS still verifies tokens and API permissions itself**.

### 7.3. Multiple instances or tabs need different coordination

In-memory single-flight only solves a single process. When a BFF has 10 instances, mobile runs multiple workers, or an SPA opens multiple tabs sharing a refresh token, duplicate refresh risk remains.

Strategies:

- **One backend/BFF is the sole holder and rotator of refresh tokens** for a session.
- Use **distributed locks or compare-and-swap (CAS)** per token family/session with generation/version.
- When instance A rotates, instance B must read the new bundle **before using the old refresh token**.
- Handle crashes between **AS issuing RT2** and **Client persisting RT2**: do not assume RT1 is still reusable; recover per AS contract or require re-authorization when unrecoverable.
- For multi-tab browsers, use appropriate tab coordination without treating tab messaging as a security boundary; still protect tokens against XSS and consider BFF.

**Do not add a distributed lock while ignoring state synchronization.** Expired locks, server disconnects, retried requests, or failed RT2 save transactions can still cause reuse.

## 8. Refresh token rotation: not just swapping access tokens

**Refresh token rotation** is a mechanism where the Authorization Server issues a new refresh token when a Client uses an old one, while invalidating the previous refresh token per policy. This mitigates replay risk and is especially important for public clients.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hoặc BFF
    participant AS as Authorization Server
    C->>AS: refresh_token=RT1
    AS->>AS: Kiểm tra RT1 và trạng thái grant
    AS-->>C: Access Token B + Refresh Token RT2
    C->>C: Lưu bundle mới, ngừng dùng RT1
    C->>AS: refresh_token=RT2 ở lần kế tiếp
    AS-->>C: Access Token C + Refresh Token RT3
~~~

If RT1 has been consumed yet reappears in another request, the AS **may** treat this as reuse and revoke the entire token family/grant depending on config. Not all ASs implement identical rotation/reuse detection algorithms.

### 8.1. Synchronizing the access token and refresh token bundle

A BFF storing sessions in a database must update the **bundle consistently**, never keeping a new access token paired with an invalidated refresh token.

~~~text
Session hiện tại:
    generation = 17
    accessToken = AT1
    refreshToken = RT1

AS chấp nhận RT1 và trả AT2 + RT2

BFF cập nhật atomically với điều kiện generation vẫn là 17:
    accessToken = AT2
    refreshToken = RT2
    generation = 18

Khi cập nhật thành công:
    - Mọi request mới đọc bundle generation 18.
    - Không dùng RT1 lần nữa.
~~~

One option is **compare-and-swap (CAS)** by session/version. If CAS fails, re-read the session and see who changed state. **Never blindly retry RT1**, because the AS may already have consumed it.

### 8.2. Crash or timeout after the AS has rotated

A difficult case:

~~~text
T1: Client/BFF gửi RT1.
T2: AS xác minh RT1, cấp RT2 và vô hiệu RT1.
T3: Response bị mất hoặc process Client crash.
T4: Client chỉ còn RT1, chưa lưu RT2.
~~~

**Do not assume resending RT1 is safe.** If the AS enforces reuse detection, the second request can cause the grant to be revoked. A recovery mechanism per AS contract, idempotency if supported by the AS, or requiring re-authorization when safety cannot be ensured is needed.

### 8.3. A refresh token may expire before the Client wants to renew

Common reasons:

- **Absolute lifetime** or inactivity timeout of the refresh token/grant.
- User logged out, session invalidated, or password changed per policy.
- Refresh token revoked or detected as reused.
- Client authentication failed; sender-constrained token lacked proof.
- Scope/consent or resource no longer allowed.
- System limits refresh count or frequency.

Thus, "proactive renewal before expiration" **is not a right to renew forever**. For public clients, refresh tokens must be protected per [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), such as rotation or sender-constraining when supported and fitting the model.

## 9. Token endpoint errors vs. Resource Server errors

### 9.1. Errors when the Client requests a new token

| Result from AS/token endpoint | Common meaning | Appropriate action |
|---|---|---|
| HTTP 200, valid access token | AS issued a new token per grant. | Store protected bundle; swap token for new requests. |
| `invalid_grant` | Refresh token/grant expired, revoked, reused, or wrong context. | Do not loop infinitely with same RT; consider requiring new authorization. |
| `invalid_client` | Confidential client auth failed; credentials invalid. | Fix server-side configuration/credentials. |
| `invalid_scope` | Requested scope not accepted. | Do not self-escalate; adjust request or obtain valid grant. |
| `invalid_target` | Invalid/disallowed resource indicator per RFC 8707. | Request token for an approved resource. |
| HTTP 429, 5xx | AS overloaded or transient failure. | Backoff/jitter; bound retries by deadline. |
| Timeout after sending refresh token | Unclear whether AS consumed RT. | Do not blindly retry old RT under rotation. |
| TLS/DNS/certificate error | Cannot establish trusted connection. | Never disable TLS verification or send credentials to another host. |
| JSON missing required fields | Response violates contract. | Do not use untrusted token bundles. |

**Separate Client configuration errors from token lifetime errors.** Changing local clocks or resending refresh tokens repeatedly will not fix `invalid_client`, `invalid_scope`, or `invalid_grant`.

### 9.2. API errors from the Resource Server

| RS response | Meaning | Does renewal automatically fix it? |
|---|---|---|
| **401 `invalid_token`** | RS rejected token due to inactive, expired, wrong audience, or other valid reason. | May request a new right-context token **once** per policy; success not guaranteed. |
| **403 `insufficient_scope`** | Token may be active yet lacks endpoint scope. | **No.** Refreshing the same grant will not create extra scopes. |
| **403/404 business error** | Subject lacks permissions on specific data. | **No.** A new token will not expand object permissions. |
| **503 from introspection failure** | RS unable to verify due to AS/network/dependency outage. | Do not conclude token is bad; avoid refresh storms. |

Example RS token rejection:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

A dangerous anti-pattern:

~~~text
API trả 401 -> refresh -> gọi lại -> 401 -> refresh -> ...
~~~

**Bound the loop:** handle 401 with a new token at most once per request when policy allows, then stop and report a meaningful error. For requests with side effects, **never auto-replay** without an idempotency key or duplicate-prevention strategy and known operation state.

An HTTP 401 from the **introspection endpoint** due to bad RS credentials also **does not prove the Client's access token was revoked**. Classify and handle dependency errors separately, optionally returning 503 from the RS.

## 10. Scope, audience, and subject must stay right after renewal

A new token can be unexpired yet **not match its intended destination**. Example:

~~~text
API request:      GET /orders/123
RequiredAudience: orders-api
RequiredScope:    orders:read

New token:
  aud   = payments-api
  scope = payments:read
  active = true

=> orders-api phải từ chối, dù token vừa cấp.
~~~

### 10.1. Do not escalate permissions via refresh

RFC 6749 requires that scopes of an access token issued via refresh do not exceed scopes originally granted. The AS may **narrow permissions** when users, Clients, or policies change.

If a Client needs `orders:cancel` but was only granted `orders:read`, it must request permissions through a valid AS flow; never simply pass `scope=orders:cancel` expecting elevated privileges.

### 10.2. Cache tokens by exact context

| Context | Audience | Scope | Usage |
|---|---|---|---|
| Token O | `orders-api` | `orders:read` | Call orders-api. |
| Token P | `payments-api` | `payments:read` | Call payments-api. |

A practical cache key may need **issuer/AS, Client ID, subject or tenant, session/grant, resource/audience, scope**. Never use user A's token for user B or an orders-api token on payments-api.

In multi-service systems, consider requesting separate tokens, `resource` per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), or token exchange per [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) when switching authorization context; each mechanism must go through the AS/policy.

### 10.3. User-delegated tokens vs. workload tokens

- **User-delegated tokens:** depend on user session, consent, grant, scope, and may require reauthentication.
- **Client credentials tokens:** backend authenticates with workload authority, typically requesting new tokens via client credentials.
- **BFF:** browser may hold only a session cookie, while BFF holds access/refresh tokens server-side and renews internally.

Clients must choose the grant and credential storage matching their type; **never embed shared client secrets in an SPA** to use client credentials.

## 11. Proactive renewal does not replace token validation

Once the Client has a new Access Token B, the Resource Server **must still introspect B or verify it via a trusted mechanism**. Token A's `active:true` result cannot automatically carry over to B.

| Layer | Data | Responsibility |
|---|---|---|
| **Client token cache** | Access token, expires_in/deadline, refresh token if present. | Proactively request new tokens and protect credentials. |
| **AS token store** | Issuance/expiration timestamps, revocation, grant, scope, audience. | Source of token state in opaque architectures. |
| **RS introspection cache** | Verified `active`, `exp`, scope, audience metadata. | Used only within permitted TTL and context. |

### 11.1. RS must bound cache by expiration

~~~text
remainingLifetime = max(0, exp - currentTimeSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

If the AS does not return `exp`, the RS must have a finite TTL per contract. Do not let Token A's cache live past Token A's lifetime just because the Client received Token B.

### 11.2. Early revocation still applies

The AS may revoke Token A at 10:04 even though the Client planned to refresh at 10:08. When the RS queries the AS freshly, it may receive:

~~~json
{"active": false}
~~~

**The Client must not keep using Token A just because `expires_in` from issuance still has time left.** If the RS caches old active state, revocation detection can lag up to TTL; test and guard per SLO.

If the AS revoked the grant/refresh token too, the Client has no authority to mint Token B to bypass revocation. Renewal is an AS-evaluated request, not a local lifetime extension.

### 11.3. Cache and AS outages

If the AS or token store fails, the RS **must not assume tokens are active**. With a trusted introspection cache still within TTL, the RS may use it per policy. Otherwise, the RS must **fail closed**, usually returning a dependency error like 503. A Client refreshing a token does not solve all verification failures at the RS.

## 12. Protecting the token manager and credentials

**Proactive renewal does not lower token protection requirements.** On the contrary, the Client typically holds a sensitive refresh token and automated logic hitting the token endpoint; mistakes here can let attackers continuously mint access tokens.

| Environment | Approach | What needs protection |
|---|---|---|
| **Browser SPA** | Public client, Authorization Code + PKCE; consider BFF. | XSS, token exposure, refresh rotation, no embedded client secrets. |
| **Backend/BFF** | Keep access/refresh tokens server-side, confidential client when credentials can be protected. | Encryption, session read/write permissions, refresh CAS, cookies/CSRF. |
| **Native mobile** | Public client, PKCE, OS secure storage where appropriate. | Deep links, malware/root, logs/debug, refresh token leakage. |
| **Backend worker** | Client credentials with secrets protected in KMS/secrets manager. | Secret rotation, least-privilege scope/audience, no Authorization logging. |

Values that **must never be logged clearly in logs/traces/analytics** include: access tokens, refresh tokens, Authorization headers, Client secrets, PKCE verifiers, authorization codes, and token endpoint request bodies containing refresh tokens.

Log **request ID, Client ID if allowed, logical issuer, resource, grant type, token age bucket, refresh outcome, retry count, latency, and generation**. Never turn raw tokens into metric labels or cache keys exposed in logs.

### 12.1. Sender-constrained tokens

A leaked Bearer token can be replayed while still valid. When threat models require stronger guarantees, consider:

- **mTLS certificate-bound access tokens** per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).
- **DPoP** per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), when AS/Client/RS support token binding and compliant proofs.
- Short-lived access tokens, narrow scope/audience, client-side protection, and revocation.

**PKCE does not by itself bind access tokens to the sender after issuance.** Sender constraints reduce replayability when attackers lack the key, though they do not eliminate Client/device compromise.

### 12.2. BFF is not immune to browser risks

In a BFF, the browser can use session cookies instead of directly holding access tokens. The BFF renews tokens per grant and stores refresh tokens server-side. Yet it still needs:

- Appropriate `Secure`, `HttpOnly`, `SameSite` cookies;
- CSRF protection and session fixation/hijacking defenses;
- XSS controls, because malicious scripts can drive actions through the session;
- User/tenant/session isolation in the token cache;
- Session/token revocation when takeover is detected.

**Moving tokens out of the browser reduces credential exposure surface**, not proof that every request reaching the BFF is legitimate.

## 13. Resilience when AS is slow or disconnected

Proactive renewal usually starts while the old access token **is still unexpired**, creating a buffer to handle transient failures. However, Clients must never increase `exp` or ignore revocation to preserve uptime.

### 13.1. What to do when refresh temporarily fails while old AT is unexpired?

Suppose:

~~~text
10:08:30 Client bắt đầu xin token mới.
10:08:35 AS trả lỗi tạm thời.
10:10:00 Token cũ hết hạn.
~~~

If the old token is not known to be revoked and **still has sufficient safe remaining time**, the Client **may continue using the old token per policy** while retrying refresh. However:

- Never send the token past its estimated expiration or once `invalid_token` is known.
- Never use a token with only seconds left for a request requiring a longer minimum lifetime.
- Never assume the token is active solely from the Client's `expires_in` math; the RS still verifies it.
- Never extend the token by altering `expires_in` in local cache.
- Never assume old permissions/scopes remain intact if the AS just revoked the grant.

### 13.2. Budgeted retries and backoff

An illustrative retry policy:

~~~text
onRefreshFailure(error):
    classify(error)

    if error is permanent (invalid_grant, invalid_client, invalid_scope):
        stopAndHandleAuthorizationOrConfig()

    if transactionOutcomeUnknownAfterSendingRotatingRT:
        enterASDefinedRecoveryPath()
        doNotBlindlyReuseRT()

    if error may be temporary:
        if requestDeadlineReached or retryBudgetExhausted:
            stop
        else:
            delay = boundedExponentialBackoffWithJitter()
            retryWhenSafe()
~~~

Retries need **deadlines, attempt caps, and jitter**, and must distinguish timeouts **before** the AS received the request from timeouts **after** the AS may have rotated the refresh token.

**Never switch to an untrusted/unconfigured token endpoint** to "retry," as doing so can leak refresh tokens or Client credentials.

### 13.3. Circuit breakers cannot mint tokens

Circuit breakers reduce request storms when the AS is overloaded. When the breaker opens:

- Clients may use **unexpired, eligible** access tokens per policy, if not already rejected.
- Requests needing a new token that cannot obtain one must fail cleanly.
- Clients must never extend old lifetimes.
- Attempt recovery only in a bounded way; never let thousands of Clients retry in lockstep.

### 13.4. Background refresh is not always needed

A nightly batch job can **request a new access token when the job starts** instead of keeping a refresh token year-round. An SPA idle for a long time can stop background refreshing and require re-authorization when the user returns, depending on policy.

The goal is reducing **AS load, token storage complexity, and unnecessary session persistence risk**, rather than refreshing forever.

### 13.5. Decision flowchart before every API request

~~~mermaid
flowchart TD
    A["Client chuẩn bị gọi API"] --> B{"Có token đúng issuer, audience, scope và session?"}
    B -->|"Không"| C["Xin token mới bằng grant được phép"]
    B -->|"Có"| D{"Token còn đủ thời gian an toàn?"}
    D -->|"Có"| G["Gửi token đến Resource Server"]
    D -->|"Không"| C
    C --> E["Single-flight hoặc phối hợp refresh token rotation"]
    E --> F{"AS cấp token mới thành công?"}
    F -->|"Có"| H["Lưu bundle mới nhất quán"]
    H --> G
    F -->|"Không"| I{"Token cũ vẫn còn hạn và đáp ứng policy?"}
    I -->|"Có"| G
    I -->|"Không"| J["Không gửi token hết hạn, trả lỗi hoặc yêu cầu ủy quyền lại"]
    G --> K["RS tự xác minh active, audience, scope và quyền dữ liệu"]
~~~

The flowchart only depicts **Client-side choices** and the RS's separate verification step. The branch using the old token is only valid when that token is not known to be `invalid_token`, does not exceed expiration, matches context, and has enough lifetime for the request; when revocation is suspected or state cannot be verified, never self-authorize API access.

## 14. Case study: BFF proactively renewing an order-reading token

### Context

- **AS:** `auth.example.test`.
- **Client:** `shopping-web` via BFF.
- **RS:** `orders-api`.
- **Audience:** `orders-api`.
- **Scope:** `orders:read`.
- **Access token lifetime:** 600 seconds.
- **Proactive margin:** 90 seconds; early renewal jitter 0–20 seconds.
- **Refresh token:** rotated on every refresh per this example's AS policy.
- **RS introspection cache:** max TTL 10 seconds, never past `exp`.

All numbers above are **hypothetical data for learning**, not standard OAuth rules.

### Success timeline

| Timestamp | Activity | Outcome |
|---|---|---|
| 10:00:00 | AS issues AT1 + RT1, AT1 expires 10:10:00. | BFF stores bundle confidentially. |
| 10:08:10–10:08:30 | Reaches jittered renewAt. | BFF single-flight triggers only one refresh. |
| 10:08:20 | AS verifies RT1, issues AT2 + RT2. | RT1 is consumed per rotation. |
| 10:08:21 | BFF persists AT2/RT2 with new generation. | RT1 is no longer used. |
| 10:08:22 | BFF uses AT2 to call orders-api. | RS introspects AT2, checks scope/audience. |
| 10:10:00 | AT1 expires naturally if not revoked early. | BFF is already using AT2 for new requests. |

### When two instances race for RT1

If BFF-A and BFF-B read RT1 simultaneously and both send refresh, the AS may treat the second use as reuse. Distributed locks/CAS must coordinate by **session/token family**, with recovery for lock timeouts, CAS conflicts, and lost AS responses.

**Per-instance local locks alone are insufficient** if the token store is shared across instances.

### When the AS removes a scope

AT1 had `orders:read orders:cancel`, but `orders:cancel` was just removed. When the AS issues AT2, it may grant only `orders:read`.

The BFF must not copy AT1's scope list onto AT2. The RS must introspect AT2 and reject the cancel endpoint if that scope is no longer present.

### When AT1 has already been revoked

If the AS revokes AT1 at 10:04, AT1 can be rejected by the RS even though the Client thinks the token lives until 10:10. The BFF must not wait until `renewAt` and keep sending AT1; it must handle `invalid_token` per policy.

If the AS also revoked RT1/grant, proactive renewal cannot bypass the revoked state. **Requesting a new token is an AS authorization check**, not a way to self-resurrect tokens.

## 15. Proactive renewal test matrix

| Scenario | Expected result |
|---|---|
| AT far from expiry | Uses current right-context AT without unnecessary token endpoint calls. |
| AT reaches renewAt, RT valid | AS issues new AT per grant, Client updates bundle safely. |
| `expires_in` shorter than configured margin | Adjusts policy or rejects too-close tokens, no refresh loop. |
| Very slow token endpoint response | Checks safe-expiry from conservative timestamp, avoids nearly expired new AT. |
| Client wall-clock changes or NTP steps | In-process elapsed time uses monotonic clock where appropriate. |
| Process restart | Does not compare old process monotonic timestamps; safely re-establishes policy. |
| Browser sleep, timer didn't fire | On-demand guard detects expired/near-expired before API request. |
| Dozens of concurrent requests in same context | Single-flight creates one refresh and shares result. |
| Multiple BFF instances share RT1 | Distributed coordination/CAS avoids or handles reuse. |
| AS rotates RT1 → RT2 | Client saves RT2, does not reuse RT1. |
| AS consumed RT1 but response lost | Does not blindly retry RT1; uses recovery/re-auth per AS. |
| Refresh token expired/revoked | Stops `invalid_grant` retries; evaluates new authorization flow. |
| Confidential Client wrong credentials | Fixes `invalid_client`, does not blame access token. |
| AS 429/5xx | Budgeted retries/backoff if safe, no storm. |
| Refresh issues new AT for wrong target API audience | API rejects; token manager avoids wrong-resource token. |
| Refresh grants narrower scope | API missing scope rejects; Client does not self-escalate. |
| RS returns 403 insufficient_scope | Does not renew infinitely with same scope. |
| RS returns 401 invalid_token | Stops using rejected AT, tries new token within bounds. |
| RS returns 503 introspection unavailable | Does not assume token was revoked, avoids refresh storm. |
| Old AT revoked while local `expires_in` remains | RS verifies state and rejects per AS. |
| AT expired while client cache not cleared | Does not send AT to bypass expiration policy. |
| RS introspection cache stays active past exp | TTL prevents cache from outliving expiration. |
| Client credentials worker needs new token | Requests using client credentials and proper Client authentication. |
| SPA embeds client secret to refresh | Never treat embedded secret as confidential; fix architecture. |
| Token cache mixes user/tenant | Detects and rejects wrong-context usage. |
| XSS or logs leak refresh token | Have revocation, scoping, and incident response plan. |

## 16. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Renewal increases `exp` of the old token." | Usually **the AS issues a new token** with its own lifecycle. |
| "Having a refresh token means you can renew forever." | RTs/grants can expire, be revoked, rotate, or require reauthentication. |
| "Just refresh at the exact final second." | Network latency, clock skew, and queues exist; a margin is needed. |
| "Every Client must refresh 60 seconds early." | Margin depends on lifetime, latency, and policy; no single mandatory number exists. |
| "The timer hasn't fired, so the token must still be valid." | Timers can suspend; check before requests. |
| "Multiple concurrent refreshes are faster." | Can cause RT reuse and token family revocation. |
| "If refresh times out, just resend old RT." | AS may have consumed RT; handle unknown state properly. |
| "Refreshing with the same scope fixes 403." | Does not escalate permissions; proper authorization flow is needed. |
| "A new token works on every API under the same issuer." | Audience/scope of the new token must still be verified. |
| "A token unexpired on the Client must be active at the RS." | AS may have revoked it; introspection reflects point-in-time state. |
| "Exchanging for a new token revokes the old token automatically." | Not an OAuth default; AS decides policy. |
| "During an AS outage, extend the old token to preserve uptime." | No authority to alter expiration or skip verification. |
| "PKCE prevents access token replay." | PKCE protects code exchange; it does not sender-bind Bearer tokens. |
| "Opaque tokens don't need a renewal schedule." | Clients still must manage lifetimes like any other access token. |

## 17. Self-check questions

1. How does proactive renewal before expiration differ from modifying the expiration of the currently held token?
2. Distinguish `expires_in`, `exp`, `iat`, and refresh token lifetime.
3. Why can sending a request right near the expiration second still get rejected by the RS?
4. When do you use the refresh token grant, client credentials grant, or a new authorization flow?
5. A token lives 600 seconds, margin 90 seconds, early jitter 0–20 seconds: what is the expected renewal window from issuance?
6. Why is using a monotonic clock beneficial within a process, yet unsuitable to persist across restarts?
7. Why is an on-demand guard still needed despite having an auto-refresh timer?
8. How does single-flight help when 50 requests simultaneously need a new access token?
9. What can two BFF instances using RT1 in parallel trigger under refresh token rotation?
10. When the AS issues RT2 yet the response is lost, why is retrying RT1 risky?
11. How do `invalid_grant` and `invalid_client` at the token endpoint differ?
12. A new token with audience payments-api is sent to orders-api: what must the RS do?
13. Why does refreshing not automatically restore a scope removed by the AS?
14. Distinguish 401 invalid_token, 403 insufficient_scope, and 503 introspection unavailable.
15. If AT1 is unexpired during AS 5xx errors, under what conditions may the Client use AT1?
16. Why must the Client never use AT1 past expiration even if the AS is unreachable?
17. Does a Client renewing Token B automatically invalidate Token A's RS cache?
18. Why should public clients never embed a shared client secret to request new tokens?
19. Design tests for an SPA and a backend worker: how do they differ in grants, token storage, rotation, and retries?
20. When revocation must be guaranteed within 5 seconds, besides the Client's renewal schedule, which cache and sync layers must be measured?

**Key takeaway:** Proactive renewal before expiration means **the Client proactively requests a new access token** before the current token expires, with appropriate **safety margins, single-flight, and retry policies**. New tokens are issued solely by decision of the **Authorization Server**, may carry different scopes/audiences, and refresh token rotation must be handled consistently. **The Resource Server must still verify active status, audience, scope, expiration, and business permissions** via introspection or a trusted mechanism. Renewal does not bypass revocation, cannot extend expired tokens, and never permits infinite retries when credentials/grants are no longer valid.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Refreshing an Access Token](https://www.rfc-editor.org/rfc/rfc6749#section-6)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
