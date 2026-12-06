# 429, Retry-After, and Responses When Exceeding Quotas

## 1. When an API Functions Normally Yet Cannot Accept Every Request

In a REST API, not every request with a valid URI, HTTP method, JSON, and access permission can be processed immediately. One client may send too many requests in a short window; many clients may create simultaneous traffic spikes; or a scarce resource such as a database, payment gateway, or report generator may reach capacity limits.

To express that **the caller exceeded an applied rate limit or quota**, HTTP provides **429 Too Many Requests**. The server may also return a **Retry-After** header suggesting when the caller should try again. The API contract should tell the client:

1. Was the current request **processed or rejected**?
2. Is the limit tracked **by user, API key, tenant, IP address, endpoint, operation cost, or service-wide**?
3. When can it retry, and how must the client **throttle its sending rate**?
4. If the request creates or mutates data, is retrying **safe against duplicate operations**?
5. How can clients track quotas, receive warnings, or request higher tiers?

This lesson belongs to the **Status Codes** chapter of the **INTEGRATION_API_REST** module, connecting HTTP semantics with resource and URI design, methods, clear response contracts, idempotency, caching, authn/authz, OpenAPI, and Java/Spring testing. The goal is designing an API that is **fair, predictable, and resilient under heavy load**.

> **Principle:** **429** indicates a limit has been applied to the caller or request group. **Retry-After** is a helpful wait hint, not a guarantee that the next attempt will definitely be accepted.

## 2. Exact Semantics of 429 Too Many Requests

RFC 6585 defines **429 Too Many Requests** to indicate the user/client has sent **too many requests in a given amount of time**. "User" here is a policy concept: depending on the API, it can mean a logged-in user, tenant, API key, device, IP address, or traffic bucket.

### Basic 429 Response

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "You have exceeded the report generation quota. Please reduce request frequency.",
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

This response tells the caller the request was rejected due to a limit; **30** is the number of seconds the server suggests waiting before trying again. A **Problem Details** body lets clients classify errors systematically. Here **Cache-Control: no-store** merely reinforces the intent not to cache; RFC 6585 itself already mandates that **429 responses must not be stored by HTTP caches**.

### Things to Remember

| Property | Interpretation Rule |
|---|---|
| Status code | **429** belongs to **4xx**, indicating the request exceeded an applied quota/rate limit |
| Body | Should give enough details for the client to understand the limit and adjust; no mandatory 429-specific schema |
| Retry-After | **May** be sent with 429; not a mandatory header on every 429 |
| Counting limits | HTTP does not prescribe a single counting algorithm or limit scope |
| Caching | **429 responses must not be stored by HTTP caches** per RFC 6585 |
| Access rights | 429 does not replace 401/403 and does not imply the client is authorized for the resource |
| Business state | 429 does not mean a previous request completed, nor guarantee retries are safe |

If an API enforces a **daily/monthly quota policy**, publish reset schedules, usage allowances, and upgrade rules clearly. A request rejected because the **monthly quota** is exhausted may still return 429 per API policy, yet hinting "retry in 1 second" would be misleading.

### 429 Is Not a Complete Defense Against Attacks

Rate limiting aids resource protection and fairness among users, yet you still need **authentication, authorization, network/WAF protection, abuse controls, overall quotas, and monitoring**. Never expose sensitive account data, another caller's usage, or internal architecture in error bodies.

## 3. Distinguishing 429 from Nearby Status Codes

| Scenario | Usually Appropriate Code | Meaning and Action |
|---|---|---|
| An API key exceeds 100 requests/minute | **429** | Slow down; may wait per Retry-After |
| A tenant uses up report generation allowance per policy | **429** if the API's quota model defines it so | Check reset schedule/plan upgrade or wait for next window |
| Entire service lacks capacity or is in maintenance | **503 Service Unavailable** | Service availability error; may include Retry-After |
| Missing valid credentials for a protected endpoint | **401 Unauthorized** | Re-authenticate; 429 does not replace authentication |
| Authenticated yet lacking permission to use feature | **403 Forbidden** | Needs permission/policy; waiting will not grant permission |
| An update conflicts with resource state | **409 Conflict** | Resolve business conflict |
| If-Match precondition fails | **412 Precondition Failed** | Fetch new ETag/state and resolve conflict |
| Payload invalid under business rules | **422 Unprocessable Content** if used in contract | Fix data; retrying identical request usually fails |
| Async report creation durably persisted | **202 Accepted** | Request accepted for later processing; not 429 |

**503 and 429 can coexist in one system.** For instance, the API gateway returns 429 when a tenant exceeds its personal limit; when the production database cannot accept more requests even though the tenant has quota left, the app layer may return 503. Both can carry **Retry-After**, yet causes and operational handling differ.

Never use **429 for all capacity errors** because clients need to know when to throttle themselves per policy vs. when the service suffers a broad outage. Conversely, once a rate limit is enforced on a specific client, returning 500 tricks clients into thinking the server crashed and may trigger aggressive retries.

## 4. Quotas, Rate Limits, and Concurrent Requests

Different limits serve different goals:

