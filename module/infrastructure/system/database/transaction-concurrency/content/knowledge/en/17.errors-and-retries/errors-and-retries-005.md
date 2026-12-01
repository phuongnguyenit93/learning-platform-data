# Exponential Backoff and Adding Jitter

When a request encounters a transient error, applications typically retry instead of failing immediately. However, if many clients retry right away, they can keep sending load at the exact moment the system is overloaded. Simultaneous retries increase request volume, prolong recovery time, and can create a feedback loop of overload.

**Exponential backoff** partially addresses this by progressively increasing the wait time between attempts. **Jitter** adds a random interval to the wait time so clients do not wake up and resend requests at the same instant. Both techniques are usually used together alongside attempt limits, deadlines, and rules defining which errors are retryable.

In database transaction processing, retries must also respect transaction boundaries. If the DBMS aborts a transaction due to a serialization failure or deadlock, the application usually needs to roll back and re-run the entire transaction inside a new transaction. Never merely resend the final UPDATE statement when earlier decisions relied on a stale snapshot.

## 1. Why Can Immediate Retries Make the System Worse?

Suppose a downstream dependency is overloaded or just restarted. A thousand clients send requests simultaneously and receive timeouts. If all of them retry immediately, the service receives another thousand requests right as it tries to recover.

A simple cascade can unfold:

1. The service slows down under high load.
2. Clients time out and retry immediately.
3. Retry requests add further load.
4. The service slows down even more, causing more clients to time out.
5. Clients keep retrying, creating another wave of load.

This phenomenon is commonly called a retry storm. If multiple clients share the same fixed retry schedule, they can also form synchronized bursts of requests, known as a thundering herd.

### Synchronized Retry Example

Suppose 500 workers hit errors at 10:00:00 and all wait exactly 2 seconds:

~~~text
10:00:00  500 workers receive errors
10:00:02  500 workers retry simultaneously
10:00:04  Failed workers retry simultaneously again
10:00:06  Another synchronized wave of requests
~~~

Even if the service has started recovering, bunched-up load waves can keep pushing it back into overload.

Jitter spreads retry timestamps across a time window, reducing load spikes caused by many clients acting in lockstep.

## 2. How Does Exponential Backoff Work?

Exponential backoff increases the wait duration after each failure. A basic formula:

\[
d_n = \min(d_{\max}, d_0 \times r^{n-1})
\]

Where:

- \(d_n\): wait duration before the \(n\)-th retry.
- \(d_0\): initial wait duration.
- \(r\): growth factor, typically greater than 1, such as 2.
- \(d_{\max}\): maximum wait duration.

Example:

- Initial wait is 200 ms.
- Growth factor is 2.
- Maximum cap is 5 seconds.

| Retry attempt | Wait time before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6 | 5,000 ms |
| 7 | 5,000 ms |

Wait time grows quickly in the initial attempts so the application stops hammering a failing service. Once it reaches the cap, it does not grow indefinitely.

### Choosing Initial Parameters

No single parameter set fits every system. Consider:

- Normal latency of the service.
- Typical time the service needs to recover.
- Upstream request deadline.
- Maximum number of retries.
- Number of clients that might retry concurrently.
- Impact of a repeated request on data.
- Retry policies of libraries, proxies, and message brokers.

An interactive user request with a tight deadline cannot wait for minutes. A background job can wait longer, yet still needs caps on total duration and attempt count.

## 3. What Is Jitter?

Jitter is randomness added to the retry schedule. Instead of every client waiting the exact same fixed interval, each client picks a wait time within an allowed range.

For example, exponential backoff yields a base wait of 4 seconds. With full jitter, each client picks a random value between 0 and 4 seconds. One client might retry after 0.6 seconds, another after 2.8 seconds. Retries no longer cluster on the same timestamp.

Jitter is helpful when:

- Multiple workers or clients can fail at the same time.
- Downstream systems have throughput limits.
- Instances start up or recover simultaneously.
- Multiple requests contend for the same hot resources.
- Retries are distributed across multiple machines or deployment zones.

Jitter does not replace retry limits, deadlines, or load-shedding mechanisms. It only disperses when retries are sent.

## 4. Common Jitter Strategies

There are multiple ways to combine backoff duration and random numbers. Choose one clear strategy rather than mixing arbitrary formulas across services.

### Full Jitter

Compute the capped backoff duration \(c_n\), then pick randomly:

\[
d_n \sim U(0, c_n)
\]

