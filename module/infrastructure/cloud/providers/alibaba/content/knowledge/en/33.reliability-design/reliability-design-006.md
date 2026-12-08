# Timeout Budgets, Retry Budgets, and Preventing Retry Storms

A Spring Boot application on Alibaba Cloud rarely handles requests completely in isolation. A single order-creation request may traverse Application Load Balancer (ALB), API Gateway or ingress, `order-service` on Container Service for Kubernetes (ACK), `inventory-service`, ApsaraDB RDS, Redis, a payment provider, and ApsaraMQ for RocketMQ. Even a single slow dependency can cause requests to queue up, exhaust threads and connections, and trigger multiple retry loops across different layers. The result is a **retry storm**: failure-handling traffic grows faster than real user traffic, pushing a degraded system into full collapse.

This lesson belongs to the **Reliability Design** chapter of the `CLOUD_PROVIDERS_ALIBABA` module. Within the context of designing and operating Alibaba Cloud applications across RAM, VPC, ECS/ACK, RDS, OSS, containers, serverless, event messaging, observability, and cost control, we build three coordinated mechanisms:

- **Timeout budget:** the maximum remaining time allowed to complete *one user journey*—not the sum of independent timeouts configured per service.
- **Retry budget:** the permitted volume of extra attempts during transient failures, expressed as a ratio or token allowance relative to original traffic rather than unbounded per-layer retry counts.
- **Overload protection:** rate limiting, backpressure, circuit breakers, bulkheads, queues, and load shedding so valid retries never consume all capacity.

Numbers in this lesson are **hypothetical parameters of the sample system**. They are not default timeouts or guaranteed QPS from Alibaba Cloud. When deploying, measure actual latencies, check individual API/service limits, and tune against your system's SLOs.

## Learning Objectives

Upon completion, learners will be able to:

1. Distinguish **end-to-end deadlines**, per-attempt timeouts, connect timeouts, idle/read timeouts, queue timeouts, and server-side execution limits.
2. Allocate a timeout budget across ALB, Spring Boot, downstream services, and RDS without introducing conflicting timeouts.
3. Define retry policies by failure type, operation idempotency, remaining deadline, and total attempt limits.
4. Explain multi-layer **retry amplification** and construct a retry budget to prevent retry storms.
5. Coordinate exponential backoff with jitter, circuit breakers, bulkheads, rate limiters, and load shedding.
6. Design metrics, traces, alerts, and fault injection tests on Alibaba Cloud to prove protection controls actually work.

## 1. Sample Architecture and Failure Chain

~~~mermaid
flowchart LR
    U[Client / Mobile] --> A[ALB / Ingress]
    A --> G[gateway on ACK]
    G --> O[order-service]
    O --> I[inventory-service]
    I --> R[(ApsaraDB RDS)]
    O --> P[payment adapter]
    P --> X[Payment provider]
    O -. async events .-> M[[RocketMQ]]
    M --> W[fulfillment worker on ECS / ACK]
    Q[ARMS / SLS / CloudMonitor] -. metrics logs traces .-> O
    Q -. monitoring .-> A
~~~

Suppose `inventory-service` slows down because RDS connections are exhausted. A dangerous cascade unfolds:

1. `order-service` calls inventory and waits too long, tying up threads or pool connections.
2. Order's HTTP client retries on read timeout; the payment adapter also retries after missing a timely response.
3. Ingress, gateway, and end clients eventually retry the order request after receiving 502/504 errors.
4. Multiplied request copies hit the same overloaded RDS instance; request queues surge and pools hit limits.
5. Circuit breakers are unconfigured or set too late; CPU/connections climb and latency worsens.
6. Slow autoscaling or freshly launched Pods add a connection storm; failures spill over into the entire payment flow.

**Practical problem:** the system must separate valid requests worth waiting/retrying for from requests whose meaningful window has expired. An operation already abandoned by the client should not keep burning minutes of CPU, threads, and connections only to produce a response nobody will read.

### 1.1. Timeout Does Not Imply Retry

| Concept | Question answered | Example |
|---|---|---|
| **Connect timeout** | How long can TCP/TLS handshake setup take? | HTTP client fails to connect to inventory endpoint within 100 ms. |
| **Read/response timeout** | How long at most to wait for data or a response? | A single attempt waits at most 250 ms for a response. |
| **Per-attempt timeout** | How long may one individual attempt take? | Each inventory lookup is capped at 250 ms. |
| **Queue/acquire timeout** | How long to wait for a thread, pool connection, or permit? | Reject if no connection is acquired within 50 ms. |
| **End-to-end deadline** | From receiving the request to finishing the response, how much total time remains? | Checkout must finish before the 1,200 ms mark. |
| **Retry backoff** | How long to wait before a valid retry? | After 503, wait a jittered delay in 0–200 ms. |
| **Retry budget** | How many *extra attempts* at most are allowed relative to original traffic? | 1,000 original requests/min receive at most 50 extra attempts/min. |
| **Server-side execution timeout** | How does the server or DB terminate overly long processing? | SQL statement timeout or service-managed request cancellation. |

A `SocketTimeoutException` only indicates *the caller* stopped waiting. It does not prove the server never executed the transaction. Therefore, **never retry order creation, payment capture, ECS creation, or message publishing** solely on a client timeout; require idempotency keys, deduplication, or status reconciliation.

### 1.2. Why Increasing Every Timeout Usually Worsens Outages

Suppose a Pod has 100 worker threads and each request waits 30 seconds on RDS instead of 300 ms. When the dependency slows down, 100 requests hold all workers for 30 seconds, forming massive queues and starving unrelated endpoints. **Raising timeouts prolongs resource holding**, never curing connection saturation.

In non-blocking apps, waiting requests may not hold OS threads, yet still tie up memory, sockets, pool slots, concurrency permits, and request contexts; overly generous timeouts still drive overload.

## 2. Designing Timeout Budgets From End-to-End Deadlines

### 2.1. Absolute Deadlines and Remaining Budget

A clean approach records the **deadline** at ingress or the orchestrating service:

\[
D = t_{\mathrm{start}} + T_{\mathrm{end-to-end}}
\]

Before each step, remaining time is:

\[
B_{\mathrm{remaining}} = \max(0, D - t_{\mathrm{now}})
\]

If the next step needs a reserve for serialization, gateway overhead, and sending the response, the local timeout should satisfy:

\[
T_{\mathrm{attempt}} \leq
\min(T_{\mathrm{configured\ cap}},
     B_{\mathrm{remaining}} - B_{\mathrm{reserve}})
\]

