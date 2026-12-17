# Draining Requests and Queues Within the Shutdown Budget

Graceful shutdown is only safe when an application stops admitting new work, gives accepted work an opportunity to finish within a finite time, handles remaining work according to an explicit policy, and closes resources only after no workers are using them. In containers, this window is bounded by the termination grace period; if requests or tasks are still running when it expires, the orchestrator may send `SIGKILL` and the process loses any opportunity to clean up.

Draining requests and draining queues are two distinct parts. Request draining waits for in-flight requests to finish and prevents new requests from entering. Queue draining decides whether queued tasks/messages will be executed, persisted, requeued, expired, or dropped in a controlled manner. Not every queue must reach zero before the process stops: durable queues can hand unprocessed items off to another consumer; in-memory queues must finish or release ownership before the process exits.

## 1. The Shutdown Budget Is an Overall Deadline

Upon receiving a stop signal, the application has a finite window to complete work. Call this final boundary the shutdown deadline. All phases must share this deadline; none may re-grant themselves a full timeout per phase.

A budget model:

~~~text
shutdown grace period
    = stop admission
    + endpoint/load-balancer propagation allowance
    + in-flight request drain
    + queue/task policy
    + resource cleanup
    + safety margin
~~~

This is a conservative budget breakdown if phases run sequentially. In practice some activities occur concurrently, such as EndpointSlice/LB updates while a `preStop` hook executes. When budgeting, sum only sequential intervals; for parallel intervals, use the latest completion point rather than double-counting.

### 1.1. Example 45-Second Grace Period

Suppose Kubernetes grants 45 seconds:

| Phase | Illustrative budget |
| --- | ---: |
| Start drain and stop admission | 1 second |
| Propagation allowance for endpoint/LB | 5 seconds |
| In-flight requests complete | 18 seconds |
| Queue/task policy | 10 seconds |
| Close clients, pools, and exporters | 5 seconds |
| Safety margin | 6 seconds |
| **Total** | **45 seconds** |

These numbers are examples. Use p99/p99.9 latency, long task processing times, broker semantics, and measured cleanup times to choose a realistic budget.

### 1.2. One Monotonic Deadline for the Entire Shutdown

Use `System.nanoTime()` to measure remaining time within the same process. Wall clocks can be adjusted by NTP or clock sync, whereas deadline durations must be monotonic. The deadline must be created when draining actually begins and preserved across subsequent shutdown callbacks; do not reset the deadline when the JVM receives `SIGTERM` if `preStop` initiated draining earlier.

~~~java
// This example assumes drain starts immediately when the grace period begins.
long shutdownDeadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(45);

long remainingNanos() {
    return shutdownDeadlineNanos - System.nanoTime();
}
~~~

Before each phase, check remaining time. Do not call `awaitTermination(30 seconds)` after spending 25 seconds in request draining if only 20 seconds of the total grace period remain.

### 1.3. Leaving a Safety Margin

Do not spend the entire grace period on business processing. Margin is needed for:
- Scheduling delays and GC pauses.
- Container runtime/orchestrator overhead.
- Hook/handler latency.
- Closing network/client resources.
- Bounded log/metrics flushing.
- Skew between signal arrival and when the application starts handling it.

Once the deadline expires, the process may be killed immediately afterward. Do not schedule cleanup at the exact final millisecond.

## 2. Termination Lifecycle in Kubernetes

When a Pod is deleted or rolled out, Kubernetes begins the termination flow:
1. The Pod enters the terminating state and endpoints are updated to stop receiving new traffic per service/endpoints mechanisms.
2. The grace period countdown starts.
3. The `preStop` hook runs if configured.
4. Once `preStop` completes, the container runtime sends `SIGTERM` to the main process.
5. The application performs graceful shutdown within the remaining time.
6. When the grace period expires, still-running processes may receive `SIGKILL`.

### 2.1. `preStop` Consumes the Same Grace Period

`terminationGracePeriodSeconds` is not waiting time after `preStop`. The grace period clock starts before the `preStop` hook executes. Thus, a `preStop` hook that sleeps 20 seconds inside a 30-second grace period leaves only roughly 10 seconds for shutdown after `SIGTERM`.

