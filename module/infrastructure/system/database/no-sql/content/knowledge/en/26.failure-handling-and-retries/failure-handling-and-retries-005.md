# Bounded Retries, Exponential Backoff, and Jitter

A Java application writes orders into a multi-replica NoSQL cluster. Normally requests take 20 ms. During a leader election, several writes time out, so a thousand clients all retry immediately. Both new requests and retried requests flood the recovering cluster simultaneously, overwhelming connection pools, CPU, and log replication. The newly elected leader cannot clear the backlog in time; clients time out even more and retry even faster, creating a **retry storm**.

Two problems must be solved at once:

1. **Retrying to survive transient failures** — such as a brief network blip, a leader handoff, or a throttling response.
2. **Not making things worse or corrupting data** — retries must be bounded in count, duration, and traffic volume, and above all must respect **idempotency** whenever it is unknown whether a previous request committed.

Therefore, retrying in NoSQL cannot be a naive **catch exception → sleep → resend** loop. A sound policy must decide: **which errors are retryable, which operations are safe, when the budget expires, how long to wait each time, how randomness is added, and when to stop so the system can recover**.

This lesson in **Database No SQL → Distributed Failures and Retries** explains **bounded retries**, **exponential backoff**, **jitter**, retry budgets, timeouts/deadlines, idempotency, and unknown write outcomes—moving from algorithms and math to Java 21 code, NoSQL-specific scenarios, observability, fault testing, and operational runbooks.

> **Core principle:** **Retrying is a probabilistic recovery tool under transient faults, not a guarantee of success.** During a sustained network partition or loss of quorum, retries do not create extra voters, stop a hot key from contending, or undo a write that committed before its ACK was lost.

> **Scope:** All latency numbers, timeouts, capacities, and product examples in this lesson are illustrative. Actual retry defaults, error codes, and idempotency guarantees depend on database version, driver, SDK, and API contracts. Never copy sample values into production without matching them to your specific operation.

## 1. Why does distributed NoSQL need retries?

A request can pass through:

~~~~text
Java service
   |
   | 1. DNS / connect / TLS
   v
NoSQL coordinator / router
   |
   | 2. Route key to shard
   v
Leader / replica
   |
   | 3. Quorum, WAL, transaction/conditional guard
   v
Commit or read result
   |
   | 4. Response back to client
   v
Java service
~~~~

Failure points vary widely:

- Before reaching the server: connect errors, broken network path.
- While locating the leader: redirects, stale topology, elections.
- After reaching the server: throttling, overload, quorum wait timeouts.
- After commit: ACK lost between server and client.
- While reading replicas: replica lag, unsatisfied read modes.
- Across multiple shards: one unavailable shard prevents a transaction from finishing.
- On client cancellation: the caller hit its deadline while the SDK still wants to retry.

A retry can succeed if:
- A new leader finished electing.
- The router refreshed its topology.
- A fresh connection succeeded.
- The server regained capacity.
- A brief network partition healed.
- An optimistic locking conflict was re-read and handled properly.

Yet retries can also:
- Spike request rates right when the server is overloaded.
- Stretch tail latency.
- Cause duplicate increments, orders, or charges.
- Heat up caches, logs, and indices further.
- Violate an upstream caller's deadline.
- Mask misconfigurations, permission errors, or schema bugs.

**Retrying must be a contextual decision**, not a global switch flipped for every exception.

## 2. Classify errors before deciding to retry

A practical approach separates **transient**, **permanent/unsuitable**, and **unknown-outcome** errors.

| Scenario type | Example | Typical handling |
| --- | --- | --- |
| Connection error before sending | Cannot connect to endpoint | May retry within budget and circuit breaker |
| Throttle / rate limit | HTTP 429 or SDK equivalent | Honor limits, `Retry-After`, backoff+jitter |
| Temporary service unavailable | 503, failover, overload | Bounded retry if the operation is safe |
| Network error after sending write | Payload sent, then timeout / lost ACK | **`UNKNOWN`**; retry only under an idempotency contract |
| Quorum unmet | Majority unreachable | Do not retry rapidly; backoff/circuit and deadline |
| Conditional update failed | Version changed, insufficient stock | Usually a business conflict; do not retry identically |
| Invalid validation / schema | Missing field, wrong type, oversized payload | Fix request; do not retry |
| Authentication / authorization | Bad token, missing permissions | Do not retry same credentials; handle auth per policy |
| Terminal not found | Resource absent per source contract | Usually do not retry if deterministic |
| Read replica lagging | Session requires newer version | Wait/route properly or bounded retry |
| Query quota exceeded | Oversized scan or resource limit hit | Change query/pagination/limits; do not just add attempts |
| Disk full / prolonged cluster outage | Physical capacity exhausted | Circuit breaker, fail clearly, ops recovery |
| Client cancelled | Caller cancel, thread interrupted | **Stop**; do not keep retrying in the background |

### 2.1. Not every 5xx error is safe to retry

Take an HTTP gateway returning **504 Gateway Timeout** after sending an order-creation request:
- The order service may never have received the request.
- The order service may have called the database.
- The database may have committed.
- The response may have been dropped on the network.

If the order-creation POST is **not idempotent**, retrying risks creating a second order. HTTP 504 only means the upstream did not respond in time—**it does not prove the original operation rolled back**.

### 2.2. Distinguish known failures from unknown outcomes

In some cases the server explicitly returns:
- **REJECTED:** business conditions failed and the operation did not commit.
- **COMMITTED:** the operation was confirmed per contract.
- **UNKNOWN:** the client could not observe the final outcome.

Do not force every timeout into `REJECTED` just to avoid a third state. **`UNKNOWN`** is a real state that distributed systems must model.

### 2.3. Retry predicates must be narrow

A bad example:

~~~~java
try {
    repository.write(order);
} catch (Exception e) {
    retryImmediately();
}
~~~~

This retries:
- Duplicate-key conflicts.
- Invalid arguments.
- Permission denials.
- Programming bugs.
- Thread interruptions.
- Network errors with non-idempotent side effects.

Instead, classify explicitly using **driver error semantics** and **the operation's contract**. An exception labeled retriable by an SDK does not absolve you from designing `operationId`s for business side effects.

## 3. Three conditions for a useful retry

Before retrying, satisfy all three questions:

1. **Is the error likely to recover within the budget?** E.g., brief leader election or transient throttling.
2. **Is the operation safe to execute again?** E.g., a side-effect-free read, or a write protected by idempotency/transaction identity.
3. **Are time and budget left for another attempt?** E.g., 500 ms remaining on the deadline and retry tokens still available.

If any of the three fails, the right action is usually to **stop**, return an appropriate error, or keep `UNKNOWN` for reconciliation.

### 3.1. General decision flow

~~~~mermaid
flowchart TD
    A["Request failed / outcome unknown"] --> B{"Caller cancelled?"}
    B -->|Yes| STOP["Stop and propagate cancellation"]
    B -->|No| C{"Operation safe to replay?"}
    C -->|No| REC["Reconcile / return UNKNOWN"]
    C -->|Yes| D{"Failure transient and retryable?"}
    D -->|No| FAIL["Return definitive result/error"]
    D -->|Yes| E{"Attempts, deadline and retry budget left?"}
    E -->|No| EXIT["Stop: budget exhausted"]
    E -->|Yes| F["Honor server retry hint / capped backoff + jitter"]
    F --> G{"Enough time remains?"}
    G -->|No| EXIT
    G -->|Yes| H["Retry same logical operationId"]
    H --> A
~~~~

This diagram models application logic; it does not imply the server always knows "the request has not run" from a timeout alone.

## 4. What is a bounded retry?

**Bounded retry** puts finite limits on retrying, typically:

- **Max attempts:** total tries, including the initial attempt.
- **Max elapsed time:** maximum duration across the entire attempt + sleep sequence.
- **Per-attempt timeout:** limit per backend call.
- **End-to-end deadline:** cutoff inherited from the caller.
- **Retry budget:** allowed retries relative to original traffic or token capacity.
- **Max backoff delay:** cap on wait duration.
- **Max queued/in-flight retries:** limit on deferred or active retry operations.
- **Server hints:** `Retry-After` or throttling guidance when valid.

A configuration should be explicit:

~~~~yaml
retryPolicy:
  maxAttemptsIncludingInitial: 4
  maxElapsedMillis: 3000
  perAttemptTimeoutMillis: 500
  baseDelayMillis: 100
  maxDelayMillis: 1000
  jitter: full
  retryableFailures:
    - transient_transport_error
    - throttled
    - temporary_unavailable
  idempotencyRequiredForWrites: true
~~~~

This is an illustrative schema, **not a native configuration** for a specific library or NoSQL engine.

### 4.1. Attempts vs. retries

If **`maxAttempts=4`**:
- Attempt 1: initial call.
- Retry 1: attempt 2.
- Retry 2: attempt 3.
- Retry 3: attempt 4.

At most **4 calls total**, not 1+4=5.

If a library configures **`maxRetries=3`**, verify whether it counts **3 retries after the first attempt** or uses different semantics. Off-by-one confusion can multiply request counts system-wide.

### 4.2. Deadlines outrank attempt counts

Suppose `maxAttempts=10`, yet the caller has only 200 ms left:
- If each attempt can time out after 1 second, the configuration is inconsistent.
- If attempt 1 already took 180 ms, do not sleep 500 ms for backoff.
- Exit early with a clear status or exception.

**Attempt count is one cap; the deadline is an independent cap. Enforce both.**

### 4.3. Bounds do not guarantee all attempts will run

When:
- Budget runs out.
- The caller cancels.
- A non-retryable error occurs.
- The server asks to wait longer than the deadline.
- The circuit breaker opens.
- Concurrency permits are exhausted.

the retry loop may terminate **before `maxAttempts`**. That is the intended behavior.

## 5. Single-attempt timeouts vs. full-chain timeouts

A request traverses multiple layers:

~~~~text
API Gateway deadline:           4.0 s
Order Service budget:           3.5 s
DB operation total budget:      2.0 s
Per-attempt DB timeout:         0.5 s
Retries and backoff:            within remaining total budget
~~~~

If the database client retries 5 times at 1 second each, **total DB time** can exceed the gateway deadline. Then:
- The gateway already returned a timeout.
- The service keeps burning resources.
- The database may commit late.
- The client may submit another logical operation.
- Retry storms worsen.

### 5.1. Propagating deadlines downward

If upstream supplies deadline `T`, downstream must use **remaining time** rather than resetting a full timeout at every hop.

Conceptual formula:

\[
B_{\text{remaining}}=
T_{\text{deadline}}-T_{\text{now}}
\]

An attempt timeout can be chosen as:

\[
T_{\text{attempt}}=
\min(T_{\text{configured}},B_{\text{remaining}}-\text{reserve})
\]

