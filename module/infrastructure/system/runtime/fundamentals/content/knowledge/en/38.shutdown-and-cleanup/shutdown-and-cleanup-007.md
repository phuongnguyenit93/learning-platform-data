# End-of-Lifecycle Cleanup Functions and Cases Where They Do Not Execute

A program often needs to release resources when an operation finishes, an object reaches the end of its lifetime, a worker stops, or an entire process shuts down. A cleanup function may close files, return connections to a pool, release locks, cancel subscriptions, flush buffers, or notify dependencies that work has completed.

However, **not every exit path runs through cleanup functions**. A process can be forcibly terminated, crash, run out of memory, lose power, or be stopped by the operating system before the runtime gets a chance to invoke cleanup hooks. Even when a cleanup function is called, it can fail, time out, or complete only partially. Therefore, cleanup is an essential part of lifecycle management, yet it cannot serve as the sole mechanism guaranteeing data and external state remain consistent.

This lesson belongs to the **Shutdown and Cleanup** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope means the runtime of **programs and software in general**, not tied to a specific programming language. The concepts apply to processes, threads, tasks, objects, modules, services, and resources managed by the operating system or external services. Exact hook mechanisms and guarantees depend on the runtime, operating system, and resource APIs.

## 1. What is cleanup in a program's lifecycle?

**Cleanup** is the set of operations that restore resources or state to a valid state when a scope of work or a component ends.

Examples:

- Closing files and flushing buffers.
- Returning connections to a pool or closing connections.
- Freeing manually managed memory.
- Releasing locks, semaphores, or reservations.
- Canceling timers and callbacks.
- Unsubscribing from event sources.
- Stopping threads or workers spawned by the component.
- Deleting temporary files.
- Flushing log/telemetry buffers.
- Completing or rolling back transactions.
- Sending shutdown notifications to dependencies.

Cleanup can happen at many scopes:

| Scope | Example | Timing |
| --- | --- | --- |
| Operation | Closing a file after reading | When the operation finishes |
| Scope/task | Canceling a subscription or returning a resource | When leaving the scope/task |
| Object | Releasing resources owned by an object | When the object is disposed/finalized |
| Worker/thread | Stopping job intake, draining, or canceling tasks | When the worker stops |
| Module/component | Canceling callbacks, closing private pools | When unloading the module |
| Process/runtime | Closing listeners, flushing data, stopping background workers | When the application shuts down |

A system can have multiple cleanup functions across different layers. They require clear ownership and execution order.

## 2. Cleanup functions and finalization hooks

A **cleanup function** is an operation invoked to release or finish a resource/lifecycle. A **finalization hook** is a mechanism invoked by the runtime when an object, module, or process reaches a termination milestone under platform rules.

Common forms:

- Explicit close/dispose/release.
- Scope-exit or deferred cleanup.
- Destructors or object finalizers.
- Module unload callbacks.
- Worker shutdown hooks.
- Process exit handlers.
- Runtime shutdown callbacks.
- Operating-system resource reclamation.

Names do not imply identical guarantees. An explicit close called by the program may have deterministic semantics; a GC finalizer may run late or never run before process exit; a process exit handler may run only on certain exit paths.

### 2.1. Deterministic cleanup

**Deterministic cleanup** occurs when the program proactively invokes cleanup at a well-defined point, such as the end of an operation or upon exiting a scope.

Conceptual example:

~~~text
resource = acquire_resource()
try:
    perform_work(resource)
finally:
    release_resource(resource)
~~~

If control flow passes through `finally` or an equivalent scope-cleanup mechanism, the program can better predict release timing. Still, guarantees depend on the exit path and runtime semantics; a forcibly terminated process can bypass even scoped cleanup.

### 2.2. Nondeterministic finalization

Some runtimes detect unreachable objects and schedule finalizers. Execution timing is typically decided by the garbage collector or runtime.

Finalizers may:

- Run after an unpredictable delay.
- Run on a dedicated runtime thread.
- Never run before process exit.
- Be delayed because GC has not run yet.
- Encounter errors or be restricted by the runtime.
- Keep objects alive longer than expected while awaiting finalization.

Consequently, finalizers are unsuitable for releasing scarce resources on time or executing critical side effects.

## 3. Cleanup vs. garbage collection

**Garbage collection (GC)** reclaims memory of unreferenced objects according to runtime rules. **Cleanup** handles resources and state with lifecycles that must be terminated.

GC is not synonymous with:

- Closing files immediately when objects are no longer used.
- Closing network connections promptly.
- Committing or rolling back transactions.
- Canceling timers or external subscriptions.
- Deleting temporary files.
- Sending shutdown notices to other services.
- Ensuring data has been durably persisted.

