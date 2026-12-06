# Propagating Deadline Context Across Services Under a System Contract

A user calls `GET /checkout/quote` expecting a result within **3 seconds**. The API Gateway forwards the request to Pricing, Pricing calls Inventory, and Inventory waits on another service. Every service configures its own `timeout=3s`. Across multiple hops or retries, total latency can far exceed 3 seconds even though no individual component "violated its local timeout." Worse, the gateway has already stopped waiting while Inventory keeps computing, holding DB connections and burning CPU for a result nobody is listening for anymore.

To solve this, the system needs a **deadline context propagation contract**: each hop must know the **remaining time of the overall operation**, bound its own work, and pass a **non-increasing** budget downstream. This must be explicitly defined in API/gateway/service contracts; **standard HTTP does not automatically propagate a business deadline across services**.

This lesson belongs to the **Timeouts and Errors** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We connect URLs, methods, statuses, headers, bodies, HTTP versions, connections, gateways, retries, and timeouts to design multi-hop deadlines. It includes formulas, timelines, sample HTTP messages, Java 17 HttpClient/HttpServer, JavaScript Fetch, `curl`, security rules, tracing, and self-check exercises.

## 1. Timeout and Deadline Are Two Different Quantities

A **timeout** is a **duration** a component allows for a phase or call; a **deadline** is the **cutoff point at which an operation ends**.

| Concept | Example | Explanation |
|---|---|---|
| Connect timeout | 500 ms | Limits establishing a new connection |
| Per-request timeout | 2 s | Limits one HTTP call per library API |
| Read idle timeout | 5 s between two reads | Limits lack of progress, **not necessarily total deadline** |
| Overall operation budget | 3 s | Total time permitted to deliver a result for one operation |
| Absolute deadline | `2026-11-29T10:00:03Z` | Wall-clock instant corresponding to total budget expiration |
| Remaining budget | 1,450 ms | Time **still left right when measured** |
| Cancellation request | "Stop waiting / cancel requested" | A control signal; **does not prove side effects rolled back** |

### Two Ways to Represent a Deadline

**Absolute timestamp form:**

\[
D = t_{\mathrm{start}} + B
\]

Where `B` is the overall operation budget and `D` is the expected expiration instant.

**Remaining budget form:**

\[
R(t) = \max(0,\ B - E(t))
\]

Where `E(t)` is elapsed time measured **from the start of the same operation**, including network, queuing, processing, and retries performed if the contract is end-to-end.

Never reset `B=3000ms` upon entering a new service. A downstream call may receive only **a portion of `R`**.

## 2. Without Deadline Propagation: Every Hop Re-Grants Time

This architecture easily breaks SLOs:

```text
Browser deadline = 3s
    │
    ▼
Gateway ── timeout to Pricing = 3s
                         │
                         ▼
Pricing ── timeout to Inventory = 3s
                                  │
                                  ▼
Inventory ── DB timeout = 3s
```

What can happen:

```text
t=0.0s   Browser sends GET /checkout/quote
t=0.5s   Gateway finally forwards to Pricing
t=1.4s   Pricing finally calls Inventory
t=2.7s   Inventory starts DB query
t=3.0s   Browser deadline expires, stops waiting
t=4.1s   Inventory still runs because DB timeout started at t=2.7s
t=4.8s   Pricing/gateway may still process or hit write failure
```

A 3-second timeout **measured fresh at each hop** does not produce a 3-second overall deadline. Consequences:

- Users already gave up while the backend keeps burning CPU/DB/connections.
- Thread/connection pools stay occupied too long during overload.
- Multi-layer retries multiply calls, worsening tail latency and incidents.
- Services observe different `HttpTimeoutException`, `Broken pipe`, and `502`/`504` failures, obscuring the root cause.
- HTTP responses can truncate after status is sent; caller abort does not guarantee the server stopped.

### Right Goal

**One logical operation has one overall budget.** Every hop must follow:

```text
Receive request
  → verify auth + determine valid deadline
  → measure remaining time at decision point
  → if insufficient budget: reject/finish early per contract
  → if sufficient: apply local timeout <= remaining with margin
  → pass only reduced budget downstream
  → log trace and actual outcome
```

Deadline propagation reduces wasted work; it **does not guarantee every service stops instantaneously**, nor does it replace transaction rollbacks or idempotency.

## 3. Cross-Service Timeline: Budget Can Only Shrink

Suppose the gateway establishes an **overall budget of 3,000 ms** on receiving the request; milestones in the same example:

| Event | Elapsed from gateway | Ideal remaining budget |
|---|---:|---:|
| Gateway receives request | 0 ms | 3,000 ms |
| Auth/routing complete | 180 ms | 2,820 ms |
| Reaches Pricing via network/queue | 300 ms | 2,700 ms |
| Pricing local computation | 650 ms | 2,350 ms |
| Pricing begins calling Inventory | 720 ms | 2,280 ms |
| Inventory receives request | 850 ms | 2,150 ms |
| Inventory starts DB query | 1,100 ms | 1,900 ms |
| DB returns result | 1,750 ms | 1,250 ms |
| Pricing aggregates and builds response | 2,200 ms | 800 ms |
| Gateway finishes sending response | 2,400 ms | 600 ms |

These illustrative numbers assume milestones can be viewed on a common timeline. In reality **you cannot subtract machine A's `System.nanoTime()` directly from machine B's `System.nanoTime()`**. Each process measures elapsed time with its own monotonic clock; cross-machine spans and timestamps must be correlated accounting for clock skew.

For each downstream call, the shared deadline must still leave room for **serialization, return network transit, parsing, and final response**. If `R=350ms` while the caller needs 200ms to assemble the reply, launching a 350ms downstream call may be the wrong choice.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Pricing
    participant I as Inventory
    participant D as Database
    C->>G: GET /checkout/quote (budget <=3000ms)
    Note over G: Lock budget and measure elapsed
    G->>P: GET /price (remaining <=2820ms)
    Note over P: Subtract Pricing queue/compute
    P->>I: GET /stock (remaining <=2280ms)
    Note over I: Check budget before DB
    I->>D: Query (timeout <= remaining - margin)
    D-->>I: Stock
    I-->>P: HTTP 200
    P-->>G: HTTP 200
    G-->>C: HTTP 200 + complete response
```

## 4. Deadline Contracts in HTTP: **Custom Headers** Are Not Automatically Standard

HTTP has headers and statuses related to time, yet **no universal HTTP request header forces every HTTP client/gateway/backend to obey an "overall deadline" automatically**. An organization can define an internal header:

```http
GET /inventory/items/SKU-42 HTTP/1.1
Host: inventory.internal.example
Accept: application/json
X-Operation-Remaining-Ms: 2150
Traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
```

**`X-Operation-Remaining-Ms` is a hypothetical system-contract header in this lesson**, not a standard header defined by RFC 9110. Its name, units, format, and trust boundaries must be specified in API documentation. This example uses **non-negative integer milliseconds**, trusted only after **a trusted gateway/service** normalizes it.

### Minimum Contract Rules to Define

| Rule | Questions to answer |
|---|---|
| Name/unit/format | Which header, integer ms, min/max, are decimals allowed? |
| Trusted source | Can browsers propose a budget, or does the gateway enforce its own policy? |
| Missing/invalid | Use default, reject, or treat as unbounded? |
| Zero/expired value | Return early, cancel work, or fall back? |
| Per-hop cap | How may a service cap its local timeout below the incoming budget? |
| Propagation | When is remaining recalculated? Who subtracts elapsed and margin? |
| Clock model | Relative budget, absolute deadline, or both? |
| Retries/redirects/fan-out | Share one overall budget, or does each attempt get a fresh one? |
| Telemetry | How do headers enter traces/logs without leaking data? |
| Streaming/async | Does the deadline include body transfer, parsing, queuing, and background work? |

### Do Not Confuse with Other Headers

- **`traceparent`** from **W3C Trace Context** carries **tracing** context, **not an overall deadline**.
- OpenTelemetry **`baggage`** can carry app-chosen metadata, yet does not enforce deadlines automatically; avoid stuffing secrets or untrusted policies into it.
- **`Retry-After`** indicates suggested retry wait in certain HTTP contexts and contracts; **it is not an operation completion deadline**.
- **`Keep-Alive: timeout=...`** (if used by a stack) relates to connection idle/persistence, **not business request deadlines**.
- **`Prefer: wait=5`** is described in RFC 7240 as a preference; it **does not automatically become a cross-service overall deadline**.
- **`grpc-timeout`** has a specialized format in **gRPC over HTTP/2**. It is not automatically a generic header for all HTTP/REST APIs. gRPC also has runtime/config-driven deadline propagation; verify contracts on every hop.

## 5. Relative Remaining Budget vs. Absolute Deadline: Pros and Cons

Two common models:

### A. Relative Budget: Sending `remainingMs`

```http
X-Operation-Remaining-Ms: 2150
```

Pros:

- No need to share `System.nanoTime` origins across machines.
- A service can use its **own monotonic clock** to subtract elapsed time since receiving the header.
- Easy to clamp against local policies.

Cons:

- Time the **request spends in flight on the network** is not automatically subtracted from the sent header value.
- A service only sees what remained **when upstream serialized the request**, and cannot accurately measure one-way transit without extra clock/latency models.
- If a service blindly copies the value across hops without subtracting consumed time, budget is silently re-granted.
- Rounding, queuing, and proxy buffering introduce drift; use margins and local hard caps.

### B. Absolute Deadline: Sending UTC Timestamp

```http
X-Operation-Deadline-At: 2026-11-29T10:00:03.000Z
```

Pros:

- The origin cutoff stays identical across hops, **never reset** by accidentally re-writing a duration.
- Network transit time naturally counts toward "deadline approaching" on the receiver's UTC clock.
- Easy to correlate in logs when clock sync is reasonably tight.

Cons:

- Machine A and B can have clock skew; a server fast/slow by a few seconds may think the deadline already passed or still has plenty left.
- Do not use wall clocks for internal elapsed intervals when monotonic clocks are available.
- Format/timezone parsing bugs cause severe errors; "local time" without timezone is ambiguous.

### C. Combining Under a Contract with Trust Boundaries

Some architectures carry both a **deadline timestamp** for consistency and **`remainingMs`** for local timeouts. When both appear, define reconciliation — e.g., pick the **tighter limit after accounting for clock skew and clamp policy**, then initialize a local monotonic deadline. Never lazily treat both as equal and pick the longer one.

**No multi-machine deadline propagation scheme eliminates network latency and clock skew via a header alone.** Design margins, local caps, and boundary tests. With well-synchronized UTC clocks, absolute deadlines work well; with relative budgets, measure elapsed accurately at each hop and keep safety margins.

## 6. Monotonic Clocks Inside a Process; Wall Clocks to Express Instants

In Java:

```java
long startedNanos = System.nanoTime();

