# Ordering the Closing of Dependencies, Threads, Connections, and External Resources

## Learning objectives

In the **Shutdown and Cleanup** chapter of **RUNTIME_FUNDAMENTALS — Understanding runtimes independent of programming languages**, this lesson helps you:

1. Identify dependency relationships among components and resources while a program runs.
2. Order shutdown so consumers stop before the providers they use.
3. Distinguish stop, drain, cancel, join, close, release, and destroy.
4. Stop threads, workers, timers, callbacks, and async tasks without freeing data prematurely.
5. Close servers, connection pools, sockets, and external dependencies according to their lifecycles.
6. Manage transactions, leases, subscriptions, and child processes when an application exits.
7. Design graceful shutdowns with deadlines and handle cleanup failures.
8. Ensure shutdown is safe when invoked multiple times or from multiple sources.
9. Test teardown ordering, detect resource leaks, and prevent data loss.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to a single programming language. The principles apply to processes, services, workers, desktop apps, embedded programs, and distributed systems. Specific API names depend on the language, runtime, OS, libraries, and protocols of external resources.

## 1. Shutdown is an ordered procedure

When a program ends, merely stopping the process does not automatically reclaim everything properly. While running, a program may be:

- Accepting new requests or messages.
- Processing in-flight requests.
- Running threads or workers reading data.
- About to invoke callbacks or timers.
- Waiting on incomplete asynchronous I/O.
- Holding connections to databases or network services.
- Holding locks, leases, transactions, or subscriptions.
- Running active child processes or devices.
- Holding unflushed or uncheckpointed data in buffers.

Closing a resource while another component still uses it can cause errors. Stopping a process while skipping cleanup can leave external systems holding connections, leases, locks, or unfinished work.

**Proper shutdown is the process of stopping new work creation, finishing or canceling running work, and then releasing resources according to dependency relationships.**

~~~mermaid
flowchart TD
    A["Receive shutdown request"] --> B["Stop accepting new work"]
    B --> C["Drain or cancel pending work"]
    C --> D["Wait for threads, callbacks, and I/O to finish"]
    D --> E["Close consumers and dependent components"]
    E --> F["Release external connections and resources"]
    F --> G["Destroy contexts and underlying resources"]
    G --> H["Process exits"]
~~~

This is a general sequence. Real systems may need to interleave certain steps—for instance, keeping connections open while workers drain so in-flight requests can complete. Follow dependencies and each API's contract.

## 2. Consumers and providers

To determine shutdown order, distinguish:

- **Provider:** a component supplying a resource or service to another component.
- **Consumer:** a component using that resource or service.

Examples:

| Consumer | Provider |
| --- | --- |
| Request handler | Database connection pool |
| Worker | Work queue |
| Callback | User context |
| Timer callback | Timer service and objects accessed by callback |
| HTTP client | DNS/TLS/network subsystem per runtime contract |
| Parser | File or input buffer |
| Child process controller | Process handle and IPC channel |
| Device operation | Device context and driver |

If a provider is destroyed while a consumer remains active, the consumer may access invalid resources or fail to finish.

**Fundamental rule:** stop consumers first, and only then release the providers they depend on.

## 3. Dependency graphs and teardown order

A program can have many nested dependency relationships:

~~~text
Application context
  -> Request server
      -> Request handlers
          -> Database pool
          -> Cache
  -> Worker pool
      -> Work queue
          -> Shared state
  -> Timer service
      -> Timer callbacks
          -> Application context
  -> Event subscription
      -> Callback context
~~~

Arrows in the diagram indicate that the preceding component uses the subsequent component. On shutdown, stop and release consumers before providers.

~~~mermaid
flowchart TD
    A["Application context"] --> B["Request server"]
    B --> C["Request handlers"]
    C --> D["Database pool"]
    A --> E["Worker pool"]
    E --> F["Work queue"]
    A --> G["Timer service"]
    G --> H["Timer callbacks"]
    A --> I["Event subscription"]
    I --> J["Callback context"]
~~~

For acyclic nested dependencies, reverse topological order of the dependency graph can guide teardown planning. Independent resources can be closed concurrently if APIs are safe and no hidden dependencies exist.

### Dependency cycles