where **reserve** saves time for response serialization, commit verification, or cleanup. Never allow a negative reserve, and never start an attempt without valid remaining time.

### 5.2. Monotonic clock for elapsed time

In Java, use **`System.nanoTime()`** for durations:
- Immune to wall-clock/NTP jumps.
- Well-suited for elapsed deadlines within a single process.
- Never share raw values as timestamps across machines.

HTTP Date `Retry-After` headers involve wall clocks and clock skew; handle them separately.

### 5.3. Do not count sleeps while forgetting attempt time

Given:
- 4 attempts.
- Up to 500 ms per attempt.
- Unjittered backoffs of 100, 200, 400 ms.

Ideal worst-case duration:

\[
T_{\max}=4(500)+(100+200+400)=2,700\text{ ms}
\]

Adding serialization, scheduler overhead, connection acquisition, or other layers can exceed 3,000 ms. Always **re-check elapsed time after each attempt**, rather than estimating once upfront.

### 5.4. Client timeouts do not necessarily cancel server work

When a client times out:
- The socket may close.
- The server may already have committed.
- The server may be waiting on quorum and finish afterward.
- Request cancellation may only be best-effort.

**Never infer from a timeout that a command cannot commit in the future**, especially when retrying non-idempotent operations.

## 6. Exponential backoff: increasing wait intervals after each failure

**Backoff** deliberately delays retries to:
- Give the system time to recover.
- Reduce the hit rate on a struggling backend.
- Prevent requests from Stampeding onto connections/CPU right during leader election.
- Lower the risk of endless tight retry loops.

With base delay \(d_0\), after the \(k\)-th failure (\(k\) starting at 1), you can compute:

\[
d_k=\min(d_{\max},d_0\cdot2^{k-1})
\]

Example with \(d_0=100\) ms, \(d_{\max}=1,600\) ms:

| After failure # | Backoff without jitter |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 1,600 ms |
| 7 | 1,600 ms |

**Capped exponential backoff** prevents waits from growing absurdly huge, yet without capping attempts or elapsed time, clients can still retry forever at the ceiling.

### 6.1. Why not linear backoff?

Linear backoff:

\[
d_k=d_0+k\Delta
\]

can fit some workloads. Exponential backoff backs off faster during prolonged failures, relieving pressure on the backend. There is no rule that every error must use exponential backoff; what matters is **error recovery behavior and load tolerance**.

### 6.2. Never use unbounded bit shifts

A naive implementation:

~~~~java
long delayMillis = baseMillis * (1L << retryIndex);
~~~~

can suffer from:
- Integer overflow after enough shifts.
- Negative delays or wrap-around to 0.
- Sleeping far beyond the deadline.
- Passing large `retryIndex` values from a library.

Use **saturating multiplication**, clamp before multiplying, and bound attempt counts.

### 6.3. One base delay does not fit every system

- A local Redis cache in the same zone has low RTT.
- A cross-region NoSQL quorum write has tens or hundreds of ms of latency.
- A leader election may span multiple timeout periods.
- A bulk import request can tolerate waiting longer than interactive checkout.

Choose base delays from **RTT, recovery behavior, deadlines, load, and server hints**, rather than copying `100 ms` blindly into every operation.

## 7. Why add jitter?

If 10,000 clients all hit an error at T=0 and all retry at exactly 100 ms:

~~~~text
Time    Attempts from affected clients
0 ms    10,000 original requests
100 ms  10,000 retries
300 ms  10,000 retries
700 ms  10,000 retries
...
~~~~

Exponential backoff **without jitter** still synchronizes clients into **request waves** at identical instants, especially when a shared outage failed them together.

**Jitter** adds randomness to wait durations to spread retries across an interval, mitigating the *thundering herd*.

### 7.1. Full jitter

Given exponential cap \(d_k\) at failure \(k\):

\[
wait_k \sim U(0,d_k)
\]

That is, sample uniformly between 0 and \(d_k\).

Example \(d_k=400\) ms:
- Client A picks 18 ms.
- Client B picks 277 ms.
- Client C picks 392 ms.
- Client D picks 144 ms.

Clients no longer retry simultaneously at 400 ms.

**Expectation:**

\[
E[wait_k]=d_k/2
\]

For d=400 ms, the mean is about 200 ms under an ideal distribution. This is an **algorithmic statistic**, not a guarantee that requests spread perfectly uniformly under real scheduling and network jitter.

### 7.2. Equal jitter

A variant:

\[
wait_k=\frac{d_k}{2}+U(0,\frac{d_k}{2})
\]

For d=400 ms, waits fall between 200 and 400 ms.

Expectation:

\[
E[wait_k]=\frac{3d_k}{4}
\]

Equal jitter avoids near-zero sleeps, yet concentrates clients in **the upper half of the interval** rather than all of `[0, d]`.

### 7.3. Decorrelated jitter

A commonly described variant:

\[
wait_k=\min(d_{\max},U(d_0,3\cdot wait_{k-1}))
\]

It uses the previous wait to bound the next, yielding a different wait sequence from full/equal jitter. You must:
- Validate min/max parameters.
- Guard against overflow when multiplying by three.
- Initialize the prior wait consistently.
- Enforce an explicit cap.
- Benchmark behavior on your specific workload.

No single variant wins across every failure distribution, client count, latency SLO, and cost target. **Full jitter** is generally easiest to implement and test; equal or decorrelated jitter can fit when shaping distributions further.

### 7.4. Comparison table

| Strategy | Conceptual formula | Pros | Cons |
| --- | --- | --- | --- |
| Constant wait | \(d_k=d_0\) | Simple | Causes synchronized waves; does not reduce load during long outages |
| Exponential without jitter | \(\min(cap,base\cdot2^{k-1})\) | Gradually lowers frequency | Clients stay synchronized |
| Full jitter | \(U(0,d_k)\) | Spreads across entire window | Some waits can be very tiny |
| Equal jitter | \(d_k/2+U(0,d_k/2)\) | Guarantees minimum wait | More clustered than full jitter |
| Decorrelated jitter | Depends on prior wait and random range | Breaks rhythmic sync, wider spread | Stateful and harder to predict |
| Server `Retry-After` | Per server hint, within policy bounds | Incorporates server state | Many clients may share one timestamp; needs jitter/quota/deadline |

### 7.5. Jitter does not replace a retry budget

Even if 10,000 clients spread evenly across one second:
- The backend may only handle 1,000 requests/s.
- Every client still retries multiple times.
- Total offered load remains many times higher than capacity.

Jitter solves **time synchronization**; retry limits and budgets solve **total allowed load**.

## 8. Timeline examples with jitter

Suppose each attempt fails instantaneously; `base=100 ms`, `cap=800 ms`, max three retries.

**Without jitter:**

~~~~text
Original:   T=0
Retry #1:   T=100 ms
Retry #2:   T=300 ms
Retry #3:   T=700 ms
~~~~

**Full jitter, one illustrative sampled run:**

~~~~text
Original:   T=0
Sleep #1:  63 ms  -> Retry #1 T=63
Sleep #2: 108 ms  -> Retry #2 T=171
Sleep #3: 367 ms  -> Retry #3 T=538
~~~~

Another client might draw 9, 185, 41 ms; retry waves desynchronize.

**Note:** `T=...` shows illustrative relative instants without adding attempt execution times. In production, count **attempt latency** against the deadline.

### 8.1. Jitter spreads retry timing, not operation correctness

If a `POST` committed and its ACK was lost, waiting 63 ms or 367 ms **does not make the `POST` idempotent**. Enforce `operationId`/guards before allowing replay.

## 9. Retry-After and server-directed backoff

Servers or gateways can tell clients to wait.

HTTP example:

~~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/json

{"error":"temporarily_rate_limited"}
~~~~

Or **`Retry-After`** may be an HTTP-date timestamp per the protocol spec.

### 9.1. Interpreting it properly

A sound policy:
- Classify the response as retryable.
- Extract a valid server wait duration if present.
- Apply the client's **deadline and maximum delay**.
- Optionally add jitter without violating the server's minimum wait.
- If not enough time remains to wait, stop instead of firing early.
- Avoid letting millions of clients converge on one exact absolute timestamp if further spreading is possible.

### 9.2. Honoring the server does not mean waiting forever

If the caller has 500 ms left and the server says `Retry-After: 60 seconds`:
- Do not sleep 60 seconds inside that request.
- Return an appropriate throttled/temporarily-unavailable status.
- Optionally schedule **a durable background job** if an async workflow exists and the user contract accepts async semantics.
- Never spawn background work after an HTTP caller cancels if the contract forbids it.

### 9.3. HTTP-date and clock skew

If `Retry-After` specifies an absolute timestamp:
- Client clocks can drift.
- Proxies can alter headers.
- Internal deadlines should still use a monotonic clock for elapsed duration.
- Validate, clamp, and reject anomalous header values per policy.

Never pass parsed header values straight into `Thread.sleep` without bounds checking.

## 10. Retry storms: the load amplification loop

Suppose a system receives **60,000 requests/s** while the backend handles **80,000 attempts/s** steadily.

During an outage, if every original request tries up to **3 times** and retries land in the same measurement window, offered traffic can approach:

\[
60,000 \times 3=180,000\text{ attempts/s}
\]

This is a **worst-case bound under concurrent execution and three attempts**, far above capacity. Timed-out requests spark even more retries, deepening queues.

### 10.1. Retry amplification factor

Defined as:

\[
A=\frac{\text{Total backend attempts}}{\text{Original logical requests}}
\]

For example, 10,000 logical requests generating 23,000 backend attempts:

\[
A=2.3
\]

When the backend is already degrading, a sharp rise in `A` is a red flag.

### 10.2. Expected attempts under independent failures

If each attempt fails independently with probability `p` up to `m` attempts:

\[
E[\text{attempts}]=\sum_{i=0}^{m-1}p^i
\]

With `p=0.2` and `m=4`:

\[
E=1+0.2+0.04+0.008=1.248
\]

However, **independence assumptions usually break down during shared outages**. When an entire cluster loses quorum, `p` approaches 1 for all clients; every client burns all `m` attempts, pushing `A` toward `m`.

Never use independent-`p` math to claim retries are harmless during a correlated outage.

### 10.3. Retry load and recovery capacity

A recovering cluster often has to:
- Elect leaders.
- Replay logs.
- Sync replicas.
- Warm caches.
- Drain backlogs.
- Run compaction/repair.

Serving capacity **immediately after recovery** can be lower than steady state. If clients all retry in a rush, the cluster can re-overload and cycle back into elections and timeouts.

**Curbing offered load is part of recovery**, not just adding replicas.

## 11. Retry budgets: a cap across all requests

`MaxAttempts` bounds **each individual request**, not total retry traffic across many clients.

A **retry budget** caps allowed retries relative to original traffic or capacity.

