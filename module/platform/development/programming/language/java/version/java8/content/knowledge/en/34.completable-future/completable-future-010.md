# Keeping Asynchronous Chains Observable and Non-Blocking with CompletableFuture

`CompletableFuture<T>` is a Java 8 API for representing a **result that will become available in the future** and defining **processing steps that depend on that result**. It remains supported today and is a useful tool for coordinating asynchronous tasks. However, simply calling `supplyAsync` or returning a `CompletableFuture` is not enough to build a truly effective system: if one stage calls `join()` to wait for the next stage, workers remain tied up just waiting. If a stage fails without logs, trace IDs, timeouts, or metrics, the processing chain becomes hard to observe in production.

Guiding principle throughout:

> **Express dependencies via chains, preserve error states throughout, observe every critical boundary, and block only at synchronous boundaries that genuinely need the result.**

This lesson introduces the `CompletableFuture`/`CompletionStage` model; `thenApply`, `thenCompose`, `thenCombine`; observation via `whenComplete`, `handle`, `exceptionally`; executors; trace context propagation; timeouts, cancellation, retries, backpressure, testing, along with a standalone Java example runnable on JDK 17+. It uses only knowledge **still applicable in current Java**. APIs added after Java 8 explicitly note their starting version.

## 1. `CompletableFuture` Is a Completion Graph, Not Just a Background Thread

A `CompletableFuture` chain describes **conditions under which stages complete**. When a stage succeeds, success-dependent callbacks can run; when a stage fails, normal branches can be skipped and errors propagate to dependent results.

~~~text
RequestContext(traceId)
  |
  +--> fetchUserAsync -------------> fetchGreetingAsync ---+
  |                                                       |
  +--> fetchPlanAsync ------------------------------------+--> combine
                                                               |
                                                               v
                                                            format
                                                               |
                                                               v
                                                          observe final
                                                               |
                                                               v
                                                      return CompletionStage
~~~

- `fetchUserAsync` and `fetchPlanAsync` do not depend on each other, so they can start simultaneously.
- `fetchGreetingAsync` needs user data, so it is chained via `thenCompose` after user.
- `combine` only processes when both greeting and plan complete normally.
- `observe final` can record status and duration without altering the result.
- The service can **return the final stage** so the caller continues without forcing a thread to wait.

Do not treat every arrow in the diagram as a thread. `CompletableFuture` callbacks can run on the thread completing the stage, a thread participating in completion, or an application-chosen executor. The model is **dependency and completion**, not a fixed thread map.

### 1.1. Guarantees to remember

1. Registering callbacks via `thenXxx` normally **does not make the caller wait** for the preceding stage to finish.
2. When a stage ends, the outcome can be **normal, exceptional, or cancelled**; errors do not vanish simply because a later step is not invoked.
3. A stage returning `CompletableFuture<T>` may have completed immediately, complete later, or never complete if there is no completion source.
4. `join` and `get` **can block the calling thread** if the result is not ready yet.
5. Attaching callbacks does not automatically turn a blocking I/O library into non-blocking network I/O.

## 2. Choosing Public API Types and Matching Tools

`CompletableFuture<T>` implements both `Future<T>` and `CompletionStage<T>`. `CompletionStage` focuses on **chaining further processing**; `CompletableFuture` also has manual completion tools, state checks, and `Future`-style methods.

| Component | Meaning | When appropriate |
|---|---|---|
| `CompletionStage<T>` | Interface for dependency chains | API wants callers to compose processing without managing completion |
| `CompletableFuture<T>` | `CompletionStage` + completable `Future` | Creating stages, bridging callbacks, controlling timeouts |
| `supplyAsync(supplier, executor)` | Runs supplier via executor | Tasks with a return value |
| `runAsync(runnable, executor)` | Runs action via executor | Work completing with `Void` |
| `completedFuture(value)` | Already-valued future | Cache hits, tests, and instant results |
| `failedFuture(error)` | Immediately failed future (Java 9+) | Preserving errors in async contracts |
| `thenApply` | Transforms one value into another | Fast map/format/validate |
| `thenCompose` | Chains a stage-returning function and flattens | Fetching dependent on prior data |
| `thenCombine` | Combines two results | Fan-in of two independent tasks |
| `whenComplete` | Observes success/error | Metrics, tracing, logging |
| `handle` | Maps outcome to a new value | Error mapping and result policies |
| `exceptionally` | Recovers on error with a value | Explicit fallbacks |

For public service APIs, `CompletionStage<Result>` often expresses intent better when callers only need to chain. However, **do not treat this interface type as an absolute security layer**: `toCompletableFuture()` lets callers obtain a corresponding `CompletableFuture`, with behavior depending on implementation. APIs like `minimalCompletionStage()` and `copy()` introduced in Java 9 can restrict modifying the original future in certain scenarios.

If callers must call `orTimeout` or inspect `Future` states, returning `CompletableFuture` can make sense. The contract should clearly state **who owns completion, timeouts, and cancellation**.

## 3. `thenApply` and `thenCompose`: Differing at Async Boundaries

`thenApply` is used when the processing function **immediately produces a value** from the available result:

~~~java
CompletableFuture<String> name = userFuture
        .thenApply(user -> user.name().trim().toUpperCase());
~~~

This is a **code snippet** with `userFuture` and `User` defined by the application. When merely trimming and formatting a string, the callback is short and needs no extra background task.

Conversely, if the dependent function **returns another future**, use `thenCompose` to flatten.

