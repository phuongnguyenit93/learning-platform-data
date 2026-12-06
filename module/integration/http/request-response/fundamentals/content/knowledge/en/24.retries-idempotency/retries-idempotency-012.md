# Avoiding Load Amplification When Multiple Layers Retry Automatically

## Lesson Objectives

After this lesson, you can:

1. Explain **retry amplification** when clients, SDKs, API gateways, reverse proxies, and internal services each automatically resend an operation.
2. Distinguish **logical operation**, **attempt**, **retry**, **downstream call**, **fan-out**, and **business effect**; calculate how many requests can appear at each layer.
3. Demonstrate with an example why `3 × 3 × 3 = 27` calls at the deepest layer can stem from **one** user request when three layers each allow up to three attempts.
4. Design a **single primary retry-owner** policy, with clear exceptions by failure type, HTTP method, and dependency scope.
5. Coordinate **max attempts**, **overall deadlines**, per-attempt timeouts, backoff, jitter, `Retry-After`, retry budgets, concurrency limits, circuit breakers, and load shedding.
6. Distinguish **retrying an HTTP request** from **reconciling a business effect**, avoiding repeating a `POST` with unknown outcome merely because a proxy or SDK hit a timeout.
7. Read logs/traces to detect multi-hop request amplification and pinpoint layers retrying unexpectedly.
8. Experiment using Java `HttpClient`, `curl`, diagrams, decision tables, and controlled fault-injection scenarios.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module covers the HTTP request–response lifecycle across URLs, methods, status codes, headers, bodies, protocol versions, and connections, practicing analysis of caching, redirects, content negotiation, and transport errors for semantically sound client–server communication.

> **Core takeaway:** Retries can rescue a request from a transient glitch, yet **multiple independent retrying layers can multiply load atop each other**. Resend only when the operation is safe, a clear coordination policy exists, deadline/budget remain, and retrying **does not overload an already-failing service further**.

---

## 1. One User Action Can Turn into Dozens of Requests

Suppose a user clicks "View lesson list" once:

```http
GET /lessons HTTP/1.1
Host: api.example.test
Accept: application/json
```

Actual call path:

```text
Browser / Mobile app
        |
        v
Client HTTP SDK
        |
        v
API Gateway
        |
        v
Lessons Service
        |
        v
Search Service / Database
```

An issue in Search Service causes calls to it to time out. Three components are independently configured:

- Client SDK: sends up to **3 attempts** to the gateway.
- Gateway: sends up to **3 attempts** to Lessons Service per incoming request.
- Lessons Service: sends up to **3 attempts** to Search Service per call it makes.

If all three layers exhaust their attempts:

```text
1 user logical operation
  -> 3 client calls to gateway
  -> 3 × 3 = 9 gateway calls to Lessons Service
  -> 3 × 3 × 3 = 27 Lessons Service calls to Search Service
```

**One click can turn into 27 calls to Search Service** in this worst-case scenario—on top of per-request logging, auth, serialization, connections, metrics, cache lookups, or database load.

### Why Is This Dangerous Exactly When the Backend Is Failing?

When Search Service is overloaded, it needs **less load** to recover. Instead, retries from upstream layers push **more requests** into it, creating a feedback loop:

```mermaid
flowchart TD
    A[Dependency slow or failing] --> B[Client / gateway / service times out]
    B --> C[Multiple layers retry automatically]
    C --> D[Downstream dependency traffic surges]
    D --> E[Longer queues, more timeouts and 503s]
    E --> B
```

This is not always the initial trigger of an outage, yet often becomes the factor **sustaining or amplifying** the incident.

## 2. Terms You Must Count Accurately

| Term | Meaning | Example |
| --- | --- | --- |
| **Logical operation** | One user/system goal | View the lesson list once |
| **Attempt** | One request send at a given layer | Client sends GET to gateway a second time |
| **Retry** | Additional attempt after an unsuccessful attempt | Second or third attempt |
| **Hop** | One segment between two components | Gateway → Lessons Service |
| **Downstream call** | Call from one service to another dependency | Lessons → Search |
| **Fan-out** | One request calling multiple branches/dependencies | One page calling 4 search/recommendation services |
| **Retry budget** | Cap on retry volume across a request group/window | At most 10 retries per 100 initial requests |
| **Business effect** | Business outcome | Create order, debit funds, send email |
| **Amplification factor** | Ratio of actual calls to ideal baseline calls | 27 instead of 1 |

### `maxAttempts` Is Not `maxRetries`

```text
maxAttempts = 3
    = 1 initial attempt + up to 2 retries

maxRetries = 3
    usually = 1 initial attempt + up to 3 retries
```

SDK naming and counting conventions differ. Across multiple layers, the difference between "3 attempts" and "3 retries" dramatically alters load math.

### Count by the Exact Layer

A client might log:

```text
GET /lessons: attempt=1, attempt=2, attempt=3
```

while Search Service receives 27 requests. **SDK attempt counts are not the upstream call count at the deepest layer.**

## 3. Amplification Formula When Retrying Layers Nest

With `n` nested retrying layers, where each layer `i` allows up to `A_i` attempts including the initial send, when all layers exhaust attempts:

```text
MaxCallsAtDeepestHop
    = A_1 × A_2 × ... × A_n
```

Example:

```text
A_client  = 3
A_gateway = 3
A_service = 3

MaxCallsAtDependency = 3 × 3 × 3 = 27
```

This is the **ceiling of a simple nested model**, not a promise that every request always produces 27 calls. Early success, terminal errors, or expired deadlines yield fewer actual calls.

### Counting Calls at Each Hop

| Hop | Max attempts from 1 logical operation |
| --- | ---: |
| Client → Gateway | 3 |
| Gateway → Lessons | 9 |
| Lessons → Search | 27 |
| **Total calls across 3 hops** | **39** |

39 is **total requests across all hops** in the model, whereas 27 is **requests hitting the final dependency**. Never mix the two numbers.

### 4-Layer Example

```text
Client = 2 attempts
Gateway = 3 attempts
Backend = 2 attempts
Database adapter = 2 attempts

MaxCallsAtFinalDependency = 2 × 3 × 2 × 2 = 24
```

Even when each layer "retries just once or twice," the product grows large quickly.

### Amplification Factor

```text
AmplificationFactor(dependency)
    = ActualCallsAtDependency / BaselineCallsAtDependency
```

If an operation should call Search once yet traces show 9 calls, the amplification factor for that dependency is **9×**.

When the valid baseline includes fan-out or batching, compute against the true baseline rather than always assuming 1.

## 4. Fan-Out Further Complicates the Picture

Suppose each request to Lessons Service calls **four dependencies**:

```text
Lessons Service
   +--> Search
   +--> Recommendations
   +--> Progress
   +--> Enrollment
```

If one user operation generates 9 requests to Lessons Service and the service allows 3 attempts per **each** dependency:

```text
9 service requests × 4 downstream branches × 3 attempts
    = 108 combined calls across all four branches
```

Each branch can receive up to **27 calls** if all attempts are spent. 108 does not mean one dependency gets 108 calls; it is the **sum across four dependencies**.

### Fan-Out and Retries Can Add, Multiply, or Overlap

Not every system is a simple nested tree:

- A service may call multiple dependencies **in parallel**.
- A cache hit may **skip** downstream calls entirely.
- A fast branch may succeed before another branch retries.
- A service may retry only part of its workflow.
- A gateway may retry the entire request, causing already-succeeded branches **to be called again**.

Inspect the **actual call graph** before calculating ceilings. Multiplying `A_1 × ... × A_n` is a risk-spotting tool, not a substitute for tracing.

## 5. Request Timeline: When Layers Retry Unaware of Each Other

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as API Gateway
    participant L as Lessons Service
    participant S as Search Service
    C->>G: GET /lessons (client attempt 1)
    G->>L: Gateway attempt 1
    L->>S: Search attempt 1
    S--xL: timeout
    L->>S: Search attempt 2
    S--xL: timeout
    L->>S: Search attempt 3
    S--xL: timeout
    L-->>G: 503
    G->>L: Gateway attempt 2
    Note over G,L: Entire internal workflow may repeat
    L-->>G: 503
    G->>L: Gateway attempt 3
    L-->>G: 503
    G-->>C: 503
    Note over C: SDK retries request to gateway again
    C->>G: GET /lessons (client attempt 2)
