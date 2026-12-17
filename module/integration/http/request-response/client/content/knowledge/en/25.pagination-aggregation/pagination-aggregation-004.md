# Throttling Read Rate to Match Provider Quotas

> **Chapter:** Pagination and Aggregation  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** Reading multiple pages of data from an HTTP API with **rate limits, time-window quotas, and concurrency limits**; coordinating requests, handling 429s, avoiding data loss during aggregation, and avoiding overloading the partner. Examples use Java 17+, Spring Framework 6.1+, Reactor, and modern HTTP concepts. Actual limits, headers, and policies must come from **the provider's specific contract**.

## 1. The Problem: Reading Every Page Without Exceeding Quotas

An integration service needs to sync a 50,000-product catalog from a partner API. The paginated API:

```http
GET /v1/products?limit=100&cursor=eyJwYWdlIjoxfQ HTTP/1.1
Host: catalog.partner.example
Authorization: Bearer <scoped-token>
Accept: application/json
```

The partner's illustrative contract specifies:

- At most **120 requests per minute** per API key.
- At most **10,000 requests per day** for the same key.
- At most **4 concurrent requests** in flight.
- Exceeding limits may return `429 Too Many Requests` with `Retry-After`.
- Each response contains at most 100 records and an opaque `nextCursor`.

Reading sequentially requires at least 500 page requests, before counting retries and empty pages. Launching 500 GETs simultaneously—or running 4 application instances that each allow themselves 120 requests/minute—exceeds the limits, triggers 429s, drives up retries, and can impact every consumer sharing that API key.

**Safe read pacing is not simply a thread count.** It is the ability to control:

1. **How many requests per unit of time** are dispatched.
2. **How many requests are in flight** concurrently.
3. **How many quota units** each operation actually consumes.
4. **How many requests are allowed to retry** after 429, 503, or network errors.
5. **How much data** can be buffered in memory when pages arrive faster than downstream processing.
6. **How much time remains** before the job deadline.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish rate limits, quotas, burst capacity, concurrency limits, bandwidth limits, and API call costs.
- Calculate request budgets from page counts, page size, retry overhead, multiple windows, and replica counts.
- Read `429`, `Retry-After`, and rate-limit headers per vendor documentation; avoid assuming all vendors share one format.
- Use pacing, token buckets, sliding windows, semaphores/bulkheads, and bounded queues in their proper roles.
- Design **a shared coordinator** for jobs competing over a quota; avoid independent per-replica limiters.
- Build pagination pipelines with JDK HttpClient, Spring RestClient, and WebClient without triggering unbounded requests.
- Slow down when approaching quota exhaustion, and handle cancellation, deadlines, retry jitter, and backpressure.
- Preserve data completeness, ordering, and deduplication when page requests fail or retry.
- Test with fake clocks, scripted 429s, quota resets, cursor loops, multiple workers, and recovery.

## 2. Rate Limit and Quota Are Not the Same Number

| Constraint | Example | Control Question |
| --- | --- | --- |
| Rate limit | 120 calls/min | How fast can requests be dispatched at a given moment? |
| Daily/monthly quota | 10,000 calls/day | How much budget remains before reset? |
| Burst allowance | 20 calls in a short burst | Can multiple requests launch at once? |
| Concurrency limit | Max 4 in-flight | How many requests may await responses concurrently? |
| Weighted cost | Search costs 5 units, GET detail costs 1 unit | How many quota units does one request actually consume? |
| Bandwidth limit | 50 MiB/minute | Do large responses consume data budgets? |
| Per-tenant limit | 30 calls/min/tenant | Can one tenant starve the whole system's pool? |
| Per-app/API-key limit | 120 calls/min/key | Do multiple instances sharing a key share one pool? |
| Endpoint-specific cap | Export endpoint 10 calls/min | Are there separate caps per route? |

A quota is a **finite usage entitlement** governed by the provider's accounting rules. A rate limit is a short-term quota, though multiple windows can run simultaneously.

### 2.1. Limiter Scope Must Match Quota Scope

Suppose the provider meters by **API key**, not by instance:

```text
Provider quota: 120 calls / minute / API key

Instance A -> local limiter 120/min
Instance B -> local limiter 120/min
Instance C -> local limiter 120/min
Instance D -> local limiter 120/min
-----------------------------------
Potential total = 480/min  (WRONG)
```

A proper limiter must coordinate all workloads sharing **the same quota identity**, or allocate static/dynamic shares whose sum stays within the cap. The same holds when one API key is shared across scheduled jobs, synchronous endpoints, and background consumers.

### 2.2. Multi-Dimensional Combined Limits

Suppose an operation requires:

```text
1 request unit in pool api-key/minute
1 request unit in pool api-key/day
1 request unit in pool tenant/minute
3 cost units in pool search-cost/minute
1 in-flight slot for endpoint /search
```

A request may launch only when **every dimension** has remaining budget. Even if 20 global calls/min remain, a specific tenant that exhausted its 30 calls/min must still wait.

Note that **request counts**, **cost units**, and **in-flight slots** are not necessarily the same unit type; never take `remaining=10` from one header and add it to another header's budget.

### 2.3. Rate Limits Are Not Always Fixed 60-Second Windows

Providers may implement:

- Fixed window: resets on minute/hour boundaries.
- Sliding window: evaluates all requests within the trailing N seconds.
- Token bucket: tokens refill gradually with bounded burst capacity.
- Leaky bucket/pacing: output is smoothed at a fixed rate.
- Concurrency limiter: caps active operations at any instant.
- Weighted quota with varying costs by endpoint, page size, or resource.

Never guess the algorithm solely from "100 requests/min." When burst policy is unknown, **even pacing with a safety margin** is far more conservative than blasting 100 requests at the start of each minute.

## 3. Calculating the Full Read Budget Before Launching

### 3.1. Minimum Page Count

If the provider uses a fixed page size `P` and expected total records `N`:

\[
pages_{min} = \left\lceil \frac{N}{P} \right\rceil
\]

For example, `N = 50,000`, `P = 100`:

\[
pages_{min} = \left\lceil \frac{50.000}{100} \right\rceil = 500
\]

This is only an estimate: if the API lacks a reliable total count, data mutates during the scan, or cursor pagination produces empty pages, actual requests may differ.

### 3.2. Sustainable Rate and Minimum Time

At 120 calls/minute, on average:

\[
rate = 120/60 = 2\ \text{requests/s}
\]

500 requests take at least **roughly 250 seconds** at this average cap, before accounting for network latency, quota needed by other operations, 429s, retries, backoff, and data processing.

Reserving a 20% buffer for other jobs yields an effective target:

\[
rate_{target} = 2 \times (1-0.20) = 1.6\ \text{requests/s}
\]

Dispatch time alone:

\[
T \approx 500/1.6 = 312.5\ \text{s}
\]

This is a capacity estimate, not an SLA guarantee. For sequential cursors, per-page latency also adds to total runtime.

### 3.3. Computing Pace When Quota Runs Low

Suppose headers/provider report `R=36` remaining request units before reset in `W=45s`. Reserving `S=6` safety units:

\[
safe\_rate \leq \frac{\max(0,R-S)}{W}
=\frac{30}{45}\approx0.667\ \text{requests/s}
\]

That equals roughly one request every 1.5 seconds during this window. **This formula is only a planning guide**:

- The reset header must be interpreted accurately (delta seconds vs timestamp).
- Other consumers on the same key may consume quota concurrently.
- The provider may count 429/401 errors against quota.
- A lower daily quota or higher endpoint cost may apply.
- Scheduling, clock, and network jitter require headroom.

Do not replace a provider-aligned limiter with a naive division formula.

### 3.4. Retry Amplification

If all 500 pages are requested once and 10% require one retry:

```text
initial requests = 500
retry requests   = 50
total attempts   = 550
```

If the application retries up to 3 attempts **and** a gateway also retries 3 attempts, request counts can amplify. Before estimating scan time, determine **who owns the retry policy** and measure actual attempts at transport/origin.

### 3.5. Larger Page Sizes Are Not Always Better

| Page Size | Benefits | Costs |
| --- | --- | --- |
| Small | Fast responses, small memory, fewer bytes on retry | More requests, faster exhaustion of per-request quotas |
| Large | Fewer requests, potentially better quota efficiency | Large bodies, slower decoding, higher timeout/memory/bandwidth risk |
| Provider-dependent | Balances calls and bytes | May increase cost units per page |

Choose page size based on provider maximums, byte caps, median/p99 latency, serialization cost, and consistency. **Never raise page size beyond the contract** just to dodge 429s.

## 4. Pagination and Rate Throttling Are Two Separate Layers

A paginator decides **what the next page is**. A rate controller decides **when a request may be sent**. Separating these responsibilities improves testability.

```mermaid
flowchart LR
    A["Job/sync coordinator"] --> B["Paginator<br/>cursor/offset/next link"]
    B --> C["Quota admission<br/>request cost + deadline"]
    C --> D["Concurrency/bulkhead"]
    D --> E["HTTP client<br/>timeouts/TLS/auth"]
    E --> F["Provider API"]
    F --> G["Page parse + validate"]
    G --> H["Bounded sink + checkpoint"]
    H --> B
    F --> I["429 / Retry-After"]
    I --> J["Shared quota state + backoff"]
    J --> C
```

### 4.1. Offset/Limit Pagination

```http
GET /v1/items?offset=200&limit=100
```

Offsets can be precomputed and sometimes dispatched in parallel, yet data may be inserted or deleted mid-scan, causing duplicates or omissions. Supporting offsets **does not guarantee snapshot consistency**.

### 4.2. Cursor Pagination

```json
{
  "items": [{"id":"A-100"},{"id":"A-101"}],
  "nextCursor": "opaque-token-2",
  "hasMore": true
}
```

The next page depends on the token from the prior response; many cursor APIs **forbid parallel fetching within the same cursor chain**. High page-level concurrency will not speed up a single cursor chain unless the API provides independent partitions or snapshot shards.

**Never decode or edit opaque cursors.** Preserve the token verbatim, encode it properly via a URI builder, and prevent log/token leakage.

### 4.3. Pagination via the Link Header

Some APIs use:

```http
Link: <https://api.partner.example/v1/items?cursor=abc123>; rel="next"
```

Parsers must read proper Link syntax rather than regexing out the first URL. For service-integration clients, **next URLs are new outbound destinations requiring validation**:

- HTTPS scheme and host/port must be approved.
- Never follow links to foreign origins carrying Bearer tokens.
- Queries/tokens must be encoded properly and kept out of sensitive logs.
- Enforce max pages, total bytes, and deadlines.

Never pass a third-party `response.next` directly as an unchecked absolute URL; it can become an SSRF vector.

### 4.4. "Empty Page" Does Not Always Mean Finished

Termination follows **the API contract**: `nextCursor==null`, `hasMore=false`, total count/offset, or a defined terminal state. Some providers return empty pages that still include a next cursor. Never infer `items empty → end` unless specified by the contract.

### 4.5. Preventing Cursor Loops