If A needs B to shut down while B needs A, the system has a dependency cycle. Simply reversing the order cannot resolve it. Design a dedicated shutdown protocol, such as:

- Separating a control channel that outlives both components.
- Splitting shutdown into phases: stop taking work, drain, then release.
- Delegating coordination to a central owner.
- Breaking the cycle by separating state or interfaces.

Detect dependency cycles during design rather than waiting for shutdown to deadlock.

## 4. Distinguishing stop, drain, cancel, join, close, and destroy

These operations often appear together yet carry distinct meanings:

| Operation | Meaning |
| --- | --- |
| **Stop** | Ask a component to stop accepting or generating new work |
| **Drain** | Let already-accepted work finish per policy |
| **Cancel** | Request cancellation of pending or running work |
| **Join / wait** | Wait for a thread, worker, or task to terminate |
| **Close** | Close a handle or access channel |
| **Release** | Return a resource/lease to its owner or pool |
| **Unregister** | Deregister a callback, event, or subscription |
| **Destroy** | Tear down an object/context and free internal state |
| **Flush** | Push buffered data to the next layer |
| **Commit / rollback** | End a transaction with the chosen outcome |

A `stop` call may only switch state; it does not necessarily wait for workers to finish. A `cancel` call may only issue a request; the operation may still use buffers until completion. A `close` call does not necessarily wait for every consumer to stop.

Read API semantics instead of guessing from function names.

## 5. Phases of graceful shutdown

A common design splits shutdown into phases:

1. **Quiesce:** announce the system is stopping and stop admitting new work.
2. **Drain:** let in-progress work finish within allowed time.
3. **Cancel:** request cancellation of remaining work when drain time expires or per policy.
4. **Join:** wait for active threads, workers, and callbacks to exit.
5. **Release:** close external connections, subscriptions, transactions, and resources.
6. **Destroy:** free contexts, queues, allocators, or internal state.
7. **Exit:** record outcomes and terminate the process.

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Quiescing: shutdown requested
    Quiescing --> Draining: stop accepting work
    Draining --> Cancelling: deadline / policy
    Draining --> Joining: work completed
    Cancelling --> Joining: cancellation requested
    Joining --> Releasing: workers stopped
    Releasing --> Destroying: external resources released
    Destroying --> Stopped
    Stopped --> [*]
~~~

Not every application needs every phase. A short-lived CLI might only flush and close files. A service with many workers and active requests needs a fuller sequence.

## 6. Stopping new work intake before cleaning up resources

If a system keeps accepting requests while closing dependencies, races can occur between new requests and shutdown.

Example:

1. Shutdown starts closing the database pool.
2. The server still accepts requests.
3. A request handler tries to acquire a connection.
4. The pool is already closing and rejects or errors out.

A safe sequence typically is:

- Mark the service as stopping.
- Stop accepting new connections or requests.
- Remove the instance from service discovery/load balancers if applicable.
- Reject or queue new work per policy.
- Only then drain already-accepted requests.

### Readiness and liveness

A service can signal not-ready before the process actually stops. This gives orchestrators time to stop routing new requests while existing ones finish.

Liveness and readiness mean different things. Do not use a single state to both declare the service is not taking new work and conclude the process is dead.

## 7. Draining in-flight requests and messages

Draining gives accepted work an opportunity to finish.

For HTTP servers:

- Stop accepting new requests.
- Let in-progress requests finish within the grace period.
- Close or reject new keep-alive requests per policy.
- When the deadline expires, cancel or close remaining requests.

For message workers:

- Stop fetching new messages.
- Finish the message currently being processed.
- Acknowledge only after side effects reach the contract's required state.
- If unable to finish, let the message retry/redeliver per broker semantics.

Never acknowledge a message solely because the process is about to exit. That risks losing unfinished work.

### Bounded draining

If a request or message could run indefinitely, drain cannot wait forever. Establish a deadline and policy:

- Allow completion if within time.
- Cancel when the grace period expires.
- Record canceled work.
- Use idempotency/checkpoints so the next run can recover.

## 8. Stopping threads and workers

Threads or workers may be:

- Reading from a queue.
- Performing I/O.
- Holding a lock.
- Accessing shared state.
- Waiting on a timer or condition.
- Invoking callbacks or external dependencies.

