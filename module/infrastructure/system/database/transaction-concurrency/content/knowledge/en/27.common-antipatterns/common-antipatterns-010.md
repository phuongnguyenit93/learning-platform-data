# Using SKIP LOCKED for Queries Requiring a Complete Result Set

`SKIP LOCKED` is an option in some database management systems that allows a query to skip rows currently locked by another transaction instead of waiting for those locks to be released. This is useful when multiple workers pull work from a queue: each worker can claim rows not yet held by another worker.

However, skipping locked rows also means the query result **is no longer the full set of rows matching the condition**. A query requiring a complete list, accurate reporting, reconciliation, export, or business invariant validation can silently omit data if it uses `SKIP LOCKED`. A result missing rows does not necessarily raise an error; the query can still succeed and return a subset.

Therefore, distinguish between two goals: claiming some work currently available to process, and reading or locking every matching row at a snapshot. `SKIP LOCKED` fits the first goal; it is not a safe way to speed up the second.

## 1. How does `SKIP LOCKED` change the meaning of results?

Suppose the `orders` table has 5 orders in the `PENDING` state. Transaction T1 has locked order number 2 to update it. T2 executes:

```sql
SELECT order_id, status
FROM orders
WHERE status = 'PENDING'
ORDER BY order_id
FOR UPDATE SKIP LOCKED;
```

T2 may receive rows 1, 3, 4, and 5, while row 2 satisfies the predicate yet is skipped because T1 holds a lock on it. The query does not warn that a row was omitted; it returns the rows T2 could lock immediately.

```text
Matching rows:           1   2   3   4   5
                             ^
                             T1 holds lock

T2 using SKIP LOCKED:    1   -   3   4   5
                          skipped
```

If T2 uses a normal locking query, it may have to wait for T1 to finish before locking and reading row 2. If T2 uses `NOWAIT`, the query can fail immediately upon hitting a lock conflict instead of skipping that row.

### Three distinct behaviors

| Query mode | When hitting a locked row | Result semantics |
| --- | --- | --- |
| Default lock, wait | Waits for the lock-holding transaction to finish | Can still fetch the row after the lock is released; higher latency |
| `NOWAIT` | Fails immediately if lock cannot be acquired | Caller knows the read/claim could not complete and can retry or report busy |
| `SKIP LOCKED` | Skips rows that cannot be locked | Returns a subset of lockable rows; completeness is not guaranteed |

The key point: `SKIP LOCKED` does not merely change wait time. It changes the set of rows returned by the query. Applications must treat it as a best-effort result that can omit rows.

## 2. Why can results miss rows without raising an error?

Row locks exist to protect concurrent operations. When one transaction holds an exclusive lock on a row, another transaction cannot immediately acquire a conflicting lock on that same row.

With `FOR UPDATE SKIP LOCKED`, the database inspects matching rows one by one. If a row is locked by another transaction, the database skips it and continues scanning for other rows. The query can finish normally with fewer rows than matched the predicate initially.

Consider a report needing all unpaid invoices:

```sql
SELECT invoice_id, amount
FROM invoice
WHERE status = 'UNPAID'
FOR UPDATE SKIP LOCKED;
```

If another transaction is locking an invoice, the report may miss that invoice. If the application sums `amount` from the returned rows and uses that total for financial reconciliation, the total will be lower than reality.

No exception signals that data was omitted. This is intentional behavior of `SKIP LOCKED`, not a database execution bug.

## 3. `SKIP LOCKED` fits job queues

A typical use case is multiple workers pulling `READY` jobs. Each worker wants to claim a small batch without waiting on jobs already held by other workers.

Suppose the queue table is:

```sql
CREATE TABLE job_queue (
    job_id       BIGINT PRIMARY KEY,
    status       VARCHAR(20) NOT NULL,
    priority     INTEGER NOT NULL DEFAULT 0,
    created_at   TIMESTAMP NOT NULL,
    worker_id    VARCHAR(80),
    claimed_at   TIMESTAMP,
    attempt_count INTEGER NOT NULL DEFAULT 0
);
```