// ... execute part of operation within the same process ...

long elapsedNanos = System.nanoTime() - startedNanos;
```

`System.nanoTime()` is suited for measuring duration **between two calls in the same process**. Its raw value **is not UTC time** and must never be put into an HTTP header sent to another machine as a comparable timestamp.

To represent a UTC instant:

```java
import java.time.Instant;
import java.time.Duration;

Instant deadlineAt = Instant.now().plus(
    Duration.ofSeconds(3)
);
String wireValue = deadlineAt.toString();
```

`Instant.now()` relies on the wall clock, subject to NTP sync and system clock adjustments. It suits describing **calendar instants**, whereas elapsed budgets inside handlers should be tracked with a monotonic clock.

### Errors from Clock Skew

```text
Gateway clock:    10:00:00.000
Inventory clock:  10:00:01.200  (1.2s ahead)

Gateway sends deadlineAt=10:00:03.000
Inventory immediately sees ~1.8s left instead of ~3s
```

If skewed the opposite way, Inventory can **think more time remains** and keep working past the caller's real deadline. Therefore, absolute-deadline contracts require clock-skew bounds, local maximums, and fail-safe policies.

**Do not compensate for skew by arbitrarily adding a few seconds at every hop.** Adding buffer at each hop blows past the overall deadline. Where precision matters, rely on clock sync, measurement, sensible margins, and tighter local caps.

## 7. Formula for Choosing a Local Timeout at Each Hop

Suppose:

- `R`: valid remaining budget when starting a step;
- `C`: local cap for that step (service policy);
- `M`: safety margin for response assembly, network, and post-call work;
- `Q`: known or reserved resource/queue overhead.

An illustrative rule:

\[
T_{\mathrm{call}} =
\max\!\big(0,\ \min(R,C) - M - Q\big)
\]

**If `T_call ≤ 0`, do not launch a new downstream call**; handle per contract (fallback, early rejection, or async workflow).

Example:

```text
Incoming remaining      R = 1250 ms
Local downstream cap    C = 1000 ms
Response margin         M = 150 ms
Queue allowance         Q = 100 ms
----------------------------------
Downstream timeout      T =  750 ms
```

In practice, do not subtract `Q` twice if queue time was already spent and reflected in `R` when re-measured. `Q` here represents **unspent reserved overhead**. Recompute `R` **right before calling downstream**, rather than reusing a measurement taken when the request first entered the gateway.

### One Key Operation: Strictly Non-Increasing

```text
Parent incoming budget: 1250ms
→ spent 250ms before forwarding
→ local monotonic remaining: ~1000ms
→ reserve 150ms for response path
→ propagated child budget <=850ms
```

If the child returns after 700 ms, the parent has about 150 ms left in that plan. Never set `childTimeout=1250ms` just because the inbound header read 1250 at handler entry.

### Budget by Phase

A request can involve phases:

```text
DNS/connect/TLS
→ send request headers/body
→ wait for response headers
→ read response body
→ decode content coding
→ parse/validate JSON
→ aggregate results
→ send response to caller
```

If an API only bounds **response headers** and then the body stream drags on, the overall operation can still exceed its deadline. The deadline contract must specify the **completion boundary**: headers received, full body received, parsing done, or business commit. For tasks returning complete JSON, include **body reading and parsing** inside the workflow budget, even if an HTTP library only automatically bounds part of the lifecycle.

## 8. Edge/Gateway Establishes the Trusted Contract

A browser or external client may send:

```http
GET /checkout/quote HTTP/1.1
Host: api.example.test
X-Operation-Remaining-Ms: 3600000
```

**Never trust 3,600,000 ms (1 hour) and forward it to the backend.** If clients can dictate arbitrarily long deadlines, attackers can pin threads, connections, and quotas, creating resource exhaustion risks.

The gateway should:

1. **Authenticate/authorize** the caller and identify operation type.
2. **Strip/overwrite internal deadline headers** sent by external clients to prevent spoofing.
3. If the product lets callers suggest a timeout, parse it from a **separate public header** per contract.
4. Clamp within **min/max bounds per service, route, tenant, or tier**.
5. Start the operation deadline with a monotonic timer at the edge.
6. Recalculate remaining time at each hop from elapsed consumption; propagate only over **trusted internal channels** (TLS/mTLS and appropriate policy).
7. Enforce local hard caps even if upstream headers are corrupt or tampered with.
8. Log request ID/trace ID and deadline policy version cleanly.

Example contract:

```text
Route: GET /checkout/quote
Default overall budget: 3000ms
Min requested budget: 100ms
Max allowed overall budget: 5000ms
Client hint header: X-Client-Preferred-Timeout-Ms
Internal hop header: X-Operation-Remaining-Ms
Downstream local max: service-specific
Invalid/untrusted internal header from Internet: strip and replace
```

Names and numbers here are a **custom-designed contract**, not mandatory HTTP standards. In service meshes, sidecar proxies may enforce independent request timeouts; the contract must align with mesh/ingress config.

## 9. Missing, Invalid, or Expired Deadlines: Contract-Defined Responses

| Situation | Suggested safe action |
|---|---|
| Missing internal header at ingress | Gateway assigns route default budget |
| Missing header at trusted downstream | Fall back to local hard cap; log contract violation if expected |
| Non-integer value | Reject/ignore per policy; never arbitrarily parse as 0 or infinity |
| Negative/overflow/huge value | Reject or clamp per contract; never grant extra time |
| Value `0` or already expired | Do not open new downstream calls; return semantically suitable response/fallback |
| Value smaller than time needed to read body/validate | Return early or go async, do not wait past expiry |
| Absolute deadline already past per local clock | Apply skew policy and hard cap; never add budget on your own |
| Conflicting relative/absolute headers | Follow documented precedence/fail-safe; never pick the larger one for convenience |
| Propagating to a deadline-unaware system | Local timer still caps caller wait; downstream may keep running, needing cancellation/recovery |

### Which HTTP Status Means "Out of Budget"?

**There is no single standard HTTP status for all application-level deadline-exceeded cases.** Depending on whether the service is a client, origin, or gateway and whether response headers were sent:

- **`504 Gateway Timeout`:** appropriate when a **gateway/proxy did not receive a timely upstream response**; should not be emitted by every origin service running out of local CPU budget.
- **`408 Request Timeout`:** server **did not receive a complete request message** in time, not for arbitrary business processing timeouts.
- **`503 Service Unavailable`:** usable when a service is unavailable/overloaded per contract, though not the default for every deadline expiry.
- **`429 Too Many Requests`:** when caller exceeds rate/quota.
- **`500 Internal Server Error`** or a **dedicated problem code** per contract can appear for internal processing failures; avoid turning statuses into guesswork.
- If the **client timed out before receiving a response**, there may be **no HTTP status** to read.
- If **`200`** was already sent and the body truncated, **you cannot retroactively switch the sent status to `504`**.

An API can return **RFC 9457 Problem Details** when it can still send a clear error body. `type`/`title`/`status`/`detail` should describe the failure without leaking internals.

## 10. `traceparent`, Correlation IDs, and Deadline Context Are Not the Same

Example internal request:

```http
GET /pricing?sku=SKU-42 HTTP/1.1
Host: pricing.internal.example
Traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
X-Operation-Remaining-Ms: 1830
X-Operation-Id: quote-874
Accept: application/json
```

The three values serve different purposes:

| Field | Purpose |
|---|---|
| `traceparent` | Carries trace identity/span context for distributed observability |
| `X-Operation-Remaining-Ms` | Carries **time budget** per internal contract |
| `X-Operation-Id` | Links attempts/steps of a single logical operation |

**Tracing does not enforce timeouts.** Having `traceparent` does not make HTTP clients, DB drivers, and workers stop on time. A deadline takes effect only when each hop **reads, validates, propagates, and enforces** it.

Nor should you stuff deadline policy into baggage expecting every downstream to understand it automatically. Baggage propagates widely, can leak sensitive data if misused, and carries no built-in timeout enforcement semantics.

## 11. Deadlines and HTTP Caching, Redirects, and Content Negotiation

### Cache Hits Can Return Fast, Yet Still Require Contract Checks

A `GET` can serve data from a valid cache without calling origin. That lowers elapsed time and spares downstream budget. Still, caches must respect `Cache-Control`/`Vary`, validation, and data authorization; do not skip client-side deadlines for parsing/response handling.

### Conditional GET Saves Data Transfer

```http
GET /catalog/items/SKU-42 HTTP/1.1
If-None-Match: "v12"
Accept: application/json
```

If the representation is unchanged, `304 Not Modified` carries no new body. This saves transfer time, yet does not mean deadlines stop applying: the client must still receive the response on time and use the valid cached representation.

### Redirects Consume Budget

If a client is configured to follow redirects automatically:

```text
GET /catalog → 302 Location: /v2/catalog
GET /v2/catalog → 307 Location: /region/catalog
GET /region/catalog → 200
```

All three HTTP exchanges **belong to one user operation** if the contract sets an overall operation deadline. Never grant a fresh `timeout=3s` on each redirect and claim a 3-second total. Also cap redirect count, protect tokens when switching origins, and respect method changes for `301`/`302`/`303`/`307`/`308`.

### Content Negotiation and Body Downloads

`Accept`/`Accept-Encoding` can cause the server to pick different representations. A small gzipped response on the wire can still take CPU/time to decompress, parse JSON, or validate schema. If the operation deadline covers **usable data**, count those steps too, not merely header arrival time.

## 12. Retries: Every Attempt Must Use **Remaining Budget**

Retries help overcome transient errors, yet if each attempt gets a full timeout again, the caller can hold work far too long.

```text
Overall budget: 3000ms

