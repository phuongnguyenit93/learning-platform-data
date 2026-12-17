# Cancellation Propagation and Waking Waiting Operations

When a request expires, a user closes a connection, a service starts shutting down, or a job is no longer needed, the system can issue a cancellation request. Yet issuing a cancellation request does not mean the work has stopped. A thread running a loop must have cancellation checkpoints; a task waiting on a future needs to be woken up; an operation blocked on I/O needs an appropriate cancellation or resource-closing mechanism. Flipping a status flag alone without waking waiters leaves operations sleeping and holding workers, connections, or memory.

**Cancellation propagation** is the process of forwarding a cancellation request from its origin to related operations, tasks, workers, or dependencies doing the work. **Wake-up** is the mechanism that gives a waiting operation a chance to resume execution so it can observe the cancellation request, release resources, and terminate according to rules. Both must work together: propagating the request without waking the waiter can hang shutdown; waking the waiter without conveying the cancellation cause can make it resume normal processing.

This lesson belongs to the **Shutdown and Cleanup** chapter of **RUNTIME_FUNDAMENTALS**. Here, runtime refers to the runtime of programs and software in general, not tied to a single programming language. The principles apply to processes, threads, workers, tasks, coroutines, fibers, event loops, I/O operations, background jobs, and distributed services; exact mechanisms depend on the runtime, operating system, and libraries.

## 1. What is cancellation?

Cancellation is a request for a running or waiting operation to stop its work before normal completion. Requests can originate from:

- The caller no longer needing the result.
- Request deadline expiration.
- Client disconnection.
- An operator requesting a job stop.
- The service performing a graceful shutdown.
- One step in a workflow failing, making remaining steps unnecessary.
- A parent operation being canceled and needing to cancel child operations.
- Resource budget exhaustion.

Cancellation is usually a published signal or state. The operation needs an opportunity to observe the signal, stop at a safe point, and perform cleanup.

### 1.1. Distinguishing cancellation, completion, and termination

| Concept | Meaning |
| --- | --- |
| Cancellation request | A request to stop the operation has been issued |
| Cancellation observed | The operation has become aware of the cancellation request |
| Cancellation acknowledged | The operation or runtime confirms it handled the request |
| Cancelled | The operation ended in the canceled state |
| Completed | The operation finished along the normal path |
| Failed | The operation ended due to an error |
| Terminated/aborted | Execution was forcibly ended or lacked normal cleanup |

An API returning immediately after sending cancellation may only confirm the request was sent, not prove the worker has stopped. Distinguish "request accepted" from "operation reached terminal state".

### 1.2. Cancellation does not automatically roll back side effects

If an operation already sent an email, wrote a file, committed a transaction, or called an external API, cancellation does not automatically undo that action. Systems need transactions, compensation, idempotency, or reconciliation according to each side effect's semantics.

Never describe cancellation as a general-purpose undo button.

## 2. Why propagate cancellation?

An operation often calls or spawns multiple other operations:

~~~text
Request
  -> Service operation
      -> Read from storage
      -> Query database
      -> Call remote service
      -> Transform result
~~~

If the request is canceled yet the database query and remote call keep running, they continue holding connections, CPU, and workers even though the result will never be used.

Propagating cancellation helps:

- Stop work that is no longer needed.
- Release resources early.
- Reduce load on dependencies.
- Avoid holding workers uselessly.
- Keep shutdown within permitted time limits.
- Limit side effects occurring after the caller has left.

### 2.1. Cancellation should follow work ownership relationships

If a parent operation creates a child operation solely to complete the parent's work, cancellation normally needs to propagate from parent to child. However, if a child task is shared or its ownership has been transferred to another workflow, canceling the parent does not necessarily mean canceling the child.

Clearly define who owns an operation, who has authority to cancel it, and which operations must continue independently.

### 2.2. Cancellation should not propagate backward arbitrarily

A child task failing might cause a parent to cancel siblings within a structured task scope. However, an individual request disconnected by one client should not automatically cancel a shared job observed by multiple callers.

Cancellation policies must reflect dependency and ownership relationships, not merely function-call relationships.

## 3. Cancellation tokens, flags, and signals

A common mechanism is creating a cancellation token or cancellation state and passing references to operations that need to observe it.