Two workers can query `READY` jobs concurrently. T1 locks several rows first; T2 skips those rows and picks other rows. Thus workers do not stall just because the top job in the list is being claimed by another worker.

### PostgreSQL example: claim and update in one transaction

```sql
BEGIN;

WITH candidates AS (
    SELECT job_id
    FROM job_queue
    WHERE status = 'READY'
    ORDER BY priority DESC, created_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 10
)
UPDATE job_queue AS j
SET status = 'PROCESSING',
    worker_id = :worker_id,
    claimed_at = clock_timestamp(),
    attempt_count = attempt_count + 1
FROM candidates AS c
WHERE j.job_id = c.job_id
RETURNING j.job_id, j.priority, j.created_at;

COMMIT;
```

The query selects up to 10 lockable jobs, updates their status inside the same transaction, and returns the claimed list. Once committed, other workers see those jobs are no longer `READY`.

The result may contain 0 to 10 rows. If the first 10 jobs are locked, the worker can grab subsequent unlocked jobs; if no claimable jobs remain, the result may be empty even while `READY` jobs held by other workers exist.

Selection and updating must occur in the same transaction. If the application SELECTs a list of IDs, commits or releases locks, and then UPDATEs in another transaction, two workers can observe and claim the same job.

### MySQL/InnoDB example: locking read then update

In MySQL 8.0 with InnoDB, a locking read can be used:

```sql
START TRANSACTION;

SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY priority DESC, created_at, job_id
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Application keeps the ID list on the same connection/transaction.
UPDATE job_queue
SET status = 'PROCESSING',
    worker_id = :worker_id,
    claimed_at = CURRENT_TIMESTAMP,
    attempt_count = attempt_count + 1
WHERE job_id IN (:claimed_ids)
  AND status = 'READY';

COMMIT;
```

The application must execute SELECT and UPDATE on the same connection and transaction, verify the updated row count, and process only IDs actually claimed. If SELECT returns an empty list, do not construct an UPDATE with an invalid ID list.

`SKIP LOCKED` in InnoDB is meant for locking reads and intentionally returns an inconsistent view; it suits queue-like tables. It does not make reporting queries or operations requiring complete sets safe. Check documentation for your exact MySQL version and replication setup; locking reads and statements based on them carry specific caveats.

### SQL Server example: `READPAST` is a similar mechanism, not identical

SQL Server commonly uses table hints for queues:

```sql
BEGIN TRANSACTION;

;WITH candidates AS (
    SELECT TOP (@batch_size) *
    FROM dbo.job_queue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE status = 'READY'
    ORDER BY priority DESC, created_at, job_id
)
UPDATE candidates
SET status = 'PROCESSING',
    worker_id = @worker_id,
    claimed_at = SYSUTCDATETIME(),
    attempt_count = attempt_count + 1
OUTPUT inserted.job_id, inserted.priority, inserted.created_at;

COMMIT TRANSACTION;
```

`READPAST` skips certain row-level locks instead of waiting; `UPDLOCK` requests an update lock during reads to coordinate claiming; `ROWLOCK` hints a preference for row locks. This is a common queue pattern, yet `READPAST` is not identical to PostgreSQL/MySQL `SKIP LOCKED` syntax.

In particular, `READPAST` does not skip page-level locks. Usage conditions also depend on isolation level and `READ_COMMITTED_SNAPSHOT`; some configurations require `READCOMMITTEDLOCK` to use this hint combination properly. `ROWLOCK` is a hint, not an absolute guarantee that the engine will always lock row by row. Consult SQL Server documentation for your version and database isolation level.

### Oracle

Oracle supports `SELECT ... FOR UPDATE SKIP LOCKED` for multi-consumer queue patterns. The core semantics remain skipping rows that cannot be locked immediately, so the result set can omit rows matching the predicate. Use it for claiming independently processable work, not for queries requiring complete data.