An unreachable object can still hold a file handle or connection until its finalizer runs. If many such objects accumulate, the process can exhaust handles even while the memory collector runs normally.

### 3.1. Memory lifetime vs. resource lifetime

Memory lifetime and resource lifetime can differ:

- Memory can be reclaimed when an object becomes unreachable.
- File handles should close when operations finish.
- Connections should return to pools immediately after use.
- Leases must be renewed or released on schedule.
- Transactions must commit/roll back before callers receive final results.

Manage resources via explicit APIs or scope-bound ownership rather than waiting on GC to choose when.

## 4. Not all program termination paths are the same

Cleanup hooks run only if the termination path passes through the mechanism invoking those hooks.

| Termination type | Can application cleanup run? | Notes |
| --- | --- | --- |
| Normal function return | Usually runs matching scope cleanup | Follows control flow and runtime semantics |
| Explicit close/dispose | Yes, if called and completed | Must handle release errors |
| Graceful shutdown | Has a chance to run shutdown sequence | May be bounded by deadlines or errors |
| Unhandled exception | Depends on runtime and how process exits | Some scope cleanups run during stack unwinding |
| Immediate/fast exit | May skip many hooks | Do not rely on cleanup handlers |
| Abort/fail-fast | Usually skips normal cleanup | Runtime prioritizes ending the process |
| Forced termination/kill | Application cleanup not guaranteed | Operating system reclaims process resources |
| Crash or memory corruption | Not guaranteed | Runtime may no longer be in a safe state |
| OOM termination | May lack memory to run cleanup | Handlers may not be called or fail to allocate |
| Power loss/machine reset | No opportunity to run code | Only durably stored data can survive |

~~~mermaid
flowchart TD
    A["Program needs to terminate"] --> B{"Can shut down safely?"}
    B -- "Yes" --> C["Stop admission and drain"]
    C --> D["Ordered cleanup"]
    D --> E["Exit"]
    B -- "No" --> F["Crash / kill / power loss / fail-fast"]
    F --> G["Application cleanup may not run"]
    G --> H["OS reclaims process resources"]
~~~

The table above describes general tendencies. Actual guarantees must be verified per exit type, runtime, and platform.

## 5. Function returns and scope exit

When a function returns normally, the runtime or language may perform scope-attached cleanup:

- Local resource wrappers close.
- Lock guards release locks.
- Deferred callbacks run.
- Temporary state is restored.
- Stack frames unwind.

If a function has multiple return branches, ensure all branches pass through the corresponding cleanup.

### 5.1. Exceptions and stack unwinding

Some runtimes perform stack unwinding as an exception propagates up the call stack. During unwinding, cleanup bound to exited scopes may execute.

However:

- Not all exception types unwind identically.
- Fatal errors or fail-fast may skip unwinding.
- Cleanup functions themselves can raise errors.
- Process termination can happen before unwinding completes.
- Runtimes may have differing settings for exceptions and termination.

Never assume an exception automatically means all cleanup ran.

### 5.2. Cleanup must not depend on a single return path

If a resource is acquired at the top of a function, every exit path must have a way to release it:

- Early returns.
- Exceptions.
- Cancellations.
- Timeouts.
- Errors acquiring a second resource.
- Partial initialization.

Scope-based cleanup or an ownership abstraction prevents omissions, yet exit paths that bypass scope cleanup still require scrutiny.

## 6. Explicit close/dispose and ownership

**Explicit cleanup** is when the caller or owner proactively calls an API to close/release a resource.

An ownership contract should answer:

- Who acquires the resource?
- Who is responsible for releasing it?
- Can ownership transfer to another component?
- Is the resource shared among multiple consumers?
- Is release idempotent?
- If release fails, who handles it?
- Can the resource be used after close?

### 6.1. Single owner vs. shared ownership

With a single owner, one component is responsible for releasing the resource. This model is easy to understand and verify.

With shared ownership, multiple components hold references or leases. Rules are needed to determine when the resource is finally released—for example, reference counts, leases, or an explicit coordinator.

Never let multiple components each believe they are the sole owner and each close the same resource unless the API supports it.

### 6.2. Borrowed resources

A component may borrow a resource without owning its lifetime. Borrowers must never arbitrarily close the owner's resource unless the contract permits it.

For example, a function receiving a caller-supplied file handle just reads data and returns; if the contract states the caller retains ownership, the function should not close that handle.

## 7. Cleanup order and dependencies

If resource A depends on resource B, closing order usually reverses creation order.

Example:

1. Create event loop.
2. Create connection pool using event loop.
3. Create workers using connection pool.
4. Accept requests.

On shutdown, usually:

1. Stop accepting new requests.
2. Stop or drain workers.
3. Close connection pool.
4. Stop event loop.

Closing the event loop before workers and the pool finish can cause dependent components' cleanup to fail.

~~~mermaid
flowchart TD
    A["Create event loop"] --> B["Create connection pool"]
    B --> C["Start workers"]
    C --> D["Accept work"]
    D --> E["Stop admission"]
    E --> F["Drain / stop workers"]
    F --> G["Close connection pool"]
    G --> H["Stop event loop"]
~~~

### 7.1. Dependency graphs rather than relying solely on registration order

In large systems, cleanup order should follow the dependency graph:

- Which component needs which component to clean up?
- Which components can close in parallel?
- Which components must remain active to emit telemetry?
- Which components must stay alive until the final step?

Reverse initialization order is a helpful rule when dependencies are constructed linearly, yet real graphs can be more complex and contain independent branches.

### 7.2. Parallel cleanup

Independent components can clean up concurrently to shorten shutdown time. However, ensure:

- No cross-dependencies exist.
- Concurrency is bounded.
- Per-component errors are collected.
- A shared deadline exists.
- Shared infrastructure is not closed while another component still uses it.

Never use parallel cleanup solely to shave time if doing so makes dependency ordering unsafe.

## 8. Partial initialization and cleanup

Initialization can fail midway. A component may already have:

- Opened files.
- Allocated memory.
- Spawned threads.
- Registered callbacks.
- Opened connections.

without yet reaching the READY state.

Cleanup must know which steps succeeded. Use state tracking or a resource registry to release only what was acquired.

~~~mermaid
flowchart TD
    A["NEW"] --> B["Acquire resource A"]
    B --> C["Acquire resource B"]
    C --> D["Register callback"]
    D --> E["READY"]
    C --> X["B failed"]
    D --> Y["Registration failed"]
    X --> R["Clean up acquired parts"]
    Y --> R
    R --> Z["FAILED / CLOSED"]
~~~

### 8.1. Do not assume constructor/init finished

If initialization fails before an object becomes fully initialized, destructors/finalizers may not run as expected, or the object may lack invariants required for cleanup.

Designs should:

- Initialize in verifiable steps.
- Record acquired resources.
- Use helpers with explicit ownership.
- Publish the component only after reaching READY.
- Roll back already-acquired parts when a later step fails.

### 8.2. Cleanup must handle incomplete states

A cleanup function may be called when:

- No resources have been acquired yet.
- Only a subset was acquired.
- Partial cleanup already ran.
- A resource expired on its own.
- A resource was already closed by another component.

It must handle these valid states without further damaging the system.

## 9. Idempotent cleanup

**Idempotent cleanup** means invoking cleanup multiple times does not corrupt state or repeat erroneous side effects.

Example:

~~~text
close():
    if state == CLOSED:
        return

    state = CLOSING
    release_owned_resources()
    state = CLOSED
~~~

This pseudocode merely illustrates the idea. In multithreaded systems, state transitions and releases must be synchronized; setting CLOSED before release completes can mask failures.

Idempotence helps when:

- Shutdown signals arrive multiple times.
- Retrying cleanup after transient failures.
- Callers and owners can both request close per contract.
- Recovery workers rerun a step.
- Process shutdown is triggered by multiple sources.

### 9.1. Idempotent does not mean ignoring errors

If the first close failed, subsequent calls must not automatically report success merely because state changed to CLOSED. Distinguish:

- OPEN.
- CLOSING.
- CLOSED.
- CLEANUP_FAILED or PARTIALLY_CLOSED.

Retry policies should reflect the resource type and API semantics.

## 10. Reentrancy and nested cleanup

**Reentrancy** occurs when cleanup is called again—directly or indirectly—while a previous cleanup is still executing.

Example:

- A shutdown handler calls component A.
- A cleans up and A's callback calls the shutdown coordinator.
- The coordinator calls A's cleanup again.

Without state guards, the system can double-free, double-close, or deadlock.

Safeguards:

- Use a clear state machine.
- Mark CLOSING synchronously.
- Avoid holding broad locks when calling external callbacks.
- Define which callbacks are permitted to call back in.
- Design idempotent cleanup.
- Detect recursion or shutdown re-entry if needed.

## 11. Cleanup functions can fail

Cleanup is not guaranteed to succeed. It may encounter:

- Buffer flush failures.
- Lost network peers.
- Filesystem errors.
- Transaction rollback timeouts.
- Already-closed resources.
- Revoked permissions.
- Inactive dependencies.
- Threads failing to stop within the deadline.

