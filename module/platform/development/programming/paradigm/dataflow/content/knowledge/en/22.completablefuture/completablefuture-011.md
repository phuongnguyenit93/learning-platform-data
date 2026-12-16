# Cancelling Futures and the Limits of Stopping Underlying Work

> **Key idea:** Cancelling a `CompletableFuture` is not the same as stopping the underlying executing task. Calling `cancel` on `CompletableFuture` transitions the future's state to cancelled by completing it with `CancellationException`; the `mayInterruptIfRunning` parameter does not control interrupting the executing thread. To genuinely stop work, the application must retain handles to tasks or resources, send appropriate cancel signals, and ensure running code cooperates to stop. For I/O, client-level cancellation or resource closing is also required; even after a client stops waiting, a remote service may already have executed side effects.

This lesson belongs to the **CompletableFuture** chapter of the **DATAFLOW_PROGRAMMING** module. It situates cancellation within an asynchronous dependency graph: sources spawn tasks, stages await or transform results, branches combine, and sinks perform side effects. The focus is on distinguishing future state from task lifecycle, understanding the limits of `cancel`, timeouts and cancellation propagation, combining `CompletableFuture` with `FutureTask`/`ExecutorService` when interruption is required, and designing bounded cancellation in pipelines.

## 1. Three Different Things Often Grouped Under Cancellation

In an asynchronous pipeline, at least three distinct entities must be separated:

1. **Future/result:** represents the outcome a consumer is waiting on.
2. **Task:** the actual work executing on an executor or thread.
3. **Underlying resource/operation:** the HTTP request, database statement, socket, file, or remote command used by the task.

Example:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(
        () -> blockingCustomerLookup(customerId),
        executor
    );
~~~

The `customer` variable is the result handle. The lambda is the submitted work. Inside the lambda may sit a waiting HTTP request. These three entities have related lifecycles yet are not automatically identical.

~~~mermaid
flowchart TD
    U["Caller"] --> F["CompletableFuture result"]
    F -. "represents completion" .-> T["Submitted task"]
    T --> R["HTTP / database operation"]
    C["Cancellation request"] --> F
    C -. "requires explicit wiring" .-> T
    T -. "client-specific cancel / close" .-> R
~~~

Calling `cancel` on the future lets the caller stop waiting for the result. Yet the task may keep running, and the remote request may keep proceeding.

### Learning Objectives

After this lesson, you will be able to:

1. Explain accurately what `CompletableFuture.cancel` does in Java.
2. Distinguish a cancelled result, an interrupted task, and cancelled I/O.
3. Understand cancellation behavior of dependent stages, `allOf`, and `anyOf`.
4. Distinguish future timeouts from deadlines and cancelling real operations.
5. Combine `CompletableFuture` with `FutureTask` to retain task handles.
6. Design code that stops cooperatively via interrupts or cancellation tokens.
7. Propagate cancellation in graphs without cancelling shared work unintentionally.
8. Handle races between completion, timeout, cancellation, and side effects.

## 2. What Does CompletableFuture.cancel Actually Do?

`CompletableFuture` exposes:

~~~java
boolean cancel(boolean mayInterruptIfRunning)
~~~

On `CompletableFuture`, this call is equivalent to completing the future exceptionally with `CancellationException`. The `mayInterruptIfRunning` parameter **has no effect on interrupting threads**, because `CompletableFuture` does not use thread interruption to control computations.

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(this::slowOperation, executor);

boolean cancelled = future.cancel(true);
~~~

After the call:
- The future enters the cancelled state.
- Callers invoking `get`/`join` receive `CancellationException` or a corresponding dependent exception.
- The future will not accept normal results afterward if cancellation won the completion race.
- The actual task may keep running until it finishes on its own.
- Already started side effects do not automatically roll back.

If the future already completed before `cancel`, `cancel` typically returns `false` and leaves the result unchanged.

### 2.1. isCancelled and isCompletedExceptionally

