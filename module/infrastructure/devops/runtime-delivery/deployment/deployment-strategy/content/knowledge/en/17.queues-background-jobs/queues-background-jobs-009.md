# Handling Long-Running Tasks and Checkpoints When Old Versions Must Retire

Background workers often execute jobs outlasting a single Pod's lifecycle: large report exports, video transcoding, data syncs, batch notifications, analytics computations, or multi-step workflows. When releasing a new version, Kubernetes or cloud platforms may terminate old workers mid-task. Abrupt termination can force jobs to restart from scratch, duplicate work, or lose unsaved progress.

Safe worker releases require **graceful shutdown, draining, durable checkpoints, and cross-version resumability**. Workers must stop taking new work, finish a safe unit within allowed time, persist progress at a consistent boundary, and let queues reassign unfinished tasks. New versions must understand checkpoints and messages created by old versions.

## Learning objectives

After this lesson, learners can:

1. Explain why long-running tasks need checkpoints and graceful shutdown upon worker retirement.
2. Distinguish draining, pausing consumption, ack, nack/release, leases, and visibility timeouts.
3. Design durable, idempotent checkpoints resumable by new worker versions.
4. Prevent lost progress or duplicate side effects if workers crash between steps.
5. Configure Kubernetes to allow workers time to stop intake and exit cleanly.
6. Select worker release strategies across Rolling Update, Blue-Green, Canary, or Recreate.
7. Build runbooks, telemetry, and tests for mid-task worker terminations.

## 1. The challenge when retiring old workers

### 1.1. Long tasks differ from short requests

An HTTP request has short deadlines and clients can retry timeouts. A background job can run for minutes or hours across multiple steps and side effects. For example, a report export job might:

1. Capture a snapshot watermark of source data.
2. Read and aggregate 10 million rows.
3. Write multiple temporary output files.
4. Merge files, compute checksums, and upload objects.
5. Update report status.
6. Notify the requester.

If a Pod terminates after step 4 before persisting completion status, the new worker must know how far progress reached, which files exist, what data was written, and which steps are safe to rerun. Storing merely `RUNNING` gives insufficient context for safe resumption.

### 1.2. What can happen when a Pod stops

- Worker receives SIGTERM without handling it, getting killed via SIGKILL when the grace period expires.
- Queue delivered a message without ack yet; message redelivers after visibility timeout.
- Worker wrote results without acking; message redelivers and creates duplicate outputs.
- Worker acked before saving a checkpoint; progress vanishes if the Pod dies immediately after ack.
- Worker's lease expires while it continues writing; a new worker picks up the same task and both run concurrently.
- New version cannot parse checkpoints or payloads created by the old version.
- Task is mid-way through irreversible side effects like payments, emails, or webhooks.

### 1.3. Design goals

A worker can terminate at any moment while the system preserves these properties:

- **Zero lost work:** unfinished tasks are safely redelivered by queues or recovered by schedulers.
- **Zero duplicate impact:** reruns never duplicate transactions or unintended side effects.
- **Resumability:** new workers read checkpoints and continue from valid boundaries.
- **Bounded shutdown time:** workers react to SIGTERM and exit within `terminationGracePeriodSeconds` or equivalent deadlines.
- **Observability:** visibility into current step, latest checkpoint, lease validity, and retry counts.

## 2. Draining workers before retirement

### 2.1. What is draining?

Draining transitions a worker to stop accepting new work and handle active tasks per policy. Draining does not mean deleting Pods immediately or acking all messages. The goal is creating a crisp boundary between:

- Unclaimed tasks: queues keep them and dispatch to other workers.
- In-flight tasks: workers finish a safe unit or persist checkpoints, then yield ownership.
- Completed tasks: results commit before messages are acked.

### 2.2. Graceful shutdown sequence

Reference sequence:

1. Receive stop signal or drain command.
2. Mark worker unavailable for new work.
3. Stop polling/fetching new messages and stop scheduler emissions.
4. Keep renewing leases for active tasks while still holding ownership.
5. Reach the next safe boundary: finish current chunk, commit results, and checkpoint.
6. If the task finished, persist completion status then ack the message.
7. If still incomplete, save checkpoint and release/nack the message per broker semantics; if release is unsupported, let visibility timeout expire as designed.
8. Stop heartbeats/lease renewals after yielding ownership.
9. Close connections, flush telemetry, and exit before the deadline.

For tasks lacking checkpoints or mid-run stopping points, finish within remaining time or let brokers redeliver after lease expiration. Never ack unfinished tasks merely to exit faster.

```mermaid
flowchart TD
    A[Receive SIGTERM or drain command] --> B[Mark NotReady]
    B --> C[Stop polling and taking new tasks]
    C --> D[Complete current safe chunk]
    D --> E[Persist output and durable checkpoint]
    E --> F{Task completed?}
    F -- Yes --> G[Record COMPLETED then ACK]
    F -- No --> H[Release/NACK or await visibility timeout]
    G --> I[Yield lease, close connections]
    H --> I
    I --> J[Exit before shutdown deadline]
```

