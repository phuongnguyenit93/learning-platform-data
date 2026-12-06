# Handling Background Tasks, In-Flight Messages, and Incomplete Work

When an application or worker needs to stop for a new version deployment, scale-down, or migration to another host, running work may not have finished yet. A consumer may be processing a message, a worker may be generating a long report, a scheduler may have just launched a periodic job, or a task may have written data without yet acknowledging completion to the queue.

If the process is terminated abruptly, work can be lost, executed twice, left in an unfinished state, or processed concurrently by both old and new instances. Therefore, stopping and replacement are part of the deployment lifecycle that must be designed as a controlled procedure.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, graceful shutdown ensures an instance stops accepting new work, finishes or hands off ongoing work, saves required state, and releases resources before exiting. Replacement instances should only take over work according to defined policies, avoiding processing gaps and preventing two workers from unintentionally executing the same task.

## 1. Why does worker shutdown require control?

A web process typically handles short requests, whereas a background worker can hold work for seconds, minutes, or longer. For example:

- A consumer is processing a payment message or order status update.
- A worker is generating a report file from millions of records.
- A job is synchronizing data between two systems.
- A task is calling an external API and waiting for a response.
- A scheduler has just emitted a periodic job and a worker is executing it.
- A consumer has written results to the database but has not committed the offset or acked the message.
- A worker has acquired a lease for a task without finishing or renewing the lease yet.

A process termination command can interrupt any of these steps. The consequences depend on when the stop occurs:

| Stop timing | Risk |
|---|---|
| Before accepting work | Usually only requires stopping intake of new work |
| After receiving but before starting | Message or task may be held until lease/visibility timeout expires |
| During processing | Task may have to restart from the beginning or from a checkpoint |
| After creating side effects but before ack | Task may rerun and produce duplicate side effects |
| After ack but before durable persistence | Work may be lost without the queue redelivering it |
| While writing checkpoint | State may be inconsistent if the checkpoint is not atomic |

A good shutdown procedure must identify safe stopping points, how to handle incomplete work, and conditions for the replacement instance to continue.

## 2. Lifecycle of a worker during shutdown

A worker's shutdown lifecycle can be modeled with the following states:

1. **Serving:** receiving and processing work normally.
2. **Quiescing:** beginning withdrawal from service; readiness transitions to false and no new work is accepted.
3. **Draining:** completing running requests, messages, or tasks within the time limit.
4. **Checkpointing/Handing off:** saving progress or returning unfinished work to the distribution mechanism.
5. **Closing:** flushing telemetry, closing connections, and releasing resources.
6. **Stopped:** process has exited.

~~~mermaid
stateDiagram-v2
    [*] --> Serving
    Serving --> Quiescing: Receive shutdown signal
    Quiescing --> Draining: Stop accepting new work
    Draining --> Checkpointing: Complete or reach deadline
    Checkpointing --> Closing: Save progress / return work
    Closing --> Stopped: Close resources
    Draining --> Closing: No running work remains
    Stopped --> [*]
~~~

Quiescing and Draining have distinct meanings. Quiescing prevents new work from entering the instance. Draining allows already-accepted work to finish. Simply flipping readiness to false while the consumer keeps polling the queue still allows the worker to pull new messages. Conversely, stopping polling without handling held messages can cause them to time out and be redelivered while the old worker is still running.

## 3. Triggers for shutdown or replacement

Shutdown can occur in many scenarios:

- Rolling updates deploying a new artifact.
- Scale-down when an autoscaler reduces replica count.
- Node drain for maintenance or cluster upgrades.
- Pod eviction due to resource shortage or scheduling policies.
- Configuration changes requiring a restart.
- Moving workloads to another node pool, zone, or cluster.
- Service retirement or decommissioning.
- Process receiving SIGTERM or an equivalent signal.
- Process crash, OOM kill, node loss, or abrupt connection loss.

Graceful shutdown can only handle cases where the process still has time to run termination logic. On crashes, power loss, or SIGKILL, shutdown code does not run. Therefore, reliability also depends on queue durability, leases, checkpoints, idempotency, and recovery mechanisms after a worker disappears.

Do not treat graceful shutdown as the sole safeguard for work. The system must tolerate a worker disappearing unexpectedly at any moment.