where:

\[
c_n = \min(d_{\max}, d_0 \times r^{n-1})
\]

Each retry picks randomly from 0 up to the current backoff cap.

Example:

| Retry attempt | Max backoff cap | Possible selection range |
|---:|---:|---:|
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1,600 ms | 0–1,600 ms |
| 5 | 3,200 ms | 0–3,200 ms |

Full jitter generally flattens load peaks significantly when very many clients retry together. In return, some clients may pick a very short wait even on later attempts with a large backoff cap.

### Equal Jitter

Split the backoff duration into one fixed half and one random half:

\[
d_n = \frac{c_n}{2} + U(0, \frac{c_n}{2})
\]

If the backoff level is 4 seconds, the wait falls between 2–4 seconds. This strategy preserves a minimum waiting period, avoiding cases where full jitter picks a value very close to 0.

### Decorrelated Jitter

Decorrelated jitter uses the previous wait time to generate the next wait time. A common form:

\[
d_n = \min(d_{\max}, U(d_0, 3 \times d_{n-1}))
\]

The first wait uses \(d_0\); subsequent waits pick randomly based on the previous wait time, then cap at \(d_{\max}\).

This strategy produces a less synchronized sequence of wait times. Unlike full jitter, the new retry time depends on the previous value, so the request or operation needs to retain backoff state.

### Comparison

| Strategy | General formula | Characteristics |
|---|---|---|
| Fixed backoff | \(d_n = d_0\) | Easy to implement, but clients easily synchronize |
| Exponential without jitter | \(d_n = \min(d_{\max}, d_0r^{n-1})\) | Intervals grow, yet concurrent clients still retry together |
| Full jitter | \(U(0,c_n)\) | Wide dispersion, lowers peak load |
| Equal jitter | \(c_n/2 + U(0,c_n/2)\) | Guarantees a minimum wait time |
| Decorrelated jitter | \(U(d_0,3d_{n-1})\), capped | Depends on previous wait, disperses across sequences |

No strategy is universally optimal. Full jitter is a practical default for many distributed workloads; equal jitter helps when a minimum wait interval is desired; decorrelated jitter fits when retry schedules should disperse based on prior state. Measure actual load and latency rather than choosing from formulas alone.

## 5. Pseudocode Implementation Example

The following pattern illustrates full jitter with a finite number of attempts:

~~~text
base_delay = 200 milliseconds
max_delay = 5 seconds
multiplier = 2
max_attempts = 6

for attempt from 1 to max_attempts:
    result = call_service()

    if result is success:
        return result

    if error is not retryable:
        raise error

    if attempt == max_attempts:
        raise retry_exhausted

    cap = min(max_delay, base_delay * multiplier^(attempt - 1))
    delay = random_duration(0, cap)

    sleep(delay)
~~~

This is pseudocode. In production code:

- Use a random number generator appropriate for the runtime environment.
- Use numeric duration types large enough so multiplication does not overflow.
- Cap the wait duration before converting to the timer library's integer type.
- Do not hold database transactions open while sleeping.
- Cancel sleeping when the request is canceled or the deadline expires.
- Record the attempt number and actual wait duration for observability.

### Illustrative Python Example

~~~python
import random
import time

def retry_with_full_jitter(
    operation,
    max_attempts=6,
    base_delay=0.2,
    max_delay=5.0,
):
    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except TemporaryError:
            if attempt == max_attempts:
                raise

            cap = min(
                max_delay,
                base_delay * (2 ** (attempt - 1)),
            )
            delay = random.uniform(0.0, cap)
            time.sleep(delay)
~~~

TemporaryError is a hypothetical exception type in this example. Applications must substitute actual retryable exceptions. Never catch every exception and retry, because validation errors, authorization failures, SQL syntax bugs, or invalid data will not resolve themselves by waiting.

A production pattern also needs deadlines, cancellation, retry budgets, error classification, and idempotency protection.

## 6. Capped Backoff and Total Time Limits

With plain exponential backoff, wait times can grow huge. It must be capped by \(d_{\max}\).

Beyond capping individual waits, enforce an **overall deadline**. For instance, suppose a request has an 8-second deadline. Even if the next retry has a valid 5-second backoff, if only 1 second remains before the deadline, do not sleep for 5 seconds only to send an already-expired request.

Decision pattern:

~~~text
remaining = deadline - now

if remaining <= 0:
    stop retrying

delay = calculate_backoff_with_jitter(attempt)