Within an active job, maintain a bounded set of identifiers or progress evidence, for example:

```text
page 1 -> nextCursor A
page 2 -> nextCursor B
page 3 -> nextCursor A   <-- loop
```

Fail clearly when tokens repeat, page counts hit caps, or the server returns non-progressing tokens. For massive datasets, avoid holding all cursors unboundedly in RAM; use `maxPages`, persisted checkpoints, and appropriate cycle detection. Never let a provider bug loop a job forever and burn quota.

## 5. HTTP Response Lifecycle: Success, 429, and Non-Retryable Errors

| Outcome | Pagination Read Action |
| --- | --- |
| `200 OK` with valid page | Validate, commit/checkpoint per policy, then check `nextCursor` |
| `204 No Content` | Treat as terminal only if contract says so; do not parse JSON |
| `304 Not Modified` | Use only with an appropriate cached representation; handle validators |
| `400/422` | Bad query/cursor/page size/schema; fix input, no blind retries |
| `401` | Expired token: bounded refresh for right audience; still counts as an attempt |
| `403` | Missing scope/quota access; do not retry endlessly |
| `404/410` | Missing/expired resource/cursor/session; restart per contract |
| `408` | Conditionally retry; check deadline and outcome |
| `409/412` | Snapshot/version conflict; do not proceed with guessed offsets |
| `429 Too Many Requests` | Pause/throttle dispatches for the quota pool; read `Retry-After`/reset |
| `500/502/503/504` | Conditional retry with backoff/jitter and attempt cap |
| Connect/TLS failure | Separate transient network errors from cert/config errors; never retry TLS verify failures |
| Timeout after GET | May retry idempotent read if deadline remains; still consumes quota |

### 5.1. 429 Is Not a Signal to "Increase Concurrency to Go Faster"

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 8
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
```

HTTP 429 signals the caller is being rate-limited. Upon receiving 429:

1. Stop or reduce admission for the **relevant quota identity**.
2. Read `Retry-After` if present and applicable to that limit.
3. Inspect remaining/reset quota headers per contract.
4. Do not launch a stampede of simultaneous retries the instant the timer expires.
5. Maintain upper bounds on queues, attempts, deadlines, and active jobs.
6. Record metrics for 429s, quota exhaustion, and throttle duration.

**429 does not guarantee the request was excluded from quota.** That varies by provider; never rely on 429s being free retries.

### 5.2. Two Formats of Retry-After

Per HTTP semantics, `Retry-After` can be:

```http
Retry-After: 12
```

meaning delay **at least** that many seconds before retrying, or an HTTP-date:

```http
Retry-After: Fri, 11 Dec 2026 03:05:00 GMT
```

HTTP-dates require handling clock skew; the server's `Date` response header helps interpret it, though it does not eliminate skew or network delay. If the value is invalid or missing, fall back to documented backoff—never assume immediate retry is allowed.

### 5.3. 429 Differs from 503

`429` usually reflects caller quota/admission; `503` usually indicates service unavailability or overload. Both can include `Retry-After` and must be honored per policy, yet:

- Do not lump 429 into origin outage in circuit breakers.
- Do not raise quota rates when the provider returns 503.
- Do not endlessly retry 503 while upstream is recovering.
- Client-side rate limiting is **preventive**; provider 429s are **actual adaptive feedback**.

### 5.4. Quota HTTP Headers Have No Single Universal Shape

One provider may emit:

```http
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 18
X-RateLimit-Reset: 1796977500
```

Another provider may use fields like:

```http
RateLimit-Limit: 120
RateLimit-Remaining: 18
RateLimit-Reset: 36
```

**Do not assume both `Reset` headers share the same unit.** One API uses Unix epoch seconds, while another uses delay seconds or multi-window syntax. RateLimit header specs/implementations exist in multiple drafts; read **the specific provider's documentation** and test parsers against real responses rather than forcing one generic parser on every service.

### 5.5. Headers Are Observations, Not Absolute Quota Grants

A `Remaining: 18` value computed when the response was generated may already be stale when the client reads it because:

- Other instances sharing the key sent requests meanwhile.
- The provider operates rolling/multiple windows.
- In-flight requests have not yet updated remaining counts.
- Proxies, caches, or network delays sit in between.

Use headers as signals to **slow down or synchronize policy**, never assuming "18 left means fire 18 concurrent calls immediately."

## 6. Three Layers of Limiting That Must Work Together

### 6.1. Rate Limiter: Controls **Dispatch** Speed

A rate limiter governs when a request is allowed to start. For example, to stay under 120 calls/minute, a cautious scheduler might dispatch roughly every 600–650 ms, keeping under ~100 calls/minute for a pool.

**Wrong:** dispatching 120 requests in the first second and sleeping 59 seconds if the provider uses sliding windows or low burst limits.  
**Better:** pace evenly while retaining the ability to slow further upon seeing low `Remaining` headers or `429`.

### 6.2. Bulkhead / Concurrency Limiter: Controls In-Flight Calls

Suppose average response latency is 800 ms and target start rate is 1.6 calls/s. By Little's Law in steady state:

\[
L \approx \lambda W = 1.6\times0.8 \approx1.28
\]

On average, 1–2 requests are in flight; high p99 latencies can push concurrent calls higher. A 4-permit semaphore enforces the provider's concurrency cap, yet **4 permits do not guarantee ≤120 calls/min** if latency is 50 ms.

Conversely, a 120 calls/min rate limiter **does not guarantee ≤4 in-flight** when the origin stalls for 20 seconds. Both are required.

### 6.3. Backpressure: Controls Buffered Data and Work in Memory

If each page carries 1,000 records and responses arrive faster than a worker persists them, queues can grow unboundedly:

```text
HTTP receive -> decode -> [unbounded in-memory pages] -> database
```

Better design:

```text
HTTP receive -> decode -> [bounded queue] -> commit/checkpoint -> next page
```

Backpressure caps consumer consumption speed; it **does not protect provider quotas** if an operator prefetches or subscribes to many HTTP requests. Combine it with a rate limiter at **the exact point HTTP exchanges launch**.

### 6.4. Three Layers Answer Three Different Questions

| Component | When Does It Block? | Where Is It Enforced? |
| --- | --- | --- |
| Rate limiter | Not yet time / insufficient request budget | Dispatcher or transport boundary |
| Concurrency/bulkhead | Too many calls currently running | Around each HTTP exchange lifecycle |
| Bounded queue/backpressure | Consumer is slow or pending jobs exceed cap | Between page producer and downstream processor |

Never replace all three with a large `ThreadPoolExecutor`, a `Flux.parallel()`, or a single `Semaphore`.

## 7. Rate-Limiting Algorithms

### 7.1. Fixed Window Counter

Cap 120 calls per calendar minute:

```text
03:00:00 ... 03:00:59 -> max 120 calls
03:01:00 ... 03:01:59 -> max 120 calls
```

Pros: simple, easy to store distributed counters. Cons: allows 120 calls at the end of one minute and 120 at the start of the next, creating a near-contiguous 240-request burst. If the provider uses a sliding window, local fixed windows are insufficient.

### 7.2. Sliding Window

Evaluates requests across the exact trailing N seconds:

```text
At t=60s, count requests during (0, 60]
At t=61s, count requests during (1, 61]
```

Matches providers enforcing sliding windows, at the cost of tracking timestamps/logs or approximate counters. Clarify when a request is counted (admission, arrival at provider, or completion), because network latency and retries introduce skew.

### 7.3. Token Bucket

Tokens refill at rate `r` up to capacity `B`; each request consumes `cost` tokens:

\[
tokens(t+\Delta t)=\min(B,tokens(t)+r\Delta t)
\]

When a request arrives:

\[
tokens \ge cost \Rightarrow permit,\quad
tokens \gets tokens-cost
\]

If insufficient tokens exist, the request waits, queues, or fails locally. Token buckets allow bounded bursts alongside an average rate, provided **capacity `B` matches the provider's burst allowance**; never pick `B=120` simply because the limit is 120 calls/min.

### 7.4. Leaky Bucket / Pacing

Outbound request rate is smoothed:

```text
Incoming jobs: |||||||||||||||
Permitted starts: |---|---|---|---|---|
```

Conservative pacing reduces 429 risk when providers disallow bursts. However, short-deadline jobs can wait too long in queues; enforce admission rejection or deferral policies instead of unbounded queuing.

### 7.5. Weighted-Cost Limiter

An API might charge:

```text
GET /items?limit=100      -> 1 unit
GET /items?limit=1000     -> 3 units
POST /export              -> 10 units
```

When unit cost varies by page size, one permit per HTTP call cannot enforce quotas. The dispatcher must know `estimatedCost` before sending, reserve accordingly, and reconcile actual cost if reported by the provider.

Never auto-refund tokens on timeouts when the provider may have billed the request. **Refund/reconcile strictly per the accounting contract**, not based on client exceptions.

### 7.6. Choosing an Algorithm by Provider Characteristics

| Provider Characteristics | Design Starting Point |
| --- | --- |
| Fixed RPS, unclear burst | Pacing below limit, with safety buffer |
| Clear RPS + burst | Token bucket matching refill/capacity |
| Rolling N-second cap | Sliding window or equivalently conservative policy |
| Minute + day quotas | Multi-window admission; prioritize scarce budget |
| Weighted endpoint costs | Weighted/token cost units per endpoint |
| Shared key across replicas | Distributed coordinator/gateway/atomic store |
| Per-tenant + global | Hierarchical quotas and fairness |

No rate-limiting algorithm alone handles pagination correctness, response sizes, security, or retry semantics.

## 8. Allocating Quotas Across Multiple Jobs and Tenants

Suppose two sync jobs and synchronous UI requests share one provider key:

```text
provider total: 120 calls/min
  |- interactive requests (reserve 30/min)
  |- incremental sync     (target 50/min)
  |- full sync            (target 30/min)
  |- safety/retry buffer  (10/min)