A token can provide:

- Whether cancellation has been requested.
- Cancellation reason.
- Deadline or expiration timestamp.
- Callback registration on cancellation.
- Waiting mechanisms for cancellation signals.
- Linking to a parent token or scope.

A simple boolean flag can suffice for small cases, while complex systems require lifetime management, memory visibility, callbacks, and wake-ups.

### 3.1. Cancellation is a one-way signal

Many designs treat cancellation as a monotonic state: once canceled, a token never reverts to normal. New operations require new tokens.

A one-way design prevents races where a thread is handling cancellation while the token is reset and reused for other work.

### 3.2. Memory visibility

If one thread sets a cancellation flag and another reads it, synchronization is required so the reading thread observes the update. Unsynchronized plain variables can cause data races or stale reads depending on the memory model.

Use atomic state, locks, event primitives, or runtime-provided cancellation APIs. Never assume shared variables automatically have immediate visibility.

### 3.3. Cancellation reasons and metadata

Reasons may include:

- Caller cancelled.
- Deadline exceeded.
- Service shutdown.
- Parent operation cancelled.
- Resource budget exceeded.
- Dependency failed.

Reasons help logs and metrics distinguish normal cancellations from timeouts or shutdowns. Avoid putting secrets or sensitive payloads into cancellation reasons.

## 4. Cancellation propagation across an operation tree

An operation can form a task tree:

~~~text
Parent operation
  -> Child A
      -> Child A1
      -> Child A2
  -> Child B
      -> Child B1
~~~

When the parent is canceled, the runtime or application can mark the parent scope and notify every child still belonging to that scope.

### 4.1. Structured concurrency

Structured concurrency organizes tasks into scopes with explicit lifetimes. A parent scope typically does not finish until child tasks finish or are handled per policy.

Benefits:

- Easy to know which tasks belong to which operation.
- Clear propagation paths for cancellation.
- Prevents orphan tasks running after the parent has finished.
- Allows aggregating errors and results at the scope level.
- Shutdown can await tasks belonging to the scope.

Not every runtime implements structured concurrency, yet the ownership/lifetime principles remain valuable.

### 4.2. Fan-out and fan-in

A request may call multiple dependencies in parallel. When one branch fails and policy dictates canceling the remaining branches, cancellation must reach each child operation.

Once all branches finish, the parent aggregates results or errors. If a child does not support cancellation, the parent needs a deadline, isolation, or resource-bounding policy to avoid waiting forever.

### 4.3. Shared tasks

If multiple callers await a cached or deduplicated operation, one caller canceling does not necessarily cancel the shared operation. Only that caller's waiter may be canceled; the shared operation is canceled only when no subscribers remain or the owner requests stopping.

## 5. Cooperative cancellation vs. forced cancellation

Two models must be distinguished:

- **Cooperative cancellation:** the operation periodically checks a signal or receives cancellation at a wait point, then safely stops itself.
- **Forced termination:** the runtime or OS ends execution without waiting for the operation to clean up.

Cooperative cancellation is generally safer because the operation can finish critical sections, close resources, and preserve invariants. Forced termination is useful as a final time cap, at the cost of leaving partial state behind.

### 5.1. Cancellation checkpoints

A CPU-bound operation should check cancellation at reasonable points:

~~~text
for each item:
    if cancellation_requested:
        stop_processing()
    process(item)
~~~

Checking on every instruction is unnecessary. Checkpoints need to be frequent enough to meet target latency without introducing needless overhead.

### 5.2. Safe points

Observe cancellation at boundaries where the operation can stop without breaking invariants:

- After finishing a record.
- Before starting a new batch.
- After exiting a critical section.
- Before committing a transaction.
- After an I/O operation completes.
- Between recoverable phases.

If canceling mid-way through a multi-step update, use a transaction or recoverable intermediate state.

### 5.3. Threads cannot always be forcibly stopped safely

Arbitrarily terminating a thread while it holds locks or mutates shared state can corrupt data. Many runtimes do not provide safe asynchronous thread termination. When an operation does not cooperate, a process/container boundary may be a safer termination boundary, though durable data still needs recovery.

## 6. Waking waiting operations

