# Building a Database-Backed Queue with Lease Ownership and Duplicate Request Detection

A database-backed queue allows multiple workers to pick up and process jobs without needing a separate message broker. However, simply having a `jobs` table with a `status` column is not enough. When multiple workers run concurrently, the system must ensure a job is never claimed by two workers under the same ownership; when a worker crashes, the job must be recoverable; and when a client resends the same request, the system must recognize it as the same intent and not create a new job.

This exercise builds a database queue combining three coordinated mechanisms:

1. **Atomic claim:** workers acquire ownership of one or more jobs via a short transaction and an appropriate locking statement.
2. **Lease and fencing token:** processing ownership has an expiration time; a stale worker cannot write results after ownership has transferred to another worker.
3. **Idempotency key:** repeated enqueue requests are recognized across retries; reusing the same key with a different payload is rejected.

The queue is designed under the *at-least-once processing* model: a job may execute across multiple attempts if a worker crashes or a lease expires. The system protects job ownership and state in the database; external side effects additionally require a stable idempotency key per job to prevent executing the business action twice.

## 1. Goals and Invariants to Protect

Suppose the application accepts requests to generate thumbnails, send reports, sync data, or process an order. The API writes a job to the database; multiple workers read ready jobs and process them in parallel.

The system must maintain these invariants:

- A `(queue_name, idempotency_key)` represents at most one business request within the deduplication retention window.
- The same idempotency key with the same content returns the same `job_id`.
- The same idempotency key with a different payload must return a conflict, never silently altering the job's content.
- A job has at most one active lease generation at any point in time.
- A worker may extend its lease, acknowledge completion, or report failure only if it still owns the matching generation.
- Workers never hold a database transaction open for the duration of long-running work.
- Jobs with expired leases can be recovered; jobs exceeding maximum attempts transition to a dead-letter/terminal state.
- Redelivery or re-execution of the same job must not duplicate external business effects.
- Every state transition is conditional and checked atomically by the database.

Two concepts must be kept separate:

- **Job ownership:** which worker currently holds the right to process the job in the database.
- **Business idempotency:** how many times a business intent has produced an effect at the downstream system.

Leases solve ownership; idempotency keys solve duplicate side effects. Neither replaces the other.

## 2. Job State Machine

A small state machine constrains valid transitions:

```text
                    claim
             +------------------+
             |                  v
          READY ------------> RUNNING
             ^                  |
             |                  | succeeded + ACK
             |                  v
             |              SUCCEEDED
             |
             | transient error / lease expired
             |
             +------------------+

RUNNING -- permanent error or max attempts exhausted --> DEAD
```

Meanings:

| Status | Meaning |
|---|---|
| `READY` | Eligible to be claimed by a worker once `available_at` has arrived. |
| `RUNNING` | Currently owned by a worker with a valid lease. |
| `SUCCEEDED` | Work completed and outcome recorded. |
| `DEAD` | Will not be retried automatically; requires investigation or controlled replay. |

A transient error does not necessarily move to `DEAD`. If attempts and deadline remain, the job returns to `READY` with `available_at` set in the future for backoff. Permanent errors or exhausted attempts move to `DEAD`.

Do not use a single boolean `processed` column to represent the full lifecycle. A boolean cannot express a worker holding a lease, retry timing, attempt count, last error, or dead-letter status.

## 3. Schema Design

The examples below use PostgreSQL for a complete presentation. The application generates `job_id` as a UUID before inserting. Payloads are stored as `JSONB`; the request hash is the SHA-256 digest of the canonicalized business payload.

### The queue_jobs Table

```sql
CREATE TABLE queue_jobs (
    job_id UUID PRIMARY KEY,
    queue_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'READY',
    priority INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 8,
    lease_owner TEXT,
    lease_generation BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT ck_queue_jobs_status
        CHECK (status IN ('READY', 'RUNNING', 'SUCCEEDED', 'DEAD')),
    CONSTRAINT ck_queue_jobs_attempts
        CHECK (attempt_count >= 0 AND max_attempts > 0),
    CONSTRAINT ck_queue_jobs_lease
        CHECK (
            (status = 'RUNNING'
             AND lease_owner IS NOT NULL
             AND lease_until IS NOT NULL)
            OR
            (status <> 'RUNNING'
             AND lease_owner IS NULL
             AND lease_until IS NULL)
        )
);
```

`lease_generation` is a fencing token incremented every time the job is claimed. A worker receives the generation from the claim query and must pass it back on heartbeat, ACK, or failure reporting. When the job is claimed again later, the new generation is higher; the old worker cannot update state using the stale generation.

### The queue_requests Table for Duplicate Request Detection

Keeping a separate idempotency ledger lets the system preserve request markers even after jobs are archived or purged from the queue table. This table does not need to be deleted at the exact same time as jobs:

```sql
CREATE TABLE queue_requests (
    queue_name TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash BYTEA NOT NULL,
    job_id UUID NOT NULL,
    accepted_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (queue_name, idempotency_key),
    UNIQUE (job_id)
);
```