```

This is an **allocation plan**, not four independent pools each granting 120/min. When interactive traffic is quiet, policy may lend unused quota to full sync while preserving the global cap.

### 8.1. Fairness and Starvation

A full-sync crawler must not consume all permits and cause 429s for user-facing APIs. Use:

- Weighted fair queuing across job classes.
- Reserved capacity for business-critical reads.
- Simultaneous per-tenant and global caps.
- Priority with aging so batch jobs do not starve indefinitely.
- Deadline-aware admission: if queue wait exceeds SLA, reject/defer instead of returning uselessly late requests.

Do not grant realtime traffic unbounded absolute priority; sync jobs could starve forever. Define SLAs, schedules, and retry budgets for each class.

### 8.2. Quota Reservations and Cancellation

When a request receives a permit yet the caller cancels **before sending**, you can refund a local reservation if certain it never launched. Once bytes are sent, the provider may bill quota even if the response drops; do not auto-refund. Distributed reservations need TTLs/leases and crashed-worker cleanup policies.

### 8.3. Failed Reads Still Consume Budget

Some providers count 4xx, 5xx, timeouts, auth failures, or 429s against quotas; others count differently. Therefore:

- Record every outbound attempt.
- Never open an endless retry loop on 401—it wastes quota and can lock accounts.
- Never assume 304 revalidations or empty pages are free.
- If the provider returns cost headers, adjust future budgets per contract.

### 8.4. Admission and Bounded Queues

A global limiter at 100 calls/minute with 10,000 pending jobs creates hours of queuing. Enforce:

1. Maximum waiting jobs and in-memory bytes.
2. Per-job deadlines and priorities.
3. Rules to reject with `429/503` at **your own service** or return `202 Accepted` for durable async jobs per contract.
4. Cancellation propagation from callers to drop unneeded jobs.
5. Metrics for queue wait, rejected/deferred counts, and estimated completion.

**"Respecting quotas" does not mean letting every request hang forever.**

## 9. Retrying Properly After 429, 503, and Transport Errors

### 9.1. Separating Retry Delay from Quota Admission

Retrying a 429-failed GET must pass **two gates**:

1. **Retry policy:** is the error retryable, do attempts/deadline remain, and how long must `Retry-After` be honored?
2. **Quota admission:** when ready to retry, has the shared pool granted a new permit?

Do not treat `Retry-After` expiration as permission to fire 100 retries simultaneously. Once a 429 cooldown ends, all jobs must **pass through the shared limiter again**.

### 9.2. Exponential Backoff with Jitter

If the provider omits `Retry-After` on a transient error, one fallback is:

\[
cap_n=\min(cap_{max},base\times2^{n-1})
\]

\[
delay_n \sim Uniform(0,cap_n)
\]

For example, `base=250ms` and `cap_max=4s`; jitter prevents synchronized retry storms across clients. Local backoff must never violate a longer minimum wait supplied in `Retry-After`.

### 9.3. `Retry-After` Is a Floor: **Never Retry Earlier**

Suppose the response is:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

If only 4 seconds remain on the operation deadline, **do not** sleep 4 seconds and retry. Stop/defer the operation because 30 seconds cannot be honored within the deadline. For hours-long full syncs, checkpoint and reschedule in a durable job after reset.

### 9.4. Multi-Layer Retries: One Shared Retry Budget

```text
Application retry: 3 attempts
HTTP library follow-up: up to 2 possible sends
Proxy retry: up to 2 attempts
=> Actual origin hits can exceed the application's count
```

Do not multiply numbers mechanically since not every layer retries every failure, yet **retry amplification** is a real risk. Designate a single retry owner and measure actual origin hits in a production-like environment.

### 9.5. Cancellation and Deadlines

If an inbound caller disconnects or a job is cancelled:

- Do not schedule new page requests or retries.
- Cancel in-flight HTTP futures/publishers as supported by the transport.
- Release concurrency permits and bounded queue slots.
- Do not discard already-committed/checkpointed data.
- Requests already at the provider may still finish: cancellation does not roll back the server.

If background processing must outlive caller disconnect, make it an **explicitly owned durable job**, not an unmanaged `subscribe()`.

## 10. Architecture of a Quota-Aware Read Coordinator

```mermaid
sequenceDiagram
    participant J as Pagination job
    participant Q as Shared quota coordinator
    participant B as Bulkhead / in-flight
    participant H as HTTP client
    participant P as Provider API
    participant S as Persistent sink
    J->>Q: Request permit(key, endpoint, cost, deadline)
    Q-->>J: Permit at scheduled time
    J->>B: Acquire concurrency slot
    B-->>J: Slot granted
    J->>H: GET current page
    H->>P: HTTP GET
    alt 200 page
        P-->>H: Page + nextCursor + quota headers
        H-->>J: Parsed Page
        J->>S: Validate, dedupe, commit, checkpoint
        S-->>J: Durable ACK
        J->>Q: Observe quota state, release slot
        J->>J: Next cursor if any
    else 429
        P-->>H: 429 + Retry-After
        H-->>J: Throttled outcome
        J->>Q: Cool down quota pool
        J->>J: Retry same page later, if allowed
    end
```

### 10.1. When Should Permits Be Acquired?

A sound design:

- Uses a bounded admission queue to wait for quota.
- Never holds HTTP connections, response buffers, or worker threads idle for minutes.
- With scarce concurrency slots, **never holds a slot while waiting on `Retry-After`**.
- Ensures both quota and concurrency are valid at actual dispatch time.
- Has rules for unused permits if a pre-granted reservation is delayed or cancelled.

There is no single universal acquire order across libraries. Acquiring a quota token before waiting long on a semaphore can waste the token or dispatch late; acquiring a semaphore before waiting 10 minutes on quota starves slots. A coordinator can acquire **just before dispatch** or use bounded-TTL leases/reservations.

### 10.2. Per-Page State Machine

```text
PAGE_READY
  -> WAIT_QUOTA
  -> WAIT_IN_FLIGHT
  -> REQUEST_RUNNING
  -> PAGE_RECEIVED
  -> VALIDATED
  -> COMMITTED
  -> CHECKPOINTED
  -> NEXT_PAGE

REQUEST_RUNNING -> THROTTLED_429 -> WAIT_QUOTA
REQUEST_RUNNING -> TRANSIENT_ERROR -> BACKOFF -> WAIT_QUOTA
REQUEST_RUNNING -> NON_RETRYABLE_ERROR -> FAILED
ANY_PENDING_STATE -> CANCELLED / DEADLINE_EXCEEDED
```

Never advance the cursor immediately upon receiving 200 if downstream writes can fail. **Checkpoint only after page data is durably persisted** per an exactly-once-at-sink / idempotent-upsert design; if a crash occurs between commit and checkpoint, retrying the same page must handle duplicates safely.

### 10.3. One Provider Key May Be Used Across Multiple Applications

If an API key is shared with services outside your cluster that you do not control, your local or distributed limiter sees only part of the traffic. Treat provider remaining/429 headers as signals to **throttle back**, and coordinate credential ownership/partitioning across teams or partners.

### 10.4. Quota Policy Is Operational Data

A policy should include:

```yaml
# Logical config example, not a standard Kubernetes manifest.
provider: catalog-partner
quotaIdentity: catalog-api-key-prod
limits:
  - scope: api-key
    units: requests
    max: 120
    window: 60s
  - scope: api-key
    units: requests
    max: 10000
    window: 24h
concurrency:
  maxInFlight: 4
pagination:
  maxPageSize: 100
  maxPagesPerJob: 10000
safetyReserve:
  fraction: 0.20
retry:
  maxAttempts: 3
  honorRetryAfter: true
```

This is an **illustrative policy model**; do not assume every provider resets on a 24-hour cycle or uses these exact field names. "Daily" limits may reset at UTC midnight, a specific timezone, rolling 24h, or billing days; follow the official contract.

## 11. Java 17: Parsing `Retry-After` Without Guessing Units

A small utility can parse **the two standard formats** of `Retry-After` without conflating `X-RateLimit-Reset` as an arbitrary wait duration.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String raw, Instant receivedAt) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }
        String value = raw.trim();

        if (value.matches("[0-9]+")) {
            try {
                return Optional.of(
                        Duration.ofSeconds(Long.parseLong(value)));
            } catch (NumberFormatException ex) {
                return Optional.empty();
            }
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            Duration left = Duration.between(receivedAt, retryAt);
            return Optional.of(left.isNegative()
                    ? Duration.ZERO
                    : left);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

**Scope:** this example parses HTTP-date and delta-seconds; it is not a full production scheduler. It uses the client clock when receiving the response; real systems must account for `Date`, network delay, clock skew, huge values, and provider contracts. Never pass negative/invalid values into timers; never ignore the header just because local backoff is shorter.

### 11.1. Never Truncate `Retry-After` to "Fit" the Deadline

```java
Duration requiredWait = RetryAfterParser.parse(
        "30", Instant.now()).orElse(Duration.ofSeconds(1));
Duration remaining = Duration.ofSeconds(4);

if (requiredWait.compareTo(remaining) >= 0) {
    // Do not retry within this operation; checkpoint/defer if job is durable.
}
```

Common mistake:

```java
// WRONG: shrinks minimum 30s wait to 4s, then still sends retry.
Duration actual = requiredWait.compareTo(remaining) < 0
        ? requiredWait
        : remaining;
```

If remaining time is insufficient, stop or defer; never treat sleeping `remaining` seconds as honoring a longer `Retry-After`.

### 11.2. Testing the Parser with a Fixed Clock

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    @Test
    void deltaSeconds() {
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse(
                        "12", Instant.EPOCH).orElseThrow());
    }

    @Test
    void httpDate() {
        Instant received = Instant.parse(
                "2026-12-11T03:04:48Z");
        assertEquals(
                Duration.ofSeconds(12),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 03:05:00 GMT",
                        received).orElseThrow());
    }

    @Test
    void malformedInputHasNoAssumedDelay() {
        assertTrue(RetryAfterParser.parse(
                "tomorrow maybe", Instant.EPOCH).isEmpty());
    }
}
```

When parsing fails, retry policy must apply a defined fallback with bounded attempts rather than retrying immediately. **HTTP-date must have the matching day of the week** when parsed with a strict formatter.

## 12. Local Rate Limiter with Resilience4j: One Process, One Quota Identity

Resilience4j provides a rate limiter for JVM-level permission throttling. Example of **conservative local pacing**:

```java
import java.time.Duration;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig config = RateLimiterConfig.custom()
        .limitForPeriod(1)
        .limitRefreshPeriod(Duration.ofMillis(650))
        .timeoutDuration(Duration.ZERO)
        .build();

RateLimiter localLimiter = RateLimiter.of(
        "catalog-key-prod", config);

if (!localLimiter.acquirePermission()) {
    // Reject/defer locally; DO NOT send HTTP request.
}
```

With this config, theoretical average max is roughly `60,000 / 650 ≈ 92` permissions/minute on **one limiter instance**, below the illustrative 120/minute provider cap, leaving a safety margin. Period-based refilling in the library can yield timing near boundaries that differs from exact millisecond spacing, so test against real quotas.

**Critical limitations:**

- If 4 JVMs share the same API key and each runs this limiter, the theoretical total hits ~368 calls/minute.
- Creating a new limiter per page or request resets the quota and defeats the purpose.
- A local limiter is unaware of out-of-process jobs or other services sharing the key.
- `acquirePermission()` returns false when no permit is available (`timeoutDuration=ZERO`); callers must **defer via a bounded queue** or fail locally instead of spinning in `while(true)`.
- Permits do not bound concurrent requests; add a bulkhead.

### 12.1. Separate Local Admission Failure from HTTP 429

```text
LOCAL_RATE_LIMITED
  Request never sent; no HTTP status from provider.

PROVIDER_429
  Request reached provider/proxy; HTTP 429 response received.
```

Metrics, retry policies, and reset coordination differ. Never synthesize a fake `WebClientResponseException.TooManyRequests` to represent local permit rejection.

### 12.2. Decorators/Operators Can Help, Provided Permit Timing Is Understood

