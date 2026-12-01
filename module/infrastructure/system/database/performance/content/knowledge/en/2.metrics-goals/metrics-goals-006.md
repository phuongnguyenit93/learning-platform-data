# Error Rate, Timeouts, and Transaction Retries

In database performance optimization, average response time tells only part of the story. A system can respond rapidly to most queries while still forcing users to wait because a subset of transactions gets locked, times out, or must be retried multiple times. Looking solely at average latency easily conceals these failures.

Three metric groups must be monitored together: **error rate**, **timeout rate**, and **transaction retry rate**. They tell you whether operations are completing, where wait limits are being breached, and how much extra execution effort the system expends to finish work. Combining these metrics with latency percentiles, execution plans, query statistics, I/O utilization, memory, and lock state gives you an empirical basis to locate bottlenecks and verify improvements after tuning SQL or indexes.

## 1. Defining the Right Unit of Measurement

Before calculating rates, establish a clear distinction between a business operation, a logical transaction, and a database execution attempt.

- **Business operation (logical operation)** is the work the application needs to complete, such as creating an order or updating a balance.
- **Logical transaction** is the unit of data modification requiring consistency guarantees. A logical transaction may comprise multiple SQL statements.
- **Attempt** is a single submission of an operation or transaction from the application to the database. If a transaction hits a deadlock and is re-executed, one logical transaction has generated multiple attempts.
- **SQL statement** is an individual statement. A transaction can execute multiple statements, so statement counts are not always an appropriate denominator for evaluating transaction failure rates.

For example, an application receives a payment request. The first attempt deadlocks, and the second succeeds. At the attempt level, the system records one failure and one success. At the logical transaction level, the final outcome is success, yet the transaction required a retry and likely experienced elevated latency. If you record only final outcomes, you miss the pressure created by lock contention; if you count errors only at the attempt level, you may misjudge the failure rate users actually experience.

Therefore, record both levels. Each logical transaction should carry an identifier across all attempts; each attempt gets its own sequence number. Use the same `trace_id` or `operation_id` to correlate logs, traces, and metrics, while keeping individual unique IDs out of high-cardinality metric labels.

## 2. Measuring Error Rate

Error rate indicates the share of database operations that do not complete with the expected outcome. The basic formula at the attempt level is:

\[
\text{Attempt Error Rate} =
\frac{\text{Failed attempts}}{\text{Total attempts}}
\times 100\%
\]

At the business level, also calculate the logical transaction failure rate:

\[
\text{Logical Failure Rate} =
\frac{\text{Incomplete logical transactions}}{\text{Total logical transactions}}
\times 100\%
\]

These two rates answer different questions. Attempt error rate reflects the stability of each access and the cost of retries. Logical failure rate reflects whether the work ultimately completes. A transaction that succeeds after retrying is still a logical success, yet the failed attempt must remain visible in operational metrics.

### Classify Errors Before Adding to the Numerator

Not every unsuccessful response represents a database performance error. Classify at least the following categories:

| Outcome Category | Examples | Handling During Measurement |
|---|---|---|
| Database errors | Constraint violations, SQL syntax errors, missing privileges, execution errors | Record separately by cause; distinguish application bugs from service incidents |
| Transient contention errors | Deadlocks, serialization failures, lock not available | Count as a failed attempt; separately track retry success capability |
| Timeouts | Exceeding lock wait, statement, or connection deadlines | Record timeout type and stage where it occurred |
| Connection errors | Unable to acquire connection, dropped connection, network errors | Separate connection pool, network, and database server issues |
| Business-rule rejections | Order ineligible, invalid input data | Typically excluded from database errors if the query ran properly and the application intentionally rejected the request |
| Client-initiated cancellations | User canceled action or application stopped waiting | Record separately; do not automatically lump with overload timeouts |

The definition of "error" must remain consistent across application releases. If you change classification rules, document the exact cutover timestamp to avoid comparing two periods with differing definitions.

### Tracking Errors by Scope

Break down metrics by transaction type, calling service, statement group or query pattern, database cluster, and application version. When investigating, cross-reference SQLSTATE codes, constraint names, or query fingerprints in logs and traces. Never place full SQL text, literal parameter values, user IDs, or individual transaction IDs into metric labels, as doing so risks exposing sensitive data and causes unbounded label cardinality explosion.

