# SKIP LOCKED for Work Distribution and Full-Result Limitations

In a database-backed job queue, multiple workers often search simultaneously for an available job to process. If all workers read the first row and only then update its status, they can pick the exact same job. Explicit locking synchronizes job claiming; `SKIP LOCKED` lets a worker skip rows currently locked by other workers and keep looking for another row it can claim immediately.

This is a useful way to distribute work across multiple workers without forcing them to wait on the same row. However, `SKIP LOCKED` intentionally returns a result set that is **incomplete with respect to all matching rows**: rows currently locked may be skipped. Therefore, it fits queues or competitive claim workloads, but is inappropriate for queries requiring a complete read of every matching row, accurate reporting, or checking an invariant across the entire dataset.

## 1. The Problem of Multiple Workers Claiming the Same Job

Suppose the `job_queue` table has three waiting jobs:

| job_id | status | priority |
|---:|---|---:|
| 101 | READY | 10 |
| 102 | READY | 8 |
| 103 | READY | 5 |

Worker A and Worker B concurrently run a query to fetch the highest-priority job. If both merely `SELECT` the first row and only afterward run `UPDATE status`, both may read `job_id = 101` before either updates the status.

```text
Worker A                         Worker B
-----------------------------    -----------------------------
SELECT job 101                   SELECT job 101
UPDATE job 101 -> RUNNING        UPDATE job 101 -> RUNNING
Process job 101                  Also believes it claimed job 101
```

The application could process the same job twice. One fix is to lock the row before reading and updating. While A holds the lock on row 101, B must wait for that lock to be released. Yet if the queue has other jobs, B does not need to wait on 101; B can claim 102 immediately.

`SKIP LOCKED` supports exactly this pattern: when a query encounters a row locked by another transaction, it skips that row instead of waiting.

## 2. Meaning of FOR UPDATE SKIP LOCKED

In PostgreSQL, `SELECT ... FOR UPDATE` requests update locks on the selected rows. Row locks are held until the transaction ends. Another transaction requesting a conflicting lock on the same row must wait.

When adding `SKIP LOCKED`, the query does not wait on row-level locks it encounters; it skips them and keeps searching for other matching rows that can be locked immediately.