Example:
- The system receives 10,000 original requests/s.
- Policy allows on average **at most 10% of original requests** as extra retry attempts over a window.
- Retry budget is roughly 1,000 attempts/s, depending on calculation and burst tokens.

When the budget is exhausted:
- Grant no further retries.
- Fail fast or return an appropriate status.
- Never block new requests indefinitely "waiting for retry budget."
- Preserve `operationId`/`UNKNOWN` state for reconciliation.

### 11.1. Token-based retry budgets

A conceptual mechanism:
- Each successful original request deposits retry tokens.
- Each retry consumes tokens.
- The token bucket has a fixed capacity allowing short bursts.
- Do not refill infinitely while the system is failing completely.
- Scope budgets per cell/shard/downstream when they have distinct failure domains.

A single global budget lets one failing shard **drain retry tokens** from healthy shards. Consider **blast-radius isolation**.

### 11.2. Per-tenant budgets

A large tenant generating heavy failures can become a noisy neighbor. If all tenants share one connection pool and retry budget:
- One tenant can monopolize retry slots.
- Small tenants time out even when their own shard is healthy.

Partition budgets by:
- Tenant tier.
- Cell/shard.
- Operation class.
- Interactive vs. batch.
- Read vs. write.
- Region or provider.

Quotas must match real capacity and SLA contracts, not merely tenant revenue.

### 11.3. Budget retries, not unbounded failure traffic

If the backend signals overload:
- Admission control may also throttle new requests.
- Retry budgets must balance against **total admission capacity**.
- Capping retries alone while admitting unlimited new traffic may still overwhelm the system.

A complete design combines **retry budgets + rate limiting + concurrency bulkheads + circuit breakers + load shedding**.

## 12. Multi-layer retries: exponential attempt multiplication

A common mistake:

~~~~text
Mobile client:       3 attempts
API Gateway:         3 attempts
Order Service:       3 attempts
Database SDK:        3 attempts
~~~~

In the worst case, a single intent can trigger up to:

\[
3\times3\times3\times3=81
\]

backend attempts if every layer replays the entire layer below and exhausts its retry limit.

**81 is the simplified model ceiling**, not a claim that every real request makes 81 calls; yet it vividly shows the danger when each layer figures it will "just retry twice."

### 12.1. Pick who owns retries

An architecture might divide responsibilities:
- The DB SDK retries documented connection/topology errors **per contract**.
- The service owns business retries, idempotency, and transaction outcomes.
- The gateway retries only safe methods under policies that prevent duplicate side effects.
- Mobile resends **the same `operationId`** per returned status.
- Every layer shares the **end-to-end deadline**.

It does not always have to be "only one layer retries." What matters is **coordinating total budgets and error classes** to avoid uncontrolled nested retries.

### 12.2. Middleware retrying every HTTP POST is dangerous

If a gateway sees 503/504 and replays `POST /payments/capture` without idempotency:
- The provider may capture twice.
- The database may record two separate transactions.
- The user may be double-charged.

Middleware that does not understand **business operation identity** must never blindly replay side effects based on HTTP status codes.

## 13. Idempotency: the safety condition for write retries

An operation is **idempotent** if re-executing the same logical operation leaves observable state and side effects equivalent to executing it once within the contract.

Intuition:
- **`SET x=10`** can be idempotent with the same value under suitable assumptions.
- **`INCREMENT x by 1`** is not idempotent.
- **`DELETE key K`** can be idempotent regarding key non-existence, yet events, audits, and concurrent recreations add nuance.
- **Create order with random new ID** is not idempotent if each retry generates a new ID.
- **Conditional stock reservation** is not automatically idempotent if the condition still passes on attempt 2.

### 13.1. Why conditional updates alone are insufficient

Suppose `stock=10`, and each order buys 1:

~~~~text
IF stock >= 1:
    stock = stock - 1
~~~~

Attempt 1 with `OP-101`:
- Condition true.
- Commits `stock=9`.
- ACK lost.

Attempt 2 for the same intent without an idempotency guard:
- Condition is still true.
- Commits `stock=8`.

**Non-negative stock** held, yet **one intent deducted twice**.

### 13.2. Stable `operationId`

A request should carry:

~~~~json
{
  "operationId": "OP-101",
  "tenantId": "T-42",
  "sku": "BOOK-42",
  "quantity": 1,
  "requestFingerprint": "sha256:canonical-request"
}
~~~~

Meaning:
- **`operationId`** remains fixed for one business intent.
- When HTTP retries after a timeout, never generate `OP-102`.
- **`requestFingerprint`** detects reusing the same key with an altered body.
- The ledger stores terminal outcomes so retries return the exact prior outcome.
- Unique/conditional guards must be enforced **atomically** at the authority.

### 13.3. Ledger and side effect must share a safe boundary

An ideal design when the engine supports transactions:

~~~~text
BEGIN TRANSACTION
  existing = OperationLedger[operationId]

  IF existing exists:
      REQUIRE existing.requestFingerprint == fingerprint
      RETURN existing.priorResult

  REQUIRE stock >= quantity
  stock := stock - quantity
  reservation := create(newReservationId)
  INSERT OperationLedger[operationId] =
      {fingerprint, status=COMMITTED, reservationId}
  INSERT OutboxEvent[uniqueEventId]
COMMIT
~~~~

When multi-record transactions are unavailable:
- Model **one atomic aggregate item/document**.
- Use a claim-reserve-confirm state machine/workflow with idempotency and reconciliation.
- Or build a dedicated authority responsible for invariants.
- Never write the ledger **after** decrementing via a separate standalone write and pretend it is safe.

### 13.4. Idempotency has scope and lifetime

Define:
- Key scope: per tenant, API, merchant, account, or system-wide?
- Ledger TTL/retention.
- How long can clients or providers retry?
- After ledger expiration, could an old duplicate reappear?
- Same ID + different payload must reject as conflict.
- Where is `operationId` generated (client or server) and stored?
- Does regional failover/migration preserve the ledger durably?
- ID uniqueness and anti-abuse controls.

**An idempotency key with a 24-hour TTL will not stop a duplicate retry 7 days later** if business flows can resend the same intent then. Pick lifecycles deliberately.

## 14. The UNKNOWN state: unavoidable in distributed systems

Timeline example:

~~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as NoSQL authority
    C->>S: POST reserve OP-101
    S->>DB: Conditional transaction OP-101
    DB->>DB: Quorum commit
    DB--xS: ACK lost
    Note over S: Outcome unknown
    S-->>C: UNKNOWN / PENDING VERIFICATION
~~~~

If the service times out, it could be that:
- Commit has not happened yet.
- Commit already happened.
- Commit will happen after the timeout.
- The transaction reached a decision, yet the caller missed the result.

### 14.1. What not to do on UNKNOWN

Do not:
- Resend with a new `operationId`.
- Issue a new payment charge without provider idempotency.
- Return a definitive **REJECTED** solely from a socket timeout.
- Read an eventual search index, see nothing, and assume it never ran.
- Use a single empty `GET` at `t1` to prove an in-flight request will not commit at `t2`.

Do:
- Keep the same `operationId`.
- Query the authoritative operation ledger with appropriate consistency.
- Retry **the same logical operation** under an idempotent guard when policy permits.
- Return `UNKNOWN`/`PENDING` and expose a status lookup path.
- Reconcile aged operations.

### 14.2. Retrying the same ID can be safe, if backed by design

An API:

~~~~http
POST /reservations
Idempotency-Key: OP-101
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
~~~~

Adding an **`Idempotency-Key`** header alone is not enough. The server must:
- Store and check the key **atomically**.
- Guard concurrent requests sharing the same key.
- Return the same prior outcome or a consistent in-progress state.
- Never re-apply side effects.
- Keep outcomes durable across failovers/resharding.
- Reject reusing the key with a different payload.

## 15. Protecting retries for increments, appends, and deletes

### 15.1. Counter increments

~~~~text
INCR views:post-42
~~~~

If the ACK is lost, retrying increments twice. For **view counters**, approximation may be acceptable; for **balances/stock**, it is not.

Recommendations:
- For approximate analytics: publish the semantics and error bounds.
- For business counters: use `eventId`, an operation ledger, or transactions.
- For high throughput: sharded counters + dedup/merge if the contract permits.
- Never equate "atomic `INCR`" with end-to-end exactly-once.

### 15.2. Event appends

~~~~json
{
  "eventId": "EV-901",
  "operationId": "OP-101",
  "type": "OrderCreated"
}
~~~~

Appending to a log can insert duplicate events on producer retries. Consumers need:
- Idempotent apply keyed by `eventId`/version.
- Per-key ordering when required.
- Replay/backfill handling.
- Never use raw client timestamps as unique IDs.

### 15.3. DELETE and tombstones

Repeating `DELETE` on the same key looks idempotent regarding "key absent." However, if:
1. Client sends `DELETE K`; ACK is lost.
2. Another writer recreates `K` with a newer version.
3. Client retries `DELETE K` without a version guard.

the retry can delete **the newly created record**. To protect concurrency semantics, enforce version/CAS/tombstone generation conditions.

### 15.4. Side-effect-free reads can still be dangerous via load

`GET`/search queries are normally data-safe to replay, yet:
- They can fan out across shards.
- Consume heavy CPU/I/O.
- Return stale data when retried on another replica.
- Trigger cache fills or refresh storms.
- Fuel retry storms on overloaded backends.

**Read retries do not need business idempotency like writes, yet still require budgets, deadlines, and consistency contracts.**

## 16. Distinguishing optimistic concurrency conflicts from transient errors

A versioned conditional update:

~~~~text
UPDATE Document
SET balance = ...
IF version == 17
~~~~

If the condition fails, **the version changed** or the precondition was unmet.

Spinning indefinitely with `version=17` is wrong.

A sound optimistic concurrency strategy:
1. Re-read state **with appropriate consistency**.
2. Recompute business intent on the new version.
3. Re-check invariants.
4. Attempt the conditional write with the new version.
5. Stop after a bounded number of conflicts or budget exhaustion.

### 16.1. Not every conflict should retry

- **Out of stock:** return `OUT_OF_STOCK`; do not retry immediately hoping another customer returns stock.
- **Duplicate unique email:** return conflict; do not retry the same payload.
- **Version mismatch from concurrent update:** may retry after re-read if business semantics allow.
- **Lost lease/ownership:** resolve the new owner rather than retrying with a stale fencing token.
- **Transaction serialization conflict:** may retry the whole transaction if supported by the driver/API and free of external side effects.

### 16.2. Re-reads must hit the right source

If a new version committed yet a re-read hits a stale replica returning the old version, the retry loop can keep firing `version=17` and failing.

You need:
- Strong/authoritative reads when driving business updates.
- Or sufficiently fresh session/causal tokens per contract.
- Never cache stale versions across retry attempts.

## 17. Retrying during partitions or quorum loss