### 3.1. Anti-pattern: `join` inside a callback

~~~java
CompletableFuture<UserView> bad = findUserAsync(id)
        .thenApply(user -> {
            Details details = loadDetailsAsync(user).join();
            return new UserView(user, details);
        });
~~~

This is a **code snippet illustrating an approach to avoid**; application types/functions are omitted here. The issue is not `UserView` but `join()` inside the callback. If the `details` future has no result yet, the callback holds the thread just to wait, causing:

- Wasted workers and longer executor occupancy.
- Higher risk of starvation/deadlock when the child stage uses the same small-worker pool.
- Mixing actual processing time with wait time in callback duration.
- Harder latency analysis and increased congestion under heavy load.

Fix to:

~~~java
CompletionStage<UserView> good = findUserAsync(id)
        .thenCompose(user ->
                loadDetailsAsync(user).thenApply(
                        details -> new UserView(user, details)));
~~~

`thenCompose` connects the child stage's result without a callback sitting waiting on it.

### 3.2. Nested futures are a warning sign

~~~java
CompletableFuture<CompletableFuture<Details>> nested =
        findUserAsync(id)
                .thenApply(user -> loadDetailsAsync(user));

CompletableFuture<Details> flat =
        findUserAsync(id)
                .thenCompose(user -> loadDetailsAsync(user));
~~~

If `loadDetailsAsync` returns `CompletableFuture<Details>`, the first variable is a future holding **another future**. It can complete as soon as the inner future is created, before `Details` has data. Only the second variable is a stage completing when `Details` is actually ready.

**Reading rule:** next step returns a value directly → `thenApply`; next step returns a `CompletionStage` → `thenCompose`. Do not use `join` to force the second stage into a direct value.

### 3.3. Do not overuse Async overloads

`thenApplyAsync(fn, executor)` is useful when a transformation is CPU-heavy or needs scheduling isolation. Yet for `String::trim`, spawning an extra task rarely helps. `thenComposeAsync(fn, executor)` schedules **the function creating the child stage**; the stage returned by that function still obeys its own execution mechanism.

There is no guarantee an Async stage always runs on a **new thread** or the same thread name; executors can reuse workers. Choose overloads based on real work, not “more Async is better.”

## 4. Independent Tasks: `thenCombine` and `allOf`

If user and plan are independent:

~~~java
CompletableFuture<User> user = loadUserAsync(id);
CompletableFuture<Plan> plan = loadPlanAsync(id);

CompletableFuture<View> view = user.thenCombine(
        plan, (u, p) -> new View(u, p));
~~~

This is a snippet with two hypothetical APIs. Both calls are initiated; `thenCombine` **does not block the caller thread** and computes only once both results succeed.

Do not write:

~~~java
User u = loadUserAsync(id).join();
Plan p = loadPlanAsync(id).join();
return new View(u, p);
~~~

That waits for `user` first before even starting `plan`, losing concurrency and creating a blocking point on the caller.

### 4.1. `allOf`: completes all, does not aggregate values

`CompletableFuture.allOf(a, b, ...)` returns `CompletableFuture<Void>`, completing when all given futures complete, and completing exceptionally if one or more branches fail per API rules.

~~~java
CompletableFuture<String> a = callAAsync();
CompletableFuture<Integer> b = callBAsync();

CompletableFuture<Summary> result =
        CompletableFuture.allOf(a, b)
                .thenApply(ignored ->
                        new Summary(a.join(), b.join()));
~~~

This is an illustrative snippet. Calling `join` inside `thenApply` in **this very specific case** does not block because the callback runs only after `allOf` completes normally, meaning `a` and `b` are already done. Nevertheless, for **two typed futures**, `thenCombine` is more readable and reduces confusion around blocking.

Do not assume `allOf` automatically cancels remaining futures when one branch fails. Explicit cancellation policies are needed if cancellation matters for business logic and resources.

### 4.2. `anyOf` is not the first successful branch

`anyOf` completes with **whichever future completes first**, whether normal or exceptional. It returns `CompletableFuture<Object>` and does not automatically cancel losing branches. If the goal is “get the first successful response from multiple replicas,” you must handle per-branch errors, merge policies, and still-running resources; `anyOf` alone is insufficient.

## 5. Observability Means Being Able to Answer Operational Questions

An asynchronous chain in production should let you answer:

- Which request was slow? Which **Trace ID** links the stages?
- Which stage failed, and was the error recovered via fallback?
- Was slowness in the executor queue, in real I/O, or in result processing?
- How many requests are in-flight; how many timed out or were cancelled?
- Which stage's p95/p99 latency rose first?
- Are retries pushing a dependency into overload?
- Which futures were created and never completed?

Best practice is using **stable, business-meaningful stage names**: `lookupUser`, `loadProfile`, `loadPlan`, `buildResponse`, rather than just `stage1`/`stage2`.

### 5.1. Commonly used signals

| Signal | What to record | Notes |
|---|---|---|
| Structured log | traceId, stage, outcome, error type | Do not log tokens/PII by default |
| Distributed tracing | Span per unit of work, parent/child links | Propagate context across async hops |
| Metrics counter | Success, error, timeout, cancellation | Stage/dependency labels with finite cardinality |
| Latency histogram | Stage and pipeline duration | Inspect p95/p99, not just averages |
| Executor metrics | Active count, queue depth, rejected tasks | Distinguish worker shortage from slow dependencies |
| Recovery metrics | `fallback.used`, `retry.attempt` | Final normal completion might be a degraded result |

