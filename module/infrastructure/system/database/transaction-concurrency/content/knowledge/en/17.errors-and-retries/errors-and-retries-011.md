# Avoiding Retry Storms When Many Requests Contend for the Same Resource

When multiple transactions update the same row, account, unique key, or hot resource concurrently, some transactions can get blocked, deadlocked, or fail due to concurrency conflicts. Applications often retry failed operations to finish the work. However, if every request retries immediately, they can all return at the same instant, keep contending, and trigger a **retry storm**.

A retry storm creates a negative feedback loop: high load increases conflicts; conflicts cause more requests to fail; failed requests retrying together add more load; the added load causes even more conflicts. The database may receive far more execution attempts than the original business requests, while the successful commit rate drops.

To prevent this, combine multiple layers of defense: retry only recoverable errors, retry the entire appropriate transactional unit, use backoff with jitter, bound attempt counts and overall duration, control concurrency, reduce contention on hot resources, and ensure operations are idempotent. Retry is a bounded recovery mechanism, not a substitute for proper transaction design or fixing root causes.

## 1. How Does a Retry Storm Form?

Suppose an `account` row has its balance updated by many requests. Within a short interval, 100 requests read the same version and attempt updates. Some succeed; the rest encounter optimistic conflicts, deadlocks, or lock timeouts.

If all failed requests immediately re-run, they generate additional reads and writes against the exact same hot row. New requests also keep arriving while old ones retry. The system processes far more attempts without increasing completed business work proportionally.

```text
High initial load
      |
      v
Many transactions contend for same row/lock
      |
      v
Deadlocks, lock timeouts, or optimistic conflicts
      |
      v
Requests retry nearly simultaneously
      |
      v
Reads and writes spike sharply
      |
      v
Contention rises, latency rises, more requests time out
      |
      +-------------------- loop back to retry ----------------+
```

This is a form of **thundering herd**: many clients wake up or react to an event together and hit the same resource in the same time window. In a database, that resource may be a row, an index key, a table, a connection pool, or the overloaded database itself.

### 1.1. Execution Amplification Example

Suppose 100 initial requests send an update operation simultaneously. If 60 requests fail and each retries up to three times, the database can receive up to 180 extra attempts for the same batch of business work. If those retries also fail, the extra load produces no useful work.

| Phase | Business requests still needing completion | Attempts generated |
|---|---:|---:|
| Initial | 100 | 100 |
| After first attempt | 60 failed | Up to 60 retries |
| After second attempt | Suppose 40 fail again | Up to 40 retries |
| After third attempt | Some still fail | Continues generating load until hitting limit |

This is only an illustrative example. Actual amplification depends on conflict rates, retry counts, how many layers retry in the system, and incoming new request volume during that time.

## 2. Not Every Error Should Be Retried

Retries only help if the error has a chance of clearing when the transaction re-runs after a pause or against fresh state. Retrying a deterministic failure only increases load and latency.

Errors can be grouped as follows:

| Error category | Examples | Typically appropriate action |
|---|---|---|
| Recoverable concurrency conflict | Deadlock victim, serialization failure, optimistic version conflict | Roll back, re-read data, and perform bounded retry of entire transaction |
| Temporarily busy resource | Lock timeout, concurrency limit, pool temporarily out of slots | Can retry after backoff if deadline remains and error is genuinely transient |
| Business rule violation | Insufficient balance, out of stock, disallowed state transition | Return business outcome; do not retry unconditionally |
| Data or statement error | Type mismatch, syntax error, missing column | Fix application or data; retrying does not solve it |
| Constraint violation due to conflicting values | Unique key already exists, invalid foreign key | Handle per business logic; only retry if design confirms a recoverable race |
| Connection error or ambiguous commit outcome | Connection lost while sending COMMIT or before receiving response | Determine outcome via idempotency key/transaction status before resending effects |

A unique violation may be a true business error, such as a user registering an already existing email. In a "create record if absent" flow, the same error might reflect two racing transactions; the application needs to read the existing record and decide per business rules. Never put all constraint errors into a generic retry list.

### 2.1. Some Common Error Codes

Error codes depend on the DBMS and driver. Examples:

| DBMS | Error | Common code | Suggested handling |
|---|---|---|---|
| PostgreSQL | Serialization failure | SQLSTATE `40001` | Roll back and retry entire transaction with fresh snapshot |
| PostgreSQL | Deadlock detected | SQLSTATE `40P01` | Transaction aborted; retry entire unit if operation is safe |
| PostgreSQL | Lock not available | SQLSTATE `55P03` | May be `NOWAIT`/lock timeout; retry only if policy allows and deadline remains |
| MySQL InnoDB | Deadlock found | Error 1213 | Transaction rolled back; bounded retry of entire transaction |
| MySQL InnoDB | Lock wait timeout exceeded | Error 1205 | Check config and rollback scope; do not assume earlier statements all rolled back the same way |
| SQL Server | Deadlock victim | Error 1205 | Retry victim transaction after backoff |
| SQL Server | Lock request timeout | Error 1222 | Inspect blocker and timeout; bounded retry if appropriate |
| Oracle | Deadlock detected | ORA-00060 | Handle transaction state and retry appropriate unit of work |
| Oracle | Cannot serialize access | ORA-08177 | Retry transaction per Serializable rules |

These are common examples, not an exhaustive classification table for every version and driver. Applications should classify using structured error codes (SQLSTATE/vendor code), not by searching for substrings in error messages.

## 3. Retry the Right Unit: The Entire Transaction

When a transaction becomes a deadlock victim or hits a serialization failure, prior decisions may have relied on a snapshot or state that is no longer valid. Re-running only the final statement is usually wrong.

Example:

```sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42;

-- Application computes new balance based on the value just read.

UPDATE account
SET balance = :new_balance
WHERE account_id = 42;

COMMIT;
```

If the transaction fails due to a serialization conflict, the application needs to roll back, start a new transaction, re-read the balance, and recompute the decision. Retrying only the `UPDATE` with `new_balance` calculated from the old read can write a result no longer valid for the new state.

```text
One attempt:
  BEGIN
    Read state
    Check business rules
    Calculate result
    Write data
  COMMIT

If retryable error:
  ROLLBACK old transaction
  Wait backoff
  Start new transaction
  Re-read, re-check, recompute, and rewrite
```

Ensure the old transaction was rolled back or the connection returned to a clean state before starting the next attempt. Never reuse a transaction in an aborted state.

### 3.1. Distinguishing Transaction Retry from Request Retry

An HTTP request may contain multiple operations: database writes, sending emails, calling payment services, and emitting events. Not the entire request can be arbitrarily re-run.

Normally, only the database unit of work can be re-run in a new transaction. External side effects require idempotency or a separate protocol to avoid double execution. If the application retries the whole request without protection, an email or payment call could be sent twice even if the prior database transaction had already committed.

## 4. Exponential Backoff: Creating Growing Pauses

Backoff is the waiting interval before trying again. With exponential backoff, the wait grows with the failure count so clients stop hammering a busy resource continuously.

A capped exponential backoff formula:

\[
cap_n = \min(maxDelay, baseDelay \times 2^{n-1})
\]

Where:

- `baseDelay` is the initial waiting interval.
- `n` is the retry attempt index, starting at 1.
- `maxDelay` caps the maximum wait duration.

Example with `baseDelay = 100 ms` and `maxDelay = 2 s`:

| Retry number | Max wait before adding jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 onward | 2,000 ms |

Backoff slows retry cadence during repeated failures. However, if every client uses the exact same deterministic wait schedule, they can still retry together after 100 ms, and again together after 200 ms. Therefore, backoff usually needs to be paired with jitter.

## 5. Jitter: Breaking Synchronization Across Clients

Jitter adds variation to waiting intervals so clients do not wake up at the exact same instant.

### 5.1. Full Jitter

With full jitter, pick randomly from 0 up to the current backoff cap:

\[
delay_n \sim Uniform(0, cap_n)
\]

Pseudocode example:

```text
cap = min(max_delay, base_delay * 2^(attempt - 1))
delay = random(0, cap)
wait(delay)
```

Full jitter disperses retry timestamps effectively and is usually a good default when many clients contend for the same resource.

### 5.2. Equal Jitter

Equal jitter keeps half of the wait fixed and randomizes the remaining half:

```text
cap = min(max_delay, base_delay * 2^(attempt - 1))
delay = cap / 2 + random(0, cap / 2)
```