## 4. Queries needing a complete result set must not skip locked rows

A query needing completeness usually has one of these goals:

- Reconciling all transactions, invoices, or ledger entries.
- Exporting full data for reporting, auditing, or migrations.
- Summing total money, inventory counts, or matching record counts.
- Checking a business invariant across every row in a group.
- Fetching a complete list for user review or processing.
- Selecting all rows to lock before applying an atomic modification.

If the query uses `SKIP LOCKED`, locked rows can drop out of the result. Then:

- Monetary totals may be understated.
- Record counts may be lower than actual.
- A row needing processing may be missing from an export.
- Condition checks may reach the wrong conclusion by skipping critical rows.
- Pagination may skip locked rows and fail to guarantee a complete traversal.

Example checking total unpaid invoice amount:

```sql
-- Do not use SKIP LOCKED for calculations requiring completeness.
SELECT COALESCE(SUM(amount), 0) AS unpaid_total
FROM invoice
WHERE status = 'UNPAID';
```

With an ordinary consistent read, MVCC lets the database return versions matching the snapshot without dropping rows just because another transaction is updating them. If business rules require locking rows for processing, use a blocking locking read or an appropriate isolation mechanism.

## 5. Distinguishing complete snapshot reads from complete locking reads

Not every completeness-critical query needs row locks. Determine whether the query wants to read a snapshot or acquire write ownership over the rows.

### Needing only a complete read at a snapshot

Use a plain `SELECT` at the right isolation level. In MVCC engines, readers can read committed versions matching their snapshot even while writers update rows. Readers do not need `SKIP LOCKED` to avoid row-lock waits during normal snapshot reads.

Example:

```sql
SELECT invoice_id, amount, status
FROM invoice
WHERE status = 'UNPAID'
ORDER BY invoice_id;
```

If multiple statements must see the exact same snapshot, pick the transaction isolation level providing those semantics in your engine. `READ COMMITTED` typically creates a snapshot per statement; `REPEATABLE READ` or snapshot isolation can preserve a steadier snapshot depending on the DBMS.

### Needing to lock every row to be processed

Use a locking read without `SKIP LOCKED` so conflicting locks are waited on until released:

```sql
BEGIN;

SELECT invoice_id, amount
FROM invoice
WHERE status = 'UNPAID'
ORDER BY invoice_id
FOR UPDATE;

-- Process all locked rows completely.

COMMIT;
```

The query may wait if another transaction holds locks. This is an appropriate cost when completeness outweighs immediate return. Design short transactions, consistent lock ordering, and timeout/deadlock handling.

Note that locking existing rows does not automatically protect every predicate against new INSERTs. If the invariant is "no row is added to this range" or a sum across all rows stays under a cap, understand range/predicate locking and isolation levels; you may need `SERIALIZABLE`, a guard row, or appropriate constraints.

### Wanting to fail fast instead of waiting

`NOWAIT` is useful when the caller must know immediately that all required locks could not be acquired:

```sql
SELECT invoice_id, amount
FROM invoice
WHERE status = 'UNPAID'
ORDER BY invoice_id
FOR UPDATE NOWAIT;
```

On conflict, the database raises an error instead of returning a subset. The application can roll back and retry the entire operation later, or return a "busy" status. This is clearer than `SKIP LOCKED` whenever missing any row makes the business operation invalid.

## 6. `SKIP LOCKED` is not a substitute for pagination

A common mistake is combining `LIMIT` and `SKIP LOCKED` to paginate a list a user needs to browse completely. Locked rows can be skipped in the current page, and lock states can change between queries.

Example:

```sql
SELECT order_id
FROM orders
WHERE status = 'PENDING'
ORDER BY order_id
LIMIT 20
FOR UPDATE SKIP LOCKED;
```

If the first 5 rows are locked, the query may return the next 20 rows. On the following page, using an offset or cursor that ignores skipped rows can produce missing rows, duplicates, or shifting order depending on pagination style and concurrent state.