`queue_requests` stores the mapping from submission intent to the created job. Do not place a cascading foreign key from the ledger to `queue_jobs` if you want to keep deduplication records after archiving jobs. If the system keeps all jobs in the same table for the entire dedup window, a foreign key may be designed per retention policy.

### Indexes for Claiming and Lease Recovery

```sql
CREATE INDEX ix_queue_jobs_ready
    ON queue_jobs (queue_name, priority DESC, available_at, created_at)
    WHERE status = 'READY';

CREATE INDEX ix_queue_jobs_expired_lease
    ON queue_jobs (lease_until)
    WHERE status = 'RUNNING';
```

PostgreSQL partial indexes include only rows in the corresponding state. They let workers find ready jobs and the reaper find expired leases without scanning the entire table. Specific indexes should be verified with execution plans and real workloads; additional indexes also increase insert/update cost.

### Why Do You Need a Request Hash?

An idempotency key represents the same intent only when the payload has not changed. The application should canonicalize business fields that affect the outcome—such as job type, tenant, target resource, and processing parameters—and compute a SHA-256 hash.

Do not hash raw JSON if property ordering or whitespace can vary across serializations. Identical logical content must produce an identical hash. Exclude trace IDs, request timestamps, or random headers from the hash if they do not change business semantics.

## 4. Enqueue: Create a Job Once and Return the Same Job on Duplicates

The enqueue API accepts:

- `queue_name` identifying the queue type.
- A stable `idempotency_key` supplied by the client or business layer.
- `request_hash` computed from the canonicalized payload.
- A newly generated `job_id` for the initial enqueue attempt.
- The job's `payload`.

Creating the idempotency record and the job must happen in the same transaction. If inserting the job fails, the request ledger rolls back as well; never leave a key pointing to a non-existent job.

### Processing Flow

```text
BEGIN
  INSERT queue_requests(queue, key, hash, job_id)
    ON CONFLICT DO NOTHING

  If insert succeeded:
    INSERT queue_jobs(job_id, queue_name, payload, READY)
    COMMIT
    return new job_id

  If key already exists:
    read existing request_hash and job_id
    if hash differs: ROLLBACK and return 409 Conflict
    if hash matches: COMMIT and return existing job_id
```

### PostgreSQL Example

```sql
BEGIN;

INSERT INTO queue_requests (
    queue_name, idempotency_key, request_hash, job_id
)
VALUES (
    :queueName, :idempotencyKey, :requestHash, :newJobId
)
ON CONFLICT (queue_name, idempotency_key) DO NOTHING
RETURNING job_id;
```

If the statement returns one row, the new request claimed the key. Proceed to insert the job:

```sql
INSERT INTO queue_jobs (
    job_id, queue_name, payload, status,
    priority, available_at, max_attempts
)
VALUES (
    :newJobId, :queueName, CAST(:payload AS JSONB), 'READY',
    :priority, clock_timestamp(), :maxAttempts
);

COMMIT;
```

If the first statement returns no rows, the key already exists. Under a `READ COMMITTED` transaction, the subsequent query retrieves the committed record:

```sql
SELECT request_hash, job_id
FROM queue_requests
WHERE queue_name = :queueName
  AND idempotency_key = :idempotencyKey;
```

The application compares hashes:

- Matching hash: return the existing `job_id` and current status if needed.
- Different hash: roll back and return a conflict error; do not create a new job.

At isolation levels with a fixed snapshot, concurrency handling and visibility differ; the application must catch serialization failures and retry the enqueue transaction according to PostgreSQL semantics. Never replace the unique constraint with a pre-check `SELECT` before `INSERT`: two concurrent requests can both observe that the key does not exist yet.

### API Responses

| Case | Suggested response |
|---|---|
| New key, job created | `202 Accepted` with `job_id` and status lookup URL. |
| Same key, same hash | Return same `job_id`; may return `200` or `202` per job status and API contract. |
| Same key, different hash | `409 Conflict`; caller must use a new key for a new business intent. |
| Invalid payload | `400`/`422`; create neither request ledger nor job. |

If the job has already `SUCCEEDED`, a duplicate request must still be recognized as the same job and not re-enqueued. If the job is `DEAD`, the API should return the existing job's status; replaying requires an administrative action or a new intent with explicit rules.

## 5. Atomic Job Claiming with PostgreSQL

Multiple workers may run queries to find `READY` jobs concurrently. The wrong approach is selecting a list of jobs and updating statuses in a separate statement without holding locks in between:

```text
Worker A: SELECT job 10 is READY
Worker B: SELECT job 10 is READY
Worker A: UPDATE job 10 -> RUNNING
Worker B: UPDATE job 10 -> RUNNING
```

Both workers can believe they own the same job. Claiming must occur inside a single transaction using row locks and `SKIP LOCKED`, updating the status within that same transaction.

