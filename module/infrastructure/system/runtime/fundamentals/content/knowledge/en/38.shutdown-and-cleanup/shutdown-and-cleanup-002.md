# Stopping New Work Admission and Marking the Shutting-Down State

## 1. Shutdown begins before the process stops

A program should not jump directly from serving state to terminated state while ignoring work already in progress. Upon receiving a stop request, a runtime usually needs a first step: **stop admitting new work and announce that the instance is shutting down**. Only then does the system drain already-accepted work, stop workers, and release resources in order.

This state is commonly called **Draining** or **Shutting down**. The process is still alive and can continue completing requests, jobs, or I/O already underway, but it should not accept additional new work belonging to the closing scope.

The state transition point must be clearly defined. Merely flipping an `isShuttingDown` variable without ingress points, queue consumers, or background schedulers checking it will still allow the system to accept more work. Announcing the state too late allows load balancers or orchestrators to keep sending traffic to an instance preparing to stop.

This lesson belongs to the **Shutdown and Cleanup** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of any specific programming language. The focus is on closing the admission gate, marking lifecycle state, coordinating with orchestrators, and preserving enough time for in-flight work to finish safely.

| Term | Meaning |
|---|---|
| **Shutdown request** | A request to begin the process of stopping a process or instance |
| **Draining** | Stopping new work admission while giving already-accepted work a chance to finish |
| **Shutting down** | The state in which an instance is executing its termination procedure |
| **Admission control** | Mechanism deciding whether new work is accepted |
| **Admission gate** | Control point allowing or rejecting new work |
| **Readiness** | Signal indicating whether an instance should receive new traffic or work |
| **Liveness** | Signal indicating whether a process is alive and able to continue operating |
| **In-flight work** | Work that has been accepted but has not yet completed |
| **Drain** | Allowing existing work to reach completion or a controlled stopping state |
| **Grace period** | Time window granted for shutdown to complete before forced termination |
| **Termination** | State in which a process or instance has ended |

## 2. States in the shutdown lifecycle

A simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running
    Running --> Draining: shutdown requested
    Draining --> Stopping: in-flight work drained or deadline reached
    Stopping --> Terminated: resources released
    Draining --> ForcedTermination: grace period exhausted
    Stopping --> ForcedTermination: hard deadline / fatal failure
    ForcedTermination --> Terminated
~~~

The states have distinct meanings:

- **Running:** the instance is ready to accept work according to policy.
- **Draining:** the admission gate is closed; already-accepted work continues processing per policy.
- **Stopping:** stopping remaining subsystems, closing dependencies, and releasing resources.
- **Terminated:** the process has exited.
- **Forced termination:** failed to finish graceful shutdown within allowed limits and was forcibly stopped.

State names may differ across runtimes and orchestrators. What matters is that transition contracts and each component's behavior remain consistent.

### 2.1. Draining does not mean the process has stopped running

During Draining, the process may still use CPU, return responses, write logs, finish transactions, or acknowledge messages. Only admission for new work is closed within the defined scope.

### 2.2. Shutting down is an observable state

An instance should publish its lifecycle state via health/status endpoints, metrics, logs, or control planes. Orchestrating components need to know the instance is draining so they stop routing new traffic and stop treating it as a ready replica.

### 2.3. States must progress monotonically through the lifecycle

Typically the lifecycle advances in one direction: Running → Draining → Stopping → Terminated. Do not revert back to Running once resource closing has started, unless the system has an explicitly designed cancel-shutdown flow and every subsystem can recover safely.

## 3. Closing the admission gate before draining

The admission gate is the point that decides whether a new unit of work is allowed into the instance. When shutdown begins, the gate switches from open to closed.

~~~text
RUNNING:
    admission_gate = OPEN
    accept_new_work = true

SHUTDOWN REQUEST:
    admission_gate = CLOSED
    accept_new_work = false
    lifecycle_state = DRAINING
~~~

The gate must be checked on every work ingress path:

- HTTP/RPC ingress.
- Message broker consumers.
- Job queue workers.
- Scheduled tasks or cron triggers.
- Internal dispatchers.
- Plugin callbacks or work-generating subsystems.
- Admin/API operations capable of initiating new work.

Closing only the network listener is insufficient if the process can still receive jobs from queues or timers.

### 3.1. Close the gate at an authoritative boundary

If multiple modules each check their own separate variables, one module may continue accepting work after another has stopped. There should be a shared lifecycle/admission controller or an explicit contract so every ingress references the same state.

