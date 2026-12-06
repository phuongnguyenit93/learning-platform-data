# Credential expiration and limiting request retries

An application calling the Orders API receives **`401 Unauthorized`** because its access token expired. The application can obtain a new token and resend the request—yet **should every type of request be resent? How many times? What if the request is a payment `POST` that timed out after the server already processed it?**

These are two distinct concerns often implemented inside the same HTTP client:

1. **Credential lifecycle:** is the token, session cookie, or API key still valid, and can it be refreshed/revoked via a permitted mechanism?
2. **Request retry:** does the HTTP request truly need resending, is it safe to resend, after how long, and up to how many times?

Example of a GET rejected due to an expired Bearer token:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_ACCESS_TOKEN>
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Invalid access token",
  "status": 401
}
```

With a complete HTTP response like above, the client **has status and challenge to classify the problem**. By contrast, if the client sends `POST /v1/payments` and loses the connection **before receiving a response**, the client may **not know whether the server already executed the operation**. Getting a new token does not resolve that uncertainty.

The lesson **“Credential expiration and limiting request retries”** belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. It uses the full HTTP request–response context—**URL, method, status code, headers, body, protocol versions, and connections**—while practicing error reading, retry limits, caching, redirects, content negotiation, and transport errors.

The `example.test` domains, tokens, keys, and data in this lesson are **hypothetical examples**, not real credentials/endpoints.

> **Principle:** **Refreshing credentials** and **retrying HTTP requests** are two separate decisions. Refresh only via a permitted mechanism; retry only when knowing **the cause**, **method/body safety**, and **retry limits**. Never treat “obtained a new token” as proof the prior operation did not occur.

## 1. Understanding “expired” vs. “unaccepted”

A credential can be rejected for many reasons. **Expiration** is one cause, not the explanation for every `401` or `403`.

| Credential / request state | Example | Appropriate response |
|---|---|---|
| **No credential supplied** | Request lacks Bearer token | Identify authentication challenge; acquire credential if permitted |
| **Expired** | JWT `exp` passed; session idle timeout | May run renewal/re-login flow per contract |
| **Revoked** | Refresh token revoked; session logged out | Stop using credential; never loop infinitely |
| **Wrong audience / issuer / purpose** | ID token used instead of Orders API access token | Fix token-issuance config/design; do not merely keep refreshing |
| **Invalid signature or format** | Access token tampered with | Reject; investigate token-issuance source |
| **Valid credential lacking scope** | `orders:read` used for PATCH | Authorization failure; likely `403` |
| **Valid credential, cross-tenant** | Alice tries viewing Bob's order | Object-level authorization failure; `403` or masked `404` |
| **Rate limit exceeded** | Valid key/token yet API quota exhausted | May get `429`; backoff, do not swap identities to bypass quota |
| **Network error** | TLS handshake fail or timeout | Handle transport; cannot yet conclude token is invalid |

### 1.1. Lifetime is a necessary condition, not a sufficient one

An unexpired access token **can still be rejected** because:

- The token was revoked or the principal was disabled.
- The issuer is not in the resource server's trusted list.
- The audience does not match the called API.
- Token purpose/type is wrong (e.g., refresh token or OIDC ID token sent to an API).
- Signature, algorithm, or verification key source is invalid.
- Current permissions/tenant no longer allow the operation.

Conversely, an expired access token **does not indicate** whether an HTTP request was already applied by the server if no response reached the client.

### 1.2. Components involved in the system

```text
Client / Browser
    |
    | Credential:
    |   Authorization: Bearer ...
    |   Cookie: session=...
    |   X-API-Key: ...
    v
Gateway / API Front Door
    |
    | May verify credentials/quota before origin
    v
Resource Server / Application
    |
    | Verify principal, scope, owner, tenant, and policy
    v
Data Store / Downstream

Authorization Server / Session Store / Key Registry
    ^
    | Manages issuance, expiry, refresh, revocation per mechanism
```

Never assume every gateway is permitted to mint new tokens or every resource server can refresh tokens. **Issuer/authorization server** and **resource server** usually have distinct responsibilities.

## 2. Access tokens: expiry, nbf, exp, expires_in, and clock skew

### 2.1. JWT access tokens can carry timing metadata

Example of an **illustrative-only JWT payload**:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "orders-api",
  "sub": "alice",
  "scope": "orders:read",
  "iat": 1796060000,
  "nbf": 1796060000,
  "exp": 1796060900
}
```

| Claim | Meaning | Note |
|---|---|---|
| **`iat`** | *Issued at*: issuance timestamp | Not implicitly the time the server accepts any request |
| **`nbf`** | *Not before*: timestamp before which token is unaccepted | May allow bounded leeway per policy |
| **`exp`** | *Expiration time*: timestamp when token expires | Verifier must reject once invalid per rules/profile |
| **`iss`** | Issuer | Must match trusted source |
| **`aud`** | Audience | Must match the receiving API |
| **`scope`** | Requested/granted permissions per issuer contract | Does not replace object-level authorization |

JWT `NumericDate` is **seconds since Unix epoch** (per JWT specification), not JavaScript `Date.now()` milliseconds. The numbers above are illustrative only, **not a live token being verified**.

**Important:** Base64URL-decoding a payload **verifies neither issuer, signature, algorithm, nor token purpose**. Clients may use known timestamps to **estimate renewal timing**, yet the **resource server must verify credentials independently**. Never use unverified `exp` as authentication proof.

### 2.2. `expires_in` differs from `exp`

An OAuth token endpoint may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in=900` is the **lifetime in seconds** advertised to the client by the token response, e.g., 15 minutes. `exp` (if the access token is a JWT) is the **absolute expiration timestamp** inside claims per profile. Never take today's date and assume every token has both fields or that they match down to the exact second.

Clients can combine response receipt time with lifetime to schedule an **early refresh with a buffer margin**. Actual granted duration depends on issuer, network latency, and policy. Use deadlines from a monotonic/stable time source when scheduling in-process timeouts rather than relying solely on adjustable wall-clock device time.

### 2.3. Do not set huge margins or drop expiry checks

For example, if a token is expected to expire in 15 minutes, a client can proactively request a new token **shortly before expiry** so it does not expire mid-flight right after sending.

However:

- Refreshing too early for every request overloads the authorization server.
- Refreshing at the exact same threshold across thousands of instances can trigger a **thundering herd**.
- Overly large margins waste token lifetime or create refresh loops.
- Verification leeway must not be wide enough to silently accept long-expired tokens.

Separate **proactive client refresh** from **server clock-skew tolerance**. Client early refresh must never be used to ask servers to skip `exp` checks.

### 2.4. Opaque tokens do not expose expiry in payloads

An **opaque access token** may simply be an unpredictable string. Resource servers verify it via a token store or introspection per issuer contract. Clients should not split on dots, decode, or guess an opaque token's lifetime. Rely on **`expires_in`/metadata from the issuer**, or contract/server errors.

### 2.5. Granted permissions change before token expiry

Suppose Alice receives an `orders:write` token at 10:00, and an admin revokes her permissions at 10:05. If Orders API verifies JWTs locally without checking fresh status, the token could continue being accepted until `exp`.

Design must define **acceptable permission-revocation latency**, using short lifetimes, revocation/introspection, denylists, policy lookups, or other mechanisms as needed. **An unexpired token does not prove current permissions remain intact.**

## 3. Session cookies and API keys also have lifecycles

OAuth access tokens are not the only credential type with expiration.

### 3.1. Browser cookie expiration and server session expiration

Example server setting a session cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store
Content-Length: 0

```

`Max-Age=1800` instructs the browser on cookie retention duration. On the server, sessions may also enforce:

- **Idle timeout:** expires after a period of inactivity.
- **Absolute timeout:** expires after a total elapsed duration regardless of activity.
- **Revocation/logout:** actively invalidated.
- **Security reauthentication:** requires fresh login/MFA for a sensitive action.

**A cookie still present in the browser does not guarantee the server session remains valid.** Conversely, if the server session persists yet the browser cleared the cookie, the browser no longer sends that session identifier.

### 3.2. Deleting cookies does not replace session revocation

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

Upon logout, the server must invalidate the corresponding session per design **and** clear the cookie with matching name/scope. If only the browser cookie is cleared while a previously copied session ID remains active on the server, an attacker can still use that session.

Session IDs must be unpredictable; after login/authentication elevation, rotate IDs to prevent session fixation. Browsers must also enforce Secure/HttpOnly/SameSite and CSRF policies.

### 3.3. Expired or rotated API keys

A service-to-service key can be:

1. Given an **expiration date** per key registry.
2. **Revoked** due to suspected leakage.
3. **Replaced via rotation**—new and old keys may overlap briefly per rollout policy.
4. **Constrained by project, scope, network, or quota**.

API keys **have no default refresh token** like OAuth access tokens. If an API key expires, the service must **provision/rotate via authorized key-management workflows**, never sending old keys to `/token` randomly hoping for a stronger credential.

The `X-API-Key` header is just a contract example; it is **not a universal standardized HTTP authentication scheme**. Error statuses for missing/invalid/expired keys vary across providers; clients must follow specific API docs.

### 3.4. Comparing credential lifetimes

| Type | Primary expiry controller | Common renewal mechanism | What not to do |
|---|---|---|---|
| OAuth access token | Authorization server + resource token validation | Refresh/authorization flow if issued and supported | Use refresh token to call business APIs |
| Refresh token | Authorization server | Rotation or reauthorization per policy | Replay old token after rotation |
| Session cookie | Browser cookie policy + server session state | Valid login/session renewal | Auto-retry sensitive POST after login redirect |
| API key | API/key management platform | Provision/rotation per contract | Hard-code new keys in frontend or logs |
| OIDC ID token | OpenID Provider + OIDC client validation | OIDC authentication flow | Use ID token as access token |

## 4. HTTP 401: invalid/expired credentials and challenges

### 4.1. No Bearer token present

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Under HTTP semantics (RFC 9110), a `401` response in the HTTP authentication framework must contain **at least one suitable `WWW-Authenticate` challenge**. When the client sent no token, the server normally omits `invalid_token` because no token existed to verify.

