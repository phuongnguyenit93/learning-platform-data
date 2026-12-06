# Preventing Overlapping or Missed Scheduled Tasks

A scheduled task can run across multiple instances, take longer than its trigger interval, get interrupted mid-flight, or fail to run when the scheduler suffers an outage. If two instances process the same scheduled period simultaneously, the system can send duplicate notifications, generate reports twice, overwrite data, or double-charge customers. If a scheduled run is skipped without detection, data becomes stale, reconciliations go missing, or business SLAs are breached.

Preventing overlap and detecting missed runs are related yet distinct requirements. **Concurrency control** determines which instance is permitted to process a task at a given time. **Missed-run detection** identifies expected runs that failed to start or finish on time, then decides whether to catch up, coalesce, skip, or escalate for human handling.

In an Operational Readiness Review (ORR), teams must demonstrate that schedules have clear identities, policies for concurrent triggers, cross-instance coordination mechanisms, recovery after restarts or disconnects, and signals detecting delayed or missed runs. Mechanisms must protect data with idempotency, checkpoints, and audits; using a distributed lock alone does not guarantee a task will never execute twice.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, scheduled tasks are part of operational capability. This lesson focuses on designing schedulers and workers to prevent overlapping runs, avoid missed periods, run bounded retries and catch-ups, and provide evidence of job health in production.

## 1. Distinguishing scheduler, trigger, job, and execution

Use consistent terminology:

- **Schedule:** rule defining when or how often a job should run, such as every 15 minutes or at 02:00 local time.
- **Scheduler:** component that evaluates schedules and emits signals to launch work.
- **Trigger:** event requesting a run to start, arriving from cron, a timer, API, queue, or manual action.
- **Job:** task definition including logic, parameters, timeout, concurrency policy, and owner.
- **Execution/run:** a specific execution instance of a job, bound to a run ID and scheduled time.
- **Worker:** process claiming and executing an execution.
- **Lease/lock:** time-bounded ownership coordinating execution across instances.
- **Misfire:** a scheduled run not triggered by the scheduler on time or within its permitted window.

One job may have multiple concurrent executions if designed for it—for instance, processing independent partitions. Conversely, a balance reconciliation job may require strictly one active execution at a time.

Never equate how many times a scheduler emitted triggers with how many times business work completed. Triggers can be re-emitted; workers can die after applying side effects before recording completion; schedulers can restart and re-emit a period.

## 2. Identifying overlap and missed-run risks

### Overlap

Overlap occurs when two or more executions for the same work scope run concurrently outside policy. Common causes:

- Multiple application replicas registering the same cron.
- Scheduler firing a new trigger while the prior run has not finished.
- Two nodes receiving the same message due to visibility timeouts or consumer rebalances.
- Lock expiring while an older worker is still running.
- Retries firing before confirming whether the prior execution stopped.
- An operator triggering a manual run alongside the automatic schedule.
- Two deployed versions of a job running concurrently during a rolling update.

### Missed runs

A scheduled period can be missed or fail to complete due to:

- Scheduler downtime at trigger time.
- Node restarts or container evictions.
- Queue failing to accept messages or messages expiring.
- Incorrect timezone or daylight saving time configuration.
- Job disabled without monitoring.
- Exhausted worker capacity causing backlog past the execution window.
- Continuous job errors exhausting retries or moving to a dead-letter queue.
- Distributed lock held indefinitely or failing acquisition.
- Run falsely marked succeeded despite incomplete business work.

### Impact

| Task type | What overlap can cause | What a missed run can cause |
|---|---|---|
| Invoice calculation | Duplicate invoices or ledger entries | Delayed invoice issuance |
| Data sync | Newer state overwritten with older data | Systems drift out of sync |
| Notifications | Multiple sends to the same recipient | Missed committed notifications |
| Cleanup/retention | Deleting active data accidentally | Expired data left behind |
| Reconciliation | Locking/reading same datasets with inconsistent results | Delayed discrepancy detection |
| Periodic reporting | Multiple report versions or overwrites | Reports missing when needed |
| Payment settlement | Repeated settlement requests | Delayed recording or settlement |

Assess risk by business impact, not solely by scheduler technical status.

## 3. Defining a concurrency policy per job

No single concurrency policy suits all jobs. Each job must explicitly declare whether concurrent runs are allowed and what scope defines "the same work."

Common policies:

| Policy | Behavior when a new trigger arrives while an old run executes | Suitable when |
|---|---|---|
| Allow | Permits new execution to run in parallel | Independent partitions where each run owns distinct data scope |
| Forbid/Skip | Skips or defers new trigger until current execution completes | Global jobs that must never overlap |
| Queue | Enqueues new trigger to run afterward | Every period must be processed sequentially |
| Replace/Cancel previous | Requests cancellation of old execution and launches new one | Newer calculations supersede old results and cancellation is safe |
| Coalesce | Merges multiple backed-up periods into one representative run | Job only needs current state or an aggregated time range |