Shutting down a worker pool typically involves:

1. Set the stopping state.
2. Prevent enqueueing new work.
3. Wake waiting workers.
4. Drain or cancel the queue per policy.
5. Let workers exit their loop.
6. Join each worker.
7. Once workers stop, destroy the queue and shared state.

~~~text
stop_accepting_jobs()
signal_workers_to_stop()
wait_for_queued_jobs_until(deadline)
cancel_remaining_jobs_if_required()
join_all_workers()
destroy_work_queue()
destroy_shared_worker_state()
~~~

This is pseudocode. Operation names and semantics depend on the thread API or worker framework.

### Why join before destroying shared state?

Joining confirms the thread has exited under the API contract. Destroying queues or shared state before workers stop accessing them risks workers reading freed memory or using closed handles.

Do not merely flip a stop flag and immediately free everything. Stop request and worker termination are two separate points in time.

## 9. Blocked threads and wake-up mechanisms

A worker may miss a stop flag because it is blocked in:

- Queue waits.
- Condition variables.
- Semaphore waits.
- Socket reads.
- File I/O.
- Sleeps or timers.
- Device APIs.

Flipping a boolean does not guarantee the worker wakes up to read it.

Common approaches:

- Send a sentinel or shutdown message into the queue.
- Signal conditions/semaphores per contract.
- Use a cancellation token or event.
- Use finite timeouts so workers re-check state.
- Cancel I/O or close channels if the API guarantees safe waiter wake-up.
- Use the event loop's dedicated wake-up mechanism.

Never close a shared handle solely to wake a thread unless the API guarantees that operation is safe. Another thread may be using that same handle in a different operation.

## 10. Timers, callbacks, and event subscriptions

Timers and subscriptions fire callbacks that may be invoked after shutdown starts.

A sequence usually required:

1. Stop scheduling new timers.
2. Cancel pending timers.
3. Unregister subscriptions to block new events.
4. Identify callbacks already started or pending.
5. Wait for callbacks to complete or use an API barrier.
6. Only then destroy callback contexts and objects accessed by callbacks.

### Canceling a timer does not always cancel an active callback

A timer may already have dispatched its callback to a worker before cancellation. Depending on the API, canceling may only stop the next firing. Running callbacks still need to be awaited or coordinated.

Likewise, unregistering a callback may stop new events without necessarily waiting for an executing callback to finish.

### Callback context lifetime

If a callback holds a reference to an object, the object must stay alive until the last callback is no longer running. Use:

- Reference counting.
- Join/barriers.
- Callback completion counters.
- Owner threads.
- Explicit shutdown handshakes.

Choose a mechanism matching the callback model and avoid freeing contexts under the assumption that unregistration is always synchronous.

## 11. Asynchronous I/O and pending operations

Asynchronous I/O can continue accessing buffers, request contexts, and connections after the initiating call returns.

Shutdown must determine:

- Whether to stop submitting new I/O.
- Whether to cancel pending operations.
- Whether completion callbacks are always called after cancel.
- Until when buffers must remain alive.
- Who is responsible for closing handles.
- Whether completion queues or event loops must drain.

~~~text
stop_submitting_new_io()
request_cancel_for_pending_io()
continue_processing_completions()
wait_until_no_operation_uses_buffers()
close_io_handle()
release_buffers_and_contexts()
~~~

Closing the event loop before receiving final completions can leave callbacks unprocessed and resources held. Freeing buffers before completion can let operations touch invalid memory.

## 12. Event loops and schedulers

An event loop typically manages:

- Socket readiness.
- Timers.
- Callbacks.
- Task/coroutine scheduling.
- Completion events.
- Internal queues.

Shutting down an event loop must ensure no remaining components still rely on the loop to finish cleanup.

One approach:

1. Stop registering new events.
2. Stop accepting new I/O or tasks.
3. Let running callbacks finish.
4. Cancel timers and event subscriptions.
5. Process pending completions.
6. Close handles registered with the loop.
7. Stop the loop and join the thread owning the loop.
8. Destroy the loop context.

If the loop is the sole executor for connection-closing callbacks, do not stop the loop before those callbacks finish.

## 13. Closing servers and listeners

A server usually owns a listener and multiple active client connections.