**Never use individual `traceId` values as high-cardinality metric labels.** Every request would create a new time series, exploding monitoring resource usage. `traceId` belongs in logs/traces; metrics typically label stage, operation, dependency, and outcome.

### 5.2. Using `whenComplete` to observe success and failure

~~~java
CompletableFuture<Result> monitored =
        original.whenComplete((value, error) -> {
            if (error == null) {
                metrics.increment("stage.ok");
            } else {
                metrics.increment("stage.failed");
                logSafeError(error);
            }
        });
~~~

This is an **illustrative snippet**; `Result`, `original`, `metrics`, and `logSafeError` are application-defined. `whenComplete` runs when the stage completes normally or exceptionally. If the callback throws no exception, the returned stage preserves **the same value or the same error state**.

However, an observability callback throwing an exception can fail the returned stage or alter error outcomes per `CompletionStage.whenComplete` rules. Therefore:

1. Logs and metrics must be short, thread-safe, and resilient to sink errors.
2. Never make synchronous telemetry HTTP calls or call `join` inside callbacks.
3. Never mutate business outcomes via `whenComplete`; use `handle`/`exceptionally` when changes are needed.
4. Never assume callbacks run on the request thread; non-Async actions may run on the stage-completing thread or a participating completion caller.

### 5.3. Observe errors before fallback

~~~java
CompletableFuture<String> result = fetchAsync()
        .whenComplete((value, error) -> {
            if (error != null) reportError(error);
        })
        .exceptionally(error -> "fallback");
~~~

This is a **code snippet with hypothetical application APIs**. The fetch error is recorded before `exceptionally` produces a **replacement normal result**. If logging is attached only after `exceptionally`, dashboards may record the final stage as successful and **miss the upstream failure**.

A request with a successful fallback should generally emit two signals:

- **Upstream failure:** the dependency genuinely failed.
- **Degraded/recovered result:** the caller could receive a policy-approved replacement result.

Never report an upstream as healthy just because the final future holds no exception.

## 6. Measuring Latency Accurately: Observe Completion Rather Than Random Logging

You can measure from stage registration to completion:

~~~java
long began = System.nanoTime();

CompletableFuture<T> observed = future.whenComplete(
        (value, error) -> {
            long duration = System.nanoTime() - began;
            recordStageLatency(duration);
        });
~~~

This is an **illustrative snippet** with `T`, `future`, and `recordStageLatency` defined by surrounding code. `System.nanoTime()` is suitable for measuring **duration within a single JVM**, not UTC timestamps for cross-machine logging.

Duration measured from registration can include **queue wait, dependency wait, and execution time**, depending on the future's source. When distinguishing causes is needed:

~~~text
time enqueued -> time worker starts -> time I/O ends
       queue wait       execution / I/O
             \              /
               total latency
~~~

Never see a stage taking 500 ms and assume the CPU spent 500 ms computing. It may have sat in a queue for 450 ms and executed for 50 ms.

### 6.1. Observation must be lightweight

If a pipeline handles many requests/second and each request has multiple stages, emitting synchronous logs for every stage can itself become a bottleneck. Use structured logging, trace sampling, async exporters, bounded telemetry queues, and fallback handling when collectors are unreachable.

If a metrics callback accidentally throws an error, **prevent observability from breaking business outcomes**. Depending on policy, guard instrumentation separately or decouple export from the hot path while still recording an exporter-failure signal.

### 6.2. Error states must be classified

Do not store only a boolean `isCompletedExceptionally()`. Distinguish:

- `success`: stage completed normally.
- `dependency failure`: an API genuinely failed.
- `timeout`: deadline arrived, which may not mean I/O stopped.
- `cancelled`: caller no longer needs the result.
- `recovered`: fallback converted an error into an accepted outcome.

A `null` value can still be a **normal completion**. Inside `whenComplete`, check `error == null` to determine status, never `value == null` as a definitive sign of failure.

## 7. Trace Context Across Executors and `ThreadLocal`

MDC/logging contexts and `ThreadLocal` are typically bound to a **thread**. When `CompletionStage` switches executors or a callback runs on another thread, `ThreadLocal` data **is not guaranteed** to propagate automatically.

Safe, explicit approach: pass an **immutable context** in method signatures:

~~~java
record RequestContext(String traceId, String tenantId) {}

CompletionStage<UserView> loadView(
        RequestContext ctx, Executor executor) {
    return fetchAsync(ctx, executor)
            .thenCompose(user ->
                    enrichAsync(ctx, user, executor));
}
~~~

This is a JDK 17+ illustrative snippet, with `UserView` and fetch/enrich functions defined by the application. If using OpenTelemetry or a tracing framework, choose the library's **official context propagation API** to capture/restore context across executors.

### 7.1. When MDC is mandatory

Safety rule:

~~~text
caller captures context
  -> schedule callback with context
  -> worker restores context
  -> execute callback
  -> finally restore previous context / clear
~~~

Executors reuse threads; forgetting to clear means a later request's logs may carry the previous request's trace. Avoid inventing a shared global mutable context for all requests. Avoid retaining heavy full request objects inside long-running closures, which increases memory retention.

### 7.2. Keep sensitive data out of traces

Trace ID, stage name, and error type usually suffice for correlation. Never write full User objects, passwords, tokens, emails, or request bodies into metrics/logs. When business IDs are required, enforce access controls and data protection policies per system standards.

