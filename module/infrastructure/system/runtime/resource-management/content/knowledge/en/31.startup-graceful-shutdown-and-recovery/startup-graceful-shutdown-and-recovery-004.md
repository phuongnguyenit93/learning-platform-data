# Stopping New Work Admission Before Reclaiming Resources

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeout, and load-limit lifecycles; and monitor JVM/container metrics to resolve bottlenecks or leaks. A service cannot safely close resources while still accepting new requests or spawning background tasks during shutdown. Graceful shutdown starts by stopping admission, then completing or cancelling accepted work in a controlled manner, and only then releasing the resources they use.

This sequence protects in-flight requests, prevents mid-stream connection/stream closure errors, avoids enqueuing tasks into stopped executors, and minimizes lost work during rolling deployments or node terminations. It also requires a finite deadline: if draining runs indefinitely, the orchestrator will eventually force-kill the process.

## 1. Why Must Work Admission Stop Before Closing Resources?

Suppose a request is reading a response from a database connection pool. If shutdown closes the pool before stopping request intake, new requests may still enter the service yet fail to borrow connections; existing requests may fail mid-transaction. Similarly, closing an HTTP client while an executor still holds tasks causes running tasks to fail or leaves resources in an indeterminate state.

Ownership principles:

- Do not issue new leases after the admission gate closes.
- Do not reclaim resources that running operations still hold permission to use.
- Stop producers before shutting down the queues/executors they submit tasks into.
- Keep dependency clients/pools open while already-accepted requests still need them.
- Once draining completes or the deadline expires, cancel remaining work, clean up via the proper owner, and then close shared resources.

## 2. Service Lifecycle States

A service can model its lifecycle with these states:

| State | Meaning | Admission |
|---|---|---|
| STARTING | Initializing config, clients, pools, listeners, and warm-up | Not accepting production traffic |
| READY | Dependencies and handlers ready | Accepting new work within quota |
| DRAINING | Draining from traffic and stopping new producers | Rejecting new root operations |
| STOPPING | Finishing remaining tasks and closing resources | Not accepting new work |
| TERMINATED | Resources closed, process exiting/exited | Not accepting |

Transitions must be unidirectional and idempotent. Multiple signals may trigger shutdown concurrently, such as SIGTERM, an admin drain endpoint, a health controller, or a test harness; only one coordinator is permitted to execute the initial transition.

## 3. Overall Shutdown Sequence

```text
READY
  |
  v
Mark readiness = NOT_READY
  |
  v
Close local admission gate / stop accepting ingress
  |
  v
Deregister from load balancer / service discovery
  |
  v
Stop schedulers, producers and new broker intake
  |
  v
Drain in-flight requests and accepted child tasks
  |
  v
Stop executor submissions and drain bounded queues
  |
  v
Cancel/cleanup work that exceeds drain deadline
  |
  v
Close downstream clients, pools, files and buffers
  |
  v
Flush telemetry/logs and terminate
```

This is a logical order; some steps may run in parallel if ownership does not depend on each other. The essential point is that all sources generating new work must be blocked before the resources they require are closed.

## 4. Readiness and Liveness Have Distinct Roles

Readiness answers whether the service should receive new traffic. When draining begins, readiness should transition to NOT_READY so endpoint controllers/load balancers gradually stop routing traffic to the instance.

Liveness answers whether the process is still alive and capable of self-recovery. During draining, liveness is normally kept healthy so the orchestrator does not restart the process while it finishes valid requests. Once shutdown reaches completion, the process exits cleanly per its lifecycle.

Do not use liveness failures to signal draining if doing so causes the orchestrator to kill the instance immediately. Readiness is the traffic-removal signal; a local admission gate is the final barrier because load balancer/service discovery propagation has latency.

## 5. Closing Process-Local Admission to Handle Races

Changing readiness alone is insufficient. While the endpoint controller updates routing, requests may still reach the instance. Handlers must therefore check a local admission gate before taking ownership of an operation.