A thread may be sleeping inside a wait primitive. If cancellation only changes a flag, that thread may never inspect the flag until the wait ends on its own.

Wake-up is how a waiter exits the wait state to handle cancellation:

- Signal/event is set.
- Condition variable is notified.
- Future/promise is canceled or completed.
- Queue wait is woken.
- I/O operation is canceled via API.
- Socket/file handle is closed if semantics permit.
- Deadline/timeout causes the wait to end.
- Shutdown signal is delivered to workers.

### 6.1. Wake-up does not mean the operation was canceled

An event being set can wake a thread, yet the thread must inspect the predicate/cancellation state. If the wait condition remains true or code ignores cancellation, it might go back to waiting or proceed with work.

A safe pattern pairs wake-up with a predicate:

~~~text
while not work_available and not cancellation_requested:
    wait_for_event()

if cancellation_requested:
    exit_wait_loop()
else:
    take_work()
~~~

### 6.2. Spurious wake-ups

Some condition primitives allow waiters to wake up even when the predicate is still false. Therefore, always re-check the predicate in a loop rather than assuming a single wake-up means work or cancellation is present.

### 6.3. Wake-ups must be idempotent

Cancellation may be sent multiple times from timeouts, parent scopes, and shutdown. The wake-up mechanism should tolerate repeated signals without corrupting state, releasing resources twice, or firing duplicate cleanup callbacks.

## 7. Waking threads waiting on conditions or events

With condition variables, a thread usually awaits a predicate under a mutex. When cancellation occurs, update the predicate or cancellation state under the appropriate synchronization mechanism and notify waiters.

Conceptual example:

~~~text
cancel():
    lock(state_mutex)
    cancelled = true
    unlock(state_mutex)
    notify_all(condition)

worker():
    lock(state_mutex)
    while queue_is_empty and not cancelled:
        condition.wait(state_mutex)
    if cancelled:
        unlock(state_mutex)
        cleanup_and_exit()
    item = take_item()
    unlock(state_mutex)
    process(item)
~~~

### 7.1. Notify one or notify all?

- Notify one waiter when only one waiter can consume a single item.
- Notify all when cancellation applies to every waiter or a shared predicate changed such that all waiters must re-evaluate.

Over-broad notification can cause a wake-up storm; overly narrow notification can leave some waiters sleeping forever. Choose according to queue semantics and cancellation scope.

### 7.2. Avoiding lost wake-ups

If a thread checks the predicate and cancellation occurs right before the thread actually enters wait, the signal can be lost unless check and wait are synchronized properly.

Condition variables must be used with their paired mutex per primitive protocol; stateful event primitives have different semantics. Never roll your own protocol from sleep and flags without addressing check-vs-wait races.

## 8. Waking workers waiting on queues

Worker pools commonly have workers waiting on a queue when idle. On pool-wide shutdown or cancellation:

1. Mark the queue/pool as closing.
2. Stop accepting new work.
3. Notify waiting workers.
4. Workers wake up and inspect closing/cancellation state.
5. Workers process or reject remaining items per policy.
6. Workers exit and report completion.

### 8.1. Sentinel items

Some queues use sentinel or poison items to tell workers to stop. This requires enough sentinels for all workers, or having a worker receive a sentinel and pass it along per protocol. If the queue is full, pushing a sentinel may block; shutdown needs a dedicated mechanism to guarantee wake-up.

### 8.2. Closeable queues

A queue with a closed state can make dequeue return "no more items and queue is closed". This is usually cleaner than relying on a special item that might collide with valid data.

### 8.3. Drain or discard?

On shutdown, a queue can:

- Drain: keep processing accepted items until the deadline.
- Discard: drop unstarted items and return a canceled status.
- Persist: write items down for other workers to handle later.
- Requeue: return unfinished items to the queue per semantics.

Policy must fit the workload and prevent unintended loss or duplicate side effects.

## 9. Canceling pending I/O operations

I/O can block on files, sockets, pipes, devices, or OS APIs. How to cancel depends on the I/O type and platform:

- Cancellation API of the I/O subsystem.
- Canceling handles/requests if supported by the API.
- One-sided socket shutdown.
- Closing handles to force pending operations to finish per platform semantics.
- Using non-blocking I/O and an event loop to manage cancellation.
- Bounded deadlines or timeouts.

