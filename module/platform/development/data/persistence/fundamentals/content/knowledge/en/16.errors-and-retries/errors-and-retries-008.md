# Backoff, Jitter, and Retry Attempt Limits

A Java application can encounter transient failures when querying or writing data: deadlocks, serialization conflicts, connection pool exhaustion, network interruptions, or overloaded dependencies. **Retries** help ride out brief glitches, yet immediate, unbounded retries often cause many requests to contend for resources simultaneously, making the system slower or causing sustained failures.

This lesson belongs to the **Errors and Retries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, aiming to build an understanding of durable storage from schemas, queries, and indexes to transactions, isolation, concurrency control, Java persistence boundaries, connection errors, security, backups, and performance. The focus is on three retry decisions: **how long to wait before the next try (backoff), how to spread retry timestamps (jitter), and when to stop (attempts/deadlines/budgets)**. Every policy must also preserve business invariants when errors happen at `COMMIT`.

Examples below use Java and PostgreSQL for illustration. SQLSTATE codes, timeouts, driver error handling, and operation repeatability must be verified against your actual DBMS.

## 1. Why Can Immediate Retries Worsen an Incident?

Suppose 100 concurrent requests try to update the same group of rows. Transactions abort due to conflict. If all retry immediately:

```text
T0:          100 transactions conflict and fail
T0 + 0 ms:   all 100 requests resend SQL
T0 + 1 ms:   continued contention on those same rows
T0 + 2 ms:   more requests retry; lock waits and connections climb
```

Retries **do not add capacity to the database**; every attempt consumes more CPU, I/O, network, and connections. When a system is already overloaded, retry traffic can force even healthy new requests to wait.

A retry policy must address four layers: classifying eligible errors, pacing waits with backoff, randomizing with jitter, and enforcing stop conditions by both count and time/load. Simply calling `Thread.sleep()` after every `SQLException` creates a harmful loop.

## 2. First: Is the Error Recoverable and Is the Operation Safe to Repeat?

**Retryable error** and **retry-safe operation** are two distinct conditions. A connection error may be transient, yet the prior transaction may already have committed without the caller receiving confirmation.

| Situation | Should Retry? | Condition |
|---|---|---|
| PostgreSQL `40001` (*serialization_failure*) | Usually yes | DB rejected the transaction; open a **new transaction** and re-run all read–decide–write steps |
| PostgreSQL `40P01` (*deadlock_detected*) | Usually yes | DB aborted the transaction; bounded retries, preserving the business operation identifier |
| Excessive lock wait / lock timeout | Depends on cause | Check transaction state, lock wait duration, and current load before retrying |
| Pool acquisition timeout | With caution | System may be overloaded; prefer concurrency limits, fail fast, or queuing |
| SQLSTATE class `08` (connection error) | **Must determine outcome** | If connection drops at commit, you cannot assume the transaction did not commit |
| `23505` (*unique_violation*) | Usually no | Fix data, handle business conflict; if an idempotency key, read the prior result |
| Syntax error, invalid input type, missing privilege | No | Waiting longer will not fix the cause |
| HTTP `429`, `503` from dependency | Possibly | Honor `Retry-After` and retry only requests with safe semantics |

In particular, distinguish three phases: **before commit**, **during commit**, and **after commit**. When the DB confirms transaction abort due to serialization/deadlock, a fresh transaction can be opened. When `commit()` was sent and the response was lost, the DB outcome is **unknown to the caller**. Calling `rollback()` on the old connection, an HTTP timeout, or a `SQLException` does not prove the transaction rolled back.

For creating orders, debiting funds, or calling payment systems, you need a **stable operation ID, unique/idempotency constraints, and reconciliation** before replaying the operation. Backoff only controls when retries happen; it does not prevent duplicate business effects by itself.

## 3. Fixed Backoff vs. Exponential Backoff

**Fixed backoff** waits the exact same duration after every error, e.g., 200 ms. It is simple to implement but easily causes clients that failed together to **wake up together** at 200, 400, and 600 ms.