| Limit Type | Example | Primary Effect |
|---|---|---|
| **Rate limit** | 60 requests/min/API key | Smooths request pacing over time |
| **Burst limit** | Max 20 requests clustered in a brief window | Absorbs small bursts, blocks huge spikes |
| **Aggregate quota** | 10,000 operations/day/tenant | Controls total consumption per billing cycle |
| **Concurrency limit** | Max 5 reports running concurrently/tenant | Protects expensive processing resources |
| **Global safety limit** | Max 500 writes/sec cluster-wide | Protects databases, downstreams, or shared spend |
| **Weighted limit** | GET costs 1 unit; report creation costs 10 units | Reflects unequal resource consumption |

An API can enforce **multiple limits simultaneously**. For example, a user may have daily quota left yet exceed the instantaneous burst limit; rejected requests still return 429. Contracts should explain **which limit was hit** as helpfully and safely as possible.

### Identifying the Caller Accurately

In authenticated systems, prefer trusted identifiers from **API keys, user IDs, tenant IDs, or service identities**. On unauthenticated endpoints, limit by IP or device combined with anti-abuse policies. Behind reverse proxies, **never blindly trust client-supplied X-Forwarded-For headers**; use only values normalized by a trusted proxy.

Rate limiting solely by IP can unfairly block many users behind shared NAT. Conversely, relying solely on API keys leaves unauthenticated auth endpoints exposed. You may need **coarse limits at the edge** and **per-tenant/user limits in the API**, each layer with clear purpose, thresholds, and owners.

## 5. Retry-After: Syntax, Semantics, and Limits

Per HTTP Semantics (RFC 9110), **Retry-After** indicates how long the client should wait before sending a follow-up request. It has **two valid formats**:

1. **delay-seconds:** non-negative decimal integer in **seconds**.
2. **HTTP-date:** absolute timestamp formatted as an HTTP date.

### Delay-Seconds Format

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

**Retry-After: 60** means the server suggests waiting **60 seconds**, not 60 milliseconds and not a Unix timestamp. Never use **Retry-After: 0.5** as a standard value because delay-seconds must be a **non-negative integer**. If policy permits sub-second waits, design a response contract matching header precision.

### Absolute Timestamp Format

~~~http
HTTP/1.1 429 Too Many Requests
Date: Wed, 18 Nov 2026 09:30:00 GMT
Retry-After: Wed, 18 Nov 2026 09:31:00 GMT
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

The example suggests retrying after **09:31:00 GMT**, 60 seconds after Date. Clients must **parse HTTP dates**, avoiding local-timezone confusion or ad-hoc date formats. Account for clock skew between client/server and network transit latency.

### When Should Retry-After Be Returned?

- There is a fairly deterministic **reset window**, such as fixed per-minute limits.
- You can compute the **earliest time** when new tokens or slots are expected.
- The server or downstream is under maintenance/temporary overload with a reasonable recovery estimate.

If the API does not know when quota will replenish (e.g., quota exhausted until an admin upgrades the plan), do not invent a short wait time. Either **omit Retry-After**, returning an error with a clear code and doc link, or send the true known reset timestamp.

### Retry-After Is Not a Reservation

Even after waiting the full duration, the next request may still get 429 because **other clients consumed capacity**, multiple limits are active simultaneously, or service capacity shrank. Clients must maintain a **retry budget**, apply **backoff with jitter**, cap total wait time, and display clear UI states.

This header can also appear on **503 Service Unavailable** and other HTTP contexts such as redirects; never hardcode logic assuming "Retry-After present definitely means 429."

## 6. Quota-Describing Headers and Response Contracts

Alongside Retry-After, many APIs expose remaining quota or reset time. Naming conventions vary, such as **RateLimit-Limit**, **RateLimit-Remaining**, **RateLimit-Reset**, or vendor **X-RateLimit-*** headers.

**Rate-limit headers are neither universally present nor guaranteed to share identical semantics across APIs**; publish format, units, and which limit is reflected. When implementing, follow the exact spec/proxy version you use instead of assuming names are interchangeable.

Illustrative example of **a self-published API contract**:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "The limit of 100 requests in the active window has been exhausted.",
  "code": "RATE_LIMIT_EXCEEDED",
  "limitScope": "api-key"
}
~~~

In **this contract example**, Limit represents the advertised limit, Remaining is remaining allowance, and Reset is defined in seconds until reset. If an API uses another RateLimit header set or format, **never infer semantics from header names alone**. When multiple limits exist (per second, minute, day), specify which limit those values represent and what happens when another limit triggers.

### Using Problem Details for Both Machines and Humans

Standard **Problem Details** fields are **type**, **title**, **status**, **detail**, and **instance** when relevant. APIs can add extensions such as **code**, **limitScope**, **requestId**, or doc links.

A helpful convention:

| Field | Example | Purpose |
|---|---|---|
| **type** | URI describing error type | Clients classify consistently by stable error |
| **title** | Too Many Requests | Short summary |
| **status** | 429 | Mirrors HTTP status |
| **detail** | "Limit of 100 requests/min exhausted." | Human-friendly explanation; reveals no internals |
| **code** (extension) | RATE_LIMIT_EXCEEDED | Client branches independent of localized detail |
| **limitScope** (extension) | tenant | Aids fair throttling if safe to expose |
| **requestId** (extension) | req-8a21 | Log lookup and support |