- **isCancelled():** `true` when the future completed exceptionally with `CancellationException`.
- **isCompletedExceptionally():** `true` for all exceptional completions, including business errors, runtime errors, and cancellation.
- **isDone():** `true` once the future has completed in any manner.

Do not treat every exceptional completion as cancellation. `TimeoutException`, `IOException`, or processing failures are distinct causes that may call for different policies.

### 2.2. get and join When Cancelled

If a future is cancelled directly:
- `get()` throws `CancellationException`.
- `join()` also throws `CancellationException`.

If a dependent stage fails because an upstream stage was cancelled, the dependent stage may complete exceptionally with a `CompletionException` whose cause is `CancellationException`. Therefore, not every dependent future reports `isCancelled() == true` even when the root cause is cancellation.

## 3. Crucial Example: Cancelling a Future Does Not Stop Its Supplier

~~~java
CompletableFuture<Void> work =
    CompletableFuture.runAsync(() -> {
        while (true) {
            doOneUnitOfWork();
        }
    }, executor);

work.cancel(true);
~~~

This snippet does not guarantee stopping the loop. `cancel(true)` marks the `CompletableFuture` as cancelled; it does not call `Thread.interrupt()` on the worker running the supplier.

If the supplier keeps running:
- CPU continues to be consumed.
- Resources may remain held.
- Side effects may still occur.
- The caller stopped waiting while the system continues working.

This is a common source of orphaned tasks: nobody is awaiting the result anymore, yet underlying work continues.

## 4. Cancellation of Dependent Stages

A pipeline can chain multiple stages:

~~~java
CompletableFuture<Result> result =
    loadOrder(orderId)
        .thenApply(this::validate)
        .thenCompose(this::enrich)
        .thenApply(this::toResult);
~~~

When an upstream stage completes exceptionally, dependent stages that have not yet run skip normal transformations and complete exceptionally along the dependency.

However, cancellation is not a graph-wide abort protocol:
- Cancelling the root stage does not interrupt all running tasks.
- Cancelling a dependent stage does not automatically cancel its source stage.
- Cancelling one branch does not automatically cancel sibling branches.
- Cancelling an aggregate future does not automatically stop previously combined operations.

### 4.1. Cancelling a Dependent Stage Does Not Cancel Upstream

~~~java
CompletableFuture<Data> source = loadData();
CompletableFuture<View> view =
    source.thenApply(this::toView);

view.cancel(true);
~~~

`view` becomes cancelled, while `source` can continue loading data. This often makes sense: one consumer losing interest in a result does not mean other consumers no longer need `source`.

If you want `source` to stop when zero interested consumers remain, the application must explicitly track ownership and consumer counts.

### 4.2. How Does Cancelling Source Affect Dependent Stages?

If `source` is cancelled before dependent stages finish, dependent stages complete exceptionally with a cancellation cause. Yet stages that have already run side effects or completed are not undone.

Do not rely on cancellation as a substitute for transactions, rollbacks, or compensation.

## 5. allOf and anyOf Do Not Automatically Cancel Remaining Branches

### 5.1. allOf

`CompletableFuture.allOf` creates a future completing when all input futures complete. If one future fails, `allOf` completes exceptionally after the input futures settle; it does not cancel remaining futures automatically.

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(profile, orders, recommendations);
~~~

If the caller cancels `all`, the `profile`, `orders`, and `recommendations` futures are not automatically cancelled.

### 5.2. anyOf

`CompletableFuture.anyOf` completes when one input future completes. Remaining futures can keep running.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, replica);
~~~

If `primary` wins, `replica` is not cancelled automatically. That can be desirable when replicas are reused or secondary outcomes remain useful. To stop losing requests, hold explicit cancellation handles for each request.

### 5.3. Policy When One Branch Fails

