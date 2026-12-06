# Rate-Limit Rejection Responses and What Must Be Disclosed to Callers

## 1. An API Rejecting Overload Must Help Consumers Respond Properly

Suppose a partner app syncs orders via API. Within one minute, it sends hundreds of `GET /v1/orders` calls instead of using pagination and cursor checkpoints. The API enforces traffic limits to protect other customers, so some requests must be rejected.

A bare `HTTP 429` response with `{"error":"too many requests"}` signals failure, yet fails to tell consumers:

- **Why** it was throttled: request rate burst, daily quota, active concurrency cap, or another limit?
- **When** to consider retrying? Is a `Retry-After` hint provided?
- **Scope** of the limit: user, client application, API key, tenant, IP address, or single operation?
- **Is retrying safe**, especially for side-effecting `POST` orders/payments whose prior response may have been lost?
- **How to reduce load**: pagination, batching, caching, rescheduling syncs, or async workflows?

In the chapter **Protecting APIs Against Untrusted Input and Traffic** of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson focuses on the **rate-limit rejection contract**: picking accurate HTTP statuses, headers, bodies, error codes, safe disclosure levels, client recovery flows, and security/reliability boundaries. The goal is not merely "blocking lots of requests," but **keeping the service stable while giving legitimate consumers a clear path to self-throttle**.

### 1.1. Two Overload Responses with Different Causes

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/rate-limit-exceeded",
  "title": "API rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Reduce request frequency and retry per guidance."
}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 60
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/service-overloaded",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_OVERLOADED"
}
```

These are **two illustrative scenarios**. `429` generally fits when the **caller exceeded traffic policies**; `503` generally fits when the **service is temporarily unable to respond** due to overload or maintenance. `Retry-After` is advisory timing, not a guarantee that retrying after exactly N seconds will succeed.

## 2. Distinguishing Rate Limits, Quotas, Concurrency, and Size Limits

"Limit exceeded" is not one monolithic error. Naming the cause accurately guides status selection and recovery.

| Limit Type | Illustrative Unit | Purpose | Typical Response Guidance |
| --- | --- | --- | --- |
| **Rate limit** | 100 requests per 60 seconds | Curb sudden bursts and ensure fairness. | `429`, optionally with `Retry-After` and quota hints. |
| **Quota / usage allowance** | 50,000 calls/day or monthly cost budget | Govern resources, plan tiers, capacity, or spend. | `429` or published application quota error per contract. |
| **Concurrency limit** | Max 5 running jobs | Prevent one client from exhausting workers/connections. | `429` if per-caller; `503` if shared saturation, depending on source. |
| **Payload size limit** | Max 2 MiB request body | Protect parsers, memory, and bandwidth. | `413 Content Too Large`. |
| **Header size limit** | Total headers exceed gateway cap | Protect memory and header parsers. | `431 Request Header Fields Too Large` where appropriate. |
| **Query cost limit** | Max query depth/complexity score | Protect DB/GraphQL resolvers from costly expansions. | Contract validation/cost error, not automatically `429`. |
| **Capacity / overload** | Service/DB temporarily saturated | Preserve availability and stop cascading failure. | `503`, optionally with `Retry-After`. |
| **Abuse / security block** | Account enumeration, credential stuffing, suspicious probing | Curb abuse and protect data. | `429`/`403` or other policy; avoid revealing detection logic. |

Multiple limits can **apply concurrently**: a client may stay under 100 requests/minute while exhausting its daily quota; a tenant may hold remaining quota while a heavy job hits the concurrency limit. Contracts should document key limits and **how clients recover**, without exposing secret anti-abuse algorithms.

### 2.1. Units of Measure Must Be Defined

"100 calls per minute" leaves critical ambiguity:

- Does every request count as 1 unit, or does `POST /reports` count as 10 units?
- Do rejected requests consume quota?
- Is counting anchored at gateway arrival timestamp or completion time?
- Is the window a 60-second sliding window, fixed calendar minute, or token bucket?
- Are quotas shared across API versions, methods, apps, and tenants?

Clients can predict consumption only when **scope, unit, time window, accounting rules, and metric precision** are documented as needed. Providers need not reveal internal infrastructure layouts, yet should never promise "10 requests left" if one call can consume 20 units under an undocumented rule.

## 3. Choosing the Right HTTP Status Code on Rejection

| Status | When Appropriate | Do Not Use as a Substitute For |
| --- | --- | --- |
| **`429 Too Many Requests`** | Caller exceeded traffic/quota policy for a window or scope. | Infrastructure failures, bad input, or permission denials. |
| **`503 Service Unavailable`** | Server temporarily unable to handle work due to overload/maintenance. | A single client exhausting its personal quota while the service is healthy. |
| **`413 Content Too Large`** | Request content size exceeds what the server will process. | Aggregate request counts or estimated response size. |
| **`431 Request Header Fields Too Large`** | Header fields too large; server refuses request. | Daily quotas or business rule violations. |
| **`400 Bad Request`** | Invalid syntax/parameters or unprocessable request per contract. | A valid request rejected solely for rate limiting. |
| **`401 Unauthorized`** | Missing/invalid credentials on an authenticated endpoint. | Authenticated callers sending too many requests. |
| **`403 Forbidden`** | Denied by access/permission policy. | Generic `429`s, unless an abuse policy explicitly defines `403`. |
| **`409 Conflict`** | Conflicts with resource or operation state. | General concurrency limits or global overload. |
| **`422 Unprocessable Content`** | Syntactically understood content violates semantic rules. | Replacing `429` because the server "won't accept more traffic." |
| **`504 Gateway Timeout`** | Gateway/proxy did not receive a timely upstream response. | Caller rate limiting. |

`429` is defined in [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585#section-4). The RFC **does not mandate a counting algorithm**, user identification method, or body schema. A `429` response **may** describe the reason and **may** include `Retry-After`, though servers are not required to emit that header. RFC 6585 also specifies that `429` responses **must not be cached**.

### 3.1. During Maintenance or Service-Wide Overload

If the API cannot serve callers generally due to database loss or worker-pool saturation, `503 Service Unavailable` fits better than `429`, especially when no specific caller breached a quota. Providers can indicate temporary unavailability and suggest a retry delay. **Never use `503` to disguise permanently exhausted quotas**, prompting clients into endless automated retries.

### 3.2. When Rejections Happen Across Multiple Layers

The gateway may return `429` for IP caps, the application `429` for tenant quotas, and an upstream service `503` for overload. Align **status, body, headers, and correlation IDs** so clients do not break depending on which layer rejected the call.

## 4. A `429` Error Contract Helpful to Both Humans and Machines

For HTTP APIs, **Problem Details** per RFC 9457 works well:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:04:30 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f21

{
  "type": "https://api.shop.example/problems/rate-limit-exceeded",
  "title": "Traffic limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Reduce API request rate before retrying."
}
```