Never embed **raw API keys, internal addresses, other users' IDs, database schemas, or secrets** in error bodies. Clients should prioritize **status/code/type** for logic and use **detail** for display and controlled debugging.

### CORS and Reading Retry-After in Browsers

If a web frontend calls an API cross-origin, 429 responses also need **valid CORS headers** so JavaScript can read status and body. **Retry-After** is not automatically exposed to JavaScript in every browser request; if the frontend needs to read it via **fetch**, include it in **Access-Control-Expose-Headers** per policy.

~~~http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, RateLimit-Remaining
Vary: Origin
Retry-After: 30
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

This example assumes the origin is on the server's allowlist. **CORS does not replace authentication/authorization**, and preflight OPTIONS requests must follow their own policy so browsers are not blocked before sending the actual request.

## 7. Choosing a Rate-Limiting Algorithm

No single algorithm fits every workload. Each trades off accuracy, fairness, burst absorption, state storage overhead, and operational complexity.

| Algorithm | How It Works | Pros | Trade-offs to Watch |
|---|---|---|---|
| **Fixed window** | Counts requests in fixed intervals, e.g., per minute | Simple to understand and implement | Allows double bursts straddling window boundaries |
| **Sliding window log** | Stores timestamps of requests in a sliding interval | Accurate sliding window | High memory/write overhead at high traffic |
| **Sliding window counter** | Estimates rate from adjacent window counts | Much less state than logs | Approximation error depending on interpolation |
| **Token bucket** | Tokens refill at steady rate; requests spend tokens | Allows short bursts, bounds long-term rate | Must size capacity/refill/cost and handle concurrency |
| **Leaky bucket / paced queue** | Smooths output at steady rate or drain limit | Shields downstreams from spikes | Adds latency; needs bounded queues and timeouts |
| **Concurrency semaphore** | Caps simultaneous in-flight operations | Great for RAM/connection-heavy tasks | Does not directly cap requests over time |

### Fixed Window: Boundary Spikes

Suppose the limit is **100 requests/minute**. A client sending 100 requests at the end of minute 1 and 100 requests at the start of minute 2 gets **200 requests accepted within a few seconds** while neither individual window exceeded 100. If a database needs protection from brief bursts, fixed window alone may fall short.

### Token Bucket: Average Rate and Bursts

A tenant has a token bucket:

- **Capacity = 20 tokens** (allows bursts up to 20 simultaneous operations).
- **Refill rate = 1 token/second** (sustainable rate ~60 operations/minute).
- Each regular operation spends **1 token**.

If the bucket is full and **50 concurrent requests** arrive, an atomic implementation **accepts 20** and returns **429 for 30**. After 4 idle seconds, the bucket refills about **4 tokens**, not resetting to 20. **Retry-After: 1** only hints when the next token is expected; it does not mean all 30 rejected requests can fire together after 1 second.

Set token costs according to actual work when expensive endpoints exist:

- **GET /reports/{id}**: 1 unit.
- **POST /reports**: 10 units.
- **POST /reports/export**: 20 units.

These weights are **internal contract examples**; measure CPU, queries, memory, queues, and downstream costs to size them. Changing weights post-release affects clients and can be a breaking contract/pricing change.

### Concurrency Limit

A report generation request may run for 5 minutes, so cap at **5 concurrent reports/tenant** even if the tenant still has per-minute quota. If the API durably queues jobs and returns 202, **running-job** concurrency can live in the worker scheduler; if an endpoint runs synchronously, requests exceeding slots can return 429 or an error code matching published policy.

Never return 429 merely because a **queue has a temporary backlog** if the API already promised to accept work and still has safe acceptance capacity. Distinguish **job acceptance capacity**, **job execution capacity**, and **completion deadlines**.

## 8. Designing Rate Limiting in Distributed Architectures

A practical cloud design combines **coarse limits at the edge**, **fine-grained limits in the API**, and **capacity protections downstream**:

~~~mermaid
flowchart TD
    C["Client"] --> E["CDN / WAF / API Gateway<br/>IP and connection limits"]
    E --> A["Auth + identify tenant/API key"]
    A --> L["Rate-limit decision<br/>tenant + endpoint + quota"]
    L <--> S[("Shared quota state<br/>atomic update + TTL")]
    L --> D{"Quota remaining?"}
    D -- "No" --> R["429 + Problem Details<br/>Retry-After if computable"]
    D -- "Yes" --> P["REST endpoint / service"]
    P --> DB[("Database / downstream")]
    DB -. "capacity & errors" .-> O["Metrics, alerts, capacity policy"]
    L -. "admitted/rejected" .-> O
    R --> C
    P --> C
~~~

### Three Defense Layers and Responsibilities

1. **Edge:** stops floods or abuse before traffic hits the app, especially on public/unauthenticated endpoints. Configure with trusted IP extraction to avoid penalizing users behind shared NAT.
2. **API/application:** enforces quotas per **tenant, API key, user, endpoint, tier, or cost**. Can pair with global limits to protect databases or payment gateways.
3. **Worker/downstream:** caps **concurrency, connection pools, throughput**, and retries so thousands of valid requests cannot saturate target resources.