Attempt 1:
  connect + wait = 1400ms → timeout/503 error

Backoff:
  250ms

Remaining per overall deadline:
  ~1350ms

Attempt 2:
  max timeout <=1350ms minus response margin
  MUST NOT be re-granted 3000ms
```

If the second attempt takes 1,000 ms, only ~350 ms remains for parsing/responding or returning a fallback. There is no "free budget" for another retry.

### Budget Includes Backoff

\[
B \geq \sum_i T_{\mathrm{attempt}_i}
+ \sum_i T_{\mathrm{backoff}_i}
+ T_{\mathrm{other\ work}}
\]

This describes **budget allocation limits**, not a promise every attempt runs until full timeout. Any attempt can succeed or fail early.

If upstream sends `Retry-After: 2` while **remaining budget is only 600 ms**, a synchronous call usually should not sleep 2 seconds and invent a new deadline. Return an unready error, fallback, or switch to an async job per contract.

### Idempotency and Request Replayability

**Having remaining time does not mean retrying is allowed.** Per HTTP semantics:

- `GET` and `HEAD` are semantically safe/idempotent;
- `PUT` and `DELETE` have idempotent intended effects, yet still require checking contracts, preconditions, and side effects;
- `POST`/`PATCH` are not guaranteed idempotent just because the same body is resent.

A timed-out `POST /payments` may already have committed. Before retrying, you need a **server-enforced idempotency key** or reconciliation by operation ID. Deadline propagation **does not prevent duplicate side effects**; it only bounds how much time attempts consume.

### Multi-Layer Retry Amplification

```text
Client retries 3 times
Gateway retries upstream 2 times
Service A retries DB 3 times

Worst-case total can reach:
3 × 2 × 3 = 18 DB attempts for one intent
```

Choose a **retry-owning layer**, cap quotas, and keep **one overall budget** across attempts. Beyond backoff/jitter, use circuit breakers and concurrency limits to protect struggling downstreams.

## 13. Fan-Out: One Parent Deadline Across Parallel Branches

An aggregating API:

```text
                  ┌── Pricing
GET /product ─────┼── Inventory
                  └── Recommendations
```

When three calls run in **parallel**, the total deadline is not their **summed duration**; it is governed by the slowest branch on the critical path.

Suppose the parent has `1,000ms` left after parsing input and reserves 150 ms for response assembly and return transit:

```text
Parent remaining: 1000ms
Response margin:  150ms
------------------------
Child budget <=   850ms

Pricing call:          cap 500ms
Inventory call:        cap 700ms
Recommendations call:  cap 800ms
```

All branches are **bounded by the parent deadline**. Never multiply `850ms` by 3 because there are three branches: parallel execution differs from sequential execution.

### Handling Partial Results per Contract

If Recommendations is slow while Pricing and Inventory already returned, the parent can:

- Return `200` without recommendations, **only if the response contract explicitly permits graceful degradation**;
- Return a documented error if Recommendations is mandatory data;
- Switch to `202 Accepted` if the whole workload fits async processing;
- Serve valid cached data if freshness and security policies permit.

**Never disguise a partial response as complete success.** Fields like `missing`, `partial`, `sourceStatus`, or quality metadata must be agreed with consumers to prevent misunderstandings.

### Hedged Requests

Some systems send a backup request to another replica to reduce tail latency. Hedging increases attempt count and load, so:

1. Apply only to semantically suitable operations, typically **idempotent reads**.
2. Both branches share the **same parent deadline**, never re-granting `B`.
3. Cancel the losing branch when possible, keeping in mind **cancellation is best effort**.
4. Cap hedge frequency and quotas; never hedge indiscriminately when downstream is already overloaded.

For side-effecting `POST`s, blind hedging can cause duplicate execution.

## 14. Queues and Thread Pools: Budget Burns Even Before Handlers Run

A request enters the gateway and waits in a thread pool for 1,000 ms before the handler starts. If the handler reads `X-Operation-Remaining-Ms: 2500` and forwards 2,500 ms downstream untouched, it **forgot 1,000 ms already elapsed**.

### Queue Time Must Be Counted

```text
t=0ms    Service receives request with budget 2500ms
t=100ms  Enqueued
t=1200ms Worker/handler starts running
t=1300ms Starts DB call

True remaining (ignoring in-flight skew):
  <= 2500 - 1300 = 1200ms

Not 2500ms.
```

**Initialize the local monotonic deadline right at ingress** (or right before enqueuing), attach the **internal context** to the queued task, and re-check it when a worker claims the task.

Storing only an integer remaining value at enqueue time without a local monotonic anchor lets the handler re-grant spent time. A smart scheduler can prioritize or drop already-expired work **before acquiring expensive resources**.

### Bounded Queues and Admission Control

If a request has 200 ms left while estimated queue wait is ~2,000 ms, enqueuing it is usually futile and delays other requests. Consider:

- Queue depth and expected queue delay;
- Remaining time budget;
- Per-tenant capacity;
- Request cost and priority per policy;
- Circuit breakers/overload protection.

When unable to serve, return an **appropriate contract status** if a reply is still possible; `503` or `429` suit unavailability or quota rejection. Never return `408` merely because a handler sat in an internal queue too long.

## 15. Deadline Propagation Through Async Tasks and `202 Accepted`

For multi-minute work, forcing a **3-second HTTP request deadline** onto the entire job is wrong if the product expects the job to continue after the caller leaves.

```text
POST /report-jobs
  ├─ HTTP submit deadline: 3s
  ├─ Persist job/intent
  └─ HTTP 202 Accepted + jobId

Worker execution:
  ├─ Job execution deadline: 5 minutes
  ├─ Queue wait/lease policy
  └─ Durable operation state

GET /report-jobs/{id}
  └─ Status request deadline: 2s, pollable multiple times