## 4. Safe shutdown sequence

A general sequence for a worker or consumer:

~~~mermaid
flowchart TD
    A[Receive shutdown signal] --> B[Mark Quiescing]
    B --> C[Readiness false / stop accepting new work]
    C --> D[Pause poll or cancel consumer]
    D --> E[Track in-flight work]
    E --> F{Can complete before deadline?}
    F -->|Yes| G[Finish task and persist results]
    F -->|No| H[Checkpoint or safely return work]
    G --> I[Ack/commit after results are durable]
    H --> J[Release lease / Nack / let visibility timeout expire]
    I --> K[Flush and close resources]
    J --> K
    K --> L[Process exit]
~~~

### Step 1: Receive signal and set deadline

Upon receiving SIGTERM or a shutdown command from the supervisor, the application records the start time and final deadline. All subsequent steps should share the same deadline so no single component blocks indefinitely.

### Step 2: Stop accepting new work

Depending on workload type:

- API: transition readiness to false to stop receiving new requests.
- Message consumer: pause partitions, cancel subscriptions, or stop polling.
- Queue worker: stop pulling new jobs.
- Scheduler: stop dispatching new jobs or accepting new schedules.
- Lease-based worker: stop renewing leases for new work and stop claiming additional leases.

Simply marking readiness false does not automatically stop consumers. The application must call the appropriate queue or broker APIs to stop receiving new work.

### Step 3: Wait for in-flight work

Track the number of tasks currently running, remaining time, and likelihood of finishing before the deadline. If tasks can finish within limits, allow them to complete.

### Step 4: Save results or checkpoint

Results must be durably persisted before acknowledging message completion. If a job is too long, save a checkpoint at a safe boundary so another worker can resume.

### Step 5: Ack, commit, or return work

Acknowledge completion only after results are safely persisted. If unable to finish, use requeue, nack, lease release, or let visibility timeout expire according to system semantics.

### Step 6: Close resources

Flush logs and metrics, close connections, stop thread pools, cancel timers, and release file handles. Only then does the process exit.

## 5. Stopping new messages without losing held messages

Message consumers typically hold two groups of state:

- Messages already delivered by the broker to the consumer but not yet acknowledged.
- Messages not yet delivered or still remaining in the queue/partition.

During shutdown, stop receiving the second group first, then process the first group. Depending on the broker, the action may be canceling a subscription, pausing fetch, pausing partitions, or stopping the consumer loop.

### Consumer cancel and pause

**Cancel subscription** typically stops the broker from sending additional deliveries to the consumer, while deliveries already sent still need to be handled or returned. **Pause** can halt fetching or processing from a partition while keeping the consumer session alive. Exact semantics depend on the broker and client library.

A worker needs to know:

- Does pause/cancel take effect immediately or with latency?
- Are any messages in transit or sitting in a local buffer?
- What is the maximum number of in-flight messages?
- Does the client keep sending heartbeats while draining?
- Does the consumer group rebalance when a consumer stops?
- When the consumer closes its connection, when are unacked messages redelivered?

Do not assume calling pause means no more new messages sit in the local buffer. Workers must account for messages already fetched but not yet started.

### Prefetch and concurrency

Prefetch caps how many messages the broker delivers before consumer acknowledgement. A value set too high causes the worker to hold many in-flight messages at shutdown, lengthening drain time and increasing redelivery rates. A value set too low can reduce throughput.

Concurrency must also be bounded to database and dependency capacity. At shutdown, the number of active tasks can exceed running threads if an internal queue exists. Stop pulling messages from internal buffers into new processing as well.

## 6. Ack, commit, and result persistence ordering

The timing of message acknowledgement determines the risk of losing or duplicating work.

### At-most-once

If acknowledged before processing, messages are usually not redelivered after a worker crash. This avoids duplicate processing but can lose work if the process stops between ack and completion.

### At-least-once

If acknowledged only after results are durably persisted, messages may be redelivered when a worker crashes before acking. This prevents work loss in many cases but can cause duplicate processing. Consumers require idempotency or deduplication mechanisms.

### Exactly-once

Some brokers and streaming systems provide exactly-once semantics within supported transactions or pipelines. That does not automatically guarantee external side effects—such as sending emails, calling payment gateways, or writing to a separate database—occur only once.