Do not configure long `preStop` delays without accounting for them in the budget. If using a hook to invoke an internal drain endpoint, that endpoint should start draining quickly and the hook should only wait for the measured propagation interval needed.

If `preStop` only waits before letting the JVM receive `SIGTERM`, the application shutdown handler must use the remaining portion of the grace period rather than re-granting the full `terminationGracePeriodSeconds`. One implementation approach is having `preStop` call an internal endpoint that starts draining and records the monotonic deadline right away; when `SIGTERM` arrives, the handler continues under that same deadline. Without an early-start endpoint, the budget configured at `SIGTERM` must subtract the maximum allowance allocated to `preStop`.

### 2.2. Endpoint Removal Has Latency

False readiness and EndpointSlice updates help stop new requests from reaching the Pod, but propagation across kube-proxy, ingress, service mesh, external load balancers, or client-side discovery may not be instantaneous.

Some requests may arrive while route caches are still updating. Therefore:
- False readiness is a discovery signal.
- An in-application admission gate is the final barrier.
- Server connectors may need to stop accepting new connections.
- Existing keep-alive/HTTP/2 connections can still send new requests or streams if the server does not handle draining.

Do not rely solely on readiness probes to guarantee zero new requests.

### 2.3. Readiness and Liveness Serve Different Roles

When draining starts:
- Set readiness to false so the Pod is no longer selected for new traffic.
- Keep liveness healthy during draining.
- Do not fail liveness merely because the application is shutting down, if doing so causes kubelet to restart the process unexpectedly.
- Health endpoints serving readiness/liveness must continue responding quickly enough during the required window.

False readiness does not mean the process has stopped running. The application still must finish requests and queues per policy.

### 2.4. PID 1 Must Forward Signals

In containers, the main process usually receives `SIGTERM`. If the entrypoint is a shell wrapper without `exec` or without proper init handling, signals may not be forwarded accurately to the JVM.

Use an exec-form entrypoint or an init process such as `tini` when needed. Verify in practice that `SIGTERM` reaches the JVM/application shutdown coordinator; do not assume based merely on the Pod entering terminating state.

## 3. Starting Drain in the Application

The application needs explicit admission states, such as `ACCEPTING` and `DRAINING`.

When transitioning to `DRAINING`:
- Reject new work.
- Do not accept more tasks into executors or in-memory queues.
- Stop producers/schedulers that spawn background tasks.
- Mark readiness false.
- Allow already-accepted requests/tasks to continue within budget.
- Record the shutdown deadline and stop reason.

### 3.1. The Admission Gate Must Be Atomic

A race occurs if one thread sees `accepting=true` while the shutdown thread sets it to `false`, and the request then increments the in-flight count after draining has started.

Checking state and registering an active request must be a single synchronized/atomic operation. For example, using a shared lock for both steps:

~~~java
final class RequestAdmission {
    private final Object lock = new Object();
    private boolean accepting = true;
    private int inFlight = 0;

    boolean tryEnter() {
        synchronized (lock) {
            if (!accepting) {
                return false;
            }
            inFlight++;
            return true;
        }
    }

    void leave() {
        synchronized (lock) {
            inFlight--;
            if (inFlight == 0) {
                lock.notifyAll();
            }
        }
    }

    void beginDrain() {
        synchronized (lock) {
            accepting = false;
            lock.notifyAll();
        }
    }
}
~~~

This is the illustrative core. Production code must ensure `leave` is called exactly once for every successful `tryEnter`, across exceptions, async completions, and cancellations.

### 3.2. Binding Ownership to the Request Lifecycle

Once the admission gate accepts a request, it counts as in-flight until:
- The response completes and the server finishes processing.
- Async callbacks finish.
- The stream is closed/cancelled.
- The request is cancelled and underlying operations have stopped using resources.

Do not decrement in-flight merely because a controller method returned if servlet async, a reactive publisher, or a background continuation is still running.

Use a wrapper/lease with idempotent completion to avoid decrementing twice when a success callback and cancellation race.

### 3.3. Deliberately Rejecting New Requests

When `DRAINING`:
- Return `503 Service Unavailable` or a status matching the contract.
- Optionally send `Retry-After` if callers can safely retry.
- Do not consume large request bodies before rejecting if the server/protocol permits early rejection.
- Do not allow unbounded client retries.
- Do not enqueue new requests merely to wait for shutdown to end.