Exact names and semantics depend on the scheduler. Verify actual behavior when jobs run long, workers disconnect, or cancellations fail.

### Policy selection examples

- Daily summary report: usually should not have two runs for the same day writing to the same output.
- Per-tenant sync: can run concurrently across tenants, but only one execution per tenant and sync period.
- Campaign email blasts: can batch concurrently if idempotency keys cover recipient and campaign.
- Search index rebuild: a new execution can replace an old one if index publishing is atomic and worker cancellation is safe.
- Data cleanup: avoid two jobs deleting the same partition or purging newly created data.

Record policies in a job registry or managed configuration. Never leave concurrency behavior implicit in developer tribal knowledge.

## 4. Lock scope: global, per-job, or per-partition

Overly broad locks throttle throughput; overly narrow locks fail to prevent conflicting executions.

Common scopes:

- **Global lock:** only one execution runs across the entire system. Use for truly global operations.
- **Per-job lock:** each job allows at most one active execution.
- **Per-schedule-period lock:** each schedule period runs once, while different periods may run concurrently if safe.
- **Per-tenant lock:** one tenant runs at most one execution; other tenants proceed independently.
- **Per-partition lock:** only one worker handles a specific partition.
- **Per-resource lock:** locked by business entity such as account, invoice batch, or customer group.

For instance, a job syncing 10,000 tenants can lock per tenant instead of globally, raising throughput while preventing two workers from updating the same tenant concurrently.

### Designing lock keys

Lock keys must be stable, unique, and reflect the conflict scope:

~~~text
job:daily-ledger-close:2026-12-01
job:tenant-sync:tenant-482
job:invoice-export:2026-12-01:region-apac
job:cleanup:partition-2026-12
~~~

Do not use mutable display names as lock keys when stable service/job IDs exist. Normalize casing, encoding, and separators so two instances never derive different lock keys for the same scope.

## 5. Why in-memory mutexes fail across multiple instances

Mutexes, synchronized blocks, or in-memory booleans only coordinate threads within one process. With three replicas, each replica holds its own mutex; all three can read local state as idle and launch concurrent executions.

Local mutexes remain useful to prevent two threads inside one instance from handling the same work. Across multiple processes, containers, nodes, or regions, use shared coordination mechanisms such as:

- Database rows or advisory locks.
- Distributed lock services.
- Durable queues with message-claiming semantics.
- Leader election paired with stale-writer protection.
- Atomic claims on a job execution table.

Never assume a scheduler runs as a single instance in production—deployments, autoscaling, or failovers can introduce multiple replicas later.

## 6. Distributed locks and leases

Distributed locks allow multiple instances to contend for resource ownership while granting ownership to at most one at a time per the lock system's semantics.

A lease is time-bounded ownership. Workers must renew leases while active. If a worker disconnects or dies, the lease expires so another worker can take over.

A lease record may contain:

| Field | Purpose |
|---|---|
| lock_key | Scoped work being locked |
| owner_id | Identifier of holding instance or execution |
| lease_until | Expiration timestamp per authoritative clock |
| fencing_token | Monotonically increasing generation number per grant |
| acquired_at | Acquisition timestamp |
| heartbeat_at | Most recent renewal timestamp |

### Acquire and release flow

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Shared lock store
    participant B as Worker B
    A->>L: Acquire lock key K
    L-->>A: Granted, lease + token 41
    B->>L: Acquire lock key K
    L-->>B: Denied / wait
    A->>L: Renew lease
    L-->>A: Renewed
    A->>L: Release with owner and token 41
    L-->>A: Released
    B->>L: Acquire lock key K
    L-->>B: Granted, lease + token 42
~~~

Releases must verify the current owner/token. Never delete locks by lock key alone, as an older worker waking up after its lease passed to a new worker could accidentally delete the new owner's lock.

### Lease duration and heartbeats

- Too short a lease causes healthy workers to lose ownership during slow runs or brief network hiccups.
- Too long a lease delays recovery after worker crashes.
- Too frequent heartbeats overload the lock store.
- Too sparse heartbeats raise the odds of lease expiration before the worker notices.
- Failed renewals must force the worker to stop initiating new side effects and transition safely.

Choose durations based on processing times, network latency, runtime pauses, and lock store behavior. Lease durations can span multiple heartbeat intervals, but test real failure modes.

## 7. Race conditions when leases expire

A TTL-based distributed lock does not automatically stop an older worker. For example:

1. Worker A acquires a lease.
2. A pauses long due to garbage collection or network loss.
3. A's lease expires.
4. Worker B acquires a fresh lease and begins processing.
5. A resumes and keeps writing data.

Both A and B can write simultaneously even though the lock store only granted one active lease at a time. This is why fencing tokens or equivalent protections are required at the write target.

### Fencing tokens

A fencing token is a monotonically increasing number issued on every new ownership grant. Storage or downstream systems reject writes carrying a token older than the highest accepted token.

Example:

- Worker A receives token 41.
- Lease expires; Worker B receives token 42.
- Storage accepts token 42.
- When A sends a write with token 41, storage rejects it as stale.