A graceful shutdown procedure:

- Report that the service no longer accepts new requests.
- Stop accepting new connections.
- Stop opening new sessions or streams.
- Drain running requests.
- Finish responses or close connections per protocol.
- Cancel requests past the deadline.
- Close remaining connections.
- Release the listener and server context.

Closing the listener only stops or ends new acceptance according to OS semantics; it does not automatically ensure every request has finished processing.

### Keep-alive and idle connections

Keep-alive connections can exist with no active requests running. Shutdown policy must decide:

- Keep idle connections during the grace period or close immediately?
- Send protocol-level shutdown/GOAWAY?
- Wait for active streams?
- Cap time for slow clients?

Details depend on the protocol, such as HTTP/1.1, HTTP/2, WebSockets, or custom protocols.

## 14. Connection pools and dependency clients

A connection pool is a provider for request handlers or workers. Never destroy the pool while consumers are still acquiring or using connections.

A possible sequence:

1. Stop new requests/workers.
2. Wait for requests using connections to finish.
3. Prevent new acquisitions from the pool.
4. Return valid leases.
5. Close idle and remaining connections per policy.
6. Destroy the pool context.

If requests need the database to finish, keep the database pool open during the drain phase. Begin closing the pool only after no requests need it.

### Leases and broken connections

Connections borrowed from a pool must be returned per contract. If a connection is broken, mark it for pool eviction rather than returning it as healthy.

Do not let callers directly close the underlying socket inside a pool if the API requires releasing the lease. Also do not destroy the pool before leases are reclaimed.

## 15. Transactions, buffers, and data needing flush

Shutdown may occur while data still sits in buffers:

- Unflushed file output.
- Unwritten logs.
- Unpublished messages.
- Uncommitted/unrolled-back database transactions.
- Unsaved checkpoints.
- Incomplete data replication.

Distinguish:

- **Flush:** pushing data from one layer's buffer to the next layer.
- **Sync/durable write:** requesting data be stored durably per storage semantics.
- **Commit:** confirming a transaction per database/service semantics.
- **Close:** ending a handle or channel.

A `close` call does not always guarantee data durability. Follow storage contracts and check errors on flush/sync/commit.

### Open transactions

During shutdown:

- Allow transactions to finish if within the grace period and business rules allow.
- Commit if all operations succeeded.
- Roll back if operations failed or were canceled.
- Never leave transactions open indefinitely.
- Record status if the commit outcome is unknown due to lost connectivity.

If uncertain whether the server committed, subsequent runs must look up the operation ID or business state before retrying.

## 16. External resources: leases, locks, and sessions

Some resources live outside the process:

- Distributed locks.
- Service leases.
- Login sessions.
- Message broker subscriptions.
- Reservations or claims.
- Temporary objects in cloud storage.
- Device ownership.

When a process terminates abnormally, cleanup code may not run. Hence, external resources need recovery mechanisms:

- Lease expiration/TTL.
- Heartbeats.
- Fencing tokens.
- Session timeouts.
- Server-side cleanup.
- Idempotent release.

### Explicit release vs. expiry

Explicit release frees resources promptly. Expiry acts as a fallback when a process crashes or disconnects. Do not rely solely on expiry if resources must be freed quickly so other systems can continue working.

With distributed locks, release only if the owner token still matches. An old client must never release a lock already re-granted to a new owner.

## 17. Child processes and IPC

A parent process may spawn child processes, pipes, socket pairs, or IPC channels.

Shutdown must decide:

- Stop sending new commands to the child.
- Send a protocol shutdown request if available.
- Close unused pipe ends.
- Wait for the child to exit.
- Collect exit status.
- If past the deadline, send terminate/kill per policy.
- Reap the child process and release the process handle.

Do not just close the handle in the parent and assume the child stopped. The child may keep running and hold files, sockets, or other resources.

If an IPC channel carries the child's final result, keep the channel open long enough to receive needed completion or exit status.

## 18. Devices, drivers, and hardware resources

An application may hold:

- Device contexts.
- GPU command queues.
- Buffers mapped to a device.
- DMA operations.
- Camera/audio streams.
- Device handles.

Shutdown must follow the API's exact sequence:

1. Stop submitting new commands.
2. Ask the device to stop or drain work.
3. Wait on fences/completions per semantics.
4. Unmap or release buffers once the device no longer accesses them.
5. Destroy the context and close the device handle.

Do not assume a destroy-context call waits for all DMA or GPU operations to finish unless the API guarantees it.

## 19. Deadlines and grace periods

Graceful shutdown cannot wait indefinitely. Establish an overall deadline and optionally budget each phase.

Illustrative example:

~~~text
Total shutdown budget: 30 seconds
  Stop accepting work: 2 seconds
  Drain active requests: 15 seconds
  Cancel and join workers: 8 seconds
  Release external resources: 3 seconds
  Final flush and exit: 2 seconds
~~~

This is merely an illustrative split. Actual values depend on workload, service managers/orchestrators, and SLAs.

### Avoid independent unbounded per-component timeouts

If 10 components sequentially wait 30 seconds each, total shutdown can drag on for minutes. Pass down a shared deadline or remaining time so phases stay within the overall budget.

When the deadline expires:

- Stop waiting on work that cannot complete.
- Issue cancellation/termination per policy.
- Record uncleaned resources or operations.
- Allow the supervisor to perform forced termination if needed.

Never pretend shutdown succeeded if workers are still running or resources remain held.

## 20. Graceful shutdown vs. forced termination

**Graceful shutdown** gives the program a chance to stop orderly. **Forced termination** ends the process when a deadline or policy demands it, potentially skipping in-process cleanup.

A resilient system prepares for both:

- Write state/checkpoints frequently enough.
- Use transactions and idempotency for side effects.
- Use leases/TTLs for external resources.
- Never rely solely on destructors or end-of-process cleanup.
- Provide startup recovery for unfinished work.
- Separate normal shutdown from crashes/kills in telemetry.

Forced termination may be necessary when a process deadlocks or hangs. However, if it happens frequently, investigate which phase graceful shutdown is getting stuck in.

## 21. Shutdown may be invoked multiple times

Shutdown requests can come from:

- A user clicking Exit.
- A service manager sending a stop signal.
- A health supervisor requesting a restart.
- A component detecting a severe error.
- An orchestrator deadline or cancellation.

Two sources can request shutdown nearly simultaneously. Uncontrolled parallel cleanup can cause double closes or destroy objects while another thread is cleaning up.

### Idempotent shutdown

Shutdown design should handle repeated calls:

- Only one caller becomes the owner of teardown.
- Other callers wait on the same completion or receive the stopping status.
- State transitions are synchronized.
- Each resource is released the exact number of times required by its contract.
- Cleanup errors are recorded without arbitrarily rolling back state.

~~~text
request_shutdown():
    lock(state)
    if state == STOPPED:
        unlock(state)
        return
    if state == STOPPING:
        wait_for_shutdown_completion()
        return
    state = STOPPING
    unlock(state)

    perform_ordered_cleanup()
    state = STOPPED
~~~

This is pseudocode. Waiting for completion must not hold locks needed by cleanup; state transitions and wait primitives must be designed to avoid deadlocks.

## 22. Cleanup failures and secondary errors

A cleanup step can fail:

- File flush returns an error.
- Transaction commit has an unknown outcome.
- Unsubscribe times out.
- Worker fails to terminate.
- Connection close errors out.
- Device fails to finish shutdown.
- Child process refuses to exit.

Stopping all cleanup on the first error can leak independent downstream resources.

### Aggregating multiple cleanup errors

One strategy:

1. Record the first error and context.
2. Continue cleaning up independent resources that can be closed safely.
3. Do not release a provider if consumers remain active.
4. Mark uncleaned resources for recovery.
5. Return a shutdown result with status and list of errors.

Do not blindly retry a release if the first attempt may have succeeded server-side with a lost response. Use idempotent semantics or check state before retrying.

### Preserve primary error

If the application is shutting down due to a business error or crash trigger, cleanup errors must not mask the original cause. Preserve the primary error and record cleanup errors separately.

## 23. Resource ownership during shutdown

Before teardown, know who owns each resource:

| Resource | Typical owner | Precondition before release |
| --- | --- | --- |
| Worker thread | Worker pool | Worker stopped and joined |
| Work queue | Worker manager | No workers accessing it |
| Timer callback context | Component registering callback | Timer canceled and no callbacks running |
| Database pool | Application/service | Requests and workers no longer use connections |
| Connection lease | Request/worker | Operation finished or lease reclaimed |
| Event subscription | Event consumer | New events stopped and running callbacks finished |
| Async buffer | Operation owner | Completion confirms no I/O uses buffer |
| Child process handle | Process supervisor | Child exited and reaped |
| Device buffer | Device context owner | Device operations completed |

Never assign the same resource to multiple independent owners without a shared ownership protocol. When ownership transfers, shutdown must know the current owner.

## 24. Observing and logging shutdown

Shutdown frequently occurs under system stress or during release rollouts. Logs must show which phases completed and where shutdown got stuck.

Record:

- Shutdown reason and request source.
- Start time and deadline.
- Service/process identity.
- Active requests, messages, and workers.
- Pending operation count.
- Phase transitions and durations.
- Counts of released/unreleased resources.
- Cancellation and timeout counts.
- Cleanup errors and associated resources.
- Final exit status.

### Avoid excessive logging

Logging once per resource in a large system can create a burst right at shutdown. Log summaries per resource type, plus detailed entries for errors or resources lingering past the deadline.

Never write credentials, sensitive payloads, or raw secrets into shutdown logs.

## 25. Testing shutdown order

Tests must verify order and preconditions, not merely check whether the process exits.

Scenarios to include:

- Shutdown with no active requests.
- Shutdown with requests in flight.
- Shutdown with items remaining in queues.
- Workers blocked waiting on queues.
- Callbacks running during unregistration.
- Timers firing concurrently with shutdown.
- Pending async I/O.
- Connection pools with active leases.
- Uncommitted transactions.
- Child processes not yet exited.
- Incomplete device operations.
- Two callers requesting shutdown concurrently.
- Initial cleanup step failing.
- Deadline expiring before drain finishes.
- Forced termination followed by startup recovery.

### Checking invariants

- No new work accepted after transitioning to stopping.
- Consumers never access providers after providers are destroyed.
- Workers are joined before destroying shared queues/state.
- Callback contexts stay alive until the last callback finishes.
- Buffers stay alive until I/O completion.
- Connection pools close only after leases are reclaimed or handled per policy.
- Every resource is released under its ownership contract.
- Repeated shutdown causes no double closes.
- Expired deadlines report incomplete/forced, not graceful success.

Fake resources recording event sequences can verify ordering. For real systems, add integration tests because mocks do not fully replicate OS, network, or driver semantics.

## 26. Practical examples

### Example A — HTTP service with workers and a database pool

The service receives a stop request. It reports not ready, stops accepting new connections, and waits for running requests. Workers finish already-accepted jobs. Once handlers and workers no longer need the database, the service closes the pool, flushes logs, and destroys the application context.

Closing the database pool before draining requests can make in-flight handlers fail while acquiring or using connections.

### Example B — Worker pool blocked on a queue

Workers are waiting on an empty queue. Shutdown flips a stop flag without waking the condition wait, causing join to hang forever. The fix is signaling shutdown or enqueueing sentinels per contract, then joining workers before destroying the queue.

### Example C — Async socket and buffer

A client submits an async write. Shutdown calls cancel and frees the buffer immediately. The completion callback subsequently touches a freed buffer. Wait for completion/cancel acknowledgment before releasing the buffer and closing the socket per API.

### Example D — Timer callback holding the application context

A timer already dispatched a callback to a worker. Shutdown cancels the timer and immediately destroys the application context. The callback is still running and accesses the destroyed context. Prevent new dispatches, cancel the timer, wait for running callbacks, and only then destroy the context.

### Example E — Distributed lock

A worker holds a distributed lease while processing a job. The process is killed before releasing it. Lease expiry lets the system reclaim it after the TTL; a fencing token prevents the old owner from continuing to write after the lease is granted to a new owner.

### Example F — Child process

A parent application closes its IPC pipe and exits, yet the child keeps running and writing files. The supervisor must send a shutdown request, wait for the child to exit, collect its exit status, and only force-terminate when the deadline expires.

## 27. Shutdown design procedure