Identify exact guarantee boundaries and design idempotency for cross-system side effects.

| Acknowledgement approach | Benefit | Risk |
|---|---|---|
| Ack before processing | Reduces duplicate processing risk | Work can be lost |
| Ack after saving results | Limits lost messages | May rerun if crash occurs before ack |
| Transaction combining results and offset/ack | Reduces inconsistency window within supported scope | Depends on broker, database, and transaction boundaries |
| Checkpoint-based ack | Supports long jobs and batch processing | Requires ordered checkpoints and safe resumption |

A common rule is: business results must be durably persisted before the message is acknowledged as complete, unless the system supports an atomic transaction spanning both operations.

### Kafka and offsets during parallel processing

In log/partition systems like Kafka, consumer offset commits mark the next position to read. When processing multiple records in parallel within the same partition, never commit past an incomplete earlier record. For instance, if offset 105 finishes while 104 is still running, committing position 106 can cause a restart to skip 104.

A safe approach is committing only the highest offset where all preceding records in the partition have completed contiguously. You can maintain a per-partition completion map or restrict processing sequentially per partition. At shutdown, stop fetching, wait for received records to finish, and commit the contiguous safe position.

During a rebalance, a consumer may have partitions revoked before draining finishes. Use a rebalance listener or equivalent callback to stop processing, finish/commit safe progress, and release ownership on time.

## 7. Handling in-flight tasks and long-running work

A job can outlive the allowed shutdown time. You cannot assume every task finishes before process termination.

There are three primary strategies:

### Complete within the allowed time

Suitable for short tasks with a well-defined maximum processing duration. The worker stops accepting new work and waits for current tasks to finish.

### Checkpoint and resume

Suitable for large batches, exports, data syncs, or long computations. The task saves progress at safe boundaries, such as after each committed batch.

A checkpoint should contain:

- Task ID and algorithm version.
- Input or immutable input reference.
- Completed position, such as page token, record ID, or batch number.
- Committed results and checksums if needed.
- Update timestamp and current owner/lease.
- Schema or format version needed to resume.

Checkpoints must be written atomically or versioned so a new worker does not read half-written state. Do not save a checkpoint before batch side effects have committed if re-running the batch would create duplicate data.

### Cancel and return to queue

If a task cannot safely continue or lacks sufficient time, the worker requests cancellation at a safe checkpoint, releases the lease, or returns the task to the queue. The distribution system reassigns it to another worker per retry policy.

Cancellation must be cooperative. A task cannot be safely halted mid-transaction or mid-irreversible write; it must check a cancellation token at appropriate boundaries.

## 8. Idempotency and duplicate prevention

In at-least-once systems, retries and redeliveries are normal. A worker can complete side effects yet crash before acking; the message is redelivered and the operation repeats.

**Idempotency** means executing the same request multiple times produces an equivalent business outcome to executing it once.

Common implementation patterns:

- Use message ID or task ID as an idempotency key.
- Maintain an inbox/deduplication table with a unique constraint.
- Use upserts or transactions to check processed status.
- Design updates around desired target state rather than unchecked increments/decrements.
- Pass idempotency keys to external APIs when supported by the provider.
- Persist results and processing state within the same transaction whenever possible.

For example, a worker receives an invoice-creation message with ID `INV-2048`. Before creating the invoice, it checks the `processed_messages` table. If the ID already exists, the worker skips creating a duplicate invoice and acknowledges the message. If not found, the worker creates the invoice and records the message ID in the same transaction.

Deduplication records must be retained long enough to cover retries, replays, and recovery windows. Pruning dedup records too early allows stale messages to trigger duplicate side effects.

## 9. Leases, visibility timeouts, and task ownership

Many queue systems or task schedulers assign work using leases or visibility timeouts. A worker receives a task for a fixed window; if it neither finishes nor renews, the system can reassign the task to another worker.

For example, worker A acquires task T with a 60-second lease. If processing runs longer, worker A must heartbeat or extend the lease. If worker A stops and the lease expires, worker B can pick up the task again.

### Risks when a lease expires while the old worker is still running

If worker A pauses for a long time due to GC or a network partition, the lease can expire while A keeps running. Worker B claims the task and executes concurrently. Both workers may now produce simultaneous side effects.

