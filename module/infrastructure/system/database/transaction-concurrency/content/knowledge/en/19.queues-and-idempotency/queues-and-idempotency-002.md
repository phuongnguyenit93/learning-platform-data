# Selecting and Marking Jobs Within the Same Transaction

In a database-backed job queue, multiple workers can look for pending work in the same table at the same time. Each worker needs to select a job, mark it as claimed, and then process it. If the selection and marking steps are separated, two workers can both see a row in the `READY` state and both process it.

The primary safeguard is **selecting the row and marking ownership within the same transaction**. A worker acquires a lock on the selected row, updates the status and claim metadata, and then commits. While the transaction holds the lock, other workers cannot pick up the same row under the same protocol. After commit, the updated status indicates the job has been claimed.

The claim transaction should be short: it only selects and marks the job. After committing, the worker performs long-running processing or external service calls. Lease, retry, and idempotency mechanisms help the system recover if a worker crashes or re-executes the same job.

## 1. Why Selection and Marking Must Go Together

Suppose the `job_queue` table has one job:

| id | status | payload |
|---:|---|---|
| 501 | READY | Send invoice for order 9001 |

If two workers simply read the job and update its status in two separate transactions, the execution schedule can look like this:

```text
Worker A                              Worker B
----------------------------------------------------------------
SELECT job 501, sees READY
                                      SELECT job 501, also sees READY
UPDATE job 501 -> RUNNING
                                      UPDATE job 501 -> RUNNING
COMMIT                                COMMIT
Process job 501                       Process job 501
```

Both workers can believe they claimed the job. Checking `status = 'READY'` during the read step does not protect ownership without a lock or atomic update covering the entire claim process.

With a proper claim transaction:

```text
Worker A                              Worker B
----------------------------------------------------------------
BEGIN
SELECT job 501 FOR UPDATE
                                      BEGIN
                                      SELECT ... SKIP LOCKED
                                      Skips locked job 501
UPDATE job 501 -> RUNNING
COMMIT
Process job 501
```

Worker B can pick up another row or receive no work. Once A commits, row 501 is already `RUNNING`, so it no longer satisfies the `READY` selection condition.

## 2. Queue Data Model

A queue table can store status, availability time, attempt count, and details of the worker holding ownership.

```sql
CREATE TABLE job_queue (
    id BIGINT PRIMARY KEY,
    payload JSON NOT NULL,
    status VARCHAR(20) NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMP NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    claimed_by VARCHAR(100),
    claim_token VARCHAR(100),
    claimed_at TIMESTAMP,
    lease_until TIMESTAMP,
    completed_at TIMESTAMP,
    last_error_code VARCHAR(100),
    created_at TIMESTAMP NOT NULL
);
```

Common statuses:

| Status | Meaning |
|---|---|
| `READY` | Job is ready to be claimed by a worker |
| `RUNNING` | Claimed by a worker and currently processing |
| `SUCCEEDED` | Completed successfully |
| `RETRY_WAIT` | Failed transiently, waiting until retry time |
| `DEAD` | Exhausted attempts or hit an unrecoverable error |
| `CANCELLED` | Job cancelled by business logic |

`available_at` allows scheduling jobs or retries in the future. `attempt_count` counts how many times a worker has claimed and started processing per system convention. `claimed_by` identifies which worker holds ownership. `claim_token` is a unique token for the current claim; it prevents a stale worker from updating results after ownership has transferred to another worker. `lease_until` is when the claim expires if not renewed by the worker.

Not every queue needs every column. Choose enough fields to protect claim ownership, recover stalled workers, and track outcomes.

## 3. Claim Workflow in One Transaction

The basic workflow consists of these steps:

1. Open a short transaction.
2. Select one or a small batch of `READY` rows due for processing while locking the selected rows.
3. Update them to `RUNNING`, increment the attempt count, and record worker/token/lease.
4. Commit to publish ownership.
5. Only after committing should the worker process the payload or call external services.

```text
BEGIN
  select READY row and lock it
  mark RUNNING, write claim token and lease
COMMIT
       |
       v
Worker performs work outside the claim transaction
       |
       +-- success --------> update SUCCEEDED with claim token
       |
       +-- transient error -> RETRY_WAIT and set available_at
       |
       +-- permanent error -> DEAD
```