### 4.2. Token sent yet invalid

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

In **OAuth 2.0 Bearer Token Usage (RFC 6750)**, `invalid_token` is a Bearer-scheme error code, potentially caused by expiration, revocation, an unaccepted token, or other verification failures.

Never infer **`exp` definitely passed** just from seeing `invalid_token`. When issuer/audience is misconfigured, continuous refreshing mints new tokens that keep getting rejected.

### 4.3. `WWW-Authenticate` differs from error bodies

`WWW-Authenticate` is a **response header** carrying the authentication challenge. `Content-Type: application/problem+json` describes the **body** per RFC 9457; bodies may also be empty or gateway-generated HTML.

Clients must read:

1. **Actual received HTTP status**.
2. **`WWW-Authenticate`** when present, per scheme parser/contract.
3. **`Content-Type`** before parsing the body.
4. **Stable diagnostic info** published by the API, avoiding reliance on localizable `detail` strings.

A header like:

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Expired"
```

contains **one challenge with multiple auth-params**. Never split blindly on commas with `split(",")`, because HTTP authentication grammar also allows lists of multiple challenges and quoted strings.

### 4.4. Should receiving 401 always trigger a refresh?

**No.** The client should verify whether:

- This endpoint actually uses Bearer access tokens.
- The sent credential was an access token matching the right issuer/audience/purpose.
- A permitted re-issuance flow exists.
- This response came from the resource server/gateway rather than a proxy or login endpoint.
- The request is safe to replay.
- A prior retry already used a **new token** and still received 401.

If the root cause is **lacking permission**, **persistent wrong audience**, or issuer misconfiguration, infinite refreshing fixes nothing. A pragmatic policy is **at most one controlled token replacement and replay** per eligible request, then surfacing the error to the caller.

## 5. Classifying statuses before deciding to retry

A sound HTTP client never applies a blanket rule “retry every status >= 400.” **Statuses communicate distinct facts** about authentication, authorization, load limits, write preconditions, and infrastructure state.

| Observation | Core meaning | Automatic retry? |
|---|---|---|
| **`200`, `201`, `204`** | Success per endpoint semantics | Do not resend because “no JSON seen”; 204 has no body |
| **`301`/`302`/`303`/`307`/`308`** | Redirect | Depends on method/body and **credential-forwarding** policy; not token expiry |
| **`400 Bad Request`** | Request invalid per contract | Usually fix request, do not repeat as-is |
| **`401 Unauthorized`** | Lacks valid credential for protected resource | May acquire new credential per flow and perform **bounded** retry |
| **`403 Forbidden`** | Server understands yet refuses to execute | Normally do not retry with same credential |
| **`404 Not Found`** | Resource absent or concealed | Do not assume expired token |
| **`408 Request Timeout`** | Server did not receive full request within wait window per semantics | May retry per contract and operation safety |
| **`409 Conflict`** | Resource state conflict | Resolve conflict; do not blindly loop |
| **`412 Precondition Failed`** | Condition such as `If-Match` failed | Refresh data/ETag and resolve conflict |
| **`425 Too Early`** | Server refuses request risking replay under early data | Respect early-data policy; do not force arbitrary replay |
| **`429 Too Many Requests`** | Rate limit/quota | May retry per `Retry-After`/backoff and budget |
| **`500 Internal Server Error`** | Server error | Retry only if operation allows; never indefinitely |
| **`502 Bad Gateway`** | Gateway received upstream error | Bounded retry possible; check whether operation reached origin |
| **`503 Service Unavailable`** | Service temporarily unavailable | May retry per `Retry-After` and budget |
| **`504 Gateway Timeout`** | Gateway did not hear back from upstream in time | **Write outcome may be uncertain**; requires idempotency/status check |
| **DNS/TLS/connect timeout** | Transport failure before or during request | **May lack HTTP status**; retry depends on how much was sent and idempotency |

### 5.1. 403 insufficient_scope is not an expired token

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
Content-Length: 0

```

The token may be **valid** yet lack `orders:write`. Refreshing with the same old scope grants no new permissions. If the app needs extra permissions, it must execute **policy-compliant authorization/consent**, never switching to an admin account or trying someone else's credentials to bypass `403`.

Not every `403` involves Bearer tokens: WAFs, IP policies, CSRF failures, and resource-level policies also return 403. Clients should retain layer info rather than triggering token refresh just because a body says “forbidden.”

### 5.2. 404 can be used to conceal resources

For example, user Alice has a valid token yet order 913 belongs to another tenant. Server may return:

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
```

This does not permit clients to probe other IDs or keep refreshing. HTTP allows origins to conceal forbidden resource existence with 404. **Object-level authorization must still be enforced.**

### 5.3. 429 is not solved by swapping tokens

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Too Many Requests","status":429}
```

`429` signals rate limiting. If an API key/access token is valid yet account/project quota is exhausted, **repeatedly refreshing tokens** or rotating through multiple accounts to evade limits is not valid retry behavior.

Throttle load, honor `Retry-After`/rate policies, apply backoff, and cap attempts.

### 5.4. 503 and Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Cache-Control: no-store
Content-Length: 0

```

`503` signals temporary service unavailability, **not** invalid tokens. `Retry-After: 120` advises waiting 120 seconds before retrying per header semantics; apps still check deadlines/budgets and whether the operation can safely replay.

### 5.5. 407 is proxy credentials, not API access tokens

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

Forward proxies use `Proxy-Authenticate`/`Proxy-Authorization`, separate from origin `WWW-Authenticate`/`Authorization`. **Never send refresh tokens/access tokens to a proxy** just because HTTP 407 appeared.

## 6. Separating “is resending safe?” by HTTP method

HTTP defines **safe methods** and **idempotent methods**—two related yet distinct concepts.

### 6.1. What do safe and idempotent mean?

**Safe:** a method defined primarily with **read** semantics, requesting no client-expected state change.

**Idempotent:** the intended effect of **multiple identical requests** on the server has the same final state semantics as a single request (per method semantics). This **does not mean zero side effects like logs/billing**, does not guarantee identical response status/body on call 1 and call 2, and does not bypass authorization.

| Method | Safe per HTTP semantics? | Idempotent per HTTP semantics? | Retry notes |
|---|---|---|---|
| **GET** | Yes | Yes | Usually suitable for retry if server honors semantics and GET does not mutate state |
| **HEAD** | Yes | Yes | Like GET for checking representation; carries no response content |
| **OPTIONS** | Yes | Yes | May retry per policy; CORS preflight does not authenticate users |
| **PUT** | No | Yes | Usually replaces representation; retry only if request/body are replayable and contract-safe |
| **DELETE** | No | Yes | Repeated delete is semantically idempotent; subsequent status may differ (204 then 404) |
| **POST** | No | Not guaranteed | Needs contract/idempotency key/status check if duplicate execution risks exist |
| **PATCH** | No | Not guaranteed | May be designed idempotently in specific cases, yet never by default |

**HTTP idempotency defines the intended effect of a method**, not a guarantee every backend implements it cleanly. An endpoint named `GET /charge` that executes a payment is **semantically broken** and unsafe for automatic retry.

### 6.2. PUT is idempotent yet replay can still cause issues

```http
PUT /v1/profile/preferences HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json
If-Match: "prefs-v7"

{"theme":"dark"}
```

With PUT, sending the same representation twice semantically yields a similar final state. Yet:

- If the request includes `If-Match`, the second attempt may hit `412 Precondition Failed` because the ETag changed.
- If the credential expired between attempts, the second may hit `401`.
- The server may still record audit events or metrics per request.
- The body may need rebuilding if the HTTP client used a single-read streaming publisher.

Therefore, **an idempotent method alone does not authorize infinite retries**.

### 6.3. DELETE may return different statuses on repeat

```text
DELETE /v1/items/42 -> 204 No Content
DELETE /v1/items/42 -> 404 Not Found
```

If the resource was deleted on the first call, a second call returning 404 remains consistent with an **idempotent final state**. Never misclassify the repeat as a token error. When verifying whether **the prior action succeeded**, consult the endpoint contract/idempotency and read current state.

### 6.4. POST can create two objects

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Content-Type: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

If the client times out after sending the request, the origin may already have created the first payment. Resending the same POST unprotected can create **two payments**.

Never assume:

- “Identical request body” suffices for the server to deduplicate automatically.
- “Client didn't see 200” proves the server did not process it.
- “Refreshed the token” guarantees the previous action did not run.

### 6.5. PATCH can be designed idempotently, yet not by default

For example, PATCH “set status to DRAFT” can be idempotent if clearly defined by contract. By contrast, PATCH “increment quantity by 1” is **not idempotent**:

```json
{"operation":"incrementQuantity","amount":1}
```

If repeated twice, quantity increases by 2. Retry policy must depend on **operation semantics**, not just method name or prior status.

## 7. Idempotency keys: protecting write operations against duplicate retries

For side-effecting POST/PATCH operations, an API may support an **idempotency key** per contract identifying a single **business intent** to execute **once**, even if the client resends the HTTP request.

### 7.1. Request with idempotency key

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <VALID_ACCESS_TOKEN>
Idempotency-Key: "pay-req-812-random-7c9d"
Content-Type: application/json
Accept: application/json

{"orderId":812,"amount":250000,"currency":"VND"}
```

The header and value formatting above are **API contract examples**. When a provider uses `Idempotency-Key` per a specific standard/profile, follow the **provider's syntax and requirements** (e.g., value format, uniqueness, TTL, and duplicate-request response). Never assume all APIs support this header.

### 7.2. New business intent requires a new key

Practical rules:

- **Same logical operation, on retry:** reuse the **same key**.
- **A new operation**, even with identical amount: generate a **new key**.
- **Same key with different payload:** the server must prevent mixing two intents, usually rejecting per contract.
- **Keys must be unpredictable and sufficiently unique within the defined scope**, e.g., UUID v4 from a secure random source.
- **Key TTL** must cover the plausible retry window, though the server/provider governs retention policy.