**Exponential backoff** increases wait times across consecutive failures. Let `k` be the **failed attempt count**, starting at `k = 1`, `baseDelay` the initial wait, and `maxDelay` the cap:

\[
d_k = \min(d_{max},\ d_{base} \times 2^{k-1})
\]

With `baseDelay = 100 ms`, `maxDelay = 1,600 ms`:

| Attempt Just Failed | Nominal Delay Before Next Attempt |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 | 1,600 ms (capped) |

The cap prevents wait times from growing unboundedly, **but does not limit total attempts**: a retry loop sitting at the cap can still run forever. When implementing multiplication or bit shifts in Java, avoid integer overflow; compute delays step by step and clamp at the cap rather than doing unchecked `base * (1L << k)`.

Increasing backoff gives the backend breathing room to recover and lowers retry frequency for persistently failing requests. Yet when thousands of clients compute the exact same delay sequence, backoff alone cannot eliminate load spikes.

## 4. Jitter: Preventing Clients From Retrying Simultaneously

**Jitter** adds randomness to wait durations to avoid a *thundering herd* or *retry storm* when many requests fail at once. With `d_k` as the capped nominal delay, strategies include:

| Strategy | Illustrative Formula | Trade-off |
|---|---|---|
| No jitter | `wait = d_k` | Predictable, but clients easily synchronize |
| **Full jitter** | `wait = Uniform(0, d_k)` | Strong dispersion, though occasionally pauses near 0 |
| **Equal jitter** | `wait = d_k/2 + Uniform(0, d_k/2)` | Guarantees a minimum pause, less dispersion |
| **Decorrelated jitter** | `wait_k = min(maxDelay, Uniform(baseDelay, 3 * wait_(k-1)))` | Depends on previous delay; must cap multiplication and initialize starting value |

`Uniform(a, b)` denotes picking a random number in `[a, b]` in consistent units. In Java, `ThreadLocalRandom.nextLong(origin, bound)` uses an **exclusive upper bound**. To choose an integer millisecond from 0 through 100 inclusive, use `nextLong(101)` after ensuring no overflow.

For example, with `d_k = 800 ms`: no jitter makes every client wait 800 ms; full jitter distributes across 0–800 ms; equal jitter distributes across 400–800 ms. **Capped exponential backoff + full jitter** is a solid starting point for brief contention errors. Where a minimum pause is required, use equal jitter or a wait floor; if a server returns `Retry-After`, handle that constraint separately.

Jitter does not make the DB faster and does not guarantee two clients never collide again. Validate effectiveness using actual throughput, latency, and contention metrics.

## 5. Setting Stop Conditions: Attempts, Deadlines, and Load Budgets

| Configuration | Meaning | Example |
|---|---|---|
| `maxAttempts = 5` | At most **5 runs**, including initial try | At most 4 wait intervals |
| `maxRetries = 5` | At most **5 retries**, excluding initial try | Up to 6 total runs |
| `maxDelay = 2 s` | Cap for **a single wait interval** | Does not bound total time |
| `maxElapsed = 5 s` | Relative deadline from start | Covers both execution and waits |
| Service-level `retryBudget` | Caps load generated by retries | Stops retrying when shared quota is exhausted |

Approximate total time:

\[
T_{total} = \sum_{i=1}^{N} T_{attempt,i}
          + \sum_{i=1}^{N-1} T_{wait,i}
\]

Therefore combine **maxAttempts** with an **overall deadline**, plus per-attempt timeouts for connection acquisition, queries, and network I/O. Checking the deadline only at the top of the loop cannot interrupt a SQL call blocked inside the driver. Propagate real timeouts to JDBC/transaction managers or appropriate cancellation hooks.

When a request has only 70 ms left before its deadline and the delay formula yields 800 ms, do not sleep for the full 800 ms. Cap sleep to remaining budget, re-check the deadline before the next attempt, and stop early if insufficient time remains for a useful attempt. For elapsed durations, use a **monotonic** clock like `System.nanoTime()`; never use wall-clock time (`currentTimeMillis`) to measure elapsed intervals because system clocks can jump.