```sql
SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY priority DESC, job_id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

If Worker A has locked row 101, Worker B running the statement above can skip 101 and claim 102. Then B updates 102's status within the same transaction and commits.

`SKIP LOCKED` changes how row lock conflicts are handled. It does not mean:

- Skipping every kind of lock in the DBMS.
- Ignoring the `WHERE` clause or picking arbitrary rows automatically.
- Guaranteeing strict FIFO order across workers.
- Guaranteeing a job is executed exactly once across all failure scenarios.
- Returning all rows matching the condition.

In PostgreSQL, `SKIP LOCKED` skips row-level lock conflicts. Table-level locks are still acquired per normal rules, and the query can still wait on a conflicting table-level lock. Keep this in mind if a `SKIP LOCKED` query slows down due to DDL or table-level locks.

### 2.1. Comparing Lock Waiting, NOWAIT, and SKIP LOCKED

| Lock acquisition mode | When target row is held by another transaction | Suitable outcome |
|---|---|---|
| `FOR UPDATE` | Waits until lock can be acquired or transaction aborts/times out | When you need the exact matching row and can tolerate waiting |
| `FOR UPDATE NOWAIT` | Errors immediately if lock cannot be acquired | When you do not want to wait and want the app to handle the failure |
| `FOR UPDATE SKIP LOCKED` | Skips conflicting rows and continues searching for others | Queues, worker pools, and work distribution |

`NOWAIT` and `SKIP LOCKED` solve two different needs. `NOWAIT` states that if the lock cannot be granted immediately, the entire request fails. `SKIP LOCKED` states that a conflicting row is not needed for this claim attempt; try the next row.

## 3. Safe Job-Claiming Flow

A queue typically needs to perform three things in one atomic operation:

1. Select one or a batch of ready rows.
2. Lock the selected rows so other workers cannot claim them concurrently.
3. Transition status to running and record the claiming worker.

If row selection and status transition sit in the same transaction, the lock manager coordinates the workers. PostgreSQL can use a CTE combining `FOR UPDATE SKIP LOCKED` with `UPDATE ... RETURNING`:

```sql
WITH picked AS (
    SELECT job_id
    FROM job_queue
    WHERE status = 'READY'
      AND available_at <= now()
    ORDER BY priority DESC, created_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'RUNNING',
    locked_by = :worker_id,
    locked_at = clock_timestamp(),
    attempts = attempts + 1
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.payload, j.attempts;
```

The application executes the statement inside a transaction and commits right after receiving the row:

```sql
BEGIN;

-- Run the CTE UPDATE statement above.

COMMIT;
```

If `RETURNING` returns a row, the worker has claimed that job. If no row is returned, this claim attempt found no lockable row matching the filter and policy.

Updating `status`, `locked_by`, and `attempts` in the same statement avoids a gap between picking and marking the job. Other workers will not pick the same row while the first transaction holds the lock; after commit, other workers see the new status and no longer treat that row as `READY`.

### 3.1. Why Is UPDATE ... RETURNING Needed?

If the application runs a `SELECT` to fetch `job_id` and then runs a separate `UPDATE` without holding an appropriate transaction and lock, another worker could modify the row between the two statements.

`UPDATE ... RETURNING` returns the updated row's data within the same statement. Thus, the application receives the payload and job metadata upon a successful claim without opening an extra contention window.

### 3.2. Claiming Multiple Jobs in One Pass

A worker can claim a batch by increasing `LIMIT`:

```sql
WITH picked AS (
    SELECT job_id
    FROM job_queue
    WHERE status = 'READY'
      AND available_at <= now()
    ORDER BY priority DESC, created_at, job_id
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'RUNNING',
    locked_by = :worker_id,
    locked_at = clock_timestamp(),
    attempts = attempts + 1
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.payload;
```

Each worker can claim up to 20 rows in this pass. Larger batches reduce database round trips, but can leave one worker holding many jobs while other workers sit idle. Batch size should reflect processing time, worker count, payload size, and recovery behavior if a worker stops mid-batch.

## 4. When Should the Transaction End?

An important design choice is whether to keep the transaction open throughout job processing or commit immediately after claiming.

### 4.1. Holding the Lock During Processing

A worker can run `SELECT ... FOR UPDATE SKIP LOCKED`, process the job, and only then update status and commit. Throughout processing, the row lock remains held.

```text
BEGIN
  Claim job and hold row lock
  Process job for several seconds/minutes
  Mark DONE
COMMIT (release lock)
```

This approach can be useful if processing is short, stays entirely inside the database, and needs to commit/roll back as a single transaction. However, if processing is slow or calls external services, a long transaction holds locks for a long time, causes other workers to skip that row, ties up connections, and may retain snapshots or other resources longer than necessary.

If the worker crashes, the database rolls back the transaction and releases the lock, yet any external side effects outside the transaction may already have occurred and cannot be rolled back. Therefore, keeping a transaction open while making HTTP calls, running external programs, or waiting on users is usually a poor design.

### 4.2. Claim and Commit, Then Process

A more common pattern is claiming the job in a short transaction, updating status, and committing immediately. The worker processes outside the transaction; once finished, it opens another transaction to mark completion.

```text
Transaction 1:
  Claim job using SKIP LOCKED
  Change READY -> RUNNING
  COMMIT

Process job outside transaction

Transaction 2:
  Change RUNNING -> DONE
  COMMIT
```

After the first commit, the row lock is released. Other workers will not re-claim the row because its status is already `RUNNING`. This design avoids holding a transaction open for the duration of task execution.

However, if the worker stops after committing the claim but before finishing, the row can get stuck in `RUNNING`. The queue needs a lease/timeout mechanism so another worker can reclaim the job after the claim expires.

## 5. Leases, Timeouts, and Dead-Worker Recovery

In the claim-then-commit model, the `RUNNING` state needs an ownership expiration. A **lease** (time-bounded processing right) typically includes:

- The worker currently owning the job.
- The lease expiration timestamp (`locked_until`).
- A claim token or version number identifying the current claim attempt.
- Attempt count (`attempts`) and start timestamp.

Illustrative schema example:

```sql
CREATE TABLE job_queue (
    job_id       bigint PRIMARY KEY,
    payload      jsonb NOT NULL,
    status       text NOT NULL,
    priority     integer NOT NULL DEFAULT 0,
    available_at timestamptz NOT NULL DEFAULT now(),
    created_at   timestamptz NOT NULL DEFAULT now(),
    locked_by    text,
    locked_at    timestamptz,
    locked_until timestamptz,
    lease_token  uuid,
    attempts     integer NOT NULL DEFAULT 0
);
```

A worker only claims rows that are `READY`, or `RUNNING` rows whose lease has expired according to the recovery policy. Update both the lease and token in the same claim operation.

```sql
WITH picked AS (
    SELECT job_id
    FROM job_queue
    WHERE (status = 'READY' AND available_at <= now())
       OR (status = 'RUNNING' AND locked_until < now())
    ORDER BY priority DESC, available_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'RUNNING',
    locked_by = :worker_id,
    locked_at = clock_timestamp(),
    locked_until = now() + interval '2 minutes',
    lease_token = :new_lease_token,
    attempts = attempts + 1
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.payload, j.lease_token, j.locked_until;
```

This is a general pattern; recovery conditions, lease duration, retry limits, and expired-job handling must match business requirements. Some systems use a separate claim history table or `RETRY`/`FAILED` statuses instead of folding expired-lease rows directly into the claim predicate.

### 5.1. Why Is a Lease Token Needed?

Suppose Worker A claims a job with `token-A`, but takes too long. The lease expires and Worker B reclaims the job with `token-B`. Later, A wakes up and tries to mark the job done. If A updates only by `job_id`, it could overwrite the state of the new claim owned by B.

The token lets the update condition verify that the worker still owns the exact claim:

```sql
UPDATE job_queue
SET status = 'DONE',
    locked_by = NULL,
    locked_until = NULL
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :lease_token;
```

If 0 rows are updated, the token expired or the row is no longer in the expected state. The stale worker must not overwrite the new worker's outcome.

A random token identifies a specific claim. For systems needing to protect an external resource from a stale worker that keeps running, a monotonically increasing fencing token may be required, and the target system must validate the token as well. Checking a token solely in the database cannot stop an old worker from sending commands to an external service if that service does not participate in the protocol.

### 5.2. Renewing the Lease

If a job has a long or unpredictable processing time, the worker can periodically extend the lease:

```sql
UPDATE job_queue
SET locked_until = now() + interval '2 minutes'
WHERE job_id = :job_id
  AND status = 'RUNNING'
  AND lease_token = :lease_token;
```

The worker must treat renewal as successful only if the statement updates exactly one row. If 0 rows are updated, the lease was lost or the claim was superseded; the worker should stop processing if it can do so safely.

Too short a lease can cause jobs to be reclaimed while a worker is still working. Too long a lease slows recovery when a worker truly dies. Choose durations based on processing-time distributions, periodic renewals, and maximum attempt limits.

## 6. SKIP LOCKED Does Not Guarantee Exactly-Once

`SKIP LOCKED` resolves contention when multiple workers select rows in the database. By itself, it cannot guarantee that an external side effect runs exactly once.

For example, a worker performs these steps:

1. Claims the job and commits `RUNNING` status.
2. Sends a payment request to an external service.
3. The payment service processes it successfully.
4. The worker crashes before updating status to `DONE`.
5. The lease expires and another worker reclaims the job.
6. The payment request is sent a second time.

The database cannot roll back a payment already accepted by another service. Therefore, queues like this normally provide **at-least-once** semantics: a job may be redelivered if completion has not been acknowledged.

To avoid duplicate effects, handlers should be idempotent (processing the same request multiple times produces a single business outcome). You can use:

- A stable idempotency key derived from `job_id` or the business operation.
- A table recording processed outcomes with a unique constraint.
- A transactional outbox/inbox to coordinate database changes with event publishing.
- Fencing tokens if the target resource supports rejecting commands from workers with stale tokens.

Do not claim a system is exactly-once merely because a row is locked with `SKIP LOCKED`. End-to-end exactly-once requires a protocol spanning database, worker, and target system; in many applications, at-least-once paired with idempotency is the more practical choice.

## 7. Important Limitation: Incomplete Results

`SKIP LOCKED` is designed not to wait on locked rows. Consequently, the returned result set depends on lock state at the moment the query executes.

Suppose there are 5 `READY` rows, but the first two are locked by another worker:

```text
In priority order:

job 101  READY  [locked by A]  -> B skips
job 102  READY  [locked by A]  -> B skips
job 103  READY  [unlocked]     -> B claims
job 104  READY  [unlocked]     -> B may also claim if LIMIT permits
job 105  READY  [unlocked]     -> may remain
```

B's result is not all `READY` rows. It is the matching rows that could be locked immediately during B's query pass.

### 7.1. Returning Zero Rows Does Not Mean the Queue Is Empty

If the query returns 0 rows, several possibilities exist:

- No jobs match the condition.
- Matching jobs exist, but all are currently locked by other workers.
- Jobs have not reached their `available_at` timestamp yet.
- Filter conditions or queue statuses do not match.
- Other workers just claimed the rows right before this query could lock them.

Thus, an empty result only means **this claim attempt retrieved no rows**. It does not prove no work remains in the system. The worker can wait briefly, listen for queue wake-up notifications, or retry with bounded backoff.

### 7.2. Do Not Use for Accurate Counts or Complete Reports

The following query is inappropriate if the goal is counting all `READY` jobs:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'READY'
FOR UPDATE SKIP LOCKED;
```

It skips locked rows. A report based on that set will miss data depending on active workers and current locks. Similarly, do not use `SKIP LOCKED` to:

- Export a complete list of all orders, customers, or transactions matching a condition.
- Check an exact count of rows in a group.
- Generate financial or reconciliation reports requiring complete records.
- Confirm the non-existence of a row matching a condition.
- Verify invariants across an entire dataset.

For queries requiring complete results, use a read mechanism with appropriate semantics: ordinary queries at the required isolation level, constraints, Serializable transactions, or explicitly designed locking/range mechanisms. Do not add `SKIP LOCKED` just to make a query run faster if missing rows corrupts business results.

### 7.3. Results May Not Reflect Global Priority Order

`ORDER BY priority DESC` sorts rows the query can process, yet higher-priority locked rows can be skipped. Another worker may pick up a lower-priority job first.

For example, job 101 with priority 100 is locked by A; B skips it and claims job 102 with priority 20. Hence, `SKIP LOCKED` does not guarantee that workers across the entire system always process strictly in global priority order. It prioritizes forward progress and concurrency over waiting on the head-of-line row.

If business rules strictly require strict FIFO or strict priority, you must design a different coordination mechanism, such as a sequential dispatcher, partitioned queues by group, or locking a coordinator resource. That approach can lower throughput and create hotspots, so weigh actual requirements carefully.

### 7.4. Starvation Can Occur

A row repeatedly locked for long periods or continually sitting among rows picked first by other workers can be skipped across many cycles. That job can wait longer than newer jobs with lower priority.

To reduce starvation:

- Keep claim transactions short and do not hold row locks across long tasks.
- Use bounded leases to recover abandoned rows.
- Monitor the age of `READY` and `RUNNING` jobs.
- Increase priority over wait time (aging) if business rules permit.
- Partition queues by job type or tenant so one group does not monopolize workers.
- Alert when job wait age exceeds thresholds.

No simple `ORDER BY` completely eliminates starvation when rows can stay locked or competing workers keep arriving.

## 8. Ordering, LIMIT, and Pagination

Queues commonly use `ORDER BY` to prioritize jobs. Include a deterministic tie-breaker column, such as `job_id`, to handle rows with identical priority:

```sql
ORDER BY priority DESC, available_at, job_id
```

Without a deterministic tie-breaker, the order among equal-priority rows can shift with execution plans and data layout. Even with a deterministic order, however, `SKIP LOCKED` can still skip a locked leading row.

Do not apply ordinary offset pagination to a continuously mutating worker queue:

```sql
-- Not a safe claim pagination pattern for a concurrent queue
SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY job_id
OFFSET 100 LIMIT 20
FOR UPDATE SKIP LOCKED;
```

As other workers claim or finish rows, offset positions shift. A worker can miss rows or encounter different rows across passes. Queues typically claim the next batch from currently eligible rows rather than using offsets as if paging over a static report.

If you need to scan the whole dataset for reconciliation, use an appropriate snapshot/read transaction or a dedicated export mechanism. Do not treat `SKIP LOCKED` batches as complete, non-overlapping pages of a shared snapshot.

## 9. Indexes and Queue Performance

When many workers continuously look for ready jobs, the claim query must filter and sort efficiently. Without a suitable index, each worker may scan many rows only to skip most of them because they are locked.

In PostgreSQL, for example, consider a partial index for `READY` rows:

```sql
CREATE INDEX idx_job_queue_ready
ON job_queue (priority DESC, available_at, job_id)
WHERE status = 'READY';
```

The index must match the actual filter predicates and priority ordering. If the query also claims expired-lease `RUNNING` rows, that branch may need its own index or strategy. A wide index over the entire table is not always better than a partial index.

Metrics to measure:

- Number of rows scanned before finding a lockable batch.
- Ratio of `READY` rows to completed or failed rows.
- Number of workers contending on the same queue/partition.
- Row lock hold times and transaction durations.
- Frequency of empty claim results even when jobs remain in the queue.
- Latency from `created_at` to claim and from claim to completion.
- Lease expiration rate and job redelivery frequency.

As a queue table accumulates finished rows, an archive or retention-based deletion policy may be needed. Do not immediately delete records needed for auditing, retries, or idempotency.

## 10. Query Restrictions and Lock Scope

`FOR UPDATE SKIP LOCKED` applies to rows the DBMS can lock within the query. In PostgreSQL, locking clauses cannot be used with certain aggregate query forms like `GROUP BY`, `HAVING`, `DISTINCT`, or aggregate functions at the same query level. A common pattern is selecting base rows in a CTE, locking them, and then updating; aggregation or reporting happens in separate queries.

Furthermore, `SKIP LOCKED` does not bypass table locks or other locks required by the statement. A query can still wait on a table lock, advisory lock, or other resource. It also does not skip rows hidden by visibility rules or `WHERE` predicates; it only skips row-level lock conflicts according to the DBMS's mechanism.

If a query joins multiple tables, understand clearly which tables are being locked. In PostgreSQL, you can specify the target table for the locking clause—for example, `FOR UPDATE OF j SKIP LOCKED`—to restrict locking to rows from table alias `j`. Unnecessarily locking rows from other tables can increase contention.

Example:

```sql
SELECT j.job_id, q.name
FROM job_queue AS j
JOIN queue_type AS q ON q.queue_type_id = j.queue_type_id
WHERE j.status = 'READY'
ORDER BY j.priority DESC, j.job_id
LIMIT 10
FOR UPDATE OF j SKIP LOCKED;
```

In PostgreSQL, `OF j` specifies that rows from `job_queue` are locked. Confirm exact syntax and join behavior for your specific DBMS.

## 11. Differences Across Database Management Systems

Names and syntax can differ across products. Do not assume every system implements `SKIP LOCKED` identically to PostgreSQL.

| DBMS | Common mechanism | Key caveats |
|---|---|---|
| PostgreSQL | `FOR UPDATE SKIP LOCKED` or other appropriate locking clauses | Skips row-level lock conflicts; table-level locks follow normal rules. Fits queues, intentionally returns incomplete results. |
| MySQL InnoDB | `SELECT ... FOR UPDATE SKIP LOCKED` (MySQL 8.0+) | Uses locking reads; lock scope depends on indexes, isolation level, and access path. Check gap/next-key locking and statement limits. |
| Oracle | `SELECT ... FOR UPDATE SKIP LOCKED` | Commonly used for multiple consumers picking distinct rows; cursor syntax and query restrictions depend on version. |
| SQL Server | `READPAST` combined with locking hints in certain queue patterns | `READPAST` has its own behavior and limits; may not skip page locks, depends on isolation level and settings. Not an exact drop-in equivalent. |

SQL examples in this lesson primarily use PostgreSQL. When implementing on MySQL, Oracle, or SQL Server, consult official documentation for your version, isolation level, lock types, and execution plans. In particular, do not substitute a similarly named hint for `SKIP LOCKED` and assume identical semantics.

## 12. Building a Worker Loop with Backoff

A worker typically loops through claiming, processing, and completing jobs. When no job can be claimed, it should not spin tightly and generate pointless query load.

```text
while worker_is_running:
    job = claim_one_job_with_skip_locked()

    if job is empty:
        wait_for_notification_or_backoff()
        continue

    try:
        process_idempotently(job)
        mark_done_if_lease_token_matches(job)
    catch retryable_error:
        schedule_retry_if_lease_token_matches(job)
    catch permanent_error:
        mark_failed_if_lease_token_matches(job)
```

Backoff can increase gradually up to a cap with added jitter so multiple workers do not wake up and query the queue at the exact same instant. If the system supports notifications, workers can combine notifications with periodic polling since notifications should not be the sole source of truth; a worker can miss signals during disconnects.

When a claim returns empty, the worker can wait briefly and retry. It should not conclude the queue is drained until an explicit termination protocol confirms it—for instance, producers have closed the queue, no `READY`/`RUNNING`/`RETRY` jobs remain, and no worker holds a valid lease.

## 13. Inspecting Queue State Without SKIP LOCKED

To observe job counts, use an appropriate statistical read query instead of the claim query:

```sql
SELECT status, count(*)
FROM job_queue
GROUP BY status
ORDER BY status;
```

This query omits `SKIP LOCKED`, so it counts visible rows according to the statement's snapshot/isolation level. In a continuously changing system, the numbers remain a point-in-time snapshot and can change immediately afterward; however, it does not intentionally omit rows merely because a worker currently locks them.

To inspect the longest-waiting jobs:

```sql
SELECT job_id, priority, created_at, status, locked_by, locked_until
FROM job_queue
WHERE status IN ('READY', 'RUNNING')
ORDER BY created_at, job_id
LIMIT 50;
```

This is a monitoring query. It can read rows locked by workers according to the DBMS's read semantics without claiming or altering ownership. If you need a consistent audit report across multiple tables or statements, choose an isolation level and transaction suitable for that requirement.

## 14. Common Design Mistakes

- **Select first, then lock:** two workers read the same row before updating status. Lock and update within the same transaction/statement.
- **Holding transactions during long tasks:** row locks, connections, and snapshots can be held too long. Claim, commit, and process with a lease instead.
- **No lease or recovery mechanism:** a worker dying after claiming leaves rows stuck in `RUNNING` forever.
- **Not checking the token on completion:** a stale worker can overwrite the result of a worker that reclaimed the lease.
- **Assuming SKIP LOCKED guarantees exactly-once:** a crash between an external side effect and commit can cause job re-execution; idempotency is required.
- **Treating an empty result as an empty queue:** matching rows might simply be locked or not yet due to run.
- **Using SKIP LOCKED for reports:** results intentionally omit locked rows and are therefore incomplete.
- **Assuming ORDER BY guarantees global FIFO:** locked higher-priority rows can be skipped so workers move on to lower-priority rows.
- **Not monitoring starvation:** a row can be skipped repeatedly or have its lease expire over and over.
- **Using unsuitable indexes:** workers scan many rows, increasing CPU/I/O and time spent finding claimable rows.

## 15. Checklist for Choosing SKIP LOCKED

Before adopting `SKIP LOCKED`, verify the following conditions clearly:

1. **Is this distributing work to consumers?** Each worker only needs a subset of ready work it can process immediately, without viewing the whole queue in one pass.
2. **Can locked rows be temporarily skipped?** If strict ordering or complete results are mandatory, `SKIP LOCKED` does not directly satisfy the requirement.
3. **Is claiming atomic?** Selection, locking, and status transition must reside in the same transaction or a statement with safe semantics.
4. **Does the transaction finish promptly?** Avoid holding row locks across long tasks unless truly necessary.
5. **Is there dead-worker recovery?** Design leases, timeouts, retries, and failure states.
6. **Are duplicate side effects prevented?** Use idempotency keys or an equivalent mechanism for operations that may be redelivered.
7. **Is the queue observable?** Track job age, attempt counts, lease expirations, empty claims, throughput, and wait times.
8. **Does the query have an appropriate index?** Measure execution plans and lock contention under concurrent load.

## 16. Key Takeaways

- `FOR UPDATE SKIP LOCKED` lets a worker skip row-level locked rows and claim other immediately lockable rows.
- Selecting rows, locking them, and updating status in the same transaction prevents two workers from claiming the same row.
- Claiming and committing quickly, then processing with a lease, avoids holding transactions open across long tasks.
- Leases require tokens or a fencing mechanism so stale workers cannot overwrite newer claims; external side effects still need idempotency.
- `SKIP LOCKED` does not guarantee exactly-once execution, strict FIFO, fairness, or complete results.
- An empty result does not prove the queue is empty; matching rows may currently be locked by other workers.
- Do not use `SKIP LOCKED` for reports, reconciliation, exact counts, or checks requiring all matching rows.
- `ORDER BY` sorts rows claimable in the current pass; locked high-priority rows can still be skipped.
- Specific behavior and syntax differ among PostgreSQL, MySQL, Oracle, and SQL Server; verify against the deployed DBMS.

`SKIP LOCKED` is a highly useful concurrency coordination tool when the goal is letting multiple workers pick up distinct jobs without waiting on the same row. It achieves that throughput by accepting that each pass sees only the subset of rows lockable right now. When business requirements call for a complete list or an exact conclusion over the entire dataset, use appropriate read and isolation mechanisms instead of skipping locked rows.