If the worker dies before the claim transaction commits, the status change rolls back and another worker can still claim the job. If the claim committed and the worker dies mid-processing, the row remains `RUNNING`; leases and recovery processes return the job to the queue when the claim expires.

## 4. PostgreSQL: SELECT FOR UPDATE SKIP LOCKED Then UPDATE

PostgreSQL supports `FOR UPDATE SKIP LOCKED`, suitable for multiple workers pulling distinct rows from a queue.

```sql
BEGIN;

-- Select and lock a ready job.
SELECT id, payload
FROM job_queue
WHERE status = 'READY'
  AND available_at <= clock_timestamp()
ORDER BY priority DESC, available_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Assume the application receives the selected id.
UPDATE job_queue
SET status = 'RUNNING',
    claimed_by = :worker_id,
    claim_token = :claim_token,
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    attempt_count = attempt_count + 1
WHERE id = :job_id
  AND status = 'READY';

COMMIT;
```

`SELECT ... FOR UPDATE` holds a lock on the selected row until the transaction ends. `SKIP LOCKED` lets a worker skip rows locked by other workers instead of waiting. Checking `status = 'READY'` again in the `UPDATE` serves as an extra guard; the application should verify exactly one row was updated before committing.

You can combine selection and marking into a single PostgreSQL statement using a CTE and `UPDATE ... RETURNING`:

```sql
BEGIN;

WITH candidate AS (
    SELECT id
    FROM job_queue
    WHERE status = 'READY'
      AND available_at <= clock_timestamp()
    ORDER BY priority DESC, available_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS q
SET status = 'RUNNING',
    claimed_by = :worker_id,
    claim_token = :claim_token,
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    attempt_count = q.attempt_count + 1
FROM candidate
WHERE q.id = candidate.id
RETURNING q.id, q.payload, q.claim_token, q.lease_until;

COMMIT;
```

The application receives the claimed row via `RETURNING`. If no row is returned, there is currently no eligible unlocked job to take. The worker can wait briefly or handle other work.

`clock_timestamp()` returns the current wall-clock time at invocation, which is useful when you want the lease to start close to the update time. In PostgreSQL, `CURRENT_TIMESTAMP` reflects the transaction start time; if a transaction runs long, its value does not advance within that transaction. For short claim transactions the difference is small, but it is important to understand when computing leases.

## 5. MySQL InnoDB: Locking Read Inside a Transaction

MySQL InnoDB supports `SELECT ... FOR UPDATE SKIP LOCKED` in supported versions. The locking read and status update must be placed in the same transaction.

```sql
START TRANSACTION;

SELECT id, payload
FROM job_queue
WHERE status = 'READY'
  AND available_at <= CURRENT_TIMESTAMP
ORDER BY priority DESC, available_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;

-- Application retrieves job_id from the SELECT result.
UPDATE job_queue
SET status = 'RUNNING',
    claimed_by = ?,
    claim_token = ?,
    claimed_at = CURRENT_TIMESTAMP,
    lease_until = DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 60 SECOND),
    attempt_count = attempt_count + 1
WHERE id = ?
  AND status = 'READY';

COMMIT;
```

InnoDB holds row locks until the transaction ends. When `SKIP LOCKED` is used, workers skip locked rows and continue searching for other rows. Verify your MySQL version, table storage engine, and effective isolation level; this syntax does not apply to every storage engine.

If `SELECT` returns no rows, the worker has no job to claim in this poll. If `UPDATE` does not affect exactly one row, do not treat the claim as successful; roll back and investigate the state or update logic.

## 6. SQL Server: UPDATE with UPDLOCK and READPAST

SQL Server can select and mark a job in one `UPDATE` over a CTE. `UPDLOCK` requests an update lock during selection, `READPAST` skips certain locked rows, and `OUTPUT` returns the newly claimed row.

```sql
BEGIN TRANSACTION;

;WITH candidate AS (
    SELECT TOP (1) *
    FROM dbo.JobQueue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE Status = 'READY'
      AND AvailableAt <= SYSUTCDATETIME()
    ORDER BY Priority DESC, AvailableAt, Id
)
UPDATE candidate
SET Status = 'RUNNING',
    ClaimedBy = @WorkerId,
    ClaimToken = @ClaimToken,
    ClaimedAt = SYSUTCDATETIME(),
    LeaseUntil = DATEADD(SECOND, 60, SYSUTCDATETIME()),
    AttemptCount = AttemptCount + 1
OUTPUT inserted.Id, inserted.Payload, inserted.ClaimToken, inserted.LeaseUntil;

COMMIT TRANSACTION;
```