If a request begins on a keep-alive or HTTP/2 connection, the server must apply appropriate semantics to reject new streams while allowing current streams to finish.

## 4. Draining In-Flight Requests

Request draining means waiting for the in-flight count to drop to zero or until a deadline shorter than the shutdown deadline.

### 4.1. Waiting Within a Portion of the Budget

Do not wait for requests indefinitely. Use a request drain deadline:

~~~text
requestDrainDeadline
    = min(shutdownDeadline, now + requestDrainBudget)
~~~

If a request has its own business deadline, the effective deadline is the minimum of:
- Request deadline.
- Shutdown deadline.
- Remaining phase/dependency timeout.

A request must not be allowed to extend past the shutdown deadline merely because it was accepted earlier.

### 4.2. Long-Running and Streaming Requests

Request types needing dedicated policies:
- Large uploads/downloads.
- Server-Sent Events.
- WebSockets.
- Long polling.
- HTTP/2 streaming.
- Streaming database cursors.
- Chunked response bodies.

Streams may finish if sufficient budget remains; otherwise, send terminal/close signals per protocol and release resources. Do not hold connections forever just because the request opened before draining.

### 4.3. Async and Reactive Requests

Track lifecycles to terminal signals:
- Servlet `AsyncListener` `onComplete`/`onError`/`onTimeout`.
- Reactive `Publisher` complete/error/cancel.
- `CompletableFuture` completion/cancellation.
- WebSocket close handshake.
- Callbacks from HTTP clients or database drivers.

Cancelling a `Future` or `Publisher` does not necessarily stop background operations immediately. Release connections, buffers, or semaphore permits only after the operation genuinely stops using them.

### 4.4. Requests That Cannot Complete Before the Deadline

When the request drain budget expires:
1. Stop waiting for remaining requests.
2. Issue cancellation/interruption via APIs.
3. Close/cancel streams if the contract permits.
4. Wait for workers to stop within the cleanup budget.
5. Record force-cancelled requests and still-pending resources.
6. Do not pretend a request completed if underlying work is still running.

If an operation does not support cancellation, bound its timeout up front and design dependency calls so they cannot hold the process indefinitely.

## 5. Draining In-Memory Queues

In-memory queues do not survive process termination. Every unstarted task must be handled by one of these policies:
- Finish before the deadline.
- Persist to a durable store/queue.
- Requeue to the broker/owner.
- Cancel and clean up if the task is no longer valuable.
- Drop in a controlled manner if semantics tolerate loss.

Do not assume a clean shutdown requires queues to hit zero. With a large batch backlog, trying to execute everything can exceed the grace period and trigger `SIGKILL` before cleanup.

### 5.1. Stop Producers Before Draining Consumers

If producers still submit tasks while a queue drains, the queue may never reach zero.

Sequence:
1. Close admission for new tasks.
2. Stop schedulers/periodic producers.
3. Stop message pollers or listeners from accepting more messages.
4. Wait for active producers to finish their current submit operation.
5. Drain accepted tasks.
6. Handle remaining tasks when budget expires.

Ensure callbacks cannot continue spawning new tasks during shutdown.

### 5.2. Classifying Queued Tasks

| Task type | Appropriate shutdown policy |
| --- | --- |
| Accepted request, short deadline | Complete within request drain budget or cancel |
| Durable business task | Persist/requeue for another instance to process |
| Checkpointed batch task | Save checkpoint and resume on next run |
| Cache refresh/recompute | Can be dropped if regenerable |
| Metrics/debug task | Can be dropped per policy |
| Scheduled periodic task | Stop scheduling next run |
| Mandatory cleanup task | Prioritize running within cleanup budget |
| Delayed retry task | Keep in durable retry queue or cancel per deadline |

Every task needs an owner, deadline, idempotency semantics, and cleanup rules.

### 5.3. Prioritizing by Deadline and Value

If insufficient time remains to execute every task:
- Prioritize tasks near their deadline that still have enough time to execute.
- Prioritize tasks with already-started side effects needing completion/rollback.
- Persist durable tasks that can continue on another instance.
- Drop ephemeral tasks that are no longer valuable.
- Do not prioritize strictly by FIFO if older tasks have already expired and block the queue behind them.

