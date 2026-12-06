# Rate Limiting, Waiting Queues, and Overload Control

An HTTP system may run smoothly at 100 requests per second, yet when traffic surges to 1,000 requests per second, responses slow down, memory climbs, connection pools exhaust, queues lengthen, and eventually nearly every request times out. The instinctive reaction is often "add more threads" or "let requests wait longer". Those two changes sometimes make the outage worse: they push extra work into an already saturated database and tie up resources for requests the client is no longer waiting on.

An **overload control** system has a different goal: *keep accepted work within useful serving capacity, emit clear signals when rejecting or delaying, and protect accepted requests from cascading collapse*.

~~~text
                      1,000 requests/s arrive
                                |
                                v
                  [Rate limit / quota control]
                      |                |
                      |                +--> 429 Too Many Requests
                      v
                 [Admission control]
                      |                |
                      |                +--> 503 Service Unavailable
                      v
                   [Bounded queue]
                      |                |
                      |                +--> Reject when full
                      v
                  [Workers / DB / I/O]
                      |
                      v
                 200 / 201 / 4xx / ...
~~~

This diagram illustrates *one* possible arrangement. In practice, limits may sit at the CDN, API gateway, application, or directly in front of expensive dependencies; some systems **reject immediately instead of queueing**. What matters is knowing *which mechanism controls what* and *which HTTP response tells the client accurately what happened*.

The lesson **"Rate Limiting, Waiting Queues, and Overload Control"** belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Within the HTTP request–response journey across URLs, methods, statuses, headers, bodies, protocol versions, and connections, it focuses on **protecting client–server availability** under rising traffic while interpreting messages, caches, redirects, content negotiation, and transport errors with accurate HTTP semantics.

**After this lesson, you will be able to:**

- Distinguish **rate limits, quotas, concurrency limits, queue limits, backpressure, load shedding**, and **circuit breakers**.
- Read **429 Too Many Requests**, **503 Service Unavailable**, **Retry-After**, and **RateLimit** fields accurately; avoid treating every error as "retry immediately".
- Choose among **fixed window, sliding window, token bucket, leaky bucket**, and concurrency limits based on burst tolerance, fairness, accuracy, and cost.
- Estimate queue behavior using **arrival rate, service rate, concurrency, and Little's Law**, while recognizing tail latency and saturation.
- Place policies across **edge, gateway, application, and database pools** without duplicating quotas or flooding downstreams.
- Design **retries with budgets, exponential backoff, and jitter**, applied only to operations safe under an idempotency contract.
- Practice with **HTTP messages, Java/Spring Boot, Java HttpClient, curl**, metrics, and load testing in authorized environments.

## 1. Understanding the Core Problem: Capacity, Traffic, and Queues

### 1.1. Incoming Traffic Does Not Equal Completed Work

Notation:

- \(\lambda\): request **arrival rate** entering the system, in requests/s.
- \(\mu\): **useful completion rate** under the current workload, in requests/s.
- \(N\): requests currently waiting or executing inside a chosen boundary.
- \(W\): time a request spends inside that boundary.

Hypothetical example:

~~~text
Arrival rate:           150 requests/s
Sustainable completion: 100 requests/s
Difference:              50 requests/s
~~~

If everything is accepted with no change in capacity, the backlog **tends to grow**. After 10 seconds, an idealized backlog could grow by ~500 requests, before accounting for timeouts, retries, drops, and throughput degradation under saturation. This is an **illustrative model**, not an exact law for every dynamic queue.

### 1.2. Why Growing the Queue Does Not Add Capacity

Suppose a service sustainably finishes 100 requests/s. Raising the queue from 100 to 10,000 slots may delay returning errors, yet **adds zero processing capacity**. Requests stuck behind thousands of others wait too long and become useless.

~~~text
                  Small queue                      Huge queue
Incoming reqs --> [....] --> workers      --> [........................] --> workers
                     |                                    |
                Reject early                       Wait long, easily time out
                     |                                    |
              Client knows load is high           Client retries add more load
~~~

Queues help absorb **short fluctuations**, yet must enforce **bounds on both count and wait time** aligned with workload and user deadlines.

### 1.3. Capacity Is Not One Fixed RPS for Every Request

| Workload | Possible Cost |
|---|---|
| GET /health returning a few bytes | Very little CPU/DB |
| GET /products with CDN HIT | May never touch the application |
| GET /search complex query | DB CPU and I/O |
| POST /checkout | Locks, transactions, dependencies |
| POST /upload 50 MB | Bandwidth, body streaming, storage |

Thus **100 RPS of checkout** and **100 RPS of health checks** do not consume equal resources. A limiter counting every request as 1 can be unfair; sometimes **weighted costs** or separate pools are needed for expensive operations.

### 1.4. Saturation and Non-Linear Queue Wait Growth

When load nears capacity, small fluctuations in service time or arrival bursts can stretch queue waits dramatically. Even when CPU utilization is below 100%, the system can saturate on **DB connections, mutexes, thread pools, network egress, or external API quotas**.

Never conclude "CPU is at 40% so we can take 40% more traffic". Measure the **actual limiting resources**, in-flight requests, queue depth, p95/p99, and errors.

### 1.5. The Goal Is Useful Throughput, Not Accepting Everything

A server returning clean 200s for 100 requests/s is far more useful than one "accepting" 300 requests/s and holding them until timeout while clients keep retrying. Optimize for:

- **Completion rate within deadline**.
- **Latency distribution**, especially p95/p99.
- **Error rate and recovery time**.
- **Fairness** across clients/tenants.
- **Resource health** across CPU, memory, connections, and queues.
- **Business correctness**, e.g., never creating duplicate payments on retries.

## 2. Distinguishing Six Load-Control Tools

These terms frequently coexist in one system and **do not replace one another**.

| Mechanism | What Does It Bound? | Example |
|---|---|---|
| **Rate limit** | Requests/units per time interval or average pace | 100 requests/minute per API key |
| **Quota** | Total allowance over a period or budget | 1 million API calls/month |
| **Concurrency limit** | Tasks actively executing simultaneously | Max 40 concurrent DB queries |
| **Queue limit** | Pending tasks allowed to wait / max wait time | Max 80 queued requests, max 200 ms |
| **Backpressure** | Signal from consumer to producer to slow down | Client stops launching new work, cuts concurrency |
| **Load shedding** | Proactively dropping/rejecting lower-value work when overloaded | Return 503 to new requests to protect accepted ones |

### 2.1. Rate Limit: Capping Arrival Pace

Suppose an API key is allowed **60 requests/minute**. If a client fires 200 requests in one second, the limiter may return **429** even while server CPU sits mostly idle: that is a **usage policy**, not necessarily a server outage.

Conversely, a client sending only 30 requests/minute of heavy report downloads can still overload the service. Rate limits do not replace concurrency or cost controls.

### 2.2. Quota: Long-Term Consumption Budget

Quotas often map to billing cycles, organizations, accounts, apps, or features:

~~~text
Plan BASIC:
  20,000 API calls/day
  5 concurrent report jobs

Plan PRO:
  200,000 API calls/day
  20 concurrent report jobs
~~~

This is a business example. Exhausting a quota may require **upgrading plans, waiting for the next billing cycle, or contacting support**, rather than retrying after 1 second.

### 2.3. Concurrency Limit: Simultaneous Work in Progress

A service may handle 200 requests/s on average when each takes 20 ms, yet fail to run 200 requests **at the exact same instant** when all grab DB connections or memory together.

A **semaphore** is a simple way to bound handlers entering a critical section. Yet placing the semaphore **after** acquiring a DB connection fails to protect the DB pool at the right point.

### 2.4. Queue Limit: Bounded Waiting

A useful queue specifies:

- **Capacity**: maximum pending items?
- **Max wait**: how long may a request wait?
- **Scheduling policy**: FIFO, priority, weighted fair queueing?
- **Cancellation**: are tasks dropped if the client disconnects or deadlines expire?
- **Admission outcome**: what response is returned when full?

An unbounded queue can turn a short burst into an **`OutOfMemoryError`, surging p99, and cascading failure**.

### 2.5. Backpressure: More Than Returning a Status Code

Backpressure can take several forms:

- HTTP server returns **429/503** and clients slow down.
- Client SDK lowers **concurrency** when latency/errors rise.
- Queue consumer pulls fewer jobs concurrently.
- HTTP/2 or QUIC transport paces bytes via **flow control**.

**Transport flow control is not an application rate limit.** HTTP/2 stream windows pace bytes on the wire; they do not decide how many API calls per minute a user may invoke.

### 2.6. Load Shedding: Saying "No" Early to Keep the System Healthy

When a new request has little chance of finishing within deadline, rejecting early beats adding it to the queue:

~~~text
New request arrives
       |
       v
Sufficient capacity and deadline?
    /               \
  Yes               No
   |                 |
Accept          Reject quickly
   |             with honest HTTP status
   v                 |
Process         Client can back off
~~~

Rejecting is not automatically a design failure; **controlled rejection** is often how you preserve availability for requests that can still succeed.

## 3. HTTP Overload Responses: 429, 503, and Retry-After

A sound policy limits internally while signaling **accurate HTTP semantics** to clients. In particular, distinguish **the client exceeded its own limit** from **the service is temporarily unable to serve**.

### 3.1. 429 Too Many Requests

**429 Too Many Requests** is defined in RFC 6585 for when a client sends too many requests in a given amount of time per server policy.

~~~http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 10:00:00 GMT
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "API key exceeded short-term rate limit."
}
~~~

What clients should understand:

- This request **was not accepted under the rate policy**; do not assume business work occurred.
- **Retry-After: 30** indicates waiting roughly **30 seconds** before retrying per header semantics.
- Never retry immediately on 429, and never multiply traffic with parallel retries.
- Status 429 **does not prove server CPU is saturated**: the limit may enforce fairness or commercial plans.

Recovery timing and retry eligibility must follow the **API contract**; a monthly quota cannot be solved by waiting a few seconds.

### 3.2. 503 Service Unavailable

**503 Service Unavailable** indicates the service is temporarily unable to handle requests, such as during maintenance or overload. For system-wide gateway/app overload, 503 usually communicates the reason better than 429.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is overloaded; try again later."
}
~~~

**503 does not guarantee every request can be retried safely.** For a payment POST, the app needs **commit-state visibility** and idempotency; an upstream/network failure after side effects started does not guarantee zero state mutation.

### 3.3. 429 or 503 per Scenario?

| Scenario | Usually Appropriate HTTP Status | Notes |
|---|---|---|
| An API key exceeds 100 calls/min | **429** | Rejected per key policy |
| A tenant exceeds allocated request quota | **429** | Reset/recovery tied to quota period |
| Entire worker pool overloaded | **503** | Service temporarily unavailable |
| Gateway has no healthy upstream | **503** | Distinguish from upstream itself returning 503 |
| Gateway waits too long on upstream | **504 Gateway Timeout** | Not 429 |
| Gateway receives invalid upstream response | **502 Bad Gateway** | Separate gateway error |
| Server times out receiving request from client | **408 Request Timeout** | Do not default to rate limit |
| Payload exceeds allowed size | **413 Content Too Large** | Size policy, not 429 by default |
| Endpoint fails in app logic | Appropriate 4xx/5xx | Never turn every error into 503 |

A single endpoint can return **429 for rate limits** and **503 for overload admission control**. Status codes should reflect the **actual reason**, not whichever middleware happened to catch it first.

### 3.4. Retry-After Takes Two Formats

Under HTTP Semantics, **Retry-After** can be:

~~~http
Retry-After: 15
~~~

meaning **delay-seconds**; or an HTTP-date:

~~~http
Retry-After: Sun, 29 Nov 2026 10:10:00 GMT
~~~

specifying a calendar timestamp. With HTTP-date, clients must account for local clocks, `Date` headers, and clock skew. Never write a parser expecting only integers that crashes when a server sends a valid HTTP-date.

### 3.5. Is Retry-After Mandatory?

No. A **429** or **503** response may omit `Retry-After`. Clients need a fallback policy: bounded exponential backoff, jitter, a retry budget, or no retry depending on request and API.

**Never treat missing Retry-After as permission to retry immediately.** Even when present, `Retry-After` neither guarantees success nor "reserves a spot" for the next request.

### 3.6. RateLimit Header Fields

RFC 9333 defines header fields for communicating limits:

~~~http
HTTP/1.1 200 OK
RateLimit-Limit: 100
RateLimit-Remaining: 23
RateLimit-Reset: 42
Content-Type: application/json

{"items":[1,2,3]}
~~~

Informational meanings:

- **RateLimit-Limit**: limit value relevant to the active policy.
- **RateLimit-Remaining**: remaining quota advertised by the server.
- **RateLimit-Reset**: relative time until the quota resets per policy.

These fields are **not a reservation protocol**: state can change due to concurrent requests, multiple windows/quotas, or distributed backends. Clients must not assume **Remaining=23** guarantees the next 23 requests will succeed.

### 3.7. RateLimit-Policy and Advertising Policies

A service may advertise policy structure where supported:

~~~http
RateLimit-Policy: 100;w=60
~~~

This illustrates **100 units in a 60-second window** under RateLimit policy syntax. Exact semantics depend on the RFC/implementation and combined policies; never assume only **one** window or backend algorithm exists.

Some products use custom headers such as:

~~~http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795946400
~~~

**`X-RateLimit-Reset` has no single universal format** across providers (it may be Unix epoch or another unit). Consult the API documentation rather than confusing it with RFC `RateLimit-Reset`.

### 3.8. Which Signal Takes Priority When Multiple Headers Appear?

If a response includes both **Retry-After** and RateLimit fields, follow the published API contract and avoid retrying early. Never assume **RateLimit-Reset** is a Unix timestamp or always equals **Retry-After**.

A resilient client should:

1. Check status 429/503 first.
2. Parse `Retry-After` if present and valid.
3. Read RateLimit metadata per supported version/contract.
4. Enforce **local retry budgets, operation deadlines, and jitter**.
5. Never retry unsafe operations without an idempotency contract.

### 3.9. 429/503 Are Not Network Transport Errors

When a client receives:

~~~http
HTTP/1.1 429 Too Many Requests
~~~

it received **a valid HTTP response**. That differs fundamentally from **DNS failures, TLS handshake failures, TCP resets, or timeouts with no response**.

In metrics, separate **HTTP responses** (429, 503) from **transport failures**. Both may fail an operation, yet diagnosis and retry handling differ.

### 3.10. Headers Do Not Replace API Documentation

Two APIs can both return 429 yet mean different things:

- API A enforces a short burst limit, suggesting retrying after a few seconds.
- API B exhausted a paid monthly quota.
- API C caps concurrent jobs and requires status polling.

Clients must understand **endpoint contracts, billing/quota rules, and side-effect semantics**. Never build a generic "429 handler" that sleeps 1 second and retries every API forever.

## 4. Rate-Limiting Algorithms: Choosing by Burst Behavior and Precision

### 4.1. Fixed Window Counter

Divide time into fixed intervals, e.g., each minute:

~~~text
12:00:00 ............ 12:00:59 | 12:01:00 ............ 12:01:59
       Window A                 |        Window B
       max 100                  |        max 100
~~~

Each request increments the current window's counter; over 100 is rejected.

**Pros:** simple to implement with counters and TTLs. **Cons:** *boundary bursts* — a client can send ~100 requests at the end of minute A and ~100 at the start of minute B, producing nearly 200 requests in a brief span without exceeding either window's quota.

### 4.2. Sliding Log

Store each request's timestamp for a client, prune entries older than the **last 60 seconds**, and decide.

~~~text
now = 12:01:17
window = [12:00:17, 12:01:17]
count timestamps in this moving interval
~~~

**Pros:** tightly tracks a rolling window. **Cons:** high memory and per-request cost under heavy traffic; requires clock/consistency handling when distributed.

### 4.3. Sliding Window Counter

Track counters for the current and previous windows, taking a weighted estimate over the remaining overlap:

\[
\widehat{N} = N_{\mathrm{current}}
  + \alpha N_{\mathrm{previous}},\qquad 0 \le \alpha \le 1
\]

**Pros:** far less state than a sliding log. **Cons:** it is an **approximation**, potentially diverging from exact request timestamps in the prior window; formulas and edge cases vary by implementation.

### 4.4. Token Bucket

A "bucket" holds tokens:

- Maximum capacity \(B\) tokens.
- Refills at rate \(r\) tokens/second.
- Each request consumes one or more tokens.
- When tokens are insufficient, **reject**, wait, or route per policy.

~~~text
Tokens refill at 10/s
          |
          v
   +------------------+
   | capacity B = 20  |
   | available tokens |
   +------------------+
          |
          v
    request cost=1?
       /       \
   Enough     Short
      |          |
  Subtract 1   429 / deny
    Accept
~~~

A token bucket allows **bursts up to accumulated bucket capacity** after idle periods while maintaining a **long-term average pace** near the refill rate.

### 4.5. Leaky Bucket / Paced Output

A common leaky-bucket use case is **smoothing output rate**:

~~~text
Burst input
  |||||||||
     |
     v
  [bounded buffer]
     |
     | steady service rate
     v
   | | | | |
~~~

If the buffer fills, new requests are rejected or handled per policy. Across literature and tools, *leaky bucket* can refer either to a metering algorithm equivalent to token bucket or to a pacing queue; check the specific implementation to know whether it **meters** or **queues to smooth traffic**.

### 4.6. Algorithm Comparison

| Algorithm | Burst Support | Memory / State | Accuracy and Trade-Offs |
|---|---|---|---|
| Fixed window | Large boundary bursts | Low | Easy to build, skewed at window boundaries |
| Sliding log | Tightly bounds rolling window | High per request count | More accurate, timestamp storage cost |
| Sliding counter | Dampens boundary bursts | Low–medium | Approximate estimate |
| Token bucket | Bursts up to bucket capacity | Low per key | Controls both burst and long-term average |
| Queue-style leaky bucket | Smooths output pace | Buffer + timer/worker | Adds wait time; requires bounded queue |

### 4.7. No Algorithm Is "Best" for Every API

Choose by answering:

- Are users allowed **legitimate bursts**?
- Do you need a **hard rolling 1-minute cap** or a long-term average?
- Does every HTTP request cost 1, or do **cost weights** differ?
- How many users/API keys exist and how much state is needed?
- Does the limiter run on one instance or **distributed**?
- Are **per-tenant fairness** or endpoint-class rules required?
- When a distributed store fails, should the policy **fail-open** or **fail-closed**?

A fast algorithm lacking proper identity or concurrency protection will still fail to protect the system under overload.

## 5. Token Bucket: Numerical Model and Implementation Choices

Token bucket is an intuitive model separating **burst allowance** from **average sustained pace**.

### 5.1. Token Update Formula

Suppose at time \(t\) the bucket holds \(T(t)\) tokens. After elapsed time \(\Delta t\) without consumption:

\[
T(t+\Delta t)=\min\big(B,\ T(t)+r\Delta t\big)
\]

where:

- \(B\): bucket capacity.
- \(r\): token refill rate per second.
- \(\Delta t\): elapsed interval **in seconds**.

When a request of cost \(c\) arrives:

\[
\text{allow} \iff T(t) \ge c,\qquad
T_{\mathrm{after}}=T(t)-c
\]

If short on tokens, the limiter can reject or compute a wait time; **waiting is optional, not mandatory in token bucket**.

### 5.2. Example: B=20, r=10 tokens/second

Initially the bucket is full with **20 tokens**. Suddenly **35 GET requests** arrive nearly simultaneously, each costing **1 token**:

~~~text
Capacity = 20
Initial tokens = 20
Requests at once = 35

Allowed immediately = 20
Rejected/deferred = 15
Tokens left = 0
~~~

With no further arrivals, after **0.5 seconds** the bucket refills ~**5 tokens**; after **1 second** ~**10 tokens**, capped at 20. Rejecting the 21st request immediately does not prove the server is CPU-bound: it reflects the rate policy.

### 5.3. Capacity B Differs from Rate r

| Configuration | Possible Burst After Idle | Approx. Long-Term Rate |
|---|---|---|
| B=5, r=10/s | Up to 5 cost-1 requests when full | 10/s |
| B=20, r=10/s | Up to 20 | 10/s |
| B=100, r=10/s | Up to 100 | 10/s |

Increasing `B` allows bigger bursts without **increasing refill rate**. Against spike-sensitive dependencies, an oversized `B` can let huge simultaneous bursts through; pair with a **concurrency limit**.

### 5.4. Estimated Wait Time

If the bucket has \(T=1\) token left, a request needs \(c=5\) tokens, and \(r=2\) tokens/s, the **ideal** wait to accumulate 4 more tokens is:

\[
\Delta t = \frac{\max(0,c-T)}{r}=\frac{5-1}{2}=2\ \text{seconds}
\]

**This is no guarantee** the request will succeed after exactly 2 seconds: competing requests may grab tokens, refills may be quantized, distributed nodes may drift, or another policy may still reject it.

### 5.5. Weighted Tokens

An API might assign:

~~~text
GET /health          cost = 1
GET /products        cost = 1
GET /reports/heavy   cost = 10
POST /export         cost = 20
~~~

When costs reflect relative CPU/DB or commercial expense, weighted limiting is fairer than flat 1-per-request counting. However:

- Cost estimates can be inaccurate or vary with payload size.
- Never allow clients to self-declare a lower cost than actual work.
- One request can stress **multiple resources** (CPU, DB, bandwidth).
- Weighted rate limits still need **concurrency limits and circuit breakers** to protect downstreams.

### 5.6. Race Conditions

Two threads reading **1 token** and both subtracting 1 will violate the limit if updates are non-atomic.

~~~text
Thread A reads token=1
Thread B reads token=1
Thread A allows
Thread B allows
=> 2 requests allowed despite only 1 token
~~~

Use tight **critical sections or atomic operations** per bucket. For distributed stores, use appropriate atomic primitives (e.g., server-side atomic scripts/ops where state lives); incrementing counters and checking across nodes without synchronization can overshoot limits.

### 5.7. Clocks and Monotonic Time

Within one JVM, measuring **elapsed refill time** with **`System.nanoTime()`** avoids wall-clock jumps. For calendar-based quotas (daily/monthly) or multi-node coordination, use consistent wall-clock/store time policies.

Never compare raw nanoseconds across **two different JVMs**; `nanoTime` is not a global absolute timestamp.

### 5.8. Should Handlers Sleep Waiting for Tokens?

An implementation may:

- **Fail fast** returning 429 immediately.
- Wait very briefly if the client's deadline still has room.
- Place requests into a queue with explicit **capacity and max wait**.

Never let 10,000 HTTP threads call **`Thread.sleep`** waiting on refill. That ties up worker slots, degrades the server, and starves later requests that do have tokens.

### 5.9. Token Bucket Alone Does Not Guarantee Fairness Under Contention

Suppose tenant A sends 1,000 requests/second while tenant B sends 1 request/second. With a single global first-come bucket, A can drain nearly all tokens, rejecting light tenant B too.

Consider **per-tenant buckets**, reserved capacity, or weighted fair scheduling. Adding per-tenant rate limits still does not remove the need for a **global overload guard** protecting total resources.

## 6. Queues, Little's Law, and Deadlines

A queue converts **arrival bursts** into **waiting latency**. It buffers brief spikes, yet if it grows unchecked it destroys p95/p99 and creates memory pressure.

### 6.1. Little's Law in Steady State

\[
L=\lambda W
\]

Where:

- \(L\): average jobs inside the measured boundary.
- \(\lambda\): average throughput crossing the boundary in steady state.
- \(W\): average time a job spends inside the boundary.

If a system completes **80 requests/s** on average and each stays **0.1 s**, average in-system requests are roughly:

\[
L = 80\times0.1 = 8
\]

This is a **long-term mean**, not directly p99 or the number of threads to configure.

### 6.2. Queue-Only Form

When the same assumptions hold, you can isolate the queue itself:

\[
L_q=\lambda W_q
\]

Suppose the queue holds **40 waiting requests** on average at **100 requests/s** steady throughput; average queue wait is roughly:

\[
W_q = \frac{L_q}{\lambda}=\frac{40}{100}=0.4\ \text{seconds}
\]

**0.4 seconds is the mean**, not a guaranteed wait for the request at the tail. To protect p95/p99, measure queue wait histograms and deadlines.

### 6.3. Is an Expired-Deadline Request Worth Processing?

~~~text
Client deadline: 500 ms
Queue wait:      600 ms
Handler time:    100 ms
~~~

This request already missed its deadline before the handler started. Running it anyway burns DB writes and CPU for a caller that gave up. Still, servers do not always detect client cancellations instantaneously; applications benefit from **deadline/cancellation propagation** per capability and contract.

### 6.4. Both Queue Capacity and Max Queue Wait Matter

Example:

~~~text
Max pending count = 100
Max queue wait = 200 ms
~~~

You can reject because **item count is full** even if wait looks short, or reject because **remaining deadline is too short** even if the queue has slots. A policy capping count alone without max wait causes excessive latency whenever service rate drops.

