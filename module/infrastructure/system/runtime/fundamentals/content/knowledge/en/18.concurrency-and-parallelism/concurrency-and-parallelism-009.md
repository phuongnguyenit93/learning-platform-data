# Task Cancellation, Error Propagation, and Waiting for Related Work

A request can be split into multiple tasks running concurrently: fetching data, reading files, calling external services, and processing results. If the user cancels the request, a child task fails, or a deadline expires, the system must decide whether remaining tasks continue, stop, or are awaited to completion. Sending a cancel signal alone is not enough: the program must also handle errors, release resources, collect outcomes, and ensure no unintended background work keeps running.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **RUNTIME_FUNDAMENTALS — Exploring Runtime Independently of Programming Languages** module. In this module, runtime refers to the mechanisms supporting **programs and software in general** during execution, not belonging to a single programming language. The lesson focuses on general principles for coordinating the lifecycle of related tasks: requesting cancellation, propagating errors, awaiting completion, and handling unfinished work. Exact API names and semantics can vary across runtimes, libraries, and operating systems.

After this lesson, you can:

- Distinguish a cancellation request, a cancelled state, and forced termination.
- Explain cooperative cancellation, cancellation tokens, checkpoints, and cancellation propagation.
- Understand how parent tasks, child tasks, and sibling tasks in the same scope relate.
- Compare join, wait-all, wait-any, and racing across multiple tasks.
- Distinguish errors, timeouts, and cancellation; choose fail-fast or supervisor policies.
- Design safe cleanup when work is cancelled mid-way.
- Handle races between completion and cancellation, partial results, and already-executed side effects.
- Observe and diagnose hung tasks, swallowed errors, or tasks still running after a request ends.

## 1. Why manage the lifecycle of related tasks?

A logical job frequently spawns multiple child tasks. For example, a report-aggregation service may concurrently read data from three sources and combine results. If one source stops responding, the application may need to cancel the others. If one source returns an unrecoverable error, the scope may stop the entire group. If the user navigates away, the request may no longer be needed and running operations should stop.

Without clear lifecycle rules, a system can suffer from:

- Tasks continuing to run after the parent request has already returned a response.
- Errors in child tasks going unobserved.
- Workers held by work that is no longer needed.
- Files, sockets, locks, or transactions left unreleased.
- Partial results published as if the entire job succeeded.
- Retries continuing to generate load even after the request was cancelled.
- Process shutdown occurring while tasks still access shared resources.

Therefore, every group of tasks must define **who owns its lifecycle**, **stopping conditions**, **error delivery**, and **who is responsible for awaiting termination**.

## 2. Basic states and concepts

A task can pass through these conceptual states:

| State | Meaning |
|---|---|
| **Created/Submitted** | Task has been created or submitted to the scheduler |
| **Queued/Ready** | Task is ready and waiting for a worker |
| **Running** | Task is executing |
| **Waiting/Blocked** | Task is waiting for I/O, a lock, an event, or another task |
| **Cancel requested** | A cancellation request was issued, though the task may not have stopped yet |
| **Completed** | Task finished normally |
| **Failed** | Task terminated due to an error |
| **Cancelled** | Task terminated through a runtime-recognized cancellation mechanism |

This is a conceptual model. Runtimes may merge, add, or name states differently.

### 2.1. A cancellation request is not a cancelled state

A cancel call usually only signals that the work is no longer needed. A task may take time to:

- Detect the signal.
- Stop at a safe checkpoint.
- Cancel pending I/O operations if supported by the API.
- Roll back or finish the current unit of work.
- Release resources.

Therefore, `cancel requested` and `cancelled` are two separate events. The caller requesting cancellation should not assume a task has stopped merely because the cancel API call returned.

### 2.2. Failure, cancellation, and normal completion are distinct outcomes

A task can:

- Complete and return a value.
- Fail with an error.
- Stop due to a cancellation request.
- Expire its deadline and be represented by the runtime as a timeout or another outcome.

Do not lump every non-value outcome into a generic "error." Retry policies, logging, user reporting, and cleanup can differ for each outcome.

## 3. Cooperative cancellation

In **cooperative cancellation**, the coordinator sends a signal; the task checks the signal and stops at an appropriate point. The task remains responsible for preserving data invariants and cleaning up resources it owns.

A cancellation signal can be represented by:

- A cancellation token or status flag.
- An event/semaphore triggered when stopping is needed.
- Scope state transitioning to cancelling.
- An interrupt or cancellation point provided by the runtime.
- The cancellation contract of an asynchronous I/O API.

### 3.1. Pseudocode for checking the signal

~~~text
process_items(items, cancellation):
    for item in items:
        if cancellation.is_requested():
            return cancelled

        process_one_item(item)

    return success
~~~

This is language-independent pseudocode. In real systems, use primitives with proper synchronization rules when multiple threads read/write the signal.

### 3.2. Cancellation checkpoints

Tasks should check the signal at places where stopping is safe, such as:

- Between independent units of work.
- Before starting an expensive operation.
- After completing an I/O call.
- Upon returning from a potentially long wait.
- Before publishing results or triggering the next side effect.

Checking too rarely makes cancellation response sluggish. Checking too often can create unnecessary overhead. The right frequency depends on work-unit size and latency requirements.

### 3.3. Cancelling at wait points

A task blocked on I/O or an event might not return to token-checking code for a long time. For timely cancellation, wait APIs must support cancellation, timeouts, or wake-up mechanisms.

If a library only provides un-cancellable blocking operations, options include:

- Using an operation-level timeout.
- Running the operation on a separate bounded pool.
- Closing or aborting the handle per library contract.
- Accepting that the task only stops after the operation finishes.

Do not arbitrarily force-kill threads just to make a wait vanish.

## 4. Cooperative cancellation vs. forced termination

The two stopping mechanisms provide very different guarantees.

| Stopping Method | Mechanism | Risks / Limits |
|---|---|---|
| **Cooperative cancellation** | Sends request; task stops itself at supported checkpoints | Can be slow if task skips checks or sits in non-cancellable APIs |
| **Forced termination** | Platform forcibly kills the thread/process | Can leave locks, data, and resources in inconsistent states |

Force-killing a thread mid-update can skip cleanup, leave locks held, or leave transactions unfinished. Thus, in most applications, design cooperative cancellation and use timeouts/monitoring to detect unresponsive tasks.

If a component truly requires forced termination, isolating it behind a process or worker boundary that can be terminated and restarted alongside a data recovery protocol is usually safer.

## 5. Cancellation propagation within task groups

When a job spawns child tasks, you must define which direction cancellation propagates.

### 5.1. Parent cancels, children stop

A parent scope can own its child tasks. When the parent scope is cancelled, it sends cancel requests to active children:

~~~mermaid
flowchart TD
    P["Parent task / scope"] --> A["Child task A"]
    P --> B["Child task B"]
    P --> C["Child task C"]
    X["Parent cancel request"] --> P
    P -. "propagate cancel" .-> A
    P -. "propagate cancel" .-> B
    P -. "propagate cancel" .-> C
~~~

Child tasks still must cooperate to stop and clean up. The parent scope usually waits for child tasks to terminate before finishing scope shutdown.

### 5.2. When a child fails, how does the group respond?

Several policies exist:

- **Fail-fast:** an unacceptable failure in one child triggers the scope to request cancellation of remaining children.
- **Collect-all:** lets remaining children continue, collects all results/errors, then decides.
- **Supervisor:** one child failing does not automatically stop siblings; a supervision layer decides to restart, ignore, or transition state.

No single policy fits all task groups. If results depend on one another and are meaningful only when complete, fail-fast often fits. If tasks are independent, collect-all or supervisor policies may fit better.

### 5.3. Cancellation should not blindly propagate everywhere

A child task might be shared across multiple requests. If Request A cancels, it should not automatically cancel shared work that Request B still needs.

Define ownership clearly:

- Task exclusive to one request: can bind to the request scope.
- Shared task: needs reference/interest tracking or an independent owner.
- Long-lived background task: needs its own service/scheduler scope owner.

Sharing one cancellation token across unrelated parties can let one party inadvertently cancel another party's work if ownership is unclear.

## 6. Structured concurrency and structured lifetimes

**Structured concurrency** organizes concurrent work into scopes with clear lifetimes. A scope spawns child tasks, tracks outcomes, and does not complete until all children have been handled under the defined policy.