Resilience4j provides decorators for synchronous calls and Reactor publishers via its integration modules. When using `RateLimiterOperator`, verify which subscription checks the permit, whether `timeoutDuration` blocks a worker, and what error type is emitted when rejected. **Place the limiter at the HTTP attempt**, not merely around constructing a cold `Mono` that a caller might subscribe to multiple times.

Library versions and Spring integrations can alter API details; consult docs for your exact version/BOM. This section illustrates a local limiter, not a substitute for a distributed rate coordinator.

## 13. JDK HttpClient: Sequential Paginator with Pacing and Checkpointing

For **one job and one cursor chain**, a safe and verifiable pattern is reading sequentially, **waiting after each page**, checking `maxPages`, and advancing the cursor only after durable writes.

### 13.1. DTOs and Sink Contract

```java
import java.util.List;

public record Product(String id, String name) {}

public record ProductPage(
        List<Product> items,
        String nextCursor,
        boolean hasMore) {}

@FunctionalInterface
public interface PageSink {
    void persistAndCheckpoint(
            List<Product> items,
            String cursorUsed,
            String nextCursor) throws Exception;
}
```

`PageSink` must handle duplicate IDs / idempotent upserts per business rules and persist checkpoints durably alongside page data (or via a protocol ensuring lossless recovery). Never increment an in-memory `pageNumber` variable and call it a checkpoint.

### 13.2. Single-Worker Sequential Paginator

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class SequentialCatalogReader {
    private final HttpClient http;
    private final ObjectMapper json;
    private final String approvedBaseUrl;

    public SequentialCatalogReader(
            HttpClient http,
            ObjectMapper json,
            String approvedBaseUrl) {
        this.http = http;
        this.json = json;
        this.approvedBaseUrl = approvedBaseUrl;
    }

    public void readAll(PageSink sink) throws Exception {
        Set<String> seen = new HashSet<>();
        String cursor = null;
        int maxPages = 10_000;

        for (int pageNumber = 1;
             pageNumber <= maxPages; pageNumber++) {

            URI uri = buildUri(cursor);
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/json")
                    // Token for right API audience added by auth layer.
                    .GET()
                    .build();

            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 429) {
                throw new QuotaDepletedException(
                        response.headers().firstValue(
                                "Retry-After").orElse(null),
                        cursor);
            }
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: "
                        + response.statusCode());
            }

            ProductPage page = json.readValue(
                    response.body(), ProductPage.class);
            if (page == null || page.items() == null) {
                throw new IOException("Invalid page payload");
            }
            if (page.hasMore() &&
                    (page.nextCursor() == null
                     || page.nextCursor().isBlank())) {
                throw new IOException(
                        "hasMore but nextCursor is missing");
            }
            if (page.hasMore() &&
                    !seen.add(page.nextCursor())) {
                throw new IOException("Pagination cursor loop");
            }

            // Persist page and checkpoint BEFORE advancing cursor.
            sink.persistAndCheckpoint(
                    page.items(), cursor, page.nextCursor());

            if (!page.hasMore()) {
                return;
            }
            cursor = page.nextCursor();

            // Conservative per-job pacing AFTER previous page completed.
            // Blocking sleep is acceptable ONLY on a dedicated worker.
            TimeUnit.MILLISECONDS.sleep(650);
        }

        throw new IOException("Maximum page count exceeded");
    }

    private URI buildUri(String cursor) {
        String path = approvedBaseUrl + "/v1/products?limit=100";
        if (cursor != null) {
            path += "&cursor=" + URLEncoder.encode(
                    cursor, StandardCharsets.UTF_8);
        }
        return URI.create(path);
    }
}
```

Simple exception so the controller/job scheduler can separate quota throttling from payload errors:

```java
public final class QuotaDepletedException extends RuntimeException {
    private final String retryAfter;
    private final String cursor;

    public QuotaDepletedException(
            String retryAfter, String cursor) {
        super("Upstream quota depleted");
        this.retryAfter = retryAfter;
        this.cursor = cursor;
    }

    public String retryAfter() { return retryAfter; }
    public String cursor() { return cursor; }
}
```

### 13.3. Example Limitations

This code illustrates **how to structure a cursor chain**, not a production-wide limiter:

- `approvedBaseUrl` must come from an allowlisted configuration with validated scheme/host/port; never from user input or untrusted next links.
- `URLEncoder` applies form-style encoding to **query values**; suitable when the API uses compatible query parsing, though opaque cursor encoding should be verified with the provider. Never run `URLEncoder` on the entire URL or path.
- `Thread.sleep(650)` runs after response/commit—cautious, yet **does not throttle** jobs in other JVMs or replicas.
- A cursor chain is read sequentially, so concurrency on this chain itself is one.
- `ObjectMapper` requires a version supporting Java records and a matching JSON contract. `BodyHandlers.ofString()` needs a size limit at the gateway/transport against untrusted data.
- Rather than sleeping inside the method on `Retry-After`, it throws a typed exception so the scheduler can checkpoint and defer the job.
- Authorization tokens are omitted; add proper audience/scope auth, timeouts, TLS, and response validation.
- `maxPages` is a guardrail; exceeding it must report **job incomplete**, never mark sync successful.
- Lacks a global quota coordinator; add one before HTTP attempts when multiple jobs share a key.

### 13.4. Do Not Discard Succeeded Pages on 429

Suppose pages 1–27 were persisted and page 28 hits 429. The scheduler must checkpoint **the cursor used for page 28** and `Retry-After`—never rewind to page 1, nor advance to page 29 before receiving page 28.

If page 28 was saved yet the process crashed before checkpointing, recovery will re-read page 28. That is why idempotent upserts or transactional sink/checkpoints are required instead of assuming "each page runs once."

### 13.5. Adding HTTP Retries to the JDK Reader

Wrap retries in the exact order:

```text
same cursor
   -> wait for shared quota admission
   -> acquire in-flight slot
   -> send HTTP GET with per-attempt timeout
   -> release slot
   -> if 200: parse / validate / persist / checkpoint
   -> if 429: update pool cooldown, wait >= Retry-After
   -> if transient error: bounded jitter backoff
   -> retry SAME cursor if deadline & attempt budget permit
```

Never apply a blanket "retry all exceptions with 100 ms delay": retries must **re-enter quota admission**, never bypass the limiter.

## 14. Spring RestClient: Applying Limiters at Call Time

In a Spring service using `RestClient`, enforce limits right before executing HTTP:

```java
import io.github.resilience4j.ratelimiter.RateLimiter;
import java.util.concurrent.Semaphore;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class CatalogRestGateway {
    private final RestClient rest;
    private final RateLimiter localLimiter;
    private final Semaphore inFlight = new Semaphore(4, true);

    public CatalogRestGateway(
            RestClient rest, RateLimiter localLimiter) {
        this.rest = rest;
        this.localLimiter = localLimiter;
    }

    public ProductPage fetchPage(String cursor) {
        if (!inFlight.tryAcquire()) {
            throw new LocalBusyException();
        }

        try {
            if (!localLimiter.acquirePermission()) {
                throw new LocalQuotaRejectedException();
            }

            return rest.get()
                    .uri(builder -> {
                        builder.path("/v1/products")
                                .queryParam("limit", 100);
                        if (cursor != null) {
                            builder.queryParam("cursor", cursor);
                        }
                        return builder.build();
                    })
                    .retrieve()
                    .body(ProductPage.class);
        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 429) {
                // Report headers/status to shared quota coordinator.
                // Do not retry immediately inside this method.
            }
            throw ex;
        } finally {
            inFlight.release();
        }
    }
}

final class LocalBusyException extends RuntimeException {}
final class LocalQuotaRejectedException extends RuntimeException {}
```

### 14.1. Why Is This Not Yet a Complete Coordinator?

- `localLimiter` and `Semaphore` live in one JVM; multiple replicas can still exceed key-wide quotas.
- When `Semaphore.tryAcquire()` fails, callers should be **deferred boundedly** or get a local-busy response; never spin-loop endlessly.
- Acquiring the concurrency slot first and performing a fast limiter check (`timeoutDuration=ZERO`) avoids holding slots while waiting on the limiter. If the limiter blocks, avoid holding slots long; replace with a dispatcher or async reservation.
- Catching `429` only notifies the coordinator and does not yet parse reset headers.
- `RestClient` may use JDK or Apache HC5 request factories; configure timeouts, proxies, TLS, pooling, and response body cleanup.
- Never use an overly broad token or follow provider next URLs without an allowlist.
- `ProductPage` reuses the DTO from Section 13; in real projects place each Java class in its own file with proper package imports.

### 14.2. Why Not Wrap Every RestClient Call in 5 Retries?

If every page HTTP call up to page 28 performs 5 attempts, a 500-page cursor chain could issue 2,500 requests and exhaust quotas repeatedly. Bounded retries must consider transient errors, `Retry-After`, deadlines, fresh quota admission, and a **job-wide** retry budget—not just per-method retries.

### 14.3. When 200 Pages Must Be Read Faster

Adding threads only helps with **independent partitions** or offset pages lacking ordering dependencies, and all must still share the same quota. For a single cursor chain, the bottleneck is response latency and sequential cursor issuance, not thread count. Never parallelize a serial cursor with unissued guessed cursors.

## 15. Spring WebClient: Sequential Reads Without Blocking the Event Loop

With reactive HTTP clients, avoid `Thread.sleep` and `Future.get` on event-loop threads. `Mono.delay` delays subscribing to the network publisher **without blocking threads**; however, a delay **per individual job** does not create global rate limiting across concurrent jobs.

### 15.1. Reactive Fetch of One Page

```java
import java.time.Duration;
import io.github.resilience4j.ratelimiter.RateLimiter;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogReader {
    private final WebClient client;
    private final RateLimiter localLimiter;
    private final ReactivePageSink sink;

    public ReactiveCatalogReader(
            WebClient client,
            RateLimiter localLimiter,
            ReactivePageSink sink) {
        this.client = client;
        this.localLimiter = localLimiter;
        this.sink = sink;
    }

    private Mono<ProductPage> fetchPage(String cursor) {
        return Mono.defer(() ->
                // Conservative delay between pages of THIS job only.
                Mono.delay(Duration.ofMillis(650))
                        .then(Mono.defer(() -> {
                            // Permission immediately before exchange.
                            if (!localLimiter.acquirePermission()) {
                                return Mono.<ProductPage>error(
                                        new LocalQuotaRejectedException());
                            }
                            return client.get()
                                    .uri(builder -> {
                                        builder.path("/v1/products")
                                                .queryParam("limit", 100);
                                        if (cursor != null) {
                                            builder.queryParam(
                                                    "cursor", cursor);
                                        }
                                        return builder.build();
                                    })
                                    .retrieve()
                                    .bodyToMono(ProductPage.class);
                        })));
    }

    public Mono<Void> crawl(String cursor, int pagesDone) {
        return Mono.defer(() -> {
            if (pagesDone >= 10_000) {
                return Mono.error(
                        new IllegalStateException("Page cap exceeded"));
            }

            return fetchPage(cursor)
                    .flatMap(page -> {
                        if (page.items() == null) {
                            return Mono.error(
                                    new IllegalStateException(
                                            "Invalid page content"));
                        }
                        if (page.hasMore()
                                && (page.nextCursor() == null
                                    || page.nextCursor().isBlank())) {
                            return Mono.error(
                                    new IllegalStateException(
                                            "Missing next cursor"));
                        }

                        return sink.persistAndCheckpoint(
                                page, cursor)
                                .then(Mono.defer(() ->
                                        page.hasMore()
                                                ? crawl(page.nextCursor(),
                                                        pagesDone + 1)
                                                : Mono.empty()));
                    });
        });
    }
}

