# Limits of Exactly-Once Guarantees and Duplicate-Prevention Requirements

A background task can execute multiple times even if an operator creates only one Job or declares a single CronJob schedule. A container may finish writing data yet lose connectivity before Kubernetes records Pod completion. The Job controller sees an unconfirmed run and spawns a retry Pod. The new attempt may execute the exact same operation again, causing an invoice to be recorded twice, an email to be sent repeatedly, or an account to be debited multiple times.

Kubernetes Jobs and CronJobs manage task lifecycles, completion counts, schedules, and retries. They do not provide an atomic distributed transaction spanning the process inside a Pod to a database, message broker, or external API. Therefore, you cannot infer an exactly-once guarantee merely from a Job having `completions: 1`, a CronJob having a single schedule, or a Pod exiting with code 0.

To run background tasks safely, distinguish an execution attempt from a business operation, anticipate retries, and design duplicate handling. Systems typically achieve an **effectively-once** outcome by combining retry-capable delivery with idempotency keys, deduplication, transactions, and concurrency control. This responsibility rests with the application and storage/dependent systems alongside Kubernetes orchestration.

In the **DevOps Orchestration Fundamentals** module, learners study workload lifecycles, self-healing, scheduling, and task orchestration on a cluster. This lesson focuses on the limits of exactly-once guarantees and duplicate-prevention requirements for Jobs/CronJobs, enabling tasks that retry safely and produce verifiable outcomes.

## Learning Objectives

After this lesson, learners can:

- Distinguish at-most-once, at-least-once, exactly-once, and effectively-once semantics.
- Explain why Jobs/CronJobs do not guarantee a side effect happens only once.
- Identify scenarios causing retries, duplicate Jobs, or overlapping executions.
- Choose appropriate `concurrencyPolicy`, `backoffLimit`, `activeDeadlineSeconds`, and `startingDeadlineSeconds`.
- Design stable idempotency keys and deduplication mechanisms where business state resides.
- Apply transactions, unique constraints, inbox/outbox, leases, and fencing to control duplicate processing.
- Test retries, crashes, timeouts, and concurrent execution without producing duplicate side effects.

## 1. Distinguishing an Execution Attempt from a Logical Operation

An execution attempt is one invocation of a process or Pod running a program. A logical operation is the business work to complete—such as settling customer A's November invoice or aggregating the daily report for 2026-12-01.

One logical operation may span multiple execution attempts:

- The first attempt writes data successfully yet the Pod is lost before the Job controller records completion.
- A second attempt runs because the controller does not know the earlier operation succeeded.
- A third attempt is launched by an operator seeing the Job in an unclear state.
- Another CronJob or an external system submits the same request.

If the program treats each execution attempt as brand-new work, attempts can produce multiple outputs. If the program recognizes the same operation via a stable identifier and checks prior outcomes, it can skip duplicates or return the previous result.

### Four Ways to Describe Delivery Semantics

| Semantics | Meaning | Primary Risk |
|---|---|---|
| At-most-once | An operation is attempted at most one time | Work can be lost if the attempt fails or outcome goes unconfirmed |
| At-least-once | The system keeps retrying until confirmed or retry policy expires | An operation can be executed multiple times |
| Exactly-once | An operation produces exactly one recorded effect within a defined boundary | Requires atomic coordination across identity, state, and side effects |
| Effectively-once | Multiple attempts may occur, yet the system records only one business effect | Requires idempotency, deduplication, and explicit transaction boundaries |

Exactly-once is always scoped to a specific boundary. For example, a database can ensure an idempotency key creates only one row using a unique constraint and transaction. That does not automatically ensure an external email is sent only once unless the email provider supports idempotency or participates in the same transaction.

In distributed systems, sending a request and receiving confirmation are two separate events. If a client times out after the server committed, the client cannot tell from the timeout alone whether the operation failed or succeeded. Retrying without an operation identifier risks creating duplicate effects.

