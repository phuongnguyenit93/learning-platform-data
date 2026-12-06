# Stopping New Work Intake and Finishing In-Flight Tasks Before Shutdown

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, queue workers typically run continuously to pull messages, execute background tasks, and acknowledge completion. When deploying a new version, scaling down, or replacing nodes, workers must stop in a controlled manner: cease accepting new work, finish in-flight tasks within a time budget, acknowledge results at the right moment, and close connections safely.

If a process is terminated abruptly mid-execution, a task may be lost, run twice, or leave data in a half-finished state. If a worker keeps taking messages during shutdown, it may accept new work without enough time left to complete it. Therefore, graceful shutdown must coordinate the application, queue broker, ack/lease mechanisms, orchestrator, and business logic.

This lesson explains worker drain sequencing, handling in-flight tasks, ack differences across queue types, timeouts and retries, SIGTERM signals, Kubernetes configuration, autoscaling, and testing procedures during rollouts.

## 1. Why queue workers require graceful shutdown

Web servers can typically reject new requests and wait for active requests to finish. Queue workers carry additional message state: whether the broker has delivered the message to the worker, whether it has been acknowledged, how much lease/visibility timeout remains, and whether business results have been committed.

A typical processing cycle:

1. Worker fetches a message from the queue.
2. Broker marks the message as delivered or starts the visibility/lease timeout.
3. Worker runs the task, potentially calling databases or external services.
4. Worker durably persists results.
5. Worker sends ACK, deletes the message, or commits the offset so the broker does not redeliver.

If a worker ACKs before persisting results, the process can crash post-ACK and lose the work. If results are persisted but the process dies before ACKing, the broker may redeliver the message and execute the task twice. Thus, graceful shutdown alone cannot create exactly-once processing; it must combine proper commit/ACK ordering, idempotency, and retry controls.

Goals of a controlled shutdown:

- Accept zero new work once draining begins.
- Let in-flight tasks finish if possible within allowed time.
- Never ACK unfinished or unpersisted work.
- If unable to finish, allow the broker to redeliver safely.
- Avoid losing state, duplicating side effects, or exceeding shutdown deadlines.
- Release connections, consumers, locks, and resources in the proper order.

## 2. Worker shutdown lifecycle

Workers should be modeled with explicit states:

| State | Behavior |
|---|---|
| `RUNNING` | Accepts new messages and processes up to configured concurrency |
| `DRAINING` | Refuses new messages; continues tracking in-flight tasks |
| `STOPPING` | Drain deadline reached or all tasks finished; stops consumer and closes resources |
| `EXITED` | Process exits with an appropriate exit code |

```mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: SIGTERM / scale down
    DRAINING --> STOPPING: In-flight = 0
    DRAINING --> STOPPING: Deadline reached / checkpoint
    STOPPING --> EXITED: Close connections and exit
    EXITED --> [*]
```

Recommended sequence:

1. Receive stop signal and transition internal state to `DRAINING`.
2. Mark the worker not ready for new work if health/readiness endpoints exist.
3. Cancel consumer registration or pause fetching new messages from the broker.
4. Keep running tasks alive; track in-flight count and remaining time.
5. When a task finishes, commit results then ACK/commit offsets per broker semantics.
6. If the deadline expires, checkpoint resumable tasks; if not checkpointable, skip ACK so the broker can redeliver.
7. Close consumer/channel/client connections, release leases/locks, and exit the process.

Important point: readiness false only stops incoming traffic from certain routing mechanisms. It does not automatically cancel subscriptions or stop polling queues. The worker must actively stop its consumer at the broker.

## 3. Stopping new work intake before draining

At shutdown start, close the intake gate first. Depending on the queue system, this means canceling subscriptions, pausing partition consumption, or stopping receive API calls.

Checks to enforce:

- Never invoke `ReceiveMessage`, `poll`, `basic.consume`, or work-fetching APIs after entering `DRAINING`.
- If the broker already placed unstarted deliveries into a local buffer, decide explicitly whether to process or return them to the broker.
- Limit prefetch/concurrency so the volume of active work fits inside the drain grace period.
- Do not close broker connections immediately while messages are in flight if closing drops state or interrupts active tasks.
- Never use a fixed sleep as the sole drain mechanism; track actual in-flight counts and real deadlines.