## 8. Executors: Choosing the Right Resource for the Right Job

`CompletableFuture.supplyAsync(supplier)` without an executor and many default `Async` overloads typically use `CompletableFuture`'s base `ForkJoinPool.commonPool()`, subject to documented conditions/exceptions. This is convenient for short CPU tasks yet **not suitable by default for long blocking I/O**.

~~~java
ExecutorService ioExecutor =
        Executors.newFixedThreadPool(12);

CompletableFuture<Data> future =
        CompletableFuture.supplyAsync(
                () -> blockingRemoteCall(), ioExecutor);
~~~

Illustrative snippet with `Data` and `blockingRemoteCall` defined by the application. The caller can proceed, yet **a worker may still sit waiting on I/O**. This differs from truly async HTTP clients/drivers, where I/O and completion manage resources under a different model.

### 8.1. Async and non-Async

| Method | When does callback run? | Notes |
|---|---|---|
| `thenApply(fn)` | When previous stage succeeds; may run on completing thread | Do not block for long |
| `thenApplyAsync(fn)` | Default async facility | Adds scheduling overhead |
| `thenApplyAsync(fn, executor)` | Caller-chosen executor | Useful for isolating a CPU pool |
| `thenCompose(fn)` | Callback creates dependent stage | No need to join child |
| `thenComposeAsync(fn, executor)` | Schedules callback creating child stage | Child stage has its own mechanism |
| `whenComplete(fn)` | On normal/error completion | Observe quickly, do not throw |
| `whenCompleteAsync(fn, executor)` | Observes via executor | Do not use an already-congested pool for critical telemetry |

**Async does not promise a new thread.** The executor may run on a reused worker, wait in a queue, or reject tasks when overloaded. Never write tests requiring callbacks to run on a specific thread name unless the contract guarantees it.

### 8.2. Deadlock/starvation from `join` on small pools

Counter-example **not to run**:

~~~java
ExecutorService one = Executors.newSingleThreadExecutor();

CompletableFuture<String> stuck =
        CompletableFuture.supplyAsync(() -> {
            return CompletableFuture.supplyAsync(
                    () -> "ready", one).join();
        }, one);
~~~

The sole worker is waiting on the inner future; the inner task sits in that very worker's queue. The result may **never complete** due to self-inflicted worker starvation. The fix is **composing via `thenCompose`** and avoiding blocking workers, or redesigning work sources.

### 8.3. Fixed thread pools do not automatically solve overload

`Executors.newFixedThreadPool(n)` typically uses a queue to hold work exceeding worker counts. If arrival rate exceeds processing rate, queues and memory can grow. Add **bounded queues, admission control, bulkheads, rate limits, or backpressure** depending on architecture.

`CallerRunsPolicy` can run tasks on the caller when the pool is full, acting as backpressure yet also potentially **blocking event-loop/request threads**; never choose it implicitly without analysis.

Shut down executors according to application lifecycle—**do not** create a new pool per request. If using virtual threads on JDK 21+, that is another architectural option for blocking I/O, not a reason to treat `CompletableFuture` as obsolete.

## 9. Error Handling: `whenComplete`, `handle`, `exceptionally`

| Operator | Runs on | Should replace value? |
|---|---|---|
| `whenComplete((v,e)->...)` | Success and failure | No, for observation |
| `handle((v,e)->newV)` | Success and failure | Yes, returns new output |
| `exceptionally(e->fallback)` | Failure | Yes, recovers with a value |
| `exceptionallyCompose(e->otherStage)` | Failure, Java 12+ | Yes, recovers with an async stage |
| `thenApply(fn)` | Success | Transforms value, does not handle upstream errors |

An error in `supplyAsync` completes the future exceptionally. Success-dependent `thenApply`/`thenCompose` callbacks do not run without a success value; the error propagates per contract.

### 9.1. `CompletionException` and root errors

`join()` can throw unchecked `CompletionException` for computation errors; `get()` can throw checked `ExecutionException` and `InterruptedException` while waiting. Callers need to inspect the cause rather than checking message strings to decide retries/validation.

~~~java
.exceptionally(error -> {
    Throwable cause = error;
    while (cause instanceof CompletionException
            && cause.getCause() != null) {
        cause = cause.getCause();
    }
    if (cause instanceof KnownMissingDataException) {
        return safeFallback();
    }
    throw new CompletionException(cause);
})
~~~

This is an **illustrative snippet**; `KnownMissingDataException` and `safeFallback` belong to the application. Right policy: fall back only for errors **explicitly deemed recoverable**; never swallow bugs, authorization failures, or validation errors as fake successes.

### 9.2. Async fallbacks should not `join`

Avoid:

~~~java
.exceptionally(error -> backupServiceAsync().join())
~~~

Use the current API available since Java 12:

~~~java
CompletableFuture<Data> recovered = primaryAsync()
        .exceptionallyCompose(error -> backupServiceAsync());
~~~

This is a snippet with application-supplied functions/types. `exceptionallyCompose` flattens the fallback stage like `thenCompose` but for the exception branch, without holding a worker waiting for the result.

When Java 8 support is mandatory, async recovery can be modeled via `handle` returning a stage followed by `thenCompose`. However, on JDK 17+, `exceptionallyCompose` is clearer and remains supported.

### 9.3. Retries are also a dependency chain

