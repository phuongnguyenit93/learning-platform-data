# Request-Wide Deadlines vs. Per-Attempt Timeouts

An order lookup API is expected to respond within **800 ms**, yet the NoSQL driver is configured with a **600 ms per-attempt timeout** and up to three retries. When a replica slows down, the application can execute three 600 ms waits, plus backoff and connection acquisition delays. The user gave up long ago, while the server keeps querying—adding load right when the cluster is already struggling.

This is a critical distinction between a **deadline for the entire intent/request** and a **per-attempt timeout** in the *Distributed Failures and Retries* chapter of Database No SQL:

- **Request-wide deadline** is the final cutoff that the entire flow—including queuing, querying, retries, backoff, and sending the response—must honor.
- **Per-attempt timeout** only caps the duration of one specific attempt; if retries run without checking remaining time, total duration can still far exceed the SLO.
- **Cancellation** can curb wasted work, but does not mean a write operation definitely rolled back.
- **Idempotency and outcome lookup** are what make retries safe when a write may have committed before its response was lost.

This lesson covers time-budget modeling, deadline propagation across services, retry and backoff selection, effects on tail latency and hot partitions, Java/NoSQL examples, and experiments distinguishing timeouts, overload, and unknown commit outcomes.

Numbers in this lesson are **hypothetical values illustrating the methodology**, not recommended defaults for any product. Timeout syntax, cancellation, retryable writes, request throttling, and write concerns vary by database, driver, version, topology, and environment. When applying them, inspect your active tool's contract and measure under real workload conditions.

## 1. Common problem: per-attempt timeouts accumulate

Suppose:

~~~text
Desired HTTP service deadline:     800 ms
DB timeout per attempt:            600 ms
Max retries:                       3 attempts
Backoff between attempts:          100 ms, 200 ms
Connection-pool wait:              up to 150 ms each
~~~

A bad execution schedule can look like:

~~~text
T=   0 ms: request enters API
T= 150 ms: connection acquired
T= 750 ms: DB attempt #1 times out
T= 850 ms: backoff #1 finishes
T=1000 ms: another connection acquired
T=1600 ms: DB attempt #2 times out
T=1800 ms: backoff #2 finishes
T=1950 ms: another connection acquired
T=2550 ms: DB attempt #3 times out
~~~

Even though the service aimed to respond in 800 ms, the operation can consume **2,550 ms**, before counting validation, serialization, and response network transit. A simple estimation formula:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{initial}}+
\sum_{i=1}^{n}(T_{\mathrm{queue},i}+T_{\mathrm{attempt},i})+
\sum_{i=1}^{n-1}T_{\mathrm{backoff},i}
+T_{\mathrm{response}}
\]

Components can overlap or finish before timing out, so this is a **budget model**, not an exact p99 predictor. Still, it shows one thing clearly: setting a 600 ms per-attempt timeout **does not** cap the request at 600 ms, and larger retry counts allow total duration to balloon.

## 2. Terms commonly confused

| Term | Appropriate definition | Example |
|---|---|---|
| **Deadline** | Final timestamp cutoff for an operation/workflow | Request must finish before 10:00:00.800 |
| **Remaining budget** | Time left from now until the deadline | 240 ms remaining |
| **Per-attempt timeout** | Time limit for one dependency call | Each DB call at most 180 ms |
| **Connect timeout** | Limit for establishing a connection at one layer | TCP connect at most 60 ms |
| **Pool-acquire timeout** | Limit for waiting on a connection from the pool | Pool wait at most 40 ms |
| **Server execution timeout** | Limit on a portion of server-side processing if supported | Query execution at most 150 ms |
| **Read/socket timeout** | Limit on I/O wait time per driver semantics | Waiting to read data from socket |
| **Idle timeout** | Limit on inactivity on a connection/stream | Close idle stream after 30 s |
| **Retry budget** | Cap on total retries by count, time, or load | At most two extra tries within deadline |
| **Backoff** | Wait interval between attempts | 50–200 ms with jitter |
| **SLO** | Quality target over a distribution/time window | p99 GET under 300 ms when healthy |

Some APIs expose **max execution time**, **requestTimeout**, **operationTimeout**, **socketTimeout**, or **maxTimeMS**, yet similar names do not mean identical scopes. One API caps only a single I/O phase excluding pool wait; another caps server execution excluding client connection or retries. Pin down **exactly when the clock starts and stops**.

## 3. A deadline is a point in time; a timeout is a duration

A **relative timeout** says "wait up to 200 ms more starting from this phase." An **absolute deadline** says "after instant D, the whole request may no longer spend time trying to finish."

Example:

~~~text
Request arrives at 14:00:00.000
Deadline D = 14:00:00.800

After auth and routing, DB starts at 14:00:00.270
Remaining = 530 ms

If DB starts a retry at 14:00:00.680
Remaining = 120 ms
~~~

When retrying, **never reset the deadline back to a fresh 800 ms**. The remaining budget must shrink monotonically.

\[
B_{\mathrm{remaining}}(t)=\max(0,D-t)
\]

This also prevents a request that sat in a queue for 400 ms from getting a full 800 ms DB budget as if it had just arrived. **The request time budget must travel with the request**, not just with the database call method.

### 3.1. Monotonic clock within one process

In Java, you can measure durations with `System.nanoTime()` because it is designed for elapsed time rather than wall-clock calendar time:

~~~java
long started = System.nanoTime();
long totalBudgetNanos = java.time.Duration
    .ofMillis(800).toNanos();
long deadlineNanos = started + totalBudgetNanos;

// Same process:
long remainingNanos =
    Math.max(0L, deadlineNanos - System.nanoTime());
~~~

This works when the budget is small and nowhere near counter overflow. **Never send raw `System.nanoTime()` from process A to process B**: the monotonic clock origin has no compatible definition across processes or machines. Across service boundaries, pass a **relative remaining duration** computed at send time, or use a deadline protocol with explicit clock/skew rules.

## 4. SLOs and deadlines are not identical

Suppose an API has an SLO:

> 99% of GET Order requests succeed in under 300 ms under healthy conditions.

An SLO over a distribution does not mean every request must be killed at exactly 300 ms. A system might pick a **500 ms deadline** to give tail requests room to finish while still keeping p99 under 300 ms. Conversely, if there is a **hard 300 ms deadline contract** (e.g., the UI abandons requests after that point), the system must avoid or halt work beyond it.

Ask:

- Is p50/p95/p99 measured over **successful requests** or **all attempts including timeouts**?
- Does the client deadline match the API gateway deadline?
- Is the SLO measured when healthy, degraded, or failing over?
- Can the request return `PENDING`/202 instead of waiting for the full workflow?
- Are queue wait, auth, pool wait, serialization, and response transit counted?
- If 99% meet the time bound yet 1% fail, does the success rate still hit the availability target?

**A deadline is an enforcement mechanism**, whereas an SLO is a quality target. Coordinate them rather than pasting one millisecond constant across every layer.

## 5. End-to-end budgets must cover the whole chain

An API request is more than a database query:

~~~mermaid
flowchart LR
    A["Client / Gateway"] --> B["Authentication"]
    B --> C["Application logic"]
    C --> D["Pool / Routing"]
    D --> E["NoSQL read/write"]
    E --> F["Serialize response"]
    F --> G["Network back to client"]
~~~

Hypothetical 900 ms budget example:

| Component | Planned budget |
|---|---:|
| Gateway + routing | 50 ms |
| Authentication/validation | 70 ms |
| Application processing | 60 ms |
| DB phase (including attempts + backoff) | 500 ms |
| Serialization + response | 70 ms |
| Buffer for jitter/uncertainty | 150 ms |
| **Total** | **900 ms** |

This is an **illustrative allocation**, not a requirement that stages run sequentially. Some requests issue multiple DB calls or call other services; reallocate budgets according to the dependency graph and critical path.

A simple rule: if only 180 ms remain before the deadline, **do not grant the DB 500 ms just because the default DB config says 500 ms**.

## 6. Propagating deadlines across microservices

Suppose the call path is:

~~~text
Client (deadline 1000 ms)
  -> API Gateway
     -> Order Service
        -> Inventory Service
           -> NoSQL DB
~~~

If each hop sets its own fresh 1000 ms timeout upon receiving the request, total duration keeps stretching. A call to Inventory might start with only 180 ms left in the client's budget yet run for another 1000 ms.

The right approach is to **propagate the remaining budget**:

~~~text
T0: Client budget 1000 ms
T1: Gateway starts processing, remaining ~900 ms
T2: Order Service receives, remaining ~760 ms
T3: Inventory Service receives, remaining ~410 ms
T4: DB call starts, remaining ~320 ms
~~~

Each child operation obeys:

\[
D_{\mathrm{child}}\leq D_{\mathrm{parent}}.
\]

Equivalently, a child budget must not exceed the parent's remaining budget minus network/response reserves. A child may enforce a shorter deadline to protect its own resources; **it must never use a longer one simply because of an SDK default timeout**.

### 6.1. Absolute deadlines over the network and clock skew

Some protocols pass a UTC timestamp deadline; others pass a relative timeout and decrement it at each hop. Absolute UTC timestamps are easy to log and compare, yet clock skew between machines can unexpectedly inflate or shrink budgets. Relative durations avoid shared clock origins, but require subtracting elapsed time at each hop plus network transit.

Follow standard HTTP/gRPC/framework mechanisms where available; do not invent a custom header and assume it is immune to clock skew or forged values. For untrusted callers, **clamp budgets** to server-allowed limits rather than letting a client pass a 24-hour deadline and tie up resources indefinitely.

## 7. Single-call deadlines vs. long-running workflow deadlines

Distinguish this key point: **an HTTP request** can finish early while the **business intent** legitimately continues.

Order API example:

~~~text
POST /orders
  validate + persist intent in 200 ms
  -> return 202 PENDING
  background process:
      hold stock
      authorize payment
      confirm / reject
  GET /orders/{id} returns durable state
~~~

Here:

- The HTTP request has a short deadline to protect UX and request-thread resources.
- The workflow has a **different business expiration/deadline**, e.g., holding stock for at most 5 minutes.
- Background steps still need per-operation deadlines, leases, and budgeted retries.
- If the client times out, the workflow does not automatically cancel once the intent is committed.

Never use an 800 ms request deadline to conclude "an Order still PENDING after 800 ms must roll back" if the business contract allows asynchronous processing. Conversely, if the API promises to return success only after commit, it cannot return "success" merely for enqueuing a command before required state is recorded.

## 8. Hierarchical deadlines: parent–child budgets

A multi-step request should have a budget tree:

~~~text
Checkout deadline: 1200 ms
├── Auth + validation: 150 ms
├── Inventory reservation sub-budget: 420 ms
│   ├── Pool wait: 40 ms
│   ├── Attempt #1: up to 200 ms
│   ├── Backoff: up to 40 ms
│   └── Attempt #2: remaining only
├── Order transaction sub-budget: 350 ms
└── Response + safety buffer: 280 ms
~~~

Every branch **inherits the parent's cap** and draws from a finite budget. If Auth takes 200 ms instead of 150 ms, the DB step cannot pretend its full "reserved" 420 ms is still intact. Dynamic budgeting from remaining time handles this cleanly.

Sub-budgets do not have to be rigid partitions; a flexible design can let one step use slack saved by a faster step. Still, protect the **final deadline** and reserve time for cleanup/response.

## 9. What is a per-attempt timeout for if a deadline already exists?

An overall deadline **does not replace** per-attempt timeouts. If a request still has 2 seconds left while one DB attempt hangs indefinitely on a socket, you need a per-attempt timeout to detect and escape a slow dependency and try another path.

Per-attempt timeouts also help:

- Detect a single node's failure faster than the request-wide deadline.
- Switch endpoints/replicas or retry when the protocol permits.
- Avoid holding connections/pool slots too long.
- Isolate the tail latency of a single attempt.
- Bound backend work and protect shared resources.

However, the attempt timeout must be **capped by the remaining budget**. A guiding formula:

\[
t_{\mathrm{attempt},i}=
\min(t_{\mathrm{configured}},\ B_{\mathrm{remaining}}-r)
\]

where `r` is the reserve for cleanup/response. If the result is non-positive, do not start a new attempt.

### 9.1. Timeouts do not automatically cover one another

A DB driver may have:
- Connection-pool acquisition timeout.
- TCP/TLS handshake timeout.
- Server/coordinator selection timeout.
- Socket read/write timeout.
- Server-side query execution timeout.
- Total operation timeout, if supported by the SDK.
- Transaction lifetime/commit deadline.

Setting a 200 ms **socket read** timeout does not necessarily cap the whole call at 200 ms if multiple network I/Os, pool waits, or retries occur. Enforce an explicit end-to-end guard/cancellation and check your exact API semantics.

## 10. Retries are not free: each attempt adds load

When a DB is already slow, retries from 1,000 clients can turn into 2,000–3,000 DB requests, causing **retry amplification** right on the overloaded resource.

A simple model:

\[
\text{Attempt amplification} =
\frac{\text{total attempts}}{\text{business requests}}.
\]

If 1,000 business requests generate 2,500 DB attempts, amplification is 2.5. That does not even count sub-queries when an attempt fans out to multiple partitions or replicas.

Retries help for brief, independent glitches, but when the fault is a **hot partition or overloaded coordinator**, retrying lengthens queues, worsens p99, and triggers more timeouts. Deadlines and budgets help break that feedback loop.

## 11. Retry budgets must be bounded by remaining time

A sound policy is more than `maxRetries=2`. It must evaluate together:

1. **Maximum attempts**.
2. **Remaining request deadline**.
3. **Backoff + jitter duration**.
4. **Whether the error is genuinely retryable**.
5. **Whether the write is idempotent / supports outcome lookup**.
6. **Whether a retry has enough time left to succeed**.
7. **Service-wide retry load limits**.
8. **Whether the parent was already cancelled**.

Example:

~~~text
Deadline remaining: 90 ms
Computed backoff:   70 ms
Required reserve:   30 ms for response/cleanup

90 - 70 - 30 = -10 ms
=> Do not retry even if maxAttempts is not exhausted.
~~~

If 500 ms remain yet the dependency is experiencing sustained overload and the circuit breaker is open, there is no reason to fire more requests just because time budget remains. **Remaining budget is a necessary condition, not an unconditional license to retry.**

## 12. Backoff with jitter must still fit inside the deadline

Exponential backoff typically follows:

\[
b_i=\min(b_{\max},\ b_0\,2^{i-1})
\]

with jitter picking the wait from an appropriate distribution (e.g., random within a range). Jitter prevents many clients from retrying **at the exact same instant**.

Pseudocode pattern:

~~~text
for attempt = 1 .. maxAttempts:
    remaining = deadline - monotonicNow()
    if remaining <= responseReserve:
        return DEADLINE_EXCEEDED

    timeout = min(perAttemptCap, remaining - responseReserve)
    outcome = tryDatabase(timeout)

    if outcome.success:
        return outcome

    if outcome.isBusinessRejection:
        return outcome

    if not outcome.retryable:
        return outcome

    sleepCandidate = randomJitter(backoffFor(attempt))
    if sleepCandidate + minUsefulAttemptBudget
       + responseReserve >= deadline - monotonicNow():
        return DEADLINE_EXCEEDED_OR_ORIGINAL_ERROR

    sleepWithCancellation(sleepCandidate)
~~~

This is **pseudocode** illustrating policy. Production code must distinguish deadline errors from operation errors, never disguise an `UNKNOWN` write outcome as "not written," avoid non-cancellable sleeps, and avoid retrying outside the driver's contract.

## 13. Classify errors before deciding to retry

Not every database error is "transient" or safe to retry:

| Scenario | Direct retry? | Reason |
|---|---|---|
| Read query timed out, no side effects | Possibly, if deadline remains and another source helps | Re-reading is generally safer than writing |
| Connection error before sending request | Possibly per driver contract | Must pinpoint the exact failure phase |
| Confirmed write conflict / transaction abort | May retry transaction if callback has no external side effects | Keep the same business intent |
| Conditional check failed (out of stock) | Do not retry blindly | Business rejection |
| Duplicate idempotency key | Read recorded outcome | Do not create a new effect |
| Write timeout after sending | **Commit outcome unknown** | Outcome lookup / commit protocol |
| Authentication/permission error | Usually no | Retrying same credentials will not fix it |
| Throttling / rate limit | Allowed with backoff within deadline | Immediate retry worsens overload |
| Partition lacks quorum | Usually fail fast or follow explicit policy | Rapid retries will not heal a partition |
| Socket reset while write executing | Potentially `UNKNOWN` | Reset does not prove rollback |
| Operation cancelled | Check cancellation scope | Cannot assume side effects rolled back |

**Retry decisions follow semantics**, not merely HTTP status codes or broad exception classes. With real databases/drivers, consult retryable reads/writes and transient transaction labels. Never catch `Exception` and re-run the entire handler.