The gate must combine checking the state and incrementing the in-flight counter within the same critical section. If code checks an `accepting` flag and increments the counter separately, shutdown can close the gate in between, missing the newly admitted request.

### AdmissionGate Example

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class AdmissionGate {
    private boolean accepting = true;
    private int activeOperations;

    synchronized Lease tryEnter() {
        if (!accepting) return null;
        activeOperations++;
        return new Lease(this);
    }

    synchronized void stopAccepting() {
        accepting = false;
        notifyAll();
    }

    synchronized boolean awaitEmpty(Duration timeout)
            throws InterruptedException {
        long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("drain timeout is too large", tooLarge);
        }
        if (timeoutNanos < 0 || timeoutNanos > TimeUnit.HOURS.toNanos(1)) {
            throw new IllegalArgumentException("invalid drain timeout");
        }
        long deadline = System.nanoTime() + timeoutNanos;
        while (activeOperations > 0) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) return false;
            TimeUnit.NANOSECONDS.timedWait(this, remaining);
        }
        return true;
    }

    private synchronized void leave() {
        if (activeOperations <= 0) {
            throw new IllegalStateException("admission lease underflow");
        }
        activeOperations--;
        if (activeOperations == 0) notifyAll();
    }

    static final class Lease implements AutoCloseable {
        private final AdmissionGate owner;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(AdmissionGate owner) { this.owner = owner; }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.leave();
        }
    }
}
```

The handler acquires a lease before starting a root operation and closes it in `finally` or `try-with-resources`. If the root operation spawns asynchronous child tasks, ownership of the operation scope must be retained until every child task finishes; child leases can be issued from the active scope and the root scope released only when the entire work tree completes. Because `stopAccepting()` and `tryEnter()` share the same monitor, there is a single linearization point: an operation is either accepted before the gate closes or rejected afterward.

The example caps the timeout at one hour so monotonic deadline arithmetic cannot overflow in the sample. Production code must validate timeouts against actual shutdown budgets and handle `Duration` overflow.

## 6. Root Operations and Child Tasks

Closing admission does not mean internal tasks already serving an older request must be rejected. An admitted request may need to spawn child tasks to finish its work, such as reading multiple shards or processing a response.

Distinguish:

- **Root operation:** a new external request, event, or job; rejected once draining begins.
- **Child operation:** work spawned by an already-accepted root operation; allowed to proceed while deadline and resource budget remain.
- **Background producer:** schedulers, polling loops, or consumer intake generating new root work; must stop creating new work.

Child tasks should be attached to an operation context/lease so the coordinator knows they still exist. Do not allow child tasks to spawn unbounded chains of work during drain; deadlines and child-task budgets still apply.

## 7. Readiness Propagation and Load Balancer Draining

The process of removing an instance from traffic typically includes:

1. Transitioning readiness to NOT_READY.
2. Stopping root request acceptance in-process to handle late-arriving requests.
3. Updating service discovery/endpoint registration per platform mechanisms.
4. Waiting a bounded propagation interval if infrastructure requires update time.
5. Continuing to serve admitted requests until drained or deadline expiration.

Do not assume every load balancer stops routing immediately upon readiness changes. Keep-alive connections, HTTP/2 streams, proxy retries, or client-side endpoint caches may remain active. The admission gate must return an appropriate response for late-arriving new requests.

For HTTP APIs, typically return a retryable overload/shutdown error like 503 and close/avoid reusing the connection per server contract. Only send `Retry-After` when a sensible retry window exists; clients still need backoff and jitter. For streaming protocols, send appropriate close/drain signals rather than assuming a conventional HTTP response.

## 8. HTTP Keep-Alive, HTTP/2, and WebSockets

Stopping new connections does not mean all requests have stopped:

- HTTP/1.1 keep-alive connections can send subsequent requests over existing sockets.
- HTTP/2 can open new streams on already-established connections.
- WebSockets can maintain long-lived sessions and keep sending messages.
- gRPC streams may still be transmitting data or awaiting the next message.

The server needs mechanisms to stop accepting new requests/streams and send protocol-level close/drain signals where supported, while letting active streams finish within the deadline. For WebSockets or infinite streams, define a dedicated policy: send close frames/statuses, enforce a session-close deadline, and let clients reconnect to another instance.

## 9. Stopping Producers Before Draining Consumer Queues

Producers can be:

- Scheduled jobs and periodic refreshes.
- Message broker consumers/pollers.
- Internal event listeners.
- Retry schedulers and delayed task publishers.
- Cache refreshes, prefetches, or background maintenance.
- HTTP request handlers spawning child tasks.

Before shutting down the executors receiving these tasks, stop new triggers from schedulers/pollers/producers. If a producer continues submitting while an executor shuts down, rejections will occur; if a queue keeps receiving tasks, draining may never finish.

For already-accepted requests, allow necessary continuations to finish. Once all root operations have ended or the deadline has expired, close the ability to spawn new child tasks.

## 10. Message Brokers: Pause Intake, Process, and Ack at the Right Time

For consumers, shutdown should:

1. Pause/stop fetching or lower prefetch so no new messages arrive.
2. Track messages already fetched and in progress.
3. Complete processing within the drain deadline if possible.
4. Ack only after work reaches durable completion under the delivery contract.
5. Leave incomplete messages at process stop to be redelivered/requeued per broker semantics.

Do not ack before committing merely to shrink backlog. That risks losing messages if the process is killed before side effects become durable. Conversely, do not hold in-flight messages indefinitely; timeouts and redelivery policies must prevent poison-message loops.

## 11. Executor Shutdown: Stop Submissions Then Drain

An executor needs a clear lifecycle owner. After producers have stopped:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

executor.shutdown();
boolean drained = executor.awaitTermination(remainingNanos,
    TimeUnit.NANOSECONDS);

if (!drained) {
    List<Runnable> neverStarted = executor.shutdownNow();
    for (Runnable task : neverStarted) {
        if (task instanceof DiscardableTask) {
            ((DiscardableTask) task).discard();
        }
    }
}
```