This avoids cases where some clients retry almost immediately, though it disperses timestamps across a narrower window than full jitter.

### 5.3. Decorrelated Jitter

Decorrelated jitter computes the next wait based on the previous wait:

```text
delay = min(max_delay, random(base_delay, previous_delay * 3))
```

Initialize `previous_delay` sensibly and ensure the upper bound is never less than the lower bound. This creates less synchronized delay sequences and can suit long-lived clients.

### 5.4. Illustrating Retry Timing

```text
Without jitter:
Client A: 100 ms ---- 200 ms -------- 400 ms
Client B: 100 ms ---- 200 ms -------- 400 ms
Client C: 100 ms ---- 200 ms -------- 400 ms
          ^ all retry at identical marks ^

With full jitter:
Client A:  35 ms -------- 170 ms ------------ 290 ms
Client B:  82 ms ----- 110 ms -------------------- 360 ms
Client C:  12 ms ------------ 245 ms -------- 315 ms
          attempts dispersed across time
```

Numbers are illustrative only. Random number generators should be sound enough to disperse clients; avoid using the exact same fixed seed across all processes if it causes identical retry schedules.

## 6. Bounding Attempt Counts and Total Retry Duration

Unbounded retries can cause requests to hold resources for a long time, retain connections, or keep generating load after users have stopped waiting. Bound both attempt counts and total elapsed time.

Example policy:

- At most 3 retries after the initial attempt.
- Total retry time must not exceed the request's remaining deadline.
- Maximum backoff of 2 seconds.
- Do not start a new attempt if remaining time is insufficient for a reasonable transaction.
- When budget runs out, return a retryable error or unknown status per API contract.

A general algorithm:

```text
deadline = request_deadline
attempt = 0

while true:
    if now() >= deadline:
        return deadline_exceeded

    try:
        return run_one_transaction_attempt()
    catch error:
        if not is_retryable(error):
            throw error

        if attempt >= MAX_RETRIES:
            return retry_exhausted

        cap = min(MAX_DELAY, BASE_DELAY * 2^attempt)
        delay = random(0, cap)

        if now() + delay >= deadline:
            return deadline_exceeded

        rollback_if_needed()
        wait(delay)
        attempt += 1
```

In production code, `run_one_transaction_attempt()` must manage begin/commit/rollback and release connections. Never sleep while still holding a transaction or lock. `deadline` must use a monotonic clock to measure durations, avoiding skew if the system wall clock shifts.

## 7. Retry Budget: Bounding Total Load Generated by Retries

Capping retries per request is necessary but insufficient. With millions of concurrent requests, three retries per request can still generate enormous load.

A **retry budget** limits the total number of retries a service or client group may emit over a period of time. For example, allow at most 10 retries per 100 initial requests in an observation window, or cap the ratio of retries to fresh requests.

Common implementations:

- Token bucket issuing tokens for retries; retries only proceed when tokens remain.
- Limiting concurrent retries per service or partition.
- Reducing or pausing non-essential retries when error rates cross a threshold.
- Reserving dedicated retry budget for critical operations with tight deadlines.
- Monitoring the retry-to-original-request ratio to spot amplification.

Retry budgets should be coordinated across layers. If an API gateway, business service, repository, and driver each retry three times independently, one request can trigger far more database executions than intended.

## 8. Avoiding Nested Retries and Attempt Multiplication

A common design flaw is multiple layers owning independent retry policies:

```text
HTTP client: retry up to 3 times
  Service: retry transaction up to 3 times
    Repository: retry statement up to 3 times
      Driver: retry connection or internal operations
```

If each layer tries independently, execution counts multiply. Three layers with three attempts each can generate up to 27 downstream calls for a single logical operation, excluding internal driver retries.

Designate a single layer to own retries for each error type. For example, the transaction layer knows the whole unit of work and can safely retry after deadlocks/serialization failures; the HTTP layer handles connection or service errors per contract; the driver handles narrow transport errors it can definitively identify.

Other layers should propagate structured errors upward to the retry-owning layer rather than retrying the same operation themselves. If multi-layer retries are unavoidable, budget jointly and bound total end-to-end attempts.

## 9. Deadlines and Timeouts Must Be Coordinated

Statement timeouts, lock wait timeouts, connection timeouts, and request deadlines are distinct limits. Without coordination, a request can continue retrying after the client has already timed out.