## 2. Jobs Do Not Guarantee Side Effects Happen Only Once

Kubernetes Jobs track successful Pod completions per configuration. When a Pod fails, the Job controller can spawn another Pod to retry depending on restart policy, backoff limit, and related settings.

A simple Job declaration:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-reconcile
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 4
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: registry.example.com/finance/reconcile:1.3.0
          args: ["--period", "2026-11"]
~~~

In this example:

- `completions: 1` requires one successful completion recorded by the Job.
- `parallelism: 1` limits concurrent Pods according to the Job target.
- `backoffLimit` caps allowed failure retries under the retry mechanism.
- `activeDeadlineSeconds` caps total duration the Job may stay active.
- `ttlSecondsAfterFinished` enables cleanup after the Job completes or fails.
- `restartPolicy: Never` makes the Pod terminate rather than restarting containers inside the same Pod when containers exit.

These fields control lifecycle and retries. They do not turn invoice writes or payment API calls into exactly-once operations.

### The Window of Uncertainty After a Side Effect

Consider this sequence:

1. A Pod sends a request to write a transaction in the target system.
2. The target system commits the transaction successfully.
3. The network drops before the Pod receives the response, or the Pod is killed before recording completion.
4. The Job controller receives no proof the Pod succeeded and launches a new attempt.
5. The new Pod submits the same request again.

Kubernetes cannot know whether the target system committed at step 2. If the program sends a new request lacking an idempotency key, the target system may record the transaction a second time.

### `parallelism: 1` Does Not Eliminate Duplicates

Setting `parallelism: 1` limits concurrent Pods within the same Job per configuration, yet does not protect against:

- A prior attempt that committed side effects before confirming completion.
- An operator manually creating another Job for the same data range.
- Two different CronJobs processing the same entity.
- An external system re-invoking the same operation.
- An old Pod still terminating while a new run begins.

Even with only one worker running at a time, sequential retries can duplicate side effects. Idempotency remains mandatory.

## 3. CronJobs Can Create Duplicate Runs or Miss Schedules

CronJob creates Jobs on a schedule. The controller polls schedules periodically and creates corresponding Jobs; this is time-based orchestration, not a real-time scheduler guaranteeing execution at an exact absolute second.

Scenarios to anticipate:

- Controller or API server interruptions delay schedule evaluation.
- A prior Job runs longer than the schedule interval.
- An operator creates a manual Job while the CronJob is also running.
- The controller reconciles state after a restart or disconnect.
- A Job is created yet its Pod stays pending due to resource shortages.
- Runs are skipped due to starting deadlines or too many missed schedules.

Kubernetes documentation warns that programs run by CronJobs must be idempotent because in certain circumstances two Jobs may be created—or no Job created—for a single scheduled time. Accordingly, never use Job names or run counts as sole proof that a business operation executed exactly once.

### CronJob Example

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
  namespace: finance
spec:
  schedule: "15 2 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      completions: 1
      parallelism: 1
      backoffLimit: 4
      activeDeadlineSeconds: 3600
      ttlSecondsAfterFinished: 86400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/finance/settlement:2.1.0
              args: ["--business-date", "from-schedule"]
~~~

This example schedules at 02:15 UTC, prevents another Job from the same CronJob from starting while the previous Job remains active, and allows late starts only within the configured deadline. The task must still resolve its business date and apply a stable idempotency key for that processing date.

`timeZone` is supported in modern Kubernetes versions; confirm cluster support before use. If omitted, the schedule is interpreted in the timezone of `kube-controller-manager`; never assume that matches an operator's local timezone.

### What Does `concurrencyPolicy` Control?

CronJob provides three concurrency policies:

| Policy | Behavior | Considerations |
|---|---|---|
| `Allow` | Allows Jobs from the same CronJob to run concurrently | Can overlap and duplicate work if data ranges intersect |
| `Forbid` | Does not create a new Job if the prior Job created by that CronJob is still active | New schedules may be skipped; not an unlimited catch-up queue |
| `Replace` | Requests replacing the running Job with a new Job | Deleting the old Job does not mean external side effects stopped instantly |