Fencing works only if the system receiving side effects enforces the token or version. Generating tokens inside the application without passing and checking them at the protected resource does not stop stale writers.

### When fencing tokens cannot be used

If downstream APIs do not support fencing, combine defenses:

- Stable idempotency keys.
- Conditional writes or optimistic concurrency.
- Database transactions and unique constraints.
- Lease verification immediately before irreversible actions.
- Restricting writes through an intermediary service that validates generation.
- Append-only designs paired with reconciliation.

Never claim a TTL lock ensures exactly-once execution when downstream lacks stale-execution protection.

## 8. Using a database for atomic execution claims

A common implementation stores execution states in a database and uses transactions to claim runs. Workers race on the same row; the database guarantees only one transitions the status from `pending` to `running`.

An execution table can contain:

| Field | Meaning |
|---|---|
| job_id | Job identifier |
| scheduled_for | Expected schedule period |
| partition_key | Data scope if partitioned |
| run_id | Unique execution ID |
| status | `pending`, `running`, `succeeded`, `failed`, `skipped`, `expired` |
| owner_id | Claiming worker |
| attempt | Attempt count |
| lease_until | Claim or lease expiration |
| heartbeat_at | Last progress update |
| started_at / finished_at | Start and finish timestamps |
| last_error | Sanitized error details |

Enforce a unique constraint on the business key of a run, such as:

~~~sql
CREATE UNIQUE INDEX uq_job_period_partition
ON job_execution (job_id, scheduled_for, partition_key);
~~~

For unpartitioned jobs, use a canonical sentinel such as an empty string. Account for database `NULL` semantics since some engines allow multiple `NULL`s in unique indexes.

### Atomic claim

Conceptual pattern:

~~~sql
BEGIN;

SELECT run_id
FROM job_execution
WHERE status = 'pending'
  AND scheduled_for <= CURRENT_TIMESTAMP
ORDER BY scheduled_for
LIMIT 1
FOR UPDATE SKIP LOCKED;

UPDATE job_execution
SET status = 'running',
    owner_id = :worker_id,
    started_at = CURRENT_TIMESTAMP,
    heartbeat_at = CURRENT_TIMESTAMP,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    attempt = attempt + 1
WHERE run_id = :claimed_run_id
  AND status = 'pending';

COMMIT;
~~~

This uses PostgreSQL-like syntax rather than portable SQL. In production code, `SELECT` and `UPDATE` must share one transaction; verify the `UPDATE` affects exactly one row; if none, the worker must not run. Verify isolation level, row lock, clock, and timeout semantics on your specific database.

Never hold a database transaction open across an entire long-running job. Claim inside a short transaction, then track progress via leases/heartbeats or execution states.

## 9. Durable queues and competing consumers

Another option places each execution into a durable queue. Multiple workers poll the queue, with messages delivered under the broker's visibility/acknowledgement rules.

Typical flow:

1. Scheduler emits a message with job ID, scheduled time, and idempotency key.
2. Broker durably persists the message.
3. Worker receives the message with a visibility timeout or lease.
4. Worker executes the job.
5. After committing outcomes, worker acknowledges the message.
6. If the worker crashes or fails to acknowledge, the broker redelivers the message.

Redelivery is standard behavior in many queue systems, making idempotent consumers mandatory. Never assume single delivery.

### Visibility timeouts

Too short a visibility timeout triggers redelivery while the first worker is still running. Too long a timeout delays recovery after worker crashes.

For long jobs:

- Extend visibility timeouts or send heartbeats per broker mechanics.
- Pick a grounded initial timeout.
- Stop or halt side effects if the worker cannot renew.
- Acknowledge only after outcomes are durable.
- Use idempotency keys to handle redeliveries safely.

If the broker provides dead-lettering, monitor DLQ counts and message ages. A message landing in a DLQ does not mean the job completed—it represents work needing triage or controlled replay.

## 10. Idempotency to survive duplicate triggers and retries

Idempotency ensures re-executing the same request creates no unintended extra business impact. This defense is essential because schedulers, queues, and workers can all re-emit work.

An idempotency key for scheduled runs can be built from:

~~~text
job_id + scheduled_for + partition_key + operation_version
~~~

Example:

~~~text
daily-invoice:2026-12-01T02:00:00Z:region-apac:v2
~~~

On duplicate triggers, check whether the key already ran. If a successful result exists, return it or skip duplicate side effects. If an execution is active, follow the concurrency policy.

### Where to enforce idempotency

- Unique constraints on execution keys.
- Ledger tables recording applied business actions.
- Downstream APIs accepting idempotency keys and storing responses.
- Versioned upserts or conditional updates.
- Outboxes carrying unique event IDs.
- Consumer inbox/deduplication tables.

### Limitations

Idempotency must cover actual side effects. If a worker calls a payment provider and crashes before saving results, retries must pass the identical idempotency key or reconcile provider state before calling again. Marking an execution idempotent in a local database alone does not protect external APIs.