Policies must specify:

- Stop cleanup immediately or proceed with other resources?
- How many retries?
- Where to log errors if the logger is shutting down?
- What status to return to callers?
- Should resources be flagged for later reconciliation?

### 11.1. One cleanup failure should not block all remaining cleanup

If closing one file fails, the system may still need to release locks, stop workers, and close other connections. Collect per-component errors and aggregate them afterward.

However, if one cleanup step is a prerequisite for the next, you cannot always plow ahead blindly. Apply dependency policies: fail fast along dependent branches, continue along independent ones.

### 11.2. Do not arbitrarily throw new exceptions from cleanup

Cleanup often runs when the program already has an initial error. If cleanup throws a second exception that overwrites the original error, diagnosis becomes harder.

Prefer:

- Preserving the original error.
- Recording cleanup failures as secondary errors.
- Avoiding exceptions escaping destructors/finalizers unless platform semantics safely support it.
- Returning aggregated results from explicit shutdown APIs when possible.
- Never silently ignoring critical cleanup errors.

## 12. Cleanup and exception safety

An operation can mutate state before an error occurs. Cleanup must return the system to a valid state or clearly record what completed.

Conceptual guarantee levels:

- **No-throw cleanup:** cleanup does not let exceptions escape outward.
- **Basic guarantee:** after an error, basic invariants remain intact, even if state changed.
- **Strong guarantee:** a failed operation leaves no observable changes, typically requiring rollback/transactions.
- **No-fail guarantee:** the operation is designed never to fail under contract conditions; apply cautiously since I/O and external dependencies can always fail.

Not every resource supports rollback. Closing a socket cannot undo bytes already sent. Deleting a file is not always reversible. Cleanup must reflect the true semantics of the operation.

## 13. Finalizers and destructors: key limitations

Destructors/finalizers can help reclaim resources when explicit cleanup is missed, yet they have limitations:

- Invocation timing can be nondeterministic.
- Ordering among objects is not always guaranteed.
- Finalizers may run on special threads.
- Runtime shutdown may skip calling finalizers.
- Finalizers may resurrect objects or create new references depending on the runtime.
- A slow finalizer can back up the finalization queue.
- External resources may already have expired before the finalizer runs.

### 13.1. Do not use finalizers for correctness-critical work

Never rely on finalizers to:

- Commit transactions.
- Write critical data.
- Send payments or notifications.
- Release leases on time.
- Close listeners requiring ordered shutdown.
- Confirm job completion.

These tasks need explicit operations or stateful confirmation protocols.

### 13.2. Destructors and finalizers are not portable concepts

Some systems have deterministic destructors; some have GC-coupled finalizers; some have both. Never infer one language or runtime's semantics from the name alone. Check the actual platform's guarantees regarding timing, threads, exceptions, and process exit.

## 14. Process exit handlers and runtime shutdown hooks

Some runtimes provide callbacks on normal process or runtime shutdown paths. Hooks can be used to:

- Stop background services.
- Flush logs.
- Close listeners.
- Stop workers.
- Record final statistics.
- Release process-level resources.

However, hooks typically apply only to a subset of exit types.

They may not run when:

- The process is force-killed.
- The runtime aborts/fails fast.
- The process crashes severely.
- The OOM killer terminates the process.
- The host loses power or resets.
- An exit path bypasses the runtime shutdown sequence.

Never place your sole guarantee for critical data inside a process exit handler.

## 15. Signals and termination requests

Some operating systems send signals or termination notifications to request a process to stop. Some runtimes translate them into callbacks or cancellation events; some signal handlers have strict limits on permitted operations.

### 15.1. Signal handlers must be minimal

In environments with async-signal-safety rules, handlers must not:

- Call complex logging frameworks.
- Allocate memory arbitrarily.
- Acquire mutexes that may already be held.
- Call non-async-signal-safe APIs.
- Perform network I/O or lengthy cleanup.

A common pattern is having the handler solely set a flag or signal a control loop via a safe mechanism; actual shutdown executes in normal program context.

Exact mechanisms depend on OS and runtime. Not every callback triggered by a termination signal shares the exact same constraints.

### 15.2. Grace period and force kill

An orchestrator or service manager can send a shutdown request, wait for a window, and then forcibly terminate if the process has not exited.

Applications must know this deadline and set an internal cleanup deadline slightly shorter to allow time to finish and exit. If cleanup runs over time, the process may be killed mid-cleanup.

## 16. Graceful shutdown

**Graceful shutdown** is the procedure letting an application finish active work, stop accepting new work, and clean up resources in order.

A typical sequence:

1. Transition state to STOPPING.
2. Stop accepting new requests/jobs.
3. Return not-ready status or deregister from routing.
4. Drain in-flight requests within the time limit.
5. Cancel or defer non-essential background work.
6. Stop workers and schedulers.
7. Flush/close dependencies and resources.
8. Flush required telemetry.
9. Record final status and exit.

~~~mermaid
flowchart TD
    A["RUNNING"] --> B["STOPPING"]
    B --> C["Stop admission / mark not-ready"]
    C --> D["Drain in-flight work"]
    D --> E["Cancel remaining work at deadline"]
    E --> F["Close workers and dependencies"]
    F --> G["Flush critical state"]
    G --> H["CLOSED"]
~~~

### 16.1. Readiness and liveness

In orchestrated services, readiness generally indicates whether an instance should receive new traffic; liveness generally indicates whether the process is still operational per probe criteria.

On shutdown:

- Transition readiness to false before draining.
- Do not necessarily fail liveness immediately.
- Avoid accepting new requests while deregistration propagates.
- Account for load balancer/service discovery delays.

Probe names and semantics depend on the deployment platform.

### 16.2. Drain does not mean wait forever

A request can hang on a dependency. Shutdown requires:

- An overall deadline.
- Per-operation deadlines.
- A cancellation policy.
- Handling for unfinished requests.
- Rules to return or requeue jobs.

Waiting forever stops the process from shutting down; force kill may strike and bypass remaining cleanup.

## 17. Cancellation and cleanup

Cancellation asks an operation to stop. It does not automatically free every resource.

Upon receiving cancellation:

- Stop spawning new child tasks.
- Propagate cancellation to dependencies.
- Start no unnecessary new side effects.
- Wait for child operations to stop within bounds.
- Release acquired resources.
- Record how far work progressed.

A task may fail to respond to cancellation if stuck in a blocking call without cancel support or if code omits checking tokens/stop flags.

### 17.1. Cancellation is an exit path

Every operation holding resources must treat cancellation as an exit path reachable at many points. If cancellation arrives after acquisition yet before completion, cleanup still has to release owned resources.

### 17.2. Do not swallow cancellation with a catch-all

If cleanup catches every exception and continues as if nothing happened, cancellation can be swallowed and tasks keep running unintentionally. Separate cancellation from normal errors and preserve caller semantics.

## 18. Thread and worker shutdown

A worker pool may have many threads/tasks executing. Stopping the pool requires:

- Stopping new work enqueues.
- Identifying running jobs.
- Draining accepted jobs or requeueing per contract.
- Sending stop requests to workers.
- Waiting for workers to stop within the deadline.
- Releasing queues, locks, and pool resources.

### 18.1. Join and timeouts

Joining/waiting for workers to finish confirms threads stopped before freeing resources those threads use.

Never:

- Free shared objects while workers still access them.
- Join indefinitely if a worker might hang.
- Hold locks workers need to exit while waiting on join.
- Assume a stop flag means workers already stopped.

When the deadline expires, apply a policy: terminate the process, abandon the component, retain resources until process exit, or mark shutdown incomplete.

### 18.2. Threads cannot always be safely stopped externally

Forcibly terminating a running thread can leave locks, invariants, or shared state corrupted. Many runtimes provide no safe thread kill. Use cooperative cancellation and process boundaries for untrusted work.

## 19. Async cleanup and awaitable resources

Some resources require asynchronous closing operations:

- Network streams with shutdown handshakes.
- Database clients needing session flush/close.
- Message consumers needing ack or lease release.
- Storage clients finishing multipart uploads.
- Workers waiting for child tasks to finish.

Explicit async cleanup must be awaited or tracked until completion. Fire-and-forget cleanup lets the process exit before the operation completes.

### 19.1. Deadlines for async cleanup

A shutdown coordinator can:

- Establish a shared deadline.
- Allocate budgets per resource group.
- Run independent steps in parallel.
- Collect results and errors.
- Cancel overdue steps if semantics allow.
- Clearly record which cleanups did not complete.

Do not time out and assume the operation stopped; cancellation and completion must be confirmed.

## 20. Flush, close, and durability

Three operations often confused:

- **Flush:** push data from the current layer's buffer to the next layer.
- **Close:** end the handle/session and release associated resources.
- **Durability:** data persists across crashes or power loss per the storage system's guarantee.

Flushing into kernel or library buffers does not guarantee durable storage on media. Durability may require fsync, transaction commit, replication acknowledgement, or storage-specific mechanisms.

### 20.1. Logs and telemetry

During shutdown:

- Stop emitting new logs from already-closed components.
- Flush buffers within deadline.
- Close exporters and file handles in order.
- Have a fallback when backends are unreachable.

Never shut down the logger before other components still need to log cleanup errors.

### 20.2. Files and critical data

If data must survive a crash, follow a safe write protocol:

- Write a temporary file.
- Flush per required guarantee.
- Atomic rename/replace when platform-supported.
- Sync directory metadata if required.
- Write checkpoints or journals.

Calling close inside a finalizer alone does not guarantee file durability.

## 21. Database transactions and external side effects

Cleanup cannot automatically undo every side effect. A database transaction may roll back on abnormal connection closure per database semantics, yet side effects sent to external APIs may remain unrolled-back.

Practices:

- Commit explicitly on success.
- Roll back explicitly on failure.
- Use idempotency keys for retryable operations.
- Record operation state for reconciliation.
- Use outbox/inbox or durable workflows when coordinating multiple systems.
- Never treat connection close as proof a transaction committed as intended.

### 21.1. Compensation instead of assuming rollback

In distributed systems, some side effects cannot physically roll back. A **compensating action** may be required to bring business state to an acceptable state—such as canceling a created reservation or issuing a refund via a separate workflow.

Compensation is a new operation that can itself fail and requires retries/idempotence; it is not an instantaneous undo.

## 22. Cleanup on crash, abort, or fail-fast

When a runtime detects severe memory corruption, unrecoverable invariants, or fatal errors, it may fail fast to terminate the process.

In such cases:

- Cleanup hooks may not run.
- Heap or lock state may be untrustworthy.
- Loggers may not work.
- Other threads may hold locks.
- New memory allocations may fail.

Attempting complex cleanup inside a corrupted process state can worsen damage or hang forever.

### 22.1. Crash handlers must have narrow scope

A crash handler, if supported by the platform, should focus on safe, minimal actions like saving crash metadata/dumps via supported facilities and exiting. Do not attempt full graceful shutdown inside a crash handler.

## 23. Cleanup under OOM or resource exhaustion

When a process nears memory or resource exhaustion, cleanup itself may need memory, locks, threads, or I/O the system can no longer supply.

Examples:

- The logger needs to allocate to build an error record.
- Cleanup needs to open a new connection.
- A handler waits on a lock held by another thread.
- The GC finalizer queue is backlogged.
- Temporary files cannot write closing metadata.

Countermeasures:

- Keep a small reserve for control paths if the platform supports it.
- Design low-allocation cleanup operations.
- Never spawn unbounded tasks.
- Enforce hard timeouts.
- Close resources directly via existing handles.
- Emit minimal metrics/events via dedicated channels if available.

Complete cleanup cannot be guaranteed under every exhaustion scenario. Correctness must rest on durable protocols and recovery.

## 24. Forced termination and what the OS does

When a process terminates, the operating system normally reclaims process-bound resources such as:

- Virtual memory mappings.
- File descriptors/handles.
- Socket ownership.
- Process/thread scheduling state.
- Certain kernel objects whose lifetimes follow handles.

Yet OS-level reclamation is not application cleanup.

The OS cannot know:

- Which business transactions should commit.
- Which temporary files should be deleted.
- Which jobs should be requeued.
- Which subscriptions should be notified.
- Which leases should be released immediately.
- Which messages were processed but unacknowledged.
- Which data still sits in user-space buffers.

Some out-of-process resources expire via timeout, yet timing and semantics depend on the service. Never assume they vanish instantly when the client process disappears.

## 25. Leases, locks, and distributed resources

An unexpected process death can leave external state behind:

- Distributed locks.
- Leases.
- Job reservations.
- Message visibility timeouts.
- Leader election records.
- Temporary cloud resources.

Explicit cleanup can release them during normal shutdown, whereas crashes can skip release.

Recovery mechanisms:

- Expiring leases.
- Heartbeats/renewals.
- Fencing tokens to reject writes from stale owners.
- Lock timeouts.
- Reconciliation jobs.
- Idempotent release.
- Ownership records with TTLs.

Never rely solely on process exit hooks to release distributed locks. On power loss, hooks never execute.

## 26. Temporary file and artifact cleanup

Temporary files can be left behind when:

- Processes crash.
- Uploads abort.
- Workers are killed.
- Cleanup fails.
- Hosts reboot.

Practices:

- Use ownership-tagged names/namespaces.
- Store enough metadata to identify stale files.
- Enforce TTLs or periodic cleanup jobs.
- Never delete files purely by age if they might still be in use.
- Use locks/leases or ownership markers.
- Enforce quotas so temp data does not fill disks.
- Clean up post-recovery according to operation status.

