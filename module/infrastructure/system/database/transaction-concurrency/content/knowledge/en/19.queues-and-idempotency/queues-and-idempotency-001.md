# Claiming Jobs in a Database Without Concurrent Double-Delivery

When multiple workers read from a database-backed queue concurrently, they can see the same pending job and start processing it at the same time. If each worker simply runs a `SELECT` followed by an `UPDATE`, two workers can select the same row before either marks it as claimed. The result is double-delivered work, leading to duplicate emails, double inventory deductions, or unintended side effects.

To prevent concurrent double-delivery, selecting and claiming ownership must be coordinated atomically in the database. A worker should claim a batch of jobs in a short transaction, record the owner and lease expiration, and commit before executing the long-running work. Other workers must skip or fail when attempting to claim the same row.

This prevents two workers from holding an active claim at the same time. It does not by itself guarantee that a job is executed only once in all scenarios: a worker can crash after performing a side effect but before marking the job complete. Therefore, queues typically require at-least-once delivery combined with idempotency, leases, and fencing tokens to handle retries safely.

## 1. The Problem with SELECT-Then-UPDATE

Suppose the queue table has the following basic columns:

```sql
CREATE TABLE job_queue (
    job_id BIGINT PRIMARY KEY,
    job_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Two workers both run the naive approach:

```sql
-- Worker A
SELECT job_id, payload
FROM job_queue
WHERE status = 'PENDING'
ORDER BY job_id
FETCH FIRST 1 ROW ONLY;

-- Worker B also runs the same SELECT before A updates.
```

A possible interleaving schedule:

| Time | Worker A | Worker B |
|---|---|---|
| 1 | Reads job 101, sees `PENDING` | |
| 2 | | Reads job 101, also sees `PENDING` |
| 3 | Updates job 101 to `PROCESSING` | |
| 4 | | Updates job 101 to `PROCESSING` |
| 5 | Starts processing job 101 | Starts processing job 101 |

Both workers claimed the same job. Updating the status after reading is not enough to prevent a race condition because both made their decision based on the same stale state.

The invariant to achieve is: only one worker can transition a row from `PENDING` to a claimed state. Checking the condition and updating the status must happen in a single atomic operation or inside a transaction with appropriate locking.

## 2. Job State Model

A queue typically has the following states:

```text
PENDING
   |
   | Worker claims successfully
   v
PROCESSING
   |       \
   |        \ Lease expires / worker loses ownership
   |         v
   |       PENDING or RETRY
   |
   +----> DONE
   |
   +----> RETRY ----> PENDING
   |
   +----> FAILED / DEAD_LETTER
```

Common meanings:

- `PENDING`: the job is ready to be claimed.
- `PROCESSING`: a worker holds a valid active claim.
- `DONE`: the job completed and its result is recorded.
- `RETRY`: the job failed transiently and will be retried later.
- `FAILED` or `DEAD_LETTER`: the job exceeded its retry limit or hit an unrecoverable error.

In addition to `status`, claim metadata should be stored:

| Column | Purpose |
|---|---|
| `claimed_by` | ID of the worker currently holding the claim. |
| `claimed_at` | Timestamp when the worker claimed the job. |
| `lease_until` | Timestamp when the claim expires if not renewed. |
| `claim_generation` | Generation number incremented on each re-claim, used as a fencing token. |
| `attempt_count` | Number of processing attempts made. |
| `available_at` | Earliest timestamp when the job is eligible to be claimed. |
| `last_error` | Most recent error details for diagnostics. |

Example extended schema:

```sql
CREATE TABLE job_queue (
    job_id BIGINT PRIMARY KEY,
    job_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    available_at TIMESTAMP NOT NULL,
    claimed_by VARCHAR(100),
    claimed_at TIMESTAMP,
    lease_until TIMESTAMP,
    claim_generation BIGINT NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);