In this example:

- **`429`** is the HTTP status, not just a string inside the body.
- **`Retry-After: 30`** advises waiting **30 seconds after receiving the response** before retrying per server guidance.
- **`type`** identifies the problem class stably for client branching when committed in the contract.
- **`title`/`detail`** aid human readers and may be localized.
- **`code`** and **`X-Request-ID`** are API extensions/conventions, not required members of Problem Details or `429`.
- **`Cache-Control: no-store`** adds policy protection on top of RFC 6585's rule forbidding caching of `429`.

### 4.1. Information Worth Considering for Disclosure

| Information | Transmission | Benefit | Watchouts |
| --- | --- | --- | --- |
| Public cause | Problem `type`/`code` | Client recognizes throttling instead of validation failure. | Never reveal secret abuse/detection heuristics. |
| When to retry | `Retry-After` | Helps curb retry storms. | Advisory only; load may shift. |
| Applicable policy | Docs or contracted headers | Lets clients schedule and pace workloads. | Not mandatory on every endpoint; multiple policies can overlap. |
| Remaining quota | Hints if supported | Lets clients self-throttle proactively. | Snapshot only, never a guaranteed reservation. |
| Limit scope | Docs (`per app`, `per tenant`...) | Stops futile retries via alternate endpoints. | Never expose sensitive key/partition internals. |
| Support / quota upgrade path | Admin docs | Resolves long-term quota needs. | Do not turn "buy a higher plan" into guidance for security abuse blocks. |
| Diagnostic ID | Filtered Request/Trace ID | Aids provider support investigations. | Keep raw tokens and sensitive user IDs out of trace IDs. |

### 4.2. Do Not Expose Everything Just Because You Can

A `429` must never disclose `"wafRuleId":"secret-rule-17"`, credential-stuffing thresholds, security fingerprints, other users' identities, or exact storage paths. Information needed by **legitimate consumers to back off** differs sharply from details helping attackers optimize evasion.

## 5. `Retry-After`: Syntax, Interpretation, and Limitations

Per RFC 9110, `Retry-After` supports **two formats**:

```http
Retry-After: 30
```

or:

```http
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

- The numeric form is a **non-negative decimal integer** in **seconds**—not milliseconds and not `"30s"`.
- The date form is an **HTTP-date**, not an ad-hoc ISO 8601 string.
- On `503`, it estimates when the service expects recovery; on `429`, it advises how long to wait under the active policy.
- It is a **scheduling hint**, not a reservation guaranteeing tokens or capacity when the client retries.

### 5.1. Example Pairing `Date` and `Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:04:30 GMT
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

In this example, the server-clock retry target sits 30 seconds after `Date`. Clients must account for **clock skew, network latency, and elapsed time**. If the date is already in the past, the client may consider retrying—while still honoring budgets, backoff, concurrency caps, and other policies.

### 5.2. When `Retry-After` Is Omitted

A `429` without `Retry-After` remains valid. Clients should apply **jittered exponential backoff**, retry caps, and operation deadlines per contract, or schedule against documented quota resets. Never infer "no header = retry immediately," as synchronized retries worsen overload.

### 5.3. When Values Are Malformed or Absurd

Values like `Retry-After: -5`, `Retry-After: 1500ms`, or unparseable dates **violate the defined syntax**. Clients should ignore invalid values and fall back safely. If a valid date lies far in the future, applications should respect **operation wait deadlines** and defer or notify users rather than blocking indefinitely.

Never pass negative or infinite delays into timers, and never let parse failures spin retry loops with zero delay.

## 6. Quota Hints and RateLimit Headers: What to Publish?

Many APIs emit vendor-specific headers such as:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795773900
```

**These are vendor-specific conventions**, not mandatory HTTP standard headers. `Reset` here is **assumed by the illustrative contract to be Unix epoch seconds**; other APIs use different units or semantics. Consumers **must never guess** that similarly named headers share identical formats.

### 6.1. Standardization Status as of November 2026

IETF HTTPAPI is developing the Internet-Draft **"RateLimit header fields for HTTP"** defining `RateLimit-Policy` and `RateLimit`. The draft dated **20/11/2026** (`draft-ietf-httpapi-ratelimit-headers-12`) uses **Structured Fields** and a quota-units/partition/time-window model. Because this is an **Internet-Draft rather than a published RFC at the time of writing**, syntax and compatibility may evolve; providers must check the current revision before adopting it.

Example per that draft:

```http
RateLimit-Policy: "burst";q=100;w=60
RateLimit: "burst";a=0;w=30
```

Within the draft's model, `q=100` denotes a quota of 100 units, `w=60` in policy denotes a 60-second window, and `RateLimit` reports remaining service units per draft-defined parameters. **Do not substitute reading the draft with assuming "`a=0` guarantees reopening in exactly 30 seconds"**: overlapping policies, system load, and other access rules may still apply.

If adopting these headers, publish exact version semantics and verify proxy/client behavior. Absent cross-party alignment, **`429` + `Retry-After` + clear error bodies** provide wide compatibility without forcing every client to parse a draft specification.

### 6.2. Questions to Answer When Publishing Quota Hints

1. Does `limit` count requests, cost units, bytes, or jobs?
2. Is reset an **absolute timestamp**, a relative delay, or merely an estimate?
3. Which policy do numbers reflect: minute, hour, day, burst, or account-wide?
4. Which tokens, tenants, or operations share that quota?
5. When multiple quotas apply, do headers show the **tightest active constraint** or all of them?
6. Is remaining count a point-in-time snapshot or an atomic reservation?
7. May clients schedule from these numbers, or are they observational only?
8. Do headers appear on both `2xx` and `429`, at gateways and apps, or only on selected endpoints?

**Publish precise figures only when you can define them cleanly.** Quota availability is dynamic; concurrent requests can change `remaining` right after a header leaves the server.

## 7. Internal Limiter Algorithms vs. Public Disclosure

Systems may use:

| Algorithm / Mechanism | High-Level Behavior | Considerations |
| --- | --- | --- |
| **Fixed window counter** | Counts requests in fixed intervals. | Simple to run; prone to boundary bursts. |
| **Sliding window** | Evaluates activity over a rolling interval. | Smoother over time; higher storage/compute cost. |
| **Token bucket** | Accumulates quota units at refill rate, allowing bounded bursts. | Must define capacity, refill rate, and cost weights. |
| **Leaky bucket / queue shaping** | Smooths workload into steady processing rate. | Builds queues; requires timeouts and rejections. |
| **Concurrency semaphore** | Rejects when active in-flight tasks hit cap. | Not equivalent to requests/minute; must release slots on exit. |
| **Adaptive overload protection** | Adjusts limits dynamically from CPU/latency/queue health. | Remaining counts fluctuate; avoid promising fixed resets. |

**No HTTP rule forces providers to publish internal algorithms.** Public docs should prioritize what consumers actually need: maximum allowances, scopes, units, load-reduction methods, key concurrency caps, and `429`/`503` handling. Sensitive security thresholds and anti-bot internals are often best withheld.

### 7.1. Burst Example

"60 requests/minute" can be misread as "strictly one request every second." Under a token bucket, callers may validly send a short burst within bucket capacity and then wait for refills. Fixed windows behave differently at boundaries. When consumers need steady pacing, providers should **publish pacing guidance** rather than a single aggregate number.

### 7.2. Never Turn Quotas into a Throughput Promise

Even with remaining quota, servers may return `503` during infrastructure overload or outages. "Quota remaining" never guarantees sufficient CPU, DB connections, or response capacity. Conversely, a healthy service can still return `429` to preserve fairness.

## 8. Limit Scopes: IP, Credential, User, Client, Tenant, and Operation

An integration API can layer limits across tiers:

```mermaid
flowchart TD
    A["Internet request"] --> B["WAF / IP-based abuse controls"]
    B --> C["Gateway: per client / API key"]
    C --> D["Resource server: per tenant / user / operation"]
    D --> E["Queue / worker: concurrency / cost budgets"]
    E --> F["Database / downstream capacity"]
    B -->|Over threshold| L1["429 or policy block"]
    C -->|Over threshold| L2["429"]
    D -->|Over threshold| L3["429"]
    E -->|No capacity left| L4["429 / 503 by source"]