Temp cleanup should be re-runnable and avoid deleting valid live data.

## 27. Process exit and shutdown hook ordering

A runtime may offer several handler mechanisms:

- Handlers in registration order.
- Handlers in reverse registration order.
- Priority-ordered callbacks.
- Component lifecycle interfaces.
- Module unload callbacks.

Do not assume an ordering unless runtime documentation guarantees it.

### 27.1. Avoid circular dependencies among hooks

If handler A needs the logger and handler B closes the logger, B running before A can cause log cleanup to fail. If A needs the event loop while another hook already stopped the event loop, A cannot complete.

Use a single shutdown coordinator managing dependency order rather than letting each component register independent hooks with implicit ordering assumptions.

### 27.2. Hooks are not where new work starts

Once the process enters STOPPING, shutdown hooks should finish existing work. Spawning new threads, timers, or requests inside hooks can prolong shutdown or create orphaned resources with nobody left to clean them up.

## 28. Shutdown coordinator and state machine

A centralized coordinator can manage state:

~~~text
RUNNING
  -> STOPPING
  -> DRAINING
  -> CLEANING
  -> CLOSED

Failure/timeout:
  -> SHUTDOWN_INCOMPLETE
~~~

The coordinator must:

- Prevent duplicate shutdown invocations.
- Stop admission.
- Distinguish critical vs. best-effort cleanup.
- Follow the dependency graph.
- Enforce an overall deadline and per-component deadlines.
- Collect errors.
- Avoid blocking indefinitely.
- Publish the final status.

### 28.1. Critical vs. best-effort cleanup

**Critical cleanup** must complete to preserve correctness or prevent leaking vital state per contract. **Best-effort cleanup** improves hygiene yet can be delegated to recovery jobs if time runs short.

For example:

- Stopping new job intake and writing checkpoints may be critical.
- Clearing temporary caches can be best-effort if TTL cleanup exists.
- Releasing leases can be critical when APIs exist, while TTL/fencing still covers crashes.

Classification must reflect real system semantics.

## 29. Observability for cleanup and shutdown

Record:

- Shutdown requested timestamp.
- Shutdown reason/source.
- State transitions.
- Admission stopped timestamp.
- In-flight request/job counts.
- Drain duration.
- Per-component cleanup start/end.
- Cleanup success/failure/timeout.
- Remaining workers/threads.
- Resource release outcomes.
- Final exit status.

Useful metrics:

- shutdown_duration_seconds
- cleanup_failures_total
- cleanup_timeouts_total
- inflight_work_at_shutdown
- workers_remaining
- resources_released_total

Events can log shutdown_started, component_cleanup_failed, drain_deadline_reached, and shutdown_completed.

Do not rely solely on a single logger to record every cleanup outcome; the logger itself may be among the shutting-down components. Keep a minimal telemetry path alive to the end or report final status via the supervisor.

## 30. Testing cleanup and termination paths

A test that only calls explicit close and asserts success is insufficient. Test multiple exit paths:

- Normal return.
- Exceptions mid-operation.
- Cancellation.
- Timeouts.
- Partial initialization.
- Repeated calls to cleanup functions.
- Two threads requesting shutdown concurrently.
- Cleanup dependency failures.
- Shutdown deadline expiration.
- Forced process termination.
- Process crash/restart.

### 30.1. Testing graceful shutdown

Verify:

- No new work accepted after STOPPING.
- Running requests drained within deadline.
- Workers exited or handled per policy.
- Dependencies closed in proper order.
- Required telemetry flushed.
- Process exited within time limits.

### 30.2. Testing abnormal termination

Simulate crashes/kills in test environments to check:

- OS resources reclaimed.
- Leases/locks expired or recovered.
- Unacknowledged jobs redelivered.
- Transactions have deterministic states.
- Temporary artifacts cleaned by recovery jobs.
- Process restart does not duplicate side effects.

Do not expect application cleanup functions to run in forced-termination tests. The goal is verifying recovery paths when cleanup had no chance to execute.

## 31. Troubleshooting post-shutdown resource leaks

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| File handles grow over time | Missing explicit close or skipped cleanup | Track owners and all exit paths |
| Workers keep running after shutdown | Stop signal not propagated or join timed out | Check cancellation, blocked states, and deadlines |
| Queued jobs remain after restart | Jobs unacked or missing recovery policy | Check visibility timeouts and idempotency |
| Temp files accumulate | Cleanup runs only on normal exit | Add TTLs and recovery sweepers |
| Transactions in unknown state | Client died between commit/ack | Use transaction state and reconciliation |
| Shutdown hangs | Cleanup waiting forever or deadlocked | Inspect dependency graph, locks, and timeouts |
| Logger misses cleanup errors | Logger closed too early or buffers unflushed | Adjust shutdown order and fallback channels |
| Finalizer backlog | Relying on finalization to release resources | Switch to explicit cleanup |
| Double close or double free | Reentrancy or multiple owners | Clarify ownership and idempotent state |
| External leases linger | Process killed before release | Use TTLs, heartbeats, and fencing |
| Cleanup runs only on certain exits | Exit paths bypass hooks | Review guarantees per termination type |
| Data lost after crash despite close | Flush is not durability | Check sync/commit/replication guarantees |