If a client **generates a different key on every retry**, it defeats deduplication. If it reuses one key across all payments for a customer, it can wrongly reject independent payments.

### 7.3. Servers must deduplicate before side effects

Conceptual flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payments API
    participant DB as Transaction Store
    C->>G: POST payment + Idempotency-Key K
    G->>P: Forward request K
    P->>DB: Atomic reserve/check K + operation fingerprint
    DB-->>P: K absent: allow single execution
    P->>DB: Create payment + record result for K
    Note over C,P: First response may be lost in transit
    C->>G: Retry POST with same K and payload
    G->>P: Forward request K
    P->>DB: Look up result for K
    DB-->>P: K already processed: known result
    P-->>C: Return stored result per contract, no new payment
```

A proper server must handle **concurrent requests with the same key**, **payload fingerprinting**, transactions/atomicity, failures between “reserve” and “commit,” retention periods, and completed/in-progress states.

Recording a key in cache only after the side effect happened **can be too late** if two requests run concurrently. Use an atomic/synchronized persistence mechanism per contract rather than a volatile in-memory map on a single replica.

### 7.4. Never promise “exactly-once” across all systems just from a header

An idempotency key helps **reduce duplicate execution of one logical operation**, yet the full chain—payment → event → webhook → downstream—has its own retries and failures. End-to-end reliability requires:

- Idempotent business operations / unique constraints.
- Transactional state management or outbox where fitting.
- Deduplication in consumers/downstreams.
- Reconciliation and status lookup after timeouts.
- Explicit key scoping: per-user / per-tenant / per-endpoint / operation fingerprint.

Never embed passwords, API tokens, or raw personal data in keys. An independent random UUID is cleaner than concatenating emails or card numbers into keys.

### 7.5. When an endpoint lacks idempotency support

Without a reliable key/contract, the client should:

1. Not automatically retry write operations when outcome is uncertain.
2. Check status via a business-identifier API if available.
3. Await server confirmation via response/webhook/reconciliation as appropriate.
4. Report “outcome uncertain” rather than falsely claiming failure.
5. Redesign APIs with idempotency support where needed before enabling retries.

In particular, **a 504 from a gateway after POST does not prove the origin failed to create the payment**.

## 8. Retry budget: capping attempts, time, and load

A retry policy needs **clear stopping conditions**. Limiting solely to “max 3 times” is sometimes insufficient because a single attempt may take long to time out, or cascading layers client → gateway → service can multiply requests dramatically.

### 8.1. Limits to define

| Limit | Meaning | Illustrative example |
|---|---|---|
| **Max attempts** | Total HTTP requests sent, **including the initial one** | 3 attempts = 1 initial + max 2 retries |
| **Max refresh attempts** | Number of new-credential acquisitions on auth failure | Max 1 time per logical GET |
| **Per-attempt timeout** | Wait limit per individual request | E.g., 4 seconds depending on API |
| **Overall deadline** | Total time limit for the entire logical operation | E.g., 10 seconds including backoff/refresh |
| **Retryable status/exception** | Classification of retryable failures | 429/503 for GET, selected transport errors conditionally |
| **Backoff** | Increasing delay between attempts | Exponential backoff |
| **Jitter** | Randomness added so clients do not retry simultaneously | Randomized delay |
| **Retry-After** | Server-requested wait duration/timestamp | Honor when valid, still bounded by deadline |
| **Concurrency cap** | Parallel retries/refreshes allowed | Prevent opening hundreds of new connections |
| **System-wide retry budget** | Ratio of retries to real requests | Prevent retry storms during major outages |

Numbers in the table are **not universal standards**; they are examples. Payment endpoints, static data GETs, and real-time systems have different needs.

### 8.2. Retry decision diagram

```mermaid
flowchart TD
    A["HTTP attempt completes or fails"] --> B{"HTTP status received?"}
    B -- "No" --> C["Classify transport and how far request was sent"]
    B -- "Yes" --> D{"Status / challenge?"}
    D -- "401" --> E{"Valid renewal flow, not yet refreshed, replay-safe?"}
    E -- "Yes" --> F["Fetch new credential and try once with cap"]
    E -- "No" --> G["Stop, report auth required / uncertain"]
    D -- "403/404/409/412" --> H["No blind retry; handle policy/contract"]
    D -- "429/503 or retryable error" --> I["Read Retry-After, backoff, and jitter"]
    D -- "2xx" --> J["Finish per response/contract"]
    D -- "Other" --> K["Classify per status and endpoint semantics"]
    C --> L{"Replay-safe, attempts/deadline remaining?"}
    I --> L
    L -- "No" --> M["Stop, preserve state / investigate"]
    L -- "Yes" --> N["Wait, resend per policy"]
    F --> O["New HTTP attempt"]
    N --> O
```

The diagram assumes full awareness of **method, body replayability, and idempotency contract**. No global retry policy is safe for all HTTP requests.

### 8.3. Exponential backoff and jitter

An illustrative formula:

```text
base = 200 milliseconds
cap  = 5000 milliseconds
attemptIndex = 0, 1, 2, ...

maximumDelay = min(cap, base * 2^attemptIndex)
actualDelay  = random(0, maximumDelay)  // full jitter
```

With full jitter, clients avoid retrying simultaneously on the exact same second. Still:

- Guard against integer overflow for large `attemptIndex`.
- When the server provides a valid `Retry-After`, never use jitter to **retry earlier than requested**.
- When the deadline is nearly exhausted, **skip the retry** instead of sleeping and sending an expired attempt.
- Never let client retries form an infinite loop on persistent 503s.
- Enforce shared **rate/concurrency limits**, because thousands of independently retrying clients can still generate massive load.

### 8.4. Retrying at multiple layers amplifies load

```text
SDK (3 attempts)
  -> Gateway (3 attempts)
     -> Microservice (3 attempts)

Worst-case chain: 3 × 3 × 3 = 27 downstream calls
for a single logical request at the SDK layer
```

Numbers illustrate multiplicative retry configs across layers, not defaults for every gateway. Decide **which layer owns retries** and propagate deadlines/budgets across services instead of letting every layer “self-heal” with multiple retries.

### 8.5. Circuit breakers and bulkheads

When upstreams fail continuously, relentless retries worsen outages. Complementary controls:

- **Circuit breaker:** temporarily pause sending requests to high-error-rate upstreams; probe again per policy.
- **Bulkhead/concurrency limit:** stop one slow downstream from exhausting all threads/connections.
- **Timeouts and cancellation:** abort requests exceeding deadlines without holding resources indefinitely.
- **Queues/backpressure:** stop accepting work beyond processing capacity.

These are **reliability** controls, not replacements for authentication/authorization or idempotency.

## 9. Retry-After: reading values properly from responses

The **`Retry-After`** header takes two main forms under HTTP semantics:

1. **`delay-seconds`:** non-negative integer, in seconds.
2. **`HTTP-date`:** HTTP-date timestamp until which the client should wait.

### 9.1. delay-seconds form

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

```

The client is advised not to retry before roughly 30 seconds. This **does not force** the client to retry; if the user canceled or the remaining deadline is under 30 seconds, **stopping** is appropriate.

### 9.2. HTTP-date form

```http
HTTP/1.1 503 Service Unavailable
Date: Sun, 29 Nov 2026 10:00:00 GMT
Retry-After: Sun, 29 Nov 2026 10:01:00 GMT
Content-Length: 0

```

This example uses hypothetical timestamps. The `Retry-After` value is an **HTTP-date**, not Unix milliseconds. Clients need a proper HTTP-date parser accounting for current time and clock skew per policy.

Never split on commas and parse part of a date; an HTTP-date contains commas like `Sun, ...`.

### 9.3. Retry-After also appears in redirects

`Retry-After` also has meaning on certain **3xx** responses, expressing the minimum wait duration before following the redirected request. Therefore, **never assume the header is used only in 429 and 503**; inspect status and context before acting.

### 9.4. What if the header is invalid or huge?

Clients can:

- Ignore invalid `Retry-After` per contract and fall back to default backoff.
- Enforce a fitting **cap**, or choose **not to retry** when wait time exceeds the deadline.
- Avoid scheduling infinite waits if a server emits values days/years ahead or unparseable strings.
- Never coerce negative numbers, floats, or arbitrary strings into `delay-seconds` via guesswork rounding.

Server-sent headers are untrusted inputs to handle carefully; **never hand over authority to stall the application indefinitely** due to an odd header value.

### 9.5. Retry-After differs from rate-limit headers

An API may supply extra headers like remaining quota, reset time, or rate-limit policies. Their meanings/syntaxes depend on standards/profiles/providers and never replace HTTP status codes.

For instance, `429` with `Retry-After: 30` differs from `401 invalid_token`: **fetching a new token does not necessarily restore quota**, and waiting 30 seconds will not make a wrong-audience token valid.

## 10. Proactive refresh and reactive refresh after 401

These are two complementary strategies, both requiring strict bounds.

### 10.1. Proactive refresh: before expiration

A client knowing token lifetime from the token endpoint can refresh early to reduce 401s:

```text
T0: token issued, expires_in=900
T1: client computes renewal threshold with safety margin
T2: client requests new token via authorized flow
T3: replace active token after successful response
T4: new HTTP requests use the new token
```

Pros: fewer requests hit 401. Cons: extra load on the issuer and requires handling refresh token expiry, clock skew, and concurrency.

### 10.2. Reactive refresh: only upon 401

The client sends a request, receives 401, and **if** a valid refresh flow exists:

1. Confirm this is a **resource API 401**, not a token endpoint error or CORS failure.
2. Confirm the request sent an **access token** issued for the exact API.
3. Check whether refresh was already attempted for this logical operation.
4. Call the **authorization server/token endpoint**—never send the refresh token to the resource API.
5. If a valid new token arrives, **re-evaluate whether the request is safe to replay**.
6. Retry **at most a small bounded number of times** within deadline/budget.
7. If still 401, **stop** rather than looping refresh → 401.