```

| Scope | Benefits | Limitations |
| --- | --- | --- |
| **IP** | Curbs unauthenticated abuse at the outer edge. | Users share NAT; IPs change and do not prove identity. |
| **API key / OAuth client** | Meters usage per integration app. | One client app may serve many users/tenants. |
| **User** | End-user fairness. | Requires trusted identity; unavailable pre-auth. |
| **Tenant / partner** | Stops one customer from starving others. | Large tenants run many apps and workflows needing coordination. |
| **Operation / endpoint** | Gives heavy queries separate budgets, protecting workers. | Requires publishing operation groups and costs. |
| **Global capacity** | Prevents total system outage. | May require load shedding and `503` across callers. |

### 8.1. Use Only Trusted Identity Signals

Never scope tenant limits by a client-supplied `tenantId` in the body. Never trust Internet `X-Forwarded-For` headers unless arriving through a configured trusted proxy chain; otherwise callers spoof IPs freely. For OAuth tokens, verify issuer, audience, expiry, and claims before trusting `client_id` or `tenant` as authoritative.

### 8.2. Fairness Can Conflict with a Single Global Cap

If all tenants share one bucket, one noisy partner can block everyone else. Combine a **global capacity ceiling** with fair per-tenant quotas and priority tiers for critical operations—without exposing internal priority logic to unauthorized callers.

## 9. Authentication, Authorization, and Rate Limiting Do Not Replace Each Other

A valid token does not exempt callers from quotas; an invalid token does not mean servers should skip traffic controls.

| Issue | Primary Mechanism |
| --- | --- |
| Invalid/expired credential | Authentication, `401`, and appropriate challenge. |
| Caller lacks permission | Authorization, `403`/`404` per policy. |
| Valid caller exceeds quota | Rate limiting / quota enforcement, `429`. |
| Oversized payload | Size validation, `413`. |
| Caller probes account IDs or secrets | Abuse controls, rate limiting, safe error policies, monitoring. |
| Backend lacks workers/capacity | Overload protection, `503`, queues/circuit breakers. |

### 9.1. Rate-Limit Before or After Authentication?

Deploy a **pre-auth layer** (by IP/connection) to shield public endpoints and a **post-auth layer** (by client/user/tenant) to enforce real quotas. When a request carries both a bad token and exceeds limits, responses depend on check ordering and security policy; ensure differences never leak account, token, or sensitive policy details.

### 9.2. Login, Password Reset, and Public Endpoints

Authentication and recovery endpoints are prime targets for account enumeration. Enforce rate limits, anti-abuse checks, and consistent public messages when required by your threat model. Never return `"remainingLoginAttempts": 1` alongside exact lockout math to unauthenticated callers if that aids attackers.

Rate limiting is **one layer**, never replacing MFA, password hashing, source authentication, authorization, or contextual risk detection.

## 10. When to Reject Immediately, Queue, or Degrade Gracefully?

Not every request exceeding instant capacity needs the exact same response.

### 10.1. Reject Immediately

Suitable when caller quotas or costs are exceeded and the provider does not buffer requests:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json
```

Clients may treat operations as "unaccepted by the system" **under the contract when rejection is guaranteed prior to side effects**. Never infer that guarantee blindly from arbitrary network or gateway errors.

### 10.2. Accept Asynchronous Work

When an API uses a job queue and **actually accepted the task**:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/J-918
Content-Type: application/json

