# Token Renewal

## 1. Why do access tokens need to be renewed?

In OAuth 2.0, an **access token** is a credential allowing a Client to call a **Resource Server (RS)** with granted permissions. To limit damage if a token leaks, the Authorization Server (AS) usually issues access tokens with a **finite lifetime**. Once expired, the RS must reject the token, even if the Client still needs to continue working.

Example: an admin application is displaying reports. The user logs in at 09:00 and receives an access token lasting 10 minutes. By 09:10, the application must have a way to obtain a new token if it wants to keep calling the API. Forcing the user to re-enter their password every 10 minutes degrades experience and is unnecessary if the AS has authorized a longer session.

**Token renewal** is the process where a Client obtains a **new access token** after a period of usage without necessarily forcing the user to interactively re-authenticate. In common implementations, the Client uses a **refresh token** at the token endpoint. However, not every Client or OAuth flow receives a refresh token: some Clients must rerun the authorization flow, whereas Clients using `client_credentials` typically just request a new access token with that same grant.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, it is especially important to distinguish:

- **Access token expiration:** the RS must not continue accepting an expired token.
- **Obtaining a new token:** the Client interacts with the AS, typically using a refresh token if issued.
- **Verifying the new token:** with opaque access tokens, the RS usually relies on **introspection** to verify validity, scope, audience, lifetime, and revocation status.
- **Revocation:** the AS can terminate the validity of a token or granted permissions before expiration; renewal must respect that state.

Proper renewal coordinates **continuous experience**, **bounded access rights**, **safety if a token is stolen**, and **system fault tolerance**.

## 2. Distinguishing three types of information in the token lifecycle

| Component | Purpose | Who uses it? | Key considerations |
| --- | --- | --- | --- |
| **Access token** | Call protected APIs | Client sends to RS | Short lifetime; RS must verify token on each request per policy |
| **Refresh token** | Ask AS to issue a new access token, if issued | Client sends **only to the AS token endpoint** | High-value secret; needs secure storage, bounded lifecycle, reuse detection |
| **Authorization grant / granted permissions** | Legal and technical basis for the AS to issue tokens | Managed by AS | Can be revoked, expire, or change; refresh tokens do not grant infinite authority |

The two lifetimes **do not have to be equal**. For instance, the AS can issue a 10-minute access token and allow a refresh token to sustain a longer session, while bounding maximum renewal duration, inactivity timeouts, and re-authentication rules per policy.

**Do not infer from a short-lived access token that a refresh token must live forever.** A refresh token might not be issued, might be single-use, rotated, expired, revoked, or bound to a specific Client.

### Do opaque and JWT affect renewal?

*Opaque* and *JWT* describe how an access token is represented; **the refresh token grant is an OAuth 2.0 mechanism**, not a feature specific to one access token format. The AS can issue a new opaque access token after a Client uses a refresh token, or issue a new JWT access token depending on system configuration. Clients should not decide how to renew by parsing the structure of the access token themselves.

With JWTs, the RS typically checks the signature and `exp` claim. With opaque tokens, the RS typically verifies via introspection; the AS may return metadata such as `active`, `exp`, `scope`, `aud`. Regardless of verification method, **an expired access token must never have its lifetime extended by modifying its contents, reusing stale cache entries, or skipping checks**.

## 3. How does the refresh token grant work?

Suppose the user granted authorization via Authorization Code Flow with PKCE and the AS decided to issue a refresh token to the Client. When the access token is about to expire or has expired:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Đã đăng nhập và dùng ứng dụng
    Note over C: Access token sắp hết hạn
    C->>A: POST /token, grant_type=refresh_token
    Note over A: Xác thực Client nếu cần, kiểm tra refresh token<br/>và quyền đã cấp
    A-->>C: Access token mới, thời hạn mới<br/>và có thể có refresh token mới
    C->>R: Gọi API với access token mới
    R->>A: Introspection nếu token là opaque và RS sử dụng cơ chế này
    A-->>R: Trạng thái, scope, audience, exp...
    R-->>C: Phản hồi nếu token và quyền đều hợp lệ
```

This is a **Client ↔ AS** step, not an **RS ↔ AS** step. Introspection helps the RS **verify** an access token; it **does not renew** tokens for the Client. The RS must not receive refresh tokens in normal API calls.

Request per RFC 6749, assuming a **confidential Client** using an appropriate authentication method at the token endpoint:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_current
```