```

Timestamp types and DDL syntax must be adjusted per DBMS. If multiple workers run across multiple machines, use the database clock as the basis for `lease_until` to avoid clock skew between hosts.

## 3. Claiming Must Be Atomic

There are two common strategies:

1. Lock the selected rows inside a transaction, skip rows already locked by other workers, update the owner, and commit.
2. Use a conditional `UPDATE` as a compare-and-swap; a worker wins only if the status is still `PENDING` at the moment of the update.

Do not leave an unprotected gap between selecting a row and claiming ownership. If a worker selects an ID, commits, and then updates the status in a separate transaction, another worker can still select the same ID.

## 4. Using `FOR UPDATE SKIP LOCKED`

DBMSs that support `SKIP LOCKED` allow a worker to skip rows currently locked by another transaction instead of blocking on them. This is useful for queues because workers can continue picking up other available jobs.

A PostgreSQL example illustrating a CTE to select and update in the same statement:

```sql
WITH picked AS (
    SELECT job_id
    FROM job_queue
    WHERE status = 'PENDING'
      AND available_at <= CURRENT_TIMESTAMP
    ORDER BY available_at, job_id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE job_queue AS j
SET status = 'PROCESSING',
    claimed_by = :worker_id,
    claimed_at = CURRENT_TIMESTAMP,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    claim_generation = j.claim_generation + 1,
    attempt_count = j.attempt_count + 1
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.job_type, j.payload,
          j.claim_generation, j.lease_until;
```

The statement must run inside a transaction and commit immediately after claiming. Selected rows remain locked while the claim transaction is open; other workers using `SKIP LOCKED` skip them. The `UPDATE` marks the status and increments `claim_generation` before the transaction ends.

General flow:

```text
Worker A                         Worker B
   |                                |
   | BEGIN                          | BEGIN
   | SELECT ... FOR UPDATE          | SELECT ... FOR UPDATE
   | SKIP LOCKED                    | SKIP LOCKED
   | locks job 101                  | skips job 101
   |                                | claims job 102
   | UPDATE job 101                 | UPDATE job 102
   | COMMIT                         | COMMIT
   |                                |
   v                                v
 Process job 101                  Process job 102
```

It is critical to commit right after recording the claim. If a worker keeps the transaction open while calling external APIs or processing the payload, it holds locks too long and negates the benefits of a queue.

`SKIP LOCKED` produces an inconsistent view in the traditional sense because it skips locked rows. This works well for work distribution, but is unsuitable for reporting that requires reading a complete dataset or workflows requiring strict FIFO ordering.

## 5. Equivalent Pattern on MySQL InnoDB

MySQL 8 with InnoDB supports locking reads with `SKIP LOCKED`. One implementation selects rows and updates them in the same transaction:

```sql
START TRANSACTION;

SELECT job_id
FROM job_queue
WHERE status = 'PENDING'
  AND available_at <= CURRENT_TIMESTAMP
ORDER BY available_at, job_id
LIMIT :batch_size
FOR UPDATE SKIP LOCKED;

UPDATE job_queue
SET status = 'PROCESSING',
    claimed_by = :worker_id,
    claimed_at = CURRENT_TIMESTAMP,
    lease_until = CURRENT_TIMESTAMP + INTERVAL 2 MINUTE,
    claim_generation = claim_generation + 1,
    attempt_count = attempt_count + 1
WHERE job_id IN (:selected_job_ids)
  AND status = 'PENDING';

COMMIT;
```

The application must retain the list of selected IDs within the same transaction, execute the update before committing, and only process the jobs after the commit succeeds. `FOR UPDATE SKIP LOCKED` requires a transaction and a storage engine supporting locking reads; it does not apply identically across all storage engines or older versions.

The `AND status = 'PENDING'` predicate in the update is an extra safeguard. The application must also verify that the updated row count matches the number of rows claimed; otherwise, it must handle the actual state rather than assuming the entire batch was acquired.

## 6. SQL Server Pattern with `UPDLOCK` and `READPAST`

SQL Server can use lock hints to coordinate workers:

```sql
;WITH picked AS (
    SELECT TOP (@batch_size) *
    FROM dbo.job_queue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE status = 'PENDING'
      AND available_at <= SYSUTCDATETIME()
    ORDER BY available_at, job_id
)
UPDATE picked
SET status = 'PROCESSING',
    claimed_by = @worker_id,
    claimed_at = SYSUTCDATETIME(),
    lease_until = DATEADD(MINUTE, 2, SYSUTCDATETIME()),
    claim_generation = claim_generation + 1,
    attempt_count = attempt_count + 1
OUTPUT inserted.job_id, inserted.job_type, inserted.payload,
       inserted.claim_generation, inserted.lease_until;
```

`UPDLOCK` requests an update lock on read to reduce the chance of two workers selecting the same row; `READPAST` allows skipping certain blocking locks; `ROWLOCK` is a granularity hint rather than an absolute guarantee that the engine always locks row-by-row. Exact behavior also depends on isolation level, `READ_COMMITTED_SNAPSHOT` settings, lock types, and SQL Server version.

Do not copy syntax verbatim across PostgreSQL, MySQL, and SQL Server. Use the proper syntax for your DBMS, verify that lock hints take effect under the active isolation level, and validate with multi-connection concurrency tests.

## 7. Compare-and-Swap Without SKIP LOCKED

When `SKIP LOCKED` is unavailable, a safe approach is to use a conditional `UPDATE` to contend for a claim. For example, when a worker already has a candidate `job_id`:

```sql
UPDATE job_queue
SET status = 'PROCESSING',
    claimed_by = :worker_id,
    claimed_at = CURRENT_TIMESTAMP,
    lease_until = :lease_until,
    claim_generation = claim_generation + 1,
    attempt_count = attempt_count + 1
WHERE job_id = :job_id
  AND status = 'PENDING'
  AND available_at <= CURRENT_TIMESTAMP;
```

Only the worker whose statement updates one row acquires the claim. Any other worker updating the same ID will see 0 affected rows because the status is no longer `PENDING`.

This pattern protects ownership acquisition for a specific ID. However, discovering candidate IDs still needs careful design. If multiple workers pick the same ID and one wins the CAS, losing workers must try another ID or fetch a fresh list of candidates. Never treat a prior `SELECT` result as job ownership.

If the DBMS supports `UPDATE ... RETURNING` or `OUTPUT`, retrieve job details directly from the successful update to avoid a separate read that could observe a changed state. Otherwise, re-read the row after claiming using the recorded owner and token.

## 8. Why Claim Transactions Must Be Short

A claim transaction should do only what is necessary to transfer ownership:

1. Select eligible rows.
2. Lock or conditionally update them.
3. Record worker, lease, and claim token.
4. Commit.

Only afterward should the worker process the payload, call external services, or perform long computations. Holding a transaction open throughout processing keeps locks on queue rows and can block other workers, administrative tasks, or lease reclamation.

Avoid long-running transactions like this:

```text
BEGIN
  SELECT ... FOR UPDATE SKIP LOCKED
  call HTTP service taking 30 seconds
  process file
  write multiple tables
  UPDATE job_queue SET status = 'DONE'
COMMIT
```

This pattern holds queue locks for the entire processing duration and makes worker crashes expensive: the database must wait for a session timeout or rollback before releasing locks. Instead, commit the claim quickly and open a separate transaction to record completion.

If updating business results and setting `DONE` must succeed atomically, write them in the same final transaction. The claim transaction and the completion transaction are two distinct short units linked by the claim token.

## 9. Leases to Reclaim Jobs from Stalled Workers

A worker can crash, lose network connectivity, or be terminated after claiming a job. If the row stays in `PROCESSING` forever, the job will never be picked up again.

A lease is the expiration time of a claim. Once `lease_until` has passed, the job becomes eligible to be claimed by another worker:

```sql
WHERE status = 'PROCESSING'
  AND lease_until < CURRENT_TIMESTAMP
```

A reaper process can transition expired-lease jobs back to `PENDING`, or a new worker can claim expired rows directly. State transition and incrementing `claim_generation` must be atomic so two reclaiming workers cannot both win.

The lease should be longer than typical processing time or renewed periodically. If it is too short, healthy workers will expire while still working, causing duplicate processing. If it is too long, jobs owned by dead workers wait too long to recover.

A worker renews its lease using an ownership check:

```sql
UPDATE job_queue
SET lease_until = :new_lease_until
WHERE job_id = :job_id
  AND status = 'PROCESSING'
  AND claimed_by = :worker_id
  AND claim_generation = :claim_generation;
```

If 0 rows are affected, the worker no longer holds the current claim. It must stop or refrain from writing results as the valid owner.

## 10. Fencing Tokens Prevent Stale Workers from Overwriting New Ones

Using only `claimed_by` and `lease_until` may not be enough. Consider this scenario:

1. Worker A claims job 101 with a lease until 10:02.
2. A freezes or runs slowly.
3. The lease expires; worker B reclaims job 101.
4. B completes the job.
5. A resumes and attempts to write its stale result.

If completion only checks `job_id` or `PROCESSING` status, A could overwrite B's result. A monotonically increasing fencing token per claim is required. For example, `claim_generation` increments from 4 to 5 when B reclaims the job. Every renewal or completion must present the claimed token:

```sql
UPDATE job_queue
SET status = 'DONE',
    completed_at = CURRENT_TIMESTAMP,
    result_payload = :result
WHERE job_id = :job_id
  AND status = 'PROCESSING'
  AND claimed_by = :worker_id
  AND claim_generation = :claim_generation;
```

Worker A carrying generation 4 cannot update a row now at generation 5. This is fencing: the newer token invalidates the stale worker's authority.

If a worker writes to an external system, checking the token only in the queue table may not prevent external side effects. The target system must also support an idempotency key or validate the fencing token, or the application must design external operations to be safe on replay.

## 11. Do Not Confuse Exclusive Claims with Exactly-Once Execution

An atomic claim guarantees that at most one worker holds valid ownership of a job at any given moment. It cannot by itself guarantee that all side effects occur exactly once in an environment with crashes and retries.

For example:

1. Worker A claims an email-sending job.
2. A sends the email successfully.
3. A crashes before updating the job to `DONE`.
4. The lease expires and B reclaims the job.
5. B sends the email again.

The email was sent twice even though two workers never held the claim simultaneously. This is the difference between:

- **Single active claim:** no two workers simultaneously hold a valid claim under the protocol.
- **At-least-once processing:** a job may be re-delivered after failure and executed multiple times.
- **Exactly-once effect:** the side effect appears only once; this requires idempotency or a shared transactional protocol with the target system, not merely locking queue rows.

For repeatable side effects, use a stable idempotency key, typically `job_id` or a dedicated operation ID. The receiving system must store the key and reject duplicate processing.

If results are written solely to the same database, place the business data update and the transition to `DONE` in the same transaction. When the transaction rolls back, both the result and completion status roll back together; when it commits, both exist together.

## 12. Preventing Duplicate Job Creation with Unique Keys

Another source of duplicates is a producer enqueuing the same job multiple times. For example, a payment event is replayed and creates two invoice-sending jobs. Claiming does not solve duplication at enqueue time.

You can store a deduplication key:

```sql
CREATE TABLE job_queue (
    job_id BIGINT PRIMARY KEY,
    deduplication_key VARCHAR(200) NOT NULL UNIQUE,
    job_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Producers insert jobs with a stable key representing the business unit of work. The unique constraint prevents two inserts with the same key from coexisting. The application handles the conflict by looking up the existing job and returning the appropriate result.

The key must represent exactly one unit of work. If the key is too broad, two distinct valid jobs may collide; if the key is unstable, the same job may be created multiple times.

## 13. Indexing and Job Selection Order

Claim queries typically filter by status and availability time, then sort by priority or creation time. Proper indexing reduces scanned rows and lock hold duration.

For example, an index can start with filter columns followed by ordering columns:

```sql
CREATE INDEX ix_job_queue_pending
ON job_queue (status, available_at, job_id);
```

This is only a starting point. Some DBMSs support filtered/partial indexes for `status = 'PENDING'`; some systems have many statuses and need different indexes. Always inspect the execution plan on realistic data.

If priority is used:

```sql
ORDER BY priority DESC, available_at, job_id
```

consider an index matching that order. If high-priority jobs are continuously enqueued, low-priority jobs can suffer starvation. Aging—increasing priority with wait time—or partitioning queues by job type may be necessary.

`SKIP LOCKED` can also skip an older job that is repeatedly locked. It favors worker throughput over strict FIFO ordering. If strict ordering is a business requirement, use an appropriate serialization or partitioning mechanism rather than defaulting to skip-locked.

## 14. Error Handling, Retries, and Dead-Letter Queues

Not every error should be retried indefinitely. Classify errors:

- Transient errors: network timeouts, unavailable external services, deadlocks, or serialization failures.
- Data/validation errors: malformed payload, missing required fields, nonexistent references.
- Unrecoverable errors: retry limit exceeded, persistent invalid data, or logic bugs requiring intervention.

On transient errors, increment `attempt_count`, set `available_at` in the future using backoff, and move the job to `RETRY` or `PENDING`. Once the threshold is exceeded, move it to `DEAD_LETTER` for investigation.

Do not hold a transaction open while waiting for backoff. Persist the retry state and next retry time in a short transaction, commit, and let a worker pick it up later.

## 15. Testing Concurrent Claiming Across Two Workers

Tests must use multiple concurrent connections or processes. A basic scenario:

1. Insert a job in `PENDING` state.
2. Synchronize workers A and B at a barrier to start claiming simultaneously.
3. Both execute the claim query in separate transactions.
4. Commit both transactions.
5. Verify that only one worker claimed that `job_id`; the other claimed a different job or received no rows.
6. Inspect `claimed_by`, `claim_generation`, and `lease_until` on the row.

Test additional cases:

- Multiple jobs and multiple workers claiming batches concurrently; no `job_id` appears in two active claims.
- Worker crashes after claiming but before processing; the job is reclaimed after lease expiration.
- Stale worker resumes after the job was reclaimed; the fencing token prevents it from completing.
- Worker crashes after a side effect but before marking `DONE`; idempotency prevents duplicate side effects.
- Two producers submit the same deduplication key; the unique constraint preserves a single logical job.
- Repeatedly failing jobs move to dead-letter according to retry limits.
- Long-locked rows do not cause other workers to block indefinitely; skip, timeout, and fairness policies behave as intended.

A verification query for current claims can group by `job_id`, and audit queries can look for rows with multiple owners in a claim log. Because the queue table itself only stores the current owner, it cannot alone prove no historical double-delivery occurred; an event log or claim history table is needed if auditing is required.

## 16. Monitoring Queues in Production

Useful metrics:

| Metric | Meaning |
|---|---|
| Pending count | Number of jobs waiting. |
| Oldest pending age | Age of the oldest waiting job; detects starvation or under-provisioned workers. |
| Active claims | Number of jobs in `PROCESSING` with a valid lease. |
| Expired leases | Number of jobs with expired claims not yet reclaimed. |
| Claim conflicts | Number of failed CAS attempts or empty claim polls. |
| Retry/dead-letter count | Error rate and jobs requiring manual intervention. |
| Processing duration | Processing time p50/p95/p99. |
| Duplicate side-effect signals | Indicators of missing or broken idempotency. |
| Lock wait/deadlock | Impact of claim queries on the database. |

Do not look only at the count of `PROCESSING` jobs: a row may have that status even though its lease expired or its worker died. Status and claim expiration must be observed together.

## 17. Safe Job Claiming and Processing Workflow

A practical processing flow can follow these steps:

1. The worker opens a short transaction to select an eligible batch using `SKIP LOCKED`, appropriate lock hints, or CAS.
2. In the same transaction, it updates status to `PROCESSING`, worker ID, claim generation, lease, and attempt count.
3. It commits the claim and processes only the jobs confirmed by the claim operation.
4. It executes the work outside the claim transaction, renewing the lease if needed while checking that worker and generation still match.
5. It opens a short transaction to validate the fencing token, persist business results, and transition the job to `DONE`.
6. If there are external side effects outside the database, it uses an idempotency key and an outbox or equivalent mechanism.
7. On transient failure, it records the retry time and commits; on unrecoverable failure, it moves the job to dead-letter.
8. If a worker dies, another worker reclaims expired-lease jobs via an atomic claim operation that increments the generation.

## 18. Checklist Before Running Multiple Workers

- [ ] Select and update job ownership in the same transaction or a single atomic statement.
- [ ] Never use a bare `SELECT` result as proof of claiming.
- [ ] Use `SKIP LOCKED`, lock hints, or compare-and-swap appropriate for your DBMS.
- [ ] Commit claims quickly before processing long payloads or calling external services.
- [ ] Record worker ID, lease, and claim generation on every claim.
- [ ] Renew leases and complete jobs with owner/token match conditions.
- [ ] Use fencing tokens so stale workers cannot overwrite newer ones.
- [ ] Implement claim reclamation for dead workers or expired leases.
- [ ] Implement idempotency for side effects that may be re-executed.
- [ ] Use unique deduplication keys if producers can replay the same job.
- [ ] Implement bounded retries, backoff, and a dead-letter queue.
- [ ] Add appropriate indexes and monitor lock waits, starvation, and pending job age.
- [ ] Test multi-worker concurrency, worker crashes, lease expiry, and stale workers.

To avoid double-delivering jobs across multiple workers, ownership must be decided atomically in the database. `SKIP LOCKED` lets workers pick different rows without blocking one another; compare-and-swap is an option when contending for a specific ID. Claim transactions should be short, with leases and fencing tokens for safe reclamation. Because a worker can crash at any point, design processing for redelivery, with idempotency protecting side effects and unique keys preventing duplicate job creation.
