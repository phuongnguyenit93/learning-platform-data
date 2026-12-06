# Distinguishing 429, 503, and Responses with Retry Guidance

## 1. A request was rejected: should we resend or change how we call?

Suppose an order-sync application calls a warehouse API. Within one minute, the application sends thousands of requests to update statuses. The API begins returning errors and some requests receive no outcome. If the client resends all of them immediately, the situation worsens: the API stays overloaded, clients fight over remaining capacity, and write operations risk duplication.

Two common responses in this scenario are:

- **`429 Too Many Requests`:** the provider is enforcing a **rate limit** for a specific scope, such as an account, partner application, or API route.
- **`503 Service Unavailable`:** the service is **temporarily unable to handle requests** due to overload, maintenance, or another availability condition.

Both can include **`Retry-After`**, an HTTP response header advising the client how long to wait before retrying. However, **`Retry-After` does not guarantee the earlier request was not executed, does not promise the next attempt will succeed, and does not make write operations idempotent**.

Distinguishing these signals accurately is part of the **communication contract between systems**: the provider must express the reason and when to retry; the consumer must respect limits and pick retry strategies matching HTTP semantics, security, and reliability requirements.

| Question | `429 Too Many Requests` | `503 Service Unavailable` |
| --- | --- | --- |
| What is the primary signal? | The caller or rate-limit scope sent too many requests within a controlled window/condition | The service is currently unavailable to process requests |
| HTTP status class | `4xx` | `5xx` |
| Typically affected scope | Often a single token, user, tenant, IP, endpoint, or caller group | Often the entire service or a subset of resources/dependencies |
| Example causes | Exceeded rate quota, burst limit, or traffic-shaping policy | Server overload, maintenance, unavailable backend dependency |
| Is `Retry-After` mandatory? | No; may be present to advise wait time | No; may be present to advise wait time |
| Should client retry immediately? | Usually no; throttle down and follow guidance | Usually no; avoid adding load, consider backoff and service state |
| Can we infer prior request had zero side effects? | Cannot be inferred from status alone across all architectures | No; especially when error originates at gateway after forwarding to backend |

**Classify by root cause rather than guessing from retry counts:** a service may limit a caller with `429` despite abundant server capacity; it may also return `503` to everyone because infrastructure is temporarily down. A real system can experience both simultaneously.

## 2. Understanding `429 Too Many Requests`

`429` indicates that the user or calling agent sent **too many requests in a given amount of time**, per server policy. HTTP does not prescribe a single quota algorithm; a service may throttle by request count, total processing cost, burst volume, concurrency, or other limit groups. Details belong in the API contract.

Suppose an API limits each partner application to **100 requests in 60 seconds** on the order-listing endpoint. Upon exceeding the limit, the server can return:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 09:30:00 GMT
Content-Type: application/json
Retry-After: 30
X-Request-Id: req-rate-701

{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Temporary rate limit reached",
    "requestId": "req-rate-701"
  }
}
```

In this example, `Retry-After: 30` advises the client to **wait 30 seconds** before retrying, provided that still fits business deadlines, retry policy, and rate limits. It does not guarantee permission right at second 30: other requests from the same app may keep consuming quota or limits may shift.

### 2.1. Which scopes are limits calculated on?

Common scopes include:

| Rate-limit scope | Example | What clients must watch for |
| --- | --- | --- |
| Per access token or API key | Max 100 requests/min per token | Never swap tokens to evade quotas; comply with authorization policy |
| Per application/partner | All workers of Partner A share one quota | Workers must coordinate instead of each retrying simultaneously |
| Per user | Single account has lookup limit | Multiple devices on one account can impact each other |
| Per IP or connection | Gateway limits traffic from one source | Multiple users behind the same NAT may share a limit |
| Per route/business group | `GET /orders` differs from `POST /payments` | Do not assume all endpoints share identical limits |
| Per cost or concurrency | Heavy report queries cost more quota than simple lookups | One request may consume multiple quota units; read policy |

A client **cannot deduce the exact scope solely from status `429`**. To build a shared coordinator, the contract should document limit keys, windows, reset mechanics, and affected endpoints. Without those details, apply conservative throttling across the related call group rather than guessing to maximize throughput.

### 2.2. `429` is not necessarily a coding bug

A request may be completely valid in URL, method, body, and token yet rejected due to rate. Therefore, do not lump `429` into “invalid JSON” or “missing permission”. Recovery centers on **regulating demand and send timing**, not altering request structure.

Still, if contracted quotas are unexpectedly exceeded, the consumer should investigate causes: infinite loops, overly aggressive polling, duplicate callers, broken pagination, or unbounded sync jobs.

## 3. Understanding `503 Service Unavailable`

`503` indicates the origin server or responding component is **temporarily unable to handle the request**, typically due to overload or maintenance. The service may include `Retry-After` to suggest when to try again.

Maintenance example:

```http
HTTP/1.1 503 Service Unavailable
Date: Fri, 27 Nov 2026 09:30:00 GMT
Retry-After: Fri, 27 Nov 2026 09:35:00 GMT
Content-Type: application/json
X-Request-Id: req-maint-220