~~~java
CompletionStage<Response> result = primaryAsync()
        .exceptionallyCompose(error -> {
            if (isTransient(error)) {
                return secondaryAttemptAsync();
            }
            return CompletableFuture.failedFuture(error);
        });
~~~

This is a **Java 17+ snippet illustrating a single retry**, with application-defined functions/types. In production, add jittered backoff, max attempt limits, an overall deadline, idempotency checks, and attempt metrics. Never retry every exception; data-writing APIs in particular need duplicate-write prevention.

`CompletableFuture.delayedExecutor(...)` (Java 9+) or a framework scheduler can schedule retries after a delay without using `Thread.sleep` to tie up a worker.

## 10. Stage Timeouts Differ from Blocking Callers Waiting on Timeout

Since Java 9, `CompletableFuture` provides:

~~~java
CompletableFuture<Response> timed =
        remoteAsync().orTimeout(
                800, TimeUnit.MILLISECONDS);
~~~

`orTimeout` configures the future to complete exceptionally with `TimeoutException` if no result arrives on time; **it returns the receiver `CompletableFuture` itself**. It is **not** a call blocking the caller for 800 ms.

~~~java
CompletableFuture<Response> fallback =
        remoteAsync().completeOnTimeout(
                safeDefault(), 800, TimeUnit.MILLISECONDS);
~~~

`completeOnTimeout` completes **that future itself** with the default value if unfinished. Use only when a fallback satisfies the business contract.

**Warning:** because both methods mutate the receiver future itself, adding a timeout to a shared future can affect multiple consumers. When independent deadline policies are needed, create an appropriate dependent stage/copy and manage ownership clearly.

### 10.1. Timeouts do not guarantee cancelling I/O

The future may complete with `TimeoutException`, while the underlying network/database request keeps running and occupying a worker. Configure timeouts at **client/driver** level and deadlines at **pipeline** level when required. If a request times out while the underlying task keeps running, you need policies for resource handling, late-completion logging, and concurrency budgets.

Unlike `orTimeout`:

~~~java
Response response = remoteAsync().get(
        800, TimeUnit.MILLISECONDS);
~~~

`get(timeout)` **blocks the current thread** while waiting, then throws `TimeoutException` if unfinished. It can fit at a **controlled synchronous boundary**, but should not sit on request event loops or callbacks needing to preserve async throughput.

### 10.2. Overall deadlines vs. per-dependency timeouts

If calling A then B then C sequentially, a 2-second timeout per step can stretch the total request to nearly 6 seconds before fallback. If the overall SLA is 2 seconds, enforce an **overall deadline**, propagating remaining budget or setting a clear timeout policy on a final stage. Combine with driver timeouts to curb work continuing after the caller gives up.

An `orTimeout` on the final stage only guarantees that stage's outcome changes at the deadline; it does not replace deadline propagation or underlying cleanup.

## 11. `cancel` Does Not Equate to Interrupting the Real Task

~~~java
CompletableFuture<String> pending = new CompletableFuture<>();
boolean cancelled = pending.cancel(true);
~~~

With `CompletableFuture`, `cancel(mayInterruptIfRunning)` completes the future with `CancellationException` if cancellation wins the completion race; the `mayInterruptIfRunning` parameter **has no task-control effect** per documentation, because `CompletableFuture` does not directly manage the computation completing it.

Never assume `cancel(true)` aborts the underlying HTTP call, JDBC query, or all upstream stages. If a library provides a real cancel API, wire request cancellation to that API and actively manage cleanup.

### 11.1. Losing branches are not cancelled automatically

- Cancelling a dependent stage does not promise cancelling upstream.
- Cancelling `allOf` does not promise cancelling all constituent futures.
- `anyOf` completing does not automatically cancel unfinished branches.
- A timeout on one stage is not an I/O cancellation protocol.

A clear policy is needed for **who owns the task, when the caller no longer needs the result, how to actually stop execution, and how to avoid reporting late success as success for an already-ended request**.

## 12. Complete Java Program: Non-Blocking and Observable Chain

Save as **`ObservableFutureDemo.java`**, compiling with **JDK 17+**. The program uses only the JDK, requiring no external libraries. It uses:

1. Two independent tasks: User lookup and plan lookup.
2. `thenCompose` to build a greeting once the user is known.
3. `thenCombine` to merge results.
4. An `observed` helper tagging `traceId`/stage name and recording status and latency in `ConcurrentHashMap` inside `whenComplete`.
5. A failure branch recorded before `exceptionally` returns a fallback.
6. `join()` only at the **outer CLI boundary** to print stdout; never calling `join` inside stages.
7. Shutting down the executor when done to avoid leaking workers.

~~~java
import java.util.*;
import java.util.concurrent.*;

public class ObservableFutureDemo {
    record Request(String traceId, int userId) {}
    record User(int id, String name) {}

    private static final Map<String, String> status =
            new ConcurrentHashMap<>();
    private static final Map<String, Long> latencyNanos =
            new ConcurrentHashMap<>();

    private static <T> CompletableFuture<T> observed(
            String traceId, String stage, CompletableFuture<T> future) {
        long startedAt = System.nanoTime();
        return future.whenComplete((value, error) -> {
            long duration = Math.max(0L,
                    System.nanoTime() - startedAt);
            String key = traceId + "/" + stage;
            status.put(key, error == null ? "ok" : "failed");
            latencyNanos.put(key, duration);
        });
    }

