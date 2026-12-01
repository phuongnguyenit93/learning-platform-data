# Measuring Deadlock, Serialization Failure, and Retry Rates

Deadlocks, serialization failures, and retries are all signals about how transactions contend for resources and how applications recover from conflicts. Simply counting error occurrences in logs is insufficient to assess system health. Twenty deadlocks in one minute may represent a severe outage if the system runs only 1,000 transactions, yet represent a tiny rate if it processes millions of transactions in the same interval. Likewise, a high retry rate can mask underlying contention that drives up latency and consumes extra connections.

For meaningful observability, measure **event counts, traffic-normalized rates, wait durations, retry counts, and final business request outcomes** together. Database metrics tell you whether the engine detected deadlocks or lock waits; application metrics tell you which transactions were hit, whether retries occurred, and whether the caller ultimately succeeded.

## 1. Distinguishing the Phenomena to Measure

### Deadlock

A deadlock occurs when transactions form a cycle waiting on resources. The database detects the cycle and picks at least one transaction as a victim to roll back, freeing locks for the remaining transactions.

A deadlock event does not automatically mean the whole request failed. If the application catches the victim error, rolls back, and retries the full transaction successfully, the business operation can still complete. Even then, deadlocks consume wasted work, wait time, and database capacity.

### Serialization Failure

A serialization failure occurs when the database cannot accept a transaction because concurrent execution violated the semantics of the `Serializable` isolation level or an equivalent conflict-checking mechanism. The database aborts the transaction to prevent an invalid execution schedule.

A serialization failure differs from a deadlock. A deadlock is a lock-wait cycle; a serialization failure can occur when read/write dependencies cannot be ordered into a valid serial schedule, even without a traditional lock-wait cycle.

For instance, PostgreSQL returns `SQLSTATE 40001` for serialization failure and `40P01` for deadlock detected. Do not lump these two codes into one generic error bucket when diagnosing root causes.

### Lock Timeout and Blocking

Blocking is the state where one transaction must wait on a resource held by another transaction. Lock waiting by itself is not a deadlock. A lock timeout occurs when wait time exceeds a configured limit; it also differs from a serialization failure.

Measure lock wait duration and lock timeouts separately. Counting only deadlocks can miss a hot row that forces requests to wait several seconds before eventually succeeding.

### Retry

A retry is a re-execution after an attempt fails with an error deemed recoverable. One logical operation can consist of an initial attempt plus multiple retries. Distinguish carefully:

- **Logical operation/request:** the original business intent, such as a funds transfer or order confirmation.
- **Transaction attempt:** one execution of a database transaction. One logical operation can span multiple attempts.
- **Retry:** any attempt after the first.
- **Retry success:** a logical operation that ultimately succeeds after at least one retry.
- **Retry exhaustion:** an operation that runs out of attempts or deadline without succeeding.

Counting requests, transaction attempts, and retries as the same unit distorts every rate.

## 2. Choose the Denominator Before Calculating Rates

Raw counts help investigate individual incidents, whereas rates allow comparisons across hours, days, and varying traffic levels. Every metric needs an explicit numerator, denominator, unit, and time window.

Common formulas:

| Metric | Formula | Question Answered |
|---|---|---|
| Deadlock rate | `deadlock victim attempts / total transaction attempts × 1,000` | How many transaction attempts hit a deadlock per 1,000 attempts? |
| Serialization failure rate | `serialization-aborted attempts / total transaction attempts × 1,000` | How many attempts abort due to serialization conflict per 1,000 attempts? |
| Lock timeout rate | `lock-timeout attempts / total transaction attempts × 1,000` | How many attempts fail to acquire a lock within the wait budget? |
| Operation retry rate | `logical operations with ≥1 retry / eligible logical operations × 100%` | What share of requests require at least one retry? |
| Retry amplification | `total transaction attempts / logical operations` | On average, how many attempts does each business intent generate? |
| Retry recovery rate | `operations succeeding after retry / operations entering retry × 100%` | What share of retried operations are successfully salvaged? |
| Retry exhaustion rate | `operations exhausting attempts/deadline / logical operations × 100%` | What share of requests still fail after exhausting their budget? |

`× 1,000` expresses a rate per 1,000 attempts; you can use 10,000 or percentages depending on scale. What matters is keeping the definition consistent when comparing time windows.

### Rate Calculation Example

In a 5-minute window, an application records:

- 100,000 transaction attempts.
- 20 attempts chosen as deadlock victims.
- 800 attempts hitting serialization failures.
- 5,000 logical operations.
- 250 logical operations needing at least one retry.
- 5,300 total transaction attempts across those 5,000 operations.
- 200 of the 250 retried operations eventually succeed.
- 50 operations exhaust their budget and fail.

Results:

| Metric | Calculation | Result |
|---|---|---:|
| Deadlock rate | `20 / 100,000 × 1,000` | `0.2` victims / 1,000 attempts |
| Serialization failure rate | `800 / 100,000 × 1,000` | `8` failures / 1,000 attempts |
| Operation retry rate | `250 / 5,000 × 100%` | `5%` |
| Retry amplification | `5,300 / 5,000` | `1.06` attempts / operation |
| Retry recovery rate | `200 / 250 × 100%` | `80%` |
| Retry exhaustion rate | `50 / 5,000 × 100%` | `1%` |

These numbers illustrate the math, not universal good/bad thresholds. A relatively high serialization failure rate can be acceptable in a `Serializable` workload with well-designed retries, though cost and latency still require evaluation.

### Do Not Mix Denominators

Database deadlock counters typically count deadlock events, whereas application metrics may count transaction attempts receiving errors. Retry metrics may count retried logical operations. Those three denominators differ.

When reconciling, give metrics explicit names such as `db_deadlock_events_total`, `db_deadlock_victim_attempts_total`, `app_transaction_attempts_total`, and `app_operations_retried_total`. Never directly sum database and application counters if they measure the same incident at two different layers.

## 3. Measuring Deadlocks and Serialization Failures at the Database Layer

The database is the authoritative source for whether the engine detected deadlocks or lock waits, though telemetry capabilities vary across products.

### PostgreSQL

PostgreSQL provides cumulative per-database deadlock counters in `pg_stat_database`:

```sql
SELECT datname,
       deadlocks,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`deadlocks` is the count of deadlocks detected since the last stats reset. To compute events within a window, scrape periodically and take the difference between samples while handling server restarts or stats resets. Never treat the cumulative counter directly as events per minute.

PostgreSQL does not expose a global counter in `pg_stat_database` equivalent to `deadlocks` for all application serialization failures. Count `SQLSTATE 40001` from application/driver logs or instrumentation where exceptions are caught. Do not confuse the `conflicts` column in `pg_stat_database` with normal transaction serialization failures: it mainly tracks recovery conflicts on standbys.

To capture lock-wait evidence, enable `log_lock_waits` and tune `deadlock_timeout` according to observability goals:

```sql
SHOW log_lock_waits;
SHOW deadlock_timeout;
```

`log_lock_waits` logs lock waits exceeding `deadlock_timeout`. Deadlock reports are logged when PostgreSQL detects a cycle. Configure `log_line_prefix` with PID/session and transaction context sufficient to join log lines with application traces. Do not lower `deadlock_timeout` recklessly in production, as doing so can increase deadlock detection overhead.

To inspect currently waiting sessions:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids,
       xact_start,
       query
FROM pg_stat_activity
WHERE datname = current_database();
```

`wait_event_type = 'Lock'` and `pg_blocking_pids` reveal blocking sessions at query time. This is a live snapshot; a deadlock that already occurred and resolved will no longer appear here, so retain server logs or event collection.

### MySQL InnoDB

MySQL provides status variables related to deadlocks and row locks. Check which counters your server version supports:

```sql
SHOW GLOBAL STATUS LIKE 'Innodb_deadlocks';
SHOW GLOBAL STATUS LIKE 'Innodb_row_lock_waits';
SHOW GLOBAL STATUS LIKE 'Innodb_row_lock_time';
```

Exact variable names and scope can vary by MySQL version. Confirm which variables exist on your running version. Global status values are usually cumulative counters; take deltas across scrapes to calculate event rates.

`SHOW ENGINE INNODB STATUS` provides the `LATEST DETECTED DEADLOCK` section, containing participating transactions, statements, indexes/records, and the chosen victim. It is valuable for diagnostics, yet stores only the most recent deadlock; for full history, collect logs or use a dedicated monitoring tool.

On versions with Performance Schema lock tables, inspect live locks and wait edges:

```sql
SELECT * FROM performance_schema.data_locks;
SELECT * FROM performance_schema.data_lock_waits;
```

