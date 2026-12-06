# Designing Idempotent Jobs When a Task May Execute Multiple Times

A background task can be executed again when a worker crashes, a Pod is replaced, a node disconnects, a message is redelivered, or a Job/CronJob has a replacement Pod created by its controller. Sometimes a task writes data successfully, yet the worker stops before sending an acknowledgement. Orchestrators and message brokers cannot always know for certain whether the business work was completed.

Therefore, designing a background job requires assuming that the same task may be delivered multiple times. **Idempotency** ensures that repeated execution produces no extra business effects beyond the intended outcome. This is the foundation for using retries, self-healing, and worker scaling without duplicating orders, payments, emails, or data.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners operate workloads on Kubernetes using Jobs, CronJobs, and continuously running workers. This lesson focuses on identifying a logical unit of work, atomically recording processing outcomes, coordinating with external systems, handling retries, and designing jobs that remain safe under concurrent execution or replay.

## 1. Why Can a Background Task Run Multiple Times?

Background tasks are typically triggered by a queue, scheduler, event, or controller. A worker picks up work, performs side effects, and then sends an acknowledgement. Failures can occur between these steps:

- A worker writes data successfully and then crashes before acking the message.
- A worker sends a request to a payment service; the service processes it, but the response is lost.
- A Pod is evicted or a node is drained mid-batch.
- A Job Pod fails and the Job controller creates another Pod to retry.
- The CronJob controller may create more than one Job for a scheduled timestamp in some situations, or miss creating a Job in others.
- An operator replays messages or re-runs a Job to recover data.
- A broker redelivers a message when a consumer disconnects or fails to ack within the timeout.

A common example:

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Worker
    participant D as Database
    Q->>W: Create invoice message
    W->>D: Write invoice
    D-->>W: Commit succeeded
    Note over W: Worker crashes before ack
    Q->>W: Redeliver message
    W->>D: Attempt to write invoice again
~~~

If the second attempt creates a new invoice, the customer is charged or recorded twice. A worker cannot infer that the previous attempt failed simply because it did not receive a response or did not ack in time.

### At-Least-Once, At-Most-Once, and Exactly-Once

| Delivery Model | Meaning | Trade-off |
|---|---|---|
| At-most-once | A message is never redelivered after being handed off under that mechanism | Work may be lost if the consumer fails before finishing |
| At-least-once | A message is redelivered until acknowledged or retry policy is exhausted | Duplicate processing can occur |
| Exactly-once effect | The business effect is recorded only once within the protected scope | Requires transactions, deduplication, or idempotency where the side effect occurs; not provided by the broker alone |

Many queues and background processing systems choose at-least-once because they prioritize not losing work. Applications must tolerate duplicate messages. The phrase "exactly-once" typically holds only within a specific technical boundary, such as transactions between a broker and a supporting state store; it does not automatically guarantee that an email, API call, or external system transaction happens only once.

## 2. What Is Idempotency?

An idempotent operation can be performed multiple times with the same logical input without multiplying the final state or business effect.

At the function level, you can think of it as:

~~~text
f(f(x)) = f(x)
~~~

In applications, what must be guaranteed is **one logical task produces one business outcome**, even if workers attempt execution multiple times.

Examples:

| Operation | Naturally Idempotent? | Safe Approach |
|---|---|---|
| Set order status to SHIPPED | Usually yes if assigning the same state | Use conditional updates by status/version |
| Increment balance by 100 | No; each run adds another 100 | Tie transaction to a unique operation ID |
| Create a new invoice | No if each run generates a new ID | Use a business key/unique constraint or idempotency key |
| Delete a resource by ID | Final state is usually idempotent | Treat not found as an acceptable outcome; check secondary side effects |
| Send an email | No; re-sending can send another email | Use a notification ID, deduplication, or provider API with idempotency |
| Overwrite an object at a fixed key | Possible if intended content and version match | Use a stable object key, checksum, and version condition |

An HTTP endpoint using the PUT method is generally designed with idempotent semantics, while POST typically creates a new action. However, idempotency depends on API semantics and how state is persisted, not merely the HTTP method name.

### Idempotency Does Not Mean Skipping All Subsequent Runs