if delay >= remaining:
    stop retrying or wait only if policy explicitly allows it

sleep(delay)
call operation with remaining timeout
~~~

Deadlines should be propagated across call layers. If an API gateway has a 10-second timeout but a downstream service retries for 30 seconds on its own, downstream work may keep running after the caller has already given up.

### Total Wait Time

With exponential backoff without jitter, total wait time before attempts equals the sum of \(d_n\). For example, with base 200 ms, multiplier 2, cap 5 seconds, and 6 attempts:

- Before attempt 2: 0.2 seconds.
- Before attempt 3: 0.4 seconds.
- Before attempt 4: 0.8 seconds.
- Before attempt 5: 1.6 seconds.
- Before attempt 6: 3.2 seconds.

The maximum total wait time in this schedule is 6.2 seconds, excluding the execution time of each attempt. If each service call also has a 2-second timeout, total elapsed time can exceed 10 seconds. Account for both waiting time and execution time.

## 7. Retry Budgets Prevent Retries from Exhausting System Capacity

Capping retries per request is necessary but not sufficient. If initial request volume is very high, each request can still generate multiple extra attempts.

A retry budget limits the total load generated by retries over a period of time. Examples:

- Allow at most 10% of initial requests to become retries within a time window.
- Cap concurrent retries for a dependency.
- Use a token bucket to issue retry quotas.
- When the budget is exhausted, return an error or enqueue the work instead of continuing to retry.

A retry budget needs a clear scope: per service, dependency, tenant, or job type. If every instance keeps its own independent budget, total load still scales with instance count. A distributed budget or gateway-level limit may be needed if system-wide control is required.

### Token Bucket Example

Suppose a bucket holds 100 tokens and refills at 10 tokens per second. Each retry consumes one token. When the bucket runs empty, requests cannot retry immediately; the application returns a retryable error or moves work to an appropriate queue.

A token bucket rate-limits retries over time. It differs from max_attempts: max_attempts bounds a single operation, whereas a budget bounds aggregate retry load across many operations.

## 8. Retry Only Transient Errors

Retries only help if the error is likely to clear after a short interval. Classify errors before implementing retries.

| Error category | Examples | Handling approach |
|---|---|---|
| Transient errors | Connection reset, service unavailable, certain timeouts | Can retry if the operation is safe |
| Concurrency conflicts | Deadlock, serialization failure | Roll back and retry entire transaction if business logic allows |
| Load limits | HTTP 429, throttling | Honor Retry-After if present, combined with backoff and jitter |
| Transient server errors | HTTP 502, 503, 504 | Can retry per policy and deadline |
| Auth/permission errors | HTTP 401/403, database permission denied | Do not retry indefinitely; fix credentials/permissions |
| Data/business errors | Validation error, insufficient balance, business unique conflict | Return error or invoke alternate handling |
| Programming errors | SQL syntax error, bad mapping, invalid null | Do not retry; fix code |

Some error codes have context-dependent semantics. For example, HTTP 409 can be a business conflict requiring user resolution, or a state that can be retried later. Do not decide retries solely from generic HTTP codes; rely on the API contract.

### Retry-After

If a server returns HTTP 429 or 503 with a Retry-After header, the client should treat it as the server's suggested wait hint. The value can be a number of seconds or an HTTP-date.

Requirements:

- Parse the format correctly.
- Do not retry before the server-requested time.
- Combine with the deadline and retry budget.
- Add jitter after the minimum time if many clients may receive the same Retry-After.
- Cap the wait duration according to client policy and deadline.

If Retry-After exceeds the request's deadline, terminate the current request instead of holding it uselessly. For background jobs, re-enqueue the message with a scheduled future execution time if the system supports it.

## 9. Retrying Database Transactions

Deadlocks and serialization failures are two common examples of retryable errors. However, an aborted transaction must be re-run inside a new transaction.

Example of transitioning an order's state:

~~~sql
BEGIN;

SELECT status
FROM orders
WHERE order_id = 42;

-- Check current status and business conditions.

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 42;

INSERT INTO order_events (order_id, event_type)
VALUES (42, 'CONFIRMED');

COMMIT;
~~~

If the DBMS returns a serialization failure or deadlock, the application should not retry only the final INSERT or UPDATE. It needs to roll back and re-run the entire transaction:

1. Start a new transaction.
2. Re-read the order status.
3. Re-validate business conditions.
4. Perform the update and write the event.
5. Commit.