**Do not let every instance count quotas independently** if the contract promises a cluster-wide quota. Three pods each allowing 100 requests/minute could allow roughly 300 requests/minute for one API key depending on load balancing.

### Shared Quota State

Use a managed gateway with rate limiting, Redis/data store supporting atomic updates, or a dedicated quota service. For a distributed token bucket, **read state -> compute refill -> check tokens -> deduct tokens -> write state** must run **atomically** per policy key; separating reads and writes lets two parallel requests spend the same token.

Algorithm outline:

~~~text
decision = atomic_token_bucket(tenantKey, endpointKey, cost, now):
    state = load_state_or_initialize()
    elapsed = max(0, now - state.lastRefillAt)
    tokens = min(capacity, state.tokens + elapsed * refillPerSecond)

    if cost > capacity:
        return REJECT_NON_RETRIABLE_CONFIG_OR_CONTRACT

    if tokens >= cost:
        state.tokens = tokens - cost
        state.lastRefillAt = now
        save_atomically_with_expiry(state)
        return ACCEPT

    missing = cost - tokens
    retrySeconds = ceil(missing / refillPerSecond)
    state.tokens = tokens
    state.lastRefillAt = now
    save_atomically_with_expiry(state)
    return REJECT_429(retrySeconds)
~~~

This is **algorithmic pseudocode**, not runnable Redis/Spring syntax. Handle **`refillPerSecond = 0`**, clock skew, requests larger than capacity, key expiration, policy updates, and time precision. Policy for requests with cost exceeding capacity must be explicit, **never telling clients to infinitely retry** an operation that can never fit in the bucket.

### Choosing Behavior When the Quota Store Fails

- **Fail-open:** temporarily lets requests through, preserving availability while risking downstream overload or financial quota overruns.
- **Fail-closed:** blocks requests when quota cannot be verified, protecting resources while degrading service immediately when the counter fails.
- **Local fallback/protective cap:** useful on some endpoints, though reduced accuracy and safety bounds must be clearly specified.

Choose based on **business risk and criticality**, never assuming one option is universally superior. Attach **metrics, alerts, runbooks, owners, and failure drills** to the quota layer; it can become a critical-path dependency.

## 9. Designing the Response Flow When Exceeding Quotas

### When Requests Hit Gateway and API

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant G as Gateway
    participant A as Application
    participant Q as Quota Store
    C->>G: GET /api/reports?page=1
    G->>A: Request passed gateway input checks
    A->>Q: Check-and-consume quota (tenant, endpoint, cost)
    alt Quota available
        Q-->>A: ACCEPT
        A-->>C: 200 OK + data
    else Quota exceeded
        Q-->>A: REJECT, retryAfter=30s
        A-->>C: 429 + Retry-After: 30 + Problem Details
        Note over C: Wait, throttle rate, check retry budget
        C->>G: Retry when eligible
    end
~~~

In reality, gateways normally forward responses along the return path to the client; the diagram simplifies the return path to focus on quotas. If the **gateway** returns 429 itself, the application may **never see the request**. Thus collect logs/metrics from both gateway and app, with unified request IDs where possible.

### A Uniform Response Contract

Endpoints should stay consistent on:

- **Status 429** when defined rate/quota rules are exceeded.
- **Problem Details** with stable error types and codes, distinct from validation errors.
- **Retry-After** when a reliable estimate exists, in standard units/format.
- **Quota headers** when advertised; clear units, scope, and meaning.
- **CORS** and request IDs for client and ops diagnostics.
- **Retry/idempotency policy** for side-effecting methods.
- **Limit documentation** and quota allocation rules, especially for public partners.

If a request must be handled safely once **accepted**, avoid mutating business state and then returning 429 as though the request was never received. Quotas should normally be checked **before executing side effects**, while accounting for transactions that time out after commit leaving clients unsure of the outcome.

## 10. Proper Client Handling of 429

A "resilient" client is not the one that retries fastest; it helps the system recover, avoids duplicating transactions, and stays within limits.

### Recommended Client Behavior Algorithm

1. On receiving **429**, read **Retry-After** if present and valid.
2. Check whether the request is **safe to retry**. GET/HEAD are semantically safe; transaction-creating POSTs need idempotency keys or status lookup.
3. Compute next eligible send time; if Retry-After is absent, use **bounded exponential backoff with jitter**.
4. Respect an **overall deadline** and **retry budget** (max attempts, time, load). Never let all threads retry simultaneously.
5. Adjust **sustained sending rate** if hitting 429 repeatedly; a retry loop does not replace a client-side rate limiter.
6. When stopping, surface helpful status to the user; never turn 429 into "order created successfully."

Pseudocode:

~~~text
request_with_retry(request, deadline, maxAttempts):
    for attempt in 1..maxAttempts:
        response = send(request)
        if response.status != 429:
            return response

        if not request.isSafeToReplay():
            return MANUAL_OR_STATUS_LOOKUP_REQUIRED

        if attempt == maxAttempts:
            return RATE_LIMIT_RETRY_EXHAUSTED

        if validRetryAfter(response.headers):
            baseWait = parseRetryAfter(response.headers, response.date)
        else:
            baseWait = boundedExponentialBackoff(attempt)

        wait = applyNonNegativeBoundsAndJitter(baseWait, deadline)
        if waitDoesNotFitDeadline(wait):
            return RATE_LIMIT_DEADLINE_EXCEEDED
        sleep(wait)

    return RATE_LIMIT_RETRY_EXHAUSTED