Examples:

| Limit | Purpose |
|---|---|
| Connection timeout | Bounds time to acquire or establish a connection |
| Lock timeout | Bounds time waiting for a lock |
| Statement timeout | Bounds execution time of a statement |
| Transaction timeout (if DBMS supports) | Bounds transaction lifetime |
| Request deadline | Bounds total time the caller waits for a result |
| Retry budget/deadline | Bounds duration and count of retries |

Limits must align. If a request has 300 ms left while each attempt's lock timeout is 5 seconds, an attempt can blow past the deadline. The application needs to pass remaining time down to the database layer and set appropriate timeouts.

Once the deadline expires, stop starting new work, safely cancel or roll back any running transaction, and release the connection. Canceling at the HTTP layer does not automatically guarantee the database statement stopped; verify driver and DBMS cancellation mechanisms.

## 10. Do Not Sleep Inside Transactions or Hold Connections During Backoff

Backoff must happen after the failed transaction has rolled back and the connection has been returned to the pool if no longer needed.

Mistake:

```text
BEGIN
UPDATE ...
Receive conflict error
SLEEP 1 second
Retry statement in the same transaction
```

The transaction might be in an aborted state or still holding locks/resources. Sleeping inside a transaction extends connection, snapshot, and lock hold times, worsening contention.

General correct flow:

```text
BEGIN
  Execute entire unit of work
COMMIT

If retryable error:
  ROLLBACK
  Return connection to pool
  Wait backoff outside transaction
  Acquire clean connection
  Start new transaction
```

If a driver manages transactions automatically, understand connection state after errors. Some DBMSs mark the whole transaction aborted; some errors roll back only a statement or savepoint depending on mode. Retry policies must match actual semantics.

## 11. Limiting Concurrency Before Requests Hit the Database

Backoff slows retries after failures. **Admission control** and concurrency limits reduce how many requests can enter the contested zone simultaneously.

For example, if a database can efficiently process only 50 update transactions on a hot resource group, letting 2,000 concurrent requests hammer the same row does not multiply throughput by 40. It only lengthens queues, lock waits, and timeouts.

Options include:

- Semaphores or bulkheads to cap concurrent transactions on a resource group.
- Bounded queues to absorb brief bursts.
- Rate limits per tenant, account, or resource key.
- Capping concurrent workers updating the same partition.
- Load shedding: failing non-essential requests early when the system is already overloaded.
- Appropriately sized connection pools to avoid opening too many concurrent connections.

Concurrency limits should match actual database capacity and contention levels. An oversized connection pool forces the database to schedule too many concurrent transactions; an undersized pool queues requests at the application layer. Measure queue waits, active DB sessions, lock waits, and throughput to tune.

### 11.1. Limiting by Resource Key

If contention centers on `account_id = 42`, service-wide concurrency limits may be insufficient. Operations sharing the same logical key can be serialized while allowing other accounts to run in parallel.

```text
Partition/queue by account_id:

account 42:  request A -> request B -> request C
account 77:  request D || request E
account 91:  request F || request G
```

This is a form of per-key serialization. It reduces concurrent transactions fighting over a hot row, though every write path for that resource must go through the same coordinator. With multiple application instances, an in-memory semaphore in one instance cannot coordinate system-wide; use shared queues/partitions or an appropriate distributed locking mechanism.

## 12. Reducing Contention in the Data Model Itself

A retry storm often indicates a resource experiencing heavy contention. Beyond tuning retries, examine whether fewer transactions can write to the same hot spot.

### 12.1. Using Atomic Updates Instead of Read-Modify-Write

Instead of reading a value in the application, computing, and writing back, let the database perform an atomic update:

```sql
-- Application-side read-modify-write creates a wider contention window:
SELECT quantity FROM inventory WHERE product_id = 42;
-- Application computes quantity - 1 then runs UPDATE.

-- Conditional atomic update:
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;
```

The application checks the affected row count. If 0, the product does not exist or is out of stock per rules. This shrinks the gap between read and write and eliminates retries caused by stale application-read values. Transactions still serialize updates on the same row, yet each lock hold is typically shorter.

### 12.2. Consistent Lock Ordering

If a transaction must update multiple accounts, lock them in ascending ID order across all processing paths. This rule reduces deadlocks caused by transactions acquiring the same set of locks in opposite orders.

