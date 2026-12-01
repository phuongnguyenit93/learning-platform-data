# Limiting Attempt Counts and Overall Time Budgets

Retries help an operation recover from transient errors such as deadlocks, serialization failures, or brief dependency disruptions. However, retries are only useful when bounded. If an application retries indefinitely, each request can hold resources for too long, lengthen queues, and put even greater pressure on the very system experiencing trouble.

A retry policy needs to control at least two things: **maximum attempts** and **overall time budget** (or deadline). The attempt limit bounds how many times an operation is executed. The time budget bounds the total elapsed time from start until success or failure, including each attempt's execution time, wait intervals between attempts, and application overhead.

For example, an order placement request has a `2-second` deadline and a maximum of `3 attempts` (including the first). If the first attempt takes `700 ms`, the second takes `600 ms`, and the backoff between them is `100 ms`, the application has only about `600 ms` left for the final attempt and overhead. You cannot start another attempt taking `1 second` and still claim to honor the `2-second` deadline.

## 1. Why Must Retries Be Bounded?

Some errors can resolve themselves if retried after a brief interval:

- The database selects a transaction as a deadlock victim.
- The DBMS rejects a transaction due to a serialization conflict.
- A connection temporarily resets or the pool has no connection ready yet.
- A downstream service returns `503 Service Unavailable` or reports temporary overload.
- An operation is rate-limited and indicates when it can be retried.

However, retrying also consumes resources: CPU, connections, threads, sockets, transactions, memory, and downstream service capacity. When a dependency is overloaded, many callers continuously retrying can drive load higher and make recovery harder.

Unbounded retries can cause:

- Requests holding threads or connections longer than necessary.
- Growing request queues, triggering timeouts in upstream layers.
- A brief incident turning into a retry storm.
- The same business operation executing multiple times if idempotency is missing.
- A request exceeding its useful lifetime while still running in lower layers.
- Multiple system layers retrying together, multiplying actual call counts exponentially.

Therefore, retries must be part of a bounded reliability policy, not a "try until it works" loop.

## 2. Distinguishing Attempts from Retries

Terminology must be clearly defined because configuration across libraries and frameworks can differ:

- **Attempt** is a single execution of the operation, including the first one.
- **Retry** is a subsequent re-execution after the first attempt.
- `maxAttempts = 3` typically means at most three attempts: the initial run plus two retries.
- `maxRetries = 3` typically means one initial run plus three retries, totaling four attempts.

Example:

```text
maxAttempts = 3

Attempt 1: initial execution -> transient error
Backoff
Attempt 2: first retry -> transient error
Backoff
Attempt 3: second retry -> success

Total attempts: 3
Total retries:  2
```

Do not name a configuration field simply `retries` without clarifying whether it counts the initial attempt or only re-executions. Document it clearly in docs, logs, and metrics. When switching retry libraries, verify the semantics of `maxAttempts`, `maxRetries`, `maxTries`, or equivalent settings.

The maximum attempt count is a **ceiling**, not a target to exhaust. If the operation succeeds on the first attempt, stop immediately. If an error cannot be resolved by retrying, also stop immediately even if attempts remain.

## 3. Overall Time Budget and Per-Attempt Timeout

These two time limits serve distinct roles:

- **Attempt timeout:** maximum duration allocated to a single execution. It prevents one attempt from hanging too long.
- **Overall deadline:** the latest point in time by which the entire operation must finish. It encompasses all attempts, backoff waits, and overhead.

Example of an API with a `2,000 ms` total budget, max `3` attempts, and max `800 ms` per-attempt timeout:

```text
Total deadline: 2,000 ms from request receipt

Attempt 1: max 800 ms
Backoff:   100 ms
Attempt 2: max 800 ms
Backoff:   200 ms
Attempt 3: only uses remaining time
```

You cannot rigidly add `800 + 100 + 800 + 200 + 800 = 2,700 ms` and call it a two-second policy. The final attempt must be capped by remaining time; if insufficient time remains for a meaningful attempt, the application should stop and return a timeout/deadline error.

### Computing Remaining Time

At the start, determine the deadline once:

```text
deadline = startTime + totalBudget
```

Before each attempt or wait, compute:

```text
remaining = deadline - now
```

Then:

```text
attemptTimeout = min(configuredAttemptTimeout, remaining)
```