### 9.1. Closing a socket can wake read/write

On some platforms, closing or shutting down a socket makes pending operations return an error or EOF. Exact behavior, however, depends on the OS, socket type, ownership, and API used.

Do not close a shared handle while other operations still own or actively use it.

### 9.2. Cancel requests do not guarantee the device has stopped

An API may report that a cancellation request was accepted while the device or kernel operation still finishes afterward. Callers must handle completion races and know how long buffers/resources remain in use.

### 9.3. Buffer lifetimes

If an I/O API holds a pointer to a buffer after the caller issues a cancel, never free or reuse that buffer until completion/cancellation is confirmed under the API contract.

This is a common source of use-after-free or data corruption when cancellation does not imply completion.

## 10. Canceling waiting futures, promises, and tasks

A task may await results from a future/promise or another task. When the parent is canceled:

- The waiter needs to be woken up.
- The future can transition to a canceled state.
- The producer may receive cancellation if it belongs to the same scope.
- If the future represents a shared operation, only the current waiter may be canceled.

### 10.1. Canceling a waiter vs. canceling a producer

Canceling the wait for a result does not necessarily cancel the work producing the result. One caller might no longer want the outcome while the producer still serves other callers.

APIs should distinguish:

- Cancel wait/subscription.
- Cancel underlying operation.
- Cancel the entire task scope.

### 10.2. Completion and cancellation races

An operation may complete at the exact moment cancellation arrives. The runtime needs rules to determine final state:

- If completion committed first, return the completed result.
- If cancellation wins before the commit point, the operation may end canceled.
- If both occur concurrently, a synchronization mechanism must pick a single terminal state.

Never let the same operation report completed while also running cancellation cleanup.

### 10.3. Cancellation callbacks

Callbacks registered on token cancellation need clear rules:

- Does the callback run synchronously or on another executor?
- Is the callback invoked immediately on registration if the token is already canceled?
- Can the callback run concurrently with the operation?
- How are unregistration and callback lifetimes handled?
- How are callback errors handled?

Avoid heavy or blocking cleanup inside callbacks if callbacks can run on sensitive threads.

## 11. Cancellation in event loops and coroutines

Event loops typically manage many tasks on one or a few threads. Tasks can suspend at await/yield points. Cancellation must be delivered to tasks and observed at suspend points or checkpoints defined by the runtime.

### 11.1. Cooperative cancellation in coroutines

A coroutine can check cancellation when:

- Awaiting a cancellation-aware operation.
- Calling an explicit checkpoint.
- Receiving a cancellation exception or state injected by the runtime at a suspend point.

If a coroutine runs a CPU-bound loop without yielding or checking the token, the event loop may get no chance to handle cancellation or other tasks.

### 11.2. Cancellation masking or shielding

Some runtimes allow deferring cancellation during a short critical cleanup section. This helps finish brief operations to preserve invariants, yet the shielded region must remain small and bounded.

Shielding an entire operation or waiting indefinitely inside a shield can prevent shutdown from ever finishing.

### 11.3. Do not swallow cancellation

If code catches all exceptions and ignores cancellation, the parent may assume the child is still running normally. When handling cancellation, finish cleanup and propagate the canceled status upward per runtime/API contract.

## 12. Deadlines and timeouts as sources of cancellation

A deadline is an absolute point in time by which an operation must finish; a timeout is a maximum wait duration measured from a reference point.

Deadlines can propagate down to dependencies so no single layer waits longer than the request's overall budget.

### 12.1. Use an overall deadline rather than unbounded independent timeouts

For example, a request with a 2-second deadline:

- Queue wait: at most remaining time.
- Database call: at most remaining time.
- Remote call: at most remaining time.
- Serialization/response: still needs time to finish.

If every layer sets its own 2-second timeout, the total request can stretch to multiple times 2 seconds.

### 12.2. Propagate remaining budget

When calling a dependency, compute remaining time from the overall deadline and pass it down. If no budget remains, refuse to start new operations.

In distributed systems, do not send one host's monotonic timestamp as a wall-clock deadline to another host. Send protocol deadlines or remaining durations adjusted for transit time.

### 12.3. Timeout does not mean cancellation has finished