### How Does a Retry Budget Differ From Max Attempts?

Max attempts protects **a single request**; a retry budget protects **the whole service**. If 1,000 requests are each allowed 4 attempts, they can produce 4,000 DB calls—3,000 extra calls. You can use a retry token bucket or cap the retry ratio relative to original requests in a window. When the budget runs out, **reject new retries** so the backend can recover.

## 6. Java Example: Retrying an Aborted Transaction With Full Jitter and Deadline

The following pattern intentionally retries only PostgreSQL SQLSTATE `40001`/`40P01`, which signify **the transaction was aborted by the DB**. The passed callback must open a **fresh transaction per attempt**, complete rollback/commit/cleanup before returning, and perform no non-idempotent external DB side effects.

```java
import java.sql.SQLException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class TransactionRetry {
    private static final int MAX_ATTEMPTS = 4; // Includes initial attempt.
    private static final long BASE_DELAY_MS = 100;
    private static final long MAX_DELAY_MS = 800;
    private static final long BUDGET_NS = Duration.ofSeconds(3).toNanos();

    private TransactionRetry() {}

    @FunctionalInterface
    public interface SqlTransaction<T> {
        T executeOnce() throws SQLException;
    }

    public static <T> T execute(SqlTransaction<T> transaction)
            throws SQLException, InterruptedException {
        long startedAt = System.nanoTime();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (attempt > 1 && System.nanoTime() - startedAt >= BUDGET_NS) {
                throw new SQLException("Retry deadline exceeded");
            }

            try {
                return transaction.executeOnce();
            } catch (SQLException failure) {
                if (!knownAbortedTransaction(failure) || attempt == MAX_ATTEMPTS) {
                    throw failure;
                }

                long remainingNs = BUDGET_NS - (System.nanoTime() - startedAt);
                if (remainingNs <= 0) {
                    throw failure;
                }

                long upperMs = cappedDelayMs(attempt);
                long jitterMs = ThreadLocalRandom.current().nextLong(upperMs + 1);
                long sleepNs = Math.min(
                        TimeUnit.MILLISECONDS.toNanos(jitterMs), remainingNs);

                try {
                    TimeUnit.NANOSECONDS.sleep(sleepNs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }

    private static boolean knownAbortedTransaction(SQLException failure) {
        String state = failure.getSQLState();
        return "40001".equals(state) || "40P01".equals(state);
    }

    private static long cappedDelayMs(int failedAttempt) {
        long delay = BASE_DELAY_MS;
        for (int k = 1; k < failedAttempt; k++) {
            if (delay >= MAX_DELAY_MS / 2) {
                return MAX_DELAY_MS;
            }
            delay *= 2;
        }
        return Math.min(delay, MAX_DELAY_MS);
    }
}
```

After failed attempt `k`, the function computes nominal delay `min(cap, base * 2^(k-1))` and picks a random millisecond value from **0 through the cap** (full jitter). The constants above are small so `upperMs + 1` is safe; when writing a general configurable library, check `Long.MAX_VALUE`, negative values, and bounds when converting `Duration` to integers. The OS scheduler may wake the thread later than requested; the next iteration still re-checks the deadline.

Illustrative usage:

```java
// createOrderInNewTransaction opens a fresh transaction on EVERY call,
// commits or rolls back before returning, and does not send emails/payments itself.
OrderReceipt receipt = TransactionRetry.execute(
        () -> service.createOrderInNewTransaction(command, operationId));
```

`OrderReceipt`, `service`, `command`, and `operationId` are project-defined business types. In Spring, ensure a **new** transaction is created per attempt via the transaction manager/proxy properly—for example, `TransactionTemplate` or a `REQUIRES_NEW` boundary genuinely passing through the proxy. Placing the entire retry loop **inside a single `@Transactional`** can cause attempts to reuse a transaction already marked for rollback, defeating the purpose.