For multi-branch graphs, pick an explicit policy:
- **Fail-fast:** when a mandatory branch fails, request stopping remaining tasks.
- **Best-effort:** optional branches fail while main branches proceed.
- **Quorum/race:** complete once enough results arrive; actively cancel redundant work where possible.
- **Collect-all:** await every branch to build an aggregate report.

Each policy needs its own handling for running tasks, side effects, and resources.

## 6. Timeout Is Not Task Cancellation

Two commonly used APIs:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);
future.completeOnTimeout(fallback, 2, TimeUnit.SECONDS);
~~~

- `orTimeout` completes the `CompletableFuture` exceptionally with `TimeoutException` if the deadline expires first.
- `completeOnTimeout` completes the future normally with a fallback value if the deadline expires.
- Neither guarantees stopping the underlying supplier or I/O.
- Both act on the target future on which they are invoked; neither propagates cancel signals to upstream tasks.

If the supplier completes after the timeout already won, the late result cannot replace the completed future outcome. However, side effects inside the supplier may still have happened.

### 6.1. Race Between Timeout and Result

Suppose a request returns after 2.1 seconds while the timeout is 2 seconds:
- If the timeout wins, the future completes with `TimeoutException`.
- If the result completes first, the timeout does not change the result.
- If the remote server processed a write command while the response arrived late, client timeout does not prove the write did not occur.

For payments, sending emails, or writing data, use idempotency keys and status lookups before retrying.

### 6.2. Deadlines vs. Per-Stage Timeouts

A three-stage pipeline where each stage has a 2-second timeout can run nearly 6 seconds if each timeout starts fresh. If a request has a total 3-second deadline, each stage must receive the remaining time budget instead of resetting the full timeout.

Propagate deadlines or expiration timestamps through the graph.

## 7. Interrupts Are Cooperative Signals, Not Force-Kill Switches

Java threads support interruption. When a running thread receives an interrupt:
- The interrupt flag is set.
- Blocking methods such as `sleep`, `wait`, and `join` throw `InterruptedException`.
- Certain I/O APIs react by closing or waking operations per contract.
- CPU-bound code must check for interrupts explicitly to stop early.

Interruption does not force the JVM to halt arbitrary code. If a task ignores interrupts or sits inside an unresponsive library, the task may keep running.

### 7.1. Handling InterruptedException Properly

If a method cannot propagate `InterruptedException` to its caller, generally restore the interrupt flag before exiting:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Operation interrupted");
}
~~~

Never catch `InterruptedException` and silently ignore it. Swallowing interrupts prevents task managers from knowing a stop signal was delivered.

### 7.2. Checking Interrupts in CPU Loops

~~~java
Result compute(Input input) {
    State state = initialState();

    for (Chunk chunk : input.chunks()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Computation cancelled");
        }

        state = processChunk(state, chunk);
    }

    return finish(state);
}
~~~

Check at intervals large enough to avoid excessive overhead yet frequent enough to respond to cancellation within acceptable latency.

Do not use `Thread.interrupted()` for routine checks unless you intentionally want to clear the interrupt flag. `isInterrupted()` reads the status without clearing the flag.

## 8. Cancellation Tokens for Thread-Independent Work

Not every task executes on a thread the caller can interrupt. Application-managed cancellation tokens can be used instead.

~~~java
final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Operation cancelled");
        }
    }
}
~~~

Tasks check the token at safe points:

~~~java
Result process(Input input, CancellationToken token) {
    State state = initialState();

    for (Chunk chunk : input.chunks()) {
        token.throwIfCancelled();
        state = processChunk(state, chunk);
    }

    token.throwIfCancelled();
    return finish(state);
}
~~~

Tokens work well when:
- Multiple stages must receive the same stop signal.
- Tasks lack direct thread handles.
- You want cancellation checks at business boundaries.
- Checks are needed before starting the next side effect.

Tokens do not interrupt blocking I/O automatically. They take effect only when tasks check the token or wire it into corresponding cancel APIs.