### 2.3. Readiness does not stop queue consumers

Kubernetes readiness probes primarily control whether a Pod counts as a ready endpoint behind a Service. Queue consumers normally connect straight to brokers rather than receiving messages through a Kubernetes Service. Marking a Pod NotReady does not stop a consumer from polling a queue.

Applications need explicit drain mechanisms: internal flags, admin endpoints, signal handlers, or consumer APIs to pause fetching. Readiness can update concurrently to stop other components from sending HTTP requests to the Pod, while consumers are controlled directly.

### 2.4. SIGTERM, `preStop`, and grace periods

When Kubernetes terminates a Pod, the `preStop` lifecycle hook runs before SIGTERM reaches containers. Hook execution counts toward `terminationGracePeriodSeconds`. Applications must handle SIGTERM to stop intake, checkpoint, and exit; once grace periods expire, containers face SIGKILL.

Never set `preStop` to a blind long sleep hoping workers drain automatically. Hooks should invoke meaningful drain commands, or applications should handle signals directly. Grace periods must cover checkpoint cycles and resource cleanup without stretching unboundedly into release schedules.

### 2.5. Sizing drain time

Required drain duration depends on:

- Maximum processing time of a single chunk.
- Time to commit results and checkpoints.
- Time to flush logs/traces and close connections.
- Readiness propagation and broker lease timings.
- Remaining margin before forced Pod termination.

If a chunk runs 20 minutes while the grace period is 30 seconds, workers need intermediate checkpoints inside chunks or smaller task units. Do not configure grace periods longer than platform shutdown limits or release SLAs allow.

## 3. Queue delivery, acks, leases, and visibility timeouts

### 3.1. Unacked messages can be redelivered

Many queues use at-least-once delivery. Brokers keep unacked messages and redeliver when consumers disconnect, leases expire, or visibility timeouts lapse. Workers must assume messages can run multiple times.

Common concepts:

- **Ack:** confirms message completion per broker semantics.
- **Nack/reject:** refuses a message; depending on broker, requeues or dead-letters.
- **Release:** returns a message or ownership for redelivery.
- **Visibility timeout:** period during which a received message stays hidden from other consumers.
- **Lease:** time-bounded execution ownership requiring periodic renewal while working.
- **Heartbeat:** periodic signal telling brokers/coordinators a worker remains alive.

APIs and behaviors differ across SQS, RabbitMQ, Kafka, Azure Service Bus, and others. Kafka manages offsets/partitions rather than per-message visibility timeouts. Apply the exact semantics of your broker.

### 3.2. Extending visibility timeouts or leases

If tasks outlast visibility timeouts, brokers may redeliver messages while old workers keep running. Workers must renew visibility/leases periodically and halt processing if renewal fails or ownership is lost.

Lease renewal does not replace fencing tokens. A worker can freeze due to GC or network stalls, lose its lease, let a new worker take over, then wake up and keep writing. Monotonic fencing tokens issued per lease grant let storage reject stale workers.

### 3.3. Ordering checkpoints and acks

Dangerous order:

```text
ACK message
save checkpoint
```

If the worker dies after ACK before saving the checkpoint, the broker discards the message while progress is lost.

Safer order:

```text
commit output + checkpoint durably
ACK message (if task completed)
```

If the worker dies after commit before ACK, the broker redelivers; the new worker reads the checkpoint or completion state and skips repeating side effects. This requires idempotency and durable checkpoints.

For unfinished tasks, never ack the full message unless the broker explicitly tracks partial progress. Persist checkpoints durably, then release/nack or let leases expire; upon redelivery, workers load checkpoints to resume.

### 3.4. Never assume queues guarantee exactly-once side effects

Some brokers offer exactly-once processing or transactional producers within narrow scopes, yet that never automatically enforces single execution against external databases, email providers, or APIs. Applications still need idempotency keys, deduplication, or transactions/outboxes.

## 4. Designing durable checkpoints

### 4.1. Checkpoints represent resumable state

Checkpoints record progress so new workers resume without guessing. Example report export checkpoint:

```json
{
  "task_id": "report-2026-11030",
  "workflow": "monthly-report",
  "workflow_version": 3,
  "checkpoint_schema_version": 2,
  "last_completed_step": "aggregate-customers",
  "cursor": {
    "last_customer_id": 845000
  },
  "output_ref": "s3://reports/tmp/report-2026-11030/part-08.parquet",
  "status": "RUNNING",
  "updated_at": "2026-11-30T10:30:00Z"
}
```

Illustrative structure. Checkpoints should hold resumable data, not runtime objects, memory pointers, tokens, or secrets. Store references to committed files/objects rather than embedding huge outputs inside checkpoint rows.