    private static CompletableFuture<User> findUser(
            int id, Executor executor) {
        return CompletableFuture.supplyAsync(() -> {
            if (id < 0) {
                throw new IllegalArgumentException("invalid user id");
            }
            return new User(id, "Lan");
        }, executor);
    }

    private static CompletableFuture<String> greeting(
            User user, Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> "Hello " + user.name(), executor);
    }

    private static CompletableFuture<String> plan(Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> "basic", executor);
    }

    private static CompletableFuture<String> run(
            Request request, Executor executor) {
        CompletableFuture<User> user =
                observed(request.traceId(), "lookup",
                        findUser(request.userId(), executor));

        CompletableFuture<String> hello = user.thenCompose(
                u -> observed(request.traceId(), "greeting",
                        greeting(u, executor)));

        CompletableFuture<String> servicePlan =
                observed(request.traceId(), "plan", plan(executor));

        CompletableFuture<String> combined =
                observed(request.traceId(), "combine",
                        hello.thenCombine(servicePlan,
                                (h, p) -> h + " / " + p));

        return observed(request.traceId(), "result",
                combined.thenApply(String::toUpperCase));
    }

    public static void main(String[] args)
            throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            Request request = new Request("REQ-42", 42);
            CompletableFuture<String> good = run(request, executor);

            CompletableFuture<String> bad =
                    observed("REQ-FAIL", "lookup",
                            findUser(-1, executor))
                    .thenCompose(user -> greeting(user, executor))
                    .whenComplete((value, error) ->
                            status.put("REQ-FAIL/pipeline",
                                    error == null ? "ok" : "failed"))
                    .exceptionally(error -> {
                        status.put("REQ-FAIL/recovery", "used");
                        return "UNAVAILABLE";
                    });

            System.out.println("Success: " + good.join());
            System.out.println("Stages: "
                    + String.join(", ",
                            "lookup=" + status.get("REQ-42/lookup"),
                            "greeting=" + status.get("REQ-42/greeting"),
                            "plan=" + status.get("REQ-42/plan"),
                            "combine=" + status.get("REQ-42/combine"),
                            "result=" + status.get("REQ-42/result")));
            System.out.println("Failure fallback: " + bad.join());
            System.out.println("Failure observed: "
                    + status.get("REQ-FAIL/pipeline"));
            System.out.println("Recovery used: "
                    + status.get("REQ-FAIL/recovery"));

            CompletableFuture<String> ready =
                    CompletableFuture.completedFuture("READY");
            System.out.println("Completed future: " + ready.join());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Run commands:

~~~bash
javac -encoding UTF-8 ObservableFutureDemo.java
java ObservableFutureDemo
~~~

Verified stdout:

~~~text
Success: HELLO LAN / BASIC
Stages: lookup=ok, greeting=ok, plan=ok, combine=ok, result=ok
Failure fallback: UNAVAILABLE
Failure observed: failed
Recovery used: used
Completed future: READY
~~~

### 12.1. Explaining the output lines

- `Success: HELLO LAN / BASIC`: lookup and plan merged successfully, then formatted.
- `Stages: lookup=ok, greeting=ok, plan=ok, combine=ok, result=ok`: every stage had its status recorded. Do not infer **thread execution order** from text order, since text is printed after futures complete.
- `Failure fallback: UNAVAILABLE`: the fallback result applied only on the failure-test branch.
- `Failure observed: failed`: the pipeline before fallback recorded the error.
- `Recovery used: used`: a separate metric distinguishes recovery from error-free execution.
- `Completed future: READY`: when data is already available, `completedFuture` can be returned without spawning threads needlessly.

`latencyNanos` is recorded yet not printed: actual timings fluctuate across CPUs, worker counts, and schedulers, so they should not appear in expected stdout. In production, export them as histograms with clear units and controlled cardinality.

### 12.2. Pre- and post-conditions of `whenComplete`

`whenComplete` returns a dependent stage, and its callback must finish before the new stage is considered complete. In the example, the helper only updates a thread-safe map without throwing errors or sending synchronous telemetry; therefore, statuses/latencies of stages leading to `result` are already populated when `good.join()` returns. That does **not** mean an external telemetry exporter has finished flushing—if exporting asynchronously, separate lifecycle and shutdown policies are needed.

### 12.3. How is the test error handled?

`findUser(-1, executor)` intentionally throws `IllegalArgumentException`. Success-dependent `thenCompose` skips `greeting`; `whenComplete` records `failed`, and then `exceptionally` returns `UNAVAILABLE`. In real products, falling back on a negative ID may **not be a valid policy**; the demo solely illustrates observation and recovery ordering. Never use `exceptionally` to catch every error and return unconditional success.

## 13. Testing Completion Semantics Instead of Using `Thread.sleep`

| Test case | What to verify |
|---|---|
| `thenApply` after successful source | Value transformed accurately |
| `thenCompose` with unfinished child stage | Final future stays pending |
| `thenCombine` with two independent sources | Returns result only when both succeed |
| One source fails | Dependent stage receives exceptional completion |
| Non-throwing `whenComplete` | Preserves success/failure while recording metrics |
| `exceptionally` | Recovers only on the error branch |
| Fallback occurs | Upstream failure metric is still recorded |
| `orTimeout` | Future receives appropriate timeout outcome |
| `completeOnTimeout` | Returns default value when unfinished |
| `cancel` | Cancels future without assuming worker was interrupted |
| Trace ID across executors | No ID mix-up between requests |
| Pool saturation | Clear rejection/backpressure policy |
| Shutdown | No leaked executors/clients |
| Retry | Capped at configured max attempts, no retrying permanent errors |

