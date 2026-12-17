# Cancellation, Timeouts, and Completion-vs-Cancellation Races

## 1. Why Is Cancelling an Asynchronous Task Not Simple?

An asynchronous operation may start on one thread, wait for I/O while another worker runs, and finish through a callback or continuation. During that span, the caller may no longer need the result, the request may exceed its time limit, or a parent task may be cancelled. Yet the operation might still be running, waiting on the system, or already completed somewhere the caller has not been notified about yet.

**Cancellation** is the protocol requesting a task to stop or avoid continuing remaining work. **Timeout** is the expiration of a time limit. **Completion** is when the task produces its final result per its contract. These three events can happen nearly simultaneously and create races.

A cancel request does not necessarily stop a task immediately. The task may observe the request only at the next cancellation point, need time for cleanup, or have already performed an irreversible external side effect. Likewise, timing out while waiting for a result does not necessarily mean background work has stopped.

This lesson belongs to the **Asynchronous Execution** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Language** module. "Runtime" here refers to the runtime of programs and software in general, not belonging to any single programming language. The principles apply to threads, tasks, coroutines, futures, async I/O, services, and distributed systems; API details depend on the platform.

After this lesson, learners can:

- Distinguish cancel requests, cancelled state, timeouts, and deadlines.
- Describe the lifecycle of a cancellable task.
- Analyze races between completion and cancellation.
- Identify the result-deciding point (linearization/commit point).
- Design safe, idempotent cleanup that runs on all exit paths.
- Understand cancellation propagation, cancellation tokens, and structured concurrency.
- Distinguish caller-side timeouts from actual operation timeouts.
- Handle late results, partial side effects, and remote cancellation.

## 2. Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| **Cancellation request** | A request asking the task to stop or halt remaining work. |
| **Cancellation observed** | The task has checked and recognized the cancellation request. |
| **Cancelled** | The task ended in a cancelled state and finished required cleanup per contract. |
| **Timeout** | A wait duration or time limit has expired. |
| **Deadline** | An absolute timestamp by which work must finish or is no longer considered useful. |
| **Completion** | The task has finalized an outcome: success, failure, or another terminal state. |
| **Abort/force stop** | Forcible termination; may skip cleanup and leave inconsistent state. |

Cancellation is typically a cooperative protocol among caller, runtime, and operation. The caller signals intent; the operation decides when it is safe to stop and returns a cancelled result. Some APIs can request OS-level I/O cancellation, though those operations carry their own semantics.

**Cancelled does not merely mean the caller invoked cancel.** Distinguish when the request was sent from when the operation actually stopped and finished cleanup.

## 3. Lifecycle of a Cancellable Task

A conceptual state machine may include:

- **Created:** task created but not yet running.
- **Running:** task executing or awaiting an async step.
- **CancelRequested:** cancellation requested, though task has not yet ended.
- **Completing:** task finalizing outcome or cleaning up.
- **Completed:** task finished successfully.
- **Failed:** task ended due to error.
- **Cancelled:** task ended per cancellation protocol.
- **TimedOut:** deadline/timeout selected as final result per contract.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start
    Created --> Cancelled: cancel before start
    Running --> CancelRequested: cancel requested
    Running --> Completing: work finished
    CancelRequested --> Completing: reached cancellation point
    Completing --> Completed: finalized success
    Completing --> Failed: finalized error
    Completing --> Cancelled: cleanup done after cancel
    Running --> TimedOut: timeout as final outcome
    CancelRequested --> TimedOut: policy selects timeout
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    TimedOut --> [*]
~~~

This is a conceptual model; runtimes may use fewer or more states. Some systems treat timeout as a trigger for a cancel request, ending in Cancelled. Others represent TimedOut as a distinct outcome.

Keep clear that **CancelRequested and Cancelled are not the same**. In the first state, the task may still hold resources or be finishing cleanup.

## 4. Cancellation Is a Cooperative Request

Many runtimes use **cooperative cancellation**: the caller raises a signal, and the operation checks the signal at safe points. Tasks can check before starting a new step, after an I/O completes, between chunks, or before committing results.

~~~text
while data remains:
    if cancellation_requested:
        clean up owned state
        return cancelled

    process one chunk