Caller timeout only means the caller stopped waiting per policy. The underlying operation may still be running if cancellation was not propagated or is unsupported. Track active operations and keep resource accounting until they actually end.

## 13. Cancellation and graceful shutdown

Graceful shutdown is the procedure of stopping new work admission, giving in-flight work a chance to finish over a period, and then requesting cancellation of the remainder.

A common sequence:

1. Mark the service as draining.
2. Stop accepting new requests/jobs.
3. Wake accept loops and waiting workers so they learn of shutdown state.
4. Wait for running operations to finish within the grace period.
5. Send cancellation to remaining operations.
6. Wake waiters and propagate cancellation down to dependencies.
7. Wait for cleanup and terminal states within the final deadline.
8. Close remaining resources according to ownership.
9. Report process shutdown completion.

### 13.1. Drain and cancel are two separate phases

Drain gives admitted operations a chance to finish. Cancel asks operations to stop. Sending cancellation immediately when shutdown begins can needlessly kill valid requests that still had time to finish.

Policy must specify which work drains, which cancels immediately, and the time limits for each group.

### 13.2. Waking waiters on shutdown

Workers waiting on queues, event loops waiting on events, or threads waiting on conditions must be woken when the service enters draining/stopping. Otherwise, the shutdown coordinator may wait forever on workers even with no work left.

### 13.3. Grace period and hard deadline

The grace period allows normal cleanup. The hard deadline is the final cap allowing a supervisor to terminate a process/container if operations refuse to stop.

Hard termination must be treated as a fallback; durable data must have recovery paths because in-process cleanup might not run.

## 14. Safe cleanup after cancellation

When an operation receives cancellation, it usually needs to:

- Stop accepting more work.
- Start no new side effects.
- Finish or roll back critical sections per contract.
- Cancel or close child operations.
- Close owned files/sockets/handles.
- Release locks and reservations.
- Complete or abort transactions.
- Clean up temporary files and buffers.
- Record terminal state.

### 14.1. Cleanup must be ordered

If child tasks still use connections, do not close pools or parent resources before child tasks stop. A general order:

1. Stop creating child operations.
2. Cancel or drain child operations.
3. Wait for children to finish or reach deadline.
4. Release resources used by children.
5. Close parent resources.

Exact ordering depends on the dependency graph and ownership.

### 14.2. Cleanup must be idempotent

Cancellation may arrive multiple times, or cleanup may be invoked from multiple error paths. Cleanup should tolerate repeated calls without:

- Releasing the same resource twice.
- Committing a transaction twice.
- Deleting files belonging to another operation.
- Returning quota multiple times.
- Closing a handle whose ownership was transferred.

### 14.3. Cleanup also needs a budget

An operation may need to flush, roll back, close, or persist checkpoints. Cleanup must not drag on indefinitely. Give it a dedicated deadline or budget within the shutdown grace period.

If cleanup fails, record the state for later recovery/reconciliation; do not pretend the operation cleaned up successfully.

## 15. Cancellation safety and critical sections

Cancellation can arrive at any instant. Operations need to know which points are safe to stop at.

Example of an update:

~~~text
read current value
compute next value
write next value
publish completion
~~~

If cancellation occurs between write and publish, the caller may not know whether the data was updated.

### 15.1. Transaction boundaries

If steps require atomicity, use transactions or explicit commit mechanisms. Canceling before commit can abort; after commit, report completed or execute compensation if business logic demands it.

### 15.2. Cancellation points and invariants

Do not check cancellation in the middle of mutating an invariant if no rollback exists. Defer cancellation until after a brief critical section finishes.

### 15.3. Cancellation under locks

If an operation is canceled while holding a lock, ensure the lock is released and data returns to a valid state. RAII, defer/finally, or ownership guards help, though they do not automatically resolve external side effects.

## 16. Races between cancellation and resource acquisition

A common race:

1. Operation checks that the token is not canceled.
2. Cancellation occurs.
3. Operation acquires a connection or spawns a child task.
4. New work starts even though the parent is already canceled.

To prevent this, coordinate cancellation checks with resource reservation/acquisition and ownership tracking.

### 16.1. Check before and after blocking operations

A simple pattern:

~~~text
throw_if_cancelled()
resource = acquire_with_deadline()
if cancellation_requested:
    release(resource)
    exit_cancelled()
use(resource)
~~~

Even better is an acquire API that accepts the token/deadline and handles the race internally. Checking after acquire ensures the resource is reclaimed if cancellation arrived mid-acquire.

### 16.2. Resource handoff

If an operation transfers a resource to another task, pinpoint exactly when ownership shifts. Cancellation of the old owner must not close a resource the new owner has taken over.

### 16.3. Exactly-once release

Use a state machine or ownership guard to ensure a resource is released only once amid races between completion, timeout, cancellation, and error.

## 17. Cancellation in distributed systems

In multi-service systems, cancellation travels over the network and can be lost, delayed, or arrive after an operation has finished.

A request may involve:

- Client deadline.
- Gateway timeout.
- Service A cancellation.
- RPC cancellation to Service B.
- Database query cancellation.
- Background job cancellation.

### 17.1. Propagating deadlines and cancellation contexts

Protocols can carry deadlines, cancellation signals, or request IDs. Each service must:

- Detect that the caller canceled.
- Forward cancellation to child operations.
- Cancel RPCs/queries if supported.
- Start no new side effects past a cancellation checkpoint.
- Report operation state clearly.

### 17.2. Cancellation messages can arrive late

Service B may complete before receiving cancellation from A. B must then return the completed result or committed state; A must not assume cancellation prevented side effects.

Request IDs and idempotency keys let callers query outcomes or prevent duplicate execution.

### 17.3. Cancellation is not distributed rollback

Sending cancellation to multiple services does not create an atomic transaction. One service may have committed, another not yet run, and a third cleaning up. Workflows need sagas/compensation or durable progress states if global recovery is required.

### 17.4. Orphan operations

If a caller times out while the server-side worker never receives cancellation, the operation can keep running with no one waiting for the result. Server-side deadlines, leases, orphan detection, or job ownership are needed to bound lifetimes.

## 18. Retrying after cancellation

Not all cancellations can be safely retried immediately:

- Caller cancellations usually should not auto-retry.
- Deadline exceeded may retry if total deadline remains and the failure is transient.
- Shutdown cancellations can be queued/persisted to run on another instance.
- Resource budget exceeded requires load shedding or input changes before retrying.
- Operations with uncertain side-effect state need reconciliation before retrying.

### 18.1. Retry budgets and backoff

Retries need caps on attempt count, deadlines, backoff, and jitter. If every caller retries immediately when servers overload, cancellations and timeouts can spark a retry storm.

### 18.2. Idempotency

If an operation may have committed before cancellation was processed, retries need idempotency keys or status checks to avoid duplicate side effects.

## 19. Example: canceling a request waiting on a database and worker queue

An API receives a request, places a task in a queue, a worker picks it up, and waits on a database connection. The client disconnects before the query starts.

A possible cancellation flow:

1. The API receives a disconnect or request deadline.
2. The request scope marks cancellation.
3. Queue waiters are woken up or unstarted items are removed per policy.
4. If a worker already picked up the task, the worker observes the token.
5. If waiting on a connection, pool acquire is canceled or ends at the deadline.
6. If the query already started, issue query cancellation if supported by driver/database.
7. The worker awaits query completion/cancel acknowledgment.
8. The worker releases the connection, buffers, and quota.
9. The task enters terminal state and reports to its parent.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API / Request scope
    participant Q as Work queue
    participant W as Worker
    participant P as Connection pool
    participant D as Database
    C->>A: Submit request
    A->>Q: Enqueue task with cancellation context
    Q->>W: Worker takes task
    W->>P: Acquire connection with deadline
    C--xA: Disconnect / cancel
    A->>Q: Cancel queued work and wake waiters
    A->>W: Propagate cancellation
    W->>P: Cancel pending acquire
    opt Query already started
        W->>D: Request query cancellation
        D-->>W: Query completion/cancel result
    end
    W->>P: Release connection
    W-->>A: Report terminal state
~~~

If the database cannot cancel running queries, the worker still needs a deadline and operation tracking; never release connections or quota while the query still uses them.

## 20. Measurement and diagnostics

Cancellation needs end-to-end observability from request emission until the operation actually ends.

