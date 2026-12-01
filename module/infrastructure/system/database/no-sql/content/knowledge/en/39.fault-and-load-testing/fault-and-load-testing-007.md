# Testing Retry Budgets, Circuit Breakers, and Concurrency Limits

In a Java system backed by a distributed NoSQL database, a database fault rarely causes just a few failing requests and ends cleanly. A slow replica makes **requests wait longer**, application queues grow, threads and connection pools fill up, gateways start timing out, and multiple layers simultaneously **retry**, driving even heavier load onto the cluster right at its weakest moment. A localized issue turns into a **cascading failure**.

Three mechanisms commonly work together to break this spiral:

1. **Retry budgets** — limit retries per logical request and across the service/time window, retrying only eligible errors within the remaining deadline.
2. **Circuit breakers** — detect an unhealthy dependency, pause sending traffic to it, and probe recovery in a controlled manner.
3. **Concurrency limits (bulkheads)** — cap how many tasks concurrently occupy connections, threads, memory, or NoSQL capacity; reject or wait briefly when full rather than letting queues grow without bound.

These are not three switches that make "every request succeed." They **change how the system fails**: returning outcomes or errors within committed deadlines, preventing uncontrolled retries, and keeping healthy features from being dragged down.

This lesson belongs to the **Fault and Load Testing** chapter of the **NoSQL Database** module, focusing on **how to prove these mechanisms work under load/fault tests**, read the metrics, understand data-correctness tradeoffs, and implement Java guards safely. Illustrative thresholds here are not recommended production settings for every application.

> **Principle:** A request must never generate extra load past budget, wait past its deadline, exceed resource bounds, or alter data correctness merely to raise the HTTP 200 rate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical request**, **attempt**, **retry**, **timeout**, **deadline**, **backoff**, **jitter**, **retry budget**, and **error budget**.
2. Compute **retry amplification** when gateways, Java services, SDKs, and proxies each retry independently.
3. Classify NoSQL errors as **retryable / conditionally retryable / non-retryable**, especially when writes have **unknown outcomes**.
4. Design retries with **per-request attempt caps**, **global token budgets**, **deadline propagation**, jittered backoff, and respect for throttling hints.
5. Explain **CLOSED–OPEN–HALF_OPEN circuit breakers**, trip conditions, probe limits, and avoiding false trips on 404s or business validation.
6. Distinguish **circuit breakers** from **rate limiters**, **semaphore bulkheads**, **connection pool limits**, **queue bounds**, **load shedding**, and **adaptive concurrency**.
7. Apply **Little's Law** to relate arrival rate, latency, and in-flight concurrency; explain why rising latency exhausts resources even at constant QPS.
8. Order **admission → deadline → circuit breaker → attempt concurrency → SDK call → retry decision** properly without double-retrying or holding permits during backoff.
9. Design fault injections for replica failover, timeouts, latency spikes, throttling, network partitions, hot partitions, and recovery.
10. Build SLIs/SLOs, dashboards, runbooks, and acceptance criteria protecting **throughput, p99, correctness, and data**.

## 2. Running Scenario: Order API and a Slow NoSQL Store

A Java Order Service reads and writes Orders:

~~~text
Client
  -> API Gateway (timeout/retry policy)
  -> Order Service Java (HTTP thread pool)
  -> NoSQL Java SDK (connection pools / retry policy)
  -> NoSQL cluster (shards/replicas)
~~~

Assume steady normal operation:

~~~text
Logical requests: 1,000 / second
Backend success latency p50: 35 ms
Backend success latency p99: 120 ms
API latency SLO: p99 <= 300 ms
DB availability: healthy
~~~

One shard begins timing out:

~~~text
t0: latency for hot partition rises from 40 ms to 1.5 s
t1: Java requests remain in flight longer
t2: connection slots and threads become saturated
t3: HTTP clients time out, re-send requests
t4: Java layer retries, SDK also retries
t5: DB receives a retry storm at the worst possible time
~~~

If each layer independently retries three times without coordination, the backend can see **many attempts per business operation**. A brief transient glitch can be healed by a well-timed retry; unbounded retries can prevent the system from ever recovering.

### 2.1. Ask the Right Questions Before "Increasing Retries"

- Is the fault a **brief slowdown** or **sustained overload**?
- Is the request an **eventual GET**, **causal/strong GET**, **conditional write**, **counter increment**, or **transaction/payment**?
- Could the server have already committed the write before the client timed out?
- How many milliseconds remain in the **end-to-end request deadline**?
- How many other clients are retrying the same shard?
- Is there a **fail-fast path** or **data-safe fallback**?
- Can we lower concurrency/queues to avoid exhausting all resources?

## 3. Logical Requests, Attempts, and Timelines

### 3.1. One Logical Request Has Multiple Attempts

~~~text
Logical request R42: GET /orders/O900
  attempt #1: timeout after 80 ms
  wait:       25 ms backoff
  attempt #2: success after 40 ms
Result:      1 logical success, 2 backend attempts, 1 retry
~~~

Definition:

\[
\mathrm{attempts}=\mathrm{initialAttempts}+\mathrm{retryAttempts}
\]

For a standard sequential logical operation:

\[
\mathrm{retryAttempts}=\max(0,\mathrm{attempts}-1)
\]

Never confuse `maxRetries=3` with `maxAttempts=3`: **3 retries** after the initial call mean **4 total attempts**. Different SDKs use different parameter names and semantics.

### 3.2. Timeouts Differ from Deadlines

**Per-attempt timeout:** how long one backend call may wait at most.

**Overall deadline:** how much total time the business request may consume from start to finish, including queueing, connecting, attempts, backoff, and cross-zone hops.

Given a 250 ms deadline:

~~~text
0 ms:    request arrives
20 ms:   admission/queue
20–100:  attempt #1
100–135: backoff
135–195: attempt #2
195–250: remaining budget for next action
~~~

A retry starting at 245 ms with a fresh 200 ms timeout **violates the deadline**. Each attempt must use `min(per-attempt timeout, remaining deadline)` and cancel/discard results properly on expiration.

### 3.3. Wall-Clock vs. Monotonic Timers

Measure timeouts and deadlines within a single process using a **monotonic duration source**, such as `System.nanoTime()` in Java. Never use `System.currentTimeMillis()` to measure tens of milliseconds when NTP can shift wall-clock time.

When propagating deadlines across services, use a protocol with explicit semantics for remaining timeout, transit time, and clock uncertainty; never subtract `nanoTime()` values directly across two JVMs.

### 3.4. Do Not Retry Once the Deadline Expires

Latency logs might show attempt #1 timing out after 500 ms when the API deadline was 300 ms. Even if a backend retry would succeed 100 ms later, **the user already timed out**, and the request wastes resources and load.

## 4. Retry Amplification: Multiplicative Load Across Layers

Suppose each layer sets **max attempts**:

~~~text
Gateway:       3 attempts per incoming request
Java service:  3 attempts per gateway attempt
NoSQL SDK:     2 attempts per Java attempt
~~~

In the worst case where every layer retries to its cap:

\[
A_{\max}=3\times3\times2=18
\]

With 1,000 logical client requests/s:

\[
\lambda_{\mathrm{backend}} \le 18\,000 \ \mathrm{attempts/s}
\]

**This is a theoretical upper bound** if all retries fire and overlap within the observation window; backoff and timeouts can spread traffic over time. Even a fraction of this amplification suffices to overwhelm a database.

### 4.1. Difference Between `maxAttempts` and `maxRetries`

If three layers configure `maxRetries = 3, 3, 2` excluding the first try, the multiplier becomes:

\[
(3+1)(3+1)(2+1)=48
\]

Reading exact SDK parameter names defines your risk profile.

### 4.2. Why Multi-Layer Retries Backfire

The gateway does not know the Java service is retrying. The Java service does not know the SDK is rerouting/retrying. Each layer tries to boost its local success rate, yet **no layer sees total workload or remaining deadline**.

### 4.3. Designate One Retry Coordinator

One approach:

- The SDK retains mandatory internal protocol/topology-discovery retries, **explicitly accounted for**.
- The Java service controls **business-level logical operation retries** within deadline and budget.
- The gateway **never auto-retries unsafe writes** and retries only authorized idempotent requests.
- The end-to-end path shares or coordinates a maximum effort budget.

Not every app should disable SDK retries completely; in some drivers, retries are part of failover handling. Audit them and enforce a strict **global bound**.

## 5. Retry Budgets: Capping Attempts per Request and System-Wide

A **retry budget** caps total extra work generated by retries instead of merely saying "each request gets at most three tries."

### 5.1. Why Per-Request Caps Are Not Enough

At 1,000 requests/s with up to 3 attempts each:

~~~text
Initial:  1,000 attempts/s
Retries:  up to 2,000 attempts/s
Total:    up to 3,000 attempts/s
~~~

`maxAttempts=3` prevents infinite loops per request, yet during a cluster-wide fault, **3,000 backend attempts/s can still overload the store**.

### 5.2. Global Retry Budgets

Example policy:

~~~text
Allow retry attempts <= 10% of admitted initial attempts
measured over a rolling time window, with a bounded burst.
```

At 1,000 original admitted requests/s:

\[
\lambda_{\mathrm{retry}}\le 100 \ \mathrm{attempts/s}
\]

Over the same steady window:

\[
\lambda_{\mathrm{total}}\lesssim 1\,100 \ \mathrm{attempts/s}
\]

This is a **design target**; token-bucket refills/bursts and distributed clients can produce short spikes. Measure actual **backend attempts**, not just application retry calls.

### 5.3. Token Buckets for Retries

~~~text
Initial request admitted:
  maybe credit retry tokens by defined policy

Before each retry:
  consume one available token
  if no token -> fail or return controlled fallback
```

Guardrails:

- Bound token capacity to allow only small bursts.
- Tie refills to legitimate original traffic or a policy clock rate.
- Never mint retry tokens **from retry attempts themselves**, or retries feed their own loop.
- Scope budgets per service, dependency, operation, or tenant where needed so one hot tenant cannot drain everything.

### 5.4. Local Budgets vs. Distributed Budgets

If 20 Java pods each get a local budget of 10 retries/s, total retries can reach **200/s**—or 400/s if autoscaled to 40 pods. A local limiter is not automatically a global cap when fleet size changes.

You can use coordinated/adjusted per-pod shares, distributed budgets, or proxy/mesh controls, keeping in mind distributed rate limiters carry latency/availability tradeoffs. State the exact scope:

~~~text
Budget scope: per API instance?
             per JVM?
             per service fleet?
             per NoSQL cluster?
             per region?
             per partition/tenant?
~~~

### 5.5. A Retry Budget Is Not an SLO Error Budget

An **error budget** is the allowed failure rate under reliability targets (e.g., 99.9% availability). A **retry budget** is the extra attempt volume allowed to recover from faults. A system may exhaust its retry budget to shield the database **even when its error budget is also burning**; rising user errors never justify unbounded retries.

## 6. Conditions for Permitting a Retry

A safe retry passes multiple gates:

~~~text
Operation is retry-eligible?
Failure class is retryable?
Write outcome known or idempotency protected?
Deadline has remaining budget?
Attempts < maxAttempts?
Global retry token available?
Circuit permits an attempt?
Concurrency permit available?
Backoff + jitter fits deadline?
~~~

Any single failed gate is enough to **skip retrying**.

### 6.1. Conditionally Retryable Errors

| Signal | Usually Appropriate Handling | Condition |
|---|---|---|
| Transient network reset before send | Safe to retry | Verify request never reached server if transport proves it |
| Failover/leader change | Driver discovery + bounded retry | Matching mode/consistency, deadline remaining |
| Server throttling / 429 / overload | Backoff per hint, or shed load | Never retry immediately while server is overloaded |
| Temporarily unavailable replica | Reroute per SDK policy | Must uphold consistency/read-your-writes |
| Per-attempt timeout | Outcome may be unknown | Idempotency/outcome lookup for writes |
| Request validation error | Do not retry same payload | Requires client fix |
| Authorization/permission denied | Do not retry blindly | Unless a documented transient credential refresh path exists |
| Conditional write conflict | Do not retry same stale expected version | Re-read/update business decision |
| Missing key / expected 404 | Do not count as dependency failure | Return domain result per contract |
| Partition/quorum unavailable | Often fail-fast | Never downgrade consistency just to "reduce errors" |

Never substitute a generic HTTP status table for your NoSQL SDK's actual error classifications.

### 6.2. `Retry-After` and Server Hints

Some HTTP APIs and managed NoSQL services emit throttling delay hints. Where supported, honor the hint capped by deadline and jitter policies; never assume every SDK exposes the same `Retry-After` header.

### 6.3. Backoff with Jitter

A widely used formula:

\[
d_k=\operatorname{Uniform}\left(0,\min(d_{\max},d_{\mathrm{base}}2^k)\right)
\]

where \(k=0,1,\ldots\) is the retry index. This is **full-jitter exponential backoff**. Guard against integer overflow when computing \(2^k\) and cap against remaining deadline.

Example with `base=20 ms`, `cap=200 ms`:

| Retry | Random Delay Range |
|---:|---|
| 1 | 0–20 ms |
| 2 | 0–40 ms |
| 3 | 0–80 ms |
| 4 | 0–160 ms |
| 5+ | 0–200 ms |

Never give 10,000 clients the exact same fixed delay after an outage; that causes a **thundering herd**.

## 7. Data Correctness When Retrying Writes

**Retrying a write timeout** is far riskier than retrying a pure `GET`, because the server may have already committed.

### 7.1. Unknown Outcomes

~~~text
Client -> reserveInventory(orderId=O100)
Database commits reservation.
Response ACK lost due to network reset.
Client receives timeout.
~~~

If the client resends `reserveInventory` as a brand-new mutation, inventory can be reserved twice.

### 7.2. Idempotency Keys

One option:

~~~json
{
  "operationId": "reserve-O100-v1",
  "orderId": "O100",
  "sku": "SKU-7",
  "quantity": 1
}
~~~

The source of truth records results keyed by `operationId` using proper uniqueness/conditional semantics. Retrying with the same operation ID returns the existing outcome or looks up stored state rather than applying the effect again.

### 7.3. Idempotent CRUD Does Not Mean an Entire Operation Is Safe

`PUT document with same value` may be idempotent on target state, yet:

- Triggers, outboxes, or webhooks might refire.
- TTL, `updatedAt`, or versions might shift.
- Counter increments might execute twice.
- Payment/charge side effects might be re-invoked.
- Conditional writes might conflict because the first write succeeded.

Idempotency is an **end-to-end business operation** property, not just a database statement property.

### 7.4. Conditional Mutations

An optimistic lock:

~~~text
Update Order O100 from version 10 to 11
only if current version == 10.
~~~

If a timeout triggers a retry and it hits a conflict because the first write succeeded, the application must **inspect the new state/operation outcome**, not blindly treat the conflict as business failure and issue a different mutation.

### 7.5. Never Drop Strong Consistency to Raise Success Rates