These tables reflect live lock state. They are useful for locating contended index records or waiting transactions, but do not replace recording historical deadlocks.

InnoDB deadlock errors are typically code `1213` with `SQLSTATE 40001`. Lock wait timeouts are typically code `1205`. Keep these two errors separate in metrics if you need to distinguish deadlock cycles from excessive lock waits.

### SQL Server

SQL Server exposes deadlock graphs via Extended Events. The built-in `system_health` session typically captures `xml_deadlock_report` events; query the event file target to view recorded deadlock graphs. The graph shows processes, resources, owners, waiters, statements, and victims.

To inspect live blocking, combine `sys.dm_exec_requests`, `sys.dm_tran_locks`, and `sys.dm_exec_sessions`. The `blocking_session_id` column identifies which session is blocking a request. For resolved deadlocks, rely on Extended Events or Performance Monitor rather than querying live DMVs alone.

Common errors to distinguish:

- Error `1205`: transaction chosen as a deadlock victim.
- Error `3960`: snapshot isolation update conflict in applicable scenarios.

`1205` and `3960` reflect two distinct conflict types. Count serialization-like conflicts from appropriate application-level transaction errors; never infer all serialization failures solely from deadlock counters.

### Notes on Reading Cumulative Counters

Database counters usually increment monotonically from startup or reset. To compute a rate over interval `Δt`:

\[
rate = \frac{counter_{new} - counter_{old}}{\Delta t}
\]

If a counter decreases, the database likely restarted or stats were reset. Never interpret a negative delta as a negative error count; start a new baseline interval and record the reset event.

## 4. Measuring Errors at the Application Layer

The database knows a transaction was aborted, whereas the application knows which logical operation was affected and whether it retried. Therefore, instrumentation at the retry-policy layer is essential.

Record at minimum:

- Total logical operations started and completed.
- Total transaction attempts.
- Failed attempts broken down by error category.
- Operations requiring at least one retry.
- Retries broken down by reason: deadlock, serialization, lock timeout, transient connection, or dependency error.
- Operations succeeding after retry.
- Operations exhausting `maxAttempts`, deadline, or retry budget.
- Backoff durations and remaining budget before each attempt.
- Individual transaction durations and overall logical operation latency.

### Count Logical Operations and Attempts Separately

Suppose a funds transfer request is retried twice:

```text
Logical operation transfer-42
  Attempt 1: deadlock victim
  Attempt 2: serialization failure
  Attempt 3: commit succeeded
```

Correct metric updates:

```text
logical_operations_total             +1
transaction_attempts_total           +3
deadlock_victim_attempts_total       +1
serialization_failure_attempts_total +1
operations_retried_total             +1
operations_recovered_after_retry     +1
```

Recording "3 requests" would mislead dashboards into thinking the application received three client calls. In reality, one business intent generated three transaction attempts.

### Classify Errors Using Structured Codes

Do not classify errors by searching for the substring `deadlock` in exception messages. Messages change across languages, drivers, and versions. Prefer `SQLSTATE`, vendor error codes, and standardized exception types at the repository/transaction boundary.

An internal enum might include:

```text
DEADLOCK
SERIALIZATION_FAILURE
LOCK_TIMEOUT
CONNECTION_FAILURE
QUERY_TIMEOUT
CONSTRAINT_VIOLATION
VALIDATION_FAILURE
UNKNOWN
```

Retry only error classes permitted by policy. Unique constraint violations, check violations, foreign key violations, or validation errors usually require returning a business failure rather than blindly rerunning the same transaction.

## 5. Designing Meaningful Retry Metrics

A metric suite can be structured as follows:

| Metric | Type | Suggested Labels |
|---|---|---|
| `app_operations_total` | Counter of logical operations | `operation`, `outcome` |
| `app_transaction_attempts_total` | Counter of attempts | `operation`, `outcome` |
| `app_retry_attempts_total` | Counter of retries | `reason`, `operation` |
| `app_operations_retried_total` | Counter of retried operations | `operation` |
| `app_retry_exhausted_total` | Counter of exhausted budgets | `reason`, `operation` |
| `app_retry_delay_seconds` | Histogram of backoff duration | `reason` |
| `app_operation_duration_seconds` | Histogram of total latency | `operation`, `outcome` |
| `app_transaction_duration_seconds` | Histogram of per-attempt duration | `operation`, `outcome` |
| `db_lock_wait_seconds` | Histogram of lock wait time if collected | `database`, `operation`, or bounded query fingerprint |
| `db_deadlock_events_total` | Counter of database deadlock events | `database`, `instance` |
| `db_serialization_failures_total` | Counter of normalized serialization errors | `database`, `instance` |