Priority policies must prevent starvation of critical task classes and be tested under large backlogs.

### 5.4. Bounded Queues and Byte Budgets

Track all of:
- Queue depth.
- Pending payload bytes.
- Oldest task age.
- Estimated processing time.
- Number of running tasks.
- Number of tasks eligible for persistence/requeue.

A small queue count can still hold large payloads. During draining, unprocessed payloads still retain heap/direct memory; persisting or dropping must release references/reservations via the proper owner.

## 6. Draining Executors in Java

`ExecutorService` has two key steps:
- `shutdown()`: stops accepting new tasks while letting submitted tasks continue running.
- `shutdownNow()`: requests interruption of active workers and returns unstarted tasks from the queue.

`shutdownNow()` does not guarantee running tasks have stopped. Nor does it automatically clean up resources owned by unstarted `Runnable`s.

### 6.1. Deadline-Bounded Shutdown Pattern

~~~java
executor.shutdown();

long remaining = shutdownDeadlineNanos - System.nanoTime();
if (remaining > 0
        && executor.awaitTermination(
                remaining, TimeUnit.NANOSECONDS)) {
    return;
}

List<Runnable> neverStarted = executor.shutdownNow();
cleanupNeverStartedTasks(neverStarted);
~~~

This is an illustrative structure. Real code must handle `InterruptedException`, preserve interrupt status, and recompute remaining time after each phase. Do not pass a fixed fresh timeout into `awaitTermination` if the overall deadline is nearly exhausted.

### 6.2. Tasks Returned from `shutdownNow()`

Returned `Runnable`s are unstarted tasks. If they hold:
- `ByteBuf` or direct buffers.
- File handles.
- Connection leases.
- Semaphore permits.
- Byte reservations.
- Temporary files.
- Native resources.

the owner must clean them up or persist/requeue them. Never ignore the returned list.

If task wrappers hold resource ownership, provide an idempotent `cancelBeforeStart`/`cleanupBeforeRun` method so cleanup runs exactly once.

### 6.3. Running Tasks Must Clean Up Themselves

`shutdownNow()` normally sends interrupts to workers. Tasks must:
- Check interruption or cancellation tokens.
- Use timeouts for blocking I/O.
- Cancel queries/requests via appropriate APIs.
- Clean up in `finally` after operations stop.
- Never swallow `InterruptedException` and keep running as if nothing happened.

Do not close resources from the shutdown thread while workers are still using them.

### 6.4. Do Not Block Indefinitely in Shutdown Hooks

Shutdown hooks run within the grace period and may contend with other hooks. Hooks should coordinate phases, use the shared deadline, and avoid unbounded waits. If a framework already manages graceful shutdown, integrate into the framework lifecycle rather than creating a parallel hook that could close resources in the wrong order.

## 7. Durable Queues and Message Brokers

With durable queues, the goal is ensuring incomplete messages remain processable after the instance stops.

### 7.1. Stop Receiving New Messages

When draining:
- Stop polling or cancel consumer subscriptions.
- Pause partitions/consumers if supported by the broker.
- Do not increase prefetch.
- Wait for active callbacks to reach terminal states.
- Keep connections/channels open long enough to ack/nack or commit outcomes.
- Close the broker client only after deciding the fate of unprocessed messages.

### 7.2. Ack After Side Effects Complete

Do not ack messages before business operations are durably committed, unless the system has another protocol guarantee.

If shutdown occurs:
- Side effect committed and not yet acked: the broker may redeliver; consumers need idempotency/deduplication.
- Side effect not committed: roll back/cancel and let the message redeliver.
- Commit outcome uncertain: use idempotency keys or reconciliation before reprocessing.

Acking early to shrink unacked counts risks losing messages if the process is killed right after.

### 7.3. RabbitMQ

For RabbitMQ:
- Cancel the consumer to stop new deliveries.
- Wait for in-flight messages to finish within budget.
- Ack after successful processing.
- Nack/requeue or allow unacked messages to requeue when the channel/connection closes per policy.
- Ensure consumers are idempotent since redelivery can occur.

Do not immediately requeue a poison message in a tight loop during shutdown; use appropriate retry policies, delay queues, or dead-lettering.

### 7.4. Kafka