```

**The HTTP submit deadline and the job execution deadline are two separate contracts.** If the server **durably persisted the job** and `202` was lost, a client timeout does not delete the job. You need a stable operation key/idempotency and status lookup.

### When Is "Splitting" Deadlines Valid?

When the API explicitly states it **accepts a job to run independently of the caller** (`202` + job status), the worker may hold a new budget defined by the **job business contract**. This is **not bypassing** the 3-second deadline: it is **a distinct operation with an explicitly accepted separate lifecycle**.

Conversely, for synchronous requests meant to return JSON under 3 seconds, never quietly offload work into a 5-minute background task with no status, ownership, or cleanup; that causes unexpected side effects.

### Cancellation and Commits

Caller HTTP abort, `AbortController.abort()`, or Java `future.cancel(true)` does not guarantee the backend stopped. A committed payment cannot be rolled back merely because the response was cancelled before reaching the client. Deadline propagation **helps ask services to stop pointless work**, while transactions/PSPs/emails/queues still need their own **idempotency, `UNKNOWN` state, and reconciliation**.

## 16. Java 17: A `DeadlineBudget` Class Using a Monotonic Clock

The example below illustrates a class that creates a **pre-clamped** local budget, computes remaining time via `System.nanoTime()`, and never re-grants time on downstream calls.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class DeadlineBudget {
    private final long startNanos;
    private final long totalNanos;

    public DeadlineBudget(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException(
                "Budget must be positive"
            );
        }

        // Contract: duration already clamped small (e.g., <=5s).
        this.totalNanos = budget.toNanos();
        this.startNanos = System.nanoTime();
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startNanos;
        return Math.max(0L, totalNanos - elapsed);
    }

    public long remainingMillisFloor() {
        return TimeUnit.NANOSECONDS.toMillis(
            remainingNanos()
        );
    }

    public boolean expired() {
        return remainingNanos() <= 0L;
    }

    public Duration childBudget(
            Duration localCap,
            Duration responseMargin) {

        long available = remainingNanos();
        long capped = Math.min(
            available, localCap.toNanos()
        );
        long afterMargin =
            capped - responseMargin.toNanos();

        if (afterMargin <= 0L) {
            throw new IllegalStateException(
                "Insufficient deadline budget"
            );
        }
        return Duration.ofNanos(afterMargin);
    }
}
```

### Rules for This Class

- `DeadlineBudget` is **strictly for one JVM/process**. Never serialize `startNanos` to another machine.
- `Duration.toNanos()` can overflow on huge durations. This example assumes **inputs were already clamped**; production code must validate before constructing a budget.
- `childBudget` is a **cap for one child call**, not a promise that call will finish.
- `remainingMillisFloor` rounds down to avoid **over-allocating time** when converting to integer milliseconds.
- When under 1 ms remains, it returns 0 ms, so stop and do not issue a new request.
- Pass the local budget object into queued async tasks; constructing a new `DeadlineBudget` from the original budget when the worker starts would **wrongly reset the deadline**.
- `responseMargin` reserves time per policy. If routing or network checks consume time afterward, recompute budget right before creating the HTTP request.

### Usage Example with Java HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

// Assume "budget" was created when the operation began.
DeadlineBudget budget =
    new DeadlineBudget(Duration.ofSeconds(3));

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// Some local work may already have elapsed:
performAuthenticationAndRouting();

// Recompute right before forwarding.
Duration childDuration = budget.childBudget(
    Duration.ofSeconds(2),
    Duration.ofMillis(200)
);

long outgoingMs =
    TimeUnit.NANOSECONDS.toMillis(
        childDuration.toNanos()
    );

if (outgoingMs < 1) {
    throw new IllegalStateException(
        "No deadline budget for child call"
    );
}

HttpRequest child = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://inventory.internal.example/items/SKU-42"
    ))
    .header(
        "X-Operation-Remaining-Ms",
        Long.toString(outgoingMs)
    )
    .timeout(Duration.ofMillis(outgoingMs))
    .GET()
    .build();

HttpResponse<byte[]> result = client.send(
    child,
    HttpResponse.BodyHandlers.ofByteArray()
);
```

**This snippet illustrates code inside a method with an app-defined `performAuthenticationAndRouting()`, not a standalone compilable Java file.** For large real-world requests/responses, enforce size limits or streaming instead of unbounded `ofByteArray()` loading into RAM.

### Key Points of the Java API

- `HttpRequest.Builder.timeout(Duration)` bounds **one HTTP request per library semantics**; it does not enforce deadlines on post-`send()` parsing, outer retries, or server-side jobs.
- `HttpClient.Builder.connectTimeout(Duration)` applies to new connections; reused keep-alive connections may skip the connect phase.
- `HttpTimeoutException` is a **local exception**, not HTTP `408`/`504`.
- `HttpResponse.statusCode()==504` means a real `504` response arrived, distinct from `HttpTimeoutException`.
- A timed-out/cancelled `send()` does not guarantee backend rollback; POSTs still need reconciliation/idempotency.

### Races Near the Deadline

Between computing `outgoingMs` and `client.send()` starting, a few milliseconds may pass, causing the parent to overrun slightly. Always keep **safety margins**, never designing hard nanosecond-exact deadlines across network hops.

## 17. JavaScript Fetch: Client-Side Operation Deadlines in Browsers

The browser can enforce an **overall observation/interaction deadline** with a signal per request, yet the browser **cannot command the backend to commit or roll back** via `AbortController`.

```javascript
async function loadCheckoutQuote({ userSignal } = {}) {
  const totalBudgetMs = 3000;
  const startedAt = performance.now();

  const deadlineSignal = AbortSignal.timeout(totalBudgetMs);
  const signal = AbortSignal.any([
    userSignal ?? new AbortController().signal,
    deadlineSignal
  ]);

  const response = await fetch("/api/checkout/quote", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const type = response.headers.get("Content-Type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type");
  }

  const data = await response.json();
  const elapsedMs = performance.now() - startedAt;

  // App checks elapsed time per UI contract.
  // DeadlineSignal can also abort while reading body.
  if (elapsedMs > totalBudgetMs) {
    throw new Error("Quote arrived after UI deadline");
  }

  return data;
}
```

In supporting environments, `AbortSignal.timeout()` and `AbortSignal.any()` stop Fetch/body consumption on signal abort. **They do not automatically send internal budget headers**, propagate deadlines across API Gateway → backend, or roll back committed transactions.

If the product lets clients propose a timeout, use a **documented public header**:

```http
X-Client-Preferred-Timeout-Ms: 3000
```

The gateway **must validate/clamp** it and emit the **trusted internal header**. Never let browsers write `X-Operation-Remaining-Ms` and treat it as authoritative.

### Browser Clocks Have Limits Too

`performance.now()` measures elapsed time within the same browser context; never send its values to servers as comparable timestamps. `AbortSignal.timeout` follows runtime semantics where tab suspension or main-thread scheduling can delay firing past nominal ms. Servers must always enforce their own deadlines/resource caps; client timers only assist UX and free client networking.

### Redirects and Signals

A single `fetch` with a signal can cover a redirect chain handled by Fetch per policy; however, if application code **issues multiple fetch calls** for follow-ups or retries, pass **one shared overall deadline** across calls rather than creating a fresh `AbortSignal.timeout(3000)` and pretending the total is still 3 seconds.

## 18. gRPC Deadline Propagation: A Specialized Example, **Not Every HTTP API**

gRPC defines **deadlines** in its RPC contract and the `grpc-timeout` wire header, along with client/server APIs to inspect remaining time. In properly configured runtimes, deadlines can propagate across RPCs so servers observe deadline exceeded or cancellation.

Example gRPC header:

```http
grpc-timeout: 1500m
```

In `grpc-timeout` formatting, `m` denotes **milliseconds**, so `1500m` is 1,500 ms. This is a **gRPC protocol header**, not a generic REST header understood by arbitrary HTTP servers. Important distinctions:

- An HTTP REST API **does not automatically understand `grpc-timeout`** merely because it runs on HTTP/2.
- A gRPC service calling a REST downstream still must **bridge the deadline** into the REST contract.
- A REST client calling a gRPC backend must convert a **valid remaining budget** into a gRPC deadline with local caps.
- A gRPC server may observe deadline exceeded while **committed side effects still do not auto-roll back**.
- Never assume propagation works automatically across every language/runtime/interceptor without testing.

### Trace Context Does Not Replace gRPC Deadlines

`traceparent` correlates spans; `grpc-timeout` governs gRPC deadlines; custom `X-Operation-Remaining-Ms` governs REST service contracts. All three can coexist, each with **distinct semantics**.

## 19. HTTP/1.1, HTTP/2, and HTTP/3: Deadline Contracts Do Not Depend on Framing

**Deadline semantics** are an application/gateway contract, unchanged merely because HTTP version changes.

| Protocol | Deadline-related capabilities | What not to confuse |
|---|---|---|
| HTTP/1.1 | Connections/keep-alive; Content-Length/chunked framing; proxy timeouts | Connection close ≠ business cancellation |
| HTTP/2 | Multiplexed streams; `RST_STREAM` can cancel one stream | `RST_STREAM` ≠ HTTP `504` |
| HTTP/3 | QUIC streams; `RESET_STREAM`/`STOP_SENDING` | QUIC reset ≠ gRPC/REST deadline header |
| TLS/HTTPS | Hop security; has TLS handshake timeout | TLS success ≠ complete response body |

A call can end via:

1. Real **HTTP response `200`/`503`/`504`** with status and headers.
2. **Client local exception** before a response.
3. **`200` arrived, body truncated** due to reset/timeout.
4. **Stream reset** in HTTP/2/3 carrying no new HTTP status.
5. **Job keeps running** even after caller stopped waiting.

If middleware logs `http_status`, record only the real status sent/received on that hop; never map every `TimeoutException` to `504` in client logs.

## 20. Java HttpServer Localhost: Demonstrating Budget Propagation Across Two Hops

We build a **simulated gateway and backend inside one Java 17 program**, listening strictly on `127.0.0.1`:

- `GET /edge?workMs=...&budgetMs=...`: simulates a gateway receiving a client request; **clamps requested budget**, spends a little time, computes remaining, and makes an HTTP call to the backend.
- `GET /backend?workMs=...`: simulates a **cooperative** service checking its internal budget at checkpoints.
- `GET /legacy?workMs=...`: simulates a **deadline-unaware** service that sleeps and tries to reply anyway.
- Gateway returns a **real HTTP `504`** when the upstream call hits a local `HttpTimeoutException`, because it is acting as a gateway whose upstream wait timed out.

**This is a loopback learning demo, not for production data.** Hosting multiple contexts in one process merely demonstrates budget mechanics across two HTTP exchanges; real systems run each hop on separate machines/instances with mTLS, tracing, and policies.

### Code `DeadlineGatewayDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;