Concurrency policy applies only between Jobs created by the same CronJob. It does not lock manual Jobs, Jobs from other CronJobs, or external processes accessing the same data.

With `Replace`, deleting a Job/Pod goes through normal termination. Applications can take time to shut down, and an outbound request already sent to an external system can still commit after the Pod receives a stop signal. If the new Job starts before old side effects finish, two runs can overlap at the target system.

### `startingDeadlineSeconds` and Missed Schedules

`startingDeadlineSeconds` specifies the maximum delay allowed for the CronJob controller to create a Job for a missed schedule. If a schedule is overdue beyond that limit, the run is skipped. This prevents running stale tasks that no longer make sense after an extended controller outage.

If unset, CronJob can evaluate missed schedules back to the most recent schedule. When too many missed schedules accumulate in one evaluation pass, the controller creates no Jobs for them and logs an error about excessive missed schedules. Therefore, tasks require a separate catch-up strategy if missing a period is unacceptable.

### `suspend` and Skipped Schedules

Setting `suspend` to `true` stops CronJob from creating new Jobs while paused; active Jobs are not automatically halted merely because `suspend` changed. When re-enabled, the controller may treat schedules during the pause as missed schedules, subject to `startingDeadlineSeconds` and evaluation limits.

If catch-up is needed, explicitly define the target time window and launch backfill operations keyed by period. Never un-suspend a CronJob assuming all missed periods will automatically execute exactly once.

## 4. Retries and Backoff Do Not Replace Idempotency

Retries are necessary to overcome transient faults such as timeouts, network resets, or node failures. Yet retries increase the chance the same operation is submitted multiple times.

A Job can fail due to:

- Process exiting with an error code.
- Pod eviction or node disconnect.
- Container `OOMKilled`.
- API call timing out even after the target system processed it.
- Application killed mid-write.
- Temporary dependency unavailability.

`backoffLimit` caps the number of retried failures; it does not cap side effects already committed at target systems. `activeDeadlineSeconds` bounds how long a Job remains active, yet hitting the deadline does not roll back committed operations.

Restart policy also affects where retries happen:

- `Never`: when the container exits, the Pod ends; the Job controller can create a new Pod to retry.
- `OnFailure`: kubelet can restart the container in the same Pod on failure; the Job controller tracks Pod state and completion criteria.

Select the policy per observability and retry needs, though both cases require the application to handle re-execution safely.

## 5. Idempotency: Multiple Requests, Single Business Effect

An operation is idempotent if repeating the same request changes the final outcome no more than executing it once.

Examples:

- Setting an invoice's status to `PAID` by invoice ID can be idempotent when updated conditionally and recorded uniquely.
- Incrementing a balance by 100,000 VND is not idempotent if resending the command adds it again.
- Creating a daily report row can be idempotent if the database enforces a unique key on date and report type.
- Sending email is a non-idempotent side effect; it requires an idempotency-capable provider or a separate dedup/dispatch mechanism.

### Idempotency Keys Must Represent Business Operations

Keys must remain stable across retries. Never generate a fresh random UUID on every run, as that makes every retry look like a distinct operation.

Keys can be constructed from:

- Task type.
- Business entity identifier.
- Data period or processing date.
- Tenant or data scope.
- Partition or work-item index.

Examples:

~~~text
settlement:merchant-42:2026-12-01
invoice-close:tenant-7:invoice-8831
report:daily-sales:2026-12-01:region-south
reconcile:account-918:statement-2026-12
~~~

If a Job re-runs for the same merchant and business date, the key must stay identical. Building keys from Pod names, Job UIDs, or retry timestamps prevents deduplication from recognizing the repeated operation.

### Defining Uniqueness Scope