### 6.5. Why Queue Size Cannot Be Derived Mechanically from Throughput

If target completion is **100/s** and desired average queue wait is ≤**0.1 s**, Little's Law suggests **~10 waiting requests on average** in steady state. Yet queue capacity should not simply be hard-set to 10 from that calculation: arrival bursts, variance, multi-class workloads, and tail latency must be tested.

### 6.6. FIFO Can Cause Head-of-Line Blocking

~~~text
FIFO queue:
  [10s Report] [tiny GET] [tiny GET] [tiny GET]
~~~

With a single worker, a 10-second report at the head stalls tiny GETs behind it. You can split **work queues**, prioritize classes appropriately, or isolate expensive jobs separately.

Beware: strict priority for tiny GETs can **starve** report jobs. Fair scheduling and reserved capacity must balance each workload's SLO.

### 6.7. Queue Memory and Metadata

Every queued request can retain:

- Request objects and headers.
- Authentication context.
- Buffered request bodies or references.
- Futures, promises, and callbacks.
- Timeout/cancellation state.
- Connection/stream resources.

A 10,000-entry queue is rarely just 10,000 integers. For large request bodies, buffering can cause **memory exhaustion** or disk spill.

### 6.8. Where Do Queues Live?

~~~text
Client request
    |
    v
Gateway accept backlog
    |
    v
Gateway upstream queue
    |
    v
Application worker/executor queue
    |
    v
Database connection pool queue
    |
    v
Database lock / I/O wait
~~~

**Queue A being empty does not mean there are no large queues elsewhere.** Each tier can accumulate pending requests, driving total latency and hard-to-trace timeouts. Know which layers are allowed to queue and enforce end-to-end bounds.

### 6.9. Shrinking Queues Does Not Mean Eliminating Burst Absorption

A short queue can absorb **20–50 ms** bursts without failing user requests. The goal is not "zero queue" everywhere, but **a bounded queue that preserves deadline compliance**.

### 6.10. When Service Rate Drops

If the DB suddenly slows down, capacity may drop from 100/s to 30/s. A queue size tuned for old capacity becomes far too deep. An adaptive controller adjusting concurrency/queue admission from **observed latency, queue wait, and errors** can help, provided damping guards prevent oscillation.

## 7. Overload Control: Admission, Backpressure, and Load Shedding

### 7.1. Admission Control Before Expensive Work

Admission control decides **whether a request may begin consuming expensive resources**. It can evaluate:

- Remaining tokens/quotas.
- In-flight request counts.
- Queue space and **deadline**.
- Downstream health.
- Workload priority.
- User/tenant/organization budgets.

~~~text
Request arrived
    |
    v
Authenticated identity available?
    |
    v
Rate budget?
  /     \
 No     Yes
 |       |
429      v
      Global capacity?
        /     \
      No      Yes
      |        |
     503       v
          Deadline feasible?
            /        \
           No        Yes
           |          |
          503       Execute
~~~

This is an example flow; in practice you may check **global capacity before expensive auth** to protect authentication endpoints. Rejection paths themselves must remain cheap.

### 7.2. Failing Fast Beats Late Timeouts

Suppose a request cannot finish within a **1-second deadline**:

| Behavior | Client Wait Time | Server Impact |
|---|---|---|
| Reject with 503 right at admission | ~10–30 ms illustrative | Preserves workers for other requests |
| Queue 3 seconds then time out | Over 1 second or longer | Ties up state, swells backlog, triggers retries |

Figures are illustrative. Sensible **early rejection** must pair with client retry policies so clients do not immediately storm back with 503 retries.

### 7.3. Backpressure Along a Service Chain

~~~text
Mobile clients
    |
    v
API Gateway
    |
    v
Order Service ---> Payment Service ---> Database
     ^                ^                    ^
     |                |                    |
   Throttle        Cap in-flight        DB pool limit
   new work        + timeouts
~~~

If Payment Service handles at most 100 concurrent transactions, Order Service should not open 5,000 outgoing calls to Payment and wait. It should cap **per-dependency concurrency**, use short queues, or propagate overload upstream.

### 7.4. Circuit Breakers Differ from Rate Limiters

A **circuit breaker** tracks outcomes of dependency calls:

~~~text
Closed: allow calls, collect errors/latency
  |
  | failure threshold tripped
  v
Open: fail fast on new calls
  |
  | cooldown / recovery check
  v
Half-open: allow small probe batch
  |
  v
Closed or back to Open
~~~

Rate limiters cap **usage pace**; circuit breakers shed calls when a **dependency appears unhealthy**. A healthy service exceeding quota needs a rate limiter; a failing dependency even at low traffic may need a circuit breaker.

### 7.5. Bulkheads: Containing Blast Radius

Suppose one application serves:

~~~text
/checkout  -> DB + payment
/search    -> Search backend
/report    -> Expensive reporting
~~~

If report jobs share all workers and DB connections, they can cause checkout failures. **Bulkheads** isolate pools, concurrency budgets, or reserved slots per class so one overloaded subsystem cannot sink the entire app.

Do not create dozens of arbitrary tiny pools; measure utilization and effectiveness.

### 7.6. Adaptive Concurrency Limits

A controller can tune max in-flight counts from latency/queueing signals to track usable capacity:

~~~text
Observed latency jumps / errors rise
  -> tighten concurrency admission

Steady state, low queues, low errors
  -> probe gently upward per policy
~~~

There is no universal rule like "if latency > 100 ms, drop 10 workers". Adaptive algorithms need **baselines, smoothing, hysteresis, min/max bounds, and load tests** to avoid wild oscillations.

### 7.7. Priority-Based Load Shedding

During overload, a system may prioritize:

1. Requests with tight deadlines that still have a good chance to succeed.
2. Critical transactions with contracts and idempotency.
3. Lightweight read requests preserving basic usability.
4. Deferrable background jobs.

However, "priority" must never become **off-contract discrimination** or accidentally starve other tenants. Apply fairness rules and auditing.

### 7.8. Cancelling No-Longer-Needed Work

If a client times out or disconnects, the backend may still be running a heavy query. Propagating **cancellation/deadlines** to DB and outbound HTTP calls frees resources when safe.

**Never automatically roll back an already-committed business action** merely because the client disconnected. Separate *cancelling uncommitted work* from *compensating committed business actions*.

### 7.9. When Overload Cascades Into Cascading Failure

~~~text
Service C slows down
    |
    v
Service B holds many connections waiting on C
    |
    v
Service B runs out of workers -> responses slow
    |
    v
Service A retries B multiple times
    |
    v
Traffic to B/C swells -> failures spread widely
~~~

Defenses include **deadline-aware timeouts**, per-dependency concurrency caps, bounded queues, circuit breakers, budgeted retries, and load shedding.

### 7.10. Request Timeouts Do Not Automatically Free Every Resource

A client may time out at 2 seconds while the backend stays blocked in non-cancellable I/O or a lock. Monitor **in-flight work, thread states, and actual cancellation rates**, not just 504s or client timeout counts.

## 8. Where to Place Limits: Edge, Gateway, Application, and Downstream

A resilient architecture typically uses **complementary mechanisms across layers**, not identical duplicate quotas at every hop.

~~~text
                 Internet clients
                        |
                        v
                 CDN / WAF / Edge
               [coarse abuse control]
                        |
                        v
                   API Gateway
             [API key / tenant quotas]
                        |
                        v
                Application ingress
              [global in-flight limit]
                        |
               +--------+--------+
               |                 |
               v                 v
        Reporting worker     Checkout worker
        [small pool]          [reserved pool]
               |                 |
               +--------+--------+
                        |
                        v
                 DB / Dependencies
              [connection/call limits]
~~~

### 8.1. Edge / CDN / WAF

Well suited for:

- Blocking abusive bursts and floods early.
- Applying coarse IP/network limits when justified.
- Protecting bandwidth and app ingress before traffic hits origin.

Limitations:

- Edge may **not yet know authenticated tenant/API key identities**.
- IP addresses are frequently shared behind NATs and corporate proxies.
- Multiple edge regions require state coordination for global quotas.

### 8.2. API Gateway

Usually has routing and authentication context to enforce:

~~~text
tenant_id + endpoint_class + API_key_plan
~~~

Gateways also track rejected request statuses to return **429**, or upstream health to return **503**. Still, overload **inside specific downstream services** often needs local caps too.

### 8.3. Application Layer

The application knows:

- Which endpoints are costly (reports, exports, searches).
- Which operations need idempotency protection.
- Tenant and authorization semantics.
- Internal queue and pool health.

It can cap in-flight work or return **202 Accepted** for jobs **actually durably queued into an async workflow**, if supported by the contract. **Never use 202 to disguise an overload rejection.**

### 8.4. Dependency-Specific Limits

A Payment Service has different capacity from a Database:

~~~text
Payment API:
   max concurrent outbound calls = 20

Database:
   connection pool size = 30
   max expensive reports = 5
~~~

These numbers are illustrative. Derive caps from **metrics and load tests**, never copy them blindly from a blog post across environments.

### 8.5. Multi-Tier Limits Can Cause Surprises

Example:

~~~text
Gateway: 100 req/s per tenant
App:     80 req/s total per instance
Pods:    5
~~~

The gateway admits 100 req/s overall while each pod enforces an 80 req/s local bucket. "On paper" capacity is 400/s, yet **local 429s** can still trigger if load balancing skews traffic or one pod loses capacity.

Never assume **`global limit = sum(local limits)`** under traffic skew or autoscaling. Policies must state clearly whether limits are **cluster-wide per tenant** or **per instance**.

### 8.6. Duplicating Identical Quotas Is Poor Defense-in-Depth

If a tenant gets 100 req/min at the gateway and the app also enforces 100 req/min on a misaligned window, mysterious early 429s happen. Better to assign distinct roles:

- **Gateway:** business quotas.
- **Application:** global in-flight guard.
- **Dependencies:** resource concurrency guards.

Each tier has a clear purpose and telemetry, making debugging far easier.

### 8.7. Multi-Region / Global Limits

If a tenant has a global quota of 1,000 req/min, **two regions each independently allowing 1,000/min** can allow up to 2,000 req/min for distributed clients.

Enforcing global quotas requires coordination:

- Centralized/partitioned counters or token allocation.
- Redis/DB/KV stores with appropriate atomic primitives.
- A quota-distribution model with an **acceptable error margin**.
- A plan for store latency or outages.

**Strict global exactness costs network latency, availability, and consistency.** Not every endpoint should block on a global lock when approximate quotas suffice.

### 8.8. Fail-Open vs. Fail-Closed When the Limiter Store Fails

| Policy | What Happens | Trade-Off |
|---|---|---|
| **Fail-open** | Admits requests when quota cannot be checked | Favors availability, risks abuse/overload |
| **Fail-closed** | Rejects requests when quota store is unreachable | Protects quotas, risks broad outages |
| **Local fallback** | Uses a temporary local budget | May overshoot global quota; needs expiry/caps |

Choose per endpoint and security/business risk. Never default to fail-open on high-cost or brute-force-sensitive endpoints without risk review.

## 9. Identity, Fairness, and Limiter Security

A limiter cannot function reliably without knowing **who it is limiting**.

### 9.1. Per-IP Limits Are Not Per-User Limits

One public IP can represent:

- Thousands of mobile users behind carrier-grade NAT.
- An entire company behind a corporate proxy.
- An ISP gateway.
- A cloud egress gateway.

Thus **100 requests/minute per IP** can unfairly lock out innocent users. Meanwhile, an attacker spread across thousands of IPs bypasses per-IP caps. Use per-IP limits for coarse abuse defense, and **trusted authenticated identity** for per-account/per-tenant quotas.

### 9.2. `X-Forwarded-For` and Proxy Trust Boundaries

A request may carry:

~~~http
X-Forwarded-For: 203.0.113.10, 10.10.0.5
~~~

If requests arrive straight from the Internet, **a client can spoof `X-Forwarded-For`**. Never use this header as a limiter key unless your edge strips/overwrites untrusted values and you verify the trusted proxy chain.

Similarly, RFC 7239 **`Forwarded`** requires explicit trust boundaries. For per-tenant quotas, authenticated/authorized identity is far more reliable than inferring users from IPs.

### 9.3. Authenticated API Keys / Tenants

A clean pipeline:

~~~text
API key -> authenticate -> tenantId
tenantId + endpointClass -> rate bucket/quota
~~~

Never put raw API keys into metrics/logs or use unnormalized keys as high-cardinality labels. Use **normalized internal IDs** or policy-compliant hashing/anonymization, and aggregate metrics without logging secrets.