`shutdown()` rejects new tasks while letting already-submitted tasks continue running. `awaitTermination()` waits up to a bounded duration. `shutdownNow()` attempts to interrupt active workers and returns tasks that never started; it does not guarantee running tasks stop immediately.

Tasks returned from the queue must clean up payloads, byte reservations, timers, or permits per the ownership contract. Tasks already dequeued by workers must clean up themselves in `finally` when they actually stop. Do not release a running task's buffers from the shutdown thread.

## 12. Ephemeral Queues and Durable Queues

Not all queues share the same drain policy:

| Queue type | On shutdown |
|---|---|
| In-memory ephemeral | Drain within budget; expired tasks can be discarded with cleanup |
| Regenerable in-memory queue | Drop/coalesce per semantics and record metrics |
| Durable broker queue | Stop new fetches; leave unacked messages for redelivery |
| Persistent job store | Mark state/requeue per transaction and lease |
| Retry/delay queue | Stop new schedules; preserve or cancel retries per deadline/idempotency |

Do not offload backlog to other memory by serializing everything while the container is low on memory. If handoff is needed, use durable storage with quotas and explicit ownership/lease mechanisms.

## 13. In-Flight Requests Need a Drain Deadline

Do not wait indefinitely for requests to finish. Once drain starts, each operation must know its remaining time:

- Do not start new downstream calls if insufficient deadline remains.
- Allow nearly finished transactions/responses time for cleanup.
- Cancel optional fan-out or enrichment when preserving core SLOs.
- When the drain budget expires, cancel operations per contract.
- Do not release resources while workers or transports are still using them.

The total drain deadline must be shorter than the orchestrator's termination grace period so time remains for cleanup and process exit.