### 3.2. Distinguish new work from continuations of existing work

An already-accepted request may still spawn internal steps needed to complete that same request. If the gate blocks all new activity at every layer, draining requests may be unable to finish. Distinguish:

- New independent work sent from outside.
- Sub-work needed to finish an already-accepted operation.
- Retries of old operations.
- Background work unrelated to draining requests.

Policy must state clearly which kinds are allowed to proceed and which are rejected or canceled.

## 4. Handling races between work admission and shutdown

A common bug occurs when a request checks the Running state, shutdown then closes the gate, and the request still gets registered as in-flight. Without an ordering rule, the runtime cannot tell whether that request fell before or after the shutdown boundary.

### 4.1. Check and register must have a linearization point

The "accepted" decision and the increment of the in-flight count must be coordinated atomically or by an equivalent synchronization mechanism. Logically:

~~~text
try_admit(work):
    atomically:
        if lifecycle_state != RUNNING:
            return REJECT
        in_flight += 1
        register(work)
        return ACCEPT
~~~

On shutdown:

~~~text
begin_shutdown():
    atomically:
        lifecycle_state = DRAINING
        admission_gate = CLOSED
~~~

After the state transition point, any new `try_admit` call must be rejected. An operation admitted prior to that point counts as in-flight and falls within the drain scope.

### 4.2. Do not rely on a single boolean read

If code checks `isShuttingDown == false` and then increments a counter in a separate step, shutdown can occur between the two operations. Use a lock, atomic state transition, admission token, or equivalent mechanism to uphold the invariant.

### 4.3. Release in-flight exactly once

Each admitted operation must decrement the in-flight count exactly once upon completion, cancellation, or reaching a terminal outcome. Double decrements can cause drain to finish prematurely; forgetting to decrement can cause shutdown to wait forever.

### 4.4. Nested work must bind to the root operation

If an in-flight request spawns a child task needed for completion, the child task must belong to the root operation's lifecycle or be tracked separately. If child tasks are excluded from draining, the runtime may close dependencies while tasks are still using them.

## 5. Readiness and liveness

Two health signals are often confused:

- **Readiness:** should the instance receive new traffic or work?
- **Liveness:** is the process still alive and capable of continuing operation?

When shutdown begins:

- Readiness usually transitions to `false` so orchestration systems stop sending new work.
- Liveness may remain `true` during draining because the process is still alive and finishing work.
- When the process is genuinely no longer operating, the health endpoint disappears or transitions to a terminated state.

### 5.1. Do not use liveness to signal draining

If liveness turns `false` as soon as shutdown starts, the orchestrator may treat the instance as broken and kill/restart it before draining completes. Draining is an intentional lifecycle transition, not necessarily a liveness failure.

### 5.2. Readiness must propagate to traffic senders

Changing internal readiness does not mean load balancers or service discovery stop sending requests instantly. Propagation time, health-check intervals, or endpoint deregistration delays may apply. The runtime must keep the admission gate closed throughout that delay.

### 5.3. Readiness does not replace the admission gate

A request may have already been dispatched by a load balancer before readiness changed, or sent by a client holding a long-lived connection. The server still has to check lifecycle state when receiving requests.

## 6. Stopping new traffic at ingress

When shutdown begins, a server can:

1. Mark readiness as not ready.
2. Stop accepting new connections or stop dispatching new requests.
3. Keep existing connections open for the policy-allowed duration.
4. Allow already-admitted requests to finish.
5. Reject new requests arriving after the gate closes.

### 6.1. Existing connections and new requests are different concepts

A TCP connection can persist for a long time and carry many requests. Stopping acceptance of new connections does not automatically prevent new requests on already-open connections. With multiplexed protocols, one connection can carry multiple concurrent streams.

### 6.2. Keep-alive and long-lived connections

HTTP keep-alive, WebSockets, streaming RPCs, or subscriptions can hold connections open for a long time. The runtime needs a dedicated policy:

- Stop creating new streams/requests on existing connections.
- Send protocol-level close/drain signals if available.
- Allow active streams to finish within limits.
- Close connections after the deadline.

Do not hold connections open indefinitely merely because they were opened before shutdown.

### 6.3. Rejecting new requests

Responses can use an appropriate status/protocol code to let clients know the instance is draining and can retry elsewhere. Do not return transient errors in a way that causes all clients to retry immediately in a synchronized burst; use retry-after/backoff and idempotency where appropriate.

## 7. Stopping work intake from queues and message brokers