If time must be reserved to serialize the response, roll back, or log, subtract that reserve from the budget available to attempts. Do not start a new attempt when `remaining` is exhausted or below the minimum time needed.

### Use a Monotonic Clock

To measure timeouts within a process, use a monotonic clock, such as `System.nanoTime()` in Java. This clock measures elapsed intervals and is unaffected by system time synchronization or wall-clock adjustments.

Avoid computing internal deadlines by comparing `System.currentTimeMillis()` against a start timestamp whenever possible; wall clocks can jump forward or backward. `Instant` suits calendar timestamps and logs, while `System.nanoTime()` suits measuring durations and in-process deadlines.

## 4. Backoff Between Attempts

If an error may be caused by a busy resource, retrying immediately often sends the caller straight back into the same bottleneck. **Backoff** is the waiting interval before the next attempt.

A common approach is exponential backoff:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Where:

- `d0` is the initial wait duration.
- `n` is the retry index, starting at `1`.
- `dmax` is the maximum wait cap.

Example with `d0 = 100 ms`, `dmax = 1,000 ms`:

| Retry number | Backoff before attempt |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,000 ms (cap reached) |
| 6 | 1,000 ms |

Backoff reduces retry frequency during prolonged failures. Yet if every client waits exactly `100 ms` and retries at the exact same instant, they can still form a synchronized load wave.

## 5. Jitter to Avoid Synchronized Retries

**Jitter** adds randomness to backoff durations so clients do not retry at the exact same moment.

A common choice is *full jitter*:

\[
d_n^{actual} \sim Uniform(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

With a `400 ms` backoff cap, each client picks a random duration from `0` to `400 ms`. This spreads requests out instead of clustering them at one point.

Illustrative example:

```text
Without jitter:
Client A: error -> wait 200 ms -> retry
Client B: error -> wait 200 ms -> retry
Client C: error -> wait 200 ms -> retry
                     ^ same instant

With full jitter:
Client A: error -> wait  35 ms -> retry
Client B: error -> wait 147 ms -> retry
Client C: error -> wait 192 ms -> retry
```

Another variant is *equal jitter*, which keeps half of the wait fixed and randomizes the remaining half. Regardless of variant, actual wait times must still stay within the overall deadline budget.

Jitter does not make errors disappear and does not replace attempt limits. It only lowers the probability of multiple callers creating a retry wave together.

## 6. Deciding Which Errors Are Retryable

Not every error improves by repeating the same operation. Classify errors based on database, driver, service, and business semantics.

| Error category | Should retry? | Typically appropriate handling |
|---|---|---|
| Deadlock victim | Usually yes | Roll back failed transaction and retry entire transaction within remaining budget. |
| Serialization failure | Usually yes | Start a new transaction, read a fresh snapshot, and re-run logic. |
| Lock timeout | Policy-dependent | Can retry if deadline and load permit; avoid rapidly hammering the same hot row. |
| Connection reset before sending request | Possible | Open a new connection and retry if the operation is safe. |
| Connection lost during commit | Outcome may be unknown | Check state via idempotency key or lookup mechanism; do not assume the transaction definitely rolled back. |
| Validation error | No | Fix input or return error to caller. |
| Unique constraint violation | Usually no | Handle as data/business conflict unless used as a specifically designed coordination mechanism. |
| Foreign key or CHECK violation | No | Fix data or business workflow. |
| Permission/authentication error | Not by retrying same credentials | Refresh credentials or return access error per policy. |
| SQL syntax/schema error | No | Fix code or schema. |
| Rate limit with `Retry-After` | Possible | Wait per server guidance if deadline and policy permit. |

The table above is a guideline, not a universal rule across all DBMSs. For instance, a unique error may arbitrate contention in an insert-if-absent flow; even then, handling usually means reading the winning state and proceeding per business rules, not repeating the same insert endlessly.

### When Do Retries Require Fresh Input Data?

For deadlocks or serialization failures, the transaction has been aborted or invalidated. A new transaction must be opened, fresh data read, and decisions recalculated. Re-running only the final SQL statement with values computed from an old snapshot can reintroduce logic errors.

For network errors, distinguish whether the operation was definitely not sent. If the server might have executed the request while the response was lost, resending could duplicate effects. This is an *ambiguous outcome* problem requiring idempotency or status lookup.

## 7. Retry the Entire Transaction, Not Just the Last Statement

A transaction often has a chain of dependencies:

```text
BEGIN
  read balance
  check sufficient balance
  write ledger
  debit account A
  credit account B
COMMIT
```

If a deadlock or serialization failure aborts the transaction, prior steps executed inside the transaction are no longer committed results. A proper retry must start a new transaction and re-run the entire logic, including reads, checks, and all updates.

Avoid:

```text
T1 reads balance = 100
T1 computes debit = 80
T1 hits deadlock and rolls back

Retry only the UPDATE statement with debit = 80
```

In the interval between attempts, another transaction may have modified the balance. The value `80` computed from the old snapshot may no longer be valid.

Prefer:

```text
Roll back old transaction
BEGIN new transaction
  read current balance
  re-check condition
  recompute allowable debit amount
  write ledger and update accounts
COMMIT
```

Each attempt must have a clear transaction boundary. Do not hold a failed transaction or connection during backoff; roll back and return the connection to the pool before sleeping.

## 8. Deadline Propagation Across Multiple Layers

A request may traverse multiple components:

```text
Client
  -> API Gateway
      -> Order Service
          -> Inventory Service
              -> Database
```

If each layer sets its own independent timeout without knowing the request's remaining time, total elapsed time can exceed the client's deadline. For instance, the gateway allows `2 s`, Order Service waits `2 s` on Inventory, and the database waits another `2 s`; the request can run far longer than the caller is willing to wait.

**Deadline propagation** passes the expiration timestamp or remaining time budget down to lower layers. Each layer may only consume the remaining time after subtracting overhead and reserve for returning results.

Example:

| Component | Allocated budget |
|---|---:|
| Entire request | 2,000 ms |
| API processing and response serialization | 200 ms reserve |
| Order Service | Max 1,800 ms |
| Inventory Service | Max 900 ms within remaining time |
| Database attempt | Must not exceed Inventory Service's remaining time |

Numbers only illustrate budget allocation. In practice, not all branches run sequentially; parallel calls must be budgeted along the critical path and shared deadline.

When calling external services, propagate an appropriate timeout/deadline via protocol or system-supported metadata. Lower layers should not start new work once the deadline has expired. If the caller cancels the request, lower layers should cancel cancelable work to avoid wasting resources.

## 9. Java Example: Retry with Attempt Limit and Deadline

The code below illustrates the general structure. `performOneAttempt` must ensure each execution runs in a new transaction and that the underlying call timeout is configured according to `attemptTimeout`.

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryPolicy {
    private RetryPolicy() {}

    public static <T> T execute(
            int maxAttempts,
            Duration totalBudget,
            Duration perAttemptTimeout,
            Duration initialBackoff,
            Duration maxBackoff,
            RetryableOperation<T> operation) throws Exception {

        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }

        long started = System.nanoTime();
        long budgetNanos = totalBudget.toNanos();
        long deadline = started + budgetNanos;

        Exception lastFailure = null;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new RetryDeadlineExceededException(lastFailure);
            }

            long attemptNanos = Math.min(
                    perAttemptTimeout.toNanos(), remaining);

            try {
                return operation.run(attempt, Duration.ofNanos(attemptNanos));
            } catch (Exception ex) {
                lastFailure = ex;

                if (!isRetryable(ex) || attempt == maxAttempts) {
                    throw ex;
                }

                remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    throw new RetryDeadlineExceededException(ex);
                }

                long cap = exponentialCapNanos(
                        initialBackoff.toNanos(),
                        maxBackoff.toNanos(),
                        attempt);
                long delay = ThreadLocalRandom.current().nextLong(cap + 1);

                if (delay >= remaining) {
                    throw new RetryDeadlineExceededException(ex);
                }

                try {
                    long millis = delay / 1_000_000;
                    int nanos = (int) (delay % 1_000_000);
                    Thread.sleep(millis, nanos);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }

        throw new RetryDeadlineExceededException(lastFailure);
    }

    private static long exponentialCapNanos(
            long initial, long maximum, int retryNumber) {
        long cap = initial;
        for (int i = 1; i < retryNumber && cap < maximum; i++) {
            if (cap > maximum / 2) {
                return maximum;
            }
            cap *= 2;
        }
        return Math.min(cap, maximum);
    }

    private static boolean isRetryable(Exception ex) {
        // Replace with specific database/driver error classifier.
        return ex instanceof TransientDatabaseException;
    }

    @FunctionalInterface
    public interface RetryableOperation<T> {
        T run(int attempt, Duration timeout) throws Exception;
    }
}
```

This is an illustrative skeleton, not a complete retry library. Production code must add exception types, passing timeouts down to JDBC/HTTP, handling `cap` equal to `Long.MAX_VALUE`, reserving time for cleanup/response, and policies when an operation does not support cancellation. `operation.run` must actually enforce the passed timeout; merely computing `attemptNanos` in the loop cannot automatically interrupt a hung JDBC call or HTTP request.

An important point in the example is that `maxAttempts` includes the initial run. `attempt == 1` is the initial execution; after an error on attempt 1, the next `attempt` is the first retry. Backoff only occurs between two attempts, never after the final attempt.

## 10. Designing Transaction Boundaries in Java and Spring

In Spring, ensure every retry runs in a new transaction. If `@Transactional` wraps the entire loop, attempts may share a transaction or persistence context already marked rollback-only, depending on proxy structure and invocation path.

A clear structure places one transactional execution in a separate bean/service, while the retry loop lives in an orchestrating layer:

```java
public Result processWithRetry(Command command) {
    return retryPolicy.execute(() -> transactionWorker.processOnce(command));
}
```

```java
@Service
public class TransactionWorker {
    @Transactional
    public Result processOnce(Command command) {
        // Re-read fresh data, re-check invariants,
        // write all changes within one transaction.
        return ...;
    }
}
```

Two separate beans ensure calls pass through the Spring proxy, creating a new transaction for each `processOnce` call per configured propagation. Calling another `@Transactional` method via `this.method()` within the same bean can bypass the proxy via self-invocation and fail to establish the expected transaction boundary.

If a transaction fails, let it terminate/roll back before backoff. Do not sleep while holding a connection or locks. When explicitly requiring `REQUIRES_NEW`, examine the impact on outer transactions and connection pools; do not add propagation settings just to make errors disappear.

## 11. Idempotency and Ambiguous Commit Outcomes

Limiting attempts and deadlines is not enough to guarantee an operation is safe to resend. Consider what happens if the server executed the operation but the response was lost.

Example:

```text
Client sends request to create payment
Server writes payment and COMMIT succeeds
Connection drops before response reaches client
Client does not know whether payment was created
Client resends request
```

If the second request creates a new payment, the customer could be charged twice. This is not a simple transaction rollback case; the commit outcome of the first request has become unknown to the caller.

One solution is an **idempotency key**. The client creates a stable key for a business intent and sends the same key across retries. The server stores the key along with the operation result inside the transaction. If it receives the same key again, the server returns the stored result instead of executing the operation again.

Example schema:

```sql
CREATE TABLE idempotency_records (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    response_body TEXT,
    status VARCHAR(20) NOT NULL
);
```

The server must ensure claiming the key, performing business changes, and storing the result are coordinated transactionally. If the same key is sent with a different payload, do not silently return the old result or execute a new request; report an inconsistent key usage error.

Idempotency keys do not automatically make every operation idempotent. They require unique scoping, retention duration, handling of in-flight requests, and recovery if a process crashes mid-way. For side effects outside the database, coordinate with an outbox or the receiving service's idempotency mechanism.

## 12. Do Not Let Multi-Layer Retries Multiply Call Counts

A system might have retries in the HTTP client, service, repository, and driver. If each layer allows three independent attempts, actual call counts can multiply.

Example of three layers each allowing up to `3` attempts:

```text
API retry:       up to 3 calls to Order Service
Order retry:     each calls Inventory up to 3 times
Inventory retry: each calls Database up to 3 times