If a payment ledger requires writes acknowledged under a majority/conditional transaction contract, falling back from `QUORUM` to `ONE` just because a breaker tripped alters correctness guarantees. Returning `503` is better than returning `200` for a write that failed its durability contract.

## 8. Circuit Breakers: Stopping Load on a Failing Dependency

A circuit breaker typically tracks three states:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold crossed
    OPEN --> HALF_OPEN: probe delay elapsed
    HALF_OPEN --> CLOSED: enough successful probes
    HALF_OPEN --> OPEN: failed probe / threshold crossed
~~~

### 8.1. `CLOSED`

Calls flow through while the breaker measures failure rate, slow-call rate, or consecutive failures over a window per policy. **`CLOSED` does not guarantee the backend is healthy**; it simply means traffic is currently permitted.

### 8.2. `OPEN`

New requests short-circuit immediately, returning a controlled error or fallback **if a data-safe fallback exists**. The breaker does not repair the database; it reduces load and keeps the app from hanging on a broken dependency.

### 8.3. `HALF_OPEN`

Allows **a small number of probes/requests** through. If healthy, transitions to `CLOSED`; if still failing, returns to `OPEN`. Never unleash all 5,000 queued requests into the backend the instant the `OPEN` timer expires.

### 8.4. Failure Classification Is Central

Do not count every non-200 outcome as a DB failure:

- `OrderNotFound` can be a valid business result.
- `ConditionalConflict` can be optimistic concurrency, not a DB outage.
- `ValidationError` does not mean NoSQL is broken.
- `QuorumUnavailable`/timeouts/throttling carry distinct weights.

If a breaker trips on 404s, it blocks valid reads and manufactures an artificial outage.

### 8.5. Breaker Scope

A cluster-wide breaker can block all tenants because of **one hot shard**. Scoping per key creates millions of unmanageable breakers. Scope by independent failure boundaries:

~~~text
per dependency
per cluster/region
per operation class (read/write)
per shard/route where SDK exposes reliable identity
per remote integration
~~~

Pay special attention to `read` vs. `write`: a cluster lacking write quorum may still serve reads per contract, so sharing one breaker across both can cause **overly broad fail-closed behavior**.

### 8.6. Circuit Breakers Do Not Replace Timeouts

Breakers need completed, timed-out, or failed observations to update statistics. Without timeouts, thousands of calls can hang while the breaker stays `CLOSED` due to insufficient samples. **Deadlines and concurrency guards remain mandatory.**

### 8.7. Sampling and Thresholds

A 50% error rate across 2 requests is not as reliable as 50% across 1,000 requests. Window size, minimum calls, throughput, slow-call duration, and thresholds must match your workload and false-positive/false-negative costs.

Values like `failureRateThreshold=50%`, `minimumNumberOfCalls=20`, and `openFor=5s` are **illustrative parameters only**; tests must prove they fit your SLAs and real failure patterns.

## 9. Concurrency Limits: Bulkheads and Admission Control

A **concurrency limit** caps active work in flight at a given boundary:

~~~text
Java Order Service
  ├── Read API: max 120 in-flight DB calls
  ├── Critical writes: max 40 in-flight DB calls
  └── Background reports: max 10 in-flight DB calls
~~~

This illustrates workload partitioning, not universal optimal numbers. Every limit needs an explicit **scope**: per JVM, fleet-wide, per DB client pool, per shard/tenant, or per downstream operation.

### 9.1. Semaphore Bulkhead

A semaphore allows at most \(C\) tasks to hold permits:

~~~text
if permit available:
    execute attempt
    release in finally
else:
    reject quickly or wait only within queue/deadline budget
~~~

Useful for synchronous Java code; ensure **every exit path** releases the permit, including timeouts, exceptions, and cancellations.

### 9.2. Thread-Pool Isolation

Giving background queries a separate executor pool keeps analytics from starving critical checkouts. Still, a thread pool with an unbounded queue **hides overload** in the queue and expires requests before they ever run.

### 9.3. Connection Pool Limits

NoSQL SDKs set their own max connections/channels and max in-flight requests per connection. Raising connection counts alone **cannot raise throughput** if shards, storage, or CPU are saturated; it only adds context-switching, auth, and TLS overhead.

### 9.4. Rate Limits Differ from Concurrency Limits

**Rate limiters** cap requests/second, usually by arrival rate.

**Concurrency limiters** cap how many requests occupy the system simultaneously.

A backend may handle 1,000 req/s at 20 ms latency yet only 100 req/s when each request holds a lock/connection for 1 second. A QPS cap alone does not protect in-flight concurrency.

### 9.5. Little's Law

For a sufficiently stable system under its assumptions:

\[
L=\lambda W
\]

where:

- \(L\): mean items in the system.
- \(\lambda\): sustained throughput/arrival rate (requests/s).
- \(W\): mean time a request spends in the system (s).

Example at 1,000 requests/s:

| Mean Time in System | Mean Concurrent Requests \(L\) |
|---:|---:|
| 20 ms | 20 |
| 50 ms | 50 |
| 200 ms | 200 |
| 1 s | 1,000 |
| 2 s | 2,000 |

If latency rises from 50 ms to 1 second at constant arrival rate, in-flight demand grows **20×**. That is why concurrency caps are vital during latency incidents.

**Caution:** Little's Law does not yield p99, model transient non-steady queue dynamics, or prove backend capacity from a mean alone. Use load tests to measure saturation and queueing.

### 9.6. Queues Must Be Bounded

Allowing 100 active calls with **100,000 pending calls** still triggers memory/thread collapse. Policies should specify:

~~~text
maxConcurrent = 100
maxPending = 200
maxQueueWait = 30ms
overallDeadline = 250ms
overflowAction = REJECT / SHED
~~~

Define what rejected requests receive: HTTP 429/503 or a domain error per API contract, metrics, and optional retry hints. Never hold queued items past the business deadline.

### 9.7. Bulkheads for Critical vs. Non-Critical Work

Example:

~~~text
Checkout reserve inventory:
  dedicated DB attempt budget
  strict no-stale decision
  small bounded queue

Analytics dashboard:
  separate bulkhead
  can shed / return last known approved snapshot
~~~

Resource separation stops an analytics spike from blocking checkouts; reservations still require atomic/conditional source correctness rather than reading a stale search cache to "reply fast."

### 9.8. Per-Instance Concurrency Caps Are Not Global Caps

20 pods × 100 permits/pod can generate **2,000 simultaneous DB attempts**. Autoscaling to 40 pods → 4,000. If the cluster tolerates only 1,500 in flight, per-pod caps must coordinate with fleet sizing, admission control, and SDK pool topology.

### 9.9. Adaptive Concurrency

An adaptive limiter adjusts \(C\) from latency/load/queueing feedback—shrinking permits when latency spikes and cautiously raising them during recovery. This is a **control loop** prone to oscillation if driven by lagging signals or stacked layers adjusting together. Test under bursts and failure/recovery rather than assuming auto-tuning always picks the right limit.

## 10. Coordinating Retry Budgets, Circuit Breakers, and Concurrency Limits

A request flow might look like:

~~~mermaid
flowchart TD
    A["Incoming logical request"] --> B{"Overall deadline remaining?"}
    B -->|No| END["Deadline exceeded"]
    B -->|Yes| C{"Admission / route budget available?"}
    C -->|No| SHED["Controlled rejection"]
    C -->|Yes| D{"Circuit permits attempt?"}
    D -->|No| OPEN["Short-circuit / valid fallback"]
    D -->|Yes| E{"Concurrency permit acquired within wait budget?"}
    E -->|No| SAT["Saturation rejection"]
    E -->|Yes| F["Perform one NoSQL SDK attempt"]
    F --> G["Release attempt permit"]
    G --> H{"Success?"}
    H -->|Yes| OK["Return result"]
    H -->|No| I{"Retry eligibility, deadline, attempts, token?"}
    I -->|No| ERR["Return classified error"]
    I -->|Yes| J["Backoff with jitter"]
    J --> B
~~~

A production implementation may place an **outer breaker** around the whole logical operation or an **inner breaker** per attempt; the two choices yield different metrics and dynamics. Define counts, concurrency permits, and retry ownership clearly. This diagram illustrates concepts rather than standardizing decorator order for every library.

### 10.1. Never Hold a Permit While Sleeping in Backoff

Wrong:

~~~text
acquire DB permit
  attempt #1 fails
  sleep(200ms) while holding DB permit
  attempt #2
release permit
~~~

During the 200 ms sleep, the permit **serves zero DB attempts**, cutting throughput and queueing new requests.

Better in a per-attempt bulkhead model:

~~~text
acquire
  attempt #1
release
backoff with jitter (without DB permit)
acquire
  attempt #2
release
~~~

However, an **outer logical-request admission permit** may intentionally stay held across the entire operation to cap active request contexts if designed that way. Separate **logical in-flight caps** from **backend attempt caps**.

### 10.2. Does an `OPEN` Breaker Spend a Retry Token?

Policies typically **do not retry immediately against an `OPEN` breaker**. A rejected call that never hits the backend should not be counted as a backend retry attempt, though it is still a measurable logical outcome. Define explicit counters:

~~~text
logical_request
backend_attempt_sent
retry_token_spent
circuit_short_circuit
bulkhead_rejected
timeout_before_send
```

If "retries" climb while backend attempts stay flat, telemetry is conflating distinct events.

### 10.3. Avoid Feedback Loops Between Breakers and Limiters

If a local bulkhead throws `BulkheadFull` and the breaker counts that as a **NoSQL server failure**, the breaker can trip `OPEN` while the DB is healthy. Separate real dependency attempts, local rejections, client cancellations, and business errors.

### 10.4. Never Synchronously Retry Local Saturation Rejections

When 50,000 requests get rejected by a local semaphore, immediate client retries trigger an overload loop. Return 429/503 with backoff hints, admission throttling, and client retry budgets—never write `while (!permit) retry`.

### 10.5. Propagate Cancellation

When a client disconnects or the API deadline expires, the Java service should cancel pending work if supported by SDK/protocol, start no new retries, and release local permits. Canceling a local future does not guarantee an in-flight DB write did not commit, so **unknown outcomes** still require idempotency.

### 10.6. Failing Fast Is Not a Design Flaw

A controlled `503` in 20 ms beats hanging 2 seconds only to time out when downstream is dead—especially with client/gateway load shedding and when stale fallbacks are disallowed. The goal is **bounded resource consumption + truthful outcomes**, not 100% HTTP 200 at all costs.

## 11. End-to-End Time Budgets

Suppose an Order API has a 300 ms deadline:

| Phase | Illustrative Budget |
|---|---:|
| Authentication/routing | 20 ms |
| Request queue/admission | 15 ms |
| Attempt 1 | 100 ms |
| Backoff 1 | 20 ms |
| Attempt 2 | 100 ms |
| Response serialization/network reserve | 25 ms |
| **Total** | **280 ms** |

The remaining 20 ms acts as a safety margin. If attempt #1 actually takes 150 ms, insufficient budget remains for a 100 ms attempt #2 plus overhead; **skip the retry**.

### 11.1. Never Size Timeouts from Average p50

If p50=40 ms and p99=500 ms, setting a 40 ms per-attempt timeout triggers massive **unnecessary retries** under load. Balance false timeouts, backend latency SLOs, network variance, and overall deadlines using evidence from p95/p99 and peak load tests.

### 11.2. Downstream Timeouts Must Not Exceed Caller Deadlines

A 300 ms gateway timeout paired with a 2,000 ms Java downstream timeout keeps Java holding threads and connections long after the caller gave up. Propagate **absolute or remaining request deadlines**.

### 11.3. Latency Budgets for Replication and Read Concerns

Strong reads/writes may require remote-AZ quorums; failovers incur election delays. Do not force those operations into unrealistic timeouts just because local eventual `GET`s take 15 ms. **SLOs and consistency contracts** drive deadline selection.

## 12. Quantifying a Retry Storm

Suppose:

~~~text
Original logical throughput = 2,000 requests/s
Backend normal mean attempt time = 50ms
Backend degraded mean attempt time = 500ms
Gateway × service × SDK max attempt multiplier = 12
~~~

### 12.1. In-Flight Demand Before Failure

\[
L_{\mathrm{normal}}
=2\,000\times0.05=100
\]

### 12.2. If QPS Holds Steady and Latency Rises

\[
L_{\mathrm{degraded}}
=2\,000\times0.5=1\,000
\]

Already a 10× increase.

### 12.3. If Retries Multiply 12× at Worst Case

\[
\lambda_{\mathrm{attempt}}=24\,000/s
\]

\[
L_{\mathrm{demand}}
\approx24\,000\times0.5=12\,000
\]

This is an intuitive steady-state demand estimate; once deadlines, retries, and backoffs bind, the system cannot sustain that exact rate and instead queues, rejects, and cancels. Still, it shows **why you cannot "just add more threads."**

### 12.4. With a 10% Retry Budget

If the service caps backend retries at `<=200/s`:

~~~text
Initial attempts: 2,000/s
Extra attempts:   <=200/s
Total attempts:   <=2,200/s (steady-state budget target)
~~~

You still need a concurrency cap because `2,200 × 0.5s = 1,100` in-flight demand may exceed DB limits. **Retry budgets cap attempt volume, concurrency limiters cap in-flight work, and circuit breakers decide whether to send at all.**

## 13. Fallbacks: Always Declare Data and Consistency

An `OPEN` breaker prompts the question "what fallback should we return?" Not every fallback is valid.

| Operation | Acceptable Fallback to Consider | Dangerous Fallback |
|---|---|---|
| Public eventual catalog | Stale-while-revalidate with explicit TTL/`dataAsOf` | Treating stale data as live inventory |
| Analytics dashboard | Snapshot with watermark and warning | Labeling stale numbers "realtime" |
| User's recently placed order | Session-aware cached version meeting `minVersion` | Returning v17 after ACKed v18 as current |
| Inventory reservation | Fail-fast; queued command with clear ACK contract | "Order confirmed" before reserving |
| Payment capture | Verify idempotent outcome / explicit pending status | Auto-recapturing because write timed out |
| Audit/ledger | Source-of-truth policy, typically fail-closed | Unaudited cached ledger balance |

### 13.1. Stale Fallbacks Need Their Own SLO

An API might return:

~~~json
{
  "status": "DEGRADED",
  "dataAsOf": "2026-11-14T08:00:00Z",
  "data": {"productCount": 120}
}
~~~

Include `dataAsOf` only if it reflects a **meaningful source watermark**—never stamp the cache-response generation time as proof of data freshness.

### 13.2. Fallbacks Must Not Turn 503 into Fake Success

If business rules require read-your-writes after `PUT` and the cached version trails the session token, returning `200` with stale data breaks the contract. Return transparent `pending`/`unavailable` instead.

### 13.3. Queue-as-Fallback Must Separate Accept from Commit

An API may enqueue a command durably and return `202 Accepted`, yet **cannot treat that as a committed database write** until processing and durability contracts complete. Handle unknown outcomes, deduplication, and consumer lag explicitly.

## 14. Java 17: Building Blocks of a Resilience Policy

The snippets below use the Java 17 standard library to explain mechanics; **they are not a production-ready NoSQL SDK wrapper**. In production, prefer proven libraries/SDKs, integrate metrics/tracing/cancellation, coordinate retries with drivers, and test all failure modes. Never use these snippets to replace engine consistency.

### 14.1. Deadline Using Monotonic Duration

~~~java
import java.time.Duration;

public final class Deadline {
    private final long startedNanos = System.nanoTime();
    private final long budgetNanos;

    public Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Deadline must be positive");
        }
        budgetNanos = budget.toNanos();
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startedNanos;
        return Math.max(0L, budgetNanos - elapsed);
    }

    public boolean expired() {
        return remainingNanos() <= 0L;
    }

    public Duration remainingDuration() {
        return Duration.ofNanos(remainingNanos());
    }
}
~~~

`Duration.toNanos()` can overflow on absurdly large budgets; production code should validate an upper bound. `startedNanos` is valid only inside the current JVM/process and **must not be sent to another service for direct subtraction**.

### 14.2. Local Retry Token Budget Funded by Original Operations

This example models a bounded bucket awarding **one token per 10 admitted original requests**. This is an illustrative fixed-ratio policy; do not assume it suits sparse traffic or guarantees an exact cap across every rolling window.

~~~java
public final class RetryTokens {
    private final int capacity;
    private final int originalsPerToken;
    private int available;
    private int originalCredits;

    public RetryTokens(int capacity, int originalsPerToken) {
        if (capacity <= 0 || originalsPerToken <= 0) {
            throw new IllegalArgumentException("Invalid retry budget");
        }
        this.capacity = capacity;
        this.originalsPerToken = originalsPerToken;
    }

    public synchronized void onOriginalAdmitted() {
        originalCredits++;
        if (originalCredits >= originalsPerToken) {
            originalCredits = 0;
            available = Math.min(capacity, available + 1);
        }
    }

    public synchronized boolean trySpendForRetry() {
        if (available <= 0) {
            return false;
        }
        available--;
        return true;
    }

    public synchronized int available() {
        return available;
    }
}
~~~

When 100 original requests are admitted, the policy grants up to 10 tokens total before spending, **subject to capacity**. A freshly booted pod starts at zero tokens until enough originals arrive—which may be intentional. Remember that independent per-pod buckets form a **per-pod budget**, not a fleet-wide cap. Track original arrivals, allowed/denied retries, and fleet size in production.

### 14.3. Never Mint Tokens from Retry Successes

A design bug:

~~~text
After any successful attempt:
    add one retry token.
~~~

If successful retries mint fresh tokens, retry traffic feeds its own budget and weakens control. Mint tokens only from **legitimate original work or an independent fixed refill policy**.

### 14.4. Separate Consumed Budget from Actually Sent Attempts

If a token is spent just before a breaker trips `OPEN`, the token may be consumed without sending a backend attempt. In this illustrative code, that acts as a **conservative debit**; production designs can support safe refunds or reservation coordination, provided refunds cannot oversubscribe under high concurrency. Always measure **actual attempts sent** separately from **tokens spent**.

## 15. Java 17: Circuit Breaker with Bounded Half-Open Probes

This illustrative breaker uses a call-count sliding window, minimum 10 samples, trips at 50% failure rate, and allows **one probe** after the open delay. It omits slow-call policies, full cancellation, metrics, per-route isolation, and production-sized probe sets.

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;

public final class TinyCircuitBreaker {
    public enum State { CLOSED, OPEN, HALF_OPEN }

    private final int windowSize;
    private final int minCalls;
    private final double failureThreshold;
    private final long openForNanos;
    private final Deque<Boolean> failures = new ArrayDeque<>();

    private State state = State.CLOSED;
    private long openedAtNanos = 0L;
    private boolean probeInFlight = false;

    public TinyCircuitBreaker(
        int windowSize, int minCalls,
        double failureThreshold, Duration openFor
    ) {
        if (windowSize <= 0 || minCalls <= 0
            || minCalls > windowSize
            || failureThreshold <= 0 || failureThreshold > 1.0
            || openFor.isZero() || openFor.isNegative()) {
            throw new IllegalArgumentException("Invalid breaker config");
        }
        this.windowSize = windowSize;
        this.minCalls = minCalls;
        this.failureThreshold = failureThreshold;
        this.openForNanos = openFor.toNanos();
    }

    public synchronized boolean tryAcquirePermission() {
        if (state == State.OPEN) {
            long elapsed = System.nanoTime() - openedAtNanos;
            if (elapsed < openForNanos) return false;
            state = State.HALF_OPEN;
            probeInFlight = false;
        }
        if (state == State.HALF_OPEN) {
            if (probeInFlight) return false;
            probeInFlight = true;
        }
        return true;
    }

    public synchronized void onResult(boolean serverFailure) {
        if (state == State.HALF_OPEN) {
            probeInFlight = false;
            if (serverFailure) {
                open();
            } else {
                failures.clear();
                state = State.CLOSED;
            }
            return;
        }
        if (state != State.CLOSED) {
            return;
        }
        failures.addLast(serverFailure);
        if (failures.size() > windowSize) failures.removeFirst();
        if (failures.size() < minCalls) return;

        long failed = failures.stream().filter(Boolean::booleanValue).count();
        if (((double) failed / failures.size()) >= failureThreshold) {
            open();
        }
    }

    private void open() {
        state = State.OPEN;
        openedAtNanos = System.nanoTime();
        probeInFlight = false;
    }

    public synchronized State state() {
        return state;
    }
}
~~~

### 15.1. Safety Limitations of This Sample Code

- `onResult(false)` must be called only when **a genuine backend attempt succeeded**. Never treat local semaphore rejections or validation errors as "server success."
- If a half-open probe gets permitted, gets canceled before sending, and never calls `onResult`, the breaker can **hang at `probeInFlight=true`**. Production requires a permission token with explicit lifecycle, timeout, cancellation, and release.
- One successful probe closes the breaker here; production usually requires multiple probes, slow-call thresholds, and state metrics.
- Across multiple JVMs, each JVM maintains independent state; no global breaker exists unless explicitly built.
- Call-count windows differ from time-based windows; tests should pick the type reflecting real traffic.

### 15.2. Behaviors to Test

~~~text
For 20 backend attempts: 12 are classified server failures.
State transitions CLOSED -> OPEN.

While OPEN:
  no backend call is sent by guarded path.

After open duration:
  exactly one probe is admitted.
  concurrent probes are rejected.

If probe fails:
  state returns OPEN.

If probe succeeds:
  state returns CLOSED in the illustrative policy.
~~~

Assert not only `state=OPEN`, but also that **backend attempts actually stop** and no race permits multiple concurrent half-open probes.

## 16. Java: Per-Attempt Concurrency Control

For synchronous SDKs, Java's `Semaphore` is a basic building block.

~~~java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class DbAttemptBulkhead {
    private final Semaphore permits;

    public DbAttemptBulkhead(int maxConcurrent) {
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("Invalid concurrency cap");
        }
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T withPermit(
        Callable<T> operation,
        Duration maxWait,
        Deadline deadline
    ) throws Exception {
        long waitNanos = Math.min(
            maxWait.toNanos(),
            deadline.remainingNanos()
        );
        if (waitNanos <= 0L
            || !permits.tryAcquire(waitNanos, TimeUnit.NANOSECONDS)) {
            throw new BulkheadRejected("DB attempt capacity unavailable");
        }
        try {
            if (deadline.expired()) {
                throw new IllegalStateException("Deadline expired");
            }
            return operation.call();
        } finally {
            permits.release();
        }
    }

    public int currentlyAvailable() {
        return permits.availablePermits();
    }

    public static final class BulkheadRejected extends RuntimeException {
        public BulkheadRejected(String message) { super(message); }
    }
}
~~~

### 16.1. A Semaphore Does Not Enforce Per-Attempt Timeouts

`operation.call()` is synchronous. Without an SDK/network timeout or safe cancellation, the thread holds the permit forever. Configure **SDK/network timeouts or cancellation mechanisms** rather than expecting the semaphore to abort backend calls.

### 16.2. `InterruptedException`

`tryAcquire` can be interrupted. `withPermit` propagates the exception to the caller; callers should cancel the request and preserve interrupt status per framework conventions—never swallow `InterruptedException` and keep retrying.

### 16.3. Global and Per-Shard Limits

A single shared limit of 100 lets one hot partition consume all 100 slots. Where the SDK exposes reliable route/partition identity, split limits:

~~~text
global cap=150
per critical-write cap=40
per expensive-query cap=10
per hot tenant cap=20
~~~

When acquiring multiple semaphores, always acquire in a **consistent order** to avoid deadlocks and release in `finally`. Never create unbounded per-key limiters (cardinality/memory leak).

## 17. Java: A Retry Loop with Deadlines and Budgets

This example uses a synchronous read operation **confirmed retryable/idempotent under the application contract**. `NoSqlRead.execute(timeout)` is an adapter that must genuinely propagate timeout to the SDK; never call an API with a longer default server timeout and assume the deadline is enforced.

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class RetriedNoSqlRead {
    @FunctionalInterface
    public interface NoSqlRead<T> {
        T execute(Duration timeout) throws Exception;
    }

    @FunctionalInterface
    public interface FailureClassifier {
        boolean retryable(Exception failure);
    }

    private final RetryTokens retryTokens;
    private final DbAttemptBulkhead bulkhead;
    private final FailureClassifier classifier;

    public RetriedNoSqlRead(
        RetryTokens retryTokens,
        DbAttemptBulkhead bulkhead,
        FailureClassifier classifier
    ) {
        this.retryTokens = retryTokens;
        this.bulkhead = bulkhead;
        this.classifier = classifier;
    }

    public <T> T execute(
        NoSqlRead<T> read,
        Duration deadlineBudget,
        int maxAttempts
    ) throws Exception {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("No attempts configured");
        }
        Deadline deadline = new Deadline(deadlineBudget);
        retryTokens.onOriginalAdmitted();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (deadline.expired()) {
                throw new IllegalStateException("Overall deadline expired");
            }

            if (attempt > 1 && !retryTokens.trySpendForRetry()) {
                throw new IllegalStateException("Retry budget exhausted");
            }

            try {
                return bulkhead.withPermit(
                    () -> {
                        Duration remaining = deadline.remainingDuration();
                        if (remaining.isZero()) {
                            throw new IllegalStateException(
                                "Overall deadline expired"
                            );
                        }
                        Duration perAttempt = min(
                            remaining, Duration.ofMillis(100)
                        );
                        return read.execute(perAttempt);
                    },
                    Duration.ofMillis(10),
                    deadline
                );
            } catch (DbAttemptBulkhead.BulkheadRejected e) {
                throw e; // Local overload: do not retry in this loop.
            } catch (Exception e) {
                if (attempt == maxAttempts || !classifier.retryable(e)) {
                    throw e;
                }
                long remainingNanos = deadline.remainingNanos();
                long maxBackoffNanos =
                    TimeUnit.MILLISECONDS.toNanos(50);
                long delayNanos = ThreadLocalRandom.current()
                    .nextLong(Math.min(
                        maxBackoffNanos, remainingNanos
                    ) + 1);

                if (deadline.expired()) throw e;
                if (delayNanos > 0) {
                    TimeUnit.NANOSECONDS.sleep(delayNanos);
                }
            }
        }
        throw new IllegalStateException("Unreachable attempt state");
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}
~~~

### 17.1. Gaps Deliberately Left Open in the Sample Code

1. **No circuit breaker wired into the loop.** Real integration needs half-open permission lifecycles, failure classification, and metrics; avoid bolting an async breaker API clumsily into a sync loop.
2. The retry budget is **per JVM**; adjust as pods autoscale.
3. Backoff uses a 50 ms capped random delay instead of per-attempt exponential backoff for brevity; swap in the Section 6 formula.
4. `sleep` ties up a **request worker thread**; production reactive/async workloads should use non-blocking schedulers.
5. If the deadline expires mid-sleep, it is caught on the next loop check; no new attempt runs, though error mapping must accurately report timeout.
6. The classifier takes generic `Exception`; classify driver exceptions per SDK version and read/write semantics, never retrying `CancellationException` or validation errors.
7. CPU/time prior to `execute` is excluded here; in an HTTP service, start the deadline at request ingress and pass **remaining budget** to the adapter.
8. Lacks tracing, metrics, structured logging, graceful shutdown, and local work-queue budgets.
9. If the SDK internally retries 3 times inside `read.execute`, **each loop iteration here can produce more than one transport attempt**; measure at the transport/driver layer.
10. `maxAttempts` should be configured per operation type—no single constant fits all GETs and writes.

This snippet illustrates **one logical read with a deadline, token spending per retry, and per-attempt permit acquire/release**; do not mistake it for a complete resilience library.

## 18. Java: Rules for Writes Requiring Outcome Lookup

For side-effecting writes, model an **operation state machine** instead of reusing a read retry loop:

~~~text
NEW
  -> SENT
      -> ACKED_COMMITTED       -> return success
      -> DEFINITE_NOT_APPLIED  -> retry if safe and budget permits
      -> UNKNOWN_OUTCOME       -> query idempotency outcome
          -> COMMITTED         -> return previous success
          -> NOT_COMMITTED     -> retry if protocol permits
          -> STILL_UNKNOWN     -> return PENDING/UNAVAILABLE
~~~

Some SDKs provide built-in idempotency token/transaction ID semantics; others require an application ledger or conditional write. Never treat `sleep` + resend as the default for payments or reservations.

### 18.1. Outcome Record

~~~json
{
  "operationId": "capture-O900-attempt-v1",
  "businessAggregateId": "O900",
  "state": "COMMITTED",
  "resultVersion": 22
}
~~~

Keep IDs stable across retries; bind identity and payload so reusing `operationId` with a different amount is never misread as the same valid operation.

### 18.2. Idempotency Retention

If retries or outcome lookups can occur days after an outage, dedup records must outlive the **business retry and reconciliation window**. Never set a 30-second TTL just because the HTTP retry budget is 300 ms while webhooks or broker redeliveries arrive later.

### 18.3. Conditional Conflicts Do Not Equal Failure

After a write timeout, a conditional retry may find `expectedVersion` changed. Either the first attempt succeeded or a concurrent actor updated it. Query `operationId`/domain audit history to tell them apart.

## 19. MongoDB: Retryable Reads/Writes, Elections, and Pool Limits

The MongoDB Java Driver and replica-set/sharded-cluster topologies expose version-specific retry, server selection, and pool behaviors. When testing, inspect **how many commands the driver actually sends**, not just Java method calls.

### 19.1. Conditional Retryable Reads/Writes

MongoDB offers **retryable reads and retryable writes** for eligible operations and topologies; not every write, multi-document transaction, or external side effect receives identical protection.

Record during tests:

~~~text
driver version and topology
retryReads / retryWrites settings
session/transaction usage
writeConcern / readConcern
readPreference / server selection
serverSelectionTimeout / socket/connect timeouts
max connection pool size and wait queue behavior
```

Never wrap business retries around the SDK without accounting for enabled SDK retries.