A network partition:

~~~~text
Majority group A,B,C       X       Minority D,E
     3/5 voters                        2/5
~~~~

If writes require a majority:
- Side A,B,C can commit once the leader/protocol stabilizes.
- Side D,E **cannot commit** under this quorum.
- Continuous retries on D/E will not conjure extra voters.
- If clients can route to the majority via another path, redirecting/retrying may help.
- If no path exists, fail or degrade per contract.

### 17.1. No-quorum differs from a brief transient 503

A 503 during a 100–500 ms leader election recovers quickly.

A 503 caused by losing a region and leaving only a minority can last hours. Using the same retry policy for both:
- Drains connection pools.
- Burns budgets.
- Grows repair backlogs.
- Creates more unknown operations.

Use failure classification, circuit breakers, and per-shard/per-region observability.

### 17.2. Has quorum actually returned?

Do not merely ping an endpoint. Verify:
- Leader/term stability.
- Voting majority reachability.
- Commit index progress.
- Unstalled WAL/replica application.
- Request p99 within bounds.
- Dropping throttle and timeout rates.

**Consensus liveness** does not automatically mean capacity is ready to absorb a full retry burst.

### 17.3. Fail closed for sensitive operations

If business invariants prohibit:
- Overselling stock.
- Double charging.
- Double-booking the same slot.
- Bypassing recently revoked access permissions.

then when authority is unavailable:
- Never return `CONFIRMED` from an eventual cache.
- Return `TEMPORARILY_UNAVAILABLE`, `PENDING`, or `UNKNOWN` depending on how far the request progressed.
- You may accept local intent under a **different explicit contract**, never pretending it committed globally.

## 18. Retrying during leader elections and stale topology

In single-leader/consensus-backed systems, common errors include:
- Sending requests to an old leader.
- Node returning `not-leader`/redirect.
- Election in progress.
- Router holding a stale leader map.
- Unstable candidate.
- Commit timeout during term transition.

Good strategy:
- Let the driver/topology discovery handle redirects it understands.
- Never maintain an unbounded stale leader cache in application code.
- Retry boundedly on transient `not-leader` errors.
- Cap total attempts/deadlines **including SDK auto-retries**.
- Never "race" a non-idempotent write to multiple leaders concurrently for speed.
- Log term/leader switches where the driver exposes them for debugging.

### 18.1. Hedged requests vs. sequential retries

**Hedging** dispatches an extra copy of a request before the first definitely fails to cut tail latency.

For eventual reads, some systems support hedged reads under tight policies. For writes with side effects:
- Both requests may commit or hit guards.
- Requires strong idempotency—or avoid hedging altogether.
- Increases offered load even when nothing is failing.
- Can worsen hot shards.

**Do not enable hedging globally across all NoSQL operations.**

### 18.2. Failover and hidden SDK retries

A driver may automatically retry connections or certain writes per its semantics. Applications must know:
- Effective `maxAttempts`.
- Effective timeouts.
- Which operations the driver treats as retryable.
- Who owns transaction commit retries.
- Whether DB-level request idempotency actually protects the **business workflow**.

Never wrap 10 outer attempts around an SDK's 10 inner attempts without accounting for amplification.

## 19. Throttling and backpressure

Throttling signals that the server lacks capacity or policy prohibits accepting more load.

Examples:
- HTTP 429 Too Many Requests.
- Provisioned-throughput exceeded errors in managed databases.
- Coordinator rejections due to full queues.
- Per-tenant quotas.
- `TooManyRequestsException` or equivalents.

Proper retry handling:
- Slow down.
- Respect server hints.
- Spread waits with jitter.
- Stop when the deadline expires.
- Adjust concurrency or batch sizes.
- Wait for budget replenishment.

### 19.1. Reduce concurrency, do not just sleep longer

If 1,000 workers all get throttled:
- Increasing each worker's sleep lowers request frequency, yet 1,000 concurrent logical operations still tie up state and threads.
- You may need semaphores/bulkheads to reduce **in-flight requests**.
- For batch imports, lower producer rate or dynamic concurrency.

### 19.2. `Retry-After` does not bypass quotas

If a tenant exceeds a 10,000 writes/s quota:
- Sleeping 100 ms and blasting 100,000 writes together helps nothing.
- You need rate-controlled queuing and draining.
- Interactive HTTP callers can fail fast.
- Background imports can persist job state and pace down to budget.

### 19.3. AIMD and adaptive concurrency

An advanced strategy:
- **Additive increase** in capacity/concurrency when healthy.
- **Multiplicative decrease** when latency/overload spikes.

Or adaptive limiters driven by queue time/p99. Watch out for feedback lag, shifting workloads, and fairness across tenants.

Backoff+jitter is a **retry pacing layer**, not a full system-wide load-control model.

## 20. Circuit breakers, bulkheads, and load shedding

A **circuit breaker** stops sending trial requests to a failing dependency based on thresholds/health policies.

Conceptual states:
- **CLOSED:** pass requests through and track failures.
- **OPEN:** fail fast instead of piling onto a failing backend.
- **HALF_OPEN:** allow a small number of probes to test recovery.

### 20.1. Why circuit breakers complement retries

Without a circuit breaker:
- Every client burns its full retry budget.
- Sustained outages keep receiving traffic.
- Connection pools fill up.

With a circuit breaker:
- Most traffic fails fast.
- Limited probes detect recovery.
- Pointless retry loops are cut short.

### 20.2. Scope breakers to the failure domain

One global breaker for the whole database can block every tenant when only one shard fails.

Scope breakers by:
- Shard/partition or cell.
- Region/endpoint.
- Operation class.
- Backend dependency.

Avoid creating millions of unbounded per-random-key breaker objects in memory.

### 20.3. Bulkheads

Per-tenant / per-workload concurrency caps:
- Large imports cannot starve interactive connections.
- Reporting queries cannot fill the checkout pool.
- Retry workers use isolated queues and slot budgets.

### 20.4. Load shedding

When overloaded:
- Shed low-priority requests early.
- Protect latency-sensitive paths.
- Return **429/503** with explicit semantics.
- Never return fake success for uncommitted writes.

Load shedding sacrifices minor short-term availability to preserve **recoverability and overall SLOs**.

## 21. Java 21: implementing bounded retry with full jitter

Below is a **Java SE** example focusing on a synchronous retry helper. Goals:
- Bound **attempt count**.
- Bound **elapsed time** using a monotonic clock.
- Apply **full jitter** with capped exponential backoff.
- Never swallow **`InterruptedException`**.
- Let the caller decide **which exceptions are retryable**.
- Pass remaining deadline budget into each attempt.
- **Never replay side effects unless the caller provides idempotency**.

~~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedRetry {
    private BoundedRetry() {}

    public record Policy(
            int maxAttempts,
            Duration maxElapsed,
            Duration perAttemptTimeout,
            Duration baseDelay,
            Duration maxDelay
    ) {
        public Policy {
            if (maxAttempts < 1) {
                throw new IllegalArgumentException("maxAttempts < 1");
            }
            Objects.requireNonNull(maxElapsed);
            Objects.requireNonNull(perAttemptTimeout);
            Objects.requireNonNull(baseDelay);
            Objects.requireNonNull(maxDelay);

            if (maxElapsed.isNegative() || maxElapsed.isZero()
                    || perAttemptTimeout.isNegative()
                    || perAttemptTimeout.isZero()
                    || baseDelay.isNegative() || baseDelay.isZero()
                    || maxDelay.compareTo(baseDelay) < 0) {
                throw new IllegalArgumentException("invalid retry timing");
            }

            // Keep Duration -> nanos conversion safely within long range.
            if (maxElapsed.compareTo(Duration.ofDays(1)) > 0
                    || perAttemptTimeout.compareTo(Duration.ofHours(1)) > 0
                    || maxDelay.compareTo(Duration.ofMinutes(5)) > 0) {
                throw new IllegalArgumentException("policy out of bounds");
            }
        }
    }

    @FunctionalInterface
    public interface Attempt<T> {
        T execute(Duration perAttemptBudget) throws Exception;
    }

    @FunctionalInterface
    public interface Retryable {
        boolean test(Exception failure);
    }

    public static <T> T run(
            Policy policy,
            Attempt<T> attempt,
            Retryable retryable
    ) throws Exception {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(attempt);
        Objects.requireNonNull(retryable);

        final long started = System.nanoTime();
        final long limitNanos = policy.maxElapsed().toNanos();

        for (int number = 1; number <= policy.maxAttempts(); number++) {
            long elapsed = System.nanoTime() - started;
            long remaining = limitNanos - elapsed;

            if (remaining <= 0) {
                throw new RetryDeadlineExceededException(
                        "total retry deadline exhausted");
            }

            Duration budget = Duration.ofNanos(
                    Math.min(remaining, policy.perAttemptTimeout().toNanos())
            );

            try {
                // Caller MUST ensure underlying I/O honors budget.
                return attempt.execute(budget);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                // Do not auto-retry every exception or business failure.
                if (!retryable.test(failure)
                        || number == policy.maxAttempts()) {
                    throw failure;
                }

                long elapsedAfter = System.nanoTime() - started;
                long leftAfter = limitNanos - elapsedAfter;
                if (leftAfter <= 0) {
                    throw new RetryDeadlineExceededException(
                            "retry deadline exhausted", failure);
                }

                long capNanos = cappedExponentialNanos(
                        policy.baseDelay().toNanos(),
                        policy.maxDelay().toNanos(),
                        number
                );

                // Full jitter: wait in [0, capNanos].
                long waitNanos =
                        ThreadLocalRandom.current().nextLong(capNanos + 1L);

                // Do not start next attempt past deadline.
                if (waitNanos >= leftAfter) {
                    throw new RetryDeadlineExceededException(
                            "insufficient time for next retry", failure);
                }

                // Sleep may be interrupted; propagation is mandatory.
                TimeUnit.NANOSECONDS.sleep(waitNanos);
            }
        }
        throw new IllegalStateException("unreachable");
    }

    private static long cappedExponentialNanos(
            long base,
            long cap,
            int failedAttemptNumber
    ) {
        long delay = base;
        for (int i = 1; i < failedAttemptNumber; i++) {
            delay = delay >= cap / 2L
                    ? cap
                    : Math.min(cap, delay * 2L);
        }
        return delay;
    }

    public static final class RetryDeadlineExceededException
            extends Exception {
        public RetryDeadlineExceededException(String message) {
            super(message);
        }

        public RetryDeadlineExceededException(
                String message, Throwable cause
        ) {
            super(message, cause);
        }
    }
}
~~~~

### 21.1. Configuration and invocation

~~~~java
BoundedRetry.Policy policy = new BoundedRetry.Policy(
        4,
        Duration.ofSeconds(3),
        Duration.ofMillis(500),
        Duration.ofMillis(100),
        Duration.ofSeconds(1)
);