Worst-case database calls: 3 × 3 × 3 = 27
```

This is how retry amplification drives heavy load spikes. Designate one layer to own retries for a specific error type, propagate deadlines downward, and let other layers surface errors cleanly. You can have low-level retries for very narrow connection errors and higher-level business retries, provided the combined budget and total call count are accounted for.

Do not wrap a transaction that already retries internally inside a blanket retry that ignores error types. If the lower layer already exhausted its budget and returned an error, an upper layer retrying again can blow past the deadline and multiply load.

## 13. Time-Based and Load-Based Retry Budgets

Beyond per-request limits, large systems may need a **retry budget** based on ratio or time window. For example, allow only a small percentage of requests in a minute to be retries. When the retry budget runs out, new requests fail fast or fall back instead of generating more load.

Distinguish:

- **Per-request attempt limit:** caps attempts for a single request.
- **Per-request deadline:** caps total elapsed time of a single request.
- **Service retry budget:** caps total retry volume a service may emit within a time window.
- **Rate limit/concurrency limit:** caps request rate or concurrent operations, applied to both initial requests and retries per policy.

A service-level retry budget prevents one failing dependency from dragging the entire system into a retry storm. Thresholds should be grounded in baselines and SLOs, tracked via metrics, and tuned with real data.

## 14. How Does a Circuit Breaker Differ from Retry?

Retries assume an error may be transient and try again after waiting. A **circuit breaker** tracks a dependency's error rate or timeouts and temporarily blocks new calls when the dependency appears unhealthy.

Common states:

- `CLOSED`: lets requests pass and monitors outcomes.
- `OPEN`: fails fast or falls back for a period, avoiding calling a failing dependency.
- `HALF_OPEN`: permits a limited number of probes to check whether the dependency has recovered.

A circuit breaker does not replace retries. A request may retry a transient error while the breaker is still `CLOSED`. If failures persist, the breaker can open and stop requests from continuing to try. Coordinate deadlines, retry budgets, and breakers to prevent building up huge queues.

Do not retry while a breaker is `OPEN`; such calls will be rejected immediately and only waste caller time and resources.

## 15. Observing and Logging Retries

Retries can hide transient errors if only final outcomes are recorded. Track both attempt counts and time consumed.

Useful metrics:

- Requests succeeding on attempt 1, 2, 3...
- Total retries by dependency and error type.
- Retry success rate versus failure rate.
- Actual backoff wait durations.
- Requests hitting the deadline before retrying.
- Requests stopping due to reaching `maxAttempts`.
- Requests rejected by retry budgets or circuit breakers.
- Counts of deadlocks, serialization failures, lock timeouts, and connection failures.
- Transaction duration and lock wait time.

Logs should include `requestId`/trace ID, attempt number, max attempts, error classification, remaining time, chosen backoff, and related dependency. Avoid logging sensitive payloads or credentials.

When observing, a high final success rate does not mean the system is healthy. If most requests succeed only after three retries, the dependency may be overloaded or contention may be high. Retries mask errors on the surface while still raising latency and cost.

## 16. How to Design a Retry Policy for an Operation

Before enabling retries, establish:

1. **Is the operation safe to repeat?** It may require an idempotency key, unique request ID, or redesigned transaction.
2. **Which errors are transient?** Classify deadlocks, serialization conflicts, lock timeouts, network errors, and business errors separately.
3. **Which layer retries?** Pick one primary owner to prevent retry amplification.
4. **What is the max attempt count?** Clarify whether it includes the initial attempt.
5. **What is the overall time budget?** Align with caller and dependency SLAs.
6. **What is the per-attempt timeout?** Never exceed remaining deadline time.
7. **How are backoff and jitter configured?** Set initial value, cap, and retry dispersion.
8. **Is there enough time left to retry?** Never start a futile attempt when the deadline is nearly expired.
9. **Is a new transaction created per attempt?** Roll back before backoff, re-read data, and recompute logic.
10. **What if the commit outcome is unknown?** Look up via idempotency key or business state.
11. **Are retry budgets and circuit breakers needed?** Especially when shared dependencies can overload.
12. **Which metrics prove the policy helps?** Monitor latency, attempt distribution, retry success, and final errors.

A good policy ends in one of three clear outcomes: success; non-retryable failure; or exhausted attempts/deadline/retry budget. Every branch must release transactions, connections, and held resources.

## 17. Conclusion

Attempt limits prevent an operation from looping forever; overall time budgets ensure all attempts and backoff waits stay within the time callers are willing to wait. Both limits must be applied together. Before each attempt, compute remaining time and cap the attempt timeout; between attempts, use exponential backoff with jitter when error type and deadline allow.

Only retry transient errors, and re-run the entire transaction in a new transaction when the previous one was aborted. Retries must be safe with idempotency, especially when commit outcomes are unknown. Avoid uncoordinated retries across multiple layers, consider retry budgets and circuit breakers when dependencies overload, and measure attempts, latency, and retry success rates. The goal is to recover within a controlled window and return a clear outcome when the operation cannot complete.