An illustrative successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_next",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "rt_example_next"
}
```

The values above are for learning only, **not real tokens**. The `expires_in` field indicates the number of seconds the new access token is expected to remain valid per the AS response. `refresh_token` in the response **may or may not be present**, depending on the AS and rotation policy. The Client must handle both cases; if it receives a new refresh token, it must protect it and switch to using the new token per the AS contract.

A **public Client** (such as a mobile app or SPA running in a browser) cannot protect a `client_secret` embedded in source code like a confidential Client. It must use methods and policies supported by the AS for public Clients, without copying the HTTP Basic usage from the example above verbatim.

### What does the AS check before issuing a new token?

The AS must apply appropriate policies to verify:

1. Whether the refresh token is real, unexpired, unrevoked, and in valid usage state.
2. Whether the refresh token was issued to the **requesting Client**; whether it satisfies sender-constraining bindings if applied.
3. Whether the associated authorization grant is still valid; whether the user, Client, session, consent, or organizational policy has been disabled.
4. Whether the new scope exceeds granted permissions. With the refresh token grant, the Client **must not use a renewal request to expand scope beyond the original grant**.
5. If the token has audience/resource restrictions, the new access token must adhere to the constraints established by the AS.
6. Whether to rotate the refresh token, issue a new token, or require the user to re-authenticate.

The RS must still verify the new token on every request: successful issuance by the AS **does not remove** the responsibility to check scope, audience, and permissions on each specific resource.

## 4. When should renewal start?

Clients have two common approaches:

| Strategy | Approach | Advantages | Risks / trade-offs |
| --- | --- | --- | --- |
| **Proactive** | Exchange the token before expiration, e.g., with about 60 seconds left | Reduces the risk of in-flight API requests hitting an expired token | May trigger unnecessary renewals when the user is no longer active |
| **On demand** | Before an API request, check expected lifetime and renew if expired or nearly expired | Reduces refresh calls when the app is idle | First request after an idle period must wait for the token endpoint |
| **Reactive to auth errors** | When the RS returns an invalid-token error, Client attempts renewal per policy and retries safely | Handles early-terminated tokens or clock skew | Must distinguish auth errors, prevent infinite loops, and avoid retrying non-idempotent operations |

In practice, you can combine **on demand + proactive near expiry**, along with bounded `401` handling. Do not refresh in a continuous loop merely because an API returned `403 Forbidden`: insufficient permission is a policy issue, which a new token may not solve.

### Calculating when a token is about to expire

Suppose the AS returns `expires_in = 600`. The Client stores when the token was received using a **monotonic clock** where possible (to measure elapsed time), then renews ahead of expiration with a buffer:

```text
issued_at_mono = monotonic_now()
expires_in_seconds = 600
skew_buffer_seconds = 60      # ví dụ cấu hình, không phải chuẩn OAuth

function should_refresh():
    age = monotonic_now() - issued_at_mono
    return age >= expires_in_seconds - skew_buffer_seconds
```

The buffer needs to account for latency, queuing, request runtime, network conditions, and clock skew. If `expires_in` is smaller than the buffer, use an appropriate policy and avoid a refresh loop immediately after receiving a token. Never expect the RS to ignore `exp` just because the Client hasn't refreshed in time.

For browser SPAs, background timers may be throttled or paused by the browser. Therefore, checking before an API request and when a tab becomes active again is usually more reliable than a single timer. If the user has left the app, there is no default reason to keep renewing forever.

## 5. Rotation: why must refresh tokens be strictly protected?

Access tokens are usually short-lived and sent to APIs. Refresh tokens can allow obtaining many new access tokens, so if leaked, an attacker can prolong access far beyond the lifetime of a single access token.

**Refresh token rotation** is a technique where the AS issues a new refresh token after one valid use and invalidates the previous refresh token. Example:

```text
AS cấp lần đầu:          access_1 + refresh_1
Client dùng refresh_1:   access_2 + refresh_2   (refresh_1 hết hiệu lực)
Client dùng refresh_2:   access_3 + refresh_3   (refresh_2 hết hiệu lực)
...                      ...
```

If an attacker copies `refresh_1` and reuses it after it was consumed, the AS can detect **reuse/replay**. Depending on policy, the AS may terminate the entire *refresh-token family* or associated grant and require re-authentication. The goal is to reduce the value of a stolen token and detect token-possession contention.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Authorization Server
    participant X as Kẻ tấn công
    C->>A: Dùng refresh_1
    A-->>C: access_2 + refresh_2, vô hiệu refresh_1
    X->>A: Dùng lại refresh_1 bị đánh cắp
    A->>A: Phát hiện token đã bị dùng lại
    A-->>X: Từ chối (ví dụ invalid_grant)
    Note over A: Có thể thu hồi token family/grant theo chính sách
    C->>A: Dùng refresh_2 sau sự kiện replay
    A-->>C: Có thể bị từ chối, phải xác thực lại
```