## 3. Measuring Timeout Rate

A timeout occurs when an operation fails to complete within a configured time limit. Timeouts act as guardrails protecting resources and user experience, yet rising timeout rates are always a signal to investigate. Mechanically increasing timeout limits may simply allow more requests to hold connections and resources for longer.

The attempt-level timeout rate is calculated as:

\[
\text{Timeout Rate} =
\frac{\text{Attempts ending in timeout}}{\text{Total attempts}}
\times 100\%
\]

To understand root causes, break down timeouts by stage:

- **Connection acquisition wait:** the application fails to obtain a connection from the connection pool within the allowed limit. The pool may be too small, connections may be held too long, or traffic may have spiked.
- **Lock wait:** a transaction waits for another transaction to release a lock. This is a key signal of transaction contention, update ordering issues, or long lock hold durations.
- **Statement execution:** the query does not complete before `statement timeout` or the application-configured query deadline. Causes include poor execution plans, excessive data scans, slow I/O, resource exhaustion, or data growth.
- **Transaction or result wait:** the application waits too long for the overall transaction, commit, or server response. Determine whether the operation is actively running, waiting, or lost its connection.
- **Connection and network:** the connection drops or the response fails to arrive on time. Do not assume every such case is caused by a slow query.

Record start time, end time, configured limit, wait stage, and timeout type. Comparing actual elapsed duration against the configured limit helps distinguish a long-running query from an operation stuck waiting for a connection or lock.

Timeouts must also be evaluated alongside latency percentiles. Averages can stay stable while p95 or p99 surges sharply. Use histograms to track duration distributions while counting timeouts over the exact same time window. Different transaction groups can have distinct timeout thresholds aligned with business requirements and query profiles.

## 4. Measuring Transaction Retries

A retry is re-executing an operation after a prior attempt encountered an error deemed recoverable. Retries help applications ride out transient failures, yet also generate additional load on the database. When the server is already overloaded, aggressive retries can worsen the outage.

Monitor at least four metrics:

1. **Retried transaction rate:** logical transactions with at least one retry divided by total logical transactions.
2. **Retry count:** total number of retry attempts, excluding the initial attempt.
3. **Average attempts per logical transaction:** total attempts divided by total logical transactions. This value equals 1 when there are no retries.
4. **Exhausted retry rate:** logical transactions that still fail after consuming all allowed attempts divided by total logical transactions.

You can also add **retry success rate**: transactions that failed initially yet succeeded on a subsequent retry divided by total transactions that triggered retries. This metric assesses whether retries are effectively recovering from transient errors or merely repeating the same failure.

For example, in one minute there are 10,000 logical transactions. 120 transactions retried at least once; total retries equal 160; 110 transactions succeeded after retrying and 10 still failed. Then:

- Retried transaction rate is `120 / 10,000 = 1.2%`.
- Average attempts per logical transaction is `(10,000 + 160) / 10,000 = 1.016`.
- Retry success rate is `110 / 120 ≈ 91.7%`.
- Exhausted retry rate out of total logical transactions is `10 / 10,000 = 0.1%`.

This example shows that logical failure rate can appear low while the system still expends extra resources on retries. At high traffic volumes, that added load can drive up both latency and lock contention.

## 5. Safe Retry Rules

Only retry errors that are likely transient, and only when the operation can be safely re-executed. Examples often eligible for retry depending on the DBMS and context include deadlocks or serialization failures. Syntax errors, missing privileges, invalid inputs, or constraint violations caused by bad data rarely disappear on re-execution; retrying them only adds useless load.

### Retry the Entire Appropriate Transaction Unit

When a database aborts a transaction due to a deadlock or serialization conflict, the application usually needs to restart the entire logical transaction from the beginning. Re-running only the final SQL statement can leave earlier statements and business decisions based on stale data inconsistent.

For example, a funds transfer transaction reads a balance, checks eligibility, debits the source account, and credits the destination account. If aborted due to a concurrency conflict, re-run the entire transaction unit inside a fresh transaction so reads and checks execute against a consistent state.

### Limit Attempts and Total Duration

A sound retry policy should include:

- A small maximum attempt count aligned with the overall request deadline.
- Exponential backoff to reduce retry frequency when an issue persists.
- Random jitter so multiple clients do not retry in lockstep at the exact same instant.
- An overall deadline covering the entire logical transaction, including wait intervals and all attempts.
- A circuit breaker or load-shedding mechanism when error rates stay elevated over time.