For Kafka:
- Stop fetching new batches and pause partitions when draining begins.
- Finish in-flight records within the allotted time.
- Commit offsets only up to the contiguous position successfully processed per partition.
- Do not commit past still-processing or incomplete records.
- Handle rebalance/revoke callbacks within deadlines.
- If time runs out, let records be re-read after rebalance/restart and ensure consumers are idempotent.

When processing concurrently within a partition, you cannot commit a higher offset just because a later record finished before an earlier one. Track the contiguous completed offset.

### 7.5. SQS and Visibility Timeouts

For queues using visibility timeouts:
- Stop receiving new messages.
- Complete or cancel in-flight messages.
- Delete only after side effects complete.
- If incomplete, let visibility timeout expire or adjust per policy so messages become deliverable again.
- Ensure idempotency because duplicate delivery can occur.

Do not delete messages merely to clear backlog during shutdown.

### 7.6. Durable Backlogs Do Not Need to Drain to Zero

With multiple replicas, a stopping instance does not need to process the entire queue backlog. It must stop taking new work and finish or safely hand off already-received messages. Remaining durable backlog will be processed by other consumers.

Attempting to drain the whole broker backlog can prolong one instance's shutdown, contend with new replicas, and spike downstream load.

## 8. Estimating Queue Drain Within Budget

Queue draining should rely on actual completion throughput and remaining time, not queue depth alone.

### 8.1. Rough Estimate

For relatively homogeneous tasks:

~~~text
estimated drain time
    ≈ pending task count
      / effective completion rate
~~~

With 600 tasks, 20 workers, and 200 ms average per task, theoretical throughput is:

~~~text
20 / 0.2 = 100 tasks/second
600 / 100 = 6 seconds
~~~

This is an idealized estimate. Tail latency, downstream quotas, task dependencies, queue scheduling, and cleanup can make actual duration longer.

### 8.2. Use Percentiles and Deadlines

Do not use average duration alone. Estimate using p95/p99, active worker counts, and downstream capacity. If tasks carry individual deadlines, drop or persist expired tasks rather than running them merely to drive queue depth to zero.

### 8.3. Do Not Increase Concurrency Unboundedly During Shutdown

Adding workers to drain faster can:
- Overload database/HTTP dependencies.
- Increase pending connections.
- Increase CPU and memory pressure.
- Slow live requests on other instances.
- Trigger retry amplification.

Maintain bulkheads and downstream quotas throughout shutdown. You may prioritize cleanup/durable commit tasks, but never exceed dependency capacity.

### 8.4. Separate Queue Budgets by Type

A shutdown budget may split across:
- HTTP in-flight requests.
- Business task queues.
- Broker unacked messages.
- Scheduled/maintenance tasks.
- Cleanup/flush queues.

Each queue has a different policy. Do not let a batch queue exhaust time reserved for requests or mandatory cleanup.

## 9. Ownership-Ordered Shutdown

Close resources according to the dependency graph. Producers must stop before consumers; consumers/workers must finish before the dependencies they use are closed.

A general sequence:
1. Mark readiness false.
2. Close admission for new requests/tasks.
3. Stop ingress/listeners/pollers from accepting new work.
4. Stop scheduled producers and retry schedulers.
5. Wait for in-flight requests and tasks to finish within budget.
6. Drain or persist/requeue remaining queues.
7. Cancel unfinishable tasks and clean up unstarted items.
8. Wait for workers to stop using dependencies.
9. Shut down executors in dependency order.
10. Close HTTP/JDBC/broker clients, connection pools, and native resources.
11. Flush telemetry within remaining budget.
12. Record shutdown outcome and exit before the hard deadline.

### 9.1. Keep Dependencies Alive Until Workers Stop

Do not close the JDBC pool while tasks still run queries. Do not close the HTTP client while workers still read response bodies. Do not release `ByteBuf` while callbacks still parse data. Do not shut down downstream executors while upstream tasks can still submit continuations into them.

Stop producers/upstream first; keep downstream executors and resources alive until upstream quiesces. Only then drain and close downstream.

### 9.2. Shared Resources Need Clear Owners

Components merely borrowing an injected executor/client must not shut down the shared resource themselves. Only the application lifecycle owner closes it after all consumers stop.

Each resource should specify:
- Owner.
- Borrowers.
- Ownership transfer conditions.
- Release timing.
- Behavior when a task is cancelled before running.
- Behavior during process shutdown.