End-to-end exactly-once across independent systems cannot simply be assumed. Typically systems combine at-least-once delivery with idempotent effects, or coordinate transactions/ledgers and reconciliation to achieve effectively-once business outcomes.

## 11. Distinguishing at-most-once, at-least-once, and effectively-once

| Semantics | Meaning | Risk |
|---|---|---|
| At-most-once | Never redelivered or retried after one attempt | Work lost if worker crashes mid-run |
| At-least-once | Retried/redelivered until confirmed | Duplicate runs possible; requires idempotency |
| Effectively-once | May deliver multiple times, but side effects are guarded to apply once | Requires keys, ledgers, transactions, and reconciliation |

Exactly-once typically applies only inside specific transaction or broker scopes. Document guarantees at every boundary across databases, queues, and external providers instead of broadly claiming a job runs "exactly once."

## 12. Detecting misfires and missed runs

Schedulers must record expected scheduled periods, not just when workers happened to start. Comparing expected schedules against created executions reveals missed runs.

A job registry can store:

- Schedule ID and schedule revision.
- Scheduled timestamp in UTC.
- Original timezone if scheduled in local time.
- Corresponding execution ID.
- Status and start/finish timestamps.
- Skip or misfire reason.
- Watermark of the last completed period.
- Approver or policy governing catch-up runs.

### Calculating expected runs

Suppose a job runs every 15 minutes. Expected runs are:

~~~text
10:00, 10:15, 10:30, 10:45, 11:00, ...
~~~

If the last successful execution was 10:00 and it is now 11:05, determine whether 10:15 through 11:00 are missing or waiting in the queue. Never look solely at `last_started_at`, as a job may have started without finishing.

### Watermarks

A watermark marks how far data or job periods have been confirmed processed. For data syncs, it may be the latest committed timestamp or sequence; for reports, the latest completed business date.

Update watermarks only after corresponding outcomes are durably committed and verified. Advancing watermarks prior to side effects risks skipping unprocessed data if a worker crashes.

## 13. Catch-up, skip, and coalesce policies

When a scheduler recovers after an outage, multiple missed periods may await. Define explicit recovery behavior:

| Policy | Behavior | Suitable when |
|---|---|---|
| Catch-up all | Creates executions for each missed period | Every period carries distinct business meaning and must run |
| Skip missed | Marks overdue periods skipped | Old periods lost value or have freshness limits |
| Coalesce | Merges multiple periods into one execution | Job can process a combined time range or latest state |
| Latest only | Processes only the most recent period | Historical results are unneeded, though missed windows are logged |
| Manual recovery | Requires owner decision before running | High-risk backfills or reconciliation required |

### Examples

- Per-minute metric snapshots can coalesce into the current period.
- Daily invoice generation usually must not skip missed days.
- Cache cleanup may need just one run after an outage to reach desired current state.
- Daily interest accrual may need sequential catch-up per period and business rule.

Never auto-catch-up infinitely. Large backlogs create load spikes that starve live production traffic and overload dependencies. Enforce rate limits, batch sizes, concurrency caps, and priorities.

## 14. Handling timezones and daylight saving time

Local-time schedules encounter 23-hour or 25-hour days during DST transitions. Local times like `02:30` may vanish or occur twice in certain zones.

Rules must specify:

- Whether schedules run on UTC or a specific IANA timezone.
- When a local time does not exist, whether to shift to the next valid time or skip.
- When a local time occurs twice, whether to run once or twice.
- Effective time when a service changes timezones.
- Storing scheduled timestamps in UTC to distinguish executions.
- Displaying both local time and UTC in reports for investigation.

Avoid relying on host default timezones. Containers or nodes may default to UTC while business requires `Asia/Ho_Chi_Minh` or another zone. Store explicit IANA timezones in job definitions and test DST transition dates where applicable.

## 15. Fixed rate vs. fixed delay schedules

Two scheduling modes behave differently:

- **Fixed rate:** schedules at regular timestamps (e.g., 10:00, 10:05, 10:10) regardless of when prior runs finish.
- **Fixed delay:** waits a fixed interval after the previous run finishes before starting the next.

Example with a 7-minute job and 5-minute cadence:

| Mode | Behavior |
|---|---|
| Fixed rate | The 10:00 run is still executing when 10:05 arrives |
| Fixed delay | If 10:00 finishes at 10:07, the next run starts after the delay from 10:07 |

To prevent overlap, choose fixed delay or configure concurrency policies. Note that fixed delay drifts away from fixed business wall-clock times. For jobs anchored to fixed clock hours, use fixed rate paired with skip/queue/coalesce policies.

## 16. Leader election and scheduler HA

Some architectures want only one scheduler emitting triggers for a job set. Leader election picks one active instance at a time via coordination.

The leader can:

- Compute due schedule periods.
- Create execution records or enqueue triggers.
- Monitor schedules and detect misfires.
- Hand off leadership on instance failures.