Pseudocode example:

```text
for attempt in 1..MAX_ATTEMPTS:
    try:
        begin transaction
        perform all steps of the logical transaction
        commit
        return success
    catch error:
        rollback if the transaction is still active

        if error is not classified as transient:
            return failure

        if attempt == MAX_ATTEMPTS or deadline has expired:
            return failure

        wait with bounded exponential backoff and jitter
```

This is a general structure; rollback handling, connection state detection, and error classification must follow the specific driver and DBMS in use. Never hold a transaction or lock open while sleeping during backoff.

### Ensure Safe Idempotency

A subtle challenge is that commit outcomes can become ambiguous to the application. For instance, the server may have committed while the connection dropped before the application received the acknowledgment. If the application resends an order creation or balance deduction, the business action may execute twice.

For operations with side effects, design for idempotency. Use an application-generated idempotency key stored alongside the processing result within the same transaction; repeat calls with the same key return the recorded result instead of re-applying side effects. For workflows emitting post-commit events, consider the transactional outbox pattern so data writes and event publishing stay consistent.

Never rely on the assumption that "timeout means the transaction did not commit." When commit status is unknown, verify state via a business identifier or idempotency mechanism before re-executing.

## 6. Combining All Three Metric Groups to Find Root Causes

A single metric is rarely enough to draw a conclusion. Observe errors, timeouts, retries, latency, and resources on the same timeline, then segment by transaction type and query fingerprint.

| Observed Signal | Possible Cause | Investigation Direction |
|---|---|---|
| Rising timeouts, rising lock waits, rising deadlock retries | Lock contention or long lock-holding transactions | Inspect blocking transactions, record update ordering, transaction duration, and lock scope |
| Rising query timeouts, rising p95/p99, high CPU or I/O | Resource-intensive queries or execution plan regression | Compare execution plans, estimated vs. actual rows, read counts, and query statistics |
| Rising connection acquisition timeouts while server queries are not slow | Connection pool exhaustion or connections held too long | Check pool size, connection checkout duration, connection leaks, and active connections |
| Connection errors rising alongside network or server errors | Connectivity incident, failover, or server unavailability | Cross-reference server, driver, proxy, network logs, and failover events |
| Retry rate rising while logical failure rate has not yet risen | Retries are masking transient failures | Calculate added retry load, end-to-end latency, and retry success rate |
| Retries rising together with CPU, I/O, and timeouts | Retry amplification worsening overload | Cap retries, enforce backoff/jitter, and shed incoming load |
| Constraint or syntax errors rising after deployment | Incompatible application or data change | Check deployed version, migrations, input payloads, and SQL statements |

These relationships are investigative hypotheses, not definitive proof. Confirm them with traces, database logs, query statistics, and execution plans from the exact incident window.

## 7. Setting Goals and Alerts

Goals should describe outcomes that users or the business care about, while keeping operational metrics to explain underlying causes.

One way to define a logical-transaction-level SLI is the percentage of transactions completing successfully within the business time budget:

\[
\text{Success SLI} =
\frac{\text{Logical transactions succeeding within deadline}}{\text{Total valid logical transactions}}
\times 100\%
\]

Transactions completing after a retry can count as successful if they still finish within the business deadline. However, retry counts and latency for those transactions must still be tracked. If a transaction finishes after the user has already timed out, a technical commit does not equate to a successful user experience.

When setting goals, follow these steps:

1. Select business-meaningful transaction groups and clearly define the denominator.
2. Measure baselines across multiple time windows and representative workloads, including peak hours.
3. Choose completion deadlines based on application requirements; track p95/p99 to expose the distribution tail.
4. Set success rate goals, timeout limits, and retry thresholds grounded in baselines and acceptable impact levels.
5. Define the evaluation window, rules for excluding legitimate client cancellations, and handling for very low traffic periods.
6. Monitor trends over time and adjust goals as traffic or business requirements evolve.

Avoid setting a single threshold for all queries. A background reporting query may tolerate a much longer deadline than payment confirmation; the two groups require separate goals and alerts.

### Designing Useful Alerts