{"jobId":"J-918","status":"queued"}
```

`202` is not a rate-limit error; it means the server accepted the request, though execution remains unfinished and may still fail later. If the queue is full or the request was not accepted per contract, **never emit a fake `202`** just to stop client retries.

### 10.3. Controlled Graceful Degradation

For certain read APIs, providers may serve trimmed, cached, or partial representations **when contracted and transparent about freshness/completeness**. Never silently truncate collections while pretending a response is complete. In financial flows, omitting items can be far worse than returning an error.

## 11. Side-Effecting Operations: Avoiding Duplicates After `429`, `503`, and Timeouts

`GET` requests are normally safe under HTTP semantics, whereas `POST /orders`, `POST /payments`, or `POST /refunds` create side effects. Upon receiving an **explicit API `429`** contracted as "rejected prior to execution," clients can reschedule. However, when a gateway or proxy emits an error, downstream commit state may be unknown.

### 11.1. Distinguishing Four Cases

| Situation | What the Client Knows | Action |
| --- | --- | --- |
| Direct `429` guaranteed prior to acceptance | Request was not accepted per that guarantee. | Bounded retry after delay if still needed. |
| `503` from gateway or upstream | Service unavailable; **uncertain** whether downstream processed it. | Check idempotency/operation status before retrying `POST`. |
| Network timeout / connection drop after sending body | No reliable HTTP response. | Server may already have committed; reconcile before creating new operations. |
| `202` with job ID | Server accepted work per contract. | Poll or await webhook per docs; **never spawn a second job** while pending. |

### 11.2. Idempotency Keys Do Not Replace Rate Limits

An `Idempotency-Key` lets servers deduplicate retried requests of the same business operation when properly built, yet **does not waive quotas**, validate tokens, or permit unbounded new operations. Providers must document:

- Key scope/TTL and handling of key + different payload.
- Whether `429`-rejected calls consume quotas or idempotency records.
- Whether replaying an accepted operation returns stored results without double-charging quota.
- How concurrent in-flight duplicates are detected and answered.

Clients must **reuse the same key and payload for the same operation** across retries; minting a new key per attempt risks duplicate orders/payments if an earlier response dropped.

### 11.3. Retry Storms from Synchronized Consumers

If 10,000 clients all read `Retry-After: 30` and fire together at second 30, **thundering herds** occur. Providers should design sensible quota shaping and hints, while clients **never retry earlier than `Retry-After`** and add jitter within business deadlines.

## 12. Behaviors to Publish in API Documentation

A transparent rate-limit contract table:

| Item | **Illustrative** Specification |
| --- | --- |
| Policy | 120 read requests/minute per OAuth client, plus separate per-tenant quotas. |
| Unit | One summary `GET` counts 1 unit; export jobs draw from a separate budget. |
| Scope | Shared across `orders:read` endpoints by trusted client ID. |
| Burst | Short bursts permitted; consuming all 120 calls in one second not guaranteed. |
| Quota exceeded | `429`; may include `Retry-After` and stable Problem `type`/`code`. |
| Service overload | `503` even while caller has quota remaining. |
| Hints | `Retry-After`; quota headers where supported under versioned contract. |
| Reset timing | Not strictly promised if adaptive limiting applies; describe actual precision. |
| Blocked requests counted? | Specified explicitly per policy. |
| Async operations | `202` once job accepted; `429`/`503` if admission failed. |
| Retries | Jittered backoff, deadlines, same idempotency key for identical `POST`s if supported. |
| Limit increases | Plan/approval process instead of swapping tokens or IPs to evade policy. |

Numbers here are **not universal API norms**. Calibrate every limit to real traffic, threat models, backend capacity, customer tiers, and fairness.

### 12.1. Publishing Less Accurately Beats Publishing More Inaccurately

A multi-window system (10 req/s, 100/min, 10,000/day) may publish only primary policies and pacing guidance. Emitting `remaining=100` in a way that tricks clients into thinking 100 calls can fire immediately when the per-second window is empty misleads consumers. Always tie metrics clearly to their **policy/unit and window**.

## 13. Client Retries: Deadlines, Budgets, and Backoff

Well-behaved clients evaluate:

1. HTTP status and error classification rather than catching exceptions blindly.
2. Valid `Retry-After` headers when present.
3. **Jittered** exponential backoff when hints are absent or insufficient.
4. Maximum retry counts and **overall business deadlines**.
5. Method/operation safety, idempotency keys, and commit state.
6. Coordination across multiple workers sharing one tenant quota.
7. Graceful failure when retries exhaust: user notifications, deferred syncs, or controlled dead-lettering.

### 13.1. Conceptual Retry Logic

```text
If response is 429:
  if Retry-After is valid:
    do not retry before published delay
  else:
    use exponential backoff + jitter
  if retry budget or deadline exhausted:
    stop and report deferred/failed per contract

If response is 503 or 504:
  evaluate method, side effects, and operation status
  if safe to retry, apply bounded backoff
  if uncertain whether a POST committed:
    look up operation via idempotency key / business reference

If error is 400, 401, 403, 404, or 422:
  do not auto-retry verbatim merely because it is an HTTP error
  handle according to error code and remediation guidance
```

**Never sleep inside client HTTP request handlers if a scheduler or job queue is available.** For long sync jobs, persisting a "deferred until" timestamp frees connections, memory, and slots.

## 14. JavaScript: Parsing `Retry-After` and Bounded `GET` Retries

The code below illustrates an **idempotent `GET`** with explicit error rules and deadlines. Never copy it blindly for payment `POST`s.

```javascript
function parseRetryAfter(headerValue, nowMs = Date.now()) {
  if (!headerValue) return null;
  const value = headerValue.trim();

  // HTTP delay-seconds: non-negative decimal integer.
  if (/^[0-9]+$/.test(value)) {
    const seconds = Number(value);
    if (!Number.isSafeInteger(seconds)) return null;
    return seconds * 1000;
  }

  // RFC 9110 allows HTTP-date. Date.parse is runtime-dependent;
  // production requires a compliant HTTP-date parser and edge-case tests.
  const serverDateMs = Date.parse(value);
  if (!Number.isFinite(serverDateMs)) return null;
  return Math.max(0, serverDateMs - nowMs);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchSummaryWithRetry(url, token, options = {}) {
  const maxAttempts = options.maxAttempts ?? 4;
  const deadlineMs = Date.now() + (options.totalBudgetMs ?? 15_000);
  const maxDelayMs = 5_000;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    let response;
    try {
      response = await fetch(url, {
        method: "GET",
        headers: { Authorization: "Bearer " + token },
        signal: options.signal
      });
    } catch (err) {
      if (options.signal?.aborted) throw err;
      // Network error: retry GET only within budget.
    }

    if (response?.ok) return response.json();

    if (response && ![429, 503, 504].includes(response.status)) {
      throw new Error("HTTP " + response.status);
    }

    if (attempt === maxAttempts - 1) break;
    const remaining = deadlineMs - Date.now();
    if (remaining <= 0) break;

    // Full jitter: prevents synchronized wakeups after errors.
    const exponentialCap = Math.min(1000 * 2 ** attempt, maxDelayMs);
    const jitterDelay = Math.floor(Math.random() * exponentialCap);
    const hintMs = response
      ? parseRetryAfter(response.headers.get("Retry-After"))
      : null;
    const delay = Math.max(hintMs ?? 0, jitterDelay);
    if (delay >= remaining) break;
    await sleep(delay);
  }
  throw new Error("GET did not complete within retry budget");
}
```

### 14.1. Additional Production Requirements

- `fetch` has no default timeout; apply `AbortSignal`/deadlines per **individual attempt** and overall operation so calls cannot hang when callers omit signals.
- `Date.parse` is not a strict HTTP-date parser everywhere; validate format, factor in the `Date` header when present, and bound clock skew.
- `setTimeout` has runtime max-delay limits; clamp delays and offload long waits to persistent schedulers.
- This snippet does not coordinate `429`s across multiple workers via a **shared rate limiter**; multi-instance apps need shared quota coordination.
- On large error responses, consume or cancel response bodies properly per runtime to avoid leaking sockets.
- `Retry-After` may exceed the remaining deadline; **abort or reschedule** rather than firing early ahead of the server's hint.
- Never log tokens, PII-bearing error bodies, or credential headers in diagnostics.

### 14.2. When Not to Auto-Retry

When users click "Cancel order," "Refund," or submit side-effecting writes, `GET`-style retries are unsafe. Use **operation IDs**, idempotency keys, status lookups, and explicit policies—never a blind HTTP interceptor retrying all `429`/`503` responses regardless of method.

## 15. Server Side: Atomic Errors Without Miscounting or Data Leaks

A limiter may track quotas in a shared store (Redis/counter service or equivalent). Pseudocode:

```typescript
type RateDecision = {
  allowed: boolean;
  retryAfterSeconds?: number;
  publicPolicyCode?: string;
};