{
  "error": {
    "code": "SERVICE_MAINTENANCE",
    "message": "Service is temporarily unavailable",
    "requestId": "req-maint-220"
  }
}
```

Here `Retry-After` carries an **HTTP-date timestamp**, not seconds. `09:35:00 GMT` is the server's suggested retry time, **not a guarantee** that maintenance will finish at that exact second.

### 3.1. `503` does not come only from the application process

With an API Gateway, reverse proxy, or load balancer, the intermediary can generate `503` itself when no healthy backend exists, a maintenance rule is active, or load shedding triggers. The response is still **valid HTTP** received by the client; do not label every `503` a transport failure.

```mermaid
flowchart LR
    C["Consumer"] --> G["API Gateway"]
    G -->|"Healthy backend available"| S["API Service"]
    S --> D["Dependent service"]
    G -. "No upstream ready: 503" .-> C
    S -. "Temporarily overloaded or in maintenance: 503" .-> G
    D -. "Unavailable" .-> S
```

For example, a gateway receives a write request, forwards it to a service, and times out or drops; depending on architecture, the gateway may return an error after the backend already persisted data. Thus **status `503` does not prove “zero side effects occurred”**. A server rejecting at its front door might not have executed business logic yet, yet clients may rely on that guarantee only when the contract and architecture explicitly provide it.

### 3.2. How `503` differs from related errors

| Code | Typical meaning | How to distinguish when investigating |
| --- | --- | --- |
| `500 Internal Server Error` | Server hit an unexpected condition preventing request fulfillment | May be a software bug or internal data error, not necessarily overload |
| `502 Bad Gateway` | Gateway received an invalid response from upstream | Separate upstream protocol/connection faults from gateway capacity loss |
| `503 Service Unavailable` | Service temporarily unable to serve, typically overload/maintenance | Check capacity, readiness, circuit breakers, maintenance windows |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream | Backend may still be processing; especially reconcile write operations |
| `429 Too Many Requests` | Caller/limit scope throttled for request volume | Check caller identity, route, and quota policies |

Never use `503` to express a permanent business error like “product SKU does not exist” or malformed request input. Clients will mistake it for a transient outage and retry, when fixing the request or handling the business rule is what's needed.

## 4. `Retry-After`: wait guidance, not a guarantee of success

HTTP defines `Retry-After` as a response header indicating how long the user agent **should wait before making a follow-up request**. With `503`, it can indicate how long the service expects to stay unavailable; with `429`, it can advise wait time after hitting a rate limit.

The header takes two value formats:

| Format | Example | How to interpret |
| --- | --- | --- |
| **`delay-seconds`** | `Retry-After: 45` | Wait roughly 45 seconds before retrying |
| **`HTTP-date`** | `Retry-After: Fri, 27 Nov 2026 09:35:00 GMT` | Wait until the stated HTTP-date timestamp |

`delay-seconds` is a **non-negative** decimal integer representing seconds. For instance, `Retry-After: 0` is syntactically valid, yet does not mean clients should fire infinite immediate requests. `Retry-After: -5` is not a valid `delay-seconds` value; clients must handle malformed headers safely per policy.

### 4.1. Distinguishing `Retry-After` from timeouts

Two concepts often confused:

- **Client timeout/deadline:** how long the client is willing to **wait at most** for a single request or overall workflow.
- **Server `Retry-After`:** server's recommendation **not to resend too soon** after a given response.

If an app has only a 10-second budget to finish a transaction yet receives `Retry-After: 120`, the client **should not hold an open thread waiting 120 seconds** and blow past its own SLA. It can stop and surface a temporary state, enqueue work for managed background execution, or report back per business rules.

Conversely, if the server asks to wait 30 seconds, the client must not retry after 1 second merely because its configured timeout is 1 second. Short timeouts do not override server load-shedding signals.

### 4.2. Absolute date headers and clock skew

If receiving:

```http
Date: Fri, 27 Nov 2026 09:30:00 GMT
Retry-After: Fri, 27 Nov 2026 09:32:00 GMT
```

the server is advising waiting until 09:32 GMT—roughly two minutes after response generation. However, client and server clocks can drift, and responses experience network delay. Clients should compute delays carefully, referencing `Date` when needed and bounding waits by overall deadlines. If the date is already in the past, treat the minimum wait as elapsed, **yet still never retry blindly or aggressively**.

When `Retry-After` is absent or unparseable, never default to 0 delay and hammer the server. Use **bounded local backoff**, log the event, and retry only if the operation is safe.

### 4.3. Do not mix `Retry-After` with other quota metadata

An API may return additional quota headers, for example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795771820
```