## 9. Retaining Task Handles When Real Interruption Is Needed

When creating a task with `CompletableFuture.supplyAsync`, the API does not expose the internal `Future` handle to invoke `cancel(true)`. When task control is needed, submit a separate `FutureTask` and bridge its completion to a `CompletableFuture`.

The following example creates a result future for callers to observe while keeping a `FutureTask` to send an interrupt if the result is cancelled:

~~~java
static <T> CompletableFuture<T> submitCancellable(
    Executor executor,
    Callable<T> action
) {
    CompletableFuture<T> result = new CompletableFuture<>();

    FutureTask<T> task = new FutureTask<>(action) {
        @Override
        protected void done() {
            try {
                result.complete(get());
            } catch (CancellationException e) {
                result.cancel(false);
            } catch (ExecutionException e) {
                result.completeExceptionally(e.getCause());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                result.completeExceptionally(e);
            }
        }
    };

    result.whenComplete((value, error) -> {
        if (result.isCancelled()) {
            task.cancel(true);
        }
    });

    try {
        executor.execute(task);
    } catch (RejectedExecutionException e) {
        result.completeExceptionally(e);
    }

    return result;
}
~~~

How it works:
1. `FutureTask` holds the handle to the real task.
2. The executor runs the `FutureTask`.
3. When the task finishes, `done()` forwards the result or error to `CompletableFuture`.
4. If the caller cancels `result`, the callback calls `task.cancel(true)`.
5. `FutureTask` attempts to interrupt the worker if the task is running.
6. The task stops early only if the code or blocking API responds to interrupts.

This bridges the two abstractions. It still does not guarantee stopping native calls, remote operations, or code that ignores interrupts. In production, test against specific executors and I/O libraries, and handle rejections, cleanup, and cancellation races.

## 10. Cancelling I/O Requires Specific APIs

A task may be interrupted while an underlying request continues if the client or driver does not support cancellation that way.

Distinguish:
- Stopping waiting on the current thread.
- Cancelling a request in the HTTP client.
- Cancelling a statement or query in the database driver.
- Closing a socket/channel.
- Sending a cancel command to a remote service.
- Compensating side effects already accepted by a remote service.

For asynchronous HTTP client APIs, the request handle is often a `CompletableFuture` or custom client handle. Read the client's contract to verify whether `cancel` closes connections, sends stream resets, stops reading responses, or merely stops delivering results to the caller.

### 10.1. Do Not Assume Timeouts Roll Back Work

If a server receives an order-creation command and the client times out before receiving the response, the order may already exist. Retrying without an idempotency key can create a duplicate order.

For side effects:
1. Generate a stable command ID / idempotency key.
2. Send the same key on retries.
3. On timeout, query status by key.
4. Retry only actions not yet confirmed per contract.
5. Use compensation when business logic requires undoing an already executed side effect.

Cancellation is a control signal; rollback is a separate business workflow.

## 11. Cancellation and Stages Running on Different Executors

Example:

~~~java
CompletableFuture<Result> pipeline =
    CompletableFuture
        .supplyAsync(() -> cpuTransform(input), cpuExecutor)
        .thenCompose(value ->
            CompletableFuture.supplyAsync(
                () -> blockingLookup(value),
                ioExecutor
            )
        )
        .thenApply(this::toResult);
~~~

Cancelling `pipeline` does not automatically guarantee:
- The running CPU task gets interrupted.
- The I/O lookup cancels at the client.
- Submitted-but-not-started tasks are removed from executors.
- Side effects from earlier stages roll back.

If per-stage cancellation is needed, retain corresponding handles. One approach is an operation context holding cancellation tokens, `FutureTask` handles, and client request handles.

Do not hold only the final future and assume it controls all underlying work.

## 12. Designing Cancellation Scopes for Dataflow Graphs

A graph can have multiple branches:

~~~mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V --> P["Price calculation"]
    P --> I["Inventory reservation"]
    P --> A["Analytics"]
    P --> N["Notification"]
    I --> C["Confirm order"]
    A --> AS["Analytics sink"]
    N --> NS["Notification sink"]
~~~

When a caller cancels a request:
- Price calculation can stop if no longer needed.
- Inventory reservation must be cancelled or released per contract.
- Analytics can continue if it is a durable branch independent of request lifetime.
- Notifications may already have been sent; cancelling a future cannot unsend an email.

Classify nodes:
- **Request-scoped:** no longer needed when the request is cancelled.
- **Shared:** still used by other consumers.
- **Durable/background:** allowed to finish after the request ends.
- **Side-effecting:** requires idempotency or compensation.

A cancellation scope should cancel only nodes owned by that scope.

## 13. Intentional Cancellation Propagation

One implementation tracks cancellable handles inside a context:

~~~java
final class OperationScope {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final List<Future<?>> tasks = new CopyOnWriteArrayList<>();

    void register(Future<?> task) {
        if (cancelled.get()) {
            task.cancel(true);
            return;
        }

        tasks.add(task);

        if (cancelled.get() && tasks.remove(task)) {
            task.cancel(true);
        }
    }

    void cancel() {
        if (!cancelled.compareAndSet(false, true)) {
            return;
        }

        for (Future<?> task : tasks) {
            task.cancel(true);
        }
        tasks.clear();
    }

    boolean isCancelled() {
        return cancelled.get();
    }
}
~~~

This snippet illustrates handling the race where a task registers concurrently with scope cancellation. In production, bound retained handles, remove handles on completion, and manage resource-specific cancellation separately.

Do not retain completed tasks in the list indefinitely; the handle list itself is state requiring cleanup.

### 13.1. Cancelling Siblings on Fail-Fast

If a mandatory node fails, the scope can cancel siblings belonging to the same request. Yet if a sibling is a durable branch or shared task, keep it running.

Never implement a blanket rule "one failure cancels everything" when the graph has independent branches or side effects that must finish.

## 14. Cancellation and Backpressure

If producers keep creating tasks while consumers have cancelled, the system accumulates useless work.

When cancellation is requested:
- Stop accepting new inputs in that scope.
- Do not submit new stages for cancelled tasks.
- Cancel queued tasks if the executor permits.
- Signal running tasks.
- Drain queues and buffers per policy.
- Discard late results that are no longer eligible to commit.
- Keep durable events if replay is required.

Cancellation and backpressure complement each other: backpressure bounds admitted work; cancellation eliminates work no longer needed. Design both together alongside admission control.

## 15. Race Between Completion and Cancellation

Completion and cancellation can occur nearly simultaneously. `CompletableFuture` uses competitive completion: only one final outcome wins.

Cases:
- Result completes first: `cancel` returns `false`.
- Cancel wins first: result enters cancelled state; late completion does not change state.
- Timeout wins first: result completes exceptionally with `TimeoutException`.
- Fallback wins first: result completes normally with the fallback.

This determines only the future's state. The underlying task may still continue or may already have produced side effects.

### 15.1. Check Before Side Effects

Tasks should check cancellation/deadlines before performing critical side effects:

~~~java
token.throwIfCancelled();
deadline.throwIfExpired();

paymentClient.capture(command, idempotencyKey);
~~~

Still, a race window exists between checking and sending the request. For stronger guarantees, use transactions, idempotency, or fencing/version checks on the receiving system.

You cannot achieve atomicity between a local `AtomicBoolean` check and a remote side effect merely by polling a token.

## 16. Cancellation, Timeout, and Error Are Three Distinct States