~~~mermaid
flowchart TD
    A["Open scope"] --> B["Spawn task A"]
    A --> C["Spawn task B"]
    A --> D["Spawn task C"]
    B --> E["Task A completes/fails/cancels"]
    C --> F["Task B completes/fails/cancels"]
    D --> G["Task C completes/fails/cancels"]
    E --> H["Scope collects outcomes"]
    F --> H
    G --> H
    H --> I["Close scope"]
~~~

### 6.1. Benefits of scopes

- Clear knowledge of who owns each task.
- Clear knowledge of which tasks must be awaited.
- A centralized place to collect errors.
- Explicit cancellation propagation rules.
- Prevents child tasks from outliving resources they depend on.
- Makes shutdown and testing more predictable.

### 6.2. Scopes do not solve every bug automatically

Structured concurrency provides structure and ownership rules, yet tasks still must:

- Cooperate with cancellation.
- Handle errors per contract.
- Clean up resources.
- Place timeouts on operations that may hang.
- Avoid publishing partial results as success.

### 6.3. Detached / background tasks

A detached task can continue running after its spawning scope closes. This is sometimes needed for genuine background work, but ownership must be explicitly transferred to a longer-lived service or scheduler.

If a detached task still references request context, sockets, transactions, or freed buffers, lifetime bugs occur. If the task fails with nothing observing it, errors go unnoticed.

Do not detach merely to avoid awaiting a child task. Define its owner, error sink, retry policy, and shutdown procedure.

## 7. Waiting for one task: join and retrieving outcomes

**Join** or wait-for-completion lets a caller wait for another task/thread to finish. After waiting, the caller retrieves the result, cancellation status, or error per API contract.

Pseudocode:

~~~text
task = start_work()

do_other_independent_work()

outcome = await_completion(task)

if outcome is success:
    use(outcome.value)
else if outcome is cancelled:
    handle_cancellation()
else:
    handle_error(outcome.error)
~~~

Join does not tell the task to stop. If the task hangs, an untimed join can block indefinitely. If the task needs a lock held by the joining caller, deadlock occurs.

## 8. Waiting for multiple tasks: all, any, and race

When coordinating related tasks, the waiting strategy directly affects results and task lifetimes.

### 8.1. Wait-all

Wait-all awaits every task in a group reaching a terminal state. Afterward, the caller collects results and errors from each task.

Suited when all results are needed, such as aggregating data from multiple independent sources.

Notes:

- If one task hangs, the entire group can wait forever.
- Requires a timeout or cancellation policy.
- Must decide whether to keep awaiting remaining tasks after the first error.

### 8.2. Wait-any

Wait-any returns when at least one task finishes or meets a chosen condition. Useful when querying redundant alternatives or processing whichever result arrives first.

However, the first task to finish might have failed or been cancelled. Callers must inspect the outcome instead of assuming success.

### 8.3. Race

A race runs multiple alternatives and picks an outcome based on a condition, such as the first valid response or fastest result. Once a winner is chosen, losing tasks normally need cancellation requests and cleanup awaiting.

~~~mermaid
flowchart TD
    A["Start alternatives A, B, C"] --> B["Wait for first matching outcome"]
    B --> C{"Winner found?"}
    C -- "Not yet" --> B
    C -- "Yes" --> D["Select result"]
    D --> E["Request cancellation of remaining tasks"]
    E --> F["Wait for losers to stop and clean up"]
    F --> G["Return result"]
~~~

Merely returning the winning result and abandoning losing tasks lets them keep consuming CPU, connections, and quotas after the request is done.

### 8.4. Waiting for a subset or quorum

Some jobs require a minimum number of results, such as 2 out of 3 replicas. Once quorum is reached, the system may cancel remaining work or continue waiting to gather extra data. Define this condition clearly; "enough results" does not always mean "the remaining tasks no longer have effects."

## 9. Error propagation and collecting multiple errors

Errors in child tasks need a path back to the accountable owner. Common models:

- Task stores its outcome and caller receives the error on join.
- Scope collects errors from all children upon closing.
- A callback/error channel receives errors asynchronously.
- A supervisor observes errors and decides whether to restart or continue.

### 9.1. Fail-fast

In a fail-fast model, a critical error transitions the scope to failing and sends cancel requests to related tasks.

Pros:

- Stops spending resources on results that can no longer be used.
- Reduces end-to-end failure detection time.
- Fits workflows where all steps must succeed together.

Trade-offs:

- Other tasks may have already caused side effects before receiving cancellation.
- Secondary errors can be lost if outcomes are not awaited and collected.
- Requires cleanup and handling of partially completed work.

### 9.2. Collect-all

Collect-all lets independent tasks finish and gathers all results/errors. Fits scenarios needing comprehensive error reporting across sources or best-effort execution.

Avoid collect-all if remaining tasks are expensive and their results become useless after the first failure.

### 9.3. Supervisor

A supervisor decouples a child's failure from sibling lifecycles. It can:

- Log the error and let remaining tasks continue.
- Restart a failed worker.
- Pause accepting new tasks.
- Route failed tasks to a dead-letter queue.
- Transition the service to a degraded state.

Supervisors need restart caps and backoff; endlessly restarting a persistently failing task creates a resource-burning loop.

### 9.4. Multiple errors happening close together

When multiple tasks fail concurrently, runtimes may return a composite error, the first error, or an outcome based on policy. Applications should retain enough context:

- Which task failed.
- Root cause and related error chain.
- Whether the error occurred before or after scope cancellation started.
- Which tasks succeeded.
- Which tasks were cancelled due to another task's failure.

Fail-fast cancellations are typically symptoms of the original error; avoid masking the root error behind a generic "cancelled" message.

## 10. Timeouts, deadlines, and cancellation

Timeouts and deadlines commonly trigger or bound waiting, yet do not share identical semantics across all APIs.

### 10.1. Wait operation timeout

A timed wait can return when time expires while the task has not finished. That **does not prove the task was cancelled**. The task may keep running unless the caller sends a cancel request or the API cancels automatically.

After a timeout, decide whether to:

- Keep waiting.
- Send a cancel request.
- Return a timeout status while handing task ownership to another owner.
- Execute a fallback.

### 10.2. Deadline

A deadline is an absolute point in time by which work must complete or loses value. Propagating deadlines down to child tasks lets them compute remaining time and avoid each layer setting timeouts longer than the overall budget.

If each layer sets independent timeouts without sharing a deadline, total elapsed time can far exceed end-to-end expectations.

### 10.3. Does deadline expiration automatically cancel?

Depends on the runtime/API. Some scopes bind deadlines to cancellation and automatically signal cancellation upon expiration; other operations merely return timeout to the waiter. Check the specific contract.

Even when a deadline triggers cancellation, tasks still need time to detect the signal and clean up. Deadlines do not guarantee instant forced termination at the exact timestamp.

## 11. Cleanup and cancellation safety

Tasks may hold files, sockets, locks, buffers, transactions, or other resources when a cancellation request arrives. Design cleanup as a normal part of control flow.

### 11.1. Ownership-scoped cleanup

Principles:

- Wherever a resource is created, an owner must be responsible for closing/releasing it.
- Cleanup must run on success, error, or cancellation when required by contract.
- Never free shared resources while other tasks still use them.
- Cleanup actions should be idempotent if they could be invoked multiple times.

Pseudocode:

~~~text
worker():
    resource = acquire_resource()
    try:
        perform_work(resource)
    finally:
        release_resource(resource)
~~~

This is a conceptual pattern. Exactly how cleanup guarantees behave under cancellation depends on runtime and API semantics.

### 11.2. Asynchronous cleanup

Some resources require async operations to close, flush, or send termination commands. Cancellation can arrive during cleanup itself.

Specify:

- Which cleanup steps must complete.
- Whether a non-cancellable cleanup window is permitted.
- Maximum grace period duration.
- What to do if cleanup itself fails.
- Whether cleanup can be safely retried.

### 11.3. Cancellation shielding

Some runtimes allow shielding a critical cleanup block temporarily from cancellation. This can help release locks, close handles, or finish operations needed to avoid state corruption.

Do not shield entire tasks or wait indefinitely. If cleanup hangs, the parent scope may never close. Use cleanup deadlines and a fallback plan when the grace period expires.

### 11.4. Do not swallow cancellation signals

If a task catches and ignores all errors, it may inadvertently treat cancellation as an ordinary error and keep running. Distinguish cancellation from business/system errors and follow runtime contracts to propagate or finalize the cancelled state.

## 12. Races between completion and cancellation

A task can finish almost at the exact same moment the caller issues a cancel request. For instance, the task wrote its result but has not yet published completion status; cancellation arrives in between.

The runtime needs clear rules deciding the final outcome:

- If completion already won, a late cancel request may not alter the result.
- If cancellation was accepted before the completion point, the task may terminate as cancelled.
- If side effects occurred, the task may need to return partial results or an indeterminate state per contract.

Do not assume every API prioritizes cancellation or completion identically.

### 12.1. Only one terminal outcome

A task must not report both success and cancellation as two separate final outcomes. Runtimes typically need a synchronized state transition so the terminal outcome latches once.

Conceptual pseudocode:

~~~text
try_complete(result):
    atomically:
        if state is Running:
            state = Completed
            store(result)
            return accepted
        else:
            return rejected

request_cancel():
    atomically:
        if state is Running:
            state = CancelRequested
            notify_task()
~~~

This is illustrative only. Actual states and race resolution depend on the API; do not build state protocols using plain variables when multiple threads operate concurrently.

### 12.2. Cancelling after side effects occurred

A task may have already submitted a payment request, written data, or emitted a message before receiving cancellation. Cancelling remaining computation does not undo completed side effects.

For work with side effects, provide:

- Idempotency keys or transaction IDs.
- Persistent progress state tracking.
- Proper transaction/commit boundaries.
- Compensation or business undo steps where possible.
- Status-query mechanisms when external system outcomes are ambiguous.

Cancellation is not automatic rollback.

## 13. Partial results and business consistency

When a task group is cancelled or one task fails, other tasks may already have completed. The system must decide whether to publish partial results or discard everything.

### 13.1. All-or-nothing

If results are only valid when all steps succeed, the scope can withhold publishing results until every task completes. On failure, roll back or compensate already-executed side effects if business rules require it.

### 13.2. Best-effort / partial success

If parts are independent, the system can return partial success alongside an error list. For instance, a dashboard aggregator can display data from two healthy sources and mark the third source unavailable.

Clearly represent:

- Which parts succeeded.
- Which parts failed.
- Which parts were cancelled.
- How incomplete or stale the data may be.

### 13.3. Transactions and compensation

Not all concurrent work fits inside a single transaction. With distributed side effects, sagas or compensation steps may be required. A completed step is not automatically undone merely because another task failed.

Design commit boundaries and recovery paths before adding cancellation to tasks with side effects.

## 14. Retries, cancellation, and load limits

Retries improve resilience to transient errors, yet can also prolong cancelled work or amplify load when systems are overloaded.

### 14.1. Cancellation must stop retry loops

Before starting the next retry attempt, a task must check:

- Has a cancel request been issued?
- Does the deadline still leave enough time?
- Is the error retryable?
- Does the backoff exceed the deadline?
- Is the dependent system currently overloaded?

### 14.2. Retry only appropriate errors

Do not retry all errors. Configuration errors, permission denials, or invalid inputs rarely resolve on retry. Reserve retries for transient errors per service contract.

### 14.3. Backoff and jitter

Exponential backoff with jitter prevents clients from retrying in synchronized bursts. Cap retry counts and total duration, and propagate cancellation/deadlines across attempts.

If a request is cancelled, stop retrying in the background unless work ownership was explicitly transferred to an independent background system.

## 15. Cancelling tasks in queues, pools, and during shutdown

A task may be sitting in a queue, running on a worker, or waiting on a dependency. Cancellation behaves differently by state.

### 15.1. Not yet started

If still queued, the scheduler can remove it or mark it cancelled so workers skip it upon dequeue. Ensure the task is not concurrently dispatched while cancelling.

### 15.2. Currently running

Running tasks usually need a cancellation signal and checkpoints. The scheduler can flag the cancel request, while the worker must cooperate to exit safely.

### 15.3. Pool shutdown

A typical shutdown sequence includes:

1. Stop accepting new tasks.
2. Choose whether to drain queued tasks or cancel waiting tasks.
3. Send cancel requests to running tasks if needed.
4. Wake waiting workers.
5. Wait for workers to finish within a grace period.
6. Collect final errors and results.
7. Close pool resources and dependencies once workers no longer use them.

### 15.4. Graceful shutdown vs. forced shutdown

Graceful shutdown gives tasks an opportunity to finish or stop cooperatively within a timeout. Forced shutdown can terminate processes/workers after timeout expiration, while accounting for unflushed writes and ambiguous side effects.

If a task cannot stop safely inside the same process, isolating it in a separate process can provide a cleaner recovery boundary.

