# Timeouts with orTimeout and completeOnTimeout

In an asynchronous dataflow, a task may wait on a database, HTTP service, message broker, or another dependent `CompletableFuture`. If a dependency responds too slowly, downstream stages wait too, requests hold resources longer, and overall pipeline latency rises. A timeout establishes an upper bound on waiting so the system can transition to an error state or use a predefined replacement value.

Java provides two utility methods starting in Java 9 on `CompletableFuture`:

- `orTimeout(timeout, unit)`: if the future has not completed within the deadline, completes it exceptionally with `TimeoutException`.
- `completeOnTimeout(value, timeout, unit)`: if the future has not completed within the deadline, completes it normally with `value`.

These two methods look similar because both schedule a timer, yet their result contracts differ sharply. `orTimeout` signals that the computation missed its deadline; `completeOnTimeout` turns expiration into a fallback result. Choosing the wrong one can hide dependency failures as valid data or fail a pipeline when a backup value would have been acceptable.

This lesson belongs to the **CompletableFuture** chapter of the `DATAFLOW_PROGRAMMING` module. We examine the semantics of both APIs, races between real completion and timeouts, impacts on shared futures, differences between timeouts and cancellation, per-stage vs. end-to-end deadlines, exception handling, testing, and designing safe fallbacks.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `orTimeout` and `completeOnTimeout` complete a future.
2. Distinguish exceptional completion from normal completion with a fallback.
3. Understand that both methods return the same future instance they are called on and affect shared dependent stages.
4. Handle races between real results and timeouts.
5. Distinguish a future's timeout from cancelling tasks or stopping real I/O.
6. Design per-dependency timeouts and end-to-end deadlines.
7. Handle `TimeoutException` via `get`, `join`, `exceptionally`, `handle`, and `whenComplete`.
8. Test timeouts without relying on long waits or flaky tests.

## 1. Why Does Dataflow Need Timeouts?

A graph may contain multiple sequential dependencies:

```mermaid
flowchart LR
    A["Receive request"] --> B["Load order"]
    B --> C["Call inventory"]
    C --> D["Calculate shipping"]
    D --> E["Write response"]
```

If `Call inventory` never completes, shipping calculation and response writing cannot progress. Requests can retain connections, memory, permits, or worker slots for long periods. When many requests hang concurrently, the system can exhaust resources even while CPU sits idle.

A timeout bounds how long to wait for a future. On expiration, the pipeline can:

- Return a timeout error to the caller so the caller can retry or display an appropriate message.
- Switch to a backup source if a fallback makes business sense.
- Skip optional data and proceed with a marked degraded result.
- Cancel/close the dependency request if the API supports true cancellation.

Timeouts are part of observable behavior contracts: callers need to know whether a result is a real success, a fallback, a timeout, or a cancellation.

### Timeouts Do Not Make Tasks Run Faster

A timeout only bounds how long a future is awaited. It does not reduce dependency latency, does not free connections if the client lacks a request-closing mechanism, and does not guarantee background computation has stopped. Therefore, distinguish `CompletableFuture`'s completion state from the lifecycle of the underlying task or I/O it represents.

## 2. Two Timeout APIs Since Java 9

Method signatures:

```java
CompletableFuture<T> orTimeout(long timeout, TimeUnit unit)

CompletableFuture<T> completeOnTimeout(T value, long timeout, TimeUnit unit)
```

These were added in Java 9. The `timeout` parameter is the number of units specified by `TimeUnit`, such as `TimeUnit.MILLISECONDS` or `TimeUnit.SECONDS`.

Calling these methods does not block the calling thread until time expires; it registers the timeout action and returns the future immediately. Timers may fire late if the runtime or host is overloaded, so a timeout is a scheduler-driven completion bound rather than a millisecond-exact real-time guarantee.

Both methods belong to `CompletableFuture`, not to the `CompletionStage` interface. If an API returns `CompletionStage<T>`, you can call `toCompletableFuture()` to obtain a `CompletableFuture` view and apply a timeout; understand the source stage implementation's semantics and avoid assuming every implementation shares the same ownership/cancellation behavior.

### orTimeout: Exceptional Completion on Expiration

```java
CompletableFuture<String> response = fetchFromRemote();

response.orTimeout(500, TimeUnit.MILLISECONDS);
```