Mitigations:

- Periodically heartbeat/renew leases with a safety margin.
- Stop processing immediately if lease renewal fails.
- Use fencing tokens or monotonically increasing generations so target systems reject writes from old owners.
- Use idempotency keys to prevent duplicate side effects.
- Cap maximum processing times and checkpoint at safe boundaries.

A lease alone is not an absolute lock. An old worker can keep running after losing its lease unless ownership is verified before write operations.

### Handing off leases during replacement

If the platform supports releasing leases, the old worker can actively release its lease after saving a checkpoint. The new worker claims the task and continues from the checkpoint. If the process crashes, the system waits for the lease to expire before reassigning. Factor lease duration into recovery time and avoid setting leases so long that tasks stay stuck.

## 10. Schedulers and periodic tasks

Schedulers carry an extra risk: during instance replacement, schedules may fire on both old and new instances.

For example, two replicas run a cron job to send reports at 02:00. Without coordination, both may generate the report twice.

Controls include:

- Use a centralized scheduler or a single elected leader.
- Use a distributed lock/lease with TTL so only one owner dispatches the job.
- Attach a unique execution ID to each scheduled run.
- Persist job state in a durable store.
- Define overlap policies: skip, wait, or allow concurrent execution.
- Define misfire policies when the scheduler is down at the scheduled time.
- Use fencing tokens so an old owner cannot write after losing ownership.

Do not rely solely on in-memory variables to mark "job already ran." That state disappears on process restarts and does not coordinate across replicas.

### Shutting down schedulers

At shutdown:

1. Stop scheduling or dispatching new jobs.
2. Stop accepting new timer triggers.
3. Wait for running jobs or request checkpoint/cancel.
4. Persist run state and next scheduled run state.
5. Release leader leases or locks according to protocol.
6. Close the scheduler once state is durable.

If schedulers and workers are separate, stopping the scheduler does not mean stopping workers immediately. Clarify which component owns each part of the lifecycle.

## 11. Replacing workers during rolling updates

In a rolling update, new instances may start before old instances stop. Both may join the consumer group or pick up tasks concurrently. This maintains capacity but creates an overlap window that needs management.

A reference sequence:

1. Deploy new workers with the same message contract and compatible schemas.
2. Verify new workers start cleanly with valid config and dependencies.
3. Register new workers into the consumer group per policy.
4. Mark old workers as quiescing and stop accepting new tasks.
5. Drain running messages/tasks on old workers.
6. Commit offsets/ack or checkpoint completed work.
7. Return unfinished work and release leases.
8. Verify new workers continue processing normally.
9. Stop old workers and monitor queue lag, retries, DLQ, and business errors.

Not every system should allow old and new workers to consume concurrently. If message schemas or processing behavior are incompatible, deploy in stages, upgrade consumers first, or route by version.

### Message compatibility during the transition window

Producers may emit messages using a new schema while old workers are still running. Roll out schema changes in a backward/forward-compatible way:

- Add optional fields with sensible defaults.
- Preserve the ability to read old messages during the transition.
- Avoid abruptly changing the meaning or data type of existing fields.
- Retire support for the old schema only after all producers/consumers have migrated.
- Check for backlog messages in queues before decommissioning old consumers.

If breaking changes are unavoidable, use versioned topics/queues or route by message version alongside a plan to drain old queues.

## 12. Retries, dead-letter queues, and poison messages

When a worker stops mid-flight, messages may be redelivered. Not every failure should be retried immediately or indefinitely.

Failure classification:

- **Transient:** network timeouts, temporarily unavailable dependencies; can retry with backoff.
- **Permanent:** invalid or unsupported data; retries will not resolve it.
- **Poison message:** messages that consistently cause consumers to fail or crash.
- **Shutdown interruption:** worker intentionally stopped before finishing; work should be returned via safe mechanisms and not counted as a standard business error if the broker supports distinguishing it.

Retry policies need attempt caps, exponential backoff, and jitter. Once limits are exceeded, route messages to a dead-letter queue (DLQ) or error state requiring manual handling.

DLQs require operational procedures:

- Store failure reason and attempt count.
- Preserve correlation ID, message ID, and source metadata.
- Avoid storing unnecessary secrets or sensitive data.
- Provide tooling to inspect, fix data, and perform controlled replay.
- Monitor DLQ depth and age of the oldest message.
- Avoid blindly replaying all failed messages into production without triage.

## 13. Managing shutdown deadlines and termination grace period

Platforms normally grant a finite time window for a process to exit. If a worker fails to stop before the deadline, the supervisor may send SIGKILL or force-delete the container.

Plan a time budget:

- Time to stop accepting new work.
- Propagation time for routing/consumer group updates.
- Maximum duration for running tasks.
- Time to checkpoint or return messages.
- Time to flush telemetry and close connections.
- Buffer for scheduler and OS overhead.

Total duration must be smaller than the termination grace period. If tasks can run for hours, you cannot keep containers alive for hours just waiting; use checkpointing, pause/resume, or move long tasks to a durable execution system.

### Kubernetes example

Kubernetes sends SIGTERM to processes inside containers when a Pod is terminating. If a lifecycle `preStop` hook exists, the hook executes before SIGTERM is sent, and hook runtime also counts against the termination grace period. The application still must handle SIGTERM properly rather than relying exclusively on the hook.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example/invoice-worker:3.2.0
          lifecycle:
            preStop:
              exec:
                command: ["/app/worker", "quiesce"]
~~~

This is an illustrative manifest. The `quiesce` command must be an actual application capability; it can mark the worker to stop accepting new work and wait for propagation. `preStop` time consumes part of the grace period, so total timing must be calculated. If both the hook and process run shutdown logic, ensure operations are idempotent.

The application should catch SIGTERM, stop polling/consuming, drain within the remaining time, checkpoint or release incomplete work, flush telemetry, and close resources. Once the grace period expires, the process may be force-terminated; all incomplete tasks must have recovery mechanisms independent of shutdown hooks.

PodDisruptionBudget can limit the number of Pods disrupted during certain voluntary disruptions, but does not protect against crashes, node failures, or all eviction types. Nor does it replace in-flight work handling.

## 14. Observing draining and replacement

Safe shutdown cannot be confirmed merely by seeing a Pod disappear. Measure work state before, during, and after replacement.

Useful metrics:

| Metric | Meaning |
|---|---|
| worker_inflight_tasks | Number of tasks currently processing |
| consumer_unacked_messages | Number of delivered messages not yet acked |
| consumer_pause_duration_seconds | Duration consumer paused accepting new work |
| shutdown_duration_seconds | Total time from signal to process exit |
| drain_duration_seconds | Time to complete or hand off in-flight work |
| task_checkpoint_total | Number of tasks that saved checkpoints |
| task_requeue_total | Number of tasks returned to the queue |
| task_retry_total | Number of retry attempts |
| task_duplicate_suppressed_total | Number of duplicate runs prevented by idempotency/dedup |
| lease_expiration_total | Number of expired leases |
| queue_oldest_message_age | Age of the oldest queued message |
| dead_letter_queue_depth | Number of messages in the DLQ |

Logs should record:

- Shutdown reason and deadline.
- Worker ID, release ID, and instance ID.
- Running task count when draining started.
- Which tasks completed, checkpointed, retried, or were released.
- Offset/partition or message ID at an appropriate level.
- Results of closing connections and flushing telemetry.

Do not place sensitive payloads, tokens, or personal data in logs. Use correlation IDs and message IDs to trace across components.

### Post-replacement indicators

Once new workers take over, monitor:

- Queue lag and age of the oldest message.
- Throughput and completion rate.
- Error rate, retry rate, and DLQ depth.
- Count of rerun or deduplicated tasks.
- Consumer group rebalances and partition assignments.
- Time from old worker stopping intake to new worker processing normally.

A replacement succeeds when work keeps progressing, no data is lost, and duplicate side effects are controlled.

## 15. Practical example: replacing invoice-worker

Suppose `invoice-worker` consumes `InvoiceRequested` messages from a queue. Each message contains an invoice ID and order reference. The worker reads data, generates an invoice file, stores it in object storage, and updates status in the database.

**Normal state:** the worker receives the message, checks the invoice ID, writes the file to object storage using a deterministic object key, writes completion state in an appropriate transaction, and acks the message.

