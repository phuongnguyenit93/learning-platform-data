# Bounded Retries, Backoff, and Jitter

> **Chapter:** Errors and Recovery  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Classify failures into **transient retryable**, **permanent requiring data/config fixes**, and **ambiguous execution outcomes**; decide retries by **operation contract**, not intuition.
2. Explain the difference between **maximum attempts** (`maxAttempts`), **maximum retries** (`maxRetries`), single-attempt timeout, and **overall deadline/budget**.
3. Compute **capped exponential backoff**; understand full jitter, equal jitter, decorrelated jitter, and how to prevent **thundering herds/retry storms**.
4. Handle server `Retry-After` hints alongside deadline limits, cancellation, interruption, and clock-skew sources.
5. Protect correctness against **post-commit timeouts**, duplicate deliveries, sink re-writes, checkpoint/offset advancement, and multi-key updates; distinguish **safe retry** from **idempotent effect**.
6. Write a **Java 17** program with `RetryPolicy`, classifier, full jitter, retry budget, virtual clock, and concrete tests for recovery after transient failures, permanent failures, 429 with `Retry-After`, exhausted attempts, and idempotent writes.
7. Apply retries to **batch, micro-batch, streaming, joins, windows, state backends, distributed workers**, and design dead-letter/quarantine/backfill flows without dropping valid events.
8. Build metrics, test matrices, operational criteria, and invariants proving **no infinite retries, no self-inflicted overload on sources/sinks, and no duplicated business effects**.

## 2. Problem Statement: When a Dependency Flakes Mid-Pipeline

A DATA_PROCESSING pipeline reads payment events, normalizes and filters `CAPTURED`, looks up versioned reference tables, aggregates by `(accountId, minuteStartUtc)`, and writes results.

Suppose the sink temporarily returns `503 Service Unavailable` or an enrichment endpoint returns `429 Too Many Requests`. A developer might be tempted to write:

~~~java
while (true) {
    try {
        writeToSink(event);
        break;
    } catch (Exception error) {
        // retry immediately
    }
}
~~~

**This is an anti-pattern—never use it in production.** It has no attempt cap, no backoff, no error classification, may ignore interruption, and can **apply the same monetary amount multiple times** if a prior write succeeded before its response was lost.

The design must simultaneously achieve:

- **Data correctness:** every valid payment contributes exactly one logical effect per business event/revision, regardless of delivery/attempt count.
- **Availability:** withstand multi-second transient outages without halting the entire system when within SLA.
- **Durability:** never mark completion before the effect commits or the event enters a controlled error route.
- **Boundedness:** cap attempt counts, total elapsed time, and load budgets.
- **Fairness:** when many workers fail together, avoid slamming the dependency simultaneously the moment it recovers.
- **Debuggability:** know what failed, how many times it retried, why it stopped, and where the record went next.

Expected business outcomes prior to retries:

| eventId | Account | occurredAt UTC | amountVnd | KPI |
| --- | --- | --- | ---: | --- |
| E01 | A | 10:00:05 | 100000 | CAPTURED |
| E02 | A | 10:00:45 | 50000 | CAPTURED |
| E03 | B | 10:00:50 | 70000 | CAPTURED |
| E04 | A | 10:01:05 | 30000 | FAILED, excluded |
| E05 | B | 10:01:20 | 20000 | CAPTURED |

The expected sum across 4 distinct CAPTURED events is **240000 VND**. If E03 is re-applied after a timeout, the wrong sum becomes **310000 VND** even though every request "ran".

## 3. Classifying Errors Before Deciding to Retry

### 3.1. Not Every Exception Is Recoverable by Retrying

| Situation | Retryable? | Appropriate Action |
| --- | --- | --- |
| HTTP `503` from transient dependency overload | Usually yes, if operation is safe | Bounded retry + backoff/jitter, rate limit |
| HTTP `429` with `Retry-After` | Yes, respecting quota and deadline | Honor wait duration, reduce concurrency |
| Gateway `502`/`504` | Conditionally | Only when request is idempotent or pure read |
| Connection reset before recording outcome | Outcome may be unknown | Retry with same operation ID, check status |
| Read timeout **after server may have committed** | **Effect status unknown** | Do not blindly retry with a new ID; require idempotency |
| HTTP `400` due to invalid schema | Usually **no** | Validate/quarantine, fix producer/contract |
| HTTP `401`/`403` | Do not hot-retry identically | Fix credentials/permissions, alert |
| HTTP `404` | Depends on contract | Could be unsynced reference; do not retry blindly |
| HTTP `409` | Depends on protocol | Separate version conflict, idempotency conflict, and retryable contention |
| Missing required field | No | Quarantine with clear data error |
| Prolonged network loss, misconfigured DNS | May need early stop | Bounded retry, health alert, fix config |
| `InterruptedException` or cancellation | **Stop retrying** | Halt and propagate interruption/cancellation |
| Source retention expired / input deleted | Retries cannot recover lost records | Backfill/archive, report incident |
| OOM from buffering entire dataset | Retrying same algorithm is futile | Change algorithm, bound state, spill |
| Arithmetic overflow during `long` aggregation | No | `Math.addExact`, fix data/type/contract |

**The classifier is part of the contract**, not just a list of status codes. Some APIs return 409 for transient lock contention, while others return 409 for an **invalid business revision**; the two require opposite handling.

### 3.2. Distinguishing Transient, Permanent, and Ambiguous Outcomes

**Transient failure:** a cause likely to clear shortly, such as a brief gateway hiccup, quota refresh, or node restart. Spaced retries improve success probability.

**Permanent failure:** a cause that persists across identical payloads, such as missing required JSON fields or unsupported currencies. Retrying only burns load and logs.

**Ambiguous outcome:** the client does not know whether the server **committed or not**, typical of timeouts/disconnects after dispatch. This is not "safe to resubmit as a new operation". It requires a **fixed idempotency key** or status query/reconciliation.

### 3.3. HTTP Status Alone Is Only a Signal, Not Sufficient

An application might treat selected `5xx`, `429`, or `408` responses as retryable **provided that**:

- The endpoint supports safe retries; pure-read `GET` or versioned `PUT/UPSERT` is far safer to protect than an unkeyed side-effecting `POST`.
- The payload stays fixed across attempts.
- The deadline permits waiting.
- Overall retry budgets and quotas remain available.
- No cancellation is active and the circuit breaker is closed.
- When prior ACK/outcome is unknown, the **same idempotency key** is preserved.

Even HTTP `500` can occur **after a transaction commits**, so never equate "server returned 500" with "no effect happened".

### 3.4. Poison Records and Controlled Error Routes

A schema-invalid event will not become valid after 100 retries. You should:

1. Attach error code `INVALID_SCHEMA` or `INVALID_CURRENCY`.
2. Record source metadata: source snapshot/partition/offset, eventId, schema version, rule version.
3. Quarantine/DLQ **per approved policy**, avoiding unnecessary raw sensitive data logging.
4. Acknowledge the source only when the **error route has durably committed** if policy permits treating that as terminal.
5. Maintain a reprocess/backfill workflow once the root cause is fixed.

Routing to a DLQ does not mean "CAPTURED revenue was accounted for". Reports must separate **accepted, filtered, rejected, quarantined, and pending retries**.

## 4. Attempt Limits, Total Elapsed Time, and Retry Budgets

### 4.1. `maxAttempts` Differs from `maxRetries`

Suppose we configure:

~~~text
maxAttempts = 4:
  attempt #1 = initial call
  attempt #2 = 1st retry
  attempt #3 = 2nd retry
  attempt #4 = 3rd retry
~~~

Then:

\[
\mathrm{maxRetries}=\max(0,\mathrm{maxAttempts}-1)=3.
\]

If a config says "3 times" without specifying **whether the first call counts**, two teams will implement different behaviors. Contracts must use consistent terminology.

**Never execute a 5th attempt** after reaching `maxAttempts=4`, even if the error remains 503. Afterward, the pipeline must decide to **fail, leave source un-ACKed, quarantine, move to durable pending retry, or alert**, depending on data requirements.

### 4.2. Total Elapsed / Deadline Limits

An operation can enforce:

- `perAttemptTimeout`: cap on each single request.
- `maxAttempts`: cap on total calls.
- `maxElapsed`: time budget for **the entire operation** including execution and inter-attempt waits.
- `parentDeadline`: deadline of the enclosing micro-batch/job/HTTP request; must never be exceeded.
- `retryBudget` at service/worker scope: quota on retry requests over a time window.

For instance, if each request times out at 10s with `maxAttempts=6` and 30s total sleep, elapsed time exceeds 90s; if the operation SLA is 20s, **counting attempts alone is insufficient**.

A standard operational invariant is:

\[
T_{\mathrm{spent}}+T_{\mathrm{nextWait}}+
T_{\mathrm{minNextAttempt}}\le T_{\mathrm{deadline}}.
\]

If insufficient time remains for **a meaningful next attempt**, stop or defer immediately rather than sleeping past the deadline only to send a doomed call.