```

The diagram expands only partially because drawing all 27 calls would be unreadable. Key insight: **one retry at an upper layer can re-trigger every retry loop in all lower layers**.

### An Upper Retry Can Repeat Already-Succeeded Branches

Suppose on the first try Lessons Service:

- Finished reading Progress.
- Finished computing Recommendations.
- Timed out on Search.

If the gateway retries the entire `GET /lessons`, the service may **re-call Progress and Recommendations** even though neither failed.

Compare:

- **Retrying only the failing dependency**.
- **Retrying the entire request at a higher layer**.

In multi-dependency architectures, retrying "close to the failure knowledge and business-safety context" cuts wasted work—yet you must still avoid uncoordinated retries across multiple layers.

## 6. Load Amplification Is More Than Extra HTTP Request Counts

| Amplified cost | Examples |
| --- | --- |
| **Connections/sockets** | Extra TCP/TLS handshakes, consuming connection pools |
| **CPU** | JSON parsing, token verification, response serialization |
| **Memory** | Body buffering, futures, queues, log buffers |
| **Database** | Re-reading identical rows, lock contention |
| **Network bandwidth** | Resending request bodies, receiving errors, transmitting metadata |
| **Rate-limit quotas** | Extra attempts consume quota |
| **Disk/logs** | Writing extra trace/error events |
| **Dependency capacity** | Occupying worker slots on an overloaded service |
| **Latency** | Multiple attempts + backoff degrade user experience |
| **Business effects** | `POST` can duplicate orders/payments without dedup |

**Retrying costs far more than bandwidth.** A request failing deep downstream still consumes substantial resources at every upstream layer.

### Separate Two Types of Amplification

- **Traffic amplification:** one intent generates more attempts/calls than needed.
- **Effect amplification:** multiple attempts cause **duplicated business effects**, such as charging twice.

A system can eliminate **effect amplification** with `Idempotency-Key` while still suffering severe **traffic amplification**. Both must be measured and controlled.

## 7. Why Correlated Failures Make Worst-Case Ceilings Realistic

Under normal conditions, most requests succeed on attempt 1, so retries are rare. During a widespread dependency incident:

- Many clients time out at the same instant.
- Every retry faces the same high failure probability.
- Multi-layer retries **synchronize** around timeouts and delays.
- Fresh requests queue behind old retrying requests.
- Rising latency causes higher layers to time out too, spawning even more retries.

### Expected-Attempt Formulas Are Simplified Models

If one layer allows up to `A` attempts and we **assume** each attempt fails independently with fixed probability `p`, always permitted to retry:

```text
E[attempts] = 1 + p + p^2 + ... + p^(A-1)
```

For `A=3`, `p=0.5`:

```text
E = 1 + 0.5 + 0.25 = 1.75 attempts
```

In real incidents, failures are **not independent**. A dead backend fails nearly every attempt; deadlines, circuit breakers, quotas, and other layers also alter outcomes. Never treat this expectation formula as a guaranteed operational forecast.

### What to Measure

Monitor **dependency calls per logical operation** specifically during dependency outage windows, not just daily averages. Pretty daily averages hide 10×–30× incident spikes.

## 8. HTTP Status Codes Do Not License Auto-Retrying at Every Layer

A common classification table:

| Signal | Potentially temporary cause? | Auto-retry at every layer? |
| --- | --- | --- |
| `200`, `201`, `204` | Already succeeded per contract | **No**; stop |
| `202 Accepted` | Job accepted, not finished | **No** submit retry; track job |
| `304 Not Modified` | Cache validation | **No**; apply cache semantics |
| `400`, `415`, `422` | Invalid input | Usually **no** |
| `401`/`403` | Auth or permissions | Never retry blindly; bounded token refresh if contract allows |
| `404` | Missing URI/resource | Do not retry by default; eventual-consistency polling is separate |
| `409`/`412` | Conflict/precondition | Reconcile; do not repeat verbatim endlessly |
| `408 Request Timeout` | Incomplete request not received in time | Conditional; inspect method and outcome |
| `429 Too Many Requests` | Rate limit/quota | Slow down, honor `Retry-After`; do not burst retry |
| `500 Internal Server Error` | May be transient or persistent bug | Retry only if endpoint policy permits |
| `502 Bad Gateway` | Upstream returned invalid response | Conditional; upstream may have processed |
| `503 Service Unavailable` | Overload/maintenance | Conditional; backoff and limits |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Conditional; business outcome may be unknown |
| Connect timeout | Potentially temporary network fault | Check prior attempts and replayability |
| Read timeout after `POST` | Response did not arrive in time | **Do not** assume uncommitted |

**"Likely to recover after waiting" differs from "safe to repeat the request."**

### Gateways Require Extra Caution

A gateway observing `504` cannot tell whether origin committed. If the gateway auto-resends a payment `POST`, it can cause duplicate effects before the client ever gets a chance to reconcile.

## 9. Method and Application Contract Decide Repetition Safety

| Method | Safe? | Idempotent per HTTP? | Typically suitable retry policy |
| --- | --- | --- | --- |
| `GET`/`HEAD` | Yes | Yes | Can retry transient errors within attempt/deadline bounds |
| `OPTIONS`/`TRACE` | Semantically yes | Yes | By purpose; `TRACE` is often disabled for security |
| `PUT` | No | Yes | Same resource, representation/precondition; may need reconciliation |
| `DELETE` | No | Yes | Intended effect does not multiply; status may change |
| `POST` | No | **Not by default** | Needs endpoint idempotency guarantee or proof unapplied |
| `PATCH` | No | **Not by default** | Needs patch semantics analysis and dedicated guarantees |

### Idempotent Does Not Mean Statuses Always Match

```text
DELETE /documents/42
Attempt 1 -> 204, response lost
Attempt 2 -> 404
```

The resource may already be deleted; differing status does not negate idempotency. Yet `404` does not prove attempt 1 did the deleting either. Inspect contract and resource state.

### For `POST`, Separate "Same Intent" from "Same Payload"

Two requests with identical JSON:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

may be **two independent orders**. Never use `hash(body)` as an operation identity.

## 10. `Idempotency-Key` Prevents Effect Duplication, Not Retry Storms

An API with an `Idempotency-Key` contract may receive:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

The server stores:

```text
scope = tenant-A + POST /orders
key = order-op-9ac71b
fingerprint = contract-defined hash
state = COMPLETED
businessRef = order-101
```

When a valid duplicate arrives:

- Server looks up key within scope.
- Verifies fingerprint.
- Returns stored outcome or resource reference per contract.
- **Does not create a second order**.

This eliminates **effect amplification**, yet duplicates still traverse network, gateway, auth, database lookup, lock contention, and serialization.

### A Key Is Not an "Unlimited Retry Ticket"

Clients/SDKs must still:

1. Limit attempts.
2. Enforce overall deadlines.
3. Respect `Retry-After`.
4. Use backoff + jitter.
5. Avoid exhausting connection pools.
6. Stop when server reports in-progress/requires reconciliation per contract.
7. Keep key/payload/scope unchanged across retries.
8. Never assume keys remain valid after TTL.

Servers should also rate-limit duplicate requests, while preserving **outcome lookup** paths needed for existing transactions.

## 11. Picking the "Retry Owner": The Most Important Decision

One way to curb amplification is **designating a single primary layer responsible for retrying a specific failure mode on a call path**, while other layers focus on **surfacing errors or fulfilling their own role**.

### Option A — Client-Side Retry

```text
Client SDK: 3 attempts with backoff/jitter
Gateway:    1 attempt to origin
Service:    1 attempt to relevant dependency
```

Characteristics:

- Client knows whether the user is still waiting, deadline, and intent.
- Suits simple `GET`s on transient errors when clients coordinate well.
- Each client retry reruns the **entire processing path**, including healthy dependencies.
- Distributed clients can still spark retry storms without server hints/budgets.

### Option B — Retry Near the Failing Dependency

```text
Client SDK: 1 attempt
Gateway:    1 attempt
Service:    3 dedicated attempts for Search dependency
```

Characteristics:

- Service knows which dependency failed without repeating the whole request.
- Can tune tight timeouts and budgets specifically for Search.
- Needs end-to-end deadline propagation so client/gateway do not time out prematurely.
- Must never retry **unsafe** downstream writes like payments.

### Option C — Bounded Gateway Retry

```text
Client:  1 attempt
Gateway: 2 attempts on permitted upstream errors
Service: 1 attempt
```

Helpful for idempotent requests across load balancers/gateways, though gateways usually **lack business context**. Strictly avoid broad rules retrying every method and every `5xx`.

### No Single Layer Fits All Scenarios

A system may combine:

- Client retries `GET` after connection failures.
- Gateway retries only **connection failures proven never to have sent the request upstream**, if protocol and config truly guarantee it.
- Service retries a read-only dependency on transient glitches.
- Payment workflows **never run blind HTTP retries**, relying instead on transaction references and reconciliation.

Crucially, **partition by error/endpoint** rather than accidentally stacking three retry loops over the exact same failure mode.

## 12. Layer Responsibility Matrix

An illustrative internal contract:

| Layer | Can retry | Should not auto-retry | Must propagate/record |
| --- | --- | --- | --- |
| **UI/Client app** | Transient GET with backoff within deadline | Undeduplicated write POST; validation errors | Operation ID, user cancellation |
| **HTTP SDK** | Permitted network-error subset | All `IOException`s, all `5xx`, all methods | Attempt number, timeout, stop reason |
| **Gateway** | Upstream connect fails before request applied, or GET per policy | Side-effecting POST/PATCH with unclear outcome | Trace context, `Retry-After`, deadline |
| **Service** | Transient read-only dependency within budget | Payment/create calls lacking downstream keys | Operation reference, retry budget, state |
| **Queue worker** | Messages per broker retry schedule | Non-idempotent side effects | Message ID, dedup/transaction state |
| **Database client** | Contract-safe **full-transaction** retries | Half-transaction retries after unclear commit | Transaction ID, outcome/recovery |

This is **design guidance**, not an automatic config for every organization. The retry owner must sit at a boundary that knows **exact repetition safety conditions**.

### Documenting "Who Does Not Retry" Is Equally Vital

Documenting "SDK retries 3 times" without noting whether the gateway also retries 3 times leaves silent amplification intact. Operational contracts must specify **retries disabled/bounded** at every layer.

## 13. Overall Deadlines: An Operation Must Not Revive at Every Hop

Suppose the user waits at most **8 seconds**:

```text
t=0s     Client starts GET
t=2s     Gateway calls service
t=5s     Service is retrying Search
t=8s     User deadline expires
```

If every layer grants itself a fresh 8-second timeout:

```text
Client: 8s
Gateway: another 8s from receipt
Service: another 8s from receipt
Downstream: another 8s from call start
```

deep downstream requests keep running **long after the user gave up**, generating useless retries.

### Right Approach: Propagate Remaining Time Budget

```text
Client deadline = t=8s

