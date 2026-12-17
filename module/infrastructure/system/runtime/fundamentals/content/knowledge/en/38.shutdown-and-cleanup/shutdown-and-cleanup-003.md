# Waiting for In-Flight Work to Complete Within a Time Budget

## 1. Why does shutdown need to wait for in-flight work?

When a program stops, work may still be underway: requests in progress, uncommitted transactions, files being flushed, messages received but not yet acknowledged, unfinished I/O, or workers holding resources. Terminating the process immediately can lose results, leave inconsistent partial state, or leave external systems uncertain whether an operation succeeded.

**Graceful shutdown** is the process of stopping new work intake, giving in-flight work an opportunity to finish within a bounded time window, and then closing resources in a controlled order. If work cannot finish before the deadline, the program needs to transition to cancellation, persisting/requeueing work, or forced termination according to policy.

This lesson belongs to the **Shutdown and Cleanup** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtimes independent of programming languages. Runtime in this module means the runtime of **programs and software in general**, not specific to any single programming language.

**Core idea:** shutdown must have a single shared deadline. Every phase and sub-operation must use the remaining budget of that deadline; never grant a fresh full timeout at each layer. Waiting forever can prevent the process from ever stopping, while stopping too early can lose work.

## 2. What is graceful shutdown?

Graceful shutdown is an orderly termination procedure in which the program:

- Stops accepting new work.
- Lets in-flight work finish within a time limit.
- Handles or saves the state of unfinished work.
- Closes owned connections and resources.
- Stops workers, schedulers, and background activities.
- Reports its termination status to the supervisor or operating system.

Graceful does not guarantee that every piece of work completes. It means the program has clear policies for both completion and running out of time.

## 3. Distinguishing shutdown, cleanup, cancellation, and termination

| Concept | Meaning |
| --- | --- |
| Shutdown | Procedure of bringing a program or subsystem into a stopped state |
| Drain | Stopping new work and letting in-progress work reach a terminal state |
| Cleanup | Releasing resources, flushing data, and closing dependencies |
| Cancellation | Requesting running work to stop through a cooperative mechanism |
| Timeout | Time limit for waiting on an operation or phase |
| Termination | Ending a process or execution context |
| Force termination | Forcible stop when the graceful path does not complete |

These concepts are related but not interchangeable. For example, sending cancellation does not guarantee a task has stopped; closing a listener does not mean in-flight requests have completed.

## 4. State-based shutdown lifecycle

A service can model shutdown with states:

~~~text
RUNNING
   |
   v
QUIESCING
   |  stop accepting new work
   v
DRAINING
   |  wait for in-flight work
   v
CLEANING
   |  close resources and dependencies
   v
STOPPED

If deadline expires:
   DRAINING or CLEANING
          |
          v
      CANCELLING
          |
          v
      FORCING STOP
~~~

Exact state names depend on the system. What matters is that each state has clear entry/exit conditions and actions.

## 5. Shutdown time budget

The **shutdown time budget** is the maximum total time a program is allowed to spend shutting down orderly.

For example, a supervisor gives a process 30 seconds before forced termination. The process must finish stopping admission, draining, cleaning up, and reporting exit within that window.

The budget must cover:

- Time to detect and process the stop signal.
- Time to stop accepting new work.
- Time to drain in-flight work.
- Time for cancellation and cleanup.
- Time to flush required logs/telemetry.
- A reserve buffer for the process to exit before the hard deadline.

Do not spend the entire budget on draining and only then begin cleanup. If draining takes all 30 seconds, the supervisor may kill the process before resources are closed.

## 6. Deadlines vs. relative timeouts

A relative timeout is how long an operation is allowed to wait, such as 5 seconds. A deadline is the final point in time by which the operation must end.

If each phase starts its own 5-second timeout, four sequential phases can stretch to nearly 20 seconds. If all use one shared deadline, total elapsed time remains capped by the initial budget.

~~~text
shutdown deadline = shutdown start + total budget

remaining budget = deadline - current monotonic time
~~~

Deadlines help phases coordinate and avoid unexpected timeout stacking.