If workers pull messages in batches, distinguish messages already delivered by the broker from messages whose execution has actually started. Delivered-but-unstarted messages can be requeued/released if supported by the library and broker; avoid keeping them in process memory only to lose them on shutdown.

## 4. Handling in-flight tasks

### 4.1. Short tasks

For short tasks, the worker can wait for active handlers to finish. Each handler must report completion so the drain coordinator decrements the in-flight counter.

For example, a worker with concurrency 8 is running 3 tasks when SIGTERM arrives. It stops fetching new messages, waits for the three tasks to finish, ACKs each message after committing results, then closes connections and exits.

### 4.2. Long-running tasks

Tasks lasting minutes or hours cannot rely on waiting indefinitely. Designs need one or more mechanisms:

- **Checkpoint:** durably save progress at safe boundaries so another worker can resume.
- **Lease/heartbeat:** renew processing ownership while the task is alive; never let a lease expire while the worker continues writing data.
- **Cooperative cancellation:** pass a cancellation token so handlers halt at a safe point.
- **Resume token:** save processing position or cursor for subsequent runs.
- **Bounded execution:** cap maximum runtime per task and split huge jobs into smaller steps.

If unable to finish before the deadline, halt at a checkpoint, save progress, and let the message retry per protocol. Never ACK a partially finished task if business rules require full completion before acknowledgement.

### 4.3. Tasks with external side effects

Sending emails, processing payments, creating shipments, or calling partner APIs may have succeeded even if the worker never received a response. On shutdown or timeout, you cannot assume the request failed simply because the client disconnected.

Use idempotency keys or business operation IDs so retries do not duplicate side effects. If the partner supports status lookup by request ID, verify outcomes before resending. For multi-step flows, use a state machine or saga to track committed steps and required compensations.

## 5. ACK, NACK, offset, and visibility timeout

Each broker has distinct semantics. Workers must ACK strictly at the moment business data has been durably persisted.

| Queue/broker | Stop accepting new work | Confirm task completion | On shutdown before completion |
|---|---|---|---|
| RabbitMQ | Cancel consumer (`basic.cancel`) and stop processing new deliveries | ACK message after committing results | NACK/requeue if appropriate or close channel so unacked deliveries requeue; avoid early ACK |
| Amazon SQS | Stop calling `ReceiveMessage` | Call `DeleteMessage` after successful processing | Let visibility timeout expire or adjust visibility per policy; retries must be idempotent |
| Apache Kafka | Pause/stop polling, handle rebalances, and stop reading new records | Commit offsets after processing; commit only up to contiguous completed offsets per partition | Never commit past unprocessed records; when leaving group, uncommitted records may be redelivered |
| Redis Streams | Stop `XREADGROUP`/fetching new entries | `XACK` after completion | Unacked entries stay in the Pending Entries List; other consumers can claim per idle time and recovery policy |
| Azure Service Bus | Stop receiving new messages or close receiver after drain | Complete message after successful processing | Abandon/defer or let lock expire; stop lock renewal on time |

### 5.1. RabbitMQ

Upon drain signal, cancel the consumer so the broker stops pushing deliveries. Previously delivered, unacked messages remain unacked. The worker finishes processing them and ACKs once results commit. If time expires before completion, NACK with requeue or close the channel so the broker requeues unacked deliveries per configuration. Account for dead-letter policies and redelivery counts to avoid infinite loops.

Prefetch caps how many unacked messages a broker can push ahead of ACKs. Setting an appropriate prefetch bounds how much in-flight work must be drained.

### 5.2. Amazon SQS

SQS uses visibility timeouts to hide messages once received by a worker. Workers stop calling `ReceiveMessage`, finish active messages, and call `DeleteMessage` after committing results. Long tasks must extend visibility timeouts before expiration. If shutting down incomplete, do not delete the message; let it reappear after visibility expires or adjust visibility intentionally so another worker picks it up sooner.

Never let visibility timeouts expire while the old worker continues executing uncontrolled; another worker could pick up the same message. Use idempotency and heartbeats/leases to mitigate concurrent execution.

### 5.3. Apache Kafka