```sql
BEGIN;

WITH picked AS (
    SELECT job_id
    FROM queue_jobs
    WHERE queue_name = :queueName
      AND status = 'READY'
      AND available_at <= clock_timestamp()
      AND attempt_count < max_attempts
    ORDER BY priority DESC, available_at, created_at
    LIMIT :batchSize
    FOR UPDATE SKIP LOCKED
)
UPDATE queue_jobs AS q
SET status = 'RUNNING',
    lease_owner = :workerId,
    lease_generation = q.lease_generation + 1,
    lease_until = clock_timestamp() + (:leaseSeconds * INTERVAL '1 second'),
    attempt_count = q.attempt_count + 1,
    updated_at = clock_timestamp()
FROM picked
WHERE q.job_id = picked.job_id
RETURNING q.job_id,
          q.queue_name,
          q.payload,
          q.attempt_count,
          q.max_attempts,
          q.lease_generation,
          q.lease_until;

COMMIT;
```

`FOR UPDATE SKIP LOCKED` locks the selected rows. Other workers skip rows currently locked by an earlier worker and can claim different jobs. `UPDATE ... RETURNING` returns the payload and new generation for the worker to retain as its lease token.

### Claiming Must Be a Short Transaction

Commit immediately after claiming. The worker processes the payload outside that transaction. Never hold row locks or connections while making HTTP calls, processing files, or running long algorithms.

```text
Claim transaction: lock rows -> RUNNING + lease -> COMMIT
                          |
                          v
                 Process job outside transaction
                          |
                          v
ACK/fail transaction: check lease generation -> update -> COMMIT
```

`SKIP LOCKED` prioritizes throughput across multiple workers; it does not guarantee strict FIFO ordering. A job may be skipped while another worker holds a lock, and low-priority jobs can wait indefinitely if high-priority jobs keep arriving. Monitor the age of the oldest ready job and design fairness if business rules require it.

### Why Increment lease_generation?

Suppose worker A claims job 10 with generation `4`, and then pauses longer than the lease duration. The reaper returns the job to `READY`, and worker B re-claims it with generation `5`. If A wakes up and sends an ACK with generation `4`, the database rejects it because the current generation is `5`.

Generation is a monotonically increasing fencing token per job. It does not replace the side-effect idempotency key; the two values serve two different purposes.

## 6. Claiming with MySQL InnoDB

MySQL 8.0 supports `SKIP LOCKED` for locking reads. You can select jobs and update them in the same transaction on the same connection:

```sql
START TRANSACTION;

SELECT job_id
FROM queue_jobs
WHERE queue_name = :queueName
  AND status = 'READY'
  AND available_at <= UTC_TIMESTAMP(6)
  AND attempt_count < max_attempts
ORDER BY priority DESC, available_at, created_at
LIMIT :batchSize
FOR UPDATE SKIP LOCKED;
```

The application reads the selected `job_id`s without committing the transaction yet. Then it updates those exact IDs on the same connection:

```sql
UPDATE queue_jobs
SET status = 'RUNNING',
    lease_owner = :workerId,
    lease_generation = lease_generation + 1,
    lease_until = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL :leaseSeconds SECOND),
    attempt_count = attempt_count + 1,
    updated_at = UTC_TIMESTAMP(6)
WHERE job_id IN (:selectedJobIds)
  AND status = 'READY';
```

Re-read the newly claimed jobs to fetch `payload`, `attempt_count`, `lease_generation`, and `lease_until`, and then commit:

```sql
SELECT job_id, payload, attempt_count, max_attempts,
       lease_generation, lease_until
FROM queue_jobs
WHERE job_id IN (:selectedJobIds)
  AND lease_owner = :workerId
  AND status = 'RUNNING';

COMMIT;
```

Selection, update, and re-reading must happen in the same transaction and on the same connection so row locks remain held until claiming finishes. How the ID list is bound depends on the driver; you can use a temporary table or batch statements if the batch size is large.

Do not use `SKIP LOCKED` as a consistent reporting read mechanism: it intentionally skips locked rows. Check your MySQL version, InnoDB engine, isolation level, and replication configuration before deploying to production.

## 7. Claiming with SQL Server

SQL Server does not use `FOR UPDATE SKIP LOCKED`. A common pattern combines `UPDLOCK` with `READPAST` so workers read and lock claimable rows while skipping locked rows:

```sql
BEGIN TRANSACTION;

;WITH picked AS (
    SELECT TOP (@batchSize) job_id
    FROM dbo.queue_jobs WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE queue_name = @queueName
      AND status = 'READY'
      AND available_at <= SYSUTCDATETIME()
      AND attempt_count < max_attempts
    ORDER BY priority DESC, available_at, created_at
)
UPDATE q
SET status = 'RUNNING',
    lease_owner = @workerId,
    lease_generation = lease_generation + 1,
    lease_until = DATEADD(second, @leaseSeconds, SYSUTCDATETIME()),
    attempt_count = attempt_count + 1,
    updated_at = SYSUTCDATETIME()
OUTPUT inserted.job_id,
       inserted.payload,
       inserted.attempt_count,
       inserted.max_attempts,
       inserted.lease_generation,
       inserted.lease_until
FROM dbo.queue_jobs AS q
JOIN picked AS p ON p.job_id = q.job_id;

COMMIT TRANSACTION;
```