Gateway at t=1s: ~7s left
Service at t=3s: ~5s left
Search call at t=4s: ~4s left

No layer grants itself another 8s merely for starting a new hop.
```

Conceptual mechanism:

```text
remaining = max(0, parentDeadline - now)
attemptTimeout = min(localMaxTimeout, remaining - safetyMargin)
```

Within one process, use a **monotonic clock** for elapsed time. Across hosts, never pass `System.nanoTime()` directly—it is strictly local. Pass **remaining duration** or absolute deadlines accounting for clock skew and transport overhead per internal protocol.

### Cancellation Does Not Prove Server Rollback

A client timing out can close its connection while the server still commits the order. Hence **stopping new retries** and **reconciling uncertain writes** are two separate duties.

## 14. Per-Layer Timeouts Must Be Mutually Compatible

A dangerous configuration:

```text
Client timeout:           2s
Gateway upstream timeout: 4s
Service downstream timeout: 5s
Service total retry budget: unlimited
```

The client routinely times out before the service can respond, firing a fresh attempt while the old attempt is still running.

### Derive Settings from Deadlines and Call Graphs

Outer timeouts need not always exceed every inner timeout (services may run parallel branches or partition budgets), yet ensure:

- Expected combined latency fits inside user deadlines.
- Internal retries draw from **parent-propagated budgets**.
- Layers do not launch new requests after caller cancellation.
- Gateway attempt timeouts never trigger **repeated writes** when downstream outcomes are unknown.
- Queues/streams use dedicated timeout semantics rather than simplistic formulas.

### Time-Budget Allocation Example

A 5-second total request might allocate:

```text
Auth + routing:       0.3s
Service processing:   0.5s
Search attempts:      up to 3.0s including waits
Response overhead:    0.2s
Safety margin:        1.0s
Total:                5.0s
```

This is **illustrative**, not a fixed standard. The goal is preventing each dependency from consuming 5 seconds on its own per retry.

## 15. Max Attempts Are Necessary Yet Insufficient

A policy might state:

```yaml
retry:
  maxAttempts: 3
  perAttemptTimeout: 1500ms
  overallDeadline: 5s
  baseDelay: 100ms
  maxDelay: 1s
  jitter: full
```

This is an **illustrative schema**, not tied to any specific library.

Deployed uncoordinated across **all three layers**, the worst case still fires 27 downstream calls.

### Add at Least Four Constraints

1. **Retry ownership:** which layer owns retrying that failure mode?
2. **Deadline propagation:** do internal retries fit within caller deadlines?
3. **Retry budget:** is total service-wide retry volume capped?
4. **Safety contract:** are method/business effects safe to repeat?

Alongside body replayability, rate limiting, backpressure, circuit breakers, and cancellation.

### Summing Total Duration

```text
Total duration
  = attempt 1
  + delay 1
  + attempt 2
  + delay 2
  + attempt 3
  + overhead
```

Never treat `maxAttempts × perAttemptTimeout` as a hard deadline because backoff and overhead add time.

## 16. Backoff and Jitter: Smoothing Synchronized Load Spikes

When a backend returns `503`, retrying immediately worsens failures.

Capped exponential backoff:

```text
cap(r) = min(maxDelay, baseDelay * 2^(r-1))
```

With `r=1` for the first retry. Full jitter:

```text
wait(r) = random(0, cap(r))
```

Example with `baseDelay=200ms` and `maxDelay=2s`:

| Retry # | Cap | Full jitter range |
| --- | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1600 ms | 0–1600 ms |
| 5+ | 2000 ms | 0–2000 ms |

### Why Does Jitter Matter?

If thousands of clients hit errors together and all wait exactly 200ms, 400ms, and 800ms, they **wake simultaneously** and create new traffic spikes.

Jitter spreads retry timing, yet **does not prove system safety**:

- Total retry count may still be excessive.
- Requests may still be non-idempotent.
- Deadlines may already have expired.
- Server may specify longer waits via `Retry-After`.

### Full Jitter Can Draw Zero

Because the interval is `[0, cap]`, a draw can be tiny. When services need minimum breathing room, use equal jitter or a minimum delay floor per policy. **Never use tiny random draws to retry ahead of server `Retry-After` hints.**

## 17. `429`, `503`, and `Retry-After` Must Be Understood Across Layers

Two critical statuses:

- **`429 Too Many Requests`:** client/user exceeded rate-limit policy.
- **`503 Service Unavailable`:** server temporarily unable to serve, typically overload/maintenance.

Both **may** include `Retry-After`; neither requires it unconditionally.

### Delay-Seconds Format

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 10` means **10 seconds**, not 10 milliseconds.

### HTTP-Date Format

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

Clients parse the HTTP-date and calculate remaining wait. Wall clocks can drift; robust clients can factor `Date`/response age per policy while using monotonic clocks for their own deadlines.

### Combining with Jitter

```text
localBackoffWithJitter = 300ms
serverRetryAfter = 10s

actualWait = max(300ms, 10s) = 10s
```

Extra jitter can be added **after** the server's minimum milestone if appropriate and deadline remains.

### What If `Retry-After` Exceeds Deadline?

**Never retry earlier than the server requested merely to spend remaining attempts.** Stop the interactive request, return an appropriate status, or hand off to an **explicitly designed and permitted** background workflow—never improvise hidden retries.

## 18. Retry Budgets: Stopping Service-Level Amplification