### 4.2. Choosing checkpoint boundaries

Checkpoint where prior results are durable and subsequent work can rerun cleanly. Examples:

- After finishing a batch and committing a database transaction.
- After uploading a part file and confirming object existence.
- After completing a workflow step and storing its output reference.
- After finishing a partition or shard with a clear watermark.

Never checkpoint amid uncertain operations, such as payment requests sent before knowing whether the provider captured funds. Those require idempotency keys or provider status queries prior to retrying.

### 4.3. Checkpoint frequency

Checkpointing too often increases write load and overhead; checkpointing too rarely forces lots of rework on termination.

Balance:

- Time/cost of persisting a checkpoint.
- Recomputation cost since the last checkpoint.
- Likelihood of worker preemption or crash.
- Available shutdown time.
- Side-effect frequency and irreversibility.

For batch jobs, checkpointing per chunk or partition is usually manageable. For multi-step workflows, checkpoint after steps with side effects or key milestones. For streaming, checkpoint offsets/watermarks per source semantics.

### 4.4. Keeping checkpoints consistent with outputs

Writing outputs before checkpointing risks re-running chunks if crashes occur between them. Checkpointing before durable outputs risks skipping unwritten data on crash.

When outputs and checkpoints share one database, commit both in a single transaction. When outputs live in object storage or external systems, use deterministic object/idempotency keys, step state machines, and verification checks before resuming. Never assume two separate systems share ACID transactions.

### 4.5. Keyset checkpoints instead of drifting offsets

On large tables, `OFFSET` slows down over time and skips/duplicates rows if underlying data mutates mid-run. Use stable keyset cursors:

```sql
SELECT id, payload
FROM events
WHERE id > :last_id
  AND id <= :snapshot_high_watermark
ORDER BY id
LIMIT :batch_size;
```

After processing and committing a batch, persist `last_id` alongside `snapshot_high_watermark`. If rows inserted mid-job must be captured, define explicit snapshot, watermark, or supplemental sweep policies; never let checkpoints silently drop new records.

### 4.6. Example checkpoint table

```sql
CREATE TABLE task_checkpoints (
    task_id VARCHAR(128) PRIMARY KEY,
    workflow_name VARCHAR(128) NOT NULL,
    workflow_version INTEGER NOT NULL,
    checkpoint_schema_version INTEGER NOT NULL,
    state_json JSON NOT NULL,
    status VARCHAR(24) NOT NULL,
    lease_epoch BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL
);
```

Illustrative schema. Leases, audit trails, and checkpoint payloads can live in separate tables; add indexes on task status/`updated_at` for recovery queries. Omit sensitive payloads when unneeded and apply retention to stale checkpoints.

## 5. Idempotency, deduplication, and side effects

### 5.1. At-least-once requires idempotent handlers

Jobs can rerun after timeouts, Pod crashes, lease expirations, or broker redeliveries. Handlers must accept the same `task_id`/chunk key repeatedly without unintended effects.

Example unique key per chunk output:

```sql
INSERT INTO report_chunks (task_id, chunk_no, object_ref)
VALUES (:task_id, :chunk_no, :object_ref)
ON CONFLICT (task_id, chunk_no) DO NOTHING;
```

Depending on business rules, `DO NOTHING` may not suffice; verify existing records match expected outcomes. If the same key arrives with different payloads, raise a conflict rather than ignoring silently.

### 5.2. Idempotency keys for external APIs

When calling payment/email/webhook providers, use stable operation-scoped idempotency keys, e.g., `task_id + step_name + business_operation_id`. If workers terminate after provider execution before checkpointing, new workers call with the exact same key so supporting providers return cached outcomes without repeating side effects.

If providers lack idempotency, persist request/response logs and reconcile via query APIs before retrying. Checkpointing alone in workers never guarantees exactly-once external calls.

### 5.3. Transactional outbox and inbox

When steps both update databases and emit events, writing DB then publishing risks split failures: DB commits while publish fails, or publish succeeds while DB rolls back. Transactional outbox writes business updates and outbox rows in one transaction; a separate publisher emits and marks sent. Consumers use inbox/deduplication keys to ignore duplicates.

This coordinates cross-system side effects while still needing consumer idempotency, retries, and dead-lettering.

### 5.4. Never ack before side effects are confirmed

For multi-side-effect tasks, step state must clearly show new workers which actions finished and which await confirmation. Track `step_status`, `idempotency_key`, `external_reference`, and verification results. Never mark steps complete merely upon sending requests; confirm provider acceptance and execution.

## 6. Leases, fencing tokens, and preventing dual execution

### 6.1. Expired leases do not stop old processes

Leases grant temporary processing rights. Long pauses or network partitions allow leases to expire and coordinators to hand tasks to new workers, while old workers remain alive and keep writing when unpaused.

### 6.2. Fencing tokens

Each lease grant increments an epoch/token. Storage permits writes only matching the current token:

```text
worker A acquires task -> fencing token 41
worker A pauses; lease expires
worker B acquires task -> fencing token 42
worker A resumes with token 41 -> storage rejects stale write
worker B writes with token 42 -> accepted
```

Validate tokens at state/output storage, not only in workers. If backends lack fencing support, use compare-and-swap/version checks or lease locks paired with idempotency and conditional writes.

### 6.3. Heartbeats and deadlines

Workers renew leases at intervals well below lease duration, leaving margin for network jitter and scheduler pauses. On renewal failure:

- Pull no new chunks.
- Trigger no irreversible side effects without re-verifying ownership.
- Attempt safe checkpointing only if storage enforces fencing tokens.
- Stop processing and allow task reassignment per policy.

Stop renewing heartbeats once draining enters handoff; finish the chunk, persist checkpoints, and yield the lease.

## 7. Cross-version compatibility of checkpoints and messages

### 7.1. Checkpoints are contracts too

New workers must parse checkpoints written by old workers throughout transition periods. Renaming fields, changing types, altering cursor semantics, or removing steps can break in-flight resumption.

Store `checkpoint_schema_version` and `workflow_version` separately:

- `checkpoint_schema_version` describes the serialized progress structure.
- `workflow_version` describes the step graph/logic the task follows.

These versions need not increment together. Checkpoint formats can evolve without changing business flows, or workflows can evolve while retaining checkpoint schemas.

### 7.2. Safe checkpoint evolution

- Add optional fields with compatible defaults.
- Have new workers read both old and new checkpoints during transitions.
- Never alter field meanings under existing names.
- Never repurpose old fields.
- Build tested adapters/migrators for major structural shifts.
- Delete legacy readers only after no active workers or tasks rely on them.

If old checkpoints treat `last_id` as inclusive while new checkpoints treat it as an offset, new workers will skip or repeat rows. Document exact cursor semantics—e.g., `last_completed_id_exclusive` or `next_cursor`—and validate against saved legacy fixtures.

### 7.3. Resuming across workflow versions

A task started under workflow v1 may be resumed by worker v2. Three primary approaches exist:

1. **Backward-compatible handlers:** new workers still support workflow v1 and complete tasks along old steps.
2. **Checkpoint migration:** tested adapters convert v1 checkpoints into v2 schema/workflow states.
3. **Drain old tasks:** stop creating v1 tasks and let old workers finish or reach compatible boundaries before retirement.

Never abruptly shift running tasks across workflows if new steps reorder side effects or alter data semantics. Retain v1 handlers until all legacy tasks finish.

### 7.4. Message payloads require compatibility too

Queues can retain messages produced days earlier. New workers must read legacy payloads across retention and retry windows. Use version fields, additive evolution, tolerant parsing, or versioned queues/topics. Never drop legacy message handlers while queued or dead-lettered messages remain replayable.

### 7.5. Never serialize runtime state

Avoid storing framework objects, class names, pointers, stack frames, file descriptors, or in-memory closures in checkpoints. These couple checkpoints tightly to languages, libraries, and binary builds. Persist stable domain data: task IDs, step IDs, cursors, object references, checksums, and versions.

## 8. Integrating with Kubernetes worker Deployments

### 8.1. Pod lifecycle

When Deployments replace Pods, Kubernetes signals termination and waits up to `terminationGracePeriodSeconds`. `preStop` runs prior to SIGTERM and counts toward the grace period. Applications must control queue consumers directly; readiness probes only govern Service endpoints.

Illustrative configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 180
      containers:
        - name: worker
          image: registry.example.com/report-worker:2.4.0
          ports:
            - name: health
              containerPort: 8081
          readinessProbe:
            httpGet:
              path: /ready
              port: health
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/app/workerctl", "drain", "--socket", "/run/worker/control.sock"]
          env:
            - name: SHUTDOWN_DEADLINE_SECONDS
              value: "150"