Workers consuming messages need to stop fetching new messages when transitioning to Draining:

- Pause consumers or stop polling/fetching.
- Do not start new jobs from internal queues.
- Leave unreceived messages on the broker/queue according to semantics.
- Finish or safely handle already-received messages.
- Acknowledge only when work reaches the state required by the contract.

### 7.1. Messages received but not yet finished

If a worker has taken a message without finishing it, the message is usually considered in-flight. On shutdown:

- Drain to completion and then acknowledge.
- Or cancel and negative-ack/release so another worker picks it up again.
- Or persist a checkpoint if the work supports resuming.

Choose the policy based on queue semantics and the consumer's idempotency capabilities.

### 7.2. Do not acknowledge too early

If a message is acknowledged immediately upon receipt and the process stops mid-way, the broker may not redeliver it and work is lost. Acknowledgment must follow the delivery contract, not merely the dequeue timestamp.

### 7.3. Do not prefetch more while draining

Some consumers prefetch batches of messages before processing them. During shutdown, stop prefetching and count all already-received messages—including those sitting in local buffers—toward the in-flight count.

## 8. Stopping schedulers, timers, and background work generators

Besides external ingress, a process can generate work on its own:

- Cron or scheduled jobs.
- Periodic timers.
- Retry schedulers.
- Background polling.
- Cache refreshes.
- Housekeeping/maintenance.
- Subscription callbacks.
- Internal event producers.

If these sources continue emitting work during drain, the in-flight count may never reach zero.

### 8.1. Stop producers before waiting on consumers

Normally, stop producers from generating new work first, then wait for workers to finish the existing queue. Stopping workers first while producers keep enqueueing can cause queues to build up or leave work behind.

### 8.2. Pending timers

Already-scheduled timers may need to be canceled. Timer callbacks that have already started running count as in-flight; callbacks not yet started can be dropped according to policy.

### 8.3. Retry schedulers

Do not keep generating new retries indefinitely while the instance is draining. Move retries to a durable queue, let another instance handle them, or stop non-essential retries. Critical operations must ensure state is not lost.

## 9. Marking the Shutting-down state

The runtime should have an authoritative source of lifecycle state and publish this state to relevant components.

Example state:

~~~text
RUNNING
    ready = true
    accepting_work = true

DRAINING
    ready = false
    accepting_work = false
    completing_in_flight = true

STOPPING
    ready = false
    accepting_work = false
    completing_in_flight = false
    closing_resources = true

TERMINATED
    process_exists = false
~~~

### 9.1. Internal state

Ingress points, workers, and schedulers need to read the same lifecycle state or receive transition events. If each subsystem keeps an unsynchronized copy of state, one part may keep accepting work.

### 9.2. External status

Status can be published via health endpoints, control planes, orchestration APIs, service registries, or lifecycle events. External status helps other systems route traffic and avoid scheduling new work onto the instance.

### 9.3. Status must carry a timestamp/version

In distributed systems, status notifications can arrive late or be duplicated. Appropriate versions/sequences or timestamps help consumers recognize stale updates. Never allow an old `RUNNING` status to overwrite a newer `DRAINING` status.

### 9.4. External status does not replace internal state

If the control plane has not yet received the status update, the process must still close its own admission gate. Local safety should not depend entirely on a network call to report status externally.

## 10. Graceful shutdown and drain deadlines

Graceful shutdown gives accepted work a window of time to finish. That window is bounded because a process cannot hold resources indefinitely.

A general timeline:

~~~text
T0  shutdown requested
    close admission gate
    readiness = false
    stop producers / consumers from fetching new work

T1  drain in-flight work
    finish requests / jobs / transactions
    track remaining work

T2  drain deadline approaching
    stop optional work
    cancel work that cannot finish within policy

T3  grace period exhausted
    force termination according to platform policy
~~~

### 10.1. Grace period must be shorter than the hard termination deadline

The orchestrator or OS may enforce a hard timeout after which it sends a force-kill. The runtime should reserve part of the time for draining, part for cleanup, and part as buffer. Starting cleanup right when the hard deadline hits risks getting killed mid-cleanup.

### 10.2. Deadlines must propagate to operations

A request with 2 seconds of grace period remaining should not start a dependency call with a 30-second timeout if that operation cannot continue past shutdown. A shared deadline tells every layer how much time remains.

### 10.3. Prioritizing work

When time is limited, the system may prioritize:

- Requests nearly finished.
- Transactions needing commit/rollback.
- Work able to persist a checkpoint.
- Operations critical by business policy.