However, leader election does not replace worker-side idempotency and concurrency control. An old leader may keep acting across a network partition without fencing, and two temporary leaders can dual-fire triggers under weak coordination or mishandled timeouts.

Safe design:

- Use an election store with strong consistency.
- Enforce bounded leases and heartbeats.
- Increment generation/fencing tokens on leadership changes.
- Validate tokens at workers or execution stores before accepting triggers.
- Assign unique execution keys to triggers.
- Ensure schedulers can replay after failover without duplicate side effects.

Alternatively, all scheduler replicas write execution records using unique keys; the database admits only one record per period, eliminating single-leader requirements when designed properly.

## 17. Job state machines and valid transitions

Job executions need a state machine to prevent arbitrary completions or retries.

Reference states:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running: claim
    Pending --> Skipped: policy skip
    Running --> Succeeded: commit + verify
    Running --> RetryWait: retryable failure
    RetryWait --> Pending: retry due
    Running --> Failed: permanent failure
    Running --> Expired: lease expired
    Expired --> Pending: safe reclaim
    Expired --> ManualReview: outcome unknown
    Failed --> Pending: approved replay
    ManualReview --> Pending: reconcile and retry
    Succeeded --> [*]
    Skipped --> [*]
~~~

Production state machines may add `CancelRequested`, `Cancelled`, `DeadLetter`, or `Compensating`. Every transition needs explicit guards and actors.

### Transition rules

- `Pending` to `Running` happens strictly via atomic claim.
- `Running` to `Succeeded` occurs only after outcomes commit and verify.
- `RetryWait` applies strictly to classified retryable errors.
- `Failed` covers permanent errors or exhausted retry policies.
- `Expired` requires verifying the old worker lost authority before reclaiming.
- `ManualReview` captures unknown side-effect outcomes.
- `Succeeded` must never revert to `Pending` merely from duplicate scheduler triggers.

Never delete completed execution records just to re-run a period. Preserve history and issue a new run ID only for approved replays.

## 18. Timeouts, retries, backoff, and jitter

Retries smooth transient faults, yet fast or unbounded retries overload dependencies.

Policies must define:

- Execution timeouts.
- Maximum retry counts.
- Retryable vs. terminal error lists.
- Increasing backoff.
- Jitter to prevent synchronized retries.
- Total retry window and business deadline.
- Dead-lettering or manual review upon exhaustion.

Example exponential backoff with jitter:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Cap delays and total retry time against deadlines. Never treat config errors, invalid inputs, or permission failures as transient network errors.

Before retrying, verify whether the prior execution could have committed side effects. For unknown outcomes, query status using idempotency keys or provider references before resending.

## 19. Job cancellation and graceful shutdown

During deployments or scale-downs, workers receive shutdown signals mid-run.

Graceful shutdown procedure:

1. Stop claiming new executions.
2. Mark the worker as draining.
3. Give active runs a window to finish if within deadlines.
4. Renew leases/visibility timeouts while work genuinely proceeds.
5. If unable to finish, checkpoint progress and stop at a safe boundary.
6. Release leases only when sure no side effects remain in flight.
7. If force-killed abruptly, let lease expiration and recovery flows reclaim the execution.

Cancellation does not mean work stopped instantly. Threads may ignore interrupts, external requests may stay in flight, or transactions may have committed. Use explicit `CancelRequested` states and verify outcomes before another worker re-runs work.

## 20. Long jobs: checkpointing and resume

Multi-hour jobs must not rely solely on `running`/`succeeded` states. They require checkpoints to resume after worker crashes.

Checkpoints can record:

- Last committed partition or batch.
- Processed cursor/offset.
- Succeeded and failed record counts.
- Input watermark.
- Data version or snapshot ID.
- Execution attempt and owner.
- Heartbeat timestamp.

When resuming:

1. Identify the last durably committed checkpoint.
2. Check side effects of any in-flight batch.
3. Use idempotency keys to handle uncertain batches safely.
4. Resume from the verified point.
5. Reconcile record totals and final invariants.

Never advance checkpoints before batch outcomes are durable. Advancing checkpoints ahead of data risks skipping unprocessed work on restarts.

## 21. Backpressure and catch-up limits

After an outage, many periods become due simultaneously. Firing all triggers at once can overload workers and dependencies.

Controls:

- Cap concurrent executions per job and system-wide.
- Enforce queue capacities and admission control.
- Rate-limit per dependency or tenant.
- Prioritize jobs by deadline and business impact.
- Coalesce mergeable periods.
- Split catch-ups into batches.
- Monitor queue age and drain times.
- Pause non-critical jobs during overloaded recovery.

Backpressure requires explicit rules when queues fill: reject, persist overflow, pause schedulers, or route to manual review; never drop messages silently.

## 22. Data-dependent tasks and time windows

Periodic jobs typically process data over a time window. Define boundaries cleanly to avoid gaps or double-counting.

Daily report example:

- A `02:00` schedule does not guarantee data stops at `02:00`.
- The business window may be the prior day in a specified timezone.
- Late-arriving data needs watermarks or grace periods.
- Catch-ups must process the exact original data window.
- Execution start time differs from `scheduled_for` and `business_period`.

Store separately:

- `scheduled_for`: intended trigger timestamp.
- `started_at`: actual worker start timestamp.
- `business_period_start/end`: data window processed.
- `completed_at`: completion timestamp.
- `watermark`: confirmed data boundary.

Never recompute business periods using current wall time during retries when the original run targeted a fixed period. Retries must preserve original identity and business scope.

## 23. Avoiding missed runs from schedule or config updates

Updating cron expressions, timezones, holidays, or feature flags can introduce schedule gaps.

Controls:

- Version schedules and store effective timestamps.
- Audit before/after states on schedule edits.
- Compute which expected periods are affected.
- Never overwrite schedules without migrations or change records.
- Test cron expressions around boundary timestamps.
- Alert if jobs stay disabled past expected durations.
- Maintain schedule owners and review dates.

When changing from hourly to daily, decide whether prior hourly periods still require catch-up or should be marked skipped. Changing the cron does not resolve existing backlogs.

## 24. Observing and alerting on schedulers and workers

Dashboards should expose health by job, schedule, partition, and execution:

| Signal | Meaning |
|---|---|
| Last scheduled run | Most recent expected period |
| Last started run | Most recent worker start |
| Last successful run | Most recent verified completion |
| Schedule lag | Delay between scheduled time and actual start |
| Execution duration | Actual runtime |
| Overlap prevented/count | Triggers skipped, queued, or blocked due to concurrency |
| Lock acquisition failures | Inability to acquire locks |
| Lease renewal failures | Risk of losing ownership |
| Expired execution count | Executions whose leases timed out |
| Queue depth/oldest age | Backlog size and oldest item age |
| Retry/failure/DLQ counts | Errors and retries |
| Missed period count | Expected periods lacking outcomes |
| Watermark lag | How far behind data processing sits |
| Duplicate/idempotency hits | Duplicate triggers or side effects detected |

### Alerts need owners and actions

- No successful run within the job's expected window.
- Scheduled period passed its deadline with no execution.
- Execution running past timeout or normal duration.
- Multiple lease renewal failures.
- Persistent lock contention.
- Queue oldest age exceeding SLA.
- Rising DLQs or retries exhausted.
- Stalled watermarks.
- Disabled jobs or unregistered schedules.
- Abnormal overlap/duplicate spikes.

Thresholds must reflect job cadence and business deadlines. Daily jobs must not share the same missed-run threshold as per-minute jobs.

## 25. Runbook for overlapping jobs

When suspecting two executions are processing the same scope:

1. Identify job ID, run IDs, scheduled period, partitions, and worker owners.
2. Inspect execution store, lock owner, leases, and fencing tokens.
3. Pause new triggers if necessary; never delete locks blindly.
4. Check whether the older worker is still alive, paused, or partitioned.
5. Inspect committed batches, transactions, and side effects.
6. Identify which execution holds the valid token/generation.
7. Block stale writers using fencing, conditional writes, or write suspension.
8. Reconcile data for duplicates or overwrites.
9. Retry/replay only after knowing the old execution's exact state.
10. Save audit logs and file follow-ups to fix concurrency policies.

Never kill processes or clear locks based solely on lock age. Workers might still be executing side effects; verify actual owner status first.

## 26. Runbook for missed scheduled runs

1. Identify schedule ID, timezone, schedule version, and expected period.
2. Compare expected runs against execution records and queues.
3. Check scheduler health, worker capacity, queues, locks, and providers.
4. Determine whether the period never started, is queued, failed, or has unknown outcomes.
5. Assess business deadlines and impact of skipping.
6. Choose catch-up, coalesce, skip, or manual recovery per policy.
7. Confirm exact input windows and watermarks for the missed period.
8. Verify idempotency and existing side effects before catching up.
9. Execute within concurrency and rate limits.
10. Verify outputs, update watermarks, and close the missed-run record.

For jobs affecting finances, retention, or potential data loss, obtain data/business owner approval for catch-up plans. Never blindly replay full history before scoping.

## 27. Example: preventing two instances from running an end-of-day report

Suppose Report Generator runs three replicas, each registering a `02:00` schedule for yesterday's revenue report. If each uses local cron, all three can build three reports or overwrite the same object.

Design:

1. Replicas may receive triggers, building an execution key from job ID, business date, and region.
2. Database enforces a unique constraint on that key.
3. Workers claim executions inside a short transaction.
4. Only the winning worker proceeds.
5. The worker writes output to a temporary object path tagged with `run_id`.
6. After validating record counts and checksums, it atomically publishes the manifest or pointer.
7. Execution transitions to `succeeded` only once output and manifest are durable.
8. Duplicate triggers observe the existing record and produce no duplicate outputs.

If a worker crashes after uploading the object but before recording `succeeded`, retries inspect `run_id`, manifests, and checksums to resume or clean temporary objects. Never generate a second report for the same business date without explicit versioning rules.