## 7. Using a monotonic clock to calculate remaining time

Shutdown deadlines should rely on a monotonic clock—a clock measuring elapsed time that cannot jump backward or forward like a wall clock.

Wall clocks are needed for calendar timestamps or dated logs. Monotonic clocks are suited for elapsed time, timeouts, and remaining budgets.

If a wall clock is used, the system clock may be synchronized or adjusted during shutdown, causing timeout calculations to stretch or expire prematurely.

Do not persist a monotonic timestamp as a calendar time across reboots or different machines. It only has meaning within the clock domain defined by the runtime/OS.

## 8. Propagating remaining budget down to child operations

Every phase or dependency should receive the shared deadline or remaining budget, rather than creating a fresh full timeout.

Example:

~~~text
total shutdown budget: 30 s
elapsed before drain:   4 s
remaining at drain:   26 s

drain uses at most remaining budget
cleanup receives the new remaining budget
~~~

If drain consumes 18 seconds, cleanup has only 8 seconds left. Database closing, telemetry flushing, and worker joining must divide what remains according to policy.

### Rules

- Pass the deadline or cancellation context down the call chain.
- Recompute remaining budget immediately before each operation.
- Do not turn a negative timeout into an infinite default wait.
- Set per-operation maximum caps where needed.
- Keep a reserve for process exit and supervisor handoff.

## 9. Dividing the budget by phase

The budget can be allocated into planned intervals:

| Phase | Goal | Example with 30 s total |
| --- | --- | ---: |
| Stop admission | Stop accepting new work | 2 seconds |
| Drain | Wait for in-flight work | 18 seconds |
| Cancel and cleanup | Cancel remainder, close resources | 6 seconds |
| Final flush/exit | Minimal flush and exit | 2 seconds |
| Reserve | Scheduler/supervisor buffer | 2 seconds |

This is only an example. Actual ratios depend on workload, SLOs, dependencies, and supervisor behavior.

Some phases can run concurrently if independent. When running in parallel, total duration is governed by the slowest branch, yet each branch must still obey the shared deadline.

## 10. Stopping new work intake before draining

Draining only makes sense if the system stops creating more work. If requests keep coming in while waiting, the amount of work to drain may never reach zero.

Stopping admission can include:

- Marking the instance as no longer accepting requests.
- Stopping acceptance of new connections.
- Stopping polling for new messages.
- Rejecting new jobs or returning them to the queue.
- Disabling schedulers that create periodic work.
- Preventing internal producers from enqueueing new tasks.

All work-generating sources must close in sync. Stopping only the HTTP listener while leaving a cron scheduler creating jobs can still prevent shutdown from completing.

## 11. Readiness and routing during shutdown

In systems with load balancers or service discovery, an instance needs to signal that it is no longer ready for new traffic.

A typical sequence:

1. Transition readiness to not-ready or deregister the instance.
2. Wait for the control plane/load balancer to update routing within a time bound.
3. Stop accepting new requests at the listener.
4. Retain already-admitted requests to drain.

Readiness propagation can lag. Therefore, the application still needs to handle late-arriving requests during the transition window via controlled rejection or appropriate connection closure.

Do not assume flipping readiness to false makes all clients stop sending requests instantaneously.

## 12. Defining what counts as in-flight work

Before draining, define a unit of work and its completion condition:

- A request accepted but response not yet sent.
- A message pulled from a broker but not yet acked.
- A job started but result not yet persisted.
- A transaction opened but not yet committed/rolled back.
- I/O submitted but completion not yet processed.
- A task running or awaiting continuation.
- A background job executing side effects.

Not every task in the runtime needs to be waited on. Some tasks only serve telemetry, cache refreshes, or housekeeping and can stop early. Classify them by criticality and recoverability.

## 13. Tracking in-flight work

A service can maintain a counter or registry for active work:

- Increment when accepting or starting a unit of work.
- Decrement when the operation finishes or is safely handed off.
- Track cancellation and cleanup states.
- Do not decrement merely because the caller timed out if the background operation is still running.