Limitations of this illustrative code: the deadline is checked only **between attempts**, and does not automatically abort a hung JDBC query; configure appropriate query/connection timeouts. The code recognizes only two definite abort SQLSTATEs and **does not auto-retry connection errors**, since commit may have succeeded. The callback must distinguish commit errors, rollback errors, and connection-close errors without letting cleanup errors mask a confirmed commit outcome. If the callback invokes external non-DB services, proper idempotency/outbox must be in place before enabling retries.

## 7. Retry the Entire Business Unit, Not Just the Last SQL Statement

When PostgreSQL reports a deadlock or serialization failure, the **entire transaction** has failed. Values previously read in that transaction may no longer be valid. A proper retry opens a fresh transaction and re-runs all reads, checks, calculations, and writes.

Consider a funds transfer:

```text
BEGIN
  read source balance and target account status
  check balance and transaction limits
  write ledger entries and update both accounts
COMMIT
```

If `COMMIT` is **rejected by PostgreSQL with `40001`**, never keep the prior attempt's balance or validation outcome and re-run only the final `UPDATE`. The new attempt must re-read data and recompute every decision. Key invariants should also have DB-level enforcement, such as constraints, row locks, or `UPDATE ... WHERE balance >= amount` paired with checking the affected row count.

If `COMMIT` fails due to connection loss and **no reliable response arrives**, you cannot apply the rule above blindly: the prior transaction may have committed. An `operation_id` issued at the start of the request and kept across all attempts enables reconciliation:

```sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id UUID NOT NULL UNIQUE,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL
);

-- On a fresh connection, when reconciling:
SELECT id, request_hash, status
FROM orders
WHERE operation_id = :operation_id;
```

`:operation_id` illustrates a named parameter in a SQL library; in plain JDBC use `?` and bind the UUID accordingly. If an order already exists with the same `operation_id` and matching request hash, return the old outcome; same ID with different content must report a conflict. If no record appears yet, **an empty SELECT does not prove the old request failed**: a transaction could still be running or a replica could lag. You need a unique constraint on the authoritative source, retrying with the **same operation ID** when permitted, or transitioning to a pending-reconciliation state.

Systems emitting events after saving orders must also handle the case where the DB committed yet publishing failed. Save an outbox record in the same transaction as the order and have a worker emit events with a stable event ID; consumers must deduplicate. **Backoff does not provide exactly-once delivery**, and DB rollback does not undo external emails, HTTP calls, or payments.

## 8. Multi-Layer Retries and Load Amplification

If every layer retries independently, actual load multiplies exponentially. For instance, if the gateway tries up to 3 times, service A tries 3 times, and the repository tries 3 times: **one logical request can trigger up to `3 × 3 × 3 = 27` database calls**.

```mermaid
flowchart TD
    A[Client: one logical request] --> B[Gateway: up to 3 attempts]
    B --> C[Service: up to 3 attempts per gateway try]
    C --> D[Repository: up to 3 attempts per service try]
    D --> E[Database: may receive up to 27 attempts]
```

This is especially dangerous when the DB is failing or pools are exhausted. Designate **the layer that owns the retry policy** aligned with transaction boundaries and outcome classification; propagate **deadlines**, request IDs, and budgets across layers so nested layers do not blindly repeat the same work without knowing about one another.

For a data-mutating API, the orchestration layer that knows the operation ID and transaction boundaries is usually where retry decisions belong. Drivers or pools may perform some internal connection recovery, yet do not assume those recoveries are safe for every write statement. When using resilience frameworks (Spring Retry, Resilience4j, or equivalents), verify how they compose with transaction management—especially retry/transaction interceptor order and propagation.

## 9. Coordinating Retry Budgets, Concurrency Limits, and Circuit Breakers

Backoff and `maxAttempts` protect an individual request. When many requests fail simultaneously, add **system-wide** safeguards:

- **Retry budget:** caps additional retries within a time window—for example, a token bucket replenished by original requests or allowed load ratios. Once empty, stop retrying even if an individual request has attempts left.
- **Concurrency limit / bulkhead:** limits concurrent transactions, requests awaiting connections, or heavy export tasks so pools and the DB are not monopolized.
- **Circuit breaker:** when a backend continuously fails or latency breaches thresholds, temporarily reject requests or switch to limited probing to take pressure off the dependency.
- **Admission control and bounded queues:** stop accepting unbounded new work when capacity is gone.

These mechanisms serve distinct goals. A circuit breaker does not replace idempotency; a concurrency limit does not tell whether a transaction committed; a retry budget does not replace a deadline. Combining them avoids situations where retries help one request while degrading the entire service.

### Distinguishing Retry-After from Jitter

An HTTP dependency may return `429 Too Many Requests` or `503 Service Unavailable` with `Retry-After` asking the client to wait:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

The value may be a number of seconds or an HTTP-formatted timestamp. If the server asks to wait three seconds, do not use 100 ms full jitter and retry almost immediately. Honor the server-requested wait (when valid), bounded by the remaining deadline; if insufficient budget remains, **stop and respond to the caller**. For date values, mind clock skew and header validity; response timing metadata can help determine the pause.

When you are permitted to resend is distinct from whether a request is **semantically safe to resend**. An HTTP `POST` may already have caused effects before the client received the error; you need an idempotency key or the service's reconciliation protocol. Never treat `503` or a timeout as proof the operation did not execute.

## 10. Timeouts and Cancellation Are Part of the Retry Policy

A request with a 3-second deadline cannot spend 3 seconds sleeping in backoff and then run an unbounded query. Allocate remaining budget across **acquiring a connection**, **executing SQL**, **lock waits**, **backoff waits**, and **returning the response**.

For example, PostgreSQL/JDBC can use mechanisms with different scopes:

| Mechanism | Scope of Effect | Notes |
|---|---|---|
| Pool acquisition timeout | Wait time for a connection | Pool capacity shortage indicates overload; do not increase retries recklessly |
| `Statement.setQueryTimeout(...)` | Execution time per JDBC driver contract | Does not automatically cover post-query Java processing time |
| PostgreSQL `lock_timeout` | Lock wait time at DB | Can put the transaction into an aborted state needing rollback |
| PostgreSQL `statement_timeout` | Statement duration at DB | Check configuration per transaction/session and SQL statement type |
| `Connection.setNetworkTimeout(...)` | Network I/O wait per driver support | Does not guarantee rollback or resolve commit outcome |
| Business deadline | Total time from request arrival to response | Check between attempts and propagate to sub-steps |

On thread interruption or request cancellation, the retry loop must stop and release resources. Java's `Thread.sleep` throws `InterruptedException` and clears the interrupt flag; if catching it for cleanup, restore `Thread.currentThread().interrupt()` and **make no further attempts**. In async/reactive models, handle cancel signals and close connections/transactions per framework contract. Never run an infinite retry loop on an HTTP request-handling thread.

## 11. Measuring Retry Effectiveness and Detecting Retry Storms

Retries can mask a struggling backend: end users see some requests succeed while SQL volume and latency climb sharply. Monitor these together:

| Metric | Question to Answer |
|---|---|
| Logical requests vs. total attempts | How much extra SQL traffic are retries generating? |
| Retries by SQLSTATE, connection error, or HTTP status | Which failure mode is surging? |
| Successes on attempt 1, 2, 3... | Are retries actually improving completion rates? |
| p50/p95/p99 end-to-end latency | Are retries making successful requests too slow? |
| Actual delays and cap-hit counts | Are backoff and jitter configured properly? |
| Stops due to attempts/deadline/budget/circuit breaker | Where is load protection kicking in? |
| Pool active/pending, lock waits, deadlocks | Are retries worsening contention and exhausting resources? |
| Unknown commit outcomes requiring reconciliation | Is there duplicate-write or lost-ACK risk? |

Logs should include error codes, attempt number, elapsed time, chosen wait duration, and valid operation/trace IDs. Never log passwords, tokens, PII, or sensitive payloads. Do not put per-request operation IDs into high-cardinality metric labels; use logs/traces for per-request investigation.