Reactive refresh is inappropriate when the API continuously returns 401 due to client issuer misconfiguration or sending OIDC ID tokens instead of access tokens.

### 10.3. Refresh tokens are special credentials

A refresh token, when issued by an OAuth flow, belongs at the **token endpoint** and must never be sent in:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

Resource APIs must validate token purpose/audience to reject misused tokens. Refresh tokens are highly sensitive because they can mint new access tokens; protect storage, rotation, expiration, and revocation per issuer rules.

### 10.4. Example refresh token request

Form-urlencoded example at the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=orders-client
```

This is an **illustrative** request, not full client authentication. **Confidential clients** may also require authentication per contract (such as an issuer-supported client authentication method). Never embed `client_secret` in public browser bundles.

A successful response may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<NEW_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<ROTATED_REFRESH_TOKEN>"
}
```

The token response may **issue a new refresh token** depending on policy. Clients must handle rotation and replacing the old refresh token per protocol; never assume every refresh always includes `refresh_token` or always rotates it.

### 10.5. Failed refresh

The authorization server may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

`invalid_grant` at the token endpoint can reflect an expired, revoked, invalid, or mismatched client/grant refresh token. It is **not** a resource server Bearer `invalid_token`.

Once the refresh credential is no longer valid, clients normally must **halt automatic refreshes**, clear or isolate token state per policy, and require user reauthentication or service credential intervention via permitted flows.

### 10.6. Token refresh does not automatically elevate permissions

If a user lacks `orders:write` and Orders API returns `403 insufficient_scope`, an ordinary refresh token exchange **cannot escalate permissions beyond what the issuer granted**. Separate authorization/consent or permission-granting processes may be required.

Never refresh to bypass 403, and never replay the same request against other endpoints hoping to find one with weaker permission checks.

## 11. Refresh storms and single-flight coordination

An app has 100 concurrent requests receive `401` with an old token. If **every request** calls `POST /token`, the authorization server can be overwhelmed; worse, under **refresh token rotation**, concurrent calls may **reuse a rotated refresh token**, triggering reuse detection and terminating the session.

### 11.1. The single-flight idea

```mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant TM as Token Manager
    participant AS as Authorization Server
    R1->>TM: Old token T hit 401
    R2->>TM: Old token T hit 401
    Note over TM: One refresh in flight for this credential identity
    TM->>AS: POST /token (once)
    AS-->>TM: Token T2 (with rotation if applicable)
    TM-->>R1: T2
    TM-->>R2: T2
    Note over R1,R2: Each request independently decides if retry is safe
```

**Single-flight** means multiple callers needing a refresh for the same credential **share one refresh operation**. This is an implementation pattern, not a built-in guarantee of every HTTP client.

### 11.2. Coordination boundaries

Coordinating refreshes requires considering:

- **Per-principal/client/token family:** never share Alice's token with Bob.
- **Process/thread:** requests within one JVM can share an in-flight future.
- **Multi-instance:** may require distributed coordination or compare-and-swap storage depending on architecture.
- **Refresh token rotation:** update token state **atomically**, avoiding parallel refreshes with stale tokens.
- **Failure:** if refresh fails, all waiting callers receive the failure cleanly without each spawning new infinite retries.
- **Cancellation:** one user-canceled HTTP request should not necessarily abort a shared refresh needed by other active requests; lifecycle must be designed cleanly.

### 11.3. Never equate single-flight refresh with request retry

One successful refresh **does not prove all 100 requests are safe to replay**. Each request must independently check method, body, idempotency key, deadline, and prior send state.

For example, a GET may safely retry within limits after refresh. A payment POST that lost its response **must not blindly replay** merely because the token manager obtained a new access token.

### 11.4. Preventing “logged out yet stale request revives the session”

If a user logs out while an in-flight refresh is running, check **session/token generation** before persisting the new token. Otherwise, a late refresh response could re-store credentials after logout.

A design can attach a **generation/version** to the token store; refresh results commit only if the session/principal remains valid and generation matches. Never treat a “successful” refresh response as permission to resurrect a revoked session.

## 12. General algorithm: classify error first, replay second

Below is **pseudocode** for a client calling a resource API capable of refreshing OAuth access tokens. Not every credential type supports `refreshAccessToken()`.

```text
executeWithLimitedRetry(requestSpec, tokenContext, policy):
    require requestSpec.endpoint belongs to approved resource origins
    require requestSpec.method/body/idempotency recognized by policy

    attempts = 0
    refreshAttempts = 0
    overallDeadline = start + policy.maxDuration
    tokenUsed = tokenContext.currentAccessToken()

    while attempts < policy.maxAttempts:
        if deadline exceeded or user cancelled:
            return stopped("deadline/cancelled")

        attempts += 1
        attemptRequest = rebuildRequestWithTokenAndStableOperationKey(
            requestSpec, tokenUsed)

        outcome = sendAttempt(attemptRequest, policy.perAttemptTimeout)
        releaseOrCloseResponseResources(outcome)

        if outcome.hasHttpResponse:
            status = outcome.status

            if status is 2xx:
                return successResponse(outcome)

            if status == 401
                    and requestSpec.usesOAuthAccessToken
                    and policy.allowsAuthenticationRetry
                    and refreshAttempts == 0
                    and isReplaySafe(requestSpec, outcome):
                refreshAttempts += 1
                tokenUsed = coordinatedRefreshOrNewerToken(tokenContext)
                if tokenUsed unavailable:
                    return authenticationRequired
                continue

            if status == 403 or status == 404
                    or status == 409 or status == 412:
                return responseWithoutBlindRetry(outcome)

            if status is retryable under contract
                    and isReplaySafe(requestSpec, outcome):
                delay = honorRetryAfterOrBackoff(outcome, attempts)
                if no budget/deadline for delay:
                    return stoppedWithLastResponse
                wait(delay) unless cancelled
                continue

            return response(outcome)

        else:
            # Timeout/TLS/DNS may give no HTTP status.
            if not isReplaySafeAfterTransportUncertainty(requestSpec):
                return outcomeUncertain
            if no retry budget:
                return transportError
            wait(boundedBackoffWithJitter())
            continue

    return exhaustedAttempts
```

These functions require an **API contract**, never guessing replayability from status alone. Specifically, when a side-effecting `POST` receives no response, a new token is **not** sufficient justification to replay.

### 12.1. Separate the two counters

Suppose policy is:

```text
maxAttempts = 3             # includes initial attempt
maxAuthenticationRefresh = 1
retryableStatuses = 429, 503  # applies to GET per contract
overallDeadline = 10s
```

If attempt 1 gets `401`, refreshes once, and attempt 2 gets `503`, attempt 3 may run after backoff if deadline allows and GET is safe. **Do not trigger another refresh cycle** if attempt 3 returns 401 again.

### 12.2. Why separate request specs from attempts?

A logical request should retain details invariant across retries:

- Method, permitted URI, body or body-rebuilding strategy.
- Content-Type/Accept and request conditions.
- **Stable idempotency key** for the same business operation.
- Correlation ID for monitoring per contract.
- Overall deadline, used attempt/refresh counts.
- Expected principal/tenant/audience.

If on every attempt the client generates **a new idempotency key**, it turns a retry into a **new operation**. If a refresh switches principal/tenant, the request may no longer belong to the same logical operation either.

### 12.3. Avoid retrying a partially processed response blindly

An HTTP response might return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20000

<JSON_BODY_DA_NHAN_MOT_PHAN>
```

and then drop the connection. The client received status 200 yet an **incomplete body**. For GET, bounded retries to retrieve the full representation may make sense per cache/ETag policy. For event-streaming GETs or side-effecting endpoints, never assume restarting cannot duplicate work.

For `POST`, a truncated response body **does not prove the operation failed to commit**. Idempotency/reconciliation remains required.

### 12.4. What if replayability cannot be determined?

**Do not auto-retry by default.** Surface an uncertain status and let the caller or business workflow decide, especially for payments, transfers, order creation, and outbound emails.

## 13. Java 11+: retrying at most one GET after acquiring a new access token

The example below uses **`java.net.http.HttpClient`** to send a **GET** with a Bearer token, read status 401, and—when **explicitly enabled by config** and given a **new token supplied via a valid external mechanism**—retry **exactly once**.

This is deliberate: the lesson does not send refresh tokens to resource APIs, hard-code client secrets, or mock a full OAuth provider.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class LimitedBearerGetRetry {
    private static final URI ORDERS_API =
            URI.create("https://api.example.test/v1/orders/812");

    private static HttpRequest buildGet(String accessToken) {
        return HttpRequest.newBuilder()
                .uri(ORDERS_API)
                .timeout(Duration.ofSeconds(8))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();
    }

    private static HttpResponse<Void> sendGet(
            HttpClient client, String accessToken)
            throws IOException, InterruptedException {
        return client.send(
                buildGet(accessToken),
                HttpResponse.BodyHandlers.discarding());
    }

    public static void main(String[] args) {
        String firstToken = System.getenv("ACCESS_TOKEN");
        if (firstToken == null || firstToken.isBlank()) {
            System.err.println("Missing test ACCESS_TOKEN.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        try {
            // One initial GET request.
            HttpResponse<Void> first = sendGet(client, firstToken);
            System.out.println("Attempt 1 HTTP: " + first.statusCode());

            if (first.statusCode() != 401) {
                printMeaning(first.statusCode());
                return;
            }

            List<String> challenges = first.headers()
                    .allValues("WWW-Authenticate");
            System.out.println("401; challenge header count: "
                    + challenges.size());

            // Operational flag allowing simulation of one retry.
            // Enable only when endpoint contract confirms Bearer and
            // an authorized token system supplies the new token.
            boolean allowOneRetry = "true".equalsIgnoreCase(
                    System.getenv("ALLOW_ONE_AUTH_RETRY"));
            String renewedToken = System.getenv("RENEWED_ACCESS_TOKEN");

            if (!allowOneRetry
                    || renewedToken == null
                    || renewedToken.isBlank()
                    || renewedToken.equals(firstToken)) {
                System.out.println(
                        "Stopping: no new token or retry not permitted.");
                return;
            }

            // GET is safe/idempotent per HTTP semantics; never copy
            // Authorization across cross-origin redirects.
            HttpResponse<Void> second = sendGet(client, renewedToken);
            System.out.println("Attempt 2 HTTP: " + second.statusCode());
            printMeaning(second.statusCode());

            // No attempt 3; no infinite refreshing.
        } catch (IOException e) {
            System.err.println("Network/I-O error; status may be absent: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted; stopping retries.");
        }
    }

    private static void printMeaning(int status) {
        if (status == 401) {
            System.out.println("Credential still rejected.");
        } else if (status == 403) {
            System.out.println("Principal/token lacks sufficient permission.");
        } else if (status == 404) {
            System.out.println("Resource absent or masked.");
        } else if (status == 429 || status == 503) {
            System.out.println("Rate limit/unavailable; backoff policy needed.");
        } else if (status >= 300 && status < 400) {
            System.out.println("Redirect; inspect Location first.");
        } else if (status >= 200 && status < 300) {
            System.out.println("HTTP success.");
        } else {
            System.out.println("Handle per API contract.");
        }
    }
}
```