## 14. Calculating the Shutdown Budget

A sequential budget can be estimated as:

\[
T_{shutdown} = T_{deregister} + T_{producerStop} + T_{inflight} + T_{queue} + T_{cleanup} + T_{safety}
\]

Example 45-second grace period:

| Phase | Illustrative budget |
|---|---:|
| Readiness/deregistration propagation | 5 s |
| Stop producers and consumer intake | 3 s |
| Drain requests and accepted child tasks | 20 s |
| Drain executor queues | 8 s |
| Close pools/files and flush telemetry | 5 s |
| Safety margin | 4 s |
| **Total** | **45 s** |

This is a planning example. If phases run concurrently, compute the critical path and resource dependencies instead of mechanically summing everything. Always leave a safety margin for scheduling jitter, hook execution, and process exit.

## 15. Use Monotonic Time for Drain Deadlines

Within a single process, use `System.nanoTime()` to measure elapsed time and calculate remaining budget. Do not use `currentTimeMillis()` for timeouts since wall clocks can jump.

Do not pass `nanoTime` values to other processes. When draining across multiple services, propagate relative timeouts or absolute deadlines per protocol contract; each process constructs a local monotonic deadline.

## 16. When the Drain Deadline Expires

When time expires, the coordinator must act according to workload semantics:

- Cancel remaining running requests/futures/RPCs.
- Interrupt workers if tasks support cooperative interruption.
- Invoke cancellation APIs on HTTP/database clients where available.
- Stop consumers and allow unacked messages to be redelivered.
- Discard unstarted tasks in in-memory queues and release reservations.
- Wait a short, bounded time for cleanup of resources still held by workers.
- After the safety deadline, allow the orchestrator to force-stop the process per policy.

Interruption does not guarantee native calls or all blocking I/O stop immediately. Tasks must check interruption/cancellation; connections/streams need appropriate cancel/close APIs. Never release resources while a consumer might still access them.

## 17. Closing Downstream Pools After Their Users Have Stopped

HTTP clients, JDBC pools, Redis clients, broker producers, and object-storage clients are typically shared resources. Close them only after:

- Ingress has stopped accepting root work.
- Producers/schedulers have stopped.
- In-flight requests/child tasks have drained or been cancelled.
- Executors hold no tasks capable of using the client.
- Message consumers have stopped processing per contract.

Closing a pool early causes running requests to hit connection-closed errors, transaction rollbacks, or callback failures. If a client has its own background event loop, close it after operations finish and before process exit.

## 18. Reclaiming Resources in Dependency Order

Resource graphs typically reflect dependency relationships:

```text
HTTP ingress / broker intake / scheduler
              |
              v
       Request handlers
              |
              v
       Executors / workers
          |         |
          v         v
      JDBC pool   HTTP client
          |         |
          v         v
       Database  Downstream APIs

Logs / metrics / tracing remain available until work and cleanup finish.
```

Shutdown normally reverses initialization order: stop ingress/producers first, drain handlers/workers, then close clients/pools, and finally flush telemetry/logging. If resource A depends on B, do not close B while A may still call it.

## 19. Cleanup Ownership and Idempotency

Every resource needs a single owner or an explicit sharing contract:

- Admission leases are closed exactly once.
- Connection leases return to the pool after the query/request truly stops.
- Streams/channels/files are closed by the lifecycle-owning component.
- Direct buffers are released according to reference-count contracts.
- Timers/futures/callbacks are cancelled or detached.
- Temporary files are deleted or transferred per durability policy.

Shutdown may be invoked multiple times or interrupted mid-way. Cleanup should be idempotent: closing an already-closed resource must not corrupt state; cleanup errors are recorded without blocking other independent resources from closing.

Do not use a catch-all that swallows exceptions without metrics/logs. Record cleanup errors by resource class and proceed with remaining safe cleanup.

## 20. JVM Shutdown Hooks