A re-run may need to resume unfinished parts. For instance, a job sending 10,000 invoices may have completed 6,000 invoices before stopping. A new worker must skip the 6,000 completed items and process the remaining ones. Do not mark an entire batch successful simply because some items already finished.

## 3. Identifying a Logical Unit of Work

Idempotency starts by determining whether two work deliveries represent the same task. You must construct a stable key representing the **business intent**, not a specific Pod execution.

Examples:

- Payment: `payment-intent-8f31`.
- Sending a notification for an event: `notification-evt-2048`.
- Generating an invoice for a tenant and accounting period: `tenant-42:invoice:2026-11`.
- Processing a record in a batch: `batch-2026-11-30:item-000184`.
- Syncing an object: `source-system:object-id:source-version`.

### Keys Must Remain Stable Across Retries

Do not generate a new idempotency key every time a worker starts. If each retry uses a new key, the system treats it as a different task and performs the side effect again.

Never use Pod UID, container ID, process ID, retry attempt, or run timestamp as the primary business key. Those values change whenever a workload is replaced.

Keys are typically derived from:

- A business ID provided by the source system.
- A stable event or message ID.
- A batch ID and individual item ID.
- Tenant/customer combined with operation type and processing period.
- A business intent version when the same entity intentionally needs re-processing.

### Key Scoping

A key must be unique within the proper scope. A key `123` might collide across two tenants or two operation types. It can be scoped by a tuple:

~~~text
scope = tenant_id + operation_type + idempotency_key
~~~

If a caller sends the same key with a different payload, the system must detect the conflict. Store a fingerprint/hash of the normalized payload for comparison. Never silently return an old result for a request with different contents.

### Key Retention Period

Deduplication records must persist at least as long as messages, clients, or operators might replay the task. If records are deleted too early, a replayed old message appears "new" and triggers the side effect again.

For financial tasks or long-retention data, you may need to keep business operation IDs or unique constraints long-term, even after an idempotency cache expires. TTL is a business and operational decision, not just table cleanup.

## 4. Using a Database to Guarantee Single Recording

When side effects and idempotency records live in the same database, you can use transactions and unique constraints to make deduplication part of the business transaction itself.

### Idempotency Record Table

Illustrative schema in PostgreSQL syntax:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id       TEXT NOT NULL,
    operation_type  TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash    TEXT NOT NULL,
    status          TEXT NOT NULL,
    result_ref      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

The primary key prevents two transactions from inserting records for the same logical work. `request_hash` helps detect key reuse with a different payload. `result_ref` stores the created result ID or reference.

### Transaction for Side Effects in the Same Database

General flow:

1. Start a transaction.
2. Attempt to insert the idempotency key guarded by a unique constraint.
3. If insert succeeds, apply business updates.
4. Save the result and mark the operation complete.
5. Commit the transaction.
6. If the key already exists, read the existing record; verify the request hash and return the prior result.

Illustrative SQL in PostgreSQL syntax:

~~~sql
BEGIN;