## 28. Example: catching up a per-tenant data sync job

A sync job runs every 15 minutes across 2,000 tenants. Workers may parallelize across tenants, but must never sync the same tenant twice for the same period.

Design:

- Scheduler generates executions per tenant and scheduled period.
- Lock keys or unique execution keys scope to tenant + period.
- Queues cap total concurrency.
- Each tenant tracks its own watermark.
- Retries preserve the original period and idempotency key.
- Failing tenants route to retry queues or DLQs per policy.
- Monitoring aggregates missed periods and backlog age.
- Catch-ups run in rate-limited batches to protect source APIs.

If a tenant misses three consecutive periods, the system can coalesce them into one sync from the last watermark to the latest timestamp if the source API supports incremental sync. Log merged periods and verify no changes are skipped.

## 29. Testing failure modes

Tests must verify concurrency and missed-run handling during component failures, not merely confirm cron fires on sunny days.

Scenarios:

- Two scheduler instances emitting the same period.
- Two workers racing to claim one execution.
- Worker crash after claim before processing.
- Worker crash after side effects before acknowledgement.
- Lease expiring while an older worker pauses.
- Renewal failure during a network partition.
- Scheduler restart re-emitting periods from an outage.
- Queue redelivering messages due to visibility timeouts.
- Job running longer than its interval.
- Large catch-up backlog after recovery.
- Timezone/DST generating duplicate or nonexistent times.
- Manual operator execution overlapping automatic schedules.
- Rolling update deploying two versions running the same schedule.

For each test, record expected behavior: one execution claimed, duplicate triggers deduplicated, stale writers blocked, missed periods logged, and final data accurate.

You do not need production outages to test these. Use staging or scoped fault injection as long as lock, database, broker, and worker semantics match production.

## 30. Security and scheduler operational permissions

Permissions to run, edit schedules, replay, or skip jobs directly impact production data.

Separation of duties:

- **Schedule owner:** manages purpose, cadence, and business deadlines.
- **Service owner:** accountable for service behavior and impact.
- **Platform/scheduler operator:** operates schedulers, brokers, and lock stores.
- **Job operator:** monitors executions and runs replays per runbook.
- **Data/business approver:** approves catch-ups or data-mutating actions.
- **Auditor/reviewer:** inspects histories and permissions.

Controls:

- Least privilege for create/update/disable/replay actions.
- Prevent broad users from re-running financial jobs.
- Manual runs require actor, reason, and idempotency key.
- Schedule edits require review and auditing.
- Downstream API secrets reside in a secret manager.
- Execution logs exclude tokens and sensitive payloads.
- Lock stores and execution databases enforce backups, access control, and monitoring.
- Temporary privileges revoke after remediation.

## 31. Configuration checklist for a scheduled job

Before production, each job should have a record answering:

| Attribute | Question to answer |
|---|---|
| Job ID | What is the stable identifier? |
| Owner | Which team is responsible? |
| Schedule/timezone | When does it run and in which timezone? |
| Business period | Which data window does each execution process? |
| Deadline/RTO | By when must outputs be ready? |
| Concurrency policy | Allow, forbid, queue, replace, or coalesce? |
| Lock scope | Global, job, period, tenant, or partition? |
| Lock/lease | What are TTL, heartbeat, fencing, and release rules? |
| Idempotency | Which keys protect triggers and side effects? |
| Retry | Which errors retry, how many times, and with what backoff? |
| Misfire | Catch-up, skip, coalesce, or manual? |
| Timeout | What is the maximum execution runtime? |
| Checkpoint | Where do long jobs resume? |
| Queue/backpressure | How are concurrency and backlogs bounded? |
| Observability | Where are last success, lag, overlaps, and missed periods tracked? |
| Runbook | Who responds, what are stop conditions, and what is the escalation path? |
| Audit | Where are trigger, claim, replay, and state histories kept? |

## 32. Evidence required in ORR

Readiness packages for scheduled tasks should contain:

| Artifact | What to prove |
|---|---|
| Job inventory | Job IDs, owners, criticality, cadences, and business deadlines |
| Schedule definitions | Cron/rules, timezones, schedule versions, and effective timestamps |
| Concurrency policies | Behavior when triggers arrive while runs remain active |
| Lock/lease designs | Lock keys, TTLs, heartbeats, releases, and failure handling |
| Fencing/idempotency designs | Protections against stale writers and duplicate side effects |
| Execution state models | States, transitions, retries, and reclaims |
| Queue configurations | Durability, visibility timeouts, acknowledgements, and DLQs |
| Misfire policies | Catch-up/skip/coalesce/manual recovery and backlog bounds |
| Data checkpoints/watermarks | Resume points and proof of processed data |
| Access/RACI | Who edits schedules, replays, approves, and operates |
| Runbooks | Overlap, missed run, lock expiry, retry storms, and recovery |
| Monitoring/alerts | Last success, lag, queue age, lease failures, and DLQs |
| Test evidence | Duplicate triggers, worker crashes, partitions, and scheduler restarts |
| Audit trails | Who edited schedules, ran manually, replayed, or skipped |
| Risk register | Guarantee limits, dependencies, and risk owners |