This is an **illustrative `X-RateLimit-*` header convention from a hypothetical service**, not a mandate that every API use those exact names and units. Providers vary in field names, scopes, and formats, alongside evolving standardized RateLimit headers. Without contract documentation, **never guess whether `X-RateLimit-Reset` is epoch seconds or remaining seconds**.

In this example contract, `Retry-After` directly specifies the suggested wait time. Quota headers can help **proactively pace subsequent requests**, provided you follow the target service's official definitions.

## 5. Two practical cases and different decisions

### 5.1. Partner A exhausts quota while Partner B operates normally

A system has three partner apps, each granted 100 requests/minute. A exhausts its quota and receives `429`, while B and C continue receiving `200`. This is **per-partner throttling**, not a global outage.

```mermaid
flowchart TD
    A["Partner A: over quota"] --> G["API Gateway / limiter"]
    B["Partner B: within quota"] --> G
    C["Partner C: within quota"] --> G
    G -->|"A: 429 + Retry-After"| A
    G -->|"B/C: forward"| S["Orders Service"]
    S -->|"200 for valid requests"| G
```

Partner A should slow down **all workers sharing that quota**, not merely retry the single rejected request. If each worker runs an independent timer and waits 30 seconds, all of them may fire simultaneously at expiration, triggering a fresh `429` wave.

### 5.2. Backend under maintenance or lacking capacity

Suppose the orders service undergoes maintenance until a projected timestamp. Many apps receive `503`. Instead of every app retrying continuously, the service can return `Retry-After`, and clients must bound retries, apply jittered backoff, or pause non-urgent work.

If `503` is returned only for `/reports` because the reporting backend is overloaded, do not infer every API route is down. Conversely, if the gateway has zero healthy backends, impact may span wider than one endpoint. **Blast radius must be measured or communicated**, never guessed solely from the number `503`.

### 5.3. Should `503` switch to `429` under overload?

There is no mechanical rule like “CPU > X% returns 503” vs. “requests > Y returns 429”. Base the decision on the rejection reason:

- Enforcing a **rate policy against a caller/scope** while the system can still serve other callers: `429` communicates this more accurately.
- **Temporarily unable to serve** due to service or infrastructure state, not merely a caller exhausting quota: `503` communicates this more accurately.

A gateway can implement both: per-tenant limits return `429`, while unreachable upstreams return `503`. Keep contract semantics crisp and consistent by failure point and promised client behavior.

## 6. Safe retrying requires two separate decisions

Upon receiving `429` or `503`, the client must answer **two questions in order**:

1. **Should we retry?** Is the condition likely transient, does the request retain business value, and do retry budget and deadline remain?
2. **Is it safe to retry?** If the earlier request already executed, could resending cause unintended side effects?

`Retry-After` informs **timing** only; it **does not guarantee safety** for write operations.

| Request | On receiving `429`/`503` | Handling to evaluate |
| --- | --- | --- |
| `GET /v1/products/SKU-1024` | Reads product; safe/idempotent per HTTP semantics | Bounded retries allowed, honoring delay and deadline |
| `HEAD /v1/orders/ORD-5831` | Fetches metadata, no business mutation requested | Similar to `GET` if supported by API |
| `PUT /v1/settings/CFG-19` | Intended effect of `PUT` is idempotent, though version preconditions may apply | Controlled retry allowed; if `If-Match` no longer matches, reconcile state |
| `DELETE /v1/addresses/ADDR-17` | `DELETE` has idempotent intended effect | Controlled retry; `404` after initial success may occur, policy must be clear |
| `POST /v1/orders` | Not idempotent by default; risks duplicate orders | Retry only with contract-backed idempotency/result lookup |
| `POST /v1/payments` | High-value side effects | Never replay blindly; prefer idempotency key and transaction lookup |
| `PATCH /v1/orders/ORD-5831` | Might increment counts or append items each call | Retry only if patch operation is idempotent or explicitly protected |

### 6.1. Why `503` does not prove an operation never ran

Suppose a client sends:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer <access-token>
Idempotency-Key: pay-ORD-5831-v1
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "amount": 150000,
  "currency": "VND"
}
```

A possible sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payment Service
    C->>G: POST /payments, key=K
    G->>P: Forward request
    P->>P: Record transaction successfully
    P--xG: Response lost / connection error
    G-->>C: 503 Service Unavailable
    Note over C: Receives 503 yet payment outcome is unknown
    C->>G: Query transaction or retry with same key K
    G->>P: Controlled request
    P-->>G: Recorded result, no second payment created
    G-->>C: Response per contract
```

This illustrates a gateway that **may** return `503` upon losing upstream serviceability; depending on upstream failure configuration, another gateway might return `502` or `504`. The key lesson is **never mechanically infer payment status from a gateway status code**.

An idempotency contract must state key scope (consumer, endpoint, or operation), payload matching rules, retention duration, duplicate replay response, and post-expiration behavior. Sending `Idempotency-Key` when the server lacks corresponding guarantees **provides zero protection**.

### 6.2. What is intent-preserving retry?

For a `POST` order creation hitting a transient failure, when the API supports idempotency:

- The client creates one key per **order creation intent**, e.g. `create-SHOP-5831`.
- Every retry of the **same intent with the same payload** reuses that key within the retention window.
- If the user genuinely wants a second order, that is a **new intent** with a new key.
- Clients must never mutate the payload while keeping the old key and expect the server to “reinterpret” the intent.
- After key expiration, use API-supported lookup/reconciliation if execution status remains unknown.

If the previous transaction may have committed, switching straight to a new request after `429`/`503` can violate “one outcome per business intent”.

## 7. A retry strategy that respects the server and protects the client

### 7.1. Combining `Retry-After` with jittered backoff

**Backoff** increases wait intervals after failed attempts; **jitter** adds randomness so clients do not retry in lockstep. Illustrative strategy:

```text
baseDelay = 500 ms
maxBackoff = 30_000 ms
attemptIndex starts at 0
exponentialCap = min(maxBackoff, baseDelay * 2^attemptIndex)
localBackoff = random(0, exponentialCap)  // full jitter
serverDelay = delay from Retry-After, if present and valid
delay = max(localBackoff, serverDelay or 0)

If delay exceeds remaining deadline:
    do not retry synchronously; return structured error or enqueue appropriately
If request is not safe to replay:
    do not retry; use reconciliation/idempotency lookup
Otherwise:
    wait delay, re-check conditions, and retry up to max attempts
```

In this example, `maxBackoff` caps **client-generated backoff**, **without truncating a longer wait requested by the server**. If the server asks for two minutes while the user's deadline has 10 seconds left, stop the synchronous flow or switch to asynchronous handling—**never ignore `Retry-After` to retry early**.