| Metric | Meaning |
| --- | --- |
| Cancellation requested | Number of cancellation requests issued |
| Cancellation observed | Number of operations that recognized cancellation |
| Cancellation latency | Time from request until operation stops |
| Wake-up latency | Time from signal until waiter resumes |
| Active operations after cancel | Operations still running after caller canceled |
| Cancellation reason | Caller, deadline, shutdown, parent, or budget |
| Cleanup duration | Time spent closing/releasing/rolling back |
| Cleanup failures | Number of incomplete cleanups |
| Orphan operation count | Operations still running with no caller |
| Resource release delay | Time from cancel until resources are returned |
| Shutdown drain duration | Time spent draining and canceling during shutdown |
| Late completion count | Operations completing after cancellation was sent |

### 20.1. Symptoms and possible causes

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Shutdown hangs even with no new requests | Workers sleeping on queue/condition never woken | Check wake-up protocol and pool state |
| Caller times out yet CPU stays high | Background operation not receiving cancellation | Track active operations after timeout |
| Connections unreturned after cancel | Query still running or cleanup unreachable | Check driver cancellation and completion |
| Child tasks outlive parent | Cancellation not propagated or child is shared | Check ownership and task scope |
| Some waiters never exit | Lost wake-up or notifying only one waiter | Check predicate, mutex, and notify policy |
| Cleanup runs twice | Multiple cancel sources or completion race | Check terminal states and exactly-once release |
| Worker hangs inside I/O | API lacks cancel support or handle not woken | Check I/O cancellation semantics |
| Side effects duplicated on retry | Operation committed before cancel ack | Check idempotency and operation status |
| Service shutdown misses deadline | Unbounded cleanup or unresponsive dependency | Time each phase and set hard deadlines |
| Quota released too early | Caller timeout mistaken for operation stop | Track terminal state and resource ownership |

### 20.2. Investigation workflow

1. Identify cancellation source and issue timestamp.
2. Locate the operation/task scope receiving the request.
3. Trace cancellation down to every child and dependency.
4. Determine whether the operation is running, runnable, or blocked.
5. Inspect wait primitives and wake-up mechanisms.
6. Confirm waiters woke up and observed cancellation.
7. Check whether the operation reached a terminal state.
8. Verify cleanup, resource release, and side effects.
9. Cross-reference timeouts, shutdown deadlines, and late completions.
10. Reproduce races with controlled tests.

## 21. Testing cancellation and shutdown

Do not test only canceling a CPU-running task. Test each wait type and resource-boundary race.

Scenarios:

- Canceling a task in a CPU-bound loop.
- Canceling a worker waiting on an empty queue.
- Canceling a thread waiting on a condition/event.
- Canceling an operation waiting on a connection pool.
- Canceling socket read/write.
- Canceling a future before and after the producer completes.
- Cancellation concurrent with resource acquisition.
- Cancellation concurrent with commit.
- Parent canceling while a child is cleaning up.
- Shutdown with queued items and active workers.
- Sending cancellation multiple times.
- Cancellation callbacks registered before and after the token is canceled.
- Dependencies that do not support cancellation.
- Caller timeout while the server operation continues.

### 21.1. Key assertions

After each test, verify:

- The operation reaches exactly one terminal state.
- Waiters wake up within the deadline.
- No unintended orphan workers/tasks remain.
- Locks, connections, buffers, handles, and quotas are released exactly once.
- No duplicate side effects occur.
- Queues/pools still accept new work (if not shut down).
- Shutdown completes within the grace period or hard deadline.

### 21.2. Fault injection

Simulate slow dependencies, incomplete I/O, failing callbacks, paused workers, or delayed events. The goal is testing cancellation under adverse conditions, not only the happy path.

## 22. Safe design principles