When `B_remaining <= B_reserve`, the system should **fail fast**, return a controlled error or valid fallback, instead of firing a downstream call with no time left to return its result.

**Timing note:** when computing deadlines inside a single process, use a monotonic clock such as `System.nanoTime()` in Java rather than wall-clock time subject to NTP jumps. When **propagating deadlines across services**, you cannot pass process A's raw `nanoTime()` to process B. Propagate remaining duration or validated absolute timestamps while accounting for clock skew and untrusted client headers.

### 2.2. Checkout Budget Allocation Example

Suppose checkout has a p99 latency SLO ≤ **1,200 ms** and the product team sets a matching deadline at the API layer. One order creation runs these **sequential** steps:

| Component or step | Illustrative design budget |
|---|---:|
| Request ingestion, auth, routing, serialization | 90 ms |
| Inventory read + RDS dependency | 260 ms |
| Write order to RDS | 220 ms |
| Call payment adapter/provider | 400 ms |
| Publish event or write valid outbox | 90 ms |
| Reserve for network, scheduling, serialization, and client response | 140 ms |
| **Planned total** | **1,200 ms** |

This is the **budget along the critical path**, not necessarily actual step runtimes. Independent steps may run in parallel; in that case, total critical-path time equals the slowest branch plus join overhead rather than the sum of parallel branches.

For example, inventory finishing in 180 ms instead of 260 ms does not automatically grant payment an extra 80 ms. The orchestrator checks remaining deadline against payment's cap. If the DB took 500 ms leaving only 250 ms remaining, **do not dispatch a 400 ms payment attempt**.

~~~mermaid
gantt
    title Illustrative critical path within a 1,200 ms budget
    dateFormat X
    axisFormat %s
    section request
    Routing & auth        : 0, 90
    Inventory + RDS       : 90, 350
    Order write           : 350, 570
    Payment               : 570, 970
    Outbox/event          : 970, 1060
    Reserve               : 1060, 1200
~~~

This chart depicts **design allocation**, not measured Gantt spans from an Alibaba Cloud environment. With real traffic, use ARMS/OpenTelemetry traces and latency histograms to compute p95/p99 by route, region, peak hour, and dependency.

### 2.3. Aligning Timeouts Across Layers

Many components maintain independent timeouts: mobile clients, DNS/TLS, CDN/WAF, ALB, NGINX ingress, gateways, Spring MVC/Tomcat, WebClient/RestTemplate, Alibaba Cloud SDKs, JDBC pools, SQL statements, and RDS. Build a **timeout inventory** instead of tweaking one knob and guessing other layers match.

| Layer | Design | What to avoid |
|---|---|---|
| Client | Overall timeout with edge retries for safe ops; idempotency keys for writes. | Unbounded client retries after 504 when payment already charged. |
| ALB / gateway | Connection/idle timeouts and routing aligned to request path; 502/504 alerts. | Raising ALB idle timeouts as a substitute for app timeouts. |
| Ingress / app | Propagate deadlines or controlled remaining budgets; enforce request deadlines. | Each service hardcoding 30 s timeouts while the client has 300 ms left. |
| HTTP client | Connect timeout, response timeout, acquire timeout, request cancellation. | Setting only connect timeout while leaving reads unbounded. |
| DB / cache | Connection acquire timeout and statement/query timeout; bounded pool size. | Retrying every SQL transaction on timeout without checking commit state. |
| Async worker | Business-aligned message deadline or TTL; bounded retries/backoff/DLQ. | Retrying expired-relevance messages for days. |

**Pragmatic rule:** on synchronous paths, a hop's timeout and its attempts must **fit inside the remaining end-to-end budget**. Never pack timeouts back-to-back without margin for response transmission, cleanup, or cancellation. Outer and inner timeouts must harmonize, though no single universal inequality fits every product because many timeouts are *idle timeouts* rather than total deadlines.

### 2.4. Behavior When the Deadline Expires

- Stop issuing new downstream calls, cancel in-flight work where supported, and release concurrency permits/connections promptly.
- If the request has **no side effects**, return a controlled timeout/failure response with a request ID.
- If the request **may have committed**, return an *in-progress/indeterminate* status with a lookup path via **idempotency key**—never execute the write a second time.
- Where asynchronous processing is valid, return `202 Accepted` with a job/status endpoint instead of holding HTTP connections open for slow tasks—only when durability, job state, and idempotency are fully built.
- Emit `deadline_exhausted` metrics and traces (scrubbed of secrets), distinguishing client-cancelled calls from genuine server failures.

## 3. Retry Budgets: Capping the Blast Radius of Retries

### 3.1. Multi-Layer Retry Amplification

Suppose the client, gateway, and `order-service` each permit **up to three attempts including the initial try**. One user request can expose downstream to:

\[
N_{\mathrm{downstream}} = 3 \times 3 \times 3 = 27
\]

attempts in the worst case if each layer retries independently and errors qualify as retryable. That is **27× traffic at a target hop**—while not every failure hits the full 27× bound, it accurately illustrates amplification risk.

| Layer | Max attempts | Impact |
|---|---:|---|
| Client | 3 | Three requests hit gateway |
| Gateway | 3 per incoming request | Up to nine requests hit order |
| Order → inventory | 3 per incoming request | Up to 27 calls hit inventory |
| Inventory → RDS | None or separate retry | Enabling retries here amplifies even further |

If RDS is already strained, extra requests drive up p99 latency and connection queues, causing **even more fresh requests to time out and retry**. A retry that looks harmless for one user becomes catastrophic across thousands of concurrent users.

### 3.2. Retry Budget as a Ratio of Original Traffic

Instead of configuring `maxRetries=3` in every service, define a **retry budget** per route/target or client pool:

\[
\text{Retry Ratio} =
\frac{\text{retry attempts generated in window}}
     {\text{original attempts in window}}
\]

Operational example: at **1,000 original requests per minute**, permit at most **5% extra attempts**, i.e., **50 retry attempts/min** toward a dependency. This is an *illustrative budget*, not an Alibaba Cloud default policy.

- Count **actual attempts** sent downstream. Never count only "eventually successful requests," because failed retries already consumed resources.
- Short-window ratios need burst protection and handling for very low original traffic; use a token bucket with a burst cap refilled from original traffic or success events.
- Enforce **max attempts per logical request** (e.g., 2) **alongside** a team- or dependency-wide budget (e.g., 5%). The two limits guard against distinct failure modes.
- Once the budget depletes, **do not retry**. Return a controlled error or switch to an approved degraded/asynchronous flow.
- High-priority routes can hold a small dedicated retry quota so batch jobs cannot drain checkout's budget.

### 3.3. Which Errors Are Worth Retrying?