## 16. Combined example: querying three data sources

An API needs information from three services A, B, and C and aggregates them. Suppose policy requires all three sources; if one suffers a fatal error or the user cancels, remaining tasks are asked to stop.

Pseudocode:

~~~text
handle_request(request):
    scope = create_task_scope(deadline = request.deadline)

    task_a = scope.start(fetch_source_A)
    task_b = scope.start(fetch_source_B)
    task_c = scope.start(fetch_source_C)

    try:
        outcomes = scope.wait_all()
        if any outcome is failure:
            return report_failure(outcomes)

        return combine(
            outcomes[A],
            outcomes[B],
            outcomes[C]
        )
    catch cancellation:
        scope.request_cancel_children()
        scope.wait_for_cleanup(grace_period)
        return cancelled_response()
    finally:
        scope.close()
~~~

This pseudocode illustrates ownership and policy, not a specific API. A correct implementation must clarify:

- Does `wait_all` fail fast or await all tasks?
- Does the first failure cancel remaining tasks?
- Does timeout automatically trigger cancellation or only end the wait?
- Do HTTP operations support cancellation and closing connections?
- Can tasks that sent side effects return an indeterminate state?
- Does the scope wait for cleanup before returning the response?

### 16.1. If only the first response is needed

If A, B, and C are equivalent replicas, the application can race them to select the first valid response. After selection:

1. Record the winning source.
2. Request cancellation of the remaining requests.
3. Wait within bounds for losing tasks to clean up or finish.
4. Monitor unresponsive tasks so they do not hold resources indefinitely.

Racing is only safe if responses from sources are truly interchangeable and request side effects cause no unwanted consequences.

## 17. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Calling cancel stops the task immediately." | Usually it is a request; the task must detect it and cooperate. |
| "Join timeout automatically cancels the task." | A timeout may only terminate the wait call; semantics depend on the API. |
| "Cancelling a parent automatically cancels all children in every runtime." | Cancellation propagation depends on ownership and scope structure. |
| "If one child fails, all siblings must stop." | Fail-fast, collect-all, and supervisor are distinct policies. |
| "Wait-any returning means a successful result arrived." | The first task to finish may have failed or been cancelled. |
| "Once a race finishes, losers can be abandoned." | Losing tasks can keep consuming CPU, connections, and resources. |
| "Cleanup always finishes even if the task is cancelled." | Cleanup depends on cancellation points and runtime semantics; design and test it explicitly. |
| "Cancellation means rollback." | Completed side effects require separate transactions, idempotency, or compensation. |
| "Catching and ignoring all errors makes tasks resilient." | It can swallow cancellation or critical errors and keep tasks running unexpectedly. |
| "Detached tasks need no owner." | Detached tasks still need management for errors, retries, resources, and shutdown. |
| "GC will close sockets immediately when a task is cancelled." | Memory lifetime and OS resource lifecycles must be managed separately. |
| "Retries stop automatically when a request is no longer needed." | Retries must explicitly check cancellation and deadlines. |

## 18. Key takeaways and application

When designing a group of concurrent tasks, answer six questions:

1. **Who owns the task?** Does it belong to a request, scope, worker pool, or background service?
2. **How is cancellation sent and observed?** Are there tokens, events, checkpoints, and ways to wake blocked operations?
3. **Which way does cancellation propagate?** Parent-to-child, child-failure-to-siblings, or an independent supervisor?
4. **How are results and errors awaited?** Join, wait-all, wait-any, race, fail-fast, or collect-all?
5. **How are cleanup and side effects protected?** Are ownership, idempotency, transactions, compensation, and grace periods defined?
6. **When is the work truly finished?** Is the task terminal, have child tasks stopped, and are resources handled?

**Cancellation** is part of the work lifecycle protocol, not just an API call. Systems must distinguish a cancellation request from a stopped state, define propagation across related tasks, await outcomes/errors, and finish cleanup. For tasks with side effects, cancellation must also coordinate with transactions, idempotency, or compensation.

In **RUNTIME_FUNDAMENTALS**, reliable concurrent task management means every task has an owner, a clear termination path, and an accountable receiver for outcomes or errors. Structured concurrency, cooperative cancellation, deadlines, wait policies, and cleanup prevent orphaned tasks, indefinitely held workers, and leaked resources — independent of programming language.