### 19.2. Election Failovers

When the primary drops:

- The driver may temporarily fail to select a suitable server.
- Writes requiring a primary fail or time out until election finishes.
- Read preference may route reads to secondaries if allowed by consistency contracts.
- SDK internal retries can add attempts during the election window.

Leader-loss tests must observe **command started/succeeded/failed events**, server selection times, logical deadlines, and idempotency outcomes.

### 19.3. `maxTimeMS` Is Not the Whole Request Deadline

A server-side execution limit does not cover client-side pool wait, server selection, network retries, or serialization. Combine it with **client/network deadlines** per driver API rather than assuming `maxTimeMS=300` guarantees the Java call completes in 300 ms.

### 19.4. Transaction Commit Unknown Outcomes

For transactions, driver/transaction protocols define error labels and retry rules per version. A commit timeout can yield an **unknown transaction commit result**. Never blindly re-run the entire business transaction and duplicate side effects when the documented pattern calls for resolving the commit outcome.

### 19.5. Never Grow Pools Unboundedly

`Java pods × max pool connections × discovered MongoDB servers` can yield huge connection counts. Test scaling/failover at expected peak pool usage; oversized pools can overload `mongod` CPU, memory, and context switching.

### 19.6. Breaker Scope

One slow shard in sharded MongoDB does not mean the whole cluster is dead. Where the app knows routed shard/tenant classes, partition bulkheads/metrics accordingly; avoid guessing shard placement from app keys when `mongos` manages chunk routing and migrations.

## 20. Cassandra/ScyllaDB: Consistency Levels, Timeouts, and Speculative Execution

Cassandra/ScyllaDB rely on replica placement, coordinators, token awareness, and consistency levels. Retry policies must honor business guarantees.

### 20.1. Never Arbitrarily Downgrade `LOCAL_QUORUM`

Suppose RF=3 in a DC and a write requires `LOCAL_QUORUM`. If a replica slows down, the coordinator may time out. Silently falling back to `ONE` to return success changes **consistency and durability expectations**. Drivers offer dedicated retry policies for read/write timeouts; avoid broad retries on every `WriteTimeout`.

### 20.2. Write Timeouts Have Uncertain Outcomes

The coordinator may time out after some replicas already applied the write. Clients cannot conclude "nothing was written." For non-idempotent counters or updates, blind retries corrupt state; use operation IDs or domain conditional logic.

### 20.3. Speculative Execution Differs from Sequential Retries

Some drivers support **speculative execution**: sending a parallel request to another coordinator if the first stalls. This can trim tail latency for eligible **idempotent requests**, yet:

- Increases **concurrent** attempts without waiting for failure.
- Amplifies load on replicas and coordinators.
- Must count toward global retry/extra-attempt budgets.
- Is unsafe for non-idempotent operations.

A dashboard counting only "retries after errors" misses speculative attempts completely.

### 20.4. Hot Partitions

Throttling on a hot tenant will not be cured by switching coordinators if every request hits the same replica set for that partition. Fix partition-key design, per-tenant admission/rates, or workload shaping.

### 20.5. Test Case

~~~text
Fault: one replica becomes slow.
Read CL: LOCAL_QUORUM.
Verify: no silent downgrade, bounded attempts,
        p99/deadline, write outcome correctness.
```

## 21. DynamoDB: Throttling, SDK Retries, and Hot Partitions

The DynamoDB SDK implements built-in retries per mode/version. When layering application resilience on top, check whether the **SDK already enforces retry quotas, backoff, and adaptive behavior** to avoid stacking.

### 21.1. Throttling Is Not Just a Network Timeout

A throttled write reflects capacity or hot-partition limits. Immediate burst retries on the same key worsen throttling. Instead:

- Honor throttling hints/exceptions.
- Use backoff with jitter.
- Cap in-flight attempts.
- Inspect partition-key skew, consumed capacity, and throttled counts.
- Apply per-tenant admission/rate budgets where needed.

### 21.2. Per-Partition vs. Global

A table may have plenty of total capacity while one partition key is heavily throttled. A table-wide breaker needlessly blocks healthy keys. If route metrics are trustworthy, isolate per-tenant/key-class limits without spawning millions of per-key breakers.

### 21.3. Conditional Writes

`ConditionalCheckFailed` typically signals a domain concurrency/condition failure, **not a transient availability outage** to retry with the same stale request. Read current version/outcome and decide per domain rules.

### 21.4. Transactions and Idempotency

When using transactional write APIs with supported client request tokens and retry semantics, follow the contract; never assume arbitrary `BatchWrite`/`Update` requests are deduplicated automatically by the service.

### 21.5. Required Experiment

~~~text
Inject throttling at hot partition / lower provisioned test capacity.
Measure:
  logical requests
  SDK-level attempts
  throttle responses
  backoff distribution
  retry budget denials
  in-flight attempts
  deadline failures and recovery
```

## 22. Redis: Cluster Topology, Non-Idempotent Commands, and Timeouts

Redis spans standalone, Sentinel, and Cluster deployments; connection and topology errors require distinct retry rules.

### 22.1. Topology Signals

In Redis Cluster, clients encounter `MOVED`/`ASK` redirections during slot migrations, alongside `TRYAGAIN` or cluster-state errors with version-specific retry guidance. Topology refreshes/redirections are not **business retries**. Track attempted commands after driver rerouting.

### 22.2. Never Blindly Retry `INCR`

~~~text
Client sends INCR stock_reserved.
Redis applies increment.
Network drops ACK.
Client sends INCR again.
```

The counter increments twice. Use idempotency/domain transactions rather than treating `INCR` like `GET`.

### 22.3. `SET` vs. Side Effects

`SET key sameValue` can be idempotent on final value, whereas expirations, streams/pubsub events, Lua scripts, or hooks carry different semantics. Evaluate the **end-to-end operation**.

### 22.4. Redis Failover and Unreplicated Data

Redis replication is usually asynchronous; failovers can lose recently acknowledged writes within failure windows depending on persistence and replication settings. Retrying or returning HTTP 200 cannot fix a durability gap. `WAIT` has specific acknowledgement semantics yet does not turn every write into a consensus transaction.

### 22.5. Saturation Vulnerability

Adding client connections or heavily pipelining into a hot primary drives up queue, memory, and network pressure. Enforce concurrency/queue bounds and command timeouts **per primary/hash-slot path** where feasible.

## 23. Elasticsearch/OpenSearch: Bulk Indexing, Rejections, and Search Queues

Search-oriented NoSQL engines maintain query/indexing thread pools, shard allocations, and refresh cycles.

### 23.1. Bulk APIs Can Partially Succeed

A bulk indexing request can return HTTP-level success while reporting **item-level failures**. Never replay the entire bulk blindly when some items already applied.

Design:

- Inspect per-item success/failure statuses.
- Retry only eligible failed items.
- Use stable document IDs/versioning where appropriate.
- Bound bulk size, concurrency, and retries.
- Monitor queues, rejections, 429s, and disk watermarks.

### 23.2. Search Fallbacks

A search endpoint may tolerate stale results within a declared window, yet an "inventory availability query" backed by a search index should never authorize sellable stock quantities. Fallbacks must preserve business correctness.

### 23.3. Retries Do Not Speed Up Index Refresh

An acknowledged document write is not immediately searchable until refresh/indexing catches up. Tight-loop search retries add load without speeding up freshness proportionally. Use versioned visibility SLIs and proper backoff/wait policies.

### 23.4. Hot Shards

A wildcard query hitting many shards triggers scatter-gather fanout, making cluster attempt concurrency several times higher than logical HTTP request counts. Concurrency caps must account for **fanout**, not just incoming HTTP requests.

## 24. Cosmos DB for NoSQL: RU Throttling and Session Correctness

Cosmos DB enforces request-unit (RU) budgets and returns throttling statuses with version/mode-dependent SDK retry behavior.

### 24.1. 429s and Per-Partition Workloads

When RU/s or physical partition limits are hit, the SDK auto-retries using backoff and throttling hints. Adding outer app retries without accounting for SDK retries multiplies attempts and stretches latency. Measure RU charge, throttle rate, partition-key distribution, and deadlines.

### 24.2. ETag Conflicts

Optimistic concurrency failures (e.g., HTTP 412) are domain concurrency conditions; never retry stale ETags blindly. Re-read the resource and resolve per business logic.

### 24.3. Session Tokens

If users require read-your-writes across regions/replicas, failing over to an arbitrary read region without preserving session tokens can return stale state. Circuit breakers do not guarantee causal/session consistency on their own.

### 24.4. Bulk Executors and Concurrency

Batch/bulk modes spawn many concurrent suboperations inside the SDK. An application semaphore wrapping each bulk call will not cap backend suboperations if the library fans out; measure **actual in-flight requests/RU**.

## 25. NoSQL Matrix: Cause → Test → Guardrail

| Engine / Access Path | Typical Fault | Guardrail to Verify |
|---|---|---|
| MongoDB replica set | Primary election | Bounded driver selection/retries, unknown write outcomes, breaker recovery |
| MongoDB sharded | One slow shard | Per-route/operation limits, avoid cluster-wide false-open |
| Cassandra/ScyllaDB | Replica timeout/hot partition | No CL downgrade, speculative attempts counted, quorum safety |
| DynamoDB | Hot-key throttling | SDK retry budget + backoff/jitter + per-key admission |
| Redis Sentinel/Cluster | Promotion/slot redirection | Topology refresh, no duplicate non-idempotent commands |
| Elasticsearch/OpenSearch | Bulk 429/item failures | Item-level retries, bounded bulk concurrency |
| Cosmos DB | RU 429/hot partitions | Honor throttling, bound attempts, session consistency |

Retry correctness depends on **SDK, topology, consistency mode, and operation type**; verify exact error names and behaviors against your application's actual versions.

## 26. Test Design: Baseline and Failure Models

You cannot claim a retry budget or breaker "works" from a single unit test.

### 26.1. Representative Workload

Staging example:

~~~yaml
workload:
  logicalRps: 1000
  durationMinutes: 20
  trafficMix:
    orderGet: "65%"
    orderUpdateConditional: "20%"
    inventoryReservation: "10%"
    analyticsQuery: "5%"
  partitionDistribution:
    normal: "realistic-skew"
    hotTenantShare: "20%"
  targets:
    apiP99Ms: 300
    successfulBusinessWritesPreserveInvariants: true
    allRequestsFinishOrFailWithinDeadline: true
~~~

Figures are **test assumptions**, not benchmarks for any specific NoSQL engine. Derive traffic mix, document sizes, and partition skew from anonymized production telemetry and business workloads.

### 26.2. Include Three Phases

~~~text
Phase A: Healthy baseline (5 min)
Phase B: Fault injection / overload (10 min)
Phase C: Recovery and traffic normalization (5 min)
~~~

Measure **recovery**, because many systems close breakers and immediately trigger a retry storm right as the backend heals.

### 26.3. Fault Injection Tiers

1. **Unit:** Deterministic fake backend returning successes, failures, and timeouts.
2. **Integration:** SDK against local/staging NoSQL with proxy delays.
3. **Cluster:** Degraded node/AZ/shard, failover/rebalance.
4. **End-to-end:** Gateway → API → SDK → NoSQL with full traffic mix and data correctness checks.

Execute destructive network partitions or process kills only in **test or explicitly authorized environments**. For managed NoSQL where node kills aren't exposed, use throttling/latency wrappers or vendor-supported chaos drills and verify real SLOs.

### 26.4. Baseline Artifacts to Capture

~~~text
appVersion, sdkVersion, retry config at every tier
NoSQL topology/replication and consistency
dataset size and partition skew
CPU, heap/GC, thread and connection pools
logical RPS, backend attempts RPS, p50/p95/p99
read/write error rate, throttling, queue wait
baseline business invariant verification
```

Never test on 100k documents and claim equivalent stability at 100M documents in production.

## 27. Test Matrix for Retry Budgets

| Scenario | Injected Fault | What to Verify |
|---|---|---|
| Transient 1-attempt failure | First attempt fails, second healthy | Retries once if tokens/deadline permit |
| Persistent failure | All attempts fail | Never exceeds `maxAttempts` or global retry budget |
| SDK internal retries | Driver retries before throwing | Total backend attempts stay within real budget |
| Nested retries | Gateway and app both enable retries | Attempts do not multiply past target cap |
| Token exhaustion | Deliberately drain retry budget | New requests fail/return cleanly; no stealth retries |
| Zero original traffic | No legitimate incoming requests | Retry budget never refills from retries |
| High-QPS burst | 10× traffic for 5 s | Bounded burst, metrics, and backend attempts |
| Low QPS | 1 original request/minute | No unintended starvation beyond policy |
| Hot tenant | One tenant causes 80% of errors | Does not exhaust budget for other tenants |
| Network write timeout | ACK lost after commit | Never double-applies mutation |
| Conditional conflict | Stale `ExpectedVersion` | No blind retries |
| 429 throttling | Server capacity exceeded | Backoff, jitter, honors hints, admission |
| Nearly expired deadline | Retry would exceed remaining budget | Never fires new attempt |
| Cancellation | Client cancels mid-backoff | Stops retrying immediately |
| App autoscale | 10 → 50 pods | Fleet-wide budget stays bounded |
| Rolling restart | Retry tokens reset | Clean startup without immediate retry burst |
| Breaker `OPEN` | Dependency short-circuited | Zero backend retry attempts |
| Half-open probe | Only one probe allowed | Retry layer does not fire concurrent probes |

### 27.1. A Key Assertion

Given **original requests** \(N\) and **extra backend attempts** \(R\):

\[
\mathrm{retryAmplification}=\frac{N+R}{N}
=1+\frac{R}{N}
\]

With a 10% budget:

\[
\frac{R}{N}\le0.10
\]

**Apply this formula only when `N` counts logical operations in the same scope and `R` includes all extra attempts**, including SDK proxies, hedging, and speculative executions generating real load. When traffic spans partitions/regions, report per-scope so one hot shard's burst isn't masked.

### 27.2. Distinguish Retry Rate from Retry Success

Two cases:

~~~text
Case A:
  100 retries issued
  95 recover successfully

Case B:
  100 retries issued
  0 recover successfully
~~~

Same retry rate, **completely different value**. When retry success collapses and the backend is overloaded, cut attempts and fail faster instead of expanding the budget.

### 27.3. Measure Overload, Not Just Successes

A retry policy might lift lab success from 96% to 98% while quadrupling backend attempts and pushing p99 from 150 ms to 800 ms. "Higher success" is not enough; evaluate **latency SLOs, error budgets, overload recovery, and business correctness**.

## 28. Test Matrix for Circuit Breakers

### 28.1. Healthy Traffic Must Not Trip the Breaker

Inject 0–1% baseline transient errors alongside legitimate 404s, validation errors, and conditional conflicts. Assert the breaker **never false-trips** on domain outcomes.

### 28.2. Persistent Downstream Failure

Backend returns consecutive 503s/timeouts. Assert:

- `CLOSED` → `OPEN` per window/min calls.
- Real backend attempts drop sharply after `OPEN`.
- Local short-circuit errors rise with clear labels.
- API latency drops into fail-fast range.
- Critical writes never return fake success.

### 28.3. `HALF_OPEN`

After the open delay:

- Concurrent probes stay within configured cap.
- Failed probes return state to `OPEN`.
- Successful probes transition to `CLOSED` per policy.
- Queued backlogs do not stampede the backend at once.

### 28.4. False-Positive Domain Errors

Send 1,000 `GET`s for nonexistent keys; DB returns `NOT_FOUND` per contract. The breaker **must stay `CLOSED`** because that is a valid business outcome, even if the API maps it to HTTP 404.

### 28.5. Partial Failure

Only one shard/region fails:

~~~text
Shard A: 95% failures
Shard B: healthy
Shard C: healthy
~~~

Verify breaker scope: a single shared breaker lets A block B and C. Consider route-level limits or operation isolation without exploding per-key circuit states.

### 28.6. Breaker + Concurrency Cap

When a local traffic burst fills the bulkhead, `BulkheadRejected` must be classified as **local saturation**; it must not increment `dependencyFailureCount` and false-trip the breaker, unless policy explicitly treats saturation as a signal with clear definitions.

### 28.7. Flapping

Backend alternates healthy/failing every 2 seconds. Rapid open/close cycling makes success and latency erratic. Test open windows, minimum sample counts, half-open probes, and jittered recovery to stop **flapping**.

## 29. Test Matrix for Concurrency, Queues, and Bulkheads

### 29.1. Stepped Load Ramp

A stepped load test:

~~~text
500 RPS for 3 min
1,000 RPS for 3 min
1,500 RPS for 3 min
2,000 RPS for 3 min
Reduce to 500 RPS for 3 min
~~~

At each step, record in-flight count, queue depth, queue wait, success rate, p99, DB saturation, and retry amplification. **Find the knee point**: the QPS where latency shoots up due to queueing.

### 29.2. Concurrency Limiter Truly Holds the Cap

If `maxConcurrentDbAttempts=80`, a test with 500 simultaneous callers must verify:

~~~text
max observed SDK attempts in flight <= 80
local rejection/queue bounded
all permits released on success/error/cancel/timeout
~~~

**Internal SDK fanout/retries** can let 80 outer permits wrap 80 logical calls while firing more than 80 transport attempts. Clarify what is capped; if capping backend attempts, instrument or enforce at that layer.

### 29.3. Thread-Pool and Heap Pressure

A spike queues 10,000 waiting requests. With an unbounded pending queue, memory, GC, and threads blow up before DB saturation is obvious. Test pending caps and rejection latency.

### 29.4. Isolating Analytics

Run heavy analytics queries up to their full concurrency cap while critical writes continue arriving. Assert critical writes retain dedicated permits and stay within SLO or planned graceful degradation.

### 29.5. Permit Leaks

Inject exceptions during:

- Connection acquisition.
- Backend timeout.
- Serialization/deserialization.
- User cancellation.
- Breaker-open short circuit.
- Unexpected runtime exceptions.

After every exception path, `availablePermits` must return to its expected count **once no operations remain active**.

### 29.6. Queue Timeouts

A request with 10 ms left on its deadline must never wait 300 ms for a semaphore. Assert `queue wait <= remaining deadline` and zero backend requests sent past expiration.

### 29.7. Recovery

After a 5-minute outage, the backend recovers. Limiter/queue/breaker/retry policies must not dump 100k queued operations simultaneously. Measure time to stable normal p99 and post-recovery error rates.

## 30. Integrated Fault Injection Matrix

Run these tests in **lab/staging or approved environments** with synthetic keys, bounded traffic, and stop conditions.

| Fault | Safe Simulation Method | Expected Observation |
|---|---|---|
| Network latency +250 ms | Proxy/test transport delay | Deadlines enforced, no burst retries |
| 10% packet loss | Controlled proxy | Retry budget holds, breaker avoids hair-trigger trips |
| 100% dependency timeout | Stub/proxy drop | Breaker `OPEN`, attempts drop, fail-fast errors |
| Primary election | Staging cluster failover | Driver discovery, idempotent outcomes |
| One shard slow | Key-selected delay | Per-route isolation or graceful degradation |
| All replicas slow | Throttle staging resources | Concurrency/queue bounds, load shedding |
| Throttling/429 | Stub or capped test capacity | Jitter, SDK hints, retry cap |
| Connection pool exhaustion | Low pool limit in lab | No infinite waits, local rejections classified |
| DNS/seed failure | Cold-start with one endpoint down | Alternate discovery, bounded deadlines |
| Read consistency unavailable | Simulated quorum loss | No unsafe downgrade |
| Write ACK lost | Commit then drop response in stub | Zero duplicate payments/reservations |
| CDC/index lag | Delay read-model updates | No stale fallback for critical reads |
| Client cancellation | Cancel after request sent | Zero new retries, permits released |
| Wall-clock jump | Inject clock jump in monitoring | Monotonic deadlines unaffected |
| 10× traffic burst | Bounded load generator | Admission cap holds, zero OOM |
| Gradual recovery | Restore backend health | Half-open probes, no herd |
| Frequent flaps | Alternate healthy/failing | Stable breaker hysteresis |
| Single-tenant spike/bug | Key-specific heavy workload | Tenant isolation, no cluster-wide starvation |
| App autoscale | Increase pod count in lab | Fleet attempt budget stays bounded |
| SDK retry mode switch | Toggle built-in retries | No double amplification |

### 30.1. Fault Injectors Need Counters

For network delays and packet drops, verify **how many attempts actually hit the fault**. Reporting "10% errors injected" when only 1% of real DB calls traversed the proxy proves nothing about the whole path.

### 30.2. Never Break Production Safety to Test Faults

Do not sever production networks or force quorum loss on live user environments just to "test the breaker," unless governed by an approved chaos program with guardrails and rollback. Staging tests must use synthetic data, bounded durations, and capped volumes.

### 30.3. Recovery Phases Must Be Measured