### 13.1. What makes this example's boundaries explicit?

1. Illustrates **GET** only—never resends side-effecting payment POST/PATCH.
2. Uses an **`ALLOW_ONE_AUTH_RETRY`** flag, disabled by default.
3. Requires a **new token distinct from the old token**, supplied externally via proper flow.
4. **One single retry** after HTTP 401; terminates after the second attempt even if still 401.
5. `Redirect.NEVER`: lets code inspect 3xx responses instead of auto-forwarding credentials.
6. `BodyHandlers.discarding()` consumes and drops finite bodies; avoids leaving unclosed streams.
7. Prints no raw credentials to console, never disables TLS validation.
8. Separates `IOException`/`InterruptedException` from HTTP 401/403 statuses.

**Limitations:** this example **does not implement refresh tokens**, shared single-flight refresh, overall multi-attempt deadlines, or backoff for 429/503. Production clients must add those components per contract and library; never treat this as a general-purpose SDK.

### 13.2. Why not parse Bearer challenges by splitting on commas?

```http
WWW-Authenticate: Bearer realm="orders", error="invalid_token", error_description="Expired"
```

This is a single challenge with multiple auth-params. HTTP authentication can include **multiple challenges** and quoted strings. Hence the code only checks status and prints **the count of challenge headers** for diagnostics; if branching on `error`, use a **parser compliant with HTTP authentication grammar**, never `split(",")`.

### 13.3. If response bodies are needed for diagnostics

A 401/403 response may return `application/problem+json`. In Java, `BodyHandlers.ofString()` can be used for **small, bounded bodies**, checking `Content-Type`, parsing JSON per contract, and reading `type`/`status`/`code`.

However, `status` in Problem Details is **advisory** and must never override actual HTTP status. Never log raw bodies containing sensitive info. With streaming body handlers, **close/consume or cancel streams** across every error branch.

## 14. JavaScript fetch: retrying GET with coordinated refresh

The JavaScript snippet below focuses on **two separate responsibilities**: coordinating a single new-token call and **replaying only GET** exactly once if the token changed. Real clients must supply a refresh function compliant with OAuth/BFF contracts and keep tokens secure.

### 14.1. Single-flight in a JavaScript execution context

```javascript
function createRefreshCoordinator(refreshAccessToken) {
  let inFlight = null;

  return async function refreshOnce() {
    if (inFlight === null) {
      inFlight = Promise.resolve()
        .then(() => refreshAccessToken())
        .finally(() => {
          inFlight = null;
        });
    }
    return inFlight;
  };
}
```

If 20 concurrent requests call `refreshOnce()` in the same execution context, they share **one Promise** instead of calling the token endpoint 20 times. Still:

- This is **not** a distributed lock across browser tabs, workers, or backend replicas.
- Key by **principal/client/token family** when managing multiple sessions.
- `refreshAccessToken()` must enforce rotation/expiry and protect credentials.
- When refresh fails, the app must stop/re-login per contract; never loop infinitely.

### 14.2. Sending GET at most twice

```javascript
async function getOrderWithOneAuthRetry({
  orderId,
  readCurrentAccessToken,
  refreshOnce
}) {
  const url = "/v1/orders/" + encodeURIComponent(orderId);

  const send = (accessToken) => fetch(url, {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json, application/problem+json"
    },
    redirect: "error"
  });

  const tokenUsed = await readCurrentAccessToken();
  let response = await send(tokenUsed); // Attempt 1

  if (response.status === 401) {
    // Release body before discarding attempt 1 response.
    if (response.body) await response.body.cancel();

    // If another request already refreshed, use that newer token.
    const current = await readCurrentAccessToken();
    const newToken = current !== tokenUsed
      ? current
      : await refreshOnce();

    if (!newToken || newToken === tokenUsed) {
      throw new Error("Could not obtain a valid new access token");
    }
    response = await send(newToken);  // Attempt 2: GET only
  }

  if (response.status === 401) {
    throw new Error("Authentication still failing; stopping retry");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permission for this order");
  }
  if (response.status === 404) {
    throw new Error("Order not found or inaccessible");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    throw new Error("Body is not JSON per contract");
  }
  return await response.json();
}
```

This example fits only when the **GET endpoint uses Bearer tokens and permits reactive refresh upon 401 per contract**. If 401 stems from wrong audience/issuer, continuous refreshing is futile; the code tries once, though production adds challenge classification, cancellation, timeouts, and telemetry.

**With `fetch`, HTTP 401/403 normally resolves a `Response` rather than rejecting the Promise.** DNS/TLS/network/CORS/blocked redirects can reject `fetch` leaving the script **unable to read any HTTP status**. Never confuse a fetch rejection with a confirmed 401.

### 14.3. Do not use this function for payment POSTs

The function above intentionally uses `method: "GET"`. Never swap in `POST` with a payment body while keeping the same retry branch unless the API explicitly supports **clear idempotency/replay semantics**, and the client can rebuild the body and verify whether the prior request ran.

To retry POST, design a **logical operation key**, preserve a stable idempotency key, and integrate status lookup/reconciliation per contract. **Token refresh and operation deduplication are two separate mechanisms.**

### 14.4. Browser CORS and WWW-Authenticate

When a frontend calls a cross-origin API, JavaScript cannot read `WWW-Authenticate` unless the response has CORS policies and:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Do not build refresh logic relying on a header the browser **does not expose**. CORS preflight is a browser cross-origin check; it **does not authenticate users** or grant permissions on orders.

## 15. Caching, gateways, redirects, browsers, and response boundaries

An active vs. expired credential may not be the only cause of failure. **HTTP intermediaries** can emit/cache responses, redirect requests, or alter representations received by the client.

### 15.1. Gateways can emit 401 before the app sees the request

```text
Client
   |
   v
CDN / WAF / API Gateway
   |--- 401 invalid_token from gateway token verification
   |--- 403 from WAF/IP/network/security policy
   |--- 429 from quota/rate limiting
   |--- 503/504 from upstream unavailable/timeout
   v
Orders API / Resource Server
   |--- 401 when credential is rejected
   |--- 403/404 when lacking object permission
   v
Database / Policy Engine
```

**The same status can come from different layers.** If the client gets 401 while the Java controller has no access log, the gateway may have blocked it earlier. Diagnose via request IDs/traces and per-hop logs rather than assuming “origin JWT expired.”

A Bearer-verifying gateway must:

- Validate the exact issuer/audience/token purpose.
- Strip or overwrite client-supplied trusted identity headers.
- Forward principal/claims across a protected trust boundary.
- Never treat passing the gateway as sufficient to skip object-level authorization at the origin.
- Never log raw bearer tokens.

### 15.2. Caching a private response causes confusing failures

A response tied to user credentials should set appropriate cache policies:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
```

`no-store` prevents unwanted caching of sensitive error responses; not every HTTP `401` strictly mandates this directive. Yet if a proxy is configured to **cache errors by URL** without accounting for authentication/cache keys, clients can keep receiving a **stale 401** even after sending a new token.

For requests carrying `Authorization`, **RFC 9111** specifies shared-cache restrictions and conditions permitting reuse. Never assume “with Authorization, CDNs are always safe” or “adding `Vary: Authorization` suffices.”

For session cookies/custom API key headers, never trust that they trigger identical rules to `Authorization`. Design explicit cache controls, isolation keys, and invalidation.

### 15.3. Expiry and 304 Not Modified

A client holds a cached order and sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v4"

```

A `304 Not Modified` **has no response content** and is not an authorization token. If an access token expired/was revoked or the principal lost permission, **never let a matching ETag bypass authentication/authorization** to serve private cached bodies to the wrong party.

Credential expiry, response freshness, and resource validators **are three distinct conditions**.

### 15.4. Redirects can lose or leak credentials

Suppose a client sends GET with an access token:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The target `other.example.test` is a **different origin**. Never forward bearer tokens/API keys to a new host just because `Location` appeared. Some HTTP clients strip Authorization across origins, yet sensitive apps must verify library/policy behavior.

For `POST`:

- `301`/`302` can trigger method changes in some clients for historical reasons.
- `303` directs clients to a retrieval request, usually GET.
- `307`/`308` preserve method/body per semantics.

Never automatically replay a **refresh token request** or payment POST across an untrusted redirect. In SDKs, **disabling auto-redirect** to inspect each hop and evaluate origin/scheme/method/body is safe practice.

### 15.5. Redirecting to a login page differs from 401

A cookie-based app may use:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

for unauthenticated browser navigation. If an SDK auto-follows it, it may end up with a **200 HTML login page**. That does not mean the business API returned valid JSON. Clients must inspect the **redirect chain and Content-Type**, rather than parsing JSON blindly on 200.

If a POST was sent before a login redirect, **never auto-replay the old payload after user re-login** unless proper replay/idempotency exists. Re-logging in does not prove the prior POST did not execute.