A screenshot showing a scheduler job as "enabled" is insufficient to prove jobs run reliably without overlapping. Provide evidence from execution stores, workers, downstream results, and missed-run alerts.

## 33. Readiness checklist

| Question | Acceptable condition |
|---|---|
| Does the job have a stable ID and owner? | Inventory, owner, and support contacts exist |
| Are timezone and business period unambiguous? | Schedule version and UTC timestamps exist |
| Is an overlap policy chosen? | Per-job policy matches conflict scope |
| Do multiple instances coordinate? | Atomic claims, distributed coordination, or durable queues exist |
| Can expired leases allow stale writers? | Fencing/conditional writes or equivalent defenses exist |
| Do duplicate triggers repeat side effects? | Idempotency keys and ledgers/unique constraints protect them |
| Can jobs recover from mid-run crashes? | Checkpoints, lease recovery, and execution states exist |
| Are misfires detected? | Expected-run registry, last success, and watermarks exist |
| Is the catch-up policy explicit? | Catch-up/skip/coalesce/manual and backlog caps exist |
| Are retries controlled? | Timeouts, retryable classification, backoff, and jitter exist |
| Are queues durable with DLQs? | ACKs, redeliveries, age monitoring, and replay policies exist |
| Do long jobs resume safely? | Post-commit checkpoints and verification of uncertain batches |
| Are schedule changes audited? | Owners, reviews, versions, and effective times recorded |
| Do alerts reach the right owners? | Runbooks and escalations exist for missed runs/overlaps |
| Have failure modes been tested? | Evidence covers worker crashes, lease expiries, and scheduler failovers |

If teams cannot prove scheduled periods are recorded, claimed per concurrency policy, recoverable after worker failures, and alerted when overdue, the job lacks sufficient readiness evidence for production.

## 34. Common mistakes

**Registering cron across all replicas without coordination.** Every instance runs the same period. Use leader schedulers, atomic claims, or durable queues with idempotency.

**Using only in-memory mutexes.** Mutexes do not span containers or nodes. Use shared coordination across instances.

**Assuming TTL locks guarantee old workers stopped.** Old workers can wake after lease expiry. Enforce fencing tokens or conditional writes at target resources.

**Releasing locks by lock key alone.** Old workers can accidentally delete new workers' locks. Verify owner and token on release.

**Acknowledging messages before durable outcomes.** Worker crashes after ACK lose work. Commit results before acking per transaction boundaries.

**Retrying every error.** Permanent errors and unknown outcomes can create duplicate side effects. Classify errors, apply backoff, and reconcile.

**Assuming end-to-end exactly-once across systems.** Databases, queues, and providers have independent transaction boundaries. Design effectively-once via idempotency and reconciliation.

**Failing to store expected schedules.** `last_started_at` alone cannot detect skipped periods. Persist `scheduled_for`, executions, and watermarks.

**Catching up the entire backlog at once.** Triggers post-outage overloads. Cap concurrency, rate, and prioritize by deadline.

**Using host local time.** Replicas can vary in timezones or DST behavior. Declare explicit timezones and persist UTC timestamps.

**Marking succeeded before verifying outputs.** Schedulers assume success despite incomplete side effects. Update status only after commits and validation.

**Allowing unaudited manual replays.** Operators risk duplicating work or running wrong periods. Require actors, reasons, approvals, and idempotency keys.

## 35. Completion criteria for preventing overlapping or missed tasks

This readiness check is complete when:

- Every scheduled job has an ID, owner, timezone, business period, deadline, and concurrency policy.
- Lock scopes align properly with job, period, tenant, or partition.
- Multiple scheduler/worker instances coordinate with atomic execution claims.
- Leases, heartbeats, releases, and stale-worker handling are defined, with fencing or conditional-write protection where needed.
- Duplicate triggers, redeliveries, and retries are guarded by idempotency at side-effect targets.
- Executions track state machines, attempts, owners, timeouts, checkpoints, and audits.
- Misfires are detected via expected schedules, execution records, and watermarks.
- Catch-up, skip, coalesce, or manual recovery policies define backlog caps and approvals.
- Queues, retries, backoff, jitter, DLQs, and graceful shutdowns are configured.
- Timezone schedules and boundary dates are tested.
- Dashboards and alerts detect overlaps, lock/lease failures, missed periods, queue lag, execution timeouts, and watermark stalls.
- Runbooks guide overlap, missed-run, stale-worker, and replay investigations.
- Failure-mode tests confirm final data accuracy across scheduler restarts, worker crashes, and lease expiries.
- ORR records retain configs, test evidence, owners, and residual risks.

Only when teams prove each period is uniquely identified, only valid executions process it, duplicate impacts are guarded, and missed periods are detected and recovered per policy can scheduled tasks operate reliably in production.