- **Establish ownership:** know which operation belongs to which scope and who may cancel.
- **Propagate intentionally:** forward cancellation to child operations and dependencies belonging to the operation.
- **Pair signals with wake-ups:** flags alone do not wake sleeping waiters.
- **Use safe checkpoints:** check cancellation at boundaries that preserve invariants.
- **Wake all necessary waiters:** choose notify-one vs. notify-all by semantics.
- **Use an overall deadline:** propagate remaining budget to dependencies.
- **Distinguish canceling wait from canceling producer:** especially for shared futures/tasks.
- **Hold resources until terminal state:** caller timeout does not mean the operation stopped.
- **Make cleanup idempotent:** tolerate duplicate cancels and completion races.
- **Protect buffer lifetimes:** wait for I/O completion/cancel ack before reusing buffers.
- **Avoid arbitrarily force-stopping threads:** use cooperative cancellation and process boundaries when hard stops are needed.
- **Structure shutdown phases:** drain first, cancel next, hard terminate last.
- **Verify side effects:** cancellation does not automatically roll back distributed operations.
- **Measure cancellation latency:** track from emission until operations and resources truly finish.

## 23. Common misconceptions

**"Setting the cancelled flag will stop the thread."** False. The thread must check the flag or be woken from its wait to observe it.

**"Sending cancellation means the operation has finished."** False. That may only be a request; acknowledgment or a terminal state is required.

**"Waking the waiter is enough."** False. The waiter must check cancellation/predicates and take the appropriate cleanup path.

**"Canceling the caller always cancels the shared task."** False. The caller may only own waiting for the result, not the shared operation itself.

**"A client timeout stops the server's database query."** Not automatically. Cancellation must propagate and the database/driver must support it.

**"Cancellation automatically rolls back side effects."** False. Transactions or compensation must be designed explicitly.

**"You can force-kill threads to shut down fast."** Unsafe if the thread holds locks or is updating state.

**"Notifying one waiter is always enough for shutdown."** Not if multiple workers are waiting and all must exit.

**"Release resources right when the caller times out."** Not if the underlying operation still uses them.

**"Cleanup can run forever because it is the final step."** False. Shutdown needs deadlines and recovery for failed cleanups.

## 24. Self-check

**Question 1.** How does a cancellation request differ from the cancelled state?

**Answer:** A request is a stop demand that has been issued; the cancelled state is only reached once the operation actually terminates via cancellation or the runtime confirms the corresponding terminal state.

**Question 2.** Why is flipping a cancellation flag alone insufficient?

**Answer:** A blocked thread may never execute to read the flag. A wake-up primitive or cancellation-aware wait is required.

**Question 3.** What principle should govern cancellation propagation?

**Answer:** Operation ownership and dependencies; scoped children usually inherit cancellation from parents, while shared tasks need dedicated policies.

**Question 4.** Why separate canceling a waiter from canceling a producer?

**Answer:** Multiple callers can share one operation; one caller stopping its wait does not mean other callers no longer need the result.

**Question 5.** What is a lost wake-up when using condition variables?

**Answer:** A signal sent after the waiter checks the predicate and before it enters wait can be missed unless synchronized properly with a mutex.

**Question 6.** When canceling I/O, why must buffers not be freed immediately?

**Answer:** The kernel or device may still access the buffer until completion/cancellation is confirmed per the API contract.

**Question 7.** How does graceful shutdown differ from cancellation?

**Answer:** Graceful shutdown usually stops new work and drains in-flight work first; cancellation asks remaining work to stop when the grace period expires or per policy.

**Question 8.** Why does timeout not prove the server stopped an operation?

**Answer:** The caller may stop waiting while the server-side operation continues running; cancellation propagation and terminal-state confirmation are needed.

**Question 9.** Why must cleanup be idempotent?

**Answer:** Cancellation can be issued multiple times or race with completion/error; repeated cleanup must not release or commit resources twice.

**Question 10.** Does cancellation automatically roll back side effects across multiple services?

**Answer:** No. Services may be in different states; transactions, compensation, idempotency, or reconciliation are required.

**Key takeaway:** Cancellation is a request to stop; an operation is truly canceled only after observing the request, waking up if waiting, cleaning up, and reaching a terminal state. Propagate by ownership/task scope; distinguish canceling a waiter from canceling a shared producer. Pair cancellation signals with wake-ups for queues, conditions, futures, and I/O; keep buffers/resources alive until completion is confirmed. Graceful shutdown should drain first and cancel the remainder within the deadline. Cancellation does not automatically roll back side effects; cleanup must be idempotent, bounded, and verified via race and fault-injection tests. These principles apply to the runtime of programs and software in general, independent of programming language.