## 12. Testing Policies With Controlled Scenarios

| Scenario | What to Verify |
|---|---|
| Two attempts hit `40001`, next succeeds | 3 attempts total; each opens a fresh transaction; final data is correct |
| `23505` or invalid input error | No retry; returns business error promptly |
| `maxAttempts = 4`, all attempts fail | Exactly **4 executions** and at most **3 wait intervals** |
| Near deadline expiration | Does not start an expired attempt; does not sleep past remaining time |
| Random draws hit 0 and delay cap | Full jitter stays in bounds, no negatives or overflow |
| Thread interrupted while waiting | Exits retry loop, preserves interrupt status |
| Connection lost during `COMMIT` | Does not resend write with new operation ID; transitions to reconciliation |
| Multiple clients fail simultaneously | Retries are dispersed; budget and concurrency limits keep load bounded |

To make unit tests deterministic, inject **random source, clock, and sleep action** as controllable dependencies. That lets you test retry schedules without waiting in real time or relying on luck. For transaction conflicts, use integration tests against PostgreSQL to verify SQLSTATE, commit/rollback, and fresh-transaction retries. Verifying final business state after retries matters more than testing delay math alone.

Avoid using `Thread.sleep` in tests *hoping* transactions collide at the right moment. Synchronize two connections using barriers/latches or test coordination hooks. For network errors and unknown commit outcomes, use fault injection in a proper test environment; never disrupt a production database.

## 13. Synthesis Scenario: Peak-Hour Order Placement

A Java API creates orders and updates inventory. During peak traffic, transactions can hit `40001` due to concurrent updates. The first version retried inside a single `@Transactional` method, so broken transactions were never replaced; meanwhile, clients retried HTTP calls after timeouts, creating duplicate orders.

Controlled design:

1. Client issues an **operation ID** for the logical request and preserves it across all retries. DB enforces `UNIQUE (operation_id)` and stores a request hash to catch ID reuse with different content.
2. Each attempt opens a **fresh transaction**, re-reads stock and business conditions, updates data, and writes outbox entries in the same transaction. Retry only when the DB confirms transaction abort and no uncontrolled external DB side effects exist.
3. Apply capped exponential backoff with jitter, `maxAttempts`, deadlines, and a shared retry budget. Compute wait durations against remaining budget.
4. If `COMMIT` acknowledgment is lost, **reconcile** by operation ID against the authoritative source; never issue a new order with a different ID.
5. Once limits are exceeded, return a contract-appropriate error or hand off to stateful queue processing rather than retrying forever on an expired request.
6. Measure post-retry success rates, p95/p99 latency, lock waits, and pool usage to tune the policy from real impact.

If payments or notifications are involved, design dedicated idempotency and recovery flows for those non-DB systems. Adding jitter only smooths load spikes; **it does not turn multiple systems into one atomic transaction**.

## 14. Principles to Remember

- **Classify errors and commit state before retrying:** a definitely aborted transaction is completely different from an unknown commit outcome.
- **Retry the entire decision inside a fresh transaction**, never reusing data read in a failed attempt or reusing a rolled-back transaction.
- **Capped backoff + jitter** reduces retry frequency and synchronization; it does not replace load limits.
- **Bound attempt counts, deadlines, and per-step timeouts**; stop on cancellation/interrupts or when a dependency asks to wait past the deadline.
- **Coordinate retry budgets, concurrency limits, and circuit breakers** when many requests can fail together; avoid multi-layer retry amplification.
- **Preserve operation IDs and idempotency** for writes, especially when unsure whether a prior transaction committed.
- **Measure both retry success rates and retry costs:** latency, lock waits, pool usage, total attempts, and operations needing reconciliation.

A sound retry mechanism knows **when to retry, how long to wait, how to stagger attempts, and when to stop**. In Java's persistence layer, the value of retries lies in recovering from transient glitches while upholding business invariants, bounding response latency, and avoiding extra overload on storage systems.