`UPDLOCK` acquires update locks when reading candidates; `READPAST` skips held row locks; `ROWLOCK` is a hint favoring row-level locking rather than an absolute guarantee that the engine will never use page/table locks.

When `READ_COMMITTED_SNAPSHOT` is enabled on a database, `READPAST` has specific usage conditions; some configurations require adding `READCOMMITTEDLOCK` and verifying the isolation level. Lock escalation or page locks can also affect skipping behavior. Test against your exact SQL Server configuration.

## 8. Processing Jobs Outside the Transaction

After claiming, the worker holds a lease object containing:

```text
job_id
queue_name
payload
attempt_count
max_attempts
lease_owner
lease_generation
lease_until
```

The worker executes the job without holding the claim transaction. Conceptual processing loop:

```java
while (!stopping) {
    List<JobLease> jobs = queueRepository.claimBatch(
        queueName,
        workerId,
        batchSize,
        leaseDuration
    ); // Claim transaction commits before returning.

    if (jobs.isEmpty()) {
        waitBrieflyOrUntilSignalled();
        continue;
    }

    for (JobLease job : jobs) {
        processOne(job);
    }
}
```

`processOne` invokes the handler and then ACKs or reports failure in a separate transaction:

```java
void processOne(JobLease job) {
    try {
        handler.execute(job.payload(), job.jobId().toString());
        boolean acknowledged = queueRepository.acknowledge(
            job.jobId(), job.leaseOwner(), job.leaseGeneration()
        );

        if (!acknowledged) {
            recordStaleWorker(job);
        }
    } catch (RetryableJobException ex) {
        queueRepository.scheduleRetry(job, ex);
    } catch (Exception ex) {
        queueRepository.failOrDeadLetter(job, ex);
    }
}
```

This is an illustrative structure. `claimBatch`, `acknowledge`, and `scheduleRetry` must have separate transaction boundaries; the handler runs outside the queue's database transaction. If a handler must mutate data in the same database atomically with job status, design a dedicated short transaction covering both, without stretching that transaction across external calls.

## 9. Heartbeat: Extending the Lease While Work Is Running

If a job can run longer than the lease duration, the worker needs a heartbeat to renew ownership. For instance, with a 60-second lease, the worker can renew every 15–20 seconds.

```sql
UPDATE queue_jobs
SET lease_until = clock_timestamp() + INTERVAL '60 seconds',
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND status = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_generation = :leaseGeneration
  AND lease_until > clock_timestamp();
```

If row count is `1`, the lease was extended. If it is `0`, the worker no longer holds a valid lease: either the lease expired or the job was reclaimed. The worker must stop writing results to the queue and must not ACK using the stale token.

### Use the Database Clock

Compare leases using database time to avoid clock skew across workers. If workers A and B have skewed clocks, letting each worker decide locally whether a lease is still valid produces inconsistent behavior. Workers can use local monotonic clocks to schedule heartbeats, while final ownership conditions must be checked by the database.

### Choosing Lease Duration

A lease that is too short causes jobs to be reclaimed during brief GC pauses or network slowdowns. A lease that is too long delays crash recovery. Choose duration based on processing-time distributions, pause times, heartbeat intervals, and acceptable recovery times.

Heartbeats must run sufficiently ahead of expiration and have their own timeouts. If a heartbeat fails because the database is temporarily unreachable, the worker should treat ownership as uncertain and avoid starting new side effects if possible.

## 10. ACK: Only the Current Owner May Complete the Job

After the handler succeeds, the worker updates the status:

```sql
UPDATE queue_jobs
SET status = 'SUCCEEDED',
    completed_at = clock_timestamp(),
    updated_at = clock_timestamp(),
    lease_owner = NULL,
    lease_until = NULL
WHERE job_id = :jobId
  AND status = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_generation = :leaseGeneration
  AND lease_until > clock_timestamp();
```

If row count is `1`, the job is ACKed. If it is `0`, the worker lost ownership or the lease expired. Never treat the handler returning normally as proof that the job was marked `SUCCEEDED`.

### Why Is Generation Needed If lease_owner Already Exists?

A worker ID may be reused after a restart, or the same worker process might reclaim the job. An owner string alone cannot distinguish an old claim from a new claim. Incrementing `lease_generation` on each claim distinguishes every ownership epoch.

A stale worker might wake up after a long pause and send an ACK. The stale generation no longer matches, so the update is rejected. This is fencing at the queue database layer.

## 11. Reporting Failures and Scheduling Retries

When a handler fails, classify the error:

- **Retryable:** transient timeouts, connection errors, rate limits, or unavailable dependencies per contract.
- **Permanent:** malformed payloads, invalid data, unauthorized operations, or unrecoverable business errors.
- **Ambiguous:** a side effect may have occurred, but the worker does not know the outcome; requires lookup or retrying with the same idempotency key rather than creating a new operation.