Kafka tracks consumer progress by committed offsets per partition. During shutdown, consumers stop polling or pause partitions, finish received records, and commit offsets only after successful processing. If processing concurrently within one partition, never commit an offset ahead of an incomplete preceding record; otherwise that record may be skipped on restart.

When a consumer leaves the group, a rebalance can reassign partitions to other consumers. Handle revoke/assign callbacks per the client library, stop receiving new records, finish or cleanly cancel in-flight records, and commit offsets safely. Do not hold partitions too long and disrupt rebalances or group stability.

### 5.4. Redis Streams and pending/lock brokers

With Redis Streams consumer groups, received-but-unacked messages sit in the Pending Entries List. When a worker stops, another consumer can claim entries after an appropriate idle period. Define claim rules, verify whether the old consumer is still alive, and ensure tasks are idempotent.

With brokers using locks/leases, stop renewing once a task completes or ownership yields. If a lease expires before the handler stops, two workers can execute the same task simultaneously.

## 6. Drain deadlines and timeout ordering

Graceful shutdown must have a finite deadline. Waiting forever can hang deployments; deadlines that are too short repeatedly interrupt running tasks.

Timings to coordinate:

- `T_stop_accept`: time to stop accepting new deliveries.
- `T_drain`: time for in-flight tasks to finish or checkpoint.
- `T_cleanup`: time to close consumers, database pools, telemetry, and connections.
- `T_grace`: time the orchestrator grants before forcibly killing the process.

The target inequality is:

\[
T_{stop\_accept}+T_{drain}+T_{cleanup}<T_{grace}
\]

For example, Kubernetes grants `terminationGracePeriodSeconds: 90`. The worker budgets up to 5 seconds to cancel the consumer, 70 seconds to drain, 10 seconds to close connections, and retains a 5-second buffer. If tasks routinely take 15 minutes, simply raising the grace period arbitrarily is not viable; use checkpoints, leases, or smaller steps.

When the deadline nears expiration:

1. Ensure no new work starts.
2. Signal handlers to checkpoint or cancel at safe boundaries.
3. ACK only fully committed tasks.
4. For incomplete tasks, let the broker retry/requeue per chosen semantics.
5. Log/emit metrics on handed-off tasks and exit before receiving SIGKILL.

## 7. Deploying on Kubernetes

Kubernetes sends termination signals when Pods are deleted or replaced. Applications must trap SIGTERM, execute draining, and exit before `terminationGracePeriodSeconds` expires. If the process fails to exit in time, the container runtime forcibly terminates it.

Example Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
spec:
  replicas: 4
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
          image: registry.example.com/invoice-worker:v2
          env:
            - name: SHUTDOWN_DRAIN_TIMEOUT_SECONDS
              value: "70"
          readinessProbe:
            httpGet:
              path: /ready
              port: 8081
            periodSeconds: 5
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8081
```

This example assumes the application exposes an internal `/internal/drain` endpoint to switch the worker into DRAINING state. This endpoint must be protected from external access. When the container receives SIGTERM, the handler waits for active tasks within the configured budget. `preStop` execution counts toward the grace period; hook time is not added outside `terminationGracePeriodSeconds`.

Readiness probes can return not-ready during DRAINING to reflect worker state, but for queue consumers the critical action remains canceling/pausing the broker consumer. Readiness does not replace that step.

### 7.1. Rolling Updates and workers

When a Deployment replaces Pods via Rolling Update, calculate how many workers can stop concurrently and how much capacity remains on surviving workers. Setting `maxUnavailable` too high drops consumer capacity abruptly; `maxSurge` adds new workers, which can spike concurrency and database load.

Verify:

- Enough surviving workers remain to process the queue while old Pods drain.
- New workers do not claim the same partition/lease beyond broker rules.
- Prefetch, concurrency, and connection pools do not overload databases during surges.
- New Pods pull work only after dependencies and consumers initialize cleanly.
- Old Pods stop taking work before the grace period ends.

`PodDisruptionBudget` can limit certain voluntary disruptions via the eviction API, but does not replace in-application draining and should not be treated as a guarantee that all rollouts wait for tasks to finish. Coordinate `RollingUpdate` strategy alongside worker lifecycle logic.

### 7.2. Scale down and autoscaling

Autoscalers may shrink replica counts when queue depth drops. If a Pod running a long task is selected for scale-down, the worker still needs graceful shutdown just as during deploys. Consider scale-down stabilization windows, preferring idle Pods, or workload controller termination handling. Never rely solely on queue depth: a queue may appear empty while workers are actively processing fetched messages.

## 8. Example application drain implementation

Illustrative TypeScript example. Concrete queue adapters must implement exact semantics for your broker.

```typescript
let draining = false;
const inFlight = new Set<Promise<void>>();