~~~text
T_fault_start
T_error_rate_detected
T_breaker_open
T_backend_attempts_drop
T_fault_removed
T_first_successful_probe
T_breaker_closed
T_api_slo_recovered
```

If the breaker closes at `t=10s` while API p99 stays degraded until `t=5 min` due to a backed-up queue, "breaker recovered" is not end-to-end service recovery.

## 31. Open-Loop and Closed-Loop Load Generators

### 31.1. Closed-Loop

Each virtual user sends one request, waits for the response, then sends the next. When the backend slows down, **arrival rate drops naturally**, masking overload.

### 31.2. Open-Loop

The generator dispatches requests on a target arrival schedule independent of latency (within harness limits). When the backend stalls, requests queue up and expose saturation accurately.

### 31.3. Coordinated Omission

If a tool measures latency only for requests that started once a generator slot freed up, requests **that should have arrived while the generator waited** vanish from the histogram. That is coordinated omission, producing artificially rosy p99s.

To test retries and bulkheads accurately, record:

- Scheduled arrival rate.
- Actual sent arrival rate.
- Logical user-visible latency, including queueing.
- Dropped/rejected requests.
- Backend attempt latency.
- Generator CPU/network saturation.

### 31.4. Load Generators Have Capacity Limits Too

If a 1-vCPU VM cannot generate 20,000 req/s, claiming "the DB survived 20k" is invalid. Prove the generator hit the target offered load without bottlenecking.

## 32. A/B Testing Resilience Policies

A comparison design:

~~~text
Policy A:
  3 retries at every layer
  no shared budget
  no bulkhead
  fixed backoff 100ms

Policy B:
  coordinated SDK/business retry
  total retry budget 10%
  jittered backoff
  per-route deadline and bulkhead
  circuit breaker with limited probes
~~~

Run under the **exact same dataset, fault type, offered load, and key distribution**. Compare:

- Logical success rate.
- Business correctness/duplicate effects.
- User-visible p95/p99.
- Backend attempt amplification.
- Time spent overloaded.
- Pool saturation, heap, and GC.
- Recovery duration after fault removal.

Policy B may return more fail-fast errors during the fault while recovering dramatically faster. Evaluate against **business SLOs and tradeoffs**, not simply "which policy returned the most HTTP 200s."

## 33. Metrics Needed to Validate These Mechanisms

### 33.1. Separate Three Metric Layers

**User-facing logical requests**

- Logical request rate by endpoint/operation class.
- End-to-end latency p50/p95/p99, including queue wait.
- Successes, application errors, timeouts, and cancellations.
- Business correctness: duplicates, stale reads, lost writes/`UNKNOWN` outcomes.

**Application protection controls**

- Retries allowed/denied, remaining tokens.
- `attemptNumber`, total extra attempts, jitter/backoff durations.
- Breaker `CLOSED`/`OPEN`/`HALF_OPEN`, state transitions, probe outcomes.
- Bulkhead active permits, saturation, queued, rejected, wait durations.
- HTTP/gateway timeouts, load shedding, fallback types and ages.

**NoSQL/backend**

- Actual command/SDK transport attempts (not just logical calls).
- Per-shard/region read/write QPS, latency, throttling.
- Connection pool active/idle/waiters.
- CPU, memory, disk I/O, compaction, replication/failover metrics.
- Server-selected routes, consistency/write concerns, quorum/leader failures.

### 33.2. Keep Metric Scopes Consistent

Retry ratio over a window:

\[
\mathrm{retryRate}=
\frac{\mathrm{extraBackendAttempts}}
{\mathrm{initialBackendAttempts}}
\]

If the denominator includes all incoming requests while the numerator tracks only `GET` paths, the ratio is skewed. Match `service`, `route`, `operationKind`, `region`, and window. When a request fans out across shards, separate **logical retry attempts** from **physical backend operations**.

### 33.3. Breaker Short-Circuit Rate

\[
\mathrm{shortCircuitRate}=
\frac{\mathrm{circuitDeniedCalls}}
{\mathrm{circuitDeniedCalls}+\mathrm{breakerPermittedCalls}}
\]

This measures calls hitting the breaker, not the user request failure rate. One logical request may hit a breaker multiple times; report logical success rates separately.

### 33.4. Bulkhead Saturation

\[
\mathrm{permitUtilization}=
\frac{\mathrm{activePermits}}
{\mathrm{configuredPermitLimit}}
\]

Utilization near 100% signals potential saturation, though if `queue=0` and `errors=0` under steady load it may simply mean tight sizing. Read it alongside queue wait, rejection rate, and latency.

### 33.5. Error Taxonomy

A useful classifier:

~~~text
DB_TIMEOUT
DB_THROTTLED
DB_LEADER_CHANGED
DB_QUORUM_UNAVAILABLE
DB_CONNECTION_FAILURE
DB_CONDITIONAL_CONFLICT
DB_NOT_FOUND
DB_AUTHENTICATION
LOCAL_BULKHEAD_REJECTED
LOCAL_CIRCUIT_OPEN
LOCAL_DEADLINE_EXPIRED
CLIENT_CANCELLED
UNKNOWN_WRITE_OUTCOME
~~~

Never lump everything into `db_error=true`, or you lose the ability to separate retryable faults from breaker signals.

### 33.6. Histograms and Percentiles

Use histograms/buckets aligned with service SLOs to aggregate p95/p99 across pods; **never average per-pod p99s** and treat the result as service-wide p99.

### 33.7. Sample Dashboard Numbers

| Metric | Baseline | During Fault | Post-Recovery |
|---|---:|---:|---:|
| Logical RPS | 1,000 | 1,000 offered | 1,000 |
| Backend attempts/s | 1,015 | 1,085 | 1,012 |
| Retry attempts/initial | 1.5% | 8.5% | 1.2% |
| Breaker `OPEN` duration | 0 s | 40 s | 0 s |
| DB in-flight peak | 45 | 80 (cap 80) | 45 |
| Bulkhead rejected/s | 0 | 90 | 0 |
| API p99 | 145 ms | 290 ms successful* | 150 ms |
| API error rate | 0.05% | 14% | 0.07% |
| Duplicate business effects | 0 | 0 | 0 |

**Hypothetical figures.** `290 ms successful*` covers **successful requests only**, not full user-visible latency/outcome SLIs. Fast short-circuits can make success p99 look great even as availability plunges.

### 33.8. Censoring and Timeout Samples

If 30% of requests time out at 300 ms, computing p99 solely over the 70% successes introduces bias. Report:

- Success-within-deadline rate.
- Timeout/error/short-circuit rates.
- Latency distributions broken down by outcome.
- Offered load vs. accepted load.

Failed requests lack a completion latency—a timeout sample is a **censored outcome**, so never equate the timeout cap with exact backend latency.

## 34. Concrete SLIs/SLOs and Acceptance Criteria

A test plan might declare:

~~~yaml
resilienceTest:
  endpoint: "GET /orders/{id}"
  conditions:
    offeredRps: 1000
    fault: "backend timeouts for 60 seconds"
  targets:
    maxAttemptsPerLogicalRead: 3
    extraBackendAttemptsRatio: "<=0.10 per 1-minute window"
    maxDbAttemptsInFlightPerPod: 80
    maxPendingAttemptWaitMs: 20
    noNewAttemptAfterDeadline: true
    breakerHalfOpenMaxProbes: 2
    allOutcomesObservedWithinDeadlineMs: 300
    noStaleReadWhenSessionRequiresVersion: true
    noDuplicateWriteEffects: true
  observations:
    recordLogicalAndPhysicalAttempts: true
    runHealthyFaultRecoveryPhases: true
    monitorFleetAsPodsScale: true
~~~

This is a **sample SLO template** for tests, not an official config. `extraBackendAttemptsRatio` needs an explicit denominator and rolling window; burst allowances in a bucket can exceed the ratio over short sub-windows unless coordinated.

### 34.1. Combine Availability and Safety

Two assertions:

~~~text
Availability:
  user requests finish successfully or with controlled error
  under documented deadlines.

Safety:
  no acknowledged inventory/payment mutation is duplicated,
  and no read/write consistency contract is silently downgraded.
~~~

A test achieving tiny p99 because the breaker returns `503` to everyone satisfies "fast response" yet **fails business availability targets**.

### 34.2. Criteria While Breaker Is `OPEN`

Example:

- Backend attempts drop by `>=90%` on the guarded path within 10s of opening.
- Application short-circuit error latency `p99 <= 20 ms` (excluding upstream).
- Any read-only fallback carries a freshness watermark.
- Zero critical writes routed through unsafe fallbacks.

Numbers are examples; tune per SLO, environment, and real overhead.

### 34.3. Recovery Criteria

- `HALF_OPEN` probe concurrency `<= configured permits`.
- Recovery produces no burst exceeding safe cluster capacity.
- Success rate returns to healthy SLO within the recovery target.
- Zero leaks in bulkheads, queues, or pools.
- Zero requests lingering past deadlines.

### 34.4. Error Budgets During Testing

Fault injection deliberately lowers availability; maintain a dedicated **chaos budget** and test guards so live users stay protected. Never treat production SLO error budgets as implicit permission to break live clusters.

## 35. Analyzing a Hypothetical Test

Scenario:

~~~text
Traffic: 800 original order reads/s
Fault: hot shard delayed 750 ms for 2 minutes
SDK retries: 2 attempts max
App retries: 3 attempts max
Gateway retries: 2 attempts max
API timeout: 300 ms
~~~

### 35.1. Multiplier Bounds

If `2, 3, 2` represent **max attempts**:

\[
A_{\max}=2\times3\times2=12
\]

Potential attempt load:

\[
800\times12=9\,600/s
\]

With a 300 ms API deadline and a 750 ms backend delay, most attempts cannot finish within the user deadline. Stacked SDK/app/gateway retries **generate load while adding zero user successes**.

### 35.2. With a 5% Budget and Per-Pod Bulkhead

Suppose the fleet caps extra backend attempts at 5%:

\[
800\times0.05=40\ \mathrm{extraAttempts/s}
\]

In steady state, total attempts stay around 840/s before breakers and admission kick in. Concurrency caps hold in-flight load within safe limits, and the breaker opens once the fault is clear. **Error rates rise**, yet the system avoids self-amplifying collapse.

### 35.3. What to Measure Before Changing Policy

If you raise the global retry budget from 5% to 20%:

- Do **successful responses within 300ms** actually increase?
- Or do only attempts, queues, and p99 grow?
- Do healthy shards slow down too?
- Does the breaker recover more slowly?
- Do unknown outcomes or duplicate writes rise?

Never adopt a larger retry budget just because failure percentages dipped in a low-load lab run.

## 36. Runbook When NoSQL Begins Overloading

### Step 1 — Isolate the Source of the Fault

Inspect:

~~~text
Logical RPS vs actual backend attempts RPS
Per-route/tenant hotness
DB latency and throttling
Client pool wait / queue wait
Breaker states
Retry tokens and denials
Failover/election/replication
Application CPU/heap/GC
~~~

An API stalling on Java GC cannot be cured by tripping a database circuit breaker.

### Step 2 — Verify Data Correctness

- Are there `UNKNOWN` write outcomes?
- Are counters, transactions, or payments auto-retrying?
- Did any read path downgrade consistency?
- Are user-visible fallbacks stale beyond policy?

If data correctness is suspect, **fence unsafe operations first** and investigate idempotency/authority.

### Step 3 — Controlled Load Shedding

Depending on root cause:

- Apply rate/admission controls on noncritical endpoints.
- Enforce bounded retry budgets; stop retrying overload.
- Lower concurrency for expensive queries.
- Pause nonessential batch/backfill jobs.
- Keep per-request deadlines short enough to prevent resource pileups.
- Protect dedicated critical-write bulkheads.

Never blindly raise all pools and thread counts without measuring source saturation.

### Step 4 — Verify Breakers

- Separate real dependency failures from local rejections.
- Confirm breakers opened only for the impacted shard/region/operation.
- Never force-reset breakers `CLOSED` while the backend is still failing.
- Keep `HALF_OPEN` probes limited and monitored.

### Step 5 — Recover

- Watch leader/topology recovery and replication catch-up.
- Ramp traffic back gradually; avoid thundering herds.
- Monitor queue draining, pool recovery, open breakers, and tokens.
- Reconcile `UNKNOWN` write outcomes.
- Confirm endpoint success rate, p99, and correctness.

### Step 6 — Post-Incident

Record:

~~~text
Root trigger: DB/partition/network/client/pool?
Amplification by gateway/service/SDK?
Time to circuit OPEN and recovery?
Max in-flight and queue depth?
Any consistency/duplicate effects?
Which limiter prevented cascade?
What fault/load test was missing?
~~~

## 37. Common Configuration Mistakes

| Anti-pattern | Why It Is Dangerous | Better Approach |
|---|---|---|
| Every layer retries 3 times | Multiplicative attempts | Coordinate one policy across layers |
| Retries without deadlines | Retries keep running after user left | Propagate overall deadline |
| Retrying non-idempotent writes | Duplicate effects | Operation ID / outcome lookup |
| Retrying immediately on 429 | Worsens overload | Backoff + jitter + server hints |
| Retrying when breaker is `OPEN` | Pointless load | Fail fast or safe fallback |
| Holding DB semaphore during backoff | Wastes useful capacity | Release per-attempt permits |
| Unbounded thread queues | High memory/GC and latency | Bounded queues / load shedding |
| Capping only requests/s | Rising latency explodes in-flight work | Enforce concurrency caps |
| Per-pod caps only | Autoscale inflates fleet cap | Fleet-level capacity budgets |
| Counting 404s as breaker failures | False `OPEN` trips | Domain-aware classification |
| Counting bulkhead rejects as DB outages | False `OPEN` trips | Separate local vs. remote errors |
| `HALF_OPEN` admitting all calls | Recovery storm | Bounded probe permits |
| One cluster-wide breaker | One hot shard blocks healthy shards | Scope by route/operation |
| Per-key breakers everywhere | Cardinality/memory leak | Group keys into bounded classes |
| Stale inventory fallback | Violates correctness | Fail closed / authoritative source |
| Downgrading `QUORUM` write to `ONE` | Weakens durability | Preserve data contract |
| Growing connection pools indefinitely | Exhausts DB/server resources | Measure saturation first |
| Measuring only successful p99 | Hides timeouts/rejections | Outcome SLIs + percentiles |
| Ignoring SDK internal attempts | Fake retry budget | Instrument real transport calls |
| Unit tests without load tests | Misses cascading failures | End-to-end fault + load tests |
| Tests without hot keys | Hides partition bottlenecks | Realistic key skew |
| Closed-loop load tests only | Coordinated omission | Open-loop offered-load tests |
| Retrying all errors identically | Pointless on auth/validation errors | Per-operation classifiers |
| Opening breaker on 2 samples | Flapping | Minimum calls and windows |
| Skipping recovery tests | Reopening triggers herds | Test `HALF_OPEN`/ramp loads |
| Same `maxAttempts` for every endpoint | Ignores risk/SLO differences | Per-operation-class caps |
| Calling `sleep` on event loops | Blocks async threads | Non-blocking schedulers |
| Not releasing permits on cancel | Leaks and starvation | `finally`/cancel lifecycles |
| Treating HTTP 202 as committed write | Breaks contract | Explicit accepted/pending states |

## 38. Case Study A — Retry Storm During Primary Failover

### Context

A MongoDB replica set switches primary. Gateway, Java Order Service, and Java driver each configure independent retry policies.

~~~text
Incoming requests: 1,500/s
Gateway maxAttempts: 2
Service maxAttempts: 3
SDK maxAttempts: 2 for eligible operation
~~~

### Symptoms

Election lasted only a brief part of the outage, yet afterward the DB kept receiving multiples of normal traffic. CPU and connection pools saturated, breakers tripped, and user-visible RTO dragged out.

### Root Cause

Nested retries yielded up to \(2\times3\times2=12\) attempts per request. Uncoordinated retries lacked a global attempt budget, and some attempts ran even after the gateway timed out.

### Remediation

- Document driver retry semantics and topology versions.
- Disable redundant gateway retries on writes.
- Propagate per-request deadlines into the SDK.
- Enforce retry budgets on **actual backend attempts**.
- Cap in-flight calls/queues, limit half-open probes, and ramp recovery gradually.
- Reconcile `UNKNOWN` write outcomes.

**Lesson:** You cannot fix retry storms just by "shortening election time"; you must fix client-side retry behavior.

## 39. Case Study B — Counter Incremented Twice After Timeout

### Context

Redis `INCR reservedQuantity` executed, then the ACK was lost. The Java service retried the command simply because the exception was `SocketTimeoutException`.

### Consequence

The counter incremented twice even though one Order was placed once. The circuit breaker did not protect correctness because breakers only stop traffic once failure thresholds trip.

### Remediation

Add idempotency operation keys, atomic reservations/domain transactions, outcome checks on `UNKNOWN` ACKs, and distinguish **retryable network events** from **retry-safe business mutations**. Test "commit then drop ACK" fault injection rather than only "drop request before server."

## 40. Case Study C — `HALF_OPEN` Triggers a Herd

### Context

A breaker stays `OPEN` for 10 seconds; as soon as the timer expires, all waiting requests flood into the backend together.

### Consequence

A newly recovered shard absorbs thousands of simultaneous in-flight calls, queues spike, timeouts cascade, and the breaker snaps back `OPEN`. The system flaps.

### Remediation

Cap `HALF_OPEN` probe permits, ramp concurrency gradually, avoid unbounded waiting queues in front of the breaker, add backoff jitter, and measure full recovery time. **One successful probe** does not prove capacity for full traffic.

## 41. Case Study D — Circuit Breaker Trips on HTTP 404

### Context

An Order lookup endpoint receives 10,000 requests for nonexistent IDs. The Java adapter maps `404`/`NotFound` to a generic exception, and the breaker counts them as dependency failures.

### Consequence

The breaker trips `OPEN` and blocks valid `GET` and `PUT` traffic even though the DB is healthy.

### Remediation

Apply domain-aware classification: `NotFound` is a valid business result and `ConditionalConflict` is a concurrency outcome; only genuine system failures, throttling, and timeouts feed the breaker, with separate latency/call metrics. Test that a 404 storm **never opens the breaker**.

## 42. Case Study E — One Hot Tenant Blocks the Whole Cluster

### Context

Tenant `T1` drives 80% of writes to a single partition key and gets throttled constantly. One shared circuit breaker guards the entire database.

### Consequence

`T1` trips the breaker `OPEN`, blocking healthy tenants `T2..T100` too.

### Remediation

Split per-tenant admission/rate budgets and per-operation classes; use route-aware metrics and redesign partition keys if needed. Never create unbounded per-user/per-key breakers. Protect shared cluster capacity and tenant fairness.

## 43. Case Study F — Concurrency Permit Held During Backoff

### Context

A developer acquires a semaphore permit outside the entire retry loop and calls `Thread.sleep(500)` between attempts.

~~~text
maxConcurrentDbAttempts = 100
100 callers timeout once and sleep 500ms holding all permits
100 new callers are rejected even while no DB attempt is active
~~~

### Consequence

Useful capacity collapses and triggers artificial local overload. Worse, the breaker may count bulkhead rejections as DB failures and false-trip `OPEN`.

### Remediation

Acquire per-attempt permits inside `try/finally` and release before backoff. If an outer logical admission cap is needed, implement **two separate limits** and test for permit leaks and cancellation.

## 44. Case Study G — 300 ms API Deadline with 5-Second SDK Timeout

### Context

The gateway returns a timeout after 300 ms, yet the Java worker waits 5 s on the SDK and keeps retrying.

### Consequence

Users already received errors while the service pins threads and connections and keeps firing useless attempts, prolonging local pressure.

### Remediation

Propagate end-to-end budgets, check cancellation/deadlines before each attempt, and set matching driver per-operation timeouts. Assert `attemptStartedAt > callerDeadline` equals zero in tests.

## 45. Case Study H — Per-Pod Retry Budget Quadruples Under Autoscale

### Context

Each Java pod allows 20 retry attempts/s. Normally 10 pods run; during an incident, autoscaling expands to 40 pods.

### Outcome

Theoretical retry budget jumps from \(10\times20=200\) to \(40\times20=800\) retries/s right when the DB is overloaded.

### Remediation

Define a global/fleet attempt budget or dynamically rebalance per-instance shares; surface fleet-wide actual attempts on dashboards. Test autoscaling during faults instead of benchmarking only fixed replica counts.

## 46. Case Study I — Throttling and Fixed Backoff

### Context

5,000 DynamoDB requests hit throttling together and every one retries after exactly 100 ms.

### Consequence

Synchronized retry spikes repeat periodically, creating a thundering herd; consumed capacity stays high while success rate stays low.

### Remediation

Use exponential backoff with jitter honoring SDK/throttling hints, partition-aware admission/shaping, and retry tokens. Measure the distribution of retry start timestamps to prevent synchronized waves.

## 47. Case Study J — Speculative Executions Excluded from Retry Budgets

### Context

The Cassandra driver enables speculative execution on reads. App metrics report `retries=0` because no failure occurred before launching the second request.

### Consequence

Backend attempts/s exceed logical requests/s even though retry metrics stay flat. When one replica lags, speculative traffic piles extra load onto other replicas.

### Remediation

Count **all physical attempts**, including hedged/speculative calls, categorized separately. Enable speculative execution only on eligible idempotent reads with concurrency/attempt budgets, and test tail latency under load.

## 48. Case Study K — Retrying Entire Bulk Request When 2% of Items Fail

### Context

An Elasticsearch/OpenSearch bulk request sends 1,000 documents; 20 fail/throttle. The Java adapter ignores per-item results and retries the whole bulk batch.

### Consequence

980 already-succeeded items get re-sent. For scripted updates or counter increments, state corrupts; even with stable IDs, I/O is wasted.

### Remediation

Parse item-level outcomes, retry only **eligible failed items** using stable IDs/versioning, and enforce bounded bulk concurrency and backoff. Test "partial success" separately from "whole request failed."

## 49. Case Study L — Stale Fallback After Write ACK

### Context

A user creates Order `v18` and receives a DB ACK. The follower-read breaker is open, so the API falls back to cache `v17` and returns `200` without warning.

### Consequence

Violates read-your-writes/session contracts (when required by the business), leading the user to resubmit the Order thinking it was lost.

### Remediation

Enforce `minVersion`/session tokens, choose an authoritative read route/fallback with deadlines, or return `pending`/`unavailable`. Never use a circuit breaker to **hide consistency gaps**.

## 50. Case Study M — Unbounded Queue OOMs the Instance

### Context

Java sets `maxConcurrent=80` with an unbounded executor queue. When the DB stalls for 2 seconds, 20,000 HTTP requests queue up.

### Consequence

Memory climbs, GC pauses hit, and requests expire before ever executing a query; once the backend recovers, the stale backlog re-triggers overload.

### Remediation

Bound pending queues and max wait times, admit/reject early, propagate cancellation, and measure total user-visible latency rather than active DB call time alone.

## 51. Case Study N — Breaker Tripped by Local Pool Exhaustion

### Context

The SDK connection pool maxes at 10 while Java sends 500 concurrent calls. Callers time out waiting for a pool slot, and the adapter classifies every timeout as `dbServerUnavailable`.

### Consequence

The breaker trips `OPEN` even when the server is healthy; the real bottleneck is **client-side demand, pool sizing, or configuration**, not necessarily the DB.

### Remediation

Separate pool-acquire timeouts, server-selection timeouts, socket timeouts, and server responses. Enforce admission control ahead of the pool, monitor active/in-use/waiting counts, and measure direct backend health independently.

## 52. Case Study O — Missing Jitter During Cluster Recovery

### Context

Many pods open their breakers during a network outage; after `openFor=5s`, every pod transitions to `HALF_OPEN` simultaneously.

### Consequence

Even if each pod sends just one probe, 1,000 pods fire **1,000 simultaneous probes** at the recovering shard. Per-instance probe caps do not make a fleet cap.

### Remediation

Jitter open durations/probe scheduling, enforce fleet-aware budgets, and ramp gradually. Test with realistic pod counts or representative fleet scale.

## 53. Case Study P — Retries Silently Alter Quorum Policy

### Context

A `LOCAL_QUORUM` write fails; the application "retries" at `ONE` and returns success if one replica ACKs.

### Consequence

The API returns success under a **weaker durability/consistency policy** than the original business contract. A subsequent failover exposes data loss or inconsistency.

### Remediation

Preserve operation semantics across retries—never alter CL or write concern without a **business-approved degraded API mode**. For critical writes, fail-fast or pending reconciliation is safer.

## 54. Hands-On Exercises

### Exercise 1 — Retry Amplification

An API has three layers:

~~~text
Gateway maxAttempts = 2
Service maxAttempts = 4
SDK maxAttempts = 3
Original RPS = 600
~~~

1. What is the theoretical max multiplier?
2. What is the theoretical max backend attempts/s in the same steady window?
3. Why might real traffic be lower—or spike higher in a short burst window?
4. Which metrics verify actual attempt volume?

### Exercise 2 — `maxRetries` vs. `maxAttempts`

An SDK configures `maxRetries=3` while the Java policy sets `maxAttempts=2`.

1. How many SDK attempts can occur per Java call?
2. What is the combined multiplier for nested Java→SDK calls?
3. If the docs actually meant `maxAttempts=3`, how does the answer change?
4. Why should you never guess what `retryCount` means without reading exact semantics?

### Exercise 3 — Retry Budget Ratios

A service receives 1,500 original requests/s with an 8% retry budget.

1. How many retry attempts/s are allowed in steady state?
2. What is the target total backend attempts/s if each original makes one DB call?
3. If one logical request fans out to 4 shards, how must denominators/metrics adjust?
4. If 50 pods each enforce a local 10 retries/s cap, does that guarantee the 8% global cap?

### Exercise 4 — Per-Request Caps Are Not Enough

At 1,000 requests/s with `maxAttempts=4` per request while the DB is completely down:

1. What is the maximum attempts/s without backoff or other budgets?
2. What is the maximum extra-attempts ratio?
3. What does a circuit breaker solve here?
4. What does a concurrency limiter solve here?

### Exercise 5 — Little's Law

A steady service handles 800 requests/s as mean time in the system climbs from 50 ms to 500 ms.

1. What is normal in-flight demand?
2. What is in-flight demand when slow?
3. If the active limit is 100 requests, what happens in degraded mode?
4. Why can you not plug p99 latency directly into the formula in place of the mean?

### Exercise 6 — Deadline Budgets

API deadline is 250 ms. Elapsed so far:

~~~text
Authentication/routing: 15ms
Queue wait:             20ms
Attempt 1:             100ms
Backoff:                40ms
Response reserve:       25ms
```