1. List processes, threads, workers, callbacks, connections, and external resources.
2. Identify owners and consumers for each resource.
3. Draw the dependency graph, marking cycles and hidden dependencies.
4. Choose a state machine: running, quiescing, draining, stopping, stopped.
5. Define how new work admission stops at each entry point.
6. Define drain/cancel policies for each work type.
7. Define join/completion preconditions before release.
8. Order releases according to dependencies.
9. Set the overall deadline and grace period.
10. Define handling for cleanup failures and forced termination.
11. Design idempotent shutdown for multiple callers.
12. Emit telemetry for each phase and uncleaned resource.
13. Test races, timeouts, repeated shutdowns, and crash recovery.

## 28. Practical principles

1. **Draw the dependency graph:** identify who uses which resources.
2. **Stop consumers before providers:** never destroy dependencies while consumers remain active.
3. **Stop new work admission first:** avoid new requests entering during teardown.
4. **Drain with a deadline:** let current work finish within a bounded budget.
5. **Cancel and wait for completion:** a cancel request does not mean the operation stopped.
6. **Join before destroying shared state:** ensure threads/workers no longer access it.
7. **Handle callbacks and timers:** block new callbacks and wait for running ones.
8. **Keep the event loop alive long enough:** completions must be processed before the loop stops.
9. **Close pools after reclaiming leases:** running requests may still need dependencies.
10. **Flush/commit per semantics:** close does not automatically guarantee durable data.
11. **Use TTLs and recovery for out-of-process resources:** cleanup code may not run on crash.
12. **Idempotent shutdown:** multiple stop requests must not cause double releases.
13. **Preserve primary errors:** record cleanup errors separately so they do not mask the root cause.
14. **Prepare for forced termination:** checkpoints, idempotency, and recovery for unfinished state.
15. **Test ordering and invariants:** verify consumers stopped before providers.

## 29. Self-check exercises

**Question 1.** Why must shutdown consider the dependency graph?

**Suggested answer:** Because one component may still use resources supplied by another; closing a provider too early causes use-after-close, failed operations, or inability to clean up.

**Question 2.** How does stop differ from join?

**Suggested answer:** Stop asks a component to stop accepting or generating new work; join waits for the thread/worker to actually terminate.

**Question 3.** Why stop accepting new requests before closing the database pool?

**Suggested answer:** New request handlers may need connections; stopping admission and draining existing requests ensures the pool closes only when no consumers remain.

**Question 4.** Does canceling async I/O allow freeing buffers immediately?

**Suggested answer:** Not necessarily. Wait for completion or confirmation under the contract that the operation no longer accesses the buffer.

**Question 5.** Why join workers before destroying the queue?

**Suggested answer:** Workers may still be reading the queue; joining confirms workers have terminated before the provider is destroyed.

**Question 6.** Does unregistering a callback guarantee a running callback has finished?

**Suggested answer:** Not every API guarantees this; a barrier, completion signal, or dedicated wait mechanism is needed.

**Question 7.** Why do external resources need TTLs or lease expiry?

**Suggested answer:** A process can crash or be killed before cleanup runs; expiry reclaims left-behind resources.

**Question 8.** How does idempotent shutdown help when two sources send stop requests concurrently?

**Suggested answer:** Only one teardown owner performs cleanup; other callers await completion or observe status, avoiding double closes.

**Question 9.** When the grace period expires and workers have not stopped, what should happen?

**Suggested answer:** Issue cancellation/termination per policy, record unfinished work, and rely on checkpoints/recovery; never report graceful shutdown success.

## 30. Key takeaways

Safe shutdown begins by stopping new work intake, then draining or canceling running work, waiting for threads/callbacks/I/O to actually finish, and finally releasing resources. **Consumers must stop before providers**: join workers before destroying queues, wait on callbacks before destroying contexts, finish I/O before releasing buffers, and reclaim leases before closing pools.

Stop, drain, cancel, join, close, release, and destroy carry distinct semantics. Use a dependency graph to set ordering, deadlines to bound graceful shutdown, a state machine to handle multiple stop requests, and telemetry to see which phase fails. For resources outside the process, leases/TTLs and recovery are essential because cleanup does not always run after crashes. **A shutdown is considered complete only once consumers have stopped and all resources have been released or explicitly recorded for recovery.**