### 12.3. Shrinking Transaction Size

Keep transactions covering only the work requiring atomicity. Do not make HTTP calls, send emails, wait for user input, or perform slow file I/O while holding database locks. Short transactions release resources sooner and reduce the number of requests pulled into wait chains.

### 12.4. Splitting Load or Partitioning Hot Resources

A single global counter can become a hot row. If business rules allow, use multiple sharded counters and aggregate on read, or partition queues by tenant/resource. However, if a strict global cap must be enforced, splitting counters may remove the necessary synchronization point; design invariant enforcement before sharding.

### 12.5. Choosing Appropriate Optimistic vs. Pessimistic Concurrency

- Optimistic concurrency fits when conflicts are rare; when conflicts are frequent, repeated reads and retries can cost more than direct locking.
- Pessimistic locking fits when conflicts are frequent and update rights must be held; cap lock hold times and control lock order.
- A guard/counter row can turn multi-row invariants into an atomic update on a shared resource; it introduces a hot spot while establishing a clear arbitration point.
- `SERIALIZABLE` protects complex dependencies yet can cause serialization failures; applications must perform bounded retries of the entire transaction.

No concurrency strategy is free. Measure real workloads and pick a strategy based on conflict frequency, invariant scope, latency, and consistency requirements.

## 13. Idempotency: Retries Must Not Duplicate Business Effects

A request might commit successfully while its response is lost on the way back to the client. The client does not know the outcome and resends. This is an **ambiguous outcome**: you cannot conclude from a connection error alone that the transaction did not commit.

To handle this, the application can attach a stable idempotency key to the business operation. The database stores outcomes by key and uses a unique constraint so only one execution is recorded.

Example schema:

```sql
CREATE TABLE request_result (
    idempotency_key text PRIMARY KEY,
    status          text NOT NULL,
    response_body   jsonb,
    created_at      timestamptz NOT NULL DEFAULT now()
);
```

Inside the transaction, the application creates or claims the idempotency key, applies business changes, and persists the outcome. If the same key arrives again, the application reads the recorded result instead of applying the effect a second time.

Production designs must handle concurrent requests with the same key, in-progress states, key retention windows, and outcomes when the first transaction fails. A unique constraint on the key serves as a useful synchronization point; the application must handle conflicts according to the chosen protocol.

Idempotency is especially vital when retrying requests with external side effects such as payments, emails, or event publishing. A database transaction cannot automatically roll back effects already accepted by an external system.

### 13.1. Transactional Outbox

If a transaction must update the database and emit an event, write the event into an outbox table in the same transaction. A worker reads the outbox and dispatches events to other systems. The worker may resend on lost acknowledgments, so consumers still need idempotency or inbox/deduplication.

```text
Business transaction:
  UPDATE account
  INSERT INTO outbox(event_id, payload)
  COMMIT

Worker:
  Read unsent events
  Send to broker/service
  Mark as sent
```

An outbox guarantees business changes and event emission intent commit together. It does not automatically provide exactly-once network delivery; duplicate deliveries can still happen and must be handled safely by consumers.

## 14. Circuit Breakers and Load Shedding

When a database or hot resource is continuously overloaded, keeping retries going on every request can prolong the outage. A circuit breaker is an application-layer mechanism to pause calls to a dependency once failures cross a threshold.

Common states:

- **Closed:** lets requests pass and tracks errors.
- **Open:** fails fast or returns a temporary error for a cooldown period.
- **Half-open:** lets a small number of probe requests through to check whether the dependency has recovered.

Circuit breakers fit dependency-wide failures or an overloaded resource group. They should not replace normal conflict handling on a single row; opening a breaker too broadly can reject unrelated requests as well.

Load shedding actively rejects non-essential requests when the system exceeds load thresholds. Failing early is usually better than accepting requests only to let them wait until deadlines expire, occupy connections, and retry repeatedly.

## 15. An Overall Retry Policy

A retry policy for contended transactions should clearly define:

1. Which error codes are retried.
2. Which transaction is the unit of retry.
3. Maximum retry attempts and overall deadline.
4. Backoff and jitter strategy.
5. Service-wide or partition-wide retry budget.
6. Concurrency limits and queue sizes.
7. Handling of idempotency and unknown commit outcomes.
8. Logging, metrics, and tracing for observability.