interface ReactivePageSink {
    Mono<Void> persistAndCheckpoint(
            ProductPage page, String cursorUsed);
}
```

### 15.2. How to Read This Code

- `Mono.defer` constructs the pipeline per subscription without calling the network at `Mono` declaration time.
- `Mono.delay` delays subscribing to the WebClient publisher without blocking threads via `sleep`.
- The local limiter with zero timeout checks permits right before the request; if denied, it emits a **local admission error** without an HTTP attempt.
- Each page starts **only after `sink.persistAndCheckpoint` completes**; this differs from uncontrolled fetch-ahead pipelines.
- `crawl` does not call `subscribe()` itself; the controller/job owner subscribes once under managed lifecycle.
- On 429, `retrieve` converts it to `WebClientResponseException.TooManyRequests`; an external coordinator handles `Retry-After`, updates global cooldown, and retries the **same cursor** once permitted.
- Checkpoints must be durable/idempotent; `ReactivePageSink` is an application contract and must not wrap blocking database I/O in `Mono.fromRunnable` on the event loop.

### 15.3. Incomplete Aspects and Mandatory Guards to Add

This example covers **one cursor chain of one job**, not a production distributor:

1. Lacks a distributed limiter, so multiple replicas/jobs can still overrun a shared pool.
2. Needs a **global retry budget and `Retry-After` scheduling**; never slap `.retry(1000)` onto `crawl`.
3. Lacks a seen-cursor set; production must detect repeating cursors or use checkpoint/progress detection.
4. Needs buffer/body-size caps if pages exceed memory limits or JSON is oversized.
5. If the provider returns `hasMore=true` with the current cursor, it risks looping; check equality and terminal states.
6. Needs request/response timeouts, TLS, egress allowlists, scoped tokens, and graceful cancellation.
7. Recursive composition at very high page counts must be tested for memory/call-stack behavior in your Reactor version; a stateful iterative orchestrator gives tighter control.
8. `Mono.delay(650ms)` per job slows each job but does not cap the combined rate of 50 concurrent jobs; use **shared admission** or a quota gateway.

### 15.4. Alternative: `expand` for a Single Cursor Chain

When reading pages does not need to wait for persistence before discovering the next cursor:

```java
Flux<ProductPage> pages =
        fetchPage(null)
                .expand(page -> page.hasMore()
                        ? fetchPage(page.nextCursor())
                        : Mono.empty());
```

`expand` can instantiate the next page's publisher as soon as a page arrives; it **does not automatically wait for downstream persistence side effects**. When strict checkpoint consistency is required, use `concatMap` with commit barriers or the `crawl` structure above so reads do not outrun durable writes.

### 15.5. Using `flatMap(..., concurrency)` Appropriately

For multiple independent partitions (e.g., tenants A, B, C with separate cursors):

```java
Flux.fromIterable(partitions)
        .flatMap(partition -> crawl(
                        partition.startCursor(), 0),
                3);
```

Concurrency 3 in `flatMap` bounds only **active chains inside this pipeline**; it does not enforce the provider's cap of 4 concurrent requests if other jobs run simultaneously. Every network attempt must still pass through **shared quota and in-flight gates**.

### 15.6. Reactive Rate-Limit Operators Do Not Replace HTTP 429 Handling

If using Resilience4j Reactor integration such as `RateLimiterOperator`:

```java
// Illustrates placing a local limiter on each HTTP attempt.
Mono<ProductPage> onePage = webClient.get()
        .uri("/v1/products?limit=100")
        .retrieve()
        .bodyToMono(ProductPage.class)
        .transformDeferred(
                io.github.resilience4j.reactor.ratelimiter.operator
                        .RateLimiterOperator.of(localLimiter));
```

Ensure `resilience4j-reactor` matches your version and verify exact API behavior. The operator throttles subscriptions within **one process**, emitting local `RequestNotPermitted` when permits are exhausted. It does not parse `Retry-After` or coordinate quotas across replicas. With WebClient, handle local rejections by deferring/queuing at the job layer rather than spinning with zero-delay retries.

## 16. Distributed Rate Limiting: Never Grant the Entire Quota to Every Replica

### 16.1. Coordination Models

| Architecture | Advantages | Limitations |
| --- | --- | --- |
| Single worker coordinating all reads via a queue | Clear total attempts and cursor ownership | Needs HA and avoids becoming a bottleneck |
| Shared egress quota gateway | Central control over requests, TLS/auth/proxies | Adds network hop and operational overhead |
| Shared token bucket in Redis/DB | Multiple replicas acquire shared permits | Needs atomicity, TTL/clocks, failure strategy |
| Token leases allocating shares to replicas | Cuts round trips to central store | Must prevent oversubscription and reclaim leases |
| Static per-replica partition (sum ≤ provider) | Simple when replica count is fixed | Inflexible; scaling breaks limits if config is missed |

**Rule:** one provider quota identity must have **one logical accounting point**, even across multi-node deployments. Never let every node assume it owns the key's entire quota.

### 16.2. Shared Token Buckets Require Atomic Transactions

One request may simultaneously consume:

```text
key.minute   : 1 unit
key.day      : 1 unit
tenant.minute: 1 unit
endpoint.cost: 3 units
```

Do not decrement four counters via four separate calls where a mid-way failure leaves state inconsistent. Use a single transaction/script/atomic operation covering all checked and updated dimensions, or a reservation protocol with explicit rollback/compensation.

When using Redis Lua/functions/transactions, check hash-slot/cluster constraints, server time, TTL/reset behavior, and true atomicity. **Never read with `GET` and then `INCR` across two network calls** under high quota contention.

### 16.3. In-Flight Permits via Distributed Leases

A "4 concurrent requests" limit requires tracking active request lifecycles. If a replica crashes after acquiring without releasing, permits leak. If a lease expires while the real request is still running, the provider can observe 5 concurrent calls.

A production design must account for:

- Lease TTL sized to maximum request duration.
- Renewal or watchdogs if valid requests run long.
- Fencing/versions so one request never releases another's lease.
- Idempotent release on completion/error/cancellation.
- Observability for stuck leases and crash-recovery cleanup.
- The possibility that the provider keeps running a request after local cancellation.

A plain `Redis INCR/DECR` without recovery is typically insufficient for strict global concurrency caps.

### 16.4. When the Central Store Is Temporarily Unavailable

Options depend on risk appetite:

1. **Fail closed:** pause/defer new HTTP dispatches while keeping jobs durable.
2. **Degraded safe quota:** each replica falls back to a small pre-allocated quota lease whose sum cannot exceed the total cap.
3. **Approved manual override:** for exceptional production incidents with compensating controls.

**Never fail open by letting each replica grant itself 120/min**, because that guarantees quota overruns. When the coordinator recovers, reconcile leases and reset semantics.

### 16.5. Provider 429 Must Update All Workers

Suppose instance A receives 429 with `Retry-After: 30`, while instances B, C, and D keep firing based on local timers. The shared key stays throttled.

Publish observations to **shared quota state**:

```text
quotaIdentity = catalog-api-key-prod
cooldownUntil = provider-safe-time
reason = PROVIDER_429
window = documented-provider-window
source = instance-A
```

All workers under that quota identity must honor the cooldown and wake gradually via pacing/fairness once cooldown ends. A 429 for a tenant-scoped pool need not halt unrelated tenants with independent quotas—verify scope in the contract.

### 16.6. Headers Arriving Out of Order

Request A is sent first and responds slowly; request B is sent later and returns first:

```text
t=1s: response B -> Remaining=4
t=2s: response A -> Remaining=5   (stale observation)
```

If the coordinator sets `remaining = latest response received`, it **increases** quota from 4 to 5 based on A's stale state. Within the same window, apply conservative rules, request/observation sequencing, server reset identifiers, and concurrency-safe updates—never blindly apply `Math.max(current, observed)`.

Inside a stable window, taking the stricter value is safer (though potentially under-utilizing), while on an actual transition to a new window, state must reset properly rather than sticking forever at the old window's low `Remaining`.

### 16.7. Quotas Shared Externally Outside Your Application

If the same API key is also used by another batch service or SaaS integration, your central limiter still sees only a subset of calls. Documented limits act as **upper bounds**; reserve a safety margin and adapt to observed headers/429s. Better yet, obtain dedicated API keys per workload or tenant if supported by the provider.

## 17. Fast Reads Must Never Trade Away Data Completeness

### 17.1. Concurrency and Offset Drift

A dataset is sorted by update timestamp. You read:

```text
t0: offset=0, limit=100    -> ids 1..100
t1: provider inserts item at head of list
t2: offset=100, limit=100  -> may repeat id 100, or skip another id
```

Increasing concurrency does not fix drift; it makes it harder to observe. Prefer:

- Server-issued cursor/snapshot tokens.
- Stable ordering with unique tie-breakers such as `(updatedAt, id)`.
- High-water marks and contract-aligned incremental sync.
- Idempotent upserts/dedup at the sink.
- Periodic reconciliation passes or full syncs when needed.

### 17.2. Cursor Expiry From Waiting Too Long on Quota

Some cursors expire within minutes. If a job hits 429 with `Retry-After=600` seconds, the token can expire. Never retry the same cursor indefinitely once the server returns 410/400 "cursor expired."

Policy must specify:

1. Cursor TTL / snapshot validity.
2. Whether a renew/resume-from-checkpoint API exists.
3. Whether you can restart from a high-water mark or stable sort key.
4. If restarting from scratch, whether the sink deduplicates and retries are bounded.
5. Whether to report "partial sync" instead of marking complete.

### 17.3. Never Mark Sync Complete While Any Page Failed

```text
page 1   -> stored
page 2   -> stored
page 3   -> 429
page 4   -> not requested
...
```

Reporting "sync succeeded" just because pages 1–2 were written is wrong. Job results need explicit states:

| State | Meaning |
| --- | --- |
| `RUNNING` | Reading one or more pages |
| `THROTTLED` | Waiting for quota reset / `Retry-After` |
| `PAUSED` | Paused by operator or backpressure |
| `PARTIAL` | Has data, yet incomplete scan |
| `COMPLETED` | Received terminal pagination condition and committed all valid pages |
| `FAILED` | Unrecoverable error per policy |
| `CANCELLED` | Job cancelled; must know whether checkpoint stays valid |

### 17.4. Checkpoints and Exactly-Once Processing

When a job restarts:

```text
Read page at cursor C
Write 100 items successfully
CRASH before checkpointing next cursor D
Restart from C -> process same 100 items again
```

Without an idempotent sink, data duplicates. Use transactional writes + cursor checkpoints where possible, or idempotent upserts keyed by stable item ID/version with safe replay. **Never cite "HTTP GET is idempotent" to prove the sink is also exactly-once.**

### 17.5. Filtering and Aggregation Can Burn Unexpected Quota

A job aggregating across endpoints:

```text
GET /orders?page=...
For each order:
  GET /customers/{id}
  GET /payments/{id}