String id = BoundedRetry.run(
        policy,
        perAttemptBudget -> {
            // SDK timeout must be set <= perAttemptBudget.
            // readCustomerById is a replay-safe read.
            return client.readCustomerById("C-42", perAttemptBudget);
        },
        failure -> isTransientReadFailure(failure)
);
~~~~

`client.readCustomerById` and `isTransientReadFailure` are application-defined; this call site illustrates wiring into a real client. Use the exact error types and timeout APIs exposed by your SDK.

### 21.2. Limitations of the example

- Synchronous retry holds the thread while sleeping; under high load, consider non-blocking async scheduling.
- Error classification is left unimplemented because it depends on the SDK.
- Does not handle `Retry-After` or server-directed delays.
- Lacks a shared retry token budget, circuit breaker, and bulkhead.
- Per-attempt deadline is only passed in: if the callback **ignores the budget and blocks forever**, the retry wrapper cannot rescue it.
- `maxElapsed` does not automatically inherit an external caller's deadline unless the caller constructs a matching policy.
- Does not pass `operationId` into the callback: the caller must enforce it.
- Full-jitter samples near 0 can retry immediately; overall load still needs a retry budget.
- In production, prefer proven resilience libraries and measure retry behavior across every layer.

### 21.3. Why validate `maxDelay <= 5 minutes`?

Specifically, the code uses **`capNanos + 1`** for inclusive upper-bound random selection. Capping `maxDelay` at 5 minutes keeps `long` arithmetic safe from overflow in this example. If building a library accepting arbitrary `Duration`s, add overflow handling and comprehensive bounds validation.

### 21.4. A caution on elapsed deadlines

The code computes **`System.nanoTime() - started`**, rather than comparing two wall-clock timestamps. For short bounded intervals, that is the right way to measure elapsed time. Across machines, use explicit propagation and clock-skew rules at service boundaries.

## 22. Java: HTTP idempotency and timeouts

A Java HTTP caller can keep `operationId` stable and set a timeout per attempt. Illustrative example:

~~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ReservationHttpClient {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI endpoint;

    public ReservationHttpClient(URI endpoint) {
        this.endpoint = endpoint;
    }

    public HttpResponse<String> reserveOnce(
            String operationId,
            String canonicalBody,
            Duration timeout
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(timeout)
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", operationId)
                .POST(HttpRequest.BodyPublishers.ofString(canonicalBody))
                .build();

        return client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );
    }
}
~~~~

**Notes:**
- The `Idempotency-Key` header only helps if **the server actually stores and enforces the key**.
- An `HttpClient` timeout does not prove the request failed to commit.
- If `client.send` is interrupted, preserve/propagate the interrupt; never silently retry.
- One `operationId` must pair with **the same logical payload**; altering the payload across retries must return a conflict.
- HTTP 200/201/202/409/429/503 must be classified per the **API contract**, not by status number alone.
- Stop retrying when the caller cancels, even if server-side socket activity remains.

### 22.1. Never rotate `operationId` on each attempt

Wrong:

~~~~java
for (int i = 0; i < 4; i++) {
    String opId = java.util.UUID.randomUUID().toString();
    // Each attempt may create a brand-new logical operation!
    sendReservation(opId);
}
~~~~

Right in intent:

~~~~java
String opId = java.util.UUID.randomUUID().toString();
// Persist opId alongside user action before sending any request.

for (int i = 0; i < 4; i++) {
    // Retry the exact same logical operationId.
    sendReservation(opId);
}
~~~~

The second loop only illustrates **identity**; it omits backoff, deadlines, and error classification, so combine it with a full retry policy.

## 23. Java async: schedulers instead of sleeping on every worker

With thousands of concurrent requests:
- `Thread.sleep` pins a platform thread while waiting.
- Virtual threads in Java 21 make blocking thread costs much more manageable in many cases, yet do not reduce **logical retries** or database load.
- Async `CompletableFuture`/scheduled executors can schedule retries without tying up main worker threads.

A model:

~~~~text
Attempt future completed exceptionally
    -> classify error
    -> check deadline + retry budget
    -> schedule next attempt after jitter
    -> propagate success/failure/cancellation
~~~~

Issues you must not overlook:
- Cancelling the outer future must prevent scheduling new retries.
- If an attempt keeps running after caller cancel, never assume the server rolled back.
- Never accumulate millions of scheduled retry tasks in RAM.
- Propagate `traceId`/`operationId` and deadlines.
- Shut down executors/resources properly across lifecycles.
- Never spin up a new scheduler/thread per request.
- Enforce backpressure on queues and concurrency caps.

**Going async does not create idempotency automatically.** It only changes how waiting happens.

## 24. Spring/Resilience4j and retry libraries: apply principles, do not copy configs blindly

Java applications often use proven resilience libraries (e.g., Resilience4j or framework/SDK retry modules). These typically support some subset of:
- Max attempts.
- Wait interval.
- Backoff function.
- Jitter/randomization.
- Retry exception/result predicates.
- Circuit breakers.
- Rate limiters/bulkheads.
- Metrics/events.

Always check **your exact version**:
- Does `maxAttempts` include the initial attempt?
- Does the retry timeout include wait time?
- Is jitter full, equal, decorrelated, or percentage randomization?
- Does it retry when a result predicate returns true?
- Do fallbacks mask business errors?
- Are interruption and cancellation propagated?
- Does `Retry-After` handling work for your specific responses?
- Does the underlying NoSQL SDK already perform internal retries?

### 24.1. Annotations do not replace business semantics

A method:

~~~~java
@Retry(name = "databaseWrites")
public Order createOrder(CreateOrderRequest request) {
    return repository.insert(request);
}
~~~~

**This annotation is a purely illustrative sketch**, lacking imports/config and proving nothing about safety. If every invocation generates a new `orderId`, retries can duplicate orders.

Generate **`operationId` outside the retry boundary**, persist the ledger atomically, and verify payload fingerprints.

### 24.2. Never retry an entire transaction body containing external side effects

Bad example:

~~~~text
retry(() -> {
    database.reserve();
    paymentProvider.capture();
    email.send();
});
~~~~

If payment capture succeeds and email times out, retrying the whole body can:
- Reserve stock a second time.
- Capture payment a second time.
- Send duplicate emails.

Instead use:
- Atomic DB transactions/outboxes within supported scope.
- Payment provider idempotency.
- Workflow/saga state machines.
- Worker deduplication for emails.
- **Per-step** retries with `operationId` and outcome verification.

## 25. MongoDB: retryable writes and transaction outcomes

MongoDB provides driver/server capabilities for **retryable reads/writes** under specific conditions, topologies, and operations; transactions carry dedicated labels and error semantics.

Key points:
- Driver-retried writes **do not make an entire business workflow end-to-end exactly-once**.
- A single write with driver retry identity differs from a service creating an order + charging + sending email.
- Write concern timeouts and network timeouts may leave the client uncertain whether commit succeeded.
- Transaction commit can return **`UnknownTransactionCommitResult`**; retrying commit/transaction per driver contract differs from arbitrarily replaying all side effects.
- Duplicate key and validation failures generally must not be retried verbatim.
- Read preference and secondary lag affect read-after-write verification.

### 25.1. An insert with a stable ID

If the application uses a **fixed `_id`** for the same logical order:
- Attempt 1 may insert and lose the ACK.
- Retrying with the same `_id` may hit a duplicate key error.
- Duplicate key **does not by itself prove the existing payload matches what you intended**.
- Read the authoritative record and compare fingerprint/`operationId` before returning the prior outcome.

An idempotency layer must distinguish:
1. Duplicate of the same logical operation → return prior outcome.
2. Duplicate ID with a different payload → conflict.
3. ID reused by an unrelated operation → integrity error.

### 25.2. Too many retry layers

The driver retries per its contract. Outer service retries must:
- Know the effective attempt count.
- Never blindly retry a non-idempotent multi-step workflow.
- Preserve the same session/transaction identity if required by protocol.
- Never classify every `MongoException` as transient.

Follow the exact documented semantics of your driver version rather than guessing from generic exception names.

## 26. Cassandra: QUORUM timeouts and LWTs have distinct semantics

Cassandra has write/read consistency levels and separate mechanisms for **conditional/LWT** operations.

A `QUORUM` write timeout may mean:
- Not enough ACKs arrived before the deadline.
- Some replicas already accepted the mutation.
- The coordinator lacked a complete response.
- Replicas may subsequently converge/repair depending on mechanisms.

For normal writes, never assume every timeout had "zero effect," especially with counters or side-effecting workflows.

### 26.1. Normal writes vs. CAS/LWT

An ordinary upsert with fixed key/value may appear nearly idempotent in final state under timestamp conflict semantics, yet:
- Timestamps, TTLs, concurrent writes, and app-generated IDs can affect results.
- Counter increments are generally not idempotent.
- LWT/conditional operations have distinct session/serial consistency and failure handling.
- Drivers may decide retries based on declared statement idempotency.

**Never mark a counter increment as idempotent** just to make the driver retry faster.

### 26.2. Re-reading after an LWT timeout

If CAS outcome is unknown:
- Use a logical `operationId` in state/ledger where needed.
- Re-read under the proper consistency contract to distinguish outcomes.
- Never use stale eventual reads as final proof.
- Retry within a bounded budget while understanding serial operation semantics.

### 26.3. Retrying does not cure missing replicas

If only one replica is reachable when the consistency level requires quorum:
- Retrying ten times creates zero extra replicas.
- You need topology recovery, routing fixes, or an intentional contract change.
- Never silently lower the consistency level of an invariant-protecting transaction just to get HTTP 200.

## 27. DynamoDB: throttling, conditional failures, and transactions

In DynamoDB:
- Certain throttling/capacity/transient service errors are candidates for backoff+jitter retries.
- `ConditionalCheckFailedException` means the condition failed—not an invitation to replay the exact same write forever.
- A conditional update can still repeat an effect if the condition stays true on attempt 2.
- Transaction APIs offer idempotency tokens within a **service-defined scope/window**; they do not replace a long-lived operation ledger if business lifecycles span longer.
- GSIs have eventual visibility; an item missing from a GSI does not prove the base-table write failed.

### 27.1. Hot partitions and retries

If a hot `tenantId`/key causes heavy throttling:
- Backoff+jitter dampens retry waves.
- Still, the logical partition faces real capacity ceilings.
- You may need sharding/bucketing, access-pattern changes, or producer rate reduction.
- If one item must protect an invariant, never randomly split the item in a way that breaks atomicity.

### 27.2. Retrying `TransactWriteItems`?

Check transaction outcomes and token semantics supported by the SDK/API. Never assume:
- Throttle = transaction had no effect.
- Timeout = transaction rolled back.
- Fresh token = same logical operation.
- Transaction is safe if its body triggers external HTTP payments.