Illustrative configuration example:

```yaml
transactionRetry:
  maxRetries: 3
  baseDelay: 50ms
  maxDelay: 1s
  jitter: full
  requestDeadline: 3s
  retryableErrors:
    - postgres: "40001"  # serialization_failure
    - postgres: "40P01"  # deadlock_detected
  retryBudget:
    maxRetryRatio: 0.10
    window: 1m
  concurrency:
    maxInFlightPerHotKey: 1
```

This is an illustrative configuration, not universal defaults for every system. `maxInFlightPerHotKey` requires coordination at the right scope; limiting inside one process does not protect the resource across multiple instances. `retryBudget` also needs a clear definition of whether the ratio is measured against original requests or total attempts.

## 16. Controlled Retry Implementation Pseudocode

The example below illustrates a single transaction layer owning retries:

```text
function executeBusinessOperation(command, deadline):
    attempt = 0

    while attempt <= MAX_RETRIES:
        if deadline.remaining() <= MIN_ATTEMPT_BUDGET:
            return deadlineExceeded()

        try:
            return runInFreshTransaction(() => {
                current = loadRequiredState(command)
                validateBusinessRules(current, command)
                result = applyChanges(current, command)
                persistIdempotencyResult(command.key, result)
                return result
            })

        catch error:
            if not isRetryableConcurrencyError(error):
                throw error

            if attempt == MAX_RETRIES:
                return retryExhausted(error)

            if not retryBudget.tryAcquire():
                return overloaded(error)

            cap = min(MAX_DELAY, BASE_DELAY * 2^attempt)
            delay = random(0, cap)

            if delay + MIN_ATTEMPT_BUDGET >= deadline.remaining():
                return deadlineExceeded()

            waitOutsideTransaction(delay)
            attempt += 1

    return retryExhausted()
```

`runInFreshTransaction` must ensure failed transactions are rolled back and connections are no longer in an errored state before returning control to the retry loop. If the commit outcome is unknown due to connection loss, this layer must look up the idempotency key or operation status before deciding to resend.

## 17. Mistakes That Commonly Trigger Retry Storms

- **Immediate retries:** clients synchronize and keep contending over the same resource.
- **Infinite retries:** stale requests keep consuming resources after they can no longer finish within deadline.
- **Retrying every error:** business, constraint, or syntax errors keep failing and add wasted load.
- **Retrying only the final statement instead of the transaction:** decisions made on stale data may no longer be valid.
- **Sleeping inside transactions:** holding connections, snapshots, or locks during backoff.
- **Nested retries across multiple layers:** multiplying database calls unexpectedly.
- **No jitter:** clients retrying at identical timestamps.
- **No retry budget:** individual requests are bounded, yet aggregate retry load can still overwhelm the database.
- **No concurrency limits:** too many transactions contending on a single hot row simultaneously.
- **No idempotency:** committed requests whose responses were lost can apply effects twice.
- **Not observing attempt counts:** the system only sees high latency without realizing most load comes from retries.

## 18. Monitoring and Diagnosing Retry Storms

Aggregate throughput can hide the fact that the system is performing huge numbers of failed attempts. Track both original requests and attempts.

| Metric | How to interpret | Warning sign |
|---|---|---|
| Retry attempts / original requests | Attempts per business request | Rising rapidly while request success stays flat |
| Retry success rate | Rate at which retried attempts eventually succeed | Sustained low rate; retries only add load |
| Deadlock count | Deadlocks in a time window | Rising alongside request rate or query changes |
| Serialization failure rate | Fraction of transactions aborted due to Serializable | Spiking on a specific transaction type or hot key |
| Lock wait p95/p99 | Distribution of lock wait times | p99 jumping sharply, many requests hitting deadlines |
| Transaction duration | Time transactions hold resources | Long transactions keeping blockers alive |
| DB active sessions / pool wait | Database and connection pool utilization | Pool exhaustion, rising queue waits, excessive DB active sessions |
| Hot-key distribution | Request frequency by account/resource key | A few keys accounting for most traffic |
| Retry budget exhaustion | Requests denied retry because budget ran out | Rising steadily; check overload and root errors |
| Idempotency conflict/replay | Requests resent with same key | Sudden spike may indicate timeouts or lost responses |