**Start replacement:** the system deploys a new version. The old worker receives SIGTERM, enters Quiescing, stops accepting new messages, and cancels pending polls.

**Drain:** the old worker has two in-flight messages. One message already generated the file and database state; the worker commits the result and acks. The other message is loading large data. If enough time remains, the worker finishes it; otherwise, it saves a checkpoint at a batch boundary and releases/requeues the message per queue semantics.

**New worker takeover:** the new version pulls the unfinished message. It checks the invoice ID and processing status. If the file already exists and the database shows completion, the idempotency check prevents generating a second invoice. If the task has a valid checkpoint, the worker resumes from the unfinished batch.

**Verification:** the team monitors queue depth, message age, retries, DLQ, invoice completion rate, and deduplicated tasks. Once metrics stabilize, the replacement is considered complete.

This example shows that ack, checkpointing, and idempotency must be designed together. Draining the process without controlling message state can still cause lost or duplicated work.

## 16. Common mistakes

- **Only marking readiness false:** workers continue polling the queue and accepting new tasks.
- **Stopping the process immediately on SIGTERM:** in-flight messages get redelivered or long tasks are cut off.
- **Acking before persisting results:** work can be lost if the process stops between the two operations.
- **Persisting results then acking without idempotency:** crashing in between creates duplicate side effects on redelivery.
- **Committing offsets past incomplete records:** a record may be skipped after restart.
- **Ignoring local buffers and prefetch:** workers think they stopped accepting yet still hold unstarted messages.
- **Leases expiring while old workers keep running:** two workers execute the same task simultaneously.
- **Not checkpointing long tasks:** replacements must re-run everything or cannot resume.
- **Schedulers firing twice across two replicas:** a single schedule triggers multiple times.
- **Infinite retries:** poison messages clog queues or generate continuous load.
- **Termination grace period too short:** processes receive SIGKILL before saving state.
- **Only checking that Pods stopped:** missing queue lag, rising DLQ, or stuck jobs.
- **Replacing consumers with incompatible message formats:** new or old workers fail to read lingering messages.
- **Releasing locks without fencing:** old owners can still write after losing ownership.

## 17. Checklist before stopping or replacing workers

### Before shutdown

- [ ] Understand workload types, ack/commit semantics, and retry policies.
- [ ] Set appropriate shutdown deadlines and termination grace period.
- [ ] Can stop accepting new work without interrupting running work.
- [ ] Know in-flight task/message counts and local buffer sizes.
- [ ] Have idempotency or deduplication for repeatable side effects.
- [ ] Have checkpoints for long tasks if resumption is required.

### During shutdown

- [ ] Mark Quiescing and stop polling/consuming/scheduling.
- [ ] Wait for running work within time limits.
- [ ] Persist results durably before ack/commit.
- [ ] Commit offsets in a safe contiguous order.
- [ ] Checkpoint or release incomplete work.
- [ ] Stop renewing leases once authority to continue is lost.
- [ ] Flush telemetry and close dependencies before the deadline.

### During replacement

- [ ] New workers are compatible with remaining messages/schemas.
- [ ] Policies prevent two owners from processing the same task simultaneously.
- [ ] Leases, locks, or partition assignments are handed off cleanly.
- [ ] Queues and consumer groups continue progressing.
- [ ] Retries and DLQs are monitored after cutover.
- [ ] No tasks remain held by stopped old instances.

### After replacement

- [ ] Queue lag and oldest message age return to acceptable thresholds.
- [ ] Completion rates and business error rates are normal.
- [ ] No signs of lost or duplicated side effects.
- [ ] Old checkpoints, leases, and locks are released.
- [ ] Logs/audit records trace the release and shutdown reasons.

## Conclusion

Stopping and replacing workers safely requires three coordinated actions: stop accepting new work, finish or hand off in-flight work, and persist durable state before the process exits. Ack/commit must match broker semantics; long tasks need checkpoints; leases need heartbeats and fencing; retries need limits; and any repeatable side effect needs idempotency.

Graceful shutdown reduces disruption during rolling updates and scale-downs, yet systems must still recover when workers crash unexpectedly. When queues, task states, checkpoints, idempotency, and telemetry are properly designed, new workers can seamlessly pick up work without losing messages, dropping tasks, or producing duplicate side effects.