Preserve the **same logical intent**, aligned with API idempotency contracts and deadlines.

## 28. Redis: connection retries, redirects, and non-idempotent commands

Redis scenarios include:
- Network timeouts.
- Connection resets.
- Master/replica failovers.
- Cluster routing via `MOVED`/`ASK` redirections per client semantics.
- Lua scripts or atomic single-instance commands.
- Replication ACKs with durability caveats depending on policy.

### 28.1. `INCR` cannot be replayed arbitrarily

~~~~text
INCRBY quota:T-42 1
ACK lost
Retry INCRBY quota:T-42 1
~~~~

The counter can increment twice. Atomicity of each `INCR` does not prevent duplicate logical intents.

You may need:
- An `eventId`/operation ledger.
- Lua/transaction patterns obeying hash-slot rules in Redis Cluster.
- Or an authority with durability/atomicity matching business needs.

### 28.2. `MOVED`/`ASK` are not business retries

A Redis Cluster client may need to update routing when a slot changes owners. This is a **topology redirect**, not a guarantee in every scenario that the prior command never executed.

Protocol-aware drivers handle redirects properly. Applications should never spray side-effecting writes to multiple nodes because of redirect errors.

### 28.3. Redis cache retries need contractual fallbacks

When a cache times out:
- You may fall back to the authoritative database if backend capacity allows.
- Guard against **cache stampedes**.
- Do not retry cache reads ten times and blow the HTTP deadline.
- Fall back to stale data only when the API contract permits staleness.
- Never rely on stale caches to authorize stock, payments, or permissions requiring fresh truth.

## 29. HBase and write-heavy pipelines

In HBase, transient failures can involve:
- RegionServer or region movement.
- RPC timeouts.
- WAL/storage infrastructure stalls.
- Compaction or memstore pressure.
- Stale routing metadata.

Drivers/APIs have specific retry semantics for eligible operations. Still, applications must distinguish:
- Idempotent `Put` overwrites by stable row key vs. increments/appends.
- Conditional mutations and business invariants.
- Timeouts before vs. after RegionServer processing.
- Multi-row workflows, which do not become atomic merely because each `Put` retries.

### 29.1. Batch imports

For a batch of 1,000 rows:
- Never assume one timeout proves the whole batch failed.
- Partial successes or per-row outcomes may occur per API.
- Retries must use stable keys/`eventId`s.
- Never replay an entire batch without dedup guards if increments or external side effects exist.

### 29.2. Throttle imports when compaction falls behind

Backoff+jitter slows retry cadence, yet if steady ingestion exceeds sustainable throughput:
- WAL/compaction backlogs grow.
- RegionServers run hot.
- Interactive query p99 degrades.

Use admission control, batch sizing, pre-splitting/partitioning, and headroom rather than raising timeouts.

## 30. Search/secondary indices: retrying reads does not make data fresher immediately

A source transaction commits `v42`. The search index has not applied `v42` yet.

Client queries immediately:

~~~~text
Query #1 -> v41
Query #2 -> v41
Query #3 -> v41
Query #4 -> v42
~~~~

If the API promises eventual search with a freshness SLO:
- Display `v41` with an appropriate label.
- Use bounded wait/polling when users need to see their immediate edit.
- If the deadline expires, return `PENDING_INDEXING` rather than pretending the source write never committed.
- Never crank polling QPS up while the indexer lags.

### 30.1. Read-your-writes needs tokens or routing

Some systems offer session tokens or `minVersion` reads. Right after writing `v42`:
- Pass the token to require at least `v42` where supported.
- Wait or route to an up-to-date replica.
- If unmet within deadline, fail or return pending.

**Retrying `GET` against stale replicas without a minimum-version guard can keep returning `v41`**, or even jump backward between attempts.

### 30.2. Status polling is not commit retrying

After creating an order:
- `POST` commits once under the idempotency policy.
- `GET /operations/OP-101` can be polled with backoff+jitter and a deadline.
- Never re-issue `POST` with a new ID just because search hasn't caught up.

Polling is its own workload and also requires budgets and server-side support.

## 31. Per-operation retry policies

| Operation | Retry on transient errors? | Safety guard | When budget expires |
| --- | --- | --- | --- |
| Point GET eventual | Allowed | Load/deadline cap | Return error or stale fallback per contract |
| Strong read | Allowed | Never silently weaken consistency; session context | Unavailable/timeout |
| Full scan / aggregation | Very limited | Query cost budget, cursor | Fail/cancel/defer batch |
| Upsert by stable ID | Allowed | Check payload/version/concurrency semantics | `UNKNOWN` or proper error |
| Increment counter | Never blindly | `eventId`/dedup or accepted approximation | `UNKNOWN`/reconcile |
| Create order | Only under idempotency | `operationId` + atomic result ledger | `UNKNOWN`/`PENDING` |
| Conditional stock reserve | Only under idempotency | Guard for **same intent** | `UNKNOWN`/`REJECTED` per evidence |
| Payment capture | Per provider contract | Provider idempotency key | `UNKNOWN` + provider reconciliation |
| CAS / version conflict | Allowed after re-read | Recompute business intent | Conflict/abort |
| Transaction commit | Per driver protocol | Preserve TX identity, no repeated side effects | `UNKNOWN` and look up outcome |
| CDC consumer apply | Usually yes | `eventId`/version/idempotent projection | DLQ/replay with audit |
| Delete | Conditional | Version/generation avoids deleting recreated items | `UNKNOWN`/reconcile |
| Background import | Yes | Stable row IDs, checkpoints, rate control | Persist checkpoint/defer |

**Per-operation policies** beat a **global `retryCount=10`**.

## 32. How do SLOs and retry policies interact?

Suppose checkout requires p99 < 300 ms. If:
- Attempt 1 times out after 250 ms.
- Backoff sleeps 100 ms.
- Attempt 2 takes 250 ms.

the request finishes in ~600 ms—**missing p99** even though retrying brought eventual success.

### 32.1. Measure success rate and latency together

Track:
- Percentage of requests succeeding **within deadline**.
- Percentage succeeding yet breaching SLO.
- Non-retryable failure rate.
- Retry-budget exhaustion rate.
- Retry amplification.
- Per-attempt latency and full request latency.
- Unknown write outcomes and reconciliation time.
- DB error rates, throttling, and leader elections.

A policy raising success rate from 95% to 98% while pushing p99 from 200 ms to 4 seconds may violate product requirements.

### 32.2. Tail latency and retries

Retrying a slow request can:
- Shift the request to a healthy node and improve tail latency, if backend capacity has headroom.
- Inflate queues/contention and worsen p99.
- Delay other requests.
- Cause the server to process duplicate attempts concurrently if the first attempt was not cancelled.

Measure **offered load vs. achieved throughput**, not only the latency of the final successful request.

### 32.3. Align deadlines with the business critical path

A 100 ms listing GET and a 30-minute reconciliation job must not share one retry policy. Interactive requests need:
- Few attempts.
- Short deadlines.
- Fast failure when servers cannot serve.
- Explicit pending states.

Background workflows can:
- Persist state/checkpoints.
- Wait longer with wider jitter.
- Respect quotas.
- Reconcile IDs after crashes.
- Avoid holding an HTTP request open pointlessly for 30 minutes.

## 33. Designing server error responses and retry hints

The backend can guide clients cleanly with an explicit contract:

| Response / outcome | Meaning to convey | Client action |
| --- | --- | --- |
| 200/201 COMMITTED | Confirmed per contract | Stop |
| 202 ACCEPTED/PENDING | Intent accepted, not necessarily business-committed | Poll operation status |
| 400/422 validation | Invalid payload | Do not retry identically |
| 401/403 | Auth or permission failure | Handle auth, do not spam retries |
| 404 definitive | Resource absent per authoritative contract | Stop or handle in business logic |
| 409 conflict | Precondition/uniqueness conflict | Re-read/recompute or inform user |
| 429 throttled | Temporary limit | Backoff, `Retry-After`, budget |
| 503 unavailable | Backend temporarily unable to serve | Backoff/circuit and deadline |
| 504 timeout | Upstream gave no result in time | For writes, treat as potentially `UNKNOWN` |
| Transport failure after send | Unknown outcome | Reconcile / idempotent replay |

Not every service must use these exact status codes; what matters is a **machine-readable contract separating committed, rejected, pending, and unknown**.

### 33.1. Useful fields in error bodies

~~~~json
{
  "errorCode": "QUORUM_TEMPORARILY_UNAVAILABLE",
  "retryable": true,
  "operationId": "OP-101",
  "outcome": "UNKNOWN",
  "retryAfterMillis": 500,
  "requestId": "REQ-901"
}
~~~~

**Never blindly trust a `retryable` flag injected by an arbitrary proxy**: the SDK/service must still protect operation contracts and enforce idempotency. Having `retryable=true` never removes double-side-effect risk if `operationId` is not enforced.

### 33.2. Latency depends on retry location

A 503 because shard 17 lost quorum must not make clients spam every other shard. Errors should provide:
- Shard/cell/region identifier for observability.
- Redirect target if the protocol supports it.
- Throttling scope.
- Load-aware server retry hints.

Avoid exposing sensitive internal topology in public APIs unnecessarily; map them to safe retry-policy fields.

## 34. Observability: treat retries as a distinct workload

Minimum dashboard panels:

| Metric | Question it answers |
| --- | --- |
| Original request rate | How many intents are users actually generating? |
| Total attempts rate | How many total calls including retries hit the backend? |
| Retry amplification factor | How many attempts does each logical request trigger? |
| Retry attempts histogram | How many attempts do requests typically consume? |
| Retry reason breakdown | Throttle, network, leader change, quorum, or timeout? |
| Backoff distribution | Is jitter actually spreading waits? |
| Retry budget remaining / denials | Is retry load being capped? |
| Circuit breaker state | Which dependencies are open/half-open? |
| Per-tenant/cell retries | Is one tenant acting as a noisy neighbor? |
| Per-attempt timeout rate | Is the backend slower than the attempt timeout? |
| End-to-end deadline misses | Are we returning late after callers expired? |
| `UNKNOWN` operation count/age | How many writes have unverified outcomes? |
| Idempotency hits/conflicts | How many replays returned prior results or misused keys? |
| Duplicate business effects | Any double orders, debits, or increments? |
| Leader elections / quorum health | Do retries coincide with failovers/partitions? |
| Queue depth / backlog | Are retries prolonging queue pressure? |
| Recovery time after fault | How long does recovery take under retry load? |

### 34.1. Do not count exceptions alone

A system can artificially shrink its exception rate via aggressive internal SDK retries, while:
- Request p99 climbs.
- Backlogs grow.
- Clients time out before the SDK finishes.
- DB attempts surge.
- `UNKNOWN` outcomes are hidden.

Measure both **inner attempts and outer logical outcomes**.