### 9.4. Authentication Endpoints and Brute-Force Defense

A login endpoint lacks an authenticated identity upfront. Limiting only by `userId` **after login succeeds** offers zero protection against password guessing. Combine:

- Coarse per-source/network limits.
- Per-account/login-identifier throttling with account-enumeration protection.
- Device/session risk signals where permitted.
- Global overload guards.
- Dedicated auditing and security policies.

**Rate limiting does not replace MFA, credential hygiene, or anti-credential-stuffing defenses.** Nor should 429 responses leak whether an account exists.

### 9.5. High-Cardinality Key Exhaustion

If an attacker sends every request with a random key, a per-key bucket with no TTL/eviction inflates memory:

~~~text
unique keys = 1 million
state per key = 200 bytes (illustrative)
total raw state ~200 MB
~~~

That excludes object, map, and lock overhead. Safeguards:

- TTL/expiration for inactive keys.
- Maximum tracked keys or admission caps.
- Sensible eviction strategies.
- Rate/auth checks before allocating per-key state.
- Monitoring memory and key cardinality.

### 9.6. Fairness: One Tenant Must Not Monopolize Global Capacity

Example:

~~~text
Global capacity 100 RPS
Tenant A sends 1000 RPS
Tenant B sends 10 RPS
~~~

Under pure first-come FIFO admission, tenant A can consume all slots. A balanced design combines:

~~~text
Per-tenant rate budget
          +
Global concurrency guard
          +
Reserved priority / fair queue
~~~

Fair scheduling offers many options: round-robin, weighted fair queues, plan-based shares, reserved slots. None are free; weigh **quota/billing contracts, small-tenant latency, and starvation risks**.

### 9.7. Align Limits with Actual Request Cost

Counting `GET /reports` as 1 request can be unfair when report sizes vary wildly. Limits can track:

- Requests/s.
- DB query cost units.
- Uploaded/downloaded bytes.
- Concurrent long-running jobs.
- Per-tenant CPU/compute budgets.

True cost is sometimes known only **after execution**. You can admit via *upfront estimates* and reconcile actual cost afterward per contract; never let clients freely self-report costs.

### 9.8. Avoid Over-Exposing Internals in Rate-Limit Responses

RateLimit headers help cooperative clients, yet avoid leaking:

- Internal database or cluster names.
- Resource usage of other tenants.
- Internal network topology.
- Anti-fraud buckets or detection keys.

An HTTP 429 should return **just enough helpful metadata** (`Retry-After`, documented policy, request ID), keeping internal diagnostics in secured telemetry.

## 10. HTTP Versions, Connections, Bodies, Caching, and Redirects Under Overload

### 10.1. HTTP/1.1 Keep-Alive Is Not a Business Concurrency Limit

Keeping TCP connections open saves handshakes. Yet one connection carries sequential requests over time, and clients can open multiple connections.

**Max connections ≠ max requests/s ≠ max in-flight DB queries.** If the goal is protecting the database, enforce limits where database operations are known.

### 10.2. HTTP/2 Multiplexing

HTTP/2 multiplexes streams on one connection. Settings like **`SETTINGS_MAX_CONCURRENT_STREAMS`** bound concurrent streams accepted by an endpoint, yet:

- They do not define API-key or tenant quotas.
- They do not replace time-window rate limits.
- They do not distinguish cheap vs. expensive requests.
- They do not protect DB pools unless linked to application admission.

Clients can send perfectly valid streams while still overwhelming business logic.

### 10.3. HTTP/3 and QUIC Flow Control

HTTP/3 runs on QUIC with stream and byte flow control. **Byte/stream flow control** protects buffers and transport; it does not know `GET /report` costs 10 tokens or that a tenant exhausted its quota.

Never confuse stream/connection resets with HTTP 429/503 responses carrying headers. They belong to different layers.

### 10.4. Large Upload Bodies and Late Admission

~~~text
Client POST /upload 1 GB
   |
   | nearly all body bytes already uploaded over Internet
   v
Server finally checks quota and returns 429
~~~

This wastes bandwidth and server resources. Whenever possible, validate **authentication, quotas, and content length** before reading the full body, or issue pre-authorized upload sessions/targets.

**`Expect: 100-continue`** helps some clients wait for server header approval before sending bodies, though client and proxy support varies so early body transmission can still occur.

### 10.5. Content-Length and Transfer Encoding

Servers can enforce body size limits:

~~~http
HTTP/1.1 413 Content Too Large
~~~

when payloads exceed policy. For chunked/streaming bodies or untrusted/missing `Content-Length`, enforce limits on **actual received bytes**, not just client-supplied headers.

**`413` differs from `429`:** an oversized file will not become valid by retrying 10 seconds later.

### 10.6. Rate Limiting Before or After Cache?

~~~text
Client -> CDN cache HIT -> 200
                 |
                 +--> never reaches origin
~~~

If the limiter sits only at the origin, **cache HITs consume zero origin quota**. If quotas bill per API call, you may want to count cache hits at the gateway/edge; if quotas protect the DB, counting cache hits may be counterproductive.

**Policies must state which layer accounts for quotas**, rather than saying "100 requests/minute" without specifying how `304`/cache HITs are counted.

### 10.7. `304`, `429`, and Caching

**`304 Not Modified`** is a cache validation outcome, neither a redirect nor an overload error. Validation requests still consume some network and server capacity despite lacking a full body.

`429` responses can reflect per-account or per-IP state and require cautious caching headers, such as:

~~~http
Cache-Control: private, no-store
~~~

preventing shared caches from returning one user's rate-limit error to another. **Never assume 429 is cacheable like 200**; follow HTTP caching semantics and data privacy policies.

### 10.8. `503` Through a CDN or Proxy

A `503` can originate from:

- CDN/WAF.
- API gateway.
- Application.
- Upstream service.
- Maintenance rule.

Never see **`503 Service Unavailable`** and automatically assume **the Java backend ran out of threads**. Inspect **request IDs, status source, proxy metrics, and response headers/logs** to locate the emitter.

### 10.9. Redirects Multiply Requests and Quota Consumption

~~~text
GET /old -> 301 /new
GET /new -> 200
~~~

The client generated **two HTTP requests** when following the redirect; each tier may count both depending on policy. Excessive 301/302 hops inflate load and latency, especially when CDN/gateway caches diverge.

Never try to save quota by stripping security-critical HTTPS redirects; publish canonical HTTPS URLs directly and document redirect accounting in the API contract.

### 10.10. Content Negotiation and Quotas

An API may return compact JSON to client A and a huge CSV to client B:

~~~http
Accept: application/json
~~~

versus:

~~~http
Accept: text/csv
~~~

Costs differ sharply for the same URI. **`Accept-Encoding`**, `Content-Encoding`, `Vary`, compression CPU, and response byte counts also shift server load. Weighted limits can reflect this when backed by empirical metrics.

### 10.11. Do Not Let All Overloads Degrade Into TCP Resets

Returning a **`429/503` with `Retry-After`** tells cooperative clients why they were rejected and how to back off. Under severe overload, however, a server can **run out of capacity even to build HTTP responses**, causing connection resets.

Place admission early enough to preserve capacity for health checks, metrics, and clean rejections. Do not expect every DDoS request to receive a tidy JSON 429.

## 11. Responsible Clients: Retries, Backoff, Jitter, and Idempotency

Even a well-protected server can be knocked down if clients handle 429/503 by **retrying immediately**, or if every proxy hop retries the same request multiple times.

### 11.1. Retry Storms

~~~text
1,000 clients all receive HTTP 503
             |
             | retry immediately after 0 ms
             v
1,000 new requests hit at the exact same instant
             |
             v
Service still overloaded -> another 503
             |
             v
Self-amplifying loop
~~~

Even if a backend only hiccupped for a couple of seconds, synchronized retries can prolong an outage indefinitely. Use **backoff + jitter + attempt budgets + deadlines + idempotency**.

### 11.2. Exponential Backoff

One common model:

\[
d_n = \min(d_{\max},\ d_0 2^n)
\]

where \(d_0\) is the base delay and \(n=0,1,2,\ldots\) for successive retries.

Example with \(d_0=0.2\) seconds and \(d_{\max}=5\) seconds:

~~~text
Retry wait #1: up to 0.2 s
Retry wait #2: up to 0.4 s
Retry wait #3: up to 0.8 s
Retry wait #4: up to 1.6 s
Retry wait #5: up to 3.2 s
Further: cap at 5 s
~~~

These are **ceilings before jitter**, not rigid send schedules shared by all clients.

### 11.3. Jitter Desynchronizes Retries

If every client waits exactly 1, 2, and 4 seconds, requests still arrive in synchronized waves. With **full jitter**, pick randomly:

\[
\text{delay}_n\sim U(0,\ d_n)
\]

Clients spread retries across time, smoothing thundering herds. Other options include **equal jitter** and **decorrelated jitter**; what matters is bounding budgets and testing behavior rather than picking arbitrary infinite random sleeps.

### 11.4. Respect Retry-After Without Exceeding Operation Deadlines

If a server returns:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

yet the business operation needs a result within **5 seconds**, the client **must not sleep 30 seconds and proceed as if nothing expired**. Instead it can:

- Stop retrying and report "try again later" to the caller.
- Move work to a background workflow with its own deadline if designed for it.
- Inform the user instead of holding an open HTTP connection waiting.

`Retry-After` is **guidance on when to retry**, not a mandate for every caller to block until then.

### 11.5. Bounded Attempts

Illustrative client contract:

~~~text
maxAttempts = 3      # includes the initial request
totalDeadline = 5 s
maxBackoff = 2 s
retryableStatuses = {429, 503}
allowedMethods = {GET, HEAD} in this use case
~~~

Never confuse **3 attempts** with **3 retries**: 3 attempts means the first request plus at most **2 retries**.

### 11.6. Do Not Retry Every Status

| Outcome | Retry by Default? | Why |
|---|---|---|
| 200/201 success | No | Already succeeded |
| 400 Bad Request | Usually no | Client must fix input |
| 401 Unauthorized | Never blindly | Needs authentication refresh/flow |
| 403 Forbidden | Never blindly | Access is denied |
| 404 Not Found | Contract-dependent; usually no | Resource absent in context |
| 409 Conflict | Depends on conflict/idempotency contract | Waiting briefly rarely resolves state conflicts |
| 413 Content Too Large | Never resend same payload | Must shrink or split payload |
| **429** | Possibly after backoff per policy | Rate/quota limit; may be long-term exhaustion |
| **503** | Possibly for safe operations | Service temporarily unavailable |
| 502/504 | Evaluate per contract | Upstream may have executed side effects |
| DNS/TLS failure | Not uniformly | Transient DNS vs. invalid cert/policy need different handling |

"Retryable" **never means "must retry"**, especially when deadlines expire, long-term quotas are spent, or duplicate side effects are possible.

### 11.7. GET/HEAD vs. Side-Effecting Methods

HTTP defines GET/HEAD as **safe methods** semantically; an app causing major side effects on GET breaks contract semantics. For POST/PUT/PATCH/DELETE, weigh **idempotency and commit state**.

Payment POST example:

~~~text
Client POST /charge
  -> server committed, yet response was lost
Client retries POST /charge
  -> risks charging twice without idempotency
~~~

An **`Idempotency-Key`** helps only when the server implements a matching idempotency contract. Never copy GET retry logic onto POST just because 503 arrived.

### 11.8. End-to-End Retry Budgets

~~~text
Mobile client -> Gateway -> Service A -> Service B
       3 attempts  3 attempts  3 attempts
~~~

If three tiers independently perform up to 3 attempts, one action can trigger **up to 27 downstream attempts** in the worst simple multiplicative case, depending on where errors occur.

Design explicitly **which tier retries**, cap total retry budgets, and propagate deadlines/cancellation to avoid amplification.

### 11.9. Hedged Requests Have Costs Too

Sending a speculative backup request when the first attempt lags can cut tail latency in some read-only systems, yet **increases concurrent load on the server**. Never use hedging during overload or on mutating operations without strict idempotency and cancellation guarantees.

### 11.10. Never Turn 429 Into Tight Polling Loops

If a job-creation API returns **`202 Accepted`** with a status URI, callers must poll per the **API contract** (with backoff and deadlines), not every few milliseconds until 200 appears.

**`202 Accepted` differs from `429 Too Many Requests`**: 202 indicates work was accepted asynchronously; 429 indicates the request was rejected due to limits. Never swap them to dodge queue sizing or holding requests.

## 12. Spring MVC: Token Bucket and In-Flight Concurrency Demo

This section builds a **Java 17+, Spring Boot 3 / Spring MVC (synchronous Servlet) example** demonstrating two distinct policies:

- **Token bucket**: limits request rate passing through one JVM.
- **Semaphore**: limits active concurrent requests executing inside handlers.

The example runs on **`localhost:8080`** in a Spring Boot app with the web starter. All values and settings are **for learning** and insufficient for production.

### 12.1. Early-Rejection Filter

~~~java
import java.io.IOException;
import java.util.concurrent.Semaphore;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class DemoAdmissionFilter extends OncePerRequestFilter {

    // Within ONE application instance only.
    // Allows bursts of 8 requests, refilling ~5 tokens/s.
    private final SimpleTokenBucket bucket =
        new SimpleTokenBucket(8, 5.0);

    // At most 2 synchronous handlers running concurrently.
    private final Semaphore inFlight = new Semaphore(2);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {

        // Reserve execution slot before consuming a token.
        if (!inFlight.tryAcquire()) {
            reject(
                response,
                HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                "overloaded",
                "1"
            );
            return;
        }

        try {
            if (!bucket.tryConsumeOne()) {
                reject(
                    response,
                    429,
                    "rate_limited",
                    "2"
                );
                return;
            }

            chain.doFilter(request, response);
        } finally {
            // Must release slot even if the handler throws.
            inFlight.release();
        }
    }

    private static void reject(
        HttpServletResponse response,
        int status,
        String code,
        String retryAfterSeconds
    ) throws IOException {
        response.setStatus(status);
        response.setHeader("Retry-After", retryAfterSeconds);
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
            "{\"error\":\"" + code + "\"}"
        );
    }

    static final class SimpleTokenBucket {
        private final int capacity;
        private final double refillPerSecond;
        private double tokens;
        private long lastRefillNanos;

        SimpleTokenBucket(int capacity, double refillPerSecond) {
            if (capacity <= 0 || refillPerSecond <= 0.0) {
                throw new IllegalArgumentException(
                    "capacity and refill rate must be positive"
                );
            }
            this.capacity = capacity;
            this.refillPerSecond = refillPerSecond;
            this.tokens = capacity;
            this.lastRefillNanos = System.nanoTime();
        }

        synchronized boolean tryConsumeOne() {
            long now = System.nanoTime();
            long elapsed = Math.max(0L, now - lastRefillNanos);

            double refilled =
                elapsed / 1_000_000_000.0 * refillPerSecond;
            tokens = Math.min(capacity, tokens + refilled);
            lastRefillNanos = now;

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
~~~

### 12.2. Controller with a Fast Endpoint and a Waiting Endpoint

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoLoadController {

    @GetMapping("/demo/ping")
    public ResponseEntity<Map<String, Object>> ping() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "pong"));
    }

    @GetMapping("/demo/work")
    public ResponseEntity<Map<String, Object>> work() {
        try {
            Thread.sleep(300);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return ResponseEntity.status(503)
                .body(Map.of("error", "interrupted"));
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "finished", "waitMs", 300));
    }
}
~~~

**`Thread.sleep(300)`** creates a **wall-clock wait**, not 300 ms of CPU compute. It helps demonstrate in-flight slots held by waiting handlers; do not treat it as a realistic DB or I/O performance model.

### 12.3. Why Use `tryAcquire()` Instead of `acquire()`?

~~~java
if (!inFlight.tryAcquire()) {
    // Return 503 and fail fast.
}
~~~

**`tryAcquire()`** never blocks waiting for a slot. Switching to unbounded **`acquire()`** lets servlet threads pile up waiting on the semaphore—creating **a new hidden queue inside the application**.

To allow brief waiting, consider **`tryAcquire(timeout, unit)`** while handling interrupts, deadlines, and max waiting threads. The demo deliberately **fails fast** for clarity.

### 12.4. Ordering Between Concurrency Guard and Token Bucket

The demo checks the **semaphore first**, then consumes a token. Reason: requests rejected with 503 due to no free execution slot **do not burn a token** under this illustrative policy.

Reversing the order could deduct quota from a request right before rejecting it with 503 due to overload; many APIs avoid that accounting. Still, it depends on the contract: **some APIs intentionally meter all attempts** including failed ones. Decide explicitly.

### 12.5. Two Statuses Expressing Two Causes

**429** from the demo:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Cache-Control: no-store
Content-Type: application/json;charset=UTF-8

{"error":"rate_limited"}
~~~

**503** when no execution slot is free:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Cache-Control: no-store
Content-Type: application/json;charset=UTF-8

{"error":"overloaded"}
~~~

Header ordering, casing, and charset parameters on the wire **vary by servlet container and configuration**. These are illustrative responses, not captured runtime output.

### 12.6. This Is Not a Production Limiter

Key limitations:

1. Bucket and semaphore **live inside one JVM only**, enforcing no cluster-wide quota.
2. The bucket is **global** across all requests with no per-user/tenant fairness.
3. The filter intercepts every endpoint; production must consider **health checks, auth, static routes, and admin APIs**.
4. Lacks distributed backing stores, per-key TTLs, and long-term account quotas.
5. **`Retry-After: 2`** is a static example value, **not an exact refill reset computed from the bucket**.
6. The semaphore wraps only **synchronous Servlet filter execution**. Under async request processing, **`chain.doFilter` can return before the response finishes**, releasing the slot too early; bind to async completion/cancellation lifecycles instead.
7. **Container/socket queues may sit ahead of the filter**, so the filter alone does not guarantee end-to-end bounded queueing.
8. Lacks metrics, auditing, dynamic config reload, deployment safety, and load calibration.
9. The filter cannot protect a dependency used **outside its scope** (background jobs, event consumers).
10. The filter does not replace security controls, auth, TLS, or edge DDoS mitigation.

### 12.7. Why Didn't the Demo Return Exact `RateLimit-Remaining`?

To emit accurate, meaningful **`RateLimit-Remaining`/`Reset`** headers, a limiter must report **consistent policy state** including refill timing and multi-window rules. The demo intentionally emits only an **illustrative static `Retry-After`** to avoid teaching students to expose a global unauthenticated variable as `Remaining`.

### 12.8. Scaling Out to Per-Tenant in Practice

A production flow might look like:

~~~text
1. Authenticate request.
2. Resolve tenantId from security context.
3. Lookup bucket by tenantId + endpoint class.
4. Enforce quota via atomic shared state when a global limit is needed.
5. Enforce app-level global in-flight semaphore/bulkhead.
6. Emit 429 or 503 with proper headers and body.
7. Record tenant-safe metrics without logging raw API keys.
~~~

Watch **memory cardinality, state TTL, key eviction, fairness, proxy trust**, and concurrency. Never use a client-supplied raw `X-Tenant-ID` header as identity without verifying signatures or permissions.

## 13. Java HttpClient: Bounded Retries on 429/503 for GET

A well-behaved client handles overload signals **semantically without amplifying load**. The code below issues only **GET** requests to the local demo, **never follows redirects**, and enforces:

- Max **3 attempts** including the initial request.
- Overall deadline ~**8 seconds**.
- Per-request timeout capped at **3 seconds**.
- Exponential backoff with **full jitter**.
- Parsing of **Retry-After delay-seconds** and **RFC 1123 HTTP-date**.
- Stopping if waiting would exceed the deadline.
- No retries for statuses outside **429/503**.

### 13.1. Complete Java 17+ Code

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class BoundedGetRetryDemo {

    private static final URI TARGET = URI.create(
        "http://localhost:8080/demo/ping"
    );
    private static final int MAX_ATTEMPTS = 3;
    private static final long OVERALL_MS = 8_000;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        long deadlineNanos =
            System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(OVERALL_MS);

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remainingMs = remainingMillis(deadlineNanos);
            if (remainingMs <= 0) {
                System.out.println("Overall deadline exhausted");
                return;
            }

            HttpRequest request = HttpRequest.newBuilder(TARGET)
                .timeout(
                    Duration.ofMillis(Math.min(3_000, remainingMs))
                )
                .GET()
                .build();

            // DNS/TLS/connection errors propagate here instead of
            // blindly retrying every exception.
            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

            int status = response.statusCode();
            System.out.printf(
                "Attempt %d -> status %d%n", attempt, status
            );

            if (status != 429 && status != 503) {
                System.out.println("Final body: " + response.body());
                return;
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Max attempts reached; stop");
                return;
            }

            long baseMaxMs = Math.min(
                2_000L, 200L * (1L << (attempt - 1))
            );
            long jitterMs = ThreadLocalRandom.current()
                .nextLong(baseMaxMs + 1L);
            jitterMs = Math.max(50L, jitterMs);

            long serverHintMs = retryAfterMillis(response);
            long delayMs = Math.max(jitterMs, serverHintMs);

            remainingMs = remainingMillis(deadlineNanos);
            if (delayMs >= remainingMs) {
                System.out.println(
                    "Cannot retry within overall deadline"
                );
                return;
            }

            System.out.println(
                "Back off for " + delayMs + " ms"
            );
            Thread.sleep(delayMs);
        }
    }

    private static long remainingMillis(long deadlineNanos) {
        long nanos = deadlineNanos - System.nanoTime();
        return TimeUnit.NANOSECONDS.toMillis(nanos);
    }

    private static long retryAfterMillis(
        HttpResponse<?> response
    ) {
        String value = response.headers()
            .firstValue("Retry-After")
            .orElse("")
            .trim();

        if (value.isEmpty()) {
            return 0L;
        }

        // Demo cap to avoid overly long sleeps from large headers.
        try {
            long seconds = Long.parseLong(value);
            return Math.min(60L, Math.max(0L, seconds)) * 1_000L;
        } catch (NumberFormatException ignored) {
            // Try HTTP-date format below.
        }

        try {
            Instant date = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            long delta = Duration.between(
                Instant.now(), date
            ).toMillis();
            return Math.min(60_000L, Math.max(0L, delta));
        } catch (DateTimeParseException ignored) {
            return 0L;
        }
    }
}
~~~

### 13.2. Protections Already Included

- **Never retries POST/PUT/PATCH**: bodies and side effects are not replayed here.
- **No automatic redirect following**: 301/302/307 cannot send requests to unexpected hosts.
- **Bounded attempts**: 429/503 cannot loop forever.
- **Jittered waits**: multiple clients avoid retrying in lockstep.
- **Deadline enforcement**: never sleeps when completion within budget is impossible.
- **Retry-After support**: honors valid server wait hints.

### 13.3. What the Example Does Not Handle

1. **Omits historical HTTP-date formats**, parsing only standard RFC 1123. Production clients need full HTTP Semantics date parsing if required.
2. **Does not retry `IOException`/`HttpTimeoutException`**, DNS, or TLS errors—deliberately avoiding retries on security errors or unknown side-effect outcomes.
3. Lacks **idempotency keys**, auth refresh, global retry budgets, and distributed concurrency limits.
4. **`Thread.sleep`** blocks the current thread; high-scale reactive services should use async scheduling.
5. The **60-second** hint cap keeps the demo from sleeping endlessly; if the server asks to wait past the deadline, the code **stops** instead of silently retrying early.
6. Does not schedule around RateLimit fields; relies only on `Retry-After` and fallback backoff.
7. Cannot force a request to finish before the deadline if the network hangs; it checks budget and sets per-attempt timeouts from remaining time.
8. Lacks circuit breakers and per-endpoint metrics.

### 13.4. Why Not Switch HttpClient to `Redirect.ALWAYS`?

**Redirects** and **overload retries** are separate decisions:

~~~text
302 Location: /new
  -> evaluate URI/method/auth when following redirect

429 Retry-After: 2
  -> evaluate wait time and eligibility to retry same request
~~~

**`HttpClient.Redirect.ALWAYS`** is not a 429/503 retry engine and does not honor `Retry-After`. Conversely, writing custom retry code never excuses skipping security checks when a `Location` header appears in the chain.

### 13.5. Retry-After Does Not Always Equal RateLimit-Reset

A service might return:

~~~http
HTTP/1.1 429 Too Many Requests
RateLimit-Remaining: 0
RateLimit-Reset: 45
Retry-After: 60
~~~

Clients should not pick **45** and retry before **60** just because the other field is smaller. Follow the service's published contract; in this safe GET demo, **`Retry-After` is the primary wait directive** parsed.

### 13.6. Avoid Tight Polling Timers to "Catch" Tokens

A multi-threaded client polling the server **every 1 ms** waiting for quota creates heavy extra load. For frequent steady sending, use a **local rate limiter or scheduler** aligned with server policy rather than turning 429s into busy-wait loops.

## 14. `curl`: Observing 429, 503, and Tiny Localhost Load Tests