Metric names are illustrative; follow your existing telemetry conventions. Use counters for cumulative events and histograms for durations or attempt distributions. Gauges fit instantaneous state such as currently waiting sessions or active connections.

### Avoid High Cardinality

Never use `requestId`, `transactionId`, account ID, customer ID, or raw SQL as metric labels. Every unique value creates a new time series and can exhaust metrics memory.

Use traces and logs for high-cardinality identifiers; restrict metric labels to bounded sets such as:

- Operation name: `transfer`, `reserve_inventory`, `confirm_order`.
- Error class: `DEADLOCK`, `SERIALIZATION_FAILURE`, `LOCK_TIMEOUT`.
- Outcome: `success`, `failed`, `exhausted`.
- Managed database instance or cluster name.
- Normalized query fingerprint, if the set of fingerprints is bounded.

## 6. Tracking Retries with Traces and Logs

Metrics show overall trends; traces show how many attempts a specific request took and where time was spent.

A trace can look like:

```text
POST /transfers                         1,420 ms
  ├─ transaction attempt 1                310 ms
  │    └─ COMMIT -> deadlock victim
  ├─ backoff                                80 ms
  ├─ transaction attempt 2                470 ms
  │    └─ COMMIT -> serialization failure
  ├─ backoff                               140 ms
  └─ transaction attempt 3                390 ms
       └─ COMMIT -> success
```

Useful span attributes/log fields:

- `operation.name` or use case name.
- `attempt.number` and `attempt.max`.
- `retry.reason` from the structured enum.
- `retry.delay_ms`.
- `deadline.remaining_ms`.
- `db.system`, `db.name`, and normalized query fingerprint.
- `db.session_id` or transaction identifier in access-controlled logs.
- `db.error_code` and `SQLSTATE`.
- `transaction.outcome`: `committed`, `rolled_back`, `deadlock_victim`, `serialization_aborted`.

Logs should carry trace ID/correlation ID to join application attempts with database logs. Do not log sensitive bind parameters or full payloads solely for retry diagnostics. Use redaction and sampling appropriately.

## 7. Dashboards: Show Errors, Retries, and User Experience Together

A useful dashboard does not display deadlock counts in isolation. It combines three perspectives:

### Database Contention

- Deadlock events/victims over time.
- Serialization failures over time.
- Lock wait duration p50/p95/p99.
- Lock timeout count.
- Waiting transaction count and open transaction age.
- Query fingerprints or indexes/tables appearing frequently in deadlock graphs.

### Application Retries

- Retry rate per operation.
- Retry amplification.
- Attempt distribution: succeeding on attempt 1, 2, 3...
- Retry recovery rate.
- Retry exhaustion rate.
- Backoff duration and remaining deadline.
- Error rate by reason.

### User-Facing Outcome

- Request success/error rate.
- End-to-end latency p50/p95/p99.
- Requests breaching SLA or hitting deadlines.
- Share of operations succeeding via retry but with elevated latency.
- Pool acquisition waits and active/pending connections.

A system can maintain nearly 100% success rate thanks to retries while p99 latency doubles and retry amplification surges. Looking only at final error rate causes dashboards to miss user-experience degradation and extra load.

## 8. Querying Rates from Time-Series Metrics

In a Prometheus-based system, suppose an application exports these counters:

```text
db_deadlock_victim_attempts_total
db_serialization_failure_attempts_total
app_transaction_attempts_total
app_operations_total
app_operations_retried_total
app_retry_exhausted_total
```

Illustrative query for deadlock victims per 1,000 transaction attempts over 5 minutes:

```promql
1000 * rate(db_deadlock_victim_attempts_total[5m])
      / rate(app_transaction_attempts_total[5m])
```

Serialization failure rate:

```promql
1000 * rate(db_serialization_failure_attempts_total[5m])
      / rate(app_transaction_attempts_total[5m])
```

Operation retry rate:

```promql
100 * rate(app_operations_retried_total[5m])
      / rate(app_operations_total[5m])
```

Retry amplification:

```promql
rate(app_transaction_attempts_total[5m])
  / rate(app_operations_total[5m])
```

These expressions assume counters share the exact same service/operation scope and time window. Handle zero denominators or missing data explicitly; never let dashboards display `NaN` as if it were a real rate. `rate()` handles counter resets better than raw scrape differences, though you must still account for scrape intervals and missing samples.

If database counters are scraped separately, do not divide directly by one service's application attempts if the database serves multiple other applications without filtering scope. Report database deadlocks per minute and application retry rates per operation separately; combine them into one ratio only when numerator and denominator share the exact same scope.

## 9. Measuring Latency and Cost of Retries

Retries normally increase latency because a logical operation pays for failed attempts, backoff delays, and subsequent attempts. Measure:

- Duration of each transaction attempt.
- Lock wait duration before an attempt terminates.
- Backoff duration.
- Total logical operation duration.
- Connection pool wait time before each attempt.

Do not add individual component p95 values to estimate total p95; percentiles of distributions do not sum linearly. Measure end-to-end histograms directly and use traces to break down individual components.

Example:

| Component | Duration |
|---|---:|
| Attempt 1 | 300 ms |
| Backoff 1 | 100 ms |
| Attempt 2 | 450 ms |
| Backoff 2 | 200 ms |
| Attempt 3 | 350 ms |
| Total logical operation | 1,400 ms |

If the API deadline is `1,000 ms`, this request exceeded its budget even though the third attempt succeeded. Never evaluate retries by outcome alone; latency and deadline exhaustion matter equally.

### Tracking Attempt Distributions

Count how many operations finish on each attempt number:

| Winning Attempt | Meaning |
|---:|---|
| 1 | No retry needed. |
| 2 | Recovered on first retry. |
| 3 | Recovered on second retry. |
| Failed | Exhausted attempts, deadline, or hit a non-retryable error. |

If attempt-1 success steadily drops while attempt-2 and attempt-3 shares rise, contention is worsening even if total success rate has not moved yet.

## 10. Treat Deadlocks and Serialization Failures as Separate Categories

Do not collapse all aborted transaction errors into one `concurrency_error` bucket. Separate classification drives different fixes.

| Signal | Common Root Causes | Investigation Direction |
|---|---|---|
| Deadlock | Inconsistent lock ordering, conversion deadlocks, index/foreign-key interactions | Inspect deadlock graph, owners/waiters, resources, and access order. |
| Serialization failure | Write skew, predicate dependencies, or snapshot conflicts under strict isolation | Inspect transaction read/write sets, isolation level, and protected invariants. |
| Lock timeout | Transaction holding locks too long, hot rows, or wide lock ranges | Measure wait duration, transaction age, blockers, and query plans. |
| Connection timeout | Pool exhaustion, connection leaks, or database rejecting connections | Check pool active/pending counts, acquisition latency, and session counts. |
| Query timeout | Slow queries, I/O, CPU, blocking, or overly tight timeout | Inspect wait events, execution plans, and query durations. |

A serialization failure usually requires retrying the full transaction under a fresh snapshot. A deadlock victim also normally retries the full transaction, while the deadlock graph points directly to the lock order forming the cycle. Lock timeouts do not necessarily involve a cycle; aggressive immediate retries can overload a hot row even further.

## 11. Measure Retries Alongside Policy Limits

Retries are only beneficial when bounded by attempt limits and overall deadlines. Track:

- Effective `maxAttempts` per operation.
- Mean attempts and attempt distribution.
- Retries skipped due to non-retryable errors.
- Retries aborted due to deadline expiration.
- Retries stopped by retry budget or circuit breaker.
- Applied backoff and actual jitter.
- Confirmation that transactions rolled back before backoff.

Never hold an open transaction or connection during backoff sleep. After a deadlock or serialization failure, roll back the old transaction, open a fresh transaction, re-read current data, and rerun the full logic. Re-executing only the final SQL statement against stale snapshot values can reproduce logical bugs.

### Why Retry Recovery Rate Can Mislead

A high retry recovery rate is not automatically healthy. Suppose 99% of retried requests eventually succeed, yet each request averages 4 attempts and p99 latency breaches SLA. The system is still suffering severe contention.

Always read recovery rate alongside retry amplification, deadline exhaustion, latency, and throughput. If retries succeed while attempt counts climb steadily, fix the contention root cause instead of raising `maxAttempts` to mask failures.