1. How many milliseconds remain before attempt #2?
2. Is giving attempt #2 a 100 ms timeout valid?
3. Using `min(timeout, remaining)`, how much time remains after reserve?
4. Why must you keep a response reserve?

### Exercise 7 — Backoff and Jitter

Full jitter with `base=20 ms`, `cap=160 ms`.

1. What are the delay intervals for retries #1..#5?
2. Why do 5,000 clients all waiting a fixed 100 ms risk a herd?
3. If 30 ms remains on the deadline and backoff picks 120 ms, what should happen?
4. When the server sends a `Retry-After` hint, how does the deadline interact with it?

### Exercise 8 — Unknown Write Outcomes

An inventory reservation commits, then the ACK is lost.

1. Why does a timeout not prove the write failed?
2. Why can retrying the command as brand new oversell or double-reserve?
3. How do you design an idempotency token and outcome lookup?
4. What must happen if the old token's TTL already expired?

### Exercise 9 — Conditional Write Conflicts

A client updates `O900` from `v10→v11` and times out. A conditional retry with `version=10` hits a conflict.

1. Can you conclude the first attempt failed?
2. What two different causes can produce this conflict?
3. How do `operationId` and payload hashes disambiguate them?
4. Why must you not switch to an unconditional write?

### Exercise 10 — Breaker Windows

A breaker sets `windowSize=20`, `minimumCalls=20`, and a 50% failure threshold. Out of 20 backend calls, 11 are counted failures.

1. What is the failure rate?
2. Should the breaker trip `OPEN` under this policy?
3. If all 11 "errors" were expected `NotFound` responses, how does the answer change?
4. If only 5 calls occurred with 4 failures, what role does `minimumCalls` play?

### Exercise 11 — `HALF_OPEN`

A breaker stays `OPEN` for 5s with half-open `maxProbes=2`. When 5s elapses, 100 callers arrive.

1. How many probes reach the backend immediately in `HALF_OPEN`?
2. How should the remaining 98 callers be handled?
3. If both probes succeed, should the entire backlog flush immediately?
4. If one probe times out without reporting a result, how should permit lifecycles handle it?

### Exercise 12 — False-Positive Breakers

An endpoint returns 70% valid `NotFound` and 30% successes. The breaker counts every `NotFound` as a server failure.

1. Where is the classification bug?
2. What happens with a 50% threshold?
3. How should domain `NotFound` and DB failures be measured separately?
4. Write a concrete test to prevent this regression.

### Exercise 13 — Bulkhead Caps

A Java instance sets semaphore limit `80`, concurrent arrivals `500`, `maxPending=100`.

1. Maximum active calls?
2. Maximum waiting requests per budget?
3. Minimum requests that must be rejected immediately if all 500 arrive together before any complete?
4. If the SDK fans out 3 transport attempts per logical call, do 80 outer permits guarantee `<=80` transport attempts?

### Exercise 14 — Per-Pod vs. Fleet

20 pods × 60 concurrency permits autoscale to 45 pods.

1. Upper bound on total attempt capacity before autoscale?
2. After autoscale?
3. If the DB safely handles only 1,500 in-flight attempts, what is the risk?
4. Propose a fleet-level budget/admission control.

### Exercise 15 — Holding Permits During Backoff

100 permits exist; all 100 callers fail on attempt 1 and `sleep(500ms)` while keeping their permits.

1. Can actual DB attempts drop to 0 during that window?
2. Why do queues and rejections still climb?
3. How should release/reacquire be structured?
4. How does an outer logical-request cap differ from a per-attempt cap?

### Exercise 16 — Connection Pool Saturation

DB pool max is 20 while Java has 500 concurrent callers. 480 callers time out waiting to acquire a connection.

1. Are all 480 DB server failures?
2. What happens if the breaker counts them?
3. Which metrics prove the failure is local?
4. Should you immediately raise the pool size to 500?

### Exercise 17 — Hot-Partition Throttling

A DynamoDB table receives 5,000 total RPS, yet 70% hits one key/partition and gets throttled while other keys stay healthy.

1. What tradeoff does a table-wide breaker introduce?
2. What do jitter/backoff solve and what do they fail to solve?
3. How do per-tenant rates/admission help?
4. When is a partition-key redesign necessary?

### Exercise 18 — Speculative Execution

The Cassandra driver sends one original request plus one speculative request for 20% of logical reads.

1. At 1,000 logical reads/s, how many extra physical attempts/s occur in this model?
2. What is the extra-attempts/initial ratio?
3. Why is a dashboard showing `retriesAfterFailure=0` misleading?
4. Which operations must not use speculative execution?

### Exercise 19 — Redis `INCR`

A Java client sends `INCR purchaseCount` and times out after Redis already executed it.

1. Is blindly retrying the same `INCR` safe?
2. What mechanism is needed to keep counts exact?
3. When the breaker is `OPEN`, should you update local memory and return success?
4. If the API returns `202`, what state must be explained?

### Exercise 20 — MongoDB Elections

In a replica set, primary election takes 8 seconds while the Java API deadline is 300 ms.

1. Should a request timed out during election keep retrying for 8 seconds?
2. Does retryable write support replace business idempotency in all cases?
3. What happens if clients hard-code the old primary IP?
4. What test is needed for client cold-starts after failover?

### Exercise 21 — Elasticsearch Partial Bulk Success

A bulk call contains 1,000 index operations: 980 succeed, 20 fail with retryable throttling.

1. Should you retry all 1,000 items?
2. Retrying only the 20 failed items saves how many operations compared to retrying the whole bulk once?
3. How do stable document IDs and versioning help?
4. What is the risk if a bulk item runs a counter-increment script?

### Exercise 22 — Cosmos DB RUs

A container returns frequent 429s; the SDK already retries with backoff while the application also adds 4 retry attempts.

1. What must you check before raising retries?
2. How can per-partition RU/hotness trigger localized errors?
3. Why must `412` ETag conflicts not be treated like `429`s?
4. How do user session tokens/causal consistency affect fallbacks?

### Exercise 23 — Single-Shard Breaker

Three shards A/B/C: only A fails 90% while B/C stay healthy.

1. How can a cluster-wide circuit cause availability loss?
2. What is wrong with per-key breakers?
3. What intermediate scope should you pick?
4. What must you watch when testing shard routing/migrations?

### Exercise 24 — Unbounded Queues

10,000 requests/s arrive, the backend serves 2,000/s, and the pending queue is unbounded.

1. Over 10 seconds with no cancellations and steady arrival/service rates, roughly how much does the queue grow?
2. Why does queue backlog inflate latency?
3. Once the backend recovers, what impact does the old queue cause?
4. How should bounded queues and rejection policies be chosen?

### Exercise 25 — Biased Successful p99

100 requests: 70 succeed under 200 ms, 30 time out at the 300 ms deadline.

1. What is the success-within-deadline rate?
2. Can you report overall user-facing p99 across all outcomes as 200 ms?
3. How should timeouts, short-circuits, and per-outcome latency be reported?
4. Why can fail-fast make successful p99 look great while availability is poor?

### Exercise 26 — Open-Loop Load Tests

A closed-loop generator runs 100 virtual users, each waiting for a response before sending the next request. DB latency jumps from 50 ms to 1 second.

1. Why does offered load drop?
2. How does Little's Law explain concurrency here?
3. How does an open-loop generator's goal differ?
4. How can coordinated omission hide true p99?

### Exercise 27 — Autoscale and Budgets

10 pods each have a 5 retries/s local cap; during an incident, autoscaling expands to 40 pods.

1. Theoretical fleet cap before and after?
2. Why do retries scaling up with pod count worsen the outage?
3. How could a global token budget be designed?
4. If the coordination service fails, should the budget fail-open or fail-closed depending on risk?

### Exercise 28 — Breaker Counting Local Rejects

The DB is healthy, yet a local bulkhead capped at 10 fills up; 100 callers get `BulkheadRejected`. The breaker counts all 100 as downstream failures.

1. Why is the breaker opening a false positive?
2. What error taxonomy is required?
3. How do you measure backend success rate separately?
4. How should a regression test inject local overload?

### Exercise 29 — Synthesis Exercise

An Order API has:

~~~text
Traffic: 2,000 logical RPS
API deadline: 350ms
NoSQL normal p99: 100ms
Fault: one partition 1.5s latency, 15% traffic
Fleet: 25 Java pods
Gateway retries: 2 attempts max
SDK retries: 3 attempts max
Current app retries: 4 attempts max
Business: no duplicate reservations
~~~

Design:

1. End-to-end attempts and deadline policy.
2. Fleet retry budget (state scope and burst).
3. Breaker scope, failure classifier, and half-open probes.
4. Concurrency limits for critical writes vs. analytics.
5. Idempotency and `UNKNOWN` outcome recovery.
6. Load test with offered RPS and hot-partition injection.
7. Dashboard SLIs, metrics, and stop conditions.
8. Recovery/failover drills and acceptance criteria.

### Exercise 30 — Critiquing a Flawed Proposal

A proposal states:

> "If NoSQL times out, Java retries 10 times while the SDK also retries. Increase connection pool to 1,000 with an unbounded queue because we want to serve every user. Open the circuit breaker on any 5 exceptions, including 404s; after 2 seconds let all traffic back in. If an inventory write times out, switch to a weaker replica and write at consistency ONE. Dashboard measures only p99 of successful requests."

Identify **at least ten flaws** and rewrite a test plan with retry budgets, circuit breakers, concurrency caps, idempotency, consistency, and complete observability.

## 55. Solution Hints and Reasoning

### 55.1. Exercise 1 — Multiplier

\[
2\times4\times3=24\ \mathrm{attempts/logicalRequest}
\]

\[
600\times24=14\,400\ \mathrm{attempts/s}
\]

This is the worst-case nested multiplier; actual throughput may be lower due to timeouts, breakers, and backoff, or spike in brief bursts. Instrument **actual SDK/transport/backend attempts**.

### 55.2. Exercise 2 — `maxRetries=3`

If the SDK performs 3 retries after an initial call, each Java attempt triggers **4 SDK attempts**, so two Java attempts yield **8 backend attempts**. If the SDK meant `maxAttempts=3`, total is **6**. Check docs and metrics rather than guessing.

### 55.3. Exercise 3 — 8% Budget

\[
1\,500\times0.08=120\ \mathrm{extraAttempts/s}
\]

Steady-state total is roughly **1,620 attempts/s** if each original makes one DB call and the budget shares the same scope. 50 pods × 10 retries/s can emit 500 retries/s—it does **not** enforce an 8% fleet ratio.

### 55.4. Exercise 4 — Per-Request Caps

1,000 original RPS × 4 attempts = **4,000 attempts/s**, with up to **3,000 retries/s** (300% extra/initial ratio). A circuit breaker stops calls when the dependency fails, while a concurrency limiter bounds active work; a retry budget bounds extra attempts further.

### 55.5. Exercise 5 — Little's Law

\[
L_{\mathrm{normal}}=800\times0.05=40
\]

\[
L_{\mathrm{degraded}}=800\times0.5=400
\]

An active limit of 100 forces queueing, rejections, or load shedding when demand exceeds capacity; the formula uses **mean time** in steady state—do not plug in p99 as an exact predictor.

### 55.6. Exercise 6 — Deadlines

Non-attempt-#2 steps consume:

\[
15+20+100+40+25=200\mathrm{ms}
\]

Only **50 ms** remains for attempt #2 if preserving the 25 ms response reserve. Launching attempt #2 with a 100 ms timeout and waiting fully breaches the deadline. If the server/SDK cannot finish usefully in 50 ms, skip the retry or return a controlled error.

### 55.7. Exercise 7 — Full Jitter

With `base=20 ms`, `cap=160 ms`: illustrative intervals for retries 1..5 are **[0,20], [0,40], [0,80], [0,160], [0,160] ms**. With 30 ms remaining on the deadline, never pick a 120 ms sleep and continue; bound backoff by remaining time minus response reserve.

### 55.8. Exercise 8 — Commit Then ACK Lost

A timeout is an **unknown outcome**. Preserve stable operation IDs and payload identity; the source of truth stores committed result/idempotency state. Clients look up outcomes rather than issuing a second reservation. Dedup record TTLs must cover the **business retry/redelivery window**, not just the HTTP deadline.

### 55.9. Exercise 9 — Conditional Conflicts