Keys must have an unambiguous scope. For instance, a daily report may need uniqueness across report type plus business date; a per-tenant report also needs tenant ID. Too broad a key accidentally merges distinct valid tasks. Too narrow a key yields multiple keys for one task and still creates duplicates.

## 6. Deduplication with Unique Constraints and Transactions

When side effects live within a single database, a solid pattern persists the idempotency key and business data changes in the same transaction. Unique constraints guarantee only one transaction can claim the key.

Example table tracking processed operations:

~~~sql
CREATE TABLE processed_operations (
    idempotency_key TEXT PRIMARY KEY,
    operation_type TEXT NOT NULL,
    result JSONB,
    completed_at TIMESTAMPTZ
);
~~~

General processing flow:

~~~sql
BEGIN;

INSERT INTO processed_operations (
    idempotency_key,
    operation_type
)
VALUES (
    'settlement:merchant-42:2026-12-01',
    'daily-settlement'
)
ON CONFLICT DO NOTHING;

-- Application checks the number of inserted rows.
-- If the key already exists, read the stored result and do not repeat the side effect.
-- If the key is new, apply the business data change within this transaction.

UPDATE merchant_balances
SET settled_amount = settled_amount + 125000
WHERE merchant_id = 'merchant-42';

UPDATE processed_operations
SET result = '{"status":"completed"}',
    completed_at = NOW()
WHERE idempotency_key = 'settlement:merchant-42:2026-12-01';

COMMIT;
~~~

This snippet illustrates the transactional flow; the application must check the `INSERT` outcome before executing the balance `UPDATE`. If the key already existed, read the stored result and finish without repeating the mutation. If the business `UPDATE` or transaction fails, both the key claim and data change roll back together.

Do not perform the database side effect first and write the idempotency key in a separate transaction afterward. If the process crashes between the two operations, a retry will not see the key and can duplicate the side effect.

### Avoiding Stuck Processing States

Some systems record a key in `PROCESSING` state before performing long work. In that case, design:

- Leases or ownership expirations to detect dead workers.
- Owners and fencing tokens so stale workers cannot continue writing after lease expiration.
- Retry rules or transitions to a recoverable `FAILED` state.
- Storing completion outcomes so retries can return prior results.
- Handling rules when concurrent requests arrive for a key currently in `PROCESSING`.

Writing only a `PROCESSING` flag without leases or recovery leaves an operation stuck permanently after a crash. Allowing a new worker to take over a lease without fencing lets an old worker execute side effects after the new worker has already started.

## 7. When Side Effects Are Outside the Database: Inbox and Outbox

A database transaction cannot automatically span an independent payment API, email provider, or message broker. If an application commits to the database and then calls an external API, the process can crash between the two steps. Calling the external API first and committing afterward likewise risks crashing after the side effect yet before persisting the result.

### Transactional Outbox

A transactional outbox writes business changes and an outbound event inside the same database transaction. A dispatcher reads the outbox and sends events to a broker or API. If the dispatcher crashes after sending yet before marking sent, it can send again; consumers still must deduplicate.

~~~text
Business transaction
    |
    +-- Update business data
    |
    +-- Insert outbox event with stable event_id
    |
    +-- Commit both atomically

Outbox dispatcher
    |
    +-- Read unsent event
    +-- Publish event_id and payload
    +-- Mark sent after acknowledgement
            |
            +-- If acknowledgement is uncertain, retry same event_id
~~~

Outbox prevents losing events between database commit and message send, yet the dispatcher itself can still publish duplicates. Receivers therefore require an inbox or deduplication by `event_id`.

### Consumer Inbox or Deduplication

Consumers persist processed `event_id` values with a unique constraint. Recording the `event_id` and mutating consumer business data should share the same transaction. If an event arrives again, the consumer sees the existing key and skips repeating the side effect.

For external APIs, pass a stable idempotency key when the provider supports it. Understand the provider's key scope and retention window; a key deduplicated for only a short window will not guard against retries days later.