This pattern is specific to SQL Server; verify isolation level requirements and `READ_COMMITTED_SNAPSHOT` configuration before applying `READPAST`. In some configurations, `READPAST` must be combined with the `READCOMMITTEDLOCK` hint. `READPAST` skips row locks but does not necessarily skip page locks; `ROWLOCK` is only a hint to the lock manager, not an absolute guarantee of row-level-only locking.

## 7. What Happens If You SELECT Then Mark in Another Transaction?

Splitting the two steps across two transactions creates a window where another worker can grab the same job.

```text
Transaction A                         Transaction B
----------------------------------------------------------------
BEGIN
SELECT job 501 WHERE READY
COMMIT
                                       BEGIN
                                       SELECT job 501 WHERE READY
                                       COMMIT
BEGIN
UPDATE job 501 SET RUNNING
COMMIT
                                       BEGIN
                                       UPDATE job 501 SET RUNNING
                                       COMMIT
```

Adding `WHERE status = 'READY'` to the `UPDATE` detects when another worker claimed first, but if the application ignores the affected row count or still processes the payload it already read, the losing worker can still execute the job. Therefore, always check the update result and only proceed when the claim transaction succeeds.

The rule is: **never process a payload simply because you read it; only process it after successfully marking ownership and committing the claim transaction.**

## 8. Why Shouldn't You Keep the Transaction Open While Processing?

A worker may take seconds or minutes to send an email, generate a report, call an API, or process a file. Keeping the claim transaction open for that entire duration keeps rows locked and ties up a database connection.

Consequences can include:

- Other workers must wait or skip rows longer than necessary.
- Locks are held longer, increasing deadlock and lock timeout risk.
- Connection pools exhaust when many jobs run concurrently.
- Long transactions pin old snapshots or slow down version cleanup in MVCC databases.
- Dead workers can hold transactions and locks until the database detects a lost connection.

Therefore, split the work into two phases:

1. **Claim transaction:** select and mark `RUNNING`, record lease/token, commit quickly.
2. **Processing phase:** execute the work after commit; upon completion, open a new transaction to record the result.

Exceptions can exist when the entire job is just a very short database operation that must share the same transaction as the claim. However, for queue workers performing slow tasks or calling external services, keeping the transaction open during processing is usually the wrong choice.

## 9. Claim Tokens Protect Ownership When a Stale Worker Returns

Suppose worker A claims job 501 with token `token-A`. A freezes longer than the lease. The system recovers the job and worker B reclaims it with token `token-B`. Later A wakes up and tries to mark the job as succeeded.

If completion only checks `id = 501 AND status = 'RUNNING'`, A can overwrite B's result. You must check the active token as well:

```sql
UPDATE job_queue
SET status = 'SUCCEEDED',
    completed_at = CURRENT_TIMESTAMP,
    claimed_by = NULL,
    claim_token = NULL,
    lease_until = NULL
WHERE id = :job_id
  AND status = 'RUNNING'
  AND claim_token = :claim_token;
```

The worker is only considered to have completed the job if the `UPDATE` affects exactly one row. If 0 rows are affected, the claim token has expired or the job moved to another state; the stale worker no longer has authority to update it.

A fresh token must be generated for every claim. Never reuse an old token after a job returns to `READY`.

For systems that must also prevent writes to external services by a stale worker, a random token only protects updates in the queue database. The target service needs idempotency or a monotonically increasing fencing token to reject operations from a worker with stale ownership.

## 10. Leases, Heartbeats, and Recovering Abandoned Jobs

A lease is the duration a worker may hold a claim without reconfirming. For example, with a 60-second lease: if the worker does not complete or renew within 60 seconds, the system can recover the job.

```text
Worker A claims job, lease_until = 10:01:00
       |
       +-- finishes before 10:01:00 -> marks SUCCEEDED
       |
       +-- still running, heartbeat renews -> new lease_until
       |
       +-- worker dies, no heartbeat
              |
              v
         lease expires
              |
              v
         recovery worker reclaims job
```

A heartbeat should renew the lease conditionally on the current token:

```sql
UPDATE job_queue
SET lease_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds'
WHERE id = :job_id
  AND status = 'RUNNING'
  AND claim_token = :claim_token;
```