A sound retry policy includes:

- **Maximum attempts** and **overall deadline**, preventing infinite waits or loops.
- **Retry budget** capping extra traffic, since retries also consume capacity.
- **Jittered backoff** to mitigate *retry storms* when many clients fail simultaneously.
- **Respecting limit scopes**: when workers share a quota, coordinate across workers rather than running isolated counters.
- **Proactive pausing or load shedding**: on repeated `429`, slow down new dispatches; on widespread `503`, consider service-level circuit breakers/queues.
- **Observability and timely cancellation**: stop retrying work that has expired or been cancelled by the user.

### 7.2. Never lump all error codes into “retryable”

| Response / symptom | Guidance |
| --- | --- |
| `400` bad JSON or `415` wrong media type | Fix request, do not resend unchanged |
| `401` missing/invalid auth | Handle authentication safely; no infinite retry loops |
| `403` forbidden | Never retry to bypass permissions |
| `404` nonexistent or hidden resource | Check identifier, permissions, and state; do not assume self-healing |
| `409` business conflict | Resolve conflict; look up state and issue an appropriate new request |
| `412` `If-Match` mismatch | Re-read state, decide whether to proceed with update |
| `429` with `Retry-After` | Throttle down and wait per hint if retry is safe |
| `429` without `Retry-After` | Apply backoff/throttling policy; never immediate tight-loop retries |
| `503` with/without `Retry-After` | Wait with bounded backoff, still verify write request state |
| Timeout or `504` after write request | Outcome unknown; use idempotency or lookup |

## 8. Client handling sample: parsing headers and retry decisions

The JavaScript below illustrates **parsing `Retry-After` and computing wait decisions**. It is not a full SDK; for simplicity, it auto-retries only `GET`/`HEAD` requests and returns the raw `Response` for the application to inspect. Write operations require dedicated handling matching idempotency/precondition contracts.

```javascript
function parseRetryAfterMs(value, nowMs = Date.now()) {
  if (value == null) return null;

  const text = value.trim();
  // delay-seconds is a non-negative decimal integer.
  if (/^\d+$/.test(text)) {
    const seconds = Number(text);
    if (!Number.isSafeInteger(seconds)) return null;
    return seconds * 1000;
  }

  // HTTP-date, e.g. Fri, 27 Nov 2026 09:35:00 GMT.
  const targetMs = Date.parse(text);
  if (!Number.isFinite(targetMs)) return null;
  return Math.max(0, targetMs - nowMs);
}

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function getWithLimitedRetry(url, options = {}) {
  const maxAttempts = 3;
  const deadlineMs = Date.now() + 10_000; // 10 seconds overall budget
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    throw new Error("This example only auto-retries GET/HEAD");
  }

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    // Network/Abort errors throw: handle via dedicated policy, not as 429/503.
    const response = await fetch(url, { ...options, method });
    if (response.status !== 429 && response.status !== 503) {
      return response;
    }
    if (attempt === maxAttempts - 1) return response;

    const headerMs = parseRetryAfterMs(response.headers.get("Retry-After"));
    const exponentialCapMs = Math.min(30_000, 500 * (2 ** attempt));
    const jitterMs = Math.random() * exponentialCapMs;
    const waitMs = Math.max(headerMs ?? 0, jitterMs);

    if (Date.now() + waitMs >= deadlineMs) return response;
    await sleep(waitMs);
  }
}
```

**Limitations of this example:**

1. `Date.parse` suffices to illustrate parsing common HTTP-dates, yet production clients may need strict HTTP-date parsing alongside clock-skew and transit-time adjustments.
2. Browser `setTimeout` has clamping/scheduling jitter; re-check deadlines at execution time. The snippet does not handle caller abort signals during sleep or deadline exhaustion prior to the next `fetch`.
3. The snippet does not parse vendor-specific quota headers, coordinate multiple workers sharing one limit, or bound concurrent in-flight requests.
4. If `Retry-After` exceeds the deadline, the function **returns the current response** rather than sleeping past the budget. The caller must decide how to show an error, re-queue, or schedule later.
5. For write requests (`POST`, `PATCH`), even on `429` or `503`, **never copy this function verbatim and enable retries** without designing deduplication and reconciliation first.