### 15.6. Content negotiation does not alter authentication

Client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>
Accept: application/json
Accept-Language: vi

```

The server still returns `401`, not `200`, even though `Accept` asked for JSON. Error bodies may be:

- `application/problem+json` per RFC 9457.
- Custom API JSON.
- Gateway/WAF-generated HTML.
- Empty body.

`Accept`/`Accept-Language` only affect representations per contract; **they do not renew tokens or elevate permissions**. Clients must read **actual received status + Content-Type** before parsing, rather than treating the English word “expired” in body text as an invariant protocol field.

### 15.7. Browser CORS/preflight and expired tokens

If a browser wants to send:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <TOKEN>

```

a CORS preflight typically precedes it:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Preflight **is not an authenticated GET**. A gateway requiring Bearer tokens on every OPTIONS can block preflight, leaving JavaScript with a CORS error **before the actual GET is ever sent**.

A proper preflight response might look like:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

Even when preflight succeeds, the actual GET still requires a valid token and order permissions. **CORS is not authorization**, since cURL and server-side clients are unaffected by browser CORS policies.

### 15.8. Fetch may fail to read 401 even when the gateway returned it

If a gateway emits 401 yet **lacks `Access-Control-Allow-Origin`** for an allowed origin, the browser hides status/body from JS. The frontend sees `TypeError: Failed to fetch` instead of `response.status === 401`.

Do not trigger token refresh on every CORS/network error. Inspect CORS headers **on error responses too**, gateway logs, and request IDs.

### 15.9. Session cookies and CSRF when resending requests

Session cookies can be auto-attached by browsers per domain/path/SameSite/credentials mode. For cookie-authenticated write requests, apply CSRF controls like tokens and Origin checks per design.

`HttpOnly` stops scripts from reading cookies directly via `document.cookie`, yet **does not stop browsers from attaching cookies automatically**. `SameSite` mitigates some cross-site requests yet does not replace all CSRF protections.

If a session expired, the user re-logs in, and the client replays an earlier POST, ensure no unintended duplicate side effects happen. Both session security and idempotency must hold.

### 15.10. HTTP/1.1, HTTP/2, and HTTP/3 do not change retry semantics

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Bearer credential | `Authorization: Bearer ...` | `authorization: Bearer ...` in header block | Same semantics over QUIC |
| 401/403 status | Status line, e.g., `HTTP/1.1 401 Unauthorized` | `:status: 401` / `:status: 403` | `:status: 401` / `:status: 403` |
| Body framing | Content-Length/chunked/close per case | DATA frames/stream completion | QUIC stream completion |
| Retry after timeout | Depends on method/idempotency/send state | **Still** requires operation check, stream reset check | **Still** requires operation and replay-risk check |
| Can a request be processed even if client lost response? | Yes | Yes | Yes |

HTTP/2/3 omits HTTP/1.1 reason phrases on the wire. Running HTTP/3 over QUIC does not make a response-less POST safe to automatically replay.

### 15.11. Early data and replay risk

TLS early data (0-RTT) can be replayed under certain conditions; status **`425 Too Early`** lets a server indicate it refuses requests risking replay in early data.

For side-effecting requests, clients and servers must obey 0-RTT/early-data protocol policies. Never resolve 425 by **blindly resending the exact POST across connections**; retries, if suitable, must avoid early-data replay risks and honor idempotency contracts.

## 16. Credential security and retry telemetry

### 16.1. What must never be logged

Never log verbatim:

```http
Authorization: Bearer <ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
X-API-Key: <API_KEY>
Proxy-Authorization: Basic <PROXY_CREDENTIAL>
```

or `POST /token` bodies holding refresh tokens/client secrets. Access tokens and refresh tokens are **bearer credentials reusable** while valid; retry loops can repeat secrets endlessly across logs/traces.

Useful yet less sensitive audit fields:

```text
requestId=...
logicalOperationId=...
attempt=2
maxAttempts=3
retryReason=HTTP_401
refreshAttemptCount=1
status=401
issuerId=trusted-issuer
resourceRoute=/v1/orders/{id}
principalId=internal-safe-id (per policy)
durationMs=...
```

Never log raw Authorization, Cookie, API keys, refresh tokens, OAuth codes, `code_verifier`, passwords, or ID tokens. When logs include principal/tenant IDs, control access and retention.

### 16.2. Keep tokens scoped to the right origin/audience

An Orders API token must never be sent to:

- A Payment API with a different audience.
- An unverified host in a redirect.
- A forward proxy merely asking for `Proxy-Authorization`.
- Log/analytics collection endpoints.

Never disable TLS certificate/hostname verification to “fix” a 401 error. TLS errors belong at the transport layer, never solved by weakening security.

### 16.3. Retry amplification is a security and stability risk

An attacker can intentionally trigger 401/429/503 responses to force clients into repeated retries, consuming resources and leaking extra request metadata. Capping attempts, overall deadlines, retry budgets, concurrency limits, and backoff reduces this risk.

For credential refreshes, apply rate limiting/monitoring at the authorization server, enforce token rotation, and prevent replay. Never let unauthenticated callers drive infinite refresh requests.

### 16.4. Never turn 401 into “log in with a stronger account”

If a service receives 403 or 401, a fallback like:

```text
try user token
if forbidden: retry with global admin token
```

is a **dangerous authorization bypass** unless governed by an explicit, fully audited, strictly scoped delegation/impersonation policy. Never use admin tokens to mask missing user permissions.

### 16.5. Never store refresh tokens arbitrarily in browsers

Web apps must choose credential storage based on threat models: BFF/session cookies, fitting browser flows, in-memory tokens, or other controlled designs. **`localStorage` does not protect secrets against same-origin XSS scripts.** HttpOnly cookies restrict JS reading, yet cookie sessions require CSRF/session protections.

No single storage option fits every product; focus on limiting who can read tokens, shortening lifetimes, and enabling revocation.

## 17. cURL practice: observing errors without accidentally replaying writes

`example.test` URLs are **placeholders**. Test against sandbox APIs/authorized accounts, and never run payment POSTs against production data to “test retries.”

### 17.1. Observing 401 without a token

```bash
curl --http1.1 -i \
  https://api.example.test/v1/orders/812
```

Expectation depends on contract: protected resources can return `401` and `WWW-Authenticate: Bearer realm="orders"`. This is a **GET** request with no credential—not an expired token.

### 17.2. Sending a test token

```bash
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812
```

Reading status and challenge:

- `200`: GET succeeded at HTTP level per contract.
- `401 invalid_token`: token rejected; expiration is only **one possibility**.
- `403 insufficient_scope`: token may be valid yet lacks permission.
- `404`: object absent or masked.
- `429`: quota/rate limit.
- cURL/TLS/DNS error: may lack any response status.

### 17.3. Checking status without printing personal data

```bash
curl --http1.1 -sS \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-o /dev/null` discards received content; **it is not the HEAD method**. On connection failures, cURL write-out may print `HTTP=000`, yet `000` **is not a server-sent HTTP status code**. Inspect cURL's exit code and connection error.

### 17.4. HEAD has no response body

```bash
curl --http1.1 -I \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

`-I` sends **HEAD**. The server may return `401`/`403` per permissions, yet there is **no response content** because the method is HEAD. Never retry simply because no JSON body appeared.

### 17.5. Bounded GET retries in curl

Illustrative example for **GET only**:

```bash
curl --http1.1 -sS -i \
  --retry 2 \
  --retry-delay 2 \
  --retry-max-time 15 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

**Warning:** cURL's `--retry` flags follow cURL's own policy for **supported transient errors** (version-dependent); **they do not fetch a fresh OAuth token after every HTTP 401**. Timing/retry flags **do not replace** business-operation retry budgets.

Never blindly apply this command to **payment POSTs**. Check your cURL version and API contract before enabling auto-retry; the client must know whether the operation is protected by an idempotency key.

### 17.6. Idempotency key for POST only when supported by the API

```bash
# Run once in a sandbox supporting Idempotency-Key.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "sandbox-payment-uuid-example"' \
  --data '{"orderId":812,"amount":250000,"currency":"VND"}' \
  https://api.example.test/v1/payments
```

This is an **HTTP structure illustration**, not advice to hard-code a fixed key for real payments. Generate a unique, unpredictable key per policy for each new operation; **keep the key and payload consistent when retrying the same logical operation**.

Never enable `--retry-all-errors` on this request; every retry must be evaluated against the API contract and the possibility the prior attempt already ran.

### 17.7. Inspecting redirects without forwarding tokens

```bash
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/legacy-orders/812
```

If receiving `301`/`302`/`307`/`308` with `Location`, verify **host/scheme/port** before following. Never add `-L` merely to reach 200 and inadvertently send requests to an out-of-scope origin.

### 17.8. Never share raw traces/logs containing credentials

`curl -v` and traces can contain `Authorization`, `Cookie`, tokens, or query strings. Use only when strictly necessary, **redact secrets** before sharing, and never use `-k`/`--insecure` to disable TLS certificate verification.

`$ACCESS_TOKEN` and `/dev/null` follow Unix shell syntax; on PowerShell use `$env:ACCESS_TOKEN` and the corresponding null device path. Environment variables and command arguments can still appear in process diagnostics depending on the OS; use proper secret management in production.

## 18. Matrix for testing retries and expiration

Do not test only “when token expires, fetch a new one.” Test **counts, timing, concurrency, statuses, side effects, cancellation, caching, and transport uncertainty**.