The new snapshot may yield a different result. For example, another request may have canceled the order while the first transaction was aborted. The retry must observe the CANCELLED status and must not proceed with confirming the order.

### Transaction Retry Pseudocode

~~~text
for attempt in 1..MAX_ATTEMPTS:
    begin new transaction

    try:
        read current rows
        validate business rules
        apply updates
        write database events
        commit
        return success

    catch retryable database conflict:
        rollback
        if no attempts remain:
            return retryable failure
        sleep(exponential_backoff_with_jitter(attempt))

    catch permanent error:
        rollback
        raise error
~~~

Do not hold an old transaction or errored connection while sleeping. In some DBMSs, a failed transaction cannot execute another SQL statement until it is rolled back.

### Do Not Retry Every Database Error

Some examples:

- PostgreSQL SQLSTATE **40001**: serialization failure, typically retry entire transaction.
- PostgreSQL SQLSTATE **40P01**: deadlock detected, typically roll back then retry transaction.
- MySQL InnoDB error **1213**: deadlock victim, transaction rolled back; can retry.
- SQL Server error **1205**: deadlock victim; can retry transaction.
- Oracle **ORA-00060**: deadlock detected; handle transaction state per Oracle semantics.
- Unique constraint violation: usually a data or business conflict; blind retries will repeat the same error.
- Check constraint violation: usually invalid data or logic; waiting and retrying will not make the condition valid.

Exact error codes and rollback scopes depend on the DBMS, driver, and configuration. Classify using driver error codes, check transaction state, and roll back properly.

## 10. Idempotency: An Essential Requirement Before Retrying

An idempotent operation can be executed multiple times with a business outcome equivalent to executing it once. For example, setting a resource's status to DISABLED can be idempotent if the operation merely sets the target state. However, adding 10 to a balance is not idempotent: resending it adds 10 again.

If the client times out after the server already committed, the client does not know whether the operation succeeded. A retry could execute the same business operation a second time.

### Using an Idempotency Key

The client sends a unique request identifier:

~~~http
POST /payments
Idempotency-Key: 7f9b7f0e-...
Content-Type: application/json
~~~

The server stores the key alongside the processing result. If the same key is sent again:

- If the request already finished, return the stored result.
- If the request is in progress, return an appropriate status or let the client wait.
- If the key is reused with a different payload, reject per the API contract.
- If never processed before, execute and store the result within the appropriate transaction mechanism.

Idempotency keys need clear scope and retention periods. If keys are purged too early, old requests might be re-executed after the idempotency record disappears.

### External Side Effects Outside the Database

Emails, payment gateway calls, or published messages do not automatically roll back with a database transaction. If a side effect occurs and then the transaction rolls back, a retry could trigger the side effect again.

A common approach is the transactional outbox:

1. Inside the database transaction, update business data and write an event to the outbox.
2. Commit.
3. A worker reads the outbox and dispatches the event to external systems.
4. The worker marks the event as processed idempotently.

Transaction retries must not send emails or publish messages directly before commit if you want to avoid duplicate side effects or side effects for uncommitted data.

## 11. Avoiding Simultaneous Retries Across Multiple Layers

A request may travel through a frontend, API gateway, service A, service B, database driver, and message broker. If every layer retries multiple times, actual call counts can multiply.

For example, three layers each retrying up to 3 times can generate up to \(3^3 = 27\) calls at the deepest layer in a worst-case scenario.

Designate a single layer responsible for retrying each error category. Other layers can enforce timeouts, circuit breakers, or propagate errors upward instead of adding extra retries.

Align on:

- Overall deadline.
- Maximum number of attempts.
- Retry budget.
- Retryable error types.
- Idempotency key or operation ID.
- Which layer owns retry logic.
- How attempts are logged for observability.

## 12. Combining Backoff with Circuit Breakers and Concurrency Limits

Backoff delays the next attempt, yet when a dependency fails over an extended period, new requests keep arriving. A circuit breaker can temporarily pause calls to a dependency when error rates exceed a threshold:

- **Closed**: allow requests through and track errors.
- **Open**: fail fast or switch to a fallback during the cooldown period.
- **Half-open**: allow a few probe requests through to check whether the service has recovered.

Backoff and jitter help space out retries when the circuit breaker permits attempts. Concurrency limits or bulkheads prevent a failing dependency from consuming all threads, connections, or workers of other services.

Avoid having each retrying request sleep while holding a valuable thread for long periods if the system can use a scheduler or queue to reschedule work.