### 8.1. General decision flowchart

```mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Status is 429 or 503?"}
    B -->|No| C["Handle status/body per contract"]
    B -->|Yes| D{"Request retains business value and retry budget remains?"}
    D -->|No| X["Stop / return status / schedule appropriately"]
    D -->|Yes| E{"Safe to replay per method and contract?"}
    E -->|No| F["Reconcile transaction or use committed idempotency"]
    E -->|Yes| G["Parse Retry-After if present"]
    G --> H["Compute delay with backoff + jitter"]
    H --> I{"Delay within deadline?"}
    I -->|No| X
    I -->|Yes| J["Throttle, wait, bounded retry"]
    J --> A
```

The flowchart highlights that **operation safety is checked before deciding to replay**. `Retry-After` is timing metadata, not permission to duplicate actions.

## 9. Server-side response design for smooth consumer handling

An API returning reliable `429`/`503` responses should provide both **machine-readable semantics** and **operational guidance**:

### 9.1. HTTP code, error code, and metadata

Illustrative error response format:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/json
X-Request-Id: req-7782
Cache-Control: no-store

{
  "error": {
    "code": "PARTNER_RATE_LIMITED",
    "message": "Partner application request limit exceeded",
    "requestId": "req-7782",
    "retryable": true
  }
}
```

The `retryable: true` field is an **application convention in this example**, not a standard HTTP field. Clients should not interpret it as “unconditionally resend any method”: it only indicates **the rejection condition may clear**, while operation safety must still be evaluated separately.

When writing the contract, specify:

1. **`429` scope**: per token, partner, tenant, user, or route; shared vs. separate limits?
2. **`503` conditions**: maintenance, overload, or unavailable dependencies; impact scope and status notices?
3. **Retry timing**: whether `Retry-After` is returned when wait duration is known; seconds vs. HTTP-date; behavior when unpredictable?
4. **Stable error schema**: `error.code`, `requestId`, permitted fields, never branching logic on `message`.
5. **Replay safety**: whether the API guarantees zero side effects before returning `429`/`503` at a given choke point; if not, how to look up state?
6. **Related codes**: distinguishing `401`/`403`/`409`/`502`/`504` so clients do not collapse all failures into “rate limited”.

### 9.2. Never leak sensitive details via quota errors

A `429` response must never reveal other tenants' details, valid tokens, stack traces, or internal topology. Quota info must stay within the caller's scope. With `X-Request-Id`, emit only opaque correlation IDs without secrets and avoid logging raw access tokens.

When defending against abuse, publishing exact limiter internals can aid evasion. Provide helpful guidance like “slow down/wait 20 seconds” without exposing internal security parameters.

### 9.3. Gateway, cache, and intermediary considerations

Intermediaries must preserve or handle `Retry-After` per policy; stripping or altering it improperly can cause clients to retry prematurely. Moreover, `429` **must not be cached for shared reuse** per the `429` specification; Partner A's quota response must never be served to Partner B as if they shared the same state.

For `503`, define caching and error-forwarding policies to avoid serving stale maintenance notices or leaking content to the wrong caller. Some proxies auto-retry upstreams; strictly control attempt counts, methods, and idempotency so the client does not assume a single attempt while infrastructure replays multiple times.

## 10. Observability and telemetry: knowing when to shed load or scale

For both `429` and `503`, a dashboard showing only “HTTP error rate” is insufficient. Separate:

| Metric or log | For `429` | For `503` |
| --- | --- | --- |
| Error code by consumer/tenant | Who exhausted quota? Is allocation unfair? | Which callers are impacted; is it system-wide? |
| Route and method | Which endpoints drive traffic bursts? | Which endpoints/services cannot serve? |
| Frequency and duration | Per-minute/second bursts, retry storms, throttled volume | Overload, maintenance, missing upstreams, outage duration |
| Actual `Retry-After` header | Sent properly? Did clients wait long enough? | Were recovery estimates accurate? |
| Effective retry rate | Are retries tripping quotas again? | Are retries amplifying overload? |
| Latency and queues | Calling too fast even at low latency? | Queue buildup, upstream timeouts, open circuit breakers? |
| Final business outcome | Did throttled requests succeed on later retry? | Did any write execute even though client received an error? |

Never automatically count all `429`s as provider availability failures; they may show protective rate limiting working as intended. However, frequent `429`s for consumers staying within contracted quotas indicate capacity or contract sizing mismatches. Similarly, high `503` rates warrant availability investigation, though exact SLO breaches depend on agreed definitions and exclusions.

### 10.1. Detecting retry storms

A classic pattern: at 09:30 clients receive `503` together; at 09:30:01 traffic multiplies severalfold because each client retries immediately, keeping the backend overloaded even after recovery starts. Relieve pressure via **jittered backoff, retry budgets, job scheduling**, and preventing queued requests from waking simultaneously.

With `429`, the same effect occurs when multiple workers on one token retry together at quota reset. Server contracts should provide consistent wait hints, while clients must proactively **throttle new request generation**, not merely handle already-rejected requests.

## 11. Contract test matrix for `429`, `503`, and `Retry-After`

| Scenario | Verification required |
| --- | --- |
| Partner A exceeds limit | A receives `429` per contract; Partner B within quota is still served |
| `429` with `Retry-After: 15` | Client does not retry early; does not burst simultaneously after 15 seconds |
| `429` without `Retry-After` | Client applies policy backoff, no tight immediate loop |
| `Retry-After` as future HTTP-date | Client parses UTC timestamp accurately, handles clock skew |
| Invalid `Retry-After` like `-5` or garbage string | Does not crash; falls back safely |
| `Retry-After` exceeds deadline | Does not block synchronously past deadline; returns error or schedules per business rules |
| `503` from gateway with no upstream | Client gets structured error/metadata, not mistaken for network fault |
| `503` with `Retry-After` | Client respects wait time and retry budget |
| Gateway returns `503` after `POST` wrote data | Consumer reconciles outcome; no duplicate side effects |
| Multiple workers sharing one quota | Coordinator reduces total dispatch rate, not just per-worker |
| `GET` gets `429` then succeeds | Attempt count, wait time, and final response match contract |
| Non-idempotent increment `PATCH` gets `503` | Does not blindly retry non-idempotent mutation |
| `401` or `403` | Client handles identity/permissions instead of treating as rate limit |
| `429` across multiple callers through cache | No cross-caller leakage of quota/response |
| `503` during maintenance window | Wait hints, messages, and dashboards reflect true state |

Tests should include both **infrastructure fault scenarios** and **business workflows**. Mocking only to check client `Retry-After` parsing is necessary yet insufficient; run integration tests covering gateway quotas, slow upstream timeouts, and write-retry consequences.

## 12. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “`429` means the server is broken.” | `429` usually signals caller exceeded a limit; service may be healthy for others. |
| “`503` means the client sent bad data.” | `503` signals temporary unavailability, not schema errors or missing permissions. |
| “Having `Retry-After` makes resending safe.” | The header suggests timing; idempotency and prior outcomes must be checked separately. |
| “No `Retry-After` means retry right away.” | Apply backoff, max attempts, and deadlines. |
| “`Retry-After: 60` means 60 milliseconds.” | Numeric values represent **seconds**. |
| “`Retry-After` only supports numbers.” | It also supports HTTP-date timestamps. |
| “Waiting `Retry-After` guarantees success.” | Quotas and service health may still change. |
| “`429` always applies API-wide.” | Scope may be per token, user, tenant, IP, route, or service group. |
| “`503` proves the backend did not persist data.” | Gateway may error after backend execution; reconcile. |
| “Adding 10 more retries improves reliability.” | Unbounded retries amplify overload and duplicate-action risks. |
| “All `RateLimit-*` headers share one format.” | Follow only the contract and spec version published by the provider. |
| “Rotating tokens to bypass `429` is optimal.” | Violates partner quotas and triggers security/abuse controls. |

## 13. Scenario exercise: one client, two kinds of throttling

An inventory-sync system calls a partner API to fetch products and update orders. The service has these illustrative traits:

- `GET /v1/products/{sku}` has a quota of **120 requests/minute per application**.
- `POST /v1/orders` supports `Idempotency-Key` per contract, retaining keys for **24 hours**.
- The API returns `429` when application quota is exceeded, optionally with `Retry-After`.
- During dependent service maintenance, the gateway may return `503`; how far a request progressed prior to error may be uncertain.

### Case A

Client sends 150 `GET` requests in one minute and receives:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 25
```