For retryable errors, if attempts remain, move the job back to `READY` and set `available_at` in the future. PostgreSQL example:

```sql
UPDATE queue_jobs
SET status = CASE
        WHEN attempt_count >= max_attempts THEN 'DEAD'
        ELSE 'READY'
    END,
    available_at = CASE
        WHEN attempt_count >= max_attempts THEN available_at
        ELSE clock_timestamp() + (:delaySeconds * INTERVAL '1 second')
    END,
    last_error = :errorText,
    updated_at = clock_timestamp(),
    lease_owner = NULL,
    lease_until = NULL
WHERE job_id = :jobId
  AND status = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_generation = :leaseGeneration;
```

For permanent errors, transition directly to `DEAD` regardless of attempt count. Every update must check owner and generation so a stale worker never overwrites a newer worker's outcome.

### Exponential Backoff with Jitter

One way to compute delay:

\[
cap_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

With full jitter, sample randomly:

\[
delay_n \sim Uniform(0, cap_n)
\]

For example `d0 = 1 second`, `dmax = 5 minutes`. Workers should not retry immediately after transient failures because many jobs could return at once and trigger a retry storm.

`attempt_count` increments upon claiming, so the first attempt has value `1`. After the `max_attempts`-th attempt fails, the job moves to `DEAD`; no further attempts are scheduled. If a retry budget or overall deadline is required, store an `expires_at` column and do not claim expired jobs.

## 12. Recovering Jobs When a Worker Dies or Loses Its Lease

A worker can crash after claiming, lose connectivity, or suffer a long pause. A `RUNNING` job cannot stay stuck there forever. A periodic reaper process looks for expired leases:

```sql
WITH expired AS (
    SELECT job_id
    FROM queue_jobs
    WHERE status = 'RUNNING'
      AND lease_until <= clock_timestamp()
    ORDER BY lease_until
    LIMIT :batchSize
    FOR UPDATE SKIP LOCKED
)
UPDATE queue_jobs AS q
SET status = CASE
        WHEN q.attempt_count >= q.max_attempts THEN 'DEAD'
        ELSE 'READY'
    END,
    available_at = CASE
        WHEN q.attempt_count >= q.max_attempts THEN q.available_at
        ELSE clock_timestamp() + (:recoveryDelaySeconds * INTERVAL '1 second')
    END,
    last_error = COALESCE(q.last_error, 'Lease expired before acknowledgement'),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
FROM expired
WHERE q.job_id = expired.job_id
  AND q.status = 'RUNNING'
  AND q.lease_until <= clock_timestamp()
RETURNING q.job_id, q.status, q.attempt_count;
```

The reaper updates only jobs that are still `RUNNING` and whose lease is expired at update time. Re-checking the condition avoids clashing with a worker that just renewed its lease via heartbeat.

Once the job returns to `READY`, another worker can claim it and the generation increments. If attempts have reached the limit, the job moves to `DEAD` so it does not loop infinitely.

### Race Between Heartbeat and Reaper

A heartbeat and the reaper can run almost simultaneously. Both update the same row; row locks and the `lease_until` condition determine the winner. If the heartbeat renews first, the reaper re-checks and does not reclaim a still-valid lease. If the reaper returns the job to `READY` first, the heartbeat no longer matches `status='RUNNING'` and fails.

Never let the reaper read a list of expired leases in one transaction and update them later after releasing locks. Select and update candidates within the same transaction using a locking clause.

## 13. Leases Do Not Guarantee Exactly-Once Side Effects

An important scenario:

```text
1. Worker A claims job J, generation 7.
2. A calls payment provider; provider charges successfully.
3. A pauses/crashes before ACK.
4. Lease expires; reaper returns J to READY.
5. Worker B claims J, generation 8.
6. B calls payment provider a second time.
```

Generation protects queue state: A cannot ACK the job with generation 7 after B claimed generation 8. However, generation does not stop the provider from charging a second time. The provider knows nothing about the queue's fencing token unless the provider's API explicitly supports that mechanism.

For the same job, use a **stable side-effect idempotency key**, such as:

```text
payment-charge:<job_id>
```

Every attempt of the same job reuses this key. Never use `lease_generation` as the idempotency key because generation changes on every reclaim; doing so turns each attempt into a brand-new intent at the provider.

If a job performs multiple distinct side effects, derive a stable key per step:

```text
<job_id>:create-invoice
<job_id>:send-notification
<job_id>:reserve-shipment
```

Each side effect has its own identity that remains constant across retries of that step.

## 14. Fencing Tokens and Stale Workers

`lease_generation` is a monotonically increasing fencing token. Any database mutation performed by a worker should be guarded by generation or an equivalent version check.

For example, a results table can store the latest accepted generation:

```sql
UPDATE job_results
SET result_payload = :result,
    accepted_generation = :generation,
    updated_at = clock_timestamp()
WHERE job_id = :jobId
  AND accepted_generation < :generation;
```

This condition applies only when the result model supports comparing generations and `job_results` already has a matching row; you may need `INSERT ... ON CONFLICT` or another coordinated transaction. The core idea is that the result sink must reject generations older than an already accepted generation.

If a worker calls an external service that does not support fencing tokens, use an idempotency key at that service. Fencing protects ownership ordering; idempotency protects against duplicate effects. In some systems, both are needed.

## 15. Handling Uncertain Side-Effect Outcomes

If a worker calls a provider and times out, do not assume the job definitely failed. Transition the operation into a state requiring lookup or query the provider using the same idempotency key.

A business state machine can live separately from queue status:

```text
Queue job: READY -> RUNNING -> SUCCEEDED
                         |
                         +-> retry/reclaim on lease expiry

External operation: NEW -> IN_PROGRESS -> SUCCEEDED
                                  |
                                  +-> UNKNOWN -> RECONCILIATION
```

The queue job only reflects whether the worker completed processing per its contract. It does not prove whether the provider executed the request if the response was lost. A worker may complete the job by saving the operation as `UNKNOWN` and handing it to a dedicated reconciliation queue, depending on business needs.

Never turn an `UNKNOWN` operation into a new operation with a fresh key. Look up by provider reference or resend the exact same key according to the provider's idempotency contract.

## 16. Dead-Letter Queue and Administrative Operations

A job transitions to `DEAD` when:

- `max_attempts` is reached.
- The handler identifies a permanent error.
- Payload/schema cannot be processed.
- The job passes its business deadline.
- Operational rules require stopping retries and awaiting human intervention.

An admin UI or API should allow:

- Viewing payloads with sensitive data masked.
- Viewing attempt count, last error, claim timestamps, and last worker.
- Viewing lease generation and retry history.
- Viewing correlation IDs, operation IDs, and provider references.
- Replaying the job after the root cause is fixed.
- Cancelling the job if business rules allow.
- Flagging the job for reconciliation if a side effect had an uncertain outcome.

Replays must be controlled. When replaying the same business intent, preserve the stable job/operation idempotency key to prevent duplicate side effects. If it is a new business intent, generate a new request key and record its link to the old job.

## 17. Query Optimization and Fairness

Queue tables can grow rapidly. Optimize around status and readiness time:

- Partial/dedicated index for `READY` jobs so claiming avoids full-table scans.
- Index for `RUNNING` jobs by `lease_until` so the reaper finds expired leases quickly.
- Return only necessary payload fields during claiming; large payloads can reside in object storage with the queue holding only a reference.
- Claim moderate batch sizes so workers do not hold too many leases before processing them.
- Keep claim transactions short and commit immediately.
- Delete/archive terminal jobs per retention policy while keeping the idempotency ledger long enough.
- Track queue depth, oldest ready age, expired lease count, and dead-letter count.

### Priority and Starvation

`ORDER BY priority DESC` favors higher-priority jobs. If high-priority jobs arrive continuously, low-priority jobs may never be claimed. Use aging (raising effective priority over wait time), separate queues, or quotas across priority classes.

`SKIP LOCKED` can also skip a job while another worker locks nearby rows. This is a tradeoff for throughput, not strict FIFO. If strict ordering is a business requirement, design per-partition/key serialization rather than expecting a parallel queue to preserve global order.

## 18. Protecting the Queue During Concurrent Enqueues

Two requests with the same idempotency key can arrive at two API instances simultaneously. The unique constraint on `queue_requests` is the arbiter.

Schedule test:

```text
Request A                         Request B
---------                         ---------
BEGIN                             BEGIN
INSERT key K                      INSERT key K
succeeds                          waits on unique conflict
INSERT job J                      ...
COMMIT                            INSERT creates no row
                                  SELECT ledger K
                                  same hash -> returns job J
```

If hashes differ, request B returns a conflict. Never overwrite job J's payload with request B's payload; doing so would let one client mutate work already accepted for another client.

A unique constraint on `(queue_name, idempotency_key)` must exist in the database. Checking only in an application cache or via a `SELECT` before insert cannot protect across multiple instances.

### Idempotency Keys Need Scope

If multiple tenants can pick the same key, the unique key must include the tenant or corresponding scope, such as `(tenant_id, queue_name, idempotency_key)`. Ensure callers cannot probe another tenant's job status by guessing keys; authorize access before returning `job_id` and status.

## 19. Retention of Jobs and the Idempotency Ledger

If `queue_requests` is deleted immediately when a job finishes, an old request resent later can create a brand-new job. Dedup retention must cover:

- Client/API gateway retries.
- Message redeliveries or DLQ replays if enqueues originate from a broker.
- Worker recovery windows after outages.
- Operational replay windows.
- Business windows needing protection against duplicate side effects.

You can archive terminal `queue_jobs` while retaining `queue_requests` longer. If a duplicate request arrives after the job is archived, the API still returns the same `job_id`; to return detailed status, store a terminal summary in the ledger or query the archive.

For payments, ledgers, or non-repeatable actions, maintain a durable unique business reference in the domain tables rather than relying solely on a short queue-dedup TTL.

## 20. Observability and Alerting

Metrics to measure:

| Metric | Meaning |
|---|---|
| `queue_ready_jobs` | Current number of ready jobs. |
| `queue_running_jobs` | Number of jobs currently holding leases. |
| `queue_oldest_ready_age_seconds` | Age of the oldest READY job. |
| `queue_claim_total` | Total claim operations. |
| `queue_attempt_total` | Total processing attempts. |
| `queue_success_total` | Total completed jobs. |
| `queue_retry_total` | Number of times jobs were scheduled for retry. |
| `queue_lease_expired_total` | Number of leases expired and recovered. |
| `queue_dead_total` | Number of jobs transitioned to DEAD. |
| `queue_duplicate_enqueue_total` | Number of enqueue requests recognized as duplicates. |
| `queue_idempotency_mismatch_total` | Number of requests with matching key but different payload hash. |
| `queue_processing_duration_seconds` | Processing duration per attempt. |
| `queue_claim_wait_seconds` | Connection/claim acquisition latency if measurable. |

Do not use `job_id`, tenant ID, or idempotency key as high-cardinality metric labels. Put detailed identifiers in logs/traces. Metric labels should stay bounded to `queue_name`, `outcome`, `error_class`, or normalized worker pool.

Logs/traces should include:

- `job_id` and correlation ID.
- `queue_name` and worker ID.
- `lease_generation` and attempt number.
- Claim/lease/heartbeat/ACK timestamps.
- Error class, retry delay, and provider reference if present.
- Partially masked idempotency key, never logging secrets or sensitive payloads.

Alert when oldest ready age rises, lease expirations spike, queue depth stops draining, dead-letter count climbs, workers stop heartbeating, or idempotency mismatches appear.

## 21. Hands-On Exercise

Implement the queue in a real database used by your application. You may use PostgreSQL by default; if your project uses MySQL InnoDB or SQL Server, swap in the corresponding claim syntax shown above and run tests against that exact engine.

### Part A: Schema and Enqueue

1. Create `queue_jobs` and `queue_requests` along with all constraints.
2. Create indexes for READY jobs and expired leases.
3. Build an enqueue API accepting queue name, idempotency key, and payload.
4. Compute the request hash from the canonicalized payload.
5. Insert the request ledger and job in the same transaction.
6. If key/hash match, return the same `job_id`; if key matches with a different hash, return a conflict.

### Part B: Claim and Ownership

1. Implement `claimBatch(queueName, workerId, batchSize, leaseDuration)`.
2. Use `SKIP LOCKED` or equivalent locking hints so multiple workers claim in parallel.
3. Increment `attempt_count` and `lease_generation` during claim.
4. Return the lease token to the worker and commit immediately.
5. Implement heartbeat renewing only matching valid owner/generation.
6. Implement ACK succeeding only for the current owner/generation.

### Part C: Retries and Recovery

1. Classify retryable/permanent/ambiguous errors.
2. Compute exponential backoff with jitter.
3. Return jobs with transient failures to READY if attempts remain.
4. Transition exhausted or permanent-failure jobs to DEAD.
5. Implement a reaper that finds expired leases and recovers jobs.
6. Verify a stale worker cannot ACK after a job has been reclaimed.

### Part D: Idempotent Side Effects

1. Create a fake provider with a ledger table supporting idempotency keys.
2. Use `job_id` or a stable operation ID as the key for the same side effect.
3. Simulate the provider succeeding while the worker crashes before ACK.
4. Let the job be reclaimed and re-run the handler.
5. Confirm the provider records only a single side effect.

### Part E: Observability and Operations

1. Log job ID, worker ID, generation, and attempt.
2. Measure queue depth, oldest ready age, expired leases, and dead-letter count.
3. Build a job status lookup API with access control checks.
4. Build a controlled DEAD replay procedure.
5. Define retention for jobs and the request idempotency ledger.

## 22. Mandatory Test Suite

### Test 1: Two Workers Never Claim the Same Lease Generation

Prepare one READY job and two connections. Have two workers claim concurrently. Verify only one worker receives that job in the current claim round; the other receives another job or none. For multi-job batches, the sets of jobs claimed across the two workers must be disjoint.

### Test 2: Two Enqueue Requests with Same Key and Same Payload

Send two concurrent requests with identical `(queue_name, idempotency_key, request_hash)`. Verify only one job is created, both responses contain the same `job_id`, and `queue_requests` contains only one record.

### Test 3: Same Key with Different Payload

Send a second request with the same key but a different hash. Verify the API returns a conflict and the originally created payload/job remain unchanged.

### Test 4: Worker Crashes After Claim

Worker A claims a job and halts without ACKing. Wait for the lease to expire, run the reaper, and let worker B reclaim it. Verify B's generation is greater than A's generation.

### Test 5: Stale Worker Cannot ACK

After B claims the new generation, send an ACK from A using the old generation. Verify row count is `0` and job ownership remains with B.

### Test 6: Side Effect Succeeds but ACK Is Lost

The fake provider accepts a stable idempotency key and records one side effect. The worker crashes before ACK. After reclaim, the worker calls the provider with the same key. Verify the provider's ledger still has only one effect and the job eventually ACKs.

### Test 7: Bounded Retries

Have the handler always return a retryable error. Verify attempt count increments properly, `available_at` moves into the future, and after `max_attempts` the job transitions to DEAD.

### Test 8: Heartbeat Competes with Reaper

Run a heartbeat near lease expiration concurrently with the reaper. Verify only one transition wins according to time predicates and row locks; two lease generations are never valid simultaneously.

### Test 9: Permanent Job Failure

Have the handler return a permanent error. Verify the job moves to DEAD immediately without returning to READY.

### Test 10: Retention and Replay

Archive a terminal job while retaining the request idempotency ledger inside the retention window. Resend the same key and verify no new job is created. After retention expires, behavior must match the defined policy and be tested separately.

Concurrency tests must use independent connections/sessions and barriers/latches rather than `Thread.sleep()` to guess ordering. Log session IDs or transaction IDs when proving the database genuinely executed multiple transactions.

## 23. Common Design Mistakes

- **SELECT READY then UPDATE in a separate transaction:** two workers can claim the same job. Lock rows and update in the same transaction.
- **Holding transactions open while processing payloads:** connections and locks are held too long, exhausting pools. Commit the claim before calling the handler.
- **Storing only worker ID without generation:** a stale worker can overwrite state after a job is reclaimed. Use monotonically increasing fencing tokens.
- **Lease expires while stale worker continues side effects:** can duplicate processing. Use stable idempotency keys downstream and stop workers upon losing lease ownership.
- **Using generation as the idempotency key:** each reclaim becomes a brand-new intent. Use a stable job/operation ID for side effects.
- **ACKing before business effects are persisted:** jobs can be marked done even though work never completed.
- **No reaper:** `RUNNING` jobs remain stuck forever after worker crashes.
- **Unbounded retries:** jobs with persistent errors cycle through the queue endlessly. Use max attempts, backoff, and DEAD.
- **Generating a new key when clients retry enqueue:** one intent can create multiple jobs. Clients must resend the same idempotency key.
- **Same key with different payload returning the old job:** hides caller bugs and can return wrong results. Compare request hashes.
- **Deleting dedup records immediately alongside jobs:** resent old requests can create new jobs. Retain the ledger long enough.
- **Assuming leases provide exactly-once guarantees:** leases only manage ownership in the database; external side effects need separate idempotency.
- **Using SKIP LOCKED while assuming strict FIFO:** locked rows can be skipped and low-priority jobs can starve.
- **Failing to distinguish permanent vs. ambiguous errors:** timeouts may have already triggered side effects; blind retries can multiply effects.
- **Ignoring heartbeat/ACK row counts:** stale workers can wrongly believe they still own the job.

## 24. Ordered Implementation Roadmap

A staged order makes each mechanism verifiable:

1. Create schema, constraints, and indexes.
2. Implement idempotent enqueue with request hash and unique key.
3. Test two concurrent enqueue requests before adding workers.
4. Implement atomic batch claiming and test two connections claiming in parallel.
5. Add lease owner, generation, and heartbeat.
6. Add conditional ACK/fail guarded by owner/generation.
7. Add a reaper recovering expired leases.
8. Add bounded retries, backoff, permanent failures, and dead-letter handling.
9. Move handler execution outside the claim transaction.
10. Add stable idempotency keys for external side effects.
11. Test crashes after claim, after side effects, and before ACK.
12. Add metrics, logs, dashboards, and retention.

Never treat a single "two workers claimed successfully" test as sufficient. Test crash windows, stale workers, duplicate enqueues, and duplicate side effects.

## 25. Conclusion

A reliable database-backed queue coordinates idempotent enqueueing, atomic claiming, lease ownership, fencing tokens, conditional ACK/fail, lease recovery, and bounded retries. A unique constraint on request keys guarantees one enqueue intent never creates multiple jobs; a request hash catches key reuse with altered payloads. Row locking with `SKIP LOCKED` or equivalent hints lets multiple workers pick up distinct jobs without claiming the same row.

Workers hold transactions only while claiming or updating state. They execute work outside transactions, heartbeat when needed, and ACK only while their generation remains valid. The reaper recovers jobs when leases expire; retries apply backoff and dead-letter exhausted jobs. Leases do not guarantee exactly-once side effects: a worker can call a provider and crash before ACK. Therefore, use a stable job/operation ID as the idempotency key for the same effect, store outcomes durably, and maintain reconciliation for uncertain outcomes. Testing with real concurrent connections lets you prove ownership, deduplication, and recovery invariants cleanly before putting the queue into production.