Under modern OAuth security recommendations, refresh tokens issued to **public Clients** need to use rotation **or** a *sender-constraining* mechanism (binding the token to a key/sender) to detect or prevent replay, depending on system capabilities. Sender-constrained refresh tokens such as mTLS or DPoP (where appropriate) ensure only the holder of the valid key can use the token, though they do not replace key protection and lifecycle controls.

**Rotation does not mean each renewal is a new session.** It is replacing the credential carrier within the same authorized grant scope, subject to maximum lifetime, inactivity timeout, and AS policy.

### Two hard situations in rotation

**Concurrent refresh calls:** if five requests simultaneously detect the token is near expiry and all send `refresh_1`, only one request can succeed; the other four may be treated as reuse by the AS. Systems need a **single-flight** mechanism or per-session lock to ensure only one refresh request uses the current token.

**Lost response from AS:** the AS may have consumed `refresh_1` and issued `refresh_2`, yet the response is lost due to a network error. The Client does not know the new token. Blindly resending `refresh_1` may be treated as replay and invalidate the whole session. Design according to behavior published by the AS (deduplication mechanisms, a very brief grace window if supported by the AS with risk controls, or re-authentication). **Do not assume retrying the same refresh token is always safe.**

A rotation *grace period*, if supported by the AS, can reduce contention errors, but also opens a window for reusing stolen tokens; it must be weighed and measured.

## 6. Managing concurrent renewal at the Client

In real applications, multiple API requests often fire at the same time. One implementation approach is coalescing refresh requests into **a single in-flight promise**, with other requests awaiting the result:

```javascript
// Giả mã minh họa; không xử lý đầy đủ lưu trữ, HTTP, lỗi hay CSRF.
let currentAccessToken = null;
let tokenExpiresAt = 0;
let refreshInFlight = null;

async function getUsableAccessToken() {
  if (currentAccessToken && Date.now() < tokenExpiresAt - 60_000) {
    return currentAccessToken;
  }
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    // Hàm này gọi AS; việc đọc/lưu refresh token phải bảo mật,
    // và nếu AS trả refresh token mới thì thay thế nguyên tử.
    const result = await refreshAtAuthorizationServer();
    currentAccessToken = result.access_token;
    tokenExpiresAt = Date.now() + result.expires_in * 1000;
    return currentAccessToken;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
```

The snippet above only illustrates **single-flight within a single process**. If the application runs across multiple tabs, multiple processes, or multiple backend instances, coordinate appropriately for the architecture, such as per-session locks, queues, or a shared state store. A global variable as in the example cannot prevent races across different instances.

Updating the refresh token during rotation must be **atomic at the session level**: if `refresh_2` is received, no other process must continue using `refresh_1` due to stale data. If an error or lost response makes the state indeterminate, the system needs a recovery strategy per the AS contract.

### Retrying API requests after renewal

If the RS returns `401 Unauthorized` because the access token expired, the Client can acquire a new token and **retry at most once** if appropriate. Be especially careful with state-mutating requests:

- Only auto-retry when certain the previous request **was not executed**, or the operation has an **idempotency key**/deduplication mechanism supported by the API.
- If a payment/order creation request has an unknown outcome, first look up status or use an idempotency key; do not blindly resend.
- If refresh fails due to `invalid_grant`, do not keep looping refresh with the old token.
- Do not use `403 Forbidden` as a generic signal to refresh; it may be missing scope or insufficient data permissions.

## 7. Permissions and audience during token renewal

A refresh token allows the Client to request a new access token **within the limits of the already-granted authorization**, not as a mechanism to ask for additional permissions.