The drain completion condition is usually that no work items in the must-complete group remain, or all remaining items have been persisted/requeued per contract.

The counter must be updated safely when multiple threads/tasks finish concurrently. Increment/decrement bugs on exception or cancellation paths can make shutdown hang forever or end prematurely.

## 14. Waiting for tasks to finish

A runtime can offer ways to wait on task groups, futures, worker pools, or completion signals. Whatever mechanism is used must support deadlines.

A general pattern:

~~~text
stop accepting work
signal workers to finish current items
wait until:
    all required work completes
    OR shared shutdown deadline expires
~~~

Do not join workers one by one with repeated full timeouts. With 10 workers, waiting 10 seconds sequentially per worker can blow past the budget.

Wait concurrently on a group of workers using the same deadline, then handle any workers that have not stopped.

## 15. Queue draining and unfinished work policy

When stopping consumers, queues may still hold unstarted work. Choose a policy:

- Leave items in a durable queue for other instances to process.
- Nack/requeue received but unfinished messages.
- Persist job state and checkpoints.
- Move unprocessable items to a dead-letter queue.
- Reject new enqueues immediately as shutdown starts.
- Discard ephemeral work if the contract permits loss.

Do not wipe queues or discard items just to shut down faster when work has durability requirements.

## 16. Worker pools and background schedulers

Worker pools typically require two steps:

1. Stop feeding new tasks to workers.
2. Wait for current tasks to finish or reach the deadline.

Background schedulers must stop scheduling subsequent runs. For currently running periodic jobs, policy may:

- Wait for completion.
- Request cooperative cancellation.
- Save a checkpoint to resume after restart.
- Mark the job interrupted so the orchestrator reschedules it.

If the scheduler stops after the worker pool, it may enqueue more work during draining. Shutdown order must block work sources before waiting on consumers.

## 17. Cooperative cancellation

Cancellation is usually a signal asking a task to stop at a safe point, not a command forcing the CPU to halt the task immediately.

Tasks must:

- Check cancellation at appropriate points.
- Start no new side effects after receiving the stop signal.
- Finish or roll back state currently being modified.
- Release local resources.
- Report final status to the owner.

A task that never checks cancellation may keep running past the deadline. Native operations or blocking calls may not support cancellation; in those cases, use timeouts, closing handles, process isolation, or appropriate interrupt mechanisms.

## 18. Cancellation vs. timeout

A timeout bounds how long to wait. Cancellation asks an operation to stop. Both can happen together, but they are not synonymous:

- The caller times out while the operation continues running.
- Cancellation is sent, yet the task only observes it at a later checkpoint.
- An I/O request is canceled, yet its completion event still arrives.
- The operation already committed side effects before cancellation was handled.

During shutdown, distinguish tasks for which cancellation was requested from tasks that actually finished cleanup.

## 19. Request deadlines and shutdown deadlines

An active request may already carry its own deadline. Once shutdown begins, the request is only allowed to run for the lesser of the request deadline and the shutdown deadline.

~~~text
effective deadline =
    min(request deadline, shutdown deadline)
~~~

If the request deadline arrives first, the request finishes per normal policy. If the shutdown deadline arrives first, the process must stop the operation or save state per shutdown policy.

Do not extend requests indefinitely just because the process is draining. Conversely, do not cancel every request immediately if budget remains and safe completion adds value.

## 20. Nested operations and timeout stacking

A request might call a database, external service, storage, and message broker. If each dependency applies its own 10-second timeout, one request could take multiple 10-second intervals while only 8 seconds remain for shutdown.

Deadlines must be passed down to:

- Pool acquisition.
- DNS lookup.
- Connect/handshake.
- Database queries.
- Remote procedure calls.
- File flushes.
- Message publish/ack.

Each operation must stop waiting when remaining budget runs out, while clearly handling side-effect state if the timeout cannot cancel the underlying operation.

## 21. Stopping network servers and listeners

For TCP/HTTP servers, shutdown typically requires:

- Marking the instance as not receiving new traffic.
- Stopping acceptance of new connections.
- Defining how open connections are handled.
- Waiting for in-flight requests to complete.
- Closing keep-alive/idle connections per policy.
- Closing WebSocket or streaming sessions with notice if the protocol supports it.
- Closing listeners and sockets in the right order.

An open connection may have no active request running. Distinguish idle connections, in-flight requests, long-lived streams, and connections mid-handshake.

## 22. Long-lived connections and streaming

WebSockets, streaming responses, subscriptions, or tunnels can outlive the shutdown budget.

Policies may include:

- Sending a close frame or shutdown notice.
- Stopping receipt of new messages.
- Letting in-progress messages finish.
- Persisting cursors/offsets or subscription state.
- Closing the connection before the deadline.

Do not wait forever for an unresponsive client. Set a deadline and fall back to closing the connection.

## 23. Message brokers and acknowledgment

For message consumers, track message states during shutdown:

- Received but not started.
- In progress.
- Side effects completed but not yet acked.
- Already acked.
- Retrying or requeueing.

If a consumer stops before acking, the broker may redeliver the message after a visibility timeout or lease expiration, potentially causing duplicate delivery.

### Safety rules

- Stop polling for new messages.
- Wait to finish current messages within budget.
- Ack only after side effects reach the durability level required by the contract.
- Nack/requeue or let the lease expire if unfinished.
- Use idempotency/deduplication to tolerate redelivery.

Do not ack early just to shorten shutdown time if doing so risks losing messages on process death.

## 24. Transactions and data consistency

Shutdown can happen while a transaction is open. Policies should specify:

- Wait to commit if the operation is ready and budget remains.
- Roll back if the transaction cannot finish safely.
- Let the database roll back when the connection closes if semantics guarantee it.
- Persist workflow state to resume or reconcile after restart.

Do not assume closing the process immediately rolls back transactions across every dependency. A request may have sent commit without yet receiving the response, leaving the commit outcome ambiguous to the client.

### Unknown outcome

If a timeout occurs after sending commit but before receiving confirmation, the system must query/reconcile by transaction ID or idempotency key. Blindly resending the operation can produce duplicate side effects.

## 25. Persisting, checkpointing, and resuming

For long-running work, finishing within the shutdown budget is not always possible. Instead of keeping the process alive indefinitely:

- Save checkpoints periodically.
- Persist progress and received inputs.
- Save cursors/offsets.
- Record the job as interrupted.
- Requeue unfinished work.
- Use idempotency keys for repeatable side effects.

Checkpoints need versioning and consistency contracts. Do not serialize only part of the state while an operation is mutating related data.

## 26. Dependency shutdown and closing order

Components have dependency relationships. For example, request handlers use the database pool; workers use queues; loggers send logs to a remote collector.

General principles:

- Stop producers before consumers.
- Stop admission before draining.
- Drain work before closing dependencies it requires.
- Close client connections after operations using them complete.
- Flush telemetry/logs before closing their transports.
- Stop schedulers before stopping workers that take jobs from them.

The exact order depends on the dependency graph. Closing the database pool before requests finish can fail those requests; stopping the logger too early can lose shutdown diagnostics.

## 27. Cleaning up resources after draining

Once work is complete or safely handed off, clean up:

- File and socket handles.
- Database/message broker connections.
- Timers and event registrations.
- Worker/thread pools.
- Temporary files and memory mappings.
- Native memory and device resources.
- Shared memory or IPC endpoints.
- Child processes.
- Runtime subsystems and modules.

Cleanup needs clear ownership and should be idempotent if APIs support it. Do not release buffers or native handles while async operations may still access them.

## 28. Flushing logs, telemetry, and buffered output

Logs or telemetry may sit in buffers or queues. Shutdown can:

- Stop accepting new events.
- Flush data that must be retained.
- Wait on exporters/transports within budget.
- Drop non-critical data when the deadline nears, per policy.
- Write a final message over any remaining active channel.

Do not let telemetry flushing eat the entire shutdown budget. Allocate a dedicated cap and keep a reserve for process exit.

If the logger relies on a worker pool, keep that worker pool running during flush. If the logger depends on the network, decide how to handle an unresponsive network.