```

This assumes the image ships `/app/workerctl` communicating over a Unix socket to request draining; the command stops polling and returns quickly once drain state is recorded. Apps must still handle SIGTERM in case `preStop` fails or Pods terminate differently. If using HTTP control endpoints instead of sockets, secure internal endpoints, make drain idempotent, and block external access.

`maxUnavailable: 0` and `maxSurge: 1` preserve ready replica counts when cluster capacity allows, yet do not stop dual task execution—that requires broker semantics, leases, idempotency, and fencing. Extra surge workers also raise total concurrency; cap global concurrency and downstream load.

### 8.2. Readiness, liveness, and drain state

- **Readiness:** reports capacity to take new work; flip to NotReady once draining begins.
- **Liveness:** reports process health; never fail liveness merely because a worker is draining, or kubelet may restart it mid-checkpoint.
- **Drain state:** internal flag gating queue polling, scheduling, and new task intake.

Do not make liveness probes sensitive to queue latency or transient dependencies; that triggers restart loops and redeliveries. Readiness never replaces pausing consumers.

### 8.3. `terminationGracePeriodSeconds` and internal deadlines

Grace periods must exceed expected time to:

- Stop polling and close task intake.
- Finish current chunks or save checkpoints.
- Release leases/messages if incomplete.
- Flush logs/traces and close clients.

Set internal deadlines shorter than grace periods so cleanup completes safely. If tasks cannot stop cleanly by the deadline, ensure brokers redeliver safely and never prematurely ack. Never treat grace periods as absolute guarantees; node failures or forced deletions can still kill processes instantly.

### 8.4. CronJobs and scheduled tasks

CronJobs can spawn new Jobs while prior ones still run depending on concurrency policies. `Forbid` blocks overlapping runs within one CronJob; `Replace` swaps running Jobs; `Allow` permits concurrent runs. Pick policies matching business rules and still enforce idempotency/locks when multiple schedulers or clusters fire tasks.

For jobs outlasting schedule intervals, decide whether overlap is allowed, who holds ownership, and how missed runs behave. Never treat CronJob concurrency policy as a system-wide distributed lock.

## 9. Selecting deployment strategies for long-running workers

| Strategy | How old workers retire | Pros | Risks / prerequisites |
| --- | --- | --- | --- |
| Recreate | Stop old fleet before starting new fleet | Simple; zero concurrent version consumption if drained properly | Processing gap; backlogs grow; active tasks must checkpoint or finish |
| Rolling Update | Replace workers incrementally; old and new coexist | Preserves capacity during rollout | Messages/checkpoints must be cross-compatible; concurrency may spike |
| Blue-Green | Run Green fleet alongside, then switch consume ownership | Green can be staged/verified pre-cutover | Both fleets consuming duplicates work; requires clear ownership/cutover |
| Canary | Subset of workers/partitions/job types run new version | Bounds blast radius and catches bugs early | Needs clean routing/partitioning; shared side effects can still impact globally |

### 9.1. Recreate

Recreate fits when versions cannot coexist or workflows/checkpoints are incompatible. Sequence:

1. Stop schedulers or producers generating affected tasks if needed.
2. Drain old workers, letting tasks finish or checkpoint.
3. Confirm leases/messages are released or expiring cleanly.
4. Retire old fleet.
5. Start new fleet and verify handlers read legacy tasks/checkpoints.
6. Resume queues and monitor backlogs.

Queues buffer backlogs while consumers are down, requiring sufficient retention and message TTLs. Recreate does not suit continuous-processing requirements lacking spare catch-up capacity.

### 9.2. Rolling Update

During Rolling Updates, old and new workers coexist. This is convenient but demands:

- New workers read old messages and checkpoints.
- Old workers never receive new payloads or events they cannot parse.
- Leases/consumer groups block dual execution of the same task.
- Combined concurrency stays within database/queue/downstream limits.
- Each Pod drains before forced termination.

If new checkpoint schemas break old workers, do not roll out concurrently. Deploy new workers with consumption disabled, migrate data/checkpoints, and perform controlled cutover.

### 9.3. Blue-Green

Blue-Green workers must separate "fleet running" from "fleet authorized to consume." Starting Green for health checks does not mean Green should pull from production queues. Two distinct consumer groups can read every message and duplicate side effects.

Safe procedure:

1. Deploy Green with consumption disabled or running health/config checks only.
2. Verify Green parses sample messages and old checkpoint fixtures.
3. Pause fetching on Blue, drain active tasks, and checkpoint.
4. Shift consume rights/partition ownership to Green via broker/coordinator.
5. Monitor backlogs, leases, and task outcomes.
6. Keep Blue idle during rollback windows; to roll back, drain Green and revert ownership.

For brokers supporting consumer group rebalances, understand offsets and assignments during transfers. Sharing one group between Blue and Green rebalances partitions across both—yielding rolling behavior rather than clean cutover. Using separate groups lets both read independently.

### 9.4. Canary

Canary workers handle a small subset of tasks by queue, topic, partition, tenant, or job type. Ensure:

- Each task has one valid owner at a time.
- Tasks within a workflow are not split across incompatible state versions.
- New consumers handle legacy checkpoints.
- Side effects and downstreams are monitored by worker version.
- Task dispatch to Canary can halt cleanly while active tasks drain.

Running 1% of workers does not guarantee handling 1% of tasks. Inspect partition assignments, concurrency, and skew; one partition may carry a heavy tenant or costly tasks dominating load.

## 10. Task-handling strategies when old versions retire

### 10.1. Short, cheaply restartable tasks

For tiny tasks, stop intake and retire workers; unacked messages redeliver and idempotent handlers re-execute from scratch. Fine-grained checkpoints aren't needed if rerun cost is low and side effects are guarded.

### 10.2. Long, chunkable tasks

Split work into bounded chunks. Each chunk:

1. Reads current cursor/checkpoint.
2. Processes one batch.
3. Writes outputs idempotently.
4. Persists checkpoint post-commit.
5. Checks drain/cancellation signals.
6. Yields/releases task if draining so a new worker resumes.

Usually the easiest controllable approach for ETL, exports, reindexing, and batch jobs.

### 10.3. Multi-step or non-uniform workflows

Persist per-step state and output references. New workers resume at the next incomplete step instead of restarting entire workflows. Steps with side effects need `STARTED`, `SUCCEEDED`, and `FAILED/UNKNOWN` states plus reconciliation for ambiguous external calls.

### 10.4. Non-checkpointable tasks

Some tasks rely on in-memory state or unserializable libraries. Options:

- Wait for task completion before retiring workers.
- Bound task durations inside drain windows.
- Break tasks into smaller processes/steps with durable inputs/outputs.
- Keep old worker versions running until legacy tasks finish.
- Adopt durable execution workflow engines for long multi-step resumability.

Never pretend an uncheckpointable task is resumable merely by saving a percentage complete. Identify the exact state needed to continue.

## 11. Chunking and checkpointing example

Pseudocode for a batch-processing worker:

```text
handle(message, shutdown_signal):
    task = load_task(message.task_id)
    lease = acquire_lease(task.id)

    if task.status == "COMPLETED":
        ack(message)
        return

    while task.has_more_work:
        if shutdown_signal.received:
            persist_checkpoint(task, lease.fencing_token)
            release_message_or_let_visibility_expire(message)
            return

        if not lease.renew():
            stop_processing_without_new_side_effects()
            return

        chunk = read_next_chunk(task.cursor)
        result = process_idempotently(chunk, task.id)

        transaction:
            persist_chunk_output(result)
            task.cursor = result.next_cursor
            save_checkpoint(task, lease.fencing_token)

    mark_task_completed(task, lease.fencing_token)
    ack(message)