Prioritization must not break data correctness or skip mandatory cleanup.

## 11. In-flight work and drain policies

Not all work should be treated identically:

| Work type | Selectable policy |
|---|---|
| Short already-accepted request | Allow to complete |
| Request exceeding deadline | Cancel or return error per protocol |
| Running transaction | Commit/roll back per correctness |
| Already-received message | Complete and ack, or release for redelivery |
| Long job with checkpoints | Save checkpoint and yield to another worker |
| Unresumable job | Drain until deadline or stop per business policy |
| Non-essential background refresh | Cancel |
| Unstarted timer | Cancel |
| Child process | Request stop, wait, then terminate at deadline |

### 11.1. In-flight count must reflect actual work

Counting only HTTP requests can miss async tasks, messages, child processes, or callbacks that continue after the response is sent. Every work type needs a lifecycle owner and must be included in the drain condition if it still uses resources that shutdown will close.

### 11.2. Persisted work may not need to hold the process

If job state and checkpoints are durably saved, the process can hand the job off to another instance and exit. If state lives only in memory, stopping the process can lose progress.

### 11.3. Do not wait on work incapable of finishing

An operation may be stuck forever due to a dependency or lock. Draining needs a deadline, timeouts, and cancellation paths; you cannot simply wait for the in-flight count to hit zero without a bound.

## 12. Shutdown in multi-replica systems

A multi-instance service can rolling-restart or scale in one replica at a time. When one instance begins draining:

1. It publishes readiness false.
2. Load balancers/service discovery stop picking the instance for new requests once the update propagates.
3. The instance closes its admission gate to block late-arriving requests.
4. Other replicas continue serving traffic.
5. The draining instance finishes its existing work.
6. The orchestrator waits for the instance to exit or the grace period to expire.

### 12.1. Deregistration has latency

DNS, load balancers, service meshes, or client-side discovery may cache endpoints. Therefore, a readiness change does not immediately eliminate all new requests. The process-level admission gate remains the final line of defense.

### 12.2. Do not drain all replicas at once if availability is needed

Rolling deployments typically cap the number of simultaneously unavailable replicas. If all instances close admission together, the service can lose capacity or go down. This is a system-level orchestration policy.

### 12.3. Remaining capacity must handle the load

When one replica leaves the pool, traffic shifts to remaining replicas. If remaining capacity is insufficient, queues and latency can spike. Shutdown strategy must align with autoscaling, rollout surge, and load balancing.

## 13. Shutdown and dependency ordering

During draining, certain dependencies must stay alive so in-flight work can finish. For example, do not close the database pool before remaining requests complete their queries/transactions; do not stop logging before writing the shutdown report.

A general ordering:

1. Close the admission gate and publish readiness false.
2. Stop ingress/producers from creating new work.
3. Stop consumers from fetching more messages.
4. Drain in-flight requests/jobs/tasks.
5. Complete or cancel async operations per policy.
6. Stop workers/schedulers.
7. Close dependencies and resource pools.
8. Flush necessary logs/metrics.
9. Publish final status and exit the process.

The exact order depends on the dependency graph. If workers need the scheduler to run callbacks or need the connection pool to return results, do not close those components prematurely.

### 13.1. Stop according to the dependency graph

Map out which component depends on which. During shutdown, typically stop work-creating sources first, drain consumers next, and then close resources consumers use. This reverses part of the startup sequence, though not always mechanically in full.

### 13.2. Logging and telemetry

Loggers/telemetry exporters usually need to keep working during shutdown to record outcomes. Flush them before closing transports, but apply a timeout because exporters can encounter network failures.

## 14. Cancellation and non-drainable work

When the deadline arrives, the runtime may have to cancel running operations. Cancellation must be designed upfront; you cannot assume every operation stops instantly upon receiving a flag.

### 14.1. Cooperative cancellation

Operations periodically check a cancellation token or deadline at safe points, then stop and clean up. This suits many application tasks.

### 14.2. I/O cancellation

An I/O operation may reside inside the kernel or a remote service. Issuing a cancel does not necessarily mean the operation has finished canceling. The runtime must wait for completion/acknowledgment per the API contract before releasing buffers or handles still in use by the operation.

### 14.3. Do not cancel mid-critical-update leaving data half-written

Transactions, file writes, checkpoints, or state transitions need safe cancellation points. If they cannot finish, roll back or save a recoverable state.

### 14.4. Force termination is the last resort