async function rateLimitMiddleware(req: Request, auth: AuthContext) {
  // auth already verified; tenant and clientId come from trusted sources.
  const scope = {
    tenantId: auth.tenantId,
    clientId: auth.clientId,
    operation: "orders-read"
  };

  // Atomic check + reserve units; avoids read-then-write races.
  const decision: RateDecision = await limiter.consume({
    scope,
    units: 1,
    policy: "orders-read"
  });

  if (!decision.allowed) {
    const retryAfter = clampRetryAfter(decision.retryAfterSeconds);
    return response(429, {
      headers: {
        "Content-Type": "application/problem+json",
        "Cache-Control": "no-store",
        ...(retryAfter !== null
          ? { "Retry-After": String(retryAfter) }
          : {})
      },
      body: {
        type: "https://api.shop.example/problems/rate-limit-exceeded",
        title: "Traffic limit exceeded",
        status: 429,
        code: "RATE_LIMIT_EXCEEDED"
      }
    });
  }
  return next(req);
}
```

**This is pseudocode**, not runnable production code. Address atomicity, concurrency, durability, clocks, and distributed stores; `clampRetryAfter` must follow published rules and never shrink delays below safe minimums computed by the limiter.

### 15.1. Atomic Check + Consume

Anti-pattern:

```text
1. GET counter=99
2. If < 100 then proceed
3. INCR counter
```

Two concurrent requests can both read 99 and pass, breaching the quota. For strict limits, use **atomic operations** or limiters with clear storage guarantees. When opting for approximations to lower latency, measure and document error margins and overload exposure.

### 15.2. Never Leak Concurrency Slots on Process Failures

For concurrency caps, release slots on completion, timeouts, and failures; use leases/TTLs/fencing as needed so crashed workers do not hold slots forever. Windowed rate counters and concurrent-job semaphores serve different purposes—never overload one counter for both.

### 15.3. Emit Delay Hints Only When Grounded

If the limiter knows roughly 20 seconds remain before refill, `Retry-After: 20` is useful. During unpredictable overload without reliable forecasts, **do not fabricate exact numbers**; omit the header so clients use backoff, or publish policy-based estimates.

## 16. Gateways, CDNs, Proxies, and Multiple `429` Sources

Layered request path:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as Application
    participant D as Database
    C->>G: GET /orders + token
    alt Edge limit exceeded
      G-->>C: 429 + Retry-After + contracted problem
    else Passed gateway
      G->>A: Forward request
      alt Tenant quota exceeded
        A-->>G: 429 + app error code
        G-->>C: 429 per unified contract
      else Service overload
        A->>D: Query
        D--xA: Unavailable / overloaded
        A-->>G: 503 per policy
        G-->>C: 503 + Retry-After if available
      end
    end
```

Each layer can have **distinct meters and scopes**. Gateways must not blindly overwrite origin `Retry-After` headers with shorter values from policies they do not understand, nor concatenate duplicate `Retry-After` headers into unparseable strings. Establish **precedence rules** when multiple layers emit quota hints or error bodies.

### 16.1. Header Presence Does Not Prove Trusted Origin

Handle `X-Forwarded-For`, `X-API-Key`, token claims, and `X-Tenant-ID` strictly per trust boundaries. If the gateway injects `X-Tenant-ID` post-auth, the backend must ensure external clients cannot spoof it directly from the Internet. Never let attackers mint fresh quota identities via arbitrary body fields.

### 16.2. `Retry-After` Can Originate from Intermediaries

A `429` can come from a CDN before the application ever sees the request. Clients must not infer "the backend saw my request and rejected it cleanly" from status alone. For `POST` calls, if gateways also perform internal retries, commit visibility grows even more nuanced—requiring **idempotency at the side-effect boundary** and explicit timeout contracts.

## 17. Error Body: Problem Details and Fields to Keep Stable

`application/problem+json` Problem Details per RFC 9457 typically includes:

| Member | Meaning | Rule |
| --- | --- | --- |
| `type` | URI identifying the problem type. | Keep stable if consumers branch on it. |
| `title` | Human-readable summary. | Do not use as a machine identifier. |
| `status` | HTTP status mirrored in body. | Must match the actual response status. |
| `detail` | Instance-specific explanation. | Never expose WAF rules, secrets, or other users. |
| `instance` | URI reference identifying this occurrence. | Not automatically a public `GET` endpoint; consider privacy. |
| `code` | Example app-specific error code. | **Extension**, optional in RFC. |

Suggested catalog:

| App Code | HTTP | Meaning | Auto-Retry? |
| --- | --- | --- | --- |
| `RATE_LIMIT_EXCEEDED` | `429` | Caller exceeded short-term rate policy. | Yes, after delay within budget. |
| `QUOTA_EXHAUSTED` | `429` or contracted status | Long-term/plan quota depleted. | Do not rapid-retry; await reset or resolve quota. |
| `CONCURRENT_OPERATION_LIMIT` | `429` | Too many active jobs in scope. | After active jobs finish / per hint. |
| `SERVICE_OVERLOADED` | `503` | Service temporarily overloaded. | Safe bounded retry per deadline/idempotency. |
| `REQUEST_BODY_TOO_LARGE` | `413` | Request content exceeds limit. | Shrink payload; never retry verbatim. |
| `QUERY_COST_EXCEEDED` | `400`/`422` by design | Syntactically valid query breaches cost policy. | Reduce depth/fields/expansion. |

**A boolean `retryable` field in JSON is insufficient on its own**: an operation safe to retry on `GET` is unsafe on `POST` without idempotency. Clients must combine status, error code, method, operation state, and deadlines.