Even if a later scan eventually sees rows once unlocked, that does not guarantee a given export captured all rows at one consistent snapshot. `SKIP LOCKED` is designed to distribute available work, not produce a complete, stable snapshot.

For long exports or reports, consider:

- Using an appropriate snapshot/transaction so pages see the same dataset.
- Using keyset pagination on a stable key instead of large offsets.
- Materializing an ID list or data snapshot at export start if business rules require a clear point in time.
- Closing transactions/cursors promptly to avoid holding snapshots too long and pressuring MVCC.
- If processing row by row, using a dedicated queue/claim mechanism and tracking completion state instead of treating `SKIP LOCKED` as a complete traversal.

## 7. `SKIP LOCKED` can cause starvation

Suppose a high-priority job is repeatedly held for a long time by one worker. Other workers continuously use `SKIP LOCKED` and process jobs behind it. That high-priority job can be skipped across many rounds and wait a very long time before execution.

This is starvation: a row repeatedly goes unpicked despite satisfying the condition.

Common causes:

- A worker claims a job and dies or hangs, holding the transaction/lock for a long time.
- High-priority jobs happen to be locked whenever other workers scan.
- A group of jobs has very long execution times.
- Fixed priority ordering repeatedly pushes lower-priority rows back.
- Many workers scan the same key region and repeatedly skip the same rows.

Mitigations for starvation:

1. Keep claim transactions short; commit `PROCESSING` state and execute outside the transaction.
2. Use leases (`claimed_at`, `lease_until`) to recover jobs abandoned by workers.
3. Increase priority with wait age (aging) if business rules allow.
4. Bound processing times and retry counts.
5. Monitor the age of the oldest `READY` job, not just aggregate throughput.
6. Partition queues by job type or tenant if one hot job group starves another.

`SKIP LOCKED` does not automatically guarantee fairness or global processing order. `ORDER BY` establishes preference among rows the query can lock, yet locked rows can still be skipped.

## 8. Do not hold row locks for the entire job-processing duration

A queue design typically only needs locks to claim the job, then commits the claim state. Do not hold transactions and row locks while a worker calls HTTP APIs, processes files, or runs long tasks.

Recommended pattern:

```text
Short transaction:
  pick unclaimed job via SKIP LOCKED
  update status = PROCESSING, worker_id, lease_until
COMMIT

Process job outside transaction

Short transaction:
  verify worker/lease still valid
  record outcome and status = DONE
COMMIT
```

If the worker dies after claiming but before finishing, lease expiration lets another worker reclaim the job. Since a job may run more than once, the job's business effect must be idempotent or carry a dedicated idempotency key.

If processing the job and updating the outcome sit inside one long transaction, the worker holds locks long, forcing other workers to skip many rows and increasing starvation risk. It can also strain locks, undo/version storage, and connection pools.

## 9. Distinguish "currently locked" from "does not match condition"

An empty result from a `SKIP LOCKED` query does not mean no matching data remains. There are at least three possibilities:

- No rows satisfy the predicate.
- Matching rows exist, but all of them are currently locked.
- Some rows match and some are locked; the query returns the lockable portion.

Therefore, a job-fetching API should not interpret an empty result as "the queue is completely empty" if other workers may currently hold jobs. It can return "no jobs currently available" or wait/backoff and retry.

If business logic needs to know accurately how many unfinished jobs remain in the queue, run a separate count/statistics query with appropriate read semantics; never infer queue totals from claimed batch sizes.

## 10. `SKIP LOCKED` does not protect aggregate or predicate invariants

A query using `SKIP LOCKED` merely avoids waiting on row locks it encounters. It provides no predicate-wide locking mechanism, does not protect non-existent rows, and does not guarantee every row in a group was inspected.

Example checking reservation count:

```sql
SELECT reservation_id
FROM reservation
WHERE room_id = 7
FOR UPDATE SKIP LOCKED;
```