public final class DeadlineGatewayDemo {
    private static final String BASE =
        "http://127.0.0.1:8098";

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    static final class Budget {
        final long startedNanos = System.nanoTime();
        final long allowedNanos;

        Budget(long milliseconds) {
            // Use only after validation/clamp: 1 <= ms <= 4000.
            this.allowedNanos = milliseconds * 1_000_000L;
        }

        long leftMs() {
            long elapsed = System.nanoTime() - startedNanos;
            return Math.max(
                0L, (allowedNanos - elapsed) / 1_000_000L
            );
        }
    }

    static long number(
            URI uri, String name, long fallback) {
        String raw = uri.getRawQuery();
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2
                    && parts[0].equals(name)) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    static void reply(
            HttpExchange x,
            int status,
            String contentType,
            String body) throws IOException {
        byte[] bytes =
            body.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set(
            "Content-Type", contentType
        );
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        x.sendResponseHeaders(status, bytes.length);
        try (var out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void handleEdge(HttpExchange x)
            throws IOException, InterruptedException {

        if (!"GET".equals(x.getRequestMethod())) {
            reply(x, 405, "text/plain", "GET required");
            return;
        }

        final long requestedMs;
        final long workMs;
        final long legacy;

        try {
            requestedMs = number(
                x.getRequestURI(), "budgetMs", 2500
            );
            workMs = number(
                x.getRequestURI(), "workMs", 500
            );
            legacy = number(
                x.getRequestURI(), "legacy", 0
            );
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid query number");
            return;
        }

        if (requestedMs <= 0
                || workMs < 0 || workMs > 4000
                || (legacy != 0 && legacy != 1)) {
            reply(x, 400, "text/plain",
                "Invalid query range");
            return;
        }

        // Edge locks budget from validated/clamped hint.
        // Ignores any inbound X-Operation-Remaining-Ms:
        // external clients do NOT own internal headers.
        long overallMs = Math.min(requestedMs, 4000);
        Budget budget = new Budget(overallMs);

        // Simulate auth/routing; this ALSO consumes budget.
        Thread.sleep(150);

        long remaining = budget.leftMs();
        long childMs = Math.min(
            1500, remaining - 300
        );

        // Reserve 300ms for response path/overhead.
        if (childMs < 1) {
            reply(x, 503, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Service Unavailable\","
                + "\"detail\":\"Insufficient operation budget\"}");
            return;
        }

        String path = legacy == 1 ? "/legacy" : "/backend";
        URI uri = URI.create(
            BASE + path + "?workMs=" + workMs
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header(
                "X-Operation-Remaining-Ms",
                Long.toString(childMs)
            )
            // Leave headroom for gateway to package reply.
            .timeout(Duration.ofMillis(
                Math.min(
                    remaining - 100, childMs + 200
                )
            ))
            .GET()
            .build();

        System.out.println(
            "Edge budget=" + overallMs
            + " remaining=" + remaining
            + " forwarded=" + childMs
        );

        try {
            HttpResponse<String> upstream = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            // Demo responses are tiny. Production must bound
            // response size and inspect Content-Type.
            int status = upstream.statusCode();
            reply(
                x,
                status,
                status == 200
                    ? "application/json"
                    : "application/problem+json",
                upstream.body()
            );

        } catch (HttpTimeoutException timeout) {
            // GATEWAY waited too long for upstream.
            // Only in this case does the demo generate HTTP 504.
            reply(x, 504, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Gateway Timeout\","
                + "\"detail\":\"Upstream exceeded local wait\"}");

        } catch (IOException networkFailure) {
            // Mapping to 502 here is the demo gateway's policy.
            reply(x, 502, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Bad Gateway\"}");
        }
    }

    static void handleDownstream(
            HttpExchange x, boolean cooperative)
            throws IOException, InterruptedException {

        if (!"GET".equals(x.getRequestMethod())) {
            reply(x, 405, "text/plain", "GET required");
            return;
        }

        final long workMs;
        try {
            workMs = number(
                x.getRequestURI(), "workMs", 500
            );
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid workMs");
            return;
        }

        if (workMs < 0 || workMs > 4000) {
            reply(x, 400, "text/plain",
                "workMs out of range");
            return;
        }

        // Valid only on localhost demo or authenticated internal
        // channel. Never trust deadlines from public callers.
        String incoming = x.getRequestHeaders()
            .getFirst("X-Operation-Remaining-Ms");

        long incomingMs;
        try {
            incomingMs = incoming == null
                ? 1000 : Long.parseLong(incoming);
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid internal budget");
            return;
        }

        if (incomingMs <= 0) {
            reply(x, 503, "application/problem+json",
                "{\"title\":\"Service Unavailable\"}");
            return;
        }

        Budget budget = new Budget(
            Math.min(incomingMs, 1500)
        );

        if (!cooperative) {
            // Legacy service ignores deadline.
            // Caller may leave while it keeps sleeping.
            Thread.sleep(workMs);
        } else {
            long worked = 0;

            while (worked < workMs) {
                long piece = Math.min(50, workMs - worked);
                Thread.sleep(piece);
                worked += piece;

                if (budget.leftMs() == 0) {
                    // 503 here is a demo API POLICY for an
                    // origin unable to finish in budget, not an HTTP rule.
                    reply(x, 503, "application/problem+json",
                        "{\"type\":\"about:blank\","
                        + "\"title\":\"Service Unavailable\","
                        + "\"detail\":\"Work budget expired\"}");
                    return;
                }
            }
        }

        reply(x, 200, "application/json",
            "{\"state\":\"DONE\","
            + "\"workMs\":" + workMs + "}");
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8098), 0
        );

        server.createContext("/edge", x -> {
            try {
                handleEdge(x);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                try {
                    reply(x, 503, "text/plain",
                        "Edge interrupted");
                } catch (IOException ignored) {
                    // Caller may already have closed connection.
                }
            } finally {
                x.close();
            }
        });

        server.createContext("/backend", x -> {
            try {
                handleDownstream(x, true);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                System.err.println(
                    "Backend response delivery failed: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.createContext("/legacy", x -> {
            try {
                handleDownstream(x, false);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                System.err.println(
                    "Legacy response delivery failed: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Demo http://127.0.0.1:8098/edge"
        );
        // Stop with Ctrl+C after the exercise.
    }
}
```

### Why Three Endpoints?

| Endpoint | Learning purpose |
|---|---|
| `/edge` | Locks budget, subtracts elapsed, reserves response margin, sends internal header, returns `504` on upstream timeout |
| `/backend` | Checks deadline at checkpoints and returns policy error when unable to finish |
| `/legacy` | Demonstrates a backend that **may keep running** after caller/gateway timed out and stopped waiting |

### What the Demo Intentionally Omits

- No auth, mTLS, rate limiting, header integrity, or real server-to-server trust boundaries.
- No database, idempotency, queues, durable jobs, or business transactions.
- No active cancellation propagation from `HttpTimeoutException` into the `/legacy` thread. Legacy can keep sleeping and only discover the closed socket on write.
- Runs strictly on loopback; never treat `budgetMs` from the Internet as trustworthy policy. Production must establish budgets at the gateway per route/tenant.
- Header ms is relative budget when sent by edge; real network transit time is not subtracted precisely. Loopback keeps skew tiny, whereas production contracts still need margins and local caps.
- `Thread.sleep`, fixed thread pools, and buffered responses here cannot scale to tens of thousands of requests; this solely demonstrates mechanics.
- Depending on timing, the cooperative service may return `503` while the gateway hits its local timeout just before reading the body; **races near the deadline are real**, requiring safety margins.
- Source-file launch uses JDK 17+ module `jdk.httpserver`.

## 21. Practicing `curl` Against the Deadline Demo

Run in terminal A:

```bash
java --add-modules jdk.httpserver DeadlineGatewayDemo.java
```

Use terminal B to test these scenarios. Commands call `127.0.0.1` only.

### A. Sufficient Budget: Downstream Finishes Before Deadline

```bash
curl --silent --show-error --include \
  --max-time 5 \
  --write-out '\nhttp=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8098/edge?budgetMs=2000&workMs=400'
```

Expectations under steady localhost conditions:

- Edge clamps/grants 2,000 ms overall budget.
- Subtracts ~150 ms simulated auth/routing.
- Child gets a limit capped at 1,500 ms minus margin.
- `/backend` finishes in ~400 ms.
- Edge normally returns `200 OK` with JSON `state=DONE`.

### B. Deadline-Cooperative Service Runs Out of Processing Budget

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8098/edge?budgetMs=1200&workMs=1800'
```

Edge has little time left and passes only several hundred ms to child. The cooperative backend checks `budget.leftMs()` every 50 ms chunk; when exhausted, it returns an error response per **demo policy**.

Normally the client receives `503 Service Unavailable` forwarded from the backend by the gateway. However, due to network/margin/scheduling, the gateway may hit its local timeout first and return `504 Gateway Timeout`. **Never treat one run's output numbers as a hard guarantee**: inspect `Edge budget / remaining / forwarded` logs and actual status.

### C. Service Ignores Deadline, Gateway Times Out

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8098/edge?budgetMs=1200&workMs=2500&legacy=1'
```

`/legacy` sleeps 2,500 ms while edge waits only a slice of its 1,200 ms budget. Edge throws `HttpTimeoutException` on the upstream call and **synthesizes HTTP `504`** to return to curl.

**Cause:** edge is acting as a gateway waiting too long on upstream. This `504` **differs** from curl expiring its own `--max-time`.

### D. Client Expires Before Gateway

```bash
curl --silent --show-error \
  --max-time 0.3 \
  --write-out 'curl_exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8098/edge?budgetMs=2000&workMs=1200'
```

The client expires after 300 ms **before edge/backend finish**. Curl usually reports **exit 28** and `http=000` if no status arrived. That is **curl's** timeout, not HTTP `408`/`504`. The backend may keep running until cancelled or its own budget expires.

### E. Spoofing Internal Header from Client

```bash
curl --silent --show-error --include \
  --header 'X-Operation-Remaining-Ms: 3600000' \
  'http://127.0.0.1:8098/edge?budgetMs=1000&workMs=300'
```

The demo's edge **ignores** the `3600000` header from the client; it reads only the validated/clamped `budgetMs` and constructs a fresh internal header when calling `/backend`. In production, never trust even `budgetMs` to grant unbounded resources; the demo accepts that query parameter strictly for learning, while real gateways enforce policy per route/tenant.

### Observing Curl Exit Codes Differing from HTTP Statuses

| Curl output | Meaning |
|---|---|
| `exit=0 http=200` | Complete `200` response per curl |
| `exit=0 http=503` | Real HTTP `503`; curl exits 0 on 5xx by default |
| `exit=0 http=504` | Real HTTP `504` generated by gateway |
| `exit=28 http=000` | Curl local timeout before applicable status |
| `exit=28 http=200` | Likely received `200` headers then timed out on body |
| `exit=22 http=504` | Curl fail-on-HTTP-status enabled appropriately and received `504` |
| `exit=18 http=200` | Transfer body short per framing |

`http=000` **is not an HTTP status code**. `--max-time` bounds the curl transfer without changing gateway or service timeouts. Use `--fail-with-body` if you want curl to exit non-zero on HTTP 4xx/5xx, though it **does not replace** separately classifying transport errors and response statuses.

## 22. JavaScript, Java, and Gateways Must Share **Budget Ownership**

For clear system semantics, separate **who sets the deadline** from **who enforces it**.

| Component | Primary responsibility |
|---|---|
| Browser/mobile | UX deadlines, `AbortSignal`, stop waiting when user leaves |
| Public ingress/gateway | Authenticate, clamp client hints, establish trusted overall budget and trace |
| Service A | Measure remaining with local monotonic clock, reserve margin, forward smaller budget |
| Service B | Apply remaining to HTTP/DB/queue operations, check cancellation safely |
| Database driver | Query/lock timeouts and cancellation per driver semantics |
| Async worker | Dedicated deadline per job contract, never reusing caller HTTP timeout |
| Observability | Correlate timestamps/spans/operation IDs, record remaining and end reason |

### Headers Alone Do Not Enforce

A system can forward `X-Operation-Remaining-Ms: 500` across 10 hops with **zero hops using it** to configure timeouts. The deadline then **has no effect**, remaining pure metadata.

Conversely, a service can **enforce a local 500 ms cap** without propagating a decreasing value. Upstream can still stack consecutive 500 ms steps past the overall budget.

Getting it right requires **both**: a contract to **propagate** and logic to **enforce/recompute/clean up** at every hop.

### What If a Response Was Already Partially Sent?

If the gateway already streamed `200 OK` and body bytes to the client and then the deadline expires mid-stream, the gateway cannot retroactively rewrite status to `504` in the same response. The client sees `200` + truncated body/stream reset.

Do not try to "fix" this by raising the final hop's deadline; design deadlines to cover response body transfer, cap response sizes/streaming protocols, and detect incomplete bodies via HTTP framing.

## 23. Tracing: Observing Budgets and Events at Every Hop

Illustrative telemetry (not standard HTTP headers):

```text
trace_id=tr-874
operation_id=quote-874
route=/checkout/quote
overall_budget_ms=3000
hop=gateway
elapsed_ms=180
remaining_before_forward_ms=2820
outbound_budget_ms=2500
response_status=200
response_body_complete=true
```

A span from Pricing:

```text
trace_id=tr-874
hop=pricing
inbound_budget_ms=2500
queue_wait_ms=140
local_compute_ms=260
remaining_before_inventory_ms=2100
inventory_timeout_ms=1700
call_result=http_200
```

A gateway timeout:

```text
trace_id=tr-875
hop=gateway
upstream=pricing
remaining_before_call_ms=800
upstream_timeout_ms=650
failure_kind=upstream_response_timeout
http_status_sent_to_client=504
upstream_business_state=unknown
```

**Numbers must be measured, never logged as guesses.** For example, `inbound_budget_ms` is the value advertised when the hop reads the header; it does not necessarily equal the client's ideal remaining time after network transit.

### Fields to Log and Alert On

| Field / metric | Purpose |
|---|---|
| `trace_id` / `operation_id` | Links services and retries sharing one intent |
| `overall_budget_ms` at ingress | Baseline policy per route/tenant |
| `remaining_at_receive_ms` | How much budget the hop received |
| `remaining_before_downstream_ms` | How much burned before forwarding |
| `outbound_budget_ms` | Whether it shrunk and reserved margin |
| `queue_wait_ms` | Whether budget burned in queues |
| `connect_ms` / `ttfb_ms` / `body_read_ms` | Which phase consumed time |
| `retry_attempt` / `backoff_ms` | Whether retries re-granted budget |
| `deadline_exceeded_stage` | DNS/connect/TLS/queue/DB/upstream/body/parse |
| `http_status_received` + `http_status_sent` | Separates real statuses from local errors |
| `exception_class` / `cancel_reason` | Stop reason at each hop |
| `upstream_commit_state` | Whether business side effect happened |
| `budget_violation_count` | Which service ran past its received deadline |
| `client_aborted_requests` | Whether caller aborts freed resources |

**Do not sum nested span durations**. A client → gateway → Pricing → DB trace contains enclosing spans; use critical paths/waterfalls. For parallel fan-out, summed child durations can exceed overall elapsed time without violating the deadline.

### Telemetry Security

Never log raw `Authorization`, cookies, API keys, payment cards, bodies containing PII, or full queries with credentials. Budget fields are less sensitive yet can still reveal policy/service capacity; prevent untrusted users from driving unbounded log cardinality via headers.

## 24. Cross-Team Deadline Contract: Put It in Writing Before Implementing

When separate teams own gateways, Java services, databases, gRPC workers, and frontends, a single "timeout header" is insufficient as a cross-team interface. An engineering contract should specify:

| Contract item | Illustrative rule |
|---|---|
| Operation | `GET /checkout/quote`, synchronous, needs full JSON body before cutoff |
| Ingress policy | Default 3,000 ms, max 5,000 ms, clamped per tenant/route |
| Public client hint | `X-Client-Preferred-Timeout-Ms`; advisory only |
| Trusted internal header | `X-Operation-Remaining-Ms`; integer milliseconds |
| Trust boundary | Ingress strips internal headers from Internet, mTLS/internal auth |
| Clock | Each process measures elapsed via local monotonic clock |
| Budget propagation | Pass `remaining - margin`, never increase |
| Rounding | Floor to ms, 0 means expired |
| Missing header | Fall back to route/service cap, log contract violation |
| Invalid/oversized | Reject or clamp per published policy |
| Per-hop local cap | e.g., Pricing 1,500 ms, Inventory 800 ms |
| Queue waiting | Counts against deadline; never reset when worker picks up |
| Retries | Bounded attempts/backoff/jitter, sharing overall deadline |
| Fan-out | Child branch deadline ≤ parent; partial results per contract |
| Cancellation | Best effort; never auto-rolls back commits |
| Response completion | Full body and parse/validate inside workflow scope |
| Error mapping | `408` vs `504` vs local timeout, Problem Details |
| Streaming | Specify whether budget covers headers, full body, or stream lifetime |
| Async jobs | `202` + job ID, separate worker execution deadline |
| Tracing | Log ingress budget, remaining, outbound budget, failure stage |
| Security | Header policy never controlled by untrusted callers |
| Testing | Include early caller expiry, slow downstream, retries, clock skew cases |

### A Sample Prose Clause

> For `GET /checkout/quote`, ingress grants at most 3,000 ms from accepting the request until the server finishes the response. Each hop computes remaining budget with a local monotonic clock, never trusts internal headers from public clients, and subtracts elapsed cost and margin before calling downstream. Hops lacking sufficient budget must return early or fall back per contract, never starting expensive work merely because local timeouts allow more. Status `504` is recorded only when a gateway actually generates/returns a `504` response; caller local timeouts are not HTTP statuses.

This is an **example clause**, not a universal HTTP standard. Streaming or batch services may require different deadline boundaries, which must be stated explicitly.

### Agree on Handling a Missing Intermediate Hop

If service A sends the header and service B drops it, service C cannot tell how much budget A and B burned during queuing and transit. This cannot be fixed merely by having C read a stale remaining value sent earlier by A. **Re-read and decrement at every hop**, and enforce fallback hard caps when valid metadata is absent.

## 25. Deadline Propagation Test Matrix

Run tests only on loopback, staging, or authorized environments. Never cause overload, pin connections, or disrupt live services to test deadlines.

| Case | Scenario | What to verify |
|---|---|---|
| **A. Finishes early** | Child completes quickly | Full success response, budget decremented cleanly |
| **B. Missing header at ingress** | Client sends no hint | Gateway applies default, never waits forever |
| **C. Spoofed header** | Public client sends 1h internal budget | Gateway strips/overwrites, ignores untrusted value |
| **D. Negative/non-numeric header** | `-5`, `abc`, overflow | Rejects/clamps per policy, never grants infinite budget |
| **E. Deadline expired before call** | Parent has 0 ms | Does not call downstream; defined fallback/error |
| **F. Long queue wait** | Request queued 1s | Remaining drops during queue wait, not reset on handler start |
| **G. Local cap smaller than inbound** | R=2s, service cap=700ms | Child timeout ≤ cap after margin |
| **H. Local cap larger than inbound** | R=500ms, cap=5s | Child timeout never exceeds remaining |
| **I. Retry with backoff** | Attempt 1 spends 1.4s | Attempt 2 uses remaining minus backoff only |
| **J. Side-effecting POST retry** | POST times out after server commit | Never blindly replays; idempotency/reconciliation |
| **K. Parallel fan-out** | Three branches with distinct caps | Every branch respects parent deadline; partial policy |
| **L. Gateway upstream timeout** | Child fails to respond in time | Gateway can emit real HTTP `504` before headers |
| **M. Client local timeout before gateway** | Curl `--max-time 0.3` | Curl exits 28, no fabricated HTTP `504` |
| **N. Truncated response body** | HTTP 200 then stream reset | Body incomplete, never marked success solely from status |
| **O. UTC clock skew** | B's clock 1s fast vs A | Absolute deadline handled per skew policy |
| **P. Relative budget on slow network** | 200ms transit | Receiver must not assume header reflects full ideal client budget |
| **Q. Cache hit/304** | No origin call needed | Spares child budget; valid response/cache |
| **R. Redirect chain** | Multiple redirects | Overall deadline does not reset across redirects |
| **S. Connection reuse** | Keep-alive HTTP/2 | Local connect timeout does not replace overall deadline |
| **T. gRPC → REST bridge** | gRPC deadline to custom REST header | Proper unit conversion, clamping, propagation |
| **U. REST → gRPC bridge** | Relative budget to gRPC timeout | Explicit contract, not confused with HTTP `408`/`504` |
| **V. `202 Accepted`** | Submit finishes, job runs minutes | Submit deadline not forced onto independent worker |
| **W. User cancels** | Abort Fetch | Caller stops waiting; commit state checked separately |
| **X. Overload** | Thread/DB pool saturated | Admission/rate limits preserve overall budgets without unbounded queues |
| **Y. Streaming** | Headers early, long body | Contract defines completion point and idle/total caps |
| **Z. Rolling deploy** | Service restarts mid-request | Caller sees valid transport failure; operation ID aids trace/recovery |

### How to Evaluate Results

For each case, check **at least four signals**:

1. Did **remaining budget at each hop** shrink after time was consumed?
2. Did **effective timeouts** of connect/HTTP/DB/queues obey local caps and the parent deadline?
3. Were **real HTTP response statuses** separated from **local exceptions**?
4. Was **business state** (commits, results, jobs) recorded/reconciled independently of the caller stopping waiting?

A test asserting only "curl returned 504" is insufficient: a 504 returned by a gateway before upstream processed differs completely from upstream having committed while the gateway missed the reply.

## 26. Common Design Mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Every service `timeout=3s` gives 3s total | Timeouts reset per hop | One overall budget, propagate remaining |
| Sending `System.nanoTime()` over network | Monotonic origins differ across machines | Internal use only; pass relative/UTC per contract |
| Using UTC timestamps without clock-skew policy | Fast/slow clocks cause false expirations | Clock sync, local caps, and skew policy |
| Forwarding inbound budget unchanged across hops | Fails to subtract elapsed time | Recompute right before each call |
| Subtracting queue time twice | Overly tight artificial budgets | Separate spent elapsed from future margin |
| Letting clients inflate internal budgets | Pins resources, DoS risk | Ingress strips/clamps per trust policy |
| Assuming headers auto-enforce timeouts | Metadata does not free resources | Enforce HTTP/DB/queue timeouts + cancellation |
| Treating `traceparent` as a deadline | Traces identify spans only | Dedicated header/deadline contract |
| Treating `Retry-After` as deadline | Retry hint does not set overall budget | Parse and compare against remaining |
| Assuming `grpc-timeout` is universal REST | Specific to gRPC protocol | Explicit bridge mapping |
| Header timeout means body finished | Body can stream slowly or break mid-way | Completion deadline + body integrity |
| Raising proxy timeouts to infinity | Pins resources and worsens tail latency | Bounded waits/concurrency/queues |
| Treating `proxy_read_timeout` as total deadline | Many proxies measure idle between reads | Separate per-phase from total |
| Retrying all errors before deadline | POST may have committed, adds load | Safe/idempotent semantics + quotas |
| Granting a new deadline per retry | Breaks overall SLO | Shared remaining across attempts |
| Hedging payment POSTs | Can double-charge | Hedge only contract-safe operations |
| Giving async workers the 3s POST timeout | Long jobs get killed prematurely | `202` + dedicated job deadline |
| Client Abort = server rollback | Cancellation is best effort | Operation state/reconciliation |
| HTTP 408 = slow server response | 408 means server received incomplete request | Separate caller timeout from `408` |
| HTTP 504 = all timeouts | 504 is gateway upstream timeout response | Record `504` only on real HTTP response |
| Stream reset = HTTP 504 | Different protocol layer signal | Log transport/stream signals separately |
| Gateway sent `200` then switches to `504` | Sent HTTP status cannot be rewritten | Flag incomplete body/stream reset |
| Omitting margin for return response | Child exhausts parent budget | Reserve headroom |
| Logging only client total latency | Hides which hop timed out | Traces, remaining, failure stage |
| Failing to validate deadlines at ingress | Untrusted input steers policy | Verify + clamp + internal transport |

## 27. Self-Check Exercises

**Question 1.** Gateway has a 3-second overall budget. Gateway spends 600 ms then calls service A; A spends 400 ms before calling B. Ignoring transit, at most how much remains before calling B?

**Answer:** About `3000-600-400=2000ms`, minus margins for responses/network/parsing; B must never be granted a fresh 3 seconds.

**Question 2.** Does `HttpRequest.Builder.timeout(Duration.ofSeconds(3))` at each hop ensure the whole microservices chain finishes within 3 seconds?

**Answer:** No. That is one request's timeout per Java API; it does not automatically propagate an overall deadline to subsequent calls.

**Question 3.** Why must you not send `System.nanoTime()` directly in a header and compare it on service B?

**Answer:** Monotonic values are only meaningful within the same process/clock source; separate machines do not share a common origin.

**Question 4.** Are UTC absolute deadlines always exact across two machines?

**Answer:** No. Clock skew or NTP adjustments can make a server compute remaining time too short or too long; contracts and local caps are needed.

**Question 5.** Is `X-Operation-Remaining-Ms` in this lesson a standard HTTP header every server must understand?

**Answer:** No. It is a **custom-designed** internal header; teams must agree on name, units, semantics, trust boundaries, validation, and propagation.

**Question 6.** A public client sends the internal header with a 1-hour budget. Should the gateway trust it?

**Answer:** No. Strip/overwrite untrusted headers and establish policy per route/tenant; if letting callers hint timeouts, use a separate clamped hint header.

**Question 7.** A service receives `remainingMs=500`, spends 300 ms processing, and forwards `500` unchanged downstream. What is wrong?

**Answer:** It re-granted the 300 ms already spent. Re-measure monotonic elapsed and pass at most 200 ms minus needed margin.

**Question 8.** Parent has 900 ms left, local cap is 2,000 ms, and response margin is 150 ms. Roughly what is the max child budget ignoring other costs?

**Answer:** About `min(900,2000)-150=750ms`, not 2,000 ms.

**Question 9.** Retry attempt 1 used 1,400 ms out of 3,000 ms, backoff took 300 ms. Does the next attempt get a fresh 3,000 ms?

**Answer:** No. About 1,300 ms remains before margins/overhead; attempts share one overall deadline.

**Question 10.** Does `Retry-After: 5` when only 500 ms of budget remains mean the caller must sleep 5 seconds inside the same operation?

**Answer:** No. `Retry-After` is a hint per HTTP/context; obey the deadline, stopping, falling back, or moving to an async workflow.

**Question 11.** An API gateway returns `504` after timing out on Pricing. Can you conclude Pricing committed nothing?

**Answer:** No. Pricing may have processed/committed while its response failed to reach the gateway in time.

**Question 12.** Java client throws `HttpTimeoutException` with no HTTP response. Should it log `http_status=504`?

**Answer:** No. Log local timeout/exception and missing `http_status`; `504` is an HTTP status only when actually sent/received.

**Question 13.** Is `408 Request Timeout` the HTTP code for any case where a server spends too long querying a DB?

**Answer:** No. `408` applies when the server did not receive the complete request message in time.

**Question 14.** In a fan-out with three parallel calls, does the overall deadline equal the sum of the three timeouts?

**Answer:** No. Branches share the parent deadline; total latency is governed by the critical path, needing separate caps/margins.

**Question 15.** A proxy has `proxy_read_timeout 20s`. Is that always a hard 20s total deadline for every request?

**Answer:** No. In NGINX, `proxy_read_timeout` usually measures the gap between reads from upstream. Enforce a separate total deadline when required by contract.

**Question 16.** Why can a `200 OK` response still represent a transport failure?

**Answer:** Status headers may have arrived while the body timed out/reset, lost bytes, or failed JSON parsing. Verify body completion.

**Question 17.** Does `traceparent` automatically force JDBC query timeouts to match the overall deadline?

**Answer:** No. Trace context is for observability; explicitly propagate and enforce deadlines in DB drivers, statements, and transaction policies.

**Question 18.** Can `grpc-timeout: 1500m` serve as a universal deadline across all REST endpoints?

**Answer:** No. It is a gRPC protocol format where `m` means milliseconds; REST endpoints only honor it through an explicit bridge/contract.

**Question 19.** A request sat in a queue for 2 seconds before the handler ran. At handler start, should it use the full inbound 3-second budget?

**Answer:** No. Queue time burned budget; the handler must use remaining time measured from request/operation arrival.

**Question 20.** User closes browser while `POST /payments` is processing. Is the system guaranteed to roll back?

**Answer:** No. Caller aborts/timeouts do not guarantee transaction/PSP rollback; idempotency keys and reconciliation are needed.

**Question 21.** `POST /report-jobs` is accepted with `202 Accepted`, and the worker runs for 4 minutes. Should the worker be forced to expire after 3 seconds because the HTTP submit timeout was 3 seconds?

**Answer:** Not if the contract defines an independent async job. The worker uses its own job execution deadline; submit status and operation status remain separate.

**Question 22.** When server B's clock runs one second ahead of A's, is picking the larger of two deadline header values safe to avoid premature timeouts?

**Answer:** No. Picking the larger value can violate the parent deadline. Enforce precedence, skew policies, local caps, and fail-safes.

**Question 23.** Why reserve a response margin when calling downstream?

**Answer:** Because once the child replies, the parent still needs time to transmit the response, encode/parse/validate, or aggregate results. Giving all remaining time to the child makes the overall operation overrun.

**Question 24.** If a service receives a valid deadline header yet sets no timeouts on network/DB and skips checking before queued work, what good does propagation do?

**Answer:** Practically pure metadata. Enforcement at relevant stages, cleanup, and recovery are required for deadlines to have teeth.

**Question 25.** Once a gateway has sent `200` and 30% of the body before upstream expires, can it switch the status to `504` on the same response?

**Answer:** No. The status was already sent; downstream gets an incomplete/truncated body or stream reset and must flag incomplete.

**Question 26.** A cache returns `304 Not Modified`. Does that mean the caller can drop the deadline for all remaining steps?

**Answer:** No. `304` carries no new body, yet the client still must apply the valid cached representation and finish the operation within budget.

## Key Takeaways

- **Timeout is a wait duration for one phase/call; deadline is the cutoff for an overall operation.** Multiple identical local timeouts do not add up to an overall deadline.
- **One overall budget must strictly shrink over time** and be recomputed before downstream calls, after queue waits, and across retries/redirects; never reset it at each hop.
- HTTP REST **has no universal built-in deadline header**. `X-Operation-Remaining-Ms` here is a custom contract requiring agreed format, trust boundaries, clamping, fallbacks, and error mapping.
- **Monotonic clocks** measure elapsed time within one process; never send `System.nanoTime()` to other machines. **UTC absolute deadlines** must account for clock skew, while **relative budgets** must subtract elapsed/in-flight overhead and margins.
- **The gateway establishes trusted deadlines**; never let external clients grant themselves one-hour budgets via internal headers.
- **Deadline propagation + enforcement** go hand in hand: HTTP timeouts, DB queries/cancellation, queue bounds, retry budgets, resource cleanup, and observability.
- **`408` differs from `504`, and local timeouts differ from HTTP statuses.** Client deadline expiry does not create an HTTP `504`, nor prove the backend failed to commit.
- **Fan-out/retries only spend the parent's remaining budget**; side effects still require idempotency, `UNKNOWN` state, and reconciliation.
- **`202 Accepted` decouples HTTP submit deadlines from job execution deadlines** when the API defines an explicit async contract.
- **Traces** should record ingress budget, remaining before each hop, propagated budget, failure stage, response completion, and business state — not just count 5xx responses.

### References

- [RFC 9110 — HTTP Semantics: HTTP methods, statuses 408/429/502/503/504, Retry-After, content negotiation](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing, incomplete messages, connection management](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream semantics and RST_STREAM](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9111 — HTTP Caching, conditional requests, ETag](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 7240 — Prefer Header for HTTP: preference wait](https://www.rfc-editor.org/rfc/rfc7240.html)
- [W3C — Trace Context Recommendation](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [gRPC — Deadlines guide](https://grpc.io/docs/guides/deadlines/)
- [gRPC — HTTP/2 protocol: grpc-timeout header](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE 17 — Duration](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html)
- [Java SE 17 — Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — manpage: --connect-timeout, --max-time, --write-out](https://curl.se/docs/manpage.html)
- [NGINX — proxy_read_timeout and upstream timeouts](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