## 14. The deadline can expire after the database already committed

A timeline:

~~~text
T=000 ms: Client sends CreateReservation(id=R42)
T=550 ms: Database commits successfully
T=580 ms: DB response reaches API
T=600 ms: API prepares response
T=610 ms: Client connection hits deadline
T=700 ms: Client retries from another device
~~~

If the API treats client timeout as "not written," the retry can create a second Reservation or deduct inventory again. **A deadline bounds observation/resource consumption, not a rollback guarantee.**

You need:

- A **business intent ID** durable across retries.
- Unique/conditional create or an outcome ledger preventing duplicate effects.
- Outcome lookup by ID when a response is lost.
- `UNKNOWN`/`PENDING_RECONCILIATION` state when unverified.
- Appropriate driver transaction/commit protocols.

Two distinct goals:

1. **Timeliness:** Stop wasteful work past the deadline when safe to cancel.
2. **Correctness:** Never apply duplicate effects or lie about commits occurring near the deadline.

## 15. NoSQL example: reserving inventory with safe retries

An API reserving 2 units of `SKU-A` must protect:

- **Capacity invariant:** `available>=quantity` enforced inside an atomic update.
- **Intent idempotency:** `reservationId=R42` creates at most one hold.

Model inside a suitable transaction:

~~~text
BEGIN DATABASE TRANSACTION
  Find Intent(R42)
  If existing:
      compare fingerprint
      return stored outcome
  Else:
      Insert Intent(R42, fingerprint) IF ABSENT
      Conditional decrease Stock where available >= quantity
      If matched:
          Create Reservation(R42, HELD)
          Store Intent outcome=HELD
      Else:
          Store Intent outcome=REJECTED
COMMIT
~~~

If a timeout occurs after the first attempt, the client retries with **the same `R42` and same payload**. The server returns the existing outcome instead of deducting stock again.

### 15.1. Retrying `$inc` alone is not enough

~~~javascript
db.stockPools.updateOne(
  { _id: "SKU-A", available: { $gte: 2 } },
  { $inc: { available: -2, held: 2 } }
);
~~~

This statement prevents negative stock on each atomic update, yet if the response is lost and enough stock remains, a retry will subtract another 2. To be safe, **place the intent marker and the effect inside the same consistency boundary** or an equivalent recovery workflow. A 600 ms timeout does not make a decrement idempotent.

## 16. Cancellation: stopping the wait does not always cancel the commit

When the deadline expires, the application can:

- Stop waiting for the dependency's response.
- Cancel the future/stream or context.
- Ask the driver to send a cancel signal.
- Close the connection or release the pool slot.
- Avoid starting new attempts.
- Free application resources if safely cancelled.

Yet phases behave differently:

~~~text
Before request sent:
  Can prevent the operation from starting.

During server execution:
  Server may honor cancel or have partially processed.

During commit:
  Commit decision may be durable before cancel arrives.

After commit, before ACK:
  Cancellation cannot roll back a completed commit.
~~~

**Never equate `future.cancel()` or an HTTP disconnect with a transaction rollback.** If side effects are possible, read authoritative state or use idempotent retries.

### 16.1. Cleanup responsibilities

An exceeded deadline should not leave behind:

- Checked-out connections never released.
- Unclosed/unaborted transactions or sessions per contract.
- Background tasks with no owner tracking outcomes.
- Uncancellable retry timers.
- Long-running queries continuing after callers are gone.
- Stuck reservations without expiration or reconciliation.

Cleanup also needs bounded time. Still, never discard durable intents/outcomes when needed for business correctness. A workflow may continue in the background **only if** it has durable ownership/state and its own deadline—never turn a cancelled HTTP request into an unbounded background worker.

## 17. Client and server timeouts do not synchronize automatically

A request can be cut off at multiple layers:

~~~text
Browser timeout:                1000 ms
API Gateway timeout:             900 ms
Application deadline:            850 ms
DB driver per-attempt timeout:   700 ms
DB server execution timeout:     600 ms
~~~

These numbers do not coordinate themselves: the Gateway may drop the connection without notifying the app; the driver may retry internally under a single call; server query limits ignore pool wait and routing.

Principles:

1. Understand **the exact scope of each timeout**.
2. Propagate remaining budgets and clamp internal limits to them.
3. Size pool-acquire and connect timeouts appropriately for the sub-budget.
4. Enable real API cancellation/interrupts where supported.
5. Measure start and end timestamps at every layer.
6. Prevent driver auto-retries from exceeding the parent deadline.
7. Never start a new transaction when the deadline is nearly exhausted.

There is no universal "DB timeout is always 90% of gateway timeout" rule. Account for call paths, operation types, and response reserves.

## 18. Java: deadline helper using a monotonic clock

A Java deadline class for **intra-process** tracking:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class RequestDeadline {
    private final long deadlineNanos;

    private RequestDeadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static RequestDeadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        return new RequestDeadline(
            System.nanoTime() + budget.toNanos()
        );
    }

    public long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    public Duration remaining() {
        return Duration.ofNanos(remainingNanos());
    }

    public boolean expired() {
        return remainingNanos() == 0L;
    }

    public Duration attemptLimit(
            Duration configured, Duration responseReserve
    ) throws TimeoutException {
        long usable = remainingNanos() - responseReserve.toNanos();
        if (usable <= 0L) {
            throw new TimeoutException("Request deadline exhausted");
        }
        long capped = Math.min(configured.toNanos(), usable);
        if (capped <= 0L) {
            throw new TimeoutException("No budget for next attempt");
        }
        return Duration.ofNanos(capped);
    }
}
~~~

**Limitations:** assumes budgets are small enough not to overflow `nanoTime + budget` or `Duration.toNanos()`, and only works within **a single process**. Production library code should guard against overflow or use framework deadline primitives.

`attemptLimit()` only **computes a `Duration`**. The caller must pass it into a driver that enforces real timeouts or pair it with app-level cancellation/guards. A blocking DB method without timeout support will not magically stop just because you computed a deadline.

## 19. Java: retry bounded by parent deadline

A skeleton separating policy from a specific driver:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeoutException;

public final class BoundedRetry {
    @FunctionalInterface
    public interface DbAttempt<T> {
        T run(Duration attemptTimeout) throws Exception;
    }

    public static final class RetryableDbException
            extends Exception {
        public RetryableDbException(String message) {
            super(message);
        }
    }

    public static <T> T execute(
            RequestDeadline deadline,
            int maxAttempts,
            Duration attemptCap,
            Duration responseReserve,
            DbAttempt<T> operation
    ) throws Exception {
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            Duration perTry = deadline.attemptLimit(
                attemptCap, responseReserve
            );
            try {
                return operation.run(perTry);
            } catch (RetryableDbException error) {
                if (attempt == maxAttempts) {
                    throw error;
                }

                // Illustrative jitter only.
                long maxSleepMs = Math.min(200L, 25L * attempt);
                long sleepMs = ThreadLocalRandom.current()
                    .nextLong(maxSleepMs + 1L);

                long requiredNanos =
                    Duration.ofMillis(sleepMs).toNanos()
                    + responseReserve.toNanos()
                    + Duration.ofMillis(20).toNanos();

                if (deadline.remainingNanos() <= requiredNanos) {
                    throw new TimeoutException(
                        "Not enough budget to retry"
                    );
                }

                // Production: cancellation-aware delay is usually
                // better than Thread.sleep on a request thread.
                Thread.sleep(sleepMs);
            }
        }
        throw new AssertionError("Unreachable");
    }
}
~~~

**Skeleton code:** the `operation.run(perTry)` callback must enforce timeouts, interrupts, and cleanup inside the driver. If the driver retries on its own, actual attempts can exceed `maxAttempts`. Designate **one primary retry owner** or coordinate policies explicitly across every layer.

This skeleton only retries `RetryableDbException`. Never unconditionally wrap an `UNKNOWN`-outcome write timeout as a retryable exception and replay it; determine the outcome or rely on business idempotency.

## 20. Java HTTP client: timeouts to downstream services

JDK `HttpClient` supports setting both connect and request timeouts:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(100))
    .build();

Duration remaining = deadline.attemptLimit(
    Duration.ofMillis(300),
    Duration.ofMillis(50)
);

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://inventory.example/api/holds/R42"))
    .timeout(remaining)
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