## 12. Distinguishing Database Errors from Application-Layer Retry Amplification

A logical operation may be retried at multiple layers: HTTP client, service, repository, or database driver. If each layer enforces its own limit, total calls multiply.

Example with three layers each allowing up to three attempts:

```text
API retry:        3 calls to Order Service
Order retry:      each call tries Inventory up to 3 times
Inventory retry:  each call tries Database up to 3 times

Maximum: 3 × 3 × 3 = 27 Database calls
```

To measure accurately, attach a logical operation ID at request entry and an attempt ID/number at each layer. Assign retry ownership to one layer per error category; propagate remaining deadlines downstream so upper layers do not retry an operation whose lower layer already exhausted the budget.

Dashboards should expose retry metrics per layer or dependency without using per-request IDs as labels. Traces can display the entire call tree and corresponding attempts.

## 13. Alerting Based on Baselines and SLOs

No single deadlock rate or serialization failure rate fits every system. Thresholds depend on workload, isolation level, acceptable contention, retry capability, and business SLOs.

An alerting strategy:

1. Measure hourly/daily baselines segmented by operation.
2. Define error, retry, and latency budgets permitted by SLOs.
3. Alert on both sudden spikes and sustained upward trends.
4. Combine normalized rates with minimum volume floors to avoid noisy alerts during very low traffic.
5. Alert when retry exhaustion or request deadline misses cross business thresholds.
6. Alert when lock wait p95/p99 spikes or pool acquisition waits climb.
7. Include links to traces, deadlock graphs, and query fingerprints to speed up triage.

For example, a single isolated deadlock may not warrant paging on-call if retries recover cleanly within SLO. However, a deadlock rate jumping multiples above baseline alongside rising retry amplification and p99 latency requires immediate investigation.

### Burn Rate Matters More Than One Raw Counter

If the system has success-rate or latency SLOs, track how rapidly concurrency errors consume error budget. Successfully retried deadlocks may keep final request success intact while inflating latency and reducing throughput. Thus, latency and saturation SLOs often breach before success-rate SLOs notice.

Never alert on cumulative counters directly. Alert on windowed rates/deltas correlated with traffic volume.

## 14. Diagnostic Workflow When Rates Spike

When dashboards show rising deadlocks, serialization failures, or retries, proceed in order:

### Step 1: Validate Metrics and Denominators

Check for counter resets, scrape gaps, unusual shifts in transaction attempt volume, and scope alignment between database and application metrics. A rising rate can come from a shrinking denominator rather than more errors.

### Step 2: Classify Errors

Separate deadlock victims, serialization failures, lock timeouts, query timeouts, and connection acquisition timeouts. Check `SQLSTATE`/vendor codes rather than relying on message text alone.

### Step 3: Pinpoint Hot Operations and Resources

Group by operation, query fingerprint, table/index, or normalized aggregate key. Read deadlock graphs to identify cycles; inspect lock waits to locate blockers; examine execution plans and transaction durations.

### Step 4: Join Database Events with Application Traces

Use timestamps, session IDs, trace IDs, transaction labels, and SQL fingerprints to locate the matching logical operation. Determine which attempt failed, whether the retry opened a fresh transaction, and what outcome the caller received.

### Step 5: Assess Retry Impact

Check retry amplification, recovery rate, exhaustion, remaining deadlines, and p95/p99 latency. Even if retries mask errors, any SLA breach requires fixing the root cause.

### Step 6: Fix and Verify

Depending on the cause, standardize lock acquisition order, shorten transactions, add missing indexes, narrow query ranges, use conditional updates/constraints, or adjust isolation levels. Validate with a multi-connection deterministic reproducer and monitor metrics post-deployment.

## 15. Example Instrumentation in the Retry Policy Layer

Place instrumentation where the application sees both the logical operation and individual transaction attempts. Java pseudocode example:

```java
Result executeWithRetry(Command command) {
    operationStarted.increment();
    long started = System.nanoTime();
    boolean retried = false;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        transactionAttempts.increment();
        Timer.Sample sample = Timer.start(registry);

        try {
            Result result = transactionWorker.executeOnce(command);
            sample.stop(transactionDuration);
            operationSucceeded.increment();
            operationDuration.record(elapsedSince(started));

            if (retried) {
                recoveredAfterRetry.increment();
            }
            return result;
        } catch (Exception error) {
            sample.stop(transactionDuration);
            RetryReason reason = classify(error);
            attemptFailures(reason).increment();

            if (!isRetryable(reason) || attempt == maxAttempts) {
                operationFailed.increment();
                operationDuration.record(elapsedSince(started));
                throw error;
            }

            retried = true;
            retryAttempts(reason).increment();
            // Rollback has already completed when executeOnce throws.
            // Backoff is bounded by remaining deadline and applies jitter.
            waitBeforeNextAttempt(reason, attempt, remainingBudget(started));
        }
    }

    throw new IllegalStateException("Unreachable");
}
```

This is illustrative structure, not drop-in compilable code. Ensure `transactionWorker.executeOnce` genuinely starts a fresh transaction per invocation, exceptions are classified accurately, timers record per outcome, and deadline/exhaustion branches are tracked separately. If an attempt fails before a transaction starts, distinguish pool acquisition failures from database transaction failures.

Do not increment `retry_attempts` on the first attempt. Increment the retry counter only when the application actually decides to perform a subsequent attempt. If a retryable error occurs but the deadline expires before retrying, record deadline exhaustion separately.

## 16. Common Measurement Pitfalls

- **Counting only raw deadlocks:** hides severity when traffic volume shifts. Normalize by transaction attempts and traffic.
- **Using requests as the denominator for database deadlock counters:** one request can spawn multiple transaction attempts; define units consistently.
- **Combining deadlocks and serialization failures:** these have different causes and diagnostic paths.
- **Confusing PostgreSQL `conflicts` with serialization failures:** that counter primarily reflects standby recovery conflicts.
- **Reading cumulative counters as current-window error counts:** compute deltas/rates and handle resets.
- **Measuring only final user-facing errors:** retries may hide contention while inflating latency and load.
- **Ignoring retry amplification:** multi-layer retries can multiply call volume.
- **Using raw SQL or request IDs as metric labels:** excessive cardinality can crash metrics systems.
- **Retrying every database error:** constraint violations and validation failures rarely succeed on blind retry.
- **Retrying only the last statement instead of the full transaction:** logic may rely on stale snapshot reads.
- **Evaluating recovery rate without deadlines:** an operation succeeding after the caller timed out is still a failed experience.
- **Treating lock wait timeouts as deadlocks:** a timeout does not prove a wait cycle.
- **Raising `maxAttempts` to hide contention:** can worsen retry storms and pool saturation.

## 17. How to Design a Metrics Suite for a System

Before building dashboards, answer:

1. Which logical operations need tracking, and which transaction attempts belong to each?
2. Which database counters measure deadlock events, lock waits, and transaction aborts?
3. Which `SQLSTATE`/vendor codes map to deadlocks, serialization failures, and lock timeouts on your engine?
4. Is each rate's denominator transaction attempts, logical operations, or total requests?
5. Does retry rate count operations retried at least once or total retry attempts?
6. Are retry amplification, recovery, and exhaustion tracked separately?
7. Do latency histograms capture backoff, pool waits, and all attempts?
8. Which IDs or timestamps link application traces with database sessions and logs?
9. Are metric label cardinalities strictly bounded?
10. How are counter resets, restarts, scrape gaps, and low-traffic periods handled?
11. Which baselines and SLOs govern alerts?
12. When an alert fires, does the dashboard link directly to deadlock graphs, blockers, and query fingerprints?

A strong observability suite answers not only "how many deadlocks occurred", but also "out of how many attempts", "which operations were hit", "did retries recover them", "how much time did that cost", and "did callers still meet SLOs".

## 18. Conclusion

Measuring deadlocks, serialization failures, and retries requires separating database-level events, individual transaction attempts, and application-level logical operations. Use engine counters to monitor deadlocks and lock waits, classify serialization errors by `SQLSTATE` or vendor code at application boundaries, and measure retry rate, amplification, recovery, exhaustion, and latency per operation.

Always state your rate denominators, derive rates from deltas of cumulative counters, and handle restarts/resets cleanly. Pair database contention dashboards with per-attempt traces and final caller outcomes to catch cases where retries mask errors at the expense of latency or load. Base alerts on baselines, SLOs, and traffic-normalized trends rather than a single universal threshold. When rates climb, use deadlock graphs, lock waits, execution plans, and application traces to pinpoint contended resources and transactions, then validate fixes with reproducible concurrency tests.