### Scope of Effectively-Once

Outbox/inbox can yield an effectively-once outcome across a pipeline when:

- Events carry stable identifiers.
- Producers persist business changes and outbox rows in the same transaction.
- Consumers persist deduplication records and side effects in the same transaction.
- Retries preserve the exact same `event_id`.
- Deduplication records persist long enough to cover all possible retries or replays.

If a flow traverses a system lacking idempotency and transactional participation, explicitly define the system's guarantee boundary and accept the need for reconciliation.

## 8. Concurrency Control: Locks, Leases, and Fencing Tokens

Idempotency addresses repeated delivery of the same operation, yet systems also need controls against two workers modifying the same data concurrently.

Common techniques:

- **Unique constraints:** prevent creating duplicate keys or business records.
- **Optimistic concurrency:** conditional updates checked against current version or state.
- **Database row locks:** lock rows inside transactions to serialize changes.
- **Leases:** grant timed processing ownership that expires if a worker disconnects.
- **Fencing tokens:** monotonically increasing tokens per lease grant; target systems reject writes from workers with older tokens.
- **Partition ownership:** partition data so a single worker owns a given slice at a time.

Distributed locks are safe only when target systems verify ownership or fencing tokens. A worker can pause long enough for its lease to expire and a new worker to claim ownership, only for the old worker to wake up and keep writing. Without fencing, both can trigger side effects simultaneously.

Never rely on Pod names, hostnames, or `parallelism: 1` as distributed locks. Those values do not represent durable business ownership.

## 9. Parallel Jobs and Indexed Completion

A Job can split work across `parallelism` and `completions`. With `completionMode: Indexed`, each Pod receives a completion index. This works well for partitions, shards, or pre-split datasets.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: monthly-export
spec:
  completionMode: Indexed
  completions: 12
  parallelism: 4
  backoffLimit: 6
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: export
          image: registry.example.com/data/exporter:1.8.0
          env:
            - name: JOB_COMPLETION_INDEX
              valueFrom:
                fieldRef:
                  fieldPath: metadata.annotations['batch.kubernetes.io/job-completion-index']
~~~

Each index represents a logical unit of work. However, an index may retry on Pod failure; under certain error conditions or network partitions, multiple Pods might launch for the same index before state converges. Applications must record each partition with a unique key, such as `export:2026-11:partition-07`.

When parallelizing, verify:

- Do partitions have non-overlapping boundaries?
- Can two workers ever write to the same target object?
- How are partition outputs committed and checkpointed?
- Can a retried partition re-run safely?
- Can execution resume from checkpoints without gaps or duplicate work?

Never signal completion before partition side effects commit durably. Conversely, if side effects commit yet the Pod dies before the Job records completion, the next attempt must recognize the partition already succeeded.

## 10. Choosing `concurrencyPolicy` and Retries by Business Semantics

No single policy fits every CronJob. Evaluate runtimes, data overlap risk, and missed-schedule handling.

| Scenario | Design Recommendation | Why |
|---|---|---|
| Every period must run sequentially, never silently skipped | `Forbid` paired with alerts and a backfill workflow | Prevents overlap from the same CronJob; skipped periods still need handling |
| Periods are independent and safe in parallel | `Allow` with per-period partitions/keys | No need to block on prior runs when data does not intersect |
| Newer run supersedes obsolete prior work | `Replace` only if the app supports safe cancellation | Deleting a Job does not undo already-dispatched side effects |
| Long task prone to interruption | Bounded retries with backoff, checkpoints, and idempotency | Resumes without repeating all prior effects |
| Backfilling multiple periods | Launch Jobs with per-period business keys | Clearly distinguishes each operation and prevents duplicates |

If `Forbid` skips a schedule while a prior Job runs, configure missed-schedule alerts and a mechanism to backfill that period. If `Allow` runs multiple Jobs concurrently, ensure each Job owns a distinct data scope or uses locks/deduplication to prevent contention.