### 4.3. Monotonic Clocks and Absolute Deadlines

In real applications:

- Measure **elapsed time** using a monotonic source like `System.nanoTime()`, never subtracting `System.currentTimeMillis()` when wall-clock adjustments can occur.
- Use `Instant`/UTC when parsing **HTTP Retry-After dates** or schedules; convert into non-negative durations.
- Propagate upstream deadlines down into nested calls so each layer does not grant itself a fresh budget.
- Check **cancellation/interrupt** on every retry cycle.
- Deadlines are consumed even without sleeping: DNS, TCP connect, TLS, serialization, and server execution all count.

### 4.4. Retry Budgets Against Load Amplification

Suppose service A calls B, and B calls C. If every hop defaults to `maxAttempts=4` without coordination, one request to A can trigger up to \(4\times4=16\) calls from B to C; with one more hop, theoretically up to \(4^3=64\) leaf attempts per original request under nested retries.

This is **retry amplification**. When C is already overloaded, cascading retries delay recovery.

Mitigations:

- Assign **one layer to own retries** for each failure mode wherever possible.
- Propagate deadlines top-down across tiers.
- Enforce a **retry token budget** across total service requests, not just per operation.
- Avoid independent unaware retries simultaneously in the client library, HTTP gateway, and job scheduler.
- Track attempts/successes/failures **per layer** to pinpoint load amplification.

## 5. Capped Exponential Backoff

### 5.1. Delay Growing with Failure Count

With base delay \(B>0\), multiplier \(m>1\), and cap \(C\), on the \(n\)-th failure (1-indexed), the *pre-jitter* delay is:

\[
D_n=\min\left(C,\ Bm^{n-1}\right).
\]

With `B=200ms`, `m=2`, `C=1600ms`:

| Failure n | Raw Backoff | Capped Backoff |
| ---: | ---: | ---: |
| 1 | 200 ms | 200 ms |
| 2 | 400 ms | 400 ms |
| 3 | 800 ms | 800 ms |
| 4 | 1600 ms | 1600 ms |
| 5 | 3200 ms | 1600 ms |
| 6 | 6400 ms | 1600 ms |

If `maxAttempts=4`, **do not sleep after attempt 4** since no 5th attempt exists: there are at most three wait intervals. The formula governs wait progression, still bounded by **attempt limits, deadlines, and retry budgets**.

### 5.2. Why Not Retry Immediately?

When 10,000 workers simultaneously see `503`, immediate retries:

- Create a fresh request spike before the server drains queues.
- Increase CPU usage and lock contention on the dependency.
- Fill network/sink buffers further.
- Trigger cascading timeouts in a **positive feedback loop**.
- Prolong outages and grow source lag.

Backoff gives dependencies **breathing room to recover** and reduces load during incidents. Yet backoff **alone is insufficient** if every worker waits on the exact same schedule; **jitter** is needed.

### 5.3. Preventing Overflow in Calculations

Never compute `base * (1L << attempt)` for arbitrary attempts because **it can overflow `long` or shift widths**. A safer approach uses checked/saturated multiplication:

~~~java
long delay = baseMs;
for (int i = 1; i < failedAttempt; i++) {
    if (delay >= capMs / 2L) {
        delay = capMs;
        break;
    }
    delay = Math.min(capMs, delay * 2L);
}
~~~

This applies `m=2` for `baseMs>0` and `capMs>=baseMs`. The complete Java example later uses an equivalent bounded calculation free of overflow.

**Note:** This is only the target wait. Actual sleep may run longer due to OS scheduling or GC; always re-check deadlines after waking.

## 6. Jitter: Breaking Synchronization Across Workers

### 6.1. Identical Backoff Without Jitter Still Causes Thundering Herds

Suppose 1,000 workers all fail at 10:00:00 with base 200ms. If every worker deterministically follows `200,400,800,...`, they all retry together at 10:00:00.200, 10:00:00.600, 10:00:01.400, etc.

**Jitter** injects randomness to spread attempts across an interval, flattening load spikes. It does not increase sink capacity, yet it prevents synchronized retry waves.

### 6.2. Full Jitter

Given capped exponential backoff \(D_n\):

\[
W_n \sim \mathrm{Uniform}(0,D_n).
\]

That is, pick a random wait between 0 and \(D_n\). For a uniform random fraction \(u \in [0,1)\), integer milliseconds can be computed as:

\[
W_n=\left\lfloor u(D_n+1)\right\rfloor.
\]

With `D=400ms`:

- `u=0.25` → `W=100ms` (with floor).
- `u=0.50` → `W=200ms`.
- `u=0.90` → `W=360ms`.

Using `double` in code yields discrete integer milliseconds approximating uniform distribution, suitable for demos. Production should use proper random sources and never share a fixed seed across workers that would re-synchronize them.

**Property:** full jitter can pick **0ms**, so do not assume every retry guarantees a non-zero pause. When a server mandates a minimum delay (`Retry-After`), enforce it separately.

### 6.3. Equal Jitter

A variant that preserves at least half the interval:

\[
W_n=\frac{D_n}{2}+
\mathrm{Uniform}\left(0,\frac{D_n}{2}\right).
\]

For `D=400ms`, `W∈[200,400]ms`. Equal jitter avoids immediate 0ms retries at the cost of higher average wait time than full jitter for the same `D`.

No single choice fits every system: measure load, latency, thundering-herd effects, and dependency behavior. Full jitter is typically a simple starting point when no separate minimum delay exists.

### 6.4. Decorrelated Jitter

A stateful variant based on the previous wait:

\[
W_{\mathrm{next}}
=\min\big(C,\ \mathrm{Uniform}(B,3W_{\mathrm{previous}})\big).
\]

It varies retry cadence from each operation's history rather than attempt count alone. Clamping and range behavior must be tested carefully so small `previous` values or overflows do not produce invalid ranges.

Never leave config vague: "exponential backoff with jitter" fails to specify **full**, **equal**, or **decorrelated**.

### 6.5. Jitter Does Not Replace Load Limits

Jitter spreads requests in time, yet if 1 million requests fail and each retries 10 times, total volume remains excessive. Combine jitter with:

- Max attempts/deadlines.
- Service-level retry budgets/token buckets.
- Concurrency caps/bulkheads and bounded queues.
- Circuit breakers (open/half-open) during widespread dependency outages.
- `Retry-After` and rate-limit policies.
- Autoscaling/source throttling where appropriate.

## 7. `Retry-After`, Quotas, and Throttling Signals

### 7.1. Retry-After Can Be Seconds or an HTTP-Date

A `429` or `503` response may include `Retry-After`:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

It may also be an **HTTP-date**; parsing requires clock awareness and sensible skew bounds. Never assume every API sends well-formed or sane values; if malformed, follow defined error/cap policies.

If the server asks to wait **at least 3 seconds**, do not let full jitter pick 100ms just because the random sample fell below 3000ms.

An illustrative rule:

\[
W_{\mathrm{effective}}
=\max(W_{\mathrm{jitter}}, W_{\mathrm{serverMinimum}}).
\]

With `jitter=100ms` and `Retry-After=700ms`, wait **700ms** if operation deadline/budget permits.

### 7.2. When Retry-After Exceeds the Deadline

Suppose an operation has 500ms left while the server demands 30 seconds. Do not:

- Ignore the header and fire immediately.
- Sleep 30 seconds past the SLA only to discover expiration afterward.
- Hold infinite events in an in-memory delay heap.

Instead, stop retrying **at the current layer**, emit a clear `DEADLINE`/`RETRY_DEFERRED` reason, and hand off to a **delayed durable queue/retry topic** if business rules permit. Without a durable retry route, leave the source un-ACKed/recoverable and alert; never treat the event as succeeded.

### 7.3. Backoff Cap Differs from Deadline Cap

`maxBackoff=1600ms` caps only the **exponential+jitter component**. `Retry-After=3000ms` is a **server-mandated minimum wait**; an implementation may wait 3000ms if budget permits, or defer/stop if not. **Never clamp the server minimum down to 1600ms and retry early against instructions.**

Conversely, if organizational policy forbids any synchronous wait over 2000ms, the operation must stop/defer upon seeing `Retry-After=3000ms` rather than sleeping past SLA.

### 7.4. Shared Quotas Across Multiple Workers

Rate limits often apply per **API key, tenant, region, or account**, not per JVM. If 100 workers each run an independent token bucket against one shared API key, aggregate traffic still blows past global quotas.

Consider:

- Shared/distributed rate limiters or per-worker quota partitioning.
- Per-tenant/endpoint concurrency caps.
- Tuning batch sizes and lookup frequency before retrying.
- Caching/reference snapshots for joins instead of per-record API calls.
- Monitoring `429Rate`, `RetryAfter`, outstanding requests, and queued bytes.

## 8. Safe Retries: Idempotency and Ambiguous Commit Outcomes

### 8.1. A Timeout Can Happen After Side Effects Succeed

Suppose a consumer writes event E03 (+70000 VND) to the sink:

~~~text
Attempt 1:
    client -> sink: record E03 / 70000
    sink: COMMIT succeeded
    response: lost or client timed out

Client thinks "failed":
    retries the same operation
~~~

If the sink executes non-idempotent `total += 70000`, E03 gets counted twice. Bounded retries and jitter **cannot fix monetary duplication**.

**Lesson:** timeout/503 is not proof that "no effect occurred".

### 8.2. Keep IDs Stable Across Every Attempt

When retrying the same business operation:

- Keep **`operationId/eventId`** stable.
- Keep the canonicalized payload fixed; if a differing payload arrives for the same ID, raise a conflict or apply defined revision semantics.
- Never generate a fresh random UUID per retry attempt and expect the sink to deduplicate.
- If the sink maintains an idempotency ledger, verify its retention horizon covers all retries/replays.
- For external APIs, verify the server **genuinely supports** idempotency keys along with their scope and TTL.

A request can execute multiple times while producing **one** final effect if backed by proper transactions, unique keys, or conditional upserts.

### 8.3. Persist Canonical Event First, Update Aggregates Atomically

A pattern for transactional databases:

~~~text
BEGIN TRANSACTION
  INSERT INTO canonical_events(namespace, eventId, fingerprint, payload)
      ON CONFLICT: compare fingerprint and ignore duplicate

  IF new event:
      UPDATE aggregate_by_account_minute
      SET count = count + 1,
          totalVnd = totalVnd + amountVnd

  IF conflict on same ID with differing payload:
      ROLLBACK and route conflict

COMMIT TRANSACTION
After durable commit:
  commit source progress / ACK
~~~

**Dedup markers and aggregate updates must share the same transaction boundary** in this design. If the ID is marked before adding money and a crash occurs in between, replay sees the ID and **loses** the contribution. If money is added before marking the ID and a crash occurs, replay **double-counts**.

### 8.4. Retrying with UPDATE/DELETE or Temporal Data

Payment `P1` has `revision=1, amount=100000` and `revision=2, amount=80000`. If revision 2 is a **replacement snapshot**, retract 100000 and add 80000 rather than summing two revisions as independent payments.

- Redeliveries of the same `(paymentId,revision)` must be idempotent.
- New revisions must follow before/after and ordering policies.
- If a correction changes account/window, it may touch **two group keys**; a single-key atomic merge cannot span both atomically.
- A delayed retry of rev1 arriving after rev2 must never overwrite rev2.
- Join enrichment can shift if querying `latest`; pin reference versions or temporal/as-of policies for deterministic replay.

### 8.5. Idempotency Is Also Needed at Publication Boundaries

For aggregate outputs:

~~~text
UPSERT:
    key=(accountId, minuteStartUtc)
    value=(count, totalVnd, outputRevision)
~~~

Retrying the same revision must not insert another "new total" row. Consumers must **replace** by revision rather than summing revisions like raw events.

For deltas:

~~~text
changeId=C101
key=A@10:00
delta=+70000
~~~

Apply `changeId=C101` **once**, even if the producer resends after a timeout.

### 8.6. Distinguishing Retries from Business Compensation

A retry re-executes the **same operation** after a transient error. **Compensation** is a new identified business action reversing or adjusting an already-committed effect; it requires its own business key/version.

Never use "retry" to arbitrarily emit a new refund event when a report write times out. When external effects cannot guarantee idempotency, rely on reconciliation/manual review or a contracted compensation/transaction protocol.

## 9. Policy-Driven Verifiable Retry Algorithm

### 9.1. Processing Flow

~~~mermaid
flowchart TB
    A["Receive operation + stable ID + deadline"] --> B{"Budget/cancellation still valid?"}
    B -->|No| Z["Stop / defer / error route"]
    B -->|Yes| C["Execute one attempt"]
    C --> D{"Succeeded?"}
    D -->|Yes| S["Record success, commit effect/progress"]
    D -->|No| E{"Error classified retryable?"}
    E -->|No| F["Fail fast, quarantine/escalate"]
    E -->|Yes| G{"Attempts and elapsed budget left?"}
    G -->|No| Z
    G -->|Yes| H["Compute capped backoff + jitter"]
    H --> I["Apply Retry-After minimum + check deadline"]
    I --> J{"Enough time left?"}
    J -->|No| Z
    J -->|Yes| K["Sleep interruptibly, then retry"]
    K --> B
~~~

### 9.2. Standard Pseudocode

~~~text
operationId = stableBusinessOperationId
attempts = 0
deadline = monotonicStart + maxElapsed

while attempts < maxAttempts:
    if cancelled or deadline exceeded:
        stop(DEADLINE_OR_CANCELLED)

    attempts += 1
    result = callWithTimeoutAndSameOperationId()

    if success(result):
        return SUCCESS

    if not retryable(result):
        stop(NON_RETRYABLE)

    if attempts == maxAttempts:
        stop(ATTEMPT_LIMIT)

    jitter = fullJitter(cappedExponential(attempts))
    serverMin = parseRetryAfterOrZero(result)
    wait = max(jitter, serverMin)

    if wait + minimumNextAttemptTime > remainingBudget:
        stop(DEADLINE)

    waitInterruptibly(wait)
~~~

In real code, manage exception/transport outcomes carefully. **Never catch and swallow `InterruptedException`**, never blindly retry unknown exceptions, and never commit offsets until the business operation settles safely.

### 9.3. Stop Reasons to Separate

| Stop reason | Explanation | Next Action |
| --- | --- | --- |
| `SUCCESS` | Received valid confirmation | Record metrics, checkpoint/ACK within scope |
| `NON_RETRYABLE` | Data/contract/permission error unsuitable for retry | Quarantine/alert |
| `ATTEMPT_LIMIT` | Reached maximum allowed calls | Durable defer, fail, or escalate |
| `DEADLINE` | Insufficient time left for another attempt | Return upstream / deferred queue |
| `CANCELLED` | Job shutdown or task cancelled | Stop, keep source state safe |
| `RETRY_BUDGET` | Service/worker retry quota exhausted | Stop generating extra load |
| `CIRCUIT_OPEN` | Dependency protected from request waves | Fail fast / controlled defer |
| `UNKNOWN_COMMIT` | Cannot determine side-effect status | Query/reconcile with same ID before retry |

Never collapse every cause into a generic `IOException` and loop forever—dashboards would have no visibility into what is failing.


## 10. Java 17: Retry Policy with Exponential Full Jitter and Deadline

### 10.1. Contract of the Illustrative Program

Self-contained example in **a single file `BoundedRetryExample.java`**, requiring Java 17. It uses:

- `Policy(maxAttempts=4, baseDelayMs=200, capDelayMs=1600, maxElapsedMs=3000)`.
- Classifies `200..299` as success; `429`, `502`, `503`, `504` as retryable **in this model**; 400 non-retryable.
- Full jitter uses a **fixed, testable** fraction source rather than JVM scheduling or random seeds.
- `VirtualClock` accumulates **simulated sleep**, never calling `Thread.sleep()`; thus execution is fast and deterministic.
- `Retry-After` is modeled via `retryAfterMs` as a **minimum wait**.
- A fake sink tracks `operationId` to illustrate a successful write where the gateway returns a **simulated 503**; retrying with the same ID produces no second effect.

Explicit limitations:

1. The example **does not measure real request runtime**; production must use monotonic deadlines inclusive of request duration.
2. Does not cover HTTP-date `Retry-After` parsing, DNS/connection timeouts, job cancellation, or specific HTTP client exception hierarchies.
3. No broker, durable DB, or cross-JVM distribution; the fake sink's `HashMap` **is not** a production idempotency ledger.
4. Does not query real server transaction state; it illustrates **ambiguous commit outcomes**.
5. When requests create real financial effects, idempotency keys/transactions must be enforced by the **server/sink**, not merely remembered by the client.

### 10.2. Complete Code

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.function.Supplier;

public class BoundedRetryExample {