~~~

When **Retry-After** is an absolute timestamp, parsers must account for clock skew; when delay-seconds, the unit is **seconds**. Wait caps must fit UX: a search screen should not spin for hours because a daily quota ran out. Never collapse distinct time limits into one arbitrary number returned across all requests.

### Exponential Backoff and Jitter

For transient failures without Retry-After:

\[
\text{baseDelay}(n)=\min(D_{\max},\,D_0\times2^{n-1}).
\]

Suppose \(D_0 = 1\) second, \(D_{\max}=16\) seconds; pre-jitter values are **1, 2, 4, 8, 16 seconds**. **Jitter** prevents many clients from waking up on the exact same second in a "thundering herd." When Retry-After provides an earliest timestamp, jitter should not cause the client to retry **before** the server's advised time.

### Non-Idempotent Operations

**GET** and **HEAD** are safe; **PUT** and **DELETE** are idempotent in HTTP semantics if implemented properly, yet still carry business-state and network-error risks. **POST** is generally not idempotent without dedicated mechanisms.

Example client call:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
Idempotency-Key: payment-order-913-v1
Content-Type: application/json

{"orderId":"ord-913","amount":150000,"currency":"VND"}
~~~

If the API returns 429 **before accepting the request**, the client can retry per policy. Yet in real systems, timeouts or network drops can happen **after the server committed**. Hence payments require **durably stored idempotency keys bound to payload/caller**, or a transaction-status lookup endpoint. Never deduce from a single 429 response that no prior similar request ever executed.

### Avoiding Retry Storms

When an API gateway, intermediate service, SDK, and app each retry a request three times, total call volume multiplies dramatically. Designate **which layer owns retries**, use a **shared retry budget**, end-to-end timeouts, and concurrency caps to curb load amplification. Repeated 429s signal **slowing down**, not spinning up more client threads.

## 11. Implementing 429 Responses in Java/Spring

### 11.1. Where Rate Limits Are Decided

In Spring applications, rate limiting can live in an API gateway, filter, interceptor, service, or dedicated quota service. Decisions must happen **before business side effects** if the request will be rejected. Across multiple instances, counters must use **atomic shared state** or a managed service matching the contract.

The small snippet below focuses on **mapping a quota error to HTTP 429 and Retry-After**. It assumes a separate limiter detected the breach and threw an exception. It **does not implement a rate-limiting algorithm** with in-memory counters.

~~~java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

final class QuotaExceededException extends RuntimeException {
    private final long retryAfterSeconds;

    QuotaExceededException(long retryAfterSeconds) {
        super("Rate limit exceeded");
        this.retryAfterSeconds = Math.max(0L, retryAfterSeconds);
    }

    long retryAfterSeconds() {
        return retryAfterSeconds;
    }
}

@RestControllerAdvice
class RateLimitExceptionHandler {