## 10. Deadline Propagation and Cancellation

The shutdown deadline is the parent deadline of every running request/task. Once shutdown starts, remaining operation budgets must be capped by the shutdown deadline.

~~~text
effective operation deadline
    = min(original operation deadline, shutdown deadline)
~~~

Before each phase:
- Check remaining time.
- Cap connect/read/query timeouts to what remains.
- Do not start retries if insufficient time remains.
- Do not start queued tasks when the drain budget is gone.
- Send cancellation early enough before the hard deadline to allow cleanup.

Cancellation requires cooperation:
- Interrupt workers when APIs support it.
- Invoke cancel/close on HTTP requests, JDBC statements, or broker operations.
- Stop producers from emitting further work.
- Wait for workers to actually stop.
- Clean up in the last owner using the resource.

Caller timeouts or `Future.cancel` alone do not prove the underlying operation stopped.

## 11. Spring Boot and Server Graceful Shutdown

Frameworks may support graceful shutdown, but lifecycle phases and version specifics must be understood.

Example Spring Boot configuration on versions supporting graceful shutdown:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

Different Spring Boot versions may have different defaults and semantics. Check documentation for the exact version, embedded server, and lifecycle beans in use.

Verify:
- Readiness flips false when shutdown starts.
- Server stops accepting new requests per connector behavior.
- In-flight requests get bounded time to complete.
- Async/reactive requests are tracked to terminal states.
- Lifecycle timeouts do not exceed remaining Kubernetes grace period.
- Executor/client beans close in the right order.

Do not configure a 30-second framework phase timeout if Kubernetes only has 20 seconds of grace period left after `preStop`.

## 12. Observability for Shutdown Draining

Each phase needs metrics and logs showing whether the process is draining or stuck.

### 12.1. Metrics

Monitor:
- `shutdown_started_total`.
- `shutdown_phase_duration_seconds` per finite phase.
- `shutdown_deadline_remaining_seconds`.
- `shutdown_forced_total`.
- `requests_in_flight`.
- `requests_rejected_during_drain_total`.
- `requests_cancelled_during_shutdown_total`.
- `executor_active_tasks`.
- `executor_queue_depth` and `queue_bytes`.
- `tasks_completed_during_shutdown_total`.
- `tasks_cancelled_before_start_total`.
- `tasks_persisted_or_requeued_total`.
- `broker_unacked_messages`.
- `broker_poll_paused`.
- `connection_pool_active`/`pending`.
- `resource_cleanup_failures_total`.
- `shutdown_flush_failures_total`.

Do not place request IDs, task IDs, or message IDs in metric labels. Use logs/traces to trace individual operations.

### 12.2. Per-Phase Logs

Record:
- When the shutdown signal arrived.
- Shutdown deadline and grace period.
- Readiness/admission state transitions.
- In-flight counts at each phase.
- Queue depth/age/bytes.
- Completed, cancelled, persisted, or requeued tasks/messages.
- Executor termination outcomes.
- Dependency close outcomes.
- Remaining time before each phase.
- Reason for forced shutdown if triggered.

Use structured fields and UTC timestamps. Never log sensitive payloads or credentials.

### 12.3. Alerts and Runbooks

Alert when:
- Shutdown phases frequently exceed budget.
- Pods receive `SIGKILL` after graceful shutdown attempts.
- Queued tasks are lost or cleanup failures increase.
- Broker unacked messages fail to decrease or redelivery spikes abnormally.
- Request draining frequently times out.
- Connection pools are closed while borrowers remain.

Runbooks should pinpoint stuck phases, queue/resource owners, and safe remediation steps.

## 13. Testing Graceful Shutdown

Do not test only the happy path. Test:
- Zero traffic.
- Short requests and requests near the deadline.
- Streaming/async requests.
- HTTP keep-alive and new HTTP/2 streams.
- Requests arriving right as readiness turns false.
- Full executor queues.
- Interrupted running tasks.
- Queued tasks holding resources before starting.
- Producers submitting during shutdown.
- In-flight and unacked broker messages.
- Kafka partition revocation with concurrent record processing.
- Slow databases or pending connection acquires.
- Shutdown when disk is nearly full.
- Slow `preStop` hooks.
- `SIGTERM` delivery to PID 1.
- Grace period expiration and forced termination.