Base `backoffLimit` on dependency recovery capability and remaining time inside `activeDeadlineSeconds`. Retrying too aggressively triggers retry storms; retrying too little turns transient hiccups into failed tasks needing manual intervention. Add exponential backoff, application-level jitter, and overall processing time bounds where appropriate.

## 11. Job Cleanup Does Not Mean Deleting Business History

CronJob history limits and TTL-after-finished bound how many Kubernetes resources stay in the cluster. They should never be the sole record of processed state.

Once a Job is cleaned up:

- Pod logs may no longer be accessible via Kubernetes.
- Related statuses and Events vanish with the resource.
- Operators struggle to confirm which periods completed without external audit records.
- A CronJob might still recreate a scheduled period, or an operator might trigger a backfill.

Persist business operation keys, outcomes, timestamps, program versions, and processing statuses in an appropriate database or audit store. Job names and Pod UIDs help trace execution attempts, not uniquely identify business operations.

## 12. Workflow for Designing Retry-Safe Background Tasks

Before deploying a Job or CronJob, specify:

1. **Logical operation:** what is one business unit? One day, one invoice, one customer, or one partition?
2. **Stable key:** which key remains identical across retries and manual reruns?
3. **Side effects:** where does the program write databases, publish messages, call APIs, send emails, or update files?
4. **Atomic boundary:** what shares a single database transaction? What needs outbox/inbox or provider idempotency?
5. **Concurrency:** can two Jobs run simultaneously? If so, could they touch the same data?
6. **Retry policy:** which errors retry, which stop immediately, and what are backoff and deadlines?
7. **Checkpoints:** for long tasks, where can execution resume without gaps or duplicate effects?
8. **Reconciliation:** how is internal state compared against target systems when responses are lost?
9. **Retention:** how long must deduplication keys and audit records survive to cover retries, replays, and backfills?
10. **Alerting:** who gets paged when Jobs fail, schedules are skipped, or tasks run abnormally long?

## 13. Observing and Diagnosing Duplicate Processing

Basic commands:

~~~bash
kubectl get cronjob -n finance
kubectl describe cronjob daily-settlement -n finance
kubectl get jobs -n finance --sort-by=.metadata.creationTimestamp
kubectl get pods -n finance -l job-name=<job-name>
kubectl describe job <job-name> -n finance
kubectl logs job/<job-name> -n finance
kubectl get events -n finance --sort-by=.lastTimestamp
~~~

When investigating a duplicated side effect, correlate:

- Scheduled time, Job creation time, Job UID, and Pod UID.
- Business operation key and data period.
- Retry counts, exit codes, Pod termination reasons, and per-attempt logs.
- Request IDs or idempotency keys sent to target systems.
- Database transactions, unique constraint conflicts, and audit records.
- Commit timestamps of side effects relative to when the Job/Pod was marked complete.
- CronJob concurrency policy, starting deadlines, and manually launched Jobs.

| Symptom | Possible Causes | Evidence to Look For |
|---|---|---|
| One invoice has two transactions | Retry after commit with lost response | Operation key, transaction ID, request logs |
| Two Jobs process the same business date | `Allow`, manual run, or re-evaluated schedule | CronJob, Job labels, scheduled time |
| New Job started while old Job was stopping | `Replace` and asynchronous termination | Pod deletion timestamp, `SIGTERM` logs, side-effect timestamps |
| A partition exported data twice | Retried Indexed completion or non-durable checkpoint | Completion index, partition key, output manifest |
| Job Complete yet business result missing | Completion recorded before side effects became durable | Job logs, transaction commit, downstream status |
| CronJob missing a Job for a period | `Forbid`, `suspend`, or `startingDeadlineSeconds` | CronJob Events, missed schedules, active Jobs |
| Continuous retries overloading dependency | Backoff too short or non-recoverable error | Retry counts, request rate, dependency latency |

Job Complete only indicates Kubernetes recorded completion per Job conditions. To verify business accuracy, reconcile outcomes by business key in the target system.