If `response` has not completed 500 ms after `orTimeout` is called, the future completes exceptionally with `TimeoutException`. Downstream dependent stages observe this error and take the error path unless a handler transforms the error into another result.

If the real result completes before the timeout, the timeout does not alter the completed result. If the future was already complete before the method was called, the timeout does not alter that completion either.

### completeOnTimeout: Fallback on Expiration

```java
CompletableFuture<Inventory> inventory = loadInventory(productId)
        .completeOnTimeout(Inventory.unknown(), 300, TimeUnit.MILLISECONDS);
```

If the future does not complete within the deadline, it completes normally with `Inventory.unknown()`. Downstream receives the fallback value as a normal completion. Consequently, downstream cannot tell on its own whether the value came from the live service or a timeout; if provenance matters, the fallback should carry metadata such as `source=FALLBACK` or `stale=true`.

### Quick Comparison

| Property | `orTimeout` | `completeOnTimeout` |
| --- | --- | --- |
| Outcome on expiration | Exceptional completion | Normal completion with fallback value |
| Do error handlers run? | Yes, unless handled earlier | No, because future completes normally |
| Use when | Expiration is an operation error | A valid, acceptable fallback exists |
| Return value on success | Real result | Real result |
| Return value on expiration | No normal value | Passed `value` |

Do not use `completeOnTimeout(null, ...)` as a default way to avoid exceptions. `null` makes it hard for downstream to distinguish fallbacks from missing data and can cause `NullPointerException` in subsequent stages.

## 3. Both Methods Mutate the Target Future

An important API detail is that both `orTimeout` and `completeOnTimeout` return **the exact `CompletableFuture` instance on which they are called**, rather than creating an independent timeout future the way `thenApply` creates a new dependent stage.

```java
CompletableFuture<String> original = fetch();
CompletableFuture<String> timed = original.orTimeout(1, TimeUnit.SECONDS);

System.out.println(original == timed); // true
```

This has consequences when multiple components share one future. Applying a timeout directly on that future changes the completion state observed by all consumers. A consumer with a short deadline can force the shared future to complete exceptionally for another consumer willing to wait longer.

### Shared Future Example

```java
CompletableFuture<Profile> shared = profileService.load(userId);

CompletableFuture<Profile> forHttpRequest =
        shared.orTimeout(200, TimeUnit.MILLISECONDS);

CompletableFuture<Profile> forBackgroundJob = shared;
```

If the HTTP request's timeout wins the race, `shared` also becomes exceptional. The background job sees the timeout even though its own deadline is longer. This is usually unintended when one future is shared across branches.

### Creating a Consumer-Specific Timeout

When independent deadlines are needed, create an isolated future representing the consumer's view—for instance using `copy()` on Java 9+ and applying the timeout to the copy:

```java
CompletableFuture<Profile> shared = profileService.load(userId);

CompletableFuture<Profile> httpView = shared.copy()
        .orTimeout(200, TimeUnit.MILLISECONDS);

CompletableFuture<Profile> backgroundView = shared.copy()
        .orTimeout(5, TimeUnit.SECONDS);
```

A timeout on `httpView` does not directly complete `shared` or `backgroundView` exceptionally. However, it also does not cancel the source computation; the copy only establishes an isolated completion view. If the source finishes after the view times out, the already-completed view does not change state.

`copy()` returns a `CompletableFuture` completed with the source future's result, without allowing callers to complete the source future backward. This is helpful when isolating consumer impact. On older Java versions or different abstractions, create an isolated dependent stage with `thenApply(Function.identity())` and attach the timeout to that stage.

```java
CompletableFuture<Profile> httpView = shared
        .thenApply(Function.identity())
        .orTimeout(200, TimeUnit.MILLISECONDS);
```

## 4. Race Between Real Results and Timeouts

A timeout does not guarantee that a real result arriving near the deadline will definitely be discarded. Real completion and timeout compete to complete the same future. `CompletableFuture` allows only one completion to win; a later completion cannot overwrite an already finalized state.

```mermaid
sequenceDiagram
    participant C as Caller
    participant F as CompletableFuture
    participant R as Remote service
    participant T as Timeout trigger
    C->>F: Start operation and timeout
    par Competing completions
        R->>F: Complete with result
        T->>F: Complete with TimeoutException
    end
    Note over F: First successful completion wins
    F-->>C: Result or timeout
```

Examples:

- Remote service finishes before timeout: the future holds the remote result.
- Timeout completes the future first: the future holds `TimeoutException`; a late remote result cannot replace that state.
- Both events happen nearly simultaneously: whichever wins the completion race determines the observed outcome.

Do not write logic assuming the timeout always wins the instant the clock crosses the boundary. When business logic requires a strict absolute deadline, check elapsed time at the boundary before accepting/committing results instead of relying solely on timer callback ordering.

### When Does the Timeout Duration Start?

The countdown starts when `orTimeout` or `completeOnTimeout` is called, not automatically when a business request was created elsewhere. If you create a future, perform some work, and then attach a timeout, the time elapsed before attaching is not counted toward that timeout.

Therefore, apply timeouts when waiting on the dependency begins, or pass an absolute deadline from the entry point so downstream stages calculate the remaining budget.

## 5. Timeouts and Cancellation Are Different Concepts

When `orTimeout` wins the race, the future transitions to exceptional completion. That **does not mean the background task stopped**. If a supplier is running, an HTTP request was dispatched, or a database query is executing, that computation can continue until the dependency finishes on its own or its own API is cancelled.

`CompletableFuture.cancel(true)` likewise primarily sets the future's completion state to `CancellationException`; the `mayInterruptIfRunning` flag does not guarantee interrupting the background computation because `CompletableFuture` does not necessarily own the executing thread or task. Use the cancellation API of the executor, HTTP client, database driver, or I/O library to stop real work.

| Action | What changes? | Guarantees stopping I/O / background work? |
| --- | --- | --- |
| `orTimeout` | Future completes exceptionally with timeout | No. |
| `completeOnTimeout` | Future completes normally with fallback | No. |
| `cancel(true)` | Future completes exceptionally with cancellation | Not guaranteed; depends on task/executor/API. |
| Dependency-specific cancel/close | Requests cancelling request or releasing resource | Depends on the dependency's contract. |

### Consequences of Work Continuing After Timeout

If requests time out while underlying HTTP/database calls continue, the system accumulates orphaned requests. Callers receive timeouts yet dependencies continue consuming connections, CPU, memory, and quotas. Under rising load, orphaned work worsens overload.

A production design must coordinate timeouts with:

- Client-level request timeouts when supported by the library.
- Cancellation propagation when callers no longer care about results.
- Bounds on concurrency/in-flight requests and connection pools.
- Idempotency if operations might have caused side effects before timing out.
- Metrics for timeouts, cancellations, and late completions.

### HTTP Client Example

Java HTTP Client's `HttpRequest.Builder.timeout(Duration)` sets a request-level timeout. This is a different layer of protection from timing out an aggregate future:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofMillis(400))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> response =
        httpClient.sendAsync(request, HttpResponse.BodyHandlers.ofString());
```

A request-level timeout allows the HTTP client to apply its own exchange timeout semantics. Adding `orTimeout` onto `response` adds a deadline at the completion stage; do not assume it automatically triggers HTTP exchange cancellation.

## 6. Per-Stage Timeouts vs. End-to-End Deadlines

A pipeline often has multiple asynchronous steps. Distinguish **stage timeouts** (bounding one dependency) from **end-to-end deadlines** (the total budget of a request).

### Individual Timeouts per Dependency

```java
CompletableFuture<Order> order = loadOrder(orderId)
        .orTimeout(300, TimeUnit.MILLISECONDS);

CompletableFuture<Inventory> inventory = order
        .thenCompose(value -> loadInventory(value.productId()))
        .orTimeout(250, TimeUnit.MILLISECONDS);

CompletableFuture<Quote> quote = inventory
        .thenCompose(value -> calculateQuote(value))
        .orTimeout(200, TimeUnit.MILLISECONDS);
```

Each timeout guards a portion of the graph. However, total duration can approach the sum of all timeouts plus overhead and processing time. If the overall request SLA is 500 ms, configuring 300 + 250 + 200 ms will not uphold that SLA.

### End-to-End Deadline

You can apply a timeout to the final future after assembling the chain:

```java
CompletableFuture<Quote> result = loadOrder(orderId)
        .thenCompose(order -> loadInventory(order.productId()))
        .thenCompose(inventory -> calculateQuote(inventory));