```

100 orders/page with 2 secondary calls/order yields ~201 requests/page. This is **HTTP N+1**, which can exhaust quotas even when the paginator only counts one GET/page.

Mitigations:

- Provider batch endpoints when available.
- Valid caching for non-sensitive reference data.
- Deduplicating IDs before calling detail endpoints.
- Provider-supported projection/expand fields (check docs, as they can raise cost units).
- Routing **all HTTP calls** through shared rate admission, not just the page list endpoint.

### 17.6. Never Convert 429 Errors into Empty Pages

Anti-pattern:

```java
try {
    return fetchPage(cursor);
} catch (QuotaDepletedException ex) {
    return new ProductPage(
            java.util.List.of(), null, false); // WRONG
}
```

This makes the job terminate early and report success while losing data. 429 is a **pause/throttle state**, not a terminal pagination condition.

## 18. Observability: Know How Much Was Read and How Much Quota Was Spent

### 18.1. Separate Metrics Across Three Layers

| Layer | Suggested Metric | Meaning |
| --- | --- | --- |
| Logical job | `sync_jobs_started/completed/partial/failed` | Sync jobs, not HTTP calls |
| Pagination | `pages_read_total` | Pages received and validated |
| Pagination | `page_checkpoint_lag` | Pages received yet uncommitted |
| Pagination | `items_read_total` | Item records observed |
| Pagination | `items_upserted_total` | Records successfully inserted/updated |
| Pagination | `duplicate_ids_total` | Duplicates from paging drift/replay |
| Pagination | `cursor_loop_total` | Repeating or non-progressing cursors |
| Provider quota | `quota_tokens_remaining` | Interpreted remaining units per scope/window |
| Provider quota | `quota_cost_units_total` | Estimated/confirmed cost units |
| Provider quota | `quota_wait_seconds` | Time requests spent waiting for permits |
| Provider quota | `provider_429_total` | Actual HTTP 429s from provider |
| Provider quota | `quota_local_rejected_total` | Local gate rejections before sending |
| HTTP transport | `http_attempts_total` | Physical requests actually launched |
| HTTP transport | `http_inflight` | Requests awaiting responses |
| HTTP transport | `http_latency_seconds` | Latency by endpoint alias |
| Retry | `retry_attempts_total` | Attempts beyond initial, by reason |
| Retry | `retry_after_wait_seconds` | Wait time mandated by server |
| Queue | `waiting_jobs` / `queue_depth` | Bounded admission queue |
| Data safety | `partial_sync_age_seconds` | Sync staleness of incomplete data |

Metric names in this table are **suggestions**, not built-ins emitted by Micrometer/Resilience4j or CDNs. Use low-cardinality labels (`provider_alias`, `operation`, `status_class`, `quota_scope`, `reason`), avoiding API keys, raw cursors, user IDs, raw URLs, or Authorization headers.

### 18.2. Minimum Quota Dashboard

A useful dashboard tracks:

- Actual requests/min vs documented quota.
- Remaining/reset per window when emitted by the provider.
- 429 rate and cooldown durations.
- Local quota rejections and deferred jobs.
- In-flight counts and provider concurrency cap.
- p50/p95/p99 page latencies, byte sizes, and decode times.
- Pages/hour and items/minute committed.
- Retry amplification: HTTP attempts / successfully committed pages.
- Partial job ages, cursor expirations, failures, and projected backlogs.

If 429s are zero while backlog grows without bound, the limiter may be overly conservative or actual quota is insufficient for the SLA. If throughput is high while duplicate/missing records grow, the bug is correctness rather than limiter tuning.

### 18.3. Log Throttling Decisions Without Logging Secrets

```json
{
  "event": "quota_admission_deferred",
  "provider": "catalog-partner",
  "operation": "catalog.page",
  "quota_scope": "api-key-minute",
  "reason": "RATE_LIMIT_REMAINING_LOW",
  "required_cost_units": 1,
  "retry_after_ms": 8000,
  "estimated_remaining_units": 0,
  "job_state": "THROTTLED",
  "trace_id": "redacted-correlation-id"
}
```

Never log literal tokens, API keys, cursor queries, raw `next` URLs, PII, or response bodies. Cursors can encode snapshot/tenant/filter details and sometimes act as capability tokens; handle them as sensitive data per contract.

### 18.4. Cross-Replica Synchronization Requires Provider-Side Measurement

A local limiter may report ~90 requests/min per replica, yet the provider observes 350/min and returns 429. Measure:

1. Local admission decisions.
2. HTTP attempts per replica.
3. Totals across replicas/service identities.
4. Provider response quota headers and 429s.
5. Actual outbound attempts at gateways/proxies if present.

Discrepancies can stem from proxy retries, multiple API keys, prefetching, auth token refreshes, or connections resetting before responses arrive.

### 18.5. Error Budgets and Retry Budgets

A system might specify "at most 10% of the quota pool may go to retries." With a 120/min quota, 12 retry calls/minute is a soft cap in this example. Never let a provider outage burn every quota unit on retries instead of useful reads.

When the retry budget is exhausted, move the job to `THROTTLED/PAUSED/PARTIAL` and await recovery per policy. **Do not simply raise max retries** to chase short-term throughput.

## 19. Testing the Limiter: Fake Clocks and Quota Semantics

### 19.1. Decouple Permit Acquisition from Networking

A design may express:

```java
public interface QuotaGate {
    /**
     * Never launch HTTP requests inside this method.
     * If a permit is not immediately available, return defer/reject.
     */
    QuotaDecision tryAcquire(
            String quotaIdentity,
            String operation,
            int costUnits);
}

sealed interface QuotaDecision
        permits QuotaAllowed, QuotaDeferred {}

record QuotaAllowed(String reservationId)
        implements QuotaDecision {}

record QuotaDeferred(
        java.time.Duration minimumWait,
        String reason)
        implements QuotaDecision {}
```

Production implementations must handle:

- Cost units that change after response.
- Reservation expiry/leases when distributed.
- Multiple windows and endpoint/tenant scopes.
- Clock sources, concurrent atomicity, and cancellation.
- Provider cooldowns after 429.

Simulating against a fixed clock proves invariants without waiting full wall-clock minutes.

### 19.2. Invariants to Test

For a quota of 5 requests/10s:

```text
At t=0:    5 eligible permits (if provider allows bursts)
At t=1:    next permit denied/deferred
At t=9.9:  still denied within window
At t=10+:  reset/replenish according to provider algorithm
```

A token bucket with `burst=1` behaves differently from a fixed window for 5 requests at t=0; **tests must reflect the chosen algorithm** rather than applying identical expectations to every limiter.

Property/invariant tests:

- Never exceed the window cap under the modeled algorithm.
- Weighted cost of 3 units deducts 3, not 1.
- Locally rejected requests never touch transport.
- Multi-dimensional admission succeeds only when **all dimensions** have budget.
- Concurrent threads never double-spend permits.
- Cancelled reservations handle refunds per explicit state rules.
- Reset timestamps or clock skew never make counters negative or infinite.
- 429 cooldowns are respected by subsequent requests.
- Queues remain bounded and never accumulate infinitely.
- Multiple replicas sharing one coordinator never exceed the provider identity budget.

### 19.3. Reactor VirtualTime Tests Pacing Without Real Sleeps

This tests **delays between emissions inside one publisher**, not global provider quotas:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactivePacingTest {
    @Test
    void emitsAtConservativeInterval() {
        StepVerifier.withVirtualTime(() ->
                Flux.range(1, 3)
                        .concatMap(n ->
                                Mono.delay(
                                        Duration.ofMillis(650))
                                    .thenReturn(n)))
                .expectSubscription()
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(1)
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(2)
                .expectNoEvent(Duration.ofMillis(649))
                .thenAwait(Duration.ofMillis(1))
                .expectNext(3)
                .verifyComplete();
    }
}
```

`StepVerifier.withVirtualTime` requires constructing the publisher **inside the supplier** so timers use the virtual scheduler. `concatMap` waits for each item to complete before starting the next, spacing emissions by the illustrative delay. When testing real WebClient calls, VirtualTime does not control network timing; use mock HTTP servers and separate tests.

### 19.4. Testing That 429 Never Turns into "End of Pages"