    record Policy(
        int maxAttempts,
        long baseDelayMs,
        long capDelayMs,
        long maxElapsedMs
    ) {
        Policy {
            if (maxAttempts < 1
                    || baseDelayMs <= 0L
                    || capDelayMs < baseDelayMs
                    || maxElapsedMs <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid retry policy"
                );
            }
        }
    }

    record Response(int status, long retryAfterMs) {
        Response {
            if (status < 100 || status > 599
                    || retryAfterMs < 0L) {
                throw new IllegalArgumentException(
                    "Invalid response"
                );
            }
        }
    }

    enum StopReason {
        SUCCESS, NON_RETRYABLE, ATTEMPT_LIMIT, DEADLINE
    }

    record Result(
        Response lastResponse,
        int attempts,
        StopReason reason,
        List<Long> delaysMs
    ) {
        Result {
            delaysMs = List.copyOf(delaysMs);
        }
    }

    // Small abstraction so tests don't have to wait in real time.
    interface ClockAndSleeper {
        long nowMs();
        void sleepMs(long delayMs) throws InterruptedException;
    }

    static final class VirtualClock
        implements ClockAndSleeper {

        private long currentMs;

        @Override
        public long nowMs() {
            return currentMs;
        }

        @Override
        public void sleepMs(long delayMs) {
            if (delayMs < 0L) {
                throw new IllegalArgumentException(
                    "Negative sleep"
                );
            }
            currentMs = Math.addExact(currentMs, delayMs);
        }
    }

    interface FractionSource {
        double nextFraction();
    }

    // Fixed 0..1 fractions make delays verifiable.
    static final class FixedFractions
        implements FractionSource {

        private final double[] samples;
        private int cursor;

        FixedFractions(double... samples) {
            this.samples = samples.clone();
            for (double sample : this.samples) {
                if (!Double.isFinite(sample)
                        || sample < 0.0
                        || sample >= 1.0) {
                    throw new IllegalArgumentException(
                        "Fraction must be in [0,1)"
                    );
                }
            }
        }

        @Override
        public double nextFraction() {
            if (cursor >= samples.length) {
                throw new IllegalStateException(
                    "No remaining test fractions"
                );
            }
            return samples[cursor++];
        }
    }

    static final class RetryEngine {
        private final Policy policy;
        private final ClockAndSleeper clock;
        private final FractionSource random;

        RetryEngine(
            Policy policy,
            ClockAndSleeper clock,
            FractionSource random
        ) {
            this.policy = policy;
            this.clock = clock;
            this.random = random;
        }

        private static boolean successful(int status) {
            return status >= 200 && status <= 299;
        }

        private static boolean retryable(int status) {
            return status == 429
                || status == 502
                || status == 503
                || status == 504;
        }

        // failedAttempt=1 => base;
        // prevents multiplying past cap and overflowing in example.
        private long cappedExponential(int failedAttempt) {
            long delay = policy.baseDelayMs();
            for (int i = 1; i < failedAttempt; i++) {
                if (delay >= policy.capDelayMs() / 2L) {
                    return policy.capDelayMs();
                }
                delay = Math.min(
                    policy.capDelayMs(), delay * 2L
                );
            }
            return delay;
        }

        private long fullJitter(long capMs) {
            double fraction = random.nextFraction();

            // Picks a nearly-uniform integer in [0, capMs].
            // Demo model uses small millisecond scales.
            return (long) Math.floor(
                fraction * (capMs + 1.0)
            );
        }

        Result execute(Supplier<Response> operation)
            throws InterruptedException {

            long startedAt = clock.nowMs();
            List<Long> delays = new ArrayList<>();
            Response last = null;
            int attempts = 0;

            while (true) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Retry cancelled"
                    );
                }

                // Total operation deadline, not just sleep.
                if (attempts > 0
                        && clock.nowMs() - startedAt
                            >= policy.maxElapsedMs()) {
                    return new Result(
                        last, attempts,
                        StopReason.DEADLINE, delays
                    );
                }

                attempts++;
                last = operation.get();

                if (successful(last.status())) {
                    return new Result(
                        last, attempts,
                        StopReason.SUCCESS, delays
                    );
                }

                if (!retryable(last.status())) {
                    return new Result(
                        last, attempts,
                        StopReason.NON_RETRYABLE, delays
                    );
                }

                if (attempts >= policy.maxAttempts()) {
                    return new Result(
                        last, attempts,
                        StopReason.ATTEMPT_LIMIT, delays
                    );
                }

                long exponential = cappedExponential(
                    attempts
                );
                long jitter = fullJitter(exponential);

                // Retry-After is a server-mandated minimum wait.
                long delay = Math.max(
                    jitter, last.retryAfterMs()
                );

                long elapsed = clock.nowMs() - startedAt;
                long remaining =
                    policy.maxElapsedMs() - elapsed;

                // Need remaining time > 0 for next call.
                if (remaining <= 0L || delay >= remaining) {
                    return new Result(
                        last, attempts,
                        StopReason.DEADLINE, delays
                    );
                }

                // With a real clock: sleep may interrupt
                // and deadline must be re-checked on wakeup.
                clock.sleepMs(delay);
                delays.add(delay);
            }
        }
    }

    static Supplier<Response> scripted(
        Response... responses
    ) {
        Queue<Response> pending = new ArrayDeque<>(
            List.of(responses)
        );

        return () -> {
            if (pending.isEmpty()) {
                throw new IllegalStateException(
                    "No more scripted responses"
                );
            }
            return pending.remove();
        };
    }

    // Fake gateway demo: first call sink DID commit
    // yet client saw 503. 2nd call reuses same ID.
    static final class FakeIdempotentSink {
        private final Map<String, Long> byOperationId =
            new HashMap<>();
        private int requests;

        Response apply(
            String stableOperationId,
            long amountVnd
        ) {
            requests++;
            Long before = byOperationId.putIfAbsent(
                stableOperationId, amountVnd
            );
            if (before != null
                    && before.longValue() != amountVnd) {
                throw new IllegalStateException(
                    "Conflicting operation ID"
                );
            }

            // Simulate error response after commit.
            return new Response(requests == 1 ? 503 : 200, 0);
        }

        long appliedCount() {
            return byOperationId.size();
        }

        long totalVnd() {
            return byOperationId.values().stream()
                .reduce(0L, Math::addExact);
        }
    }

    static void require(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args)
        throws InterruptedException {

        Policy policy = new Policy(
            4, 200L, 1_600L, 3_000L
        );

        // 503 -> 503 -> 200.
        // full jitter: 200*0.5 ~=100;
        //              400*0.25 ~=100.
        Result transientResult = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50, 0.25)
        ).execute(scripted(
            new Response(503, 0),
            new Response(503, 0),
            new Response(200, 0)
        ));

        require(
            transientResult.reason() == StopReason.SUCCESS
                && transientResult.attempts() == 3
                && transientResult.delaysMs().equals(
                    List.of(100L, 100L)
                ),
            "Transient recovery"
        );

        // HTTP 400: no retry.
        Result permanent = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions()
        ).execute(scripted(
            new Response(400, 0)
        ));

        require(
            permanent.reason() == StopReason.NON_RETRYABLE
                && permanent.attempts() == 1
                && permanent.delaysMs().isEmpty(),
            "Permanent failure"
        );

        // 429 requires at least 700ms:
        // jitter=100ms so effective delay=700ms.
        Result rateLimit = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(scripted(
            new Response(429, 700),
            new Response(200, 0)
        ));

        require(
            rateLimit.reason() == StopReason.SUCCESS
                && rateLimit.attempts() == 2
                && rateLimit.delaysMs().equals(
                    List.of(700L)
                ),
            "Retry-After minimum"
        );

        // Persistent 503: max 4 attempts, 3 sleeps.
        Result exhausted = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50, 0.50, 0.50)
        ).execute(scripted(
            new Response(503, 0),
            new Response(503, 0),
            new Response(503, 0),
            new Response(503, 0)
        ));

        require(
            exhausted.reason() == StopReason.ATTEMPT_LIMIT
                && exhausted.attempts() == 4
                && exhausted.delaysMs().equals(
                    List.of(100L, 200L, 400L)
                ),
            "Attempt limit"
        );

        // Retry-After > remaining overall deadline:
        // do not sleep or query further.
        Result deadline = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(scripted(
            new Response(429, 3_500L)
        ));

        require(
            deadline.reason() == StopReason.DEADLINE
                && deadline.attempts() == 1
                && deadline.delaysMs().isEmpty(),
            "Deadline"
        );

        // First request: sink stored E03 yet client saw 503.
        // Next request: STILL uses ID E03, only 1 effect.
        FakeIdempotentSink sink = new FakeIdempotentSink();
        Result ambiguous = new RetryEngine(
            policy, new VirtualClock(),
            new FixedFractions(0.50)
        ).execute(
            () -> sink.apply("E03", 70_000L)
        );

        require(
            ambiguous.reason() == StopReason.SUCCESS
                && ambiguous.attempts() == 2
                && sink.appliedCount() == 1L
                && sink.totalVnd() == 70_000L,
            "Idempotent retry"
        );

        System.out.printf(
            "TRANSIENT attempts=%d delays=%s status=%d%n",
            transientResult.attempts(),
            transientResult.delaysMs(),
            transientResult.lastResponse().status()
        );
        System.out.printf(
            "PERMANENT attempts=%d delays=%s status=%d%n",
            permanent.attempts(),
            permanent.delaysMs(),
            permanent.lastResponse().status()
        );
        System.out.printf(
            "RATE_LIMIT attempts=%d delays=%s status=%d%n",
            rateLimit.attempts(),
            rateLimit.delaysMs(),
            rateLimit.lastResponse().status()
        );
        System.out.printf(
            "EXHAUSTED attempts=%d delays=%s status=%d%n",
            exhausted.attempts(),
            exhausted.delaysMs(),
            exhausted.lastResponse().status()
        );
        System.out.printf(
            "DEADLINE attempts=%d delays=%s%n",
            deadline.attempts(), deadline.delaysMs()
        );
        System.out.printf(
            "IDEMPOTENT attempts=%d applied=%d sumVnd=%d%n",
            ambiguous.attempts(),
            sink.appliedCount(), sink.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Save the Java file matching the class name:

~~~text
BoundedRetryExample.java
~~~

Then compile and run in an isolated Java 17 environment:

~~~text
javac BoundedRetryExample.java
java BoundedRetryExample
~~~

**Expected** output based on the fixed fractions and virtual clock:

~~~text
TRANSIENT attempts=3 delays=[100, 100] status=200
PERMANENT attempts=1 delays=[] status=400
RATE_LIMIT attempts=2 delays=[700] status=200
EXHAUSTED attempts=4 delays=[100, 200, 400] status=503
DEADLINE attempts=1 delays=[]
IDEMPOTENT attempts=2 applied=1 sumVnd=70000
RECONCILIATION=PASS
~~~

### 10.3. What Makes the Example Deterministic?

- `FixedFractions(0.5,0.25)` is a test sample source, not an RNG for real deployment.
- `VirtualClock` sums **simulated sleep milliseconds**; without real wall-clock waiting, scheduler jitter cannot skew expected values.
- `Result` records `attempts`, `stopReason`, and `delaysMs`; it does not return just a pass/fail boolean.
- After a non-retryable attempt or hitting `maxAttempts`, the engine **never sleeps unnecessarily**.
- `Retry-After=700ms` acts as a minimum, lifting 100ms jitter up to 700ms.
- `Retry-After=3500ms` exceeds the 3000ms deadline, so it **stops before sleeping**.
- The fake sink uses **stable operation ID E03**, so even two requests yield `appliedCount=1`.

Fixed seeds/pseudo-random sequences belong strictly in **tests**. In production, workers need **independent jitter sources** that do not synchronize onto one schedule, and elapsed time must use a monotonic clock.

### 10.4. What Was Intentionally Omitted from the Example

A production client also requires:

- **Per-attempt timeouts**, with connect/read timeouts fitting within the overall deadline.
- **Cancellation tokens** and `InterruptedException` propagation.
- `IOException`/HTTP error classifiers per **API contract**; transport errors can happen before or after commit.
- HTTP `Retry-After` parser supporting delta seconds or HTTP-dates, with validation and overflow guards.
- Service-wide retry budgets, circuit breakers, and shared rate limiters.
- Correlation IDs, stable idempotency keys, traces, and per-attempt metrics.
- Source/offset/checkpoint/sink persistence with proper durability and transactional semantics.
- Handling policy when attempts exhaust, deadlines expire, or delays approach source retention.
- Overflow-safe deadline arithmetic using `System.nanoTime()`, measuring elapsed intervals instead of comparing clocks across hosts.

**Never swap `VirtualClock` for `Thread.sleep` in the same code and assume it handles all production scenarios.** Real infrastructure needs tests injecting faults before/after commits, high load, and multi-process restarts.

## 11. Interpreting the Test Cases and Key Decisions

### 11.1. Succeeding After Two 503 Errors

In `TRANSIENT`:

~~~text
Attempt 1: 503
  exponential cap=200ms
  fraction=0.50 -> sleep=100ms

Attempt 2: 503
  exponential cap=400ms
  fraction=0.25 -> sleep=100ms

Attempt 3: 200
  stop SUCCESS
~~~

There are **3 attempts**, including **2 retries**, and **200ms** simulated sleep. No sleep follows the 200 response.

### 11.2. HTTP 400: Fail Fast

In `PERMANENT`, 400 is outside the example's retryable set. The engine halts immediately **after one attempt**. If it was a schema error on a financial event, the next step is **quarantine and data error reporting**, never marking a valid CAPTURED event as sink-committed.

### 11.3. HTTP 429 with Retry-After

In `RATE_LIMIT`, jitter yielded 100ms while the server demanded at least 700ms, so the client waited **700ms**. Waiting the minimum alone does not guarantee quota across all concurrent workers; **rate limiters and concurrency caps** are still needed.

### 11.4. Exhausting Attempts

In `EXHAUSTED`, the 4th failure halts immediately. Three waits occurred (**100, 200, 400ms**, totaling **700ms**). The stop reason is `ATTEMPT_LIMIT`, not SUCCESS.

A batch/stream worker must never swallow this result and **ACK the source as written**. Keep the source replayable, route to deferred/durable retry, or escalate per contract.

### 11.5. Deadlines and Server Minimum Delays

In `DEADLINE`, the 429 requested 3500ms while the operation budget allowed 3000ms. Because another retry cannot fit **within the deadline**, the engine stops with `DEADLINE`.

Crucially, **do not** clamp 3500ms down to `maxBackoff=1600ms` and send early in violation of the server minimum.

### 11.6. Write Succeeded Yet Response Failed

In `IDEMPOTENT`, the fake sink wrote E03 on the first call, then returned 503 simulating a client **unaware that a commit occurred**. The second call used the **same E03**, registering a single effect.

This demonstrates **operation-ID idempotency in the model**, not crash durability across real JVMs. Production needs unique keys or sink transactions, ledger retention, and concurrent multi-worker duplicate testing.

### 11.7. Retry Mechanics Alone Do Not Guarantee Business Correctness

Suppose 5 valid CAPTURED events total 240000 VND in Section 2. No matter how well retries are scheduled, KPIs fail if:

- The same eventId gets added twice when a response is lost.
- Dedup markers commit before aggregate state and the process crashes.
- Retries query `latest` reference tables and assign a changed segment.
- Source event time gets replaced with processing time on redelivery.
- A replacement correction snapshot gets summed as a new CAPTURED event.
- Only part of the output partitions are published.
- An HTTP timeout after commit is assumed to have rolled back.

**Retry provides reliability/liveness. Correctness additionally requires data contracts, idempotency, state/checkpoints, and reconciliation.**


## 12. Retries in Batch, Micro-Batch, and Streaming

### 12.1. Three Easily Confused Retry Scopes

| Scope | Example | What Can Re-Execute |
| --- | --- | --- |
| **One I/O operation** | HTTP enrichment or sink write for E03 | Same request/operation ID |
| **One chunk/micro-batch** | Write 1,000 records then checkpoint | May replay **the entire chunk** |
| **One job/partition** | Worker dies after processing part-02 | An entire source partition or run attempt |

For example, if a batch wrote E01..E03 to the sink and crashed before checkpointing **the whole micro-batch**, rerunning may re-encounter **E01, E02, and E03**, not just the final record.

Client retries **plus** micro-batch retries **plus** scheduler task retries can stack. Allocate deadlines and idempotency at **the exact effect unit**.

### 12.2. Batch: Staging, Attempt IDs, and Commit Winner

Given immutable source snapshot `S100` and run `R42`:

~~~text
Input partition P02
  attempt A:
      compute aggregate
      write staging/R42/P02-A
      crash before coordinator commit

  attempt B:
      recompute same source cut
      write staging/R42/P02-B
      success

Coordinator:
  validate source position, row count, digest, rule version
  accept ONE committed attempt for P02
  publish report manifest once all required partitions finish
~~~

If a reducer merges **both partial summaries** from attempts A and B, it **doubles counts/sums** even though each attempt was correct. A commit protocol must distinguish:

- **Retry of the same task:** same source partition and logical result.
- **Different data partition:** independent contribution to merge.
- **Backfill under new rule version:** a distinct output version, never summed onto old snapshots.
- **Business correction:** retract old / add new by revision, never blindly append as new.

If a job reaches its **deadline**, halt the current run and let the scheduler retry under a **controlled new run/epoch**. Never allow a stale worker from an old run to publish after a newer run won.

### 12.3. Micro-Batch: Cross-Batch State and Checkpoint Replay

A micro-batch can span multiple source partitions, GroupKeys, and **event-time** minutes. On retry:

1. Restore committed source positions.
2. Restore state/dedup/window timers matching the checkpoint.
3. Reprocess uncommitted records.
4. Use sink transactions/upserts/change IDs to prevent duplicate outputs.
5. Reconcile accepted/duplicate/error counts and per-key counts/sums.

**Ending a micro-batch does not mean event-time windows are finalized.** Late events can update earlier windows; redelivered retries must never count as fresh business events merely by arriving in a later batch.

### 12.4. At-Least-Once Streaming: ACK at the Right Boundary

Suppose a source has offsets 10, 11, 12 in one partition; offset 11 fails sink write while 12 finishes. Never commit a position claiming **everything up to 12 finished** while 11 remains a hole.

For asynchronous processing:

- Track the **highest contiguous completed offset** per partition.
- Never ACK gaps lacking durable effects.
- In stream engines, rely on formal checkpoint/source-progress semantics rather than manually adding 1 to offsets.
- On failure, pause the partition, defer retry, or route to quarantine per contract.

When multiple partitions write to one sink, **individual partition offsets** alone do not prove the sink committed an entire snapshot; use output versions/run manifests or transactional protocols.

### 12.5. Do Not Let One Partition Stall Forever

A poison record at offset 11 can **block every subsequent offset** when per-partition order is enforced. Infinite retries on one record make zero progress.

Solutions require clear conditions:

- **Bounded** transient retries with backoff/jitter.
- Afterward, pause and alert, or route to a **durable retry topic/quarantine** with source metadata.
- ACK only when the reroute **durably committed** and business policy permits.
- For valid financial data during sink outages, prefer **replayability/durable retry** over dropping records.
- Maintain reprocessing and reconciliation workflows so DLQs do not become forgotten graveyards.

A delayed retry topic does not automatically handle data properly: records still need IDs, versions, attempt counts, nextDueTime, and compatible retention.

### 12.6. Designing Retries for Joins and Enrichment

When joining facts with dimensions via remote APIs:

- **Pin reference snapshots** or perform event-time as-of joins when reports must be reproducible.
- Never let attempt 1 query dimension v1 and attempt 2 query v2 while pretending both produce the same effect unless contracted.
- Batch/cache lookups by key and version where appropriate to cut QPS.
- Separate "dimension key missing" from "dimension service 503"; retrying the latter makes sense, while the former may be bad data or unsynced data depending on SLA.
- Use retry budgets and circuit breakers since one fact may trigger multiple lookups.
- If a join fans out one fact into N outputs, each child output needs a **stable ID** across replays, e.g., `(sourceEventId, joinedEntityId, ruleVersion)`.

### 12.7. Session Windows and Post-Watermark Retries

A valid late event can **merge two sessions** in a session window. That is a data correction, not a "delivery retry"; however, retrying a bridging event can re-trigger the merge logic.

Stateful operators require:

- Event dedup IDs and revisions.
- Mergeable session state, start/end bounds, timers, and retention.
- Changelogs/retractions for prior emitted sessions.
- Upserts of new outputs by stable revision/change ID.
- Checkpointing state, source positions, and sink effects at consistent recovery boundaries.

Watermarks only govern event-time progress and retention; they **do not provide idempotency**.

## 13. Retries in Distributed Processing

### 13.1. Every Retry Layer Can Amplify Requests

A system has a worker, an HTTP client library, a proxy, and an orchestrator. If all four layers apply default retries, one dependency hiccup multiplies into far more calls than expected.

Illustrative bound:

~~~text
Scheduler:    3 attempts / task
Worker:       3 attempts / I/O unit
HTTP client:  3 attempts / request
=> up to 3 * 3 * 3 = 27 downstream calls
   for a single logical operation under worst-case nesting.
~~~

This is an **illustrative upper bound for nested retries**, not a claim every job sends 27 calls. The goal is deciding **which layer owns retries** and enforcing shared retry budgets.

If a gateway also retries unbeknownst to the client, total attempts grow even higher. Measure attempts at **the actual dependency**, not only worker loop counters.

### 13.2. Synchronized Retries Are a Failure Mode of Their Own

When 10,000 workers all observe dependency 503:

~~~text
Without jitter:
    all retry after 200ms
    all retry after another 400ms
    all retry after another 800ms

With full jitter:
    worker A:  30ms,  75ms, 700ms
    worker B: 150ms, 120ms, 280ms
    worker C:  90ms, 330ms, 450ms
~~~

The jittered numbers illustrate time spreading, not fixed RNG outputs. Pair with **rate limiters and concurrency caps** because total request volume may still exceed sink capacity.

### 13.3. Rebalances, Stale Workers, and Fencing

When partition ownership shifts, an old worker might be **sleeping before a retry**. If the new worker receives the partition while the old worker wakes and writes to the sink, both can emit effects.

Requirements:

1. Cancellation signals for old workers, **waking** interruptible waits.
2. Explicit source partition ownership/epochs.
3. Sink idempotency or **fencing tokens** so stale writers cannot commit under expired epochs.
4. Restore keyed state/dedup IDs before the new owner processes records.
5. Keep committed offsets/checkpoints and output revisions consistent.

`synchronized` inside one JVM does not protect across two JVMs on two hosts. Jitter **also does not protect** against races between old and new owners.

### 13.4. Timeout Does Not Mean the Worker Died

A coordinator may miss a worker heartbeat due to network lag and launch a **speculative/retry attempt**. The old attempt may keep running and write to the sink.

In batch outputs, use `(runId, sourcePartitionId, attemptId)` and accept one commit winner. In streaming, use ownership epochs and sink versions. Never merge both attempts as distinct source segments.

### 13.5. Limits of Single-Writer Keyed State

Partitioning by `GroupKey` so one worker owns each key's state prevents heap data races, yet:

- Hot keys can still bottleneck throughput.
- Checkpoint and restore govern replay behavior.
- Duplicate deliveries can still happen on worker failover.
- Outputs to external databases or APIs still need their own idempotency.
- Window/session timers must travel with ownership.

Do not crank up retry counts to mask an unparallelizable hot key; use local combining/two-stage aggregation or architectural redesign matching semantics.

## 14. Retry Storms, Backpressure, Circuit Breakers, and Load Shedding

### 14.1. Retries Raise Effective Arrival Rate

Suppose the source emits **12000 events/second** while the sink durably commits **9000 events/second**. Even with zero retries, backlog grows by:

\[
12000-9000=3000\ \text{events/second}.
\]

After 60 seconds:

\[
3000\times60=180000\ \text{events}.
\]

Adding 20% retry traffic when the sink already caps at 9000 requests/second worsens congestion. Never treat `retry` as a mechanism for increasing capacity.

### 14.2. Bounded Queues and Byte Limits

Establish bounds on:

- Queued retry message count, maximum **byte size**, and record-size contracts.
- Concurrent attempts per dependency.
- Total in-flight bytes, chunk sizes, and batch writer buffers.
- Outstanding HTTP connections and tokens in the retry budget.
- Max source lag and retention safety margins.
- Operation-level and run-level deadlines.

A queue capped at **10000 records** lacks byte bounds if a single record can be 100 MiB. When queues fill, apply **backpressure/pause/durable spooling**, never growing heap unboundedly.

### 14.3. Circuit Breakers and Retries Play Different Roles

**Retries** handle isolated transient failures of one operation.

**Circuit breakers** track recent failure rates; when a dependency degrades, the breaker **opens** to stop calls temporarily; when **half-open**, it permits controlled probes.

**Rate limiters** keep request rates within quota.

**Bulkheads/concurrency limiters** stop a slow dependency from draining all pipeline threads/connections.

A coordinated architecture typically chains:

~~~mermaid
flowchart LR
    I["Operation + stable ID"] --> B["Retry budget + deadline"]
    B --> C["Circuit breaker"]
    C --> R["Rate/concurrency limit"]
    R --> Q["One attempt to sink"]
    Q --> O{"Outcome"}
    O -->|Success| S["Commit effect/progress"]
    O -->|Retryable| W["Backoff+jitter, bounded wait"]
    W --> B
    O -->|Permanent/exhausted| E["Defer/quarantine/alert policy"]
~~~

When the circuit opens, **do not** let 100,000 operations each schedule busy retry loops in memory until the circuit closes. Fail/defer early, persist to a durable backlog, and pace recovery.

### 14.4. Token-Based Retry Budgets

An illustrative quantitative policy:

~~~text
In a 60-second window:
    Allow up to 10000 initial requests
    Grant a budget of at most 1000 retry requests

Every retry must acquire one retry token.
When tokens run out:
    stop(RETRY_BUDGET)
    or defer via durable queue per contract.
~~~

This is a **hypothetical policy** for illustration. Real refill rates and quotas must match throughput, SLAs, and failure profiles—often per endpoint/tenant/region. Budgets shared across workers require genuine distributed coordination or partitioning rather than each worker assuming it owns all 1,000 tokens.

### 14.5. Load Shedding Must Respect Business Rules

Non-critical **metrics/debug logs** may be dropped or sampled under overload per policy, yet **valid CAPTURED transactions must never be silently dropped**.

If intake must be rejected under overload:

- Signal retryability or withhold ACKs per contract.
- Keep inputs in a durable source with adequate retention.
- Report pending/backlog status instead of claiming processed.
- Maintain alerts, recovery plans, and post-incident reconciliation.

A backpressured system slows down temporarily; the key measure is **zero data loss**, bounded load, and **draining backlog within SLA**.

## 15. Observability and Policy Configuration

### 15.1. Essential Metrics

| Metric/metadata | Meaning | Anomaly Signal |
| --- | --- | --- |
| `attempts_total` | Real calls sent to dependency | Grows disproportionately to input |
| `retry_attempts_total` | Calls beyond initial attempt | Retry storm |
| `operations_succeeded` | Logical operations succeeded | Drop in success ratio |
| `operations_non_retryable` | Permanent errors | Schema/auth/contract break |
| `operations_attempt_exhausted` | Hit maxAttempts | Prolonged dependency outage |
| `operations_deadline_exceeded` | Out of time budget | SLA/timeout mismatch |
| `retry_delay_ms` | Actual waits and distribution | Synchronized jitter / misconfig |
| `retry_after_ms` | Server guidance | API actively throttling |
| `429_rate`, `503_rate` | Dependency congestion | Rate limit / circuit breaker |
| `circuit_state`, `retry_budget_remaining` | Load protection state | Frequent opens, exhausted tokens |
| `inflight_calls`, `queue_bytes` | Concurrency/backpressure | Approaching limits |
| `source_lag`, `oldest_offset_age` | Replayability headroom | Risk of retention expiry |
| `checkpoint_duration`, `restore_count` | State recovery | Slow or failing restores |
| `dedup_hits`, `id_conflicts` | Duplicates and conflicts | Double-apply risk |
| `sink_commit_latency` | Durable commit latency | Post-commit timeouts |
| `reconciliation_mismatch` | Count/sum errors per key | Wrong KPIs despite quiet handler |

Never use **attempt counts** as the KPI for valid transactions. For 5 events, 7 attempts is still correct if accepted unique=5.

### 15.2. Logs and Traces Must Separate Operation from Attempt

Emit structured metadata:

~~~text
traceId=...
operationId=E03
source=payments/P0/offset=2
attempt=2
maxAttempts=4
status=503
retryable=true
computedBackoffMs=400
jitterDelayMs=175
retryAfterMs=0
remainingDeadlineMs=2100
decision=RETRY
outputRevision=R42
~~~

**Never** log raw tokens, payment details, or unnecessary identifying payloads. Apply masking, protected namespaces, and log access controls.

Across tiers, separate **logical operation ID** from **attempt ID**. If each retry spawns an unrelated trace, spotting an operation firing 20 calls becomes nearly impossible.

### 15.3. Configuration Must Express Full Semantics

Sample policy config:

~~~yaml
retry:
  maxAttempts: 4
  perAttemptTimeoutMs: 800
  maxElapsedMs: 3000
  backoff:
    algorithm: exponential
    multiplier: 2
    baseMs: 200
    capMs: 1600
    jitter: full
  retryableStatuses: [429, 502, 503, 504]
  retryAfter:
    respectServerMinimum: true
  downstream:
    idempotencyKey: stableOperationId
  exhaustedAction: durableDeferredRetryOrFail
~~~

This is an **example configuration**, not a specific library's schema. Enforce config validation:

- `maxAttempts≥1`; `baseMs>0`; `capMs≥baseMs`.
- `maxElapsedMs` does not exceed SLA/parent deadline.
- `perAttemptTimeout` never exceeds remaining budget.
- Never enable retries for non-idempotent operations without safeguards.
- `Retry-After` exceeding budget triggers defer/stop rather than silently ignoring the minimum.
- Version policy changes and canary-test per dependency.
- Never share one blanket policy across 401 auth errors, 400 schema errors, and unknown-commit timeouts.

### 15.4. Alerts Must Cover Both Liveness and Correctness

Two distinct alert classes:

- **Liveness:** high exhausted retries, spiking p99 latency, growing source lag, circuit continuously open, nearing retention expiry.
- **Correctness:** dedup conflicts, duplicate output IDs, count/sum mismatches vs. oracle, stale revisions, checkpoint mismatches, or outputs published before source partitions committed.

A pipeline can boast high throughput while miscounting money on replays; conversely, it can process every event accurately yet run too slowly and lose source data to retention expiry. Monitor **both**.

## 16. Test Matrix and Invariants

### 16.1. Invariants of a Retry Policy

**Invariant 1 — Bounded attempts.**

\[
1\le attempts\le maxAttempts.
\]

If cancelled before the first call, **0 attempts** is possible; represent that state explicitly in real contracts. The Java demo in Section 10 starts at least one attempt unless interrupted.

**Invariant 2 — No sleep after success or permanent error.** A 200/400 response triggers zero additional retries under the example's classifier.

**Invariant 3 — Never exceed max retries.** With `maxAttempts=4`, at most **3 sleeps/retry calls** occur.

**Invariant 4 — Jitter stays in bounds.** For full jitter and cap D, `0≤W≤D`.

**Invariant 5 — Retry-After minimum.** When the server mandates minimum wait S, any executed retry must satisfy `wait≥S` or else defer/stop.

**Invariant 6 — Deadlines respected.** Never intentionally sleep past remaining operation budget and then send another attempt. Production must include request duration and scheduling overhead.

**Invariant 7 — Stable identity.** Every attempt for the same logical operation carries identical idempotency key and canonical request semantics.

**Invariant 8 — No effect duplication.** Each distinct CAPTURED event contributes once to aggregates regardless of deliveries/attempts.

**Invariant 9 — No premature source commits.** Never ACK/advance checkpoints past events lacking durable outcomes or approved durable error routes.

**Invariant 10 — Zero data loss on exhaustion.** Pending events remain replayable/deferred or routed per contract, never silently dropped.

**Invariant 11 — Replay-stable rules, time, and partitions.** Events never change GroupKeys just because retries ran in a later minute.

**Invariant 12 — No duplicate partial merges.** Two task attempts for the same source partition are never both accepted by the reducer.

**Invariant 13 — Bounded resources.** Queues, in-flight bytes, connections, retry rates, and state bytes all have explicit caps.

### 16.2. Test Matrix

| Scenario | Expected Outcome | Bug Detected |
| --- | --- | --- |
| 503, 503, 200 | 3 attempts, jittered delays, ends SUCCESS | Too few/many retries |
| 400 invalid schema | 1 attempt, NON_RETRYABLE | Wasteful retry loop |
| 429 with Retry-After 700ms | No attempt before 700ms | Jitter violates server minimum |
| 429 with Retry-After > deadline | DEFER/DEADLINE, no excess sleep | Waiting past SLA |
| Unrecoverable 503, maxAttempts=4 | Stops after 4 attempts | Infinite loop |
| Same error retried with random jitter | Delays in range and spread out | Shared fixed seed across workers |
| Huge base/cap | No overflow or negative values | Unchecked exponential math |
| Thread interrupted during sleep | Stops/propagates interruption | Swallowed cancellation |
| Parent request deadline expires | No new calls sent | Inner retry outlives parent SLA |
| Client timeout after sink commit | Retry same ID, one effect | Double write |
| Same ID, differing payload | Conflict per contract | Silent drop or double sum |
| Two workers retry same eventId | Unique key/transaction guards | Check-then-act race |
| Crash after dedup marker before aggregate | No lost contribution | Marker/total divergence |
| Crash after sink before offset commit | Idempotent replay | Double-apply |
| Whole micro-batch retry | Totals unchanged | Broken partial checkpoint |
| Two task attempts on same file partition | Single commit winner | Merging two partials |
| Offset 12 done, 11 pending | Checkpoint stops before gap | Skipping 11 |
| Simultaneous 429 across workers | Rate/concurrency caps and jitter | Thundering herd |
| Service retry budget exhausted | Stop/defer | Retry amplification |
| Breaker open | Stops firing calls | Dependency overload |
| Source retention near expiry | Alert and archive/backfill | Lost unreplayable records |
| Permanent poison record | Quarantined with metadata | Infinite retries |
| Event time 10:00, retried at 10:06 | Remains in 10:00 window | Wrong processing-time shift |
| Business rev2 replaces rev1 | Retracts before / adds after | Summing both snapshots |
| 503 during dimension join | Bounded retry with pinned version | Data drift |
| After all attempts succeed | Accepted unique/sum stay accurate | Counting attempts as KPI |

### 16.3. Deterministic Testing Instead of Real Sleeps

Logic tests should inject:

- A **fake clock/sleeper** to avoid real wall-clock waits.
- A **fixed fraction source** to assert exact expected delays.
- A **scripted dependency** emitting scripted statuses.
- An **idempotent fake sink** simulating commit-then-error.
- A **cancellation flag/interrupt** to test stop semantics.
- A **failure injector** before/between/after writes, checkpoints, and ACKs.

Real-clock tests are still valuable in **integration/performance suites** where scheduling jitter and real timeouts are expected. Never write unit tests assuming `Thread.sleep(100)` wakes at exactly 100ms.

### 16.4. End-to-End Fault-Injection Test

1. Pin **source cut S1** and schema/rule/reference versions.
2. Build a **sequential oracle** over canonical events, computing per-GroupKey counts/sums.
3. Run the fault-free pipeline and verify output.
4. Inject transient 503s at the sink; verify attempts, delays, and eventual success.
5. Inject permanent 400s; verify fast failure/quarantine without false success ACKs.
6. Inject **post-commit timeouts**; verify same-ID replay produces no duplicate effects.
7. Inject crashes **after writing idempotency marker yet before aggregate**, verifying rollback/recovery.
8. Inject crashes after output yet before source checkpoint, verifying safe replay.
9. Vary chunk sizes, micro-batch sizes, worker counts, and skew; final output must match the oracle.
10. Inject 429 with Retry-After > deadline, open circuits, and exhausted retry budgets.
11. Test old/new owners across rebalances, ensuring stale workers are fenced.
12. Measure throughput, p99 latency, queue/state bytes, source lag, retry rate, and recovery duration; publish only after reconciliation passes.

## 17. Practice Exercises

**Exercise 1 — Attempt count.** With `maxAttempts=4`, what is the maximum number of retries and post-failure sleeps?

**Answer:** **3 retries** and at most 3 sleeps; the initial attempt counts toward the 4 attempts.

**Exercise 2 — Backoff.** Base 200ms, multiplier 2, cap 1600ms. What is the unjittered delay sequence for six consecutive failures?

**Answer:** **200, 400, 800, 1600, 1600, 1600ms**. Only wait intervals that precede an allowed next attempt within budget are executed.

**Exercise 3 — Full jitter.** Given `D=800ms` and random fraction `u=0.25`, approximately what is the delay?

**Answer:** By the integer formula `floor(0.25×801)`, it is **200ms**.

**Exercise 4 — No jitter.** Why can 1,000 workers sharing identical fixed exponential backoff still cause spikes?

**Answer:** Failing together **synchronizes their retry timestamps**. Jitter scatters attempts across the allowed interval.

**Exercise 5 — Retry-After.** The server requires at least 900ms, while full jitter chooses 120ms. Can we retry after 120ms?

**Answer:** No, if honoring the server minimum. Wait at least **900ms**, or stop/defer if the deadline cannot accommodate it.

**Exercise 6 — Deadline.** An operation has 500ms remaining while the server returns `Retry-After=3s`. What is the right decision?

**Answer:** **Stop retrying within the current operation**; return stop/defer and keep data on a durable source/retry queue if business rules require it.

**Exercise 7 — Retryable 400?** JSON lacks a required field and the endpoint returns 400. Will trying 10 more times help?

**Answer:** No, if payload and contract stay unchanged. Validate/quarantine and fix the source.

**Exercise 8 — Ambiguous outcome.** Client POST succeeded on the server, then timed out before receiving the response. Is retrying with a new UUID safe?

**Answer:** No. Preserve the **stable operation ID**, using server-side idempotency, status lookup, or reconciliation.

**Exercise 9 — Summing.** A dataset has 4 CAPTURED events totaling 240000 VND. E03 (+70000) applies twice due to retry. What is the wrong sum?

**Answer:** **310000 VND**.

**Exercise 10 — Count distinction.** One operation ran 3 attempts for 1 valid eventId. Should the business transaction KPI count 3 or 1?

**Answer:** **1**, if the ledger contract counts distinct events; attempts are an operational metric.

**Exercise 11 — Retry amplification.** Scheduler, worker, and HTTP client each allow max 3 attempts. What is the illustrative upper bound on downstream calls?

**Answer:** Up to **27 calls** for one logical operation under nested retries; assign retry ownership and shared budgets.

**Exercise 12 — Source commit.** Offset 12 committed to the sink, while offset 11 did not. Is committing a position claiming everything through 12 finished safe?

**Answer:** No; maintain contiguous progress or follow the engine's proper checkpoint/ack protocol.

**Exercise 13 — DLQ.** After retries exhaust, a CAPTURED record remains valid while the sink stays 503 for hours. Can it be dropped and ACKed as revenue collected?

**Answer:** No. Retain in durable retry/un-ACKed source or approved error route with reconciliation; never publish KPIs as complete.

**Exercise 14 — Worker rebalance.** An old worker sleeps before retrying while a new worker owns the key. What is the risk?

**Answer:** Two writers may commit concurrently. Require cancellation, fencing/epochs, checkpoints, and sink idempotency.

**Exercise 15 — Per-attempt timeout.** Each attempt times out at 10s, max 5 attempts, with 20s overall deadline. Can all 5 attempts always execute?

**Answer:** No. The overall deadline bounds both calls and waits; stop when insufficient time remains for another attempt.

**Exercise 16 — Windows.** E03 occurred at 10:00 yet retried at 10:06. Under event-time reporting, which group is right?

**Answer:** **10:00**, not 10:06; retries never alter business event time.

**Exercise 17 — Retry budget.** Every request caps at 4 attempts, yet the sink is already overloaded. Why is a service-wide retry budget still needed?

**Answer:** Per-operation limits do not cap **aggregate load** across thousands of concurrent retries. Budgets/breakers/rate limiters protect the dependency.

**Exercise 18 — Business revision.** Payment P1 rev1=100000, rev2=80000 as a replacement snapshot. Does retrying rev2 add another 80000?

**Answer:** No. Apply each revision once, retracting before / adding after as needed and blocking replays of the same revision.

**Exercise 19 — Averages.** Retrying a chunk causes the reducer to merge both old and new attempt partials. What breaks?

**Answer:** Double contribution; counts, sums, and averages corrupt. Pick one **commit winner** per source partition/run or enforce an idempotent merge protocol.

**Exercise 20 — Observability.** Is looking only at final HTTP 200 rates enough to prove retries succeeded?

**Answer:** No. Track attempt counts, deadlines, retry storms, source lag, and **reconciliation by eventId/GroupKey** to guarantee data accuracy.

## 18. Implementation Checklist and Summary

### 18.1. Checklist Before Enabling Retries

1. **Which operation?** Pure read, lookup, upsert, append, transaction, or external side effect?
2. **Which failures are retryable?** Status/exception classifier tied to endpoint contract, separating permanent and ambiguous?
3. **What is the idempotency key?** Stable eventId, business operation ID, payment revision, or change ID? Does it survive restarts?
4. **Attempt limit?** Is the first call explicitly counted in `maxAttempts`, and where do exhausted items go?
5. **Overall deadline?** Uses monotonic elapsed time, per-attempt timeouts, and parent deadlines?
6. **Backoff formula?** Are base, multiplier, cap, and jitter algorithm explicitly defined?
7. **Randomness?** Production avoids shared fixed seeds that synchronize workers?
8. **Retry-After?** Parsed safely, honors server minimums, and stops/defers when over budget?
9. **Cancellation?** Propagates interruptions and stops stale workers after rebalances?
10. **Retry budget?** Caps service/tenant/endpoint load and prevents nested retry amplification?
11. **Load protection?** Rate limiters, circuit breakers, concurrency caps, and bounded queues in place?
12. **Source progress?** ACKs/offsets/checkpoints advance only after durable results or contract-compliant error commits?
13. **State?** Dedup ledgers, keyed aggregates, timers, and window state survive retries/failovers?
14. **Sink?** Writes use transactions/upserts/unique keys and handle post-commit timeouts?
15. **Batch attempts?** One committed winner per source partition/run, never merging duplicate partials?
16. **Business corrections?** Distinguishes duplicate deliveries from UPDATE/DELETE/revisions?
17. **Retention?** Source logs, dedup IDs, output ledgers, and retry queues cover the full horizon?
18. **Poison records?** Quarantine/DLQ, error metadata, and reprocessing workflow instead of infinite retries?
19. **Observability?** Stop reasons, latencies, retry budgets, source lag, sink commits, and reconciliation mismatches?
20. **Failure injection?** Tested before/after effects, ACKs, timeouts, deadlines, breakers, and rebalances?

### 18.2. Concrete Retry Contract Example

> "For a CAPTURED write operation to the sink, the client retries **at most 4 attempts** (including the first), using exponential backoff with base 200ms, multiplier 2, cap 1600ms, and **full jitter**. Total deadline is at most 3000ms including request duration and sleep, bounded by any parent deadline. Retry only transient errors permitted by the sink classifier; `Retry-After` acts as a minimum wait, stopping/deferring if insufficient deadline remains. Every attempt reuses the same business operation ID and canonical payload. The sink enforces unique idempotency keys and commits dedup+effect in one transaction. When exhausted, data stays in a replayable source or durable retry queue; never ACK as succeeded. Decisions log stop reason, attempts, and metrics; results reconcile by event ID and GroupKey before publication."

This is an **illustrative policy**, not a default configuration for any library. In real systems, deadlines/attempt timeouts, retry budgets, quotas, and exception classes must be tuned against dependency SLAs.

### 18.3. Non-Negotiable Principles

- **Bounded retries:** attempt counts, total elapsed time, concurrency, and total load must all have caps.
- **Proper spacing:** capped exponential backoff curbs load spikes; jitter breaks synchronization without adding physical capacity.
- **Respect dependencies:** `Retry-After` and rate limits are throttling signals—never bypass them with shorter random delays.
- **Idempotent effects:** retries can happen after the sink already committed; never re-apply the same business operation as a new effect.
- **Recoverable sources:** exhausting attempts/deadlines never justifies dropping events or ACKing them as succeeded.
- **Data reproducibility:** event time, rules, reference versions, business revisions, and output identities never shift with retry timestamps.
- **Measure correctness:** verify accepted uniques, per-key counts/sums, source progress, output revisions, and recovery times—not merely HTTP 200 counts.

**Conclusion:** In DATA_PROCESSING, safe retries require **a bounded policy**: **classify errors → cap attempts/deadlines/budgets → capped exponential backoff + jitter → respect Retry-After → protect idempotent effects → scope-safe checkpoints/ACKs → reconcile**. An unconditional "retry until it works" loop is not recovery—it overloads systems, wedges partitions, and silently duplicates numbers.