result.orTimeout(500, TimeUnit.MILLISECONDS);
```

A timeout on the final future limits how long the caller waits for the entire chain from the moment the timeout is attached. Upstream stages may still continue running without cancellation propagation.

### Propagating an Absolute Deadline

In deep or multi-branch graphs, propagate a single shared deadline rather than resetting a full timeout window at every stage. Use `System.nanoTime()` to measure elapsed time because it is a monotonic clock suitable for durations and immune to wall-clock adjustments.

```java
static long remainingNanos(long deadlineNanos) {
    return deadlineNanos - System.nanoTime();
}

static <T> CompletableFuture<T> applyDeadline(
        CompletableFuture<T> source, long deadlineNanos) {
    long remaining = remainingNanos(deadlineNanos);
    if (remaining <= 0) {
        return CompletableFuture.failedFuture(
                new TimeoutException("request deadline exceeded"));
    }
    return source.copy().orTimeout(remaining, TimeUnit.NANOSECONDS);
}
```

At request start, compute `deadlineNanos = System.nanoTime() + budgetNanos`; each stage invokes `applyDeadline` with that same deadline. The helper returns a copy so local timeouts do not complete shared source futures exceptionally. In production code, validate positive durations and guard against overflow when computing deadlines from untrusted input.

Stage timeouts and end-to-end timeouts can coexist. Stage timeouts pinpoint which dependency is slow; end-to-end timeouts protect the total SLA. Attach `stageName`/deadline metadata to errors so logs and metrics show more than a generic `TimeoutException`.

## 7. Handling Timeouts Across CompletionStage

Once `orTimeout` completes a future exceptionally, the error propagates across dependent stages per `CompletableFuture` completion rules. Handle errors with `exceptionally` or `handle`, or observe them with `whenComplete`.

### exceptionally

`exceptionally` receives the error and returns a replacement value of the same type as the future:

```java
CompletableFuture<Inventory> result = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .exceptionally(error -> {
            Throwable cause = unwrap(error);
            if (cause instanceof TimeoutException) {
                return Inventory.unavailable("inventory timeout");
            }
            throw new CompletionException(cause);
        });
```

This example falls back only for timeouts; other errors remain exceptional. Turning every exception into an empty inventory can mask authentication failures, schema bugs, or programming errors.

### handle

`handle` takes both value and error, always producing a new result. It fits converting both success and failure into a unified result type:

```java
CompletableFuture<CallResult<Inventory>> result = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .handle((value, error) -> {
            if (error == null) return CallResult.success(value);
            return CallResult.failure(unwrap(error));
        });
```

After `handle`, the future above completes normally if the callback returns `CallResult`, even when the dependency timed out. Consumers must inspect `CallResult`'s status rather than assuming every normal completion represents business success.

### whenComplete

`whenComplete` suits recording metrics/logs or traces. It observes value/error without transforming exceptional completion into success. If the `whenComplete` callback throws an exception, the dependent stage may fail with that exception.

```java
CompletableFuture<Inventory> observed = loadInventory(productId)
        .orTimeout(300, TimeUnit.MILLISECONDS)
        .whenComplete((value, error) -> {
            if (error != null) metrics.timeoutOrFailure("inventory", unwrap(error));
        });