If a reservation is currently locked, the query skips it. If the application counts the returned rows and concludes the room still has capacity, that decision can be wrong because actual reservations exceed the returned count.

To protect capacity invariants, consider:

- Locking a guard row representing the room and computing totals under an appropriate snapshot.
- Maintaining an aggregate `reserved_count` row and using a conditional UPDATE.
- Using database constraints if the rule can be expressed directly.
- Using `SERIALIZABLE` when invariants depend on multi-row predicates and the database must detect non-serializable schedules.

If business logic must lock every current reservation, use a blocking locking read and also design protection against new INSERTs into the predicate using an appropriate mechanism. `SKIP LOCKED` cannot replace that step.

## 11. Differences across DBMSs

Do not assume `SKIP LOCKED` syntax and behavior are identical across every engine.

| DBMS | Mechanism | Key notes |
| --- | --- | --- |
| PostgreSQL | `FOR UPDATE SKIP LOCKED` and related locking clauses | Returns an inconsistent view, suited for queues; can still wait on table-level locks |
| MySQL/InnoDB | `SELECT ... FOR UPDATE SKIP LOCKED` or suitable locking reads | Applies only to locking reads; skips row locks, though table-level locks can still wait; check version/replication |
| Oracle | `SELECT ... FOR UPDATE SKIP LOCKED` | Used for multi-consumer queues; results can skip locked rows |
| SQL Server | `READPAST` combined with `UPDLOCK` and usually `ROWLOCK` | Not identical; does not skip page locks and has isolation/RCSI conditions |
| SQLite | No equivalent row-level `SKIP LOCKED` syntax | Different write-locking model; SQLite allows only one writer at a time |

Some engines may still wait on table-level locks, metadata locks, or other resources even with `SKIP LOCKED`. This option handles only one class of row-lock conflicts; it is not a promise that the query will never wait.

## 12. Choosing a query approach by business requirement

| Requirement | Appropriate approach | Why |
| --- | --- | --- |
| Multiple workers independently pull available jobs | `SKIP LOCKED` or equivalent mechanism | No need to wait on jobs held by other workers |
| Read all invoices at a snapshot | Plain SELECT with appropriate isolation | MVCC provides snapshot versions without dropping locked rows |
| Lock all rows matching predicate for update | Blocking locking read | Does not silently drop rows; requires lock wait/deadlock handling |
| Cannot wait when locks are busy | `NOWAIT` and explicit retry/fail | Caller knows the full lock set could not be acquired |
| Enforce aggregate invariant across multiple rows | Guard, conditional update, or SERIALIZABLE | Must protect the predicate/aggregate, not just grab lockable rows |
| Complete and stable export | Snapshot, materialized ID set, or export mechanism | Avoids missing rows and dataset drift across pages |
| Queue needs exact remaining job count | Separate statistics query; never use claimed row count | Batch claims can skip locked jobs |

## 13. Testing to observe the difference

Use two independent connections to create controlled lock contention.

### Testing that `SKIP LOCKED` returns a subset

1. Create 5 rows all with status `READY`.
2. T1 starts a transaction and locks row 2 using `FOR UPDATE`.
3. T2 runs a `FOR UPDATE SKIP LOCKED` query across all 5 rows.
4. Verify T2 returns 4 rows, omits row 2, and raises no error because that row is locked.
5. Roll back or commit T1.
6. Run a new query and verify row 2 can be retrieved once unlocked.

### Testing a blocking locking query

1. T1 locks row 2.
2. T2 runs `FOR UPDATE` without `SKIP LOCKED`.
3. Verify T2 waits up to the lock timeout.
4. Commit T1.
5. Verify T2 proceeds and acquires row 2.

### Testing `NOWAIT`

1. T1 locks row 2.
2. T2 runs a locking read with `NOWAIT`.
3. Verify T2 receives an immediate lock-conflict error rather than returning a subset.
4. Roll back T2's transaction if the engine marks it failed.

### Testing reports requiring completeness