| Test case | Expected behavior |
|---|---|
| No token on protected GET | 401 + challenge per HTTP auth contract |
| Expired token gets 401 `invalid_token` | May refresh per flow, **at most configured limit** |
| Wrong-audience access token | Stop/investigate config; no infinite refresh |
| Revoked refresh token | Token endpoint may return `invalid_grant`; halt refresh loop |
| Valid token lacking scope | 403; do not refresh just to elevate permissions |
| Valid token, different tenant | 403/404; object inaccessible |
| Unexpired token, user disabled | Never rely blindly on `exp`; policy blocks access |
| Cookie still in browser, server session expired | Reauthenticate per contract; no arbitrary POST replay |
| Rotated API key | Old key stops working per rollout policy |
| GET hits 429 with valid `Retry-After` | Wait within cap, honor deadline, never swap identity |
| GET hits 503 then succeeds | Backoff/jitter with bounded attempt count |
| HTTP-date `Retry-After` | Parse timestamp accurately; do not mis-split on commas |
| `Retry-After` exceeds remaining deadline | Abort retry; do not block operation indefinitely |
| 100 GETs with same token get 401 | Single-flight refresh, bounded replay |
| Refresh token rotation across workers | Never reuse stale refresh token concurrently |
| Logout occurs mid-refresh | Late refresh does not resurrect logged-out session |
| GET response truncated mid-body | Handle incomplete representation; retry if safe |
| Payment POST times out after send | Do not create a second payment; use idempotency/reconciliation |
| Retry POST with same idempotency key/payload | No duplicate side effect per contract |
| Retry POST with same key, different body | Rejected/handled cleanly per contract without mixing operations |
| Two concurrent POSTs with same idempotency key | Server atomic dedup, never two payments |
| 504 after POST committed | Client must not mark “unpaid” solely due to 504 |
| Gateway 401, origin sees no request | Layered request ID/trace, do not blame origin bug |
| WAF 403, valid token | Do not auto-refresh token; inspect policy |
| Cross-origin redirect after Authorization | Never forward token/key to new origin |
| Browser preflight 401/CORS | Real GET may not have run; do not auto-refresh user token |
| Shared cache returns stale 401 after new token | Detect misconfigured cache key/policy |
| Conditional GET ETag matches, expired token | Never use 304 to bypass authentication |
| TLS certificate error before headers | No HTTP status; never disable TLS verification |
| HEAD receives bodyless 401 | Client does not parse nonexistent body |
| Client canceled during backoff | Stop waiting; send no further attempt |
| Overall deadline expired | Stop; never let lower layers keep retrying infinitely |

### 18.1. Testing the refresh limit

Example:

```text
Attempt 1 -> HTTP 401 invalid_token
Refresh access token -> SUCCESS
Attempt 2 -> HTTP 401 invalid_token
Expected:
  no Attempt 3
  no Refresh 2
  surface authentication failure
```

Retry policies cover more cases, yet testing this prevents **infinite loops** under misconfigured issuers/audiences.

### 18.2. Testing budgets across mixed statuses

```text
Configured:
  maxAttempts=3
  maxAuthRefresh=1

Attempt 1 -> 401
Refresh -> new token
Attempt 2 -> 503 Retry-After: 2
Wait if deadline allows
Attempt 3 -> 503
Expected:
  stop (maxAttempts reached)
```

Clients must never reset `maxAttempts` after a token refresh or a `503` response.

### 18.3. Testing dropped connections before response arrives

A test can control a test server:

```text
Client -> POST create payment + Idempotency-Key K
Server -> commit payment K
Test network -> drop response before client receives HTTP status
Client -> retry POST with same K (if API contract allows)
Expected -> 1 business payment, known result after reconciliation
```

Successful tests check more than the retry's status code. Verify **database/events/outbox/downstreams have no duplicate side effects**.

### 18.4. Testing multi-hop errors

When a gateway retries upstream:

```text
Logical request from SDK: 1
SDK attempts: 2
Gateway upstream attempts per SDK attempt: 3
Total origin attempts could reach: 6
```

Verify **which layer owns retries**, overall deadlines/traces, and idempotency protection; if a gateway retries POSTs without policy, even a single SDK request can cause duplicate operations.

### 18.5. Testing client body replayability

For HTTP clients streaming bodies from files/input streams:

- Did the first attempt consume the stream?
- Can a fresh stream be opened to replay the exact same body?
- Do `Content-Length`/`Transfer-Encoding` stay valid on the new attempt?
- Does a signed/HMAC request need timestamp/nonce regeneration per protocol?
- With idempotency keys, does the operation fingerprint remain consistent?

Never confuse “method is retryable” with “body publisher is permitted and able to replay.”

## 19. Scenario exercises

### A — GET expired access token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_TOKEN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

**Question:** Can the client acquire a new access token and retry GET? Should it loop infinitely if the fresh GET still gets 401?

### B — Expired or wrong audience?

```text
JWT has future exp and valid signature.
aud = payments-api.
Client sends token to orders-api and gets 401 invalid_token.
```

**Question:** Is this necessarily an expiration error? Will repeated refreshes with the same old audience help?

### C — Insufficient Bearer scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Question:** Should the client handle this like `401 expired token` or insufficient permission?

### D — Cookie remains yet server session expired

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID_STALE>

```

**Question:** Does the browser still sending the cookie prove the user's session is active?

### E — Cookie cleared yet server did not revoke

```text
Browser logs out and clears cookie.
Session ID copied prior to logout remains valid in session store.
```

**Question:** Is logout complete from a security perspective?

### F — Expired API key

```text
Service uses X-API-Key for Reports API.
Key expires in the registry.
Service calls POST /token passing the key as refresh_token.
```

**Question:** Why is this approach incorrect by default?

### G — Refresh token rotation

```text
100 requests with same access token T receive 401.
Every request calls refresh endpoint with same refresh token R.
AS rotates R after the first request.
```

**Question:** What is the risk? Which pattern coordinates this?

### H — Single-flight and payment request

```text
Token manager refreshes token T2 successfully.
A prior GET and a payment POST both failed with network errors.
The system automatically replays both.
```

**Question:** Does token T2 make retrying the payment POST safe?

### I — HTTP 429 with Retry-After

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 45
Content-Length: 0

```

**Question:** Should you swap tokens to call again immediately? Must the client hold the request waiting 45 seconds even if the user canceled?

### J — HTTP-date Retry-After

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sun, 29 Nov 2026 10:01:00 GMT
Content-Length: 0

```

**Question:** Why is `split(",")` an improper parser here? What if only 5 seconds remain in the deadline while the retry date is far in the future?

### K — Retries across three layers

```text
SDK retries up to 3 attempts.
Gateway retries up to 3 attempts per inbound request.
Downstream HTTP client retries up to 3 attempts.
```

**Question:** What can the worst-case downstream call count reach? How should this be handled?

### L — PUT repeated twice, ETag changed

```text
PUT /prefs with If-Match: "v7" succeeds.
Client loses response and replays same request.
Server returns 412 because version is now "v8".
```

**Question:** Why doesn't the second attempt's 412 prove the first failed? Does idempotent PUT mean responses are always identical?

### M — Second DELETE returns 404

```text
DELETE /items/42 -> 204
DELETE /items/42 -> 404
```

**Question:** Does this necessarily contradict DELETE's idempotency?

### N — Payment POST loses response

```text
Client POST /payments with valid token.
Origin commits payment.
Gateway times out and returns 504.
Client fetches a new access token and POSTs again.
```

**Question:** What risk occurs? Which mechanism is needed for safe retries?

### O — Changing Idempotency-Key on every retry

```text
POST payment attempt 1: Idempotency-Key K1.
POST payment attempt 2: Idempotency-Key K2.
Same payload.
```

**Question:** Will K2 help the server recognize this as the same logical operation?

### P — Same key, different body

```text
Attempt 1: key K, amount=250000.
Attempt 2: key K, amount=500000.
```

**Question:** Should the server silently create a second payment or detect key reuse with inconsistent payload?

### Q — Refresh token sent to Orders API

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Question:** Why must the resource server not accept this token as an access token?

### R — Token endpoint returns invalid_grant

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

**Question:** Should the client keep trying to refresh with the same refresh token? Is this an Orders API HTTP 403?

### S — Logout before refresh finishes

```text
User logs out and invalidates session.
An earlier-started refresh operation returns access token T3.
Token manager saves T3 back into the user's session.
```

**Question:** What is the design bug? How can versioning/generation help?

### T — Gateway returns 401, origin sees no request

```text
SDK gets 401 invalid_token.
Orders API controller has no request log.
Gateway handles JWT verification.
```

**Question:** Where should you investigate? Can you assume Orders API evaluated scope/tenant?

### U — Cached 401 after acquiring a new token

```text
GET /orders/812 with old token -> 401.
SDK refreshes and sends new token.
CDN returns the cached 401 stored by URL.
```

**Question:** Is refreshing even more times the right fix?

### V — ETag matches yet token was revoked

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REVOKED_TOKEN>
If-None-Match: "order-812-v4"

```

**Question:** Can 304 be returned to reuse the cached body just because the ETag matches?

### W — Browser CORS preflight fails

```text
Frontend calls cross-origin API with Authorization header.
Gateway returns 401 on OPTIONS preflight for missing token.
Browser skips actual GET and reports CORS error.
```

**Question:** Should the client immediately refresh the GET token? What needs investigating?

### X — 401 with HTML body

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="portal"
Content-Type: text/html

<html><body>Login required</body></html>
```

**Question:** Should an Orders API Bearer SDK parse HTML as Problem Details and then call OAuth token refresh?

### Y — Fetch hits TLS failure

```text
fetch() rejects with TypeError: Failed to fetch.
No Response available to read status.
Browser reports certificate verification failure.
```

**Question:** Can this be labeled HTTP 401 from an expired access token? Should TLS verification be disabled?

### Z — GET endpoint executes side effects

```text
GET /v1/payments/charge-now creates a new payment.
HTTP client sees GET and auto-retries.
```

**Question:** Is the bug in the HTTP client or API semantics? Why shouldn't GET perform client-requested side effects?

### AA — 425 Too Early and POST

```http
HTTP/1.1 425 Too Early
Content-Length: 0