This illustrates **deriving timeouts from the parent deadline**, not a real endpoint. `HttpRequest.timeout` bounds one call per JDK semantics; Inventory Service must still propagate the remaining deadline to its NoSQL layer. In reactive/async code, context-based cancellation generally beats blocking a request thread. Virtual threads do not reduce DB operations or the need to enforce deadlines.

## 21. Queue deadlines vs. message lifetimes

A message sits in a queue for 30 seconds before a worker picks it up. If the business deadline is "send notification before 10:05," the worker must not receive a fresh 5-minute budget just because it started processing now.

~~~json
{
  "eventId": "evt-1001",
  "operation": "SEND_CONFIRMATION",
  "createdAt": "2026-11-14T10:00:00Z",
  "expiresAt": "2026-11-14T10:05:00Z",
  "attempt": 1
}
~~~

Ask: on expiration, drop or mark `EXPIRED`; must financial events still be processed even if late; does queue lag count toward the business SLO; could dead-letter replay reactivate an old intent; is the consumer idempotent?

**Queue retention, HTTP deadlines, message processing deadlines, and business expiry are four distinct concepts.** A committed event must not vanish from reconciliation obligations merely because an HTTP client timed out.

## 22. Multi-layer retries can explode

~~~text
Gateway: up to 3 attempts
  Order Service: up to 3 attempts
    Inventory Client: up to 3 attempts
      DB Driver: up to 3 attempts
~~~

In the worst case, this can generate:

\[
3\times3\times3\times3=81
\]

DB attempts for one business request if every layer exhausts its attempts. This is a **warning model**, not every driver's exact behavior.

You need:

- One primary retry owner per error class.
- Capped or disabled automatic retries at other layers.
- Parent deadline propagation through the whole chain.
- Metrics for `attempts per business intent` and `total downstream calls`.
- Retry token budgets to curb storms.
- Stable business IDs / idempotency keys.
- Backoff with jitter, never synchronized retries.

**Evaluate max attempts end-to-end**, not within a single SDK.

## 23. Deadline-aware hedged reads: faster, yet higher load

If replica A is slow, you can send the same read to B and take whichever valid response arrives first:

~~~text
T=0      Read replica A
T=40ms   A hasn't answered, hedge to B
T=65ms   B returns a valid result
T=70ms   Cancel/ignore A if still running
~~~

Notes:

- Do not hedge when the parent deadline is nearly gone.
- Cap the number of hedges and extra traffic.
- **The faster response may be stale**; check consistency/version.
- Cancelling A does not necessarily halt server work.
- Never hedge non-idempotent writes to two independent owners.
- When all replicas are overloaded, hedging worsens p99.

Hedging is a tail-latency optimization **only after semantics, deadlines, and load are protected**.

## 24. Connection-pool waits also consume the deadline

A common bug: a 200 ms DB query timeout paired with an unbounded pool wait.

~~~text
T=0       Request enters handler
T=850ms   Acquires DB connection
T=1050ms  DB query times out
~~~

With a 700 ms API deadline, the request was already late **before the DB query even started**.

You need:

- Pool-acquire timeout capped by remaining budget.
- Metrics for queue wait, pool utilization, and rejection rate.
- Never hold a connection during backoff sleep.
- Release sessions in `finally` or lifecycle hooks.
- Bounded concurrency/admission control in front of the pool.
- Cancel pool waiting if the parent is cancelled.

A larger pool does not fix a hot partition; it may just let more requests contend on the same key and increase conflicts.

## 25. MongoDB: operation timeouts, server selection, and query execution

In MongoDB, a request can spend time across multiple phases:

~~~text
Application deadline
  -> Select server matching read preference/topology
  -> Wait on connection pool
  -> TCP/TLS/network
  -> Send command
  -> MongoDB execution
  -> Receive response
  -> Driver retry or transaction commit logic
~~~

Configuration/mechanism groups to distinguish:

| Setting / operation | What to verify |
|---|---|
| Server selection timeout | How long does the driver wait to find a suitable primary/secondary? |
| Connect timeout | How long can establishing a connection take? |
| Socket timeout | How is a single network I/O or socket wait bounded? |
| Pool checkout wait | How long can waiting for a connection take? |
| Server-side max execution | Which commands enforce execution limits, including `maxTimeMS` where supported? |
| Client-side operation timeout | Does your driver/version support a total operation timeout, and which phases does it cover? |
| Transaction lifetime | How long can a transaction/session remain open? |
| Retryable reads/writes | Which commands/errors does the driver retry, and is elapsed time deducted properly? |

Do not treat a query's `maxTimeMS` as "the timeout for the entire HTTP request." It excludes authentication, Java code before/after the query, gateway waits, and other calls. Even when a command reports a server timeout, the application must still handle cleanup and retry rules per contract.

### 25.1. Example query with a server-side limit

`mongosh` example:

~~~javascript
db.orders.find(
  { customerId: "u42", status: "CONFIRMED" }
)
  .sort({ createdAt: -1 })
  .limit(50)
  .maxTimeMS(200);
~~~

`maxTimeMS(200)` is a **server-side execution limit per command semantics**, not a bound on all work since the HTTP request arrived. If only 80 ms remain on the request, the application must pick a shorter timeout or skip starting the query.

With modern MongoDB drivers, read the exact docs for **client-side operation timeout** (if supported by your version) and transaction helpers; do not copy settings from another driver and assume equivalence.

### 25.2. Retryable writes and unknown commits

MongoDB provides retryable writes and transaction error handling within supported scopes. However, an endpoint that "Reserves inventory and sends email" does not become idempotent merely because one write is retried per protocol by the driver.

A timeout during commit can produce an **unknown transaction commit result**. Applications should use supported protocol/driver helpers to determine outcomes, keep business IDs stable, and avoid replaying external side effects inside transaction callbacks.

## 26. DynamoDB: API call timeout vs. attempt timeout

In the AWS SDK for Java 2.x, there is an **API call timeout** covering an entire SDK API call and an **API call attempt timeout** covering a single attempt; the SDK's retry policy impacts total duration. Check exact configuration names and inheritance rules in your SDK version.

Conceptual example:

~~~text
HTTP request deadline = 800 ms
Remaining before DynamoDB = 500 ms

SDK API call total budget <= 450 ms
Per-attempt budget <= 180 ms
Retry attempts only if:
  retryable error
  remaining budget sufficient
  business operation safe
  global retry capacity allows
~~~

If an AWS SDK call has an `apiCallTimeout` of 450 ms, that **only bounds that SDK call**, excluding time already spent at the gateway, in validation, or in other database calls. A service making two sequential DynamoDB calls must still split the parent remaining budget across both.

DynamoDB involves throttling, provisioned/on-demand capacity, partition hot spots, conditional writes, and transactional APIs. When throttled:

- Backoff/jitter avoids flooding, but will not cure a hot partition key.
- High retry counts can push requests past their deadlines.
- Conditional failures due to insufficient stock should usually **not** be retried blindly.
- Retries/timeouts on `TransactWriteItems` or conditional writes must honor their idempotency and client-token contracts.
- An API call timeout does not tell the client whether the write committed or not.

### 26.1. Choosing per-attempt deadlines

~~~java
// Pseudocode mapped to actual builders depending on SDK version:
remaining = requestDeadline.remaining();
totalSdkBudget = min(remaining - responseReserve, configuredTotalCap);
attemptSdkBudget = min(configuredAttemptCap, totalSdkBudget);

// Configure SDK API call timeout and attempt timeout at
// call site or client per SDK version capabilities.
// Driver retries must not exceed totalSdkBudget.
~~~

This is **pseudocode**, not a complete AWS SDK Java call. Client-level retry settings may differ from per-request overrides; if dynamic per-request timeouts cannot be passed, choose an appropriate client/context architecture and keep a top-level cancellation guard.

## 27. Cassandra/ScyllaDB: coordinator and driver timeouts

In Cassandra/ScyllaDB, a request touches a coordinator and multiple replicas depending on consistency level. Timeouts occur when:

- The client cannot find an appropriate node/coordinator.
- Connection pooling/reconnection is slow.
- The coordinator waits too long for enough replica responses.
- A node experiences GC pauses, compaction, or disk pressure.
- A hot partition creates queuing or read/write contention.
- LWT/conditional operations require extra coordination rounds.
- Speculative execution or driver retries generate extra attempts.

Key distinctions:

| Timeout | Perspective |
|---|---|
| Driver request timeout | When does the client stop waiting for the operation? |
| Server-side read/write timeout | Coordinator failed to meet the condition within its window |
| Connection timeout | Unable to establish/maintain transport |
| LWT/serial operation timeout | Timed out inside conditional consensus protocol |
| Parent HTTP deadline | Entire journey from request to response |