### 13.1. Testing `thenCompose` with controlled futures

~~~java
CompletableFuture<String> outer = new CompletableFuture<>();
CompletableFuture<String> inner = new CompletableFuture<>();

CompletableFuture<String> flat =
        outer.thenCompose(value -> inner);

outer.complete("ready");

if (flat.isDone()) {
    throw new AssertionError("Inner stage not complete");
}

inner.complete("done");

if (!"done".equals(flat.join())) {
    throw new AssertionError("Unexpected result");
}
~~~

This is a Java snippet running inside a method with `import java.util.concurrent.*;`. It verifies **completion relationships** without sleeps or guessing scheduler timings. `join` here is an assertion on a manually completed future, not a business blocker mid-pipeline.

### 13.2. Deterministic error tests

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> recovered =
        source.exceptionally(error -> "fallback");

source.completeExceptionally(
        new IllegalStateException("expected"));

if (!"fallback".equals(recovered.join())) {
    throw new AssertionError("Wrong recovery");
}
~~~

This test needs no real backend or waiting for timeouts; it clarifies the exceptional branch. For timeout tests, use controllable schedulers/clocks or configured-deadline integration tests rather than writing `Thread.sleep(1000)` hoping CI hits the timing.

### 13.3. What should tests not assert?

Never hardcode thread names of normal callbacks, never force two independent branches to complete in one exact order, never rely on English text of JDK exception logs, and never assert exact nanosecond latencies. Only assert **values, states, trace IDs, fallback counts, and resource invariants** specified by the contract.

## 14. Service API Design and Waiting Boundaries

A service API might use:

~~~java
interface ProfileService {
    CompletionStage<UserView> loadView(
            String userId, RequestContext context);
}
~~~

Illustrative interface snippet with application types. The benefit of **returning the final `CompletionStage`** is that callers can keep chaining or pass the stage to an HTTP framework supporting async handling.

If the framework supports `CompletionStage<Response>`, handlers should do the same:

~~~java
return service.loadView(id, context)
        .thenApply(this::mapResponse);
~~~

This is an example inside a controller method with `service`, `mapResponse`, and variables supplied. Do not replace it with `return service.loadView(...).toCompletableFuture().join()` on a request/event-loop thread.

### 14.1. When is `join`/`get` acceptable?

- **CLIs** needing to print the final result and wait for completion before exiting.
- **Synchronous adapters** with no way to return future results, running on a thread/pool permitted to wait and bounded by timeouts.
- **Synchronous unit tests** that control source completion.
- **After `allOf` succeeds**, joining already-completed futures purely to read values (no longer waiting), though `thenCombine` is often easier to read.

Do not block inside `thenApply`/`whenComplete` or event loops when non-blocking chaining is available. The phrase “never use `join`” is overly extreme; more accurately, **never hold a thread waiting on an uncompleted future when it can be expressed as a dependency relationship**.

### 14.2. Futures are insufficient for backpressured streaming

`CompletableFuture` fits a **single final result** or a finite result graph. For continuous streams of elements needing backpressure, consider `Flow.Publisher` or an appropriate reactive library. Java 21+ provides virtual threads as an architectural option for blocking I/O; that does not render `CompletableFuture` obsolete. Choose models based on I/O libraries, complexity, resources, and operability.

## 15. Review Checklist for an Asynchronous Chain

Before merging, ask:

1. Does the public method return the **stage genuinely representing the final work**?
2. Are `join`, `get`, or `Thread.sleep` sitting inside callbacks/stages?
3. Are independent tasks initiated upfront before combining?
4. Is `thenCompose` used when a callback returns a `CompletionStage`?
5. Are any fire-and-forget stages actually required to finish before success?
6. Are `traceId`/correlation IDs and stable stage names present?
7. Does `whenComplete` perform blocking I/O or throw unintended errors?
8. Are upstream errors observed before fallbacks?
9. Is the fallback truly safe for the type of error that occurred?
10. Is the timeout an overall deadline or per-dependency, and does underlying I/O have its own timeout?
11. Is cancellation wired to the underlying request when real aborting is needed?
12. Are executors adequately isolated with bounded queues and in-flight limits?
13. Is sensitive information stripped from logs, and do metric labels have sensible cardinality?
14. Are retry limits, backoff/jitter, and idempotency in place for writes?
15. Do tests cover success/error/timeout/cancel and shutdown?

A thorough review sees both **the dependency graph and the error graph**, rather than caring only that the chain returns the right value on the happy path.

## 16. Common Mistakes and Fixes

**Mistake 1 — `thenApply(...join())`:** holds a worker waiting for a child stage; switch to `thenCompose`.

**Mistake 2 — `thenApply` returning a nested future:** output is a future containing a future without waiting for child work; use `thenCompose` to flatten.

**Mistake 3 — Running independent tasks sequentially:** joining after the first task before calling the second; initiate both and use `thenCombine`.

**Mistake 4 — Using `Async` on every callback:** adds overhead and complicates tracking executors; use only when scheduling requires it.

**Mistake 5 — Thinking callbacks always run on the request thread:** the executing thread depends on how the stage completes and the executor.

**Mistake 6 — Putting blocking I/O on `commonPool`:** can cause starvation; pick an async I/O library or a dedicated budgeted executor.