## 32. Common misconceptions

**"When a process ends, all cleanup functions run."** False. Forced termination, crashes, fail-fast, OOM, and power loss can skip application cleanup.

**"The OS frees file handles so closing files is unnecessary."** The OS reclaims handles on exit, yet explicit closes are still needed to release promptly, flush per contract, and inspect errors.

**"GC will close resources when objects are unused."** Never rely on GC finalizers for resources requiring timely release.

**"Destructors and finalizers always run at end of object lifetime."** False. Timing, order, and guarantees depend on the runtime; process exit may skip finalizers.

**"Having `finally` means cleanup always finishes."** False. `finally` only runs along control flows obeying those semantics; process termination or fatal failures can interrupt it.

**"Closing a file means data is durable."** False. Flush, close, and durability are distinct guarantees.

**"Shutdown hooks can finish all leftover work."** False. Hooks are constrained by time, dependencies, thread states, and exit type.

**"You can kill a thread to force cleanup to finish."** Unsafe. Stopping a thread mid-critical-section can corrupt shared state and locks.

**"Calling cleanup twice is harmless."** False. Double release can crash or corrupt if APIs are not idempotent.

**"Cleanup failures can be ignored because the process is exiting anyway."** False. Failures can leave transactions, leases, or external resources needing recovery.

**"Force kill only differs from graceful shutdown in speed."** False. It can skip all application-level cleanup and leave state needing reconciliation.

**"Finalizers are a good place to write critical data."** False. Finalizer timing and execution are too uncertain for correctness-critical work.

## 33. Self-check questions

**Scenario 1.** A file handle is held inside an unreachable object while the process keeps running. Can you expect GC to close the file immediately?

No. GC manages memory; finalizers may run late or not at all. Use explicit close/dispose per the ownership contract.

**Scenario 2.** A service receives a shutdown request, yet workers keep processing new jobs. Which step needs to happen early?

Transition to STOPPING and stop admission before draining running work. Otherwise queues can keep growing during shutdown.

**Scenario 3.** A process is force-killed before shutdown hooks run. What does the OS still handle and what needs application recovery?

The OS reclaims process-bound resources like memory mappings and handles. Business transactions, leases, job states, and temporary artifacts require separate protocols or recovery.

**Scenario 4.** Component A's cleanup needs the event loop, yet component B stops the event loop first. What is the design flaw?

Shutdown order disrespects dependencies. Use a coordinator and proper cleanup ordering—typically closing dependent components before the infrastructure they rely on.

**Scenario 5.** A cleanup function can be invoked concurrently from two threads. What must be protected?

State transitions and release operations must be synchronized; cleanup must handle reentrancy and double release, typically via a state machine/idempotent contract.

**Scenario 6.** Async cleanup is called yet the future/promise is not awaited. What is the risk?

The process can exit before cleanup finishes. Track completion and enforce controlled deadlines/cancellations.

**Scenario 7.** A file was closed yet data is lost after power loss. Which guarantee might be missing?

Durability. Close/flush may only push data to the next buffer layer; sync/commit mechanisms matching filesystem or storage guarantees are required.

**Scenario 8.** A distributed lease is unreleased because a worker crashed. How do you keep the resource from staying locked forever?

Use TTL/lease expiration, heartbeats/renewals, fencing tokens, and reconciliation; never rely solely on cleanup hooks.

## Summary

Cleanup spans levels from operations, scopes, and objects up to workers, modules, and entire processes. Explicit close/dispose or scope-bound cleanup delivers more predictable release timing than finalizers; shutdown coordinators must stop admission, drain work, and close dependencies in order. Cleanup must account for partial initialization, idempotence, reentrancy, errors, concurrency, and deadlines.

Most importantly, **there is no guarantee that cleanup functions will execute on every termination path**. Crashes, forced kills, fail-fast, OOM, and power loss can skip cleanup code. Systems must rely on transactions, durability protocols, lease expiration, idempotency, and recovery/reconciliation to preserve correctness when cleanup fails to run or finishes only partially.