Attach correlation IDs, idempotency keys, and attempt numbers to logs/traces. Avoid logging sensitive payloads or full statements containing private data unnecessarily. Group by error category, transaction name, and hashed resource key to locate hot spots.

When retries climb, inspect simultaneously:

- Which transactions or statements cause deadlocks/timeouts.
- Which rows, index keys, or predicates are contested.
- Whether execution plans or indexes changed around the start of the incident.
- Whether there was a traffic burst, deploy, or new retry policy.
- Whether connection pools and DB active sessions exceed normal operating baselines.
- Whether gateway/service/repository/driver layers are performing nested retries.

## 19. Real-World Scenario: Many Requests Updating the Same Account

Suppose one account receives 200 update transactions per second. Every request writes to the same `account` row. If the application reads the balance, computes the new balance, and writes back, requests will suffer heavy conflicts. If each conflict retries immediately, attempts spike while the row can still only be updated sequentially as coordinated by the database.

A better design may include:

1. Use an atomic `UPDATE` statement or a short transaction to update the balance conditionally.
2. Classify errors: insufficient balance is a business result; only deadlocks/serialization conflicts belong to the retryable group.
3. Limit concurrent transactions touching one `account_id` via queues/partitions or an appropriate distributed semaphore.
4. Retry the entire transaction after rollback with full jitter and a deadline.
5. Use an idempotency key per business transaction so resent requests do not debit/credit twice.
6. Monitor lock waits, retry ratios, and latency by account key to spot hot accounts.

If an account genuinely receives more updates than a single row can serialize, revisit the write model: per-account queues, append-only ledgers aggregated asynchronously, or business-level data partitioning if balance rules can still be preserved. Simply increasing retry counts will not allow a single row to handle more concurrent updates.

## 20. Playbook When a Retry Storm Is Happening

When the system begins experiencing a sudden surge in retries, prioritize restoring stability and cutting amplified load:

1. **Identify error sources.** Separate deadlocks, serialization failures, lock timeouts, connection errors, and business errors.
2. **Measure amplification.** Compare original requests against total attempts and retry success rates.
3. **Cut unnecessary retries.** Disable retries for non-recoverable errors; enforce attempt limits, deadlines, and retry budgets.
4. **Add backoff with jitter.** Stop all clients from retrying at the exact same instant.
5. **Limit concurrency.** Reduce concurrent requests entering hot keys or an overloaded database.
6. **Shrink transactions and release resources.** Resolve long-lived blockers, return connections, and never sleep inside transactions.
7. **Reduce root contention.** Review lock ordering, atomic updates, indexes, guard rows, and queue partitioning.
8. **Protect against duplicate effects.** Check idempotency and ambiguous commit outcomes before resending operations.
9. **Monitor recovery.** Raise concurrency or retry budgets gradually only once lock waits, error rates, and DB load stabilize.

Never raise retry limits merely because error rates are high. When errors stem from an overloaded database or serialized hot resource, increasing attempt counts usually worsens the incident.

## 21. Key Takeaways

- Retry storms occur when many requests fail and retry almost simultaneously, increasing load and contention on hot resources.
- Only retry recoverable errors; business, syntax, and inappropriate constraint errors should not be retried unconditionally.
- Deadlock victims and serialization failures usually require rolling back and re-running the entire transaction on fresh state.
- Exponential backoff slows retry cadence; jitter disperses retry timestamps to prevent thundering herds.
- Cap attempt counts, deadlines, and retry budgets to control total retry load.
- Avoid nested retries across multiple layers and never sleep while a transaction or connection still holds unnecessary resources.
- Admission control, bulkheads, bounded queues, and per-key concurrency limits reduce how many transactions contend simultaneously.
- Atomic updates, consistent lock ordering, short transactions, and suitable data models reduce root contention.
- Idempotency keys and transactional outboxes handle duplicate requests and unknown commit outcomes; retries alone do not guarantee exactly-once.
- Monitor retry ratios, retry success rates, lock waits, deadlocks, transaction durations, hot keys, and retry budget exhaustion.

A sound retry policy helps transactions recover from conflicts without overloading the database further. Treat retries as part of load control and correctness: clear limits, dispersed retry timing, re-running only safe units of work, and reducing how many requests contend for the same resource.