1. T1 locks and updates a row without committing.
2. T2 runs a plain SELECT to read a snapshot.
3. Verify T2 sees the committed version appropriate to its isolation level, or waits per engine semantics.
4. Run a `SKIP LOCKED` query in a separate test and confirm its result set can miss rows.
5. Ensure reporting code never uses that subset result to compute official totals.

### Testing starvation and leases

1. Hold a job at the head of the queue in a long transaction.
2. Have other workers claim subsequent jobs using `SKIP LOCKED`.
3. Observe skipped-job age and retry counts.
4. Release the lock or let the lease expire.
5. Verify the job is eventually claimed and processed once according to idempotency.

Tests must run on the real engine/version. Lock mechanics, isolation, hints, and error timing differ across DBMSs.

## 14. Common design mistakes

- **Using `SKIP LOCKED` for reports:** results can omit rows while the query still succeeds.
- **Using claimed row count as total job count:** batches can skip currently locked jobs.
- **Using it for inventory or capacity checks:** locked rows may contain data essential to preserving the invariant.
- **Using it for exports/pagination:** lock states shift between pages, making traversal incomplete or unstable.
- **Assuming zero results means an empty queue:** all matching rows may simply be held by other workers.
- **Keeping transactions open while processing jobs:** locks stay held long, forcing other workers to skip rows and risking starvation.
- **Assuming `SKIP LOCKED` never waits:** table-level, metadata, or other locks can still make queries block.
- **Treating SQL Server `READPAST` as identical:** it has restrictions with page locks and isolation/RCSI.
- **Lacking leases or recovery:** crashed workers can leave jobs held or stuck if claims lack recovery.
- **Lacking idempotency:** jobs can be reprocessed after lease expiry or worker crashes.

## 15. Decision checklist

Before adding `SKIP LOCKED`, answer these in order:

1. Is the result allowed to omit rows that are currently locked?
2. If 0 rows return, can the application distinguish an empty queue from a busy queue?
3. Is a complete and stable snapshot needed?
4. Do we need to lock all rows matching the predicate, or only claim a portion of work?
5. If completeness is needed, can we use a snapshot SELECT, a blocking locking read, or `NOWAIT`?
6. If used for a queue, are claiming and status updates in the same transaction?
7. If a worker dies, how do leases/recovery operate?
8. Are job retries idempotent?
9. Is there a risk of starvation or fixed priority starving a row for too long?
10. Does our engine/version support the exact syntax and semantics assumed?

If the answer to the first question is "no, every matching row is mandatory," do not use `SKIP LOCKED` for that query. If the goal is "claim a batch of currently available work without waiting on other workers," `SKIP LOCKED` can be a great fit.

## 16. Key points to remember

- `SKIP LOCKED` skips rows with conflicting locks and returns the remaining lockable rows; the query can succeed while returning only a subset.
- It fits multi-worker queues where each worker only needs to claim part of available work.
- Do not use it for reports, exports, reconciliation, aggregations, or invariant checks requiring complete result sets.
- `NOWAIT` raises an error if a lock cannot be acquired; default locking reads wait; `SKIP LOCKED` skips. All three have distinct semantics.
- If you only need a snapshot read, a plain SELECT with suitable isolation normally does not need to skip rows just because a writer holds a row lock.
- If you must lock all rows, use a blocking locking read or `NOWAIT` and handle errors; for multi-row predicates, add guards/range/predicate locks or SERIALIZABLE.
- `LIMIT` combined with `SKIP LOCKED` can return fewer rows than the limit and does not guarantee complete pagination.
- Skipped rows can experience starvation; monitor job age and use appropriate leases and fairness policies.
- Claiming a job and changing its status must be in the same transaction; do not hold row locks while performing long-running work.
- Workers can re-run jobs after crashes or lease expiry, so business effects must be idempotent.
- SQL Server `READPAST` is a similar mechanism with different constraints, especially around page locks and RCSI.
- Some engines may still wait on table-level or other lock types; `SKIP LOCKED` does not guarantee a query will never wait.