## 18. Responses for Size or Cost Violations Differ from Rate Limits

### 18.1. `413 Content Too Large`

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/body-too-large",
  "title": "Request body exceeds supported size",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE"
}
```

Remediation is shrinking payloads, switching to supported upload flows, or adjusting contracts. When a size restriction is **only temporary**, RFC 9110 lets servers send `Retry-After` indicating when resending may succeed. Never expect a 10 MiB payload to pass 30 seconds later when the hard ceiling is permanently 2 MiB.

### 18.2. `431 Request Header Fields Too Large`

Oversized tokens, excessive cookies, or bloated headers exceeding gateway limits trigger `431`. Clients should trim extraneous headers/cookies safely or use properly sized tokens/profiles; **never truncate token signatures**, which invalidates credentials.

### 18.3. Excessive Query Cost or Page Size

```text
GET /v1/orders?limit=100000&expand=customer.orders.items.product
```

When a request breaks max `limit` or expansion-depth allowlists, a **validation error `400`/`422`** fits better than `429`. `429` governs traffic/quotas, not a catch-all label for expensive inputs. Never silently return a truncated page pretending to be complete.

## 19. Security and Privacy of Limit Disclosures

Quota hints can reveal more than intended:

- Other users' or tenants' traffic levels if counters are shared.
- Activity timing, such as whether an account recently used the API.
- Thresholds for account enumeration, login throttling, CAPTCHA, or fraud rules.
- Exact reset timing and partitioning schemes attackers could game.
- Identifying details if raw partition/key identifiers appear in headers.

**Expose only metrics the caller is authorized to see and needs for pacing.** Publish the **caller's own** quotas, use public policy names, and withhold reasons derived from secret security rules.

### 19.1. `429` Can Also Create an Account-Enumeration Oracle

If password-reset calls for existing emails return `429` after three tries while non-existent emails keep returning `200`, responses reveal account existence. On sensitive endpoints, threat-model **limiter scoping, status codes, bodies, timing, and cross-account behavior**.

### 19.2. Never Expose Raw Backend Internals

Avoid error bodies like:

```json
{
  "internalRedisKey": "tenant:client:ip:... ",
  "wafRuleName": "special-bot-detection",
  "databaseShard": "orders-primary-4",
  "rawAccessToken": "<redacted>"
}
```

That is an **illustrative anti-pattern**. Even echoing `<redacted>` alongside internal credential field names in responses is unnecessary. Keep operational diagnostics inside permission-gated internal systems, not public error contracts.

## 20. OpenAPI 3.1: Documenting `429`, `503`, `Retry-After`, and Problem Details

The snippet below **does not prescribe global quotas for all APIs**; it models responses and expectations for one endpoint:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: List orders
      description: >
        Rate limits may apply per OAuth client and tenant.
        429 may include Retry-After as delay-seconds or HTTP-date.
        Clients should apply jittered backoff within retry budgets.
        503 indicates temporary unavailability even with quota remaining.
      responses:
        "200":
          description: Page of orders returned successfully
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
        "429":
          description: Caller exceeded published traffic limits
          headers:
            Retry-After:
              description: >
                Non-negative seconds or HTTP-date before retrying.
                Header may be absent.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Service temporarily unavailable
          headers:
            Retry-After:
              description: Advisory retry wait time if available.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: API-specific extension.
```

OpenAPI **does not implement limiters**, specify all policy scopes/algorithms, or guarantee gateways actually forward `Retry-After`. Enforce, monitor, and test these rules on **live HTTP paths**. If exposing draft rate-limit headers, document the draft version, syntax, and fallback rules for unsupported clients.

## 21. User Experience: Defer Work Instead of Merely Showing Errors

Not all consumers are background daemons. Mobile apps, admin portals, and partner CLIs need graceful state handling.

| Use Case | UI / Consumer Behavior to Consider |
| --- | --- |
| Auto-refreshing lists | Back off refresh intervals; keep stale data with freshness indicators if allowed by policy. |
| Users rapidly typing searches | Debounce/cancel redundant requests; surface sensible retry feedback. |
| Large report downloads | Offer async jobs or scheduled exports instead of immediate retries. |
| Partner batch sync | Queue with `Retry-After`/backoff, idempotency, and deadlines. |
| Payments / refunds | Show "verifying status" and reconcile operations before resending. |
| Daily quota exhausted | Display allowance status and upgrade/support path rather than spinning a 1-second retry loop. |

### 21.1. Never Present Countdowns as Guarantees

When receiving `Retry-After: 30`, UIs should say "You can try again in about 30 seconds" rather than "Guaranteed to succeed in 30 seconds." Limits may tighten under load or other policies may still constrain the user. Avoid prompting users to hammer retry every second.

### 21.2. Never Lose User Input

If a user fills out a long form and hits `429`, retain unsent form data (per data-protection and retention rules) and provide a safe retry path. Never mark the request succeeded or silently discard input when deadlines expire.

## 22. Observability, Monitoring, and Policy Refinement

Providers must track **exact rejection categories**:

| Metric | Question Answered |
| --- | --- |
| `429` by endpoint/policy | Which policies throttle most, and which consumers are affected? |
| `503` by service/zone | Is overload cascading across zones? |
| Latency p50/p95/p99 | Are limits shedding load enough to protect admitted-request SLOs? |
| Accepted/rejected units | Are quotas metered in the right units and scopes? |
| Burst/throttled queue depth | Are queues growing unbounded or holding jobs past deadlines? |
| Retry amplification | How many HTTP attempts does one business request generate across tiers? |
| Idempotency duplicate rate | Are side effects duplicating or key+payload mismatches spiking? |
| `Retry-After` compliance | Are clients honoring delays or retrying synchronously? |
| Limiter storage health | Are counters/leases hitting errors, skew, or races? |
| Abuse indicators | Are callers enumerating accounts, scanning IDs, or rotating tokens anomalously? |

**Watch cardinality and privacy:** never use raw access tokens, emails, phone numbers, user IDs, or payloads as unbounded metric labels. Logs need correlation IDs, policy codes, and permitted diagnostics. Detailed audits may be needed separately with strict access and retention controls.

### 22.1. Do Not Optimize `429` Rates Down to Zero

`429`s are not inherently bugs—they show limiters are **protecting fairness**. Better metrics are **admitted-request SLOs, blocked abuse rates, legitimate clients impacted, retry amplification, backend cost, and recovery speed**.

Raising quotas just to cut `429` counts while driving up `503`s and DB timeouts makes overall reliability worse.

## 23. Testing Overload Responses and Retries