## 29. Runtime shutdown hooks and finalizers

Runtimes may provide shutdown hooks, exit callbacks, finalizers, or cleanup hooks. They are useful but not always guaranteed:

- Order among hooks may be undefined.
- Hooks may execute concurrently.
- Hooks may be cut short on forced termination.
- Finalizers may run late or never run before process exit.
- One blocked hook can prevent subsequent hooks from being called.

Do not rely on finalizers to finish transactions or close resources with strict deadlines. Critical resources need explicit lifecycles and owners.

## 30. Signals and stop requests from supervisors

The OS or supervisor can ask a process to stop via signals, control events, service APIs, or container lifecycle events.

Handlers receiving stop requests should do minimal work:

- Record shutdown requested.
- Wake the main loop or coordinator.
- Stop accepting new work safely.
- Start the shutdown state machine.

Do not perform complex cleanup directly inside a signal handler if the API/OS does not guarantee those operations are handler-safe. Convert the signal into an event for a coordinating thread to process.

## 31. Orchestrators and grace periods

Container orchestrators or service managers typically provide a grace period before sending forced termination.

An application needs to know:

- The signal starting shutdown.
- The effective total grace period.
- Readiness/routing propagation time.
- The deadline to complete drain.
- Time reserved for cleanup and exit.

An application's grace period must never exceed what the supervisor actually allows. If the supervisor has a 30-second hard deadline, the app should set a shorter internal deadline to leave headroom.

## 32. Escalation when the budget runs out

When remaining budget approaches zero, the shutdown coordinator must transition state per policy:

1. Stop any leftover admission.
2. Send cancellation to unfinished work.
3. Ask workers and dependencies to stop.
4. Persist/requeue recoverable work.
5. Close remaining resources in the safest order possible.
6. Record operations with unknown outcomes.
7. Exit before the hard deadline or let the supervisor force-terminate.

Do not start a new cleanup operation that can block indefinitely once the deadline has expired.

## 33. Force termination and guarantee boundaries

Force termination can end a process without running cleanup code. The OS normally reclaims process-owned resources like memory and handles, but cannot automatically roll back external side effects.

Consequences may include:

- Committed transactions whose responses were never sent.
- Processed messages not yet acked.
- Unflushed temporary files or data.
- Remote leases lingering until expiration.
- Clients unaware of request outcomes.
- Child processes needing separate supervisor management.

Therefore, systems need crash recovery, idempotency, durable queues, and reconciliation for operations with side effects.

## 34. Shutdown must be idempotent and tolerate repeated calls

Shutdown may be triggered multiple times: repeated signals, admin requests, health managers, or internal errors.

A solid implementation should:

- Transition state atomically.
- Start the coordinator only once or merge requests.
- Ensure subsequent calls do not spawn extra worker/cleanup flows.
- Not close resources whose ownership was transferred or already closed.
- Have a policy when later calls ask for a shorter deadline.

Idempotent shutdown prevents double-closes, races, and uncontrolled parallel cleanup.

## 35. Concurrent shutdown and dependency graphs

Not every subsystem has to stop sequentially. Subsystems can be grouped:

- Producer group that must stop first.
- Worker group that must drain.
- Dependency group closed only after consumers finish.
- Telemetry group flushed near the end.
- Independent resource group that can clean up in parallel.

A dependency graph determines ordering:

~~~text
Stop schedulers and admission
          |
          v
Drain request and job workers
          |
          v
Finish transactions and I/O
          |
          v
Close database / broker clients
          |
          v
Flush telemetry and logs
          |
          v
Stop runtime workers and exit
~~~

Real graphs may have parallel branches. Never close a node while dependent consumers remain active.

## 36. Races between shutdown and new work

A common race:

1. Thread A checks that the service is RUNNING.
2. Thread B transitions the service to SHUTTING_DOWN.
3. Thread A enqueues a new request.

As a result, new work enters after drain has begun.

### How to avoid it

- Use a synchronized admission gate.
- State check and in-flight registration must form one logical atomic operation.
- Once in QUIESCING, reject all new admissions.
- Drain starts only after the admission gate closes and producers have stopped.