A read timeout at a given consistency level differs from a write timeout. On a write timeout, **some replicas may already have received and applied the data**, leaving the outcome uncertain to the caller.

Do not assume retrying on another coordinator is safe for all writes if the statement is not idempotent. CQL includes counter updates, batches, and LWTs with distinct semantics; tag idempotency policies per statement and check whether **driver speculative execution** fires concurrent requests.

### 27.1. Example partition-scoped CQL query

~~~sql
SELECT occurred_at, event_id, payload
FROM events_by_device
WHERE device_id = 'device-42'
  AND bucket_day = '2026-11-14'
LIMIT 100;
~~~

This illustrates query shape; whether the partition key suffices depends on your schema. If a query hits a hot partition, raising timeouts only lengthens queues; measure coordinator waits, partition skew, read repairs, tombstones, and throttling. A tighter total timeout will not fix a data model issue, yet it avoids wasting resources on calls already past the user's deadline.

## 28. Redis: command timeouts, pool waits, and long-running scripts

Redis operations on single keys are usually brief, yet applications can still stall due to:

- Network RTT or connection pool saturation.
- Redis server event loop busy running a long operation or script.
- Very large keys or high-complexity commands.
- Replication/failover forcing client reconnects.
- Synchronized retries after timeouts.
- Pipelined streams with many commands and response backpressure.

Conceptual example:

~~~text
API deadline: 500 ms
Connection pool wait cap: 30 ms
Command timeout cap: 100 ms
Optional retry: 1 attempt if read-only and remaining allows
Remaining after command: used for response/cleanup
~~~

Never equate an atomic Redis command with arbitrary retry safety after a timeout. With `INCR`, the server may have incremented the counter before losing the response; resending `INCR` increments it again. For flows needing exactly-once business effects, use a stable intent/event ID with atomic deduplication within an appropriate scope, or move authority to a datastore with stronger durability contracts.

### 28.1. Atomic scripts do not mean instant cancellation

A server-side Lua script or function has its own execution semantics and limits. A client timeout or disconnect **does not guarantee** the script is rolled back. Never write long scripts simply because the client timeout is 200 ms; bound operation complexity and batch appropriately.

## 29. Timeouts and consistency levels are two interacting axes

A read requiring stronger consistency may need to wait on multiple replicas or a leader. Example (hypothetical model):

~~~text
Local replica read without waiting:
  p50=8 ms, p99=60 ms, may be stale

Read requiring authoritative confirmation:
  p50=35 ms, p99=180 ms, stronger freshness per protocol
~~~

If the total read deadline is 100 ms:

- The stronger-consistency read may **miss the request's p99**.
- Falling back to a stale read may violate business requirements.
- Retrying the same operation on another replica will not conjure fresh data if the cluster is waiting on quorum.
- Make an explicit choice: **fail closed**, `PENDING`, explicitly labeled stale cache, or extend the deadline.
- When a business invariant like "issuing the last ticket" demands strong consistency, never weaken consistency just to dodge timeouts.

A timeout decision must weigh **consistency level, read/write concerns, topology, and failure modes**, not merely average RTT.

## 30. Tail latency: per-attempt p99 is not request p99

Suppose per-attempt latency looks healthy, yet 2% of attempts time out and retry. Logical request latency develops "tiers":

~~~text
Requests finishing on attempt 1: 40–100 ms
Requests needing attempt 2:      200–400 ms
Requests needing attempt 3:      500–800 ms
Requests exhausting deadline:    800 ms or error
~~~

Even when most requests finish fast, **overall request p99** can be dominated by retries. You cannot derive request p99 from per-attempt p99 without knowing retry rates, latency distributions, correlation across attempts, and backoff.

### 30.1. Do not measure only successful attempts' latency

If 99 requests succeed in 30 ms while 1 request times out after 800 ms, a dashboard tracking only successful DB calls can report p99 ≈ 30 ms and hide the user who waited 800 ms.

Track these distributions:

- End-to-end latency for **all requests**, split by success/failure/deadline.
- DB attempt latency, split by success/timeout.
- Retry counts and attempts per business intent.
- Remaining time when each attempt starts.
- Pool wait and queue wait.
- Caller-cancelled-but-backend-still-running work.
- Commit-unknown duration and reconciliation age.

**User-facing SLOs** must include requests that did not get a successful answer, not just successful DB operations.

## 31. Little's Law: deadlines directly drive in-flight concurrency

For a stable system under appropriate assumptions:

\[
L=\lambda W
\]

where `L` is average in-flight requests in the system, `λ` is average arrival/completion throughput, and `W` is time spent in the system.

**Hypothetical** example: 500 requests/s, each staying in the service 100 ms on average:

\[
L=500\times0.1=50.
\]

If retries and waits push service residency to 800 ms while throughput stays at 500/s:

\[
L=500\times0.8=400.
\]

Average in-flight count jumps from 50 to 400 in the model, increasing pressure on pools, RAM, queues, and downstreams.

**Do not equate `L` with DB connection count**: requests can wait in queues or burn CPU without holding a connection. Under saturation, throughput can drop, invalidating constant-`λ` assumptions. Little's Law is an observational/estimation tool, not a measurement of held locks.

### 31.1. Why long timeouts can fuel overload loops

~~~text
Slow DB
  -> longer request lifetimes
  -> more in-flight requests and pool waits
  -> client deadlines exceeded
  -> more retries
  -> DB gets even slower
~~~

Enforcing end-to-end deadlines, admission control, and retry budgets keeps already-futile requests out of queues. Conversely, setting deadlines too aggressively can cause **false timeouts** when the DB is healthy with legitimate tail latency—choose thresholds from data.

## 32. Circuit breakers, admission control, and load shedding

When a dependency is overloaded or lacks quorum, retrying every 50 ms helps nothing. An architecture can combine:

~~~mermaid
flowchart TD
    A["Incoming business requests"] --> B["Admission / rate limit"]
    B --> C{"Capacity and deadline left?"}
    C -->|No| D["Reject fast / pending contract"]
    C -->|Yes| E["Bounded queue and DB attempt"]
    E --> F{"Result?"}
    F -->|Success| G["Return result"]
    F -->|Business rejection| H["Return business result"]
    F -->|Retryable technical| I{"Budget and breaker allow?"}
    I -->|Yes| J["Bounded backoff+jitter"]
    J --> E
    I -->|No| K["Stop, timeout / reconcile"]
~~~

Mechanisms:

- **Admission control:** gate incoming requests before they consume pools/DB resources.
- **Bounded queues:** prevent queues from growing without bound.
- **Circuit breakers:** when a dependency fails persistently, fail fast on calls unlikely to succeed.
- **Load shedding:** drop/defer requests by service priority.
- **Backpressure:** signal overload downstream so upstream slows down.
- **Retry token budgets:** allow only a bounded fraction of retries to preserve capacity for fresh requests.
- **Per-key concurrency limits:** curb writes contending on the same hot key.
- **Deadline propagation:** expired requests receive no new attempts.

**Failing fast must honor the business contract.** A read API can return 503 quickly, whereas a financial operation with an `UNKNOWN` outcome must return a reconcilable state rather than falsely declaring confirmed failure.

## 33. Dashboards should track request deadlines and attempt timeouts separately

A dashboard showing only `database_timeout_count` does not tell you whether users actually breached their deadlines. Measure every layer:

| Group | Metric | Meaning |
|---|---|---|
| End-to-end | HTTP p50/p95/p99, success/error/deadline | How long did users wait? |
| Deadline | Deadline exceeded count, remaining budget | Are calls starting too late? |
| Attempts | Attempts per intent and retry amplification | Is there a retry storm? |
| Attempt timeout | Timeout rate by DB operation/replica | Which dependency is slow? |
| Queueing | Wait times in app and DB pools | Bottleneck before DB execution? |
| Backoff | Total backoff wait per request | How long are retries sleeping? |
| Server processing | Query execution latency and scanned items | How much real DB work occurred? |
| Concurrency | In-flight requests, pool utilization, max queue | Overload or excess capacity? |
| Dependency | Retryable error types, throttling, connection resets | Are errors classified properly? |
| Correctness | Unknown commit outcomes, duplicate effects, pending intents | Is business correctness preserved on timeout? |
| Cancellation | Cancel attempts, successful cancels, orphan work | Is wasted work running past deadline? |
| Reliability | Circuit breaker opens, admission rejects | Is fail-fast triggering on time? |