| Test | Setup | Expectation |
| --- | --- | --- |
| Basic rate limit | Exceed one client's quota | `429` with right error code; rejected action does not execute per contract. |
| Within quota | Requests inside bounds | Never falsely rejected; outputs honor permissions. |
| Burst | Short burst per configuration | Honors policy; races never exceed promised caps. |
| Multi-tenant | Tenant A exceeds quota | Tenant B unaffected when isolated per design. |
| Concurrent requests | Parallel calls racing one quota | Atomic check-consume or error within published bounds. |
| Per-IP behind NAT | Multiple users sharing one IP | Evaluate false positives and fairness. |
| Spoofed credentials | Client fakes `X-Forwarded-For`/`tenantId` | Cannot create unauthorized quota identities. |
| `Retry-After` seconds | `Retry-After: 30` | Client waits at least the advised delay. |
| `Retry-After` HTTP-date | Valid date and clock skew | Safe parsing; no negative delays or infinite retries. |
| Malformed header | `Retry-After: foo` | Falls back to jittered backoff without crashing. |
| Missing header | `429` without `Retry-After` | Client still backs off instead of tight-looping. |
| Thundering herd | 1,000 clients receive `429` together | Jitter/shared limiters prevent synchronized spikes. |
| `503` overload | DB/worker pool saturated | Responds with `503`; limiter does not mask underlying failure. |
| `413`/`431` | Oversized payload/headers | Proper status returned, not misclassified as quota exhaustion. |
| Gateway response | Edge emits `429` before app | Matches contract body/headers or client falls back safely. |
| `POST` timeout | Commit succeeded before response dropped | Client retries idempotently without duplicate orders/payments. |
| `202` async | Job already accepted | Polled rather than resubmitted as new work. |
| Introspection/cache | Invalid token or differing scope | Never borrows another client's quota identity or cached data. |
| RateLimit draft | Headers per chosen draft | Client parses selected version and degrades cleanly if absent. |
| Security/privacy | `429` on login/recovery | Never leaks account existence or private limiter keys. |
| Regression | Deploying updated limiter | Status/schema/semantics remain backward-compatible for older clients. |

### 23.1. Test End-to-End, Not Counter Unit Tests Alone

A limiter unit test returning `allowed=false` does not prove the gateway emits `429` or Problem Details matches schema. Test **across the real HTTP stack** under concurrency—especially behind CDNs, API gateways, service meshes, and multi-region setups.

### 23.2. Overload Testing Must Not Harm Shared Environments

Run controlled load tests in authorized environments with total-request caps, deadlines, test accounts, and abort switches. Never use real production tenants or sensitive payloads to "test limiters" without an approved safety plan.

## 24. Case Study: Order Sync Triggering a Retry Storm

### 24.1. Context

A partner syncs `GET /orders?updatedAfter=...` every 2 seconds across 20 workers. The API enforces 120 requests/minute across the entire client application. Each worker runs its own retry handler: on `429`, retry immediately up to 5 times.

In minute one:

1. 20 workers generate ~600 baseline requests/minute.
2. The API starts returning `429`.
3. Every worker retries instantaneously, multiplying concurrent traffic.
4. Gateways, logs, and backends burn resources processing rejected calls.
5. `503` errors begin surfacing as shared pools saturate.
6. Monitoring shows only "HTTP errors spiking," conflating policy `429`s with capacity `503`s.

### 24.2. Contract and Design Flaws

- Provider emits bare `429` without backoff guidance or `Retry-After`.
- Quota docs fail to clarify **per-client-application** scope, so each worker assumes its own allowance.
- Client retries verbatim with zero delay, zero jitter, and no shared rate limiter.
- Dashboards fail to separate quota exhaustion from service overload.
- Consumer uses rapid polling instead of cursor checkpoints, batching, or webhooks if offered.

### 24.3. Redesign

**Provider:**

- Publish limits **per client application**, including units, window precision, and endpoint groups.
- Return `429` with stable Problem Details codes plus `Retry-After` when a reasonable estimate exists.
- Maintain infrastructure overload protection returning `503` for shared capacity saturation.
- Enforce atomic quota checks scoped properly across instances.
- Emit metrics separating `429` by policy and cause without leaking tokens or tenant PII in labels.

**Consumer:**

- Coordinate all 20 workers through **one shared rate limiter/scheduler**.
- Sync via cursors/checkpoints, eliminate redundant polling, and use pagination.
- On `429`, honor `Retry-After`, add jitter if helpful, and stop at retry budgets.
- On `503`, apply circuit breakers, backoff, and health-aware retries.
- Retry side-effecting `POST`s only with idempotency and reconciliation.
- Never rotate multiple API keys or IPs to circumvent agreed quotas; request a capacity upgrade instead.

### 24.4. Target Outcome

Traffic matches actual sync demand; occasional `429`s no longer snowball into retry storms. The provider protects stability while giving consumers clear signals to self-throttle, and dashboards cleanly separate **caller limits** from **service overload**.

## 25. Practice Exercises

**Exercise 1 — Choosing Status.** An API caps Client A at 100 requests/minute; Client A sends its 101st request in the window while the service is healthy. Prefer `429` or `503`? Why?

**Exercise 2 — Global Overload.** Database connections run out, forcing temporary rejections across all callers. Is `429` per client better than `503`?

**Exercise 3 — Time Header.** Is `Retry-After: 15` in seconds or milliseconds? Is `Retry-After: 15s` valid?

**Exercise 4 — HTTP-Date.** A response includes `Date: Fri, 27 Nov 2026 10:04:30 GMT` and `Retry-After: Fri, 27 Nov 2026 10:05:00 GMT`. How should the client interpret it? Is success guaranteed afterward?

**Exercise 5 — Missing Header.** A client receives `429` with no `Retry-After`. Should it retry immediately in a tight loop? Propose proper behavior.

**Exercise 6 — Scoped Quotas.** One OAuth client runs 10 workers sharing a 120 calls/minute cap. Does each worker get 120 calls/minute? How should it pace calls?

**Exercise 7 — Oversized Request.** A client uploads 8 MiB to a 2 MiB endpoint. Use `429` or `413`? Does sending `Retry-After: 30` help if the 2 MiB cap is fixed?

**Exercise 8 — Daily Quota.** The API returns `429 QUOTA_EXHAUSTED` when daily quota runs out. The client retries every second. What is wrong, and what should docs clarify?

**Exercise 9 — Retrying `POST`.** A client sends `POST /payments` and hits a gateway `504` after upstream already committed payment. Should it mint a new idempotency key and re-`POST`?

**Exercise 10 — `202`.** The API accepts a job, returning `202` with `jobId`. After 10 seconds the worker isn't done. Should the client `POST` again or poll the job?