## 13. How to Test Retries and Jitter

Good tests must verify both retry timing and operation correctness.

### Testing Formulas and Bounds

- Backoff grows by the configured factor.
- Values never exceed max_delay.
- Jitter stays within allowed bounds.
- The final attempt does not trigger an unnecessary sleep afterward.
- Deadlines stop requests from continuing once time expires.
- Calculations do not overflow for large attempt numbers.

### Testing Retry Timing Dispersion

Use hundreds of simulated workers receiving errors at the same timestamp. Record when they retry and bucket them by time intervals.

Compare:

- Fixed backoff.
- Exponential backoff without jitter.
- Full jitter.
- Equal jitter or decorrelated jitter.

The expected outcome is that jitter lowers the peak request spike concentrated at one point in time. Timestamps do not need to be perfectly uniform; what matters is avoiding a synchronized retry wave.

### Testing Error Classification

- Transient errors are retried.
- Validation errors are not retried.
- Authentication errors are not continuously retried.
- HTTP 429/503 honor Retry-After.
- Deadlock/serialization failures retry the entire transaction.
- Unique/check constraint violations are handled according to business rules.

### Testing Idempotency and Lost Connections

Simulate a scenario where the DB commit succeeds but the response is lost. Resend with the same idempotency key and verify no extra payment, order, or side effect is created.

### Testing Cancellation

When the caller cancels the request or the deadline expires, retry timers must stop. Do not keep sending background requests if the operation is no longer permitted to continue.

## 14. Observing Retries in Production

Retries can hide transient errors, yet they can also increase latency and consume capacity. Measure:

- Initial request count and retry request count.
- Retry rate per dependency and endpoint.
- Distribution of attempt counts.
- Actual backoff wait durations.
- Retry budget exhaustion counts.
- Post-retry success rate.
- Failure rate after exhausting attempts.
- Deadline exceeded and cancellation counts.
- Database deadlock/serialization failures.
- p50/p95/p99 latency and throughput.
- Duplicate operations prevented or idempotency conflicts.

Logs should capture operation/request ID, attempt number, error category, chosen delay, dependency, and outcome. Do not log auth tokens, payment details, or sensitive payloads solely for retry diagnostics.

If retry rates spike suddenly, investigate root causes such as overloaded dependencies, exhausted connection pools, lock contention, or overly aggressive timeouts. Increasing max_attempts can add heavier load without fixing the underlying failure.

## 15. Reference Configuration and Tuning

A reference configuration for an internal service request with a short deadline:

| Parameter | Illustrative value |
|---|---:|
| Max attempts (including initial) | 4 |
| Initial backoff | 100 ms |
| Multiplier | 2 |
| Backoff cap | 1 second |
| Jitter | Full jitter |
| Per-call timeout | 500 ms, tuned per dependency |
| Overall deadline | 3 seconds |
| Retry budget | Bounded per service/dependency |
| Retry condition | Transient errors and safe operations only |

These are illustrative values only. Tune them based on SLAs, actual latency, dependency recovery time, client count, and per-call cost.

For background jobs, longer backoff caps and deadlines can be used, along with re-enqueueing messages with a next-execution timestamp instead of keeping workers asleep. For database transactions, retries must open a new transaction and never hold locks while waiting.

## 16. Controlled Retry Design Process

1. **Define the operation**: know which data changes or side effects a request can produce.
2. **Classify errors**: only retry transient errors or conflicts permitted by the contract.
3. **Ensure idempotency**: use idempotency keys, conditional updates, or equivalent mechanisms.
4. **Choose backoff**: set base delay, multiplier, and cap based on SLA.
5. **Add jitter**: choose full/equal/decorrelated jitter and use an appropriate random source.
6. **Set max attempts and deadline**: account for both execution and waiting times.
7. **Set a retry budget**: bound extra load on dependencies.
8. **Pick a single retry layer**: avoid multiplying attempts across multiple layers.
9. **Handle cancellation and Retry-After**: respect signals from callers/servers.
10. **Test and measure**: simulate concurrent clients, transient errors, DB conflicts, and lost responses.

Exponential backoff spaces attempts progressively farther apart; jitter spreads retry timing across clients. Combining both techniques with attempt limits, deadlines, retry budgets, and idempotency enables applications to recover from transient errors without creating a synchronized load spike. For database transactions, the core rule is to roll back failed transactions, wait outside the transaction, and re-run the entire logic on a fresh snapshot.