The conflict may stem from **the first attempt committing `v11`** or another actor updating `O900`. Inspect `operationId`, `resultVersion`, and domain audit history; never switch to an unconditional write that overwrites valid concurrent state.

### 55.10. Exercise 10 — Breaker Thresholds

\[
11/20=55\%
\]

Exceeds 50% → breaker trips `OPEN` per policy. If those 11 were valid `NotFound` responses, they **must not count** as server failures. With only 5 calls, `minimumCalls=20` is unmet, so the breaker waits before evaluating the threshold under the sample policy.

### 55.11. Exercise 11 — `HALF_OPEN`

With max 2 probes, only two calls hit the backend at once during half-open. The remaining 98 callers short-circuit or wait in a bounded queue per policy. Never flush the whole backlog at once; ramp up gradually. Canceled or timed-out probes must still release their **half-open permission lifecycle** to avoid hanging forever.

### 55.12. Exercise 13 — Bulkhead Queue Bounds

80 active + 100 waiting = **180 accepted (in-flight or pending)** in the model. If 500 arrive simultaneously before any finish, **at least 320** must be rejected immediately. 80 outer permits do **not** guarantee `<=80` transport attempts if the SDK fans out internally.

### 55.13. Exercise 14 — Fleet Concurrency

\[
20\times60=1\,200
\]

\[
45\times60=2\,700
\]

If the DB safely handles 1,500 in flight, autoscaling pushes past the limit. Enforce fleet-level budgets, per-route admission, pod-count coordination, and measure actual backend attempts.

### 55.14. Exercise 15 — Permits Held During Backoff

100 sleeping calls hold all permits; actual DB attempts can briefly drop to **0** while zero new callers get slots. Release per-attempt permits after each call; keep an outer request-context permit only when intentionally capping total logical operations.

### 55.15. Exercise 16 — Local Pool Contention

480 pool acquisition timeouts **are not necessarily DB server failures**. Separate `poolWaitTimeout`/`connectionAcquire` metrics from socket/server failures; otherwise the breaker false-trips `OPEN`. Raising pool size to 500 when the DB is already saturated can worsen collapse.

### 55.16. Exercise 18 — Speculative Attempts

\[
1\,000\times0.2=200
\]

This adds **200 physical attempts/s** (a **20%** extra ratio) even with `retriesAfterFailure=0`. Track speculative/hedged attempts separately and restrict them to safe idempotent operations.

### 55.17. Exercise 21 — Bulk Partial Success

Retrying all 1,000 instead of 20 sends **980 redundant operations** in one pass. Stable IDs and versioning mitigate duplicate state, yet do not make scripted increments idempotent; inspect item-level results.

### 55.18. Exercise 24 — Unbounded Queues

Over 10 seconds at 10,000/s arrival and 2,000/s service:

\[
Q(10s)\approx(10\,000-2\,000)\times10=80\,000
\]

waiting requests without cancellations. Latency and memory explode; enforce bounded admission/rejection and cancellation so queues never pile up.

### 55.19. Exercise 25 — Timeout Outcomes

Success-within-deadline = **70%**, 30% timeouts. Successful p99 `<=200 ms` is not the true p99 of the offered workload. Report timeout rates, rejection rates, and per-outcome latency without treating a 300 ms censored timeout as exact backend latency.

### 55.20. Exercise 27 — Per-Pod Budget Autoscale

10 pods × 5 retries/s = **50/s**, 40 pods × 5 = **200/s**. A global budget or coordinated per-pod shares keep retry capacity from growing with pod count. If the budget coordinator fails, pick fail-closed or fail-limited per product risk—never open infinite retries.

### 55.21. Exercise 28 — False Breaker `OPEN`

`BulkheadRejected` errors are **local admission failures**, not backend observations. Keep `bulkheadRejected`, `circuitDenied`, and `backendAttemptFailed` metrics separate. A local-overload test against a healthy fake DB must keep the breaker `CLOSED`.

### 55.22. Exercise 29 — Synthesis

With maxAttempts gateway=2, app=4, SDK=3:

\[
A_{\max}=2\times4\times3=24
\]

Potential all-traffic attempts at 2,000 RPS:

\[
2\,000\times24=48\,000/s
\]

15% hitting the hot partition equals **300 original requests/s**, or worst-case **7,200 attempts/s on the hot path alone** if all three layers multiply; coordinate SDK/business/gateway retries and enforce the 350 ms deadline so retries never wait 1.5 seconds. A sound design caps fleet-wide extra attempts, isolates hot-tenant bulkheads, uses idempotent reservations, scopes per-route breakers, and measures recovery.

### 55.23. Exercise 30 — At Least Ten Flaws

1. App retries 10 times without accounting for SDK retries.
2. No overall request deadline.
3. No fleet-wide retry budget.
4. Raising pool size to 1,000 without proving DB capacity.
5. Unbounded queue risks OOM and coordinated omission.
6. Any 5 failures trip `OPEN` without representative sampling.
7. Expected business `404`s counted as dependency failures.
8. Lacks proper min-calls, window, and slow-call thresholds.
9. `HALF_OPEN` unleashes all traffic, causing a herd.
10. Open duration untied to recovery goals or probe caps.
11. Downgrading consistency to `ONE` violates correctness.
12. Inventory write retries lack idempotency.
13. Fallbacks omit degraded/pending disclosures.
14. Measuring only successful p99 hides timeouts/short-circuits.
15. Fails to track real transport attempts and retry amplification.
16. No per-operation or per-tenant limits.
17. Ignores autoscaling, faults, recovery, and cancellation tests.
18. Conflates client-side queue/pool failures with server failures.

A replacement plan configures **bounded deadline-aware retries**, token budgets on real attempts, domain-classified breakers with probe caps, isolated critical bulkheads, zero unsafe fallbacks, synthetic fault/load tests at steady offered load, and full measurement of success, errors, correctness, and recovery.

## 56. 60-Point Checklist Before Enabling Resilience Policies

### 56.1. Contracts and Deadlines

1. Are operations classified: reads, conditional writes, counters, transactions, batches, searches?
2. Are consistency/read concern/write concern documented per operation?
3. Are API user-facing deadlines, per-attempt timeouts, and queue wait budgets known?
4. Does remaining deadline propagate from gateway through Java service to SDK?
5. Are in-process durations measured with a monotonic clock?
6. Are `maxAttempts` vs. `maxRetries` distinguished at every layer?
7. Are driver/SDK versions and retry modes pinned in deployment config?
8. Is a backend attempt strictly defined, including fanout and hedges?
9. Are write successes, accepted/pending states, and unknown outcomes separated?
10. Is fail-closed policy enforced when strong consistency cannot be upheld?

### 56.2. Retry Budgets and Idempotency

11. Does every operation define `maxAttempts` and a retry classifier?
12. Do all retries check remaining deadline?
13. Are jittered backoff and bounded bursts configured?
14. Are service/SDK throttling hints honored where available?
15. Are retry budgets funded by legitimate originals rather than retries?
16. Is there a global/fleet attempt budget or autoscale-adjusted per-pod share?
17. Is actual extra-backend-attempts ratio reported in the same scope?
18. Are SDK internal retries and speculative executions counted in attempt budgets?
19. Do writes with unknown ACKs have idempotency keys and outcome lookups?
20. Are commit-then-drop-ACK and duplicate-effect tests in place?

### 56.3. Circuit Breakers

21. Are breaker windows, minimum calls, and thresholds sized from real workloads?
22. Are domain `NotFound`/validation/conflicts excluded from backend failures?
23. Are local bulkhead/pool rejections excluded from server failures?
24. Is breaker scope aligned with cluster/region/operation/shard?
25. Are healthy tenants/routes protected when one partition fails?
26. Does `OPEN` genuinely stop backend attempts on the guarded path?
27. Does `HALF_OPEN` cap probe concurrency and handle cancellations cleanly?
28. Are breaker flapping and open/close hysteresis tested?
29. Are safe fallbacks separated from stale/unsafe fallbacks?
30. Are state transitions, probes, and short-circuit outcomes monitored?

### 56.4. Concurrency, Queues, and Capacity

31. Is there an explicit per-attempt in-flight limit?
32. Is there an outer logical-request admission limit if needed?
33. Are pending queues and max wait times bounded?
34. Are backend permits released before sleeping in backoff?
35. Are permits released on success, exception, timeout, and cancellation?
36. Are critical writes/reads isolated from heavy analytics bulkheads?
37. Were SDK pool wait/active/idle metrics measured before resizing pools?
38. Is effective fleet concurrency calculated across autoscale/rollouts?
39. Are hot shards, fanout, and per-tenant load analyzed beyond cluster averages?
40. Does load shedding trigger before queueing blows caller deadlines?

### 56.5. Fault/Load Testing and Data Correctness

41. Is there a baseline with representative datasets, partition skew, and traffic mix?
42. Are open-loop load tests recording offered vs. accepted RPS?
43. Is coordinated omission avoided when measuring user-visible latency?
44. Do tests inject timeouts, throttles, leader elections, hot partitions, and network delays?
45. Do tests inject faults at both SDK transport and local app pool/bulkhead layers?
46. Is multi-layer retry amplification tested?
47. Are cancellation, deadline expiration, and zero-late-attempts tested?
48. Are `HALF_OPEN` recovery ramps and post-recovery herds tested?
49. Are idempotency and zero duplicate reservation/payment effects tested?
50. Are zero consistency downgrades and session read-your-writes tested?

### 56.6. Observability, Runbooks, and Rollout

51. Are logical request metrics separated from physical backend attempt metrics?
52. Do SLIs track success-within-deadline and errors by outcome?
53. Are latency histograms per route rather than averaging pod p99s?
54. Do metrics track retries allowed/denied/tokens and breaker states?
55. Do metrics track active permits, pending queues, rejected requests, and pool waits?
56. Are logs/traces correlated without leaking PII or raw keys into metric labels?
57. Is there a config rollback plan if false-opens or rejections spike?
58. Are stop conditions set for API p99, error rate, DB attempts, and correctness?
59. Are runbooks documented for outages, unknown write outcomes, and gradual recovery?
60. Are owners and fault/load test results stored alongside release/SDK configs?

## 57. Sample Test Result Report

~~~yaml
testRun:
  id: "nosql-resilience-staging-20261114"
  environment: "staging"
  appVersion: "recorded-build-id"
  sdkVersion: "recorded-version"
  dependency: "orders-nosql-cluster"
  consistency:
    readPolicy: "recorded-mode"
    writePolicy: "recorded-mode"
  workload:
    offeredLogicalRps: 1000
    operationMix: "recorded-traffic-distribution"
    hotPartitionSharePercent: 20
  fault:
    type: "targeted-latency-and-timeout"
    startTime: "recorded"
    endTime: "recorded"
  protection:
    retryBudgetRatio: 0.10
    maxAttemptsPerRead: 3
    circuitWindow: 20
    circuitOpenForSeconds: 5
    maxHalfOpenProbes: 2
    maxDbAttemptsInFlightPerPod: 80
    maxQueueWaitMs: 20
  measurements:
    logicalSuccessWithinDeadlineRate: "measured"
    offeredVsAcceptedRps: "measured"
    backendAttemptAmplification: "measured"
    maxBackendInFlight: "measured"
    breakerOpenedAt: "measured"
    breakerClosedAt: "measured"
    rejectedByBulkhead: "measured"
    retryBudgetDenials: "measured"
    p99SuccessLatencyMs: "measured"
    timeoutRate: "measured"
    duplicateBusinessEffects: "measured"
    consistencyViolations: "measured"
  conclusion:
    objectivesMet: "true-or-false-after-evidence"
    blockers: []
    followUp: "recorded-action-items"
~~~

`"measured"` strings are **placeholders**, not actual results. An acceptance report must link to generator outputs, traces, dashboards, injection events, expected vs. observed data, and config/commit/versions—never rely on a single screenshot as proof.

### 57.1. When You Must Not Declare `PASS`

- Actual offered RPS fell below plan because the generator under-drove.
- The breaker opened, yet no metric proved **backend attempts actually stopped**.
- Retry ratio "met 10%" only by excluding SDK speculative attempts.
- Concurrency cap "80" measured Java methods while SDK fanout exceeded 80.
- Success p99 looked fine while 30% of requests timed out.
- Writes lacked commit-then-ACK-lost testing.
- Fallbacks kept HTTP 200 rates up using data violating session/consistency rules.
- Faults hit a node not serving the tested shard or route.
- Tests stopped right as the breaker transitioned `CLOSED` before recovery stabilized.

### 57.2. Suggested Phased Policy Rollout

A safe rollout path:

1. **Observe-only:** Instrument SDK attempts, classifiers, queues, and breaker metrics without short-circuiting traffic.
2. **Staging fault/load:** Find thresholds and separate saturation from backend outages.
3. **Canary subset:** Enable limits on a small set of noncritical instances/tenants with approval.
4. **Compare:** Evaluate user-outcome SLIs, backend attempts, false rejections, and business invariants.
5. **Ramp:** Gradually expand traffic while retaining rollback switches and admission controls.
6. **Drill:** Run failover/overload recovery drills and verify breaker `HALF_OPEN` behavior.
7. **Operationalize:** Finalize runbooks, alert thresholds, dashboards, and owners.

Never just "increase retries to stabilize" without before-and-after evidence.

## Conclusion

**Retry budgets, circuit breakers, and concurrency limits are three complementary controls**, not interchangeable substitutes:

- **Retry budgets** keep **extra generated attempts** bounded, especially when multiple application and SDK layers retry.
- **Circuit breakers** stop pushing work onto a proven failing dependency and probe recovery safely.
- **Concurrency limiters/bulkheads** cap active requests holding threads, connections, memory, and DB capacity; queues must be bounded accordingly.
- **Timeouts and deadlines** form the overarching time boundary, checked before every attempt and during permit waits and backoff.
- **Backoff with jitter** prevents synchronized retry storms after failover or throttling, though it cannot fix a hot partition needing redesign or admission control.
- **Idempotency and outcome lookups** are mandatory for writes with unknown results; "retrying" must never duplicate business effects.
- **Consistency contracts must not relax silently during faults.** A `QUORUM` write must never downgrade to `ONE` while the API still claims normal success.
- **Actual backend attempts** can outnumber Java SDK calls due to internal retries, redirects, fanout, and speculative executions.
- **Fast-opening breakers** do not prove availability; measure user success-within-deadline and errors, not just p99 of successes.
- **Fault/load tests must cover failure, saturation, and recovery phases** with representative data/skew and open-loop offered load.
- **Data correctness is an acceptance gate**, not an optional metric: zero duplicate payments or reservations, zero invalid stale fallbacks, zero silent consistency downgrades.

Final check question:

> **"When the NoSQL store slows down or loses quorum, how many backend attempts at most can one logical request generate, how many resources can it hold for how long, does the breaker halt load and recover cleanly, and what evidence proves the system never traded data correctness for an HTTP 200?"**

Only when backed by quantitative fault/load tests, traces, and business invariant checks does a resilience policy truly protect a NoSQL system during incidents.