**Exercise 11 — Quota Headers.** An API emits `X-RateLimit-Reset: 1795773900` without stating units. May the client assume epoch milliseconds?

**Exercise 12 — Draft Spec.** As of 27/11/2026, what is the status of IETF's `RateLimit`/`RateLimit-Policy` fields? Should every consumer be forced to rely on them as finalized standards?

**Exercise 13 — Security.** A recovery endpoint returns different remaining quotas for existing vs. non-existent emails. What is the risk, and how should scopes/headers/errors change?

**Exercise 14 — Concurrency.** How does a 5-concurrent-jobs cap differ from 100 requests/minute? What happens if a worker crashes without releasing a slot?

**Exercise 15 — Disclosure.** A provider wants to return the Redis key name, WAF rule ID, and another tenant's request count in `429` to help debugging. Should it? What should it return instead?

**Exercise 16 — Caching.** May a shared cache store a `429` response to serve to other callers? Why is `Cache-Control: no-store` still useful?

<details>
<summary>Answer Hints</summary>

1. `429` fits because the client breached its allocated policy; `503` indicates temporary service unavailability from overload or maintenance, not a per-caller limit.
2. `503` reflects the true root cause; `429` should not disguise shared overload as individual client quotas.
3. `15` means **15 seconds**; `15s` violates RFC 9110 `delay-seconds` syntax.
4. Suggests waiting 30 seconds relative to `Date`; advisory only, as quotas and capacity shift. Factor in clock skew/latency and obey deadlines.
5. Apply jittered exponential backoff with retry caps/deadlines; for long-term quotas, reschedule or notify instead of spinning indefinitely.
6. No, when scoped **per client application**. Workers must share a token bucket/scheduler or central coordination.
7. `413 Content Too Large`; retrying 30 seconds later will not make an 8 MiB payload fit a fixed 2 MiB cap. Shrink or chunk the payload if supported.
8. Daily quotas do not replenish in seconds. Clients need reset policies, upgrade options, and schedules; halt fast retries.
9. No. A timeout/`504` does not prove uncommitted state; reuse the same idempotency key/operation ID to look up and reconcile before safe retries.
10. Poll `/jobs/{id}` or await webhooks per contract rather than spawning duplicate jobs while async work runs.
11. No. `X-RateLimit-*` are provider-specific conventions; providers must document units, semantics, and policy scope.
12. An evolving **Internet-Draft**, not yet a finalized RFC as of the stated date. Can be adopted by versioned contract with clean fallbacks while tracking revisions.
13. Enables account existence inference via quota/timing differences. Apply threat modeling, uniform public responses, non-leaking scopes, and rate limits/monitoring.
14. Concurrency counts **simultaneously active** tasks; rate limits count requests/quota over an interval. Leaked slots permanently stall callers unless guarded by leases/timeouts/recovery.
15. Never expose internal keys, rules, or other parties' quotas. Return public problem types/codes, delay hints, and redacted correlation IDs; keep details in authorized support channels.
16. RFC 6585 forbids caching `429`; `no-store` reinforces policy against misconfigured intermediary caches, especially when bodies carry caller-specific context.

</details>

## 26. Checklist for Designing and Integrating Overload Responses

1. **Classify causes:** rate, quota, concurrency, size, query cost, abuse, or global overload?
2. **Right status codes:** `429`, `503`, `413`, `431`, or validation codes matching semantics rather than one catch-all code.
3. **Scope rules:** IP/client/user/tenant/operation/global; do keys come from trusted sources?
4. **Units:** requests, cost units, bytes, or jobs; do rejected/replayed calls count toward quotas?
5. **Timing:** windows/bursts/resets documented well enough for client pacing without false promises on adaptive limits?
6. **Responses:** `Retry-After` included when helpful in valid seconds or HTTP-date without fabricated estimates?
7. **RateLimit hints:** if using vendor-specific or draft headers, are version, semantics, optionality, and fallbacks documented?
8. **Error contract:** stable `type`/`code`, safe `detail`, no leaked internal thresholds, secrets, or other tenants' counters?
9. **Retry policies:** retry budgets, deadlines, jitter, cross-worker coordination, and deferred-work persistence?
10. **Side effects:** `POST`/`PUT`/`PATCH`/`DELETE` protected with deduplication, idempotency, operation states, and timeout handling?
11. **Async:** `202` emitted only upon genuine acceptance; job IDs and status endpoints clearly defined?
12. **Gateways:** CDN, WAF, API gateway, and app aligned on statuses, headers, and correlation without stripping origin `Retry-After`?
13. **Authorization:** limiters never replace auth/authorization or trust spoofed identity/tenant headers?
14. **Privacy:** `429`s, quota hints, timing, and logs never reveal account existence or other tenants' behavior?
15. **Storage/concurrency:** atomic consumption, distributed counters, lease recovery, and timeouts race-tested?
16. **Capacity:** global overload protections, circuit breakers, load shedding, and accurate `503`s in place?
17. **Testing:** tested under authorized concurrent load, gateway errors, retry storms, malformed headers, and policy updates?
18. **Observability:** `429` tracked by policy, `503` by capacity, plus retry amplification, SLOs, and impact on valid callers?
19. **Compatibility:** quota/status/header changes checked against legacy clients with advance rollout notices?
20. **UX:** callers given actionable recovery or deferral paths without losing user data or looping forever?

## 27. References and Conclusion

- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` and `431 Request Header Fields Too Large`; caching prohibition on `429`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Retry-After`, `503 Service Unavailable`, `413 Content Too Large`, `504 Gateway Timeout`, and method semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching directives and HTTP response reuse rules.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json` error structure and extensions.
- [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): Structured Fields syntax usable by newer header proposals; **not an RFC defining quota headers**.
- [IETF Internet-Draft draft-ietf-httpapi-ratelimit-headers-12 (20/11/2026)](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-ratelimit-headers-12): proposed `RateLimit` and `RateLimit-Policy`, still an Internet-Draft at the time of writing.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): documenting response statuses, headers, and error schemas.
- [OWASP API Security Top 10 (2023) — API4 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): protecting APIs from unrestricted resource consumption.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): guidance on REST API security, inputs, authentication, and operational controls.

**Key Takeaway:** **`429`** signals caller limit breaches; **`503`** signals temporary service unavailability; **`Retry-After`** guides retry pacing **without guaranteeing** future success. A sound API contract discloses clear **scopes, units, policies, error codes, recovery paths, and retry rules** without exposing sensitive security internals. Clients must apply **jittered backoff, retry budgets, and idempotency** so API protection never escalates into a secondary traffic crisis.