    @ExceptionHandler(QuotaExceededException.class)
    ResponseEntity<ProblemDetail> handle(QuotaExceededException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.TOO_MANY_REQUESTS,
                "Request limit exceeded. Please reduce your sending rate.");
        problem.setType(URI.create(
                "https://api.example.test/problems/rate-limit-exceeded"));
        problem.setTitle("Too Many Requests");
        problem.setProperty("code", "RATE_LIMIT_EXCEEDED");

        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
                .header(HttpHeaders.RETRY_AFTER,
                        Long.toString(ex.retryAfterSeconds()))
                .cacheControl(org.springframework.http.CacheControl.noStore())
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

This targets **Spring Framework 6 / Spring Boot 3** and compatible releases. Real applications organize classes, packages, and exception handler configuration appropriately. **When no reasonable retry window is known**, the exception/handler should allow **omitting Retry-After** instead of forcing 0. This example always emits a wait time because that is the contract of the illustrative exception type.

### 11.2. Integrating with the Limiter and HTTP Methods

Service-layer pseudocode:

~~~java
// Pseudocode: uses a real limiter with cross-instance shared state.
QuotaDecision decision = quotaService.tryConsume(
        authenticatedTenantId,
        "POST:/api/reports",
        10 /* cost of one report generation */);

if (!decision.allowed()) {
    throw new QuotaExceededException(
            decision.retryAfterSeconds());
}

// Enter business processing only once quota is granted.
return reportService.createReport(command);
~~~

**Never pass a client-supplied tenantId here without authentication and authorization.** Define when quota is charged: request accepted, request succeeded, or task completed; each choice affects fairness and cost. If capping concurrent running tasks, charging and releasing slots must align with the job lifecycle.

### 11.3. Filters, Proxies, and Spring Security

A gateway can return 429 **before requests reach Spring**, so app exception handlers cannot replace gateway policies. When enforcing limits inside the app:

- Distinguish **authenticated principals** from public IPs when picking quota keys.
- Avoid accidentally blocking **CORS preflight OPTIONS** as an expensive business operation.
- Keep **401/403** behavior clear for access control alongside coarse edge limits against abuse.
- Trust forwarding headers only from trusted reverse proxies.
- Ensure all 429 responses, including gateway ones, share consistent **request IDs**, CORS, and error formatting where feasible.

In multi-filter architectures, design the **security -> quota identification -> application** order and enforcement points by risk. Unauthenticated login endpoints usually need normalized IP/identifier limits; business endpoints often need per-tenant quotas.

## 12. Describing in OpenAPI

OpenAPI contracts should declare **429**, **Retry-After**, **Problem Details** structure, and other statuses that can occur under limits. Condensed OpenAPI 3.1 example for report generation:

~~~yaml
openapi: 3.1.0
info:
  title: Report API
  version: 1.0.0
paths:
  /api/reports:
    post:
      summary: Create a report generation request
      description: >
        Subject to per-tenant rate and quota limits.
        Durably accepted requests return 202.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      responses:
        '202':
          description: Request accepted and async processing started
        '429':
          description: Caller exceeded applied quota/rate limit
          headers:
            Retry-After:
              description: >
                Non-negative seconds or HTTP-date; may be absent
                when no suitable retry time can be determined.
              schema:
                type: string
              example: "30"
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type:
                    type: string
                    format: uri-reference
                  title:
                    type: string
                  status:
                    type: integer
                    enum: [429]
                  detail:
                    type: string
                  code:
                    type: string
                    example: RATE_LIMIT_EXCEEDED
        '503':
          description: Temporarily unable to accept safely due to service overload
~~~

This YAML illustrates a **deliberately chosen API contract**. If the API does not support idempotency keys or does not return 202, align docs with real behavior. When gateways enforce quotas, coordinate so **docs, gateway responses, and app responses agree**.

Do not mark every quota header mandatory if the gateway cannot supply it accurately. Document **limits by route, tenant, request cost, API version, and limit-change policies** in client docs.

## 13. Testing the API and Client Behavior

### 13.1. Verifying 429 with curl

~~~bash
curl -i \
  -H 'Authorization: Bearer <test-token>' \
  https://api.example.test/api/reports
~~~

Substitute test-environment host and token. To test 429, **configure a small test quota**—such as 2 requests per window—or use a mock limiter with a controllable clock. Never flood production just to trigger 429.

Upon receiving 429, verify:

- Status is **429 Too Many Requests**.
- **Retry-After**, if present, is a non-negative integer seconds or valid HTTP-date.
- Error body is well-defined and leaks no sensitive information.
- Rejected requests produce no side effects.
- Once quota replenishes, valid requests can proceed per policy.

### 13.2. Essential Test Matrix

| Scenario | What to Prove |
|---|---|
| Below quota threshold | Request proceeds normally; quota deducted per policy |
| Right at limit boundary | No off-by-one; Nth and (N+1)th requests behave as expected |
| Two concurrent requests racing for last token | Only one consumes the token if policy requires atomicity |
| Burst straddling two-minute boundary | Does not exceed committed burst limit |
| Multiple instances serving same API key | Cluster-wide quota stays accurate, not multiplied by instance count |
| Two independent tenants | Tenant A hitting limit does not block Tenant B |
| One tenant with multiple API keys | Tenant-level cap still holds if required by contract |
| Retry-After in seconds | Client reads seconds accurately and waits appropriately |
| Retry-After as HTTP-date | Client parses HTTP-date and handles clock skew |
| Absent Retry-After | Client uses backoff/jitter rather than tight spin retries |
| Rejected order/payment POST | No duplicate transactions or false success responses |
| Redis/quota store failure | Fail-open/fail-closed/fallback behaves as designed |
| Gateway-generated 429 | CORS, body, request ID, logs, and docs stay consistent |
| Overloaded-service 503 | Clients distinguish cause from 429 |
| Daily-quota-exhausted API | Does not tell clients to infinitely retry every second |
| CORS preflight and 429 on real request | Browser reads status, body, and Retry-After if policy permits |

### 13.3. Testing with a Fake Clock

Instead of sleeping seconds in unit tests, use a **controllable clock** to test refill/reset:

~~~text
Given: capacity=2, refill=1 token/second, tokens=2
At t=0.0s:
    request A -> ACCEPT
    request B -> ACCEPT
    request C -> 429; Retry-After ~1 second

Advance clock to t=1.0s, with no intervening requests:
    request D -> ACCEPT
    request E -> 429; Retry-After ~1 second

Concurrent test:
    set bucket to 1 token
    send 2 concurrent requests for the same quota key
    assert exactly 1 ACCEPT, exactly 1 REJECT
~~~

In real implementations, Retry-After calculation must obey contract rounding rules for seconds. Tests must verify **atomicity**, **quota scoping**, and race conditions—not just compare an algorithm against itself.

## 14. Observability, Security, and Quota Operations

### Metrics to Monitor

| Metric | Operational Question |
|---|---|
| **Allowed vs. rejected requests** by route/tenant/tier | Who is hitting limits, and where? |
| **429 rate** and 429/total ratio | Is throttling expected or are quotas too tight? |
| **Retry-After distribution** | How long are users asked to wait? |
| **p95/p99 latency** of quota check | Is the limiter becoming a bottleneck? |
| **Quota store errors/timeouts** | Any abnormal fail-open/fail-closed triggers? |
| **5xx/503 and downstream saturation** | Are limits successfully protecting resources? |
| **Client retry rate / burst patterns** | Are clients creating retry storms? |
| **Cost per tenant/endpoint** | Do policies align with compute, DB, and third-party API costs? |

**A 429 is not always an outage.** In many services, some 429 responses reflect intentional protection. Alerts should focus on **abnormal spikes, impacted customer groups, misconfigurations, 503 rates, SLO breaches, or quota store failures**, rather than paging on every single 429.

### Security and Fairness

- Avoid classifying quotas solely from client-asserted values; verify tenant/identity before assigning quota keys.
- Never log raw tokens/API keys in logs, metric labels, or error bodies; use safe internal identifiers.
- Avoid unbounded user ID labels in metrics causing **high cardinality**; aggregate and query logs on demand.
- Prioritize carefully for special endpoints like login, password reset, and emergency/admin; stop abuse without locking out all legitimate users.
- Separate cheap requests from expensive operations; a multi-minute report generator should not share the exact same simple req/s limit as metadata GETs.
- When the quota store fails, have alerts, owners, runbooks, and safeguards preventing risk from spilling onto databases or partner costs.

### Runbook for Sudden 429 Spikes

1. Identify **callers/tiers/routes**, start time, recent config changes, and business impact.
2. Compare 429s against **legitimate traffic, 5xx/503 errors, CPU, DB connections, and downstream quotas**.
3. Verify policies apply to the right callers rather than mis-keying after proxy/auth changes.
4. Inspect **rate/capacity rules**, TTLs, refill math, and distributed state errors.
5. If clients escalate retries, guide them on **backoff/jitter**, lower concurrency, or SDK quota warnings.
6. Raise quotas only after confirming **capacity headroom** and fairness; raising limits must never topple target systems.
7. Post-recovery, compare SLOs, performance, and cost, and record policy decisions.

## 15. Practice Scenario: Tiered Report Generation API

### Hypothetical Business Requirements

A service provides a partner REST API:

- **Basic:** 60 standard operations/minute, max burst 20.
- **Pro:** 600 standard operations/minute, max burst 100.
- **POST /api/reports** costs **10 tokens** since it starts a background job.
- **GET /api/reports/{id}** costs **1 token** since it only reads status.
- Each tenant is identified via an authenticated API key; a tenant may use multiple keys.
- When short-term limits are hit, the server tries to return **Retry-After**.
- A tenant can have **at most 5 running reports** to protect the worker pool.

Numbers are **hypothetical design values**, not limits of any specific cloud provider.

### Model Choice

Use a **per-tenant token bucket**:

| Tier | Capacity | Refill | Assumed Sustained Throughput |
|---|---:|---:|---:|
| Basic | 20 tokens | 1 token/second | ~60 tokens/minute |
| Pro | 100 tokens | 10 tokens/second | ~600 tokens/minute |

Because **POST creating a report costs 10 tokens**, Basic does not mean 60 reports/minute. Calling only POST yields a theoretical sustained rate of ~**6 report creations/minute**, and the concurrency limit of 5 can further bound running jobs.

### Calculating a Burst

Suppose Basic has **20 tokens**, and **5 concurrent POST report requests** arrive at once, each needing 10 tokens. With atomic quota updates:

\[
\text{Immediate accepted POSTs}=\left\lfloor \frac{20}{10}\right\rfloor=2.
\]

**2 requests** proceed to business processing; the remaining **3 requests** receive 429 due to quota. Once tokens hit 0, it takes ~**10 seconds** to refill 10 tokens for one new POST (assuming no other requests). If the server returns **Retry-After: 10**, that only marks when **one POST** might have enough tokens—not permission for all three rejected requests together.

Suppose report workers already have **5 running jobs**. A new request may wait for a slot, receive 429 per concurrency policy, or enter the queue and return 202 if durable acceptance and completion deadlines are guaranteed. **Pick one clear contract**; never enqueue a job and return 429 as if it were rejected.

### Recommended Client Flow

1. Read quota docs and proactively apply a client-side limiter by tenant and weight.
2. On 429, read Retry-After and inform the user instead of hammering POST.
3. Send **Idempotency-Key** when creating reports to avoid duplicates on timeouts/retries.
4. For **202 Accepted**, poll status endpoints at sensible intervals, avoiding tight polling that burns GET quota.
5. When daily/monthly quotas expire or permissions are missing, surface actionable options rather than "try again right now."

## 16. Exercises and Suggested Solutions

An order management REST API uses a per-tenant **token bucket** with **capacity 30 tokens**, refilling **5 tokens/second**; each GET spends 1 token and each POST creating an order spends 6 tokens. The bucket starts full.

### Questions

1. Simultaneously, the client sends **45 concurrent GETs**. How many pass the limiter and how many get 429, assuming atomic token deduction?
2. Right after that burst, no requests arrive for **4 seconds**. How many tokens are in the bucket?
3. After 4 seconds, the client sends **25 concurrent GETs**. How many GETs are accepted?
4. If the bucket is empty and the client wants to send a **6-token POST**, what is the minimum ideal wait in seconds with no competing traffic?
5. Write a valid 429 response right when tokens run out, including **Retry-After** and Problem Details.
6. If the client exceeded a **daily quota** and the server does not know when it will be raised, should it return Retry-After: 1? Why or why not?
7. The ordering API calls a payment gateway; the response drops on the network after payment succeeds. Why can plain HTTP retries not guarantee avoiding double charges?
8. If no tenant exceeded quota yet the production DB ran out of connections, is **429 or 503** better for the global unavailability error? What additional safeguards are needed?
9. Propose at least **five tests** and **four metrics** proving limits are truly fair across multiple instances.

### Suggested Answers

**Question 1:** With 30 tokens at 1 per GET, **30 GETs pass the limiter** and **15 GETs receive 429**.

**Question 2:** With no other requests, 4 seconds refills \(4\times5=20\) tokens; the bucket holds **20 tokens**, under capacity 30.

**Question 3:** With 20 tokens, **20 GETs pass** and **5 GETs receive 429**.

**Question 4:** POST needs 6 tokens; at 5 tokens/second, ideal time is \(6/5=1.2\) seconds. Using integer **delay-seconds** in Retry-After, a safe integer is **2 seconds** (rounded up), assuming no competition and no other limits.

**Question 5:** Example when 1 token is needed and minimum wait is 0.2s, rounded up:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 1
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Short-term rate limit exhausted.",
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

**Question 6:** No. Without a reliable estimate, omit Retry-After and give clear quota/support info. A short wait triggers retry storms without restoring daily quota.

**Question 7:** The server may have finished the side effect even though the client missed the response. Durable **idempotency keys**, business transaction locks, lookup/reconciliation, and safe retry policies are required; never assume a timeout means "unpaid."

**Question 8:** Because this is **service-wide** unavailability, **503** fits better, optionally with Retry-After if recovery timing is known. Add **global admission control, bounded concurrency, connection pool limits, and backpressure** alongside per-tenant quotas.

**Question 9:** Test **capacity boundaries**, **concurrent race for last token**, **multi-pod shared quota**, **two-tenant isolation**, **multiple API keys per tenant**, **clock/reset**, **quota store failure**, and **POST with idempotency**. Track **allowed/rejected**, **429 rate by route/tier**, **quota store latency/errors**, **DB connections/503**, and **Retry-After distribution**.

### Rubric Criteria

| Competency Group | Suggested Weight | Passing Criteria |
|---|---:|---|
| Understanding 429 & Retry-After | 25 | Picks right status, both header forms, distinguishes 503 |
| Quota / token bucket math | 25 | Calculates burst/refill accurately and understands Retry-After limits |
| Retry safety | 20 | Idempotency, deadlines, backoff/jitter, no duplicate transactions |
| Distributed design | 15 | Atomic shared quota, multi-tenant fairness, downstream protection |
| Testing & observability | 15 | Race tests, contracts, metrics, incident response |

## 17. Production API Checklist

- [ ] **Clear quota/rate-limit definitions** by principal, tier, endpoint, window, and weight.
- [ ] Distinguishes caller-specific **429** from broad unavailability **503**.
- [ ] **429** responses have clear bodies, accurate status, and leak no sensitive data.
- [ ] **Retry-After** is sent only when a valid estimate exists; uses valid **non-negative integer seconds** or **HTTP-date**.
- [ ] Never assumes Retry-After guarantees success; clients implement backoff, jitter, deadlines, and retry budgets.
- [ ] Side-effecting POSTs use **idempotency keys**, state persistence, and reconciliation when responses drop.
- [ ] Rate limits are checked **before side effects** on rejected requests; never "wrote already yet reported rejected."
- [ ] Multi-instance deployments use **atomic shared quota state** or reliable rate-limit services; never miscount per pod.
- [ ] Explicit **fail-open/fail-closed/fallback** policies and runbooks exist for quota store failures.
- [ ] Public IPs/endpoints, tenants, expensive workloads, and **global downstream capacity** are protected at appropriate layers.
- [ ] If emitting optional RateLimit headers, **semantics, units, and scope** are documented and consistency-tested.
- [ ] 429 responses are never stored by HTTP caches; CORS lets frontends read needed status/headers.
- [ ] OpenAPI, gateway, and Spring agree; tested for 429, 503, daily quotas, and concurrent races.
- [ ] Observes 429 by tier/route, quota errors, retry storms, 5xx/503, and resource consumption.
- [ ] Quotas are re-evaluated using **load, fairness, and cost data** as business scales.

**Key takeaway:** **429 Too Many Requests** indicates the caller exceeded an applied limit policy; **Retry-After** suggests a retry time when the server can compute one. Good design pairs **clear quota rules, consistent HTTP responses, safe client retries, target-system protection, and cluster-wide observability**. Never speed up retries just to "push past" 429: adjust pacing and respect business semantics.

### Standards Reference

- **RFC 6585 — Additional HTTP Status Codes:** Section on 429 Too Many Requests and rule prohibiting caching 429 responses.
- **RFC 9110 — HTTP Semantics:** defines Retry-After, HTTP-date, status codes, and response semantics.
- **RFC 9457 — Problem Details for HTTP APIs:** machine-readable error format with media type `application/problem+json`.
- **OpenAPI Specification 3.1:** describing 429 responses, headers, error schemas, and API contracts.