For example, the Client was permitted `orders.read` and `profile.read`. On refresh, the Client may request a narrower scope if supported by the AS, but cannot arbitrarily add `orders.write`:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example_current&scope=orders.read
```

Per OAuth 2.0, `scope` in a refresh request is optional; if present, the requested scope **must not exceed** the originally granted scope. Depending on configuration, the AS may return the narrowed scope, reject the request, or apply a specific policy within safe bounds. The Client must use `scope` in the response if present, never assuming permissions the new token was not granted.

**Audience/resource** must also be managed independently of scope. A token intended for `https://orders-api.example.test` must not automatically work at `https://billing-api.example.test` just because both have `orders.read`. Mechanisms for specifying resource indicators (e.g., RFC 8707) and how the AS attaches `aud` may vary by product. Requesting tokens for another API must comply with policy and permissions granted by the AS.

The AS can change permissions during an existing session. If a user loses `orders.read` permission, sensible behavior is that the AS **stops issuing tokens with that permission**; it may revoke or adjust the grant. The RS must not rely on a stale introspection cache to keep accepting the old token.

## 8. Renewal when using opaque access tokens and introspection

In an opaque token architecture, the Client uses the access token as a string carrying no metadata it can reliably inspect itself. **Do not parse token prefixes to compute expiry.** The Client can rely on the lifetime provided by the AS at issuance (e.g., `expires_in`), while the RS verifies tokens via a trusted mechanism:

```mermaid
flowchart TD
    A[Client cần gọi API] --> B{Access token sắp hết hạn?}
    B -- Có --> C[Client yêu cầu AS gia hạn]
    C --> D{Gia hạn thành công?}
    D -- Không --> E[Xử lý lỗi hoặc xác thực lại]
    D -- Có --> F[Dùng access token mới]
    B -- Không --> F
    F --> G[RS nhận bearer token]
    G --> H[RS dùng introspection hoặc cache còn hạn]
    H --> I{Token hợp lệ và đủ quyền?}
    I -- Có --> J[Cho phép thao tác]
    I -- Không --> K[Từ chối]
```

Distinguish **two caching systems** that are easy to confuse:

| Cache | Owner | What does it hold? | Security condition |
| --- | --- | --- | --- |
| **Client-side token state** | Client | New access token, expected expiry, and in-flight refresh state | Never use expired tokens; protect tokens and avoid races |
| **RS-side introspection cache** | RS/gateway | Verification metadata `active`, scope, audience, exp... of checked tokens | Bounded TTL, never extend past `exp`, never bypass revocation/policy |

When the Client refreshes and receives a **new** opaque token, the RS must verify that token as a fresh value. It must not infer validity just because a previous token from the same Client was valid. The RS must also avoid mixing caches across tokens, issuers, tenants, or RS contexts.

Renewal **does not automatically make old tokens immediately invalid**: the AS may allow unexpired access tokens to keep working, or revoke them per policy. If access needs to be blocked immediately, a revocation process and mechanism for the RS to see fresh state must be designed; exchanging a refresh token alone does not guarantee old access tokens disappear.

## 9. Error handling at the token endpoint and RS

Systems need to identify the failure cause to decide whether to **retry, require re-authentication, or report an incident**:

| Scenario | Typical response/behavior | How Client/RS handles it |
| --- | --- | --- |
| Access token expired when calling RS | Usually `401 Unauthorized`, possibly with `WWW-Authenticate: Bearer error="invalid_token"` | Client considers refreshing once and safely resending the request |
| Refresh token expired/revoked/wrong Client or grant no longer valid | Token endpoint usually returns `invalid_grant` | Clear untrusted token state, restart authorization flow when needed |
| Confidential Client authentication failed at AS | `invalid_client` error per authentication method | Check config/secret, do not loop requests infinitely |
| Grant unsupported by AS | `unsupported_grant_type` | Fix config/integration to a supported grant |
| Token endpoint timeout or `5xx` | Unknown whether refresh request was processed | Retry per AS policy and rotation risk awareness; avoid blind reuse |
| New token lacks required scope | RS may return `403 Forbidden` and `insufficient_scope` | Request proper permissions via authorization flow if allowed; refresh does not elevate privileges |
| RS cannot reach introspection and has no valid cache | Cannot verify opaque access token | RS safely rejects, may return service error `503` per contract |