if cancellation_requested:
    cleanup
    return cancelled

commit result
return success
~~~

The advantage of cooperative cancellation is that operations stop where internal state remains consistent and resources can be released cleanly. The trade-off is that if a task goes long without checking the signal or sits in an un-cancellable call, cancellation responsiveness degrades.

### 4.1. Cancellation Points

A **cancellation point** is where an operation checks for cancellation requests or an API may return due to cancellation. Good locations include:

- Before starting an expensive step.
- Between data chunks.
- After waiting on I/O or events.
- Before updating final state.
- Before performing a new side effect.
- When exiting a scope with cleanup.

Do not check cancellation in the middle of a multi-field update if stopping there breaks an invariant. Finish or roll back the logical atomic step first, then handle the cancel request.

### 4.2. Force Stopping Has Risks

Force-stopping can halt a thread at an arbitrary instruction, even while it holds mutexes, updates data structures, or owns resources. This can leave locks unreleased, transactions half-done, or data corrupted.

Hence cooperative cancellation is generally safer for stateful operations. Forcible termination fits only when the runtime/OS can isolate resources and recover state under a specific contract.

## 5. Cancellation Tokens and Cancel Signals

A **cancellation token** is an object or handle allowing an operation to check whether cancellation was requested. The caller holds the signal emitter (source/controller); operations receive the token to observe.

Typical token properties:

- Cancellation state can be set from another thread.
- The signal is usually sticky/monotonic: once cancelled, it does not revert to uncancelled.
- Multiple operations can observe the same token.
- Callbacks or wakeups can be registered for when the token cancels.
- May carry a cancellation reason or related metadata if supported by the API.