Forcing a process to stop can skip cleanup, lose in-memory data, or leave remote operations running. Systems must rely on durable queues, transaction recovery, lease expiry, and idempotency to recover.

## 15. Idempotency and handling repeated shutdowns

Shutdown requests can arrive multiple times: duplicate signals, admin API retries, orchestrator resends, or multiple components detecting termination simultaneously.

### 15.1. Begin shutdown must be idempotent

Calling `begin_shutdown()` a second time must not reopen the admission gate, reset the deadline, or kick off unintended parallel cleanup. It should return the current state or a reference to the same shutdown operation.

### 15.2. Multiple callers requesting stop concurrently

A lifecycle coordinator can use atomic transitions so only one caller performs the initial transition; other callers observe the state and do not repeat side effects.

### 15.3. Escalation policy

A system can specify that the first shutdown begins graceful drain, while subsequent ones shorten the deadline or request force termination. This must be an explicit policy so a duplicate signal does not unexpectedly kill the process right away.

## 16. Background work, leases, and ownership

An instance may hold a lease, leader role, or distributed lock to run scheduled jobs. On shutdown:

- Stop acquiring new leases or renewing them if no longer permitted.
- Stop starting new jobs.
- Finish or checkpoint currently running jobs.
- Release leases/leadership per protocol.
- Ensure another instance only takes over once the old authority has expired or been revoked.

If an instance retains leadership after starting shutdown, it may keep dispatching jobs or writing data despite being removed from the traffic pool. If it releases the lease too early while an old job still runs, two instances could execute the same work simultaneously. Use fencing tokens, lease generations, or idempotency suited to the system.

## 17. Observing and reporting shutdown state

During drain, observe:

- Lifecycle state and shutdown start time.
- Readiness state and deregistration timestamp.
- Accepted/rejected admission attempts.
- In-flight request/job/task count.
- Queue depth and oldest item age.
- Number of active consumers/workers.
- Elapsed drain time and remaining grace time.
- Operation timeouts/cancellations/failures.
- Resource close/flush errors.
- Shutdown reason: deploy, scale-in, admin request, crash recovery, or host termination.

### 17.1. Shutdown duration

Measure time from shutdown request to process exit. Break it down into:

- Admission close propagation.
- In-flight drain.
- Worker/scheduler stop.
- Dependency cleanup.
- Logging/telemetry flush.

If duration grows over time, new tasks might be leaking in, the in-flight counter might not be decrementing, dependencies might be slow, or cleanup might be blocking.

### 17.2. Final status reporting

Final status can include `completed`, `timed_out`, `forced`, or `failed`, along with counts of drained/canceled operations and cleanup errors. Never write secrets or sensitive request data into shutdown logs.

### 17.3. Status must not slow down closing the gate

Sending status to a control plane can fail due to network issues. The runtime must still close the local admission gate immediately; status reporting should run asynchronously or with a timeout, never blocking the primary protective step.

## 18. Example: HTTP service beginning graceful shutdown

Pseudocode:

~~~text
begin_shutdown():
    if not lifecycle.transition(RUNNING, DRAINING):
        return existing_shutdown_result

    admission_gate.close()
    readiness.set(false)
    stop_accepting_new_connections()
    stop_scheduled_jobs()
    pause_message_consumers()

    deadline = now_monotonic() + grace_period

    while in_flight_count() > 0 and now_monotonic() < deadline:
        wait_for_progress_or_deadline()

    cancel_remaining_work_cooperatively()
    wait_for_cancellation_completion_until(deadline)

    lifecycle.set(STOPPING)
    stop_workers()
    close_dependency_pools()
    flush_telemetry_with_timeout()
    lifecycle.set(TERMINATED)
~~~

This is illustrative pseudocode, not an API of any specific language. An implementation must ensure atomic transitions/admission, monotonic clocks for timeouts, and dependency-ordered cleanup.

### 18.1. Requests arriving during drain

If a request was admitted before the gate closed, it counts as in-flight and can finish. Requests arriving after the gate closes are rejected or routed to another instance. Requests arriving while the load balancer has not yet updated must still be handled by the local gate.

### 18.2. Messages arriving during drain

Consumers stop fetching new messages. Already-received messages are drained; if they cannot complete before the deadline, the consumer saves a checkpoint or releases/negative-acks them so the broker redistributes them per the delivery contract.

## 19. Example: worker with long jobs and checkpoints

A worker is processing a 20-minute job while only 30 seconds of shutdown grace period remain. If the job supports checkpoints:

1. Accept no new jobs.
2. Notify the current job to enter shutdown-aware mode.
3. Stop at a safe checkpoint.
4. Persist progress and needed state.
5. Release the lease per protocol.
6. Let another worker resume from the checkpoint.

If the job does not support resuming, establish a clear policy: continue until the deadline, cancel and retry from scratch, or reject scale-in until the job completes. Never assume killing the process automatically preserves progress.

## 20. Testing shutdown behavior

Testing should cover:

- New requests arriving right before, exactly at, and right after the gate transition.
- Multiple concurrent requests racing admission against shutdown.
- Admitted requests completing within the grace period.
- Requests exceeding the deadline being canceled or handled per policy.
- Message consumers not fetching more after drain starts.
- In-flight messages not being acked at the wrong time.
- Timer/cron/retry producers stopping work creation.
- Background tasks and child processes being tracked.
- Repeated shutdown requests not running cleanup multiple times.
- Readiness false not inadvertently failing liveness.
- Load balancers sending late requests after deregistration.
- Slow or unavailable dependencies during cleanup.
- Grace period expiring and forced termination occurring per policy.

### 20.1. Deterministic race tests

Spawn multiple threads/tasks calling admission concurrently with `begin_shutdown()`. Once the gate-closing transition completes, verify no new operations are admitted. Every operation admitted before the transition point must be reflected in in-flight tracking.

### 20.2. Repeated shutdown tests

Send multiple shutdown requests close together and verify:

- Only one initial lifecycle transition occurs.
- The deadline is not reset outside policy.
- The admission gate does not reopen.
- Resources are not double-closed.
- The shutdown report is not written multiple times with inconsistent states.

## 21. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Receiving a shutdown request means exit immediately." | Usually admission must close first, followed by draining accepted work. |
| "Readiness false means the process is dead." | Readiness only signals not to send new work; the process may still be draining. |
| "Closing the listener means no more new requests." | Existing connections, queue consumers, and internal producers can still create work. |
| "Flipping a boolean is enough to prevent races." | Checking and registering admission must be synchronized at a linearization point. |
| "Draining means canceling all tasks." | Draining usually gives in-flight work a chance to finish per policy. |
| "Queue depth of zero means no work remains." | Async tasks, prefetched messages, child processes, or callbacks may still be in-flight. |
| "Stop workers first, then stop producers." | Producers can keep creating work; usually stop work sources first. |
| "Acking a message upon receipt is safe." | The process can die before completion, losing the work. |
| "Shutdown deadline only needs to be set at the process level." | Operations and dependencies need to know the deadline to stop on time. |
| "Sending cancel means the operation has stopped." | Wait for cancellation/completion per contract before releasing resources. |
| "A second shutdown can always rerun cleanup." | Shutdown must be idempotent with an explicit escalation policy. |
| "Close the gate only after external status updates succeed." | The local admission gate must close immediately even if network/status reporting fails. |
| "Force kill is equivalent to graceful shutdown." | Force kill can bypass cleanup and requires recovery and idempotency. |
| "One replica draining does not affect others." | Traffic shifts to remaining replicas; capacity and rollout policies must account for it. |

## 22. Mental model for stopping work admission and marking shutdown

~~~text
             SHUTDOWN REQUEST
                    |
          ATOMIC LIFECYCLE TRANSITION
                    |
          CLOSE ADMISSION GATE
          READINESS = NOT READY
                    |
       STOP INGRESS / PRODUCERS / FETCH
                    |
           TRACK IN-FLIGHT WORK
                    |
          DRAIN UNTIL DEADLINE
               /         \
          COMPLETED     REMAINING
              |             |
              |       CANCEL / CHECKPOINT
              |             |
              +------ +-----+
                     |
              STOP SUBSYSTEMS
                     |
             RELEASE RESOURCES
                     |
                  EXIT
~~~

The first step of shutdown is establishing a clear boundary: from the moment the admission gate closes, the instance accepts no new independent work; already-accepted work is tracked and drained under a deadline. Readiness must signal that the instance no longer accepts traffic, while liveness can remain healthy while the process finishes existing work.

When designing a runtime, identify **where the atomic state transition point lives, which ingress paths and background producers must stop, which work has already been admitted, how in-flight work is counted, how long readiness takes to propagate, what the grace period is, how cancellation/checkpointing works, and which dependencies must stay alive until the last step**. Consistently closing admission and announcing the Shutting-down state enables processes to exit orderly in software runtimes in general, independent of any specific programming language.