With the Section 12 Spring demo running, use curl to inspect raw responses and run **tiny load checks on your own localhost**. Never run bursts or parallel loops against public Internet or unauthorized production APIs.

### 14.1. Inspecting a Single Request

~~~bash
curl -i -v 'http://localhost:8080/demo/ping'
~~~

Normally, when the bucket has tokens and an execution slot is free, the request returns **200 OK** with JSON.

### 14.2. Reading 429/503 Headers

~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{response_code} total=%{time_total}\n' \
  'http://localhost:8080/demo/work'
~~~

**`-D -`** prints response headers; **`-o /dev/null`** discards body display; **`-w`** prints status and timing. Triggering 429/503 requires reaching the quota or overload condition; single isolated requests will not always error.

### 14.3. Testing the Token Bucket with Rapid GETs

In Bash:

~~~bash
for i in $(seq 1 15); do
  curl -sS -o /dev/null \
    -w 'status=%{response_code}\n' \
    'http://localhost:8080/demo/ping'
done
~~~

The demo bucket has **capacity 8, refill 5 tokens/s**. If 15 sequential calls run very quickly against a fresh instance, you **may** see some 429s after tokens drain. Exact counts depend on request timing, refills, thread scheduling, and concurrent calls; **do not expect an exact 8×200 and 7×429 split every run**.

### 14.4. Testing the Concurrency Guard

In Bash on an authorized local machine:

~~~bash
for i in $(seq 1 8); do
  curl -sS -o /dev/null \
    -w 'status=%{response_code}\n' \
    'http://localhost:8080/demo/work' &
done
wait
~~~

This launches 8 nearly simultaneous requests to an endpoint sleeping ~300 ms while the semaphore caps **2 synchronous handlers**. Some may get 503 due to full slots; others may get 429 if the bucket empties. **Never predict exact counts** without measuring real timing and concurrency.