### 34.2. Tracing by logical operation

A trace might show:

~~~~text
traceId = TR-901
operationId = OP-101
originalRequest = true

attempt #1:
    endpoint = node-A
    failure = leader_not_ready
    elapsed = 150 ms

backoff:
    cap = 100 ms
    chosenJitter = 68 ms

attempt #2:
    endpoint = node-B
    failure = timeout_unknown
    elapsed = 300 ms

reconciliation:
    ledger OP-101 = COMMITTED
    reservationId = RES-77

final:
    COMMITTED (prior result)
~~~~

Never generate a new `operationId` per span; separate `attemptId`s are great for debugging as long as they link to the **same logical identity**.

### 34.3. Metric cardinality

Never put `operationId` or every `userId` into time-series metric labels:
- Cardinality explodes unboundedly.
- Monitoring itself becomes a noisy neighbor.
- Sensitive identifiers leak.

Keep labels at operation type, cell, region, and error category; keep `operationId` inside access-controlled logs and traces.

## 35. Testing jitter and retries under shared outages

Testing a single request returning 503 is not enough to evaluate retry storms.

### 35.1. Scenario: 10,000 concurrent clients

Suppose:
- 10,000 clients start simultaneously.
- The server becomes unavailable for 1 second.
- Each client allows up to 4 attempts.
- `baseDelay=100 ms`, `cap=1,000 ms`.
- Compare **no jitter** vs. **full jitter**.

Measure:
- Attempts per 10 ms bucket.
- Peak attempted QPS.
- Total attempts reaching the backend.
- Queue depth and CPU.
- Recovery duration.
- Success within deadline.
- p95/p99.
- Retry budget denials.

No jitter produces sharp spikes at exact theoretical backoff instants; full jitter spreads requests over the interval, yet **does not bound total attempts on its own**.

### 35.2. Fault matrix

| Fault | Operation type | What to verify |
| --- | --- | --- |
| Connect failure before send | Idempotent GET | Budgeted retry succeeds after recovery |
| Network timeout after commit | Create order | Same `operationId` creates no duplicate order |
| 500 ms leader election | Strong write | Backoff curbs storms without breaking deadlines |
| 10-minute minority partition | Quorum write | Controlled stop; no infinite retries |
| 429 throttling | Batch importer | Honor `Retry-After` and cap QPS |
| Repeated 503s | GET/Search | Circuit breaker and fallback per contract |
| Version conflict | CAS update | Bounded re-read/recompute; never replay stale version |
| Hard quota exceeded | Any write | Do not replay identically when account lacks quota |
| Slow query p99 | Scatter-gather read | Retries do not amplify scan load excessively |
| Cache outage | Product listing | Bypass/guard against thundering herd |
| Stale follower | Read-your-writes | Never return stale version under stronger promise |
| SDK + service nested retries | Any request | Effective attempts stay within budget |
| Interrupted/cancelled | Java worker | Zero new retries after cancel |
| Idempotency ledger lag | Operation status | Never conclude uncommitted from eventual read |
| Background replay | CDC consumer | Duplicate/out-of-order events applied idempotently |
| Cold cache after failover | Read-heavy | Gradual recovery, admission caps |
| Java process restart | Durable job | Same `operationId` and retry history survive |
| Payment provider timeout | Capture | Reconcile provider without double charging |

### 35.3. Pass/fail criteria

Examples:
- **Correctness:** zero double reserves/charges; no stale reads outside contract.
- **Amplification:** `attempts / original requests` below configured threshold.
- **Budget:** no request exceeds the policy-owning layer's `maxAttempts`.
- **Deadline:** zero retries after caller cancellation; timeouts reported clearly.
- **Recovery:** service stabilizes within target; no post-failover retry surge.
- **Fairness:** small tenants do not breach SLOs because a large tenant fails.
- **Observability:** every retry records reason, attempt number, and distinct outcome.
- **Unknown reconciliation:** `UNKNOWN` operations drain per runbook instead of being forgotten.

**Never judge correctness by HTTP success rate alone.**

## 36. Benchmarking retry policy impact on capacity

An experiment specification:

~~~~yaml
experiment: bounded-backoff-jitter-nosql
application:
  javaVersion: 21
  operationClasses:
    - point_read
    - conditional_reserve
    - create_order_idempotently
    - append_event
    - batch_import
traffic:
  originalRequestsPerSecond: 12000
  clientConcurrency: 3000
  distribution: zipfian
  burstMultiplier: 4
policies:
  - no_retry
  - immediate_retry_3_times
  - exponential_without_jitter
  - exponential_full_jitter
  - exponential_equal_jitter
  - full_jitter_with_retry_budget
bounds:
  maxAttemptsIncludingInitial: 4
  totalDeadlineMillis: 3000
  perAttemptTimeoutMillis: 500
  baseDelayMillis: 100
  capDelayMillis: 1000
faults:
  - normal
  - leader_election
  - node_partition
  - service_throttling
  - slow_disk
  - ack_loss_after_commit
  - hot_partition
measure:
  - backend_attempts_per_second
  - retry_amplification
  - p50_p95_p99_end_to_end
  - error_and_timeout_rate
  - unique_operations_committed
  - duplicate_business_effects
  - unknown_operation_count
  - retry_budget_denied
  - recovery_time
  - cpu_memory_disk_network_queue_depth
~~~~

This is an **experiment specification**, not a runnable native configuration. Wire a load generator to your SDK and authorized fault-injection harness.

### 36.1. Illustrative results

| Policy in hypothetical outage | Peak attempts/s | End-to-end p99 | Recovery | Issue |
| --- | ---: | ---: | --- | --- |
| No retry | 12,000 | 400 ms (many errors) | Fast load recovery, many failed requests | Poor short-term UX resilience |
| Immediate retry 3x | 46,000 | 2,400 ms | Slower | Storms and queues |
| Exponential without jitter | 32,000 in spikes | 1,800 ms | Wavy | Synchronized retries |
| Full jitter | 21,000 | 1,500 ms | Better in example | Still needs a budget |
| Full jitter + budget | 14,000 | 1,200 ms | Steadier | Some requests denied retries |

**All figures are hypothetical**, not physical laws or real benchmarks. When reading the table:
- Peak attempts/s differs from total attempts.
- p99 over successful requests alone hides timeouts; report both.
- Recovery also depends on disk, log replay, and network.
- A policy with higher availability may be worse on cost or latency.
- For non-idempotent writes, even the fastest policy is **unacceptable** if it causes duplicate side effects.

### 36.2. Test correlated faults

Do not simulate only 1% independent random failures. Include:
- All clients hitting 503 simultaneously for 30 seconds.
- 30% of shards losing quorum.
- Network partition between EU↔VN.
- Individual nodes hitting slow disks.
- One mega-tenant hammering a hot partition.
- Responses dropped **after commit**.

These are the exact scenarios where retries pose the greatest danger.

## 37. Runbook when a retry storm stalls NoSQL recovery

### Step 1 — Detect the storm

- Has original request rate changed much?
- Has backend attempt rate climbed far above original rate?
- What is retry amplification `A`?
- Are dominant retry reasons throttling, timeouts, leader changes, or quorum?
- Are effective `maxAttempts` multiplying across SDK/gateway/service?
- Is a single tenant, endpoint, or shard driving most retries?

### Step 2 — Identify the real failing dependency

- Node/leader election health?
- Voting quorum?
- Disk fsync/compaction?
- Network packet loss/RTT?
- Hot keys/partitions?
- Rate limits and capacity?
- Exhausted connection pools?
- Search/index lag vs. actual source DB failure?

### Step 3 — Actively shed load

- Enforce retry budgets.
- Trip appropriately scoped circuit breakers.
- Throttle batch imports and background jobs.
- Reduce in-flight concurrency.
- Return fast 429/503/`PENDING` per contract.
- Preserve interactive capacity for critical operations.
- Never return fake `COMMITTED` to mask failures.

### Step 4 — Protect data in `UNKNOWN` state

- Never delete or rotate `operationId` on timeout.
- Query authoritative ledgers / transaction status.
- Use provider idempotency for payments.
- Never retry non-idempotent writes lacking deduplication.
- Maintain a list of unresolved operations and their ages.

### Step 5 — Recover and reopen traffic under control

- Wait for quorum, leader, and storage stability.
- Monitor replication and log-replay progress.
- Keep half-open circuits with limited probes.
- Ramp up QPS gradually with caps.
- Apply backoff+jitter for queued workers.
- Watch cache warmups and repair load.

### Step 6 — Post-incident reconciliation

- How many `UNKNOWN` operations remain?
- Were any duplicate bookings, debits, or counter increments created?
- Has retry amplification returned to baseline?
- Have per-tenant p99 and error budgets recovered?
- Is there any CDC/index/search backlog?
- Do timeouts, retry ownership, or topology need updates?
- Were there observability blind spots from hidden retries in one layer?

**During an outage, restoring system capacity and protecting correctness outweigh forcing HTTP 200 for every client via endless retries.**

## 38. Error-prone misconceptions

1. **"Retrying immediately lowers latency."** When many clients fail together, immediate retries overload the backend.
2. **"Exponential backoff is enough."** Without jitter, clients still fire in synchronized waves.
3. **"Jitter prevents all retry storms."** It spreads timing, not total attempt volume.
4. **"`MaxAttempts=3` always means three retries after the first."** Check your library's exact semantics.
5. **"With `maxAttempts`, no deadline is needed."** A single attempt can block far too long.
6. **"With a per-attempt timeout, total time is bounded."** Multiple attempts + sleeps can exceed the deadline.
7. **"With a deadline, no retry budget is needed."** Millions of requests can still push load past capacity.
8. **"Retry every 5xx error."** Not if side effects may already have committed.
9. **"504 means the server rolled back."** The ACK may have been lost after commit.
10. **"A DB write exception means the command never ran."** Transport errors usually leave outcomes unknown.
11. **"Atomic counters make retrying `INCR` safe."** Atomic does not mean idempotent.
12. **"Conditional `stock >= 1` prevents double reservation."** One intent can still subtract twice if enough stock remains.
13. **"Adding an `Idempotency-Key` header is enough."** The server must enforce it atomically.
14. **"Duplicate key always means success of the same operation."** Verify `operationId` and payload fingerprint.
15. **"Generating a new UUID on retry avoids duplicates."** That is precisely what causes duplicate effects.
16. **"An eventual `GET` returning nothing means the write didn't commit."** Replicas/indices may lag.
17. **"A strong read seeing nothing at `t1` proves an in-flight write won't commit at `t2`."** Not if the request is still running.
18. **"Retrying until quorum returns is safe."** Outages can last hours and trigger storms.
19. **"Just add more threads so the server recovers."** If the DB lacks quorum or has a hot key, threads add pressure.
20. **"Setting infinite timeouts solves leader elections."** It grows backlogs and hangs UX.
21. **"Gateway retries and SDK retries don't interact."** Attempts can multiply exponentially.
22. **"Driver retryable writes cover payments and emails."** There is no automatic cross-service guarantee.
23. **"Hedged writes are as safe as hedged reads."** Not without guards.
24. **"Full jitter guarantees non-zero delays."** Sampling can draw close to 0.
25. **"Equal jitter always beats full jitter."** Depends on workload and goals.
26. **"Decorrelated jitter is stateless."** It typically depends on the previous delay.
27. **"`Retry-After` must always be waited out even past caller deadlines."** Stop early when expired.
28. **"`Retry-After` only uses seconds."** HTTP also allows an HTTP-date timestamp.
29. **"Sleeps can swallow `InterruptedException`."** Cancellation must be propagated.
30. **"Virtual threads make retry storms disappear."** Backend attempts do not shrink.
31. **"Throttling means retry sooner."** You must reduce offered load.
32. **"Global circuit breakers are always best."** One bad shard can block every tenant.
33. **"If a retry succeeds, initial failures don't need metrics."** Track amplification and underlying failures.
34. **"Reporting successful p99 alone is enough."** It ignores timeouts, rejections, and unknown outcomes.
35. **"A 1% random failure test represents production."** Real outages are correlated.
36. **"Retrying a whole transaction body with provider capture is fine."** It can double charge.
37. **"Read-only queries need no retry bounds."** Scans still burn CPU and I/O.
38. **"Raising retry counts always raises success rates."** Under overload, it can hurt both success and recovery.
39. **"Returning HTTP 202 means committed."** It may only mean the intent was queued.
40. **"Only clients need backoff."** Server admission control and load shedding matter equally.