Java supports registering hooks:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    lifecycleCoordinator.beginDrain();
}, "graceful-shutdown"));
```

Shutdown hooks run when the JVM initiates shutdown via supported mechanisms such as SIGTERM/SIGINT or `System.exit()`. Hooks can execute concurrently; ordering across multiple hooks is not guaranteed. Therefore, register one well-ordered coordinator rather than multiple independent hooks closing dependencies.

Hooks do not run on SIGKILL, `Runtime.halt()`, severe crashes, or host power loss. Hooks must have a deadline and never wait indefinitely. Avoid calling `System.exit()` inside hooks and avoid depending on thread pools shut down earlier.

If a hook merely triggers an asynchronous drain start and returns immediately, the JVM may exit before draining finishes. The hook/coordinator must await completion within the allocated shutdown window, or the framework lifecycle must ensure the JVM waits for that phase.

## 21. Framework Lifecycles and Bean/Component Ordering

Frameworks such as Spring, servlet containers, Netty, or gRPC servers have their own lifecycle callbacks. Configure and verify ordering:

- Server stops accepting new connections/requests.
- Readiness transitions to not-ready.
- Message listener containers pause/stop.
- Schedulers stop triggering.
- Executors drain tasks.
- Clients/pools close last.

Do not assume every framework automatically coordinates resources according to the application's dependency graph. Verify lifecycle owners, phases/orders, and real timeouts via integration tests. Never allow two components to co-own and close a shared client in conflicting orders.

## 22. Kubernetes Termination Lifecycle

In Kubernetes, when a Pod is terminated, kubelet executes a termination flow with a grace period. A `preStop` hook, if configured, runs before the container receives the stop signal, and its duration counts toward the termination grace period. The runtime then sends the stop signal (usually SIGTERM per image/runtime config); when the grace period expires, remaining processes may receive SIGKILL.

Design considerations:

- Set `terminationGracePeriodSeconds` larger than the measured total drain/cleanup budget.
- Use readiness to remove the Pod from Service endpoints.
- The application must still close its local admission gate because routing propagation is not instantaneous.
- `preStop` can call a drain endpoint if coordination is needed, but do not use arbitrary sleeps in place of observable state transitions.
- Leave time for `preStop`, endpoint propagation, draining, cleanup, and exit.
- Check sidecar/container lifecycles if a proxy needs its own drain time.

Do not assume false readiness immediately terminates all traffic on existing connections. HTTP/2, keep-alive, and proxy connections may require protocol-specific draining.

## 23. Docker and systemd

`docker stop` typically sends a stop signal to the container's process and waits for a timeout before force-killing; the stop timeout configuration must match the application's drain budget. PID 1 must receive and forward signals properly; shell wrappers that do not `exec` the application can break signal handling.

With systemd, `TimeoutStopSec` bounds stop duration; `KillSignal` and the final kill policy dictate behavior when a service fails to stop in time. Inspect the service unit and process tree to ensure the JVM receives SIGTERM.

In every environment, the orchestrator timeout must exceed the application drain deadline plus cleanup/safety margins. If the orchestrator kills before the app finishes, shutdown hooks cannot save the process.

## 24. Graceful Shutdown Does Not Mean Waiting Forever

Indefinite draining causes problems:

- Deployment rollouts hang.
- Pods/VMs are not released.
- Long requests or infinite streams hold connections/pools.
- Retries/background tasks keep generating work.
- The orchestrator ultimately kills the process anyway without a cleanup plan.

Set deadlines based on SLOs and workload semantics. Interactive requests have short deadlines; batch jobs may need handoff/durable checkpoints; WebSockets need close/reconnect policies; transactions that cannot safely commit roll back per contract.

## 25. Background Schedulers and Periodic Jobs

Schedulers must stop new triggers before closing executors or resources used by jobs:

1. Disable scheduling triggers or cancel periodic futures.
2. Prevent the next execution from being enqueued.
3. Let running jobs complete within budget or cancel them.
4. Persist checkpoints/leases if jobs are resumable.
5. Close the scheduler and dependencies after jobs terminate.

Do not just call `shutdown()` on a scheduler and assume all periodic tasks are done. Check the semantics of `ScheduledExecutorService`, framework schedulers, and running tasks.

## 26. Message Consumers and Offsets/Acks

Consumer draining must preserve delivery semantics:

- Pause fetch/poll and reduce prefetch before closing worker pools.
- Complete or cancel in-flight messages.
- Commit offsets/acks after durable side effects per contract.
- Uncommitted messages must remain redeliverable.
- Idempotency/deduplication handles cases where side effects succeeded but the ack was not sent in time.
- On deadline expiration, let the broker redeliver or route to retry/dead-letter states per policy.

Do not commit a higher offset when an earlier message has not finished if broker semantics would treat earlier messages as processed. With partitioned logs, understand commit ordering and in-flight concurrency.

## 27. Task Queues and Task Ownership During Shutdown

Queued tasks may hold payloads, buffer reservations, deadlines, and callbacks. When an executor shuts down:

- Completed tasks: workers release resources in `finally`.
- Unstarted drained tasks: transfer/requeue or discard per durability contract.
- Tasks returned by `shutdownNow()`: clean up tokens/payloads if no longer running.
- Expired tasks: discard early and record the reason.
- Tasks with child tasks: wait for children to finish or cancel per operation scope.

Do not wipe a queue by calling `clear()` directly if each task requires a cleanup callback. Provide an abstraction so tasks discard/release ownership themselves.

## 28. Observability for the Drain Lifecycle

Track the following metrics:

| Metric | Meaning |
|---|---|
| Lifecycle state | STARTING/READY/DRAINING/STOPPING/TERMINATED |
| Readiness transition time | Timestamp when routing new traffic stops |
| Admission accepted/rejected | Requests arriving during drain |
| In-flight root operations | Requests/jobs still running |
| Active child tasks | Continuations still holding resources |
| Queue depth/bytes/oldest age | Backlog needing drain or discard |
| Executor active/terminated | Running workers and pool state |
| Broker in-flight/unacked | Messages received but not yet committed/acked |
| Pool leases/pending | Downstream resources still in use |
| Drain duration by phase | Duration of each shutdown step |
| Forced cancellation count | Tasks cancelled upon budget expiration |
| Cleanup failures | Resources that failed to close/return |
| Shutdown deadline remaining | Time left before hard stop |

Do not attach unbounded request IDs or tenant IDs to metric labels. Use workload class, route group, and resource type; place detailed correlation IDs in controlled logs/traces.

## 29. Logs and Traces During Shutdown

Log critical transitions:

- Shutdown requested: signal/admin/orchestrator source and timestamp.
- Readiness changed and admission gate closed.
- Producers/listeners paused.
- In-flight count and queue size at drain start.
- Drain phase started/completed/timed out.
- Task cancellation/discard summary.
- Pool/client close outcome.
- Final exit reason and elapsed duration.

Do not log every individual completed task if volume is high. Use bounded periodic summaries and one final summary. Traces of running operations can be flushed before closing the tracer; keep telemetry exporters alive until work drain finishes.

## 30. Common Failure Modes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Closing DB/HTTP pools before stopping ingress | New/existing requests fail to acquire connections | Gate ingress and drain first, close pools afterward |
| Readiness false only, no local gate | Requests still arrive via keep-alive/endpoint propagation | In-process admission gate |
| Shutting down executor before stopping producers | Rejections or queue keeps growing | Stop producers first, then shut down executor |
| Waiting indefinitely on in-flight work | Rollout/termination hangs | Finite deadlines and cancellation |
| `shutdownNow()` then ignoring returned tasks | Reservations/payloads leak | Discard callbacks and ownership cleanup |
| Acking broker messages before durable completion | Messages lost if process is killed | Ack/commit after completion |
| Closing shared clients from multiple hooks | Double close/races | Single lifecycle coordinator and idempotent closes |
| Using liveness failure to signal drain | Orchestrator restarts prematurely | Use readiness for traffic removal |
| Relying solely on `preStop` sleep | Does not reflect actual drain state or propagation | Explicit drain endpoint/state and bounded waits |
| Leaving no safety margin | Orchestrator sends SIGKILL mid-cleanup | App deadline shorter than grace period |

## 31. Deadline-Driven Coordinator Example

This is pseudocode illustrating order; server, broker, and framework APIs must be replaced with the application's actual lifecycle APIs:

```java
void shutdown(Duration totalBudget) throws InterruptedException {
    if (!state.compareAndSet(State.READY, State.DRAINING)) return;
    long deadline = System.nanoTime() + totalBudget.toNanos();

    readiness.markNotReady();
    admissionGate.stopAccepting();
    server.stopAcceptingNewRequests();

    scheduler.stopTriggering();
    brokerConsumer.pauseIntake();

    boolean requestsDrained = admissionGate.awaitEmpty(
        remaining(deadline).minus(cleanupReserve));
    boolean messagesDrained = brokerConsumer.awaitInFlight(
        remaining(deadline).minus(cleanupReserve));
    if (!requestsDrained || !messagesDrained) {
        requestRegistry.cancelExpiredOrRemaining();
        brokerConsumer.cancelInFlight();
    }

    executor.shutdown();
    if (!executor.awaitTermination(
            remaining(deadline).toNanos(), TimeUnit.NANOSECONDS)) {
        discardNeverStarted(executor.shutdownNow());
        if (!executor.awaitTermination(
                remaining(deadline).toNanos(), TimeUnit.NANOSECONDS)) {
            recordWorkersStillRunning();
            return; // Do not close shared clients while workers may still use them.
        }
    }

    brokerConsumer.finishCompletedAndLeaveOthersUnacked();
    closeDownstreamClients();
    flushTelemetryWithin(remaining(deadline));
    state.set(State.TERMINATED);
}
```

The example assumes `remaining()`, `cleanupReserve`, `requestRegistry`, and lifecycle adapters are safely implemented. Production code must clamp remaining duration to zero, handle `Duration` overflow, handle interruption, and isolate per-phase exceptions. `awaitInFlight()` represents a dedicated counter for fetched messages; broker intake is paused, yet the consumer is only closed after messages finish or are left unacked for redelivery. If any drain times out, operations must be cancelled before closing the executors/clients they use.

In practice, the executor may need to keep running child tasks of accepted requests; shut down the executor only after root operations have drained or child-task admission has closed. Broker intake and in-flight processing also need separate states, not just a single shared boolean.

If the wait after `shutdownNow()` still expires, the coordinator does not close shared clients that workers might still be using. It records the non-terminating workers and lets the supervisor enforce a hard stop at the termination deadline. Process-level exit causes the OS to reclaim handles; do not pretend application cleanup succeeded.

## 32. Symmetry Between Startup Readiness and Shutdown

Startup should invert cleanup order:

1. Load config and validate limits.
2. Initialize telemetry/logging and resource managers.
3. Create HTTP/DB/broker clients and pools.
4. Initialize executors, schedulers, and consumers in a paused state.
5. Warm up and verify required dependencies.
6. Open listeners/admission and transition readiness to READY.

Do not mark ready before required dependencies are ready. If startup fails mid-way, clean up created resources in reverse dependency order; do not leave threads/clients alive after failed initialization.

## 33. Recovery After Shutdown or Restart

In rolling deployments, new instances should become ready before old instances leave traffic if capacity permits. Coordinate:

- Readiness/warm-up of new instances.
- Deadline-bounded draining of old instances.
- Replica capacity and surge budgets.
- Connection pool warm-up to avoid connection storms.
- Consumer ownership/partition rebalancing.
- Idempotency when requests retry to another instance.

Do not allow the whole fleet to shut down or warm up simultaneously if dependencies cannot survive connection bursts. Use rollout pacing, jitter, and readiness gates.

## 34. Testing Graceful Shutdown

Tests should cover:

1. SIGTERM with no in-flight requests.
2. SIGTERM while a short request is running.
3. SIGTERM while a request approaches the deadline.
4. New requests arriving after the local admission gate closes.
5. Requests arriving over existing keep-alive/HTTP2 connections.
6. Scheduler ticks firing right as shutdown starts.
7. Broker messages in-flight and unacked messages.
8. Executor with queued and active tasks.
9. `shutdownNow()` returning queued tasks needing discard cleanup.
10. Child tasks spawned by accepted root requests.
11. Slow downstream clients or pending connection pool acquires.
12. Tasks unresponsive to immediate cancellation/interruption.
13. Shutdown invoked concurrently from signals and admin endpoints.
14. Drain deadline expiring before the orchestrator grace period.
15. Orchestrator force-killing when the process fails to exit.
16. Mid-startup failures and reverse-order cleanup.
17. Rolling deployments with replica surges and consumer rebalancing.

Measure per-phase durations, completed/failed requests, message redelivery, queue discards, resource close failures, and process exit times. Verify in tests that no task uses a pool after closure and no lease is released twice.

## 35. Review Checklist

When reviewing a shutdown lifecycle, check:

1. Does readiness transition to NOT_READY before traffic draining begins?
2. Does the local admission gate close atomically with the in-flight counter?
3. Do keep-alive, HTTP/2, gRPC streams, and WebSockets have drain policies?
4. Is new root work blocked while valid child work can complete?
5. Do schedulers, pollers, and broker intake stop generating new work?
6. Do in-flight requests and child tasks have deadlines?
7. Does the executor shut down only after producers have stopped?
8. Do discarded/requeued queue tasks have ownership cleanup?
9. Are broker acks/offsets committed only after durable completion?
10. Do downstream pools remain open until all users have stopped?
11. Are resources closed in reverse dependency order?
12. Is shutdown idempotent with a single coordinator?
13. Is the drain deadline shorter than the orchestrator grace period with a safety margin?
14. Do JVM hooks avoid indefinite waits and avoid relying on SIGKILL handling?
15. Are metrics/logging flushed before closing telemetry clients?
16. Are force timeouts, cancellation, double signals, and startup rollbacks tested?

## 36. Key Takeaways

- Stop admitting new root work before reclaiming resources used by requests/tasks.
- False readiness removes traffic; a local admission gate handles late requests and races.
- Keep liveness healthy during drain if the process is functioning normally.
- Stop schedulers, producers, and broker intake before shutting down corresponding queues/executors.
- Allow admitted requests to finish required continuations; child tasks must stay within the operation scope and deadline.
- Drain in-flight work/queues within a finite time; never wait indefinitely.
- `shutdown()` lets submitted tasks continue; `shutdownNow()` interrupts workers and returns unstarted tasks without guaranteeing running tasks stop.
- Discarded tasks must release payloads/reservations; running tasks clean up themselves when they truly terminate.
- Close HTTP/JDBC/broker clients only after all their users have drained or been cancelled.
- Ack messages after durable completion; incomplete messages must remain redeliverable.
- JVM shutdown hooks do not run on SIGKILL or crashes, and ordering across multiple hooks is not guaranteed.
- The orchestrator grace period must exceed the drain budget plus cleanup/safety margins.
- Monitor lifecycle state, in-flight count, queue age, pool leases, drain duration, and cleanup failures.

Stopping new work admission before reclaiming resources creates a clear boundary between admitted operations and operations that must be rejected. When readiness, admission gates, producer shutdown, bounded draining, and reverse-order cleanup coordinate under a shared deadline, a service can exit traffic without ripping connections or buffers out from under running requests, while still terminating on time when required by the orchestrator.