| Case | Retry? | Mandatory conditions |
|---|---|---|
| `Connection reset`, select transient socket errors | Possibly | Distinguish whether the request could have reached the server; side-effecting ops must be idempotent. |
| HTTP 429 / API `Throttling` | Possibly | Honor `Retry-After` when present and trusted; slow down; stay within deadline and budget. |
| HTTP 502/503/504 | Possibly | Only if known idempotent or protected by idempotency key/dedup; keep attempt count small. |
| HTTP 408 | Possibly | Assess whether commit could have occurred, remaining time, and semantics. |
| HTTP 400, 401, 403 | Usually no | Fix inputs, credentials, or permissions; never loop retries unchanged. |
| HTTP 404 | Business-dependent | May reflect eventual consistency on newly created resources; never infinitely retry true 404s. |
| Business validation errors | No | Return clear errors; retrying won't fix invalid data. |
| SQL deadlock | Possibly, at transaction scope | Roll back cleanly; ensure full-transaction retry is safe and bounded. |
| Timeout after `payment capture`, ECS creation, or order write | **Never blindly retry** | Require idempotency key, transaction/outbox, status reconciliation, and billing limits. |
| Suspected security exploitation errors | No | Trigger security response; do not add load or replay risky actions. |

**Idempotent ≠ free to retry.** Repeatable `GET`s create no state side effects yet still load RDS, incur API charges, and contend for threads. Retries also only make sense when recovery likelihood within the **remaining deadline** is high.

## 4. Backoff and Jitter: Preventing Synchronized Retries

### 4.1. Exponential Backoff

For recoverable failures, retries need spacing. Delay cap before retry number \(k\), starting at 1:

\[
d_k = \min(d_{\max},\ d_{\mathrm{base}} \cdot 2^{k-1})
\]

With `d_base = 100 ms` and `d_max = 2,000 ms`:

| Retry # | Delay cap |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6+ | 2,000 ms |

If 2,000 clients all sleep **exactly 400 ms** and retry together, the server gets slammed by a synchronized spike. **Jitter** breaks synchronization:

- **Full jitter:** random delay in `[0, d_k]`; cuts bursts sharply and is simple to implement.
- **Equal jitter:** delay around `d_k/2 + random(0, d_k/2)`; avoids ultra-short delays.
- **Decorrelated jitter:** next delay depends on prior delay with bounded randomness; requires capping and distribution validation.

No single jitter algorithm is universally optimal. What matters is being **randomized, bounded, measured**, and fitting within the remaining deadline. On HTTP 429/503 with a valid `Retry-After` header, respect the requested wait if budget allows; if it exceeds the deadline, **do not retry**.

~~~mermaid
sequenceDiagram
    participant C as order-service
    participant D as inventory-service
    C->>D: Attempt #1 (request_id=X)
    D-->>C: 503 Service Unavailable
    Note over C: Check idempotency, retry tokens,<br/>and remaining deadline
    Note over C: Jittered backoff
    C->>D: Attempt #2 (same logical operation)
    D-->>C: 200 OK
    Note over C: Record attempts=2, latency, and outcome
~~~

### 4.2. Retry Policies Should Enforce Multiple Gates

Dispatch a retry **only when all** hold:

1. Operation is retry-safe: read-only or write protected by properly scoped idempotency/dedup.
2. Error code belongs to recoverable transient failures.
3. Attempts for this logical request remain below cap.
4. **Dependency retry budget has available tokens**.
5. Remaining deadline covers backoff + **at least one meaningful attempt** + response reserve.
6. Circuit breaker is closed, bulkhead/rate limiter permits, and service holds capacity.
7. Request has not been cancelled or completed elsewhere.

~~~text
shouldRetry = retryableOperation
           && retryableFailure
           && attemptsRemaining
           && retryTokenAvailable
           && deadlineAllows(backoff + attempt + reserve)
           && dependencyAllowsTraffic
           && !requestCancelled
~~~

This is pseudocode. In production, when any gate blocks a retry, emit a metric with a **reason code** (`retry_skipped_deadline`, `retry_budget_exhausted`, `circuit_open`) so you understand guardrail impact rather than misreading skipped retries as misconfiguration.

### 4.3. Never Stack Multiple Retry Mechanisms

When apps combine Spring Cloud Gateway, HTTP clients, Alibaba Cloud SDKs, service meshes, and message brokers, **each library may ship default or independently enabled retries**. Before shipping:

- Inventory every layer: what retries, on which codes, attempt limits, backoff, and max duration.
- **Designate one primary layer** responsible for retrying a synchronous call path; cap or disable retries at other layers where unnecessary.
- When retries must exist at both the client edge and internally, govern both with **end-to-end deadlines, idempotency keys**, and a calculated total budget—never mistake per-layer budgets for global budgets.
- For Alibaba Cloud APIs, rely on your **actual SDK version's** built-in retry/backoff where appropriate instead of wrapping calls in another outer retry loop.
- For rate-limited control-plane status reads, add caching, batching, and sensible polling intervals before raising retries.

**Example:** each of three layers (gateway, app, SDK) allows up to 3 attempts. When all three trigger fully, downstream absorbs **27 attempts** for one original request—and adding a fourth layer hits 81. Collapsing three retry layers down to one bounded retry protects the entire system even if individual requests fail slightly sooner.

## 5. Overload Protection Layers Complementing Retry Budgets

### 5.1. Circuit Breakers

A **circuit breaker** monitors failures or slow calls to temporarily halt calls to an impaired dependency.

- `CLOSED`: forwards requests per policy while tracking error/slow ratios.
- `OPEN`: fast-rejects new requests for an open window, returning controlled errors or fallbacks without piling load onto the dependency.
- `HALF_OPEN`: admits a small probe set; closes on steady success, re-opens if failures persist.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure / slow-call threshold
    OPEN --> HALF_OPEN: probe window
    HALF_OPEN --> CLOSED: probes succeed
    HALF_OPEN --> OPEN: probes fail
~~~

A circuit breaker **is not proof** the server died—it reflects the caller's view over a window. Bound open/half-open durations, probe counts, require sufficient sample sizes, and monitor SLOs so breakers don't oscillate in unison. Never use a breaker to silently bypass payments or security checks without business-approved handling.

### 5.2. Bulkheads and Concurrency Limiters

A **bulkhead** isolates resources across request groups or dependencies. For example, `payment-service` gets at most 40 in-flight calls to the payment provider while `inventory-service` gets 60, preventing inventory timeouts from starving payment threads/connections.