Prefer alerting when a metric breaches a threshold over a sustained window or degrades at an abnormal rate. Pair percentages with absolute counts to avoid false alarms when traffic is tiny. For example, a 50% timeout rate across two requests does not carry the same impact as 2% across tens of thousands of requests.

A baseline dashboard should include:

- Total logical transactions and total attempts.
- Attempt error rate and logical failure rate.
- Timeout rate broken down by wait stage.
- Retried transaction rate, retry count, and exhausted retry rate.
- p50, p95, and p99 latency for both logical transactions and individual attempts.
- Active connections, pool wait times, active transactions, and lock-waiting transactions.
- CPU, I/O, memory, cache hit ratio, or equivalent DBMS resource metrics.

## 8. Example Investigation of a Timeout Spike

Suppose after deploying a new release, inventory update operations begin showing higher p99 latency, more lock wait timeouts, and rising deadlock retries. Logical failure rate stays low because most transactions succeed after one retry.

An investigation can proceed as follows:

1. Compare before and after deployment for the same transaction type, time of day, and load level. Confirm the shift is not due to higher traffic or changed instrumentation.
2. Use traces to locate transactions with long lock wait durations; cross-reference with blocking transaction logs and concurrently updated records.
3. Check whether concurrent updater threads touch multiple records in inconsistent orders or hold transactions open while calling external services.
4. Inspect execution plans and indexes for the update statements or pre-update reads. Determine whether they scan overly broad data ranges or lock more rows than expected.
5. Test consistent lock acquisition ordering, narrower transaction scopes, or an appropriate index in a representative staging environment.
6. Re-run the exact same load scenario and compare timeouts, deadlocks, retries, p95/p99, CPU, and I/O. Only consider the change effective when metrics improve while data correctness remains intact.

In this example, a low logical failure rate is not enough to conclude the system is healthy. Retries masked final failures while inflating latency and execution counts. Attempt-level metrics expose the problem much earlier.

## 9. Instrumentation Implementation Notes

- Use counters for total attempts, errors, timeouts, and retries; use histograms for execution duration, connection wait duration, and lock wait duration.
- Use bounded labels such as `operation_type`, `outcome`, `error_class`, `timeout_stage`, and `database_cluster`. Never put transaction IDs, user IDs, or unparameterized SQL strings into metric labels.
- Synchronize clocks between application hosts and database servers so traces, logs, and events align accurately.
- Record both final outcomes and attempt histories. A logical transaction log can include attempt count, retry reason, and total elapsed time.
- Clearly distinguish timeouts enforced by the application, driver, connection pool, or DBMS. Multiple timeout layers can overlap; record which layer terminated the operation first.
- For DBMSs supporting structured error codes, classify by code rather than matching message text. For example, PostgreSQL uses SQLSTATE `40001` for serialization failure and `40P01` for deadlock detected; check documentation for your running version before building classifiers.
- Protect logs and traces from sensitive data. Record only what is needed for investigation, and enforce appropriate access controls and retention periods.
- Verify counter behavior across application restarts, failovers, and configuration reloads so you understand which metrics live on the server versus the application.

## 10. Post-Tuning Evaluation Checklist

When modifying SQL, indexes, pool settings, or retry policies, run the same workload scenario and verify the following points:

- [ ] Denominator and error classification rules are identical before and after.
- [ ] Attempt error rate and logical failure rate are reported separately.
- [ ] Timeouts are broken down by connection acquisition, lock wait, execution, and network/connection.
- [ ] Retried transaction rate, average attempts, and exhausted retry rate are tracked.
- [ ] p95/p99 latency and logical transaction completion times meet targets.
- [ ] CPU, I/O, memory, connections, and lock contention have not shifted into a new bottleneck.
- [ ] Retries are bounded, use backoff and jitter, and apply only to properly classified transient errors.
- [ ] Operations with side effects are protected by idempotency mechanisms or ambiguous-commit resolution handling.
- [ ] Output data remains correct under concurrency, rollbacks, deadlocks, and retries.
- [ ] Results are compared under identical load conditions, time windows, and metric definitions.

Error rates reveal which attempts fail; timeouts reveal which stage bounds operations; retries reveal how much extra work the system performs to finish transactions. Measuring each level separately and analyzing them alongside latency, execution plans, locks, and resources lets teams diagnose root causes clearly, set evidence-based targets, and prove that a performance change genuinely improves database operations.