Reading a boolean state and incrementing a counter separately can fail if those two steps race.

## 37. Shutdown with uncancellable operations

Some native operations, system calls, or remote operations do not support immediate cancellation. In those cases:

- Use API timeouts if available.
- Close channels/sockets to wake I/O if the contract supports it.
- Run the operation in a separate process if impact isolation is needed.
- Let the operation finish without waiting past the deadline.
- Persist state and reconcile after restart.

Do not free memory or handles that an uncanceled operation might still access. If an operation cannot be stopped safely, process-level isolation may be a better boundary.

## 38. Observability during shutdown

An observable shutdown should record:

- Shutdown reason and trigger.
- Start time, deadline, and remaining budget.
- State transitions and each phase's duration.
- In-flight work count.
- Queue depth and worker states.
- Canceled or timed-out tasks.
- Still-held connections/handles.
- Dependency close/flush outcomes.
- Operations with unknown outcomes.
- Final exit status and forced termination if it occurred.

Do not log secrets or sensitive payloads. Shutdown logs should be concise and carry correlation IDs linking to draining requests/jobs.

### Suggested metrics

- shutdown_total by reason/result.
- shutdown_phase_duration.
- shutdown_remaining_budget.
- shutdown_inflight_work.
- shutdown_cancelled_work.
- shutdown_timeout_count.
- shutdown_cleanup_failure_count.
- shutdown_forced_exit_count.

Metric labels must have low cardinality; specific request IDs belong in logs/traces.

## 39. Testing shutdown

Shutdown must be tested as a first-class control flow:

### Normal drain

- No in-flight requests.
- One short request.
- Multiple requests finishing at different times.
- Messages/jobs currently being processed.

### Deadlines and timeouts

- Work finishing before the deadline.
- Work running past the deadline.
- Unresponsive dependencies.
- Cleanup consuming nearly all the budget.
- Supervisor hard deadline shorter than app configuration.

### Failures and races

- Shutdown invoked multiple times.
- Admission racing against state transitions.
- Cancellation arriving concurrently with completion.
- Ambiguous commit results.
- Workers crashing during drain.
- Process force-terminated.

### Recovery

- Messages redelivered.
- Jobs resumed from checkpoints.
- Transactions reconciled.
- Temporary resources cleaned up after restart.

Measure real timings and verify the process always exits before the hard deadline across designed test cases.

## 40. Comprehensive example: service with HTTP, workers, and database

Suppose a service has an HTTP listener, job workers, and a database pool. The supervisor grants a 30-second grace period.

An illustrative policy:

| Relative time | Action |
| --- | --- |
| 0 s | Receive shutdown signal, establish 27 s internal deadline |
| 0–2 s | Readiness false, deregister, and stop admitting new requests/jobs |
| 2–20 s | Drain running HTTP requests, worker jobs, and transactions |
| 20–24 s | Cancel/requeue remaining work, persist checkpoints if needed |
| 24–26 s | Close database pool, broker client, and listener |
| 26–27 s | Minimal log/telemetry flush, stop runtime workers, and exit |
| 27–30 s | Reserve for OS/supervisor; if app has not exited, force termination |

Phases may run concurrently per the dependency graph. This table is a sample schedule, not a mandatory ratio for every service.

### Guarantees to uphold

- No new work admitted after the admission gate closes.
- Accepted requests/jobs have clear final states.
- Transactions and message acks honor durability contracts.
- Connections close only after consumers finish or are safely canceled.
- All phases share one deadline.
- The process exits before the supervisor's grace period expires.