**Mistake 7 — Assuming `supplyAsync` makes all I/O non-blocking:** the caller does not wait, yet the worker can still be blocked.

**Mistake 8 — Creating a future nobody ever completes:** hangs requests; callback bridges need success, error, timeout, and cancellation paths.

**Mistake 9 — Logging only after fallback:** hides upstream failures; log/meter errors before `exceptionally`.

**Mistake 10 — Using `whenComplete` to alter values:** it is an observation hook; use `handle` or `exceptionally` for transformation/recovery.

**Mistake 11 — Letting telemetry throw exceptions:** can corrupt business outcomes; keep observability lightweight and safe.

**Mistake 12 — Using `value == null` to detect errors:** normal completion can produce null; check `error`.

**Mistake 13 — Failing to propagate context:** thread logs cannot be correlated to the same request; pass context or use a propagator.

**Mistake 14 — Using each `traceId` as a metric label:** explodes time-series cardinality; keep `traceId` in logs/traces.

**Mistake 15 — Using `nanoTime` as a UTC timestamp:** it is only suitable for relative intervals within a JVM.

**Mistake 16 — Treating `orTimeout` as cancelling I/O:** timeout only changes the future's outcome without necessarily stopping the underlying operation.

**Mistake 17 — Calling `orTimeout` on a shared future without considering ownership:** alters results for other consumers because it mutates the future itself.

**Mistake 18 — Using `cancel(true)` as a guaranteed interrupt command:** `CompletableFuture` does not directly manage the underlying task.

**Mistake 19 — Treating `anyOf` as first success:** it is actually first completion, including errors.

**Mistake 20 — Infinite retries:** can crush dependencies; enforce limits, backoff, deadlines, and idempotency.

**Mistake 21 — Fixed pool with unbounded queue:** overload still grows memory; add bounded concurrency/backpressure.

**Mistake 22 — Failing to close executors and clients:** leaks resources; CLI/tests may fail to exit.

**Mistake 23 — Testing thread order and exact nanoseconds:** scheduling is not a contract; test results and completion.

**Mistake 24 — Calling `get(timeout)` on an event loop:** it still blocks the caller; use async deadlines/return stages.

## 17. Self-Practice Exercises

1. Why is `thenApply(user -> fetchAsync(user).join())` an anti-pattern? Rewrite it with `thenCompose`.
2. When a callback returns `CompletableFuture<Details>`, what nested type does `thenApply` produce?
3. Two independent sources `user` and `plan`: which operation combines them without calling `join`?
4. When `source` fails, does a success-dependent `thenApply` callback run?
5. Why should `whenComplete` be placed before `exceptionally` when upstream error metrics are needed?
6. When can `whenComplete` cause a dependent stage to fail with a new error?
7. Why is `ThreadLocal`/MDC not automatically guaranteed across executors?
8. Does `supplyAsync(() -> blockingDbCall())` truly keep the worker non-blocking on I/O?
9. Does `thenApplyAsync` create a separate new thread for every callback?
10. Distinguish `orTimeout` and `get(timeout)` regarding blocking behavior.
11. Does `orTimeout` guarantee the underlying HTTP request is cancelled?
12. Does `cancel(true)` guarantee interrupting a `CompletableFuture` worker?
13. Does `allOf` return a `List` of results?
14. Does `anyOf` guarantee the first successful result?
15. When is `join` acceptable?
16. How should dashboards represent a failed dependency that a fallback recovered?
17. Why do data-writing APIs need idempotency when retrying?
18. If a pool's queue keeps growing, what resource mechanisms should be added?
19. Why not use `traceId` as a metric label?
20. If `auditAsync` returns a `CompletionStage` and must succeed before the response, how should it be composed?

**Answer hints:** (1) Holds worker waiting; use `thenCompose(user -> fetchAsync(user))`. (2) `CompletableFuture<CompletableFuture<Details>>`. (3) `thenCombine`. (4) No. (5) To record failure before fallback makes output normal. (6) When the observation callback itself throws an exception. (7) `ThreadLocal` is per-thread, not per-request. (8) No, the worker can still block. (9) No, executors reuse workers. (10) `get(timeout)` blocks; `orTimeout` changes completion at deadline. (11) No. (12) No. (13) No, `CompletableFuture<Void>`. (14) No, first completion may be an error. (15) Synchronous boundaries like controlled CLIs/tests. (16) Separate upstream failure + recovery/degraded metric. (17) To avoid duplicate writes. (18) Bound queue, admission control, backpressure. (19) Cardinality too high. (20) `thenCompose(result -> auditAsync(result))`.

## Summary

`CompletableFuture` describes **completion relationships**. Keep pipelines free of needless blocking via `thenCompose` for dependent async tasks, `thenCombine` for independent tasks, and **returning the final stage** to async callers instead of calling `join` mid-chain. Attach `whenComplete` to observe success/error, keep trace contexts explicit, distinguish real failures from fallbacks, and monitor stage latencies and executor resources. Timeouts and cancellation on `CompletableFuture` **do not automatically stop I/O**; retries need limits and deadlines. Designing this way keeps pipelines both semantically sound and easy to diagnose, while avoiding holding threads just to wait for results already represented by futures.

### Current Official Documentation

- [Oracle Java SE 27 — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 27 — CompletionStage](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [Oracle Java SE 27 — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 27 — ForkJoinPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Oracle Java SE 27 — TimeUnit](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Oracle Java SE 27 — java.util.concurrent](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html)