Not every `401` is caused by expiration; the token might have the wrong audience, invalid signature, be revoked, or the Client might be sending it to the wrong RS. Before auto-refreshing, the Client should inspect error signals provided by the API and bound retry attempts. When the AS or RS is experiencing an outage, many Clients retrying simultaneously can cause a **retry storm**. Use backoff, jitter, rate limits/circuit breakers, and concurrency bounds where appropriate.

### Safe path when a renewal session ends

When a refresh token is rejected due to lost permissions or unrecoverable expiration, the application must stop calling APIs with the untrusted access token, delete appropriate secrets from storage, and send the user back to re-authenticate/re-authorize. The UX should simply explain that the session needs reconfirmation, without displaying the refresh token or secret details in error messages.

## 10. Where should refresh tokens be stored?

There is no single storage method for all Client types. The principle is to **reduce the ability to steal the secret and the scope of its use**.

| Environment | Recommended approach | Risks to control |
| --- | --- | --- |
| **Backend/confidential Client** | Store refresh tokens server-side in a secret store or encrypted data with restricted access | Database/log/secret leaks, session control, internal authorization |
| **Browser SPA** | Prefer a backend-for-frontend architecture when appropriate to keep sensitive tokens server-side; if a public Client receives refresh tokens, follow AS policy, rotation/sender-constraining, and XSS defenses | XSS, third-party JavaScript, browser storage, CSRF when using session cookies |
| **Mobile application** | Use OS-supported secure storage and Authorization Code + PKCE | Device compromise, secret backups, multi-session sync |
| **Machine-to-machine service using `client_credentials`** | Usually request a new access token via `client_credentials` rather than holding a refresh token | Protecting client credentials/private keys and limiting service permissions |

**Do not embed a client secret into downloadable applications or browser JavaScript** and treat it as a confidential Client. Distinguish Client types by actual ability to protect secrets.

Foundational measures:

- Only transmit refresh tokens to the AS over HTTPS; never send in URLs, query logs, analytics, traces, or calls to an RS.
- Restrict access to tokens in memory and storage; never print raw tokens into application errors or monitoring reports.
- Use refresh token rotation or sender-constraining for public Clients per appropriate security requirements.
- Establish **idle timeout**, **absolute lifetime**, session limits, and revocation mechanisms on logout or lost device if supported by the AS.
- On logout, clear Client state and send a revocation request via the AS when available; RFC 7009 defines the token revocation endpoint. Deleting tokens **only on the Client** does not guarantee stolen tokens become invalid.
- Distinguish token requests for a user session from service permissions; never share one refresh token across multiple users.

## 11. An end-to-end example: 45-minute user session

Suppose an order management application uses OAuth 2.0 Authorization Code + PKCE. The AS issues:

```json
{
  "access_token": "otk_example_A",
  "expires_in": 600,
  "token_type": "Bearer",
  "scope": "orders.read orders.write",
  "refresh_token": "rt_example_1"
}
```

The app needs to maintain the user session for 45 minutes if permissions remain valid. A possible timeline:

| Illustrative time | Event | Decision |
| --- | --- | --- |
| 09:00 | Receives access token A with 10-minute lifetime and refresh token 1 | Store tokens per policy, prepare pre-request check |
| 09:09 | Token A is near expiry; user is about to call API | Only one process calls the AS with refresh token 1 |
| 09:09 | AS returns access token B and refresh token 2 | Safely replace refresh token 1 with 2; use access token B for new requests |
| 09:15 | RS introspects token B and gets `active: true`, valid `aud`, sufficient `scope` | RS still verifies permissions on each order |
| 09:25 | Admin revokes user's `orders.write` permission | AS updates policy; consider revoking active tokens and cache lag |
| 09:28 | Client attempts renewal with valid refresh token | AS must not grant write permission outside current grant/policy; may issue a narrower-scope token or require re-authorization |
| 09:45 | User logs out | Clear Client state; send appropriate revoke request when supported |

Time numbers are illustrative only. Crucially, **refresh must not restore revoked permissions**. With opaque tokens, the RS must rely on introspection/valid caching to verify the new token; revoking old tokens has latency depending on verification policy and must not be assumed instantaneous.

### Case of an in-flight request during refresh

If a request starts with token A right before 09:10, the token may expire before the RS processes it. The Client must accept that the API can return an authentication error even if the Client checked expected expiry. A buffer before expiration reduces risk, but cannot guarantee perfection when network and queues fluctuate.

Under no circumstances send **both access token A and B** in a single request, modify a JWT's `exp` yourself, or tamper with introspection metadata to "keep the session alive."