## 41. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Graceful shutdown means all work must finish." | Only work that fits within the budget; the rest must be canceled, persisted, requeued, or handled per policy. |
| "Closing the listener alone means drained." | Workers, schedulers, queue consumers, and internal producers can still generate new work. |
| "Each phase can take a full timeout." | Stacked timeouts can exceed the grace period; a shared deadline is needed. |
| "Timeout means the operation stopped." | Operations can continue running if they do not support cancellation. |
| "Sending cancellation means the task cleaned up." | Wait for the task to observe cancellation and complete cleanup. |
| "When killed, transactions always roll back." | External side effects may have committed or have unknown outcomes. |
| "Acking messages early makes shutdown safe." | Acking before durable side effects can lose messages. |
| "Close dependencies in any order." | Stop producers first, drain consumers, then close dependencies they use. |
| "Finalizers will release everything." | Finalizers can run late or be skipped before forced termination. |
| "Shutdown signals arrive only once." | Duplicate triggers or multiple concurrent stop sources can occur. |
| "An in-flight counter of 0 proves no work remains." | Buggy counters or unlocked producers can make the count inaccurate. |
| "Wait forever to avoid data loss." | Waiting forever can get the process killed by the supervisor, losing cleanup opportunities. |

## 42. Self-check

**Question 1.** Why must new work admission stop before draining?

**Question 2.** How does a deadline differ from a relative timeout?

**Question 3.** Why must phases share a single shutdown budget?

**Question 4.** Why use a monotonic clock to calculate remaining budget?

**Question 5.** How do you know an operation actually finished after cancellation?

**Question 6.** Why does caller timeout not prove a remote operation stopped?

**Question 7.** How should a message consumer handle ack/requeue during shutdown?

**Question 8.** Why is idempotency needed when a transaction outcome is unknown?

**Question 9.** How should the closing order of producers, workers, and dependencies be determined?

**Question 10.** What should be done when the shutdown budget expires with work still remaining?

### Suggested answers

1. If producers keep creating work, the in-flight count may never reach zero and draining never ends.
2. A timeout is a wait duration for one operation; a deadline is a shared final point in time multiple phases must obey.
3. So total stopping time stays bounded without stacking timeouts across layers.
4. Monotonic clocks measure elapsed time steadily despite wall-clock adjustments.
5. Wait for the task to report a terminal state and complete cleanup; cancellation requested is insufficient.
6. The caller may stop waiting while the remote service or I/O continues executing side effects.
7. Stop polling for new messages; ack after side effects meet the durability contract; requeue/nack or let leases expire if unfinished.
8. Retries/reconciliation may repeat the operation; idempotency keys or deduplication prevent duplicate side effects.
9. Stop producers/admission first, drain workers/consumers, finish I/O/transactions, and only then close the dependencies they use.
10. Send cancellation, persist/requeue recoverable work, clean up safely within remaining budget, and exit before the hard deadline or let the supervisor force-terminate.

## 43. Key takeaways

When designing shutdown, ask:

1. **When is the hard deadline?** How much time does the supervisor grant and how much reserve does the app keep?
2. **Have new work sources stopped?** Are listeners, schedulers, producers, and consumer polls closed to admission?
3. **How is in-flight work defined?** Which requests, tasks, transactions, messages, I/O, or background jobs must drain?
4. **How much time does each operation have left?** Has the shared deadline been propagated to dependencies and child tasks?
5. **What if it does not finish?** Are cancellation, checkpointing, requeueing, rollback, or reconciliation clear?
6. **Does cleanup order match the dependency graph?** Have consumers stopped before dependencies close?
7. **Can we tell where shutdown is stuck?** Are phase durations, remaining budget, in-flight counts, and cleanup errors recorded?
8. **Have deadlines and forced paths been tested?** Are races, repeated signals, dependency hangs, and process kills simulated?

Waiting for in-flight work to complete requires a shared shutdown deadline and a budget split across stopping admission, draining, cancellation, cleanup, and exiting. Every sub-operation must receive the remaining budget; if each layer applies a full timeout, total duration can exceed the grace period. Draining starts only after new work sources stop; work unable to finish on time must be canceled, checkpointed, requeued, or reconciled per durability contracts. Only then close dependencies and resources in order, keeping a reserve for process exit.

For **the runtime of programs and software in general**, a shutdown procedure with clear deadlines, state transitions, ownership, and observability reduces data loss, prevents hanging on exit, preserves side effects, and coordinates properly with supervisors or operating systems.