## 39. Case-study exercise: three-region NoSQL booking

A booking service uses Java 21 and NoSQL with these assumptions:
- Three regions: **VN, EU, US**.
- Quorum-backed cluster for holding bookings.
- 12,000 logical requests/s at peak.
- 40% reads, 40% conditional reservations, 20% event ingestion.
- Gateway timeout: **4 seconds**.
- Order Service deadline: **3 seconds** for DB workflow.
- SDK has built-in retries for certain errors.
- Search index updates asynchronously.
- One slot cannot be confirmed for two guests.
- One `operationId` must not create multiple reservations.
- A failover can cause 50% of requests to time out for 2 seconds.
- A region can suffer a 10-minute partition.

### Part A — Error classification

Given:
1. Connect refused before send.
2. 429 `Retry-After: 2`.
3. 503 during leader election.
4. 504 after sending stock-reserve request.
5. 400 invalid quantity.
6. 409 version conflict.
7. `ConditionalCheckFailed` because slot is already held.
8. Quorum unavailable for 10 minutes.
9. Client thread interrupted.
10. Search `GET` returns older data than source.

For each error, determine:
- Transient / permanent / unknown?
- Is retrying safe?
- Is `operationId`/ledger required?
- Can backoff help?
- What should be reported when budget expires?

### Part B — Backoff schedule math

Suppose:
- Base delay = 100 ms.
- Cap delay = 800 ms.
- Max attempts = 5 (including initial).

1. Compute capped exponential delays after each failure.
2. Compute the full-jitter range for each delay.
3. Compute the equal-jitter range.
4. Compare expected wait per step.
5. Explain why no-jitter synchronizes thousands of clients.

### Part C — Total time calculation

Suppose 4 attempts, 500 ms timeout each, unjittered backoffs of 100, 200, 400 ms.

- Compute the ideal worst-case total time.
- With a 2-second deadline, can all 4 attempts run?
- If attempt 1 takes 900 ms because a callback ignores its timeout, does the policy still hold?
- Why are monotonic elapsed deadlines and SDK-enforced per-attempt timeouts both required?

### Part D — Retry amplification calculation

There are 12,000 original requests/s. During an outage, all requests burn all 4 attempts.

1. What is the modeled upper bound on offered backend attempts/s in the same window?
2. If the backend handles 25,000 attempts/s, can it overload?
3. Does adding full jitter by itself reduce total attempts below 48,000?
4. Roughly how does a 10%-of-originals retry budget bound added retry traffic?
5. Why does a correlated outage differ from independent failures with `p=0.2`?

**Hint:** With 4 attempts, the simple worst-case bound is **48,000 attempts** for **12,000 original logical requests** in the same cohort. Jitter changes *when* they fire; budgets cap *how many* retries fire.

### Part E — Lost ACK after commit

`OP-101` reserved successfully, yet the service lost the ACK. Client retries:
- Why is switching to `OP-102` wrong?
- How should `OperationLedger` + fingerprint be designed?
- What must happen if the ledger writes separately after reserving?
- If a search `GET` in EU does not show `OP-101` yet, does that prove it didn't commit?
- Should the UI display `COMMITTED`, `REJECTED`, or `UNKNOWN`/`PENDING`?

### Part F — Per-operation policies

Design policies for:
- Point GET eventual.
- Strong read after write.
- Conditional room-slot reserve.
- Version=17 update conflict.
- Event append by `eventId`.
- Payment capture.
- Full-scan report.
- Background 1M-event import.

Each policy must specify:
- Retryable condition.
- Idempotency guard.
- Max attempts.
- Max elapsed.
- Backoff/jitter.
- Circuit/budget.
- Outcome when budget expires.

### Part G — Java

From the `BoundedRetry` example:
1. Point out where cancellation is checked.
2. Why must callbacks honor `perAttemptBudget`?
3. Add a retry budget and `Retry-After` support.
4. Place `operationId` generation outside the retry loop.
5. Design a test replacing `ThreadLocalRandom` with a deterministic random source to control timing in unit tests.
6. Avoid `Thread.sleep` inside an event loop serving thousands of connections.

### Part H — Multi-layer retries

Suppose:
- Mobile: 3 attempts.
- Gateway: 2 attempts.
- Service: 3 attempts.
- SDK: 4 attempts.

Compute worst-case nested amplification:

\[
3\times2\times3\times4=72
\]

If one original action can fan out into 72 calls, how do you assign retry ownership per layer and share deadlines? Which layer should own **idempotency and business outcomes**? Which layer should own **topology reconnects**?

### Part I — Fault injection

Design tests including:
1. 500 ms leader election.
2. 10-minute minority partition.
3. 429 throttling with `Retry-After`.
4. Simultaneous burst of 10,000 clients.
5. ACK lost after DB commit.
6. Continuous CAS conflicts.
7. Cache outage and stampede.
8. 15-second search index lag.
9. Hidden 3x SDK retries.
10. Client cancellation during sleep.
11. Single-tenant retry flood.
12. Recovery and queue drain.

For each test, define pass/fail criteria for:
- Correctness.
- Deadlines.
- Total attempts.
- p99.
- Retry budget.
- `UNKNOWN` operations.
- Recovery time.

### Part J — Design critique

A teammate proposes:

> "Just retry 10 times with no sleep because NoSQL errors usually clear up. Order creation uses a transaction, so generate a fresh UUID each time to be safe. On timeout, treat it as failed so the user clicks again. If all clients retry together, backend autoscaling will handle it."

Critique this using:
- Retry storms and amplification.
- Capped exponential backoff + jitter.
- Attempts/deadlines/budgets.
- `UNKNOWN` commits and `operationId` idempotency.
- Quorum loss conditions.
- Autoscaling lag and hot partitions that cannot auto-split.
- Required tracing, metrics, and fault injection.

### Solution outline

A viable system should:
- **Retry** only classified transient failures, and replay writes only under **`operationId`/atomic guards**.
- Bound attempts, elapsed deadlines, per-attempt timeouts, and shared budgets.
- Use capped exponential backoff with **full jitter**, honoring `Retry-After` where applicable.
- Use circuit breakers/load shedding to prevent retry storms during prolonged outages.
- Preserve `UNKNOWN` when commit ACKs are lost and **reconcile** against an authoritative ledger.
- Separate search/eventual reads from booking/payment decisions.
- Validate against **correlated** failures, not just random single failures.

## 40. Production checklist for safe retries

Before enabling retries on a NoSQL operation, verify:

1. **Are transient, permanent, and `UNKNOWN` errors clearly classified?**
2. **Does the operation have side effects?**
3. **If so, are replays guarded by an idempotency key and atomic ledger?**
4. **Is `operationId` preserved across HTTP, gateway, service, and SDK?**
5. **Are same key + different payload requests rejected?**
6. **Is ledger retention long enough for every retry workflow?**
7. **Are conditional updates clearly distinguished from idempotency?**
8. **Does `maxAttempts` explicitly count or account for the initial attempt?**
9. **Are `maxElapsed` and end-to-end deadlines enforced together?**
10. **Does underlying I/O actually honor `perAttemptTimeout`?**
11. **Do client cancellation and thread interrupts stop further retries?**
12. **Is backoff capped and protected against overflow?**
13. **Is jitter applied to curb thundering herds?**
14. **Is `Retry-After` parsed, clamped, and honored properly?**
15. **Is there a system-wide or failure-domain retry budget?**
16. **Are admission rate limits and concurrency bulkheads in place?**
17. **Are circuit breakers scoped properly by shard/cell/region?**
18. **Have overlapping SDK/gateway/service retries been eliminated or bounded?**
19. **Is hedging disabled for non-idempotent writes?**
20. **Are post-send timeouts represented as `UNKNOWN` rather than assumed rollbacks?**
21. **Is there an API or workflow to look up/reconcile operation outcomes?**
22. **Do verification reads use authoritative/appropriate consistency modes?**
23. **Are rapid retries prevented during sustained quorum loss?**
24. **Are version conflicts separated from transient system failures?**
25. **Do batch imports have per-item checkpoints and idempotency?**
26. **Are retry amplification and original logical QPS monitored?**
27. **Do p99/error-budget metrics include both successful and failed requests?**
28. **Is retry impact on other tenants and backend recovery measured?**
29. **Have lost ACKs, partitions, and correlated outages been fault-injected?**
30. **Do runbooks cover load shedding, gradual circuit reopening, and data reconciliation?**

**Conclusion:** In distributed NoSQL systems, **bounded retries** handle transient faults safely only when enclosed within **deadlines, retry budgets, and idempotency contracts**. **Exponential backoff** slows retry pacing during prolonged failures; **jitter** breaks synchronization among failing clients; and **circuit breakers, admission control, and bulkheads** stop retry storms from exhausting resources before recovery finishes. Still, **no waiting algorithm makes a non-idempotent write safe**, and **a timeout never proves a transaction rolled back**. Keep `operationId` constant, reconcile `UNKNOWN` states against authoritative sources, monitor **attempt amplification, p99, error rates, and business invariants**, and verify policies with fault injection covering partitions, leader elections, throttling, and post-commit lost ACKs.