Semaphores or bounded queues cap waiting requests. If a permit cannot be acquired within remaining time, **fail fast** with an appropriate status rather than queuing infinitely.

Little's Law for a stable system:

\[
L = \lambda W
\]

where \(L\) is concurrent work in flight, \(\lambda\) is throughput, and \(W\) is average completion time. If latency \(W\) jumps 10× while arrival rate holds steady, maintaining throughput requires 10× as many in-flight requests. **Concurrency limits** protect the process when memory, threads, or connections cannot accommodate 10× expansion.

### 5.3. Rate Limiting and Load Shedding

- **Rate limiting:** allocates tokens per req/s or concurrency at API Gateway, ingress, or application boundaries per architecture. Prioritize checkout/payment over batch jobs.
- **Load shedding:** intentionally drops lower-priority or nearly expired requests early instead of letting every request time out. Return HTTP 429 for deliberate rate limits or HTTP 503 for temporary unavailability per your API contract.
- **Backpressure:** consumers, queues, and upstreams throttle production when downstream falls behind.
- **Admission control:** rejects work upfront when capacity cannot meet its SLO.
- **Autoscaling:** adding replicas relieves CPU-bound load in some cases, yet introduces spin-up lag, quota/cost constraints, and DB connection storms. Never treat autoscaling as a substitute for circuit breakers and rate limiters.

**Discourage immediate retries on 429/503** emitted by an overloaded server trying to shed load. Send explicit backoff signals, enforce bounded budgets, and return errors or valid pending states when capacity is exhausted.

### 5.4. Caching, Fallbacks, and Degraded Mode

For **reads** tolerating bounded staleness, TTL caches or stale-while-revalidate reduce pressure on RDS/OSS during transient faults. If product recommendations fail during checkout, omit recommendations without failing the core order.

Conversely, **never fake success** for payments, inventory deductions, or financial mutations. Returning `SUCCESS` without durable commits corrupts state and causes far worse damage than a brief outage. Clearly distinguish:

- **Fail open:** accept requests despite a check failing; acceptable only for non-critical features after risk sign-off.
- **Fail closed:** reject or pause when safety/financial invariants cannot be verified; standard for authorization and payment commits.
- **Async degradation:** persist intent into a durable outbox/job and return a pending status when the API contract permits.

### 5.5. Hedged Requests Are Not a Default Choice

Some latency-sensitive systems fire a second request if the first lags (hedging). This **deliberately adds load**, which can trim tail latency on pure side-effect-free reads when spare capacity exists. Under overload, however, hedging turns minor stalls into full retry storms.

Consider hedging only with **global request budgets, loser cancellation, strict idempotency, and load verification**, and avoid it on payments/writes without specialized design. When CPU, RDS connections, or API quotas are near limits, **do not hedge**.

## 6. Timeouts, Retries, and Idempotency in Asynchronous Workloads

An Alibaba Cloud app may use ApsaraMQ for RocketMQ, EventBridge, Function Compute, or schedulers for email, invoicing, fulfillment, and batch jobs. **The order-creation HTTP timeout** must never serve as the timeout for the entire asynchronous workflow.

### 6.1. Two Distinct Budgets

- **Ingress/ack budget:** time to validate, durably persist intent, and return `202 Accepted` or an interim state.
- **Job processing budget:** total background execution bound, including retries governed by **message delivery time, TTL, attempt count, and business deadline**.

For order-confirmation emails, duplicate delivery risks sending duplicate emails. For payments, the stakes are higher: enforce **idempotency keys**, deduplication, and reconciliation where side effects commit.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as order-service
    participant D as RDS / Transactional Outbox
    participant M as RocketMQ
    participant W as fulfillment worker
    U->>A: POST /orders + Idempotency-Key
    A->>D: Transaction: order + outbox intent
    D-->>A: Commit
    A-->>U: 202 + order ID/status
    A->>M: Publish outbox event
    M-->>W: Deliver event
    W->>W: Dedup + process with bounded retries
    W-->>M: Ack only after durable success
~~~

This illustrates the conceptual **transactional outbox**: the outbox row writes in **the same transaction** as the order, while a separate publisher dispatches events with retries and dedup. This condensed diagram does not prove direct service publishing is atomic with the database; real implementations require a crash-safe outbox relay/journal.

### 6.2. Retry Queues, DLQs, and Backpressure

When a message fails:

1. Classify **permanent** vs. **transient** errors. Invalid payloads should never retry indefinitely.
2. Apply attempt limits and backoff tailored to your RocketMQ version's message types and semantics.
3. Distinguish broker-side retries from **in-consumer code retries** so uncoordinated stacking does not multiply executions.
4. After exhausting budget, route to a **dead-letter queue** or a manual-review business state as supported; never auto-delete messages carrying recoverable transactions.
5. Before replaying a DLQ, confirm idempotency and evaluate batch replay impact on RDS/API quotas.

If a message arrives past its business deadline, policy must dictate **audited drop, compensation, or manual intervention**. Never blindly place stale orders, send outdated emails, or capture expired payments just to "drain the backlog."

## 7. Java 17 Example: Deadline + Retry Tokens + Max Two Attempts

The snippet below uses **Java 17 `HttpClient`** to illustrate a **pure read-only HTTP GET** to `inventory-service`. Key properties:

- An end-to-end deadline tracked via `System.nanoTime()` within the current process.
- Each attempt derives its timeout from **remaining budget** capped at a per-attempt ceiling.
- Retries only on HTTP 408, 429, 502, 503, 504, or `HttpTimeoutException`—never blindly on all exceptions.
- At most **two attempts** per logical call.
- Extra-attempt budget via a **simple token bucket**: each original call refills 0.05 tokens, targeting a ≤5% retry rate at steady scale (ignoring burst smoothing).
- Retries fire only when both deadline and permit remain.
- When exhausted, fails fast rather than firing a doomed last attempt.