Never lump **client deadline exceeded** and **server operation timeout** into a single chart. A DB call might finish in 50 ms after waiting 700 ms in a queue and missing the deadline; conversely, a 100 ms DB timeout followed by a fast retry might still meet a 500 ms deadline.

### 33.1. Distinguish attempt retry rates from request failure rates

Example:

~~~text
Business requests:      1,000
Total DB attempts:      1,300
DB attempt timeouts:      180
Business requests failed:  20
~~~

Attempt timeout rate = 180/1300 ≈ 13.8%, while business failure rate = 20/1000 = 2%. When retries work well, many DB timeouts stay hidden from users—yet they still consume capacity and inflate p99. Track **both rates**.

## 34. Tracing: showing where time was spent

A hypothetical trace:

~~~text
traceId=tr-1001, reservationId=R42
Parent deadline: 800 ms

  Gateway and routing            35 ms
  Auth and validation            50 ms
  Inventory pool wait            90 ms
  DB attempt #1                 180 ms -> timeout
  Retry backoff                  45 ms
  DB attempt #2                 160 ms -> success
  Commit result handling         40 ms
  Serialization + network        30 ms

Total logical request:          630 ms
Remaining at response:         170 ms
~~~

Numbers are illustrative and assume sequential steps for simple addition. In real systems, spans overlap and total duration follows the actual critical path.

Child spans should include safe metadata:

~~~text
db.system = "mongodb"  (or db platform)
db.operation = "FindOrder"
retry.attempt = 2
retry.reason = "transient_timeout"
retry.remaining_budget_ms = 320
db.pool_wait_ms = 15
db.attempt_timeout_ms = 200
caller.deadline_ms = 800
commit.outcome = "known_success"
~~~

Never log plaintext credentials, payment details, or sensitive payloads. For high-cardinality business IDs, apply sampling and cardinality limits in metrics; use traces/logs appropriately to investigate individual intents.

### 34.1. Traces for timeouts after client disconnect

If the client disconnects at T=800 ms while the DB operation runs until T=2,000 ms, tracing should clarify:

- How long did the call remain active after parent cancellation?
- Did the driver/connector receive the cancel signal?
- Were connections or transactions held during that time?
- Did a commit occur?
- Which business ID tracks verification of the side effect?
- Was work durably handed off to a background worker?

Never conclude "the database took 2 seconds" when 1.5 seconds was actually queue wait or an unpropagated timeout.

## 35. Defining responses when the deadline expires

An API can return:

| Status | When appropriate | Notes |
|---|---|---|
| Success with result | Proof exists the operation finished before processing deadline | Do not fake success if only accepted |
| Business rejection | Operation validly rejected (out of stock / unauthorized) | Do not retry indefinitely |
| Deadline exceeded / timeout | Time budget exhausted | Do not assume commit did not occur |
| Accepted/`PENDING` | Durable intent recorded and workflow continues per contract | Needs status endpoint/notifications |
| `UNKNOWN`/`RECONCILING` | Side effect may have committed, unconfirmed | Needs outcome lookup |
| Service unavailable / overloaded | Dependency lacks quorum/capacity | May guide bounded retry with same ID |
| Partial result | Read allowed to return incomplete/stale with labels | Not applicable to all operations |

HTTP status codes are an API design choice. For instance, `202 Accepted` fits when the intent is durably persisted with follow-on processing; `503` fits when the service cannot take more work. No single rigid mapping fits every system. What matters most is that **callers know how to retry, which ID to reuse, and when a result is final**.

### 35.1. When callers send an unrealistically short deadline

If a client sends a 50 ms deadline while the API needs at least 100 ms to check authorization and persist a durable intent, the server can reject early rather than starting a write unlikely to finish in time. **Failing fast** protects correctness and resources better than starting a write and dropping the connection mid-commit.

Conversely, if a transaction commit succeeded fast right as the client connection expired, never roll back a completed business result just because the response path was slow.

## 36. Policy templates by operation type

| Operation | Total deadline | Per-attempt cap | Retry policy | On timeout |
|---|---|---|---|---|
| GET catalog cache | Short | Short | One fallback/retry if time remains | Stale cache allowed if contract permits |
| GET Order by ID | Medium | Shorter than parent | Retry read if consistency matches | Return error/pending, never guess |
| Multi-partition search | Fan-out budget | Cap each subquery | Retry subset if room remains | Partial if API supports, else fail |
| Conditional reserve | Tight for UX | Sufficient for valid commit | Driver + business ID only | Look up outcome, never re-deduct unconditionally |
| Multi-doc transaction | Allocate room for commit/rollback | Consider TX helper | Retry transient abort per contract | Unknown commit handling |
| Analytics batch | May be long and async | Cap per batch/chunk | Checkpoint/resume | Track in job state |
| Payment provider | Per provider contract | Cap provider call | Stable `paymentAttemptId` | Query/reconcile outcome |

This table is a **design starting template**, not concrete timeout numbers. The same NoSQL database can serve operations with vastly different risks and budgets.

## 37. Experiment A: one long attempt vs. multiple bounded attempts

Build a stub NoSQL dependency that simulates latency without corrupting real data. Suppose parent deadline is 900 ms and response reserve is 80 ms.

Compare three policies:

| Policy | Attempt timeout | Retries | Backoff |
|---|---:|---:|---|
| A | 800 ms | None | None |
| B | 250 ms | Up to 3 attempts | 50, 100 ms |
| C | 250 ms | Up to 3 attempts checking remaining | Budgeted jitter |

Synthetic dependency latencies:

~~~text
Request 1:  60 ms
Request 2: 120 ms
Request 3: 700 ms
Request 4: 1500 ms
Request 5: DB returns transient error after 100 ms
~~~

Measure:

1. Total duration per logical request.
2. Actual attempts started.
3. Whether each attempt timed out on schedule.
4. Requests exceeding 900 ms.
5. Time the dependency kept working after the client gave up.
6. Total DB work per unit time.
7. How many successes were rescued by retries within the deadline?
8. Which policy yielded better tail latency and lower extra load in the model?

Never assume policies B/C always beat A: if healthy calls consistently take 700 ms and per-attempt timeout is 250 ms, both B and C cause **false timeouts and fail every request**, whereas one longer attempt would succeed before 900 ms. Pick cutoffs from real latency distributions and failover behavior.

## 38. Experiment B: network failures before and after commit

This lab tests **business correctness**, not just timeouts:

~~~text
Case 1: TCP connect fails; request never sent.
Case 2: DB received request, currently executing.
Case 3: DB commit succeeded, response cut off.
Case 4: Confirmed DB transaction abort.
Case 5: Client cancellation arrives after DB commit.
~~~

With `Reserve(R42, quantity=2)`:

- Keep business ID `R42` stable across attempts.
- Persist intent/result ledger inside the consistency boundary.
- After cases 3 and 5, verify DB state via outcome lookup.
- Confirm there are never two holds for `R42`.
- Confirm available stock is non-negative.
- Distinguish **known abort** from **unknown commit**.
- Never call external payments/emails inside a retryable transaction callback.

Expectation: timeouts/cancellations never cause duplicate business effects, even when the application returns `UNKNOWN` for reconciliation.

## 39. Experiment C: overload and retry storms

Set up a test environment with a hot partition and ramp load until latency/timeouts spike. Compare:

1. Immediate retries without jitter.
2. Exponential backoff with jitter.
3. Backoff + retry budget + request deadline.
4. Bounded concurrency + admission control.
5. Circuit breaker opening on sustained dependency errors.

Measure:

~~~text
Offered requests/sec
Achieved successful business operations/sec
DB attempt amplification
HTTP p95/p99 (success + timeout)
Pool queue wait
Active/in-flight requests
Transient errors vs business rejections
Deadline exceeded rate
DB resource saturation per hot partition
~~~

If throughput stays flat while DB attempts/sec climb sharply, retries are generating pure waste. If requests time out at the gateway while the server keeps running long queries, measure orphan work. Never inspect only the success rate of fast requests and declare the system healthy.

### 39.1. Scope fault injection safely

You can simulate network delay, packet loss, node failovers, coordinator pauses, throttling, or pool exhaustion in an **authorized disruptive test environment**. Never trigger network partitions or kill production DBs to measure timeouts casually.

A fault injector returning "timeout" immediately may fail to reproduce **server committed, ACK lost**. Build a dedicated commit-succeeded/response-lost test case.

## 40. Experiment D: deadline propagation across three services

A three-service simulation:

~~~text
Client -> Gateway -> Order -> Inventory -> NoSQL
~~~

With a 1,000 ms parent deadline:

- Gateway spends 100 ms.
- Order spends 180 ms.
- Inventory receives roughly 720 ms remaining before network/safety reserves.
- NoSQL reads/writes and retries must use the remaining time, never resetting to 1,000 ms.
- Each service logs `remainingDeadlineAtEntry` and remaining time before each dependency attempt.
- Compare per-service request duration against the parent deadline.

Build a version **without deadline propagation** and one **with remaining-budget propagation**. Inject a 600 ms queue wait in Inventory and observe whether DB attempts still start after the parent has expired.

Set acceptance criteria:

1. Never start a new DB attempt if remaining budget is below a minimum threshold.
2. Parent cancellation propagates to children per framework capability.
3. No retry timers run unboundedly.
4. For unknown write outcomes, business IDs are still reconciled.
5. Never return success when only the intent was accepted.

## 41. Calibrating timeouts from real telemetry

Never grab timeout constants off a blog post and apply them everywhere. Use a structured process:

1. **Pick the operation class:** point read, range scan, LWT, transaction, single-doc write.
2. **Pick the latency SLO:** end-to-end p95/p99 and success target.
3. **Measure healthy distributions:** pool wait, network RTT, DB execution, retries, tail under background load.
4. **Identify failure modes:** node failure, cross-region RTT, quorum unavailable, throttling.
5. **Choose total deadline** factoring UX/caller budgets and response reserve.
6. **Choose per-attempt cutoff** from healthy tail latency and acceptable false-timeout rate.
7. **Cap max attempts** by deadline/backoff and extra-load budget.
8. **Classify read/write semantics** and retryable errors.
9. **Design cancellation/cleanup** and unknown-commit recovery.
10. **Run fault injection**, comparing results against SLOs and correctness.
11. **Roll out gradually**, monitoring timeout rates and p99 before/after.
12. **Tune from evidence**, rather than blindly raising timeouts when errors spike.

If a healthy attempt routinely takes 350 ms at p99, a 100 ms cap cuts off healthy operations and sparks useless retries. If a dependency hangs for tens of seconds while the parent deadline is 800 ms, a 30-second cap will not help requests finish on time. Pick thresholds between those extremes.

## 42. Runbook: when timeouts spike abruptly

Suppose an alert fires:

~~~text
GET /orders p99: 280 ms -> 1,800 ms
DB attempt timeouts: 0.5% -> 18%
Retry amplification: 1.1 -> 2.9
Pool checkout p99: 15 ms -> 620 ms
~~~

Follow an evidence-driven incident workflow:

1. **Scope it:** one endpoint/tenant/partition or all DB operations?
2. **Check parent deadlines:** how many requests actually breached end-to-end deadlines?
3. **Break down spans:** queue, pool wait, connect, server selection, execution, retries, serialization.
4. **Check retry amplification:** are driver, gateway, and app retrying together and multiplying load?
5. **Inspect hot partitions/replicas:** skew, throttling, leader changes, slow storage, network RTT.
6. **Inspect consistency modes:** are calls waiting on unreachable quorum/primary?
7. **Curb wasteful retries:** enforce retry budgets/backoff/jitter; consider breakers/admission control.
8. **Protect business safety:** never lower consistency on stock/payments just to reduce timeouts.
9. **Check unknown writes:** for post-send timeouts, reconcile by business ID.
10. **Recover under control:** check pools, queues, pending intents, leaked sessions.
11. **Verify recovery:** end-to-end p99, attempt rate, successful business ops, backlog.
12. **Postmortem:** add regression tests and timeout-scope docs to runbooks.

### 42.1. "Quick fixes" that can make things worse

- Raising timeouts 10x across every layer: requests hold resources longer, prolonging overload.
- Growing pool sizes unboundedly: lets more requests contend on the same hot key.
- Retrying immediately after every timeout: piles load onto a failing dependency.
- Lowering consistency levels during checkout: risks breaking invariants.
- Automatically replaying a payment with a new ID: risks double charging.
- Killing all background tasks on HTTP disconnect: can orphan persisted business intents with no owner.

Effective fixes target **the right fault at the right layer**: if the bottleneck is pool wait, fix saturation/admission; if coordinator timeouts stem from lost quorum, rapid retries won't help; if it's a hot partition, fix data modeling or load distribution.

## 43. What should a DeadlineExceeded error contain?

When returning a timeout/deadline exceeded error, the service need not expose internal details, yet must give callers a contract to act safely.

Illustrative response example:

~~~json
{
  "error": "DEADLINE_EXCEEDED",
  "requestId": "req-a82",
  "reservationId": "R42",
  "outcome": "UNKNOWN",
  "statusLookup": "/v1/reservations/R42",
  "retryPolicy": "RETRY_SAME_INTENT_ID_AFTER_STATUS_CHECK"
}
~~~

Only return `outcome=UNKNOWN` when commit truly cannot be confirmed; a read-only timeout may only need `DEADLINE_EXCEEDED`. Not every timeout demands a status lookup. Ensure the API never leaks IDs/URLs to unauthorized callers and discourages clients from guessing outcomes from status codes alone.

Another response for an async workflow:

~~~json
{
  "reservationId": "R42",
  "status": "PENDING",
  "pollAfterMs": 1000
}
~~~

Valid only if the intent was **durably recorded** and a worker/reconciliation process owns reaching a final decision. Putting a message only in RAM before returning `PENDING` risks losing the promise on a process crash.

## 44. Deadlines by business priority and fairness

Not all requests have equal priority:

| Operation | Relative priority | Strategy |
|---|---|---|
| GET catalog | Degradable | Cache with freshness metadata |
| GET recently updated Order | Needs read-your-writes | Fall back to suitable source within budget |
| Confirm reservation | High, invariant-critical | Preserve consistency and outcome tracking |
| Background analytics | Deferrable | Batched checkpoints, rate-limited |
| Financial reconciliation | Must not be dropped | Durable workflow, per-step deadlines |
| Expire hold | Must restore quota conditionally | Bounded worker + idempotent release |

If analytics scans millions of records sharing a pool with checkout, checkout timeouts can rise even when no node is unhealthy. Pool/capacity isolation, per-tenant rate limits, workload isolation, and admission control often matter more than tuning per-attempt timeouts alone.

### 44.1. Short deadlines do not replace admission control

A request with a 100 ms deadline can still burn CPU, network, and DB work for 100 ms. Millions of such requests can still overwhelm a cluster. Deadlines cap **time per request**, while admission/rate limits cap **request counts and aggregate resource consumption**.

Never let client-supplied deadlines justify claiming extra server resources. Servers must clamp budgets and protect fairness.

## 45. Common misconceptions

| Misconception | Why it is wrong | Right approach |
|---|---|---|
| "500 ms DB timeout means max 500 ms HTTP request" | Ignores auth, queues, network, retries | End-to-end parent deadline |
| "Three retries × timeout always fits the SLO" | Attempts and backoff add up | Check remaining budget before every attempt |
| "Per-attempt timeouts aren't needed with a deadline" | One attempt can hang until the deadline | Per-attempt cap + parent guard |
| "Setting server max execution is enough" | Covers only a specific execution phase | Budget driver/pool/network/HTTP layers |
| "Client disconnect means DB rolled back" | Commit may finish before ACK | Business ID and outcome lookup |
| "Cancelling a future definitely cancels the TX" | Cancellation may arrive after commit | Reconcile unknown outcomes |
| "Retrying a write timeout is always safe" | Can duplicate side effects | Idempotency and driver contract |
| "Out of stock is a transient error" | Business rejection | Do not retry blindly |
| "Any Exception can be retried" | Includes auth/validation/business errors | Error classification |
| "Raising timeouts cures overload" | In-flight requests climb | Investigate queues, hotspots, admission |
| "A bigger pool fixes all timeouts" | Can worsen contention | Bounded concurrency and per-key limits |
| "Same retry policy on every service is good" | Multiplicative attempt explosion | One clear retry owner |
| "Jitter isn't needed with a deadline" | Clients can still retry in lockstep | Backoff with jitter and budget |
| "100 ms left, go ahead and start a 500 ms call" | Call outlives parent | Cap by remaining minus reserve |
| "UTC absolute deadlines match across hosts" | Clock skew/misconfiguration | Budget-propagation protocol |
| "Java `nanoTime` shares an origin across hosts" | Monotonic origin differs per process | Use intra-process only |
| "Reading the fastest replica always meets consistency" | Replica may be stale | Verify read concern/version |
| "Hedged writes speed things up like hedged reads" | Can duplicate write effects | Never hedge non-idempotent writes |
| "DB attempt p99 is user p99" | Retries, queues, and HTTP overhead add up | Measure logical end-to-end |
| "Logging only successful latency is enough" | Excludes timeout cases from charts | Measure all responses/outcomes |
| "Once HTTP deadline expires, committed messages vanish" | Workflow lifecycle outlives HTTP | Durable intent/owner/reconciliation |
| "Raising timeouts has no capacity impact" | Little's Law: in-flight rises | Monitor queues/concurrency |
| "A timeout means data loss" | May just be staleness or lost response | Verify authoritative outcome |
| "Managed DB timeouts work identically everywhere" | SDK policies differ | Read exact driver and version docs |