Interval addition syntax depends on the DBMS. The key point is that the update must verify the worker still holds the exact claim token. If 0 rows are updated, the worker no longer owns the job and should stop steps that could produce new side effects.

A recovery worker can find `RUNNING` rows with expired leases, lock them, and move them back to `READY` or to `DEAD` if attempts are exhausted. The recovery workflow must also update states inside a transaction so two recovery workers do not process the same row simultaneously.

## 11. Retries and Attempt Counts

When a job fails, classify the error before deciding to retry:

- Transient errors such as deadlocks, timeouts, or temporary external outages can be retried.
- Business/data errors such as malformed payloads or missing targets usually should not be retried indefinitely.
- Upon reaching `max_attempts`, transition to `DEAD` or a dead-letter queue for investigation.

Example retry scheduling update once the worker determines the error is retryable:

```sql
UPDATE job_queue
SET status = CASE
        WHEN attempt_count >= max_attempts THEN 'DEAD'
        ELSE 'RETRY_WAIT'
    END,
    available_at = :next_retry_at,
    last_error_code = :error_code,
    claimed_by = NULL,
    claim_token = NULL,
    claimed_at = NULL,
    lease_until = NULL
WHERE id = :job_id
  AND status = 'RUNNING'
  AND claim_token = :claim_token;
```

If attempts remain, a scheduler or worker can move `RETRY_WAIT` to `READY` once `available_at` is due, or the claim query can select eligible statuses directly depending on queue design. Keep a single consistent representation so no job gets stranded between states.

Exponential backoff and jitter prevent multiple workers from retrying an overloaded service simultaneously. Record `attempt_count`, `last_error_code`, `available_at`, and retry timestamps to monitor root causes and wait times.

## 12. Batch Selection and Marking

A worker can claim multiple jobs in a single transaction to reduce database round-trips. PostgreSQL example:

```sql
BEGIN;

WITH candidates AS (
    SELECT id
    FROM job_queue
    WHERE status = 'READY'
      AND available_at <= clock_timestamp()
    ORDER BY priority DESC, available_at, id
    LIMIT 10
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS q
SET status = 'RUNNING',
    claimed_by = :worker_id,
    claim_token = :batch_claim_token,
    claimed_at = clock_timestamp(),
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    attempt_count = q.attempt_count + 1
FROM candidates
WHERE q.id = candidates.id
RETURNING q.id, q.payload, q.claim_token, q.lease_until;

COMMIT;
```

Batch size should match worker throughput and capacity. Claiming too many jobs can leave jobs sitting in memory until their leases expire before the worker starts them. With batches, it is often better to assign a distinct claim token per job or a batch identifier combined with job ID for precise ownership tracking.

## 13. Idempotency: Claiming Once Does Not Mean Executing Exactly Once

A claim transaction guarantees that a job is not claimed by two workers under the same protocol at the same time. It cannot guarantee that external side effects happen only once.

For example, a worker sends an email successfully, then crashes before updating `status = 'SUCCEEDED'`. The lease expires and the job is reclaimed. The new worker can send the email again.

Therefore, queues typically provide **at-least-once delivery** semantics: a job may be redelivered when the system cannot determine whether the previous worker finished. Tasks must be designed to be *idempotent* or have duplicate-execution protection.

One approach is using the job ID or business operation ID as a stable idempotency key:

```text
Job ID: 501
Idempotency key: invoice-email:order-9001

Attempt 1 -> send request with the same key
Attempt 2 -> resend with the same key
Attempt 3 -> resend with the same key

The receiving service recognizes the processed key and returns the prior result
instead of creating the business side effect a second time.
```

Do not use claim tokens or attempt IDs as idempotency keys, because those values change on every claim. The idempotency key must represent the same business operation across all retries.

If both the side effect and the queue live in the same database, you can write the business outcome and mark the job complete in the same transaction. If the side effect lives in an external service, you need an idempotent API, an inbox/deduplication table, a transactional outbox, or an appropriate reconciliation process.

## 14. `SKIP LOCKED` and Queue Fairness

`SKIP LOCKED` increases concurrency because workers do not wait on locked rows. However, query results are not a complete snapshot of all eligible jobs at that moment.

A job can be skipped repeatedly if it stays locked for a long time or sits behind frequently picked rows. The system should monitor:

- Age of the oldest `READY` job.
- Number of `RUNNING` jobs past their lease expiration.
- Number of claims and retries per job.
- High-priority jobs that are not being processed.
- Elapsed time from `available_at` to actual claim time.

Sorting by `priority`, `available_at`, and `id` makes selection order more predictable, but does not guarantee strict fairness under `SKIP LOCKED`. If business logic demands strict FIFO, consider another coordination mechanism because concurrent workers and skipping locked rows can cause completion order to differ from creation order.

Do not use `SKIP LOCKED` for reporting queries that need to see all rows. It is meant for work-pulling tasks where skipping rows handled by other workers is the intended behavior.

## 15. Indexes and Claim Transaction Size

Queues are typically queried by status and availability time. A suitable index reduces the number of rows scanned before picking a job:

```sql
-- Example guidance for PostgreSQL; actual design depends on query plans.
CREATE INDEX idx_job_queue_ready
ON job_queue (status, available_at, priority DESC, id);
```

This index is only a starting point. Optimal column order depends on filter predicates, priority ordering, status distribution, and the DBMS. Inspect the execution plan with representative data. If most rows are `SUCCEEDED` or `DEAD`, a partial index on active rows can be helpful on DBMSs that support it.

Keep claim transactions short and batch sizes moderate. A claim query that scans too many rows or locks a large batch can starve other workers of work and create unnecessary contention.

## 16. Common Implementation Mistakes

- **Reading first, locking later:** creates a gap where another worker can claim the same job.
- **Marking after processing:** another worker can pick up the same job while the first worker is running.
- **Ignoring affected row count:** a losing worker still processes the payload even though its claim failed.
- **Holding transactions open during API calls:** holds locks and connections far too long.
- **No claim token:** a stale worker can overwrite a new worker's result after lease expiration.
- **Lease too short:** healthy jobs are frequently reclaimed while workers are still processing.
- **Lease too long:** recovery from dead workers is delayed.
- **No heartbeat for long jobs:** an active worker can lose its lease.
- **Assuming claiming equals exactly-once:** external side effects can repeat if a worker crashes after the side effect but before marking completion.
- **Unbounded retries:** persistently failing jobs consume resources and mask data or business bugs.
- **Using SKIP LOCKED for reports:** locked rows are silently omitted from results.

## 17. Safe Queue Design Workflow

When building a database-backed worker queue, clearly define:

1. **Selection criteria:** status, availability timestamp, priority, and selection order.
2. **Locking mechanism:** `FOR UPDATE SKIP LOCKED`, `UPDLOCK/READPAST`, or an atomic update statement suited to your DBMS.
3. **Claim update:** `RUNNING` status, worker ID, claim token, claim timestamp, lease, and attempt count.
4. **Transaction boundaries:** select and mark in the same transaction; commit before executing long-running work.
5. **Ownership validation:** every heartbeat, completion, and failure update checks the active claim token.
6. **Lease recovery:** detect expired claims, reclaim or move jobs to dead-letter based on attempt count.
7. **Idempotent side effects:** use stable idempotency keys and deduplication mechanisms for side effects.
8. **Observability:** track job age, attempt counts, lock waits, lease expirations, retries, and final outcomes.
9. **Production load:** tune batch size, indexes, and lease duration based on measured processing times.

## 18. Key Takeaways

- Selecting a row and marking it `RUNNING` must happen in the same transaction so two workers cannot claim the same row under the same protocol.
- Locking rows during selection lets other workers skip or wait; `SKIP LOCKED` is usually well-suited for multi-worker queues.
- Process a job only after the claim update succeeds and the transaction has committed.
- Claim transactions should be short; long processing and external service calls happen after commit.
- Claim tokens protect result updates from stale workers after a lease has moved to another worker.
- Leases and heartbeats enable job recovery when a worker crashes or stalls.
- Queues usually have at-least-once semantics; idempotency must protect business side effects from duplicate execution.
- `SKIP LOCKED` can skip rows for a long time and does not guarantee strict FIFO; monitor delayed jobs.
- Every completion, retry, or heartbeat must verify the worker still owns the current claim.

A safe queue does more than just find pending work; it must atomically record ownership before a worker begins processing. By combining selection and marking in one transaction with leases, claim tokens, and idempotency, a system can run many workers concurrently while recovering cleanly when a worker stops mid-flight or a job needs to be retried.