`maxAttempts=3` caps **one logical operation** at one layer. When 10,000 operations fail together, that layer can still emit up to 20,000 retries.

A **retry budget** caps **total retries** across an operation group within a time window.

Quantitative example:

```text
In one measurement window:
  1000 initial requests
  retry budget = 100

Each individual request still has maxAttempts=3.
Yet total service retries cannot exceed 100.
```

10% is an **example**, not a fixed standard.

### Why Do Budgets Help During Incidents?

During widespread backend outages:

- Initial failure rates climb.
- Allowing every client 3 retries spikes traffic sharply.
- The retry budget drains quickly, forcing excess requests to stop instead of adding load.
- The backend retains capacity to serve initial traffic or recover.

### Token Bucket Design for Retries

```text
RetryTokens = token bucket partitioned per service/dependency

When a retry opportunity arises:
    if no tokens remain:
        STOP_RETRY_BUDGET
    if token available:
        consume one token and execute retry

Tokens replenish at policy-defined rate/conditions.
```

Budgets can use token buckets, retry-to-success ratios, or other schemes. Explicitly define **scope**:

- Per which dependency?
- Per which tenant/account?
- Per instance or shared fleet-wide quota?
- Per route or priority tier?
- Do health-probe retries share the budget?

If each instance holds an independent budget, fleet-wide retry capacity scales with instance count. That may be intentional or cause quota drift if uncoordinated.

## 19. Budgets Prevent Retries from Starving Fresh Requests

A common operational goal is **prioritizing fresh requests** over hammering failing requests.

Example:

```text
Search Service capacity: 1000 req/s
Incoming fresh requests: 900 req/s

If retries add 900 req/s:
    total 1800 req/s -> exceeds capacity

If budget caps retries at 50 req/s:
    total ~950 req/s -> stays within illustrative capacity
```

This idealized math ignores service time variance and mixed workloads. It shows how retries surge traffic even when **user traffic has not increased**.

### Retry Budget vs. Rate Limit

- **Rate limit:** caps overall request traffic to an API/tenant.
- **Retry budget:** caps **extra traffic caused by retries**.
- **Concurrency limit:** caps simultaneous in-flight requests.
- **Circuit breaker:** blocks bulk calls to dependencies deemed unhealthy.

Combining them addresses **rate, volume, concurrency, and health state** together.

## 20. Concurrency Limits and Bulkheads

Even when retries per second seem modest, slow timeouts raise the number of **simultaneously running** requests.