**Question:** What kind of error is this? Should it retry after 1 second to grab products early? How should workers within the same application coordinate?

**Hint:** This is a **rate-limiting** signal. Do not retry after 1 second; throttle globally across workers, honor the wait guidance, add jitter, and check deadlines.

### Case B

Client sends `POST /v1/orders`, and the gateway returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 09:35:00 GMT
```

**Question:** Can we conclude the order was not created? If the client must resend, how should it use the deduplication key?

**Hint:** Cannot conclude from `503`. Reuse the **exact same key and payload for the same intent** within the contract retention window, or reconcile created orders; never create a new order with a fresh key simply because `503` was returned.

### Case C

A report-read request gets `503` with `Retry-After: 300`, yet the user screen can wait at most 8 seconds.

**Question:** Should the connection stay open waiting 300 seconds? What alternative UX can be designed?

**Hint:** Do not hold synchronous tasks open past the deadline. Surface a temporary status or move the work to a resumable queue with suitable scheduling/monitoring.

### Case D

An app hits `429`; worker 1 honors `Retry-After`, yet worker 2 keeps firing 20 requests/second because it did not directly receive the error response.

**Question:** Why is worker 1's retry strategy insufficient?

**Hint:** Quota is tracked **across the entire application**, not per individual request or worker. A shared rate limiter/coordinator is needed to throttle new request generation.

### Case E

A `PATCH /v1/orders/ORD-5831` request meaning “append `urgent` to the tags array” fails with `503`. Should it be retried verbatim?

**Hint:** Not automatically. Array appending may be non-idempotent. Check current state first or design safe idempotent patch semantics before replaying.

## 14. API publishing and consumption checklist

**For providers:**

1. Clearly separate **`429` for usage limits** from **`503` for temporary unavailability**; define which gateway/service points emit each code.
2. Publish quota scopes, windows/algorithms as needed, affected endpoints, and load-shedding guidance.
3. When reasonable wait time is known, return syntactically valid `Retry-After` in `delay-seconds` or HTTP-date; never fabricate certain recovery times if unknown.
4. Return machine-readable error codes and `requestId`; never expose tokens, personal data, or sensitive internals.
5. Clarify handling of write requests forwarded to backends yet failing at the gateway; provide idempotency/state-reconciliation mechanisms.
6. Test per-consumer limits, caching, proxy retries, upstream outages, and post-maintenance recovery.

**For consumers:**

1. Classify HTTP codes accurately; never conflate `429`/`503` with schema, permission, or business errors.
2. Parse `Retry-After` units and formats accurately; implement safe fallbacks if missing/malformed.
3. Enforce deadlines, max attempts, jittered backoff, and overall retry budgets.
4. Coordinate workers sharing quotas; pause or reschedule instead of bursting together at reset.
5. Auto-retry write operations only when idempotency or outcome lookup is designed and published.
6. Record status, error code, request ID, and wait duration for diagnostics without leaking credentials.

## 15. Summary

**`429 Too Many Requests`** typically means the caller exceeded a traffic-control policy; **`503 Service Unavailable`** typically means the service is temporarily unable to serve requests due to overload, maintenance, or availability conditions. Both may carry **`Retry-After`**, either in **delay seconds** or **HTTP-date**, helping callers pace retries.

However, relying solely on status codes or wait headers is not enough. A reliable integration must decide **whether to retry, whether retrying is safe, whether deadline budget remains, and how callers sharing a limit coordinate**. Combining HTTP semantics, idempotency contracts, authorization, backoff, monitoring, and testing reduces cascading errors, prevents fresh overloads, and preserves compatibility between integrating systems.