## 12. Designing fault-tolerant and observable renewal

Token renewal is part of long-lived login flows and therefore needs metrics, while avoiding logging token values.

| Metric to monitor | Meaning |
| --- | --- |
| Refresh success and failure rates by error type | Detect AS outages, wrong secrets, expired tokens, and misconfigurations |
| p50/p95/p99 token endpoint latency | Evaluate how long API requests must wait before using a new token |
| `invalid_grant` rate and reuse detection events | Detect rotation/race bugs or potential replay needing investigation |
| Concurrent refreshes for the same session | Verify single-flight and multi-instance state sharing |
| Retry counts and retry storms during AS failures | Prevent cascading failures when token endpoint is overloaded |
| Rate of APIs returning `401` right after refresh | Detect clock skew, wrong audience, scope, or propagation/cache issues |
| Revocation lag until RS rejects | Verify security requirements of opaque introspection and caching |

**Minimum scenario-based testing:**

1. **Happy path:** access token near expiry → refresh succeeds → RS accepts new token.
2. **Expired token:** old access token rejected; Client refreshes and resends request only when safe.
3. **Twenty concurrent requests:** produces only one refresh request for the same session/current token.
4. **Rotation:** after using the old token, the new token replaces it; reuse is handled per AS policy.
5. **Network lost response:** client does not blindly retry a token that may have already been consumed.
6. **Revocation or permission change:** do not issue access tokens containing revoked permissions; RS does not trust expired cache.
7. **Token endpoint outage:** Client uses bounded backoff, avoids accidentally creating a retry storm or leaking secrets.
8. **Logout and maximum session expiry:** cannot continue refreshing beyond policy.

One should not claim "refresh tokens are always safe because they aren't sent to the RS." A refresh token is another secret, often with longer-lasting impact than an access token. Secure operations require the AS to manage token lifecycles, the Client to guard secrets and prevent races, the RS to verify tokens properly, and the system to react cleanly to failures.

## 13. Misconceptions to avoid

1. **"A refresh token is a long-lived access token."** No. A refresh token is a credential used at the AS to obtain a new access token; it must not be placed in RS API call headers.
2. **"Every OAuth Client has a refresh token."** No. Issuing refresh tokens depends on grant, Client type, and AS policy.
3. **"Whenever you get `401`, refresh infinitely."** No. The token might be revoked, wrong audience, the grant invalid, or the AS failing; bound retries and handle by cause.
4. **"Successful refresh allows expanding scope."** No. New token permissions cannot exceed granted permissions and current policy.
5. **"Rotation only requires overwriting the refresh token."** Not enough. Concurrency, lost responses, potential reuse, and atomic updates must be handled.
6. **"Renewing an access token automatically revokes the old token."** Not guaranteed. Behavior for old access tokens is decided by the AS and relevant policies.
7. **"Opaque tokens can be extended by increasing introspection cache TTL."** Wrong. Metadata caching must not extend access token validity or exceed committed revocation bounds.
8. **"Expired JWTs can still be used because the signature is still valid."** Wrong. A valid signature does not replace expiration and required claim checks.

## 14. Self-check questions

1. Why are access tokens usually short-lived while refresh tokens need stricter protection?
2. In an API using opaque access tokens, what is the difference between **token introspection** and the **refresh token grant**?
3. If the token endpoint already consumed `refresh_1` but the response was lost, why can immediately retrying the same token be dangerous under rotation?
4. If five concurrent requests need renewal, what should the Client do to prevent the AS from falsely detecting reuse?
5. Can renewing an access token automatically upgrade scope from `orders.read` to `orders.write`? Why or why not?
6. When the AS revokes a user's grant, which components must coordinate for that access to stop working?
7. How does a Client using `client_credentials` typically obtain a new token when the old access token expires?
8. Why must a Client still design `401` handling even when proactively refreshing before `expires_in`?

**Takeaway:** Token renewal in OAuth 2.0 usually means the **Client sends a refresh token to the Authorization Server to get a new access token**, not extending the lifetime of the old token at the Resource Server. Secure design must manage **lifetime, scope, audience, grant lifecycle, rotation, reuse detection, race conditions, error handling, and revocation**. With **opaque access tokens**, the RS continues verifying the new token using introspection or an equivalent trusted mechanism, applies bounded caching, and denies access when valid evidence is lacking.