## 14. Testing Failure Windows That Cause Duplicates

An idempotency test suite should deliberately trigger cases where responses and side effects are not confirmed together:

- Kill a Pod immediately after database commit yet before the process exits cleanly.
- Inject a client timeout after the target API received and processed the request.
- Re-run the same Job with the same business key.
- Launch two Jobs processing the same period concurrently to test unique constraints or locks.
- Run a CronJob longer than its schedule interval under each concurrency policy.
- Restart a node or simulate network drops while a Job writes data.
- Replay the same message or outbox event multiple times.
- Restart a worker after persisting a checkpoint yet before completion is reported to Kubernetes.

Passing criteria:

- Execution attempt counts may exceed one while only a single business effect is recorded.
- Retries return saved results or resume cleanly from checkpoints.
- Two concurrent workers cannot create two side effects for the same operation key.
- Tasks never get stuck permanently in `PROCESSING` after a crash.
- Logs/audits suffice to trace every attempt and final outcome.
- Backfills and manual reruns create no duplicate transactions.

## 15. Common Misconceptions

**"`completions: 1` means it runs only once."** It requires one recorded completion; Pods can re-run and side effects may happen before completion is confirmed.

**"`parallelism: 1` eliminates duplicates."** It caps concurrent Pods within a Job, yet does not eliminate sequential retries, manual Jobs, or other systems invoking the operation.

**"`Forbid` guarantees zero overlaps."** It governs only Jobs from the same CronJob; other Jobs and external processes can still touch the same data.

**"`Replace` instantly cancels all prior side effects."** Pod deletion takes termination time and cannot retract requests already committed by target systems.

**"Job Complete means data was processed exactly once."** Completion is an orchestration state; uniqueness and integrity must be verified in business systems.

**"Retries only happen when apps exit with errors."** Timeouts, lost responses, node failures, and uncertain states also trigger re-submission.

**"A fresh UUID per attempt is an idempotency key."** Keys must represent the same business operation and stay unchanged across all retries.

**"Marking processed before executing side effects is enough."** If a worker dies after setting the flag yet before the side effect, work is lost. Writing the flag after the side effect in a separate transaction allows retries to duplicate. Use transactions or protocols aligned with side-effect boundaries.

**"Replication or outbox automatically yields end-to-end exactly-once."** These still require consumer deduplication and clear transaction boundaries; deliveries can still repeat.

## 16. Operational Principles

- **Separate execution attempts from logical operations:** Pod/Job UIDs trace attempts; business keys identify the work to finish.
- **Assume retries by default:** design programs to re-run safely when prior outcomes are uncertain.
- **Use stable idempotency keys:** keep keys unchanged across retries, manual reruns, and replays.
- **Place unique constraints where state resides:** use transactions to write deduplication records and database side effects atomically.
- **Use outbox/inbox for multi-system flows:** persist events atomically with source data and deduplicate at consumers.
- **Control concurrency:** apply transactions, locks, leases, and fencing whenever multiple workers may touch shared data.
- **Configure CronJob per schedule semantics:** pick `Allow`, `Forbid`, or `Replace`; handle missed schedules and backfills explicitly.
- **Bound retries and duration:** combine backoff, `backoffLimit`, `activeDeadlineSeconds`, and alerts.
- **Maintain audit records independently from Job resources:** retain business keys, outcomes, and transaction IDs long enough for reconciliation.
- **Test post-commit crashes and timeouts:** verify side effects do not duplicate when completion goes unrecorded by Kubernetes.

Jobs and CronJobs provide orchestration for tasks, retries, and schedules, yet cannot alone guarantee a business effect occurs exactly once across independent systems. Safe design treats retries and uncertain outcomes as normal operating conditions. With stable idempotency keys, transaction-backed deduplication, controlled concurrency, and target-system reconciliation, multiple execution attempts can produce a single verifiable business outcome.