```

### Unwrapping CompletionException and ExecutionException

Errors from `join()` are typically wrapped in `CompletionException`; errors from `get()` are typically in `ExecutionException`. Handlers may receive wrappers depending on the completion path. When classifying, unwrap causes in a controlled loop:

```java
static Throwable unwrap(Throwable error) {
    Throwable current = error;
    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

Do not unwrap arbitrary exception types indiscriminately; preserve the cause chain for accurate diagnosis and classification.

## 8. How Does orTimeout Differ from Future.get(timeout, unit)?

Both can inform callers of a timeout, yet they apply timeouts at different layers:

| Approach | What the timeout affects | Future state after expiration |
| --- | --- | --- |
| `future.orTimeout(t, unit)` | Completion state of the `CompletableFuture` | Future completes exceptionally with `TimeoutException`. |
| `future.completeOnTimeout(v, t, unit)` | Completion state of the `CompletableFuture` | Future completes normally with `v`. |
| `future.get(t, unit)` | The current thread's blocking `get` call | `get` throws `TimeoutException`; the future may remain pending and complete later. |

Example:

```java
CompletableFuture<String> future = slowOperation();

try {
    String value = future.get(200, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    // Only this get wait timed out; the future was not completed by get().
}

// future can still complete later.
```

`get(timeout, unit)` is a synchronous wait that blocks the calling thread. `orTimeout` is a non-blocking completion timeout scheduled on the future itself. When building an asynchronous dataflow, keep the chain asynchronous and avoid switching to `get()` mid-pipeline.

### get() and join()

- `get()` blocks the thread and declares `InterruptedException` and `ExecutionException`.
- `join()` also blocks the thread yet throws `CompletionException` on exceptional completion.
- `get(timeout, unit)` adds `TimeoutException` specifically for that wait call.
- `orTimeout` turns the future exceptional; subsequent `get`/`join` calls observe that error through their respective wrappers.

Never call `get()` or `join()` on an event-loop or worker thread that the pipeline needs to complete the awaited future; doing so can cause thread starvation or deadlock.

## 9. Designing Safe Fallbacks with completeOnTimeout

`completeOnTimeout` fits only when a valid replacement value exists under the business contract. A fallback must not be an arbitrary default object just to make the future complete normally.

### Fallbacks Should Indicate Provenance

Instead of returning an `Inventory` indistinguishable from live data, wrap the result with metadata:

```java
record InventoryView(
        Inventory value,
        boolean fallback,
        String source) {}

CompletableFuture<InventoryView> inventory = loadInventory(productId)
        .thenApply(value -> new InventoryView(value, false, "remote"))
        .completeOnTimeout(
                new InventoryView(Inventory.unknown(), true, "fallback"),
                250,
                TimeUnit.MILLISECONDS);
```

Downstream can distinguish live data from fallbacks, apply separate rules, or reject fallbacks for critical decisions. If you need to record the exact timestamp when the fallback was chosen, generate the timestamp in a handler/branch triggered upon timeout; the `value` argument passed to `completeOnTimeout` is evaluated eagerly when the method is called, not when the timer fires.

### Questions to Answer Before Using a Fallback

- Does the fallback value carry valid business meaning, or is it just a technical placeholder?
- Can consumers distinguish fallback data from live data?
- Will the fallback be cached or persisted to a database?
- How old can stale data be before it becomes unacceptable?
- When the remote service recovers, is a refresh/reconciliation step required?
- Does the fallback suppress alerts that a dependency is failing?

### Cache Fallbacks

A common pattern favors live remote results while falling back to cache on expiration:

```java
CompletableFuture<Product> product = remoteProduct(productId)
        .completeOnTimeout(cache.get(productId), 200, TimeUnit.MILLISECONDS);
```

This short snippet works only if `cache.get` is fast, non-blocking, and stale cache values are acceptable. If the cache lookup blocks or can fail, model it as a separate stage with its own deadline. Also tag data age; stale cache entries can be unsafe for inventory, pricing, or authorization.

Note that `cache.get(productId)` is evaluated immediately when `completeOnTimeout` is called; the method does not accept a `Supplier` to fetch the fallback lazily only when the timer fires. For lazy fallbacks or async cache lookups, build a separate fallback branch and combine via `applyToEither`, `handle`, or an explicit coordinator.

### Do Not Use Fallbacks to Turn Errors into Fake Success

`completeOnTimeout` handles only the case where the timer wins while the future is still pending. If the operation completes exceptionally before the timeout, the outcome remains an error. To fall back for both timeouts and selected dependency errors, handle them explicitly with `exceptionally`/`handle` and fall back only for permitted error categories.

## 10. Testing orTimeout and completeOnTimeout

Timeout tests easily become flaky if they assert that an operation finishes at an exact millisecond mark. Schedulers, CPU load, and CI environments can delay callbacks. Assert outcomes with generous test margins rather than asserting exact timer firing times.

### Testing orTimeout

```java
CompletableFuture<String> pending = new CompletableFuture<>();
CompletableFuture<String> timed = pending.copy()
        .orTimeout(50, TimeUnit.MILLISECONDS);

ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> timed.get(2, TimeUnit.SECONDS));

assertInstanceOf(TimeoutException.class, unwrap(error));
```

This test waits up to 2 seconds to observe completion while the business timeout is 50 ms. A wider test wait prevents slow schedulers from looking like test harness failures.

### Testing completeOnTimeout

```java
CompletableFuture<String> pending = new CompletableFuture<>();
String value = pending.copy()
        .completeOnTimeout("cached-value", 50, TimeUnit.MILLISECONDS)
        .get(2, TimeUnit.SECONDS);

assertEquals("cached-value", value);
```

### Testing Real Completion Winning the Race

```java
CompletableFuture<String> pending = new CompletableFuture<>();
CompletableFuture<String> timed = pending.copy()
        .orTimeout(2, TimeUnit.SECONDS);

pending.complete("remote-value");

assertEquals("remote-value", timed.get(1, TimeUnit.SECONDS));
```

### Testing That a View Timeout Does Not Corrupt the Source

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> view = source.copy()
        .orTimeout(50, TimeUnit.MILLISECONDS);

assertThrows(ExecutionException.class, () -> view.get(2, TimeUnit.SECONDS));
assertFalse(source.isDone());

source.complete("late-but-valid-source-result");
assertEquals("late-but-valid-source-result", source.join());
```

This test confirms that timing out the copy does not automatically complete the source. The source can still complete afterward; this also reminds us that underlying computation may keep running after a consumer times out.

### Testing Principles

- Use manual `CompletableFuture` instances to control who wins the completion race.
- Use short business timeouts with generous assertion wait bounds.
- Never use `Thread.sleep` to assume a callback ran on schedule.
- Test success, timeout, fallback, exceptional completion, and late completion.
- Test timeouts on copies if production code protects shared source futures.
- For complex deadline logic, abstract clocks/timers so tests can control time directly.

## 11. Observing Timeouts in Operations

Timeouts should be measured separately per dependency and stage. Counting only total exceptions makes it difficult to distinguish slow services, overloaded queues, overly tight deadlines, or delayed timers.

| Metric | Meaning |
| --- | --- |
| `future_timeouts_total{stage}` | Futures timed out per stage/dependency. |
| `future_fallbacks_total{stage}` | Times `completeOnTimeout` chose fallback. |
| `dependency_latency_seconds{dependency}` | Actual latency of dependency. |
| `late_completions_total{stage}` | Source results completing after consumer timed out. |
| `request_deadline_exceeded_total{route}` | Requests exceeding end-to-end deadline. |
| `in_flight_requests{dependency}` | Requests currently awaiting dependency. |
| `dependency_cancellations_total{dependency}` | Requests that actually sent cancellation to dependency. |

Never attach user ID, request ID, or product ID as metric labels because cardinality grows without bound. Put correlation IDs in logs/traces; metrics should use low-cardinality labels like stage, dependency, route, or outcome.

### Distinguishing Timeouts from High Latency

High timeout counts can stem from overly tight deadlines, slow dependencies, exhausted connection pools, executor starvation, or requests queueing before reaching the dependency. Monitor latency distributions, queue wait, active connections, executor queues, and late completions to identify the root cause.

### Fallbacks Must Not Hide Error Signals

When using `completeOnTimeout` for caches or stale data, emit dedicated fallback metrics and alert when fallback rates cross thresholds. A normally completed future does not prove the dependency is healthy.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `completeOnTimeout` for operations that must succeed | Fallback is mistaken for real business results | Use `orTimeout` or a result type carrying explicit fallback status. |
| Calling `orTimeout` on a shared future | One consumer forces timeouts on other consumers | Create `copy()`/separate dependent future before setting deadline. |
| Assuming timeouts cancel HTTP/database calls | Orphaned requests keep consuming resources | Use client timeout/cancellation APIs and bound in-flight work. |
| Resetting full timeouts at every stage | Total latency exceeds end-to-end SLA | Propagate absolute deadlines and compute remaining budget. |
| Using `get(timeout, unit)` mid-async-pipeline | Blocks workers and risks starvation | Keep chains composed with `thenApply`/`thenCompose` and set timeouts on futures. |
| Catching all exceptions and returning fallbacks | Bugs, auth failures, or schema errors are masked | Fall back only for allowed error categories; preserve causes. |
| Using `null` as a fallback | Downstream NPEs or ambiguity with missing data | Use explicit result types, `Optional`, or semantic sentinels. |
| Not measuring late completions | Dependencies running after caller timeouts go unseen | Count late completions and real cancellations. |
| Testing with exact sleeps | Flaky tests on CI or loaded machines | Control futures directly and use generous assertion timeouts. |

## 13. Process for Designing Timeout Policies

1. **Define SLA:** how soon does the caller need a result, and when does the clock start?
2. **Define scope:** per dependency, per stage, or full request?
3. **Choose semantics:** is expiration an error (`orTimeout`) or is there a valid fallback (`completeOnTimeout`)?
4. **Check ownership:** is the future shared across consumers; if so, apply timeouts to isolated views.
5. **Check cancellation:** does the dependency have its own timeout/cancel API; can background work continue?
6. **Propagate deadlines:** share an absolute deadline across stages and calculate remaining budget.
7. **Design error paths:** classify timeouts, cancellations, dependency failures, and fallbacks; preserve causes/context.
8. **Protect resources:** bound in-flight requests, connection pools, executor queues, and retries.
9. **Test races:** real completion winning, timeout winning, fallbacks, and late completions.
10. **Observe production:** timeout rates, fallback rates, dependency latency, late completions, and end-to-end deadlines.

### Decision Table

| Scenario | Typical suitable choice | Reason |
| --- | --- | --- |
| Exact value required from payment/authorization service | `orTimeout` | Missing response must never turn into fake success. |
| Optional descriptive data with a business default | `completeOnTimeout` | Can continue safely with a defined fallback. |
| Shared future with differing consumer deadlines | `copy()` then set per-consumer timeout | Each consumer gets an independent completion view. |
| Caller must block boundedly in synchronous code | `get(timeout, unit)` | Bounds only that thread's wait call. |
| HTTP request with native timeout | Request-level timeout plus overall deadline if needed | Client manages exchange timeouts directly. |
| Multiple stages sharing a total SLA | Absolute deadline + final future timeout | Avoids summing full budgets across stages. |

## 14. Self-Check Exercises

**Question 1.** What does `orTimeout(500, MILLISECONDS)` do if the future has not completed after 500 ms?

**Answer:** Completes the future exceptionally with `TimeoutException`; dependent stages follow the error path unless handled.

**Question 2.** How does `completeOnTimeout(defaultValue, 500, MILLISECONDS)` differ?

**Answer:** Completes the future normally with `defaultValue`. Downstream cannot tell it is a fallback unless the value carries provenance metadata.

**Question 3.** Do the two timeout methods return a new future or the target future itself?

**Answer:** They return the target instance itself. They mutate that future's completion state.

**Question 4.** Why should you avoid applying a timeout directly to a future shared by consumers with different deadlines?

**Answer:** The timeout mutates the shared future; a consumer with a short deadline can force all other consumers to receive the same exceptional completion. Use `copy()` or separate dependent stages.

**Question 5.** Does `orTimeout` automatically stop an HTTP request or running task?

**Answer:** No. It completes the future; stopping real work requires the dependency's or executor's timeout/cancellation API.

**Question 6.** Does a `get(200, MILLISECONDS)` timeout complete the future exceptionally?

**Answer:** No. It throws `TimeoutException` only for that `get` call; the future can still complete later.

**Question 7.** A pipeline has three sequential dependencies, each timed out at 1 second. Can you guarantee end-to-end completion under 1 second?

**Answer:** No. Individual timeouts add up. You need an overall deadline and remaining-budget propagation across stages.

**Question 8.** When using `completeOnTimeout` for cache fallbacks, what should you monitor?

**Answer:** Fallback rates, data age, fallback provenance, late completions, and dependency health; normal completion does not prove the remote service is healthy.

**Question 9.** Why test the case where the source completes after a timeout view has completed?

**Answer:** To verify the timeout view does not inadvertently overwrite shared/source futures and to recognize that background computation may continue after timeout.

## Key Takeaways

- **`orTimeout`** completes a future exceptionally with `TimeoutException` upon expiration.
- **`completeOnTimeout`** completes a future normally with a fallback value upon expiration.
- Both methods mutate and return **the target future on which they are called**; use `copy()` or separate dependent futures for per-consumer deadlines.
- Real completion and timers race; the first successful completion determines the final state.
- A future timeout does not automatically stop running tasks, HTTP requests, or database queries.
- `get(timeout, unit)` bounds only a blocking wait call; it does not complete the future on timeout.
- Per-stage timeouts and end-to-end deadlines address different scopes; propagate absolute deadlines to avoid stacking budgets.
- Fallbacks must carry business meaning and provenance metadata so downstream distinguishes them from live data.
- Test timeouts, fallbacks, winning completions, late completions, and shared futures; track timeouts and fallbacks with dedicated metrics.

When placing timeouts on a dataflow, explicitly answer **which future completes, whether callers receive an error or fallback, where the deadline begins, and how background work is handled after callers stop waiting**. Those four decisions let timeouts protect SLAs without masking errors or creating orphaned work.