INSERT INTO idempotency_record (
    tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (
    'tenant-42', 'create-invoice', 'invoice-2026-11', 'sha256:abc...', 'PROCESSING'
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;

-- The application runs the following statements only if RETURNING yields a row.
-- If no row is returned, skip the side effect and read the existing record.
INSERT INTO invoice (tenant_id, invoice_period, amount)
VALUES ('tenant-42', '2026-11', 1250000);

UPDATE idempotency_record
SET status = 'SUCCEEDED',
    result_ref = 'invoice-9001',
    completed_at = now()
WHERE tenant_id = 'tenant-42'
  AND operation_type = 'create-invoice'
  AND idempotency_key = 'invoice-2026-11';

COMMIT;
~~~

This SQL snippet only illustrates the branch where the transaction inserted the key; the application must check the `RETURNING` result. If the insert did not occur because the key existed, the application reads the existing record, compares `request_hash`, and returns the stored result or handles the in-progress status per policy. Do not execute the invoice insert when the transaction does not own the key.

Because the record, business change, and result commit in the same transaction, a crash before commit rolls back all three. A crash after commit but before message ack causes redelivery; the subsequent attempt finds the existing key and does not create a second invoice.

### Handling Two Workers Arriving Simultaneously

Two workers can receive the same message almost simultaneously. A "SELECT first, and if missing then INSERT" check is unsafe because both workers can observe no existing record. A unique constraint or an atomic claim operation must serve as the final arbiter.

If the second worker's insert hits a conflict, it must read the winning worker's record and follow its status:

- `SUCCEEDED`: return the existing result without executing side effects.
- `PROCESSING`: wait, check the lease, or schedule a later retry; do not run in parallel.
- `FAILED_PERMANENT`: do not auto-retry; escalate to an error flow requiring human intervention.
- `FAILED_RETRYABLE`: re-claim only via an atomic/lease mechanism and retry policy.

Do not rely on in-memory mutexes or local caches to deduplicate across multiple Pods. Those locks are not shared and are lost upon process restart.

## 5. Distinguishing In-Progress vs. Completed States

For short tasks whose side effects sit in the same database transaction, the `PROCESSING` state may exist only inside the transaction while only `SUCCEEDED` is committed. For long tasks or tasks calling external systems, processing state must persist across multiple transactions.

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROCESSING
    PROCESSING --> SUCCEEDED
    PROCESSING --> RETRYABLE_FAILED
    RETRYABLE_FAILED --> PROCESSING
    PROCESSING --> PERMANENT_FAILED
    SUCCEEDED --> [*]
    PERMANENT_FAILED --> [*]
~~~

A long-running processing record may include:

- `operation_id`: stable logical ID.
- `status`: current state.
- `attempt_count`: number of attempts made.
- `lease_owner`: worker currently holding processing ownership.
- `lease_expires_at`: timestamp when the lease expires.
- `fencing_token`: monotonically increasing version number per claim.
- `last_error_code`: latest normalized error code.
- `result_ref`: reference to the outcome if successful.

Workers must claim work using a conditional update—for example, claiming only if status is `RECEIVED`/`RETRYABLE_FAILED` or the previous lease has expired. Do not read and update in separate unguarded steps.

### Leases and Fencing Tokens

A lease lets another worker take over when the previous worker disappears. However, the old worker may still be running after losing connectivity and remain unaware that its lease expired. Two workers could then produce side effects simultaneously.

A fencing token is an incrementing number attached to each claim. The target system checks the token and rejects operations from workers presenting an older token. Without fencing at the side-effect target, a lease alone cannot guarantee preventing all stale writes.

For long tasks, each step should record durable progress or checkpoints. A new worker reads the checkpoint and resumes from the unfinished portion while still safely handling cases where the final step completed before the checkpoint updated.

## 6. Message Consumers: Commit First, Ack After

For queues with acknowledgement mechanisms, the generally safe order is:

1. Receive message.
2. Check or create inbox/dedup record.
3. Perform side effect within transaction.
4. Commit transaction.
5. Ack message.

If you ack before committing and the worker crashes, the broker considers the message done and stops redelivering it, while business data may never have been written. If you commit before acking and the worker crashes, the broker redelivers the message; deduplication ensures the next run does not repeat the side effect.

### Inbox Pattern

An inbox table records event IDs that a consumer has already processed. Event IDs must remain stable across redeliveries.

~~~sql
CREATE TABLE processed_message (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same transaction:

- Insert `(consumer_name, event_id)` guarded by a unique constraint.
- If the insert succeeds, apply business changes.
- If the key already exists, skip the side effect and ack the message.
- Commit first, then ack.

The inbox record and side effect must reside in the same transactional store. Storing the record in one database and updating business state in another without distributed transactions or a consistent protocol still leaves a crash gap.

### Outbox Pattern for Producers

A service might commit business data and crash before publishing an event. A transactional outbox solves this by writing both business data and the outbox event within the same transaction:

~~~mermaid
flowchart TD
    A["Application request"] --> T["Database transaction"]
    T --> B["Business state"]
    T --> O["Outbox event with stable ID"]
    B --> C["Commit"]
    O --> C
    C --> P["Outbox publisher"]
    P --> Q["Message broker"]
    Q --> I["Consumer inbox / dedup"]
    I --> D["Consumer business transaction"]
~~~

The publisher may send an event successfully and crash before marking the outbox row as published. When restarted, the publisher sends the event again. Therefore, consumers still need an inbox/deduplication. An outbox ensures events are not dropped between database commit and publish; it does not automatically make broker delivery or consumer side effects exactly-once.

## 7. Side Effects in Systems Outside the Database

A database transaction cannot automatically roll back a request already processed by an external system. For example, a worker calls a payment API; the provider charges the account, but the response times out. The worker does not know whether the transaction succeeded.

Options:

### Use the Provider's Idempotency Key

If the payment API supports an idempotency key, send the exact same key on every retry of the same payment intent. The provider can return the already-recorded result rather than creating a new transaction.

The key must be derived from the payment intent/business operation ID, not the attempt ID. Store the provider reference and response status for reconciliation.

### Query Status Before Retrying

If the provider does not support idempotency keys, look for a query API keyed by merchant reference or transaction reference. When a response times out, check the status before issuing another create-transaction call.

If status cannot be determined with certainty, transition the operation to a state requiring reconciliation instead of blindly retrying.

### Sagas and Compensation

A workflow spanning multiple systems can use a saga: each step has a forward business action and a corresponding compensating action. For instance, reserve inventory first, then charge payment; if payment fails, release the inventory reservation. Compensation is not a perfect physical rollback; it is a new business operation that restores the system to an acceptable state.

### Email, Webhooks, and Notifications

Sending email is not naturally idempotent. If a provider lacks deduplication, an email may be sent even though the worker timed out before recording success. Use notification IDs, provider message IDs, webhook delivery IDs, and reconciliation. Accept that with certain providers, it is impossible to strictly prove an email was sent only once.

## 8. Designing Bounded Retries

Retries suit transient errors such as network timeouts, rate limits, or recovering dependencies. Retries cannot fix permanent business errors.

### Error Classification

| Error Category | Examples | Action |
|---|---|---|
| Transient | Connection reset, timeout, service unavailable | Bounded retry with backoff |
| Throttling | HTTP 429, broker quota | Honor `Retry-After` if present, reduce rate |
| Permanent/business | Invalid payload, nonexistent account, disallowed state | Mark permanently failed or route to manual handling |
| Conflict/concurrent | Another worker holds lease or key already processed | Read current state, wait, or deduplicate |
| Unknown outcome | External request timed out after sending | Query status or retry with the same idempotency key |

### Exponential Backoff and Jitter

Increase wait times between retries and add jitter so workers do not call a dependency simultaneously:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Bound the number of attempts, total processing time, and retry rate. A retry budget prevents retries from exhausting worker capacity or amplifying load on an impaired dependency.

Never retry indefinitely in a tight loop. Never treat all HTTP errors identically. For operations with side effects, retry only when idempotency/deduplication is in place or after verifying the prior attempt produced no effect.

### Dead-Letter Queues and Poison Messages

A perpetually failing message can cause workers to retry endlessly and block backlogs. After a configured number of attempts or time limit, route the message to a dead-letter queue (DLQ) with metadata:

- Event ID and operation ID.
- Attempt count and error timestamp.
- Normalized error code.
- Consumer/version that processed it.
- Correlation ID and safe payload reference.

Avoid writing secrets or sensitive personal data into the DLQ unnecessarily. Replaying from a DLQ must preserve the original operation/event ID if it represents the same logical task. If intentionally triggering a new business processing run, issue a controlled new business operation/version.

## 9. Kubernetes Jobs and CronJobs Also Need Idempotency

Kubernetes Jobs create Pods to complete one or more tasks. When a Pod fails, the Job controller can create another Pod according to its retry policy. In some situations, the same program may be launched multiple times; never assume a Job produces only one business execution.

### Job

Common fields:

| Field | Role |
|---|---|
| completions | Required number of successful completions |
| parallelism | Number of Pods that can run concurrently |
| backoffLimit | Limit on Pod failure retries under the Job mechanism |
| activeDeadlineSeconds | Limit on total duration the Job may remain active |
| restartPolicy | Container restart policy in the Pod; Jobs typically use Never or OnFailure |
| completionMode: Indexed | Assigns an index to each completion for stable work partitioning |
| ttlSecondsAfterFinished | Duration to retain a finished Job before the controller cleans up the resource |

Example batch-processing Job:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-batch-2026-11
spec:
  completions: 10
  parallelism: 3
  completionMode: Indexed
  backoffLimit: 5
  activeDeadlineSeconds: 3600
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.com/invoice-worker:1.8.0
          env:
            - name: BATCH_ID
              value: "invoice-batch-2026-11"
~~~

This example has 10 completions and at most 3 Pods running concurrently. Workers can use the batch ID and completion index to determine their work slice. Ensure each index maps to a stable partition and operations for that partition have their own idempotency key. `ttlSecondsAfterFinished` only cleans up the Job resource; it is not the retention period for business deduplication records.

### Indexed Jobs and Per-Item Locking

With `completionMode: Indexed`, each completion has a stable index within the Job scope. You can construct a key:

~~~text
idempotency_key = batch_id + ":" + completion_index + ":" + operation_version
~~~

If a Pod processing index 4 fails, another Pod can re-run index 4. The key remains identical, so previously committed side effects are not duplicated. If a batch needs to be intentionally re-run with updated logic, increment `operation_version` or issue a new batch ID per business rules.

### CronJob

CronJob creates Jobs on a schedule, but scheduling is approximate. In certain scenarios, the controller may create two Jobs for a single scheduled timestamp or miss creating a Job for that timestamp. Therefore, scheduled tasks must also be idempotent.

`concurrencyPolicy` controls whether Jobs may overlap:

| Value | Behavior | What Is Not Guaranteed |
|---|---|---|
| Allow | Allows Jobs to run concurrently | Two scheduled runs could process the same data |
| Forbid | Skips the new schedule if the previous Job is still running | Does not guarantee missed schedules will be caught up later |
| Replace | Replaces the running Job with a new Job | Side effects committed by the old Job are not automatically rolled back |

Example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
spec:
  schedule: "15 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 4
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/settlement:2.1.0
~~~

Settlement tasks should construct operation IDs per business period—such as `settlement:2026-12-02`—rather than relying on Pod names or Pod start times. If a CronJob triggers a duplicate Job, a database unique constraint or idempotency record prevents settling that period twice. The `timeZone` field is supported on modern Kubernetes versions (stable since v1.27); on older clusters, check how the controller manager interprets schedule timezones.

`Forbid` only avoids some overlaps caused by schedules of the same CronJob; it does not replace business keys and deduplication. `Replace` can stop a Pod mid-processing, so the old job must be safe to retry without duplicating side effects.

## 10. Preventing Duplicates Under Parallel Execution

Idempotency and concurrency control solve related yet distinct problems:

- Idempotency prevents a logical task from producing duplicate effects when re-executed.
- Concurrency control prevents two simultaneous workers from corrupting data or contending over the same resource.

Common techniques:

- Unique constraints on business keys or operation IDs.
- Atomic claims via transactions or compare-and-swap.
- Timed leases accompanied by fencing tokens.
- Partitioning by tenant, account, or key so only one worker handles a group at a time.
- Optimistic concurrency using a version column.
- Serial queues for operations requiring strict ordering.

Example balance update:

~~~sql
UPDATE account
SET balance = balance + 100,
    version = version + 1
WHERE account_id = 'acct-42'
  AND version = 17;
~~~

The version condition prevents overwriting an already-modified version of data, yet by itself does not protect against retries after a transaction has committed. Pair the update with a unique operation ID in the same transaction so one request cannot increment the balance a second time.

Do not rely on start timestamps or message arrival order as the sole mechanism to decide which operation is newer. Messages can arrive out of order; if business logic requires ordering, use a sequence/version issued by an authoritative data source.

## 11. Batch Tasks: Per-Item Checkpointing

A large batch usually should not have only a single completed flag for the entire batch. If a worker stops midway, you need to know which items already finished.

Example status table:

~~~sql
CREATE TABLE batch_item (
    batch_id       TEXT NOT NULL,
    item_id        TEXT NOT NULL,
    status         TEXT NOT NULL,
    result_ref     TEXT,
    completed_at   TIMESTAMPTZ,
    PRIMARY KEY (batch_id, item_id)
);
~~~

Each item is claimed and completed transactionally. The key `(batch_id, item_id)` lets a new worker recognize already-processed items. If an item calls an external service, save the provider reference and pass a provider idempotency key.

A checkpoint should advance past an item only after that item's side effect has been confirmed per business rules. If the checkpoint advances early, an error can cause items to be skipped. If the checkpoint advances afterward, an item may be re-run and must be idempotent.

For ordered batches, persist the cursor/sequence along with committed state. For independent batches, partition and process in parallel. Cap parallelism so it does not exceed database or external service capacity.

## 12. Graceful Shutdown and Resumability

A worker can receive `SIGTERM` during Deployment scale-downs, node drains, or Job Pod termination. Applications should:

1. Stop accepting new messages or items.
2. Finish in-flight work if sufficient time remains.
3. Commit side effects and checkpoints.
4. Ack messages after commit.
5. If unable to finish, allow messages to be redelivered or release leases safely.
6. Close connections and exit before the termination grace period expires.

Never ack a message simply because a worker entered shutdown. If a worker acks and is killed prior to commit, the message may be lost from the pipeline. Conversely, if it commits without acking, redelivery is normal and deduplication must handle it.

If a queue uses visibility timeouts or message leases, renew leases when processing takes longer. A stalled worker can lose message ownership while still running; fencing or idempotency at the side-effect store prevents a stale worker from writing late results.

## 13. Observing and Operating Idempotent Jobs

Even a well-designed idempotent system needs metrics and logs to detect errors, abnormal retries, or spikes in deduplication.

### Useful Metrics

| Metric | Meaning |
|---|---|
| jobs_started_total | Count of times workers started processing |
| jobs_succeeded_total | Count of completed tasks |
| jobs_failed_total | Count of failed tasks |
| jobs_retried_total | Count of retry attempts |
| jobs_deduplicated_total | Count of tasks recognized as already processed |
| job_duration_seconds | Processing duration |
| queue_oldest_message_age_seconds | Age of the oldest queued message |
| dead_letter_messages | Count of messages in the DLQ |
| idempotency_conflicts_total | Count of keys reused with differing payloads |
| lease_expirations_total | Count of leases expiring prior to completion |

Never attach high-cardinality idempotency keys, user IDs, or event IDs as metric labels. Put them in controlled logs/traces for tracing.

### Logs and Traces

Each execution attempt should record:

- `operation_id` or event ID with sensitive data masked.
- `job_name`, `job_run_id`, Pod name, and attempt number.
- Consumer/worker version.
- Before and after states.
- Start time, end time, and error code.
- Provider reference if external side effects occurred.

Attempt numbers help investigations but must never serve as idempotency keys. One operation may span many attempts yet yield only one business effect.

### Reconciliation

For payments, settlements, or critical syncs, run periodic reconciliation jobs:

- Compare operations recorded internally against provider state.
- Find operations stuck in `PROCESSING` too long or with expired leases.
- Detect unpublished outbox rows and anomalous inbox entries.
- Check batch items still pending past deadlines.
- Route undetermined cases into an investigation queue.

Reconciliation is the final safety net when responses are lost or external systems remain in states that cannot be resolved immediately.

## 14. Testing Idempotency

Do not test only the single-run happy path. Test crash points and duplicate deliveries.

1. Send the same event twice consecutively; business output must be recorded only once.
2. Submit the same idempotency key concurrently from two workers; the unique constraint allows only one transaction to execute the side effect.
3. Crash before transaction commit; the retry must succeed.
4. Crash after commit but before ack; redelivery must not create a second side effect.
5. Provider processes a request yet the response times out; retrying with the same provider key must return the same result or allow status lookup.
6. Reuse the same key with a different payload; the system must report a conflict.
7. Stop a Pod mid-batch; the new worker must process only the remaining items without omissions.
8. Trigger two overlapping CronJob runs; period-based operation IDs prevent duplicate processing.
9. Let a lease expire while the old worker keeps running; a fencing token blocks stale writes from the old worker.
10. Replay messages from the DLQ; preserve the event ID so deduplication stays active.

### Acceptance Criteria

- Count of unique business operations equals count of valid operations that should occur.
- Retries do not inflate invoices, payments, or notifications unintentionally.
- No work is lost when workers stop prior to commit.
- Messages are acknowledged only after outcomes are durable.
- Operations with undetermined state are routed to reconciliation rather than blindly retried.
- Jobs and CronJobs can be re-run without corrupting data.

## 15. Common Misconceptions

**"A Job has `completions: 1`, so the program runs only once."** The Job controller can spawn replacement Pods and re-run the program under failure conditions. Tasks require business-layer idempotency.

**"Broker exactly-once means the payment API is called only once."** Broker guarantees do not automatically cover database transactions and external side effects. You need idempotency keys or reconciliation where side effects happen.

**"SELECT first then INSERT is enough to prevent duplicates."** Two workers can both SELECT before any record exists. Use unique constraints or atomic claims to handle race conditions.

**"Generate a new idempotency key on every retry."** Doing so treats the same operation as brand new work. Keys must remain stable across attempts.

**"With a lease, two workers can never run at the same time."** An old worker can continue running after its lease expires. Fencing tokens or ownership checks at the data store reject stale operations.

**"Ack messages first and process later to avoid duplicate deliveries."** A worker crashing after ack loses work. Commit side effects first, ack afterward; use an inbox to tolerate redelivery.

**"CronJob `concurrencyPolicy: Forbid` guarantees no duplicate runs."** It only controls certain controller-managed overlaps; it does not replace operation keys, unique constraints, or deduplication.

**"Deleting a finished Job deletes idempotency history."** Job resources and business deduplication records are distinct data. Job TTL should not erase records needed for replay protection.

**"Sending emails or webhooks can be safely retried like database updates."** External services may have executed the side effect even if the response was lost. Use provider idempotency, delivery IDs, status queries, or reconciliation workflows.

## 16. Background Job Design Checklist

| Question | Design Requirement |
|---|---|
| How is a logical unit of work identified? | Stable business operation ID/event ID |
| Does the key remain unchanged across retries? | Yes; do not use Pod UID or attempt number |
| Can two workers receive the same task? | Protected by unique constraints/atomic claims |
| Are side effects and dedup records in the same transaction? | Yes if in the same database; across systems use outbox/provider keys/reconciliation |
| What if a key is reused with a different payload? | Reject as a conflict |
| Which errors are retried? | Retry only transient errors or undetermined states per policy |
| Do retries have backoff and limits? | Yes: delay, jitter, max attempts/deadlines, and retry budgets |
| Do long Jobs have checkpoints? | Yes: durable checkpoints per item/partition |
| How are acks handled when a worker stops? | Ack after commit; if uncommitted, allow redelivery |
| Can Jobs/CronJobs run multiple times? | Yes; enforce idempotency at the business layer |
| Does DLQ replay preserve IDs? | Keep the same ID for the same logical operation |
| Are external side effects reconciled? | Yes, via status queries and reconciliation |

## 17. Self-Check

1. Why might a worker process a message twice even if the broker sent confirmation on the first delivery?
2. Distinguish at-least-once delivery from an exactly-once business effect.
3. Why must an idempotency key represent a logical operation rather than a single Pod run?
4. A worker writes an invoice successfully and crashes before acking. How do transactions and unique constraints prevent a second invoice?
5. Why is a SELECT check before INSERT insufficient to stop two concurrent workers?
6. Which two gaps between a database and a message broker do the inbox and outbox patterns solve?
7. If a payment API times out after sending a request, why should you not retry with a new idempotency key?
8. A CronJob sets `concurrencyPolicy: Forbid`. Why does the task still require idempotency?
9. A worker is replaced mid-batch. Should checkpoints be saved per batch or per item? What does that depend on?
10. When should an operation be routed to reconciliation instead of automatic retries?

An idempotent background job has a stable business identifier, records outcomes and side effects atomically, safely handles contention across multiple workers, and pairs bounded retries with reconciliation. Applying these principles to Kubernetes Jobs, CronJobs, and continuously running consumers lets systems self-heal and replay work while preserving accurate business outcomes.