async function handleDelivery(message: Message) {
  if (draining) {
    await queue.releaseForRedelivery(message);
    return;
  }

  const task = processIdempotently(message)
    .then(async () => {
      // ACK only after business results have been durably committed.
      await queue.ack(message);
    })
    .catch(async (error) => {
      await queue.retryOrDeadLetter(message, error);
    });

  inFlight.add(task);
  try {
    await task;
  } finally {
    inFlight.delete(task);
  }
}

async function shutdown(deadlineMs: number) {
  if (draining) return;
  draining = true;

  // Cancel consumer so the broker stops delivering new messages.
  await queue.cancelConsumer();

  // Wait for active handlers within the time limit.
  await waitForInFlightUntil(inFlight, deadlineMs);

  // Unfinished handlers must checkpoint or let the broker redeliver;
  // never ACK just to exit faster.
  await queue.close();
  await database.close();
}

process.on("SIGTERM", () => {
  void shutdown(Date.now() + 70_000);
});
```

This is pseudocode: `releaseForRedelivery`, `retryOrDeadLetter`, and `waitForInFlightUntil` must be implemented per broker, avoiding concurrent ACK/NACK against still-running handlers and handling ambiguous timeouts properly. In production code, ensure SIGTERM handlers run only once, handle errors when closing resources, and calculate deadlines from remaining grace periods.

## 9. Observing drain state

You cannot evaluate graceful shutdown merely by watching Pods disappear. Monitor task counts, queue state, and processing outcomes.

| Metric/log | Meaning |
|---|---|
| `worker_state` | Workers in RUNNING, DRAINING, STOPPING |
| `in_flight_tasks` | Active tasks at drain onset |
| `drain_duration_seconds` | Elapsed time from drain start to exit |
| `tasks_completed_during_drain` | Tasks finished before stopping |
| `tasks_requeued_on_shutdown` | Tasks returned to queue or left for redelivery |
| `tasks_interrupted` | Tasks interrupted or forced to checkpoint |
| `ack_after_commit_failures` | Failures ACKing after commit |
| `visibility_extension_failures` | Failures extending visibility/lease |
| `queue_depth` and `oldest_message_age` | Backlog and age of oldest waiting message |
| `redelivery_count` / `dead_letter_count` | Detects retry loops or poison messages |
| `shutdown_deadline_exceeded` | Worker failed to exit before grace period |

Logs should include worker ID, message ID or operation ID, drain state, remaining time, and checkpoint results. Do not log sensitive message payloads.

Warning signs of unsafe shutdowns:

- Pods routinely killed by SIGKILL after grace periods expire.
- Redelivery spikes during every rollout.
- Single messages triggering multiple side effects.
- Queue backlogs or oldest message age jumping during scale-down.
- Consumers losing partitions/leases while handlers keep writing data.
- Workers reporting drain complete while still receiving new messages.

## 10. Coordinating with deployment strategies

| Strategy | Impact on queue workers | What must be guaranteed |
|---|---|---|
| Recreate | Stop old worker pool then start new pool | Sufficient reserve capacity or acceptable backlog; safe drain/lease/retry |
| Rolling Update | Replace workers in batches; old and new run concurrently | Mixed-version message compatibility, safe concurrency, and proper consumer rebalances |
| Blue-Green | Two worker pools may coexist | Prevent both pools from processing duplicate workloads without clear partition/lease ownership |
| Canary | Only a subset of workers or job types runs the new version | Clear job routing, per-version error tracking, and clean fallback of queues/consumers to stable |

For workers, traffic is not necessarily split via HTTP weights. Brokers distribute messages via competing consumers, consumer groups, or partition assignments. For Canaries, route specific message types or cohorts to dedicated queues/consumer groups; avoid letting stable and canary accidentally process the same messages.

## 11. Practical walkthrough: stopping an invoice worker during Rolling Update

Suppose `invoice-worker` runs four Pods, each with concurrency 5. One Pod is processing three invoices and is about to be replaced by a new version.

**Step 1 — Initiate drain.** The Pod receives SIGTERM or its internal drain endpoint is called. The worker switches to DRAINING, readiness returns false, and it cancels the consumer to stop receiving new messages.

**Step 2 — Track in-flight tasks.** The three active invoices keep running. The worker pulls no additional messages into local buffers. Each invoice carries a stable operation ID to prevent duplicate invoicing upon retry.

**Step 3 — Complete and ACK.** For each invoice, the worker commits results to the database, writes an outbox event if notifications are needed, and then ACKs the message. ACK only after the source transaction succeeds.

**Step 4 — Handle tasks exceeding the deadline.** If one invoice stalls calling an external tax system, the worker queries status using the operation ID. If completion cannot be confirmed, save a checkpoint or let the message redeliver; never ACK blindly.

**Step 5 — Close resources.** Once in-flight hits 0 or unfinished tasks have been handled per policy, the worker closes the consumer, database pool, and telemetry client, exiting before the grace period ends.

**Step 6 — Verify post-rollout.** Check queue depth, redeliveries, duplicate invoices, oldest message age, Ready count of new Pods, and errors per version. Proceed to the next batch only when the system stabilizes.

## 12. Testing graceful shutdown

Test in staging using controlled scenarios:

1. Send SIGTERM when a worker is idle: consumer must stop intake and process must exit quickly.
2. Send SIGTERM during a short task: task completes, commits, then ACKs.
3. Send SIGTERM during a long task: worker checkpoints or yields safely before the deadline.
4. Drop broker connectivity mid-processing: verify messages redeliver without creating duplicate side effects.
5. Simulate database timeout post-commit: retries do not create second records or transactions.
6. Let visibility timeouts/leases nearly expire: verify heartbeats, extensions, and takeovers do not let two workers execute uncontrolled.
7. Scale down multiple Pods: queue retains consumer capacity and backlogs recover on schedule.
8. Force a process to overrun its exit deadline in a test environment: verify SIGKILL alerts and message recovery procedures.
9. Roll out while stable and canary coexist: verify message schema compatibility and non-overlapping ownership.

Never run destructive forced-kill tests in production without plans to contain impact and recover data.

## 13. Pre-deployment checklist for new workers

### Receiving and stopping message intake

- [ ] Worker implements explicit RUNNING/DRAINING/STOPPING states.
- [ ] SIGTERM or equivalent signal triggers drain exactly once.
- [ ] Consumer is canceled/paused before waiting on active tasks.
- [ ] Zero new messages are fetched after draining starts.
- [ ] Prefetch, batch size, and concurrency fit within drain duration.

### In-flight tasks

- [ ] ACK/Complete/Delete/offset commit executes only after durable commit.
- [ ] Long tasks implement checkpoints, heartbeats/leases, or time bounds.
- [ ] Ambiguous commit timeouts are handled via idempotency/status lookup.
- [ ] External side effects carry operation IDs or deduplication controls.
- [ ] Incomplete tasks requeue/retry safely without premature ACKs.

### Orchestrator and operations

- [ ] Grace period exceeds stop-accept, drain, and cleanup times plus margin.
- [ ] `preStop`, SIGTERM handler, and readiness coordinate properly.
- [ ] RollingUpdate/`maxUnavailable`/`maxSurge` do not starve consumer capacity.
- [ ] Autoscalers consider in-flight tasks, not just queue depth.
- [ ] Metrics exist for drain duration, in-flight tasks, redeliveries, oldest message age, and deadlines exceeded.
- [ ] Shutdown is rehearsed when idle, active, and under broker/dependency failures.

Graceful shutdown of a queue worker is the process of stopping new work intake, completing or safely handing off in-flight tasks, and only then closing the process. When ACKs are timed properly, idempotency is enforced, leases/timeouts are managed, and deadlines align with the orchestrator, rollouts and scale-downs happen without losing or duplicating work.