Approximate relationship (Little's Law):

```text
In-flight requests ≈ arrival rate × average latency
```

If arrival rate holds steady while latency jumps from 100ms to 2s, in-flight requests grow roughly 20× under simplified conditions.

### Bulkheads

**Bulkheads** partition resources across workloads/dependencies so one failing branch cannot exhaust pools needed by others.

Example:

```text
Connection pool for Search:       max 20
Connection pool for Payments:     max 10
Retry concurrency for Search:     max 5
Fresh requests to Search:         dedicated quota/priority
```

Benefits:

- Prevents Search retries from draining all threads/connections.
- Preserves capacity for critical operations.
- Cuts queueing delays and cascading timeouts.

### Never Sleep Threads for Seconds Inside Event Loops

Blocking with `Thread.sleep` may be acceptable in a synchronous demo, yet in reactive/asynchronous servers, use cancellable timers/schedulers. Thousands of sleeping threads tie up resources and can starve fresh request handling.

## 21. Circuit Breakers: When to Stop Calling a Dependency Altogether

A circuit breaker typically tracks these states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold exceeded
    OPEN --> HALF_OPEN: Open timeout elapsed
    HALF_OPEN --> CLOSED: Probes meet success threshold
    HALF_OPEN --> OPEN: Probe fails
```

- **CLOSED:** allows requests through.
- **OPEN:** temporarily blocks new calls to the failing dependency.
- **HALF_OPEN:** admits a small probe volume to test recovery.

### Coordinating with Retries

- While **OPEN**, retries must never route around the breaker.
- While **HALF_OPEN**, prevent all retries from flooding in together; allow only authorized probe calls.
- While **CLOSED**, budgets, deadlines, and idempotency remain mandatory.
- Breakers track error signals only; they do not guarantee a `POST` rolled back.

### Do Not Multiply Probes Across Layers

If client, gateway, and service each run independent breakers, `HALF_OPEN` intervals can trigger uncoordinated probe bursts. Place limits at appropriate layers and monitor total dependency calls.

## 22. Load Shedding and Fail Fast: Sometimes Zero Retries Is Best

Under overload, a server can **reject early** rather than queueing requests into deep backlogs that time out later.

Example response:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Temporarily overloaded","status":503}
```

When the server knows capacity is exhausted:

- Failing fast cuts wasted work.
- Clients can reschedule per `Retry-After` if retrying is safe.
- Gateways must not multiply requests during overload.
- Services can keep short/bounded queues to protect workers.

### Long Queues Do Not Create Extra Throughput

Suppose a backend serves 100 req/s yet receives 500 req/s for a minute. An unbounded queue merely grows backlog and latency; by the time clients time out, obsolete requests still get processed needlessly.

Apply:

- Bounded queues with explicit rejection.
- Capacity-based admission control.
- Deadline/cancellation propagation.
- Priority scheduling by SLA/criticality.
- Retry budgets to curb extra load.

**Returning `503` alone is not enough** if clients are configured to retry immediately without limits.

## 23. Writes: Retry Storms Can Also Duplicate Business Effects

Payment request:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND","recipient":"merchant-42"}
```

Suppose the payment provider captured funds, yet the response was lost. Gateway hits timeout, SDK sees `504`. If both gateway and client auto-retry `POST`:

```text
One payment intent
  -> multiple POST /payments
  -> risk of multiple charges
```

### Timeouts Mean "Unknown Outcome," Not "Unprocessed"

| Observation | What can be concluded? |
| --- | --- |
| Connect timeout before sending an attempt | Possibly not sent on that connection; check other attempts |
| Write timeout mid-body | Server/gateway may have received part or all |
| Read timeout after sending | Server may be processing or committed |
| `502`/`504` from gateway | Upstream may have processed before error |
| `503` | Depends on layer and timing; never proves rollback |
| Client cancel | Does not undo committed side effects |

### Safer Mechanisms

- Client creates durable operation ID/transaction reference.
- Where supported by API, send a **stable** `Idempotency-Key` across attempts.
- Server scopes keys by account/operation and checks fingerprints.
- Server persists `IN_PROGRESS`/`COMPLETED`/`UNKNOWN` states and results or business references.
- Downstream providers also receive keys/references whenever possible.
- When outcome is unclear, **query/reconcile** instead of creating a new payment.

**Designating a single retry owner does not replace idempotency.** Even a single layer causes duplicates if it retries unsafe requests.

## 24. Deduplication Keys Must Persist Across Hops

For `POST` with an idempotency contract:

```text
Client:
    operationId = OP-101
    Idempotency-Key = K-101
    payload = P

Gateway:
    forwards K-101 and payload P if required by contract
    never mutates key into K-102

Service:
    scope (tenant, operation, K-101)
    fingerprint(P)
    stores result/reference

Downstream:
    uses same business reference or a dedicated key stably derived
    from the same operation, per downstream contract
```

### Do Not Copy Keys Verbatim Across Services When Scopes Differ

A payment provider may mandate a different key format/scope. In that case, the service can **derive or store a stable downstream idempotency key** for the operation instead of minting a fresh UUID per retry. Always follow each service's contract.

### Propagation Also Needs Security Guards

- Never trust a self-declared `X-Tenant` header to set scope.
- Authenticate/authorize at proper boundaries.
- Never log raw keys containing sensitive data.
- Never treat keys as bearer tokens for accessing outcomes.
- Never ignore server TTL via late retries without reconciliation.

Even when side effects are deduplicated, traffic amplification still requires gateway/rate-limiter throttling to conserve resources.

## 25. Not Every Request Body Can Be Resent

When an SDK or gateway auto-retries, the request body may come from a **one-shot** source:

- Read-once `InputStream`.
- Deleted/mutated file.
- Socket stream.
- Multipart with un-reopenable part streams.
- Non-replaying publisher.

If attempt 1 consumed the body, attempt 2 may send a **truncated or altered body**.

### Technical Pre-Retry Checks

| Condition | Question |
| --- | --- |
| Replayability | Can data be reopened from byte zero? |
| Stability | Do bytes/body semantics match attempt 1? |
| Memory/Storage | Can it snapshot safely without OOM? |
| Content-Type/Encoding | Is payload interpretation preserved? |
| Preconditions | Are `If-Match` or `If-None-Match` still valid? |
| Idempotency | Does the server recognize the same operation? |
| Deadline | Is there enough time left to resend a large body? |

**An idempotent HTTP method does not regenerate byte sources.** A 2 GiB `PUT` upload is safe on target state yet unretryable if the input stream closed without a snapshot.

## 26. Gateways and Proxies: Understand Auto-Retry Configuration

Many HTTP proxies, API gateways, load balancers, and SDKs include retry features. However, **there is no universal default configuration across products**.

When auditing a gateway, check:

1. Are retries enabled globally or per route?
2. Which HTTP methods are eligible?
3. Which status codes trigger retries?
4. Does it retry connect errors, resets, timeouts, `502`, `503`, `504`?
5. Must request bodies be buffered/replayable?
6. Are attempt counts and overall timeouts bounded?
7. Are backoff/jitter applied?
8. Is `Retry-After` honored?
9. Are idempotency keys and trace contexts forwarded?
10. Does it separate **pre-send** failures from failures **after upstream received the request**?
11. Do retries trigger after redirects/auth challenges?
12. Are upstream attempts logged to measure amplification?

### Illustrative Pseudocode Configuration

```yaml
# NOT a configuration for any specific vendor.
route: /lessons/*
gatewayRetry:
  enabled: false
  reason: "Service owner handles bounded Search read retries"
requestTimeout:
  respectCallerDeadline: true
preserveHeaders:
  - traceparent
  - Idempotency-Key
```

Verify actual syntax in your deployed product. Never paste this snippet into Envoy, NGINX, HAProxy, or another gateway assuming it works.

### Another Valid Policy

For read-only `GET /catalog`, a gateway might allow up to two attempts when **connecting to an upstream instance fails** and the backend itself does not retry—provided bodies are replayable, time budget remains, load is low, and persistent-overload errors are excluded.

## 27. HTTP/2 and HTTP/3 Do Not Eliminate Duplicate Retry Risks

HTTP/2 and HTTP/3 change stream multiplexing/framing relative to HTTP/1.1, yet **do not alter HTTP method semantics**.

Certain protocol signals indicate a request **was not processed** at a hop:

- HTTP/2 `REFUSED_STREAM` signals stream rejection prior to processing, suitable for retry when protocol conditions hold.
- HTTP/2 `GOAWAY` includes **last-stream-ID**, separating streams that may have been processed on that connection.
- HTTP/3 defines request-rejection signals such as `H3_REQUEST_REJECTED` under protocol-specified conditions.

### Yet Do Not Overgeneralize

- **"Every stream reset is unprocessed"** — false.
- **"Every HTTP/2 timeout is safe to retry POST"** — false.
- **"Gateway stream rejection means origin behind gateway didn't commit in all cases"** — do not assume.
- **"HTTP libraries replay streams transparently with full app visibility"** — not always true; inspect SDK behavior.

Even on a **protocol-permitted retry** where a stream was genuinely unprocessed, still count it against **attempt budgets**, deadlines, and telemetry to avoid multi-layer amplification.

## 28. Hedged Requests Differ from Retries Yet Still Increase Load

A tail-latency strategy is **hedging**: if a read request runs slowly, send an extra copy **before the first attempt finishes**, taking whichever valid response returns first.

```text
GET /catalog attempt A running slowly
    |
    +-- past a threshold, client sends parallel attempt B
    |
    +-- client uses whichever valid response finishes first
```

Hedging is not sequential post-error retrying; it **actively multiplies concurrent in-flight requests**.

### Why Does It Need Strict Controls?

- Can spike load precisely when dependencies slow from overload.
- Attempt A usually **does not stop running immediately** when the client accepts B.
- Requires strict caps on hedges, budgets, concurrency, and trigger thresholds.
- Never use casually for side-effecting `POST`s.
- Tracing must distinguish `retry` from `hedge`.

Hedging is a specialized tool, not a default "timeout cure" for every endpoint.

## 29. Queues and Async Processing: When to Leave Synchronous Retries

A long-running request can return:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-1001
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-1001","state":"QUEUED"}
```

If the server **durably accepted the work** and exposes a status endpoint, the client should:

- Save `operationId`.
- Poll `GET /operations/op-1001` per policy.
- Never retry `POST` creating new jobs simply because the job hasn't finished.
- Bound polling cadence and deadlines.
- Use webhooks/callbacks if supported, with event deduplication.

### `202` Helps Only with a Real Backing Workflow

If a server emits `202` without durably recording the job or providing lookup/orchestration, clients can still lose track of tasks. **Status codes never replace transaction/job state.**

### Queues Are Not Infinite Buffers

Queues require capacity caps, TTL/retention, worker concurrency limits, dead-letter/retry policies, and consumer dedup. Broker redelivery is itself a retry layer—factor it into effect-amplification risk.

## 30. End-to-End Coordinated Retry Decision Flow

```mermaid
flowchart TD
    A[Logical operation starts] --> B[Set operation ID and deadline]
    B --> C[Select retry owner per route/dependency]
    C --> D[Send attempt]
    D --> E{Final outcome reached?}
    E -- Yes --> F[Stop succeeded]
    E -- No --> G{Transient error and right retry owner?}
    G -- No --> H[Return terminal error/reconcile]
    G -- Yes --> I{Method and business effect safe to repeat?}
    I -- No --> J[Unknown outcome: query/reconcile]
    I -- Yes --> K{Body replayable?}
    K -- No --> H
    K -- Yes --> L{Attempts + budget + deadline left?}
    L -- No --> H
    L -- Yes --> M{Breaker and concurrency limiter permit?}
    M -- No --> H
    M -- Yes --> N[Compute backoff/jitter/Retry-After]
    N --> O{Time left to wait and not cancelled?}
    O -- No --> H
    O -- Yes --> P[Spend retry token and cancellable wait]
    P --> D
```

**This is a design diagram**, not an HTTP-mandated state machine. Production systems add route, protocol, criticality, and contract exceptions.

### A Useful Rule of Thumb

**Decide whether to retry first; calculate wait duration second.** Never write a loop like:

```text
on any HTTP 5xx:
    sleep(100ms)
    retry()
```

That risks retrying permanent bugs, repeating payments, or fueling overload feedback loops.

## 31. Java Example: Single-Layer Bounded GET Retry

The Java 11+ snippet below illustrates **one single layer owning retries** for `GET`. It leaves gateway and downstream services without duplicate retry policies.

Bounds:

- Up to **3 attempts** including initial send.
- **5-second** overall target deadline.
- Up to **1.5-second** per-attempt timeout, capped by remaining time.
- Retries only `429`, `502`, `503`, `504`, and GET `HttpTimeoutException`.
- Exponential backoff with full jitter.
- `Retry-After` in delay-seconds or common HTTP-date.
- Demo budget of **2 process-shared retry tokens** without refill (illustrative only).
- Does not unclassifiedly retry other `IOException`s.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;

public class SingleOwnerBoundedGet {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(5).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofMillis(1500).toNanos();
    private static final long MIN_USEFUL_NS =
        Duration.ofMillis(100).toNanos();

    // Demo: two retry tokens shared within one JVM.
    // Production needs refill/scope/coordination mechanisms.
    private static final AtomicInteger RETRY_TOKENS =
        new AtomicInteger(2);

    static boolean retryableStatus(int code) {
        return code == 429 || code == 502
            || code == 503 || code == 504;
    }

    static long remainingNs(long startedNs) {
        return TOTAL_NS - (System.nanoTime() - startedNs);
    }

    static long jitterMs(int retryNumber) {
        // retryNumber=1 -> cap 200ms, 2 -> cap 400ms.
        long cap = Math.min(1000L, 200L << (retryNumber - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), target).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    static boolean consumeRetryToken() {
        // Atomic: prevents token count from going negative.
        return RETRY_TOKENS.getAndUpdate(
            old -> old > 0 ? old - 1 : 0) > 0;
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long startedNs = System.nanoTime();
        HttpResponse<String> lastResponse = null;
        HttpTimeoutException lastTimeout = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller cancelled");
            }

            long remaining = remainingNs(startedNs);
            if (remaining <= MIN_USEFUL_NS) break;

            // Every attempt after the first must consume a retry token.
            if (attempt > 1 && !consumeRetryToken()) break;

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastResponse = response;
                lastTimeout = null;
                if (!retryableStatus(response.statusCode())) {
                    return response; // Success or terminal.
                }
            } catch (HttpTimeoutException ex) {
                lastResponse = null;
                lastTimeout = ex;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (attempt == MAX_ATTEMPTS) break;

            long waitMs = jitterMs(attempt);
            if (lastResponse != null
                    && (lastResponse.statusCode() == 429
                     || lastResponse.statusCode() == 503)) {
                long suggested = retryAfterMs(lastResponse);
                if (suggested >= 0L) {
                    waitMs = Math.max(waitMs, suggested);
                }
            }

            long timeLeftNs = remainingNs(startedNs);
            if (timeLeftNs <= MIN_USEFUL_NS) break;

            // Divide first to avoid overflowing waitMs * 1e6.
            long availableWaitMs =
                (timeLeftNs - MIN_USEFUL_NS) / 1_000_000L;
            if (waitMs > availableWaitMs) break;

            Thread.sleep(waitMs);
        }

        if (lastResponse != null) return lastResponse;
        if (lastTimeout != null) throw lastTimeout;
        throw new IOException("Stopped by retry budget or deadline");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

        HttpResponse<String> response = get(
            client, URI.create(
                "http://127.0.0.1:8080/lessons"));

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

### Reading the Example Properly

1. `MAX_ATTEMPTS=3` includes the initial attempt.
2. Only **`GET`** retries; never apply the same code to `POST /payments`.
3. `RETRY_TOKENS` illustrates a **shared retry budget** within one JVM, not a true cluster-wide budget.
4. `Thread.sleep` handles interruption and propagates cancellation upward.
5. `Retry-After` is never bypassed when larger than local jitter.
6. If waiting would overshoot the deadline, the loop **stops** instead of forcing remaining attempts.
7. `lastResponse` captures the latest **received** error response; a subsequent timeout clears it so observations never mix.
8. Other statuses, including `400`/`401`/`409`, do not auto-retry.

### Production Limitations to Know

- A 2-token budget **never refills**, is unshared across JVMs, and lacks priority tiers; real systems need richer budgets.
- Each JVM holds its own tokens; scaling instance counts scales total fleet retry budget.
- Only catches `HttpTimeoutException`, omitting other transient IO error classifications; stop on TLS/config errors.
- HTTP-date parser handles RFC 1123 only, omitting legacy date formats.
- Java `HttpClient` has internal connection/protocol behaviors; inspect configuration/runtime behavior to avoid hidden retries.
- `HttpRequest.timeout` and `System.nanoTime()` do not provide hard real-time guarantees outside the HTTP client.
- Omits circuit breakers, concurrency limiters, tracing, adaptive backpressure, and cancellation tokens beyond thread interrupts.
- If the backend keeps returning `503` while fresh requests pour in endlessly, this local budget cannot protect the system alone.
- For endpoints with special contracts, do not classify solely by status code.
- **Never copy this GET logic onto non-idempotent write operations.**

## 32. Service-Side Pseudocode: Retry One Dependency, Not the Whole Workflow

Suppose Lessons Service calls Search Service and Progress Service.

### Amplification-Prone Design

```text
handleGetLessons():
    for attempt from 1 to 3:
        try:
            progress = callProgress()
            search = callSearchWithOwn3Retries()
            return merge(progress, search)
        catch:
            retry entire handler
```

For one call to Lessons Service, Search can receive up to **9 calls**, while Progress gets re-called needlessly even after succeeding.

### Design Targeting Only the Failing Dependency

```text
handleGetLessons(request):
    deadline = request.remainingDeadline

    progress = callProgressOnce(deadline)

    search = callSearchWithBoundedRetry(
        deadline = deadline,
        retryBudget = searchRetryBudget,
        maxAttempts = 2,
        backoff = jitteredBackoff,
        allowedErrors = transientReadErrors
    )

    return merge(progress, search)
```

This pattern holds only if:

- `callSearch` is **read-only/idempotent** per contract.
- `progress` and `search` do not require a single atomic transaction.
- Calling Progress once does not waste capacity unacceptably when Search fails.
- Gateway/client **do not simultaneously retry the whole workflow** on that Search error.
- Deadlines/budgets apply to the real call graph.

### Do Not Confuse "Retry Near the Error" with "Always Retry at the Deepest Layer"

When a dependency is overloaded, sometimes **not retrying at all** is right. If an internal service lacks enough context to classify errors, let another owner decide. Choice depends on architecture and semantics, not merely network distance.

## 33. Practicing with `curl` and a Test Gateway

Examples target a **hypothetical GET endpoint** at `http://127.0.0.1:8080`.

### 33.1. Single Request, Client Retries Disabled

```bash
curl -i \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

Log how many requests hit the gateway vs. origin. If the backend retries internally, origin may still see multiple calls even though the client sent once.

### 33.2. Enable a Client Retry Policy for GET

```bash
curl -v \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

`--retry 2` usually means up to two retries beyond the initial call for curl-eligible errors per version/flags. `--retry-delay 1` sets an illustrative fixed pause and **does not implement full jitter**.

### 33.3. Bounding the Retry Window

```bash
curl -v \
  --retry 2 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 5 \
  http://127.0.0.1:8080/lessons
```

`--retry-max-time` bounds the retry window per curl semantics; it **does not necessarily abort an in-flight transfer mid-way** once exceeded. `--max-time` caps one transfer and should not be assumed as a hard overall workflow deadline.

### 33.4. Comparing When Gateway Retries Are Also Enabled

Configure your test gateway to compare:

```text
Scenario A:
    curl retries=2
    gateway retries=0

Scenario B:
    curl retries=2
    gateway retries=2
```

If `retries=2` here means **two additional retries**, then:

```text
Scenario A worst-case: 3 origin calls
Scenario B worst-case: 3 × 3 = 9 origin calls
```

Verify from access logs/traces at each hop, not merely terminal prints.

### 33.5. Avoid Broad Retries on POST

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
```

Never add `--retry-all-errors` against real ordering/payment APIs. Without endpoint dedup, timeouts or proxy retries can duplicate effects.

**Practice only on mock systems with no live transactions.**

## 34. Signs Your System Is Suffering Retry Amplification

| Symptom | Possible root cause to inspect |
| --- | --- |
| Dependency request rate rises while user traffic is flat | Retries at SDK/gateway/service |
| Origin `503` spikes after one service slows | Retry storm and queueing |
| Sharp p99 latency surge | Multiple attempts + backoff + queueing |
| Upstream calls per operation exceed design | Nested retries or repeated fan-out |
| Connection pool exhaustion | Concurrent attempts and retries |
| Gateway logs 3 attempts, backend logs 9 | Backend retrying beneath gateway retries |
| Token quotas/rate limits drain rapidly | Extra attempts consuming quota |
| User sees timeout while work keeps running | Deadlines/cancellation not propagated |
| One payment reference has multiple charges | Missing downstream idempotency |
| Low cache hits during incident | Retries re-querying and thrashing caches |
| Errors climb when instance count doubles | Uncoordinated per-instance retry budgets |

Never diagnose from one symptom alone; trace and compare against topology. Real traffic spikes or batch jobs can also surge load, so separate **first attempts vs. retries**.

## 35. Observability: Correlating Attempts Across the Full Request Path

For diagnosis, record:

| Field | What it helps answer |
| --- | --- |
| **Logical operation ID** | Groups attempts of a single intent |
| **Trace ID and span ID** | Links hops across distributed traces |
| **Client attempt number** | Which attempt the SDK sent |
| **Gateway upstream attempt number** | How many times the gateway retried |
| **Service dependency attempt number** | How many times the service called downstream |
| **Method/route** | Evaluates idempotency semantics |
| **HTTP status / transport error** | Which error triggered retry |
| **Retry owner/policy ID** | Identifies which layer owns retries |
| **Stop reason** | `SUCCESS`, `TERMINAL`, `DEADLINE`, `BUDGET`, `UNSAFE_RETRY`... |
| **Deadline remaining** | Checks whether retries fired after caller timeout |
| **Backoff/`Retry-After`** | Inspects actual wait intervals |
| **Token budget/concurrency** | Spots resource exhaustion |
| **Business reference** | Counts side effects, not just network calls |
| **Instance/region** | Spots cross-region retries or distributed budget drift |

### Attempt ID Differs from Operation ID

```text
Logical operation: OP-101

Client attempt 1: C1
  Gateway attempts: G1, G2
    Service Search attempts: S1, S2

Client attempt 2: C2
  Gateway attempts: G3, G4
    Service Search attempts: S3, S4
```

Attempt IDs change on every send; operation IDs/idempotency keys stay **stable for the same intent**.

### No Universal Standard Retry-Attempt Header Exists

Internal tracing or headers like `X-Retry-Attempt` can be agreed between services, yet never assume arbitrary servers/proxies understand them. Never trust client-sent attempt numbers for security or deduplication without verification.

### Metrics to Compute

```text
attempts_per_operation
upstream_calls_per_inbound_request
retry_attempts_per_dependency
retry_budget_exhausted_count
overall_deadline_exceeded_count
inflight_requests
first_attempt_success_rate
final_operation_success_rate
business_side_effects_per_operation
```

Separate **first-attempt success** from **final success after retries**. High final success can disguise an unhealthy dependency kept alive by expensive retries.

## 36. Fault Injection: Reproducing Amplification Without Harming Production

Good tests inject **faults at precise hops** and count attempts at every layer.

### Scenario 1 — Dependency Always Returns `503`

Hypothetical setup:

```text
Client maxAttempts = 3
Gateway maxAttempts = 3
Service Search maxAttempts = 3
Search always returns 503
```

Verify:

- Client emits at most 3 attempts.
- Gateway emits at most 9 upstream attempts.
- Search receives at most 27 calls.
- Disabling retries on two layers reduces Search calls to at most 3.
- Zero new requests fire after deadline/cancellation.

### Scenario 2 — Dependency Returns `429 Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

Verify:

- No layer retries before 10 seconds when the header applies.
- With 4 seconds of deadline left, the request stops instead of retrying early.
- When retry budget depletes, no further sends occur despite remaining attempts.
- Gateway does not swallow the header and spam silent retries unknown to the client.

### Scenario 3 — Timeout After Payment Commit

- Provider confirms the transaction.
- Upstream response is lost.
- Gateway hits timeout.
- Client or gateway executes its tested retry policy.

Expectation: **zero duplicate charges**, client observes `UNKNOWN/RECONCILING` if result never arrived, and lookup works via business reference.

### Scenario 4 — Fan-Out

- Lessons Service calls 4 dependencies.
- Only Search times out.
- Verify already-succeeded branches **are not needlessly repeated** when policy retries Search specifically.
- Measure total calls across branches, not just one dependency.

### Scenario 5 — Cancellation

- Caller cancels while the service prepares to retry.
- Verify timers cancel and no new attempt fires.
- If downstream already committed effects, state remains persisted for reconciliation.

**Never inject faults on production payment/order systems.** Use test environments and dummy data.

## 37. 36-Scenario Test Matrix

| Case | Setup/scenario | Outcome to verify |
| --- | --- | --- |
| T1 | Single layer with `maxAttempts=3` | At most 3 requests on that hop |
| T2 | Client 3, gateway 3 | At most 9 upstream calls |
| T3 | Client 3, gateway 3, service 3 | At most 27 calls to final dependency |
| T4 | Request succeeds immediately | Remaining retries unused |
| T5 | Gateway retries off, service retries 3 | No multiplication by gateway |
| T6 | Service fans out 4 branches, 3 attempts each | Exactly 12 calls counted for one service request |
| T7 | Gateway retries whole workflow | Detects healthy branches getting re-called |
| T8 | Retries only Search dependency | Other branches are not needlessly repeated |
| T9 | `429 Retry-After: 10` | No retry before 10 seconds |
| T10 | `503 Retry-After` exceeds deadline | Stops new attempts |
| T11 | `503` without Retry-After | Bounded backoff+jitter if safe |
| T12 | `400` from backend | Zero retries |
| T13 | `401` due to invalid token | No endless retries; auth flow matches contract |
| T14 | `409`/`412` | Reconciles state; no blind retry |
| T15 | GET read timeout | Retries per owner/budget |
| T16 | Payment POST read timeout | Never creates blind new charge |
| T17 | POST with idempotency key | Preserves key/payload/scope |
| T18 | POST old key, different payload | Rejects mismatch |
| T19 | Completed idempotency record | Zero duplicate business effects |
| T20 | Client cancels mid-backoff | No new attempt sent |
| T21 | Deadline expires at gateway | Stops unnecessary downstream retries |
| T22 | Service retry budget depleted | Stops despite remaining maxAttempts |
| T23 | Circuit breaker OPEN | Never bypasses breaker |
| T24 | HALF_OPEN | Only allowed probe count passes |
| T25 | Concurrency limiter full | Rejects extra in-flight retries |
| T26 | Read-once body stream | Never replays truncated/wrong body |
| T27 | `307` redirect keeping body | Never auto-replays non-replayable body |
| T28 | Ambiguous HTTP/2 stream reset | Never treats all resets as unprocessed |
| T29 | Trustworthy `REFUSED_STREAM` | Applies protocol rules and budget |
| T30 | SDK has silent internal retries | Traces true total attempt count |
| T31 | Queue redelivery after side effect | Consumer deduplicates via message/business reference |
| T32 | Hedged GET | Counts extra concurrent calls against budget |
| T33 | Instance count doubles | Audits fleet-wide retry budget |
| T34 | Many clients hit `503` together | Jitter avoids synchronized load spikes |
| T35 | Response lost post-commit | Outcome reconciles; never falsely reports certain failure |
| T36 | System recovers | First-attempt success and latency return to normal |

### Assert Beyond HTTP Statuses

Strong tests include assertions like:

```text
callsToSearchFor(operationId) <= designedMaximum
totalAttemptsAcrossHops(operationId) <= derivedBound
retryTokensConsumed() <= budget
noAttemptAfterDeadline(operationId)
noRetryAfterCancellation(operationId)
sideEffectsForPayment(transactionRef) <= 1
allRetriesPreserveLogicalOperationIdentity()
serviceDoesNotRetryEntireWorkflowIfOnlySearchFailed()
```

These lines are **test pseudocode**, not an existing framework API.

## 38. Review Checklist Before Enabling Retries at a New Layer

- [ ] Drawn the call graph covering client, SDK, proxy, gateway, service, queue, and downstream?
- [ ] Identified every layer that already retries by default?
- [ ] Distinguished `maxAttempts` vs. `maxRetries` in every library?
- [ ] Designated the retry owner for each route/failure mode?
- [ ] Calculated worst-case multiplicative amplification at every dependency?
- [ ] Accounted for fan-out, cache hits/misses, and duplicate work on full-workflow retries?
- [ ] Defined max attempts, overall deadline, and per-attempt timeout?
- [ ] Designed backoff+jitter and `Retry-After` handling?
- [ ] Added retry budgets, concurrency limits, and circuit breakers?
- [ ] Separated terminal errors from transient errors?
- [ ] Verified HTTP methods and idempotency contracts?
- [ ] For POST/PATCH, ensured stable keys/references, fingerprints, TTL, and reconciliation?
- [ ] For body streams, ensured byte/semantic replayability?
- [ ] Implemented cancellation propagation and stopping new attempts?
- [ ] Instrumented per-hop attempt telemetry?
- [ ] Run fault-injection tests in a safe environment?
- [ ] Verified load decreases when dependencies fail rather than surging?
- [ ] Prepared a rollback plan for retry config if amplification spikes?

This checklist helps during code reviews and gateway operations. It **does not replace API documentation or load testing** for a specific product.

## 39. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Each layer retries up to 3 so total is 3." | When nested, deep layers can see 27 calls |
| "Retrying at three independent layers boosts reliability." | Can amplify load, hurting the backend further |
| "GET is idempotent so retrying is free." | Every attempt consumes CPU, network, DB, and quotas |
| "`503` permits retrying any POST." | Writes may have committed; verify safety |
| "Gateways know all origin business effects." | Usually no; they lack full context |
| "Idempotency-Key eliminates all amplification." | Deduplicates effects, not duplicate request traffic |
| "Identical JSON means identical logical operation." | Two independent intents can share payloads |
| "Retry budget equals maxAttempts." | Budgets cap retries across an entire service/request group |
| "Backoff without jitter is enough." | Clients can still retry in sync |
| "Jitter allows ignoring Retry-After." | Never retry ahead of server hints where applicable |
| "Giving every hop the full deadline is safe." | Keeps work running after the caller timed out |
| "Client cancel means server rollback." | No automatic rollback guarantee |
| "OPEN circuit breakers can still be retried to check health." | Only policy-authorized probes should run |
| "Infinite queues absorb all overload." | Only inflates backlog/latency and wastes resources |
| "Hedging isn't retrying so it adds no load." | Hedging also multiplies in-flight calls |
| "HTTP/2 reset always means unprocessed." | Only specific protocol signals carry that semantics |
| "`202` means POST submit must retry until job finishes." | Usually poll job status |
| "Logging only final status is enough." | Per-hop attempt counts and business effects are needed |
| "Measuring average latency suffices." | p95/p99, concurrency, and retry storms can stay hidden |
| "Layers nearest the dependency should always retry." | During overload, failing fast may be right |
| "Adding per-retry timeouts creates an overall deadline." | A single shared deadline across the whole operation is needed |
| "Gateways can retry POST with any body stream." | Bodies can be non-replayable |
| "Trimming Retry-After down to deadline is safe." | Stop instead of retrying before server guidance |
| "Zero duplicate orders means no retry problem." | Traffic may still be amplifying massively |
| "`429` should retry fast to grab quota." | Slow down and respect quota scope |

## 40. Self-Check Questions and Exercises

**Q1.** Client, gateway, and service each allow up to 3 attempts. In a nested retry model, what is the maximum call count hitting the final dependency?

**Q2.** From Q1, what is the maximum total requests across all three hops? Why does that differ from calls to the final dependency?

**Q3.** If a service fans out to 4 dependencies, up to 3 attempts per branch, with zero upper-layer retries, what is the maximum downstream calls?

**Q4.** Why can an early-succeeding request show far fewer attempts than the multiplicative ceiling?

**Q5.** Why can gateway retries cause repeated calls to **healthy** dependencies?

**Q6.** Distinguish traffic amplification from effect amplification.

**Q7.** Does `Idempotency-Key` eliminate all retry load on gateways/databases?

**Q8.** Why does `504 Gateway Timeout` not prove upstream failed to commit?

**Q9.** A `GET` fails with `503`; both service and gateway retry. Pick two ways to curb amplification.

**Q10.** Why propagate deadlines from callers down to internal services instead of giving every layer its own 8 seconds?

**Q11.** When a backend is overloaded, why can immediate retries worsen errors?

**Q12.** What wait does `Retry-After: 10` specify? If 3 seconds of deadline remain, what should happen?

**Q13.** How do backoff+jitter and retry budgets solve two different aspects of the problem?

**Q14.** Should an OPEN circuit breaker let every retry through?

**Q15.** A payment POST times out and the app resends the same body with a new key. What is the risk?

**Q16.** Can the exact same idempotency key always be copied verbatim to every downstream service? Why inspect scope/contracts?

**Q17.** An upload uses a read-once stream. What technical bug can gateway retries cause?

**Q18.** How does a hedged GET differ from a post-error retry, and why does it need a budget?

**Q19.** Why do unbounded queues fail to solve overload?

**Q20.** If 1,000 initial requests each retry twice, how many extra retries are created at that layer before counting gateway/service retries?

**Q21.** Name three metrics exposing that errors are being masked by retries rather than the system truly being healthy.

**Q22.** Why might a service need concurrency limits **even after** capping retry attempts?

**Q23.** List five stop reasons that should appear in telemetry.

**Q24.** Outline four fault-injection steps to verify a post-commit timeout never duplicates payment effects.

### Suggested Answers

1. **27 calls** in the nested worst case `3×3×3`.
2. **39 calls** across the three hops: `3+9+27`; 27 is only the deepest hop.
3. **12 calls**: `4 branches × 3 attempts` for one service request.
4. Because the server can succeed on attempt 1, hit terminal errors, exhaust deadlines, or get blocked by breakers/budgets.
5. Full-handler retries re-invoke already-completed branches; either retry the failing dependency specifically or turn off gateway retries for that failure mode.
6. Traffic is extra requests/calls; effect is duplicated business outcomes, such as double charging.
7. No. Duplicates still consume network, auth, lookups, locks, CPU, and quotas.
8. The gateway knows only that upstream failed to reply on time; upstream may have processed it and lost the response.
9. Designate one retry owner; cap one layer to 1 attempt, combine deadlines/budgets, and retry only the safe dependency if appropriate.
10. Prevents lower layers from generating retries after the caller timed out and avoids cumulative time blowups.
11. Extra attempts occupy worker/connection/DB capacity, lengthening queues and increasing timeouts.
12. **10 seconds**; never retry early to fit a 3-second deadline—stop/reconcile per contract.
13. Backoff+jitter disperse timing; budgets cap total extra retry volume.
14. No. Only policy-permitted probes in appropriate states may pass.
15. A new key can be treated as an independent payment, causing a double charge.
16. Not by default. Downstream services have their own scopes/formats/TTLs; derive or store stable keys/references per contract.
17. Subsequent attempts may send EOF/truncated or differing bodies; never treat them as valid replays automatically.
18. Hedging sends parallel requests before attempt 1 finishes; it also multiplies load and in-flight calls.
19. Arrival rate still exceeds service rate; backlogs and timeouts grow, requiring bounded queues and admission control.
20. **2,000 extra retries** at that layer (3,000 total attempts if all exhaust limits).
21. Examples: low first-attempt success rate, high retries/operation, high final success alongside rising p99 latency and origin load.
22. Slow attempts hold connections/threads long; high in-flight counts can exhaust resources even with low per-operation retries.
23. Examples: `SUCCESS`, `TERMINAL`, `DEADLINE`, `RETRY_BUDGET_EXHAUSTED`, `CANCELLED`, `UNSAFE_RETRY`, `NON_REPLAYABLE`.
24. Have a mock payment commit; drop the response post-commit; trigger gateway/client retry paths; count charges by transaction reference verifying zero duplicates while checking reconciliation state.

## Remember

- **Retry amplification happens when multiple layers nest retries.** With three layers of three attempts each, one intent can trigger **27 calls** at the final dependency.
- **Count calls per hop and across fan-out**; never confuse client-visible attempt counts with true load hitting origin/downstream.
- **Choose a clear retry owner per endpoint/failure mode**, avoiding uncoordinated full-workflow retries across client, gateway, and service simultaneously.
- **Max attempts are necessary yet insufficient.** Overall deadlines, retry budgets, concurrency limits, backoff+jitter, `Retry-After`, and circuit breakers protect the system together.
- **Timeouts/`502`/`503`/`504` never prove a POST went unprocessed.** Idempotency and outcome reconciliation govern whether resending is allowed.
- **`Idempotency-Key` protects business effects**, yet duplicate requests still incur cost. Servers and gateways need dedicated traffic regulation.
- **Retrying a specific dependency reduces wasted work**, yet under overload **failing fast** and throttling concurrency can be the safer choice.
- **Propagate deadlines/cancellations** so work and retries do not outlive callers; never equate client cancellation with business rollback.
- **Instrument every layer** with operation IDs, attempt IDs, trace spans, stop reasons, and business references to spot real amplification.
- **Test failures at exact boundaries:** sustained `503`, `429 Retry-After`, post-commit timeouts, fan-out, exhausted budgets, and dual-layer retries.

Before enabling retries on any HTTP client, proxy, or service, ask: **"Which layer already retries this error? How many downstream calls will one attempt here trigger? Who enforces the deadline and budget? And is that request truly safe to repeat?"**. Answering these four questions enables recovering from transport faults **without manufacturing a retry-driven outage**.