| Situation | Future state | Underlying task | Typical required policy |
| --- | --- | --- | --- |
| Caller no longer wants result | Cancelled | May still run | Signal stop and clean up |
| Deadline expires | `TimeoutException` or fallback | May still run | Cancel task/resource, record deadline |
| Dependency fails | Exceptional | Usually ended or errored | Retry/fallback/DLQ |
| Executor rejects task | Exceptional with rejection | Task never ran | Backpressure/reject |
| Task interrupted | Exceptional or cancelled per bridge | May stop if cooperative | Clean up and preserve interrupt semantics |
| Remote request cancelled | Future/client-specific state | Server may have processed | Idempotency/lookup/compensation |

Do not collapse all errors into `CancellationException`. Preserve root causes so metrics, retries, and operations distinguish caller cancellation, timeouts, dependency failures, and overload.

## 17. Observing Cancellation in Production

Track these metrics:

- Cancellation request counts per graph, operator, and reason.
- Tasks actually stopped after cancellation.
- Time from cancellation request to task termination.
- Tasks still running after the result future was cancelled.
- HTTP/database operations actually cancelled by the client.
- Timeout counts and late completion counts.
- In-flight tasks, queue depth, and rejected executions.
- Resources released after cancellation.
- Side effects requiring lookup or compensation.
- Cancellation rates by endpoint and caller.

An especially revealing metric is **orphaned work**: tasks continuing to run with no valid consumer left. Rising counts indicate cancellation is merely changing future state without freeing real resources.

## 18. Testing Cancellation

Test these scenarios:

| Scenario | What to Verify |
| --- | --- |
| Cancel before task starts | Task performs no work if `FutureTask` was cancelled |
| Cancel while task runs | Interrupt is delivered; cooperative task stops |
| Task ignores interrupt | System detects task still running and limits impact |
| Cancel dependent stage | Upstream/shared source is not cancelled unintentionally |
| Cancel `allOf` | Input futures retain their own semantics |
| `anyOf` has a winner | Losers are cancelled if policy demands and handles exist |
| Timeout before completion | Future times out; underlying task handled per policy |
| Completion before timeout | Timeout does not overwrite result |
| I/O timeout after server accepted command | Idempotency/lookup prevents duplicate side effects |
| Cancel during task registration | No handle missed due to race |
| Cancel multiple times | Cleanup is idempotent; resources not freed twice |
| Executor shutdown | Queued and running tasks handled per policy |

Use latches/barriers in tests to control when tasks start, enter blocking states, and complete. Avoid long sleeps to assume exact race outcomes.

## 19. Process for Designing Cancellation in a Pipeline

1. **Identify owner:** who has authority to cancel an operation?
2. **Define scope:** request, graph, branch, or single record?
3. **Classify nodes:** request-scoped, shared, durable, or side-effecting?
4. **Retain task handles:** `FutureTask`/`ExecutorService` or dedicated cancel APIs.
5. **Design cooperative stopping:** interrupts, tokens, or API-specific cancels.
6. **Propagate deadlines:** pass remaining budget across stages.
7. **Bound in-flight work:** stop admitting and submitting new tasks once scope cancels.
8. **Clean up:** close resources, release permits, and remove handles.
9. **Protect side effects:** idempotency, lookups, or compensation.
10. **Handle races:** completion, timeout, and cancel yield a deterministic winner.
11. **Observe:** measure orphaned work and cancellation latency.
12. **Test:** queued/running tasks, I/O, shared branches, shutdown, and duplicate side effects.

Each stage should publish a cancellation contract: how signals arrive, expected response time, which resources close, what side effects may already have occurred, and cleanup completion conditions.

## 20. Practice Exercise: Cancelling an Order Request

An order request executes the graph:

~~~mermaid
flowchart LR
    S["Request"] --> V["Validate"]
    V --> P["Price calculation"]
    P --> I["Reserve inventory"]
    P --> A["Analytics event"]
    I --> D["Persist order"]
    D --> N["Send notification"]
~~~

Suppose the caller disconnects after inventory reservation begins but before receiving a response.

Answer the following:

1. Does cancelling the aggregate future stop the reservation?
2. If reservation ran via `supplyAsync`, does `cancel(true)` interrupt the worker?
3. What must the reservation API support so it can be cancelled or released?
4. Should the analytics event be cancelled with the request?
5. If the database already committed yet the response timed out, what must an order retry use?
6. When the caller disconnects, which stages are request-scoped and which are durable?
7. How do you avoid sending the notification twice?
8. Which metrics reveal that tasks keep running after callers disconnect?

<details>
<summary>Suggested Solution</summary>

Cancelling the aggregate future only changes the result status; it does not automatically stop the supplier or reservation. `CompletableFuture.cancel(true)` does not interrupt workers. Retain a task handle or use a reservation API providing a cancel/release operation. If the reservation already succeeded, release it via a token/reservation ID per contract and ensure release is idempotent.

Analytics can be a durable branch emitted via an outbox and allowed to finish after the request ends. If the database already committed, retries need a stable idempotency key and an order status lookup before recreating. Notifications should attach to the order ID with deduplication/outbox to prevent duplicate sends. Track orphaned tasks, open reservations, request cancellation latency, late completions, and duplicate notifications.

</details>

### Self-Check Questions

1. **Does `CompletableFuture.cancel(true)` interrupt a supplier?** No; `mayInterruptIfRunning` does not control interruption.
2. **Does cancelling a future stop I/O?** Not guaranteed; requires client cancellation APIs or closing resources.
3. **Does cancelling a dependent stage cancel upstream?** Not automatically.
4. **Does cancelling `allOf` cancel every input future?** No.
5. **Does `orTimeout` stop underlying tasks?** Not guaranteed; it completes the future with `TimeoutException`.
6. **Is interrupt a forced-kill command?** No; tasks and APIs must cooperate.
7. **When use `FutureTask`?** When you need a handle to cancel the task and deliver interrupts to workers.
8. **Does a timeout prove a remote side effect did not happen?** No; use idempotency and status lookups.
9. **What should cancellation scope be based on?** Ownership, dependencies, shared work, and side-effect semantics.
10. **What is orphaned work?** Tasks that keep running even though no valid consumer remains for their results.

## 21. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Cancellation** | Signal indicating work no longer needs to continue |
| **Cancelled future** | Future completed exceptionally with `CancellationException` |
| **Underlying task** | Actual work executed by an executor |
| **Interrupt** | Cooperative signal sent to a thread |
| **Cancellation token** | Flag or object propagating stop signals across stages |
| **FutureTask** | A `Future` that is also a `Runnable`, enabling task control |
| **Dependent stage** | Stage derived from another stage's outcome |
| **Cancellation propagation** | Mechanism forwarding cancel requests across related nodes |
| **Cancellation scope** | Boundary of operations a caller has authority to cancel |
| **Deadline** | Final point in time when a result remains useful |
| **Orphaned work** | Tasks running without any valid remaining consumer |
| **Idempotency key** | Stable identifier preventing retried requests from duplicating side effects |
| **Compensation** | Business action undoing an already committed side effect |
| **Backpressure** | Throttling admitted work to match downstream capacity |

## 22. Conclusion

`CompletableFuture.cancel` changes the future's state rather than automatically stopping submitted underlying computations. The `mayInterruptIfRunning` flag does not send interrupts to supplier threads. Cancelling dependent stages, `allOf`, and `anyOf` is likewise not a graph-wide abort mechanism.

To genuinely stop tasks, retain task handles such as `FutureTask`, send interrupts or cancellation tokens, and ensure running code cooperates to stop. To stop I/O, invoke client cancellation APIs or close resources per client contracts. For remote side effects, timeouts and cancellations do not prove operations never occurred; rely on idempotency, status lookups, or compensation.

Good dataflow designs explicitly define cancellation owners, scopes, task handles, resource cleanup, deadlines, backpressure, and policies for shared/durable branches. When these contracts are clear, systems can stop unneeded work while protecting data and preventing orphaned tasks.