~~~java
package com.example.shop.reliability;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryClient {
    private static final int MAX_ATTEMPTS = 2;
    private static final long PER_ATTEMPT_CAP_MS = 350;
    private static final long RESPONSE_RESERVE_MS = 80;

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(120))
            .build();
    private final RetryBudget budget = new RetryBudget(10, 0.05);

    // Strictly for read-only state GETs; never blindly reuse for POSTs.
    public String getInventory(URI uri, Duration totalBudget)
            throws IOException, InterruptedException {

        if (totalBudget.isNegative() || totalBudget.isZero()
                || totalBudget.compareTo(Duration.ofSeconds(30)) > 0) {
            throw new IllegalArgumentException("Invalid request budget");
        }

        final long deadline = System.nanoTime() + totalBudget.toNanos();
        budget.recordOriginal();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());

            if (remaining <= RESPONSE_RESERVE_MS) {
                throw new HttpTimeoutException("Deadline exhausted");
            }

            long timeoutMs = Math.min(
                    PER_ATTEMPT_CAP_MS,
                    remaining - RESPONSE_RESERVE_MS);

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(timeoutMs))
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status >= 200 && status < 300) {
                    return response.body();
                }

                if (!retryableStatus(status)) {
                    throw new IOException("Upstream HTTP status=" + status);
                }
                if (attempt == MAX_ATTEMPTS) {
                    throw new IOException("Upstream retry limit: " + status);
                }

            } catch (HttpTimeoutException e) {
                if (attempt == MAX_ATTEMPTS) {
                    throw e;
                }
                // Retrying only because this GET is designed without side effects.
            }

            if (!budget.consumeRetryToken()) {
                throw new IOException("Retry budget exhausted");
            }

            long jitterMs = ThreadLocalRandom.current()
                    .nextLong(0, 151); // full jitter 0..150 ms

            remaining = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());

            if (remaining <= jitterMs + RESPONSE_RESERVE_MS + 1) {
                throw new HttpTimeoutException(
                        "Not enough deadline for retry");
            }

            Thread.sleep(jitterMs);
        }

        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429
                || status == 502 || status == 503 || status == 504;
    }

    private static final class RetryBudget {
        private final double capacity;
        private final double refillPerOriginal;
        private double tokens;

        RetryBudget(double capacity, double refillPerOriginal) {
            this.capacity = capacity;
            this.refillPerOriginal = refillPerOriginal;
        }

        synchronized void recordOriginal() {
            tokens = Math.min(capacity, tokens + refillPerOriginal);
        }

        synchronized boolean consumeRetryToken() {
            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
~~~

### 7.1. Code Analysis and Limitations

This is an **educational illustration of mechanics**, not a complete production SDK:

1. `RetryBudget` lives **in-memory per JVM**. Across 20 Pods, each Pod holds its own bucket, inflating total aggregate bursts. Production systems should partition quota per Pod or coordinate limits per dependency/route when strict global caps matter.
2. Token accounting refills per original request, capping *extra attempts* alone. **It does not rate-limit original demand.** Pair with rate/concurrency limiters capping total calls to inventory.
3. `HttpRequest.timeout` enforces a client-side cutoff; HTTP timeouts never guarantee the server stopped executing. This GET sample assumes an endpoint free of side effects.
4. Non-whitelisted `IOException`s (e.g. TLS/certificate errors) propagate immediately; retrying every `IOException` is wrong.
5. Production stacks must add `Retry-After` handling, instrumentation, circuit breakers, metrics, pooled-connection queueing bounds, and cancellation propagation from incoming requests.
6. With reactive/async stacks supporting **deadlines and cancellation**, propagate remaining timeouts and cancel downstream work; never block Spring WebFlux event loops with `Thread.sleep`—use non-blocking schedulers/operators and backpressure instead.
7. In production, resolve URIs from trusted service discovery/config protected by mTLS/TLS or network policies; never let users supply arbitrary outbound URIs (SSRF).
8. Send calls only with **useful budget** left. The sample reserves 80 ms without enforcing a minimum viable attempt window; production code should check `timeoutMs >= minAttemptMs` to avoid firing doomed 1 ms requests.
9. On HTTP 429/503 with `Retry-After`, parse per RFC rules and **never sleep past the end-to-end deadline**; avoid assuming the header is always present or numeric milliseconds.
10. On critical routes, test actual HTTP client and server cancellation behavior rather than assuming client timeouts abort running SQL or remote side effects.

### 7.2. Deadlines in Spring Boot and JDBC

In Spring Boot, database pools configure their own HikariCP timeouts, e.g.:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 500
      validation-timeout: 1000
~~~

Values are illustrative. HikariCP's `connection-timeout` caps how long threads **wait to borrow a connection from the pool**, not SQL execution time or whole-request duration. Size `maximum-pool-size` across all Pods:

\[
\text{Expected max DB connections}
\approx
\text{Pod count} \times \text{max pool size per Pod}
\]

With 30 Pods at 20 connections each, the app alone can demand **600 connections**, excluding jobs, maintenance, and other services. When RDS nears its connection ceiling, autoscaling or retries make things worse.

For SQL, configure **driver socket timeout, statement/query timeout, transaction timeout, and lock wait timeout** per your engine, JDBC driver, and framework. Never confuse Hikari `connection-timeout` with query timeout. When a transaction times out over a dropped socket, commit state is ambiguous; use transaction IDs/reconciliation before replaying writes.

### 7.3. Unified Service Resilience Policy

A clean implementation defines **resilience profiles** by route and dependency, mapped onto HTTP clients, Resilience4j, Spring Cloud CircuitBreaker, service meshes, or current SDKs:

~~~yaml
# DESIGN POLICY example; NOT default Spring Boot configuration.
resilience_profiles:
  checkout:
    end_to_end_deadline_ms: 1200
    response_reserve_ms: 120
    inventory:
      attempt_timeout_cap_ms: 250
      max_attempts: 2
      retryable_statuses: [408, 429, 502, 503, 504]
      retry_budget_ratio: 0.05
      max_inflight: 60
      max_backoff_ms: 200
      circuit_breaker:
        minimum_calls: 40
        evaluation_window_seconds: 30
        open_duration_seconds: 10
    payment:
      attempt_timeout_cap_ms: 400
      max_attempts: 1
      idempotency_key_required: true
      fallback: none
  reports_batch:
    deadline_ms: 60000
    max_attempts: 3
    priority: low
~~~

When adopting **Resilience4j**, verify dependency versions and decorator ordering across Retry, TimeLimiter, CircuitBreaker, and Bulkhead. Decorator order governs whether breakers count per-attempt or per-logical-request and when permits release. Never paste policy YAML into `application.yml` assuming Spring activates it magically.

## 8. Applying on Alibaba Cloud

### 8.1. ALB, Ingress, WAF, and API Gateway

ALB and gateways emit 502/503/504 on backend connection failures, backend saturation, or upstream timeouts. Runbooks should inspect:

- **ALB access logs** alongside server response and upstream response/status metrics when enabled.
- Backend server group health per AZ, not just aggregate CPU.
- ALB timeouts are **idle timeouts**, connection timeouts, or service-specific caps—never treat one ALB timeout as the end-to-end request SLA.
- Client and ingress retries can amplify traffic: align on which layer owns retries, especially for order/payment `POST`s.
- Never disable health checks or turn 5xx into 200 "healthy" just to silence alerts.
- When backends exhaust capacity, emit 429/503 and `Retry-After` at the **application boundary** intentionally rather than assuming every gateway generates them.

### 8.2. ACK/ECS and Autoscaling

- Track CPU, memory, restarts, request concurrency, pending requests, GC pauses, connection pool usage, and Pod readiness; CPU alone misses I/O bottlenecks.
- `readinessProbe` should pull unready Pods from traffic, **without tying so tightly to external dependencies** that slow RDS ejects every Pod and triggers ALB fail-open/zero backends.
- Configure `startupProbe` and `livenessProbe` to match process lifecycle; avoid restarting Pods on transient downstream outages when restarts won't help.
- Bound ACK/HPA max Pods by RDS/OSS/API quotas, budgets, and warm-up times.
- If all Pods reconnect/retry simultaneously when RDS recovers, scaling replicas worsens **thundering herds**; apply jitter to reconnects/refreshes and bound pools.
- On shutdown signals, ECS workers and ACK Pods should stop accepting new work, drain in-flight requests/queues, and never replay unacknowledged jobs in ways that duplicate side effects.

### 8.3. RDS, OSS, and Alibaba Cloud SDKs

- **RDS:** distinguish slow queries, lock contention, connection exhaustion, deadlocks, and ambiguous commits. Enforce connection pools, query timeouts, bounded transactions, and concurrency limits; never retry unverified write statements.
- **OSS:** object reads may retry conditionally; multipart uploads, deletes, ACLs, and policy updates require reading exact API semantics. Leverage request identifiers, checksums, and versioning where supported rather than assuming all calls are idempotent.
- **Alibaba Cloud SDKs:** many SDKs retry network/throttling errors by default, with **behavior and parameters varying by language and version**. Inspect default `maxAttempts`, backoff, and `Retry-After`/rate headers so outer wrappers don't multiply calls.
- **API quotas:** ECS and cloud API call limits vary by operation, account, and region. Check CloudMonitor/Quota Center or per-API docs to enforce client-side rate limits rather than assuming uniform quotas.

**Notable IaC example:** ECS `RunInstances` supports `ClientToken` on applicable APIs; after a create timeout, retrying with **the exact same token and parameters** prevents duplicate instance creation. Never rotate the token between retries. This is **cloud control-plane** idempotency—distinct from checkout business logic, yet built on the same deadline + retry budget + reconciliation mindset.

### 8.4. SLOs, ARMS, CloudMonitor, and SLS

- Use **ARMS Application Monitoring** for throughput, error rates, p95/p99 latency, call trees, and dependency timings; verify sampling config so low-sample traces don't mislead.
- Use **CloudMonitor** for resource metrics, system/instance events, networking, and storage to separate app faults from infrastructure faults.
- Use **SLS** for structured logs carrying `trace_id`, `request_id`, `operation_id`, retry metadata, and error codes—never log auth tokens, AccessKey Secrets, signed URLs, or payment payloads.
- If monitoring stalls, never equate "no alerts" with recovery; pair with **no-data alerts** and independent synthetic probes.
- Build dashboards per route and dependency; aggregate p99 hides which hop burned the budget.

## 9. Measuring Effectiveness: Attempts, Budgets, and Overload State

A retry policy cannot be judged solely by "request success rate ticked up." If success rises slightly while RDS QPS triples and p99 degrades, the policy merely shifted risk onto the database.

### 9.1. Minimum Metrics

| Suggested metric / label | Meaning | How to use |
|---|---|---|
| `http_requests_total{route,method,status_class}` | Logical requests received from clients. | Denominator for error rates and original traffic. |
| `upstream_attempts_total{dependency,operation,result}` | Total actual attempts sent to each dependency. | Compare against original requests to catch amplification. |
| `retry_attempts_total{dependency,reason}` | Extra attempts broken down by error reason. | Measure retry ratio and tune error rules. |
| `retry_skipped_total{reason}` | Retries blocked by deadline, budget, breaker, cancellation, or permanent errors. | Prove guardrails are firing. |
| `retry_budget_tokens_available{dependency}` | Remaining budget tokens. | Spot impending exhaustion or skew across Pods. |
| `deadline_remaining_ms` (histogram) | Remaining time entering a hop. | Reveal hops receiving starved budgets. |
| `deadline_exhausted_total{route,stage}` | Requests out of time to complete. | Pinpoint which stage burns the timeout budget. |
| `upstream_request_duration_seconds` | Per-attempt latency including timeouts. | Compute p95/p99 against timeout caps. |
| `inflight_requests{dependency}` | Actual concurrency. | Diagnose overload and verify bulkhead enforcement. |
| `queue_wait_duration_seconds` | Wait time for pools/permits/queues. | Separate saturation from dependency processing time. |
| `circuit_breaker_state` / `rejections_total` | OPEN/HALF_OPEN/CLOSED state and fast-rejected count. | Tune thresholds and measure cascade containment. |
| `http_client_connect_failures_total` | Downstream connection errors. | Distinguish network faults from server processing. |
| `db_pool_active` / `db_pool_pending` | Active connections and threads waiting on the pool. | Spot connection storms early. |
| `queue_oldest_message_age_seconds` | Age of oldest queued message. | Gauge async lag and DLQ backlog risk. |

Metric names are **design suggestions**, not guaranteed built-in fields in ARMS, CloudMonitor, or Java libraries. Map them to your exporters/SLS/ARMS stack, and avoid high-cardinality labels like raw `order_id`, `request_id`, or tokens.

### 9.2. Measuring Retry Amplification and Testing Budgets

Suppose 2,000 logical requests arrive in one minute and a dependency receives 2,600 attempts. When each logical request needs one dependency call, estimated extra attempts are:

\[
N_{\mathrm{retry}} = 2600 - 2000 = 600
\]

\[
\mathrm{RetryRatio} = 600 / 2000 = 30\%
\]

Against a 5% target budget, the system is vastly over budget—perhaps due to stacked retry layers, miscounted original calls, or mixed endpoint labels. Never use naive subtraction if one logical request **legitimately issues multiple dependency calls** (e.g., a 3-SKU batch); track original *dependency attempts* per operation instead.

For example, checkout SLO is **99.9% successful requests** over a measurement window with **p99 latency under an approved threshold**. During incidents, track:

- **Availability:** user-visible success rate, separating client cancellations.
- **Latency:** ingress p95/p99, per-hop timings, and queue wait times.
- **Quality:** double charges, duplicate orders, race conditions, stale inventory, and idempotency efficacy.
- **Resource:** CPU, heap, sockets, DB connections, queue depths, and cost.
- **Amplification:** attempts per logical request, retry ratio, HTTP 429/503s, and remaining budget.

Reliability requires preserving **transaction correctness**, not merely lowering 500 counts by turning errors into 200s.

### 9.3. Sample Dashboards and Alerts

| Alert | Illustrative condition | On-call action |
|---|---|---|
| High retry ratio | `retry_attempts/original_attempts > 10%` over 5 min with sufficient traffic. | Identify dependency; check retry layers, 429/503, queues, downstream capacity. |
| Deadline exhaustion | `deadline_exhausted > 2%` of checkout with adequate samples over 5 min. | Compare hop latencies, RDS pool waits, recent changes. |
| Prolonged circuit open | Critical dependency breaker OPEN > 1 min. | Check dependency health and fallback; never force-close repeatedly. |
| DB pool pending | Pool waiters rising, high DB latency, connections near limit. | Cut caller concurrency/retries; inspect load and slow SQL. |
| Severe retry storm | Upstream attempts surge while logical requests remain flat. | Restrict retries or shed load per runbook; protect dependency first. |
| Monitoring gap | Expected traces/metrics vanish while ALB still sees traffic. | Restore telemetry; use synthetics/ALB logs during triage. |

Table thresholds **are not universal defaults**. Enforce minimum sample sizes, assign owners, attach runbooks/escalation paths, and add no-data checks. Low-traffic critical apps still need synthetic probes rather than relying purely on percentages.

## 10. Validating via Controlled Fault Injection and Load Tests

**Never test "retry storm protection" by overloading production RDS.** Use lab environments, dependency stubs, or bounded chaos tests with synthetic data and proper authorization.

### 10.1. Test Matrix

| Scenario | Simulated fault | Post-condition |
|---|---|---|
| Fast downstream 200 | Inventory latency 50 ms. | One attempt, zero retry tokens spent, plenty of deadline left. |
| Single transient fault | Inventory returns 503 then 200. | At most one jittered retry if token/deadline allow; user flow succeeds. |
| Sustained throttling | API returns 429 repeatedly. | Stops once retry budget or deadline runs out; zero retry storm. |
| Permanent error | Dependency returns 400, 401, or 403. | Zero retries; clear failure returned without wasting attempts. |
| Retry budget depleted | 100 original requests capped at 5 extra attempts. | Total retries never exceed configured window budget. |
| Nearly expired deadline | Hop receives 40 ms remaining with 80 ms reserve. | Fails fast without calling downstream. |
| Gateway + SDK dual retries | Enable retries in both layers in lab. | Amplification detected; adjust so only one layer retries. |
| Circuit breaker OPEN | Continuous 503s breach threshold. | Stops sending new traffic aside from bounded probes; clean error/fallback. |
| Bulkhead saturated | 100 concurrent requests compete for 20 permits. | In-flight stays ≤ 20; bounded queueing/fast rejection. |
| RDS pool exhausted | Slow DB stub with small pool. | No connection storm; clean error returned; pool pending metrics recorded. |
| Lost response post-commit | Payment API commits but response drops. | Same idempotency key never double-charges; status query/reconcile works. |
| Message redelivery | Consumer receives duplicate event twice. | Business effect applies once; DLQ/retry behave safely. |
| Simultaneous Pod recovery | All callers resume after outage. | Jitter, rate limits, and half-open breakers blunt thundering herds. |
| Partial region/AZ degradation | One zone/endpoint slows down. | Routing avoids overloading healthy AZ; timeouts/retries remain bounded. |

### 10.2. Sample Stress Test Exercise

In a lab with three services (`gateway` → `order` → `inventory`), the inventory stub returns 503 on 30% of calls or sleeps 700 ms on 20% of calls. Checkout holds a 1,200 ms budget.

**Step 1 — Baseline:** drive steady load within lab limits; record RPS, p95/p99, error rate, inventory attempts, and DB pool metrics without faults.

**Step 2 — Failure injection:** enable simulated 503/latency faults while holding original request rate constant. Observe extra attempts and whether retries arrive in synchronized waves.

**Step 3 — Policy A:** enable fixed 3-attempt retries in both gateway and order inside the isolated lab. Record request amplification (**strictly to observe the bug**, never recommended for production).

**Step 4 — Policy B:** disable redundant retry layers, cap at 2 attempts, 5% budget, full jitter, deadline propagation, and max in-flight limits. Keep load and fault injection identical to Policy A.

**Step 5 — Compare:** evaluate user-visible success rate, p95/p99, actual attempts, 503/429s, CPU, memory, connection pools, expired requests, and fast rejections.

**Step 6 — Recovery:** turn off fault injection; track recovery duration, controlled circuit closure, and verify zero lingering retry tail once healthy.

### 10.3. Pass Criteria

- Zero retries fired after the end-to-end deadline expires.
- Actual extra attempts stay within the agreed **retry budget** at the defined scope.
- Zero duplicate writes/creations when responses drop after commit.
- Mis-tuned circuit breakers/bulkheads never drop healthy traffic prematurely.
- Downstream RPS never spirals upward uncontrollably when downstream slows.
- Telemetry distinguishes **backend errors**, **client timeouts**, **budget exhaustion**, and **admission rejections**.
- Upon stopping injection, service stabilizes within target time with no residual retry queue buildup.

## 11. Runbook When Detecting a Retry Storm in Production

**Trigger:** upstream QPS spikes while user traffic stays flat; RDS connections/CPU, p99 latency, HTTP 503/504, circuit breaker rejections, and retry counts rise together. Priority is **protecting dependency recovery**.

1. **Acknowledge and scope:** service, route, region, account, original vs. attempt volumes, checkout/payment impact, and recent deployments.
2. **Identify amplification source:** gateway, Spring client, service mesh, SDK, or worker queues? Same 429/503/timeout codes? Distinguish bad retry traffic from real demand spikes.
3. **Break unbounded retry loops:** trim retries at secondary layers, apply caller rate/concurrency limits, and pause low-priority batches per approved runbook. Never disable payment processing wholesale without understanding side effects.
4. **Verify idempotency:** especially `POST /orders`, payment captures, and ECS/OSS writes. Never restart partially committed jobs lacking journals/idempotency keys.
5. **Protect the dependency:** prioritize valid in-deadline requests; engage circuit breakers/load shedding and curb new connections. Before scaling out, verify RDS capacity/quotas and budgets.
6. **Verify post-mitigation:** original traffic, attempts per request, latency, error rates, queue waits, DB pending threads, breaker states, and synthetic checkout. Never declare recovery just because CPU dropped if all users are being rejected.
7. **Escalate and roll back:** if mitigations cause regressions or fail to stabilize within the evaluation window, revert to safe config per approval and page service owner/DBA/IC.
8. **Post-incident follow-up:** audit default retries across all layers, add lost-response and retry-budget tests to CI, and rebalance SLOs/deadlines from trace data.

**Stop condition:** if duplicate writes, double financial charges, inability to distinguish response timeouts from commits, or data-loss risks appear, escalate immediately to data owners and the incident commander before proceeding.

## 12. Lab Exercise: Designing Policies for Spring Boot Checkout

**Scenario:** an Alibaba Cloud system runs `gateway`, `order-service`, `inventory-service` on ACK, RDS MySQL, ApsaraMQ for RocketMQ, and ARMS. Requirements: 1,200 ms UX checkout deadline, zero duplicate orders/charges, and ≤5% retry budget against inventory.

### Tasks

1. **Draw the call graph:** label services/hops, sequential vs. parallel edges, sync vs. async calls, and mark commit/side-effect points.
2. **Calculate budgets:** adapt Section 2's table to simulated latencies; define `response_reserve`, `attempt_timeout_cap`, and fail-fast triggers.
3. **Select policies:** cap inventory GET at 2 attempts with full jitter; restrict payment writes to 1 attempt without idempotency, then design idempotency-key reconciliation.
4. **Implement retry budget:** design a token bucket refilling up to 5 tokens per 100 original calls with a burst cap; explain scaling this across 10 Pods and autoscaling.
5. **Overload limits:** define bulkheads for payment/inventory, RDS connection pools, circuit breakers with adequate sample sizes, and safe fallbacks.
6. **Build tests:** simulate 503, 429, 700 ms latency, read timeouts, lost responses post-commit, message replays, and two stacked retry layers.
7. **Observe:** build an ARMS/SLS/CloudMonitor dashboard showing original requests, attempts, retry ratio, deadline exhaustion, 429/503s, p95/p99, DB pools, and queue lag.
8. **Report:** compare Policy A vs. Policy B under identical load—documenting request/CPU costs, SLOs, data correctness, and unverified assumptions.

### Self-Assessment Questions

1. Why do 500 ms timeouts across three sequential services **fail to guarantee** a 1,200 ms deadline?
2. Why can 3 layers each retrying up to 3 times generate 27 attempts at a dependency?
3. When inventory returns 503 with 50 ms left before deadline, why should no retry be sent?
4. When a payment request times out after server commit, why does the timeout **not prove** a re-charge is needed?
5. Why do circuit breakers and retry budgets address **two distinct risk layers**?
6. When scaling from 5 to 20 ACK Pods, what must you check on RDS and global rate limits?
7. Why do Kafka/RocketMQ message retries differ from HTTP retries regarding TTL and success criteria?
8. When ARMS traces disappear, why can't you assume the dependency recovered?

## 13. Common Pitfalls

**"Raising timeouts increases reliability."** Overly long timeouts hold resources and magnify cascades. Meaningful deadlines and multi-layer coordination are required.

**"Each layer only retries twice, so it's harmless."** Attempts **multiply** across layers. Inventory retries, designate one retry owner, and enforce shared budgets.

**"Jittered backoff eliminates the need for rate limiters."** Jitter spreads retries in time, yet aggregate volume can still overwhelm capacity when original traffic surges; rate limits/admission control remain mandatory.

**"Once the circuit breaker closes, the incident is over."** Breakers may close on limited probes; verify user-visible errors, throughput, and dependency health before closing the incident.

**"HTTP 504 means the transaction didn't execute."** Side effects may already have committed; require idempotency keys and reconciliation.

**"Autoscaling fixes every bottleneck."** New Pods add DB connections and retries, worsening overload on saturated databases.

**"Low 5xx rate is all that matters."** Fake successes, double charges, or shedding 100% of requests do not constitute high reliability.

**"You need full request logs to debug timeouts."** Log trace IDs, operation IDs, and standardized error codes—keep AccessKey Secrets, bearer tokens, and payment payloads out of logs.

## 14. Production Readiness Checklist

- [ ] Approved SLOs/critical user journeys, timeout budgets, and end-to-end deadlines exist.
- [ ] Timeouts inventoried across client, ALB/gateway, ingress, Spring, HTTP client, JDBC, RDS, and workers.
- [ ] Per-attempt timeouts always respect remaining deadline and response reserve.
- [ ] Clear behavior defined for expired deadlines and cancelled requests.
- [ ] Every operation classified for retry safety by **semantics and idempotency**, not just HTTP method/status.
- [ ] Writes enforce idempotency keys, transactions/outboxes, or reconciliation where required.
- [ ] All retries enforce max attempts, deadlines, exponential backoff/jitter, and `Retry-After` handling.
- [ ] Per-dependency/route retry budgets configured with extra-attempt telemetry.
- [ ] Uncoordinated nested retries disabled across SDKs, gateways, apps, service meshes, and clients.
- [ ] Approved circuit breakers, bulkheads, rate limiters/admission control, and fallbacks implemented.
- [ ] Connection pools and max Pod/worker counts bounded by RDS capacity, API quotas, and budgets.
- [ ] ARMS/SLS/CloudMonitor dashboards track p95/p99, retries, in-flight calls, errors, queues, and deadline exhaustion.
- [ ] Tested timeouts, lost responses post-commit, 429/503s, concurrency storms, cancellations, and message replays.
- [ ] Runbooks exist for overloaded dependencies alongside policy rollout/rollback plans.
- [ ] Thresholds periodically recalibrated after SLA, traffic, topology, SDK, or Alibaba Cloud changes.

## References

These sources help cross-check concepts and system behaviors; always verify exact app, SDK, and Alibaba Cloud region versions during implementation:

1. [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): load shedding, queueing, and protecting servers under overload.
2. [Google SRE Workbook — Addressing Cascading Failures](https://sre.google/workbook/handling-overload/): load shedding and curbing failure amplification.
3. [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): deadlines, retry token buckets, and jitter in distributed systems (platform-agnostic concepts).
4. [Alibaba Cloud ECS — API throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling): per-operation, per-region/account API rate limits and backoff strategies.
5. [Alibaba Cloud SDK — Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries): SDK retry settings and version differences.
6. [Alibaba Cloud ECS — How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence): `ClientToken` for supported APIs.
7. [Alibaba Cloud ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/what-is-application-monitoring): traces, dependency latency, and error analysis.
8. [Alibaba Cloud ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend status and routing behavior.
9. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context across services.
10. [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): retry configuration and resilience composition.
11. [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): circuit breaker states and thresholds.
12. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and Java application metric instrumentation.