## 46. Exercise A — Compute maximum total time and deadlines

An endpoint has:

~~~text
Request deadline = 1000 ms
Auth/validation = 120 ms
Response reserve = 100 ms
Pool wait per DB attempt = 80 ms
Per-attempt DB execution timeout = 250 ms
Max attempts = 3
Backoff between attempts = 60 ms, 120 ms
~~~

Suppose all three attempts time out sequentially including pool wait and backoff:

1. Compute total elapsed time without a deadline guard.
2. Around which phase does the HTTP request actually exceed 1,000 ms?
3. If 350 ms remain before attempt #3, what is the maximum attempt #3 wait after subtracting response reserve and pool wait?
4. If backoff #2 jitters to 120 ms with only 150 ms remaining, should it retry?
5. If the DB is overloaded and every attempt times out, does `maxRetries=3` improve business success?
6. If the request deadline shrinks to 700 ms, which policy settings should change?
7. Why must pool wait be measured separately from DB execution?
8. If a write commits on attempt #2 yet the ACK is lost, how should the final API outcome be interpreted?
9. Why shouldn't `maxAttempts × perAttemptTimeout` be treated as a hard bound if the driver auto-retries?
10. Write pseudocode computing remaining budget before each attempt.

## 47. Exercise B — Designing different retry rules for GET and POST

Two APIs:

~~~http
GET /orders/O42
POST /reservations
Idempotency-Key: R42
Content-Type: application/json

{"sku":"SKU-A","quantity":2}
~~~

Tasks:

1. Define the consistency requirement for `GET Order`.
2. Choose parent deadline, per-attempt timeout, and retry count using your hypothetical numbers.
3. If `GET` on replica A times out, could reading replica B return a stale version?
4. For `POST`, describe the atomic condition keeping stock non-negative.
5. Describe the durable ledger/idempotency preventing retrying `R42` from deducting twice.
6. If `POST` commits and the response is lost, what should the client do?
7. If `POST` is rejected for insufficient stock, does immediate retry make sense?
8. If a cancellation arrives during commit, what outcome lookup is needed?
9. Draw a trace showing pool wait, attempt #1, backoff, and attempt #2.
10. List metrics confirming zero business duplicates.

## 48. Exercise C — Multi-tier services and retry amplification

Given:

~~~text
Gateway -> Order -> Inventory -> NoSQL

Gateway max attempts: 2
Order max attempts:   3
Inventory max:        2
Driver max:           3
~~~

Tasks:

1. Compute the upper-bound attempts if every layer exhausts all retries.
2. Explain why this upper bound may not materialize in practice.
3. Design a policy leaving only one retry owner at the right layer.
4. How is a 1,200 ms parent deadline propagated from Gateway through Order and Inventory?
5. If Order already spent 500 ms, may Inventory grant itself another 1,200 ms?
6. If Inventory waits 400 ms on the pool, how much time should the DB attempt receive?
7. When Inventory returns an unknown commit, should Gateway replay `POST` with a new ID?
8. What alert should fire if amplification doubles while business success rate stays flat?
9. Where should circuit breakers live, and when must you avoid falling back to stale data?
10. Design a fault-injection test reproducing response loss after commit.

## 49. Exercise D — Fixing a broken retry implementation

Initial pseudocode:

~~~java
public Reservation createReservation(Command cmd) {
    for (int i = 0; i < 5; i++) {
        try {
            return db.decrementStockAndInsertOrder(cmd);
        } catch (Exception e) {
            Thread.sleep(500);
        }
    }
    throw new RuntimeException("Failed");
}
~~~

Identify and fix the issues:

- No request-wide deadline.
- Unclear per-attempt timeout / DB pool wait.
- Catches every exception without classification.
- Retries without checking remaining budget.
- Fixed sleep without jitter, potentially non-cancellable.
- Risk of double-decrement after an unknown commit.
- No business ID / fingerprint / result ledger.
- Cannot distinguish business rejections from technical failures.
- No handling of interruption, cancellation, or session cleanup.
- No telemetry for attempts, backoff, or outcomes.
- Driver may retry internally, making actual attempts differ from loop iterations.

The fix must establish **business invariants** before choosing timeouts: the same intent reserves at most once; capacity stays non-negative; expired deadlines never create duplicate effects or falsely claim rollback.

## 50. Self-check questions

1. How does a deadline differ from a per-attempt timeout?
2. Why can three 300 ms attempts exceed a 700 ms request deadline?
3. May an absolute deadline be reset on retry?
4. Why is a monotonic clock useful within a process?
5. Can raw `System.nanoTime()` be passed between two machines?
6. Are p99 SLOs and hard deadlines the same thing?
7. Which phases besides DB execution consume the request budget?
8. Under what constraint is a parent deadline propagated to child operations?
9. Why must pool checkout wait be bounded?
10. Why doesn't a server query execution timeout automatically bound an HTTP call?
11. Which errors should be retried and which should not?
12. Why must a retry budget account for backoff?
13. What problem does jitter solve?
14. Does a write timeout after sending the request prove a rollback?
15. When is a business ID/outcome ledger required?
16. Does client cancellation force a server rollback?
17. How can driver auto-retries and application retries multiply load?
18. Does a hedged read risk returning a stale response?
19. Why shouldn't hedged writes be used casually?
20. When are fail-fast or circuit breakers needed?
21. Why can enlarging a pool worsen a hot partition?
22. How does Little's Law relate request lifetime to in-flight concurrency?
23. Does DB attempt p99 reflect HTTP p99?
24. Why must dashboards include timed-out requests?
25. How does a `GET` read timeout differ from a transaction write timeout?
26. How does MongoDB server max execution differ from a client operation deadline?
27. How do DynamoDB SDK API call timeouts and attempt timeouts differ in scope?
28. Does a Cassandra coordinator timeout prove no replica wrote?
29. Is Redis `INCR` safe when the client times out and retries?
30. How does a business workflow deadline differ from an HTTP request deadline?
31. Is it always acceptable to drop an expired message?
32. How can retries amplify load during an incident?
33. When does a new attempt lack a minimum useful budget?
34. What signals reveal a request kept running after client disconnect?
35. When an application returns `UNKNOWN`, what reconciliation plan is needed?

## 51. Summary: one deadline for the journey, multiple bounds for the legs

**The request-wide deadline** constrains the entire journey from receiving the request to responding or transitioning state per contract. **Per-attempt timeouts** cap each individual call and help detect slow dependencies, yet by themselves cannot stop total latency from breaching SLOs across queues, pool waits, retries, backoffs, transactions, and service hops.

A practical, safe NoSQL design should:

~~~text
1. Set an end-to-end deadline driven by UX/SLO and risk.
2. Compute remaining budget via a monotonic clock per process.
3. Propagate remaining budgets reliably across services.
4. Cap attempt timeouts <= remaining budget minus response reserve.
5. Bound max attempts, backoff+jitter, and retry capacity.
6. Classify errors; never blindly retry business rejections or unknown writes.
7. Use idempotency keys and result lookups for writes with side effects.
8. Propagate cancellation and clean up, never treating cancel as rollback.
9. Use admission control and circuit breakers under overload.
10. Measure request p99, attempt timeouts, pool wait, and retry amplification.
11. Test network faults, commit-success/response-lost, and orphan work.
12. Tune policies from evidence rather than merely stretching timeouts.
~~~

The hard part of distributed systems is not picking a single "reasonable timeout" number. It lies in **knowing which phase each limit governs, how much time actually remains, whether retries add load or side effects, and what must happen when a deadline expires while the commit outcome is still unknown**.

Once those questions have explicit answers in your API contracts, driver configuration, tracing, and recovery workflows, the system can protect user latency without corrupting business data.