~~~mermaid
flowchart TD
    A["Caller / controller"]
    B["Cancellation source"]
    C["Token"]
    D["Operation A"]
    E["Operation B"]
    F["Operation C"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
~~~

A token does not automatically stop everything. Operations must pass the token down to cancellable child APIs, register callbacks, or poll at cancellation points.

### 5.1. One Cancel Source, Multiple Observers

One token can be shared across multiple child tasks. When the source fires, all child tasks can observe the request. Yet each task may stop at a different time depending on its state: one waiting on the network may respond quickly, while another cleaning up data may take longer.

### 5.2. Cancellation Callbacks Must Be Safe

Callbacks triggered on token cancellation may run concurrently with the operation or caller. Keep callbacks short, avoid long blocking, and do not assume every operation API is safe to call from them. If a callback can be registered multiple times or cancellation can come from multiple sources, ensure callbacks do not double-free the same resource.

## 6. Timeouts, Deadlines, and Wait Times

Timeout and deadline are often used interchangeably, though they express two different things:

- **Timeout duration:** maximum duration for one wait or one operation—e.g., 2 seconds.
- **Deadline:** absolute point in time by which work must finish—e.g., before timestamp T.

A fresh timeout can be computed per step; a shared deadline propagates across steps so total time does not exceed the initial budget.

### 6.1. Caller Timeout Does Not Necessarily Stop the Operation

For instance, a caller waits on a future for up to 2 seconds. After 2 seconds, the caller's wait returns a timeout, yet the background operation keeps running if cancellation is not propagated to it.

~~~text
caller:
    result = wait(operation, timeout = 2s)
    if timed out:
        return timeout error to caller

operation:
    may still continue processing
    and finish afterward
~~~

This distinction is critical. A timeout API may only bound how long the caller waits for a result, offering no guarantee that background work stops. To stop the operation, use cancellation and verify API semantics.

### 6.2. Operation-Level Timeouts

An operation may track its own deadline and stop when its budget runs out. Upon timeout, it can:

1. Mark timeout.
2. Request cancellation of child operations.
3. Await or execute required cleanup.
4. Finalize a TimedOut outcome per contract.

Even in this model, the operation might not stop immediately if a child API lacks cancellation support or is executing an irreversible side effect.

## 7. Use Deadlines Instead of Accumulating Fresh Timeouts

Suppose a request runs three steps: call service A, process data, then write to service B. If each step gets an independent 2-second timeout, total elapsed time can reach 6 seconds or more due to cleanup and overhead.

With a shared deadline, each step computes remaining time:

\[
remaining = deadline - now
\]

~~~text
deadline = monotonic_now() + total_budget

for each step:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        handle timeout
    execute step with timeout at most remaining
~~~

A monotonic clock suits measuring durations because it never jumps backward or forward from OS clock sync or timezone changes. Wall-clock time works for business timestamps, not arbitrarily for elapsed durations.

### 7.1. Per-Step Timeouts vs Overall Deadline

A single step can have its own cap shorter than the overall deadline. In that case, a step timeout may trigger retry/fallback policies while still ensuring the overall request never exceeds its deadline.

Never reset the deadline on every retry if the goal is bounding end-to-end duration. Resetting lets a failing request retry repeatedly and hold resources past the intended budget.

## 8. The Race Between Completion and Cancellation

A common race:

- The operation nearly finishes and prepares to publish its result.
- The caller sends a cancellation request at almost the same instant.
- Both sides compete to decide the final state.

Without an arbitration rule, bugs can occur:

- Caller receives Cancelled yet a success result is still published.
- A promise/future is settled twice.
- Cleanup runs twice.
- Late results overwrite a timed-out state.
- Side effects were committed while the caller believes the operation never ran.

~~~mermaid
sequenceDiagram
    participant O as Operation
    participant S as Shared state
    participant C as Caller
    O->>S: Prepare to finalize success
    C->>S: Send cancellation request
    Note over O,C: Two events occur nearly simultaneously
    S-->>O: State arbitration outcome
    S-->>C: State arbitration outcome
    O->>O: Complete appropriate cleanup
~~~

You cannot eliminate this race merely by checking the token at the top of a function. Cancellation can arrive after the last check yet before the result is finalized. A clear arbitration point is needed.

## 9. Linearization Point: Where the Final Result Is Decided

A **linearization point** is the logical instant at which competing operations are considered to have taken effect atomically. For completion and cancellation, the system needs a rule determining who wins.

A conceptual implementation uses atomic state:

~~~text
state = Pending

completion:
    if compare_exchange(state, Pending, Completed) succeeds:
        publish result
    else:
        handle as late completion

cancellation:
    if compare_exchange(state, Pending, CancelRequested) succeeds:
        ask operation to clean up and stop
    else:
        completion or another state already won
~~~

Pseudocode illustrates one arbitration style. In practice, intermediate states, locks, promise states, or other protocols may be needed so Completed is never published before result data is ready.

### 9.1. Completion Wins

If completion transitions state from Pending to Completed first:

- The success result is the final outcome.
- Cancellation arriving later may be reported as too late or a no-op.
- The caller should not receive Cancelled for an operation that already committed successfully at the defined decision point.

### 9.2. Cancellation Wins

If cancellation claims state first:

- The operation must not publish success as if no cancellation occurred.
- It proceeds to a cancellation point and cleans up.
- Late results must be discarded or handled separately.
- If side effects already occurred, report true state or execute compensation per contract.

### 9.3. Not All APIs Choose the Same Policy

Some APIs treat cancellation merely as a request and still allow returning success if work finishes before checking the request. Others arbitrate at promise/future state. Some timeout APIs merely end the caller's wait. Always read the specific contract instead of assuming cancellation always wins or completion always wins.

## 10. Exactly-Once Settlement and Handling Late Results

A future/promise generally transitions to a terminal state only once. Subsequent attempts to set success, failure, or cancelled must be rejected, ignored, or handled per API rules.

**Exactly-once settlement** guarantees a final outcome is published once at that abstraction layer. It does not mean external side effects happened only once. A network request may already have been processed by a server even if the client timed out and retried.

### 10.1. Late Completions

When the caller times out or cancellation wins, background work may still finish later. The system must:

- Never overwrite the already-published terminal outcome.
- Free buffers/handles owned by the late result.
- Never invoke completion callbacks a second time if forbidden by contract.
- Record late completions for diagnostics.
- Handle already-occurred side effects per business protocol.

~~~text
on_completion(result):
    if transitioning state Pending -> Completed succeeds:
        publish(result)
    else:
        do not publish a second time
        clean up result resources if needed
        record late completion
~~~

A common bug is discarding the late result while forgetting to free resources allocated while producing it.

## 11. Cleanup When Cancelled

Cancellation usually requires the operation to release acquired resources:

- Buffers and temporary memory regions.
- Files/sockets/handles.
- Acquired mutexes or semaphores.
- Callback registrations or subscriptions.
- Timers and child tasks.
- Temporary files or uncommitted transactions.

Cleanup must run while the operation still holds enough state to do so, and in reverse order of resource dependencies. For instance, stop callbacks that could access a buffer before releasing the buffer.

### 11.1. Cleanup Must Not Depend Only on the Success Path

~~~text
resource = acquire()
try:
    perform asynchronous steps
finally:
    release(resource)
~~~

This is a conceptual pattern. With async cleanup, cleanup itself may need await or waiting for a close operation to complete. The runtime and API must support that; if cleanup is skipped on task cancellation, resources leak.

### 11.2. Cleanup Can Take Time

A cancel call may return immediately after recording the request while the operation is still closing sockets or waiting for workers to exit. If the caller needs certainty that no resource remains in use, a join/wait-for-cancellation-completion step is needed per contract.

Do not equate "cancel sent" with "fully stopped." This is crucial before reusing buffers, deleting temporary files, or freeing objects still referenced by child tasks.

## 12. Cleanup Must Be Idempotent

Cancellation may be requested multiple times: caller timeout, parent cancellation, and user abort happening close together. A callback can also be triggered through multiple paths. Therefore cleanup should be **idempotent**: repeated calls must not cause erroneous side effects.

Conceptual example:

~~~text
cleanup():
    if resource_state == Released:
        return

    resource_state = Releasing
    close resource
    resource_state = Released
~~~

In multithreaded environments, checking and updating state must be protected by appropriate atomics or locks. If two threads both see unreleased state and both close the resource, cleanup can still run twice.

Idempotency does not mean ignoring cleanup errors. If closing a resource fails, the system must decide whether to retry, log, or transition to an error state per contract.

## 13. Cancellation Propagation: Passing Cancel Requests to Child Tasks

A task can spawn many child operations: network calls, file reads, chunk processing, or queue waits. When the parent task is cancelled, child tasks may need cancellation so they stop doing useless work.

~~~mermaid
flowchart TD
    P["Parent task"]
    A["Child task: call service"]
    B["Child task: read data"]
    C["Child task: process"]
    P --> A
    P --> B
    P --> C
    X["Cancel from caller"]
    X --> P
    P -.->|"propagate cancel"| A
    P -.->|"propagate cancel"| B
    P -.->|"propagate cancel"| C
~~~

Propagation requires clear rules:

- Does cancelling a parent cancel all children?
- Does one child failing cancel its siblings?
- Are any child tasks allowed to keep running in the background after the parent finishes?
- Does the parent wait for child cleanup before returning?
- Does cancellation carry a reason/deadline?

Never leave child tasks running as unintended orphans. If a task must continue independently, transfer its ownership and lifetime explicitly to another scope/manager.

## 14. Structured Concurrency and Task Scopes

**Structured concurrency** organizes child tasks within the lifetime scope of the parent task. A scope creating child tasks manages waiting, errors, and cancellation for them. When the scope exits, child tasks must finish or be cancelled per defined policy.

~~~mermaid
flowchart TD
    A["Start task scope"]
    B["Spawn child task A"]
    C["Spawn child task B"]
    D["Parent task completes / errors / cancelled"]
    E["Apply policy to child tasks"]
    F["Wait for child tasks to clean up / finish"]
    G["Close scope"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F --> G
~~~

Structured concurrency makes task ownership visible and prevents child tasks from outliving resources provided by the parent. Specific policies still vary: fail-fast, supervisor, collect-all, or letting certain independent children continue.

### 14.1. Parent Cancellation vs Child Failure

When a parent is cancelled, cancellation usually propagates to children. When one child fails, a scope may cancel siblings to avoid pointless work. A supervisor scope may keep other children running and collect individual errors.

What matters is an explicit, consistent policy. If a child is cancelled yet the parent fails to wait for cleanup, shared resources can be released prematurely.

## 15. Cancellation Shielding and Non-Interruptible Sections

Some operations must finish a short sequence to preserve invariants even if cancellation was requested. **Cancellation shielding** or a temporarily non-cancellable region lets an operation defer acting on cancellation within a controlled boundary.

For example, after writing part of a transaction log, an operation may need to finish writing commit/rollback metadata before stopping. If cancelling between those two actions leaves state unrecoverable, shield the state transition.

~~~text
check cancellation

enter cancellation-shielded section
    finish updating invariant
    write commit/rollback state
leave shielded section

if cancellation is pending:
    handle cancellation
~~~

Shields must be short and bounded. Shielding an entire task makes cancellation unresponsive. Nor should shields hide long I/O or work that can be split at safe stopping points.

## 16. Cancellation and Partial State

An operation can be cancelled after doing part of its work:

- Read part of a file.
- Sent several chunks to a service.
- Wrote partial results.
- Updated several records.
- Consumed a message from a queue.

Cancellation does not automatically revert the system to its pre-start state. Operations must define whether partial state is retained, rolled back, or resumed on a subsequent retry.

### 16.1. Three Common Policies

| Policy | Behavior | Suitable When |
| --- | --- | --- |
| **Rollback** | Undo uncommitted changes. | Transactions support rollback and effects remain under control. |
| **Compensation** | Execute compensating actions to reduce/reverse partially committed effects. | Multi-service workflows lacking a single atomic transaction. |
| **Resume/checkpoint** | Save progress and resume from the completed point. | Long jobs, large data, or chunked processing. |

Not every side effect is reversible. Sent emails, dispatched notifications, or executed device commands cannot always be recalled. Operation contracts must describe partial results and retryability.

## 17. Cancelling Asynchronous I/O

Asynchronous I/O typically has its own lifecycle:

1. Register/submit I/O request.
2. System accepts request and returns a handle or operation ID.
3. Operation is pending.
4. Caller may request cancel.
5. System may report cancel accepted, cancel failed, completion, or another status.
6. Completion notification may still arrive after the cancel request depending on API.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime / OS
    participant D as Device / service
    A->>R: Submit I/O
    R->>D: Start operation
    A->>R: Request cancel
    R->>D: Attempt best-effort cancel
    D-->>R: Completion / cancel result
    R-->>A: Completion notification
    A->>A: Arbitrate result and cleanup
~~~

Not every device or service can cancel an already-submitted operation. An API might only suppress callbacks, cancel only unstarted portions, or report completion despite a cancel request. Callers must read the semantics and handle completion notifications when required by contract.

### 17.1. Do Not Free Buffers Too Early

If the I/O system may still read/write a buffer, the caller must not release or reuse the buffer immediately after sending a cancel request. Wait until the operation is confirmed ended or the API guarantees the buffer is no longer referenced.

This is a critical lifetime rule: a cancellation request alone does not prove the device/runtime has stopped accessing memory.

## 18. Remote Cancellation in Distributed Systems

When a client sends a request to a server, client timeout does not mean the server stopped. Possibilities:

- Request never reached the server.
- Server received it but has not started processing.
- Server is processing and has not observed cancel.
- Server committed side effects yet the response was lost.
- Server finished yet the client never received the reply.

Because networks have latency and drops, remote cancellation is usually **best effort**. Clients can send a cancel message or call a cancel endpoint by operation ID, yet still must query state or use idempotency to handle uncertain outcomes.

### 18.1. Operation IDs and Idempotency Keys

A protocol can assign an operation ID for clients to reference submitted work. Cancel requests carry that operation ID; the server checks status and decides whether cancellation is possible or too late.

An idempotency key lets the server recognize retries of the same logical request, avoiding duplicate side effects when the client does not know whether the previous request ran. Keys need appropriate scoping and retention lifetimes.

### 18.2. Cancel Accepted Does Not Mean Rollback

A server returning "cancel accepted" may only mean the cancel request was recorded. It does not prove all workers stopped or side effects were undone. Protocols should distinguish:

- Cancel request received.
- Cancellation initiated.
- Operation stopped.
- Cleanup completed.
- Side effects committed/compensated.

## 19. Timeouts and Retries

Retrying after a timeout helps with transient errors, yet if the previous operation is still running, retries can execute the same work twice.

Example:

1. Client sends a transaction creation command.
2. Server processes and commits.
3. Response is delayed or lost.
4. Client times out and resends.
5. Without idempotency, the transaction can be created twice.

Before retrying, understand whether timeout means:

- Operation definitely did not start.
- Operation was completely cancelled.
- Operation might still be running.
- Outcome is unknown due to a lost response.

When uncertain, use operation IDs, idempotency keys, status queries, or compensation. Never treat timeout as proof that the operation failed.

### 19.1. Retry Budgets and Exponential Backoff

Retries should bound attempt counts or total deadline. Exponential backoff and jitter prevent clients from retrying simultaneously after an outage.

~~~text
deadline = monotonic_now() + total_budget
attempt = 0

while budget remains and attempt < max_attempts:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        stop retrying

    attempt operation with remaining budget
    if succeeded:
        return result

    if error is non-retryable:
        return error

    sleep backoff(attempt) + jitter
    attempt += 1
~~~

Check cancellation even during backoff waits. If the caller already cancelled, do not keep sleeping and send a new retry.

## 20. Races Among Timeout, Cancel, and Completion

Three events can compete:

- Deadline expires.
- Caller sends cancellation.
- Operation completes.

A system needs priority rules and an arbitration point. For example, if the operation commits before the deadline then success; if deadline is recorded before commit then timeout; if caller cancels before commit then cancelled. Yet this order must be defined via synchronized state, not by when callbacks happen to run on an event loop.

### 20.1. Event Loops and Late Callbacks

In event-loop runtimes, timer callbacks and completion callbacks can sit in queues together. Their execution order depends on loop scheduling and operation state. A timer may run first even though OS I/O finished, or a completion may be enqueued whose callback has not yet executed.

Therefore, distinguish:

- When the event actually occurred.
- When the runtime received/recorded the event.
- When the callback executed.
- When the final state was finalized.

Policies should rely on an explicit, synchronizable decision point.

### 20.2. Timeout Wrappers and Underlying Operations

A wrapper can race a timer against a future:

~~~text
winner = race(operation_future, timeout_timer)

if operation_future wins:
    return operation result
if timer wins:
    request cancel on operation if configured
    return timeout to caller
~~~

If the timer wins, the underlying operation may still keep running. The wrapper remains responsible for observing late completion and cleanup, or transferring ownership to another manager. Never drop handles while the operation stays alive.

## 21. Cancellation in Multi-Step Workflows

A workflow may have sequential steps:

1. Validate input.
2. Read data.
3. Compute.
4. Send remote request.
5. Save result.

Cancellation can arrive between or during any step. Design should define:

- Which steps can cancel immediately?
- Which steps must finish to preserve invariants?
- Which steps have side effects requiring idempotency/compensation?
- Which resources must stay alive until child tasks stop?
- Is partial state saved or rolled back?

Do not check cancellation only at the start of a workflow. Long operations need appropriate check points while avoiding cancellation mid-inconsistent update.

## 22. Observing and Diagnosing Cancellation

When tasks fail to stop after cancel or timeout, record:

| Info | Purpose |
| --- | --- |
| Operation ID / task ID | Correlate events for the same task. |
| Cancel request timestamp | Know when caller raised the signal. |
| Cancellation observed timestamp | Measure cancellation responsiveness lag. |
| Current cancellation point | Locate the step delaying termination. |
| Remaining timeout/deadline | Distinguish local timeout from overall deadline. |
| Terminal state | Determine success, failure, cancelled, or timed out. |
| Cleanup start/end | Verify resources were released. |
| Late completions | Detect callbacks/results arriving after terminal state. |
| Side-effect/commit state | Know whether external changes occurred. |
| Child task status | Detect child tasks still alive after parent exit. |

### 22.1. Common Symptoms

- **Cancel returns quickly yet CPU keeps rising:** cancel only recorded the request; the operation has not reached a cancellation point.
- **Timeout yet workers keep holding resources:** caller stopped waiting while the background operation was not cancelled.
- **Corrupted buffer after I/O cancel:** buffer reused before I/O actually stopped.
- **Callback runs twice:** completion and cancellation both tried to settle the result, or cleanup is non-idempotent.
- **Duplicate side effects:** timeout triggered retries while the prior operation had committed.
- **Child tasks keep running after parent:** cancellation propagation or structured scope missing.
- **Slow cancel in one step:** child API lacks cancellation support or cleanup is waiting on a resource.

## 23. Common Misconceptions

**"Calling cancel stops the task immediately."** No. It may only be a request; the operation must observe it and terminate per protocol.

**"Timeout means the operation failed."** No. The caller may merely have stopped waiting; the operation may still be running or may have committed while the reply was lost.

**"Cancelled and CancelRequested are the same state."** No. One indicates a recorded request; the other means the operation ended per cancellation contract.

**"Completions arriving after cancel can be ignored completely."** No. Results must not be published a second time, yet resources created by completion still need cleanup and side effects need handling.

**"Checking cancellation once at function entry is enough."** No. Requests can arrive while running; safe cancellation points are required.

**"Cancelling a parent automatically stops all children."** No. Propagation or structured concurrency per runtime semantics is required.

**"Timing out a future automatically cancels underlying I/O."** Not necessarily. Verify whether the API propagates cancellation to the underlying operation or merely stops waiting.

**"Cancel accepted means the server rolled back."** No. It may just confirm receipt of the cancel request; side effects may already have committed.

**"Cleanup runs once because the token cancels once."** No. Multiple sources can trigger cleanup or callbacks can race; cleanup must be idempotent and synchronized.

**"You can release buffers right after issuing I/O cancel."** No. Confirm I/O no longer uses the buffer per API contract.

## 24. Self-Check Scenarios

**Scenario A — Caller Timeout.** A caller waits 2 seconds on a future and returns timeout. Is the background operation guaranteed stopped? **No.** Timeout may only end the caller's wait.

**Scenario B — Cancellation Request.** A task receives a cancel request while mid-way through updating an invariant. Stop immediately or reach a safe cancellation point? **Finish or roll back the consistent update unit, then process cancellation at a safe point.**

**Scenario C — Completion Race.** Completion and cancellation both attempt to transition Pending state. Why is an atomic transition or equivalent synchronization needed? **To pick a single winner and avoid settling the result twice.**

**Scenario D — Late Completion.** Timeout was returned to the caller, yet the I/O callback still arrives. What must be done? **Do not publish the result a second time; still clean up callback resources and handle side effects per contract.**

**Scenario E — Double Cleanup.** Parent cancellation and timeout both invoke cleanup. How to avoid double release? **Use synchronized cleanup state and design idempotent cleanup.**

**Scenario F — Child Task.** Parent is cancelled yet a child keeps running and uses a parent-owned buffer. What is the risk? **Use-after-free if the parent releases the buffer before the child stops.** Parent must propagate cancel and await child cleanup when required by contract.

**Scenario G — Remote Timeout.** Client times out after sending a payment command. Safe to retry immediately without checking? **No.** The server may have committed; use an idempotency key or query status.

**Scenario H — Overall Deadline.** A workflow has a 5-second deadline, and step one used 4 seconds. Should step two get a fresh 5-second timeout or remaining budget? **Remaining budget from the overall deadline**, unless a distinct policy is explicitly defined.

**Scenario I — Cancelling I/O.** Caller sends cancel yet the API says completion may still arrive. Can the buffer be released right away? **No**, until the API guarantees the operation no longer references the buffer.

**Scenario J — Partial Side Effects.** A workflow sent a notification and then got cancelled before saving the result. Can we act as if nothing happened? **No.** Record partial state and use compensation or an appropriate resumption mechanism.

## 25. Summary

A **cancellation request** is a signal asking to stop; **Cancelled** is the final state after the operation finishes per contract. **Timeout** may limit only how long the caller waits, whereas **deadline** is the shared time budget carried across steps. An operation can complete, be cancelled, or expire nearly simultaneously, so an explicit arbitration point is needed to publish only one final result.

Design cooperative cancellation with safe cancellation points, propagate signals to child tasks, wait for cleanup when required, and make cleanup idempotent. With I/O and remote services, never release buffers or retry solely because cancel was sent or timeout elapsed; the operation may still be running or side effects may have committed. Distinguish when the caller stops waiting, when the operation stops, and when resources are freed. These principles apply to runtimes of programs and software in general, independent of programming language.