```

Adapt pseudocode to exact brokers and stores. When outputs cannot share a DB transaction with checkpoints, use deterministic object/idempotency keys and verification checks. Once lease renewal fails, stop writing immediately rather than continuing just because the process is still up.

### 11.1. Saving checkpoints on signals

Signal handlers should set cancellation flags or notify the main loop, avoiding complex database transactions directly inside signal handlers. The main loop checks flags at safe points, finishes or cancels chunks per policy, and persists checkpoints.

### 11.2. Task completion and ack

Durably persist `COMPLETED` state before acking the message. Crashing between those two steps triggers redelivery; the new worker sees completion and acks without repeating work. Acking before persisting `COMPLETED` risks losing tasks on crash.

## 12. Observability and alerting

### 12.1. Worker metrics

| Category | Metrics |
| --- | --- |
| Queue | Queue depth, oldest message age, enqueue/dequeue rates, redelivery counts |
| Processing | Active tasks, task duration, chunk duration, completion/failure rates |
| Checkpoint | Checkpoint age, checkpoint write latency, resume counts, bytes/state size |
| Lease | Lease renewal failures, expired leases, fencing rejections, concurrent owner conflicts |
| Shutdown | Drain starts, drain duration, tasks completed/checkpointed/released, forced terminations |
| Compatibility | Task/workflow versions, checkpoint schema versions, unsupported checkpoint counts |
| Side effects | Idempotency conflicts, duplicate suppressions, outbox lag, reconciliations needed |
| Runtime | CPU, memory, restarts, OOMKills, termination reasons |

### 12.2. Essential alerts

- Oldest message age exceeds processing SLAs.
- Queue depth rises steadily despite healthy workers.
- Elevated message redeliveries or dead-letters.
- Checkpoint age exceeds bounds on active tasks.
- Spikes in lease expiries or fencing rejections.
- Workers hitting SIGKILL/forced termination while holding active tasks.
- Drain durations frequently exceeding grace periods.
- New workers failing to parse legacy checkpoints or payloads.
- Replica/DB/queue lag climbing during rollouts.

### 12.3. Logs and traces

Include `task_id`, `workflow_version`, `worker_version`, `checkpoint_schema_version`, `attempt`, `lease_epoch`, and correlation IDs per task. Omit sensitive payloads, tokens, or unnecessary PII. Use traces to link steps and side effects.

## 13. Pre-release testing for new workers

### 13.1. Testing graceful shutdown

Run long tasks and inject SIGTERM at distinct points:

- Before receiving a message.
- After receiving a message before starting work.
- Mid-chunk.
- After writing outputs before checkpointing.
- After checkpointing before acking.
- During lease renewal failures.
- Mid-external API calls.

Confirm zero lost tasks, zero duplicate side effects, and timely worker exits within deadlines.

### 13.2. Testing crashes and redelivery

Simulate SIGKILL or abrupt process crashes without graceful shutdown. Brokers must redeliver; new workers resume from checkpoints or rerun idempotently. Test checkpoint commit succeeding while ack fails.

### 13.3. Testing cross-version compatibility

- New workers read checkpoints created by old workers.
- New workers process legacy messages in queues/DLQs.
- Old workers never receive new payloads prior to retirement.
- Checkpoint migrations are safely repeatable.
- Tasks mid-workflow do not change semantics upon resume.
- Rolling back to old workers does not break checkpoints updated by new workers.

### 13.4. Load and drain testing

Measure drain times across varying active task counts, chunk sizes, and downstream latencies. Confirm queue backlogs, oldest message age, DB connections, and leases stay within thresholds. Under `maxSurge`, verify total mixed concurrency and dependency headroom.

## 14. Runbook for retiring old workers

| Step | Action | Required evidence |
| --- | --- | --- |
| 1. Preflight | Confirm new workers read old messages/checkpoints | Contract tests, fixtures, compatibility report |
| 2. Prepare | Check queues, leases, checkpoint stores, capacity, alerts | Healthy dashboards |
| 3. Stop intake | Put old workers into draining; stop polling/schedulers | Zero new tasks claimed by old Pods |
| 4. Finish safe unit | Complete current chunk or checkpoint active tasks | Durable checkpoints and consistent outputs |
| 5. Release ownership | Ack finished tasks; release/nack incomplete tasks per broker | Verified lease/message states |
| 6. Terminate | Wait for workers to exit within grace period | Zero forced kills or stale owners |
| 7. Start new | Enable new workers to consume tasks | Resume tests and version telemetry pass |
| 8. Observe | Watch redeliveries, backlogs, durations, errors, side effects | Metrics within bounds |
| 9. Retire old | Decommission legacy images/configs/handlers once clear | Queues, checkpoints, and DLQs free of legacy deps |
| 10. Close | Archive release record and follow-ups | Audit/change log |

### 14.1. When workers fail to drain on time

1. Identify which task pins the Pod and its latest checkpoint.
2. Determine whether the task can halt at a safe point or must finish.
3. If checkpoints are valid, stop polling, save checkpoint, release lease, and let new workers resume.
4. Without checkpoints, consider raising grace periods for a controlled rollout or waiting for completion.
5. If forced termination is unavoidable, ensure lease/visibility timeouts and idempotency handle redelivery; never ack unfinished tasks.
6. Monitor new workers picking up the task and reconcile side effects.

Never stretch grace periods indefinitely to mask unstoppable tasks. Shrink chunks or adopt durable workflows in the next iteration.

## 15. Operational scenarios

### Scenario A — Pod killed by SIGKILL mid-report export

A worker runs 45-minute exports under a 30-second Pod grace period. Tasks lack progress checkpoints, forcing new workers to restart from scratch.

**Resolution:** split exports by batch/partition, save cursors and output references after each batch, and configure aligned drain deadlines and grace periods. For uncheckpointable tasks, retain old workers until completion or redesign into durable stepped workflows.

### Scenario B — Message delivered twice

Worker A loses heartbeats, its lease expires, and Worker B picks up the same task. Worker A stays alive and both write results concurrently.

**Resolution:** enforce lease epochs/fencing tokens validated at storage, per-chunk idempotency keys, and transactional/conditional updates. Stop A's side effects immediately when lease renewal fails.

### Scenario C — New worker fails to read old checkpoints

Worker v2 renames `cursor.last_id` to `offset` and drops the old field. In-flight v1 tasks fail to resume.

**Resolution:** maintain legacy schema support during transitions, write adapters converting v1 into the new schema, or drain all v1 tasks before retiring old workers. Test against real legacy checkpoint fixtures.

### Scenario D — Ack before checkpoint

A worker acks a message after finishing a chunk, then crashes before writing its checkpoint. The broker will not redeliver an acked message.

**Resolution:** reorder steps so outputs and checkpoints durably commit before acking. For multi-chunk tasks, ack only upon full task completion; release/requeue unfinished tasks after checkpointing durably.

### Scenario E — Blue and Green both consuming

Two fleets use distinct consumer groups on the same topic; both receive all messages and send duplicate emails.

**Resolution:** run only health/compatibility checks on Green pre-cutover; pause/drain Blue before shifting ownership or routing. For shadowing, disable side effects and route to sandbox sinks; never run dual independent production consumers without explicit deduplication.

### Scenario F — Queue backlog grows during Recreate

The old fleet stops while the new fleet takes 4 minutes to become Ready. Queues retain messages, yet oldest message age breaches SLAs.

**Resolution:** keep warm capacity or switch to Rolling/Blue-Green with ownership cutover; optimize startup times and check broker retention. If processing pauses are acceptable, communicate SLA/degraded windows and ensure queue retention suffices.

## 16. Pre-retirement worker checklist

### Task and checkpoint design

- [ ] Long tasks define safe boundaries and durable checkpoints.
- [ ] Outputs and checkpoints commit consistently or use idempotency/reconciliation.
- [ ] Checkpoints include explicit schema versions, workflow versions, and cursor semantics.
- [ ] New workers read surviving legacy checkpoints and messages.
- [ ] Side effects use idempotency keys, outboxes/inboxes, or sandboxes.
- [ ] Lease renewals, fencing tokens, and stale-worker behavior are defined.

### Shutdown and Kubernetes

- [ ] Workers implement drain state and stop polling new messages.
- [ ] Readiness updates without being mistaken for queue-pausing control.
- [ ] SIGTERM handlers save checkpoints and exit safely.
- [ ] `preStop` hooks perform meaningful work without exhausting grace periods.
- [ ] `terminationGracePeriodSeconds` exceeds internal shutdown deadlines.
- [ ] Queue visibility timeouts/leases suffice or use renewal heartbeats.
- [ ] Recovery paths exist for non-graceful SIGKILLs or node failures.

### Release and operations

- [ ] Recreate/Rolling/Blue-Green/Canary chosen per compatibility and queue semantics.
- [ ] Combined consumer concurrency stays within dependency capacity.
- [ ] Blue/Green cannot unintentionally duplicate side effects.
- [ ] Dashboards track backlog, oldest age, checkpoint age, leases, and drain duration.
- [ ] SIGTERM, SIGKILL, redelivery, and cross-version resume are tested.
- [ ] Runbooks, owners, rollbacks, and legacy retirement criteria exist.

## 17. Practice exercises

### Exercise 1 — Determine shutdown order

A worker processes queued messages. Order these steps: ack, save checkpoint, stop polling, release lease, and finish chunk. Explain why other orderings risk losing tasks or repeating work.

**Hint:** stop polling first; finish safe chunk; commit output and checkpoint; if complete, record completed then ack; if incomplete, release/nack or let lease expire after durable checkpointing. Stop heartbeats after yielding ownership.

### Exercise 2 — Choose checkpoints for an ETL job

A job reads 20 million rows by `id` and writes normalized records to a new table. Propose a cursor, batch size, checkpoint, and duplicate-write prevention upon batch redelivery.

**Hint:** use keyset cursor `id > last_id` bounded by a high watermark, process in batches, commit outputs and checkpoints in one transaction if sharing a DB; enforce unique keys/verified upserts and checkpoint post-commit. Throttle based on latency and replica lag.

### Exercise 3 — Calculate drain time

A worker holds up to 3 active tasks. Each has up to 40s left on its current chunk, checkpointing takes 5s, releasing leases takes 2s, and cleanup takes 3s. Grace period is 60s. Is time sufficient if all three run concurrently? What if shutdown processes sequentially?

**Hint:** if checkpointing runs concurrently, total is ~40 + 5 + 2 + 3 = 50s, leaving a 10s buffer. Sequentially, it could take 3 × 50 = 150s; implement concurrency-aware draining, shrink chunks, or adjust grace periods carefully.

### Exercise 4 — Checkpoint compatibility

Worker v1 stores cursor `last_id`; v2 wants `{partition, offset}`. Describe how to roll out without losing in-flight task progress.

**Hint:** add schema versions, let v2 read both v1 and v2, write adapters translating cursors if clean mappings exist, and write new checkpoints using the new schema version. Drop v1 readers only after legacy tasks/checkpoints finish and rollback windows close.

### Exercise 5 — Select release strategy

A worker sends emails (with side effects), runs 10–30 minute tasks, and supports resumable checkpoints. The team wants to release v2, which modifies workflow state. Choose among Rolling Update, Blue-Green, Canary, or Recreate and list safety conditions.

**Hint:** if v2 reads v1 checkpoints and old/new workers cannot double-process tasks, Rolling Update or Canary may fit. If states are incompatible, drain v1 tasks or retain v1 handlers/adapters; Blue-Green needs explicit consume handoff, while Recreate creates backlog spikes in exchange for simple version isolation. Emails must enforce idempotency/deduplication.

## Key takeaways

- Workers must stop intake before draining active tasks; readiness alone never stops queue consumers.
- Checkpoints must be durable, saved at safe boundaries, and consistent with outputs before acking completed tasks.
- At-least-once delivery demands idempotency; expired leases do not stop stale workers, making fencing or conditional writes essential.
- Checkpoints and message payloads are versioned contracts; new workers must parse legacy state during transitions.
- SIGTERM, `preStop`, and `terminationGracePeriodSeconds` must coordinate; forced kills can still happen, requiring recovery paths.
- Rolling Update, Blue-Green, Canary, and Recreate transfer consume ownership differently; prevent two fleets from emitting unintended side effects.
- For uncheckpointable tasks, finish before retiring, bound durations, or convert into multi-step durable workflows.
- Track backlogs, oldest message age, checkpoint age, leases, drain duration, and redeliveries to verify safe worker retirement.