### 13.1. Verify No New Work Is Accepted

After admission closes:
- New requests are rejected quickly.
- In-flight count does not increase.
- New tasks are not enqueued.
- Broker pollers do not receive new messages.
- Scheduled producers do not trigger subsequent runs.

### 13.2. Verify No Work Is Lost

For durable work:
- Messages with committed side effects are properly acked/committed.
- Uncommitted messages are redelivered.
- Offsets do not advance past unprocessed records.
- Retries/deduplication prevent duplicate side effects.
- Persisted/requeued queue items have clear ownership and deadlines.

### 13.3. Verify Exactly-Once Cleanup

For unstarted tasks:
- Cleanup hooks run exactly once.
- Byte reservations and permits are released.
- Temporary files are deleted or ownership transferred.
- Buffers are not double-released.

For running tasks:
- Workers stop before resources are closed.
- Connections/streams are not released while I/O still uses them.
- Interrupt status is properly preserved.
- Cleanup failures are recorded.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Spending the whole grace period on request drain | No time left to close resources | Split the budget and keep a safety margin |
| Assuming `preStop` sits outside the grace period | `SIGKILL` arrives before cleanup | Count `preStop` inside the termination grace period |
| False readiness only | Requests still arrive via existing routes/connections | Add an in-application admission gate |
| Closing listeners without tracking async work | Workers keep using clients/resources | Track through terminal completion |
| Draining queues to 0 at all costs | Shutdown exceeds deadline | Persist/requeue/drop per semantics |
| Producers keep submitting during drain | Queues never empty | Stop producers before consumer drain |
| `shutdownNow` then ignoring returned `Runnable`s | Payloads/permits/leases leak | Clean up or transfer unstarted tasks |
| Treating interrupt as operation stopped | Closing resources while workers still use them | Wait for cancellation completion |
| Acking messages before side effects | Work lost when process is killed | Ack after durable completion |
| Committing Kafka offsets past unfinished records | Unprocessed records lost | Commit contiguous completed offsets |
| Closing pools before executors | Workers use closed resources | Drain workers then close dependencies |
| Increasing concurrency to drain faster | Overloads downstream | Maintain bulkheads and capacity limits |
| Shutdown hooks waiting indefinitely | Killed by `SIGKILL` mid-cleanup | Use the shared deadline |
| Ignoring async callbacks/continuations | New tasks appear after queue drain | Stop upstream and keep downstream alive |
| No shutdown metrics | Cannot tell which phase consumes time | Per-phase metrics/logs |

## 15. Request and Queue Drain Checklist

- [ ] Know the workload's actual termination grace period.
- [ ] Count `preStop` within the same grace period.
- [ ] Maintain one shared monotonic shutdown deadline.
- [ ] Include a safety margin for scheduling and cleanup.
- [ ] Set readiness false before draining requests.
- [ ] Close the application admission gate atomically.
- [ ] Define policies for existing keep-alive/HTTP/2/streaming requests.
- [ ] Track async/reactive requests to terminal states.
- [ ] Cap request deadlines at the shutdown deadline.
- [ ] Stop producers, schedulers, and broker pollers before draining queues.
- [ ] Define complete/persist/requeue/cancel/drop policies for in-memory queues.
- [ ] Preserve ack/commit/idempotency semantics for durable queues.
- [ ] Commit Kafka offsets only up to contiguously completed positions.
- [ ] Clean up unstarted tasks returned from `shutdownNow`.
- [ ] Ensure running tasks stop and clean up before closing resources.
- [ ] Keep dependencies alive until the last borrower stops.
- [ ] Allow only the owner to shut down shared executors/clients.
- [ ] Capture sufficient shutdown metrics, logs, and runbooks.
- [ ] Test bursts, full queues, broker redelivery, and grace period expiration.

Graceful shutdown does not mean trying to finish every existing piece of work. It means stopping new intake, using one overall deadline to finish what can be finished, and handing off or cancelling the rest according to each queue's semantics. When request draining, queue policies, cancellation, ownership, and resource closing share a single shutdown budget, a process can stop orderly without holding connections/buffers indefinitely, without acking uncommitted work, and without having cleanup cut off by a hard deadline.