### 14.5. Comparing Timings of 200 vs. Early Rejection

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{response_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://localhost:8080/demo/work'
~~~

A 503 rejected in the filter finishes faster than a 200 sleeping 300 ms—that is **deliberate fail-fast behavior**, not proof that business requests run faster.

### 14.6. curl Retry Flags Do Not Replace Business Logic

Options like **`--retry`**, **`--retry-delay`**, or **`--retry-max-time`** can help test transient failures depending on curl policy and version. However:

- Never retry side-effecting POSTs blindly.
- Never assume a retried command succeeding means zero duplicate writes occurred.
- Never fire parallel retries against an already overloaded target.
- Inspect exit codes and final statuses, not just bodies.

For 429/503 responses, review **headers and client/server policies** before enabling automated retries.

### 14.7. Never Benchmark Production with Infinite Loops

Commands like this **must never be run**:

~~~bash
while true; do curl 'https://production.example.com/checkout'; done
~~~

It spikes load, triggers side effects, and violates testing boundaries. Use **staging, synthetic data, RPS/concurrency caps, bounded durations, and stop conditions**.

### 14.8. PowerShell

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/ping'
~~~

On Windows PowerShell, call **`curl.exe`** to invoke actual curl. Bash loops using **`for ...; do`** and background **`&`** must be rewritten in PowerShell syntax.

### 14.9. Read the Full HTTP Trace, Not Just Final Total Time

A fast 200 after several retries can hide multiple preceding 429/503s. When measuring with auto-retry tools, record:

~~~text
attempt count
status at each attempt
Retry-After observed
delays applied
total wall-clock time
final status
transport errors
~~~

Measuring **`time_total` of the last request alone** hides the true end-to-end wait experienced by the user.

## 15. Observability: What to Measure to Prove Limiters Work

Counting total **429s** alone is insufficient. A system rejecting 100% of requests with 429 shows tiny latency while serving zero users.

### 15.1. Minimum Metric Groups

| Group | Recommended Metrics | Questions Answered |
|---|---|---|
| **Arrival** | Incoming requests/s, attempts/s | How much load actually arrives? |
| **Admission** | Accepted, rate-rejected 429, overload-shed 503 | Why were requests rejected? |
| **Useful throughput** | Successful completions/s | How many requests finished cleanly? |
| **Latency** | p50/p95/p99, queue wait, handler duration | Where are users waiting? |
| **Concurrency** | In-flight count, semaphore occupancy | Are we hitting limits? |
| **Queue** | Depth, wait histogram, abandoned/deadline-expired | Is an unserviceable backlog building? |
| **Dependencies** | DB acquire wait, calls in flight, errors | Where is the bottleneck? |
| **Client behavior** | Retry counts, backoff, abandonment | Is a retry storm occurring? |
| **Limiter state** | Tokens, allow/deny decisions, store errors | Are policies behaving as intended? |
| **Fairness** | Accepted/rejected by tenant class | Is one tenant starving others? |

### 15.2. A Safe-Label Metrics Set

~~~text
http_requests_total{route="/demo/work",method="GET",status="503"}
http_admission_decisions_total{reason="global_concurrency"}
http_admission_decisions_total{reason="rate_limit"}
http_in_flight_requests
http_queue_depth{pool="reports"}
http_queue_wait_seconds_bucket{pool="reports",le="0.1"}
http_request_duration_seconds_bucket{route="/orders",le="1.0"}
dependency_in_flight{service="payment"}
retry_attempts_total{upstream="payment"}
~~~

These are **illustrative metric names**, not mandatory Micrometer/Prometheus names. Use **route templates / endpoint classes**, never **raw URLs with queries, API keys, user IDs, or request IDs** as labels due to cardinality and privacy.

### 15.3. Separating Offered Load vs. Accepted Load

Example within one second:

~~~text
Incoming:      200 requests
Accepted:      100 requests
429:            70 requests
503:            30 requests
Successful:     98 responses
Other outcomes: 2 errors/timeouts
~~~

A dashboard tracking only **100 accepted requests** misses the **200 offered load** and hides how heavily clients are throttled. Measure **offered load** at the ingress edge alongside downstream outcomes.

### 15.4. Successful-Request p95 Alone Is Not Enough

Suppose after turning on a limiter:

~~~text
Before:
  accepted = 100%, successful = 90%, p95(success) = 2.0 s

After:
  accepted = 10%, successful of accepted = 99%, p95(success) = 0.1 s
~~~

Success p95 looks gorgeous, yet 90% of traffic was rejected. Depending on SLOs, you may need to **add capacity, fix a bottleneck, or adjust policy**. Always report **429/503 rates, admitted throughput, completed throughput, and latency** together.

### 15.5. Track Queue Wait, Not Just Depth

High queue depth is a clue, yet a 30-item queue might mean:

- Waiting a few ms if workers drain fast.
- Waiting several seconds if a dependency holds locks.

Measure **queue wait histograms** and **age of the oldest item** to see whether queued requests still stand a chance before their deadlines.

### 15.6. Metrics for Client Retries

Distinguish:

~~~text
original_business_operations
initial_http_attempts
retry_http_attempts
attempts_by_status
operations_completed
operations_abandoned
~~~

If retry attempts spike alongside 503s, clients may be amplifying load. Correlation via request/operation IDs links retries to one business action, while **never logging raw secret identifiers**.

### 15.7. Locating the Source of 503s

Inspect logs/metrics across:

~~~text
CDN/WAF
API Gateway / Load balancer
Application
Downstream
~~~

A 503 seen by the client might never reach the application. Correlate **request IDs or trace IDs** and verify the status emitter rather than blaming an app whose logs show no request.

### 15.8. Distributed Tracing and Queue Spans

An illustrative trace:

~~~text
Gateway ingress:       800 ms
  Queue wait:          500 ms
  Application handler: 280 ms
    DB call:           210 ms
~~~

Spans nest. **Never sum parent and child span durations**, nor assume the remainder equals network RTT unless boundaries align.

### 15.9. Distributed Limiter Store Behavior

When using Redis or a KV store for rate tokens, monitor:

- Store operation latency.
- Availability and timeouts.
- Atomic operation failures.
- Fail-open/fail-closed/fallback counts.
- Key cardinality, memory, and evictions.
- Approximation drift across regions/instances.

A slow limiter store can inflate latency **before requests even reach the app**, becoming a bottleneck itself.

### 15.10. Indicators of a Healthy Policy in Action

A sound policy tends to show:

~~~text
Sustained accepted RPS: steady at useful capacity
p95 accepted latency:   within SLO
Queue wait:             bounded
429/503:                proportional to excess offered load
Dependency errors:      do not cascade
Recovery after spike:   prompt, no retry storm
Fairness:               smaller tenants retain capacity
~~~

**There is no universal target 429 percentage or CPU utilization**; judge against your application, business quotas, and SLOs.

## 16. Controlled Load Testing and Limit Calibration

A large token bucket or `Semaphore(100)` does not prove 100 is safe. Test under **representative workloads** while watching throughput, tail latency, and errors as arrival rates rise.

### 16.1. Defining Test Objectives

Example:

> When arrival rate exceeds serving capacity, the system must return 429/503 fast, keep p95 of **accepted requests** within limits, prevent DB pool exhaustion, and recover smoothly once the burst ends.

This differs from "push maximum possible RPS". Measure both accepted success rates and rejected attempts.

### 16.2. A Test Matrix

| Scenario | What to Verify |
|---|---|
| Steady load below rate limit | Zero false rejections, stable p95 |
| Burst within token capacity | Burst accepted per policy |
| Burst exceeding tokens | Clean 429s, low CPU cost per rejection |
| Concurrency exceeding slots | 503 or bounded queueing per policy |
| Sustained load over capacity | No unbounded queue growth |
| One heavy tenant | Small tenants keep capacity per fairness rules |
| Sudden DB slowdown | In-flight drops / admission shields DB |
| Limiter store outage | Fail-open/fail-closed works as planned |
| Client retries on 429/503 | Jitter and budgets prevent thundering herds |
| Sensitive POST hitting 503 | Zero duplicate effects |
| Multi-instance scaling | Global vs. per-instance limits match contract |
| Request cancelled mid-queue | Clean cancellation and slot accounting |

### 16.3. Keep Tests Safe and Isolated

- Test strictly in **staging/sandbox or explicitly authorized environments**.
- Use synthetic test accounts, API keys, and test data.
- Never trigger real payments, emails, SMS, or delete user data.
- Cap **concurrency/RPS, duration, and payload sizes**.
- Prepare **stop conditions** and rollback steps.
- Monitor load-generator capacity too, not just the target server.

### 16.4. Ramping Load and Holding Steps

Illustrative schedule:

~~~text
0–2 min:     10 RPS  (warm-up)
2–4 min:     25 RPS  (steady baseline)
4–6 min:     50 RPS  (near limit)
6–7 min:    100 RPS  (short burst)
7–9 min:     25 RPS  (recovery)
~~~

Choose load tiers based on your real infrastructure; never treat these numbers as guidance for hitting production.

### 16.5. Open-Loop vs. Closed-Loop Measurements Differ

**Closed-loop:** Virtual users send the next request only after the previous finishes. When the server slows down, send rate drops automatically, masking queue saturation.

**Open-loop / arrival-rate:** Sends requests on a target arrival schedule, exposing queue buildup and 429/503s clearly. Verify the generator itself actually hits its offered rate.

**Coordinated omission** understates tail latency if tests fail to record waiting periods real arrivals would suffer during stalls. Know your load model before interpreting p99.

### 16.6. Include Body Sizes, Methods, and Content Negotiation

Never benchmark only **`GET /health`** to tune limits for **`POST /checkout`**. Mix workloads realistically:

~~~text
GET cached resource
GET search with DB
POST small JSON
POST large body / upload
GET streaming export
Authenticated vs unauthenticated routes
~~~

Each class incurs different CPU, DB, network, buffering, and auth costs. Control `Accept-Encoding`, cache states, and payload distributions.

### 16.7. Evaluating Improvement Properly

Before:

~~~text
Peak offered load = 200 RPS
Completed success = 50 RPS
Timeout/error rate high
p99 accepted latency = 12 s
Queue grows continuously
~~~

After:

~~~text
Peak offered load = 200 RPS
Completed success = 90 RPS
429/503 = bounded rejects with clear policy
p99 accepted latency = 700 ms
Queue stays bounded
Recovery after burst improves
~~~

These are hypothetical numbers. **Controlled rejection** can raise useful throughput, yet must satisfy user expectations and fairness. Never declare "success" if a limiter rejects legitimate traffic far below real capacity.

### 16.8. Stop Conditions

Abort a test immediately when:

- Infrastructure resources breach safe thresholds.
- Errors/timeouts climb uncontrollably.
- DB pools/queues threaten unrelated services.
- The load generator itself saturates.
- Unexpected side effects or unisolated test data appear.

Exact numeric stop thresholds must be approved by operations; there is no universal RPS or CPU limit.

### 16.9. Post-Test Report

~~~text
Environment/build:
Region/HTTP version:
Client load model:
Test window and duration:
Request mix/method/body sizes:
Rate limit policy and scope:
Concurrency/queue limits:
Actual offered RPS:
Accepted RPS:
Completed success RPS:
429 / 503 / transport errors:
p50 / p95 / p99 (with scope):
In-flight and queue wait:
DB/CPU/GC/network:
Client retries/backoff:
Recovery time:
Findings and next hypothesis:
~~~

### 16.10. Capacity Shifts Over Time

A limit tuned this week can become wrong after:

- Database slowdowns from data growth.
- A performance regression in a deploy.
- Traffic shifting from GETs to heavy reports.
- An infrastructure zone outage.
- Autoscaling adding or removing instances.

Therefore policies need **observability, versioning, periodic review, and safe rollout controls**. Never set a limit from one RPS test and forget it.

## 17. Diagnostic Scenarios: Read Errors Before Raising Limits

### 17.1. Scenario A — One Tenant Gets 429 While Server Has Spare CPU

~~~text
Tenant A: 100 requests in 1 second
Policy:   20 burst tokens, 10 tokens/s
Result:   many 429s
App CPU:  25%
~~~

**Interpretation:** The rate limiter may be working exactly as configured; 429 does not prove server overload. Check **tenant A's policy, reset schedule, counting key, distributed state**, and whether the burst complies with the contract.

**Do not immediately:** Grow the worker pool just because 429s appeared.

### 17.2. Scenario B — Widespread 503s While App CPU Is Low

~~~text
Client: 503 Service Unavailable
Gateway upstream queue: high
App CPU: 20%
DB connection acquire: 2 s
~~~

**Hypothesis:** DB pool or downstream capacity is saturated, backing up requests. Low CPU does not disprove overload.

**Check next:** Active/pending DB connections, query durations, locks, transaction hold times, gateway in-flight counts, app queues, and retries.

**Do not immediately:** Just raise timeouts or servlet thread counts.

### 17.3. Scenario C — Multiple Users Hit 429 Behind One Shared IP

~~~text
Company NAT public IP: one address
Employees: 200 distinct users
Per-IP limit: 100 requests/minute
~~~

**Hypothesis:** Per-IP limiting lumps many users together. Switch to authenticated identity or fair shared allowances rather than equating one IP with one person.

### 17.4. Scenario D — Limiter Store Outage Halts the API

~~~text
Redis unavailable
Limiter policy: fail-closed
All requests -> 503
Application/DB still healthy
~~~

**Interpretation:** Overload/rejection comes from **quota control infrastructure**, not business logic. Monitor the limiter store, fallback policy, and scope.

**Do not fix by:** Turning off rate limits on sensitive endpoints without assessing abuse and cost risks.

### 17.5. Scenario E — Fast 429s, Yet Business Success Drops

~~~text
Before: 95 successful requests/s, p95 250 ms
After:  20 successful requests/s, p95 50 ms, many 429s
~~~

**Interpretation:** Accepted-request p95 looks better only because too much traffic is rejected—not a true improvement. Compare **offered load, success throughput, rejection rate, and SLOs**.

### 17.6. Scenario F — Retry Storm After a Brief Outage

~~~text
12:00:00 database slows for 5 s
12:00:05 DB recovers
12:00:05 clients all retry 503s simultaneously
12:00:06 DB saturates again
~~~

**Hypothesis:** Retry synchronization/amplification re-saturated the DB. Check attempts per operation, `Retry-After`, backoff/jitter, client rate limits, and global concurrency.

### 17.7. Scenario G — API Returns 429 Despite Positive `RateLimit-Remaining`

~~~http
HTTP/1.1 429 Too Many Requests
RateLimit-Remaining: 5
Retry-After: 2
~~~

**Do not immediately declare the server broken.** Multiple **policies/windows** (e.g., concurrent vs. per-minute) may apply, concurrent requests may have mutated counters, or an implementation bug may exist. Check **which limit the header represents**, version/scope, and server telemetry; fix inconsistencies if headers contradict the contract.

### 17.8. Scenario H — One HTTP/2 Connection Carrying Many Streams

~~~text
1 TCP connection
100 concurrent HTTP/2 streams
Each stream starts a DB query
DB pool only 20
~~~

**Interpretation:** Capping TCP connections does not protect the DB pool. Enforce application/dependency concurrency caps; protocol stream controls are unaware of query costs.

### 17.9. Scenario I — Per-Pod Token Buckets vs. Global Quota

~~~text
Pod A: 20 req/s
Pod B: 20 req/s
Pod C: 20 req/s
Published tenant quota: 20 req/s system-wide
~~~

With three independent buckets, a tenant spreading load evenly gets nearly **60 req/s**. **Fix:** shared atomic state, quota partitioning, or a clear per-instance contract stating acceptable drift.

### 17.10. Scenario J — `202` Returned Even Though Job Was Never Accepted

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
~~~

If the service returns 202 without persisting/enqueuing the job because the queue was full, clients wrongly believe the work is queued. **Never use 202 to mask failed admission.** When the queue is full, emit a proper overload status and keep acceptance/commit contracts clear.

### 17.11. Scenario K — Upload Counted Against Quota After Uploading Entire Body

~~~text
Client uploads 2 GB
Server then replies 429 because quota is exhausted
~~~

**Problem:** bandwidth, memory, and CPU were wasted before rejection. Check **early admission**, body size/quota validation upfront, and upload session protocols. Still enforce actual received bytes to defend against spoofed `Content-Length`.

### 17.12. Scenario L — CDN Returns 503 While Origin Has Zero Logs

~~~text
Browser -> CDN: 503
Origin requests during incident: near zero
~~~

**Hypothesis:** CDN rule/outage, DNS/upstream health check failure, or CDN-to-origin connection issue. Check CDN logs/headers, LB health, and network errors before modifying the Java service.

### 17.13. Scenario M — 429 Due to Exhausted Monthly Quota

~~~text
Plan quota: 1 million calls/month
Remaining: 0
Client retries every second
~~~

**Interpretation:** This is not a brief burst recovering in 1 second. Clients should surface quota status per contract, stop retrying, and guide users to upgrade or await cycle reset.

### 17.14. Scenario N — User A Monopolizes All Slots

~~~text
Global in-flight limit = 50
Tenant A keeps 50 long-running jobs active
Tenant B GET /status cannot obtain slot
~~~

**Solutions to consider:** bulkheads, per-tenant in-flight budgets, fairness, reserved slots for health/status, job deadlines/cancellation. Never simply inflate global slots and overload the DB.

### 17.15. Scenario O — Replacing 429 with an Empty 200

To avoid "client errors", a team returns **200 OK with an empty list** whenever quotas run out. This breaks semantics: clients think **no data exists** rather than **the request was rejected**.

**Proper way:** Return **`429`/`503`** with a structured error body, `Retry-After` if helpful, and clear metrics. Never turn overload into **fake success**.

## 18. Design and Operations Checklist

### 18.1. Business Policies

- Clear **quota units**: requests, bytes, jobs, DB-cost units?
- Scoped by **IP, API key, tenant, account, endpoint class**?
- Distinguishes **burst allowance** from long-term quotas?
- **Reserved capacity** for critical workloads?
- Clear UX/resolution path when quotas exhaust?
- Explicit reset schedules and accounting rules for failed attempts?

### 18.2. Admission and Queues

- **In-flight limits** guarding expensive dependencies?
- Queues enforce both **capacity and max wait**?
- **Deadline/cancellation propagation** to pending work?
- Expired tasks detected and dropped?
- Unbounded queues/threads blocked across servlet, executor, and DB pools?
- Instrumented **queue depth, item age, wait histograms, and drop reasons**?

### 18.3. HTTP Contracts

- **`429`** for client rate/quota limits, **`503`** for temporary overload/unavailability?
- **`408/413/502/504`** separated by true semantics?
- **`Retry-After`** timed accurately, parsing both seconds and HTTP-dates?
- RateLimit fields computed over a **consistent scope**?
- Error bodies free of user/cluster secrets?
- `Cache-Control` prevents shared-cache leaks of per-client overload responses?
- `CORS`/`Access-Control-Expose-Headers` configured if browser SDKs read RateLimit headers?

### 18.4. Security and Fairness

- Trust **`X-Forwarded-For`/`Forwarded`** only from verified proxies?
- Per-tenant fair shares where needed?
- Protected against high-cardinality per-key state exhaustion?
- Account enumeration and brute-force guards on login/password reset?
- API keys / tenant identity verified before applying policies?
- Fail-open/fail-closed plan ready if the limiter store fails?

### 18.5. Client

- **Retry budget and overall deadline** enforced?
- **Jittered** backoff?
- Respects `Retry-After` when retries are valid?
- Stops retrying on unrecoverable long-term quota exhaustion?
- Avoids blind retries on payment POSTs lacking idempotency contracts?
- Separates HTTP 429/503 from TLS/DNS/timeouts?
- Checks redirects and auth scope if auto-following?

### 18.6. Observability and Testing

- Tracks **offered, accepted, completed, rejected** RPS?
- Tracks p50/p95/p99 for successful, failed, and overall workflows?
- Monitors CPU, memory, GC, DB pools, dependencies, and queues?
- Tenant-fairness / limit-hit metrics keep safe label cardinality?
- Load tests cover **cache HIT/MISS, body sizes, HTTP versions**?
- Tests recovery from bursts, outages, and retry storms?
- Explicit stop conditions and load-test authorization?

### 18.7. Quick Control Selection Guide

~~~text
Client exceeds usage allowance?
        -> Per-identity rate/quota limit -> 429

Service out of processing capacity?
        -> Global admission / load shedding -> 503

Dependency saturated while app has spare CPU?
        -> Dependency concurrency / bulkhead / circuit breaker

Requests waiting past deadline?
        -> Reject/cancel pending work; never queue unboundedly

Legitimate short bursts?
        -> Token bucket or bounded queue aligned with SLO

Many clients retrying together?
        -> Backoff + jitter + retry budget + Retry-After

One tenant monopolizing slots?
        -> Per-tenant limits and fairness/reservations
~~~

## 19. Practice Exercises with Answers

Exercises are **illustrative scenarios** with no implied live domain endpoints. When numbers are provided, assume units and steady conditions hold **only within the problem statement**; real systems must always be measured rather than predicting hard capacity from one formula.

### Exercise 1 — Rate Limit or Concurrency Limit?

A system allows each API key at most 60 requests/minute, yet executes at most 4 reports simultaneously. Is this one mechanism or two?

**Answer:** **Two mechanisms**: a 60 requests/minute per-API-key rate limit, and a concurrency limit of 4 in-flight reports. A client can stay below 60/min yet submit 10 reports at once and hit the concurrency cap.

### Exercise 2 — 429 or 503?

One tenant exceeds its 100 requests/minute limit while all other tenants operate normally. Which HTTP status expresses the reason best?

**Answer:** Usually **429 Too Many Requests**. This is a client/tenant limit, not proof the service is down for everyone.

### Exercise 3 — Global Overload

The database cannot accept more connections and new requests have little chance of finishing. The gateway decides to reject early. Which status usually fits?

**Answer:** **503 Service Unavailable**, optionally with `Retry-After` if an appropriate wait hint exists. Protect executing work and investigate the DB pool/downstream.

### Exercise 4 — Retry-After delay-seconds

A client receives:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
~~~

What should happen?

**Answer:** Do not retry immediately. If retries are permitted for the operation, wait roughly **20 seconds** or abort early if the **deadline** does not permit it. There is no guarantee the retry after 20 seconds will succeed.

### Exercise 5 — Retry-After HTTP-date

Is the following header in the exact same format as **`Retry-After: 20`**?

~~~http
Retry-After: Sun, 29 Nov 2026 10:10:00 GMT
~~~

**Answer:** **No.** This is the **HTTP-date** format specifying a timestamp. Clients must parse date/time and account for clock skew rather than parsing it as an integer.

### Exercise 6 — Fixed Window Boundary Burst

A limiter allows at most **100 requests per calendar minute**. A client sends 100 requests at the end of minute A and 100 at the start of minute B. Can nearly 200 requests occur in just a few seconds?

**Answer:** **Yes.** Fixed windows suffer from **boundary bursts**. Sliding windows or token buckets fit better if short bursts must be capped by policy.

### Exercise 7 — Token Bucket at Initial Full State

A bucket has **B=10 tokens**, each GET costing 1 token. A client fires **18 GETs at once** when the bucket is full. Under the ideal model, how many are accepted immediately?

**Answer:** **10** requests accepted, **8** rejected or deferred per policy. This does not mean worker capacity is 10: it is a rate budget.

### Exercise 8 — Refill After 1.2 Seconds

After Exercise 7, the bucket has 0 tokens. Refill rate is **r=5 tokens/s**. With no new requests, how many tokens are in the bucket after 1.2 seconds?

**Answer:** Roughly \(5\times1.2=\mathbf{6}\) tokens, below capacity 10. Real implementations may quantize refills.

### Exercise 9 — Changing Burst Capacity

Keeping refill rate at 10 tokens/s, capacity rises from B=20 to B=100. What changes?

**Answer:** **Burst allowance** increases from 20 to 100 cost-1 requests when the bucket is full. **Long-term refill rate** remains 10 tokens/s; no extra CPU or DB capacity is created.

### Exercise 10 — Weighted Tokens

A bucket holds **7 tokens**. A report requires **cost=10 tokens**. Refill rate is **2 tokens/s**. Ignoring contention, what is the minimum ideal wait?

**Answer:** \((10-7)/2=\mathbf{1.5}\) seconds ideally. Other competing requests or policies can extend real wait time.

### Exercise 11 — Little's Law

A steady service completes an average of **80 requests/s**, with each request spending an average of **0.25 seconds** inside the measured scope. Average in-system requests?

**Answer:** \(L=\lambda W=80\times0.25=\mathbf{20}\). This is average concurrency inside the scope, not p99 or mandatory thread count.

### Exercise 12 — Queue Wait

In steady state, a queue holds an average of **30 items** at a throughput of **100 items/s**. Roughly what is the average wait?

**Answer:** \(W_q=L_q/\lambda=30/100=\mathbf{0.3}\) seconds. This is **mean wait**, not max or p95.

### Exercise 13 — Backlog Growth

Arrival rate is steady at **120 RPS**, sustainable completion rate is **100 RPS**, with no drops or capacity changes. Over 10 seconds, roughly how much does the idealized backlog grow?

**Answer:** \((120-100)\times10=\mathbf{200}\) requests. In reality timeouts, traffic variance, and overload throughput drops occur; this is a simplified model.

### Exercise 14 — Queue Size 10,000

Worker capacity is unchanged, yet a team increases queue size from 100 to 10,000 to cut 503s. Will p95/p99 definitely improve?

**Answer:** **No.** Oversized queues hide errors briefly while inflating wait times, memory, and deadline expirations. Measure queue wait and useful throughput, not 503 count alone.

### Exercise 15 — 202 Accepted

The job queue is full and the service **could not accept** a report job. The team wants to return 202 so the client sees "success". Is that semantically valid?

**Answer:** **No.** 202 implies the request was accepted for async processing. If rejected due to overload, emit the proper overload status instead of faking success.

### Exercise 16 — 413 Differs from 429

A client uploads a **3 GB** file, while the API caps bodies at 100 MB. Should the server return 429 asking to retry the same file in 5 seconds?

**Answer:** **No.** Return **413 Content Too Large** per size policy. Retrying the exact same file after 5 seconds will not fix exceeding the byte limit.

### Exercise 17 — HTTP/2 Streams

A client opens **one HTTP/2 connection** and fires 100 concurrent DB-hitting requests. Is limiting TCP connections to 10 enough to protect the DB?

**Answer:** **No.** HTTP/2 multiplexes streams; TCP connection count does not equal HTTP requests or DB queries. Enforce application/downstream concurrency caps.

### Exercise 18 — NAT and Per-IP Fairness

200 users in one company share one public IP while the limiter allows 100 requests/minute per IP. Could legitimate users get blocked?

**Answer:** **Yes.** Per-IP limits lump users behind NAT together. For account/tenant quotas, use authenticated identity and fairness policies; per-IP remains useful for coarse abuse control.

### Exercise 19 — Spoofed `X-Forwarded-For`

An app trusts **`X-Forwarded-For`** straight from the Internet as its limiter key without trusted-proxy validation. Consequence?

**Answer:** Clients can forge the header to rotate identities/IPs, bypassing quotas or skewing fairness. The edge must strip/overwrite untrusted metadata and the app must trust only verified proxies.

### Exercise 20 — Global Quota Across Pods

A tenant has a **cluster-wide quota of 20 requests/s**, served by 3 pods each independently allowing 20/s. Traffic spreads evenly. Roughly how high can total accepted RPS get?

**Answer:** Nearly **60 requests/s**, overshooting the cluster quota. Use shared/partitioned quota state with suitable consistency, or adjust the contract to per-instance limits.

### Exercise 21 — High-Cardinality Limiter State

An attacker sends 1 million requests with 1 million random keys. The system creates buckets that never expire. Risk?

**Answer:** Memory/state exhaustion, potentially causing DoS. Enforce TTL/eviction, key-count budgets, identity validation, and coarse admission before allocating per-key state.

### Exercise 22 — Fail-Open or Fail-Closed?

The shared quota store temporarily fails. A team wants to let every request pass by default. Is that always safe?

**Answer:** **No.** Fail-open favors availability yet invites abuse, cost spikes, and overload; fail-closed protects quotas yet causes outages. Choose per endpoint/security/business risk with an approved fallback and observability.

### Exercise 23 — Retry Storm

1,000 clients receive 503 and all retry after exactly 1 second, repeatedly. What two client-side changes are needed?

**Answer:** **Exponential backoff with jitter** and **retry budgets/deadlines**; also honor `Retry-After` where valid, and curb nested retries across gateways/services.

### Exercise 24 — Retry-After Exceeding Deadline

An HTTP client needs a result in 4 seconds, yet the API returns **429 Retry-After: 30**. Should the client sleep 30 seconds in the same synchronous operation?

**Answer:** **No**, given a 4-second contract deadline. Abort/propagate overload or switch to a designed async workflow; never retry earlier than advised and pile on load.

### Exercise 25 — Payment POST Times Out

A client's payment POST times out; it is unknown whether the server committed. Should it retry unconditionally?

**Answer:** **No.** You need an API idempotency / transaction outcome contract, such as querying status by operation key. A timeout never proves the transaction did not run.

### Exercise 26 — Retry Amplification

Three service layers each allow up to 3 attempts per hop. Under a simple worst-case multiplicative model, up to how many attempts can reach the final layer for one user action?

**Answer:** \(3\times3\times3=\mathbf{27}\) attempts. Decide which tier retries, share budgets, and propagate cancellations.

### Exercise 27 — Measuring Success After Enabling a Limiter

Before limiting: **90 successful requests/s**, p95=250 ms. After limiting: **20 successful requests/s**, p95(success)=50 ms, many 429s. Can we call this an improvement?

**Answer:** **Insufficient.** Successful latency dropped, yet useful throughput collapsed. Evaluate offered load, accepted fraction, 429/503s, user experience, SLOs, and capacity.

### Exercise 28 — Low CPU Yet 503s

A service emits many 503s with 20% CPU, high pending DB pool counts, and short SQL execution times. Where might the bottleneck be?

**Answer:** **DB connection acquire wait**, connection leaks / long transactions, or concurrency caps ahead of the DB. Measure active/pending/acquire durations and DB load instead of blaming CPU shortage.

### Exercise 29 — CDN Emitting 503

The browser sees 503 while application logs show no matching request. Did the backend definitely emit 503?

**Answer:** **No.** A CDN, gateway, or load balancer can return 503 before reaching the origin. Correlate request IDs, upstream health, proxy logs, and network errors.

### Exercise 30 — Designing a Multi-Workload API Policy

A platform runs:

~~~text
GET /products: many small, cacheable requests
GET /reports: expensive DB queries lasting several seconds
POST /checkout: sensitive write operation
Traffic: multiple tenants, some with large bursts
Architecture: CDN -> Gateway -> Spring pods -> Database
~~~

Propose rate, concurrency, queue, HTTP response, client retry, and metric policies.

**Suggested answer:**

1. **Edge/CDN:** cache `GET /products` per cache/auth policy; apply coarse abuse protection. Never use IP as sole per-tenant identity.
2. **Gateway:** authenticate/identify tenants, apply plan-based rate/quota limits with token-bucket burst rules; return **429** with `Retry-After`/RateLimit fields per contract.
3. **Spring/application:** global in-flight guard plus **bulkhead for reports**, bounded queues with max wait/deadlines; shed excess load with **503**, never unbounded queues.
4. **Database:** query/concurrency caps and acquire-wait metrics; prevent reports from starving checkout resources.
5. **Checkout:** never blindly retry POST; enforce idempotency/transaction outcome contracts and standard HTTPS/TLS.
6. **Clients:** GETs use retry budgets, `Retry-After`, and backoff+jitter to prevent retry storms.
7. **Fairness:** per-tenant shares and global caps; shared quota state where cluster-wide limits apply.
8. **Observability:** measure incoming/accepted/successful RPS, 429/503 by reason, p95/p99 accepted and end-to-end latency, queue age, concurrency, DB pool stats, retry counts, and cache HIT/MISS.
9. **Validation:** test realistic arrival rates, bursts, DB slowdowns, pod failures, limiter store outages, and recovery in authorized environments.

## 20. Summary

~~~text
                     Incoming HTTP requests
                             |
                             v
               Identity / Route / Cost class
                             |
                  +----------+----------+
                  |                     |
              Quota/rate ok?            No
                  |                     |
                  v                     v
                 Yes                   429
                  |
                  v
             Global capacity?
               /        \
             Yes         No
              |           |
              v           v
      Deadline/queue?    503
         /        \
       Valid     Invalid
        |           |
        v           v
     Execute       503
        |
        v
    Dependency limit / backpressure
        |
        v
    200/201/.../4xx/5xx per business logic

Client receives 429/503
        |
        v
    Safe to retry and within deadline?
        /                         \
       No                         Yes
       |                           |
  Stop/error           Retry-After + backoff/jitter
                                   |
                                   v
                          Bounded next attempt
~~~

**Eight principles to remember:**

1. **Rate limits** bound arrival pace over time; **quotas** bound total budgets; **concurrency/queue limits** protect instantaneous processing capacity.
2. **Queues do not create capacity.** Enforce both max count and max wait, alongside cancellation/deadlines and full-queue policies.
3. **`429`** applies when a client exceeds usage limits; **`503`** applies when the service is temporarily unavailable due to overload/maintenance. Distinguish from **`408/413/502/504`** and transport errors.
4. **Token buckets** allow bursts within capacity `B` at refill `r`; fixed and sliding windows have distinct trade-offs. No single algorithm fits every use case.
5. **Backpressure, admission control, and load shedding** protect useful work, while bulkheads and circuit breakers contain failure propagation across dependencies.
6. **Limiters require trustworthy identity**, guarding against IP/NAT/`Forwarded` spoofing; distributed quotas need clear consistency and fail-open/fail-closed policies.
7. **Client retries are part of overload control:** `Retry-After`, exponential backoff, jitter, attempt/deadline budgets, and idempotency must work together.
8. **Measure offered load, accepted load, successful throughput, 429/503s, queue waits, and p95/p99**, and run controlled tests before raising or lowering limits.

A resilient HTTP system is not one that accepts every single request. It is one that **makes bounded, fair admission decisions, responds with accurate semantics, and recovers cleanly after bursts**, so accepted requests reliably finish within their deadlines.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 503 Service Unavailable, Retry-After, methods, statuses, and headers.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests and rate-limiting notes.
- [RFC 9333 — RateLimit Fields for HTTP](https://www.rfc-editor.org/rfc/rfc9333): RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset, RateLimit-Policy, and interpretation.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): application/problem+json response bodies.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, freshness, 304, and Cache-Control.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/response messages, framing, and connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): concurrent streams, flow control, SETTINGS_MAX_CONCURRENT_STREAMS.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC and stream behavior.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): proxy metadata and trust implications.
- [RFC 9110 — Methods and Idempotency](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2): safe/idempotent semantics of HTTP methods.
- [Spring — OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): Spring Servlet filter lifecycle.
- [Spring — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): responses, HTTP statuses, and headers.
- [Java SE 21 — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded concurrent entry.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client requests/responses, timeouts, and redirect policy.
- [Java SE 21 — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time inside a JVM.
- [curl manual](https://curl.se/docs/manpage.html): response_code, write-out, --retry, --retry-delay, and timeouts.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): principles of load shedding and capacity protection.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/): cascading failures, backpressure, retries, and recovery.
- [AWS Builders' Library — Timeouts, Retries and Backoff with Jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): retry budgets, backoff, and jitter.