```

**Question:** Why does this status relate to replay risk? Should POST be forced into early data?

### AB — HEAD gets bodyless 401

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**Question:** Should the client treat the response as a “JSON missing body” error and retry?

### AC — Deadline exhausted

```text
GET attempt 1 -> 429 Retry-After: 120.
Overall deadline of logical request has 10 seconds left.
```

**Question:** Should the request wait 120 seconds or stop? What can be reported so the caller knows why?

### AD — 200 then body truncated

```text
GET /orders/812 returns HTTP 200 and Content-Length: 30000.
Client receives 5000 bytes before connection resets.
```

**Question:** Is the response complete? Can partial JSON be treated as valid data? When is retry possible?

### Answers and explanations

1. **A:** Yes, refresh via an authorized flow and retry **GET** within limits when permitted by the API contract. If the new request still gets 401, **stop**—never loop refreshes.
2. **B:** Not necessarily expired; **wrong audience**. Use a token issued for orders-api rather than infinitely refreshing a wrong-`aud` token.
3. **C:** This is **`403 insufficient_scope` authorization failure**, not `401 invalid_token`. Higher permissions require an official permission-granting flow.
4. **D:** No. A browser cookie does not prove the server session remains valid; the server checks idle/absolute timeouts and revocation.
5. **E:** No. Server-side session invalidation is required; clearing client cookies leaves copied session IDs valid.
6. **F:** API keys do not implicitly carry an OAuth refresh token/grant. Rotate/provision keys per contract/key registry.
7. **G:** Can cause **refresh storms, rotation races, reuse detection**, and lost sessions. Use **single-flight/atomic token state** per principal/token family.
8. **H:** No. A new token solves authentication only; payment POST still requires **idempotency/reconciliation** when prior outcome is uncertain.
9. **I:** 429 is rate limiting; never swap tokens to evade quotas. `Retry-After: 45` advises waiting, yet clients should **stop** if user-canceled or deadline expires.
10. **J:** HTTP-dates contain commas so parsers must understand the date format. If the remaining deadline is insufficient, **do not retry**.
11. **K:** Up to **27 downstream attempts** (`3×3×3`). Establish a single retry owner/budget across layers plus idempotency for side effects.
12. **L:** `412` can occur because the ETag changed after the first PUT succeeded. Idempotency does not guarantee identical status/body across attempts.
13. **M:** Not necessarily. The final “deleted” state is idempotent; a subsequent response may be 404.
14. **N:** Payment could be created **twice**. Use a stable idempotency key, atomic dedup, and/or status lookup before retrying.
15. **O:** No. K2 can be treated by the server as a **new operation**; retrying the same logical operation requires preserving K1 per contract.
16. **P:** Must detect **key reuse with a different request** and handle per contract; never silently create two payments under the same key.
17. **Q:** Refresh tokens belong at the authorization server/token endpoint, not resource APIs; resource servers must verify token purpose/audience and reject invalid tokens.
18. **R:** `invalid_grant` from the token endpoint indicates the refresh token is invalid/expired/revoked. Stop the refresh loop and handle reauthentication per contract; not an API 403.
19. **S:** A late refresh must never **resurrect a logged-out session**. Use session/token generations and commit refresh results only if session state remains valid.
20. **T:** Check gateway JWT validation logs/request ID; the origin may **never have received the request**, so it cannot have checked object permissions.
21. **U:** Investigate **cache keys, Cache-Control, Authorization forwarding, freshness, and gateway error caching**; repeated refreshes cannot fix a misconfigured cache.
22. **V:** No. ETags do not replace authentication/authorization; revoked tokens must not bypass checks via 304.
23. **W:** The real GET may never have been sent. Inspect **gateway CORS/preflight policy** instead of labeling CORS failures as credential expiry.
24. **X:** No. This is a Basic challenge and HTML body; clients must follow actual status/challenge/Content-Type and endpoint contract rather than assuming OAuth refresh.
25. **Y:** Without an HTTP Response, it cannot be called 401. Never disable TLS verification; fix certificate/hostname/trust chain.
26. **Z:** The API violates GET safe semantics if clients call GET to create payments. Redesign as POST with idempotency and clear retry policies.
27. **AA:** `425` relates to early-data replay risks. Never replay POST over unprotected early data; follow protocol and idempotency contracts.
28. **AB:** HEAD has no response content, even on 401. Read `WWW-Authenticate` and never demand a JSON body to “complete” the response.
29. **AC:** Stop because `Retry-After` exceeds the deadline; report budget exhaustion and fitting status/retry hint to the caller rather than blocking forever.
30. **AD:** Body is incomplete; never parse partial JSON as valid representation. For semantically safe GETs, bounded retry or revalidation may apply per cache/deadline policy.

## 20. Checklist for designing credential expiry and HTTP retries

### Identifying credentials and failure causes

1. **Know the credential type:** Bearer access token, refresh token, API key, or session cookie.
2. **Never assume every 401 is token expiry:** inspect sent credentials, issuer, audience, purpose, revocation, and challenge.
3. **Separate 401/403/404:** authentication failure differs from authorization denial; 404 may conceal objects.
4. **Never refresh to bypass permissions:** `403 insufficient_scope` requires granted rights, not retrying the same token.
5. **Separate token endpoints from resource APIs:** `invalid_grant` differs from `invalid_token` or `insufficient_scope`.
6. **Use accurate time representations:** `exp` NumericDate, `nbf`, `iat`, and `expires_in` per respective definitions.
7. **Bound clock-skew leeway:** never widen token validity arbitrarily.
8. **Track revocation and current permissions:** unexpired tokens do not guarantee the principal remains permitted.
9. **Never call business APIs with ID tokens or refresh tokens:** verify audience/purpose.
10. **Session logout invalidates server-side:** clearing client cookies is insufficient.
11. **API keys need rotation/provisioning:** never assume an OAuth refresh flow exists.

### Limiting request retries

12. **Separate credential renewal from HTTP request replay:** succeeding at one does not authorize the other.
13. **Separate safe and idempotent methods:** GET/HEAD differ from POST/PATCH; PUT/DELETE require checking semantics and body.
14. **For side-effecting POST/PATCH:** retry only with idempotency or outcome proof per contract.
15. **Keep a stable idempotency key per logical operation:** never mint a new key per attempt.
16. **Handle key reuse with differing payloads explicitly:** never mix two business intents.
17. **Server deduplication must be atomic:** prevent concurrent identical-key requests from both executing.
18. **Never assume missing response means uncommitted:** timeout/504 after POST can still have side effects.
19. **Cap total attempts:** count the initial attempt; never reset budgets after refresh.
20. **Cap 401-triggered refreshes:** stop after a small number per contract.
21. **Enforce per-attempt timeouts and overall deadlines:** never hang callers indefinitely.
22. **Use backoff + jitter and concurrency caps:** mitigate retry storms.
23. **Parse `Retry-After` syntactically:** delay-seconds or HTTP-date; never split HTTP-date on commas.
24. **Honor minimum requested wait times:** if deadline is insufficient, stop rather than retrying early.
25. **Assign retry ownership/budgets across layers:** SDK × gateway × service multiplies load drastically.
26. **Retry only allowed statuses/exceptions:** 429/503 differ from 401/403, 409/412; transport faults are not HTTP statuses.
27. **Cancellation must halt retries/backoff:** never continue work after user cancellation.
28. **Verify body replayability:** streaming bodies may be consumed and un-replayable verbatim.

### Token refresh, security, and operations

29. **Refresh at the authorization server** per permitted flow; never send refresh tokens to resource APIs.
30. **Single-flight refresh per credential family:** avoid hundreds of concurrent refresh requests.
31. **Refresh token rotation must be atomic:** prevent parallel reuse of old tokens triggering reuse detection.
32. **Never resurrect sessions post-logout:** refresh commits must check session/token generation.
33. **Never send secrets in URLs or across unfamiliar redirects:** verify scheme/host/port, audience, and trust boundaries.
34. **Never disable TLS verification:** certificate failures differ from expired tokens.
35. **Never log credentials:** Authorization, Cookie, API keys, refresh tokens, codes, or client secrets.
36. **Check gateways/WAFs/proxies:** 401/403/429/504 can originate outside the origin.
37. **Apply proper cache controls:** cached 401s or private bodies must never serve wrong principals.
38. **ETag/304 does not replace authorization:** conditional responses remain bound by current access permissions.
39. **CORS preflight does not authenticate users:** browser CORS failures do not prove expired tokens.
40. **Read status, Content-Type, and bodies per rules:** `HEAD`/`204`/`304` carry no response content.
41. **Release response streams:** drain/close/cancel to avoid exhausting connection pools in retry loops.
42. **Audit by logical operation:** request ID, attempt, retry reason, deadline, redacted token state, side-effect outcome.
43. **Test rate limits and high load:** 429, 503, Retry-After, jitter, concurrent refreshes, multi-layer retries.
44. **Test uncertain write failures:** timeout/504 after commit, stable keys, reconciliation, and zero duplicate payments.

### 20.1. Quick reference rules

```text
401 + invalid_token:
    credential may be missing/invalid/expired
    -> acquire new token only when allowed, bounded retries

403 + insufficient_scope:
    credential may be valid yet lacks permission
    -> do not refresh infinitely, do not bypass authorization

429 / 503 + Retry-After:
    rate limit or service unavailable
    -> backoff + budget/deadline, check method replayability

Timeout / 504 after POST:
    operation outcome may be uncertain
    -> idempotency key or status lookup, never blind repeat

Successful refresh:
    gives only a new credential
    -> still must decide if old request is safe to retry
```

**Conclusion:** **Credential expiration** concerns **credential lifecycle and acceptance**; **retrying HTTP requests** concerns **method semantics, response status, replayability, and business-operation idempotency**. When a Bearer access token expires, clients can refresh via an authorized flow and perform a **bounded** retry of an eligible request. However, `403` never becomes `401`, `429/503` require wait policies and retry budgets, and **POST/PATCH timing out after sending may already have executed**. Safe designs coordinate **authentication, authorization, token/session/key lifecycles, single-flight refresh, max attempts, overall deadlines, backoff/jitter, Retry-After, stable idempotency keys, gateway/cache/redirect/CORS handling, and transport diagnostics**—never using “a fresh token” as an excuse to loop endlessly or duplicate transactions.