With the JDK reader from Section 13, using MockWebServer 4.x and a sink counting commits:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.net.http.HttpClient;
import java.util.ArrayList;
import java.util.List;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class CatalogQuotaStopTest {
    @Test
    void upstream429StopsBeforeNextCursorAdvance()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setBody("""
                    {"items":[{"id":"A","name":"Item A"}],
                     "nextCursor":"cur-2","hasMore":true}
                    """));
        server.enqueue(new MockResponse()
                .setResponseCode(429)
                .addHeader("Retry-After", "10")
                .setBody("quota exhausted"));
        server.start();

        try {
            SequentialCatalogReader reader =
                    new SequentialCatalogReader(
                            HttpClient.newHttpClient(),
                            new ObjectMapper(),
                            server.url("").toString()
                                    .replaceAll("/+$", ""));
            List<String> committed = new ArrayList<>();

            QuotaDepletedException error = assertThrows(
                    QuotaDepletedException.class,
                    () -> reader.readAll(
                            (items, oldCursor, nextCursor) ->
                                    committed.add(nextCursor)));

            assertEquals("10", error.retryAfter());
            assertEquals("cur-2", error.cursor());
            assertEquals(List.of("cur-2"), committed);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This test incurs ~650 ms real delay due to the reader's active pacing. It proves **page 1 committed and the subsequent 429 was not treated as terminal**; it does not yet verify that the scheduler honors the 10-second `Retry-After` or coordinates multi-replica quotas. The loopback test URL is strictly for mock environments; do not apply production egress allowlists to that host.

### 19.5. 429→200 After Retry-After Scenario

An integration test for the quota coordinator should verify:

```text
Origin response for page C, attempt 1:
  HTTP 429
  Retry-After: 8
Origin response for page C, attempt 2:
  HTTP 200
  nextCursor: D

Assert:
  - attempt 2 uses same cursor C.
  - no HTTP retry before minimum 8s in scheduler's modeled time.
  - attempt 2 goes through shared permit gate again.
  - page C sink commits once under idempotent semantics.
  - checkpoint advances to D only after successful commit.
  - if job deadline < 8s: no attempt 2; job deferred/partial.
```

In tests using a fake clock, distinguish **scheduler time** from **HTTP server wall time**; if verifying real transmission gaps, record monotonic timestamps at the proxy/mock server with generous margins.

## 20. Testing Multiple Replicas, Cursors, and Mutating Data

### 20.1. Shared Quota Across 4 Replicas

Setup:

```text
Quota provider mock: 6 requests / 10s / shared-api-key
Replicas: A, B, C, D
Each replica: 100 pending page reads
Shared coordinator: same quotaIdentity
```

Expected:

- Never exceed 6 permitted dispatches/10s under the mocked algorithm/window.
- Concurrent global acquisitions never double-spend tokens.
- One replica crashing/restarting does not reset the quota pool.
- Provider quota headers are applied according to ordering/window; late responses never inflate remaining counts.
- When the provider returns 429, all replicas slow or pause admission for that quota identity.
- When Redis/coordinator is unavailable, the chosen failure mode is tested (fail-closed / degraded partition).
- When keys rotate, identity/scope migrates cleanly without accidentally summing two pools.

### 20.2. Same Key, Two Quota Windows

Mock:

```text
limit A: 6 requests / 10 seconds
limit B: 12 requests / 60 seconds
```

After the first 12 requests within a minute, the short window may reset multiple times yet **the long window is exhausted**. No further requests may launch until long-window budget returns; tests must verify multi-window gating rather than checking only the short rate.

### 20.3. Weighted Endpoints

```text
quota remaining = 5 units
GET page limit=1000 -> cost=3
GET item details   -> cost=1
POST export        -> cost=5
```

After a page uses 3 units, 2 units remain; an export costing 5 must defer, while a detail call costing 1 may be admitted if fairness/admission policy permits. Never equate remaining call count with cost units when providers enforce weighted costs.

### 20.4. Cursor Loops and Empty Pages With `nextCursor`

Test cases:

1. Page A → B → A: job fails with `CURSOR_LOOP` rather than looping endlessly.
2. Page A is empty while `hasMore=true` and `next=B`: **does not** terminate if contract requires continuing.
3. Page A has `hasMore=true` and `next=null`: fails data/protocol validation.
4. Page A has `hasMore=false` and valid body: commits page then marks completed.
5. Page A has a next link pointing to a foreign host: URI allowlist blocks before sending; never forwards `Authorization`.

### 20.5. Crash Between Commit and Checkpoint

Test:

```text
page C -> sink wrote 100 items
simulate crash before checkpoint to D
restart from cursor C
page C read again
```

Expected: final item count is exact with zero duplicate business side effects. If the sink lacks idempotent upserts or transactions, the job must include a deduplication/reconciliation strategy before claiming completeness.

### 20.6. Provider Inserts/Deletes Records During Offset Pagination

The mock provider inserts an item at the head before the second offset request. Assert:

- If using plain offsets, tests surface duplicates/omissions rather than passing silently.
- If the provider supports snapshot cursors/stable keysets, use them.
- A reconciler compares high-water marks/item IDs when the API lacks snapshots.
- After retrying a page, never increment the offset if the page did not commit.

### 20.7. HTTP Transport and Resource Limits

Scenarios to test with MockWebServer/HttpServer/equivalent fixtures:

- Slow 200 response with oversized body, decoder memory cap.
- TCP connect timeout, TLS hostname verification failure.
- Bounded 401 token refresh; no retries on 403.
- 429 + HTTP-date `Retry-After`.
- 503 + `Retry-After`, 502/504 transient errors.
- Connection reset mid-body; truncated JSON response never checkpoints an unvalidated page.
- Cross-origin redirect; scoped tokens never sent to foreign origins.
- Cancelled subscription/future; connections/permits released and no further pages opened.
- Too many concurrent jobs; bounded queues and local rejections work.

Testing each layer separately makes it easy to isolate bugs in **pagination, limiters, HTTP connectors, proxies, or sinks** instead of bundling everything into one opaque integration test.

## 21. Anti-Patterns That Exhaust Quotas or Lose Data

### 21.1. Creating a New Limiter per Request

```java
// WRONG: every request creates a fresh quota pool.
RateLimiter limiter = RateLimiter.ofDefaults(
        "temp-" + java.util.UUID.randomUUID());
```

A limiter only works when **shared** across calls under the same quota identity. Recreating it resets quota state on every request.

### 21.2. One 120/min Limiter per Replica

**Wrong:** "We have 4 replicas, each configured for 120/min, so we respect the provider's 120/min."  
**Right:** Limits apply per API key/provider scope, not per pod. Use a shared coordinator or allocate shares whose sum stays within the limit.

### 21.3. Using a Semaphore Instead of a Rate Limiter

```java
Semaphore inFlight = new Semaphore(4);
```

This limits to ≤4 concurrent calls in one JVM, yet if each GET finishes in 10 ms, calls/minute can still skyrocket. A separate rate limiter is required.

### 21.4. Increasing Concurrency Immediately on Seeing 429

429 is a signal to slow or pause admission, not "requests are queuing because we lack threads." Raising concurrency usually triggers more rejections and retry amplification.

### 21.5. Sleeping One Second per Request Without Coordination

```java
// WRONG when many threads run concurrently:
Thread.sleep(1000);
sendRequest();
```

100 threads sleeping for one second and waking up together can launch **100 simultaneous requests**. Use a shared schedule/gate to pace start times across workers.

### 21.6. Retrying Every 429 Immediately

```java
return httpCall().retry(100);
```

A retry loop ignoring `Retry-After` and bypassing the shared limiter quickly drains quotas and causes cascading failures. Separate local quota rejections from upstream 429s.

### 21.7. Waiting on `Retry-After` While Holding Connection/Bulkhead Slots

Sleeping 60 seconds inside a `Semaphore` critical section or with an unclosed response body pins scarce resources while idle. Release slots/close responses and defer the job to a durable scheduler/queue.

### 21.8. Mapping 429 to an Empty List

```java
catch (QuotaDepletedException ex) {
    return java.util.List.of(); // WRONG: loses remaining pages.
}
```

Pause/defer at the **same cursor**, set job status `THROTTLED/PARTIAL`, and never mark completed.

### 21.9. Advancing the Cursor Before Commit

```text
Receive nextCursor=D
Save checkpoint=D
Persist page C -> FAIL
```

The job resumes at D and drops page C. Commit page data and checkpoints together with matching durability guarantees, or rely on idempotent replays.

### 21.10. Computing `nextCursor` from Page Numbers

Opaque cursors may hold snapshot state or server-side pointers. Never decode, increment, or substitute `lastId` unless documented by the provider. Use only the server-issued cursor per contract.

### 21.11. Raising Page Size Unboundedly

Fewer requests do not mean lower total cost if the provider bills by items/bytes, or if huge responses trigger timeouts and heap pressure. Check provider max page sizes and weighted costs.

### 21.12. Using Unbounded `flatMap` to Fetch All Pages

`Flux.flatMap` with high concurrency can spawn more requests and buffers than quotas permit. Cursor chains cannot run in parallel when the next cursor is unknown. Use bounded concurrency only on independent partitions, backed by a shared admission gate for all HTTP attempts.

### 21.13. Ignoring Daily Quotas While Minute Quota Remains

A 120/min limiter does not enforce 10,000/day. A long job can burn the daily budget in the morning and block critical operations all day. Multi-window admission must check every budget.

### 21.14. Treating the `Remaining` Header as Exact Real-Time Truth

Seeing 10 units left does not mean 10 requests can fire simultaneously when multiple consumers share a key. Observations lag and race; maintain safety margins and an atomic coordinator.

### 21.15. Increasing `Remaining` from Stale Responses

Responses can arrive out of order; an older response with a higher `Remaining` does not mean quota refilled. Merge state by window/sequence instead of blindly overwriting.

### 21.16. Relying on Caching for "Free Quota" Without Checking Provider Rules

Local cache hits save origin requests, yet conditional HTTP GETs/304s are still **requests** and may still consume quota. Caching private or stale inventory data also carries correctness/privacy risks. Check contracts and freshness policies.

### 21.17. Unaccounted Hedged Requests

Sending duplicate GETs to two provider replicas to cut tail latency can **consume two quota units** even when one is cancelled. Hedging must be acceptable to the provider and explicitly budgeted; never enable it blindly on tightly metered paginated reads.

### 21.18. Assuming Client-Side Cancellation "Refunds Quota"

Client cancellation does not prove the provider never received the request. Once sent, never auto-refund tokens/units unless explicitly confirmed by an accounting contract.

### 21.19. Unbounded Queues to Avoid Returning 429 to Callers

Thousands of requests waiting for permits can breach deadlines, exhaust memory, and produce unpredictable latency. Apply local backpressure/deferral with bounded queues and clear statuses.

### 21.20. Leaving Tokens/Cursors in Logs

Cursors or next links can encode filters, tenants, and snapshot capabilities; Authorization tokens are credentials. Use hashes/aliases for diagnostics and never log raw values into logs or metrics.

## 22. Practical Scenarios and Guided Solutions

### A — Four Replicas, One API Key

The provider allows 100 requests/minute/key. Four pods are each configured for 100 requests/minute. The provider observes 300–380 requests/minute.

**Answer:** Limiters must be scoped by **API key**, coordinating pods via a shared coordinator/egress gateway or partitioned budgets summing to ≤100. Never rely on autoscalers to substitute for coordination.

### B — Concurrency 4 Yet Still Getting 429s

Each request takes 20 ms with 4 concurrent permits. The provider allows only 60 calls/minute.

**Answer:** A semaphore bounds in-flight calls, not RPS. Add a rate/pacing limiter; 4 fast concurrent requests can still fire thousands of calls per minute.

### C — 30 Additional Tasks Sharing the Quota

A full sync uses 90/120 calls/min while the UI already needs 60 calls/min, triggering 429s from the provider.

**Answer:** Total demand 150 > 120. Apply global budgeting, priority/fair scheduling, reserved UI capacity, delayed full sync, or negotiate a higher quota. Never add more threads.

### D — `Retry-After` 60 Seconds, Deadline 5 Seconds

The provider returns 429, and the caller request has only 5 seconds left.

**Answer:** Do not retry after 5 seconds and do not return an empty page. Return a deferred/rate-limited outcome per contract or hand off to a durable checkpointed job; never violate the server's 60-second floor.

### E — API Has Both Minute and Day Limits

The application stays under 100/min yet hits 10,000/day; every subsequent GET is rejected.

**Answer:** A per-minute limiter is insufficient. Implement multi-window quota admission; have the scheduler project completion and pause/defer before exhausting daily caps, reserving headroom for high-priority workflows.

### F — Cursor Loop A → B → A

A buggy provider re-emits a previously seen token. The job loops until quota runs out.

**Answer:** Detect repeating/non-progressing cursors, cap `maxPages`, and fail with a protocol error. Never retry the loop as if it were a transient network failure.

### G — Empty Page With a `nextCursor`

The API returns `items=[]`, `hasMore=true`, and a new cursor.

**Answer:** Follow the contract and read the next page; never treat empty `items` as terminal when `hasMore`/`nextCursor` governs termination.

### H — Half the Items Duplicated After Retry

A page was persisted yet the app crashed before checkpointing; restart re-fetches the page.

**Answer:** Sinks need idempotent upserts or atomic data+checkpoint commits rather than assuming end-to-end exactly-once. Track duplicate metrics and verify final outputs.

### I — `Remaining` on an Older Response Exceeds a Newer One

Response B (`Remaining: 4`) arrives first; response A (`Remaining: 7`) arrives later in the same window.

**Answer:** Never blindly set `remaining = 7`. Track window identity, sequence/observation ordering, conservative updates, and other in-flight calls.

### J — Provider Charges Cost by Page Size

GET 100 items = 1 unit, GET 1,000 items = 4 units; the client assumed every HTTP call cost 1 unit.

**Answer:** Switch to a weighted quota where every request reserves its actual cost; evaluate throughput per unit cost and bytes, not just call counts. Fewer requests can cost more units.

### K — Next URL Points to a Foreign Host

A page response carries `next=https://untrusted.example/collect`, and the crawler attaches the Bearer token.

**Answer:** SSRF / credential leak. Never follow absolute next URLs without validating scheme/host/port and origin identity; prefer server-defined cursors over a fixed base URL. Never forward tokens cross-origin.

### L — 429 Converted into Success

An error handler returns `Collections.emptyList()` after hitting 429, causing the job to report a full sync.

**Answer:** 429 carries no terminal pagination semantics. Hold the current cursor, mark `THROTTLED/PARTIAL`, and resume per quota. Never convert transport failures into valid business emptiness.

### M — Crawler Consumes 100% Quota and Slows Logins

The same API key serves both scheduled syncs and interactive authentication-related calls.

**Answer:** Verify whether sharing one key is truly necessary. If so, reserve interactive capacity, enforce per-operation priorities, and cap retry budgets. If supported by the provider, split credentials/scopes/quotas by workload.

### N — Single Cursor Chain Spawns 50 Threads

The API only returns `nextCursor` after returning the previous page. A team launches 50 worker threads to "read faster."

**Answer:** Extra threads cannot parallelize a cursor-dependent chain. Optimize page size, latency, controlled processing overlap, or partitioned endpoints if provided. Never guess unissued cursors.

### O — Redis Quota Coordinator Fails

When Redis disconnects, every replica falls back to a local limiter at full 120/min.

**Answer:** This is an unsafe fail-open. Choose fail-closed / durable deferral or pre-allocated quota leases summing under the provider cap; alert operators and reconcile on recovery.

### P — Metadata Fetch Has Huge Bodies

One page returns tens of MiB and the parser buffers all of it while 10 pages run concurrently.

**Answer:** Rate limiters do not protect memory. Lower page size/concurrency, cap response bodies, use streaming parsers, bounded sinks/backpressure, and processing budgets. Combine rate, in-flight, and backpressure layers.

### Q — 304 and Quotas

The client sends conditional GETs and the origin returns 304. The team assumes "no body downloaded means no quota consumed."

**Answer:** 304 saves bytes yet remains an HTTP attempt. Providers may meter quota by request or cost; confirm the contract before assuming free calls in quota accounting.

### R — Offset Drift After Provider Inserts an Item

A job reads offset 0 then offset 100; the provider inserts a new item at the head between calls.

**Answer:** Items may duplicate or be skipped. Switch to snapshots/cursors or keysets with dedup/high-water strategies, and test mutations between pages. Rate throttling does not fix consistency.

### S — Proxy Retries 429 Even After Application Waits

The application logs 1 retry while the origin sees 3 attempts due to proxy/SDK auto-retries.

**Answer:** Audit retries across HTTP client, proxy, service mesh, and gateway; assign one retry owner and measure actual attempts at origin/gateway. Never equate 1 app retry with 1 provider request.

### T — Full Sync Cannot Finish Within SLA

A job needs 20,000 page requests while daily quota has 5,000 calls remaining; business wants it done today.

**Answer:** Impossible under current quota unless requests can be shrunk via appropriate batching/page sizes. Schedule across days, switch to incremental exports/bulk APIs, or negotiate higher quotas—never bypass caps via concurrency or multiple IPs.

## 23. Production Implementation Checklist

### Understand the Quota Contract

- [ ] Identify exact provider quota identity: API key, application, tenant, IP, OAuth client, or endpoint.
- [ ] Know all short/long windows, reset times, and timezones.
- [ ] Know whether the provider uses fixed/sliding/token bucket or only a documented upper bound.
- [ ] Know burst capacity, per-route cost units, and max in-flight limits.
- [ ] Know whether failed requests, 304, 401, and 429 consume quota.
- [ ] Know the exact format/units of every rate-limit header and `Retry-After`.
- [ ] Assign an owner to update policy when the provider changes contracts.

### Paginator and Data Design

- [ ] Pagination stops per `nextCursor`/`hasMore`/`total` contract, not empty-items guesses.
- [ ] Opaque cursors are preserved verbatim and encoded per query/path contract.
- [ ] Enforced `maxPages`, response byte caps, max elapsed time, and cursor-loop guards.
- [ ] Checkpoints commit only after page data is safely persisted.
- [ ] Sink uses idempotent upserts or atomic data+checkpoint transactions.
- [ ] Snapshot/keyset/high-water strategies handle mutating data.
- [ ] Never call cross-origin next URLs or leak tokens to unapproved origins.
- [ ] Never mark `COMPLETED` while pages remain unresolved after 429/timeouts.

### Rate, Concurrency, and Backpressure

- [ ] All outbound attempts under a quota identity share the same quota admission logic.
- [ ] Never create a new rate limiter per page or request.
- [ ] Separate concurrency/bulkhead caps from rate limiters.
- [ ] Bounded queues/backpressure cover page decode/persist and pending jobs.
- [ ] Retry budgets and safety reserves protect critical operations.
- [ ] Multi-replica deployments coordinate or enforce verified sum-bounded quota shares.
- [ ] Multi-window and weighted-cost checks execute atomically where required.
- [ ] Coordinator failures do not fail open to full local quotas.
- [ ] Quota permits and in-flight leases handle cancellation/crash cleanup.
- [ ] On 429, global cooldown applies to the exact scope without stampeding retries.

### HTTP Client and Retries

- [ ] Distinguish 429s from local quota rejections.
- [ ] `Retry-After` supports seconds and HTTP-dates, with bounds and clock skew handling.
- [ ] Never retry earlier than `Retry-After` or when remaining deadline is insufficient.
- [ ] Retry only eligible errors, counting every attempt including the initial one.
- [ ] Retries keep the same cursor rather than advancing before page commit.
- [ ] Retries pass back through quota admission instead of bypassing the limiter.
- [ ] HTTP transport/SDK/gateway/mesh retries are controlled and actually measured.
- [ ] Token refresh, timeouts, TLS, connection pooling, and egress allowlists are configured.
- [ ] Cancellation cleans up orphaned work and releases resources/permits.
- [ ] Reactive pipelines never block the event loop with `sleep` or `get`.

### Observability and Data Quality

- [ ] Measure actual provider requests, local permits, 429s, cooldowns, and quota wait times.
- [ ] Measure committed pages/items, duplicate IDs, cursor loops, and partial job age.
- [ ] Measure latencies, queue depth, in-flight counts, retry amplification, and memory bytes.
- [ ] Alert when quota nears exhaustion or backlog cannot finish before deadline.
- [ ] Use low-cardinality labels on quota metrics; never log API keys or cursors.
- [ ] Schedule periodic reconciliation for missing/duplicate items when snapshots are unavailable.
- [ ] Clearly distinguish `THROTTLED`/`PARTIAL`/`FAILED`/`COMPLETED` job states.

### Testing

- [ ] Fake-clock tests for fixed/sliding/token buckets and retry delays.
- [ ] Concurrent multi-window + weighted-cost admission tests.
- [ ] 429 with `Retry-After`, malformed HTTP-dates, and mismatched reset-header units.
- [ ] Cursor chain A→B→A, empty with `hasMore`, and missing `nextCursor`.
- [ ] 4-replica test sharing one quota identity against one provider window.
- [ ] Coordinator outage, lease expiry, cancellation, and crash/restart tests.
- [ ] 200-page test mutating data between calls with an idempotent sink.
- [ ] Transport tests for 401/403/429/503, slow bodies, timeouts, TLS, and redirects.
- [ ] Queue overflow, worker pool saturation, and backpressure tests.
- [ ] Origin request-count assertions to catch hidden proxy retries.

## 24. Per-Page Decision Flowchart

```mermaid
flowchart TD
    A["More pages to read?"] --> B{"Deadline & max-pages left?"}
    B -- "No" --> X["PAUSED/PARTIAL/FAILED per contract"]
    B -- "Yes" --> C["Build page request with cursor & quota cost"]
    C --> D{"Shared quota has permits?"}
    D -- "No" --> E["Bounded wait/defer job, keep cursor"]
    E --> B
    D -- "Yes" --> F{"In-flight slot available?"}
    F -- "No" --> G["Bounded admission queue/reject"]
    G --> B
    F -- "Yes" --> H["HTTP GET with timeout/TLS/auth"]
    H --> I{"Result?"}
    I -- "429" --> J["Parse Retry-After, cool down quota identity"]
    J --> K{"Deadline enough to wait?"}
    K -- "Yes" --> E
    K -- "No" --> X
    I -- "Transient 5xx/network" --> L["Bounded backoff + jitter"]
    L --> B
    I -- "Nonretryable" --> M["FAILED + diagnostic"]
    I -- "200 page" --> N{"Payload/cursor valid?"}
    N -- "No" --> M
    N -- "Yes" --> O["Persist + dedupe + checkpoint"]
    O --> P{"Provider indicates more pages?"}
    P -- "Yes" --> A
    P -- "No" --> Q["COMPLETED"]
```

This flowchart illustrates **responsibilities**, not every edge case of quota algorithms, multiple windows, or exactly-once sinks. When races occur between acquiring permits and acquiring slots, the coordinator must handle leases/reservations accurately; never assume "reaching node H" by itself guarantees the provider will not see quota overruns.

## 25. Conclusion

Throttling reads to match provider quotas is not as simple as adding `sleep(1000)` to a loop or tweaking thread counts. A reliable HTTP client integration controls **request rates, multi-window budgets, weighted costs, concurrency, retries, and backpressure** under **the exact quota identity scope** enforced by the provider.

In the **Pagination and Aggregation** chapter, the paramount goal is pagination correctness: reading cursors in order, never treating 429s as empty pages, never advancing checkpoints before data is persisted, avoiding skipped/duplicated records when source data mutates, and preventing retries from exhausting quotas. With Java/Spring, JDK HttpClient, RestClient, and WebClient are the HTTP transport tools; **rate coordination, queue fairness, distributed accounting, and job recovery must be deliberately engineered**.

Start from the **provider's real quota contract**, conservative pacing, and explicit deadlines; build a shared admission gate across jobs and replicas; honor `Retry-After` and retry budgets across all attempts; and verify with HTTP request counts and fake-clock/network tests. A slower yet complete, checkpointed job that respects upstream stability is far more reliable than a fast job that blows past quotas, triggers retry storms, or falsely reports success before reading every page.
